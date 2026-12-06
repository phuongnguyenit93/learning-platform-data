# Reviewing templating changes from ansible-core 2.19

**ansible-core 2.19** profoundly changes Ansible's Jinja2 evaluation engine and variable data model. This is not simply a package version bump: expressions once accepted by older versions despite type mismatches, templates rendered multiple times, or values subject to implicit type conversion may **raise errors or return different types** after upgrading. Conversely, catching errors early and separating trusted strings from external data improves security, diagnostics, and performance.

This lesson belongs to the **Upgrades** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Its content connects directly to inventory, playbooks, roles, collections, filters, Jinja2, Vault, pre-run change checking, and multi-host operations. The goal is to **systematically audit fragile spots when moving from ansible-core 2.18 to 2.19**, fix them while preserving business intent, and design test gates before deployment.

The primary reference is the [Ansible-core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/porting_guide_core_2.19.html). Read it alongside the changelog of the exact **2.19.x** patch release your organization plans to install. Examples in this lesson are educational samples; they are not test execution reports on real infrastructure.

After this lesson, you should be able to:

1. Identify **conditionals not returning boolean**, **multi-pass templating** syntax, and type errors under **native Jinja**.
2. Understand **Data Tagging** and the new **template trust** model without trying to bypass security controls.
3. Fix cases involving **range**, **None**, **undefined**, **default**, **omit**, and *lazy templating*.
4. Audit custom **filter/lookup/inventory/vars plugins**, not just playbook files.
5. Compare before/after outputs in an isolated environment, retain evidence, and define approval criteria for production upgrades.

## 1. Scope of changes and why thorough inspection is required

Before 2.19, the templating engine had many legacy behaviors: values were occasionally coerced to strings and re-parsed as literals, nested variable structures were deeply rendered immediately upon access, and conditionals accepted truthy values rather than true booleans. Those behaviors could mask bugs in playbooks.

Starting in 2.19, notable changes include:

| Area | Difference | Upgrade risk |
| --- | --- | --- |
| **Conditionals** | Requires boolean results; stops accepting mistyped truthy values by default | **when**, **assert**, **failed_when**, **until** using strings/lists/dicts instead of comparison expressions |
| **Template trust** | Only strings from trusted sources may be evaluated as templates | Dynamic inventory/vars/lookup plugins generating Jinja strings may stop rendering |
| **Multi-pass** | No longer supports re-rendering Jinja syntax inside an already constructed string | String-built conditions and dynamic operator injection can fail |
| **Native Jinja** | Always uses native mode, improving type preservation and removing the final literal-eval pass | Lists coerced to strings, `None` values, unexpected data types |
| **Lazy templating** | Evaluates nested items on demand, caching within a template operation | Filters/tests on containers holding undefined items behave differently |
| **`range`** | Returns a range object; must convert explicitly to list when used as a list | Errors about being unable to store type `range` |
| **`omit` in loops** | Placeholder does not propagate from loop items into tasks as before | Item attribute missing and task reports undefined |
| **Error messages** | Includes source locations/variable provenance and better undefined detection | Broken logic previously ignored now causes jobs to FAIL |
| **Internal plugins/modules** | Changes in tagged data, custom types, errors, and JSON returns | Custom plugins need API/type-handling updates |

Not every playbook needs edits. Many existing templates, vars files, and modules remain compatible. Therefore, **do not refactor everything wholesale just because the version changed**; locate affected behaviors and verify them with real tests.

### Two layers to distinguish

**Code validity** differs from **post-application correctness**:

- **Syntax check** can catch unparseable YAML/playbooks/modules, yet cannot guarantee all runtime-only conditionals/lookups/templates are checked.
- **Runtime tests** are needed for templates using host vars, Vault, facts, external plugins, and branch-specific tasks.
- **Business post-checks** confirm rendered configuration files, service health, and received data are genuinely right.

## 2. Execution boundaries and where changes take effect

Templating and filters/lookups are generally processed **on the control node or Execution Environment**. Thus, upgrading `ansible-core` inside a runner can cause remote hosts whose OS never changed to receive differently rendered configurations.

~~~mermaid
flowchart LR
    A[Git: playbooks, roles, vars, templates] --> B[Controller / EE using ansible-core 2.19]
    C[Inventory and plugin data] --> B
    D[Vault / secret sources] --> B
    B --> E[Jinja expressions + Data Tagging]
    E --> F[Modules and task arguments]
    F --> G[Managed hosts / Network / Cloud API]
    G --> H[Config and state post-checks]
~~~

For example, an **app.conf.j2** file may use the exact same role and inventory as before, yet the **data type returned by Jinja** differs, yielding a different application port, upstream list, or JSON value. When the controller runs inside an EE container, test the new image itself rather than only Ansible installed on a laptop.

Lock down at minimum: **Git commit**, **ansible-core patch version**, **Python**, **Jinja2**, **collections**, **EE image digest**, **inventory revision**, and environment/credential sources. If multiple factors change simultaneously, pinpointing failures becomes difficult.

## 3. Conditionals in 2.19: results must be boolean

Ansible 2.19 detects conditionals yielding non-boolean results and fails by default. In older releases, values such as non-empty strings or non-empty dicts were treated as **truthy**, sometimes hiding logic bugs.

### 3.1. Truthy strings are no longer valid conditions

**Avoid:**

~~~yaml
---
- name: Example mistyped conditional
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Conditional based on hostname string
      ansible.builtin.debug:
        msg: Hostname exists
      when: inventory_hostname
~~~

**Use an explicit boolean:**

~~~yaml
- name: Check hostname is non-empty
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined
      - inventory_hostname | length > 0
~~~

The expression **inventory_hostname | length > 0** returns a boolean. For string variables in **when**, write a comparison or test returning a boolean instead of relying on a string evaluating as true.

