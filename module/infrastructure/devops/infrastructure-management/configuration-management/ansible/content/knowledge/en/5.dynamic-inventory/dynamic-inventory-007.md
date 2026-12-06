# Managing Inventory Caching and Data Freshness in Ansible

## 1. Goal and Real-World Scenario

In infrastructure where many machines are automatically provisioned and destroyed, a static inventory file quickly goes stale. Ansible can retrieve hosts, groups, and related variables directly from external sources such as AWS EC2, Azure, OpenStack, VMware, NetBox, or asset management systems through a **dynamic inventory plugin**. However, querying the API on every run can be slow, hit request rate limits, incur costs, or suffer transient failures. Inventory caching reduces API calls, but simultaneously introduces the risk that **Ansible is operating against a host list from an earlier point in time**.

For example: an application host group has six instances at 09:00. At 09:02, autoscaling terminates one instance and launches two new ones. If Ansible still uses an inventory snapshot cached at 09:00, the playbook may keep trying to reach the terminated instance and remain unaware of the two new instances. Query-speed optimization must therefore go hand in hand with **data freshness** requirements.

After this lesson, learners will be able to:

- Distinguish dynamic inventory data from facts gathered from target hosts and recognize the cache layers that may exist.
- Configure an inventory plugin that supports caching, choosing a storage backend and TTL duration.
- Explain cache hits, cache misses, expiration, refreshes, and cases where the API has not yet reflected changes.
- Use appropriate commands to inspect inventory, proactively refresh, or invalidate cache for a plugin.
- Establish safe workflows when inventory may be stale, miss hosts, include deleted hosts, or differ across control nodes.

**Principle:** a cache is a copy of data for performance, not the single source of truth. Depending on the task, checking inventory freshness before running can matter more than saving a few API calls.

## 2. What Is Ansible Actually Caching?

### 2.1. Data Sources and Cache Layers

```mermaid
flowchart TD
    S["Source of truth: cloud API, CMDB, NetBox, VM management system"]
    I["Inventory plugin running on control node"]
    C{"Is inventory cache still usable?"}
    H["Cache hit: use stored snapshot"]
    M["Cache miss/expired/refresh: call API"]
    W["Store new snapshot per cache policy"]
    N["Build hosts, groups, and hostvars in Ansible"]
    P["Select hosts for playbook"]
    F["Connect to target hosts, gather facts if needed"]
    FC["Fact cache (if configured separately)"]
    S --> M --> W --> N
    I --> C
    C -- "Yes" --> H --> N
    C -- "No" --> M
    N --> P --> F --> FC
```

This diagram shows the typical model of a **plugin with caching support**. Each inventory plugin may handle APIs, cache keys, errors, and refreshes differently. Not all inventory plugins support caching, and a **custom inventory script** may have its own cache layer outside Ansible's direct control.

| Data type | Contents | Who creates it? | When can it go stale? |
| --- | --- | --- | --- |
| **Inventory source data** | List of VMs/instances, tags, groups, IPs, connection metadata | Inventory plugin/script calling cloud API or CMDB | After create/delete/tag/IP changes while cache is not refreshed |
| **Host/group variables** | Variables derived from metadata or supplied by `group_vars`, `host_vars` | Inventory plugin, vars plugins, and variable sources | When metadata changes, or other variable sources have separate cache/lifecycles |
| **Gathered facts** | OS details, network interfaces, package facts... | `setup` or fact-gathering modules running on target hosts | When host state changes after the most recent gather |
| **DNS/connection state** | DNS resolution, SSH sessions, auth tokens... | OS, client SDKs, connection plugins | Can become stale independently of inventory |

**Inventory cache differs from fact cache.** Inventory cache avoids re-querying the host list source; fact cache stores data gathered from individual hosts. Clearing or refreshing the fact cache **does not ensure** new cloud instances have been loaded, and refreshing inventory **does not automatically update all target host facts**.

### 2.2. In-Memory Cache vs. Persistent Cache

Ansible provides multiple cache plugins:

- `ansible.builtin.memory` stores data in memory for the **current execution**. A new Ansible run cannot rely on this cache to reuse data across processes.
- `ansible.builtin.jsonfile` stores data in files, enabling reuse across runs when paths, permissions, and cache lifetimes are suitable.
- Some other cache plugins can use centralized storage such as databases or key–value stores; persistence, sharing, and expiration depend on the specific plugin.

For inventory, **caching is disabled by default**; the default backend choice is typically memory if no other backend is specified. To reuse inventory data across jobs, enable caching on a supporting plugin and use a backend that persists across jobs. In CI systems that spin up a fresh runner per job, caches saved to an ephemeral filesystem may not survive to the next run.

