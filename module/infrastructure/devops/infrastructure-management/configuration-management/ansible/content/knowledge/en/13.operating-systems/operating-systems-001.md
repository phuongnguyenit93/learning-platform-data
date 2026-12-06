# Managing Packages with `package`, `apt`, or `dnf` by Operating System in Ansible

When automating infrastructure configuration with Ansible, installing and maintaining software is one of the most common tasks: installing Nginx or Apache, ensuring `curl` and `git` are present, updating a vulnerable package, or removing a component that is no longer needed. However, the same intent—"ensure the package is installed"—may have to be carried out via **APT** on Debian/Ubuntu or **DNF** on modern RHEL/Rocky/AlmaLinux systems.

Ansible solves this problem with modules that declare the **desired state**, instead of forcing you to write shell commands like `apt-get install -y ...` or `dnf install -y ...`. Three key modules:

- **`ansible.builtin.package`**: generic interface that automatically selects the appropriate package manager if possible.
- **`ansible.builtin.apt`**: specialized operations with APT on Debian and compatible operating systems.
- **`ansible.builtin.dnf`**: specialized operations with DNF on systems with a DNF backend supported by the module.

This lesson belongs to the **Operating Systems** chapter of the Ansible module. You will learn how to choose modules based on facts, handle package name differences, refresh metadata, manage versions, protect repositories, and build playbooks that run reliably across multiple hosts.

## 1. Distinguishing Package State from the Package Manager

On a Linux machine, the **package manager** performs the actual work: reading repository metadata, resolving dependencies, downloading packages, verifying signatures, and installing. Ansible sends the request to the package manager through the appropriate module.

```text
                 Control node / Ansible
                           │
                  Inventory + facts
                           │
                    Playbook task
                           │
          ┌────────────────┼────────────────┐
          │                │                │
       package            apt              dnf
          │                │                │
    Select backend    APT backend      DNF backend
          │                │                │
          └────────────────┼────────────────┘
                           ▼
              Package manager on the host
                           │
                           ▼
                 Actual package state
```

For example:

```yaml
- name: Ensure curl is present
  ansible.builtin.package:
    name: curl
    state: present
```

This describes the **target state**: the `curl` package must be installed. If the package is already present and other conditions remain unchanged, the module typically reports `ok`; if it must install it, it reports `changed`.

Compared to a shell command:

```bash
# Illustrates manual operation; do not use as a multi-OS playbook pattern.
sudo apt-get install -y curl
```

a dedicated module has built-in status reporting and error handling. `command` or `shell` still has a role in special cases, but is not the first choice for routine package management.

### What Ansible Does Not Automatically Unify

A playbook using `package` does not mean every Linux distribution has the same:

- Package names: for example, Apache is typically `apache2` on Debian/Ubuntu but `httpd` on many RHEL systems.
- Service names, configuration files, and paths.
- Enabled repositories, available versions, version-pinning mechanisms, or GPG policies.
- Package manager backend and its specific features.
- Compatibility with Python, architecture, and operating system version.

Therefore, the **desired state** can be shared, while **OS-specific data and policies** still need to be explicitly described.

## 2. When to Choose `package`, `apt`, or `dnf`?

| Criterion | `ansible.builtin.package` | `ansible.builtin.apt` | `ansible.builtin.dnf` |
| --- | --- | --- | --- |
| Primary goal | Generic package operations | Package management with APT | Package management with DNF |
| Operating system | Depends on backend detected/supported by Ansible | Debian, Ubuntu, and APT-compatible systems | RHEL/Rocky/AlmaLinux and systems with compatible DNF |
| Common parameters | `name`, `state` | `name`, `state` | `name`, `state` |
| Metadata refresh | No completely uniform interface across all backends | `update_cache`, `cache_valid_time` | `update_cache` |
| Specific features | Only uses parameters supported by the backend; uniformity not guaranteed | e.g., `install_recommends`, `purge`, `lock_timeout` | e.g., `enablerepo`, `disablerepo`, `update_only` |
| When appropriate | A single install/remove package task with generic behavior | Need fine-grained control over APT | Need fine-grained control over DNF |
| Limitation to remember | Does not eliminate package name or repository differences | Not suitable for DNF | Not suitable for APT |

