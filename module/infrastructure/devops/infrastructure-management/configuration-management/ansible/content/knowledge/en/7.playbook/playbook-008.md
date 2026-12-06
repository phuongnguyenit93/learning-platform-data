# Reading `PLAY RECAP` and Distinguishing Execution Success from Desired State

## 1. Why Is `PLAY RECAP` Important Yet Insufficient?

Ansible automates multi-machine configuration using **inventory**, connections, **playbooks**, modules, and Jinja2 variables. Operators often finish a run by glancing at `PLAY RECAP`. This summarizes execution outcomes **per host**: how many tasks were recorded as successful, changed, skipped, failed, or unreachable.

However, there are two distinct questions:

1. **Did the playbook execute successfully according to the conditions Ansible checked?** The answer comes from task statuses, error states, exit codes, and `PLAY RECAP`.
2. **Is the system actually in the desired state and meeting operational requirements?** Answering this also requires checking resources, configuration, services, application behavior, and which hosts were targeted.

A playbook with `failed=0` can still configure the wrong environment, run a command that fails to achieve the author's intent, or omit application health verification. Conversely, `changed>0` does not prove the application is ready.

**Lesson goal:** accurately read `PLAY RECAP` metrics, spot scenarios where counters can mislead, and build **post-deployment verification** steps to confirm the system reached the desired state. This is especially valuable when running the same playbook across many hosts, reusing roles/collections, using handlers, previewing changes, and running Ansible in CI/CD.

## 2. Reading a Typical `PLAY RECAP`

Suppose a playbook configures Nginx on two hosts. At the end of the run, the terminal might show:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=5  changed=2  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
web02.example.internal : ok=5  changed=0  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
~~~

These are **hypothetical results for learning how to read recaps**, not data collected from a live playbook. Formatting varies across Ansible versions and callback plugins, yet the standard counters mean:

| Field | Practical Interpretation | What Cannot Be Inferred Alone |
|---|---|---|
| `ok` | Count of task outcomes recorded by Ansible as successful on the host, including changed tasks | Does not mean all business requirements were verified |
| `changed` | Count of task outcomes where the module/task condition **reported a change** | Not the number of files, packages, config lines, or resources modified; does not guarantee changes are correct |
| `unreachable` | Number of times the host could not be reached via the connection plugin during the run | Does not prove the host is powered off or the entire network is down |
| `failed` | Count of failure outcomes **not handled as continuing/recovered** in the run summary | `failed=0` does not rule out ignored errors, rescued failures, or business-logic flaws |
| `skipped` | Count of task outcomes not executed due to conditionals, tags, check mode, or skip mechanisms | Does not mean the task's desired state was met |
| `rescued` | Count of failures handled by `block`/`rescue` blocks | Does not guarantee post-recovery state meets requirements |
| `ignored` | Count of errors explicitly ignored, e.g., via `ignore_errors: true` | Does not make a failed operation successful operationally |

Common points of confusion:

- `ok` and `changed` **are not mutually exclusive task sets**. A task that completes and reports a change is normally counted in both `ok` **and** `changed`. Therefore, never add `ok + changed` to get total successful tasks.
- Counters are **per host**, not a count of machines in a group or physical modifications. A single task with a loop, retries, or handlers may produce counts that do not map one-to-one to YAML lines visible in the file.
- `gather_facts`, handlers, and tasks pulled via roles/imports/includes can appear in output and counters depending on how they execute.
- A host missing from the recap may simply **not have been selected** by `hosts:`/`--limit`, rather than having a connection failure. Always cross-check against the target host list.

From the example above, you can conclude: in that illustrative run, neither host had connection errors or unhandled task failures recorded; `web01` had two changed outcomes while `web02` had none. **There is not enough evidence** to claim Nginx serves the right content, has secure configuration, or has a working backend application.

## 3. Understanding the `PLAY` / `TASK` / `RECAP` Sequence

During a run, Ansible typically prints the play name and each task:

~~~text
PLAY [Configure web servers] ******************************************

TASK [Gathering Facts] ***********************************************
ok: [web01.example.internal]

