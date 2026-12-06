# Reusing Tasks with `import_tasks` and `include_tasks` in Ansible

## 1. Why Split Tasks into Reusable Files?

As playbooks grow, many steps appear repeatedly: pre-deployment checks, installing dependencies, creating directories, writing configuration files, verifying services, or cleaning up resources. Copying the same group of tasks into multiple playbooks means every fix requires updating multiple places and easily causes behavioral drift between environments.

Ansible lets you split tasks into separate YAML files and load them into playbooks via two primary mechanisms:

- **`ansible.builtin.import_tasks`**: static reuse. Ansible processes the task file content during the playbook parsing phase.
- **`ansible.builtin.include_tasks`**: dynamic reuse. Ansible processes the include when execution reaches that task.

Both enable task reuse, yet how Ansible sees them and applies conditionals, loops, tags, or variables differs. Choosing the right mechanism makes playbooks predictable and easier to troubleshoot.

In the Ansible module, task reuse is part of organizing playbooks, roles, and collections. A task file typically focuses on one small responsibility—such as `install.yml`, `configure.yml`, `validate.yml`, or `cleanup.yml`—while the playbook orchestrates the sequence and passes data.

~~~mermaid
flowchart TD
    P["site.yml"] --> D{"Task loading method?"}
    D -->|"import_tasks"| S["Static load at parse time"]
    D -->|"include_tasks"| Y["Dynamic load at execution time"]
    S --> T["Tasks expanded into the play"]
    Y --> R["Include evaluated at runtime"]
    T --> X["Execute task"]
    R --> X
~~~

## 2. `import_tasks`: Static Loading

Example structure:

~~~text
ansible-project/
├── site.yml
└── tasks/
    ├── preflight.yml
    └── deploy.yml
~~~

File `tasks/preflight.yml`:

~~~yaml
- name: Check application name variable
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0
    fail_msg: "app_name must be declared"

- name: Check application port
  ansible.builtin.assert:
    that:
      - app_port is defined
      - app_port | int >= 1
      - app_port | int <= 65535
    fail_msg: "app_port must be between 1 and 65535"
~~~

File `site.yml`:

~~~yaml
---
- name: Deploy application
  hosts: app
  gather_facts: true
  vars:
    app_name: catalog-api
    app_port: 8080
  tasks:
    - name: Load preflight check steps
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Load deployment steps
      ansible.builtin.import_tasks: tasks/deploy.yml
~~~

When Ansible parses the playbook, the tasks in `preflight.yml` and `deploy.yml` are expanded as though they were written directly in the play's `tasks` list. Imported tasks become part of the parsed playbook structure.

Common characteristics of `import_tasks`:
- File contents are loaded before the task execution stage.
- Imported tasks can be viewed in `--list-tasks`.
- A `when` conditional placed on an import is applied to each imported task.
- You cannot put `loop` directly on an `import_tasks` to repeat the import per item; when you need to include a task file per item, use `include_tasks`.
- The file path must be determinable during parsing, so you cannot rely on a registered variable created at runtime to choose the imported filename.

### `when` on an Import Applies to Each Task

~~~yaml
- name: Import package installation steps when host is Debian
  ansible.builtin.import_tasks: tasks/install-debian.yml
  when: ansible_facts['os_family'] == 'Debian'
~~~

The condition is attached to the imported tasks and evaluated as each task runs. If a task inside the import modifies a variable that affects the condition, the condition outcome for a subsequent task can differ.

Do not read a condition on an import as a guard evaluated only once before the entire file runs. It is applied to the expanded tasks.

## 3. `include_tasks`: Dynamic Loading

`include_tasks` is processed when Ansible execution reaches the include position. The filename can be computed from variables available at runtime:

~~~yaml
- name: Select tasks by environment
  ansible.builtin.include_tasks: "tasks/{{ deployment_environment }}.yml"
~~~

Structure:

~~~text
ansible-project/
├── site.yml
└── tasks/
    ├── deploy-staging.yml
    └── deploy-production.yml
~~~

~~~yaml
---
- name: Deploy by environment
  hosts: app
  gather_facts: true
  vars:
    deployment_environment: staging
  tasks:
    - name: Load task file for selected environment
      ansible.builtin.include_tasks:
        file: "tasks/deploy-{{ deployment_environment }}.yml"
~~~

Ansible loads the selected file only when the include task executes. If the variable is invalid or the file does not exist, the include will fail at runtime; therefore, validate the environment value beforehand.