**Selection rule:** start with `package` if the requirement is only `present`/`absent` or `latest` on supported backends and the package name is already right. Switch to `apt` or `dnf` when you need repository-, cache-, dependency-, or package-policy-specific behavior.

Do not write both `package` and `apt`/`dnf` to **install the same package twice** in the same playbook. Choose one clear strategy for the task at hand.

## 3. The `present`, `absent`, and `latest` States

All three modules share the same core concept of `state`, though backends differ in details:

| `state` | Intended meaning | Risks / points to verify |
| --- | --- | --- |
| `present` | Package must be installed; does not force upgrading to the newest version | Actual version depends on the host and current repositories |
| `absent` | Package must be removed | Dependencies, configuration files, or services may be affected |
| `latest` | Package at the latest version allowed by the package manager from current sources | May change whenever the repository updates; requires testing |

Safe example to express that a package is present:

```yaml
- name: Maintain log reading tool
  ansible.builtin.package:
    name: jq
    state: present
```

Example requesting an upgrade:

```yaml
- name: Request the latest nginx version from enabled repositories
  ansible.builtin.package:
    name: nginx
    state: latest
```

**`latest` does not mean "the latest version on the Internet"**. It depends on repositories, pins/locks, metadata, architecture, and package manager state. An unchanged playbook commit can still install a different version after a repository publishes a new package. That is why `latest` in production requires clear update policies, testing, and a rollback plan.

Nor does `absent` automatically guarantee "removing every file and dependency." With APT, purging configuration files or automatically removing dependencies has dedicated options that must be used intentionally.

### Idempotence in Package Management

A package management task typically supports **idempotence**: re-running with the same package and repository state produces no unnecessary changes. However, `changed=0` does not prove the application is working properly; installing a package is one step, while configuration, enabling the service, and health checks are separate steps.

In addition, **refreshing repository metadata** can be a separate change/side effect, even when the package is already installed. Therefore, read per-task results instead of merely counting `changed` in the recap.

## 4. Facts That Help Select Modules and Data by Operating System

At the start of a play, Ansible usually gathers facts (if `gather_facts: true`). Three useful values for this lesson:

```jinja2
{{ ansible_facts['os_family'] }}
{{ ansible_facts['distribution'] }}
{{ ansible_facts['pkg_mgr'] }}
```

Common examples you may encounter:

| Host | `os_family` | `distribution` | `pkg_mgr` (example) |
| --- | --- | --- | --- |
| Ubuntu | `Debian` | `Ubuntu` | `apt` |
| Debian | `Debian` | `Debian` | `apt` |
| Modern Rocky Linux | `RedHat` | `Rocky` | `dnf` |
| Modern RHEL | `RedHat` | `RedHat` | `dnf` |

These are **common example values**, not absolute rules. Some older machines use YUM; some systems use a DNF5 backend or different packaging mechanisms. The `ansible.builtin.dnf` module must not be assumed to support every future backend. If facts return a different value, check the module compatible with that `ansible-core` version and environment.

### Quick Check on a Single Host

```bash
ansible -i inventories/lab/hosts.yml linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_pkg_mgr' \
  --limit web01
```

In a playbook, you can print the values you need:

```yaml
- name: Display package manager information
  ansible.builtin.debug:
    msg:
      - "OS: {{ ansible_facts['distribution'] }}"
      - "Family: {{ ansible_facts['os_family'] }}"
      - "Package manager: {{ ansible_facts['pkg_mgr'] }}"
```

Facts must be gathered before using the expressions above. When `gather_facts: false`, they may not be available yet; you can run `ansible.builtin.setup` at the appropriate step or use an explicitly managed fact cache.

### How Does `package` Detect the Backend?

`ansible.builtin.package` uses the host's package manager information to select the corresponding backend. When facts are not yet available, the module may request the necessary information through the setup mechanism. However, backend detection **does not replace checking supported operating systems**, and some specialized options will not behave uniformly across backends.

