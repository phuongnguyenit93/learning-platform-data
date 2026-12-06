# Reducing Module Loops with List Parameters When Supported

When Ansible configures many machines, a playbook can execute hundreds or thousands of tasks. Many roles use `loop` to install packages one by one even though the package manager module already accepts **a list of package names in a single call**. In terms of final state, the two approaches can be equivalent; in terms of performance, passing a list typically reduces how many times Ansible prepares, transfers, and invokes the module, as well as how many separate requests the package manager must process.

This lesson belongs to the **Performance** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It builds on skills in writing playbooks, modules, Jinja2 variables, roles, collections, inventory, and consistent multi-host deployments. The goal is not to eliminate every loop, but to **identify operations sharing the same intent and parameters and consolidate them into a single list-capable module call**, while preserving behavior and error control.

After this lesson, you can:

- Distinguish module invocation counts using `loop` versus passing a list parameter to the module.
- Optimize appropriate tasks such as `ansible.builtin.apt`, `ansible.builtin.dnf`, `ansible.builtin.package`, and `ansible.builtin.pip`.
- Identify when **you cannot or should not consolidate**: single-object modules, per-item conditionals, differing states, or needing per-item results/rollback.
- Understand how `register`, `changed`, errors, handlers, and idempotency behave after consolidation.
- Measure performance in a controlled way rather than assuming "fewer tasks is always faster."
- Design roles using list variables, validate inputs, and test results before rolling out across many machines.

## 1. Why Can a Loop Trigger Many Module Invocations?

In Ansible, `loop` repeats a task once per element. For example, three packages—`curl`, `jq`, and `ca-certificates`—are handled through three module executions on **each host**:

```yaml
---
- name: Install baseline tools using a loop
  hosts: debian_lab
  become: true
  gather_facts: false
  vars:
    baseline_packages:
      - curl
      - jq
      - ca-certificates

  tasks:
    - name: Install each package individually
      ansible.builtin.apt:
        name: "{{ item }}"
        state: present
      loop: "{{ baseline_packages }}"
```

Logically, Ansible processes this as:

```text
Host deb01:
  call apt module with name=curl
  call apt module with name=jq
  call apt module with name=ca-certificates

Host deb02:
  call apt module with name=curl
  call apt module with name=jq
  call apt module with name=ca-certificates
```

Looping over a list is completely valid and provides clear per-item output. However, if all three packages require the **same `state: present`, same package manager, same cache policy, and same conditionals**, `apt` supports passing all three names in `name` at once:

```yaml
---
- name: Install baseline tools using a list
  hosts: debian_lab
  become: true
  gather_facts: false
  vars:
    baseline_packages:
      - curl
      - jq
      - ca-certificates

  tasks:
    - name: Install packages in a single apt call
      ansible.builtin.apt:
        name: "{{ baseline_packages }}"
        state: present
```

**Core difference:** the first example invokes `apt` three times per host; the second invokes `apt` **once** per host with `name` set to a three-element list. The package manager can handle these packages in a single request/transaction where applicable, though internal details depend on the module version and operating system.

```mermaid
flowchart LR
    subgraph LOOP["Approach 1: loop"]
      L["List of 3 names"] --> L1["apt(curl)"]
      L --> L2["apt(jq)"]
      L --> L3["apt(ca-certificates)"]
    end
    subgraph LIST["Approach 2: list parameter"]
      A["List of 3 names"] --> B["apt([curl, jq, ca-certificates])"]
    end
```

### Invocation Count Does Not Equal New SSH Connections

Ansible can reuse SSH connections (`ControlPersist`, pipelining, or persistent connection plugins) and run across hosts in parallel. Do not claim that 30 loop items necessarily open 30 new SSH sessions. What decreases primarily is the **number of task/module executions and package-manager invocations**, which carry initialization, argument transfer, state-checking, and dependency-resolution overhead.

