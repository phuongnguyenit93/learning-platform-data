# Enabling Fact Caching and Controlling Data Freshness or Sensitive Data in Ansible

## 1. The Problem to Solve: Fast Yet Reliable Fact Retrieval

When running playbooks across multiple machines, Ansible typically gathers **facts** before regular tasks: operating system, version, architecture, network details, disks, or plugin-collected attributes. This data helps select modules, render configurations with Jinja2, and evaluate `when` conditionals—such as installing packages with `apt` on Debian or using another approach on a different platform.

Gathering facts from hundreds of machines has a cost: Ansible must connect, authenticate, and run work on every host. When facts change infrequently, a **fact cache** lets subsequent plays or runs reuse them without always performing a full gather. In return, stored data may become stale or contain sensitive operational information.

For example: at 08:00, Ansible gathers facts for `web01` and caches its network address, OS, and RAM. At 08:15, the machine gets a new IP and an additional disk. If a playbook at 08:20 reads cached facts instead of re-gathering, decisions based on `ansible_facts` may no longer reflect the current state. Cache lifetimes, gathering policies, and per-task requirements must be designed together.

After this lesson, learners will be able to:

- Distinguish in-memory facts, facts persisted across runs, and **inventory caches**.
- Enable fact caching with a suitable backend, configure TTL, and understand `gathering` and `gather_facts`.
- Verify whether a run used cached data or freshly gathered data, and actively refresh when needed.
- Understand the difference between gathered facts and variables created with `set_fact cacheable: true`.
- Protect sensitive facts in files/Redis, logs, backups, and pipelines; decide which data **should not be cached**.

**Principle:** caching optimizes reading data, but does not automatically guarantee facts are fresh, accurate, or safe. High-risk decisions must include rules to verify real state at the right moment.

## 2. What Are Facts and Where Do They Live?

### 2.1. Gathered Facts per Host

On a typical Linux machine, a play can enable gathering:

```yaml
---
- name: Inspect OS before configuring
  hosts: web
  gather_facts: true
  tasks:
    - name: Display OS family and architecture
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['os_family'] }},
          {{ ansible_facts['architecture'] }}
```

When `gather_facts: true`, Ansible runs fact gathering for the selected hosts before regular tasks, usually using `ansible.builtin.setup` on Unix/Linux. Facts are bound to **each inventory host** and accessed via the `ansible_facts` dictionary. Available keys vary by platform, collection, Ansible version, gathering method, and requested subsets.

For instance, `ansible_facts['os_family']` is useful for platform conditionals, while `ansible_facts['default_ipv4']['address']` may not exist if the host lacks a corresponding network setup or the gathering subset omitted it. When a field may be missing, check existence before accessing it:

```yaml
- name: Use IPv4 info only when available
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

Convenience variables like `ansible_distribution` and `ansible_os_family` may be injected from facts depending on compatibility settings. For clarity of source and reduced reliance on injection, this lesson prefers accessing `ansible_facts[...]`.

### 2.2. Distinguishing Three Easily Confused Data Types

| Data Type | What Does It Contain? | Where Does It Typically Come From? | Caching / Freshness |
| --- | --- | --- | --- |
| **Inventory** | Host/group lists, connection addresses, host/group variables | Static inventory, inventory plugins, or dynamic scripts | Inventory plugins may have an independent **inventory cache** |
| **Gathered facts** | OS, IP, RAM, network, hardware, target machine metadata | `setup`/fact gathering and fact plugins | Fact cache stores per host; requires TTL and gathering policy |
| **Runtime results** | `register`, `set_fact`, task output, derived data | Playbook tasks | Standard `register` and `set_fact` exist only for the run; `set_fact` can be cached when `cacheable: true` |

Inventory cache and fact cache **do not serve the same purpose**: inventory cache reduces queries to the host-list source; fact cache reduces data gathering **on** already-known hosts. Refreshing inventory does not ensure fresh facts, and clearing the fact cache does not force a dynamic inventory to re-query cloud APIs.

### 2.3. Usage Flow and When Data Becomes Stale

```mermaid
flowchart TD
    A["Play selects hosts from inventory"]
    B["Policy: gather_facts and gathering"]
    C{"Need to re-gather?"}
    D["Use gathered facts already in hostvars/cache"]
    E["Connect to target host and gather facts"]
    F["Update fact store and cache backend if enabled"]
    G["Task/role/Jinja2 reads ansible_facts"]
    H["Target host state changes after gathering"]
    A --> B --> C
    C -- "No" --> D --> G
    C -- "Yes" --> E --> F --> G
    G --> H
    H -. "Facts may be stale on next read" .-> D
