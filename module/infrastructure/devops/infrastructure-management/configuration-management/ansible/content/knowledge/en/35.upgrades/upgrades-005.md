# Handling native data type changes, boolean conditions, and template trust

> **Chapter:** Upgrades  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible across inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, protecting secrets with Vault, pre-run change checking, and consistent multi-host operations.

## 1. Scenario: old playbook is still valid YAML yet behaves differently after upgrade

A DevOps team has a role generating Java application configuration files and updating multiple Linux hosts. The role runs steadily with an older execution environment (EE). When the team switches to an EE image with `ansible-core 2.19`, several tasks start failing:

- An instance count variable from inventory is the string `"3"`, whereas the role previously assumed it would automatically turn into a number.
- The expression `when: deployment_environment` returns the string `"prod"` instead of type `bool`.
- An old conditional interpolates `{{ variable }}` inside a Jinja2 expression that is already an expression.
- A lookup or inventory plugin retrieves a string containing `{{ ... }}` from an API and expects Ansible to evaluate it in another pass.
- A filter turns an entire list into a string while downstream logic expects list-typed data.

These issues might go unnoticed on older releases, yet as the engine version increases, stricter data evaluation exposes **assumptions about types and trust**. This is a positive change for security and predictability; the problem lies in playbooks that depended on implicit type coercion or ambiguous template constructs.

### Scope and learning outcomes

This lesson focuses on major changes introduced in **`ansible-core 2.19`** (the basis of the Ansible 12 package). For higher versions, also read the target version's own porting guide; do not attribute every change in newer releases to 2.19.

After this lesson, you will be able to:

1. Distinguish YAML string, integer, boolean, list, dict, `None`, and Jinja2 expression results.
2. Explain why **mandatory Native Jinja Mode** exists and why implicit Python literal evaluation was removed.
3. Convert `when`, `failed_when`, `changed_when`, `until`, and `assert.that` conditions into expressions **returning explicit booleans**.
4. Eliminate nested templates or expressions dynamically constructed from external data.
5. Understand the **template trust model**: untrusted values can serve as template **data**, yet cannot become **template code** to execute.
6. Verify custom vars plugins, inventory plugins, and lookup/filter/action plugins during upgrades.
7. Write a localhost regression test suite, test idempotence, and integrate into CI/EE before canary.
8. Use time-bounded compatibility mechanisms only if truly necessary, never letting them replace fixing the logic.

## 2. Which change belongs to which version?

| Topic | Before `ansible-core 2.19` | From `ansible-core 2.19` | Impact |
|---|---|---|---|
| **Native Jinja Mode** | Had string mode and native mode; config allowed choosing | Uses native mode only; mode selection option is deprecated and has no effect | Expression types are preserved more consistently |
| **Python literal coercion** | Final string results could be re-parsed as literals | Removed implicit literal-evaluation step | Cannot rely on a string looking like `[1, 2]` becoming a list automatically |
| **Boolean conditions** | Many non-bool truthy/falsy values could pass | Non-bool conditions generally error | Must write explicit predicates, avoid always-truthy strings |
| **Template trust** | Implicit string trust model with "unsafe" wrapper | Only strings marked trusted are parsed as templates | Mitigates template injection from untrusted data |
| **Multi-pass templating** | Certain nested template patterns still ran | Unsafe nested expression patterns no longer supported | Remove nested `{{ ... }}` inside conditions/expressions |
| **Lazy templating** | Nested structures often evaluated eagerly and deeply | Defers evaluation until values are needed | Timing of when undefined errors surface may shift |
| **`range()`** | Result could be coerced to list/string by context | Kept as a range object until explicitly converted | Use `| list` where a collection is needed |
| **`omit` in loops** | Could leak placeholder into task templating step | No longer leaks placeholder from loops | Use `default(omit)` at the module argument site |

**Impact extends beyond playbooks:** controller, CI, AWX/Automation Controller, and EEs may run different `ansible-core` versions. Compare versions **inside the actual job execution runtime**, not just `ansible --version` on a laptop.

### 2.1. Diagram for diagnosing post-upgrade failures

~~~mermaid
flowchart TD
    A["Role fails after swapping EE/ansible-core"] --> B{"Error caused by value type?"}
    B -->|Yes| C["Check native types, convert types explicitly"]
    B -->|No| D{"Error in when/assert/until?"}
    D -->|Yes| E["Boolean predicates and expression syntax"]
    D -->|No| F{"String with {{ ... }} not rendered?"}
    F -->|Yes| G["Identify untrusted source and trust boundary"]
    F -->|No| H["Check undefined, range, omit, plugins/collections"]
    C --> I["Regression tests on new EE"]
    E --> I
    G --> I
    H --> I
    I --> J["Canary and controlled rollout"]
~~~

Do not immediately silence new checks as a quick fix. First determine **what type the value is, where it originates, which expression evaluates it, and which runtime executes the task**.

## 3. YAML has data types, and Jinja2 has return types too

In YAML, visually similar contents can represent different data types:

~~~yaml
# vars/sample.yml (illustrative data)
app_replicas_string: "3"
app_replicas_number: 3
app_enabled_boolean: false
app_enabled_string: "false"
app_ports:
  - 8080
  - 9090
