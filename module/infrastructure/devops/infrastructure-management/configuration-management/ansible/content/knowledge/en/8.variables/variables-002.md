# Distinguishing Strings, Numbers, Booleans, Null, Lists, and Dictionaries in Ansible

Variables are what make an Ansible playbook reusable across multiple machines and environments. Instead of hardcoding package names, service ports, host lists, or application settings in each task, you place that data into variables and reference them with Jinja2. However, **values that look identical when printed do not necessarily share the same data type**: `8080` is not `"8080"`, `false` is not `"false"`, and `null` is not an undefined variable.

Within the **Variables** chapter of the Ansible module, this lesson focuses on the six common data type groups encountered when declaring inventory, playbooks, group vars, host vars, and passing module parameters: **string, number, boolean, null, list, and dictionary**. Understanding data types is essential for using Jinja2 filters, loops, `when` conditionals, configuration templates, and modules consistently.

## Learning Objectives

After this lesson, you will be able to:

- Identify the six data type groups from YAML syntax and Ansible output.
- Distinguish `8080` from `"8080"`, `false` from `"false"`, and `null` from `""` and undefined variables.
- Declare and access elements in lists and dictionaries, including nested structures.
- Inspect actual runtime types using the `ansible.builtin.type_debug` filter.
- Cast types intentionally when data comes from extra vars, inventory, or APIs.
- Avoid conditional, comparison, and parameter-passing bugs caused by type misunderstandings.

## 1. Overview: YAML Represents Data, Ansible Uses Data

Ansible playbooks and many variable files are written in YAML. YAML has **scalars** (single values such as strings, numbers, booleans, null), **sequences** (lists), and **mappings** (key–value pairs).

```yaml
vars:
  app_name: "payment-api"       # string
  app_port: 8080               # integer
  retry_ratio: 0.75            # float
  enable_tls: true             # boolean
  optional_note: null          # null
  allowed_ports:               # list
    - 8080
    - 8443
  database:                    # dictionary
    host: "db.internal"
    port: 5432
```

| Type | YAML Example | Meaning | Common Usage |
| --- | --- | --- | --- |
| **String** | `"payment-api"`, `'8080'` | Sequence of characters, even when those characters are digits. | Application names, versions, paths, DNS names, templates. |
| **Integer / float** | `8080`, `0.75` | Whole number or floating-point number. | Ports, retry counts, thresholds, timeouts. |
| **Boolean** | `true`, `false` | Logical on/off value. | `when` conditionals, module configuration flags. |
| **Null** | `null`, `~` | Key exists with an empty value in the sense of no data. | Optional fields with no value yet. |
| **List** | `[80, 443]` | Ordered sequence of elements; each element can have a different type. | Lists of packages, users, hosts, ports. |
| **Dictionary** | `{host: db, port: 5432}` | Key–value pairs, supporting nested structures. | App configuration, service parameters, environment mappings. |

Ansible parses YAML into internal data types that generally correspond to Python types, then uses Jinja2 to reference and transform them during task processing. When displayed or rendered through templates, results may be represented as text; therefore, **looking at `debug` output alone is not enough to conclude whether a variable is a string or a number**.

## 2. Strings: Textual Information

Strings represent names, identifiers, labels, addresses, or values whose exact characters must be preserved.

```yaml
vars:
  app_name: "inventory-service"
  version: "2.10"
  region: "ap-southeast-1"
  port_as_text: "8080"
  truth_as_text: "false"
  empty_text: ""
```

In this example, **all of them are strings**, including `"8080"` and `"false"`. String data is not automatically suitable for arithmetic or boolean logic checks.

### 2.1. When Must You Use Quotes?

You can write a simple string without quotes:

```yaml
app_name: inventory-service
```

However, quote values when you need to preserve the exact string type or avoid ambiguous YAML syntax:

```yaml
vars:
  release: "1.0"                  # Prevent YAML from parsing as a float
  zip_code: "00123"               # Preserve leading zeros
  enabled_label: "yes"            # Prevent parsing as a boolean
  disabled_label: "off"
  note: "Error: confirmation needed" # String containing colon and space
  comment_text: "code #42"        # Preserve # inside the value
  folder: "/opt/{{ app_name }}"   # Quote the entire expression containing Jinja2
```

