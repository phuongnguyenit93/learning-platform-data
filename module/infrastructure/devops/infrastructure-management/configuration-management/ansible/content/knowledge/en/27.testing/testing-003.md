# Writing `assert` for Preconditions and Critical Outcomes in Ansible

In infrastructure configuration automation, **a playbook finishing without errors does not guarantee the desired state was achieved**. For example, a playbook may write a syntactically valid file to the wrong host, use the wrong port, or create a file with overly permissive access. Checking only the command exit code can leave these bugs undiscovered until much later.

The **`ansible.builtin.assert`** module lets you declare conditions that must hold true at a given point in a playbook. Place `assert` **before making changes** to validate preconditions; place `assert` **after making changes** to verify critical postconditions. When a condition fails, the task fails with a customizable message, halting execution before an error spreads further.

This lesson belongs to the **Testing** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. It connects what you have learned about inventories, SSH/WinRM, playbooks, modules, Jinja2 variables, roles, collections, and Vault with a workflow for **validating changes before execution and verifying state consistently across multiple hosts**.

> The primary exercise uses a Debian-family Linux host and an illustrative configuration file containing no passwords. Examples do not assume a real application is already installed or running; service verification is introduced separately.

## 1. Learning Objectives

After this lesson, you will be able to:

- Write `ansible.builtin.assert` tasks with `that`, `fail_msg`, `success_msg`, and `quiet`.
- Distinguish assertions on **input variables** from assertions on **observed state** after task execution.
- Validate required variables, data types, value ranges, OS facts, and inventory membership.
- Combine `stat`, `register`, `command`, `service_facts`, and `uri` to verify files, permissions, checksums, process state, or HTTP endpoints.
- Use `when`, `until`, and `failed_when` appropriately; understand the limits of `check_mode` and `--diff`.
- Structure preflight checks, changes, and postconditions inside a readable, testable, repeatable playbook.
- Reduce the risk of leaking secrets in assertion messages and CI logs.
- Define explicit success criteria before promoting a playbook to production.

## 2. Why Write Preconditions and Postconditions?

Suppose you have an application deployment role taking `app_listen_port`. A caller might pass an invalid value:

~~~yaml
app_listen_port: 70000
~~~

If that value is simply rendered into a template, the copy task may report success while the service fails to load its config. Validate right **before writing the file**:

~~~yaml
- name: Verify port is within valid range
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_listen_port >= 1
      - app_listen_port <= 65535
    fail_msg: "app_listen_port must be an integer between 1 and 65535."
~~~

Similarly, a `copy` task reporting `ok` or `changed` is not enough to confirm the resulting file has mode `0644` and the right content. After copying, read the actual file with `stat` and `assert`:

~~~yaml
- name: Read deployed file metadata
  ansible.builtin.stat:
    path: /etc/example-assert/app.conf
    checksum_algorithm: sha256
  register: deployed_file

- name: Verify file exists with correct permissions
  ansible.builtin.assert:
    that:
      - deployed_file.stat.isreg | default(false)
      - (deployed_file.stat.mode | default('')) == '0644'
    fail_msg: "Application file is missing, wrong type, or has wrong permissions."
~~~

These two assertions address **two distinct moments**:

| Check type | Timing | Example questions | Value delivered |
|---|---|---|---|
| **Precondition** | Before mutating tasks | Is the port valid? Correct OS? Required variables present? | Blocks invalid inputs or wrong targets |
| **Postcondition** | After mutating tasks | Does the file exist? Right mode? Service running? | Verifies actual outcomes instead of relying only on `changed` |
| **Invariant** | Before and/or after changes | Is the management IP unchanged? Secret dir still owned by root? | Preserves conditions that must always hold during operations |
| **Readiness/health** | After startup, possibly with waiting | Does the endpoint return HTTP 200? Is the port open? | Waits until the system is genuinely ready before proceeding |

### Where `assert` Fits in the Automation Flow

~~~mermaid
flowchart TD
    A["Inputs from inventory, vars, CI"] --> B["Preflight: assert preconditions"]
    B --> C{"All conditions met?"}
    C -- No --> X["Fail fast with actionable error message"]
    C -- Yes --> D["Tasks: modify infrastructure state"]
    D --> E["Collect results: stat, facts, uri, command"]
    E --> F["Postcondition: assert critical outcomes"]
    F --> G{"Meets expectations?"}
    G -- No --> H["Halt rollout, investigate or perform controlled rollback"]
    G -- Yes --> I["Proceed to next host/batch"]
~~~

A good assertion must be **specific, observable, and directly tied to the success of the run**. For instance, "file must exist and checksum matches" is better than "playbook had no errors"; whereas "service works well in production" is too vague unless backed by concrete measurements.