## 3. Designing Cache Duration Around Required Freshness

### 3.1. TTL Is a Snapshot Usage Limit, Not When Data Changes

**TTL (time to live)** is how long a cache remains considered valid under the cache plugin's rules. For instance, `cache_timeout: 300` means the configured lifetime is **300 seconds (5 minutes)**. While valid, the inventory plugin can return stored data. Once expired or missing, the plugin can re-query the source and create a new snapshot.

Suppose at 10:00:00, Ansible queries and caches 20 hosts. A machine is deleted at 10:01:00; at 10:03:00 another playbook may still see the old hostname. Once expired and successfully re-queried, the snapshot can be newer. However:

- TTL is not a guarantee that new data will appear **within at most 300 seconds**. The source API may lag in reflecting changes, a query may fail, or no job may run to trigger loading new data.
- If the plugin/script has multiple cache layers or the cloud/CMDB itself returns delayed updates, effective staleness can exceed the TTL.
- TTL is a backend/plugin setting, not a guarantee that target machines will still exist or be reachable.

### 3.2. Balancing Freshness, Cost, and Stability

| Task type | Appropriate TTL tendency | Reason |
| --- | --- | --- |
| Finding new hosts for autoscaling or urgent deploys | Short, possibly requiring a refresh before the job | Hosts churn continuously; missing new machines hurts deployment scope |
| Routine configuration on a relatively stable cluster | Moderate, based on request counts and operational needs | Reduces API pressure while picking up changes in reasonable time |
| Time-insensitive reporting | Longer if business needs permit | Prioritizes speed and query cost |
| Permission revocation, incident response, emergency fixes | Re-check directly against source and verified target list | Cannot rely on snapshots that might miss hosts or include deleted ones |

**How to choose a TTL:** start from the operational requirement "how stale is inventory data allowed to be?", then measure API call duration, request limits, host churn rate, and source update propagation lag. For example, for a frequently changing staging cluster, a team might start with a **300-second** TTL and tune from metrics. That number is an example configuration, not a universal optimum for every organization.

If strict freshness is needed, inspect inventory directly before critical runs rather than simply lowering TTL very low; overly short TTLs can drive high API load and rate-limit errors.

## 4. Example: Enabling Caching for AWS EC2 Dynamic Inventory

Assume the control node has Ansible, the `amazon.aws` collection, and the Python SDKs required by that collection version installed. The operator has **read-only EC2 describe permissions** in the authorized account/scope via an IAM role or appropriate credentials mechanism. This example uses region `ap-southeast-1` and instances tagged `Environment=staging`.

### 4.1. Inventory Plugin File

Create `inventories/staging.aws_ec2.yml`. The name ends with `aws_ec2.yml` per the source recognition rules of `amazon.aws.aws_ec2`:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  "tag:Environment": staging

cache: true
cache_plugin: ansible.builtin.jsonfile
cache_connection: /var/tmp/ansible-inventory-project-a
cache_prefix: project_a_ec2_
cache_timeout: 300
```

Parameter meanings:

| Key | Purpose |
| --- | --- |
| `plugin` | Selects the inventory plugin that fetches hosts from EC2. |
| `regions` and `filters` | Narrows queried resources; results exclude hosts outside these conditions. |
| `cache: true` | Enables caching of inventory source data **if supported by the plugin**. |
| `cache_plugin` | Selects the backend; `jsonfile` allows the cache to persist across runs. |
| `cache_connection` | Directory path for the `jsonfile` cache backend on the control node. |
| `cache_prefix` | Key/filename prefix to reduce collision risk across different sources/configs. |
| `cache_timeout` | TTL in seconds; `300` equals five minutes. |

The cache path must be prepared in the runtime environment with write access for the Ansible user and restricted read access. The example below illustrates operations on a **Linux control node**; in CI/containers, choose a workspace path or dedicated volume:

```bash
mkdir -p /var/tmp/ansible-inventory-project-a
chmod 700 /var/tmp/ansible-inventory-project-a
ansible-inventory -i inventories/staging.aws_ec2.yml --graph
```

The `--graph` output shows the hosts and groups Ansible actually sees after plugin processing. Discovering hosts **does not mean** the control node has SSH/WinRM credentials or network reachability to them. If EC2 uses private IP addresses, the control node needs appropriate routing or a jump host/VPN.

> **Example limitation:** this syntax is specific to `amazon.aws.aws_ec2` and cannot be copied verbatim to every inventory plugin. Option names, SDK requirements, cache backends, and filter syntax must be checked against the running collection version.

### 4.2. Configuring Cache at the `ansible.cfg` Level

When supported by plugins, caching can be configured globally in `ansible.cfg` instead of repeating parameters in every source file:

```ini
[inventory]
cache = true
cache_plugin = ansible.builtin.jsonfile
cache_connection = /var/tmp/ansible-inventory-project-a
cache_prefix = project_a_
cache_timeout = 300
```

This is an **alternative approach**; you do not need to duplicate all cache settings inside the YAML file from section 4.1. Depending on the plugin, options inside the source file can override global defaults. Some plugins also accept environment variables, such as `ANSIBLE_INVENTORY_CACHE` or `ANSIBLE_INVENTORY_CACHE_TIMEOUT`. When debugging, inspect the effective configuration rather than looking at just one file.

You can inspect supported plugin and backend options with:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t cache ansible.builtin.jsonfile
ansible-config dump --only-changed
```

