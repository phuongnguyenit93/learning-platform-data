# Creating Custom Facts and Managing Local Facts Directories

Ansible can automatically gather information from managed hosts, such as operating system, network addresses, memory, and hostname. This information is called **facts**. In real-world operations, however, you also need custom data that Ansible does not know out of the box: the deployed application version, operational environment, responsible team name, or an indicator of whether a configuration exists.

**Custom facts in the form of local facts** let you place that data into files ending in `.fact` on the **managed host**. When gathering facts, Ansible reads them and loads the results into the `ansible_facts['ansible_local']` namespace.

This lesson belongs to the **Facts** chapter of the Ansible infrastructure configuration automation module. You will create and manage facts directories, write data using JSON/INI or executable programs, reload facts within the same playbook, validate data with Jinja2, and understand impacts on inventory, roles, Vault, and consistent multi-host operations.

**Learning outcomes:** After this lesson, you can determine where to place `.fact` files, control file permissions, access `ansible_local`, run a self-contained lab on `localhost`, and troubleshoot common issues when facts are missing or stale.

## 1. Distinguishing Custom Facts from Other Variable Sources

Ansible provides several ways to feed data into playbooks. Three concepts are often loosely called "facts," yet have different lifecycles:

| Mechanism | Data Source | Where It Lives | Typical Read/Write Usage |
| --- | --- | --- | --- |
| **Gathered facts** | Information retrieved from the system by `ansible.builtin.setup` | Host's `ansible_facts` variable during the run; may use fact cache | `gather_facts: true`, `ansible.builtin.setup` |
| **Custom local facts** | `*.fact` files placed on the target host by administrators | File contents reside on target host; values injected into `ansible_local` on gather | Create file then call `setup`, access `ansible_facts['ansible_local']` |
| **Facts created via `set_fact`** | Expressions, variables, and task results at runtime | Host variable for the current run; cacheable via separate mechanism | `ansible.builtin.set_fact` |
| **Inventory variables** | `group_vars`, `host_vars`, inventory plugins | Project or inventory system configuration data | `hostvars`, direct variables in tasks |

Custom local facts are well suited for **host metadata** supplied by an administrative workflow, such as:

- Which application group or environment label the machine belongs to?
- Which policy was used to register/initialize a component?
- What packaged configuration version is installed?
- Whether a checked configuration file currently exists?

Data from local facts is strictly **what the file on the target machine declares or what the program outputs**. Ansible does not validate the business accuracy of that data on your behalf. For example, an `app.fact` file stating version `2.0` does not prove the application is actually running version `2.0` without a corresponding verification step.

> **Key point:** "Local" in *local facts* means the data resides locally on the **managed node**. It does not mean Ansible automatically reads a `facts.d` directory on the control node when managing remote machines.

## 2. Facts Directory Structure and Naming Rules

On Linux/Unix systems managed normally, the `ansible.builtin.setup` module looks for custom local facts in the default directory:

```text
/etc/ansible/facts.d/
```

Example:

```text
Managed node: web01
└── /etc/
    └── ansible/
        └── facts.d/
            ├── app.fact          # Static JSON
            ├── deployment.fact   # Static INI
            └── runtime.fact      # Executable script, outputs JSON
```

Important rules:

1. **File names must end in `.fact`** to be processed as local facts. Files like `app.json` or `deployment.ini` in the same directory do not automatically become local facts.
2. For **non-executable files**, the content must be valid JSON or INI.
3. For **executable files**, Ansible executes the file and expects **valid JSON on stdout**.
4. The portion of the file name before `.fact` becomes the key under `ansible_local`—for example, `app.fact` → `ansible_local['app']`.
5. With multiple hosts, **each host has its own directory and data**. A file on `web01` does not automatically appear on `web02`.
6. A custom facts path can be passed via the **`fact_path`** parameter of the `ansible.builtin.setup` module. This is convenient for learning in a lab environment without writing to `/etc`.

To inspect whether the directory exists on a Linux machine, use read-only commands:

```bash
ls -ld /etc/ansible/facts.d
ls -la /etc/ansible/facts.d
```

If the directory does not exist yet, that is not necessarily an Ansible error. The system may never have had custom local facts deployed. In production environments, let a playbook or role ensure the directory exists with proper ownership.

