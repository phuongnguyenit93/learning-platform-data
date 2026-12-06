# Choosing Verbosity Levels and Capturing Controlled Output

> **Chapter:** Diagnostics  
> **Module Scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — automating infrastructure configuration with Ansible via inventory, connections, playbooks, modules, and Jinja2; organizing roles and collections, protecting secrets with Vault, verifying changes, and operating multiple machines consistently.

## 1. Why Does Ansible Diagnostics Require Output Control?

A Linux management playbook runs on a laptop but fails in AWX with `UNREACHABLE`. Someone suggests adding `-vvvv` and sending the entire log to a chat channel. This may capture useful SSH details, but it can also expose internal hostnames, SSH key paths, variables, request bodies, or sensitive information through log storage systems.

The goal of diagnostics is not to **print as much as possible**, but to **collect enough evidence to identify the root cause with minimal impact and minimal sensitive data**.

Ansible provides multiple sources of diagnostic information:

- **Verbosity** via `-v`, `-vv`, `-vvv`, `-vvvv` increases the level of detail displayed.
- **Task results** and recap: `ok`, `changed`, `failed`, `unreachable`, `skipped`.
- **Inventory and effective configuration:** hosts, groups, connection plugins, variables, and runtime.
- **Callback plugins:** display stdout, write logs, or forward data to external systems.
- **Check/diff mode:** preview changes for modules that support it, sometimes including sensitive content.
- **Surrounding systems:** SSH/WinRM, cloud APIs, AWX Job Events, CI logs, service logs, and execution environments (EE).

This lesson guides how to choose verbosity, capture output, protect secrets, and establish a **reproducible investigation workflow**.

### Learning Objectives

After completing this lesson, you will be able to:

1. Select a verbosity level suited to the error type rather than enabling the highest level out of habit.
2. Distinguish between `ansible.builtin.debug`, `ANSIBLE_DEBUG`, verbosity, and callbacks.
3. Read the recap accurately, distinguishing connection errors from execution errors and skipped tasks.
4. Validate inventory, syntax, collections, and effective configuration before test runs on hosts.
5. Write read-only diagnostic playbooks, limit hosts, and output only non-sensitive fields.
6. Collect logs in access-restricted storage without exposing secrets in CI/AWX or tickets.
7. Combine `no_log`, `diff: false`, callback review, Vault, and RBAC.
8. Write evidence-backed incident reports, verify after fixing, and clean up logs per retention policies.

## 2. Escalating Verbosity from Low to High

The `-v` or `--verbose` flag makes Ansible output more information. More `v`s increase the level of detail; `-vvv` is verbosity level 3.

| Level | Typical Information Shown | When to Use | Risks / Limitations |
|---|---|---|---|
| Default | Play/task names, results, and recap | Routine jobs, initial error check | May lack connection details |
| `-v` | Partial task results and more detailed messages | Module errors, variables, task state | May print metadata or module output |
| `-vv` | Additional orchestration/execution details | Hard to understand why a task skipped or its result | More logs, must limit scope |
| `-vvv` | Usually adds transport, module execution, and Python interpreter details | SSH, privilege escalation, Python/module transport | May expose paths, hostnames, and runtime data |
| `-vvvv` | Deeper connection details, often useful for SSH | Hard-to-reproduce transport errors in lab/canary | Very verbose logs, unsuitable for broad enabling |
| Higher than `-vvvv` | Specialized level depending on Ansible version and plugin | Only when justified by investigation requirements | No guarantee of additional useful information |

**Note:** There is no immutable convention guaranteeing that each level prints the exact same fields across all `ansible-core` versions. Output also depends on connection plugins, callbacks, modules, and the execution environment.

### 2.1. Rules for Escalating Diagnostics

~~~mermaid
flowchart TD
    A["Failed job: read default recap"] --> B{"Enough to identify error class?"}
    B -->|Yes| C["Fix root cause and verify"]
    B -->|No| D["Run on lab/canary with -v or -vv"]
    D --> E{"Transport/connection error?"}
    E -->|Yes| F["Increase to -vvv; use -vvvv only if needed"]
    E -->|No| G["Inspect selected task/vars/runtime"]
    F --> H["Save minimal evidence, control logs"]
    G --> H
    H --> C
~~~

A single `-vvv` run on **one** canary is better than `-vvvv` across 500 production machines. Once the root cause is identified, lower the verbosity back to normal.

