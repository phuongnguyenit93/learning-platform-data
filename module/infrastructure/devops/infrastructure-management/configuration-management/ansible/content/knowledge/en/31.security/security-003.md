# Evaluating Trust Boundaries of Lookups, Templates, and Plugins in Ansible

Ansible is often thought of as a tool that "runs YAML," but a playbook does not contain only static data. When Ansible processes inventories, variables, Jinja2 expressions, `lookup` calls, filters, and plugins, part of that logic **executes directly on the control node (controller)** or inside the automation system's **Execution Environment (EE)**. A variable coming from a pull request, a template loaded from an unvetted repository, or a collection from an untrusted source can cross the boundary between **untrusted data** and **code with access to sensitive resources**.

For instance, suppose an operator uses Ansible Vault to protect a production password, yet runs a playbook modified by someone without production privileges. If that playbook can call arbitrary lookups or plugins in a job holding production credentials, simply hiding the password from the playbook author is **not enough** to establish a security boundary. Likewise, a template filename built from external data or a shell command assembled from inventory variables can alter what data gets read or which commands get executed.

This lesson belongs to the **Security** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. It builds on inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and multi-host operations. The goal is to evaluate **who controls each input, what code runs where, what permissions that code holds, and where sensitive data can flow**.

After this lesson, you will be able to:

- Distinguish input data, Jinja2 expressions, templates, lookups, filters, and executable plugins.
- Trace data flows from inventory/SCM/APIs to the controller, managed nodes, logs, and target files.
- Explain why `file`, `env`, and especially `pipe` lookups must be evaluated under the controller/EE's privileges.
- Identify risks when template names, file paths, host patterns, commands, or plugin names are controlled by untrusted sources.
- Design safeguards such as allowlists, fixed data structures, `command.argv`, `!unsafe`, `no_log`, authorization boundaries, and dependency vetting.
- Define the limits of Ansible Vault, `--check`, YAML linting, and FQCNs with respect to security.

## 1. What Is a Trust Boundary?

A **trust boundary** is where data or code from a lower-privilege party enters a component operating at a higher privilege level. The question is not simply "is the input valid YAML?"—it is "can this input cause the system to perform an action that the higher-privilege owner did not intentionally authorize?"

Examples of trust boundaries in Ansible:

- Contents of a contributor pull request entering a playbook executed by a production runner.
- Inventory variables sourced from cloud tags or a CMDB entering Jinja2 and constructing file paths or commands.
- A user-supplied filename passed into `lookup('file', ...)` on the controller.
- A collection downloaded from a registry entering the **plugin search path** of an EE that has credential access.
- A secret decrypted from Vault flowing into a template, module, callback, or CI log.

```mermaid
flowchart LR
    U["Input sources<br/>SCM, inventory, API, survey, extra vars"] --> V["Variables + Jinja2 expressions"]
    V --> L["Lookup / filter / template / plugin"]
    E["Controller / Execution Environment<br/>files, env, tokens, SSH keys, network rights"] --> L
    L --> A["Task / module / connection"]
    A --> H["Managed hosts"]
    A --> O["Stdout, callbacks, logs, artifacts"]
    L --> O
```

The diagram does not claim every plugin behaves identically. It highlights where **executed code and readable data** must be controlled. For a task using a plugin on the controller, the plugin's privilege level depends on the execution environment and credentials granted to the job; it is not automatically restricted to the privilege level of whoever supplied a variable.

### Four questions when analyzing an expression

1. **Who controls it?** Someone with Git write access? Whoever sets `-e`? Cloud tag sources? A service account? A release approver?
2. **How is it interpreted?** As a plain data string, a Jinja2 expression, a path, a plugin name, a shell command, or YAML content that Ansible will parse?
3. **Where does it run, and with what privileges?** Controller/EE, managed node, cloud API controller, or a process outside Ansible?
4. **What are the observable consequences?** Reading controller files, modifying hosts, leaking into logs, calling external APIs, or overwriting configurations?

You cannot answer these fully just by reading the playbook file. You must know who can edit the repository, which identity runs the job, where collections are loaded from, and what system holds secrets.

## 2. Classifying Data Sources by Trust Level

| Input Source | Example | How Much Can It Be Trusted? |
| --- | --- | --- |
| Playbook/role code on a protected branch | Reviewed `roles/web/tasks/main.yml` | Trusted only to the extent that review workflows and branch write restrictions are actually enforced. |
| Inventory stored in SCM | Hostnames, `app_port`, `profile` vars | May be modified via PRs; validate inputs even when YAML is valid. |
| Dynamic inventory from cloud APIs | Tags, hostnames, metadata | Multiple users or processes may edit cloud tags; never treat tags as trusted code. |
| Extra vars or AWX surveys | `deployment_env`, `config_profile` | Whoever has launch permissions controls values; should not arbitrarily pick paths or plugins. |
| Secrets supplied by Vault/secret manager | `db_password`, API tokens | Values are authenticated/issued per policy, yet their usage and outputs must still be protected. |
| Templates from third-party collections | `.j2`, filter plugins, lookup plugins | Executable code or interpretable data; requires source and version vetting. |
| Values returned from tasks | `register`, command/API output | May contain external data, uncontrolled strings, or secrets; not automatically "clean" just because it is in an Ansible variable. |

