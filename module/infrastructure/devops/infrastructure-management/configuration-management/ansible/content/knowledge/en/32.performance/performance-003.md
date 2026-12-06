# Optimizing SSH Multiplexing and Evaluating Pipelining

## 1. Why Can a Multi-Task Playbook Run Slowly?

Ansible typically executes many tasks across multiple machines over SSH connections. A short task like checking a file might take only a few milliseconds on the host, yet total playbook runtime also includes SSH authentication, channel setup, sending module code, starting Python remotely, and returning results to the controller. When managing dozens or hundreds of hosts, this repeated overhead can become a bottleneck.

Two mechanisms commonly discussed for optimization are **SSH multiplexing** and **Ansible pipelining**. They address different kinds of overhead:

- **SSH multiplexing:** reuses an already-authenticated SSH connection, opening new sessions/channels over it instead of repeating the full handshake and authentication for every command.
- **Ansible pipelining:** reduces remote module file-transfer steps and extra connection setup when running supported modules by feeding module code directly over the execution channel instead of first copying a module file onto the remote host.

Importantly, **OpenSSH multiplexing is already enabled by default in the `ansible.builtin.ssh` plugin** in current `ansible-core` versions: `ControlMaster=auto` and `ControlPersist=60s`. Pipelining is usually **disabled by default** because it can conflict with certain privilege escalation policies such as `sudo requiretty`. Therefore, rather than claiming "enabling multiplexing always makes things faster," this lesson verifies your effective configuration and then **measures all three options in a controlled manner**.

By the end of this lesson, you will be able to:

1. Explain the difference between SSH connection reuse and how Ansible transfers/launches modules.
2. Inspect `ssh_args`, `control_path_dir`, `pipelining`, `forks`, and effective configuration sources.
3. Build a repeatable benchmark inventory and playbook on **authorized Linux lab hosts**.
4. Compare execution times, assess variance, and distinguish **cold connection** from **warm connection** results.
5. Enable pipelining per host group after verifying `become`, `sudo` permissions, and security requirements.
6. Recognize cases where these optimizations have no effect or even increase errors at scale.

> **Scope:** Examples focus on Linux/Unix hosts with Python, OpenSSH, and the `ansible.builtin.ssh` connection plugin. They do not apply identically to Windows WinRM/PSRP, network devices using `network_cli`/`httpapi`, or other connection plugins. IPs in documentation ranges are placeholders only; no live hosts are provided in this lesson.

## 2. Cost Model of an Ansible Task

A task may involve the following steps:

```mermaid
flowchart TD
    A[Controller receives play + inventory] --> B[Prepare SSH transport]
    B --> C{Reusable SSH master exists?}
    C -->|No| D[TCP / SSH handshake / auth]
    C -->|Yes| E[Open session via master]
    D --> E
    E --> F{Pipelining supported and enabled?}
    F -->|No| G[Transfer/stage module remotely when needed]
    F -->|Yes| H[Send module over execution channel when applicable]
    G --> I[Execute module on host]
    H --> I
    I --> J[Read result and proceed to next task]
```

This is a conceptual diagram: action plugins, `raw`, `copy`, `template`, `fetch`, async, and different connection plugins follow different execution paths; **not every task copies a Python file**.

You can think of total time as:

```text
Total time ≈ controller overhead + SSH overhead
           + module transfer/startup overhead
           + actual processing time on host
           + cross-host waiting and scheduling time
```

Multiplexing mainly reduces **repeated SSH connection overhead**; pipelining mainly reduces **module execution staging overhead**. Neither makes package installation, database restarts, or large Internet transfers inherently faster. If 95% of runtime is spent inside long-running tasks, relative savings may be tiny.

## 3. SSH Multiplexing: `ControlMaster`, `ControlPersist`, and `ControlPath`

### 3.1. Connection Reuse Mechanism

OpenSSH allows one SSH process to establish a **master connection**, and subsequent SSH processes use a local **Unix-domain control socket** on the controller to open new sessions over the already-authenticated connection. Key parameters:

| SSH Option | Meaning | Operational Impact |
|---|---|---|
| `ControlMaster=auto` | Reuses an existing master or starts a new one when appropriate | Reduces handshakes for sequential sessions to the same destination |
| `ControlPersist=60s` | Keeps the master alive after the client session ends for the configured duration | Helps when follow-up tasks reconnect shortly afterward |
| `ControlPath` | Local control socket path | Filesystem permissions and path length affect security and functionality |
| Ansible's `control_path_dir` | Directory storing sockets created by Ansible | Defaults to `~/.ansible/cp` for `ansible.builtin.ssh` |
| OpenSSH `-C` | Enables SSH data compression | Can save bandwidth at CPU cost; keep constant during benchmarks |

