# Reducing Fact Gathering or Using Controlled Caching

When an Ansible playbook runs against a few machines, the **Gathering Facts** step barely draws attention. Yet across an inventory of hundreds of hosts, connecting, probing the OS, and reading network, disk, and environment details on every host adds real cost. If a playbook only needs to create a directory or deploy a file from inventory variables, gathering full facts on every host can spend substantial time on work that never serves the deployment goal.

Conversely, disabling fact gathering completely without checking dependencies is also risky: a role may rely on `ansible_facts['os_family']` to pick package names, CPU architecture to pick an artifact, or network info to configure a service. **Proper optimization cuts unnecessary work while keeping data fresh and accurate enough for sound decisions.**

This lesson belongs to the **Performance** chapter of the Ansible infrastructure configuration management module. We combine inventory, playbooks, `ansible.builtin.setup`, roles, Jinja2 variables, fact caching, `--check` verification, and multi-host measurement to decide between **not gathering, gathering a subset, or reusing bounded cache data**.

After this lesson, you can:

- Explain what facts are and why fact gathering can increase execution time.
- Choose `gather_facts: false` when a playbook has no genuine dependency on discovered system data.
- Gather a minimal subset of facts with `gather_subset` or invoke `setup` selectively where needed.
- Configure a persistent fact cache such as `jsonfile` with a TTL policy and environment isolation.
- Detect stale facts and refresh or clear cache at the right time to avoid using outdated data for sensitive changes.
- Measure runtime and verify correctness before and after optimization instead of guessing.

## 1. What Are Facts and When Are They Gathered?

**Facts** are system details Ansible discovers from a host: operating system, architecture, network interfaces, RAM, CPU, virtualization, package manager, and various runtime attributes. On typical Linux/Unix hosts, this process usually uses `ansible.builtin.setup`.

When a playbook declares:

```yaml
---
- name: Playbook that gathers facts
  hosts: web
  gather_facts: true

  tasks:
    - name: Display OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Ansible gathers facts at the **start of the play** before running the main tasks. Across many hosts, this executes over the target connections; total time depends on network latency, host speed, connection plugin, `forks`, fact modules, and what is being queried.

Typical data structure after successful gathering:

```yaml
ansible_facts:
  os_family: Debian
  distribution: Ubuntu
  architecture: x86_64
```

This is a **logical example**, not live facts from a specific host. Available keys vary by OS, Ansible version, subset selection, and collector modules. Do not assume every host has `default_ipv4`, `mounts`, or `ansible_env` without verifying.

### Facts Differ from Inventory Variables

| Source | Examples | Source of Truth and Volatility |
| --- | --- | --- |
| **Inventory/`group_vars`** | `app_port: 8080`, `environment_name: staging` | Declared by administrators; no OS probing required |
| **Role defaults** | `service_name: demo-api` | Overridable configuration defaults |
| **Host facts** | `ansible_facts['os_family']`, `ansible_facts['architecture']` | Discovered; can change when a host changes image/OS |
| **Task-registered facts** | `register: probe_result` | Output of a specific task during the run |
| **User-defined facts** | `ansible.builtin.set_fact` | Computed/set by Ansible; not necessarily live OS observation |

The key distinction is that **inventory-supplied variables** do not require Ansible to invoke `setup`, whereas discovered system data generally requires a discovery step or an appropriate cache source.

## 2. Performance Impact of Fact Gathering

Suppose a play deploys a file across 200 VMs. If every host must perform full discovery first, you add hundreds of remote operations before the first configuration task even runs. Higher host counts do not necessarily scale time linearly since Ansible runs concurrently according to `forks`, yet connection overhead and host CPU/I/O still apply.

```mermaid
flowchart TD
    A["Playbook starts"] --> B{"Are facts needed?"}
    B -- "No" --> C["gather_facts: false"]
    B -- "Yes, only a few fields" --> D["gather_subset or targeted setup"]
    B -- "Yes, low-churn data and cache acceptable" --> E["Fact cache with TTL + refresh strategy"]
    C --> F["Configuration tasks"]
    D --> F
    E --> F
    F --> G["Verify state and measure results"]