## 3. `ansible.builtin.assert` Syntax

The `ansible.builtin.assert` module is part of `ansible-core` and works across operating systems, including Windows. It evaluates expressions and does not itself write configuration to target hosts.

~~~yaml
- name: Validate input parameters
  ansible.builtin.assert:
    that:
      - app_environment in ['dev', 'staging', 'production']
      - app_replicas is integer
      - app_replicas > 0
    fail_msg: "Environment or replica count is invalid."
    success_msg: "Input parameters meet requirements."
    quiet: true
~~~

| Parameter | Meaning | Notes |
|---|---|---|
| `that` | Single expression or list of expressions that must evaluate to true | **Required**; uses the same syntax as `when` conditionals |
| `fail_msg` | Message displayed when the assertion fails | Should state root cause/remediation without exposing secrets |
| `success_msg` | Optional message when all conditions pass | Useful for clear CI logs |
| `quiet` | Reduces verbose success details printed to output | Not a secret-masking mechanism |
| `msg` | Legacy alias for `fail_msg` | Prefer `fail_msg` in new playbooks |

Use the **FQCN `ansible.builtin.assert`** to avoid module-name collisions when a project uses multiple collections.

### Rules for Combining Multiple Conditions

A list under `that` uses **AND** logic: **all** conditions must be true.

~~~yaml
- name: Require both valid hostname and port
  ansible.builtin.assert:
    that:
      - app_hostname is string
      - app_hostname | length > 0
      - app_port >= 1
      - app_port <= 65535
~~~

If you need **OR** logic, write it within a single expression:

~~~yaml
- name: Accept only two deployment zones
  ansible.builtin.assert:
    that:
      - deployment_zone == 'zone-a' or deployment_zone == 'zone-b'
~~~

Or check list membership:

~~~yaml
- name: Accept only two deployment zones
  ansible.builtin.assert:
    that:
      - deployment_zone in ['zone-a', 'zone-b']
~~~

Inside `that` expressions, **do not wrap variable expressions in `{{ ... }}`**. Expressions are already evaluated in a Jinja2 context like `when`; nested templating easily causes warnings or errors.

~~~yaml
# CORRECT
that:
  - app_port >= 1

# AVOID
that:
  - "{{ app_port >= 1 }}"
~~~

For complex expressions containing colons or special YAML characters, quote the entire expression or use a `>-` block scalar. For example:

~~~yaml
- name: Output must not contain unwanted error strings
  ansible.builtin.assert:
    that:
      - "'ERROR:' not in operation_result.stdout"
~~~

## 4. Checking Required Variables, Types, and Ranges

### 4.1. Checking That a Variable Is Defined

The input `app_api_url` is required and should not default to guessing a production domain:

~~~yaml
- name: Require API URL to be declared
  ansible.builtin.assert:
    that:
      - app_api_url is defined
    fail_msg: "Missing required variable app_api_url in inventory or play vars."

- name: Validate API URL content
  ansible.builtin.assert:
    that:
      - app_api_url is string
      - app_api_url | length > 8
      - app_api_url is match('^https://')
    fail_msg: "app_api_url must be a non-empty HTTPS URL."
~~~

Separating `is defined` first prevents the subsequent task from reading an undefined variable. A defined value that is `''` or `null` can still be invalid; `is defined` **does not replace** content validation.

### 4.2. Checking Actual Variable Types

~~~yaml
- name: Validate parameter types
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_enabled is boolean
      - app_allowed_hosts is sequence
    fail_msg: "Incorrect type for app_listen_port/app_enabled/app_allowed_hosts."
~~~

Note that `sequence` also matches strings in Jinja2; if a variable **must be a list**, check the exact type, for example:

~~~yaml
- name: Enforce allowed_hosts is a list
  ansible.builtin.assert:
    that:
      - app_allowed_hosts is sequence
      - app_allowed_hosts is not string
      - app_allowed_hosts is not mapping
~~~

Common type checks:

| Desired type | YAML value to supply | Suggested check |
|---|---|---|
| Integer | `app_listen_port: 8080` | `app_listen_port is integer` |
| Boolean | `app_enabled: true` | `app_enabled is boolean` |
| String | `app_name: "inventory-api"` | `app_name is string` |
| List | `app_allowed_hosts: ["a", "b"]` | `is sequence` with `is not string` and `is not mapping` |
| Dictionary | `app_metadata: {owner: platform}` | `app_metadata is mapping` |

When running:

~~~bash
ansible-playbook -i inventory.ini deploy.yml -e 'app_listen_port=8080'
~~~

extra vars in `key=value` syntax typically produce **strings**, so `app_listen_port is integer` may fail. To preserve numbers, booleans, or lists, pass a YAML file:

~~~yaml
# site-vars.yml
---
app_listen_port: 8080
app_enabled: true
app_allowed_hosts:
  - app1.example.internal
~~~

~~~bash
ansible-playbook -i inventory.ini deploy.yml -e @site-vars.yml
~~~

Avoid "fixing" this by blindly applying `| int` to every variable and ignoring the original type: an invalid string like `"abc"` can coerce to the filter's default value and hide input errors. If you decide to permit numeric strings, **define the schema explicitly** and verify it is a numeric string before casting.

### 4.3. Verifying the Right Environment and Host Group

~~~yaml
- name: Do not run production config on other environments
  ansible.builtin.assert:
    that:
      - deploy_environment in ['staging', 'production']
      - inventory_hostname in groups['app_servers']
    fail_msg: "Host or environment does not match approved scope."
~~~

The example assumes the inventory defines the `app_servers` group and `deploy_environment` variable. If the play already targets `hosts: app_servers`, the membership check may seem logically redundant, yet in multi-group playbooks it provides an explicit guard. Never rely on a self-declared variable inside the playbook as the sole proof that "this is indeed production"; cross-check inventory, CI target, host identity, and deployment permissions.

## 5. Checking Preconditions from Facts and the Filesystem

Some tasks require real host facts rather than relying solely on variables in Git. For instance, a Debian template must not run on Windows or FreeBSD.

~~~yaml
- name: Ensure OS belongs to the Debian family
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] == 'Debian'
    fail_msg: "This playbook only supports Debian-family Linux hosts."
~~~

**Requirement:** the playbook must enable `gather_facts: true` or have already collected facts via `ansible.builtin.setup`. If `gather_facts: false` and facts have not been populated from an appropriate source, the check may fail due to missing data.

For existing resources on the host, use `stat`:

~~~yaml
- name: Read configuration directory information
  ansible.builtin.stat:
    path: /etc/example-assert
    follow: false
  register: pre_config_directory

- name: Reject if path is occupied by a file or symlink
  ansible.builtin.assert:
    that:
      - >
        not pre_config_directory.stat.exists or
        (pre_config_directory.stat.isdir | default(false))
    fail_msg: "/etc/example-assert already exists but is not a real directory."
~~~

When a `stat` key is absent (e.g., file does not exist yet), use `| default(false)` or check `is defined`. POSIX `stat` and `ansible.windows.win_stat` are separate modules; Linux examples do not apply verbatim to Windows.

### Need to Check Service Reachability?

A local Linux check can use:

~~~yaml
- name: Check service port is open before dependent steps
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    timeout: 5
    state: started
  changed_when: false
~~~

Use this only when architecturally accurate: checking local port `5432` makes sense only if the service actually runs on the managed host. `wait_for` itself performs the wait/check, so an additional `assert` is not strictly necessary. Where a check returns structured data needing evaluation (such as record counts or HTTP status), that is where `assert` adds value.

## 6. Complete Example: Checking Before and After Deploying a Config File

We will deploy a file **containing no secrets** to illustrate building measurable postconditions. Goals:

- Run only on Debian-family Linux.
- Configured port must be an integer in `1..65535`.
- `/etc/example-assert` is created as a real directory.
- `/etc/example-assert/app.conf` has exact content, `root` owner, and mode `0644`.
- If one host fails a check, stop rolling out to subsequent hosts.

Assume inventory:

~~~ini
[app_servers]
app01 ansible_host=192.0.2.21
app02 ansible_host=192.0.2.22
~~~

`192.0.2.0/24` addresses are for documentation only; replace with authorized lab hosts. The control node needs SSH, `sudo`/`become`, and Python on managed nodes. The example neither installs nor starts a real application.

### File `deploy.yml`

