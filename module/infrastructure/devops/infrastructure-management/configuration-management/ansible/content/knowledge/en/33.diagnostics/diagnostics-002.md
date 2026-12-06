# Handling YAML, Indentation, Quoting, and Data Type Errors in Ansible

An Ansible playbook can fail as soon as the file is loaded, before SSH ever connects to a target machine. For instance, `mapping values are not allowed in this context` appears because a value contains a colon followed by a space; `did not find expected key` can stem from inconsistent indentation; or the playbook parses successfully, yet a `"false"` variable is a **string** rather than a boolean. These errors look minor, but in infrastructure automation they can cause tasks to evaluate conditions incorrectly, set wrong file permissions, or deploy misconfigurations across many machines.

This lesson belongs to the **Diagnostics** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. We will systematically handle YAML, indentation, quoting, and data type errors across inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-run change verification workflows.

**Principle:** distinguish three error layers: **(1) whether YAML can parse the file; (2) whether Ansible understands the playbook and module structure; (3) whether the interpreted values have the right types and operational meaning**. Fixing only the line the parser points to does not always resolve the root cause.

> Example scope is Ansible on Linux/POSIX, alongside some Windows cases. Erroneous snippets are marked **WRONG — read only**, not playbooks to run. Use lab machines and synthetic data before testing against real infrastructure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read YAML error messages and isolate issues by line, column, mapping, sequence, and scalar.
2. Write correct indentation for `plays`, `tasks`, `module arguments`, `vars`, `loop`, and `when`.
3. Know when to use single quotes, double quotes, or `|`/`>` block scalars.
4. Properly handle strings containing `: `, ` #`, special characters, backslashes, and Jinja2 expressions `{{ ... }}`.
5. Distinguish string, integer, float, boolean, null, list, and dictionary; recognize how YAML loaders interpret scalars in surprising ways.
6. Understand why `mode: "0644"` should be quoted and why `-e key=value` typically produces string values.
7. Distinguish YAML parser errors, Ansible schema errors, template/undefined variable errors, and module runtime errors.
8. Use `ansible-playbook --syntax-check`, `ansible-lint`, `yamllint`, and assertions within each tool's actual capabilities.
9. Fix a playbook with multiple errors safely without running changes against production.
10. Design a checklist before submitting YAML to CI/CD.

## 2. Three Verification Layers: Don't Misread Error Messages

~~~mermaid
flowchart TD
    A["Read .yml/.yaml file"] --> B{"Can YAML parser understand it?"}
    B -- No --> C["Bad indentation / quotes / : / # / YAML structure"]
    B -- Yes --> D{"Does Ansible understand playbook & modules?"}
    D -- No --> E["Wrong key name / wrong argument type / missing collection / Jinja syntax"]
    D -- Yes --> F{"Do data & behavior match expectations?"}
    F -- No --> G["String vs boolean / numbers / lists / mode / undefined vars / environment"]
    F -- Yes --> H["Test check/diff, staging, and postconditions"]
~~~

| Layer | Symptom | Example Causes | Tools That Help Detect |
|---|---|---|---|
| **YAML parser** | `mapping values are not allowed here`, `expected <block end>` | Missing quotes, bad indentation, tabs | `yamllint`, parser, `--syntax-check` |
| **Ansible structure** | `not a valid attribute for a Play`, `conflicting action statements` | Task at wrong level, wrong module name, misplaced arguments | `ansible-playbook --syntax-check`, `ansible-lint` |
| **Variable/template** | `undefined variable`, `unsupported operand type` | Bad Jinja2, wrong var type, inventory override | `assert`, controlled `debug`, staging |
| **Module/runtime** | `Invalid value for ...`, permission denied, command failed | Valid YAML value unsuitable for target environment | Module docs, `--check` if supported, lab |
| **Semantics** | No error reported, yet misconfigured | `"false"` evaluated as truthy string, mode interpreted differently | Type checks, post-checks, review |

For example, `mode: 644` is **valid YAML** but does not express the POSIX permission string people usually intend; the issue may only surface when the module applies it. Likewise, `when: app_enabled` can run unexpectedly if `app_enabled` is a string instead of a boolean.

### When the Parser Points to the Wrong Line

The reported line is usually **where the parser detects a contradiction**, not necessarily where the mistake began. With an unclosed quote, the parser may report an error several lines later. Inspect **5–10 lines above** and the nearest enclosing block; check `-` markers, `:` colons, opening/closing quotes, and indentation levels.

## 3. YAML Fundamentals: Mappings, Sequences, and Scalars

YAML primarily combines three construct types:

| Type | Meaning | Example |
|---|---|---|
| **Mapping** (dictionary) | `key: value` pairs | `name: web01` |
| **Sequence** (list) | List of items starting with `- ` | `- web01` |
| **Scalar** | A single value such as string, number, boolean, null | `"nginx"`, `8080`, `true` |

A typical Ansible playbook is a **sequence of plays**, where each play is a mapping; `tasks` in turn contains a sequence of task mappings.

~~~yaml
---
- name: Deploy simple configuration
  hosts: app_servers
  become: true

  vars:
    app_port: 8080
    app_packages:
      - nginx
      - curl

  tasks:
    - name: Install declared packages
      ansible.builtin.package:
        name: "{{ app_packages }}"
        state: present

    - name: Write port value to example file
      ansible.builtin.copy:
        content: "port={{ app_port }}\n"
        dest: /etc/example-app-port
        owner: root
        group: root
        mode: "0644"
~~~

Pay attention to **indentation levels**:

- `- name: Deploy...` opens a play.
- `hosts`, `become`, `vars`, and `tasks` are keys at the **same level** inside the play.
- `app_port` and `app_packages` sit **inside `vars`**.
- `- name: Install...` opens a task inside the `tasks` sequence.
- `ansible.builtin.package` sits at the same level as the task's `name`.
- `name` and `state` are arguments to the `package` module, so they are indented deeper than the module name.