In the YAML parsing behavior used by Ansible, unquoted values such as `yes`, `no`, `on`, and `off` may be interpreted as booleans under YAML 1.1 conventions. To avoid relying on parser quirks, **use `true`/`false` for booleans and use quotes whenever a string is intended**. You should also quote version strings because an unquoted `1.0` can be parsed as a float.

### 2.2. Multiline Strings

YAML supports multiline strings using `|` (preserving newlines) or `>` (folding regular newlines into spaces):

```yaml
vars:
  message_multiline: |
    Line one
    Line two
  message_folded: >
    This message is written
    across two lines in YAML.
```

`message_multiline` contains a newline between the two lines; `message_folded` typically becomes a single string with a space replacing the line break. Trailing newlines are also governed by YAML *chomping* indicators (`|-`, `>-`, etc.), so when byte-exact content matters (templates, certificates, scripts), verify the rendered output.

## 3. Numbers (Integer and Float): Data for Arithmetic

Integers and floating-point numbers have distinct meanings and differ from strings consisting only of digits.

```yaml
vars:
  port: 8080
  retry_count: 3
  warning_ratio: 0.75
  port_string: "8080"
```

| Expression / Data | Expected Type | Explanation |
| --- | --- | --- |
| `port: 8080` | Integer | Used in numeric comparisons or arithmetic. |
| `warning_ratio: 0.75` | Float | Has a fractional part. |
| `port_string: "8080"` | String | Must be converted to a number for arithmetic. |
| `"3" + "2"` | String concatenation | Logical result is `"32"`, not the sum `5`. |
| `3 + 2` | Number | Result is `5`. |

Example using a type-conversion filter when the source data is a string:

```yaml
- name: Print port value plus one
  ansible.builtin.debug:
    msg: "Next port: {{ (port_string | int) + 1 }}"
```

The illustrative result is `Next port: 8081`. The `int` filter converts the data to an integer so addition behaves arithmetically. For decimal data, you can use `float`; always ensure the source value is valid before relying on conversion.

**Note on Unix file permissions:** Many modules have a `mode` parameter where octal semantics matter, so use `mode: "0644"` or an octal syntax supported by the module. Do not casually write `mode: 0644` assuming YAML will interpret it identically to the string `"0644"`; numbers with leading zeros may be parsed differently than expected.

## 4. Booleans: `true` and `false` Differ from `"true"` and `"false"`

Booleans represent logical truth values, commonly used to toggle settings or decide whether a task runs.

```yaml
vars:
  service_enabled: true
  maintenance_mode: false
  maintenance_text: "false"
```

These three variables span two types: `service_enabled` and `maintenance_mode` are booleans; `maintenance_text` is a **string**. They may look similar if merely printed in a message, but conditional evaluation behaves differently.

```yaml
tasks:
  - name: Display only when service is enabled
    ansible.builtin.debug:
      msg: "Service enabled"
    when: service_enabled

  - name: Explicitly evaluate string value
    ansible.builtin.debug:
      msg: "Maintenance mode enabled"
    when: maintenance_text | bool
```

Writing `when: maintenance_text` without checking the type can lead to wrong decisions: **a non-empty string like `"false"` is truthy in many Jinja2 checks**. Ansible's `bool` filter recognizes common representations such as `true`/`false`, `yes`/`no`, `on`/`off`, and `1`/`0`, but you should not rely on silent conversion when the data source is uncontrolled.

A safer, more readable pattern is to declare the variable with the proper boolean type from the start:

```yaml
vars:
  restart_required: false
tasks:
  - name: Restart when needed
    ansible.builtin.debug:
      msg: "Performing restart"
    when: restart_required
```

When reading module documentation, remember that some **module parameters** have boolean type and the module may coerce input values according to its parameter specification. That does **not** mean every string variable automatically becomes a boolean in `when` clauses or Jinja2 expressions.

## 5. Null, Empty String, and Undefined Variables Are Three Different Cases

In YAML, `null` represents a value with *no data*, while the key itself still exists:

```yaml
vars:
  optional_owner: null
  alternative_null: ~
  empty_owner: ""
  literal_null: "null"
```

