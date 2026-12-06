# Returning Structured Results with exit_json or fail_json When Extending Ansible

A custom Ansible module must do more than just **perform the right operation**. It also needs to tell Ansible whether the operation **succeeded or failed**, whether state actually **changed**, what data downstream tasks can consume, and—if an error occurred—what an operator should inspect. If a module simply runs `print("OK")`, returns unstructured text, or leaks a Python traceback to the terminal, playbooks lose control over idempotence, check mode, conditionals, and CI/CD gates.

In Python modules, the `AnsibleModule` library provides two core termination methods:

- **`module.exit_json(...)`:** ends the module successfully, returning a JSON-serializable **mapping**. It should include `changed` and clearly named result fields.
- **`module.fail_json(msg=..., ...)`:** ends the module in failure with a **structured error**, an actionable `msg`, and safe context fields. Ansible automatically recognizes task failure; you do not need to call `print` or `sys.exit(1)`.

This lesson belongs to the **Extending Ansible** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It ties together inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and pre-execution change checks so custom modules behave consistently across fleets.

> **Scope:** The example is a **Python module targeting managed nodes with Python and a POSIX filesystem**, run in a lab. It illustrates the `exit_json`/`fail_json` return contract and is not intended to replace `ansible.builtin.copy` or `template` in production. Windows PowerShell modules, network plugins, and API modules have their own runtime specifics.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the **input/output contract** between an Ansible module and the controller.
2. Distinguish between success, failure, changed, unchanged, and **predicted change** in check mode.
3. Write a Python module using `AnsibleModule(argument_spec=..., supports_check_mode=True)`.
4. Return a JSON dictionary containing `changed`, `msg`, and structured business data.
5. Use `fail_json(msg=..., error_code=..., ...)` instead of exposing tracebacks or vague exit codes.
6. Avoid non-serializable values like Python `set`, arbitrary objects, `bytes`, or unconverted `datetime` instances.
7. Use `register`, `assert`, `failed_when`, `changed_when`, `until`, and `block/rescue` appropriately alongside the module contract.
8. Author `DOCUMENTATION`, `EXAMPLES`, and `RETURN` metadata matching what the module actually outputs.
9. Test idempotent states, check mode, I/O errors, invalid inputs, and safe logging.
10. Understand risks around `stdout`/`stderr`, `invocation`, `diff`, `no_log`, and secrets decrypted from Vault.

## 2. How does a module communicate with Ansible?

Typically, Ansible prepares task parameters, transfers the module code and payload to the execution environment, runs the module, and collects the output. For Python modules using `ansible.module_utils.basic.AnsibleModule`, the framework handles the argument spec, check mode, and JSON output serialization.

~~~mermaid
flowchart TD
    A["Playbook task + inventory + variables"] --> B["Ansible action/connection layer"]
    B --> C["Custom module (Python)"]
    C --> D["AnsibleModule: validate argument_spec"]
    D --> E{"Operation / check"}
    E -- Success --> F["exit_json(changed=..., data=...)"]
    E -- Failure --> G["fail_json(msg=..., context=...)"]
    F --> H["JSON module result"]
    G --> H
    H --> I["Controller processes result"]
    I --> J["register / callbacks / handlers / CI"]
~~~

**Core takeaway:** the data returned by a module must be a **valid JSON dictionary**; Ansible uses it to determine task status, callback messages, handler triggers, and variables for subsequent tasks.

| Layer | Responsibility | What the module should do |
|---|---|---|
| `argument_spec` | Validate types, defaults, required choices | Define clean inputs; avoid ad-hoc text parsing |
| Business execution | Read current state, compute desired state, apply when needed | Be idempotent, least-privilege, check-mode accurate |
| `exit_json` | Return success result | Include clear `changed` and useful structured fields |
| `fail_json` | Return failure result | Provide clear `msg`, safe context, accurate root cause |
| Callback/controller | Display, aggregate, and store via `register` | Avoid relying on custom unstructured text formats |

### Execution location matters

A typical Python module runs on the **managed node**, provided a compatible Python interpreter exists there. Meanwhile, lookup, filter, action, and certain API plugins may run on the **control node**. When a module needs to call an API from the controller, use `delegate_to: localhost`, appropriate connections/plugins, or design the collection accordingly.

**Do not assume every Python module runs on Windows without Python installed.** Windows modules in the Ansible ecosystem normally use PowerShell and appropriate APIs; the Python example in this lesson targets POSIX/Linux.

## 3. `exit_json` and `fail_json`: the two exit paths

### Success: `exit_json`

~~~python
from ansible.module_utils.basic import AnsibleModule

def main():
    module = AnsibleModule(
        argument_spec=dict(name=dict(type='str', required=True)),
        supports_check_mode=True,
    )

    name = module.params['name']
    module.exit_json(
        changed=False,
        msg='Information read complete.',
        resource=dict(name=name, exists=True),
    )

if __name__ == '__main__':
    main()
~~~

`changed`, `msg`, and `resource` are all JSON-serializable. `resource` is a nested dictionary, making playbook access clean via `result.resource.name`.

### Failure: `fail_json`

~~~python
if not resource_exists:
    module.fail_json(
        msg='Requested resource was not found.',
        changed=False,
        resource_name=name,
        error_code='RESOURCE_NOT_FOUND',
    )
~~~

`fail_json` sets the **failure** flag in the returned result. `msg` should describe actionable information for the operator: which resource, what operation failed, and what to check. `error_code` here is a **custom field** for business logic, not a mandatory fixed Ansible error field.

### Both terminate the module

- No need for `return module.exit_json(...)` inside `main()` or calling `sys.exit(0)` afterward.
- Never call `print("success")` before `exit_json`: stray stdout text corrupts the JSON protocol.
- Never use `raise RuntimeError(...)` for expected business errors; catch and convert them to `fail_json` with a clear `msg`.
- Never build a JSON string manually and `print` it when using `AnsibleModule`; the library handles it.
- Avoid manually setting `failed: false` or `failed: true` without special reason; `fail_json` and the framework manage failure state. `changed` and business fields should still be provided explicitly.

