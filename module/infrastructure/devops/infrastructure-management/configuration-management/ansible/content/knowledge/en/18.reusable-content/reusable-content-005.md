# Passing Variables, Loops, and Conditionals into Reusable Content

In Ansible, a group of tasks often needs to run across multiple machines, services, or environments with different configurations. Copying the same tasks into every playbook makes bug fixes and maintenance hard to control. A more effective approach is to **extract shared tasks or roles**, then pass data into them and decide when they execute.

This lesson belongs to the **Reusable Content** chapter, focusing on three techniques that work together:

- **Passing variables:** parameterizing shared content with `vars`, role defaults, and Jinja2 expressions.
- **Loops:** applying a task file or role to each element of a list.
- **Conditionals:** invoking or executing only the tasks matching the inventory, environment, and actual state.

After this lesson, you will be able to design reusable Ansible content, distinguish how `import_*` and `include_*` behave, avoid loop variable collisions, and preview changes before applying them across multiple machines.

## 1. Choosing the Right Reuse Mechanism

Ansible provides two mechanism groups: **static imports** when parsing the playbook and **dynamic includes** during execution.

| Mechanism | When Processed | Pass `vars` | `loop` on the Call | Meaning of `when` on the Call |
| --- | --- | --- | --- | --- |
| `ansible.builtin.import_tasks` | When parsing the playbook | Yes | No | Condition is applied to each imported task |
| `ansible.builtin.include_tasks` | When execution reaches the call | Yes | Yes | Decides whether to load the task file at that point |
| `ansible.builtin.import_role` | When parsing the playbook | Yes | No | Condition is applied to the role's tasks |
| `ansible.builtin.include_role` | When execution reaches the call | Yes | Yes | Decides whether to invoke the role at that point |

This distinction also applies whether content is packaged in `roles/` or installed as a collection. Fully qualified collection names (FQCNs) such as `ansible.builtin.include_tasks` keep playbooks readable and reduce confusion with modules sharing similar names.

**Quick selection rules:**

1. Choose `import_tasks` or `import_role` when the content to run is known upfront, you want the task list expanded at parse time, and you do not need to loop the call.
2. Choose `include_tasks` or `include_role` when you want to repeat content per item, pick a file dynamically from runtime variables, or decide whether to load content only when a condition holds.
3. If you only need to loop **a single task**, put `loop` directly on that task. Only use a dynamic include when you need to loop **an entire group of tasks** or a role.

Note: Child tasks of a dynamic include do not appear completely in pre-run task listings because they are loaded only at execution time.

## 2. Passing Variables into Shared Task Files

Suppose multiple services require the same configuration port check. We extract the shared logic into `tasks/show_service.yml` and pass values at the call site.

**`site.yml`**

```yaml
- name: Pass parameters to shared tasks
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Check API parameters
      ansible.builtin.import_tasks: tasks/show_service.yml
      vars:
        service_name: api
        service_port: 8080

    - name: Check dashboard parameters
      ansible.builtin.import_tasks: tasks/show_service.yml
      vars:
        service_name: dashboard
        service_port: 3000
```

**`tasks/show_service.yml`**

```yaml
- name: Display service configuration
  ansible.builtin.debug:
    msg: "Service {{ service_name }} uses port {{ service_port }}"
```

Both calls use the same file while receiving different data. In practice, these variables can be consumed by `ansible.builtin.template`, `ansible.builtin.package`, or service management modules to produce consistent configuration across hosts.

Points to note:

- `vars` is placed at the same indentation level as `ansible.builtin.import_tasks` or `ansible.builtin.include_tasks`, **not** indented under the `file` parameter.
- When an entire YAML value is a Jinja2 expression, wrap `"{{ some_variable }}"` in quotes so YAML parses it properly.
- Variables supplied via `vars` on the call serve as input parameters to the reusable content. Use meaningful names, such as `service_port` instead of `port`, and document which variables are required.
- For optional variables, use `default` when appropriate: `{{ service_port | default(80) }}`. Do not supply arbitrary defaults for data that must be verified, such as passwords, hostnames, or mandatory deployment ports.

You can swap `import_tasks` for `include_tasks` in the example above; the `debug` output is similar, though file loading timing and conditional behavior differ.

## 3. Looping an Entire Task Group with `include_tasks`

`loop` cannot be used directly on `import_tasks`. To repeat multiple steps for each service, place the loop on `include_tasks`; each iteration executes the file's contents with the corresponding loop variable.

