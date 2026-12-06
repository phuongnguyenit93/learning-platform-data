# Replacing removed content or changed namespaces per official Ansible guidance

## 1. Why is upgrading Ansible more than changing a version number?

In a configuration automation system, Ansible relies on **inventory**, connection plugins, playbooks, modules, roles, collections, and Jinja2 variables to manage many machines consistently. When upgrading `ansible-core`, the community `ansible` package, collections, or Execution Environments, a previously working task may start emitting warnings, fail to locate a module, handle data differently, or pick the wrong plugin sharing the same name.

For example, a legacy playbook using the `include` action may stop running on newer Ansible; a Docker module now needs the FQCN `community.docker.docker_container` rather than guessing `ansible.builtin`; or `ignore_files` in `include_vars` must change from a string to a list. Such cases should not be fixed by silencing warnings or guessing renames.

This lesson belongs to the **Upgrades** chapter, focusing on the workflow **read porting guide → assess impact → replace content/namespace accurately → test → controlled rollout**. After this lesson, you will be able to:

- Distinguish **deprecated**, **removed**, **redirected/renamed**, and **behavioral change**.
- Consult the exact documentation for your `ansible-core`, `ansible` package, and collection versions.
- Migrate module/plugin names to their official **Fully Qualified Collection Name (FQCN)** instead of relying on temporary aliases.
- Replace the removed `include` action with `include_tasks`, `import_tasks`, `import_playbook`, or appropriate role mechanisms **while preserving dynamic/static semantics**.
- Upgrade parameters, data types, and facts per porting guides, not just module names.
- Pin dependencies and Execution Environments so CI/AWX runs identically to the test environment.
- Prove changes with syntax/lint checks, host scope verification, check mode, Molecule/integration tests, and canaries.
- Maintain a rollback plan when a new version breaks operational workflows.

> **Rule:** A deprecation notice is a directive to verify the **actor, version, replacement choice, and removal timeline**, not an order to blindly search-and-replace matching strings across the repository. Official guidance changes per release; always cross-check the porting guide and module docs of the **exact version being deployed**.

## 2. Four lifecycle states often confused

| State | Meaning | Symptom | Action |
| --- | --- | --- | --- |
| **Deprecated** | Feature still runs but is marked to change or be removed. | `[DEPRECATION WARNING]`, docs show Deprecated section. | Read replacement, migration deadline, and update with tests before removal. |
| **Removed / tombstoned** | Content is unavailable in current version; tombstone may emit an explanatory message. | Module/action does not exist or message names replacement. | Use replacement; do not expect old alias to keep running. |
| **Redirect / alias** | Old name routes to a new plugin/module name, often via collection `meta/runtime.yml`. | Old call may still run; docs/lint prefer canonical name. | Switch to **canonical FQCN** before redirect expires; check target collection. |
| **Behavior/parameter change** | Plugin name still exists yet parameters, outputs, data types, or behavior changed. | Task fails schema/conditional check, or job runs with unexpected changes. | Read porting guide and module docs; update input structure and post-conditions. |

**Do not equate "changed namespace" with "logic moved intact".** A module might move to another collection with a redirect; conversely, an old module may be deprecated and replaced by a new module with a **different schema**. Changing only the prefix without checking parameters can cause errors or unintended actions.

Ansible's lifecycle documentation describes deprecation, redirects, and tombstones in `meta/runtime.yml` metadata; a redirect can point to an FQCN in another collection. It is a **transition mechanism**, not a guarantee that the old name stays forever.

```mermaid
flowchart LR
    A["Old module/plugin name"] --> B{"Check docs & porting guide"}
    B -->|"Deprecated"| C["Plan replacement before deadline"]
    B -->|"Redirect"| D["Switch to canonical FQCN"]
    B -->|"Removed"| E["Replace with recommended module/action"]
    B -->|"Behavior change"| F["Update parameters/logic and test"]
    C --> G["Pin dependencies + test"]
    D --> G
    E --> G
    F --> G
    G --> H["Canary then rollout"]
```

## 3. Identify three distinct versions before editing code

In modern Ansible, distinguish:

1. **`ansible-core`**: engine, playbook syntax, `ansible.builtin` modules/plugins, and execution mechanics.
2. **Community `ansible` package**: distribution bundling `ansible-core` with a set of community collections. Its version **does not equal** `ansible-core`'s version.
3. **Individual collections**: `amazon.aws`, `community.docker`, `kubernetes.core`, `ansible.windows`, `ansible.posix`, etc. Each has its own lifecycle, dependencies, and versions.

For instance, `ansible-core 2.20` belongs to a specific engine branch, whereas `amazon.aws 12.x` is a collection release; you cannot infer they share version numbers. Likewise, Python versions on the controller and managed hosts have separate support ranges.

On the **exact controller/Execution Environment that will run the job**:

```bash
ansible --version

# Read installed collections and versions.
ansible-galaxy collection list

# Look up FQCN/requirements of current modules.
ansible-doc -t module ansible.builtin.include_tasks
ansible-doc -t module community.docker.docker_container

# Identify which Ansible config is actually loaded.
ansible-config dump --only-changed
```

These commands are read-only for configuration and metadata. When running in AWX/Automation Controller, results from a personal laptop do not necessarily match the job environment: check the **Execution Environment image digest**, `ansible-core`, and collections installed inside the real image.

If your organization uses virtualenvs, pipx, containers, or `ansible-navigator`, run verification tools **inside that exact Python/runtime environment** to avoid editing playbooks against documentation from the wrong version.

## 4. In what order should you read porting guides and module documentation?

**Priority order** when encountering warnings:

1. **Runtime error/deprecation message**: record module/plugin name, task path, running version, recommended replacement, and removal date/version if given.
2. **`ansible-core` porting guides** for each version from current to target: engine, templating, builtin modules, Python support, behavior.
3. **`ansible` package porting guide** and **per-collection** changelogs within your actual dependency set: namespace moves, parameter changes, minimum versions.
4. **Target FQCN documentation page** for the pinned collection release: `Requirements`, `Parameters`, `Return Values`, `Examples`, deprecations, and redirects.
5. **`ansible-doc`/`ansible-lint` in the target environment**: verify the new FQCN resolves and tasks follow standards, then run real tests.