Common characteristics of `include_tasks`:
- Content is loaded dynamically when reaching the include task.
- You can place `loop` directly on the include to iterate over multiple task files or pass multiple variable sets.
- You can use `when` on the include to decide whether to load the file.
- `when` on an include applies to the include itself; it is not automatically copied as an individual condition onto every inner task as in a static import.
- Tasks inside a dynamic include do not always appear in static task listings; test every runtime branch in a test environment.

## 4. Comparing `import_tasks` and `include_tasks`

| Criterion | `import_tasks` | `include_tasks` |
|---|---|---|
| Loading method | Static, when parsing the playbook | Dynamic, at execution time |
| Choose file with runtime variable | Not suitable | Suitable |
| `loop` directly on call | Not supported like dynamic include | Supported |
| `when` on call | Applied to each imported task | Condition decides whether the include runs |
| Tags | Tag on import applies to imported tasks | Tag on include controls the include; use `apply` to pass tags to child tasks |
| Task visibility | Imported tasks usually appear in parsed/listed structure | Child tasks load at runtime so may not appear completely in static listings |
| Structure debugging | Easy to preview all tasks upfront | Depends on the runtime branch taken |
| Suitable use cases | Fixed sequence of steps | Runtime branching, looping over items, or dynamic conditions |

This is a difference in loading model, not a rule that imports are always faster or includes are always more flexible in every project. Choose based on your specific orchestration needs.

## 5. Passing Variables and Data Scope

Variables can be passed from the play, inventory, role defaults, task vars, or include parameters. Loaded task files operate within the same host/play context and can access eligible variables according to Ansible's precedence rules.

File `tasks/create-directory.yml`:

~~~yaml
- name: Create application directory
  ansible.builtin.file:
    path: "{{ app_root }}"
    state: directory
    owner: "{{ app_user }}"
    group: "{{ app_group }}"
    mode: '0750'
  become: true
~~~

Loading via import:

~~~yaml
- name: Create directory per role configuration
  ansible.builtin.import_tasks: tasks/create-directory.yml
~~~

Or passing variables into an include:

~~~yaml
- name: Create directory for each component
  ansible.builtin.include_tasks:
    file: tasks/create-directory.yml
    apply:
      tags:
        - directories
  vars:
    app_root: "{{ component.root }}"
    app_user: "{{ component.user }}"
    app_group: "{{ component.group }}"
  loop: "{{ app_components }}"
  loop_control:
    loop_var: component
    label: "{{ component.name }}"
~~~

In the dynamic include example, `component` changes on each item and the tasks in the included file receive the variable set for that iteration. Using a dedicated `loop_var` avoids colliding with the `item` variable of a nested loop inside the task file.

When multiple task files share a variable, standardize its name and source. Do not create multiple variables with overlapping meanings simply because files were authored separately.

## 6. Looping with `include_tasks`

A major use case for `include_tasks` is running the same group of tasks for each object with different configuration values.

~~~yaml
applications:
  - name: catalog
    root: /opt/catalog
    port: 8080
  - name: billing
    root: /opt/billing
    port: 8081
~~~

Playbook:

~~~yaml
- name: Configure multiple applications
  hosts: app
  tasks:
    - name: Apply task set to each application
      ansible.builtin.include_tasks: tasks/configure-app.yml
      loop: "{{ applications }}"
      loop_control:
        loop_var: application
        label: "{{ application.name }}"
      vars:
        app_name: "{{ application.name }}"
        app_root: "{{ application.root }}"
        app_port: "{{ application.port }}"
~~~

File `tasks/configure-app.yml`:

~~~yaml
- name: Create application directory
  ansible.builtin.file:
    path: "{{ app_root }}"
    state: directory
    mode: '0750'
  become: true

- name: Write port information
  ansible.builtin.copy:
    dest: "{{ app_root }}/port.txt"
    content: "{{ app_port }}\n"
    mode: '0640'
  become: true

- name: Display configured application
  ansible.builtin.debug:
    msg: "{{ app_name }} uses port {{ app_port }}"
~~~

For each element, Ansible includes the same task file while supplying a different set of variables. This is how you reuse a sequence of operations across multiple objects with a similar structure.

`import_tasks` cannot be looped directly like a dynamic include. If you need to repeat a task group, use `include_tasks` or redesign your data/roles to avoid duplication.

## 7. Controlling Tags with `apply`

Tags help selectively run part of a playbook. With a static import, tags on the import apply to the imported tasks. With a dynamic include, tags on the include mainly control executing the include itself; to pass a tag down to the loaded tasks, use `apply`.

~~~yaml
- name: Load configuration tasks
  ansible.builtin.include_tasks:
    file: tasks/configure.yml
    apply:
      tags:
        - configure
  tags:
    - configure
~~~

