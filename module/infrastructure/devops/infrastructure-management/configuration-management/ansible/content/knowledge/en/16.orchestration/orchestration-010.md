# Evaluating `ansible-pull` for Target-Initiated Configuration Pull

## Learning Objectives

After this lesson, you can explain Ansible's pull architecture; contrast it with the push model; design local repositories and playbooks; select revisions; configure schedulers; protect credentials/Vault; collect logs; and evaluate when this model fits an infrastructure.

## 1. How do push and pull differ?

In the standard Ansible **push** model, the control node holds the inventory and playbooks, connecting out to managed nodes to execute tasks. Operators or an automation controller initiate runs centrally.

With `ansible-pull`, each node fetches playbooks from a VCS repository, checks out the content, and runs Ansible on itself locally. An OS scheduler can invoke the command periodically. This inverts both the initiation point and how configuration content is distributed.

| Attribute | Push with `ansible-playbook` | Pull with `ansible-pull` |
| --- | --- | --- |
| Initiation point | Control node or automation controller | Each managed node |
| Playbook source | Checked out on the control node | VCS repository checked out by the node |
| Execution connectivity | Control node connects to target nodes | Node connects to repository, then executes locally |
| Scheduling | Centralized scheduler | Cron, systemd timer, or external scheduler on the node |
| Observability | Easy to aggregate jobs/logs centrally | Requires collecting logs and status from each node |
| Best suited for | Orchestrating multiple hosts in one wave | Distributed nodes, periodic self-convergence, hard-to-reach inbound targets |

```text
PUSH:
 Control node (inventory + playbook)
              |
         SSH / WinRM
        /     |     \
       v      v      v
     Node A Node B Node C

PULL:
        Git / VCS repository
          ^       ^       ^
          |       |       |
        Node A  Node B  Node C
          |       |       |
   ansible-pull on its own schedule
          |       |       |
   checkout and run playbook locally
```

Pull reduces the need for a controller to open connections to every node. In return, each node needs Ansible, repository read access, a scheduler, credentials, and outcome monitoring. Pull does not automatically create a centralized control plane; each node runs independently.

## 2. What steps does `ansible-pull` perform?

Typical flow:

1. The scheduler triggers the command on the node.
2. `ansible-pull` connects to the repository over VCS, defaulting to Git.
3. The repository is checked out into a local directory.
4. The node selects the specified playbook or applies default playbook discovery rules.
5. Ansible executes the playbook on the current node.
6. Output is written to stdout/stderr, journal, or configured logging targets.

This command does not push tasks across the fleet from one node. Each machine updates only itself. If the playbook uses `hosts: all`, the local inventory is used; ensure the inventory includes only targets that the node is authorized to manage.

### 2.1. Minimal repository layout

```text
ansible-config/
  ansible.cfg
  local.yml
  requirements.yml
  inventory/
    local.yml
  group_vars/
    all.yml
  host_vars/
    node-01.yml
  roles/
    baseline/
      tasks/
        main.yml
      handlers/
        main.yml
```

`local.yml` is a commonly used default playbook name. When no playbook is specified, `ansible-pull` can look up by FQDN, hostname, and then `local.yml`. In production, specify the playbook explicitly on the command line to avoid depending on hostnames and default lookup rules.

Do not assume your control node's inventory automatically exists on pull nodes. Commit an appropriate local inventory, provide inventory on the node, or design playbooks around facts/host identity.

### 2.2. Prerequisites on each node

Each node needs:

- Compatible Ansible/`ansible-core` and Python.
- Git or the corresponding VCS client.
- Network reachability to the repository, DNS, and proper TLS/SSH trust.
- Credentials with read access to the repository.
- Scoped execution and privilege-escalation permissions.
- Scheduler, log rotation, disk space, and synchronized system clock.
- A secure method to provide Vault identities/secrets.

Missing any requirement can prevent a node from updating even when the repository is valid.

## 3. Running `ansible-pull` for the first time

General syntax:

```bash
ansible-pull -U REPOSITORY_URL [OPTIONS] [playbook.yml]
```

Example:

```bash
sudo ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout main \
  local.yml
```

Meaning:

- `--url` or `-U`: repository URL.
- `--directory` or `-d`: checkout directory on the node.
- `--checkout` or `-C`: branch, tag, or commit.
- `local.yml`: playbook within the checkout to run.
- `sudo`: example assumes tasks need root privileges; in real systems apply least privilege.

URLs and branches are illustrative values. Replace them with your organization's endpoints, revisions, and authentication mechanisms.

### 3.1. Inspecting the environment before running

```bash
ansible-pull --version
ansible-pull --help
git --version
```

Check options directly on the node that will execute the command. Ansible versions, collections, and execution environments can differ between development machines and target nodes.

### 3.2. Local playbook

Example `local.yml`:

```yaml
---
- name: Apply local baseline configuration
  hosts: all
  gather_facts: true

  tasks:
    - name: Ensure practice directories exist
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - /etc/example-agent
        - /var/lib/example-agent
      become: true

    - name: Report node identity
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "os_family={{ ansible_facts['os_family'] | default('unknown') }}"
```

This example task creates directories on the real machine, so run it only after checking paths, permissions, and scope. With pull, design inventories and playbooks so each node manages only itself, avoiding full-fleet inventories that could accidentally cross-connect to other machines.

## 4. Key CLI options

| Option | Meaning | Notes |
| --- | --- | --- |
| `-U / --url` | Repository URL | Selects the playbook source |
| `-d / --directory` | Checkout directory | Stores source code on the node |
| `-C / --checkout` | Branch, tag, or commit | Selects the revision |
| `-o / --only-if-changed` | Run playbook only when repository updated | Not standalone drift detection |
| `-s / --sleep` | Wait randomly from 0 up to N seconds | Spreads load when many nodes pull |
| `-f / --force` | Still run playbook if repository update fails | May execute a stale checkout |
| `--verify-commit` | Verify GPG signature of commit | Requires supporting VCS module and configured trust |
| `--clean` | Discard file changes in working repository | Do not store persistent local edits inside checkout |
| `--full` | Full clone instead of shallow clone | When full history is required |
| `--purge` | Delete checkout after run | Loses cache and forces re-clone next time |
| `--vault-id` | Select Vault identity | When playbook uses Ansible Vault |
| `--check`, `--diff` | Predict changes and show diff where supported | Does not fully simulate every module |

### 4.1. `--only-if-changed`

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout main \
  --only-if-changed \
  local.yml
```

If the repository has not changed, the playbook is skipped. This reduces unnecessary configuration runs. However, if someone manually modifies a file on the node while the repository stays unchanged, `--only-if-changed` can prevent that pull run from correcting drift. Distinguish "repository changed" from "host still matches desired state."

### 4.2. `--sleep` to spread VCS load

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --sleep 300 \
  local.yml
```

The node waits a random 0 to 300 seconds before starting. This reduces simultaneous Git server spikes when many nodes share a schedule. For large fleets, still consider mirrors, caches, rate limiting, and grouped rollouts.

### 4.3. `--force` and stale checkouts

If updating the repository fails, `--force` lets Ansible run the already-checked-out playbook. This can keep a node at its last known configuration during network disruptions, yet can also cause the node to run an unexpectedly old version.

Enable only when policy defines which revision is allowed, how the current revision is recorded, and how pull failures alert. If nodes must only run newly approved releases, do not enable `--force` casually.

### 4.4. `--verify-commit` and approved revisions

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --checkout v2.4.1 \
  --verify-commit \
  local.yml
```

`--verify-commit` checks the commit's GPG signature if supported by the VCS module in use. Trusted public keys and trust configuration must be installed on the node. This flag does not replace code review, branch protection, testing, or release workflows.

## 5. Choosing branches, tags, and commits

| Selection method | Advantages | Risks / notes |
| --- | --- | --- |
| Branch such as `main` | Nodes receive latest updates | May pull unrolled/unapproved changes |
| Per-environment branches | Separates staging and production | Requires merge workflows and branch protection |
| Tag such as `v2.4.1` | Easy version traceability | Tags must be governed as release artifacts |
| Commit hash | Pins exact revision | Requires workflow to bump revision |
| Branch + `--only-if-changed` | Updates automatically when repo changes | Does not detect manual local host changes |

A controlled strategy typically releases a tested tag and configures production to check out that tag. When upgrading, update the revision in waves and track which nodes have applied it.

Do not let production nodes track an unprotected development branch when changes require approval. Configuration repositories are part of the software supply chain; merge permissions, review, commit signing, and rollback all matter.

## 6. Inventory and variables in the pull model

Each node running pull must know which hosts the playbook targets and where variables come from. Common patterns:

1. Local inventory inside the checkout or on the node.
2. OS/architecture facts to select configurations.
3. Variables in the repository keyed by functional group or node identity.

Example local inventory containing only `localhost`:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
```

