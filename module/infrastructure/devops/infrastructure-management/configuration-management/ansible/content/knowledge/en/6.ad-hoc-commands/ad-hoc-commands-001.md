# `ansible` Syntax, Host Patterns, and Module Selection

## Learning Objectives

After this lesson, you will be able to:

- Write valid `ansible` ad hoc command syntax, distinguishing **host patterns**, **modules**, and **module arguments**.
- Use patterns to target a single host, a group, a union of groups, an intersection of groups, and host exclusions before execution.
- Choose the appropriate module for inspection, reading information, and managing files/packages/services, and understand when to use `command`, `shell`, or `raw`.
- Verify host scope with `--list-hosts`, dry-run changes with `--check`/`--diff` where supported by the module, and interpret execution statuses.
- Recognize the limitations of ad hoc commands so you can move repetitive tasks into playbooks/roles while managing multiple machines consistently.

## 1. What Is an Ad Hoc Command?

In Ansible, an **ad hoc command** is a way to execute *a single module* on a selected set of hosts using a CLI command. It is suitable for short operations such as checking connectivity, viewing disk space, gathering facts, testing configuration, or making small controlled changes. Ad hoc commands use the exact same inventory, SSH/WinRM connections, modules, and variables that you use in playbooks.

General syntax:

```bash
ansible <host_pattern> -i <inventory> -m <module> -a '<module_arguments>' [options]
```

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| `ansible` | CLI for executing ad hoc commands | `ansible` |
| `<host_pattern>` | Expression selecting hosts from the inventory | `web`, `web01`, `'web:&production'` |
| `-i` / `--inventory` | Inventory source | `-i inventory.yml` |
| `-m` / `--module-name` | Name of the module to run | `-m ansible.builtin.ping` |
| `-a` / `--args` | Arguments passed to the module | `-a 'uptime'` |
| `-u` / `--user` | Remote connection user | `-u deploy` |
| `-b` / `--become` | Request privilege escalation during execution | `-b` |
| `--limit` / `-l` | Further narrow the selected host set | `--limit web01` |
| `--list-hosts` | List hosts matching the pattern **without running the module** | `--list-hosts` |

Example of reading root partition disk usage on the `web` group:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.command \
  -a 'df -h /'
```

Basic flow:

```text
Inventory (.yml/.ini/dynamic)
          |
          v
  Host pattern selects hosts
          |
          v
  Ansible establishes connection
          |
          v
  Module + arguments execute on target hosts
          |
          v
  Result: SUCCESS / CHANGED / FAILED / UNREACHABLE
```

**Important note:** An ad hoc command can still modify real configurations or run across hundreds of machines. One-line syntax does not make an operation a harmless test. Always verify the inventory and target host set before executing an impactful command.

## 2. Sample Inventory Used Throughout the Lesson

To practice host patterns without needing real servers, create `inventory.yml`:

```yaml
---
all:
  vars:
    ansible_connection: ssh
    ansible_user: deploy

  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
        web-stg01:
          ansible_host: 192.0.2.13

    db:
      hosts:
        db01:
          ansible_host: 192.0.2.21

    production:
      hosts:
        web01: {}
        web02: {}
        db01: {}

    staging:
      hosts:
        web-stg01: {}

    canary:
      hosts:
        web02: {}
```

The `192.0.2.x` addresses are **documentation-only addresses**, not SSH servers for you to connect to. The pattern checks in this lesson only use `--list-hosts` and `ansible-inventory`, so these addresses do not need to be reachable.

In this sample:

| Host | Functional Group | Environment | Special Group |
| --- | --- | --- | --- |
| `web01` | `web` | `production` | — |
| `web02` | `web` | `production` | `canary` |
| `web-stg01` | `web` | `staging` | — |
| `db01` | `db` | `production` | — |

A host can belong to **multiple groups**. `web02` is a single logical host even though it appears in `web`, `production`, and `canary`. A name like `web02` is `inventory_hostname`; the `ansible_host` variable holds the target address used by the connection plugin.

Inspect the structure before learning patterns:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web02
```

`ansible-inventory` helps you inspect groups and variables, while `ansible ... --list-hosts` tests a specific **host selection expression**.