Upgrading across multiple versions requires reading **all intermediate steps**. For example, moving from a very old engine to `ansible-core 2.20` involves more than just the 2.20 porting guide: the removal of `include` in 2.16 and Jinja changes in 2.19 can also cause failures.

Official porting guide resources:

- [Ansible Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html) — select by engine release.
- [Ansible Community Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html) — Ansible package and collections.
- [Ansible Module/Plugin Lifecycle](https://docs.ansible.com/projects/ansible/latest/dev_guide/module_lifecycle.html) — deprecation, redirect, tombstone states.

**Avoid reading only the "latest" page** if the project pins an older collection. An FQCN present in latest docs might not exist in the EE's pinned version; similarly, a new parameter may not yet be supported in your current environment.

## 5. Diagnosing deprecation messages methodically

Some warnings appear while parsing playbooks, others when plugins run or task result fields are read. Save the exact **first context** where the warning surfaces.

| Message pattern | Questions to ask | Action |
| --- | --- | --- |
| `[DEPRECATION WARNING] ... use X instead` | What FQCN is X? Since what version? Did args change? | Open docs for X, draft before/after, and test. |
| `couldn't resolve module/action` | Was the module removed or is the target collection missing? | Check `ansible-doc`, collection list, EE paths, and porting guide. |
| `redirecting (type: modules) ...` | Which name is canonical, and how long does redirect last? | Switch to canonical FQCN, pin new collection. |
| `unsupported parameters ...` | Was an option renamed, removed, or mistyped? | Compare old/new schemas and fix data; never drop options blindly. |
| `conditional expressions must be strings/boolean` | Did engine templating/typing change? | Fix Jinja expression per porting guide; do not hide warning. |
| `No module named ...` or import error | Did Python/system deps or interpreter change? | Check module `Requirements` and execution location. |
| Task reports `ok` yet application breaks | Did behavior/return values change? | Test post-conditions, config diffs, and health checks. |

**Do not disable `deprecation_warnings` just to get "clean logs".** Hiding warnings does not make deprecated content supported. To reduce noise, file prioritized tickets and set explicit remediation milestones rather than adding `ignore_errors` or bypassing schema validation.

## 6. FQCN: use the right namespace, not just cosmetic renaming

A **Fully Qualified Collection Name** has the form:

```text
namespace.collection.plugin_name
```

Examples:

| Capability | Illustrative canonical FQCN | Source |
| --- | --- | --- |
| Basic file copy | `ansible.builtin.copy` | `ansible-core` |
| Dynamic task include | `ansible.builtin.include_tasks` | `ansible-core` |
| Windows service | `ansible.windows.win_service` | `ansible.windows` collection |
| Docker container | `community.docker.docker_container` | `community.docker` collection |
| Kubernetes object | `kubernetes.core.k8s` | `kubernetes.core` collection |
| EC2 instance | `amazon.aws.ec2_instance` | `amazon.aws` collection |
| Firewalld | `ansible.posix.firewalld` | `ansible.posix` collection |

These rows show **current FQCNs**. They do not imply every plugin once existed under `ansible.builtin.<name>` or that every migration is a 1:1 rename.

Write explicit replacements in playbooks:

```yaml
---
- name: Configure approved Linux host
  hosts: webservers
  gather_facts: false

  tasks:
    - name: Create configuration directory
      ansible.builtin.file:
        path: /etc/my-app
        state: directory
        mode: "0755"

    - name: Copy configuration file
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/my-app/app.conf
        mode: "0644"
```

Using FQCNs avoids situations where two collections both provide a `copy` or `file` module and a change to `collections:` or collection paths makes a task load the wrong plugin. The [ansible-lint `fqcn` rule](https://docs.ansible.com/projects/lint/rules/fqcn/) also recommends **canonical names** over legacy aliases/redirects.

**Do not add `collections: [ansible.builtin]` merely so core modules resolve.** When migrating content, standardize FQCNs directly on each task/lookup/filter/connection plugin for clarity.

### 6.1. Redirects do not install the target collection automatically

Suppose legacy plugin `old_space.old_collection.some_module` redirects to `new_space.new_collection.some_module`. If the new collection is not installed in the EE, calling the old name can still fail. During migration:

- Confirm the redirect is documented in docs or metadata/changelogs of the **actual collection**.
- Install and pin the **target collection** compatible with the engine.
- Update the FQCN in playbooks/roles—including `lookup`, `filter`, `connection`, and inventory plugins where applicable.
- Check via `ansible-doc -t <plugin-type>` that the new name resolves in the running runtime.
- Remove the old collection dependency **only after** all remaining imports/redirects/roles no longer need it.

Never manually write `meta/runtime.yml` redirects inside an upstream collection you do not own. If you maintain an **internal collection** and need to support legacy names, define redirects/tombstones in that collection's metadata per maintainer guidance and your release process.

## 7. Verified case: the `include` action has been removed

Per the [Ansible 9 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_9.html), the legacy `include` action was removed; `ansible.builtin.include` documentation specifies removal in **`ansible-core 2.16`**. Its replacements are **not fully equivalent**:

| Original intent | Appropriate replacement | Important caveat |
| --- | --- | --- |
| **Dynamically** insert a task list via vars/`when`/loop | `ansible.builtin.include_tasks` | Loaded at runtime; tags/`when` inheritance differs from static import. |
| **Statically** insert a known task list | `ansible.builtin.import_tasks` | Parsed upfront; `when` is applied to each task and may re-evaluate. |
| Insert **a playbook** at playbook level | `ansible.builtin.import_playbook` | Used at top-level playbook scope, **never** under `tasks:`. |
| Use a role **dynamically** | `ansible.builtin.include_role` | Decides role loading at runtime. |
| Use a role **statically** | `ansible.builtin.import_role` | Role parsed upfront; condition/tag semantics differ from include. |

**Old pattern to replace:**

```yaml
---
- name: Run maintenance tasks
  hosts: lab
  tasks:
    - include: maintenance.yml
```

**New pattern when dynamic include is needed:**

```yaml
---
- name: Run maintenance tasks
  hosts: lab
  tasks:
    - name: Load maintenance tasks at runtime
      ansible.builtin.include_tasks:
        file: maintenance.yml
      when: maintenance_approved | default(false) | bool
```

**New pattern when static import is needed:**

```yaml
---
- name: Run maintenance tasks
  hosts: lab
  tasks:
    - name: Import predetermined maintenance tasks
      ansible.builtin.import_tasks: maintenance.yml
```

**Top-level playbook import pattern:**

```yaml
---
- ansible.builtin.import_playbook: bootstrap.yml

- ansible.builtin.import_playbook: configure.yml
```

In the `import_playbook` example, importing a playbook is a playbook-level action; never nest `ansible.builtin.import_playbook` inside `tasks:` or treat it as a host-level module. Plays declared inside the imported file must specify `hosts:` and appropriate play parameters.

### 7.1. Logic risks when replacing `include` automatically

This is a frequent source of operational bugs:

- Static `import_tasks` and dynamic `include_tasks` have **different `when` semantics**. An early task inside an imported file can alter a variable, causing subsequent tasks to skip as `when` re-evaluates.
- With dynamic includes, applying keywords to inner tasks requires checking `include_tasks`'s `apply` option or wrapping in a suitable `block`; tags/`become` do not always propagate the way you might expect.
- `include_tasks` supports `loop` to include multiple times with different inputs. Static imports do not offer the same dynamic loop mechanism.
- `--list-tasks`/`--start-at-task` can display and handle static/dynamic tasks differently.
- When moving to `import_playbook`, evaluate host selection, vars, tags, and play ordering—not just the file path.

**Never perform a repo-wide "find/replace `include:` with `import_tasks:`".** Classify every site by whether it is task, role, or playbook level, then test every conditional branch and tag.

## 8. Moving modules to target collections: verify FQCN and schema

Older playbooks may use short names because the plugin used to ship in a broader bundle or `collections:` auto-resolved them. Once collections split out, the durable practice is **looking up the new module in documentation and writing its canonical FQCN**.

### 8.1. Docker: use `community.docker.docker_container`

Pattern without explicit collection source:

```yaml
---
- name: Lab container using short name
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Create demo container
      docker_container:
        name: demo
        image: nginx:stable-alpine
        state: started
```

If an older version resolves `docker_container` via redirect or `collections:`, this might still run; **never assume** the module belongs to `ansible.builtin`.

Explicit FQCN pattern for the target collection:

```yaml
---
- name: Lab container with verified FQCN
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Create demo container
      community.docker.docker_container:
        name: demo
        image: nginx:stable-alpine
        state: started
```

Requirements: a compatible `community.docker` collection version and an accessible Docker daemon/API from the controller. The task can pull images and create containers when actually run; use only in authorized labs. Sample image tags suit lessons, whereas production should pin approved digests/versions.

Check the exact module docs:

```bash
ansible-galaxy collection list community.docker
ansible-doc -t module community.docker.docker_container
```

### 8.2. Kubernetes: `kubernetes.core.k8s`

A Kubernetes management job should not rely on the short name `k8s` when collection namespaces can vary:

```yaml
- name: Ensure test namespace exists
  kubernetes.core.k8s:
    state: present
    definition:
      apiVersion: v1
      kind: Namespace
      metadata:
        name: ansible-upgrade-lab
```

When migrating, verify the `kubernetes.core` collection, Python Kubernetes client, and `kubeconfig`/RBAC on the host running the module. Writing the FQCN does not automatically grant Kubernetes permissions or install the SDK.

### 8.3. EC2: a new module may change the entire schema

According to the **Ansible 5 Porting Guide**, the legacy boto-based AWS `ec2` module was deprecated in favor of the boto3-based `ec2_instance` module and scheduled for removal in a later collection release. This is a **behavior/API replacement**, not merely swapping `ec2:` for `amazon.aws.ec2_instance:`.

A new task may require:

```yaml
- name: Ensure lab VM exists and is started
  amazon.aws.ec2_instance:
    name: ansible-upgrade-lab
    region: ap-southeast-1
    image_id: "{{ approved_ami_id }}"
    instance_type: "{{ approved_instance_type }}"
    vpc_subnet_id: "{{ approved_subnet_id }}"
    security_group: "{{ approved_security_group_id }}"
    state: started
    wait: true
    tags:
      Environment: lab
      ManagedBy: ansible
```

This is **syntax illustration only**, lacking credentials, network/key/user setup, and required variables to run. A real EC2 task can incur cloud costs. To migrate from the legacy module, study `amazon.aws.ec2_instance`'s schema, how existing resources are matched for idempotency, network parameters, tags, instance names, and output fields.

Do not blindly copy `instance_tags`, `exact_count`, or output fields from the old module into the new one without checking: many fields have different designs. Accidentally provisioning duplicate VMs while "fixing module errors" is a real operational risk.

### 8.4. Windows and other plugins

Windows modules reside in `ansible.windows` or `community.windows`; core Linux modules are in `ansible.builtin`; firewall/SELinux modules relate to `ansible.posix`. Use the exact FQCN page, such as `ansible.windows.win_service` for managing a Windows Service. Never swap `ansible.builtin.service` to `ansible.windows.win_service` while keeping identical parameters and Linux behavior expectations.

**Lesson:** a single migration can simultaneously require **changing the FQCN, installing the target collection, installing an SDK, updating parameters, and fixing test assertions**.

## 9. Parameter and type changes: `include_vars.ignore_files`

The Porting Guide for `ansible-core 2.20` states that `ansible.builtin.include_vars` requires `ignore_files` to be a **list** rather than a string as in some legacy playbooks; documentation also notes `extensions` must be properly list-typed.

**Old pattern:**

```yaml
- name: Load variable files in directory
  ansible.builtin.include_vars:
    dir: vars/
    ignore_files: ".gitkeep"
```

**New pattern:**

```yaml
- name: Load valid variable files
  ansible.builtin.include_vars:
    dir: vars/
    ignore_files:
      - ".gitkeep"
    extensions:
      - yml
      - yaml
```

Notes:

- The `vars/` path must exist relative to the playbook/role context.
- `ignore_files` lists **filenames** to ignore; it is not an arbitrary expression to exclude any file with an unfamiliar extension.
- For `extensions`, pass a list rather than the string `"yml"`. Check plugin docs for your active version whenever type questions arise.
- After updating, test loading inventory/vars in the lab and assert expected values. A type mistake can cause a production vars file to be skipped, leading to indirect failures.

**Never "fix" this by disabling validation** or stringifying options. Porting a parameter must preserve data semantics, not just silence warnings.

## 10. Upgrading facts: avoid relying on variables injected into the global namespace

Across Ansible versions, facts have been accessed in two ways:

- Traditional top-level variables like `ansible_distribution`.
- Dictionary lookup `ansible_facts['distribution']`.

Per the [Ansible-core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html), injecting facts as top-level variables is deprecated; documentation at that time stated the default of `INJECT_FACTS_AS_VARS` is scheduled to switch to false in a future release. **Do not rely on that default when writing roles.**

**Legacy pattern relying on injected facts:**

```yaml
- name: Print OS via top-level fact
  ansible.builtin.debug:
    msg: "Distribution={{ ansible_distribution }}"
```

**Recommended pattern:**

```yaml
- name: Print OS from facts dictionary
  ansible.builtin.debug:
    msg: "Distribution={{ ansible_facts['distribution'] }}"
```

OS conditions should also use:

```yaml
- name: Run only on Debian family
  ansible.builtin.debug:
    msg: "Detected Debian family."
  when: ansible_facts['os_family'] == 'Debian'
```

**Prerequisite:** the play must set `gather_facts: true` or have previously run `ansible.builtin.setup` (or hold a valid fact cache). If facts were never gathered, changing `ansible_distribution` to `ansible_facts['distribution']` **will not** fix an undefined error by itself.

Do not set `inject_facts_as_vars = True` as a permanent fix just to keep old playbooks untouched. A brief compatibility window during engine rollback may be acceptable, yet the migration plan should move to the standard dictionary and test across all supported OS groups.

## 11. Upgrading Jinja2 and conditionals: fix logic, not just module names

**Ansible-core 2.19** introduces significant templating changes: enforcing native types, tracking data provenance, and rejecting conditionals that do not return booleans or are constructed dynamically in unsafe ways. The 2.19 porting guide emphasizes testing roles/playbooks in staging because behaviors once tolerated now raise errors.

### 11.1. Do not wrap `{{ }}` inside `when` or `assert.that`

Error-prone pattern:

```yaml
- name: Condition with extraneous template delimiters
  ansible.builtin.debug:
    msg: "Enabled"
  when: "{{ feature_enabled }}"
```

Recommended pattern:

```yaml
- name: Proper boolean condition
  ansible.builtin.debug:
    msg: "Enabled"
  when: feature_enabled | default(false) | bool
```

`when` is an expression, not a Jinja file requiring multi-pass rendering. This is a key point when moving `ansible-core` to 2.19+: code that accidentally used **multi-pass templating** may be rejected.

### 11.2. Inputs must produce a real boolean

An expression in `when` returning a dictionary/string should not count as a success check simply because the object is non-empty:

```yaml
# Ambiguous when result.data is a dictionary:
- name: Error-prone conditional pattern
  ansible.builtin.debug:
    msg: "Data exists"
  when: result.data
```

Replace with a meaningful boolean condition:

```yaml
- name: Check response holds expected data
  ansible.builtin.debug:
    msg: "Data available"
  when:
    - result is defined
    - result.data is defined
    - result.data is mapping
    - (result.data | length) > 0
```

Do not set `ALLOW_BROKEN_CONDITIONALS` to force "passes" in production. That is strictly a migration compatibility escape hatch mentioned in 2.19 docs; fix the malformed expressions.

### 11.3. When a list is needed, convert explicitly

A Jinja `range()` expression used to be coerced implicitly in some contexts; the 2.19 porting guide illustrates converting with `| list`:

```yaml
- name: Print three items in a loop
  ansible.builtin.debug:
    msg: "index={{ item }}"
  loop: "{{ range(0, 3) | list }}"
```

Do not convert to `| string` just to silence errors if the intent is iterating over a list. Inspect task/filter outputs, expected types in roles, and compatibility with Survey/CI data.

### 11.4. Do not treat task results as dynamic Jinja expressions

Constructing expressions from arbitrary strings and re-evaluating them is a security risk and brittle. Instead of accepting an operator `"=="` and splicing it into `when` code, use explicit conditions with whitelisted inputs:

```yaml
- name: Allow only staging or lab environment
  ansible.builtin.assert:
    that:
      - target_environment in ['staging', 'lab']
    fail_msg: "Environment is not permitted."
```

When templating behavior changes, test **pass**, **fail**, and **skipped** paths, because a broken condition might emit no warning while executing a task on unintended hosts.

## 12. Renamed or behavior-changed modules: read `Return Values` and validate output

A reliable migration does not stop at `ansible-doc new_fqcn`. If the new module has a different schema/return values, downstream tasks accessing `register` can fail or read wrong fields.

General model example:

```yaml
- name: Fetch resource info from new module
  some_namespace.some_collection.some_module:
    name: example
  register: resource_result

- name: Verify required output structure before use
  ansible.builtin.assert:
    that:
      - resource_result is defined
      - resource_result['resource'] is defined
```

The block above is **explanatory pseudocode**, not an executable module. Before writing real code, open `Return Values` for the target FQCN and use exact fields. Avoid masking schema mismatches with `default({})` so downstream tasks silently proceed on wrong structures.

Aspects that commonly shift when replacing a module/plugin:

| Aspect | Comparison method |
| --- | --- |
| Input parameters | Names, types, defaults, mandatory/mutually exclusive rules, aliases/deprecations. |
| `state` semantics | Do `present`, `started`, `latest`, `absent` have identical meanings? |
| Idempotency | Does the new task create extra resources or report repeated changes? |
| `register`/return fields | Compare `Return Values`, especially dict/list nesting and field names. |
| Check/diff mode | Does the new module support `--check --diff` or predict changes differently? |
| Connection/delegation | Does the module run on target or controller; does it need `delegate_to: localhost`? |
| Dependencies | Python packages, SDK/API versions, privileges, and managed OS support. |
| Error handling | Do `failed_when`, `changed_when`, and retries/`until` still fit? |
| Security | Does it escalate privileges, disable TLS, expose secrets, or widen inventory scope? |

For completely removed modules, a **tombstone** sometimes displays the reason and alternative, yet never rely on it as an implementation. Consult the replacement module's docs rather than catching exceptions to fall back to the old name.

## 13. Do not overlook filter, lookup, inventory, and connection plugins

Migrations do not happen only on module lines under `tasks:`. A role may invoke:

- `lookup('ansible.builtin.env', 'KEY')` or other lookup plugins inside Jinja.
- Filter `namespace.collection.filter_name`, such as collection-dependent filters.
- Inventory plugins in `*.aws_ec2.yml` or other cloud/vendor plugins.
- Connection plugins in `ansible_connection`, such as `ansible.builtin.ssh`, `ansible.builtin.psrp`.
- Callback, vars, and strategy plugins configured in `ansible.cfg`.
- `import_role`/`include_role` using role FQCNs.

Each plugin type has its own docs section:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t module ansible.builtin.import_role
```

A removed callback/lookup name may not appear during `ansible-playbook --syntax-check` of the main file if only invoked at runtime or via job template. Likewise, an unloaded inventory plugin can cause `ansible-inventory` to return zero hosts even though the playbook is syntactically valid.

**FQCNs must be updated wherever used.** For inventory plugins, the `plugin:` key must point to the currently supported name; for connection plugins, `ansible_connection` must match the plugin and its own config variables. Never migrate a module while forgetting lookup/filter dependencies inside roles or templates.

## 14. Standardizing `requirements.yml` and Execution Environments after migration

If a playbook adopts target FQCNs yet the runtime lacks the collection, tasks still fail. Update the **dependency manifest**, **runtime image**, and **deployment docs** within the same change.

Example `collections/requirements.yml` for a lab project:

```yaml
---
collections:
  - name: community.docker
    version: "==5.4.0"
  - name: kubernetes.core
    version: "==6.0.0"
  - name: amazon.aws
    version: "==12.0.0"
```

This is **version-pinning syntax illustration only**, not a set of versions guaranteed mutually compatible across all `ansible-core` releases or cloud SDKs. In practice, cross-check release notes/requirements for each collection and choose a tested set available from approved distribution sources.

Install collections in a lab/CI environment:

```bash
ansible-galaxy collection install -r collections/requirements.yml

# Verify the exact runtime in use.
ansible-galaxy collection list
ansible-doc -t module community.docker.docker_container
```

For AWX/Automation Controller, the execution environment packages Ansible, collections, and Python/system libraries. After migration, rebuild the EE from an approved base image, test inside the new image, record the **image digest**, and update job templates in a controlled way. Updating `requirements.yml` in Git alone **does not update** collections already baked into the EE used by existing jobs.

Never bump all dependencies to `latest` at once just to resolve a redirect. Upgrade engine, collection, and EE versions step by step per the compatibility matrix, recording locks/versions and test results to narrow rollback scope.

### 14.1. When to remove the old collection?

Do not delete a collection from the EE simply because you updated one module:

1. Search for remaining references across playbooks, roles, inventories, and plugin configs.
2. Check if other collections rely on it as a dependency or redirect source.
3. Verify `ansible-doc` for all remaining FQCNs inside the new image.
4. Re-run full role integration tests and dynamic inventory discovery.
5. Only then remove the unused dependency, build a new EE, and canary.

If a redirect is provided by the old collection, removing that collection **before** updating every callsite can completely break module resolution for active jobs.

## 15. Scoping impact before bulk edits

To upgrade safely, list **the exact callsites affected**, including main playbooks, shared roles, Jinja templates, inventory plugins, execution environments, and job templates.

A read-only survey on an authorized project can use:

```bash
# Identify tool and versions in build/test environment.
ansible --version
ansible-galaxy collection list
ansible-config dump --only-changed

# Search for legacy include actions or selected short module names in YAML files.
# Requires ripgrep (rg); this is string matching only, not AST analysis.
rg -n '^[[:space:]]*-[[:space:]]*(include|docker_container|ec2):' \
  playbooks roles

# Search for short names or remaining references even without "- ".
rg -n 'include:|docker_container:|ansible_distribution|ignore_files:' \
  playbooks roles inventories
```

These commands are **indicative only**: they can miss settings in other files, Galaxy roles, dynamic includes, Jinja filters, `ansible.cfg`, or dynamically built strings. They can also match strings inside comments/docs. Never apply blind regex replacements across `rg` output.

Maintain a tracking table:

| ID | Location | Current state | Version context | Docs target | Risk and tests |
| --- | --- | --- | --- | --- | --- |
| MIG-01 | `roles/base/tasks/main.yml` | `include: setup.yml` | Removed core 2.16 | `include_tasks` or `import_tasks` per semantics | Test when/tags/loop. |
| MIG-02 | `roles/app/tasks/vars.yml` | `ignore_files: ".gitkeep"` | Core 2.20 requires list | `ignore_files: [".gitkeep"]` | Verify variables actually load. |
| MIG-03 | `roles/app/tasks/main.yml` | `ansible_distribution` | Injected fact deprecated | `ansible_facts['distribution']` | Requires fact gathering, test multiple OSes. |
| MIG-04 | `playbooks/docker.yml` | Short name `docker_container` | Collection/FQCN must be explicit | `community.docker.docker_container` | Test SDK/daemon and idempotence. |
| MIG-05 | `group_vars/cloud.yml` | Legacy EC2 module | Boto module deprecated/removed by collection | `amazon.aws.ec2_instance` | Match resources accurately, test no duplicates. |

For major migrations, link every change to a **porting guide version**, ticket, and reviewer. Undocumented edits should not be bundled into an upgrade merely to "look more modern".

## 16. Compatibility matrix before choosing target versions

Versions of `ansible-core`, collections, controller Python, managed-host Python, OSes, SDKs, and EEs all impose constraints. The goal is not "bump everything to latest", but selecting a **supported and tested version set**.

| Component | Must verify | Example consequence if skipped |
| --- | --- | --- |
| `ansible-core` | Controller Python, removed features, templating, connection plugins. | Engine fails to start or roles fail conditionals. |
| Community `ansible` package | Bundled collections and corresponding versions. | Code works on laptop yet differs in EE. |
| Target collection | `requires_ansible`, Python/SDK/system requirements, changelog. | FQCN resolves yet module fails to execute. |
| Managed host | Python interpreter, Linux distro/Windows/OpenSSH, privileges. | Module fails even though `--syntax-check` passes. |
| EE image | Digest, `ansible-core`/collections/packages, trusted registry. | AWX job runs different dependencies from CI. |
| Galaxy/Automation Hub | API version, registry access, CAs/signatures, credentials. | Cannot install collections at build time. |
| Job template/inventory | Project revision, credentials, limit, instance group, execution environment. | Job targets wrong hosts or lacks secrets. |
| Custom modules/plugins | Deprecated/removed Python APIs, `meta/runtime.yml` routing. | Import error in custom filters/actions. |

A real example in the [core 2.20 porting guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html): that release requires Python **3.12+ on the controller** and Python **3.9+ for module execution on managed hosts** per its stated range. Do not upgrade the engine on a build runner stuck on Python 3.11 and only fix FQCNs; check runtime compatibility first.

**Keep rollback ready:** record old Python/Ansible/collections/EE versions and exact image digests, along with a snapshot of job template configurations prior to changes. Reverting versions is insufficient if irreversible resource/database changes already occurred.

## 17. Cloud-free lab: replacing `include` and fixing `include_vars` in one play

This example **makes no changes to production hosts**, running on a Linux controller with `connection: local`. The goal is simulating a playbook migrating from legacy `include` to `include_tasks` and passing `include_vars` as proper lists under a modern engine.

### 17.1. Lab structure

```text
upgrade-lab/
└── playbooks/
    ├── main.yml
    ├── tasks/
    │   ├── preflight.yml
    │   └── feature.yml
    └── vars/
        └── feature.yml
```

File `playbooks/vars/feature.yml`:

```yaml
---
feature_name: upgrade-sample
feature_message: "Using new FQCN actions"
```

File `playbooks/tasks/preflight.yml`:

```yaml
---
- name: Verify feature_name variable after include_vars
  ansible.builtin.assert:
    that:
      - feature_name is defined
      - feature_name == 'upgrade-sample'

- name: Print static import marker
  ansible.builtin.debug:
    msg: "Static import executed."
```

File `playbooks/tasks/feature.yml`:

```yaml
---
- name: Mark dynamic include as executed
  ansible.builtin.set_fact:
    feature_ran: true

- name: Print feature message
  ansible.builtin.debug:
    msg: "{{ feature_message }}"
```

### 17.2. Main playbook

File `playbooks/main.yml`:

```yaml
---
- name: Test workflow after replacing removed actions
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    feature_enabled: true

  tasks:
    - name: Load vars from directory with updated parameter types
      ansible.builtin.include_vars:
        dir: vars/
        ignore_files:
          - .gitkeep
        extensions:
          - yml
          - yaml

    - name: Import static preflight
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Include feature only when enabled
      ansible.builtin.include_tasks:
        file: tasks/feature.yml
      when: feature_enabled | bool

    - name: Verify dynamic branch ran as expected
      ansible.builtin.assert:
        that:
          - (feature_ran is defined) == (feature_enabled | bool)
        success_msg: "Dynamic include and condition behaved properly."
```

Here `import_tasks` handles the fixed preflight, while `include_tasks` handles the branch decided at runtime. Both `ignore_files` and `extensions` are lists. `feature_ran` is set only by a task inside the dynamic include.

### 17.3. How to run and expected outcomes

From the `upgrade-lab` directory:

```bash
# Check first, modifying no other hosts.
ansible-playbook -i localhost, playbooks/main.yml --syntax-check

# Inspect task list. Dynamic includes may not list child tasks.
ansible-playbook -i localhost, playbooks/main.yml --list-tasks

# Run feature-enabled branch.
ansible-playbook -i localhost, playbooks/main.yml

# Run false branch using JSON extra vars to preserve boolean type.
ansible-playbook -i localhost, playbooks/main.yml \
  -e '{"feature_enabled": false}'
```

Expected results:

- When `feature_enabled=true`, `feature_ran` is defined and the final assertion passes.
- When `feature_enabled=false`, the dynamic include is skipped, `feature_ran` stays undefined, and the final assertion still passes.
- No removed `include` action is needed, and no warnings appear about `ignore_files` as a string.
- `--syntax-check` alone is insufficient to validate dynamic include branches; run both branches.
- If `vars/` lacks the proper relative context, variable loading can fail. Fix the path to match actual context rather than adding `ignore_errors`.

This lab is designed for modern syntax and runs on `localhost`. It does not prove by itself that every Ansible version or collection in AWX/CI is compatible; that is why the environment matrix in Section 16 is required.

## 18. Pre- and post-change verification suite in the repository

An upgrade test pipeline should include layers:

| Layer | Command/gate | What it verifies | Limitation |
| --- | --- | --- | --- |
| Static analysis | `ansible-playbook --syntax-check` | Preliminary YAML/action resolution. | Dynamic includes/conditions/real hosts not executed. |
| Migration rules | `ansible-lint` with `fqcn`/`deprecated-module` | Detects some short names, aliases, and deprecated modules. | Does not guarantee two modules behave identically. |
| Inventory | `ansible-inventory --graph` | Host/group sources load properly. | Does not verify connectivity or runtime tasks. |
| Targeting | `--list-hosts`/`--list-tasks` | Listable host scope and task outline. | Dynamic tasks cannot always be enumerated fully. |
| Predicted diff | `--check --diff` on lab/canary | Predicts changes where modules support it. | No substitute for real run; can leak secrets. |
| Role test | Molecule/converge/idempotence | Role state in test environment. | Containers do not replace VMs/systemd/Windows/cloud. |
| Integration | VM/staging or cloud sandbox | Connections, SDKs, services, host behavior. | Does not mirror all production conditions. |
| Canary | Small host group, health checks, rollback readiness | Behavior on real platform within approved scope. | Does not guarantee remaining groups match completely. |

A typical command sequence in a project with all files/dependencies prepared:

```bash
ansible --version
ansible-galaxy collection list

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --syntax-check

ansible-lint playbooks/site.yml

ansible-inventory -i inventories/lab.yml --graph

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --check --diff --limit lab-canary
```

**Never deploy to production merely because `--syntax-check` passes.** `--check --diff` can expose template contents or sensitive variables; apply `no_log` and `diff: false` on secret-handling tasks per policy and restrict CI log access.

`ansible-lint --fix` can automatically rewrite FQCNs and formatting, yet it is a **code-modifying operation**. Run it only on reviewed working branches, inspect every diff, and re-run tests; never run autofix across an entire production repository and merge unread.

## 19. Phased rollout and rollback strategy

When a core module is removed or a collection switches namespaces, rollback operates at two levels:

- **Code/dependency rollback:** revert to a known-compatible playbook/role commit, EE image digest, and collection versions.
- **Infrastructure state rollback:** restore files, services, VMs, cloud resources, or applications if changes were already executed on hosts.

These two levels do not substitute for one another. If the new EC2 module provisioned a duplicate instance, reverting to the old FQCN will not automatically delete that instance or refund costs.

```mermaid
flowchart TD
    A["Record baseline code + runtime + results"] --> B["Update per porting guide, pin deps"]
    B --> C["Syntax/lint/lab + role tests"]
    C --> D{"Pass?"}
    D -->|No| E["Keep editing on branch, do not deploy"]
    E --> C
    D -->|Yes| F["Small canary: serial, health, expected diff"]
    F --> G{"Canary passes?"}
    G -->|No| H["Stop rollout, remediate + verified rollback"]
    G -->|Yes| I["Expand in batches"]
    I --> J["Monitor drift, logs, alerts"]
```

A release plan should specify:

1. **Baseline:** old code commit, `ansible-core` and collection versions, EE digest, inventory and template IDs, health output.
2. **Changes:** list of migrated FQCNs/parameters/conditionals, porting guide links, reviewers.
3. **Gates:** syntax/lint, compatibility tests, check/diff where supported, integration on compatible hosts.
4. **Canary:** selected hosts, `serial`, timeouts, health checks, stop thresholds, on-call owner.
5. **On failure:** halt subsequent batches, gather secret-free job events, decide code/runtime revert and state restoration.
6. **Handover:** document new versions, build tooling, pinned dependencies, runbooks, and regression tests.

Example per-host constraint for a reviewed configuration play:

```yaml
---
- name: Test upgrade one host at a time
  hosts: lab_canary
  serial: 1
  any_errors_fatal: true
  gather_facts: true

  tasks:
    - name: Verify OS info exists after fact gathering
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] is defined

    - name: Log non-sensitive distribution version
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ ansible_facts['distribution'] }}"
```

`serial: 1` limits concurrent hosts, yet **does not automatically roll back** already-modified hosts. `any_errors_fatal` catches unhandled errors; if `rescue` swallows an error, explicitly mark the release failed to halt further batches.

Never disable `deprecation_warnings`/TLS/host-key validation or grant System Administrator privileges just to force a new version through errors.

## 20. Post-migration diagnostic table

| Error or behavior | Possible cause | Resolution |
| --- | --- | --- |
| `ansible.builtin.include` does not exist | `include` action removed in core 2.16. | Choose `include_tasks`, `import_tasks`, `import_playbook`/role per semantics. |
| `couldn't resolve module/action 'docker_container'` | Target collection missing or short name unresolved. | Install/pin `community.docker`, use `community.docker.docker_container`. |
| `module ... could not be found` despite FQCN fix | Current EE lacks collection or uses different collections path. | Run `ansible-galaxy collection list` inside real EE/job runner. |
| `unsupported parameters ...` | New module changed schema, parameters, or types. | Check `Parameters` and changelog; convert data to right types. |
| Invalid `ignore_files`/`extensions` | Passed string instead of list. | Use lists per core 2.20; test loading variable files. |
| `ansible_distribution is undefined` | Injected facts disabled or fact gathering not run. | Use `ansible_facts['distribution']` and gather facts appropriately. |
| `Conditional expressions must be strings/boolean` | Mistyped template/conditional under new engine. | Write meaningful boolean condition, remove `{{ }}`, avoid lasting compat flags. |
| Task with `when` now skips or runs wrongly | `import_tasks` and `include_tasks` have different semantics. | Test both true/false branches, tags, and loops; pick right action. |
| `--list-tasks` omits child tasks | Tasks are loaded dynamically. | Run runtime tests with lab inventory and observe actual task logs. |
| Inventory plugin not found | Plugin changed FQCN / collection missing / credential/API wrong. | `ansible-doc -t inventory`, verify `plugin:` config and IAM. |
| `No module named boto3`/SDK error | New collection has different Python dep or wrong interpreter. | Read `Requirements`, install in execution environment where module runs. |
| EC2 creates duplicate VMs after migration | Only renamed module, ignored identity/filter/idempotence. | Stop rollout, reconcile resource IDs and old/new option mapping. |
| Playbook passes locally yet fails in AWX | Different project revision/EE digest/collection paths/secret injection. | Verify inside real EE and compare job settings. |
| `ansible-lint --fix` modifies too many files | Autofix cannot distinguish business semantics. | Review diffs, narrow scope, and run regression tests. |
| Job succeeds yet service is unhealthy | Behavior/return values differ despite valid syntax. | Inspect file contents, health endpoints, handlers, and roll back. |