Playbooks can use `hosts: all` once the inventory is scoped locally. Another option is selecting settings via facts:

```yaml
---
- name: Choose local platform settings
  hosts: all
  gather_facts: true

  vars:
    platform_profiles:
      Debian:
        config_path: /etc/example-agent/agent.yml
      RedHat:
        config_path: /etc/example-agent/agent.yml

  tasks:
    - name: Ensure supported operating system
      ansible.builtin.assert:
        that:
          - "ansible_facts['os_family'] in platform_profiles"

    - name: Display selected profile
      ansible.builtin.debug:
        var: platform_profiles[ansible_facts['os_family']]
```

Paths are illustrative only; verify them on target distributions.

Do not embed a full-fleet inventory inside a pull checkout if a playbook could accidentally manage other machines from individual nodes. When sequencing across databases, applications, and load balancers is needed, centralized push/controller runs or a separate orchestration layer are easier to control.

## 7. Schedulers: cron and systemd timers

`ansible-pull` runs a single pass; it does not schedule itself. Cron, systemd timers, or external schedulers are commonly used.

### 7.1. Cron

Example running every 30 minutes via root's crontab:

```cron
*/30 * * * * root /usr/bin/flock -n /run/lock/ansible-pull.lock /usr/bin/ansible-pull -U https://git.example.internal/infra/ansible-config.git -d /var/lib/ansible/local-checkout --checkout production --only-if-changed local.yml >> /var/log/ansible-pull.log 2>&1
```

Before deploying, ensure:

- Actual paths to `ansible-pull` and `flock` are verified.
- Non-interactive Git authentication is configured.
- Log files, write permissions, and log rotation are set up.
- Branch/tag and update policies are pinned.
- The executing user and its credentials are checked.
- Timeouts/runtime caps exist if required by policy.

`flock -n` skips a new run if the previous run still holds the lock. Ansible CLIs are not designed to run concurrently against the same checkout; use a scheduler lock or external lock to avoid collisions.

### 7.2. systemd service and timer

Oneshot service:

```ini
# /etc/systemd/system/ansible-pull.service
[Unit]
Description=Apply local Ansible configuration

[Service]
Type=oneshot
ExecStart=/usr/bin/ansible-pull -U https://git.example.internal/infra/ansible-config.git -d /var/lib/ansible/local-checkout --checkout production --only-if-changed local.yml
```

Timer:

```ini
# /etc/systemd/system/ansible-pull.timer
[Unit]
Description=Run Ansible pull periodically

[Timer]
OnBootSec=5min
OnUnitActiveSec=30min
RandomizedDelaySec=5min
Persistent=true

[Install]
WantedBy=timers.target
```

Enable and inspect:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ansible-pull.timer
systemctl list-timers ansible-pull.timer
journalctl -u ansible-pull.service
```

These service/timer units are illustrative. Production requires adjusting the user, environment, URL, revision, credentials, and permissions. Systemd locking can replace cron/`flock` when the service is designed appropriately.

### 7.3. Choosing frequency

Frequency depends on desired convergence time, Git server load, node CPU/disk usage, playbook runtime, restart impact, maintenance windows, and how many nodes boot together. Combine `--sleep` with `RandomizedDelaySec` to avoid synchronized bursts against the repository.

## 8. Securing repositories, credentials, and Vault

Nodes must have read access to the repository. For SSH, use read-only deploy keys and verified host keys. For HTTPS, use least-privilege tokens and standard TLS validation. Never embed passwords/tokens directly in URLs, playbooks, cron entries, or logs.

### 8.1. Ansible Vault

If the playbook needs encrypted data, pass a Vault identity:

```bash
ansible-pull \
  --url https://git.example.internal/infra/ansible-config.git \
  --directory /var/lib/ansible/local-checkout \
  --vault-id production@/etc/ansible/vault/production-password-client \
  local.yml
