# Using `until`, `retries`, and `delay` for Operations That Need Waiting

## 1. Lesson Objectives

In infrastructure configuration automation with Ansible, an operation may **not be ready immediately** even when earlier steps succeeded: a newly started service needs to load data, an API returns 503, a database is not yet accepting connections, or a newly provisioned VM is still booting. Checking once and stopping can cause the playbook to fail on a transient state. Conversely, retrying without limits can mask real failures and prolong deployment times.

This lesson belongs to the **Conditionals and Loops** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, connecting inventory, connections, playbooks, modules, Jinja2 variables, roles, and consistent multi-host operations. The focus is **bounded task retries**: `until`, `retries`, and `delay`.

After this lesson, you can:

1. Explain the exact roles of `until`, `retries`, `delay`, and `register`.
2. Read per-attempt results, success conditions, and the `attempts` field in a registered variable.
3. Write safe wait checks for HTTP health checks, check commands returning `rc`/`stdout`, and machine readiness.
4. Distinguish retries from `when`, `loop`, `wait_for`, `wait_for_connection`, and `async`/`poll`.
5. Set time limits, handle exhausted attempts, and avoid retrying unsafe state-changing operations.
6. Practice on `localhost` without needing cloud resources, network services, or remote target servers.

## 2. What Problems Do the Three Keywords Solve?

In Ansible, `until`, `retries`, and `delay` are **task keywords**. They control whether **Ansible re-executes the same task**, rather than being module-specific parameters of `command`, `uri`, or `service`.

| Keyword | Role | Example |
| --- | --- | --- |
| `until` | Termination condition expression; succeeds when evaluated to true | `until: probe.rc == 0` |
| `retries` | Maximum **total number of attempts** per current playbook syntax | `retries: 5` |
| `delay` | Seconds to wait **between attempts**, not before the first attempt | `delay: 3` |
| `register` | Captures task execution output for use in `until` and later tasks | `register: probe` |

Example:

```yaml
- name: Wait for readiness check command
  ansible.builtin.command:
    cmd: /usr/local/bin/check-readiness
  register: readiness
  until: readiness.rc == 0
  retries: 5
  delay: 3
  changed_when: false
```

This is a **real-environment example**: `/usr/local/bin/check-readiness` must exist, return exit code `0` when ready, and return non-zero when not ready. `changed_when: false` is appropriate only if the command truly **checks only** and changes nothing. When output exists, you can also check `stdout`, `status`, or other fields returned by the module.

Execution flow:

1. Ansible runs the task the first time **immediately** upon reaching it.
2. `register` receives that attempt's execution result.
3. Ansible evaluates the `until` expression against the new result.
4. If true, the task **finishes successfully** and moves to the next task.
5. If false and attempts remain, wait `delay` seconds and **re-execute the task**.
6. If the condition is still unmet after all attempts are exhausted, the task is marked **failed**; the play normally stops processing that host unless explicit error handling is configured.

```mermaid
flowchart TD
    A["Start task"] --> B["Run module/action"]
    B --> C["Update register variable"]
    C --> D{"Is until expression true?"}
    D -->|Yes| E["Task succeeds, proceed"]
    D -->|No| F{"Attempts remaining?"}
    F -->|Yes| G["Wait delay seconds"]
    G --> B
    F -->|No| H["Task failed: condition unmet"]
```

**Common misconception:** `until` does not mean "sleep until a timer expires." It **re-checks the same task**; `retries` caps attempt count, while `delay` puts a pause between attempts.

## 3. Proper Syntax: Keywords Belong at the Task Level

Distinguish the **module parameter mapping** from **task keywords**. In the example below, `uri.url` and `uri.method` are parameters of `ansible.builtin.uri`, whereas `register`, `until`, `retries`, and `delay` sit at the same level as the module name:

```yaml
- name: Wait for API to return HTTP 200
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    timeout: 3
  register: health
  until: (health.status | default(0) | int) == 200
  retries: 6
  delay: 5
```

If `until` is indented **inside** `ansible.builtin.uri:`, Ansible treats it as a module parameter and raises `Unsupported parameters`. Retry control keywords belong to the **task**, so keep them at the right YAML indentation level.

