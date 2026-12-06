# Separating API Calls from Target-Host Execution Tasks

## 1. Why Separate Them?

An Ansible playbook can manage hundreds of application servers, yet not every step needs to run on every server. Operations such as **reading a release manifest**, **fetching environment configuration**, **querying cloud metadata**, **checking a Kubernetes namespace**, or **retrieving an approved version list** belong to shared control-plane API interactions. By contrast, creating directories, installing packages, placing config files, starting services, and verifying file state belong on **managed nodes**.

If you put a global API call inside a play targeting `hosts: appservers`, Ansible may execute the exact same HTTP request once per host. Across 100 hosts, one shared GET task can trigger 100 redundant requests—adding latency, burning quota, slowing the pipeline, and risking inconsistent data if the API response changes mid-rollout.

Practical principle:

> **Call APIs only as many times as needed, from where network access and credentials belong; then distribute the validated result to tasks that truly run on target machines.**

This lesson belongs to the **Performance** chapter of the Ansible infrastructure configuration management track. It brings together inventory, playbooks, `ansible.builtin.uri`, Jinja2 variables, task delegation, roles, Ansible Vault, and pre-change checks for consistent multi-host operations.

After this lesson, you can:

1. Classify global API calls, per-host API calls, and managed-node configuration tasks.
2. Choose between `hosts: localhost`, `delegate_to`, `run_once`, and `serial` without generating redundant calls.
3. Store API data via `set_fact` on the orchestrating host and consume it safely via `hostvars`.
4. Structure a playbook into a **single API-read stage** followed by a **batched host-apply stage**.
5. Limit concurrency, avoid rate limits, handle retries safely, and preserve idempotency.
6. Measure real performance, pinpoint bottlenecks, and avoid trading speed for security risk.

## 2. Identifying Three Task Categories

| Task Category | True Unit of Work | Examples | Preferred Design |
|---|---|---|---|
| **Rollout-wide API call** | Once per release or environment | Fetching production release metadata, checking environment policy | Dedicated `hosts: localhost` play or gateway play |
| **Per-host / per-resource API call** | Once per genuinely distinct resource ID | Reporting individual server status, fetching per-host config | Per-host task with concurrency limits, or bulk API if supported |
| **Managed-node task** | Once per host requiring changes | Installing packages, templating configs, checking/restarting services | `hosts: appservers` play with appropriate modules |

Do not over-optimize by forcing **every** API call to run once: if an endpoint returns host-specific configuration, one shared response is insufficient. Conversely, never multiply global API calls just because an inventory lists many hosts. The right call count matches the **business granularity of the resource**.

### 2.1. Four Dimensions to Evaluate

- **API request count** and duplicate requests for the same data key.
- **API time**: DNS, TLS handshake, response wait, JSON parsing, and retries.
- **Host configuration time**: SSH/WinRM round-trips, module execution, file transfers, reboots, and health checks.
- **Operational impact**: rate limits/HTTP 429s, timeouts, resource quotas, concurrency, and version consistency.

With \(N\) hosts, calling a metadata endpoint per host generates roughly \(N\) requests. When an API provides **a shared immutable manifest**, moving it into a single orchestration play cuts metadata requests down to **one**. That cuts request volume, **not necessarily total pipeline time by a factor of \(N\)**: Ansible already runs hosts in parallel, and host tasks, network, locks, or API caching still shape wall-clock time.

### 2.2. Avoid Optimizing the Wrong Target

A fast API called 500 times can still overload a control plane. Meanwhile, copying a huge file to 500 machines may be a completely separate bottleneck. Measure before adjusting `forks`, `strategy`, or caching; if reboots dominate runtime, eliminating redundant API requests alone will not fix total latency.

## 3. Understanding Execution Placement in Ansible

```mermaid
flowchart TD
    C[Control node / Execution Environment] --> P[Orchestrating playbook]
    P -->|Play 1: hosts localhost| A[Read shared API, validate metadata]
    A --> F[set_fact on localhost]
    F -->|hostvars localhost| H[Play 2: managed hosts]
    H --> H1[app01: configure / verify]
    H --> H2[app02: configure / verify]
    H --> H3[app03: configure / verify]
    G[Secret store / Vault] --> A
```

The **control node** is where `ansible-playbook` executes. In Controller/AWX, the job's `localhost` is usually the job's **execution environment**, not the operator's laptop. A **managed host** is a target listed in `hosts`. A **delegated host** is where a task executes when `delegate_to` is specified (such as `localhost` or a network gateway with API reachability).

Three easily confused patterns:

```yaml
# A: Runs on every appserver because it is inside hosts: appservers.
- name: Read API on each managed host
  ansible.builtin.uri:
    url: https://release.example.test/api/v1/current
    method: GET
  # With 50 hosts, this can call the API 50 times from 50 hosts.
```

```yaml
# B: Runs on the controller, yet STILL once per host.
- name: Read API from control node for each selected host
  ansible.builtin.uri:
    url: https://release.example.test/api/v1/current
    method: GET
  delegate_to: localhost
  become: false
  # With 50 hosts, this can still run 50 times on localhost.
```

```yaml
# C: When the API returns shared info, isolate it in a dedicated play.
- name: Read release metadata once
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Request release metadata
      ansible.builtin.uri:
        url: https://release.example.test/api/v1/current
        method: GET
      changed_when: false
```

Pattern C expresses the intent "read global metadata once" most clearly. Pattern B remains valid when an API must be queried **per host** but managed hosts lack direct API access. `delegate_to` changes **where execution happens**, not **how many hosts the task loops over**.

