# Handling Duplicate Host Names, Failing Sources, and Unexpected Discovery Scope

## 1. Objectives and Context

In Ansible, **dynamic inventory** enables retrieving hosts, groups, and variables from cloud APIs, CMDBs, virtualization platforms, or asset management services. New machines can appear and terminated machines can vanish without editing a static host list. That capability is invaluable when using inventory, connections, playbooks, roles, and collections to automate multi-host infrastructure configuration consistently.

However, dynamic inventory also increases the risk of targeting the wrong machine. A sync may merge two distinct machines into the same host, receive only partial data due to an API error, or discover machines outside the intended environment. If a playbook specifies `hosts: all` with broad change permissions, a mistake can propagate across the entire infrastructure.

After this lesson, you will be able to:

1. Distinguish **duplicate aliases**, **the same physical/virtual machine under two aliases**, and **one host belonging to multiple groups**.
2. Explain how Ansible merges multiple inventory sources, source loading order, and variable overrides such as `ansible_host`.
3. Recognize **unparseable inventory** errors, API access failures, empty results, and stale cache data.
4. Restrict **discovery scope** directly at the plugin/API level, then further narrow the execution host set using host patterns and `--limit`.
5. Build pre-run checks to catch missing sources, unexpected hosts, abnormal host-count spikes, and overwritten connection variables.

> **Operational principle:** you must verify **what Ansible discovered** before deciding **what Ansible will act upon**. `ansible-inventory` inspects source loading results; `--list-hosts` verifies target selection by pattern; both steps address two distinct risks.

## 2. Data Path and Three Potential Failure Points

```mermaid
flowchart TD
    A["Cloud API / CMDB / inventory script"] --> B["Inventory plugin reads source"]
    C["Static source / supplementary inventory"] --> D["Merge host names, groups, and variables"]
    B --> D
    B -. "API error / missing perms / stale cache" .-> E["Incomplete or stale host set"]
    D -. "Duplicate host names" .-> F["Variables or ansible_host overwritten"]
    D --> G["Merged inventory"]
    G -. "Overly broad filter" .-> H["Hosts outside intended scope"]
    G --> I["hosts: pattern + --limit"]
    I --> J["Playbook runs on final host set"]
```

| Risk | Common signal | Potential consequence |
| --- | --- | --- |
| **Identity collision** | Two sources return the same `inventory_hostname` with different `ansible_host` | Variables merge; Ansible may connect to the wrong host |
| **One machine declared under multiple aliases** | Two different `inventory_hostname` entries sharing an instance ID or endpoint | A single machine may be targeted and modified twice |
| **Source failure** | `Unable to parse ...`, HTTP 403/timeout, empty result, or missing groups | Runs against an incomplete host set; may skip checks or miss part of a rollout |
| **Overly broad discovery** | Sudden host count jump; mixed prod/staging or out-of-scope accounts/regions | Tasks target machines outside the approved change scope |
| **Stale cache** | Terminated hosts still appear, new hosts are missing | Connection errors or operating on outdated state data |

With dynamic inventory, a **successful load** does not prove the host list is **accurate and complete**. Structure and scope policies must be checked after loading.

## 3. Understanding "Duplicate Hosts" Precisely

Ansible uses **`inventory_hostname`** as a host's logical identifier. The **`ansible_host`** variable specifies only the IP address or DNS name used to connect; the two values can differ.

Three easily confused situations:

| Situation | Example | Result / meaning |
| --- | --- | --- |
| **Same alias in two sources** | Cloud and CMDB both define `app01` | Ansible generally treats this as **one logical host** and merges groups/variables, risking endpoint overwrite |
| **Two aliases for the same real machine** | `aws_i-01` and `legacy_app01` both point to instance ID `i-01` | Ansible may treat them as **two logical hosts** even though it is one machine; the same target may be acted upon twice |
| **One alias in multiple groups** | `app01` belongs to `web`, `prod`, `zone_east` | **Normal**; one host can belong to many groups for pattern selection and shared variables |

