# Intentionally Combining Dictionaries or Lists Instead of Relying on Implicit Overrides in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between **variable precedence** and **data merging** in Ansible.
- Recognize when a dictionary in `group_vars` or `host_vars` overrides an entire same-named dictionary from another source, dropping important subkeys.
- Use the `ansible.builtin.combine` filter to merge multiple dictionaries, explicitly choosing `recursive=true` and list behavior via `list_merge`.
- Distinguish merging lists by **equal elements** from merging lists of objects by an **identifier key**.
- Structure default variables, environment variables, and host exceptions into separate layers that are easy to review and test.
- Verify final configuration results before applying a playbook or role across many hosts, while minimizing secret exposure in logs and diffs.

## 1. Scenario: Changing One Port Drops TLS Configuration

A DevOps team uses Ansible to configure services across `web` hosts. The shared variable file contains this dictionary:

```yaml
# inventories/production/group_vars/all.yml
app_config:
  http:
    port: 8080
    tls:
      enabled: false
      certificate: ""
  logging:
    level: info
    format: json
```

An operator wants to change the port for the `web` group, so they add:

```yaml
# inventories/production/group_vars/web.yml
app_config:
  http:
    port: 8443
```

With Ansible's default setting `hash_behaviour=replace`, the `app_config` variable from the higher-precedence source **replaces the entire same-named dictionary**. On hosts in group `web`, the final data can end up containing only:

```yaml
app_config:
  http:
    port: 8443
```

The `http.tls` and `logging` keys from the earlier definition **are not automatically retained**. A template accessing `app_config.http.tls.enabled` may therefore fail with a missing variable/attribute error, or produce an incomplete configuration if the template applies an unintended fallback.

This example assumes group `web` belongs to `all` and no other variable source overrides `app_config`. In real projects, `vars`, `include_vars`, role variables, or extra vars also influence the final value. The key lesson is **never assume dictionaries deep-merge automatically**.

### 1.1. Two Distinct Operations

| Concern | Meaning | Mechanism |
| --- | --- | --- |
| **Variable precedence** | When the same variable name is defined multiple times, which source determines the active value? | Ansible's variable precedence rules |
| **Dictionary merge** | Given two distinct dictionaries, which keys should be kept, replaced, or added? | The `combine` filter and `recursive` parameter |
| **List merge** | When two dictionaries contain list fields, should the list be replaced, appended, kept, or deduplicated? | The `list_merge` parameter |
| **Merge by identifier key** | For lists of objects with `name`/`id` fields, how should objects sharing an identifier be combined? | Keyed dictionary structures or dedicated filters |

**Variable precedence is not a deep-merge algorithm.** Same-name replacement happens before any filter can merge data: once an earlier dictionary has been replaced, a filter cannot restore the lost keys.

## 2. Understanding Variable Precedence Before Merging Data

Ansible supports many variable sources: role defaults, inventory, `group_vars`, `host_vars`, play vars, role vars, `set_fact`, `include_vars`, and extra vars (passed via `-e`). A higher-precedence source can override the value of a same-named variable from a lower source.

Common relationships encountered in practice:

| Source | Typical Use | Notes |
| --- | --- | --- |
| `roles/<role>/defaults/main.yml` | Role default values, easy to override | Low precedence, suited for public configuration |
| `group_vars/all.yml` | Variables shared across all inventory hosts | Suitable for shared environment-wide defaults |
| `group_vars/<group>.yml` | Host group variables | For the same name, a specific group usually outranks `all` |
| `host_vars/<host>.yml` | Exception for a single host | Usually outranks group vars |
| Play vars / role vars / `set_fact` | Execution-time variables | Have distinct precedence levels; do not treat as one flat tier |
| `-e` / `--extra-vars` | Explicit run-time overrides | Very high precedence; govern carefully in CI |

This table **is not the full precedence order**; Ansible has many layers, including parent/child groups, dynamic inventory variables, `include_vars`, and fact caches. On conflicts, consult the precedence documentation for your exact Ansible version and inspect that host's variable sources.

If multiple groups define the same variable, do not rely on implicit load order as a "business rule." In large infrastructures, adding a new group can alter final values without anyone touching the playbook. Separate **data layers meant to be merged** into distinctly named variables.

### 2.1. Why Should You Avoid Enabling Global `hash_behaviour=merge`?

You may see this setting in legacy projects:

```ini
# ansible.cfg — shown for recognition, not recommended for adoption
[defaults]
hash_behaviour = merge
```

This mode changes how Ansible handles some same-named dictionaries across sources. However, not all sources or loading mechanisms follow identical merge behavior; roles become harder to reuse, harder to predict across upgrades, and harder to debug. Official Ansible documentation recommends **avoiding global merge mode in new projects**.

Keeping the default `replace` behavior, naming data layers explicitly, and applying `ansible.builtin.combine` where merging is desired makes clear **which layer overrides which**, **how deeply it merges**, and **how lists are handled**.

## 3. Merging Dictionaries with `ansible.builtin.combine`

`combine` is a filter plugin built into `ansible-core`; common invocation:

```jinja2
{{ base_config | ansible.builtin.combine(override_config) }}
```

The filter takes a left-hand dictionary and one or more right-hand dictionaries. When keys collide, **the right-hand dictionary** wins. The short name `combine` also works, though the FQCN `ansible.builtin.combine` clarifies the filter's origin.

### 3.1. Shallow Merge: `recursive=false` (Default)

Given:

```yaml
base:
  server:
    port: 8080
    tls: false
  logging:
    level: info

patch:
  server:
    port: 8443
```

Using:

```jinja2
{{ base | ansible.builtin.combine(patch) }}
```

Result:

```yaml
server:
  port: 8443
logging:
  level: info
```

Top-level key `logging` did not collide so it is preserved; however, the entire left-hand `server` dictionary was replaced by the right-hand `server`, losing `server.tls`. This is a **shallow merge**.

### 3.2. Deep Merge: `recursive=true`

With the exact same two variables:

```jinja2
{{ base | ansible.builtin.combine(patch, recursive=true) }}
```

Result:

```yaml
server:
  port: 8443
  tls: false
logging:
  level: info
```

`recursive=true` descends into nested dictionaries and replaces only colliding keys. If one side supplies a scalar while the other supplies a dictionary at the same key, the structures cannot merge as dictionaries; the right-hand value replaces that key. Therefore, **merging does not automatically fix schema design bugs or type mismatches**.

### 3.3. Layering Multiple Dictionaries in Explicit Order

When applying defaults → environment → host:

```jinja2
{{
  app_default_config
  | ansible.builtin.combine(
      app_environment_overrides,
      app_host_overrides,
      recursive=true,
      list_merge='replace'
    )
}}
```

Order matters here: `app_host_overrides` is last and wins when colliding with environment settings; `app_environment_overrides` wins over matching defaults. The expression expresses an **intentional configuration rule** reviewable in Git.

This multi-argument form requires no changes to `hash_behaviour`. When mixing positional and keyword arguments, list all dictionaries to merge before `recursive`/`list_merge`.

## 4. Handling Lists: Choose an Explicit Policy Instead of Expecting Auto-Append

When dictionaries contain lists, the outcome also depends on `list_merge`. Consider:

```yaml
base:
  listeners:
    - http
    - metrics

patch:
  listeners:
    - metrics
    - https
```

Applying:

```jinja2
{{ base | ansible.builtin.combine(patch, list_merge='replace') }}
```

Each `list_merge` value produces a different result:

| `list_merge` | Merged `listeners` | Meaning |
| --- | --- | --- |
| `replace` | `[metrics, https]` | Right-hand list **replaces the entire** left-hand list; default |
| `keep` | `[http, metrics]` | Keep left-hand list, discard corresponding right-hand list |
| `append` | `[http, metrics, metrics, https]` | Append right-hand list to end; duplicates possible |
| `prepend` | `[metrics, https, http, metrics]` | Prepend right-hand list to start; duplicates possible |
| `append_rp` | `[http, metrics, https]` | Remove elements from left list present in right list, then append right list |
| `prepend_rp` | `[metrics, https, http]` | Remove elements from left list present in right list, then prepend right list |

The `_rp` suffix stands for "remove present." It does **not** mean "deduplicate all elements across the final list" or "merge objects by ID." For example, if base is `[a, a, b]` and patch is `[b, c, c]`, `append_rp` can still produce `[a, a, b, c, c]`: duplicates appearing within a single side may still remain.

For configuration lists, **choosing `replace` when each environment owns the full list** is usually cleaner and safer than implicit appending. Choose `append`/`append_rp` only when business requirements clearly specify additive layers and you have verified ordering, duplicates, and the impact of list mutations.