`---` marks the start of a YAML document; it is good practice for clarity, though not every Ansible file strictly requires it. `...` can mark the end of a document. Do not place `---` between two tasks in the same playbook as a "visual separator": it starts a new document and may break what the loader expects.

## 4. Indentation: Use Spaces, Never TABs

YAML derives **structure from leading spaces**. Tabs must not be used for YAML indentation. A common, consistent convention is **2 spaces per level**.

### Wrong and Right Examples

**WRONG — module placed at the wrong level:**

~~~yaml
---
- hosts: app_servers
  tasks:
  - name: Install Nginx
  ansible.builtin.package:
    name: nginx
    state: present
~~~

Here `ansible.builtin.package` is not inside the task mapping. Depending on the parser and exact indentation, the file may fail to parse or Ansible will report a misplaced action/module.

**RIGHT — clear hierarchy at each level:**

~~~yaml
---
- name: Configure web servers
  hosts: app_servers

  tasks:
    - name: Install Nginx
      ansible.builtin.package:
        name: nginx
        state: present
~~~

### The Hyphen `-` Must Be in the Right Position

**WRONG — list items not aligned:**

~~~yaml
app_packages:
  - nginx
    - curl
~~~

**RIGHT:**

~~~yaml
app_packages:
  - nginx
  - curl
~~~

The `-` opens a list item; if the item is a mapping, additional keys of that mapping must align properly:

~~~yaml
users:
  - name: alice
    uid: 2001
    shell: /bin/bash
  - name: bob
    uid: 2002
    shell: /bin/bash
~~~

### Tips for Checking Indentation During Diffs

- Enable whitespace rendering in your editor to spot tabs and spaces.
- When copying from docs or chat, check whether leading tabs were inserted.
- Do not "fix" indentation by shifting an entire file up or down uniformly; YAML does not have one fixed space count for every construct.
- Check **key hierarchy**: `tasks` must contain a list, while `ansible.builtin.file` must contain an argument mapping.
- Distinguish **leading spaces** (YAML structure) from spaces inside quoted strings or `|` blocks (data).

## 5. Colons and Hashes: Characters with Special Meaning

In **plain scalars** (unquoted strings), certain characters and combinations have special YAML meaning:

- `: ` (a colon followed by a space) typically denotes a mapping boundary.
- ` #` (a space followed by `#`) begins a comment.
- Certain leading characters such as `[`, `{`, `*`, `&`, `!`, `%`, `#`, `@`, or backticks have special or reserved meaning.

### Cases Containing `: `

**WRONG:**

~~~yaml
- name: Log status
  ansible.builtin.debug:
    msg: Result: succeeded
~~~

The parser may interpret `Result: succeeded` as a nested key/value pair instead of plain text.

**RIGHT:**

~~~yaml
- name: Log status
  ansible.builtin.debug:
    msg: "Result: succeeded"
~~~

Colons do not always need quotes: `url: https://example.invalid/api` is usually a valid plain scalar because `:` in `https://` is not followed by a space. Still, for readability and consistency, quote complex values—especially sentences with `: ` or a trailing `:`.

### Cases Containing ` #`

~~~yaml
# SEMANTICALLY WRONG: stores only "Release", the rest is a comment
release_label: Release #12

# RIGHT: preserves both # and the release number
release_label: "Release #12"
~~~

When `#` is inside a quoted string, it does not start a comment. In unquoted strings, `abc#12` might remain text because there is no space before `#`, but do not rely on such fragile formatting.

### Values Starting with Special Characters

~~~yaml
# WRONG: may be treated as a special YAML token
pattern: [A-Z]+

# RIGHT: pattern is a string literal
pattern: '[A-Z]+'
~~~

A value starting with `*` may be parsed as a **YAML alias**; `&` can declare an anchor; `!` is a tag indicator. If a string is intended, quote the entire value.

## 6. Single Quotes, Double Quotes, and Unquoted Strings

| Style | Behavior | When to Use |
|---|---|---|
| `name: nginx` | Plain scalar, subject to type inference | Simple strings with no ambiguous characters |
| `name: 'nginx'` | String, backslashes preserved literally | Windows paths, regex, strings avoiding escapes |
| `name: "nginx"` | String, **interprets YAML escape sequences** like `\n`, `\t` | When newlines/tabs or `"` escapes are needed |
| `name: \|` | Multi-line string preserving newlines | Scripts, messages, file contents |
| `name: >` | Multi-line string folding most newlines into spaces | Long descriptions or breakable expressions |

### Single Quotes: Do Not Use Backslash to Escape a Single Quote

**WRONG:**

~~~yaml
message: 'it's ready'
~~~

**RIGHT:**

~~~yaml
message: 'it''s ready'
~~~

In a YAML single-quoted scalar, two consecutive single quotes `''` represent a literal single quote in the data. Backslashes are treated as ordinary characters.

### Double Quotes: Backslash Is an Escape Character

~~~yaml
# After parsing: contains a newline between hello and world
message: "hello\nworld"

# Preserves literal backslash and n characters
message_literal: "hello\\nworld"
~~~

**WRONG** when trying to escape a single quote out of habit from other languages:

~~~yaml
# YAML does not define \' as a valid escape inside double quotes
message: "it's \' ready"
~~~

Inside double quotes, use `\"` for a literal double quote. For Windows paths in double-quoted strings, backslashes must be escaped if the parser could interpret them as escape sequences.

### Watch Out for Windows Paths

~~~yaml
# RIGHT: single quotes keep \ intact
win_path: 'C:\Temp\new\config.ini'

# RIGHT: escape backslashes if using double quotes
win_path_escaped: "C:\\Temp\\new\\config.ini"

# RISKY: \n inside double quotes can become a newline
win_path_bad: "C:\new\config.ini"
~~~

A Windows path in YAML can **parse without error yet carry a corrupted value** if it forms a valid escape sequence, or fail on an invalid escape. Verify the parsed value, not just syntax validity.