### 2.1. Distinguishing the Facts Directory from Project Variable Directories

| Path | Where Does It Normally Live? | Intended Consumer |
| --- | --- | --- |
| `inventories/prod/group_vars/` | Repository / control node | Ansible loads variables per inventory group |
| `inventories/prod/host_vars/` | Repository / control node | Ansible loads variables per inventory host name |
| `roles/web/vars/` | Repository / control node | Variables managed within role scope |
| `/etc/ansible/facts.d/` | **Managed Linux host** | `setup` reads local facts from that host |
| `/tmp/ansible-facts-lab/` | Machine chosen as lab host | Custom facts directory when calling `setup: fact_path: ...` |

`group_vars` and `host_vars` express configuration policy driven from the project. Local facts express metadata present on the target system. You can combine them in the same Jinja2 template, but you must know which data source is authoritative for the decision being executed.

## 3. Creating Static Custom Facts with JSON

JSON is a clear choice when you want to store fields with explicit data types: strings, numbers, booleans, lists, and nested objects.

Suppose a Linux host has `/etc/ansible/facts.d/app.fact` with contents:

```json
{
  "application": {
    "name": "demo-api",
    "port": 8080,
    "enabled": true
  },
  "metadata": {
    "environment": "lab",
    "owner_team": "platform"
  }
}
```

When Ansible reads this file via `setup`, the corresponding part of the result has the conceptual structure:

```yaml
ansible_facts:
  ansible_local:
    app:
      application:
        name: demo-api
        port: 8080
        enabled: true
      metadata:
        environment: lab
        owner_team: platform
```

In Jinja2, you can read:

```yaml
- name: Print application name from custom fact
  ansible.builtin.debug:
    msg: >-
      {{ ansible_facts['ansible_local']['app']['application']['name'] }}
      is declared on port
      {{ ansible_facts['ansible_local']['app']['application']['port'] }}
```

Breaking down the access path:

```text
ansible_facts
  └── ansible_local
       └── app                   <- file name app.fact
            ├── application
            │    ├── name
            │    ├── port
            │    └── enabled
            └── metadata
                 ├── environment
                 └── owner_team
```

The number `8080` in JSON is a **number** and `true` is a **boolean**. If the file contains `"8080"` or `"true"`, those become strings. Pay attention to data types when using them in conditionals or arithmetic.

### 3.1. Creating the File with Ansible Modules

On an authorized Linux host, the typical workflow is creating the directory and copying the `.fact` file into place:

```yaml
- name: Ensure facts directory exists
  ansible.builtin.file:
    path: /etc/ansible/facts.d
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Install local fact app
  ansible.builtin.copy:
    src: files/app.fact
    dest: /etc/ansible/facts.d/app.fact
    owner: root
    group: root
    mode: "0644"
```

These two tasks require appropriate permissions, usually run under a play with `become: true` on Linux. In the `copy` task, `src: files/app.fact` is the source file from the control node/repository via Ansible's file lookup; `dest` is the file created on the target machine.

Be careful to set `mode: "0644"` for static facts because they **do not need execute permissions**. Do not mechanically assign `0755` to every `.fact` file: adding the execute bit causes Ansible to attempt running the file as a program.

### 3.2. When Is JSON Suitable?

JSON is convenient for nested metadata structures. For static facts, it also lets management tools validate formatting prior to deployment. Do not include `# ...` comments or trailing commas, as standard JSON does not support them.

A JSON `.fact` file does not need a top-level `ansible_local` key; the `setup` module automatically places the data under `ansible_local[<file-name>]`.

## 4. Creating Static Custom Facts with INI

INI uses sections and `key=value` pairs, making it suitable for flat metadata.

Example `/etc/ansible/facts.d/deployment.fact`:

```ini
[general]
release = 2026.12
environment = lab
owner = platform

[features]
metrics_enabled = yes
worker_count = 3
```

The result is grouped by file name and section:

```yaml
ansible_local:
  deployment:
    general:
      release: "2026.12"
      environment: lab
      owner: platform
    features:
      metrics_enabled: "yes"
      worker_count: "3"
```

Unlike JSON, the INI parser typically returns **strings** for values, including `3` and `yes`. Therefore, when performing arithmetic or boolean checks, cast types intentionally:

```yaml
- name: Process INI fact with expected data types
  ansible.builtin.debug:
    msg:
      workers: "{{ ansible_facts['ansible_local']['deployment']['features']['worker_count'] | int }}"
      metrics_enabled: "{{ ansible_facts['ansible_local']['deployment']['features']['metrics_enabled'] | bool }}"
```

In INI, **option/key** names are typically normalized to lowercase by the parser. For example, if you declare `OwnerTeam = Platform`, do not expect to access it as `OwnerTeam`; use lowercase key names consistently from the start.

**Which to choose:** JSON when you have objects/lists, numbers, and typed booleans; INI when managing simple section-based info and willing to cast types in consuming tasks.

## 5. Creating Dynamic Custom Facts with an Executable Script

Sometimes you want a local fact to reflect a state checked on the target host, such as whether an application's configuration file exists. In that case, `.fact` can be an executable program.

Example `/etc/ansible/facts.d/runtime.fact` using Python 3:

```python
#!/usr/bin/env python3
import json
from pathlib import Path

config_file = Path("/etc/demo-api/config.yml")

result = {
    "application": {
        "config_present": config_file.is_file(),
        "config_path": str(config_file),
    }
}

print(json.dumps(result))
```

Requirements for Ansible to treat this file as an executable fact:

- The file name ends with **`.fact`**.
- Has a **shebang** pointing to an available, compatible interpreter.
- Has execute permissions, e.g., `mode: "0755"`, with tightly controlled owner/group.
- Runs successfully under the user context used by `setup`.
- **Stdout contains only valid JSON**. Diagnostic logs, banners, or arbitrary messages on stdout can cause JSON parsing to fail.

If the script needs to report diagnostic errors, use stderr safely and return an appropriate exit code; avoid printing sensitive info. Fact scripts should be fast, repeatable, and side-effect-free.

When `runtime.fact` returns well-formed JSON, a playbook can read:

```yaml
- name: Display file-check fact
  ansible.builtin.debug:
    msg:
      config_present: >-
        {{ ansible_facts['ansible_local']['runtime']['application']['config_present'] }}
      config_path: >-
        {{ ansible_facts['ansible_local']['runtime']['application']['config_path'] }}
```

The `config_present` value is evaluated **when the script executes during fact gathering**. It can change on a subsequent gather if the checked file appears or disappears.

### 5.1. Differences Between Static Files and Scripts

| Criterion | Static JSON/INI | Executable `.fact` Script |
| --- | --- | --- |
| Recommended permissions | `0644` if containing no sensitive data | `0755` if execution is needed |
| When is fresh data produced? | When file contents are updated and facts are reloaded | Each time the script runs during fact gathering |
| Output data format | JSON or INI | **Valid JSON on stdout** |
| Dependencies | Facts parser | Interpreter, packages, and permissions required by the script |
| Risks | Stale metadata, sensitive info in file | Code execution on host, runtime cost, and system dependencies |

Because executable fact scripts **actually run**, deploy only reviewed code from trusted sources. If `setup` runs with `become: true`, the script may execute with corresponding elevated privileges; file ownership and updates must be strictly controlled.

## 6. Gathering and Reading Local Facts with `setup`

### 6.1. Default Fact Gathering Before Tasks

A play with:

```yaml
---
- name: Read Linux host info
  hosts: web
  gather_facts: true

  tasks:
    - name: Print local fact if present
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts.get('ansible_local', {}).get('app', {}) }}
```

When `gather_facts: true`, Ansible performs fact gathering before executing the task list. In standard Linux environments with the default directory, existing local facts in `/etc/ansible/facts.d` are loaded into `ansible_facts['ansible_local']`.

If `app.fact` does not exist yet, accessing `ansible_facts['ansible_local']['app']` directly can raise an undefined error. The `get(..., {})` pattern above is strictly for **inspection**; for mandatory data, use `assert` to clearly report missing facts.

### 6.2. Deliberately Re-Gathering After Creating the File

This is an easy pitfall to miss:

```text
Play starts: gather_facts=true
           |
           v
Ansible reads existing .fact files
           |
           v
Copy task creates new /etc/ansible/facts.d/app.fact
           |
           v
ansible_facts['ansible_local'] has NOT updated automatically
           |
           v
Call setup again to read the new file
           |
           v
Subsequent tasks now use the newly created fact
```