**There is no automatic mechanism inferring that two aliases are the same physical machine solely from IP addresses or tags.** In multi-source setups, define a stable provider identifier (instance ID + account/region, VM UUID + platform/tenant, CMDB asset ID) and use it to detect duplicates.

An IP address is also **not always a stable identifier**: private IPs can overlap across two VPCs, be recycled, or change when a machine is recreated.

### How Ansible Merges Multiple Inventory Sources

Ansible accepts **multiple `-i` flags** or a directory containing multiple inventory sources (YAML/INI/plugin/script). A host name declared across multiple sources normally becomes **one logical host** carrying groups and variables from all of those sources.

Key rules:

- Across **inventory sources at the same precedence level**, when the same variable is defined multiple times, the definition from the **later-loaded** source can override earlier ones. With multiple `-i` flags, argument order determines loading order; in a directory, files load alphabetically by name.
- Computing **effective variables** also follows Ansible's general precedence rules: host variables typically outrank group variables, and play/task/extra vars can outrank inventory vars. Therefore, do not treat "last source wins" as a rule for **every** variable type in Ansible.
- By default, many dictionary variables are also **replaced** rather than automatically deep-merged as you might expect.
- Having the same alias referenced by multiple groups **does not** cause tasks to run separately per group.

## 4. Lab Verifying Name Collisions with Two YAML Sources

This lab reproduces **merging behavior across multiple dynamic inventory sources** using two static YAML sources. It **requires no cloud account, SSH, or real machines**. You can use read-only `ansible-inventory` and `--list-hosts` commands to verify the results.

Create a `lab` directory and save these two files (the IPs belong to RFC 5737 documentation ranges and are not for real connections).

**File `lab/01-cloud.yml`:**

```yaml
all:
  children:
    cloud:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          origin: cloud
          env: prod
        worker02:
          ansible_host: 192.0.2.12
          origin: cloud
          env: prod
```

**File `lab/02-cmdb.yml`:**

```yaml
all:
  children:
    cmdb:
      hosts:
        app01:
          ansible_host: 198.51.100.21
          origin: cmdb
          owner: platform
        db01:
          ansible_host: 198.51.100.22
          origin: cmdb
          env: staging
```

Both sources define `app01` yet point to **two different endpoints**. Suppose cloud and CMDB refer to the same application while their data is out of sync; you cannot guess which endpoint is right.

### 4.1. Reading Each Source Individually

```bash
ansible-inventory -i lab/01-cloud.yml --graph
ansible-inventory -i lab/02-cmdb.yml --graph

ansible-inventory -i lab/01-cloud.yml --host app01
ansible-inventory -i lab/02-cmdb.yml --host app01
```

Expected:

| Source read alone | `app01.ansible_host` | `app01.origin` |
| --- | --- | --- |
| `01-cloud.yml` | `192.0.2.11` | `cloud` |
| `02-cmdb.yml` | `198.51.100.21` | `cmdb` |

This is a sign of an **alias collision**: the same logical name pointing to different connection addresses.

### 4.2. Loading Both Sources and Swapping `-i` Order

```bash
# Cloud first, CMDB second
ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --host app01

# CMDB first, Cloud second
ansible-inventory -i lab/02-cmdb.yml -i lab/01-cloud.yml --host app01
```

With identical host-level precedence across both examples, you will observe:

| Source order | Final `ansible_host` | Final `origin` | Other variables |
| --- | --- | --- | --- |
| Cloud → CMDB | `198.51.100.21` | `cmdb` | `env: prod`, `owner: platform` |
| CMDB → Cloud | `192.0.2.11` | `cloud` | `env: prod`, `owner: platform` |

Why: the name `app01` collides, and `ansible_host` and `origin` are declared in both sources at the **same host level**; the later source overwrites. Variables present in only one source, such as `owner`, are retained in the merged result.

Additional checks:

```bash
ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --graph
ansible -i lab/01-cloud.yml -i lab/02-cmdb.yml all --list-hosts
```