~~~yaml
---
- name: Deploy configuration file and verify outcomes
  hosts: app_servers
  gather_facts: true
  become: true
  serial: 1
  any_errors_fatal: true

  vars:
    app_listen_port: 8080
    app_config_directory: /etc/example-assert
    app_config_path: "{{ app_config_directory }}/app.conf"
    app_config_text: "listen_port={{ app_listen_port }}\n"

  pre_tasks:
    - name: Verify host OS and port before making changes
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
          - app_listen_port is integer
          - app_listen_port >= 1
          - app_listen_port <= 65535
        fail_msg: "Only Debian with integer app_listen_port 1..65535 is supported."
        quiet: true

    - name: Inspect object at configuration path
      ansible.builtin.stat:
        path: "{{ app_config_directory }}"
        follow: false
      register: config_directory_before

    - name: Prevent overwriting an unexpected file or symlink
      ansible.builtin.assert:
        that:
          - >
            not config_directory_before.stat.exists or
            (config_directory_before.stat.isdir | default(false))
        fail_msg: "Configuration path exists but is not a directory."

  tasks:
    - name: Ensure configuration directory exists
      ansible.builtin.file:
        path: "{{ app_config_directory }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Deploy configuration file
      ansible.builtin.copy:
        content: "{{ app_config_text }}"
        dest: "{{ app_config_path }}"
        owner: root
        group: root
        mode: "0644"
      register: copy_result

    - name: Read actual file after deployment
      ansible.builtin.stat:
        path: "{{ app_config_path }}"
        follow: false
        checksum_algorithm: sha256
      register: config_after
      when: not ansible_check_mode

    - name: Confirm file was created
      ansible.builtin.assert:
        that:
          - config_after.stat.exists | default(false)
          - config_after.stat.isreg | default(false)
        fail_msg: "app.conf is missing or has the wrong file type."
      when: not ansible_check_mode

    - name: Verify owner, permissions, and checksum
      ansible.builtin.assert:
        that:
          - (config_after.stat.pw_name | default('')) == 'root'
          - (config_after.stat.gr_name | default('')) == 'root'
          - (config_after.stat.mode | default('')) == '0644'
          - (config_after.stat.checksum | default('')) == (app_config_text | hash('sha256'))
        fail_msg: "app.conf has wrong content, owner, or mode."
        success_msg: "app.conf meets all postconditions."
        quiet: true
      when: not ansible_check_mode

    - name: Record status without printing full file contents
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }}: copy changed={{ copy_result.changed }}"
~~~

### Playbook Breakdown

1. `gather_facts: true` provides `ansible_facts['os_family']` so preflight runs only on Debian and compatible distributions.
2. `app_listen_port is integer` enforces the type requirement; range `1..65535` rejects out-of-bounds values.
3. `stat` with `follow: false` inspects the config path upfront; the playbook prevents accidentally using a symlink or file instead of a directory.
4. `file` creates the directory with mode `0755`, while `copy` writes explicit content with mode `0644`. Modes are quoted so YAML does not misinterpret octal integers.
5. `register: copy_result` captures module output. `copy_result.changed` helps observe idempotency but **must not be used as the sole proof** that the file is correct.
6. `stat` with `checksum_algorithm: sha256` reads the deployed file and computes its checksum on the managed node.
7. The postcondition assertion checks owner/group/mode and the SHA-256 hash of the **input content**. This post-operation verification is stronger than inspecting the `changed` flag alone.
8. `serial: 1` processes one host at a time; `any_errors_fatal: true` halts the rollout on severe failure so subsequent hosts are untouched.
9. **Postcondition tasks are skipped in check mode** because check mode does not guarantee the file was actually created or updated.

**Note:** `app_config_text` is used for both copying and computing the expected hash, so the check proves file content matches the rendered input. If you need to prove the **input was approved** or an artifact was not tampered with in the pipeline, compare the checksum against a trusted build source rather than only against an in-playbook variable.

### Test Execution

~~~bash
# 1. Syntax analysis
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# 2. Simulate changes on one host
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit app01

# 3. Apply on an authorized lab host
ansible-playbook -i inventory.ini deploy.yml --limit app01

# 4. Once checks pass, apply to the group
ansible-playbook -i inventory.ini deploy.yml
~~~

These commands illustrate the workflow; `--check` may report a missing path because the target directory is not actually created, so real-state assertions are skipped during simulation. Never treat `--check --diff` as proof of final postconditions.

### Expected Outcomes

| Scenario | Precondition | Copy/file | Postcondition |
|---|---|---|---|
| Numeric port `8080`, Debian, first run | Pass | Creates dir and file | Exists, owner/mode/hash match |
| Re-run with identical input | Pass | Typically `ok`, no changes | Still passes |
| Port `70000` | **Fail** | Not run | Not run |
| `app_listen_port: "8080"` as string | **Fail on type** | Not run | Not run |
| `/etc/example-assert` is already a file | **Fail preflight** | Does not overwrite | Not run |
| Another tool/process edits file after `copy` | May pass | Task runs | Can catch wrong owner/mode/hash |
| `--check` only when file does not exist | Input passes | Predicts changes | **Skips** post-state verification |

Assertions cannot guarantee no other process modifies the file **after** `stat` completes. For continuous assurance, pair this with drift detection or configuration monitoring that periodically reconciles state.

## 7. Verifying Services Instead of Only Files

A file with a valid checksum does not prove an application loaded the configuration successfully. For a real service, add measurements such as:

| Target outcome | Data source to read | Check |
|---|---|---|
| Service registered in service manager | `ansible.builtin.service_facts` | Service key present in dictionary |
| Service is running | `service_facts`, `systemctl is-active` | `state == 'running'` or equivalent command |
| TCP port is open | `ansible.builtin.wait_for` | Port listening within timeout |
| HTTP health is ready | `ansible.builtin.uri` + `until` | Status 200 and expected body/fields |
| Daemon config is valid | Validation command like `nginx -t` | Return code 0 |
| API returns expected version | `uri` + `register` | `json.version == expected_version` |

### Example: Service Facts

~~~yaml
- name: Gather service facts
  ansible.builtin.service_facts:

- name: Verify Nginx is running under systemd
  ansible.builtin.assert:
    that:
      - "'nginx.service' in ansible_facts.services"
      - ansible_facts.services['nginx.service'].state == 'running'
    fail_msg: "Nginx service is not in running state."
~~~

This example targets Linux hosts using **systemd** where the unit is named `nginx.service`. Service names and returned fields vary across systems, so inspect actual host facts. Avoid indexing `ansible_facts.services['nginx.service']` directly before verifying the key exists; you can split into two tasks for clearer error messages.

### Example: HTTP Healthcheck with Waiting

Assuming an application runs on the managed node and exposes `/health` on port 8080:

~~~yaml
- name: Wait for application HTTP service to respond
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: false
  register: health_result
  until: (health_result.status | default(0)) == 200
  retries: 5
  delay: 3
  changed_when: false
  when: not ansible_check_mode

- name: Confirm final healthcheck passed
  ansible.builtin.assert:
    that:
      - health_result.status == 200
    fail_msg: "HTTP healthcheck did not return status 200."
  when: not ansible_check_mode
~~~

`until` combined with `retries`/`delay` polls before failing; the trailing `assert` states the acceptance criterion explicitly. Use `until` only for measurements that can **transition from unready to ready over time**. Wrong types or out-of-range ports are input errors and should not be retried.

`127.0.0.1` is probed **from the managed node itself**, not from a load balancer or end user. To probe from the control node, use `delegate_to: localhost` (when reachable); to test external traffic paths, add a dedicated check.

### Example: Validating a Command with a Clear `fail_msg`

~~~yaml
- name: Run Nginx syntax validation
  ansible.builtin.command: /usr/sbin/nginx -t
  register: nginx_config_test
  changed_when: false
  failed_when: false
  when: not ansible_check_mode

- name: Report configuration validation failure via assertion
  ansible.builtin.assert:
    that:
      - (nginx_config_test.rc | default(127)) == 0
    fail_msg: "nginx -t failed; inspect secured logs to diagnose."
  when: not ansible_check_mode
~~~

Using `failed_when: false` above is **intentional**: it preserves command output so the subsequent `assert` decides failure with a clear message. Without a following assertion, setting `failed_when: false` can silently swallow real errors. Never print `stderr` if it could contain credentials or sensitive configuration.

## 8. How `assert`, `fail`, `when`, `failed_when`, and `until` Differ

| Mechanism | Purpose | Appropriate example |
|---|---|---|
| `ansible.builtin.assert` | Requires expressions to be true; fails task otherwise | `port in range`, file `0644`, checksum match |
| `ansible.builtin.fail` | Intentionally aborts task with a message | Catching a disallowed business branch |
| `when` | Executes a task only if a condition is true | Running postconditions only outside check mode |
| `failed_when` | Defines when **a single task's** result counts as failure | CLI returns code 1 for an optional business state |
| `changed_when` | Defines when a task counts as having changed state | Read-only `command` checks always report `changed: false` |
| `until` + `retries`/`delay` | Retries a task until a condition holds | Waiting for a service to return HTTP 200 |
| `wait_for` | Waits for a port/file/connection condition | Waiting for a TCP port to open |
| `block`/`rescue` | Handles control flow when a task fails | Logging, isolating a host, or rolling back while access/permissions remain |

Using `fail` instead of `assert` to reject a specific branch:

~~~yaml
- name: Reject execution outside approved window
  ansible.builtin.fail:
    msg: "Change window has not been approved."
  when: not change_window_approved | default(false) | bool
~~~

Evaluating command output directly on the task:

~~~yaml
- name: Run installed application validator
  ansible.builtin.command: /usr/local/bin/appctl validate
  register: validation_result
  changed_when: false
  failed_when: >
    (validation_result.rc != 0) or
    ('INVALID' in (validation_result.stdout | default('')))
~~~

**Common pitfall:** A list of multiple expressions in `failed_when` also uses **AND** logic. If you want to fail when **any** condition is met, write one expression combined with `or` (as above). By contrast, `assert`'s `that` list requires **all** conditions to be true.

