# Testing Extension Content with `ansible-test` by Test Type

## 1. Why does Ansible extension code need a dedicated testing workflow?

Ansible already ships many modules, plugins, and collections for managing infrastructure. However, when an organization needs a specialized Jinja2 filter, a module talking to an internal API, a CMDB inventory plugin, or a connection plugin for custom hardware, engineers may have to write **extension content**. That code becomes part of the playbook execution path: a minor bug can misconfigure dozens of hosts or leak secrets.

For example, suppose a team builds a `normalize_label` filter to convert service names into valid labels. The filter must format normal strings properly, reject invalid input, have clear documentation, and work when Ansible actually renders templates. Running `ansible-playbook` once by hand is not enough; you must test logic, plugin structure, and integration.

**`ansible-test`** is the testing tool for `ansible-core` source and Ansible Collections. It runs distinct test suites, most importantly:

- **Sanity tests:** catch syntax errors, coding standards, metadata issues, module/plugin docs, and Ansible conventions.
- **Unit tests:** verify Python logic with deterministic inputs/outputs in isolation, typically using `pytest` and mocks.
- **Integration tests:** execute modules/plugins through real Ansible runs, verifying both returned results and system state.

In the **Extending Ansible** chapter of `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, this lesson connects inventory, playbooks, modules, roles, collections, Jinja2 variables, Ansible Vault, and pre-change verification for consistent multi-host operations.

After this lesson, you will be able to:

1. Select the right test suite based on risk and extension type.
2. Prepare the collection path, `ansible-core` version, and isolated test environment.
3. Run `ansible-test sanity` to check Ansible standards, including documentation and metadata.
4. Write unit tests for Python filters/plugins and run them with `ansible-test units`.
5. Build integration targets with tasks/assertions and execute them via `ansible-test integration`.
6. Evaluate idempotence, check mode, diff mode, failure paths, and cleanup for custom modules.
7. Collect coverage, structure CI gates, triage errors, and bound blast radius when testing against infrastructure.

> **Scope:** This lesson demonstrates testing techniques for extensions inside a **collection source tree**. Code snippets are lab exercises; never run state-mutating integration tests against production. `ansible-test` does not replace code reviews, secret scanning, or dedicated performance/security testing.

## 2. Picking the right test type: what questions must be answered?

| Test type | Primary question | Suitable targets | Bug classes caught |
| --- | --- | --- | --- |
| **Sanity** | Do code and metadata follow Ansible conventions? | Modules, plugins, docs, YAML, package layout | Syntax, imports, formatting, argspec/docs, filenames, style |
| **Unit** | Does a function/branch return right results in isolation? | Filters, lookups, `module_utils`, parsers, helpers, mocked module logic | Edge cases, exceptions, data conversions, branching |
| **Integration** | When Ansible loads a plugin or runs a module for real, is behavior right? | Modules, filters, lookups, inventory, connection/action plugins | Loaders, options, result schemas, state changes, idempotence, check mode |
| **Additional manual/system validation** | Is the real system safe with real credentials, OS, traffic, and permissions? | Cloud/network modules, external APIs, rollouts, performance | Environment compatibility, races, quotas, policies, resilience |

The first three suites **complement one another**; passing sanity does not prove a module executes properly. Passing unit tests does not prove Ansible's loader resolves the FQCN, and passing integration inside a container does not prove compatibility across every OS or cloud API version.

```mermaid
flowchart TD
    A["Collection code change"] --> B["Sanity: syntax, docs, metadata"]
    B --> C{"PASS?"}
    C -- No --> X["Fix structure / docs / lint"]
    C -- Yes --> D["Unit: logic, boundaries, exceptions"]
    D --> E{"PASS?"}
    E -- No --> Y["Fix logic / mocks"]
    E -- Yes --> F["Integration: Ansible loader + modules + state"]
    F --> G{"PASS?"}
    G -- No --> Z["Fix test target / API / runtime"]
    G -- Yes --> H["Verify security and supported environments"]
    H --> I["Review + CI gate + release versioned collection"]
```

Development rule: **fix bugs at the lowest layer that catches them**—do not write slow integration tests merely to check a simple string helper. Conversely, when a module manages external resources, write integration tests to verify real post-task state.

## 3. Collection directory layout recognized by `ansible-test`

In a collection development workspace, the working tree must include the path segment:

```text
.../ansible_collections/<namespace>/<collection_name>/
```

Hypothetical `examplecorp.ops_tools` collection example:

```text
workspace/
└── ansible_collections/
    └── examplecorp/
        └── ops_tools/                       # Run ansible-test from here
            ├── galaxy.yml
            ├── README.md
            ├── plugins/
            │   ├── filter/
            │   │   ├── slugify_label.py
            │   │   └── normalize_label.yml     # Filter sidecar documentation
            │   ├── modules/
            │   │   └── demo_marker.py       # Optional when learning custom modules
            │   └── module_utils/
            │       └── shared_utils.py      # If modules need shared helpers
            └── tests/
                ├── unit/
                │   └── plugins/
                │       └── filter/
                │           └── test_slugify_label.py
                └── integration/
                    └── targets/
                        └── filter_slugify_label/
                            ├── tasks/
                            │   └── main.yml
                            └── aliases       # When required by collection test grouping
