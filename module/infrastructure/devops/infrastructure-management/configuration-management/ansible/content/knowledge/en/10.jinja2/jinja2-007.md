# Combining Data with `combine` and Handling Nested Structures in Ansible

When managing multiple hosts with Ansible, a configuration rarely comes from a single source. There may be **application defaults**, **environment-specific values for staging/production**, and **exceptions for a single host**. These values are typically YAML dictionaries containing nested dictionaries and lists. If you overwrite an entire dictionary just to alter one small field, you can accidentally wipe out needed defaults.

The **`ansible.builtin.combine`** filter merges multiple dictionaries into a single resulting dictionary, with explicit rules for **which value wins on key collisions**, **whether nested dictionaries are merged**, and **how lists are handled**. This filter is provided by Ansible in its Jinja2 expression environment; it is not a built-in filter in every standalone Jinja2 program.

This lesson belongs to the **Jinja2** chapter of the Ansible mastery path. You will learn how to combine layered data, handle nested dictionaries and lists, use the merged output in playbooks/templates, avoid conflicts with Ansible variable precedence, and verify changes before deploying configurations across multiple hosts.

## 1. Practical Problem: Default Configuration and Overrides

Suppose an application has a baseline configuration:

```yaml
app_defaults:
  name: catalog-api
  web:
    host: 127.0.0.1
    port: 8080
    tls:
      enabled: false
      cert_path: /etc/catalog/tls.crt
  logging:
    level: info
    format: json
```

In production, you only need to change the port and enable TLS:

```yaml
prod_overrides:
  web:
    port: 8443
    tls:
      enabled: true
  logging:
    level: warning
```

You want to obtain the final configuration:

```yaml
name: catalog-api
web:
  host: 127.0.0.1
  port: 8443
  tls:
    enabled: true
    cert_path: /etc/catalog/tls.crt
logging:
  level: warning
  format: json
```

The override specifies **only the changed fields**. The remaining fields stay intact from defaults. This requires a **deep merge** (*deep/recursive merge*). Using a shallow dictionary overwrite would drop nested entries like `web.host` and `web.tls.cert_path`.

Think of `combine` as building a **resulting dictionary** from ordered input layers:

```text
Defaults (app_defaults)
        │
        ▼
Environment overrides (prod_overrides)
        │
        ▼
Host overrides (if any)
        │
        ▼
Effective configuration (app_effective)
        │
        ▼
Jinja2 template / module / role
```

When applying changes to real hosts, **only the effective configuration** should feed template rendering or module calls. That ensures the playbook enforces the intended system state.

## 2. Syntax and Precedence Rules of `combine`

Basic syntax:

```jinja2
{{ left_dictionary | combine(right_dictionary) }}
```

When two dictionaries contain the same key at the same level, **the right-hand value wins** (by default). Keys present on only one side are preserved.

Example:

```yaml
left:
  color: blue
  retries: 2

right:
  retries: 5
  enabled: true
```

Expression:

```jinja2
{{ left | combine(right) }}
```

Result:

```yaml
color: blue
retries: 5
enabled: true
```

`combine` returns a **new dictionary** for the evaluated expression. It does not permanently mutate `left` or `right` in inventory; to reuse the result in later tasks, assign it to a variable such as `app_effective` or pass it directly to a module parameter.

### Merging Multiple Layers in Order

You can pass multiple dictionaries:

```jinja2
{{ app_defaults | combine(env_overrides, host_overrides) }}
```

Or pass a list of dictionaries:

```jinja2
{{ [app_defaults, env_overrides, host_overrides] | combine }}
```

For colliding keys, the precedence order in this example is:

```text
app_defaults  <  env_overrides  <  host_overrides
   (lowest)         (higher)          (highest)
```

**This override order is determined explicitly by the `combine` expression itself.** It does not automatically mirror Ansible's *variable precedence* when loading inventory, playbooks, roles, and extra vars. Both mechanisms are contrasted carefully below.

### Full Filter Name

In Ansible, you can use the short form:

```jinja2
{{ app_defaults | combine(prod_overrides, recursive=true) }}
```

Or the fully qualified collection name (*FQCN*), making plugin lookup explicit:

```jinja2
{{ app_defaults | ansible.builtin.combine(prod_overrides, recursive=true) }}
```

Examples in this lesson mostly write `combine` for readability; they refer to Ansible's filter.

