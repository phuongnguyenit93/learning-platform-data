# Distinguishing Errors on the Control Node, Delegated Hosts, and Managed Targets

When an Ansible playbook fails, the error line usually displays an inventory hostname. Yet that displayed name **is not necessarily the machine that executed the module**. A play targeting `app01` can run commands on `app01`, execute a check on the control node via `delegate_to: localhost`, or delegate an action to helper machine `diag01`. The very same `Permission denied`, `ModuleNotFoundError`, or `UNREACHABLE!` error requires different remediation depending on **which participant actually ran that step**.

This lesson belongs to the **Diagnostics** chapter of the Ansible infrastructure management path. The objective is pinpointing exactly where a failure occurs across **control node → delegated host → managed target**, understanding how `inventory_hostname`, connection variables, `become`, and fact delegation behave, and isolating incidents with tightly scoped, authorized probes.

After this lesson, you will be able to answer three questions before touching configuration: **who selects and prepares the task**, **where the task executes**, and **which system is being inspected or modified**.

## 1. Three Distinct Locations in an Ansible Run

### 1.1. Control Node: Where Ansible Orchestrates

The **control node** is where `ansible-playbook` runs, reads inventory, and loads playbooks, roles, collections, and plugins. It typically handles:

- Parsing YAML, resolving FQCNs/modules, selecting hosts, and evaluating variables.
- Evaluating Jinja2 expressions, lookups/filters, and controller-side action plugin logic.
- Opening connections to hosts, packaging/transferring modules when needed, receiving results, and sending callbacks/logs.
- Reading source files for `template`/`copy` and unlocking Vault or platform-supplied credentials.
- Orchestrating `forks`, `serial`, `strategy`, retries, and handlers.

When running AWX/Automation Controller with an **execution environment (EE)**, Ansible usually runs **inside the execution container**, not necessarily on the filesystem of an admin host or the AWX UI server. Thus `localhost` in a local task refers to **the job's execution container**, not automatically the physical machine hosting the web UI.

### 1.2. Managed Target: The Host Selected by the Play

The **managed target** is a host matching `hosts:` and limits such as `--limit`. By default, Ansible connects to this host to execute connection-using tasks.

Example:

```yaml
---
- name: Inspect application hosts
  hosts: app
  gather_facts: false

  tasks:
    - name: Read OS metadata on target host
      ansible.builtin.stat:
        path: /etc/os-release
      register: target_os_file
```

If inventory group `app` contains `app01` and `app02`, `stat` executes on each of those machines via the configured connection plugin. `inventory_hostname` is the name of the host currently processed by the play.

### 1.3. Delegated Host: Where a Specific Task Is Redirected

A **delegated host** is chosen via `delegate_to:` for **a specific task** (or configured task scope). It can be `localhost`, another Linux host such as `diag01`, or another endpoint supported by a connection plugin.

```yaml
- name: Read OS metadata on delegated host
  ansible.builtin.stat:
    path: /etc/os-release
  delegate_to: diag01
  register: delegated_os_file
```

The play is still iterating over `app01`, yet in this example `stat` runs **on `diag01`**. Therefore:

- The play's target host remains `app01`.
- The host executing the module is `diag01`.
- By default, the task result is still recorded under `app01`'s context; e.g., `delegated_os_file` is registered for `app01`.
- Connection, interpreter, and privilege-escalation details for the delegated task come from **the delegated host**, not from `app01` by default.

**Delegation does not alter the play's overall topology.** The next task without `delegate_to` runs back on the original target host.

### Responsibility Diagram

```mermaid
flowchart TD
    A["Control node / EE<br/>ansible-playbook, inventory,<br/>Jinja2, action plugin"] --> B{"Task in play<br/>hosts: app"}
    B -->|"No delegate_to"| C["app01: managed target<br/>module runs on target host"]
    B -->|"delegate_to: diag01"| D["diag01: delegated host<br/>module runs on delegated machine"]
    B -->|"delegate_to: localhost"| E["control runtime localhost<br/>module runs locally"]
    D --> F["Can call APIs/services<br/>over network from diag01"]
    E --> G["Can probe APIs/services<br/>from controller network path"]
    C --> H["System state on app01"]
```

**Important distinction:** `delegate_to: diag01` **does not automatically turn `diag01` into an SSH bastion** for tasks targeting `app01`. It only shifts where that annotated task runs. Routing SSH through a bastion requires configuring connection/ProxyJump or a supported proxy mechanism separately.