```

Signs optimization may help:

- Gathering Facts accounts for a large share of task timing logs relative to total playbook time.
- Multiple plays targeting the same host group each gather full facts just to render templates from inventory vars.
- CI runners repeatedly run the same playbook against relatively static hosts.
- A role only needs `os_family` or `distribution` yet gathers extensive network/hardware facts.
- The environment has slow-connecting hosts, high network latency, or constrained host resources.

**Do not assume fact gathering is always the biggest bottleneck.** For many playbooks, real runtime is dominated by package downloads, cloud APIs, service restarts, DNS, or custom commands. Measure a baseline before turning gathering off.

## 3. Approach 1 — Disable Fact Gathering When Facts Are Unused

If tasks only need static configuration variables, you can disable the default gathering phase:

```yaml
---
- name: Create config directory from inventory vars
  hosts: web
  become: true
  gather_facts: false

  vars:
    demo_config_dir: /etc/demo-api

  tasks:
    - name: Create directory with fixed attributes
      ansible.builtin.file:
        path: "{{ demo_config_dir }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
```

Here, tasks do not read OS, architecture, network, or package manager facts. `gather_facts: false` skips automatic fact collection at play start, cutting unnecessary time.

**Warning:** this example creates/modifies a directory under `/etc` on the selected Linux hosts. Run it only on authorized lab/staging VMs. It will not run as-is on Windows because modules and paths differ.

### 3.1. Disabling Gathering Does Not Stop Every Module from Probing

Some modules contain their own environment detection logic. For example, `ansible.builtin.package` may automatically detect the package manager if required facts are absent; some service modules also detect the init system.

Therefore:

- `gather_facts: false` **only guarantees skipping the play's default gathering phase**.
- It does not guarantee the playbook never queries the host to identify the platform.
- Never disable gathering and expect variables like `ansible_distribution` to remain populated.
- If a role needs facts when gathering is off, supply valid data via a controlled `setup` task or redesign the role.

### 3.2. When Should You Avoid Blindly Disabling Facts?

| Situation | Facts Potentially Needed | Risk if Disabled |
| --- | --- | --- |
| Selecting packages by OS | `os_family`, `distribution` | Wrong package name or skipped branch |
| Selecting binaries by architecture | `architecture` | Wrong artifact selected |
| Network configuration | Interfaces, routes, `default_ipv4` | Wrong IP address or interface |
| Selecting disks/mount points | Filesystem/hardware facts | Operating on the wrong device |
| Virtualization-based conditionals | Virtualization facts | Running platform-inappropriate logic |
| Roles with implicit fact dependencies | Various keys referenced by the role | Jinja2 undefined error or wrong fallback |

Before optimizing, search playbooks and roles for `ansible_facts[...]`, `ansible_distribution`, `ansible_os_family`, and `when` conditions; external role dependencies may also rely on them.

## 4. Approach 2 — Shrink Fact Volume with `gather_subset`

When platform info is still needed without full discovery, use `gather_subset`:

```yaml
---
- name: Gather only the minimal facts subset
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Confirm OS type is known
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['distribution'] is defined
        fail_msg: "Minimal facts subset did not provide OS information"

    - name: Display OS information
      ansible.builtin.debug:
        msg: "OS family={{ ansible_facts['os_family'] }}, distro={{ ansible_facts['distribution'] }}"
```

Meaning of `['!all', 'min']` in the context of `setup` on Linux/Unix:

- `!all`: do not request all fact groups by default.
- `min`: keep the minimal group of facts needed for basic platform identification.
- Ansible may still need to run certain commands to populate this subset; actual savings must be measured on target systems.

Quote `'!all'` in YAML so it is not parsed as a YAML tag.

### 4.1. Gathering Network Facts Only When Needed

If a role needs specific network info, request the `network` subset via `setup`:

```yaml
- name: Gather network facts subset when needed
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
```

The `network` subset can contain many fields, and exact keys depend on the host, routing table, and tool versions. Never assume every host has an IPv4 default route. When accessing it:

```yaml
- name: Display default IPv4 if discovered
  ansible.builtin.debug:
    msg: "{{ ansible_facts.get('default_ipv4', {}) }}"
```

If empty, treat that as a signal to inspect your network assumptions rather than substituting arbitrary addresses.

### 4.2. `setup` `filter` Does Not Replace `gather_subset`

The `ansible.builtin.setup` module offers a `filter` parameter to **limit which fact keys are returned**:

```yaml
- name: Return only matching fact keys
  ansible.builtin.setup:
    filter:
      - ansible_distribution
      - ansible_os_family