### 3.1. When to Use a Gateway Instead of `localhost`

If the control node lacks network routing to a cloud API or registry while an `api_runner` host on the management network has access, run a **separate play `hosts: api_runner`** for global lookups. When only one task inside a larger play needs the gateway, `delegate_to: api_runner` works, provided you verify call count and variable context.

Note: `ansible.builtin.uri` runs in the POSIX environment executing the module. When making HTTP requests **from a Windows managed host**, use the appropriate Windows module such as `ansible.windows.win_uri`. Connecting via WinRM does not automatically translate POSIX modules into Windows modules.

## 4. Designing the Boundary Between API and Target-Host Tasks

To keep the two stages decoupled yet cleanly linked:

1. **Read metadata:** a play on `localhost`/gateway using least-privilege API credentials.
2. **Validate schema and values:** verify HTTP status, version format, data types, and port bounds; never accept arbitrary JSON blindly.
3. **Store the approved snapshot:** save a fact on the orchestrating host so downstream hosts consume the **exact same snapshot**.
4. **Apply on managed nodes:** `file`, `template`, `copy`, `package`, `service`, etc. apply the snapshot to reach desired state.
5. **Verify final outcome:** read deployed files or health checks on target hosts, recording per-host status without leaking secrets.

For **non-secret** metadata, store it via `ansible.builtin.set_fact` on `localhost` and read `hostvars['localhost']` in subsequent plays **within the same run**. This fact is not durable storage across separate jobs. Do not add `cacheable: true` purely for speed without clear TTL, access control, and staleness policies.

### 4.1. Illustrative Project Layout

```text
ansible-api-performance/
├── inventory/
│   └── staging.yml
├── playbooks/
│   └── deploy-with-api.yml
└── README-internal-project.md  # Illustrative filename only; not created here.
```

Inventory for `appservers`:

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
        app03.example.test:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: ansible_deploy
```

These IPs are documentation placeholders, not live hosts. Real lab execution requires valid SSH/WinRM connectivity, trusted host keys, and `become` privileges for writing under `/etc`.

### 4.2. Release API Contract

Assume an **approved** internal endpoint returns JSON:

```json
{
  "version": "1.8.3",
  "http_port": 8080,
  "feature_enabled": true
}
```

This is a **hypothetical response**, not live retrieved data. The API supplies shared metadata for one environment. In real operations, release-approval policy belongs in CI/release management and a protected endpoint rather than letting every managed host independently query `latest`.

## 5. Complete Playbook: One API Read, Multi-Host Config Rollout

This example puts **two plays** in one file. Play 1 queries the API on the control node, validates the payload, and saves `approved_release`. Play 2 distributes that exact metadata uniformly to the application servers.

To avoid hardcoding credentials, the token is injected via `RELEASE_API_TOKEN` **by your CI secret store or equivalent secure mechanism**. URLs, accounts, and hosts here are placeholders: no live API exists at `release.example.test`.

```yaml
# playbooks/deploy-with-api.yml
---
- name: Resolve approved release once on the control node
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    release_api_url: https://release.example.test/api/v1/approved/staging
    release_api_token: "{{ lookup('ansible.builtin.env', 'RELEASE_API_TOKEN') }}"

  tasks:
    - name: Require an API token injected by the trusted runner
      ansible.builtin.assert:
        that:
          - release_api_token | length > 0
        fail_msg: Release API credential is missing
      no_log: true

    - name: Read approved release metadata
      ansible.builtin.uri:
        url: "{{ release_api_url }}"
        method: GET
        headers:
          Accept: application/json
          Authorization: "Bearer {{ release_api_token }}"
        status_code: 200
        return_content: true
        follow_redirects: none
        validate_certs: true
        timeout: 30
      register: release_response
      changed_when: false
      check_mode: false
      no_log: true

    - name: Validate release metadata before sharing with hosts
      ansible.builtin.assert:
        that:
          - release_response.json is defined
          - release_response.json is mapping
          - release_response.json.version is defined
          - release_response.json.http_port is defined
          - release_response.json.feature_enabled is defined
          - release_response.json.version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - release_response.json.http_port is integer
          - (release_response.json.http_port | int) >= 1024
          - (release_response.json.http_port | int) <= 65535
          - release_response.json.feature_enabled is boolean
        fail_msg: Release API returned invalid or incomplete metadata
      no_log: true

    - name: Store only approved non-secret settings for downstream hosts
      ansible.builtin.set_fact:
        approved_release:
          version: "{{ release_response.json.version }}"
          http_port: "{{ release_response.json.http_port }}"
          feature_enabled: "{{ release_response.json.feature_enabled }}"

- name: Apply the same approved release settings to appservers
  hosts: appservers
  gather_facts: false
  become: true
  serial: 5
  vars:
    approved_release: "{{ hostvars['localhost']['approved_release'] }}"
  tasks:
    - name: Ensure application configuration directory exists
      ansible.builtin.file:
        path: /etc/demo-app
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render small non-secret release configuration
      ansible.builtin.copy:
        dest: /etc/demo-app/release.conf
        content: |
          version={{ approved_release.version }}
          http_port={{ approved_release.http_port }}
          feature_enabled={{ approved_release.feature_enabled | bool | ternary('true', 'false') }}
        owner: root
        group: root
        mode: "0644"

    - name: Read deployed configuration on each managed node
      ansible.builtin.slurp:
        src: /etc/demo-app/release.conf
      register: deployed_config

    - name: Check the deployed configuration matches approved release
      ansible.builtin.assert:
        that:
          - "('version=' ~ approved_release.version) in (deployed_config.content | b64decode)"
          - "('http_port=' ~ (approved_release.http_port | string)) in (deployed_config.content | b64decode)"
        fail_msg: Managed host configuration differs from approved release
