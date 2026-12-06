# Handling Missing Facts, Stale Facts, and Differences When Disabling `gather_facts`

## 1. What Are Facts and Why Care About Their Freshness?

In Ansible, **facts** are data describing a machine or environment discovered during execution: operating system, distribution version, CPU architecture, network addresses, memory, and many other attributes. Playbooks can rely on this information to pick modules, render Jinja2 templates, or decide whether a task should run.

For example, a single role deploying a monitoring service can choose different package installation methods by OS family:

~~~yaml
- name: Install package on Debian family
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
~~~

This conditional is trustworthy only when the `os_family` fact **has been gathered** and is fresh enough for the current decision. If the fact is missing, Ansible can fail with an undefined error. If the data comes from a stale cache or an earlier gather before the machine was upgraded, the playbook may take the wrong branch.

Therefore, three states must be distinguished:

1. **Facts are missing:** Ansible has no readable data in the current host context.
2. **Facts exist but are stale:** data is present, yet no longer reflects the host's real state.
3. **Facts exist and are valid:** data was gathered or verified recently enough, from a source matching requirements.

This lesson focuses on distinguishing those three states using `gather_facts`, `ansible.builtin.setup`, specialized fact-gathering modules, and input checks for consistent multi-host operations.

## 2. When Are Facts Created?

Normally, Ansible gathers facts at the **start of each play** when `gather_facts` is enabled. On common POSIX hosts, the default mechanism typically uses `ansible.builtin.setup`. Facts are then attached to the host and accessible in Jinja2 expressions.

~~~yaml
---
- name: Read operating system information
  hosts: web
  gather_facts: true
  tasks:
    - name: Display operating system
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts['os_family'] }}"
          - "Distribution: {{ ansible_facts['distribution'] }}"
          - "Version: {{ ansible_facts['distribution_version'] }}"
~~~

On Ubuntu machines, `os_family` is normally `Debian` and `distribution` is `Ubuntu`; on other distributions, values vary. The snippet assumes target hosts are reachable and support corresponding fact gathering.

Typical sequence:

~~~mermaid
flowchart TD
    A["Read inventory and select hosts for play"] --> B{"Is gather_facts enabled?"}
    B -->|"Yes"| C["Gather or load facts per gathering/cache policy"]
    B -->|"No"| D["Skip automatic fact gathering step"]
    C --> E["Run pre_tasks, roles, tasks"]
    D --> E
    E --> F["Evaluate when, Jinja2 templates, modules"]
    F --> G["Post-verify data and real host state"]
~~~

**Distinguish data sources.** Information like `inventory_hostname`, `ansible_host`, `ansible_user`, and variables in `group_vars` or `host_vars` come from inventory/configuration. They are not necessarily data gathered from the machine. Disabling `gather_facts` does not remove inventory variables.

### Recommended Fact Access Syntax

Many facts can be accessed in two ways:

~~~jinja2
{{ ansible_facts['distribution'] }}
{{ ansible_distribution }}
~~~

The first form accesses the `ansible_facts` mapping directly. The second relies on **fact injection into top-level variables**, which can be disabled via `INJECT_FACTS_AS_VARS`. To keep the data source explicit and reduce reliance on injection settings, prefer `ansible_facts['distribution']` when accessing machine information.

Fact names in `setup` module output may carry the `ansible_` prefix, such as `ansible_distribution`. Inside the playbook's `ansible_facts` mapping, standard gathered attributes are accessed using short keys such as `distribution`. Therefore, distinguish **names in gather output** from **paths in playbook variables**.

## 3. Practical Differences Between `gather_facts: true` and `false`

The two playbooks below can share the same inventory and hosts yet have different inputs.

**Play A — gathers facts automatically:**

~~~yaml
---
- name: Play with automatic fact gathering
  hosts: web
  gather_facts: true
  tasks:
    - name: Display OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
~~~

**Play B — does not gather facts automatically:**

~~~yaml
---
- name: Play skipping automatic gathering
  hosts: web
  gather_facts: false
  tasks:
    - name: Display inventory name
      ansible.builtin.debug:
        msg: "Selected host: {{ inventory_hostname }}"
~~~

