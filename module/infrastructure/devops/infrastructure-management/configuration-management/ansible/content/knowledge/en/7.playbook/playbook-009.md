# Passing Input Variables with `--extra-vars`

## Lesson Objectives

After completing this lesson in the **Playbook** chapter, you will be able to:

- Explain how `--extra-vars` (abbreviated `-e`) passes runtime values to a playbook without editing source code on each run.
- Supply variables in three common formats: `key=value` strings, JSON objects, and YAML/JSON files prefixed with `@`.
- Distinguish **string**, **number**, **boolean**, **list**, and **dictionary** data types when choosing an input format.
- Understand why extra vars have the **highest precedence in Ansible's variable system** and spot configurations overridden unexpectedly.
- Inspect, constrain, and validate input values so playbooks behave predictably.
- Keep passwords and tokens off the command line; combine Ansible Vault and appropriate secrets management.
- Check syntax, host scope, and predicted changes before deploying across multiple machines.

In the Ansible module on infrastructure configuration automation, the same playbook can target `dev`, `staging`, and `production`, or deploy different application versions. `--extra-vars` provides a way to **pass per-run parameters**, while inventory identifies target machines, roles/collections structure operational logic, Jinja2 renders values into templates, and Vault protects secrets.

## 1. How Does `--extra-vars` Work?

Playbooks define tasks; variables supply the data letting tasks adapt to a specific context. When you run:

```bash
ansible-playbook -i inventory.ini site.yml \
  --extra-vars 'deploy_env=staging release_version=1.4.2'
```

Ansible loads `deploy_env` and `release_version` for that run. Inside the playbook or Jinja2 templates, you can reference them as `{{ deploy_env }}` and `{{ release_version }}`.

```text
                        Input values
                     -e, -e @file, CI/CD
                              |
                              v
Inventory --------> ansible-playbook <-------- Playbook / roles
(hosts, groups, vars)           |
                                v
                      Merge and resolve
                     variable precedence
                                |
                                v
                  Render Jinja2, run tasks on
                        selected hosts
```

**Three points to remember:**

1. Extra vars exist only for the **current run**; they are not saved back into inventory or playbooks.
2. Passing a variable does not automatically alter configuration. The playbook must **reference that variable** for it to affect the corresponding task.
3. Extra vars have high precedence when Ansible resolves **variables with the same name**. Wrong variable names or types can cause errors or override existing settings.

You can pass multiple variables in a single `-e`, or supply `-e` multiple times. Parsing rules and resulting data types depend on the input format.

## 2. Setting Up a Self-Contained Example: Inventory and Variable Inspection Playbook

First, create a test inventory `inventory.ini`:

```ini
[lab]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
lab02 ansible_host=192.0.2.11 ansible_user=deploy
```

The `192.0.2.0/24` range is reserved for documentation. The first examples use only `assert` and `debug` to inspect inputs without modifying target machines. A valid inventory is still required for Ansible to select hosts.

Create `inspect-vars.yml`:

```yaml
---
- name: Display and validate input variables
  hosts: lab
  gather_facts: false

  vars:
    app_name: sample-api
    deploy_env: dev
    release_version: "0.1.0"
    replicas: 1

  tasks:
    - name: Validate provided input values
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_name is match('^[a-z][a-z0-9-]{1,31}$')
          - deploy_env in ['dev', 'staging', 'production']
          - release_version is match('^[0-9]+[.][0-9]+[.][0-9]+$')
          - (replicas | string) is match('^[0-9]+$')
          - (replicas | int) >= 1
          - (replicas | int) <= 10
        fail_msg: "Invalid input variables. Check app name, version, and replicas."

    - name: Print non-sensitive variables
      ansible.builtin.debug:
        msg:
          - "app_name={{ app_name }}"
          - "deploy_env={{ deploy_env }}"
          - "release_version={{ release_version }}"
          - "replicas={{ replicas }}"
          - "replicas_type={{ replicas | type_debug }}"
```

Values in the `vars` block act as **play-level defaults**, allowing the playbook to run with valid baseline values even without extra vars. The `assert` expressions enforce input bounds—for example, `replicas` must represent a positive integer between 1 and 10, and `release_version` must follow `1.4.2` format.