### 3.2. Part of an expression wrapped in quotes

**Unintended logic:**

~~~yaml
- name: Condition with a string branch that is always truthy
  ansible.builtin.assert:
    that:
      - "inventory_hostname is defined and 'inventory_hostname | length > 0'"
~~~

The portion after **and** is a string literal, not a length check. Fix:

~~~yaml
- name: Proper comparison condition
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined and inventory_hostname | length > 0
~~~

### 3.3. YAML parsing can turn an expression into a dict

In YAML, a colon followed by a space can be interpreted as a mapping, causing **assert.that** to receive an object instead of an expression string.

**Error-prone:**

~~~yaml
- name: Check a message containing a colon
  ansible.builtin.assert:
    that:
      - result.msg == "key: value"
~~~

**Safer:**

~~~yaml
- name: Preserve entire expression as a YAML string
  ansible.builtin.assert:
    that:
      - 'result.msg == "key: value"'
~~~

When a conditional contains special YAML characters, quote the entire expression; do not confuse quotes inside the expression with YAML quotes.

### 3.4. Stray commas or operator precedence

For example, **1 == 2,** is not a valid Ansible boolean expression. Some syntax mistakes were previously masked as truthy values. Likewise, **~** string concatenation has different precedence from the **is** test:

~~~yaml
# Easily produces an unintended expression
- ansible.builtin.assert:
    that:
      - inventory_hostname is contains "local" ~ "host"
~~~

Use explicit parentheses if you want to concatenate strings before testing:

~~~yaml
- ansible.builtin.assert:
    that:
      - inventory_hostname is contains("local" ~ "host")
~~~

**Upgrade rule:** for every important conditional, be ready to answer *does the final expression have boolean type?* and *does it match the intended check?*. Do not blindly slap on **| bool** to appease 2.19; coercion can mask malformed data schemas.

## 4. No more multi-pass templating for dynamic expressions

Previously, some content relied on rendering a string with Jinja and then **re-evaluating it as an expression**. That pattern is unsafe if strings are controlled by external sources, since Jinja expressions can execute code on the controller.

### 4.1. Do not embed {{ }} inside conditional expressions

**Invalid:**

~~~yaml
- name: Nested template expression
  ansible.builtin.assert:
    that:
      - "1 + {{ value }} == 2"
  vars:
    value: 1
~~~

**Correct:**

~~~yaml
- name: Reference variable directly in expression
  ansible.builtin.assert:
    that:
      - 1 + value == 2
  vars:
    value: 1
~~~

In **when/that/failed_when/until**, use Jinja expression syntax directly without wrapping variables in **{{ }}**. In strings meant to be rendered such as **msg**, **dest**, or template files, **{{ }}** works normally.

### 4.2. Do not build conditional operators from a string

**Avoid:**

~~~yaml
- name: Concatenate operator dynamically to decide PASS
  ansible.builtin.assert:
    that:
      - "inventory_hostname {{ comparison }} 'localhost'"
  vars:
    comparison: "=="
~~~

Expressions should be playbook-defined code, not source code built dynamically from strings. If you want to choose comparison modes via metadata, **declare the allowed cases explicitly**:

~~~yaml
- name: Support only two approved modes
  ansible.builtin.assert:
    that:
      - comparison_mode in ['exact', 'prefix']
      - >-
        (comparison_mode == 'exact' and inventory_hostname == expected_name)
        or
        (comparison_mode == 'prefix' and inventory_hostname is match('^' ~ expected_prefix))
  vars:
    comparison_mode: exact
    expected_name: localhost
    expected_prefix: local
~~~

Note that **expected_prefix** in the example must be a controlled pattern; if an external value is concatenated into a regex, validate/escape it properly. If you only need to check a string prefix, safe string operations can be used instead of building a regex.

**There is no safe "re-enable multi-pass evaluation" option for untrusted data.** The durable fix is separating **data** from **expression syntax**.

## 5. Data Tagging and the new template trust model

A major security-oriented change in 2.19 is **inverting the template trust model**:

- **Before 2.19:** most strings were treated by default as renderable Jinja templates, except strings wrapped as **unsafe** from untrusted sources.
- **From 2.19:** only strings **tagged as coming from a trusted source** are treated as templates to render; external strings without a trust tag are handled as data.
- Untrusted data **can still be referenced inside a trusted template**. What is blocked is turning the untrusted string itself into Jinja source code and executing it.

This distinction matters because a string returned from an API, module, or inventory plugin may contain characters resembling Jinja expressions. It **must not become executable code** simply because another variable references it.

### Conceptual example

Imagine a module reads a description field from an API with text value:

~~~text
Hello {{ inventory_hostname }}
~~~

If the description comes from an untrusted external source, do not design the playbook expecting **the line above to be re-rendered** into the hostname. Treat it as **text data** that can be displayed or written per policy. To build a greeting containing the hostname, put Jinja syntax inside a template you review:

~~~jinja2
Hello {{ inventory_hostname }}
~~~

Do not "fix" this by building a custom mechanism to arbitrarily render strings returned from APIs; doing so breaks the trust boundary 2.19 actively protects.

### Sources usually marked trusted

According to the Porting Guide, most template strings coming from **playbooks, roles, variable files, and most built-in inventory plugins** are handled to maintain compatibility. This **does not mean every file/variable is safe** if untrusted actors have write access to the repository.

**Template trust tags are an engine mechanism**, while Git reviews, repository permissions, Vault, and runner privilege limits remain mandatory.

### When investigating unrendered strings

The 2.19 docs describe an experimental environment variable:

~~~bash
# Enable only during investigation/lab, not a long-term production solution
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=warning \
  ansible-playbook -i inventories/lab/hosts.yml site.yml
~~~

Documented values include **ignore** (default: use as raw string), **warning**, and **error**. Ansible explicitly marks this option as **experimental and subject to change**; use it to locate untrusted string sources rather than to grant them trust.

