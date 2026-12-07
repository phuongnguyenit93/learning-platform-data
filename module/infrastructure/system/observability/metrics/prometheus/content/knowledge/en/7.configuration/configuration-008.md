# Validating Configuration With promtool Before Applying

## 1. Why Validate Configuration Before Reloading Prometheus?

In the **Configuration** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, changing `prometheus.yml` is never just editing YAML. It can affect scrape schedules, target discovery, labels via relabeling, PromQL queries, TSDB ingestion, recording/alerting rules, and Grafana dashboards. An invalid change can be rejected on startup or reload. A syntactically valid change with wrong intent can still make metrics disappear, spike cardinality, or produce false alerts.

**Operational principle:** before every configuration rollout, perform **static validation with `promtool`**, followed by **behavioral testing when needed**, and then **runtime state verification** after Prometheus loads the configuration.

For example, this definition:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
```

is syntactically valid, yet `checkout:8080` will scrape successfully only if that DNS name and port are reachable from **Prometheus's network environment** and the endpoint serves valid metrics. `promtool check config` verifies configuration structure; it **does not make HTTP calls to every target** to prove targets are running.

After this lesson, you will be able to:

1. Distinguish Prometheus configuration, rule files, and rule test data.
2. Run `promtool check config`, `promtool check rules`, and `promtool test rules` at the right stages.
3. Build a lab with a valid config, intentional errors, and an alert test using `for`.
4. Set up a validation gate before merge or deploy using a `promtool` version matching the target Prometheus.
5. Reload or restart safely, and verify `/-/ready`, `up`, rule evaluation, and observational data integrity.
6. Use a runbook classifying YAML, schema, PromQL, rule, label, service discovery, and runtime errors.

## 2. What Is promtool and How Far Does Its Validation Go?

`promtool` is a command-line utility in the Prometheus ecosystem, usually distributed alongside Prometheus or inside the official container image. It supports many tasks; three core commands for the configuration lifecycle are:

| Command | Input | Primary Purpose | Does Not Guarantee |
| --- | --- | --- | --- |
| `promtool check config prometheus.yml` | Prometheus config file | Parses and validates structure/options, catching many errors in referenced rule files | DNS, network, metrics endpoints, or whether alert policy fits business intent |
| `promtool check rules rules/checkout.rules.yml` | One or more recording/alerting rule files | Checks syntax and structure of rule groups and PromQL expressions | Whether rules produce expected data or fire at the intended time |
| `promtool test rules rules.test.yml` | Rule unit test file referencing rule files and mock series | Simulates rule evaluation on input data and asserts expected outputs | Full production environment behavior, scrape/discovery timing, Alertmanager delivery |

Exact check coverage can vary across versions. An older `promtool` binary may not recognize config/PromQL features supported by a newer Prometheus; a newer version may accept features an older server does not support yet. **Prefer running the exact version matching your target Prometheus server**, or at minimum test with the version actually deployed.

### Three-Layer Verification Diagram

```mermaid
flowchart TD
    A["Change prometheus.yml / rules/*.yml"] --> B["1. Static validation<br/>promtool check config / check rules"]
    B -->|PASS| C["2. Behavioral testing<br/>promtool test rules, review labels and targets"]
    B -->|FAIL| X["Fix errors, do not deploy"]
    C -->|PASS| D["3. Controlled rollout<br/>reload / rolling restart"]
    C -->|FAIL| X
    D --> E["Runtime verification<br/>ready, targets, config, rules, PromQL"]
    E -->|Mismatch| F["Roll back config / redeploy safely"]
    E -->|Valid| G["Record change and keep monitoring"]
```

Do not treat `promtool check config` as a full "dry-run" executing discovery, HTTP scrapes, and alert dispatch. It is a **pre-apply validation check**, to be paired with testing and post-deployment observation.

## 3. Preparing promtool and Checking Versions

On a host with Prometheus/promtool binaries installed:

```bash
promtool --version
prometheus --version
```

Compare execution versions. When the server runs in a container, you can invoke the binary inside the chosen image or spin up a temporary container to check host files. The example below uses **`prom/prometheus:v3.5.0` as an illustrative pinned version tag**, not a claim that it is the latest or still supported for production at read time. In real operations, check security patches, release notes, and pin image digests when supply-chain control is required.

With Docker Compose having a service named `prometheus` and mounted config:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  --version
```

