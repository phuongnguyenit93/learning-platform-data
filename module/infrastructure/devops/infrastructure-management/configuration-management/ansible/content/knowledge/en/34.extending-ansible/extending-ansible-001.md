# Evaluating When to Build a Custom Module or Plugin Instead of Using Existing Content

Ansible provides many ways to automate: built-in modules, playbooks, roles, collections, Jinja2 templates, lookups, filters, inventory plugins, and connection plugins. When encountering a new system or a specialized configuration workflow, a common reflex is to **immediately write a custom Python module or plugin**. That approach is sometimes necessary, but it often creates an extra component that must be tested, released, patched for security, and supported across multiple Ansible versions.

This lesson belongs to the **Extending Ansible** chapter in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module, where learners have already worked with inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, and pre-run change checks across multiple hosts. The goal is not only to know *how* to write an extension, but more importantly to **evaluate when it is worth writing**, when to reuse existing content, and how to justify that engineering decision.

After this lesson, you will be able to:

1. Distinguish between a **module**, **plugin**, **role**, **collection**, and a set of tasks using built-in modules.
2. Prioritize looking for **ansible.builtin** solutions, suitable collections, and playbook/role patterns before building something new.
3. Evaluate requirements for idempotency, check mode, diff, errors, security, performance, reuse scope, and maintenance cost.
4. Choose the right extension point: modules to manage resource state; filter/lookup/inventory/action/connection plugins for their respective needs.
5. Design an input/output contract, tests, and package an extension into a collection with clear permission boundaries.

## 1. Know the right tool before deciding to extend

Ansible components serve different purposes:

| Component | What does it do? | When to prioritize it? |
| --- | --- | --- |
| **Playbook/task** | Orchestrates steps and conditions per host | The workflow can be described using existing modules |
| **Role** | Packages tasks, handlers, defaults, templates, files, and meta | You need to reuse a configuration workflow |
| **Module** | Performs a unit of work/resource management and returns a JSON result | You need a clearly stateful resource interface |
| **Plugin** | Extends an Ansible mechanism: filter, lookup, inventory, connection, callback, action, etc. | You need to change how Ansible retrieves data, connects, renders, or orchestrates |
| **Collection** | Distribution package for modules, plugins, roles, module_utils, docs, and tests | You need to share, version, and release Ansible content |
| **Jinja2 template** | Renders data into text using variables | You only need to generate a config file from prepared data |

**A collection is a packaging mechanism**, not a replacement for a module or plugin. A collection can contain both. Similarly, a role is not a module: a role typically calls multiple modules to execute steps, whereas a module defines a single operation with structured parameters and results.

### Modules and plugins differ in responsibility

Modules such as **ansible.builtin.file**, **ansible.builtin.template**, and **ansible.builtin.uri** are typically invoked from tasks and follow a **changed/failed** state contract. Many modules execute on the managed node; when using **hosts: localhost**, **connection: local**, or **delegate_to: localhost**, the module runs in the designated environment.

Plugins come in several types with different execution locations:

- **Filter plugins** add value transformation functions in Jinja2.
- **Lookup plugins** fetch data from external sources for templating/variables, usually on the control node.
- **Inventory plugins** turn a data source into hosts/groups/vars.
- **Connection plugins** define how to communicate with a target.
- **Callback plugins** handle events and output.
- **Action plugins** run controller-side orchestration logic for a task/module.
- **Strategy plugins** adjust how tasks are scheduled across hosts.

You should not create a new module just to uppercase a string or normalize a name: that is a case for a **filter**. Conversely, you should not write infrastructure configuration changes directly inside a filter; doing so obscures the **changed**, **check mode**, error, and permission models.

## 2. Decision tree: reuse first, extend later

The selection workflow can be represented as follows:

~~~mermaid
flowchart TD
    A[Automation need arises] --> B{Can a built-in module or collection handle it?}
    B -- Yes --> C[Use the right module and test]
    B -- No --> D{Can it be safely composed with multiple tasks/roles?}
    D -- Yes --> E[Use playbook/role with idempotency and verification]
    D -- No --> F{Only need data transformation or a variable source?}
    F -- Yes --> G[Evaluate filter/lookup/inventory plugin]
    F -- No --> H{Need to manage a stateful resource?}
    H -- Yes --> I[Evaluate custom module]
    H -- No --> J[Evaluate action/connection/callback/strategy plugin]
    I --> K[Design API, tests, security, ownership]
    G --> K
    J --> K
    K --> L{Do benefits outweigh ownership costs?}
    L -- No --> M[Simplify requirement or use existing solution]
    L -- Yes --> N[Develop and package into a collection]
~~~

Ask these questions in order:

1. **Does a module already support this resource?** Search by FQCN, such as **ansible.builtin**, **ansible.posix**, vendor collections, or organization-approved collections.
2. **Is the problem a single step or a workflow?** If it only combines template → copy → restart → verify, a role may be sufficient.
3. **Does the requirement truly need logic running in the Ansible engine?** If it only normalizes data in Jinja2, a filter may fit.
4. **Are there desired and current states?** If you need to create/update/delete a resource not supported by existing modules, a custom module becomes worth considering.
5. **Who will maintain the new component over the next two years?** Without an owner, tests, and an upgrade plan, avoid creating an unmaintainable extension.

**Do not choose tools based on programming language preference.** Just because an API can be called from Python does not mean you must write a Python module. Sometimes **ansible.builtin.uri** with a few assertions and verification tasks meets the need completely.

## 3. Systematically searching for existing content

A decision to write custom code is only trustworthy when there is evidence that the closest existing options have been reviewed.

### Start with ansible.builtin

Common examples that solve most tasks:

| Need | Content to check first | Reason |
| --- | --- | --- |
| Manage files/owner/mode | **ansible.builtin.file**, **copy**, **template** | Declarative state, mode handling, and re-run capability |
| Packages/services | **ansible.builtin.package**, **service**, **systemd_service** | Avoids manual shell checks |
| Call an HTTP API | **ansible.builtin.uri** | Supports methods, status codes, headers, JSON, and TLS options |
| Download artifacts | **ansible.builtin.get_url** | Built-in checksum and validation |
| Inspect file metadata | **ansible.builtin.stat** | Avoids pulling entire files to the controller |
| Read/query variable data | **lookup/query**, built-in filters | Avoids writing duplicate lookups/filters |
| Enforce policies | **ansible.builtin.assert**, **fail** | Returns a clear FAIL when preflight checks fail |
| Organize workflows | **include_tasks**, **import_role**, **roles** | No new module needed for orchestration logic |

For example, a configuration file managed via a Jinja2 template, validated for syntax before writing, and reloaded via a handler generally **does not need a custom Python module**.

### Next, check collections

Consider content from vendor or community collections when they meet these criteria:

- Documentation and examples applicable to your **platform/API version**.
- Support for the **ansible-core/Python/SDK** versions used by the runner.
- Suitable contracts for **state, check mode, diff, idempotence, and return values**.
- Acceptable support policy, issue handling, security posture, and bug-fix cadence.
- License and distribution source approved by your organization.
- Ability to use a stable FQCN and pin versions in the project.

Inspect your prepared environment:

~~~bash
ansible-playbook --version
ansible-galaxy collection list

# View parameters and requirements of built-in modules
ansible-doc -t module ansible.builtin.uri
ansible-doc -t module ansible.builtin.template

# Example: run only when the corresponding collection is installed
ansible-doc -t module community.general.some_module
~~~

**community.general.some_module** is an illustrative name and is not guaranteed to exist as a real module. In practice, replace it with a **verified exact FQCN** before running **ansible-doc**.

**Do not judge by module name alone.** A module named similarly to a resource that lacks the capabilities you need—such as deletion, pagination, check mode, a new API field, or required permissions—may not be a safe choice.

## 4. Signs you do not need to write an extension yet

Before writing new code, check the following scenarios.

### You only need to group tasks and variables into a role

If multiple teams are repeating:

~~~yaml
- name: Create configuration directory
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: example-app
    mode: '0750'

- name: Render configuration file
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example-app
    mode: '0640'
  notify: Restart example app
~~~

This is a **sequence of existing operations** and should be packaged into an **app_config** role with defaults/argument_specs/handlers/tests, rather than writing a new module to create directories and render Jinja2 templates.

### You only need a simple Jinja2 transformation

~~~jinja2
{{ service_name | lower | trim | replace(' ', '-') }}
~~~

If the normalization rule consists only of obvious transformations, built-in filters are easier to review. Only consider a custom filter plugin when there is a **complex schema and many edge cases**, wide reuse across projects, or a need for consistent errors/validation.

### You only need a few API calls

If an API has only one read endpoint and one state-update endpoint, **ansible.builtin.uri** may be enough. If later you need pagination, complex resource diffing, an error taxonomy, retry/backoff, or recurring resource relationships across many projects, the value of a custom module increases.

### You are only missing a single shell command

**ansible.builtin.command** or **shell** may be necessary when a specialized tool has no module, but you must account for:

- When is the task considered **changed**?
- Can it be re-run without causing unnecessary changes?
- What will **check mode** report?
- Are inputs separated into argv or properly escaped to prevent injection?
- If the command fails mid-way, what state is the system left in?
- Could an existing module be used instead?

Abusing **shell** to avoid finding a better module strips playbooks of declarativeness and testability, but **a command with clear guards** is still better than rushing to build an unmaintained module.

## 5. Evaluating benefits versus ownership cost

A custom module or plugin creates an **internal API**. Users need to trust that API and be able to upgrade it. You can evaluate it against these criteria:

| Criterion | Favors reuse | Favors custom |
| --- | --- | --- |
| Repetition level | Used in a single small role | Used across many teams and playbooks |
| Existing module support | Covers most use cases | Missing core operations, hard to compose safely |
| Resource state | Easy GET/compare/PUT in a few tasks | Complex, requires consistent reconciliation |
| API surface | Stable, well-documented | Proprietary API with custom invariants |
| Check/diff/rollback | Handled by existing modules | Needs specialized model and clear audit trail |
| Performance | Few API calls, small data | Many loops; a dedicated client can reduce calls |
| Security | Credentials/permissions already managed | Needs abstraction to reduce secret exposure and injection risk |
| Testing/ownership | No team to maintain custom code | Dedicated owner, CI, versioning, and upgrade support |
| Compatibility | Active upstream | Upstream dropped support for required platform |

**There is no fixed numeric threshold** like "more than three tasks requires a module." Three tasks for GET/PUT/verify can be very clear; a single shell task lacking idempotence can pose high risk. Base the decision on **correctness, risk, maintainability, and actual operational cost**.

### Often overlooked costs

- Writing documentation, examples, argument specs, return values, and changelogs.
- Testing for API errors, timeouts, rate limits, SSL, permissions, and invalid inputs.
- Testing idempotency, check mode, diff, and changed status.
- Upgrading Python, ansible-core, SDKs, collections, and Execution Environments.
- Patching CVEs/dependencies and ensuring secrets never leak into logs.
- Managing packages/namespaces/FQCNs and released versions.
- Supporting users when the vendor API changes.

If you use a well-supported existing module, most of this cost stays upstream, leaving your team focused on integration testing.

