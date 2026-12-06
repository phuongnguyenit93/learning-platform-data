# Packaging Plugins and Modules into a Documented Collection

An organization managing a fleet of servers often faces custom configuration or verification steps: checking internal config entries, normalizing resource names, querying management APIs, enforcing pre-deployment constraints, or gathering details unsupported by built-in Ansible modules. When such needs arise, a hasty workaround is dropping a `shell` snippet into a playbook, copying Python files across repositories, or letting each role drift with its own copy of a plugin. That feels fast initially, yet quickly becomes hard to test, hard to upgrade, hard to track in CI/AWX, and hard to share across teams.

An **Ansible collection** packages extensions into a single unit with a clear name, version, layout, dependencies, documentation, and release workflow. A collection can bundle **modules**, **plugins** (filter, lookup, inventory, callback, action, etc.), `module_utils`, roles, playbooks, documentation, and tests.

This lesson belongs to the **Extending Ansible** chapter of the infrastructure configuration management module. We will build an illustrative collection `acme.ops_tools` containing a **host configuration line-checking module** and a **controller-side service-name normalization filter plugin**, document it for consumers, test, build, install, pin versions, and integrate it with playbooks, CI, and AWX.

> `acme` and `ops_tools` are illustrative names; replace them with an organization-owned namespace/collection in real environments. Examples only read configuration and normalize strings—touching no credentials, firewall rules, or service restarts.

## 1. When should you extend Ansible?

Before writing code, verify whether **existing modules** in `ansible.builtin` or organization-approved collections already meet your need. Many tasks—creating files, editing lines, managing packages, services, cloud resources, or Windows—have dedicated idempotent modules.

| Need | Preferred approach | When to consider an extension |
| --- | --- | --- |
| Create files/directories | `ansible.builtin.file`, `copy`, `template` | Specialized protocol or state lacking a matching module |
| Process strings in Jinja2 | Built-in filters like `lower`, `regex_replace` | Repeated normalization logic requiring shared testing/standardization |
| Fetch data from external systems | Built-in lookups/plugins/API modules | Internal systems needing custom auth, pagination, or schemas |
| Inspect host state | `stat`, `assert`, fact modules | Checks needing a strict contract reused across many roles |
| Run arbitrary commands | State-declaring modules first | Specialized protocols impossible to express safely via built-ins |
| Dynamic inventory integration | Provider inventory plugins | Internal host sources lacking compatible plugins |

**Never write a module just to wrap an `echo` or `systemctl` command** without adding meaningful state modeling, error handling, check mode, or reusability. Extensions become maintained code and must undergo the same security review as any software component.

## 2. How collections, modules, plugins, and roles differ

| Component | Nature | Where it runs | Usage example |
| --- | --- | --- | --- |
| **Collection** | Namespaced, versioned distribution package of Ansible content | Loaded by Ansible; not a task itself | `acme.ops_tools` |
| **Module** | Executes a task, accepts args, returns structured JSON | Usually on managed node, except delegated/local connections | `acme.ops_tools.config_line_check` |
| **Filter plugin** | Data transformation function inside Jinja2 expressions | Controller or wherever templating evaluates | `acme.ops_tools.normalize_service_name` |
| **Lookup plugin** | Reads/fetches data for template expressions | Controller | Config/secret source lookup |
| **Action plugin** | Coordinates task behavior on the controller | Controller; may invoke a remote module | Pre/post-module orchestration |
| **Inventory plugin** | Builds hosts/groups from dynamic sources | Controller | Fetching VM lists from an API |
| **Role** | Bundle of tasks, handlers, defaults, templates, etc. | Per each task inside the role | `acme.ops_tools.os_baseline` |
| **Module utility** | Shared Python code imported by modules | Same environment as the importing module | API payload validation helpers |

Do not conflate **plugins** with **modules**: filters, lookups, and callbacks are not modules executed like `ansible.builtin.command`. Place them in their proper plugin directories and follow Ansible's extension interfaces.

Collection content is typically referenced via its **Fully Qualified Collection Name (FQCN)**:

```yaml
- name: Inspect configuration using collection module
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: 'port=8080'
```

Use FQCNs in shared content to prevent collisions with identically named plugins/modules from other collections. Play-level `collections:` declarations shorten some names, yet **do not replace** proper collection distribution and versioning.

## 3. Architecture of a production-usable collection

Sample layout:

```text
repo/
├── requirements.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── ops_tools/
                ├── galaxy.yml
                ├── README.md
                ├── CHANGELOG.md
                ├── meta/
                │   └── runtime.yml
                ├── docs/
                │   └── usage.md
                ├── plugins/
                │   ├── modules/
                │   │   └── config_line_check.py
                │   ├── filter/
                │   │   └── normalize_service_name.py
                │   └── module_utils/
                │       └── ...
                ├── roles/
                │   └── ...
                └── tests/
                    ├── unit/
                    └── integration/
```

Key files and folders:

- `galaxy.yml`: metadata for building/publishing the collection (namespace, name, version, authors, license, dependencies).
- `meta/runtime.yml`: Ansible Core compatibility bounds and runtime metadata supported by your tooling.
- `plugins/modules/`: Python modules invoked as tasks.
- `plugins/filter/`: transformation functions for Jinja2.
- `plugins/module_utils/`: reusable Python utilities shared across modules.
- `roles/`: shared roles callable by FQCN.
- `README.md` and `docs/`: installation guides, examples, versions, and limitations.
- `tests/`: automated test suites required before release.

The `ansible_collections/acme/ops_tools` path matters for collection discovery. Dropping `config_line_check.py` into a playbook's `library/` works for local testing, but **does not produce a distributable collection with a namespace, version, and unified documentation**.

### What will our lab build?

This lesson implements two components:

1. `config_line_check`: reads a UTF-8 file on the host to verify an exact line match; **never modifies files**, always returning `changed: false` during normal inspection.
2. `normalize_service_name`: normalizes service names containing ASCII characters into lowercase slugs, collapsing invalid character runs into hyphens; **runs during templating**.

Separating these two highlights how modules and filters have distinct contracts and APIs even inside the same collection.

## 4. Initializing the skeleton with the Ansible Galaxy CLI

From the lab's `repo/` directory:

```bash
ansible-galaxy collection init acme.ops_tools \
  --init-path ./collections/ansible_collections
```

Afterward, the collection resides at:

```text
collections/ansible_collections/acme/ops_tools/
```

This **creates files locally on the controller**, connects to no hosts, and touches no production systems. Different Galaxy CLI versions generate slightly different skeleton files; keep the generated structure and populate the lesson files below.

Namespace and collection names must obey Galaxy naming rules—typically lowercase letters and underscores. When publishing internal collections, govern namespaces centrally to prevent name collisions across teams.

### `galaxy.yml`

**`collections/ansible_collections/acme/ops_tools/galaxy.yml`**

```yaml
---
namespace: acme
name: ops_tools
version: 1.0.0
readme: README.md
authors:
  - Platform Automation Team
description: "Internal configuration validation module and plugin"
license:
  - MIT
tags:
  - automation
  - configuration
  - infrastructure
dependencies: {}
```

Metadata must accurately reflect the real project. Using `MIT` here fits only if your organization actually intends to license under it. `dependencies: {}` declares no dependent collections; if runtime relies on modules from another collection, declare them and test version compatibility.

**`version` in `galaxy.yml` versions the collection package itself**, not a VM or Ansible Core. When changing published APIs, update the version, changelog, and docs accordingly.

### `meta/runtime.yml`

```yaml
---
requires_ansible: ">=2.18.0"
```

This **illustrates declaring a minimum version**, not a claim that the example code was tested against every Ansible Core release from 2.18.0 upward. Set bounds matching your organization's actual CI matrix. `requires_ansible` enforces compatibility metadata; consumers still need matching Python, libraries, and collection dependencies.

## 5. Writing an Ansible module with a clear contract

A module accepts inputs, executes logic, and returns fields per Ansible's protocol. For simple Python modules, use `AnsibleModule` to define `argument_spec`, validate types, declare check-mode support, and return via `exit_json`/`fail_json`.

Requirements for `config_line_check`:

- Accept `path` (file path on managed node) and `line` (string to match).
- Read file as UTF-8, comparing each line after stripping CR/LF line endings.
- Return `exists`, `matches`, `line_number` if found, and `changed: false`.
- `fail_on_mismatch: true` fails the task if the file or line is missing.
- Never modify files, so check mode and normal mode share identical read-only semantics.

### 5.1. Complete module code

**`plugins/modules/config_line_check.py`**

```python
#!/usr/bin/python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
module: config_line_check
short_description: Check for a line in a UTF-8 configuration file
version_added: "1.0.0"
description:
  - Checks whether a file exists and contains an exact matching line.
  - This module is read-only, modifies no files, and always reports changed as false.
options:
  path:
    description:
      - File path on the managed node.
    type: path
    required: true
  line:
    description:
      - Line content to match, excluding newline characters.
    type: str
    required: true
  fail_on_mismatch:
    description:
      - Fail the task if the target file or line is missing.
    type: bool
    default: false
author:
  - Platform Automation Team
'''

EXAMPLES = r'''
- name: Check a configuration entry
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: "port=8080"
  register: config_check

- name: Stop if required line is missing
  acme.ops_tools.config_line_check:
    path: /etc/demo-api/app.conf
    line: "port=8080"
    fail_on_mismatch: true
'''

RETURN = r'''
exists:
  description:
    - Whether the target file exists and is a regular file.
  returned: always
  type: bool
matches:
  description:
    - Whether an exact matching line was found.
  returned: always
  type: bool
line_number:
  description:
    - 1-based line number of the first match.
  returned: when a matching line is found
  type: int
'''

import os

from ansible.module_utils.basic import AnsibleModule


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='path', required=True),
            line=dict(type='str', required=True),
            fail_on_mismatch=dict(type='bool', default=False),
        ),
        supports_check_mode=True,
    )

    path = module.params['path']
    expected = module.params['line']
    strict = module.params['fail_on_mismatch']

    if not os.path.isfile(path):
        result = dict(changed=False, exists=False, matches=False)
        if strict:
            module.fail_json(msg='File does not exist', **result)
        module.exit_json(**result)

    try:
        with open(path, 'r', encoding='utf-8', newline='') as handle:
            for line_number, text in enumerate(handle, start=1):
                if text.rstrip('\r\n') == expected:
                    module.exit_json(
                        changed=False,
                        exists=True,
                        matches=True,
                        line_number=line_number,
                    )
    except (OSError, UnicodeError) as exc:
        module.fail_json(
            msg='Cannot read UTF-8 file: %s' % exc,
            changed=False,
        )

    result = dict(changed=False, exists=True, matches=False)
    if strict:
        module.fail_json(msg='Requested line not found', **result)
    module.exit_json(**result)


def main():
    run_module()


if __name__ == '__main__':
    main()
```