**Crucial distinction:** `fail_json` is how the **module** reports an error. A task can also fail for reasons outside your code—such as unreachable hosts, module loading errors, timeouts, or playbook `failed_when`. Not every failure passes through your `fail_json` calls.

## 4. Structured JSON return contracts

A dictionary result is far easier to test and reuse than packing everything into `msg`.

~~~json
{
  "changed": false,
  "msg": "Resource is already in the desired state.",
  "resource": {
    "name": "lab-service",
    "exists": true,
    "enabled": true
  },
  "observed": {
    "version": "1.2.0",
    "active": true
  }
}
~~~

This JSON **illustrates the contract**, not real machine output. When Ansible processes results, common fields like `failed`, `invocation`, or callback metadata may be appended or transformed.

| Field | Common type | Meaning | Notes |
|---|---|---|---|
| `changed` | Boolean | Whether managed node state changed or is **predicted** to change in check mode | Should always be explicitly set |
| `msg` | String | Short message containing no secrets | Used for both success and error |
| `failed` | Boolean | Task failed | Managed by `fail_json` |
| `resource` / `data` | Dictionary | Business state | Define a consistent schema |
| `items` | List | Structured result collection | Avoid returning massive log files |
| `rc` | Integer | Return code of an external tool if applicable | Do not assume `rc != 0` fails if you still call `exit_json` |
| `stdout` / `stderr` | String | Program output if genuinely needed | May contain secrets; sanitize |
| `diff` | Dictionary or list per convention | Before/after changes | Use only when safe and appropriate |
| `warnings` | List per convention | Non-fatal warnings | Do not abuse to hide errors |
| `ansible_facts` | Dictionary | Host facts to inject | Use only in `_facts` modules; consumed by Ansible |
| `error_code` | Module-defined string/integer | Stable business error category | Document if consumers rely on it |

### `changed` does not mean "the task finished"

A read-only inspection task making no system changes must return `changed=False`. A configuration task should return `changed=True` only when an operation altered state (or predicts altering state in check mode). If a module blindly returns `changed=True` every time it runs, playbooks report constant drift and trigger handlers unnecessarily.

State examples:

| Current state | Desired state | Apply action needed? | `changed` |
|---|---|---|---|
| Resource does not exist | Create resource | Yes | `true` |
| Resource already matches | Keep as is | No | `false` |
| Resource version differs | Update | Yes | `true` |
| Check mode, resource absent | **Predict only** creation | No actual write | Typically predicted `true` |
| Read-only inspection | Retrieve data only | No | `false` |
| Error before any mutation | Did not succeed | No | `false` with `fail_json` |

A well-designed module can use the exact same result schema across all three paths—**already compliant**, **would change**, and **changed**—using an auxiliary field like `planned` to clarify check mode.

## 5. Which data types can be serialized to JSON?

`AnsibleModule.exit_json` serializes returned values. To maximize compatibility and avoid surprises, stick to simple Python primitives:

| Python type | JSON type | Example |
|---|---|---|
| `dict` with string keys | Object | `{'name': 'web01'}` |
| `list` / `tuple` converted to list | Array | `['web01', 'web02']` |
| `str` | String | `'healthy'` |
| Finite `int` / `float` | Number | `42`, `0.75` |
| `bool` | Boolean | `True` / `False` |
| `None` | Null | `None` |

**Avoid passing directly**:

- `bytes` containing binary data: decode to UTF-8 if encoding is known, or Base64-encode and document the format.
- `datetime` / `date`: convert to a standardized timestamp or ISO 8601 string.
- `set`: convert to a deterministically sorted list if stable output matters.
- `pathlib.Path`: convert to string.
- Custom objects, file handles, sockets, generators, or exception instances: extract needed fields and convert to primitives.
- `float('nan')` or infinity: not standard JSON numbers; validate values before returning.

Normalization example:

~~~python
from datetime import datetime, timezone
from pathlib import Path

result = {
    'path': str(Path('/var/lib/example/state.json')),
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'items': sorted({'alpha', 'beta'}),
    'healthy': True,
    'retry_after_seconds': None,
}
module.exit_json(changed=False, **result)
~~~

**Never return an arbitrary Python object hoping callbacks will figure it out.** Keep returned data compact, schema-stable, and relevant to the module's contract. In particular, never return full logs or snapshots containing secrets when only health status is needed.

### Why valid JSON can still violate the contract

A `port` field returned as the string `"8080"` serializes cleanly to JSON, yet downstream playbooks expect an integer. Document and test your schema, and avoid changing types across versions. Do not confuse "serializable" with "semantically valid contract."

## 6. Organizing a custom module's source code

In a standard Ansible project:

~~~text
lab-automation/
├── library/
│   └── lab_marker.py
├── inventories/
│   └── lab.ini
└── verify-marker.yml
~~~

`library/` stores **local custom modules**; `verify-marker.yml` sits at the project root so Ansible finds the modules easily. Inside a collection, the layout differs:

~~~text
ansible_collections/acme/infra/
└── plugins/
    └── modules/
        └── lab_marker.py
~~~

When packaged in a collection, invoke via the **FQCN** `acme.infra.lab_marker` and adhere to collection versioning, documentation, and testing standards. The path `acme/infra` is illustrative.

**Do not confuse custom modules with action plugins:** Python modules execute via module transport on the managed node (or delegated host), whereas action plugins execute on the controller. Architecture and result emission differ; the example in this lesson is a Python module using `AnsibleModule`.

### Structural guidelines

- Module filenames use lowercase and underscores, e.g., `lab_marker.py`.
- The top of the Python module includes a proper shebang, `DOCUMENTATION`, `EXAMPLES`, `RETURN` blocks, and imports.
- Primary logic lives in `main()`, invoked under `if __name__ == '__main__':`.
- A module should do **one clear job**, not replace an entire role or deployment script.
- Accept inputs via `argument_spec`, never parsing `sys.argv` manually like a standalone CLI script.
- Use `AnsibleModule` helpers and convert I/O errors into structured JSON failures.