## 6. Example: try uri and a playbook before writing a module

Suppose an **internal service catalog API** has an **entry** resource, where each entry has a **tier** attribute of **bronze/silver/gold**. Hypothetical API:

- **GET /api/v1/entries/{name}** returns **200** and JSON containing **tier**, or **404** when it does not exist.
- **PUT /api/v1/entries/{name}** with JSON **{"tier": "..."}** creates/updates the entry and returns **200/201/204**.
- HTTPS uses a trusted certificate; bearer token has scoped permissions.
- The API's PUT is designed to set the **desired state**, without creating new records or unintended side events on every call.

With this simple contract, a playbook can declare the state using built-in modules:

~~~yaml
---
- name: Sync a test entry to the service catalog
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    catalog_api_base: "https://catalog.example.invalid/api/v1"
    catalog_entry_name: "example-app"
    catalog_desired_tier: "silver"

  tasks:
    - name: Validate inputs before calling the API
      ansible.builtin.assert:
        that:
          - catalog_entry_name is match('^[a-z0-9][a-z0-9-]{0,62}$')
          - catalog_desired_tier in ['bronze', 'silver', 'gold']
          - vault_catalog_api_token is defined
          - vault_catalog_api_token | length > 0
        fail_msg: Invalid input or API credential.
      no_log: true

    - name: Read current entry
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: GET
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        return_content: true
        status_code:
          - 200
          - 404
        validate_certs: true
        timeout: 15
      register: catalog_current
      changed_when: false
      no_log: true

    - name: PUT only when entry is missing or tier differs
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: PUT
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        body_format: json
        body:
          tier: "{{ catalog_desired_tier }}"
        status_code:
          - 200
          - 201
          - 204
        validate_certs: true
        timeout: 15
      when: >-
        catalog_current.status == 404 or
        (catalog_current.json.tier | default('')) != catalog_desired_tier
      no_log: true

    - name: Re-read entry after operation
      ansible.builtin.uri:
        url: "{{ catalog_api_base }}/entries/{{ catalog_entry_name }}"
        method: GET
        headers:
          Authorization: "Bearer {{ vault_catalog_api_token }}"
        status_code: 200
        return_content: true
        validate_certs: true
        timeout: 15
      register: catalog_verified
      changed_when: false
      no_log: true

    - name: Confirm business state
      ansible.builtin.assert:
        that:
          - catalog_verified.json.tier | default('') == catalog_desired_tier
        fail_msg: Catalog entry is not in the desired state.
~~~

**This is a hypothetical API**, not a publicly runnable endpoint. The **example.invalid** domain is used to avoid confusion with production. The **vault_catalog_api_token** variable must be provided via Vault or a secret manager, never stored in plaintext in the repository.

### What the example solves

- Reads the current state before writing.
- Skips PUT when the tier already matches; a skipped PUT task reports no change.
- Sends strongly typed JSON.
- Verifies the result after the API returns success.
- Uses HTTPS and **validate_certs: true**, without printing tokens or sensitive bodies to logs.
- Runs on localhost, keeping the execution environment and network access to the API well-defined.

### What the example does not fully solve

- **Check mode:** the **uri** task is not a full resource reconciliation model with native check-mode support like a dedicated module. You must explicitly design read/prediction logic for **--check**, without assuming PUT will be simulated cleanly.
- **Race condition:** the resource could change between GET and PUT; if the API supports ETag/If-Match, consider optimistic concurrency.
- **Rate limit/retry:** the API may return 429, 5xx, or timeouts; you need bounded retry policies and classification of retryable errors.
- **Diff:** the playbook does not emit a structured diff with sensitive fields redacted.
- **Security:** the API might return sensitive data; **no_log** hides Ansible task output, but does not solve logging at every layer.
- **Scale:** if many roles duplicate the GET/PUT/verify sequence, the code becomes hard to maintain and API call volume can grow.
- **Business correctness:** you must verify that PUT is truly idempotent under vendor semantics. Not every PUT is free of side effects.

If these risks recur across multiple projects, a **custom resource module** can provide a better interface.

## 7. When is a custom module truly worth the investment?

A **custom module** is appropriate when you have a unit of operation with a **desired state** that Ansible needs to manage as a resource.

Service catalog example:

~~~yaml
- name: Set service tier
  acme.ops.catalog_entry:
    name: example-app
    tier: silver
    state: present
  register: catalog_change
~~~

This is an **illustrative FQCN for a nonexistent module**. It shows the intended contract after development, not runnable code before the collection is installed.

A real module should take responsibility for:

1. **Reading current state** and detecting missing/existing resources.
2. **Comparing** against the desired state using structured rules.
3. **Predicting changes in check mode** without performing write operations.
4. **Applying changes only when needed**; supporting safe retries or concurrency handling.
5. **Verifying** state after writing, or clearly documenting limits when the API is asynchronous.
6. **Returning results** containing changed, log-safe details, and clearly categorized errors.
7. **Preventing secret leaks**, enforcing TLS validation, timeouts, and error handling.
8. **Having tests** verifying idempotency on re-runs so callers do not need to guess `failed_when`/`changed_when`.

### Signs to build a module rather than a role using uri

- The API has multiple **present/absent/update** operations, optional fields, and patch semantics.
- Multiple playbooks implement the same state rules and error checks.
- Consistent **idempotence/check mode/diff** is required across all invocations.
- Handling pagination, async polling, ETags, retry/backoff, and stability is needed.
- Results need to be normalized for downstream tasks instead of parsing raw HTTP responses.
- Business users should declare **state: present**, not write low-level API steps.

Do not write a custom module if the only issue is **one missing option** in an actively maintained upstream module. When appropriate, open an upstream issue/PR to avoid maintaining a long-term private fork.