Run with defaults:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml
```

Here, `assert` and `debug` make no changes on target hosts; they do not install packages, write files, or restart services. Later sections reuse this same playbook to compare input formats.

## 3. Method 1: Passing `key=value` Directly

The simplest form is a string of space-separated `name=value` pairs:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'
```

Equivalent long form:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  --extra-vars 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'
```

Key characteristics:

| Expression | Value Ansible Receives from `key=value` | Notes |
| --- | --- | --- |
| `app_name=orders` | String `"orders"` | Suitable for application names |
| `deploy_env=staging` | String `"staging"` | Suitable for environment names |
| `replicas=3` | **String `"3"`** | Not automatically converted to an integer |
| `enabled=false` | **String `"false"`** | Not boolean `false` |
| `port=8080` | String `"8080"` | Needs type conversion for arithmetic |

Crucially, **`key=value` values are parsed as strings**. For instance, `replicas=3` passes `(replicas | int) >= 1` in the playbook, yet `type_debug` reports `str` instead of `int` as produced by JSON/YAML.

If a value contains spaces, equals signs, or special characters, watch out for **two parsing layers**: your shell and Ansible's extra-vars parser. The cleanest way to avoid escaping bugs is to switch to a YAML/JSON file (Section 5) instead of stacking quotes on the CLI.

**Boolean warning:** Never pass `-e 'enabled=false'` and test `when: enabled` expecting it to be `false`. Non-empty strings evaluate as truthy in Jinja. Use JSON/YAML to preserve real boolean types and validate types when needed.

## 4. Method 2: Passing a JSON Object on the CLI

When you need real data types such as numbers, booleans, lists, or dictionaries, pass a JSON object:

```bash
# Example for POSIX shells such as bash/zsh
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"app_name":"orders","deploy_env":"staging","release_version":"1.4.2","replicas":3}'
```

With this format, `replicas` is an **integer**, so `type_debug` normally returns `int`. You can expand JSON to pass lists and nested objects:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"app_name":"orders","deploy_env":"staging","release_version":"1.4.2","replicas":3,"feature_enabled":false,"zones":["zone-a","zone-b"],"labels":{"tier":"api","owner":"platform"}}'
```

| JSON Type | Example | Expected Data Type |
| --- | --- | --- |
| String | `"release_version":"1.4.2"` | String |
| Number | `"replicas":3` | Integer |
| Boolean | `"feature_enabled":false` | Boolean |
| Array | `"zones":["zone-a","zone-b"]` | List |
| Object | `"labels":{"tier":"api"}` | Dictionary |

In JSON, keys and string values require double quotes. `true`, `false`, and `null` are JSON literals—leave them unquoted to preserve their types.

**Shell differences:** Single-quoted JSON examples work conveniently in bash/zsh. Windows PowerShell handles passing quotes to external executables differently across versions; the most portable and testable cross-platform approach is **storing data in a YAML/JSON file and using `-e @file`**. Never copy heavily quoted strings from bash to PowerShell without verifying the result.

## 5. Method 3: Passing a YAML or JSON File with `@`

This is usually the most maintainable approach when you have many variables, complex data types, or shared per-environment parameter sets.

Suggested layout:

```text
ansible-project/
├── inventory.ini
├── inspect-vars.yml
└── vars/
    ├── staging.yml
    └── production.json
```

Create `vars/staging.yml`:

```yaml
app_name: orders
deploy_env: staging
release_version: "1.4.2"
replicas: 3

feature_enabled: false

zones:
  - zone-a
  - zone-b

labels:
  tier: api
  owner: platform
```

Invoke Ansible:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  --extra-vars @vars/staging.yml
```

The `@` prefix means **read variables from the specified file**. It is not YAML syntax and must not appear inside the file itself. Ansible loads top-level keys of the YAML document as variables for the run.

You can use equivalent JSON, e.g., `vars/production.json`:

```json
{
  "app_name": "orders",
  "deploy_env": "production",
  "release_version": "1.5.0",
  "replicas": 5,
  "feature_enabled": true,
  "zones": ["zone-a", "zone-b"],
  "labels": {
    "tier": "api",
    "owner": "platform"
  }
}
```

Run:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/production.json
```

