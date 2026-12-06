# Recognizing When an Ad Hoc Task Should Become a Controlled Playbook

In Ansible, **ad hoc commands** let you execute a task directly from the terminal without writing a playbook. You can check connectivity, inspect system information, verify service status, or apply a small change to selected machines. This approach is very useful when troubleshooting incidents or exploring a new environment.

However, once an operation becomes repetitive, affects many machines, involves multiple dependent steps, or requires review and approval, continuing to rely on terminal history increases risk. At that point, you should **convert the workflow into a controlled playbook**: explicitly declare desired state, store source code for review, limit rollout scope, validate before running, and record results.

This lesson belongs to the **Ad Hoc Commands** chapter of the Ansible infrastructure configuration automation track. The goal is to recognize the **inflection point** between one-off actions and repeatable workflows, then practice converting a configuration change into a playbook using inventories, modules, Jinja2 variables, handlers, and safety controls. This also builds the foundation for scaling into roles, collections, Ansible Vault, and consistent multi-machine operations.

## 1. What Do Ad Hoc Commands Do and Where Are Their Limits?

Common syntax:

```bash
ansible <host-pattern> -i <inventory> -m <module> -a '<module-arguments>' [options]
```

Where:

- `<host-pattern>` is a host or group selected from the inventory, such as `web01` or `webservers`.
- `-i` specifies the inventory source.
- `-m` specifies the module, such as `ansible.builtin.command`, `ansible.builtin.service`, or `ansible.builtin.apt`.
- `-a` passes arguments to the module.
- Options such as `--limit`, `-b` / `--become`, and `--check` control scope, execution privileges, and change previews.

For example, using a **read-only** command to check uptime on a test host:

```bash
ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.command -a 'uptime' \
  --limit web01
```

To check Ansible connectivity to a machine group:

```bash
ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.ping
```

`ansible.builtin.ping` tests Ansible connectivity and module execution capability on target machines; it is not an ICMP ping check. Commands in this lesson use Bash syntax; on PowerShell, line continuations and quoting must be adjusted.

### When Is Ad Hoc Appropriate?

| Scenario | Example | Reason |
| --- | --- | --- |
| Immediate diagnostics | `uptime`, checking disk space or services | Needs fast status lookup, minimal steps |
| Checking connectivity | `ansible.builtin.ping` against a group | Verifies inventory, SSH, and execution environment |
| Information discovery | Selective `ansible.builtin.setup` calls | Gathers facts for investigation without altering config |
| Targeted single-incident remediation | Restarting a service on one specific machine | May require immediate action per incident response runbook |
| Testing a module in a lab | `ansible.builtin.file` on a learning VM | Verifies module behavior before automating |

Ad hoc commands are **not inherently unsafe or non-idempotent**. Ad hoc invocations use the same Ansible modules as playbooks; `file` with `state: directory` can still be idempotent. The primary difference lies in **the ability to describe, preserve, organize, review, and govern a multi-step workflow**.

Example of a one-off restart during an incident:

```bash
ansible -i inventories/staging/hosts.yml web01 \
  -m ansible.builtin.service \
  -a 'name=nginx state=restarted' -b
```

This operation has a side effect: `state=restarted` forces a restart even if the service is already running. During an incident response, this behavior may be justified. Yet if you find yourself running that command every day, diagnose the root cause and declare **desired state** instead of turning repeated restarts into routine operations.

## 2. Signs It Is Time to Move to a Playbook

A change belongs in a playbook when **governing how it executes** matters as much as the immediate outcome. Consider these signals together:

| Signal | Concrete Manifestation | What a Playbook Provides |
| --- | --- | --- |
| **Repetition** | Same command sequence run weekly or on every deployment | Versioned, re-runnable definition |
| **Many hosts** | Updating 10, 50, or hundreds of machines | Accurate group selection, limits, and batched rollout |
| **Multi-step dependencies** | Install package → write config → validate → reload | Explicit task ordering, handlers, and conditionals |
| **Outage risk** | Changing proxy, SSH, firewall, or database configs | Pre-checks, canary rollout, monitoring, and recovery plans |
| **Change auditability** | Needing to know who proposed what, why, and with what config | Git history, code review, logs, and execution records |
| **Environment differences** | Dev, staging, prod share logic but differ in variables | Inventory/`group_vars`/`host_vars` and Jinja2 templates |
| **Error handling and retries** | Machine A succeeds while Machine B fails mid-way | Idempotent tasks, observability, purposeful error handling |
| **Secrets involved** | Commands contain API passwords, tokens, or sensitive data | Ansible Vault/secret manager, log suppression via `no_log` |
| **Multiple operators** | Every engineer has a slightly different copy-pasted command | Shared workflow, documentation, and approval gates |
| **Long-term state enforcement** | Someone edits config manually; system must converge back to standard | Desired-state modules and canonical configuration source |

### A Practical Decision Heuristic

This is an **operational heuristic**, not a strict Ansible technical rule:

1. **Read-only, one-off, very narrow target:** usually keep using ad hoc.
2. **Repeated config-writing task or multi-step operation:** default to converting it into a playbook.
3. **High-impact change requiring review, approval, or recovery planning:** place it in a playbook or managed automation workflow even if run only once.
4. **Emergency incident command:** ad hoc may be run under authorized incident procedures; post-incident, evaluate whether a controlled playbook/runbook is needed next time.

An operation that has **never been repeated** may still require a playbook if the change is too broad or risky. Conversely, there is no need to write a playbook just to ask one server "how long have you been up?" a single time.

### Decision Flow

```text
Are target host group and purpose clearly known?
      │
      ├── No → Check inventory, impact, and privileges first
      │
      └── Yes
           │
           ├── Read-only, simple operation, one-off?
           │      └── Yes → Ad hoc is usually appropriate
           │
           └── Modifies system state?
                  │
                  ├── Repeated / multi-step / many hosts?
                  ├── Risk of downtime / hard to revert?
                  ├── Needs review, audit, or approval?
                  └── Needs per-environment vars or secrets?
                         │
                         └── At least one significant factor applies
                                   ↓
                         Controlled Playbook
                         + preflight + review
                         + validation + scoping
                         + observability/recovery
```

## 3. Why Ad Hoc Command Chains Are Hard to Maintain

Suppose a team needs to update `worker_connections` in Nginx config across multiple servers. Initially, operators run a shell command to edit the file in place and restart the service:

```bash
# Example illustrating a risky approach; do not run in production.
ansible -i inventories/staging/hosts.yml webservers \
  -b -m ansible.builtin.shell \
  -a "sed -i 's/worker_connections 768;/worker_connections 1024;/' /etc/nginx/nginx.conf"

ansible -i inventories/staging/hosts.yml webservers \
  -b -m ansible.builtin.service \
  -a 'name=nginx state=restarted'
```

Subtle issues that are not immediately obvious:

- If a file has `worker_connections 512;` or different whitespace, `sed` changes nothing yet still exits with a success code.
- `ansible.builtin.shell` cannot automatically infer real configuration changes from the command; `changed` reporting may not reflect whether the goal was met.
- There is no Nginx syntax validation before applying changes, risking a broken service that fails to start or reload.
- The restart runs on every host, even hosts whose config did not change, causing unnecessary disruption.
- If half the group succeeds and half fails, the operator must manually reconcile each host's state.
- There is no Git-tracked file to review intent, parameters, scope, or deployment rationale.
- Next time, a teammate may copy-paste an outdated command with the wrong inventory or value.

Saving these two lines into a Bash script slightly improves reusability, yet **still does not solve** state awareness, validation, error handling, per-group variations, or step-by-step reviewability. A well-structured playbook lets you build all of those controls directly into the workflow.

## 4. Turning Imperative Commands into Desired State

The first step in converting is re-expressing commands in terms of the **outcome to maintain**, rather than manual procedural steps.

| Imperative Operation | Appropriate Desired State |
| --- | --- |
| `apt install nginx` | `nginx` package is installed: `state: present` |
| `mkdir /opt/app` | Directory exists with defined permissions/owner |
| `sed -i ... nginx.conf` | Config parameter holds one managed value |
| `systemctl start nginx` | Service is running: `state: started` |
| `systemctl restart nginx` every run | Service is running; reload/restart only when relevant changes require it |
| `echo ... >> /etc/file` | Target content is present accurately without duplicate appends |

