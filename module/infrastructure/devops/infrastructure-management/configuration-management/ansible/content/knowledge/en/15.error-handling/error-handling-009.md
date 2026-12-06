# Halting Deployments with `any_errors_fatal` or `max_fail_percentage` in Ansible

When deploying configurations or new releases across multiple machines, an error on one host can affect the entire release. By default, Ansible stops subsequent tasks on the failing host while continuing on remaining healthy hosts. This behavior suits independent operations, yet it can be dangerous when all machines must reach a valid state together before advancing to the next stage.

Ansible provides two play-level control mechanisms: **`any_errors_fatal`** to stop upon the first critical error, and **`max_fail_percentage`** to stop when the failed host ratio exceeds an allowed threshold. Combined with **`serial`**, they enable phased rollouts and limit blast radius during incidents.

## Learning Objectives

After this lesson, you will be able to:

- Explain default behavior when a task fails on a host.
- Choose `any_errors_fatal` when any failure must block subsequent steps.
- Configure `max_fail_percentage` according to acceptable failure ratios.
- Calculate thresholds accurately and understand the **strictly greater than** rule rather than equal to the threshold.
- Combine `serial` with failure thresholds for rolling updates.
- Distinguish failed tasks, unreachable hosts, ignored tasks, and rescued errors.
- Design playbooks that stop safely, inspect outcomes, and plan rollbacks.

## 1. Default behavior when a task fails

By default, when a task returns `failed` on a host, Ansible stops running subsequent tasks on **that host**. Other hosts that have not failed continue the play. Consequently, a play can finish with some hosts succeeding and others failing.

```yaml
---
- name: Check and update multiple web servers
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Check service status
      ansible.builtin.command:
        argv:
          - /usr/local/bin/check-web
      changed_when: false

    - name: Update application
      ansible.builtin.command:
        argv:
          - /usr/local/bin/deploy-web
```

If `check-web` fails on `web02`, that host normally skips `Update application`; other hosts can continue. Default behavior does not automatically halt the entire web server group when one machine fails.

Determine beforehand: is one failing host acceptable while others proceed? Do all hosts need to finish one task before advancing? During rolling updates, what is the maximum failure ratio per batch? When halted, what state is the system in, and how can you resume or roll back?

## 2. Using `any_errors_fatal` when any error must stop

`any_errors_fatal: true` instructs Ansible to treat qualifying task errors as fatal for the entire play. When a task returns an error, Ansible finishes that task on hosts in the **current batch**, then stops play execution across all hosts. Subsequent tasks and subsequent plays in the playbook do not run.

```yaml
---
- name: Drain load balancers before maintenance
  hosts: load_balancers
  any_errors_fatal: true
  tasks:
    - name: Place load balancer into maintenance
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-maintenance
          - enable
      changed_when: true

- name: Maintain frontends once load balancers are ready
  hosts: frontends
  tasks:
    - name: Stop frontend for update
      ansible.builtin.service:
        name: frontend
        state: stopped
      become: true
```

If one load balancer host fails on the first task, Ansible finishes that task across hosts in the current batch and stops; the subsequent frontend maintenance play does not start. This fits when the initial step is a **prerequisite** for the entire workflow.

### 2.1. Setting policy at play or block level

At the play level, the policy applies broadly across play tasks:

```yaml
- name: Deploy application
  hosts: app
  any_errors_fatal: true
  tasks:
    - name: Check preconditions
      ansible.builtin.command: /usr/local/bin/preflight
      changed_when: false

    - name: Deploy
      ansible.builtin.command: /usr/local/bin/deploy
      changed_when: true
```

At the block level, you can scope the policy to a dependent group of operations:

```yaml
- name: Update critical component
  hosts: app
  tasks:
    - name: Steps that must succeed synchronously
      block:
        - name: Validate configuration
          ansible.builtin.command:
            argv: [/usr/local/bin/appctl, validate]
          changed_when: false

        - name: Apply migration
          ansible.builtin.command:
            argv: [/usr/local/bin/appctl, migrate]
          changed_when: true
      any_errors_fatal: true
```

Blocks express that contained steps require synchronized stopping. When combined with `rescue`, understand clearly which errors were handled and whether state was actually restored.

### 2.2. Current task on hosts in the batch still completes

`any_errors_fatal` does not necessarily kill running processes mid-task immediately. Ansible finishes the failing task on hosts belonging to the current batch; then the play stops for all hosts. With high `forks`, a task may already have started on many hosts before the controller receives the first error.