Do not force `use: apt` or `use: dnf` solely based on an inventory group name. If the group is misassigned, that can cause the module to attempt running with a package manager that does not exist on the machine.

## 5. Using `ansible.builtin.package` for Multi-OS Scenarios

Suppose both Debian and RHEL have the `curl` and `git` packages in approved repositories. Here is a task that can be shared:

```yaml
- name: Ensure administration tools are present
  ansible.builtin.package:
    name:
      - curl
      - git
    state: present
  become: true
```

Passing **the entire list** to the `name` parameter is usually more efficient than looping a task over each package, because the package manager can process the packages in one transaction or one dependency resolution pass. Depending on the backend, the number of transactions and side effects may vary.

### Different Package Names: Use a Mapping

For example, Apache HTTP Server has different package names:

```yaml
web_package_by_family:
  Debian: apache2
  RedHat: httpd

web_service_by_family:
  Debian: apache2
  RedHat: httpd
```

Task using the mapping:

```yaml
- name: Install web server with appropriate package name
  ansible.builtin.package:
    name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
    state: present
```

`package` selects the backend, while the mapping selects the **application-specific package name**. These are two separate responsibilities. If an OS not yet in the mapping is added, the expression can fail with an undefined error; verify the list of supported operating systems with `assert` first.

If the package name depends on the **specific distribution** rather than just the OS family, use a mapping by `distribution` or add an appropriate version layer. Do not extend the assumption that "every OS in the RedHat family has the same packages and services" beyond tested versions.

### Do Not Pass Every Backend Parameter to `package`

Some developers try writing:

```yaml
# Illustrative configuration that should NOT be used across all backends.
- name: Do not assume uniform update_cache behavior
  ansible.builtin.package:
    name: curl
    state: present
    update_cache: true
```

`package` may forward backend-specific parameters if the backend supports them, but there is **no guarantee** that every package manager understands `update_cache` or interprets it identically. A clearer approach is to separate tasks needing `update_cache` by backend using `when`, as shown in Section 8.

## 6. Using `ansible.builtin.apt` on Debian and Ubuntu

`apt` lets you express APT-specific operations that `package` does not standardize.

### Installing a Package List and Refreshing Package Metadata

```yaml
- name: Install baseline tools on Debian/Ubuntu
  ansible.builtin.apt:
    name:
      - curl
      - git
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
```

Explanation:

- `name`: package or list of packages to manage.
- `state: present`: ensure they are present.
- `update_cache: true`: instruct APT to refresh the package index when needed.
- `cache_valid_time: 3600`: only refresh the APT cache if it is older than the allowed duration, avoiding metadata updates on every run.
- `become: true`: execute with the privileges required to manage packages on the host.

`cache_valid_time` is in **seconds**. Depending on cache conditions, updating metadata can cause the task to report a change even when no new package version is installed.

**Prerequisites:** the repository must be working, the machine must have network or internal mirror access, and the module must have an appropriate Python/APT-support environment on the managed node. A minimal image missing Python or module libraries may need a bootstrap step first; do not overuse `shell` for a "quick fix" without understanding the root cause.

### APT-Specific Options

| Parameter | Meaning | When to use |
| --- | --- | --- |
| `update_cache` | Update the package index | Before installing/updating via a newly changed repository |
| `cache_valid_time` | Limit APT cache validity duration | Avoid refreshing metadata too frequently |
| `install_recommends` | Control installation of recommended packages | When wanting to reduce or keep recommended dependencies |
| `purge` | Request removing associated configuration when removing a package | Only when intentionally removing configuration |
| `autoremove` | Remove dependencies no longer needed according to APT | Must be reviewed as it can remove many packages |
| `lock_timeout` | Wait time for APT/dpkg lock | When the system has concurrent package manager operations |

Example requesting not to install recommended packages:

```yaml
- name: Install package without recommended packages
  ansible.builtin.apt:
    name: curl
    state: present
    install_recommends: false
```

