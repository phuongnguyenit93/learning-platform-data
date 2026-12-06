# Distinguishing Modules, Action Plugins, Lookups, Filters, and Callbacks

> **Chapter:** Extending Ansible  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible across inventory, connections, playbooks, modules, and Jinja2 variables; organizing roles and collections, protecting secrets with Vault, checking changes before execution, and operating multiple hosts consistently.

## 1. Why distinguish Ansible's extension points?

A DevOps team might face five seemingly similar requests:

1. **Inspect a file's metadata on a Linux host** and return structured state.
2. **Prepare or adjust parameters on the controller** before invoking a remote operation.
3. **Fetch a value from a CI environment or external data store** to supply to a playbook.
4. **Normalize strings or variable sets** when rendering a Jinja2 template.
5. **Write Job statistics at the end of a run** to stdout or an observability system.

If you implement all of these using `ansible.builtin.shell` or a single Python plugin, the code becomes hard to reuse, hard to test, and prone to writing sensitive data in the wrong places. Ansible has multiple *extension points* because each participates in **a different stage** of execution.

This lesson focuses on five types:

- **Module:** executes a unit of Ansible task work, typically on the managed node or wherever the task is delegated.
- **Action plugin:** runs on the controller to coordinate and prepare an action, optionally invoking a corresponding module on the target host.
- **Lookup plugin:** retrieves data from external sources during expression/template evaluation on the controller.
- **Filter plugin:** transforms data inside Jinja2 expressions, typically as a pure function running on the controller.
- **Callback plugin:** receives Ansible execution events to format output, generate statistics, or forward events to authorized systems.

### Learning objectives

After this lesson, you will be able to:

- Choose the right module/plugin for a requirement instead of relying on shell or unnecessary custom code.
- Explain **where they run**, **when they run**, **how they are called**, and **what output types** the five components produce.
- Distinguish between a module and an action plugin even when they collaborate behind the **same task FQCN**.
- Use `lookup()` / `query()` and Jinja2 filters in the appropriate context.
- Know how to organize code into `plugins/modules`, `plugins/action`, `plugins/lookup`, `plugins/filter`, and `plugins/callback` inside a collection.
- Build a read-only module, a supporting action plugin, a string-transforming filter, and a summary-aggregating callback.
- Verify `changed`, check mode, idempotence, plugin loading, and data safety before deploying across multiple hosts.
- Understand how plugins interact with inventory, execution environments (EEs), Vault, AWX/Controller, and CI pipelines.

## 2. Comparison table of the five plugin types

| Criterion | Module | Action plugin | Lookup plugin | Filter plugin | Callback plugin |
|---|---|---|---|---|---|
| **Role** | Executes a task with standard inputs/outputs | Orchestrates controller-side logic before/after a module | Fetches data from files, environment, APIs, or other sources | Transforms Jinja2 values | Handles events, statistics, and output |
| **Where does it usually run?** | Managed node; can be localhost or delegated target | Controller / EE | Controller / EE | Controller / EE during templating | Controller / EE |
| **When does it run?** | When the task executes | When a task invoking the corresponding module runs | When a `lookup`/`query` expression is evaluated | When a Jinja2 expression using the filter is evaluated | When events fire during the Job lifecycle |
| **Common invocation** | `ansible.builtin.file: ...` | Automatically paired with its corresponding module | `lookup('ansible.builtin.env', 'HOME')` | `value | lower` | Enabled in callback configuration |
| **Output** | Result dictionary: `changed`, `failed`, and custom fields | Usually returns a task result, possibly from a module | Value/list for templates | Transformed value | Side effect: stdout/events/metrics |
| **Manages desired state?** | Usually yes, for configuration modules | Indirectly, depending on the invoked module | Should not | Should not | No |
| **Collection directory** | `plugins/modules/` | `plugins/action/` | `plugins/lookup/` | `plugins/filter/` | `plugins/callback/` |
| **Example** | `ansible.builtin.stat` | Action paired with `ansible.builtin.template` | `ansible.builtin.fileglob` | `ansible.builtin.regex_replace` | `ansible.builtin.default` |

**Terminology note:** most modules execute code on the target machine, but some tasks are handled specially on the controller, and any module can run on `localhost` or via `delegate_to`. Therefore, stating "every module always runs remotely" is **false**. Conversely, lookups/filters/callbacks generally belong to **controller-side orchestration** and do not open SSH sessions to a managed node simply because a playbook is currently processing that host.

### 2.1. Simplified lifecycle diagram

~~~mermaid
flowchart TD
    S["Ansible controller reads inventory, vars, playbook"] --> T["Evaluates Jinja2 expressions"]
    T --> L["Lookup: fetches external data"]
    T --> F["Filter: transforms data"]
    L --> ACT["Action plugin on controller"]
    F --> ACT
    ACT --> MOD["Module runs on managed node\nor delegated target"]
    MOD --> R["Task result: changed / failed / data"]
    R --> ACT
    ACT --> C["Callback processes events and stats"]
    C --> OUT["Terminal / AWX Job Events / logs"]
~~~

