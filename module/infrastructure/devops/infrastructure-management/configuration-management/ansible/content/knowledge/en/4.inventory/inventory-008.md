# Combining Multiple Inventory Sources and Verifying Merged Data

## Learning Objectives

After this lesson, you will be able to:

- Understand how Ansible builds **one merged inventory** from multiple static sources, inventory plugins, or dynamic sources.
- Use multiple `-i` arguments or an inventory directory to assemble hosts, groups, and variables.
- Distinguish **host/group merging** from **variable overriding**, recognizing the effects of source load order and host/group precedence.
- Use `ansible-inventory --graph`, `--host`, `--list`, and `ansible --list-hosts` to inspect data before running modules.
- Detect duplicate host names, duplicate connection addresses, overlapping overrides, missing groups, or source parsing errors.
- Write a local inventory validation step using `ansible.builtin.assert` that can integrate into a CI/CD pipeline.

This lesson belongs to the **Inventory** chapter of the Ansible infrastructure configuration automation module. In practice, the list of managed machines may come from an operations team's static file, a dynamic cloud source, environment override files, and metadata-generated groups. Merging these sources properly is essential so playbooks, roles, collections, and pre-change checks work consistently across many machines.

## 1. A Single Ansible Command Can Accept Multiple Inventory Sources

An **inventory source** is an input Ansible can read to learn about hosts, groups, and associated variables. Common types include:

| Source type | Example | Best suited when |
| --- | --- | --- |
| Static INI file | `inventory/on-prem` | Machine list changes infrequently and is easy to review manually |
| Static YAML file | `inventory/20-overrides.yml` | Nested groups or explicitly typed data are needed |
| Dynamic inventory plugin | `amazon.aws.aws_ec2`, OpenStack plugin, or another platform | VMs/instances change dynamically via system APIs |
| Dynamic inventory script | Program outputting JSON inventory | Legacy integrations or sources lacking a suitable plugin |
| Directory containing multiple sources | `-i inventory/` | Managing multiple sources and load order in a single location |

Primary ways to select sources:

```bash
# Load two sources in the specified order
ansible-inventory -i inventory/on-prem -i inventory/20-overrides.yml --list

# Load valid sources inside an inventory directory
ansible-inventory -i inventory/ --list

# Use the exact same source set when running a playbook
ansible-playbook -i inventory/on-prem -i inventory/20-overrides.yml site.yml
```

The `-i` option can be repeated multiple times. Ansible does not create separate execution runs per source: it constructs **one shared host/group structure** from all loaded sources.

```text
Source A: on-prem machines, web group ─┐
                                       │
Source B: host/group overrides         ├──> Merged inventory
                                       │    ├── Hosts: app01, app02, app03
Source C: cloud/dynamic inventory     ─┘    ├── Groups: web, monitored, ...
                                            └── Effective variables per host
                                                          │
                                                          v
                                                Pattern, playbook, task
```

The dynamic source is just an extension shown in the diagram; the hands-on sections below use two static sources so you can test locally without a cloud account or connecting to target machines.

## 2. How Does Ansible Merge Hosts, Groups, and Variables?

Distinguish **inventory identity** from **connection address**:

- **`inventory_hostname`** is the host identifier name in the inventory, e.g., `app01`. This name is used to merge host definitions.
- **`ansible_host`** is the address or DNS name used by the connection plugin to connect, e.g., `192.0.2.10`.
- **Group** is a collection of hosts sharing a purpose. A host can belong to multiple groups and still remain **one logical host** in the inventory.
- **Variables** can be attached to hosts or groups. When conflicts occur, consider **both load source and variable precedence**.

For example, if two sources both define `app01`, Ansible merges them into the same `app01` host, adding group memberships and updating variables. However, if the first source names a machine `app01` while the second source gives the same IP address the name `prod-web-01`, Ansible treats them as **two separate inventory hosts**. A playbook targeting `all` may run twice on the same physical machine.

Key guiding rules:

1. Hosts with the same **inventory name** are merged rather than duplicated into two hosts.
2. Groups with the same name are merged; new members are added. A host can belong to multiple groups simultaneously.
3. When the same variable is defined at the **same precedence level**, the source loaded later usually overrides the earlier source.
4. Across **different precedence levels**, host variables rank higher than group variables; child groups rank higher than parent groups and the `all` group, regardless of which definition came later.
5. Values are **replaced** by default on conflict; do not assume two dictionaries are automatically deep-merged. Variable precedence rules and variable-handling configuration can affect the final outcome.

This is why looking only at the order of two files is not enough. Always check the **final per-host values** with `ansible-inventory`.

## 3. Hands-On with Two Complete Static Sources

Suppose the operations team has two files inside the `inventory/` directory:

```text
project/
├── inventory/
│   ├── 10-base
│   └── 20-overrides.yml
└── validate-inventory.yml
```

Addresses in `192.0.2.0/24` and `198.51.100.0/24` are reserved for documentation; they are not real machines you can SSH into. All data inspection commands below run **before connecting** to target machines.

### 3.1. First Source: `inventory/10-base` (INI Format)

```ini
[web]
app01 ansible_host=192.0.2.10 ansible_user=deploy release_channel=stable
app02 ansible_host=192.0.2.11 ansible_user=deploy app_port=8081

[web:vars]
app_port=8080
```

This source defines:

- Group `web` with two hosts, `app01` and `app02`.
- Both connect using the `deploy` account.
- Group-wide port is `8080`, while `app02` has a host-level value of `8081`.
- `app01` has `release_channel=stable`.

The filename `10-base` has no extension but contains INI content; Ansible can read it via the INI inventory plugin. Omitting `.ini` also helps the example work when **loading the entire directory**, because certain extensions—including `.ini`—are on the default ignore list when scanning an inventory directory. If you use `base.ini`, pass it **directly with `-i base.ini`** or check the project's ignore configuration.

### 3.2. Second Source: `inventory/20-overrides.yml`

```yaml
all:
  children:
    web:
      hosts:
        app01:
          ansible_host: 198.51.100.10
          release_channel: canary
        app03:
          ansible_host: 198.51.100.12
          ansible_user: deploy
      vars:
        app_port: 9090

    monitored:
      hosts:
        app01:
```

The second source:

- Adds `app03` to the `web` group.
- Redefines `app01` with a new `ansible_host` and `release_channel`.
- Overrides the **`web` group-level** variable from `app_port=8080` to `9090`.
- Adds `app01` to the `monitored` group without losing its `web` membership.

YAML syntax requires proper indentation. `app01:` under `monitored.hosts` refers to the existing host, even though no new variables are declared there.

### 3.3. Loading Both Sources in Order

```bash
ansible-inventory \
  -i inventory/10-base \
  -i inventory/20-overrides.yml \
  --list --yaml
```

Logical processing sequence:

```text
Read 10-base                   Read 20-overrides.yml
web: app01, app02       +      web: app01, app03
app01 -> 192.0.2.10            app01 -> 198.51.100.10
web.app_port = 8080            web.app_port = 9090
app02.app_port = 8081          monitored: app01
                │
                ▼
Merged:
- web:       app01, app02, app03
- monitored: app01
- app01.ansible_host = 198.51.100.10
- app01.release_channel = canary
- app01.app_port = 9090  (inherits web group var)
- app02.app_port = 8081  (host var has higher precedence than group)
- app03.app_port = 9090  (inherits web group var)
```

Result table to verify against:

| Host | Direct groups | `ansible_host` | `release_channel` | `app_port` |
| --- | --- | --- | --- | --- |
| `app01` | `web`, `monitored` | `198.51.100.10` | `canary` | `9090` |
| `app02` | `web` | `192.0.2.11` | Not set in example | `8081` |
| `app03` | `web` | `198.51.100.12` | Not set in example | `9090` |

On `app02`, `8081` still beats `9090` because **host variables take precedence over group variables**. On `app01`, `ansible_host` and `release_channel` are defined at the same host level in both sources, so the value from the source loaded later wins.

