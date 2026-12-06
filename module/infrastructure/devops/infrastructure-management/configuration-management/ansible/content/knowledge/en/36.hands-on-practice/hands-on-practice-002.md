# Organizing a Multi-Group Inventory and Explaining Effective Per-Host Variables

## 1. Practice Goals and Scenario

In Ansible, an **inventory** is not merely a list of IP addresses. It describes which machines are managed, which groups they belong to, and the variables needed for roles/playbooks to apply consistent configuration. When a machine belongs to multiple groups — by role (`web`, `database`), region (`north`, `south`), and environment (`development`, `staging`, `production`) — the same variable may be declared in multiple places. An operator must be able to explain **which value actually takes effect on each machine and why**.

In this lab, we manage three host aliases:

| Alias in Inventory | Role | Region | Special Note |
|---|---|---|---|
| `web01` | Web server | North (`north`) | Receives standard `web` group configuration |
| `web02` | Web server | South (`south`) | Has two overrides in `host_vars` |
| `db01` | Database server | South (`south`) | Has a dedicated backup retention period |

These are **three simulated hosts for learning inventory mechanics**, not three machines requiring SSH. We set `ansible_connection: local`, so all tasks in the example execute **on the Ansible controller** under three different logical hostnames. The example installs no packages, alters no services, and never touches production.

After this lesson, you will be able to:

1. Write a YAML inventory with parent groups, child groups, and a host belonging to **multiple groups simultaneously**.
2. Separate shared variables into `group_vars/` and per-host exceptions into `host_vars/`.
3. Accurately explain the effect of `all`, parent groups, child groups, sibling groups, and host variables.
4. Use `ansible-inventory --graph`, `--graph --vars`, `--host`, and `--list` to inspect the inventory.
5. Write an `assert` playbook verifying the **effective values for each host**, catching unexpected overrides.
6. Understand the limits of inventory inspection compared to tasks with `vars`, `set_fact`, roles, or `-e` during a real playbook run.
7. Organize inventories by environment in a multi-host configuration management project without confusing groups with access control.

> **Prerequisites:** You need an Ansible controller with a compatible `ansible-core` and Python. On Windows, use WSL2 or an Ansible-supported Linux/controller environment. The files below are **sample contents to create in a lab repository**, not pre-created files on your machine.

## 2. Understanding How Ansible Resolves Variables First

Before running a play, Ansible aggregates inventory variables and **flattens them per host**. Considering variables solely within inventory scope, the general precedence order from lowest to highest is:

```text
all → parent group → child group → host
```

For **multiple groups at the same level** that a host belongs to simultaneously, Ansible by default merges them in alphabetical order of group name; a group loaded later overrides colliding values from earlier ones. You can adjust this order using `ansible_group_priority`: **the higher the number, the later the group is merged, giving it higher priority than sibling groups with lower numbers**.

```mermaid
flowchart TD
    A[all: inventory-wide defaults] --> B[managed: parent group]
    B --> C[web / database: role groups]
    B --> D[north / south: region groups]
    C --> E[Host belonging to multiple child groups]
    D --> E
    E --> F[host_vars: per-host exceptions]
    F --> G[Effective variables when task runs]
```

Two distinctions to make right away:

- **This is the order for inventory variables, not all of Ansible variable precedence.** Playbook `vars`, `set_fact`, role vars, and `--extra-vars` (`-e`) follow their own rules and can override inventory variables.
- **Groups only describe attributes/targets; they do not enforce permissions.** A host being in a `production` group does not stop an authorized Ansible user from selecting that host. SSH/Vault/Controller permissions and selecting the right `-i` must still be controlled independently.

## 3. Practice Repository Structure

Create a dedicated directory for the lab, such as `inventory-lab/`:

```text
inventory-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   ├── managed.yml
│       │   ├── web.yml
│       │   ├── database.yml
│       │   ├── north.yml
│       │   └── south.yml
│       └── host_vars/
│           ├── web02.yml
│           └── db01.yml
└── playbooks/
    └── verify-inventory.yml
```

**Purpose of each layer:**