### Quote the Entire Jinja2 Expression When Starting a Value

**WRONG:**

~~~yaml
vars:
  app_dest: {{ install_root }}/app.conf
~~~

YAML sees `{` at the start and may interpret it as flow mapping syntax.

**RIGHT:**

~~~yaml
vars:
  app_dest: "{{ install_root }}/app.conf"
~~~

Do not quote **only part** of the value. The entire scalar must be quoted, e.g., `"{{ install_root }}/app.conf"`.

**Note on data types:** quotes in YAML make the parser treat the raw value as a quoted scalar; afterward, Ansible evaluates Jinja2 and in some contexts preserves or converts the native type of the result. Therefore, do not assume every `"{{ some_var }}"` ends up as a string; when a specific type is required, check the rendered data and module schema.

## 7. YAML Block Scalars: `|`, `>`, and Newlines

Tasks such as `shell` or `copy.content` often contain multi-line text. YAML has two key styles:

- `|` (*literal*): preserves newlines between lines.
- `>` (*folded*): folds most single newlines into spaces (blank lines remain significant).
- `|-` or `>-`: strips the trailing newline at the end of the string.
- `|+` or `>+`: preserves trailing newlines at the end.

### Use `|` for Multi-Command Scripts

~~~yaml
- name: Run multi-line script in lab
  ansible.builtin.shell: |
    set -eu
    echo "First"
    echo "Second"
  changed_when: false
~~~

With `shell: |`, each line keeps its role in the script. However, `shell` carries risk with untrusted input: never concatenate PR inputs or extra-vars into shell scripts carelessly, and prefer dedicated modules or `command.argv` when shell features aren't needed.

### Use `>` When Folding into a Long Single Line

~~~yaml
- name: Log a message
  ansible.builtin.debug:
    msg: >-
      SSH connection is not ready;
      check DNS, firewall, and credentials
      before retrying.
~~~

The resulting value becomes a single-line string with spaces between segments. `>-` omits the trailing newline.

**Do not use `>` where newline boundaries matter**, such as separate shell commands or config formats requiring one directive per line. When using `copy.content` to create files, choosing `|` vs `|-` can change the file checksum solely because of **whether a trailing newline is present**.

### Indentation Inside a Block Scalar Is Part of the Data

~~~yaml
- name: Write demo config file
  ansible.builtin.copy:
    dest: /tmp/example-app.conf
    content: |
      port=8080
      enabled=true
    mode: "0644"
~~~

The `port=...` and `enabled=...` lines must be indented deeper than `content: |`. The shared block indentation is stripped from the data; **extra** leading spaces inside the block are preserved.

## 8. Data Types: String, Integer, Float, Boolean, Null, List, and Mapping

A YAML parser can automatically interpret **unquoted** scalars as non-string types. On top of that, Ansible processes Jinja2 and performs module-specific type conversions. As a result, type errors can occur **even when YAML parses cleanly**.

~~~yaml
---
# String
service_name: nginx
service_name_quoted: "nginx"
version_label: "01.20"

# Integer and float
service_port: 8080
timeout_seconds: 2.5

# Boolean
feature_enabled: true
feature_disabled: false

# Null
optional_override: null

# List
allowed_ports:
  - 80
  - 443

# Mapping
connection:
  host: app01.example.invalid
  port: 22
~~~

| Value | Expected Type | Common Mistake |
|---|---|---|
| `8080` | Integer | Writing `"8080"` and comparing numerically without checking |
| `"8080"` | String | Assuming YAML auto-converts it to an integer |
| `true` | Boolean | Confusing `"true"` with a boolean |
| `false` | Boolean | Using `"false"` in `when` as if it were false |
| `null` or `~` | Null | Treating `is defined` as proof of a usable value |
| `[]` | Empty list | Confusing with string `"[]"` |
| `{}` | Empty mapping | Confusing with string `"{}"` |
| `"01"` | String | Leaving unquoted, causing unexpected numeric value/type |
| `"1.10"` | Version string | Writing `1.10` so it becomes a float, losing version meaning |

### Avoid Ambiguous Booleans in YAML

Ansible uses a YAML/PyYAML-based loader and in many contexts follows **YAML 1.1 compatibility rules**. Words like `yes`, `no`, `on`, `off` can be inferred as booleans when unquoted. YAML 1.2 parsers or other tools may handle them differently.

~~~yaml
# AVOID as unquoted user labels intended as strings
release_state: on
backup_policy: off

# RIGHT for strings / labels
release_state: "on"
backup_policy: "off"

# RIGHT for operational booleans
backup_enabled: false
feature_enabled: true
~~~

For consistency and lint compliance, use lowercase `true` and `false` for booleans; quote `"yes"` or `"on"` if you genuinely want strings.

**Mapping keys can also be type-inferred.** For instance, a mapping key `on:` may be interpreted unexpectedly by a YAML 1.1 loader. Other platforms' workflow files may use different parser rules; do not transfer conclusions about Ansible's YAML loader to every product.

### Distinguishing `undefined` vs `null` Variables

~~~yaml
# Key exists but value is null
api_token: null
~~~

- `api_token is defined`: true, because the variable **is declared**.
- `api_token is none`: true, because the value is null.
- `api_token | length > 0`: may fail on null.

If a secret is required, verify **both that it is defined and has a usable value**, while avoiding printing the secret to logs.

## 9. Octal File Permissions: Always Quote `mode`

An operational bug with security consequences is setting the wrong mode by confusing **decimal integers** with **octal POSIX permissions**.

~~~yaml
# RECOMMENDED: mode as a string representing octal permissions
- name: Set config file permissions
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    owner: root
    group: root
    mode: "0644"

- name: Set directory permissions
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

**Why not `mode: 644`?** An unquoted `644` is parsed as an integer; the module may interpret that integer differently from octal intent. `mode: 0644` also depends on loader octal rules and data types and is error-prone, especially when converting YAML to JSON or passing values through variables.

