# Writing `when` with Boolean Expressions in Ansible

## 1. Why Does the `when` Condition Matter?

Ansible automates the configuration of multiple machines using inventory, connections, playbooks, modules, and Jinja2 variables. When the same playbook runs across multiple operating systems, environments, or application versions, not every task should execute on every host. The **`when`** keyword helps decide **whether to run a task for the current host or loop item**.

For example: only install packages with APT on Debian-family machines; only create a feature's configuration file when that feature is enabled; only process a list item if the item has the appropriate state.

To use `when` safely, you must understand one principle:

> **The `when` expression must evaluate to a true/false (boolean) value in the task's context.** When true, Ansible executes the task; when false, the task is skipped (`skipped`).

`when` is **not** a shell `if` statement and does not directly modify the system. It decides whether to invoke the module. The module itself must still be designed for the desired state (*idempotence*), have appropriate permissions, and be verified when running across multiple hosts.

### Three Common Scopes

| Scope | Question the condition answers | Example |
|---|---|---|
| Per host | Does this host have matching characteristics? | OS family is `Debian` |
| Per configuration | Does the variable/feature flag allow the task to run? | `web_feature_enabled` is true |
| Per loop item | Does the current item need to be processed? | `item.enabled` is true |

This lesson focuses on **writing boolean expressions** for `when`, including comparisons, logical operators, missing variables, data types, facts, and conditionals in loops. This is the foundation for organizing reusable playbooks/roles without arbitrarily modifying machines outside the intended scope.

## 2. Basic Syntax: Write Expressions Directly, Without Wrapping in `{{ }}`

An illustrative task:

~~~yaml
---
- name: Demonstrate boolean condition
  hosts: web
  gather_facts: false
  vars:
    maintenance_enabled: true
  tasks:
    - name: Notify when maintenance is enabled
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} is in maintenance mode"
      when: maintenance_enabled
~~~

`when: maintenance_enabled` is a **conditional expression**. Because the variable is declared as boolean `true`, the `debug` task runs. If changed to `false`, the task is skipped.

Distinguish where Jinja2 delimiters are used:

~~~yaml
- name: Correct syntax
  ansible.builtin.debug:
    msg: "Current environment: {{ environment_name }}"
  when: environment_name == 'production'
~~~

- Inside `msg`, `{{ environment_name }}` is **value interpolation into a string**.
- Inside `when`, write `environment_name == 'production'` **directly** because Ansible evaluates the expression itself.

Avoid writing:

~~~yaml
# Avoid: wrapping the entire expression in {{ }}
when: "{{ environment_name == 'production' }}"
~~~

This style can trigger warnings about Jinja2 template delimiters in conditionals and cause data type ambiguity. With `when`, write an expression—**do not render the expression into a string and pass it back into the condition**.

A comparison like `environment_name == 'production'` already yields a boolean result. There is no need to append `== true` to "turn it into a boolean".

## 3. Value Types: true, false, Strings, Numbers, and Empty Data

One of the most common mistakes is confusing *truthy/falsy* values with an explicitly declared boolean.

~~~yaml
vars:
  feature_enabled: false
  verbose_enabled: true
  retry_count: 0
  allowed_hosts: []
  environment_name: production
  feature_text: "false"
~~~

`feature_enabled` has a boolean type and equals false. `feature_text`, however, is a **text string** consisting of the characters `f-a-l-s-e`, not a boolean false. `retry_count` is the number 0, and `allowed_hosts` is an empty list.

| YAML Value | Commonly Received Type | Recommended Action |
|---|---|---|
| `enabled: true` | Boolean | Use `when: enabled` directly |
| `enabled: false` | Boolean | `when: enabled` will not run |
| `enabled: "false"` | String | Normalize/check type; do not rely on string truthiness |
| `retries: 0` | Integer | Compare meaningfully, e.g. `retries > 0` |
| `items: []` | List | Check length or content before using |
| `setting: null` | None/null | Decide whether null is valid or should raise an error |
| Undeclared `setting` | Undefined | Use `is defined`, `default`, or `assert` |

### When to Use the `bool` Filter?

If an input source might represent a flag as a string, you can write:

~~~yaml
- name: Enable feature when configuration requests it
  ansible.builtin.debug:
    msg: "Feature is enabled"
  when: feature_enabled | default(false) | bool
~~~