| Location | Data to Place Here | Characteristics |
|---|---|---|
| `hosts.yml` | Group/host relationships and specific inventory metadata | Source of truth for **who belongs to which group** |
| `group_vars/all.yml` | Values shared by every host in the lab inventory | Provides baseline, but can be overridden |
| `group_vars/managed.yml` | Values applied to the entire `managed` parent group | Children of `managed` inherit unless overridden by higher precedence |
| `group_vars/web.yml` | Configuration for hosts with the web role | Applies to `web01`, `web02` |
| `group_vars/database.yml` | Configuration for database hosts | Applies to `db01` |
| `group_vars/north.yml`, `south.yml` | Regional configuration | Can intersect with role groups |
| `host_vars/web02.yml`, `db01.yml` | Host-specific exceptions | Take precedence over inventory group variables |
| `verify-inventory.yml` | Verifies actual values Ansible resolves per host | Uses `assert`/`debug`; makes no system changes |

All files under `inventories/lab/` belong to **one lab inventory**. `group_vars` and `host_vars` here are discovered by the `host_group_vars` plugin relative to the inventory source. When scaling a project to multiple inventories, ensure Ansible loads the intended variable directories rather than relying on an arbitrary working directory.

## 4. Create an Inventory with a Parent Group and Intersecting Groups

Contents of `inventories/lab/hosts.yml`:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    managed:
      children:
        database:
          hosts:
            db01: {}
        north:
          hosts:
            web01: {}
        south:
          vars:
            ansible_group_priority: 20
          hosts:
            web02: {}
            db01: {}
        web:
          hosts:
            web01: {}
            web02: {}
```

Look closely at the structure rather than just the three host aliases:

```text
all
└── managed
    ├── database ─── db01
    ├── north ────── web01
    ├── south ────── web02, db01
    └── web ──────── web01, web02
```

`web01` appears in `north` and `web`. `web02` appears in `south` and `web`. `db01` appears in `south` and `database`. **There are not multiple copies of `db01` just because the name appears in two groups**: the inventory treats it as one host with multiple group memberships. When a play targets `hosts: managed`, each host is processed once per task in the play (barring explicitly configured loops or delegation).

### Why Must `ansible_group_priority` Reside in the Inventory File?

Here `south` and `web` are **two sibling child groups** of `managed`. Alphabetically, `south` comes before `web`, so **without an explicit priority**, colliding variables from `web` would normally override `south` on `web02`.

We intentionally set:

```yaml
south:
  vars:
    ansible_group_priority: 20
```

Ansible reads this value **when deciding the load order for `group_vars/`**, so it **must reside in the inventory source**, not solely in `group_vars/south.yml`. Groups default to priority `1`; `south` with priority `20` is evaluated after `web` and `database` at the same level. This priority **does not cause a group to beat `host_vars` or `-e`**.

In large projects, use `ansible_group_priority` only when there is a clear reason and accompanying tests. If a role group and a location group constantly fight over the same variable, it is often better to **redesign the variables** to avoid unnecessary conflicts.

## 5. Define Shared and Role-Based Variables

### 5.1. `group_vars/all.yml`: Inventory-Wide Defaults

```yaml
# inventories/lab/group_vars/all.yml
---
ansible_connection: local
ansible_python_interpreter: '{{ ansible_playbook_python }}'