```

In this lesson, the three concrete files covered are the filter plugin, unit test, and integration target. `demo_marker.py` and `shared_utils.py` in the tree merely **illustrate possible extension locations**, not mandatory files or provided code. Do not create them unless implementing a module.

Minimal `galaxy.yml` identifying the collection:

```yaml
---
namespace: examplecorp
name: ops_tools
version: 0.1.0
readme: README.md
authors:
  - Platform Team
description: Internal experimental Ansible plugins and modules
license:
  - MIT
tags:
  - infrastructure
  - testing
```

**Note:** `examplecorp` is a **fictional namespace** and `MIT` only illustrates the license field; real projects must use organization-approved namespaces, licenses, and metadata. `README.md` must genuinely exist when packaging the collection.

### Why exact directory placement matters

Collection `ansible-test` runs must start from the **collection root** under `ansible_collections/<namespace>/<name>`. Running from a parent repository folder or an arbitrary plugin folder prevents the tool from discovering the collection, tests, or dependencies. Collection test runners manage their own paths; do not assume `ANSIBLE_COLLECTIONS_PATHS` from an `ansible-playbook` run fixes `ansible-test` discovery.

In Git repositories, inspect `.gitignore`: test files ignored by Git may also be skipped by `ansible-test`, producing a false "PASS" because **the tests never ran**.

## 4. Preparing a reproducible test environment

### 4.1. Minimum prerequisites

- Python and `ansible-core` matching the collection's supported versions.
- The `ansible-test` binary bundled with your `ansible-core` version.
- Source tree matching the collection layout from Section 3.
- Docker or Podman when running suites in containers managed by `ansible-test`.
- Required Python/system dependencies and dependent collections.

Inspection commands in a **dev/lab environment**:

```bash
ansible --version
ansible-test --help
ansible-test sanity --help
ansible-test units --help
ansible-test integration --help
```

If Docker/Podman is available, `--docker default` is recommended for **sanity** and **unit tests** to keep environments consistent. Integration tests can use `--docker default` for OS-independent targets, while tests needing specific distros/services should pick an image listed by `ansible-test integration --help`. Never run one default image for platform-dependent tests and assume parity with production.

### 4.2. Test execution environments differ from production EEs

An AWX/Automation Controller Execution Environment (EE) packages `ansible-core`, collections, and Python/system libraries for **operational jobs**. Meanwhile, `ansible-test --docker` spins up **test containers** defined by `ansible-test` to execute the test runner.

The two may differ in Python versions, OS packages, dependencies, and permissions. Therefore:

1. Validate logic/syntax inside test containers first.
2. Test compatibility across every Python/Ansible version your collection claims to support.
3. If the collection is built into an organizational EE, run smoke tests inside the exact EE image destined for staging.

**Never treat** passing `ansible-test units --docker` as proof that your AWX EE has SDKs like Boto3 or the Kubernetes Python client, or that production credentials work.

### 4.3. Pinning test versions and configurations

In CI, record the exact `ansible-core`, Python, collection source revision, image, and container runtime versions. Some collections maintain dedicated dependency files such as `tests/unit/requirements.txt` for unit tests and integration config files per framework rules. Install only approved dependencies inside isolated environments.

Do not assume a single run tests all Python versions; for a support matrix, run separate jobs with the target `ansible-core`/Python combinations. `--python <version>` selects an interpreter if available in the test environment, **not magically adding every Python version to a Python-3.12-only container**.

## 5. Sanity tests: checking code standards, plugins, and docs

Sanity is the fastest gate before touching credentials or creating resources. It runs static and import checks per content type, such as:

| Sanity test | Primary check | Notable catches |
| --- | --- | --- |
| `compile` | Python syntax compiles cleanly | Missing colons, bad indentation |
| `import` | Code imports cleanly under Ansible rules | Import-time side effects or missing/bad dependencies |
| `validate-modules` | Module metadata, docs, argspecs, conventions | Invalid `DOCUMENTATION`, `EXAMPLES`, `RETURN`, options |
| `ansible-doc` | Plugin/module doc parsing | Broken or mismatched docs |
| `pep8`, `pylint` | Supported Python style and quality checks | Unused imports, disallowed code patterns |
| `yamllint` | YAML structure and style within scope | Malformed YAML, bad indentation |
| `shellcheck` | Shell scripts within scope | Unsafe quoting or escaping |
| `shebang`, `line-endings` | File header and line-ending standards | CRLF or wrong shebangs on executable files |

The exact list varies by `ansible-core` version. Always inspect locally:

```bash
# Run inside .../ansible_collections/examplecorp/ops_tools
ansible-test sanity --list-tests