**Module design notes:**

- `changed=False` **is accurate because the module is read-only**, not a trick hiding a mutation.
- `supports_check_mode=True` fits because the logic mutates nothing; in check mode, the module still inspects the file.
- `fail_json` enforces failure when callers require the line to exist.
- `expected` is omitted from error messages: this avoids accidentally echoing sensitive search strings into output, though the module still **must not be used to probe secrets arbitrarily**.
- `path` resides on the **managed node**, not the controller. It must be readable by the connection user or via `become`.
- This example targets UTF-8 text only; binary files, other encodings, or special filesystems need custom handling.

This module illustrates a clean inspection contract; for simple file/line checks, built-in `slurp`/`assert` may already suffice. The core takeaway is **how to package, document, test, and distribute** internal modules.

### 5.2. Why not use `os.path.exists` and still report success?

Checking `os.path.exists` without distinguishing files from directories would let the task proceed even if `path` is a directory. Using `os.path.isfile` enforces a concrete assumption about the target object. When expanding real-world modules, explicitly document symlink handling, permissions, encoding, and cross-OS behavior.

If a module **modifies real state**, implement the full lifecycle:

1. Inspect current state.
2. Compute difference against parameters.
3. In check mode, **write nothing**, returning `changed=True` when changes are predicted.
4. On normal execution, apply safely, handling rollbacks and atomicity where needed.
5. Return `changed=True` only when actual modifications occurred.
6. Support `diff` where appropriate without leaking secrets.

Never add dummy file writes just to emit `changed=True` in a read-only check example.

## 6. Writing a shared Jinja2 filter plugin

Filter plugins transform data before modules receive arguments, fitting string normalization rules shared across roles. Filters **should never modify files, call side-effecting APIs, or expose secrets**, as they may evaluate repeatedly during template rendering.

Goals for `normalize_service_name`:

- Accept a Unicode string yet **retain only ASCII characters** `a-z` and `0-9` after lowercasing.
- Collapse one or more disallowed characters into a single `-`.
- Strip leading/trailing `-`.
- Raise an error if the input is not a string or the resulting slug is empty.

**`plugins/filter/normalize_service_name.py`**

```python
# -*- coding: utf-8 -*-

DOCUMENTATION = r'''
---
name: normalize_service_name
short_description: Normalize a service name into an ASCII slug
version_added: "1.0.0"
description:
  - Converts a service name into lowercase ASCII letters and hyphens.
positional:
  - _input
options:
  _input:
    description:
      - Service name to normalize.
    type: str
    required: true
'''

EXAMPLES = r'''
# "Demo API Staging" -> "demo-api-staging"
service_id: "{{ 'Demo API Staging' | acme.ops_tools.normalize_service_name }}"
'''

RETURN = r'''
_value:
  description:
    - Normalized ASCII slug.
  type: str
'''

import re

from ansible.errors import AnsibleFilterError


def normalize_service_name(value):
    if not isinstance(value, str):
        raise AnsibleFilterError('Service name must be a string')

    slug = re.sub(r'[^a-z0-9]+', '-', value.strip().lower()).strip('-')
    if not slug:
        raise AnsibleFilterError('Service name did not produce an ASCII slug')
    return slug


class FilterModule:
    def filters(self):
        return {
            'normalize_service_name': normalize_service_name,
        }
```

**The required Python filter plugin interface** is `FilterModule` with a `filters()` method returning a dictionary mapping filter names to callables. `DOCUMENTATION`, `EXAMPLES`, and `RETURN` blocks feed documentation tools; verify metadata syntax against your active Ansible version.

Usage:

```yaml
vars:
  app_display_name: "Demo API Staging"

tasks:
  - name: Display normalized name
    ansible.builtin.debug:
      msg: "{{ app_display_name | acme.ops_tools.normalize_service_name }}"
```

Expected output:

```text
demo-api-staging
```

For accented strings like `Ứng dụng Hà Nội`, this sample filter **strips non-ASCII characters** per its regex. That may violate real resource-naming policies. If Unicode or Vietnamese diacritic transliteration is required, specify and test a dedicated algorithm—never silently change slug rules in a patch release.

### Modules and filters execute in different scopes

`config_line_check` reads files on the **managed node**; `normalize_service_name` transforms values during Jinja2 rendering on the controller. Never write a filter assuming `/etc/demo-api` from a managed node exists on the controller.

## 7. Module utilities and avoiding code duplication

When multiple modules share token handling, schema validation, response parsing, or error checks, place shared Python code in `plugins/module_utils/`.

