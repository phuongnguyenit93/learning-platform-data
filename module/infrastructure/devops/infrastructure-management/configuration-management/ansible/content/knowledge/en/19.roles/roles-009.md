# Designing Multi-OS Ansible Roles with Clear Boundaries

In infrastructure configuration management, the same task—such as time synchronization, web server setup, or installing a monitoring agent—often needs to run across multiple Linux distributions. A good Ansible role lets you reuse the same configuration interface across different hosts, yet **should never claim to support every operating system**. Package names, file paths, service names, service managers, package repositories, and security policies can all differ; guessing wrong easily leads to broken configurations or unintended changes.

This lesson belongs to the **Roles** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It builds on inventory, connections, playbooks, modules, variables/Jinja2, and role organization to deploy consistently across many machines. The focus is on **designing a clear support contract, isolating OS differences, and failing fast with an actionable message on untested platforms**.

After studying this lesson, you will be able to:

- Define the OS/version matrix a role genuinely supports along with its prerequisites.
- Separate **public configuration variables** of a role from **internal OS-specific deployment data**.
- Use facts to identify the platform and select the corresponding package, service, and config paths.
- Write a self-contained role using `defaults`, `vars`, `tasks`, `templates`, and `handlers` that rejects unsupported environments right at the start.
- Plan idempotency tests, check mode runs, and canary rollouts before operating across many hosts.

## 1. Why Does "Multi-OS Support" Need Boundaries?

Suppose an organization runs Debian, Ubuntu, and Rocky Linux hosts. The same Chrony application handles time synchronization, yet config paths and systemd unit names can differ:

| Target Platform | Package | Config File | systemd Service |
| --- | --- | --- | --- |
| Debian 12 | `chrony` | `/etc/chrony/chrony.conf` | `chrony` |
| Ubuntu 22.04 LTS, 24.04 LTS | `chrony` | `/etc/chrony/chrony.conf` | `chrony` |
| Rocky Linux 9 | `chrony` | `/etc/chrony.conf` | `chronyd` |
| AlmaLinux 9 | `chrony` | `/etc/chrony.conf` | `chronyd` |

This is the **support matrix for the example**, not a claim that every version of these distributions is compatible. Paths and service names must be re-verified by testing on the actual images used by your organization.

The role will support only the platforms in the table, under these assumptions:

1. Target hosts run Linux and use **systemd**.
2. The play has `gather_facts: true` so OS information can be read.
3. Hosts have Python/SSH and appropriate `become` privileges to install packages and write system files.
4. The `chrony` package exists in **already configured** repositories; this role does not add repositories.
5. The specified NTP pools can be resolved via DNS and reached under network policy.

If any assumption is violated, the role must raise an actionable error or require the operator to satisfy prerequisites. For example, `ansible_facts['os_family'] == 'RedHat'` is not sufficient to assert the role runs on **every** Red Hat-family distribution; Fedora, CentOS Stream, or other RHEL versions are not automatically within scope.

### The Role Contract

A role should publish:

| Item | Example Contract |
| --- | --- |
| Purpose | Install Chrony, manage NTP client configuration, enable and start the service. |
| Public inputs | `time_sync_ntp_pools`: list of valid DNS names or IPv4 addresses for `pool` lines. |
| Defaults | Two public pools chosen by the example. |
| Platforms | Only Debian 12, Ubuntu 22.04/24.04 LTS, Rocky Linux 9, AlmaLinux 9. |
| Required privileges | Ansible connectivity, fact gathering, `become: true`, systemd service manager. |
| Changes made | Installs `chrony` package, manages the full specified config file, enables and starts service. |
| Out of scope | Provisioning repositories, opening firewalls, configuring an NTP server, DNS admin, connection secrets, and other OSes. |
| On unsupported OS | Stop explicitly before installation/configuration tasks. |

**Clear boundaries are a feature of a role**: they help reviewers, operators, and pipelines predict what will happen instead of letting a playbook partially misconfigure a host.

