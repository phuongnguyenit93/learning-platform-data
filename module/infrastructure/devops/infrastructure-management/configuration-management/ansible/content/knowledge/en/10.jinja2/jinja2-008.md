# Using lookup and query with Awareness of Where Data Is Read

In Ansible, Jinja2 variables can come from inventory, target host facts, module results, or data **looked up while the playbook runs**. The two functions `lookup()` and `query()` invoke **lookup plugins** to fetch data from files, environment variables, host lists, secret management systems, or other sources.

The most common point of confusion is that **lookup plugins execute on the Ansible controller (control node or execution environment)**. For example, `lookup('ansible.builtin.file', '/etc/app.conf')` reads the file on the Ansible side; it does not SSH to each managed host to read that host's `/etc/app.conf`. Similarly, `lookup('ansible.builtin.env', 'HOME')` reads the environment variable of the Ansible process, not the SSH account's `HOME` on a managed node.

This lesson belongs to the **Jinja2** section of the Ansible infrastructure configuration automation curriculum. After this lesson, you will be able to distinguish where data is read, choose between `lookup` and `query`, use results with `loop`, manage paths and secrets, and verify data from the right source before deploying playbooks across multiple hosts.

## 1. Distinguishing Where Jinja2 Evaluates vs. Where Modules Execute

In a typical Linux-over-SSH setup, the simplified model is:

```text
Control node / Ansible Execution Environment
  ├── Playbooks, inventory, templates, collections
  ├── Jinja2 evaluates expressions and calls lookup/query plugins
  │     ├── lookup('ansible.builtin.file', ...): file on control side
  │     ├── lookup('ansible.builtin.env', ...): environment on control side
  │     └── query('ansible.builtin.fileglob', ...): files on control side
  │
  └── Connection plugin (e.g., SSH)
          │
          ├── Managed node: web01
          │     ├── /etc/os-release
          │     └── ansible.builtin.slurp / stat / command ...
          │
          └── Managed node: web02
                ├── /etc/os-release
                └── ansible.builtin.slurp / stat / command ...
```

There are two separate questions to answer when reading a task:

1. **Where does the Jinja2 expression read data from?** With typical lookup plugins, the plugin runs on the control node/EE. Depending on the plugin, data may come from local files or environment variables, or from an external service that the control node connects to.
2. **Where does the module modify or inspect resources?** In a standard task within an SSH-managed play, modules such as `ansible.builtin.stat` or `ansible.builtin.slurp` operate on the managed node currently being processed.

Example:

```yaml
- name: Read a file on the control node into a variable
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/hostname') }}"

- name: Check a file on the managed node
  ansible.builtin.stat:
    path: /etc/hostname
  register: host_file
```

The first task reads a file on the **control node**. The second checks a file on the **managed node** and stores metadata in `host_file`. If there are three managed nodes, the first task may return the exact same local file content for all three hosts, while the second returns per-host results.

**Note:** This model describes common default configurations of lookups and modules. Lookup plugins can contact external systems (Vault, APIs, DNS, etc.) over the network; the data is not necessarily *stored* on the control node, yet the plugin invocation itself runs from the control node/EE.

## 2. How Are `lookup()` and `query()` Similar and Different?

Both invoke **lookup plugins**, for example:

```jinja2
{{ lookup('ansible.builtin.env', 'HOME') }}
{{ query('ansible.builtin.fileglob', '/opt/configs/*.yml') }}
```

In Ansible, `query()` is provided as a way to call a lookup plugin and always receive results **as a list**. `lookup()` by default typically returns results **as a string** suited for messages or scalar variables; when a plugin produces multiple items, its default return type may not fit directly into a loop.

| Criterion | `lookup()` | `query()` |
| --- | --- | --- |
| Purpose | Look up data via a lookup plugin | Look up via the same lookup plugin system |
| Default return shape | Usually a string, depending on plugin and context | Always a list of results |
| Use in `loop` | Pass `wantlist=True` if a list is needed | Usually the convenient choice |
| Example | `lookup('ansible.builtin.env', 'HOME')` | `query('ansible.builtin.fileglob', pattern)` |
| Where plugin runs | Control node/EE side | Control node/EE side |
| Automatically SSHs to read target host files? | No | No |

When you want `lookup()` to return a **list**, pass `wantlist=True`:

```yaml
- name: Get file list using lookup
  ansible.builtin.debug:
    msg: >-
      {{ lookup('ansible.builtin.fileglob',
                playbook_dir ~ '/files/*.txt',
                wantlist=True) }}
```

This is equivalent in list-returning purpose to:

```yaml
- name: Get file list using query
  ansible.builtin.debug:
    msg: >-
      {{ query('ansible.builtin.fileglob',
               playbook_dir ~ '/files/*.txt') }}
```

`query()` is not an SQL query or a separate Ansible API command. It still takes the lookup plugin name as its first argument along with that plugin's arguments.

### 2.1. Choosing Based on Practical Needs

- **A single scalar value:** `lookup('ansible.builtin.env', 'APP_ENV')` may fit well.
- **Multiple files, hosts, or items for `loop`:** prefer `query(...)` or `lookup(..., wantlist=True)`.
- **Data from target machines:** consider modules like `ansible.builtin.slurp`, `ansible.builtin.stat`, or `ansible.builtin.command`; use lookups only when you need a source provided by a lookup plugin.
- **Secret data:** use Vault/secret manager lookup plugins or appropriate mechanisms, while protecting output and access rights.

Read the documentation for the **exact lookup plugin** before assuming its output format. The list returned by `query()` may contain strings, dictionaries, or objects depending on plugin semantics; `query()` only guarantees the outer container is a list.

## 3. Reading Control Node Files with `ansible.builtin.file`

A very common use case is reading a local file's contents to build a message or configuration.

Suppose the project layout is:

```text
ansible-jinja2-lab/
├── inventory.ini
├── site.yml
└── files/
    └── banner.txt
```

Contents of `files/banner.txt`:

```text
Demo-api application - lab environment
```

In the playbook:

```yaml
- name: Read banner content on the control node
  ansible.builtin.set_fact:
    banner_content: >-
      {{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}

- name: Display banner
  ansible.builtin.debug:
    var: banner_content
```

`playbook_dir` is a special variable holding the playbook's directory; the `~` operator in Jinja2 concatenates strings. This makes the **control-node file path** explicit. The `ansible.builtin.file` plugin reads the file contents as a string. Depending on plugin parameters, trailing newlines or leading/trailing whitespace may be stripped; do not assume byte-for-byte preservation.

### 3.1. Relative Paths and Role Context

Writing `lookup('ansible.builtin.file', 'files/banner.txt')` usually works when the file lies in the search path Ansible resolves from the **running playbook or role**. It does **not simply mean** relative to your current terminal working directory.

When refactoring tasks into a role, file search paths follow role context. To avoid confusion in lab examples, this lesson uses `playbook_dir ~ '/files/banner.txt'`. For reusable roles, leverage standard role file layouts and Ansible's defined search path resolution; when troubleshooting, you can inspect `ansible_search_path`.

### 3.2. Combining `lookup` with the `copy` Module

Using a control-node file's contents to create a file on managed nodes:

```yaml
- name: Write banner to managed node
  ansible.builtin.copy:
    dest: /tmp/demo-banner.txt
    content: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}"
    mode: "0644"
```

**Data flow:** `files/banner.txt` is read by lookup on the control node, Ansible passes that value to `copy`, and the module writes the file **on the managed node**. These two steps execute in different places.

When you **only need to copy an existing file verbatim**, the shorter and clearer way is `ansible.builtin.copy` with `src` and `dest`:

```yaml
- name: Copy existing file to managed node
  ansible.builtin.copy:
    src: files/banner.txt
    dest: /tmp/demo-banner.txt
    mode: "0644"
```

You do not need `lookup('file')` for every copy operation. Use lookup when you **genuinely need the file's contents as a value** inside a template, variable, or expression.

### 3.3. Common Errors When a File Is Missing

If `files/banner.txt` does not exist on the control node, the `file` lookup fails with a file-not-found error. Having the file on the managed node **does not fix** this error. Check:

1. Actual file location on the control node/EE.
2. Playbook directory, role, and `ansible_search_path`.
3. Read permissions for the process running Ansible.
4. Whether paths built from Jinja2 variables match the active environment.

Do not use an arbitrary fallback value to mask errors when the file is a mandatory configuration input.