## 21. Practice exercises

**Exercise A — Categorizing three change types.** For `include`, short name `docker_container`, `ignore_files: ".gitkeep"`, `ansible_distribution`, and `when: "{{ flag }}"`, identify which is *removed*, which is an *FQCN/namespace issue*, and which is a *parameter/behavior change*. Cite the relevant porting guide or module docs link for each.

**Exercise B — Migrating the include action.** Using the lab in Section 17, create `tasks/feature.yml` and `tasks/preflight.yml`. Run `--syntax-check` and both feature-enabled/disabled branches. Explain why dynamic includes may omit child tasks in `--list-tasks` and why static imports handle `when` differently.

**Exercise C — Fixing data types per module docs.** Create an `ansible.builtin.include_vars` task in the lab with `ignore_files` as a string, then update it to a list and add list-typed `extensions`. Observe loaded values using `debug` solely on non-sensitive variables; never print secrets from production inventory.

**Exercise D — FQCN analysis.** Given tasks for copying files, managing a Windows service, creating a Docker container, managing a Kubernetes object, and launching an EC2 instance, write the canonical FQCN for each. Verify with `ansible-doc` and `ansible-galaxy collection list` in the proper environment. Why does installing a new collection not automatically grant cloud/Kubernetes permissions?

**Exercise E — Jinja2 2.19 impact.** Write one condition returning a dictionary and one returning an explicit boolean. Use a compatible staging runtime to observe the difference; update `when` so it yields a boolean without relying on `ALLOW_BROKEN_CONDITIONALS` long-term.