Benefits of passing variables via files:

- YAML/JSON data types are explicit, avoiding `"false"` string bugs.
- Per-environment configurations can be reviewed alongside code and tested before deployment.
- Eliminates shell escaping errors and keeps commands short and automation-friendly.
- Pairs cleanly with **Ansible Vault** to protect sensitive data.

YAML note: `release_version: "1.4.2"` is quoted to force a string; for values easily misparsed as booleans or numbers like `yes`, `no`, `on`, `off`, or leading-zero numbers, specify types intentionally. The referenced file must contain a **mapping/dictionary** at the top level, not a bare list.

## 6. Combining Multiple Extra Vars Sources in a Single Run

You can combine an environment defaults file with per-run overrides:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  -e 'release_version=1.4.3'
```

`release_version` ends up as `"1.4.3"` because later extra-vars arguments override identically named variables from earlier ones. All other variables from `vars/staging.yml` remain available.

Data-type differences still apply. Compare:

```bash
# replicas becomes a string
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml -e 'replicas=4'

# replicas preserves JSON integer type
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml -e '{"replicas":4}'
```

Both examples pass `assert` because the playbook casts `replicas | int` before comparing, yet their underlying types differ. If a target module or template expects an integer or boolean, supply the proper type from the source.

For nested dictionaries, **do not assume subkeys are always deep-merged** when the same name appears across multiple sources. Merging behavior depends on variable merge rules and settings such as `hash_behaviour`; by default, design assuming a dictionary variable of the same name may be **replaced**. Inspect the effective dictionary value before applying changes.

To avoid unpredictable outcomes, establish a clear convention: one file holds environment defaults, and only specific variables are permitted as per-deployment overrides.

## 7. Extra Vars Have the Highest Precedence

Ansible aggregates variables from many places: role defaults, inventory, `group_vars`, `host_vars`, play vars, task vars, facts, `set_fact`, role vars, and extra vars. In **variable precedence**, extra vars sit at the very top.

Illustration:

```text
                       HIGHER PRECEDENCE
             ┌─────────────────────────────────────┐
             │ --extra-vars / -e                   │
             ├─────────────────────────────────────┤
             │ Playbook-level variable scopes      │
             │ (task/role/include_vars/set_fact...)│
             ├─────────────────────────────────────┤
             │ Inventory host and group variables  │
             ├─────────────────────────────────────┤
             │ Role defaults and lower scopes      │
             └─────────────────────────────────────┘
                       LOWER PRECEDENCE
```

The diagram shows the general hierarchy. Full precedence across intermediate variable types is more detailed; consult official documentation when resolving specific conflicts.

For instance, `inspect-vars.yml` declares:

```yaml
vars:
  deploy_env: dev
  replicas: 1
```

If you run:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"deploy_env":"production","replicas":5}'
```

the observed values are `production` and `5`, because extra vars override same-named play variables.

Even if inventory contains:

```ini
[lab:vars]
deploy_env=dev
```

`deploy_env=production` from `-e` still takes higher precedence than the group variable. Likewise, a task calling `set_fact` with the same name cannot override an extra var during that run.

### Do Not Confuse Variables with Keywords or Hardcoded Module Arguments

Extra vars have the highest precedence **among variable sources**. They do not replace literal constants written directly as module arguments:

```yaml
- name: Fixed parameter example
  ansible.builtin.debug:
    msg: "Fixed string"
```

Even if you pass `-e 'message=New value'`, `"Fixed string"` is still printed because the task does not reference `message`. For runtime input to take effect, the playbook must use an expression:

```yaml
- name: Variable-backed parameter example
  ansible.builtin.debug:
    msg: "{{ message }}"
```

In addition, extra vars with special names like `ansible_user`, `ansible_connection`, or `ansible_become` can alter **connection or privilege escalation parameters** when Ansible resolves connection variables. Therefore, expose only explicitly designed operational parameter names rather than blindly forwarding arbitrary external inputs into `-e`.

