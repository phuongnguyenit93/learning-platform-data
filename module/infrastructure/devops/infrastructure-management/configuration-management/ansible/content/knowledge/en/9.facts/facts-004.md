# Using Facts to Adapt Tasks by Operating System in Ansible

A playbook is often applied to multiple machines running different operating systems. A web server group might include Ubuntu, Debian, Rocky Linux, or Red Hat Enterprise Linux (RHEL). Even with the same goal of "installing and starting a service," **package managers, service names, configuration paths, and software versions** can differ. If a playbook always calls `apt` or assumes every machine has `/etc/debian_version`, hosts running other operating systems will fail or be misconfigured.

Ansible provides **facts**—information describing a host's state and characteristics gathered via modules. Operating system facts allow a playbook to **make decisions based on actual host data**: choosing the package installation module, selecting the service name, placing templates at the right path, or rejecting unsupported operating systems. This lesson focuses on using facts to adapt tasks across a multi-host operations environment, combining inventory, playbooks, `when` conditionals, Jinja2, roles, and pre-deployment change verification.

## 1. What Are Facts? How Do They Differ from Inventory Variables?

**Facts** are information Ansible can retrieve from a host, typically during the `gather_facts` phase at the start of each play. On common Linux systems, `ansible.builtin.setup` provides most facts: OS family, distribution, version, CPU architecture, network interfaces, memory info, and many other details.

**Inventory variables** are data declared by operators or an inventory source, such as `ansible_host`, `ansible_user`, `app_environment`, or `app_port`. They tell Ansible where to connect and how to configure the application. Facts describe what Ansible observes from the target machine at gathering time.

| Source | Example | How It Appears |
| --- | --- | --- |
| Inventory / group vars | `ansible_host: 192.0.2.11`, `app_environment: staging` | Provided by an administrator or inventory plugin |
| Operating system facts | `ansible_facts['os_family']`, `ansible_facts['distribution']` | Gathered from the host, usually via `gather_facts` |
| Playbook-computed variables | `service_name`, `config_path` | `vars`, `set_fact`, role, or template |
| Task results | `package_result['changed']` | Returned by a module and saved via `register` |

For example, the inventory might declare a machine as `web01`, while the actual host is running Ubuntu. After gathering facts, Ansible knows the machine belongs to the `Debian` family, runs the `Ubuntu` distribution, and has a specific version. The playbook then relies on that data to choose the appropriate deployment steps.

> Facts depend on permissions, module execution capability, and actual host data. They may be missing, stale, or incomplete for container/chroot runtime environments. For critical changes, check **actual runtime conditions** as well rather than relying solely on the OS name.

## 2. Operating System-Related Fact Groups

After successful gathering, you normally access facts using the `ansible_facts` dictionary:

| Fact | Purpose | Possible Values |
| --- | --- | --- |
| `ansible_facts['os_family']` | Identifies OS family for general branching | `Debian`, `RedHat` |
| `ansible_facts['distribution']` | Identifies specific distribution | `Ubuntu`, `Debian`, `Rocky`, `RedHat` |
| `ansible_facts['distribution_version']` | Shows full distribution version | For example, `22.04` or `9.4` |
| `ansible_facts['distribution_major_version']` | Compares major version branches | `22`, `9` |
| `ansible_facts['system']` | Identifies underlying OS | `Linux`, `FreeBSD` |
| `ansible_facts['architecture']` | Target machine architecture | `x86_64`, `aarch64` |
| `ansible_facts['pkg_mgr']` | Indicates detected package manager | `apt`, `dnf` |
| `ansible_facts['service_mgr']` | Indicates service manager | `systemd`, `sysvinit` |
| `ansible_facts['python']` | Info on Python used on target host | Dictionary containing version and executable info |

These are **example values**, not guaranteed outputs for every distribution, Ansible version, or system. For instance, Ubuntu has `os_family = Debian` but `distribution = Ubuntu`; Rocky Linux typically belongs to the `RedHat` family while its distribution name is `Rocky`.

### Which Branching Granularity Should You Choose?

- If **two distributions share the same mechanism**—for example, both Debian and Ubuntu use APT—conditioning on `os_family` may be sufficient.
- If **package names, service names, or paths differ by distro**, check `distribution` or use a dedicated mapping table.
- If a configuration approach **only exists starting at a certain version**, also check `distribution_major_version` or specific compatibility data.
- If behavior depends on the **actual package/service manager**, you may need to inspect `pkg_mgr` / `service_mgr` or verify the corresponding capability rather than inferring solely from OS family.