## 3. Shallow Merge vs. Deep Merge with `recursive`

The most important parameter of `combine` is `recursive`:

- `recursive=false` is the **default**: a nested dictionary on the right **replaces the entire** value under the same key on the left.
- `recursive=true`: if both sides of a key are dictionaries, Ansible **descends into child keys** and merges them using the same precedence rule.

### 3.1. Default: Shallow Merge

Using `app_defaults` and `prod_overrides` from Section 1:

```jinja2
{{ app_defaults | combine(prod_overrides) }}
```

The `web` section of the output becomes:

```yaml
web:
  port: 8443
  tls:
    enabled: true
```

`host` and `cert_path` **disappear from the `web` branch**, because the entire `web` value on the left was replaced by the `web` dictionary on the right. The same happens to `logging`: `format: json` is lost.

This is **not an Ansible bug**. It is the expected behavior of a shallow merge. It simply does not match the goal of "keep defaults, override a few nested fields".

### 3.2. Enabling `recursive=true` to Keep Unoverridden Branches

```jinja2
{{ app_defaults | combine(prod_overrides, recursive=true) }}
```

Result:

```yaml
name: catalog-api
web:
  host: 127.0.0.1
  port: 8443
  tls:
    enabled: true
    cert_path: /etc/catalog/tls.crt
logging:
  level: warning
  format: json
```

Path-by-path breakdown:

| Path | Default | Override | Result with `recursive=true` |
| --- | --- | --- | --- |
| `name` | `catalog-api` | None | `catalog-api` |
| `web.host` | `127.0.0.1` | None | `127.0.0.1` |
| `web.port` | `8080` | `8443` | `8443` |
| `web.tls.enabled` | `false` | `true` | `true` |
| `web.tls.cert_path` | Certificate path | None | Keeps path |
| `logging.level` | `info` | `warning` | `warning` |
| `logging.format` | `json` | None | `json` |

Deep merging only applies when both sides are dictionaries at the branch being merged. If the right side replaces a dictionary with a string, number, `null`, or list, the right-hand value **replaces the whole branch**. `recursive=true` does not convert types or fix schema mismatches.

### 3.3. Understanding `null` Values

Example:

```yaml
defaults:
  tls:
    enabled: true
    certificate: /etc/app/tls.crt

override:
  tls: null
```

`defaults | combine(override, recursive=true)` yields `tls: null`: a `null` on the right **does not mean "undeclared"**. Likewise, an empty list or empty string can be an intentional override.

If your business rules treat `null` as "use default", **design an explicit normalization step** before merging. Do not strip `false`, `0`, `[]`, or `null` blindly, as they often represent valid desired states.

## 4. Six `list_merge` Modes When Data Contains Lists

For dictionaries containing lists, setting `recursive=true` alone **does not decide** how lists are combined. `combine` provides the `list_merge` parameter with six modes:

- `replace` (default): the new list replaces the old list.
- `keep`: keeps the old list if both sides define a list at the same key.
- `append`: appends elements of the new list to the **end** of the old list.
- `prepend`: places elements of the new list at the **beginning** of the old list.
- `append_rp`: removes from the old list any elements also present in the new list, then appends the new list at the end.
- `prepend_rp`: removes from the old list any elements also present in the new list, then places the new list at the beginning.

This policy applies when the filter encounters **matching list values**; it does not merge dictionaries inside lists by a business key.

### Unified Example

```yaml
base:
  allowed_ports:
    - 22
    - 443

patch:
  allowed_ports:
    - 443
    - 8443
```

Results by mode:

| `list_merge` | `allowed_ports` Result | Meaning |
| --- | --- | --- |
| `replace` | `[443, 8443]` | Keeps only `patch`'s list |
| `keep` | `[22, 443]` | Keeps `base`'s list |
| `append` | `[22, 443, 443, 8443]` | Concatenates, allowing duplicates |
| `prepend` | `[443, 8443, 22, 443]` | Puts new list first |
| `append_rp` | `[22, 443, 8443]` | Drops old items matching new list, appends new list |
| `prepend_rp` | `[443, 8443, 22]` | Drops old matching items, puts new list first |

