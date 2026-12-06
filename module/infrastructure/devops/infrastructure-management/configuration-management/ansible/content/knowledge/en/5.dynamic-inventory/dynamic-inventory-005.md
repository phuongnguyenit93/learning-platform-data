# Grouping by Attributes with `constructed` and `keyed_groups` in Ansible

## 1. The Problem: Host Groups Change Along with Infrastructure

In infrastructure where VMs, container hosts, or cloud instances are frequently created and deleted, manually maintaining `prod`, `web`, `database`, and `region_hcm` groups easily drifts from reality. A new web server carrying `environment=prod` and `app_role=web` metadata should automatically belong to the relevant groups; when a server moves to staging, its group memberships should also change according to the source data.

**Constructed inventory** solves the *attribute-based grouping* part: Ansible takes the already-known list of hosts and variables, evaluates Jinja2 expressions, and places hosts into groups whose names or conditions are derived from data. This technique lets playbooks target the right hosts by role, environment, region, and policy instead of re-entering hostname lists.

This lesson is in the **Dynamic Inventory** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. This skill supports inventory management, target connectivity, selecting `hosts:` for playbooks, using Jinja2 variables, applying roles/collections, managing secrets with Vault, and verifying change scope before multi-host deployments.

After this lesson, you will be able to:

1. Explain when `ansible.builtin.constructed` runs and why the order of inventory sources determines the outcome.
2. Distinguish `groups`, `keyed_groups`, and `compose`.
3. Write configurations using metadata such as `environment`, `app_role`, and `region` to build groups like `env_prod`, `role_web`, and `region_hcm`.
4. Create parent groups with `parent_group` and use dynamic groups in playbook host patterns.
5. Verify with `ansible-inventory --graph`, `--list`, `--host`, and `--list-hosts` without accessing managed nodes.

## 2. Where Does Constructed Sit in the Inventory Flow?

**`ansible.builtin.constructed` is an inventory plugin included in `ansible-core`.** It does not call cloud APIs to discover hosts, nor does it generate hosts from IP ranges. It operates on **hosts and variables already supplied by preceding inventory sources**, or valid facts from a fact cache when configured appropriately.

A typical flow:

```mermaid
flowchart TD
    A["Initial host source<br/>YAML / INI / cloud inventory plugin"] --> B["Hosts and host variables<br/>already loaded into inventory"]
    B --> C["ansible.builtin.constructed"]
    C --> D["compose<br/>compute new variables with Jinja2"]
    D --> E["groups<br/>evaluate true/false conditions"]
    D --> F["keyed_groups<br/>generate group names from values"]
    E --> G["Inventory with added memberships"]
    F --> G
    G --> H["ansible-inventory / host pattern / playbook"]
```

The three options of `constructed` have distinct roles:

| Option | Input | Output | When to use |
| --- | --- | --- | --- |
| `compose` | Jinja2 expression evaluated from host variables | Adds or recomputes **host variables** | Normalize the `environment` value to lowercase |
| `groups` | Mapping `group_name: conditional_expression` | Adds host to a **fixed-name group** if condition is true | A `prod_web` group for machines that are both production and web |
| `keyed_groups` | A configuration list with `key`, `prefix`, `separator`, etc. | Auto-generates **group names from attribute values** | `environment=prod` → `env_prod`; `region=hcm` → `region_hcm` |

With `groups`, the author defines group names up front; with `keyed_groups`, names are formed from actual host values. Both can coexist, and a single host can belong to multiple groups.

### What Is Available When the Plugin Runs?

- Variables supplied by **previously loaded** inventory sources, such as `environment`, `app_role`, `tags`, or `region`.
- Variables computed by `compose` during `constructed` processing so that `groups` and `keyed_groups` can use them afterward.
- Data from a fact cache **if caching is configured and the data has not expired**. Do not assume every host already has `ansible_facts`.

During the inventory build stage, full playbook-runtime magic variables like `hostvars` and `groups` are not available in the usual way. Never write `constructed` expressions that depend on the results of `gather_facts` about to run in a playbook: that step happens **after** the inventory is built.

## 3. Preparing the Example: Host Source and Input Attributes

This example uses **two files as two inventory sources**. The first file provides hosts and metadata; the second uses `constructed` to group them. No cloud account, SSH access, or real managed nodes are needed to verify the structure.

