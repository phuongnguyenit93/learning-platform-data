# Packaging, Publishing, and Versioning Internal Collections

In Ansible, an organization often has multiple teams operating servers, services, and environments. When each team copies playbooks, roles, or modules into separate repositories, bug fixes become fragmented, configurations lose consistency, and tracking which versions are running becomes difficult.

An **internal collection** packages a set of Ansible capabilities under a unified name, such as `acme.platform`, and distributes them to consuming projects. A single collection can contain **roles, modules, plugins, playbooks, documentation, and tests**. The infrastructure team can release new versions through a controlled process, while consuming teams actively select tested versions.

This lesson belongs to the **Collections** chapter, focusing on the lifecycle of an internal collection:

```mermaid
flowchart LR
    A["Develop and test"] --> B["Bump version"]
    B --> C["Build .tar.gz package"]
    C --> D["Test built package"]
    D --> E["Publish to internal Hub"]
    E --> F["Projects install pinned version"]
    F --> G["Deploy and monitor"]
    G --> H["Fix bugs / release next version"]
    H --> A
```

After this lesson, you will be able to create valid metadata, build collection packages, publish them to a controlled private repository, manage compatibility and dependencies, pin versions in consuming projects, and plan upgrades or rollbacks to known stable releases.

## 1. How Does a Collection Differ from a Role and a Playbook?

A **playbook** describes the execution workflow across a set of hosts. A **role** organizes tasks and resources related to a single responsibility. A **collection** is a packaging and distribution unit that can contain multiple roles and multiple types of plugins.

| Component | Primary Scope | Example |
| --- | --- | --- |
| Playbook | Orchestrates steps across an inventory | Deploy web tier then run post-checks |
| Role | Packages configuration by responsibility | Set up Nginx or OS baseline |
| Collection | Distributes groups of roles, plugins, and docs under one version | `acme.platform` version `1.3.0` |
| Galaxy / Automation Hub | Repository receiving and serving collection packages | Internal repository allowing only authorized groups to pull and install |

In playbooks, collection resources are typically called by **FQCN** (*Fully Qualified Collection Name*):

- Role: `acme.platform.os_baseline`.
- Module: `acme.platform.validate_config`.
- Built-in module: `ansible.builtin.template`.

Using FQCNs clearly identifies the source of a module or role, especially when multiple collections contain similarly named plugins.

**Usage scenario:** the infrastructure team develops an `os_baseline` role and a configuration validation module. Instead of copying code into every project, they publish `acme.platform`. Linux server automation projects can install a specific version of the collection and share the same variable API, configuration style, and update workflow.

## 2. Designing Namespace, Name, and Repository Structure

Collection names follow the pattern:

```text
<namespace>.<collection_name>
```

For `acme.platform`:

- `acme`: namespace identifying the owner in Hub or Galaxy.
- `platform`: collection name representing the group of capabilities provided.
- `acme.platform`: identifier used to search for and install the collection.
- `1.3.0`: independent version of the collection, not necessarily matching the Ansible Core version.

A maintainable convention is to use lowercase, concise, meaningful names that remain consistent across repositories, metadata, CI pipelines, and consumer documentation. When using a private repository, the publishing team must hold permissions for that namespace.

You can initialize the skeleton with the Ansible Galaxy tool:

```bash
ansible-galaxy collection init acme.platform
```

This creates a basic collection structure. After adding the components actually needed, a repository can look like:

```text
acme/
└── platform/
    ├── galaxy.yml
    ├── README.md
    ├── CHANGELOG.md
    ├── meta/
    │   └── runtime.yml
    ├── roles/
    │   └── os_baseline/
    │       ├── defaults/
    │       │   └── main.yml
    │       └── tasks/
    │           └── main.yml
    ├── plugins/
    │   └── modules/
    ├── docs/
    └── tests/
```

The **collection root directory** is where `galaxy.yml` resides. When building, point to that root directory. `plugins/modules` holds custom modules if the collection needs them; a role-only collection is still valid. `README.md` is referenced in metadata so consumers know how to install and use the collection.

`tests`, `docs`, and `CHANGELOG.md` support verification and change tracking. You do not have to implement custom modules just to adopt collections: you can start with one or more reusable roles.

## 3. Declaring Metadata with `galaxy.yml`