Usage:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='replace') }}
{{ base | combine(patch, recursive=true, list_merge='append_rp') }}
```

Choose the policy based on what the list represents. For **upstream endpoints of an application**, `replace` is usually predictable because each environment defines its complete endpoint set. For **additive feature tags**, `append_rp` can work if Ansible's element equality rules fit your items.

### Does `_rp` Remove All Duplicates?

**No.** `append_rp` and `prepend_rp` only drop items from the **left** list that also appear in the right list; they are not a global "unique" deduplicator.

Example:

```yaml
base:
  labels: [a, a, b, c]

patch:
  labels: [c, d, d]
```

`base | combine(patch, list_merge='append_rp')` gives:

```yaml
labels: [a, a, b, c, d, d]
```

Both `a` duplicates already in the left list remain, and both `d` duplicates in the right list remain. Therefore, when you need a **unique set of elements**, define an explicit normalization step, considering the `unique` filter if data types and ordering permit.

**Do not use the result above to auto-generate firewall rules or access allowlists** without verifying schema and impact. That example demonstrates list merging mechanics, not a complete security policy.

## 5. Combining Nested Dictionaries and Lists

Consider a multi-level configuration:

```yaml
default_service:
  web:
    port: 8080
    tls:
      enabled: false
      protocols:
        - TLSv1.2
    upstreams:
      - app01.internal
      - app02.internal
  telemetry:
    enabled: true
    tags:
      - common

environment_override:
  web:
    tls:
      enabled: true
      protocols:
        - TLSv1.3
    upstreams:
      - app02.internal
      - app03.internal
  telemetry:
    tags:
      - production
```

Applying:

```jinja2
{{ default_service |
   combine(environment_override, recursive=true, list_merge='append_rp') }}
```

Result:

```yaml
web:
  port: 8080
  tls:
    enabled: true
    protocols:
      - TLSv1.2
      - TLSv1.3
  upstreams:
    - app01.internal
    - app02.internal
    - app03.internal
telemetry:
  enabled: true
  tags:
    - common
    - production
```

Here both `web.tls` and `telemetry` dictionaries merge **recursively**, while lists merge with `append_rp`. Notice that `protocols` now contains `TLSv1.3` alongside `TLSv1.2` instead of replacing `TLSv1.2`. That is only valid if you intentionally want to **keep** older protocols; for security settings or lists meant to replace entirely, `list_merge='replace'` is more appropriate.

**A single `list_merge` parameter applies uniformly to every list merged in that expression.** If different fields need different policies (e.g. `tls.protocols` must be replaced completely while `telemetry.tags` are appended), split the merge into explicit steps or prepare each branch separately. Do not pass `append_rp` globally and silently assume every list behaves right.

## 6. Complete Playbook Example: Defaults → Environment → Host

An easy-to-test pattern is defining three **differently named** dictionaries and using `combine` to build an effective variable.

File `merge-config-demo.yml` runs on localhost to inspect the data, requiring no SSH to other machines:

```yaml
---
- name: Practice multi-layer configuration merging
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    base_config:
      app:
        name: catalog-api
        replicas: 2
      web:
        listen_port: 8080
        tls:
          enabled: false
          cert_path: /etc/catalog/tls.crt
        upstreams:
          - app01.internal
          - app02.internal
      logging:
        level: info
        format: json

    environment_config:
      web:
        listen_port: 8443
        tls:
          enabled: true
        upstreams:
          - app02.internal
          - app03.internal
      logging:
        level: warning

    host_config:
      app:
        replicas: 3
      logging:
        format: text

    effective_config: >-
      {{
        base_config |
        ansible.builtin.combine(
          environment_config,
          host_config,
          recursive=true,
          list_merge='replace'
        )
      }}

  tasks:
    - name: Print merged configuration
      ansible.builtin.debug:
        msg: "{{ effective_config | to_nice_yaml(indent=2) }}"

    - name: Verify expected values after merge
      ansible.builtin.assert:
        that:
          - effective_config['app']['name'] == 'catalog-api'
          - effective_config['app']['replicas'] == 3
          - effective_config['web']['listen_port'] == 8443
          - effective_config['web']['tls']['enabled'] | bool
          - effective_config['web']['tls']['cert_path'] == '/etc/catalog/tls.crt'
          - effective_config['web']['upstreams'] == ['app02.internal', 'app03.internal']
          - effective_config['logging']['level'] == 'warning'
          - effective_config['logging']['format'] == 'text'