In this example:
- `tags` outside the include ensures the include task itself is selected.
- `apply.tags` attaches the `configure` tag to the inner loaded tasks.

If you only place `tags` outside, child tasks may not carry the tag as intended. When building playbooks with multiple tags, verify with `--list-tasks`, `--list-tags`, and test runs using `--tags` in a non-destructive environment.

Additional supported task attributes can be passed via `apply`, though you should apply only those attributes appropriate for your requirements.

## 8. When to Choose Import vs. When to Choose Include?

**Prefer `import_tasks` when:**
- The step list is fixed and known before parsing the playbook.
- You want the task structure clearly expanded in analysis output.
- You want an import-level condition applied to the child tasks.
- You want to reuse a fixed sequence of steps without looping over the call.

**Prefer `include_tasks` when:**
- The task file name depends on runtime variables.
- You want to loop a task set over multiple components, applications, or environments.
- You want to load a task branch based on a runtime condition outcome.
- You want to break up a workflow and only load sections needed when reaching that branch.

You do not need both in every playbook. A project can use imports for fixed foundational steps and includes for runtime branches, as long as clear conventions explain why each place uses its mechanism.

## 9. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| File import errors before tasks run | File path is unknown during parsing or file does not exist | Verify static path and project structure |
| Include cannot find file at runtime | Variable choosing the file is wrong or selected branch lacks a file | Assert variable and standardize filenames |
| Condition on import evaluates repeatedly | `when` applies to the imported tasks | If you need a condition at the loading step, consider dynamic include |
| Include condition does not apply to child tasks | `when` on include only decides whether to include | Place `when` inside the task file or use `apply` where appropriate |
| Tag selects include but not child tasks | Missing `apply.tags` | Use `apply` and test with `--tags` |
| Nested loops mistakenly share `item` | Default loop variable name is overwritten | Set distinct `loop_var` names |
| Variable inside task file has no value | Missing `vars` passed or variable does not exist in scope | Check variable sources and assert before include |
| Includes nested too deeply | Over-splitting or multi-level includes | Group by responsibility, limit depth, and name clearly |
| Re-running creates unwanted changes | Task file is not idempotent | Design appropriate modules/states and verify changed/ok |

### Note on Task File Paths

Relative paths are resolved by Ansible according to the task/role search context and playbook. Inside a role, place task files under `roles/<role>/tasks/` and reference them per role layout. Avoid assuming relative paths always resolve from the operator's shell working directory.

## 10. Combining with Roles and Collections

`import_tasks`/`include_tasks` enable reuse at the task file level. When a group of operations forms a unit with defaults, handlers, templates, files, vars, and metadata, consider packaging it as a **role**.

~~~text
roles/
└── app_runtime/
    ├── defaults/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── tasks/
    │   ├── main.yml
    │   ├── preflight.yml
    │   ├── install.yml
    │   └── configure.yml
    └── templates/
        └── app.conf.j2
~~~

`tasks/main.yml` can use imports or includes:

~~~yaml
- name: Check pre-deployment conditions
  ansible.builtin.import_tasks: preflight.yml

- name: Install runtime by operating system
  ansible.builtin.include_tasks: "install-{{ ansible_facts['os_family'] | lower }}.yml"

- name: Render runtime configuration
  ansible.builtin.import_tasks: configure.yml
~~~

Preflight and configuration steps are fixed sequences so they use static imports; the installation step chooses a task file from runtime facts so it uses a dynamic include. Ensure OS-specific installation files actually exist and explicitly handle unsupported distributions.

When a role is shared across multiple projects, it can be packaged into a collection alongside related plugins, modules, or filters. Using task includes does not automatically turn task files into a collection; that is a separate distribution structure decision.

Ansible also provides `import_role` and `include_role` to reuse entire roles:
- `import_role` is static role reuse.
- `include_role` is dynamic role reuse and supports loops and runtime conditions.

Choose a task file when you only need to break down a sequence of operations within the same role/play. Choose a role when you need a reusable configuration unit with its own defaults and handlers.

## 11. Impact on Handlers and Execution Order

Imported/included task files still execute in playbook order at the call site. If a task inside triggers `notify` for a handler, the handler is referenced by name in the appropriate play/role context and typically runs at the end of the play per handler rules.

~~~yaml
- name: Render proxy configuration
  ansible.builtin.template:
    src: proxy.conf.j2
    dest: /etc/example-proxy/proxy.conf
    mode: '0644'
  become: true
  notify: Restart example proxy
~~~

Corresponding handler:

~~~yaml
handlers:
  - name: Restart example proxy
    ansible.builtin.service:
      name: example-proxy
      state: restarted
    become: true
~~~