In `until:`, write a **pure Jinja2 expression** (like `health.status == 200`), without `{{ ... }}`. Declare `retries` and `delay` explicitly so reviewers can easily calculate the maximum wait time.

### 3.1. Default Values and Version-Dependent Behavior

According to the [Ansible Loops documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html):

- When using `until` without specifying counts, the defaults are **`retries: 3`** and **`delay: 5`**.
- With `retries: 5`, Ansible runs the task **at most 5 times**; `delay` applies between retry attempts.
- Starting in **Ansible Core 2.16**, if `retries` is set **without `until`**, Ansible can also retry until the task succeeds or attempts are exhausted. On older versions, `retries` without `until` does not behave this way.
- For clear intent and maintainability, **always declare `until` explicitly** for wait checks with specific readiness criteria.

> Version milestones matter because Ansible modules and core can be upgraded independently across laptops, CI runners, and Execution Environments. Check `ansible --version` in your execution environment before relying on newer behavior.

### 3.2. Counting Attempts and Calculating Wait Time

With `retries: 5` and `delay: 3`:

| Attempt | If unmet, what next? |
| --- | --- |
| 1 | Wait 3 seconds, then try attempt 2 |
| 2 | Wait 3 seconds, then try attempt 3 |
| 3 | Wait 3 seconds, then try attempt 4 |
| 4 | Wait 3 seconds, then try attempt 5 |
| 5 | If still unmet, task fails |

If the check itself takes negligible time, the total **wait between attempts** is at most **12 seconds**. The duration of **each module call**, connection setup, and Ansible overhead must be added on top. Thus `retries × delay` is not an exact calculation of total job timeout.

For example, an HTTP request with `timeout: 3` can spend up to 3 seconds per attempt in addition to `delay`. In pipelines needing strict duration budgets, bound **each attempt**, **attempt count**, and **overall job duration** to operational requirements.

## 4. Reading Results with `register` and `attempts`

`register` captures data returned after a module executes. Common fields include:

| Field | Typical Source | Meaning |
| --- | --- | --- |
| `result.rc` | `command`, `shell` | Command exit code, `0` typically means success |
| `result.stdout` | `command`, `shell` | Standard output; may contain readiness keywords |
| `result.stderr` | `command`, `shell` | Error output for diagnostics |
| `result.status` | `uri` | HTTP status code if request received a response |
| `result.json` | `uri` when response is valid JSON parsed by module | API health or metadata payload |
| `result.failed` | Execution result | Failure state determined by module/engine |
| `result.changed` | Execution result | Whether module reported a change |
| `result.attempts` | Task with retry and `register` | Number of execution attempts made by the task |

Example waiting for output containing `READY`:

```yaml
- name: Wait for readiness tool to return READY
  ansible.builtin.command:
    cmd: /usr/local/bin/check-readiness
  register: probe
  until: "'READY' in (probe.stdout | default(''))"
  retries: 5
  delay: 2
  changed_when: false

- name: Print attempt count on success
  ansible.builtin.debug:
    msg: "Ready after {{ probe.attempts }} attempts; output={{ probe.stdout }}"
```

If a command prints `READY` yet exits non-zero, checking only `stdout` may not reflect genuine success. For check tools with well-defined exit codes, verify **both exit code and content**:

```yaml
until: >
  (probe.rc | default(1) | int) == 0
  and 'READY' in (probe.stdout | default(''))
```

Some APIs return `200` on an endpoint while still in a `starting` state. In that case, checking status code alone is **insufficient**; also check JSON fields such as `ready` (if defined by the API contract).

### Final Result vs. Intermediate Information

Once the task succeeds, the `register` variable holds the **final result** along with `attempts`. It is **not** an array storing every response from every attempt. To observe intermediate attempts, run:

```bash
ansible-playbook -i 'localhost,' retry-lab.yml -vv
```

`-vv` typically displays `FAILED - RETRYING` notices; increasing verbosity lengthens logs and can expose sensitive data from modules. Limit logging of `stdout`/`stderr` when they contain tokens, passwords, or internal payloads.

## 5. Self-Contained Lab: Observing Exactly Three Attempts on `localhost`

