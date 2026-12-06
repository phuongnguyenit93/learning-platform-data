# Using Tests to Check Types, States, and Values

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **Jinja2 test** is, how to write `is` / `is not`, and how it differs from the `|` filter in Ansible.
- Check whether a variable is defined, whether it is `null`, and which data type it belongs to (string, integer, Boolean, mapping, sequence).
- Write conditions checking values: matching string patterns, membership in allowed sets, minimum version requirements, and subsets/supersets.
- Use state tests `succeeded`, `failed`, `changed`, `skipped`, and `unreachable` on **registered task results**.
- Apply tests in `when`, `ansible.builtin.assert`, and Jinja2 templates to prevent misconfigurations across multiple hosts.
- Recognize common pitfalls around the string `"false"`, the `sequence` type, undefined variables, version comparisons, and misinterpreting task results.

## 1. What Problem Do Jinja2 Tests Solve?

Ansible uses Jinja2 to express logic over variables sourced from inventory, `group_vars`, `host_vars`, facts, roles, playbooks, and task execution results. During configuration automation, those variables can vary by environment or host.

Suppose you deploy the same playbook across group `web`:

- `web01` uses `app_port: 8080` (integer), while `web02` accidentally declares `app_port: "8080"` (string).
- `enable_tls: false` disables TLS, whereas `enable_tls: "false"` is a non-empty string.
- `app_version: "2.10.0"` must be compared against a minimum version using version rules, not lexicographical string order.
- An earlier task `failed` or was `skipped`; the next task needs to know whether it should run.

A **Jinja2 test** answers a yes/no question about a value or object. For example:

```jinja2
{{ app_port is integer }}
{{ enable_tls is boolean }}
{{ app_version is version('2.9.0', '>=') }}
```

Each expression evaluates to logical `true` or `false` (when rendered into text inside a template, its textual representation may appear as `True`/`False`).

In Ansible, tests are **evaluated on the control node** during templating. A test does not open SSH connections, read files from managed nodes, or modify configuration on its own. To inspect resource state on a host, first use a module such as `ansible.builtin.stat`, `ansible.builtin.uri`, or `ansible.builtin.command` to gather data, then use tests to evaluate the result.

## 2. Distinguishing Tests, Filters, and Comparisons

These three constructs often appear side by side, yet serve different purposes.

| Syntax | Kind | Result | Example |
| --- | --- | --- | --- |
| `value is test_name` | **Test** | Boolean indicating whether the property holds | `app_port is integer` |
| `value is not test_name` | Negated test | Negated Boolean condition | `region is not none` |
| `value is test_name(arg)` | Parameterized test | Boolean based on the passed condition | `version_text is version('2.0.0', '>=')` |
| `value \| filter_name` | **Filter** | Transformed or selected value | `name \| lower`, `items \| length` |
| `x == y`, `x > y`, `x in values` | Expression operator | Boolean from comparison | `1 <= app_port <= 65535` |

Combined example:

```yaml
- name: Validate the port input
  ansible.builtin.assert:
    that:
      - "app_port is integer"
      - "1 <= app_port <= 65535"
    fail_msg: "app_port must be an integer in range 1..65535."
```

The first line is a **type-checking test**, and the second is a **value comparison expression**. Both return a Boolean, so they work together in `that` or `when`.

The right way to invoke a test is `is`; **do not write `value | integer` to check a type**. The `|` operator is for filters. Calling test names with filter syntax was supported in older Ansible versions but is no longer valid syntax in modern releases.

### Writing Tests in `when` and in Templates

In `when`, write bare Jinja2 expressions:

```yaml
- name: Only run when the port is an integer
  ansible.builtin.debug:
    msg: "Port has the required type"
  when: app_port is integer
```

**Do not wrap `when` in `{{ ... }}`.** Inside templates where text is rendered, `{{ ... }}` is required:

```jinja2
App port valid: {{ app_port is integer }}
```

Similarly, in `ansible.builtin.assert`'s `that` list, provide conditions directly, optionally quoted in YAML if they contain special characters:

```yaml
- name: Confirm variables
  ansible.builtin.assert:
    that:
      - "app_name is defined"
      - "app_name is string"
```

## 3. Checking Variable Existence, `null`, and Default Values

This is the first group of tests to apply before accessing any variable or key that could be missing.