## 3. Host Patterns: How Ansible Selects Target Machines

A host pattern is the expression in the first argument position of `ansible`. It selects hosts from the inventory, which is distinct from the network address used to connect. When a pattern contains shell-significant characters such as `*`, `!`, or `&`, wrap it in quotes so the shell does not process them before Ansible does.

### 3.1. Selecting a Single Host, a Group, or All Hosts

```bash
# A single host by inventory name
ansible -i inventory.yml web01 --list-hosts

# All hosts belonging to the web group
ansible -i inventory.yml web --list-hosts

# All hosts in the inventory
ansible -i inventory.yml all --list-hosts

# The production group
ansible -i inventory.yml production --list-hosts
```

Expected output:

- `web01` → only `web01`.
- `web` → `web01`, `web02`, `web-stg01`.
- `all` → all four hosts.
- `production` → `web01`, `web02`, `db01`.

`all` is a special group containing every host in the inventory. `ungrouped` is a special group for hosts not belonging to any regular group; in this sample, all hosts already belong to groups.

### 3.2. Union of Two Host Sets (OR)

Use a colon `:` or comma `,` to combine groups/hosts:

```bash
ansible -i inventory.yml 'web:db' --list-hosts
ansible -i inventory.yml 'web,db' --list-hosts
```

Both select **four distinct hosts** in the sample. If a host is in both groups, it is still selected once by **host identity**, not duplicated just because it appears in overlapping groups.

### 3.3. Intersection of Two Host Sets (AND)

Use `:&` to select only hosts present in **both groups**:

```bash
ansible -i inventory.yml 'web:&production' --list-hosts
```

Expected result: `web01`, `web02`. `web-stg01` is in `web` but not `production`, so it is excluded; `db01` is in `production` but not `web`, so it is also excluded.

### 3.4. Excluding a Host Set (NOT)

Use `:!` to exclude hosts from a selected set:

```bash
ansible -i inventory.yml 'web:!canary' --list-hosts
```

Result: `web01` and `web-stg01`. Host `web02` belongs to `canary`, so it is excluded.

You can combine multiple conditions to select production web servers excluding canary:

```bash
ansible -i inventory.yml 'web:&production:!canary' --list-hosts
```

Result: only `web01`.

Ansible evaluates union, intersection, and exclusion according to its own host pattern parser rules. When combining multiple expressions, **always verify the host set with `--list-hosts`** rather than guessing operator precedence from another programming language.

### 3.5. Patterns with Wildcards

```bash
ansible -i inventory.yml 'web*' --list-hosts
```

This example selects hosts matching a pattern starting with `web`. Keep in mind that wildcards can match **group names** as well as host names; the result depends on your actual inventory. Use `--list-hosts` to see the full list and avoid unintentionally selecting extra machines.

### 3.6. Reference Summary Table

| Pattern | Selection Operation | Hosts Selected in Example |
| --- | --- | --- |
| `web01` | Single host | `web01` |
| `web` | Group | `web01`, `web02`, `web-stg01` |
| `production` | Environment group | `web01`, `web02`, `db01` |
| `web:db` | Union (OR) | All four hosts |
| `web:&production` | Intersection (AND) | `web01`, `web02` |
| `web:!canary` | Exclusion (NOT) | `web01`, `web-stg01` |
| `web:&production:!canary` | Intersection then exclusion | `web01` |
| `all:!production` | All except production | `web-stg01` |

Each row can be tested with `ansible -i inventory.yml '<pattern>' --list-hosts`. The display order of the output may vary, but the matched host set is what you should compare.

### 3.7. Using `--limit` to Narrow Scope

Suppose you want to run against the `production` group, but only test on `web01`:

```bash
ansible -i inventory.yml production \
  --limit web01 \
  --list-hosts
```

Result: `web01`. `--limit` adds an extra **limiting constraint** on the hosts already matched by the initial pattern. It does not expand the scope to include hosts outside the pattern.

Another example:

```bash
ansible -i inventory.yml web \
  --limit 'production:!canary' \
  --list-hosts
```

The result leaves only `web01`. This is useful when you want to keep the command generic by group while executing checks in batches.