This **does not mean skipping required dependencies**; APT must still resolve the dependencies needed to install a valid package.

Removing a package and requesting a purge:

```yaml
- name: Remove test package along with its package configuration via APT
  ansible.builtin.apt:
    name: example-package
    state: absent
    purge: true
```

This example is only for reading syntax; `example-package` does not necessarily exist on the host. Even with `purge: true`, data files created by the application outside the package manager's control may remain. **Do not delete application data** simply assuming that removing a package cleans up everything.

### Updating Packages and Avoiding Unintended Upgrades

```yaml
- name: Request the latest version of a package from the APT repository
  ansible.builtin.apt:
    name: nginx
    state: latest
    update_cache: true
    cache_valid_time: 3600
```

`latest` can upgrade versions according to enabled repository state. If the organization only allows tested versions, use repository snapshots, pinned images/builds, or a specific version-selection policy. APT versions can be specified using strings like `nginx=VERSION`, but **the actual VERSION varies across distros/repositories**. Do not copy an example version number without checking available versions.

Do not bundle "update package metadata," "upgrade the entire system," and "install a single package" into one large change without assessing scope. Full-system upgrades may require reboots, kernel/service compatibility checks, and a separate rollback plan.

## 7. Using `ansible.builtin.dnf` on DNF Systems

DNF is the common package manager in modern RHEL/Rocky/AlmaLinux and compatible systems. The `ansible.builtin.dnf` module uses the appropriate backend supported by the Ansible version to manage packages in the host's repositories.

### Installing a Package List

```yaml
- name: Install baseline tools on hosts using DNF
  ansible.builtin.dnf:
    name:
      - curl
      - git
    state: present
  become: true
```

In terms of **state intent**, this example is equivalent to the APT snippet installing `curl` and `git`. The difference lies in the backend resolving transactions and repositories.

### Updating Metadata and Selecting Repositories

```yaml
- name: Ensure httpd is present and refresh metadata
  ansible.builtin.dnf:
    name: httpd
    state: present
    update_cache: true
```

The `update_cache: true` option requests refreshing DNF metadata cache according to backend behavior. Do not blindly apply APT's `cache_valid_time` to DNF; it is not a generic option with equivalent behavior.

When a package resides in an additional pre-configured and approved repository, DNF can enable the repository **for that transaction**:

```yaml
- name: Install package from a pre-configured repository
  ansible.builtin.dnf:
    name: example-package
    state: present
    enablerepo:
      - approved-extras
```

The example assumes the host has a properly defined and trusted `approved-extras` repository. `enablerepo` does not create a new repository automatically. To declare a repository, you must use the corresponding repository management module or tool, along with appropriate keys and signature verification policies.

### Notable DNF Options

| Parameter | Meaning | Caution |
| --- | --- | --- |
| `update_cache` | Refresh metadata | Requires reachable repositories |
| `enablerepo` | Temporarily enable a defined repository for the transaction | Does not create repositories |
| `disablerepo` | Temporarily disable a repository for the transaction | May make packages unavailable |
| `update_only` | Only update already-installed packages during an update | Do not confuse with installing new packages |
| `security` | Limit update operations to security advisories when supported by the backend | Depends on repository advisory metadata |
| `exclude` | Exclude certain packages from the transaction | Review for dependency conflicts |

For environments requiring controlled security updates, **do not rely solely on `security: true` while skipping advisory and repository verification**. Distributions and mirrors may not provide security metadata as expected; the feature depends on the backend and version.

### About DNF5 and Older Systems

Do not assume `ansible.builtin.dnf` runs on every Fedora/RHEL version or systems with similarly named package managers. DNF5 has its own backend and module support in appropriate Ansible environments; older machines may use YUM. Check `ansible_facts['pkg_mgr']`, `ansible-core` version, supported modules, and actual host state before deploying.

## 8. Playbook Example: Selecting `apt` or `dnf` Based on Facts

Goal: manage Apache HTTP Server on two Linux host groups, one Debian/Ubuntu and one RHEL/Rocky. The playbook will:

1. Gather facts to identify the package manager.
2. Reject hosts with untested OS/backends.
3. Choose **APT or DNF**, never calling both on the same host.
4. Choose the package/service name matching the OS family.
5. Ensure the service is present, running, and enabled at boot.
6. Process in small batches rather than the entire fleet at once.

### 8.1. Test Inventory

Create `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    linux_web:
      hosts:
        web-debian-lab:
          ansible_host: 192.0.2.11
        web-rhel-lab:
          ansible_host: 192.0.2.21
      vars:
        ansible_user: deploy
```

These IP addresses are for **documentation examples**; they are not live machines for you to SSH into. Replace them with real hosts you are authorized to manage. Each host needs appropriate `become` privileges. If the real group name or environment differs, adjust `linux_web` and the inventory path to match your project.

### 8.2. Complete Playbook

Create `playbooks/manage-webserver.yml`:

```yaml
---
- name: Manage Apache according to the host's package manager
  hosts: linux_web
  gather_facts: true
  become: true
  serial: 2

  vars:
    web_package_by_family:
      Debian: apache2
      RedHat: httpd
    web_service_by_family:
      Debian: apache2
      RedHat: httpd

  pre_tasks:
    - name: Verify OS family and backend have been tested
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in web_package_by_family
          - >-
            (ansible_facts['os_family'] == 'Debian'
             and ansible_facts['pkg_mgr'] == 'apt')
            or
            (ansible_facts['os_family'] == 'RedHat'
             and ansible_facts['pkg_mgr'] == 'dnf')
        fail_msg: >-
          This host does not have a tested package manager branch yet.
          Check os_family, pkg_mgr, and Ansible version.

    - name: Print the host's package/service selection
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "OS: {{ ansible_facts['distribution'] }}"
          - "Backend: {{ ansible_facts['pkg_mgr'] }}"
          - "Package: {{ web_package_by_family[ansible_facts['os_family']] }}"

  tasks:
    - name: Install Apache using APT on Debian/Ubuntu
      ansible.builtin.apt:
        name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
        state: present
        update_cache: true
        cache_valid_time: 3600
      when: ansible_facts['os_family'] == 'Debian'

    - name: Install Apache using DNF on RedHat systems supporting DNF
      ansible.builtin.dnf:
        name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'RedHat'

    - name: Ensure Apache service is running and enabled at boot
      ansible.builtin.service:
        name: "{{ web_service_by_family[ansible_facts['os_family']] }}"
        state: started
        enabled: true
```

**How it works:**

- `gather_facts: true` ensures OS/backend details are collected before `pre_tasks`.
- `assert` blocks **hosts outside the supported scope**. This is intentional: a newer host with `pkg_mgr=dnf5` or an older YUM version will not falsely "succeed" because all tasks were skipped.
- Mappings distinguish package/service names by OS family.
- `when` picks exactly **one installation branch** per host.
- `serial: 2` limits the number of hosts per batch; it does not guarantee zero downtime and does not control individual package transactions.
- The `service` task ensures the service is running; installing a package and checking an HTTP endpoint are **two distinct concerns**. For safe production deployments, add appropriate health checks and load balancer handling.

**Limitations of the example:** Apache may conflict with another web server already occupying port 80; repositories may not be ready; service names or backends may differ on untested OS versions. Do not run the sample directly on customer-facing production hosts without verifying preconditions and a rollback plan.

### 8.3. When to Replace Both Branches with `package`?

If you do not need APT/DNF-specific parameters, replace the **two installation tasks** with a single task:

```yaml
- name: Install Apache using the detected package manager
  ansible.builtin.package:
    name: "{{ web_package_by_family[ansible_facts['os_family']] }}"
    state: present
```

Keep the `assert` for supported OSes, and **remove** the two old APT/DNF tasks so you do not install twice. You also need to decide on a metadata refresh policy in a separate step when repositories change. This is a trade-off between **fewer branches and fewer specialized settings** versus **explicit control over backend behavior**.

## 9. Package Versions, Repositories, and Reproducibility