# Run all enabled sanity checks for the collection.
ansible-test sanity --docker default -v

# Run a single test for focused diagnosis; does not replace the full suite.
ansible-test sanity --docker default --test validate-modules -v
```

`--test validate-modules` is crucial for custom modules, though a collection containing only filter plugins may have no modules to validate. Inspect output and test lists to see what actually ran; never interpret "zero errors" as "all content was verified."

### 5.1. Does sanity catch wrong business logic?

Not necessarily. A function like:

```python
def normalize_label(value):
    return "fixed-label"
```

has valid syntax and clean style, yet obviously fails to normalize inputs. Sanity does not test "business correctness"; write unit tests covering diverse inputs and integration tests proving Ansible loads and invokes the plugin properly.

### 5.2. Never casually silence sanity tests to get a green pipeline

When sanity fails, read the test name and message, fix the code/docs, and re-run. Indiscriminate ignore/skip entries blind the pipeline to regressions. If an exception is genuinely inapplicable, document the reason, scope the ignore narrowly per collection conventions, get it reviewed, and never ignore entire directories.

`ansible-lint` checks playbook/role conventions, which is a **separate tool**; `ansible-lint`, `yamllint`, and `ansible-test sanity` complement each other and are not interchangeable.

## 6. Filter plugin example: an extension testable across all three layers

Let's build a `normalize_label` filter converting service names into lowercase ASCII alphanumeric-and-hyphen slugs. Examples:

| Input | Expected output |
| --- | --- |
| `" Catalog WEB 01 "` | `"catalog-web-01"` |
| `"api__prod"` | `"api-prod"` |
| `"DB-Primary"` | `"db-primary"` |
| `"---"` | Raises error (no valid characters remain) |
| `None` or `42` | Raises error (not a string) |

Defining this behavior upfront establishes a **clear contract** for testing.

File `plugins/filter/slugify_label.py` in `examplecorp.ops_tools`:

```python
import re

from ansible.errors import AnsibleFilterError


def normalize_label(value):
    """Convert a service name into an ASCII slug, rejecting empty results."""
    if not isinstance(value, str):
        raise AnsibleFilterError("normalize_label expects a string")

    result = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not result:
        raise AnsibleFilterError("normalize_label cannot be empty")
    return result


class FilterModule:
    def filters(self):
        return {"normalize_label": normalize_label}
```

This filter is **for demonstration** and is not tuned for international names: non-ASCII characters turn into `-`, so accented Vietnamese input may produce unintended results. If Unicode support is needed, choose an explicit normalization/transliteration strategy and add tests for it.

Filter plugins do not require Ansible to connect to managed nodes: they load and execute on the controller when Ansible evaluates Jinja2. Thus, **unit tests** verify the Python logic directly, while **integration tests** verify Ansible resolves and runs the filter via FQCN.

### 6.1. Adding filter documentation to pass sanity/docs

For `ansible-core` versions supporting filter/test plugin docs (2.14+), add a **YAML sidecar** next to the Python file named after the exported filter: `plugins/filter/normalize_label.yml`. This file belongs **in the learner's practice collection**, not as an extra artifact in this lesson's authoring task.

```yaml
---
DOCUMENTATION:
  name: normalize_label
  short_description: Normalize a service name into a lowercase ASCII label
  description:
    - Converts a service name to lowercase ASCII letters, digits and hyphens.
    - Rejects non-string inputs and inputs without valid characters.
  positional: _input
  options:
    _input:
      description:
        - Service name to normalize.
      type: str
      required: true
EXAMPLES: |
  # Produces catalog-web-01
  {{ ' Catalog WEB 01 ' | examplecorp.ops_tools.normalize_label }}
RETURN:
  _value:
    description: Normalized ASCII service label.
    type: str
```

If one Python file exports multiple filters, each published filter normally requires its **own sidecar doc file**. For other plugin types or framework versions, use the appropriate Python docstring format per official guides. `ansible-doc` provides an extra check:

```bash
ansible-doc -t filter examplecorp.ops_tools.normalize_label
ansible-test sanity --docker default --test ansible-doc -v
```

**Note:** the example docs and plugin enforce ASCII conversion without Vietnamese diacritic transliteration; if a project requires Unicode handling, update implementation, `DOCUMENTATION`, unit tests, and integration tests together to avoid contract drift.

## 7. Unit tests: isolating logic, boundary values, and error paths

Collection unit tests live under `tests/unit/plugins/` mirroring plugin type. For our filter, use:

`tests/unit/plugins/filter/test_slugify_label.py`:

```python
import pytest

