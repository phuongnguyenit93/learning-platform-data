# Searching for Content on Ansible Galaxy or Automation Hub

## 1. Objectives and Context

When automating multi-host configurations with Ansible, you rarely have to write every module and role yourself. **Ansible collections** package modules, roles, plugins, and documentation into searchable, installable, versioned, and reusable units. Choosing the right content keeps playbooks concise, whereas choosing the wrong collection can cause compatibility errors or introduce operational risk.

This lesson belongs to the **Collections** chapter of the infrastructure configuration management path with Ansible. The focus is on **searching, distinguishing, evaluating, and verifying content on Ansible Galaxy or Automation Hub** before using it with inventory, playbooks, roles, and multi-host environments. It includes a hands-on example with the UFW module and how to integrate the chosen collection into a consistent deployment workflow.

After this lesson, you will be able to:

1. Determine from an infrastructure requirement whether to search for a **collection**, **role**, **module**, or another plugin type.
2. Search public collections through the Ansible Galaxy interface and search enterprise-provided content via Automation Hub.
3. Inspect namespace, version, documentation, compatibility requirements, publishing source, and support level.
4. Install the chosen collection, use the module's full name, and verify the installed content with Ansible commands.
5. Document your selection and pin appropriate versions so multiple machines and environments use the same content set.

> Scope: This lesson focuses on the search and selection workflow. Installation actions are illustrated to **verify search results** and do not replace an organization's change approval and deployment testing processes.

## 2. Understanding What You Are Searching For

A search result may be a **collection** containing multiple types of content. Do not confuse a collection name with an individual module or role name.

| Concept | What Is It Used For? | Identification Examples |
|---|---|---|
| Collection | Distribution package with namespace and collection name, containing plugins, modules, roles, documentation | `community.general`, `ansible.posix` |
| Module | An operational unit called in a task, such as configuring a firewall or creating an account | `community.general.ufw` |
| Role | A set of tasks, handlers, templates, vars, etc. organized into a deployment function | A role inside a collection, called by the role's name |
| Plugin | Component extending how Ansible connects, discovers inventory, looks up data, filters values, etc. | Lookup plugin, filter plugin, inventory plugin |
| Namespace | Naming scope tied to the author/publishing organization | The `community` part of `community.general` |

**FQCN (Fully Qualified Collection Name)** helps call content precisely. A module is typically written using the pattern:

```text
<namespace>.<collection>.<module>
community.general.ufw
```

A collection is distributed under `namespace.collection` (e.g., `community.general`); a module appends a final name (e.g., `ufw`). When writing playbooks, use FQCNs to avoid collisions when two collections have modules with the same name. Modules under `ansible.builtin` are built into `ansible-core`, so they do not necessarily need to be searched for and installed from Galaxy.

## 3. Choosing Where to Search: Galaxy or Automation Hub?

<https://galaxy.ansible.com> is the public Ansible content distribution portal. **Automation Hub** is the content catalog and distribution service in the Red Hat Ansible Automation Platform ecosystem, available either as a Red Hat-hosted service or an organization-operated **private Automation Hub**. Interfaces, filter labels, paths, and access permissions may vary by version and deployment configuration.

| Criterion | Ansible Galaxy | Automation Hub / private Automation Hub |
|---|---|---|
| Common purpose | Finding community and publicly released content | Finding content compliant with platform policies and internal catalogs |
| Access permissions | Public content is typically viewable without restriction | May require login, organizational permissions, or API credentials |
| Source types | Many namespaces maintained by different authors | Content provided by Red Hat/partners or curated by the organization |
| Quality signals | Check author, release history, documentation, maintenance, and source code | Also check certification/support level if the deployment provides those labels |
| Enterprise use | Usable after technical and policy evaluation | Typically preferred when licensed, governed, and centrally controlled sources are required |

Do not assume a collection is safe or supported merely because it appears in search results. **Public Galaxy does not mean enterprise-supported**; conversely, not all content present in an Automation Hub carries the same support level. Read the specific labels and policies for each content item.

### Quick Selection Rules