**Key point:** trust depends on more than storage location. A YAML file inside an internal repository could still originate from an unreviewed PR. Conversely, a value from an identity-verified API might still contain special characters or violate the task's data contract.

## 3. Where Do Lookups Run and What Privileges Do They Have?

Lookup plugins are used inside Jinja2 expressions to fetch data from external sources. Lookups normally **execute on the controller** (or inside the EE where Ansible is running), not on the managed host like a typical Linux module.

Example:

```yaml
---
- name: Illustrate a lookup running on the controller side
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    sample_path: "{{ playbook_dir }}/data/message.txt"

  tasks:
    - name: Read a controller-side file with lookup
      ansible.builtin.set_fact:
        sample_text: "{{ lookup('ansible.builtin.file', sample_path) }}"

    - name: Report only character count without printing source data
      ansible.builtin.debug:
        msg: "Read {{ sample_text | length }} characters from lab data."
```

The playbook assumes `data/message.txt` has already been created next to the playbook. Even if `hosts` were changed to a remote machine, `lookup('ansible.builtin.file', ...)` would still read a **path on the controller/EE**. It is not equivalent to the `ansible.builtin.slurp` module or a task reading files on the managed node.

### Some common lookups

| Lookup | Data Source or Effect | Boundary to Inspect |
| --- | --- | --- |
| `ansible.builtin.file` | Reads file contents on the controller | Is the path controlled by a variable? Does the file hold secrets? |
| `ansible.builtin.env` | Reads environment variables of the Ansible process | What credentials or metadata exist in the EE/runner? |
| `ansible.builtin.pipe` | Executes a command and captures output on the controller | Where is the command string built from; are there shell chars or side effects? |
| `ansible.builtin.password` | May manage passwords generated/saved in a local file | Where is the output file located, who can read it, and is it cleaned up? |
| Collection lookups | APIs, secret stores, files, or plugin-specific services | Are the plugin code and granted credential scopes vetted? |

Never assume from the name "lookup" that an operation is **read-only**. Depending on implementation, a lookup/plugin can execute code, make network calls, or produce side effects. If a collection ships custom plugins, plugin code must be treated as part of the trusted codebase.

### 3.1. Risks with `env`

Example reading a non-sensitive variable:

```yaml
- name: Read an environment label supplied by the runner
  ansible.builtin.debug:
    msg: >-
      Build label: {{
        lookup('ansible.builtin.env', 'BUILD_LABEL', default='local')
      }}
```

The returned value comes from the **controller/EE's** environment, not environment variables of services running on managed hosts. If a job is given tokens or passwords via environment variables, lookups or plugins executing in the same scope can read whatever variables the process can access.

Do not dump `env` indiscriminately, never print secrets in debug output, and do not place credentials for all environments on a single shared runner relying solely on a `deployment_env` label.

### 3.2. Risks with `pipe`

The following expression illustrates an anti-pattern:

```yaml
# DO NOT use this pattern with user-controlled values.
report: "{{ lookup('ansible.builtin.pipe', 'some-tool --name ' ~ report_name) }}"
```

If `report_name` comes from a survey, dynamic inventory, or unvalidated source, it can alter how the command string is parsed. Worse, `pipe` executes commands **on the controller**, which often holds far more sensitive credentials and permissions than many managed nodes. Concatenating untrusted input directly into a command creates a **command injection** risk.

**Preferred handling:** do not use `pipe` for tasks achievable with a declarative module, a specialized lookup with separated parameters, or a step designed not to interpret input as commands. If invoking an external program is unavoidable, predefine an allowlist of operations, validate types, avoid shells, and pass separated arguments when supported.

Do not treat `| quote` alone as a complete security control for arbitrary command strings. It quotes arguments properly in suitable contexts, but cannot fix designs that let users choose programs, shell snippets, or arbitrary controller operations.

## 4. Jinja2 Templates Do Not Turn Untrusted Data into Trusted Data

Jinja2 is used to substitute variables in YAML, render configuration files, and evaluate expressions. In Ansible, values like `{{ app_port }}`, `{{ lookup(...) }}`, or `{{ hostvars[...] }}` are evaluated as task arguments are prepared. `.j2` templates are normally **rendered on the controller**, after which contents are sent to targets by the corresponding module or action.

Example of a standard template:

**`templates/service.conf.j2`**

```jinja2
[service]
port={{ service_port }}
log_level={{ service_log_level }}
```

If `service_port` or `service_log_level` comes from an untrusted source, do not inject it straight into a config file assuming the application will reject invalid input. Jinja2 simply turns data into text; **it does not validate the target application's contract**.