from ansible.errors import AnsibleFilterError
from ansible_collections.examplecorp.ops_tools.plugins.filter.slugify_label import (
    FilterModule,
    normalize_label,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Catalog WEB 01 ", "catalog-web-01"),
        ("api__prod", "api-prod"),
        ("DB-Primary", "db-primary"),
        ("api-v2", "api-v2"),
    ],
)
def test_normalize_label_valid(raw, expected):
    assert normalize_label(raw) == expected


@pytest.mark.parametrize("invalid", [None, 42, ["app"]])
def test_normalize_label_rejects_non_string(invalid):
    with pytest.raises(AnsibleFilterError, match="expects a string"):
        normalize_label(invalid)


def test_normalize_label_rejects_empty_result():
    with pytest.raises(AnsibleFilterError, match="cannot be empty"):
        normalize_label("---")


def test_filter_is_exported_under_expected_name():
    registered_filters = FilterModule().filters()
    assert "normalize_label" in registered_filters
    assert registered_filters["normalize_label"]("Web API") == "web-api"
```

These tests check **valid outputs**, intentional bad inputs, and plugin registration under the expected filter name. They still do not prove Ansible's loader finds the plugin by FQCN during playbook rendering; that belongs to the integration layer.

### Running unit tests

From the **collection root**:

```bash
ansible-test units --docker default -v

# Run only the file under active development:
ansible-test units --docker default -v \
  tests/unit/plugins/filter/test_slugify_label.py

# View options supported by your current version:
ansible-test units --help
```

`ansible-test units` invokes the Python test runner (commonly `pytest`). Running inside a container minimizes dependency differences across laptops, though a closed container may still lack collection-specific packages; declare test dependencies properly rather than manually running `pip install` on production systems.

### Should unit tests call live cloud APIs or SSH?

Generally **no**. Unit tests should isolate logic using controlled mocks, stubs, or fixtures:

- For API clients, fake responses for success, timeouts, rate limits, and invalid payloads.
- For parsers, feed sample inputs covering diverse formats and malformed payloads.
- For module helpers, test diff/result transformations without touching real filesystems.

If a test requires live credentials, a running database, or real routers, it is an **integration/system test**, no longer an isolated unit test. Never embed cloud keys, SSH passwords, or API tokens in unit fixtures.

## 8. Integration tests: letting Ansible load the filter and run tasks

Collection integration tests are structured as **test targets** at `tests/integration/targets/<target_name>/`. For modules, target names often match the module name; for other plugins, prefix with the plugin type, such as `filter_slugify_label` or `lookup_foo`.

File `tests/integration/targets/filter_slugify_label/tasks/main.yml`:

```yaml
---
- name: Verify filter when Ansible evaluates Jinja2
  ansible.builtin.assert:
    that:
      - "(' Catalog WEB 01 ' | examplecorp.ops_tools.normalize_label) == 'catalog-web-01'"
      - "('api__prod' | examplecorp.ops_tools.normalize_label) == 'api-prod'"
      - "('DB-Primary' | examplecorp.ops_tools.normalize_label) == 'db-primary'"
    fail_msg: "Filter via FQCN returned unexpected result"

- name: Confirm filter output works in task variables
  ansible.builtin.set_fact:
    generated_label: "{{ 'Service API 02' | examplecorp.ops_tools.normalize_label }}"

- name: Verify result in playbook context
  ansible.builtin.assert:
    that:
      - generated_label == 'service-api-02'
```

`ansible-test integration` runs the target inside Ansible's test harness, loading the plugin by FQCN and catching errors such as undiscovered plugins, misnamed registrations in `filters()`, or Jinja2 evaluation bugs.

If collection CI conventions require `aliases` for integration targets, `tests/integration/targets/filter_slugify_label/aliases` declares the test group, for example:

```text
shippable/posix/group1
```

Group values must match your project's test runner policy and version—never blindly copy `group1` as a universal default. Target aliases govern CI selection and sharding; check `ansible-test integration --list-targets` and current repo conventions.

### Running an isolated integration test

```bash
ansible-test integration --list-targets

# Target uses only filters and assert: suitable for the default test container.
ansible-test integration filter_slugify_label --docker default -v