Example layout:

```text
plugins/
├── modules/
│   ├── config_line_check.py
│   └── config_status.py
└── module_utils/
    └── text_validation.py
```

In a properly structured collection, import internal utilities via the collection namespace:

```python
from ansible_collections.acme.ops_tools.plugins.module_utils.text_validation import (
    validate_text,
)
```

`validate_text` is illustrative; create and test that file if used. **Never import code from arbitrary local controller paths** expecting remote modules to find it on target hosts.

Ansible packages and ships `module_utils` alongside Python modules. Still, different runtimes, plugin types, and execution environments impose limits; always test on your target Python, OS, and Execution Environment.

## 8. Usage documentation is part of the API contract

A collection with working code yet missing installation instructions, usage examples, return schemas, and limits is hard to adopt. Maintain at least **two documentation layers**:

1. **Machine-readable plugin/module docs** (`DOCUMENTATION`, `EXAMPLES`, `RETURN`) for `ansible-doc` and tooling.
2. **Human-readable docs** (`README.md`, `docs/usage.md`, changelogs, upgrade/compatibility notes).

### 8.1. Minimum contents for `README.md`

A practical README covers:

- Collection name, problem solved, and owning maintainer.
- Supported Ansible Core and target Python/OS versions.
- Installing published releases vs running locally during development.
- Checking help via `ansible-doc` and listing primary FQCNs.
- **Runnable** playbook examples and expected returns.
- External collection/Python dependencies, network access, and required permissions.
- Limitations such as UTF-8, case sensitivity, and check mode.
- Testing, bug reporting, contributing, security policy, and changelog.
- Upgrade/breaking-change instructions when relevant.

Sample user-facing README snippet:

```markdown
# acme.ops_tools

Illustrative collection for checking configuration and normalizing service names.

## Requirements

- Ansible Core and Python per tested matrix.
- Managed nodes for config_line_check must hold readable UTF-8 files.

## Installation

ansible-galaxy collection install acme.ops_tools:==1.0.0

## Documentation lookup

ansible-doc acme.ops_tools.config_line_check
ansible-doc -t filter acme.ops_tools.normalize_service_name

## Examples

See docs/usage.md for FQCN usage, check mode, and error handling.
```

In real docs, wrap shell commands in language-tagged fenced blocks and avoid nonexistent version tags. The snippet illustrates README structure; it does not assume `acme.ops_tools` is published on Galaxy/Hub.

### 8.2. Example `docs/usage.md` with inputs, outputs, and limits

```markdown
# Using the acme.ops_tools collection

## config_line_check

Inputs:
- path: UTF-8 file on managed node (required)
- line: single-line content to check (required)
- fail_on_mismatch: if true, missing file/line fails the task

Outputs:
- changed: always false
- exists: whether regular file exists
- matches: whether matching line was found
- line_number: 1-based line number of first match, if found

Scope:
- Read-only, supports check mode
- Requires file read access; binary files unsupported
- Never use to probe secrets into logs

## normalize_service_name

Input: service name string.
Output: lowercase ASCII slug separated by hyphens.
Raises an error if input cannot yield a slug.
```

For modules that mutate state, clearly document **idempotence, check mode, diff mode, backups, elevated privileges, side-effect risks, and rollback steps**. Operators need this to judge production safety.

## 9. Writing a playbook using both the module and filter

Suppose a lab host has `/etc/demo-api/app.conf` containing `port=8080`. The playbook below **is strictly read-only**:

**`playbooks/verify-config.yml`**

```yaml
---
- name: Verify application config using internal collection
  hosts: app
  gather_facts: false

  vars:
    app_display_name: "Demo API Staging"

  tasks:
    - name: Normalize service identifier
      ansible.builtin.debug:
        msg: "{{ app_display_name | acme.ops_tools.normalize_service_name }}"

    - name: Confirm configured port exists on host
      acme.ops_tools.config_line_check:
        path: /etc/demo-api/app.conf
        line: "port=8080"
        fail_on_mismatch: true
      register: config_probe

    - name: Validate module return contract
      ansible.builtin.assert:
        that:
          - config_probe.exists
          - config_probe.matches
          - not config_probe.changed
```

Highlights:

- `gather_facts: false` since this check needs only inventory and the target file.
- The filter normalizes the name while rendering the debug message.
- The module reads the file on `app` hosts; missing file or line fails the task.
- The module mutates nothing; `PLAY RECAP` shows `changed=0`.
- `assert` explicitly verifies output fields rather than trusting a "green job."

**Never run against an unprepared host** and blame the module for failing. Use a lab VM and a separate setup playbook with `copy` to create the fixture before running verification.

### Minimal inventory

```yaml
---
all:
  children:
    app:
      hosts:
        app-lab-01:
          ansible_host: 192.0.2.61
      vars:
        ansible_user: automation
```

The IP is from a documentation range. Substitute an authorized lab host, verify SSH host keys, and use valid credentials. If the file is root-readable only, add `become: true` **only on the required task**, avoiding playbook-wide root escalation unnecessarily.

## 10. Verifying documentation and plugin loading