> When testing patterns containing `!`, use single quotes as shown in the examples above in Bash or PowerShell. Shells and other tools may interpret `!` and `*` in their own way if the pattern is unquoted.

## 4. Choosing a Module and Passing Arguments with `-m` and `-a`

After selecting hosts, determine the **exact action** to execute. Typically, you should choose a dedicated module because Ansible can inspect the target state and report only actual changes.

First example:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.ping
```

Meaning:

- The pattern `web01` identifies the target machine to check.
- `-m ansible.builtin.ping` specifies the module that checks connectivity and Python execution capability on the target machine.
- `-a` is not needed because the `ping` module does not require mandatory arguments.

A successful output typically looks like:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

`ansible.builtin.ping` **is not an ICMP ping**: it requires an appropriate Ansible connection method and a compatible Python environment on the target machine. On Windows, `ansible.windows.win_ping` is typically used with the appropriate connection plugin and collection.

### 4.1. Commonly Used Modules

| Need | Module | Example Arguments | Notes |
| --- | --- | --- | --- |
| Check connectivity and Python on Unix hosts | `ansible.builtin.ping` | Not required | Does not test ICMP |
| Gather system information | `ansible.builtin.setup` | `filter=ansible_distribution*` | Returns facts; note that data may be sensitive |
| Run a program with arguments | `ansible.builtin.command` | `uptime`, `df -h /` | Does not run through a shell |
| Run a command requiring a shell | `ansible.builtin.shell` | `'df -h / | tail -n 1'` | Supports pipes/redirects/expansions; requires input control |
| Execute raw commands over transport | `ansible.builtin.raw` | `'command -v python3'` | Useful for bootstrapping; bypasses standard Python module mechanism |
| Manage files/directories/permissions | `ansible.builtin.file` | `path=/tmp/demo state=directory mode=0755` | Declares desired state |
| Copy files / content | `ansible.builtin.copy` | `src=files/app.conf dest=/etc/app.conf` | `src` defaults to control node |
| Manage packages via OS package manager | `ansible.builtin.package` | `name=nginx state=present` | May require `become` and a suitable backend |
| Manage services | `ansible.builtin.service` | `name=nginx state=started enabled=true` | May require privilege escalation; differs across OSes |

The modules above belong to `ansible.builtin`, provided by `ansible-core`. Non-core modules usually reside in other **collections**, such as network, cloud, or Windows modules. Using **FQCN** (*Fully Qualified Collection Name*) like `ansible.builtin.file` clearly identifies the module source and prevents name collisions.

To view documentation and exact parameters for a module:

```bash
ansible-doc -t module ansible.builtin.command
ansible-doc -t module ansible.builtin.file
ansible-doc -t module ansible.builtin.shell
```

If using a module from an external collection, install the corresponding collection in your execution environment, then inspect it with `ansible-doc`.

### 4.2. How Do `command`, `shell`, and `raw` Differ?

These three modules serve different purposes and should not be chosen arbitrarily:

**`ansible.builtin.command`** executes a program directly with arguments, **without going through a shell**. Therefore, shell operators like `|`, `>`, `&&`, environment variable expansion like `$HOME`, or shell wildcards will not work in the shell sense.

```bash
# Run the df program with arguments "-h /"
ansible -i inventory.yml web \
  -m ansible.builtin.command -a 'df -h /'
```

**`ansible.builtin.shell`** uses a shell on the target machine to process pipelines, redirections, or required shell syntax:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.shell \
  -a 'df -h / | tail -n 1'
```

Note: The `shell` module introduces a *shell injection* surface if you concatenate untrusted data into the command string. For ordinary parameters, prefer a dedicated module or `command`. Do not use `shell` merely out of habit from typing Linux commands.

**`ansible.builtin.raw`** sends a raw command over the connection to the host, which can help during the bootstrap phase when the target machine lacks a suitable Python installation for regular modules:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.raw \
  -a 'command -v python3'