| Test | Question | Example |
| --- | --- | --- |
| `x is defined` | Is the variable defined? | `app_name is defined` |
| `x is undefined` / `x is not defined` | Is the variable undeclared? | `app_name is not defined` |
| `x is none` | Is the value literally `null` / `None`? | `tls_cert_path is none` |
| `x is not none` | Is the value something other than `null`? | `tls_cert_path is not none` |

These two states are **different**:

```yaml
# (A) No backup_path declaration at all
# (B) Declared as:
backup_path: null
```

In (A), `backup_path is defined` is false. In (B), `backup_path is defined` is true, and `backup_path is none` is also true.

Example validating a required variable:

```yaml
- name: Require a non-empty deployment environment
  ansible.builtin.assert:
    that:
      - "deploy_env is defined and deploy_env is not none"
      - "deploy_env is string and (deploy_env | trim | length) > 0"
    fail_msg: "deploy_env must be provided as a non-empty string."
```

For optional variables that users might leave unset, `is defined` prevents accessing a non-existent value. When multiple checks depend on one another, **splitting a structural validation task before deep access** is often easier to diagnose.

### `default` Does Not Replace Required-Variable Validation

The `default` filter fits optional parameters:

```jinja2
{{ app_port | default(8080) }}
```

However, if `app_port` is a **required** parameter, adding a default can mask a missing configuration error. In that case, use `is defined` with `assert` rather than silently filling in a value.

Another pitfall: `default(8080)` by default replaces only **undefined** values, not falsy values like `0`, `false`, or an empty string. The filter also takes an argument to handle falsy values; choose that only when the business semantics are explicitly clear.

## 4. Checking Data Types with Jinja2 Tests

Ansible processes YAML and variables from many sources. Values that look identical when printed can have different underlying types.

### 4.1. Common Type Tests Table

| Test | True Examples | False Examples | Notes |
| --- | --- | --- | --- |
| `x is string` | `"web01"` | `8080` | The string `"8080"` is still a string |
| `x is integer` | `8080` | `"8080"`, `true` | Suitable for ports, counts |
| `x is number` | `3.5`, `8080` | `"3.5"` | Broader than integer |
| `x is boolean` | `true`, `false` | `"true"` | Checks Boolean type, not string contents |
| `x is mapping` | `{host: db01}` | `[db01]` | Used for dictionaries |
| `x is sequence` | `[web01, web02]` | `42` | **Strings are also sequences** |
| `x is iterable` | `[a, b]`, `"ab"` | `42` | Mappings are also iterable |

Sample YAML values:

```yaml
app_name: demo-api
app_port: 8080
port_as_text: "8080"
replicas: 3
enable_tls: false
text_false: "false"
regions:
  - ap-southeast-1
  - ap-southeast-2
database:
  host: db01.example.internal
  port: 5432
```

Validation:

```yaml
- name: Validate typed inputs
  ansible.builtin.assert:
    that:
      - "app_name is string"
      - "app_port is integer"
      - "port_as_text is string"
      - "replicas is integer"
      - "enable_tls is boolean"
      - "text_false is string"
      - "database is mapping"
      - "regions is sequence"
      - "regions is not string"
      - "regions is not mapping"
```

### 4.2. The `sequence` Pitfall: Strings Pass `is sequence`

If an input must be a list of regions and someone writes:

```yaml
regions: "ap-southeast-1"
```

Checking `regions is sequence` **is not enough**, because strings are sequences in Jinja2. Combine checks:

```yaml
- name: Require regions to be a non-empty list-like value
  ansible.builtin.assert:
    that:
      - "regions is sequence"
      - "regions is not string"
      - "regions is not mapping"
      - "(regions | length) > 0"
```

This combination works for standard YAML list values. If the system needs a stricter schema (e.g., accepting only genuine JSON arrays), add checks matching the project's data contract.

### 4.3. `type_debug` Is a Diagnostic Filter, Not a Type Test

When troubleshooting input errors, you can print the data type:

```yaml
- name: Show the input type for troubleshooting
  ansible.builtin.debug:
    msg: "port type={{ app_port | ansible.builtin.type_debug }}"
```

`ansible.builtin.type_debug` returns the type name seen by the runtime. However, **do not hardcode string comparisons on type names** like `(app_port | type_debug) == 'int'` as formal validation: type names can vary depending on how data is loaded or the runtime version. Prefer `app_port is integer`.