When a task file is looped multiple times and tasks notify the same handler, Ansible normally deduplicates notifications per handler mechanics rather than restarting once per item. This can help prevent repeated restarts. If each component needs its own handler, design handler names and orchestration deliberately.

## 12. Complete Hands-On Example on `localhost`

Create the structure:

~~~text
task-reuse-lab/
├── site.yml
└── tasks/
    ├── preflight.yml
    ├── configure-component.yml
    └── summary.yml
~~~

File `site.yml`:

~~~yaml
---
- name: Learn task reuse with include_tasks and import_tasks
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    lab_root: "{{ playbook_dir }}/task-reuse-lab-output"
    components:
      - name: catalog
        port: 8080
      - name: billing
        port: 8081

  tasks:
    - name: Load static preflight checks
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Create configuration for each component
      ansible.builtin.include_tasks:
        file: tasks/configure-component.yml
      loop: "{{ components }}"
      loop_control:
        loop_var: component
        label: "{{ component.name }}"
      vars:
        component_name: "{{ component.name }}"
        component_port: "{{ component.port }}"

    - name: Load static summary
      ansible.builtin.import_tasks: tasks/summary.yml
~~~

File `tasks/preflight.yml`:

~~~yaml
- name: Confirm components list is non-empty
  ansible.builtin.assert:
    that:
      - components is sequence
      - components is not string
      - components | length > 0
    fail_msg: "At least one component is required"
~~~

File `tasks/configure-component.yml`:

~~~yaml
- name: Create component directory
  ansible.builtin.file:
    path: "{{ lab_root }}/{{ component_name }}"
    state: directory
    mode: '0750'

- name: Write component port
  ansible.builtin.copy:
    dest: "{{ lab_root }}/{{ component_name }}/port.txt"
    content: "{{ component_port }}\n"
    mode: '0640'

- name: Display configured component
  ansible.builtin.debug:
    msg: "{{ component_name }} uses port {{ component_port }}"
~~~

File `tasks/summary.yml`:

~~~yaml
- name: Display output location
  ansible.builtin.debug:
    msg: "Configurations created under {{ lab_root }}"
~~~

Run in the project directory:

~~~bash
ansible-playbook -i 'localhost,' -c local site.yml --syntax-check
ansible-playbook -i 'localhost,' -c local site.yml
ansible-playbook -i 'localhost,' -c local site.yml
~~~

Observations:
- `preflight.yml` and `summary.yml` are statically imported.
- `configure-component.yml` is dynamically included for each element in `components`.
- Each iteration receives its own `component_name` and `component_port` variables.
- The second run does not need to recreate different content if inputs are unchanged; the `file` and `copy` modules preserve steady state.

This lab only creates directories under `task-reuse-lab-output` within the project. To clean up, delete only that output directory after confirming it holds no data you need to keep.

## 13. Testing and Debugging

~~~bash
# Check syntax
ansible-playbook -i 'localhost,' -c local site.yml --syntax-check

# Inspect tasks and tags Ansible can parse
ansible-playbook -i 'localhost,' -c local site.yml --list-tasks
ansible-playbook -i 'localhost,' -c local site.yml --list-tags

# Test tag filtering in a lab environment
ansible-playbook -i 'localhost,' -c local site.yml --tags configure
~~~

Task listings may not show all child tasks of dynamic includes, since that content is loaded only when the include executes. When needed, use appropriate verbosity and inspect execution logs to see which include was chosen, which file was loaded, and which variables were passed.

Do not rely on `--list-tasks` as proof that all runtime branches are valid. Test every variable value that can select a file and every important conditional branch.

## 14. Checklist for Designing Reusable Task Files

Before splitting a group of tasks into a separate file, verify:

1. **Responsibility:** does the task group have a clear purpose such as preflight, install, configure, or cleanup?
2. **Loading type:** if the structure is fixed, use import; if you need runtime file selection or loops, use include.
3. **Inputs:** do required variables have clear names, types, and defaults?
4. **Scope:** does the task file depend on any inventory, facts, `become`, or handlers?
5. **Tags/`when`:** are policies applied accurately to the include or to child tasks?
6. **Idempotence:** do repeated runs bring hosts to the same state?
7. **Depth:** are includes/imports nested too deeply, making the flow hard to trace?
8. **Testing:** have you run a syntax check and tested every major runtime branch?

`import_tasks` fits fixed groups of tasks that can be loaded when parsing the playbook. `include_tasks` fits task groups selected or looped at runtime. When you split by responsibility, pass variables explicitly, and verify tags and `when` mechanics properly, playbooks become easier to reuse, have less duplication, and are easier to maintain across environments.