The first lab requires no external services, SSH, cloud, or external scripts. Instead of waiting for a real API, we use **`ansible.builtin.debug`, which always succeeds**, and intentionally craft an `until` condition that becomes true only on the third attempt. This isolates the retry mechanism so it is easy to follow.

Create `retry-lab.yml`:

```yaml
---
- name: Practice until retries delay on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Simulate status check requiring three attempts
      ansible.builtin.debug:
        msg: "Checking simulated status"
      register: readiness_probe
      until: (readiness_probe.attempts | default(0) | int) >= 3
      retries: 4
      delay: 1

    - name: Verify three attempts ran
      ansible.builtin.assert:
        that:
          - readiness_probe.attempts == 3
          - readiness_probe is succeeded
        success_msg: "Condition ready after three attempts"
        fail_msg: "Attempt count did not match expectation"

    - name: Print final result
      ansible.builtin.debug:
        msg:
          - "Attempts: {{ readiness_probe.attempts }}"
          - "Final message: {{ readiness_probe.msg }}"
```

This is a **simulated condition using Ansible's attempt counter**, not a real service readiness check. `debug` changes no configuration, making it safe for learning without target host setup.

### 5.1. Check and Run

```bash
ansible --version

ansible-playbook -i 'localhost,' retry-lab.yml --syntax-check
ansible-playbook -i 'localhost,' retry-lab.yml --list-hosts

ansible-playbook -i 'localhost,' retry-lab.yml -vv
```

Expected behavior:

- The first task runs **three times**: the condition is unmet at `attempts=1` and `attempts=2`, and satisfied at `attempts=3`.
- Between unmet attempts, Ansible waits **1 second**.
- The `assert` task passes because `readiness_probe.attempts == 3`.
- Even though `retries: 4` permits up to four attempts, Ansible stops **early as soon as the condition holds**.

### 5.2. Test Exhausting Retries

Change the condition in the first task to:

```yaml
until: (readiness_probe.attempts | default(0) | int) >= 6
retries: 4
delay: 1
```

When re-run, the task gets at most four attempts, so it **cannot satisfy the condition** and reports `FAILED` once retries are exhausted. Subsequent tasks in the play normally do not run on that host. Restore `>= 3` before continuing the lab.

### 5.3. Why Does Using `register` Inside `until` Work?

Ansible captures the result **after each execution**, updates the registered variable, and then evaluates `until`. Therefore `readiness_probe.attempts` can be read immediately inside **the same task's** condition. This differs from accessing a `register` variable before the task starts: at that point the variable does not yet exist or may contain data from a previous context.

## 6. Real Scenario: Waiting for an HTTP Health Check to Become Ready

Suppose an application service on **each managed node** exposes `http://127.0.0.1:8080/health` and needs a few seconds to initialize. We use `ansible.builtin.uri` to check on **each node targeted by the play**:

```yaml
---
- name: Wait for application service on Linux machines
  hosts: app_servers
  gather_facts: false

  tasks:
    - name: Wait for health endpoint to return HTTP 200
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        timeout: 3
        return_content: false
      register: health
      until: (health.status | default(0) | int) == 200
      retries: 8
      delay: 5

    - name: Report attempts needed for endpoint readiness
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} healthy after {{ health.attempts }} attempts"
```

In this example:

- `app_servers` must exist in a real inventory. Here `127.0.0.1` is **each managed node's localhost**, because `uri` executes on that node; it is **not the control node's localhost**.
- If you need to check through a load balancer or from the control node, update the endpoint and deployment logic—for instance using `delegate_to: localhost` after verifying network paths and variable scoping.
- `uri.timeout: 3` is a **module parameter** capping connection/socket wait per request. `delay: 5` is a **task keyword** pausing between attempts.
- When the port is not yet open or the HTTP status is not right, `until` fails and Ansible retries within the limit.
- HTTP 200 **only proves the checked condition**; if the service contract requires JSON `ready=true`, validate that payload too.

If the endpoint returns JSON `{"ready": true}` and `uri`'s result exposes `json`, the condition can be made stricter:

```yaml
until: >
  (health.status | default(0) | int) == 200
  and ((health.json | default({})).get('ready', false) | bool)
```