### 4.1. Combining `recursive` and `list_merge`

Both parameters can be used together:

```yaml
base:
  server:
    host: 0.0.0.0
    allowed_networks:
      - 10.0.0.0/8

patch:
  server:
    allowed_networks:
      - 192.168.0.0/16
```

```jinja2
{{ base | ansible.builtin.combine(
    patch,
    recursive=true,
    list_merge='append'
) }}
```

Result:

```yaml
server:
  host: 0.0.0.0
  allowed_networks:
    - 10.0.0.0/8
    - 192.168.0.0/16
```

Note the semantics of the data: "appending allowed networks" **expands access permissions**. For security settings, decide explicitly whether a list must be replaced completely or inherited. Do not blindly pick `append` just to keep all older values.

### 4.2. Lists of Dictionaries: They Do Not Auto-Merge by `name`

Consider a user list:

```yaml
users_default:
  - name: deploy
    role: reader
  - name: audit
    role: reader

users_override:
  - name: deploy
    role: admin
```

If you write:

```jinja2
{{ {'users': users_default}
   | ansible.builtin.combine(
       {'users': users_override},
       list_merge='append_rp'
     )
}}
```

The elements `{name: deploy, role: reader}` and `{name: deploy, role: admin}` are **two distinct dictionaries**, so they are not treated as the same user. The result can contain **two records named `deploy`**, yielding invalid or unpredictable configuration.

There are two safer approaches:

**Approach A — Represent data as a dictionary keyed by a stable identifier.**

```yaml
users_default:
  deploy:
    role: reader
  audit:
    role: reader

users_override:
  deploy:
    role: admin
```

```jinja2
{{ users_default
   | ansible.builtin.combine(users_override, recursive=true)
}}
```

Result:

```yaml
deploy:
  role: admin
audit:
  role: reader
```

When each user has a unique key, merging becomes a dictionary merge by identifier. If the target module requires a list, transform the data appropriately in a template or with conversion filters, confirming the format the module expects.

**Approach B — Use a filter specialized for merging lists of dictionaries by an attribute.** The `community.general` collection provides `community.general.lists_mergeby` to merge objects by a key such as `name`:

```jinja2
{{ users_default
   | community.general.lists_mergeby(users_override, 'name')
}}
```

Approach B reuses the **list structure** from the start of this section. It requires a compatible `community.general` collection installed on the control node; pin its version in `requirements.yml` and inspect ordering and output. You cannot substitute `list_merge='append_rp'` for `lists_mergeby` and expect "merge by name" semantics.

## 5. Organizing Multi-Environment Configuration into Separate Variable Layers

A practical pattern separates three data sources:

1. **Base defaults:** full schema and shared fallback values for the role.
2. **Environment overrides:** only keys the environment needs to adjust.
3. **Host overrides:** genuine exceptions for individual machines.

Each layer has a **distinct variable name**. At one explicit point in the role, Ansible combines them into `app_effective_config`.

### 5.1. Illustrative Project Layout

```text
ansible-config-demo/
├── ansible.cfg
├── inventories/
│   └── production/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── web.yml
│       └── host_vars/
│           └── web-prod-02.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── app_config/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── config.yml.j2
```

This example writes a **demo configuration** file at `/etc/ansible-vars-demo/config.yml` without starting an actual application service. Its purpose is to clarify the merged output and how to verify it before operating across multiple hosts.

### 5.2. Target Host Inventory

`inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.61
          ansible_user: deploy
        web-prod-02:
          ansible_host: 192.0.2.62
          ansible_user: deploy
```

Both IPs belong to the documentation range and must be replaced with authorized test machines. Running the actual playbook requires Ansible on the control node, working SSH connectivity, compatible Python on target hosts, and elevated privileges for operations under `/etc`.

### 5.3. Role Defaults: Full Base Schema

`roles/app_config/defaults/main.yml`:

```yaml
---
app_default_config:
  http:
    port: 8080
    tls:
      enabled: false
      certificate: ""
  logging:
    level: info
    format: json
  allowed_cidrs:
    - "10.0.0.0/8"

app_environment_overrides: {}
app_host_overrides: {}
```

This defines the **complete schema**, including nested keys. Two empty override dictionaries ensure tasks still run cleanly in environments needing no overrides. When inventory supplies `app_environment_overrides` or `app_host_overrides`, it replaces that specific **override layer**, rather than duplicating `app_default_config`.