```

`raw` does not behave like a regular Ansible module regarding output parsing, check mode, and change reporting. Use it only with clear justification; for long-term state management, switch to dedicated modules.

**A common mistake:** writing `-m ansible.builtin.command -a 'ls /tmp | wc -l'` and expecting the shell pipeline to work. The `|` character is not interpreted as a command pipe by `command`; use `shell` if a pipeline is genuinely needed, or break it into purposeful tasks.

### 4.3. Can You Omit `-m` or `-a`?

If `-m` is omitted, the ad hoc CLI defaults to `ansible.builtin.command`. Therefore:

```bash
ansible -i inventory.yml web01 -a 'uptime'
```

Is equivalent in module selection to:

```bash
ansible -i inventory.yml web01 \
  -m ansible.builtin.command -a 'uptime'
```

In team documentation, it is good practice to specify `-m` explicitly so new readers can immediately recognize the action type. Conversely, for `ansible.builtin.ping` which has no required arguments, `-a` can be omitted completely.

Modules with multi-word arguments or special characters require **quoting** appropriate for the shell running on the control node. For complex tasks, YAML playbook syntax is easier to read and more reliable than cramming many arguments onto a single command line.

## 5. Safe Testing on `localhost`

Because the sample inventory uses documentation-only IP addresses, the hands-on task practice will run **locally** on a Linux/macOS machine with Ansible and a compatible Python installed.

### 5.1. Verifying Module Execution Capability

```bash
ansible -i 'localhost,' localhost \
  -c local \
  -m ansible.builtin.ping
```

The trailing comma in `localhost,` tells Ansible this is an **inline host list**, not a file path named `localhost`. The `-c local` option requests execution via the local connection instead of SSH.

If successful, you will see `"ping": "pong"` and `"changed": false`. No external server is needed.

### 5.2. Inspecting Information Without Modifying Configuration

```bash
ansible -i 'localhost,' localhost \
  -c local \
  -m ansible.builtin.command \
  -a 'uname -s'
```

The `command` module executes `uname` and prints the output without intending to modify system state.

### 5.3. Observing Check Mode Before Executing

To create a demonstration directory under `/tmp`:

```bash
# Preview changes: the file module supports check mode
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755' \
  --check --diff

# Run for real after previewing
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755'

# Run again to observe state convergence
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-demo state=directory mode=0755'
```

The first real run (if the directory does not exist yet) typically reports `CHANGED`. Re-running with the same desired state typically reports `SUCCESS` with `changed=false`. This demonstrates **idempotence** when using state-management modules.

Check mode simulates operations supported by the module; `--diff` only shows differences when the module can provide a diff. **Do not treat `--check --diff` as a guarantee of zero side effects for every module or every task**; consult the module documentation regarding check mode support.

### 5.4. Why Is the `localhost` Example Useful?

It isolates three issues that are often conflated:

- Are the `ansible` syntax, module, and arguments correct?
- Does the host pattern select the intended machines in the inventory?
- Do the remote connection and SSH authentication succeed?

Testing on `localhost` helps you learn syntax and module mechanics first, whereas when working with remote hosts, you should start with `--list-hosts` before checking connectivity and making configuration changes.

## 6. Remote Operations: Limiting Scope, Connectivity, and Privilege Escalation

Once real infrastructure is properly defined, you can run the following commands in sequence. First, **list hosts only** without running a module:

```bash
ansible -i inventory.yml 'web:&production:!canary' --list-hosts
```

Next, check connectivity if you have access to real machines:

```bash
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.ping
```

Example of checking file status on servers:

```bash
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.stat \
  -a 'path=/etc/nginx/nginx.conf'
```

`ansible.builtin.stat` only retrieves information about a path. For package or service changes, you must verify the operating system, privilege level, and impact scope:

```bash
# Preview changes if the module backend supports check mode
ansible -i inventory.yml 'web:&production:!canary' \
  -m ansible.builtin.package \
  -a 'name=nginx state=present' \
  --become --check