- Self-study projects or exploring community modules: start on **Galaxy**, then read the collection page carefully.
- Organizations using Red Hat Ansible Automation Platform with an approved content policy: search the **designated Automation Hub** first.
- Internet-restricted systems: search the **private Automation Hub** or synchronized internal catalog; installation must go through approved sources.
- Looking up modules already present on the control node: run `ansible-doc` or `ansible-galaxy collection list` before searching further online.

## 4. Six-Step Search Workflow

```mermaid
flowchart TD
    A[State the infrastructure requirement] --> B[Choose Galaxy or Automation Hub]
    B --> C[Search by function, namespace, collection]
    C --> D[Read collection and module/role pages]
    D --> E{Meets compatibility and trust criteria?}
    E -- No --> C
    E -- Yes --> F[Select and record version]
    F --> G[Test install, inspect with ansible-doc]
    G --> H[Add to requirements and test playbook]
```

### Step 1. State the Requirement in Technical Behavior Terms

Instead of typing only `firewall`, specify exactly what needs to be automated: managing UFW rules on Ubuntu, configuring `firewalld` on RHEL, or modifying rules on a network device? These three requirements can lead to different collections and modules.

Record at minimum: target OS/device, resource type, desired behavior (create/modify/delete/query), `ansible-core` version, connection method, and deployment constraints. For example:

```text
Resource: UFW firewall
Target host: Ubuntu
Task: Allow TCP 8080
Tool: Ansible playbook run from control node
Constraint: Do not arbitrarily change default firewall policy
```

### Step 2. Search Using Multiple Keyword Forms

Combine product name, task, and content type:

| Query Type | Example | When Useful |
|---|---|---|
| Technology name | `ufw`, `nginx`, `kubernetes` | Do not yet know which collection contains the needed capability |
| Function | `firewall`, `user management` | Need to find multiple implementation approaches |
| Namespace/collection name | `community.general`, `ansible.posix` | Already heard the collection name and want to verify details |
| Module or role name | `ufw`, `docker_container` | Want to identify which collection contains a component |

Do not assume every search tool searches down to individual modules. Some interfaces prioritize **package-level collections**: open the collection result and browse the plugin/module/role catalog or documentation for that version.

### Step 3. Screen Results Before Opening Full Documentation

Read the **full name**, publishing namespace, functional description, version, release date, and source repository link if available. Distinguish similarly named results from the exact package you need. If filters exist for content type, provider, or support status, use the appropriate filters; actual filter names vary by interface.

### Step 4. Open the Collection Page and Verify the Specific Plugin

Before selecting, check the following facts:

- **Correct behavior:** does the module/role support the parameters and states you need, or only a subset?
- **Correct platform:** does the module run on Linux/Windows/specific network devices; does it require SSH, API, or a dedicated connection plugin?
- **Compatibility:** `ansible-core` and Python versions, collection dependencies, and external libraries.
- **Operations:** how well the module supports check mode/diff mode, whether it is idempotent, and whether it requires `become` privileges or API tokens.
- **Trustworthiness:** publishing source, maintenance status, changelog, known issues, deprecation warnings, and license.
- **Support level:** documentation, support terms, or certification of the specific collection/version being selected.

Module documentation typically describes **Parameters**, **Requirements**, **Examples**, **Notes**, and **Return Values**. Read these sections before copying examples into a playbook.

### Step 5. Choose a Specific Version and Document the Rationale

If the latest collection release requires a newer `ansible-core` than your current system, select a compatible version rather than arbitrarily upgrading your entire infrastructure. Do not infer compatibility from version numbers alone: check release notes, runtime requirements, and dependencies.

A simple selection record:

| Field | Illustrative Value |
|---|---|
| Function | Manage UFW on Ubuntu |
| Collection | `community.general` |
| Target module | `community.general.ufw` |
| Source | Ansible Galaxy or approved internal mirror |
| Version | Fill in **actual compatibility-verified version** |
| Verification | `ansible-doc`, playbook test on staging host |

Recording the selected version allows results to be reproduced months later, after search rankings and default latest releases have changed.

### Step 6. Test Install and Verify Content Names

After evaluating the package and publishing source, install a specific version into a test environment, inspect local documentation, and verify the FQCN. If the module does not appear, re-check the collection, version, and Ansible search paths before editing the playbook.