```

**Actual data flow:**

1. `hosts: localhost` targets only one orchestrating host, so `uri` calls the metadata endpoint **once per playbook run**.
2. `register: release_response` captures the response in `localhost`'s context. `assert` validates the schema before exposing values downstream.
3. `set_fact` builds a **token-free** dictionary on `localhost`, accessible via `hostvars['localhost']['approved_release']` in subsequent plays during the same run.
4. `hosts: appservers` applies the configuration to each host. `serial: 5` batches hosts in groups of five without **re-running the initial API play**.
5. `copy` writes a small config file; `slurp` and `assert` verify the deployed file on each host. For larger or more complex configs, use `ansible.builtin.template` with a role Jinja2 file.

This example intentionally **does not** restart services, run database migrations, or deploy real binaries. Activating a new version requires health checks, service handlers, canary rollout, and rollback appropriate to your application. Mode `0644` is acceptable here only because the sample metadata contains no secrets; if secrets are present, restrict owner/mode, set `no_log`, and carefully manage copies on managed nodes.

### 5.1. Why Not Put `register` Directly Inside the `appservers` Play?

If an API task uses `delegate_to: localhost` and `register: release_response` inside a multi-host play, the registered result attaches to the **originating managed host** for that iteration—not automatically as a global fact under `hostvars['localhost']`. And if every host hits the endpoint separately, responses can diverge mid-rollout.

With a **dedicated `localhost` play**, `set_fact` has unambiguous scope, request count is independent of host count, and every batch uses one validated snapshot. This is much cleaner to maintain when metadata applies across the whole rollout.

### 5.2. Important Assumptions and Limitations

- `ansible.builtin.uri` parses JSON into `.json` when the response carries a JSON content type. If the API returns HTML, plain text, or an unexpected schema, `assert` must reject it.
- `check_mode: false` on a **read-only GET** allows the API call to run during `--check` so downstream tasks have data. Never set `check_mode: false` casually on mutating API calls or dry-runs will alter live state.
- `--check` on the host play has limitations: uncreated files will cause `slurp`/assertions to fail. Never treat dry-runs as a substitute for lab or staging tests.
- Passing `--limit appservers` **can exclude the `localhost` play**, leaving `hostvars['localhost']['approved_release']` undefined. When limiting target hosts, keep the orchestrating host in scope—e.g., `--limit 'localhost:app01.example.test'`—or split manifest resolution into an upstream pipeline step passed securely downstream.
- `lookup('ansible.builtin.env', ...)` reads environment variables on the **control node** during expression evaluation, not on managed nodes or delegated gateways.
- In Controller/AWX, `localhost` is the job's runtime; required Python packages, trust stores, and API network egress must exist inside that Execution Environment.

## 6. Running and Observing Both Stages

Illustrative commands on a control node with Ansible, real inventory, and system-injected credentials:

```bash
# Verify playbook syntax and target host resolution.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml --list-hosts

# Run in an authorized lab/staging environment.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml

# Re-run and observe changed counts to verify idempotency.
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

Observe both plays: in the `localhost` play, the GET task must run **once**; in `appservers`, every host must receive the identical version. Never enable `-vvv` to dump full responses when APIs involve tokens or sensitive metadata. Instead, log a non-sensitive `release version` in a separate `debug` task after validation and keep tokens masked.

If errors occur:

- **API play fails:** execution stops before touching any managed host; investigate DNS/TLS/auth/schema on the control node.
- **Host play fails:** the API payload is already verified, while files, SSH, `become`, or services on specific hosts had issues; focus on those hosts/tasks.
- **One batch fails:** `serial` limits blast radius so you can inspect status before continuing; splitting into two plays keeps the release version consistent for rollback/recovery.

**Consistency note:** a `set_fact` snapshot only lives for the current execution. A later job may fetch a newer release. For strictly reproducible redeployments, persist an **approved immutable release manifest** tied to a Git commit/build ID rather than repeatedly querying `latest`.

## 7. Watch Out for `run_once`, `serial`, and Actual Call Counts

Because Ansible runs tasks across hosts concurrently via `forks`, it is tempting to simply slap `run_once: true` onto an API task—yet that approach has caveats:

```yaml
# Snippet inside a play targeting hosts: appservers
serial: 5
tasks:
  - name: Read global API on the controller
    ansible.builtin.uri:
      url: https://release.example.test/api/v1/approved/staging
      method: GET
    delegate_to: localhost
    become: false
    run_once: true
```

This is an **illustrative snippet inside a play**, not a complete playbook. When a play sets `serial: 5`, `run_once: true` typically evaluates **once per batch**. Across 20 machines (four batches), the global API task may still run four times. That fits cases where each batch needs a fresh API check; it does not fit enforcing **one fixed approved version** across the entire rollout.

| Organization Pattern | Typical Global API Calls per Run | Remarks |
|---|---|---|
| Normal GET task under `hosts: appservers` | Scales with processed hosts | Causes duplicate calls and overload |
| `delegate_to: localhost` without `run_once` | Still scales with processed hosts | Moves execution location, not call count |
| `delegate_to: localhost` + `run_once: true` | Usually once per play batch | Depends on `serial`, strategy, and context |
| Dedicated `hosts: localhost` play before managed hosts | Once in the `localhost` play | Clearst choice for shared rollout metadata |
| Dedicated `hosts: api_runner` play targeting one gateway | Once on the gateway | Best when API is reachable only from management network |