Both Ansible and ansible-lint recommend quoting octal values so they remain unambiguous. For secrets, `"0600"` is common; for owner-only directories, `"0700"`. **Never choose overly broad permissions just to make a task succeed.**

### File Permissions Are Not Just Syntax

If a file holds a private key or token, `"0644"` may still be **too permissive** even when the parser and module succeed completely. Evaluate owner/group/mode based on purpose, not just YAML validity.

## 10. `-e key=value` and Extra-Vars Types

This is a subtle source of errors when running playbooks from a terminal or CI:

~~~bash
# key=value extra-vars are typically parsed as strings
ansible-playbook -i inventory.ini playbooks/site.yml \
  -e 'app_port=8080 feature_enabled=false'
~~~

Here, `app_port` and `feature_enabled` may be **strings**, not necessarily integer/boolean as they would be in YAML.

Ways to pass typed extra-vars explicitly:

~~~bash
# JSON object preserves numeric and boolean types
ansible-playbook -i inventory.ini playbooks/site.yml \
  -e '{"app_port":8080,"feature_enabled":false}'
~~~

Or a `site-vars.yml` file:

~~~yaml
---
app_port: 8080
feature_enabled: false
allowed_hosts:
  - app01
  - app02
~~~

Run:

~~~bash
ansible-playbook -i inventory.ini playbooks/site.yml -e @site-vars.yml
~~~

**Do not pass literal credentials in `-e` on the command line.** Passwords can leak via shell history, process listings, or pipeline logs. Use Vault/a secret manager with appropriate permissions, and never print decrypted data.

### Why Avoid Blind Type Casting?

~~~yaml
# Can hide bad input if default conversion masks invalid strings
port: "{{ input_port | int }}"
~~~

If `input_port` is invalid text, the conversion filter can yield an unintended default rather than failing clearly. When accepting numeric strings, validate with regex/policy **before casting** and use `assert` afterward. If the schema requires an integer, prefer requiring an integer at the source.

## 11. Jinja2: Valid YAML Does Not Mean Valid Expressions

YAML defines structure first; Ansible/Jinja2 evaluates templates in runtime context. The two layers can report very different errors.

### Example 1 — Variable Starting a Scalar

~~~yaml
# INVALID YAML
dest: {{ config_root }}/app.ini

# VALID YAML
dest: "{{ config_root }}/app.ini"
~~~

### Example 2 — `when` Conditions Do Not Need `{{ ... }}`

~~~yaml
# AVOID: triggers conditional warning
when: "{{ feature_enabled }}"

# RIGHT if feature_enabled is truly a boolean
when: feature_enabled

# When input arrives as a string and conversion is explicitly intended
when: feature_enabled | bool
~~~

For `when`, `failed_when`, `changed_when`, `until`, and `assert.that`, Ansible already evaluates them as conditional expressions; do not wrap them in `{{ ... }}` as when templating file contents.

**Do not use `| bool` as a substitute for a strict API schema.** If callers must pass a real boolean, assert `is boolean` to catch bad input types instead of silently accepting strings.

### Example 3 — Undefined Variables

~~~yaml
- name: Verify required variable before use
  ansible.builtin.assert:
    that:
      - config_root is defined
    fail_msg: "Missing config_root; check inventory and vars_files."

- name: Create config directory
  ansible.builtin.file:
    path: "{{ config_root }}"
    state: directory
    mode: "0755"
~~~

`default()` fits **optional values** with an approved fallback. Do not use `default('/etc/production')` to mask a missing critical environment variable and accidentally write to a production path.

### Example 4 — Strings Containing Literal `{{ ... }}` as Data

If a secret or literal config contains `{{ ... }}`, Ansible may try to evaluate it in some contexts. For data that must stay literal, you can use the YAML tag `!unsafe`:

~~~yaml
literal_template_text: !unsafe '{{ should_remain_literal }}'
~~~

`!unsafe` prevents re-templating that string; it **does not** protect if the string is later passed into a shell or another syntax. Do not use `!unsafe` as a substitute for secret, variable, and execution controls.

## 12. Collection, Role, and Inventory Files Have Distinct Schemas

**Not every YAML file in an Ansible project shares the playbook schema.**

| File | Typical Root Structure | Common Mistakes |
|---|---|---|
| `playbooks/site.yml` | Sequence of plays | Omitting `-` before play, writing `tasks` as a mapping |
| `roles/myrole/tasks/main.yml` | Sequence of tasks | Adding `hosts`/`tasks` into a role task file |
| `roles/myrole/defaults/main.yml` | Variable mapping | Writing as a task list |
| `group_vars/all.yml` | Variable mapping | Wrapping inside an unintended `vars:` key |
| Galaxy `requirements.yml` | Mapping with `collections`/`roles` lists | Misspelling keys or invalid version specs |
| YAML inventory | `all/children/hosts/vars` mapping | Placing hosts at wrong level or omitting mappings |
| `meta/argument_specs.yml` | Mapping following argument specs schema | Wrong field types or task-like structure |

### Example of Mis-Wrapped Role Tasks

**WRONG** in `roles/nginx/tasks/main.yml`:

~~~yaml
---
- hosts: app_servers
  tasks:
    - name: Install Nginx
      ansible.builtin.package:
        name: nginx
        state: present
~~~

A role task file must contain a **sequence of tasks**, not a play sequence with `hosts`.

**RIGHT** in a role:

~~~yaml
---
- name: Install Nginx
  ansible.builtin.package:
    name: nginx
    state: present
~~~

Playbook calling the role:

~~~yaml
---
- name: Configure app servers
  hosts: app_servers
  become: true
  roles:
    - nginx
~~~

This is an **Ansible schema** error, not strictly a YAML syntax error. The parser may accept both examples, yet only one structure matches the file type Ansible is loading.

### YAML Inventory Must Follow Proper Structure

~~~yaml
---
all:
  children:
    app_servers:
      hosts:
        app01:
          ansible_host: 192.0.2.21
        app02:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: deploy
