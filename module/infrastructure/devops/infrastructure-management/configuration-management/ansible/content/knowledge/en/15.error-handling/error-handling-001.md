# Distinguishing Task Errors, Unreachable Hosts, and Syntax Errors in Ansible

When running a playbook across multiple machines, a single error message is not enough to conclude what went wrong with the system. Ansible may have connected successfully but the module failed to execute; it may have failed to establish SSH/WinRM to the host; or the playbook may contain invalid YAML so no tasks were executed at all.

These three situations have **different points of occurrence, symptoms, and handling approaches**:

- **Task error (`failed`):** Ansible executed the task and received a failure result, or the `failed_when` condition evaluated the result as a failure.
- **Unreachable host (`unreachable`):** Ansible could not communicate with the host via the required connection plugin to run the task.
- **Syntax/parse error:** Ansible could not parse the playbook, YAML, task structure, or loaded content; execution may stop before any task runs.

This lesson belongs to the **Error Handling** chapter of the Ansible infrastructure configuration automation module. You will learn how to read task statuses and recaps, classify root causes, use `block/rescue/always`, `failed_when`, `ignore_errors`, and `ignore_unreachable`, verify connectivity, and run syntax checks before deploying. The goal is to handle errors intentionally, preserve evidence, and avoid turning a failing run into a false success report.

## 1. Three error types occur at three different stages

```text
               Run ansible-playbook
                         │
                         ▼
             Parse YAML / playbook / task
                         │
             ┌───────────┴───────────┐
             │                       │
         Parse error            Parse succeeded
             │                       │
             ▼                       ▼
      Stop before task      Select host from inventory
                                     │
                                     ▼
                           Establish connection
                                     │
                       ┌─────────────┴─────────────┐
                       │                           │
                 Cannot connect             Connected successfully
                       │                           │
                       ▼                           ▼
                  UNREACHABLE                 Execute module
                                                   │
                                      ┌────────────┴───────────┐
                                      │                        │
                                  Succeeded               Task failed
                                      │                        │
                                      ▼                        ▼
                                     OK                    FAILED / rescue
```

| Type | Playbook parsed? | Connected to host? | Task executed? | Common symptoms |
| --- | --- | --- | --- | --- |
| Syntax error | Not completed | Not applicable | Usually not started | `ERROR!`, YAML error, parse error |
| Unreachable host | Yes | No | Cannot execute module on that host | `UNREACHABLE!`, `unreachable=1` |
| Task error | Yes | Usually yes | Yes | `FAILED!`, `failed=1` |

This is a classification by primary stage. Within the same run, different hosts can encounter different error types; a single playbook can also have both failed tasks and unreachable hosts. You need to inspect the specific task and host rather than inferring from a single summary line.

## 2. Understanding task statuses and PLAY RECAP

Ansible displays each task's result on each host and a `PLAY RECAP` section at the end. Illustrative example:

```text
PLAY RECAP ********************************************************
web01 : ok=3  changed=1  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
web02 : ok=2  changed=0  unreachable=1  failed=0  skipped=0  rescued=0  ignored=0
web03 : ok=2  changed=1  unreachable=0  failed=1  skipped=0  rescued=0  ignored=0
```

| Field | Meaning |
| --- | --- |
| `ok` | Number of task results processed successfully, including tasks requiring no changes |
| `changed` | Number of task results reporting state changes |
| `unreachable` | Number of results where the host could not be reached for execution |
| `failed` | Number of tasks marked as failed |
| `skipped` | Number of tasks skipped by conditions, tags, or execution mechanisms |
| `rescued` | Number of failed tasks handled by a `rescue` section |
| `ignored` | Number of errors ignored via the corresponding ignore mechanism |

These counters help identify problematic hosts but do not replace detailed error messages. A host with `failed=0` but `unreachable=1` has still not been deployed successfully.

**Do not confuse Ansible status with application health.** A service task may complete while the endpoint is still returning errors; conversely, `changed=0` does not prove configuration is correct if the task uses `changed_when` incorrectly. For critical services, add health checks, metrics, or independent verification queries outside the recap.

## 3. Syntax errors: caught before tasks run