## 7. Complete example: module managing a non-secret marker file

Lab problem: create or update a text file containing `label=<value>\n` inside a **learner-controlled directory**. The module will:

1. Accept only an absolute `path` and a short alphanumeric `label`.
2. Read existing content (if present), refusing to follow a symlink at the target file.
3. Compare current content against desired content.
4. Return `changed=False` if already matching.
5. In check mode, **write nothing**, yet return predicted `changed=True` if a write would occur.
6. When writing is needed, use a temp file and Ansible's atomic move helper.
7. On failure, call `fail_json` with `msg` and `error_code`, never leaking tracebacks to stdout.
8. Return structured fields: `previous`, `desired_sha256`, `would_change`, `planned`, `path`.

**Learning disclaimer:** This module is intentionally narrow. Production file management requires handling owner/group, mode, SELinux context, attributes, parent directory symlinks, concurrency, backups, and rollbacks. Prefer `ansible.builtin.copy` or `template` for real tasks rather than rebuilding a file module.

### 7.1. `library/lab_marker.py`

~~~python
#!/usr/bin/python
# -*- coding: utf-8 -*-

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: lab_marker
short_description: Manage a non-secret marker file in a trusted lab directory
description:
  - Writes a short marker label to a regular file.
  - This is a learning example for exit_json and fail_json.
  - Use ansible.builtin.copy for production file management.
options:
  path:
    description:
      - Absolute marker path in a directory controlled by the lab user.
    type: path
    required: true
  label:
    description:
      - Non-secret identifier containing letters, digits, underscore, dot or dash.
    type: str
    required: true
author:
  - Ansible training example
'''

EXAMPLES = r'''
- name: Maintain one lab marker
  lab_marker:
    path: /home/learner/lab-state/marker.txt
    label: release_001
  register: marker_result
'''

RETURN = r'''
path:
  description: Marker path checked by the module.
  type: str
  returned: success
  sample: /home/learner/lab-state/marker.txt
previous:
  description: Observed state before a possible change.
  type: dict
  returned: success
  contains:
    exists:
      description: Whether the file existed before the task.
      type: bool
      returned: success
      sample: false
    sha256:
      description: SHA-256 of the previous file, or null when missing.
      type: str
      returned: success
      sample: null
desired_sha256:
  description: SHA-256 of the requested content.
  type: str
  returned: success
  sample: 99aabbcc
would_change:
  description: Whether existing content differed from the requested content.
  type: bool
  returned: success
  sample: true
planned:
  description: Whether a change was predicted but skipped in check mode.
  type: bool
  returned: success
  sample: false