`default(false)` ensures the **undeclared** case is treated as disabled; `bool` converts boolean values or representations supported by the filter to a boolean type. However, not every arbitrary string has a clear interpretation. For critical variables, it is better to normalize and **validate inputs** at the beginning of the play/role instead of accepting arbitrary strings.

Specifically:

- Do not use `default(true, true)` for security flags if an explicit false value must be respected.
- Do not assign `"false"` and assume every check will interpret it identically to YAML `false`.
- Do not turn a required configuration into `false` just so the playbook passes a missing-variable step; fail with an error if required data is missing.

## 4. Comparisons Returning Booleans

A comparison expression is the most direct and readable choice when comparing specific values:

| Operator / Test | Example in `when` | Meaning |
|---|---|---|
| `==` | `environment_name == 'production'` | Two values are equal |
| `!=` | `environment_name != 'production'` | Two values are different |
| `>` / `>=` | `replica_count >= 2` | Value is greater than / greater than or equal to |
| `<` / `<=` | `retry_count < 5` | Value is less than / less than or equal to |
| `in` | `environment_name in ['staging', 'production']` | Value is in the allowed set |
| `not in` | `environment_name not in ['development', 'test']` | Value is not in the set |
| `is defined` | `db_host is defined` | Variable exists in context |
| `is undefined` | `db_host is undefined` | Variable does not exist yet |
| `is none` | `db_host is none` | Variable has a null/None value |
| `is string` | `environment_name is string` | Value is a string |
| `is integer` | `replica_count is integer` | Value is an integer according to the test |

Example of selecting a task by environment:

~~~yaml
- name: Print message only in staging or production
  ansible.builtin.debug:
    msg: "This is an environment with a release workflow"
  when: environment_name in ['staging', 'production']
~~~

Example of numeric comparison:

~~~yaml
- name: Check replica count
  ansible.builtin.debug:
    msg: "Application runs more than one replica"
  when: replica_count > 1
~~~

Numeric comparisons only work properly when `replica_count` has the right type. A CLI variable passed via `-e 'replica_count=3'` may be a string; comparing `'3' > 1` is not a valid numeric comparison. For critical configuration data, enforce the right type with `assert` or add a normalization step with validation.

### Using `groups` and `group_names` Appropriately

`group_names` is the list of groups the current host belongs to from the inventory:

~~~yaml
- name: Only notify on hosts in the canary group
  ansible.builtin.debug:
    msg: "Canary machine: {{ inventory_hostname }}"
  when: "'canary' in group_names"
~~~

The expression has outer double quotes because **the entire YAML value starts with the single quote of the string `'canary'`**; Ansible then evaluates the expression `'canary' in group_names`. Writing conditions this way prevents the YAML parser from misinterpreting leading characters.

If you want to check whether the host is in a group's member list:

~~~yaml
- name: Check canary group membership
  ansible.builtin.debug:
    msg: "Selected a host belonging to the canary group"
  when: inventory_hostname in (groups.get('canary', []))
~~~

`groups.get('canary', [])` avoids errors when the canary group is not defined in the inventory. However, if the group must exist according to the deployment contract, check and fail explicitly instead of silently skipping the task.

## 5. Combining Conditions with `and`, `or`, `not`

When a task should only run if **multiple criteria** are simultaneously true:

~~~yaml
- name: Enable deployment step for approved production
  ansible.builtin.debug:
    msg: "Can proceed with the deployment step"
  when: environment_name == 'production' and deployment_approved | bool
~~~

The condition above is only true when in production **and** `deployment_approved` is true. In real systems, the approval condition must come from a trusted control source; a self-set variable does not replace authorization or operational approval mechanisms.

### List Form of `when`: Items Combined with AND

~~~yaml
- name: Only run with valid production configuration
  ansible.builtin.debug:
    msg: "All conditions are true"
  when:
    - environment_name == 'production'
    - deployment_approved | default(false) | bool
    - maintenance_window_open | default(false) | bool
~~~

**All** items in the `when` list must be true. This multi-line style is readable, maintainable, suitable for simple conditions, and reusable across roles.

### Using OR When Only One Condition Needs to Be True

~~~yaml
- name: Display if in staging or production
  ansible.builtin.debug:
    msg: "Controlled environment"
  when: environment_name == 'staging' or environment_name == 'production'
~~~

Or more concisely:

~~~yaml
when: environment_name in ['staging', 'production']
~~~

**Note:** Two separate items in a `when` list do not mean OR:

~~~yaml
# Wrong intent if you want staging OR production
when:
  - environment_name == 'staging'
  - environment_name == 'production'
~~~

A single `environment_name` variable cannot simultaneously equal both strings, so the task is always skipped.

### `not` and Parentheses

~~~yaml
- name: Skip operation during maintenance mode
  ansible.builtin.debug:
    msg: "Machine is ready to accept tasks"
  when: not (maintenance_enabled | default(false) | bool)
~~~

For complex combinations, use parentheses so readers do not have to guess operator precedence:

~~~yaml
- name: Condition grouping OR and AND
  ansible.builtin.debug:
    msg: "Environment and feature match"
  when: (environment_name in ['staging', 'production']) and (feature_enabled | default(false) | bool)
~~~

This is a good practice to prevent the expression from changing meaning when more `and`/`or` clauses are added later.

## 6. Undefined Variables: Avoiding Errors or Silent Skips

A common scenario when using Jinja2 is a variable that has no value in inventory, `group_vars`, `host_vars`, or role defaults.

### 6.1. Optional Variables: Set an Explicit Default

~~~yaml
- name: Only run if notification option is enabled
  ansible.builtin.debug:
    msg: "Will send notification"
  when: send_notification | default(false) | bool
~~~

In this example, missing `send_notification` means **disabled**; `default(false)` is a valid choice.

### 6.2. Required Variables: Validate Before Use

Suppose `deployment_target` must be explicitly declared. Do not write:

~~~yaml
# Inappropriate if deployment_target is a required variable
when: deployment_target | default('production') == 'production'
~~~

Because a missing variable could cause Ansible to default to production, which is risky behavior. Instead, validate at the start of the play:

~~~yaml
- name: Confirm deployment_target is provided
  ansible.builtin.assert:
    that:
      - deployment_target is defined
    fail_msg: "Missing deployment_target"

- name: Confirm environment is in the allowed list
  ansible.builtin.assert:
    that:
      - deployment_target in ['development', 'staging', 'production']
    fail_msg: "Invalid deployment_target"
~~~

Once the two tasks above succeed, subsequent tasks can use `deployment_target` with reasonable type/value expectations. If the value could be an object instead of a string, check its type before comparing.

### 6.3. `is defined` Does Not Mean "Enabled"

~~~yaml
vars:
  feature_enabled: false
~~~

With that data:

| Expression | Result | Explanation |
|---|---|---|
| `feature_enabled is defined` | true | The variable exists |
| `feature_enabled is undefined` | false | The variable is not missing |
| `feature_enabled == false` | true | The value is false |
| `feature_enabled \| default(false) \| bool` | false | The feature is disabled |

If you want to gate on a feature being enabled, **do not** use:

~~~yaml
when: feature_enabled is defined
~~~

This condition still evaluates to true when `feature_enabled: false`. Use:

~~~yaml
when: feature_enabled | default(false) | bool
~~~

For values such as `0`, empty lists, empty strings, or `null`, clearly define how they are handled: **being declared** is a different state from **having a truthy value**.

### 6.4. Use `is defined` Before Accessing Optional Variables

~~~yaml
- name: Only act if app_domain is configured and valid
  ansible.builtin.debug:
    msg: "Application has a configured domain"
  when:
    - app_domain is defined
    - app_domain is string
    - app_domain | length > 0
~~~

The list-form condition makes the requirements clear. For untrusted or required data, use `ansible.builtin.assert` to verify type and content before calling tasks that use the variable. A false `when` condition merely skips the task and does not necessarily report a configuration error.

## 7. Using Facts in `when`

Ansible can collect target machine information via `gather_facts`. When branching by operating system, the condition can be written as:

~~~yaml
---
- name: Install Nginx on Debian-family machines
  hosts: web
  gather_facts: true
  become: true
  tasks:
    - name: Install Nginx with APT
      ansible.builtin.apt:
        name: nginx
        state: present
      when: ansible_facts['os_family'] == 'Debian'
~~~

The example assumes the target machine has a suitable Python runtime and administrative privileges. `gather_facts: true` collects OS facts when fact gathering works and provides sufficient information. On machines of other families, the APT task is `skipped` rather than automatically switching to another package manager.

**Point to remember:** `when` using facts only works accurately if the corresponding fact exists and is trustworthy. When `gather_facts: false`, facts may be missing or stale in cache from a previous run. Therefore, if you must distinguish operating systems, ensure facts are gathered and verified beforehand.