Syntax errors occur when Ansible cannot read or parse the playbook/task properly. Common causes:

- Incorrect YAML indentation, using tabs, or misplaced colons.
- `tasks`, `handlers`, `vars`, or `block` placed at the wrong indentation level.
- Missing quotes or YAML values parsed into unexpected data types.
- Incorrect module name or invalid parameter structure.
- Invalid Jinja2 expression at a parse-time evaluated position.
- `include` or `import` pointing to a nonexistent file or a loaded file containing syntax errors.

Invalid YAML example:

```yaml
---
- name: Install tools
  hosts: webservers
  tasks:
    - name: Install curl
      ansible.builtin.package:
      name: curl
        state: present
```

The `name` field is indented at the wrong level relative to `ansible.builtin.package`. Correct structure:

```yaml
---
- name: Install tools
  hosts: webservers
  tasks:
    - name: Install curl
      ansible.builtin.package:
        name: curl
        state: present
```

### Checking syntax without executing tasks

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
```

The `--syntax-check` flag instructs Ansible to parse and validate the playbook structure without running deployment tasks. This step should be placed in CI or executed before modifying systems.

You can add scope verification steps:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks
```

`--list-hosts` shows which machines the host pattern selects; `--list-tasks` shows the list of tasks Ansible intends to run. They are useful for reviewing scope, though they do not replace syntax checking or environment testing.

### Why `block/rescue` cannot catch syntax errors

`block/rescue/always` is an error-handling mechanism within the **task execution flow**. If the playbook cannot be parsed, Ansible never reaches the block to invoke `rescue`. Therefore, you cannot use a block to catch YAML parse errors in the same file containing that block. Fix the content, then re-run `--syntax-check` and an appropriate linter.

**Syntax checks do not guarantee everything will succeed at runtime.** They do not fully verify runtime variables, permissions, connectivity, repositories, target machine paths, or application behavior.

## 4. Task errors: module was called, but the result failed

A task error occurs when Ansible executes the task and the result is marked `failed`. Possible causes include:

- A package is missing from the repository or the package manager returns an error.
- The destination file lacks write permissions.
- The module receives invalid parameters or cannot find the resource.
- A command returns a non-zero exit code.
- `failed_when` evaluates the result as a failure.
- Configuration validation fails or the service fails to start.

Example checking a required file:

```yaml
- name: Check required configuration file
  ansible.builtin.command: test -f /etc/catalog/catalog.yml
```

If the file does not exist, `test` returns a non-zero exit code and the task is marked failed. This may be the right outcome if the file is truly mandatory; if the file is optional, express the condition accordingly.

### Host removal from the remainder of the play after a task error

By default, when a task fails on a host, Ansible removes that host from executing subsequent tasks in the play. Other hosts can continue. The playbook does not automatically roll back tasks completed prior to the failure.

For example:
- `web01` installs the package successfully.
- `web02` installs the package successfully, but template rendering fails.
- `web03` can still execute subsequent tasks if there is no global stop policy.

Design state to be re-runnable, identify failed hosts, and record changes that occurred before the failure point.

## 5. Accurately defining `failed_when` and `changed_when`

For `command`/`shell` modules, Ansible normally relies on the exit code to determine failure. When a program has its own convention, you can explicitly describe the condition.

Example:

```yaml
- name: Check sync status
  ansible.builtin.command: /usr/local/bin/catalog-sync --status
  register: sync_status
  changed_when: false
  failed_when: sync_status.rc not in [0, 2]
```

Suppose the tool returns:
- `rc=0`: operating normally.
- `rc=2`: out-of-sync state, but not a check error.
- Any other code: an actual error.

This is a convention of a hypothetical tool; replace it with actual documentation and observed results. `changed_when: false` is appropriate because `--status` is read-only. For commands that mutate data, do not set `changed_when: false` just to make the recap look clean.

### Multiple conditions in `failed_when`

When using a list of conditions, the expressions are combined with **AND** logic:

```yaml
- name: Check tool result
  ansible.builtin.command: /usr/local/bin/catalog-check
  register: check_result
  changed_when: false
  failed_when:
    - check_result.rc != 0
    - "'FATAL' in check_result.stdout"
```

