# Distinguishing ansible-core, the Ansible Package, Collections, and Commercial Platforms

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `ansible-core`, the community `ansible` package, Ansible Collections, and Red Hat Ansible Automation Platform (AAP).
- Choose an installation option suited to learning, automating configuration on a few machines, or operating at organizational scale.
- Read a playbook using FQCN module names and identify which modules belong to the core vs. which must be provided via collections.
- Verify versions, installation sources, and dependencies when moving a playbook from a personal machine to a shared execution environment.

## 1. Four Concepts Often Collectively Called "Ansible"

Suppose an operations team wants to manage the configuration of 200 Linux machines. They need a tool to read *inventory*, connect to target machines, run *playbooks*, and use modules to enforce configuration state. As the number of using teams grows, they also need scheduling, access control, credential management, and audit trails of automation runs.

Those needs belong to **two different layers**: the automation content execution layer and the operational orchestration layer. In the Ansible ecosystem, four names describe distinct scopes:

| Component | Nature | Primarily provides | Typical usage |
| --- | --- | --- | --- |
| **`ansible-core`** | Python package containing the Ansible language and execution engine | CLI, inventory/playbook processing, connection mechanics, plugins, and built-in modules | Install `ansible-core`, then selectively add needed collections |
| **`ansible` (Ansible community package)** | Larger Python distribution package depending on `ansible-core` | `ansible-core` plus a community-curated set of collections per release | Install `ansible` to get many ready-to-use modules/plugins across varied infrastructure |
| **Ansible Collection** | Packaging and distribution unit for **automation content** | Modules, plugins, roles, playbooks, and docs under a specific namespace | Install from Ansible Galaxy, Automation Hub, or other sources; reference via FQCN |
| **Red Hat Ansible Automation Platform (AAP)** | Commercial platform for developing, sharing, orchestrating, and governing automation | Automation controller, automation hub, Event-Driven Ansible, execution environments, RBAC, and governance | Deploy/subscribe to the platform based on organizational needs and support policies |

**Key relationship:** collections are *loaded by the runtime*; the `ansible` package is one way of distributing the runtime bundled with many collections; AAP organizes running and governing Ansible content through configured execution environments.

```text
                         Automation project
          inventory + playbooks + variables + roles
                                  |
                                  v
                     ansible-core (runtime)
                        |              |
                  ansible.builtin   additional collections
                                  |
                           Managed machines
                      Linux, Windows, network devices...

pip package "ansible": ansible-core + community-curated collections

Ansible Automation Platform:
  controller / hub / Event-Driven Ansible / RBAC / monitoring
                                  |
                                  v
               Execution Environment (container)
                   runtime + collections + dependencies
                                  |
                                  v
                           Managed machines
```

In this lesson, the "control node" is where Ansible executes commands; the "managed node" is the playbook's target. In the standard model, Ansible controls remotely over SSH, WinRM, or a device-appropriate protocol; using AAP does not change the definition of those two roles.

## 2. `ansible-core`: The Execution Core

`ansible-core` is the minimal choice when you want tight control over what Ansible content enters your runtime environment. It handles the foundational work:

1. Reading inventory to determine hosts and host groups.
2. Reading YAML playbooks and executing tasks, conditionals, loops, variables, and Jinja2 templates.
3. Using appropriate connection/action/strategy plugins to interact with target machines and orchestrate tasks.
4. Locating and executing modules or plugins requested by the playbook.

Installing `ansible-core` still gives you familiar commands such as `ansible`, `ansible-playbook`, `ansible-inventory`, `ansible-doc`, and `ansible-galaxy`. You **do not need the community `ansible` package** to run a playbook that uses only built-in core content.

Examples of built-in modules:

- `ansible.builtin.ping`: verifies Ansible can connect and execute a module on the host; this is not ICMP ping.
- `ansible.builtin.copy`: copies content or files to the target host.
- `ansible.builtin.template`: creates files from Jinja2 templates.
- `ansible.builtin.apt`: manages packages on APT-based systems.

These modules are referenced via `ansible.builtin`. This is a **synthetic collection** provided by `ansible-core`, not a collection you need to download from Galaxy. `ansible.legacy` is also a synthetic collection providing backward-compatible plugin lookup for legacy short names.

Example playbook using only core:

```yaml
---
- name: Create illustrative configuration file
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Create a file managed by Ansible
      ansible.builtin.copy:
        dest: /tmp/ansible-core-demo.txt
        content: "managed_by=ansible-core\n"
        mode: "0644"
```

This task can run with only `ansible-core` on a Linux or macOS machine that has `/tmp` and a compatible Python. The full name `ansible.builtin.copy` clearly indicates the module comes from core.

**Important limitation:** `ansible-core` does not include modules for AWS, Cisco devices, Docker, or specialized services. Those capabilities come from external collections and any libraries those collections require.

## 3. The `ansible` Package: Community Distribution

The name `ansible` appears in many contexts. When speaking about the **Python package named `ansible`**, we mean the *Ansible community package*.

This package:

- Depends on `ansible-core`, so it uses the same playbook engine and familiar CLI tools.
- Bundles a curated set of collections selected by the community at release time; this is not every collection available on Ansible Galaxy.
- Has its own release schedule and **separate version numbering** compared to `ansible-core`. For example, per the 2026 community release schedule, the Ansible 15.x line uses `ansible-core` 2.22; never infer the core version from the `ansible` package's version number.

Installing the `ansible` package gives you more content out of the box. However, it **does not automatically provide** a centralized management UI, multi-team scheduling, RBAC, or AAP services.

Distinguish clearly:

- `pip install ansible-core`: start with the runtime and built-in modules/plugins.
- `pip install ansible`: start with the runtime plus a curated bundle of collections.
- `ansible-galaxy collection install namespace.collection`: add or update a collection from a configured distribution source.

A collection installed separately with `ansible-galaxy` has an independent lifecycle. Upgrading `ansible-core` or the `ansible` package does not mean separately installed collections are automatically updated alongside it.

## 4. Collections: Extending Ansible Content by Namespace

A collection packages content under a `namespace.collection` name. For example:

| Collection | Example FQCN | Illustrative purpose |
| --- | --- | --- |
| `ansible.builtin` | `ansible.builtin.copy` | Modules built into `ansible-core` |
| `community.general` | `community.general.ini_file` | Manage parameters in INI files |
| `ansible.posix` | `ansible.posix.authorized_key` | Manage SSH public keys on POSIX systems |
| `cisco.ios` | `cisco.ios.ios_config` | Automate Cisco IOS device configuration |

The three parts of **`namespace.collection.plugin`** specify the namespace, collection, and specific content item respectively. This naming form is a *Fully Qualified Collection Name* (**FQCN**).

An authored collection can have a source layout such as (illustrative only):

```text
my_namespace/
  my_collection/
    galaxy.yml
    plugins/
      modules/
      filter/
      lookup/
    roles/
    playbooks/
    docs/
```

Not every collection contains all of these directories. A collection can hold modules, roles, plugins (filter, lookup, inventory, connection, etc.), playbooks, and documentation. **A collection is not a standalone `ansible-core` installation**: its content requires a compatible runtime to execute.

### Installing and Declaring Dependencies

To try a single collection individually:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list
ansible-doc -t module community.general.ini_file
```

In a project, declare required collections in `requirements.yml`:

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix
```

Then install them:

```bash
ansible-galaxy collection install -r requirements.yml
```

The example above works for exploration; in CI/CD and production, **pin tested collection versions** using the `version` key in `requirements.yml` and check `ansible-core` compatibility. Organizations must also manage Python versions, OS packages, and Python libraries required by modules. Installing a collection does not guarantee that non-Ansible dependencies are automatically installed.

By default, collections installed manually via `ansible-galaxy` usually reside in `~/.ansible/collections/ansible_collections/`, unless a different path is configured. When moving to containers or execution environments, ensure collections are genuinely present inside the **job execution environment**, rather than existing only on a laptop.

### Why Use FQCNs?

Two collections can both define a plugin named `copy` or `config`. If you only write the short name, resolution depends on plugin search rules and the playbook/role context. Writing `ansible.builtin.copy` or `community.general.ini_file` tells readers exactly where the content comes from and reduces ambiguity when adding collections.

The `collections:` keyword in a playbook only sets the search scope for certain short names; **it does not install collections**. Therefore, declaring `collections: [community.general]` without installing `community.general` can still fail with a module-not-found error.