## 8. Module contract: inputs, state, errors, and outputs

Before coding, draft a **module contract** for users to review:

| Area | Proposed contract |
| --- | --- |
| FQCN | **acme.ops.catalog_entry** |
| Resource identity | **name** required; must not contain characters that corrupt URLs/paths |
| Desired state | **state: present/absent**, **tier** when present |
| Endpoint/auth | **api_url**, **api_token**, **validate_certs**, **timeout** |
| Secrets | **api_token** has **no_log: true** in the argument spec |
| Idempotence | Resource already matches → **changed: false** |
| Check mode | Predicts create/update/delete without calling write APIs |
| Diff | Before/after for non-sensitive fields, if supported |
| Errors | Not found, insufficient permissions, invalid schema, network error, conflict |
| Results | **changed**, id/name, safe state, and required metadata |
| Runtime | Runs on localhost/controller when using local Python SDK/APIs |
| Tests | Create, update, delete, re-run, 403/404/409/429/5xx errors, check mode |

**A module is not just a wrapper around an HTTP request.** Its primary value lies in its resource contract, stable semantics, error handling, and operational support within Ansible.

### Sketching the reconcile logic

The following is **design pseudocode**, not a runnable module—the **read_resource**, **apply_resource**, and **remove_resource** functions must be implemented, tested, and validated against the real API:

~~~python
def reconcile(module):
    desired = module.params
    current = read_resource(desired["name"])

    plan = compare_resource(current, desired)
    if not plan.needs_change:
        module.exit_json(changed=False, resource=plan.safe_summary)

    if module.check_mode:
        module.exit_json(
            changed=True,
            resource=plan.safe_summary,
            would_change=plan.safe_diff,
        )

    if desired["state"] == "absent":
        remove_resource(desired["name"])
    else:
        apply_resource(desired)

    verified = read_resource(desired["name"])
    if not matches_desired_state(verified, desired):
        module.fail_json(msg="Post-check did not match desired state")

    module.exit_json(changed=True, resource=safe_summary(verified))
~~~

**Do not treat pseudocode as a complete solution.** A real module must handle cases where the resource is already absent before deletion, HTTP/auth errors, async API callbacks, timeouts, JSON response parsing, conflicts, and exceptions. Additionally, if the API returns sensitive fields, **safe_summary** must not include tokens or secrets.

### Using AnsibleModule responsibly

For Python modules, **AnsibleModule** from **ansible.module_utils.basic** supports declaring **argument_spec**, validating parameters, **supports_check_mode**, reading **module.params**, and returning results via **exit_json/fail_json**. Initialization example:

~~~python
from ansible.module_utils.basic import AnsibleModule

module = AnsibleModule(
    argument_spec=dict(
        name=dict(type="str", required=True),
        state=dict(type="str", choices=["present", "absent"], default="present"),
        tier=dict(type="str", choices=["bronze", "silver", "gold"]),
        api_url=dict(type="str", required=True),
        api_token=dict(type="str", required=True, no_log=True),
        validate_certs=dict(type="bool", default=True),
        timeout=dict(type="int", default=15),
    ),
    required_if=[("state", "present", ["tier"])],
    supports_check_mode=True,
)
~~~

This is an **argument spec configuration snippet** without **main()**, an API client, or reconcile logic, so it is **not a complete runnable module**. Its value is demonstrating that schema and sensitive data classification are enforced right at the interface.

When setting **supports_check_mode=True**, the module **must genuinely perform no writes in check mode**. Setting the flag while still calling create/update/delete APIs is a critical bug.

## 9. When to write a plugin instead of a module?

Plugins extend Ansible's core mechanisms rather than implementing a single resource operation.

| Plugin type | When to consider | When to avoid |
| --- | --- | --- |
| **Filter** | Normalize, validate, or transform a Jinja2 value | Needs to call write APIs or manage state |
| **Test** | Check a conditional rule in Jinja2 | Simple built-in comparison is enough |
| **Lookup** | Read controller-side metadata/secrets under a clear contract | Intended to cause side effects or fetch large datasets per host |
| **Inventory** | Dynamic CMDB/API source providing hosts/groups/vars | Small static host list can use YAML inventory |
| **Connection** | Specialized target management protocol not yet supported | Built-in SSH/WinRM/network_cli/HTTPAPI suffices |
| **Callback** | Emit metrics/events matching an organization's audit schema | Normal stdout/debug output is enough |
| **Action** | Controller-side logic before/after a module, local file transfer, or coordination | Standard tasks already have module support |
| **Strategy** | Very specific task scheduling across hosts | **serial**, **forks**, **throttle**, or built-in strategies suffice |
| **Vars** | Load variables from custom sources/rules with a fitting lifecycle | group_vars/host_vars/Vault or existing lookups work |

**Do not write a custom connection plugin** just to switch from SSH to a protocol already supported in **ansible.netcommon** or a vendor collection. A connection plugin must manage sessions, auth, transport, errors, and security, carrying high maintenance costs.

**Do not write a callback plugin** just to dump all variables for every host. That easily bloats logs and exposes credentials, especially in AWX/Controller.

### Distinguishing lookup and filter

- **Lookup:** reaches out to an external source or the controller environment to **fetch data**, such as reading files, querying a metadata store, or retrieving allowed values.
- **Filter:** takes an existing value and **transforms/validates data**, such as normalizing a slug or checking a format.

Many filters act as pure functions, making them easy to test and free of side effects. A lookup calling an API can incur network overhead, hit rate limits, and require caching and permissions. Both can be evaluated repeatedly in Jinja2, so consider scope and data size carefully.

