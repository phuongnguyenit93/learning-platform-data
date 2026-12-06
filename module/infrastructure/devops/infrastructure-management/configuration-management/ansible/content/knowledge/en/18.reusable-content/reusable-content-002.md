# Distinguishing Static Imports and Dynamic Includes

As a playbook grows, keeping all tasks in a single file makes the content hard to read, hard to test, and hard to reuse. Ansible lets you break playbooks down into task files, sub-playbooks, and roles, then reassemble them using two keyword families: **`import_*`** and **`include_*`**.

The core difference lies in **when Ansible loads the content**:

- **Static import** is processed by Ansible when parsing the playbook. Imported tasks become part of the expanded playbook structure before execution begins.
- **Dynamic include** is processed while the play is running. Ansible loads the included content only when that include task is executed.

This difference affects `when` conditionals, tags, loops, variables, output ordering, and the ability to select content from runtime data. This lesson belongs to the **Reusable Content** chapter of the Ansible module on infrastructure configuration management using inventories, playbooks, roles, collections, and Jinja2. The goal is to choose the right composition mechanism, share tasks/roles in a controlled manner, and keep playbooks readable as they scale from a single lab machine to multiple host groups.

## 1. Two Ways to Reuse Content in Ansible

A playbook can split work into parts with clear responsibilities:

```text
site.yml
  |
  +-- tasks/common.yml
  |
  +-- tasks/web.yml
  |
  +-- roles/
       +-- baseline/
       +-- nginx/
       +-- monitoring/
```

Ansible provides the following primary keywords:

| Syntax | Type | Content Loaded |
| --- | --- | --- |
| `ansible.builtin.import_tasks` | Static import | Task file |
| `ansible.builtin.include_tasks` | Dynamic include | Task file |
| `ansible.builtin.import_role` | Static import | Role |
| `ansible.builtin.include_role` | Dynamic include | Role |
| `import_playbook` | Static import | Another playbook at the playbook level |

The import/include keywords look similar in name, but they cannot be swapped mechanically. When choosing, answer the question: **Does the content need to be determined when Ansible parses the playbook, or is it only known while the play is running?**

## 2. When Do Static Imports and Dynamic Includes Operate?

### 2.1. Static Import

With `import_tasks`, Ansible reads the task file and expands its tasks into the playbook structure during the parsing phase. Example:

```yaml
---
- name: Configure web
  hosts: web

  tasks:
    - name: Load preparation tasks
      ansible.builtin.import_tasks: tasks/prepare.yml

    - name: Load web tasks
      ansible.builtin.import_tasks: tasks/web.yml
```

Suppose `tasks/prepare.yml` contains:

```yaml
- name: Create application directory
  ansible.builtin.file:
    path: /opt/demo-app
    state: directory
    mode: "0755"

- name: Create log directory
  ansible.builtin.file:
    path: /var/log/demo-app
    state: directory
    mode: "0755"
```

After a static import, the two tasks above are treated as tasks of the play at the import position. When inspecting task structure or using playbook analysis tools, statically imported content can usually be seen before execution.

### 2.2. Dynamic Include

With `include_tasks`, Ansible executes an include task; only when that task's turn arrives and its condition passes does Ansible load the tasks in the specified file:

```yaml
---
- name: Configure application
  hosts: all

  tasks:
    - name: Select task group by operating system
      ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
      when: ansible_facts['os_family'] is defined
```

If `os_family` is `Debian`, Ansible can load `tasks/Debian.yml`; if it is `RedHat`, it can load `tasks/RedHat.yml`. Because the filename is decided using a variable available at runtime, dynamic includes are suited for content chosen from runtime data.

### 2.3. Decision Flow

```text
Playbook is parsed
        |
        +-- import_tasks / import_role
        |       |
        |       v
        |   Expand content statically
        |       |
        |       v
        |   Execute expanded tasks
        |
        +-- include_tasks / include_role
                |
                v
          Wait for include task's turn
                |
                v
          Evaluate condition/variables
                |
                v
          Load selected content
                |
                v
          Execute included tasks
```

This timing difference forms the foundation for understanding the subsequent rules regarding `when`, `loop`, tags, and variables.

## 3. `import_tasks`: Splitting Tasks When Structure Is Known