Two properties to distinguish:

- **Idempotence:** once a task reaches its target under the same inputs, re-running it produces no further unnecessary changes. Conceptually, `T(T(S)) = T(S)`.
- **Convergence:** starting from an incorrect initial state, running tasks brings the system to the desired state. A task could report "nothing changed" every run and still fail to converge if it checks the wrong real-world condition.

To achieve both properties, prefer dedicated modules such as `ansible.builtin.apt`, `ansible.builtin.file`, `ansible.builtin.lineinfile`, `ansible.builtin.template`, and `ansible.builtin.service`. Only use `command` and `shell` when no suitable state module exists, or when paired with reliable guards/state checks.

For complex configurations, managing the entire file with `template` can be better than editing individual lines with `lineinfile`. The choice depends on file ownership and the risk of overwriting settings managed by other components.

## 5. Conversion Example: Managing Nginx Configuration with a Playbook

The example below assumes:

- Machines in `webservers` run Debian/Ubuntu and have Nginx or are authorized to install it.
- `/etc/nginx/nginx.conf` has an `events` block with `worker_connections` on its own line in a standard layout.
- The control account has SSH access and permission to use `become: true`.
- You test in staging on a single machine before rolling out to remaining hosts.
- You have determined `1024` fits your workload and resources; it is purely an illustrative value, not a universal tuning recommendation.

### 5.1. Scoping Hosts in the Inventory

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
      vars:
        ansible_user: deploy
```

These IPs are documentation-only addresses; replace them with real addresses from your test environment. To keep staging and production separate, organizations typically isolate inventories and variables per environment. Never rely implicitly on a default inventory for risky operations.

### 5.2. Writing the Playbook

Create `playbooks/manage-nginx.yml`:

```yaml
---
- name: Manage Nginx configuration on web group
  hosts: webservers
  become: true
  gather_facts: true
  serial: 1

  vars:
    nginx_worker_connections: 1024

  pre_tasks:
    - name: Verify host belongs to Debian family
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "This example applies only to Debian/Ubuntu"

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Ensure worker_connections has desired value
      ansible.builtin.lineinfile:
        path: /etc/nginx/nginx.conf
        regexp: '^\s*worker_connections\s+'
        line: "    worker_connections {{ nginx_worker_connections }};"
        insertafter: '^\s*events\s*\{'
        backup: true
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload Nginx configuration

    - name: Ensure Nginx is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Reload Nginx configuration
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**How each control works:**

1. `hosts: webservers` scopes the play to the web group; `serial: 1` rolls out one host at a time within the group, limiting simultaneous blast radius. Whether the application stays available still depends on load balancer architecture, health checks, and redundancy capacity.
2. `pre_tasks` verifies the OS family before invoking the package module. Mixed-OS groups require per-distro handling or a compatible package/module design.
3. `apt: state: present` ensures Nginx is present without auto-upgrading to the newest version on each run.
4. `lineinfile` updates the exact parameter line via regex; `{{ nginx_worker_connections }}` is rendered via Jinja2. Insertion assumes the `events` block follows the stated layout.
5. `validate: '/usr/sbin/nginx -t -c %s'` tests the candidate config file before replacing the live file. Ensure target Nginx supports this check, the binary path is accurate, referenced `include` files exist, and test it in staging.
6. `backup: true` creates a backup of the original file upon modification as supported by the module; it **does not automatically roll back** if later tasks fail.
7. `notify` triggers the handler only when the config-editing task reports a change. Handlers run per Ansible handler mechanics—typically at the end of a batch's tasks—and multiple notifications of the same handler in one batch execute it only once. If the content already matches, no redundant reload occurs.
8. `service: state: started` maintains running state, unlike `state: restarted` which always triggers a restart.

### Notes When Applying the Example

This is an exercise in **identifying and structuring changes**. Before using it in production, verify your real Nginx config layout, where `worker_connections` may appear, and current tuning policies. `lineinfile` manages a single line; if a file has multiple blocks, duplicate lines, or varying syntax, switch to a fully managed template or explicit validation logic.