An API can return `200` before being truly ready if `ready` is false; align with the service's health endpoint contract. In production, prefer **HTTPS with certificate verification**, protect authentication secrets, and keep tokens out of logs.

**Do not run this HTTP example as a standalone `localhost` lab** unless a real server is listening on port 8080. Section 5 already provides a runnable lab requiring no service.

## 7. Waiting for a Command Returning Exit Code 0 or Expected Content

`ansible.builtin.command` returns `rc`, `stdout`, and `stderr`. A read-only tool may use the convention `rc=0` when ready and `rc!=0` when not yet ready.

```yaml
- name: Wait for ready status from check script
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-readiness
      - --service
      - catalog
  register: readiness
  until: >
    (readiness.rc | default(1) | int) == 0
    and 'READY' in (readiness.stdout | default(''))
  retries: 6
  delay: 5
  changed_when: false
```

Advantage of `argv`: arguments are passed as a list, reducing spacing/quoting bugs. `command` **does not invoke a shell** and does not interpret `|`, `>`, or `&&`. If a check tool genuinely needs a shell, evaluate input risks and use `ansible.builtin.shell` carefully.

**Good wait conditions inspect actual desired state**, rather than merely waiting a fixed time. Waiting for `rc=0` and `stdout` containing `READY` is far more accurate than pausing 30 seconds and hoping the service started.

### What Happens Without `changed_when: false`?

`command` normally reports `changed: true` upon successful execution because Ansible cannot tell whether an arbitrary command modified anything. If the command **only checks status**, add `changed_when: false` so reporting is accurate. Only set this when you are **certain** the command has no side effects; never mask changes for package installs, migrations, or config updates.

## 8. Comparing with `when`, `loop`, and `async`

These keywords serve distinct purposes:

| Mechanism | When does it re-run? | Question it answers |
| --- | --- | --- |
| `when` | Does not retry; skips if false | **Should this task run at all?** |
| `loop` | Runs once per list element | **Which items should this operation process?** |
| `until` + `retries` + `delay` | Re-runs task until condition holds or retries run out | **Has a transient state reached the target condition?** |
| `async` + `poll` / `async_status` | Manages or tracks long-running background tasks | **Has a long-running job finished?** |
| `wait_for` / `wait_for_connection` | Dedicated module polling a condition internally | **Is the port/file/connection ready?** |

`when` decides **whether to execute the task**. When skipped, `until` has no module execution to retry. To wait for a value to change, **never use `when` alone**.

`loop` runs the task **for each item**. When combined with `until`, **each item gets its own retry loop**; different hosts or items may succeed or fail on different attempts.

`async` is meant for tasks that take a long time, such as package deployments or backups. It does not by itself verify **application readiness**. You usually need `async_status` or a follow-up readiness check after the job finishes.

### 8.1. `until` Combined with `loop`

Illustrative read-only example: checking health of two services. This assumes real endpoints, not a standalone lab:

```yaml
- name: Check readiness of each endpoint
  ansible.builtin.uri:
    url: "{{ item }}"
    method: GET
    timeout: 3
  loop:
    - http://127.0.0.1:8080/health
    - http://127.0.0.1:9090/health
  register: health_checks
  until: (health_checks.status | default(0) | int) == 200
  retries: 4
  delay: 2
```

Ansible applies `until` **per `item`**. Once the task completes, `health_checks.results` contains the list of results for executed items, unlike a non-looped task. One failing endpoint can fail **the entire looped task** even if the other endpoint succeeds.

Avoid combining a single `loop` over hundreds of hosts/endpoints with large `retries`. Total wait time multiplies by item count and host count. Group targets, set tight bounds, and prioritize critical service tiers.

### 8.2. `when` Combined with `until`

```yaml
- name: Wait for health only on hosts with application enabled
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
  register: app_health
  until: (app_health.status | default(0) | int) == 200
  retries: 5
  delay: 3
  when: app_enabled | default(false) | bool
```

If `app_enabled` is false, the task is **skipped** with zero retry attempts. If true, retry attempts begin. In real inventories, keep `app_enabled` consistent to avoid skipping the wrong machines.

## 9. When to Use `wait_for` or `wait_for_connection`?

`until` is flexible because it can inspect almost any module's output. However, certain wait patterns have dedicated modules.