### 3.1. Basic Syntax

Suppose the structure is:

```text
project/
├── site.yml
└── tasks/
    ├── common.yml
    └── web.yml
```

In `site.yml`:

```yaml
---
- name: Configure web
  hosts: web
  become: true

  tasks:
    - name: Load common tasks
      ansible.builtin.import_tasks: tasks/common.yml

    - name: Load web tasks
      ansible.builtin.import_tasks: tasks/web.yml
```

`import_tasks` simply splices tasks into the play; it does not create a new play or a separate host scope on its own. Imported tasks inherit the host pattern, connection, privilege escalation, and strategy of the enclosing play, unless individual tasks specify appropriate overrides.

### 3.2. `when` Conditionals on Imports

With a static import, a `when` conditional attached to the import is applied to **each imported task**. Each task has its condition evaluated when its turn to execute arrives.

```yaml
- name: Import tasks if host is Debian
  ansible.builtin.import_tasks: tasks/debian.yml
  when: ansible_facts['os_family'] == 'Debian'
```

This differs from how many beginners assume the condition is checked only once before the entire file runs. If the first task in `debian.yml` modifies a variable used by the next task's condition, the condition outcome for the later task can change.

Example:

```yaml
# tasks/example.yml
- name: Set ready flag variable
  ansible.builtin.set_fact:
    package_phase_ready: true

- name: Step that only runs when phase is not ready
  ansible.builtin.debug:
    msg: "This step may be skipped after the previous task sets the variable"
  when: not (package_phase_ready | default(false))
```

If you import the file with `when: package_phase_ready is not defined`, the condition is attached to each task. The first task can run and set the variable; the subsequent task re-evaluates the condition and may be skipped.

Therefore, when a condition is meant solely to decide **whether to load the entire group of tasks or not**, a dynamic include is usually clearer to express.

### 3.3. Parameters and Variables

You can pass variables into task content via the `vars` keyword on an import:

```yaml
- name: Import tasks with environment parameters
  ansible.builtin.import_tasks: tasks/app.yml
  vars:
    app_environment: staging
    app_port: 8081
```

Inside the task file, use `app_environment` and `app_port` like regular variables. Note that variables still follow Ansible's precedence system and variable scoping; imports do not automatically create a namespace.

If you need multiple sets of values for the same task group at runtime, `include_tasks` combined with `loop` is usually a better fit.

## 4. `include_tasks`: Loading Tasks by Condition or Runtime Data

### 4.1. Conditional Include

```yaml
- name: Load nginx configuration tasks only when enabled
  ansible.builtin.include_tasks: tasks/configure-nginx.yml
  when: enable_nginx | default(false) | bool
```

Here, the condition applies to **the include task**. If the condition is false, the task file is not loaded and the tasks inside are not executed.

This is a key difference from a condition placed on `import_tasks`, which is applied to every imported task.

### 4.2. Include Using a Variable Filename

```yaml
- name: Select tasks by OS family
  ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
```

The `ansible_facts['os_family']` variable is used to choose the file at the moment the include task runs. Make sure the corresponding file exists and the variable's value belongs to a supported set.

If the filename is constructed from untrusted input, allowlist it first:

```yaml
- name: Check supported OS family
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "OS family is not supported by this role"

- name: Load tasks by OS family
  ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] }}.yml"
```

Allowlisting prevents arbitrary path selection and makes the supported platform scope explicit.

### 4.3. Include with Variables

```yaml
- name: Load tasks with parameters
  ansible.builtin.include_tasks:
    file: tasks/configure-app.yml
    apply:
      become: true
      tags:
        - application
  vars:
    app_name: billing-api
    app_port: 8080
```

In this example, `vars` passes data to the included tasks. The `apply` block applies certain task attributes to the inner tasks; here it requires them to use privilege escalation and receive the `application` tag. Be sure to distinguish the tag on the include task itself from the tag applied to child tasks; section 8 explains this in more detail.

## 5. Crucial Difference in `when` Between Import and Include

This is one of the highest-impact semantic differences.

### 5.1. `when` on an Import Is Applied to Each Child Task

```yaml
- name: Import tasks if app is not yet enabled
  ansible.builtin.import_tasks: tasks/app.yml
  when: not (app_enabled | default(false))
```