To reload:

```yaml
- name: Reload local facts after copying file
  ansible.builtin.setup:
    filter:
      - ansible_local
```

If you used a different facts path, also pass `fact_path`:

```yaml
- name: Read facts from lab directory
  ansible.builtin.setup:
    fact_path: /tmp/ansible-facts-lab
    filter:
      - ansible_local
```

The `filter` parameter tells the module to return only keys matching the filter, keeping output concise. `fact_path` specifies where to look for `.fact` files **on the managed host**. Even if `gather_facts: false`, you can still call `setup` explicitly right when local facts are needed.

### 6.3. Testing via Ad Hoc Command

With an inventory containing host `web01`, read local facts from the default directory:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.setup \
  -a '{"filter": ["ansible_local"]}'
```

If using a custom directory:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.setup \
  -a '{"fact_path": "/tmp/ansible-facts-lab", "filter": ["ansible_local"]}'
```

This is Bash syntax. In PowerShell, JSON shell quoting may need adjustment. Results must be interpreted **per host**: one host having `app.fact` does not mean other hosts have the file.

Note: `filter` affects only the returned facts payload; it is not a security boundary. Do not treat `setup` output as safe to share if custom facts contain internal data.

## 7. Complete Practice: Managing Facts in a Lab Directory

This lab is designed to run over **`localhost` with a local connection**, requiring no external VMs and writing nothing to `/etc`. You will create a JSON `.fact` file, reload it with `setup`, verify the values, and re-run to observe idempotence of the file-management tasks.

### 7.1. Project Structure

```text
ansible-local-facts-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

The host running Ansible needs `ansible-core` and a compatible Python for the `file`, `copy`, and `setup` modules.

### 7.2. Writing `site.yml`

```yaml
---
- name: Create and gather custom local fact in lab
  hosts: lab
  gather_facts: false

  vars:
    lab_fact_path: /tmp/ansible-facts-lab

  tasks:
    - name: Ensure lab facts directory exists
      ansible.builtin.file:
        path: "{{ lab_fact_path }}"
        state: directory
        mode: "0755"

    - name: Create non-executable JSON app.fact file
      ansible.builtin.copy:
        dest: "{{ lab_fact_path }}/app.fact"
        mode: "0644"
        content: |
          {
            "application": {
              "name": "demo-api",
              "port": 8080,
              "enabled": true
            },
            "metadata": {
              "environment": "lab",
              "owner_team": "platform"
            }
          }

    - name: Load local facts from newly created directory
      ansible.builtin.setup:
        fact_path: "{{ lab_fact_path }}"
        filter:
          - ansible_local

    - name: Verify app fact was loaded
      ansible.builtin.assert:
        that:
          - "'app' in ansible_facts['ansible_local']"
          - "ansible_facts['ansible_local']['app']['application']['name'] == 'demo-api'"
          - "(ansible_facts['ansible_local']['app']['application']['port'] | int) == 8080"
          - "ansible_facts['ansible_local']['app']['application']['enabled'] | bool"
        fail_msg: "Local fact app was not loaded or has invalid values"

    - name: Print non-sensitive values for verification
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          app_name: "{{ ansible_facts['ansible_local']['app']['application']['name'] }}"
          port: "{{ ansible_facts['ansible_local']['app']['application']['port'] }}"
          environment: "{{ ansible_facts['ansible_local']['app']['metadata']['environment'] }}"
```

How to read this playbook:

1. `gather_facts: false` skips the initial automatic gather, because the lab facts directory **has not been created yet** when the play begins.
2. `ansible.builtin.file` ensures `/tmp/ansible-facts-lab` exists.
3. `ansible.builtin.copy` creates `app.fact` as JSON, **without execute permissions**.
4. `ansible.builtin.setup` reads data from the custom `fact_path`.
5. `ansible.builtin.assert` verifies the fact name, data types, and expected values.
6. `ansible.builtin.debug` prints a few non-sensitive fields for easy inspection.

With `ansible_connection=local`, the control node and lab managed node are physically the same machine; this is strictly a practice convenience. When running over an SSH inventory to another host, the directory and `.fact` file are created on **that machine**.

### 7.3. Running and Verifying Output

From `ansible-local-facts-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