# For extra diagnostic logging:
ansible-test integration filter_slugify_label --docker default -vvv
```

For integration tests requiring real OS services or package managers, choose a supported distro container instead of `default`. For example, `--docker fedora` works only **if that image appears in `--help` for your installed version**.

> **Important:** Never casually aim `ansible-test integration` at a production remote inventory. Integration targets may create/delete users, files, services, or call APIs. Use authorized containers, VMs, or sandbox accounts/clusters with cleanup.

## 9. Testing custom modules: what more is needed beyond filter plugins?

Filter plugins only transform data; **custom modules** create files, manage services, call APIs, and mutate real state. Integration tests must therefore exercise more branches.

### 9.1. Basic test cycle for an idempotent module

Suppose a hypothetical internal module `examplecorp.ops_tools.lab_marker` manages a `marker` resource in a test environment. A solid integration target should verify:

1. **Initial state:** resource does not exist.
2. **Check mode before creation:** module predicts `changed: true` yet **does not create** the resource.
3. **Real creation:** module reports `changed: true` and the resource exists.
4. **Idempotent repeat:** identical input yields `changed: false`.
5. **Check mode on converged state:** reports `changed: false` and leaves resource untouched.
6. **Configuration update:** module reports change properly when input changes.
7. **Invalid input / missing permissions:** returns meaningful failure without leaving half-applied state.
8. **Cleanup:** removes test resources safely, even on test failure when possible.

Example **task sketch**, valid only if `lab_marker` has been implemented according to the matching contract:

```yaml
---
- name: Predict marker creation in check mode
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  check_mode: true
  register: predicted

- name: Verify module predicts change
  ansible.builtin.assert:
    that:
      - predicted is changed

- name: Create real marker in lab environment
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  register: created

- name: Verify real creation reports changed
  ansible.builtin.assert:
    that:
      - created is changed

- name: Re-run with identical input
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  register: repeated

- name: Confirm idempotence
  ansible.builtin.assert:
    that:
      - repeated is not changed
```

This snippet is a **test design example**, not a built-in Ansible module or an existing file in the demo collection. For real modules, add independent state verification—such as `stat` for files, an API `GET`, or a database query—to prove the resource genuinely exists. **Never trust only the `changed` flag returned by the module under test.**

### 9.2. Check mode and diff mode

If a module claims `check_mode` support, integration tests must confirm the task **makes no system changes** under `check_mode: true` while returning accurate predictions. For `diff`, verify before/after fields omit secrets and accurately represent changes when supported.

Do not assume every module supports check/diff. If `check_mode` is unsupported, test and document actual behavior instead of misleadingly hardcoding `changed: false`.

### 9.3. Error paths and safety

Test invalid paths, conflicting inputs, API rejections, timeouts, and missing resources. Capture failures via `register` to assert on them, distinguishing **expected failures** from infrastructure faults. For example:

```yaml
- name: Test invalid marker name — failure expected
  examplecorp.ops_tools.lab_marker:
    name: ""
    state: present
  register: invalid_result
  ignore_errors: true

- name: Confirm module rejects invalid input
  ansible.builtin.assert:
    that:
      - invalid_result is failed
```

To assert on error messages or codes, match stable substrings or error fields; avoid matching full Python/OS tracebacks or temp paths. Never overuse `ignore_errors: true` in ways that let broken modules pass silently.

## 10. Choosing a test strategy by extension type

| Extension type | Sanity | Unit | Integration |
| --- | --- | --- | --- |
| Jinja2 filter | Syntax/import/style | String transforms, empty input, exceptions | `assert` via filter FQCN during Ansible template evaluation |
| Lookup plugin | Import/docs/style | Mock data sources, timeouts, parsing | Lookup inside a test playbook task |
| Inventory plugin | Metadata/options, YAML and Python | Parsers, host/group/var mapping, mock APIs | `ansible-inventory` on test data; check hosts/groups/vars |
| Custom module | `validate-modules`, docs, argspec | Input helpers, diff, errors, mocked SDK | Create/read/update/delete test resource, idempotence/check mode |
| `module_utils` | Python style/imports | Helpers, serialization, validations | Tested indirectly via modules importing the helper |
| Action plugin | Docs/argspec per plugin type | Controller-side logic, mocks | Ansible task invoking the real action |
| Connection plugin | Plugin conventions/imports | Isolated parsing/auth/packet handling | Connect to an appropriate test device/service |
| Cloud/network plugin | Docs/imports and validation | Mocked API/device responses, retries, errors | Sandbox accounts/test gear, quotas, scoped credentials |

For network/cloud extensions, some integration targets require credentials or hardware unavailable in general PR CI. Categorize and document their prerequisites so they run in dedicated CI lanes; **never use production credentials** just to boost coverage numbers.

## 11. Coverage: finding what has not been tested

Code coverage identifies Python lines executed by tests, though it never guarantees behavioral correctness. A function with 100% line coverage might still lack tests for timeouts, data races, or unusual API responses.

Common commands:

```bash
# Collect coverage data during unit tests.
ansible-test units --docker default --coverage -v

