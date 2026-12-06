# Building Modules with AnsibleModule and Declaring argument_spec

## 1. Why write a custom Ansible module?

Ansible already ships thousands of modules for managing files, packages, services, cloud resources, containers, and Windows hosts. For most infrastructure configuration tasks, **prioritize built-in or proven collection modules** such as `ansible.builtin.file`, `ansible.builtin.template`, or `ansible.builtin.service`. However, an internal product might expose a proprietary API, a network appliance might use a custom protocol, or an application platform might have state concepts not yet supported by existing modules. That is when a **custom module** becomes useful.

A custom module is an execution unit invoked by Ansible from a task. It receives parameters, validates inputs, reads current state, applies changes if needed, and returns a JSON result to the playbook. In Python, the `AnsibleModule` class in `ansible.module_utils.basic` handles the foundational plumbing: argument parsing, type checking, defaults, inter-parameter constraints, check mode, and structured result formatting.

In the **Extending Ansible** chapter, this lesson builds on inventory, connections, playbooks, Jinja2, roles, collections, Vault, and pre-execution change checks. The goal is not to replace core modules, but to learn how to **design a safely reusable module interface** when Ansible lacks a suitable component.

After this lesson, you will be able to:

1. Explain where Python modules execute and how data is passed.
2. Create a module inside `library/` or a collection's `plugins/modules/` directory.
3. Declare `argument_spec` using `type`, `required`, `default`, `choices`, `elements`, `options`, `aliases`, and `no_log`.
4. Use `required_if`, `mutually_exclusive`, `required_one_of`, and related rules to reject conflicting parameters.
5. Write a module with `supports_check_mode=True`, accurate `changed` reporting, `exit_json`/`fail_json`, and zero side effects in check mode.
6. Invoke the module from a playbook, inspect docs via `ansible-doc`, test invalid inputs and idempotency, and package it into a collection.

**Lab scope:** The main example creates or removes a text marker inside a private directory under `/tmp` on Linux/POSIX. This module is strictly for learning Ansible mechanics—**not a production tool** for arbitrary file management or secret storage. For standard file management, use `ansible.builtin.copy` or `file` instead of reinventing them.

## 2. Distinguishing modules, plugins, and execution locations

| Component | Responsibility | Typical execution location |
|---|---|---|
| Playbook/task | Selects module, passes arguments, conditions, and target hosts | Orchestrator on control node |
| **Python module** | Interacts with OS/API and returns structured result | Managed host, or delegated/local host if delegated |
| `AnsibleModule` | Validates options, provides `params`, `check_mode`, `exit_json`, `fail_json` | Inside the module process |
| Action plugin | Coordinates controller-side steps before/after module execution | Control node |
| Lookup/filter plugin | Fetches or transforms data inside Jinja2 expressions | Usually control node |
| Module utilities | Shared helper functions packaged for modules | Same environment where the module executes |

```mermaid
flowchart LR
    P[Playbook + inventory] --> T[Task calls lab_marker]
    T --> C[Ansible control node prepares module and args]
    C --> R[Execution host: managed, delegated, or localhost]
    R --> A[AnsibleModule reads argument_spec]
    A --> V[Validate params and desired state]
    V --> E[Inspect state / mutate if needed]
    E --> J[exit_json or fail_json]
    J --> P
```

Do not confuse a **custom module** with a **Python module imported directly from a playbook**. You invoke a module by name in a YAML task; Ansible discovers it via `library/` or a collection, prepares execution, and parses the JSON output. For POSIX Python modules running remotely, the managed host generally needs a compatible Python interpreter. If the module uses `delegate_to: localhost`, it runs inside the control node or job execution environment. Never assume Python packages installed on your laptop exist on managed hosts.

A module that only **reads state** should return `changed=False`; a module managing desired state must determine when an actual change occurred. Modules must never call `print` to send arbitrary text to stdout, as stdout is Ansible's JSON return channel.

## 3. When to create a module and when not to?

| Need | Preferred solution | Why? |
|---|---|---|
| Generate config file via Jinja2 | `ansible.builtin.template` | Already handles diff, permissions, content, and idempotency |
| Install packages, restart services | OS package/service modules | Provides desired-state semantics |
| Simple API lacking a dedicated module | Often `ansible.builtin.uri` | Far less code for just a few requests |
| Complex internal API with `present/absent` states | **Custom module** | Consistent reuse of validation/state/result handling |
| Only transform data in Jinja2 | Filter plugin | No host execution needed |
| Fetch data from Vault or secret stores at render time | Proven lookup plugin | Runs during variable resolution without modifying hosts |
| Combine controller steps with remote module | Action plugin/role depending on need | Avoids mixing orchestration and execution layers |

**Selection rule:** Check existing modules first, verify docs, idempotence, and support policies. Write new code only when there is a clear functional gap, an active maintainer, and a testing plan. A `shell` script may work as a quick prototype, but if reused across places needing input constraints, check mode, or structured results, a module is usually a better fit.

## 4. Lab project layout and where Ansible looks for modules

```text
ansible-custom-module-lab/
├── library/
│   └── lab_marker.py
├── inventory.yml
└── demo.yml
```

In a typical project, Ansible discovers custom modules in `library/` next to the playbook, or via `ANSIBLE_LIBRARY` / `library` in `ansible.cfg`. For this lesson, we use `library/lab_marker.py`. The task module name in the playbook is **`lab_marker`**.

Example local-only inventory (requiring no external hosts):

```yaml
# inventory.yml
---
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

To share a module across repositories, build a **collection**:

```text
ansible_collections/
└── demo/
    └── platform/
        ├── galaxy.yml
        └── plugins/
            └── modules/
                └── lab_marker.py