## 2. Error Location Identification Table

| Symptom | Where to Look First | Typical Causes |
| --- | --- | --- |
| `ERROR!` loading YAML, action/module, or role before tasks run | **Control node/EE** | Bad YAML, missing collection/plugin, wrong path, `ansible.cfg`, inventory, or loaded variables. |
| `lookup('file', ...)` cannot find file | **Control node/EE** | Source file path missing where Ansible runs or is mounted. |
| Jinja2 reports `undefined variable` or filter error | **Usually orchestration/controller layer** | Misspelled var, precedence, missing filter; not yet evidence the target host is broken. |
| Normal task shows `fatal: [app01]: UNREACHABLE!` | **Connection path to `app01`** | DNS, routing, SSH, credentials, host key, connection plugin. |
| Delegated task shows `fatal: [app01 -> diag01]: UNREACHABLE!` | **Connection path from controller to `diag01`** | Delegated host unreachable or wrong connection credentials. |
| `MODULE FAILURE` on standard Python module targeting `app01` | **Target host or module execution path** | Missing/wrong target Python, library, temp dir permissions, SELinux, or module bug. |
| `MODULE FAILURE` with `delegate_to: diag01` | **Delegated host and its dependencies** | Python/libraries/permissions on `diag01`, not `app01`. |
| `Permission denied` on local/delegated task | **Executing user at that exact location** | Insufficient permissions in EE or on `diag01`; wrong `become`. |
| HTTP `403` on delegated `uri` task | **Module execution point and called API** | Token, proxy, TLS, API permissions; does not prove SSH error on `app01`. |
| Fails only in AWX while local CLI passes | **EE, runner, mounts, inventory, or credentials** | Runtime differs in Python/collections/paths/network/secrets. |

**Never decide from a single substring.** An error line mentioning `app01` may merely display **the play's target host label**, whereas `-> diag01` points to where the task was delegated. Inspect **task name, module, `delegate_to`, connection plugin, and full traceback** before classifying.

## 3. Understanding `FAILED!` vs `UNREACHABLE!`

Ansible distinguishes:

- **`FAILED!`:** a task executed and returned an error, or Ansible logic failed—for example, module couldn't find a file, command returned non-zero, `assert` failed, or module arguments were invalid.
- **`UNREACHABLE!`:** Ansible could not establish or sustain a connection to the host **the task needed to contact**. That can be either the target host or a delegated host.
- **`skipped`:** task did not run due to `when`, tags, or conditions. **Never count this as proof of success.**
- **`changed`:** task reported a change—not an error label, and not proof the change is right.

**Illustrative** output (not from a live run):

```text
TASK [Read metadata on app01]
fatal: [app01]: UNREACHABLE! => {"msg": "SSH connection failed"}

TASK [Read metadata on diag01]
fatal: [app01 -> diag01]: UNREACHABLE! => {"msg": "SSH connection failed"}

TASK [Read metadata on localhost]
fatal: [app01 -> localhost]: FAILED! => {"msg": "Permission denied"}
```

On the second task, the recap may attribute the failure to `app01` because that is the host the play is processing, **yet the failed SSH path to inspect is the connection to `diag01`**. The third task calls for checking paths, user permissions inside the controller/EE, and the local task rather than changing permissions on `app01`.

`ignore_errors: true` handles only certain task-level `failed` outcomes; it **does not automatically ignore unreachable connections, syntax errors, or undefined variables**. `ignore_unreachable` has its own semantics, yet should not be turned on to hide unverified hosts. `meta: clear_host_errors` can re-enable unreachable hosts for later attempts, yet does not fix the underlying connection failure.

## 4. `inventory_hostname`, `ansible_host`, and Delegation Context

Two names are easily confused:

- **`inventory_hostname`** is the name of the **original host being processed by the play**, even inside a `delegate_to` task.
- **`ansible_host`** is the address used to connect in the active context. In a delegated task, **connection variables** like `ansible_host` reflect the delegated host per Ansible rules, not necessarily the original target's address.

Interpreter, shell, `become`, and connection settings for a delegated task are also evaluated in the **delegated host's context**. According to Ansible docs, even `inventory_hostname_short` can reflect the delegated host rather than `inventory_hostname`.

To read a variable belonging to the original host inside a delegated task, reference **`hostvars[inventory_hostname]`** explicitly by key:

```yaml
- name: Inspect target inventory info from localhost
  ansible.builtin.debug:
    msg:
      - "Original host: {{ inventory_hostname }}"
      - >-
        Declared address for original host:
        {{ hostvars[inventory_hostname].ansible_host
           | default(inventory_hostname) }}
```

`debug` is a controller-side action, **not a remote module that changes execution host when given `delegate_to`**. The snippet above shows explicit variable lookup; to run a connection-using check on a delegated host, use a module supporting delegation.

### `delegate_facts` Differs from `delegate_to`

If gathering facts via `setup` on `diag01` inside a play targeting `app01`:

```yaml
- name: Gather facts from diag01 and assign them to diag01
  ansible.builtin.setup:
    gather_subset:
      - min
  delegate_to: diag01
  delegate_facts: true
```

`delegate_facts: true` assigns the gathered facts to the delegated host instead of attaching them to the play's original host by default. That lets you access `hostvars['diag01'].ansible_facts` cleanly. **Never use `delegate_facts` expecting it to choose where a task runs**; execution host is controlled by `delegate_to`.

For tasks using `register`, remember registered variables attach to the play's original host context by default, so a task running on `diag01` leaves its `register` variable on `app01`. That does not turn the result into facts on `diag01`.

## 5. Three-Location Diagnostic Lab Using Read-Only Tasks

This exercise assumes:

- A Linux **control node** or EE with `ansible-core`, inventory, and valid SSH credentials.
- **`app01`**: Linux play target with SSH and Python.
- **`diag01`**: separate Linux machine with SSH and Python, authorized for delegated tasks.
- Both hosts have `/etc/os-release`, standard on most modern Linux distributions.

This is a **read-only lab**: using `stat`, `command` to read usernames, Ansible `ping`, and `debug`. No packages, firewalls, services, or application data are modified. Hostnames and addresses below use documentation domains/ranges; **substitute real authorized hosts before running**.

### 5.1. Inventory Defining All Three Participants Explicitly

**`inventory.yml`**:

```yaml
---
all:
  children:
    app:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          ansible_user: automation
    helpers:
      hosts:
        diag01:
          ansible_host: 192.0.2.21
          ansible_user: diagnostic
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

In this example:

- `app01` and `diag01` are **inventory aliases**, not IP addresses. Connection-using modules read their respective `ansible_host`.
- `localhost` explicitly sets local connection and pins the interpreter to the Python running Ansible. Inside an EE, that is the EE's Python.
- Group `app` contains only `app01`. `diag01` **does not need to be in `hosts: app`** to act as a delegated host, yet belongs in inventory so its connection vars are properly controlled.
- Never put plaintext SSH or `become` passwords in the file; use SSH keys/credential stores and Ansible Vault where appropriate.

### 5.2. Verify Scope Before Running

```bash
ansible --version
ansible-inventory -i inventory.yml --graph

ansible-playbook -i inventory.yml where.yml --syntax-check
ansible-playbook -i inventory.yml where.yml --list-hosts

# Ansible ping tests connectivity and Python/module execution,
# NOT ICMP ping.
ansible -i inventory.yml app -m ansible.builtin.ping
ansible -i inventory.yml helpers -m ansible.builtin.ping
ansible -i inventory.yml localhost -m ansible.builtin.ping
```

`--list-hosts` for `hosts: app` lists **`app01`**—it does not automatically list `diag01` just because a task delegates there. To test connectivity to `diag01`, test group `helpers` or the delegated task explicitly.

### 5.3. Playbook Reading the Same Info Across All Three Locations

**`where.yml`**:

```yaml
---
- name: Verify which machine each task runs on
  hosts: app
  gather_facts: false

  tasks:
    - name: Read OS file from target app01
      ansible.builtin.stat:
        path: /etc/os-release
      register: target_os

    - name: Read OS file from delegated host diag01
      ansible.builtin.stat:
        path: /etc/os-release
      delegate_to: diag01
      register: helper_os

    - name: Read OS file from controller runtime
      ansible.builtin.stat:
        path: /etc/os-release
      delegate_to: localhost
      register: controller_os

    - name: Read executing username on target
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      register: target_identity
      changed_when: false

    - name: Read executing username on diag01
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      delegate_to: diag01
      register: helper_identity
      changed_when: false

    - name: Read executing username in controller runtime
      ansible.builtin.command:
        argv:
          - /usr/bin/id
          - -un
      delegate_to: localhost
      register: controller_identity
      changed_when: false

    - name: Assert all three reads returned results
      ansible.builtin.assert:
        that:
          - target_os.stat.exists | default(false)
          - helper_os.stat.exists | default(false)
          - controller_os.stat.exists | default(false)
          - target_identity.rc == 0
          - helper_identity.rc == 0
          - controller_identity.rc == 0
        fail_msg: "One of the reads across the three locations failed"

    - name: Print non-secret summary
      ansible.builtin.debug:
        msg:
          - "Play original host: {{ inventory_hostname }}"
          - "Executing user on target: {{ target_identity.stdout }}"
          - "Executing user on helper: {{ helper_identity.stdout }}"
          - "Executing user on controller: {{ controller_identity.stdout }}"
          - >-
            Target inventory address:
            {{ hostvars[inventory_hostname].ansible_host
               | default(inventory_hostname) }}