### 5.4. Group Vars: Environment Override Layer

`inventories/production/group_vars/web.yml`:

```yaml
---
app_environment_overrides:
  http:
    port: 8443
    tls:
      enabled: true
      certificate: /etc/app/certs/site.crt
  logging:
    level: warning
  allowed_cidrs:
    - "10.20.0.0/16"
```

`app_environment_overrides` contains only the production values to change. It does not need to repeat `logging.format` from defaults because `recursive=true` retains unchanged keys. The `allowed_cidrs` field here is a list that should be **replaced completely**, so `list_merge='replace'` is chosen explicitly.

### 5.5. Host Vars: Justified Exception Layer

`inventories/production/host_vars/web-prod-02.yml`:

```yaml
---
app_host_overrides:
  http:
    tls:
      certificate: /etc/app/certs/web-prod-02.crt
```

Only `web-prod-02` uses a different certificate path. Host `web-prod-01` has no `host_vars` file, so it receives the empty dictionary `app_host_overrides: {}` from role defaults.

### 5.6. Tasks: Merging and Validating the Result

`roles/app_config/tasks/main.yml`:

```yaml
---
- name: Merge configuration in order of base, environment, host
  ansible.builtin.set_fact:
    app_effective_config: >-
      {{
        app_default_config
        | ansible.builtin.combine(
            app_environment_overrides,
            app_host_overrides,
            recursive=true,
            list_merge='replace'
          )
      }}

- name: Validate minimum configuration fields
  ansible.builtin.assert:
    that:
      - app_effective_config.http.port is number
      - app_effective_config.http.port >= 1
      - app_effective_config.http.port <= 65535
      - app_effective_config.http.tls.enabled is boolean
      - app_effective_config.allowed_cidrs is sequence
      - app_effective_config.logging.level in ['debug', 'info', 'warning', 'error']
    fail_msg: "Effective configuration does not meet minimum schema"

- name: Create directory for demo configuration
  ansible.builtin.file:
    path: /etc/ansible-vars-demo
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Write demo configuration from merged dictionary
  ansible.builtin.template:
    src: config.yml.j2
    dest: /etc/ansible-vars-demo/config.yml
    owner: root
    group: root
    mode: "0644"
```

`set_fact` creates a **differently named** result variable. Never write `set_fact: app_default_config=...` to overwrite the input variable itself: that makes tracing sources difficult and can cause variable precedence surprises in later tasks.

`assert` validates the minimum schema before writing the file; conditions can be expanded to validate detailed list element types, paths, or business rules. For data containing secrets, do not debug the whole dictionary and consider `no_log` to avoid exposing values in failure output.

### 5.7. Template and Playbook

`roles/app_config/templates/config.yml.j2`:

```jinja2
# Generated by Ansible. Do not edit manually.
{{ app_effective_config | to_nice_yaml(indent=2) }}
```

`to_nice_yaml` serializes the data structure into readable YAML; this is a pure data config example, independent of Nginx-specific or application-specific syntax.

`playbooks/site.yml`:

```yaml
---
- name: Manage demo configuration on web hosts
  hosts: web
  become: true
  gather_facts: false
  roles:
    - app_config
```

`ansible.cfg` at project root:

```ini
[defaults]
roles_path = ./roles
```

Run commands from the **project root directory** so Ansible locates the role properly. Different environments and search orders may pick up other Ansible config files, so fix the working directory or set paths explicitly in CI.

### 5.8. Expected Output on Both Hosts

For `web-prod-01`, the effective dictionary is:

```yaml
http:
  port: 8443
  tls:
    enabled: true
    certificate: /etc/app/certs/site.crt
logging:
  level: warning
  format: json
allowed_cidrs:
  - "10.20.0.0/16"
```

For `web-prod-02`, all of the above stays the same **except**:

```yaml
http:
  tls:
    certificate: /etc/app/certs/web-prod-02.crt
```

The second snippet shows only the **differing key**, not the entire final output for `web-prod-02`. Even though the host override specifies only one path, `recursive=true` preserves the port, TLS flag, logging settings, and allowed CIDRs from the earlier two layers.

Nothing in this example checks whether the referenced certificate file actually exists or is consumed by a real application; that belongs to a subsequent application deployment role.

## 6. Choosing a List Merge Policy by Data Type

No single `list_merge` strategy fits every case. Decide based on **business semantics**:

| Data Type | Starting Option to Consider | Why |
| --- | --- | --- |
| Firewall allowlists, access CIDRs, user permissions | `replace` | Each environment defines the complete list, avoiding lingering stale permissions |
| Service listening port lists | Usually `replace` | Ordering and entries directly affect network state |
| Lists of independent add-on plugins | `append` or `append_rp` where appropriate | Allows environments to add entries; check for duplicates |
| Ordered processing pipelines | `prepend`/`append` per specification | Order carries meaning; must have tests |
| Lists of objects with unique `name`/`id` | Dictionary keyed by ID or `lists_mergeby` | `combine` list strategies do not merge objects by identifier |

If you want to **remove** a default element, `append` is not a removal mechanism. `replace` is usually clearer for declaring a new final list; if you need "add/remove specific elements" logic, design dedicated `add_items`/`remove_items` variables and apply a validated transformation rather than hoping intent is inferred.

**Note on `null` and missing data:** a key with value `null` in a higher-precedence dictionary can overwrite a meaningful value on the left. `combine` does not automatically treat `null` as "skip." If the application rejects `null`, validate the schema and clarify whether the user meant to clear the value or inherit the default.

## 7. How to Verify Before Applying Across Many Hosts

This lesson on combining variables connects directly to consistent Ansible operations: before modifying files, services, or infrastructure settings, you must know the **effective value on every host**.

### 7.1. Checking Inventory and Playbook

From the root of `ansible-config-demo/`:

```bash
# View web group and host list.
ansible-inventory -i inventories/production/hosts.yml --graph

# Validate playbook syntax and static structure.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --syntax-check

# Verify targeted hosts and tasks Ansible lists.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --list-tasks
```

`--syntax-check` does not evaluate all runtime data or verify the final schema. `--list-hosts` does not reveal merged dictionary values. To verify the result, run the variable computation with real data on target hosts—for example, validating with `assert`/`debug` on staging.

### 7.2. Previewing Changes and Limiting Hosts

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --limit web-prod-02 \
  --check --diff
```

`--check` asks modules to simulate changes; `--diff` shows how target configurations would change. On a fresh host, if `/etc/ansible-vars-demo` does not yet exist, the `file` task in check mode will not actually create the directory, which may prevent the subsequent `template` task from fully simulating its diff. When this occurs, test on a disposable staging host and investigate the reason rather than treating check-mode output as a guarantee of live execution.

For sensitive variables such as passwords and tokens, **do not enable diff or debug the entire configuration**. Vault encrypts variables at rest, yet does not automatically mask data if templates, `debug`, or modules print it to output. Manage decryption keys, restrict log access, and apply `no_log: true` where needed.

### 7.3. Verifying Final Values Without Guessing

In a test environment **containing no secrets**, you can temporarily add a debug task to the role after `set_fact`:

```yaml
- name: Inspect merged configuration in test environment
  ansible.builtin.debug:
    var: app_effective_config