Sources: [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html) and [General precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 8. Validating Input Variables Before Modifying Systems

**Extra vars are untrusted input data, not validated data.** A CI/CD pipeline or operator can mistype an environment, version, or instance count.

For example, a deployment playbook can require `release_version` explicitly:

```yaml
---
- name: Validate deployment parameters
  hosts: lab
  gather_facts: false

  tasks:
    - name: Verify required variables are provided
      ansible.builtin.assert:
        that:
          - release_version is defined
          - deploy_env is defined
        fail_msg: "Must provide release_version and deploy_env."

    - name: Confirm values are within allowed bounds
      ansible.builtin.assert:
        that:
          - deploy_env in ['dev', 'staging', 'production']
          - release_version is match('^[0-9]+[.][0-9]+[.][0-9]+$')
        fail_msg: "Invalid release_version or deploy_env value."
```

When a variable is missing:

```bash
ansible-playbook -i inventory.ini validate-input.yml \
  -e 'release_version=1.4.2'
```

The required-variable check fails before any configuration step runs. When all required values are provided:

```bash
ansible-playbook -i inventory.ini validate-input.yml \
  -e '{"release_version":"1.4.2","deploy_env":"staging"}'
```

The playbook passes `assert` (assuming valid values).

**Why split into two tasks?** The first checks `is defined`, preventing expression evaluation errors on an undefined variable. In production playbooks, add validation for integers, URL formats, directory names, and allowed value lists before state-changing tasks.

If you need to distinguish a real boolean from a string, enforce the exact type:

```yaml
- name: Verify feature_enabled is a boolean
  ansible.builtin.assert:
    that:
      - feature_enabled is boolean
    fail_msg: "feature_enabled must be a JSON or YAML true/false."
```

With this check, `-e 'feature_enabled=false'` fails, whereas `-e '{"feature_enabled":false}'` or `-e @vars/staging.yml` passes.

### Validating Parameters Before Use with Shell and Jinja2

Suppose a task intends to pass `app_name` to a system command. Using `shell: "some-tool {{ app_name }}"` without validation allows inputs containing shell metacharacters to cause unintended behavior.

Prefer structured modules or `ansible.builtin.command` with `argv`:

```yaml
- name: Example passing an argument safely to a program
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\n"
      - "{{ app_name }}"
  register: app_name_output
  changed_when: false
```

This illustrates passing an argument as a separate list item without shell parsing. In real automation, still validate application names and use dedicated modules whenever possible. Never allow arbitrary callers to supply module names or entire OS commands via extra vars.

## 9. Using Extra Vars to Choose Environments and Scope Hosts

A design might parameterize the target host group:

```yaml
---
- name: Inspect requested host group
  hosts: "{{ target_group | default('lab') }}"
  gather_facts: false

  tasks:
    - name: Display host and target environment
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}, env={{ deploy_env | default('dev') }}"
```

Saving this as `select-target.yml`, preview the host list:

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --list-hosts
```

With the sample inventory, Ansible selects `lab01` and `lab02`. You can narrow further:

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --limit lab01 \
  --list-hosts
```

Now the effective host set is only `lab01`. **`--limit` restricts selected hosts; it does not change the values of `target_group` or `deploy_env`.**

Good operational practice is **never allowing users unauthorized for production deployment to set `target_group` arbitrarily**. Fix `hosts` per playbook or enforce parameter validation in your access-control/pipeline layer; always inspect `--list-hosts` and use `--limit` before running for real.

Note: `--extra-vars` can also set Ansible connection variables like `ansible_user` or `ansible_become`. Avoid accidentally overriding SSH/sudo policies managed by inventory.

## 10. Secrets: Keep Tokens and Passwords Off the Command Line

Never pass sensitive values directly like this:

```bash
# DO NOT USE: example of an unsafe way that exposes secrets
ansible-playbook site.yml -e 'api_token=SECRET_VALUE'
```

Even when a shell hides some data from the screen, command-line arguments can remain visible in shell history, process listings, CI/CD logs, or job runner logs. Quoting only handles shell syntax; it **does not encrypt** values.

### Using Variable Files Protected by Ansible Vault

Create a Vault-encrypted file using Ansible's supported editor:

```bash
ansible-vault create vars/secrets.yml
```

Inside the protected editor session, enter YAML like this illustrative example:

```yaml
api_token: "replace-with-real-secret-value"
```

Once saved, `vars/secrets.yml` is encrypted and no longer stored as plaintext YAML on disk. Do not reuse the placeholder string above as a real token. Supply the Vault password/key through a protected secret channel.

A playbook can accept both regular and Vault-encrypted variable files:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e @vars/staging.yml \
  -e @vars/secrets.yml \
  --ask-vault-pass
```

`--ask-vault-pass` prompts for the **Vault decryption** password; it differs from `--ask-become-pass` used for sudo elevation. Decrypted Vault secrets are only protected at rest; during execution, keep values out of output, debug messages, diffs, and logs.

When a task handles sensitive variables, mark it appropriately:

```yaml
- name: Use secret parameter in authorized module
  ansible.builtin.debug:
    msg: "Illustrative task - do not print api_token"
  no_log: true
```

`no_log: true` only suppresses output **for that task**; it does not secure other tasks or external tools. The snippet above only shows placement. In real projects, add `no_log` directly on tasks handling `api_token` and avoid printing secrets with `debug`.

Beyond Vault, automated environments can integrate approved secrets managers. Either way, only authorized users and jobs should access secrets, and never store Vault passwords alongside encrypted files in uncontrolled repositories.

## 11. Checking Syntax, Values, and Impact Before Deployment

Because extra vars are supplied only when invoking Ansible, testing should use the **same variable set and inventory** as the real run.

### Checking Playbook Syntax

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  --syntax-check
```

`--syntax-check` catches certain playbook syntax/structural errors, though it **does not run `assert` tasks**, verify host connectivity, or guarantee runtime-resolved expressions are valid.

### Previewing Affected Hosts

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --list-hosts
```

`--list-hosts` evaluates variable-driven host patterns to show target hosts. This step is essential when playbooks pick targets via `target_group` or other variables.

### Running the Input Validation Step

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  --limit lab01
```

This example runs only `assert` and `debug` on `lab01` without performing configuration changes. In real playbooks, place input validation before state-changing tasks.

### Previewing Configuration Changes

```bash
ansible-playbook -i inventory.ini site.yml \
  -e @vars/staging.yml \
  --limit lab01 \
  --check --diff
```

`--check` requests change simulation from modules supporting check mode; `--diff` shows supported diffs, which may contain sensitive content. Some modules skip in check mode or behave differently. **Check mode is no substitute for playbook review, access controls, and testing in a staging environment.**

In particular, if `-e` overrides `ansible_connection`, `ansible_become`, or task conditionals, the same playbook can behave very differently from its defaults. Record non-sensitive parameters for each run and govern secret sources separately.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `'release_version' is undefined` | Missing required variable, typo, or file not loaded | Check `-e`, key names in file, and `is defined` |
| `replicas` has value `"3"` when task expects an integer | Used `key=value` so variable is a string | Pass JSON/YAML or convert types explicitly |
| `when: feature_enabled` runs even with `enabled=false` | String `"false"` is truthy, or wrong variable name | Use real booleans in JSON/YAML and check exact variable name |
| Inline JSON from terminal fails to parse | Shell stripped or altered quotes | Use `-e @file.json` or escape properly for your shell |
| `-e @vars/staging.yml` reports file not found | Wrong path or working directory | Use an absolute path or run from the project root |
| Play `vars` overridden unexpectedly | Extra vars have top precedence | Audit all `-e` flags and variable naming |
| Dictionary variable loses subkeys | Two sources redefined the same dictionary variable | Check merge behavior and assign single ownership |
| No hosts selected | `target_group` or pattern does not match inventory | Run `--list-hosts`; verify group names and `--limit` |
| Syntax check passes yet `assert` fails at runtime | `--syntax-check` does not execute validation tasks | Run validation playbook with the final variable set |
| Token exposed in output or logs | Passed secret directly via `-e` or printed with `debug` | Use Vault/secrets manager, avoid logging secrets, apply `no_log` where needed |
| `-e 'ansible_become=false'` causes permission errors | Overrode connection/privilege escalation variables | Disallow arbitrary inputs from setting `ansible_*` vars; audit privileges |

### Systematic Troubleshooting

When a parameter does not behave as expected, inspect in order:

1. **Variable name:** is it spelled right and actually referenced in the playbook?
2. **Format:** using `key=value`, JSON, or `@file`; what is the actual data type?
3. **Source precedence:** are multiple `-e` flags passed, or conflicting definitions in play/inventory/roles?
4. **Scope:** which tasks, hosts/groups, and Jinja2 expressions use it?
5. **Validation:** do `assert` conditions accurately reflect application requirements?
6. **Actual effect:** did you check `--list-hosts` and test changes on a lab host?

Use `ansible.builtin.debug` and `type_debug` on **non-sensitive** variables when verifying values and types in playbook context. Avoid turning on excessive verbosity or dumping all variables, which can leak secrets.

## 13. Comprehensive Lab Exercise

**Scenario:** The operations team manages the `orders` application on the `lab` group and wants to validate parameter sets before deploying with role-based playbooks. Default is `dev`, while a test run targets `staging` with version `1.4.2` and three replicas.

Using `inventory.ini` and `inspect-vars.yml` from Section 2:

1. Run with defaults and note `app_name`, `deploy_env`, `release_version`, and the type of `replicas`.
2. Run with `-e 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'` and observe the type of `replicas`.
3. Re-run using a JSON object with `"replicas":3` and compare `type_debug` output.
4. Create `vars/staging.yml` as in Section 5, run `-e @vars/staging.yml`, and verify the output.
5. Override `release_version` using `-e 'release_version=1.4.3'` after `-e @vars/staging.yml`; confirm which source wins.
6. Test `-e '{"replicas":0}'` and `-e '{"deploy_env":"unknown"}'` to watch `assert` block invalid inputs.
7. Run `--syntax-check` and `--list-hosts` with the intended parameter set.
8. Explain why passwords/secrets must be supplied via Vault or a secrets manager rather than passed inline in `key=value`.

Expected results summary:

| Passing Method | `deploy_env` | `replicas` | `replicas` Type | Valid for Sample Playbook? |
| --- | --- | --- | --- | --- |
| No `-e` | `dev` | `1` | Integer | Yes |
| `-e '... replicas=3'` | `staging` | `"3"` | String | Yes, thanks to cast check |
| `-e '{"replicas":3,...}'` | `staging` | `3` | Integer | Yes |
| `-e @vars/staging.yml` | `staging` | `3` | Integer | Yes |
| `-e '{"replicas":0}'` | `dev` default | `0` | Integer | No, `replicas >= 1` |
| `-e '{"deploy_env":"unknown"}'` | `unknown` | `1` default | Integer | No, outside allowed environments |

**Completion criterion:** You choose an input format suited to the data types, predict effective values across conflicting sources, validate inputs before modifying machines, and keep sensitive data out of command lines and logs.

## Self-Check Questions

1. How does `--extra-vars` differ from editing variables in `group_vars`?
2. Why are `-e 'replicas=3'` and `-e '{"replicas":3}'` not completely equivalent?
3. What does `@` in `-e @vars/staging.yml` mean?
4. If the same variable is declared in play `vars` and in `-e`, which source wins?
5. Why can `-e 'feature_enabled=false'` cause a boolean condition to evaluate incorrectly?
6. Does a passing `--syntax-check` guarantee input values are valid? Why or why not?
7. What should you verify before allowing a variable from `-e` to select a production host group?
8. Why should tokens never be placed inside `--extra-vars` strings, even when quoted?
9. When combining two `-e` flags with overlapping keys, how do you verify order and data types?
10. Why does passing a variable not automatically cause a playbook to act on it?

## References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Ansible precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Jinja2 filters and data types](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