**With `strategy: free`**, Ansible does not guarantee identical `run_once` semantics as `linear`; avoid relying on `run_once` to guard global actions under `free`. A separate play targeting one orchestrating host makes intent far clearer.

Furthermore, `run_once` **is not a distributed lock** across concurrent pipelines. Two independent jobs can still send duplicate POST requests unless protected by idempotency keys, locks, or CI/API concurrency limits.

### 7.1. When an API Must Run After Each Batch

Not every API belongs before the rollout. If an API **records per-batch completion** or updates a load balancer after a wave passes health checks, running once per batch makes sense. When doing so:

- Clearly tag which batch the API call represents; never reuse the same idempotency key across distinct batches.
- Confirm all hosts in the batch passed health checks first.
- Report success only for verified batches.
- Never report batch success if prior tasks failed or hosts were skipped via `--limit`.

For actions required once **after the entire rollout**, use a dedicated orchestration play at the end of the workflow or CI/Controller orchestration rather than relying on `run_once` inside batched plays.

## 8. When an API Returns Per-Host Data

Suppose a configuration API returns a different `http_port` per hostname. You **cannot fetch one global config and apply it everywhere**. Two approaches apply:

### 8.1. Prefer a Bulk/Batch API When Supported

An API may return a mapping across multiple hosts:

```json
{
  "hosts": {
    "app01.example.test": {"http_port": 8081},
    "app02.example.test": {"http_port": 8082}
  }
}
```

The `localhost` play calls the bulk endpoint **once or per page**, verifies the mapping covers all selected hosts, and saves it:

```yaml
# Illustrative task snippet inside hosts: localhost play.
- name: Save approved per-host mapping from validated API response
  ansible.builtin.set_fact:
    approved_host_config: "{{ bulk_response.json.hosts }}"
```

In the host play, each machine extracts **only its own slice**:

```yaml
# Illustrative task snippet inside hosts: appservers play.
- name: Confirm host has a configuration entry
  ansible.builtin.assert:
    that:
      - inventory_hostname in hostvars['localhost']['approved_host_config']

- name: Select only the current host's approved port
  ansible.builtin.set_fact:
    selected_http_port: >-
      {{ hostvars['localhost']['approved_host_config'][inventory_hostname]['http_port'] }}
```

This assumes `bulk_response` was already fetched and validated on `localhost`, including its `hosts` key. Before `set_fact`, verify the response is a mapping, has no duplicate hosts, ports have valid types/ranges, and no secrets are embedded in the fact. **A bulk endpoint is not automatically safe**: for very large inventories, add pagination, size bounds, or chunked requests per API contract.

If `groups['appservers']` contains 5,000 hosts while the job is scoped to 10, do not blindly query all 5,000 from the API. Scope requests cleanly according to approved targets and `--limit`.

### 8.2. Per-Host APIs Without a Bulk Endpoint

When every host genuinely needs its own request, you can call the API from the controller while capping concurrency:

```yaml
# Inside hosts: appservers, each host needs a distinct GET request.
- name: Read the policy for the current host through the controller
  ansible.builtin.uri:
    url: "https://policy.example.test/api/v1/hosts/{{ inventory_hostname | urlencode }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 20
  delegate_to: localhost
  become: false
  throttle: 2
  register: per_host_policy
  changed_when: false
```

`throttle: 2` caps **concurrent task executions within a single job**, not exact requests per second. If the API enforces a 10 req/s ceiling, implement proper rate limiting or paced batching. Concurrent jobs from other pipelines **do not share** this `throttle`.

`per_host_policy` is registered in the **originating managed host's context**, even though the HTTP call ran on `localhost`. That fits host-specific responses; do not mistakenly look for it under `hostvars['localhost']['per_host_policy']`.

### 8.3. Comparing Three Strategies for Per-Host APIs

| Strategy | Pros | Trade-Offs |
|---|---|---|
| Each host calls the API directly | No payload routing through controller | Every host needs network, CAs, credentials; hard to control shared quota |
| Each host delegates to `localhost`/gateway | Centralized credentials and egress; no API tokens on hosts | Still many requests; must manage `forks`, `throttle`, retries |
| Bulk API on `localhost` | Fewer requests, consistent snapshot, easy auditing | Large payloads; needs schema checks, pagination, mapping, trimming |

Choose based on batch-endpoint support, rate limits, payload size, and consistency needs. Never consolidate API calls if doing so risks applying one host's data to another host.

## 9. Optimizing Concurrency Without Creating New Bottlenecks

### 9.1. `forks`, `serial`, and `throttle` Operate Differently

| Control | Primary Scope | When to Use |
|---|---|---|
| `forks` or `-f` | Max parallel Ansible worker processes | Adjust task concurrency across hosts |
| `serial` | Host count or percentage per play batch | Limit blast radius, perform rolling deployments |
| `throttle` | Max concurrent task instances | Rate-limited APIs, restarts, or shared-resource operations |
| `run_once` | Selects one host in the active batch | Batch-level steps; does not replace a global orchestration play |
| CI concurrency / locks | Concurrent deployments/jobs sharing resources | Prevent overlapping jobs from mutating staging/cloud resources |