~~~

Addresses in `192.0.2.0/24` are documentation addresses, not real machines. In practice, protect inventory files and avoid printing `ansible_password` in CI logs. With dynamic inventory, YAML errors may only be part of the picture; plugins or external data sources can also fail.

## 13. Reading Real Errors: Step-by-Step Workflow

Do not randomly edit lines until `--syntax-check` stops complaining. Follow this sequence:

1. **Back up or track edits in Git.** Know which change introduced the error.
2. **Read both the start and end of the error message**, noting file, line/column, and message text. Do not copy only the last line.
3. **Identify the error layer:** YAML parse, Ansible schema, Jinja/undefined, or module/runtime.
4. **Inspect the block around the reported location:** indentation, dashes, quotes, `: `, ` #`, multi-line scalars.
5. **Make the minimal fix** without altering unrelated configuration blocks.
6. **Re-run static checks** against the exact playbook/inventory/collections.
7. **Check variable types and context:** sources of extra-vars, `group_vars`, `host_vars`, Vault, Jinja.
8. **Test in lab/staging**, then `--check --diff` within supported module capabilities.
9. **Verify postconditions** after a real run before rolling out to many machines.

### Typical Error Messages and Diagnostic Questions

| Message / Symptom | Initial Diagnosis | Follow-Up Question |
|---|---|---|
| `mapping values are not allowed in this context` | Plain scalar with `: ` or misplaced mapping | Did you forget to quote `msg`, `name`, URL/text? |
| `could not find expected ':'` | Incomplete mapping key/value | Missing colon on prior line, unclosed quote? |
| `did not find expected key` | Indentation, quotes, or block scope | Is the error line directly under `tasks`/module? |
| `found character '\\t' that cannot start any token` | Tab indentation | Does the editor have leading tabs? |
| `expected <block end>, but found '-'` | List marker at invalid level | Which list does `- name` belong to? |
| `conflicting action statements` | Task has multiple action keys at wrong level | Is a module at the same level as another module? |
| `not a valid attribute for a Play` | Task key placed at play level | Missing `tasks:` or wrong indentation? |
| `couldn't resolve module/action` | Wrong module FQCN, missing collection, import | Is the compatible collection installed? |
| `'foo' is undefined` | Variable unavailable at evaluation time | Correct inventory/vars precedence? |
| `unsupported operand type(s)` | Wrong variable type or invalid operator | Did a string come from `-e` instead of an integer? |
| File permissions differ from expected | Ambiguous octal mode parsing | Is `mode` quoted like `"0644"`? |
| Task runs even when var is `"false"` | String vs boolean, conditional coercion | What are the variable source and actual schema? |

Exact messages vary across `ansible-core`, parsers, plugins, and Python versions; this table is a diagnostic guide, not a one-to-one mapping.

## 14. Verification Tools: Run in Increasing Order of Risk

### 14.1. `yamllint`: YAML Structure and Style

~~~bash
# Run in a project directory where yamllint is installed
yamllint playbooks/site.yml
yamllint group_vars/all.yml
~~~

`yamllint` catches indentation errors, trailing spaces, duplicate keys, YAML syntax, and style issues. However, **valid YAML does not guarantee a valid Ansible playbook**. Some YAML syntax/types accepted by Ansible trigger lint warnings; understand each warning and update policies deliberately.

### 14.2. `ansible-playbook --syntax-check`

~~~bash
ansible-playbook \
  -i inventories/lab/hosts.yml \
  playbooks/site.yml \
  --syntax-check
~~~

Checks playbook structure, module/action resolution as far as Ansible can verify statically, and loading of certain dependencies. It **does not apply target state**, does not guarantee SSH will succeed, and does not prove all runtime templates render cleanly.

### 14.3. `ansible-lint`

~~~bash
ansible-lint playbooks/site.yml
~~~

`ansible-lint` combines syntax checking with Ansible/YAML rules such as FQCN usage, risky file permissions, common type errors, and role structure. It may require collections, inventory, and dependencies to be installed to load the playbook. `syntax-check` failures typically block further rules; **fix parsing/loading first before addressing style**.

### 14.4. Controlled Inventory Inspection

~~~bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --list-tasks
~~~

These commands are useful for inspecting execution scope. **Avoid printing unrestricted `ansible-inventory --list` to public logs**, because inventory variables can hold credentials or sensitive infrastructure data. Dynamic inventory or plugins may still execute logic on the control node when reading inventory; PR jobs must run in isolated runners.

### 14.5. `--check --diff` and Staging

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --check --diff --limit app01
~~~

`--check` only simulates modules that support it; `--diff` can expose sensitive data if tasks render secret files. Even after passing, you must **run for real in lab/staging** to verify mode, checksum, services, and behavior.

### Logical Order

~~~mermaid
flowchart LR
    A["Review whitespace + quotes"] --> B["yamllint"]
    B --> C["syntax-check"]
    C --> D["ansible-lint"]
    D --> E["Check inventory, vars, module docs"]
    E --> F["check/diff in lab"]
    F --> G["Apply staging + postconditions"]
~~~

Never trigger production deployments solely because `syntax-check` passed. Enforce appropriate permissions, inventory, secrets, network, and approval controls.

## 15. Type Assertions Before Configuration

To turn vague downstream task failures into clear messages, use `ansible.builtin.assert` right before making changes:

~~~yaml
---
- name: Validate input data for sample application
  hosts: app_servers
  gather_facts: false

  vars:
    app_port: 8080
    app_enabled: true
    app_allowed_hosts:
      - app01
      - app02
    app_config:
      log_level: info

  tasks:
    - name: Verify variable types and ranges
      ansible.builtin.assert:
        that:
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
          - app_allowed_hosts is sequence
          - app_allowed_hosts is not string
          - app_allowed_hosts is not mapping
          - app_config is mapping
          - app_config.log_level in ['debug', 'info', 'warn', 'error']
        fail_msg: "Input variable has invalid type or is out of range."
        quiet: true