app_config:
  scheme: https
  timeout: 10
app_optional: null
~~~

| Variable | Resulting type | Meaning |
|---|---|---|
| `app_replicas_string` | String | Characters `"3"`, not an integer |
| `app_replicas_number` | Integer | Number `3` |
| `app_enabled_boolean` | Boolean | Value `false` |
| `app_enabled_string` | String | Non-empty string `"false"` |
| `app_ports` | List of integers | Ordered set of ports |
| `app_config` | Dictionary/mapping | Configuration with keys and values |
| `app_optional` | Null/None | No value |

**Do not treat YAML quotation marks as harmless around booleans.** For values coming from environment, CLI, CI Surveys, or external APIs, first know **whether the source returns a string or a native type**.

### 3.1. Native expression results should preserve their types

~~~yaml
- name: Test native data types in Jinja2
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    replicas_raw: "3"
    enabled_raw: "false"

  tasks:
    - name: Normalize types for downstream tasks
      ansible.builtin.set_fact:
        replicas: "{{ replicas_raw | int }}"
        enabled: "{{ enabled_raw | bool }}"
        ports: "{{ [8080, 9090] }}"

    - name: Verify types and values
      ansible.builtin.assert:
        that:
          - replicas is number
          - replicas == 3
          - enabled is boolean
          - enabled == false
          - ports is sequence
          - ports is not string
          - ports | length == 2
~~~

The `set_fact` step runs in the controller `localhost` environment; it does not connect to production hosts. For user-supplied input, **validate input strings before using `| bool` or `| int`**, as automatic conversion may yield unexpected defaults or warnings.

The `type_debug` filter helps inspect data types, though only for **non-sensitive test values**:

~~~yaml
- name: Observe types in lab environment
  ansible.builtin.debug:
    msg:
      - "replicas type: {{ replicas | type_debug }}"
      - "enabled type: {{ enabled | type_debug }}"
      - "ports type: {{ ports | type_debug }}"
~~~

Never write `debug: var=hostvars` or print Vault-decrypted data merely to inspect types.

### 3.2. Native mode does not mean every numeric-looking string turns into a number

~~~yaml
- name: Demonstrate distinguishing string and number
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    actual_string: "42"
    converted_number: "{{ actual_string | int }}"

  tasks:
    - name: Explicitly verify types
      ansible.builtin.assert:
        that:
          - actual_string is string
          - converted_number is number
          - converted_number == 42
~~~

A string containing characters `4` and `2` is not equivalent to an integer across all operations. For calculations bounding connection limits, timeouts, or ports, validate ranges, types, and validity right at input.

## 4. Mandatory Native Jinja Mode: handling lists, strings, and `None`

Starting with `ansible-core 2.19`, the engine uses **Jinja native templating**; the `jinja2_native` configuration option is no longer used to select the legacy mode. At the same time, Ansible removed the final pass that parsed results as Python literals. Together, these two changes eliminate unpredictable implicit conversions.

### 4.1. Mistake: using a string filter on a list and expecting a list back

Similar to the porting guide case:

~~~yaml
# WRONG for list expectation: replace() operates on a string.
- name: Demonstrate mistyped replace usage
  ansible.builtin.debug:
    msg: "{{ ['test1', 'test2'] | replace('test', 'prod') }}"
~~~

The result can be **a string describing a list**, such as `"['prod1', 'prod2']"`, rather than a two-element list. Do not write downstream logic assuming the output will be re-parsed as a list.

Fix by transforming **each item**:

~~~yaml
- name: Use map to replace on each element
  ansible.builtin.set_fact:
    new_names: >-
      {{ ['test1', 'test2'] | map('replace', 'test', 'prod') | list }}

- name: Verify result remains a list
  ansible.builtin.assert:
    that:
      - new_names == ['prod1', 'prod2']
      - new_names is sequence
      - new_names is not string
~~~

`map` expresses per-element processing, and `| list` yields a concrete list output.

### 4.2. Mistake: using a string result in place of a data structure

Avoid:

~~~yaml
# Do not rely on this string auto-parsing into a list:
- name: Wrong if consumer expects a list
  ansible.builtin.set_fact:
    ports_as_text: "[8080, 9090]"
~~~

If the source is valid JSON and you **intentionally** want to decode it, use `from_json` and validate types; if the source is configured YAML, keep a native list from the start.

~~~yaml
- name: Explicitly parse JSON string into structure
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ports_json: "[8080, 9090]"

  tasks:
    - name: Parse data already confirmed to be JSON
      ansible.builtin.set_fact:
        ports_native: "{{ ports_json | from_json }}"

    - name: Verify type after parsing
      ansible.builtin.assert:
        that:
          - ports_native is sequence
          - ports_native is not string
          - ports_native == [8080, 9090]
~~~

**Security:** never use `eval` or construct Jinja/Python code from external JSON/YAML data to "decode" it. JSON parsing converts formatted data; it is not a code execution mechanism.

### 4.3. `None` differs from an empty string

A template block producing no output can yield `None` under native mode instead of `""` as in some older flows. When a module truly needs a string, define an explicit **type contract**.