The final set contains **3 logical hosts**: `app01`, `worker02`, and `db01`. `app01` belongs to both `cloud` and `cmdb`; there is no separate `app01` copy per source.

**Practical danger:** a playbook targeting `hosts: app01` names one alias, yet **the target connection address can shift depending on source loading order**. That is why collisions must be caught before running configuration tasks.

### 4.3. Preventing Collisions

Design a naming convention scoped by source and administrative boundary. For example:

```text
aws_111122223333_ap-southeast-1_i-0a1b...
vsphere_dc1_vm-6f91...
cmdb_asset-00842
```

These strings are **convention examples** and must be adapted for real systems. The goal is ensuring two distinct resources never accidentally receive the same alias in an aggregated inventory. The execution address should still live in `ansible_host` and be verified independently.

If multiple sources must map to **the same verified machine**, designate one authoritative source for the identity/endpoint and let secondary sources contribute controlled metadata. Do not let a secondary source's `ansible_host` overwrite the primary endpoint.

## 5. Further Distinction: One Machine Appearing Under Multiple Aliases

Imagine two inventory sources producing:

```text
aws_i-0a1b        -> ansible_host=10.20.0.15 -> cloud instance i-0a1b
cmdb_web_front    -> ansible_host=10.20.0.15 -> cloud instance i-0a1b
```

Because `aws_i-0a1b` differs from `cmdb_web_front`, Ansible sees **two logical hosts**. A playbook running `hosts: all` may execute tasks on **the same machine twice**, increasing risk for non-idempotent operations (service restarts, queue actions, triggering migrations).

How to detect:

1. Collect pairs of **`inventory_hostname` → stable infrastructure ID** (cloud instance ID, UUID, asset ID). Do not rely solely on IPs.
2. Check for infrastructure IDs appearing under **multiple aliases** and aliases appearing with **multiple IDs/endpoints**.
3. Establish a unified naming mapping or exclude the duplicate source from the job scope; re-verify `ansible-inventory --list`.
4. Confirm no extra alias remains in the target set with `ansible --list-hosts` before running.

An option on `amazon.aws.aws_ec2` called `allow_duplicated_hosts` only controls whether **multiple names are returned for the same instance from that plugin's `hostnames` list**. Keeping the default `false` is usually sensible, yet it is **not** a global duplicate detector across multiple accounts, plugins, or inventory sources.

## 6. Failing Inventory Sources: Warnings Do Not Always Stop Execution

A dangerous failure occurs when source A breaks while source B still loads, and the job continues with a partial inventory.

Failure modes to distinguish:

| Failure mode | Symptom | How to handle |
| --- | --- | --- |
| **Unparseable source** | `Unable to parse ... as an inventory source` | Check filename, YAML/JSON, `plugin:` entry, installed collections, format, and enabled inventory plugins |
| **API auth failure** | Credential expired, access denied, HTTP 401/403 | Verify exact identity/role, required read-only permissions, and active region/account |
| **API timeout / rate limit** | Request timeout, throttling, endpoint reachability errors | Check network/DNS, API quotas, retry policy, and plugin caching |
| **Parsed cleanly but no hosts** | `ansible-inventory --list` lacks expected hosts | Check `regions`, filters, missing/renamed tags, account/profile, and host state |
| **Partially missing results** | Unusually low host count despite command succeeding | Check per-region permissions, plugin API pagination, warnings, and latest snapshot |
| **Stale cache** | Newly added host missing or deleted machine still present | Check cache plugin/TTL, perform controlled refresh, and compare with origin |
| **Inventory script failure** | Non-zero exit code or invalid JSON output | Run script per docs, check interpreter, execute permissions, and `--list` output |

Ansible documentation notes that in some scenarios, **unparseable sources only emit a warning under default settings**. When loading multiple sources, another succeeding source can leave the job with a non-empty host set to run against. Do not equate "Ansible did not abort" with "all sources loaded cleanly."

### 6.1. Enforcing Failure When Any Source Fails to Parse

When using multiple inventory sources in CI or production, enable:

```ini
# ansible.cfg
[inventory]
any_unparsed_is_failed = true
unparsed_is_failed = true
```

Meaning of each option:

- `any_unparsed_is_failed = true`: **any source that cannot be parsed by available plugins** fails the run, even if other sources succeed.
- `unparsed_is_failed = true`: fails the run only if **none** of the sources parse successfully. This level is **insufficient** to catch one broken source among several.

You can enable the equivalent flag for a **single check** without editing `ansible.cfg`:

```bash
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory -i lab/01-cloud.yml -i lab/02-cmdb.yml --list
```

These settings only catch **unparseable** sources. If an API returns a **valid empty** host set or **omits hosts without reporting an error**, you still need your own count and scope checks.

### 6.2. Reading Warnings and Logs Properly

```bash
# View the entire loaded inventory
ansible-inventory -i <inventory-source> --graph

# Inspect which plugins were tried and why they failed
ansible-inventory -i <inventory-source> --list -vvv

# Check active Ansible plugins/config
ansible --version
ansible-doc -t inventory -l
ansible-config dump --only-changed
```

Replace `<inventory-source>` with the real path before running. `-vvv` can reveal endpoints, infrastructure metadata, and sensitive paths; restrict log read access and keep secrets out of output.

**Note:** if no valid inventory exists, Ansible may warn that it is falling back to an implicit `localhost`; implicit `localhost` **is not equivalent** to your expected host list and does not automatically belong to `all` like a declared host. Never accept a production job running only on localhost due to a broken inventory source.

## 7. Where Does Unexpected Discovery Scope Come From?

**Discovery scope** is the set of resources queried and placed into inventory by the plugin/API: accounts, regions, projects, subscriptions, clusters, tenants, machine states, and tags. **Execution scope** is the final host set after `hosts:`, host patterns, and `--limit`.

The two scopes are functionally independent:

```text
Cloud API / CMDB
  └─ identity scope + account/region/project
      └─ inventory plugin filters
          └─ inventory hosts + groups + hostvars
              └─ hosts: + --limit
                  └─ executed tasks
```

For instance, a plugin querying APIs across **multiple accounts or regions** can discover machines outside the project. Afterward, `--limit 'prod'` only restricts **tasks** to hosts assigned the `prod` group in the merged inventory; it **does not undo** the plugin having read data from out-of-scope regions.

| Cause | Symptom | How to restrict at source |
| --- | --- | --- |
| Regions not explicitly declared | Inventory suddenly contains hosts from many regions | Explicitly list **exact** allowed regions; avoid broad defaults |
| Credentials use an overly broad role | Extra accounts/projects discovered outside the project | Use an identity/role granted read access only to the assigned scope |
| Missing or overly generic tag filters | All running VMs included, including staging | Filter by environment, application, automation-management label, and state |
| Missing/misspelled tags | Needed hosts vanish or land in the wrong group | Standardize tags, inspect value origin and generated groups |
| Static source mixed in | Hosts outside cloud scope appear when passing an inventory directory | Audit all loaded sources and file ordering |
| Cache holding stale data | Deleted hosts still discovered | Use an appropriate TTL and refresh when needed |
| Unexpected group generated by `keyed_groups` | Pattern like `env_prod` matches unexpected hosts | Check actual tag values and group names with `--graph` |

**Principle:** prefer an **allowlist**: explicitly declare project/account/region, role/permissions, and required tags. `--limit` is a **post-discovery** control layer, not a replacement for locking down query scope.

## 8. Example with the `amazon.aws.aws_ec2` Plugin

This is an intentional configuration example finding only **running** EC2 instances in **one region** tagged `Environment=prod` and `ManagedBy=ansible`. Replace regions/tags/roles with your organization's real values.

This plugin belongs to the **`amazon.aws`** collection, not `ansible-core`. It runs on the control node and requires the AWS SDK and matching API permissions.

**File `inventory/prod.aws_ec2.yml`:**