### 2.2. Scope-Limiting Command Examples

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -v

# Only increase when transport inspection is needed, after securing log storage.
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -vvv
~~~

These hostnames are examples. If `--limit` does not match any host in the inventory or the play's `hosts` pattern, the playbook runs against zero hosts; this is **different from an SSH failure**.

## 3. Distinguishing Verbosity, Debug Tasks, Debug Mode, and Callbacks

| Mechanism | Nature | Proper Usage |
|---|---|---|
| `-vvv` | CLI flag requesting more output for the run | Enable only when specific diagnostics are needed |
| `ansible.builtin.debug` | Playbook module that actively prints values/messages | Print only an allowlist of approved fields |
| `ANSIBLE_DEBUG=1` or `debug = True` | Ansible runtime-level debugging | Avoid in production: can expose data despite `no_log` |
| `stdout_callback` | Controls how primary results are formatted | Use security-reviewed callbacks |
| `callbacks_enabled` | Enables additional callbacks | Review destinations, transmitted data, and retention |
| `log_path` or `ANSIBLE_LOG_PATH` | Writes Ansible output to a file | Enable only with managed file permissions and log lifecycle |

### 3.1. A `debug` Task Can Expose More Than `-vvvv`

Correct when printing classified/approved data:

~~~yaml
- name: Safe diagnostic message
  ansible.builtin.debug:
    msg:
      - "Host: {{ inventory_hostname }}"
      - "Connectivity check completed."
~~~

Incorrect in environments with credentials:

~~~yaml
# WRONG: do not use on variables containing credentials or restricted metadata.
- name: Print all variables on the host
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
~~~

`hostvars` may contain passwords, tokens, private data, Vault-decrypted variables, or internal infrastructure details. Do not print raw `vars`, `hostvars`, `ansible_facts`, or `register` variables to shared channels without verifying their contents.

### 3.2. `ANSIBLE_DEBUG` Is Riskier Than Another `-v`

Controller-level debug mode can output detailed internals beyond normal output protections. Ansible documentation warns that debug mode can leak sensitive data even when `no_log` is set. Do not enable `ANSIBLE_DEBUG=1` in production just to get extra lines.

If deep investigation is unavoidable, use synthetic data in an isolated lab with approval, a time limit, protected logs, and compliant cleanup of copies.

### 3.3. Callbacks Control Distribution Channels

The stdout callback turns task results into terminal lines. Additional callbacks can send data to chat systems, monitoring, JSON files, or Job Event managers. The same playbook with different callbacks across developer machines, CI, and AWX can produce **different log outputs**.

View the effective configuration on the controller/EE:

~~~bash
ansible --version
ansible-config dump --only-changed
ansible-doc -t callback -l
~~~

`ansible-config dump --only-changed` helps identify non-default settings, though its output may include internal paths and metadata; store it only in authorized locations. Do not assume that just because the terminal does not print secrets, custom callbacks or external systems do not receive them either.

## 4. Understanding the Recap Before Editing Playbooks

Example of a run:

~~~text
PLAY RECAP **********************************************************
lab-app-01.example.net : ok=5 changed=0 unreachable=0 failed=0 skipped=1
lab-app-02.example.net : ok=1 changed=0 unreachable=1 failed=0 skipped=0
~~~

| Status | Primary Meaning | Investigation Direction |
|---|---|---|
| `ok` | Task completed without reporting changes | Confirm desired state with `verify` |
| `changed` | Task reported a change | Check inputs, idempotence, drift, and handlers |
| `failed` | Task ran/evaluated but did not meet requirements | Read `msg`, `rc`, and permitted stderr |
| `unreachable` | Controller could not connect or maintain connection to host | Check DNS, SSH, WinRM, auth, firewall |
| `skipped` | Task did not execute due to `when`, tags, or conditions | Check expressions and variable precedence |
| `ignored` or `rescued` | Error was ignored or handled via playbook error handling | Do not assume the result is correct by default |

A Job reporting `Successful` that matched no hosts or skipped all required tasks **does not prove the application is configured correctly**. Read the Host Summary, individual tasks, and verify the final state.

### 4.1. Two Errors That Look Similar Have Different Root Causes

**Connection error:**

~~~text
fatal: [lab-app-01.example.net]: UNREACHABLE!
    => SSH authentication failed
~~~

**Module error after connecting:**