```

Whether Ansible re-gathers depends on `gather_facts`, the `gathering` setting, existing data, the cache backend, TTL, and how facts are loaded. Not every task needs facts, and enabling caching does not mean Ansible automatically skips gathering in all cases.

## 3. Memory, Persistent Caches, and Backends

### 3.1. Default: In-Process Memory Cache

Ansible's default fact cache backend is `memory`. It stores facts in memory for the running process, which helps when a single playbook has multiple plays targeting the same host. Once `ansible-playbook` exits, data in the memory cache is gone and cannot be reused by a new process.

To share facts **across separate runs**, configure a persistent backend, such as:

- `ansible.builtin.jsonfile`: stores data as JSON files on the control node; simple for learning, yet requires managing permissions, disk usage, data age, and per-environment paths.
- `community.general.redis` (when the collection and dependencies are installed and configured): uses a Redis service for storage; requires securing authentication, connectivity, and record lifetimes.
- Other cache plugins depending on Ansible/collection version: each has its own options, size limits, expiration mechanisms, and sharing characteristics.

**A cache plugin is not a reliable database for business state.** It can be purged, expire, get overwritten by other runs, or be lost when runners/volumes are replaced.

### 3.2. Example Enabling `jsonfile` with a One-Hour TTL

Suppose a team is testing on a dedicated Linux control node where the operator account can create directories. The cache directory in this example holds generated runtime data, so it must have restricted permissions and stay out of Git.

```bash
mkdir -p /var/tmp/ansible-facts-lab
chmod 700 /var/tmp/ansible-facts-lab
```

**`ansible.cfg`** in the project directory that Ansible will load:

```ini
[defaults]
inventory = ./inventory.ini
fact_caching = jsonfile
fact_caching_connection = /var/tmp/ansible-facts-lab
fact_caching_timeout = 3600
gathering = smart
```

| Setting | Function |
| --- | --- |
| `fact_caching = jsonfile` | Selects disk-backed fact storage instead of memory. |
| `fact_caching_connection` | Storage location on the control node; must be writable and not carelessly shared. |
| `fact_caching_timeout = 3600` | Duration in seconds that cached facts remain valid: one hour. |
| `gathering = smart` | Allows Ansible to skip re-gathering on hosts that already have valid facts per caching policy. |
| `inventory = ./inventory.ini` | Selects project inventory, independent of the fact cache backend. |

Note that `ansible.cfg` follows specific search and precedence rules. An `ansible.cfg` sitting in the project directory **is not guaranteed to be used** if `ANSIBLE_CONFIG` is set or Ansible runs from elsewhere. Verify the active configuration:

```bash
ansible-playbook --version
ansible-config dump --only-changed
```

Verify the config file path being used and the three settings `fact_caching`, `fact_caching_connection`, and `fact_caching_timeout`. Never assume caching is enabled simply because an `ansible.cfg` file exists.

### 3.3. Caches and Playbook Execution Environments

With the `jsonfile` backend, each control node or runner may maintain **its own separate cache**. If CI spins up a fresh container per job without mounting a persistent volume, cache files from the previous job vanish. If multiple jobs share a directory, manage concurrent writes, hostname collisions, permissions, environment isolation, and Ansible versions. A centralized backend does not solve freshness by itself: it only changes how data is shared, while freshness still depends on when gathering occurred.

In particular, hosts sharing the same inventory name across two environments can cause confusion if a shared cache is not properly partitioned. The safe approach is separating backends/directories/namespaces by project, environment, owner, and security policy.

## 4. Relationship Between `gather_facts`, `gathering`, and Cache

Some users enable `fact_caching` and still see the `Gathering Facts` task on every run. That happens because **having a cache** and **the policy for when to gather** are two separate settings.

| Setting | Primary Meaning | Important Impact to Remember |
| --- | --- | --- |
| `gather_facts: true` | Allows fact gathering at play start | Whether gathering actually runs depends on `gathering` and existing cache |
| `gather_facts: false` | Skips automatic gather step at play start | Tasks can still see facts already in memory or cache; does not guarantee freshness |
| `gathering = implicit` | Common default policy: gathers when enabled on the play | Not optimized to reuse cached facts instead of gathering on each play |
| `gathering = smart` | Prefers skipping re-gather when valid facts already exist | Useful with persistent caching when some fact staleness is acceptable |
| `gathering = explicit` | Gathers only when the play explicitly requests `gather_facts: true` | Good when wanting stricter control over gathering timing |
| `ansible.builtin.setup` | Task that explicitly gathers facts at its call site | Can refresh facts right before a task needing current state |

**Do not interpret `gather_facts: false` as "disabling the fact cache."** It only disables the play's automatic gather step. If old facts are still loaded from cache, tasks referencing `ansible_facts[...]` will still use them, creating subtle bugs if engineers assume fresh data was collected.

Conversely, `gather_facts: true` combined with `gathering = smart` may **skip re-gathering** when the cache is still valid. When decisions require the latest information, add an explicit refresh step rather than assuming `gather_facts` alone is enough.

## 5. Practice: Writing Fact Cache and Reusing Across Runs

The example below uses two Linux hosts and a `jsonfile` cache backend. Simulated layout:

```text
ansible-facts-demo/
├── ansible.cfg
├── inventory.ini
├── collect.yml
└── consume.yml
```

**`inventory.ini`**:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deployer
web02 ansible_host=192.0.2.12 ansible_user=deployer
```

