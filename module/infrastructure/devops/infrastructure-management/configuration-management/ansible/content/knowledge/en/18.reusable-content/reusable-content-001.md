# Splitting Large Playbooks Along Responsibility Boundaries

## Lesson Objectives

When Ansible is used to manage multiple services and multiple host groups, an initial playbook often starts with just a few simple tasks. Over time, it can grow to hundreds of tasks: validating inputs, preparing the operating system, installing packages, creating users, generating configurations, managing secrets, starting services, running health checks, and deploying across environments.

If all logic resides in a single file, operators struggle to find where to make edits, struggle to reuse part of the workflow, and easily introduce implicit dependencies between tasks. Even a small change in the installation phase can affect verification or rollback.

In Ansible, there are several mechanisms for dividing work along **responsibility boundaries**:

- Separating multiple **playbooks** to represent independent phases or orchestration flows.
- Separating **task files** to group related operations and invoke them with `import_tasks` or `include_tasks`.
- Packaging a reusable responsibility into a **role**, with a standard structure consisting of tasks, handlers, defaults, vars, templates, files, and metadata.
- Using `import_playbook` to compose multiple playbooks at the entrypoint level.

This lesson belongs to the **Reusable Content** chapter in the module on automating infrastructure configuration with Ansible across inventories, connections, playbooks, modules, variables, and Jinja2. The focus is on choosing appropriate boundaries so that large playbooks remain readable, testable, repeatable, and have a clear scope of change.

After this lesson, you will be able to:

- Distinguish between a playbook, play, task file, and role.
- Split a deployment workflow into phases with clear inputs, outputs, and conditions.
- Use `import_playbook`, `import_tasks`, and `include_tasks` in the right context.
- Understand how static/dynamic reuse affects `when`, `loop`, tags, variables, and parse-time errors.
- Decide when to create a role and when a task file is sufficient.
- Organize entrypoints, inventories, vars, templates, and roles into a project ready to operate in CI/CD.
- Verify the workflow after splitting without altering the intended behavior.

## 1. Why Are Responsibility Boundaries Needed?

Imagine a simple playbook currently deploying the `order-api` service:

```yaml
---
- name: Deploy order API
  hosts: app
  become: true

  tasks:
    - name: Check operating system
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']

    - name: Install package
      ansible.builtin.package:
        name: python3
        state: present

    - name: Create service user
      ansible.builtin.user:
        name: order-api
        system: true
        state: present

    - name: Create application directory
      ansible.builtin.file:
        path: /opt/order-api
        state: directory
        owner: order-api
        group: order-api
        mode: "0750"

    - name: Deploy configuration
      ansible.builtin.template:
        src: templates/order-api.conf.j2
        dest: /etc/order-api.conf
      notify: Restart order-api

    - name: Install application
      ansible.builtin.copy:
        src: files/order-api.tar.gz
        dest: /opt/order-api/order-api.tar.gz
        owner: order-api
        group: order-api
        mode: "0640"

    - name: Check endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200

  handlers:
    - name: Restart order-api
      ansible.builtin.service:
        name: order-api
        state: restarted
```

When there is only one service and a few tasks, this structure is still easy to understand. However, when adding a database, reverse proxy, operator users, TLS certificates, backups, and staging/production environments, the file can become long and difficult to reason about:

- Which tasks are preflight checks?
- Which tasks modify the machine?
- Which tasks only verify state?
- Which handler belongs to which service?
- Which variables are component defaults, and which are determined by the environment?
- Which individual phase can be re-run when a step fails?

Splitting along responsibility boundaries gives each part **a single, easy-to-describe purpose**. Readers can locate the exact section to modify and understand the orchestration order without reading the entire file.

### Principles for Dividing Sections

A practical division:

| Boundary | Question to Answer | Example |
| --- | --- | --- |
| Playbook | Which workflow or phase is being orchestrated? | `site.yml`, `deploy.yml`, `verify.yml` |
| Play | Which host group executes a phase? | `hosts: web`, `hosts: database` |
| Task file | Which operations belong to the same step? | `tasks/install.yml`, `tasks/configure.yml` |
| Role | Which component can be invoked as an independent unit? | `roles/nginx`, `roles/order_api` |
| Inventory/vars | Which values change per host or environment? | `group_vars/production.yml` |
| Template/file | Which resource content is being managed? | `templates/app.conf.j2`, `files/ca.pem` |