Example raising `forks` to roll out configurations faster:

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml -f 10
```

This is purely a task-scheduling knob and **does not guarantee proportional speedup**. If network bandwidth or control-node CPU saturates, higher `forks` can slow runs down. Against low-quota APIs or databases, higher `forks` can cause widespread failures.

A practical pattern: move **global API calls** into a `localhost` play unaffected by host count/`forks`; tune `serial` for safe rollouts and `throttle` for concurrency-sensitive tasks. Pick numbers from real measurements rather than universal rules of thumb.

### 9.2. Centralizing Access Does Not Mean Concentrating All Load Blindly

Routing all HTTP requests through `localhost` avoids distributing API tokens to managed hosts, yet can create bottlenecks at:

- Control node or execution environment CPU and network.
- Controller HTTP connection pools, proxies, firewalls, or DNS resolvers.
- API gateways seeing bursts from a single source IP.
- An `api_runner` gateway with constrained Python/SDK capacity or bandwidth.

For heavy per-host API traffic, use **bulk APIs**, bounded batches, keyed caching, or properly sized gateways. Avoid turning the control node into an unmeasured choke point.

## 10. Retries, Timeouts, and API Rate Limiting

Transient API errors can stem from DNS, TLS, gateways, quotas, or maintenance windows. Sensible retries improve resilience while adding requests and wait time. Always distinguish **read-only GET queries** from **state-changing requests**.

### 10.1. Bounded Retries for GET

```yaml
# Example task inside a hosts: localhost play.
- name: Read API health with a limited retry policy
  ansible.builtin.uri:
    url: https://release.example.test/health
    method: GET
    status_code: [200, 429, 503]
    validate_certs: true
    timeout: 10
  register: api_health_result
  retries: 3
  delay: 5
  until: api_health_result.status | default(0) == 200
  changed_when: false
  check_mode: false
```

Here `until` requires status 200 while treating 429 and 503 as retryable. If retries exhaust without 200, the task fails. `delay: 5` is a fixed pause—it **does not honor HTTP `Retry-After` headers** or implement exponential backoff with jitter; follow the API's documented rate-limit policy when stricter behavior is required.

**Even one API task in a `localhost` play can send multiple HTTP requests if retries occur.** When measuring, distinguish **task execution count** from **actual HTTP request count** and retries.

### 10.2. For `POST`, `PUT`, `PATCH`, and `DELETE`

If a resource-creation request succeeds server-side while the client times out waiting for the reply, retrying a `POST` can create a duplicate resource. Therefore:

1. Prefer dedicated Ansible modules with clear **desired-state** and idempotency semantics when available.
2. When using `uri`, use stable resource IDs and `PUT`/upsert only when the API truly guarantees idempotency.
3. If the server supports an **idempotency key**, generate a deterministic key per intended change and send the documented header.
4. After a timeout, query existing resource state before retrying a write.
5. Enforce CI concurrency/locks when multiple jobs could touch the same resource.

Never assume `run_once` or `throttle: 1` prevents two separate jobs from racing to create the same cloud resource; those controls only govern scope within a single Ansible run.

### 10.3. Timeouts and Job-Wide Runtime Limits

`timeout` in `ansible.builtin.uri` bounds each HTTP operation, whereas total pipeline runtime also includes DNS, retries, downstream plays, and reboots. Place limits across **multiple layers**: request timeout, retry count, CI job timeout, and maintenance windows. Never configure infinite retries; on prolonged API outages, failing cleanly beats hanging a rollout indefinitely.

## 11. Caching and Metadata Snapshots: Fast Yet Correct

Isolating global API calls into one play eliminates duplicate requests **within a job**. Caching can also cut requests **across multiple jobs**, at the cost of **stale-data risk**.

| Storage Option | Scope | Pros | Risks |
|---|---|---|---|
| Default `set_fact` in `localhost` play | Single Ansible run | Simple, auditable, no external store | Next job must call API again |
| Fact cache with `cacheable: true` and configured backend | Can span multiple runs | Cuts repeated requests if TTL/invalidation are sound | Stale data, access control, secret exposure in cache |
| Approved immutable release manifest | Per release/version | Exact reproducibility, auditability, rollback | Requires generation, signing, publishing, and protection |
| HTTP cache / ETag on gateway | Per resource/API headers | Saves bandwidth when API supports it | 304 returns no body; requires reliable cached copy |

### 11.1. Why Not Set `cacheable` Everywhere?

For mutable APIs, `set_fact: cacheable: true` does not automatically invalidate on business release changes. If a later job reuses cached metadata after a new release or rollback, hosts can receive the wrong version. Fact caches can also persist sensitive info across runs.

Enable caching only once you define:

- Cache keys scoped by environment, app, resource, and version where needed.
- Clear TTL or explicit invalidation triggers.
- ETag, version, timestamp, or digest checks from the API to catch stale data.
- Read/write ACLs, data protection, and behavior on cache failure.
- Rollback rules if a cache holds a revoked version.

**Passwords and tokens must never be stored in fact caches** just to save a request. Short-lived runner tokens or workload identities requested on demand and kept out of outputs are far safer.

### 11.2. Using Approved Manifests for Reproducible Redeployments

When a CI pipeline resolves release metadata in one job and deploys in **another job**, `set_fact` from the first job does not carry over automatically. Use a **validated, non-secret manifest artifact** or platform-provided output passing.

Example manifest:

```yaml
# release-lock.yml - illustrative data produced by a release workflow.
---
application: demo-app
environment: staging
version: "1.8.3"
http_port: 8080
feature_enabled: true
```

The downstream deployment job must verify that the manifest matches the intended commit/build, environment, and approval state. When referencing binary artifacts, record and verify **SHA-256 artifact checksums**; add signatures/provenance where source authenticity is required. Never treat an arbitrary editable YAML file as sufficient proof of approval.

### 11.3. One Snapshot for the Entire Rollout

In multi-batch deployments, re-querying `latest` between batches can leave half the fleet on config A and half on config B. Isolating the API play before rollout—or using an approved release lock—establishes a **consistent baseline**: every host in that run gets the exact same data.

If a business case explicitly requires live per-batch config updates, document that as a different policy rather than pretending the rollout is atomic across a single version. Version tags and audit logs must verify what each batch received.

## 12. Measuring Performance Before and After Changes

### 12.1. Establishing a Baseline

Record a controlled run capturing:

- Host count, batch count, `forks`, strategy, `ansible-core` version, and execution environment.
- Total playbook duration; dedicated API task duration and heaviest host tasks.
- API request and retry counts, HTTP 429/5xx errors, median latency, and tail latencies.
- API payload size, hosts successfully configured, and `changed` task counts.
- Control-node/gateway bandwidth and CPU load if bottlenecks are suspected.

Measure overall runtime in a suitable shell (Linux/macOS):

```bash
time ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