This reuses the service image for validation, provided the image actually includes `promtool` and the Compose service mounts the files to check. You do not need to modify a running server just to run a static check.

If running Docker directly from the **lab project directory** on a Linux/macOS host with Bash:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd),dst=/work,readonly" \
  --entrypoint=promtool \
  prom/prometheus:v3.5.0 \
  --version
```

A `readonly` mount lets the tool read config/rules without altering the host workspace. For PowerShell or Docker Desktop, adjust the host path syntax according to your shell and file-sharing settings. Avoid copying `$(pwd)` into shells that do not support Bash syntax.

## 4. Lab Structure for Pre-Apply Validation

Create an isolated test directory:

```bash
mkdir -p prometheus-config-lab/rules
cd prometheus-config-lab
```

Create three files:

```text
prometheus-config-lab/
├── prometheus.yml
├── rules/
│   └── checkout.rules.yml
└── checkout.rules.test.yml
```

In a larger project, the `rules` directory may hold many files. Use relative or absolute paths **consistent with the environment running `promtool` and Prometheus**: a path valid on the host may not exist at that same location inside the container.

### File 1 — `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: lab

rule_files:
  - rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout:8080"]
        labels:
          env: lab
          service: checkout
```

Explanation:

- `global.scrape_interval=15s` is the default interval between scrapes.
- `scrape_timeout=10s` does not exceed `scrape_interval`; if timeout exceeds the corresponding scrape interval, configuration may be rejected.
- `evaluation_interval=30s` is the default rule evaluation cadence; rule groups can set their own `interval`.
- `external_labels.cluster=lab` identifies the source when communicating with external systems like Alertmanager/remote storage; do not mistake this for adding `cluster` to **all** series returned by local PromQL.
- `rule_files` loads rule files via glob; if a wrong path matches no files, checks cannot validate contents they never read.
- `job_name=prometheus` self-scrapes Prometheus on `localhost:9090`, valid when Prometheus HTTP runs in the same network namespace as itself.
- `job_name=checkout` uses an illustrative target name. Without an exporter named `checkout` on the same network, `promtool check config` can still PASS while the real target becomes **DOWN**.

### File 2 — `rules/checkout.rules.yml`

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - record: job:checkout_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(checkout_http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout target cannot be scraped"
```

- The recording rule applies `rate` to each Counter first before summing by job, preventing miscalculation when instances reset Counters independently.
- `CheckoutTargetDown` keeps labels from `up` (`job`, `instance`, ...) and adds `severity`; it transitions to firing when the condition stays true continuously for `for: 2m`.
- This alert detects **discovered targets failing to scrape**. If a target is dropped from discovery and no longer has `up`, `up == 0` may be empty; design separate expected target count or inventory checks.
- Alertmanager is omitted in this lab because the goal is **testing rules and firing timing**. Real notification delivery requires separate connection/routing setup.

### File 3 — `checkout.rules.test.yml`

```yaml
rule_files:
  - rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: target-down-after-two-minutes
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="checkout:8080"}'
        values: '1 1 0 0 0 0 1'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout:8080
              severity: warning
            exp_annotations:
              summary: "Checkout target cannot be scraped"
```

With mock samples spaced 1 minute apart, `up` values are: 1 at minute 0, 1 at minute 1, then 0 from minute 2 through minute 5, returning to 1 at minute 6. The alert condition starts being true at minute 2. At minute 3, `for: 2m` is not yet satisfied so it does not fire; at minute 4, the condition has held for two minutes and the alert is expected to fire. This test catches changes to `for`, selectors, or output labels that alter intended behavior.

**Example limitations:** evaluation timing and sample simulation belong to PromQL/rule testing and do not reproduce DNS errors, service discovery, or Alertmanager delivery. For rules using `rate(...[5m])`, supply enough samples in `input_series` and separate assertions for recording rules.

## 5. Running `promtool check config` Properly

From the `prometheus-config-lab` directory (containing the three files above), run:

```bash
promtool check config prometheus.yml
```

If using a container for validation:

```bash
docker run --rm \
  --mount "type=bind,src=$(pwd),dst=/work,readonly" \
  --workdir /work \
  --entrypoint=promtool \
  prom/prometheus:v3.5.0 \
  check config prometheus.yml
```

Setting `--workdir /work` allows relative config and `rule_files` paths to resolve cleanly in this example workspace. However, in production deployments, verify the effective paths inside the container/server, especially when Prometheus runs with `--config.file` elsewhere.

### Interpreting Results