| Case | Key/Variable Exists? | Value | Meaning |
| --- | --- | --- | --- |
| `optional_owner: null` | Yes | Null (often displayed as `NoneType`) | The field exists, without a concrete value. |
| `empty_owner: ""` | Yes | Empty string | The value exists and is a zero-length string. |
| `literal_null: "null"` | Yes | Four-character string `null` | Ordinary text. |
| `missing_owner` not declared | No, unless defined by another source | Undefined | Direct reference can trigger an undefined variable error. |

Inspect the differences with Jinja2:

```yaml
tasks:
  - name: Check null value
    ansible.builtin.debug:
      msg: "optional_owner is null: {{ optional_owner is none }}"

  - name: Check empty string
    ansible.builtin.debug:
      msg: "empty_owner is empty: {{ empty_owner == '' }}"

  - name: Check undeclared variable
    ansible.builtin.debug:
      msg: "missing_owner is defined: {{ missing_owner is defined }}"
```

`is none` checks for null; `is defined` checks whether a variable is defined. **Null is still a defined variable**, so `optional_owner is defined` evaluates to true in the example.

### 5.1. The `default` Filter and Fallback Values

```yaml
tasks:
  - name: Choose owner when variable is undefined
    ansible.builtin.debug:
      msg: "{{ missing_owner | default('deploy') }}"
```

`default('deploy')` primarily handles **undefined** variables. If a variable is declared as `null`, `false`, `0`, or `""`, do not assume the default filter will replace it. When passing the second argument `default('deploy', true)`, the filter also replaces falsy values, including `false`, `0`, and empty strings—which can unintentionally discard a valid value.

When you need to distinguish null from undefined, write explicit conditions such as `optional_owner is none` or `missing_owner is not defined`. For optional module parameters, Ansible also provides `omit` to **avoid passing** the parameter at all; omitting a parameter differs from sending null, because each module may handle null in its own way.

## 6. Lists: Ordered Collections of Values

A list is an ordered sequence, commonly used for package lists, users, deployment regions, or ports. Block style is easy to read when there are multiple items:

```yaml
vars:
  packages:
    - nginx
    - curl
    - git
  ports: [80, 443]
  empty_list: []
```

`packages` has three string elements; `ports` has two integer elements; `empty_list` is a list with zero elements. YAML also allows lists with mixed-type elements, but you should keep structures consistent when a module expects uniform types.

### 6.1. Accessing by Index

```yaml
tasks:
  - name: Print first package
    ansible.builtin.debug:
      msg: "First package: {{ packages[0] }}"
```

Indices start at `0`: `packages[0]` is `nginx`, `packages[1]` is `curl`, and `packages[2]` is `git`. Accessing an out-of-range index can fail; before indexing, ensure the list is non-empty and the index is valid.

### 6.2. Using Lists with `loop`

```yaml
tasks:
  - name: Display each package to manage
    ansible.builtin.debug:
      msg: "Package: {{ item }}"
    loop: "{{ packages }}"
```

In this example, `loop` takes a **list** and iterates through each item. In real operations, you can pass that list to `name:` on an appropriate package management module after confirming host scope and change permissions.

To check item count, use `packages | length`. To append an item, `packages + ['htop']` produces a new list in an expression; do not confuse list concatenation with string concatenation.

## 7. Dictionaries: Collections of Key–Value Pairs

A dictionary (also called a *mapping* or *dict*) stores data by key name. Each key points to a value, which can be a string, number, boolean, null, list, or another dictionary.

```yaml
vars:
  database:
    host: "db.internal"
    port: 5432
    tls: true
  empty_dict: {}
```

Access data with bracket notation:

```yaml
tasks:
  - name: Print database connection info
    ansible.builtin.debug:
      msg: "Host={{ database['host'] }}, port={{ database['port'] }}"
```

Dot notation such as `database.host` also commonly works for simple keys, but `database['host']` is clearer. For keys matching object method/attribute names (such as `items`, `keys`) or containing hyphens, **use `[...]`** to avoid misinterpretation.

### 7.1. Dictionaries with Nested Lists and Dictionaries

```yaml
vars:
  application:
    name: "orders"
    enabled: true
    endpoints:
      - "/health"
      - "/metrics"
    database:
      host: "db.internal"
      port: 5432
      ssl: false
```

Accessing nested levels:

```yaml
tasks:
  - name: Print selected configuration
    ansible.builtin.debug:
      msg:
        - "App: {{ application['name'] }}"
        - "First endpoint: {{ application['endpoints'][0] }}"
        - "DB port: {{ application['database']['port'] }}"
        - "SSL enabled: {{ application['database']['ssl'] }}"
```