## 5. Lab: Comparing Core and an Additional Collection

Perform this in a dedicated **Python virtual environment**. Example on Linux/macOS:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install ansible-core

ansible --version
python3 -m pip show ansible-core
ansible-doc -t module ansible.builtin.copy
```

`ansible --version` prints the active **ansible-core** version. You can observe the Python path and where Ansible searches for collections in that version output.

Create `site.yml`:

```yaml
---
- name: Practice modules from core and a collection
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Write marker using core module
      ansible.builtin.copy:
        dest: /tmp/ansible-overview.txt
        content: "created_by=ansible\n"
        mode: "0644"

    - name: Write INI config using community.general
      community.general.ini_file:
        path: /tmp/ansible-overview.ini
        section: app
        option: mode
        value: demo
        mode: "0644"
```

In a fresh environment with only `ansible-core`, the `ansible.builtin.copy` task is built in; `community.general.ini_file` requires the `community.general` collection. Install the collection and run:

```bash
ansible-galaxy collection install community.general

# Preview changes, if modules support check/diff:
ansible-playbook -i localhost, site.yml --check --diff

# Apply on the practice machine:
ansible-playbook -i localhost, site.yml
```

This experiment only touches two files under `/tmp` on the machine running the command. The first real run typically reports changes for creating the files; subsequent runs ideally report unchanged status if contents already match. This demonstrates **convergence and idempotency** for those modules.

If you replace `python3 -m pip install ansible-core` with `python3 -m pip install ansible` in a **new** virtual environment, the community package's bundled collections may already include `community.general`. Check with `ansible-galaxy collection list` rather than assuming every version bundles the exact same collection set.

To inspect which Python packages are installed in the current environment:

```bash
python3 -m pip show ansible ansible-core
ansible --version
ansible-galaxy collection list
```

Not seeing the `ansible` Python package when `ansible-core` is installed is completely normal. Conversely, a collection can exist outside the `pip` environment (such as in a user directory), so check **both Python packages and collection paths** when troubleshooting.

## 6. Ansible Automation Platform: Governing Automation Execution

When an individual runs `ansible-playbook` on their own machine, credentials, Python environments, and logs usually live on that machine. In an organization, you need agreement on who can run what, against which inventory, on what schedule, with which content and library versions, and who can view results.

**Red Hat Ansible Automation Platform (AAP)** addresses those operational needs. As grouped in the AAP 2.6 documentation, the main capabilities include:

| Capability | AAP component / concept | Value |
| --- | --- | --- |
| Playbook execution orchestration | **Automation controller** (Automation Execution) | Projects, inventories, credentials, job templates, workflows, RBAC, schedules, and job history |
| Content distribution | **Automation hub** (Automation Content) | Store/share collections and execution environment images according to organizational policy |
| Event-driven response | **Event-Driven Ansible controller** (Automation Decisions) | Rulebooks monitor events and trigger actions when conditions match |
| Consistent execution | **Automation execution environment (EE)** | Container image holding the runtime, collections, and required dependencies |
| Multi-location workload distribution | **Automation mesh** | Connects and routes work to appropriate execution nodes |

In a typical lifecycle:

1. Engineering teams store playbooks, roles, and `requirements.yml` in Git.
2. Platform teams build an **execution environment** with tested versions of `ansible-core`, collections, and dependencies.
3. Automation controller pulls project content, uses authorized inventories and credentials, and runs jobs inside the corresponding EE.
4. Authorized users inspect results, logs, and run history; rulebooks can trigger workflows when matching events occur.

**AAP does not replace playbook syntax or the collection concept.** Ansible-authored playbooks remain the executed content; AAP adds organizational, governance, and scaling mechanisms. A job that succeeds on a laptop can still fail in AAP if the EE lacks a collection/library, the run account lacks permissions, the inventory is wrong, or connection settings differ.

### Are AAP, AWX, Galaxy, and Automation Hub the Same?

- **AWX** is the upstream open-source project behind automation controller technology. Do not assume AWX has the same product scope, release process, or support commitments as commercial AAP.
- **Ansible Galaxy** is the community ecosystem/service for discovering and distributing roles and collections.
- **Automation Hub** is the content distribution component within AAP, supporting organization-curated and managed content workflows.
- **Community collections** and **vendor-certified/supported collections** differ in maintenance origin, testing rigor, and support policy. Installing AAP does not mean every arbitrary collection on Galaxy is supported by Red Hat.

AAP is a commercial product tied to subscription terms and support entitlements; `ansible-core` and the community `ansible` package can be used independently for open-source automation. Choose the platform based on actual governance needs, not merely host count.

## 7. Choosing the Right Tooling for Each Scenario

| Scenario | Reasonable starting choice | Reason |
| --- | --- | --- |
| Learning inventory, SSH, playbooks, variables, templates, and core modules | `ansible-core` | Small scope; clearly shows what core provides |
| Wanting many modules for varied infrastructure immediately during experimentation | `ansible` package | Includes a pre-selected bundle of community collections |
| Automating a specific technology (Linux POSIX, network devices, cloud, etc.) | `ansible-core` + needed collections | Explicit control over scope and dependency versions |
| Running in CI/CD or multiple projects needing repeatable results | Pinned core/collection versions and standardized EE | Minimizes drift between developer machines and runtime |
| Multiple teams needing RBAC, schedules, approvals, reporting, and centralized governance | Evaluate AAP against organizational requirements | Provides platform-level orchestration, content distribution, and governance |

**Two principles when operating across many machines:**

1. Separate **content** (playbooks, roles, collections) from the **runtime environment** (core, Python, dependencies, and EE). Together they determine the outcome.
2. Control versions and review changes. `--check`/`--diff` help preview supported modules, but do not prove every module or external system is fully simulated.

## 8. Common Misconceptions and Troubleshooting

| Statement or error | Correct understanding and resolution |
| --- | --- |
| "Without the `ansible` package installed, playbooks cannot run." | False; `ansible-core` provides the CLI and can run playbooks using built-in content. |
| "`ansible.builtin` must be installed from Galaxy." | False; it is core's synthetic built-in collection. |
| "Putting `collections: [community.general]` in the playbook is enough." | False; that declaration does not install content. Run `ansible-galaxy collection install` or bake the collection into the EE. |
| "Installing `ansible` gives you every module from Galaxy." | False; it only includes the community release's curated collection set, and non-collection dependencies may still need separate installation. |
| "Ansible version 15 means core 15." | False; each package has its own numbering. Check the compatibility matrix and verify the actual runtime. |
| "The playbook ran on my laptop so it will naturally run in AAP." | False; verify the EE, collections, Python, credentials, inventory, permissions, and connectivity. |
| "Using AAP means all automation content is supported." | False; support scope depends on product, version, content origin, and vendor terms. |

When encountering `couldn't resolve module/action 'community.general.ini_file'`, check in order: is the FQCN spelled correctly; is the collection installed in the right runtime environment; is the collection path searched by Ansible; is the core version compatible with the collection. Run `ansible-doc` and `ansible-galaxy collection list` from **the exact same environment** as the job command to avoid misdiagnosis.