## 5. Hands-on Search on Ansible Galaxy

**Scenario:** Need a module to declare a UFW rule for Ubuntu hosts in the `webservers` group.

1. Visit <https://galaxy.ansible.com>.
2. Search with keyword `ufw`; if the interface does not show the module directly, try searching `community.general` at the collection level.
3. Open the `community.general` collection page and locate the `ufw` documentation/module section within the content of the version you intend to use.
4. Check the functional description, `rule`, `port`, `proto` parameters, the requirement for UFW to be installed on target hosts, compatible `ansible-core` versions, and check mode notes.
5. Record the module name **`community.general.ufw`**, the collection name **`community.general`**, and the verified version in deployment documentation.

Note: `community.general.ufw` appearing in an example is not a guarantee that an arbitrarily chosen version will work with every Ansible release. **Always check documentation for the exact version before installing**.

### Verifying from the Control Node

```bash
# Check which collections Ansible currently has.
ansible-galaxy collection list

# Install the collection after evaluating source and version.
ansible-galaxy collection install community.general

# Read module documentation after the collection is installed.
ansible-doc -t module community.general.ufw

# List modules available on the control node.
ansible-doc -t module -l
```

The command `ansible-galaxy collection install community.general` is shown here to **illustrate syntax**; without specifying a version, the tool picks a version based on the current source and version resolution policy. In real projects, install from a `requirements.yml` with evaluated versions as described in Section 7.

**Do not confuse commands:** `ansible-galaxy collection list` lists **installed** collections; it does not search the Internet. To **discover** collections in a registry, use the Galaxy/Hub interface and registry documentation; do not assume an `ansible-galaxy collection search` subcommand exists in your CLI version.

### Using the Module After Installation

```yaml
---
- name: Configure service port via UFW
  hosts: webservers
  become: true
  tasks:
    - name: Allow TCP 8080
      community.general.ufw:
        rule: allow
        port: "8080"
        proto: tcp
```

The playbook above only illustrates using the FQCN and a single UFW rule. Target machines must have UFW and the executor must have appropriate privileges; check existing firewall policies to avoid losing connectivity. Adding a rule does not automatically ensure UFW is enabled or that the service port is already listening.

## 6. Hands-on Search on Automation Hub

**Scenario:** An enterprise uses Red Hat Ansible Automation Platform; the DevOps team must pull collections from an organization-approved catalog and know which collections are vetted or carry an appropriate support level.

### Searching in the Hub Interface

1. Open **Automation Hub** via the organization's official link or authorized Ansible Automation Platform interface. Do not guess the address of a private Hub.
2. Use the search bar with the technology name or known collection name. Narrow results by namespace, content type, or support labels if the interface provides those filters.
3. Open collection details. Inspect the namespace, releases, description, module/role/plugin list, documentation, and dependency requirements.
4. Check labels such as **certified**, **validated**, or publisher source, if present. Assign support levels strictly according to the policies and documentation accompanying that specific content; do not conflate different labels.
5. Confirm that the collection and version can be downloaded under the organization's account/tenant, or have been synchronized to the private Hub.
6. Obtain the **API URL** and CLI configuration instructions from the Hub interface or documentation in use; the user login URL and the API URL for `ansible-galaxy` may differ.

### Configuring Ansible to Use an Approved Hub Source

For example, an organization provides an Automation Hub server at `hub.example.com` with its API endpoint. The path and hostname below are **illustrative** and must be replaced with the actual configuration provided by your administrator:

```ini
# ansible.cfg
[galaxy]
server_list = company_hub

[galaxy_server.company_hub]
url = https://hub.example.com/api/galaxy/content/published/
```

The Hub may require an API token or another authentication mechanism. Configure secrets using an organization-approved method (such as environment variables or a secret manager); **never put real tokens in repositories, documentation, or logged commands**. Network access, trusted CA certificates, and corresponding repository permissions may also be required.

After configuring the source and valid authentication, for example:

```bash
# Check available CLI options on the current version.
ansible-galaxy collection install --help

# Install exact collections from requirements.yml from the configured Hub.
ansible-galaxy collection install -r requirements.yml

# Verify collections installed in the active environment.
ansible-galaxy collection list
```