Play B works without OS facts because `inventory_hostname` is a special variable available in the host context. Without facts from another source, accessing `ansible_facts['os_family']` in Play B can fail.

| Question | `gather_facts: true` | `gather_facts: false` |
|---|---|---|
| Automatic gather step at start of play? | Yes, per gathering and cache configuration | No |
| Can use `inventory_hostname`, inventory vars, `group_vars`? | Yes | Yes |
| Guaranteed `os_family` or system IP is present? | Usually yes if gathering succeeds and subset matches; **not guaranteed for every fact** | No; only present if loaded/gathered from another source |
| Can explicitly call `ansible.builtin.setup` in tasks? | Yes | Yes |
| Can use `set_fact` or `register`? | Yes | Yes |
| Reduces play startup time? | Incurs gather overhead depending on host count and config | Can be faster if tasks do not need facts |
| Guarantees data is always fresh? | Not strictly: depends on cache policy, timing, and gathering success | No |

**Disabling `gather_facts` does not mean `ansible_facts` is guaranteed to be empty.** Facts might have been gathered in a previous play of the same run, loaded from a configured cache, created by `set_fact`, or populated by specialized gathering modules. Consequently, a playbook must never infer "fresh facts" merely from `ansible_facts` existing.

Similarly, enabling `gather_facts` does not promise that **every** desired attribute was collected. Subsets, OS, access permissions, runtime dependencies, and gathering configuration all affect which keys actually appear.

## 4. Distinguishing Three Failure Modes Behind "Missing Facts"

When encountering an undefined error, determine **why** the fact is absent:

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| `ansible_facts['distribution']` undefined | Play disabled gather, facts not collected yet, or cache has no entry | Check `gather_facts` and test calling `setup` |
| Only certain facts missing | `gather_subset` limits data, fact is OS/network-dependent, or undetectable | Inspect `setup` output and host conditions |
| `setup` fails | Wrong SSH/WinRM/connection, host key, user, Python/interpreter, or permissions | Diagnose connectivity and module error message |
| Key exists yet value is `null` or empty | Fact returned, but host lacks matching data | Check both value and business conditions |
| Reading another host's fact fails | Other host not gathered, not cached, or wrong key path | Inspect `hostvars` and gathering workflow on source host |
| Data exists yet mismatches current state | Cached or gathered before system changed | Re-gather and compare with live source |

Do not handle every case with `| default('unknown')`. If a value is strictly for **diagnostic display**, a fallback is reasonable. However, if it drives **package manager choice, permissions, bind IPs, or security conditions**, returning "unknown" and letting tasks continue can mask a serious error.

### 4.1. Using Purposeful Fallbacks in Informational Output

~~~yaml
- name: Display OS when data is optional
  ansible.builtin.debug:
    msg: >-
      OS family:
      {{ (ansible_facts | default({})).get('os_family', 'not_gathered') }}
~~~

This expression supplies a fallback when the key is missing from `ansible_facts`. It is suitable only for reporting where "not gathered" is acceptable, never for choosing between Debian and RedHat package installs.

If the fact exists with a `null` value, `get('os_family', 'not_gathered')` returns `null` because the key is present. That differs from a missing key; validate types and values when needed.

### 4.2. For Mandatory Data: Fail Fast with `assert`

~~~yaml
- name: Require OS facts before deploying
  ansible.builtin.assert:
    that:
      - "'os_family' in (ansible_facts | default({}))"
      - "ansible_facts['os_family'] is string"
      - "ansible_facts['os_family'] | length > 0"
    fail_msg: "Missing valid os_family; check fact gathering before continuing"
~~~

This snippet targets hosts that support OS fact gathering. If `assert` fails, Ansible stops subsequent tasks on that host via standard error handling. In workflows requiring high certainty, separate **key existence** checks from **type/value** checks into two tasks for clearer diagnostics and to avoid indexing a key before confirming it exists:

~~~yaml
- name: Confirm os_family fact exists
  ansible.builtin.assert:
    that:
      - "'os_family' in (ansible_facts | default({}))"
    fail_msg: "Missing os_family fact"

- name: Confirm valid OS value
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Host is not in a supported OS family"
~~~

In real workflows, document supported operating systems clearly. The conditions above illustrate **failing fast** when an OS is unrecognized or unsupported; they do not imply every distribution in those two families shares identical configuration tasks.