```

The command above is purely a syntax example for machines with a supported package manager. It will not run against documentation IP addresses and does not guarantee every backend can fully simulate all changes.

### Connection and Privilege Escalation Variables

- `ansible_host`: the actual connection address; distinct from the host alias used in patterns.
- `ansible_user`: the login account. When defined in the inventory, this variable can take higher precedence than the standard `-u` CLI option.
- `ansible_port`: the port for the connection plugin; for SSH this is typically 22 unless configured otherwise.
- `--become`/`-b`: escalate privileges when running the module; `-K`/`--ask-become-pass` prompts for the privilege escalation password when needed.
- `--ask-pass`/`-k`: prompt for the connection password; distinct from the privilege escalation password.

You can add `--forks 5` to control parallelism, but start with a small host scope. Higher fork counts do not guarantee safe changes or that target systems can handle the load. For multi-machine changes, designing a playbook with `serial`, testing, and clear error handling is much more appropriate.

**Secrets handling:** Do not pass passwords, tokens, or private keys in plaintext via `-a`/`-e`. Shell history, terminal logs, and process monitoring tools can capture the command string. Use Ansible Vault, a credential store, or an organization-approved secret management tool.

## 7. Reading Output and Troubleshooting Errors

For a single host, an ad hoc command typically returns output in this format:

```text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

Or:

```text
web01 | CHANGED | rc=0 >>
... command output ...
```

Meaning of common statuses:

| Status | Meaning | Appropriate Action |
| --- | --- | --- |
| `SUCCESS` / `ok` | Module executed successfully, usually reporting no change | Read returned values and verify expectations |
| `CHANGED` | Module reported a state change or a change per module logic | Check impact and note differences |
| `FAILED` | Connection succeeded, but the module/task failed | Inspect error message, `rc`, arguments, permissions, and dependencies |
| `UNREACHABLE` | Ansible could not establish an appropriate connection | Check IP/DNS, SSH/WinRM, port, user, keys, and firewall |

Output from `command`/`shell` may include `rc` (exit code), `stdout`, and `stderr`. Other modules return specialized structures. Read module return-value documentation to avoid jumping to conclusions from a single status line.

**Important note:** `command` and `shell` are normally marked `changed=true` by Ansible simply because the command was executed, even for read-only commands like `uptime`. Therefore, `CHANGED` from a command-execution module **is not proof that system configuration actually changed**. State-based modules like `file` or `package` usually provide more meaningful change reporting.

Common errors:

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `No hosts matched` | Wrong group name, empty pattern, overly narrow `--limit`, or wrong inventory | Use `ansible-inventory --graph` and `ansible ... --list-hosts` |
| `UNREACHABLE` / SSH timeout | Wrong `ansible_host`, port, or blocked network connection | Use `ansible-inventory --host <alias>`, check network/SSH |
| `Permission denied (publickey)` | Wrong `ansible_user`, SSH key, or account permissions | Verify username, SSH agent/private key, and permissions on target host |
| `couldn't resolve module/action` | Wrong FQCN or missing collection containing the module | Check `ansible-doc`, install compatible collection |
| `FAILED` with `ping` even though SSH works | Target machine lacks compatible Python or has wrong interpreter config | Check Python; use `raw` purposefully when bootstrapping |
| Odd results when using `command` with `|`, `>` | `command` does not interpret shell syntax | Pick a dedicated module; only use `shell` when necessary |
| Command runs on too many hosts | Pattern combines multiple groups or wildcard matches broadly | Always run `--list-hosts` first; apply `--limit` when needed |
| `-u admin` still logs in as `deploy` | `ansible_user` variable takes precedence over the standard CLI option | Check effective variables and precedence rules |

When connection details are needed, you can add `-vvv`, but protect logs since infrastructure details or authentication settings may appear.

## 8. When to Use Ad Hoc vs. When to Move to a Playbook

| Ad Hoc Command Fits | Playbook/Role Fits Better |
| --- | --- |
| Quickly checking if hosts can run the `ping` module | Multi-step deployment workflows with ordering |
| Viewing facts, file metadata, or transient status checks | Configuration needing repeatability, review, and change tracking |
| Testing a module on a very small scope | Managing dependencies, handlers, Jinja2 templates, and structured variables |
| Short incident diagnosis with appropriate permissions | Deployments with pre-checks, batching, rollback, and auditing |

Ad hoc commands are great for exploring Ansible behavior, but it is easy to lose track of "what ran, on which machine, and at what version" if it only lives in terminal history. For recurring operational tasks or critical changes, move them into Git-tracked playbooks/roles using managed inventories and compatible module/collection versions. When executing across teams, an orchestration platform such as Ansible Automation Platform can govern execution permissions, schedules, credentials, and job history.

An ad hoc task:

```bash
ansible -i inventory.yml web \
  -m ansible.builtin.file \
  -a 'path=/opt/demo state=directory mode=0755' \
  --become
```

Can be converted into a clearer playbook:

```yaml
---
- name: Standardize application directory
  hosts: web
  become: true
  tasks:
    - name: Ensure demo directory exists
      ansible.builtin.file:
        path: /opt/demo
        state: directory
        mode: "0755"
```

Playbooks enable Git review, variables, conditionals, handlers, and validation via `--syntax-check`/`--check --diff`. Convergence still depends on module choice and task design.

## 9. Hands-on Exercises and Self-Check

### Exercise 1: Identifying Target Host Sets

Using the inventory from Section 2, write patterns to:

1. Select only `db01`.
2. Select all production web hosts.
3. Select all production hosts except canary.
4. Select both web and db without duplicating logical hosts.
5. Select only staging web hosts.

Reference answers:

```bash
ansible -i inventory.yml db01 --list-hosts
ansible -i inventory.yml 'web:&production' --list-hosts
ansible -i inventory.yml 'production:!canary' --list-hosts
ansible -i inventory.yml 'web:db' --list-hosts
ansible -i inventory.yml 'web:&staging' --list-hosts
```

Run each command and compare the host set against the table in Section 2. None of the commands in this exercise execute modules against the documentation IP addresses.

### Exercise 2: Selecting Modules

Match each need with the appropriate module:

| Need | Recommended Module | Why |
| --- | --- | --- |
| Check module execution capability on Linux | `ansible.builtin.ping` | Provides a `pong` signal to verify connectivity/runtime |
| Check `uptime` on a host | `ansible.builtin.command` | Runs a program without needing a shell |
| Use a pipeline combining `ps` and `grep` if truly needed | `ansible.builtin.shell` | Needs shell to interpret the pipe; must control input |
| Check if a configuration file exists | `ansible.builtin.stat` | Retrieves metadata, avoiding direct OS command execution |
| Create a directory with desired permissions | `ansible.builtin.file` | Declares state and can be safely re-run |
| New Linux machine without Python for regular modules | `ansible.builtin.raw` | Supports initial bootstrapping |

### Exercise 3: Controlling Changes

On your Linux/macOS machine, run:

```bash
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.file \
  -a 'path=/tmp/ansible-adhoc-practice state=directory mode=0755' \
  --check --diff
```

Then run it for real (omit `--check --diff`), and run it once more. Note the differences in output before the change, after the change, and once the state already matches. Only delete the practice directory if you confirm it is the one just created by this exercise.

### Self-Check Questions

**1. Why should `ansible -i inventory.yml web --list-hosts` be run before a configuration-changing command?**  
Because it confirms the exact list of selected hosts without launching any module, preventing accidental changes on unintended machines.

**2. Which hosts does `web:&production:!canary` select in the sample inventory?**  
Only `web01`: it belongs to `web` and `production`, and does not belong to `canary`.

**3. Can `ansible.builtin.ping` replace an ICMP check from a router?**  
No. The module verifies Ansible's ability to connect and run modules on a compatible host; it does not send ICMP echo packets like the OS `ping` utility.

**4. Why is the `file` module generally better than `shell: mkdir -p ...` for creating a directory?**  
Because `file` declares the desired target state and provides clearer verification/convergence behavior, including directory permissions.

**5. Does `--check` guarantee simulating every module and every side effect?**  
No. Support varies across modules; you must read module documentation and test appropriately.

**6. When running `ansible ... -a 'uptime'` without `-m`, which module is chosen by default?**  
`ansible.builtin.command`.

## Official References

- [Introduction to ad hoc commands — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html): ad hoc syntax, module examples, and usage limitations.
- [Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): how to select hosts, union/intersection/exclusion, and scope limiting.
- [CLI `ansible`](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html): `-i`, `-m`, `-a`, `--list-hosts`, `--check`, `--diff`, `--limit`, and `--become` options.
- [The `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): default module behavior, shell limitations, and argument handling.
- [The `ansible.builtin.shell` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/shell_module.html): shell execution behavior and input considerations.
- [The `ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): file/directory state management and check mode support.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence of CLI options and connection variables.
