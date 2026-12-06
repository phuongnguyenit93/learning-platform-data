# Passing Parameters as Mappings and Distinguishing Keywords from Module Parameters

## 1. Lesson Objectives

In an Ansible playbook, a task typically consists of **the module to run**, **module parameters**, and **keywords controlling how Ansible executes the task**. Because all of them are written in YAML, it is easy to mix up indentation levels: the same key name like `name` can mean different things depending on position, while `when` or `become` will not behave properly if placed inside the module parameter mapping.

After this lesson, you will be able to:

1. Write module parameters as clear **YAML mappings** that are easy to inspect and populate with Jinja2 variables.
2. Distinguish **play keywords**, **task keywords**, **module names**, and **module-specific parameters** by structural level.
3. Understand that `args:` is a **task keyword** containing a mapping of module parameters, and know when to use it.
4. Recognize common structural errors involving `name`, `state`, `path`, `loop`, `when`, `become`, `register`, and `vars`.
5. Validate playbooks using `--syntax-check`, `--list-tasks`, and a `localhost` lab before applying them to multiple hosts.

This material belongs to the **Playbook** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. Mastering task structure helps combine inventory, connections, Jinja2 variables, roles/collections, Ansible Vault, and pre-change verification consistently.

## 2. A Playbook Has Multiple Mapping Levels

A YAML mapping is a **`key: value`** structure. A mapping can hold nested mappings, lists, or strings. A playbook is usually a list of **plays**, each play has a list of **tasks**, and each task calls a module or action plugin.

Complete non-destructive example:

```yaml
---
- name: Explain playbook structural levels
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    greeting: "Hello from Ansible"

  tasks:
    - name: Display message
      ansible.builtin.debug:
        msg: "{{ greeting }}"
      when: greeting | length > 0
      tags:
        - demo
```

Reading by level:

| Level | Keys in Example | Role |
| --- | --- | --- |
| **Play** | `name`, `hosts`, `connection`, `gather_facts`, `vars`, `tasks` | Defines which hosts to target, how to connect, and which tasks to run |
| **Task** | `name`, `ansible.builtin.debug`, `when`, `tags` | Describes an operation and its conditions/attributes |
| **Module invocation** | `ansible.builtin.debug:` | Selects the `debug` module from the `ansible.builtin` collection |
| **Module parameter mapping** | `msg: "{{ greeting }}"` | Specifies the data received by the `debug` module |
| **List** | `tasks: - ...`, `tags: - demo` | Ordered sequence of items; not a module parameter mapping |

Here, `msg` belongs to the **`debug` module** because it is nested **under** `ansible.builtin.debug:`. Conversely, `when` and `tags` are **task keywords** because they sit at the **same level** as `ansible.builtin.debug:`.

```text
Play
├── hosts: localhost                    <- play keyword
├── vars: {...}                        <- play keyword
└── tasks:
    └── Task
        ├── name: Display message       <- task keyword
        ├── ansible.builtin.debug:      <- module/action
        │   └── msg: "{{ greeting }}"  <- module parameter
        ├── when: ...                   <- task keyword
        └── tags: [demo]                <- task keyword
```

**Core Principle:** YAML indentation determines **which object** a key belongs to. Identical key names do not guarantee identical meanings. Always identify the structural level before troubleshooting.

## 3. Passing Module Parameters as YAML Mappings

The recommended style is to write the module name followed by `:`, start a new line, and put **one parameter per key**.

Example creating a directory on Linux:

```yaml
- name: Create application configuration directory
  ansible.builtin.file:
    path: /opt/myapp/config
    state: directory
    owner: root
    group: root
    mode: '0755'
  become: true
```

Reading the example:

- `ansible.builtin.file` is the Fully Qualified Collection Name (FQCN).
- `path`, `state`, `owner`, `group`, and `mode` are **parameters supported by `ansible.builtin.file`**. They form a mapping under the module name.
- `become: true` is a **task keyword** enabling privilege escalation. It sits at the same level as the module name, not inside `file` parameters.
- `name: Create application configuration directory` at the task level is an operator-facing description, not a path.

Each module's documentation defines parameter names, data types, valid values, required parameters, and default behavior. For instance, in `ansible.builtin.file`, `path` is the filesystem path (with aliases `dest` and `name`), while `state: directory` requires a directory to exist. Other modules may use `name` or `state` with completely different meanings.