```

The password client path is only an example. Actual files must have strict read permissions and be provisioned via an appropriate secret manager. Never commit plaintext Vault passwords alongside the repository or pass secrets via CLI flags that appear in process listings.

### 8.2. Git credentials and host keys

- Use read-only repository deploy keys.
- Verify host key fingerprints over a trusted channel.
- Configure `known_hosts` for the exact user running pull.
- Avoid automatic `--accept-host-key` without verifying the host key.
- Maintain key rotation and revocation procedures.
- Over HTTPS, validate TLS certificates and use short-lived, narrow-scoped tokens.

### 8.3. `--clean` and `--purge`

- `--clean` discards file edits in the working repository. Do not keep local config data or manual edits inside the checkout directory.
- `--purge` deletes the checkout after the run. It reduces leftover data on the node at the cost of losing the Git cache and re-cloning next run.
- `--verify-commit` verifies commit signatures where supported; review and repository protection are still essential.

The repository contains code executable with Ansible's privileges. Write permissions, release pipelines, and Git credentials are critical security boundaries.

## 9. Logging, monitoring, and failures

Because each node executes autonomously, plan how to aggregate results:

- Write stdout/stderr to log files or the systemd journal.
- Forward logs centrally via an agent or a periodic push playbook.
- Record host identity, revision/commit, timestamp, duration, and exit code.
- Track which nodes pulled successfully, failed, or are overdue.
- Alert when the repository is unreachable or nodes fail repeatedly.

You can use `ansible.builtin.fetch` from a separate push run to collect logs from managed nodes. Pull and push can coexist: pull converges configuration autonomously while push bootstraps nodes, audits, or gathers logs. Clearly define which source owns which parts of configuration so the two mechanisms do not overwrite each other.

Do not use `--force` to mask every Git error. When pull fails due to network, DNS, credentials, host keys, or server outages, log the current revision and raise an alert. Continuing with a stale checkout can leave nodes on unapproved configurations.

## 10. When should you use `ansible-pull`?

| Criterion | Pull fits well when | Push/controller fits better when |
| --- | --- | --- |
| Connectivity | Nodes lack stable inbound reachability yet have outbound access to the repo | Control node has stable connectivity to managed nodes |
| Scale | Independent nodes self-converge from distributed repositories | Batch-coordinated rollouts are required |
| Schedule | Nodes update periodically on their own | Immediate centralized runs are needed |
| Observability | Per-node logging/metrics shipping is in place | Real-time centralized job status is needed |
| Dependencies | Node configurations are relatively independent | Tasks require ordering across multiple hosts |
| Control | Revision pinning/tagging and credentials are governed | Centralized approvals and per-batch intervention are needed |

Pull suits edge nodes, branch-office machines, self-configuring cloud nodes on boot, and independent fleets converging periodically. Centralized push/controller models usually fit better when cross-host ordering, rolling deployments, staged approvals, or centralized reporting are required.

## 11. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Unapproved branch changes | Nodes receive dangerous configurations | Protected branches, reviewed tags/commits, signature verification |
| Git server overload | Pull timeouts or slowdowns | Mirrors/caches, `--sleep`, randomized timers, grouped rollouts |
| Two pull runs execute concurrently | Checkout conflicts or competing tasks | `flock` or scheduler-level locking |
| Long-lived credentials | Credential theft | Read-only deploy keys, narrow-scoped tokens, rotation |
| Exposed Vault password | Secrets can be decrypted | Secret manager, Vault IDs, never commit password clients |
| Stale checkout run via `--force` | Drift from release policy | Log revision, alert on pull failures, avoid careless `--force` |
| No centralized logging | Hard to pinpoint failing nodes | Logging, heartbeats, and revision reporting |
| Inventory includes out-of-scope hosts | Pull node manages other machines cross-host | Minimal local inventory, verify with `--list-hosts` |
| Unable to roll back | Service instability | Pin revisions, canary, stable tags, and rollback workflows |

A safe workflow should start with a small canary; pin approved revisions; run CI, linting, syntax checks, and tests before release; verify signatures where available; deploy schedulers with jitter and locking; monitor exit codes/revisions; and maintain a way to pin back to a known-good release when needed.

## 12. Hands-on practice on a Linux node

This exercise needs a test Linux machine with Ansible, Git, and read access to a test repository. Do not use a production repository.

### 12.1. Create `local.yml`

In the test repository, create:

```yaml
---
- name: Local pull learning exercise
  hosts: all
  gather_facts: true

  tasks:
    - name: Show node identity
      ansible.builtin.debug:
        msg:
          - "host={{ inventory_hostname }}"
          - "distribution={{ ansible_facts['distribution'] | default('unknown') }}"
          - "family={{ ansible_facts['os_family'] | default('unknown') }}"

    - name: Ensure a practice directory exists
      ansible.builtin.file:
        path: /tmp/ansible-pull-learning
        state: directory
        mode: "0755"
