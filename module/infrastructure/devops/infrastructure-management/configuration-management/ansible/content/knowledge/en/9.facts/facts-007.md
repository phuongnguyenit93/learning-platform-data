# Distinguishing Per-Host Facts from Control Node Data in Ansible

## 1. One Playbook, Data from Two Different Machines

Ansible typically runs on a **control node** and manages one or more **managed nodes** (target machines). When running a playbook, Ansible needs both data from the target machines—such as operating system, hostname, and network addresses—and data from the control node, such as environment variables of the `ansible-playbook` process or source template files.

A common point of confusion is: **just because a Jinja2 expression is evaluated on the control node does not mean every variable in that expression describes the control node**. For example:

~~~yaml
- name: Display two data sources
  ansible.builtin.debug:
    msg:
      managed_hostname: "{{ ansible_facts['hostname'] }}"
      controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Here:

- `ansible_facts['hostname']` describes **the host currently being processed by the play**, provided that host's facts have been gathered.
- `lookup('ansible.builtin.env', 'HOME')` reads `HOME` from **the Ansible process environment on the control node**.

When the play processes `web01`, the target host's hostname might be `web-prod-a`, while the control node's `HOME` is `/home/runner`. When moving on to `web02`, the target hostname may differ, while `HOME` of the same control node process normally stays the same.

This distinction directly affects how you write `when` conditionals, templates, roles, dynamic inventories, deployment scripts, and pre-run change verification workflows.

## 2. How Does Data Flow Through Ansible?

~~~mermaid
flowchart TD
    C["Control node<br/>ansible-playbook, inventory, lookup, template"]
    I["Inventory<br/>web01, web02 + ansible_host"]
    P["Playbook / task<br/>hosts: web"]
    H1["Managed host web01<br/>hostname, OS, RAM, IP"]
    H2["Managed host web02<br/>hostname, OS, RAM, IP"]
    F1["web01's own facts"]
    F2["web02's own facts"]
    C --> I --> P
    P -->|"SSH / connection plugin"| H1
    P -->|"SSH / connection plugin"| H2
    H1 -->|"setup / gather_facts"| F1
    H2 -->|"setup / gather_facts"| F2
    F1 -.->|"Bound to web01 context"| P
    F2 -.->|"Bound to web02 context"| P
    C -.->|"lookup / controller environment"| P
~~~

The diagram illustrates the logical flow. In practice, multiple connection plugins may be used, hosts may execute in parallel, and Ansible may use a fact cache if configured.

**Facts** are data Ansible gathers or stores per host. On Linux machines, `ansible.builtin.setup` is the module typically used to collect system information. Facts can include OS version, architecture, hostname, and network details. Not every fact is guaranteed to be available on every device, OS, or gathering configuration.

Conversely, the **control node** is where Ansible loads playbooks, inventories, collections, plugins, and most local source files; lookup plugins are usually evaluated on the control node. These are two distinct roles even though in some practice exercises `localhost` acts as both the control node and the target host.

## 3. Comparison Table of Common Data Sources

| Expression / Source | Whose Data Does It Reflect? | Conditions or Notes |
|---|---|---|
| `ansible_facts['hostname']` | Host currently being processed | Requires host facts; does not have to match inventory alias |
| `ansible_facts['distribution']` | Target host, e.g., Ubuntu | Requires fact support and prior gathering |
| `ansible_facts['os_family']` | Target host, e.g., Debian | Depends on fact gathering capability |
| `ansible_facts['env']['HOME']` | Process environment on target host when facts were gathered | Can be affected by user/`become` and gathering timing |
| `inventory_hostname` | Logical host name in inventory | An Ansible special variable, **not an OS-returned fact** |
| `ansible_host` | Configured connection address for the host | Usually from inventory or variable sources; not proof of host's actual IP |
| `group_names` | Host's groups in inventory | Special variable, not gathered OS data |
| `hostvars['web02']` | Variable store of host `web02` in inventory/play context | Only contains facts already gathered or loaded from an appropriate cache |
| `lookup('ansible.builtin.env', 'HOME')` | Control node | Reads the environment of the running Ansible process |
| `lookup('ansible.builtin.file', 'files/banner.txt')` | File searched via lookup paths on the control node | Relative paths depend on the lookup search context |
| `ansible.builtin.command: hostname` | Host executing the task | Defaults to target host; changeable via `delegate_to`/connection |