### 4.1. Unchecked input can alter file structure

Suppose an application uses a `key=value` format. The `service_log_level` variable receives a string containing a newline character. Upon rendering, that value can inject unintended configuration lines. This is not necessarily a bug in Jinja2—it is a failure to enforce the **input data grammar** before inserting data into another configuration language.

Prefer:

1. Validating `service_log_level` against an allowlist such as `debug`, `info`, `warn`, `error`.
2. Validating ports as integers within an allowed range.
3. Using dedicated configuration generators/modules when available instead of manual string assembly.
4. When generating JSON, using `to_json` or `to_nice_json` on proper data structures instead of concatenating brackets and quotes manually.
5. When passing data to commands, avoiding shells or using `argv`, and never confusing JSON escaping with shell escaping.

Example of validating input in a playbook:

```yaml
---
- name: Validate configuration variables before creating file
  hosts: app
  gather_facts: false

  pre_tasks:
    - name: Constrain input values
      ansible.builtin.assert:
        that:
          - service_log_level in ['debug', 'info', 'warn', 'error']
          - service_port is integer
          - service_port >= 1024
          - service_port <= 65535
        fail_msg: "Service configuration violates input contract."

  tasks:
    - name: Deploy configuration via template
      ansible.builtin.template:
        src: service.conf.j2
        dest: /etc/example-app/service.conf
        owner: root
        group: root
        mode: "0644"
      become: true
```

This is a conceptual example; `service_port is integer` succeeds only if the variable actually has an integer type, not the string `"8080"`. If an inventory source supplies strings, perform **validated conversion** per contract rather than blind type casts that mask malformed inputs. In production, also verify variable presence, target file state, application syntax, and post-change readiness.

### 4.2. Template paths are also sensitive inputs

Anti-pattern:

```yaml
# Do not let users choose arbitrary template paths.
- name: Create configuration
  ansible.builtin.template:
    src: "{{ requested_template }}"
    dest: /etc/example-app/service.conf
```

If `requested_template` is controlled by the job caller or inventory data, the chosen template file may fall outside the intended design depending on search paths and path resolution. Never assume that ending with `.j2` guarantees safe contents.

A better approach is to **allow selecting only a label from an allowlist**, then map it to a template file managed in a trusted repository:

```yaml
vars:
  config_profiles:
    baseline: service-baseline.conf.j2
    hardened: service-hardened.conf.j2

tasks:
  - name: Accept only approved profiles
    ansible.builtin.assert:
      that:
        - selected_profile is defined
        - selected_profile in ['baseline', 'hardened']

  - name: Create configuration from allowlisted template
    ansible.builtin.template:
      src: "{{ config_profiles[selected_profile] }}"
      dest: /etc/example-app/service.conf
      mode: "0644"
    become: true
```

However, **an allowlist inside a playbook is only meaningful if the party supplying variables cannot also modify the playbook/role or `config_profiles`**. For production jobs, controls on Git branches, Job Templates, surveys/extra vars, and Project update rights are all part of the same boundary.

### 4.3. Filenames and write destinations must be controlled separately

Even a safely chosen template can cause harm if `dest` is constructed from an external variable:

```yaml
# Do not pass arbitrary paths from surveys straight into dest.
dest: "{{ user_selected_destination }}"
```

If the playbook runs with `become: true`, write capability depends on escalated rights on the managed node. A user-supplied path could write files outside the permitted application directory. Use a fixed destination or map approved labels only to **specific destinations**; avoid letting users decide both template source and write destination.

## 5. Jinja2 Expressions Inside Untrusted Data

A string containing `{{ ... }}` may be **literal text a user intends to store verbatim**, yet it shares the syntax of a Jinja2 expression. Clearly distinguish **template code intentionally written by developers** from **user-supplied text**.

Example of data that must be preserved literally:

```yaml
---
help_text: !unsafe "Syntax example: {{ name }}"
```

The YAML tag `!unsafe` is an Ansible-supported mechanism to mark values that **should not undergo templating in certain Ansible variable processing flows**. It helps when you genuinely want strings containing `{{ }}` kept verbatim.

Understand its limits accurately:

- `!unsafe` is **not** a sandbox or authorization system.
- It **does not** make an untrusted `.j2` template file safe.
- It **does not** stop a custom plugin from reading secrets if that plugin is allowed to run.
- It **does not** replace validation when passing strings into application syntax, SQL, shells, or other config formats.
- If users can also edit how the value is consumed, they can find another route to cause impact.

Do not rely on whether Ansible re-evaluates a string in every edge case to prove security. Templating behavior also depends on variable type, data passing paths, plugins, and versions. The durable approach is to **never let untrusted sources control executed template code**, while validating data before passing it to other syntaxes.

### Jinja2 `raw` is also not an authorization boundary

Inside a `.j2` file, you can use:

```jinja2
{% raw %}
Example for readers: {{ user_name }}
{% endraw %}
```