### 3.1. Why Are Mappings Easier to Maintain?

The same task could be written using shorthand `key=value` syntax:

```yaml
- name: Create directory using key=value syntax
  ansible.builtin.file: path=/opt/myapp/config state=directory mode=0755
  become: true
```

For simple values, shorthand syntax can work. However, once variables, lists, nested objects, spaces, multiline strings, or booleans are involved, mappings make inspection much easier:

```yaml
- name: Write multiline configuration content
  ansible.builtin.copy:
    dest: /tmp/myapp-example.ini
    content: |
      [application]
      name=demo
      enabled=true
    mode: '0644'
```

Mappings avoid manually parsing `key=value` pairs out of a single string; data types are expressed cleanly in YAML syntax and linters can analyze them reliably.

**Not every module accepts the same parameters.** For instance, `dest` is a primary parameter of `ansible.builtin.copy`; `ansible.builtin.file` uses `path` (and accepts `dest` as an alias), whereas other modules have entirely different parameter names. Always check module documentation instead of assuming a universal mapping across tasks.

### 3.2. Watch Data Types in Mappings

```yaml
- name: Create directory with explicit mode
  ansible.builtin.file:
    path: /tmp/example-settings
    state: directory
    mode: '0750'
  become: false
```

| Syntax | Meaning | Recommendation |
| --- | --- | --- |
| `mode: '0750'` | String representing Unix permissions | **Quote it** to preserve leading zeros and prevent unintended numeric parsing |
| `become: false` | Boolean value of a task keyword | Write `true`/`false` explicitly |
| `state: directory` | String choice supported by `file` module | Check module docs for valid choices |
| `path: "{{ base_path }}/config"` | String after Jinja2 variable rendering | Quote the entire value when starting with `{{ ... }}` |
| `vars: { base_path: /tmp/myapp }` | Variable mapping on a play or task | Variables are data, not module parameters |
| `tags: [setup, config]` | List of task tags | Placed at the same level as the module |

YAML can interpret unquoted values as numbers, booleans, or null according to parser rules. Writing `mode` as a string is especially important to avoid misinterpreting Unix permissions. When a value begins with Jinja2, write `path: "{{ base_path }}/config"`, never `path: {{ base_path }}/config`, which is invalid YAML.

## 4. Distinguishing Keywords from Module Parameters

A **keyword** is a key processed by the **Ansible engine** at a specific object level (play, block, or task). A **module parameter** is data passed to a module/action plugin so the module can perform its work.

| Key | Where Placed? | Purpose | Example |
| --- | --- | --- | --- |
| `hosts` | Play | Selects host pattern from inventory | `hosts: web` |
| `gather_facts` | Play | Controls initial fact gathering | `gather_facts: false` |
| `vars` | Play/block/task | Declares variables for that context | `vars: { app_port: 8080 }` |
| `name` | Play/task; **can also be a module parameter** | At task level: description; inside module: depends on module | `ansible.builtin.user: { name: deploy }` |
| `ansible.builtin.file` | Task, module name | Chooses the module to run | `ansible.builtin.file:` |
| `path`, `mode`, `state` | Inside `file` mapping | Specifies target path, permissions, and desired state | `state: directory` |
| `dest`, `content` | Inside `copy` mapping | Destination and content to copy | `dest: /tmp/app.ini` |
| `msg` | Inside `debug` mapping | Output message | `msg: "done"` |
| `when` | Task/block or applicable scope | Checks execution condition; **do not put inside module** | `when: enable_config` |
| `loop` | Task | Repeats task over a list | `loop: "{{ dirs }}"` |
| `register` | Task | Stores task execution result in a variable | `register: task_result` |
| `become`, `become_user` | Play/block/task | Controls privilege escalation | `become: true` |
| `tags` | Play/block/task or applicable scope | Tags tasks for selective execution | `tags: [config]` |
| `notify` | Task | Notifies a handler when task reports changed | `notify: Restart myapp` |
| `delegate_to` | Task | Executes task via another host | `delegate_to: localhost` |
| `environment` | Play/block/task | Sets environment variables for the task/action | `environment: { HTTP_PROXY: ... }` |
| `args` | **Task** | Secondary mapping containing **module parameters** | `args: { chdir: /tmp }` |
| `module_defaults` | Play/block/task | Sets default parameter values for matching modules | `module_defaults: { ... }` |