### 9.1. Waiting for a Port or File with `ansible.builtin.wait_for`

When you only need to wait for **a TCP port to open**, use `ansible.builtin.wait_for`:

```yaml
- name: Wait for TCP port 5432 on managed node to open
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    state: started
    timeout: 90
    connect_timeout: 3
    delay: 0
    sleep: 2
```

Crucial distinctions:

- `wait_for.timeout` is the module's **total wait budget**, not a task `retries` count.
- `wait_for.delay` is the pause **before the first check starts**.
- `wait_for.sleep` is the interval **between internal polls** of the module.
- `wait_for.connect_timeout` bounds each TCP connection attempt.
- Setting `host: 127.0.0.1` checks from **the host executing the module**. To check a port from the control node or load balancer, use `delegate_to` and target the proper host.

Example waiting for a file to be created:

```yaml
- name: Wait for completion flag created by application
  ansible.builtin.wait_for:
    path: /var/run/myapp/ready.flag
    state: present
    timeout: 120
    sleep: 3
```

`wait_for` checks **file existence** or port reachability; it does not verify file contents are well-formed or that the application can serve requests. If a service exposes a JSON health endpoint, `uri` with `until` gives stronger criteria.

`wait_for` documentation covers POSIX targets; for Windows, see `ansible.windows.win_wait_for`.

### 9.2. Waiting for a New Machine to Become Controllable by Ansible

After provisioning a VM, SSH/WinRM or Python/PowerShell on the managed node may not be ready yet. In that phase, regular tasks report **UNREACHABLE** and have no module output like `rc` or `status` for `until` to evaluate reliably. Use **`ansible.builtin.wait_for_connection`**, which is designed to wait for Ansible connectivity:

```yaml
---
- name: Wait for newly provisioned machine and gather facts afterward
  hosts: new_servers
  gather_facts: false

  tasks:
    - name: Wait until management connection is usable
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 5
        timeout: 180

    - name: Gather facts once machine is ready
      ansible.builtin.setup:

    - name: Report machine ready
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} connected and gathered facts"
```

`wait_for_connection` uses Ansible's connection transport and performs an end-to-end check with `ansible.builtin.ping` or `ansible.windows.win_ping` depending on platform/connection. It is far better when the goal is verifying **Ansible can connect and execute modules on the host**, rather than merely checking an open TCP port.

Set `gather_facts: false` at the top of the play because if Ansible attempts fact gathering **before waiting for SSH/WinRM**, the play will fail before reaching the wait task.

### 9.3. Choosing the Right Mechanism

| Goal | Suitable Tool |
| --- | --- |
| Wait for HTTP 200 health or JSON ready | `uri` + `register` + `until` |
| Wait for read-only command returning `rc=0` or `stdout=READY` | `command` + `register` + `until` |
| Wait for TCP port to start accepting connections | `wait_for` |
| Wait for file to appear/disappear | `wait_for` |
| Wait for SSH/WinRM and module execution after provisioning | `wait_for_connection` |
| Wait for long-running background job status | `async` + `poll`/`async_status` |
| Simply pause for a fixed interval | `pause` or `wait_for` timeout, though this does not prove readiness |

**Prefer real condition checks** over a fixed `sleep`. Conditional waits can finish as soon as the system is ready and fail meaningfully upon timeout.

## 10. Handling Exhausted Retries

A job must clearly define **success** and **failure**. If `until` is still false after `retries` attempts, the task fails; do not turn that failure into unconditional success so the playbook keeps configuring an unready machine.

### 10.1. Reporting the Final Cause with `block`/`rescue`

```yaml
- name: Wait and report error when service is not ready
  block:
    - name: Check health endpoint repeatedly
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        timeout: 3
      register: health
      until: (health.status | default(0) | int) == 200
      retries: 5
      delay: 3

  rescue:
    - name: Display last health error
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Attempts: {{ health.attempts | default('unknown') }}"
          - "HTTP status: {{ health.status | default('unavailable') }}"
          - "Message: {{ health.msg | default('no message') }}"

    - name: Stop play on this host with clear error
      ansible.builtin.fail:
        msg: "Health endpoint not ready after retries"
```