The `192.0.2.x` IPs are documentation-reserved addresses. To run for real, substitute reachable hosts with compatible Python/SSH and secure access permissions.

### 5.1. Gathering and Storing Facts

**`collect.yml`**:

```yaml
---
- name: Gather facts and store via configured backend
  hosts: web
  gather_facts: true
  tasks:
    - name: Record operating system info
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

Run:

```bash
ansible-playbook -i inventory.ini collect.yml
```

With `ansible.cfg` configured and `gathering = smart`, on the first run when no valid cache exists, Ansible gathers facts for each host and the backend stores the results. Do not manually edit cache files, because format, keys, and naming may change across plugins/versions.

### 5.2. Reading Back Without Actively Gathering

**`consume.yml`**:

```yaml
---
- name: Use existing facts from memory or cache backend
  hosts: web
  gather_facts: false
  tasks:
    - name: Verify facts exist for each host
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: >-
          No valid facts for {{ inventory_hostname }}.
          Re-gather before using.

    - name: Use info from fact cache
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} belongs to {{ ansible_facts['os_family'] }}"
```

Run in a separate `ansible-playbook` invocation:

```bash
ansible-playbook -i inventory.ini consume.yml
```

If the cache has been populated and the host has valid facts, `assert` passes; this illustrates **data remaining usable across runs**. If the cache does not exist, has expired, or the selected host was never gathered, the task reports missing facts. A cache miss should not be treated as a security or system failure; it is simply a signal to gather.

**Verification note:** `consume.yml` runs with `gather_facts: false`; it proves the play could read facts, **not that those facts reflect the host's state right now**. Measure data age and decide based on each task's requirements.

## 6. TTL, Freshness, and When to Refresh

### 6.1. TTL Is an Acceptance Limit for Stored Data, Not an Automatic Schedule

Suppose `fact_caching_timeout = 3600`. At 09:00, Ansible gathers `web01`'s facts and caches them. At 09:15, the host's IP changes. If a play only reads the cache at 09:20, `ansible_facts` may still hold the old IP. After 10:00, the cache is considered expired; **however, no background Ansible process automatically re-gathers at 10:00**. Fresh facts arrive only when an appropriate Ansible run gathers them again.

Even a successful gather does not guarantee absolute accuracy forever: host state can change immediately after sampling, modules may gather partially, or permissions may prevent reading system info.

| Context | Freshness Requirement | Recommended Approach |
| --- | --- | --- |
| Reporting OS info for mostly static inventories | Cached facts acceptable | Reasonable TTL; inspect snapshot timestamp if needed |
| Selecting roles by OS on stable machines | Caching usable with periodic check policy | Document OS baseline and refresh triggers on upgrades |
| Decisions relying on IP after network changes | Fresh info required | Re-gather relevant subset before deciding |
| Automating partitioning/formatting new disks | Very fresh verification required; high risk | Gather storage state directly and validate safety conditions |
| Security checks, incident response | Current data prioritized | Never decide based solely on unverified cached data |

TTL is a choice based on **data characteristics and operational risk**, with no single optimal number for every system. Longer TTLs reduce gather connections, yet widen the window where stale data may be read.

### 6.2. Re-Gathering with `setup` Where Needed

If a play normally relies on cached facts yet needs fresh system info before a critical task, gather deliberately:

```yaml
---
- name: Check OS with fresh facts
  hosts: web
  gather_facts: false
  tasks:
    - name: Re-gather minimal facts before selecting tasks
      ansible.builtin.setup:
        gather_subset:
          - "!all"
          - "min"

    - name: Verify OS family was retrieved
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined

    - name: Display newly gathered info
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ ansible_facts['os_family'] }}"
```

`gather_subset` limits gathering to the required fact groups. For instance, `!all` and `min` request the minimal set supported by `setup`; if you need IPs, disks, or mounts, select subsets providing that data. Gathering a new subset **does not wipe out all previously existing facts**: other fields from cache may still remain in context unless cleared.

If you want a genuinely clean fact set and an explicit re-gather, combine `clear_facts` with `setup`, while accounting for the impact on the cache for participating hosts.

### 6.3. Clearing Facts with `meta: clear_facts`

```yaml
---
- name: Refresh facts from scratch for web group
  hosts: web
  gather_facts: false
  tasks:
    - name: Clear old gathered facts from host and fact cache
      ansible.builtin.meta: clear_facts

    - name: Re-gather facts
      ansible.builtin.setup:

    - name: Confirm fresh info
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
```

`ansible.builtin.meta: clear_facts` removes gathered facts for hosts within play scope, including entries in persistent fact caches when configured. Because this modifies **cache records**, account for other jobs sharing the backend. It **does not clear** higher-precedence host-level variables created by `set_fact` in the current run, even if `set_fact` used `cacheable: true`; the next section explains why.

With `ansible-playbook`, `--flush-cache` can also clear the fact cache before execution. Its flush scope is generally broader than a per-host refresh task: verify the active backend, affected hosts, and job workflow before using it in shared environments.

**Difference from inventory:** `ansible-inventory --flush-cache` operates on the inventory/inventory-source cache, whereas `ansible-playbook --flush-cache` targets the playbook's fact cache. Do not treat the two commands as interchangeable ways to refresh data.

### 6.4. What Should Track Data Age?

A cache file's modification timestamp does not prove every field inside is fresh; different facts may have been produced at different times. Likewise, `ansible_facts['date_time']` (when present) reflects the host's clock at gather time, not a dedicated cache monitor or freshness guarantee.

In pipelines requiring freshness SLAs, record the timestamp of **successful** gathers along with host/source metadata in dedicated telemetry or tracking stores. If comparing clocks across hosts, account for clock skew. Before high-risk decisions, verify the target attribute directly rather than checking cache age alone.

## 7. `set_fact cacheable: true` Has Two Precedence Layers

`set_fact` normally creates a **host-scoped variable** usable in subsequent plays of the same run, without persisting across separate `ansible-playbook` invocations by default. Enabling `cacheable: true` makes Ansible also create `ansible_fact` data eligible for persistent fact caching:

```yaml
- name: Create data reusable when fact caching is enabled
  ansible.builtin.set_fact:
    app_release_channel: stable
    cacheable: true