~~~

**Key points:**

- `app_port is integer` distinguishes integer `8080` from string `"8080"`.
- `app_enabled is boolean` distinguishes `true` from `"true"`.
- `sequence` can match strings in some Jinja tests, so add `is not string` and `is not mapping` when requiring an actual list.
- `app_config is mapping` checks dictionary structure before accessing its keys.

For variables that might be undeclared, add a separate `is defined` assertion before using their values, for example:

~~~yaml
- name: Require env_name variable to exist
  ansible.builtin.assert:
    that:
      - env_name is defined
    fail_msg: "Missing env_name."

- name: Allow only approved environments
  ansible.builtin.assert:
    that:
      - env_name in ['lab', 'staging', 'production']
~~~

Do not print token/password values in `fail_msg`, `debug`, or `register`. For secrets, consider `no_log: true`; it suppresses normal Ansible output, though it does not mean plaintext never existed in memory.

## 16. Case Study: Fixing a Multi-Layer Broken Playbook

Consider a playbook deploying a sample application config file. **Do not run the broken version**.

### 16.1. Broken Version — Three Layers Mixed Together

~~~yaml
# WRONG: read only for diagnostics
- name: Deploy demo
  hosts: app_servers
  vars:
    app_port: "8080"
    app_enabled: "false"
    dest_root: {{ config_root }}
  tasks:
    - name: Write config: service
      ansible.builtin.copy:
      content: "port={{ app_port }}\n"
        dest: "{{ dest_root }}/app.conf"
        mode: 644
    - name: Restart service
      ansible.builtin.service:
        name: demo-app
        state: restarted
      when: app_enabled
~~~

The issues:

1. `dest_root: {{ config_root }}` starts a scalar with `{` without quotes → **YAML parse error**.
2. `- name: Write config: service` contains `: ` without quoting the value → potential **YAML parse error**.
3. `content` is under-indented relative to `ansible.builtin.copy` → **invalid mapping/module arguments structure**.
4. `app_port: "8080"` is a YAML string, not an integer.
5. `app_enabled: "false"` is a string; using it directly in `when` is a **type/semantic error** compared to the intended boolean.
6. `mode: 644` does not unambiguously specify octal permission `0644`.
7. `config_root` may be undefined.
8. No file/permission check after copying, and no verification that `demo-app` actually exists.
9. The service restart task may be inappropriate for a lab; do not restart an uninstalled service.

### 16.2. Fixed Version — Parse, Schema, Behavior

Assumes Debian-family Linux lab hosts with Python and working `become`. The example intentionally **omits restarting a real service** to avoid uncreated dependencies.

~~~yaml
---
- name: Configure sample file after input validation
  hosts: app_servers
  gather_facts: false
  become: true
  serial: 1

  vars:
    config_root: /etc/example-diagnostics
    app_port: 8080
    app_enabled: false
    expected_content: "port={{ app_port }}\nenabled={{ app_enabled | lower }}\n"

  pre_tasks:
    - name: Validate variable schema before writing file
      ansible.builtin.assert:
        that:
          - config_root is string
          - config_root == '/etc/example-diagnostics'
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_enabled is boolean
        fail_msg: "Input variables have invalid type or range."
        quiet: true

    - name: Check object type of target directory
      ansible.builtin.stat:
        path: "{{ config_root }}"
        follow: false
      register: config_root_before

    - name: Do not replace a symlink or regular file with a directory
      ansible.builtin.assert:
        that:
          - >
            not config_root_before.stat.exists or
            (config_root_before.stat.isdir | default(false))
        fail_msg: "Target /etc/example-diagnostics is occupied by another object type."

  tasks:
    - name: Create config directory
      ansible.builtin.file:
        path: "{{ config_root }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Write sample config file
      ansible.builtin.copy:
        content: "{{ expected_content }}"
        dest: "{{ config_root }}/app.conf"
        owner: root
        group: root
        mode: "0644"

    - name: Read file after real apply
      ansible.builtin.stat:
        path: "{{ config_root }}/app.conf"
        checksum_algorithm: sha256
        follow: false
      register: config_after
      when: not ansible_check_mode

    - name: Verify file type, permissions, and checksum
      ansible.builtin.assert:
        that:
          - config_after.stat.isreg | default(false)
          - config_after.stat.mode | default('') == '0644'
          - config_after.stat.pw_name | default('') == 'root'
          - config_after.stat.checksum | default('') == (expected_content | hash('sha256'))
        fail_msg: "File was written but failed postconditions."
      when: not ansible_check_mode
~~~

**Why is the fixed version safer?**

- `app_port` is a real integer and `app_enabled` is a real boolean; assertions enforce types before file creation.
- `config_root` is fixed under `/etc`, not accepting arbitrary user paths.
- `copy.content` is built from validated data; Jinja2 renders port and boolean in the expected format.
- `mode` is quoted using octal notation.
- `stat follow: false` verifies the target directory is not a symlink before writing.
- Postconditions verify SHA-256 checksum, file type, mode, and owner rather than relying solely on `changed`.
- `when: not ansible_check_mode` avoids false conclusions when `--check` has not actually created the file.
- `serial: 1` applies one host at a time. This reduces blast radius, though it does not replace service testing or rollback.

**Example limitations:** If `config_root` can be modified by another process between `stat` and `file/copy`, a race still exists; control parent directory ownership/permissions and do not run under trees writable by untrusted users. This file contains **no secrets**; tokens/passwords require narrower modes and appropriate `no_log`/`diff: false`.

### 16.3. Checks Before Applying

Assume the file is saved as `playbooks/diagnostics-demo.yml` and the lab inventory is `inventory.ini`:

~~~bash
# Check YAML and style policy
yamllint playbooks/diagnostics-demo.yml

# Check playbook/module loading
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --syntax-check

# Run Ansible linter
ansible-lint playbooks/diagnostics-demo.yml