### 4.3. Why "Skip If Fact Missing" Can Be Dangerous

~~~yaml
- name: Install package only on Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: (ansible_facts | default({})).get('os_family') == 'Debian'
~~~

The conditional evaluates to false when the fact is missing, causing the task to be **skipped** while the playbook continues as if no installation were needed. When a system requires OS detection to pick the right module, it is safer to **gather and verify** the fact first before evaluating `when`.

## 5. Explicitly Re-Gathering with `ansible.builtin.setup`

When disabling `gather_facts` to control exact gathering timing, invoke `setup` explicitly.

~~~yaml
---
- name: Gather OS facts only when needed
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather basic facts right before configuring
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Verify required fact
      ansible.builtin.assert:
        that:
          - "'os_family' in (ansible_facts | default({}))"
        fail_msg: "Failed to gather os_family"

    - name: Select matching branch
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
~~~

`gather_subset: [min]` gathers only the minimal baseline facts supported by the module; suitable when only common metadata like OS is needed. For network addresses, disks, or detailed hardware info, select appropriate subsets or gather more broadly. Never assume `default_ipv4` exists on every machine: hosts without a default route or with special networking may lack it.

Ad hoc test on a single host:

~~~bash
ansible -i inventory.ini web01.example.internal \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
~~~

In `setup` output, `filter=ansible_distribution*` filters which fact names are displayed/returned; it is not a guarantee of full gathering cost reduction. If your goal is shortening gather time, check `gather_subset` and options relevant to your Ansible version.

### Gather at Play Start or Right Before Critical Tasks?

If a role needs facts from the beginning, `gather_facts: true` is simple and readable. If only one workflow branch needs facts, or a fresh host must bootstrap Python before running `setup`, invoking `setup` at a controlled step may fit better.

For example, a minimal Linux host without Python yet: many Ansible modules, including `setup`, cannot run. Verify connectivity, choose an authorized bootstrap method (such as `ansible.builtin.raw` to install Python via the appropriate package manager), and gather facts afterward. Do not assume disabling `gather_facts` solves Python requirements for subsequent tasks.

## 6. How Do Stale Facts Happen?

Facts normally reflect **the moment they were gathered**, not a live continuous stream of system state.

Example sequence:

1. Ansible gathers the IP address fact at play start.
2. A task changes network configuration or modifies interfaces.
3. The next task still reads the IP captured in step 1.
4. The playbook writes another config using the old IP, producing broken results.

The same happens after distribution upgrades, mount changes, service starts/stops, or hardware changes. **A variable being defined says nothing about data freshness.**

Common sources of stale facts:

- **Within the same play:** the system changed after initial gathering; facts do not auto-refresh on every change.
- **Across plays:** a later play disables gathering and reuses facts collected by an earlier play.
- **Fact caching across runs:** the cache holds data from an earlier run and Ansible reuses it depending on configuration.
- **Data stored via `set_fact`:** manually assigned values may persist in context or cache, yet do not automatically recompute when source conditions change.
- **Data from other hosts:** `hostvars` may show an outdated snapshot of a host that the current play has not refreshed.

### Common Warning Signs

| Sign | What to Suspect | How to Verify |
|---|---|---|
| Template writes old IP | Network facts gathered before route/IP change | Re-gather network facts and compare against live connection |
| OS version branch mismatches after upgrade | OS facts from cache or earlier play | Re-run `setup` and check OS version directly |
| `gather_facts: false` still reads `ansible_facts['os_family']` | Facts loaded from earlier play or cache | Inspect gather history and fact cache config |
| Variable retains old value after `set_fact` | Value is a one-time snapshot or calculation | Recompute data right where needed |
| `--check` reports few changes, yet real run differs | Predictions relied on stale facts or skipped modules | Refresh info, consider check-mode limits, and post-verify |

### Refreshing Data Right Before Use

~~~yaml
- name: Refresh system facts after host-modifying task
  ansible.builtin.setup:
    gather_subset:
      - min

- name: Verify distribution after re-gathering
  ansible.builtin.assert:
    that:
      - "'distribution' in (ansible_facts | default({}))"
    fail_msg: "Could not determine new distribution"
~~~