`galaxy.yml` is the primary metadata telling the build tool the **name, version, release details, and collection dependencies**.

Example `acme/platform/galaxy.yml`:

```yaml
---
namespace: acme
name: platform
version: 1.3.0

readme: README.md
authors:
  - Infrastructure Team
description: Roles and plugins standardizing internal infrastructure configuration
license:
  - MIT
tags:
  - infrastructure
  - automation
  - devops

dependencies: {}

build_ignore:
  - .git
  - .github
  - .venv
  - dist
```

**Explanation of key fields:**

| Field | Purpose | Notes |
| --- | --- | --- |
| `namespace`, `name` | Forms the `acme.platform` identifier | Must match the identifier registered/governed in the Hub |
| `version` | Specifies the release package version | Each release should use a new version |
| `readme` | Points to the user guide file | The file must exist in the project |
| `authors`, `description`, `tags` | Helps search, identify, and govern the package | Use real organizational details |
| `license` | Declares the content license | `MIT` is used for illustration; replace with an organization-approved license |
| `dependencies` | Declares other collections this package depends on | Use compatible version constraints |
| `build_ignore` | Excludes paths not needed in the built package | Prevents bundling temp files, Git repos, or non-runtime internal data |

This file is **collection** metadata. Do not confuse `dependencies` in `galaxy.yml` with `dependencies` in `roles/<role>/meta/main.yml`:

- `galaxy.yml.dependencies` specifies **other collections** required when consuming the package.
- `roles/<role>/meta/main.yml.dependencies` specifies **roles that must execute before the current role**.

Collections and roles handle two separate dependency layers: component distribution and task execution ordering.

### 3.1. Declaring Dependencies on External Collections

If `acme.platform` actually uses plugins or modules from `ansible.posix`, declare:

```yaml
dependencies:
  ansible.posix: ">=1.5.0,<2.0.0"
```

The version range above is only a **constraint example**: align it with the collection and Ansible Core versions tested in your organization. If there are no external dependencies, keep `dependencies: {}`.

Declaring dependencies informs the collection installer of additional packages to resolve; it does not guarantee every install source has a version satisfying the constraints. Internal repositories and pipelines must still ensure dependent packages are available and approved.

### 3.2. Declaring Ansible Core Compatibility

A collection can also declare compatibility requirements in `meta/runtime.yml`:

```yaml
---
requires_ansible: ">=2.16.0"
```

This example is appropriate only when organizational tests confirm support for Ansible Core 2.16 and above. Before each release, consider actual controller versions and plugin compatibility. **Do not pick a minimum version merely because it runs on a developer laptop**; set bounds based on actual support and testing.

## 4. Creating a Minimal, Independently Testable Role

To illustrate the packaging lifecycle, we create a role that validates a parameter and prints a message without changing machine state. In real projects, role content may include `package`, `template`, `service`, and appropriate handlers.

**`roles/os_baseline/defaults/main.yml`**

```yaml
---
baseline_profile: standard
```

**`roles/os_baseline/tasks/main.yml`**

```yaml
---
- name: Validate baseline configuration profile
  ansible.builtin.assert:
    that:
      - baseline_profile is string
      - baseline_profile | length > 0
    fail_msg: "baseline_profile must be a non-empty string"

- name: Announce target profile
  ansible.builtin.debug:
    msg: "Applying baseline with profile {{ baseline_profile }}"
```

This role exhibits two important qualities for a shared collection:

1. The `baseline_profile` input has a clear default; callers can override it.
2. Parameters are validated before use; invalid inputs produce a specific error message.

After installing the collection, a project can call the role via FQCN:

**`verify.yml` in a consuming project**

```yaml
---
- name: Verify role inside collection
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Use baseline role from collection
      ansible.builtin.import_role:
        name: acme.platform.os_baseline
      vars:
        baseline_profile: web
```

The key output must include `Applying baseline with profile web`. As the collection expands with modules, lookup plugins, or filter plugins, provide separate API examples for each in the README.

## 5. Internal Versioning Conventions

Collections typically use **MAJOR.MINOR.PATCH** (*Semantic Versioning*), such as `1.3.2`.

| Update Type | Example | When to Use |
| --- | --- | --- |
| PATCH | `1.3.0 → 1.3.1` | Bug fixes preserving compatible input/output contracts |
| MINOR | `1.3.0 → 1.4.0` | Backward-compatible features or adding new roles/modules |
| MAJOR | `1.3.0 → 2.0.0` | Changes that can break playbooks using older versions |