### 3.1. File 1: `hosts.yml`

Create `hosts.yml` on the control node:

```yaml
---
all:
  hosts:
    web01:
      ansible_host: 192.0.2.11
      environment: prod
      app_role: web
      region: hcm
      tags:
        compliance: pci

    web02:
      ansible_host: 192.0.2.12
      environment: prod
      app_role: web
      region: hanoi

    db01:
      ansible_host: 192.0.2.21
      environment: prod
      app_role: database
      region: hcm
      tags:
        compliance: pci

    webstg01:
      ansible_host: 192.0.2.31
      environment: staging
      app_role: web
      region: hcm

    utility01:
      ansible_host: 192.0.2.41
      region: hanoi
```

The `192.0.2.x` IPs are for illustration only. In this inventory inspection exercise, Ansible does not need to connect to them.

In this example, `web01` has three key classification attributes: `environment=prod`, `app_role=web`, and `region=hcm`. `utility01` only has `region`; intentionally omitting `environment` and `app_role` helps observe how missing attributes are handled.

### 3.2. File 2: `constructed.yml`

Create `constructed.yml`:

```yaml
---
plugin: ansible.builtin.constructed
strict: false

compose:
  normalized_environment: "environment | default('unknown') | lower"

groups:
  web_servers: "app_role | default('') == 'web'"
  prod_web: >-
    (environment | default('')) == 'prod'
    and (app_role | default('')) == 'web'
  pci_scope: "(tags | default({})).get('compliance', '') == 'pci'"

keyed_groups:
  - key: normalized_environment
    prefix: env
    parent_group: by_environment

  - key: app_role
    prefix: role
    parent_group: by_role

  - key: region
    prefix: region
    parent_group: by_region
```

**Reading each part of the configuration:**

- `plugin: ansible.builtin.constructed` selects the inventory plugin by FQCN; this plugin ships with `ansible-core`.
- `strict: false` skips expressions that cannot be evaluated due to missing data, preventing a host from being dropped from inventory simply for lacking metadata.
- `compose.normalized_environment` creates a new variable from `environment`. For `utility01`, which lacks that attribute, the variable receives `unknown`.
- `groups.web_servers` matches hosts with `app_role=web`. `prod_web` applies two conditions simultaneously. `pci_scope` inspects an attribute inside the `tags` mapping; the expression uses `default({})` to avoid errors when a host has no `tags`.
- `keyed_groups` takes the corresponding values to generate `env_prod`, `role_web`, or `region_hcm`. `parent_group` gathers generated groups under parent groups such as `by_environment`.

In `compose` and `groups`, string values are **Jinja2 expressions**, usually written without outer `{{ ... }}` delimiters. That is the plugin's syntax, distinct from interpolating values into strings inside a template file.

> **YAML note:** `prod_web: >-` folds a multi-line expression into one string for readability; it is not two separate keys. Values under `groups` are conditional expressions, not host lists.

## 4. Loading Sources in Order and Verifying

Run these commands on the control node from the directory containing both files:

```bash
# First source creates hosts; second uses attributes to build groups
ansible-inventory -i hosts.yml -i constructed.yml --graph

# Structured inventory data output
ansible-inventory -i hosts.yml -i constructed.yml --list

# Aggregated variables specifically for web01
ansible-inventory -i hosts.yml -i constructed.yml --host web01

# View which hosts will receive tasks when targeting a dynamic group
ansible -i hosts.yml -i constructed.yml prod_web --list-hosts
```

`ansible-inventory --graph` confirms **created groups and memberships**, while `--host` confirms `normalized_environment` for a specific host. `--list-hosts` only resolves target selection; it **does not open SSH connections** or modify configuration.

### 4.1. Expected Results

| Host | Groups from `groups` | Groups from `keyed_groups` |
| --- | --- | --- |
| `web01` | `web_servers`, `prod_web`, `pci_scope` | `env_prod`, `role_web`, `region_hcm` |
| `web02` | `web_servers`, `prod_web` | `env_prod`, `role_web`, `region_hanoi` |
| `db01` | `pci_scope` | `env_prod`, `role_database`, `region_hcm` |
| `webstg01` | `web_servers` | `env_staging`, `role_web`, `region_hcm` |
| `utility01` | No conditional groups | `env_unknown`, `region_hanoi` |