## 4. Reading Control Node Environment Variables with `ansible.builtin.env`

Another common lookup is `ansible.builtin.env`:

```yaml
- name: View HOME of the Ansible execution environment
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'HOME') }}"
```

It reads `HOME` of **the process running Ansible**. In CI or a containerized Ansible Execution Environment, the result may be the home directory **inside the container/runner**, not the home directory on your workstation and not `ansible_user`'s home on managed nodes.

### 4.1. Environment Variables Are Not Inventory Variables

| Expression | Where Data Is Read From |
| --- | --- |
| `lookup('ansible.builtin.env', 'HOME')` | Environment of the Ansible process on the control node/EE |
| `ansible_user` | Connection user configuration variable, from inventory and precedence sources |
| `ansible_facts['env']` (if facts were gathered) | Environment facts collected from the **managed node** |
| `inventory_hostname` | Logical host name in inventory |

Do not use `lookup('env', 'HOME')` to infer the home directory of SSH account `deploy` on target machines. Likewise, the Ansible process environment in CI may differ from an interactive shell on a control node.

### 4.2. Handling Missing Environment Variables

When an environment variable is unset, `env` lookup typically returns an empty string by default. You can use:

```yaml
- name: Read environment with fallback
  ansible.builtin.set_fact:
    target_env: >-
      {{ lookup('ansible.builtin.env', 'DEPLOY_ENV') | default('dev', true) }}
```

Passing `true` to `default` triggers the fallback even when the input is an empty string. If `DEPLOY_ENV` is mandatory, fail with `ansible.builtin.assert` instead of silently picking an environment, especially when tasks modify infrastructure.

For sensitive configs such as production environments, identify the variable source explicitly and validate against an allowlist `['dev', 'staging', 'prod']` before building paths or choosing inventories.

## 5. Using `query()` with `fileglob` and `loop`

A frequent task is deploying multiple existing configuration files from the control node. Lookup plugin `ansible.builtin.fileglob` finds filenames matching a glob pattern **on the control node**.

Suppose the project has:

```text
ansible-jinja2-lab/
└── files/
    ├── alpha.conf
    ├── beta.conf
    └── readme.txt
```

Use `query()` to get a **list of paths** to `.conf` files:

```yaml
- name: List local configuration files
  ansible.builtin.debug:
    msg: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Use inside `loop`:

```yaml
- name: Copy .conf files from control node to managed nodes
  ansible.builtin.copy:
    src: "{{ item }}"
    dest: "/tmp/{{ item | basename }}"
    mode: "0644"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

In this task:

- `query('ansible.builtin.fileglob', ...)` returns a list of matching files **on the control node**.
- `loop` runs the task for each item, with `item` holding the source file path.
- `ansible.builtin.copy` reads `src` from the control node and writes `dest` **on each targeted managed node**.
- `basename` extracts the final filename for the destination path.

`fileglob` does not list files on managed nodes, nor does it search subdirectories recursively. Verify the glob pattern and exact path before applying configuration changes.

### 5.1. Why `query()` Fits `loop` Better

If you write:

```yaml
loop: "{{ lookup('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

default `lookup()` often returns a **string** instead of a list, so `loop` does not receive the expected data type.

Two recommended approaches:

```yaml
# Option 1: query returns a list
loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

```yaml
# Option 2: lookup with wantlist
loop: "{{ lookup('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf', wantlist=True) }}"
```

This is why many projects standardize on `query()` when calling lookup plugins to populate `loop`.

### 5.2. List Element Shapes Vary by Plugin

`query()` only guarantees that **the returned value is a list**. For instance, `fileglob` returns a list of paths; `ansible.builtin.sequence` returns items of a sequence; other plugins may return objects. Before accessing `item.path` or `item.name`, verify what element structure the plugin actually returns.

Example of a simple sequence independent of disk files:

```yaml
- name: Display three numbers in a sequence
  ansible.builtin.debug:
    msg: "Run {{ item }}"
  loop: "{{ query('ansible.builtin.sequence', 'start=1 end=3') }}"
```

This prints three messages for items 1 through 3. To perform math or numeric comparisons, cast types deliberately because items from some plugins can be strings.

## 6. Reading Data on Managed Nodes: Use the Right Module

This is the most important distinction in this lesson.

### 6.1. Files on the Control Node vs. Files on the Managed Node