# View coverage summary in terminal.
ansible-test coverage report

# Generate HTML report to inspect uncovered lines.
ansible-test coverage html

# Clear stale coverage data before a fresh run if needed.
ansible-test coverage erase
```

Per documentation, HTML reports are written inside the test runner's output area (default paths may differ between `ansible-core` and collection runs). **Do not hardcode output paths without verifying your `ansible-test` version.** When CI uploads coverage artifacts, exclude any secrets, credentials, or sensitive environment details.

**Coverage should inform decisions**, not act as a vanity metric for rewards or penalties. Critical modules need coverage across error paths, check mode, idempotence, and rollbacks far more than raw line-percentage targets.

### Is integration coverage useful?

Yes, if the test type and runner version support collection coverage. Check `ansible-test integration --help` and pass `--coverage` when supported. Note that integration coverage gets tricky when modules execute inside subprocesses or across remote hosts/containers; verify how instrumentation collects data rather than assuming all code is tracked.

## 12. Structuring CI gates for collections

Effective pipelines progress from **fast/low-risk** to **slow/interactive**:

```mermaid
flowchart TD
    A["Commit/PR under test"] --> B["Sanity suite"]
    B --> C{"PASS?"}
    C -- No --> STOP["Block merge; fix code/docs"]
    C -- Yes --> D["Unit tests + coverage"]
    D --> E{"PASS?"}
    E -- No --> STOP
    E -- Yes --> F["Secret-free integration targets"]
    F --> G{"PASS?"}
    G -- No --> STOP
    G -- Yes --> H["Integration against authorized external sandbox services"]
    H --> I["Review results, policy/security, release collection"]
```

**Why withhold cloud credentials from initial PR jobs?** Sanity/unit tests should run on untrusted PR code without infrastructure tokens. Live integration tests run only in isolated sandboxes after trust/approval checks, using minimal-scope, short-TTL secrets.

### 12.1. Illustrative GitHub Actions workflow

The sample workflow below assumes the repository **holds only the collection source**. It checks out into `ansible_collections/examplecorp/ops_tools` so `ansible-test` recognizes the layout. It **grants no secrets** and runs sanity, units, and filter integration:

```yaml
name: Test examplecorp.ops_tools collection

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - name: Check out collection into proper directory tree
        uses: actions/checkout@v4
        with:
          path: ansible_collections/examplecorp/ops_tools

      - name: Install ansible-test via ansible-core
        run: python -m pip install ansible-core

      - name: Sanity
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test sanity --docker default -v

      - name: Unit
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test units --docker default -v

      - name: Integration for standalone filter
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test integration filter_slugify_label --docker default -v
```

**Do not copy this workflow verbatim into production:** pin `actions/checkout`, `ansible-core`, Python, and test containers using approved commit SHAs and versions. Pipelines must also govern runners, container engines, network policies, CPU/memory limits, log retention, and artifact provenance. Collections with external collection dependencies must also stage those dependencies under the same root or configure runners per `ansible-test` docs; do not assume an isolated repo succeeds with dependencies absent.

### 12.2. Python and Ansible matrix

If a collection supports multiple Python or `ansible-core` versions, define test jobs across your **published compatibility matrix**, such as two `ansible-core` releases and their supported Python interpreters. Do not test against Python versions unsupported by that Ansible release or test container.

Example running unit tests on a specific Python version (when supported by the runner):

```bash
ansible-test units --docker default --python 3.13 \
  tests/unit/plugins/filter/test_slugify_label.py