Setting `server_list = company_hub` directs installation requests to the specified registry in the configuration above. If the enterprise allows additional sources, inspect the order in `server_list` and source distribution rules to avoid accidentally pulling an identically named collection from outside the approved catalog.

### When to Search Galaxy Even While Using Hub?

If the Hub lacks a required capability, the engineering team may **consult** Galaxy documentation to explore options. That does not mean it can be installed directly from a public source. The organization may need to review source code, licenses, and dependencies, and then sync or publish an approved version to the private Hub before deployment.

## 7. Freezing Selections with `requirements.yml`

Search results are only useful long-term when the operations team can reproduce the exact set of collections. Use `requirements.yml` to declare dependencies. For example:

```yaml
# requirements.yml
---
collections:
  - name: community.general
    version: "10.0.0"
```

**`10.0.0` is an illustrative version showing exact pinning**, not a claim that it is the latest, approved, or compatible with every environment. In real work, replace it with the version verified in the registry's release section and matching your system's `ansible-core` requirements.

```bash
# Install from the source configured in ansible.cfg.
ansible-galaxy collection install -r requirements.yml

# Verify installed collections and available versions.
ansible-galaxy collection list

# Confirm the target module has documentation on the control node.
ansible-doc -t module community.general.ufw

# Check playbook syntax after the collection is installed.
ansible-playbook -i inventory.ini site.yml --syntax-check
```

With multiple control nodes or execution environments, ensure the same `requirements.yml`, approved registry source, and collection path configuration are used. **Installing a collection on the control node does not install system packages or Python libraries required on managed nodes**; module dependency requirements must still be met separately.

On machines with multiple collection paths, `ansible-galaxy collection list` may show different versions in different locations. Check which path the runtime actually uses, the `collections_path` configuration or corresponding environment variable for your Ansible version, and how collections are packaged into execution environments. If runtime still resolves the wrong version, pinning the version in the file alone does not prove the playbook is running that version.

### Choosing a Fixed Version or a Version Range?

| Declaration | Meaning | Points to Note |
|---|---|---|
| `version: "10.0.0"` | Pins a specific version | Easy to reproduce; appropriate once this version is tested |
| `version: ">=10.0.0,<11.0.0"` | Allows multiple versions within a range | Each install may pick a different version if a new release appears |
| No `version` specified | Lets the installer resolve from available releases | Difficult to ensure environments have identical content over time |

Numbers in the table illustrate syntax only. When consistency between test and production environments is required, **pinning a verified version** is generally easier to control. Upgrade to newer releases through an evaluation, testing, and controlled change process rather than automatically pulling the latest release on every deployment.

## 8. Evaluating Search Results Before Adding to Playbooks

Not every module that performs a desired task is suitable for production. Use the following comparison table to make transparent decisions:

| Question | How to Find Evidence | Typical Decision |
|---|---|---|
| Is the collection from the right source? | Namespace, publisher, source repo link, approved registry | Reject lookalike results with unclear authorship |
| Does it support the target platform? | Requirements, Notes, and module/role description | Pick the right module for Ubuntu, RHEL, or network devices |
| Is it compatible with current Ansible? | Release notes, runtime requirements, dependency metadata | Pick a compatible version or plan an upgrade |
| Is it maintained and supported? | Changelog, release info, support/certification labels | Prefer maintained content aligned with policy |
| Are there additional dependencies? | Module requirements, collection dependencies | Include required packages/SDKs/credentials in the plan |
| Is it safe for repeated runs? | Documentation on idempotency, check mode, diff mode | Test in a representative environment before bulk runs |
| Does it meet security requirements? | License, source code, organizational review, secret handling | Never expose tokens or secrets in code or logs |

**Comparison example:** You find two modules both mentioning "firewall," but one uses `firewalld` and the other manages `ufw`. If your inventory consists of Ubuntu hosts using UFW, choose the module designed for UFW; if your inventory is RHEL with `firewalld`, find the content for `firewalld`. Similar functional names do not guarantee interchangeability.