**Try reversing the order:**

```bash
ansible-inventory \
  -i inventory/20-overrides.yml \
  -i inventory/10-base \
  --host app01 --yaml
```

Now, same-level variables defined later in `10-base` can revert `app01`'s `ansible_host` to `192.0.2.10` and `release_channel` to `stable`. The `web` group still has three hosts and `monitored` still contains `app01`. The `web` group-level port reverts to `8080`, while host `app02` still keeps its own port `8081`.

**Practical takeaway:** Source order affects same-level variables. Do not use swapping source order as a quick fix without knowing whether a variable is defined at host, group, or `group_vars` level.

## 4. Loading Multiple Sources from a Directory

Using the exact example structure above, run:

```bash
ansible-inventory -i inventory/ --graph
ansible-inventory -i inventory/ --host app01 --yaml
```

When loading an inventory directory, Ansible traverses valid sources in filename order. With `10-base` then `20-overrides.yml`, the default order matches the two `-i` options from the previous section. You can use numeric prefixes like `01-`, `02-`, `90-` to make load-order policy explicit. Keep in mind:

- Not every file in the directory is a valid source: Ansible ignores certain suffixes by default, such as `.ini`, `.bak`, `.orig`, `.retry`, and configured ignore patterns.
- Dynamic inventory scripts require execute permissions and valid output formatting. Inventory plugins require valid configuration files and enabled plugins.
- `group_vars/` and `host_vars/` directories inside an inventory directory are handled by the vars plugin mechanism, not as ordinary standalone inventory sources.
- Directory loading can be affected by `ansible.cfg` settings and the set of enabled inventory plugins.

Practical layout sample:

```text
inventory/
├── 10-on-prem            # Static INI, without .ini extension
├── 20-cloud.aws_ec2.yml  # Example cloud plugin config name; needs real config
├── 30-overrides.yml      # Additional static definitions
├── group_vars/
│   └── web.yml
└── host_vars/
    └── app01.yml
```

Here `20-cloud.aws_ec2.yml` merely illustrates the source type, **not a complete plugin configuration**. When using a real cloud environment, install the appropriate collection, configure credentials, region/tag filters, and verify generated host names. Never run state-changing playbooks against an unverified dynamic source.

## 5. Reading and Inspecting Merged Inventory via CLI

### 5.1. Viewing the Group/Host Tree with `--graph`

```bash
ansible-inventory \
  -i inventory/10-base -i inventory/20-overrides.yml \
  --graph
```

Expected partial structure:

```text
@all:
  |--@ungrouped:
  |--@web:
  |  |--app01
  |  |--app02
  |  |--app03
  |--@monitored:
  |  |--app01
```

`app01` appearing under both groups is **two membership displays**, not two independent host definitions. Line order when printing the tree may vary by how Ansible sorts groups; what matters is the final membership set.

Also display variables on each branch if your Ansible version supports it:

```bash
ansible-inventory -i inventory/ --graph --vars
```

`--graph --vars` is useful for auditing data, though output can contain sensitive variables. Do not share full inventory logs externally without reviewing their contents.

### 5.2. Inspecting One Merged Host with `--host`

```bash
ansible-inventory \
  -i inventory/10-base -i inventory/20-overrides.yml \
  --host app01 --yaml
```

Key values to look for in the output:

```yaml
ansible_host: 198.51.100.10
ansible_user: deploy
app_port: 9090
release_channel: canary
```

The snippet above is an **excerpt of the variables to verify**, not necessarily the complete output. If results differ, do not guess from the two files; inspect which files were loaded, their order, `group_vars`/`host_vars`, and overrides.

Verify host-level precedence:

```bash
ansible-inventory -i inventory/ --host app02 --yaml
```

Here, `app02` must retain `app_port: 8081` (or the equivalent value in its data type representation) because it has a host-level variable.

### 5.3. Viewing All Data with `--list`

```bash
ansible-inventory -i inventory/ --list --yaml
```