Do not print sensitive variables in `debug` or assertion messages. Secrets must be managed via Vault/credential stores and logs must be protected.

## 5. Checking Truthiness: `boolean`, `true`, `truthy`, and `falsy`

The Boolean type and truthy/falsy properties are **not equivalent**.

Consider three declarations:

```yaml
tls_enabled: false
tls_enabled_text: "false"
empty_text: ""
```

| Expression | Expected Result | Reason |
| --- | --- | --- |
| `tls_enabled is boolean` | true | Is a Boolean value |
| `tls_enabled is false` | true | Value is Boolean false |
| `tls_enabled_text is boolean` | false | It is a string |
| `tls_enabled_text is truthy` | true | Non-empty string `"false"` |
| `empty_text is falsy` | true | Empty string is falsy |
| `tls_enabled_text is falsy(convert_bool=True)` | true | Explicitly requests converting `"false"` representation to Boolean |

Ansible adds `truthy` and `falsy` to test truthiness consistently; the `convert_bool=True` parameter attempts to convert string representations such as `"yes"` or `"off"` to Boolean.

**Safe rule for required config flags:** if the input contract says `enable_tls` must be a true Boolean, check `enable_tls is boolean` first, then use that value in conditionals. Do not assume any string containing `"false"` evaluates to Boolean false.

Example check:

```yaml
- name: Validate TLS switch
  ansible.builtin.assert:
    that:
      - "enable_tls is defined and enable_tls is boolean"
    fail_msg: "enable_tls must be a YAML true/false boolean, not a string."
```

After type validation:

```yaml
- name: Deploy certificate only when TLS is enabled
  ansible.builtin.debug:
    msg: "TLS is enabled; the real role would install a certificate"
  when: enable_tls
```

This example only prints a message without installing any certificate. In a real deployment, also verify paths, certificates, permissions, and target host capabilities.

## 6. Checking Strings and Regular Expressions

The `match`, `search`, and `regex` tests verify whether text conforms to a pattern or contains expected substrings.

| Test | How It Checks | Example Use Case |
| --- | --- | --- |
| `text is match(pattern)` | Matches regex **from the start** of the string | Hostnames starting with a naming convention |
| `text is search(pattern)` | Searches for a regex match **anywhere** in the string | Logs containing an event code |
| `text is regex(pattern)` | Checks regex; defaults to search-like behavior with options to adjust match mode | Flexible pattern validation |

Example:

```yaml
- name: Check node naming convention
  ansible.builtin.assert:
    that:
      - "node_name is string"
      - "node_name is match('^web-[0-9]{2}$')"
    fail_msg: "node_name must follow web-01, web-02, ..."
```

In regex `^web-[0-9]{2}$`, `^` anchors the start, `$` anchors the end, and `{2}` requires exactly two digits. If `node_name` is `"web-01-extra"`, the test fails.

Example inspecting logs captured from an earlier result:

```yaml
- name: Decide whether the log contains a warning
  ansible.builtin.debug:
    msg: "A warning was detected"
  when:
    - "log_text is string"
    - "log_text is search('WARN|WARNING')"
```

These tests only analyze **the string already stored in `log_text`**. They do not open logs on remote hosts by themselves. In real projects, log data may be fetched via an appropriate module or observability system and assigned to a variable.

### Use `in` and Plain Comparisons When Regex Is Unnecessary

Do not overuse regex. When merely checking whether a value belongs to an allowed set:

```yaml
- name: Validate deployment environment
  ansible.builtin.assert:
    that:
      - "deploy_env is string"
      - "deploy_env in ['dev', 'staging', 'production']"
```

`in` is an expression operator, **not a regex test**. It is better suited to fixed value lists. For numeric comparisons, use `>=`, `<=` after validating type instead of arbitrary string casting.

## 7. Comparing Versions Properly

Comparing versions with string operators easily produces wrong results: lexicographically, `"2.10"` can be treated as smaller than `"2.9"`. Ansible provides the `version` test to compare versions under a defined scheme.

```yaml
vars:
  installed_version: "2.10.1"
tasks:
  - name: Require a minimum application version
    ansible.builtin.assert:
      that:
        - "installed_version is version('2.9.0', '>=')"
      fail_msg: "Application version does not meet the minimum requirement."
```