## 10. Example of a small but high-value reusable filter plugin

Suppose multiple roles need to normalize a **service identifier** under a strict contract:

- Accepts strings only.
- Trims leading/trailing whitespace and converts to lowercase.
- After normalization, allows only lowercase ASCII letters, digits, dots, hyphens, and underscores.
- Length between 1–63 characters.
- First character must be a letter or digit.
- Invalid input raises a clear error instead of silently turning into a different resource name.

If this rule is used in multiple places, a **filter plugin** with unit tests avoids duplicating long Jinja2 expressions.

Illustrative collection layout:

~~~text
ansible_collections/
└── acme/
    └── ops/
        ├── galaxy.yml
        ├── plugins/
        │   └── filter/
        │       └── normalize_service_id.py
        └── tests/
            └── unit/
                └── plugins/
                    └── filter/
                        └── ...
~~~

**plugins/filter/normalize_service_id.py**:

~~~python
import re
from ansible.errors import AnsibleFilterError


_VALID = re.compile(r"[a-z0-9][a-z0-9._-]{0,62}\Z")


def normalize_service_id(value):
    if not isinstance(value, str):
        raise AnsibleFilterError(
            "normalize_service_id expects a string"
        )

    normalized = value.strip().lower()

    if not _VALID.fullmatch(normalized):
        raise AnsibleFilterError(
            "service id must be 1-63 ASCII letters/digits/._- "
            "and start with a letter or digit"
        )

    return normalized


class FilterModule:
    def filters(self):
        return {
            "normalize_service_id": normalize_service_id,
        }
~~~

Invoking via the collection FQCN:

~~~yaml
- name: Verify service identifier
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    service_name: " Example-App "

  tasks:
    - name: Normalize name
      ansible.builtin.set_fact:
        safe_service_id: "{{ service_name | acme.ops.normalize_service_id }}"

    - name: Confirm expected result
      ansible.builtin.assert:
        that:
          - safe_service_id == 'example-app'
~~~

**acme.ops** is an illustrative namespace/collection; the filter works only after the collection is built/installed into a path discoverable by Ansible. The code does not modify hosts or call APIs, so it does not need a module or mark **changed** on an external resource. **set_fact** stores the variable for later tasks; it does not mean a filter is a state-management module.

### When is even this filter unnecessary?

If a role only uses **service_name | lower | trim** without complex validation, a custom filter adds an unnecessary dependency. When the rule affects filenames, IAM resources, or DNS, having **a shared validation contract and unit tests** delivers real value.

**Note:** Python's **lower()** handles Unicode, but the final regex accepts only ASCII per the example's requirements. This is intentional so out-of-policy identifiers are not silently altered.

## 11. Choosing the right inventory, lookup, or action plugin for the job

### Dynamic inventory cases

Suppose an organization stores hosts in a CMDB. An **inventory plugin** can:

- Authenticate to the CMDB using an approved secret source.
- Fetch only hosts matching the desired environment/site/tag.
- Build groups and hostvars according to a defined schema.
- Use reasonable caching/TTL, and handle pagination and rate limits.
- Fail clearly when the API lacks data or credentials are invalid.

Before writing a plugin, check whether an existing inventory collection supports that CMDB/cloud, or use **ansible.builtin.constructed** alongside existing inventory to build conditional groups. If the source can export stable YAML in CI, a **controlled static inventory generation** is sometimes easier to operate than a dynamic plugin running on every execution.

**Never let an inventory plugin modify CMDB resources** while listing hosts. Target discovery must have read-only semantics, be verifiable, and cause no side effects.

### Custom lookup cases

A lookup may fit when a project must read a config value from an internal metadata store lacking a standard integration. Key requirements:

- Strongly typed inputs, bounded result counts, and timeouts.
- Never leak secrets into logs or exceptions.
- Cache with TTL when permitted and understand stale-data risks.
- Perform no write operations during template rendering.
- Understand that lookups evaluate **on the controller** and may repeat per host/task.

If you only need to read a key from a YAML file in the project, use built-in lookups/filters before writing a plugin.

### Action plugin cases

An **action plugin** executes on the controller and can orchestrate supporting logic for an action/module—such as transferring files, preparing data, or performing controller-side operations before calling a module. This is a complex extension level: you must understand task context, connections, result handling, and Ansible plugin internals.

If the requirement is simply calling a REST API via localhost, **a module with hosts: localhost** or **ansible.builtin.uri** is usually simpler and easier to test than creating an action plugin.

## 12. Execution location, interpreter, and dependencies

One common reason custom extensions fail is placing code or SDKs in the wrong location.

~~~mermaid
flowchart LR
    A[Playbook + inventory] --> B[Control node / Execution Environment]
    B --> C[Filter, lookup, inventory, action plugins]
    B --> D{Where the module runs}
    D -->|Remote| E[Managed Linux/Windows/network target]
    D -->|Local/delegated| F[Controller or delegated host]
    E --> G[State/OS/API]
    F --> G
~~~

Key points to remember:

- **Filter/lookup/inventory/action plugins** typically run on the controller/Ansible process. They need Python dependencies in the **Execution Environment** or controller virtual environment.
- **Standard Python modules** may be transferred to the managed node over the connection, so the target machine needs a compatible Python interpreter and dependencies if the module runs remotely.
- With **hosts: localhost**, **connection: local**, or **delegate_to: localhost**, API modules can use SDKs inside the EE/control node. Check **ansible_python_interpreter** when needed.
- Network devices via **network_cli** have their own plugin/module model; do not assume Python exists on a router.
- **module_utils** lets modules share code within a collection, but it does not automatically place dependencies into the right interpreter; packages must be declared/installed where the code executes.