'''

import hashlib
import os
import re
import stat
import tempfile

from ansible.module_utils.basic import AnsibleModule


def checksum(data):
    """Return an ASCII SHA-256 digest for a byte string."""
    return hashlib.sha256(data).hexdigest()


def read_existing(module, path):
    """Read only a regular file; do not follow a symlink at the final path."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Cannot inspect marker.',
            path=path,
            error_code=exc.errno,
        )

    if not stat.S_ISREG(st.st_mode):
        module.fail_json(
            changed=False,
            msg='Destination exists but is not a regular file.',
            path=path,
            error_code='INVALID_FILE_TYPE',
        )

    try:
        with open(path, 'rb') as stream:
            return stream.read()
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Cannot read marker.',
            path=path,
            error_code=exc.errno,
        )


def write_atomically(module, path, content):
    """Write a temporary file in the same directory, then move it."""
    parent = os.path.dirname(path)
    temp_path = None

    try:
        fd, temp_path = tempfile.mkstemp(
            prefix='.lab-marker-',
            dir=parent,
        )
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        # Ansible utility can preserve target attributes/context where possible.
        module.atomic_move(temp_path, path)
    except OSError as exc:
        module.fail_json(
            changed=False,
            msg='Cannot write marker to the specified path.',
            path=path,
            error_code=exc.errno,
        )
    finally:
        if temp_path is not None and os.path.lexists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def main():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='path', required=True),
            label=dict(type='str', required=True),
        ),
        supports_check_mode=True,
    )

    path = module.params['path']
    label = module.params['label']

    if not os.path.isabs(path):
        module.fail_json(
            changed=False,
            msg='path must be an absolute path.',
            error_code='INVALID_PATH',
        )

    if re.fullmatch(r'[A-Za-z0-9_.-]{1,48}', label) is None:
        module.fail_json(
            changed=False,
            msg='label must consist of 1..48 letters, digits, _, . or -.',
            error_code='INVALID_LABEL',
        )

    parent = os.path.dirname(path)
    if not os.path.isdir(parent):
        module.fail_json(
            changed=False,
            msg='Parent directory does not exist; create it first with the file module.',
            path=path,
            error_code='PARENT_MISSING',
        )

    previous_content = read_existing(module, path)
    desired_content = ('label=' + label + '\n').encode('utf-8')
    needs_change = previous_content != desired_content

    result = dict(
        path=path,
        previous=dict(
            exists=previous_content is not None,
            sha256=(
                checksum(previous_content)
                if previous_content is not None else None
            ),
        ),
        desired_sha256=checksum(desired_content),
        would_change=needs_change,
        planned=bool(module.check_mode and needs_change),
    )

    if not needs_change:
        module.exit_json(
            changed=False,
            msg='Marker is already in the desired state.',
            **result
        )

    if module.check_mode:
        module.exit_json(
            changed=True,
            msg='Check mode: marker would be updated.',
            **result
        )

    write_atomically(module, path, desired_content)

    module.exit_json(
        changed=True,
        msg='Marker updated.',
        **result
    )


if __name__ == '__main__':
    main()
~~~

### 7.2. Notable design details in this module

- `argument_spec` defines inputs; `type='path'` and `type='str'` let Ansible check/normalize data within its scope.
- `supports_check_mode=True` permits calling the module under `--check`, while **the module's own code** guarantees zero writes on the check-mode branch.
- `read_existing()` returns bytes or `None` without forwarding entire file contents to the caller, minimizing unnecessary output.
- `os.lstat` avoids following symlinks at the **final path component**, yet **does not eliminate all symlink races** or untrusted parent directories; run only in trusted lab directories.
- `checksum` uses SHA-256 for content comparison without putting file contents into results or diffs.
- `needs_change` drives both check mode and apply. In check mode, `changed=True` means **predicted**, with `planned=True` explicitly noting no change was written.
- `module.atomic_move` is preferred for file replacement, though this example does not fully manage owner, mode, or security labels; do not replace official file modules.
- `error_code` is a module-defined field; here it holds either an OS `errno` integer or a business string—never build automation expecting mixed types like this. In production, **standardize on a uniform schema** (e.g., `error_code` is always a string).
- `module.exit_json` and `module.fail_json` exit the module; success and failure paths do not need extra `sys.exit` or `print` calls.

### 7.3. A technical limitation to understand

The demo code checks file type before writing, leaving a potential **race condition** if the path resides inside a directory controlled by untrusted users. It also omits full permission, backup, and filesystem symlink policies. Production modules must handle these or rely on existing modules. Never use this demo to manage production credentials or world-writable directories.

## 8. Running the module and verifying results via playbook

Create a private directory **for the lab only**:

~~~bash
mkdir -p .lab-state
chmod 0700 .lab-state
~~~

Place `verify-marker.yml` alongside `library/`:

~~~yaml
---
- name: Verify custom module contract in lab
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    marker_path: "{{ playbook_dir }}/.lab-state/marker.txt"

  tasks:
    - name: Set marker to desired state
      lab_marker:
        path: "{{ marker_path }}"
        label: release_001
      register: marker_result

    - name: Verify module return schema
      ansible.builtin.assert:
        that:
          - marker_result.path == marker_path
          - marker_result.desired_sha256 | length == 64
          - marker_result.previous is mapping
          - marker_result.would_change is boolean
          - marker_result.planned is boolean
          - marker_result.planned == (ansible_check_mode and marker_result.would_change)
        fail_msg: "Custom module returned a result violating its contract."

    - name: Read actual file after apply
      ansible.builtin.stat:
        path: "{{ marker_path }}"
        checksum_algorithm: sha256
      register: marker_stat
      when: not ansible_check_mode

    - name: Confirm post-apply checksum matches desired
      ansible.builtin.assert:
        that:
          - marker_stat.stat.isreg | default(false)
          - marker_stat.stat.checksum == marker_result.desired_sha256
        fail_msg: "Filesystem marker does not match module result."
      when: not ansible_check_mode
~~~

In check mode, no file is written, so **post-apply state verification is skipped**. `marker_result.planned` indicates a predicted change, not that the file exists on disk.

### Lab execution commands

~~~bash
# 1. Inspect local module docs if toolchain is installed
ansible-doc -t module -M ./library lab_marker

# 2. Syntax-check playbook; applies nothing to managed nodes
ansible-playbook -i 'localhost,' verify-marker.yml --syntax-check

# 3. Simulate when file is missing or content differs
ansible-playbook -i 'localhost,' verify-marker.yml --check

# 4. Apply for real inside user-owned lab directory
ansible-playbook -i 'localhost,' verify-marker.yml

# 5. Re-run to verify idempotence
ansible-playbook -i 'localhost,' verify-marker.yml
~~~

The first apply should report `changed=True`; the second run with the file already matching should report `changed=False`. To test another marker, change `label` in the lab playbook and run `--check` followed by apply. **Do not run demo commands against production hosts**: the example targets `localhost` and does not implement production-grade file management.

### What does `register` data look like?

Structural example (actual checksum values will vary):

~~~json
{
  "changed": false,
  "msg": "Marker is already in the desired state.",
  "path": "/home/learner/lab-state/marker.txt",
  "previous": {
    "exists": true,
    "sha256": "<actual-sha256>"
  },
  "desired_sha256": "<actual-sha256>",
  "would_change": false,
  "planned": false
}
~~~

This JSON is an **illustrative schema**: the two `<actual-sha256>` placeholders represent 64-character hex digests produced at runtime. Ansible may append common fields such as `failed` or `invocation`.

## 9. Distinguishing `changed`, `failed`, `rc`, and `msg`

These four concepts are frequently confused:

| Field | Question answered |
|---|---|
| `changed` | Did state change, or **would it change in check mode**? |
| `failed` | Is the task considered failed? |
| `rc` | What exit code did a specific subprocess return? |
| `msg` | What should a human understand happened? |

If a module invokes an external executable:

~~~python
rc, stdout, stderr = module.run_command(
    ['/usr/bin/some-tool', '--status']
)

if rc != 0:
    module.fail_json(
        changed=False,
        msg='Failed to retrieve status from helper tool.',
        rc=rc,
        error_code='STATUS_QUERY_FAILED',
    )

module.exit_json(
    changed=False,
    msg='Status retrieved successfully.',
    rc=rc,
    status='ready',
)
~~~

This snippet **only illustrates control flow**, is not a standalone runnable module, and `some-tool` is an example path. Pass an argv list rather than building shell command strings. Never return raw `stderr`/`stdout` unfiltered if they could contain secrets, tokens, sensitive hostnames, or credentials.

**`rc != 0` by itself does not turn `exit_json` into a failure.** Calling `exit_json(changed=False, rc=17)` declares the module succeeded despite an internal command error. Use `fail_json` for real failures, or explicitly document why a non-zero return code represents normal business status (e.g., a search command returning `1` when no matches exist).

### State matrix

| Situation | Method | `changed` | Meaning |
|---|---|---|---|
| Already in desired state | `exit_json` | `false` | No operation needed |
| Applied successfully | `exit_json` | `true` | State actually changed |
| Check mode predicts change | `exit_json` | `true` | No actual write performed |
| Read-only check | `exit_json` | `false` | Returned data only |
| Invalid input | `fail_json` | `false` | Failed before any side effects |
| I/O error before writing | `fail_json` | Usually `false` | Desired state not achieved |
| Error after partial change | `fail_json` | Must reflect reality if known | May require rollback/investigation |

### When failure occurs **after** a change

If a module successfully created resource A and then failed creating resource B, **never report `changed=False` just to keep output tidy**. Return `fail_json(changed=True, msg=..., partial=True, ...)` if state changed and you know it. Also avoid claiming everything finished: return IDs/resources created so far and rollback status when verified.

Conceptual example:

~~~python
created = []

try:
    created.append(create_resource_a())
    create_resource_b()
except KnownProvisioningError as exc:
    module.fail_json(
        changed=bool(created),
        msg='Could not complete provisioning sequence.',
        partial=bool(created),
        created_ids=created,
        error_code='PROVISIONING_FAILED',
    )
~~~

`KnownProvisioningError` and the `create_resource_*` functions are **pseudocode**, not built-in APIs. In production, prefer transactions/rollbacks or idempotent designs so subsequent runs heal partial states.

## 10. Why avoid `print`, `sys.exit`, or uncaught tracebacks?

Ansible expects **JSON on stdout** from a module. The following are **design bugs**:

~~~python
# WRONG: pollutes stdout before Ansible parses JSON.
print('Processing...')
module.exit_json(changed=False, msg='Done')

# WRONG: bare exit code lacks the module JSON contract.
if not valid:
    sys.exit(2)

# WRONG: exposes unnecessary traceback for an expected business error.
if not valid:
    raise RuntimeError('Invalid operation')
~~~

Instead, write:

~~~python
if not valid:
    module.fail_json(
        msg='Invalid parameter; check declared values.',
        changed=False,
        error_code='INVALID_ARGUMENT',
    )

module.exit_json(
    changed=False,
    msg='Validation complete.',
    valid=True,
)
~~~

**Warning:** Writing arbitrary messages to `stderr` is not guaranteed safe either; under certain execution paths, stderr gets merged with output when Ansible parses results, corrupting the JSON. Use Ansible's logging/warning APIs or sanitized result messages as appropriate.

An unhandled exception triggers an Ansible module failure, but yields poor diagnostics for users. Catch expected errors (missing resources, API rejections, permission denials) and invoke `fail_json`.

## 11. Returning structured errors without leaking secrets

A good failure payload helps both **humans** and **automation**:

~~~python
module.fail_json(
    changed=False,
    msg='HTTP API rejected the configuration change request.',
    error_code='API_PERMISSION_DENIED',
    operation='update',
    resource_name='lab-service',
    http_status=403,
    retryable=False,
)
~~~

This is a conceptual example for an API module, not tied to a real service. `error_code`, `operation`, `resource_name`, `http_status`, and `retryable` form a **custom module schema**; document them so playbooks never have to parse text in `msg`.

### Patterns that leak secrets

~~~python
# AVOID: embedding credentials inside msg.
module.fail_json(msg='Invalid API token: ' + token)

# AVOID: returning full request including Authorization header.
module.fail_json(msg='API failed', request_headers=request_headers)

# AVOID: returning raw response body that might contain secrets.
module.fail_json(msg='API failed', response_body=raw_body)
~~~

Prefer **non-sensitive fields** like `status_code`, business error codes, operation types, retryable flags, and log-safe resource names. Also consider URLs, hostnames, paths, and internal IDs, as they can be sensitive in certain environments.

### `no_log` operates at two distinct layers

**Argument-level masking** inside a custom module:

~~~python
module = AnsibleModule(
    argument_spec=dict(
        api_token=dict(type='str', required=True, no_log=True),
        name=dict(type='str', required=True),
    )
)
~~~

This tells `AnsibleModule` that `api_token` is sensitive and must be protected in Ansible-controlled outputs. Starting in `ansible-core 2.22`, secret masking in modules and outputs improved compared to older versions; never rely on identical masking behavior across all versions.

**Task-level output suppression** in a playbook:

~~~yaml
- name: Call custom module using credential
  acme.infra.example_api:
    name: demo
    api_token: "{{ vault_api_token }}"
  register: api_result
  no_log: true
~~~

`no_log: true` hides standard task output, but **does not prevent module code from using the token in memory** or sending it out via subprocesses. An untrusted module has full access to whatever parameters you hand it. Controlling code provenance, collection versions, runners, and network permissions is just as critical as masking.

### Never include full tracebacks in default output

`fail_json(exception=traceback...)` can aid debugging and usually appears only at high verbosity, yet tracebacks may still expose paths, environment details, or sensitive values. Restrict it to approved diagnostic workflows with sanitization and log access controls. For expected errors, a concise message and error code suffice.

## 12. Check mode: predicting changes without applying them

When a module declares `supports_check_mode=True`, clearly separate:

- **Observing current state**.
- **Computing desired state**.
- **Predicting changes**.
- **Applying changes** only when not in check mode.

Flow pattern:

~~~python
module = AnsibleModule(
    argument_spec=dict(name=dict(type='str', required=True)),
    supports_check_mode=True,
)

current = inspect_state(module.params['name'])
desired = 'present'
needs_change = current != desired

if module.check_mode:
    module.exit_json(
        changed=needs_change,
        msg='Simulated only; not applied.',
        before=current,
        desired=desired,
        planned=needs_change,
    )

if needs_change:
    apply_state(module.params['name'], desired)

module.exit_json(
    changed=needs_change,
    msg='State reconciled.',
    before=current,
    desired=desired,
    planned=False,
)
~~~

`inspect_state` and `apply_state` are **illustrative functions**, not built-in APIs. Real modules must handle exceptions and partial failures via `fail_json`.

**Common mistake:** returning `changed=False` in check mode simply because "nothing was written." That prevents Ansible from predicting pending changes. A proper check-mode module returns **predicted `changed`** based on current vs desired state while causing zero side effects.

### When a module cannot reliably simulate changes

Sometimes outcomes cannot be accurately predicted before applying, such as APIs determining results post-transaction. In those cases, document the check-mode limitation and avoid returning `changed=False` as a guarantee of "no changes." Consider splitting out an inspect step or flagging uncertainty in the predicted state.

## 13. Diff: providing before/after without leaking data

Ansible offers the standard `diff` field for `--diff` when supported by a module. Common structure:

~~~json
{
  "changed": true,
  "diff": {
    "before": "port=8080\n",
    "after": "port=8081\n"
  }
}
~~~

This example contains no secrets. For configuration modules, diffs add high value, provided:

- **Never return a diff** containing passwords, API tokens, private keys, sensitive certificates, or decrypted Vault contents.
- Never assume `--diff` runs only in check mode: it also prints data during real applies.
- `diff` must reflect verifiable facts; never fabricate "before/after diffs" if the module only roughly estimates changes.
- For API objects, return a normalized/sanitized structure rather than raw responses.
- If data cannot be safely printed, omit diff and document why.

In the lab marker module, only `previous.sha256` and `desired_sha256` are returned instead of full file content, intentionally reducing output exposure. Note that SHA-256 does not protect low-entropy secrets; **never expose checksums of passwords or tokens** if that could create a guessing oracle.

## 14. `DOCUMENTATION`, `EXAMPLES`, and `RETURN` metadata

Do not return custom fields and leave users guessing their meaning. A reusable module should provide:

| Section | What to describe |
|---|---|
| `DOCUMENTATION` | Purpose, options, types, required/default, choices, constraints, notes, requirements |
| `EXAMPLES` | Invoking the module with valid inputs, states, and check mode if applicable |
| `RETURN` | Field name, type, `returned` condition, description, and `sample` for each field |
| Code | Must actually uphold everything promised in the docs |

Simple `RETURN` example:

~~~python
RETURN = r'''
resource:
  description: Observed resource state.
  returned: success
  type: dict
  contains:
    name:
      description: Resource name.
      returned: success
      type: str
      sample: lab-service
    exists:
      description: Whether the resource exists.
      returned: success
      type: bool
      sample: true