**Inventory**, **facts**, and **control node data** sources can all appear in the same task, yet serve different purposes. Do not use `ansible_host` in place of the OS hostname; likewise, do not use `lookup('env', 'HOME')` to infer the home directory of the SSH account on a remote target machine.

## 4. Gathering Facts for Each Managed Host

### `gather_facts: true`

By default, a play can gather facts at the beginning of the play before running normal tasks. Written explicitly:

~~~yaml
---
- name: Inspect web machines
  hosts: web
  gather_facts: true
  tasks:
    - name: Display OS and hostname of each host
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          system_hostname: "{{ ansible_facts['hostname'] }}"
          os_family: "{{ ansible_facts['os_family'] }}"
          distribution: "{{ ansible_facts['distribution'] }}"
~~~

If the `web` group has two hosts, Ansible maintains separate variable contexts for each host. `inventory_hostname` may be `web01` while `ansible_facts['hostname']` is `app-01`. Facts of `web01` do not turn into facts of `web02` when moving to the next host.

In Linux environments over SSH, fact gathering usually requires a working connection and compatible Python on the target machine. If a host is unreachable or lacks the required execution environment, this phase can fail before configuration tasks run.

### `gather_facts: false` and Selective Gathering

For plays that do not need facts, you can save time with:

~~~yaml
---
- name: Work only with inventory host names
  hosts: web
  gather_facts: false
  tasks:
    - name: Display inventory name
      ansible.builtin.debug:
        msg: "Selected {{ inventory_hostname }}"
~~~

In this example, `inventory_hostname` still exists because it is an Ansible special variable. Conversely, `ansible_facts['distribution']` may not exist unless facts were gathered or loaded from a fact cache. Do not write conditionals relying on that fact while assuming it is guaranteed to be available.

When you need to gather at a specific point, use `ansible.builtin.setup`:

~~~yaml
---
- name: Gather facts on demand
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather a system fact subset
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution

    - name: Display distribution after gathering
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
~~~

`gather_subset` lets you select the fact scope. Supported subsets and fact names may vary across modules/versions, so check the documentation of your installed `ansible.builtin.setup` if optimizing deeply. The example above shows how to collect just one data group instead of all default facts; it is not meant to guarantee full data for all conditionals in a complex play.

### Facts Are Point-in-Time Snapshots

If a task changes the hostname or network interfaces **after** fact gathering, values already in `ansible_facts` do not automatically update right away. When fresh values are needed, re-gather the appropriate facts or use a dedicated task to verify current state.

When fact caching is enabled, it can also return data from a previous run. Do not treat stale facts as definitive proof of current IP addresses or service state for high-impact decisions.

## 5. Control Node Data: Environment, Source Files, and Lookups

### Environment Variables of the Ansible Process

In a Bash shell on the control node:

~~~bash
export DEPLOYMENT_STAGE=staging
ansible-playbook -i inventory.yml site.yml
~~~

Inside the playbook:

~~~yaml
- name: Read control node environment
  ansible.builtin.debug:
    msg:
      controller_stage: "{{ lookup('ansible.builtin.env', 'DEPLOYMENT_STAGE') }}"
      controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Both lookups read variables from the Ansible process and its inherited environment. They do not log into each remote machine to read `DEPLOYMENT_STAGE` or `HOME` there.