This is a release convention teams choose to adopt; Galaxy tooling does not automatically decide the version bump for you.

For example:

- Fixing a `when` condition that skipped a Linux distro without changing public variable names: typically PATCH.
- Adding a `container_runtime` role without affecting existing roles: typically MINOR.
- Renaming a required variable from `baseline_profile` to `baseline_policy` and dropping the old name: a breaking change, typically MAJOR.

Each release should include a **CHANGELOG** documenting notable changes, fixes, upgrade requirements, and deprecated behaviors. For example:

```markdown
## 1.3.1
- Fixed package selection condition for Ubuntu in the os_baseline role.
- No changes to public variable or role names.

## 1.3.0
- Added os_baseline role.
- Documented baseline_profile variables and usage.
```

When changing inputs, role names, or public FQCNs, treat them as collection API changes rather than purely internal repository edits.

### 5.1. Distinguishing Two Kinds of Versions

- **Collection version:** `1.3.0` declared in `galaxy.yml`, identifying the built and released artifact.
- **Ansible Core version:** for example `2.16.x`, the version of the engine/controller running playbooks.

A `1.3.0` collection does not require Ansible Core `1.3.0`. Core compatibility should be documented separately via `meta/runtime.yml` and a test matrix.

## 6. Building a Collection into an Artifact

In this example, assume the repository contains `acme/platform/` and you are in the parent directory containing `acme/`.

Run the build:

```bash
ansible-galaxy collection build ./acme/platform --output-path ./dist
```

With `namespace: acme`, `name: platform`, `version: 1.3.0`, the expected output is:

```text
dist/acme-platform-1.3.0.tar.gz
```

This is the collection's **distribution artifact**. The `.tar.gz` archive packages content and metadata for Ansible Galaxy installation. Inside the archive is manifest data for identifying resources and versions.

### 6.1. Inspecting the Artifact Before Publishing

On Linux/WSL/CI environments with `tar`, inspect the file list inside the archive:

```bash
tar -tzf ./dist/acme-platform-1.3.0.tar.gz
```

Verify that:

- Artifact name and version match `galaxy.yml`.
- Required roles, plugins, and documentation are present.
- There are no `.env` files, private keys, tokens, Vault password files, CI logs, `.git` directories, or internal data disallowed from distribution.
- Needed templates/modules were not accidentally excluded by `build_ignore`.
- Dependencies are declared sensibly and match deployment environments.

A stronger verification is **installing the artifact into a clean environment** and running a playbook using FQCNs, rather than only running playbooks directly against the source tree.

### 6.2. Installing the Artifact into a Test Directory

The commands below illustrate usage on Linux/WSL or a CI runner:

```bash
ansible-galaxy collection install \
  ./dist/acme-platform-1.3.0.tar.gz \
  -p ./sandbox/collections
```

Ansible places the collection into a layout like:

```text
sandbox/
└── collections/
    └── ansible_collections/
        └── acme/
            └── platform/
```

So Ansible resolves the test install tree, set the collections root path before running the playbook:

```bash
ANSIBLE_COLLECTIONS_PATH="$(pwd)/sandbox/collections" \
  ansible-playbook -i localhost, -c local verify.yml
```

Important point: the path variable points to `sandbox/collections`, **not** directly to `acme/platform`. The `verify.yml` example was shown in Section 4.

This verifies that the built package works when consumed outside the source repository.

## 7. Publishing to an Internal Collection Repository

Many organizations use **Private Automation Hub** or an internal Galaxy API service to govern publishers and consumers. `ansible-galaxy` supports configuring named Galaxy servers instead of repeating URLs in every command.

Example `ansible.cfg` for CI or admin workstations:

```ini
[galaxy]
server_list = corp_hub

[galaxy_server.corp_hub]
url = https://hub.example.invalid/api/galaxy/content/published/
```

The `example.invalid` address is only a **placeholder**. Actual API paths depend on the product, repository config, and Hub version in use; verify the URL provided by your repository administrator. Some systems involve uploading to a staging repository, approval, or promoting the artifact to `published` before consumers can install it.