This diagram illustrates a typical task; not every task invokes a lookup or filter, not every action invokes a remote module, and Ansible executes additional lifecycle mechanisms such as handlers, strategies, blocks, and retries.

### 2.2. Quick plugin selection questions

- **Want to change or inspect resource state?** Use an existing module first; if none fits, consider a custom module.
- **Want to prepare data, copy/render files, or coordinate steps around a module call?** Look at an action plugin.
- **Want to read values from an external source during templating?** Use a lookup.
- **Want to normalize or compute over existing data?** Use a filter.
- **Want to observe Job outcomes without interfering with tasks?** Use a callback.

Many real-world requirements **do not need custom plugins**: `ansible.builtin.stat`, `ansible.builtin.template`, `ansible.builtin.env`, built-in filters, and the default stdout callback are often sufficient.

## 3. Module: execution unit and state contract

A module accepts arguments, performs its designed function, and returns a **structured result**. Configuration modules should aim to be **idempotent**: if the state already matches, make no further changes.

Example checking an existing file:

~~~yaml
- name: Read config file metadata on target host
  ansible.builtin.stat:
    path: /etc/ssh/sshd_config
    get_checksum: false
  register: sshd_config_stat

- name: Confirm file exists
  ansible.builtin.assert:
    that:
      - sshd_config_stat.stat.exists
      - sshd_config_stat.stat.isreg
~~~

Here:

- `stat` is a **module** retrieving file metadata on the **managed node**.
- `register` is a **task mechanism**, not a lookup plugin.
- `assert` is a module/action that verifies conditions.
- The `stat` task does not alter the file; `changed` is normally `false`.

### 3.1. Where a module runs depends on task/connection

~~~yaml
- name: Read metadata on target Linux hosts
  hosts: app_servers
  tasks:
    - name: Read file on current host
      ansible.builtin.stat:
        path: /etc/ssh/sshd_config
      register: remote_stat

    - name: Read file on controller instead of managed node
      ansible.builtin.stat:
        path: /etc/ansible/ansible.cfg
      delegate_to: localhost
      register: controller_stat
~~~

In the second task, `delegate_to: localhost` causes the operation to run against the **localhost of the controller or EE container**, per connection settings. Do not assume `/etc/ansible/ansible.cfg` on the controller matches files on the managed node.

Similarly, cloud modules like `amazon.aws.ec2_instance_info` are typically used with `hosts: localhost` / `connection: local` and require Python SDKs on the controller, whereas Linux configuration modules usually require Python on the managed node.

### 3.2. Module output contract

When writing a custom module:

- Use `argument_spec` to declare inputs, types, required flags, defaults, and constraints.
- Return `changed: true` **only when state actually changed**, or when predicting a change in check mode per the module's contract.
- Use `fail_json` for explainable errors and `exit_json` on completion.
- Respect `check_mode` for modules capable of simulation; support `diff` where appropriate.
- Never output passwords, access keys, private keys, or full sensitive responses.
- Include idempotence tests: the first convergence run may report changed; subsequent runs in the same state must remain stable.
- Document the interface, result keys, and examples.

**Do not fix idempotence bugs by forcing `changed_when: false` on every task.** That only masks the reporting—it does not stop the system from being overwritten on every run.

### 3.3. Read-only custom module example

Suppose an internal collection has the FQCN `acme.platform.marker_info` to retrieve path metadata without reading file contents.

~~~python
# plugins/modules/marker_info.py
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: marker_info
short_description: Read file metadata without changing it
options:
  path:
    description: Path to inspect on the selected node
    type: path
    required: true
'''

EXAMPLES = r'''
- name: Inspect a marker
  acme.platform.marker_info:
    path: /etc/ssh/sshd_config
'''

RETURN = r'''
exists:
  description: Whether a file-system entry exists
  type: bool
  returned: always
is_regular:
  description: Whether the entry is a regular file
  type: bool
  returned: always
size:
  description: Size in bytes, or null if absent
  type: int
  returned: always