The example below **runs locally** and only prints information without modifying the system. Assumed layout:

```text
demo/
├── site.yml
└── tasks/
    └── describe_application.yml
```

**`site.yml`**

```yaml
- name: Loop a task group for each application
  hosts: localhost
  gather_facts: false

  vars:
    applications:
      - name: api
        port: 8080
        enabled: true
        backends:
          - api-01
          - api-02
      - name: worker
        port: 9090
        enabled: false
        backends:
          - worker-01
      - name: portal
        port: 3000
        enabled: true
        backends:
          - portal-01

  tasks:
    - name: Process enabled applications
      ansible.builtin.include_tasks:
        file: tasks/describe_application.yml
      loop: "{{ applications }}"
      loop_control:
        loop_var: app
        label: "{{ app.name }}"
      when: app.enabled | default(false) | bool
      vars:
        application_name: "{{ app.name }}"
        application_port: "{{ app.port }}"
```

**`tasks/describe_application.yml`**

```yaml
- name: Announce application configuration
  ansible.builtin.debug:
    msg: "{{ application_name }} listens on port {{ application_port }}"

- name: List application backends
  ansible.builtin.debug:
    msg: "{{ application_name }} uses backend {{ backend_host }}"
  loop: "{{ app.backends | default([]) }}"
  loop_control:
    loop_var: backend_host
    label: "{{ backend_host }}"
```

Run from the `demo/` directory:

```bash
ansible-playbook -i localhost, -c local site.yml
```

Expected flow:

1. `loop` takes each element from `applications` and assigns it to `app`.
2. `when` is evaluated **for each loop item at the include call**. `api` and `portal` are loaded; `worker` is skipped because `enabled: false`.
3. The call passes `application_name` and `application_port` to the shared task file. Both tasks inside run for each enabled application.
4. The inner loop uses `backend_host` to print each backend of the current application.

The resulting output reports `api` on port `8080` with two backends, then `portal` on port `3000` with one backend; no child tasks execute for `worker`.

### Why Use `loop_control.loop_var`?

Without declaring `loop_var`, Ansible defaults to `item`. When an included file contains another loop that also uses `item`, nested loops can collide or make variable references ambiguous.

Use distinct names at each level:

```yaml
# Outer loop
loop_control:
  loop_var: app

# Inner loop inside the included file
loop_control:
  loop_var: backend_host
```

The `label` option only shortens the displayed output per iteration; it does **not** mask sensitive data. For passwords or tokens, store them in Ansible Vault and consider `no_log: true` on tasks handling secrets.

## 4. `when` Conditionals: Crucial Difference Between Import and Include

`when` accepts conditional expressions directly and **does not need `{{ }}` wrappers**.

### 4.1. Conditionals on Dynamic Includes

```yaml
- name: Load configuration tasks when feature is enabled
  ansible.builtin.include_tasks:
    file: tasks/configure_feature.yml
  when: feature_enabled | default(false) | bool
```

Ansible evaluates `feature_enabled` at runtime when reaching `include_tasks`. If the condition is false, the file is not loaded on that run. If true, the tasks in the file are loaded and run under their own conditions; `when` on the include call is **not automatically copied** onto each child task.

This is useful when deciding **whether to run an entire workflow**, such as deploying TLS only for environments declared to have certificates.

### 4.2. Conditionals on Static Imports

```yaml
- name: Import feature configuration steps
  ansible.builtin.import_tasks: tasks/configure_feature.yml
  when: feature_enabled | default(false) | bool
```

With `import_tasks`, Ansible expands the file contents when parsing the playbook and attaches the condition to **each imported task**. The condition is evaluated as each task's turn to execute arrives.

The difference becomes clear if a task inside the file modifies the variable used in the condition:

**`tasks/enable_feature.yml`**

```yaml
- name: Enable feature state
  ansible.builtin.set_fact:
    feature_enabled: true

- name: Confirm completion
  ansible.builtin.debug:
    msg: "Feature processed"
```

Suppose `feature_enabled` starts as `false`:

```yaml
- name: Statically import when feature is not yet enabled
  ansible.builtin.import_tasks: tasks/enable_feature.yml
  when: not (feature_enabled | bool)
```

The `set_fact` task runs first and sets `feature_enabled: true`. When reaching the `debug` task, the statically imported condition is re-evaluated and becomes false, so `debug` is skipped.