### Needing Another Branch for Another Operating System

~~~yaml
- name: Install Nginx on Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'

- name: Install Nginx on RedHat systems using DNF
  ansible.builtin.dnf:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'RedHat'
~~~

These examples do not guarantee the `nginx` package is available in every repository or every operating system; that is the responsibility of environment configuration.

If the application **only** supports Debian/RedHat, add a task to validate accepted operating systems:

~~~yaml
- name: Verify supported OS family
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Unsupported OS family"
~~~

Failing to check unsupported cases can cause both package installation tasks to be skipped and the playbook to report `failed=0`, while the goal of installing the service remains unmet.

## 8. `when` in `loop`: Evaluated Separately for Each Item

In a task with `loop`, Ansible evaluates the `when` condition **for each current value of `item`**. This is a common way to filter items that need processing without writing multiple identical tasks.

Example:

~~~yaml
---
- name: Only notify enabled components
  hosts: web
  gather_facts: false
  vars:
    components:
      - name: frontend
        enabled: true
      - name: metrics
        enabled: false
      - name: worker
        enabled: true
  tasks:
    - name: Notify each enabled component
      ansible.builtin.debug:
        msg: "Component {{ item.name }} is allowed to be configured"
      loop: "{{ components }}"
      when: item.enabled | bool
      loop_control:
        label: "{{ item.name }}"
~~~

Logical result:

| Item | `item.enabled` value | Task |
|---|---|---|
| frontend | true | Runs |
| metrics | false | Skipped |
| worker | true | Runs |

`loop_control.label` makes logs easier to read: instead of printing the entire dictionary, it displays the component name. This is primarily a change in **output presentation**, not a mechanism to mask secrets. If `item` contains secrets, protect the contents using an appropriate method such as `no_log`.

### Item Data with Optional Fields

If an item lacks the `enabled` key, accessing `item.enabled` directly can cause an error. You can allow a default of disabled:

~~~yaml
- name: Only process components with enabled flag
  ansible.builtin.debug:
    msg: "Enable {{ item.name }}"
  loop: "{{ components }}"
  when: item.enabled | default(false) | bool
  loop_control:
    label: "{{ item.name }}"
~~~

The rule "missing `enabled` means disabled" must match business requirements. For a list of components required to have complete metadata, it is better to validate the schema and fail if `enabled` is missing rather than silently skipping.

### `when` Does Not Remove Items from the List Itself

When running a task in a loop, items not matching the condition normally produce a `skipped` result. They are **not removed from the input list**.

If you want to create a filtered list to reuse across multiple tasks, you can use a Jinja2 expression or appropriate filter:

~~~yaml
- name: Get list of enabled components
  ansible.builtin.set_fact:
    enabled_components: >-
      {{ components | selectattr('enabled', 'equalto', true) | list }}
~~~

The example uses `selectattr` when **every item has a boolean `enabled` key**. If any item is missing the key or uses a string `"true"`, the data must be normalized first. Depending on requirements, using `loop` with `when` is sufficient; avoid creating intermediate variables if they bring no benefit.

## 9. Reading `skipped`, `register`, and Loop Results

When the condition is false, the task does not execute the module; Ansible may display:

~~~text
skipping: [web01.example.internal]
~~~

For a loop, output may show individual items run or skipped. `PLAY RECAP` includes a `skipped` field, but this is **not proof that the system is in the desired state**. Tasks skipped due to missing prerequisites can still leave the application unconfigured.

### A Task with `register` That Gets Skipped

Example:

~~~yaml
- name: Check Nginx status if requested
  ansible.builtin.command: systemctl is-active nginx
  register: nginx_probe
  changed_when: false
  when: run_nginx_probe | default(false) | bool

- name: Display result if actually checked successfully
  ansible.builtin.debug:
    msg: "Nginx: {{ nginx_probe.stdout }}"
  when:
    - nginx_probe is defined
    - nginx_probe is not skipped
    - nginx_probe is succeeded
~~~

Even when the first task is skipped, the `register` variable may still be created as a result **carrying a skipped status**, without containing full fields like `stdout` as a run command would. Do not simply write `nginx_probe is defined` and assume the command completed. This example is only appropriate on systems using systemd and having the `systemctl` tool.

### `register` with `loop`

~~~yaml
- name: Check multiple sample service names
  ansible.builtin.debug:
    msg: "Need to check {{ item }}"
  loop:
    - nginx
    - ssh
  when: item != 'ssh'
  register: service_debug