`state: present` only ensures the package exists. It is not enough to reproduce the **exact same version** across two deployment days if the repository changes. `state: latest` depends even more heavily on metadata at runtime.

### Three Common Levels of Control

| Level | Approach | Trade-off |
| --- | --- | --- |
| No version pinning | `state: present` with current repositories | Simple, but hosts may hold different versions |
| Request latest available | `state: latest` | Easy to update, but results change over time |
| Lock package/version and source | Specify tested version, repository snapshot, or golden image | Better reproducibility, requires repo/versioning operations |

In APT, a package string can include version information in `name=version` form. In DNF, package/version specification syntax follows backend rules such as name, version, release, and architecture (*NEVRA*). **Version strings are not directly portable between Debian and RedHat**. Therefore, when writing multi-OS playbooks, store version requirements separately per operating system or standardize via controlled artifacts/repositories.

Example of a structured mapping:

```yaml
approved_packages:
  Debian:
    name: apache2
    # version: chosen according to tested Debian/Ubuntu repository
  RedHat:
    name: httpd
    # version: chosen according to tested RHEL/Rocky repository
```

This is a structural data template, **not yet a valid version value for installation**. Check exact available versions in the repository, dependencies, signatures, and update policies before locking an installation version.

### Do Not Make Pinning the Sole Objective

Version pinning improves reproducibility but can cause hosts to miss security patches if there is no upgrade process. A sound update design typically requires: detecting advisories, testing on staging, updating accepted sources, reviewing changes, canarying, and rolling out in a controlled manner.

## 10. Repositories, Signatures, and Secrets

A package manager only works properly when package sources are valid. A professional playbook should separate **repository management** from **package management**:

- Debian/Ubuntu: APT sources can be managed via supported modules (for example `ansible.builtin.apt_repository` or managing source-formatted files as required by the system).
- RHEL/Rocky: repository configurations can be managed per backend (for example `ansible.builtin.yum_repository` in appropriate environments).
- You must verify package signing keys, CA/TLS trust, mirror endpoints, and key rotation/revocation procedures.
- Internal or private repositories may require credentials: supply them via Vault/secret manager, never commit plaintext tokens in URLs, configuration files, or shell commands.

**Do not disable GPG signature verification or bypass TLS** just to work around repository errors. If a package is unsigned or its signature mismatches, identify a trusted source and artifact intake process rather than weakening verification in production.

When adding a repository, a controlled sequence is:

```text
1. Configure package source and trusted keys
2. Refresh metadata per backend
3. Verify available packages/versions
4. Install or upgrade packages
5. Verify service and health
6. Record results, versions, and rollback capability
```

Repository and key changes are also **infrastructure changes** requiring review. Looking only at the `package` task can cause you to miss risks introduced by the package source.

## 11. Checking Installed Packages and Handling Data Differences

If you need to make decisions based on packages actually installed on the host, Ansible provides the `ansible.builtin.package_facts` module:

```yaml
- name: Gather installed package information
  ansible.builtin.package_facts:
    manager: auto

- name: Notify if git is already present
  ansible.builtin.debug:
    msg: "Git is already installed on this host"
  when: "'git' in ansible_facts['packages']"
```

`ansible_facts['packages']` is a mapping keyed by package name; values typically contain a list of package version entries. Package managers/backends may require additional Python libraries to read this data. `package_facts` is **separate** from the default `gather_facts`/`setup`; do not assume the package list is already populated.

Example inspecting the first package entry (only when data exists):

```yaml
- name: Print git version if package_facts has data
  ansible.builtin.debug:
    msg: "{{ ansible_facts['packages']['git'][0]['version'] }}"
  when:
    - "'git' in ansible_facts['packages']"
    - ansible_facts['packages']['git'] | length > 0
```

A package name may return multiple elements for different architectures/versions; do not assume the first element is the "only version" or the "version used to run the application." To verify the actual runtime, you may need to check the executable or corresponding API/service.

### When Should You Use `package_facts`?

It is suitable for auditing, diagnostics, and conditions that need to know specific package state. However, **do not turn every `state: present` task into a pre-check**: package management modules are already designed to reconcile the desired state; calling `package_facts` excessively can increase runtime and create hard-to-follow logic.