When all steps succeed, the `assert` task reports **ok** and `debug` shows the matching values:

```yaml
msg:
  inventory_host: localhost
  app_name: demo-api
  port: 8080
  environment: lab
```

This is an **illustration of the values**; formatting may vary by callback plugin and Ansible version. The play recap typically shows `failed=0`, `unreachable=0` after a successful run.

Run a second time:

```bash
ansible-playbook -i inventory.ini site.yml
```

Because the directory and `app.fact` contents already match, the `file` and `copy` tasks normally transition to **`changed: false`**, illustrating consistent state management. `setup`, `assert`, and `debug` do not intentionally alter configuration.

You can inspect the written fact directly on the lab machine:

```bash
ls -l /tmp/ansible-facts-lab/app.fact
cat /tmp/ansible-facts-lab/app.fact
```

Try an ad hoc `setup` call to inspect the namespace:

```bash
ansible -i inventory.ini lab \
  -m ansible.builtin.setup \
  -a '{"fact_path": "/tmp/ansible-facts-lab", "filter": ["ansible_local"]}'
```

**Check-mode limitation in the lab:** On the very first run with `--check`, `file` and `copy` only simulate creating the directory/file, so the subsequent `setup` cannot read the fact as expected. Run the lab for real on `localhost` first, and only then try `--check --diff` to observe anticipated changes. `--diff` can display file contents; never use it with secrets.

### 7.4. Updating a Fact and Re-Gathering

In the lab, change `"port": 8080` to `"port": 9090` inside the **`copy` task content**, and update the expected `assert` check to `9090`. Re-run the playbook so the file on the host is updated and `setup` reads the new value.

Keeping both steps is essential: **updating the `.fact` file** and **re-gathering facts**. Changing contents on disk does not automatically refresh values already loaded in the memory of the running playbook.

## 8. Organizing Custom Facts Across Multiple Hosts and Roles

When moving from a lab to multiple Linux hosts, manage `.fact` files like any standard configuration resource with Ansible. A project layout might look like:

```text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── roles/
│   └── local_facts/
│       ├── files/
│       │   └── app.fact
│       └── tasks/
│           └── main.yml
└── site.yml
```

A role can ensure the directory and file exist at the default path, then reload:

```yaml
---
- name: Ensure Linux facts directory exists
  ansible.builtin.file:
    path: /etc/ansible/facts.d
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true

- name: Deploy reviewed app.fact
  ansible.builtin.copy:
    src: app.fact
    dest: /etc/ansible/facts.d/app.fact
    owner: root
    group: root
    mode: "0644"
  become: true

- name: Re-gather local facts
  ansible.builtin.setup:
    filter:
      - ansible_local
  become: true
```

Inside a role, `src: app.fact` in `copy` is resolved via Ansible's file lookup rules, including `roles/local_facts/files/`. `become: true` permits managing `/etc/ansible/facts.d` when the SSH account has valid privilege escalation.

After the role runs, subsequent roles or tasks can read `ansible_facts['ansible_local']['app']` for metadata. Custom fact data should **be designed as a stable interface**: file names, keys, types, and field meanings must be agreed upon between producers and consumers.

### 8.1. Combining Inventory Vars and Local Facts

Suppose the inventory declares:

```yaml
# Example variable in group_vars/web.yml
deployment_environment: prod
```

Meanwhile, the local fact on the machine states:

```json
{
  "metadata": {
    "environment": "staging"
  }
}
```

The two values may disagree. Do not silently treat them as identical. The inventory can express the **intended environment**, while the local fact reflects **metadata stored on the host**.

You can detect discrepancies using an assertion task:

```yaml
- name: Detect mismatched metadata
  ansible.builtin.assert:
    that:
      - ansible_facts['ansible_local']['app']['metadata']['environment'] == deployment_environment
    fail_msg: "Host environment metadata does not match inventory"
```

In real projects, define which source is the **authoritative source of truth** for each attribute. Local facts are great for drift detection, but should not be used to rubber-stamp arbitrary deviations from desired configuration.

### 8.2. Standardizing Formats and Permissions Across Multiple Hosts

Standardize file names (`app.fact`, `deployment.fact`), JSON/INI schemas, ownership, and permissions. Across large fleets, storing source files in a role and deploying them via `copy`/`template` keeps changes reviewable and reproducible.