Branch **at a level specific enough to be accurate**. Branching too broadly can miss exceptions; branching per version when logic is identical makes playbooks hard to maintain.

## 3. Gathering and Inspecting Facts Before Writing Conditionals

### 3.1. Automatic Gathering at Play Start

By default, Ansible usually gathers facts at the beginning of each play:

```yaml
---
- name: Inspect facts of Linux host group
  hosts: linux
  gather_facts: true

  tasks:
    - name: Print operating system facts
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"
          - "Version: {{ ansible_facts['distribution_version'] }}"
          - "Package manager: {{ ansible_facts['pkg_mgr'] }}"
```

`gather_facts: true` instructs Ansible to collect data before executing tasks under `tasks`. On Linux hosts, this typically requires connectivity and a compatible module execution environment, including Python for many modules. If fact gathering fails, tasks depending on facts will lack the expected data.

For the `linux` group, you must have an inventory declaring that group or replace `hosts: linux` with your actual group name.

### 3.2. Using Ad Hoc Commands to Survey Facts

Before editing a playbook, you can call the `setup` module on a test host:

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*' \
  --limit web01
```

This command filters facts returned by the module whose names start with `ansible_distribution`. To view just the OS family:

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_os_family' \
  --limit web01
```

Output from the `setup` module normally contains keys shaped like `ansible_os_family` or `ansible_distribution` **inside the facts result**. When used inside a playbook, the clearly namespaced way to access them is `ansible_facts['os_family']` or `ansible_facts['distribution']`.

Only inspect facts on machines you are authorized to manage. Some facts may contain IPs, device names, environment variables, or internal infrastructure details; do not dump full output into public logs.

### 3.3. Selective Gathering When Needed

Collecting all facts across a large fleet takes time and may return more data than a playbook needs. For basic OS data, you can use the minimal fact set:

```yaml
---
- name: Gather basic fact group
  hosts: linux
  gather_facts: true
  gather_subset:
    - '!all'
    - min

  tasks:
    - name: Display OS family
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

`gather_subset` adjusts which data groups are gathered. The `min` set usually provides basic OS info; if the playbook needs facts outside the current subset, expand the selection and verify actual values.

Another approach is to **disable automatic gathering** and invoke `setup` right where needed:

```yaml
---
- name: Gather facts at a controlled point
  hosts: linux
  gather_facts: false

  tasks:
    - name: Gather minimal facts
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - min

    - name: Confirm OS family
      ansible.builtin.debug:
        var: ansible_facts['os_family']
```

The second pattern suits cases where you need to control the timing and scope of gathering. For simple playbooks, `gather_facts: true` is usually clearer.

## 4. Using `when` to Select Tasks by Operating System

A conditional in Ansible is written with the `when` keyword. **Do not wrap expressions in `{{ ... }}`**, because `when` already accepts a Jinja2 expression.

### 4.1. Branching by OS Family

Example running the proper package management module for two Linux groups:

```yaml
---
- name: Example selecting install module by OS family
  hosts: linux
  become: true
  gather_facts: true

  tasks:
    - name: Install curl on Debian/Ubuntu
      ansible.builtin.apt:
        name: curl
        state: present
      when: ansible_facts['os_family'] == 'Debian'

    - name: Install curl on RedHat family with DNF
      ansible.builtin.dnf:
        name: curl
        state: present
      when: ansible_facts['os_family'] == 'RedHat'
```

This example assumes RedHat-family machines have DNF available and package repositories configured; this is **not true for every version/OS in the RedHat family**. On older systems with YUM or minimal environments, use the appropriate module. Each `when` task is evaluated per host using that host's own facts: tasks whose condition is not met are reported as `skipped`.

**Point to note:** the playbook above has no task handling other OS families. If the inventory accidentally contains a host outside Debian/RedHat, both tasks may be skipped while the run still looks successful. When support scope is limited, **check and fail explicitly** before acting.

### 4.2. Checking Preconditions with `assert`

```yaml
pre_tasks:
  - name: Accept only tested OS families
    ansible.builtin.assert:
      that:
        - ansible_facts['os_family'] in ['Debian', 'RedHat']
      fail_msg: "OS family has not been tested for this playbook"
```

Placing this block in a play with `gather_facts: true` causes hosts outside the supported list to stop with a meaningful message. If you need to check for DNF, a minimum version, or package availability, add conditions matching your actual design.

### 4.3. Branching by Distro or Version

If a task applies only to Ubuntu:

```yaml
- name: Run Ubuntu-specific task
  ansible.builtin.debug:
    msg: "This is Ubuntu"
  when: ansible_facts['distribution'] == 'Ubuntu'