Do not split files solely based on line count. A 100-line task file with one clear responsibility can be easier to understand than five tiny files containing a few scattered tasks. The goal is to reduce implicit coupling and name files accurately for the work they perform.

## 2. Choosing the Right Organizational Level

Four common concepts:

A **Playbook** is a YAML file describing one or more plays, or an entrypoint composing other playbooks. This is usually the starting point of the `ansible-playbook` command.

A **Play** binds a host group to a sequence of tasks, handlers, vars, and orchestration settings. A play typically represents a phase across a specific scope of machines.

A **Task file** is a YAML file containing a list of tasks that can be loaded into a play using `import_tasks` or `include_tasks`. It helps segment tasks, though it does not create its own namespace like a role does.

A **Role** is a reusable unit with a standard directory structure. A role can contain tasks, handlers, defaults, vars, templates, files, and metadata. A role is appropriate when a responsibility needs to be reused, has a clear input variable interface, and can be tested independently.

| Criterion | Playbook/play | Task file | Role |
| --- | --- | --- | --- |
| Purpose | Orchestrate workflow and hosts | Group a set of tasks | Package a responsibility |
| Contains multiple plays? | Yes | No | No |
| Has its own handlers? | Can be declared in the play | No separate handler namespace | Has a `handlers` directory |
| Has standard defaults/vars? | Has play-level vars | Uses the calling context | Has role `defaults` and `vars` |
| Standard templates/files structure? | Can live in project directories | Uses project/context paths | Has `templates`/`files` directories |
| Easy to call from multiple playbooks? | Import another playbook | Import/include file | Call role via `roles`/`import_role`/`include_role` |
| When to use? | Deployment flow | Split internal logic | Reusable component |

A quick decision rule:

- If the unit of work has its own lifecycle and host scope, consider a separate **play** or playbook.
- If you only want to separate a group of tasks to keep the main file shorter, use a **task file**.
- If the unit of work has its own configuration, handlers, templates, and variable interface, consider a **role**.
- If you need to compose multiple playbooks into a single workflow, use **`import_playbook`** at the entrypoint.

## 3. Designing Boundaries by Deployment Phase

A web service can be divided into the following phases:

```text
site.yml (entrypoint)
   |
   +--> 00_preflight.yml
   |       |
   |       +--> check inventory, OS, input variables
   |
   +--> 10_prepare.yml
   |       |
   |       +--> prepare users, directories, base packages
   |
   +--> 20_deploy.yml
   |       |
   |       +--> deploy artifact and configuration
   |       +--> notify handlers
   |
   +--> 30_verify.yml
   |       |
   |       +--> health check, service state
   |
   +--> 90_finalize.yml
           |
           +--> record results, clean up temporary data
```

These phases are represented as separate playbooks so they can be controlled with different hosts/vars. Numeric prefixes make the order visually clear in the directory, but the actual execution order must be explicitly declared in the entrypoint rather than relying on the order the operating system returns when listing files.

### Interface of Each Phase

Before splitting files, clearly define:

| Attribute | Preflight | Prepare | Deploy | Verify |
| --- | --- | --- | --- | --- |
| Inputs | Inventory, facts, environment config | Preflight results | Artifacts, vars, paths | Deployed service |
| Actions | Mostly read-only/assert | Create system foundation | Modify files/packages/services | Verify state |
| Outputs | Eligible hosts or fail | Users, directories, packages ready | New configuration and release | Health check results |
| Failure boundary | Stop before any changes | Stop if foundation is insufficient | Do not proceed if validation fails | Stop rollout if unhealthy |

Phases should be named with clear verbs or outcomes. Avoid generic names like `misc.yml`, `common2.yml`, or `other_tasks.yml`; they do not tell the reader what the responsibility is.

## 4. Composing Playbooks with import_playbook