Syntax checks via `nginx -t` catch one class of config mistakes, but do not prove performance, routing, or upstream application behavior remain healthy. Production changes require additional health checks, metrics, and a clear recovery plan.

## 6. Controlled Deployment Workflow

Simply storing a playbook in Git does not make it safe. You need a consistent operational workflow from authoring through verification.

### Step 1: Place Source Code and Inputs Under Version Control

Store playbooks, inventories, and non-sensitive variables in a reviewed repository. Separate environment values via `group_vars`/`host_vars` or an explicit config structure. For code shared across playbooks, consider organizing into **roles**; external modules/plugins/roles are usually distributed via version-controlled **collections**.

For passwords, tokens, or private keys, encrypt variable files with **Ansible Vault** or use an approved secret manager. Never pass secrets directly in ad hoc commands where they appear in shell history, process arguments, or logs. Playbooks should also set `no_log: true` on sensitive tasks to reduce exposure during execution.

### Step 2: Confirm Inventory and Scope of Impact

Run the commands below from a project root structured like the example:

```bash
ansible --version
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --list-hosts
```

`ansible --version` confirms which `ansible.cfg` file is active. `--graph` shows parsed inventory hosts/groups; `--list-hosts` confirms the exact machines targeted by the playbook. This step is crucial when juggling multiple static/dynamic inventory sources and environments.

### Step 3: Syntax Check and Preview Changes

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml \
  --limit web01 --check --diff
```

`--syntax-check` catches many playbook structural errors. `--check` attempts to predict changes, and `--diff` shows diffs for supporting modules. They **do not replace real execution**: if Nginx is not yet installed, a subsequent task checking its config file can fail in check mode because installation was only simulated. Some modules also lack full check-mode or diff support.

For sensitive data, consider omitting `--diff` or applying `no_log` on secret-handling tasks to avoid printing secrets into CI logs.

### Step 4: Run on One Test Host

After reviewing the changes, run against the first host in staging:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit web01
```

Observe which tasks report `ok`, which report `changed`, whether errors occur, whether Nginx config validates, and whether the service works functionally. If the environment has HTTP endpoints or health checks, verify from outside the host as well.

### Step 5: Expand Scope Gradually and Observe

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit webservers
```

Because the playbook sets `serial: 1`, Ansible processes one host per batch. However, `serial` does not automatically drain hosts from a load balancer, verify redundancy, or roll back. Multi-host deployments may require additional load-balancer drain/enable tasks, post-batch health checks, or CI orchestration.

In production, require reviewed configs/commits, ticket or organizational approval, small canary batches, error monitoring, and an explicit recovery plan. `--limit` helps isolate canaries, while `serial` controls batch sequencing inside the playbook.

### Step 6: Re-Run to Verify Idempotence and Convergence

After a successful run, re-run the playbook with identical inputs and no external modifications:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/manage-nginx.yml --limit webservers
```

Once desired state is reached, package, config-line, and service tasks should report `ok`, and the handler will not run. If someone alters the file out-of-band, the next run may report `changed` as it restores standard configuration—which **does not violate idempotence**, since the starting state changed.

`changed=0` in the recap is a **helpful signal**, yet does not prove every business condition holds. Verify target configs, services, and real health checks, especially when modules or `changed_when` expressions could misreport state.

## 7. Approvals, Audit Logs, and Recoverability

A controlled workflow should answer: **Who requested the change? What changed? Where did it run? When? At what version? What was the outcome? How do we recover?**

| Control | Practical Implementation |
| --- | --- |
| Version control | Store playbooks, templates, non-secret vars, and inventories in Git |
| Code review | Inspect intent, modules, conditionals, host patterns, and side-effecting tasks |
| Execution scope | Record `-i`, `--limit`, and batch rollout strategy |
| Traceable results | Store commit/tag, approver, executed command, and redacted recap output |
| Preflight | Verify syntax, inventory, host count, preconditions, and check mode |
| Post-deploy | Verify service, API/health endpoints, metrics, or business criteria |
| Recovery | Retain pre-change config backups, prior artifact versions, and rollback instructions |
| Secret management | Vault or secret manager; restrict permissions and log output |

**Rollback is not an automatic property of a playbook.** Some changes can be reversed by restoring a file or package version; database schema changes, deleted resources, or data migrations may not reverse cleanly. Assess business impact and recovery requirements before writing tasks.