```

Filtering returned fields does not necessarily skip the **cost of collecting the underlying data sources**. If your goal is to cut remote discovery work, prefer deliberate `gather_subset` choices and use `filter` only when restricting output size.

Do not apply Linux `setup` subset lists verbatim to Windows: Windows fact modules and sources (such as `ansible.windows.setup`) may support different subset names. Check your runtime collection/module documentation.

## 5. Approach 3 — Call `setup` Only on Hosts or Tasks That Need Facts

When a play covers multiple host groups but only one group needs OS details, turn off default gathering and call `setup` conditionally.

Example inventory:

```ini
[web]
web-lab-01 ansible_host=192.0.2.11
web-lab-02 ansible_host=192.0.2.12

[db]
db-lab-01 ansible_host=192.0.2.21
```

These IPs are from the documentation range. Replace them with real authorized lab VM addresses when testing.

**`playbooks/facts-on-demand.yml`**

```yaml
---
- name: Gather OS facts only for the DB group
  hosts: all
  gather_facts: false

  tasks:
    - name: Gather minimal facts on DB hosts
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - min
      when: inventory_hostname in groups['db']

    - name: Verify OS facts on DB hosts
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: "Missing OS facts on DB host"
      when: inventory_hostname in groups['db']

    - name: Report web hosts do not need facts
      ansible.builtin.debug:
        msg: "Skipping fact gathering for {{ inventory_hostname }}"
      when: inventory_hostname in groups['web']
```

In this example, `web` hosts skip OS discovery while `db` hosts gather minimal info. Never reference `ansible_facts['os_family']` on `web` hosts since `setup` was skipped there.

**Check group existence.** If a real inventory might omit `db` or `web`, guard access with `groups.get('db', [])`; the example assumes both groups are defined.

### 5.1. Document Role Fact Contracts

A well-designed role should state which facts it requires. For instance, a `database_base` role might require `ansible_facts['os_family']`; calling playbooks must gather the right subset or the role should validate requirements clearly.

A validation pattern:

```yaml
- name: Ensure role received required platform facts
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] is defined
      - ansible_facts['architecture'] is defined
    fail_msg: "This role requires OS/architecture facts to be gathered before running"
```

Placing this at the top of a role yields clear error messages instead of cryptic undefined-variable errors deep inside templates.

**Do not set fake defaults like `os_family: Debian` to paper over missing facts.** In multi-distro environments, that can silently send the role down the wrong execution branch.

## 6. What Is Fact Caching and How Does It Differ from `register`?

When gathering facts, Ansible populates keys such as `ansible_facts['distribution']`. If **fact caching** is configured, Ansible can store and reuse those values instead of running full discovery every time.

```mermaid
flowchart TD
    A["Play starts"] --> B{"Valid cache exists and gathering=smart?"}
    B -- "Yes" --> C["Load facts from cache"]
    B -- "No" --> D["setup gathers facts from host"]
    D --> E["Write to fact cache"]
    C --> F["Roles / templates consume facts"]
    E --> F
    F --> G["Verify freshness before sensitive tasks"]
```

Key distinctions:

| Mechanism | Contents | Default Lifetime |
| --- | --- | --- |
| `register` | Output of a specific task run | Scoped to job/playbook; does not create a persistent fact cache |
| `set_fact` | Host variables set by Ansible | Typically active only for the current run |
| `set_fact cacheable: true` | Ansible-set values marked cacheable | Can persist to later runs if a fact cache backend is configured |
| Facts from `setup` | Host-discovered data | Can be cached depending on config and gathering policy |
| Inventory vars | Inventory-provided data | Follows inventory source lifecycle, not a fact snapshot |

**Fact cache is not a permanent source of truth.** Cache entries can expire, be purged, vanish when ephemeral runners terminate, or hold stale data within the TTL window. Caching reduces work but introduces governance requirements around freshness, access control, and host identity.

### Default Memory Cache vs. Persistent Cache

In standard configurations, the default fact backend stores facts **in the Ansible process memory**; do not expect them to survive between two separate `ansible-playbook` invocations. A persistent backend like `jsonfile` or an organization-supported cache store is required to reuse facts across separate runs.

On ephemeral CI runners, filesystem caches stored in the workspace vanish with the job. If using a shared cache, evaluate concurrency safety and environment isolation before assuming net benefits.

## 7. Configuring a `jsonfile` Fact Cache with TTL

Example test project structure:

```text
performance-lab/
├── ansible.cfg
├── inventories/
│   └── staging/
│       └── hosts.yml
├── playbooks/
│   ├── report-os.yml
│   └── refresh-facts.yml
└── .ansible/
    └── fact-cache/
        └── staging/