`ansible.builtin.import_playbook` allows composing the contents of another playbook at the **playbook level**, not inside `tasks:`. This is static reuse: Ansible reads the imported structure when parsing the playbook.

Project structure:

```text
ansible-project/
├── ansible.cfg
├── inventory/
│   └── staging.ini
├── site.yml
├── playbooks/
│   ├── preflight.yml
│   ├── prepare.yml
│   ├── deploy.yml
│   └── verify.yml
├── group_vars/
│   └── all.yml
├── templates/
│   └── order-api.conf.j2
└── files/
    └── order-api.tar.gz
```

`site.yml` file:

```yaml
---
- name: Pre-deployment checks
  ansible.builtin.import_playbook: playbooks/preflight.yml

- name: Prepare application hosts
  ansible.builtin.import_playbook: playbooks/prepare.yml

- name: Deploy application
  ansible.builtin.import_playbook: playbooks/deploy.yml

- name: Post-deployment verification
  ansible.builtin.import_playbook: playbooks/verify.yml
```

Imported files must contain a list of plays. For example, `playbooks/preflight.yml`:

```yaml
---
- name: Preflight checks on application machines
  hosts: app
  gather_facts: true

  tasks:
    - name: Accept only supported operating system families
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: Unsupported operating system
```

`playbooks/prepare.yml` file:

```yaml
---
- name: Prepare application host foundation
  hosts: app
  become: true

  tasks:
    - name: Ensure application user exists
      ansible.builtin.user:
        name: order-api
        system: true
        state: present

    - name: Create application directory
      ansible.builtin.file:
        path: /opt/order-api
        state: directory
        owner: order-api
        group: order-api
        mode: "0750"
```

`playbooks/deploy.yml` file:

```yaml
---
- name: Deploy artifact and configuration
  hosts: app
  become: true

  tasks:
    - name: Deploy artifact
      ansible.builtin.copy:
        src: ../files/order-api.tar.gz
        dest: /opt/order-api/order-api.tar.gz
        owner: order-api
        group: order-api
        mode: "0640"

    - name: Update configuration
      ansible.builtin.template:
        src: ../templates/order-api.conf.j2
        dest: /etc/order-api.conf
        owner: root
        group: root
        mode: "0640"
      notify: Restart order-api

  handlers:
    - name: Restart order-api
      ansible.builtin.service:
        name: order-api
        state: restarted
```

`playbooks/verify.yml` file:

```yaml
---
- name: Verify application after deployment
  hosts: app
  gather_facts: false

  tasks:
    - name: Check internal endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: false
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200
```

These examples represent a learning structure; before running them, replace the service name, user, paths, artifact, and endpoint according to your actual environment. `import_playbook` combines the plays into a single run, making the phase order immediately visible in the entrypoint.

### Note on Paths

Relative paths for task files, templates, and source files can be resolved according to the context of the playbook/role currently running. When splitting the structure, keep the layout clear and verify it with `--syntax-check`, `--list-hosts`, and a lab run. Inside a role, use the standard role layout and appropriate path variables instead of copying long relative paths from the root.

## 5. Splitting Tasks with import_tasks

`ansible.builtin.import_tasks` is a static import for a list of tasks. Ansible loads the task file when parsing the playbook. Syntax:

```yaml
tasks:
  - name: Load installation tasks
    ansible.builtin.import_tasks: tasks/install.yml

  - name: Load configuration tasks
    ansible.builtin.import_tasks: tasks/configure.yml
```

The imported file must contain a list of tasks, not a play with `hosts:`. Example:

```text
deploy.yml
tasks/
├── install.yml
├── configure.yml
└── verify.yml
```

`tasks/install.yml`:

```yaml
---
- name: Install base packages
  ansible.builtin.package:
    name:
      - python3
      - curl
    state: present

- name: Create application user
  ansible.builtin.user:
    name: order-api
    system: true
    state: present
```

`tasks/configure.yml`:

```yaml
---
- name: Ensure configuration directory exists
  ansible.builtin.file:
    path: /etc/order-api
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Generate configuration file
  ansible.builtin.template:
    src: order-api.conf.j2
    dest: /etc/order-api/order-api.conf
    mode: "0640"
```

In the parent playbook:

```yaml
---
- name: Configure order API
  hosts: app
  become: true

  tasks:
    - name: Install
      ansible.builtin.import_tasks: tasks/install.yml
      tags:
        - install

    - name: Configure
      ansible.builtin.import_tasks: tasks/configure.yml
      tags:
        - configure
```

With a static import, tasks are inserted into the play structure as if declared directly. Keywords such as `when`, `tags`, and `become` are inherited down to the imported tasks according to Ansible rules. If you attach `when` to an import, the condition can be evaluated on each imported task, not just once at import time. This is especially important if a task inside the file modifies a variable used in the condition.

Example:

```yaml
- name: Import task group only when installation is needed
  ansible.builtin.import_tasks: tasks/install.yml
  when: install_runtime | bool
```

The condition applies to the imported tasks. If the first task modifies a variable with `set_fact`, a subsequent task may be evaluated with the new value and be skipped. Do not treat `when` on an import as a file-level guard checked only once.

## 6. Using include_tasks for Dynamic Loading

`ansible.builtin.include_tasks` is dynamic reuse: the task file is loaded while the playbook is executing. It is appropriate when the filename or content to load depends on runtime variables/conditions or when you want to loop over a group of tasks.

Example selecting an installation file by OS family:

```yaml
---
- name: Install runtime by operating system
  hosts: app
  gather_facts: true
  become: true

  tasks:
    - name: Load tasks for Debian family
      ansible.builtin.include_tasks: tasks/install-debian.yml
      when: ansible_facts['os_family'] == 'Debian'

    - name: Load tasks for RedHat family
      ansible.builtin.include_tasks: tasks/install-redhat.yml
      when: ansible_facts['os_family'] == 'RedHat'
```

With a dynamic include, the condition on the include decides whether to load the file or not. Tasks inside the file do not automatically inherit the include's `when` condition the way a static import does; if you need a condition applied to every loaded task, you can use `apply:` or place explicit conditions on the tasks depending on your goal and Ansible version.

### Combining include_tasks with loop

A list of databases might need the same set of check tasks:

```yaml
- name: Check each database endpoint
  ansible.builtin.include_tasks: tasks/check-database.yml
  loop: "{{ database_targets }}"
  loop_control:
    loop_var: database
    label: "{{ database.name }}"
```

In `tasks/check-database.yml`:

```yaml
---
- name: Check current database endpoint
  ansible.builtin.debug:
    msg: "Checking {{ database.name }} at {{ database.host }}:{{ database.port }}"
```

The `database` variable provided by the outer loop can be used inside the included task file. Use an explicit `loop_var` to avoid colliding with `item` in an inner loop.

### Comparing import_tasks and include_tasks

| Criterion | `import_tasks` | `include_tasks` |
| --- | --- | --- |
| When is it loaded? | Static, when parsing the playbook | Dynamic, at execution time |
| Filename depends on runtime variables? | Not suitable for values known only at runtime | Can use runtime variables |
| Use `loop` on the call itself? | Does not support looping like a dynamic include | Yes |
| `when` on the call | Applied to each imported task | Decides whether the include is loaded |
| Tasks shown in listing/parse | Usually shown immediately in the structure | Only appear when the include runs; `--list-tasks` can be used but does not reflect all dynamic paths |
| Suitable for | Fixed steps, static structure | Runtime branches, looping over a group of tasks |

Choose the mechanism based on actual need. Do not use `include_tasks` just because it feels newer; static imports often make the structure clearer to readers and analysis tools. Conversely, do not use `import_tasks` when the filename genuinely depends on a result only available at runtime.

## 7. Impact on tags, when, and variables

Splitting files is not merely moving YAML around. Certain keywords change their scope depending on how the file is loaded.

### Tags

With a static import, tags attached to the import are inherited down to the imported tasks:

```yaml
- name: Installation task group
  ansible.builtin.import_tasks: tasks/install.yml
  tags:
    - install
```