Therefore, do not view `any_errors_fatal` as an instant kill switch for already-launched OS processes. If the current task performs irreversible actions, design preflight checks, narrow `serial`, or split workflows into stages with explicit verification points.

### 2.3. When should you use it?

Suitable when even a single error makes subsequent steps unsafe:

- Cannot start upgrading frontends if load balancers failed to enter maintenance.
- Cannot continue cluster configuration if quorum checks fail.
- Cannot switch traffic if certificate or proxy config verification fails.
- Cannot run subsequent migrations if schema preparation fails.

Avoid applying it to unrelated, independent tasks. A non-critical info-gathering task may not need to halt an entire workflow just because one machine lacks data.

## 3. Using `max_fail_percentage` to cap failed host ratio

`max_fail_percentage` sets the percentage of hosts allowed to fail in a play. When the failure ratio **exceeds** this threshold, Ansible aborts the remainder of the play.

```yaml
---
- name: Rolling update web servers
  hosts: webservers
  serial: 10
  max_fail_percentage: 30
  tasks:
    - name: Check service before deploy
      ansible.builtin.command:
        argv: [/usr/local/bin/check-web]
      changed_when: false

    - name: Update web server
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true
```

With a 10-host batch, if more than 3 hosts fail, the play stops. If exactly 3 hosts fail (30%), the threshold has not been exceeded, so the play can continue per Ansible's error-handling rules.

### 3.1. The threshold must be exceeded, not equaled

This is a very important rule:

**Ansible aborts the play when the failure rate is strictly greater than `max_fail_percentage`, not when it equals the configured value.**

```text
Failure percentage (%) = failed hosts / hosts in batch x 100

Abort condition:
Failure percentage > max_fail_percentage
```

Example with a 4-host batch:

| Failed hosts | Rate | `max_fail_percentage: 50` | `max_fail_percentage: 49` |
| ---: | ---: | --- | --- |
| 0 | 0% | Continue | Continue |
| 1 | 25% | Continue | Continue |
| 2 | 50% | Continue because equal to 50% | Stop because 50% > 49% |
| 3 | 75% | Stop | Stop |
| 4 | 100% | Stop | Stop |

If the goal is to stop as soon as **2 out of 4 hosts** fail, set the threshold to `49`, not `50`.

With a 10-host batch, to stop when 3 hosts fail (30%), set `29`. If set to `30`, Ansible stops only when failures exceed 30%, meaning at least 4 hosts.

### 3.2. Calculating the threshold from acceptable host count

Suppose a batch has `N` hosts and you want to stop when at least `F` hosts fail. Because the condition checks for exceeding the threshold, set the threshold just below the target percentage:

```text
Target percentage = F / N x 100

Configured threshold < target percentage
```

Example with an 8-host batch, stopping when 2 hosts fail:

- Target percentage is 25%.
- Set `max_fail_percentage: 24`.
- When 2/8 hosts fail, 25% is greater than 24%, so the play aborts.

For small batches, calculate and test edge cases. Never round thresholds up if the business goal is stopping at a specific failure count.

## 4. Combining `serial` with failure thresholds in rolling deployments

`serial` divides hosts into batches; Ansible finishes the play on one batch before moving to the next. When combining `max_fail_percentage` with `serial`, the percentage is computed **per batch**, not across the entire inventory.

```yaml
---
- name: Rolling deploy by batch
  hosts: webservers
  serial: 4
  max_fail_percentage: 49
  tasks:
    - name: Put host into maintenance
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lbctl
          - disable
          - "{{ inventory_hostname }}"
      delegate_to: localhost
      changed_when: true

    - name: Update application
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true

    - name: Check service after deploy
      ansible.builtin.command:
        argv: [/usr/local/bin/health-check]
      changed_when: false
```

This is an illustrative structure; `lbctl` and `deploy-web` must be replaced with real tools featuring impact verification, validation, and rollback capability. Do not run the literal example on real systems unless those tools exist and are tested.

Suppose the inventory has 12 web servers and `serial: 4`:

```text
12 hosts
  |
  +-- Batch 1: 4 hosts --> finishes first
  |
  +-- Batch 2: 4 hosts --> starts only if batch 1 stayed within threshold
  |
  +-- Batch 3: 4 hosts --> starts only if batch 2 stayed within threshold
```