The task is marked failed only when **both conditions** are true. If you want it to fail when either condition occurs, write an explicit `or` expression:

```yaml
failed_when: check_result.rc != 0 or 'FATAL' in check_result.stdout
```

Choose the logic according to the program's contract. A wrong expression can allow critical errors to slip through or halt the playbook despite a valid outcome.

## 6. Difference between `ignore_errors` and `ignore_unreachable`

These two keywords handle two different result types:

| Keyword | What does it ignore? | What it does not solve |
| --- | --- | --- |
| `ignore_errors: true` | A task that executed and returned a failed result | Unreachable hosts, syntax errors, or pre-execution parse errors |
| `ignore_unreachable: true` | Host unreachable results on the applicable task | Syntax errors or regular failed tasks |

Example ignoring an optional tool:

```yaml
- name: Check a tool that may not be installed yet
  ansible.builtin.command: /usr/bin/optional-tool --version
  register: optional_version
  changed_when: false
  failed_when: false
```

This snippet only makes sense if the absence of the tool is an acceptable situation and subsequent tasks have branching logic. In the example, `failed_when: false` already changes the failure definition; adding `ignore_errors` would be redundant. A better approach is usually checking whether the package/file exists or setting a failure condition matching the tool's contract.

Example temporarily ignoring an unreachable host:

```yaml
- name: Check a host that may be under maintenance
  ansible.builtin.ping:
  ignore_unreachable: true
```

An unreachable host cannot magically execute subsequent tasks; Ansible still has no connection to run modules. The keyword controls how Ansible handles the unreachable result for subsequent execution scope. If the goal is to recover the host, fix the connectivity root cause and consider re-enabling the host in a later play.

**Do not use ignore by default.** Ignoring errors can be valid for optional probing steps; for installations, configuration, security, or mandatory checks, it can leave deployments in an inconsistent state while the pipeline continues.

## 7. Unreachable hosts: identifying and investigating `UNREACHABLE`

Unreachable means Ansible could not communicate with the host via the connection plugin or could not complete the required connection operation. Common causes:

- DNS does not resolve or `ansible_host` is incorrect.
- Host is powered off, rebooting, offline, or blocked by routing/firewall.
- SSH/WinRM is not listening or using the wrong port.
- Incorrect user, private key, password, or authentication method.
- Host key mismatch during SSH identity verification.
- Issues with proxy/bastion/jump host.
- Remote environment or privilege escalation timing out.
- Missing Python or components needed for modules; some of these cases may be reported as task/module failures rather than pure connection errors.

Example output:

```text
web02 | UNREACHABLE! => {
    "changed": false,
    "msg": "Failed to connect to the host via ssh: Connection timed out",
    "unreachable": true
}
```

This is neither a syntax error nor an executed `apt`/`service` module failure. Investigate the connection path first.

### Investigation steps from the control node

Inspect the inventory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --host web02
```

Verify `ansible_host`, `ansible_port`, `ansible_user`, the connection plugin, and key path if declared.

Test Ansible connectivity:

```bash
ansible -i inventories/staging/hosts.yml web02 \
  -m ansible.builtin.ping -vvv
```

`ansible.builtin.ping` is not an ICMP ping; it tests Ansible's ability to connect and run a module on the host. `-vvv` provides more detailed connection logs. Output may contain internal details, so control access to logs.

If using SSH, you can test independently:

```bash
ssh -vvv -i ~/.ssh/ansible_deploy deploy@web02.example.net
```

This command is only appropriate if SSH policy allows it and the address/user/key match the inventory. Do not disable host key checking or downgrade SSH security just to turn an error into a successful connection.

### Recovering a host after unreachable

The workflow should be:

1. Fix the root cause: DNS, routing, firewall, SSH service, key, user, or bastion.
2. Verify connectivity independently from the control node.
3. In an appropriate playbook, use the mechanism to clear failed host state for subsequent plays if truly needed.
4. Re-run the required tasks with explicit inventory and `--limit`.
5. Verify state on the host rather than relying solely on the host reappearing in the recap.

Ansible provides a meta action:

```yaml
- name: Re-enable failed/unreachable hosts for subsequent plays
  ansible.builtin.meta: clear_host_errors
