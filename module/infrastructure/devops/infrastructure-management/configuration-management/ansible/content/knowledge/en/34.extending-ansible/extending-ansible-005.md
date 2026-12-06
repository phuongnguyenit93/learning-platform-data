# Designing Idempotent Modules with Check Mode Support

Ansible stands out for describing **desired state**: a playbook declares that a package is installed, a service is running, an account exists, or a cloud object has a specific configuration. However, when writing a **custom module**, the author must implement that principle manually. If a module rewrites the same file or calls an update API on every run, it may always report `changed: true`, forcing handlers to restart services, causing drift, or stripping CI/CD pipelines of predictable change reporting.

Two essential qualities are **idempotency** and **check mode support**. Idempotency ensures re-running the same request on an already-converged state produces no unnecessary mutations. Check mode lets operators **predict what needs to be done without performing mutating operations** when running with `--check`. A well-designed module must also report `changed` honestly, verify state, handle errors clearly, and never expose sensitive data in diffs or logs.

This lesson belongs to the **Extending Ansible** chapter of the infrastructure configuration automation module: inventory, connections, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, and pre-run checks across multiple hosts. The focus is on **designing the behavioral contract and implementing a testable custom module**, rather than simply setting `supports_check_mode=True` and assuming safety.

## 1. Learning objectives

After this lesson, you will be able to:

- Clearly state a module's **desired state**, **observed state**, **change conditions**, and **postconditions**.
- Distinguish idempotency from a module merely "not failing," and distinguish `changed: false` from genuinely having zero side effects.
- Use `AnsibleModule`, `argument_spec`, `supports_check_mode=True`, `module.check_mode`, `exit_json`, and `fail_json` in their proper roles.
- Structure logic into **observe → compare/plan → apply → verify**, sharing one comparison path between normal mode and check mode.
- Write an example Python module managing a small revision file on Linux with check mode, accurate `changed`, and bounded diff support.
- Build a test matrix covering create, update, no-op, check mode, permission errors, bad inputs, and repeated runs.
- Recognize API/cloud-specific challenges: race conditions, eventual consistency, ownership, secrets, and non-rollbackable actions.

## 2. The contract of a desired-state module

A desired-state module must answer four questions:

1. **What does the input request?** For example, "file `/etc/widget/revision` contains the exact approved SHA."
2. **What is the current state?** File is missing, exists and matches, or has different contents.
3. **Is a change actually needed?** If it already matches, return `changed: false` and do not rewrite.
4. **After applying, how do we know it succeeded?** Handle errors, validate results, or check postconditions appropriate to the resource type.

~~~text
Validated input
       |
       v
Observe current state
       |
       v
Normalize + compare with desired state
       |
   +---+--------------------------+
   |                              |
   v                              v
Already matches               Does not match
   |                              |
   v                              v
changed=false                 Check mode?
Write nothing                /          \
                           Yes            No
                            |               |
                            v               v
                      changed=true     Apply change
                      Write nothing         |
                                            v
                                     Verify / handle error
                                            |
                                            v
                                       changed=true
~~~

**Idempotency** does not mean "every run must return `changed: false`." Creating a resource the first time must report `changed: true`; the next run with identical inputs and untouched state becomes a no-op. When inputs change, the module must apply the appropriate update.

### 2.1. Formal state definition

Let `D` be the desired state, `S` the current state, and `F(D, S)` the result of applying the module.

- If `S` already satisfies `D`, then `F(D, S) = S`: no changes needed.
- If `S` does not yet satisfy `D`, the module moves `S` to `S'` satisfying `D`.
- On subsequent runs with the same `D`, `F(D, S') = S'`: no unintended side effects occur.

This is defined at the **observable behavior** level. When managing asynchronous APIs or systems with continuously shifting external metadata, explicitly state **which state fields the module owns**; never assume every byte of a resource must match the inputs.

### 2.2. Example: managing a revision marker

| Current state | Requested revision | Action | `changed` |
| --- | --- | --- | --- |
| File does not exist | `a1b2...` | Create file | `true` |
| File holds exact requested revision | Same revision | Do nothing | `false` |
| File holds old revision | New revision | Update file | `true` |
| Path is directory or out-of-contract symlink | Any | Stop with meaningful error | Never report success |
| Missing write permission when update needed | Any | Stop; never mask error | `failed` |

If a module always opens a file in write mode and then hardcodes `changed: false`, it is **not truly idempotent**: mtime may update, file watchers may fire, backup agents may snapshot a new copy, or ACLs/ownership may be altered.

## 3. What check mode is and is not

Users run:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure.yml --check
~~~

In check mode, a supporting module must **evaluate current state** and return predicted results **without performing mutating operations**. A module may return:

- `changed: false`: current state already matches; no change predicted.
- `changed: true`: current state does not match; running for real would modify it.
- `failed`: invalid input, unable to read state, or insufficient data to predict reliably.