The data usually includes groups, host lists, and merged variables, including host metadata when in JSON format. This is how you check **what Ansible sees** before running a playbook. Do not use `--export` as the final verification source, as export mode is optimized for exporting inventory and may not reflect Ansible's complete processing.

If variables are resolved relative to the playbook location, specify that context explicitly:

```bash
ansible-inventory \
  -i inventory/ \
  --playbook-dir . \
  --host app01 --yaml
```

`--playbook-dir` helps `ansible-inventory` determine reference paths for components like `group_vars`/`host_vars`, because the command itself does not open a playbook. When running pre-CI checks, use the same directory structure, inventory, and configuration as the actual run.

### 5.4. Checking Host Patterns Before Running Tasks

```bash
ansible -i inventory/ web --list-hosts
ansible -i inventory/ monitored --list-hosts
ansible -i inventory/ 'web:!monitored' --list-hosts
```

In this example:

- Pattern `web` selects `app01`, `app02`, `app03`.
- Pattern `monitored` selects only `app01`.
- Pattern `web:!monitored` selects `app02` and `app03`.

`--list-hosts` does not run modules on target machines; it only confirms the host set that the pattern will select. You can use `--limit` to constrain execution further, though host limits **do not alter the merged inventory data**.

## 6. Distinguishing Source Load Order from Variable Precedence

Four common scenarios:

| Scenario | Expected outcome | Reason |
| --- | --- | --- |
| Both sources set `app01.release_channel` at host level | Value from the source loaded later | Same variable, same level |
| Later source sets `web.app_port=9090`, earlier source sets `app02.app_port=8081` | `app02` still uses `8081` | Host outranks group |
| Two sibling groups both set a variable for a host | Depends on group priority order | Sibling groups are typically processed alphabetically by name; adjustable via `ansible_group_priority` |
| Playbook declares variable in `vars` or `--extra-vars` overriding inventory var | May differ from value seen in inventory sources alone | Variable precedence includes non-inventory sources |

For inventory variables, the general order from lowest to highest is:

```text
all group
   < parent group
       < child group
           < host
```

If a host belongs to multiple **sibling groups**, Ansible processes groups in a default name-based order; `ansible_group_priority` can adjust override order. The `ansible_group_priority` variable must be placed in the **inventory source**, not in `group_vars/`, because Ansible needs it while loading group variables.

**Data type note:** INI and YAML inventories interpret types differently. A value written as `8081` can be a string or integer depending on where it is declared in INI; YAML can produce an integer. When using conditions or `assert`, cast types intentionally, such as `| int`, and avoid assuming types when mixing sources.

Inside a playbook, variables from `role vars`, `task vars`, or `-e` also have their own precedence. Therefore, `ansible-inventory --host` is suited for verifying the **merged inventory**, whereas **runtime values at a given task** must be analyzed in the full playbook context.