```

**Interpretation:**

- `target_os` and `target_identity` come from `app01`, since there is no `delegate_to`.
- `helper_os` and `helper_identity` come from `diag01`; file permissions and Python on **`diag01`** govern them.
- `controller_os` and `controller_identity` run inside Ansible's execution runtime (`localhost`).
- All `register` results remain attached to `app01`'s host context.
- The `debug` task only summarizes **non-sensitive values**; it does not run `id` on remote hosts.

The example uses `/usr/bin/id` to avoid `PATH` differences across Linux systems; if a distribution places `id` elsewhere, adjust for the supported environment. If the controller has no `/etc/os-release` (for instance running directly on macOS outside an EE), local `stat` returns `exists: false`: that is a **lab environment difference**, not an `app01` failure.

### 5.4. Limit to One Host to Narrow Scope

```bash
ansible-playbook -i inventory.yml where.yml \
  --limit app01
```

Never pass `-vvvv` immediately on jobs handling secrets. When standard tasks succeed yet a delegated task fails, inspect **the SSH/Python/permissions path for that delegated host** before touching the application.

## 6. Workflow for Isolating Failures by Execution Layer

When an error appears in production or CI/CD, pin down **task identity and execution location** before choosing a fix:

```mermaid
flowchart TD
    A["Task/job failed"] --> B{"Reached connection/task execution?"}
    B -->|No: parse/module/vars| C["Inspect controller or EE:<br/>YAML, collection, path, Jinja2"]
    B -->|Task running| D{"Does task have delegate_to?"}
    D -->|No| E["Inspect path to target<br/>and target runtime"]
    D -->|Yes| F["Inspect delegated host:<br/>connection, Python, become"]
    E --> G{"Connection or module failure?"}
    F --> G
    G -->|UNREACHABLE| H["DNS, SSH, credentials,<br/>host key, route, proxy"]
    G -->|FAILED| I["Module args, paths, perms,<br/>packages, interpreter, API"]
    H --> J["Minimal probe, no production edits"]
    I --> J
    C --> J
    J --> K["Re-verify task and postconditions"]
```

### Step 1 — Read the Exact Failing Task

Note `TASK [name]`, module FQCN, file and line (if shown), `delegate_to`, `when`, `become`, `connection`, `run_once`, and the displayed host label. Never summarize `fatal: [app01 -> diag01]` as "`app01` has a Python error" when the module actually ran on `diag01`.

### Step 2 — Run Controller-Only Checks Without Touching Hosts

```bash
ansible-playbook -i inventory.yml where.yml --syntax-check
ansible-playbook -i inventory.yml where.yml --list-hosts
ansible-inventory -i inventory.yml --host app01
ansible-inventory -i inventory.yml --host diag01
```

These verify YAML, module lookup, host selection, and inventory variables. **They do not verify SSH or runtime behavior.** Output of `ansible-inventory --host` may contain sensitive data from inventory/vars; run only in authorized environments and avoid pasting raw output into public tickets.

### Step 3 — Test Connectivity on the Exact Executing Host

```bash
# Python module probe on target
ansible -i inventory.yml app01 -m ansible.builtin.ping

# Same probe on delegated host
ansible -i inventory.yml diag01 -m ansible.builtin.ping

# Check controller local runtime
ansible -i inventory.yml localhost -m ansible.builtin.ping
```

`ansible.builtin.ping` **is not ICMP**; it tests invoking a module over the Ansible connection. If it fails, separate SSH connectivity from the Python runtime with targeted checks.

To verify basic SSH connectivity from the **control node** to each address, use OS tools or ad-hoc probes:

```bash
# Run only against authorized lab hosts; avoid commands with secrets.
ssh automation@192.0.2.11 'printf "connected\n"'