~~~text
fatal: [lab-app-01.example.net]: FAILED!
    => Permission denied writing /etc/demo-app/app.conf
~~~

For `UNREACHABLE`, check transport, hostname, SSH keys, WinRM endpoint, and access permissions. For `FAILED`, inspect the module, file permissions, `become`, variables, and OS state; escalating to `-vvvv` is not necessarily helpful.

### 4.2. Diagnostic Check Selection Table by Error Type

| Symptom | What to Check First | When Verbosity Helps |
|---|---|---|
| YAML parse error | `--syntax-check` | Rarely needs more than `-v` |
| `no hosts matched` | `--list-hosts`, inventory graph | Inspect inventory plugin if still unclear |
| `couldn't resolve module/action` | FQCN, collection path in EE | `-v`/`-vv` after verifying versions |
| SSH timeout/auth error | DNS, port, user/credential, host key | `-vvv` on a single host |
| WinRM 401 or TLS error | WinRM listener, cert, NTLM/Kerberos policy | `-vvv` with controlled logging |
| `ModuleNotFoundError` | Python where the module actually runs | `-vv` to see interpreter, EE |
| API `AccessDenied` | IAM/RBAC, account, role, region | Cloud audit logs matter more than extra `v`s |
| Task skipped | `when`, tags, host/group vars | `-vv` if condition details are needed |
| Repeated service restarts | Changed results and notify/handlers | `-v` then safe diff |
| CI runs differently from developer | Git commit, EE digest, config, credentials | `-v` after comparing environments |

## 5. Investigation Workflow from Lowest Impact to More Detail

Proceed sequentially:

### Step 1: Inventory and Host Selection

~~~bash
ansible-inventory -i inventory/lab.yml --graph

ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --list-hosts \
  --limit lab-app-01.example.net
~~~

`--list-hosts` does not run configuration tasks on managed nodes, but **dynamic inventory plugins may still call cloud APIs** to fetch the host list. Grant appropriate read-only API permissions and do not assume this step has zero external interaction.

Avoid pasting raw `ansible-inventory --list` or `--host` into public tickets: host vars may contain internal data or secrets.

### Step 2: Syntax and Module Resolution

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --syntax-check

ansible-doc -t module ansible.builtin.ping
ansible-galaxy collection list
~~~

`--syntax-check` catches many syntax/structural issues, but it does not prove the SSH account has permissions, that cloud SDK libraries exist, or that the host is up. If the job runs in an EE, verify **collections and Python inside the EE**, not just on a laptop.

### Step 3: Runtime Configuration

~~~bash
ansible --version
ansible-config dump --only-changed
~~~

Compare the Ansible version, Python interpreter, `ansible.cfg`, collections path, inventory, connection plugin, environment variables, and EE digest. The same commit can behave differently when execution environments differ.

### Step 4: Connection on a Canary

~~~bash
ansible \
  -i inventory/lab.yml \
  lab-app-01.example.net \
  -m ansible.builtin.ping \
  -v
~~~

`ansible.builtin.ping` is not ICMP ping; it tests whether Ansible can execute a Python module on a Linux host. For Windows, use `ansible.windows.win_ping` with the appropriate WinRM/PSRP connection. If Ansible ping fails, inspect the error class before increasing verbosity.

### Step 5: Preview Changes After Gathering Sufficient Evidence

~~~bash
# playbooks/configure.yml is an example configuration playbook not created in this lesson.
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/configure.yml \
  --limit lab-app-01.example.net \
  --check --diff -v
~~~

`--check` only simulates modules that support it; `--diff` can display configuration contents, passwords, or tokens. For tasks handling secrets, apply `no_log: true` and `diff: false` where appropriate, restrict logs, and run actual changes on a canary following change management after review.

## 6. Read-Only, Reproducible Diagnostic Playbook

Designing a separate playbook keeps **condition checks** separate from **infrastructure modifications**. Example for Linux lab hosts with valid SSH connectivity.

### 6.1. Structure

~~~text
ansible-diagnostics/
├── inventory/
│   └── lab.yml
└── playbooks/
    └── verify.yml
~~~

~~~yaml
# inventory/lab.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab-app-01.example.net:
        lab-app-02.example.net:
~~~

Hostnames are illustrative only. Connections, SSH keys, and secrets must be supplied by managed inventory/credential stores, not hardcoded.

### 6.2. Checking Connection, Identity, and File Metadata