```

A requirement by major version—for example, Ubuntu major version 22 or higher:

```yaml
- name: Apply branch for tested Ubuntu versions
  ansible.builtin.debug:
    msg: "Using Ubuntu 22+ branch"
  when:
    - ansible_facts['distribution'] == 'Ubuntu'
    - ansible_facts['distribution_major_version'] | int >= 22
```

`distribution_major_version` is typically stored as a string. The `| int` filter prevents lexicographical string comparisons such as `'9' > '10'`. The example only illustrates **conditional syntax**; before accepting Ubuntu 22+, verify which versions are genuinely supported and any differences in the software being configured.

When comparing full version numbers, use Ansible's `version` test with appropriate data instead of splitting strings on dots manually:

```yaml
when:
  - ansible_facts['distribution'] == 'Ubuntu'
  - ansible_facts['distribution_version'] is version('22.04', '>=')
```

This test works well for standard version conventions; for non-standard formats or distributions that change versioning rules, verify the appropriate comparison method.

## 5. Simplification Strategies: Cross-Platform Modules and Mapping Tables

There are two strategies for executing the same intent across multiple operating systems:

1. **Generic module**: use `ansible.builtin.package` instead of manually choosing APT/DNF when you only need to ensure a package is present.
2. **Mapping table**: put OS-specific package names, service names, files, and templates into a dictionary; shared tasks look up values by facts.

Common example with `package`:

```yaml
- name: Ensure curl is installed on supported hosts
  ansible.builtin.package:
    name: curl
    state: present
```

`package` is an abstraction layer that attempts to choose the appropriate package manager. However, **package names may differ**, repositories may not be configured, and install/upgrade behavior still depends on the backend. Generic modules do not eliminate all differences across distributions.

### Selecting Service Names via a Mapping

The time-synchronization service `chrony` is a straightforward example: the package is typically named `chrony`, while the service name may be `chrony` on Debian/Ubuntu and `chronyd` on RHEL/Rocky. Names and activation behavior must be verified on managed OS versions.

Place the mapping table in the play:

```yaml
vars:
  chrony_by_os_family:
    Debian:
      package: chrony
      service: chrony
    RedHat:
      package: chrony
      service: chronyd
```

In tasks, look up values using facts:

```yaml
- name: Install time synchronization package
  ansible.builtin.package:
    name: "{{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
    state: present

- name: Ensure time synchronization service is active
  ansible.builtin.service:
    name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
    state: started
    enabled: true
```

A mapping table **separates OS-specific data from shared execution logic**. When adding a new distribution with differences, you can add the corresponding configuration and tests instead of duplicating an entire sequence of tasks.

For parameters depending on a **specific distro**, you can map by `ansible_facts['distribution']` instead of `os_family`, or nest mappings by family → distro → version if genuinely required.

## 6. Complete Playbook: Installing and Enabling chrony on Debian/RedHat

The following example combines facts, validation, and a mapping table. Create `playbooks/manage-chrony.yml`:

```yaml
---
- name: Maintain time synchronization service on Linux
  hosts: linux
  become: true
  gather_facts: true
  serial: 2

  vars:
    chrony_by_os_family:
      Debian:
        package: chrony
        service: chrony
      RedHat:
        package: chrony
        service: chronyd

  pre_tasks:
    - name: Verify OS family is supported
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in chrony_by_os_family
        fail_msg: >-
          Unsupported OS family {{ ansible_facts['os_family'] }}.
          Add a mapping and test before deploying.

    - name: Display selection for host
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "OS: {{ ansible_facts['distribution'] }} {{ ansible_facts['distribution_version'] }}"
          - "Package: {{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
          - "Service: {{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"

  tasks:
    - name: Ensure chrony package is present
      ansible.builtin.package:
        name: "{{ chrony_by_os_family[ansible_facts['os_family']]['package'] }}"
        state: present

    - name: Ensure chrony is running and enabled on boot
      ansible.builtin.service:
        name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
        state: started
        enabled: true