```yaml
plugin: amazon.aws.aws_ec2

# Scan only the approved region
regions:
  - ap-southeast-1

# All of the following conditions must match the instance
filters:
  instance-state-name: running
  tag:Environment: prod
  tag:ManagedBy: ansible

# Prefer stable identity over potentially duplicate Name tags
hostnames:
  - instance-id

# Keep SSH address separate from inventory_hostname
compose:
  ansible_host: private_ip_address

# Groups generated from actual metadata
keyed_groups:
  - prefix: env
    key: ec2_tags.Environment
  - prefix: app
    key: ec2_tags.Application

# Do not silently ignore API Forbidden errors
strict_permissions: true

# Lab/troubleshooting: bypass inventory cache to inspect current source
cache: false

# One instance should not appear under multiple aliases within the same plugin
allow_duplicated_hosts: false
```

**Constraints in this example:**

- `regions` pins scan scope; avoid leaving it empty if the plugin defaults to scanning many regions.
- `filters` includes only instances satisfying declared conditions; to exclude specific instances, the plugin also supports `exclude_filters` with higher precedence than `filters`/`include_filters`. Check syntax for your plugin and collection version.
- `hostnames: [instance-id]` prefers instance ID as the alias within plugin scope; **instance ID alone is not a global key** when merging multiple accounts/regions/providers. Multi-account setups need namespaces or uniqueness validation rules.
- `compose.ansible_host` sets the connection address; when using private networking, the control node must actually reach `private_ip_address` via VPN/VPC or an appropriate runner.
- `keyed_groups` builds group names from tag values. Characters in group names may be sanitized; check `--graph` for **actual** names rather than assuming them up front.
- `strict_permissions: true` keeps HTTP 403 responses as **errors** instead of silently skipping denied regions. It does not detect missing hosts returned inside a succeeding query.
- `cache: false` suits troubleshooting; when enabling caching in production, specify TTL and refresh mechanics. Caching reduces API calls but risks stale host sets.

**Never** store AWS access keys/secrets in practice YAML files, repositories, or logs. Supply permissions via IAM roles/credential chains scoped to read-only access on required resources. Tag, instance IP, account, and asset ID information can also be internal data requiring protection.

### Inspecting the AWS Source Inventory Before Use

Once `amazon.aws`, dependencies per plugin docs, and appropriate credentials are in place:

```bash
ansible-galaxy collection list amazon.aws

# Read-only inventory inspection; accesses cloud API for discovery
ansible-inventory -i inventory/prod.aws_ec2.yml --graph
ansible-inventory -i inventory/prod.aws_ec2.yml --list

# Inspect a specific alias appearing in --graph output
ansible-inventory -i inventory/prod.aws_ec2.yml --host <inventory-hostname>
```

Substitute an actual alias for `<inventory-hostname>`. These commands run no tasks on managed nodes, yet they **may issue API requests from the control node**; scope and access controls still apply.

When combining multiple sources, inspect **both individual sources** and the **merged inventory**. Differences between the two reveal whether groups, hosts, or variables were added unexpectedly.

## 9. Building a Preflight Check Before Every Job

An inventory verification workflow suitable for CI/CD, AWX, or Linux runners:

```mermaid
flowchart TD
    A["Start job with locked identity and source"] --> B{"All sources parsed cleanly?"}
    B -->|No| X["STOP: fix source, do not run playbook"]
    B -->|Yes| C{"Host count and groups within bounds?"}
    C -->|No| X
    C -->|Yes| D{"No identity or endpoint conflicts?"}
    D -->|No| X
    D -->|Yes| E{"All hosts in right account/region/env/tag?"}
    E -->|No| X
    E -->|Yes| F["Check hosts pattern + --limit"]
    F --> G{"Target list approved?"}
    G -->|No| X
    G -->|Yes| H["Verify connectivity and check mode if supported"]
    H --> I["Run playbook within change window"]
```

### 9.1. Minimal Read-Only Verification Suite