TASK [Install Nginx] *************************************************
changed: [web01.example.internal]

TASK [Ensure Nginx is running] ***************************************
ok: [web01.example.internal]

PLAY RECAP ***********************************************************
web01.example.internal : ok=3  changed=1  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

Three common result labels in logs:

- `ok: [host]`: task succeeded, typically reporting no change.
- `changed: [host]`: task succeeded and Ansible recorded `changed=true`; also counted as successful.
- `fatal: [host]: FAILED!` or `UNREACHABLE!`: task failed or host could not be reached; inspect root cause before drawing conclusions about that host.

`PLAY RECAP` is an **end-of-run summary**, not a substitute for inspecting individual task errors. If `failed=1`, scroll up to examine the task name, host, `msg`, `rc`, `stdout`/`stderr`, and relevant conditions. Never look only at the failure count and guess the cause.

## 4. Distinguishing Result Types

### 4.1. `ok`: Task Reported Completion

Consider a task checking the hostname:

~~~yaml
- name: Read machine hostname
  ansible.builtin.command: hostname
  register: host_result
  changed_when: false
~~~

`changed_when: false` is appropriate because the intent is **reading** information. If the command succeeds, the task normally logs `ok`; that only means `hostname` ran cleanly per Ansible's check. It does not prove the hostname matches naming standards, DNS is valid, or the machine fulfills its inventory role.

To verify desired rules, **compare the output against acceptance criteria**:

~~~yaml
- name: Ensure hostname matches expected value
  ansible.builtin.assert:
    that:
      - host_result.stdout == expected_hostname
    fail_msg: "Host hostname does not match expected_hostname"
~~~

`expected_hostname` must hold the right value per host, e.g., from managed inventory/`host_vars`. The `assert` task is a meaningful check; if the condition fails, the playbook fails rather than merely "succeeding at reading hostname".

### 4.2. `changed`: Ansible Reports Impact, Not Correctness

With a state-declarative module:

~~~yaml
- name: Ensure application directory exists
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

If the directory did not exist or metadata differed, the module typically updates it to match the declaration and returns `changed=true`. If already compliant, re-running typically returns `ok`/`changed=false`. This is the **idempotent** behavior of the task within the module's scope and current conditions.

With an arbitrary command:

~~~yaml
- name: Display application version
  ansible.builtin.command: /usr/local/bin/myapp --version
~~~

`command` typically reports `changed` whenever executed, even if it only prints a version. Adding `changed_when: false` makes statistics reflect the read-only nature:

~~~yaml
- name: Display application version
  ansible.builtin.command: /usr/local/bin/myapp --version
  changed_when: false
~~~

Conversely, deliberately adding `changed_when: false` to a command that modifies files **only hides the reporting signal**, without making the operation idempotent. A run with `changed=0` does not prove zero external side effects occurred.

### 4.3. `failed` and `unreachable`: Two Distinct Problem Layers

`failed` generally indicates **the task reached execution/evaluation and failed**, such as a missing package, command returning non-zero, failed assertion, or service failing to start. `unreachable` indicates Ansible could not communicate via the connection plugin, e.g., wrong host, port, SSH authentication, or host key mismatch.

Typical case:

~~~text
fatal: [web01.example.internal]: UNREACHABLE! => {"msg": "Failed to connect ..."}
~~~

Before retrying, check inventory, DNS/address, port, SSH host keys, SSH user, and credentials. **Do not** disable host key verification merely to silence warnings.

Another case:

~~~text
fatal: [web01.example.internal]: FAILED! => {"msg": "Could not find the requested service"}
~~~

Here, connectivity progressed beyond SSH; check the service name, service manager, installed packages, and OS environment. A single task failure can stop subsequent tasks on that host, leaving the machine in a **partially deployed state**.

### 4.4. `skipped`: Not Running Does Not Mean Compliant

Example:

~~~yaml
- name: Install Nginx on Debian/Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts.os_family == "Debian"
~~~

This task can be `skipped` on hosts outside the Debian family. That makes sense if the role has another branch for RHEL packages; if no fallback branch exists, a host could **never get configured**. To verify coverage, cross-check `when` conditions, tags, host lists, and OS requirements.