Once the collection lives at `collections/ansible_collections/acme/ops_tools`, run from `repo/` with `./collections` in the collections path (Linux example):

```bash
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

ansible-doc -t module acme.ops_tools.config_line_check
ansible-doc -t filter acme.ops_tools.normalize_service_name
ansible-doc -l | grep acme.ops_tools
```

`ANSIBLE_COLLECTIONS_PATH` must point to the **parent directory of `ansible_collections`**, not `acme/ops_tools`. `ansible-doc` requires no SSH to hosts, as it verifies docs and plugin loading locally on the controller.

If `ansible-doc -t filter` cannot find the plugin or fails to parse docs, check `plugins/filter/`, `DOCUMENTATION` fields, and your Ansible Core version. If the module fails to load, verify namespace, install path, filename, and Python dependencies.

### Playbook syntax check

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-config.yml --syntax-check
```

This assumes inventory and playbook files exist in the project. `--syntax-check` catches structural and resolution issues, yet **does not prove the module can read target files**, test full Python logic, or confirm application health.

## 11. Unit testing the filter plugin

Since the filter is a pure function, it is ideal for testing normal and error cases. Example using `pytest` in the collection harness:

**`tests/unit/plugins/filter/test_normalize_service_name.py`**

```python
import pytest

from ansible.errors import AnsibleFilterError
from ansible_collections.acme.ops_tools.plugins.filter.normalize_service_name import (
    normalize_service_name,
)


def test_normalizes_ascii_name():
    assert normalize_service_name("  Demo API Staging  ") == "demo-api-staging"


def test_collapses_separators():
    assert normalize_service_name("API__Web  02") == "api-web-02"


def test_rejects_non_string():
    with pytest.raises(AnsibleFilterError):
        normalize_service_name(42)


def test_rejects_empty_result():
    with pytest.raises(AnsibleFilterError):
        normalize_service_name("!!!")
```

Also test accented Unicode inputs per your documented policy and special characters. **Never alter the slug algorithm without updating tests and release notes**: a seemingly "cleaner" tweak can silently rename resources created by downstream playbooks.

Running via `ansible-test` requires standard collection layout and installed test dependencies. Unit tests alone do not prove Jinja2 integration; add integration tests ensuring Ansible resolves the FQCN properly.

## 12. Integration testing the module

Modules must be tested under real Ansible execution, because many bugs surface only during Python module packaging and JSON transport over connections.

An integration target can live at:

```text
tests/integration/targets/config_line_check/tasks/main.yml
```

Example creating a fixture in a managed node temp directory and verifying behavior:

```yaml
---
- name: Create temporary directory for integration test
  ansible.builtin.tempfile:
    state: directory
    suffix: config_check
  register: tmp_dir

- name: Exercise module and clean up fixture
  block:
    - name: Create test config file
      ansible.builtin.copy:
        dest: "{{ tmp_dir.path }}/app.conf"
        content: "port=8080\nmode=staging\n"
        mode: "0600"

    - name: Verify existing line
      acme.ops_tools.config_line_check:
        path: "{{ tmp_dir.path }}/app.conf"
        line: "port=8080"
        fail_on_mismatch: true
      register: probe

    - name: Confirm module reports unchanged
      ansible.builtin.assert:
        that:
          - probe.exists
          - probe.matches
          - probe.line_number == 1
          - not probe.changed

    - name: Verify missing line without failing
      acme.ops_tools.config_line_check:
        path: "{{ tmp_dir.path }}/app.conf"
        line: "port=9999"
      register: missing_probe

    - name: Confirm mismatch result
      ansible.builtin.assert:
        that:
          - missing_probe.exists
          - not missing_probe.matches
          - not missing_probe.changed

  always:
    - name: Remove entire test fixture
      ansible.builtin.file:
        path: "{{ tmp_dir.path }}"
        state: absent
```

All `copy`/`file` operations must target **authorized test hosts only**; this target creates and removes temporary files even though the module itself is read-only. To test the module in check mode, stage fixtures **before** enabling `--check`; running `copy` inside check mode will not create the real file.

Inside a standard collection layout, run `ansible-test` per your installed version:

```bash
# From the collection root directory
ansible-test sanity
ansible-test units
ansible-test integration config_line_check
```

Test runners require matching Python interpreters, dependencies, and containers/VMs; some tests require official Ansible-supported environments. Never equate passing `ansible-test sanity` with proof of business correctness.

### Scenarios the module should test

| Scenario | Expected outcome |
| --- | --- |
| UTF-8 file contains exact line | `exists=true`, `matches=true`, accurate `line_number`, `changed=false` |
| File lacks the line | `matches=false`, no failure if strict is false |
| File does not exist | `exists=false`, no failure if strict is false |
| `fail_on_mismatch=true` with missing file/line | Task fails; message does not leak searched content |
| Unreadable file | Task fails with clear message; file untouched |
| Invalid file encoding | Task fails citing UTF-8 limit |
| Running in check mode | Modifies no files; consistent check output |
| Lines with spaces, CRLF | Matches per documented contract |
| Invoking via FQCN post-build/install | Plugin resolves under proper namespace |

These tests catch regressions and breaking changes before downstream roles across multiple repos upgrade collection versions.

## 13. Building the package and testing in a clean environment

From the **collection root directory**:

```bash
cd collections/ansible_collections/acme/ops_tools