`raw` tells Jinja2 not to interpret expressions within that block of a **trusted template**. It does not allow you to safely load an entire template written by someone else and execute it in a job holding production credentials.

## 6. Plugins Are Executable Code, Not Mere Data

Across the Ansible ecosystem, many plugin types can be loaded during playbook execution:

| Type | Common Role | What to Evaluate |
| --- | --- | --- |
| **Lookup plugin** | Reads files, env, secrets/APIs, or runs other actions from expressions | Privileges on controller/EE, external data, side effects |
| **Filter/test plugin** | Processes Jinja2 data | Loaded Python code; not harmless by default |
| **Action plugin** | Coordinates controller-side logic for tasks | File access, secrets, connections, parameters |
| **Connection plugin** | Establishes communication with managed hosts | Identity, keys, host verification, target destinations |
| **Inventory plugin** | Generates hosts/groups from static/dynamic sources | Cloud queries, API sources, controlled hostnames and vars |
| **Vars plugin** | Supplies additional variable sources to playbooks | Data origins, precedence, override potential |
| **Callback plugin** | Records/displays job results | Secrets in output, log/telemetry destinations |
| **Third-party module** | Manages resources on hosts/APIs | Where module executes, change scope, package origin |

Not all of these run in the same place: many Linux modules execute on managed nodes, while lookups, filters, action plugins, and plugin orchestration typically run on the controller/EE. Network devices and cloud modules have different execution models. **To know the impact, inspect the specific module/plugin and runtime environment**, not just the module name.

### 6.1. Supply chain risks in collections

Example playbook usage:

```yaml
- name: Operate via a module from an external collection
  acme.platform.configure_service:
    name: example
    state: present
```

The name `acme.platform.configure_service` is illustrative. Because collections contain executable code, installing a new collection or upgrading without review can cause jobs to run a different implementation. On a controller/EE holding secrets and network access, a malicious or compromised plugin can have major consequences.

Safeguards:

1. Use collections only from approved sources, verifying publishers and distribution channels per policy.
2. **Pin versions** of dependencies and Execution Environments; review dependency changes like source code changes.
3. Control `ANSIBLE_COLLECTIONS_PATH`, plugin paths, `ansible.cfg`, and search paths so code is not loaded from unapproved locations.
4. Use FQCNs to reduce module/plugin name collisions, recognizing **FQCNs do not guarantee a collection's code is trustworthy**.
5. Control write permissions on artifacts, image registries, runners, and EE builds; inspect provenance/scans per organizational capability.
6. Never supply production credentials to workflows running unreviewed pull request code.

### 6.2. Plugin paths are a technical boundary

Ansible discovers plugins/collections through multiple mechanisms, including configured paths and environment variables. If a directory writable by a low-privilege user sits on a production job's plugin search path, that user may be able to inject code into execution.

Therefore check not only `requirements.yml`, but also:

- Does the `ansible.cfg` used by the job come from a trusted origin?
- Can environment variables or plugin paths be overridden by the job caller?
- Was the Execution Environment built/pushed by a vetted pipeline?
- Is a workspace holding plugins or collections shared with untrusted jobs?
- Could the same FQCN be loaded from an older or wrong location on the runner?

A job reporting the expected `ansible --version` does not prove plugin search paths are secure. Inspect the effective configuration and execution artifact provenance.

## 7. Separating Data Provider Permissions from Job Permissions

A critical scenario in CI/CD and AWX/Controller:

```text
Person A: allowed to open pull requests, no production privileges
Person B: allowed to approve merges or releases
Prod job: holds Machine credential, Vault password, or cloud token
```

If a production workflow pulls playbooks, templates, or plugins directly from Person A's PR and runs them with the job's secrets, Person A can exceed their privileges through **executed code**, even without directly viewing secrets in the CI UI.

```mermaid
flowchart TD
    PR["Untrusted PR / dependency"] --> REV{"Reviewed, policy-compliant, pinned?"}
    REV -->|No| TEST["Test isolated, no prod secrets granted"]
    REV -->|Yes| MAIN["Approved artifact or commit"]
    MAIN --> APPROVE{"Production approval gate"}
    APPROVE -->|Pass| PROD["Runner / EE with production rights"]
    PROD --> JOB["Execute playbook + plugins"]
```

**Principle:** control both **which code is allowed to run** and **which data is allowed into that code**. Simply hiding passwords from code authors achieves little separation if they can make a privileged job run unapproved logic.

### Permissions to restrict by role

| Identity or Object | Permissions to Review | Risk if Too Broad |
| --- | --- | --- |
| Playbook/role editor | PR creation, review, merge rights | Can introduce logic running with prod privileges |
| Inventory/survey editor | Selecting allowed hosts, profiles, settings | Can expand targets or manipulate template paths |
| CI workflow editor | Modifying job steps/EE/credential injection | Can expose secrets or bypass gates |
| AWX Job Template editor | Changing Project/Inventory/extra vars/credentials per role | Can direct a privileged job at out-of-scope targets |
| Runner/Execution Environment | Files, env, network, processes, tokens | Plugins can abuse runner privileges |
| Managed host user/become | Read/write rights on target machines | Misdirected tasks can overwrite critical files |