Keys such as `name` can **appear at multiple levels** with different meanings. The key rule to remember is that **position in YAML** determines what it belongs to.

### 4.1. Same Word `name`, Two Meanings

```yaml
- name: Create operator account
  ansible.builtin.user:
    name: deploy
    state: present
  become: true
```

- The first `name` is a **task keyword**: the title "Create operator account".
- The second `name` is a **parameter of the `ansible.builtin.user` module**: the account name to manage.
- `state` inside `user` refers to account state, unlike `state: directory` in `file`.
- `become` is a task keyword granting appropriate execution privileges.

**Note:** this is a Linux account management example that can modify the system and requires appropriate privileges. The `localhost` lab later in this lesson uses `/tmp` operations instead.

### 4.2. `state` Belongs to the Module, Not the Task

**Correct:**

```yaml
- name: Ensure directory exists
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
```

**Wrong level:**

```yaml
- name: Misplaced state outside module
  ansible.builtin.file:
    path: /tmp/demo-data
  state: directory
```

In the wrong example, `state` is indented at the same level as `ansible.builtin.file`, so Ansible treats it as a task field, whereas tasks have no generic `state` keyword meaning "create directory". Depending on the parser, the task fails with an invalid attribute error instead of performing the intended action.

### 4.3. `become` and `when` at the Task Level

**Correct:**

```yaml
- name: Create directory when feature is enabled
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
    mode: '0755'
  become: false
  when: enable_demo | bool
```

**Wrong:**

```yaml
- name: Misplaced when and become inside module
  ansible.builtin.file:
    path: /tmp/demo-data
    state: directory
    when: enable_demo | bool
    become: false
```

In the wrong snippet, `file` receives `when` and `become` as if they were **parameters of the module itself**, which the module does not support. The result is typically an error like `Unsupported parameters for (ansible.builtin.file) module`. Move both keys out to the same indentation level as the module name so the Ansible engine processes them.

### 4.4. `loop` and `register` Are Also Task Keywords

```yaml
- name: Create two directories
  ansible.builtin.file:
    path: "/tmp/{{ item }}"
    state: directory
    mode: '0755'
  loop:
    - app_logs
    - app_cache
  register: directory_result
```

- `loop` instructs Ansible to run the task for each `item`.
- `path` receives a Jinja2 value that changes on each iteration.
- `register` stores the result in `directory_result`. With a loop, the result variable holds a `results` list corresponding to each iteration.

Both `loop` and `register` sit at the **same level** as the module name. They are not parameters of the `file` module.

## 5. `args:` Is a Special Task Keyword

`args` often causes confusion because **it is itself a task keyword**, while **its nested keys become module parameters**.

Valid example using `ansible.builtin.command`:

```yaml
- name: Print file contents from /etc directory
  ansible.builtin.command: /usr/bin/cat hostname
  args:
    chdir: /etc
  register: host_name_command
```

Explanation:

- `ansible.builtin.command: /usr/bin/cat hostname` calls the module with a **free-form command**.
- `args:` is a task keyword supplying additional module parameters.
- `chdir: /etc` is a **parameter of `ansible.builtin.command`**, placed inside the `args` mapping.
- `register` is a task keyword and **not** a parameter of `command`.

The equivalent can be written as a direct mapping, which is usually easier to read:

```yaml
- name: Print file contents from /etc directory
  ansible.builtin.command:
    cmd: /usr/bin/cat hostname
    chdir: /etc
  register: host_name_command
```

In this form, `cmd` and `chdir` are both direct **module parameters** under `ansible.builtin.command:`; `args` is unnecessary.

A third form handles programs taking arguments with spaces:

```yaml
- name: Pass explicit argv list
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - '%s\n'
      - 'Value with spaces'
```

`argv` is a list-type parameter supported by `command`. Do not pass both a free-form command and `argv` in the same call. The `command` module does not execute commands through a shell; characters like `|`, `>`, and `&&` are not interpreted as shell operators. When a real shell is required, consider `ansible.builtin.shell` and validate inputs carefully.

### When Should `args` Be Used?