```

### Why Is the Playbook Structured This Way?

- `gather_facts: true` produces input data before `assert` and tasks access `ansible_facts`.
- `pre_tasks` checks that the OS family is in the mapping. Unsupported hosts fail with a clear message, avoiding a false "success" where every task is skipped.
- `debug` lets operators see the package and service choice **for each host**, convenient when working with multiple distributions in one inventory.
- `package` attempts to pick the appropriate package manager; the package name comes from the host-based mapping.
- `service` uses the appropriate service name, ensuring `state: started` and `enabled: true`.
- `serial: 2` deploys in batches of at most two hosts, limiting concurrent blast radius. It does not by itself provide health checks or rollback.

This is a **practice playbook**. On some systems, chrony may conflict with another time-sync service; package repos or service managers may differ from assumptions. Before running in production, inspect which service the system currently uses, which NTP policy is configured, and which packages are permitted by the organization.

### Re-Run Behavior

On an eligible host with valid packages and services:

| Run | Initial State | Expectation |
| --- | --- | --- |
| Run 1 | Package missing or service stopped | Tasks needing changes report `changed` |
| Run 2 | No changes to inputs or external config | Tasks normally report `ok`, without unnecessary changes |
| Run 3 | Service stopped out-of-band | The `service` task may report `changed` and return the service to running |

These expectations depend on the modules, environment, and real host state. This illustrates **idempotence** and **convergence**, not observed test results.

## 7. When Paths and Templates Differ by OS

Beyond package/service names, configuration paths can also differ. For instance, chrony often uses:

| OS Family | Common Configuration Path |
| --- | --- |
| Debian/Ubuntu | `/etc/chrony/chrony.conf` |
| RHEL/Rocky | `/etc/chrony.conf` |

If you need to manage the configuration file, add `config_path` and `template` attributes to the mapping:

```yaml
chrony_by_os_family:
  Debian:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    template: chrony-debian.conf.j2
  RedHat:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    template: chrony-redhat.conf.j2
```

Then use the mapping in a task:

```yaml
- name: Render chrony configuration per OS family
  ansible.builtin.template:
    src: "{{ chrony_by_os_family[ansible_facts['os_family']]['template'] }}"
    dest: "{{ chrony_by_os_family[ansible_facts['os_family']]['config_path'] }}"
    owner: root
    group: root
    mode: '0644'
    backup: true
  notify: Restart chrony
```

Corresponding handler (placed under the play's `handlers`):

```yaml
handlers:
  - name: Restart chrony
    ansible.builtin.service:
      name: "{{ chrony_by_os_family[ansible_facts['os_family']]['service'] }}"
      state: restarted
```

**Note:** these are **two illustrative snippets to integrate into a playbook**, not a complete standalone playbook. `chrony-debian.conf.j2` and `chrony-redhat.conf.j2` must be created beforehand, syntax-checked, and compliant with organizational NTP requirements. Never overwrite an entire production service configuration with an unverified template; an invalid config file or missing valid NTP servers can disrupt time synchronization.

### Why Use a Handler?

You should not restart chrony on **every** playbook run. A handler is notified only when the template task reports a change, reducing unnecessary disruption. However, `state: restarted` still triggers a restart whenever the handler actually runs; this is intentional after configuration content changes.

If a service supports non-disruptive configuration reloads, consider `reloaded` based on actual capabilities. Do not assume every service supports reload or uses the same reload mechanism across all distributions.

## 8. Branching Tasks by OS with `include_tasks` and Role Structure

When two operating systems differ only in a package name, a mapping is concise. However, if **multi-step sequences differ completely**, putting steps into separate task files is easier to maintain.

Example inside a playbook:

```yaml
tasks:
  - name: Tasks specific to Debian family
    ansible.builtin.include_tasks: tasks/debian.yml
    when: ansible_facts['os_family'] == 'Debian'

  - name: Tasks specific to RedHat family
    ansible.builtin.include_tasks: tasks/redhat.yml
    when: ansible_facts['os_family'] == 'RedHat'
```

`include_tasks` is a dynamic include: Ansible evaluates the condition on the include task to decide whether to load the tasks inside. `tasks/debian.yml` and `tasks/redhat.yml` must exist, contain **valid task lists**, and can be paired with `pre_tasks` to reject unsupported operating systems.

With `import_tasks` (static import), conditionals and task parsing have different semantics. Understand these differences before switching include types, especially if included tasks modify variables used in conditionals.

Inside a **role**, you can use this structure:

```text
roles/
  time-sync/
    tasks/
      main.yml
      debian.yml
      redhat.yml
    templates/
      chrony-debian.conf.j2
      chrony-redhat.conf.j2
    defaults/
      main.yml
    handlers/
      main.yml