Besides the groups in the table, every host belongs to `all`; each dynamic group generated by `keyed_groups` is also linked as a child of `by_environment`, `by_role`, or `by_region` respectively.

For example, the environment-related subtree is expected to have this hierarchy:

```text
@by_environment:
  @env_prod:
    web01
    web02
    db01
  @env_staging:
    webstg01
  @env_unknown:
    utility01
```

This is a condensed diagram of **one branch**, not the full `--graph` output. A single host can appear in several other branches without creating duplicate machines.

### 4.2. Why Does `-i` Order Matter?

Running it like this is correct:

```bash
ansible-inventory -i hosts.yml -i constructed.yml --graph
```

If reversed:

```bash
# Placing constructed before the host-creating source defeats the example's purpose
ansible-inventory -i constructed.yml -i hosts.yml --graph
```

At the time `constructed.yml` is processed, the hosts from `hosts.yml` do not exist yet. Consequently, `constructed` has no hosts to assign memberships to; hosts appearing later **do not cause `constructed` to re-run automatically**.

When using an **inventory directory**, Ansible reads sources in the directory alphabetically by filename. You can name them:

```text
inventory/
  00-hosts.yml
  99-constructed.yml
```

Then inspect:

```bash
ansible-inventory -i inventory/ --graph
```

A fixed ordering in filenames lets operations and CI reproduce the exact same result. With cloud inventories, put the host-fetching plugin config first and `constructed.yml` after it. Some cloud plugins already support `compose`, `groups`, and `keyed_groups` directly in their own configuration, allowing grouping right as the plugin collects hosts.

## 5. Distinguishing `groups` and `keyed_groups` in Practice

### `groups`: Boolean Rules Creating Fixed-Name Groups

Definition:

```yaml
groups:
  web_servers: "app_role | default('') == 'web'"
  prod_web: >-
    (environment | default('')) == 'prod'
    and (app_role | default('')) == 'web'
```

For each host, Ansible evaluates the expression. If true, the host is added to the corresponding group; if false, it is not. The names `web_servers` and `prod_web` **do not change** when source attributes take on new values.

Use `groups` for business rules like "production web servers", "hosts subject to PCI policy", or "hosts running a specific image", since these are conditions rather than a single attribute value.

### `keyed_groups`: One Group per Attribute Value

Definition:

```yaml
keyed_groups:
  - key: environment
    prefix: env
  - key: region
    prefix: region
```

If `environment` is `prod`, the group name created with the default `separator` is `env_prod`; for `staging`, it is `env_staging`. If `environment=dev` appears later, Ansible automatically adds `env_dev` **without editing the group list**.

Example conversion table:

| Attribute | Value on host | `prefix` | Group name |
| --- | --- | --- | --- |
| `environment` | `prod` | `env` | `env_prod` |
| `environment` | `staging` | `env` | `env_staging` |
| `app_role` | `web` | `role` | `role_web` |
| `app_role` | `database` | `role` | `role_database` |
| `region` | `hcm` | `region` | `region_hcm` |

Use `keyed_groups` when you want to group by **every valid value** of an attribute: environment, region, role, CPU architecture, or a consistent infrastructure management label.

### Neither Completely Replaces the Other

- `groups.prod_web` expresses the **intersection** of two conditions: production environment **and** web role.
- `keyed_groups` creates one group per **key value**. With two different keys, you typically get two group hierarchies (e.g., `env_prod` and `role_web`), and can then use the host pattern `env_prod:&role_web` to take their intersection when running a playbook.

Do not create a dedicated group for every combination of attributes when a clean host pattern works; group counts can explode quickly when metadata has many values.

## 6. Customizing Group Names and Parent Group Structures

`keyed_groups` supports several useful options:

| Option | Effect | Example |
| --- | --- | --- |
| `key` | Variable name or expression from host variables providing the classification value | `environment`, `tags.Role` |
| `prefix` | Prefix placed before the value | `env`, `region` |
| `separator` | Character separating prefix and value; defaults to `_` | `env_prod` |
| `parent_group` | Creates/links a parent group containing the newly generated groups | `by_environment` → `env_prod` |
| `default_value` | Fallback value when attribute is empty string or `None` (since ansible-core 2.12) | `unknown` |
| `trailing_separator` | Controls trailing separator when value is empty (since 2.12) | `false` |
| `leading_separator` | Plugin-level option controlling leading separator when there is no prefix (since 2.11) | `false` |

Example removing the underscore between prefix and value:

```yaml
keyed_groups:
  - key: environment
    prefix: "env-"
    separator: ""
```

With `environment=prod`, the raw name formed is `env-prod`. However, Ansible normalizes invalid characters in group names; the default setting can convert `-` into `_`, making the final group name differ from the initially concatenated string. In inventories used for patterns and `group_vars`, the least confusing choice is standard names containing letters, digits, and underscores, such as `env_prod`.

Without `prefix`, the default `_` separator can produce names starting with `_`. Setting `leading_separator: false` removes the leading separator when there is no prefix; another option is setting `separator: ""`. To avoid accidental group name collisions across attributes, this example intentionally uses prefixes everywhere.

Parent group example:

```yaml
keyed_groups:
  - key: environment
    prefix: env
    parent_group: by_environment
```

When `prod` and `staging` exist, Ansible creates `env_prod` and `env_staging` and attaches them as **child groups** of `by_environment`. Hosts belonging to a child group also belong to its parent group according to inventory rules.

**Do not confuse `default_value` with Jinja2's `default(...)`.** In the main example, `compose` creates `normalized_environment` using `default('unknown')`, so even hosts missing `environment` are placed into `env_unknown`. By contrast, if you use `keyed_groups` directly on `environment` when it is absent on a host, the rule cannot infer a missing value on its own; you need an expression producing a fallback value or input data validation.

`default_value` and `trailing_separator` cannot be used together on the same `keyed_groups` entry. When compatibility across Ansible versions matters, check on the control node:

```bash
ansible --version
ansible-doc -t inventory ansible.builtin.constructed
```

## 7. `strict: false`, `strict: true`, and Metadata Quality

In real environments, not every host has complete tags. Behavior when an expression errors can determine whether a host appears in the intended group.

| Setting | Main behavior | When to use |
| --- | --- | --- |
| `strict: false` | Skips expressions that cannot be evaluated (often due to missing data) | Heterogeneous inventory data, migrating metadata conventions |
| `strict: true` | Fails with an error when an expression is invalid or cannot be evaluated | Catching schema drift or expression typos early |

For example:

```yaml
groups:
  production: "environment == 'prod'"
```

If `environment` does not exist on `utility01`, the expression can fail. With `strict: false`, this kind of evaluation error is ignored; the host is not added to `production`. With `strict: true`, the error can cause the inventory build to fail. Proactively using `environment | default('')` makes the condition evaluate cleanly to false rather than erroring on a missing variable.

**Trade-off:** `strict: false` is convenient with incomplete data, but can hide misspelled attribute names such as `environmnt` instead of `environment`. For production pipelines with a clear schema, validate input metadata and consider `strict: true` once expressions handle allowed missing attributes.

Verify data before a deployment:

```bash
# Check which hosts entered critical groups
ansible-inventory -i hosts.yml -i constructed.yml --graph

# Find machines whose environment normalized to unknown
ansible -i hosts.yml -i constructed.yml env_unknown --list-hosts

# Verify a specific target host has required variables
ansible-inventory -i hosts.yml -i constructed.yml --host web01
```

If the `env_unknown` group contains unexpected hosts, the root cause usually lies in the source data or normalization expression; fix the metadata at its authoritative source to prevent recurrence.

## 8. Combining with Cloud Inventory Sources and Collections

The main example uses a YAML file to focus on grouping mechanics. In a real system, the host source may come from a cloud plugin, a CMDB, or a VM management API.

Two common ways to organize this:

**Approach A — use `constructed` as a second source:**

```text
00-cloud-inventory.yml  ->  99-constructed.yml
        hostvars                 groups/keyed_groups
```

On the command line, pass the cloud plugin first and `constructed` second:

```bash
# cloud.yml is the inventory plugin config for the provider in use
ansible-inventory -i cloud.yml -i constructed.yml --graph
```