app_name: inventory-demo
app_port: 8000
log_level: INFO
backup_retention_days: 0
```

Because `ansible_connection: local` is used, every task executes **on the controller** rather than connecting to real machines named `web01` or `db01`. `ansible_playbook_python` is the interpreter path running the playbook and ensures local modules use the controller's Python. In `ansible-inventory --host` output, some Jinja expressions may still appear as literal text; they are evaluated in task execution context. That does not alter the `app_*` or `log_level` outcomes in this exercise.

The value `backup_retention_days: 0` is **purely a dummy numeric value for the exercise**. Never interpret it as a valid production backup setting; in real systems, retention must follow approved backup and compliance requirements.

### 5.2. `group_vars/managed.yml`: Shared Parent Group Policy

```yaml
# inventories/lab/group_vars/managed.yml
---
owner_team: platform
log_level: WARNING
```

`web01`, `web02`, and `db01` all belong to `managed`, so all three receive `owner_team: platform`. `log_level: WARNING` on the parent group overrides `INFO` from `all`, **unless a child group or host overrides it further**.

### 5.3. `group_vars/web.yml`: Web Role

```yaml
# inventories/lab/group_vars/web.yml
---
app_tier: web
app_port: 8080
log_level: ERROR
```

Both hosts in `web` receive `app_tier: web` and `app_port: 8080` from this group unless overridden at the host level. `log_level: ERROR` will compete with `log_level: DEBUG` from the `south` group on `web02`.

### 5.4. `group_vars/database.yml`: Database Role

```yaml
# inventories/lab/group_vars/database.yml
---
app_tier: database
app_port: 5432
backup_retention_days: 7
log_level: ERROR
```

`db01` receives the database configuration, including the illustrative `7`-day retention. The `south` region group will override the database group's `log_level`, while `host_vars/db01.yml` will override retention.

## 6. Define Regional Variables

### `group_vars/north.yml`

```yaml
# inventories/lab/group_vars/north.yml
---
region: north
```

### `group_vars/south.yml`

```yaml
# inventories/lab/group_vars/south.yml
---
region: south
log_level: DEBUG
```

Both `north` and `south` are direct child groups of `managed`. Because `south` has priority `20` from the inventory, **`DEBUG` beats `ERROR` from `web`/`database` on hosts without a host-level override**.

Do not move `ansible_group_priority` into `south.yml` above. It is metadata controlling load order and must be visible to Ansible **in the inventory source** before `group_vars` files are loaded.

## 7. Create Per-Host Exceptions Using `host_vars`

### `host_vars/web02.yml`

```yaml
# inventories/lab/host_vars/web02.yml
---
app_port: 9090
log_level: CRITICAL
```

`web02` belongs to `web` and `south`, yet the two values in `host_vars` **outrank all inventory group values**. Therefore `web02` uses port `9090` and level `CRITICAL`, even though `web` specifies `8080`/`ERROR` and `south` specifies `DEBUG`.

### `host_vars/db01.yml`

```yaml
# inventories/lab/host_vars/db01.yml
---
backup_retention_days: 14
```

`db01` retains port `5432` from `database` and log level `DEBUG` from `south`, but gets `14`-day retention instead of `7` from the database group.

There is no need for `host_vars/web01.yml` just to repeat values already inherited from groups. **Keeping exceptions to a minimum** ensures that a shared change in `group_vars/web.yml` applies consistently and reduces drift between hosts. In real environments, if every host has to override the same variable, that is a sign the variable belongs in an appropriate group instead.

## 8. Predict Results Before Running Commands

From all the data created above, the table below shows the **expected results** for key variables when Ansible applies inventory rules properly:

| Effective Variable | `web01` | `web02` | `db01` |
|---|---|---|---|
| `app_name` | `inventory-demo` | `inventory-demo` | `inventory-demo` |
| `owner_team` | `platform` | `platform` | `platform` |
| `app_tier` | `web` | `web` | `database` |
| `region` | `north` | `south` | `south` |
| `app_port` | `8080` | `9090` | `5432` |
| `log_level` | `ERROR` | `CRITICAL` | `DEBUG` |
| `backup_retention_days` | `0` | `0` | `14` |
| `ansible_connection` | `local` | `local` | `local` |

### 8.1. Tracing `web01`

```text
all:       app_port=8000, log_level=INFO, backup_retention_days=0
managed:                       log_level=WARNING, owner_team=platform
web:       app_port=8080, log_level=ERROR, app_tier=web
north:                                         region=north
host_vars: (none)
----------------------------------------------------------------
Result:    app_port=8080, log_level=ERROR, backup_retention_days=0
           app_tier=web, region=north, owner_team=platform
```

`web01` does not belong to `south`, so there is no `DEBUG` step. The final `log_level` comes from `web`, which is a child of `managed`.

### 8.2. Tracing `web02`

```text
all:       app_port=8000, log_level=INFO
managed:                   log_level=WARNING
web:       app_port=8080, log_level=ERROR, app_tier=web
south:                    log_level=DEBUG, region=south
          [south has ansible_group_priority=20 so it beats sibling web]