```

**`ansible.cfg`** in the project root:

```ini
[defaults]
gathering = smart
fact_caching = jsonfile
fact_caching_connection = ./.ansible/fact-cache/staging
fact_caching_timeout = 1800
```

Settings explained:

- `gathering = smart`: Ansible can skip gathering facts again when a valid cache entry exists. When missing/expired, Ansible gathers facts per the active strategy and play.
- `fact_caching = jsonfile`: uses the JSON-file-backed cache plugin.
- `fact_caching_connection`: directory holding cache files; must exist with read/write permissions for the Ansible runner account.
- `fact_caching_timeout = 1800`: cache lifetime in **seconds**; 30 minutes in this illustration.

**A 1,800-second TTL is not a universal standard.** If hosts change network settings frequently, 30 minutes may be too long; if OS data rarely changes and gathering is expensive, a longer TTL might make sense. Base the TTL on the volatility of the facts your roles actually consume.

On a test Linux controller, prepare the cache directory:

```bash
mkdir -p .ansible/fact-cache/staging
chmod 700 .ansible/fact-cache/staging
```

Never commit the cache directory to Git. In your project's `.gitignore`, add:

```gitignore
.ansible/fact-cache/
```

**Security concern:** fact caches can contain hostnames, network addresses, mount points, process environment variables, and sensitive metadata. `jsonfile` **does not encrypt cached contents on disk**. Enforce strict directory ownership/ACLs, and control storage locations, backups, CI artifacts, and cleanup retention.

### 7.1. Playbook Consuming Facts with Caching Enabled

**`playbooks/report-os.yml`**

```yaml
---
- name: Report platform facts for web servers
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Verify platform facts are present
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['architecture'] is defined

    - name: Display platform details
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['os_family'] }},
          {{ ansible_facts['architecture'] }}
```

With `gathering = smart` and a persistent cache, the first run gathers facts, while subsequent runs can reuse cached data while valid. When testing, inspect Gathering Facts events and timings to confirm actual behavior on your Ansible version and cache backend.

**Do not assume a play's `gather_subset` guarantees an existing cache entry contains the exact keys you just added.** A cache populated earlier by another playbook with a narrower subset may lack fields a role needs. Always assert required keys and explicitly gather missing ones if needed.

### 7.2. Separating Caches for Staging and Production

If one controller manages multiple environments, use separate cache connections/namespaces or isolated backends. For example:

```text
.ansible/fact-cache/staging/
.ansible/fact-cache/production/
```

Two environments must never accidentally share a cache key like `web-01` if identical inventory names map to different VMs.

Cached entries are typically keyed by **the host identity Ansible uses**; if inventory aliases change or a VM is replaced, cache lookups can misalign. Use isolated caches, invalidation workflows, and reliable host identity tracking to avoid applying an old machine's facts to a replacement.

## 8. Managing Cache Freshness

Caching speeds up runs, yet stale data causes bad decisions.

| Fact Category | Volatility | Recommendation |
| --- | --- | --- |
| `os_family`, `distribution` | Rarely changes without OS rebuild/upgrade | Cacheable per policy, but refresh after OS changes |
| `architecture` | Usually stable over VM lifetime | Cacheable with proper host identification |
| `default_ipv4`, interfaces/IPs | Can change on network edits, reboot, VM replacement | Short TTL or fresh gather before network tasks |
| Mount/disk facts | Can change on volume attach/detach/resize | Gather fresh before disk/formatting actions |
| Memory/CPU facts | Can change on VM resize or host change | Refresh when configs depend on resource sizing |
| `date_time` | Stale almost immediately after capture | Never rely on cached time as current clock |
| `ansible_env` | Depends on user/session and process env | Do not assume freshness; handle sensitive vars carefully |

### 8.1. TTL Limits Age, Not Real-Time Accuracy

With `fact_caching_timeout = 1800`, Ansible may reuse facts within that window. A host could have had its network reconfigured two minutes ago while the cache remains valid by TTL. **A TTL is a stale-data risk tolerance policy, not a configuration-change event detector.**

For high-risk decisions like selecting a block device to format, discover and verify directly at task execution time regardless of cache validity.

### 8.2. Proactively Re-Gathering Before Sensitive Steps

Example before making network changes:

```yaml
- name: Gather fresh network details before modifying configuration
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network