```

`--python` selects from available test runtimes; **it does not download arbitrary Python versions into any environment**. For Windows, network devices, or clouds, configure dedicated test targets and environments instead of applying a single Python matrix across all targets.

## 13. Separating "collection testing" from "consumer playbook testing"

An essential distinction:

| What needs testing | Right tool / method |
| --- | --- |
| Custom modules/plugins follow Ansible conventions | `ansible-test sanity` |
| Python logic inside plugins/filters/`module_utils` | `ansible-test units` |
| Modules/plugins load and execute properly via Ansible | `ansible-test integration` with targets |
| Team playbooks/YAML are syntactically valid | `ansible-playbook --syntax-check` with inventory/collections |
| Playbooks follow conventions and safe patterns | `ansible-lint` and code review |
| What changes tasks predict against infrastructure | `ansible-playbook --check --diff` when modules support it |
| Real changes are right and leave services healthy | Staging/canary integration, health checks, monitoring |

`ansible-test` **is not a direct replacement** for `ansible-playbook --check` or `--syntax-check`. It tests **Ansible/collection source code** using dedicated conventions and harnesses.

For repositories containing only playbooks/roles **not structured as a collection**, do not force the repo into collection layout just to run `ansible-test`. Validate them with `ansible-lint`, `ansible-playbook --syntax-check`, and appropriate test jobs. When your deliverable is a collection of roles/plugins/modules, `ansible-test` becomes essential.

## 14. Reading and troubleshooting `ansible-test` failures

| Symptom | Common cause | Check / fix |
| --- | --- | --- |
| `ansible-test` fails to recognize collection root | Wrong working directory; path missing `ansible_collections/namespace/name` | Change directory to the collection root |
| `couldn't resolve module/action` in integration | Plugin/collection undiscovered, wrong FQCN, or missing dependency | Verify layout, collection name, plugin file, dependent collections |
| `sanity --test validate-modules` flags doc errors | `DOCUMENTATION`/`EXAMPLES`/`RETURN` or argspec mismatch | Align metadata with module docs and conventions |
| `sanity import` fails | Invalid dependency or import-time side effect | Fix import paths; lazy-load optional deps; declare requirements |
| `units` reports `ModuleNotFoundError` | Missing dependency in test Python environment | Check `tests/unit/requirements.txt`, versions, import paths |
| `units` PASSES while integration FAILS | Direct Python works, loader/task behavior broken | Check FQCN, Jinja2 context, options, result schema |
| Integration target missing from list | Wrong `tests/integration/targets` path, naming, or ignored files | Run `ansible-test integration --list-targets`; check `.gitignore` |
| `--docker` fails to start | Docker/Podman daemon or socket/cgroup/SELinux permissions | Verify container runtime per runner instructions and policy |
| Container has unexpected Python version | `--python` incompatible with image or core | Check `--help`; pick matching test image/Python version |
| Integration mutates real environment | Wrong inventory/credentials or ran outside isolation | Stop test, roll back resources, restrict credentials, isolate sandbox |
| Slow or flaky tests | Live network/API dependencies, timing, ordering, poor cleanup | Isolate fixtures, set clear timeouts, bounded retries, investigate races |
| Low coverage despite passing tests | Unexercised branches or uninstrumented runner code | Add tests for key branches; verify coverage collection setup |

### A time-saving diagnostic sequence

```text
1. Confirm collection root, path, and ansible-core version
2. Run ansible-test sanity --list-tests / integration --list-targets
3. Run only the failing test or target with controlled -v/-vvv
4. Read the failure at its layer: import/docs/pytest/Jinja2/API/connection
5. Check dependencies and Python inside the exact test container
6. Write a minimal regression test for new bugs
7. Fix code or fixtures and re-run that target
8. Re-run full sanity + units + relevant integration suites
9. Verify CI and supported environments prior to release
```

Never expose full test logs publicly if they contain internal inventories or injected credentials. `-vvv` can produce huge logs or leak sensitive details when running integration tests against live APIs.

## 15. Designing reliable integration tests

**A good test does more than run a command—it proves desired state.** For custom modules managing files, cloud resources, or network devices, combine multiple verification layers:

| Test question | Condition to prove |
| --- | --- |
| Does the module create the resource properly? | Resource genuinely exists, confirmed by an independent check |
| Is idempotence accurate? | Re-run with unchanged inputs returns `changed: false` and makes no side changes |
| Is check mode accurate? | Predicts changes while mutating nothing in reality |
| Is diff mode accurate? | Before/after output is accurate and leaks no secrets |
| Is error handling accurate? | Bad input or missing permissions fail cleanly without corrupting state |
| Is cleanup reliable? | Tests leave behind no stray resources, accounts, or files |
| Is version compatibility verified? | Runs across all published Python/`ansible-core`/API versions |
| Is credential scope restricted? | Tests use sandbox identities with zero production privileges |

### Fixtures and isolation

Name test resources uniquely per run or via `tempfile`/ephemeral test namespaces. Avoid static names that collide across concurrent CI jobs. For side-effecting tests, place cleanup inside `always` blocks or teardown fixtures, plus sweeping mechanisms for orphaned resources if runners abort mid-job.

Never assume a test passing "solo on a laptop" is safe for parallel CI. If an API enforces shared rate limits, cap concurrent jobs/targets; avoid cranking `forks` high enough to lock test resources or trigger HTTP 429s.

### Tests with external dependencies must not masquerade as unit tests

A "unit test" that calls a live cloud API and asserts JSON becomes flaky due to network/quotas and requires credentials. Mock the SDK layer in unit tests, reserving live sandbox accounts or containerized services with controlled lifecycles for integration tests.

## 16. Practice exercises

### Exercise 1 — Classify tests by failure type

Given four bugs: (a) a custom module missing `DOCUMENTATION`, (b) a filter returning wrong slugs on double `--` characters, (c) a plugin importing in Python yet invisible to Ansible via FQCN, and (d) a module returning `changed: false` after actually creating a resource. Pick sanity, unit, or integration as the primary suite for each and explain why the other layers still matter.