'''

import os
import stat
from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec={
            "path": {"type": "path", "required": True},
        },
        supports_check_mode=True,
    )
    path = module.params["path"]
    try:
        details = os.stat(path)
    except FileNotFoundError:
        module.exit_json(
            changed=False, exists=False, is_regular=False, size=None
        )
    except OSError as exc:
        module.fail_json(
            msg="Cannot inspect path: {0}".format(exc.strerror)
        )

    module.exit_json(
        changed=False,
        exists=True,
        is_regular=stat.S_ISREG(details.st_mode),
        size=details.st_size,
    )


if __name__ == "__main__":
    main()
~~~

The code above is a **self-contained example for learning module interfaces**, assuming targets run a Python 3 version compatible with the Ansible release. `os.stat` executes wherever the module runs (typically the target machine) under the Ansible/become user's permissions. It **does not read file contents**; however, metadata like path and size can still be classified internally.

To become a production-ready plugin, it needs integration/unit tests, edge-case handling (symlinks, permissions, vanishing files), behavior documentation, and testing across supported operating systems.

### 3.4. Use existing modules before writing new ones

If the requirement is simply reading file metadata, `ansible.builtin.stat` already covers it; the custom `marker_info` here mainly illustrates the mechanism. In real projects, **avoid duplicating standard module functionality**. Only create a custom module when there are specific business rules, APIs, or resource types that existing modules do not cover.

## 4. Action plugin: controller-side processing and module coordination

**Action plugins run on the controller/EE**, usually to handle preconditions, normalize arguments, render templates, transfer data, or invoke a module on the target. For most modules without a dedicated action plugin, Ansible uses the standard action plugin (`normal`) to coordinate module execution.

A familiar example is `ansible.builtin.template`: Jinja2 rendering happens on the controller, and the content is then transferred to the managed node through the underlying module/copy mechanism. Thus, "module" and "action" **are not necessarily two separate YAML lines you write**.

~~~yaml
- name: Render application configuration from Jinja2
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    owner: root
    group: root
    mode: "0644"
~~~

Playbook authors call **one FQCN**. If a matching action plugin exists, Ansible selects it automatically when running the task. Regular users do not need to declare another task calling the action plugin by a different name.

### 4.1. A module and action can share the same name

Inside a custom collection:

~~~text
ansible_collections/
└── acme/
    └── platform/
        └── plugins/
            ├── modules/
            │   └── marker_info.py
            └── action/
                └── marker_info.py
~~~

The shared basename `marker_info.py` pairs **one module** with a **corresponding action plugin**. When a task calls `acme.platform.marker_info`, Ansible selects the action plugin to prepare the task, which can then invoke the module via `_execute_module`.

### 4.2. Action plugin skeleton

~~~python
# plugins/action/marker_info.py
from ansible.plugins.action import ActionBase


class ActionModule(ActionBase):
    def run(self, tmp=None, task_vars=None):
        task_vars = task_vars or {}
        result = super().run(tmp, task_vars)
        args = dict(self._task.args)

        # Validate argument on the controller before running the module.
        if not args.get("path"):
            result.update(
                failed=True,
                msg="The 'path' argument is required",
            )
            return result

        # Only prepare/coordinate on the controller; file metadata
        # on the target is handled by the module itself.
        module_result = self._execute_module(
            module_name="acme.platform.marker_info",
            module_args=args,
            task_vars=task_vars,
            tmp=tmp,
        )
        result.update(module_result)
        return result
~~~

In this example:

1. `ActionModule` inherits from `ActionBase`, gaining access to task context on the controller.
2. The action validates the `path` argument and fails early if missing.
3. `_execute_module` triggers the **corresponding module** over the task's connection on the selected target.
4. The module returns `exists`, `is_regular`, `size`, and `changed: false`; the action returns the result so Ansible passes it to callbacks.

**Note:** this snippet is not meant to replace `AnsibleModule.argument_spec` validation on the target; both layers can validate appropriately. For simple logic like `path required`, **writing a custom action plugin is unnecessary in production**—it serves here to clarify the boundary.

### 4.3. What not to put in an action

- Do not directly modify the remote filesystem via Python on the controller when the intent is changing files on a managed node.
- Do not read `/etc/...` on the controller assuming it is the target's file.
- Do not print tokens/credentials in logs for "debugging"; actions can see sensitive task arguments.
- Do not assume an action automatically supports check mode or idempotence just because it invokes a module.
- Do not use an action plugin for simple Jinja2 transformation formulas; choose a filter.

Action plugins can manage file transfers or complex controller logic, but must respect Ansible's context, connection, and check mode. Test against both the real execution environment and the actual connection plugin in use.

## 5. Lookup plugin: fetching external data during templating

A **lookup** is the extension point for **querying data on the controller when an expression is evaluated**: files in the project, environment variables, key/value stores, secret managers, or plugin-supported API sources.

Example using a built-in lookup:

~~~yaml
- name: Example reading local controller configuration
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_env: "{{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}"

  tasks:
    - name: Display non-sensitive environment variable
      ansible.builtin.debug:
        msg: "Environment: {{ app_env }}"
~~~

`APP_ENV` is read from the **controller/EE process environment**, not the remote host's environment variables. In AWX, the environment inside the execution environment may differ from a laptop; do not rely on `lookup('env', 'HOME')` to find a managed node's home directory.

**Security:** never print lookup values if they are tokens or passwords. For secrets, use vendor-supported lookups, least-privilege permissions, cache policies, and `no_log` on tasks consuming secrets. Do not assume lookups automatically mask values.

### 5.1. `lookup()` differs from `query()`

`lookup()` typically returns a string in simple cases. When a lookup yields multiple items, `lookup` may join values by default; `query()` is designed to **always return a list**, making it convenient for `loop`.

~~~yaml
- name: List files on controller via lookup
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Display discovered config filenames
      ansible.builtin.debug:
        msg: "File: {{ item }}"
      loop: "{{ query('ansible.builtin.fileglob', 'files/*.conf') }}"
~~~

Here, `fileglob` searches files **in the controller/project search path**, not globbing on the managed node. To find files on a remote host, use an appropriate module such as `ansible.builtin.find` instead of the `fileglob` lookup.

An equivalent option returning a list is:

~~~yaml
loop: "{{ lookup('ansible.builtin.fileglob', 'files/*.conf', wantlist=True) }}"
~~~

There is no need to use legacy `with_...` loops when `loop` + `query` expresses the intent more clearly.

### 5.2. Lookups and filters can be combined

~~~yaml
vars:
  raw_environment: "{{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}"
  normalized_environment: "{{ raw_environment | lower | trim }}"
~~~

The lookup **fetches data** from an external source; the `lower` and `trim` filters **transform the retrieved value**. Both evaluate on the controller and can appear in the same expression.

### 5.3. Common limits and pitfalls with lookups

- Lookups can run **when a variable or template is evaluated**, not necessarily when the YAML file is parsed.
- Lookups return lists or strings per their individual contract; prefer `query` when feeding `loop`.
- If a lookup calls an API or secret manager, each evaluation may trigger requests/costs; consider caching, retries, rate limits, and evaluation timing.
- External data may be untrusted; never evaluate arbitrary lookup strings as templates. Ansible has mechanisms for handling unsafe lookup values and related options.
- If a lookup requires authentication, credentials must exist on the **controller/EE**, as they are not automatically available from the managed node.

A custom lookup normally lives in `plugins/lookup/<name>.py` and inherits from `LookupBase`. Before writing one, look for existing plugins in `ansible.builtin` or trusted collections.

## 6. Filter plugin: transforming Jinja2 values without managing hosts

A **filter** takes a value, applies a transformation, and returns another value within a Jinja2 expression. In a clean design, the more **pure** a filter is, the easier it is to test: identical inputs produce identical outputs, with no file creation or state-changing API calls.

Example using built-in filters:

~~~yaml
vars:
  app_name: "  Payment_API  "
  app_slug: "{{ app_name | trim | lower | regex_replace('[^a-z0-9]+', '-') }}"
~~~

The expected `app_slug` result is `payment-api`. You do not need a custom module to process a string inside `vars` or `template`.

### 6.1. Building a custom filter with business rules

Suppose an organization wants to normalize environment names, allowing only `lab`, `dev`, `staging`, and `prod`. A custom filter can enforce a strict allowlist:

~~~python
# plugins/filter/environments.py
from ansible.errors import AnsibleFilterError


def normalize_environment(value):
    if not isinstance(value, str):
        raise AnsibleFilterError(
            "Environment must be a string"
        )

    aliases = {
        "lab": "lab",
        "dev": "development",
        "development": "development",
        "stage": "staging",
        "staging": "staging",
        "prod": "production",
        "production": "production",
    }
    key = value.strip().lower()
    if key not in aliases:
        raise AnsibleFilterError(
            "Environment value is not permitted"
        )
    return aliases[key]


class FilterModule:
    def filters(self):
        return {
            "normalize_environment": normalize_environment,
        }
~~~

Declared inside the `acme.platform` collection, used via filter FQCN:

~~~yaml
- name: Normalize input per team contract
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    requested_environment: dev
    normalized_environment: >-
      {{ requested_environment | acme.platform.normalize_environment }}

  tasks:
    - name: Verify filter result
      ansible.builtin.assert:
        that:
          - normalized_environment == 'development'
~~~

**Advantage:** when an operator enters `PROD`, the filter returns `production`; when they enter `pord`, the filter fails early instead of silently picking an undefined environment. For real deployment controls, you still need **RBAC and inventory/IAM checks**; a filter validates strings, it does not grant authorization.

### 6.2. How filters differ from lookups and actions

| Requirement | Use | Reason |
|---|---|---|
| Read `APP_ENV` from controller environment | `env` lookup | Queries external source |
| Convert `" Dev "` to `"development"` | Filter | Transforms existing value |
| Read local file list from project directory | `fileglob` lookup | Controller filesystem source |
| Inspect file metadata **on a remote host** | `stat` module | Needs module running on host |
| Render template and push to remote host | `template` action + module | Controller orchestration and state modification |
| Write Job summary to observability system | Callback | Captures Job events |

A filter **should never** SSH to a target host or write files on the controller. When side effects are needed, use a task/module and explicitly express idempotence, check mode, permissions, and logging.

### 6.3. Testing a filter in isolation

In a project with the proper Ansible and collection versions, an `assert` playbook can validate multiple values:

~~~yaml
- name: Test filter with mock data
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Must properly normalize valid aliases
      ansible.builtin.assert:
        that:
          - "' dev ' | acme.platform.normalize_environment == 'development'"
          - "'PROD' | acme.platform.normalize_environment == 'production'"
          - "'lab' | acme.platform.normalize_environment == 'lab'"
~~~

This snippet illustrates test structure and does not replace Python unit tests and invalid-input cases. When distributing a filter to multiple teams, also test `None`, numbers, whitespace, disallowed keys, and compatibility across Ansible/Jinja2 versions.

## 7. Callback plugin: observing events without altering tasks

Callback plugins receive notifications from Ansible when plays start/finish, tasks succeed/fail, hosts become unreachable, and summary stats are compiled. Callbacks can:

- Format `ansible-playbook` stdout.
- Aggregate recaps, timings, or host counts.
- Send notifications/metrics to an authorized monitoring system.
- Record Job events for diagnostics and auditing.

Unlike modules, callbacks **are not invoked as separate tasks in a playbook**. They are enabled on the controller/EE and react to **events** in the execution lifecycle.

### 7.1. Three common callback types

| Type | Function | Notes |
|---|---|---|
| **stdout** | Formats primary console output | Only one primary stdout callback may be active at a time |
| **aggregate** | Adds stats or summaries alongside stdout callback | Avoid printing unclassified task data |
| **notification** | Alerts/sends events to external systems | Requires TLS, authentication, allowlists, and retention controls |

Do not write a callback just to print raw `_result` payloads for every task. Results can contain tokens, rendered secret template contents, HTTP responses, or `register`ed data. Newer Ansible versions add secret masking, but **do not treat that as an absolute security boundary** for custom callbacks.

### 7.2. Custom callback printing safe summaries only

Aggregate callback example in `acme.platform`:

~~~python
# plugins/callback/safe_summary.py
from ansible.plugins.callback import CallbackBase


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "safe_summary"

    def v2_playbook_on_stats(self, stats):
        # Aggregate counters only; do not dump raw results.
        for host in sorted(stats.processed):
            item = stats.summarize(host)
            self._display.display(
                "{0}: ok={1} changed={2} failed={3} unreachable={4}".format(
                    host,
                    item["ok"],
                    item["changed"],
                    item["failures"],
                    item["unreachable"],
                )
            )
~~~

This callback calls no modules and makes no host state changes. It merely observes final results. **Hostnames can also be internal data**, so restrict access to stdout/logs in CI/AWX accordingly.

Enable the callback on the controller (once the collection is installed):

~~~ini
# ansible.cfg
[defaults]
stdout_callback = default
callbacks_enabled = acme.platform.safe_summary
~~~

**Do not confuse** `stdout_callback` with `callbacks_enabled`. The first selects the primary stdout callback; the second enables additional aggregate/notification callbacks. In AWX/Automation Controller, the job runner manages its own event callbacks/formatting; check controller policies before altering callbacks so you do not break Job Event collection.

### 7.3. Callbacks do not replace verification tasks

If a play ends with `failed=0`, the callback reflects only **what Ansible reported**. It does not prove file contents are truly right, services are healthy, or business operations succeeded.

To verify state, use `stat`, `service_facts`, `uri`, `assert`, or independent checks. Callbacks are suited for summarizing results—**never enforce desired state by silently altering hosts from a callback**.

## 8. Placing code in a collection and invoking via FQCN

An internal extension suite should be packaged in a collection rather than copied arbitrarily across playbooks:

~~~text
ansible_collections/
└── acme/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   ├── modules/
        │   │   └── marker_info.py
        │   ├── action/
        │   │   └── marker_info.py
        │   ├── lookup/
        │   │   └── project_setting.py
        │   ├── filter/
        │   │   └── environments.py
        │   ├── callback/
        │   │   └── safe_summary.py
        │   └── module_utils/
        │       └── validation.py
        ├── tests/
        └── README.md
~~~

`project_setting.py` is only a **suggested placement** if the team actually needs a custom lookup; this lesson does not implement that file. `module_utils` holds shared libraries for modules, **not a sixth task type**. Manage APIs and compatibility of shared code carefully if multiple modules depend on it.

### 8.1. FQCN syntax varies by plugin type

| Component | How to reference |
|---|---|
| Module | `acme.platform.marker_info:` in a task |
| Action plugin paired with module | Selected automatically when module `acme.platform.marker_info` is called |
| Lookup | `lookup('acme.platform.project_setting', 'key')` if that plugin exists |
| Filter | `value | acme.platform.normalize_environment` |
| Callback | `callbacks_enabled = acme.platform.safe_summary` |
| Role | `ansible.builtin.include_role: { name: acme.platform.role_name }` if the collection includes that role |

For lookups, **prefer FQCN** so Ansible resolves the exact plugin; playbook-level `collections:` does not eliminate the need to specify FQCNs reliably for collection lookups. For filters, FQCNs also reduce name collisions and make code clearer to read.

### 8.2. Local plugins versus collection plugins

Ansible can also load custom plugins from `library/`, `action_plugins/`, `lookup_plugins/`, `filter_plugins/`, and `callback_plugins/` directories adjacent to playbooks or roles, according to each plugin type's search rules.

This works for small experiments; when sharing across multiple repositories and CI:

- Move into a collection with `galaxy.yml` and clear versioning.
- Verify loader/search paths and avoid name collisions with built-in plugins.
- Use FQCNs in playbooks for source transparency.
- Pin collection versions in `requirements.yml`.
- Package the collection alongside Python/system dependencies in a tested EE.
- Document release notes when changing result fields, option names, or behavior.

## 9. An end-to-end example: lookup → filter → action → module → callback

Suppose the Ansible controller needs to check whether `/etc/ssh/sshd_config` exists on a lab Linux host and print a report at the end of the Job. The environment is chosen via the `APP_ENV` variable inside the EE, and the value is normalized using a filter.

### 9.1. Lab inventory

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab-app-01.example.net:
          ansible_user: automation
~~~

Hostnames and users are examples. SSH credentials must come from an approved source; never place private keys or passwords into YAML. This exercise requires an authorized host for verification.

### 9.2. Combined playbook

~~~yaml
# playbooks/check-marker.yml
---
- name: Inspect Linux host configuration
  hosts: lab_linux
  gather_facts: false

  vars:
    env_from_controller: >-
      {{ lookup('ansible.builtin.env', 'APP_ENV', default='lab') }}
    normalized_env: >-
      {{ env_from_controller | acme.platform.normalize_environment }}

  tasks:
    - name: Enforce running only in lab environment
      ansible.builtin.assert:
        that:
          - normalized_env == 'lab'
        fail_msg: "This check playbook is only allowed to run in lab."

    - name: Read file metadata on managed node
      acme.platform.marker_info:
        path: /etc/ssh/sshd_config
      register: marker_result

    - name: Verify target file exists
      ansible.builtin.assert:
        that:
          - marker_result.exists
          - marker_result.is_regular

    - name: Print check result without file contents
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Environment: {{ normalized_env }}"
          - "File exists: {{ marker_result.exists }}"
~~~

In this single run:

1. **Lookup `ansible.builtin.env`** reads `APP_ENV` from the controller/EE process.
2. **Filter `acme.platform.normalize_environment`** normalizes the environment name against the allowlist.
3. **Action plugin `acme.platform.marker_info`** intercepts the task, validates arguments, and invokes the module.
4. **Module `acme.platform.marker_info`** runs on the Linux target via the connection, reads metadata, and returns the result.
5. **Callback `acme.platform.safe_summary`** receives Job statistics at the end and prints the counters.

The example uses `APP_ENV=lab` for lab checks; if `APP_ENV=prod`, the filter returns `production` and the assertion **blocks the play before reading metadata**. This is only a playbook guardrail, not a substitute for inventory, RBAC, or credential controls.

### 9.3. Scoped verification commands

~~~bash
# Verify collection is installed on controller/EE
ansible-galaxy collection list
ansible-doc -t module acme.platform.marker_info

# Check syntax and targeted hosts first
ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --syntax-check

ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --list-hosts

# Run only when the collection, valid SSH, and APP_ENV=lab are ready.
APP_ENV=lab ansible-playbook \
  -i inventory/hosts.yml playbooks/check-marker.yml \
  --limit lab-app-01.example.net
~~~

Do not treat the above as commands executed within this lesson. If the collection only exists in source form inside a repository, ensure Ansible knows the collection path or install it into the EE; `ansible-galaxy collection list` on a laptop **does not prove** AWX/CI uses the same version.

## 10. Relationship with connections, inventory, and execution environments

When extending Ansible, a common mistake is installing libraries in the **wrong place**.

| Component | Where do dependencies belong? | Example |
|---|---|---|
| Module running on Linux managed node | Remote Python/libraries for that module | `marker_info` needs Python 3 on target host |
| Action plugin | Controller/EE | `ActionBase` and Python libraries used by action |
| Lookup plugin | Controller/EE | Secret manager client SDK and network access from EE |
| Filter plugin | Controller/EE | Python libraries for data transformations |
| Callback plugin | Controller/EE | SDK for sending metrics/notifications if used |
| Dynamic inventory plugin | Controller/EE | Cloud API SDK and read-only inventory IAM |
| WinRM connection | Controller/EE + Windows endpoint | `pywinrm` in EE; WinRM/PowerShell on Windows |

All plugin components reside inside the collection, but **execution environments and access permissions can differ**. For EEs, package the exact Ansible version, collections, and Python/system dependencies, pin versions, and run tests inside the built image before release.

### 10.1. Do not confuse filters with deployment steps

For instance, `{{ app_name | lower }}` runs when Jinja2 evaluates. It does not "deploy" anything to a host. Only when a task like `ansible.builtin.template` or `ansible.builtin.copy` consumes that value can the corresponding module/action modify files on the target.

### 10.2. Do not confuse lookups with cloud module tasks

A secret-manager lookup can read a token from an API on the controller. A cloud module like `amazon.aws.ec2_instance_info` may also call an API on localhost, but it is a **task module** with result/changed/failure semantics and `register` support. Pick the extension point matching the semantics:

- **Need a value for a template or variable:** lookup.
- **Need a task step with clear logging, verification, and result output:** module.
- **Need to transform an existing value:** filter.

## 11. Security: every extension point creates a data path

### 11.1. Security boundaries per component

| Plugin type | Typical risk | Primary defense |
|---|---|---|
| Module | Arguments/results or remote commands containing secrets | Argument spec `no_log`, task `no_log: true`, restrict file/command logs |
| Action plugin | Sees task args and vars on controller | Never debug raw args; process only required data |
| Lookup | Returns credentials from secret stores | Never print lookup results; least-privilege IAM access to source |
| Filter | Transforms secrets into new strings that might leak | Never log sensitive input/output; avoid side effects |
| Callback | Exports raw results and task events externally | Allowlist fields; review plugins, TLS, RBAC, and retention |

Ansible Vault encrypts data at rest. During execution, a lookup can return a secret, a filter can transform it, and a module can receive it. **Vault encryption does not stop callbacks or `debug` from printing decrypted values**.

### 11.2. Protecting modules with sensitive arguments

Example API call task:

~~~yaml
- name: Call API with controller-provided credential
  ansible.builtin.uri:
    url: https://api.example.invalid/v1/status
    headers:
      Authorization: "Bearer {{ api_token }}"
    method: GET
    return_content: false
  delegate_to: localhost
  register: api_result
  no_log: true
~~~

`no_log: true` on a task suppresses standard task result display, but does not erase `register`ed contents. Never add a `debug: var=api_result` task or a custom callback dumping entire results. For `template` tasks containing secrets, consider `diff: false` alongside `no_log`, and set strict ACLs/file modes on the target.

### 11.3. Custom callbacks should not process passwords directly

The simple callback in Section 7 uses only `ok/changed/failed/unreachable` counters. If forwarding events externally:

- Never send raw `task_result._result`.
- Never print unclassified variable values or task arguments.
- Never embed tokens in URL queries, task names, or callback payloads.
- Read the secret masking docs for your **exact ansible-core version**; do not assume masking always catches encoded variants or external logging.
- Enforce TLS and least-privilege credentials, and apply log retention and viewer restrictions.

A callback is not the right place to perform "silent" infrastructure changes after a task succeeds. Such changes must be represented as reviewed tasks/modules with `changed` tracking.

## 12. Testing each plugin type instead of relying only on large playbooks

**Testing is more than "Python imports cleanly."** Each extension type must verify its specific contract.

| Component | Unit test | Integration test | Key traits to verify |
|---|---|---|---|
| Module | Input parsing, `exit_json`/`fail_json` | Run against mock/lab target | `changed`, check mode, permissions, errors |
| Action | Arg validation, `_execute_module` coordination | Run task using FQCN | Correct controller/target split, result handling |
| Lookup | Input and mock source data | Templating with `lookup`/`query` | String/list return, missing data, retries, secrets |
| Filter | Pure function, edge cases, type errors | Jinja2 expression and `assert` | Consistent input/output |
| Callback | Event hooks with mock results | Run playbook and inspect events/summary | No secret leaks, allowlisted fields only, no side effects |

### 12.1. Checking FQCNs and loaders

~~~bash
ansible --version
ansible-galaxy collection list

# Custom or built-in module:
ansible-doc -t module acme.platform.marker_info

# Lookups and callbacks with plugin documentation:
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t callback ansible.builtin.default

# List plugins of a given type
ansible-doc -t lookup -l
ansible-doc -t filter -l
ansible-doc -t callback -l
~~~

**There is no standard `ansible-doc -t action -l` command to list action plugins directly like modules**; paired action behavior is usually documented via the corresponding module's docs. When a plugin is not packaged/installed or lacks documentation metadata, `ansible-doc` may fail to display it even if the source file exists.

### 12.2. Verifying modules and idempotence

The `marker_info` module is read-only: repeated runs with unchanged inputs must return `changed: false`. For modules that **actively configure** resources, verify at least:

1. First application of desired state may report changed.
2. Second run with identical input/state must be stable.
3. When drift occurs, the module corrects it and reports changed.
4. Under `--check`, the module only predicts changes if supported.
5. Permission errors and invalid inputs fail cleanly without leaking secrets.

Molecule is useful for testing role/collection modules in a lab. For actions/filters/lookups/callbacks, add mocked unit tests to avoid hitting live APIs or secret managers.

### 12.3. Verifying callback output

Use a sample callback that only counts `ok/changed/failed/unreachable`, running on localhost or a lab host with mock data. Verify it prints no raw results, `hostvars`, or task arguments.

A valuable security test is generating a **fake token** and scanning stdout, CI logs, and callback sinks. Never use real credentials to test masking mechanisms. `no_log` does not replace protecting fact caches, temporary files, or logs on managed nodes.

## 13. Troubleshooting Ansible extensions layer by layer

| Symptom | Possible cause | Investigation path |
|---|---|---|
| `couldn't resolve module/action` | Wrong FQCN, collection missing from search path | Check `ansible-galaxy collection list` and actual EE |
| Module reports `No module named ...` | Python dependency missing where module runs | Distinguish controller/EE from managed node |
| Action exists but does not run | Action name doesn't match module, wrong loader/path/version | Check basename, FQCN, action plugin path |
| Action fails at `_execute_module` | Wrong module name or invalid module args/connection | Check module FQCN and task vars/connection |
| Lookup reads wrong file | File is on controller when author expected remote | Check controller/project search paths |
| `loop` iterates character by character | Lookup returned string instead of list | Use `query` or `wantlist=True` |
| Filter not found | Collection not installed, wrong plugin path, or wrong filter name | Check FQCN and `FilterModule.filters()` |
| Filter handles `None` poorly | Missing type validation or defaults | Add type checks and test missing cases |
| Callback outputs no summary | Not enabled, not loaded from EE, or misconfigured | Check `callbacks_enabled` and callback type |
| Callback duplicates output | Misused stdout vs aggregate or multiple plugins enabled | Keep one primary stdout callback; review hooks |
| Password appears in logs | Debugged raw args/results or third-party callback | `no_log`, output allowlist, review callbacks/CI |
| Re-run still reports changed | Module/role not idempotent | Inspect task results, compare desired state, run Molecule |
| Works on laptop, fails in AWX | Different EE/collection/runtime/credentials | Compare EE digest, SCM revision, and Job config |

### 13.1. Recommended diagnostic sequence

~~~text
1. Verify FQCN, collection path, and version.
2. Classify: task module, lookup/filter expression, or callback event?
3. Determine if code runs on controller/EE or managed node.
4. Check Python/system SDKs on the actual execution side.
5. Check inputs, permissions, inventory, and expression evaluation timing.
6. Collect minimal output; protect secrets/no_log.
7. Test on localhost/lab/canary; verify changed, results, and callbacks.
8. Add tests to CI and bump collection version only after review.
~~~

Do not rush to write a custom plugin just because a built-in module's parameters seem unclear. Read the FQCN documentation for your exact Ansible version first to confirm whether existing modules already meet the need.

## 14. Practice exercises: choosing the right extension point

**Scenario:** The Platform team is building an internal collection to manage Linux hosts, fetch data from CI, and normalize environment labels. The team wants to know whether each capability should be implemented as a module, action, lookup, filter, or callback.

### Part A — Identify plugin types

For each requirement, pick the appropriate type and explain where it executes:

1. Read the size and existence of `/etc/ssh/sshd_config` on a Linux host.
2. Normalize `" PROD "` to `"production"` when rendering configuration.
3. Read `APP_ENV` from the EE container environment.
4. Validate arguments on the controller before sending a module to the target host.
5. Print a count summary of `failed/unreachable` hosts after a Job.
6. Find the list of `files/*.conf` files inside the repository.
7. Update `/etc/demo-app/app.conf` if it differs from the desired state.
8. Send a notification for an approved deployment: weigh using a dedicated `uri` task vs a callback, and explain the side-effect boundary.

### Part B — Hands-on coding

1. Initialize an `acme.platform` collection skeleton in a test environment with proper plugin directories.
2. Create `marker_info.py` as a module and an action plugin with the same basename. Verify the action invokes the module rather than inspecting controller files directly.
3. Create the `normalize_environment` filter accepting a string, validating against an allowlist, and returning normalized values.
4. Use `lookup('ansible.builtin.env', 'APP_ENV', default='lab')` to read the controller environment.
5. Write the playbook from Section 9 and run `--syntax-check` / `--list-hosts`.
6. Run against a lab Linux host with valid SSH access, verifying output contains no file contents.
7. Add the custom `safe_summary` callback, enable it via `callbacks_enabled`, and inspect the recap.
8. Test invalid filter input `pord` and verify validation failure instead of silently turning it into production.
9. Test omitting `path` on the module and observe structured validation failure.
10. Verify repeated runs of the read-only module stay `changed: false` and leak no secrets.
11. Package the collection into an EE and compare developer vs CI runs using the same version/digest.
12. Add unit/integration tests for the plugins using mock data and callback allowlists.

### Part C — Operational review

- If a lookup retrieves a real token from a secret manager, where do tasks consuming that token need `no_log`?
- If a filter makes network calls on every evaluation, what performance/reproducibility issues arise?
- If a callback sends every `task_result` to chat, what sensitive data could leak?
- If a custom module running on a managed node lacks a Python dependency, do you fix the EE or the node?
- When a module, action, and callback all contain logic, which one should own the `changed` result?
- Why is adding `changed_when: false` not a valid fix for a module that repeatedly overwrites a file?

**Completion criteria:** learners accurately distinguish the five extension points, explain execution locations and timing, use proper FQCNs, implement at least one minimal module+action and filter+callback, verify safe output, and understand collection/EE packaging.

## 15. Summary and official references

**Modules answer "what does the task do to the resource?"; action plugins answer "how does the controller prepare/coordinate that work?"; lookups answer "where does external input data come from?"; filters answer "how is data transformed?"; callbacks answer "how are execution events and results presented/collected?"**

Keeping these boundaries clear makes Ansible automation modular, testable, and safe across fleets. Prefer existing modules and plugins, use exact FQCNs, pin collection versions in execution environments, keep secrets out of output, and test idempotency and check mode prior to release.

**Official documentation for your Ansible version:**

- [Ansible — Introduction to modules](https://docs.ansible.com/projects/ansible/latest/module_plugin_guide/modules_intro.html): modules, execution, and results.
- [Ansible — Action plugins](https://docs.ansible.com/projects/ansible/latest/plugins/action.html): relationship between actions and modules, and how the loader selects actions.
- [Ansible — Lookup plugins](https://docs.ansible.com/projects/ansible/latest/plugins/lookup.html): controller data, `lookup`, `query`, and `wantlist`.
- [Ansible — Filter plugins](https://docs.ansible.com/projects/ansible/latest/plugins/filter.html): filters, invocation, and plugin discovery.
- [Ansible — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html): stdout, aggregate, notification callbacks, and enabling plugins.
- [Ansible — Developing plugins](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_plugins.html): `ActionBase`, `_execute_module`, `FilterModule`, and callback hooks.
- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): argument specs, results, check mode, and tests.