## 2. Role Structure and Separation of Responsibilities

We build a role named `time_sync`:

```text
project/
├── inventory.ini
├── site.yml
└── roles/
    └── time_sync/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── chrony.conf.j2
        └── handlers/
            └── main.yml
```

Responsibilities of each component:

- `defaults/main.yml`: **Public API**, containing defaults that role consumers can override from inventory or plays.
- `vars/main.yml`: **internal** data such as the distro → package/service/config path mapping. Variables in `vars` normally have higher precedence than `defaults`; do not place user-overridable options here.
- `tasks/main.yml`: check preconditions, install the package, write the configuration, and manage service state in order.
- `templates/chrony.conf.j2`: expresses the shared configuration with platform-specific values plugged in.
- `handlers/main.yml`: restarts the service **when a change is notified**, rather than restarting on every run.

Variable names start with `time_sync_` to minimize collisions with other roles. By convention in this lesson, double-underscore names like `time_sync__platforms` denote internal variables; this is a team naming convention, not an Ansible security mechanism or special syntax.

## 3. Sample Role Implementation: Chrony Across Four Tested Platforms

### 3.1. Put Public Inputs in `defaults/main.yml`

```yaml
---
# Role chỉ cấu hình Chrony ở chế độ client.
# Danh sách hỗ trợ tên DNS hoặc IPv4, không hỗ trợ tùy chọn NTP bổ sung.
time_sync_ntp_pools:
  - 0.pool.ntp.org
  - 1.pool.ntp.org
```

Operators can change NTP sources according to organizational policy without modifying role code:

```yaml
# Ví dụ đầu vào do play hoặc inventory cung cấp
time_sync_ntp_pools:
  - ntp1.example.org
  - ntp2.example.org
```

`example.org` here is illustrative; replace it with valid NTP endpoints in a real system.

### 3.2. Isolate OS Differences in `vars/main.yml`

```yaml
---
time_sync__platforms:
  Debian:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    drift_path: /var/lib/chrony/chrony.drift

  Ubuntu:
    package: chrony
    service: chrony
    config_path: /etc/chrony/chrony.conf
    drift_path: /var/lib/chrony/chrony.drift

  Rocky:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    drift_path: /var/lib/chrony/drift

  AlmaLinux:
    package: chrony
    service: chronyd
    config_path: /etc/chrony.conf
    drift_path: /var/lib/chrony/drift
```

The keys `Debian`, `Ubuntu`, `Rocky`, and `AlmaLinux` are matched against `ansible_facts['distribution']`. The role does not guess the OS from inventory group names; inventory can be used to **select hosts**, while host facts are used to **verify support**.

When only a few data values differ, this lookup map is readable and avoids duplicating task blocks. If entire workflows differ (e.g., one distro needs repository setup, SELinux management, or distro-specific files), split out `tasks/<platform>.yml`, separate templates, or dedicated roles rather than cramming everything into one long conditional block.

### 3.3. Validate Boundaries Before System Changes: `tasks/main.yml`

Below is the **entire content** of `roles/time_sync/tasks/main.yml`:

```yaml
---
- name: Từ chối OS hoặc trình quản lý dịch vụ không hỗ trợ
  ansible.builtin.assert:
    that:
      - ansible_facts['service_mgr'] == 'systemd'
      - >-
        (ansible_facts['distribution'] == 'Debian'
         and ansible_facts['distribution_major_version'] == '12')
        or
        (ansible_facts['distribution'] == 'Ubuntu'
         and ansible_facts['distribution_version'] in ['22.04', '24.04'])
        or
        (ansible_facts['distribution'] in ['Rocky', 'AlmaLinux']
         and ansible_facts['distribution_major_version'] == '9')
    fail_msg: >-
      Role time_sync chỉ hỗ trợ Debian 12, Ubuntu 22.04/24.04 LTS,
      Rocky Linux 9 và AlmaLinux 9 với systemd.
      Host hiện tại: {{ ansible_facts['distribution'] }}
      {{ ansible_facts['distribution_version'] }},
      service_mgr={{ ansible_facts['service_mgr'] }}.
    success_msg: "Hệ điều hành nằm trong ma trận hỗ trợ."
  tags: [always]

- name: Kiểm tra cấu hình NTP đầu vào
  ansible.builtin.assert:
    that:
      - time_sync_ntp_pools is sequence
      - time_sync_ntp_pools is not string
      - time_sync_ntp_pools | length > 0
      - >-
        (time_sync_ntp_pools |
         select('match', '^[A-Za-z0-9.-]+$') |
         list | length) == (time_sync_ntp_pools | length)
    fail_msg: >-
      time_sync_ntp_pools phải là danh sách không rỗng gồm các tên DNS
      hoặc địa chỉ IPv4, không chứa dấu cách hay tùy chọn chrony.
  tags: [always]

- name: Cài gói Chrony phù hợp với distro
  ansible.builtin.package:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].package }}"
    state: present
  tags: [install]

- name: Ghi cấu hình client Chrony
  ansible.builtin.template:
    src: chrony.conf.j2
    dest: "{{ time_sync__platforms[ansible_facts['distribution']].config_path }}"
    owner: root
    group: root
    mode: "0644"
  notify: Restart time synchronization
  tags: [configure]

- name: Bật và khởi chạy Chrony
  ansible.builtin.systemd_service:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].service }}"
    enabled: true
    state: started
  tags: [service]
```

**Why validate early?** Looking up `time_sync__platforms[ansible_facts['distribution']]` directly on an unlisted distro would fail with a cryptic "dictionary has no attribute/key" error. Placing `assert` before mutating tasks clearly states **which platforms are supported** and **which host was rejected**.

The OS and input validation tasks carry the `always` tag so they still run when operators specify `--tags install`, `--tags configure`, or `--tags service`. Like any tag, `always` can still be deliberately bypassed with `--skip-tags always`; it is not a security barrier.

Here `ansible_facts['distribution_major_version']` is compared as a string because version facts are typically strings. For Ubuntu, we check the **exact** versions `22.04` or `24.04` so other releases are not accidentally allowed just for sharing a major number. When adding support for another version, update the matrix, conditions, and test suite together.

The input check accepts a restricted character set to stop callers from injecting extra Chrony directives into a pool name. For production roles, validate hostnames/IPs, length, and internal config rules further; the sample deliberately keeps inputs to simple NTP source names.

### 3.4. Create `templates/chrony.conf.j2`

```jinja2
# Managed by Ansible role time_sync.
# Thay đổi thủ công sẽ bị ghi đè khi chạy lại playbook.
{% for pool in time_sync_ntp_pools %}
pool {{ pool }} iburst
{% endfor %}
driftfile {{ time_sync__platforms[ansible_facts['distribution']].drift_path }}
makestep 1.0 3
rtcsync
```

With Jinja2, NTP sources come from the public variable, while the drift file path comes from the per-distro map. Because this example manages the **entire** configuration file, it intentionally replaces default directives shipped by the OS package. If an environment needs to preserve extra directives (DHCP-provided NTP sources, logging, keys, security policies, or other integrations), build a complete per-platform template and test its impact before production use.

### 3.5. Create `handlers/main.yml`

```yaml
---
- name: Restart time synchronization
  ansible.builtin.systemd_service:
    name: "{{ time_sync__platforms[ansible_facts['distribution']].service }}"
    state: restarted
```

The `template` task notifies the handler only when file contents or attributes change. When nothing changes, the handler does not restart the service simply because the playbook was re-run. This is a key aspect of **idempotency**.

`ansible.builtin.systemd_service` fits because the role contract requires systemd. Supporting SysVinit or OpenRC in the future requires redesigning the service management layer and adding tests, not merely editing the `assert` condition.