**Exercise F — Migrating a legacy role to a new EE.** Tabulate versions of the engine, collections, controller/managed-host Python, and EE digest. List all legacy callsites, target dependency set, canary test plan, and rollback triggers. Do not provision real cloud resources without an approved lab.

**Exercise G — Avoiding EC2 module mistakes.** A legacy playbook uses the `ec2` module with an instance count parameter. Propose how to study `amazon.aws.ec2_instance` to preserve idempotency, tags, and scope; explain the risk of duplicate VMs when renaming only the module.

## 22. Self-assessment questions

1. How does *deprecated* differ from *removed* and *redirect/tombstone*?
2. Why must you check `ansible-core`, community `ansible`, and individual collection versions separately?
3. Why does a working redirect today not guarantee an old name lasts forever?
4. How do `include_tasks` and `import_tasks` differ in task loading timing, `when`, and loops?
5. When must you use `import_playbook` instead of `include_tasks`?
6. Why does using `community.docker.docker_container` not mean the module ships inside `ansible-core`?
7. When migrating AWS `ec2` to `amazon.aws.ec2_instance`, what else must be checked beyond the FQCN?
8. Why can `ignore_files` as a string work in an old release yet fail in a newer one expecting a list?
9. What prerequisite is required for `ansible_facts['distribution']` to be populated?
10. Which expression patterns are prone to rejection by the 2.19 engine?
11. Why must `ansible-lint --fix` diffs be reviewed and post-conditions tested?
12. Why does updating `requirements.yml` not automatically update collections inside AWX jobs?
13. Can you rely solely on `--syntax-check` or `--check --diff` to validate a migration?
14. Does a code rollback automatically revert altered cloud resources or services?
15. What evidence must be archived to know the exact module/EE version that ran in production?