Common operators: `==`, `!=`, `<`, `<=`, `>`, `>=`. This test parses strings according to version rules and optionally accepts `version_type`:

```yaml
- name: Check strict semantic version constraints
  ansible.builtin.assert:
    that:
      - "app_version is version('2.4.0', '>=', version_type='semver')"
```

Only use `version_type='semver'` when data genuinely follows Semantic Versioning. For Python package versions formatted per PEP 440, `version_type='pep440'` can be used on supported Ansible versions. The default comparison style does not always match vendor-specific versioning schemes.

**You cannot rely on the `version` test to prove an installed package has valid contents** if `app_version` is merely a user-supplied string. For real runtime checks, collect the version from the system or trusted metadata before evaluating.

## 8. Checking Sets, Membership, and Lists

For lists of hosts, deployment regions, or features, Ansible includes set-based tests.

Suppose:

```yaml
required_features:
  - logging
  - metrics
enabled_features:
  - logging
  - metrics
  - tracing
```

You can assert:

```yaml
- name: Confirm mandatory features are enabled
  ansible.builtin.assert:
    that:
      - "required_features is subset(enabled_features)"
      - "enabled_features is superset(required_features)"
```

Both conditions express the same relationship: every required element appears in the enabled list. These tests evaluate set relationships; they do not replace type validation and do not compare element order.

If only a single element is needed:

```yaml
- name: Require logging
  ansible.builtin.assert:
    that:
      - "'logging' in enabled_features"
```

In larger expressions, `select`/`selectattr` filters can filter by a test and pass results onward:

```yaml
vars:
  workers:
    - name: web01
      enabled: true
    - name: web02
      enabled: false
    - name: web03
      enabled: true

tasks:
  - name: Show enabled workers
    ansible.builtin.debug:
      msg: "{{ workers | selectattr('enabled', 'equalto', true) | map(attribute='name') | list }}"
```

Here `selectattr('enabled', 'equalto', true)` uses the `equalto` test to select items with `enabled=true`. This is an example of a **filter using a test as a filtering predicate**; its syntax differs from calling a test directly with `is`.

## 9. State Tests on `register`ed Task Results

Besides type and value tests, Ansible provides tests to inspect a task's execution result. This is essential for branching, error handling, or reacting to changes.

First, store a task result using `register`:

```yaml
- name: Read an application setting
  ansible.builtin.command: /usr/bin/id -un
  register: command_result
  changed_when: false
```

`command_result` is a **task result object**, typically a dictionary containing keys such as `rc`, `stdout`, `stderr`, `changed`, `failed`. Exact structure depends on the module and task outcome. State tests operate on **the result object itself**, not on `stdout` or an arbitrary Boolean.

| Result Test | Meaning | Example |
| --- | --- | --- |
| `result is succeeded` | Task was not marked failed per recorded result | `command_result is succeeded` |
| `result is failed` | Task resulted in failure | `command_result is failed` |
| `result is changed` | Task reported `changed=true` | `file_result is changed` |
| `result is skipped` | Task was skipped | `skipped_result is skipped` |
| `result is unreachable` | Task reported the host was unreachable | `probe_result is unreachable` |
| `result is reachable` | Result did not report unreachable | `probe_result is reachable` |

These tests inspect **status flags inside the task result**; they do not prove business-level correctness, nor do they turn a failed task into a successful one.

### 9.1. Branching on Task Success or Failure

```yaml
- name: Run a harmless failing command
  ansible.builtin.command: /bin/false
  register: probe_result
  changed_when: false
  ignore_errors: true

- name: Explain the failure
  ansible.builtin.debug:
    msg: "Previous task failed; investigate the error"
  when: probe_result is failed
```

`/bin/false` returns a non-zero exit code on Linux/macOS, producing a controlled failure. `ignore_errors: true` allows the play to continue so the next task can evaluate `probe_result is failed`. In production operations, only use `ignore_errors` when you have follow-up handling and do not mask critical errors.

Without an error-handling mechanism, a `failed` host normally stops subsequent tasks by default; therefore, simply adding `when: result is failed` on a later task **is not enough** to guarantee that task will run.

### 9.2. Checking `changed` to Decide Next Steps