Suppose the control node has:

```text
/etc/demo-api/config.yml
```

And host `web01` also has a file at the same path. Those two files can have **completely different contents**.

```yaml
- name: Read file on the control node
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/demo-api/config.yml') }}"

- name: Check file on web01
  ansible.builtin.stat:
    path: /etc/demo-api/config.yml
  register: remote_config_stat
```

`stat` only returns attributes, existence, and checksum if available; it **does not directly return file contents**. To retrieve file contents from a target host, use `ansible.builtin.slurp` where appropriate.

### 6.2. Reading Content from Managed Nodes with `slurp`

```yaml
- name: Fetch /etc/os-release content from each Linux host
  ansible.builtin.slurp:
    src: /etc/os-release
  register: remote_os_release

- name: Print first line after decoding
  ansible.builtin.debug:
    msg: "{{ (remote_os_release.content | b64decode).splitlines()[0] }}"
```

`slurp` reads the file **on the managed node** and returns base64-encoded contents in `content`. The `b64decode` Jinja2 filter decodes it to a string for processing in Ansible. For binary files, be careful since decoding to text may be inappropriate; `slurp` also needs enough memory to hold the encoded payload.

If fetching sensitive files from managed nodes, avoid printing contents with `debug` and apply `no_log: true` on tasks requiring output protection.

### 6.3. Use `fetch` to Copy Files Back to the Control Node

When the goal is **copying a file from a managed node to the control node**, use `ansible.builtin.fetch`:

```yaml
- name: Pull status file from managed node to control node
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: collected/
```

By default, Ansible creates subdirectories under `collected/` to separate source hosts and paths. `fetch` is for collecting files, whereas `slurp` fits cases where you need file contents directly in a playbook variable.

| Need | Recommended Mechanism | Where Data Is Read |
| --- | --- | --- |
| Read text from project's `files/banner.txt` | `lookup('ansible.builtin.file', ...)` | Control node/EE |
| Read runner environment variable | `lookup('ansible.builtin.env', ...)` | Control node/EE |
| List project files matching a glob | `query('ansible.builtin.fileglob', ...)` | Control node/EE |
| Check `/etc/os-release` on a host | `ansible.builtin.stat` | Managed node |
| Read host file contents into a variable | `ansible.builtin.slurp` | Managed node |
| Copy a file from host to controller | `ansible.builtin.fetch` | Managed node → Control node |

Why does this matter? If you write a playbook auditing 100 servers using `lookup('file', '/etc/os-release')`, you would accidentally read **one file on the control node** 100 times and mistakenly believe you audited the OS of 100 servers.

## 7. Do `delegate_to`, `become`, and Connection Settings Change Where Lookups Read Data?

Some tasks use `delegate_to` to run a module on another host. Even so, **lookup plugins still evaluate on the Ansible control node/EE** and do not shift local file reads to the delegated host.

Example:

```yaml
- name: Execute delegated debug task
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'HOME') }}"
  delegate_to: web02
```

`lookup('env', 'HOME')` still reads the environment variable **where Ansible itself runs**. Delegating the task/module does not turn it into `web02`'s `HOME`.

Similarly:

```yaml
- name: Inspect file with become
  ansible.builtin.stat:
    path: /etc/shadow
  become: true
  register: protected_file
```

`become: true` changes module execution privileges on the managed node as configured; it **does not grant local file-read privileges on the control node to lookup plugins**.

Key distinctions:

- `delegate_to` changes the **host executing the task/module** when supported; it does not make local lookups read files from the delegated host.
- `become` affects privileges in the **escalated module execution context**; it does not change the identity of the Ansible process running lookups.
- `ansible_connection=local` runs ordinary modules on the control node; in that case both module files and lookup files live on the same machine. This can hide misconceptions when moving a lab to SSH-managed Linux hosts.
- A lookup plugin querying an external service still connects from the control node/EE using the plugin's configuration and credentials.

## 8. Combining Lookups with Inventory, `hostvars`, and Jinja2 Variables

Lookups can use current variables to select files or data sources; when a play runs across multiple hosts, the expression evaluates in each host's variable context.

Sample inventory:

```ini
[web]
web01 ansible_host=192.0.2.11 environment_name=dev
web02 ansible_host=192.0.2.12 environment_name=prod
```