```bash
# Fail if any inventory source cannot be parsed
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory \
    -i inventory/prod.aws_ec2.yml \
    --list

# Inspect discovered groups, aliases, and hosts
ansible-inventory -i inventory/prod.aws_ec2.yml --graph

# Preview target hosts after host pattern/limits
ansible -i inventory/prod.aws_ec2.yml all --list-hosts

# If generated group name is known, verify the exact subset
ansible -i inventory/prod.aws_ec2.yml 'env_prod' --list-hosts
```

`env_prod` is an **example** from `keyed_groups`; use the actual group name shown by `--graph`. Before running any task, reconcile **aliases, host count, environment, account, region, tags, and endpoints** against the approved manifest/change request.

### 9.2. Monitoring Host-Set Drift

To catch cases where a plugin returns an anomalous list while still succeeding, define pipeline invariants:

| Invariant | Example criterion | Action on violation |
| --- | --- | --- |
| **Count** | Between 1 and 20 machines for an application deploy job | Stop job and reconcile against prior run / change request |
| **Scope** | All hosts carry `Environment=prod`, `ManagedBy=ansible`, allowed region | Stop; inspect role/cloud filters/tagging |
| **Identity** | No two aliases share an instance UUID; one alias does not map two endpoints | Stop; standardize aliases and authoritative source |
| **Complete sources** | Every declared source loads successfully | Stop immediately on abnormal parse/API errors |
| **Connection fields** | `ansible_host` non-empty and inside expected runner network | Stop; inspect inventory and routing |
| **Delta** | Added/removed hosts align with autoscaling or change request | Require review if change rate exceeds threshold |

These are **example control policies**, not universal Ansible defaults. An autoscaling cluster may tolerate wide churn, whereas a production database cluster needs a tightly approved list.

You can export inventory data for automated validation:

```bash
ANSIBLE_INVENTORY_ANY_UNPARSED_IS_FAILED=True \
  ansible-inventory -i inventory/prod.aws_ec2.yml --list \
  > inventory-snapshot.json
```

**Note:** `inventory-snapshot.json` may contain `hostvars`, IPs, tags, paths, and potentially sensitive data depending on source settings; store the artifact with proper access controls and retention policies. Snapshot comparisons should mask sensitive values where needed without stripping identifiers required for validation.

Checking only exit code 0 or `hosts: all` is not recommended. Always inspect the actual **contents** of the discovered host set.

### 9.3. Inventory Snapshots and Changes Over Time

Dynamic inventory is typically fetched when **Ansible starts running**. Between `--list-hosts` and real execution, autoscaling or administrators may add hosts, delete hosts, or edit tags. Therefore:

- Run preflight **close to execution time** using the exact same credentials, config, plugin versions, and inventory sources the job will use.
- If a fixed host set is required, use a verified inventory snapshot or an orchestration tool that pins the snapshot version/source for the job; the trade-off is that snapshots can go stale if machines change.
- Record source, identity, plugin/core versions, timestamp, host count, and final aliases in job logs.
- When needing a refresh mid-playbook, `meta: refresh_inventory` can ask Ansible to reload plugins; **do not assume** it automatically expands the host list of the currently running play. Verify specific behavior before relying on it in rollout workflows.

## 10. Symptom-Based Troubleshooting Table

| Symptom | High-probability cause | What to investigate first |
| --- | --- | --- |
| Same `app01` yet job reaches a different IP than yesterday | Duplicate alias in another source; load order or `ansible_host` changed | Run `ansible-inventory --host app01` per `-i` source and inspect merged `--list` |
| Far fewer hosts than before | Partial source failure, overly strict tag/filter, wrong region/account, or cache | Check `-vvv` logs, `--graph`, account/region, API permissions, delta |
| Staging host appears in prod group | Bad tag data, wrong group condition, or inventory merge added group | Inspect hostvars, `keyed_groups`, and original tag source |
| Recently deleted host still shows up | Cache TTL not expired or stale snapshot | Check cache plugin/TTL, perform controlled refresh |
| HTTP 403 yet list still shows a few hosts | Failing source/region skipped or `strict_permissions` disabled | Set `strict_permissions: true` on AWS EC2; check source permissions |
| `Unable to parse ...` yet job still targets hosts | Multiple sources where one broken source only warned | Enable `any_unparsed_is_failed` and verify all sources |
| `--limit` is right yet inventory still contains out-of-scope hosts | `--limit` only filters execution targets post-discovery | Narrow role/account/regions/filters directly in the inventory plugin |
| Same machine has tasks run twice | One resource has two different `inventory_hostname` entries | Compare stable resource IDs, normalize aliases, or remove duplicate source |