**Managing authentication:** never commit API tokens to `ansible.cfg`. CI pipelines should retrieve tokens from a secret store and pass them through a secure mechanism supported by your `ansible-galaxy`/Hub version. With a server named `corp_hub`, Ansible Galaxy can accept a token via `ANSIBLE_GALAXY_SERVER_CORP_HUB_TOKEN`; verify accepted permissions, variable names, and endpoints for your actual system.

Once the artifact passes release checks and the account holds publish rights, an illustrative command is:

```bash
ansible-galaxy collection publish \
  ./dist/acme-platform-1.3.0.tar.gz \
  --server corp_hub
```

`publish` is a **write operation against the repository**; run it only in an authorized pipeline or release stage after verifying version, content, and permissions. A successful `build` alone does not mean the artifact is published.

After pushing, check import status, approval, and read permissions in the Hub UI/API. A successful publish command does not necessarily mean all consuming teams immediately see the package if the repository enforces an approval or synchronization step.

### 7.1. Least-Privilege Access Control

A suitable role model for an internal repository:

| Role | Required Permissions |
| --- | --- |
| Collection development team | Edit source code, open review requests, run CI |
| CI release account | Upload/publish to designated namespaces |
| Collection consumers | Read/install approved versions only |
| Hub administrators | Manage namespaces, repositories, tokens, and approval policies |

Separating publish tokens from read-only tokens reduces blast radius if a consuming environment is compromised. Mask secrets in CI logs; never place tokens, SSH keys, or passwords in repositories or artifacts.

## 8. Consuming Projects Installing and Pinning Versions

Once a collection is in the repository, Ansible projects should not implicitly rely on "latest." Declare required collections in `requirements.yml`:

```yaml
---
collections:
  - name: acme.platform
    version: "==1.3.0"
```

With `ansible.cfg` configured for `corp_hub`, install the package into the project path:

```bash
ansible-galaxy collection install \
  -r requirements.yml \
  --server corp_hub \
  -p ./vendor/collections
```

Then configure the collection path for the controller or runner so playbooks resolve the installed roles/plugins. With CI/Execution Environment workflows, installation normally happens during image builds or workspace preparation rather than downloading over the network on every production run.

**Exact pinning** `==1.3.0` reproduces the exact tested code. A compatibility range may be used in a project undergoing active updates:

```yaml
---
collections:
  - name: acme.platform
    version: ">=1.3.0,<2.0.0"
```

However, a range may pull a newer version on subsequent installs. For environments requiring exact reproducibility, record a pinned version in the requirements file or an organization-adopted lock mechanism.

### 8.1. Checking the Actually Installed Version

The CLI can list installed collections and versions:

```bash
ansible-galaxy collection list acme.platform
```

When using a custom path, verify the path configuration seen by the controller as well. Two versions of the same collection can exist in different collection paths; **search order** can cause a playbook to load an unexpected version.

Ensure CI, staging, and production use the same `requirements.yml`, trusted artifact sources, and documented install procedure. When debugging, check `ansible --version` to see which config file and paths are active.

## 9. CI/CD Pipeline for an Internal Release

Tagging `v1.3.0` in Git is meaningful only when that tag corresponds to a reproducible, tested, and traceable artifact.

A recommended pipeline includes:

```mermaid
flowchart TD
    A["Pull request modifying role/plugin"] --> B["Review + lint + tests"]
    B --> C{"Checks pass?"}
    C -- "No" --> D["Fix issues in PR"]
    D --> B
    C -- "Yes" --> E["Finalize version + CHANGELOG"]
    E --> F["Build artifact once"]
    F --> G["Install artifact in clean environment"]
    G --> H{"Smoke/integration tests pass?"}
    H -- "No" --> D
    H -- "Yes" --> I["Approve release"]
    I --> J["Publish to Hub"]
    J --> K["Verify install + record checksum"]
```

### 9.1. Appropriate Testing Steps

Depending on content type, the pipeline may run:

1. **YAML and Ansible linting:** catch structural issues and common errors in roles/playbooks.
2. **Sanity tests:** run `ansible-test sanity` when the repository layout and tooling follow Ansible collection conventions.
3. **Plugin unit tests:** verify Python/filter/module logic if present.
4. **Integration tests:** run roles or plugins on the controller and supported test environments.
5. **Artifact verification:** install the freshly built tarball into a clean directory and run an example using FQCNs.
6. **Compatibility review:** check `requires_ansible`, dependencies, input variables, and upgrade documentation.
7. **Release content scan:** detect accidentally bundled secrets and verify licenses, code origin, and unexpected changes.