**Approach B — use built-in constructed features directly in the cloud plugin:** many inventory plugins support `compose`, `groups`, and `keyed_groups` natively. The abbreviated snippet below illustrates only the **grouping portion**; a real cloud setup requires the collection, credentials, API permissions, regions, and its own filters:

```yaml
# Part of an amazon.aws.aws_ec2 configuration
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

keyed_groups:
  - key: tags.Environment
    prefix: env
  - key: tags.Role
    prefix: role
```

If an AWS instance carries `Environment=prod` and `Role=web` tags, corresponding groups can be generated from tag data, depending on whether the plugin exposes `tags` variables as expected and whether cloud filters return that host. `amazon.aws.aws_ec2` belongs to the `amazon.aws` collection, **not default `ansible-core`**; install and configure it per the collection documentation. Likewise, attribute names from Azure, GCP, or a CMDB may differ; do not blindly copy `tags.Environment` if actual data only has `labels.env`.

**Key distinction:** `constructed` does not decide which cloud APIs are called or cloud permissions. It only turns already-present metadata into inventory variables/groups according to rules you declare.

## 9. Using Dynamic Groups in Playbooks, Roles, and Deployment Controls

Once inventory contains `env_prod`, `role_web`, and `prod_web`, a playbook can target the right group without knowing specific IPs:

```yaml
---
- name: Inspect production web scope
  hosts: "env_prod:&role_web"
  gather_facts: false
  tasks:
    - name: Print host and classification variables
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          Environment={{ normalized_environment }},
          Role={{ app_role }},
          Region={{ region }}
```

The pattern `env_prod:&role_web` is the **intersection** of both groups; in this example it selects `web01` and `web02`. You could replace it with `hosts: prod_web` since that group was built directly from the condition. The snippet uses `debug` to illustrate scope and variables; no package installation or host connection is needed during host-listing steps.

Verify before running:

```bash
ansible-playbook -i hosts.yml -i constructed.yml site.yml --list-hosts
ansible-playbook -i hosts.yml -i constructed.yml site.yml --syntax-check
```

Here `site.yml` is the playbook you created. `--list-hosts` only displays selected targets; `--syntax-check` validates playbook structure. When replacing `debug` with package installs, Jinja2 templates, or roles, separately evaluate the safety of `--check`/`--diff` and constrain blast radius with `--limit` or `serial` before a real rollout.

### What Do Dynamic Groups Mean for `group_vars`?

If the `env_prod` group has been created, you can have `group_vars/env_prod.yml` to supply production configuration variables to hosts in that group. If `role_web` exists, `group_vars/role_web.yml` can supply shared variables for web servers.

However, **do not assume `constructed` sees all variables from `group_vars/` or `host_vars/`** while building the inventory. Vars plugins are typically processed at a different stage for performance reasons. The `constructed` plugin has a `use_vars_plugins` option in supported versions, though enabling it can increase overhead and alter variable loading timing. The easiest approach to verify is keeping attributes used for **grouping** in the original inventory source (host variables/tags), then using `group_vars` for application settings once groups are built.

If both `env_prod` and `role_web` define the same variable name with different values, the outcome depends on Ansible's precedence and group variable merging rules; avoid assigning conflicting values across orthogonal classification groups. Separating configuration by ownership keeps roles and playbooks easier to reason about.

## 10. Common Errors and How to Isolate Them

| Symptom | Possible cause | Check or fix |
| --- | --- | --- |
| `env_prod` group does not appear | `constructed` ran before loading hosts; or `environment` is missing/wrong case | Check `-i` order and `--host`; normalize via `compose` |
| `ansible-inventory` fails to parse `constructed` file | Missing `plugin`, invalid YAML, unsuitable filename/extension, or plugin not enabled | Run `ansible-doc -t inventory ansible.builtin.constructed`; check YAML and inventory plugin config |
| Unexpected `env_unknown` group appears | Host lacks `environment` or tag name is misspelled | Inspect `--host` and source data; do not hastily delete the host |
| `prod_web` is missing newly created machines | Metadata on new host is missing or lacks `app_role=web` and `environment=prod` | Compare actual hostvars against `groups` expressions |
| Group has an unexpected name | Wrong `prefix`/`separator`, or value contains sanitized characters | Check `--graph`; standardize short, stable metadata with valid characters |
| Expression error when `strict: true` is enabled | Missing variable or syntax error in Jinja2 expression | Add appropriate `default(...)` or fix schema at the source |
| Hosts present, but vars from `group_vars` unseen during grouping | Vars plugins have not run yet at inventory stage | Move classification metadata to base inventory; review `use_vars_plugins` if truly needed |
| Cloud tags changed, but groups did not update | Cloud source/cache still holds stale data or new host is not returned yet | Check inventory fetch time, cache policy, and API permissions |
| Playbook unexpectedly runs on staging | Selected only `role_web` instead of intersecting with `env_prod` | Check `--list-hosts` before running |
| Too many groups generated | Used a nearly unique key like instance ID or timestamp | Group only by attributes with bounded, operationally useful values |