```yaml
- name: Ensure a local directory exists
  ansible.builtin.file:
    path: /tmp/ansible-jinja-tests-demo
    state: directory
    mode: "0755"
  register: directory_result

- name: Report a configuration change
  ansible.builtin.debug:
    msg: "The directory was created or adjusted"
  when: directory_result is changed
```

On the first run, if the directory did not exist or had different permissions, `file` may report a change. On a subsequent run when state already matches, it normally reports `ok` and `is changed` is false.

Interpret `changed` according to what the module **reports**; a `command`/`shell` task can report changed by default even when only reading data. For read-only tasks, set `changed_when: false` once you have verified there are no side effects.

### 9.3. Checking `skipped`

```yaml
- name: Conditional probe
  ansible.builtin.debug:
    msg: "Only production runs this"
  when: deploy_env == 'production'
  register: conditional_result

- name: Explain why a task was skipped
  ansible.builtin.debug:
    msg: "Previous task was skipped on this host"
  when: conditional_result is skipped
```

When `when` evaluates to false, Ansible still records a `skipped` result in the `register` variable so subsequent tasks can inspect that status.

### 9.4. Checking `unreachable` and Its Handling Limits

If a host cannot be reached, the result may report `unreachable`. Ansible provides the `is unreachable` test, yet by default Ansible removes unreachable hosts from the active host list, preventing subsequent tasks from **running automatically**.

Conceptual example for a remote-management playbook:

```yaml
- name: Probe a remote host
  ansible.builtin.ping:
  register: ping_result
  ignore_unreachable: true

- name: Report a connection problem
  ansible.builtin.debug:
    msg: "This host could not be reached"
  when: ping_result is unreachable
```

`ignore_unreachable: true` only changes **how Ansible continues execution**; it does not fix networking, DNS, SSH, credentials, or ports. Do not use it to mask widespread failures; record and address unreachable hosts. This example is not used in the localhost lab below.

### 9.5. `failed` vs. `unreachable`

`failed` generally indicates the task executed but did not meet success criteria; `unreachable` indicates a connection/transport failure. According to the `failed` test documentation, skipped or unreachable outcomes **do not automatically count as failed**. Thus, if you need to categorize incidents, test each state explicitly:

```yaml
- name: Show the outcome category
  ansible.builtin.debug:
    msg: >-
      failed={{ ping_result is failed }},
      unreachable={{ ping_result is unreachable }},
      skipped={{ ping_result is skipped }}
```

This snippet assumes `ping_result` was `register`ed in a scenario where the play continued; it merely interprets the result flags.

## 10. Complete Hands-On Lab on `localhost`

This lab demonstrates tests for **types**, **values**, and **result states** on a Linux/macOS host with Ansible and Python. It requires no SSH to other servers and creates no external resources. Tasks use `debug`/`fail` to simulate outcomes, so machine configuration is untouched.

Create `jinja-tests-demo.yml`:

```yaml
---
- name: Practice Jinja2 tests in Ansible
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: web-01
    app_port: 8080
    enable_tls: false
    deploy_env: staging
    app_version: "2.10.1"
    allowed_regions:
      - ap-southeast-1
      - ap-southeast-2
    config:
      retries: 3
    optional_certificate: null

  tasks:
    - name: Check existence, types and values
      ansible.builtin.assert:
        that:
          - "app_name is defined and app_name is string"
          - "app_name is match('^web-[0-9]{2}$')"
          - "app_port is integer and 1 <= app_port <= 65535"
          - "enable_tls is boolean"
          - "deploy_env in ['dev', 'staging', 'production']"
          - "app_version is version('2.9.0', '>=')"
          - "allowed_regions is sequence"
          - "allowed_regions is not string"
          - "allowed_regions is not mapping"
          - "(allowed_regions | length) > 0"
          - "config is mapping"
          - "optional_certificate is none"
        fail_msg: "The input variables did not pass validation."
        success_msg: "The input variables passed validation."

    - name: Record a successful task
      ansible.builtin.debug:
        msg: "Success example"
      register: success_result

    - name: Record a simulated change
      ansible.builtin.debug:
        msg: "Only simulating a changed result"
      changed_when: true
      register: changed_result

    - name: Record a skipped task
      ansible.builtin.debug:
        msg: "This message is intentionally skipped"
      when: false
      register: skipped_result

    - name: Record an optional failure
      ansible.builtin.fail:
        msg: "Intentional failure for studying result tests"
      when: simulate_failure | default(false) | bool
      ignore_errors: true
      register: failure_result

    - name: Check the recorded result states
      ansible.builtin.assert:
        that:
          - "success_result is succeeded"
          - "changed_result is changed"
          - "skipped_result is skipped"
          - >-
            (failure_result is failed)
            if (simulate_failure | default(false) | bool)
            else (failure_result is skipped)
        fail_msg: "One registered task did not have its expected state."

    - name: Print the observed states
      ansible.builtin.debug:
        msg:
          - "success={{ success_result is succeeded }}"
          - "changed={{ changed_result is changed }}"
          - "skipped={{ skipped_result is skipped }}"
          - "failed={{ failure_result is failed }}"
```