- **Exit code 0** with a success message indicates static checks completed per the running `promtool` version's logic.
- **Non-zero exit code** or file/config read errors mean you must fix issues before applying; never proceed just because the file "looks like valid YAML".
- Output may list parsed files/rules and warnings; retain it in CI logs for traceability.
- If a rule path is wrong or a glob matches zero files, verify that the **rules intended for production were actually checked**, not just the root config file.

Do not confuse `promtool check config` with starting Prometheus: the command **does not launch a Prometheus server collecting metrics** and does not alter a running process's configuration.

## 6. Validating Rules Independently With `promtool check rules`

After checking the main config, run separately:

```bash
promtool check rules rules/checkout.rules.yml
```

When a directory has multiple files, pass explicit filenames, or a glob expanded by the shell in supported environments:

```bash
promtool check rules rules/*.rules.yml
```

On Windows/PowerShell or shells that do not expand globs like Bash, ensure the tool receives the **actual list of files**. If in doubt, pass each file path explicitly instead of assuming glob expansion. When running inside a container, verify the files are mounted properly as well.

### Distinguishing Recording and Alerting Rules

| Object | Required Meaningful Fields | What to Review Beyond Syntax |
| --- | --- | --- |
| Recording rule | `record`, `expr` | Output name, retained labels, Counter/Histogram aggregation, cardinality |
| Alerting rule | `alert`, `expr`, optional `for`, optional `labels` and `annotations` | Thresholds, sensitivity, input presence, routing labels, runbook links |
| Rule group | `name`, `rules`, optional `interval` | Evaluation schedule, CPU load, dependencies between recording/alert rules |

A logically broken example can still be **syntactically valid** or fail differently:

```promql
# Wrong intent if Counters from multiple instances reset independently:
rate(sum by (job) (checkout_http_requests_total[5m]))
```

The expression above is invalid per PromQL data types as well: `sum by(...)` expects an instant vector while `checkout_http_requests_total[5m]` is a range vector; moreover, calculating rates from multi-instance Counters requires applying `rate` first and then aggregating. Correct approach:

```promql
sum by (job) (
  rate(checkout_http_requests_total[5m])
)
```

Another **syntactically valid** yet wrong example is `sum(rate(checkout_http_requests_total[5m]))` in a recording rule when a dashboard needs the `job` label: it computes a global sum, stripping the per-job breakdown. `promtool` cannot know dashboard business requirements; reviewers must verify output label dimensions.

## 7. Behavioral Testing With `promtool test rules`

From the same lab directory:

```bash
promtool test rules checkout.rules.test.yml
```

This is a **unit test with inputs and expected outputs**. If the test FAILS, read actual vs. expected details and classify the cause:

1. The expression truly has the wrong condition/threshold.
2. `for` timing evaluated differently from expected.
3. Label mismatch: `job`, `instance`, `severity`, or labels retained by aggregation.
4. Annotations do not match expected output.
5. Mock data lacks enough samples for `rate` or range queries.
6. The test does not reference the exact rule file being deployed.

Do not change expected results just to turn a build green if doing so violates alerting requirements. In a standard workflow, tests serve as the behavioral contract for SLOs, firing conditions, and routing labels.

### Testing Recording Rules With Mock Data

Suppose you want a unit test for `job:checkout_http_requests:rate5m`. You must construct `checkout_http_requests_total{job="checkout",instance=...}` with **multiple samples over time** in the test, then add `promql_expr_test` (or equivalent structure per your version) to assert outputs. Illustrative snippet:

```yaml
# Standalone snippet illustrating assertions inside a promtool rule test.
promql_expr_test:
  - expr: 'sum by (job) (rate(checkout_http_requests_total[5m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{job="checkout"}'
        value: 2
```

This is only a **snippet placed inside an element of `tests:`**, not a complete standalone test file. The expected value `2` holds only if `input_series` was constructed to yield exactly 2 requests/second with enough samples; do not copy this assertion into your lab file without adding the matching Counter input data. For Counter resets, sample values should simulate a reset to test `rate` accurately.

### Testing "No Data" Cases

A rule like `up{job="checkout"} == 0` fires only when an `up` series already exists for the target with value 0. If a target was **never discovered** or vanished from the target set, the selector may be empty instead of returning 0. Add unit or integration tests for expected target/metric presence when comprehensive monitoring is required.