Official docs: [How variables are merged](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#how-variables-are-merged) and [Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence).

## 7. Creating Automated Checks Without SSHing to Managed Nodes

When you need to guarantee valid inventory data before configuration steps, you can run a playbook **on the control node** checking hosts and variables via `groups` and `hostvars`.

Create `validate-inventory.yml` next to the `inventory/` directory:

```yaml
---
- name: Validate merged inventory on control node
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Verify key groups, hosts, and variables
      ansible.builtin.assert:
        that:
          - "'web' in groups"
          - "'monitored' in groups"
          - "(groups['web'] | sort) == (['app01', 'app02', 'app03'] | sort)"
          - "'app01' in groups['monitored']"
          - "hostvars['app01']['ansible_host'] == '198.51.100.10'"
          - "hostvars['app01']['release_channel'] == 'canary'"
          - "(hostvars['app01']['app_port'] | int) == 9090"
          - "(hostvars['app02']['app_port'] | int) == 8081"
          - "(hostvars['app03']['app_port'] | int) == 9090"
        fail_msg: "Merged inventory does not match expected values."
        success_msg: "Merged inventory passed validation checks."
```

Run:

```bash
ansible-playbook -i inventory/ validate-inventory.yml
```

This playbook targets only `localhost` and uses only `ansible.builtin.assert` to read inventory data. It **does not SSH to `app01`, `app02`, or `app03`**. As a result, it can serve as a validation gate before allowing a pipeline to run playbooks that make real configuration changes.

To prove the check catches mistakes, try reversing the order of the two `-i` flags:

```bash
ansible-playbook \
  -i inventory/20-overrides.yml \
  -i inventory/10-base \
  validate-inventory.yml
```

The assertions for `app01`'s `ansible_host` and `release_channel` will now fail to match expectations. This experiment demonstrates that **source order affects effective data** without altering any target machine.

**Distinguishing check levels:** Structural and variable checks only confirm that the inventory is loaded as expected. They do not prove that SSH works, Python is compatible, credentials are accurate, or configuration playbooks are idempotent. After validating the inventory, you can run `ansible -i inventory/ web -m ansible.builtin.ping` on authorized real machines, then use `--check --diff` for tasks supporting check mode.

## 8. Combining Static and Dynamic Inventory

In real-world infrastructure, the first source may be an on-premises machine list, while the second source is a plugin querying cloud or CMDB. General invocation example:

```bash
# cloud-config.aws_ec2.yml is a real, tested plugin configuration
ansible-inventory \
  -i inventory/10-base \
  -i inventory/cloud-config.aws_ec2.yml \
  --graph
```

Not every YAML file automatically becomes a dynamic source: a plugin file must declare `plugin: ...`, follow the collection's schema, and have sufficient API permissions. The same source loaded at different times may return different machine sets because cloud/CMDB state changes continuously.

Additional issues to check when combining dynamic sources:

| Issue | Impact | How to check |
| --- | --- | --- |
| Plugin not installed or not enabled | Source is skipped or fails to parse | Read parser warnings, check installed collection and enabled plugins |
| API unreachable or lacks permissions | Returns inventory missing hosts, or fails | Check credentials, filters, and API reachability |
| Inventory cache holds stale data | Deleted hosts still appear, or new hosts are missing | Inspect cache config; use cache-refresh options supported by the plugin |
| Unstable dynamic host names | One machine appears under different names across runs | Choose a stable naming strategy consistent across sources |
| Dynamic and static hosts share a name | Variables may be overwritten | Inspect `--host` and decide which source owns critical variables |
| Two different names share `ansible_host` | One physical machine appears twice | Compare host names and addresses, merge or exclude with appropriate filters |
| Auto-generated group matches static group name | Members and group vars are merged | Inspect `--graph --vars` and precedence |
| Data contains secrets | Inventory dump commands can expose sensitive info | Manage secrets via Vault/secret manager; do not publicly post full output |

Cache-refresh behavior varies by inventory plugin. `ansible-inventory --flush-cache` is a CLI option, yet the outcome still depends on the plugin and cache settings in use; do not assume every external source updates immediately from that flag alone.

References: [Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html) and [Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html).

## 9. Common Errors When Merging Inventories

### 9.1. Source Is Skipped Without Stopping the Command

Symptom: `--list` is missing hosts or groups you are certain were declared.

Troubleshooting:

```bash
ansible-inventory -i inventory/ --list -vvv
```

Observe which parser/plugin Ansible selects and any parse warnings. A common case is `*.ini` files being ignored when you pass an inventory **directory**, even though the same file works when passed **directly** with `-i path/file.ini`. Check file extensions, YAML/INI syntax, plugin names, and project ignore configuration.

### 9.2. Duplicate Host Name Connects to the Wrong Machine

Two sources both define `app01` with two different `ansible_host` values. Ansible still treats it as one host, and the final connection variable may not be what you expect.

Resolution: run `ansible-inventory --host app01 --yaml`, see which source loads later, and establish clear ownership rules for `ansible_host`. If you need to separate staging and production, use distinct inventory names such as `staging-app01` and `prod-app01` or ensure sources do not accidentally reuse the same name for two different machines.

### 9.3. One Machine Is Operated On Twice

Two sources declare `app01` and `prod-web-01` both with `ansible_host=198.51.100.10`. These are **two inventory hosts**, so the `all` pattern can select both.

Resolution: use consistent host identifiers and check for duplicate connection addresses in the merged data. Note: occasionally two hosts intentionally point to the same address via different ports/containers; thus detecting duplicate IPs should consider `ansible_port` and connection context too.

### 9.4. Expecting a Group Variable to Override a Host Variable

Source B loaded later sets `web.app_port=9090`, yet `app02.app_port` from source A remains `8081`. This is **expected variable precedence behavior**, not a file-loading bug.

Resolution: decide whether the port should be a group variable or a host variable. To apply the same port to all machines, remove or update the host-level declaration in the owning source; then re-verify with `--host`.

### 9.5. Group Exists in One Source Yet Members Are Missing

Some inventory parsers drop empty groups when processing individual sources. If one source declares only a parent group containing a child group that has not appeared yet in that same source, parsing can fail or the group may not be retained as expected.

Resolution: declare the required relationships cleanly within a valid source, or add empty group definitions according to the plugin's documentation. Do not assume a later source will automatically repair an invalid structure in an earlier source.

### 9.6. Local Results Differ from CI Pipeline

CI may use a different `ansible.cfg`, different collections, lack cloud permissions, or fail to load `group_vars` due to a different working directory.

Resolution: run `ansible --version` to see which Ansible config is active; document the `-i` list, source order, working directory, collections, and non-inventory variables. Run `ansible-inventory --list` inside the same CI environment while keeping secrets out of logs. Use `--playbook-dir` when you need to simulate the playbook path.

## 10. Pre-Rollout Verification Workflow

For projects with multiple inventory sources, use this short workflow:

1. **Identify sources and order:** record static files, dynamic plugins, inventory directories, and `-i` flags.
2. **Verify parsers:** run `ansible-inventory --list -vvv` whenever missing sources are suspected, addressing all relevant warnings.
3. **Check topology:** use `--graph` to confirm hosts and groups, including parent/child relationships and multi-group hosts.
4. **Check effective values:** use `--host` for critical hosts to verify `ansible_host`, `ansible_user`, `ansible_connection`, and application variables.
5. **Check target set:** run `ansible ... --list-hosts` with the planned pattern and `--limit`.
6. **Catch misconfigurations with assert:** run the local validation playbook from section 7 or an equivalent inventory test in CI.
7. **Only then test connectivity and changes:** run `ping`/appropriate modules, use `--check`/`--diff` where supported, and confirm privilege escalation, secrets, and host limits before a real run.

Merging sources allows a playbook or role to work against a unified inventory without manually maintaining multiple machine lists. However, for sensitive data such as target hosts, connection accounts, secrets, or production environment variables, **load order and variable precedence must be intentional and verified**.

## 11. Practice Exercise and Self-Check Questions

### Exercise

Using the two sources `10-base` and `20-overrides.yml` from section 3:

1. Record the member lists of `web` and `monitored` after merging.
2. Predict and verify `ansible_host`, `release_channel`, and `app_port` for `app01`.
3. Explain why `app02` still keeps `app_port=8081`.
4. Reverse the `-i` order, noting which values change and which group memberships stay the same.
5. Add a host `app04` to the second source, and use `--graph` and `--list-hosts` to verify the outcome.
6. Run `validate-inventory.yml`; update the assertions if the new requirement is intentional, and keep the check failing if changing source order introduces bad data.

For step 5, verify that `app04` has a unique `ansible_host` and belongs to the right groups before considering running tasks on real machines.

### Questions

- When are two host definitions treated as the same host? When are two names treated as separate hosts despite sharing an IP?
- Why does putting an override source last not necessarily overwrite a host variable with a group variable?
- How do `ansible-inventory --graph` and `--host` answer two different kinds of questions?
- Why might a `base.ini` file not be loaded when passing `-i inventory/`?
- Why does `ansible-inventory --list` not guarantee that a playbook will SSH successfully or reach the desired state?
- What would you do to verify a dynamic inventory before using it in a production environment?

## References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
