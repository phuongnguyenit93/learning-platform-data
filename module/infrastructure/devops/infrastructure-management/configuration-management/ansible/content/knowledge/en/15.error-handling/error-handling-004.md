# Using assert and fail for Preconditions in Ansible

## 1. Why check preconditions?

An Ansible playbook typically executes multiple sequential steps: inspecting the operating system, preparing directories, generating configuration, installing packages, starting services, and verifying results. Subsequent steps are valid only when the conditions for prior steps have been met.

For example, an application deployment role might require:
- The target host belongs to a supported OS family.
- The OS version falls within the tested range.
- Package name, version, port, and path variables are declared.
- The deployment directory is accessible and the execution account has appropriate permissions.
- Dependent services are ready before configuring the application.

If the playbook skips these checks, failures might only surface in a later task—such as a package manager error, template error, or service startup failure. Messages at that point often make it harder to pinpoint the original root cause.

Ansible provides two helpful modules for precondition control:

- **`ansible.builtin.assert`**: evaluates one or more expressions. If a condition is false, the task fails with an author-defined message.
- **`ansible.builtin.fail`**: explicitly ends the task in a failed state when the current logic branch is not permitted to proceed.

`assert` fits when you want to state "all of the following conditions must be true." `fail` fits when you have identified a specific situation that must stop immediately. Both help the playbook fail early with clear causes and avoid making unsuitable changes.

## 2. Syntax and behavior of assert

Simple example:

~~~yaml
- name: Verify OS family is supported
  ansible.builtin.assert:
    that:
      - ansible_facts['os_family'] in ['Debian', 'RedHat']
    fail_msg: "Host {{ inventory_hostname }} uses an unsupported OS family"
    success_msg: "OS on {{ inventory_hostname }} is supported"
~~~

Common parameters:

| Parameter | Meaning |
|---|---|
| `that` | An expression or list of expressions that must evaluate to true |
| `fail_msg` | Message displayed when any condition is not met |
| `success_msg` | Message displayed when all conditions are met |
| `quiet` | Reduces task output verbosity when supported by the version |

When `that` is a list, **all conditions must be true**. If one condition is false, the task fails. Do not treat the list as a mechanism to collect every possible error like a dedicated schema validator. Write sufficiently clear summary messages and split assertions into groups when diagnosing different input types.

~~~yaml
- name: Verify deployment parameters
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name | length > 0
      - app_port is defined
      - app_port | int >= 1
      - app_port | int <= 65535
    fail_msg: "Missing application name or port is outside valid range"
~~~

`is defined` verifies the variable exists; subsequent checks verify its value is usable. Note that casting with the `int` filter can turn a non-numeric string into a default numeric value according to filter rules. For strict input validation, check format before relying solely on type casting.

## 3. fail: explicitly stopping along a logic branch

`ansible.builtin.fail` does not check a list of conditions like `assert`. This task always fails when executed; authors typically pair it with `when` so it stops only in unacceptable cases.

~~~yaml
- name: Stop if OS is out of scope
  ansible.builtin.fail:
    msg: >-
      Cannot deploy on {{ ansible_facts['distribution'] }}
      {{ ansible_facts['distribution_version'] }}.
      Only Debian and Ubuntu are supported in tested releases.
  when: ansible_facts['distribution'] not in ['Debian', 'Ubuntu']
~~~

If the `when` condition is false, the task is skipped; if true, the task fails and the play stops on that host via Ansible's standard error handling.

| Situation | Appropriate module | Reason |
|---|---|---|
| Multiple required variables must exist | `assert` | Consolidates conditions into one input contract |
| Verifying port falls within valid range | `assert` | Clearly expresses true condition |
| Verifying dependent service is ready | `assert` or conditional `fail` | Checks status and explains why |
| Operating system outside supported scope | `fail` with `when`, or `assert` | Pick one consistent style |
| Operator selected the wrong production environment | Conditional `fail` | Stops clearly before making changes |
| A logic branch is not permitted to continue | `fail` | Directly expresses the stop decision |

Do not use `fail` to wrap every natural module error. If a package installation task already provides a useful error message, wrapping it in a generic `fail` task removes context. Check preconditions that the playbook can know upfront and let specialized modules report runtime operational failures.

## 4. Validating required variables and valid values

Suppose a web service deployment role has input variables:

~~~yaml
app_name: catalog-api
app_port: 8080
app_user: catalog
app_root: /opt/catalog-api
app_environment: staging
~~~

You can validate them before invoking state-changing tasks:

~~~yaml
- name: Validate required variables and basic data types
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_name is string
      - app_name | length > 0
      - app_port is defined
      - app_port is number
      - app_port >= 1
      - app_port <= 65535
      - app_user is defined
      - app_user is string
      - app_root is defined
      - app_root is string
      - app_root.startswith('/')
      - app_environment in ['dev', 'staging', 'prod']
    fail_msg: >-
      Invalid application parameters. Check name, data types,
      port, account, absolute path, and environment.
~~~

`app_port: 8080` is a number; `app_port: "8080"` is a string. When the contract expects a number, pass the correct type at the source and avoid silent coercion.

You can split into two steps for clearer messages:

~~~yaml
- name: Check variables are declared
  ansible.builtin.assert:
    that:
      - app_name is defined
      - app_port is defined
      - app_root is defined
      - app_environment is defined
    fail_msg: "Missing one or more required application variables"

- name: Check values after variables exist
  ansible.builtin.assert:
    that:
      - app_name is string
      - app_name | length > 0
      - app_port is number
      - app_port >= 1
      - app_port <= 65535
      - app_root is string
      - app_root.startswith('/')
      - app_environment in ['dev', 'staging', 'prod']
    fail_msg: "Variables are declared but value or type is invalid"
~~~

Splitting into two tasks avoids referencing an undeclared variable inside its value check expression. This improves readability when a playbook takes many parameters.

## 5. Validating lists, dictionaries, and nested structures

When a role accepts a list of backends, checking only that the variable exists is insufficient. You must verify it is a list and that each element matches the structure expected by templates or tasks.

~~~yaml
backends:
  - name: api-01
    host: 10.20.1.11
    port: 8080
    enabled: true
  - name: api-02
    host: 10.20.1.12
    port: 8081
    enabled: true
~~~

Overall check:

~~~yaml
- name: Verify backend list
  ansible.builtin.assert:
    that:
      - backends is defined
      - backends is sequence
      - backends is not string
      - backends | length > 0
    fail_msg: "backends must be a non-empty list"
~~~

Then validate each element:

~~~yaml
- name: Verify fields of each backend
  ansible.builtin.assert:
    that:
      - item is mapping
      - item.name is defined
      - item.host is defined
      - item.port is defined
      - item.enabled is defined
      - item.port is number
      - item.port >= 1
      - item.port <= 65535
      - item.enabled is boolean
    fail_msg: "Backend {{ item.name | default('unnamed') }} has invalid data"
  loop: "{{ backends }}"
~~~

Each element check runs individually. Messages can include the loop index or backend name to pinpoint the invalid entry.

If structures are deeply nested or have varied types, putting all logic in one `assert` expression becomes hard to read. Consider external JSON Schema validation steps, dedicated validation modules, or splitting checks by field group. `assert` fits moderate configuration contracts, not a general-purpose schema validation engine.

## 6. Checking OS and version before selecting modules

A package-management playbook might support Debian/Ubuntu and RHEL, where each family uses different package managers and repositories. Gather facts before accessing those variables:

~~~yaml
---
- name: Check platform
  hosts: managed
  gather_facts: true
  tasks:
    - name: Confirm supported OS family
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in ['Debian', 'RedHat']
        fail_msg: >-
          Host {{ inventory_hostname }} has OS family
          {{ ansible_facts['os_family'] | default('unknown') }}
          outside supported scope.
~~~

If only specific releases are supported, check both distribution and major version. Do not rely solely on `os_family` if modules or repositories only work with particular releases.

~~~yaml
- name: Confirm distribution and version
  ansible.builtin.assert:
    that:
      - ansible_facts['distribution'] in ['Ubuntu', 'Debian']
      - ansible_facts['distribution_major_version'] | int >= 22
    fail_msg: >-
      Host {{ inventory_hostname }} is not in the tested
      operating system matrix.
  when: ansible_facts['os_family'] == 'Debian'
~~~

This snippet illustrates a policy for a hypothetical project; replace version thresholds with your actual support matrix. Debian and Ubuntu have different release cycles, so do not assume the same major version threshold means the same thing across both distros.

When supporting multiple platforms, use group vars or role variables to define supported distro/release lists, then assert before installing packages or writing files.

## 7. Checking accounts, directories, and permissions before making changes

Tasks creating configuration files or deploying releases often depend on users, groups, and target directories. You can validate paths before writing:

~~~yaml
- name: Guard deployment path
  ansible.builtin.assert:
    that:
      - app_root is defined
      - app_root is string
      - app_root.startswith('/')
      - app_root not in ['/', '/etc', '/usr', '/var']
    fail_msg: "app_root must be a dedicated application directory, not a system directory"
~~~

Check existing path and object type:

~~~yaml
- name: Inspect existing deployment directory
  ansible.builtin.stat:
    path: "{{ app_root }}"
  register: app_root_stat