~~~

For a looped task, `service_debug.results` holds per-item results, which may include `skipped` statuses. This is a different data structure from a single-task `register`. When writing conditions that consume loop results, inspect the actual structure rather than assuming a top-level `stdout` field always exists.

## 10. `when` on Blocks, Roles, and Dynamic Tasks

Beyond single tasks, you can place `when` on a `block` to apply a shared condition to the tasks inside:

~~~yaml
- name: Only configure application when enabled
  block:
    - name: Create application directory
      ansible.builtin.file:
        path: /opt/catalog
        state: directory
        mode: "0755"

    - name: Display message
      ansible.builtin.debug:
        msg: "Application directory prepared"
  when: app_enabled | default(false) | bool
  become: true
~~~

A condition on a block is applied to the tasks within the block; it does not create an `if` statement running on the target machine. In Ansible, conditions attached to a block can be evaluated for individual tasks inside the block, which is especially important if one task modifies a variable used by a later task.

You may encounter `when` on roles, `include_tasks`, and `import_tasks`. Keep in mind:

- `include_tasks` is a **dynamic** task inclusion mechanism; a condition on include typically determines whether the content is included at include time.
- `import_tasks` is a **static** mechanism; a condition on import is applied to the imported tasks and can be evaluated when those tasks execute.
- With roles and include/import statements, how conditions propagate can affect many tasks, so read the syntax carefully and verify actual behavior when reusing code.

Minimal example illustrating dynamic include:

~~~yaml
- name: Load optional configuration task group
  ansible.builtin.include_tasks: optional-feature.yml
  when: optional_feature_enabled | default(false) | bool
~~~

Here `optional-feature.yml` must be an existing task file in a location Ansible searches; this is a syntax illustration and does not require creating that file in this lesson.

**Important note:** `when` at the task level does not prevent all playbook activity. If `gather_facts` is enabled, Ansible may have already connected and gathered facts before reaching the task. Nor does `when` replace limiting hosts with `hosts:` and `--limit`, or SSH/`become` access rules.

## 11. Common Mistakes When Writing Conditionals

| Symptom | Cause | Fix |
|---|---|---|
| Warning about Jinja2 delimiters in `when` | Writing `when: "{{ condition }}"` | Write the expression directly: `when: condition` |
| Task runs when flag is set to false | Checking `flag is defined` instead of its value | Use `when: flag \| default(false) \| bool` |
| Task skips both staging and production | Writing two items in a `when` list expecting OR | Use `or` or the `in` operator |
| Expression reports undefined | Variable or fact does not exist | Use `is defined`/`default` for optional data; `assert` for required data |
| Numeric comparison reports type error | Using a string from CLI/vars instead of a number | Declare the right type and validate before comparing |
| Task runs on wrong host | Condition set, but wrong inventory/host group selected | Check `ansible-inventory --graph`, `--limit`, and `--list-hosts` |
| Task is skipped when it should run | Stale/missing OS fact, wrong variable value, overly strict AND | Inspect data, refresh facts, and review skipped logs |
| Loop fails on `item.enabled` | Item is missing the `enabled` key | Validate schema or use `default(false)` if the contract allows |
| Using `register` after a skipped task fails | Assuming result has `stdout` even though task did not run | Check `is defined` and `is not skipped` |
| `failed=0` but configuration is missing | Critical tasks were skipped or condition was wrong | Add `assert`/post-checks for the desired state |

### Practical Troubleshooting Sequence

1. Confirm the right hosts/groups are selected using inventory and `--list-hosts`.
2. Inspect input variable values or facts, printing only **non-sensitive** data.
3. Check whether the final expression evaluates to true or false on the **specific host**.
4. Check boolean/number/string types, null values, or undefined variables.
5. For loops, identify which specific `item` is being skipped and why.
6. After adjusting, rerun on a small scope and verify the resource after execution.

A debug task that clarifies the condition:

~~~yaml
- name: Explain why feature is enabled
  ansible.builtin.debug:
    msg:
      - "Host: {{ inventory_hostname }}"
      - "Feature enabled: {{ feature_enabled | default(false) | bool }}"
      - "Environment: {{ environment_name | default('undeclared') }}"
~~~

This is strictly for **diagnosing** non-secret values. Do not display passwords, tokens, or secrets in debug/logs; use Vault or an appropriate secrets manager and restrict sensitive output.