### Exercise 2 — Implement the filter and unit tests

Create the `examplecorp.ops_tools` lab collection following Section 3; add `plugins/filter/slugify_label.py` and `tests/unit/plugins/filter/test_slugify_label.py`. Add tests for whitespace-only inputs, Unicode characters, and consecutive hyphens. Define expected behavior before editing the plugin.

### Exercise 3 — Run sanity selectively

From the collection root, run `ansible-test sanity --list-tests`, the full sanity suite, and then `--test compile` or `--test import` individually. Deliberately introduce a Python syntax error **in the lab**, verify sanity catches it, fix it, and re-run. Never add ignores to hide errors.

### Exercise 4 — Filter integration via FQCN

Create the `filter_slugify_label` target with `tasks/main.yml` from Section 8. Run `ansible-test integration --list-targets` and execute that target in Docker. Temporarily rename the filter exported in `FilterModule.filters()`, observe the loader/evaluation error, restore it, and confirm PASS.

### Exercise 5 — Design custom module tests

For a hypothetical module creating a ConfigMap or lab marker file, write a test plan covering creation, idempotent re-runs, non-mutating check mode, invalid inputs, permission denied, cleanup, and independent state verification. Specify which steps must be integration tests.

### Exercise 6 — Secret-free PR CI

Review the workflow in Section 12 and propose how to pin `ansible-core`, GitHub Actions SHAs, and collection dependencies. Separate credential-free sanity/unit jobs from sandbox integration jobs, scoping permissions and secret lifetimes on the sandbox lane.

### Exercise 7 — Coverage and regression

Suppose a regression causes `normalize_label(None)` to return an empty string instead of raising `AnsibleFilterError`. Write a failing test first, fix the code, re-run the unit target, and compare coverage. Explain why high coverage alone is insufficient if assertions do not verify exact values/exceptions.

### Self-assessment questions

1. How do the goals of `ansible-test sanity`, `ansible-test units`, and `ansible-test integration` differ?
2. Why must `ansible-test` run from `ansible_collections/<namespace>/<name>`?
3. Is `ansible-test units --docker default` equivalent to running playbooks in a production EE?
4. Why doesn't a passing Python import in a unit test prove Ansible can invoke a filter by FQCN?
5. For a custom module, why verify state using an independent module/API?
6. Why is returning `changed: false` on re-runs a critical module property?
7. When must integration tests run in a sandbox with credentials, and why never production?
8. Do `ansible-lint` and `ansible-playbook --syntax-check` fully replace `ansible-test`?
9. How can 100% code coverage still miss bugs?
10. If an integration target is missing from `--list-targets`, what should you check first?

## 17. Conclusion: combining test suites by risk

**Sanity** ensures extensions follow Ansible conventions; **unit** tests prove individual Python branches; **integration** tests confirm modules/plugins behave properly when Ansible loads and executes them. To maintain a sustainable collection, organize code under `ansible_collections/namespace/name`, invoke `ansible-test` from the collection root, keep tests close to plugins, isolate fixtures, and verify real behavior—especially idempotency, check mode, and expected error paths.

Gate every pull request with fast checks, isolate side-effecting tests in least-privilege sandboxes, pin versions/dependencies, and retain CI evidence. When extensions run inside production roles, inventories, playbooks, or Execution Environments, continue validating compatibility, security, and live health. `ansible-test` is **a quality gate for extension code**, not a blanket guarantee that every infrastructure change is safe.

### Official references

- [Ansible: Testing collections — structure and command examples](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html)
- [Ansible: Testing Ansible and Collections — runner, container, venv, and coverage configuration](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_running_locally.html)
- [Ansible: Sanity Tests — running and selecting `--test`](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_sanity.html)
- [Ansible: Sanity Tests index — checklist for collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing/sanity/index.html)
- [Ansible: Unit Tests — pytest, fixtures, and coverage](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units.html)
- [Ansible: Integration Tests — running test targets](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_integration.html)
- [Ansible: Understanding integration tests — state, idempotence, and check mode](https://docs.ansible.com/projects/ansible/latest/community/collection_contributors/collection_integration_about.html)
- [Ansible: Running integration tests for collections](https://docs.ansible.com/projects/ansible/latest/community/collection_contributors/collection_integration_running.html)
- [Ansible: Writing integration tests and target naming](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html#adding-integration-tests)
- [Ansible: Developing plugins — Filter plugins](https://docs.ansible.com/projects/ansible/latest/plugins/filter.html)
- [Ansible: Adjacent YAML documentation files for filters and tests](https://docs.ansible.com/projects/ansible/latest/dev_guide/sidecar.html)
- [Ansible: Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible: Creating modules — documentation and argument specification](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_documenting.html)