## 23. Official references

- [Ansible — Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html): changes per engine release, including removed, deprecated, and behavior updates.
- [Ansible — Community Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html): Ansible package and bundled collections.
- [Ansible — Core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.19.html): templating engine, conditionals, data types, and trust.
- [Ansible — Core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html): `include_vars`, facts injection, Python, and behavioral changes.
- [Ansible — Ansible 9 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_9.html): removal of the `include` action.
- [Ansible — Module and Plugin Lifecycle](https://docs.ansible.com/projects/ansible/latest/dev_guide/module_lifecycle.html): deprecations, redirects, and tombstones.
- [Ansible — Migrating Content to Another Collection](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_migrating.html): how maintainers move plugins and declare redirects.
- [Ansible — Using Collections in Playbooks](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCNs across modules, roles, filters, and lookups.
- [Ansible Lint — FQCN rule](https://docs.ansible.com/projects/lint/rules/fqcn/): using canonical FQCNs and limiting aliases.
- [Ansible Lint — Deprecated Module rule](https://docs.ansible.com/projects/lint/rules/deprecated-module/): detecting deprecated modules.
- [Ansible — Dynamic Include Tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_tasks_module.html): `include_tasks`, `apply`, and runtime includes.
- [Ansible — Static Import Tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_tasks_module.html): `import_tasks` and static semantics.
- [Ansible — Import Playbook](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_playbook_module.html): playbook-level imports.
- [Ansible — Include Variables](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): parameters and types for `ignore_files`/`extensions`.
- [Ansible — `community.docker.docker_container`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): FQCN, dependencies, and container behavior.
- [Ansible — `amazon.aws.ec2_instance`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_module.html): configuration, creating/starting EC2 instances, and return values.
- [Ansible — `kubernetes.core.k8s`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html): Kubernetes API, dependencies, and module behavior.
- [Ansible — Check Mode and Diff Mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): scope of predicted changes.
- [Ansible Builder Documentation](https://docs.ansible.com/projects/builder/en/stable/): pinning collections and Python/system dependencies in Execution Environments.

**Key takeaway:** A trustworthy Ansible upgrade starts with the **porting guide for your exact version**. Removed content must be replaced with actions/modules of matching semantics; redirected names should move to **canonical FQCNs** with target collections installed; changed parameters/types must follow the new schema. After every change, verify inside the real runtime/EE, run logic and post-condition tests, deploy via canary, and prepare rollback—never treat "zero warnings" as proof the system is safe.