Ansible applies the condition to each task after expanding the import. If a task modifies `app_enabled`, the condition on the next task can evaluate differently.

### 5.2. `when` on an Include Only Decides Whether to Load the Content

```yaml
- name: Load task group when app is not yet enabled
  ansible.builtin.include_tasks: tasks/app.yml
  when: not (app_enabled | default(false))
```

The condition only checks the include task. When the condition passes, the inner tasks are loaded and run according to their own configuration; the condition is not automatically attached to each child task.

### 5.3. Comparison

| Case | `import_tasks` | `include_tasks` |
| --- | --- | --- |
| `when` on the import/include line | Attached to each imported task | Evaluated on the include task |
| A child task modifies the condition variable | Subsequent child tasks may re-evaluate and be skipped | Child tasks continue unless they have their own condition |
| Suitable purpose | Apply a shared condition across imported tasks | Decide whether to load the whole task group or not |
| Choosing file via runtime variable | Limited because import requires static structure | Suitable for dynamic paths |

If you want all child tasks of an include to receive the same condition, place `when` directly on the child tasks, use `apply` where appropriate for supported attributes, or organize a `block` inside the task file. Do not confuse `when` on an include with `when` inherited by child tasks.

## 6. Loops: `include_tasks` Is More Flexible Than `import_tasks`

### 6.1. Looping with `include_tasks`

```yaml
- name: Load tasks for each application
  ansible.builtin.include_tasks: tasks/app.yml
  loop:
    - {name: api, port: 8080}
    - {name: admin, port: 9090}
  loop_control:
    loop_var: app_item
```

In `tasks/app.yml`:

```yaml
- name: Print application info
  ansible.builtin.debug:
    msg: "{{ app_item.name }} listen {{ app_item.port }}"
```

Each loop element triggers one dynamic include; tasks in the file use that iteration's `app_item` variable. Using `loop_control.loop_var` prevents conflicts with the default `item` variable of any loop inside the task file.

### 6.2. Why Doesn't `import_tasks` Use `loop` Like `include_tasks`?

Static imports are expanded when parsing the playbook, so the task structure must be known in advance. Ansible does not process `loop` directly on `import_tasks` to repeat an import once per item like a dynamic include does.

If you need to loop a task group with different parameters, use `include_tasks` with `loop`, or package the logic in an appropriate role and invoke the role using a supported construct.

### 6.3. Nested Loops

If an included task file has its own loop, always assign distinct variable names:

```yaml
- name: Load tasks for each app
  ansible.builtin.include_tasks: tasks/app-users.yml
  loop: "{{ applications }}"
  loop_control:
    loop_var: app_item
```

In `tasks/app-users.yml`:

```yaml
- name: Create each user of the app
  ansible.builtin.debug:
    msg: "app={{ app_item.name }} user={{ user_item }}"
  loop: "{{ app_item.users }}"
  loop_control:
    loop_var: user_item
```

If both loops use `item`, the inner loop's variable can shadow the outer value and make expressions confusing or incorrect.

## 7. `import_role` and `include_role`

Roles package tasks, handlers, defaults, vars, templates, files, and metadata in Ansible's standard structure. You can load a role statically or dynamically.

### 7.1. `import_role`: Static Role Loading

```yaml
- name: Import nginx role
  ansible.builtin.import_role:
    name: nginx
```

Ansible brings the role's content into the play during the parsing phase. This approach fits when the role structure is known beforehand, you want its content visible as part of the playbook, and you do not need dynamic looping or loading.

### 7.2. `include_role`: Dynamic Role Loading

```yaml
- name: Select role by runtime variable
  ansible.builtin.include_role:
    name: "{{ selected_role }}"
  when: enable_component | bool
```

The role is chosen and loaded when the include task's turn arrives. Suitable when the role name, condition, or parameters are only decided at runtime.

The role name should come from a controlled set of values. Never take an arbitrary string from external input and load an arbitrary role.

### 7.3. Comparison Table