In a robust design, dev jobs never receive prod secrets; production releases pin tested and approved commits/collections/EEs, and Job Template edit rights are never broad enough to bypass the approval workflow itself.

## 8. Distinguishing Lookups from Modules Running on Managed Hosts

A common misconception is "Ansible is running `hosts: web`, so every file and command executes on `web`." In reality, you must examine **each specific task**.

```yaml
---
- name: Compare execution locations
  hosts: web
  gather_facts: false

  tasks:
    - name: Read file on controller
      ansible.builtin.set_fact:
        controller_content: >-
          {{ lookup('ansible.builtin.file', playbook_dir ~ '/data/banner.txt') }}

    - name: Inspect file on managed host
      ansible.builtin.stat:
        path: /etc/example-app/banner.txt
      register: remote_file

    - name: Report result without file contents
      ansible.builtin.debug:
        msg: >-
          Controller data has {{ controller_content | length }} characters;
          host file exists: {{ remote_file.stat.exists }}
```

Prerequisites for this example: `data/banner.txt` sits next to the playbook on the controller, and the inventory contains a `web` group authorized for inspection. The file lookup does **not** touch `/etc/example-app/banner.txt` on the host; the `stat` task inspects the remote host file. `set_fact` stores a copy of the lookup's contents in the corresponding host's variables; avoid storing secrets there without retention and logging policies.

In some jobs, Ansible evaluates lookups per host during templating, executing the plugin each time. Never assume a lookup runs only once per playbook or is guaranteed to be cached. If a lookup has side effects or calls costly APIs, design data fetching and distribution explicitly.

## 9. Safe Lab: Using Allowlists, Templates, and Lookups on Localhost

To observe boundaries without requiring SSH, root, or real data, create a **dedicated** lab project that writes only to a `.trust-boundary-lab` directory beside the playbook. The goal is to select **one of two trusted templates** from a `selected_profile` input; a lookup reads only fixed lab data.

### 9.1. Structure

```text
ansible-trust-lab/
├── safe.yml
├── data/
│   └── banner.txt
└── templates/
    ├── config-baseline.j2
    └── config-hardened.j2
```

**`data/banner.txt`**

```text
Sample lab data without secrets.
```

**`templates/config-baseline.j2`**

```jinja2
profile=baseline
banner={{ safe_banner }}
```

**`templates/config-hardened.j2`**

```jinja2
profile=hardened
banner={{ safe_banner }}
```

### 9.2. Playbook `safe.yml`

```yaml
---
- name: Example controlling data and template boundaries
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    selected_profile: baseline
    allowed_profiles:
      baseline: config-baseline.j2
      hardened: config-hardened.j2
    sandbox_dir: "{{ playbook_dir }}/.trust-boundary-lab"
    lab_banner_path: "{{ playbook_dir }}/data/banner.txt"

  tasks:
    - name: Constrain profile selection via allowlist
      ansible.builtin.assert:
        that:
          - selected_profile in ['baseline', 'hardened']
        fail_msg: "selected_profile must belong to the allowlist."

    - name: Read data file managed by trusted project
      ansible.builtin.set_fact:
        safe_banner: "{{ lookup('ansible.builtin.file', lab_banner_path) }}"

    - name: Prepare dedicated output directory for lab
      ansible.builtin.file:
        path: "{{ sandbox_dir }}"
        state: directory
        mode: "0700"

    - name: Generate file from allowlist-selected template
      ansible.builtin.template:
        src: "{{ allowed_profiles[selected_profile] }}"
        dest: "{{ sandbox_dir }}/service.conf"
        mode: "0600"

    - name: Verify file exists with expected permissions
      ansible.builtin.stat:
        path: "{{ sandbox_dir }}/service.conf"
      register: generated_config

    - name: Verify lab postconditions
      ansible.builtin.assert:
        that:
          - generated_config.stat.exists
          - generated_config.stat.isreg
          - generated_config.stat.mode == '0600'
```

`src` receives a file **mapped from an allowlist**, never an arbitrary path from the caller. `dest` is a fixed path inside the lab workspace. `lookup('file')` reads only `data/banner.txt` controlled by the project. The lab uses neither secrets nor privilege escalation.

**Important note on variable sources:** `selected_profile` is declared in `vars`, while Ansible has complex variable precedence rules where sources like extra vars hold higher priority. A caller can override `selected_profile` via `-e`. Safety in this example comes from **the allowlist assertion and preventing input from choosing paths**, not from assuming `vars` declarations are immutable. In a real system, anyone who can edit the entire playbook can also edit `allowed_profiles`, so source code must be protected.

### 9.3. Running checks