ssh diagnostic@192.0.2.21 'printf "connected\n"'
```

These two SSH commands test the direct path from where you run them. **Never assume** that passing from a laptop means an AWX EE shares the same route, keys, `known_hosts`, or proxy. For EE-based jobs, verify from **the actual execution runtime** using approved tools and credentials.

### Step 4 — If Needed, Separate Python Errors from SSH Errors

`ping` requires a compatible Python on a Linux target or delegated Linux host. When `ping` fails on Python while SSH succeeds, run a read-only check with `ansible.builtin.raw`:

```bash
ansible -i inventory.yml app01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'

ansible -i inventory.yml diag01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'
```

`raw` runs over the connection shell without needing Python modules on Linux, making it handy for bootstrap diagnostics. If `raw` succeeds while `ping` fails, check interpreter paths and dependencies on **that exact host**. If both return unreachable, resolve DNS, routing, SSH, and credentials before installing Python.

**Do not use `raw` as a default replacement for state-declarative modules.** It lacks idempotence and check-mode guarantees, and careless shell commands can still alter hosts.

### Step 5 — Inspect Permissions and Files at the Exact Location

A task reading `/var/log/app.log` with `delegate_to: diag01` looks for the file **on `diag01`**, not `app01`. To read the file on the target host, omit `delegate_to` or use a proper file-transfer/log-collection mechanism.

Likewise, `become: true` on a delegated task uses privileges on **the delegated execution host**. Adding `become: true` to a play without checking connection and user settings will not fix missing rights on another host.

## 7. Control Node Errors: Paths, Dependencies, Jinja2, and Vault

Failures that often occur before Ansible runs a module on the target:

### 7.1. Module or Collection Not Found

Message form:

```text
ERROR! couldn't resolve module/action 'vendor.collection.module'
```

Module/collection loading happens on the **controller/EE**. Check:

```bash
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list
ansible-doc ansible.builtin.stat
```

For non-core FQCNs, check that the collection exists in the active Python/Ansible runtime, collections path, and `requires_ansible` range. **Never install that Python package on `app01` just because the controller cannot resolve the module.**

### 7.2. Source File Missing in Controller/EE

Example:

```yaml
- name: Write config file from project template
  ansible.builtin.template:
    src: templates/service.conf.j2
    dest: /etc/demo/service.conf
```

`template`'s `src` is read from the project/role on the **control side**; `dest` is written on the **host executing the module**. If delegated, `dest` points to the delegated host. Errors like "could not find or access `templates/service.conf.j2`" usually involve project paths/mounts on the controller/EE, not a missing `/etc/demo` directory on the target.

An EE runner may mount only specific project directories. If templates, SSH keys, or Vault files sit outside mounted paths, having them on a laptop **is not enough**; verify access inside the job runtime itself.

### 7.3. Variable, Filter, and Jinja2 Errors

An expression like:

```yaml
- name: Display input variable
  ansible.builtin.debug:
    msg: "{{ requested_release }}"
```

can report `requested_release is undefined` due to missing definitions in inventory, `group_vars`, role defaults, or extra vars; this is not evidence of Python trouble on `app01`. Check variable names, precedence, scope, and where templates/filters run.

Under delegation, connection/interpreter/`become` variables come from the delegated host. Whenever you need a value belonging to the original target, reference `hostvars[inventory_hostname]` explicitly instead of reading the delegated task's `ansible_host`.

### 7.4. Vault and Secret Sources

If Vault decryption fails or credential sources cannot be loaded, check **Vault ID, secret source, permissions inside the EE/CI, and controller config** first. Failures often happen before any target host is touched.

Never paste full `hostvars`, `extra_vars`, keys, or `ansible-vault view` output into tickets. Diagnose with sanitized metadata and use `no_log: true`/`diff: false` on tasks handling secrets.

## 8. Delegated Host Errors: Distinct from `app01` Even When Recap Shows `app01`

Suppose a play deploys an application to `app01` yet queries an API from `diag01`:

```yaml
- name: Check staging service from diag01
  ansible.builtin.uri:
    url: "https://api.staging.example.invalid/health"
    method: GET
    status_code: 200
    timeout: 5
    validate_certs: true
  delegate_to: diag01
  register: health_from_diag