host_vars: app_port=9090, log_level=CRITICAL
----------------------------------------------------------------
Result:    app_port=9090, log_level=CRITICAL, region=south
```

**Important:** `south` beats `web` due to higher priority, yet **still loses to `host_vars/web02.yml`**. This explains why reading individual files in isolation is insufficient: you must know **which groups a host belongs to, group priorities, and whether host overrides exist**.

### 8.3. Tracing `db01`

```text
all:       app_port=8000, backup_retention_days=0, log_level=INFO
managed:                                             log_level=WARNING
database:  app_port=5432, backup_retention_days=7, log_level=ERROR
south:                                               log_level=DEBUG
host_vars:                 backup_retention_days=14
----------------------------------------------------------------
Result:    app_port=5432, backup_retention_days=14, log_level=DEBUG
           app_tier=database, region=south
```

On `db01`, `south` beats `database` for `log_level` due to sibling group configuration, while retention is overridden by `host_vars`. A host **does not automatically take every variable from one 'strongest' group** — each variable name is resolved based on where it is defined.

## 9. Verify Using `ansible-inventory`

After creating the sample files, run from the `inventory-lab/` root:

```bash
# Verify Ansible environment and active config source
ansible --version
ansible-config dump --only-changed

# View group and host tree
ansible-inventory -i inventories/lab/hosts.yml --graph

# Also view variables per group in the graph output
ansible-inventory -i inventories/lab/hosts.yml --graph --vars

# View merged variables Ansible resolved for each host
ansible-inventory -i inventories/lab/hosts.yml --host web01
ansible-inventory -i inventories/lab/hosts.yml --host web02
ansible-inventory -i inventories/lab/hosts.yml --host db01
```

`--graph` is suited for checking **group membership**, while `--host` is suited for observing **merged per-host values**. With `--graph --vars`, output shows variables across multiple groups; it helps explain data sources but **does not replace** resolving precedence on a single host.

The `--host web02` output is expected to include at least the following relevant values (this is an **illustrative excerpt**, not the full JSON):

```json
{
  "app_name": "inventory-demo",
  "app_port": 9090,
  "app_tier": "web",
  "backup_retention_days": 0,
  "log_level": "CRITICAL",
  "owner_team": "platform",
  "region": "south",
  "ansible_connection": "local"
}
```

If output differs from the predicted table, carefully check the **inventory path**, `group_vars`/`host_vars` naming, YAML indentation, priority on `south`, and whether extra variables passed via `-e` or environment variables are altering the configuration.

### 9.1. When to Use `--list`?

```bash
ansible-inventory -i inventories/lab/hosts.yml --list
```

`--list` prints the entire inventory and usually includes `_meta.hostvars` for machines or CI tools to consume. In a lab without secrets, this command helps you learn how the inventory translates into structured data. **Never print raw `--list`/`--host` of a production inventory into public logs**: hostvars can contain account details, internal addresses, or decrypted/gathered secret values.

Do not use `--export` if your goal is to inspect exactly what Ansible resolved, as CLI documentation notes `--export` formats output **for exporting an inventory**, not for representing complete effective resolved data.

### 9.2. When Doesn't `--limit` Help `--host` Checks?

`ansible-inventory --graph` and `--host` **do not obey `--limit` in the way users often expect**: CLI documentation explicitly states they ignore limit when retrieving a graph or a specific host. Therefore, to evaluate the right environment's inventory, you must select the right `-i` first. Do not rely on `--limit staging` if `-i` is pointing at production.

## 10. Write a Playbook to Verify Effective Variables per Host

`ansible-inventory --host` shows merged host variables at the inventory level. For a **regression test** in CI, we also need to verify the values Ansible actually sees when a task executes.

Create `playbooks/verify-inventory.yml`:

```yaml
# playbooks/verify-inventory.yml
---
- name: Verify group membership and effective variables on lab inventory
  hosts: managed
  gather_facts: false
  become: false

  vars:
    # Expected values are test data; do not use as production configuration.
    expected_by_host:
      web01:
        app_tier: web
        region: north
        app_port: 8080
        log_level: ERROR
        backup_retention_days: 0
      web02:
        app_tier: web
        region: south
        app_port: 9090
        log_level: CRITICAL
        backup_retention_days: 0
      db01:
        app_tier: database
        region: south
        app_port: 5432
        log_level: DEBUG
        backup_retention_days: 14

  tasks:
    - name: Block test if inventory contains extra hosts outside test set
      ansible.builtin.assert:
        that:
          - (groups['all'] | sort) == (expected_by_host.keys() | list | sort)
          - inventory_hostname in expected_by_host
          - "'managed' in group_names"
          - ansible_connection == 'local'
        fail_msg: 'Wrong inventory or connection plugin selected'

    - name: Confirm variables resolve correctly for current host
      ansible.builtin.assert:
        that:
          - app_name == 'inventory-demo'
          - owner_team == 'platform'
          - app_tier == expected_by_host[inventory_hostname].app_tier
          - region == expected_by_host[inventory_hostname].region
          - app_port | int == expected_by_host[inventory_hostname].app_port
          - log_level == expected_by_host[inventory_hostname].log_level
          - backup_retention_days | int == expected_by_host[inventory_hostname].backup_retention_days
        success_msg: 'Variables for {{ inventory_hostname }} match expectations'

    - name: Display summary without secrets
      ansible.builtin.debug:
        msg:
          host: '{{ inventory_hostname }}'
          groups: '{{ group_names | sort }}'
          tier: '{{ app_tier }}'
          region: '{{ region }}'
          port: '{{ app_port }}'
          log_level: '{{ log_level }}'
          backup_retention_days: '{{ backup_retention_days }}'