Actual speedup depends on package caches, controller resources, host speed, package repositories, network connectivity, and concurrent host count.

## 2. Cost Model: Hosts Multiplied by Items

Suppose:

- \(H\) is the number of hosts receiving the task.
- \(P\) is the number of packages managed per host.
- There are no per-item skip conditions, retries, or scope changes.

The expected number of **module invocations** with a loop is roughly \(H \times P\); with a single list parameter it is roughly \(H\).

| Hosts | Packages/Host | `apt` via `loop` | `apt` with list |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 3 calls | 1 call |
| 10 | 10 | 100 calls | 10 calls |
| 40 | 30 | 1,200 calls | 40 calls |
| 100 | 20 | 2,000 calls | 100 calls |

This is an **Ansible-level invocation model**, not benchmark data and not a linear time prediction. Package managers still take time to resolve dependencies or download packages; one multi-package transaction also takes longer than a single-package transaction.

Using a simple estimate:

\[
T_{\text{loop}} \approx P \times t_{\text{module}} + \sum_{i=1}^{P} t_{\text{package},i}
\]

\[
T_{\text{list}} \approx t_{\text{module}} + t_{\text{package-list}}
\]

reducing \(P\) invocations down to one **mainly eliminates repeated module-invocation overhead**. Never assume runtime always becomes \(P\) times faster, because \(t_{\text{package-list}}\) does not equal the sum of isolated times and many steps run concurrently or hit caches.

## 3. First Step: Verify Whether the Module Actually Supports Lists

Not every Ansible parameter named `name` accepts a list. Always check the documentation for the **exact module and collection version you are using** rather than guessing from parameter names.

Look it up directly on a controller with Ansible installed:

```bash
ansible-doc ansible.builtin.apt
ansible-doc ansible.builtin.package
ansible-doc ansible.builtin.dnf
ansible-doc ansible.builtin.pip

# View parameter summary only (when your ansible-doc version supports -s)
ansible-doc -s ansible.builtin.apt
```

Check specifically:

1. Which parameters accept `list` or `str/list`?
2. Does each element carry the exact same semantics as a single call?
3. Do all elements share the **same state** (`present`/`absent`/`latest`)?
4. Does the module process elements as **one transaction or one combined result**?
5. Do `check_mode`, `diff_mode`, error reporting, and `register` behave differently with a list?
6. Are there distro, package-manager, or collection-version limitations?

### Guidance Table

| Module | Example List Parameter | When to Apply | Notes |
| --- | --- | --- | --- |
| `ansible.builtin.apt` | `name: ['curl', 'jq']` | Installing/removing apt packages with same `state` | For Debian/Ubuntu; check cache, dependencies, and versions |
| `ansible.builtin.dnf` | `name: ['curl', 'jq']` | Managing multiple packages on DNF distros | Do not mix with `state: absent` packages in one task |
| `ansible.builtin.package` | `name: ['curl', 'jq']` | Roles wanting a package-manager abstraction | Package names are not guaranteed identical across distros |
| `ansible.builtin.pip` | `name: ['requests', 'PyYAML']` | Installing multiple Python libraries in one env | Control venv, dependencies, and pinned versions |
| `ansible.builtin.file` | `path` is a single path | Do **not** replace loops creating multiple files with a `path` list | Does not accept arbitrary path lists just because `path` is a parameter |
| `ansible.builtin.user` | `name` is one user | Do **not** combine multiple users into a `name` list | Each user has distinct shell/home/groups |
| `ansible.builtin.service` | `name` is one service | Do **not** blindly combine different services | Each service has its own state and dependencies |

Examples in this table are **guidance only**, not API guarantees across all versions. For modules outside `ansible.builtin`, inspect the corresponding collection's documentation.

## 4. Optimizing `apt`: Preserving State and Cutting Repeated Work

### 4.1. Pre-Optimization Pattern