```

`meta: clear_host_errors` clears the failed/unreachable status so the host is considered again in subsequent plays of the run. It **does not fix DNS, start SSH, or establish a successful connection on its own**. External conditions must be resolved before the host can execute tasks.

For persistent connections, you may need to close the current connection so a new one is established next time:

```yaml
- name: Reset persistent connection
  ansible.builtin.meta: reset_connection
```

`reset_connection` closes persistent connections so Ansible opens a fresh connection when needed; it does not replace fixing networking or authentication.

## 8. Handling errors with `block`, `rescue`, and `always`

These three sections help group tasks and define actions when a task **fails during execution**:

- `block`: groups the primary tasks.
- `rescue`: runs when a task inside the block encounters a rescuable failure.
- `always`: runs after block/rescue regardless of whether the block succeeded or failed, suitable for required logging or cleanup.

Example:

```yaml
---
- name: Deploy application with error handling branch
  hosts: appservers
  become: true

  tasks:
    - name: Update application
      block:
        - name: Render configuration
          ansible.builtin.template:
            src: catalog.yml.j2
            dest: /etc/catalog/catalog.yml
            owner: root
            group: root
            mode: '0640'
            validate: '/usr/local/bin/catalog --check-config %s'

        - name: Restart catalog service
          ansible.builtin.service:
            name: catalog
            state: restarted

        - name: Check local endpoint
          ansible.builtin.uri:
            url: http://127.0.0.1:8080/health
            status_code: 200

      rescue:
        - name: Record failed deployment host
          ansible.builtin.debug:
            msg: "Deployment failed on {{ inventory_hostname }}; investigation required."

        - name: Keep result in failed state
          ansible.builtin.fail:
            msg: "Unable to confirm catalog application is operating normally."

      always:
        - name: Log completion of check flow
          ansible.builtin.debug:
            msg: "Finished deployment flow on {{ inventory_hostname }}"
```

This example only illustrates control flow. The `rescue` task calls `fail` so the run still ends with an error after logging. If you want the error treated as recovered so execution continues, design the rescue branch to actually restore state, verify it again, and only then exit rescue without raising a new error.

### What rescue does not do

`rescue` is not a general-purpose try/catch:

- YAML/parser errors prevent the playbook from starting execution, so the block cannot rescue them.
- Unreachable hosts are not equivalent to regular failed tasks and are not a reliable rescue case.
- Errors outside the block are not handled by this block.
- Failures inside a rescue task can cause the host to remain failed.
- Files or services modified before the failure point are not automatically rolled back.

If you need clear success/failure state tracking, record the cause and rescue outcome using variables or an approved logging system. Do not just use `debug` and let the pipeline mistakenly assume deployment completed.

## 9. Controlling error scope across the play and rollout

By default, an error on one host does not necessarily stop all other hosts. Several keywords control this behavior:

| Mechanism | Scope | Meaning |
| --- | --- | --- |
| `any_errors_fatal: true` | Play | Stops the play on remaining hosts when a fatal error occurs according to Ansible rules |
| `max_fail_percentage` | Play/batch | Stops when the percentage of failed hosts exceeds the configured threshold |
| `serial` | Play | Splits hosts into batches; affects execution cadence and error handling |
| `ignore_errors` | Task | Ignores certain failed task results |
| `ignore_unreachable` | Task or play | Ignores unreachable host handling per the keyword |
| `block/rescue` | Task group on host | Executes handling branch when a task inside the block fails |

Example stopping a rollout on error:

```yaml
---
- name: Rolling deployment with error control
  hosts: webservers
  become: true
  serial: 2
  any_errors_fatal: true

  tasks:
    - name: Update web configuration
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        validate: '/usr/sbin/nginx -t -c %s'
      notify: Reload nginx

    - name: Check web service
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

This is an error-control example, not a complete production workflow. `any_errors_fatal` does not automatically revert changes on already-completed batches; `serial` does not automatically drain hosts from a load balancer; local health checks do not replace user-perspective checks. Prepare backups/versioning, proper health checks, and recovery plans.