If a playbook is executed by a CI runner, `HOME` and `DEPLOYMENT_STAGE` reflect the runner's environment, which may differ from a developer's laptop. If an environment variable is unset, the `env` lookup can return an empty string; when a value is mandatory, validate it explicitly rather than silently using an invalid value.

> **Distinction:** environment variables like `ANSIBLE_CONFIG` and `ANSIBLE_FORKS` normally affect Ansible's own configuration on the control node. Meanwhile, the `environment:` keyword on a play/task sets the task's execution environment on the host running that task; it does not alter the `ansible-playbook` process environment.

### Source Files on the Control Node and Target Files on Managed Hosts

~~~yaml
- name: Copy configuration from control node to target host
  ansible.builtin.copy:
    src: files/banner.txt
    dest: /etc/motd
    owner: root
    group: root
    mode: '0644'
  become: true
~~~

With `ansible.builtin.copy` and default `remote_src`, `src` is a file searched on the control node according to playbook/role context, while `dest` is a path on the managed host. For `ansible.builtin.template`, Jinja2 is likewise rendered on the control node from the source template, and the resulting content is transferred to the target host.

Conversely, `ansible.builtin.fetch` pulls files **from the managed host back to the control node**. Therefore, before using any path in a task, make sure you know which machine the module expects that path to reside on.

### Lookup Reading Files on the Controller

~~~yaml
- name: Use source file content from the control node
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', 'files/banner.txt') }}"
~~~

The `file` lookup reads from the control side following Ansible's file search rules and play/role context. It **does not read** `/etc/motd` or any corresponding file on each managed host. To inspect file contents on a target host, use modules such as `slurp`, `stat`, or another appropriate task, depending on your goal and data protection needs.

## 6. End-to-End Example: One Play, Separate Facts per Host

Suppose the control node runs Linux, and two Ubuntu/Debian hosts are managed over SSH. Using inventory:

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
~~~

The `192.0.2.x` IPs are documentation-only illustrative addresses; to run for real, replace them with hosts the control node is authorized to reach.

Create playbook `compare.yml`:

~~~yaml
---
- name: Compare target host and controller data
  hosts: web
  gather_facts: true
  tasks:
    - name: Display data from its proper source
      ansible.builtin.debug:
        msg:
          inventory_alias: "{{ inventory_hostname }}"
          connection_address: "{{ ansible_host | default(inventory_hostname) }}"
          managed_hostname: "{{ ansible_facts['hostname'] }}"
          managed_distribution: "{{ ansible_facts['distribution'] }}"
          managed_home_at_gather: "{{ ansible_facts['env']['HOME'] | default('undefined') }}"
          controller_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Run in an environment with valid connectivity:

~~~bash
ansible-playbook -i inventory.yml compare.yml
~~~

Output can be understood via the following **illustrative** table (not actual execution output):

| Field | `web01` | `web02` | Source |
|---|---|---|---|
| `inventory_alias` | `web01` | `web02` | Logical name in inventory |
| `connection_address` | `192.0.2.11` | `192.0.2.12` | Connection variable from inventory |
| `managed_hostname` | `web-prod-a` | `web-prod-b` | Facts of each managed host |
| `managed_distribution` | `Ubuntu` | `Debian` | Facts of each managed host |
| `managed_home_at_gather` | `/home/deploy` | `/home/deploy` | Host environment at gathering time |
| `controller_home` | `/home/runner` | `/home/runner` | Ansible process environment on controller |

Actual values may differ. In particular, `ansible_facts['env']['HOME']` may reflect the user active during fact gathering, including any effect of `become`; do not assume this is always `ansible_user`'s home directory in every configuration.

**Takeaway from the example:** Ansible constructs the message on the control node while evaluating `ansible_facts[...]` within each managed host's context. The same expression on two hosts can produce two different results without needing two separate playbooks.

## 7. Control Node Facts Exist Only When You Actively Gather Them