```

When this task fails:

- `UNREACHABLE!` may mean **the controller cannot reach `diag01`**.
- `FAILED!` from `python3`/`requests`/HTTP libraries usually calls for checking **module requirements on `diag01`** (details vary by module version).
- `403` or `503` from the API indicates **`diag01` → API communication or API permissions/health**, not an SSH failure to `app01`.
- TLS errors may stem from **`diag01`'s** CA trust store, certificate hostname match, proxy, or system clock, because the `uri` call runs there.

Switching `delegate_to: diag01` to `delegate_to: localhost` changes both network path and runtime environment. Working on `localhost` yet failing on `diag01` points to differences in DNS, routing, firewall, proxy, CAs, or credentials at the request origin.

**Never set `validate_certs: false` to "fix" a TLS error.** Verify CAs, DNS, certificate chains, and authentication requirements. Disabling TLS verification strips transport protection.

### Delegation Does Not Grant Permissions Automatically

`diag01`'s `ansible_user`, `ansible_become_user`, `ansible_python_interpreter`, and connection settings must match `diag01`. If `app01` uses `automation` while `diag01` uses `diagnostic`, Ansible must not assume the same user or private key works on both.

Check inventory, RBAC, and secret sources. **Never loosen sudo or disable host key checking** just to push past an undiagnosed connection error.

## 9. Managed Target Errors: Separating Connectivity, Module Runtime, and Postconditions

On an undelegated target, distinguish three groups:

### 9.1. Connectivity

Symptoms such as `Connection timed out`, `Permission denied (publickey)`, or `Host key verification failed` call for checking:

- `ansible_host`, DNS, routing, port, and bastion/proxy.
- User/SSH key/agent, auth method, host key policy.
- `ansible_connection`, SSH options, timeouts, and firewalls.
- Network differences between laptop and AWX/EE.

**`ssh` working from a laptop does not prove SSH works inside an EE**, because the EE may lack the same SSH agent, mounts, CAs, or network routes.

### 9.2. Module Runtime and Permissions

Once a connection succeeds yet the module fails, distinguish:

- Missing Python or wrong interpreter selected on Linux target.
- Module requires a package/library on the target while the EE only has it on the controller.
- `become` fails due to user, sudo policy, or missing password.
- Target lacks parent path/file, filesystem is read-only, SELinux/AppArmor blocks it, or disk/inodes are full.
- OS/architecture unsupported by the active module, role, or collection version.

If `ansible.builtin.copy` writes `dest: /etc/demo/app.conf` on `app01`, a write-permission failure belongs to **`app01`**. If the same task delegates to `diag01`, the write-permission failure belongs to **`diag01`**. If the error says "local `src` not found" on the controller, it belongs to the **controller** layer. In short, **a single task spans multiple phases and can fail in different locations**.

### 9.3. Postconditions and Application State

A job can report `ok` or `changed` while the application remains unhealthy—for example, service restart succeeds yet the HTTP endpoint still returns `500`. That failure lies in **application behavior or dependencies**, not Ansible connectivity.

After fixing issues, run independent checks—`stat`, `assert`, `uri`, systemd status, app logs, or network telemetry—matching the contract to prove. Never equate playbook exit code `0` with configuration quality.

## 10. Tasks That Cannot or Should Not Be Delegated

**Not every action makes sense with `delegate_to`.** Ansible has actions that operate on the controller or without connections, such as:

- `ansible.builtin.debug`: displays controller-evaluated data.
- `ansible.builtin.add_host`: updates in-memory inventory.
- `include_*` actions depending on each plugin's attributes/support.

For actions lacking connection support, `delegate_to` does not make them execute remotely. Check the **Attributes / connection support** docs for the action before assuming delegation works.

Conversely, modules like `command`, `stat`, and `uri` generally execute on the host selected by connection or `delegate_to`. `ansible.builtin.template` renders on the controller and writes `dest` on the module-executing host. Analyze failures by **phase**: load/render/transfer/connect/execute/verify.

## 11. Delegation, `run_once`, `serial`, and Race Conditions

A subtle bug arises when a play targets **multiple hosts** and delegates a task to **one shared host**. For instance, every app host writes to the exact same report file on `diag01`:

```yaml
- name: Example with race risk - do not run concurrently
  ansible.builtin.copy:
    dest: /var/tmp/shared-status.txt
    content: "{{ inventory_hostname }}\n"
    mode: "0644"
  delegate_to: diag01