```

`expected_by_host` is declared in the playbook solely as a **comparison baseline**; its keys do not collide with `app_port`, `log_level`, or the variables under test, so it does not override the values being evaluated. If you put `vars: { log_level: INFO }` directly in the play, you would **alter the very thing you are measuring**, and the result would no longer reflect pure inventory precedence.

`assert` and `debug` tasks do not actively modify services or files. The guard checking `groups['all']` helps catch an inventory with hosts outside the lab list; however, it is a **code-level check**, not a security boundary replacing CI permissions. Anyone authorized to edit the playbook or pass another inventory can alter the guard, so the lab environment should never hold production credentials.

### 10.1. Run the Verification Tests in Order

```bash
# 1. Inspect structure and host set only
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml --list-hosts

# 2. Syntax check without executing tasks
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml --syntax-check

# 3. Run the test using local connection, no SSH to real hosts
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml
```

In `--list-hosts`, there must be exactly `web01`, `web02`, and `db01`. In an actual run, each alias completes two `assert` tasks and one `debug` task if the files are created correctly. **Do not quote fixed `ok`/`changed` numbers** as though the test were executed here; exact recap counts depend on Ansible version, callbacks, and lab conditions. With this illustrative configuration that makes no system changes, `changed` should in principle be `0`.

### 10.2. Why Do Three Local Aliases Still Have Different Variables?

Ansible resolves variables based on **`inventory_hostname` and group membership**, not solely on IP address or connection target. Thus, even though all three aliases execute modules on the same controller via the `local` connection, they still receive distinct flattened variable sets. This is a safe way to validate inventory logic **before real machines exist**.

However, do not use this lab to claim three real web/database servers were configured successfully. Moving from `local` to `ssh` still requires verifying target OS, Python, SSH, `become`, firewalls, file permissions, and application outcomes.

## 11. Controlled Experiments Changing Precedence

To understand rather than just memorize, try each change **in your own lab copy**, always re-running `--host` and `verify-inventory.yml` afterward.

### Experiment A — Remove the Host-Level Override

Temporarily remove `log_level: CRITICAL` from `host_vars/web02.yml` while keeping `ansible_group_priority: 20` on `south`.

**Prediction:** `web02` still belongs to both `web` (ERROR) and `south` (DEBUG). Because `south` has higher priority, the effective `log_level` becomes **`DEBUG`**. The existing test will fail because it still expects `CRITICAL` — which is the intended behavior of a regression test when data changes.

Restore `log_level: CRITICAL` to complete the experiment and return the lab to baseline before proceeding.

### Experiment B — Swap Order of Two Sibling Groups

After temporarily removing `log_level` from `host_vars/web02.yml`, change `ansible_group_priority` on `south` from `20` to `1` (or remove the field). At the same group level, `south` comes **before `web` alphabetically**, so `web` is merged later.

**Prediction:** `web02.log_level` becomes **`ERROR`** instead of `DEBUG`. `db01` can still get `DEBUG` from `south` because `database` comes alphabetically before `south`. This proves **ordering among sibling groups** is a distinct factor, not a rule that "region groups always beat role groups."

Restore `ansible_group_priority: 20` and `host_vars/web02.yml` back to the baseline after the experiment.

### Experiment C — Create a Task-Level Override

Suppose you add a test task:

```yaml
- name: Demonstrate task variables take precedence over inventory
  ansible.builtin.debug:
    msg: 'log_level in task is {{ log_level }}'
  vars:
    log_level: TRACE_TEST_ONLY