~~~yaml
# playbooks/verify.yml
---
- name: Read-only checks on Linux lab
  hosts: lab_linux
  gather_facts: false

  vars:
    diagnostic_config_path: /etc/demo-app/app.conf

  tasks:
    - name: Verify Ansible module execution capability
      ansible.builtin.ping:

    - name: Read the user executing the task
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: diagnostic_identity
      changed_when: false

    - name: Check file metadata without reading contents
      ansible.builtin.stat:
        path: "{{ diagnostic_config_path }}"
        get_checksum: false
        get_mime: false
      register: diagnostic_config_stat

    - name: Summarize approved display fields
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Identity: {{ diagnostic_identity.stdout | trim }}"
          - "Config exists: {{ diagnostic_config_stat.stat.exists | bool }}"
          - >-
            Config mode:
            {{ diagnostic_config_stat.stat.mode | default('not-present') }}
~~~

`changed_when: false` on the `command` task is appropriate because `id -un` only reads the user; do not set `changed_when: false` to mask tasks that actually create or modify configuration. `stat` checks existence/mode without reading the configuration contents. `debug` avoids printing the entire `diagnostic_config_stat` or `hostvars`.

Hostnames, usernames, and file modes can still be internal information. **Whether an allowlist is "safe" must be decided by organizational policy**, not solely because those fields are not passwords.

Run:

~~~bash
ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -v
~~~

For Windows, do not copy `/usr/bin/id` or Python ping; use `ansible.windows.win_ping`, `win_command: whoami`, and appropriate Windows metadata checks.

## 7. Capturing stdout/stderr into Access-Restricted Storage

In CI and AWX, logs are usually stored by default. On a CLI controller, you may need to explicitly record output for analysis; you must manage **storage location, file permissions, retention period, and viewers**.

### 7.1. Shell Capture in Lab Without Real Credentials

~~~bash
# Bash example on a lab controller. Do not use for production jobs containing real secrets.
umask 077
LOG_DIR="$(mktemp -d /tmp/ansible-diag.XXXXXX)"
printf 'Log directory: %s\n' "$LOG_DIR"

ansible-playbook \
  -i inventory/lab.yml \
  playbooks/verify.yml \
  --limit lab-app-01.example.net \
  -vv \
  > "$LOG_DIR/playbook-output.log" 2>&1

rc=$?
printf 'Ansible exit code: %s\n' "$rc"
~~~

`umask 077` restricts permissions on newly created files; `mktemp -d` creates an unpredictable directory, typically with mode `0700`. You must still verify filesystem permissions, mounts, backups, and where logs are forwarded.

**Redirection does not automatically mask secrets.** `> logfile 2>&1` simply writes all stdout and stderr to a file. If a task or callback outputs sensitive data, it remains in that file.

### 7.2. A Minimal Evidence Package

| Component | Should Include | Avoid Collecting |
|---|---|---|
| Scope | Environment, canary, host/group, and Limit | Entire unrelated inventory |
| Code and runtime | Git revision, playbook path, EE digest, Ansible/collection version | Entire workspace or credential files |
| Symptoms | First error, task, `rc`, timestamp, recap | Full requests/responses containing secrets |
| Relevant config | Connection plugin, Python, filtered config info | `hostvars`, raw `register`, Vault plaintext |
| Result | Verified condition, post-fix run | Unrelated debug lines |
| Log governance | Owner, read permissions, retention, storage location | Public links or files sent broadly in chat |

Report template:

~~~text
Incident: INC-EXAMPLE-001 (illustrative)
Environment: lab
Target: lab-app-01.example.net
Playbook: playbooks/verify.yml
Git revision: <actual commit>
EE digest: <actual digest>
Verbosity: -vv
Failure class: UNREACHABLE
Observation: SSH authentication rejected before any application task.
Evidence: sanitized transport error; no credential included.
Owner: Platform on-call
Next action: inspect SSH account/key/host policy via authorized channel.
~~~

This is a template, **not actual output** from a run in this lesson. When sharing evidence, prefer **extracting approved fields** over handing raw logs to everyone and relying on regex to redact the word "password".

### 7.3. Avoiding Unmanaged Duplicate Log Copies

A single run can simultaneously appear in:

- Terminal or a file from shell redirection.
- Ansible's `log_path` or `ANSIBLE_LOG_PATH`.
- CI stdout/stderr, artifacts, and build archives.
- AWX/Automation Controller Job Events.
- JSON/HTTP/syslog callbacks or external collectors.
- SSH/WinRM/application logs on managed nodes.

