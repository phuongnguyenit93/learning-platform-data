# Execution Flow from Input Data to Target Machine State in Ansible

## 1. Objectives and Big Picture

Ansible automates bringing managed machines to a desired configuration state. Operators describe **which machines to act on**, **which configuration values to use**, and **which tasks to perform**; Ansible combines that data, connects to each machine, runs modules, and returns verifiable results. This approach fits consistent infrastructure management across many machines: installing packages, creating files, configuring services, managing users, and deploying applications.

After this lesson, learners will be able to:

- Trace the flow of data from inventory, playbook, variables, templates, and runtime config to target machines.
- Explain when Ansible resolves hosts, gathers facts, evaluates conditions, renders Jinja2, and executes modules.
- Distinguish between desired state, actual state, and `ok` / `changed` / `failed` / `unreachable` results.
- Read a complete example to predict what changes on the target machine during the first run and subsequent runs.
- Check scope, preview changes, and recognize the limitations of `--check` before operating in production.

**Key takeaway:** a playbook describes the steps to bring the system to the desired state; the **modules** themselves perform or verify changes on the target machine. Ansible does not synchronize an entire machine into a shared "configuration snapshot," nor does it guarantee that an arbitrary playbook can be re-run without producing changes.

### Participating Components

| Component | Role in the flow |
| --- | --- |
| **Control node** | Machine running `ansible-playbook`, reading inputs, orchestrating plays and tasks, opening connections, and aggregating results. |
| **Inventory** | Declares hosts, groups, connection addresses, and potentially per-host/group variables; can be a static file or dynamic inventory. |
| **Playbook** | YAML file containing plays; each play selects hosts and declares a sequence of tasks, roles, handlers, and execution settings. |
| **Variables / facts** | Data used to decide tasks and configuration values; facts are system information gathered from target machines when fact gathering is enabled. |
| **Jinja2 template** | Combines a template with variables in each host's context to generate content or values passed to modules. |
| **Plugins, collections, modules** | Plugins support inventory, connections, orchestration, and other behaviors; collections package Ansible content; modules perform specific tasks. |
| **Managed node** | Target machine whose actual state is inspected and modified; normally does not require installing a persistent Ansible agent. |

For typical Linux/Unix targets, the control node usually connects over **SSH**; many Python modules require a compatible Python interpreter on the target machine. Other cases use distinct mechanisms, such as WinRM/PSRP for Windows or `network_cli`/`httpapi` for network devices. Thus, "Ansible always uses SSH and Python on every machine" is a misconception.

## 2. Execution Flow from Input to Result

```mermaid
flowchart TD
    A["Inputs: inventory, playbook, variables, templates, Vault, ansible.cfg, and CLI"]
    B["Control node loads configuration, inventory, and playbook"]
    C["Select play, matching hosts, and run scope"]
    D["Connect to target machines; gather facts if enabled"]
    E["For each task and host: merge variable context, evaluate when/tags, render Jinja2"]
    F["Action/connection plugin dispatches request and runs module"]
    G["Module checks current state and applies needed changes"]
    H["Receive ok/changed/failed/unreachable result; update registered vars"]
    I["If task changed and has notify: queue handler to run"]
    J["Run pending handlers and summarize PLAY RECAP"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> E
    I --> J
```

The diagram shows a typical path. Ansible processes **multiple hosts and multiple tasks**, so steps `E`–`I` repeat across hosts, tasks, and execution batches; not every task opens a new connection or runs code on the target machine. Some tasks, action plugins, and lookups execute mainly or entirely on the control node.

### Phase A — Receiving Inputs and Determining Scope

When `ansible-playbook` is invoked, Ansible parses CLI options, locates the effective Ansible configuration, loads the inventory, and parses the playbook. A typical command looks like:

```bash
ansible-playbook -i inventory.ini site.yml --limit web01
```

Here `-i` selects the inventory, `site.yml` is the playbook, and `--limit` narrows the set of hosts eligible to run. Inside the playbook, `hosts: web` further restricts the play to group `web`; **the actual set of hosts executed is the intersection of the host pattern and applied limits**, evaluated against the actual inventory. `--tags` / `--skip-tags` can also select tasks by tag.