### Why Not Just Wrap Ad Hoc Commands in a Script?

A script calling sequential `ansible ... -m shell` commands can be code-reviewed, yet still struggles to express desired state, handlers, per-environment variables, and dependencies using dedicated modules. Once a process has multiple connected steps, **a playbook is the right structure** because Ansible provides those primitives natively. Scripts remain useful as wrappers to invoke playbooks with standard flags, serve as CI entry points, or run pre-deployment checks, provided core configuration logic stays managed and verifiable.

## 8. Error Handling and Safe Re-Runs

During a multi-host run, failures can occur after partial work completes. For instance, Nginx installs on two hosts, while the third host loses network connectivity. Appropriate steps include:

1. Identify which host and task failed; inspect `failed` and `unreachable` counts in the recap.
2. Investigate the true root cause, such as SSH failure, missing `become` rights, unexpected config layout, or missing dependencies.
3. Fix the root cause and re-run on the appropriate scope, leveraging idempotent tasks so already-converged hosts are not disrupted.
4. If a change has hard-to-reverse consequences, execute your prepared recovery plan instead of blindly re-running and hoping for the best.

Avoid doing this:

```yaml
- name: Example of unsafe error masking
  ansible.builtin.shell: /usr/local/bin/deploy-something
  ignore_errors: true
  changed_when: false
```

`ignore_errors: true` lets the playbook continue past a task failure; `changed_when: false` only alters reporting and **does not prevent a command from making changes**. Both flags have legitimate uses when paired with explicit error-handling logic, but must never be used to hide uncertainty in the underlying command.

When `command` is required for one-time initialization, a guard like `creates` can skip re-execution if the tool creates a reliable completion marker:

```yaml
- name: Initialize service only when marker is absent
  ansible.builtin.command:
    cmd: /usr/local/bin/app-init
    creates: /var/lib/myapp/.initialized
```

This example assumes `app-init` creates `/var/lib/myapp/.initialized` **only after succeeding**. If the script never creates that file or creates it before finishing, the guard is unsafe. Whenever possible, check **true business state** rather than relying solely on a marker file's existence.

## 9. Distinguishing Playbooks, Roles, Collections, and Runbooks

Not every workflow needs its own role or collection right away. Pick the simplest structure that solves the current problem cleanly:

| Form | When Appropriate | Key Considerations |
| --- | --- | --- |
| Ad hoc | Single short command, narrow scope, diagnostics, or immediate incident action | Confirm hosts and impact before executing |
| Playbook | Multi-step workflow or anything needing review/execution control | Use desired-state modules |
| Role | Group of tasks, variables, templates, and handlers reused across playbooks | Keep variable interfaces clear and structured |
| Collection | Distributing multiple roles, modules, plugins, or Ansible content by version | Manage dependencies and compatibility |
| Operational runbook | Decision guide, approvals, stop points, recovery, and incident response | Can reference approved playbooks or ad hoc commands |

For example, a `manage-nginx.yml` playbook is enough for one group initially. Once multiple applications need standardized Nginx setup, extract tasks and handlers into an `nginx_config` role, expose defaults like `nginx_worker_connections`, and reuse it across playbooks. Packaging into a collection is usually needed only when distributing and versioning across an organization or multiple repositories.

Runbooks and playbooks complement each other: **playbooks execute technical state**, while runbooks define when to run, who approves, which environment to target, what to monitor, and when to halt.

## 10. Common Decision-Making Mistakes