Example verification commands for a consuming playbook with the collection installed:

```bash
ansible-playbook -i localhost, -c local verify.yml --syntax-check
ansible-playbook -i localhost, -c local verify.yml --check --diff
```

`--check` simulates based on each module's support; it does not guarantee catching all runtime errors. For roles that actively modify system state, combine with testing on dedicated staging hosts/VMs.

### 9.2. Artifacts and Traceability

A well-governed release maintains a linked record:

```text
Git commit/tag  ->  galaxy.yml version  ->  collection tarball
                                     ->  checksum
                                     ->  Hub artifact/version
                                     ->  consuming project's requirements.yml
```

Example generating a checksum on Linux:

```bash
sha256sum ./dist/acme-platform-1.3.0.tar.gz
```

Checksums detect artifact tampering or corruption between handoff steps. They **do not replace** trusted build provenance, package signing (where supported), or release approval processes.

Build **once** in the release pipeline and promote that exact artifact through testing and publishing. Rebuilding from source in separate environments can introduce unintended differences due to changing tools, dependencies, or packaged files.

## 10. Upgrading, Backward Compatibility, and Rolling Back

Suppose three projects consume the collection:

| Project | Pinned Version | Upgrade Approach |
| --- | --- | --- |
| Inventory automation | `1.3.0` | Test `1.3.1` in CI, update pin if passing |
| Web configuration | `1.2.4` | Review changes from `1.2.4` to `1.3.1`, verify variables and roles |
| Legacy servers | `1.0.8` | Plan Core, OS, and dependency compatibility before jumping versions |

You do not need to force every team onto the newest release immediately. Each project can schedule upgrades independently, though support policies for older versions are needed so critical-bug releases do not persist indefinitely.

### 10.1. Safe Upgrades

Suppose `1.3.1` fixes a bug in `os_baseline`:

1. Read the CHANGELOG and compare public API changes.
2. Check the Ansible Core, OS, dependency, and inventory compatibility matrix.
3. Update the pinned version in `requirements.yml`.
4. Install into a clean CI/staging environment and run tests.
5. Run `--check --diff` where appropriate, and roll out to a limited host subset with `--limit` once confirmed.
6. Observe operational behavior before expanding scope.

### 10.2. Rolling Back to a Verified Version

If a new release introduces an error, the consuming project can revert `requirements.yml` to an older artifact still available on the Hub, such as `==1.3.0`, and redeploy through the same standard workflow.

Note: **rolling back a collection version does not automatically revert machine state**. A `1.3.1` role may have already altered configuration files, databases, or host permissions. Rollback plans must separately address data and system state, backups, schema migrations, and idempotency of the older role.

For bugs in an already published collection, normally release a new patch version `1.3.2`; never silently overwrite the contents of `1.3.1` under the same version identifier. Keeping artifacts immutable preserves traceability and exact reproducibility.

## 11. Common Packaging and Publishing Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Build reports metadata error | Missing `galaxy.yml`, invalid version format, or missing `readme` file | Check metadata at the exact collection root directory |
| Build succeeds yet role is not found | Archive lacks `roles/<role>/`, wrong FQCN, or installed to another collections path | Inspect tarball, install location, and `namespace.collection.role` name |
| Installing from Hub returns 401/403 | Invalid token, missing read/publish permissions, or wrong endpoint | Verify server config, token, and namespace/repository permissions |
| Publish rejected due to duplicate version | Artifact with same namespace/name/version already exists or overwrite disallowed | Bump version after confirming changes and publish a new artifact |
| Collection install reports missing dependency | Incompatible version or Hub lacks dependent package | Check `galaxy.yml.dependencies`, repository sources, and version ranges |
| CI passes yet deployment target fails | Different Ansible Core, OS, collection path, or variables | Document support matrix and test from the artifact in matching environments |
| Installed new version yet old code runs | Controller loads collection from a higher-priority path | Check `ansible-galaxy collection list` and effective paths |
| Tarball leaks unwanted files | Missing `build_ignore` or repository contains secrets/temp files | Inspect files before build, scan artifact, and update pipeline |
| Minor upgrade breaks existing playbook | Public API changed without declaring a breaking change | Enforce Semantic Versioning rules and add compatibility tests |