When an assertion fails inside a `block`, tasks inside `rescue` can execute. However, `rescue` does not automatically restore the system to its prior state; if a network device change severed SSH or a database migration is irreversible, `rescue` may be unable to recover. Design rollbacks so they do not depend solely on "running more commands" if connectivity is lost.

## 9. Using Assertions in Roles: Enforcing the Input Contract

A role can place input validation inside `tasks/main.yml` or run it via `pre_tasks` before invoking the role. When sharing roles across teams, also document parameters in `meta/argument_specs.yml` (Ansible supports role argument-spec validation).

Example `nginx_site` role defaults:

~~~yaml
# roles/nginx_site/defaults/main.yml
---
nginx_site_port: 8080
nginx_site_document_root: /srv/nginx-site
~~~

Input specification:

~~~yaml
# roles/nginx_site/meta/argument_specs.yml
---
argument_specs:
  main:
    short_description: Configure Nginx website
    options:
      nginx_site_port:
        type: int
        required: false
        default: 8080
        description: HTTP listening port.
      nginx_site_document_root:
        type: str
        required: false
        default: /srv/nginx-site
        description: Website document root directory.
~~~

Add assertions in `tasks/main.yml` for **business rules** beyond basic types:

~~~yaml
- name: Reject unprivileged or disallowed ports per role policy
  ansible.builtin.assert:
    that:
      - (nginx_site_port | int) >= 1024
      - (nginx_site_port | int) <= 65535
    fail_msg: "This role only permits application ports 1024..65535."
~~~

Here `| int` illustrates how a role can accept values coerced from string inputs; if you require strict native integers, add `nginx_site_port is integer`. `argument_specs.yml` documents and validates input types, while `assert` enforces policies, cross-variable constraints, and live state.

**Do not confuse `default` in an argument spec with the role's actual runtime default source**: define runtime defaults in `defaults/main.yml` and keep documentation/argument specs synchronized.

## 10. Multi-Host Checks: Does One Failed Machine Stop the Entire Batch?

By default, a task failure on one host stops further tasks **on that host**, while Ansible continues on other hosts. For general configuration runs, this may be acceptable; for rolling deployments, a canary failure should stop subsequent hosts from receiving the change.

~~~yaml
- name: Run checks sequentially across hosts
  hosts: app_servers
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Check host meets requirements
      ansible.builtin.assert:
        that:
          - app_host_ready | default(false) | bool
        fail_msg: "Host failed preflight check."
~~~

- `serial: 1`: processes one host per batch for clear observation.
- `any_errors_fatal: true`: halts remaining hosts/batches upon an unhandled failure.
- `--limit app01`: targets a specific host for canary testing.
- `ignore_errors: true`: should normally **not** be placed on critical assertions, as it defeats the gate.
- `run_once: true`: runs on only one host per batch; with `serial`, it can run **once per batch**, not once for the entire play.

When an assertion depends on host-specific variables like `inventory_hostname` or `ansible_facts`, run the check **on every host**. Using `run_once` for such checks can leave other hosts unverified.

Some failures such as `UNREACHABLE` occur **before an assertion even has data to evaluate**. Therefore, still check connectivity, permissions, and fact availability, and never treat assertions as a replacement for infrastructure monitoring.

## 11. `assert` in Check Mode and Diff Mode

Separate three distinct purposes:

| Tool/mode | What it tells you | What it does not tell you |
|---|---|---|
| `--syntax-check` | Playbook parses cleanly at the tool-supported syntax/structure level | Does not prove runtime conditions on real hosts |
| `--check` | Simulates impact of modules **supporting check mode** | Does not guarantee the entire task chain produces the final state |
| `--diff` | Before/after contents for modules **supporting diff** | Does not automatically verify invariants or service health |
| `ansible.builtin.assert` | Whether an expression holds given current data at evaluation time | Does not itself generate data or observe future post-apply state |
| Postconditions via `stat`/`uri` | Reads part of real state at execution time | Does not guarantee state won't drift afterward |

`ansible.builtin.assert` supports check mode and does not modify managed nodes. When checking input variables, it can run normally under `--check`. However, if it inspects a **file that an earlier `copy` task only simulated creating**, in check mode that file may **not exist yet**. The assertion will fail even though an actual run would succeed.

A clean separation:

~~~yaml
# Always run: validates input variables
- name: Validate parameters before execution
  ansible.builtin.assert:
    that:
      - app_listen_port is integer
      - app_listen_port >= 1
      - app_listen_port <= 65535

# Only after applying real changes
- name: Verify final file state
  ansible.builtin.assert:
    that:
      - post_file.stat.isreg | default(false)
  when: not ansible_check_mode
~~~

The postcondition task above assumes `post_file` is populated by `stat` after apply and is likewise skipped in check mode.