This presents a readable error while **preserving failure state** via `ansible.builtin.fail`. If you only run `debug` inside `rescue` and let the play continue, Ansible treats the failure as recovered; only do that when deployment architecture genuinely provides a safe recovery path.

**Note:** `rescue` handles **task failures** within block scope; it does not handle **UNREACHABLE** connection errors, syntax errors, or inventory errors. For initial connectivity problems, prefer `wait_for_connection` and network diagnostics.

### 10.2. Role of `failed_when` and `changed_when`

`failed_when` defines the **failed** status of a module result; `changed_when` defines **changed** reporting. When used alongside `until`, keep in mind:

- Do not set `failed_when: false` unconditionally to hide errors. That can mark a task successful even when the health check never passed, especially without `until`.
- Do not set `ignore_errors: true` just to keep a job "green." It lets the play continue on an unready machine. If a controlled failure branch is needed, use `block`/`rescue` with explicit messages.
- For read-only tasks, `changed_when: false` keeps reporting accurate. For tasks that make changes, **do not hide `changed`** so idempotency reporting remains truthful.

### 10.3. Limits Across Multiple Hosts

When waiting across an entire `app_servers` group, each host retries independently. One machine may be ready after one attempt, another after several, and another may exhaust retries and fail. Never infer from one host's result that the whole group is ready.

Before production rollouts:

1. Check inventory and host patterns with `ansible-playbook ... --list-hosts`.
2. Tune `retries`, `delay`, module timeouts, and job limits to match SLOs and deployment windows.
3. Use `serial`/`throttle` when running across many hosts to avoid overloading APIs or services.
4. Retry only **idempotent** checks or operations with explicit anti-duplication keys.
5. Log final outcomes carefully; keep credentials, tokens, and sensitive `stdout`/`stderr` payloads out of logs.

## 11. Common Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `until` triggers `Unsupported parameters` | Placed `until` inside module mapping | Place `until` at the same level as module name |
| `until: readiness.rc == 0` says variable undefined | Forgot `register: readiness` or mismatched variable name | Add `register` on same task and verify actual module fields |
| Task stops right away despite `retries` | Missing `until` on older Ansible, or skipped via `when` | Check `ansible --version`; set `until` explicitly and inspect `when` |
| Task retries until hitting a huge timeout | `retries` too high, long `delay`, or large request timeout | Bound attempt count, delay, and per-request timeout |
| Service is unhealthy yet `until` passed | Checking only HTTP 200 while payload says `ready=false` | Check API contract and add required JSON/body assertions |
| Calling `until` encounters `UNREACHABLE` | Cannot connect to host to execute module | Use `wait_for_connection`; fix SSH/WinRM/inventory |
| `changed=true` on every `command` check | `command` cannot tell if command is read-only | Only for read-only commands, add `changed_when: false` |
| Job keeps deploying after timeout | `ignore_errors` or `rescue` masked the error | Fail explicitly or implement controlled recovery |
| Combining `until` with `loop` is unexpectedly slow | Each item runs its own retry loop | Multiply items × attempts; batch and limit concurrency |
| Logs expose token in health endpoint | Response/headers logged due to verbosity/debug | Use secrets management, `no_log` where appropriate, redact logs |
| Seeing `attempts=1` and thinking it failed | Condition succeeded on the first attempt | One attempt is optimal; no need to wait through all `retries` |
| `wait_for.delay` assumed to be interval between checks | Confusing module parameter with task keyword `delay` | For `wait_for`, use `sleep` for interval between checks |

## 12. Practice Exercises with Answers

### Exercise 1. Distinguishing the Three Keywords

What does the following task do?

```yaml
- name: Wait for READY status
  ansible.builtin.command: /usr/local/bin/check-readiness
  register: r
  until: r.rc == 0
  retries: 4
  delay: 2
```

**Answer:** Runs the command up to four attempts, waiting two seconds between failed attempts, stopping early once exit code equals 0; if retries are exhausted without `rc=0`, the task fails. `r` holds the final result and `attempts`. The command is hypothetical and only runs where the check tool exists.

### Exercise 2. Predicting Lab Attempt Count

In `retry-lab.yml`, we have `retries: 4`, `delay: 1`, `until: readiness_probe.attempts >= 3`. How many times does the task run assuming no unexpected errors?