If both `log_path` and terminal redirection are enabled, you may end up with **two log copies**. Third-party callbacks duplicate data further. Before enabling them, define retention, access control, encryption, forwarding, and deletion/rotation procedures.

Illustrative configuration:

~~~ini
# ansible.cfg - do not require enabling log_path in all environments
[defaults]
stdout_callback = default
display_args_to_stdout = False

# Only enable if filesystem/retention is already managed.
# log_path = /var/log/ansible/diagnostics.log
~~~

Do not place logs in a Git repository, world-readable directories, or file-sharing systems without viewer restrictions.

## 8. Protecting Secrets When Increasing Verbosity

Vault encrypts secrets in files; when a task runs, Ansible decrypts them for use. Secrets can flow through variables, module arguments, responses, `register`, `debug`, callbacks, diffs, command lines, logs, or scripts on hosts.

### 8.1. Tasks Handling Secrets Must Be Masked at the Right Places

~~~yaml
- name: Check API using token from secure source
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/health
    method: GET
    headers:
      Authorization: "Bearer {{ service_api_token }}"
    status_code: 200
    return_content: false
  delegate_to: localhost
  register: api_result
  no_log: true
  changed_when: false

- name: Check status only without printing response
  ansible.builtin.assert:
    that:
      - api_result.status | default(0) | int == 200
    fail_msg: "API has not reached expected state."
~~~

`api.example.invalid` is a dummy endpoint. `no_log: true` hides the output of the **flagged task**, but **does not erase the `register` variable**. If a subsequent task runs `debug: var=api_result`, data can still leak. Keep the entire flow of sensitive variables controlled.

For tasks rendering files containing passwords, you can reduce diff exposure:

~~~yaml
# State-changing example - NOT part of the read-only verify.yml playbook.
- name: Write secret configuration to target host
  ansible.builtin.template:
    src: app-secrets.conf.j2
    dest: /etc/demo-app/app-secrets.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
~~~

This requires privilege escalation, an existing directory, a valid secret source, and a proper deployment workflow. `no_log` and `diff: false` **do not protect the file on the host**; owner/mode, ACLs, backups, and OS permissions must still be designed properly.

### 8.2. Practices to Avoid

- `debug: var=hostvars` or `debug: var=register_result` containing unclassified data.
- Printing tokens or passwords in task names, `loop_control.label`, URLs, `fail_msg`, or application logs.
- Passing real passwords directly via `-e 'password=...'` on the CLI.
- Enabling `ANSIBLE_DEBUG=1` in production and assuming `no_log` is sufficient protection.
- Using `--check --diff` on secret templates without `diff: false` and output controls.
- Enabling callbacks that send full task results or host variables to external services.
- Storing secrets via `set_fact cacheable: true`: the cache can persist after the job.
- Disabling SSH host-key checking or TLS certificate verification to bypass connection errors.

Even if a log contains no passwords, internal IPs, account names, repository URLs, and package versions may be access-restricted metadata. Output must be classified according to policy, not merely by whether it contains the string `password`.

## 9. CI, AWX/Controller, and Execution Environments

### 9.1. When CI Fails While Developer Machines Succeed

Compare:

1. Actual Git revision and playbook/role versions.
2. EE image digest and Ansible/collections/Python SDK versions.
3. `ansible.cfg`, environment variables, and callback settings.
4. Inventory sources, host groups, Limits, and variables.
5. Credential sources: SSH agent, Vault password client, cloud identity, and CA trust.
6. Network route/proxy/DNS, host or API permissions.
7. Runner log collection mechanism and verbosity.

If a cloud module runs on `localhost` in an EE, SDKs like `boto3` likely need to be **inside the EE**. If `ansible.builtin.ping` to a Linux host reports missing Python, inspect the **managed node**. Increasing verbosity helps reveal the interpreter/connection, but it does not replace identifying where the module runs.

### 9.2. In AWX/Automation Controller

A Job Template typically defines Project, Inventory, Credentials, EE, Playbook, Limit, and Verbosity. When inspecting a failed Job:

| Job Field | What to Verify |
|---|---|
| Template and Job Type | Is it Run or Check, and was Verbosity increased? |
| Project / SCM revision | Is it the reviewed commit? |
| Execution Environment | Does the image have the right collections/SDKs, and is the digest recorded? |
| Inventory / Limit | Were the hosts actually selected? |
| Credentials | Correct credential type and least-privilege permissions? |
| Job Events / stdout | What are the first failed task, recap, and status? |
| RBAC / retention | Who can view/download logs, and where are they stored? |