## 9. Self-Check Questions

1. What is the minimum package needed for a playbook using only `ansible.builtin.copy` and `ansible.builtin.template`?  
   **Answer:** `ansible-core` along with appropriate basic runtime prerequisites.
2. Why can you install `ansible-core` and still use `community.general.ini_file`?  
   **Answer:** because `community.general` is a separate collection that can be installed additionally and loaded by the runtime when needed.
3. Two engineers run the same repository but get different results. Aside from inventory, what should be checked?  
   **Answer:** `ansible-core` version, collections, Python/related libraries, Ansible configuration, credentials, and execution environment.
4. An organization wants to grant permissions for multiple teams to run playbooks on schedule with centralized audit logs. Which components should they evaluate?  
   **Answer:** capabilities of Ansible Automation Platform, especially automation controller and execution environments.

## Official References

- [Installing Ansible — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html): the `ansible-core` and `ansible` packages.
- [Releases and maintenance — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): lifecycles and version compatibility tables.
- [Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCNs and collection search scope.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): Galaxy, `requirements.yml`, and installation paths.
- [Ansible components — Red Hat Ansible Automation Platform 2.6](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/discover-ansible_components): automation execution, content, decisions, and mesh.
- [Define, create, and build execution environments — AAP 2.6](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-define__create__and_build_execution_environments): role of container-based execution environments.