Per the `ansible.builtin.ssh` plugin documentation, the default `ssh_args` setting is:

```ini
[ssh_connection]
ssh_args = -C -o ControlMaster=auto -o ControlPersist=60s
```

**Do not blindly copy this setting into every project and treat it as a new optimization.** First check whether Ansible is already using the default or if your environment overrides it. Custom configuration is only worthwhile if driven by measured data or needed to standardize behavior across runners.

### 3.2. `ControlPath` and Socket Directory

In current Ansible versions, when `control_path` is unset, the plugin automatically generates a **hash-based** socket filename; this avoids errors caused by Unix socket paths being too long. The default directory is `~/.ansible/cp`.

Example specifying a private location if a runner has custom directory policies:

```ini
# ansible.cfg — pick a socket directory owned exclusively by the user/runner
[ssh_connection]
control_path_dir = ~/.ansible/cp
```

**Do not** place sockets under a shared multi-user directory such as `/tmp/shared-ssh` or a world-writable repository directory. A Unix control socket can allow processes with access to the socket to **open additional sessions over an already-authenticated SSH connection**. Restrict directory permissions, runner accounts, and socket lifetimes.

Additionally, if `ssh_args` includes `-o ControlPath=...`, that option can **override** Ansible's `control_path` setting. When configuring a custom path, keep it short and unique per user/host/port; using Ansible's default hashed path is usually safer than assembling names manually.

### 3.3. What Is Actually Reused?

Multiplexing reuses a **connection to the same target host matching the identity/endpoint**. It does not turn a master connected to `web-01` into a connection to `web-02`, nor does it share one TCP connection across 200 hosts. When a playbook runs many sequential tasks on each host, the benefit is typically clearer than in a playbook running only a single task per host.

Setting `ControlPersist` too high is not automatically better either: the master can linger after a job finishes, consuming resources and extending the window during which an authenticated connection remains reusable. On shared CI runners, prevent unintended **cross-job socket reuse** by using isolated users/workspaces, dedicated socket paths if needed, and safe cleanup policies.

## 4. Pipelining: Reducing Steps to Execute Modules

Normally, certain Ansible modules are copied/staged onto the remote host before running. When **pipelining** is available, Ansible can send the module over stdin of the SSH execution channel, cutting down module file transfers and associated round-trips.

```ini
# ansible.cfg — example enabled deliberately after testing
[ssh_connection]
pipelining = True
```

Or configured globally via:

```ini
[defaults]
pipelining = True
```

The SSH plugin also supports `[connection] pipelining`. Pick **one primary place** to declare it to avoid overlapping settings that are hard to audit. Inventory variables such as `ansible_ssh_pipelining` or `ansible_pipelining` can override config values depending on precedence; when debugging, check the **effective value per host** rather than only reading a single config line.

| Scenario | Likely to Benefit from Pipelining? | Explanation |
|---|---|---|
| Many `ansible.builtin.ping`, `command`, `setup` tasks using Python over SSH | Yes, environment-dependent | Reduces module staging/transfer steps when supported by the plugin |
| Hundreds of short tasks over high-latency links | Usually worth measuring | Overhead per module invocation repeats many times |
| `copy`/`template` tasks sending file payloads | Limited benefit per task | **Actual file payloads still must be transferred**; pipelining does not remove transfers |
| `raw` executing SSH commands directly | Does not use Python module staging | Do not expect the same speedup as standard modules |
| `apt` waiting on package updates or slow service restarts | Likely negligible | Actual remote execution dominates runtime |
| `ansible_connection: local` | Not an SSH multiplexing scenario | No OpenSSH connection to a managed host |

**Warning regarding `ANSIBLE_KEEP_REMOTE_FILES`:** Ansible documents that if keeping remote module files is enabled, pipelining **is disabled**. This option is helpful when debugging module code in specific cases, but must not be left enabled during benchmarks or kept on production hosts unnecessarily.

### 4.1. `sudo` Permissions and `requiretty`