**Proper boundary:** redesign the template or data source; do not apply trust indiscriminately to restore execution of untrusted strings.

## 6. Native Jinja mode is the only mode: keep data types explicit

Before 2.19, Ansible had two templating modes related to native/string output; some string results were also re-parsed as Python literals. From 2.19, **native Jinja mode is always used** and the **final literal evaluation pass is removed**. The old config option to select native mode is deprecated and has no effect.

Practical consequence: a **list** remains a list when filter pipelines process items by type, while a filter producing a **string representation of a list** is not silently turned back into a list.

### 6.1. Mistake: applying replace directly to a list

**Type-error prone:**

~~~yaml
- name: Use string filter replace on an entire list
  ansible.builtin.debug:
    msg: "{{ ['test1', 'test2'] | replace('test', 'prod') }}"
~~~

**replace** operates on strings; when given a list, it can produce a string representation of the list. The output looks like **['prod1', 'prod2']**, yet its **actual type is string**, not list.

**Fix:**

~~~yaml
- name: Apply replace to each item
  ansible.builtin.debug:
    msg: >-
      {{
        ['test1', 'test2']
        | map('replace', 'test', 'prod')
        | list
      }}
~~~

The result has type list containing **prod1** and **prod2**. Adding **| list** makes it explicit that the final value is a materialized list, suitable for passing to modules expecting a list.

### 6.2. Do not rely on strings that "look like JSON/lists"

If you receive a JSON string from an API/file and want a list/dict, **parse explicitly**:

~~~yaml
- name: Convert JSON string to structure
  ansible.builtin.set_fact:
    parsed_items: "{{ json_payload | from_json }}"
~~~

In the example, **json_payload** must have a verified source and schema, and size limits before parsing if data can be large. Do not rely on old behavior that automatically interpreted a string like **[1, 2]** as a list.

When converting to a string for writing files or HTTP bodies, use **to_json**, **to_yaml**, **string**, or an appropriate rendering mechanism with an explicit format.

### 6.3. Assert data types, not just displayed values

~~~yaml
- name: Enforce output schema
  ansible.builtin.assert:
    that:
      - service_ports is sequence
      - service_ports is not string
      - service_ports | length == 2
      - service_ports[0] is integer
~~~

Debug output looking like **[8080, 8443]** does not prove a variable is a list; use **assert/tests** to uphold contracts with modules and templates.

## 7. Distinguish `None` from empty strings

In earlier versions, some templates returning **None** silently became an **empty string**. Starting in 2.19, final values can preserve **None**. This affects module inputs, **is none** tests, file writes, and variables used in conditionals.

Example template without an else branch:

~~~yaml
- name: Expression that may return None
  ansible.builtin.set_fact:
    display_text: |-
      {% if feature_enabled %}enabled{% endif %}
  vars:
    feature_enabled: false
~~~

If the design requires **display_text** to always be a string, return a default **explicitly**:

~~~yaml
- name: Always return text when a string is required
  ansible.builtin.set_fact:
    display_text: |-
      {% if feature_enabled %}enabled{% else %}{{ "" }}{% endif %}
  vars:
    feature_enabled: false
~~~

If business logic accepts **None**, test for it explicitly instead of forcing coercion to **""**:

~~~yaml
- name: Example defining nullable fallback
  ansible.builtin.set_fact:
    output_text: "{{ maybe_text if maybe_text is not none else '' }}"
~~~

The pattern above assumes **maybe_text** is defined. If the variable might also be undefined, define a separate policy using **is defined** and **default**.

**Patch-level detail:** the Porting Guide specifically notes that **from ansible-core 2.19.1**, module options of type **string** accept **None** and convert it to an empty string. Thus, behavior in 2.19.0 and later patches can differ. Still, **do not rely on implicit coercion** when business logic needs to distinguish a missing value from an empty string.

## 8. `range()` returns a range object: convert to list when needed

Jinja's **range()** previously yielded context/native-mode dependent results. From 2.19, it stays a **range object**, and a standalone **range** value is not a supported type for storing as a final result variable.

**May error where a list is expected:**

~~~yaml
- name: Loop with unconverted range
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ range(0, 3) }}"
~~~

**Convert explicitly:**

~~~yaml
- name: Loop over a three-element list
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ range(0, 3) | list }}"
~~~

For **range** nested inside lists, also decide whether you want **list data** or a string representation:

~~~yaml
- name: Convert each range into a list
  ansible.builtin.debug:
    msg: "{{ [range(0, 2), range(7, 10)] | map('list') | list }}"
~~~

Avoid creating huge ranges and piping to **| list** in a variable just to count elements; materialization can consume substantial RAM. If a real list is needed, bound element counts and check size before expanding.

## 9. Lazy templating: evaluate only accessed elements

2.19 defers many resolution/recursive templating steps until a value is actually used. Intermediate results can be cached within **a single template operation**, reducing repeated rendering of large structures.

Example:

~~~yaml
- name: Check nested variable with undefined value
  ansible.builtin.assert:
    that:
      - complex_var is defined
      - complex_var.nested is undefined
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
~~~

With lazy templating, the container **complex_var** may be considered defined even when **nested** inside it cannot resolve. When **complex_var.nested** itself is accessed, the error/undefined surfaces.

### 9.1. `default` on container differs from `default` on field

~~~yaml
- name: Illustrate difference in evaluation timing
  ansible.builtin.assert:
    that:
      - complex_var is defined
      - (complex_var | default(fallback)).nested is undefined
      - complex_var.nested is undefined
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
    fallback:
      nested: safe
~~~

**default(fallback)** at the **complex_var** level has no reason to apply because the container object exists. To provide a fallback for the nested field itself, place the logic at the **field level** and handle undefined properly:

~~~yaml
- name: Provide fallback for nested field
  ansible.builtin.set_fact:
    effective_nested: "{{ complex_var.nested | default('safe') }}"
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
~~~

Using per-field defaults can clarify logic, yet **do not silently mask errors** if `missing_reference` should be mandatory. In that case use **assert/mandatory** to stop the play rather than silently falling back.

### 9.2. Optimization does not mean bugs disappeared

Lazy evaluation can prevent errors in **unused** data branches from appearing, or make them surface **later** when a plugin accesses deeply. Therefore, during upgrades:

- Check the fields actually needed, not just container **is defined**.
- Enforce mandatory variables with **assert**.
- Add tests for optional branches and branches containing undefined values.
- For large `hostvars`, do not serialize all variables just to "check" them — doing so can force evaluation of lots of data and risk exposing secrets.

## 10. `omit` in loops no longer leaks placeholders as before

Ansible uses the **omit** placeholder to omit an optional parameter completely. In 2.19, values resolving to **omit** inside a loop item can be dropped as the item is templated, instead of "leaking" through to the task's templating step.

**Old error-prone pattern:**

~~~yaml
- name: Item with an omitted field
  ansible.builtin.debug:
    msg: "{{ item.msg }}"
  loop:
    - msg: "{{ omit }}"
~~~

**More compatible pattern:**

~~~yaml
- name: Turn undefined into omit at the task argument site
  ansible.builtin.debug:
    msg: "{{ item.msg | default(omit) }}"
  loop:
    - msg: "{{ omit }}"
~~~

The simple debug example demonstrates the mechanism; in practice **default(omit)** is used on **optional module parameters**. When a key may be missing from a loop item, write **item.key | default(omit)** right where the module parameter is passed.

**Do not use omit to skip a mandatory security check.** If a file owner, IAM policy, or host scope must be specified, a missing key should FAIL the task via assert beforehand rather than silently omitting the field.

## 11. Undefined detected more strictly in filters and tests

Some legacy Jinja filters/tests handled undefined values in ways that accidentally hid bugs. In 2.19, invalid references into module result attributes are more likely to be caught.

For example, **stat** returns status attributes under **result.stat**:

**Wrong:**

~~~yaml
- name: Check stat with nonexistent path
  ansible.builtin.stat:
    path: /does-not-exist
  register: file_result
  failed_when: file_result.exists is false
~~~

**Fix:**

~~~yaml
- name: Check exact stat result schema
  ansible.builtin.stat:
    path: /does-not-exist
  register: file_result
  failed_when: file_result.stat.exists is false
~~~

In this example **failed_when** causes the task to FAIL if the path is absent, illustrating the check's intent. In practice, a separate **assert** task can be clearer:

~~~yaml
- name: Require file to exist
  ansible.builtin.assert:
    that:
      - file_result.stat.exists
~~~

A schema bug like **file_result.exists** could have been masked when passing through **is false** in older releases; it is no longer treated as a valid false value. **Read module return values documentation** rather than slapping on **| default(false)** just to make the error disappear.

### Handling fallbacks meaningfully

- **is defined**: does the variable/field exist?
- **is undefined**: is the variable/field absent?
- **is none**: does it exist with a value of None?
- **| default(...)**: fallback for undefined; when handling false/empty values, explicitly choose the filter's semantics.
- **assert**: expresses a mandatory business condition that must pass.

If a required field from an API/module is missing, **failing explicitly** is usually safer than returning an empty fallback and continuing production configuration.

## 12. `vars_files` and variable scope boundaries

The Porting Guide notes that some undefined variable references in **vars_files** paths were previously ignored silently, whereas from 2.19 a warning appears.

Example unlikely to behave as expected:

~~~yaml
---
- name: Example vars_files referencing a variable absent at play scope
  hosts: all
  vars_files:
    - "{{ inventory_dir }}/vars_files/bar.yml"
  tasks:
    - ansible.builtin.debug:
        msg: Check vars_files
~~~

**inventory_dir** in this context can be a host-scoped variable, unavailable when **vars_files** is processed at the play level. Increasing verbosity does not alter scoping rules.

Instead of relying on an unavailable variable, organize paths **relative to the playbook** or use variables valid in the appropriate scope after verifying actual path resolution:

~~~yaml
---
- name: Load vars file beside playbook using controlled path
  hosts: all
  vars_files:
    - "{{ playbook_dir }}/vars_files/bar.yml"
  tasks:
    - ansible.builtin.assert:
        that:
          - example_setting is defined
~~~

The example assumes **vars_files/bar.yml** exists in the playbook directory. For host/group-specific configuration variables, prefer **group_vars/host_vars** or task-level variable loading rather than forcing host-scoped variables into play scope.

A warning is a signal to audit: a vars file meant to be loaded yet skipped can cause the playbook to fall back to unintended defaults.

## 13. `bool` filter and `async_status` conditions

Two related cases do not entirely overlap with core engine changes.

### 13.1. `bool` filter must receive supported inputs

From 2.19, **ansible.builtin.bool** accepts only a familiar set of boolean values, such as **True/False**, **1/0**, and case-insensitive strings **yes/no**, **on/off**, **true/false**, **"1"/"0"**. Other values can emit deprecation warnings instead of broad Python truthiness conversion.

Example not to rely on:

~~~yaml
- name: Do not use bool to interpret arbitrary strings
  ansible.builtin.assert:
    that:
      - app_mode | bool
  vars:
    app_mode: enterprise
~~~

**enterprise** is not a boolean representation. If business logic has a list of modes, check membership:

~~~yaml
- name: Mode must belong to approved enum
  ansible.builtin.assert:
    that:
      - app_mode in ['standard', 'enterprise']
  vars:
    app_mode: enterprise
~~~