**Do not overpromise:** check mode is not a sandbox or transaction engine. It does not replace staging, does not simulate all system side effects, and does not guarantee normal mode will succeed. Actual execution may differ from check mode due to drift, race conditions, network issues, API quotas, permissions, concurrent state, or secret values.

### 3.1. Idempotency and check mode are separate properties

| Module behavior | Normal mode | Check mode | Assessment |
| --- | --- | --- | --- |
| Skips state check, always writes | Always `changed=true` | May be skipped | Not idempotent |
| Compares state properly, writes only when needed | No-op when compliant | Unsupported | Idempotent, lacks prediction |
| Always reports `changed=false` despite silent writes | Changes masked | May cause side effects | Broken contract |
| Observes and compares; check mode predicts only | Writes only when needed | No writes, predicts changes | Design target |

### 3.2. `--diff` is distinct from `--check`

`--check` requests change simulation; `--diff` requests displaying differences where supported by the module. They can be combined:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure.yml --check --diff
~~~

A module may support check mode **without** diffs, or emit diffs only on certain operations. For custom modules, authors must decide **what to display, when, and whether it risks exposing secrets**.

Never treat diff output as sole proof that a change is safe: it shows predicted data differences, not that the service, network, or API will remain healthy post-apply.

## 4. Implementation architecture: observe → plan → apply → verify

### 4.1. Observe: read-only inspection

Gather only the state needed for management:

- File: existence, entry type, contents, permissions if owned by the module.
- Service: running status, enabled/disabled, managed settings.
- API resource: ID, existence, attributes included in the desired-state contract.
- Cloud object: region/account, identity, mutable fields, convergence status.

Reading **should not trigger mutations**. Note that some API GET requests create audit logs or alter caches; the goal is avoiding **mutations to the state the module manages**.

### 4.2. Normalize: strip irrelevant noise

Do not compare cloud JSON responses byte-for-byte if the API returns timestamps, access counters, or arbitrary array orderings. Identify the exact fields the module **manages**.

~~~yaml
# Conceptual data example; not a built-in Ansible schema
desired:
  name: widget-api
  replicas: 3
  labels:
    owner: platform

observed:
  id: srv-12345
  name: widget-api
  replicas: 3
  labels:
    owner: platform
  created_at: "2026-01-01T00:00:00Z"
  last_heartbeat: "2026-01-01T00:00:10Z"
~~~

Changing `created_at` and `last_heartbeat` should not trigger an update call. If the module owns only `name`, `replicas`, and the `owner` label, compare using a **projection** of those fields.

### 4.3. Plan: decide before acting

Structure the logic clearly:

~~~text
current = read_resource()
desired = normalize_and_validate(params)
needs_change = not equivalent(current, desired)

if not needs_change:
    return changed=false

if check_mode:
    return changed=true, planned_diff

apply()
verify()
return changed=true
~~~

This is **pseudocode**, not a runnable Ansible module. The critical point is that **normal mode and check mode use the exact same comparison**. Maintaining two separate state-calculation branches inevitably leads to drift between them over time.

### 4.4. Apply: write only what belongs to the contract

The apply step must avoid overwriting fields owned by other people or systems. For files, prefer atomic writes, proper permissions, and cleanup on failure. For APIs, use idempotency keys, preconditions/ETags, or read-after-write as supported by the service.

### 4.5. Verify: check after writing

After an API update, HTTP 200 may mean only **request accepted**, while actual state needs time to converge. After writing a file, verify no partial write occurred and final content matches expectations. For services, verify restarts/reloads and functionality via a post-check task.

**Separation of concerns:** a module should verify the resource it manages; the playbook/workflow orchestrates broader business checks, such as verifying a website still serves users.

## 5. Core API primitives for Python custom modules

Standard Python module pattern:

~~~python
from ansible.module_utils.basic import AnsibleModule

def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            state=dict(type="str", choices=["present", "absent"],
                       default="present"),
        ),
        supports_check_mode=True,
    )

    # Read state, compare, simulate or write as needed.
    module.exit_json(changed=False)

if __name__ == "__main__":
    main()
~~~

Key components:

| API / concept | Function | Remember |
| --- | --- | --- |
| `argument_spec` | Declare and validate inputs (type, required, default, choices, etc.) | Reject invalid input before mutating |
| `AnsibleModule(...)` | Module lifecycle controller object | Provides `params`, `check_mode`, `exit_json` |
| `supports_check_mode=True` | Tells engine the module handles check mode | **Insufficient** if your code still writes |
| `module.check_mode` | Indicates whether the current run is in check mode | Must be checked **before** any mutation |
| `module.exit_json(changed=...)` | Return success per module protocol | `changed` must accurately reflect actions |
| `module.fail_json(msg=...)` | Return structured failure | Never hide errors behind `changed=false` |
| `diff={before, after}` | Describe before/after differences where appropriate | Never emit secret contents |
| `no_log` (in argument spec/task) | Restrict display of sensitive fields | Does not replace end-to-end security |

When `supports_check_mode=False`, Ansible normally **skips the module** during `--check`; a skipped result is not proof of zero changes. Setting `supports_check_mode=True` means the author **takes responsibility for blocking writes** and returning accurate predictions.