Changing a Template's verbosity affects **subsequent Jobs launched**, not the stored output of older Jobs. In production, consider a dedicated diagnostic template, canary limits, and appropriate permissions instead of raising verbosity for every deployment.

### 9.3. Callbacks and Output in an EE

Local stdout callbacks and AWX/Runner callbacks can differ. Looking only at a laptop terminal can miss output paths triggered by controller callbacks. When an error occurs only in AWX:

- Check which callbacks and event collection mechanisms are actually enabled.
- Review `no_log` on tasks receiving or consuming secrets.
- Do not ask everyone to share raw "Download All Job Events" dumps.
- Collect filtered evidence and restrict viewer access.
- If the EE needs dependency fixes, update the image definition and rebuild/test rather than running `pip install` manually inside a running container.

## 10. Choosing Collection Level by Symptom

| Symptom | Priority Action | Verbosity to Try | What Not to Do |
|---|---|---|---|
| YAML fails to parse | `--syntax-check` and error line | Default, maybe `-v` | Enable `-vvvv` to fix indentation |
| Inventory selects no hosts | `--list-hosts`, `--graph` | Low | Change SSH credentials blindly |
| SSH authentication failed | Check canary user/key/policy | `-vvv` if details are missing | Disable host key checking |
| Connection timeout | DNS, routing, firewall/port | `-vvv` on one host | Open firewall network-wide |
| WinRM 401/cert | Check WinRM listener, TLS, NTLM/Kerberos | `-vv` to `-vvv` | Disable TLS verify in production tests |
| Missing module/collection | Check FQCN and EE | `-v`/`-vv` | Install SDK only on laptop by mistake |
| Task permission denied | Host permissions and `become` | `-v`/`-vv` | Run all tasks as root |
| Task always `changed` | Check `changed_when`, templates, handlers | `-v`/`-vv` | Force every task to `changed_when: false` |
| Cloud API AccessDenied | IAM/RBAC/role/account | Low, plus cloud audit | Attach Administrator permissions |
| Suspected secret exposure | Contain/revoke and assess | **Do not increase** before handling | Share more raw logs |

## 11. SOP for Sharing, Storing, and Handling Logs

~~~mermaid
flowchart TD
    A["Define diagnostic question"] --> B["Confirm permissions + canary scope"]
    B --> C["Capture minimal output"]
    C --> D["If insufficient, increase verbosity with control"]
    D --> E["Filter and review evidence"]
    E --> F["Store in RBAC/retention repository"]
    F --> G["Fix issue and re-verify"]
    G --> H["Restore log configuration to normal"]
~~~

### 11.1. Before Capturing

- Identify the incident owner, hosts, and authorized environment.
- Clarify the question: connection, module, variables, inventory, actual state, or idempotency?
- Verify whether the Job handles secrets, which callbacks are enabled, and whether `log_path` is used.
- Choose the lowest verbosity sufficient to answer the question.
- Define storage location, retention, access permissions, and log reviewer.

### 11.2. During Capture

- Run `--limit` only on the canary; for cloud APIs on `localhost`, restrict **resource scope at the module/IAM level**, not just the host.
- Prefer `ansible.builtin.ping`, `stat`, read-only `command`, and assertions with safe output.
- Do not run real changes without approval; `--check` is not an absolute guarantee.
- Avoid printing raw results, hostvars, credentials, requests/responses, or script output with unclassified data.
- Record Git revision, EE digest, versions, and error class for reproducibility.

### 11.3. After Capturing

- Create a sanitized summary instead of sharing raw logs.
- Check callbacks, CI artifacts, AWX Job Events, and copies forwarded to external systems.
- If a real credential leak is detected, isolate access, rotate/revoke at the source, review audit logs, and coordinate with security.
- Re-run verification after fixing, and add regression tests to CI/Molecule where appropriate.
- Restore production verbosity and callbacks to standard settings, handle temporary logs per retention; do not delete evidence actively retained for an investigation.

### 11.4. Checklist for a Quality Report