## 4. Using the Role from a Playbook and Inventory

**`site.yml`**

```yaml
---
- name: Cấu hình đồng bộ thời gian cho các host được hỗ trợ
  hosts: time_clients
  gather_facts: true
  become: true

  roles:
    - role: time_sync
      vars:
        time_sync_ntp_pools:
          - ntp1.example.org
          - ntp2.example.org
```

**`inventory.ini`**

```ini
[time_clients]
app-canary ansible_host=192.0.2.10 ansible_user=ansible
app-02     ansible_host=192.0.2.11 ansible_user=ansible
```

Addresses in `192.0.2.0/24` are used for **documentation examples**. When practicing, replace hosts, addresses, SSH users, and NTP pools with real values in an authorized test environment.

Invoking the role via `roles:` keeps the playbook concise: operators see only the host group, execution privileges, and input API. The role owns how configuration is applied per OS. You do not need two separate playbooks just because systemd unit names differ.

**Do not alter configuration directly from inventory based on guessed OSes:** groups like `[debian]`/`[redhat]` can be useful for organizing hosts, but inventory data can be wrong or stale. The role must still verify facts from the target host.

## 5. When to Use Data Mapping vs. Splitting Tasks by OS?

There are three common levels:

| Level of OS Difference | Design Choice | Example |
| --- | --- | --- |
| Only package, service, or path names differ | One task set + lookup map in `vars` | The `time_sync` role above. |
| Some installation steps, files, or step order differ | Common tasks + distro/family-specific task files | Adding repository configuration or SELinux policy. |
| Different products, semantics, or operational policies | Separate roles or a higher-level abstraction | Managing system services on Linux vs. Windows. |

If platform-specific task files are needed, guard them with conditions **already bounded by the support check**:

```yaml
# Ví dụ ý tưởng mở rộng trong tasks/main.yml sau assert
- name: Cấu hình riêng cho Debian
  ansible.builtin.include_tasks: Debian.yml
  when: ansible_facts['distribution'] == 'Debian'

- name: Cấu hình riêng cho Rocky Linux
  ansible.builtin.include_tasks: Rocky.yml
  when: ansible_facts['distribution'] == 'Rocky'
```

`Debian.yml`/`Rocky.yml` are **not part of the Chrony example files implemented in section 3**; they illustrate the architecture when expansion is needed. Because `include_tasks` loads dynamically, tags on the include **do not automatically propagate** to inner tasks when running `--tags`. Use `apply.tags` or inner tags alongside appropriate entry-point tagging.

Do not hastily write conditions like:

```yaml
when: ansible_facts['os_family'] in ['Debian', 'RedHat']
```

and treat that as a support guarantee: distributions in the same `os_family` can still differ in package versions, security mechanisms, or paths. Use `os_family` to **group already-verified logic**; use `distribution` and `distribution_version`/`distribution_major_version` when enforcing exact scope.

## 6. Designing Maintainable Roles

### 6.1. Separate Public API from Internal Implementation

Role consumers should pass business-meaningful inputs such as `time_sync_ntp_pools`. They normally **should not** pass `service: chronyd` or `config_path: /etc/chrony.conf`, because those are platform implementation details the role must determine accurately.

If an organization genuinely needs to allow overriding paths or service names, treat that as an **advanced API**, add validation, and document support responsibilities clearly. Allowing arbitrary overrides can make an untested setup appear supported.

### 6.2. Publish the Support Matrix as Documentation

For roles shared via Git or Ansible Galaxy, include the matrix in role documentation and declare `galaxy_info.platforms` in `meta/main.yml` for tooling support. Metadata **does not automatically block** running on unsupported OSes; runtime checks in `tasks/main.yml` enforce the rejection rule.