~~~yaml
# Example showing intent for empty string instead of None:
- name: Select optional label with explicit logic
  ansible.builtin.set_fact:
    optional_label: "{{ candidate_label if candidate_label is defined and candidate_label is not none else '' }}"
~~~

For string-typed module options, `None` conversion behavior may depend on the patch version (the porting guide notes a change starting in `2.19.1`). Therefore, do not write playbooks relying on implicit `None` coercion; verify behavior on the target upgrade version.

### 4.4. `range()` and nested containers

~~~yaml
# Wrong when using range directly as stored/loop data:
# loop: "{{ range(0, 3) }}"

# Right: explicitly request a list.
- name: Loop over a list of integers
  ansible.builtin.debug:
    msg: "Index={{ item }}"
  loop: "{{ range(0, 3) | list }}"
~~~

The new engine keeps `range()` as a range object until you convert it into storable/returnable data. If a list is needed, use `| list`; if a string is needed, convert intentionally and check consumers.

## 5. Conditions must return a real boolean

Previously, expressions returning non-empty strings/dicts/lists were still treated as truthy. Starting in `ansible-core 2.19`, many such cases **raise an error by default**: Ansible requires conditional results to be boolean.

Places to audit include:

- Task `when` and `until`.
- `failed_when`, `changed_when`.
- `ansible.builtin.assert` with its `that` list.
- Conditional expressions in related playbooks, roles, or plugins.

### 5.1. Mistake: using a hostname as a condition

~~~yaml
# WRONG: inventory_hostname is a string, not a boolean condition.
- name: Example wrong conditional
  ansible.builtin.debug:
    msg: "Host selected"
  when: inventory_hostname
~~~

Fix with a **business-meaningful predicate**:

~~~yaml
- name: Run only when hostname has a value
  ansible.builtin.debug:
    msg: "Valid hostname"
  when: inventory_hostname | length > 0
~~~

If the intent is running only on localhost:

~~~yaml
- name: Run only on specific host
  ansible.builtin.debug:
    msg: "Target localhost"
  when: inventory_hostname == 'localhost'
~~~

`| bool` is not a cure-all for conditions: `"prod" | bool` cannot accurately express "environment is production". Write explicit comparisons like `deployment_environment == 'production'`.

### 5.2. Mistake: comparison expression wrapped in quotes

~~~yaml
# WRONG: the right side '...' is a truthy string, not executed as a predicate.
- name: Do not use this condition
  ansible.builtin.debug:
    msg: "Malformed condition"
  when: inventory_hostname is defined and 'inventory_hostname | length > 0'
~~~

Fix:

~~~yaml
- name: Properly check definition and length
  ansible.builtin.debug:
    msg: "Valid hostname present"
  when:
    - inventory_hostname is defined
    - inventory_hostname | length > 0
~~~

### 5.3. Mistake: YAML auto-parses a condition as a mapping

When a list item contains `colon + space` unquoted, YAML may treat it as a mapping rather than an expression string.

~~~yaml
# WRONG because YAML parser may interpret part as a mapping:
# - ansible.builtin.assert:
#     that:
#       - response.msg == "key: value"

# RIGHT: quote the whole expression.
- name: Compare string containing a colon
  ansible.builtin.assert:
    that:
      - 'response.msg == "key: value"'
  vars:
    response:
      msg: "key: value"
~~~

**Rule:** in `assert.that`, each item must be a **valid string expression** returning a boolean when evaluated. Never rely on YAML mapping truthiness.

### 5.4. Mistake: Jinja2 operator precedence

~~~yaml
# Ambiguous intent and may yield a truthy string:
# when: inventory_hostname is contains "local" ~ "host"

# Accurate expression:
- name: Check hostname contains localhost
  ansible.builtin.debug:
    msg: "Hostname contains localhost"
  when: inventory_hostname is contains('local' ~ 'host')
~~~

Parentheses clearly isolate string concatenation inside the test; the predicate returns a boolean. Where simpler forms like `'localhost' in inventory_hostname` fit the project, prefer them to avoid operator precedence subtleties.

### 5.5. Do not abuse legacy compatibility flags

`ALLOW_BROKEN_CONDITIONALS` / `ANSIBLE_ALLOW_BROKEN_CONDITIONALS` was added in 2.19 to **temporarily downgrade non-boolean errors into deprecation warnings**. It is a migration escape valve, **not a sustainable way to design conditionals**.

Do not enable it as a production default to ignore failures wholesale, because an always-truthy string can cause tasks to run unexpectedly or make `assert` report false passes.

## 6. Boolean inputs from CI, inventory, Surveys, and environment

The data source determines conversion reliability. In particular, **the string `"false"` is not boolean `false`**.

### 6.1. Native YAML whenever possible

~~~yaml
# RIGHT: Native boolean and integer variables in inventory vars.
deploy_enabled: false
rolling_batch_size: 2
~~~

In a playbook:

~~~yaml
- name: Run only when deploy flag is truly enabled
  ansible.builtin.debug:
    msg: "Lab deployment permitted"
  when: deploy_enabled
~~~

For data of uncertain type, validate first:

~~~yaml
- name: Verify variable schema before use
  ansible.builtin.assert:
    that:
      - deploy_enabled is boolean
      - rolling_batch_size is number
      - rolling_batch_size | int > 0
~~~

### 6.2. Environment inputs are strings: validate then convert

~~~yaml
- name: Normalize flag from controller environment
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    deploy_enabled_raw: >-
      {{ lookup('ansible.builtin.env', 'DEPLOY_ENABLED', default='false') }}

  tasks:
    - name: Accept only declared values
      ansible.builtin.assert:
        that:
          - deploy_enabled_raw | lower in ['true', 'false']
        fail_msg: "DEPLOY_ENABLED only accepts true or false."

    - name: Convert valid string to native boolean
      ansible.builtin.set_fact:
        deploy_enabled: "{{ deploy_enabled_raw | bool }}"

    - name: Verify type after conversion
      ansible.builtin.assert:
        that:
          - deploy_enabled is boolean
          - deploy_enabled == false or deploy_enabled == true
~~~

Do not write `when: deploy_enabled_raw` because it is still a string. Using `when: deploy_enabled_raw | length > 0` also **does not** check whether the operator wanted on or off: both `"true"` and `"false"` are non-empty strings.

`is truthy` evaluates a value by truthiness, yet **is not a parser for boolean strings**. For the string `"false"`, Python/Jinja truthiness evaluates to true because the string is non-empty. Validate allowed values first, then apply consistent conversion.

### 6.3. Be careful with `default`

~~~yaml
vars:
  max_retries: "{{ requested_retries | default(3) | int }}"
~~~

`default(3)` applies when a variable is undefined; it does not automatically replace values like false, `0`, or empty strings. Depending on the role contract:

- If `0` means "no retries", preserve `0`.
- If an invalid value should fail, validate instead of silently replacing with `3`.
- If `None` has a distinct meaning, distinguish `is none` from `is defined`.
- Do not overuse `default(..., true)` if `false`/`0` is valid data.

## 7. Nested templates inside expressions: removing multi-pass mechanisms

A notable post-upgrade error is **putting `{{ ... }}` inside an expression already evaluated as Jinja2**.

### 7.1. Invalid example

~~~yaml
# WRONG: when is already a Jinja2 expression.
- name: Nested template condition
  ansible.builtin.debug:
    msg: "Passed"
  when: 1 + {{ step_value }} == 2
~~~

The expression parser neither needs nor accepts such delimiter syntax in the new engine.

Fix directly:

~~~yaml
- name: Explicit calculated condition
  ansible.builtin.debug:
    msg: "Passed"
  when: 1 + step_value == 2
  vars:
    step_value: 1
~~~

**Note:** `{{ ... }}` delimiters remain normal syntax for rendering data in `msg`, `dest`, `content`, and places expecting templates. The issue is **nesting delimiters inside expressions** like `when`/`assert.that`.

### 7.2. Do not build dynamic conditions by assembling code

~~~yaml
# WRONG: interpolating a Jinja operator from another variable.
- name: Do not construct logic from text
  ansible.builtin.debug:
    msg: "Dynamic condition"
  when: inventory_hostname {{ comparison_operator }} 'localhost'
  vars:
    comparison_operator: "=="
~~~

Instead, **select values**, not "code operators":

~~~yaml
- name: Compare against allowed target
  ansible.builtin.debug:
    msg: "On expected host"
  when: inventory_hostname == expected_host
  vars:
    expected_host: localhost
~~~

If users must choose between modes, validate an enum then apply explicit comparisons:

~~~yaml
- name: Validate allowed task modes
  ansible.builtin.assert:
    that:
      - requested_action in ['verify', 'configure']
      - requested_environment in ['lab', 'staging']
~~~

For security, enforce real authorization and inventory/API scoping, not just string validation inside a playbook.

### 7.3. Compatibility option for embedded templates

`ALLOW_EMBEDDED_TEMPLATES` / `ANSIBLE_ALLOW_EMBEDDED_TEMPLATES` in `ansible-core 2.19` still supports **specific compatibility cases**, such as expressions wrapped completely in delimiters or templates inside constant/lookup arguments, with a deprecation warning. This **does not mean arbitrary multi-pass templating is supported again**.

Refactor expressions rather than relying on a setting whose default may change in the future.

## 8. Template trust: data must not become executable code

Another major change in `ansible-core 2.19` is **template trust model inversion**.

### 8.1. Old vs. new model

Previously, Ansible generally treated strings as template-renderable candidates and tried to prevent "unsafe" values from module results or external sources from being evaluated as code. Mishandling or losing "unsafe" wrappers could lead to **template injection** and even arbitrary code execution on the controller.

New model:

- **Trusted expressions/templates** from identified sources (playbooks, roles, vars files, and many built-in inventory sources) are rendered per engine rules.
- **Untrusted data** from module results, APIs, command output, or external sources can still be **referenced as values** inside an already-trusted template.
- An untrusted string merely containing `{{ ... }}` **cannot automatically turn into an executable template**.
- Plugins constructing strings containing templates meant for evaluation must explicitly mark trust using Ansible's API, **only when the source is genuinely trusted**.