With a dynamic include, a tag placed on `include_tasks` mainly applies to the include task itself; inner tasks do not automatically receive that tag as with a static import. If you want to pass tags down to the included content, use `apply:`:

```yaml
- name: Dynamic installation task group
  ansible.builtin.include_tasks:
    file: tasks/install.yml
    apply:
      tags:
        - install
  tags:
    - always
```

`always` ensures the include task is evaluated even when the user selects another tag; however, you must test tag behavior against the real playbook. Avoid overusing it because it can cause tasks to run in runs where operators assumed they had excluded them.

### Variables

Task files do not have a separate variable namespace like roles do. Variables in the play, inventory, or hostvars remain accessible according to normal Ansible scope and precedence. When passing data to a task group, you can use play variables or explicit parameters via a data structure.

Example:

```yaml
vars:
  app_config:
    name: order-api
    port: 8080

tasks:
  - name: Import task using app_config
    ansible.builtin.import_tasks: tasks/configure-app.yml
```

In the imported file:

```yaml
- name: Print application configuration
  ansible.builtin.debug:
    msg: "{{ app_config.name }} listens on {{ app_config.port }}"
```

When extracting into a role, consider placing customizable values in `defaults/main.yml` and using role-namespaced variable names, such as `order_api_port`, to minimize collisions with variables from other parts of the project.

### When and Runtime Conditions

If branching depends on the OS, facts must be gathered beforehand. If the condition depends on a task result, a dynamic include may be more suitable because the include is evaluated at runtime.

Example using a runtime variable:

```yaml
tasks:
  - name: Read component state
    ansible.builtin.command: /usr/local/bin/detect-runtime
    register: runtime_detection
    changed_when: false

  - name: Load task group based on detection result
    ansible.builtin.include_tasks: "tasks/runtime-{{ runtime_detection.stdout | trim }}.yml"
```

This is a pattern where output must be validated before using it in a filename. Do not interpolate untrusted data directly into an include path; validate it with an allowlist:

```yaml
- name: Allow only supported runtimes
  ansible.builtin.assert:
    that:
      - runtime_detection.stdout | trim in ['python', 'node']
```

## 8. When Should You Package into a Role?

A task file is a simple internal organization tool. When a component involves multiple resource types, variables, handlers, and templates, a role is usually a better boundary.

Example `order_api` role:

```text
roles/
└── order_api/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    ├── templates/
    │   └── order-api.conf.j2
    ├── files/
    │   └── order-api.tar.gz
    ├── meta/
    │   └── main.yml
    └── README.md
```

Purpose of each directory:

| Directory | Purpose |
| --- | --- |
| `defaults/main.yml` | Default values easily overridden from inventory/play |
| `vars/main.yml` | Internal role variables with higher precedence than defaults; avoid placing easily overridden environment config here unless necessary |
| `tasks/main.yml` | Entry point for the role's tasks |
| `handlers/main.yml` | Handlers owned by the role |
| `templates/` | Jinja2 templates |
| `files/` | Static files to be copied |
| `meta/main.yml` | Metadata, dependencies, and role info |

Example `roles/order_api/defaults/main.yml`:

```yaml
---
order_api_user: order-api
order_api_port: 8080
order_api_install_dir: /opt/order-api
order_api_service_name: order-api
```

`roles/order_api/tasks/main.yml`:

```yaml
---
- name: Create application user
  ansible.builtin.user:
    name: "{{ order_api_user }}"
    system: true
    state: present

- name: Create installation directory
  ansible.builtin.file:
    path: "{{ order_api_install_dir }}"
    state: directory
    owner: "{{ order_api_user }}"
    group: "{{ order_api_user }}"
    mode: "0750"

- name: Deploy configuration
  ansible.builtin.template:
    src: order-api.conf.j2
    dest: /etc/order-api.conf
    owner: root
    group: root
    mode: "0640"
  notify: Restart order API
```

`roles/order_api/handlers/main.yml`:

```yaml
---
- name: Restart order API
  ansible.builtin.service:
    name: "{{ order_api_service_name }}"
    state: restarted
```