# Simulate changes on one lab host
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --check --diff --limit app01

# Only apply for real after validating the lab environment
ansible-playbook -i inventory.ini \
  playbooks/diagnostics-demo.yml --limit app01
~~~

Note that running `--check` does not prove the final file exists; run postconditions after the real apply. `--diff` can display file contents, so do not use it carelessly with secrets.

## 17. Other Subtle Errors: Duplicate Keys, Anchors, and Merges

### Duplicate Mapping Keys

~~~yaml
# WRONG: same key appears twice
vars:
  app_port: 8080
  app_port: 9090
~~~

Some parsers accept this and use the last value, or warn/fail depending on configuration. Never rely on that behavior; **each mapping key should appear only once**. `ansible-lint`/`yamllint` help detect duplicate keys, reducing the risk of silent variable overrides.

### YAML Anchors and Aliases

~~~yaml
---
common_options: &common_options
  owner: root
  group: root
  mode: "0644"

example_file:
  <<: *common_options
  path: /etc/example-app/app.conf
~~~

This demonstrates a YAML mapping using anchor `&common_options`, alias `*common_options`, and merge key `<<`. When supported by the loader, they can reduce data duplication. However:

- Anchors/aliases are scoped to a single YAML document; do not use them to reference Ansible variables across separate files.
- Different YAML tools/files may apply different loader rules.
- When debugging, inspect the **post-merge** value, not only the base block.
- For complex Ansible models, clear Jinja2 vars/defaults or role structures are usually easier to maintain than overusing aliases.

### Lists vs Dictionaries Where a List Is Required

~~~yaml
# INVALID Ansible structure: tasks is not a list
tasks:
  name: Ping
  ansible.builtin.ping:

# VALID
tasks:
  - name: Ping
    ansible.builtin.ping:
~~~

YAML can parse both, but Ansible requires `tasks` to be a sequence. This is a classic example of why you should **not stop at yamllint**.

## 18. Notable Real-World Scenarios

### Scenario A — YAML String Variable and "Inverted" Condition

~~~yaml
vars:
  should_restart: "false"

tasks:
  - name: Restart service if allowed
    ansible.builtin.service:
      name: nginx
      state: restarted
    when: should_restart
~~~

`"false"` is a string, not a boolean. Different Ansible versions may warn or evaluate non-boolean conditions differently; **do not rely on implicit coercion**. Fix the source:

~~~yaml
vars:
  should_restart: false
~~~

And if CI supplies the variable, validate `is boolean` or apply explicit conversion conventions.

### Scenario B — Trailing Whitespace Passes Syntax Check but Fails Lint

~~~yaml
# A file with trailing spaces at end of lines can still parse.
# Editors can display trailing spaces when "render whitespace" is enabled.
~~~

This is a style issue to clean up for consistency, not evidence of a broken task. `yamllint` and `ansible-lint` YAML rules catch this in CI.

### Scenario C — YAML Parser Succeeds, Yet Module Expects String/List

~~~yaml
- name: Example expecting a package list
  ansible.builtin.package:
    name:
      - nginx
      - curl
    state: present
~~~

Most modules accept multiple input forms, but each argument has **its own module schema**. Consult `ansible-doc -t module ansible.builtin.package` or your collection's documentation. Do not assume a module accepts any type simply because the YAML is valid.

### Scenario D — Special Characters in SSH Keys or Vault Passwords

Do not paste secrets into plaintext YAML just to work around quoting issues. Use Vault:

~~~bash
# Supply Vault password via prompt to avoid putting plaintext secrets in shell history
ansible-vault create --vault-id prod@prompt group_vars/production/vault.yml
~~~

Before storing secret data in vars, ensure the value has the right format and type; secrets containing `#`, `:`, quotes, or `{{ ... }}` must be handled properly as string literals. Never use `debug: var=ansible_password` or send decrypted Vault contents to CI logs.

### Scenario E — Error Comes from Collection/Plugin Rather Than YAML

`couldn't resolve module/action 'vendor.collection.module'` is not necessarily a quoting issue. The collection might not be installed, the FQCN may be wrong, a newer version may be required, or dependencies/execution environments may differ. Check:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.copy
~~~

Do not install collections ad hoc onto a production Controller to fix an error. Update `requirements.yml` and the EE image in a controlled manner and test before releasing.

### Scenario F — Playbook Works on Laptop but Fails in CI

Common differences include:

- Versions of `ansible-core`, Jinja2, PyYAML, or collections.
- Relative file paths, working directory, and different `ansible.cfg`.
- CI passing extra-vars via `key=value` instead of JSON/YAML, causing wrong types.
- Different inventory/`host_vars` loading or higher-precedence variables.
- Certificates/SSH keys/WinRM credentials or isolated networks.
- Runner enforcing stricter lint policies than the laptop setup.

To minimize drift, use a **fixed Execution Environment pinned by image digest** across laptops, CI, and Controller, alongside approved Git commits and dependency manifests. Even with the same EE, inventory, secrets, network, and target state must still be verified.

## 19. YAML Pre-Pull-Request Checklist

| Check Question | Required Action |
|---|---|
| Does indentation use spaces only with one convention? | Enable whitespace display, run yamllint |
| Does every sequence have `-` at the right level? | Check plays, tasks, loops, and values |
| Does any text contain `: ` or ` #`? | Quote the entire scalar |
| Are values starting with `{{ ... }}` quoted? | Use valid `"{{ var }}"` or `'{{ var }}'` |
| Are there Windows paths with backslashes? | Use single quotes or escape double quotes |
| Do `|`/`>` blocks match newline requirements? | Compare rendered content and checksums |
| Are booleans written `true`/`false`, not `"false"`? | Validate schema types |
| Are version numbers or leading-zero codes quoted? | Avoid unwanted coercion |
| Are POSIX modes formatted as `"0644"`/`"0755"`? | Also review actual permissions needed |
| Are all `tasks` lists and all `vars` mappings? | Distinguish schemas per file type |
| Do CI extra-vars preserve types? | Use JSON or `-e @vars.yml` |
| Are there duplicate keys or confusing aliases? | Enable lint rules and review |
| Are `when`, `failed_when`, `assert.that` free of `{{ }}`? | Write Jinja expressions directly |
| Could required variables be undefined/null? | Preflight assertions, intentional fallbacks |
| Do `yamllint`, `--syntax-check`, `ansible-lint` pass? | Block merge on failure |
| Tested in lab with postconditions checked? | Do not stop at syntax checking |
| Could output/diff/logs contain secrets? | Set `no_log`/`diff: false` appropriately, protect CI |