Project directory:

```text
ansible-jinja2-lab/
└── files/
    ├── dev-banner.txt
    └── prod-banner.txt
```

Task:

```yaml
- name: Read banner matching the host's environment
  ansible.builtin.set_fact:
    banner_for_host: >-
      {{ lookup('ansible.builtin.file',
                playbook_dir ~ '/files/' ~ environment_name ~ '-banner.txt') }}
```

When running for `web01`, the lookup selects `dev-banner.txt`; for `web02`, it selects `prod-banner.txt`. **Both files are still read on the control node**, not stored on the two web servers.

### 8.1. Validate Variables Before Constructing File Paths

Do not concatenate an unchecked environment name directly into a file path. Validate first:

```yaml
- name: Verify allowed environment
  ansible.builtin.assert:
    that:
      - environment_name in ['dev', 'prod']
    fail_msg: "Only dev or prod is allowed"
```

Only then invoke `lookup('file', ...)`. This prevents selecting wrong files and enforces the environments permitted by the project.

### 8.2. Reading Host Lists via `query`

The `ansible.builtin.inventory_hostnames` lookup plugin returns inventory hostnames matching a host pattern:

```yaml
- name: Display hosts in the web group
  ansible.builtin.debug:
    msg: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
  run_once: true
```

This is a **list of inventory names**, not IPs scanned from the network. In many cases, you can also use the special variable `groups['web']` instead of calling a lookup if your inventory structure already provides what you need.

Do not confuse `inventory_hostname` with `ansible_host`: the inventory hostname is the logical key; `ansible_host` is the connection endpoint, which can change.

## 9. Security: Lookups Do Not Automatically Make Data Safe

Many lookup plugins retrieve secrets from environment variables, Vault, or secret managers. They still require strict controls like any sensitive data source.

### 9.1. Avoid Printing Secrets in `debug` or Logs

Do not do:

```yaml
# EXAMPLE TO AVOID WITH REAL SECRETS
- name: Print sensitive value
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'APP_SECRET') }}"
```

Instead, pass secrets only to tasks that need them, suppress output with `no_log: true` where appropriate, and use secret management tools such as Ansible Vault or your organization's secret manager.

`no_log` reduces exposure in task output, yet does not replace securing process environments, files, secret access controls, and external log/monitoring systems.

### 9.2. Paths and Commands Built from Variables

If a plugin accepts a path, expression, or command, check whether inputs can be manipulated. In particular, `ansible.builtin.pipe` executes a command **on the control node**. Never pass user-supplied or untrusted strings into it without proper safeguards.

When placing lookup values into shell command parameters on managed nodes, ensure proper escaping and prefer dedicated modules over shell commands whenever possible. Values returned by lookups are **not automatically trusted**, even when retrieved from an integrated system.

### 9.3. Privilege Differences Between Controller and Target Hosts

When a lookup reads a local file, permissions belong to the Ansible process on the control node/EE. When `slurp` reads a file on a managed node, access depends on the module execution user and `become` settings.

Do not try to fix a failing `file` lookup by adding `become: true` expecting it to read root-owned files on the controller: those are two separate privilege contexts.

## 10. Hands-On Lab: Verifying Where Data Is Actually Read

The first lab uses **localhost** so you can test `lookup` and `query` syntax even without VMs. Afterward, an SSH comparison demonstrates the difference with a managed node.

### 10.1. Create the Lab Structure

```text
ansible-jinja2-lab/
├── inventory.ini
├── site.yml
└── files/
    ├── banner.txt
    ├── alpha.conf
    └── beta.conf
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

File `files/banner.txt`:

```text
Configuration managed from control node
```

File `files/alpha.conf`:

```ini
name=alpha
```

File `files/beta.conf`:

```ini
name=beta
```

### 10.2. Write a Playbook to Observe `lookup`/`query`

File `site.yml`:

```yaml
---
- name: Check lookup and query
  hosts: lab
  gather_facts: false

  tasks:
    - name: Read string from file on controller
      ansible.builtin.set_fact:
        banner_text: >-
          {{ lookup('ansible.builtin.file',
                    playbook_dir ~ '/files/banner.txt') }}

    - name: Get list of conf files on controller
      ansible.builtin.set_fact:
        conf_files: >-
          {{ query('ansible.builtin.fileglob',
                   playbook_dir ~ '/files/*.conf') }}

    - name: Verify read values
      ansible.builtin.assert:
        that:
          - "'control node' in banner_text"
          - "conf_files | length == 2"
        fail_msg: "Missing banner or *.conf files in files directory"

    - name: Print non-sensitive results
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          banner: "{{ banner_text }}"
          matched_files: "{{ conf_files | map('basename') | list }}"

    - name: Loop over each conf file using query
      ansible.builtin.debug:
        msg: "File: {{ item | basename }}"
      loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Things to observe:

- `banner_text` holds the contents of `files/banner.txt` on the control node.
- `conf_files` is a list of the two `.conf` files returned by `query('fileglob')`.
- The `assert` task checks expected values without changing system configuration.
- `map('basename') | list` converts paths into readable filenames.
- The last task loops over each file via `loop` without SSHing to search for files on managed nodes.

### 10.3. Check and Run

From `ansible-jinja2-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

On success, `assert` passes, `banner` shows `"Configuration managed from control node"`, and `matched_files` lists `alpha.conf` and `beta.conf`. Display order can vary by filesystem and callback plugin; this lab checks only count and names.

Running `--syntax-check` alone does not verify that the files exist at the right paths or satisfy lab assertions. Lookups run when templates evaluate **at runtime**, so executing the lab is necessary to verify behavior.

### 10.4. Comparing Against a Managed Node over SSH

With an authorized test Linux VM, suppose the inventory adds:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

`192.0.2.11` is illustrative; replace it with a real lab VM. Create another playbook targeting `web01`:

```yaml
---
- name: Inspect file on managed node
  hosts: web
  gather_facts: false

  tasks:
    - name: Read hostname from file on managed node
      ansible.builtin.slurp:
        src: /etc/hostname
      register: remote_hostname_file

    - name: Compare both file sources
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          controller_file: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/files/banner.txt') }}"
          managed_hostname: "{{ remote_hostname_file.content | b64decode | trim }}"
```

`controller_file` comes from the **control node**; `managed_hostname` comes from **web01**. This provides direct proof that the two mechanisms read data from two different places.

For systems handling sensitive data, never use `debug` to print sensitive file contents. This example uses a lab banner and hostname for illustration.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `lookup('file', '/etc/hostname')` returns controller name | `file` reads on control node, not each managed node | Use `slurp` or an appropriate module when target host contents are needed |
| `lookup('env', 'HOME')` differs from SSH `HOME` | Lookup reads the runner/EE environment | Distinguish control-node env from managed-node facts or commands |
| `fileglob` returns an empty list | Pattern matches no files on control node or wrong path context | Check path, `playbook_dir`, read permissions, and existing files |
| `loop` complains it needs a list instead of a string | Used default `lookup()` with a multi-item plugin | Use `query()` or `lookup(..., wantlist=True)` |
| `Could not locate file in lookup` | Wrong relative path, missing file, or missing read permission on controller | Check file placement in playbook/role and `ansible_search_path` |
| Lookup fails even though SSH to host succeeds | Plugin runs and fails on controller independently of SSH | Inspect controller/EE and the plugin's data source |
| With `delegate_to`, lookup still reads the old file | Delegation does not move lookups to the delegated host | Run a module on the delegated host if you need a file from there |
| `become` does not let lookup read a file | `become` applies to managed-node module execution | Fix controller read permissions or choose the right data source |
| `slurp` returns unreadable text | Content is base64-encoded | Decode suitable text with `b64decode`; handle safely when displaying |
| Lookup fetches a secret and leaks it to logs | Unprotected `debug`, diff, or output | Avoid printing secrets, use `no_log` where appropriate, manage secrets properly |
| Lookup reports missing file in CI | File not included in runner/EE or different path | Check artifacts, mounts, checkout, and collection/plugin paths |
| `lookup plugin not found` error | Wrong FQCN, missing collection, or wrong Ansible environment | Check `ansible-doc -t lookup <FQCN>`, `ansible-galaxy collection list` |

Troubleshooting order:

```text
What value is needed?
        |
        v
Does it live on the control node, managed node, or external service?
        |
        +-- Control node/EE --> appropriate lookup/query
        |
        +-- Managed node -----> stat/slurp/fetch/command module as needed
        |
        +-- External service -> appropriate lookup/collection or API plugin
        |
        v
