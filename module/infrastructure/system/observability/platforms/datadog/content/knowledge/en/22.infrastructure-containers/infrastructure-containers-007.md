# Limiting Collection by Container and Image

A cluster can hold main applications, proxies, helpers, test jobs, and the Datadog Agent itself. Collecting every signal from every container often produces more data than real investigations need. Limiting collection helps teams choose the right sources to monitor, reduce low-value data, and keep configurations controlled as workloads change.

This lesson focuses on Datadog Agent container filters: selecting containers by name, image, or namespace; separating logs and metrics policies; understanding include/exclude behavior; and verifying that operationally needed data remains intact.

## 1. Start from the goal and collection paths

Before writing a filter, describe the intended outcome in operational terms.

For example:

> Keep metrics for applications and sidecars to investigate resources. Collect logs from checkout and payment. Exclude debug-helper logs in the test environment because that source produces repetitive lines and already has a separate inspection method.

This description is clearer than "exclude helper", because it separates signals to keep from signals to drop.

| Need | Appropriate control point |
|---|---|
| Stop collecting logs from a container | Logs filter or corresponding annotation |
| Stop collecting metrics/Autodiscovery checks from a container group | Metrics filter within defined scope |
| Exclude a container from Autodiscovery scope | Global filter or appropriate annotation |
| Reduce application log lines | Logging config or processing on the right data path |
| Reduce traces emitted by SDK | Sampling or separate tracing config |
| Only hide a group of data when viewing | UI query/filter, does not change collection |