For network facts, select an appropriate subset rather than just `min`. With major changes like changing the SSH management IP, the current SSH session itself may drop: design network changes, reconnection waits, and re-gathering **deliberately**, rather than assuming a post-change `setup` is guaranteed to connect.

## 7. Fact Caching: Boosting Performance While Managing Trust Windows

Ansible provides cache plugins to store facts on the control side. An illustrative `ansible.cfg` configuration:

~~~ini
[defaults]
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible/facts
fact_caching_timeout = 3600
~~~

This illustrates a file-based cache plugin; the path must exist and be managed with appropriate read/write permissions on the **control node**, not on each managed node. `fact_caching_timeout = 3600` sets the cache expiration in seconds according to plugin behavior.

**Cache expiration differs from data accuracy.** An IP fact can become wrong seconds after a network change even with a one-hour TTL. Conversely, a CPU fact may stay unchanged for months. Therefore, TTL must reflect each workflow's requirements and never be treated as a guarantee that cached facts are accurate until expiration.

An important distinction in gathering policy:

- In normal gathering mode, Ansible may re-run gathering at play start.
- With settings such as `gathering = smart` paired with a fact cache, Ansible may **skip re-gathering** if the cache indicates data exists; hence `gather_facts: true` does not always mean "just fetched fresh data."
- When freshness is mandatory, **explicitly invoke `ansible.builtin.setup`** or apply an appropriate cache invalidation/refresh strategy rather than relying on the `gather_facts` flag.

Example:

~~~ini
[defaults]
gathering = smart
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible/facts
fact_caching_timeout = 3600
~~~

With this setup, operators must understand when the cache is used and which workflows demand fresh data. Do not blindly wipe the entire cache in shared environments: doing so can slow down other runs or alter expected system behavior.

### Access Permissions and Sensitive Data

Facts can hold IP addresses, interface names, OS details, mount points, or hardware identifiers. Avoid logging full `ansible_facts` to public channels; cache files require strict permissions and protected storage. Ansible Vault encrypts operator-managed secrets, **not all fact cache contents automatically**.

## 8. Using Specialized Gathering Modules When Appropriate

`setup` gathers general system facts. Some decisions should rely on resource-inspection modules invoked close to the task being executed.

Example: checking whether a package is installed:

~~~yaml
---
- name: Check package on Debian machine
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather current package info
      ansible.builtin.package_facts:
        manager: auto

    - name: Verify Nginx is installed
      ansible.builtin.assert:
        that:
          - "'nginx' in ansible_facts.packages"
        fail_msg: "nginx package not found in gathered package data"
~~~

This example assumes the managed node supports a package manager and Python dependencies required by the module. `package_facts` provides a package list per package manager capabilities, well suited for inspecting current package state; its output is still a **snapshot** and can become stale if packages change afterward.

To inspect service status on a systemd machine:

~~~yaml
- name: Gather current service info
  ansible.builtin.service_facts:

- name: Verify Nginx is running
  ansible.builtin.assert:
    that:
      - "'nginx.service' in ansible_facts.services"
      - "ansible_facts.services['nginx.service']['state'] == 'running'"
    fail_msg: "Nginx not detected in running state"
~~~

Service names depend on the platform and service manager. The example uses systemd naming and applies only when `nginx.service` is the actual unit name. On other systems, key names and values may differ; inspect `service_facts` output before writing conditionals.

To verify an application is actually serving requests properly, package/service status alone is **not enough**. Use modules like `ansible.builtin.uri` to check endpoints or run appropriate application behavior tests; results reflect the check moment and do not replace continuous monitoring.

## 9. Other Hosts' Facts via `hostvars`: Common Pitfalls

In multi-host architectures, one host may need data from another machine—for example, an app server needing a DB's address. `hostvars['db01.example.internal']` accesses known variables of the DB host. However, when `gather_facts` runs only on web hosts, **dynamic facts for the DB may not exist yet**.

Example check before use:

~~~yaml
- name: Check DB exists in inventory
  ansible.builtin.assert:
    that:
      - "'db01.example.internal' in hostvars"
    fail_msg: "DB host missing from inventory"
~~~