retryable:
  description: Whether a failure may be retried.
  returned: failure
  type: bool
  sample: false
'''
~~~

**`RETURN` is a YAML docstring**, not code causing Python to emit fields automatically. Documenting `retryable` without passing it to `fail_json` makes the docs inaccurate; returning `resource` with inconsistent types breaks consumers at runtime. Use unit/integration tests to keep the contract and docs in sync.

When publishing in a collection, use FQCNs and follow collection documentation fragment, source, and test standards. For local module `library/lab_marker.py`, inspect docs via `ansible-doc -t module -M ./library lab_marker` (ensuring proper toolchain and path).

## 15. `register` and tasks consuming results

Structured returns keep playbook conditionals independent of raw text parsing:

~~~yaml
- name: Fetch state from custom module
  acme.infra.resource_info:
    name: lab-service
  register: resource_info

- name: Verify returned state
  ansible.builtin.assert:
    that:
      - resource_info.resource is mapping
      - resource_info.resource.exists | bool
    fail_msg: "Resource does not meet requirements."
~~~

`acme.infra.resource_info` is a **hypothetical module** for illustration, not a built-in module. The `resource` field is defined by the custom module. In our lab, you use `marker_result.previous`, `marker_result.would_change`, and `marker_result.desired_sha256`.

### `failed_when` and `changed_when` should not mask module bugs

~~~yaml
# WRONG: may hide critical failure signals.
- name: Call module and ignore all errors
  acme.infra.example_action:
    name: sample
  register: action_result
  failed_when: false
~~~

When a module invokes `fail_json` for good reason, setting `failed_when: false` carelessly in a playbook breaks the contract. Similarly, forcing `changed_when: false` on a module that modifies config prevents handlers from firing and skews audit reports.

Use these directives **deliberately** when controlling result semantics—for example, a tool returning `rc=1` for "not found" when absence is normal. Even better, update the custom module to classify success/failure properly at the source.

### `block`/`rescue` and error results

~~~yaml
- name: Attempt operation that may fail
  block:
    - name: Call custom module
      acme.infra.example_action:
        name: sample
  rescue:
    - name: Log failure safely
      ansible.builtin.debug:
        msg: >-
          Task failed; inspect security logs and business error codes
          before proceeding.
~~~

`rescue` handles **task failed** states in playbook flow, but is not a guaranteed rollback mechanism. On connection drops (`UNREACHABLE`), tasks do not behave like ordinary failures; for partial changes, implement true transactions or recovery procedures.

## 16. Testing the module across all result branches

A custom module must be tested for **both success and failure**, not just happy paths.

| Lab marker case | Expected return | File state |
|---|---|---|
| File absent, apply valid label | `exit_json(changed=True, planned=False)` | Created |
| Re-run with same label | `exit_json(changed=False, planned=False)` | Untouched |
| File exists with different label | `exit_json(changed=True)` | Content replaced |
| Check mode, file absent | `exit_json(changed=True, planned=True)` | Not created |
| Check mode, file matches | `exit_json(changed=False, planned=False)` | Unchanged |
| Label has newline or disallowed chars | `fail_json(error_code='INVALID_LABEL')` | Unchanged |
| Relative `path` | `fail_json(error_code='INVALID_PATH')` | Unchanged |
| Parent directory missing | `fail_json(error_code='PARENT_MISSING')` | Not created |
| Destination is symlink or directory | `fail_json(error_code='INVALID_FILE_TYPE')` | Not replaced |
| Unreadable file / I/O error | `fail_json(error_code=errno)` | Investigate permissions/FS |
| Input rejected by Ansible parser due to type | `AnsibleModule` validation error | Never reaches apply logic |

### Idempotency testing

Run the lab playbook twice with identical inputs, then inspect the recap:

- First run when marker is absent: **one changed task**.
- Second run: `lab_marker` must report **ok/changed=False**.
- If an external tool edits the file, the third run detects drift and updates it because the module compares **current state** against **desired content**.

Never write unit tests checking only that `msg` contains a specific word. Assert `changed` is boolean, `previous.exists` is boolean, checksum formats are valid, error codes match, and the real filesystem stays untouched in check mode.

### Unit testing: mocking `exit_json`/`fail_json`

In Python unit tests, these two methods terminate the module, making them awkward to invoke like ordinary functions. Ansible docs recommend mocking them to **raise test exceptions** carrying the result dictionary:

~~~python
# Unit test PSEUDOCODE; not a standalone runnable test.
class AnsibleExitJson(Exception):
    pass

class AnsibleFailJson(Exception):
    pass

def fake_exit_json(self, **kwargs):
    raise AnsibleExitJson(kwargs)

def fake_fail_json(self, **kwargs):
    raise AnsibleFailJson(kwargs)

# monkeypatch AnsibleModule.exit_json / fail_json in a test fixture,
# inject mock module arguments, and assert data attached to the exception.
~~~

When writing real tests, use `pytest` and Ansible/collection test utilities, prepare arguments via appropriate helpers, and patch at the exact import path. Cover no-change, predicted-change, actual-change, and expected-failure paths.

## 17. Testing and CI for modules in collections

A module meant for long-term use should pass multiple verification stages:

~~~mermaid
flowchart LR
    A["Module .py source"] --> B["Python syntax + static checks"]
    B --> C["ansible-test sanity / docs checks"]
    C --> D["Unit tests: success + failure"]
    D --> E["Integration: localhost/lab target"]
    E --> F["--check + idempotence + error cases"]
    F --> G["Review secret masking / return schema"]
    G --> H["Release tested collection/EE"]
~~~

Common commands:

~~~bash
# Check Python syntax; run in authorized lab repo
python3 -m py_compile library/lab_marker.py

# Syntax-check playbook calling module (applies no config)
ansible-playbook -i 'localhost,' verify-marker.yml --syntax-check

# Run preflight and verify check mode in lab
ansible-playbook -i 'localhost,' verify-marker.yml --check
~~~

For modules in a collection, run `ansible-test sanity`, `ansible-test units`, and `ansible-test integration` per the layout and tooling versions supported by the collection. **Do not assume `ansible-test` runs out-of-the-box from arbitrary project folders containing `library/`**: the tool expects a collection/source-tree layout.

### Lint and documentation standards

- YAML inside `DOCUMENTATION` and `RETURN` must be valid.
- Options in `DOCUMENTATION` must match `argument_spec`.
- Every result field consumed by playbooks should specify type, description, and when it is returned.
- Error messages must be meaningful, never raw stacktraces.
- Include tests for invalid inputs, specific exceptions, and permission/network errors.
- Execute tests across all Python/ansible-core versions in the project's support matrix.
- Release EEs/collections only from trusted pipelines; unreviewed PRs must never access Vault passwords or production credentials.

## 18. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `print("OK")` before `exit_json` | Breaks JSON output | Use Ansible's return API exclusively |
| Calling `sys.exit(0)` without JSON | Breaks result contract | Use `module.exit_json(...)` |
| `raise RuntimeError` for expected errors | Hard-to-parse tracebacks, potential leaks | Catch specific exceptions and call `fail_json(msg=...)` |
| Returning `changed=True` on every run | Non-idempotent, triggers handlers needlessly | Compare current vs desired state |
| Mutating files/APIs in check mode | Violates dry-run, causes unintended changes | Branch on `module.check_mode` before side effects |
| Always returning `changed=False` in check mode | Loses change prediction | Compute `needs_change` and return predicted value |
| Returning Python `set`, `Path`, or objects | Serialization crashes or unstable contracts | Convert to dict/list/string/primitives |
| Returning text only in `msg` | Playbooks forced to parse error strings | Add typed fields with a stable schema |
| Calling `exit_json(rc=1)` on actual failure | Task may falsely report success | Switch to `fail_json` |
| Unfiltered `fail_json(msg=str(exception))` | May leak paths, tokens, API bodies | Use safe messages and `error_code` |
| Returning raw `stdout`/`stderr` or diff | Secret leaks and bloated logs | Filter/truncate; suppress if sensitive |
| `no_log` only in playbook while module logs secrets | Leaks via API loggers or side channels | Set `no_log` on arguments and control module/runtime logging |
| `RETURN` documents nonexistent fields | Breaks consumer contracts | Test result schema against docs |
| Habitually using `ignore_errors: true` | Masks critical failures | Classify causes and handle properly inside module |
| Custom file module needlessly replacing `copy`/`template` | Added code and maintenance risk | Prefer built-in modules |
| Mixing strings and integers in `error_code` | Hard for automation to handle | Standardize on a consistent business error code type |
| Returning huge payloads from hundreds of hosts | Callback/CI memory and log bloat | Return summaries, pagination, or references |

## 19. Security at the module/controller boundary

Never treat a custom module as "just a small script." It can:

- Receive credentials decrypted by Ansible Vault.
- Run with `become: true` / administrator privileges on managed nodes.
- Call cloud APIs or external systems using tokens.
- Read files/configs from managed node filesystems.
- Return data to the controller where callbacks, logs, or CI artifacts persist results.

### Practical principles

1. **Least privilege:** grant only needed identity permissions; never run as root unless required.
2. **Trusted channel:** review module/collection code, pin versions, and run inside controlled Execution Environments.
3. **Validated inputs:** use `argument_spec` plus business validation; never let untrusted inputs pick privileged commands, paths, or URLs.
4. **No shell injection:** prefer `module.run_command([...])` with argv lists; avoid string command interpolation with untrusted data.
5. **Clean results:** keep tokens out of `msg`, `stdout`, `stderr`, `diff`, and tracebacks.
6. **Minimal data:** return only fields needed for downstream decisions; never dump raw API responses.
7. **Real check mode:** never invoke mutating APIs or write files when `module.check_mode` is true.
8. **CI controls:** never test unreviewed PR code on runners holding production secrets or network access.

`no_log: true` in a playbook mitigates output exposure, **not malicious or buggy module code accessing secrets in RAM**. Never supply production credentials to untrusted collections.

## 20. Hands-on exercises

### Exercise 1 — Returning state-inspection results

Create a `lab_health.py` module that only reads a state file and returns:

- `changed=False`.
- `healthy` as a boolean.
- `details` as a dictionary with `name` and `checked_at`.
- A short `msg` omitting file contents.

If the file does not exist, call `fail_json(msg=..., error_code='NOT_FOUND')`. Explain why `print` and `sys.exit` must not be used.

### Exercise 2 — Replacing text strings with a contract

A legacy module returned `"OK: web1 port=8080"` inside `msg`. Convert it to:

~~~json
{
  "changed": false,
  "resource": {
    "name": "web1",
    "port": 8080,
    "healthy": true
  },
  "msg": "Check completed."
}
~~~

Write a playbook using `register`/`assert` to read `resource.port` as an integer without parsing `msg`.

### Exercise 3 — Idempotence and check mode

For `lab_marker.py`, describe:

1. Output when the file is absent and `--check` runs.
2. Output on the first real apply.
3. Output when re-run with the same label.
4. Output when changing the label and running check mode.

Explain the difference between **predicted** and **executed** `changed`.

### Exercise 4 — Handling I/O errors

Suppose the directory exists but is read-only. Write a test checking that `fail_json` returns `msg`, `changed=False` (assuming no side effects occurred), and an appropriate error code. Why should tests avoid asserting exact raw exception text?

### Exercise 5 — Avoiding secret leaks

An API module uses `api_token` and receives responses that might echo the token. Fix it so that:

- `argument_spec` sets `no_log=True` for `api_token`.
- `fail_json` returns only `error_code`, `http_status`, and a safe message.
- The playbook task sets `no_log: true` if full output is sensitive.
- An integration test uses a fake secret and verifies output/logs exclude it.

### Exercise 6 — Partial changes

A module creates resource A successfully, then fails creating resource B. Design an error payload with honest `changed`, `partial`, and `created_ids`. Propose a transaction/rollback mechanism or how subsequent runs should heal the partial state.

### Exercise 7 — Schema and documentation

In `RETURN`, a `retryable` field is documented as `type: bool` and `returned: failure`. Write the code path calling `fail_json(retryable=False)`, check name/type consistency, and explain why documenting a field in a docstring does not cause the module to return it automatically.

### Exercise 8 — Identifying non-serializable results

A module calls:

~~~python
module.exit_json(
    changed=False,
    path=Path('/tmp/demo'),
    tags={'one', 'two'},
    checked_at=datetime.now(),
)
~~~

Identify the objects needing conversion to JSON primitives and rewrite using `str(path)`, `sorted(tags)`, and `datetime.isoformat()`.

### Review questions

1. When is `exit_json` used versus `fail_json`?
2. Does `fail_json` automatically signal failure to Ansible?
3. Why should results be dictionaries rather than single text strings?
4. What does `changed=True` mean in check mode?
5. Does `rc=1` inside `exit_json` cause a task to fail?
6. Why must you avoid `print()` for progress updates in Python modules?
7. Should `bytes` and `datetime` be returned directly?
8. Is `error_code` a mandatory field on every module?
9. Why does `no_log` not guarantee safety for unreviewed module code?
10. When should `diff` be returned and when should it be avoided?
11. How does `register` benefit from structured results?
12. If a module fails after making a partial change, how can `changed=False` mislead operators?
13. Do `DOCUMENTATION`, `EXAMPLES`, and `RETURN` control runtime logic?
14. Does a typical Python module run on the controller or managed node?
15. Why prefer built-in modules over writing a custom file-copy module?

**Answer hints:** (1) success/failure; (2) yes; (3) enables callbacks and reliable automation; (4) predicted change, not yet written; (5) no, must fail properly; (6) corrupts JSON stdout; (7) must convert to JSON types; (8) no, it is a custom business field; (9) code can still misuse secrets even if output is masked; (10) when data is non-sensitive and helpful; (11) downstream tasks consume fields directly; (12) hides side effects; (13) no, must stay synced via code/tests; (14) usually managed node unless delegated/local; (15) built-ins handle file edge cases, ACLs, and idempotence safely.

## 21. Summary

A good custom Ansible module does more than perform work—it provides a **structured result contract** informing the orchestrator of:

- **Success:** `module.exit_json(changed=..., msg=..., ...)`.
- **Failure:** `module.fail_json(msg=..., changed=..., error_code=..., ...)`.
- **State:** `changed` reflects actual mutations or **predicted changes in check mode**.
- **Data:** JSON-serializable dicts/lists/strings/booleans/numbers/nulls with a stable schema documented in `RETURN`.
- **Safety:** no stray text on stdout, no secrets/raw tracebacks/sensitive diffs, and never treating masking as defense against untrusted code.
- **Operations:** tested for idempotency, check mode, expected failures, post-partial-change errors, and postconditions in a lab.

Within `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, this forms the foundation for extending Ansible with custom modules that integrate seamlessly with inventory, roles, collections, Vault, CI/CD, and Automation Controller—keeping multi-host fleets consistent and easy to troubleshoot when errors occur.

## Official documentation

- [Ansible — Developing modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_general.html): `AnsibleModule` patterns, `exit_json`, `fail_json`, check mode, and doc blocks.
- [Ansible — Conventions, tips, and pitfalls](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_best_practices.html): JSON output, expected errors, avoiding print/stderr, and safe file handling.
- [Ansible — Common return values](https://docs.ansible.com/projects/ansible/latest/reference_appendices/common_return_values.html): `changed`, `failed`, `msg`, `rc`, `diff`, `stdout`, and `stderr`.
- [Ansible — AnsibleModule API](https://docs.ansible.com/projects/ansible/latest/api/index.html): `argument_spec`, `atomic_move`, and module utility methods.
- [Ansible — Module architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_program_flow_modules.html): parameter handling, secret masking, JSON returns, and module lifecycle.
- [Ansible — Unit Testing Ansible Modules](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units_modules.html): mocking `exit_json`/`fail_json` and asserting outputs in tests.
- [Ansible — Creating collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_creating.html): packaging modules in `plugins/modules` and collection docs.
- [Ansible — Testing Ansible](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing.html): `ansible-test` sanity, unit, and integration suites.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): semantics of change prediction and dry-run limits.