ansible-galaxy collection build . \
  --output-path /tmp/ansible-collection-dist
```

With `version: 1.0.0` in `galaxy.yml`, the artifact should be:

```text
/tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz
```

This is a collection distribution archive—do not confuse it with application `tar.gz` bundles deployed to managed nodes.

Install the built package into an isolated test directory to avoid accidentally picking up pre-installed copies:

```bash
ansible-galaxy collection install \
  /tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz \
  -p /tmp/ansible-collection-test

ANSIBLE_COLLECTIONS_PATH=/tmp/ansible-collection-test \
  ansible-doc -t module acme.ops_tools.config_line_check

ANSIBLE_COLLECTIONS_PATH=/tmp/ansible-collection-test \
  ansible-doc -t filter acme.ops_tools.normalize_service_name
```

If tests pass from the source tree yet fail after installing the built tarball, suspect **excluded files, manifest errors, package paths, or missing dependencies**. Always test **the exact artifact users will install**, not just your local working directory.

Inspect the file list inside the tarball before publishing; ensure no private keys, Vault passwords, `.env` files, stale build outputs, logs, test secrets, or Python caches slipped in. Control build contents via metadata/exclusion rules while confirming README and docs are included.

## 14. Managing collection dependencies and versions

A collection can depend on:

1. **Ansible Core:** interpreter versions and plugin/module APIs.
2. **Other collections:** declared in `galaxy.yml` and resolved via Galaxy/Automation Hub.
3. **Python libraries:** cloud SDKs, HTTP clients, or vendor packages. Collection installers do not automatically install these.
4. **Executables / OS packages:** needed on controller or managed node depending on plugin/module type.
5. **External APIs:** endpoints, auth, network, limits, and schema versions.

Example dependency declaration:

```yaml
dependencies:
  ansible.posix: ">=1.5.0,<3.0.0"
```

This illustrates replacing `dependencies: {}` in `galaxy.yml`, not an actual requirement of `config_line_check`. Before publishing, bound version ranges based on your test matrix and compatibility rules. For reproducibility, **consumer manifests** should pin exact collection versions alongside tested Execution Environments.

### Installing via consumer requirements

**`requirements.yml`** in a consumer repository:

```yaml
---
collections:
  - name: acme.ops_tools
    version: "==1.0.0"
```

Install:

```bash
ansible-galaxy collection install -r requirements.yml
```

This works only once `acme.ops_tools` is published to a Galaxy/Automation Hub reachable by the controller. Before publishing, install from the local artifact path as shown in Section 13.

Pinning collection versions prevents pipelines from silently pulling new releases. Still, pinning playbook commits and collection versions **is not enough** if Python/EE runtimes, external APIs, or inventories shift; track every component influencing execution outcomes.

## 15. Release conventions and backward compatibility

Adopt a consistent versioning policy, typically **Semantic Versioning**:

| Change type | Example | Typical version bump |
| --- | --- | --- |
| Bug fix preserving published contract | Proper CRLF handling with identical output | Patch |
| Optional parameter with safe default | Adding `ignore_case` defaulting to false | Minor |
| Incompatible parameter rename or output change | Removing `fail_on_mismatch`; renaming `matches` to `found` | Major |
| Changing slug normalization logic | Some inputs yield different slugs than before | Evaluate as breaking change |
| Raising minimum Python/Ansible Core | Dropping a currently supported runtime | Evaluate and announce clearly |

**`version_added` in module/filter docs** records the collection version that introduced the item. Document versions for new options too, and keep a changelog so consumers can plan upgrades.

Never put `version: 1.0.0` in `galaxy.yml` while citing a different release version in `README.md`. Documentation, artifacts, and Git tags/releases must map one-to-one.

### Release checklist

1. Review code and audit module/plugin privilege scope.
2. Run lint, sanity, unit, and integration suites across the published OS/Ansible matrix.
3. Verify `DOCUMENTATION`, `EXAMPLES`, and `RETURN` via `ansible-doc`.
4. Update `README.md`, upgrade guides, changelog, and version.
5. Build the artifact from the reviewed commit/tag.
6. Inspect exact tarball contents; ensure zero credentials.
7. Install and test **the built tarball**, not just the source tree.
8. Publish to an organization-approved registry with scoped publish permissions.
9. Record checksums/digests or provenance/signatures per supply-chain policy.
10. Bump versions in consumer repositories after staging verification passes.

## 16. Internal publishing and AWX/Automation Controller integration

In enterprise setups, collections are published to a managed **private Automation Hub or Galaxy server**. Overview flow:

```mermaid
flowchart TD
    A["Reviewed collection commit/tag"] --> B["Sanity + unit + integration"]
    B --> C["Build collection tar.gz"]
    C --> D["Inspect artifact and dependencies"]
    D --> E["Publish to internal hub"]
    E --> F["Consumers pin version in requirements"]
    F --> G["Execution Environment / Project Sync"]
    G --> H["Job Template runs in staging"]
    H --> I["Health / run evidence / production release"]