| Requirement | `import_role` | `include_role` |
| --- | --- | --- |
| Statically load a known role | Suitable | Usable, though dynamic behavior is unnecessary |
| Select role via runtime variable | Not suited for static import | Suitable |
| Loop role with multiple parameter sets | Cannot use `loop` directly as an include does | Supports `loop` on the include task |
| `when` on the call line | Applied per import mechanics onto imported role tasks | Decides whether to include the role |
| `apply` attributes onto child tasks | Use standard import attributes | Has `apply` parameter for supported task attributes |
| Role in output/task listing | Role tasks expanded statically | Include task represents dynamic loading |

Example looping over a role:

```yaml
- name: Install multiple components via the same role
  ansible.builtin.include_role:
    name: install_component
  loop:
    - {component: api, version: "1.2"}
    - {component: worker, version: "2.0"}
  loop_control:
    loop_var: component_item
```

Inside the role, `component_item` can be used if passed into the appropriate scope. For roles reused across many places, define an explicit variable interface in `defaults`/`vars` and avoid relying on implicit loop variable names.

## 8. Tags and `apply` When Using Dynamic Includes

Tags are a common source of surprises. With a static import, tags on the import apply down to imported tasks. With a dynamic include, a tag placed on the include task controls running that include itself; it does not automatically mean child tasks carry the same tag.

### 8.1. Tags on Imports

```yaml
- name: Import web configuration
  ansible.builtin.import_tasks: tasks/web.yml
  tags:
    - web
```

The `web` tag is inherited by the imported tasks. When running:

```bash
ansible-playbook site.yml --tags web
```

imported tasks with that tag can be selected by the tag filtering mechanism.

### 8.2. Tags on Dynamic Includes

```yaml
- name: Include web configuration tasks
  ansible.builtin.include_tasks: tasks/web.yml
  tags:
    - web
```

Here, the tag is attached to **the include task**. For the tag to also apply to the inner tasks, use `apply`:

```yaml
- name: Include tasks and apply tag to child tasks
  ansible.builtin.include_tasks:
    file: tasks/web.yml
    apply:
      tags:
        - web
  tags:
    - web
```

The outer tag allows the include task to be selected; `apply.tags` attaches the tag to child tasks once loaded. When reviewing tags, inspect both layers to avoid situations where the include is selected but child tasks do not run under the expected tag selection.

### 8.3. Applying Privilege Escalation or Other Attributes

`apply` can also pass certain task attributes to included tasks, for example:

```yaml
- name: Include task group with become
  ansible.builtin.include_tasks:
    file: tasks/system-config.yml
    apply:
      become: true
      tags:
        - system
  tags:
    - system
```

Not all attributes are supported identically. Check the `ansible.builtin.include_tasks` documentation for your Ansible version to see valid `apply` attributes.

## 9. `import_playbook`: Composing Playbooks at the Top Level

`import_playbook` composes one playbook into another. It differs from `import_tasks` in that the imported content is **one or more plays**, not a list of tasks inside a play.

Example:

```yaml
---
- name: Import baseline playbook
  ansible.builtin.import_playbook: playbooks/baseline.yml

- name: Import application playbook
  ansible.builtin.import_playbook: playbooks/application.yml
```

The imported files contain their own plays:

```yaml
---
- name: Configure baseline
  hosts: all
  tasks:
    - name: Create shared directory
      ansible.builtin.file:
        path: /opt/company
        state: directory
```

`import_playbook` is used at the playbook level, not placed inside `tasks:` of a play. Ansible has no equivalent dynamic `include_playbook` in normal usage. If you need to orchestrate content at runtime within a play, look at `include_tasks` or `include_role`.

## 10. Variables, Handlers, and Reuse Scope

### 10.1. Passing Variables into Imported/Included Content

Both imports and includes can use variables from the play/role context. When passing parameters, use `vars` explicitly:

```yaml
- name: Include tasks with app parameters
  ansible.builtin.include_tasks: tasks/app.yml
  vars:
    app_name: reporting-api
    app_port: 8088
```

Inside the task file, these variables can be used directly. However, Ansible has a precedence system; a same-named variable from a higher-precedence source can affect the outcome. To prevent collisions, use a role or component prefix, such as `reporting_app_port`.

### 10.2. Handlers in Reused Task Files

Do not place a `handlers:` section inside a task file loaded with `import_tasks` or `include_tasks`; a task file contains tasks. Handlers should be declared in the play's `handlers:` section or in a role's `handlers/main.yml` structure.