Playbook calling the role:

```yaml
---
- name: Deploy order API
  hosts: app
  become: true

  roles:
    - role: order_api
      tags:
        - order_api
```

The role has a clear interface: variables prefixed with `order_api_` are customizable inputs; internal tasks and handlers carry out the service deployment responsibility. In projects using Ansible Galaxy collections, a role can live inside a collection namespace and be invoked by its fully qualified name depending on the distribution layout.

### Defaults or Vars?

- Place configuration variables that callers are allowed to change in `defaults/main.yml`.
- Use `vars/main.yml` for internal constants that genuinely need high precedence; avoid placing ports, environment paths, or commonly overridden parameters here.
- Do not store plaintext secrets in defaults or vars. Use Vault or a secret manager.
- Prefix variables with the role name to avoid collisions with same-named variables from inventories or other roles.

Do not turn a role into "another giant playbook" by stuffing everything into a single role. A role should represent a component or responsibility with a stable interface, not a catch-all directory for the entire project.

## 9. Using import_role and include_role

Roles can be invoked in several ways.

### The `roles` Keyword

```yaml
- name: Deploy base roles
  hosts: app
  become: true

  roles:
    - common
    - order_api
```

This declares roles as part of the play structure. Roles are processed as play-level roles; the declaration order makes the components in use immediately visible.

### `import_role`

Static role import:

```yaml
tasks:
  - name: Import order_api role tasks
    ansible.builtin.import_role:
      name: order_api
```

Appropriate when you want the role to appear as part of the static structure of the play. Keywords and tags apply according to static import rules.

### `include_role`

Dynamic role include:

```yaml
tasks:
  - name: Call role based on checked environment
    ansible.builtin.include_role:
      name: order_api
    when: deploy_order_api | bool
```

Use when you want the role invoked conditionally at runtime or looped over data. Example:

```yaml
- name: Configure multiple instances of the same component
  ansible.builtin.include_role:
    name: order_api
    public: false
  vars:
    order_api_port: "{{ instance.port }}"
  loop: "{{ order_api_instances }}"
  loop_control:
    loop_var: instance
    label: "{{ instance.name }}"
```

This pattern requires careful review if the role has tasks that create shared resources or share the same handler. Not every role is designed to be called multiple times with parallel configurations; verify idempotency and effects on shared files/services.

### Comparison

| Invocation | Type | Scenario |
| --- | --- | --- |
| `roles:` | Play-level role | Fixed list of roles |
| `import_role` | Static | Static structure, tags/tasks easy to inspect at parse time |
| `include_role` | Dynamic | Conditions/loops depend on runtime |

Just like with task files, choose static or dynamic based on runtime needs and analyzability. Do not choose out of habit alone.

## 10. Organizing a Complete Project Directory

A layout that can scale with project growth:

```text
ansible-project/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── site.yml
├── playbooks/
│   ├── preflight.yml
│   ├── deploy.yml
│   ├── verify.yml
│   └── maintenance.yml
├── roles/
│   ├── common/
│   ├── nginx/
│   └── order_api/
├── tasks/
│   ├── checks.yml
│   └── cleanup.yml
├── templates/
│   └── monitoring-agent.conf.j2
└── README.md
```

Several organizational principles:

1. **Clear entrypoint:** `site.yml` highlights the major phases without cramming every operation inside.
2. **Per-environment inventories:** staging and production are separated to reduce the risk of targeting the wrong hosts.
3. **Component-based roles:** `common`, `nginx`, and `order_api` are reusable responsibilities.
4. **Task files for internal logic:** `checks`/`cleanup` can be reused across plays without needing a full role yet.
5. **Managed collections/requirements:** record dependencies and versions so CI and the controller stay consistent.
6. **Secrets kept out of plaintext:** use Vault/secret managers, and control permissions and logs.
7. **README describing the interface:** purpose, input variables, handlers, dependencies, run commands, and limitations.

There is no single mandatory layout for every repository. Start small and only add organizational layers when real responsibility boundaries exist.

## 11. Verifying After Splitting