## 12. Practice Combining Conditionals, Variables, and Loops

Suppose the operations team manages three application components across two web hosts. Only components with `enabled: true` get directories created, and the web configuration step specifically runs only on Debian. Example playbook:

~~~yaml
---
- name: Demonstrate when per host and per loop item
  hosts: web
  gather_facts: true
  become: true
  vars:
    components:
      - name: frontend
        enabled: true
      - name: metrics
        enabled: false
      - name: worker
        enabled: true
  tasks:
    - name: Verify required OS facts
      ansible.builtin.assert:
        that:
          - "'os_family' in (ansible_facts | default({}))"
        fail_msg: "Missing os_family, check fact gathering"

    - name: Create directories for enabled components
      ansible.builtin.file:
        path: "/opt/catalog/{{ item.name }}"
        state: directory
        mode: "0755"
      loop: "{{ components }}"
      when: item.enabled | bool
      loop_control:
        label: "{{ item.name }}"

    - name: Announce Debian-specific step
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} belongs to Debian family"
      when: ansible_facts['os_family'] == 'Debian'
~~~

The directory-creation task's condition is evaluated **per item**: `frontend` and `worker` are processed, `metrics` is skipped. Meanwhile, the OS condition of the last task is evaluated **per current host**. The `file` task is idempotent when the directory is already in the declared state, yet runs only when the condition holds. Setting `become: true` requires an account with sufficient privileges to create directories under `/opt`.

The playbook above **does not by itself verify** that the application actually works or that unselected machines were not affected by external operations; add state checks according to real requirements. The group name `web`, SSH user, and inventory must be pre-configured in an authorized environment.

### Pre-Run Verification

~~~bash
# View selected host scope without running tasks
ansible-playbook -i inventory.ini components.yml \
  --limit 'web01.example.internal' --list-hosts

# Check structure/syntax that can be evaluated early
ansible-playbook -i inventory.ini components.yml --syntax-check

# Preview expected changes on a single host (depending on module support)
ansible-playbook -i inventory.ini components.yml \
  --limit 'web01.example.internal' --check --diff
~~~

`--list-hosts` shows which hosts belong to the play, **not which tasks will run via `when`**. `--syntax-check` does not guarantee runtime variables exist or have valid types. `--check` has module-specific limitations and does not certify that a real run is safe. After a real run, read the recap, pay attention to `skipped` tasks, and verify directories/application state.

## 13. Self-Check Questions

1. Why do we usually write `when: app_enabled` instead of `when: "{{ app_enabled }}"`?
2. Does `when: feature_enabled is defined` run when `feature_enabled: false`? Why?
3. Are the two forms below identical?

   ~~~yaml
   when:
     - environment_name == 'staging'
     - environment_name == 'production'
   ~~~

   ~~~yaml
   when: environment_name in ['staging', 'production']
   ~~~

4. Why is `when: item.enabled | default(false) | bool` used inside a loop rather than evaluated once for the entire list?
5. If `gather_facts: false` and a playbook uses `ansible_facts['os_family']`, what can happen? How do you avoid using stale facts?
6. A task is skipped, yet `PLAY RECAP` reports `failed=0`. Does this prove the desired state has been achieved?
7. When `retry_count` is passed as the string `"3"`, why is it necessary to check/normalize its type before comparing `retry_count > 1`?
8. Can `when` replace `--limit` or `sudo` privileges?

**Suggested Answers:**

1. `when` is evaluated directly by Ansible as a conditional expression; `{{ }}` interpolation is not needed.
2. Yes; `is defined` only checks that the variable exists, not whether its value is true.
3. No; a `when` list represents AND, whereas the `in` expression in the example acts as an OR condition across two values.
4. Because `when` inside a loop is evaluated for each `item`, allowing individual disabled items to be skipped.
5. The fact may be missing or loaded from stale cache; gather/validate sufficiently fresh facts before making decisions.
6. Not yet; you must know why it was skipped and perform post-checks on actual requirements.
7. Comparing a string with a number can produce wrong results or errors; declare the proper type and validate the data.
8. No; `when` only decides whether to execute a task conditionally—it does not grant/revoke access rights or replace host scope controls.

**Takeaway:** Write `when` with a clear logical expression, prefer properly typed data, and use `and`/`or`/`not` or condition lists for their intended purpose. If a required variable or fact is missing, **fail early** instead of letting a critical task be silently skipped; always verify system state after the playbook runs.
