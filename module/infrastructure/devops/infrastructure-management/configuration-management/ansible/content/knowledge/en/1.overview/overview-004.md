# Relationships Between Inventory, Play, Task, Module, Plugin, and Role in Ansible

## 1. Viewing Ansible as a Configuration Execution System

When managing a few servers, you can log in over SSH and run commands manually. When managing dozens or hundreds of machines, that approach is hard to repeat, hard to audit, and prone to configuration drift across machines. Ansible lets you describe the **desired state** in YAML and apply that description to the matching machines.

To read and design an Ansible system, you need to distinguish six closely related concepts:

- **Inventory** tells Ansible which machines it can manage, which groups they belong to, and information needed to connect to them.
- **Play** selects a set of machines from the inventory and defines the work to apply to that set.
- **Task** is a single work step inside a play or role, such as ensuring the Nginx package is installed.
- **Module** provides the operation requested by a task, such as managing packages, files, services, or accounts.
- **Plugin** extends how Ansible gathers inventory, connects, processes data, prepares execution, and formats output.
- **Role** packages multiple tasks together with variables, handlers, templates, and related resources to reuse a configuration capability.

A **Playbook** is a YAML file containing one or more plays. Thus, the playbook organizes plays, while the inventory is the data source describing managed machines. These two components work together when running `ansible-playbook`.

~~~mermaid
flowchart TD
    BOOK["Playbook: site.yml"] --> PLAY["Play: hosts = web"]
    INV["Inventory: web01, web02 in group web"] -->|"Select hosts matching hosts"| PLAY
    PLAY --> ROLE["Role: nginx"]
    PLAY --> DIRECT["Direct task in play"]
    ROLE --> ROLE_TASK["Tasks inside role"]
    DIRECT --> MODULE["Module: service, apt, template..."]
    ROLE_TASK --> MODULE
    PLUGINS["Plugins: inventory, connection, action, filter, callback..."] -.-> INV
    PLUGINS -. "Support execution process" .-> PLAY
    PLUGINS -. "Support processing and invoking actions" .-> ROLE_TASK
~~~

The diagram illustrates **organizational and dependency relationships**, not a rigid linear execution chain. For example, connection plugins may be used by Ansible throughout a run, while filter plugins process expressions when Ansible builds data or Jinja2 templates.

| Concept | Question to answer | Example |
|---|---|---|
| Inventory | Which machines/groups exist? | Group `web` containing `web01`, `web02` |
| Play | Which host group is targeted and in what context? | `hosts: web`, `become: true` |
| Task | What configuration step must be performed? | "Ensure Nginx service is running" |
| Module | How is the specific operation carried out? | `ansible.builtin.service` |
| Plugin | How does Ansible find hosts, connect, process, and orchestrate? | SSH, inventory, filter, callback plugins |
| Role | How is a configuration capability packaged for reuse? | Role `nginx` with tasks, handlers, templates |

## 2. Inventory Supplies Managed Targets; Play Selects Targets

An inventory can be written in INI or YAML format, or generated dynamically via an inventory plugin. An inventory typically contains:

- **Host**: logical name of a machine, such as `web01`.
- **Group**: set of hosts, such as `web` or `database`; a host can belong to multiple groups.
- **Inventory variables**: per-host/per-group data such as `ansible_host`, `ansible_user`, and specific configuration values.

Example static YAML inventory:

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          ansible_user: deploy
        web02:
          ansible_host: 192.0.2.11
          ansible_user: deploy
~~~

`web01` and `web02` are hostnames in Ansible; `ansible_host` specifies the actual connection address. The `192.0.2.x` addresses here are for documentation illustration only and do not represent reachable servers.

A play selects a group using the `hosts` key:

~~~yaml
- name: Configure web servers
  hosts: web
  gather_facts: true
  become: true
  tasks:
    - name: Ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
~~~

With the inventory above, the play targets both `web01` and `web02`. Another play in the same playbook can use `hosts: database` to work on a different group. At runtime, `--limit web01` narrows the selected host set; it does not modify the inventory or playbook files.

An inventory **does not execute tasks by itself**. It only describes targets and data. A play is what connects those targets to work. Inventory variables, play variables, role variables, and other variable sources are combined by Ansible according to variable precedence rules; you should not assume inventory variables always win or always lose against all other sources.

## 3. Play Organizes Execution; Task Describes Each Step

A play typically defines:

- `hosts`: host pattern to manage.
- `become`: whether to escalate privileges on managed hosts.
- `gather_facts`: whether to collect system information before regular tasks.
- `vars`: variables used within the play.
- `pre_tasks`, `roles`, `tasks`, and `post_tasks`: sections of work.

A **Task** describes a named action, the module or action to invoke, and parameters. A task can also include `when` (condition), `loop` (iterate over data), `register` (save result), `notify` (trigger handler), `tags`, or `delegate_to`.

Example:

~~~yaml
tasks:
  - name: Ensure Nginx package is installed
    ansible.builtin.apt:
      name: nginx
      state: present
    when: ansible_facts['os_family'] == 'Debian'
~~~

Here:

1. `name` explains the task's purpose in logs.
2. `ansible.builtin.apt` specifies the module used for package management.
3. `name: nginx` and `state: present` are input parameters for the module.
4. `when` decides whether the task runs on a specific host or is skipped.

A task **is not equivalent to a shell command**. Many modules operate by desired state: if the package is already installed properly, re-running the task will not reinstall it. This is *idempotence* (repeating without making unnecessary changes), a core principle in configuration automation. However, not every module or arbitrary command guarantees this property automatically.

Ansible executes tasks across selected hosts; under the default `linear` strategy, Ansible typically runs the same step on hosts in the current batch before moving to the next step. Hosts can be processed in parallel according to `forks` and `serial` settings. Therefore, "first task then second task" is the logical order of the play, not a guarantee that each host is processed completely sequentially one machine at a time.

## 4. Module Performs the Operation; Plugin Supports and Extends Execution

### What is a Module?

A module is the component that performs the operation requested by a task. Common modules include:

| Module (FQCN) | Purpose |
|---|---|
| `ansible.builtin.apt` | Package management on Debian/Ubuntu systems |
| `ansible.builtin.dnf` | Package management on DNF-based systems |
| `ansible.builtin.copy` | Copy content or files to the target host |
| `ansible.builtin.template` | Render a Jinja2 template and deploy the file |
| `ansible.builtin.file` | Manage attributes, permissions, links, and existence of files/directories |
| `ansible.builtin.service` | Manage service state |
| `ansible.builtin.user` | Manage user accounts |

A name in the form `namespace.collection.module` is called a **Fully Qualified Collection Name (FQCN)**. Using FQCNs avoids ambiguity when multiple collections provide the same short name.

Most modules manage target hosts and execute in that host's environment over the connection established by Ansible. However, execution location depends on the module/action and options such as `delegate_to` or `connection: local`. Do not mechanically assume "every module always runs on the remote machine."

### How Does a Plugin Differ from a Module?

Plugins are the mechanism for extending Ansible's behavior. Different plugin types handle different responsibilities:

| Plugin type | Role in the Ansible flow |
|---|---|
| Inventory plugin | Generates host/group lists from static sources or external systems |
| Connection plugin | Establishes how Ansible communicates with a host, e.g., over SSH or WinRM |
| Action plugin | Prepares/coordinates task processing on the control node, potentially invoking a module on the target host |
| Lookup plugin | Reads data from control-node-side sources for use in Jinja2 expressions |
| Filter plugin | Transforms values in Jinja2 expressions, such as type conversion or list manipulation |
| Become plugin | Supports privilege switching when a task requires an elevated account |
| Strategy plugin | Determines how tasks are scheduled across hosts |
| Callback plugin | Controls logging, result display, or event emission |

The **Control node** is where Ansible commands run; the **managed node** is the host Ansible manages. For example, when using `ansible.builtin.template`, Jinja2 expressions are rendered on the control node and the resulting content is sent to the target host. An action plugin may participate in preparing this work. Meanwhile, the connection plugin handles communicating with the host. Plugins therefore participate at multiple points in the execution flow rather than being a single "plugin step" after a module.

A helpful distinction when reading a playbook: **a task states the intent, a module provides the operation, and plugins provide the mechanisms for Ansible to carry out that operation in a specific environment**. Some actions perform substantial processing in an action plugin, so the boundary "modules do all the work, plugins only assist" is not absolute either.

## 5. Role Bundles Tasks into a Reusable Configuration Capability

When a playbook accumulates many tasks for installing packages, placing configs, starting services, and handling changes, cramming everything under `tasks` quickly becomes hard to maintain. Roles organize them into files with clear responsibilities:

~~~text
ansible-demo/
├── inventory.yml
├── site.yml
└── roles/
    └── nginx/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        └── templates/
            └── site.conf.j2
~~~

A role may also include `files/`, `vars/`, `meta/`, and other directories. Key items in the example:

- `tasks/main.yml`: tasks executed by the role.
- `defaults/main.yml`: low-precedence default values, convenient for callers to override.
- `handlers/main.yml`: tasks triggered via `notify`, typically used to reload/restart services after configuration changes.
- `templates/`: Jinja2 templates that tasks can deploy to hosts.

A role can be invoked in a play via `roles:` or mechanisms such as `ansible.builtin.import_role` and `ansible.builtin.include_role`. A role **is not a module**: a role contains tasks, and each task uses an appropriate module or action.

## 6. End-to-End Example: From Inventory to Nginx Running on Two Machines

Suppose `web01` and `web02` are two Ubuntu/Debian machines with SSH access and appropriate `sudo` permissions, and both need Nginx configured from the same template. We use `inventory.yml` from Section 2, then create the following files.

**File `site.yml` — a play applying a role and a direct task:**

~~~yaml
- name: Standardize web servers
  hosts: web
  become: true
  gather_facts: true
  vars:
    nginx_port: 8080
  roles:
    - nginx
  tasks:
    - name: Ensure Nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

**File `roles/nginx/defaults/main.yml` — role default values:**