```

`tasks/main.yml` routes logic by facts; `defaults/main.yml` holds default parameters and mappings that the role can use. When multiple projects share roles, collections help package and version them. Regardless of organization, keep OS branches **explicitly supported and tested**.

## 9. Facts, Execution Order, and Limitations to Understand

### 9.1. Facts Exist Only After Gathering or via an Appropriate Source

The following playbook risks failing:

```yaml
---
- name: Example missing facts
  hosts: linux
  gather_facts: false

  tasks:
    - name: Print OS family without gathering facts
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

When `gather_facts: false`, you **cannot assume by default** that `ansible_facts['os_family']` exists. Facts might be supplied via cache or another task, but that is a separate condition that must be verified.

If you want to optimize runtime, gather `min` via `setup` before accessing facts, or design an appropriate caching strategy.

### 9.2. Facts of Another Host May Not Be Available

The expression:

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

is valid only when `db01` is in the inventory and its needed facts have been gathered or loaded from cache in the proper context. Having `db01` in the inventory does not automatically populate its facts. A play limited to `webservers` does not automatically gather facts for the entire database group.

If you need to read another host's information, explicitly design when gathering occurs and how data is accessed; avoid depending on facts that do not yet exist.

### 9.3. Facts Can Become Stale or Change Within a Single Run

Normally, facts are captured at the start of a play and used in later tasks. If a playbook **upgrades the OS**, changes the hostname, configures network interfaces, or reboots the host, facts captured before the change may no longer reflect the new state.

You can re-gather when genuinely necessary:

```yaml
- name: Re-gather facts after system-altering task
  ansible.builtin.setup:
```

There is no need to call `setup` again after every task; do so only when fresh data affects choices in subsequent steps.

### 9.4. Fact Caching and Data Freshness Control

Ansible provides a fact cache mechanism to persist facts across runs when configured. Caching helps reuse previously gathered data, but can lead to wrong choices if a machine was reinstalled or upgraded since the last collection.

When making sensitive OS-based decisions, know whether facts come from a **fresh gathering pass** or a **cache**, understand the time-to-live (TTL), and refresh data when needed. Do not treat cache as an immutable source of truth, and do not confuse fact cache with **inventory cache**, which stores host lists/metadata from dynamic inventories.

### 9.5. Fact Injection and Legacy Variable Names

In many older examples, you will see:

```jinja2
{{ ansible_os_family }}
{{ ansible_distribution }}
{{ ansible_distribution_major_version }}
```

These access `ansible_*`-shaped variables injected into the variable namespace. Settings related to *fact injection* and how facts are loaded can affect whether these names are available. **Prefer `ansible_facts['os_family']` and `ansible_facts['distribution']`**, because they clearly show the data comes from facts and avoid ambiguity with other variables.

Do not manually overwrite keys in `ansible_facts` just to force a playbook branch to run. To test OS-based decisions without real hosts, design mapping tables and logic that can be tested independently in a lab environment.

## 10. Verifying Before Applying Across Many Hosts

To adapt tasks by OS in a controlled way, follow a workflow with gradually increasing impact:

1. **List inventory**: confirm groups, hosts, and selected sources.
2. **Gather facts in lab or staging**: inspect `os_family`, `distribution`, and `pkg_mgr` on representative hosts.
3. **Verify conditionals and mappings**: `assert` blocks unsupported OSes; `debug` shows the chosen package/service/path per host.
4. **Check syntax**: use `--syntax-check`.
5. **Preview impact**: run `--check --diff` on a test host; note check-mode limitations.
6. **Run for real on a few hosts**: confirm packages, services, and operational behavior.
7. **Expand in waves**: use `--limit` and `serial`, then verify state and idempotence on re-runs.