## 12. Pre-Run Change Verification Workflow

A package install command can pull in dependencies, create services, or alter configuration files. Across multiple hosts, steps should be ordered by increasing risk.

### 12.1. Checking Inventory and Facts

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible -i inventories/staging/hosts.yml linux_web \
  -m ansible.builtin.setup -a 'filter=ansible_pkg_mgr'

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --list-hosts
```

The first two commands verify hosts and backends, and the third identifies the host set selected by the playbook. Read-only inspection commands do not install packages on target hosts.

### 12.2. Syntax Checking and Previewing

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml \
  --limit web-debian-lab --check --diff
```

`--syntax-check` catches playbook structure errors but does not verify actual repositories/packages on the host. `--check` only **simulates within what the module supports**; if a package is not yet installed, downstream service tasks may fail or produce different results than a real run. Not every package module provides meaningful output for `--diff`.

For pipelines with secrets, avoid writing sensitive content to logs; tasks managing repositories or private credentials must be designed not to print secrets, using `no_log` where needed.

### 12.3. Test Deployment on One Host Before Expanding

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-webserver.yml --limit web-debian-lab
```

After confirming the package and service work, proceed to the approved group. `serial: 2` in the playbook batches hosts; it does not automatically handle load balancer draining, health checks, or rollbacks. For user-facing services, add those steps according to the real architecture.

### 12.4. Re-Running to Evaluate Idempotence

If there are no external changes and packages/repositories still match, the install task usually reports `ok` on the next run. If repository metadata has expired, the cache refresh step may report a change; that does not necessarily mean Apache was reinstalled.

Check the recap **per task, per host**. If one host installs successfully and another fails due to a repo issue, do not keep re-running package commands across the entire fleet without understanding the root cause.

## 13. Common Errors in Multi-OS Package Management

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `apt` fails on a Rocky host | Wrong module for OS/backend | Check `os_family`, `pkg_mgr`, add appropriate `when` |
| `dnf` fails on a RedHat-family host | Host uses YUM/DNF5 or incompatible backend | Check host/Ansible versions and choose a genuinely supported module |
| `package` reports package not found | Package name differs across distros or repo lacks the package | Use package name mapping and check repositories |
| `update_cache` network error | Issue with mirror, proxy, DNS, repo, or CA | Verify connectivity and package source; do not arbitrarily disable verification |
| APT is locked | Another APT/dpkg operation is running | Check legitimate processes; consider `lock_timeout` |
| Cannot install due to insufficient privileges | Missing `become` or account lacks permissions | Grant appropriate least privilege and run with approval |
| Package is present but service is not running | Installing a package does not mean the service is running | Use a separate `service` task and health check |
| `state: latest` triggers unexpected updates | Repo has newer version than last run | Pin versions/sources or follow a tested upgrade process |
| Host keeps old version despite `present` | `present` does not request an upgrade | Define an explicit version upgrade policy |
| Playbook skips all APT/DNF branches yet reports success | Host falls outside `when` conditions | Use `assert` to block unsupported OS/backends |
| Package module lacks Python/SDK | Minimal managed node or missing dependency | Check Python, perform controlled bootstrap, and verify module environment |
| `--check` differs from real run | Dependencies/services do not exist yet in check mode | Test on staging and verify actual state |

### Effective Investigation Sequence

```text
Does inventory target the right hosts?
       ↓
Are os_family / distribution / pkg_mgr facts accurate?
       ↓
Does the chosen module support the host's backend?
       ↓
Do the package name and version exist in the repository?
       ↓
Are repository, signatures, network, lock, and permissions valid?
       ↓
What did the installation module report?
       ↓