**Separate inventory cache from fact cache:** if no dedicated inventory backend is configured, Ansible may fall back to the configured fact cache backend. Sharing a backend makes troubleshooting harder and can cause a flush operation to wipe facts as well. In operational environments, consider separate paths/backends for inventory and facts.

## 5. Cache Hit, Cache Miss, Expiration, and Refresh

### 5.1. Understanding the Paths

| Scenario | Typical behavior of cache-enabled plugins | What to verify |
| --- | --- | --- |
| First run with no cache | Plugin queries source, builds inventory, and saves results if caching is enabled. | Credentials, host count, API timing, and cache write access. |
| Cache still valid | Plugin can return stored results to avoid querying the API. | Whether snapshot is too stale for the upcoming task. |
| Cache expired or key missing | Plugin normally re-queries the source. | Whether API is reachable and updated data matches filters. |
| Proactive refresh requested | Inventory is reloaded; plugin must support the refresh mechanism to bypass stale cache. | Reconcile against source of truth and query logs. |
| API fails when cache expires | Behavior varies by plugin: may fail, or may have a custom stale-fallback policy. | Do not assume fallback always succeeds cleanly. |

A **cache miss is not an error**: it simply means Ansible needs to fetch fresh data. A **cache hit is not a guarantee of accuracy**: it only means a stored copy was used per cache policy.

### 5.2. Inspecting and Requesting a Refresh from the CLI

With source `inventories/staging.aws_ec2.yml`:

```bash
# View the snapshot inventory currently provides
ansible-inventory -i inventories/staging.aws_ec2.yml --graph

# Request a cache refresh within the inventory command
ansible-inventory -i inventories/staging.aws_ec2.yml --flush-cache --graph

# Inspect hosts and variables after refresh (only where logs are protected)
ansible-inventory -i inventories/staging.aws_ec2.yml --list
```

Depending on the Ansible version and inventory plugin, `--flush-cache` forces a refresh/bypasses existing cache; **confirm whether your plugin honors refresh requests**. Depending on the backend, flushing can also affect other data sharing the same store, especially when inventory cache and fact cache share a backend. Do not treat this command as "deleting just one specific host" in every environment.

In real operations, run refreshes intentionally, record timestamps, before/after host sets, added/removed counts, and verify large changes against the source system. Avoid dumping `--list` output into public logs because hostvars may contain internal addresses, tags, metadata, or sensitive data.

### 5.3. `meta: refresh_inventory` Inside a Playbook

A playbook can ask Ansible to reload inventory using a meta action:

```yaml
- name: Refresh host list after provisioning step
  ansible.builtin.meta: refresh_inventory
```

This action triggers re-executing inventory sources, useful right after earlier steps provisioned or deleted machines. However, it has two limitations:

1. **It does not change the host set the current play is iterating over.** To run against newly discovered hosts, you usually need a **subsequent play** re-evaluating the host pattern, or an appropriate orchestration pattern.
2. **It cannot automatically clear an external script's internal cache** if that script exposes no refresh mechanism to Ansible. For inventory plugins supporting standard caching, the refresh mechanism can tell the plugin to bypass cache; verify how your plugin implements it.

Do not confuse `refresh_inventory` with `meta: clear_facts`: the latter clears gathered facts for relevant hosts and does not update the machine list from the cloud. Similarly, variables loaded separately by vars plugins may have their own cache lifecycle and are not guaranteed to refresh just from an inventory refresh.

### 5.4. When You Must Clear Cache by Source