Pipelining can conflict with privilege escalation. One case explicitly noted in Ansible documentation is the `sudoers` policy **`Defaults requiretty`**, which requires a TTY for certain sudo commands. When Ansible pipes module execution over stdin, requiring a TTY can block the task from running.

If a playbook runs with `become: true`, verify **on an authorized lab host** whether the automation account has a compatible `sudo` policy. Example of **one policy line that might be considered** in sudoers after security team approval:

```text
# Example for a specific lab account; DO NOT apply blindly system-wide
Defaults:ansible_lab !requiretty
```

This is not a directive to bypass authentication controls or grant sudo privileges. Administrators must evaluate effective policies/overrides and edit via `visudo` or an approved sudoers management workflow; **never disable `requiretty` globally just for speed**. Sudo permissions must still follow least privilege, authentication, and auditing rules.

Beyond `requiretty`, inspect temp directory read/write permissions, differences between the remote user and become user, Python environments on managed nodes, and specialized modules/plugins. If `become` tasks fail, enable pipelining **only on verified host groups** or disable it again to diagnose, rather than ignoring permission errors.

## 5. Designing a Controlled Performance Measurement Lab

Assume **two Linux lab machines** with OpenSSH, Ansible-compatible Python, and an automation user with an authorized SSH key. The IPs below come from the `192.0.2.0/24` documentation range and are not directly reachable targets.

```text
ansible-ssh-bench/
├── ansible.cfg
├── inventories/
│   └── lab/
│       └── hosts.yml
└── playbooks/
    ├── bench.yml
    └── become-check.yml
```

Inventory defining hosts and connection plugin:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    bench:
      hosts:
        lab-ssh-01:
          ansible_host: 192.0.2.21
        lab-ssh-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: ansible_lab
```

`ansible_lab` is an illustrative username and must be replaced with a real account; connections use an authorized SSH key/agent with **host key verification enabled**. Never store plaintext passwords or private keys in inventory files. If an account requires password authentication, use Ansible Vault/a secret manager and a controller-compatible approach; the benchmark example uses keys to avoid prompt delays.

### 5.1. Baseline `ansible.cfg`

```ini
# ansible.cfg — explicit baseline enabling fair comparison
[defaults]
forks = 2
host_key_checking = True

[ssh_connection]
ssh_args = -C -o ControlMaster=auto -o ControlPersist=60s
control_path_dir = ~/.ansible/cp
pipelining = False
```

`forks = 2` is set because the lab has exactly two hosts, keeping both active concurrently without varying worker count across comparisons. This is a **benchmarking choice**, not a universal production optimum. Do not vary `forks`, `strategy`, `serial`, gathering, callbacks, or host count across the three test variants, or you will not know which mechanism caused the difference.

From the repo root, verify inputs before running:

```bash
ansible --version
ansible-config dump --only-changed
ansible-doc -t connection ansible.builtin.ssh
ansible-inventory -i inventories/lab/hosts.yml --graph
```

`ansible-config dump --only-changed` shows settings differing from defaults. To inspect defaults, use `ansible-config dump` or `ansible-config list`, paired with `ansible --version` to confirm the installed release. Keep in mind that **inventory variables** can take precedence over config files; controller-level config commands do not display all per-host effective variables.

## 6. Benchmark Playbook: Many Identical Short Commands

To measure **SSH and module overhead** specifically, do not benchmark with large package downloads or database setups. The sample below invokes `ansible.builtin.ping` 30 times per host. Ansible's `ping` module **is not an ICMP ping**: it connects and runs a Python check module on the target host, making it suitable for observing module-call overhead over SSH.

```yaml
# playbooks/bench.yml
---
- name: Measure module execution overhead over SSH on Linux lab
  hosts: bench
  gather_facts: false
  become: false

  tasks:
    - name: Invoke short module repeatedly to measure connection overhead
      ansible.builtin.ping:
      loop: "{{ range(1, 31) | list }}"
      loop_control:
        label: "Iteration {{ item }}"
```

The loop merely multiplies module invocations; **this is not an application throughput test** and touches no config files or services. Controller output formatting, loop processing, and task scheduling time are also included, so results cannot be used to claim exactly how many milliseconds came solely from SSH.

Before benchmarking, verify hosts and syntax:

```bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/bench.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml playbooks/bench.yml --syntax-check