`max_fail_percentage` is useful when a bounded failure rate is acceptable, but you must understand how it is calculated and how it interacts with `serial`. Set thresholds based on service capacity and fault tolerance, not arbitrarily.

## 10. Choosing verification tools by error type

| Goal | Tool | What it helps verify |
| --- | --- | --- |
| Parse/syntax | `ansible-playbook --syntax-check` | Playbook structure can be parsed |
| Host scope | `ansible-inventory --graph`, `--list-hosts` | Selected hosts/groups |
| Module connectivity | `ansible ... -m ansible.builtin.ping` | Connection and ability to run modules on hosts |
| Detailed logs | `-v`, `-vv`, `-vvv` | Additional task/connection troubleshooting info |
| Predict changes | `--check --diff` | Simulation within what modules support |
| Quality checks | `ansible-lint` | Style rules and various Ansible-specific issues |
| Business verification | Health checks, APIs, metrics, app tests | Whether the application works as required |

Preflight workflow:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible -i inventories/staging/hosts.yml webservers \
  -m ansible.builtin.ping

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web01 --check --diff
```

Read output in sequence:

1. Does the inventory contain the right hosts/groups?
2. Does the playbook parse successfully?
3. Does the host pattern select the right machines?
4. Can the control node connect to the hosts?
5. Do the modules support check mode and predict changes accurately?
6. After running for real in staging, does the service meet business requirements?

`--check` does not guarantee every task is fully simulated. For instance, a package installation task will not actually create files needed by a later task; `command`/`shell` modules also have limitations. `--diff` can expose passwords, tokens, or sensitive configuration data; enable it only when scope and logs are controlled.

## 11. Reading logs and tracing root causes

A task result typically includes useful fields:

- `msg`: error message or result description.
- `rc`: command return code when provided by the module.
- `stdout`, `stderr`: standard output and standard error of the program.
- `exception`: exception details in certain results/modules.
- `invocation`: module invocation details when output/debug displays them.
- `unreachable`: indicator that the host could not be reached.

Example task capturing command output:

```yaml
- name: Check catalog configuration syntax
  ansible.builtin.command: /usr/local/bin/catalog --check-config
  register: config_check
  changed_when: false
  failed_when: config_check.rc != 0

- name: Display message if check passes
  ansible.builtin.debug:
    msg: "{{ config_check.stdout }}"
```

If `rc` is non-zero, the task fails and subsequent tasks on that host do not run by default. Do not print output if it could contain secrets or internal information.

Verbose mode for investigation:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml -vvv
```

`-vvv` is helpful when troubleshooting SSH, interpreter discovery, module transfer, or invocation. Do not enable high verbosity by default in public logs because it can reveal paths, usernames, hostnames, arguments, and internal data.

### Protecting secret logs

`no_log: true` can prevent Ansible from displaying task data in normal output, but it is not a comprehensive security measure for all logging, custom callbacks, or active debugging. Do not place secrets in command lines, task names, displayed URLs, or `debug`; use Ansible Vault/secret managers and restrict access to logs.

## 12. Common handling mistakes and how to avoid them

| Inappropriate handling | Why it is wrong | Use instead |
| --- | --- | --- |
| Using `ignore_errors` to skip SSH timeouts | That is an unreachable error, not a normal task failure | `ignore_unreachable` if truly acceptable, then fix connectivity |
| Using `block/rescue` to catch YAML errors | The parser stops before running the block | `--syntax-check`, fix YAML, lint |
| Ignoring all errors so the play continues | Can leave the system in a half-configured state | Classify errors, verified rescue, or stop |
| `failed_when: false` on mutating commands | Masks real errors and skews the recap | Define conditions based on the tool's contract |
| Looking only at `failed=0` | Hosts may still be unreachable or tasks skipped | Check unreachable, skipped, ignored, host scope, and health checks |
| Re-running the entire fleet right after a failure | May repeat side effects or widen impact | Identify failed hosts/tasks, scope with `--limit`, verify idempotence |
| Disabling SSH host key checking to make errors go away | Reduces protection against server spoofing | Update/verify `known_hosts` properly |
| Using `meta: clear_host_errors` without fixing networking | Host is brought back into scope but still cannot connect | Fix DNS/network/SSH first, then re-enable |
| Assuming rescue automatically rolled back | Rescue only runs the tasks you define | Write intentional rollback tasks and verify |
| Enabling `force_handlers` in every play | Handlers may run after errors when state is unsafe | Enable only when consequences and validation are understood |