```yaml
---
- name: Install web server dependencies one package at a time
  hosts: debian_lab
  become: true
  gather_facts: false

  vars:
    web_packages:
      - ca-certificates
      - curl
      - jq
      - nginx

  tasks:
    - name: Ensure each package is installed
      ansible.builtin.apt:
        name: "{{ item }}"
        state: present
        update_cache: true
      loop: "{{ web_packages }}"
```

`update_cache: true` sits inside every module call; depending on the package cache and module internals, repeated calls can duplicate metadata checks/updates. A loop also generates per-item output, which grows noisy with large package lists.

### 4.2. Post-Optimization Pattern

```yaml
---
- name: Install web server dependencies as a list
  hosts: debian_lab
  become: true
  gather_facts: false

  vars:
    web_packages:
      - ca-certificates
      - curl
      - jq
      - nginx

  tasks:
    - name: Ensure package list is installed
      ansible.builtin.apt:
        name: "{{ web_packages }}"
        state: present
        update_cache: true
        cache_valid_time: 3600
```

In this example:

- **One `apt` invocation per host** handles the entire list.
- `state: present` applies uniformly to all packages.
- `update_cache: true` paired with `cache_valid_time: 3600` refreshes metadata only when the cache is older than the policy allows, avoiding redundant updates across closely spaced runs.
- `web_packages` stays a clean YAML list; there is no need to `join` it into a shell string.

Do not replace the task with `shell: "apt-get install -y {{ web_packages | join(' ') }}"`: doing so loses declarative state semantics and introduces input-handling, reporting, check-mode, and quoting risks. Always prefer a module with a native list API.

### 4.3. Semantic Changes to Watch For

Grouping packages into a single call lets the package manager **resolve dependencies, plan changes, and handle conflicts as one set**. If one package is missing or has a version conflict, the entire task can fail; with a loop, earlier items may already have changed before the failing item.

That is an important difference in **atomicity and post-failure state**. Never promise that a grouped transaction always rolls back cleanly or that a loop always produces the exact same partial failure state in every scenario.

## 5. `package`, `dnf`, and `pip`: Same Principle, Different Environments

### 5.1. `ansible.builtin.package`

`package` provides a generic interface and picks the underlying package manager when supported by the environment and module:

```yaml
---
- name: Install common toolset
  hosts: app
  become: true
  gather_facts: true

  vars:
    common_packages:
      - curl
      - git

  tasks:
    - name: Install required packages
      ansible.builtin.package:
        name: "{{ common_packages }}"
        state: present
```

The advantage is a single role sharing a common list. However, **package names and repository behaviors differ across distributions**. For instance, `python3-venv` may work on certain Debian/Ubuntu releases yet not match the exact package name on Rocky Linux. Using `package` does not automatically translate package-name matrices if your inputs are incompatible.

If a role supports multiple distros, build per-OS package lists, validate the supported distro, and invoke the module **once per group needing the same state**.

### 5.2. `ansible.builtin.dnf`

On compatible DNF-based operating systems:

```yaml
- name: Install RedHat-family toolset
  ansible.builtin.dnf:
    name:
      - curl
      - git
      - jq
    state: present
```

Avoid replacing this with:

```yaml
# Causes extra module invocations when per-item results are unnecessary
- name: Install each tool with dnf
  ansible.builtin.dnf:
    name: "{{ item }}"
    state: present
  loop:
    - curl
    - git
    - jq
```

Both are valid when all conditions match. Passing a list cuts module invocations and lets the package manager resolve dependencies as a group. Note that `state: latest` can upgrade packages whenever upstream repositories update; that is an **operational policy decision**, not a harmless speedup. Use `present` or pinned versions when stability is required.

### 5.3. `ansible.builtin.pip`

`pip` accepts a list of packages in its `name` parameter, for example:

```yaml
- name: Install Python libraries into virtual environment
  ansible.builtin.pip:
    name:
      - "requests==2.32.3"
      - "PyYAML==6.0.2"
    virtualenv: /opt/example-app/venv
    state: present
```