An imported/included task can notify a handler already loaded in the play:

```yaml
- name: Update app file
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Reload demo app
```

In the play:

```yaml
handlers:
  - name: Reload demo app
    ansible.builtin.service:
      name: demo-app
      state: reloaded
```

Handlers are processed according to standard Ansible rules; imports/includes do not create a separate handler system of their own.

### 10.3. Imports/Includes Do Not Create New Processes or Hosts

A common misconception is thinking an include starts a separate Ansible session or runs on the control node. In reality, loaded tasks become part of the current play and execute under the host, connection, privilege, strategy, tags, and attributes active in that context.

The difference between import and include lies in **when content is loaded and how attributes are applied**, not where modules execute.

## 11. Scenario-Based Selection Rules

| Scenario | Suggested Choice | Reason |
| --- | --- | --- |
| Split a fixed task list into a separate file | `import_tasks` | Static structure, easy to analyze |
| Load a task set only when a runtime variable meets a condition | `include_tasks` | Condition controls loading the task group |
| Select a task file by OS family/facts | `include_tasks` | Can determine path at runtime |
| Run the same task group for each configuration item | `include_tasks` + `loop` | Dynamically loads tasks per item |
| Base role that always runs in the play | `import_role` or declare under `roles:` in the play | Content known beforehand |
| Select role by runtime variable | `include_role` | Can compute role name at runtime |
| Split a playbook into top-level playbooks | `import_playbook` | Statically composes plays |
| Want tags on an import to propagate to child tasks | `import_tasks` / `import_role` | Attributes inherited via import mechanics |
| Want tags on a dynamic include to apply to child tasks | `include_tasks` / `include_role` with `apply.tags` | Explicitly tags child tasks |

An easy-to-remember rule of thumb:

- Choose **import** when the structure is known and should expand statically.
- Choose **include** when content must be decided during execution, conditionally, or in a loop.
- If there is no dynamic need, pick the simplest option and keep conventions consistent across the repository.

## 12. Hands-On Lab: Comparing Import and Include

The lab uses `localhost` and `debug` tasks to observe behavior without altering the system.

### 12.1. Directory Structure

```text
ansible-reuse-lab/
├── inventory.ini
├── site-import.yml
├── site-include.yml
└── tasks/
    ├── static-tasks.yml
    └── dynamic-tasks.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `tasks/static-tasks.yml`:

```yaml
- name: First static task
  ansible.builtin.debug:
    msg: "static task one"

- name: Second static task
  ansible.builtin.debug:
    msg: "static task two"
```

File `tasks/dynamic-tasks.yml`:

```yaml
- name: Variable-driven dynamic task
  ansible.builtin.debug:
    msg: "dynamic component={{ component_name }}"
```

### 12.2. Import Playbook

File `site-import.yml`:

```yaml
---
- name: Demo static import
  hosts: lab
  gather_facts: false

  tasks:
    - name: Import static tasks
      ansible.builtin.import_tasks: tasks/static-tasks.yml
      tags:
        - static-demo
```

The tasks in the file are statically expanded. Observe with:

```bash
ansible-playbook -i inventory.ini site-import.yml --list-tasks
ansible-playbook -i inventory.ini site-import.yml --list-tags
ansible-playbook -i inventory.ini site-import.yml --syntax-check
ansible-playbook -i inventory.ini site-import.yml
```

### 12.3. Include Playbook

File `site-include.yml`:

```yaml
---
- name: Demo dynamic include
  hosts: lab
  gather_facts: false

  vars:
    components:
      - api
      - worker

  tasks:
    - name: Include task for each component
      ansible.builtin.include_tasks: tasks/dynamic-tasks.yml
      loop: "{{ components }}"
      loop_control:
        loop_var: component_name
```

Run:

```bash
ansible-playbook -i inventory.ini site-include.yml --list-tasks
ansible-playbook -i inventory.ini site-include.yml --syntax-check
ansible-playbook -i inventory.ini site-include.yml
```

The output will show the include task and the include iterations corresponding to `api` and `worker`. `--list-tasks` typically does not show unloaded dynamic tasks in the same full way a static import does; this is an observable difference when reviewing structure.

### 12.4. Testing the `when` Difference

Create a variable:

```yaml
vars:
  run_group: false