- name: Verify default IPv4 information exists
  ansible.builtin.assert:
    that:
      - ansible_facts.get('default_ipv4') is not none
    fail_msg: "Unable to determine default IPv4; halting before network changes"
```

In real networking, verify interfaces, routes/gateways, and related conditions rather than a single key. Calling `setup` directly refreshes the requested fact subset instead of relying entirely on play-start cache.

### 8.3. Clearing Cache When Hosts or OS Change

You can use the meta task:

```yaml
- name: Clear cached facts for the current host
  ansible.builtin.meta: clear_facts

- name: Re-gather minimal facts
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - min
```

`clear_facts` clears cached facts and `ansible_facts` for the host per Ansible semantics. However, **it does not clear all in-memory host variables created by `set_fact` in the same run**; `set_fact` with `cacheable: true` can create both a high-precedence host var and a cacheable fact entry. With complex `set_fact` logic, do not treat `clear_facts` as a "reset every variable" button.

From the CLI, you can pass:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/report-os.yml --flush-cache
```

`--flush-cache` clears the fact cache within the scope Ansible processes for that run; it can affect multiple hosts/fact sets, not just a single key. Use it only when you understand its blast radius and re-gathering cost.

**After replacing a VM:** ensure inventory points to the new host, purge old cache entries/update host identity, and verify the SSH host key before trusting configuration data.

## 9. `set_fact cacheable: true` Has Distinct Benefits and Risks

`ansible.builtin.set_fact` can mark computed data as cacheable:

```yaml
- name: Persist determined application tier
  ansible.builtin.set_fact:
    app_tier: backend
    cacheable: true
```

With an appropriate fact cache backend, the value can persist across runs. Yet this is a **playbook-assigned value**, not an observed host truth. If inventory changes a host's role from `backend` to `frontend`, the stale cached value can become wrong.

Key points to understand:

- `set_fact cacheable: true` creates both a variable for the current run and a cacheable fact version with differing variable precedence.
- Cached computed data can conflict with updated inventory or role assignments.
- `meta: clear_facts` does not automatically erase the high-precedence host variable in the same run.
- Avoid caching passwords, tokens, private keys, or sensitive data just to reuse them in a later job.
- Never treat cached `set_fact` values as the sole truth for service status that should be verified live on the host.

When a value is defined in Git/inventory, it is usually better kept in **inventory vars or role defaults** rather than written to the fact cache. Caching fits expensive-to-discover data with clear freshness rules.

## 10. Fact Caching in CI/CD, AWX, and Automation Controller

CI and Controller typically run playbooks inside **Execution Environments** or ephemeral runners. A cache file existing during one job does not mean the next job will see it.

### 10.1. Ephemeral Runners

If each job spins up a fresh VM or container, a `jsonfile` cache inside the workspace disappears when the job exits (unless explicitly persisted). Therefore:

- Do not expect independent pipeline jobs to benefit from default `jsonfile` caching.
- Consider narrowing `gather_subset` or disabling gathering before building complex shared cache infrastructure.
- If cross-job caching is required, pick a CI-supported backend and access controls with clear TTL, isolation, and cleanup.
- Assess cache-poisoning risks when less-trusted jobs share a storage area.

Never upload fact caches as public Git/CI artifacts for "reuse" across pipelines. Caches can leak topology, IPs, environment variables, and internal metadata.

### 10.2. AWX / Automation Controller

Jobs running inside an EE manage filesystems and credentials differently from a personal terminal. Controller cache configuration must rely on **features and backends supported by your platform version**, never assuming a repo-local `./.ansible/fact-cache` path persists across jobs.

If AWX/Controller provides per-Job-Template/Inventory fact persistence, verify read permissions, retention policies, host identity mapping, refresh timing, and invalidation rules. Facts recorded by an earlier job are not automatically valid for newly provisioned dynamic-inventory VMs.

### 10.3. Keeping Sensitive Data Out of Cache and Logs

With Vault-encrypted tasks, Ansible decrypts secrets at runtime. **Vault protects files at rest; it does not encrypt everything placed into fact caches.** Never casually do:

```yaml
# Do NOT do this with real secrets!
- name: Wrong - storing token in fact cache
  ansible.builtin.set_fact:
    app_api_token: "{{ vault_app_api_token }}"
    cacheable: true
```

If a secret is truly needed in a later task, keep it scoped strictly to the current execution flow, apply `no_log: true` on sensitive tasks, restrict file permissions on hosts, and never configure persistent caching for it.

## 11. Measuring Baseline and Before/After Impact

A performance improvement is only meaningful when:

- Inventory/host subset, connection settings, `forks`, and execution strategy are identical.
- Playbooks, collection/role versions, and host states are equivalent.
- Both **Gathering Facts** duration and total wall-clock time are captured to confirm which phase improved.
- Final outcomes (files, services, key facts) are verified—not just shorter runtimes.
- Multiple runs are measured to avoid misleading conclusions from a single network anomaly.

On a Linux controller, you can run:

```bash
# Baseline: full gathering, no active cache
time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/baseline.yml --limit staging-web-01

# Optimized: minimal fact subset or policy-based cache
time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/report-os.yml --limit staging-web-01
```

This assumes `baseline.yml` was prepared with the same tasks as `report-os.yml` except with `gather_facts: true` and full default gathering. **You cannot compare two playbooks performing different tasks** and attribute the difference solely to facts; ensure remaining work is equivalent.

For per-task timing statistics, you can use the `ansible.posix.profile_tasks` callback if the collection is installed:

```ini
[defaults]
callbacks_enabled = ansible.posix.profile_tasks
```

This config merely illustrates one task-timing option; check callback/collection compatibility in your environment. Timing from a single run is easily skewed by network jitter, host load, SSH handshakes, or cache state.

### Sample Lab Results Table

| Test Case | Facts Gathered | Cache | Total Time (Self-Measured) | State Verification |
| --- | --- | --- | --- | --- |
| A — baseline | Default/full | Off | Record from run | PASS/FAIL |
| B — minimal | `!all, min` | Off | Record from run | PASS/FAIL |
| C — on demand | Only needed hosts/tasks | Off | Record from run | PASS/FAIL |
| D — cold cache | Per policy | On, cache miss | Record from run | PASS/FAIL |
| E — warm cache | Per policy | On, valid hit | Record from run | PASS/FAIL |
| F — expired cache | Per policy | On, expired entry | Record from run | PASS/FAIL |

Do not fill in fabricated seconds and present them as real results. Use actual measurements from a lab with representative hosts. When caching is enabled, also record observed cache hits/misses via task events or approved diagnostic logs.

## 12. Distinguishing Valid Optimizations from Risky Shortcuts

| Optimization | Potential Benefit | Risk | Control |
| --- | --- | --- | --- |
| `gather_facts: false` | Skips initial gathering phase | Missing OS/network facts | Audit roles, use inventory vars or targeted `setup` |
| `gather_subset` | Shrinks discovery scope | Missing keys required by tasks | Assert fact requirements, test multi-distro |
| Conditional `setup` | Only needed hosts gather | Wrong condition leaves roles without facts | Unit/integration tests and group checks |
| `setup.filter` | Limits returned keys | May not cut discovery cost | Distinguish `filter` from `gather_subset` |
| `gathering=smart` + persistent cache | Cuts repeat gathering on cache hit | Stale data used | TTL, invalidation, fresh checks before sensitive tasks |
| Long cache TTL | Fewer gathering runs | Stale network/disk/OS facts | Match TTL to workload volatility and change events |
| Cross-environment shared cache | Higher reuse, less cache infra | Host ID collisions and data leaks | Namespacing, RBAC, staging/prod isolation |
| Skipping health checks for speed | Shorter job duration | Unverified app readiness | **Never skip necessary checks** |

**The goal is not forcing the shortest possible runtime at any cost.** Re-discovering disk layout before a destructive operation costs far less than recovering from an outage.

## 13. Controlled Verification Lab

This practice requires one or more staging Linux VMs you manage, with working SSH/Ansible connectivity, and must never target production.

### 13.1. Create the Lab Inventory

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    web:
      hosts:
        staging-web-01:
          ansible_host: 192.0.2.31
        staging-web-02:
          ansible_host: 192.0.2.32
      vars:
        ansible_user: automation