Example commands from the project root directory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-chrony.yml --limit web01 --check --diff
```

`--check` attempts to simulate changes without applying them, though not all modules support it completely. For tasks depending on state created earlier in the run, predictions may differ from a real run. `--diff` only outputs differences on supporting modules and can reveal sensitive content; do not enable it indiscriminately in public logs.

### Identifying the OS Does Not Mean the Host Is Ready for Deployment

Distinguish clearly:

- **Facts say "this is Debian family"**: may suggest using `apt`.
- **Host actually has APT and valid package repos**: prerequisite for installing packages successfully.
- **Service has the expected name and is managed by the system**: prerequisite for `service` to operate as expected.
- **System meets business requirements**: must be verified with appropriate tests or health checks.

If a host is a minimal container lacking systemd or a standard package manager, it may share the OS family yet fail to run task templates as written. For many host types, **actual capability** matters more than distribution name.

## 11. Common Errors When Branching on Facts

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ansible_facts['os_family']` reported undefined | `gather_facts: false`, `setup` did not run, or connection failed | Gather facts first and check gathering errors |
| Both Debian and RedHat branches are `skipped` | Host belongs to another family or fact value differs from assumption | Print facts and use `assert` to reject unsupported hosts |
| RedHat branch uses DNF and fails | Host lacks DNF or matching dependencies | Check `pkg_mgr`, OS version, and choose the appropriate module |
| Right OS family service chosen, yet `service` reports not found | Service name differs by distro/version or no service manager exists | Check actual service on host and refine mapping |
| Version comparison gives strange results | Using string comparison or non-standard version data | Use `| int` for major versions or the `version` test |
| Accessing `ansible_distribution` fails | Fact injection configured differently | Use `ansible_facts['distribution']` |
| Playbook applies wrong config after OS upgrade | Stale cached facts or facts gathered before change | Re-gather; verify TTL and fact source |
| Debian/Ubuntu config written to wrong path | Mapping too broad or specific distro overlooked | Branch down to distro/version when needed |
| `--check` passes yet real run fails | Module lacks full check-mode support or dependency appears only at runtime | Test in staging and verify real conditions |
| Fact output leaks internal details | Dumping all of `ansible_facts` in CI debug | Print only needed fields; restrict log access |

When an OS-specific task fails, inspect **gathered facts → evaluated conditional → chosen mapping/module → actual host capability**. That workflow is far more effective than tweaking `when` until a task happens to pass.

## 12. Practice Exercises and Self-Check Questions

### Lab Practice Exercises

Prepare at least one Debian/Ubuntu test host and, if possible, one RedHat-family host. Both need Ansible connectivity and appropriate package installation permissions.

1. Create an inventory with the `linux` group and declare two lab hosts. Confirm hosts with `ansible-inventory --graph`.
2. Run `ansible.builtin.setup` with `filter=ansible_os_family` and `filter=ansible_distribution*`. Record the output for each host.
3. Write a playbook with only `debug` and `when` to display "Debian branch" or "RedHat branch." Use `assert` to catch unsupported hosts.
4. Run `manage-chrony.yml` from Section 6 in staging after checking the current time-sync service state. Use `--limit` for a single host first.
5. After a successful run, re-run with the same inputs and observe `ok` and `changed`. If the service is stopped out-of-band in the lab, re-run to observe convergence.
6. Add `config_path` to the mapping and create a `debug` task printing the path per host without modifying real files yet.
7. Set `gather_facts: false` and test in an environment without an active cache to observe missing facts; fix it by adding a `setup` task before the task needing data.
8. Build a simple role splitting Debian/RedHat tasks via `include_tasks` when different steps are required. Keep OS conditionals clear and run syntax checks.

### Self-Check Questions

**1. How does `ansible_facts['os_family']` differ from `ansible_facts['distribution']`?**  
`os_family` is the OS family (e.g., Debian), while `distribution` is the specific distribution (e.g., Ubuntu).

**2. Why should you write `when: ansible_facts['os_family'] == 'Debian'` without `{{ ... }}`?**  
Because `when` directly evaluates a Jinja2 expression; wrapping it in curly braces is unnecessary and can cause errors or warnings.

**3. Why use `package` instead of always writing two `apt`/`dnf` tasks?**  
`package` abstracts package manager selection when intent and package names align across operating systems; verify the actual backend and package name.

**4. How does an OS-family service mapping table help?**  
It keeps task logic shared and stores package/service/path differences separately per OS family for easier control and extension.

**5. Does `gather_facts: false` mean facts can never be used?**  
No. Facts may come from cache or an explicit `setup` task, though you must never assume data is already present.

**6. Is `os_family == 'RedHat'` alone enough to guarantee a DNF task will work?**  
No. You must verify the available package manager, version, repos, and actual machine dependencies.

**7. Why include `assert` in a playbook supporting only two OS families?**  
To fail explicitly on hosts outside the supported scope rather than letting all conditional tasks skip while operators mistake the run for a success.

Facts turn a playbook from a rigid script into a workflow that **adapts to infrastructure**. Gather just enough facts, choose the right branching level, separate package/service/path differences into mappings or task files, and validate assumptions before running across many hosts. Combined with inventory, Jinja2, roles, collections, Vault, and deployment checks, this approach helps Ansible maintain consistent configurations across diverse target operating systems.

## References

- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html)
- [Ansible — Includes and imports](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_includes.html)