```

Run from the file's directory:

```bash
ansible-playbook -i localhost, -c local merge-config-demo.yml
```

Expected: `assert` succeeds, environment and host overrides apply, and `app.name` and `web.tls.cert_path` from defaults are preserved. `upstreams` uses the environment list because `list_merge='replace'` is specified.

`localhost,` is an inline inventory; the trailing comma tells Ansible it is a host list, not a file path. Together with `connection: local`, this runs on the control node mainly to verify expressions and **does not configure remote servers**.

### Why Use `assert`?

`debug` shows "what the data looks like", whereas `assert` enforces **the data contract**: the upstream list was replaced, the port is right, the certificate path did not vanish, and host overrides have the expected precedence. Testing these assertions lowers the risk of deploying mismerged configurations to real systems.

Try changing `recursive=true` to `recursive=false`; observe how several assertions fail because default branches disappear. Try changing `list_merge='replace'` to `append_rp` to see `upstreams` become `[app01.internal, app02.internal, app03.internal]`, and reason about why that represents a meaningful behavioral change.

## 7. Using the Effective Configuration in Templates and Ansible Tasks

Once `effective_config` is built, a real playbook can pass it to a Jinja2 template. Sample `templates/catalog.env.j2`:

```jinja2
APP_NAME={{ effective_config['app']['name'] }}
APP_PORT={{ effective_config['web']['listen_port'] }}
TLS_ENABLED={{ effective_config['web']['tls']['enabled'] | ternary('true', 'false') }}
LOG_LEVEL={{ effective_config['logging']['level'] }}
```

Corresponding task in a playbook managing authorized hosts:

```yaml
- name: Render application config from merged data
  ansible.builtin.template:
    src: templates/catalog.env.j2
    dest: /etc/catalog/catalog.env
    owner: root
    group: root
    mode: '0644'
  notify: Reload catalog service
```

When rendered content does not change, `template` typically reports `ok` and skips triggering the handler. When inventory/vars data changes, the rendered output changes and the task reports `changed`. This supports Ansible's **idempotence** and **convergence**.

This task is only a snippet within a real playbook; ensure the destination directory exists, the service has a matching handler, and the account has sufficient privileges. If the file contains **secrets**, `mode: '0644'` is inappropriate. For sensitive data, apply stricter permissions, protect data at rest using Vault or a secret manager, and limit log output via `no_log: true` on relevant tasks.

### Using Per-Host Variables

You can place `base_config` in role defaults, `environment_config` in environment `group_vars`, and `host_config` in `host_vars` with a clear variable loading design. The same `combine` expression then generates **per-host configurations**.

For example, `web01` sets `host_config.app.replicas=3`, while `web02` has no host override. If `host_config` is optional, default it when absent—while still verifying any provided override is a dictionary.

Keeping shared configuration logic in roles and environment/host data in inventory lets one playbook manage many servers consistently. For reuse across repositories, roles or plugins can be packaged in collections with deliberate version management.

## 8. Lists of Dictionaries: An Important Limitation of `combine`

Not every list holds plain strings or numbers. In infrastructure configs, lists often contain **named objects**:

```yaml
base:
  users:
    - name: deploy
      shell: /bin/bash
    - name: auditor
      shell: /bin/sh

patch:
  users:
    - name: deploy
      groups:
        - ops
```

If you run:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='append_rp') }}
```

Ansible **does not automatically match elements by `name: deploy` to merge two dictionaries for the same user**. Dictionary elements are compared as whole objects; `{name: deploy, shell: /bin/bash}` differs from `{name: deploy, groups: [ops]}`. The result can end up with **two `deploy` entries**, causing errors or duplicate operations in loops.

### Option 1: Design Dictionaries Keyed by Identifier

When names are unique keys, a cleaner model is:

```yaml
base:
  users:
    deploy:
      shell: /bin/bash
      groups:
        - deploy
    auditor:
      shell: /bin/sh

patch:
  users:
    deploy:
      groups:
        - ops
```

Expression:

```jinja2
{{ base | combine(patch, recursive=true, list_merge='replace') }}
```

Produces:

```yaml
users:
  deploy:
    shell: /bin/bash
    groups:
      - ops
  auditor:
    shell: /bin/sh
```

`deploy.shell` is preserved; `deploy.groups` is updated by the override. When you need to feed this into a `loop` expecting `key`/`value`, convert the mapping into a list:

```yaml
- name: View usernames and config from mapping
  ansible.builtin.debug:
    msg: "{{ item.key }} has shell {{ item.value['shell'] }}"
  loop: "{{ merged_config['users'] | dict2items }}"
```

Here `merged_config` is the dictionary previously assigned from `base | combine(patch, recursive=true)`. Using a mapping avoids guessing item identity by list index.

### Option 2: Use a Dedicated Filter for Lists of Dictionaries

If the schema cannot be changed and lists must be merged by `name`, the `community.general` collection provides **`community.general.lists_mergeby`** to merge elements by an identifying attribute:

```jinja2
{{ base['users'] | community.general.lists_mergeby(patch['users'], 'name', recursive=true) }}
```

This is a **different filter**, not part of `ansible.builtin.combine`. Install the collection and confirm version compatibility before using it. Specify the exact identifier key for matching and how colliding fields behave, and verify every item has a valid `name` key.

In many projects, **normalizing data into mappings keyed by ID/name before merging** is the easiest pattern to validate and maintain.

## 9. Distinguishing `combine` from Ansible Variable Precedence

This is a very common design mistake: two variable files define **the same dictionary name**, and the author expects Ansible to deep-merge the branches automatically.

Example:

```yaml
# Role or group default
app_settings:
  web:
    port: 8080
    tls:
      enabled: false
```

In a higher-precedence variable source:

```yaml
app_settings:
  web:
    port: 8443
```

Under standard default settings, **the higher-precedence `app_settings` definition replaces the earlier definition**, rather than preserving `web.tls.enabled`. That is Ansible's **variable precedence** resolving variables.

`combine` runs **after the input dictionaries already exist**. Therefore, to merge intentionally, give the source variables **distinct names**:

```yaml
app_defaults:
  web:
    port: 8080
    tls:
      enabled: false

app_env_override:
  web:
    port: 8443
```

And compute the effective variable:

```jinja2
{{ app_defaults | combine(app_env_override, recursive=true) }}
```

The two mechanisms have distinct roles:

| Mechanism | When Applied | What Determines Order |
| --- | --- | --- |
| Variable precedence | When Ansible resolves variables from multiple sources | Ansible's precedence rules (inventory, play, role, extra vars, etc.) |
| `combine` | When evaluating an expression over existing dictionaries | Operand order and `recursive` / `list_merge` parameters |

Ansible has a `hash_behaviour=merge` setting in `ansible.cfg`, but official documentation **discourages** relying on it in new projects because it creates hard-to-predict behavior and reduces portability. `combine(recursive=true)` works independently of `hash_behaviour` and keeps merging explicit right where it happens.

## 10. Missing Data, Wrong Types, and Errors During Merging

A syntactically valid merge expression does not guarantee valid inputs. Define what type each layer must be:

- `app_defaults`: **required** dictionary containing the standard schema.
- `environment_config`: **optional** dictionary, may be empty.
- `host_config`: **optional** dictionary, may be empty.
- Specific nested fields like `web.port` or `logging.level`: must have valid types and value ranges.

### Use `default({})` When an Override Layer Is Optional

If `host_config` is undefined:

```jinja2
{{ app_defaults | combine(host_config | default({}), recursive=true) }}
```

`default({})` supplies an empty dictionary **when the variable is undefined**. It does not convert `host_config: null` or a string into a dictionary. Using `default({}, true)` also replaces falsey values, which can easily **hide schema errors**; validate types first.

### Validate Types Instead of Guessing

A playbook can run `assert` before merging:

```yaml
- name: Verify combine inputs
  ansible.builtin.assert:
    that:
      - app_defaults is mapping
      - (environment_config | default({})) is mapping
      - (host_config | default({})) is mapping
    fail_msg: "Configuration layers must be YAML mappings"
```

The Jinja2 test `is mapping` identifies dictionaries/mappings. This helps when data comes from dynamic inventories, another team's JSON/YAML files, or a secret manager.

If a nested dictionary could be `null` or a list when it must be a mapping, validate that specific branch too, for example:

```yaml
- name: Verify web branch of default configuration
  ansible.builtin.assert:
    that:
      - app_defaults['web'] is defined
      - app_defaults['web'] is mapping
      - app_defaults['web']['port'] is number
      - app_defaults['web']['port'] | int > 0
      - app_defaults['web']['port'] | int <= 65535
```