```

Inside that task, `log_level` becomes `TRACE_TEST_ONLY` for all hosts because **task vars belong to a source with higher precedence than inventory vars**. `ansible-inventory --host web02` still shows `CRITICAL` because it inspects only inventory sources without executing a task containing `vars:`. Do not leave this sample task inside the original verification playbook when asserting inventory values.

### Experiment D — Extra Vars from CLI

```bash
# Run only with dummy data in the lab
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-inventory.yml -e 'log_level=TRACE_TEST_ONLY'
```

This run is **expected to fail** on the `log_level` assertion because `--extra-vars` generally has higher precedence than inventory and playbook variables. This experiment explains the mechanism, not how to configure production. Never pass real passwords, SSH keys, or tokens via `-e` on the command line because they risk appearing in process lists and logs.

## 12. Commonly Misunderstood Precedence Rules

| Source/Relationship | Rule to Remember | Example in Lab |
|---|---|---|
| `all` → parent group | Parent group can override `all` | `managed.log_level=WARNING` beats `all.INFO` |
| Parent group → child group | Child group can override parent group | `web.ERROR` beats `managed.WARNING` |
| Two sibling child groups | Alphabetical by group name, unless `ansible_group_priority` is set | `south.DEBUG` beats `web.ERROR` with priority 20 |
| Group → `host_vars` | Host vars beat inventory group vars | `web02.log_level=CRITICAL` beats `south.DEBUG` |
| Inventory vars → play/task vars | Play/task vars generally outrank inventory vars | `vars: log_level: TRACE_TEST_ONLY` in a task |
| Inventory → `-e` | Extra vars have very high precedence | `-e log_level=TRACE_TEST_ONLY` beats `host_vars` |
| `-u` vs `ansible_user` | Connection variable `ansible_user` can override CLI `-u` | Do not treat `-u` as proof of the final SSH user |
| `--limit` vs `-i` | `--limit` only filters within the selected inventory | Pointing `-i` at production is still production |

Do not turn the table above into "all Ansible variables only have 6 levels." In practice there are role defaults, role vars, facts, `set_fact`, `include_vars`, task/block vars, play vars, `vars_files`, and many other sources whose exact ordering is documented under **Variable precedence**. This lab primarily demonstrates **the relationship between inventory groups and host vars**.

### 12.1. Why Shouldn't `group_vars` Hold Every Exception?

`group_vars` fits broadly shared values; `host_vars` fits genuine exceptions. If you place many exceptions into `group_vars` across overlapping ad-hoc groups, a host can be affected unpredictably when a new group is added. Give variables sufficiently specific names (`web_listen_port`, `db_port`, `region_ntp_servers`) when different roles use different concepts, instead of reusing `app_port` for every service and constantly fighting over precedence.

### 12.2. Dictionary Variables Are Not Deep-Merged by Default

Suppose instead of scalar variables you used:

```yaml
# group_vars/all.yml — standalone example, do not add to baseline
app_settings:
  tls_enabled: true
  retries: 3
```

```yaml
# group_vars/web.yml — standalone example
app_settings:
  retries: 5
```

Under the default `hash_behaviour=replace`, **the web group's `app_settings` dictionary normally replaces the entire mapping from `all`**, rather than automatically preserving `tls_enabled`. Do not enable global hash merging as a quick fix because it changes how the entire inventory is resolved. When dictionary merging is needed, deliberately use `combine` in a role/playbook or split out leaf-level variables, with output tests.

## 13. Separating Development, Staging, and Production Inventories

The lab uses one inventory with three local aliases. In real operations, you should generally separate **host sources and secrets by environment**, for example:

```text
inventories/
├── ci/
│   ├── hosts.yml
│   └── group_vars/
├── development/
│   ├── hosts.yml
│   ├── group_vars/
│   └── host_vars/
├── staging/
│   ├── hosts.yml
│   ├── group_vars/
│   └── host_vars/
└── production/
    ├── hosts.yml
    ├── group_vars/
    └── host_vars/