Moving tasks into new files can unintentionally alter relative paths, tags, variables, or handler ordering. After splitting, compare behavior.

### Checking Syntax and Host Scope

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-tasks
```

`--list-tasks` is useful for static imports, though it may not display all tasks loaded dynamically from `include_tasks`/roles when runtime conditions have not yet been evaluated.

### Checking Tags

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-tags
ansible-playbook -i inventories/staging/hosts.yml site.yml --tags deploy --list-tasks
```

If switching from `import_tasks` to `include_tasks`, re-verify tag behavior and how the include is selected. Do not assume an include's tag automatically propagates down to child tasks.

### Checking Behavior

For configuration file changes, you can run against staging with `--check --diff` if the modules support it, but do not treat check mode as sufficient proof for every task. Verify:

- Are the selected hosts the same as before the refactor?
- Do tasks run in the correct order?
- Are handlers still notified and flushed at the right time?
- Do variables and template paths still resolve as expected?
- Do `when`, tags, and loops have the same scope?
- Is re-running the playbook idempotent?
- Do error/rescue branches stop or recover properly?

Compare before/after using controlled output in lab/staging. Do not run a refactored playbook for the first time directly across all of production.

## 12. Complete Lab Playbook: Splitting Tasks by Responsibility

The following lab runs on `localhost` and only creates directories and files inside a subdirectory of the project. It demonstrates how an entrypoint imports smaller pieces of work.

Structure:

```text
reuse-lab/
├── site.yml
├── tasks/
│   ├── preflight.yml
│   ├── prepare.yml
│   └── verify.yml
└── templates/
    └── app.conf.j2
```

`site.yml`:

```yaml
---
- name: Practice splitting tasks by responsibility
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: true

  vars:
    app_name: order-api
    app_port: 8080
    lab_output_dir: "{{ playbook_dir }}/output"

  tasks:
    - name: Preflight input variable checks
      ansible.builtin.import_tasks: tasks/preflight.yml
      tags:
        - preflight

    - name: Prepare lab directory
      ansible.builtin.import_tasks: tasks/prepare.yml
      tags:
        - prepare

    - name: Verify results
      ansible.builtin.import_tasks: tasks/verify.yml
      tags:
        - verify
```

`tasks/preflight.yml`:

```yaml
---
- name: Validate name and port
  ansible.builtin.assert:
    that:
      - app_name is match('^[a-z][a-z0-9-]*$')
      - app_port | int >= 1
      - app_port | int <= 65535
```

`tasks/prepare.yml`:

```yaml
---
- name: Create lab output directory
  ansible.builtin.file:
    path: "{{ lab_output_dir }}"
    state: directory
    mode: "0700"

- name: Render lab configuration file
  ansible.builtin.template:
    src: "{{ playbook_dir }}/templates/app.conf.j2"
    dest: "{{ lab_output_dir }}/app.conf"
    mode: "0600"
```

`templates/app.conf.j2`:

```text
# Generated by Ansible
service={{ app_name }}
port={{ app_port }}
```

`tasks/verify.yml`:

```yaml
---
- name: Read generated configuration file
  ansible.builtin.slurp:
    src: "{{ lab_output_dir }}/app.conf"
  register: generated_config

- name: Confirm content
  ansible.builtin.assert:
    that:
      - "'service=order-api' in (generated_config.content | b64decode)"
      - "'port=8080' in (generated_config.content | b64decode)"
    success_msg: Lab configuration matches input variables
```

Run inside `reuse-lab/`:

```bash
ansible-playbook site.yml --syntax-check
ansible-playbook site.yml --list-tasks
ansible-playbook site.yml
ansible-playbook site.yml
```

The first run creates the directory and file; subsequent runs typically return `ok` if the content has not changed. This is an idempotent lab that does not modify system configuration outside the project directory.

### Try Switching Static Import to Dynamic Include

Replace an `import_tasks` call with `include_tasks`, for example:

```yaml
- name: Dynamically load verification step
  ansible.builtin.include_tasks: tasks/verify.yml
  when: run_verification | default(true) | bool
```