If you replace `import_tasks` with `include_tasks` using the same `when`, the condition only governs loading the file; once loaded, both `set_fact` and `debug` run in this example. Therefore, **never assume import and include behave identically when `when` is present**.

For `import_role` and `include_role`, the same call-site conditional principle applies: import propagates the condition onto the role's tasks, whereas include decides whether to invoke the role.

## 5. Passing Variables and Looping a Role

When a task group grows large with multiple `tasks`, `templates`, `handlers`, or `defaults` files, package it as a **role** rather than creating a massive task file. A role can be called multiple times with different parameter sets.

Minimal role structure example:

```text
roles/
└── configure_app/
    ├── defaults/
    │   └── main.yml
    └── tasks/
        └── main.yml
deploy.yml
```

**`roles/configure_app/defaults/main.yml`**

```yaml
configured_app_port: 80
```

**`roles/configure_app/tasks/main.yml`**

```yaml
- name: Validate role input data
  ansible.builtin.assert:
    that:
      - configured_app_name is defined
      - configured_app_name | length > 0
      - configured_app_port | int > 0
    fail_msg: "Missing application name or invalid port"

- name: Illustrate application configuration
  ansible.builtin.debug:
    msg: "Configure {{ configured_app_name }} on port {{ configured_app_port }}"
```

**`deploy.yml`** (assuming `applications` is already declared in the play or inventory):

```yaml
- name: Call role again for enabled applications
  hosts: web
  become: true

  tasks:
    - name: Configure each application
      ansible.builtin.include_role:
        name: configure_app
      loop: "{{ applications }}"
      loop_control:
        loop_var: app
        label: "{{ app.name }}"
      when: app.enabled | default(false) | bool
      vars:
        configured_app_name: "{{ app.name }}"
        configured_app_port: "{{ app.port | default(80) }}"
```

`defaults/main.yml` defines the role's defaults; parameters passed via `vars` at the call site override those defaults. `tasks/main.yml` validates required inputs itself with `assert` so errors surface early and clearly.

If you only need to use a role once with known content, you can also use:

```yaml
- name: Import shared configuration role
  ansible.builtin.import_role:
    name: configure_app
  vars:
    configured_app_name: intranet
    configured_app_port: 8080
```

Do not place `loop` on `import_role`. When you need to loop over an entire role, use `include_role` as shown above.

**Regarding variable scope:** variables received via `vars` at the call site can affect tasks inside the file or role. However, Ansible's variable precedence rules also depend on where variables are declared (inventory, play, role defaults, extra vars, etc.). In reusable content, maintain a clear parameter contract, use consistent variable names, and avoid relying on accidental name matches with caller variables.

## 6. Combining Variables, Loops, and Conditionals in Real Infrastructure Configuration

When managing multi-host infrastructure, data can come from inventory or `group_vars` and be passed to a shared task group. For instance:

```yaml
# group_vars/web.yml
web_services:
  - name: frontend
    listen_port: 8080
    deploy: true
  - name: admin
    listen_port: 8081
    deploy: false
```

```yaml
# playbook.yml
- name: Configure web services on target host group
  hosts: web
  become: true

  tasks:
    - name: Apply configuration for selected services
      ansible.builtin.include_tasks:
        file: tasks/configure_web_service.yml
      loop: "{{ web_services | default([]) }}"
      loop_control:
        loop_var: web_service
        label: "{{ web_service.name }}"
      when: web_service.deploy | default(false) | bool
      vars:
        config_name: "{{ web_service.name }}"
        config_port: "{{ web_service.listen_port }}"
```

```yaml
# tasks/configure_web_service.yml
- name: Validate port before generating configuration
  ansible.builtin.assert:
    that:
      - config_port | int >= 1
      - config_port | int <= 65535
    fail_msg: "Port {{ config_port }} is invalid"

- name: Create service configuration file
  ansible.builtin.template:
    src: templates/web-service.conf.j2
    dest: "/etc/example-services/{{ config_name }}.conf"
    owner: root
    group: root
    mode: "0644"
```

```jinja2
{# templates/web-service.conf.j2 #}
service_name = {{ config_name }}
listen_port = {{ config_port }}
```

This example assumes hosts belong to the `web` group and that `/etc/example-services/` and the program reading the configuration already exist. In a real project, ensure the destination directory exists (e.g., via `ansible.builtin.file`) and declare a handler if the service must reload when files change. The goal here is to illustrate: **inventory provides the list; `loop` selects each service; `when` filters services; `vars` turns each iteration into parameters for the shared file; Jinja2 renders the appropriate configuration.**