```bash
# Syntax check, no host writes
ansible-playbook -i localhost, safe.yml --syntax-check

# Choose a valid profile
ansible-playbook -i localhost, safe.yml -e selected_profile=baseline

# Try the other valid profile
ansible-playbook -i localhost, safe.yml -e selected_profile=hardened

# Try a value outside the allowlist: playbook must stop before creating files
ansible-playbook -i localhost, safe.yml -e selected_profile=unknown
```

After the two valid runs, inspect `.trust-boundary-lab/service.conf` if desired. For the `unknown` run, the `assert` task must fail and subsequent tasks must not execute; **the file from earlier valid runs may still exist on disk**, so do not confuse its presence with the file-creation task having run during the invalid execution.

Use only controlled test directories and synthetic data. When cleaning artifacts, delete only `.trust-boundary-lab` after verifying the exact path; never run recursive deletion tasks on paths modifiable by untrusted input.

### What does this lab prove and not prove?

**Proved:** the selected profile belongs to an allowed list, the template source is not taken directly from a user-supplied path, output file permissions are checked, and the lookup reads a controller file.

**Not proved:** whether unaudited plugins/collections are safe; whether the pipeline protects Git; whether others have workspace write access; whether application data is safe across all formats; or whether production jobs follow least privilege. Those are separate layers requiring independent verification.

## 10. When Commands Must Run: Avoid Shells Whenever Possible

A task using `ansible.builtin.shell` built by concatenating unchecked input can cause command injection on **managed hosts**. A `pipe` lookup with a similar string can execute on the **controller**. Both require defensive design, though their blast radii differ.

**Not recommended** example:

```yaml
# Anti-pattern: argument concatenated into a shell command.
- name: Check file using untrusted input
  ansible.builtin.shell: "test -f {{ user_path }}"
  changed_when: false
```

The best solution when you only need to check file existence is the `stat` module:

```yaml
- name: Check specific file owned by role
  ansible.builtin.stat:
    path: /etc/example-app/service.conf
  register: service_conf
```

If calling an external program is unavoidable, use `ansible.builtin.command` with `argv` to pass arguments **separately**, bypassing the shell:

```yaml
- name: Invoke program with validated arguments
  ansible.builtin.command:
    argv:
      - /usr/bin/stat
      - --
      - /etc/example-app/service.conf
  changed_when: false
```

However, `argv` only removes shell interpretation; it does not prove that **the path, action, and selected program** are authorized. A program may still interpret input as flags or special syntax. For user-controlled paths, restrict allowed directories and validate inputs rather than relying solely on quoting.

## 11. Secrets, Vault, and Leakage via Templates or Callbacks

Ansible Vault protects **encrypted contents at rest**. When a playbook needs a DB password inside a template, Ansible must decrypt that value:

```jinja2
# templates/app.env.j2
APP_DB_USER={{ app_db_user }}
APP_DB_PASSWORD={{ app_db_password }}
```

Task:

```yaml
- name: Create config file containing secrets on managed host
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/example-app/app.env
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
  diff: false
```

Key points to understand:

- Contents can exist in plaintext on the controller during rendering and in the **target file on the managed host**.
- `no_log: true` restricts sensitive task output in standard logging mechanisms; it **does not encrypt the target file** and is not an absolute defense against malicious plugins or processes.
- `diff: false` reduces the risk of printing secret changes when running `--diff`.
- `0600` file permissions restrict readers when the user model is appropriate; verify the application actually has the read access it needs.
- Callbacks or external loggers may record data independently; vet and restrict their privileges.

### What can a malicious plugin do?

A plugin loaded and executed under the controller/EE's privileges can access files, environment variables, or network connections permitted to that process. Calling `lookup` does not make a plugin malicious, but **loading untrusted code into a job holding prod secrets crosses a trust boundary**.

Therefore, protect all layers simultaneously:

1. **Code sources:** playbooks, roles, templates, collections, `ansible.cfg`, plugin paths.
2. **Environment:** isolated runners/EEs containing no secrets from unrelated environments.
3. **Inputs:** inventory, extra vars, surveys, and API data with proper validation.
4. **Outputs:** stdout, callbacks, artifacts, destination files, and backups.
5. **Deployment rights:** who can launch jobs, edit workflows, attach credentials, or change inventories.

## 12. Supply Chain and CI: When May a PR Use Secrets?

Suppose a team uses GitHub Actions or AWX Controller. A PR from an untrusted branch can modify:

- `roles/example/tasks/main.yml`
- `templates/app.env.j2`
- `requirements.yml` adding a new collection
- `ansible.cfg` or plugin paths
- inventory generator scripts or deployment workflow steps

Never run that PR revision in a job granted production Vault passwords, prod SSH keys, or powerful cloud tokens. Even "just running `--syntax-check`" or "just running Molecule" can cause Ansible to load plugins or configs depending on the workflow, so checks on untrusted code must execute in an environment **without prod secrets** and with restricted filesystem and network access.

Recommended workflow:

```mermaid
flowchart TD
    A["PR / input outside trust zone"] --> B["Lint, test, review in isolated runner"]
    B --> C{"Code, templates, dependencies pass?"}
    C -->|No| X["Reject or fix"]
    C -->|Yes| D["Merge to protected branch"]
    D --> E["Build/pin Execution Environment + collections"]
    E --> F["Approve release, inventory, targets, and artifacts"]
    F --> G["Prod job receives only required credentials"]
    G --> H["Canary, health checks, rollout, and audit"]
```

**Critical control point:** permissions of workflow editors and anyone able to attach secrets to jobs must also be protected. Forbidding users from viewing secrets directly while letting them edit code run by production jobs creates no meaningful trust separation.

### New dependency review checklist

| Question | Evaluation Guidance |
| --- | --- |
| Is the collection/plugin really needed? | Prefer `ansible.builtin` or already-approved dependencies when sufficient. |
| Who publishes it and where is the source? | Verify origin and release process per policy. |
| Is the version pinned? | Pin exact versions and inspect diffs when upgrading. |
| Where does the plugin run? | Controller/EE vs. managed node/API; which secrets can it read? |
| Does it have side effects? | File writes, network calls, resource modifications, callbacks exfiltrating data. |
| Can user data choose the plugin? | Never let low-privilege inputs control plugin names or paths directly. |
| Does the EE hold excessive privileges? | Separate dev/staging/prod; restrict IAM, SSH, and egress. |
| Are tests and logs safe? | Test logic with synthetic data; never emit secrets into artifacts. |

## 13. Common Design Mistakes

| Mistake | Risk | Better Alternative |
| --- | --- | --- |
| "Valid YAML means safe data" | YAML strings can still act as commands/paths/expressions | Validate the data contract and where it is consumed. |
| Letting surveys choose arbitrary `template_src` or `dest` | Callers can direct reads/writes outside role scope | Use a profile allowlist mapping fixed sources/destinations. |
| Concatenating vars into `shell` or `lookup('pipe')` | Command injection on host or controller | Use dedicated modules, `command.argv`, and validate arguments. |
| Printing all `hostvars` or env vars to debug | Can leak secrets or sensitive metadata | Print only low-sensitivity fields; apply `no_log` appropriately. |
| Treating Ansible Vault as a plugin sandbox | Plugins running after decryption see data under job rights | Protect source code/plugins and EE privileges. |
| Using `!unsafe` to "make external templates trusted" | Loading that template/plugin still runs unapproved code | Never run untrusted templates/collections in jobs holding secrets. |
| Pinning only FQCN without checking collection origin | Matching names do not prove safe code publication | Pin artifacts/versions/provenance and lock down paths. |
| Running unreviewed PRs on runners with prod credentials | Untrusted code runs with high privileges | Separate test runners and release runners; protect approvals. |
| Disabling host-key verification for speed | Increases risk of connecting to wrong destinations | Manage SSH host keys per policy. |
| Letting extra vars freely override security-control vars | Callers can widen source/destination scopes | Fix sensitive config in protected code; constrain inputs. |
| Trusting `--check` or lint as a complete security test | Cannot evaluate all runtime/plugin effects | Review threat model, test real environments and privileges. |
| Enabling `--diff` on files containing secrets | Plaintext can enter CI output | Use `diff: false`, `no_log: true`, and logging policies. |

## 14. Trust-Boundary Review Process for a Role

When reviewing a new role or adding a collection to CI, follow this sequence:

1. **List entry points:** `vars`, `group_vars`, `host_vars`, `extra vars`, surveys, dynamic inventory, APIs, external files.
2. **Mark interpretation points:** `lookup`, `query`, `filter`, `.j2`, `include_tasks`, `template src`, `shell`, `command`, `uri`, callbacks, and custom plugins.
3. **Classify inputs:** owned by trusted code, user-entered, returned by external APIs, or issued secrets.
4. **Determine execution locations:** controller/EE, managed host, cloud service, or network device; identify filesystem, network, process, and credential privileges at each location.
5. **Constrain data scopes:** allowlist values, host groups, profiles, paths, and modules; prevent arbitrary input from picking files/commands/plugins.
6. **Inspect outputs and side effects:** stdout, CI logs, callbacks, rendered files, temp files, backups, and host impact.
7. **Verify plugin/dependency origins:** pin versions and protect plugin loading paths; FQCNs identify names, not security certification.
8. **Test failure cases:** out-of-allowlist inputs, missing values, newlines, bad paths, unprivileged plugins, missing secrets.
9. **Audit actual authorization:** who can edit Projects, Job Templates, runners, inventories, EEs, and credentials; verify untrusted PRs never run with production secrets.
10. **Record evidence and ownership:** approver, release/commit, collection versions, host scope, job runs, and test results—without plaintext secrets.

### Short threat-model template