Settings such as `ansible.cfg`, environment variables, CLI options, playbook keywords, and variables follow dedicated precedence rules. Do not assume "a configuration declared later in any file always wins." For variables specifically, Ansible defines many precedence levels; for example, `group_vars`, `host_vars`, play `vars`, role defaults, and `--extra-vars` do not have equal priority. When two sources define the same variable name, consult **variable precedence** to determine the final value.

### Phase B — Preparing Per-Host Context

Ansible resolves the variables used for each host from inventory, `group_vars`, `host_vars`, playbooks, roles, and other configured sources. Connection variables such as `ansible_host` and `ansible_user` help determine the address and login account. Variables inside Jinja2 expressions are evaluated in the host and task context at the time of use; do not imagine all templates are rendered once at the very start of the playbook.

If a play enables `gather_facts: true`, Ansible normally collects target machine information before the play's regular tasks. Facts such as operating system, architecture, or network interfaces are only available after they have been gathered or loaded from an appropriate facts source. Setting `gather_facts: false` reduces overhead at the start of a play, but tasks relying on facts must obtain the needed data another way.

### Phase C — Orchestrating and Executing Tasks

Each task specifies a module, such as `ansible.builtin.apt`, `ansible.builtin.template`, or `ansible.builtin.service`, along with parameters. Before invoking the module, Ansible may evaluate `when`, process loops, render Jinja2 values, and execute the action plugin's control-node logic. Then, depending on the connection plugin, Ansible sends the request to the target machine, optionally using `become` for privilege escalation, and collects the module's return values.

State-managing modules can compare **actual** against **desired** state. For example:

- `apt: {name: nginx, state: present}` checks whether the package is installed and installs it if missing.
- `template: {src: site.conf.j2, dest: /etc/nginx/conf.d/site.conf}` renders content from variables and updates the target file when content or other managed attributes do not match.
- `service: {name: nginx, state: started}` ensures the service is running; it does not request a restart on every playbook run.

This is the practical meaning of **idempotency**: when there are no external changes and the state already meets requirements, re-running properly designed tasks typically produces no new changes. This property depends on the module and how the task is written. For instance, `ansible.builtin.shell` or `command` does not inherently know the "desired state" of an arbitrary command; `creates`, `removes`, conditionals, or proper state-management approaches are needed for stable repeat execution.

### Phase D — Receiving Results and Triggering Related Actions

A task can return:

| Result | Operational meaning |
| --- | --- |
| `ok` | Task completed and reported no changes applied. |
| `changed` | Module reported a state change or, in check mode, predicted a change would be needed. |
| `skipped` | Task did not run, e.g., because `when` evaluated to false. |
| `failed` | Task ran but encountered an error; the accompanying message helps identify the cause. |
| `unreachable` | Ansible could not reach the host via the selected connection method. |

Results may also include `stdout`, `stderr`, `rc`, `diff`, `ansible_facts`, or module-specific data. `register` stores results for subsequent tasks—for example, checking `web_result.changed` in a condition. With `notify`, **only a task reporting `changed` notifies the handler**. A handler notified multiple times normally runs only once at the corresponding handler flush point; handlers usually run after the play's task sections and can be flushed early with `ansible.builtin.meta: flush_handlers`.

The final `PLAY RECAP` output summarizes results **per host**. It shows which hosts changed, failed, or were unreachable; the recap alone does not verify that the application meets all business requirements. Real-world verification also requires health checks, tests, service observation, and appropriate acceptance criteria.

## 3. End-to-End Example: Bringing Web Servers to Desired Nginx State

Suppose there are two Debian/Ubuntu machines managed over SSH, the connecting user can use `sudo`, and the control node has Ansible along with the required collections/modules installed. The goal is to ensure Nginx is installed, serves on the configured port, and starts on boot. The IP addresses belong to the documentation range and must be replaced with real machine addresses in a lab environment.

```text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── templates/
│   └── site.conf.j2
└── site.yml
```