```

These are documentation-range addresses, not live VMs. Replace them with valid host addresses and configure SSH keys and host fingerprints per policy before running.

### 13.2. Compare Two Read-Only Playbooks

**`playbooks/full-facts.yml`**

```yaml
---
- name: Report OS with full fact gathering
  hosts: web
  gather_facts: true

  tasks:
    - name: Print OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

**`playbooks/minimum-facts.yml`**

```yaml
---
- name: Report OS with minimal facts subset
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Print OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Verify scope and syntax, then run sequentially:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/minimum-facts.yml --syntax-check

time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/full-facts.yml --limit staging-web-01

time ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/minimum-facts.yml --limit staging-web-01
```

If `gathering=smart` and a persistent cache were already enabled beforehand, the second run may **no longer be a cold-host full-vs-subset comparison**. Use an uncached benchmark environment or deliberately clear/isolate cache before measuring without disturbing real pipelines.

### 13.3. Testing Cache with TTL

1. Create `.ansible/fact-cache/staging` accessible only to the runner user.
2. Enable `jsonfile` and `gathering=smart` as shown in Section 7.
3. Run `minimum-facts.yml` against the lab host with an empty cache; record runtime and Gathering Facts events.
4. Re-run while the cache is valid; observe whether `setup` is skipped and required facts are present.
5. Wait for the cache to expire or deliberately invalidate it in the lab; re-run and record runtime.
6. Compare evidence from each run: `os_family` output, changed/failed task counts, runtime, and cache status.

Do not "test refresh" by altering production OS or networks. You can use a shorter TTL in the lab, but verify expiration explicitly rather than guessing enough time elapsed.

## 14. Common Errors and Diagnosis

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `ansible_facts['os_family'] is undefined` | Gathering disabled while tasks still read facts | Enable minimal gathering or call `setup` beforehand |
| `gather_facts: false` still runs OS probes | Module auto-detects package manager/init | Inspect module behavior and dependencies |
| `setup.filter` gives negligible speedup | Only filters returned keys | Use `gather_subset` to shrink discovery scope |
| `jsonfile` cache not written | Directory missing or lacks permissions | Create directory, fix owner/ACL and config path |
| Cache works only inside one CI job | Ephemeral runner/container drops state | Use a persistent backend or minimize gathering |
| New host has facts from old machine | Reused `inventory_hostname`/cache key after VM rebuild | Clear cache, verify host identity and scope |
| Wrong network config after reboot | Stale `default_ipv4` from cache | Run fresh network `setup` before deciding |
| Package tasks fail after trimming subset | Role needs extra keys or auto-detection failed | Assert requirements and add needed subset |
| `set_fact cacheable` sends role down old branch | Cached computed logic is stale | Keep source of truth in inventory; add clear invalidation |
| Internal host metadata found in CI artifacts | Accidentally uploaded `.ansible/fact-cache` | Exclude from artifacts, enforce ACLs, handle incident |
| Benchmark fluctuates wildly | Network/host load, `forks`, or cache state changed | Hold conditions constant and repeat runs |
| Fast run yet application breaks | Skipping facts broke conditions or health checks were cut | Verify correctness and readiness after optimizing |

### Step-by-Step Investigation

1. Identify **which facts the playbook/role actually needs** by checking conditionals, templates, and modules.
2. Inspect host/inventory definitions and whether fact caching is active.
3. Test gathering directly with the minimal subset and verify required keys exist.
4. If staleness is suspected, purge/refresh cache **for the lab or target host** per policy.
5. Re-run the task/role and inspect actual host state.
6. Compare timings only after correctness is verified.

Avoid silencing undefined errors with `default(fake_value)` on facts governing permissions, networking, packages, or disks; doing so turns an early failure into silent misconfiguration on the host.

## 15. Pre-Production Checklist

1. Have you measured that **Gathering Facts** is actually a significant share of total runtime?
2. Have the playbook and all dependent roles/collections been audited for required facts?
3. Does `gather_facts: false` trigger extra module-level OS probing in package/service tasks?
4. Does `gather_subset` provide sufficient `os_family`, architecture, network, or other required facts?
5. Are critical fact keys validated via `assert` rather than assumed?
6. If caching is enabled, do TTL and invalidation rules reflect VM lifecycles, reboots, network, and storage changes?
7. Are staging/production and multi-tenant caches properly isolated?
8. Is the fact cache kept out of Git, CI artifacts, images, and unprotected backups?
9. Do CI/AWX runners/EEs actually persist caches across jobs as assumed?
10. Do benchmarks hold hosts, `forks`, connections, role/collection versions, and inputs constant?
11. Were `--list-hosts`, `--syntax-check`, and `--check` (where supported) executed before applying?
12. Are post-change health/readiness checks and a rollback/recovery plan in place?