With `max_fail_percentage: 49`, a 4-host batch halts the play when at least 2 hosts fail. If batch 1 has only one failed host (25%), it has not exceeded 49%; Ansible finishes remaining hosts and advances to the next batch. If two hosts fail (50%), exceeding 49%, the remainder of the play is aborted.

**Threshold scope is the batch.** A single failure in a small batch produces a much higher percentage than the same failure in a large batch. Changing `serial` also alters how the failure policy behaves.

### 4.1. Using percentage or list values for serial

Beyond fixed integers, `serial` supports percentages:

```yaml
serial: "25%"
```

Or a list of batch sizes:

```yaml
serial:
  - 1
  - 5
  - 10
```

A list lets you start cautiously with one host, then scale up batch sizes on subsequent rounds. When pairing with failure thresholds, recalculate per batch size; the final batch may be smaller than preceding ones.

### 4.2. Choosing between the two mechanisms

| Requirement | Mechanism to consider |
| --- | --- |
| Even a single error in a critical task must stop the whole play | `any_errors_fatal: true` |
| Tolerate a few failures per batch but stop above a percentage | `max_fail_percentage` combined with `serial` |
| Deploy host-by-host, advancing only if the current batch passes | `serial: 1` or small batch with failure policy |
| A block's tasks must succeed synchronously before proceeding | `any_errors_fatal` at block or play level |
| Independent hosts where one failure does not affect others | Keep default behavior and handle results afterward |

Do not combine both keywords without a clear reason. If you do combine them, test against a staging inventory so operations teams understand the real stopping behavior.

## 5. What counts as a failed host?

Both mechanisms rely on the failure state Ansible records. Other keywords can change how Ansible evaluates a task.

### 5.1. `failed_when` defines business failures

A command may return non-zero while representing an acceptable business outcome. For example, `grep` returns 1 when no match is found:

```yaml
- name: Search for READY string
  ansible.builtin.command:
    argv:
      - grep
      - -F
      - --
      - READY
      - /var/tmp/app-status.txt
  register: readiness
  changed_when: false
  failed_when: readiness.rc not in [0, 1]
```

Here, codes 0 (found) and 1 (not found) are not marked failed; codes above 1 are errors. When using `failed_when`, stop thresholds react only to results Ansible marks as failed. Avoid accidentally turning genuine errors into successes.

Conditions in a `failed_when` list are joined with AND; if OR is needed, write an explicit expression using `or`.

### 5.2. `ignore_errors` can alter thresholds

```yaml
- name: Run command that might fail and ignore it
  ansible.builtin.command:
    argv: [/usr/local/bin/optional-check]
  ignore_errors: true
```

`ignore_errors: true` allows continuing past a `failed` task. Do not expect an ignored failure to trigger stop policies like an unhandled failure. If you must continue to gather data, register the result and handle it intentionally; avoid ignoring errors unconditionally and treating the recap as if every host succeeded.

### 5.3. Rescued tasks differ from unhandled failed tasks

A failure inside a block can be handled by `rescue`:

```yaml
- name: Deploy with error handling
  block:
    - name: Apply migration
      ansible.builtin.command:
        argv: [/usr/local/bin/appctl, migrate]
  rescue:
    - name: Record and recover
      ansible.builtin.debug:
        msg: "Migration failed; starting recovery procedure"
```

If `rescue` handles the failure cleanly, Ansible treats the block error as resolved for continuing execution. Still, a successful rescue does not prove the application returned to its original state. Verify recovery state; if recovery fails, raise a clear failure using `ansible.builtin.fail` or `assert`.

### 5.4. Unreachable hosts differ from normal failed tasks

When Ansible cannot connect to a host, the host is marked **UNREACHABLE** and normally dropped from active hosts. `ignore_errors` does not handle connection failures; changing behavior for unreachable hosts requires `ignore_unreachable`.

Do not assume task-failure mechanisms replace connectivity recovery. In operations, monitor both `failed` and `unreachable` counts and define explicit policies.

## 6. Designing a safe deployment stop workflow

A stop policy is only useful when pre- and post-failure steps are designed properly:

1. **Preflight:** verify inventory, versions, permissions, disk capacity, connectivity, and service preconditions.
2. **Select scope:** use `hosts`, `--limit`, and `serial` to define batches.
3. **Set error policy:** choose `any_errors_fatal` if zero errors are tolerated, or `max_fail_percentage` if a specific threshold exists.
4. **Controlled changes:** apply configuration or software per batch.
5. **Health check:** verify application readiness after changes, marking failures accurately with `failed_when` or `assert`.
6. **Advance decision:** allow the next batch only when the previous batch stays within threshold.
7. **Post-processing:** record updated, failed, and unreachable hosts, and decide whether to roll back or restore traffic.