This example assumes the host has Python, virtualenv tooling, and write permissions for the target path. The versions shown are **illustrative values** and must be checked for compatibility with your application and Python version. Do not mix system and application libraries when isolation is required; in production, managing dependencies with a version- and hash-pinned `requirements.txt` may better satisfy supply-chain policy.

Using a list reduces module calls, though it **does not guarantee** faster download/install times in every case. Always measure `pip` resolver time, package index latency, and cache state.

## 6. When Should You Keep `loop`?

Consolidation requires both that the module **supports lists** and that all elements **share one operation contract**. Do not consolidate if doing so drops per-item conditionals or widens failure impact improperly.

### 6.1. Modules Managing One Object at a Time

For example, creating multiple users with distinct shells and groups:

```yaml
- name: Create service accounts
  ansible.builtin.user:
    name: "{{ item.name }}"
    shell: "{{ item.shell }}"
    groups: "{{ item.groups }}"
    append: true
    state: present
  loop:
    - name: app_writer
      shell: /usr/sbin/nologin
      groups: app
    - name: report_reader
      shell: /usr/sbin/nologin
      groups: reports
```

`ansible.builtin.user` has no list-based `name` parameter for setting per-account attributes across multiple users. Trying `name: "{{ users }}"` is an **API error**, not an optimization.

Similarly, `ansible.builtin.file` manages one path per call:

```yaml
- name: Create directories with distinct permissions
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    mode: "{{ item.mode }}"
  loop:
    - path: /opt/example-app
      mode: "0755"
    - path: /var/lib/example-app/private
      mode: "0700"
```

Each directory needs a different `mode`. Keeping the loop here is right; you cannot simply pass a list to `path`.

### 6.2. Same Module, Different `state`

Some packages must be installed while others must be removed:

```yaml
vars:
  packages_present:
    - curl
    - ca-certificates
  packages_absent:
    - telnet
    - rsh-client

tasks:
  - name: Install approved packages
    ansible.builtin.apt:
      name: "{{ packages_present }}"
      state: present

  - name: Remove forbidden packages per policy
    ansible.builtin.apt:
      name: "{{ packages_absent }}"
      state: absent
```

Here we group into **two tasks**, each taking a list with a uniform state. Never mix packages to install and remove inside one `name` list with `state: present`: the module has no way to know which items should be removed.

### 6.3. Per-Item Conditionals

```yaml
- name: Install only policy-enabled packages
  ansible.builtin.apt:
    name: "{{ item.name }}"
    state: present
  loop: "{{ optional_packages }}"
  when: item.enabled | bool
```

Replacing `loop` with raw `optional_packages` without filtering could install packages marked disabled. You can normalize the data into a filtered list containing only approved `name` strings, **provided the condition is preserved accurately**. If conditions depend on host, OS, repository, or resources, compute/filter the policy first and pass the verified list into the module.

Example of pre-filtered data at the vars layer rather than passing `name`/`enabled` objects directly to `apt.name`:

```yaml
vars:
  # List derived from an approved policy, not raw objects.
  enabled_packages:
    - curl
    - jq

tasks:
  - name: Install approved packages
    ansible.builtin.apt:
      name: "{{ enabled_packages }}"
      state: present
```

### 6.4. When Per-Item `register`, `retries`, or Error Handling Is Needed

With a loop:

```yaml
- name: Check each endpoint individually
  ansible.builtin.uri:
    url: "{{ item }}"
    status_code: 200
  loop:
    - https://service-a.example.org/ready
    - https://service-b.example.org/ready
  register: endpoint_checks
```

In `endpoint_checks`, the result typically includes a `results` array mapped per item, making it easy to pinpoint which endpoint failed. `uri` does not accept a list of URLs to check in a single call, so keep the loop.

Some workflows require per-item retries, contextual logging, or per-object rollback. Merging elements into one task changes **observability granularity and failure scope**. Never sacrifice critical verification just to trim lines of YAML.