### Two Common Confusions

**Constructed inventory differs from `ansible.builtin.group_by`:** `constructed` processes groups **when loading inventory on the control node**, before the playbook starts. `group_by` is a module run as a task inside a playbook that creates temporary groups from variables available when the task executes. If you want to target hosts via `hosts:` at the start of a play, groups built by `constructed` are usually a better fit.

**Dynamic groups are not permanent machine lists:** if a host's metadata changes or the cloud source stops returning it, membership changes on the next inventory load. Therefore, governed tags, standardized naming, and verifying the host set before every deployment are practical operational requirements.

## 11. Self-Verification Lab Exercise

Practice on the control node using the two provided files `hosts.yml` and `constructed.yml`; no SSH access to the illustrative IPs is required.

1. Run `ansible-inventory -i hosts.yml -i constructed.yml --graph`. Locate the `by_environment`, `by_role`, and `by_region` branches and list the hosts in `env_prod`.
2. Run `ansible -i hosts.yml -i constructed.yml 'env_prod:&role_web' --list-hosts`. Explain why the output includes `web01` and `web02` but excludes `db01`.
3. Change `webstg01.environment` from `staging` to `prod` in a copy of the lab file; observe how `env_staging` and `env_prod` change and `prod_web` gains a host.
4. Remove `app_role` from `web02` in your copy and re-run with `strict: false`. Compare groups from `groups` and `keyed_groups`; note why the host remains in inventory yet is absent from `role_web`.
5. Test `strict: true` with an expression accessing a missing variable without `default(...)`. Record the error, then use `default(...)` to handle intentional missing data.
6. Reverse the order of the two `-i` sources and explain the difference based on when the host source is loaded.
7. Design an additional `tier` classification with `frontend`/`backend` and generate `tier_frontend` and `tier_backend` groups. Verify the real values via `--graph` and `--host`.

**Completion criteria:** you demonstrate that group membership depends on input host variables, create both conditional and keyed groups, distinguish `compose` from `keyed_groups`, use parent groups, and accurately verify host patterns before running a playbook.

## 12. Recommendations for Stable and Safe Operations

Metadata sources should have clear owners and consistent values—for example `prod`/`staging` instead of mixing `production` and `Prod`. Review account, project, cloud region scope, and API permissions before trusting that an inventory lists **all** resources. Use classification attributes with bounded values; a nearly unique key per host creates too many groups to manage.

Never use secrets like tokens, passwords, or private keys as `keyed_groups` values: group names can appear in logs, `--graph` output, or error messages. Secrets should be managed via Vault/secret stores and delivered only to tasks that need them, with `no_log: true` when appropriate. Output from `ansible-inventory --list` and `--host` can also expose internal addresses or sensitive values, so control where they are stored and shared.

In CI/CD, pin `ansible-core` and collection versions, define explicit inventory source ordering, verify critical groups with `--list-hosts`, and roll out production changes in batches. These steps keep targeting and configuration application consistent even as underlying infrastructure changes continuously.

## Official References

- [Ansible — ansible.builtin.constructed inventory](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/constructed_inventory.html): `compose`, `groups`, `keyed_groups`, `strict`, `parent_group`, and variable limitations at the inventory stage.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): plugin usage, inventory sources, and loading order.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): combining plugins to retrieve hosts from dynamic sources.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): organizing hosts, parent/child groups, and variable rules.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--graph`, `--host`, and `--list` commands.