**Read the matching version's documentation:** A module can change parameters, alter behavior, or become deprecated across collection releases. Search engine results or blog posts may describe a different version. Prioritize documentation matching the exact version to be installed and verify with `ansible-doc` in the actual runtime environment.

## 9. Common Search and Installation Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Searching `ufw` returns no results on Galaxy | Interface searches only by collection, or filters are too narrow | Search `community.general`, open the collection's modules/plugins tab |
| Collection found, but target module is missing | Module belongs to another package, was renamed, or viewing a different version | Search by FQCN, check changelog and docs for the exact version |
| `ansible-galaxy collection list` lacks expected results | Not installed or installed in a different path | Check install command, collection path, and runtime environment |
| `ansible-doc` reports module not found | Wrong FQCN, missing collection, path or version error | Install correct version, verify namespace, and check paths |
| Automation Hub returns `401` or `403` | Missing/invalid token, lacking repository permissions | Check authentication and permissions with Hub admin; never paste tokens into shared logs |
| Hub connection reports TLS error or unreachable | Incorrect API endpoint, CA cert, proxy, or DNS | Use official endpoint, verify CA and network connectivity |
| Install fails due to dependency/version | Target version or dependency unavailable on registry, or incompatible | Read requirements, check supported versions and dependency sources |
| Module fails after installing collection | Missing SDK, package, connection plugin, or permissions on managed node | Read module Requirements section, supply dependencies, and retry |

In enterprise systems, search failures and installation failures are separate issues. Finding a collection in the web UI does not prove the machine running playbooks has permission to download it; downloading a collection also does not prove managed nodes meet execution requirements.

## 10. Practice Scenarios for Self-Check

### Exercise A — Choosing Keywords and Registry

**Prompt:** You need to deploy firewall configurations on RHEL hosts managed by an organization using Automation Platform, and policy permits only content from the private Hub. Where do you start?

**Hint:** Identify the actual firewall daemon and Ansible version; search the private Hub by technology/function name; open the relevant collection/role/module details; read supported platforms and record the version. Only consult external sources for reference when policy permits.

### Exercise B — Distinguishing Search Results from Installed Content

**Prompt:** You find `community.general` on Galaxy and want to use the `ufw` module. In a playbook task, should you call `community.general` or `community.general.ufw`?

**Hint:** `community.general` is the collection name for installation; `community.general.ufw` is the module FQCN inside the task. Verify with `ansible-doc -t module community.general.ufw` after installation.

### Exercise C — Evaluating Compatibility

**Prompt:** The latest collection found requires a newer `ansible-core` than your current environment. Should you immediately install the latest version in production?

**Hint:** No. Check version documentation, pick an approved compatible version, or plan a full upgrade and test cycle. Record the exact chosen version in `requirements.yml`.

### Exercise D — Reproducing Across Environments

**Prompt:** Dev installs one collection version from Galaxy, staging installs another from Hub, and production uses an older execution environment. The same playbook yields inconsistent results. What needs to be checked?

**Hint:** Compare FQCNs, the versions actually loaded, source registries, `requirements.yml`, collection paths, `ansible-core` versions, and execution environment images. Pin and promote the exact same tested content set per organizational workflow.

## 11. Checklist Before Using Discovered Content

- [ ] Clearly identified the need and content type to search for: collection, module, role, or plugin.
- [ ] Selected a registry matching policy: public Galaxy, Automation Hub, or private Hub.
- [ ] Verified namespace, publisher, and actual FQCN.
- [ ] Read **version-matching** documentation and compatibility requirements.
- [ ] Verified dependencies, authentication prerequisites, license, and support level if applicable.
- [ ] Selected, recorded, and pinned the appropriate version in `requirements.yml`.
- [ ] Verified installation with `ansible-galaxy collection list` and documentation with `ansible-doc`.
- [ ] Tested the playbook on a representative environment and reviewed changes before multi-host rollout.

**Conclusion:** Finding a collection is only the discovery step. Consistent operations come from **searching the right source, reading the right version, verifying the right module/role, managing versions, and testing against target systems**. This workflow lets you leverage Ansible Galaxy and Automation Hub while maintaining control over infrastructure configuration.