To inspect per-task timing, use **`ansible.posix.profile_tasks`** if `ansible.posix` is installed and compatible with your runtime:

```bash
ansible-doc -t callback ansible.posix.profile_tasks

ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventory/staging.yml \
  playbooks/deploy-with-api.yml
```

In Controller/AWX, inspect job events, per-task durations, and API gateway metrics. **Never turn on verbose full-response logging** just to capture timings, as headers/tokens/bodies may contain secrets.

### 12.2. Comparing Designs Without Guessing Speedups

| Metric | Per-Host API Design | Separated Global API Play Design |
|---|---|---|
| GET calls for a shared manifest (excluding retries) | Roughly \(N\) calls for \(N\) hosts | One call in the orchestration play |
| API credential placement | Every host, or controller when delegated | Centralized in orchestration runtime |
| Cross-batch consistency | May receive differing metadata versions | Identical snapshot across the whole run |
| API quota pressure | Scales with host count | Largely independent of host count |
| File-creation time on each host | Still required | Still required |
| Impact of `localhost` failure | Varies by design; may fail per host | First-play failure blocks deploy cleanly before touching hosts |

This is a **conceptual comparison**, not measured benchmark output. If the API uses caching and handles concurrent connections easily, wall-clock time of per-host calls might not equal \(N\) sequential requests, yet request count and quota usage still grow. Measure in a test environment before claiming specific percentage speedups.

### 12.3. Defining Evaluation Thresholds

A pipeline should meet operational targets: staying within API quotas, avoiding metadata drift across hosts, keeping HTTP error rates within bounds, finishing within maintenance windows, and showing minimal unexpected changes on re-runs. Achieving speed by **dropping checksum verification, disabling TLS checks, or granting broad admin rights** is never a valid optimization.

## 13. Security When Separating Tasks

Performance and security must be engineered together. Moving API calls to the control node/gateway **avoids distributing API tokens to every managed host**, yet concentrates high-value credentials in one place. Control both where they live and how they are used.

### 13.1. Protecting Credential Sources

In local development, load tokens from Ansible Vault via protected credentials. In CI, prefer secret stores/workload identities or short-lived job-scoped tokens. In Automation Controller, assign scoped credentials to Job Templates with RBAC, keeping secrets out of exposed `extra_vars` or EE images.

General rules:

1. Never commit plaintext tokens, private keys, or Vault passwords.
2. Never place secrets in URLs, CLI arguments, or shell scripts running `set -x`.
3. Set `no_log: true` on tasks handling `Authorization` headers or sensitive responses; log only sanitized status/request IDs.
4. Keep `validate_certs: true`; configure trusted CAs instead of disabling HTTPS verification.
5. Grant only `read release metadata` scope for GET jobs; such jobs need no rights to delete artifacts, create VMs, or edit cloud policies.
6. When using a gateway, audit SSH access to the gateway, Python/SDK versions, network egress, and secret delivery **on the gateway**.

### 13.2. API Calls on a Delegated Host Do Not Automatically Read Gateway Secrets

An expression like `lookup('ansible.builtin.env', 'TOKEN')` normally resolves on the **control node** when Ansible templates the task, even if `delegate_to: api_runner` is set. To use the gateway's identity, rely on gateway-specific credential/workload identity mechanisms or pass secrets via an authorized channel without embedding them in playbooks. Never assume `delegate_to` transparently shifts controller environment variables or secret stores onto the gateway.

### 13.3. Never Trade Correctness to Reduce Requests

Share only fields legitimately meant to be shared. API responses may vary by tenant, namespace, application, region, or host. Verify token scopes and response payloads; if one host receives another host's config, fewer requests will not make the system right.

When an entire rollout shares one snapshot, ensure it is approved, verified, and tagged with a version/digest. For sensitive decisions, verify provenance/signatures or controlled publishing sources.

## 14. Integrating the Two-Stage Pattern into CI/CD and Controller

### 14.1. Single Job with Two Plays

The simplest pattern when a pipeline runs a single Ansible invocation:

```mermaid
flowchart LR
    R[Commit and approval] --> J[Ansible job with credentials]
    J --> A[localhost play: API read + validate]
    A --> S[Snapshot in hostvars]
    S --> H[appservers play: apply via serial]
    H --> V[Health check / verify]
    V --> O[Job result and audit]
```

A Controller/AWX Job Template can launch `playbooks/deploy-with-api.yml` directly using the right Execution Environment and inventory. API credentials are injected into the job runtime, while Machine Credentials connect to managed hosts. When Controller injects tokens via custom credential types, ensure playbook expressions read the **exact configured variable or lookup**, rather than assuming an environment variable exists automatically.