`localhost` is a special host typically representing the machine running Ansible. If a playbook runs a play targeting `localhost` with a local connection, the gathered facts belong to the control node in that execution environment:

~~~yaml
# controller.yml
---
- name: Gather control node facts
  hosts: localhost
  connection: local
  gather_facts: true
  tasks:
    - name: Display controller hostname and OS
      ansible.builtin.debug:
        msg:
          controller_hostname: "{{ ansible_facts['hostname'] }}"
          controller_os: "{{ ansible_facts['distribution'] }}"
          controller_env_home: "{{ lookup('ansible.builtin.env', 'HOME') }}"
~~~

Run:

~~~bash
ansible-playbook -i 'localhost,' -c local controller.yml
~~~

This practice exercise can be tested right away on a Linux/WSL machine or control node environment supporting Python and Ansible without SSHing to other hosts.

**Do not assume `localhost` facts automatically appear in every playbook.** In a `hosts: web` play, `ansible_facts` by default belongs to each web host. To access controller facts in the same run, either run an earlier play targeting `localhost`, or gather via delegation and explicitly assign facts to `localhost`.

Running Ansible inside a container or CI causes `localhost` to be that container/runner environment, not necessarily a user's physical workstation. When you need the hostname or paths of a user's laptop while the playbook runs on a CI runner, `localhost` facts reflect the **runner**.

## 8. `hostvars`, `groups`, and Accessing Facts of Other Hosts

Several special variables help Ansible coordinate data across hosts:

- `inventory_hostname`: alias of the current host.
- `groups`: table of groups and hosts provided by inventory.
- `group_names`: groups of the current host, excluding `all`.
- `hostvars`: mapping from host names to the variables Ansible knows for each host.

Example displaying `web02`'s OS hostname inside a play targeting `web01`:

~~~yaml
---
- name: Gather facts for web group
  hosts: web
  gather_facts: true
  tasks:
    - name: Display current host's own name
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} -> {{ ansible_facts['hostname'] }}"

- name: Read web02 facts from another host
  hosts: web01
  gather_facts: false
  tasks:
    - name: Display web02's OS hostname
      ansible.builtin.debug:
        msg: "{{ hostvars['web02']['ansible_facts']['hostname'] }}"
~~~

The first play gathers facts across hosts in the `web` group; the second play uses `hostvars` to reference `web02`'s loaded facts. The example assumes both hosts were selected, gathered successfully, and not filtered out of the run.

If you run the playbook with `--limit web01`, `web02` may **not have its facts gathered** in the first play. In that case, `hostvars['web02']` may still hold inventory variables while lacking `ansible_facts['hostname']`, causing the example to fail unless a suitable fact cache exists. For data that may be absent, check existence or arrange a play to gather facts on required hosts first.

Do not confuse:

~~~yaml
inventory_alias: "{{ inventory_hostname }}"
system_hostname: "{{ ansible_facts['hostname'] }}"
other_system_hostname: "{{ hostvars['web02']['ansible_facts']['hostname'] }}"
~~~

The last two expressions both read **facts**, yet belong to two different hosts. The first expression is the inventory name and is not gathered from the operating system.

## 9. `delegate_to` Changes the Execution Host; It Does Not Change the Logical Host Context

By default, a task like:

~~~yaml
- name: Read hostname on managed host
  ansible.builtin.command: hostname
  register: hostname_result
  changed_when: false
~~~

runs the command on the current managed host (under standard remote connection models). Adding `delegate_to: localhost` runs the command **on the control node**:

~~~yaml
---
- name: Observe impact of delegation
  hosts: web
  gather_facts: false
  tasks:
    - name: Run hostname on controller
      ansible.builtin.command: hostname
      delegate_to: localhost
      register: controller_hostname_result
      changed_when: false

    - name: Compare execution target and original host
      ansible.builtin.debug:
        msg:
          play_host: "{{ inventory_hostname }}"
          command_executed_on: "{{ controller_hostname_result.stdout }}"