```

This snippet is **supplemental testing guidance**, not included in the original example role. In real deployments, validating against a schema and post-conditions is generally better than dumping full configs into pipeline logs. You can check ports, key names, or a fingerprint of non-sensitive configuration, and confirm the service responds properly afterward.

### 7.4. Checking Idempotency

After a successful real run on a test machine, run the exact same configuration again. The `template` task should normally report no changes once file content and metadata match. If it reports `changed` every time, investigate unstable data sources, shifting list ordering, random/timestamp rendering in templates, or external modifications outside Ansible. Those are classic causes of **configuration drift** or non-deterministic builds.

## 8. Design Mistakes and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Overriding port drops TLS or logging keys | Same dictionary name overridden by variable precedence | Split into `base`/`overrides` names and use `combine(recursive=true)` |
| Used `combine` yet subkeys still disappear | Forgot `recursive=true`, performing only a shallow merge | Add `recursive=true` and verify types on both sides |
| Lists get appended when full replacement was intended | Used `list_merge='append'`/`append_rp` | Choose `replace` per specification and compare output |
| List contains two users with the same `name` but different `role` | Assumed `append_rp` merges objects by identifier | Switch to a dictionary keyed by `name` or use a dedicated filter |
| Enabled `hash_behaviour=merge` and projects behave inconsistently | Relied on global merge mode and source load ordering | Return to default `replace` and merge explicitly in one expression |
| Host has different configuration despite using the same role | Overridden in `host_vars`, play vars, `set_fact`, or extra vars | Inspect all host variable sources and remove ambiguous duplicates |
| Final dictionary contains `null` or wrong list/scalar types | Inputs violate schema; merge does not fix types | Validate with `assert`; distinguish missing data from intent to clear |
| Template always reports `changed` | Non-deterministic rendering or changing input data | Inspect controlled diffs, remove random values, normalize sorting |
| Debug/diff task leaks secrets | Printed full dictionary or sensitive template | Restrict logs, use Vault/secret manager, and apply `no_log` as required |
| Production run picks up dev values | Wrong inventory, environment variable, or extra vars | Check `--list-hosts` and verify effective values on a test host |

A technically valid merge expression can still violate **configuration policy**. For instance, keeping an older subnet in an allowlist across environments is faithful to `append` yet may violate security policy. Teams should document alongside variable declarations whether each list is meant to be **replaced**, **appended**, or **merged by identifier key**.

## 9. Self-Check Exercises

**Exercise 1 — Implicit Override.** Given `group_vars/all.yml` declaring `site_config: {server: {port: 80, tls: false}, log: info}` and `group_vars/web.yml` declaring `site_config: {server: {port: 443}}`. Under default behavior, are `tls` and `log` kept automatically? Explain the mechanism.

**Exercise 2 — Shallow vs. Deep Merge.** Given `base = {'a': {'x': 1, 'y': 2}, 'b': 3}` and `patch = {'a': {'y': 9}}`, write the results of `base | combine(patch)` and `base | combine(patch, recursive=true)`.

**Exercise 3 — Choosing a List Policy.** Given `base = [web, metrics]` and `patch = [metrics, admin]`. Compute the results under `replace`, `append`, and `append_rp`. If the list is a production access allowlist, which strategy do you prefer, and why?

**Exercise 4 — List of Objects by ID.** One list contains `{name: deploy, role: reader}`; the override layer contains `{name: deploy, role: admin}`. Why does `append_rp` not update the role in place? Propose an alternative data structure.

**Exercise 5 — Merging Three Layers.** Using `app_default_config`, `app_environment_overrides`, and `app_host_overrides` from the example, write the expression producing the final config, explain the precedence order, and identify the fields on `web-prod-02`.

**Exercise 6 — Pre-Run Controls.** You are preparing to deploy to 50 hosts via dynamic inventory. Describe how to verify target hosts, validate final schema/values, test on one host, and prevent secret leakage in diff/logs. Why is `--syntax-check` not enough?

**Answer hints:** (1) No, the same-named dictionary is replaced wholesale by the higher-precedence source by default. (2) Shallow merge produces `a: {y: 9}` and `b: 3`; deep merge keeps `a.x=1` and updates `a.y=9`. (3) Respectively `[metrics, admin]`, `[web, metrics, metrics, admin]`, and `[web, metrics, admin]`; an allowlist should usually use `replace` so permissions are defined completely. (4) The two objects differ so neither eliminates the other; use a dictionary keyed by `name` or `lists_mergeby`. (5) `base | combine(env, host, recursive=true, list_merge='replace')`; `web-prod-02` differs only in certificate path while keeping environment values for other fields. (6) Inspect inventory, `--list-hosts`, run `assert` on final data, scope with `--limit`, test first, and protect secrets; syntax checks do not evaluate full runtime state.

## References

- [Ansible builtin combine filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html): `recursive` and `list_merge` parameters.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible-core/2.19/playbook_guide/playbooks_filters.html): examples of combining dictionaries and lists.
- [Ansible configuration: hash_behaviour](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): why global merging should be avoided in new projects.
- [community.general.lists_mergeby](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lists_mergeby_filter.html): merging lists of dictionaries by an identifier key.
- [Ansible variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): configuration and variable precedence rules.

## Summary

In Ansible, **variable overriding** and **data merging** are two separate mechanisms. By default, a same-named dictionary from a higher-precedence source drops subkeys from earlier definitions. To configure multiple environments consistently, keep **defaults**, **environment overrides**, and **host overrides** in separate variables, then merge them at one explicit place using `ansible.builtin.combine`. Specify `recursive` and `list_merge` according to data semantics—especially for access lists and lists of objects. Validating the final data structure, limiting hosts, using check mode thoughtfully, and verifying post-conditions turn variable composition into an explicit, reviewable, and safer operation at infrastructure scale.