`promtool` does not automatically know "checkout must have 3 replicas" unless you supply a source of truth or appropriate comparison expression. Write tests for critical scenarios: target down, complete target loss, startup with insufficient samples, and alert recovery.

## 8. Intentionally Triggering Errors to Understand promtool Messages

In a **copy of the lab directory**, try the following faults, inspect outputs, and restore the file before moving on. Never edit production files just to practice reading error messages.

### 8.1. YAML Error: Bad Indentation

Faulty example:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
  static_configs:
    - targets: ["checkout:8080"]
```

`static_configs` is parsed at the wrong structural level due to indentation, causing a parse error or unexpected field error. Fix to:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
```

### 8.2. Timeout Greater Than Scrape Interval Error

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 30s
```

This is a configuration conflict. Never stretch timeout past the scrape schedule; raise scrape interval or lower timeout accordingly. Re-validate configuration after fixing.

### 8.3. PromQL Error in a Recording Rule

```yaml
groups:
  - name: invalid-rules
    rules:
      - record: job:requests:rate5m
        expr: 'sum(rate(checkout_http_requests_total[5m])'
```

The expression is missing a closing parenthesis, so the PromQL parser rejects it. When YAML is valid but the expression is broken, `check rules`/`check config` reports the error at the PromQL layer rather than the YAML layer.

### 8.4. Wrong Rules Path

```yaml
rule_files:
  - /etc/prometheus/rules/checkout.rules.yml
```

This path is valid only if the file **actually resides** at `/etc/prometheus/rules/checkout.rules.yml` in Prometheus's runtime environment. Running `promtool` on the host when the file exists only inside a container produces a file-not-found error. Two ways to handle this:

- Use a consistent relative layout in the project with matching working directory/mounts.
- Or run the check from **the exact container/image** with the same mounts used at deploy time.

Never pass flags to skip checks just because paths fail; verify that the rule files intended to load were actually checked.

### 8.5. "PASS" Yet Wrong Target

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-does-not-exist:8080"]
```

This is statically valid. `promtool check config` PASSES, while runtime reports DNS failures and `up=0`. Catch this by inspecting `/targets`, PromQL `up`, and logs **after applying**, rather than relying solely on `promtool`.

### 8.6. "PASS" Yet Metrics Dropped by Mistake

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_.*'
        action: drop
```

The configuration above is valid, yet **drops all metrics starting with `checkout_`** after scraping. This can blind business dashboards and alerts. Review why any drop rule exists, compare `scrape_samples_scraped` with `scrape_samples_post_metric_relabeling`, and query expected metrics after ingestion.

## 9. Validating With Docker/Compose to Prevent Environment Drift

A common issue is `promtool` PASSING on a laptop while Prometheus fails to load the config in Docker due to different rule paths or binary versions.

Suppose `compose.yaml` is:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090

volumes:
  prometheus-data:
```

**Important path note:** the earlier lab `prometheus.yml` referenced `rules/*.rules.yml` relatively. In this Compose setup, Prometheus reads its config at `/etc/prometheus/prometheus.yml` and rules are mounted at `/etc/prometheus/rules`. To avoid relying on working-directory assumptions, in the **Docker variant** switch to an absolute path:

```yaml
rule_files:
  - /etc/prometheus/rules/*.rules.yml
```

Then validate using the same mounts:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml
```

Running `docker compose run` starts a temporary container for validation and **does not** reload a running Prometheus instance. For unit tests, either mount `checkout.rules.test.yml` into the container or run `promtool test rules` on the host/CI with all test files present; in the Compose snippet above, the test file in the host root is **not mounted yet**, so do not assume it exists inside the container.

### Specific Notes for Windows and Docker Desktop

- Relative bind mounts resolve from the Compose project directory; check `docker compose config` to inspect the interpolated configuration.
- Docker Desktop must have access to the host directory; NTFS permissions, file sharing, and Linux container semantics differ from native Linux hosts.
- Never use `localhost` to scrape another application container. From inside the Prometheus container, `localhost` is Prometheus itself; Docker service names (such as `checkout:8080`) resolve only when on the right shared network.

## 10. Building a Validation Gate in CI/CD

A good pipeline does not wait until Prometheus restarts to discover broken configs. Add a mandatory **validation** stage before merge/deploy:

```mermaid
flowchart LR
    PR["Config/rule change"] --> V["Lint and promtool check config"]
    V --> R["promtool check rules"]
    R --> T["promtool test rules"]
    T --> REV["Review: labels, SLOs, targets, security"]
    REV --> DEP["Controlled deploy/reload"]
    DEP --> POST["Post-deploy verification"]