In check mode, tasks lacking simulation support can also be skipped. Looking solely at `failed=0` and `skipped>0` without investigating can fool you into thinking every requirement was evaluated.

### 4.5. `ignored` and `rescued`: Handled Errors Still Require Consequence Review

Example of intentionally ignoring an error:

~~~yaml
- name: Run optional auxiliary diagnostic tool
  ansible.builtin.command: /usr/local/bin/optional-diagnostic
  register: diagnostic_result
  ignore_errors: true
  changed_when: false
~~~

If the tool is missing or exits non-zero, the task increments `ignored` and the play continues. Whether this is acceptable depends on context: ignoring a non-essential diagnostic is fine, whereas **ignoring an essential package installation failure** just to get `failed=0` is not.

With `block`/`rescue`:

~~~yaml
- name: Attempt operation and recover on failure
  block:
    - name: Run update
      ansible.builtin.command: /usr/local/bin/appctl update
  rescue:
    - name: Run designed rollback operation
      ansible.builtin.command: /usr/local/bin/appctl rollback
~~~

This is a conceptual example assuming `appctl` supports `update`/`rollback` and reliable rollback logic. If the task in `block` fails yet `rescue` succeeds, Ansible records `rescued` and does not count it as an unhandled failure at the end of the run. **Still verify the application after rollback**: successful `rollback` execution does not guarantee the older version works or data remains consistent.

## 5. Three Distinct Conclusions

To avoid over-relying on `PLAY RECAP`, distinguish three conclusions:

| Conclusion | Required Evidence | Counterexample |
|---|---|---|
| **Command/playbook finished** | Process completed with exit status and recap | Playbook finished but targeted 1 host instead of 10 |
| **Tasks succeeded per Ansible** | Zero unhandled errors on target hosts; review `failed`, `unreachable`, `ignored`, `rescued`, and logs | `command` task returned 0 yet tool failed to apply intended change |
| **Desired state is satisfied** | Explicit checks on packages, files, services, configs, endpoints, and business criteria across **the right hosts/targets** | Nginx is running, yet website returns HTTP 503 or serves old config |

Recap numbers are **evidence about the execution process**. Proving desired state requires combining them with independent checks or explicit acceptance assertions.

For example, `ok=8 changed=0 failed=0 unreachable=0` across all web servers is a good sign of repeatable execution, yet could also happen if tasks were read-only, masked with `changed_when: false`, or declared the wrong desired state. Conversely, `changed=2` after an authorized deployment is completely normal when those two changes were expected.

## 6. Complete Example: Configuring Nginx and Verifying State

Suppose the inventory has a `web` group of Ubuntu/Debian machines, the control node has working SSH access, and the account can escalate privileges with `sudo`. Operational goals:

- The `nginx` package must be installed.
- The `nginx` service must be running and enabled on boot.
- HTTP at `http://127.0.0.1/` on **each web host** must return status `200`.

Playbook `nginx-verify.yml`:

~~~yaml
---
- name: Configure and verify Nginx on web servers
  hosts: web
  become: true
  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Ensure Nginx is running and enabled on boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Verify web server serves HTTP successfully
      ansible.builtin.uri:
        url: http://127.0.0.1/
        method: GET
        status_code: 200
      register: http_check
      become: false
      changed_when: false
      retries: 5
      delay: 2
      until: (http_check.status | default(0)) == 200
~~~

Here, requiring `HTTP 200` makes sense only if your application/Nginx is designed to serve that exact URL. Another app might require checking `/health`, TLS validation, headers, response body, or access through a load balancer. `127.0.0.1` is the loopback address **of each managed node**, because `uri` executes on the target host (unless delegated otherwise).

Suppose on the first run Nginx was not installed yet. An **illustrative possible output**:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=4  changed=2  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
web02.example.internal : ok=4  changed=1  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

Why can `ok=4` appear when the playbook lists three main tasks? By default Ansible also runs `Gathering Facts` before declared tasks, and that step is counted in the recap when it succeeds. `changed` counts reflect initial state prior to the run. Package/service updates report changes; the `uri` task sets `changed_when: false` because it **only checks HTTP**.