- When a module uses **free-form syntax** and you want to supply additional parameters, such as `command` with `chdir` or `creates`.
- When maintaining legacy code that already separates parameters under `args:`.
- When compatibility with a specific module/action plugin invocation style requires it.

For modules with clear parameter mappings like `file`, `copy`, and `template`, **prefer writing parameters directly under the module name**. Do not add `args` when the same parameters belong in the module's direct mapping.

**Usage rule:** `args:` is **not** a module named `args`, nor is `args` mandatory for calling every module. Never specify the same parameter in both the direct mapping and `args`, as that creates ambiguity and hurts maintainability.

## 6. Checking Module Documentation to Know Which Keys Are Parameters

You cannot tell whether a key like `name` or `state` is supported by a module just because it looks like valid YAML. Check the parameter list of the specific module.

```bash
# View file module docs
ansible-doc ansible.builtin.file

# View copy module docs
ansible-doc ansible.builtin.copy

# View command parameters, including cmd, argv, chdir, creates
ansible-doc ansible.builtin.command
```

In the module documentation, check the **Parameters** section; it lists options accepted **in the mapping under the module name** or inside `args`. Look up data types, required flags, default values, examples, and `check_mode`/`diff_mode` support as well.

For task keywords, consult [Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html). Do not guess that any keyword works anywhere: some keywords apply at multiple levels (play/block/task), while others apply at only one level.

### 6.1. Distinguishing FQCN from Module Parameters

```yaml
- name: Log message
  ansible.builtin.debug:
    msg: "Ansible is running"
```

The name `ansible.builtin.debug` has three parts `namespace.collection.module`: `ansible` is the namespace, `builtin` is the collection, and `debug` is the module. FQCNs clarify exactly which module is called, avoiding module name collisions across collections.

In the example, `msg` remains a **module parameter**; the FQCN does not change the mapping structure or keyword hierarchy.

## 7. Hands-On Lab: Playbook Using Mapping, `loop`, `when`, and `register`

This lab runs on **localhost** on Linux/macOS or a compatible Ansible control node. It creates a temporary directory and sample config file under `/tmp`; it requires no SSH to other servers, creates no user accounts, and installs no packages.

Create `mapping-lab.yml`:

```yaml
---
- name: Practice passing module parameters as mappings
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_root: /tmp/ansible-mapping-lab
    create_subdirs: true
    subdirs:
      - logs
      - cache

  tasks:
    - name: Create root directory
      ansible.builtin.file:
        path: "{{ lab_root }}"
        state: directory
        mode: '0755'
      register: root_creation
      tags:
        - prepare

    - name: Create subdirectories when enabled
      ansible.builtin.file:
        path: "{{ lab_root }}/{{ item }}"
        state: directory
        mode: '0755'
      loop: "{{ subdirs }}"
      when: create_subdirs | bool
      tags:
        - prepare

    - name: Write sample configuration into root directory
      ansible.builtin.copy:
        dest: "{{ lab_root }}/application.ini"
        content: |
          app_name=mapping_lab
          log_dir={{ lab_root }}/logs
        mode: '0644'
      register: config_copy
      tags:
        - configure

    - name: Print execution results
      ansible.builtin.debug:
        msg: >-
          root_changed={{ root_creation.changed }},
          config_changed={{ config_copy.changed }}
      tags:
        - verify
```

Task-by-task breakdown:

| Task | Module Parameters | Task Keywords | Meaning |
| --- | --- | --- | --- |
| Create root directory | `file.path`, `file.state`, `file.mode` | `name`, `register`, `tags` | Ensures root directory exists and saves result |
| Create subdirectories | `file.path`, `file.state`, `file.mode` | `loop`, `when`, `tags` | Creates each `item` directory when condition holds |
| Write configuration | `copy.dest`, `copy.content`, `copy.mode` | `register`, `tags` | Ensures file has expected content and permissions |
| Print execution results | `debug.msg` | `name`, `tags` | Displays `changed` values of earlier tasks |

Structural notes:

- `vars` belongs to the **play** and holds data like `lab_root` and `subdirs`.
- `loop` and `when` sit at the **task level**, so Ansible iterates and evaluates conditions **before calling the module** for each item.
- `path` is the string produced after Jinja2 rendering and passed **into `file`**.
- `content: |` uses a YAML multiline block scalar; the lines underneath are **file content**, not Ansible keywords.
- `register` returns results accessed via `root_creation.changed` and `config_copy.changed`.
- `mode` should be a quoted string because it represents octal Unix permissions.