```

Example Bash script for a runner with a matching `promtool` binary, executed **from the project root**:

```bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Block invalid configuration.
promtool check config prometheus.yml

# Explicitly validate critical rule files.
promtool check rules rules/checkout.rules.yml

# Unit-test alerting/recording behavior defined in tests.
promtool test rules checkout.rules.test.yml

echo "Prometheus configuration checks: PASS"
```

`set -euo pipefail` stops the script on any non-zero command, unset variable, or pipeline failure in Bash-compatible shells. This is an **example CI step**; to integrate into GitHub Actions, GitLab CI, Jenkins, or another runner, invoke it from a job with the right dependencies and read permissions.

### Mandatory CI Checklist

1. Pin the `promtool` binary or image version to match the target production Prometheus.
2. Validate **all config/rule files to be deployed**, not just a subset accidentally matched by a glob.
3. Never leak tokens, private keys, or passwords into job output or committed configs.
4. Run both syntax checks **and** unit tests for critical rules.
5. Review diffs in `relabel_configs`, `metric_relabel_configs`, `job_name`, `external_labels`, and `scrape_interval`.
6. Maintain a rollback path: retain previous config/rule versions and a reload/restart plan.
7. Still run runtime verification after deploy; green CI does not mean live endpoints will be UP.

### When Managing Multiple Environment Files

If `dev/prometheus.yml`, `staging/prometheus.yml`, and `prod/prometheus.yml` differ, run `promtool check config` on **every deployable file**. Never check only a "sample" config and assume production files are verified. When configs are templated via Helm, Jsonnet, or similar tools, validate the **final rendered output** for each environment.

## 11. How to Apply Validated Configuration?

A change passing `check config` does not automatically load into a running process. Choose the application method suited to your environment:

| Method | Requirement | Characteristics |
| --- | --- | --- |
| Send `SIGHUP` signal | Permission to signal the process | Reloads config/rules without enabling HTTP lifecycle |
| `POST /-/reload` | Enable `--web.enable-lifecycle` and access control | HTTP automation; requires managing security surface |
| Restart/recreate Prometheus | Process/container management permissions | Simple, but causes scrape gaps and re-reads command-line flags |

### SIGHUP Workflow With Compose

After `check config` and `check rules` succeed:

```bash
docker compose kill -s SIGHUP prometheus
```

Although the subcommand is named `kill`, `-s SIGHUP` sends a reload signal rather than `SIGKILL`. Inspect logs, the configuration page, and relevant metrics afterward. Exit code 0 only confirms Docker sent the signal; it **does not prove Prometheus applied the new configuration**.

### HTTP Lifecycle Workflow (Only When Protected)

If `--web.enable-lifecycle` is enabled and the endpoint is properly restricted, you can trigger:

```bash
curl -fsS -X POST http://127.0.0.1:9090/-/reload
```

Never casually enable `--web.enable-lifecycle` or `--web.enable-admin-api` on a Prometheus exposed to public networks. HTTP reload is an administrative operation; enforce authentication, network restrictions, and change policy.

### When Must You Restart Instead of Only Reloading?

- Changing `--storage.tsdb.path`, `--storage.tsdb.retention.time`, or any **command-line flag**: restart/recreate the process for the new flag to take effect.
- Upgrading binary/image: follow an upgrade procedure addressing TSDB compatibility and backups.
- Changing `scrape_configs`, `global`, and `rule_files` inside the config file: can be reloaded via supported mechanisms without necessarily restarting.
- Changing container network namespaces/mounts: Compose may need to recreate the container to apply changes.

Keep storage/retention changes distinct from scrape/rule changes to avoid unnecessary interruptions.

## 12. Verifying Configuration Actually Loaded at Runtime

After reload/restart, observe Prometheus itself; do not stop at `promtool` PASS.

### 12.1. Basic Status and APIs

```bash
# Is Prometheus ready to serve HTTP?
curl -fsS http://127.0.0.1:9090/-/ready

# Process health status
curl -fsS http://127.0.0.1:9090/-/healthy

# Target status as JSON
curl -fsS http://127.0.0.1:9090/api/v1/targets

# Active running configuration as JSON
curl -fsS http://127.0.0.1:9090/api/v1/status/config