# Verify basic connectivity to each authorized lab host
ansible -i inventories/lab/hosts.yml bench -m ansible.builtin.ping
```

If you cannot connect to the lab hosts yet, **you do not have valid measurement data**. Never run on localhost/simulated CI and extrapolate those numbers to real-latency SSH over a network.

## 7. A/B/C Comparison: Isolating Multiplexing vs. Pipelining

To see each mechanism's effect clearly, compare three configurations. Across all three groups, keep `-C`, inventory, playbook, `forks`, Ansible version, hosts, and network conditions identical.

| Variant | SSH Multiplexing | Pipelining | Purpose |
|---|---|---|---|
| **A** | Off | Off | Measure baseline **without connection reuse** |
| **B** | On (`ControlMaster=auto`, `ControlPersist=60s`) | Off | Isolate multiplexing benefit |
| **C** | On (same as B) | On | Measure incremental pipelining benefit on top of multiplexing |

On Linux/macOS with a GNU or BSD shell, you can override values **for a single run** using environment variables. The shell examples below use `/usr/bin/time -p`; check your controller's `time` binary path if located elsewhere.

```bash
# A: no multiplexing, no pipelining
ANSIBLE_SSH_ARGS='-C -o ControlMaster=no -o ControlPersist=no' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2

# B: multiplexing per ssh plugin default, pipelining off
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2

# C: multiplexing on and pipelining on
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=true \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2
```

`ANSIBLE_SSH_ARGS` **replaces `ssh_args`** rather than appending to `ssh_args` in `ansible.cfg`. That is why the examples preserve `-C` uniformly across A/B/C to avoid confounding variables. In projects using `ProxyJump`, custom ports, identity files, or custom SSH policies, keep **those parameters identical** across all three variants; never change hostnames, connection users, or SSH keys mid-measurement.

`ANSIBLE_SSH_PIPELINING` is an SSH connection plugin setting, yet if `ansible_ssh_pipelining` is declared in inventory, that variable can override the environment variable. Ensure your lab has **no unexpected overrides**, and use `-vvv` in a separate verification run to inspect how Ansible invokes SSH.

### 7.1. Distinguishing Cold Runs from Warm Runs

`ControlPersist=60s` can keep a master connection alive across runs. If you run B and immediately run C, C may benefit from an **already-warm connection**. Running C before B reverses that bias. Accurate measurement requires separating:

- **Cold run:** no existing SSH master from a previous run. Use a **dedicated `control_path_dir` per measurement run** with mode `0700`, or wait for the prior master to actually exit; never delete active sockets belonging to other jobs.
- **Warm run:** intentionally executed while the master is still alive to measure reuse across closely spaced sessions; label it clearly as warm.

To give each run its own control path, create a private directory under the lab user's home and set `ANSIBLE_SSH_CONTROL_PATH_DIR` for **both B and C**, without reusing it between cold runs. Illustrative example:

```bash
# Use a distinct name per cold run (replace 01 with the run ID)
mkdir -m 700 -p "$HOME/.ansible/cp-bench-01"

ANSIBLE_SSH_CONTROL_PATH_DIR="$HOME/.ansible/cp-bench-01" \
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2
```

This is an **illustrative cold B run**, not an automated benchmark aggregation script. The directory must sit on a filesystem supporting Unix sockets, have private permissions, and stay short enough in path length. When cleaning up, remove only sockets/directories belonging to this lab after the master exits; **never wipe `~/.ansible/cp` globally on a controller running other jobs**.

### 7.2. Sampling and Comparing Properly

Never draw conclusions from a single measurement. Repeat each configuration several times—e.g., 5–10 runs—marking cold vs. warm, alternating order across rounds, and recording network conditions. Use the **median** or percentiles rather than picking a single fastest time.

| Run | Variant | Cold/Warm | `real` (s) | `user` (s) | `sys` (s) | Hosts | Errors |
|---|---|---|---|---|---|---|---|
| 1 | A | Cold | (fill after run) | ... | ... | 2 | 0 |
| 2 | B | Cold | (fill after run) | ... | ... | 2 | 0 |
| 3 | C | Cold | (fill after run) | ... | ... | 2 | 0 |
| 4 | B | Warm | (fill after run) | ... | ... | 2 | 0 |
| 5 | C | Warm | (fill after run) | ... | ... | 2 | 0 |

Values in the table are **intentionally blank**, as no live lab or benchmark run is executed in this lesson. Given median durations for A, B, and C, you can calculate:

```text
Relative gain of B over A (%)        = 100 × (T_A - T_B) / T_A
Incremental gain of C over B (%)     = 100 × (T_B - T_C) / T_B
Overall speedup A → C (multiplier)   = T_A / T_C
```

If `T_C` is close to `T_B` within run-to-run variance, pipelining either adds little benefit for that workload or is not actually taking effect. If `T_B` is clearly faster yet C shows no difference from B, do not immediately assume pipelining is broken: inspect module transfer counts, task types, and logs, then test a different workload.

## 8. Verifying Whether Ansible Is Using Multiplexing/Pipelining

### 8.1. Checking Config Sources

```bash
# Run from repo root to verify active config file and installed version
ansible --version
ansible-config dump --only-changed