Here, `application` is a dict, `application['endpoints']` is a list, `application['database']` is another dict, and `ssl` is a boolean. This pattern is common in `group_vars`, `host_vars`, or role variables.

### 7.2. Differences Between Lists and Dicts

| Question | List | Dictionary |
| --- | --- | --- |
| How are elements retrieved? | By index: `ports[0]` | By key: `database['host']` |
| Do elements have order? | Yes, order usually matters. | Keys represent attributes; do not rely on order for meaning. |
| How are elements written? | `- 80`, `- 443` | `host: db`, `port: 5432` |
| Typical use case | Items to iterate over or an ordered set of entries. | An entity with multiple named properties. |

A list can contain dicts:

```yaml
vars:
  service_ports:
    - name: http
      port: 80
    - name: https
      port: 443
```

`service_ports[0]['port']` is the number `80`. When looping over `service_ports`, each `item` is a dict, so you can use `item.name` or `item['port']`. If you need to iterate over key–value pairs of a dict, Ansible provides the `dict2items` filter to convert it into a list of records with `key` and `value`.

## 8. Inspecting Runtime Types with `type_debug`

The `ansible.builtin.type_debug` filter lets you view a value's internal data type. You can use the short name `type_debug` in regular playbooks or use the FQCN to make the filter source explicit.

```yaml
---
- name: Inspect variable types on the controller
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    greeting: "hello"
    port_number: 8080
    ratio: 0.75
    service_enabled: true
    optional_label: null
    packages:
      - curl
      - git
    database:
      host: db.internal
      port: 5432
  tasks:
    - name: Print the type of each variable
      ansible.builtin.debug:
        msg:
          - "greeting: {{ greeting | ansible.builtin.type_debug }}"
          - "port_number: {{ port_number | ansible.builtin.type_debug }}"
          - "ratio: {{ ratio | ansible.builtin.type_debug }}"
          - "service_enabled: {{ service_enabled | ansible.builtin.type_debug }}"
          - "optional_label: {{ optional_label | ansible.builtin.type_debug }}"
          - "packages: {{ packages | ansible.builtin.type_debug }}"
          - "database: {{ database | ansible.builtin.type_debug }}"
```

Commonly displayed types include `str` (or an Ansible string wrapper such as `AnsibleUnicode`), `int`, `float`, `bool`, `NoneType`, `list`, and `dict`. Exact names can vary across Ansible versions and wrapper classes, so do not rely on string comparison of type names in business logic when Jinja2 type tests are available.

For example:

```yaml
- name: Validate types before use
  ansible.builtin.assert:
    that:
      - port_number is number
      - service_enabled is boolean
      - database is mapping
    fail_msg: "Variable values do not match expected types"
```

Tests like `is number`, `is boolean`, and `is mapping` are suited for verifying types **in use**; `type_debug` is suited for investigating the root cause of errors. For inputs requiring strict schema compliance, you may also need range checks, field validation, and element-type checks inside lists/dictionaries.

## 9. Data Types Can Change Depending on Where a Variable Is Declared

The same variable name can be declared in multiple places: inventory, `group_vars`/`host_vars`, play `vars`, vars files, role defaults, `set_fact`, task output, or CLI `-e`. In Ansible, **the declaration source and passing mechanism affect the actual type**, in addition to variable precedence.

### 9.1. Two Ways of Passing `--extra-vars`

With `key=value` syntax, values are passed as **strings**:

```bash
ansible-playbook -i 'localhost,' types.yml -e 'retry_count=5'
```

Here, `retry_count` from the CLI is the string `"5"`, even though the playbook originally had `retry_count: 3` as an integer. When you need typed data, use JSON representation:

```bash
ansible-playbook -i 'localhost,' types.yml -e '{"retry_count":5,"service_enabled":false,"ports":[80,443]}'
```

The example above uses quoting suited for Bash/Zsh; PowerShell or Windows CMD has different quoting rules. When configuring multiple variables, store the data in a managed YAML/JSON file and pass `-e @path/to/vars.yml` to avoid shell quoting errors.