**File `inventory.ini` — which machines to manage:**

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deployer
web02 ansible_host=192.0.2.11 ansible_user=deployer
```

`web01` and `web02` are hostnames in the inventory; `ansible_host` specifies the connection address. Both belong to group `web`, so a play with `hosts: web` selects both unless restricted otherwise.

**File `group_vars/web.yml` — shared data for the group:**

```yaml
site_port: 8080
site_message: "Managed by Ansible"
```

**File `templates/site.conf.j2` — configuration generated on each host:**

```jinja2
server {
    listen {{ site_port }};
    server_name _;

    location /health {
        default_type text/plain;
        return 200 "{{ site_message }}";
    }
}
```

When rendered for `web01` or `web02`, both Jinja2 expressions pull values from `group_vars/web.yml`. The desired result in `/etc/nginx/conf.d/training.conf` contains `listen 8080;` and `return 200 "Managed by Ansible";`. This is a concrete example showing how **input data becomes file content on the target machine**.

**File `site.yml` — sequence for applying state:**

```yaml
---
- name: Configure Nginx for Debian/Ubuntu web servers
  hosts: web
  become: true
  gather_facts: true
  serial: 1

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Generate website config from template
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/training.conf
        owner: root
        group: root
        mode: '0644'
      notify: Reload Nginx

    - name: Ensure Nginx is active and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

In this example, `become: true` enables executing tasks requiring administrative privileges; that elevation only works when `sudo`/privilege escalation is properly configured on the host. `serial: 1` processes hosts in batches of one machine at a time, useful when changing a service carrying live traffic. Even so, real Nginx configuration may still depend on other files on the host; inspect the overall configuration before using in production.

### Tracing the First Run