~~~

In the first task, each logical host `web01`/`web02` executes one delegated command on `localhost` (unless you change execution strategy). By default, the `register` result is attached to the task's original host. `inventory_hostname` in the subsequent task remains `web01` or `web02`; it does not suddenly switch to `localhost`.

### `delegate_facts`: Distinguishing Where Facts Are Gathered from Where They Are Assigned

Delegation also has a common pitfall when used with `setup`:

~~~yaml
- name: Gather facts from localhost and assign them to localhost
  ansible.builtin.setup:
  delegate_to: localhost
  delegate_facts: true
  run_once: true
~~~

If this task is placed in a play processing `web`, `setup` executes on `localhost`. `delegate_facts: true` instructs Ansible to assign the gathered facts to the delegated host (`localhost`), rather than assigning them by default to the task's original host. You can then reference `hostvars['localhost']['ansible_facts']` once the data is populated.

Do not use `delegate_to` and assume the current host's `ansible_facts` now holds the facts just gathered on the delegated machine. If you need controller facts, the clearest pattern for beginners is usually **a separate play `hosts: localhost` with `connection: local`** as in Section 7.

`run_once` typically limits execution to once per default batch; with `serial` or specialized strategies, check per-batch behavior. It does not substitute for explicitly specifying where facts should be stored.

## 10. How Do Facts, Inventory Variables, `register`, and `set_fact` Differ?

| Component | Where Does the Value Come From? | Typical Usage Scope |
|---|---|---|
| Gathered facts | `gather_facts`/`setup` on the respective host | OS, hostname, network addresses, hardware |
| Inventory variables | YAML/INI, inventory plugins, `group_vars`/`host_vars` | Aliases, SSH settings, per-environment variables |
| Special variables | Provided by Ansible at runtime | `inventory_hostname`, `groups`, `group_names` |
| `register` variables | Output of a recently executed task | `stdout`, `rc`, `changed`, module return data |
| `set_fact` | Computed and assigned within the playbook | Derived values, state markers for subsequent tasks |
| Controller lookup | Environment, files, sources accessed by lookup plugins | Control-side data or files |

Example registering the result of a command run on a managed host:

~~~yaml
- name: Read hostname directly on target machine
  ansible.builtin.command: hostname
  register: observed_hostname
  changed_when: false

- name: Compare command data and fact
  ansible.builtin.debug:
    msg:
      command_output: "{{ observed_hostname.stdout }}"
      gathered_fact: "{{ ansible_facts['hostname'] }}"
~~~

This example requires facts gathered beforehand. `observed_hostname.stdout` is the **task execution result** at runtime, while `ansible_facts['hostname']` is the **fact gathered** at gather time; they match in simple cases, yet can differ if the hostname changed or a cache is stale.

Example of a playbook-computed variable:

~~~yaml
- name: Choose config filename from OS fact
  ansible.builtin.set_fact:
    web_config_name: "{{ 'site-debian.conf' if ansible_facts['os_family'] == 'Debian' else 'site-other.conf' }}"
~~~

`web_config_name` is data **computed by the playbook from a fact**, not a filename automatically discovered on the OS. `set_fact` assigns host-scoped variables; with the `cacheable` option, separate fact-caching behavior and precedence rules apply.

## 11. Safety and Consistency When Combining Multiple Data Sources

In multi-host operations, using the right data source also prevents configuration drift:

1. Use facts to choose tasks/modules tailored to the **target machine**, such as OS family or architecture.
2. Use inventory and `hostvars` to hold **connection details, environment groups**, and host-specific configuration.
3. Use control-node lookups when you need **controller-owned data**, such as template files or CI runner environment variables.
4. Use role variables, `group_vars`, and Jinja2 to express **desired state**, avoiding conflating configured values with OS-observed truths.
5. When building high-impact logic based on facts, verify **facts are still fresh**, especially when fact caching is enabled.
6. Protect secrets with Vault or a controlled secrets system; avoid printing sensitive controller data or host facts into `debug` or logs.