### Dependency matrix to document before development

| Component | Where it is needed | Example |
| --- | --- | --- |
| ansible-core and collection | Control node/EE | Modules/plugins resolved by FQCN |
| Filter/lookup Python libraries | Control node/EE | JSON parser / appropriate SDK |
| Remote module Python libraries | Managed node | Module running over SSH using a remote SDK |
| Local API module Python libraries | EE/controller | Module calling REST/cloud APIs on localhost |
| Remote executables | Managed node | CLI invoked by a module/command |
| SSH credentials/secrets | Provided per run where used | Vault/secret manager/Controller credentials |

The **Execution Environment** lesson is especially relevant here: a custom plugin working on a laptop may fail in CI if the image lacks the collection or Python SDK. Pinning dependencies, building the image, verifying imports, and running integration tests inside the **actual EE image** prevents environment drift.

## 13. Idempotency, check mode, and diff: minimum acceptance criteria

### Idempotency

A configuration management operation should converge toward the desired state:

~~~text
Run 1: current state differs from desired -> apply change, changed=true
Run 2: current state already matches -> no further writes, changed=false
~~~

Do not rely solely on exit code 0. An API may return HTTP 200 without applying the state, or return 202 for an asynchronous job. Custom modules must understand resource semantics and verify enough to report **changed** accurately.

### Check mode

When a user runs:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/site.yml --check
~~~

A module supporting check mode must **make no changes** while still predicting whether changes are needed based on readable data. If the module cannot predict safely, it must document the limitation and reflect it accurately in implementation/docs; never report a false PASS.

For modules with write actions, tests should intentionally introduce state drift and verify **no PUT/DELETE API calls occur** during check mode.

### Diff and sensitive data

Some modules can emit a before/after **diff** to aid review. If implemented, you should:

- Display only non-sensitive fields.
- Avoid exposing tokens, passwords, private keys, or raw configs.
- Exclude bodies containing secrets from **module.exit_json**, exceptions, or debug output.
- Distinguish between predicted diffs in check mode and diffs of applied state.

**changed=true** does not mean post-change verification succeeded. For asynchronous resources, implement appropriate **pending**/polling states with timeouts and clear FAIL rules.

## 14. Security in custom modules and plugins

Extensions are code loaded and executed by Ansible with the privileges of the running job. A module/plugin from an untrusted source can read variables, credentials, or perform network/file I/O. Therefore, review rigor must match the runner's privilege level.

| Risk | Mitigation |
| --- | --- |
| Libraries/plugins loaded from untrusted sources | Pin collections/versions, use approved registries, review code and provenance |
| Token exposed in output | **no_log** on argument spec and task; never return raw tokens |
| TLS disabled as a "quick fix" | Validate certificates and configure proper CAs |
| Shell injection | Avoid shell; use parameterized APIs/libraries and validate inputs |
| Writing to wrong cloud account/cluster | Preflight identity/context/inventory checks and least-privilege permissions |
| Unintended resource deletion | **state: absent** contract, owner/scope guards, check mode |
| Oversized external payloads | Server-side filtering, pagination, timeouts, input bounds |
| Secrets leaked in error messages | Redact sensitive data in fail_json/exceptions |
| Retries causing duplicate side effects | Idempotency keys, state comparisons, conflict handling |
| Unauthorized tampering with collection code | Branch protection, reviews, artifact integrity |

### Special notes for lookups and filters

Filters should behave as **pure functions** without side effects. A filter sending write requests to an API inside Jinja2 can execute repeatedly during rendering and lacks Ansible task controls like **changed/check mode**.

Lookups reading secrets also require strict cache and logging limits. **no_log** on a task consuming a secret helps limit output exposure, but does not replace reviewing the lookup code, controller permissions, or where data is stored.

### Do not turn plugins into a bypass for approval gates

If production is protected by an AWX/Controller workflow or CI/CD gate, never build an action plugin that calls production APIs during a PR lint/syntax-check step. Even if a playbook has no deploy task, **plugin code with side effects** can violate trust boundaries.

Extensions must be subject to the same provenance checks, permissions, and result verification as any automation capable of modifying systems.

## 15. Organizing custom extensions in a collection

When a custom module/plugin is truly needed long-term, package it in a namespaced, versioned collection structure:

~~~text
ansible_collections/
└── acme/
    └── ops/
        ├── galaxy.yml
        ├── README.md
        ├── CHANGELOG.md
        ├── plugins/
        │   ├── modules/
        │   │   └── catalog_entry.py
        │   ├── module_utils/
        │   │   └── catalog_client.py
        │   ├── filter/
        │   │   └── normalize_service_id.py
        │   └── inventory/
        │       └── catalog_inventory.py
        ├── roles/
        │   └── catalog_service/
        └── tests/
            ├── unit/
            └── integration/
~~~

**This is an example structure**, not a requirement that every project create every module/plugin type. Create only the components actually used; avoid empty plugins or collections cluttered with unmaintained APIs.

### Distribution package and versioning

The **galaxy.yml** file describes collection metadata; define namespace, name, version, authors, readme, description, and license according to your tooling schema. You should:

- Follow semantic versioning or a published consistent versioning policy.
- Clearly document required parameters, defaults, secrets, and module responses.
- Maintain a changelog when behavior changes, especially **changed**, check mode, and return values.
- Provide upgrade guides and ansible-core/Python/API compatibility notes.
- Keep tests running against the real environment matrix your organization supports.

Example tool commands (run from the appropriate **collection root directory**):

~~~bash
# Read module documentation once the collection is installed in the right path
ansible-doc -t module acme.ops.catalog_entry

# Read custom filter documentation
ansible-doc -t filter acme.ops.normalize_service_id