When cache data is corrupted or filter settings change, stale entries may need clearing. Prefer the inventory plugin's official refresh API/command or your project's cache backend recreation procedure. Never manually edit internal JSON cache structures or keys, since formats and naming schemes can change across plugin versions.

Before replacing or deleting a cache directory, first **verify the exact path, environment, owner, and whether data is shared**; blind deletion can disrupt other jobs or wipe fact caches. Separating runners/volumes per project simplifies this handling.

## 6. Freshness Also Depends on the Source API Itself

Consider a VM created at T0 where the cloud API only starts returning it at T0 + 20 seconds. If an inventory refresh runs at T0 + 5 seconds, even a "freshly fetched" snapshot may still omit the VM. Distinguish these timestamps:

- **Time of actual change**: VM is created/deleted or tags change.
- **Time source sees the change**: API reflects the updated state.
- **Time Ansible captures snapshot**: plugin completes a successful API query.
- **Time cache expires**: a subsequent read can stop using the old snapshot.
- **Time playbook starts using hosts**: during an ongoing run, already-selected hosts are not continuously swapped out by newer snapshots.

For example, two jobs using the same API from two control nodes with separate caches can see **two different host sets**, even when run nearly simultaneously. When sharing a persistent cache, control access permissions, prefix/keys, TTL, and concurrent updates. When each runner keeps its own cache, measure the skew or force refreshes where consistency is required.

**Practical consequence:** never conclude a host was deleted just because it is missing from one snapshot; conversely, a host appearing in a snapshot does not guarantee it is still running or reachable when a task executes.

## 7. Safety Controls Before Operating on Many Machines

### 7.1. Verifying Scope and Avoiding Unintended Runs

Before a significant change:

```bash
# Inspect processed groups and hosts in inventory
ansible-inventory -i inventories/staging.aws_ec2.yml --graph

# Inspect hosts the playbook actually intends to target
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --list-hosts

# Check syntax without connecting to or changing managed nodes
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --syntax-check

# Preview changes if modules support check/diff
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --check --diff
```

`--list-hosts` only checks host selection scope; it does not prove every host still exists or is reachable. `--check` and `--diff` also have module-dependent limits and do not replace controlled testing. For production, enforce target list review, scope limits (`--limit`), batched execution (`serial`), and post-run service verification where appropriate.

### 7.2. Expected Host Count Guardrail

If a plugin builds an `app` group (configured explicitly from tags or source attributes) and the group expects **at least two hosts**, you can place a check before the deployment play:

```yaml
---
- name: Verify inventory meets conditions before deployment
  hosts: localhost
  gather_facts: false
  vars:
    minimum_app_hosts: 2
  tasks:
    - name: Ensure inventory has enough app hosts
      ansible.builtin.assert:
        that:
          - (groups.get('app', []) | length) >= minimum_app_hosts
        fail_msg: "The app group has too few hosts; check data source, filters, and cache."

- name: Deploy to verified app group
  hosts: app
  serial: 1
  tasks:
    - name: Verify connectivity and Python on target host
      ansible.builtin.ping:
```

This is a **count-threshold** pattern, not a full guarantee that the host list is exact. If the group can legitimately autoscale down to one machine, adjust the condition to match operational policy. More importantly, the `app` group must exist per plugin configuration; the `aws_ec2` example in section 4 does not create this group because no tag grouping rule was declared there.

If you truly need certainty that **exact** expected machines are present, reconcile host IDs or tags/metadata against an authoritative source and require confirmation on unexpected deltas rather than relying solely on counts.

### 7.3. Metrics Worth Observing

| Metric | How to measure | Warning sign |
| --- | --- | --- |
| **Snapshot age** | Time since last **successful** fresh inventory fetch (recorded externally if plugin omits it) | Exceeds business freshness requirement |
| **Cache hit/miss ratio** | Backend or supporting plugin logs/metrics | Sudden spike in misses, losing cache benefit |
| **Inventory load duration** | `ansible-inventory` runtime / telemetry | Slow API, excessive requests, cache not working |
| **API query errors** | Controlled logs, 4xx/5xx/rate-limit error metrics | Unable to refresh inventory or incomplete data |
| **Host count delta** | Compare verified snapshot against prior run and source | Entire group disappears or abnormal host spike |
| **Unreachable in playbook** | `PLAY RECAP` / callback logs | Stale hosts, network changes, or wrong connection variables |

Not every inventory cache plugin emits query success timestamps, hit rates, or snapshot age. To enforce freshness SLAs, record these signals in the external orchestration pipeline without altering plugin code.