This assumes `app_defaults` was already confirmed to be a mapping in the previous task. Real configs may allow ports as numeric strings; decide explicitly whether to cast types or reject non-conforming schemas.

### Handling Non-Existent Fields

Instead of performing deep access without knowing whether all keys exist:

```jinja2
{{ effective_config['web']['tls']['cert_path'] }}
```

validate preconditions or use `default` **when the value is optional**:

```jinja2
{{ effective_config['logging']['format'] | default('json') }}
```

If a value is required for the application to run safely, an `assert` task failing early is better than silently picking an inappropriate value.

### Reading Keys with Square Brackets

A dictionary key might be named `items`, `keys`, or `values`, colliding with dictionary method names. In nested data from APIs, cloud tags, or dynamic inventories, keys may also contain hyphens or dots.

Prefer:

```jinja2
{{ effective_config['metadata']['owner-team'] }}
{{ effective_config['metadata']['items'] }}
```

Compared to `effective_config.metadata.items`, bracket syntax clearly expresses **reading a data key's value**.

## 11. Observing Merge Results and Pre-Deployment Verification

A sound workflow in development or staging:

1. **Identify inputs:** which `group_vars`, `host_vars`, role defaults, and playbook vars contribute to each layer?
2. **Validate data types:** verify each layer is a mapping, required fields have values, and schemas match.
3. **Print merged data in test environments:** use `debug` with `to_nice_yaml` to inspect structure.
4. **Add `assert` checks:** verify critical values, especially deep branches and lists with custom merge policies.
5. **Check inventory and host scope:** confirm the playbook will not accidentally target unintended environments.
6. **Preview changes:** use `--check --diff` on modules that support it.
7. **Run on a few test hosts**, then re-run with unchanged inputs to check idempotence and verify the live service.

Example:

```yaml
- name: Print merged web configuration
  ansible.builtin.debug:
    msg: "{{ effective_config['web'] | to_nice_yaml(indent=2) }}"
```

Playbook check commands for the target inventory:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff
```

`--check` simulates changes within what modules support; it does not replace real test runs. `--diff` can expose passwords or tokens if templates contain secrets. Only print non-sensitive data in `debug`, protect CI logs, and apply `no_log: true` on sensitive tasks where needed. **Ansible Vault** encrypts sensitive data at rest, but does not automatically prevent it from appearing in task output.

### Checklist for Interpreting `combine` Output

| Question | What to Check |
| --- | --- |
| Which layer gets final override priority? | Order in `combine(base, env, host)` |
| Is there nested data? | `recursive=true` if child keys must be kept |
| Are lists additive or replacement sets? | Choose `list_merge` deliberately |
| Do lists contain objects with identifier keys? | `combine` does not merge list elements by `name` |
| Could an override layer be missing? | `default({})` and `assert` type checks |
| Do `false`/`0`/`null` values carry meaning? | Do not strip or replace them arbitrarily |
| Is the result validated before rendering? | `assert` and business rules |
| Are accounts, tokens, or keys in the data? | Protect sources, file permissions, and logs |
| Multiple hosts and environments? | Verify inventory, group/host vars, `--limit` |

## 12. Common Pitfalls and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `web.tls.cert_path` disappears after merge | Using shallow merge, `recursive=false` | Set `recursive=true` to preserve child keys |
| Old list disappears | Default `list_merge='replace'` | Choose `append` or `append_rp` if business logic requires merging |
| List contains duplicate elements | Used `append` or inputs already had duplicates | Pick matching policy; do not assume `_rp` enforces global uniqueness |
| Two `name: deploy` entries appear | Merging a list of dictionaries does not match by `name` | Restructure as a keyed mapping or use a merge-by-ID filter |
| Host override has no effect | Wrong `combine` operand order | Put higher-priority overrides later in the chain |
| Branch vanishes when defined in `group_vars`/`host_vars` | Variable precedence replaces the whole same-named dictionary | Use distinct variable names and explicit `combine` |
| `combine` raises a type error | Input is list/string/null instead of mapping | `assert: is mapping` before merging |
| `default({})` does not fix the error | Override was defined as `null` or wrong type | Clean up source or reject invalid schema |
| `false` gets overwritten unexpectedly | Misused `default(value, true)` | Distinguish undefined from falsy |
| Actual config differs from debug output | Variable precedence, different template, hostvars, stale cache | Inspect live inputs per host and rendered output |
| Config changed but service ignores it | Missing handler or missing validation/health check | Attach `notify` and verify service |
| `debug` output leaks secrets | Printed entire dictionary containing secrets | Limit fields, use Vault/`no_log`, and protect logs |

Troubleshooting sequence: **source dictionaries → data types → layer order → `recursive`/`list_merge` → effective value → template/module → system state**. Breaking it into stages clarifies whether the problem lies in inputs, merging, or host application.

## 13. Practice and Self-Check Questions

### Practice 1: Overriding a Deep Key

Create two dictionaries:

```yaml
base:
  database:
    host: db.internal
    port: 5432
    options:
      ssl: false
      timeout: 30