# Common test commands once the environment is prepared
ansible-test sanity
ansible-test units
ansible-test integration
~~~

**ansible-test** commands require the proper collection layout and test dependencies. The **integration** command may require mock services, containers, or a safe lab. **Never run integration tests capable of creating/deleting real resources against production**.

### Should you contribute upstream?

If the issue is a bug or missing option in a widely used collection, consider submitting an upstream issue/PR instead of copying a module into a private fork. That reduces long-term technical debt. However, for internal APIs that cannot be made public, an internal collection and private release process make more sense.

## 16. Testing strategy for extensions

A custom module/plugin needs multi-level testing, not just a single task run on a laptop.

### Unit tests

- Filters: valid strings, whitespace, Unicode, numbers, invalid types, and edge cases.
- Modules: comparing desired/current across states, ensuring no write API calls occur when unnecessary.
- HTTP clients: network errors, timeouts, 401/403, 404, 409, 429, and 5xx.
- Secrets: tokens do not appear in responses or sanitized exceptions.
- Mapping: JSON fields map to the expected schema without missing values.

### Sanity checks

**ansible-test sanity** checks structural rules, documentation, and coding standards expected by Ansible. Run it against the tool versions matching the collection, surfacing clear errors to block unready code from merging.

### Integration tests

In a test environment with a mock API or sandbox:

| Scenario | Expected result |
| --- | --- |
| Resource absent, state present | Created properly and changed=true |
| Resource already matches | No writes, changed=false |
| Resource differs from desired | Updated once and changed=true |
| Re-run after success | changed=false |
| Check mode when resource missing | Predicts changed=true, no write API calls |
| State absent when resource already missing | changed=false |
| API returns 403 | Clear fail_json, no token leak |
| API returns 429 | Bounded retry/backoff or FAIL per contract |
| API returns 202 async | Polls until defined state, with timeout |
| Invalid schema data | Fails before making changes |
| Filter plugin receives number or invalid input | Validation error per contract |
| Different API version | Clear failure or tested compatibility branch |

For sensitive resources, run a small-scope canary with separate inventory/credentials, backups, and rollback. Passing unit tests **does not prove** a custom module is safe across all real infrastructure versions.

### Compatibility testing

Document the matrix:

- **ansible-core** and collection versions.
- Python on controller/EE and Python on managed nodes if the module runs remotely.
- SDK and API server versions.
- Supported Linux/Windows/network OS platforms.
- Check mode/diff, async, and parallelism if applicable.
- Collection dependencies and plugin load order.

Never claim support for a platform without actual tests or evidence.

## 17. Measuring impact before and after creating a custom extension

An extension's value should be proven, not just claimed as "cleaner code."

Suppose an old role had 5 API tasks and a new module consolidates them into 1 task. Measure:

1. **Actual API request count** for no-change, create, and update states.
2. **Execution duration** for an equivalent number of hosts/resources.
3. **Accuracy of changed/no-change**, especially on re-runs.
4. **Check mode** predicting accurately without real side effects.
5. **Error clarity**: are timeouts/403/404/409/429 properly classified?
6. **Observability**: do operators know which resource changed and why?
7. **Maintenance cost**: do added tests/CI/code reviews outweigh time saved across projects?

Illustrative comparison table:

| Metric | Using existing modules/roles | Using a custom module |
| --- | --- | --- |
| Playbook lines | Measure | Measure |
| API requests / resource | Measure | Measure |
| Runtime across 100 resources | Measure | Measure |
| Accurate no-change reporting | Verify | Verify |
| Side-effect-free check mode | Verify | Verify |
| Test coverage | Per project | Per collection + project |
| Maintenance owner | Role owner + upstream | Collection owner |
| API/SDK upgrades | Tracked by existing module | Self-managed |

A new module may shrink playbook line counts while increasing Python code and maintenance burden. **Optimize total lifecycle cost**, not just YAML line count.

## 18. Decision examples in real-world scenarios

### Scenario A: deploying a Linux application configuration

**Requirement:** create a directory, render a template, validate the config, and reload a service if the file changed.

**Choice:** **ansible.builtin.file + template + handler** inside a role. No custom module needed because existing modules cover the work and a role reuses the workflow effectively.

### Scenario B: simple internal API

**Requirement:** set one field on an entry with clear GET/PUT semantics and few consumers.

**Choice:** use **ansible.builtin.uri** with preflight checks, state comparison, and verification. Promote to a module only if the contract grows complex or sees widespread adoption.

### Scenario C: internal API managing resources with complex relationships

**Requirement:** resource has present/absent states, many field types, async jobs, pagination, and concurrency.

**Choice:** consider a **custom module** paired with **module_utils** for the API client; implement check mode, idempotence, errors, and tests as a shared contract.

### Scenario D: normalizing identifiers across multiple roles

**Requirement:** same complex validation rules with many edge cases.

**Choice:** **filter plugin** with unit tests, invoked via FQCN in Jinja2. If only simple lower/trim is needed, use built-in filters.

### Scenario E: dynamic host inventory from a CMDB

**Requirement:** build groups from a CMDB by environment/tag and hostvars, with TTL/caching control.

**Choice:** first look for an existing **inventory plugin** or controlled inventory export; if required access contracts are missing, consider a custom inventory plugin.

### Scenario F: network device using a proprietary protocol

**Requirement:** specialized CLI/transport operations unsupported by network_cli/HTTPAPI/NETCONF or vendor collections.

**Choice:** evaluate thoroughly before writing a **connection plugin** or specialized action/module. Handling prompts, timeouts, authentication, host keys, retries, and firmware compatibility is very expensive. If extending a vendor collection upstream is possible, prefer that route.