```

Placing `group_vars` alongside each inventory cleanly scopes environment-specific variables. Roles can be reused, but **inventories, connection credentials, and Vault IDs must be separately authorized**.

Operational notes:

- If you run `ansible-playbook -i inventories/production/hosts.yml ... --limit web`, `--limit web` still targets **web in production**, not CI.
- Passing multiple sources `-i inventories/staging/... -i inventories/production/...` causes Ansible to **merge inventories**, rather than treating them as two separate environment runs. Avoid combining sources when intending to check only one environment.
- Do not carry the lab's `ansible_connection: local` into production. Linux typically uses `ssh`, Windows uses `winrm`/`psrp`, and network devices use `network_cli`/`httpapi`.
- Do not put plaintext passwords in inventory/`group_vars`. Use Vault or an environment-scoped secret manager, restricting readers and logs.
- Verify target hosts with `ansible-inventory --graph`, `ansible-playbook --list-hosts`, and `--limit` where needed before check mode and batched rollout.

### Pre-Change Verification Workflow

```mermaid
flowchart TD
    A[Select inventory by environment] --> B[Check --graph and host membership]
    B --> C[Check --host for key hosts]
    C --> D[Check playbook --list-hosts]
    D --> E[Lint / syntax check / assert expected variables]
    E --> F{Right hosts and values?}
    F -->|No| G[Fix inventory or source of truth]
    G --> B
    F -->|Yes| H[--check --diff on lab/staging where modules support it]
    H --> I[Approve, deploy in batches, and post-verify]