## 7. How Do `register`, `changed`, and `notify` Change After Consolidation?

With a loop:

```yaml
- name: Install packages item by item
  ansible.builtin.apt:
    name: "{{ item }}"
    state: present
  loop: "{{ packages }}"
  register: install_loop_result
```

Normally the registered variable contains `install_loop_result.results` with per-item entries. That helps debug an individual package, at the cost of longer logs and one module invocation per package.

With a list:

```yaml
- name: Install packages in one call
  ansible.builtin.apt:
    name: "{{ packages }}"
    state: present
  register: install_list_result
```

`install_list_result` is the **result of a single module call**. It may include backend package details, but do not assume it has the exact per-item `results` structure produced by `loop`. When refactoring a role, update all downstream tasks that **depend on the registered variable**; do not change two YAML lines while leaving `.results` references broken.

### Will Handlers Restart Multiple Times?

Example:

```yaml
- name: Install web packages
  ansible.builtin.apt:
    name: "{{ web_packages }}"
    state: present
  notify: Restart nginx
```

A task reporting `changed` can notify a handler, and Ansible processes handlers normally. Across a multi-item loop, multiple iterations may report changed/notify, yet a handler of a given name still typically executes **only once at the handler flush point**. So do not pitch list consolidation as a way to "avoid N handler restarts": Ansible already deduplicates repeated notifications within a flush cycle.

The real performance gain comes from fewer module calls and package-manager operations, while notify/restart behavior should still be verified independently.

### Idempotency Remains Mandatory

Both `loop` and list forms can be idempotent when the module and inputs are valid: a second run with the same packages and `state: present` normally makes no changes when packages are already installed. However:

- Passing a list does not make an append-only `shell` task idempotent.
- `state: latest` can trigger changes whenever upstream repositories update.
- An inaccurate custom `changed_when` can misreport changes.
- A package-manager backend may resolve dependencies slightly differently as a batch vs. one by one; test in practice.

Never use `changed_when: false` just to make output look clean when the module actually modifies the system.

## 8. A Clean Role Separating Configuration Variables from Actions

In a `baseline` role, suppose we want to install a toolset on Debian/Ubuntu and verify the result. Use a list variable as input rather than writing one task per package.

**Example structure:**

```text
roles/
└── baseline/
    ├── defaults/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

**`roles/baseline/defaults/main.yml`**

```yaml
---
baseline_debian_packages:
  - ca-certificates
  - curl
  - jq
```

**`roles/baseline/tasks/main.yml`**

```yaml
---
- name: Ensure role only runs on supported Debian systems
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] == 'Debian'
    fail_msg: "Demo role supports only tested Debian/Ubuntu systems."

- name: Verify package variable is a non-empty list
  ansible.builtin.assert:
    that:
      - baseline_debian_packages is defined
      - baseline_debian_packages | type_debug == 'list'
      - baseline_debian_packages | length > 0
    fail_msg: "baseline_debian_packages must be a non-empty list."

- name: Install baseline packages in a single apt call
  ansible.builtin.apt:
    name: "{{ baseline_debian_packages }}"
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true

- name: Gather package facts after installation
  ansible.builtin.package_facts:
    manager: auto

- name: Verify each package appears in package facts
  ansible.builtin.assert:
    that:
      - item in ansible_facts.packages
    fail_msg: "Package {{ item }} missing from package facts."
  loop: "{{ baseline_debian_packages }}"
```

**Playbook invoking the role:**

```yaml
---
- name: Test baseline package installation on Debian lab
  hosts: debian_lab
  gather_facts: true
  roles:
    - baseline