# Loaded rules list as JSON
curl -fsS http://127.0.0.1:9090/api/v1/rules
```

In production, never assume `127.0.0.1:9090` is reachable from arbitrary hosts/containers. Target the endpoint matching your network/TLS/auth setup. Avoid printing logs containing sensitive configuration to uncontrolled systems.

### 12.2. PromQL Queries After Reload

```promql
# 1. Check currently scraped targets
up
```

```promql
# 2. Is the checkout target UP?
up{job="checkout"}
```

```promql
# 3. Verify business metrics remain present
checkout_http_requests_total{job="checkout"}
```

```promql
# 4. Observe sample counts before/after metric relabeling
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

```promql
# 5. Check rule evaluation failures
prometheus_rule_evaluation_failures_total
```

```promql
# 6. Check recording rule produces data (once input has enough samples)
job:checkout_http_requests:rate5m
```

**Run each expression independently**. Queries with `job="checkout"` return data only after that job has been discovered and scraped successfully. `rate` requires at least two samples in the window, so a `rate5m` recording rule may not immediately return values right after a new target appears. An empty vector **does not equal zero**.

### 12.3. Checking UI Pages

In the Prometheus web UI, inspect:

1. **Targets**: expected jobs/instances exist, `UP`/`DOWN` status, and any specific scrape errors.
2. **Configuration**: server-loaded configuration contents, not just the file on disk.
3. **Rules**: recording/alerting rules present and evaluating.
4. **Alerts**: inactive/pending/firing states match intended behavior.
5. **Query**: filters on `job`, `instance`, `service`, `env`, and business labels return expected data.

In Grafana, confirm the data source points to the right Prometheus, queries still find required labels, and panels do not show "No data" after the change. Never use a "null to zero" transform to mask broken scrapes or dropped metrics.

## 13. Verifying Reload Success via Internal Metrics

Prometheus exposes internal metrics to monitor itself. Depending on the version, these metrics are typically useful:

```promql
# 1 if the most recent config reload succeeded, 0 if it failed.
prometheus_config_last_reload_successful
```

```promql
# Unix timestamp (seconds) of the most recent successful reload.
prometheus_config_last_reload_success_timestamp_seconds
```

```promql
# Rule execution errors
prometheus_rule_evaluation_failures_total
```

```promql
# TSDB head series count to spot unexpected cardinality growth.
prometheus_tsdb_head_series
```

**Practical interpretation:**

- `prometheus_config_last_reload_successful = 1` indicates the reload reflected by that metric succeeded; it **does not prove** targets are UP or business queries are right.
- The timestamp helps confirm a reload occurred after deployment, though you should still cross-check logs and active config rather than relying on one metric alone.
- If a metric is unavailable in your running version, inspect the server's metadata and logs; do not assume metric names never change across versions.
- If a change increases cardinality, `prometheus_tsdb_head_series` is server-wide; analyze labels and series counts by job/metric before concluding the cause.

When a new configuration is invalid, Prometheus normally keeps the previously loaded valid configuration on a failed reload. **Never rely on that assumption to skip checks**; verify the server is running the expected configuration and execute rollback/remediation per runbook.

## 14. Rolling Back When a New Configuration Causes Issues

A controlled rollback should restore the previously **verified set of configuration and rule files**, rather than undoing a single line. Procedure:

1. Identify the latest rollout that caused discrepancies: commit, config version, reload timestamp, and affected jobs.
2. Isolate the root cause: did `promtool` FAIL, or did it PASS while runtime shows targets DOWN / shifted labels / silent rules?
3. Select the **known-good** `prometheus.yml` and rule files, and restore via your configuration management tool.
4. Re-run `promtool check config`, `check rules`, and relevant tests on the **rollback set**.
5. Reload or restart per procedure, then verify `prometheus_config_last_reload_successful`, targets, PromQL, and rule state.
6. Note missing data samples during the incident: Prometheus does not backfill missed scrapes.

If changes involved only scrapes/rules, rollback is typically reverting config and reloading. If changes involved TSDB flags/images or external storage, rollback is more complex: verify data compatibility and backups rather than blindly downgrading an image.

### Why Not Simply Delete the Broken Rule?

Deleting a rule after an incident can silence a critical alert or remove a recording metric other dashboards depend on. Restore the previously working monitoring contract. If a rule risks overloading the system, you may isolate it under emergency operating procedures while tracking downstream impacts and planning recovery.

## 15. Error Runbook by Validation Layer