If you only need the DB's management IP, store the address in inventory (e.g., `db_service_host`) or a reliable service-discovery source instead of forcing web hosts to depend on previously gathered DB network facts. When you genuinely need the DB's live facts, provide an **explicit gather phase on the DB** or a caching policy verified for freshness.

Two-play example:

~~~yaml
---
- name: Gather DB info before using on web
  hosts: db
  gather_facts: true
  tasks: []

- name: Use gathered info in same run
  hosts: web
  gather_facts: false
  tasks:
    - name: Ensure DB facts exist
      ansible.builtin.assert:
        that:
          - "'db01.example.internal' in hostvars"
          - "'distribution' in (hostvars['db01.example.internal'].ansible_facts | default({}))"
        fail_msg: "Missing distribution fact for db01; gather DB first"
~~~

This assumes the inventory has a `db` group containing `db01.example.internal` and the first play selected, connected to, and successfully gathered from that host. Running `--limit web` on the whole playbook may **exclude** the DB play; in that case, do not rely on DB gathering happening. That is why you should check `--list-hosts` for each play before deploying.

## 10. When Should You Disable `gather_facts`?

Disabling gathering helps when a play **does not need automatic facts** or explicitly controls gathering timing. Example play that only checks inventory host names:

~~~yaml
---
- name: Display selected hosts
  hosts: web
  gather_facts: false
  tasks:
    - name: Report inventory hostname
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
~~~

You do not need SSH or `setup` to know a host's name from inventory. Skipping gathering saves time when targeting many machines, especially for simple tasks requiring no system info.

However, for roles with OS conditionals, templates relying on NICs, or tasks checking disk space:

1. **Enable gather** on the play when facts are a frequent, primary input.
2. **Or** disable automatic gather and invoke `setup`/specialized modules right where needed.
3. Verify **required keys**, **expected types**, and **adequate freshness** before making critical decisions.

Never disable gathering merely to shorten logs and then scatter `default('unknown')` throughout roles. That can silently skip tasks and hide inconsistent configurations.

### Selection Checklist

| Case | Recommendation |
|---|---|
| Running tasks driven solely by inventory and declared variables | Can use `gather_facts: false` |
| Choosing package modules by OS across many tasks | Use `gather_facts: true` or gather explicitly at workflow start |
| New machine without Python yet | Skip initial gather, perform controlled bootstrap, call `setup` once ready |
| Facts may change during the same play | Re-gather right before critical decisions |
| Using fact cache for speed | Set TTL and freshness check rules; define when refresh is required |
| Need current package/service state right now | Use `package_facts`/`service_facts` and validate values |
| Using another host's facts | Ensure that host is gathered within execution scope or use a trusted data source |

## 11. Operational Workflow and Troubleshooting

A practical workflow for a web host group:

1. **Verify inventory and scope:** use `ansible-inventory --graph` and `ansible-playbook ... --list-hosts` to confirm exactly which hosts are targeted.
2. **Test connectivity:** use `ansible.builtin.ping` on hosts with Python or suitable diagnostics for minimal hosts; resolve SSH host keys and permissions first.
3. **Identify required facts:** list variables like `os_family`, `distribution`, or network details that roles actually need.
4. **Gather or refresh:** enable `gather_facts` if appropriate; call `setup` with a suitable `gather_subset` when fresh data is required.
5. **Fail fast when mandatory data is missing:** use `assert` with clear messages identifying the missing host/fact, avoiding skipping essential steps.
6. **Execute safely:** test with `--check --diff` if modules support it, run on a canary host first, then expand.
7. **Post-verify:** inspect `PLAY RECAP` and check packages, services, endpoints/application output; never rely solely on `failed=0`.

Reference commands:

~~~bash
# View groups and hosts from inventory
ansible-inventory -i inventory.ini --graph

# Preview hosts selected for a playbook (without running tasks)
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal --list-hosts

# Re-gather specific OS info on an authorized host
ansible -i inventory.ini web01.example.internal \
  -m ansible.builtin.setup -a 'filter=ansible_distribution*'

# Run on a narrow scope after validating inputs
ansible-playbook -i inventory.ini deploy.yml \
  --limit web01.example.internal --check --diff
~~~

These illustrative commands assume `inventory.ini` and `deploy.yml` created by the learner in an authorized environment. `--check` provides projected evaluation and is not guaranteed to simulate all modules; nor does it replace verifying fresh facts and checking state after a real run.