| Poor Practice | Why It Is Risky | Better Approach |
| --- | --- | --- |
| Running `service restarted` on a schedule | Unnecessary restarts that can cause outages | Keep `started`; reload via handler only when config changes |
| Copy-pasting multiple ad hoc commands to deploy | Wrong arguments, skipped steps, or environment drift | Write a playbook defining sequence and variables |
| Adding `changed_when: false` just to get `changed=0` | Only masks reporting without ensuring idempotence | Use modules/guards that reflect actual changes |
| Using `shell` to edit files that have dedicated modules | Hard to manage drift, quoting, and syntax errors | Use `lineinfile` or `template` |
| Assuming `--check` guarantees real runs are safe | Check mode has limits with many modules and dependent steps | Use staging, `validate`, canaries, and health checks |
| Using `hosts: all` with an unverified inventory | Can affect unintended hosts | Run `--graph`, `--list-hosts`, `--limit`, and scope inventories |
| Putting secrets in `-a` or Git-tracked playbooks | Exposed in shell history, process args, logs, or repo | Vault/secret manager, `no_log`, restricted access |
| Enabling `ignore_errors` on every task | Can silently swallow critical configuration failures | Handle expected error conditions explicitly and halt when needed |
| Assuming `serial: 1` equals zero downtime | Modifying one host at a time can still drop capacity below demand | Check load balancers, redundancy, and health checks |
| Failing to record changes after incident response | Hard to know standard state or prevent recurring incidents | Post-incident review; sync playbooks and runbooks |

## 11. Practice: Choosing the Right Tool

For each scenario below, classify it as **ad hoc**, **playbook**, or **playbook + runbook/approval**, and explain why:

| Scenario | Suggested Choice | Why |
| --- | --- | --- |
| Checking `uptime` of one host during incident investigation | Ad hoc | Read-only, single step |
| Testing SSH to 20 newly added hosts in the inventory | Ad hoc | Verification module, no config changes |
| Installing the same set of packages and services on 50 new hosts monthly | Playbook | Repetitive, many hosts, requires idempotence |
| Changing reverse proxy config on customer-facing production | Playbook + runbook/approval | Outage risk, needs canary and recovery plan |
| Running a one-time non-reversible schema migration | Controlled playbook or migration tool + runbook | Even when run once, needs controls, checks, and recovery prep |
| Restarting one host per an approved incident procedure | Controlled ad hoc | Immediate, narrow scope; document post-incident |
| Running a firewall update command across the entire fleet | Playbook + strict rollout controls | Risks locking out the control node itself |

### Try Converting a Small Task

1. In a lab environment, run `ansible -i <inventory> <host> -m ansible.builtin.command -a 'uptime'` and observe the result. Explain why a separate playbook is unnecessary here.
2. Write a playbook managing `/opt/demo` with `ansible.builtin.file` using an explicit owner, group, and mode. Target a lab host or group.
3. Run `--syntax-check`, `--list-hosts`, and `--check --diff`; then execute for real on the test host.
4. Re-run the playbook with unchanged inputs and observe `ok`/`changed`. Intentionally alter the directory's permissions in the lab, then re-run to watch Ansible remediate drift.
5. Parameterize the directory path or mode via inventory/group vars; verify the same playbook works across two different lab environments.
6. Document: targeted host group, before/after state, execution results, reviewer, and how to revert the permission change if needed.

### Self-Check Questions

**1. Can an ad hoc command calling `ansible.builtin.file` be idempotent?**  
Yes. Idempotence depends on the operation and module, not whether it is invoked via ad hoc or a playbook.

**2. Why might a one-time change still require a playbook?**  
Because impact can be broad, multi-step, or require pre/post validation, auditing, or recovery planning. Frequency is not the only criterion.

**3. Does `serial: 1` guarantee zero service downtime?**  
No. It only caps how many hosts are processed in one play batch; availability still depends on external infrastructure and health checks.

**4. If re-running a playbook reports `changed` because someone edited a file manually, is idempotence broken?**  
Not necessarily. Actual state drifted from the target, so restoring it legitimately produces a change.

**5. When `--check --diff` passes cleanly, can you skip testing in staging?**  
No. Check mode only predicts part of the changes and does not guarantee real runtime behavior after deployment.

**6. What is the difference between a playbook and a runbook?**  
A playbook defines technical Ansible tasks to execute; a runbook defines operational decisions, preconditions, approvals, monitoring, recovery, and error handling.

A skilled Ansible engineer does not force **every** action into a playbook. They know when to use ad hoc commands for fast observation and targeted action, and when a change must be expressed as **desired state that can be reviewed, tested, re-run, observed, and tightly scoped**. That is the transition point from manual operations to consistent multi-machine configuration management.

## References

- [Ansible — Introduction to ad hoc commands](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html)
- [Ansible — Intro to playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