| Symptom | Suspected Error Layer | What to Check |
| --- | --- | --- |
| YAML parse error | Syntax, indentation, quotes | Read line/column in `promtool` output, fix indentation |
| Unknown field / invalid duration | Schema or config value | Check documentation matching target Prometheus version |
| Cannot find `prometheus.yml` | Host/container path, mount | Inspect working directory, `--config.file`, and Compose volumes |
| Cannot read `rule_files` | Glob/path, read permission | Confirm files exist on disk and are mounted at the exact path |
| `promtool check rules` FAILS | YAML/PromQL/rule syntax | Inspect `expr`, alert/record names, and groups |
| `promtool test rules` FAILS | Rule behavior differs from expected | Check `for` timing, sample count, labels, annotations |
| All three commands PASS yet `up=0` | DNS/network/TLS/HTTP, exporter not running | Inspect `/targets`, scrape error, connectivity from Prometheus |
| All three commands PASS yet metrics missing | Metric relabel drop, renamed label/metric, exporter stopped emitting | Compare `/metrics` with selectors and post-relabel sample counts |
| Config file changed yet server uses old config | Not reloaded or reload failed | Inspect `/api/v1/status/config`, reload metrics, and logs |
| Rule appears yet produces no output series | Empty input or too few samples for `rate` | Query raw `expr`; inspect time window |
| Alert not delivered despite firing | Alertmanager routing/receiver/connectivity | Check alerts first, then Alertmanager configuration |
| Reload spikes load/TSDB series | Changed scrape interval, added targets/labels, histograms | Compare `scrape_samples_scraped`, head series, target count |
| CI PASSES, prod FAILS | Mismatched `promtool`/server version or rendered/mounted files | Test against final artifact and target environment |

### A Short Incident Triage Flow

```text
promtool check config FAIL?
  Yes -> fix structure/paths/rules, DO NOT reload yet
  No
    -> promtool test rules FAIL?
       Yes -> compare actual/expected, do not deploy broken rules
       No
         -> apply per change process
         -> reload success metric and config endpoint right?
            No -> roll back config/reload
            Yes
              -> targets UP? business metrics have data?
                 No -> investigate discovery/network/relabel/instrumentation
                 Yes -> verify recording rules/alerts/Grafana/SLOs
```

## 16. Mistakes to Avoid

### 16.1. Validating Config While Forgetting Rule Tests

An alert with valid PromQL but the wrong threshold still passes `check rules`. Critical alerts should have simulated tests covering normal traffic, threshold breach, `for` duration, recovery, missing data, and output labels.

### 16.2. Using a promtool Version Different From Production

Validating with a binary incompatible with the target server can make CI PASS while the server rejects the config on reload. Use a binary/image matching production and test rendered artifacts.

### 16.3. Testing Only Local Files, Forgetting Container Mounts

`rules/checkout.rules.yml` existing on a laptop does not guarantee it exists at `/etc/prometheus/rules/checkout.rules.yml` inside the container. Verify actual paths, read-only modes, and read permissions for the runtime user.

### 16.4. Enabling Lifecycle/Admin APIs Just for Reload Convenience

HTTP reload/admin endpoints are administrative actions. Never enable them on publicly reachable endpoints just to make a pipeline call easier. Use `SIGHUP` or a tightly restricted reload endpoint.

### 16.5. Equating `up=1` With Healthy Monitoring

`up=1` only proves the target scrape succeeded. Broken relabeling can still drop essential metrics; a valid rule can still evaluate the wrong semantics. Verify **metric presence**, series labels, alerts, and dashboards.

### 16.6. Treating Empty Data as Zero

If a new dashboard has no series due to a renamed `job_name` or label, unconditionally padding with `or vector(0)` can mask outages. Distinguish a true zero value from a nonexistent metric; add telemetry health checks.

### 16.7. Editing Production Directly Without a Rollback Plan

Every change should have a diff, reviewer, check/test results, a prior configuration snapshot, and a recovery plan. This is especially vital for SLO-linked or production-paging rules.

## 17. Exercises With Answers

### Exercise 1 — Choose the Right Validation Command

You are assigned three tasks: (A) check `prometheus.yml` before deploy; (B) check syntax of an alert file; (C) prove an alert fires after a target stays DOWN continuously for two minutes. Pick the commands:

```bash
# A
promtool check config prometheus.yml

# B
promtool check rules rules/checkout.rules.yml

# C
promtool test rules checkout.rules.test.yml
```