```

When packaged in `demo.platform`, the fully qualified name is `demo.platform.lab_marker` (FQCN). Official collection structure and metadata must follow Galaxy tooling workflows; simply moving a file into a directory does not create a valid distributable collection artifact.

## 5. Understanding `argument_spec`: the module's input contract

`argument_spec` is a dictionary mapping **parameter names** to **declaration rules**. Minimal example:

```python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec=dict(
        name=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        value=dict(type='str'),
    ),
    required_if=[('state', 'present', ['value'])],
    supports_check_mode=True,
)
```

Here:

- `name` is a required string; Ansible checks that it was provided.
- `state` is a string accepting only `present` or `absent`; defaults to `present` if omitted.
- `value` is optional at the individual parameter level, but becomes **required when `state=present`** due to `required_if`.
- `supports_check_mode=True` signals that the module guarantees change prediction without modifying state in check mode.

Never set both `required=True` and `default=...` on **the same parameter**: if a default exists, requiring the caller to pass it makes no sense. If a parameter is conditionally required based on state, use `required_if` rather than forcing it unconditionally.

### 5.1. Commonly used attributes

| Attribute | Example | Meaning |
|---|---|---|
| `type` | `'str'`, `'bool'`, `'int'`, `'path'`, `'list'`, `'dict'` | Validates/casts to valid type |
| `required` | `True` | Parameter must be supplied |
| `default` | `'present'` | Fallback value if parameter is omitted |
| `choices` | `['present', 'absent']` | Accepts only listed values |
| `aliases` | `['pkg']` | Alternate names for the parameter, used intentionally |
| `no_log` | `True` | Marks value sensitive so Ansible masks it in output/logs |
| `elements` | `'str'` inside `type='list'` | Validates the type of each list element |
| `options` | Dict of sub-specs | Validates nested dictionary structure |
| `fallback` | `(env_fallback, ['APP_TOKEN'])` | Retrieves value from an appropriate fallback source |

Other `type` values include `float`, `raw`, `json`, or unit types like `bytes` and `bits`; consult documentation for your active `ansible-core` version. Use `raw` only when preserving exact uncast types is necessary, as it bypasses type validation.

**Distinguish validation from security:** `type='path'` treats a value as a filesystem path, but **does not block path traversal or guarantee the path stays inside an allowed directory**. `choices` ensures a value belongs to a set, not that the caller is authorized to manage that resource. For API tokens or passwords, `no_log=True` is critical, yet you still must protect secrets at the source, in transit, and on target hosts.

### 5.2. List types and nested structures

When a module genuinely requires complex input, declare `elements` and `options` for deeper validation:

```python
argument_spec = dict(
    servers=dict(type='list', elements='str', default=[]),
    connection=dict(
        type='dict',
        required=True,
        options=dict(
            host=dict(type='str', required=True),
            port=dict(type='int', default=443),
            verify_tls=dict(type='bool', default=True),
        ),
    ),
)
```

With this spec, Ansible checks that `servers` is a list of strings, `connection.host` is provided, and `connection.port` is an integer. However, `port=70000` still passes **type** validation; the module itself must enforce the **range** `1..65535`. Similarly, a hostname of type `str` does not mean it passed format, DNS, or connectivity checks.

If nested data grows huge, consider splitting interfaces into smaller modules or a clearly scoped module rather than building an overly intricate `argument_spec`. Do not turn a module into an untestable custom configuration language.

### 5.3. Inter-parameter constraints

Constraints at the `AnsibleModule()` level reject invalid combinations **before state processing begins**:

```python
module = AnsibleModule(
    argument_spec=dict(
        token=dict(type='str', no_log=True),
        username=dict(type='str'),
        password=dict(type='str', no_log=True),
        method=dict(type='str', choices=['token', 'basic'], required=True),
    ),
    mutually_exclusive=[('token', 'password')],
    required_if=[
        ('method', 'token', ['token']),
        ('method', 'basic', ['username', 'password'], True),
    ],
    required_together=[('username', 'password')],
    supports_check_mode=True,
)
```

In this example, `username` and `password` must appear together; when `method=basic`, both are required. When `method=token`, `token` is required. `mutually_exclusive` rejects `token` and `password` appearing simultaneously. Note that an input with `method=basic` and `token` without a password fails the required rules; if you want **all extraneous parameters** forbidden per auth method, add business validation. Declarative constraints do not replace full security logic.

Other constraint options:

- `required_one_of=[('token', 'username')]`: at least one listed parameter must be provided.
- Combine `required_one_of` with `mutually_exclusive` on the same group when **exactly one** is required.
- `required_together=[('username', 'password')]`: if one is present, both must be present.
- `required_if=[('state', 'present', ['value'])]`: require `value` only when creating/updating.
- `required_by={'token': ['api_url']}`: when `token` is passed, `api_url` must also be supplied per your Ansible version's spec rules.

These snippets are **declarative interface examples**, not complete API modules. Never set both `required=True` and `default` on one option; avoid keeping endless legacy `aliases` that hurt readability. For secrets, set `no_log: True` on the parameter and add `no_log: true` on the task if responses or context may be sensitive.

## 6. Complete example: the `lab_marker.py` module

The following lab module manages a marker for a validated name inside a private directory `/tmp/ansible-extension-markers`:

- `state=present`: marker exists and contains a single `value` line.
- `state=absent`: marker does not exist.
- If already in the desired state, returns `changed=False`.
- If a difference exists, returns `changed=True`; in check mode **predicts only**, creating or deleting nothing.
- Accepts `name` matching `[A-Za-z][A-Za-z0-9_-]{0,31}`, preventing arbitrary paths from being constructed from input.

**Why this example:** a marker file is easy to observe, needs no real cloud/API, and demonstrates the full `argument_spec → validate → read current → compare desired → check mode → apply → result` lifecycle. Never use this marker to store passwords, SSH keys, or confidential data; for real file configuration, use `ansible.builtin.copy` or `template`.

Create `library/lab_marker.py` in your lab project:

```python
#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2026, Example Developer <developer@example.test>
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: lab_marker
short_description: Manage a simple marker file for an Ansible lab
version_added: '1.0.0'
description:
  - Creates, updates or removes a non-secret lab marker.
  - This module is for learning and is not a general file manager.
options:
  name:
    description:
      - Marker identifier, starting with a letter.
      - Only letters, numbers, underscores and hyphens are allowed.
    type: str
    required: true
  state:
    description:
      - Whether the marker must exist or be absent.
    type: str
    choices: [present, absent]
    default: present
  value:
    description:
      - Plain-text marker value.
      - Required when I(state=present); ignored when I(state=absent).
    type: str
    required: false
notes:
  - Does not store passwords or other sensitive information.
  - Uses a fixed private laboratory directory under /tmp.
attributes:
  check_mode:
    support: full
  diff_mode:
    support: none
author:
  - Example Developer (@example)
'''

EXAMPLES = r'''
- name: Ensure demo marker exists
  lab_marker:
    name: api_ready
    state: present
    value: ready

- name: Remove demo marker
  lab_marker:
    name: api_ready
    state: absent
'''

RETURN = r'''
path:
  description: Absolute path of the marker file.
  returned: always
  type: str
  sample: /tmp/ansible-extension-markers/api_ready.txt
state:
  description: Requested marker state.
  returned: always
  type: str
  sample: present
check_mode:
  description: Whether the module executed in check mode.
  returned: always
  type: bool
  sample: false