# Inspect setting names and defaults for the controller's installed version
ansible-config list
ansible-doc -t connection ansible.builtin.ssh
```

`ansible --version` usually reports the path of the active `ansible.cfg`. If it differs from expectations, check `ANSIBLE_CONFIG`, the current working directory, and CI environment variables. For security, Ansible avoids automatically loading `ansible.cfg` from world-writable directories; do not bypass this protection by placing configs in untrusted workspaces.

### 8.2. Enabling Verbose Logging in the Lab

```bash
# Use verbose mode only in the lab with inputs containing no secrets
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --limit lab-ssh-01 -vvv
```

With the OpenSSH connection plugin, verbose logs can reveal SSH options like `ControlMaster`, `ControlPersist`, `ControlPath`, and session creation details. Compare the command/transfer sequence when toggling pipelining to see whether SSH/SFTP steps decrease. Still, **do not rely on matching a single exact log string**: verbose output formats and module execution internals evolve across `ansible-core` releases.

Never use `-vvv` by default in production or CI handling secrets: task results, parameters, and paths can be sensitive. `no_log: true` reduces exposure for sensitive tasks, though it does not replace log access controls and controller hardening.

### 8.3. Attributing SSH Overhead Only with Sufficient Data

A simple benchmark cannot cleanly separate:

- TCP/SSH network latency.
- SSH authentication time.
- Ansible module argument templating, callback/output, and orchestration time.
- Python startup and execution time on the host.
- `sudo` time or remote I/O waits.

To make production optimization decisions, also compare **real playbooks** with representative workloads, not just repeated `ping` calls. You can measure per-task timing with a callback like `ansible.posix.profile_tasks` **if the collection is installed and configured properly**, without assuming it ships inside `ansible-core`. Measurement results must include context: host count, `forks`, ratio of short vs. long tasks, network path, EE/controller specs, and SSH master state.

## 9. Enabling Pipelining Per Host Group Instead of Globally

Once Linux hosts are verified as compatible, you can enable pipelining via **inventory variables** on a selected group instead of enabling it across the entire controller:

```yaml
# inventories/lab/group_vars/pipeline_ready.yml
---
ansible_ssh_pipelining: true
```

In a YAML inventory, the `pipeline_ready` group must be defined and contain hosts **already verified against policy**, for example:

```yaml
# Example expanded lab inventory; use instead of hosts.yml when practicing groups
---
all:
  children:
    pipeline_ready:
      hosts:
        lab-ssh-01:
          ansible_host: 192.0.2.21
    pipeline_pending:
      hosts:
        lab-ssh-02:
          ansible_host: 192.0.2.22
  vars:
    ansible_connection: ansible.builtin.ssh
    ansible_user: ansible_lab
```

`group_vars/pipeline_ready.yml` must sit **next to the inventory source** (`inventories/lab/group_vars/`) or in a valid group_vars location Ansible loads. If `ansible_ssh_pipelining` is also set in `host_vars` or `-e`, precedence may differ. Do not try to force `ANSIBLE_SSH_PIPELINING=true` in the environment while overlooking inventory variables overriding it.

For production, manage this change in Git, require peer review, and test `become`, filesystems, and critical modules. Keep newly added hosts outside `pipeline_ready` until they pass validation.

## 10. Testing `become` and `sudo` Before Broad Rollout

A small check on a Linux lab host with pre-authorized sudo privileges:

```yaml
# playbooks/become-check.yml
---
- name: Verify SSH connectivity and become privileges in the lab
  hosts: bench
  gather_facts: false

  tasks:
    - name: Confirm Ansible runs as the login user
      ansible.builtin.command: id -un
      changed_when: false
      register: login_identity

    - name: Confirm sudo privileges per granted policy
      ansible.builtin.command: id -u
      become: true
      changed_when: false
      register: become_uid

    - name: Assert check results without exposing secrets
      ansible.builtin.assert:
        that:
          - login_identity.stdout | length > 0
          - become_uid.stdout == '0'
        fail_msg: 'Missing expected lab sudo root privilege'