Pros: `set_fact`/`hostvars` retains the snapshot inside the same process/job with no extra intermediate artifact. Cons: if a job aborts after reading metadata and gets re-launched later, a fresh run might fetch newer metadata; use an approved release manifest or pinned version whenever strict reproducibility is required.

### 14.2. Two Separate Jobs: Resolve Then Deploy

In larger pipelines, splitting **Resolve release** and **Deploy** into two jobs fits well because:

- The Resolve job only holds **API read** permissions and has no SSH credentials to touch managed hosts.
- The Deploy job receives only a **validated non-secret manifest** and may not even need the release API token.
- Approval gates and version/checksum audit evidence sit cleanly between the two stages.

Remember that `set_fact` inside Resolve **does not carry over** to Deploy. Export a trusted, signed/checksummed manifest or use pipeline output passing, and never let Deploy bypass the approved version by querying `latest` again.

### 14.3. Pre-Rollout Gates

Effective validation gates:

1. Lint and syntax-check playbooks and roles.
2. Contract-test API response handling with fixtures covering valid 200s, missing-field schemas, 401, 429, and 5xx.
3. Test in an authorized lab/staging environment against a real API, verifying request count and payload handling.
4. Run `--check` for supported modules without mistaking it for full API/file verification.
5. Roll out with canary/`serial` across managed hosts, verify final state, and keep a rollback plan ready.

When multiple pipelines run concurrently sharing an API quota or application/namespace, enforce pipeline concurrency limits; `serial` only batches hosts within **one play**, not across independent jobs.

## 15. Troubleshooting by Execution Layer

| Symptom | Possible Cause | Appropriate Check |
|---|---|---|
| API still called once **per host** despite `delegate_to` | `delegate_to` moves execution host, not host loop | Count requests; move global API into a `localhost` play |
| `run_once` still calls the API multiple times | Play uses `serial` or an incompatible strategy | Check batch count; use a single-host orchestration play |
| `hostvars['localhost']` lacks `approved_release` | API play was skipped/failed, or `--limit` excluded `localhost` | Check play host targets, `set_fact`, and job scope |
| `register` shows on appserver instead of gateway | `delegate_to` attaches `register` to the originating host | Use `hostvars[inventory_hostname]`, or a dedicated play/`set_fact` |
| Hosts receive different versions | Each host queried a mutable endpoint like `latest` | Snapshot metadata pre-rollout or pin release manifest |
| HTTP 429s after raising `forks` | API quota exceeded by concurrent calls | Cut duplicates, use bulk APIs, apply `throttle`/rate limits and safe retries |
| Retries create duplicate resources | Non-idempotent POST retried after server-side completion + timeout | Check resource state before retrying; use idempotency keys/dedicated modules |
| API is slow despite few Ansible hosts | DNS, TLS, gateway, proxy, token refresh, or slow endpoint | Measure latency where the module runs; check API gateway metrics |
| Works on `localhost`, fails on gateway | Different network/CA/SDK/credentials | Inspect the delegated host and its Python interpreter |
| Works on gateway, fails on controller | Execution Environment missing network/CA/SDK/token | Inspect job runtime, credentials, and egress |
| `--check` fails on `slurp` | File was never written in check mode | Assert only pre-existing state, or guard post-deploy assertions in check mode |
| `uri` lacks `.json` field | API returned text/HTML or error payload violating contract | Check status and `Content-Type`, validate schema before indexing |
| Fewer requests did not speed up deploy | SSH/module/reboot dominates runtime | Inspect per-task timings and host health, not just API counts |
| Next job cannot see previous job's `set_fact` | Facts do not persist automatically across separate jobs | Pass a non-secret manifest with provenance/digest |
| Cache serves data from an earlier deployment | Wrong TTL/invalidation/cache key | Purge bad cache, pin release version, fix cache policy |
| API token leaked in job logs | `debug`/callback/verbosity or raw artifact exposure | Restrict logs, use `no_log`, remediate leak, and rotate/revoke token |

### Diagnostic Workflow for "Ansible Is Slow"

1. **Classify the task:** global metadata API, per-host request, or host-local operation?
2. **Locate execution:** control node, delegated gateway, or every managed host?
3. **Count calls:** once per job, once per batch, or once per host, including retries?
4. **Measure timings:** separate HTTP latency from SSH/module execution time.
5. **Check errors and permissions:** TLS, HTTP 429/5xx, IAM/RBAC, timeouts, missing SDKs.
6. **Pick one verifiable optimization:** `localhost` play, bulk API, `throttle`, valid caching, or scaling runner capacity.
7. **Re-measure and verify correctness:** all hosts receive consistent configs, remain idempotent, leak zero secrets, and pass health checks.

## 16. Guided Hands-On Exercises

### Exercise A — Eliminate 120 Duplicate Requests

**Prompt:** A play with `hosts: appservers` covers 120 machines, each calling `ansible.builtin.uri` against the same URL returning the current release version. Policy requires **one** consistent version across the rollout. How do you redesign it?

**Hint:** Add an earlier `hosts: localhost` play to GET once, validate the response, and save via `set_fact`. Have `appservers` read `hostvars['localhost']` and deploy in batches rather than repeating GET per host.

### Exercise B — `delegate_to` Still Sends Many Requests

**Prompt:** An operator added `delegate_to: localhost` to an API task expecting 120 calls to drop to one, yet API logs still show ~120 requests. Why?