```

Publish command example (**illustrates CLI interface** once Galaxy server and secure credentials are configured):

```bash
ansible-galaxy collection publish \
  /tmp/ansible-collection-dist/acme-ops_tools-1.0.0.tar.gz \
  --server internal_hub
```

This command **pushes the archive to an external repository**; run only when authorized. Configure servers, credentials, and publish rules per your client version; never embed API tokens on the command line or commit configs containing secrets.

### How do AWX jobs receive collections?

Depending on AWX/Controller version and policy, collections can be:

- Baked into an **Execution Environment (EE)** image built and pinned by digest.
- Installed via a Project's `collections/requirements.yml` if Controller supports and enables it.
- Supplied via another platform-supported dependency staging process.

Never assume a collection inside a source repo is automatically visible to job runtimes. In AWX, verify the **actual EE, collection path, dependency manifest, and Job Template**. `ansible-doc` working on your laptop proves nothing about Controller job runtimes.

### Linking Git sources and dependency versions

A useful deployment record captures:

- Git commit of the consumer playbook/role/collection.
- `acme.ops_tools` collection version and installed artifact source.
- Ansible Core, Python, and EE image digest.
- Inventory/limit and job ID.
- Module results, recap, health checks, and errors.
- Approval evidence if applicable.

This enables rapid diagnosis when yesterday's job used module v1.0.0 and today's upgraded to v1.1.0 with altered output semantics.

## 17. Security when writing plugins and modules

Extensions run with controller or managed-node privileges and must be designed securely from day one.

| Risk | Example | Mitigation |
| --- | --- | --- |
| Secrets in logs | Printing API tokens from inputs/outputs | Set `no_log` on options; never debug sensitive data |
| Excessive privileges | Module always requires root | Apply `become` only on tasks needing privilege |
| Unsafe shell commands | Concatenating input straight into shell | Avoid shell; use APIs/argv and validate inputs |
| Insecure file writes | Opening sensitive files with broad default modes | Atomic writes when needed, explicit owner/mode, protect temp files |
| Non-idempotent modules | Rewriting files on every run | Check current state; report `changed` honestly |
| Unstable network dependencies in plugins | Calling APIs during render with no timeout | Set timeouts, bounded retries, document side effects/errors |
| Malicious/outdated dependencies | Installing unvetted SDKs/collections | Pin, scan, review, and use trusted registries |
| Accidental sensitive artifacts | `tar.gz` bundling tokens or keys | Inspect manifests/artifacts, configure ignores and CI gates |
| Mixing code and credentials | Hardcoded API keys inside plugins | Use credential stores/Vault; keep secrets out of source |
| Over-collection of data | Module returns entire configs/`hostvars` | Return only needed fields; enforce access/retention controls |

**`no_log` does not replace permissions and layered safeguards.** If a module takes a `token` option, declare `token=dict(type='str', no_log=True)` in `argument_spec` so Ansible suppresses it in normal output, while also keeping tokens out of messages and tracebacks. Add security tests for secrets prior to release.

Our example filter only transforms strings without network or shell access—a sound pattern keeping Jinja2 expressions *deterministic* and easy to test.

## 18. When build/install succeeds yet users still cannot invoke the module

Common issues:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `couldn't resolve module/action` | Collection missing from search path, wrong namespace, wrong filename | Check `ansible-doc`, `ANSIBLE_COLLECTIONS_PATH`, `ansible_collections` tree |
| Filter error "No filter named ..." | Plugin not loaded or key returned in `filters()` differs | Inspect `plugins/filter/`, FQCN, and `ansible-doc -t filter` |
| Galaxy build rejected | Missing/invalid `galaxy.yml` metadata or bad version | Inspect `galaxy.yml` and build output |
| README has examples yet `ansible-doc` shows nothing | Malformed `DOCUMENTATION` or file excluded from build | Run `ansible-test sanity` and test installed tarball |
| Runs from source, fails from tarball | Build omitted files or path mismatch | Inspect tarball contents and test clean install |
| Module import fails | Missing Python package on node or bad `module_utils` path | Inspect traceback, EE, and managed node environment |
| Always reports changed | Broken `changed` logic | Compare before/after state; add idempotency tests |
| Check mode still writes files | Module ignores `module.check_mode` | Add prediction branch; skip writes in check mode |
| Internal role calls wrong module | Short name collides with another module | Switch to FQCN |
| AWX misses new collection | Stale EE or Project dependency cache | Check job metadata, collection path, EE digest, Project Update |
| New release breaks consumers | Unannounced breaking API change | Check semver/changelog, pin older version, fix/test migration |
| CI publish rejected | Missing token or namespace permissions | Configure publish credentials properly; never print tokens |

**Troubleshoot layer by layer**: source tree → metadata → build artifact → install path → plugin resolution → runtime dependencies → playbook inputs → host behavior. Never patch around issues by copying modules manually into individual playbooks' `library/` folders, which breaks collection version tracking.

## 19. End-to-end hands-on workflow

A repeatable path from lab to release:

```mermaid
flowchart TD
    A["Check if existing module/plugin exists"] --> B["Design input/output contract"]
    B --> C["Create collection and galaxy.yml"]
    C --> D["Write module + filter + docs"]
    D --> E["Sanity, unit, and integration tests"]
    E --> F["Build tar.gz"]
    F --> G["Clean install and test via FQCN"]
    G --> H["Pin version in consumers"]
    H --> I["Approve release and publish"]
    I --> J["Run in staging/CI/AWX and collect evidence"]
```

Recommended practice sequence:

1. Create `acme.ops_tools` via Galaxy CLI in a lab directory.
2. Add `galaxy.yml`, `meta/runtime.yml`, and the two files under `plugins/modules/` and `plugins/filter/`.
3. Write README and docs noting UTF-8/ASCII/check-mode limits.
4. Test `ansible-doc` so consumers can view help.
5. Write filter normalization unit tests and module temp-file integration tests.
6. Run `ansible-test sanity`, `units`, and `integration` in a prepared environment.
7. Build the tarball and install it into a clean collections path.
8. Run a playbook calling the module and filter by FQCN against a test host.
9. Pin collection versions in consumer requirements, checking EE config if using AWX.
10. Tag the release/changelog post-review and archive commit, checksum, and CI evidence.

**You do not need to publish publicly** before testing. Building and installing locally catches structural bugs long before other teams depend on a released version.

## 20. Practice exercises

**Exercise 1 — Pick the right extension type.** For "normalize a name," "check a file on a host," "fetch hosts from an API," "log metrics after each job," and "update a cloud resource," choose among filter, module, inventory plugin, callback, or existing module. Explain execution locations and outputs.

**Exercise 2 — Create the collection.** Initialize `acme.ops_tools` using standard structure. Explain the roles of `galaxy.yml`, `meta/runtime.yml`, `plugins/modules/`, and `plugins/filter/`. Keep all files inside the lab workspace.

**Exercise 3 — Complete the module.** Implement `config_line_check.py` per Section 5. Test against a UTF-8 file containing `port=8080`, then test missing files and missing lines. Verify `changed=false` and `fail_on_mismatch` behavior.

**Exercise 4 — Check mode and idempotence.** Run the module in check mode and twice in normal mode against the same file. Prove no files are modified and both runs report unchanged. Explain why this contract fits read-only modules.

**Exercise 5 — Write the filter.** Implement `normalize_service_name` and test `Demo API Staging`, `API__Web 02`, empty strings, and integers. Define a policy if users supply accented Vietnamese strings.

**Exercise 6 — Usage docs.** Author `README.md` and `docs/usage.md` covering installation, versioning, FQCNs, inputs/outputs, limits, check mode, and examples. Confirm `ansible-doc` renders both module and filter help.

**Exercise 7 — Collection testing.** Write unit tests for the filter and integration tests for the module using `tempfile`/`copy`/`assert`/cleanup. Run them in a prepared lab environment.

**Exercise 8 — Build and clean install.** Build the tarball, install into a directory separate from the source tree, invoke both plugins by FQCN, and inspect archive contents. Explain why testing only from source is insufficient.

**Exercise 9 — Simulate a version bump.** Add an optional filter option, updating changelog and version. State criteria determining when a change requires a major release.

**Exercise 10 — CI and Controller.** Design a pipeline to review, test, build, inspect artifacts, publish internally post-approval, pin versions in EE/Projects, and run staging. List secrets that must never enter packages or logs.

### Self-assessment questions

1. How does a collection differ from a role and a module?
2. Why do FQCNs reduce plugin/module name collisions?
3. What metadata does `galaxy.yml` manage?
4. Why should modules include `DOCUMENTATION`, `EXAMPLES`, and `RETURN`?
5. When do you use `exit_json` versus `fail_json`?
6. Why can a read-only module support check mode while always reporting `changed=false`?
7. What structure does `FilterModule.filters()` return, and where do filters run?
8. When should code be placed in `plugins/module_utils/`?
9. Why test the built tarball artifact rather than only the source tree?
10. Is pinning a Project's Git revision enough to pin a job's collection dependencies?
11. What does `ansible-doc` verify, and what can't it prove?
12. If a collection requires a Python SDK on managed nodes, is declaring it in `galaxy.yml` enough?
13. Why can changing a filter's algorithm be a breaking change?
14. What evidence should be captured to trace which collection version an AWX job used?
15. Why must SSH private keys or Vault passwords never enter collection artifacts?

## Key takeaways

- **Collections are the unit of distribution and versioning** for Ansible content—not just folders of Python scripts.
- **Modules implement task contracts** with inputs/outputs and `changed`/check mode; **filter plugins transform Jinja2 data** under a distinct plugin interface.
- **FQCNs, `galaxy.yml`, and the `ansible_collections` layout** let Ansible resolve components reliably and let users pin exact versions.
- **`DOCUMENTATION`/`EXAMPLES`/`RETURN`, README, and docs** form part of the public API; working code without docs remains risky to operate.
- **Sanity/unit/integration tests plus clean build/install tests** catch defects prior to release.
- **Pinning dependencies, isolating credentials, inspecting artifacts, and recording job evidence** keep collection usage consistent across CI/CD, AWX/Controller, and fleets.
- **Prefer existing modules before extending**, and once built, maintain security, compatibility, and versioning like any real software product.