### 7.1. Check Syntax Before Running Tasks

```bash
ansible --version

ansible-playbook -i 'localhost,' mapping-lab.yml --syntax-check
ansible-playbook -i 'localhost,' mapping-lab.yml --list-tasks
ansible-playbook -i 'localhost,' mapping-lab.yml --list-hosts
```

These options catch YAML issues, task structural mistakes, and host scope errors **without applying configuration changes**. `--syntax-check` cannot replace execution testing: missing permissions, nonexistent paths, or runtime module behavior can still fail during a real run.

### 7.2. Run and Interpret Output

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml
```

On the first run, if the directories and file do not exist yet, `file` and `copy` tasks may report `changed`. Run again:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml
```

If nothing modified the data between runs and `subdirs` stayed the same, the file/directory tasks normally return `ok` instead of `changed`. This illustrates the **idempotency** of modules that declare desired state.

Once the lab data exists, you can test change prediction mode:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml --check --diff
```

`--check` and `--diff` depend on support in each module. When files or directories have never existed, running `--check` before the initial creation may lack state needed by subsequent tasks; hence this lab checks syntax first, runs on `localhost`, and then tries check mode. Remember `--diff` can expose file contents; avoid using it with secret data unless logs are protected.

### 7.3. Observing Tags and Conditions

Try listing tasks tagged `prepare`:

```bash
ansible-playbook -i 'localhost,' mapping-lab.yml --list-tasks --tags prepare
```

`tags` is a **task keyword** used to filter task scope when running a playbook. It is not a parameter of `file` or `copy`.

If you change `create_subdirs: false`, the subdirectory creation task will be `skipped` due to `when`, while the remaining tasks still evaluate in order. `when` is a Jinja2 conditional expression, normally written directly as `when: create_subdirs | bool` without wrapping the expression in `{{ ... }}`.

## 8. Jinja2 Variables Inside Mappings Do Not Become Keywords

A module parameter's value can be constructed from variables:

```yaml
---
- name: Pass values from variables
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    base_dir: /tmp/ansible-mapping-lab
    file_name: status.txt
    file_mode: '0644'

  tasks:
    - name: Create text file from variables
      ansible.builtin.copy:
        dest: "{{ base_dir }}/{{ file_name }}"
        content: "app_status=ready\n"
        mode: "{{ file_mode }}"
```

Here:

- `base_dir`, `file_name`, and `file_mode` are **variables** inside the `vars` mapping.
- `dest`, `content`, and `mode` remain **module parameters**.
- Jinja2 expressions are rendered on the control node before sending parameters to the module.
- Even though the variable is named `file_mode`, it is **not an Ansible keyword**.

You can use more complex Jinja2 expressions, provided the rendered value matches the type accepted by the module. For sensitive data, use Ansible Vault or an approved secrets management mechanism and restrict output visibility; you can set `no_log: true` at the task level to suppress output for that task while also avoiding printing secrets in other tasks.

## 9. `module_defaults`: Keyword for Default Module Parameters

If multiple tasks call the same module with shared parameters, `module_defaults` lets you set defaults at the play, block, or task scope.

Illustrative example for a Linux environment requiring administrative privileges:

```yaml
---
- name: Manage application directories
  hosts: app_servers
  become: true

  module_defaults:
    ansible.builtin.file:
      owner: root
      group: root
      mode: '0644'

  tasks:
    - name: Create application directory with custom mode
      ansible.builtin.file:
        path: /opt/myapp
        state: directory
        mode: '0755'

    - name: Update timestamp of marker file
      ansible.builtin.file:
        path: /opt/myapp/marker.txt
        state: touch