**For secret variables:** passwords, tokens, and private keys may still be strings, but they must be protected separately. Never put real secrets into playbooks, inventories, or `-e password=...` examples where they can leak into command history or logs; avoid printing them with `debug`. Use Ansible Vault or an organization-approved secret manager, combined with `no_log: true` on tasks that might expose sensitive values. Encryption mechanisms do not replace access control over the decryption environment.

### 9.2. Module Outputs, APIs, and Templates

In a `register` task, the result is typically a dictionary with keys such as `stdout`, `rc`, and `changed`; each key has its own type:

```yaml
tasks:
  - name: Capture sample version string
    ansible.builtin.command: printf 123
    register: command_result
    changed_when: false

  - name: Check stdout and return code
    ansible.builtin.debug:
      msg:
        - "stdout={{ command_result.stdout }} ({{ command_result.stdout | type_debug }})"
        - "rc={{ command_result.rc }} ({{ command_result.rc | type_debug }})"
```

`stdout` is the **string** `"123"`, while `rc` is a **number** representing the return code. Do not infer types from how data prints. When receiving data from cloud plugins, CMDBs, or API responses, inspect the actual structure before feeding it into `loop`, `when`, or modules.

Values interpolated into text templates may be converted into strings for output. Conversely, a pure Jinja2 expression may retain its native type in certain templating contexts. Therefore, verify the type **at the point of consumption** instead of assuming every `{{ ... }}` always becomes a string.

### 9.3. Dictionary Replacement and Variable Precedence

A dictionary defined for the same variable across multiple sources may be **replaced wholesale** according to variable precedence rules and default settings, rather than merged key-by-key by default.

```yaml
# Source A
service:
  host: app.internal
  port: 8080

# Higher-precedence Source B
service:
  port: 9090
```

Do not assume `service.host` will still exist after Source B overrides `service`. To merge two dictionaries intentionally, see the `combine` filter, and distinguish explicit merging from Ansible's built-in variable replacement. Do not create duplicate keys with the same name inside a single YAML mapping, as this can cause data loss or parser-dependent behavior.

## 10. Common Errors and Resolutions

| Symptom | Cause | How to Check and Fix |
| --- | --- | --- |
| `when` condition triggers even though variable has `"false"` | Variable is a non-empty string instead of a boolean. | Check `type_debug`; declare unquoted `false` or convert intentionally with `\| bool`. |
| `"8080"` fails in arithmetic | Variable is a string. | Use a numeric type from the start or `\| int` after input validation. |
| `yes` or `off` changes type unexpectedly | YAML parses them as booleans under applicable rules. | Quote `"yes"`/`"off"` when literal text is intended. |
| Leading zeros lost on identifiers | Identifier was parsed as a number. | Wrap in quotes, e.g., `"00123"`. |
| Accessing `my_list['name']` fails | A list is being accessed like a dictionary. | Use an index `my_list[0]`, or change the structure to a dict if appropriate. |
| Accessing `my_dict[0]` fails | A dict is being accessed like a list or lacks numeric key `0`. | Use `my_dict['name']` and verify the key exists. |
| Variable is `null` but `default()` does not return fallback | Null is already defined. | Check `is none`; consider `default(value, true)` when falsy values should also be replaced. |
| `undefined variable` error | Variable name is not defined in the current scope. | Check spelling, `vars`/`host_vars` sources, and use `is defined` or `default` appropriately. |
| `-e retry_count=5` changes the type | CLI `key=value` is received as a string. | Pass `-e` as JSON or `-e @vars.yml`; validate types at the task. |
| Looping over a dict does not yield expected structure | `loop` requires a list; a dict holds key–value pairs. | Convert the dict with `dict2items` or iterate over an explicit list. |
| `mode: 0644` produces unexpected permissions | YAML/module numeric and octal conventions differ from intent. | Use `mode: "0644"` per module documentation. |

When troubleshooting data type errors, investigate in order: **declaration source → actual value → actual type via `type_debug` → Jinja2 expression → type required by the module**. This workflow avoids scattering ad-hoc type casts that can mask input bugs.

## 11. Hands-on Lab: Distinguishing Six Types on Localhost

This lab **requires no external target machines**. It uses only `ansible.builtin.debug` and `assert`, making no system changes. Assume Ansible is installed and running in Bash/Zsh on a control node with `ansible-playbook` available.

### Step 1 — Create `types.yml`