'''

import os
import re
import stat
import tempfile

from ansible.module_utils.basic import AnsibleModule


LAB_DIR = '/tmp/ansible-extension-markers'
NAME_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_-]{0,31}$')


def validate_private_directory(module):
    """Reject an existing unsafe directory; do not create it here."""
    try:
        info = os.lstat(LAB_DIR)
    except FileNotFoundError:
        return False
    except OSError as exc:
        module.fail_json(msg='Cannot inspect lab directory: %s' % exc)

    if not stat.S_ISDIR(info.st_mode):
        module.fail_json(msg='Lab directory path is not a directory')
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
        module.fail_json(msg='Lab directory must be owned by the current user and private')
    return True


def read_marker(module, path):
    """Read only a small regular marker; never follow a marker symlink."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        module.fail_json(msg='Cannot inspect marker: %s' % exc)

    if not stat.S_ISREG(info.st_mode):
        module.fail_json(msg='Marker path is not a regular file')
    if info.st_size > 4096:
        module.fail_json(msg='Marker is larger than the lab limit')

    try:
        with open(path, 'rb') as stream:
            data = stream.read()
    except OSError as exc:
        module.fail_json(msg='Cannot read marker: %s' % exc)
    return data, stat.S_IMODE(info.st_mode)


def write_marker(module, path, desired):
    """Write a private temporary file in the same directory, then replace."""
    temp_path = None
    try:
        temp_fd, temp_path = tempfile.mkstemp(prefix='.marker-', dir=LAB_DIR)
        with os.fdopen(temp_fd, 'wb') as stream:
            stream.write(desired)
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, path)
    except OSError as exc:
        module.fail_json(msg='Cannot write marker: %s' % exc)
    finally:
        if temp_path is not None and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type='str', required=True),
            state=dict(type='str', choices=['present', 'absent'], default='present'),
            value=dict(type='str'),
        ),
        required_if=[('state', 'present', ['value'])],
        supports_check_mode=True,
    )

    name = module.params['name']
    state = module.params['state']
    value = module.params['value']

    if NAME_RE.fullmatch(name) is None:
        module.fail_json(msg='name must begin with a letter and contain 1-32 safe characters')
    if state == 'present':
        if '\n' in value or '\r' in value or len(value) > 128:
            module.fail_json(msg='value must be a single line of at most 128 characters')

    directory_exists = validate_private_directory(module)
    path = os.path.join(LAB_DIR, name + '.txt')
    current, current_mode = read_marker(module, path)

    if state == 'absent':
        changed = current is not None
        if changed and not module.check_mode:
            try:
                os.unlink(path)
            except OSError as exc:
                module.fail_json(msg='Cannot remove marker: %s' % exc)
        module.exit_json(changed=changed, path=path, state=state,
                         check_mode=module.check_mode)

    desired = (value + '\n').encode('utf-8')
    changed = current != desired or current_mode != 0o600
    if changed and not module.check_mode:
        try:
            if not directory_exists:
                os.mkdir(LAB_DIR, 0o700)
            if current != desired:
                write_marker(module, path, desired)
            else:
                os.chmod(path, 0o600)
        except OSError as exc:
            module.fail_json(msg='Cannot apply marker state: %s' % exc)

    module.exit_json(changed=changed, path=path, state=state,
                     check_mode=module.check_mode)


if __name__ == '__main__':
    main()
```

**Intentional limitations:** This is a Linux/POSIX demonstration in a private directory with non-sensitive data. Although it checks names, symlinks, directory permissions, and uses a temp file before replacing, it is **not hardened against all filesystem races (TOCTOU)**, disk failures, or production SELinux/ACL/ownership requirements. For critical filesystems, use battle-tested core modules or Ansible's file helpers for locking and attribute handling. Never run `become: true` on a lab module just to write a marker in `/tmp`. Author names, contact emails, and version metadata are **examples**; replace them with real details before releasing a collection.

## 7. Analyzing `AnsibleModule`'s execution flow

### 7.1. Define the interface before running business logic

```python
module = AnsibleModule(
    argument_spec=dict(
        name=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        value=dict(type='str'),
    ),
    required_if=[('state', 'present', ['value'])],
    supports_check_mode=True,
)
```

During `AnsibleModule` initialization, Ansible normalizes and validates inputs. If an option is missing, violates `choices`, or breaks a `required_if` relationship, the module fails with a structured error before invoking our filesystem functions. **Avoid re-implementing boolean and integer parsing** when `argument_spec` handles it natively.

```python
name = module.params['name']
state = module.params['state']
value = module.params['value']
```

`module.params` is a dictionary containing values processed according to the spec. Options with `default` are populated even if omitted by the caller. An optional parameter without a default can be `None`, so never call `value.strip()` or `len(value)` without checking its presence. In our example, `required_if` guarantees `value` is present when `state=present`.

### 7.2. `argument_spec` validates types; business logic validates semantics

```python
if NAME_RE.fullmatch(name) is None:
    module.fail_json(msg='name must use safe characters')
```

`type='str'` has no knowledge of product-specific marker naming rules. This custom check restricts names to letters, digits, hyphens, and underscores so inputs cannot cause path traversal. Similarly, cloud modules may validate quota bounds, port options must validate the `1..65535` range, and API modules must verify account access to the resource.

**Never construct shell commands via string concatenation from inputs** just because `argument_spec` verified `str` type. When calling external tools is genuinely necessary, pass an argument list to `module.run_command()` and handle `rc`/stdout/stderr safely, avoiding `shell=True`. Never pass tokens/passwords on command lines or return them in results.

### 7.3. Read state before deciding to change

In the lab module:

```python
current, current_mode = read_marker(module, path)
desired = (value + '\n').encode('utf-8')
changed = current != desired or current_mode != 0o600
```

`current` may be `None` if the file does not exist. If contents match `desired` and permissions are already `0600`, there is no reason to rewrite the file; `changed=False`. If contents or permissions differ, `changed=True`. When `state=absent`, delete only if the file actually exists. This is **idempotency**: running twice with the same request and undisturbed state produces the same final state, with the second run making no unnecessary changes.

Never hardcode `changed=True` on every call, nor use `changed=False` to hide an actual write. Both break CI/Controller reporting and handler reliability.

### 7.4. Check mode requires logic, not just a declaration

```python
if changed and not module.check_mode:
    # Perform write/delete toward desired state.
    ...

module.exit_json(changed=changed, check_mode=module.check_mode)
```

When running `ansible-playbook --check`, `module.check_mode=True` if the module declares support. In the full code, the module still **reads** state and computes `changed`, but skips `os.mkdir`, `os.replace`, `os.chmod`, and `os.unlink` during check mode. Thus, `changed=True` in check mode means **a change is predicted**, not written.

Without `supports_check_mode=True`, `AnsibleModule` defaults to unsupported and Ansible normally marks the task `skipped`. **Declaring support does not automatically block side effects**: module authors must guard every branch capable of modifying files, databases, networks, clouds, or external systems.

### 7.5. Returning standard results with `exit_json` and `fail_json`

```python
module.exit_json(
    changed=changed,
    path=path,
    state=state,
    check_mode=module.check_mode,
)
```

`exit_json` terminates successfully and returns structured data for downstream `register` usage. `fail_json(msg='...')` terminates with a structured error so Ansible marks the host/task failed. Both functions handle JSON serialization and exit the process; code after these calls does not run.

For predictable exceptions, catch specific errors like `OSError` and call `fail_json` with an actionable message; never swallow errors and return `changed=False` as if successful. Conversely, avoid exposing raw stack traces or messages containing tokens. Returning stable result fields helps roles/CI verify outcomes, while keeping secret file contents and credentials out of output.

## 8. Using the module in a playbook

After placing the file at `library/lab_marker.py`, create `demo.yml` in the project root:

```yaml
# demo.yml
---
- name: Exercise the lab_marker custom module
  hosts: localhost
  connection: local
  gather_facts: false
  become: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Ensure the marker is absent before the test
      lab_marker:
        name: api_ready
        state: absent

    - name: Create marker with the desired value
      lab_marker:
        name: api_ready
        state: present
        value: ready
      register: initial_create

    - name: First creation must report a change
      ansible.builtin.assert:
        that:
          - initial_create.changed

    - name: Apply the same desired state again
      lab_marker:
        name: api_ready
        state: present
        value: ready
      register: repeated_apply

    - name: Repeated call must be idempotent
      ansible.builtin.assert:
        that:
          - not repeated_apply.changed

    - name: Predict removal without actually deleting the file
      lab_marker:
        name: api_ready
        state: absent
      check_mode: true
      register: removal_preview

    - name: Verify check mode predicts a change
      ansible.builtin.assert:
        that:
          - removal_preview.changed
          - removal_preview.check_mode

    - name: Verify the marker still exists after check mode
      ansible.builtin.stat:
        path: /tmp/ansible-extension-markers/api_ready.txt
      register: marker_stat

    - name: Preview must not remove the marker
      ansible.builtin.assert:
        that:
          - marker_stat.stat.exists

    - name: Remove the marker for cleanup
      lab_marker:
        name: api_ready
        state: absent
      register: final_removal

    - name: Actual removal must report a change
      ansible.builtin.assert:
        that:
          - final_removal.changed
```

Run from the project directory using your Python environment and `ansible-core`:

```bash
# Verify playbook syntax.
ansible-playbook -i inventory.yml demo.yml --syntax-check

# Run the lab. Ansible loads library/ adjacent to the playbook.
ansible-playbook -i inventory.yml demo.yml
```

This playbook is designed to run **for real** on localhost and clean up its marker at the end. The preview task sets `check_mode: true` at the task level to test check mode within a normal run. **Do not run this entire test playbook with `--check` expecting the initial/final assertions to pass**: when all tasks run in check mode, the real creation step creates no file, so assertions depending on actual filesystem state will behave differently. To test `--check`, write a separate scenario that reads state and verifies predicted outputs.

### 8.1. Running directly via ad-hoc command

```bash
# When library/ is not in an auto-detected location, specify the search path explicitly.
ANSIBLE_LIBRARY=./library ansible \
  -i 'localhost,' localhost \
  -c local \
  -m lab_marker \
  -a '{"name":"api_ready","state":"present","value":"ready"}'
```

In this Bash command, JSON input is passed as a string requiring proper quoting. Never use ad-hoc commands to pass plaintext passwords, as command lines appear in shell history and process lists. When running against real managed nodes, specify hosts and connections via authorized inventory.

### 8.2. Inspecting return data with `register`

```yaml
- name: Ensure a marker has its desired value
  lab_marker:
    name: api_ready
    state: present
    value: ready
  register: marker_result

- name: Confirm the path is the one expected
  ansible.builtin.assert:
    that:
      - marker_result.path == '/tmp/ansible-extension-markers/api_ready.txt'
      - marker_result.state == 'present'
```

This task snippet fits any valid POSIX play. `marker_result.changed` drives handlers and conditionals, while `path` and `state` are custom fields returned by the module. An API module might add `resource_id`, `previous_state`, or `current_state` per contract, always ensuring no secrets appear in the response.

## 9. Invalid parameters must fail early and clearly

A key trait of a solid module is **controlled failure** on bad input before mutating state. Test in the lab:

```yaml
# Task snippet illustrating an invalid name.
- name: Reject a path-like marker name
  lab_marker:
    name: '../outside'
    state: present
    value: ready
```

Because `name` contains dots and a slash, `NAME_RE.fullmatch` validation triggers `fail_json`. Also test these cases:

| Input | Expected behavior | Rejection mechanism |
|---|---|---|
| Missing `name` | Task fails before touching files | `required=True` |
| `state=paused` | Task fails | `choices=['present','absent']` |
| `state=present` missing `value` | Task fails | `required_if` |
| `name=../outside` | Task fails | Business regex validation |
| `value` contains newline | Task fails | Single-line check |
| `value` longer than 128 chars | Task fails | Length limit |
| Marker path is a symlink | Task fails; never follows symlink | `os.lstat` and file-type check |
| Unusually large marker file | Task fails; avoids loading huge data into RAM | 4 KiB size limit |
| Lab dir unowned or overly permissive | Task fails | Directory owner/mode check |

Never "fix" tests by applying `ignore_errors: true` everywhere; a negative test can set `ignore_errors: true` specifically **to assert that exact failure**, paired with assertions checking `failed`, `msg`, and zero side effects. In CI, a module accepting invalid input must cause protective tests to fail.

## 10. Module documentation: `DOCUMENTATION`, `EXAMPLES`, and `RETURN`

The three docstrings at the top of `lab_marker.py` are part of the **module's user-facing interface**, not optional comments:

| Block | Content | Must stay consistent with |
|---|---|---|
| `DOCUMENTATION` | Module name, description, options, types, choices, requirements, author, notes | Actual `argument_spec` |
| `EXAMPLES` | Syntactically valid playbook/task examples | Module name/FQCN and required parameters |
| `RETURN` | Returned fields, types, return conditions, sample values | `exit_json`/`fail_json` |

Querying local custom module docs in a project directory:

```bash
# -M specifies local module path for ansible-doc.
ansible-doc -t module -M ./library lab_marker

# Print a snippet of docs and options to the terminal.
ansible-doc -s -t module -M ./library lab_marker
```

If Ansible cannot find the module, check path, filename, read permissions, and `ANSIBLE_LIBRARY`. For collection modules, use the FQCN:

```bash
# Valid only after demo.platform collection is installed/discoverable.
ansible-doc -t module demo.platform.lab_marker
```

**Important:** `DOCUMENTATION` states `value` is "required when present," yet in `argument_spec`, `value` remains `required=False`; the conditional rule lives in `required_if`. Updating code without updating documentation gives learners and automated tooling an inaccurate contract.

In collections, set `version_added` to the proper release version (matching collection versioning) and include appropriate metadata. When changing or removing published options, consider deprecation notices, migration guides, and backward compatibility; never silently alter `state` or `choices` in ways that break existing playbooks mysteriously.

### 10.1. Do not confuse `RETURN` with all Ansible result fields

Standard fields like `changed`, `failed`, and `msg` have global semantics. `RETURN` primarily documents **module-specific fields** such as `path`, `state`, `resource_id`, or `current_state`. Error messages should explain the cause and remediation step without leaking tokens, passwords, or sensitive API data.

Read-only query modules (e.g., `demo_service_info`) generally return `changed=False`, support check mode, and return structured fields for subsequent tasks. Do not name them `_facts` if the data is not genuinely host facts; general service/API data belongs in `_info` modules rather than polluting `ansible_facts`.

## 11. Testing modules: from interface to behavior

A module can be valid Python syntax while still accepting bad inputs, leaking secrets, modifying files during check mode, or reporting incorrect `changed` flags. Multi-layered testing is essential.

### 11.1. Minimum behavioral matrix for the lab

| Case | Initial state | Input | Expectation |
|---|---|---|---|
| Create new | No marker | `state=present, value=ready` | `changed=True`, creates `0600` file |
| Repeated call | Marker matches content/mode | `state=present, value=ready` | `changed=False` |
| Update content | Marker holds `old` | `state=present, value=new` | `changed=True`, new content |
| Fix permissions | Marker content ok, wide mode | `state=present` with matching value | `changed=True`, mode `0600` |
| Remove marker | Marker exists | `state=absent` | `changed=True`, file gone |
| Remove again | No marker | `state=absent` | `changed=False` |
| Check mode create/delete | Differs from desired | `--check` or `check_mode: true` | Predicted `changed=True`, **no filesystem changes** |
| Invalid input | Any | Missing `name`, bad state, multiline value | Task `failed`, no state change |
| Symlink or unsafe path | Marker not a regular file | Any | `fail_json` before reading/writing |

Test **both the first and second runs**. A module reporting `changed=False` in check mode while actually writing files in normal mode fails the contract; conversely, always reporting `changed=True` when nothing changed is not idempotent.

### 11.2. Testing `argument_spec` with invalid ad-hoc inputs

A quick way to check types and constraints is invoking the module on localhost with invalid arguments:

```bash
# Expected FAIL: state outside choices.
ANSIBLE_LIBRARY=./library ansible -i 'localhost,' localhost \
  -c local -m lab_marker \
  -a '{"name":"api_ready","state":"paused","value":"ready"}'

# Expected FAIL: value required when state=present.
ANSIBLE_LIBRARY=./library ansible -i 'localhost,' localhost \
  -c local -m lab_marker \
  -a '{"name":"api_ready","state":"present"}'
```

These are **negative tests**: a non-zero exit code is the expected outcome, not an error to "fix" by escalating privileges. Automated tests must assert the right error type and zero side effects; execute using an authorized lab user, never against production hosts.

### 11.3. Testing from Python with a JSON payload

Per Ansible module development guidelines, you can create a test arguments file structured as:

```json
{
  "ANSIBLE_MODULE_ARGS": {
    "name": "api_ready",
    "state": "present",
    "value": "ready"
  }
}
```

Save the JSON file in an **authorized temporary location** outside the project source, such as `/tmp/lab-marker-args.json`, and run inside an environment with `ansible-core` installed:

```bash
python3 library/lab_marker.py /tmp/lab-marker-args.json
```

This helps debug module input/output paths and inspect JSON results. However, it bypasses packaging, module transport, and connection plugins used by `ansible-playbook`. Never treat direct Python invocation as proof that a module works across managed hosts, and **never put real secrets inside argument files**.

### 11.4. Unit tests for pure functions and filesystem boundaries

You do not need to mock all of Ansible to test pure logic. For example, testing the name regex once the module is organized as an importable component:

```python
# Illustrative pytest snippet; ensure import path matches your collection/project.
from ansible_collections.demo.platform.plugins.modules.lab_marker import NAME_RE


def test_safe_marker_names():
    assert NAME_RE.fullmatch('api_ready') is not None
    assert NAME_RE.fullmatch('Deploy-1') is not None
    assert NAME_RE.fullmatch('../secret') is None
    assert NAME_RE.fullmatch('') is None
```

This assumes the module resides in `demo.platform` and Python can import that namespace. For unit testing `main()`, you must mock `AnsibleModule` inputs and handle the fact that `exit_json`/`fail_json` exit via exceptions; consult official testing helpers rather than calling `main()` expecting a normal function return.

### 11.5. Sanity, lint, and integration in collections

Once packaged into a collection, validate with:

```bash
# Run in collection directory per ansible-test conventions.
ansible-test sanity --test validate-modules

# Use --docker only if the runner has an authorized container runtime.
ansible-test sanity --docker --test validate-modules
```

`validate-modules` enforces metadata/documentation rules and module conventions; **it does not replace integration tests**. A module can pass `DOCUMENTATION` checks while deleting files incorrectly in check mode. For larger collections, add `ansible-test units`, `ansible-test integration`, or equivalent CI with safe fixtures and targets.

Run tests that mutate files, services, or APIs inside **lab/ephemeral environments**; verify cleanup and never use production credentials. If a module targets Windows, cloud APIs, or network gear, test against a representative environment/driver rather than assuming a Linux container validates everything.

## 12. Safely extending `argument_spec` for API modules

An internal API module typically handles more parameter types than the lab marker. Below is an **illustrative spec template**, omitting HTTP logic:

```python
from ansible.module_utils.basic import AnsibleModule, env_fallback


argument_spec = dict(
    endpoint=dict(type='str', required=True, aliases=['api_url']),
    api_token=dict(
        type='str',
        no_log=True,
        fallback=(env_fallback, ['DEMO_PLATFORM_API_TOKEN']),
    ),
    state=dict(type='str', choices=['present', 'absent'], default='present'),
    name=dict(type='str', required=True),
    timeout=dict(type='int', default=30),
    tags=dict(type='list', elements='str', default=[]),
    settings=dict(
        type='dict',
        options=dict(
            enabled=dict(type='bool', default=True),
            replicas=dict(type='int', default=1),
        ),
    ),
)

module = AnsibleModule(
    argument_spec=argument_spec,
    supports_check_mode=True,
)
```

Here, `env_fallback` checks the environment variable **where the module executes**, not necessarily the user's laptop environment. If the module runs on a managed host, fallback tokens may require passing secrets to that host; with `delegate_to: localhost`, the runtime is the control node/EE. Clarify trust boundaries before enabling fallbacks.

Even after Ansible validates types, the module must still verify:

- `endpoint` is an HTTPS URL on an allowed domain; validate certificates and redirects.
- `timeout` falls within reasonable bounds, neither negative nor excessive.
- `replicas` complies with quotas; `tags` adhere to policy.
- `api_token` is present when auth is required, yet **never** appears in `exit_json`, `fail_json`, debug output, or URL queries.
- Under `state=present`, payloads include idempotency keys or unique resource IDs for safe retries.

Setting `no_log=True` in `argument_spec` alone does not guarantee sensitive data in responses or exceptions stays masked. Callers should also set `no_log: true` on tasks when requests/responses may carry secrets, and avoid `debug` on raw results.

### 12.1. When to use `add_file_common_args`?

If a module needs standard file attributes like `owner`, `group`, `mode`, and SELinux options, Ansible provides a helper:

```python
module = AnsibleModule(
    argument_spec=dict(path=dict(type='path', required=True)),
    add_file_common_args=True,
    supports_check_mode=True,
)

# Illustrates helper API only; requires real file creation/management logic.
file_args = module.load_file_common_arguments(module.params)
changed = False  # Assume file content did not require modification.
changed = module.set_fs_attributes_if_different(file_args, changed)
```

In this snippet, `changed=False` is an **illustrative initial value**; in a real module, derive it from comparing contents before invoking the helper. The helper does not create files for you. For real implementations, review docs on combining file common args, atomic writes, and `DOCUMENTATION` fragments, and test helper behavior under `module.check_mode` on your Ansible version. Never define raw file options and pass strings directly to `os.chmod` without understanding octal and permission rules.

## 13. Packaging a module into a collection

Once a module serves multiple roles or teams, moving from local `library/` into a collection provides versioning, documentation, dependencies, and FQCNs. Example namespace `demo`, collection `platform`:

```text
ansible_collections/
└── demo/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   ├── modules/
        │   │   └── lab_marker.py
        │   └── module_utils/
        ├── tests/
        │   ├── unit/
        │   └── integration/
        └── README.md
```

This is a **reference layout** for a collection project; actual test folders and metadata follow your `ansible-test` version's conventions. Do not assume `tests/unit` is picked up identically under every configuration without checking collection testing guides.

### 13.1. Initializing the collection skeleton and adding the module

In a lab environment with `ansible-core`:

```bash
# Initialize collection skeleton in an authorized directory.
ansible-galaxy collection init demo.platform

# Once created, move lab_marker.py into:
# demo/platform/plugins/modules/lab_marker.py
```

To make Ansible discover the collection from a workspace instead of installing globally, place `ansible_collections/demo/platform` under an appropriate **collections search path**. Do not arbitrarily modify global collection install directories while learning; use a virtualenv, workspace, or dedicated writable execution environment.

`galaxy.yml` holds metadata required by Ansible Galaxy schemas—`namespace`, `name`, `version`, authors, description, and license. The FQCN module invocation becomes:

```yaml
- name: Ensure marker exists using a collection module
  demo.platform.lab_marker:
    name: api_ready
    state: present
    value: ready
```

Module parameters and behavior do not change simply by moving into a collection. However, **`module_utils` import paths**, FQCN documentation, collection versioning, and dependencies must be updated. Avoid having identically named modules in multiple paths invoked by short names, as resolution may pick an unexpected copy.

### 13.2. Building, installing, and verifying

```bash
# Run from the demo/platform collection root directory.
ansible-galaxy collection build

# Example installing the built tarball; adjust to match actual artifact name.
ansible-galaxy collection install ./demo-platform-1.0.0.tar.gz

# Confirm collection is installed and module docs load.
ansible-galaxy collection list
ansible-doc -t module demo.platform.lab_marker
```

`demo-platform-1.0.0.tar.gz` assumes `galaxy.yml` specifies `version: 1.0.0`; this artifact does not exist until built. In CI, use pinned `requirements.yml` versions or approved registries, inspect artifact contents, and install inside the exact Execution Environment used by jobs.

### 13.3. Extracting shared helpers into `module_utils`

When multiple modules share API authentication, response parsing, or validation logic, place shared code under `plugins/module_utils/` in the collection. Modules in the same collection import utilities using the collection namespace:

```python
# Example assuming plugins/module_utils/validation.py exists:
from ansible_collections.demo.platform.plugins.module_utils.validation import (
    validate_resource_name,
)
```

Do not push every line into utilities just for superficial reuse. `module_utils` should hold clean, unit-tested helpers; any helper performing side effects must also be tested when modules run remotely. For modules using cloud SDKs, confirm Python dependencies exist **where the module executes**, not only on the packaging machine.

## 14. Security when extending Ansible

Custom modules run Python code in powerful contexts: SSH users, root via `become`, or cloud API identities. Custom modules must be treated as **trusted executable code requiring review**, not merely YAML playbooks.

### 14.1. Handling untrusted input

- Validate inputs via `argument_spec` **and** business rules.
- Never concatenate raw inputs into shell commands, file paths, or SQL/API queries without validation.
- Bound payload length, nesting depth, and item counts to avoid processing oversized data.
- For file paths, handle symlinks, directory permissions, traversal, file modes, and atomic writes per your threat model.
- Never treat `int`, `bool`, or `path` type conversions as authorization to perform operations.

When invoking system binaries, prefer argument lists:

```python
# Illustrative snippet inside a module with a 'module' object.
rc, out, err = module.run_command(
    ['/usr/bin/my-safe-tool', '--name', module.params['name']],
    check_rc=False,
)
if rc != 0:
    module.fail_json(msg='External tool returned a non-zero exit code', rc=rc)
```

This assumes the tool exists and execution permissions are granted. Never print raw `err` by default if it could expose tokens or secrets; sanitize before returning. Never enable `shell=True` when passing arguments to a known binary.

### 14.2. Sensitive values and `no_log`

`no_log=True` in `argument_spec` marks a parameter sensitive so Ansible masks its value in logs. `no_log: true` on a **task** suppresses full task detail output. Both layers complement each other, yet neither stops a module from writing secrets to files, API gateway logs, or unsanitized exceptions.

Rules:

1. Never return `api_token`, `password`, or raw Authorization headers via `exit_json`.
2. Never log secrets via `print()`, `module.log()`, or unguarded debug statements.
3. Never embed secrets in URL queries, CLI arguments, or exposed exception messages.
4. Avoid emitting plaintext `diff` output when files/resources contain sensitive contents.
5. Separate Vault passwords, SSH/WinRM credentials, and API tokens with scoped permissions.
6. Provide secrets only to approved jobs and runtimes; untrusted PR code must never receive production credentials.

If a module executes on a managed node, parameters are transferred there via Ansible mechanisms. Encrypting variable files with Ansible Vault **does not prevent secrets from existing in plaintext in process memory or API requests at runtime**. For external APIs, consider running the module on the control node/EE via `delegate_to: localhost` and scoping credentials to that environment.

### 14.3. Permissions and execution boundaries

For the lab marker, operations in `/tmp` run as an ordinary user; **`become` is unnecessary**. If a custom module manages system services, ACLs, or packages, elevated privileges may be needed, scoped tightly to the specific task, host, and credential. `become: true` grants root to the module's entire Python execution; never enable it simply to mask import or network errors.

In Automation Controller/AWX, distinguish whether collection/module code executes in the EE or on the managed host. The EE provides `ansible-core` and SDKs for local/delegated tasks; remote modules still require compatible Python interpreters and dependencies on target machines. Verify this boundary instead of installing every package across all hosts.

## 15. Module quality: idempotency, check mode, and diff

These three behaviors are related but **not synonymous**:

| Capability | Question | Criterion |
|---|---|---|
| **Idempotency** | Does re-running with the same desired state modify the system again? | Repeat runs return `changed=False` when state already matches |
| **Check mode** | Can changes be predicted without writing? | `changed` reflects predicted state with zero side effects |
| **Diff mode** | Can before/after states be explained? | When supported, emits controlled diff without exposing secrets |

The lab module supports the first two; it **does not implement diff output**. Declaring `supports_check_mode=True` does not enable diffs automatically. For non-sensitive file modules, you can return `diff: {'before': ..., 'after': ...}` when `--diff` is requested, provided content is safe, leaks no tokens, and accurately reflects changes. Never dump entire credential-bearing cloud responses into `diff` just for visibility.

Some resources lack immediate verification (API eventual consistency, service restarts, irreversible actions). In such cases, base `changed` on observed state and document limitations; never report success prematurely before reliable confirmation. For write APIs, distinguish post-acceptance timeouts from pre-delivery failures to prevent retries from creating duplicates.

## 16. Troubleshooting common custom module issues

| Error / symptom | Possible cause | How to check |
|---|---|---|
| `couldn't resolve module/action 'lab_marker'` | Ansible cannot find `library/` or collection isn't installed | Check playbook location, `ANSIBLE_LIBRARY`, `ansible-doc -M`, and FQCN |
| `Unsupported parameters` | Task passes an option missing from `argument_spec` | Compare option names in task vs module declaration |
| `missing required arguments` | Missing `required=True` or `required_if` violation | Inspect state, options, and conditional inputs |
| `value of state must be one of ...` | Input outside `choices` | Use valid `present`/`absent`; do not loosen choices carelessly |
| Python `SyntaxError` / `IndentationError` | Broken Python syntax or incompatible Python version | Check `python3 -m py_compile` and target interpreter |
| `No module named ansible` when running Python directly | Active interpreter lacks `ansible-core` | Use virtualenv containing Ansible or run via `ansible-playbook` |
| JSON output error via Ansible | `print()` to stdout, unhandled exception, or malformed output | Use `exit_json`/`fail_json` and verify clean stdout/stderr |
| Module fails with `Permission denied` | Running user lacks directory/file permissions | Verify user identity, owner/mode, and `become` policy |
| Module skipped during `--check` | Missing `supports_check_mode=True` | Implement proper check mode or document lack of support |
| Module **still writes files** in check mode | Code fails to guard all mutating branches | Audit every mkdir/write/chmod/remove branch and test before/after state |
| Second run still reports `changed=True` | Not reading current state, faulty comparison, or file mode drift | Add idempotency tests; normalize contents and permissions |
| `changed=False` despite modifying file | Hardcoded `changed=False` or ignored metadata | Tie `changed` to current vs desired comparison |
| Invalid nested parameter type undetected | `type='dict'` missing `options` or business checks | Add `options`, `elements`, and range checks |
| `ansible-doc` shows wrong options | Missing/wrong `DOCUMENTATION` or mismatch with `argument_spec` | Run `ansible-doc` and `ansible-test sanity --test validate-modules` |
| Works locally, remote fails import | SDK exists only on control node, missing remotely | Verify execution host and its Python interpreter |
| Windows task fails running POSIX lab module | Module targets POSIX/Python; Windows uses a different runtime | Use proper Windows/PowerShell modules; never force lab modules |
| API token appears in logs | Missing `no_log`, logged exceptions/headers, or `debug`ged results | Audit secret path, rotate exposed tokens, sanitize outputs |

### 16.1. Isolating errors at the right layer

When a custom module task fails, investigate in order:

1. **Discovery:** Did Ansible locate the module in library/collection?
2. **Parsing:** Does Python compile cleanly and is `DOCUMENTATION`/spec valid?
3. **Input:** Did parameters pass `required`, `choices`, conditionals, and business validation?
4. **Execution:** Is the module running on control, delegated, or managed host? Are interpreter, SDKs, and permissions right?
5. **State:** Did the module read current state, compute `changed`, and apply changes properly?
6. **Reporting:** Did it emit valid JSON without leaking secrets, and did tests verify final state?

Never fix an import error on a managed host by randomly installing SDKs on your laptop. Likewise, `required_if` failures have nothing to do with root permissions: fix the task input or module contract.

## 17. Guided practice exercises

### Exercise A — Distinguishing `required` and `default`

**Prompt:** A module defines `name=dict(type='str', required=True)` and `state=dict(type='str', default='present')`. A task passes only `name`. What does `module.params` contain, and why shouldn't a parameter have both `required=True` and a default?

**Hint:** `name` comes from the task, and `state` defaults to `present`. Never set both required and default on the same option; if `value` is needed only when creating a resource, use `required_if`.

### Exercise B — Validating a list of dicts

**Prompt:** An API module needs `rules` as a list of objects, each with a required `name` and `enabled` defaulting to `true`. How should `argument_spec` be written?

**Hint:** Use `type='list'`, `elements='dict'`, `options=dict(name=dict(type='str', required=True), enabled=dict(type='bool', default=True))`. If names require a specific format, validate further in code.

### Exercise C — Wrong mode in check mode

**Prompt:** A module declares `supports_check_mode=True`, yet running `--check` still invokes `os.chmod`. Where is the design bug?

**Hint:** The flag only tells Ansible to let the module execute during check mode. The author must check `module.check_mode` before **every write operation**, including `chmod`, directory creation, and mutating API calls.

### Exercise D — Idempotency in an API module

**Prompt:** A module creates a cloud policy via `POST` on every call. Two consecutive playbook runs both create new policies and return `changed=True`. How should you redesign it?

**Hint:** Look up by a stable resource ID, read current state, compare against desired state, and send requests only when differences exist. Where supported by the API, use idempotency keys or `PUT` semantics; also test timeouts/retries to prevent duplicate creations.

### Exercise E — Sensitive data leaked in result

**Prompt:** An `api_token` parameter has `no_log=True`, yet the module returns `module.exit_json(changed=False, request_headers={'Authorization': token})`. Is this safe?

**Hint:** No. Never return tokens in results. Protect raw requests/responses, exceptions, callback logs, and outputs; if a token leaks, revoke and rotate it per procedure.

### Exercise F — Moving from library to collection

**Prompt:** `lab_marker` worked inside `library/`, but after moving it into a collection's `plugins/modules/`, the `lab_marker` task is not found. What must be done?

**Hint:** Ensure the `ansible_collections/demo/platform` structure, metadata, and collections search path are set; build/install the collection if needed; call via FQCN `demo.platform.lab_marker` and check `ansible-doc`.

### Exercise G — Read-only API status query

**Prompt:** You need a module to fetch a VM's metadata without modifying anything. Should you name it `vm_facts`, return `ansible_facts`, and set `changed=True`?

**Hint:** Cloud VM metadata fits a `vm_info` module better than injecting custom host facts. Return `changed=False`, support check mode, and return data in a documented result dictionary schema.

### Exercise H — Module running in the wrong place

**Prompt:** A Python module using a cloud SDK works with `delegate_to: localhost`, but fails when delegation is removed to run across 40 managed hosts. Why?

**Hint:** Running remotely requires the SDK, network access, CAs, and credentials on every managed node. If the cloud API is a global control-plane operation, use a separate `hosts: localhost` play instead of running API modules unnecessarily on 40 hosts.

### Exercise I — Marker replaced by symlink

**Prompt:** The file at the marker path is replaced with a symlink pointing to a system file. What must the lab module do instead of following the symlink?

**Hint:** Use `os.lstat` and accept only a regular file inside the allowed path; reject symlinks. In production, also assess directory ownership, file descriptors, race conditions, and atomic file APIs.

### Exercise J — Sanity passes while behavior is broken

**Prompt:** `ansible-test sanity --test validate-modules` passes, but `molecule test` or an integration test reveals `state=absent` fails to delete the resource. Should the module pass review because its metadata is valid?

**Hint:** No. Sanity checks declarative and documentation rules, not desired-state behavior. Fix the logic and add behavioral tests for `present`, `absent`, idempotency, check mode, and error paths.

## 18. Checklist before adopting a custom module in real projects

- [ ] Checked existing Ansible core/collections and confirmed a new module is truly required.
- [ ] Module has a single clear responsibility, avoiding mixing API, filesystem, and multi-system orchestration in one interface.
- [ ] `argument_spec` properly defines types, required/default, choices, nested options, and secret masking.
- [ ] Used `required_if`, `required_together`, `mutually_exclusive`, or business validation for related constraints.
- [ ] Inputs like paths, names, ports, URLs, timeouts, and payload sizes are validated **beyond** simple type conversion where needed.
- [ ] Module reads current state, compares desired state, and reports `changed` accurately.
- [ ] Check mode causes no side effects; `changed` represents a prediction under `--check`.
- [ ] `exit_json`/`fail_json` return structured results and clear messages without printing raw stdout outside JSON.
- [ ] Never writes tokens/passwords to results, logs, diffs, args, debug output, or unprotected temp directories.
- [ ] Verified Python interpreter, `module_utils`, SDKs, and local/delegated/remote execution locations.
- [ ] `DOCUMENTATION`, `EXAMPLES`, and `RETURN` match the code and `argument_spec`.
- [ ] Executed negative tests for invalid input, permission denied, network/API failures, and symlink/path issues where relevant.
- [ ] Tested idempotency on second runs and check mode with resource present and absent.
- [ ] Identified representative test environments and written integration tests against authorized test systems/APIs.
- [ ] When distributed in a collection, uses FQCNs, versioning, and controlled artifact sources.
- [ ] Has an owner, review process, changelog, CI checks, and a compatibility plan for Ansible upgrades.

## 19. Official reference documentation

- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): creating Python modules, placing in `library/` or collections, and testing.
- [Ansible — Ansible module architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): `argument_spec`, `type`, `default`, `no_log`, `required_if`, `supports_check_mode`.
- [Ansible — Module utilities reference](https://docs.ansible.com/projects/ansible/latest/reference_appendices/module_utils.html): `AnsibleModule` API and common helpers.
- [Ansible — Module best practices](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): idempotency, interfaces, docs, error reporting, and pitfalls to avoid.
- [Ansible — Unit testing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units_modules.html): mocking `AnsibleModule`, inputs, and exit/fail outputs in unit tests.
- [Ansible — Testing module documentation](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_documentation.html): sanity and `validate-modules` for aligning docs with argument specs.
- [Ansible — Developing collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections.html): collection layout, metadata, versioning, and packaging.
- [Ansible — Adding modules and plugins locally](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_locally.html): how Ansible discovers local modules and plugins.

`ansible-core` and collection documentation evolves across versions. In practice, consult documentation matching the **exact runtime version inside your Execution Environment**, verify with `ansible-doc`, and test on the corresponding environment.

**Conclusion:** `AnsibleModule` and `argument_spec` establish a clear-contract foundation for custom modules: inputs are normalized and validated early, execution focuses on desired state, `changed` reflects reality, check mode causes no mutations, and errors return cleanly structured JSON. Combined with thorough docs, secret protection, negative/idempotency/check-mode testing, and collection packaging, custom modules extend Ansible while preserving **consistent, controllable, and long-term maintainable multi-host configuration automation**.