**Answer:** Three times, because the third attempt meets the condition; there are two pauses between attempts, each one second long. `retries: 4` is an upper bound, not a requirement to run four times.

### Exercise 3. Choosing the Right Module

You are on a Linux controller and just provisioned a VM. SSH is not ready yet. Should you choose `uri` + `until` or `wait_for_connection`?

**Answer:** `wait_for_connection`, paired with `gather_facts: false` so fact gathering does not run prematurely. This module waits for Ansible connectivity and performs an end-to-end test, rather than checking only HTTP responses.

### Exercise 4. Waiting for an API with JSON Readiness

An endpoint returns `{"ready": false}` with HTTP 200 during startup, switching to `{"ready": true}` (still HTTP 200) a few seconds later. Why is `until: health.status == 200` insufficient?

**Answer:** Status 200 is already true from the start, so Ansible stops retrying before the application is actually ready. Check the JSON `ready` field after verifying the response parsed validly, e.g.:

```yaml
until: >
  (health.status | default(0) | int) == 200
  and ((health.json | default({})).get('ready', false) | bool)
```

### Exercise 5. Considering Retries on State-Changing Operations

A task calls an API to create an invoice, which might succeed on the server while the response times out. Should you add `retries: 10` and `until`?

**Answer:** **Do not retry blindly.** The endpoint may already have processed the request; resending could create duplicate invoices. You need API support for an **idempotency key**, a status lookup by request ID, or a read-only pre-check before deciding to retry. Retries are best suited for status checks or operations guaranteed to be idempotent.

### Exercise 6. Difference Between Two Types of `delay`

Both tasks below have `delay: 5`, yet how do their behaviors differ?

```yaml
- name: Retry task
  ansible.builtin.command: /usr/local/bin/check-readiness
  register: r
  until: r.rc == 0
  retries: 4
  delay: 5

- name: Wait for port to open
  ansible.builtin.wait_for:
    port: 8080
    delay: 5
    sleep: 2
    timeout: 60
```

**Answer:** `delay: 5` on the first task is a **task keyword** pausing five seconds between command executions. `delay: 5` inside `wait_for` is a **module parameter** pausing five seconds **before the very first port check**; `sleep: 2` controls the re-check interval inside `wait_for`.

### Self-Assessment Checklist

- [ ] I know `until` is the exit condition, `retries` caps attempt count, and `delay` waits between attempts.
- [ ] I place the three keywords and `register` **at the same indentation level as the module name**.
- [ ] I can explain why retries terminate early and how to read `result.attempts`.
- [ ] I check `rc`, `stdout`, HTTP `status`, or JSON responses matching the service's readiness contract.
- [ ] I do not use `until` as a replacement for waiting on **Ansible connectivity** to an unready host.
- [ ] I distinguish `wait_for.delay`, `wait_for.sleep`, task `delay`, and request `timeout`.
- [ ] I know a task fails when retries run out, how to report errors, and how to halt dangerous changes.
- [ ] I account for idempotency, API load, sensitive logs, and max duration before deploying across many machines.

## 13. Official References

1. [Ansible — Loops: Retrying a task until a condition is met](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `until`, `retries`, `delay`, `attempts`, Ansible Core 2.16+ behavior, and combining with `loop`.
2. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): definitions of task keywords `until`, `retries`, `delay`, `when`, `register`.
3. [`ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP status, JSON response, and per-request timeout.
4. [`ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): `argv`, `rc`, `stdout`, and limits of non-shell execution.
5. [`ansible.builtin.wait_for` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): waiting on ports/files, `delay`, `sleep`, and `timeout`.
6. [`ansible.builtin.wait_for_connection` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): waiting for SSH/WinRM and module execution capability.
7. [Ansible — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): using `block` and `rescue` for task errors.
8. [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html): running and tracking long jobs with `async`/`poll`.

**Guiding Principle:** Use `until` to wait for **an observable condition** to change, bound it with `retries` and `delay`, verify outcomes via `register`, and fail explicitly when thresholds are exceeded. Across multiple managed nodes, prefer side-effect-free checks and choose dedicated wait modules when appropriate.