If an input is a feature flag, normalize the schema at the source to provide a real boolean, then check explicitly. The Porting Guide notes invalid coercions emit warnings and are slated to become errors in **ansible-core 2.23**; for upgrades beyond 2.19, fix them now rather than deferring.

### 13.2. `async_status` has better tests than integer truthiness

For asynchronous tasks, do not use the integer attributes **started**/**finished** directly as boolean conditions. Use the test plugin:

~~~yaml
- name: Poll running async job
  ansible.builtin.async_status:
    jid: "{{ async_task.ansible_job_id }}"
  register: async_result
  until: async_result is finished
  retries: 12
  delay: 5
~~~

The example assumes **async_task** holds **ansible_job_id** from an earlier async task. **is finished** provides a proper boolean check without relying on integers like **async_result.finished**. Handle timeouts and error states separately; never treat polling completion as proof of business success.

## 14. Impacts on custom plugins, modules, and collections

If a project has custom **filter, test, lookup, inventory, vars, action** plugins or Python modules, the evaluation scope extends beyond YAML.

### 14.1. `trust_as_template` is only for trusted sources

Per the porting guide, custom plugins generating **strings containing Jinja syntax that must be rendered** may need to use the public API **trust_as_template** from **ansible.template**, but **only when the string source is truly verified as trusted**.

~~~python
# Illustrates API name in 2.19 documentation, not a complete plugin
from ansible.template import trust_as_template
~~~

The 2.19 docs note that this guidance/API section **is not yet complete**. Therefore, verify the exact API and usage against the core patch chosen by your organization and write unit/integration tests for the plugin; never assume every string needs trust.

**In particular:** never mark template strings from CMDB/API/user input that untrusted sources can modify as trusted. To display such data inside a template, pass it as **data**, not source code.

### 14.2. Tagged values and custom Python types

From 2.19, many variable values are represented by Python subclasses carrying metadata about provenance, trust, or deprecation. Python libraries that mishandle subclasses of **str/list/dict** may need controlled conversion.

Avoid overly rigid type checks like **type(x) is str** when the contract simply needs a string; consider **isinstance** or interfaces guaranteed by Ansible's API. Also avoid blindly forcing every value to `str`, stripping security metadata the engine relies on.

### 14.3. `EncryptedString` and Vault

The Porting Guide describes **AnsibleVaultEncryptedUnicode** being replaced by **EncryptedString**. Custom plugins checking exact legacy wrapper types may stop recognizing Vault values; typical plugins should operate through supported interfaces rather than depending on internal legacy types.

**Never log Vault/secret objects to inspect types.** When debugging, use dummy data, controlled type summaries, and **no_log** on tasks handling credentials.

### 14.4. Dict keys in module results

Custom modules must ensure dict keys returned in JSON results are strings:

~~~python
# Avoid returning a mapping with integer keys directly
resource_map = {123: "active"}

# Explicitly convert keys to strings
safe_map = {str(key): value for key, value in resource_map.items()}
module.exit_json(resource_map=safe_map)
~~~

The Porting Guide notes that 2.19 no longer implicitly converts **int/float/bool/None** keys to strings in certain module result contexts as before. This is worth auditing if custom modules return dynamically structured JSON.

### 14.5. Exception handling and undefined in Jinja plugins

Filter/test plugins wrapping nested dict/list accesses in overly broad **except Exception** blocks can swallow **Undefined** or Vault errors, especially when data resolves lazily. Follow these practices:

- Catch specific exceptions around the smallest possible logic block.
- Never unconditionally coerce undefined into false or an empty string.
- Preserve error context using **raise ... from ...** when re-raising.
- Add tests for nested undefined, Vault-encrypted values, and objects carrying data tags.

Plugin APIs and internal helpers are not always stable across minor releases; favor documented APIs and pin support matrices.

## 15. Errors with better source locations: use for diagnostics, do not parse messages

Data Tagging extends tracking of value **provenance** across steps: file, line, column, variable source from CLI or inventory plugins. Errors in 2.19 often include expression location details.

For instance, an error can point to the expression inside **when** or **assert**, helping pinpoint the exact variable/field. However:

- **Error messages are not a stable API** for shell scripts to parse.
- Do not write CI tests asserting verbatim error message text.
- Restrict logs if output might expose sensitive data.
- Use job exit codes, task results, structured callbacks, and business post-checks as PASS/FAIL criteria.

When detailed tracebacks are genuinely needed, docs cite **ANSIBLE_DISPLAY_TRACEBACK** with values like **error**, **warning**, **deprecated**, **always**, **never**; multiple categories can be comma-separated. Enable this only in protected diagnostic environments, as tracebacks can reveal paths, package versions, or operational content.

~~~bash
# Lab/troubleshooting on a trusted runner
ANSIBLE_DISPLAY_TRACEBACK=error \
  ansible-playbook -i inventories/lab/hosts.yml migration-check.yml
~~~

Do not turn on verbose tracebacks in pipelines with public logs, and do not turn "printing all variables" into a debugging habit.

## 16. Repository review checklist before upgrading Ansible

In an `ansible-core` upgrade PR, inspect the following categories:

| File group / checkpoint | What to search for | Risk |
| --- | --- | --- |
| **playbooks/*.yml** | `when`/`until`/`failed_when` with raw string, int, dict | Non-boolean conditional |
| **roles/** | `assert.that`, include/import conditions, handlers | Rarely executed branches hiding type errors |
| **templates/*.j2** | Mistyped filters, multi-pass rendering, `range` | Native types and multi-pass |
| **group_vars/host_vars** | JSON-looking strings, nullable fields | No implicit literal conversion |
| **vars_files** | Host-scoped variables in paths | Warning / vars file skipped |
| **loop/task args** | `omit` inside item passed to module | Key disappears / undefined |
| **async tasks** | `until: result.finished`, integer `started` | Condition no longer boolean |
| **custom filters/tests** | `except Exception`, `type(x) is ...`, nested undefined | Lazy + tagged types |
| **inventory/vars plugins** | Template strings built from external data | Template trust |
| **custom modules** | Return JSON with non-string keys | Serialization error |
| **Vault/secrets** | Wrapper types, filters, output/logs | Secret leakage or mishandling |
| **CI/Execution Environment** | `ansible-core` patch, SDK, collection versions | Tests not representative of production |

### Search clues, not auto-fixes

In a repo, you can scan using text search:

~~~bash
# Suggested patterns; never conclude solely from grep results
grep -RInE 'when:|failed_when:|until:|assert:|default\(omit\)' \
  playbooks roles

grep -RInE 'range\(|is defined|is undefined|from_json|to_json|vars_files:' \
  playbooks roles templates group_vars host_vars
~~~

A regex rule cannot fully understand YAML, Jinja, and variable precedence. **Never rewrite all conditionals with a blind string-replacement script.** Read the context at each site and test the intended logic.

If using Windows PowerShell or an environment without `grep`, use an equivalent workspace text search tool; the review principles remain identical.

## 17. Designing a localhost migration test

Before touching production, create a **localhost-only canary playbook** using no real credentials and making no system changes. It demonstrates patterns recommended in 2.19.

**migration-check.yml**:

~~~yaml
---
- name: Verify safe expressions when upgrading ansible-core
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    expected_name: localhost
    service_name: example-app
    original_names:
      - test1
      - test2
    desired_ports:
      - 8080
      - 8443
    optional_settings:
      enabled: true

  tasks:
    - name: Ensure conditions return boolean
      ansible.builtin.assert:
        that:
          - inventory_hostname == expected_name
          - service_name is string
          - service_name | length > 0
          - optional_settings.enabled is boolean
          - optional_settings.enabled

    - name: Map filter per item, preserving list type
      ansible.builtin.set_fact:
        mapped_names: >-
          {{
            original_names
            | map('replace', 'test', 'prod')
            | list
          }}

    - name: Confirm structure after render
      ansible.builtin.assert:
        that:
          - mapped_names is sequence
          - mapped_names is not string
          - mapped_names | length == 2
          - mapped_names[0] == 'prod1'
          - desired_ports is sequence
          - desired_ports is not string
          - desired_ports[0] is integer

    - name: Build number list with explicit data type
      ansible.builtin.set_fact:
        test_indices: "{{ range(0, 3) | list }}"

    - name: Confirm range converted to list
      ansible.builtin.assert:
        that:
          - test_indices is sequence
          - test_indices is not string
          - test_indices | length == 3
          - test_indices[2] == 2

    - name: Confirm nested field used properly
      ansible.builtin.assert:
        that:
          - optional_settings is mapping
          - optional_settings.enabled is defined
          - optional_settings.enabled is boolean
~~~

Run in a test environment with the target version installed:

~~~bash
ansible-playbook --version
ansible-playbook -i localhost, -c local migration-check.yml \
  --syntax-check
ansible-playbook -i localhost, -c local migration-check.yml
~~~

**Scope limit of the lab:** it checks several expressions expected to be 2.19-compatible; **it does not prove all roles/collections of a project are compatible**. Keep the bad patterns from earlier sections as separate educational examples rather than mixing them into a pipeline required to PASS.

To test failure behaviors, create separate lab tests with expected exit codes and ensure they cannot run as production deployments.

## 18. Comparing ansible-core 2.18 vs 2.19 in isolated environments

A reliable upgrade workflow uses **two independent environments**, identical in data and differing only in the variable under evaluation.

Example test-management layout (not a requirement to create these files as part of reading this lesson):

~~~text
ansible-upgrade-test/
├── requirements-core218.txt
├── requirements-core219.txt
├── requirements-collections.yml
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   ├── migration-check.yml
│   ├── site.yml
│   └── verify.yml
└── templates/
    └── ...
~~~

Both requirements files must specify **exact selected and compatible patch versions**, such as:

~~~text
# requirements-core218.txt, replace with approved version
ansible-core==2.18.X

# requirements-core219.txt, separate file, use approved patch
ansible-core==2.19.Y
~~~

**2.18.X/2.19.Y are placeholders, not versions pip can install.** Replace them with real patch numbers approved by the platform team, then use two separate virtual environments or two independent EE images.

On a Linux shell, once requirements are prepared:

~~~bash
python3 -m venv .venv-218
python3 -m venv .venv-219

.venv-218/bin/python -m pip install -r requirements-core218.txt
.venv-219/bin/python -m pip install -r requirements-core219.txt

.venv-218/bin/ansible-playbook --version
.venv-219/bin/ansible-playbook --version
~~~

When running tests with **each interpreter**, ensure compatible collections/SDKs are also pinned and paths configured consistently. In production, favor **Execution Environment images** with digests to avoid build-host environment drift. Never install two `ansible-core` versions on top of each other in the same virtual environment.

### Evidence comparison matrix

| Criterion | 2.18 baseline | 2.19 candidate | Acceptance criterion |
| --- | --- | --- | --- |
| Syntax and module resolution | Real output | Real output | No unexpected errors |
| Conditionals | Branch paths | Equivalent paths | PASS/FAIL gates match intent |
| Rendered config | Baseline file/checksum | Candidate file/checksum | Matches schema and approved diff |
| Variable types | List/dict/int/bool schema tests | Schema tests | No unintended type coercion |
| Lookups/filters/roles | Integration tests | Integration tests | No trust/undefined errors |
| Vault secrets | Isolated test data | Isolated test data | No leaks, valid decryption |
| Idempotency | Run 1 / Run 2 | Run 1 / Run 2 | No redundant changes |
| Check mode | Prediction | Prediction | No unexpected impacts |
| Performance | Duration/RSS | Duration/RSS | No regression beyond threshold |
| Post-check | Service/health/version | Service/health/version | Identical expected business outcome |

**Do not assume every checksum change is a bug.** An improvement may intentionally normalize file formatting. Yet every output change must be reviewed, especially if it touches firewalls, access control, routing, package versions, or configurations containing secrets.

## 19. Integrating migration into CI/CD and phased rollout

A safe upgrade chain:

~~~mermaid
flowchart TD
    A[Lock baseline core 2.18 + inventory + EE] --> B[PR to bump toolchain and audit Jinja]
    B --> C[Lint, syntax, unit tests]
    C --> D[Run migration-check and role/collection tests]
    D --> E[Staging: render/apply + verify]
    E --> F{Results and diff approved?}
    F -- No --> X[Fix code or keep old version]
    F -- Yes --> G[Review and production approval]
    G --> H[Run preflight on canary]
    H --> I[Apply + verify canary]
    I --> J{Canary passes?}
    J -- No --> X
    J -- Yes --> K[Expand in batches]
    K --> L[Post-check and record manifest]
~~~

### PR gate

- **yamllint**, **ansible-lint**, and **--syntax-check** with test inventory.
- Unit tests for custom filters/lookup/inventory plugins and expressions carrying data tags.
- Checks for role argument specs, input schemas, and mandatory conditional branches.
- Never grant production SSH/Vault credentials to jobs running code from untrusted PRs.
- Pin and record toolchain/collections/SDK versions to avoid testing in an environment different from deployment.

### Staging gate

- Run playbooks with representative data and scale, but isolated credentials.
- Compare template config output, checksums, list/dict elements, and service post-checks.
- Exercise both **true and false conditional branches**, handling of **None**, **undefined**, **omit**, **range**, and optional API/lookup plugins.
- Test **--check** where modules support it, then apply for real in staging once approved.

### Production gate

- Use only **approved Git commit, EE image digest, inventory, and patch version**.
- Confirm host list via **--list-hosts**, run canary with **--limit**, and perform post-checks immediately afterward.
- Do not expand rollout if **canary FAILS** or an unexplained template warning appears.
- Keep a known-good 2.18 EE, rollback docs, and recovery procedure for altered configs/files ready if needed.

**Rolling back `ansible-core` does not automatically roll back configurations on hosts.** If the new version rendered and deployed different files, you need prior snapshots/versions and an application recovery and verification plan.

## 20. Security: do not "fix compatibility" by relaxing controls

Templating changes in 2.19 directly relate to **control node** security, where Jinja plugins and lookups can execute logic with the privileges of the user running Ansible.

Avoid wrong workarounds:

- **Do not** re-render arbitrary strings from API/module results so they execute as Jinja code.
- **Do not** attach template trust to every string returned by inventory/vars plugins.
- **Do not** use **ignore_errors** on security conditions to turn jobs green.
- **Do not** force every result to string or **| bool** without verifying proper schema.
- **Do not** dump Vault passwords, SSH keys, cloud tokens, or all `hostvars` in debug while investigating undefined.
- **Do not** upgrade `ansible-core` directly on a production runner holding sensitive credentials while skipping compatibility tests.

Instead: separate **reviewed expressions** from **untrusted data**, log source/provenance using non-sensitive info, restrict API/host permissions, apply **no_log: true** on tasks with secrets, and enforce appropriate artifact access controls.

In AWX/Controller, Job Templates have dedicated **Execution Environments**; ensure the candidate EE is tested under the same runner/credential type scope in staging. If workflow approvals exist, disallow launching production Job Templates directly to bypass approval gates.

## 21. Common errors when upgrading to 2.19

| Symptom | Common root cause | Fix direction |
| --- | --- | --- |
| **Conditionals must have a boolean result** | Used string/int/dict as truthy condition | Rewrite as explicit boolean comparison/test |
| **Conditional expressions must be strings** | YAML parsed expression into a mapping | Quote entire expression in **assert.that** |
| **Template delimiters are not supported in expressions** | Placed **{{ }}** inside **when/that** | Reference variables directly |
| Jinja string from API is not rendered | Source lacks template trust | Use as data, do not re-render as code |
| List after filter becomes a string | Applied string filter to whole list | Use **map** on each item |
| Empty value unexpectedly becomes None | Template missing else branch | Define explicit nullable/empty string contract |
| **Type 'range' is unsupported for variable storage** | `range` not converted to storable type | **range(...) \| list** with sensible bounds |
| **Undefined** surfaces late on nested field access | Lazy templating | Assert specific fields, check source |
| **item.msg** undefined | `omit` dropped early from loop item | **item.msg \| default(omit)** at task arg |
| **result.exists** fails on stat | Missing **stat** level of result | **result.stat.exists** |
| Warning processing **vars_files** | Host-scoped var unavailable at play scope | Use play-scope-appropriate path/vars |
| `until` uses integer `finished` | Async result is not boolean | **async_result is finished** |
| Warning using **| bool** on mode name | Value not in valid boolean set | Explicit enum/test |
| Custom inventory string does not render | Trust tag lost or source untrusted | Audit API/trust, do not mark indiscriminately |
| Custom filter masks undefined error | Overly broad `except Exception` | Catch exceptions selectively |
| Module JSON return has integer keys | No longer auto-coerced to string | Convert keys explicitly in module |
| Plugin relies on legacy Vault wrapper | Checks `AnsibleVaultEncryptedUnicode` type | Audit `EncryptedString` and supported APIs |
| Passes on laptop, FAILS in AWX | Different EE/collections/SDK | Test with exact image/revision used by AWX |

Many errors in this table are **pre-existing logic bugs** exposed by 2.19, not necessarily bugs in `ansible-core`. When suspecting a true regression, create a **minimal reproducer** on localhost, record the core patch version, and consult porting guides/changelogs before filing an upstream issue.

## 22. Practice exercises

**Exercise 1 — Boolean conditional.** A task uses **when: inventory_hostname**. Explain why 2.19 may raise an error and rewrite it as a meaningful check for a valid hostname.

**Exercise 2 — YAML quoting.** An assertion compares `result.msg` to a string containing **: **. Fix the expression so YAML preserves it as a string expression, and explain why quoting only part of it is insufficient.

**Exercise 3 — Multi-pass.** A playbook builds a condition by interpolating **comparison_operator** into a string expression. Redesign it with pre-reviewed comparison choices and separate operators from external data.

**Exercise 4 — Native types.** Analyze the difference between **list | replace(...)** and **list | map('replace', ...) | list**. Write assertions confirming the final variable is truly a list and preserves item order.

**Exercise 5 — None and empty string.** A template has an `if` branch without an `else`. Write two handling approaches: one allowing `None` and one enforcing a string, with assertion examples.

**Exercise 6 — range.** Write a task creating a list 0..99 and asserting its length. Why must bounds be considered before running **range(0, 10000000) | list**?

**Exercise 7 — Lazy nested data.** A dict exists yet an inner field uses an undefined variable. Compare **container is defined** with **container.field is defined** and show where to place defaults.

**Exercise 8 — omit.** A loop item has **msg: "{{ omit }}"**. Fix the optional parameter task using **default(omit)**, and name a scenario where a mandatory parameter must not be omitted.

**Exercise 9 — Module results.** A **stat** task registers **file_result** and uses **file_result.exists is false**. Fix the schema reference and design an assertion that FAILS when a required policy file is missing.

**Exercise 10 — Custom inventory plugin.** A plugin fetches a `description` field from an API and returns a string containing Jinja braces. Distinguish untrusted data from template source, and explain why you must not mark all strings trusted to render them.

**Exercise 11 — Custom module.** An internal module returns a dictionary with integer keys and type-checks the legacy Vault wrapper. List at least four test cases for upgrading to 2.19.

**Exercise 12 — CI matrix.** Design a 2.18/2.19 test matrix for a role rendering `app.conf` on 20 hosts. Specify metadata to pin, checksum comparison method, conditional branches to test, and rollout stop criteria.

**Exercise 13 — Explaining a warning.** A play uses **vars_files** with a variable available only once a host is selected; from 2.19 a warning appears. Analyze variable scope and choose a better loading pattern.

**Exercise 14 — Post-check and rollback.** After upgrading core, a playbook exits 0 yet `app.conf` changes from a JSON list to a string. Design the staging/canary detection flow, rollout stop, and configuration recovery.

## 23. ansible-core 2.19 upgrade acceptance checklist

- [ ] Read the **2.18 → 2.19** Porting Guide and changelog of the chosen **2.19.x** release.
- [ ] Core, Python, Jinja2, collections, SDKs, and EE image are pinned/recorded.
- [ ] All **when/that/failed_when/until** expressions return meaningful booleans.
- [ ] No multi-pass templating or dynamically constructed expressions from external strings remain.
- [ ] Strings from APIs/modules/inventory plugins respect the **trust boundary**.
- [ ] Templates return **list/dict/int/string/None** per contract without relying on implicit coercion.
- [ ] **range** is converted when needed; large lists are bounded.
- [ ] Nested variables, **default**, **undefined**, and **omit** are tested for edge cases.
- [ ] **vars_files** use appropriate variable scopes and paths.
- [ ] Custom filters/lookups/inventory/vars plugins have Data Tagging and lazy evaluation tests.
- [ ] Custom modules return JSON with string keys, handle Vault values, and report errors per schema.
- [ ] No workarounds expose secrets or ignore mandatory failures.
- [ ] Unit/integration tests run against the candidate core and lab inventory.
- [ ] Staging rendered, applied, and passed **post-checks** on representative workloads.
- [ ] Production canary PASSED before expanding batches.
- [ ] Artifact records commit, EE digest, core patch, per-host results, and rollback plan.

## 24. Key takeaways

- **ansible-core 2.19 does not merely change a version number; it changes Jinja evaluation and data provenance.**
- **Conditionals must return booleans**; do not exploit string/dict truthiness or coerce blindly with **| bool** against schema.
- **Do not use {{ }} inside expressions** or construct dynamic expressions from external strings. Keep reviewed code and passed data separate.
- **Template trust** separates renderable strings from untrusted data sources. Do not grant trust unconditionally.
- **Native Jinja is the sole mode**; do not rely on implicit literal conversion. Verify list, string, and None types via assertions.
- **Lazy templating** changes when fields inside dicts/lists get evaluated; check exact fields and never mask critical undefined errors.
- **range, omit, bool filter, async_status, and vars_files** are targeted areas for testing.
- **Custom collections/plugins** must also be tested: trust API, tagged values, exceptions, Vault wrappers, and JSON return keys.
- **Upgrades require evidence**: compare core 2.18/2.19, run staging/canary, verify outputs/health, and retain a rollback path.

By thoroughly reviewing 2.19's templating changes, operations teams can gain security, performance, and error-diagnostic improvements while upholding Ansible's multi-host configuration contract. Success is not silencing warnings at any cost, but **expressing conditions accurately, handling data by type and trust provenance, and verifying infrastructure state post-upgrade**.

### References

- [Ansible-core 2.19 Porting Guide — official documentation](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/porting_guide_core_2.19.html).
- [Ansible Core Porting Guides — version transition guide index](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/core_porting_guides.html).
- [Templating (Jinja2) — Ansible Core Documentation](https://docs.ansible.com/projects/ansible-core/2.19/playbook_guide/playbooks_templating.html).

These references provide official details of the changes. When applying this lesson in real environments, also review collection/plugin documentation and the changelog of the exact **ansible-core 2.19.x** patch being deployed.