1. `ansible-playbook` loads `inventory.ini` and `site.yml`; the play selects group `web`. Because of `serial: 1`, `web01` and `web02` are processed in single-host batches (exact ordering depends on Ansible's host ordering).
2. The control node connects to the host, runs `gather_facts`, and builds a context with `site_port=8080` and `site_message="Managed by Ansible"`.
3. The `apt` task checks for the `nginx` package. If absent, it installs it and reports `changed`.
4. The `template` task renders Jinja2 using the host's data and creates or updates `training.conf`. If content or attributes differ from desired state, the task reports `changed` and triggers `notify` for the `Reload Nginx` handler.
5. The `service` task ensures Nginx is running and enabled at boot; if a change is needed, it reports `changed`.
6. When reaching the handler flush point, Ansible reloads Nginx if the handler was notified. After completing this host batch, Ansible moves to the next batch; `PLAY RECAP` summarizes results for all hosts at the end of the run.

**Re-running when nobody modified configuration:** the package install, template, and service state tasks will typically return `ok`. Since the template is no longer `changed`, the reload handler is not notified. If an administrator manually edits `training.conf` on `web02`, the next run can detect the difference, rewrite the content from the template, and reload the service only on the changed host. That is how **configuration drift** is remediated by re-running the playbook.

Do not assume an entire playbook has automatic rollback: if a task in the middle fails, changes from earlier tasks may remain in place. Multi-machine transactions, application recovery, and rollbacks must be designed separately.

## 4. What Happens When Running Across Many Machines?

If `serial` is omitted, the default `linear` strategy generally runs the same task across hosts in the current batch, with concurrency bounded by `forks`, before moving to the next task. Specifically, a play may process the `apt` task across many machines before processing the `template` task on those machines. `serial` splits hosts into smaller batches; `strategy`, `throttle`, and `forks` further influence scheduling.

This has three important implications:

- **Variables and facts carry host context:** the same template can produce different content on different hosts if `host_vars` differ.
- **Change results are per host:** `web01` may return `ok`, while `web02` returns `changed` or `unreachable` on the very same task.
- **Handlers are also host-scoped:** a host whose `template` task changed receives the reload notification; a host with no change does not necessarily reload.

Tasks using `delegate_to`, `run_once`, `local_action`, or plays using `connection: local` can shift execution away from the host currently being evaluated. When analyzing a complex playbook, inspect both **the host providing the variable context** and **the machine executing the task**, because these two locations do not always match.

## 5. Controlling Changes Before Applying Them

Before operating, verify inventory, host scope, and playbook structure:

```bash
# View inventory as parsed by Ansible
ansible-inventory -i inventory.ini --graph

# View hosts selected for the play
ansible-playbook -i inventory.ini site.yml --list-hosts

# Check YAML/playbook syntax at the Ansible level
ansible-playbook -i inventory.ini site.yml --syntax-check

# Simulate changes and view diffs on a single host
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Apply for real, limiting to one host first
ansible-playbook -i inventory.ini site.yml --limit web01
```

`--syntax-check` does not guarantee modules will run successfully or that application configuration is valid on the target machine. `--check` is **simulation mode**: supporting modules predict whether changes are needed without applying them; unsupported modules may skip or fail to provide useful predictions. If a check-mode task simulates installing a package but a later task needs a directory created by that package, simulated output may differ from a real run. `--diff` only shows differences where modules support it and must not leak sensitive data. Once a baseline environment exists, combine simulation, running on a test host, and verifying actual results.

For sensitive tasks, never place passwords or API tokens directly inside shareable playbooks or inventories. **Ansible Vault** encrypts data at rest (such as variable files), and Ansible decrypts it for use at execution time; `no_log: true` and `diff: false` on appropriate tasks help avoid exposing values in output. Vault does not automatically protect secrets once decrypted and used during execution, so access controls and logging systems must still be managed properly.

## 6. Diagnosing Errors Based on Position in the Flow

| Symptom | Where to check | Verification hints |
| --- | --- | --- |
| `skipping: no hosts matched` | Inventory, `hosts`, `--limit` | `ansible-inventory --graph`, `--list-hosts`; verify group and host names. |
| `UNREACHABLE` | Address, DNS, SSH/WinRM, authentication, firewall | Check `ansible_host`, `ansible_user`, connection method, and access permissions. |
| `VARIABLE IS NOT DEFINED` | Variable name and scope, timing of facts | Check `group_vars`, `host_vars`, `vars`, prior tasks, and `gather_facts`. |
| Template/Jinja2 error | Expression, data, and variable type | Check input values, variable names, filters; check which specific host is rendering. |
| `Permission denied` | `become`, SSH account, file permissions | Check permissions on the host, sudo config, and `owner`/`mode` attributes. |
| Task reports `changed` every run | Module or task not detecting state accurately | Check `state` parameter, file comparison, `shell`/`command` usage, `changed_when`. |
| File changed but service did not pick up config | `notify`, handler, run condition, and config validity | Check whether the task reported `changed`, whether the handler ran, and inspect service config and logs. |

When more detail is needed, use `-v` or increase verbosity in a controlled manner. For tasks containing sensitive data, never push full debug output to shared logging systems. Isolate every error along the path **inputs → host selection → variable context → connection → module → result → handler**, instead of blindly re-running the whole playbook without reading the output.

## 7. Check Your Understanding

1. Inventory contains `web01` and `web02`, the play has `hosts: web`, and the command includes `--limit web02`. Which host receives the tasks? What happens if `web02` is not in group `web`?
2. `site_port` is set to `8080` in `group_vars/web.yml`, while `host_vars/web02.yml` sets `9090`. How will `training.conf` differ on each machine?
3. The `template` task reports `ok` on `web01` and `changed` on `web02`; both have `notify: Reload Nginx`. On which host does the handler run?
4. Why cannot `--check` be treated as definitive proof that a real run will succeed, especially when no packages are installed yet on the machine?
5. If re-running a playbook includes `shell: date > /tmp/run.txt`, why can you not conclude the whole playbook is idempotent?

**Reference answers:** (1) Only `web02` if it matches both `hosts` and `--limit`; otherwise no hosts match. (2) `web01` uses `8080` and `web02` uses `9090`, assuming no higher-precedence variable overrides them. (3) `web02`, because only that host reported a change. (4) Check mode depends on module support and does not create real prerequisites. (5) Arbitrary commands do not provide desired-state comparison automatically, so run conditions and change reporting must be managed explicitly.

## References

- [Ansible — Creating a playbook](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