```

A subtle pitfall is that `set_fact cacheable: true` creates **two representations** during the current run:

1. A higher-precedence host variable created by `set_fact`, used immediately in the current run.
2. An entry under `ansible_facts` with lower precedence, persisted for future runs if a persistent fact cache backend is configured.

Consequently:

- Calling `ansible.builtin.meta: clear_facts` clears the cached fact copy, **yet does not remove the higher-precedence host variable in the current run**.
- In a later run, the copy loaded from fact cache has a different precedence than the original host variable, so variables from other sources may override it.
- `cacheable: true` only enables caching when a supporting backend is configured; it does not make data permanent forever.
- Never put tokens, passwords, or credentials into `set_fact cacheable: true` just for convenience, as the data may be written to the backend and read by others.

**Remember:** `register` stores module output in a host variable for the current run, and **is not automatically persisted to the fact cache** like `set_fact cacheable: true`. If you genuinely need to persist task results across runs, design explicit storage, control TTL/permissions, and avoid turning the fact cache into a critical state store.

## 8. Sensitive Data Can Appear in Facts

Fact gathering on a machine can return far more than operators intend to consume. Depending on OS, plugins, and custom facts, data may include hostnames, private IPs, subnets, MAC addresses, interface names, mount points, disk sizes, software versions, usernames, or special environment details. If a cache is read without authorization, this data can help an attacker map internal infrastructure.

In particular, application environments sometimes hold **environment variables** or organization-authored custom facts. If they contain secrets, a gather pass or `set_fact cacheable` task can inadvertently persist sensitive data into the cache. Never assume that because you used `ansible-vault` to encrypt `group_vars`, decrypted data stored later in the fact cache is also encrypted.

### 8.1. Selecting What Data to Gather

If you only need OS family for conditionals, restrict gathering when appropriate:

```yaml
- name: Gather only minimal info needed for logic
  ansible.builtin.setup:
    gather_subset:
      - "!all"
      - "min"