```

If the play processes `app01`, `app02`, and `app03` in parallel, they overwrite **the same file on `diag01`**; the final contents depend on task timing and lose hosts.

Ways to avoid collisions:

- **Use per-host output filenames** where appropriate: `/var/tmp/status-{{ inventory_hostname }}.txt`, validating and sanitizing filenames.
- Set `throttle: 1` on tasks touching a shared resource if serialized updates preserve correctness.
- Collect data into variables/facts and generate the combined report in a **separate play with `hosts: diag01`** or a deliberate aggregation task.
- With `run_once: true`, remember that under `serial` the task usually executes **once per batch**, not once across the entire inventory. Structure plays/batches accordingly.

`delegate_to` does not disable parallelism from `forks` and strategies. Therefore, a corrupted file on a delegated host can be a **multi-host race condition**, not a Python library or permission bug.

## 12. Bastions, Proxies, and Network Topologies: Don't Confuse with Delegation

A frequent question is: "To configure `app01` through a jump host, should I add `delegate_to: jump01`?"

**Not as a general rule.** `delegate_to` runs the task *on* `jump01`. If you want modules to configure `app01` while tunneling traffic through a bastion, use connection plugin/SSH proxy settings such as `ProxyJump` or `ProxyCommand` per network policy. Then:

- The **control node** connects to `app01` **through the bastion**.
- **Modules still run on `app01`** over normal SSH.
- The bastion **forwards the connection**; it does not become the task's delegated host.

Only if a task genuinely needs to call an API reachable solely from `jump01` does delegating to `jump01` fit. Ask **where the code must execute**, not merely where a network route opens.

For network devices using `network_cli`, `netconf`, or `httpapi`, modules run most logic on the control node over persistent connections to the device. Analyze failures per plugin; **never assume Python runs on routers/switches like on Linux targets**.

Notably, Ansible network troubleshooting docs warn that enabling `ANSIBLE_DEBUG` or persistent connection logging can leak secrets. Starting in `ansible-core` 2.22, certain controller masking mechanisms do not automatically sanitize logs emitted by the separate `ansible-connection` process. Enable deep logging only in labs with dummy credentials and strict access controls.

## 13. Control Node in AWX/Controller and Execution Environments

Moving from laptop CLI to AWX/Controller requires interpreting "controller" as the **job's actual runtime**, not simply the UI hostname.

| Operation | Local Laptop CLI | Inside AWX Execution Environment |
| --- | --- | --- |
| `delegate_to: localhost` + `command` | Runs on laptop CLI/control machine. | Runs inside the job container runtime, not the outer AWX host. |
| `lookup('file', '...')` | Reads from local controller/project path. | Reads from project/mounts exposed inside the EE. |
| `ansible-playbook --version` | Reflects local/venv install. | Reflects version baked into the selected EE image. |
| SSH to `diag01`/`app01` | Uses laptop keys/agent/network. | Uses EE-injected credentials, mounts, CAs, DNS, and network. |
| Controller Python module dependency | Uses laptop/venv Python. | Uses Python/packages inside the EE. |
| Target Python module on managed Linux | Needs dependency on target. | Still needs dependency on target. |

When a failure **occurs only in AWX**, inspect project sync revision, EE image/digest, collections, inventory, credential injection, mounts, CA trust, and execution-runtime networking. Never fix the target host by default when the discrepancy lies in the control runtime.

**Security principle:** `no_log: true` and `diff: false` reduce exposure in task output, yet do not replace RBAC, target file permissions, Vault/secret managers, or EE log controls. Never debug by printing credentials or disabling host key checking without security review.

## 14. Quick Triage Situation Matrix

| Situation | Observation | Layer | First Action |
| --- | --- | --- | --- |
| `ansible-doc` cannot find `cisco.ios.ios_interfaces` | Task has not started | Control node/EE | Check collection and FQCN inside exact runtime. |
| `lookup('file', '/secure/vars')` fails | Source missing in EE | Control node/EE | Check mounts, paths, permissions/secret source. |
| `[app01]: UNREACHABLE!` on plain `stat` | SSH to `app01` failed | Target connection path | Check `ansible_host`, SSH, proxy, credentials. |
| `[app01 -> diag01]: UNREACHABLE!` | Cannot reach helper host | Delegated connection path | Run ad-hoc check against `diag01` and helper inventory. |
| `[app01 -> diag01]: FAILED!`, missing Python | SSH to helper works, module fails | Delegated host | Check interpreter/packages on `diag01`. |
| `[app01 -> localhost]: FAILED!`, cannot write file | Local task hits restricted path | Controller/EE | Check job user and container filesystem. |
| Delegated `uri` succeeds, app still broken | HTTP 200 yet wrong body | API/postcondition | Add contract-matching response assertions. |
| `copy` missing `src` | Source file not found | Usually controller/EE | Check path in project/role and mounts. |
| `copy` lacks `dest` parent/permissions | Cannot write remote file | Target or delegate per task | Check path, owner, `become` at execution host. |
| Delegated `setup` puts facts on `app01` | Facts attached to original host | Fact delegation | Evaluate `delegate_facts: true` and `hostvars`. |
| Report on `diag01` overwritten | Multiple hosts write shared file | Concurrency | Use per-host files/`throttle`/separate play aggregation. |
| CLI passes, AWX fails | Job runtime differs from laptop | Controller/EE | Compare versions, EE image, mounts, network, credentials. |

## 15. Common Misconceptions

**"Recap lists `app01`, so `app01` must be the broken host."** False when tasks delegate. Target and execution host can differ; look for `app01 -> diag01` and task settings.

**"`delegate_to: localhost` means the author's laptop."** False in EEs, runners, or CI servers. `localhost` is the runtime executing the job at that moment.

**"Adding `delegate_to: jump01` tunnels SSH to `app01` through `jump01`."** False by default. Use connection proxy/bastion settings when forwarding connections.

**"`ansible.builtin.ping` is ICMP."** False. It tests Ansible connectivity and module execution, typically needing compatible Python on Linux hosts.

**"`ModuleNotFoundError` is always fixed by `pip install` on the controller."** False. Read the traceback and verify whether the module ran on the controller, delegated host, or managed target.

**"Adding `become: true` works everywhere."** False. Privileges and credentials are tied to each executing host/user; delegation may need different settings.

**"`debug` with `delegate_to` runs on the delegated host."** False for actions lacking connection support; `debug` is a controller-side action.

**"One unreachable host can be ignored and the rollout declared successful."** False if that host is in required scope. Classify, restore connectivity, and verify actual state.

## 16. Controlled Incident Investigation Checklist

When an Ansible task fails, walk through this checklist:

- [ ] Record task name, module FQCN, Git revision, Ansible/collection/EE versions, and job ID if applicable.
- [ ] Verify `hosts`, `--limit`, `inventory_hostname`, and full required host count.
- [ ] Check whether the task uses `delegate_to`; if so, identify the delegated host and its connection settings.
- [ ] Separate **parse/controller**, **UNREACHABLE**, and **post-execution FAILED** errors.
- [ ] Run `ansible-inventory` and `--list-hosts` before attempting target changes.
- [ ] On connection errors, run ad-hoc `ansible.builtin.ping` against **the exact target/delegated host**.
- [ ] If suspecting missing remote Python, run read-only `ansible.builtin.raw` in lab.
- [ ] On path/template/lookup errors, identify whether files are read on the controller/EE or written on target/delegate.
- [ ] On permission errors, inspect user and `become` at the **actual execution location** without loosening credentials recklessly.
- [ ] With delegation, check `hostvars[inventory_hostname]` and what `ansible_host` resolves to in current context.
- [ ] With facts, check whether `delegate_facts: true` is needed.
- [ ] With shared delegated resources, check contention from `forks`/`serial`/`run_once`/`throttle`.
- [ ] With bastions or network devices, verify connection plugins and proxy paths rather than abusing delegation.
- [ ] Protect secrets: never paste full vars, credentials, raw debug logs, or sensitive payloads into tickets.
- [ ] After fixing, re-run on narrow scope, inspect actual host state, verify idempotency, and expand rollout only with evidence.

**Conclusion:** In Ansible, **the managed host selected by the play**, **the host executing the module**, and **the node orchestrating the task** can all be different machines. `inventory_hostname` identifies the original target; `delegate_to` redirects execution of a single task; and lookups, Jinja2, action plugins, connections, Python modules, and APIs fail at distinct layers. Accurate troubleshooting starts by confirming **where the task runs and which phase failed**, before deciding whether to fix the controller/EE, delegated host, managed target, or external service. This keeps incident response precise and avoids unnecessary edits or privilege escalation on unrelated hosts.

### Official Documentation

- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Error handling: failed, unreachable, and clear_host_errors](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html)
- [Ansible — Inventory variables, ansible_host, and hostvars](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — ansible-playbook CLI, syntax-check, list-hosts, and limit](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Network Debug and Troubleshooting Guide](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
- [Ansible — ansible.builtin.ping](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html)
- [Ansible — ansible.builtin.raw](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