- name: Stop if path exists but is not a directory
  ansible.builtin.fail:
    msg: "Path {{ app_root }} already exists but is not a directory"
  when:
    - app_root_stat.stat.exists
    - not app_root_stat.stat.isdir
~~~

`stat` only observes state; `fail` halts if the result violates the condition. If the directory does not exist yet, the playbook can create it using `ansible.builtin.file` once other preconditions pass.

For users/groups, check with `ansible.builtin.getent` or explicitly manage them using `ansible.builtin.user` and `ansible.builtin.group`. Never assume the `owner` parameter in the `file` module automatically creates the account.

## 8. Checking dependent services and ports before configuring

Applications may require databases or background services to be running before deployment. A common pattern is gathering service facts and asserting:

~~~yaml
- name: Gather service state
  ansible.builtin.service_facts:

- name: Require PostgreSQL to be active
  ansible.builtin.assert:
    that:
      - "'postgresql.service' in ansible_facts['services']"
      - ansible_facts['services']['postgresql.service']['state'] == 'running'
    fail_msg: >-
      PostgreSQL is not running on {{ inventory_hostname }}.
      Check the service before deploying the application.
~~~

Service names and data structures must match the distro. Some systems include version numbers in unit names. If unsure of the unit name, inspect `ansible_facts['services']` in a test environment before writing strict conditions.

Another type of check verifies connectivity to dependencies. For example, using `ansible.builtin.wait_for` for a TCP port:

~~~yaml
- name: Wait for PostgreSQL readiness on target machine
  ansible.builtin.wait_for:
    host: 127.0.0.1
    port: 5432
    state: started
    timeout: 30
~~~

`wait_for` verifies connectivity from the perspective of the host running the task. If the database resides on another machine, set `host` to an address reachable from the current host. An open port does not prove database credentials can log in or the application schema is ready; add application-level checks if those conditions matter.

## 9. Combining assert/fail with block, rescue, and always

Ansible supports `block`, `rescue`, and `always` to group tasks and handle failures:

~~~yaml
- name: Deploy application configuration
  block:
    - name: Validate input parameters
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_port is defined
          - app_port | int >= 1
          - app_port | int <= 65535
        fail_msg: "Invalid application details"

    - name: Create deployment directory
      ansible.builtin.file:
        path: "{{ app_root }}"
        state: directory
        mode: '0750'
      become: true

  rescue:
    - name: Log error details
      ansible.builtin.debug:
        msg: "Deployment block failed on {{ inventory_hostname }}"

  always:
    - name: Record block completion
      ansible.builtin.debug:
        msg: "Finished processing block on {{ inventory_hostname }}"
~~~

Understand the exact semantics:

- `block` groups tasks executed sequentially.
- `rescue` runs when a task in the block fails under Ansible's error-handling conditions.
- `always` runs after the block, even when a standard handled failure occurs.
- If `rescue` succeeds, Ansible can treat the error as handled and continue the play; this affects overall status and must be designed intentionally.

**Do not use rescue simply to print a message and continue by default as if successful.** If recovery fails or safety conditions are not met, end the handling branch with `fail` after required logging. Also, do not put data-deletion tasks into `always` if deletion is not always safe.

A clearer recovery pattern preserves the old config, attempts to deploy the new config, and if that fails, restores the old version and re-verifies. Backup/rollback strategies must be designed around the application; `rescue` does not automatically create transactions or undo prior changes.

## 10. Checking conditions without leaking secrets

`assert` often needs to describe conditions, yet sensitive values must never be placed in failure messages. For instance, do not print a token or password to prove a variable was declared.

~~~yaml
- name: Require API token to exist
  ansible.builtin.assert:
    that:
      - api_token is defined
      - api_token | length > 0
    fail_msg: "Missing API token required for deployment step"
    quiet: true
  no_log: true
~~~

`no_log: true` helps limit writing task data to Ansible output/logs. Depending on the situation, hiding the entire task can make diagnostics harder; `fail_msg` should name the missing configuration key without printing the secret value.

Manage secrets through Ansible Vault or a suitable secret management system. `assert` only evaluates conditions; it does not encrypt variables or replace access controls.

## 11. Preflight checks before broad changes

A safe workflow may include:

~~~bash
# Inspect inventory and host groups
ansible-inventory -i inventory.yml --graph

# Check playbook syntax
ansible-playbook -i inventory.yml site.yml --syntax-check

# Check selected hosts
ansible-playbook -i inventory.yml site.yml --list-hosts

# Predict changes on one representative host
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

Preflight checks using `assert` can still run in check mode. However, if a condition depends on the result of a previous task that did not actually execute in check mode, check data may be missing or fail to reflect actual state. Do not treat `--check` as a complete sandbox simulating every module and branch.