From this output, you can conclude:

1. All listed modules/checks were recorded as successful by Ansible on both hosts.
2. Nginx was requested to be installed/started via state modules; local HTTP returned 200 when checked by the playbook.
3. You still cannot claim external users can reach the site via DNS, load balancer, or firewall, nor that business logic works properly. Broader claims require testing the real user request path.

If configuration stabilizes and re-running the same playbook and inventory yields:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=4  changed=0  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
web02.example.internal : ok=4  changed=0  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

that is a **good sign of repeatable convergence**. Even stronger evidence comes from post-verification tasks passing and real operational criteria being validated.

### Adding Content Validation When HTTP 200 Is Not Enough

Suppose `/health` returns JSON structured as `{"status":"ok"}`. You can validate the payload too:

~~~yaml
- name: Call application health endpoint
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: health
  changed_when: false

- name: Confirm application is ready
  ansible.builtin.assert:
    that:
      - health.json is defined
      - health.json.status | default('') == 'ok'
    fail_msg: "Health endpoint did not return status ok"
~~~

This snippet applies only when **your application's actual contract** defines that endpoint, port, and JSON schema. An HTTP 200 returning an HTML error page or unexpected payload should not count as passing merely because `uri` did not fail.

## 7. Exit Codes and Results in CI/CD

When running:

~~~bash
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal'
~~~

CI/CD pipelines commonly rely on the **exit status** of `ansible-playbook` to decide pass/fail. Normally exit code `0` means Ansible finished without run-failing errors; non-zero codes indicate syntax, task, connection, or other error conditions per Ansible's exit codes.

**Exit code 0 is still not full proof that the system is in the desired state**. For example:

- `ignore_errors: true` can let a play continue after a task failure.
- `block/rescue` can catch a failure and let the run end cleanly.
- `failed_when: false` can mark a failing command as non-failing.
- Tasks might only cover a subset of hosts due to `hosts:`, `--limit`, `when`, or tags.
- The playbook might lack checks for real operational criteria.

Therefore, pipelines should require **appropriate exit code + expected host set + passing assertions/health checks** before considering a change successful.

In CI environments, task/event outputs can also be saved in machine-readable formats via callback plugins or Ansible orchestration tools. Avoid relying solely on fragile text parsing of a specific console callback, as screen layout can vary across settings, plugins, and versions.

## 8. When Is `changed=0` Truly a Good Signal?

Ansible is designed to express desired state via modules supporting **idempotency**. Given the same resources and conditions, after one successful run, re-running typically requires no further changes.

~~~mermaid
flowchart TD
    A["Declare desired state"] --> B["Run playbook on target hosts"]
    B --> C["Read PLAY RECAP and task output"]
    C --> D{"Any errors or missed hosts?"}
    D -->|"Yes"| E["Investigate, fix, re-run with control"]
    D -->|"No"| F["Post-verify configuration and live behavior"]
    F --> G{"Meets acceptance criteria?"}
    G -->|"No"| H["Fix requirements/tasks or environment"]
    G -->|"Yes"| I["Re-run to observe idempotence"]
    I --> J["changed=0 usually signals convergence"]
    J --> K["Continue monitoring drift and health"]
~~~

To treat `changed=0` as meaningful evidence, at least these conditions must hold:

1. The playbook actually targeted the **intended hosts and resources**.
2. State-managing tasks ran rather than being skipped or having failures hidden unintentionally.
3. `changed_when` logic accurately reflects real changes; modules support genuine state detection.
4. The prior run applied the desired state, and no significant drift occurred before the re-run.
5. Acceptance criteria are directly verified via state-reading modules, `assert`, or appropriate application tests.

For example, `changed=0` on a playbook containing only `debug` or `command` tasks with `changed_when: false` **tells you nothing** about whether configuration is right. Even an idempotent playbook can declare the **wrong goal**: converging on an unsuitable config is still "convergence", not operational success.

### Drift After Execution