### 6.1. Using `serial: 1` for canary deployments

A cautious approach deploys to one host first:

```yaml
- name: Canary deploy
  hosts: webservers
  serial: 1
  max_fail_percentage: 0
  tasks:
    - name: Deploy canary
      ansible.builtin.command:
        argv: [/usr/local/bin/deploy-web]
      changed_when: true

    - name: Health check canary
      ansible.builtin.command:
        argv: [/usr/local/bin/health-check]
      changed_when: false
```

With a single-host batch, one failure equals 100%, exceeding 0 and aborting the rest of the play. If the canary passes, Ansible moves to the next host. Ensure health checks truly measure readiness and deployment tasks can be re-run safely.

### 6.2. Stopping does not roll back automatically

When a play aborts, Ansible does not automatically revert changes already applied to prior hosts. For example, batch 1 deployed cleanly, batch 2 exceeded the threshold, batch 3 never ran; batch 1 remains on the new version.

Therefore, playbooks must track actual deployed versions and have a separate rollback procedure. Split workflows into plays or pipeline stages to drain traffic, deploy, check health, roll back upon threshold breach, and re-enable traffic only when checks pass.

Never place an unconditional rollback task at the end of a play assuming it always runs after an Ansible abort. When a play stops on a fatal error, subsequent tasks do not execute; rollback must be explicitly orchestrated and tested.

## 7. Practice on localhost: simulating failure policies

This lab uses `debug` and explicit failure conditions on localhost. It helps demonstrate syntax, yet with a single host it **cannot demonstrate multi-host batch percentage math**. Calculations are illustrated separately via tables and exercises.

### Step 1 — Observe error-ignoring behavior

```bash
mkdir -p ~/ansible-failure-threshold-lab
cd ~/ansible-failure-threshold-lab
```

Create `default.yml`:

```yaml
---
- name: Observe default task failure
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Trigger an intentional task failure
      ansible.builtin.debug:
        msg: "Simulate failure"
      failed_when: true
      ignore_errors: true

    - name: Subsequent task runs because error was ignored
      ansible.builtin.debug:
        msg: "Play continues"
```

Run:

```bash
ansible-playbook -i 'localhost,' default.yml
```

The first task is marked failed then ignored via `ignore_errors`; the second task still runs. This demonstrates flow, not a pattern for ignoring production failures.

### Step 2 — Observe `any_errors_fatal`

Create `fatal.yml`:

```yaml
---
- name: Stop play on task failure
  hosts: localhost
  connection: local
  gather_facts: false
  any_errors_fatal: true
  tasks:
    - name: Trigger intentional failure
      ansible.builtin.debug:
        msg: "This task fails"
      failed_when: true

    - name: This task must not run
      ansible.builtin.debug:
        msg: "If you see this line, investigate"
```

Run:

```bash
ansible-playbook -i 'localhost,' fatal.yml
```

Expectation: the play stops after the failed task; the second task does not run. Ansible returns a non-zero exit code for the failed run.

### Step 3 — Observe `max_fail_percentage`

Create `threshold.yml`:

```yaml
---
- name: Demonstrate failure threshold
  hosts: localhost
  connection: local
  gather_facts: false
  max_fail_percentage: 0
  tasks:
    - name: Trigger intentional failure
      ansible.builtin.debug:
        msg: "This host will fail"
      failed_when: true
```

With one host, the failure rate is 100%, which exceeds 0, so the play stops. A localhost lab cannot demonstrate 1/4 or 2/4 host failures; use a multi-host test inventory to verify batch math.

### Step 4 — Calculating batch thresholds

No live deployment is needed to practice the math:

- 4-host batch, stop when 2 hosts fail: set `49`.
- 5-host batch, stop when 2 hosts fail: target rate 40%, set `39`.
- 10-host batch, stop on the 3rd failing host: set `29`.
- 1-host batch, stop immediately if that host fails: set `0`.

Verify against the rule **actual rate strictly greater than threshold**.

### Step 5 — Multi-host test inventory (optional)

Use only test VMs/containers you manage. Create an inventory of four reachable hosts, and intentionally fail on exactly two hosts using a condition on a test group variable. Set `serial: 4` and compare:

- `max_fail_percentage: 50`: exactly two of four hosts failing equals 50%, so the threshold is not exceeded.
- `max_fail_percentage: 49`: two of four hosts failing exceeds 49%, so the play stops and does not advance to the next batch.

Never test by intentionally breaking production servers. Save the recap to inspect `failed`, `unreachable`, and `skipped` counts rather than relying solely on final summary messages.

## 8. Common pitfalls and resolutions

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Play keeps running when half the hosts fail with threshold 50 | Ratio equals threshold; Ansible requires strictly exceeding it | Lower threshold, e.g., `49` for 2/4 |
| Threshold set to 30 yet 3/10 failures continue | 30% equals threshold, not exceeded | Use `29` to stop upon 3 failures |
| Failure ratio behaves unexpectedly when changing `serial` | Threshold is evaluated per batch | Recalculate per batch size, including the final batch |
| One host fails yet others continue next tasks | Default behavior stops only the failing host | Use `any_errors_fatal` if one error must stop the whole play |
| `any_errors_fatal` does not interrupt task instantaneously | Current task completes on hosts in current batch | Keep tasks short with minimal side effects and proper batch sizes |
| Failure does not halt because of `ignore_errors: true` | Errors were ignored | Remove ignore or inspect results in an aggregate check task |
| Block failure does not stop as expected | `rescue` handled error and flow continued | Verify recovery; raise a new failure if recovery did not succeed |
| `UNREACHABLE` host not handled like a failed task | Unreachable is a separate connectivity state | Monitor unreachable and restore connectivity; consider `ignore_unreachable` where appropriate |
| Play stops yet earlier hosts stay on new version | Aborting does not roll back already-applied changes | Maintain dedicated rollback plays/pipelines and track version/state |
| Later tasks run despite unexpected command results | `failed_when` does not capture business failures accurately | Check `rc`/`stdout`/`stderr` and write exact failure conditions |
| A host fails in first batch yet next batch still runs | Threshold not exceeded or failure ignored/rescued | Inspect recap and batch failure ratio |

## 9. Checklist before using stop policies

1. Determine which errors must stop the entire play and which can be handled individually.
2. Verify `failed_when` so business exit codes are not misclassified.
3. Audit `ignore_errors`, `ignore_unreachable`, and `block/rescue` because they alter failure flow.
4. Pick `any_errors_fatal` for strict prerequisites; pick `max_fail_percentage` for rollout thresholds.
5. Recalculate thresholds per batch when using `serial`; remember the **greater than** rule.
6. Check `forks` and batch size to understand that the active task may already be running on multiple hosts.
7. Verify health checks truly measure readiness before advancing to the next batch.
8. Prepare rollback because aborting does not undo prior changes.
9. Track `failed` and `unreachable` separately in recaps and logs.
10. Test policies with a proportionally sized staging inventory before production.

## 10. Self-check questions

1. By default, how does a failing task on one host affect remaining hosts?
2. At what point does `any_errors_fatal: true` stop the playbook with respect to the current batch?
3. How does `max_fail_percentage` differ from `any_errors_fatal` in control intent?
4. For a 4-host batch, if you want to stop when 2 hosts fail, what threshold should you set? Why isn't `50` sufficient?
5. When `serial: 10` is set, is the failure rate calculated over the whole inventory or per batch?
6. If the final batch only has 2 hosts left, what should you watch out for when applying a percentage threshold?
7. How does `ignore_errors: true` affect threshold-based stopping?
8. Is an unreachable host identical to a regular failed task?
9. Why can a successful `rescue` alter the decision to continue the play?
10. When Ansible halts mid-rolling-update, do previously updated hosts automatically roll back?

**Suggested answers:** (1) The failing host stops subsequent tasks on itself; other hosts can continue. (2) Ansible completes the fatal task on hosts in the current batch, then stops the play across all hosts. (3) One stops on the first fatal error; the other stops when the failure rate exceeds a threshold. (4) `49`, because 50% only equals the threshold. (5) Per batch. (6) The same number of failing hosts yields a higher percentage. (7) Ignored failures may not trigger stop policies like unhandled failures. (8) No; unreachable is a distinct connectivity status. (9) The error is treated as handled inside the block so flow may continue; recovery must be verified. (10) No, a separate rollback workflow is required.

## References

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Strategies and execution control](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Playbook keywords: any_errors_fatal, max_fail_percentage, serial](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Blocks and error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