Datadog Docker Agent documentation explicitly notes that Autodiscovery container allowlists/blocklists do not affect traces and DogStatsD. Therefore, excluding a container here does not block all telemetry an application might send. [Docker Agent: ignore containers](https://docs.datadoghq.com/containers/docker/#ignore-containers).

### Map the paths before choosing a filter

```mermaid
flowchart LR
    C[Containers and workloads] --> A[Agent discovery]
    A --> M[Metrics and integration checks]
    A --> L[Log collection]
    C --> T[SDK tracing or OTLP]
    C --> S[DogStatsD or other submission paths]
    M --> D[Datadog]
    L --> D
    T --> D
    S --> D
```

Filters placed on the Agent discovery branch do not automatically apply to the two branches emitted directly from SDKs or clients. If logs still appear after excluding, check whether another log router or exporter exists.

## 2. Distinguish container name, pod name, and image reference

Three common identifiers mean different things:

| Identifier | Example | Appropriate scope |
|---|---|---|
| Container name | `debug-helper` | Container role inside a pod or runtime |
| Pod name | `checkout-7c9d8b6f5d-x4p7q` | A single pod instance |
| Image reference | `registry.example.com/tools/debug-helper:v3` | Packaged software artifact |
| Namespace | `sandbox` | Kubernetes workload group |

Regex filter `name:` applies to container names, not pod names. Filter `image:` matches the image reference, which may include registry, tag, or digest. [Container discovery patterns](https://docs.datadoghq.com/containers/guide/container-discovery-management/).

Example checkout pod with three containers:

```text
Pod: checkout-7c9d8b6f5d-x4p7q
Namespace: payments
Containers:
  app          -> registry.example.com/apps/checkout:2026.11
  proxy        -> registry.example.com/platform/proxy:v2
  debug-helper -> registry.example.com/tools/debug-helper:v3
```

Using `name:^checkout$` will not automatically match container `app` just because the pod or service is named checkout.

Using a short image string `debug-helper` without clear boundaries can match other images containing the same substring. Write patterns against the actual data observed by the Agent.

### Do not rely on manifest shorthand for images

A manifest might use a shortened image name, while runtime metadata or the Agent sees the full registry/path. When verifying, read the actual value rather than only inspecting strings in source manifests.

If changing registries or switching from tags to digests, include those variants in your filter test set. A policy matching today's image may stop matching after the release pipeline changes formatting.

## 3. Choose the right filter group

Datadog has three regex include/exclude groups:

| Group | Include | Exclude |
|---|---|---|
| Global | `DD_CONTAINER_INCLUDE` | `DD_CONTAINER_EXCLUDE` |
| Metrics | `DD_CONTAINER_INCLUDE_METRICS` | `DD_CONTAINER_EXCLUDE_METRICS` |
| Logs | `DD_CONTAINER_INCLUDE_LOGS` | `DD_CONTAINER_EXCLUDE_LOGS` |

These variables accept a space-separated list of patterns. Each pattern has a supported prefix such as `name:`, `image:`, or `kube_namespace:`. [Docker Agent container filters](https://docs.datadoghq.com/containers/docker/#ignore-containers).

This is not the query language of Log Explorer or Metrics Explorer. Do not paste a search query like `service:checkout env:production` into a container filter variable expecting the Agent to interpret it as search tags.

### Pick the narrowest scope that meets the goal

If you only want to drop sidecar logs, start with the logs group. Using global exclusion can also drop metrics and integration checks needed for investigation.

Conversely, if the goal is excluding from Autodiscovery, excluding logs alone will not achieve that goal.

Illustrative decision table:

| Workload | Metrics | Logs | Rationale |
|---|---|---|---|
| checkout app | Keep | Keep | Investigate errors and latency |
| payment app | Keep | Keep | Monitor payment flows |
| proxy | Keep | Selective | Need resources and proxy errors |
| test debug-helper | Keep or drop per requirement | Drop in test scope | Avoid repetitive lines |
| database | Keep matching integration | Per separate policy | Do not accidentally drop critical data |

Do not treat this table as a default policy for every cluster. Each team must decide based on operational questions and alternative sources.

## 4. Write regexes with intentional boundaries

Example pattern excluding logs by exact container name:

```text
DD_CONTAINER_EXCLUDE_LOGS=name:^debug-helper$
```

Example by image repository, accepting either tag or digest:

```text
DD_CONTAINER_EXCLUDE_LOGS=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
```

The second pattern illustrates three points:

- `^` anchors the start of the string.
- `[.]` matches a literal dot in the registry.
- `(:|@|$)` creates a boundary right after the repository name.

This avoids matching `debug-helper-extra` solely because the prefix looks similar. Registry values in this lesson are examples and must be replaced with real data.

### Pattern test suite

| Observed image | Expectation for the pattern above |
|---|---|
| `registry.example.com/tools/debug-helper:v3` | Matches |
| `registry.example.com/tools/debug-helper@sha256:abc123` | Matches repository prefix and digest |
| `registry.example.com/tools/debug-helper` | Matches repository name |
| `registry.example.com/tools/debug-helper-extra:v3` | Does not match |
| `other.example.com/tools/debug-helper:v3` | Does not match |
| `registry.example.com/apps/checkout:v3` | Does not match |

The shortened digest in the table is only an illustrative test string, not a valid image digest for deployment.

Regexes used inside the Agent include specific compatibility handling for certain image filter forms. When exact verification is needed, test against the actual Agent version rather than relying solely on a web regex tester that may use a different engine. [Datadog Agent regex filter source](https://github.com/DataDog/datadog-agent/blob/main/comp/core/workloadfilter/legacy/filter.go).

### Avoid confusing regex with glob

`debug-helper*` in regex does not mean "any string starting with debug-helper" as shell globs are commonly understood. If you want a prefix, write the proper regex pattern and test near-match names.

Also do not place a bare `.*` as a standalone filter. Patterns need prefixes like `image:.*` or `name:.*`.

## 5. Multiple patterns mean multiple match possibilities

A common mistake is writing:

```text
DD_CONTAINER_EXCLUDE_LOGS=name:^debug-helper$ kube_namespace:^sandbox$
```

and thinking it means "only drop debug-helper inside sandbox".

In the regex filter, patterns are evaluated as independent match possibilities. The config above can exclude logs from every `debug-helper` AND logs from every container in `sandbox`. It does not represent an intersection of two conditions. You can confirm this behavior in the Agent's include/exclude evaluation. [Datadog Agent legacy filter](https://github.com/DataDog/datadog-agent/blob/main/comp/core/workloadfilter/legacy/filter.go).

| Container | Namespace | Expected if goal were intersection | Result of two independent patterns |
|---|---|---|---|
| debug-helper | sandbox | Drop logs | Drop logs |
| app | sandbox | Keep logs | Drop logs |
| debug-helper | production | Keep logs | Drop logs |
| app | production | Keep logs | Keep logs |

If you need an AND condition across name, image, and namespace, use an expression mechanism supported by your running Agent or annotations applied to the exact workload.

Do not write the word `AND` into a pattern list assuming the Agent parses it like a UI search query.

## 6. Understanding include/exclude per group

Within the same regex group, include can carve out exceptions to exclude. However, global and signal-specific logs/metrics groups must not be treated as an overlay that arbitrarily reopens exclusions. Pod exclusion annotations take higher precedence. [Inclusion and exclusion behavior](https://docs.datadoghq.com/containers/guide/container-discovery-management/#inclusion-and-exclusion-behavior).

To avoid misreading the name "allowlist", also test cases that match no rule. Declaring only include does not mean every other container is automatically excluded.

### Illustrative matrix for the logs group

Assume log collection is enabled, a valid log source exists, and no other rules apply:

| Include logs | Exclude logs | Test container | Filter result |
|---|---|---|---|
| None | None | any app | Not excluded by this group |
| checkout | None | payment | Not automatically excluded |
| checkout | All | checkout | Kept by include exception |
| checkout | All | payment | Excluded |
| checkout | checkout | checkout | Same-group include takes precedence |
| None | helper | helper | Excluded |

The table only describes filter decisions. "Not excluded" does not prove logs arrive, as it still depends on Agent logs enabled, discovery, and source read permissions.

### Do not reopen global exclusions with include logs

Example that fails the goal "drop metrics while keeping logs":

```text
DD_CONTAINER_EXCLUDE=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
DD_CONTAINER_INCLUDE_LOGS=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
```

Once a container is globally excluded, `include logs` alone is not a way to restore it.

If you only need to drop metrics, use the corresponding metrics exclude and configure the logs path as needed. If you need to keep only a subset of logs, create an include/exclude pair within the logs group itself.

### Annotations are not an include exception

When a pod or container has a matching exclusion annotation set to `"true"`, broad include rules on the Agent are not guaranteed to retain it. Therefore, when data goes missing, inspect annotations alongside Agent configuration.

Do not add broad includes just to "override" an exclusion whose source is unclear. That can open collection for unintended workloads without fixing the actual cause.

## 7. Helm example: exclude logs of one image, keep metrics

Goal: continue observing resources of `debug-helper` while excluding logs collected by the Agent from that image.

In Datadog Helm chart values, illustrative snippet:

```yaml
datadog:
  containerExcludeLogs: 'image:^registry[.]example[.]com/tools/debug-helper(:|@|$)'
```

This is a snippet to merge into existing configuration. It does not enable logs for other workloads, define an API key, or replace all values.

Keys `containerExcludeLogs`, `containerIncludeLogs`, and metrics/global variants belong to chart configuration. Check the values schema of your chart version. [Datadog Helm chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Outcomes to verify:

| Check | Expectation |
|---|---|
| New log marker from helper | Not emitted by Agent via the excluded path |
| Helper metrics | Still present per current metrics configuration |
| Logs from sibling app next to helper | Continue updating |
| Agent | Operating normally |
| Other emission paths from helper | Evaluated separately if present |

Do not merely find an old log and conclude the filter failed. Use a marker generated after the configuration took effect.

## 8. Example: collect logs only from selected images

Goal: Agent collects container logs from `checkout` and `payment`; other containers are omitted from the default logs set.

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: true
  containerExcludeLogs: 'image:.*'
  containerIncludeLogs: >-
    image:^registry[.]example[.]com/apps/checkout(:|@|$)
    image:^registry[.]example[.]com/apps/payment(:|@|$)
```

The YAML folded string `>-` builds a single string with patterns separated by spaces. The two patterns represent two permitted images, not two conditions that must both be true simultaneously.

This policy describes logs only. Metrics are not excluded by the logs filter pair, though they remain subject to any existing metrics/global configuration.

Kubernetes log collection must be enabled. When `collectAll` is off, workloads need explicit log configuration via supported mechanisms; `include` does not generate complete log source config on its own. [Kubernetes log discovery](https://docs.datadoghq.com/containers/kubernetes/log/#log-discovery).

### Conditions that can still leave an app without logs

- An old global exclusion still remains.
- The Pod has a logs exclusion annotation.
- The actual image differs from the pattern, such as a registry change.
- The Agent has not picked up the new config on the workload's node.
- The container does not write to the source the Agent reads.
- Log permissions or paths are incorrect.

These are parts of the collection pipeline to check, not reasons to arbitrarily broaden includes.

## 9. Operator example: setting a filter on the node Agent

When using the Datadog Operator, one way to configure environment variables is in the node Agent override:

```yaml
spec:
  override:
    nodeAgent:
      env:
        - name: DD_CONTAINER_EXCLUDE_LOGS
          value: 'name:^debug-helper$'
```

This snippet must be merged into the existing `DatadogAgent` resource. If the `env` list already has other values, preserve and merge them via your config management mechanism to avoid dropping credentials or unrelated settings.

The authoritative source is the team-managed manifest/values. Temporarily editing a variable inside a running container does not establish a durable policy across the next rollout.

After applying through the environment's deployment workflow, verify the effective Agent across relevant nodes. Do not conclude the whole cluster updated based solely on a single canary Agent Pod.

If using Docker or ECS, set the variables on the right Agent container using platform-supported mechanisms. Setting `DD_CONTAINER_EXCLUDE_LOGS` on an application container does not mean the host Agent will read it.

## 10. Exclude logs of one container in a pod via annotation

When only a single workload needs an exception, annotations can express scope closer to the application.

Example Deployment with `app` and `debug-helper` containers:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  template:
    metadata:
      annotations:
        ad.datadoghq.com/debug-helper.logs_exclude: "true"
    spec:
      containers:
        - name: app
          image: registry.example.com/apps/checkout:v1
        - name: debug-helper
          image: registry.example.com/tools/debug-helper:v3
```

The manifest illustrates only relevant fields and is not complete for deploying a Deployment.

Key points:

- The annotation sits inside the Deployment's pod template.
- `debug-helper` in the key must match the exact container name.
- `logs_exclude` restricts scope to logs.
- The annotation value is the string `"true"`.

Pod exclusion annotations are documented by Datadog for Agent 7.45 and later. Using `ad.datadoghq.com/logs_exclude` without a container name scopes to logs of the entire pod. [Pod exclude configuration](https://docs.datadoghq.com/containers/guide/container-discovery-management/#pod-exclude-configuration).

Do not place the annotation only on the Deployment's top-level metadata and assume Pods inherit it. Inspect the actual created Pod.

### Log annotation is not a log-enabling config

An exclusion annotation decides to drop data. Configs like `ad.datadoghq.com/app.logs` or other log declarations determine source and collection method. They are two different things.

Log collection docs note that exclusions can take precedence over explicit log configs, including Autodiscovery or DatadogInstrumentation. Therefore, adding a new log config will not automatically override an existing exclusion. [Kubernetes log filtering](https://docs.datadoghq.com/containers/kubernetes/log/#filtering).

## 11. When AND conditions are needed: CEL on matching Agents

Starting with Agent 7.73, Datadog supports `cel_workload_exclude` to express exclusion conditions. Rules can use container name, image reference, and supported pod metadata. Pod labels require Agent 7.85 or later. [Advanced CEL exclusion](https://docs.datadoghq.com/containers/guide/container-discovery-management/#advanced-cel-exclusion).

Example dropping logs only for `debug-helper` in namespace `sandbox`:

```yaml
cel_workload_exclude:
  - products: [logs]
    rules:
      containers:
        - container.name == "debug-helper" && container.pod.namespace == "sandbox"
```

This is `datadog.yaml`-style configuration. Do not copy this key verbatim into chart values or Operator schemas if they require a different placement.

| Container | Namespace | Outcome of this CEL rule alone |
|---|---|---|
| debug-helper | sandbox | Drop logs |
| app | sandbox | Does not match this rule |
| debug-helper | production | Does not match this rule |
| app | production | Does not match this rule |

When multiple conditions must intersect, place `&&` inside a single expression. Multiple independent rules can widen the excluded set via OR, so line splitting is not merely cosmetic formatting.

### Validate structure before rollout

Current documentation provides the command:

```text
agent workloadfilter verify-cel < cel-rules.yaml
```

The input is a list of rule bundles in the format required by the command. Example `cel-rules.yaml` content for verification:

```yaml
- products: [logs]
  rules:
    containers:
      - container.name == "debug-helper" && container.pod.namespace == "sandbox"
```

Verify the command exists in your running Agent. Structurally or syntactically invalid CEL configs can cause the Agent to exit with an error; validate before broad rollout and confirm the Agent stays healthy after config changes.

The earlier regex include/exclude examples do not cover every interaction when combined with CEL. Pick an appropriate mechanism, document active rules, and test the real combined result; avoid stacking multiple mechanisms merely to patch an imperfectly understood condition.

## 12. Excluding metrics can affect integration checks

A container can be used by the Agent as the target for Autodiscovery integrations. When restricting metrics discovery, also check the checks serving that software.

For example, a Redis image generates high data volume and the team plans to exclude metrics for that image. Before applying, know whether cache dashboards and monitors rely on:

- Container resource metrics.
- Redis integration checks via Autodiscovery.
- Metrics emitted by the application.
- Cloud integrations or other collectors.

If critical data comes from a check that stopped being scheduled, reducing collection created an operational blind spot. Base policies on actual sources, not just image names.

### When you only want to reduce one type of metric

Excluding an entire container is a broad measure. If the goal is simply reducing a high-cardinality measurement set or an overly noisy check, inspect configuration on the integration or metric source itself.

Similarly, if you only need to drop repetitive health-check lines, dropping all container logs may discard application errors too. Pick a control point that fits the exact requirement.

## 13. Why container counts may not decrease

Some overall container/pod count metrics are unaffected by these filters, such as `kubernetes.containers.running` and `docker.containers.running`. Do not rely solely on total counts to judge whether a filter succeeded or failed. [Container counts and filtering](https://docs.datadoghq.com/containers/docker/#ignore-containers).

For example:

```text
Before:
10 containers running
Agent collects logs from 10 containers per current config

After:
10 containers still running
Agent collects logs only from 3 selected containers
```

The two numbers measure two different things: resource existence versus collection scope for one signal.

Nor should you assume billing drops proportionally to filtered containers. Billing for each product, metrics, logs, and other sources must be evaluated via actual account usage.

Kubernetes/OpenShift pause containers have dedicated default handling by the Agent. Keep default behavior unless you have an explicit observability need; do not broaden it just to make container counts match across screens.

## 14. Before-and-after verification with fresh data

### Build an expectation table

Create a set of sample containers covering kept, dropped, and similarly named cases:

| Sample | Metrics expectation | Logs expectation |
|---|---|---|
| checkout app | Keep | Keep |
| payment app | Keep | Keep |
| In-scope debug-helper | Per decision | Drop |
| Out-of-scope debug-helper | Keep if specified | Keep |
| debug-helper-extra | Keep | Keep |
| app with exclusion annotation | Per annotation and config | Per annotation and config |

If using a cluster-wide image policy, redefine "out-of-scope" meaningfully. Do not evaluate a rule against a goal different from what was written.

### Record the baseline

Record configuration, Agent/chart/operator versions, nodes, container identities, and timestamps. Confirm logs/metrics are arriving before attempting exclusion.

A container that produces no logs in the first place is not a good sample to prove log exclusion works.

### Emit a non-sensitive marker

Have the test container log an identifiable message with a bounded trial tag, for example:

```text
collection_filter_trial stage=after workload=debug-helper
```

Use synthetic data only, containing no secrets. Pick a time window after the filter takes effect and account for pipeline latency.

### Check both kept and dropped data

- Excluded samples stop producing new data along the targeted branch.
- Kept samples continue updating.
- Other metrics/logs do not vanish unexpectedly.
- Agent and critical checks remain healthy.
- Traces or DogStatsD are evaluated independently if still in use.
- Historical data is distinguished from data generated after the config change.

Collection filters do not delete data previously sent and stored. Overly wide query time ranges can trick you into thinking new logs are still arriving.

## 15. Troubleshooting when filters do not behave as expected

| Symptom | What to check |
|---|---|
| Failed to exclude image | Full image reference, regex, and actual registry |
| Excluded entire namespace unintentionally | Independent patterns mistaken for AND |
| Include did not restore logs | Global exclusion, annotation, or active CEL |
| No logs despite matching include | Logs enabled, log source, and discovery config |
| Only some nodes show new behavior | Agent rollout and effective config per node |
| Container count unchanged | Whether count metric is subject to the filter |
| Traces still arrive | Tracing path is outside Autodiscovery filters |
| Agent startup error after CEL | Structure, syntax, and supported version |
| Duplicate logs despite filtering | Multiple collection paths reading the same source |
| Important metrics missing | Metrics/global exclusion affecting integrations |

Steps to check Agent status and log collection are documented in troubleshooting docs. [Container troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

You can use environment-appropriate info commands to inspect Agent status and check configs. For instance, inside an Agent container, `agent status` and `agent configcheck` help inspect integration status and config; use the binary matching your installation. [Agent commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Do not use "no logs seen" as sole proof if the Agent has also lost connectivity. Prove that a kept sample still submits successfully during the same window.

When inspecting environment or configuration output, avoid putting API keys, headers, and credentials into shared reports.

## 16. Rollout and rollback of collection policies

A collection policy can remove signals used for alerting. Therefore, roll it out as an operational change with clear scope and evidence.

### Before rollout

- Identify owners of both the Agent and workloads.
- Agree on goals per signal.
- Save current configuration in config management.
- Check monitors/dashboards depending on data about to be dropped.
- Prepare sample cases and expectations.
- Validate syntax against Agent/chart/operator versions.

### Canary

Apply on a small observable scope. Confirm patterns match accurately and kept data keeps working.

For image-based rules, test both tags and digests if release pipelines can use either. For annotations, inspect actual Pods to verify exact container names and annotations.

### Expansion

Monitor ingestion, Agent errors, kept data, and alerts long enough to cover workload cycles. A daily cron job may not be verified during a few-minute test.

### Rollback

Restore the previous configuration at the authoritative management source and confirm new data resumes. Do not patch one Agent Pod temporarily while leaving the chart or Operator to reapply the old config.

Rollback does not recreate data never collected during the excluded window. Record timestamps so later investigators understand the gap.

## 17. Measuring impact while preserving investigability

For example, a team drops repetitive helper logs in sandbox while keeping application error logs.

Metrics to compare:

| Indicator | Meaning |
|---|---|
| Log volume by source | Did targeted data decrease? |
| Log error coverage | Can needed errors still be found for investigation? |
| Metrics and check health | Was any monitoring lost unexpectedly? |
| Agent CPU/memory | How did footprint change? |
| Kept workload count | Does policy cover the exact set needing monitoring? |
| Product usage | Input for evaluating real cost impact |

Keep time windows and load relatively comparable. Lower total log volume could result from lower application traffic rather than the filter.

Every policy should have an owner, rationale, scope, review date, and verification method. An image used for debugging today might become a production component needing logs next month.

Do not build an allowlist tied to a fixed release tag if the goal is tracking every application release. Conversely, if intended only for a specific test build, document expiration and change conditions explicitly.

## 18. Case study: helper loses metrics after reducing logs

A team wanted to cut repetitive `debug-helper` logs. They applied `DD_CONTAINER_EXCLUDE` by image. Log volume dropped, yet the helper resource dashboard and a related check stopped receiving new data.

### Root cause to recognize

The goal was logs only, yet configuration used global exclusion. That is a scope mismatch before needing to suspect network or Agent permission issues.

### Remediation plan

1. Document which data disappeared and which monitors were affected.
2. Replace global exclusion with the matching logs filter.
3. Check that no other annotation or rule still excludes metrics.
4. Test with a fresh log marker and updating metrics.
5. Expand per the team's rollout plan.

### Completion evidence

- Helper logs are no longer collected via the targeted path.
- Required helper metrics continue updating.
- Main app retains both logs and metrics.
- Critical checks operate normally.
- Configuration has an owner and lives in the authoritative source.

If helper traces still appear, that is not a logs filter failure. Decide separately whether tracing belongs in the change scope.

## 19. Policy design exercise

You manage a `payments` namespace and a `sandbox` namespace. Each application pod contains `app`, `proxy`, and sometimes `debug-helper`.

Requirements:

- Keep metrics for `app` and `proxy`.
- Keep `app` logs in both namespaces.
- Drop `debug-helper` logs only in `sandbox`.
- Do not lose `debug-helper` logs in `payments`.
- Leave tracing unchanged.
- Test both tagged images and digest-referenced images.

Produce:

1. A target matrix by container, namespace, and signal.
2. Configuration using annotations or an AND expression supported by your Agent version.
3. A test set of matching, non-matching, and similarly named cases.
4. An outcome table accounting for existing global rules and annotations.
5. A verification scenario confirming fresh logs and retained metrics.
6. A rollback plan and policy owner.

Explain why the string `name:^debug-helper$ kube_namespace:^sandbox$` fails the requirement to intersect two conditions.

A strong deliverable is a clearly scoped policy, configuration at the right layer, a test suite distinguishing kept versus dropped cases, and evidence that investigative data remains intact. Reducing collection only has value when the team can still answer essential operational questions.