**Trust governs permission to execute as template code, not data correctness or secret access.** A trusted variable does not automatically become safe to print in logs or send over the network.

### 8.2. Example: an API string is data, not a second template

Suppose an API returns:

~~~json
{
  "message": "status: {{ lookup('ansible.builtin.env', 'HOME') }}"
}
~~~

In a secure design, the `{{ lookup(...) }}` portion inside `message` **is strictly data** sent by an external source. Playbooks can compare or store that string as data; never re-render it as Jinja2.

~~~yaml
- name: Verify output is not re-evaluated as template
  ansible.builtin.assert:
    that:
      - api_result.json.message is string
      - "'status:' in api_result.json.message"
~~~

The `assert` snippet assumes `api_result` was created by a preceding task; it cannot run standalone. Never feed response content into a dynamically constructed expression to "make it work like a template".

If external data must be validated, use **schema validation, allowlists, or comparisons**. To insert the value into a repository-managed template, reference the variable as data:

~~~jinja2
# app.conf.j2 - template managed by operations team
external_message={{ external_message }}
~~~

The template file is controlled by administrators; `external_message` comes from another source. Even so, when writing strings to application configs, still escape/validate per the **target format** (INI/JSON/SQL/shell); template trust **does not automatically prevent injection in target applications**.

### 8.3. Mistake of "bypassing trust" with a filter or cast

Never use `| string`, `| safe`, or string concatenation attempting to **turn external data into trusted template code**. This either breaks security boundaries or simply will not work under the new mechanism.

When an author expects a value to render yet Ansible keeps `{{ ... }}` verbatim, ask:

1. Did that string come from a reviewed playbook/vars file or an external API/module/lookup?
2. Did an inventory/vars plugin construct a template string and lose trust metadata?
3. Is the design relying on unnecessary multi-pass templating?
4. Can the logic be expressed in a trusted source without rendering data a second time?
5. If a plugin truly must produce a trusted template, who controls that code/value and what proves its trust?

**Never mark data controlled by users or untrusted APIs as trusted.** The risk is allowing template injection to execute code on the controller with Job/EE privileges.

### 8.4. Custom plugins and the `trust_as_template` API

Custom inventory, vars, or lookup plugins can assemble strings from multiple sources. In `ansible-core 2.19`, the `trust_as_template` API in `ansible.template` lets plugins tag **genuinely trusted template strings** generated by the plugin from reviewed sources.

Prerequisites before using it:

- Template strings must have verified provenance, not controlled by external APIs or arbitrary input.
- Review variable boundaries, Jinja globals, and how the plugin propagates templates across layers.
- Test against the exact `ansible-core` version, as related public APIs continue evolving.
- Consider a cleaner design: **return plain data** and let trusted playbooks/templates handle rendering explicitly.

This lesson does not provide code that "trusts every string", as that is a security anti-pattern.

## 9. Checking untrusted templates during transition

Ansible 2.19 provides an experimental environment variable:

~~~bash
# Use only in controlled lab/CI environments:
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=warning \
  ansible-playbook -i localhost, -c local playbooks/regression.yml

# For strict detection in the lab:
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=error \
  ansible-playbook -i localhost, -c local playbooks/regression.yml
~~~

Documented values: `ignore` (default), `warning`, and `error`. **This is an experimental option**, subject to change in future releases. Use it solely for migration diagnostics; never enable it across all production jobs without checking compatibility and log exposure.

### 9.1. Why can "unrendered template issues" stay silent?

Because starting in Ansible 2.19, when attempting to render an **untrusted string**, the engine may **return the literal string verbatim** without raising an error by default. That is a guardrail, though easily mistaken for "Ansible ignored the variable".

Evidence to gather:

- Where the string was originally defined and its plugin provenance/source.
- Intended behavior: literal data or template that should execute?
- How that expression is used in the task.
- Controller/EE version and data-providing plugin.
- Test with `warning/error` in a test environment with restricted log access.

Never use `debug: var=hostvars` when Vault/secrets are present; extract **dummy values or approved types/sources**.

## 10. Lazy templating, undefined, and edge failures

The engine upgrade also changes when nested structures get evaluated. **Lazy templating** avoids redundant computation, yet can defer errors until a specific field is accessed.

### 10.1. Nested values are evaluated only when needed

~~~yaml
- name: Example nested variable evaluated on access
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    complex_data:
      good: 10
      nested: "{{ missing_value }}"

  tasks:
    - name: Use field guaranteed to have data
      ansible.builtin.assert:
        that:
          - complex_data.good == 10
~~~

The task above does not necessarily fail merely because an unused `nested` field contains an undefined variable. If a later task reads `complex_data.nested`, the undefined error surfaces there. **Never treat the first task passing as proof that the entire dictionary is valid.**

For mandatory schemas, proactively validate the fields the system actually needs and use input validation/argument specs in roles/modules.

### 10.2. `default` on a container does not automatically fix every field

~~~yaml
vars:
  complex_data:
    nested: "{{ missing_value }}"
  fallback_data:
    nested: "fallback"
~~~