```

This is a **lab test requiring an account already authorized to become root**, not a recommendation to grant root everywhere in automation. If your organization uses `sudo` to another service account instead of root, adjust the assertion accordingly. Protect `become_password` via Vault/credential injection if needed—never put it in plaintext YAML or shell arguments.

Run the check first with pipelining disabled, then enabled on **one authorized host** to inspect behavior:

```bash
# Use a lab account with valid sudo permissions
ANSIBLE_SSH_PIPELINING=false \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/become-check.yml --limit lab-ssh-01

# After verifying sudoers/requiretty and account permissions
ANSIBLE_SSH_PIPELINING=true \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/become-check.yml --limit lab-ssh-01
```

If `pipelining=true` fails while `false` succeeds, check `sudo` logs, `requiretty` policy, TTY permissions, the `become` plugin, Python setup, and inventory overrides. Do not respond by blindly raising SSH timeouts or disabling host key checks. **Do not automatically edit `/etc/sudoers` in tests**; any policy change must be reviewed, approved, and tested separately.

## 11. When NOT to Enable or Optimize This Way

| Situation | Risk | Appropriate Approach |
|---|---|---|
| Hosts enforce `sudo requiretty` by policy | Pipelining may conflict and fail `become` tasks | Keep pipelining off or review policy with security; never loosen permissions unilaterally |
| Controller uses `paramiko` or another connection plugin | OpenSSH `ControlMaster` options may not apply | Check actual plugin docs; never blindly copy `ssh_args` |
| Windows hosts using WinRM/PSRP | Does not use the OpenSSH plugin pattern | Optimize Windows connectivity per WinRM/PSRP docs |
| Network devices using `network_cli`/`httpapi` | Uses different persistent connection mechanisms | Measure and tune `persistent_*`/timeouts per plugin |
| Remote tasks spend most time downloading/installing packages | Actual processing dominates runtime | Optimize caches, package repos, facts, and task dependencies first |
| Running too many concurrent forks | Controller/SSH server overload, `MaxSessions` or FD exhaustion | Tune `forks`, `serial`, SSHD, and infra limits from measurements |
| `keep_remote_files` is enabled | Disables pipelining and may leave temp modules behind | Keep files only deliberately for debugging, then turn off |
| Control sockets placed in a shared directory | Risk of unauthorized access or hijacking authenticated sessions | Move to a private dir, enforce permissions, isolate runners |
| SSH via jump host/`ProxyCommand` | Adds transport latency/complexity; can skew results | Keep SSH args identical across A/B/C; never drop security checks |

### 11.1. Never Disable Host Key Checking Just for Faster Benchmarks

The first SSH connection to a new host may take time for host key handling, yet **never** set `ANSIBLE_HOST_KEY_CHECKING=False` or `StrictHostKeyChecking=no` to shave benchmark overhead. Pre-populate a trusted `known_hosts` through your key-management workflow and keep **the same trust store state** across runs. Connecting to the wrong host outweighs any few-second speedup.

### 11.2. Be Careful with SSH Compression and Port Forwarding

Current SSH plugin documentation notes that combining `LocalForward`/`-L` with the default `-C` flag can create insecure configurations. If a project uses port forwarding, conduct an SSH security review and consider omitting `-C` per guidance; **do not copy `-C` from benchmark examples onto every SSH tunnel**. For a fair A/B/C comparison, all variants must share the exact same compression/forwarding policy.

## 12. Holistic Optimization: Do Not Confuse Every Bottleneck with SSH

In real projects, playbook runtime is shaped by many other design choices:

| Measure | When Helpful | What Must Be Checked |
|---|---|---|
| `gather_facts: false` when facts are unused | Playbook needs no OS/host facts | Where are `ansible_facts` or magic vars still referenced? |
| `forks` sized to controller/hosts | Many independent hosts, relatively short tasks | SSH server overload, CPU, RAM, network, and rate limits |
| Sensible `serial` | Rolling deployment needing service safety | Smaller batches may increase total time while cutting downtime risk |
| Avoid duplicate tasks and unnecessary nested loops | Many small repeated round-trips | Can a dedicated list-capable module or local preprocessing consolidate them? |
| Proper use of roles and handlers | Consistent multi-host config, conditional restarts | Idempotency; handlers not triggered needlessly |
| Fact caching when justified | Same facts reused across multiple playbooks | TTL, freshness, sensitive data, and invalidation |
| Pipelining on verified hosts | Workloads with many short SSH modules | `become` policy, module types, host/connection plugins |
| SSH multiplexing and tuned `ControlPersist` | Sequential SSH sessions to the same host | Private socket perms, cold/warm runs, master lifecycle |

**Faster does not mean better** if the trade-off is overloading under-resourced hosts, exceeding database limits, or skipping health checks. For application deployments or critical multi-host changes, `serial: 1` with health verification may be the right choice even though wall-clock time increases.

## 13. Decision Workflow for Moving Optimizations to Production

```mermaid
flowchart TD
    A[Measure baseline of playbook and real host set] --> B[Inspect SSH plugin and effective config values]
    B --> C{Multiplexing already enabled?}
    C -->|No| D[Test ControlMaster/ControlPersist in lab]
    C -->|Yes| E[Measure with and without pipelining]
    D --> E
    E --> F[Verify become/sudo, policies, and modules]
    F --> G{Reliable speedup with zero new errors?}
    G -->|No| H[Keep prior config; investigate other bottlenecks]
    G -->|Yes| I[Enable for verified host group]
    I --> J[Roll out in batches; watch errors and timing]
    J --> K[Post-check and keep rollback path ready]