Have service + health checks reached the desired state?
```

Switching from `apt` to `shell: apt-get ...` rarely fixes root causes such as a misconfigured repo or insufficient privileges; it only loses Ansible's declarative state expression and structured result handling.

## 14. Practice Exercises

### Exercise 1: Choosing a Module by Problem Scope

For each requirement, explain whether to prefer `package`, `apt`, or `dnf`:

| Requirement | Suggested choice | Reason |
| --- | --- | --- |
| Ensure `curl` is present on Debian and Rocky | `package` | Generic behavior, same package name in the assumed lab |
| Refresh APT metadata by TTL then install `git` | `apt` | Requires APT-specific `cache_valid_time` |
| Temporarily enable an approved DNF repository to install a package | `dnf` | Requires DNF-specific `enablerepo` |
| Install Apache on Debian and Rocky | `package` + mapping, or two APT/DNF branches | Package names differ |
| Upgrade security packages by advisory on a DNF host | `dnf` with tested policy | Depends on repository metadata and backend features |
| Install a package not present in current repositories | Do not install yet | Need to check package source and trust policy first |

### Exercise 2: Checking Backends in the Lab

1. Create an inventory with one Debian/Ubuntu machine and one RHEL/Rocky machine you are authorized to manage.
2. Run `ansible.builtin.setup` to read `os_family`, `distribution`, and `pkg_mgr` for each machine.
3. Write a `debug` playbook that prints the chosen module **without installing any packages yet**.
4. Add `assert` to reject hosts with package managers outside the tested cases.
5. Run `--list-hosts` and verify the host list is accurate before execution.

### Exercise 3: Practicing Desired State

1. Use `ansible.builtin.package` to ensure `curl` and `git` are present on lab hosts.
2. Re-run the playbook to observe `ok`/`changed`. Note when package metadata needs to be refreshed.
3. Add an APT branch with `update_cache: true, cache_valid_time: 3600`; restrict it to Debian/Ubuntu.
4. Add a DNF branch with `update_cache: true`; restrict it to hosts with compatible DNF.
5. Use a mapping to switch between `apache2` and `httpd` by OS, checking the result with `debug` before installing.
6. Run `--check --diff` on one host and compare with the real run, noting observed limitations.
7. Write a brief note documenting installed package versions, repository sources, health checks, and rollback steps per lab policy.

### Self-Check Questions

**1. How does `package` differ from `apt` and `dnf`?**  
`package` provides a generic interface and selects the appropriate backend; `apt` and `dnf` allow controlling features specific to each package manager.

**2. Does `state: present` guarantee installing the latest version?**  
No. It ensures the package is present. Upgrading requires an appropriate policy and state.

**3. Why should `state: latest` not be used by default across all of production?**  
Because repositories can change over time, causing an unchanged playbook to install different, untested versions.

**4. How do you choose the right Apache package name on Debian and RHEL?**  
Use OS facts and a mapping—for example `Debian: apache2`, `RedHat: httpd`—and verify across supported OS versions.

**5. Can APT's `cache_valid_time` be used as a standard parameter across all backends?**  
No. It is an APT-specific option; other backends have their own cache management mechanisms.

**6. Why should there be an `assert` at the beginning of a multi-OS playbook?**  
So unsupported hosts fail with a clear message, instead of having all conditional tasks skipped and appearing as if configuration succeeded.

**7. Does a successful package installation prove the application is ready?**  
No. You must check services, configuration, ports/endpoints, health checks, and business logic conditions.

**8. When APT is locked or DNF cannot find a repository, what should you do?**  
Investigate package manager processes, permissions, connectivity, package sources, and metadata; do not hastily fall back to shell or disable verification controls.

Consistent package management with Ansible starts with **selecting the right package manager per host, declaring the desired state, controlling repositories and versions, and verifying actual results**. Use `package` to share simple logic; use `apt` or `dnf` when you need backend-specific control. Combining facts, Jinja2 mappings, playbooks, roles, inventories, and pre-run checks makes multi-OS management both maintainable and verifiable by evidence.

## Official Documentation

- [Ansible — ansible.builtin.package module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_module.html)
- [Ansible — ansible.builtin.apt module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html)
- [Ansible — ansible.builtin.dnf module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dnf_module.html)
- [Ansible — ansible.builtin.package_facts module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/package_facts_module.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Discovering facts and variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