### 10.1. Syntax Check and Valid Run

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml --syntax-check
ansible-playbook -i 'localhost,' jinja-tests-demo.yml
```

The trailing comma in `'localhost,'` specifies an inline inventory; `connection: local` requires no SSH. With default variables, the validation task succeeds. `Record a simulated change` reports `changed` because we **intentionally set `changed_when: true`**, even though `debug` changes no configuration. The failure task is skipped because of `when: false`.

Expected state test results:

| Test | Value |
| --- | --- |
| `success_result is succeeded` | true |
| `changed_result is changed` | true |
| `skipped_result is skipped` | true |
| `failure_result is failed` | false |
| `failure_result is skipped` | true |

This example demonstrates **status flags**, not a production deployment pattern. In production playbooks, do not set `changed_when: true` on tasks just to make reports look like changes occurred.

### 10.2. Triggering a Controlled Failure to Observe `failed`

Run:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e simulate_failure=true
```

Now `Record an optional failure` executes `ansible.builtin.fail` and prints `FAILED!`, while `ignore_errors: true` lets the next task check `failure_result is failed`. The final line prints `failed=True`.

Specifically, this playbook highlights the difference between **recording a failed task** and **deciding whether to continue the play**. Ignoring the error is deliberate and solely for lab purposes.

### 10.3. Experimenting with Input Data Overrides

Because `--extra-vars` has very high precedence in Ansible, you can override variables used in the lab:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e 'app_port=8080'
```

`key=value` pairs passed via `-e` generally produce **string** values, causing `app_port is integer` to fail even though the terminal displays `8080`. This is a practical demonstration of type checking with tests.

To preserve native YAML types, create `demo-input.yml`:

```yaml
---
app_port: 8080
enable_tls: false
deploy_env: production
```

Run:

```bash
ansible-playbook -i 'localhost,' jinja-tests-demo.yml \
  -e @demo-input.yml
```

Only after validating types and values should subsequent tasks use these variables to render configs, manage roles, or deploy services.

### 10.4. Extending the Exercise

Modify **one value at a time** and predict which test fails:

| Change | Affected Test |
| --- | --- |
| `app_port: "8080"` | `app_port is integer` |
| `app_port: 70000` | Comparison `app_port <= 65535` |
| `app_name: web-100` | `app_name is match('^web-[0-9]{2}$')` |
| `enable_tls: "false"` | `enable_tls is boolean` |
| `allowed_regions: "ap-southeast-1"` | `allowed_regions is not string` |
| `app_version: "2.8.9"` | `app_version is version('2.9.0', '>=')` |

When validating inputs across many hosts, place corresponding assertions in `pre_tasks` of a playbook or inside a role so every environment enforces identical criteria.

## 11. Using Jinja2 Tests in `when`, `assert`, and Templates

Three common places have distinct behaviors:

| Where Used | Behavior When False | Typical Purpose |
| --- | --- | --- |
| `when` on a task | Task is **skipped** on that host | Select tasks by OS/environment/state |
| `ansible.builtin.assert.that` | Task **fails** per default error handling | Fail fast on invalid config or input |
| Jinja2 template `{% if ... %}` | Renders the matching text branch | Conditionally generate configuration content |
| `select` / `selectattr` | Filters items by a test | Transform lists for downstream use |

Example `when`:

```yaml
- name: Show a warning for production
  ansible.builtin.debug:
    msg: "Production settings require review"
  when:
    - "deploy_env is defined"
    - "deploy_env == 'production'"