For multi-host playbooks, verify individually:
- Host scope in each play.
- Required variables and input data types.
- Supported OS and release versions.
- Paths, accounts, permissions, and dependent services.
- Which tasks modify the system and how to recover if they fail.

## 12. Common mistakes when writing preconditions

| Symptom | Cause | Resolution |
|---|---|---|
| Assert fails with undefined variable | Referenced variable before checking it exists | Split `is defined` check and value check into separate tasks |
| String port `"8080"` accepted unexpectedly | Casting via `int` loses input type info | Validate type/format at source before use |
| Unsupported OS host still runs other tasks | Only skipped one task rather than stopping play | Use `assert`/`fail` early before config blocks |
| `fail` always reports error | Missing `when` or condition always true | Check branch logic and condition variables |
| Service facts missing expected unit | Service name differs across distros or facts missing | Inspect `service_facts` and normalize names per platform |
| Assert passes but application still fails | Checks did not cover actual dependencies | Add application-level health checks |
| Rescue prints error then play continues | Successful rescue marks error as handled | Continue only if recovery truly succeeded; otherwise re-fail |
| Assert leaks secrets to logs | Message includes sensitive values | Report only variable name/status; use Vault and `no_log` |
| Check mode reports missing data from prior task | Prior task only simulated changes | Test in staging or isolate verification steps |

## 13. Hands-on exercise: failing early before deployment

This exercise runs on localhost without modifying the system. Create `preflight.yml`:

~~~yaml
---
- name: Check pre-deployment conditions
  hosts: localhost
  connection: local
  gather_facts: true

  vars:
    app_name: catalog-api
    app_port: 8080
    app_environment: staging
    supported_os_families:
      - Debian
      - RedHat

  tasks:
    - name: Verify platform
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] in supported_os_families
        fail_msg: "This OS family is outside the exercise scope"

    - name: Verify application name and port
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_name is string
          - app_name | length > 0
          - app_port is number
          - app_port >= 1
          - app_port <= 65535
          - app_environment in ['dev', 'staging', 'prod']
        fail_msg: "Invalid application name, port, or environment"

    - name: Block production environment in local lesson
      ansible.builtin.fail:
        msg: "Exercise does not permit production deployment"
      when: app_environment == 'prod'

    - name: Confirm all preconditions passed
      ansible.builtin.debug:
        msg: "{{ app_name }} passed preflight on {{ inventory_hostname }}"
~~~

Run:

~~~bash
ansible-playbook -i 'localhost,' -c local preflight.yml --syntax-check
ansible-playbook -i 'localhost,' -c local preflight.yml
~~~

After a successful run, test one by one:
1. Change `app_port` to `0`; `assert` must halt before the debug task.
2. Change `app_name` to an empty string; inspect the message.
3. Change `app_environment` to `prod`; conditional `fail` must stop the play.
4. Change `app_environment` to `staging`; play continues if other conditions are valid.
5. Change the supported OS family list to observe platform enforcement.

This is a learning example; when moving to managed hosts, replace `localhost` with real inventory groups and add checks based on facts, permissions, and application dependencies.

## 14. Extended exercise: checking directory before writing configuration

Suppose a deployment task needs to write into `/opt/catalog-api`. Before calling `template`, verify that the path variable is valid and does not collide with an existing regular file:

~~~yaml
- name: Check path and prepare application
  hosts: app
  become: true
  gather_facts: true
  vars:
    app_root: /opt/catalog-api

  tasks:
    - name: Check path lies within approved application area
      ansible.builtin.assert:
        that:
          - app_root is string
          - app_root.startswith('/opt/')
          - app_root != '/opt'
        fail_msg: "Application path is outside approved area"

    - name: Inspect current path
      ansible.builtin.stat:
        path: "{{ app_root }}"
      register: app_root_stat

    - name: Stop if path is currently a file
      ansible.builtin.fail:
        msg: "{{ app_root }} is a file, cannot be used as deployment directory"
      when:
        - app_root_stat.stat.exists
        - not app_root_stat.stat.isdir

    - name: Create directory after preflight passes
      ansible.builtin.file:
        path: "{{ app_root }}"
        state: directory
        owner: catalog
        group: catalog
        mode: '0750'
~~~

This example establishes a clear order: validate variable, observe filesystem, fail on conflicting state, and only then create the directory. If the `catalog` account does not exist yet or sudo permissions are insufficient, the directory creation task can still fail; that is another operational precondition to manage.

`assert` and `fail` do not automatically make a playbook safe. They turn implicit assumptions into explicit checks that Ansible can evaluate. Placing these checks before state-modifying tasks helps operators catch misconfigurations earlier, receive clearer messages, and avoid proceeding on hosts that fail preconditions.