```

Key highlights:

1. The `apt` task **does not loop**; it accepts a list of packages.
2. Verification uses `loop` because we want an assertion per **individual package**, and `assert` does not trigger remote package-manager runs per item. Optimization does not mean deleting all loops.
3. `gather_facts: true` supplies `ansible_facts['os_family']` before the role validates the distro.
4. `package_facts` depends on the backend and Python bindings on the managed node; it checks package-manager state, not whether a "service is running."
5. Test the role on the exact Debian/Ubuntu versions your project supports rather than relying solely on `os_family`.

For other package managers, define distro-appropriate variables and one module call **per list sharing a policy**. Never feed a Debian package list straight to Rocky Linux without verifying compatibility.

## 9. Measuring Performance Correctly

An optimization only counts when functional results match and time/resources genuinely improve. Accurate measurement requires controlling the **initial state**.

### 9.1. Preparing Two Variants

- **Baseline:** `apt` task using `loop` over the same packages.
- **Optimized:** `apt` task receiving the full list.
- Identical inventory, `become` permissions, package versions, network repository, `forks`, `serial`, connection plugin, callbacks, and caching policy.
- Do not run both back-to-back on **the same machine where packages are already installed** and claim the second run was faster due to optimization: the second run had nothing left to install.

In the lab, use two VMs created from the **same clean snapshot**, or revert snapshots between runs. Repeat multiple times in controlled order to minimize noise from system load and caches.

### 9.2. Recording Duration and Invocation Counts

On a Linux controller:

```bash
# Example: baseline and optimized are two prepared lab playbooks
/usr/bin/time -p ansible-playbook -i inventory.yml baseline.yml
/usr/bin/time -p ansible-playbook -i inventory.yml optimized.yml
```

Running them back-to-back like this on the same system **without resetting state** only illustrates the timing command—it is **not a fair benchmark**. Use a restorable test environment so both runs start from identical conditions.

You can enable a timing callback such as `ansible.posix.profile_tasks` if `ansible.posix` and your Ansible version support it:

```ini
# Lab project ansible.cfg (illustrative, optional)
[defaults]
callbacks_enabled = ansible.posix.profile_tasks
```

Callbacks help reveal per-task time, yet they do not replace inspecting package-manager work or controlling lab state. If the callback is unavailable or incompatible, collect task timestamps from CI/pipeline logs instead.

### 9.3. Sample Results Table to Collect

| Metric | Loop | List Parameter | Evaluation Method |
| --- | --- | --- | --- |
| `apt` module invocations per host | Equal to package count | One | Check logs and task structure |
| Total execution time | Measured at runner | Measured at runner | Compare multiple runs from same initial state |
| Package manager duration | Measured on host | Measured on host | Separate resolve/download/install phases |
| Packages actually installed | Compare facts | Compare facts | Must match identically |
| Re-run result | Observe `changed` | Observe `changed` | Both must stay stable under idempotency |
| State when a package fails | Track partial packages changed | Track post-transaction state | Assess error-handling differences |
| Debugging clarity | Per-item results | Combined result | Choose appropriate granularity |

A valid outcome might show **lists noticeably cut task time when installing many packages**, or show little difference when packages are already present, the package manager is fast, or the bottleneck lies elsewhere. Never optimize on assumptions.

## 10. Optimizing at the Right Layer: Do Not Confuse Techniques

Other techniques can complement list parameters, though they solve different problems:

| Technique | Primary Effect | Relationship to List Consolidation |
| --- | --- | --- |
| `forks` | Increases hosts processed in parallel | Does not reduce module calls **per host** |
| `serial` | Splits hosts into batches to limit risk or load | Does not turn a package loop into a single call |
| SSH `ControlPersist` | Reuses SSH connections | Cuts connection setup, does not remove item processing |
| Pipelining | Reduces module transfer/startup overhead | Complementary, does not replace module APIs |
| Fact caching | Cuts repeated fact gathering when suitable | Does not merge a package loop into one transaction |
| `run_once` | Runs task once within execution scope | Valid only when logic should run once; wrong if every host needs packages |
| `async`/`poll` | Orchestrates long or background tasks | Does not turn separate items into one API call |
| List-accepting modules | Consolidates uniform items in one task | Directly cuts module invocations per host |

**Warning on `run_once`:** never replace `apt` across 100 hosts with `run_once` just to cut calls; it will skip installing software on the other 99 hosts. List consolidation preserves the exact host target scope.

For cloud APIs or network modules, some operations support bulk/batch requests while others do not. Use bulk parameters only when the **module/collection explicitly documents and supports that behavior**, while managing rate limits, partial failures, and idempotency. Never infer from `apt` that every `name` parameter accepts a list.

## 11. Handling Failures in a List Element

Suppose a list contains 20 packages and one package does not exist in the repository. With `loop`, output pinpoints the failing item while earlier items may already be installed. With a list, the task can fail during dependency/transaction resolution for the whole set.

Strategy:

1. **Validate inputs:** remove duplicate package names, typos, and wrong data types before running.
2. **Group thoughtfully:** separate mandatory packages from optional ones; split by repository or condition if merging obscures intent.
3. **Inspect detailed results:** when a list task fails, read `msg`, `stdout`, `stderr`, or package-manager logs; do not assume `register.results` exists per item.
4. **Retry only after checking real state:** partial operations may have completed if the backend/environment is not fully atomic.
5. **Preserve idempotency:** after fixing the repo or input, re-run the same `present`/`absent` task rather than falling back to unchecked shell commands.
6. **Never mask failures:** never slap `ignore_errors: true` onto a required package list just to keep CI green when a needed package is missing.

### When Should You Split into Multiple Lists?

Example:

```yaml
vars:
  core_packages:
    - ca-certificates
    - curl
  observability_packages:
    - jq
    - rsyslog