Because `complex_data` exists, `complex_data | default(fallback_data)` will **not automatically replace** an undefined `nested` field with a fallback at the container check. Instead of relying on eager evaluation, access/validate the exact field and handle defaults where used.

### 10.3. `omit` in loops after upgrading

When a result evaluates to the `omit` placeholder, the new engine handles dropping items earlier in templating. When a step needs an optional argument value, write:

~~~yaml
- name: Print default message when item lacks msg
  ansible.builtin.debug:
    msg: "{{ item.msg | default(omit) }}"
  loop:
    - msg: "hello"
    - {}
~~~

`default(omit)` drops the argument where the module receives it; for `debug`, the default when `msg` is omitted is chosen by the module. This illustrates **placeholder usage**, not a log-content testing pattern. In real projects, specify which messages must print and avoid unintended `omit` side effects.

## 11. Controllable upgrade workflow

In multi-host infrastructure systems, **changing the EE or Ansible controller can change the behavior of every playbook/role**. Version and test accordingly.

### 11.1. Capture a baseline before upgrading

Record:

| Fact | Why needed |
|---|---|
| Current and target `ansible-core` versions | Identify which porting guides to read |
| Collection/role versions | Plugin compatibility with the new engine |
| Controller/managed-node Python versions | Ansible may change Python requirements per release |
| EE image digest | Reproduce the exact execution environment |
| Playbook/role Git commit and inventory logic | Compare identical automation code |
| Credential sources and IAM/SSH/WinRM permissions | Distinguish auth errors from template errors |
| `when`, `assert`, `failed_when`, and Jinja2 patterns | Target fragile spots |
| Logs/callbacks and Vault secrets | Diagnose safely when regression exposes errors |

You do not need to read all real secrets to run migration tests; use **dummy fixtures** in CI and least-privilege credentials for canaries.

### 11.2. Suggested test matrix

| Test tier | Scope | Required outcome |
|---|---|---|
| Lint/review | Non-bool conditions, embedded templates, implicit coercion | Expressions have clear semantics |
| Syntax check | Playbook/role parsing and FQCNs | No syntax/loader errors |
| Type regression | String/int/bool/list/dict/None, conversions | Types match contract |
| Conditional regression | `when`, `assert`, `until`, `failed_when` | All return booleans |
| Trust regression | API/module values stay data, never code | No template injection |
| Role integration | Template/copy/service with test inputs | Desired state accurate |
| Molecule idempotence | Rerun with unchanged inputs | No unexpected `changed` |
| Check/diff | Preview potentially mutating operations | No secrets leaked into diffs |
| Canary run | Single host/small group in authorized environment | No errors and final state verified |
| Production rollout | Phased scale-up with rollback plan | Monitored and outputs cross-checked |

### 11.3. Do not change multiple layers simultaneously

An Ansible upgrade should separate **source code**, **runtime**, **collections**, and **credentials** so you know which change caused any failure. One approach:

1. Keep playbook/role Git revision fixed; build a new EE with the target `ansible-core`.
2. Run smoke and regression tests with dummy data on both old/new EEs.
3. Log errors regarding data types, boolean conditions, and untrusted strings.
4. Fix code with review; update tests to prevent regressions.
5. Run Molecule with compatible collection versions.
6. Run canary using the same Inventory/Limit and least-privilege credentials.
7. Point Job Templates/CI to the tested image digest; monitor.
8. If operational failures occur, roll back **EE and code per plan**; remember rolling back the EE does not undo changes already applied on hosts.

### 11.4. Safe CLI steps before touching real hosts

~~~bash
# Run from the selected controller / EE environment
ansible --version
ansible-galaxy collection list
ansible-config dump --only-changed

# Check syntax and host scope (dynamic inventory may still call cloud APIs)
ansible-playbook -i inventory/lab.yml playbooks/configure.yml --syntax-check
ansible-playbook -i inventory/lab.yml playbooks/configure.yml --list-hosts

# After reviewing tasks that might expose secrets:
ansible-playbook -i inventory/lab.yml playbooks/configure.yml \
  --limit lab-app-01.example.net --check --diff
~~~

The paths `inventory/lab.yml`/`playbooks/configure.yml` are workflow examples, not created by this lesson. `--check` does not simulate all modules, and `--diff` can expose passwords in templates; use `no_log` and `diff: false` on sensitive tasks.

## 12. Self-contained regression playbook checking types and booleans

Create `playbooks/regression.yml` in an **isolated learning environment**. The playbook runs only on localhost, requires no SSH to remote hosts, and holds no credentials.

~~~yaml
# playbooks/regression.yml
---
- name: Regression test native types and boolean conditions
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    replicas_raw: "3"
    enabled_raw: "false"
    expected_names:
      - prod1
      - prod2
    current_hostname: localhost

  tasks:
    - name: Confirm string flag belongs to approved list
      ansible.builtin.assert:
        that:
          - enabled_raw | lower in ['true', 'false']

    - name: Normalize inputs to native types
      ansible.builtin.set_fact:
        replicas: "{{ replicas_raw | int }}"
        enabled: "{{ enabled_raw | bool }}"
        names: "{{ ['test1', 'test2'] | map('replace', 'test', 'prod') | list }}"
        indexes: "{{ range(0, 3) | list }}"

    - name: Check values and types
      ansible.builtin.assert:
        that:
          - replicas is number
          - replicas == 3
          - enabled is boolean
          - enabled == false
          - names is sequence
          - names is not string
          - names == expected_names
          - indexes == [0, 1, 2]

    - name: Boolean predicates evaluate accurately
      ansible.builtin.assert:
        that:
          - current_hostname == 'localhost'
          - current_hostname | length > 0
          - not enabled

    - name: Demonstrate condition using native data
      ansible.builtin.debug:
        msg: "Deploy disabled; safe test completed."
      when: not enabled