## 20. Practice Exercises

### Exercise 1 — Find the Indentation Error

Given the snippet:

~~~yaml
- name: Lab
  hosts: app_servers
  tasks:
    - name: Create directory
    ansible.builtin.file:
      path: /tmp/demo
      state: directory
~~~

Fix it so `ansible.builtin.file` is the task action and its arguments sit under the module. Explain the relationship between `tasks`, `- name`, and `path`.

### Exercise 2 — Find the Quoting and `: ` Error

~~~yaml
- name: Report status
  ansible.builtin.debug:
    msg: Result: config updated # ok
~~~

Rewrite it so the output contains the exact text `Result: config updated # ok` without YAML interpreting it as a mapping or comment.

### Exercise 3 — Predict Types of YAML Values

Classify the following values as string, integer, boolean, float, or null as expected by Ansible's loader, and indicate which values require quotes to stay text:

~~~yaml
port: 8080
port_string: "8080"
enabled: false
enabled_string: "false"
release: "01.20"
optional: null
label: "on"
~~~

### Exercise 4 — Distinguish Parse Errors from Schema Errors

~~~yaml
---
- name: Example
  hosts: localhost
  tasks:
    name: Ping
    ansible.builtin.ping:
~~~

Can YAML parse this? Does Ansible accept `tasks` as a mapping? Fix it and verify with `--syntax-check`.

### Exercise 5 — Verify Extra-Vars Types

Write a playbook using `assert` requiring `app_port is integer` and `app_enabled is boolean`. Compare running with `-e 'app_port=8080 app_enabled=false'` versus `-e '{"app_port":8080,"app_enabled":false}'`. Explain why the results differ.

### Exercise 6 — Diagnose File Mode

A task uses `mode: 644` for a file containing a token. State two separate issues: **type and base** of the YAML value, and **why 0644 permissions are inappropriate for a secret**. Rewrite it with the proper mode, owner/group, Vault, and non-leaking output.

### Exercise 7 — Distinguish `|` and `>`

Create two `copy.content` tasks, one using `|` and one using `>-`, with two lines of text. Compare the newline counts in the resulting files and their checksums. Explain why this matters for configuration files.

### Exercise 8 — Diagnose a Multi-Error Playbook

Using the broken version from Section 16, fix sequentially: YAML parse → indentation → variable types → mode → preflight → postconditions. Note which **layer** each fix resolves.

### Review Questions

1. Does a YAML parser reporting an error on line N prove line N is always the root cause?
2. Why cannot Tab characters be used for YAML indentation?
3. When should a plain scalar containing a colon be quoted?
4. Is `"false"` a boolean?
5. Why is `mode: "0644"` safer than `mode: 644`?
6. Does `-e key=value` preserve boolean types the same way a YAML file does?
7. What must be done when a value begins with `{{ some_var }}`?
8. Why does `when` not need `{{ }}`?
9. What is the difference between `shell: |` and `shell: >`?
10. Does passing `yamllint` guarantee Ansible modules will run properly?
11. Does `--syntax-check` check whether a service is running on a host?
12. Why check postconditions even when a playbook reports `changed: true`?

**Answer Key:** (1) No; (2) YAML uses spaces for indentation; (3) when `: ` is present or ambiguous; (4) no, it is a string; (5) avoids integer/octal confusion and keeps syntax explicit; (6) usually no, values become strings; (7) quote the entire scalar; (8) conditionals are already Jinja expressions; (9) literal preserves lines, folded collapses most newlines; (10) no; (11) no; (12) a module's reported status does not prove actual operational state.

## 21. Conclusion

YAML errors in Ansible are not merely about spaces or quotes. Valid YAML can **parse cleanly yet have an invalid playbook schema**, and a playbook can **pass syntax-check yet carry wrong data types at runtime**. Mistakes such as booleans becoming strings, unquoted file modes, variables overridden by extra-vars, or misrendered Jinja2 can cause serious infrastructure consequences.

Handle them sequentially: **identify error layer → inspect surrounding block → minimal fix → lint → syntax-check → verify variable types → controlled check/diff → test in lab/staging → postconditions**. Combine consistent indentation, quoting, assertions, Vault, and a pinned Execution Environment so Ansible projects remain readable, testable, and reliable across many hosts.

## Official Documentation for Further Reading

- [Ansible — YAML Syntax](https://docs.ansible.com/projects/ansible/latest/reference_appendices/YAMLSyntax.html): mappings, sequences, quotes, `: `, ` #`, block scalars, and gotchas.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): quoting Jinja2 variables, data types, variable locations, and precedence.
- [Ansible — Advanced playbook syntax](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_advanced_syntax.html): `!unsafe` and advanced YAML syntax.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, expressions, and error messages.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): schema and precondition checks.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): verifying files, modes, owners, and checksums.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of pre-execution simulation.
- [Ansible Lint — YAML rule](https://docs.ansible.com/projects/lint/rules/yaml/): indentation, duplicate keys, octal values, and truthy values rules.
- [Ansible Lint — Syntax-check rule](https://docs.ansible.com/projects/lint/rules/syntax-check/): valid playbook loading prerequisites for further lint rules.
- [Ansible — Windows path formatting](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_usage.html): handling backslashes and quotes in Windows YAML.