patch:
  database:
    options:
      ssl: true
```

Test `base | combine(patch)` and `base | combine(patch, recursive=true)`. Confirm that **only** the second expression preserves `database.host`, `database.port`, and `database.options.timeout`.

### Practice 2: Observing the Six List Modes

Use the `allowed_ports` example from Section 4. Run each of the six `list_merge` modes in a localhost playbook, print with `debug`, and compare against the results table. Then add duplicate items to both left and right lists to observe the limit of `append_rp`.

### Practice 3: Three Configuration Layers in a Role

1. Create `app_defaults` with `web.port`, `web.tls`, and `logging`.
2. Create `app_env_override` changing only `web.port`.
3. Create `app_host_override` changing only `logging.level`.
4. Compute `app_effective` with `combine` and `recursive=true`.
5. Use `assert` to verify unoverridden fields remain intact.
6. Render a non-sensitive config file in the lab using `ansible.builtin.template`.
7. Re-run the playbook without changing inputs; verify the file is not rewritten and the `template` task reports no spurious changes.

### Practice 4: List of Dictionaries

Use `users` from Section 8. Try `append_rp` to observe two `deploy` entries, then switch to a dictionary keyed by username and merge with `recursive=true`. Explain why the second design is better when each username needs a single unified config.

### Self-Check Questions

**1. Does `combine` perform a deep merge by default?**  
No. `recursive=false` is the default, so a nested dictionary on the right replaces the entire nested dictionary on the left.

**2. In `base | combine(env, host, recursive=true)`, which layer wins on key collisions?**  
`host`, because it appears after `env` and `base`.

**3. Does `list_merge='append_rp'` guarantee no duplicate elements in the resulting list?**  
No. It removes elements from the left list that appear in the right list and then appends the right list; duplicates already inside either list can remain.

**4. Can `combine` automatically merge a list of users by their `name` field?**  
Not by default. `combine` merges dictionaries by **dictionary keys**; for lists of dictionaries, normalize to a mapping or use a specialized filter.

**5. Why should you avoid defining the same `app_settings` variable in multiple sources and expecting deep merging?**  
Because standard Ansible variable precedence selects the highest-precedence definition and replaces the whole dictionary. For explicit merging, use distinct input variable names and `combine`.

**6. When `host_config` is undefined, how do you treat it as an empty dictionary?**  
`host_config | default({})`. If the variable has the wrong type or is `null`, validate schema separately.

**7. Is `list_merge='replace'` always less safe?**  
No. For lists representing a complete set of endpoints or protocol versions managed as a single unit, replacing the old list with the new one is predictable and often the right choice.

**8. Why must you validate the effective configuration before running on many hosts?**  
Because merge outcomes depend on layer order, per-host inputs, and list-merge policy; one wrong branch can make templates generate unintended configurations across an entire host group.

When combining configurations with Jinja2 in Ansible, treat each dictionary as **a data layer with an explicit schema and precedence**. `combine` lets you express layering rules intentionally; `recursive` controls nested dictionaries, while `list_merge` controls lists. Designing clean structures, validating results with `assert`, and checking changes before rollout help playbooks, roles, and collections maintain consistent infrastructure across environments.

## References

- [Ansible — ansible.builtin.combine filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html)
- [Ansible — Combining hashes and manipulating data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
- [Ansible — Configuration settings (`hash_behaviour`)](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible community.general.lists_mergeby filter](https://docs.ansible.com/projects/ansible/latest/collections/community/general/lists_mergeby_filter.html)