tasks:
  - name: Install mandatory baseline tools
    ansible.builtin.apt:
      name: "{{ core_packages }}"
      state: present

  - name: Install observability tools only where enabled by policy
    ansible.builtin.apt:
      name: "{{ observability_packages }}"
      state: present
    when: enable_observability | default(false) | bool
```

Splitting into two tasks here **preserves conditional contracts** and clearly separates baseline failures from optional observability failures. Optimization does not mean cramming every package on the system into **one giant list** regardless of operational needs.

## 12. Testing Before and After Refactoring

When converting a role from `loop` to a list, prove that refactoring did not alter desired outcomes. Checklist:

| Step | Verification |
| --- | --- |
| Read module docs | `name` supports list in the exact collection/version |
| Validate inputs | Properly typed list with no unapproved items |
| Preserve `state` | Do not mix `present`, `absent`, `latest` |
| Preserve conditions | `when`, tags, `become`, delegation, retries, check mode intact |
| Verify error handling | Clear handling for missing packages or dependency conflicts |
| Compare post-run state | Resulting packages, versions, and services match prior behavior |
| Verify re-run | Identical inputs produce no unexpected changes |
| Observe handlers | Services do not restart at unintended times |
| Check logs/register | No broken references to `.results` after removing `loop` |
| Benchmark | Measure under equivalent environment and initial state |

### Lab Verification Commands

```bash
# Check syntax and host scope
ansible-playbook -i inventory.yml baseline-role.yml --syntax-check
ansible-playbook -i inventory.yml baseline-role.yml --list-hosts

# Preview where modules support it (does not replace real deployment tests)
ansible-playbook -i inventory.yml baseline-role.yml --check --diff