This design avoids duplicating playbooks per host. As the host count grows, Ansible continues executing consistent logic according to inventory, connection settings, and per-group variables.

## 7. Notes on Tags, Debugging, and Previewing Changes

- **Tags and dynamic includes:** a tag placed on `include_tasks` only attaches to the include task itself. If you want tags to apply to child tasks, use `apply` while also tagging the include call so it gets selected when running `--tags`:

  ```yaml
  - name: Run configuration task group
    ansible.builtin.include_tasks:
      file: tasks/configure_feature.yml
      apply:
        tags: configure
    tags: configure
  ```

- **Result reporting:** `register` on an include records the result of the include task, not the result of individual modules inside. If you need to inspect `template` or `command` results, register a variable on that specific task inside the included file.
- **Sensitive data:** use Ansible Vault to protect secret variables and `no_log: true` on tasks that might print sensitive values. `loop_control.label` is not a security mechanism.
- **Dynamic file paths:** `include_tasks` can choose files at runtime, whereas `import_tasks` must determine content when parsing the playbook. Do not use data created by an earlier task to determine a static import path.
- **Verify before applying:** combine `--syntax-check`, `--check`, and `--diff`. Dynamic includes may not be fully checked during static analysis; test against a safe inventory and remember that check-mode support depends on the module.

Example verification commands for a real deployment playbook:

```bash
ansible-playbook -i inventory.ini playbook.yml --syntax-check
ansible-playbook -i inventory.ini playbook.yml --check --diff
ansible-playbook -i inventory.ini playbook.yml --limit staging
```

The last command is a **real execution** against the `staging` group and should only be run after confirming inventory, access permissions, expected changes, and your organization's deployment procedure.

## 8. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Error when placing `loop` on `import_tasks` or `import_role` | Static imports do not support looping the call | Switch to `include_tasks` or `include_role` |
| Child tasks do not run as expected with `when` | Confusing conditions copied to each task in an import vs. call-level conditions on an include | Decide whether to filter the entire workflow or individual tasks; place the condition accordingly |
| `item` changes unexpectedly in nested loops | Two loop levels share the default variable name | Set distinct `loop_control.loop_var` names for each level |
| `'variable' is undefined` error | File or role uses an unpassed variable with no default | Check the variable contract, supply `vars`, or validate with `assert` |
| Role works in one environment but fails in another | Variable value is affected by inventory and variable precedence | Inspect variable sources, use descriptive names, and run `ansible-inventory --host <host>` when investigating |
| Using `--tags` skips tasks inside an include | Tag was only attached to the include call | Use `apply.tags` or tag the child tasks directly |

## 9. Hands-On Exercises

1. **Parameterization:** Create `tasks/announce.yml` accepting `deployment_env` and `service_name`; call it twice for `dev` and `staging`. Confirm the output changes with the passed variables.
2. **Conditional looping:** Create a list of three services where one has `enabled: false`. Use `include_tasks`, `loop_control.loop_var`, and `when` to process only the remaining two services.
3. **Nested loops:** Give each service a list of endpoints. Inside the included file, loop over the endpoint list using a different variable name. Confirm the outer service name stays accurate.
4. **Comparing import/include:** Create a file containing a `set_fact` that alters a conditional variable followed by a `debug` task. Run both `import_tasks` and `include_tasks` versions with a call-site condition; explain why the results differ.
5. **Safe operation:** Change the `debug` example to `template` creating a config file on a test machine. Run `--syntax-check` and `--check --diff` before deciding to run for real.

**Self-check criteria:** you can identify when content is loaded, know which variables are inputs to a file/role, explain why `worker` is skipped in the example, avoid mixing up `item` across loops, and accurately distinguish import vs. include conditionals.

## Key Takeaways

- **`vars`** turns reusable content into parameterized tasks or roles.
- **`include_tasks` / `include_role` + `loop`** lets you invoke an *entire group of tasks* across multiple objects.
- **`when` on include** decides whether to load content; **`when` on import** is applied to each imported task.
- **`loop_control.loop_var`** keeps data clear in nested loops and prevents collisions.
- **Inventory, Vault, check mode, and diff** help bring reusable patterns into multi-host infrastructure operations consistently and safely.