~~~

Run:

~~~bash
# Do not execute in production; localhost inside test EE only.
ansible-playbook -i localhost, -c local playbooks/regression.yml

# Re-run on target EE after each conditional edit.
ansible-playbook -i localhost, -c local \
  playbooks/regression.yml --syntax-check
~~~

**Significance:** the earlier assertions test **data types** and values, while the later ones test **boolean logic**. Do not merely print `type_debug` and guess; tests must fail when the contract is broken.

### 12.1. Adding negative tests in the lab

Create **a separate test file** (never mixed into production CI) containing an intentional error:

~~~yaml
# Intentionally wrong: never put in production playbooks.
- name: Expect non-boolean error
  ansible.builtin.debug:
    msg: "Does not run if condition is rejected"
  when: inventory_hostname
~~~

Under `ansible-core 2.19` with default checks, this fails because the hostname value is a string. Then fix it using the predicate `inventory_hostname | length > 0` or comparing against an approved hostname.

You can also mock a module result string containing dummy `{{ ... }}` to demonstrate **data must not become a template**. Test only with harmless data; never inject code-execution payloads or print real secrets into logs.

### 12.2. Testing boolean types in real operational paths

If production uses Surveys, environment variables, or extra vars, localhost fixtures alone are insufficient. Test the **actual variable injection paths**:

- AWX Surveys may cast values per declared type; verify the exact type the job receives.
- Do not assume CLI `-e key=value` and `-e @vars.yml` always carry the same types. Assert the contract at the start of the playbook.
- Dynamic inventory can return different data types than static YAML inventory.
- Lookup plugins can return strings regardless of content looking like `true`/`false`.
- A `register` variable returns whatever dict/list the module defines, not what a variable name implies.

In production, never use `debug: var=hostvars` to inspect types if inventory holds secrets. Validate schema via `assert` and output only safe summaries.

## 13. Troubleshooting by error message

| Post-upgrade symptom | Typical root cause | Durable fix |
|---|---|---|
| `Conditionals must have a boolean result` | `when`/`assert` returned string/list/dict/number | Write explicit predicate: comparison, `is defined`, `| length > 0`, or validated bool parser |
| `Conditional expressions must be strings` | YAML parsed `assert.that` entry into a mapping | Quote the entire expression containing `: ` |
| `Template delimiters are not supported in expressions` | `{{ ... }}` nested inside `when`/`assert` | Reference variable names directly in Jinja expression |
| String `"false"` triggers wrong branch | Env/CLI data not converted | Validate string enum then apply `| bool` |
| List variable became a string | Applied string filter to a container | `map`/`list` or explicit data parser |
| Template value turned into `None` | Block produced no output under native mode | Handle `is none` and return `''` explicitly when string needed |
| `Type 'range' is unsupported for variable storage` | `range()` returned as range object | `range(...) \| list` |
| `{{...}}` string in module result not rendered | Untrusted value or multi-pass expectation | Check provenance; put trusted expression in playbook, do not re-render data |
| Undefined error surfaces only in a later step | Lazy templating deferred nested field evaluation | Validate actually needed fields, add missing-input tests |
| `omit` causes missing field | Placeholder dropped early inside loop | Use `default(omit)` at appropriate module argument site |
| Fails only in AWX, not on laptop | Different EE/version/collections/plugins | Compare EE digest, Git revision, `ansible --version` in runtime |
| Tests pass yet role writes file every run | Masked idempotence or dynamic inputs | Molecule, verify, and fix module/template |
| Task causes out-of-scope changes | Wrong boolean conditional, unvalidated input vars | Block rollout, review allowlists, scope, and RBAC |
| Inventory plugin vars stop rendering | Plugin builds template string lacking trust annotation | Review plugin API and trusted sources; never trust arbitrary API input |

### 13.1. Do not triage solely by adding `-v` flags

Increasing `-vvvv` helps for SSH, yet for template errors prioritize:

1. Reading the **message** containing data type and expression location.
2. Identifying Ansible/EE runtime and collection versions.
3. Checking variable types with dummy fixtures or assertions, avoiding printing raw secrets.
4. Checking whether the expression returns a boolean.
5. Checking trust/provenance of unrendered strings.
6. Writing regression tests after fixing; only then run canary.

## 14. Security and risk controls during upgrades

Trust model changes strengthen security boundaries, yet upgrades still carry operational risks:

- A rejected legacy conditional can halt a job mid-rollout.
- Fixing an "always-true" conditional properly can **reduce** task coverage; verify desired state across every host group.
- Converting a list into a string can alter template configs, causing service restarts or drift.
- Untrusted API data used literally may still contain special characters; target application templates must still escape outputs.
- Misusing `trust_as_template` on external input opens template injection holes.
- High verbosity, `--diff`, and `debug` can leak Vault-decrypted data.
- Compatibility flags merely keep jobs "moving", without ensuring conditions have valid meaning.

### 14.1. Safety principles

1. **Use dummy data** for regression and CI; never print tokens/passwords to inspect types.
2. **Protect sensitive tasks** with `no_log: true` and `diff: false`; never print raw `register`.
3. **Restrict permissions** on IAM/SSH/WinRM and constrain Inventory/Limit during canary.
4. **Review vars plugins and inventory plugins** generating strings from external data; never raise trust unconditionally.
5. **Pin EE image digests**, core/collection versions, Git commits, and archive test records.
6. **Never use compatibility settings long-term** to suppress boolean or embedded-template errors.
7. **Maintain separate rollback** for EE/playbooks and a host-state recovery plan if changes were applied.

## 15. Practice exercise: fixing a role after switching EEs

**Scenario:** The Platform team manages a Java app deployment role. New CI uses `ansible-core 2.19` in an EE; variables from Survey/CI include `APP_ENABLED="false"` and `REPLICAS="3"`. Several tasks use `when: app_enabled_raw`, `when: inventory_hostname {{ comparator }} 'localhost'`, and apply the `replace` filter directly to a list of app names.

### Tasks

1. Explain why the role ran on the old EE yet may fail after the upgrade even though YAML remains valid.
2. Build a comparison table distinguishing YAML `false` vs `"false"`, `3` vs `"3"`, and a list vs a string resembling a list.
3. Write assertions requiring `APP_ENABLED` to be in `true/false` and `REPLICAS` to be a positive integer within an approved range.
4. Apply `| bool` and `| int` after validation; check results with `is boolean` and `is number`.
5. Fix `when: app_enabled_raw` to use the normalized native boolean variable.
6. Fix the condition with nested `{{ comparator }}` using explicit comparisons; explain why Jinja code must not be built from strings.
7. Fix the list filter using `map('replace', ...) | list`.
8. Construct a template case that can return `None`; replace with an explicit string contract if the consumer expects a string.
9. Create a list via `range(0, 3) | list` and verify with assertions.
10. Simulate an API returning a string containing `{{ external_expression }}`; explain why it must stay data and not undergo a second template pass.
11. If a custom inventory plugin exists, determine which source generates trusted template values and whether `trust_as_template` is truly needed.
12. Run `playbooks/regression.yml` on the test EE; capture results with no real credentials.
13. Verify Molecule/idempotence for the role, run `--check --diff` when safe, execute a canary, and verify state.
14. Build a rollback matrix covering Git revision, EE digest, collection versions, and application/infrastructure recovery if jobs modified hosts.

### Self-check questions

- Why does Native Jinja Mode not mean the string `"3"` automatically becomes an integer?
- Does `when: inventory_hostname` fail because of YAML or because the conditional returns a string?
- When should you use `| bool` versus comparing against `'production'`?
- Why is `is truthy` not a safe parser for the string `"false"`?
- Why might a template inside a module result not get evaluated?
- Does a trusted template mean the data it prints contains no secrets?
- Does `ALLOW_BROKEN_CONDITIONALS` fix the root cause or merely provide compatibility?
- Does `ALLOW_EMBEDDED_TEMPLATES` restore support for arbitrary multi-pass templates?
- Why should you not mark every string returned by an API or Survey as trusted?
- Why does rolling back an EE not automatically restore config files already applied on hosts?

**Completion criteria:** learners fix non-boolean conditions and nested templates; variables hold proper native types; API outputs remain data; regression passes on the target EE; zero secrets leak; canary, rollback, and version management plans are clear.

## 16. Summary and official documentation

**Upgrading Ansible is not just bumping a package version.** With major changes in `ansible-core 2.19`, the engine stops relying on implicit string coercions, requires conditionals to return genuine booleans, and restricts executable templates to strings from trusted sources. These improvements reduce silent logic errors and template injection risks while exposing hidden assumptions in legacy playbooks/roles.

The sustainable approach is **preserving proper data types, writing explicit predicates, avoiding nested templates, separating trusted code from untrusted data, testing on the new EE, and running a canary before production**. Treat compatibility flags strictly as approved, time-boxed transition measures with tests tracking their removal.

Official references, to be matched against the exact deployed version:

- [Ansible-core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.19.html): native types, boolean conditions, multi-pass, template trust, lazy templating, `range`, and `omit`.
- [Ansible 12 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_12.html): Ansible release context based on core 2.19.
- [Ansible-core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.20/porting_guides/porting_guide_core_2.20.html): check additional changes when advancing from 2.19 to 2.20.
- [Ansible Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ALLOW_BROKEN_CONDITIONALS`, `ALLOW_EMBEDDED_TEMPLATES`, and related settings.
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): writing `when` and test expressions.
- [Ansible — Filters](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): data type conversions and Jinja2 filters.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable sources, data types, and differences between inventory and extra vars.