```

**Important checkpoint:** `ansible-inventory` can parse static inventories without connecting to hosts, but **dynamic** inventories may call cloud APIs, and hostvars variables can be sensitive. Never save production `--list`/`--host` outputs into public artifacts. When a CI report is needed, export **only selected fields confirmed not to contain secrets**.

## 14. Common Errors and Remediation

| Symptom | Common Cause | How to Check |
|---|---|---|
| Host appears multiple times in graph | Host belongs to multiple groups | Usually valid; check `--list-hosts` and `inventory_hostname` |
| `web02.log_level` is `ERROR` instead of `CRITICAL` | `host_vars/web02.yml` not loaded, wrong filename or path | Verify exact path `inventories/lab/host_vars/web02.yml`, use `--host web02` |
| `web02.log_level` becomes `ERROR` instead of `DEBUG` when host override removed | `south` lacks `ansible_group_priority: 20` or priority placed wrongly | Place priority in the **inventory source**, not `group_vars/south.yml` |
| `db01.backup_retention_days` is `7` instead of `14` | `host_vars/db01.yml` not loaded | Check exact hostname, directory, YAML, and inventory source |
| `app_tier` undefined | Host not in `web` or `database`, or missing `group_vars` | Inspect `--graph` and corresponding `group_vars` |
| `ansible-inventory --host` is right but task uses different value | Play/task/role vars, `set_fact`, `-e`, `vars_files`, non-inventory precedence | Inspect variable sources in task context, not only inventory |
| `group_vars` not loaded in CI | Runner runs from wrong root, wrong inventory/playbook path, missing vars plugin | Specify `-i` explicitly, match repo layout, inspect `ansible-config` |
| `localhost` runs on controller instead of simulated host | `ansible_connection: local` set in lab | Intended for lab; remove/change in authorized real environments |
| `assert` task fails after editing a host var | Actual value no longer matches `expected_by_host` | Compare against intended change; update expectation only if approved |
| `--limit` mistaken for environment selector | Wrong `-i` was passed | Select environment inventory first; `--limit` only narrows host subset |
| Dictionary loses a key when child group overrides | Default behavior replaces whole mapping | Split variables or use `combine` intentionally; do not arbitrarily turn on global hash merge |
| CI leaks data in inventory output | `--list`/`--host` printed hostvars | Output only approved metadata; protect logs, Vault, and secrets |

## 15. Advanced Practice Exercises

### Exercise 1 — Manually Trace Effective Variables Without Running Ansible

Using only the YAML files in sections 4–7, compute `app_port`, `log_level`, `backup_retention_days`, `region`, and `app_tier` for `web01`, `web02`, and `db01`. Then compare with the table in section 8 and explain **at which exact layer each winning variable is decided**. Do not just name the variable; cite the deciding file/group.

### Exercise 2 — Detect Missing Group Assignment for a New Host

Suppose someone adds `web03` to `web` but forgets to add `north` or `south`. `app_port` and `app_tier` may still resolve, while **`region` will be undefined** if declared nowhere else. Predict how this appears in `--host web03` and the `assert` task. Propose a convention requiring every host to belong to exactly one region group, or add schema validation in CI.

### Exercise 3 — Sibling Group Ordering Effect

Temporarily remove `log_level` from `host_vars/web02.yml` and change `south`'s `ansible_group_priority` from `20` to `1`. Predict `log_level` for `web02` and `db01`. Explain using sibling group alphabetical order **without claiming 'role always beats region'**. Restore the baseline afterward.

### Exercise 4 — Distinguish Inventory Variables from `-e`

Run `verify-inventory.yml` with `-e log_level=TRACE_TEST_ONLY` in the lab. Why do assertions checking `log_level` fail even though `ansible-inventory --host` (without extra vars) did not change? State benefits and risks of allowing CI callers to pass arbitrary `-e` into multi-host configuration jobs.

### Exercise 5 — Multi-Environment Design

Starting from the lab inventory, propose three separate inventories for development, staging, and production. Which shared role configuration values should stay in role defaults? Which must live in environment-specific `group_vars`, `host_vars`, or a secret manager? Design a guard so a development CI job **cannot** accidentally use the production inventory and credentials.

### Exercise 6 — Handling Dictionary Variables

`group_vars/all.yml` contains `app_settings: { retries: 3, tls_enabled: true }`, while `group_vars/web.yml` contains `app_settings: { retries: 5 }`. With default merge behavior, is `tls_enabled` still present on `web01`? Explain why leaf-level variables or `combine` inside a role are preferable when preserving other keys, rather than assuming Ansible always deep-merges.

## 16. Lab Completion Checklist

- [ ] `hosts.yml` properly defines parent group `managed`, groups `web`/`database`/`north`/`south`, and the three host aliases.
- [ ] `web01` belongs to `web` + `north`; `web02` belongs to `web` + `south`; `db01` belongs to `database` + `south`.
- [ ] `south`'s `ansible_group_priority: 20` is placed **in the inventory source**, not inside `group_vars/south.yml`.
- [ ] `group_vars` and `host_vars` files match group/host names, directories, and YAML syntax.
- [ ] `ansible-inventory --graph` and `--host web01/web02/db01` match the predicted table.
- [ ] `--list-hosts` returns exactly the three aliases with no external hosts.
- [ ] `verify-inventory.yml` uses `assert` to verify effective values without altering real hosts.
- [ ] Understand why `host_vars` beats groups and why `-e`/play vars can change runtime task results.
- [ ] No plaintext secrets or production inventory in the lab; no public exposure of `--list`/`--host` output from sensitive environments.
- [ ] In real usage, inventories are split per environment with appropriate lint, syntax check, check mode, review, and rollout processes.

## Official References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): parent/child groups, hosts in multiple groups, `group_vars`/`host_vars`, merging, and `ansible_group_priority`.
- [Ansible — `ansible-inventory` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--graph`, `--vars`, `--host`, `--list`, `--playbook-dir`, and limitations of `--export`.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): host/group variables, variable precedence, scope, and `hostvars`.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): distinguishing config, CLI options, play keywords, inventory, and `-e`.
- [Ansible — YAML inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/yaml_inventory.html): YAML inventory format, children, hosts, and vars.
- [Ansible — `host_group_vars` vars plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/host_group_vars_vars.html): paths for loading `group_vars` and `host_vars` from inventory/playbook.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): selecting hosts with group patterns and `--limit`.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): verifying conditions with `that`, `fail_msg`, and `success_msg`.