# Test live on one authorized lab host after verifying permissions/impact
ansible-playbook -i inventory.yml baseline-role.yml --limit deb01
```

This assumes `inventory.yml` defines `deb01` in `debian_lab` and `baseline-role.yml` invokes the demo role from Section 8. Before running live, confirm package repositories, `become` permissions, and target machines. Use Molecule or VM snapshots to test changes on a supported Debian system.

`--check` is imperfect for some modules or complex dependencies, and `--diff` can print sensitive configuration details if enabled on other tasks in a role. For non-secret package modules it is helpful for review, yet avoid enabling diff blindly across entire production playbooks.

## 13. Practice Scenarios

**Scenario 1.** A role uses `apt` with `loop` to install 15 packages all with `state: present`. How should you optimize it?

> **Hint:** Replace `name: "{{ item }}"` and `loop` with `name: "{{ packages }}"`, keeping the YAML list and identical state/conditionals. Check docs for your `apt` module version, test in lab, and verify idempotency.

**Scenario 2.** Across 40 hosts, each host installs 30 packages one item at a time. Under the simplified Ansible-level model, how does the number of `apt` module calls change after consolidation?

> **Hint:** From roughly 1,200 invocations down to 40 invocations, assuming all hosts and packages run. That measures module invocations, not a guarantee of a 30x runtime speedup.

**Scenario 3.** An `ansible.builtin.user` loop creates three accounts with different shells and groups. Can `name` be replaced with a list?

> **Hint:** No. `user` manages one account per call; keep the loop or use a dedicated module/API that truly supports bulk user management.

**Scenario 4.** One list contains packages to install and packages to remove. Why can't you just pass everything to a single `apt` task with `state: present`?

> **Hint:** Because every item in the list shares the same `state`; `present` will not remove forbidden packages. Split into `present` and `absent` lists.

**Scenario 5.** After removing `loop`, a downstream task still references `install_result.results[0]`. What can happen?

> **Hint:** A list-based call does not return loop-shaped results; downstream tasks may fail or read wrong fields. Update `register` handling and verify against actual module output.

**Scenario 6.** You measure the baseline first run on a VM with no packages installed, then run the optimized playbook on the same VM after packages are installed. Is the conclusion "optimized is faster" valid?

> **Hint:** No. The two runs started from different states. Restore an identical VM/snapshot and control cache, repos, load, `forks`, and connection settings before comparing.

**Scenario 7.** When consolidating a package list, one bad package fails the task. Should you add `ignore_errors: true` to keep CI green?

> **Hint:** No. Fix the data/repository, separate optional packages, or design an explicit failure policy; never ignore failures on mandatory packages.

**Scenario 8.** A role checks individual URLs using `ansible.builtin.uri` with `loop`. Should you convert `url` into a list just to "reduce loops"?

> **Hint:** No. `uri.url` has no list contract for batching multiple URLs; keep the loop and per-item results when checking multiple endpoints.

**Scenario 9.** A team wants to add `run_once` to a list-based `package` task to cut calls even further across 100 hosts. Is that valid?

> **Hint:** Wrong if every host needs the package. `run_once` skips configuring the other hosts; list consolidation cuts calls **per host** without skipping hosts.

## 14. Key Principles to Remember

1. **`loop` runs a task repeatedly per item; a list parameter gives the module a set of items in one call.** Consolidating is a deliberate choice, not an unconditional syntax shortcut.
2. **Prefer list-capable modules whenever all elements share the same operation and conditions.** This especially fits package managers like `apt`, `dnf`, `package`, and `pip` where supported.
3. **Never assume a parameter named `name` accepts lists.** Read `ansible-doc`, check the API, and test in a matching environment.
4. **Preserve semantics before optimizing:** `state`, `when`, `register`, failure policy, idempotency, handlers, and host scope must remain accurate.
5. **Keep loops when genuinely needed:** individual users/files/services, per-item conditions, per-item retries/verification, or modules without bulk APIs.
6. **Measure fairly:** module call counts may drop sharply, yet total duration does not scale linearly; always measure from identical starting states.
7. **Performance never overrides correctness and safety:** never silence errors, never replace modules with joined shell strings, and never drop validation just to shrink task count.

References: [Ansible — Loops](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_loops.html), [Ansible — apt module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/apt_module.html), [Ansible — dnf module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/dnf_module.html), [Ansible — package module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/package_module.html), [Ansible — pip module](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/pip_module.html), [Ansible — Playbook execution strategies](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html).