```

Follow this sequence:

1. **Record baseline:** same Ansible version, host count, `forks`, inventories, credentials, and playbook; record median wall time and error rate.
2. **Confirm current config:** since `ControlMaster=auto` is often already enabled, you may not need to change multiplexing; measure to verify.
3. **Lab benchmark:** A/B/C, separating cold/warm runs and verifying whether tasks actually use pipelining.
4. **Verify permissions and correctness:** especially `become`, `sudo`, file-transfer modules, tasks using secrets, and callbacks/logs.
5. **Canary in a small staging group:** confirm no connection resets, socket permission issues, sudo errors, or file descriptor pressure.
6. **Controlled rollout:** roll out by OS/SSH server/role, keeping a quick rollback path to `pipelining: false` or prior `ssh_args`.
7. **Re-evaluate periodically:** performance can shift after updates to OpenSSH, `ansible-core`, EE images, runners, or organizational SSH policies.

## 14. Common Troubleshooting

| Symptom | Likely Cause | How to Check and Fix |
|---|---|---|
| Enabling `ControlMaster` does not cut runtime | Plugin already enabled it by default, workload has only one task/host, or SSH handshake is negligible | Inspect effective `ssh_args`, run A/B comparison, profile actual tasks |
| `Control socket connect ... No such file` | Master expired, stale path, or socket dir missing | Let Ansible recreate the socket; verify `control_path_dir` and dir permissions |
| `ControlPath too long` or Unix socket error | Socket path exceeds OS limit | Use Ansible's default hash naming and keep directory path short in private home |
| `Permission denied` accessing socket | Wrong socket/dir owner/mode or shared across users | Isolate runners/users, fix ownership/mode; never use world-writable dirs |
| `mux_client_request_session` / `Broken pipe` | Stale master, server dropped session, session limits, or stale socket | Check SSH debug, `ControlPersist` duration, server logs; clean only dead sockets |
| Pipelining enabled yet no speedup | Heavy `copy`/`template`/package tasks, or overridden/disabled | Check task types, inventory vars, `keep_remote_files`, verbose logs, per-task timing |
| `become` tasks fail only with pipelining | `sudo requiretty` or incompatible privilege policy | Test in lab, inspect sudoers/Linux GPO/perms; keep pipelining off for ineligible groups |
| SSH disconnects when raising `forks` | Connection/channel overload, `MaxStartups`/`MaxSessions`, CPU/FD exhaustion | Measure concurrency, inspect server journal, lower `forks`; never disable host key checks |
| CI controller behaves differently from laptop | Different `ANSIBLE_CONFIG`, EE image, SSH client, collections, or control socket dir | Compare `ansible --version`, `ansible-config dump`, inventory, and effective SSH args/paths |
| Only the first B run is slow; later runs are fast | Cold connection followed by a lingering master | Separate cold/warm runs, randomize order, use isolated control paths for cold runs |
| `ping` bench is fast, real deploy still slow | Real workload is dominated by long system operations | Measure a production-like playbook in lab and optimize the true bottleneck |
| Setting `ANSIBLE_KEEP_REMOTE_FILES` changes results | Pipelining is disabled when keeping remote files | Turn off remote file retention after debugging and re-benchmark |

## 15. Hands-On Exercises

### Exercise 1 — Inspect Your Active Configuration

On a lab controller, run `ansible --version`, `ansible-config dump --only-changed`, and `ansible-doc -t connection ansible.builtin.ssh`. Answer:

- What is your effective `ssh_args`? Are the defaults `ControlMaster=auto` and `ControlPersist=60s` active?
- Is `pipelining` currently enabled or disabled, and is it governed by config file, environment, or inventory vars?
- Is Ansible loading the `ansible.cfg` you expected or a different file?

**Hint:** do not look only at `ansible.cfg`; use controller and inventory inspection to trace precedence. If running inside an Execution Environment, packages or SSH clients installed on the host outside the container may not affect the EE runtime.

### Exercise 2 — Run the A/B/C Benchmark

Prepare two Linux lab hosts per Section 5 and run `bench.yml` across the three variants from Section 7. Run each variant at least five times, separating cold/warm runs, and record median times. Calculate B's improvement over A and C's improvement over B. Base your report strictly on **real lab measurements**, never copying fabricated timings from external docs.

### Exercise 3 — Evaluate a `become` Task

Run `become-check.yml` against a lab host with a clear sudo policy. Test with pipelining off and on. If the two outcomes differ, inspect `sudo requiretty` policies or configuration variables before proposing changes. **Do not modify sudoers outside your authorized lab scope.**

### Exercise 4 — Classify the Bottleneck

A playbook has 30 `ansible.builtin.ping` tasks, 2 large package-install tasks, and 1 service-startup wait task. Which tasks do you expect SSH multiplexing and pipelining to optimize most? Why does a small overall runtime reduction not necessarily mean your configuration is wrong?

**Suggested answer:** short, repeated modules carry the most per-invocation overhead; long tasks are dominated by I/O or service startup. When long tasks account for most wall time, cutting SSH overhead may still yield only a modest reduction across the whole playbook.

### Exercise 5 — Plan a Production Rollout

An operations team manages 150 Linux hosts across three groups: hosts not using `become`, hosts using `sudo` without TTY requirements, and hosts enforcing `Defaults requiretty`. Propose which inventory groups qualify for pipelining, the testing sequence, metrics to track, and a rollback plan. Explain why **you must not enable one global setting immediately** when hosts have differing policies.

## 16. Pre-Scale Optimization Checklist

- [ ] Confirmed `ansible.builtin.ssh`/native OpenSSH is the actual connection plugin for the host group.
- [ ] Checked SSH multiplexing defaults rather than assuming multiplexing was off.
- [ ] Verified `ControlMaster`, `ControlPersist`, `ControlPath`, and `ssh_args` are effective without unexpected overrides.
- [ ] Confirmed control sockets reside in a private directory with proper lifetime and are never shared across untrusted jobs/users.
- [ ] Enabled pipelining only after verifying `become`, `sudo requiretty`, Python, and real modules.
- [ ] Confirmed `keep_remote_files` is not enabled when expecting pipelining gains.
- [ ] Benchmarked with identical hosts, task count, `forks`/SSH args, multiple runs, and separated cold/warm states.
- [ ] Evaluated speed alongside error rates, permissions, correctness, and production impact.
- [ ] Preserved host key checking, avoided loosening sudoers globally, and kept secrets out of logs.
- [ ] Planned small-batch rollout, monitoring, and a quick path to revert to prior settings.

## Official Documentation References

- [Ansible — `ansible.builtin.ssh` connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): `ssh_args`, ControlMaster/ControlPersist, `control_path_dir`, `pipelining`, `host_key_checking`, and override options.
- [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/user_guide/connection_details.html): OpenSSH ControlPersist, Paramiko, remote user, and connection methods.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ANSIBLE_PIPELINING`, `ANSIBLE_KEEP_REMOTE_FILES`, `forks`, precedence, and `ansible.cfg` safety.
- [Ansible — `ansible-config`](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): inspecting effective configuration and sources.
- [Ansible — Privilege escalation (become)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): sudo mechanics, users, and permission limits.
- [Ansible — Strategies and more controls](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial`, strategies, and concurrency impact.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): previewing changes without real deployment and important caveats.