## 6. Hands-on example: revision marker module

Let's write a lab module named `release_marker` ensuring `/var/tmp/widget-revision` contains an exact lowercase 40-hex-character Git commit SHA followed by a trailing newline.

**Explicit contract:**

- Inputs: `path` as an absolute path, `revision` as a 40-hex-character SHA-1 (e.g., Git SHA-1; projects using SHA-256 object format must adapt the contract).
- If file is missing: predicted create.
- If content differs from normalized revision: predicted update.
- If content already matches: no-op, leaving mtime/ownership untouched.
- In check mode: read and compare, **never create, modify, or delete files**.
- On apply: atomically replace the file inside the same directory.
- If path is a symlink, directory, or invalid input: fail instead of traversing or guessing.

This is a **Linux/Unix POSIX learning example**, not a complete production file-management module. For real file management, `ansible.builtin.copy`, `template`, and `file` are safer, fuller, and easier to maintain. Write custom modules only when built-ins cannot express the resource logic.

### 6.1. Lab directory layout

~~~text
ansible-module-lab/
├── inventory/
│   └── hosts.yml
├── library/
│   └── release_marker.py
└── playbooks/
    └── marker.yml
~~~

Modules in `library/` are discovered via project config or `ANSIBLE_LIBRARY`. Moving to production, package modules into a **collection** with FQCNs, documentation, and dedicated tests rather than copying unversioned custom scripts across repositories.

### 6.2. Writing the Python module

Contents of `library/release_marker.py`:

~~~python
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: release_marker
short_description: Manage a plain Git revision marker in a local file
description:
  - Ensure a file contains exactly one normalized 40-character revision.
  - Illustrates idempotency and check mode on POSIX targets.
options:
  path:
    description: Absolute path of the dedicated marker file.
    type: path
    required: true
  revision:
    description: Git SHA-1 revision (40 hexadecimal characters).
    type: str
    required: true
'''

EXAMPLES = r'''
- name: Record revision in a dedicated marker file
  release_marker:
    path: /var/tmp/widget-revision
    revision: 0123456789abcdef0123456789abcdef01234567
'''

RETURN = r'''
path:
  description: Managed path.
  returned: always
  type: str
revision:
  description: Normalized requested revision.
  returned: always
  type: str