Set `run_verification: false` in vars to observe the include being skipped. Compare this with a static import whose `when` applies to each child task. Check tags again with `--list-tags` and actual runs to see the difference.

## 13. Common Errors When Splitting Playbooks

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `import_playbook` errors when placed under `tasks` | Module is only valid at the playbook level | Move the import to the top level alongside plays |
| `import_tasks` cannot read file | Wrong path or file is not a list of tasks | Verify the file, structure, and path context |
| `include_tasks` does not load expected file | Wrong runtime variable or include condition is false | Print/validate variables and check whether the include task ran |
| Task tags do not run as before after refactor | Inheritance differences between static import and dynamic include | Check `apply.tags`, tags on the include, and `--list-tags` |
| `when` evaluates differently | Static import applies condition to each task; dynamic include decides whether to load the file | Choose the mechanism matching the condition's intent |
| Variable not found after splitting | Changed scope/path or variable name | Identify variable source in inventory/play/role, use namespaced names |
| Template/file not found | Relative path changed when moving tasks or into a role | Use a clear layout; check search paths, use role paths inside roles |
| Handler does not run | Wrong notify name, task was not `changed`, or handler is in another play | Check handler name, scope, and order |
| Looping a role causes conflicting configurations | Role not designed for multiple instances or shared variables | Design dedicated inputs and verify idempotency |
| `--list-tasks` misses tasks | Tasks are loaded dynamically and have not executed | Check include conditions and run in staging with appropriate data |
| Entrypoint runs phases out of order | Relying solely on directory file listing order | Declare order explicitly in the entrypoint |
| Too many tiny files and includes | Splitting by line count instead of responsibility | Consolidate related tasks into meaningful boundaries |

When debugging, follow this sequence:

1. Verify that the entrypoint file calls the right playbook/task file/role.
2. Check the order and host scope of each play.
3. Determine whether reuse is static or dynamic.
4. Verify file paths, template paths, and search paths.
5. Check variables, conditions, loops, tags, and handlers.
6. Run syntax check, list hosts, list tasks/tags, and test in staging.
7. Re-run to verify idempotency.

## 14. Self-Check Exercises

1. Take a playbook with at least 10 tasks. Group the tasks into preflight, prepare, deploy, and verify; explain the boundary of each group.
2. Split the groups into task files and invoke them with `import_tasks`. Identify which variables are shared and which paths need adjustment.
3. Extract phases with distinct host scopes into separate playbooks and compose them with `import_playbook`. Demonstrate the play order via output.
4. Replace a static import with `include_tasks` driven by a runtime variable. Compare `when`, tags, and `--list-tasks`.
5. Pick a component with templates, handlers, defaults, and tasks; design it as a role. Write a prefixed input variable interface.
6. Compare invoking a role with `roles:`, `import_role`, and `include_role`; specify cases requiring runtime conditions or loops.
7. Relocate a template file after refactoring; check search paths and update references without hard-coding fragile paths.
8. Create an orchestration-only entrypoint playbook; readers should understand the deployment flow without reading every task detail.
9. Design a way to run only the verify phase using tags or a separate playbook. Explain the limitations of skipping dependent phases.
10. Build a pre/post-refactor verification checklist: host scope, variables, handlers, tags, failure behavior, and idempotence.

**Completion criteria:** you can organize a clean entrypoint, separate playbooks/task files/roles by responsibility, choose static or dynamic reuse appropriately, preserve host/vars/tags/handler behavior, and prove that the refactored playbook still executes correctly and repeatably.

## References

- [Ansible — Reusing playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): static and dynamic reuse, importing/including playbooks and tasks.
- [Ansible — Importing playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html#-importing-playbooks): composing playbooks with `import_playbook`.
- [Ansible — Reusing files and roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html): `import_tasks`, `include_tasks`, `import_role`, and `include_role`.
- [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): role structure, defaults, vars, tasks, handlers, templates, and files.
- [Ansible — Tags](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_tags.html): tag inheritance and tags with dynamic includes.
- [Ansible — Directory layout](https://docs.ansible.com/ansible/latest/tips_tricks/sample_setup.html): example project directory organization.