Beyond OS, documentation should specify tested `ansible-core` versions, Python versions on controller/managed nodes, connection requirements, `become` privileges, package repos, and collection dependencies. If the role uses modules outside `ansible.builtin`, declare the required collections. This example role uses only built-in modules and basic Jinja filters.

### 6.3. Consider Configuration Compatibility

A "multi-OS" role structure does not have to force **a single template**. Many projects choose:

```text
templates/
├── chrony-Debian.conf.j2
└── chrony-RedHat.conf.j2
```

sharing only the NTP pools variable. When two OSes have significantly different default configs or security policies, splitting templates makes sense. Review each distribution's package documentation before deciding to share one template.

### 6.4. Never Hide Errors with "Ignore" or Vague Fallbacks

The following patterns introduce risk:

```yaml
# Ví dụ cần tránh: fallback làm cho distro lạ trông như Debian.
config_path: "{{ path_map.get(ansible_facts['distribution'], '/etc/chrony/chrony.conf') }}"
```

```yaml
# Ví dụ cần tránh: báo lỗi không hỗ trợ nhưng vẫn tiếp tục.
ignore_errors: true
```

If there is no evidence a distro is supported, **fail explicitly**. Add the distro to the matrix only after adding tests and verifying paths, services, packages, and templates.

## 7. Pre-Rollout Checks Across Multiple Hosts

A sound operational workflow separates **role code checks**, **tests on supported OSes**, **canary runs**, and **staged rollout**.

### Step 1: Check Syntax and Scope

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks
```

`--syntax-check` does not prove tasks will succeed on every distro. `--list-hosts` confirms inventory/host patterns, and `--list-tasks` shows static execution steps; dynamically included content may not be fully listed.

### Step 2: Test on a Canary Host

```bash
# Quan sát thay đổi dự kiến nếu module hỗ trợ check/diff
ansible-playbook -i inventory.ini site.yml --limit app-canary --check --diff

# Chạy thật trên máy thử nghiệm đã được phê duyệt
ansible-playbook -i inventory.ini site.yml --limit app-canary