**Explanation:** A catches configuration errors, B focuses on rule syntax, and C runs simulated samples to verify behavior. None of the commands alone proves the checkout exporter is reachable from production.

### Exercise 2 — Distinguish Syntax Errors From Runtime Errors

The snippet below is accepted by `promtool check config`:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.internal.invalid:8080"]
```

In the lab environment, after reloading, `up{job="checkout"}` returns 0. What should you do?

**Suggested answer:** check the Targets page and exact scrape error, verify DNS and connectivity from Prometheus's network namespace, check the exporter port/metrics path, and review network policies. `promtool` PASS is a static check result, not a runtime connectivity check.

### Exercise 3 — Calculating Firing Time

In a test with `evaluation_interval: 1m`, `up` is 1 at minutes 0 and 1, and 0 from minutes 2 through 5; the rule `expr: up == 0` has `for: 2m`. When is it expected to fire?

**Answer:** the condition first holds at minute 2; at minute 3 it is still pending, and by minute 4 it has persisted for two continuous minutes, so it fires (in the unit test's simplified evaluation model). If `up` returns to 1 at minute 6, the condition ceases to hold and the alert can resolve per applicable semantics. Production also depends on evaluation schedules, latency, and related alerting options.

### Exercise 4 — Distinguish `check config` and `test rules`

Someone changes `for: 2m` to `for: 20m` without changing the PromQL expression. `promtool check rules` PASSES. Should it be deployed?

**Answer:** insufficient evidence. Syntax remains valid, yet changing the duration threshold may break SLOs or incident-response policies. A unit test expecting the alert to fire at minute 4 will FAIL, alerting reviewers to the behavioral change.

### Exercise 5 — Detecting Dropped Labels

CI PASSES, yet after reloading, checkout charts go blank while `up{job="checkout"}=1`. What steps do you take?

**Hint:** check `checkout_http_requests_total` at the exporter `/metrics` endpoint and compare with raw PromQL in Prometheus; inspect `metric_relabel_configs` and pre/post-relabeling sample counts; verify `job`, `service`, and `env` labels remain intact. Never backfill zeros into dashboards before identifying why data disappeared.

### Exercise 6 — Designing a Safe Pipeline

Propose a sequence of pre/post-deploy steps:

1. Manage config/rules in version control, review diffs, and select the target artifact.
2. Render final environment-specific configuration.
3. Run `check config` and `check rules` with a `promtool` version matching the server.
4. Run `test rules` for alert/recording rules with behavioral contracts.
5. Review endpoint security, label cardinality, target discovery, and relabeling rules.
6. Apply via `SIGHUP`/protected reload or restart per change process.
7. Verify reload metrics, `/status/config`, targets, PromQL, rules/alerts, and Grafana.
8. Roll back if post-deploy validation FAILS and note any missing-data gap.

**Completion criteria:** learners distinguish static/behavioral/runtime checks, never skip review, deploy only validated configs, maintain a rollback path, and never equate config PASS with service health.

## 18. Summary Checklist

Before every Prometheus configuration rollout, verify:

- [ ] Changes to `prometheus.yml`, rules, and referenced files have been reviewed.
- [ ] Exact `promtool` version matches target Prometheus; files are rendered/mounted for the right environment.
- [ ] `promtool check config` PASSES on the config file **actually being deployed**.
- [ ] `promtool check rules` PASSES for all rule files to be loaded.
- [ ] `promtool test rules` PASSES with inputs/expected outputs covering critical scenarios.
- [ ] Reviewed impact of `scrape_interval`, `scrape_timeout`, discovery, relabeling, labels, and cardinality.
- [ ] No sensitive secrets are written to repositories or CI logs.
- [ ] Controlled reload/restart method and rollback snapshot are ready.
- [ ] After applying, reload succeeded; config/rules endpoints reflect the new version.
- [ ] `up`, business metrics, recording rules, alerting rules, and Grafana are verified.
- [ ] Missing targets, missing metrics, and zero values are clearly distinguished in monitoring.

**Conclusion:** `promtool` is the gatekeeper stopping invalid configuration changes before they impact Prometheus. Yet validating configuration is **not equivalent to validating a running system**. A reliable workflow is **validate config → test rules → review impact → apply in a controlled way → verify live targets/metrics/alerts → keep a rollback path**. Practicing this workflow consistently keeps scraping, discovery/relabeling, TSDB, PromQL, Grafana, and alerting operating safely as service counts and monitoring scale grow.