## 13. Hands-on exercises and self-check questions

### Exercise 1: Identifying the three error types

In a lab environment you manage, prepare a playbook:

```yaml
---
- name: Practice error classification
  hosts: lab
  gather_facts: false

  tasks:
    - name: Successful task
      ansible.builtin.debug:
        msg: "Starting check"

    - name: Intentionally failing task
      ansible.builtin.command: /bin/false

    - name: Task after failure
      ansible.builtin.debug:
        msg: "This task normally does not run on a failed host"
```

Run the playbook and observe `failed`. Add `block/rescue/always` to record the error and explain how the recap changes.

Create a copy in the lab with invalid YAML indentation and run `--syntax-check`; determine why no tasks executed. Restore the syntax after testing.

Disconnect a lab host from the network or use an unreachable address/port in a test inventory; run the ping module to observe `UNREACHABLE`. Do not intentionally block connectivity to the control node or production machines.

### Exercise 2: Distinguishing the two ignore keywords

Create two independent tasks in the lab:
- One task that runs but returns a non-zero exit code.
- One task targeting an unreachable lab host.

Try `ignore_errors: true` on the first task and `ignore_unreachable: true` on the second task. Compare outputs to see they are not interchangeable. Afterward, remove the ignore keywords and determine the accurate status the pipeline should report.

### Exercise 3: Verified error handling

1. Write a playbook with a `block` containing file rendering and service restart in the lab.
2. Use `validate` to check the configuration file before replacing it.
3. Add a health check task after restart.
4. Trigger a controlled health check failure.
5. In `rescue`, record the cause and execute the designed recovery steps.
6. After recovery, verify the file and service genuinely returned to a valid state; do not merely print a success message.
7. Use `always` to log completion of the check flow.

Only perform intentional failure steps in a lab or authorized environment. Do not attempt to break SSH connectivity or corrupt configurations in production.

### Self-check questions

**1. How does `FAILED` differ from `UNREACHABLE`?**  
`FAILED` means the task executed but failed per the module result or `failed_when`. `UNREACHABLE` means Ansible could not connect to the host to execute the task.

**2. Does `ignore_errors: true` ignore SSH timeouts?**  
No. SSH timeouts are usually unreachable; the relevant keyword is `ignore_unreachable` if ignoring is intentional.

**3. Can `block/rescue` catch YAML parse errors?**  
No. The YAML/playbook must parse before Ansible can execute tasks in the block.

**4. Why should you run `--syntax-check` before deploying?**  
To detect many parse/structural errors before tasks have a chance to modify systems.

**5. Does `meta: clear_host_errors` fix networking issues?**  
No. It clears failed/unreachable status so the host is reconsidered in subsequent plays; actual connectivity issues must still be fixed.

**6. When `failed_when` is a list of multiple expressions, how are they combined?**  
Conditions in a list are combined with AND logic. If you want any one of multiple conditions to trigger failure, write an explicit OR expression.

**7. Does `rescue` running mean the deployment succeeded?**  
No. Rescue only indicates the error-handling branch ran. You must verify post-recovery state and explicitly decide whether the run should count as succeeded or failed.

**8. Is `failed=0` enough to conclude the entire fleet was processed?**  
No. You must check `unreachable`, `skipped`, `ignored`, the initial host target set, and health checks. An unreachable host may have zero failed tasks yet remain unmanaged.

Good error handling in Ansible begins with **classifying the right error at the right stage**. Syntax errors should be caught before running; task errors should be controlled with conditions and verified recovery branches; unreachable errors should be investigated at the connection layer before re-enabling hosts. Combining clean inventories, pre-deployment checks, safe logging, and idempotent re-run strategies helps bring playbooks back to a consistent state while preserving evidence of what occurred.

## Official References

- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html#verifying-playbooks)
- [Ansible — Blocks: error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible — ansible-playbook command line](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