```

With include:

```yaml
- name: Load only if run_group is true
  ansible.builtin.include_tasks: tasks/static-tasks.yml
  when: run_group | bool
```

When `run_group` is false, the file is not loaded. With an import under the same condition, the task content is statically imported and the condition is applied to each task. Compare the output to observe the difference.

### 12.5. Safety Check

The lab only uses `debug`, `assert`, and task file includes/imports; it does not install packages or modify system configurations. Before applying a similar pattern to a real deployment role, replace `debug` with the appropriate modules and verify hosts, conditions, and input variables.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Import reports missing file before tasks run | Static import requires a known structure/file at parse time | Check path and search paths; use include if selecting files at runtime |
| Dynamic filename does not resolve with import | Import requires static content; runtime variable is unavailable | Switch to `include_tasks` |
| Child task still evaluates `when` after an earlier task changed the variable | `when` on import is applied to each task | Use include if the condition should only decide whether to load the task group |
| Include is selected but child tasks lack expected tag | Include's tag is not automatically treated as a tag on child tasks | Use `apply.tags` and the tag on the include when needed |
| Loop fails on `import_tasks` | Static import does not loop like dynamic include | Use `include_tasks` combined with `loop` |
| `item` variable gets overwritten | Outer/inner loops share the default variable name | Set a distinct `loop_control.loop_var` |
| Wrong role selected or role not loaded | Invalid runtime role name or role not installed | Allowlist roles, check collections/roles paths |
| Handler not found | Handler not loaded in play/role or wrong `notify` name | Check handler declarations and how the role is loaded |
| Tag selects include but skips child tasks | Missing `apply.tags` | Apply tag to child tasks via `apply` |
| Dynamic tasks missing from `--list-tasks` | Content is only loaded at runtime | Run in an appropriate lab condition and inspect runtime output |
| Confusing role/task order | Mixing imports/includes and multiple loading sources | Standardize structure and use descriptive task names |
| Passed variable has unexpected value | Precedence or name collision with another source | Prefix variables and inspect value sources |

### 13.1. Diagnostic Workflow

```text
Does the task/role file exist and can it be found?
           |
           v
Is import or include being used?
           |
           v
Is the content needed at parse time or runtime?
           |
           v
Does `when` apply to the import/include line or child tasks?
           |
           v
Are loop, loop_var, and tags/apply configured properly?
           |
           v
Are variables/handlers/roles loaded in the right scope?
           |
           v
Run the lab and verify actual output
```

Do not swap an import for an include just to "make it run" without understanding the effect on conditions, tags, or loops. Changing the loading mechanism can alter the number of tasks, when they load, and the outcome across multi-host playbook runs.

## 14. Checklist for Designing Reusable Content

- [ ] Determine whether the task/role structure is known upfront or only selectable at runtime.
- [ ] Use `import_tasks`/`import_role` for static content and `include_tasks`/`include_role` when dynamic behavior is required.
- [ ] Use `import_playbook` at the playbook level to compose plays, never inside a task list.
- [ ] Review the `when` difference: import applies to imported tasks; include controls the include task itself.
- [ ] When looping a task/role group, use dynamic include and set a meaningful `loop_control.loop_var`.
- [ ] If tags must reach child tasks of a dynamic include, declare `apply.tags`; distinguish the include tag from child task tags.
- [ ] Pass variables explicitly and use prefixes to avoid precedence collisions.
- [ ] Organize handlers at the proper play/role level; imported/included tasks can only notify handlers that have been loaded.
- [ ] Allowlist filenames or role names chosen from runtime variables.
- [ ] Check paths, role/collection dependencies, and Ansible version.
- [ ] Test `--syntax-check`, `--list-tasks`, `--list-tags`, and run the lab; remember dynamic content may not appear completely in listings.
- [ ] Verify behavior across hosts, conditions, tags, and actual results before rolling out to broader environments.

**Key takeaway:** `import_*` expands static content when Ansible parses the playbook; `include_*` loads dynamic content when the task executes. Choosing correctly lets you control when tasks/roles load, keep `when`, loops, and tags semantically accurate, and keep playbooks clearly structured and reusable across environments.