**Practical takeaway:** if a playbook does not need facts, turning off gathering is the simplest win. If it needs a few facts, use `gather_subset` or targeted `setup`. Use persistent caching only when the time saved outweighs the operational overhead of managing freshness, security, and data consistency.

## 16. Hands-On Exercises

**Exercise 1 — Identify fact needs.** Review three playbooks: one creating a directory from inventory vars, one choosing packages by `os_family`, and one configuring an interface from `default_ipv4`. For each, choose `gather_facts: false`, minimal subset, or network gathering and justify your choice.

**Exercise 2 — Test minimal gathering.** On an authorized Linux lab VM, run `full-facts.yml` and `minimum-facts.yml` from Section 13. Keep host and conditions constant and record both Gathering Facts duration and total wall-clock time.

**Exercise 3 — On-demand for a single group.** Create an inventory with `web` and `db` groups. Invoke `ansible.builtin.setup` only on `db`; confirm `web` skips default gathering, `db` has `os_family`, and the play throws no undefined errors.

**Exercise 4 — The `filter` trap.** Try `setup.filter` returning only `ansible_os_family` and `ansible_distribution`. Compare with `gather_subset: ['!all', 'min']` to explain the difference between restricting output and reducing discovery work.

**Exercise 5 — Cache hit/miss.** Configure `jsonfile` with a short TTL in a restricted lab directory. Run a playbook twice and observe cache behavior. Clear the cache in the lab or wait for TTL expiry to observe a fresh gather.

**Exercise 6 — Stale facts after changes.** In a simulated IP address change scenario, explain why cached `default_ipv4` can be wrong. Write a network `setup` task before checking or applying connectivity configuration.

**Exercise 7 — `set_fact cacheable`.** Set a simulated logic value via `set_fact cacheable: true` and observe how it interacts with inventory values on a subsequent run. Explain why `meta: clear_facts` does not clear the high-precedence host variable in the same run.

**Exercise 8 — Designing for CI/AWX.** Suppose every job runs inside a fresh EE container. Explain why workspace `jsonfile` caching does not carry over automatically, and propose either subset optimization or a persistent backend with clear permissions, TTL, and namespacing.

### Self-Assessment Questions

1. How do facts and inventory variables differ in their data source?
2. Which phase does `gather_facts: false` skip? Does it guarantee modules will not probe the environment?
3. When is `gather_subset` better than disabling gathering completely?
4. Is `setup.filter` equivalent to `gather_subset` in discovery cost?
5. How does `gathering=smart` help when paired with a persistent fact cache?
6. How does the default memory cache differ from `jsonfile` across two separate `ansible-playbook` runs?
7. What does a TTL control, and why does it not guarantee fresh data?
8. Why shouldn't cached network or disk facts be used without verification before sensitive operations?
9. Does `meta: clear_facts` erase all variables from `set_fact cacheable: true` in the same run?
10. If two environments share the host alias `web-01`, what risk does a shared cache pose?
11. Why must a fact cache be protected even if passwords were not intentionally stored in it?
12. When benchmarking, which variables must be held constant for valid comparisons?

## Key Takeaways

- **Fact gathering has real cost**, especially with large inventories, slow connections, or multi-stage plays; measure before optimizing.
- **`gather_facts: false`** fits playbooks that do not use host facts; still audit module and role behavior.
- **`gather_subset` or conditional `ansible.builtin.setup`** retrieves only needed fact groups; `filter` only trims returned keys and does not necessarily reduce discovery cost.
- **Fact cache + `gathering=smart`** saves time on valid cache hits, but requires managing TTL, host identity, invalidation, and storage security.
- **Cache is not permanent truth**: before sensitive network, disk, or system operations, gather fresh facts and verify live host state.
- **Safety and correctness outrank speed**: isolate caches per environment, keep secrets/sensitive facts out of artifacts, test in staging, and preserve post-optimization health checks.