# Chạy lại để kiểm tra không phát sinh thay đổi khi cấu hình giữ nguyên
ansible-playbook -i inventory.ini site.yml --limit app-canary
```

On the second steady-state run, tasks should report `ok`, make no changes, and not trigger the restart handler. This is the basic **idempotency** test. `--check` has limits: on a fresh host without the package installed, a simulated install task will not create the destination directory needed by a subsequent template task, causing check mode to fail or report incomplete results. Test in a VM or container with an appropriate lifecycle.

### Step 3: Test Failure Cases Too

| Case | Expectation |
| --- | --- |
| Debian 12 with systemd, valid NTP sources | Role succeeds. |
| Ubuntu 22.04/24.04 with systemd | Role succeeds. |
| Rocky Linux 9 or AlmaLinux 9 | Uses `/etc/chrony.conf` and service `chronyd`. |
| Ubuntu 20.04, Debian 11, or unlisted OS | `assert` fails before modifying the host. |
| Host not using systemd | `assert` fails with a clear reason. |
| `time_sync_ntp_pools: []` or string instead of list | `assert` fails with guidance to fix input. |
| Host lacks configured Chrony repo | Package install fails; fix repo instead of ignoring errors. |
| Running role twice on unchanged host | Second run has no unexpected changes; no spurious restart. |

A quality pipeline can use `ansible-lint` to catch common issues and Molecule/VMs/containers for test matrices, provided the test target genuinely simulates the package manager, systemd, permissions, and service behavior. A minimal container without systemd **does not represent** the environment this role claims to support.

### Step 4: Expand by Host Group

After the canary, use inventory to roll out progressively by environment:

```bash
# Ví dụ khi inventory thật có nhóm time_clients và máy canary đúng tên
ansible-playbook -i inventory.ini site.yml --limit app-canary
ansible-playbook -i inventory.ini site.yml --limit time_clients
```

For large fleets, use `serial` at the play level to roll out in batches alongside maintenance windows and observability. `--limit` selects **which hosts** are configured, while tags select **which tasks** run; those two dimensions are independent and do not replace OS boundary checks. Always remember that running solely with `--tags configure` can depend on the package already existing.

When using Ansible Vault or secret variables for other services, store sensitive data only in controlled sources and avoid putting secrets in `vars/main.yml` or `--diff` logs. The sample Chrony role uses only public NTP endpoints and stores no secrets.

## 8. Common Design Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Checking only `os_family` | Untested distros or versions are treated as supported. | Use an explicit distro/version matrix and test each entry. |
| Using Ubuntu paths for all Linux | Template writes to the wrong location on RHEL-like systems. | Map `config_path` per distro or split templates. |
| Hardcoding service name `chrony` | On Rocky/AlmaLinux it is usually `chronyd`. | Map service name per platform. |
| Putting public input variables in `vars/main.yml` | Hard to override from play/inventory due to precedence. | Place customizable defaults in `defaults/main.yml`. |
| Mixing too many `when` clauses into every task | Hard to tell which branches are tested. | Use maps for minor differences, separate task files for major branches. |
| Using silent fallbacks for unrecognized distros | Easily writes broken configs or breaks default behavior. | Fail before making changes if the platform is outside the matrix. |
| Restarting service on every run | Causes unnecessary disruption and breaks idempotency. | `notify` handler only when the template changes. |
| Running `--check` and considering testing complete | Check mode does not fully simulate service/package side effects. | Test on a real canary and run twice. |
| Treating metadata as an OS blocking policy | Role can still be invoked on unsupported environments. | Enforce runtime checks with `assert`. |

## 9. Practice Exercises

**Exercise 1 — Adding a platform.** Operations wants to use the role on Debian 13. What should you change?

> Verify package name, service name, config/drift paths, default policy, and template compatibility on Debian 13; add it to the support matrix, update the `assert` expression, update metadata/documentation, and add idempotency tests for Debian 13. Do not simply relax `== '12'` into an "any Debian" condition.

**Exercise 2 — Catching bad data.** A host is identified as `Rocky`, major `9`, `service_mgr: systemd`, yet an admin enters `time_sync_ntp_pools: "0.pool.ntp.org"`. What should the role do?

> Reject the input at the `assert` step because it is a single string, not a list. A valid platform does not imply all inputs are valid.

**Exercise 3 — Differing paths.** Why not make `config_path` a required public variable for every role caller?

> Because callers should not need to know distro internals just to configure time sync. The role already maintains the matrix and internal mapping; exposing arbitrary overrides increases the test and support surface.

**Exercise 4 — Selective execution.** Why can `--tags configure --limit app-canary` still fail even on a supported OS?

> `--tags configure` can skip package installation; if Chrony is not installed yet, destination directories/files may not exist. OS boundaries and **prerequisite state** boundaries are separate concerns. On fresh machines, run the full role on the canary.

**Exercise 5 — Scope expansion.** A new requirement asks to deploy the role on Windows. Should `Windows` be added to `time_sync__platforms` with a different service name?

> No. Windows uses different package mechanisms, paths, service configs, connection plugins, and management modules. Evaluate a separate role or higher-level orchestration interface, define its contract, and test it independently.

## 10. Principles to Remember

1. **Support scope requires evidence:** publish distros, versions, init systems, prerequisites, and matching tests.
2. **Verify with facts:** inventory selects hosts, while conditions inside the role guard selecting the right deployment path.
3. **Separate API from system details:** `defaults` is for user configuration; `vars`/templates/tasks hold internal OS details.
4. **Fail early and clearly:** never assume an unfamiliar OS matches a familiar one or ignore errors.
5. **Test every promised platform:** syntax, check mode, real runs, reruns for idempotency, and unsupported failure cases.

References: [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html), [Ansible facts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_vars_facts.html), [Ansible variable precedence](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_variables.html), [Ansible check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html).