'''

import os
import re
import stat
import tempfile
from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type="path", required=True),
            revision=dict(type="str", required=True),
        ),
        supports_check_mode=True,
    )

    path = module.params["path"]
    supplied_revision = module.params["revision"]

    if not isinstance(path, str) or not os.path.isabs(path):
        module.fail_json(msg="path must be absolute")

    if not re.fullmatch(r"[0-9a-fA-F]{40}", supplied_revision):
        module.fail_json(msg="revision must be 40 hex characters")

    revision = supplied_revision.lower()
    desired_text = revision + "\n"
    desired_bytes = desired_text.encode("ascii")
    parent = os.path.dirname(path)

    if not os.path.isdir(parent):
        module.fail_json(msg="parent directory does not exist", path=path)

    # A symlink (including a broken one) is outside this module's contract.
    exists = os.path.lexists(path)
    if exists and (os.path.islink(path) or not os.path.isfile(path)):
        module.fail_json(msg="path is not a regular file", path=path)

    old_stat = None
    previous = None
    if exists:
        try:
            old_stat = os.stat(path)
            with open(path, "rb") as stream:
                previous = stream.read()
        except OSError as exc:
            module.fail_json(msg="cannot read existing marker: %s" % exc,
                             path=path)

    needs_change = previous != desired_bytes
    result = dict(path=path, revision=revision)

    if not needs_change:
        module.exit_json(changed=False, **result)

    # This diff contains only a non-secret marker. Never expose secret data.
    diff = dict(
        before=previous.decode("utf-8", errors="replace")
               if previous is not None else "",
        after=desired_text,
    )

    if module.check_mode:
        module.exit_json(changed=True, diff=diff, **result)

    # For demonstration: create a temporary file in the same directory.
    temp_path = None
    try:
        fd, temp_path = tempfile.mkstemp(
            prefix=".release-marker-", dir=parent
        )
        with os.fdopen(fd, "wb") as stream:
            stream.write(desired_bytes)
            stream.flush()
            os.fsync(stream.fileno())

        if old_stat is not None:
            os.chmod(temp_path, stat.S_IMODE(old_stat.st_mode))
            os.chown(temp_path, old_stat.st_uid, old_stat.st_gid)
        else:
            os.chmod(temp_path, 0o644)

        os.replace(temp_path, path)
        temp_path = None
    except OSError as exc:
        module.fail_json(msg="cannot update marker: %s" % exc,
                         path=path)
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    module.exit_json(changed=True, diff=diff, **result)


if __name__ == "__main__":
    main()
~~~

### 6.3. Why the code is structured this way

1. **Validate inputs first:** prevent arbitrary SHAs, relative paths, or missing parent directories from causing unpredictable outcomes.
2. **Observe first:** `os.path.lexists` detects symlinks even if dangling. This module refuses to follow symlinks.
3. **Read and compare contents:** `previous != desired_bytes` is the sole condition governing `needs_change`.
4. **True no-op:** when bytes match, `exit_json(changed=False)` is called **before any write operation**.
5. **True check mode:** if a change is needed, `module.check_mode` returns `changed=True`/diff before creating tempfiles, touching files, or calling `os.replace`.
6. **Apply from the same plan:** normal mode mutates only when the comparison requires it.
7. **Avoid common partial writes:** writing a temp file in the same directory and calling `os.replace` swaps the target atomically on filesystems supporting atomic rename.
8. **Preserve existing file mode/owner/group:** avoids accidentally altering metadata on updates within POSIX lab scope.

**Do not take this prototype straight to production without expanded testing.** The code assumes `chown` privileges and POSIX targets; it does not cover ACLs, SELinux contexts, extended attributes, hardlinks, special filesystems, read-to-replace race conditions, directory fsyncs, untrusted writable parent directories, or file size limits. For production file management, use built-in `file`/`template`/`copy` modules and Ansible's safe file helpers instead of rewriting filesystem logic.

### 6.4. Calling the module from a playbook

Contents of `playbooks/marker.yml`:

~~~yaml
---
- name: Write application revision to lab marker
  hosts: lab_linux
  gather_facts: false
  become: true

  vars:
    approved_revision: "0123456789abcdef0123456789abcdef01234567"

  tasks:
    - name: Ensure revision marker matches desired version
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ approved_revision }}"
      register: marker_result

    - name: Inspect whether module predicted or applied a change
      ansible.builtin.debug:
        msg:
          - "changed={{ marker_result.changed }}"
          - "revision={{ marker_result.revision }}"
~~~

`become: true` here tests POSIX file ownership operations in the lab; not every module needs root. Never print sensitive inputs to `debug`. In production, revisions must come from verified Git commits or release manifests, not arbitrary operator-entered "approved" strings.

Example inventory:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.61
~~~

The `.invalid` TLD and `192.0.2.0/24` range are reserved for documentation, not real hosts. Use an authorized test VM with POSIX Python and valid SSH/credential setup.

### 6.5. Running normal mode, check mode, and diff

~~~bash
# From the lab root directory
export ANSIBLE_LIBRARY=./library

# Verify target hosts and syntax before running
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --list-hosts

ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --syntax-check

# Predict only: file remains untouched
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --check --diff

# Apply for real on lab host
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --diff

# Re-apply: must report unchanged if file still matches
ansible-playbook -i inventory/hosts.yml \
  playbooks/marker.yml --diff
~~~

In check mode before the file exists, the module returns `changed=True` because **creation is predicted**. Yet the file still does not exist after `--check`; if a later task in the same play asserts the file exists, that check will fail. This is a general limitation when simulating tasks whose downstream checks depend on resources not yet created.

## 7. Expected results matrix

| Scenario | Normal mode | Check mode | After check mode |
| --- | --- | --- | --- |
| Marker missing | Created, `changed=true` | Predicts create, `changed=true` | Marker still absent |
| Marker already matches | No write, `changed=false` | `changed=false` | Content and mtime untouched |
| Marker holds old SHA | Writes new SHA, `changed=true` | Predicts update, `changed=true` | File still holds old SHA |
| Malformed SHA input | `failed` | `failed` | Unchanged |
| Parent directory missing | `failed` | `failed` | Directory not created |
| Path is a symlink | `failed` | `failed` | Symlink not followed |
| File needs update but lacks write permission | May `failed` on apply | May predict `changed=true` | Unchanged |

**Key point:** check mode can report `changed=true` on a path where normal mode subsequently **lacks write permission**. It is a **prediction based on readable information**, not a guarantee that apply will succeed. If writeability must be verified, handle it separately without performing mutations that violate check mode.

## 8. Empirically verifying idempotency

A thorough test sequence inspects **both contents and side effects**:

1. Verify the marker does not yet exist on the lab VM.
2. Run `--check --diff`; confirm the module predicts a change while the marker remains absent.
3. Run normal mode; confirm the marker is created with exact contents and a single trailing newline.
4. Run normal mode **a second time**; confirm `changed=false` and unchanged mtime.
5. Change the desired SHA and run `--check --diff`: reports `changed=true` while old content and mtime remain untouched.
6. Run normal mode with the new SHA: content updates, `changed=true`.
7. Re-run with the new SHA: `changed=false`.
8. Test invalid inputs, missing parent paths, symlinks, unreadable files, and simulated write errors.

Example out-of-band check **for lab use only**:

~~~bash
# Execute on the lab VM, never on production servers
cat /var/tmp/widget-revision
stat /var/tmp/widget-revision
~~~

Do not check only the `changed` output: if a module reports `changed=false` while mtime, owner, or file contents still change, it violates the contract.

### 8.1. Why test across at least two initial states?

A module working when a resource is absent does not prove idempotency. Conversely, testing only on an already-compliant resource fails to prove create/update paths. Test the full set:

~~~text
Absent -> Present
Present correct -> Present correct
Present old -> Present desired
Present desired -> Present desired
Check mode absent/old/correct
Invalid input / permission denied / conflicting state
~~~

For APIs, also design specifically for `creating`, `updating`, `deleting`, and rate-limit states.

## 9. Automated testing via a test matrix

At the module level, two testing layers are crucial:

| Layer | What is verified? | Approach |
| --- | --- | --- |
| **Unit test** | Normalize, compare, plan, validation, error paths | Mock state/APIs; touch no real hosts |
| **Integration test** | Module executes via Ansible on target and returns proper results | Isolated lab/CI test environment with real files/APIs |
| **Sanity test** | Conventions, module docs, metadata/argument spec, coding checks | `ansible-test sanity` inside proper collection layout |
| **End-to-end playbook test** | Handlers, check/diff mode, playbook dependencies, post-checks | Run playbooks repeatedly, measuring results and side effects |

A basic convergence test written as a playbook for a **dedicated lab host**:

~~~yaml
---
- name: Test custom module idempotency
  hosts: lab_linux
  gather_facts: false
  become: true
  vars:
    revision_for_test: "0123456789abcdef0123456789abcdef01234567"

  tasks:
    - name: Converge marker to test state
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ revision_for_test }}"
      register: first_result

    - name: Re-run with identical state
      release_marker:
        path: /var/tmp/widget-revision
        revision: "{{ revision_for_test }}"
      register: second_result

    - name: Confirm second run makes no change
      ansible.builtin.assert:
        that:
          - not second_result.changed
        fail_msg: "Module is not idempotent on converged state"
~~~

This is a **normal mode** lab test, not a check-mode test: running this entire playbook with `--check` when the marker is absent would predict `changed=true` on both tasks because neither creates the file. To verify check mode, write a separate test comparing state/mtime before and after, or use unit/integration tests calling the module in check mode and asserting zero mutations.

### 9.1. Code review questions for modules

- Does any write happen **before** checking `module.check_mode`?
- Do normal mode and check mode use the exact **same comparison logic**?
- Do any observed fields cause false drift due to timestamps or ordering?
- If the API rejects a request, does the module call `fail_json` instead of faking `changed=false`?
- After a successful write, does final state genuinely match desired state?
- Are logs, mtimes, events, or service restarts triggered when state already matches?
- If someone modifies the resource between observe and apply, could the module silently overwrite it?
- If two runs execute concurrently, could they conflict or create duplicate resources?
- Under `--diff`, could secrets, passwords, certificates, or private keys leak?

## 10. `changed_when` and `creates/removes` cannot replace well-designed modules

A common anti-pattern is:

~~~yaml
- name: Write revision file via shell, masking changed status
  ansible.builtin.shell: "echo example > /var/tmp/widget-revision"
  changed_when: false
~~~

This task still rewrites the file on every run, updates mtime, and creates side effects. `changed_when: false` only **changes how Ansible reports the result**—it does not make a shell command idempotent.

A simple improvement for commands uses `creates` or `removes`, though they only check file existence, not value comparison:

~~~yaml
- name: Example command running only when marker is absent
  ansible.builtin.command:
    cmd: /usr/local/bin/create-marker
    creates: /var/tmp/widget-revision
~~~

`creates` skips a second run if the file already exists, yet if the marker holds the **wrong revision**, the task still skips and fails to converge. `/usr/local/bin/create-marker` is a placeholder, not an actual system binary. When the task is purely managing files, built-in `copy`/`template` modules are almost always better than writing a custom module.

### 10.1. Avoid "phantom" changes triggering handlers

If a custom module returns `changed=true` every time, Ansible notifies handlers via `notify`:

~~~yaml
- name: Ensure revision marker matches
  release_marker:
    path: /var/tmp/widget-revision
    revision: "{{ approved_revision }}"
  notify: Restart Widget
~~~

The handler may restart the service needlessly when the revision did not actually change. Accurate `changed` reporting avoids unnecessary downtime and load spikes, especially during scheduled runs across hundreds of hosts.

## 11. Diff mode: helpful, but never expose secrets

For a non-secret SHA marker, a diff might look like:

~~~text
before: 0123456789abcdef0123456789abcdef01234567
after:  89abcdef0123456789abcdef0123456789abcdef
~~~

However, if a module manages:

- Passwords, API tokens, private keys, or credential-bearing connection strings.
- Config files containing decrypted Vault secrets.
- Certificates, customer info, or personal data.

then **never return raw before/after values**. Instead, you can:

- Report only which fields changed without showing values.
- Return a non-reversible hash/identifier where appropriate.
- Set `no_log: true` on tasks or `no_log=True` in the argument spec for sensitive options.
- Enforce log/retention controls on Ansible Runner, AWX, or Automation Controller.

**Note:** `no_log` cannot stop leaks if a custom module writes to stderr, exceptions, external loggers, or third-party systems. Always audit module code and callbacks rather than relying solely on display flags.

### 11.1. Diffs should show only fields that will actually change

API responses often include timestamps, IDs, auto-incrementing versions, and operational metadata. Diffs should display **only attributes owned by the module** rather than the whole API object; otherwise output becomes noisy and risks exposing internal metadata.

## 12. Designing API/cloud modules: idempotency traps

Comparing bytes in a lab file module is straightforward. Cloud resources introduce subtler traps:

### 12.1. "Create" must not run every time

If a create API mints a new ID per request, calling create on every run spawns duplicate resources with identical names. A module must:

1. Look up the resource by a **stable identifying key** in the right account/region/namespace.
2. If found, read contract-owned fields and compare.
3. Call create only if missing, and call update only when managed fields diverge from desired.
4. Use API idempotency keys when supported by the provider, scoped with an appropriate lifecycle.

### 12.2. Eventual consistency

Right after an API accepts a create, `GET` may not immediately return the resource. Do not immediately retry create and cause duplicates. Identify `pending` states, poll with bounded timeouts/backoff, and track request/resource IDs per the API contract.

### 12.3. Meaningful data comparison

Suppose an API returns labels in a shuffled order while contents remain identical. Raw JSON string comparison causes false `changed=true`. Normalize maps/sets by semantics, but **never sort lists where order affects behavior**, such as firewall rules or routing policies.

### 12.4. Concurrency and race conditions

Between `GET` and `PUT`, another controller might update the resource. When the API supports `ETag`, version preconditions, or compare-and-swap, use them to avoid **lost updates**. Otherwise, establish locking/coordination policies or accept eventual reconciliation with explicit warnings.

### 12.5. Deletion can be a destructive change

With `state: absent`, if the resource does not exist, return `changed=false`; if it exists, check mode **predicts deletion** without deleting. Normal mode deletes only within verified scope—avoiding accidental deletion by non-unique names—and accounts for backup/retention policies.

## 13. Check mode and operations with unavoidable side effects

| Operation type | What to do in check mode |
| --- | --- |
| Create/update/delete file | Read and predict only; create no tempfiles |
| Call API update/create/delete | Call read-only APIs or provider-supported dry-run endpoints verified to mutate nothing |
| Restart/reload service | Predict restart if conditions hold; do not execute |
| Send notification/email | Do not send, unless business rules explicitly accept it as an allowed side effect and never label it safe check mode |
| Run database migration | Perform no mutations; require a separate plan/real apply |
| Rotate secret | Do not rotate secrets or print new secrets in diffs |
| Upload artifact | Do not upload; validate preconditions and checksums only |

**Never assume a "validate" API is safe based solely on its endpoint name.** Some validation endpoints write audit logs or create transactions; read the API contract and verify side effects before claiming check mode makes no changes.

When reliable prediction is impossible without mutating the system, the module should **be honest about its limits** rather than falsely returning `changed=false`. Return an explicit uncertain state per module design, or do not advertise check-mode support for that action if Ansible cannot simulate it meaningfully.

## 14. Error handling and atomicity of changes

A module may fail after making a **partial change**. For example:

~~~text
1. Create user on system A
2. Update group on system B
3. API C call fails
~~~

Ansible receives `failed`, yet system A's state has already changed. Therefore:

- Minimize multiple mutations inside a single module if transactions are unavailable.
- Check all preconditions before writing; use transactional/atomic APIs when offered.
- When spanning multiple systems, consider splitting into separate tasks with checkpoints and recovery plans in the playbook/workflow.
- Never return `changed=false` to hide a partial mutation.
- Clarify **retry semantics**: a timed-out request may still have been processed server-side despite the client seeing no response.
- If rolling back, verify **post-recovery state** rather than just logging that a rollback call succeeded.

### 14.1. Check mode must not create a "test file" to check writeability

Creating and immediately deleting a temporary file in check mode is already a mutation—it can trigger watchers, audits, quotas, or ACLs, and fail to clean up if interrupted. Proper check mode **must never perform trial writes** on managed resources. It can inspect metadata to estimate permissions without promising normal mode will succeed under runtime races or policies.

### 14.2. Actionable error messages

Write clear messages:

~~~text
path is not a regular file
parent directory does not exist
cannot read existing marker: permission denied
revision must be 40 hex characters
cannot update marker: no space left on device
~~~

Avoid vague messages like "unknown error" when the failing step is known, and never leak secret values, HTTP Authorization headers, or credential-bearing responses inside `fail_json(msg=...)`.

## 15. Relationship with roles, collections, and Execution Environments

When reusing a custom module, package it into a clearly structured collection:

~~~text
ansible_collections/
└── example/
    └── platform/
        ├── galaxy.yml
        ├── plugins/
        │   └── modules/
        │       └── release_marker.py
        ├── tests/
        │   ├── sanity/
        │   ├── unit/
        │   └── integration/
        └── README.md
~~~

This is a **conceptual layout**; exact files and test harnesses follow `ansible-test` and collection version conventions. Once packaged, invoke the module by FQCN such as `example.platform.release_marker` instead of collision-prone short names.

Required controls:

- **Collection versions** pinned in `requirements.yml` and distributed from trusted sources.
- **Execution Environment** built with compatible ansible-core, collections, and dependencies; target hosts carry matching Python/OS support.
- **Module docs** thoroughly cover parameters, check/diff behavior, return values, and errors.
- **CI** runs sanity/unit/integration tests, specifically verifying idempotent re-runs and non-mutating check mode.
- **Playbooks/roles** include separate post-check tasks verifying the service actually functions after the module manages a resource.

Never copy a custom module under renamed filenames across dozens of roles: diverging copies quickly develop inconsistent `changed` and check-mode behaviors, becoming hard to test and patch.

## 16. Performance and correctness at scale

A well-designed idempotent module prevents needless changes, though it is **not necessarily the fastest**. It often must issue read calls or fetch metadata to observe current state.

| Choice | Benefit | Trade-off |
| --- | --- | --- |
| Always update without reading | Fewer initial round-trips | Non-idempotent, phantom changes, wasted API quota/handlers |
| Read then compare | Skips update when compliant | Read overhead and potential race window |
| Batch read API | Reduces request count | Requires caching and scoping design |
| ETag / conditional write | Prevents lost updates | Depends on API provider support |
| Cached state | Lowers read cost | Stale data risks wrong `changed` reporting |
| High forks across hosts | Higher throughput | Risks API rate limits, network, controller, or target saturation |

In CI/CD, **reliability of the `changed` signal** matters because it drives handler notifications, diff reviews, drift detection, and release gates. Never optimize by skipping state reads or verification without another guarantee upholding the contract.

## 17. Troubleshooting common custom module issues

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| Every re-run reports `changed=true` | Faulty comparison, dynamic timestamps/IDs, unconditional writes | Compare observed/desired states and side effects |
| Always `changed=false` despite differing files | `changed_when` masking errors or missing comparison | Inspect actual contents; review comparison logic |
| Check mode modifies files | Mutation happens before `module.check_mode` check | Place check-mode guard before all writes; check mtimes |
| Check mode reports unchanged when file missing | Module lacks support or fails to read state | Check `supports_check_mode` and skipped/changed output |
| Check mode predicts changed but normal fails | Permissions/disk/API/race impossible to simulate fully | Inspect real apply error; do not equate prediction with guarantee |
| Module not found | Wrong `library` path or collection/FQCN | Check project layout, `ansible-doc`, and EE |
| Python/ImportError on target | Missing interpreter or library remotely | Check target Python/ansible-core, not just controller |
| Handlers restart excessively | False `changed` reporting or real state drift | Re-run and inspect events and file mtimes |
| API creates duplicate objects | Missing stable identity lookup or unsafe create retries | Use resource IDs/idempotency keys and handle pending state |
| Diff leaks passwords/tokens | Raw data returned in `diff`/`fail_json` | Redact values, apply `no_log`, audit job logs |
| Concurrent jobs overwrite resource | Race condition, missing version precondition | Add ETags, locks, or job serialization |
| Module succeeds yet service breaks | Verified file/API response only, not service health | Add post-check tasks in playbook/workflow |

Useful debug output includes: **non-sensitive inputs**, normalized desired state, projected observed state, comparison path, `changed` verdict, apply/verify step errors, and post-op state. You never need to print full API objects or Vault secrets to debug idempotency bugs.

## 18. Real-world scenario: API configuration module reporting constant drift

An infrastructure team wrote a custom module to manage a policy over a REST API. On every job run, the API returned:

~~~json
{
  "id": "policy-123",
  "name": "web-readonly",
  "enabled": true,
  "updated_at": "2026-01-01T10:11:12Z"
}
~~~

Initially, the module compared the entire JSON against inputs containing only `name` and `enabled`. Because `updated_at` kept changing, the module issued a `PUT` every time, reported `changed=true`, flooded audit logs, and convinced the pipeline of perpetual drift.

**Remediation design:**

1. Declare that the module **owns** only `name` and `enabled`.
2. Fetch the resource by stable ID and project down to those two fields.
3. Compare normalized states; if equal, return `changed=false` and skip `PUT`.
4. If different and check mode is active, return `changed=true` with a diff of just those two fields, making no update call.
5. If different and in normal mode, send a version/ETag-conditional update if supported, then re-read to verify.
6. Write tests covering: absent/create, existing/matching, existing/drift, check mode, HTTP 409 conflict, post-update timeout, and eventual consistency.
7. Run staging and canary rollouts before updating production policies at scale.

Target outcome: jobs report `changed` only when contract-owned state changes, check mode never mutates policies, and concurrency errors surface cleanly.

## 19. Pre-production module design checklist

### 19.1. State contract

- Are inputs and schema clear; which fields belong to desired state?
- What is the resource's stable identity? Can identical names collide across accounts/namespaces?
- Which response fields must be ignored during comparison?
- Are there destructive deletions or irreversible mutations?

### 19.2. Normal mode behavior

- Does it read/compare before mutating?
- Is a no-op **genuinely free of side effects**?
- Does it verify postconditions after applying?
- Do API errors, permission errors, and partial updates call `fail_json` properly?
- Can concurrent jobs cause duplicates or lost updates?

### 19.3. Check/diff mode

- Is `supports_check_mode=True` declared only when actually supported?
- Is `module.check_mode` checked **before** any mutation?
- Does `changed` in check mode reflect a valid plan?
- Are tempfiles, updates/deletes, and restarts avoided in check mode?
- Does diff include only necessary fields without leaking secrets?
- Are non-predictable limitations (API races, permissions, eventual consistency) documented?

### 19.4. Operations and testing

- Are unit/sanity/integration tests present for supported collections and target versions?
- Tested repeatedly across compliant, drifted, and absent states?
- Tested check mode before and after create/update, confirming zero state changes?
- Tested negative cases: permissions, paths, bad inputs, network errors, API conflicts?
- Pinned collection/EE versions and tested against supported Ansible controllers?
- Attached pre-checks, post-checks, and rollback plans in playbooks/workflows for service-impacting resources?

## 20. Practice exercises

1. **Idempotency analysis:** Given a module that calls an update API even when data matches, write minimal observe/compare logic and explain the impact on handlers, quotas, and audit logs.
2. **Complete the lab module:** Build `library/release_marker.py` per the example, run it on a test Linux VM, and record results for create, re-run, update, and check mode.
3. **Verify true no-op:** Inspect content SHA, mode/owner, and mtime before and after two runs with identical inputs. Explain why `changed=false` is insufficient if mtime still changes.
4. **Test check mode:** Run against an absent file and a file with an old SHA; verify via `stat` that state remains unchanged after `--check --diff`.
5. **Write negative tests:** Pass a revision shorter than 40 characters, a relative path, a symlink, a missing parent directory, and a read-only environment. Document expected fail modes.
6. **Evaluate diff safety:** Suppose the marker held a secret token instead of a public SHA. Design a way to report changes without exposing sensitive data.
7. **Extend an API module:** Given an API returning `id`, `updated_at`, `name`, and `enabled`, define the projection, absent/matching/drift handling, and preconditions to prevent lost updates.
8. **Test concurrency:** Simulate two jobs editing the same resource. Propose suitable locking, ETag, or serialized deployment policies.
9. **Package into a collection:** Sketch `plugins/modules`, docs, unit/integration/sanity tests, and FQCN invocation.
10. **CI/CD pipeline problem:** Design a gate flow `lint/sanity → integration idempotency → check mode → staging apply → post-check → production approval`. Explain why check mode alone is never enough.

## 21. Self-check questions

**Q:** Is a module reporting `changed=false` guaranteed to be idempotent?

**A:** No. It might still write files, call APIs, or cause side effects while masking the flag. Always verify actual state/mtime and side effects, not just `changed`.

**Q:** Is setting `supports_check_mode=True` enough to support check mode?

**A:** Not yet. The module must read state, predict results, and check `module.check_mode` **before any mutating operation**. Creating tempfiles or calling update APIs in check mode violates the contract.

**Q:** Why must check mode and normal mode share the same comparison logic?

**A:** So predictions and actual mutations rely on the exact same definition of desired state; diverging branches cause check mode to predict one outcome while normal mode does another.

**Q:** If check mode returns `changed=true` and normal mode later fails with permission denied, is that an Ansible bug?

**A:** Not necessarily. Check mode predicts needed changes rather than guaranteeing writeability under all permission, network, or race conditions. The module should report the real apply error honestly and document limits.

**Q:** Does `changed_when: false` make a shell command idempotent?

**A:** No. It only alters Ansible's reported status. The shell command may still rewrite files, restart services, or send requests every run.

**Q:** When should `updated_at` be excluded from comparisons?

**A:** When it is read-only metadata outside the module's ownership contract whose change does not mean desired state is violated. Fields affecting behavior or owned by the module must still be compared.

**Q:** Why shouldn't you write a custom module to manage an ordinary file?

**A:** Because `copy`, `template`, and `file` already handle content, permissions, check mode, and edge cases far more safely than a small Python script. Custom modules fit resource models/logic that built-ins cannot address.

**Q:** Does an accurate check-mode module replace staging or post-checks?

**A:** No. It only predicts from readable state without executing full changes or proving the application, network, or API will remain healthy after apply. Real staging applies, functional tests, and recovery plans remain essential.

**Key takeaway:** A trustworthy custom Ansible module must **clearly define desired state, read current state, compare meaningful fields, mutate only when necessary, and report `changed` honestly**. To support check mode, combine `supports_check_mode=True` with `module.check_mode` guards **before every write**, returning safe predictions and redacted diffs. Test absent/matching/drift states, repeated runs, failures, and concurrency so idempotency and check mode become **proven contracts**, not merely labels in code.