Suppose Ansible enforced `state: started` on Nginx and someone later stopped the service. `PLAY RECAP` from the previous run still reads `failed=0` and possibly `changed=0`, yet the machine's **current state** has changed. Ansible normally detects and repairs drift only on the next run or when triggered by another system.

Hence a recap is a **snapshot at execution time**, not a permanent guarantee that state stays valid forever. In production, pair Ansible with continuous monitoring and appropriate configuration schedules.

## 9. Check Mode: Predicted Outcomes Are Not Applied Outcomes

To preview changes:

~~~bash
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' \
  --check --diff
~~~

`--check` asks supporting modules to report **predicted changes** without performing normal modifications; `--diff` displays differences where supported. Thus in check mode, `changed=2` means **two tasks predict changes are needed**, not that the system was updated.

Do not over-interpret `PLAY RECAP` from check mode:

| Check-Mode Result | Cautious Interpretation |
|---|---|
| `changed>0` | Tasks predict changes are required; not yet applied |
| `changed=0` | Checkable tasks report no changes needed; tasks may still be skipped or lack check-mode support |
| `skipped>0` | Determine whether tasks skipped due to conditions or check-mode limitations |
| `failed>0` | Check or simulation error; sometimes caused by missing state from unapplied earlier tasks |
| `failed=0` | Does not prove a real run will succeed or endpoints remain healthy afterward |

Suppose a playbook has one task creating a file and a second task reading it. In check mode, the first task only predicts creating the file without writing it, causing the second task to fail or skip. That is not necessarily a bug a real run would hit; conversely, check mode does not uncover every error that occurs during actual writes.

Therefore, follow the safe sequence: **verify target hosts → syntax/check/diff aware of limitations → real run → post-run verification → monitoring**. Never substitute check-mode results for production post-deployment verification.

## 10. Scenarios Where `PLAY RECAP` Can Mislead

| Scenario | What Recap May Look Like | Accurate Conclusion |
|---|---|---|
| Running `echo` via `command` without `changed_when` | `changed=1 failed=0` | Command ran and reported changed; no configuration verified |
| Putting `changed_when: false` on a data-writing command | `changed=0 failed=0` | Reporting is distorted; data may still have changed |
| Ignoring failure of an essential package install with `ignore_errors` | `failed=0 ignored>0` | Run encountered an ignored error; cannot conclude package is installed |
| Check task runs only when `ansible_facts.os_family == 'Debian'` | `skipped>0 failed=0` on non-Debian host | That host may remain unchecked or unconfigured |
| Playbook mistakenly targets staging instead of production | All selected hosts show `failed=0` | Execution succeeded on the **wrong scope** |
| Service runs yet application returns HTTP 503 | `failed=0` without an HTTP check | Must verify application behavior, not just service status |
| Running `--check` | `changed>0 failed=0` | Predictions only; changes have not been applied |
| `block` triggers rollback in `rescue` and rollback succeeds | `rescued>0`, possibly zero unhandled failures | Post-recovery state still requires verification |
| Host shows `unreachable>0` | Tasks could not run on that host | Never treat that host as configured or verified |
| Second run shows `changed=0` with wrong desired config | "Clean" recap | System converged to the wrong state; independent acceptance checks needed |

A key reporting habit: instead of writing "100% deployment success because failed=0", state explicitly **which hosts were processed**, **which conditions were checked**, **what exceptions occurred**, and **what remains unverified**.

## 11. Verification Workflow Before Declaring Success

When operating a playbook that can affect multiple machines, proceed in order:

1. **Define the goal:** write verifiable criteria, e.g., "Nginx is running, enabled at boot, `/health` returns 200, and JSON status is ok".
2. **Confirm scope:** select the right inventory, groups, and `--limit`; run `ansible-playbook -i inventory.ini nginx-verify.yml --list-hosts` to confirm each play's hosts.
3. **Pre-change checks:** run `--syntax-check`, then `--check --diff` where modules support it, and review tasks that may skip.
4. **Canary run on a small subset:** apply to one canary host, check per-task errors, and verify application health.
5. **Run on approved scope:** use the right inventory/commit/variables; guard environment variables and sensitive inputs.
6. **Read the full recap:** check every expected host against `ok`, `changed`, `failed`, `unreachable`, `skipped`, `rescued`, `ignored`, and exit code.
7. **Post-verify each host and the service:** verify files, modes, packages, services, and endpoints against criteria; test external traffic through load balancers when required.
8. **Monitor post-deployment:** watch monitoring thresholds, handle drift, and record any remaining hosts and remediation plans.