## 11. Real-World Scenarios and Applied Questions

### Scenario A — Cloud and CMDB Both Return `web01`

Cloud says `web01 → 10.0.1.10`, CMDB says `web01 → 10.1.9.99`. The operator runs `-i cloud -i cmdb` and sees Ansible will use the CMDB endpoint.

**Question:** Is deleting one of the `web01` entries enough? **Approach:** first determine whether both records describe **the same resource** or **two distinct resources** using instance/asset ID, account, and region. If distinct resources, change aliases to unique keys; if the same resource, establish an authoritative source for the endpoint. Re-verify `--host` and `--list-hosts` before deploying.

### Scenario B — IAM Role Sees Only Half the Resources

A job combines two plugins. The first plugin returns all VMs; the second hits 403. The job still has a host list and runs commands.

**Question:** Why is checking only the final exit code insufficient? **Approach:** under default inventory settings, a failing source may only emit a warning if another source succeeds. Enable `any_unparsed_is_failed`, keep plugin 403s as failures, compare host/group counts, and inspect source logs.

### Scenario C — Inventory Unexpectedly Adds Another Team's Machines

An AWS EC2 configuration omits `regions` and tag filters. The system picks up extra VMs after the role's permissions are broadened.

**Question:** Does `--limit prod` fix the root cause? **Approach:** no. Constrain **discovery** scope directly via account/role/region/tags and verify the `prod` group; `--limit` only narrows execution hosts. Protect production by checking final host lists and operational permissions.

### Scenario D — Same Instance Executed Twice

The cloud plugin generates alias `i-abc`; the CMDB creates `payment-app-1`. Both point to the same instance UUID.

**Question:** Why does Ansible treat these as two hosts? **Approach:** two distinct aliases create two logical hosts even on the same physical/virtual machine. Use instance UUIDs/asset IDs to detect duplicate records, merge sources, or standardize names. Never rely on a few modules' idempotency to treat running twice as safe.

### Quick Checklist

- [ ] Distinguish `inventory_hostname` from `ansible_host` and stable resource IDs.
- [ ] Recognize one alias in multiple groups as normal, versus one alias for two resources as a collision.
- [ ] Use `ansible-inventory --host` to trace variables overwritten by source order.
- [ ] Know the limit of `any_unparsed_is_failed`: catches parse failures, **does not catch valid responses missing hosts**.
- [ ] Explain why `--limit` does not restrict how many API resources the inventory plugin discovered.
- [ ] Verify count, delta, account/region/env/tag, identity, and connection endpoint before running playbooks.

## 12. Official References

1. [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): multiple sources, loading order, merging, and variable precedence.
2. [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugins, scripts, combining dynamic and static sources.
3. [Ansible — Developing dynamic inventory](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_inventory.html): how plugins read sources, caching, and inventory data requirements.
4. [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `INVENTORY_ANY_UNPARSED_IS_FAILED` and `INVENTORY_UNPARSED_IS_FAILED`.
5. [`amazon.aws.aws_ec2` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): `regions`, `filters`, `exclude_filters`, `hostnames`, `strict_permissions`, `cache`, `keyed_groups`.
6. [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): targeting hosts in a loaded inventory.
7. [`ansible.builtin.constructed` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/constructed_inventory.html): creating groups/variables from existing metadata.

**Operational takeaway:** safe dynamic inventory handling starts with establishing unique host identities, loading all sources reliably, constraining discovery at the source, and verifying the execution host set. Every infrastructure change needs inventory evidence consistent with the approved scope.