| Source | Expression / Task | Runs Where | Related Privileges | Primary Control |
| --- | --- | --- | --- | --- |
| Inventory from SCM | `selected_profile` → template src | Controller renders, host receives file | Repo read, target file write | Allowlist and branch review |
| AWX survey | Path input | Controller/host depending on task | Job rights and `become` | Disallow arbitrary paths; fixed mapping |
| File on controller | `lookup('file')` | Controller/EE | Runner filesystem | Fixed paths and permissions |
| Job environment | `lookup('env')` | Controller/EE | Secrets/env granted to job | Minimal secrets, separate runners |
| Command string | `lookup('pipe')` | Controller/EE | Process/network/file | Avoid shell, never concatenate input |
| New collection | Filter/action/lookup plugin | Controller/EE or per plugin | Job code and credentials | Pin/review/provenance |
| Vault value | Jinja2 `template` | Rendered on controller, file on host | Vault key, target file, logs | `no_log`, `diff: false`, file permissions |

## 15. Self-Check Questions and Exercises

**Q1.** A playbook specifies `hosts: db` and `lookup('ansible.builtin.file', '/path/to/data')`. Is the file read on the database host or on the controller?

> **Answer:** The file lookup reads from the controller/EE side along the path visible to the job. To read a file on the database host, use a module that executes on the managed node, such as `slurp` or an appropriate remote action.

**Q2.** An operator encrypts `db_password` with Vault. An unreviewed PR is allowed to add a filter plugin and run in a job holding the production Vault credential. Has a trust boundary been crossed?

> **Answer:** Yes. Untrusted plugin code is executing in an environment capable of accessing decrypted sensitive data. Run PRs in an isolated environment without production secrets and release only reviewed code.

**Q3.** An AWX survey lets users enter `template_src` and the Job Template uses that variable as `src`. How should scope be restricted?

> **Answer:** Disallow arbitrary path input. Have the survey accept only an allowlisted label such as `baseline` or `hardened`; the playbook maps that label to a fixed template in protected code.

**Q4.** Why is `no_log: true` insufficient if a low-privilege user can edit an entire playbook running under production Machine/Vault credentials?

> **Answer:** Because that user can change how secrets are used or add other tasks/plugins. `no_log` only suppresses part of the marked task's output; it does not prevent untrusted code from executing.

**Q5.** What does `!unsafe` do? Does it make an externally submitted `.j2` file safe?

> **Answer:** `!unsafe` keeps certain variable strings literal rather than having Ansible template them. It does not sandbox templates or plugins and does not replace source code review.

**Q6.** A role concatenates `user_path` into `ansible.builtin.shell`. Is switching to `ansible.builtin.command.argv` enough?

> **Answer:** `argv` prevents shell interpretation, yet you must still validate that the program, arguments, and paths lie within permitted bounds. When only checking a file, prefer the `stat` module.

**Q7.** A collection is invoked by FQCN with a declared version. Do you still need to protect plugin paths and the Execution Environment?

> **Answer:** Yes. FQCN and version only provide identification; you still must protect artifact origins, dependencies, the EE, `ansible.cfg`, plugin search paths, and write permissions on them.

**Q8.** A callback plugin writes full task results to an external log system. Why must the callback also be reviewed even if the main role only installs packages?

> **Answer:** Callbacks receive task data and ship it elsewhere; task results sometimes contain parameters or sensitive details. The destination, access permissions, and log retention policy constitute a separate trust boundary.

**Q9.** Dynamic inventory reads a `Role` cloud tag and uses it to pick an arbitrary plugin name or template file. Where is the risk?

> **Answer:** Anyone able to edit tags can influence higher-privilege execution decisions. Tags must be treated as untrusted data and mapped through an allowlist or trusted lookup table before selecting behavior.

## 16. Principles to Remember

1. **Never equate data with code:** YAML, inventories, and templates can contain expressions interpreted while Ansible runs.
2. **Lookups and many plugins run on the controller/EE:** files, environment variables, networks, and credentials there are assets to protect.
3. **Untrusted sources should only choose values within an approved contract**, never arbitrary commands, files, template paths, plugins, or credentials.
4. **Jinja2 does not replace validation:** check types, allowlists, structure, and escaping tailored to each output format.
5. **`!unsafe`, FQCNs, `no_log`, and Vault are bounded supporting controls**, not sandboxes or IAM systems.
6. **Plugin security depends on the supply chain:** source code, versions, execution environments, plugin paths, and artifact write rights all need review.
7. **Protect CI/AWX from source to credentials:** never let untrusted pull requests run inside environments with production privileges.
8. **Always consider outputs and side effects:** logs, callbacks, diffs, temp files, target hosts, and external systems can all receive data after decryption.

References: [Ansible — Lookups](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_lookups.html), [Ansible — Working with plugins](https://docs.ansible.com/ansible/latest/plugins/plugins.html), [Ansible — Templating with Jinja2](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_templating.html), [Ansible — Advanced playbook syntax](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_advanced_syntax.html), [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html), [Ansible — Variable precedence](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html).