An example selecting a package installation method based on a fact:

~~~yaml
- name: Install Nginx on Debian systems
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
  become: true
~~~

This task is appropriate only when `os_family` is available and the target machine has the `apt` package manager. When using a single playbook across Debian, Red Hat, Windows, and network devices, build proper conditionals and modules rather than inferring from the control node's operating system.

## 12. Common Errors and How to Trace Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| `ansible_facts['distribution']` is undefined | `gather_facts: false` with no `setup` run, or facts not loaded | Gather facts for the right host before using |
| `HOME` result is identical across all hosts | Used `lookup('ansible.builtin.env', 'HOME')` | To get target host's HOME, inspect the host's environment fact or run an appropriate task |
| `inventory_hostname` differs from OS hostname | Inventory alias differs from real machine name | Use `ansible_facts['hostname']` when the OS hostname is needed |
| `ansible_host` IP differs from network fact address | Connection address may be NAT, bastion, or management interface | Distinguish connection target from IP observed on the host |
| `hostvars['web02']` has host entry yet lacks facts | `web02` facts not gathered or excluded by `--limit` | Gather first; check caching and host data availability |
| `delegate_to: localhost` yields unexpected command output | Command ran on controller while `inventory_hostname` stayed original host | Distinguish execution host, logical host, and result/fact storage target |
| `ansible_facts['env']['HOME']` shows `/root` | Facts were gathered in a privilege-escalated context | Check `become` and user at gathering time |
| Play running in a container reports container hostname | `localhost` is the Ansible runtime environment | Identify the actual control node environment |
| Fact returns stale IP/OS | Fact cache or facts gathered before system changed | Refresh facts and verify current state |
| Using `copy src` fails with file not found | Assumed `src` was on the managed host | Check source file path on the control node and role lookup rules |

To diagnose systematically, verify in order:

~~~bash
# Check host names, groups, and inventory data
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01

# Check which hosts the play will select
ansible-playbook -i inventory.yml compare.yml --list-hosts

# Syntax check only
ansible-playbook -i inventory.yml compare.yml --syntax-check
~~~

`ansible-inventory --host` displays inventory data processed by Ansible; **it does not guarantee showing all facts and variables once a play runs**. When precise verification is needed, inspect values right at the consuming task on the specific host while avoiding printing secrets.

## 13. Self-Verification Exercises

**Part A — Control node only:**

1. Create `controller.yml` from Section 7 and run `ansible-playbook -i 'localhost,' -c local controller.yml`.
2. Record `controller_hostname`, `controller_os`, and `controller_env_home`. Identify which physical machine, WSL, container, or runner they describe.
3. Change `gather_facts: true` to `false` and observe what happens when the task still references `ansible_facts['hostname']`. Restore the value afterward.
4. Add an `ansible.builtin.setup` task before the `debug` task and verify that facts return.

**Part B — When two valid Linux managed hosts are available:**

1. Replace the documentation IPs in `inventory.yml` (Section 6) with accessible addresses, then run `ansible-inventory --graph` and `--list-hosts`.
2. Run `compare.yml` and compare `inventory_alias` with `managed_hostname`, and `managed_home_at_gather` with `controller_home`.
3. Add a play running on `localhost` to gather controller facts; identify how they differ from facts of the `web` group.
4. Try the `hostvars` example from Section 8, then run with `--limit web01` to see why referencing `web02`'s facts must account for gathering and caching conditions.
5. Try the `delegate_to: localhost` task from Section 9 and confirm command output reflects the controller while `inventory_hostname` remains the original host.

Whenever reading any value in Ansible, always determine three things: **which machine produced the value, which inventory host it is bound to, and when it was captured**. These three questions prevent mixing up managed host facts with control node data when deploying roles, templates, and playbooks across multiple machines.