~~~yaml
nginx_port: 80
~~~

In this example, `nginx_port: 8080` in the play's `vars` overrides the role default of `80`. This is a concrete example of variable precedence; Ansible has many other variable sources with their own rules.

**File `roles/nginx/tasks/main.yml` — tasks performing configuration:**

~~~yaml
- name: Install Nginx package
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true

- name: Deploy Nginx config from template
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/ansible-demo.conf
    owner: root
    group: root
    mode: '0644'
  notify: Reload nginx
~~~

**File `roles/nginx/templates/site.conf.j2` — configuration template:**

~~~nginx
server {
    listen {{ nginx_port }};
    server_name _;

    location / {
        return 200 "Configured by Ansible\n";
    }
}
~~~

**File `roles/nginx/handlers/main.yml` — handling configuration changes:**

~~~yaml
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
~~~

The example uses the `apt` module, so it targets Debian/Ubuntu. For other operating systems, you need to change the package installation method and possibly the configuration path. Practitioners must replace illustrative IPs with real IPs and ensure Nginx accepts the generated configuration on their system.

### How Does Ansible Process This Example?

1. `ansible-playbook` reads `site.yml` and loads the specified inventory.
2. `hosts: web` selects `web01` and `web02` from the inventory. The connection plugin communicates with each machine; `become: true` requests privilege escalation for appropriate steps.
3. With `gather_facts: true`, Ansible collects system data before regular tasks.
4. In this play, the `nginx` role runs before the direct `tasks` section. The `apt` task ensures the package is installed; the `template` task renders content with `nginx_port = 8080` and updates the file on the host if needed.
5. If the template modifies the file, `notify: Reload nginx` flags the handler. Handlers normally run at the play's handler execution point, not immediately after each notification; multiple notifications of the same name can be coalesced into one run per host.
6. The direct task in the play uses the `service` module to ensure Nginx is enabled at boot and running.
7. The notified handler reloads Nginx; the callback plugin prints `ok`, `changed`, `skipped`, or `failed` results for each host.

The key point is that **the same task structure is applied to matching hosts**, while Ansible evaluates changes against each host's actual state. A host already properly configured can return `ok`, while a host missing configuration returns `changed`.

> **Note on ordering:** when declaring roles with `roles:` as above, the role's tasks usually run before tasks listed under `tasks:`. If you want to insert a role at a specific position in a task list, consider `import_role` or `include_role` and understand the difference between static and dynamic inclusion.

## 7. Inspecting Layer by Layer Before Applying Changes

Rather than running immediately across many machines, inspect in order from data to execution:

~~~bash
# 1. Inspect inventory and group/host structure
ansible-inventory -i inventory.yml --graph

# 2. Check playbook syntax and role loading
ansible-playbook -i inventory.yml site.yml --syntax-check

# 3. See which hosts the play will target
ansible-playbook -i inventory.yml site.yml --list-hosts

# 4. List tasks known before execution
ansible-playbook -i inventory.yml site.yml --list-tasks

# 5. Estimate changes, with diffs where modules support it
ansible-playbook -i inventory.yml site.yml --check --diff

# 6. Only execute after checks pass
ansible-playbook -i inventory.yml site.yml
~~~

`--syntax-check` does not prove SSH connectivity succeeds or that Nginx configuration is valid. `--list-tasks` may not show all tasks added dynamically at runtime. `--check` and `--diff` also depend on each module/action's support level, so they do not replace testing in an appropriate environment.

When you need to verify on one host first, you can use:

~~~bash
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

Limiting hosts helps evaluate impact on a smaller scale, especially when a playbook reuses roles across multiple host groups.

## 8. Common Confusions When Combining the Six Concepts

| Misconception | Correct understanding |
|---|---|
| "Inventory decides what to install." | Inventory provides hosts/groups and variables; the play along with tasks/roles decides the work. |
| "Play and playbook are the same thing." | A playbook can contain multiple plays; each play has its own target hosts and execution context. |
| "A task is a role." | A task is a single step; a role can contain multiple tasks, handlers, templates, and variables. |
| "Roles replace modules." | Tasks inside a role still need modules/actions to perform changes. |
| "A plugin is a configuration command written like a task." | Most plugins participate in Ansible's execution mechanics, such as connections, data filtering, inventory, or log output. |
| "Every task runs exactly once across the whole playbook." | Tasks are typically evaluated per host matching the play; `loop`, conditions, delegation, and execution strategies alter actual execution. |
| "Re-running a playbook always causes changes." | State-managing modules usually avoid changes when the system is already right, though tasks using arbitrary commands or modules with limited support may still cause changes. |
| "Having `notify` reloads the service immediately." | Handlers are scheduled and usually run at the handler flush point; only hosts that received a matching notification run that handler. |

When analyzing any playbook, trace step by step: **which hosts are in the inventory → which hosts the play selects → which roles and tasks execute → which module/action each task invokes → which plugins participate in fetching data, connecting, processing, and reporting results**. This tracing method helps pinpoint the right place when tuning configurations, reusing roles, reviewing changes, and troubleshooting multi-machine deployments.