**Do not set `check_mode: false` on every task just to force them to run during a preview.** Doing so can execute real mutations while operators think they are running a dry run. If you need read-only measurements during check mode, verify the module/command is genuinely read-only and document why.

### Idempotence Verification

After the initial deployment, re-run the same playbook and expect stabilized state-management tasks to report `ok` rather than `changed`. Assertions can verify postconditions on **both runs**, yet **do not by themselves prove idempotence**; inspect the recap, module/file changes, and actual diffs.

## 12. Writing Diagnostic Assertion Messages Without Leaking Secrets

Good messages state the **condition, scope, and what to check**:

~~~yaml
- name: Check minimum free disk space
  ansible.builtin.assert:
    that:
      - available_mb >= min_required_mb
    fail_msg: >-
      Host {{ inventory_hostname }} lacks sufficient free space for deployment;
      at least {{ min_required_mb }} MB is required.
~~~

This assumes `available_mb` was gathered from a reliable source. Avoid generic messages like `"Something went wrong"` that leave operators guessing what failed.

**Never embed plaintext passwords, tokens, or private keys in `fail_msg`/`success_msg`.** When an assertion touches secret data, consider `no_log: true`:

~~~yaml
- name: Check only whether secret was supplied
  ansible.builtin.assert:
    that:
      - app_api_token is defined
    fail_msg: "Missing application credential from secret manager/Vault."
  no_log: true
~~~

Even with `no_log` set, secrets remain in Ansible memory or may be consumed by other modules. `quiet: true` **is not a security mechanism**: it only trims success output verbosity; callbacks, script logs, and external tools still require control.

For sensitive data, confirm the secret source is populated rather than printing it to "check if it's right". To validate a credential against a service, use an API/healthcheck returning **authentication status** rather than echoing the credential.

## 13. Common Assertion Errors

| Symptom | Cause | Fix |
|---|---|---|
| `'variable' is undefined` | Variable read before declaration or facts not gathered | Check `is defined`, load vars, or set `gather_facts: true` |
| Assertion passes on `copy` yet file is wrong | Checking `copy_result.changed` instead of real state | Use `stat`/checksum/owner/mode and postconditions |
| `that` contains `{{ ... }}` and triggers warnings | Nested templating inside conditional expression | Write `that: - port >= 1` |
| Port `8080` rejected as wrong type | Passed via `-e port=8080` creating a string | Use `-e @vars.yml` or controlled schema conversion |
| Check mode fails because file does not exist | Postcondition ran without real changes applied | Skip postconditions via `when: not ansible_check_mode` |
| `stat.isreg` is undefined | Path does not exist or is a different object type | Use `| default(false)` and check `exists` first |
| Other hosts continue when one host fails | Default play behavior continues across healthy hosts | Consider `serial` and `any_errors_fatal` |
| `failed_when` list does not fail as expected | List items are joined with AND | Combine conditions in one expression with `or` |
| CI log exposes token in `fail_msg` | Printing secret content on failure | Print safe messages only and add `no_log` when appropriate |
| Health assertion runs before service is ready | Missing startup/restart grace period | Use `until` or `wait_for` before asserting |
| `service_facts` missing `nginx.service` | Different service manager or service not installed | Inspect keys and OS/service manager; don't assume unit names |
| `assert` passes yet connectivity drops afterward | Condition measured a single moment, not whole system | Add reconnect checks, traffic checks, monitoring, and rollback |

## 14. Workflow for Integrating Assertions into CI/CD

An Ansible pipeline can follow these stages:

~~~mermaid
flowchart TD
    A["Commit playbook / role / inventory"] --> B["Lint + syntax-check"]
    B --> C["Validate input schema and preflight"]
    C --> D["Check mode + diff where supported"]
    D --> E["Deploy to test environment"]
    E --> F["Postconditions: file / service / HTTP"]
    F --> G{"Pass?"}
    G -- No --> H["Halt pipeline and investigate/rollback"]
    G -- Yes --> I["Approve/roll out production in batches"]
    I --> J["Postconditions + system observation"]
~~~

Verification layers should progress from **low-cost and non-mutating** to **costly and impactful**:

1. **Static checks:** syntax checks, linting, variable schemas, and naming conventions.
2. **Preflight:** `assert` on inputs, facts, access permissions, and environment prerequisites.
3. **Preview:** `--check --diff` on an appropriate group/host, accounting for simulation limits.
4. **Apply to staging:** run real changes in an authorized environment and check postconditions.
5. **Canary production:** use `--limit`/`serial`, deploy to a small slice, and verify postconditions.
6. **Rollout:** proceed only after the previous batch passes assertions and operational metrics.
7. **Post-deploy observation:** monitor drift, logs, health, and roll back if necessary.