## 8. Handling Cases Where Inventory Does Not Match Real Infrastructure

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| New VM created, yet missing in `--graph` | Cache not expired, API eventual consistency, tag/region filter mismatch | Check VM and tags at source, sync timing, force refresh, and compare |
| Deleted machine still shows up | Stale snapshot or API has not updated | Inspect TTL/cache key, refresh, and verify source output |
| Two control nodes see different host counts | Separate caches, different plugin/collection versions, different regions/credentials | Compare config files, versions, cache paths, and cloud identities |
| `cache: true` set, yet API called every run | Memory-only backend, non-persistent path, unwritable cache, or unsupported plugin | Read `ansible-doc`, check backend/permissions and logs, test controlled repeat runner |
| `--flush-cache` still omits new host | Plugin/script does not honor cache bypass, or source API still returns old data | Inspect specific plugin and direct source; do not assume refresh succeeded |
| API fails, yet playbook still has host list | Residual stale snapshot or job using pre-error loaded inventory | Verify snapshot timestamp; decide by policy whether stale data is allowed |
| Host list complete, yet connections fail | IP/route/SSH/WinRM changed, expired credentials, instance not ready | Check `ansible_host`, test connectivity, VM state, and permissions |
| Cache holds data from another project/env | Shared path/prefix or misconfigured plugin source | Separate cache backends, prefixes, and permissions per environment; check active config |

A very common mistake is **seeing too few hosts and assuming TTL is always to blame**. Inventory plugins also apply region filters, instance states, tags, hostnames, IAM permissions, and grouping rules. Check sequentially: **data source → filters and permissions → cache → Ansible inventory → target host connectivity**.

## 9. Security and Long-Term Cache Operations

- **Restrict access permissions:** caches can store hostnames, private IPs, tags, and host variables; grant access only to accounts/jobs that need them.
- **Never dump raw credentials into inventory or caches:** use IAM roles, workload identities, or secure SDK authentication. Vault protects secrets at rest, not access controls on caches.
- **Isolate environments:** production, staging, and separate cloud accounts should use distinct backends/namespaces or prefixes; never share one system-wide cache path across unsegregated teams.
- **Retention policies:** persistent backends need expiration, cleanup, backup where appropriate, and disk-full handling; clean up only after confirming scope and impact on other jobs.
- **Verify on upgrades:** `ansible-core`, collection, and cache plugin versions can alter cache key generation or config handling; test with representative data.
- **Avoid logging sensitive metadata:** use `--graph` when only a list is needed; `--list` and `--host` can expose hostvars. Control log storage and verbosity levels.

In automation pipelines, document explicitly **when an unexpired snapshot is acceptable** and **when querying the live source is mandatory**. For example, an hourly reporting job can safely use a cached snapshot with an appropriate TTL; a permission revocation job or rollout onto a freshly autoscaled fleet must confirm fresher inventory before running.

## 10. Practice Exercise

**Scenario:** At 14:00, an inventory plugin caches 12 instances with `cache_timeout: 600`. At 14:03, two instances are terminated and three new instances are launched. A new job runs at 14:05; the following job runs at 14:12. Assume the plugin and backend honor TTL, no proactive refresh occurs, and the API works and reflects the changes before 14:12.

1. How many hosts might the 14:05 job see? Why?
2. How many hosts is the 14:12 job expected to see, assuming filters stay unchanged? Does that count guarantee connections will succeed?
3. If at 14:06 an immediate deployment to the new instances is needed, what verification and refresh steps should be taken?
4. Why does `meta: refresh_inventory` not automatically add new hosts to the currently running play's host list?
5. When using `jsonfile` cache for both inventory and facts in a shared backend, what must be checked before flushing?
6. What additional signals help distinguish "cache is stale" from "the API source is not yet returning new instances"?

**Suggested answers:** (1) It may still see the 12 hosts from the 14:00 snapshot because 14:05 is within the 600-second TTL. (2) Expected 13 hosts (12 − 2 + 3) if the fresh query succeeds, though connectivity still depends on machine state, networking, and permissions. (3) Inspect source list, request an appropriate refresh such as `ansible-inventory --flush-cache` on supported plugins, then reconcile `--graph`/`--list` in a log-protected environment. (4) The current play's host set is already selected; start a new play to re-select hosts. (5) Verify backend/namespace and flush blast radius since it can also clear facts. (6) Record resource change timestamps, when the API reflects the change, and when the fresh inventory load succeeded.

## References

- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — amazon.aws.aws_ec2 inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — ansible.builtin.meta: refresh_inventory](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Developing dynamic inventory](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_inventory.html)