### Mistakes to Avoid

- Treating `ansible_facts is defined` as proof that all facts were gathered: the mapping may exist while missing needed keys.
- Using `default('Debian')` for `os_family` before gathering: can pick the wrong package manager and hide root errors.
- Assuming `gather_facts: false` erases existing facts: data from cache or earlier plays may still be present.
- Assuming `gather_facts: true` always yields the **latest** data: caching policies and host change timing still matter.
- Using `hostvars` to read DB facts when the DB was outside the gathered host set.
- Printing full facts/caches/verbose logs to public channels to debug a single missing key.
- Looking at `failed=0` in `PLAY RECAP` and concluding a service is healthy when critical tasks were skipped due to missing facts.

## 12. Scenario Questions and Exercises

### Scenario A — Gathering Disabled, Inventory Still Available

Playbook:

~~~yaml
---
- hosts: web
  gather_facts: false
  tasks:
    - ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
    - ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
~~~

**Question:** Why can the first task succeed while the second may fail? Is the second task guaranteed to fail in every case?

**Hint:** `inventory_hostname` is created from the inventory context. `distribution` requires facts; the second task can fail if ungathered and uncached, yet may succeed if reading data already populated by an earlier play or cache. Reading it successfully does not prove the data is fresh.

### Scenario B — Default Masking a Critical Error

~~~yaml
- name: Choose package manager
  ansible.builtin.debug:
    msg: "{{ ansible_facts['os_family'] | default('Debian') }}"
~~~

**Question:** If the actual host belongs to the RedHat family yet `os_family` is missing, why is this dangerous?

**Hint:** The expression prints `Debian` without basis; if used to install packages, the playbook picks the wrong module. Gather `os_family`, verify the key, and reject unsupported operating systems instead of guessing.

### Scenario C — Stale IP Data

A playbook gathers facts at play start, changes network routes, and then uses `ansible_facts['default_ipv4']['address']` to write configuration. Why can the result be wrong even though Ansible raises no undefined error? What should be done before using the address?

**Hint:** The fact is a snapshot taken prior to the network change; afterward, ensure connectivity, re-gather network facts, and verify routes/addresses as needed. Some hosts may lack a default IPv4 altogether.

### Scenario D — Cache and `gathering = smart`

The fact cache is within TTL, and a host just underwent an OS version upgrade. A playbook has `gather_facts: true`. Can you be confident the new `distribution_version` was fetched from the host in this run?

**Hint:** No. When gathering policy uses the cache, facts may be served from cache. Understand cache/gathering settings or explicitly run `setup` to obtain fresh data before critical decisions.

### Scenario E — DB Facts Outside `--limit`

A playbook has a first play gathering on `db`, and a second play running on `web` that reads `hostvars['db01'].ansible_facts`. If an operator runs with `--limit web`, what happens?

**Hint:** The `db` play is excluded, so DB gathering is not guaranteed to occur. Tasks reading DB facts may fail or read stale cached data. Verify targeted hosts for each play, design a reliable DB endpoint source, or gather DB within authorized scope.

### Quick Self-Check

1. Distinguish `inventory_hostname` and `ansible_facts['distribution']` by data source.
2. Why is `ansible_facts is defined` insufficient to verify a mandatory fact?
3. What is the difference between "fact is undefined" and "fact is defined yet stale"?
4. Does `gather_facts: false` prevent calling `ansible.builtin.setup` in a later task?
5. When should you use `package_facts` or `service_facts` instead of trusting the initial play gather?
6. Does a 3600-second cache TTL guarantee cached IP info stays accurate for 3600 seconds?

**Suggested answers:** (1) Inventory name comes from selected hosts; distribution is gathered from the system. (2) The mapping can exist while lacking a specific key. (3) Missing means no data to use; stale means data exists but is no longer accurate. (4) No; `setup` can still run explicitly. (5) When needing current package/service state right before a decision. (6) No, the machine can change immediately after gathering.

**Operational takeaway:** Never treat the presence of `ansible_facts` as proof that facts are **complete** or **fresh**. Identify mandatory facts, gather at the right time, validate keys and values before branching, and post-verify system state on the exact selected hosts.