```

`gather_subset` reduces gathered data, runtime, and exposure surface; however, **it is not a complete secrets filter**. Whether a subset contains sensitive details depends on the module, OS, and plugins. When using custom facts (`ansible_local`), review what your team's applications write out.

### 8.2. Controlling Backends, Access Permissions, and Lifecycle

| Risk | Control Measure |
| --- | --- |
| JSON cache files read by other users | Create dedicated directory with restricted permissions; verify permissions on generated files and Ansible account |
| Redis cache accessed over the network | Enforce ACLs, authentication, TLS where available, network isolation, and client restrictions |
| Two projects sharing one cache | Separate namespaces/backends/paths by environment and owner |
| Cache committed or uploaded with CI artifacts | Exclude cache directories from Git, backups, and unnecessary job artifacts |
| Data retained too long | Set policy-based TTLs, purge expired entries, and handle permission changes |
| Secrets printed in logs | Avoid bulk `debug var=ansible_facts`; apply `no_log: true` when tasks may expose sensitive data |
| Vault mistaken for protecting all runtime data | Vault only encrypts Vault-managed data at rest; protect the fact cache backend separately |

**`no_log: true` only restricts Ansible task output display; it does not automatically prevent fact caches from writing data.** If a value must not enter the cache, exclude it at the gathering source or redesign storage rather than merely hiding it from screen output.

When caching in CI, keep cache directories out of workspaces uploaded as artifacts or shared beyond project boundaries. If capturing host snapshots for auditing, store filtered, access-controlled copies in dedicated systems; never publish raw `ansible_facts`.

## 9. Cache Operations and Troubleshooting

### 9.1. Checklist Before Enabling Caching Across Many Hosts

1. Identify which facts playbooks actually use, freshness requirements, and target host groups.
2. Choose a backend matching control-node/runner lifecycles; design staging vs. production isolation.
3. Enable `fact_caching`, set `fact_caching_timeout`, and select `gathering` intentionally.
4. Verify Ansible reads the intended `ansible.cfg` and has cache write permissions.
5. Run gather in a test environment, observe subsequent runs, and verify expiration and explicit refresh.
6. Review stored data and logs to confirm no secrets are saved; configure file/backend permissions and retention.
7. For critical tasks, add explicit gather/verify steps right before making infrastructure changes.

### 9.2. Diagnosing Unexpected Fact Behavior

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Every run shows `Gathering Facts` | `gathering = smart` not enabled, no valid cache, or TTL expired | `ansible-config dump --only-changed`, cache path, gather policy |
| `gather_facts: false` still sees facts | Stale cache, facts gathered in prior play, or another source | Check last gather time; require fresh data conditions |
| `ansible_facts['os_family'] is undefined` | Not gathered yet, empty/expired cache, or overly narrow subset | Run appropriate `setup`; check host/interpreter |
| CI runs never see cache from previous run | Fresh runner, cache path not persisted, or different account | Check volumes, runner identity, and read/write permissions |
| Two control nodes report different facts | Snapshots in different backends/TTLs, plugin versions, or permissions | Compare configs, gather times, and fact sources |
| Network/disk changed yet facts remain stale | Using cached snapshot or facts gathered prior to change | Re-gather relevant subset; verify real state |
| `set_fact` variable still exists after `clear_facts` | Higher-precedence host variable persists in current run | Distinguish the two copies of `set_fact cacheable`; re-test in a fresh run |
| Cache fails to write | Missing path, permissions, full disk, uninstalled plugin, or misconfiguration | Check `fact_caching_connection`, backend, account, and runtime errors |
| Secret appears in cache despite `no_log` | `no_log` does not control fact storage | Purge and revoke exposed secret per policy; restrict gather/cache sources |

### 9.3. Metrics Worth Monitoring

- **Fact gathering duration** per host and total play runtime: did it drop after enabling caching?
- **Cache hit/miss rates and expirations** if exposed by the backend/plugin; otherwise measure gather duration and hosts requiring collection indirectly.
- **Fact age** compared to business requirements and host change windows.
- **Task failure rate due to missing or wrong facts**: `undefined`, wrong OS, or wrong network address.
- **Backend storage usage/permissions** and number of hosts with expired records.

Not all plugins report snapshot age or hit/miss counts natively. When freshness SLAs are required, record additional telemetry and maintain verification procedures.

## 10. Self-Check Exercise

**Scenario:** A group has 50 Linux machines. The control node uses `jsonfile` with `fact_caching_timeout = 7200` and `gathering = smart`. At 10:00, the system gathers facts for all hosts; at 10:30, one host increases RAM and changes its network address. Another job runs at 11:00 on that group.

1. Is the 11:00 job guaranteed to see the new RAM and IP? Why?
2. If a task needs to decide based on the latest RAM before modifying configuration, what step should be added?
3. Why does `gather_facts: false` not guarantee `ansible_facts` is empty?
4. What is the difference between `ansible-playbook --flush-cache` and `ansible-inventory --flush-cache`?
5. If a role runs `set_fact: {cacheable: true}` with an API token variable, where can problems arise? Does `no_log: true` fully solve it?
6. Why might a CI runner that creates a new container on every run miss cached facts even though `jsonfile` is configured?

**Suggested answers:** (1) No, the cache is still within TTL and `smart` policy may skip gathering. (2) Re-gather the appropriate subset with `setup` and validate critical values/conditions before changing anything. (3) Facts may already exist from cache or an earlier play. (4) The playbook flag targets the fact cache; the inventory flag refreshes the inventory source—two different data types. (5) The token may be persisted to the cache backend; `no_log` only suppresses task output, so sensitive data must be kept out of cache and sources/backends secured. (6) Container filesystems do not persist across jobs without properly managed volumes or artifact caches.

## References

- [Ansible — Caching facts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html#caching-facts)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — ansible.builtin.jsonfile cache plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/jsonfile_cache.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — ansible.builtin.set_fact module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Ansible configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