```

The `owner`, `group`, and `mode` entries under `module_defaults.ansible.builtin.file` are **parameter defaults for the `file` module**. In the directory-creation task, `mode: '0755'` is specified explicitly, overriding the `'0644'` default. `become: true` remains a **play keyword**.

This example explains syntax and is not a lab meant to run in unprivileged environments. With `state: touch`, the module updates access/modification timestamps and can report `changed` on every run; avoid that form when you want tasks that stay unchanged if the file already exists. In real usage, evaluate how defaults affect all tasks and roles in scope. Avoid overly broad defaults if different files/directories require different permissions.

**Distinction:** `module_defaults` is a keyword configuring **default values of module parameters**; it does not turn `when`, `loop`, or `register` into module parameters.

## 10. Common Errors When Using Mappings

| Symptom or Error | Cause | Fix |
| --- | --- | --- |
| `Unsupported parameters for ... module` | `when`, `become`, `loop`, or an unsupported option placed inside the module mapping | Move task keyword out to module level; verify with `ansible-doc` |
| `'state' is not a valid attribute for a Task` or similar | `state` placed at module level instead of inside `file`/`service` | Indent `state` inside the module mapping |
| `mapping values are not allowed here` / YAML error | Bad indentation, missing `:`, or unquoted value starting with `{{` | Check indentation and quote the full string |
| `The task includes an option with an undefined variable` | Referencing `{{ something }}` without defining the variable | Define variable in inventory, `vars`, role vars, or appropriate source |
| Task name looks right but modifies wrong target | Confusing task `name` with module `name`/`path` | Inspect YAML hierarchy and actual module parameters |
| File gets unexpected permissions | `mode` parsed improperly or unexpected module default | Use quoted strings `'0644'`, `'0755'`; check `module_defaults` |
| Task runs despite expected condition | `when` at wrong level or expression always truthy | Check actual boolean value; use `\| bool` when appropriate |
| Runs only once despite expected loop | `loop` not at task level, omitted, or wrong data type | Place `loop` at module level; ensure value is a list |
| `register` variable lacks expected fields | Task skipped/failed, module returns different structure, or loop used | Read output safely; for loops inspect `results` |
| `--syntax-check` passes yet run fails | Valid syntax does not mean hosts, permissions, paths, or module behavior are valid | Check inventory, connection, privileges, and test with `--check` if supported |

### Error 1: Placing `args` Inside the Module

**Confusing and structurally invalid syntax:**

```yaml
- name: Run command with args at wrong level
  ansible.builtin.command:
    args:
      chdir: /etc
    cmd: /usr/bin/cat hostname
```

Here `args` is pushed down as a parameter of the `command` module, which has no `args` option. Choose one of the two valid forms:

```yaml
# Form 1: direct parameter mapping
- name: Read hostname in /etc
  ansible.builtin.command:
    cmd: /usr/bin/cat hostname
    chdir: /etc

# Form 2: free-form + task keyword args
- name: Read hostname in /etc
  ansible.builtin.command: /usr/bin/cat hostname
  args:
    chdir: /etc
```

### Error 2: Assuming Task Keyword Order Changes Parameter Meaning

```yaml
- name: Configure directory permissions
  ansible.builtin.file:
    path: /tmp/myapp
    state: directory
    mode: '0755'
  tags:
    - filesystem
  when: enable_filesystem | bool
```

The textual order of `tags` and `when` within the task does not turn them into module parameters. Just maintain the proper **mapping level** and data dependencies. If `enable_filesystem` is undefined, Ansible may raise an undefined variable error when reaching the task.

### Error 3: Repeating the Same YAML Key Multiple Times

```yaml
# AVOID: repeating ansible.builtin.file key inside the same task
- name: Do not use two module mappings with the same key
  ansible.builtin.file:
    path: /tmp/a
  ansible.builtin.file:
    state: directory
```

YAML mappings **do not merge two identical keys into one configuration**. The parser may warn, fail, or keep only one key and drop the rest. Combine all module parameters into **a single** mapping:

```yaml
- name: Create directory properly
  ansible.builtin.file:
    path: /tmp/a
    state: directory
```

## 11. Pre-Run Checklist for Multi-Host Playbooks

Use this checklist when reviewing playbooks or roles with many tasks:

- [ ] Every play has an explicit `hosts:` and the inventory/host pattern has been verified.
- [ ] Every task invokes exactly **one module/action**, preferring FQCN where possible.
- [ ] All module parameters sit **under the module name** or inside the **`args:` task keyword** using supported syntax.
- [ ] Keywords `when`, `loop`, `register`, `become`, `tags`, `notify`, and `delegate_to` sit at the right level.
- [ ] Descriptive task `name` is not confused with a module's `name` parameter (such as in `user`).
- [ ] `mode` values are quoted; values starting with a Jinja2 expression are fully quoted.
- [ ] Module parameter values and system effects have been cross-checked against `ansible-doc`.
- [ ] `--syntax-check`, `--list-tasks`, and `--list-hosts` have been executed.
- [ ] A plan exists to use `--check`/`--diff` where modules support it, restrict hosts via `--limit`, and protect sensitive output.
- [ ] For playbooks using Vault, roles, or collections, runtime dependencies and required privileges have been verified before rollout.

## 12. Practice Exercises

### Exercise 1. Classify Keys

Consider this task:

```yaml
- name: Create test account
  ansible.builtin.user:
    name: student
    state: present
  become: true
  register: user_result
  tags: [accounts]
```

**Question:** How many `name` keys are there and what does each mean? Which level do `become`, `register`, and `tags` belong to?

**Suggested Answer:** There are **two** `name` keys: one is the task description, and one is the account name parameter for the `user` module. `become`, `register`, and `tags` are task keywords. `state` is a parameter of the `user` module.

### Exercise 2. Fix Misindented YAML

The snippet below contains an error:

```yaml
- name: Misplaced keyword level
  ansible.builtin.file:
    path: /tmp/project
    state: directory
    loop:
      - ignored
    when: true
```

**Reference Answer:** If the intent is simply to create `/tmp/project`, remove `loop` and outdent `when` to the module level:

```yaml
- name: Create project directory
  ansible.builtin.file:
    path: /tmp/project
    state: directory
  when: true
```

If you need to iterate over multiple directory names, move `loop` to the module level and use `{{ item }}` inside `path`. `loop` is not a parameter of `file`.

### Exercise 3. Write Both Valid Forms with `command`

**Requirement:** run `/usr/bin/ls -1` inside `/tmp` without invoking a shell.

**Answer A, direct mapping:**

```yaml
- name: List contents of /tmp
  ansible.builtin.command:
    cmd: /usr/bin/ls -1
    chdir: /tmp
```

**Answer B, free-form and `args`:**

```yaml
- name: List contents of /tmp
  ansible.builtin.command: /usr/bin/ls -1
  args:
    chdir: /tmp
```

Both pass `chdir` to the `command` module. In form B, `args` is a task keyword, not the name of a separate module.

### Exercise 4. Declare Variables for a Module

**Requirement:** define `target_dir` at play level; use `file` to create the directory with permissions `0755`, running only when `manage_dir` is true.

**Answer:**

```yaml
---
- name: Create directory conditionally
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    target_dir: /tmp/ansible-mapping-exercise
    manage_dir: true

  tasks:
    - name: Ensure directory exists
      ansible.builtin.file:
        path: "{{ target_dir }}"
        state: directory
        mode: '0755'
      when: manage_dir | bool
```

In this solution, `target_dir` is a variable; `path`, `state`, and `mode` are module parameters; `when` is a task keyword.

### Self-Assessment Questions

1. Why does placing `state: directory` at the same indentation level as the module name fail to make Ansible create a directory?
2. When would you choose `ansible.builtin.command: <cmd>` with `args:` versus a `cmd`/`chdir` mapping?
3. Why is the `name` at the top of a task not always the `name` passed to the module?
4. Why should you consult `ansible-doc` even after YAML passes `--syntax-check`?
5. How do `module_defaults`, `register`, and `when` differ in role from `mode` and `path`?

## 13. Official References

1. [Ansible — Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): play/task/module structure and task execution.
2. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): valid keywords at play, block, and task levels; definition of `args`.
3. [`ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): `path`, `state`, `mode`, `owner`, aliases, and mapping examples.
4. [`ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): free-form, `cmd`, `argv`, `chdir`, and using `args`.
5. [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variables, Jinja2, and quoting expressions in YAML.
6. [Ansible — Module defaults](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_module_defaults.html): parameter defaults and task-level overrides.
7. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of `--check`/`--diff`.

**Key Takeaway:** Within a task, the **module/action** defines *what is done*, the **parameter mapping** defines *what data the module operates on*, and **keywords** define *when Ansible runs the task, on which hosts, with what privileges, and how the outcome is handled*. Keeping each key at its proper indentation level makes playbooks clearer, easier to validate, and easier to maintain across environments.