```

Example `assert` checking mandatory settings:

```yaml
- name: Require valid connection port
  ansible.builtin.assert:
    that:
      - "app_port is defined and app_port is integer"
      - "1 <= app_port <= 65535"
    fail_msg: "Port must be an integer between 1 and 65535."
```

Example inside template file `app.conf.j2`:

```jinja2
listen_port={{ app_port }}
{% if enable_tls is boolean and enable_tls %}
tls_enabled=true
{% else %}
tls_enabled=false
{% endif %}
```

This template snippet only illustrates syntax. Before production use, **validate variables with `assert`** rather than letting a template silently bypass mistyped values. For critical decisions such as enabling TLS, clear variable validation prevents drift across hosts and environments.

## 12. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `is integer` returns false for `"8080"` | Value is a string | Fix YAML or use typed vars file; check `-e` |
| `is boolean` returns false for `"false"` | String differs from Boolean | Declare unquoted `false` if contract requires Boolean |
| `is truthy` returns true for `"false"` | Non-empty string counts as truthy | Check Boolean type or convert intentionally |
| `is sequence` returns true for strings | Jinja2 treats strings as sequences | Combine with `is not string` and `is not mapping` |
| `variable is none` throws undefined error | Variable is not defined | Check `is defined` before accessing |
| Unexpected version comparison results | String comparison or wrong version scheme | Use `is version(...)` with the right version type |
| `result is failed` never runs in next task | Host already halted from prior failure | Handle intentionally via `ignore_errors` or `rescue` |
| `result is unreachable` never observed | Host dropped from play on connection error | Check connectivity; only use `ignore_unreachable` with a handling plan |
| `is skipped` expected, variable missing | Task was not executed/registered in the expected context | Inspect `register` placement, task conditions, host, and play branches |
| Test passes without inspecting real host | Test runs on control node over existing data | Use modules that collect live state on managed nodes first |

Diagnostic order: **confirm variable source → inspect actual type if non-sensitive → verify condition → test on localhost or one host → roll out to larger group**. When logs touch sensitive variables, avoid `debug` printing raw values and use Vault or your organization's credential management mechanism.

## 13. Self-Check Questions

**1. What is the difference between `x | lower` and `x is string`?**  
`lower` is a filter transforming a string to lowercase; `is string` is a test returning a Boolean confirming the type.

**2. Why does `app_port: "8080"` fail `app_port is integer`?**  
Because quotes produce a YAML string, even though the characters are digits.

**3. Does `cert_path: null` satisfy `is defined` or `is none`?**  
Both are true: the variable is declared and its value is `null`.

**4. What does `"false" is truthy` return, and why?**  
True, because the string is non-empty; it is not Boolean false.

**5. When should you use `is version('2.9.0', '>=')` instead of `>=` directly on version strings?**  
Whenever comparing structured versions, especially multi-digit components or pre-release tags.

**6. Why is `ignore_errors: true` needed in the example that `register`s an intentionally failed task?**  
So subsequent tasks still run and can evaluate `result is failed`; in production, use it only when error handling is in place.

**7. Does `result is changed` prove the system configuration definitely changed?**  
No. It is a flag reported by the module/Ansible, which can reflect `changed_when` or module logic; verify actual impact.

**8. What kind of object does `result is unreachable` test?**  
A `register`ed task result object, not directly a hostname string.

**9. When rejecting invalid configuration, should you use `when` or `assert`?**  
Use `assert` to emit a clear error and fail the task per default error handling. `when` only decides whether to run or skip a task.

**10. To check whether a file exists on a managed node, is `file_path is string` sufficient?**  
No. That test only checks the path string; use `ansible.builtin.stat` or an appropriate module to inspect the resource and then check its returned result.

## Official References

- [Tests — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tests.html): test syntax and tests for strings, types, states, sets, and versions.
- [Conditionals — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): using `when` and `register` to branch on results.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): checking mandatory conditions.
- [ansible.builtin.failed test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/failed_test.html): testing failed task results.
- [ansible.builtin.unreachable test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unreachable_test.html): testing unreachable host results.
- [ansible.builtin.version test](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/version_test.html): comparing versions with `version_type`.
- [Jinja2 builtin tests](https://jinja.palletsprojects.com/en/stable/templates/#builtin-tests): concepts and behavior of built-in tests.
- [Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `ignore_errors`, `ignore_unreachable`, and task state definitions.