Paths, permissions, format, and data type
        |
        v
Use string/list result properly in Jinja2, loop, and modules
```

Do not alter `inventory_hostname` or disable SSH verification when the real root cause is a lookup searching the wrong path on the control node.

## 12. Self-Assessment Exercises

### Exercise 1 — Identifying the Data Source

A play runs on `web01` and `web02` with task:

```yaml
- name: Read hostname using file lookup
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', '/etc/hostname') }}"
```

**Question:** Does it print the hostnames of `web01` and `web02`, or where does the value come from?

**Answer:** It reads `/etc/hostname` on the control node/EE. To get each host's real hostname, use appropriate facts (e.g., `ansible_facts['hostname']` after gathering facts) or `slurp`/`command` on the target host.

### Exercise 2 — `query` and `loop`

```yaml
- name: Loop over files
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

**Question:** Where does the file list come from? What is `item`?

**Answer:** The plugin lists files matching `*.conf` on the control node/EE. Each `item` is an element from the returned list—with `fileglob`, typically a file path.

### Exercise 3 — Reading Environment Variables

**Question:** If Ansible runs inside a CI container with `HOME=/runner`, while the SSH user on hosts has `HOME=/home/deploy`, what value does `lookup('ansible.builtin.env', 'HOME')` return?

**Answer:** The value from the Ansible process environment, here `/runner` if the CI container is configured as described.

### Exercise 4 — Recognizing Data Types

**Question:** In `loop`, why is `query('ansible.builtin.fileglob', ...)` usually better than `lookup('ansible.builtin.fileglob', ...)`?

**Answer:** `loop` expects a list. `query()` returns a list, whereas `lookup()` by default typically returns a string; `lookup(..., wantlist=True)` is another option.

### Exercise 5 — Privileges and Delegation

**Question:** A task with `delegate_to: web02` and `become: true` calls `lookup('ansible.builtin.file', '/root/secret.txt')`. Does it read root's file on `web02`?

**Answer:** No. Lookups still execute on the control node/EE; the Ansible process permissions there govern local file access. If you genuinely need a file from the delegated host, design a task using an appropriate module on that host and protect the data.

### Exercise 6 — Choosing the Right Solution

You need to read `/etc/demo-api/app.conf` on 50 hosts and compare it against the desired configuration in your repository.

**Recommendation:** Use files/variables in the repository as the **source of desired configuration**. Gather actual state on each managed node using an appropriate module (`stat`, `slurp`, or a specialized module). Compare in the playbook and use idempotent modules like `template`/`copy` when controlled updates are needed. Never use `lookup('file')` and treat it as the content of all managed nodes.

## 13. Checklist Before Using `lookup`/`query` in a Project

- [ ] Identify accurately whether data lives on the **control node/EE**, **managed node**, or an **external service**.
- [ ] Pick the right lookup plugin by FQCN and check docs, e.g., `ansible-doc -t lookup ansible.builtin.file`.
- [ ] For `loop`, pass a **list** using `query()` or `lookup(..., wantlist=True)`.
- [ ] For local files, verify paths in playbook/role context, using `playbook_dir` and `ansible_search_path` if needed.
- [ ] For files on target machines, use modules such as `stat`, `slurp`, or `fetch` as needed.
- [ ] Do not assume `delegate_to` or `become` changes where a lookup reads files.
- [ ] Verify the **runner/EE** environment variables, especially in CI or containers.
- [ ] Use `assert` to validate input values affecting environments or paths.
- [ ] Avoid printing secrets or sensitive lookup values; protect logs with `no_log` and proper secret management.
- [ ] Check the plugin's return type (string, list, dictionary) before passing to filters, loops, or modules.
- [ ] Test in a lab, run `--syntax-check`, limit to a single host, and inspect `--check --diff` on supported state-changing tasks.

**Key takeaway:** `lookup()` and `query()` are how Ansible uses Jinja2 to look up data from the control node/Execution Environment. The plugin name determines whether data comes from files, environment variables, inventory, or external systems. Knowing accurately **where data is actually read** helps you design playbooks, Jinja2 templates, roles, and multi-host configuration checks that are accurate, reproducible, and safe.