If a task loses connectivity to a device or part of the infrastructure, assertions **cannot automatically restore the management path**. For routers, switches, firewalls, and sensitive components, maintain an out-of-band recovery channel; for databases, assess migration rollback, data consistency, and side effects beyond the playbook.

**Test design matters more than assertion count:** prioritize conditions reflecting real user commitments or operational safety: right version, effective configuration, ready service, intact data, unleaked secrets, and intact management access.

## 15. Hands-On Exercises

### Exercise 1 — Blocking Invalid Port Configuration

Create a playbook accepting `app_listen_port` via `-e @vars.yml`. Write assertions requiring:

- The variable exists.
- The value is an integer.
- The value is within `1024..65535` per lab policy.
- On failure, the message identifies the variable and valid range.

**Hint:** Check `is defined` before comparing values. Test `8080`, `80`, `70000`, and `"8080"` to observe the difference between integers and strings.

### Exercise 2 — Verifying Actual File State

Use `file` to create `/etc/example-assert` and `copy` to create `app.conf`. Write `stat` + `assert` checks verifying:

- File exists and is a regular file.
- Owner/group are `root`.
- Mode is `0644`.
- SHA-256 checksum matches the input content.

Next, manually change the mode on the lab host to `0666` and re-run the playbook. Explain why `copy` restores the mode and the postcondition still passes.

### Exercise 3 — Comparing `assert` with `changed_when`

A task `command: /usr/bin/true` reports `changed` even though it is only used as a check. Set `changed_when: false` and add an assertion checking `rc == 0`. Answer: does `changed_when` validate the business outcome, or does it only alter how state change is reported?

### Exercise 4 — Distinguishing Check Mode from Real Apply

Run `deploy.yml` from Section 6 on a clean lab host with `--check --diff`, then run it for real. Observe why file-reading postconditions are skipped in check mode and why they must run after apply. If `when: not ansible_check_mode` were replaced with an always-true condition, how could the result mislead operators?

### Exercise 5 — Application Health Conditions

Suppose a server returns `HTTP 503` for the first 10 seconds of startup before returning `200`. Use `ansible.builtin.uri` with `until`/`retries`/`delay`, followed by an `assert` on the final status. Explain why this should not be replaced by a single immediate assertion.

### Exercise 6 — Multi-Host Scenario

Group `app_servers` contains three hosts. The second host lacks disk space to install the app. Design `pre_tasks` and play settings so remaining hosts are skipped if the canary host fails. Describe the roles and limitations of `serial: 1` and `any_errors_fatal: true`.

### Review Questions

1. Why is an assertion on `copy_result.changed` insufficient to prove a file is right?
2. Does a multi-line `that` list use AND or OR logic?
3. Should you use `{{ ... }}` inside a `that` condition?
4. When should postconditions use `when: not ansible_check_mode`?
5. What problem do `register` + `stat` solve?
6. How does `failed_when` differ from `assert`?
7. When should you use `until` instead of a single assertion?
8. Why is `quiet: true` not a secret-protection mechanism?
9. Can `run_once` combined with `serial` miss per-host checks?
10. Can assertions replace healthchecks and tested rollbacks?

**Answer hints:** (1) `changed` only reports whether the task changed something; (2) AND; (3) no; (4) when actual state exists only after apply; (5) reading real state for evaluation; (6) `failed_when` defines failure for its own task, while `assert` is an independent expression-checking task; (7) conditions that take time to stabilize; (8) it only trims success output; (9) yes, because `run_once` runs per batch; (10) no.

## 16. Conclusion

A reliable playbook expresses both the **conditions permitting a change** and the **signals proving the change achieved its goal**. `ansible.builtin.assert` is a concise tool for turning those expectations into runnable checks that fail fast and stay observable in CI.

Place assertions on **variables and facts before mutating**, read **real state via `stat`, facts, or healthchecks after mutating**, and respect the boundary between check mode and real apply. In multi-host environments, combine `serial`, per-host verification, out-of-band recovery paths, and rollout stop criteria. That is how Ansible operates consistently while catching failures a "green" playbook run might otherwise miss.

## Official Documentation

- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): `that`, `fail_msg`, `quiet`, and check mode support.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): inspecting files, object types, checksums, and modes.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `changed_when`, `any_errors_fatal`, and rescue.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of simulation and diff output.
- [Ansible — `ansible.builtin.service_facts`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/service_facts_module.html): reading service states.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): checking HTTP/APIs from managed nodes.
- [Ansible — `ansible.builtin.wait_for`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): waiting for ports/files/states before continuing.
- [Ansible — Playbooks: loops, conditionals, retries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `until`, `retries`, and `delay`.
- [Ansible — Validating role arguments](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): `meta/argument_specs.yml` and role input contracts.