When debugging, isolate whether the issue lies in the **publishing source**, **artifact**, **installation**, **collection search path**, or **runtime task**. These are separate stages with distinct fixes.

## 12. Security and Collection Repository Governance

Collections can contain Python code, plugins, and tasks running with elevated privileges across infrastructure. An internal repository is therefore not merely tarball storage—it is a critical link in your software supply chain.

Apply these principles:

- **Review source code and release pipelines.** Only authorized CI accounts should have permission to publish to production namespaces.
- **Separate secrets from artifacts.** Never bundle key files, API tokens, passwords, or inappropriate `ansible-vault` values for distribution. Use a secret manager/Vault at runtime.
- **Pin dependencies.** Vet external collections before adding them to `galaxy.yml`, tracking download sources and tested version matrices.
- **Govern read access.** Which teams or environments may pull internal packages should follow Hub permissions.
- **Retain releases and corresponding sources.** Tags, commits, checksums, changelogs, and test results aid incident investigation.
- **Test on representative environments.** Roles configuring multiple OSes must be tested against all committed OS families and Ansible versions.
- **Monitor post-upgrade failures.** Track hosts, playbooks, collection versions, and applied changes; use `--limit` and phased rollouts to contain blast radius.

In multi-host organizations, this governance lets teams reuse automation while knowing **who released which version, where it runs, and whether that build can be reproduced**.

## 13. Hands-On: From Source to Trial Release

Assume you have an internal Hub and appropriate permissions to test on a dedicated sandbox namespace.

**Exercise 1 — Create the skeleton.** Initialize `acme.platform` with `ansible-galaxy collection init`. Create `README.md` and populate `galaxy.yml` with version `0.1.0` along with description, authors, and an appropriate license. Explain the role of each field.

**Exercise 2 — Package a role.** Create the `os_baseline` role as in Section 4. Write `verify.yml` using `ansible.builtin.import_role` with FQCN `acme.platform.os_baseline` and variable `baseline_profile: web`.

**Exercise 3 — Build and inspect the package.** Run `ansible-galaxy collection build`. Inspect the tarball with `tar -tzf`, install the artifact into a test directory, and run `verify.yml`. Confirm the role loads from the newly built artifact.

**Exercise 4 — Manage versions.** Add an optional variable to the role without breaking the old API. Choose the appropriate version bump, update the CHANGELOG, build the new release, and compare the two artifacts.

**Exercise 5 — Install via Hub.** On an organization-authorized test repository, configure a named server, supply the token via a secret manager, publish the artifact, and reinstall using a version-pinned `requirements.yml`. Verify the installed role can be invoked by FQCN.

**Exercise 6 — Simulate rollback.** Switch the test environment from `0.2.0` back to `0.1.0`, re-run tests, and explain why this action does not necessarily reverse all changes already applied to target hosts.

### Self-Check Questions

1. How does `galaxy.yml` differ from `roles/<role>/meta/main.yml`?
2. For the `os_baseline` role to be invoked as `acme.platform.os_baseline`, where must the namespace and collection name be declared?
3. Why is reinstalling from a clean tarball necessary even if a playbook runs on the source tree?
4. When should PATCH, MINOR, or MAJOR be incremented?
5. What is the difference between publish permission and read-only permission in an internal Hub?
6. Why is installing `>=1.3.0,<2.0.0` harder to reproduce exactly than `==1.3.0`?
7. Why might rolling back to an older collection version fail to restore full system state?

## Key Takeaways

- **A collection is the distribution unit** for Ansible roles, plugins, and documentation under a `namespace.name` identifier and an independent version.
- **`galaxy.yml`** defines metadata, dependencies, and version; **`meta/runtime.yml`** can declare Ansible Core compatibility requirements.
- **`ansible-galaxy collection build`** produces a `.tar.gz` artifact; test built artifacts and inspect contents before publishing.
- **Private Automation Hub / Galaxy API** manages publishing, namespaces, and download permissions; authentication credentials must be protected.
- **`requirements.yml` with pinned versions** enables consuming projects to reproducibly deploy the exact tested code.
- **CHANGELOG, tests, tags, checksums, and rollback policies** make upgrading internal collections verifiable and operationally safe.