When combining multiple roles/collections, place final acceptance checks at the system boundary. Do not assume that because each role individually reported `ok`, the integrated service works properly.

### Sample Staged Verification Commands

~~~bash
# 1. Check syntax
ansible-playbook -i inventory.ini nginx-verify.yml --syntax-check

# 2. Confirm exact hosts in this rollout wave
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' --list-hosts

# 3. Preview predicted changes (if supported by modules)
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' --check --diff

# 4. Apply changes and run post-verification steps
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal'
~~~

Note these commands use illustrative inventory/hosts. The `uri` step expects an active endpoint behaving as specified; the check itself will fail if the endpoint does not exist even if the service started. When defining post-verification criteria, align them with the application's contract.

## 12. Self-Assessment: Reading Recaps and Making Decisions

### Scenario A — Tasks Changed with No Errors

~~~text
web01 : ok=7 changed=3 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Question:** Can you already conclude the service is ready for end users?

**Hint:** Not yet. You only know Ansible recorded task completion on the host with three reported changes. You still need readiness checks and end-to-end user path verification.

### Scenario B — No Changes

~~~text
web02 : ok=7 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Question:** Why is this a good sign for an idempotent configuration playbook, yet insufficient proof?

**Hint:** Resources may already match declared state. However, tasks might be read-only, misconfigured with `changed_when`, targeted at the wrong host, or declaring an incorrect desired state.

### Scenario C — An Ignored Error

~~~text
web03 : ok=6 changed=1 unreachable=0 failed=0 skipped=0 rescued=0 ignored=1
~~~

**Question:** Can this host be grouped under "zero errors" solely because `failed=0`?

**Hint:** No. Locate the ignored task, why `ignore_errors` was set, and its impact on the final goal. If an essential package step failed, treat it as incomplete and remediate.

### Scenario D — Unreachable Host

~~~text
web04 : ok=0 changed=0 unreachable=1 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Question:** Has this host's configuration been verified?

**Hint:** No. Check host keys, DNS/IP, SSH user, access/ports, and connectivity. Never read `failed=0` as success when `unreachable>0`.

### Scenario E — Check-Mode Run

~~~text
web05 : ok=6 changed=2 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
~~~

**Question:** If `--check` was passed on the CLI, what does `changed=2` mean?

**Hint:** Likely two **predicted** changes from modules supporting check mode; you cannot conclude two real changes were applied. Clarify why a task skipped, run for real under an approved workflow, and verify state afterward.

### Synthesis Questions

1. Does `ok=5` and `changed=2` mean seven tasks succeeded on the host? Why or why not?
2. A playbook shows `failed=0` but `rescued=1`: what details should you inspect before reporting success?
3. Give two examples of acceptance criteria that `PLAY RECAP` cannot prove directly.
4. When re-running a playbook with the same configuration, what does `changed=0` suggest about idempotence? What conditions invalidate that inference?
5. Why should you run `--list-hosts` before concluding all production machines were processed?

**Brief Suggested Answers:** (1) No; changed tasks are normally counted within `ok`. (2) Initial failing task, recovery action taken, and post-recovery verification results. (3) E.g., endpoint returning 200 with schema-valid JSON, and user traffic succeeding through the load balancer. (4) Suggests convergence to declared state; invalidated if tasks skipped, masked `changed`, or declared the wrong state. (5) Recap reflects only hosts that participated in the run, not proof that they match the entire intended production fleet.

**Operational Takeaway:** `PLAY RECAP` answers "What did Ansible record during this run?". Answering "Is the system in the desired state?" requires combining target host verification, task intent, exception review, post-deployment checks, and concrete operational criteria.