```

The final task creates a practice directory on the node. Run only on a test machine and confirm the path contains no data you need to keep.

Commit and push to the repository. Record the URL, branch/tag, and commit.

### 12.2. First pull

On the test node:

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout main \
  local.yml
```

Replace the URL and branch with your real repository. If using SSH, configure a deploy key and `known_hosts` for the exact user running the command. When running via `sudo`, confirm the `root` user has the required credentials and `known_hosts`.

Observe the Git checkout, Ansible running the playbook, fact gathering, `debug` task output, and creation of the practice directory.

### 12.3. Run only when the repository changes

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout main \
  --only-if-changed \
  local.yml
```

If the repository has not changed, the playbook is skipped. Make a small change to the playbook, commit, and push; the next pull run will update the checkout and execute.

### 12.4. Pin a tag

After testing, create a tag:

```bash
git tag v1.0.0
git push origin v1.0.0
```

On the node:

```bash
sudo ansible-pull \
  --url https://git.example.internal/lab/ansible-pull-learning.git \
  --directory /var/lib/ansible/pull-learning \
  --checkout v1.0.0 \
  local.yml
```

Tags illustrate pinning a revision; a tag alone does not prove content was signed or approved. If signatures are required, configure GPG trust and test `--verify-commit`.

### 12.5. Verify results

```bash
ls -ld /tmp/ansible-pull-learning
```

When you no longer need the practice directory, inspect its contents before removing that specific directory. You can retain the checkout to observe how `--only-if-changed` works; there is no need to enable `--purge` while learning.

## 13. Self-check questions

**1. How does `ansible-pull` differ from push `ansible-playbook`?**  
Each node checks out and runs the playbook locally; push has the control node connect out to target nodes.

**2. Does `ansible-pull` create a cron job automatically?**  
No. It executes a single run; cron, a systemd timer, or an external scheduler is needed.

**3. What does `--only-if-changed` check?**  
Whether the repository was updated; it does not detect arbitrary manual changes on the host.

**4. Why use `--sleep` when many nodes pull together?**  
To wait a random interval, reducing simultaneous request spikes on the VCS server.

**5. What risk does `--force` carry?**  
It can execute a stale checkout when repository updates fail.

**6. Why must pull runs be locked?**  
To prevent two processes from updating the checkout or running tasks on the same node concurrently.

**7. Does `--verify-commit` replace code review?**  
No. It verifies commit signatures if supported by the VCS module; review and branch protection are still required.

**8. Is the control node's inventory automatically present on pull nodes?**  
No. Nodes need a local inventory or logic built on facts/host identity.

**9. Why avoid placing a full-fleet inventory in a local pull playbook?**  
A node could attempt to manage other hosts, defeating single-node self-configuration and increasing cross-host impact risk.

**10. When is centralized push/controller better suited?**  
When multi-host ordering, batch rollouts, centralized approvals, or real-time job status are required.

**11. What does `--purge` do?**  
Deletes the checkout after running; saves disk space at the cost of losing cache for the next run.

**12. Does a successful pull guarantee the application works properly?**  
No. You still must verify tasks, exit codes, service health, revision, and actual configuration state.

## Official Documentation

- [ansible-pull CLI — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/cli/ansible-pull.html): syntax, repository, checkout, sleep, only-if-changed, verify-commit, and options.
- [Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html): playbook concepts and pull model overview.
- [Using Ansible collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): organizing collections at runtime.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): installing collections and declaring dependencies.
- [Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): encrypting variables and secrets.
- [Variable precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence across inventory, plays, and extra-vars.