### Scenario G: CI needs to send audit reports

**Requirement:** record a few metrics after a run.

**Choice:** use existing callback/notification/logging plugins if sufficient. Only build a **callback plugin** when a custom event schema or standard corporate logging integration is truly required alongside strict secret-protection controls.

## 19. Decision checklist before writing new code

Use this checklist in PRs and technical designs:

- [ ] Searched **ansible.builtin** and relevant collections, and checked exact **ansible-doc** output?
- [ ] Confirmed existing modules/plugins lack **core functionality**, not just configuration knowledge?
- [ ] Tested a **role/playbook/uri/template/filters** approach in a lab?
- [ ] Is the need a **resource operation** or a **plugin mechanism** (filter, lookup, inventory, callback, connection, action)?
- [ ] Defined contracts for inputs, outputs, errors, **changed**, **check mode**, **diff**, and secrets?
- [ ] Identified where code executes: **controller/EE**, managed node, or delegated host?
- [ ] Agreed on runtime dependencies and permissions?
- [ ] Module/plugin performs no side effects in disallowed contexts?
- [ ] Tests exist for no-change, update, failure, check mode, credentials, and timeouts?
- [ ] Plan in place for CI/CD integration, reviews, versioning, and migration?
- [ ] Designated owner responsible when APIs, Python, or ansible-core upgrade?
- [ ] Benefits proven via correctness, reusability, or performance—not just fewer lines of YAML?

If several answers are still "unknown," complete the evaluation and a small prototype before bringing a custom extension into production.

## 20. Practice exercises

**Exercise 1 — Tool classification.** A team needs to: create a config file, normalize an identifier, call an API to read a secret, pull a host list from a CMDB, and connect to a device over a proprietary protocol. For each need, pick **existing module, role, filter, lookup, inventory, or connection plugin** and state one criterion before deciding to go custom.

**Exercise 2 — API evaluation.** Based on the GET/PUT service catalog in Section 6, write a current/desired/change table for three cases: entry absent, tier differs, and tier matches. Explain why receiving HTTP 200 alone does not prove idempotency.

**Exercise 3 — Check mode.** A custom module sets **supports_check_mode=True** but still calls a PUT API before **exit_json**. Analyze the design flaw and describe the corrected order of logic.

**Exercise 4 — Filter or module?** A service ID rule allows ASCII letters, digits, dots, underscores, and hyphens, up to 63 characters. Write valid and invalid test cases and explain why a filter plugin fits better than a custom module.

**Exercise 5 — Lookup performance.** An internal lookup is called inside a template across 500 hosts, downloading 2 MB of JSON each time. Propose ways to scope the source, add TTL caching, or preprocess once; explain why adding **| length** does not shrink the initial payload.

**Exercise 6 — Ownership.** An internal module lacks tests, its author left the company, and the vendor API just changed versions. List the risks and propose acceptance/maintenance criteria before allowing production to keep using it.

**Exercise 7 — Security.** A module takes an **api_token** parameter and prints the full response on failure. Identify the risks, how to use **no_log** in the argument spec, a sanitized **fail_json** message, and API permission scoping.

**Exercise 8 — Upstream or fork?** A vendor collection is missing one API field, while current logic meets all other needs. Compare opening an upstream PR, temporarily using `uri`, and forking the module; specify when each option makes sense.

**Exercise 9 — Execution location.** A custom module uses a cloud SDK and targets **hosts: app**. The SDK is only installed in the EE; the job fails with `ModuleNotFoundError` on the managed host. Explain the cause and safe ways to structure the module/delegation/SDK.

**Exercise 10 — Module testing.** Design a test suite for a resource with **state: present/absent** covering initial absence, matching state, drift, 403 errors, timeouts, 409 conflicts, and check mode. Define expected **changed**, API calls, and retry behavior.

**Exercise 11 — Data-driven decision.** An existing role has 6 tasks and 2 API requests per resource, while a new custom module has 1 task but 4 API requests. List the measurements and security/maintainability criteria to inspect before choosing an implementation.

**Exercise 12 — Design review.** Write a short proposal for a custom inventory plugin covering: data source, auth, environment/site filtering, pagination, TTL caching, error handling, hostvars schema, secret handling, tests, versioning, and fallback when the API is down.

## 21. Key takeaways

- **Search existing modules/collections before writing new code.** Verify capabilities, versions, and real support levels—not just names.
- **Roles reuse workflows; modules manage resources; plugins extend Ansible mechanisms; collections package and distribute them.**
- **Do not write a module just to combine a few existing tasks** or a filter just to lower/trim a single string.
- **A custom module is worth the investment** when resource state is complex, needs repeat across teams, and requires a uniform contract for idempotency, check mode, diff, errors, and security.
- **Pick the right plugin type:** filter for data transformation, lookup for data sources, inventory for hosts/groups, connection for transport, callback for events, and action for controller-side logic.
- **Identify where code runs** and install dependencies on the right controller/EE or managed node.
- **Never let extensions break trust boundaries:** prevent secret leakage, TLS bypasses, unreviewed code, and uncontrolled side effects.
- **Account for the entire lifecycle:** tests, CI, documentation, versioning, ownership, Python/ansible-core/SDK upgrades, and upstream contribution opportunities.
- **Decide based on correctness, operability, and evidence**, not on having fewer lines of YAML.

A good Ansible extension is not the most complex one, but one **created only when existing content cannot meet the required contract**, packaged and tested cleanly, kept idempotent, and backed by clear ownership. Knowing how to pick the right **module, plugin, or role** is what keeps infrastructure configuration automation sustainable as hosts, environments, and integrated systems scale.