**Hint:** `delegate_to` only changes **where** the task runs. It still runs once per inventory host in the play. Use a dedicated `localhost` play or `run_once` with full awareness of `serial`/strategy.

### Exercise C — One API Call Per Batch

**Prompt:** A play sets `serial: 10` across 50 hosts, with an API task using `delegate_to: localhost` and `run_once: true`. Is the API guaranteed to be called only once?

**Hint:** No. Under `serial`, `run_once` can run **once per batch**. If you need one request per deployment, move it to a `localhost` play. If per-batch confirmation is actually intended by business logic, per-batch calls can be appropriate.

### Exercise D — API Returns Per-Host Policy

**Prompt:** An API returns a distinct port per host. Should you fetch only the first host's port and apply it everywhere just to reduce HTTP calls?

**Hint:** No. You need a validated `host -> port` mapping. Prefer a bulk API, or throttled per-host requests. Each host must receive only the data mapped to its own `inventory_hostname`.

### Exercise E — HTTP 429s After Raising `forks`

**Prompt:** A pipeline raises `forks` from low to high for speed. Per-host API calls start returning 429s and jobs drag out due to retries. Which layer do you tune?

**Hint:** Measure rate limits and call counts; distinguish global vs. concurrent quotas. Use bulk APIs if available, `throttle` to limit task concurrency or external CI/API rate limiting, and bounded retries per policy. Never just raise timeouts.

### Exercise F — CI Splits Resolve and Deploy into Two Jobs

**Prompt:** The Resolve job calls the API and runs `set_fact` successfully. The downstream Deploy job cannot find the variable in `hostvars['localhost']`. Why?

**Hint:** Two jobs are two separate Ansible processes. Standard facts do not carry over automatically. Pass a signed/verified non-secret release manifest or use platform outputs instead of re-querying `latest` after approval.

### Exercise G — Check Mode and Uncreated Files

**Prompt:** `--check` succeeds on the GET API step but fails at `slurp` because `release.conf` was never created. Is the API metadata broken?

**Hint:** Not necessarily. `--check` simulates changes without writing files. Separate assertions that only apply after live writes, or skip missing-file checks in check mode. Read-only GET APIs can remain enabled in check mode when genuinely non-mutating.

### Exercise H — Faster Yet Inconsistent

**Prompt:** A team caches API metadata for 24 hours for speed. Mid-day, a release is revoked, yet new jobs keep deploying the old metadata. Which layer failed?

**Hint:** Cache invalidation and release-approval governance. Enforce TTLs or manifest-version invalidation, a controlled source of truth, and revocation policies. Speed never overrides correctness or rollback safety.

### Exercise I — API Runs Once Yet Job Is Still Slow

**Prompt:** After refactoring, shared API requests dropped from dozens to one, yet total playbook runtime barely changed. What next?

**Hint:** Profile per task. The real bottleneck may be artifact downloads, package installs, service readiness waits, SSH handshakes, or reboots. Separating the API still helps quotas and consistency, while you now target the real time sink.

## 17. Pre-Production Operations Checklist

- [ ] Classified global APIs, per-host APIs, and managed-node tasks.
- [ ] Placed global API calls in a dedicated orchestration play with clear expected call counts.
- [ ] Evaluated interactions with `delegate_to`, `run_once`, `serial`, and active strategy.
- [ ] Verified module execution host, API network reachability, Python SDKs, and scoped credentials.
- [ ] Enforced valid TLS on GET APIs, validated HTTP status/schema, and kept tokens out of logs.
- [ ] Ensured shared host data omits unnecessary secrets and maps cleanly to target environment/hosts.
- [ ] Guaranteed consistent release versions/manifests across all hosts in a rollout.
- [ ] Handled `--limit` so the `localhost` play is not accidentally excluded.
- [ ] Accounted for bulk APIs, pagination, `throttle`, retry/backoff, and real rate limits.
- [ ] Protected mutating API calls with idempotency rather than blind retries on timeout.
- [ ] Defined TTL, invalidation, ACLs, and provenance for any cross-job cache or manifest.
- [ ] Measured API request counts and per-task execution times before and after, not just total runtime.
- [ ] Tested API 401, 429, 5xx, bad schemas, and network timeouts.
- [ ] Prevented `--check` runs from being mistaken for full live apply and verification.
- [ ] Put canary/rolling rollout, health checks, auditing, and rollback procedures in place.

## 18. Official Reference Documentation

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `delegate_facts`, `local_action`, and `run_once`.
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `linear`, `free`, `serial`, `throttle`, `run_once`, and `forks`.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP methods, status codes, TLS, responses, and check-mode limits.
- [Ansible — `ansible.builtin.set_fact`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html): runtime variables, `cacheable`, and precedence.
- [Ansible — Fact caching](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, caching, and data lifetime.
- [Ansible — `ansible.posix.profile_tasks`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html): per-task timing when the collection is available.
- [Ansible — Using Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): protecting sensitive data in playbooks and inventories.

When applying these techniques, always consult documentation for the **exact `ansible-core` and collection versions running in your project's Execution Environment**. Never assume a plugin or callback is present in a minimal `ansible-core` installation.

**Conclusion:** Improving Ansible performance is more than cranking up `forks`. When shared metadata is **fetched once on the control node or gateway**, validated, and distributed as a snapshot, playbooks eliminate redundant requests, respect rate limits, and keep configuration consistent across the rollout. Truly host-specific work still belongs on target hosts with proper concurrency limits, least-privilege credentials, and post-change verification. This approach makes multi-host automation **faster where safe, and accurate and reliable in every case**.