If facts must vary per environment or host, use `group_vars`, `host_vars`, or Jinja2 templates as **inputs** to generate `.fact` files. Manage file writes with idempotent modules and re-gather after changes.

## 9. Permissions, Safety, and Performance

### 9.1. Directory Permissions and Executable Facts

Static JSON/INI files normally only need read permission for the account executing `setup`. Mode `0644` and directory mode `0755` are common defaults for **non-sensitive metadata**. In environments requiring restricted read access, choose tighter permissions suitable for the Ansible account and system policy.

An executable fact is **code running on the managed node**. If `setup` runs as root, a `.fact` file becomes a root code-execution path. Therefore:

- Scripts must have trusted ownership, a centrally managed location, and restricted write permissions.
- Deploy only reviewed code with verified output.
- Never allow low-privilege users to overwrite a script executed by Ansible with higher privileges.
- Avoid scripts that run state-changing commands or make unnecessary network calls during fact gathering.

### 9.2. Custom Facts and Secrets

Local facts are gathered data meant for playbook consumption; `setup` outputs, `debug`, fact caches, or logs can expose this data. **Do not use local facts as a store for passwords, tokens, or private keys.**

For secrets, consider Ansible Vault or an appropriate secrets manager; control output with `no_log` on sensitive tasks. Vault primarily protects data at rest, while decrypted data still requires access and logging controls.

### 9.3. Caching and Fact Freshness

There are two separate state layers:

1. **The `.fact` file on the host:** persists after the playbook ends until updated or removed.
2. **The `ansible_facts` variable in the Ansible run:** reflects gathering results and does not automatically watch the file continuously.

With persistent **fact caching**, Ansible can reuse stored facts across runs depending on configuration. This lowers gathering overhead, yet raises the risk of acting on stale data if custom facts or host state changed.

When a deployment decision relies on the latest data, **re-gather with `ansible.builtin.setup` using the right `fact_path`** and verify the actual value. Do not assume that updating a file updates cached facts immediately.

### 9.4. Keeping Gathering Lightweight

A slow fact script can slow down `gather_facts` across hundreds of hosts. Minimize expensive operations, limit dependencies, handle missing files cleanly, and keep execution time reasonable. If you need data from an API or central management system, you do not have to force every query into an executable local fact; consider an inventory plugin, a dedicated lookup/plugin, or an appropriate task instead.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No `ansible_local` or missing `app` | `setup` hasn't run, file lacks `.fact` extension, wrong `fact_path`, or file not created yet | Check gather timing, `ls` on host, and `setup: fact_path` |
| File exists on control node, yet host doesn't see it | Local facts placed on wrong machine | Use `copy`/role to place file on managed node; verify on target host |
| `app.json` is not loaded | Extension is not `.fact` | Rename to `app.fact` if intended as a local fact |
| `Failed to parse` / invalid JSON | Malformed JSON file or script printed non-JSON text | Inspect actual output and JSON syntax; stdout must contain JSON only |
| `.fact` script does not execute | Missing executable bit, bad shebang, missing interpreter, or permissions | Check `ls -l`, interpreter, test running script as the target user |
| Static JSON file fails while Ansible tries to execute it | Execute permission accidentally set on static JSON file | Use `mode: "0644"` for static facts |
| INI value `"yes"` fails conditional | INI data is string-typed, not cast yet | Use `| bool`, `| int` as needed; avoid type assumptions |
| `ansible_local` unchanged after `copy` task | Facts were gathered before file changed | Re-run `setup` after updating file |
| `ansible_local['app']['port']` undefined | JSON nests `port` under `application` | Check actual structure; use `['app']['application']['port']` |
| Works on one host, missing on another | Each host has separate directory, deployment, or permissions | Limit check per host; compare inventory and files on disk |
| `--check` reports missing fact in fresh lab | File-creation task only simulated; `setup` has no real file to read | Run lab for real on localhost or pre-stage data |
| Play slow during `gather_facts` | Slow executable fact or unavailable dependencies | Profile script runtime and reduce costly operations |
| Data leaked in `debug` or `setup` | Fact contains secrets or uncontrolled output | Never store secrets in facts; audit sources and logging systems |

An orderly investigation path:

```text
Host in inventory / connectivity
               |
               v
fact_path directory on managed node
               |
               v
*.fact file names and permissions
               |
               v
JSON/INI format or script stdout
               |
               v
Most recent setup/gather_facts execution
               |
               v
ansible_facts['ansible_local'] namespace
               |
               v
Conditionals/templates consuming the fact
```

Do not edit Jinja2 expressions before confirming the fact file is installed on the **right host**, at the **right path**, and **re-gathered**. Also, `SUCCESS` from `setup` only means the module ran cleanly; you still must verify required business keys hold valid values.

## 11. Self-Check Exercises

Consider a Linux host with a non-executable file `/etc/ansible/facts.d/component.fact`:

```json
{
  "service": {
    "name": "billing-api",
    "port": 9090,
    "healthy": false
  },
  "owner": {
    "team": "backend"
  }
}
```

Answer the following:

1. Under which key in `ansible_facts['ansible_local']` will the fact appear?
2. Write Jinja2 expressions to read the service port and owning team name.
3. What data type does `healthy` have when loaded from JSON?
4. If the file is renamed to `component.json` with identical content, will `setup` still process it as a local fact?
5. If you create the file in a task after `gather_facts: true` already ran, what must you do before using the new values?
6. An executable `runtime.fact` script prints `Checking...` before its JSON. What can happen?
7. Why must write permissions on fact scripts be controlled if a playbook uses `become: true`?
8. If the file is stored at `/tmp/custom-facts/component.fact`, which parameter must you pass when calling `setup`?

**Explained answers:**

1. The **`component`** key, derived from the file name `component.fact`.
2. Port: `ansible_facts['ansible_local']['component']['service']['port']`; team: `ansible_facts['ansible_local']['component']['owner']['team']`.
3. **Boolean**, with value `false`, because JSON natively supports booleans.
4. **No.** Local facts require files with the `.fact` suffix.
5. Call **`ansible.builtin.setup`** again after the file exists or has been updated to load the new values.
6. **JSON parsing can fail**, because stdout is no longer a single valid JSON document.
7. The script may run with elevated privileges; loose write permissions could allow unauthorized users to alter executed code.
8. Use `fact_path: /tmp/custom-facts` in the `ansible.builtin.setup` task, ensuring that path is on the **managed node**.

### Applied Exercise: Deciding When to Use Local Facts

You operate a `web` group of 20 hosts. Inventory stores `web_version_expected`, the application version that must be deployed. A tool on each host can report the actual installed version.

Propose data sources for the two values:

- **Target version:** should come from the repository/inventory and go through change review.
- **Observed version on host:** can come from a trusted executable local fact or an appropriate state-checking task.

Then use `ansible.builtin.assert` or an appropriate verification mechanism to compare them. Do not write the observed value back as the "target version" and treat it as the desired state.

## 12. Checklist Before Using Custom Facts in Production Projects

- [ ] Identify which data should come from target hosts and which must be managed in inventory or repository.
- [ ] Local fact file names end in `.fact` and map clearly to keys under `ansible_local`.
- [ ] Static JSON/INI files have **non-executable** permissions; scripts have a shebang, executable bit, and print only valid JSON on stdout.
- [ ] Default `/etc/ansible/facts.d` or custom `fact_path` exists on the **correct managed node**.
- [ ] Files and directories have appropriate owner, group, and mode; fact scripts cannot be modified by untrusted users.
- [ ] JSON/INI key names and data types match consuming tasks/roles.
- [ ] `ansible.builtin.setup` is called **after** installing or updating `.fact` files.
- [ ] Tasks requiring data are guarded by `assert` with clear error messages.
- [ ] No passwords, tokens, or private keys are stored in facts; secrets are managed via Vault or appropriate tools.
- [ ] Tested on a single host/lab before rolling out to multiple hosts, especially with executable facts and `become`.
- [ ] Evaluated the impact of fact caching, data freshness, and fact script execution time.
- [ ] Confirmed the distinction between metadata **reported by the host** and configuration **requested by the inventory**.

**Remember:** Custom local facts bring managed node metadata into Ansible via **`.fact` files** and the **`ansible_facts['ansible_local']`** namespace. Managing them with idempotent modules, re-gathering after changes, controlling permissions, and separating observed data from desired state will keep your playbooks, roles, and multi-host operations auditable and reproducible.