```bash
mkdir -p ~/ansible-types-lab
cd ~/ansible-types-lab
cat > types.yml <<'EOF'
---
- name: Distinguish variable data types in Ansible
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_name: "web-api"
    retry_count: 3
    max_ratio: 0.75
    service_enabled: true
    optional_owner: null
    packages:
      - nginx
      - curl
    database:
      host: "db.internal"
      port: 5432
      ssl: false
  tasks:
    - name: Inspect variable types
      ansible.builtin.debug:
        msg:
          - "app_name={{ app_name | type_debug }}"
          - "retry_count={{ retry_count | type_debug }}"
          - "max_ratio={{ max_ratio | type_debug }}"
          - "service_enabled={{ service_enabled | type_debug }}"
          - "optional_owner={{ optional_owner | type_debug }}"
          - "packages={{ packages | type_debug }}"
          - "database={{ database | type_debug }}"

    - name: Access list and dictionary
      ansible.builtin.debug:
        msg: "First package={{ packages[0] }}; DB port={{ database['port'] }}"

    - name: Verify required types
      ansible.builtin.assert:
        that:
          - retry_count is number
          - service_enabled is boolean
          - database is mapping
          - optional_owner is none
EOF
```

This play has `vars` as a dictionary, `packages` as a list, and `database` as a nested dictionary. To run the `debug` and `assert` tasks, Ansible targets `localhost` using a local connection.

### Step 2 — Check Syntax and Run

```bash
ansible-playbook -i 'localhost,' types.yml --syntax-check
ansible-playbook -i 'localhost,' types.yml
```

Expected results correspond to the respective type groups: `str` or `AnsibleUnicode` for `app_name`; `int` for `retry_count`; `float` for `max_ratio`; `bool` for `service_enabled`; `NoneType` for `optional_owner`; `list` for `packages`; `dict` for `database`. The `assert` task is expected to succeed.

### Step 3 — Change a Variable to a String to Observe Failure

In the file, change `retry_count: 3` to `retry_count: "3"` and run again:

```bash
ansible-playbook -i 'localhost,' types.yml
```

The `type_debug` filter will reflect a string type. The `retry_count is number` test is expected to fail even though the string content is still `3`. Restore `retry_count: 3` after observing.

### Step 4 — Observe Variables from the CLI

```bash
# key=value is treated as a string, even though the YAML file declared a number.
ansible-playbook -i 'localhost,' types.yml -e 'retry_count=5'

# JSON preserves the numeric type.
ansible-playbook -i 'localhost,' types.yml -e '{"retry_count":5}'
```

The first command is expected to fail the numeric `assert`; the second is expected to succeed. Together, these two results show that **data types and variable precedence must be evaluated together**.

### Step 5 — Test Boolean and Null

Try changing `service_enabled: true` to `service_enabled: "true"` or `optional_owner: null` to `optional_owner: ""`, then run again. Use `type_debug` and `assert` to observe the differences, then restore the file. There is no need to test against production systems because this lab only runs value-checking tasks in a local environment.

## 12. Self-Check Questions

1. How do `app_port: 8080` and `app_port: "8080"` differ in type?
2. If you want to store the postal code `00123`, why should you declare `"00123"`?
3. Why can `enabled: "false"` cause logic bugs when used directly in `when`?
4. How do `null`, `""`, and undefined differ? Which case does the `default` filter handle by default?
5. How do you access the second element in `packages` and the `port` key in `database`?
6. When should you use `dict2items`?
7. Why might `ansible-playbook -e retry_count=5` not pass an integer?
8. Which tool should you use to inspect a type, and which mechanism should you use to validate a type in playbook logic?

**Hints:** (1) number vs. string; (2) to preserve leading zeros; (3) a non-empty string can be evaluated as truthy; (4) null is a defined value with no data, an empty string has length 0, undefined has no variable, and `default` handles undefined by default; (5) `packages[1]` and `database['port']`; (6) when you need to turn a dict into a list of key–value pairs; (7) `key=value` syntax passes a string; (8) `type_debug` to inspect, and Jinja2 tests such as `is number` or `is mapping` to validate.

## References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — YAML Syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/YAMLSyntax.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Tests](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tests.html)
- [Ansible — ansible.builtin.type_debug filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/type_debug_filter.html)