| Question | Required Content |
|---|---|
| What failed, and at which layer? | Accurately state `UNREACHABLE`/`FAILED`/`SKIPPED` and the task |
| Which hosts executed? | Inventory + playbook host pattern + Limit |
| Which code and runtime versions? | Commit, EE digest, collection versions |
| Is the evidence sufficient? | Specific error included without thousands of useless lines |
| Has data been classified? | No secrets or restricted metadata exposed |
| Where do log copies exist? | Terminal, CI, AWX, callbacks, and retention |
| How was the fix verified? | Latest read-only/canary check without introducing drift |

## 12. Hands-On Exercise

**Scenario:** An application deployment role works on a developer machine, but an AWX Job Template fails with `UNREACHABLE` on one of two Linux machines. The production inventory has many hosts; one task uses a password from Vault. A team member proposes enabling `-vvvv` across all of production and sending the logs to the vendor.

### Requirements

1. Create a table of `-v`, `-vv`, `-vvv`, and `-vvvv`, stating their effects and risks.
2. Critique the proposal to enable deep verbosity across all of production; define an appropriate canary scope.
3. Create the inventory and `verify.yml` playbook from Section 6. Use an authorized lab hostname and user.
4. Run `ansible-inventory --graph`, `--list-hosts`, and `--syntax-check`; note what each command proves and does not prove.
5. Run `verify.yml` on one host with `-v`; interpret `ok/changed/failed/skipped`.
6. Simulate a key or username error in the lab, increase to `-vvv` only on that host, and distinguish an auth failure from a network timeout.
7. Inspect `ansible-config dump --only-changed` and callbacks; explain why CI/AWX logs differ from a developer's terminal.
8. For a task using a token, apply `no_log: true`, avoid `debug` on raw `register`, and set `diff: false` when rendering a secret template.
9. Use `umask 077` and `mktemp -d` to capture test output in an isolated directory. Check permissions, metadata, and retention.
10. Write an incident report containing only the error class, approved host, revision, EE digest, and reviewed error excerpt.
11. For a case where `changed=0` yet the file is wrong, add `stat`/`assert` and explain why the recap alone is insufficient.
12. Describe the checks required before running `--check --diff` and a canary Run for a state-changing playbook.
13. If deep Ansible-level debug mode is genuinely required, define the approval procedure, isolated lab, and leak-prevention controls.

### Review Questions

- How does verbosity differ from `ansible.builtin.debug`?
- Why does `ANSIBLE_DEBUG=1` carry different risks than `-vv`?
- Does `UNREACHABLE` share the same root causes as `FAILED`?
- Is `--list-hosts` completely free of external interaction when dynamic inventory queries a cloud API?
- Does `no_log: true` erase values stored in `register`?
- Why should you not print all variables in `hostvars`?
- Is `--check --diff` safe by default for passwords in a Jinja2 template?
- When CI and a developer run the same code with different outputs, what should be compared besides verbosity?
- Can a `0600` log file be shared unrestrictedly or kept forever?

**Pass Criteria:** choose appropriate verbosity levels, isolate errors with low-impact commands, build a read-only playbook, store logs securely and review before sharing, protect secrets across debug/register/callback/diff, read recaps accurately, and verify fixes on a canary.

## 13. Summary and References

**Verbosity improves visibility, but it does not identify root causes by itself and does not protect data.** Read the recap first, validate inventory and syntax, and only then raise verbosity according to the error class and on the smallest possible scope. Combine output with knowledge of connection plugins, EEs, collections, Python, credentials, and host state.

**Controlled output collection** is part of safe Ansible operations: emit only necessary data, protect secrets with Vault/credential managers and `no_log`, review callbacks, restrict CI/AWX logs, manage retention, and verify post-fix results. This approach supports a consistent diagnostic workflow across many machines without creating additional security incidents.

**Official documentation to reference for your deployed version:**

- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): `-v`, `--limit`, `--list-hosts`, `--syntax-check`, `--check`, and `--diff`.
- [Ansible — Logging Ansible output](https://docs.ansible.com/ansible/latest/reference_appendices/logging.html): `log_path`, `no_log`, and output protection.
- [Ansible — Configuration Settings](https://docs.ansible.com/ansible/latest/reference_appendices/config.html): `ANSIBLE_DEBUG`, callbacks, and `display_args_to_stdout`.
- [Ansible — Callback plugins](https://docs.ansible.com/ansible/latest/plugins/callback.html): stdout and additional callbacks.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `changed_when`, `failed_when`, `ignore_errors`, and `rescue`.
