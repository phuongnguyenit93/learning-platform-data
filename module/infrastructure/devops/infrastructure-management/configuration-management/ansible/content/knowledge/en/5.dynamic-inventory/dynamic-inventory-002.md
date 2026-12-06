# Selecting the Right Collection for an Inventory Source

## Lesson Objectives

When deploying Ansible on infrastructure where virtual machines scale up and down frequently, IP addresses change, or resources span multiple platforms, maintaining a host list manually easily causes drift. **Dynamic inventory** lets Ansible fetch hosts, attributes, and groups from a managed data source, such as AWS EC2, Azure Resource Manager, Google Compute Engine, VMware vSphere, OpenStack, or a CMDB.

However, no single inventory collection is optimal for every source. This lesson guides you on how to **select a collection and inventory plugin based on the real data source**, identify connectivity, authentication, filtering, host naming, and operational requirements, and then verify the host list before running configuration-changing playbooks.

After this lesson, you will be able to:

- Distinguish **inventory source**, **inventory plugin**, **collection**, **connection plugin**, and Ansible modules.
- Choose the right inventory plugin for cloud platforms, virtualization environments, or asset management systems.
- Set up example AWS EC2 and Azure sources and inspect hosts/groups with `ansible-inventory`.
- Evaluate API read permissions, dependencies, performance, host identity stability, and cross-environment selection risks.
- Document a plugin selection decision that is verifiable and operates consistently between local machines and CI.

## 1. How Is Dynamic Inventory Different from Static Inventory?

With static inventory, operators write out the list of machines manually:

```ini
[web]
web01 ansible_host=10.20.1.11
web02 ansible_host=10.20.1.12
```

When the cloud automatically provisions `web03` or changes `web02`'s IP, that file can become outdated. Dynamic inventory queries a system that knows the current resources and constructs the host list at the moment Ansible loads the inventory.

```text
                       Control node running Ansible
                                  |
                                  | (1) Read inventory source file
                                  v
                         Inventory plugin
                                  |
                                  | (2) API / SDK / credentials
                                  v
                     Authoritative data source
                        cloud / vCenter / CMDB
                                  |
                                  | (3) Return VMs, tags, region, IP, metadata
                                  v
                       Host / group / hostvars
                                  |
                                  | (4) Play selects hosts by group
                                  v
                      Connection plugin (SSH,
                     WinRM, network_cli, ...)
                                  |
                                  v
                          Managed nodes
```

**Distinguishing responsibilities:**

| Concept | Purpose | Example |
| --- | --- | --- |
| **Inventory source** | File/path passed to the `-i` option | `inventory.aws_ec2.yml` |
| **Inventory plugin** | Reads source, calls API, and creates hosts/groups/hostvars | `amazon.aws.aws_ec2` |
| **Collection** | Distribution package of plugins, modules, roles, and docs | `amazon.aws` |
| **Connection plugin** | Determines how to connect from controller to managed node | `ansible.builtin.ssh`, `ansible.builtin.winrm` |
| **Module/action** | Executes work on the target or via an API | `ansible.builtin.package`, `ansible.builtin.ping` |

For example, the `amazon.aws` collection provides a plugin to **list EC2 instances**. However, to configure Linux inside EC2, Ansible still needs SSH user details, keys, network/bastion access, and appropriate modules. Finding a host in AWS **does not prove that host is reachable over SSH**.

Ansible also supports JSON-outputting inventory scripts. For community-supported sources, an **inventory plugin** is usually a better fit because it has built-in parsing, grouping, configuration, and caching mechanisms. A custom script is meant for sources without a suitable plugin or with special transformation needs; the author must maintain its interface and error handling.

## 2. Choose the Collection by Data Source, Not Target OS

When choosing an inventory plugin, the first question is: **which system owns the most accurate list of resources?** A Linux VM running on Azure should be discovered from Azure Resource Manager if Azure manages its lifecycle; you do not pick an SSH inventory plugin just because the machine runs Linux.

Reference table of common sources:

| Data source | Collection | Inventory plugin FQCN | Retrieved data / notes |
| --- | --- | --- | --- |
| AWS EC2 | `amazon.aws` | `amazon.aws.aws_ec2` | Instances, regions, states, IPs, tags; AWS authentication and EC2 read permissions |
| Microsoft Azure VMs | `azure.azcollection` | `azure.azcollection.azure_rm` | VMs, resource groups, IPs, metadata from Azure Resource Manager |
| Google Compute Engine | `google.cloud` | `google.cloud.gcp_compute` | Compute Engine instances, zones, labels, and addresses from GCP |
| VMware vCenter / ESXi | `vmware.vmware` | `vmware.vmware.vms` | Virtual machines from vCenter/ESXi; VMware environment auth and API |
| OpenStack | `openstack.cloud` | `openstack.cloud.openstack` | Server instances in authorized projects/clouds |
| ServiceNow CMDB | `servicenow.servicenow` | `servicenow.servicenow.now` | Server records according to CMDB scope and data |
| Host data already loaded from another source | `ansible.builtin` | `ansible.builtin.constructed` | Creates additional groups/variables; **does not query cloud APIs itself** |

Each plugin has its own config filename rules, Python library requirements, and options. For VMware, use the newer `vmware.vmware.vms` plugin when environment requirements are met: the older `community.vmware.vmware_vm_inventory` plugin has been removed from newer versions of `community.vmware`. For legacy projects, check migration guides before upgrading.

The names above are **FQCNs** (Fully Qualified Collection Names), which specify the collection and plugin unambiguously without depending on name collisions across packages. Always check the documentation for the **actually installed collection version** rather than assuming examples from an older version always work.

### Why Installing `ansible-core` Alone Is Not Enough

`ansible-core` includes core components like parsers, the SSH connection plugin, and the `ansible.builtin.constructed` inventory plugin, whereas the cloud plugins in the table above typically belong to **separately installed collections**. The `ansible` distribution package may bundle many community collections, though versions and scope depend on the release.

Check directly on the controller:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t inventory -l
ansible-doc -t inventory amazon.aws.aws_ec2
```

`ansible-doc` shows a plugin's options, library requirements, and filename rules. If a plugin is missing, verify that the collection is installed in the exact environment used by `ansible-inventory` and that it is compatible with `ansible-core`.

## 3. Criteria for Selecting an Inventory Plugin for a Project

When multiple options exist, evaluate along these axes:

| Criterion | Question to confirm | Consequence if overlooked |
| --- | --- | --- |
| **Authoritative source** | Which system decides which VMs/hosts currently exist? | Missing hosts, duplicate hosts, stale data |
| **Supported scope** | Does the plugin support the resource types, regions, accounts, projects, or resource groups in use? | Incomplete resource retrieval or pulling the wrong scope |
| **Compatibility** | Is the collection version compatible with the controller's `ansible-core`, Python, and SDK? | Plugin fails to load, import/deprecation errors |
| **Authentication and permissions** | Is there an identity mechanism for operators/CI and appropriate read-only API permissions? | 401/403 errors, leaked secrets, or overly broad permissions |
| **Controller → API connectivity** | Can the controller/CI reach the management endpoint? | DNS/TLS/network errors even while target hosts are healthy |
| **Host identity** | Is there a stable ID that does not collide across accounts/projects/regions? | Lost hostvars, overwritten hosts, or targeting wrong machines |
| **Management address** | Use private IP, public IP, or DNS? Is there a network path via VPN/bastion? | Inventory lists hosts, but SSH/WinRM cannot reach them |
| **Filtering and grouping** | Does it support filters, `keyed_groups`, `groups`, and `compose`? | Hosts grouped incorrectly by environment/role |
| **Update frequency** | Does the API have quotas/rate limits; does the plugin support an appropriate cache TTL? | Slow inventory, API errors, or stale views |
| **Maintenance** | Is the plugin still maintained? Are there replacement notices or migration requirements? | Project becomes hard to upgrade and reproduce in CI |

A good decision must **satisfy both host discovery and selecting only the authorized target hosts**. For example, if a plugin returns all VMs in a subscription while a playbook only needs machines tagged `Environment=staging`, you must filter at the source, verify group names, combine with scoped API permissions, and use `--limit` when running if needed.

### Distinguishing Inventory Read Permissions from Host Management Permissions

There are at least two independent permission layers:

1. **Controller → source API:** an identity allowed to list resources and read tags and IPs. On AWS this is EC2 instance describe permissions; on Azure it is read access to resources in the subscription/resource group.
2. **Controller → managed node:** SSH keys, WinRM credentials, network reachability, and `become` privileges on the target machine.

Inventory read permissions do not grant host login access. Conversely, holding a valid SSH key does not mean the inventory API permits listing machines. Separating these two layers aids troubleshooting and enforces least privilege.

## 4. Example: Choosing `amazon.aws.aws_ec2` for AWS

**Context:** the DevOps team manages EC2 application instances created and destroyed automatically in `ap-southeast-1`. Instances carry `Environment=staging` and `Role=web` or `Role=worker` tags. The controller has network reachability to EC2 private IPs (e.g., via VPC, VPN, or bastion).

### Step 1: Install the Collection and Dependencies

In the Python environment used to run Ansible:

```bash
ansible-galaxy collection install amazon.aws

# Python libraries required by the AWS plugin on the controller
python -m pip install boto3 botocore

ansible-doc -t inventory amazon.aws.aws_ec2
```

For real projects, use **tested** versions of the collection and Python libraries, record constraints in appropriate requirements files, and install the same versions in CI. The installation commands above illustrate how to start without hardcoding fixed versions so they do not assume every version is compatible with your Python/Ansible setup.

### Step 2: Prepare API Permissions

The identity on the controller needs permission to read the instance list/metadata within the intended scope. For instance, you can use a granted AWS profile, a workload IAM role, or an appropriate short-lived credential mechanism. Never write `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` directly into inventory files or commit them to Git.

In a dedicated lab shell, when a valid profile exists:

```bash
export AWS_PROFILE=ansible-inventory-readonly
```

The profile name here is an example; in a real system, the profile or role must be created and granted permissions beforehand.

### Step 3: Create Source `staging.aws_ec2.yml`

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

# Select only running instances tagged with staging
filters:
  instance-state-name: running
  tag:Environment: staging

# Use instance ID to distinguish hosts within a source
hostnames:
  - instance-id

# Group by Role tag values: role_web, role_worker, ...
keyed_groups:
  - key: ec2_tags.Role
    prefix: role

# If the controller has network reachability to private IPs
compose:
  ansible_host: private_ip_address
```

Meaning of these options:

- `plugin` explicitly specifies the inventory plugin to execute.
- `regions` limits where queries run, reducing latency and avoiding pulling out-of-scope instances.
- `filters` passes instance filtering conditions to the AWS API; verify actual tag names and states.
- `hostnames` selects a host identifier. Across multiple accounts, assess collision risk and add an appropriate naming strategy.
- `keyed_groups` places hosts into groups based on `ec2_tags.Role` metadata. A host missing the `Role` tag will not join that role group.
- `compose.ansible_host` assigns the address the connection plugin will use. **Network reachability to the private IP must exist**; otherwise, an appropriate public DNS/SSH bastion approach is needed.

Version note: in newer `amazon.aws` releases, use `ec2_tags`; some older examples use `tags`, which has been deprecated. Updating the collection may require adjusting grouping expressions.

### Step 4: Verify Before Running a Playbook

```bash
# Inspect all hosts and hostvars; makes no infrastructure changes
ansible-inventory -i staging.aws_ec2.yml --list

# Inspect the group tree
ansible-inventory -i staging.aws_ec2.yml --graph

# If no data appears, increase verbosity to diagnose plugin/API errors
ansible-inventory -i staging.aws_ec2.yml --graph -vvv

# Inspect the hosts Ansible will select
ansible -i staging.aws_ec2.yml role_web --list-hosts
```

Before running any playbook, confirm that the **region, account, host count, group names, and `ansible_host`** match your assigned scope. If API permissions are missing, machines do not appear, or machines from another environment show up, stop at the inventory check step to fix the data source.

Using `--limit role_web` during a test deployment only adds a restriction layer; it does not replace accurate inventory source filtering and access control.

## 5. Comparison Examples: Azure, GCP, VMware, and OpenStack

Selection and verification follow the same principles as AWS, though **plugin syntax, SDK requirements, and authentication mechanisms differ**. Do not copy AWS keys like `filters`, `regions`, or `hostnames` directly into other plugins.

### Azure Resource Manager

Suitable when VMs are managed within an Azure subscription/resource group. Corresponding collection and plugin:

```bash
ansible-galaxy collection install azure.azcollection
ansible-doc -t inventory azure.azcollection.azure_rm
```

Create `staging.azure_rm.yml`:

```yaml
---
plugin: azure.azcollection.azure_rm

# Example for a lab session with an active Azure CLI session
auth_source: cli

# Fetch only the resource groups within the managed scope
include_vm_resource_groups:
  - rg-app-staging
```

```bash
ansible-inventory -i staging.azure_rm.yml --graph
```

The plugin requires filenames ending in `azure_rm.yml` or `azure_rm.yaml`; this example requires an authenticated Azure CLI and the collection's required dependencies for your version. In CI, prefer passwordless identity mechanisms (managed/workload identity or service principal per policy). The plugin may use public or private IPs depending on VM metadata; **always check `ansible_host`** before relying on connectivity.

### Google Compute Engine

For Compute Engine VMs, choose `google.cloud.gcp_compute` from `google.cloud`; the plugin accepts configuration filenames ending in `gcp_compute.yml`/`gcp_compute.yaml` or `gcp.yml`/`gcp.yaml`. Identify the Google Cloud project, zones, labels, and identity used for queries. Controller libraries and authentication methods must follow the documentation for the exact plugin version.

### VMware vSphere

For virtual machines managed by vCenter/ESXi, choose `vmware.vmware.vms` from `vmware.vmware`. The new plugin's configuration file accepts `vms.yml` or `vmware_vms.yml` suffixes (and `.yaml` variants). Verify API permissions, TLS certificates, IP discovery behavior, and potential VM name collisions across datacenters/folders.

**Migration note:** legacy projects using `community.vmware.vmware_vm_inventory` must check the migration docs; that plugin has been removed from newer versions of the `community.vmware` collection. Do not keep using the old name in new configurations just because you saw it in older guides.

### OpenStack and CMDB

For OpenStack, choose `openstack.cloud.openstack`, manage credentials via OpenStack clouds configuration, and specify the target cloud/project. For a CMDB like ServiceNow, consider `servicenow.servicenow.now` if the CMDB itself is the authoritative source. Verify whether CMDB records accurately reflect currently managed hosts: stale asset updates can leave decommissioned records in dynamic inventory.

## 6. Configuration Rules: Filenames, Collections, and Where Plugins Run

YAML-configured inventory plugins are typically loaded through the `ansible.builtin.auto` plugin based on the `plugin` key in the file. However, a necessary condition is that **the filename must match the pattern required by the plugin**. For example:

| Source file | Matching `plugin:` value |
| --- | --- |
| `staging.aws_ec2.yml` | `amazon.aws.aws_ec2` |
| `staging.azure_rm.yml` | `azure.azcollection.azure_rm` |
| `inventory.gcp_compute.yml` | `google.cloud.gcp_compute` |
| `prod.vmware_vms.yml` | `vmware.vmware.vms` |
| `openstack.yml` | `openstack.cloud.openstack` |

A file named `inventory.yml` containing `plugin: amazon.aws.aws_ec2` may **not be accepted by the AWS plugin** because it lacks the `aws_ec2.yml` suffix. Ansible may then try other parsers and report an unreadable inventory. Always follow the filename constraints documented in `ansible-doc -t inventory <FQCN>`.

An inventory source file **is not a playbook**. It describes how to obtain hosts and variables, and is passed via `-i`:

```bash
ansible-inventory -i staging.aws_ec2.yml --list
ansible-playbook -i staging.aws_ec2.yml site.yml --syntax-check
```

`--syntax-check` on a playbook checks syntax; it does not guarantee the inventory selected the right hosts or that hosts are reachable. Always verify with `ansible-inventory` and target host patterns.

### Where Are Collections Found?

If collections are installed in a project-local directory, ensure Ansible knows their path via collection path settings. Mismatched paths between a developer shell and a CI runner are a common cause of `plugin not found` errors.

One way to structure a project:

```text
ansible-project/
  inventory/
    staging.aws_ec2.yml
  group_vars/
    role_web.yml
  requirements-collections.yml
  requirements-controller.txt
  ansible.cfg
  site.yml
```

The contents of `requirements-collections.yml` can be:

```yaml
---
collections:
  - name: amazon.aws
```

```bash
ansible-galaxy collection install -r requirements-collections.yml
ansible-galaxy collection list
```

When moving to CI or production, add a `version:` field with the **exact tested version**, and pin the corresponding controller Python libraries in Python requirements. Listing only the collection name as shown above is not enough to fully reproduce the environment after a new release.

## 7. Building Groups and Connection Variables Consistently

An inventory plugin may supply hostvars such as region, tags, IP, state, and VM name. Operations teams need to turn that data into groups that are easy to use in playbooks:

- **By environment:** `env_staging`, `env_prod`.
- **By role:** `role_web`, `role_worker`, `role_database`.
- **By location:** region, zone, datacenter.
- **By OS or connection:** Linux via SSH, Windows via WinRM.

Features like `keyed_groups`, `groups`, and `compose` appear in many source plugins; the field names to reference must match the plugin and version in use. For sources that do not directly support the desired grouping style, you can consider the `ansible.builtin.constructed` plugin to create groups **from already-loaded hostvars**. It does not query APIs on behalf of cloud plugins and requires proper inventory source parsing order.

Example playbook managing the `role_web` group:

```yaml
---
- name: Verify staging web servers
  hosts: role_web
  gather_facts: false

  tasks:
    - name: Verify Linux can execute modules over SSH
      ansible.builtin.ping:
```

This playbook only works if:

1. The source plugin actually generates the `role_web` group.
2. The group contains Linux hosts with Python that are authorized for management.
3. The controller has network reachability to `ansible_host` via SSH/bastion.
4. SSH user/key/host key and privilege escalation policies are configured properly.

If the same group includes Windows hosts, split the group or attach appropriate connection/platform variables; **inventory plugin and connection plugin are two independent decisions**. Cloud metadata alone does not establish which connection type to use.

## 8. Operating Multiple Sources and Controlling Changes

A system may use AWS, VMware, and static inventory simultaneously. Ansible accepts multiple `-i` sources:

```bash
ansible-inventory -i inventory/staging.aws_ec2.yml -i inventory/lab.ini --graph
```

Before combining sources, align on:

- **Unique host names:** two sources using the same inventory host name can cause unexpected merging of hostvars/groups; choose namespaced naming or stable IDs.
- **Precedence and ordering:** hostvars from multiple sources/groups can override one another. Verify actual output with `ansible-inventory --host <inventory_hostname>` and order sources intentionally.
- **Environment scope:** separate production credentials and sources from staging; filter strictly.
- **Observability:** check host count, group count, hosts without IPs, and hosts changing state; verify unexpected changes before operating.
- **Load timing:** inventory is normally read at the start of a run. Instances appearing mid-run are not automatically added to the current play's selected hosts; `meta: refresh_inventory` exists when reloading is needed, but it does not automatically expand the host set of a running play.
- **API and caching:** caching reduces API calls but can retain stale information; pick a TTL based on infrastructure churn rate and workflow fault tolerance.

When a plugin supports caching, configure an appropriate cache plugin and expiration. Avoid assuming all inventory plugins support caching identically; read `ansible-doc` for each plugin. Do not use overly long caches for rapidly scaling environments or high-impact operations without verifying current state.

### Workflow Before Running Real Changes

```text
1. Confirm API identity and account/project/subscription
2. ansible-inventory --graph / --list
3. Review hostnames, ansible_host, groups, tags, and host count
4. ansible-playbook --syntax-check
5. Verify connectivity on a small authorized group
6. ansible-playbook --check --diff (when modules support it)
7. Run deployment with --limit and monitor results
```

`--check` simulates changes when modules support it and `--diff` shows differences where applicable; they **do not guarantee every module simulates completely**. In particular, with dynamic inventory, changes in the data source between check time and real execution can alter the host set. Sensitive operations require an approval workflow and recording of the exact selected host set.

## 9. Security and Reliability of Inventory Sources

Dynamic inventory typically requires API permissions to read infrastructure metadata; metadata may contain hostnames, private IPs, tags, account/project IDs, and other internal values. Therefore:

- Use a dedicated identity with least-privilege read permissions, scoped to the account, subscription, project, or resource group; revoke it when no longer needed.
- Prefer roles, managed identities, workload identities, or short-lived tokens. Never commit passwords, access keys, or tokens into `*.aws_ec2.yml`, `*.azure_rm.yml`, or CI logs.
- Protect HTTPS/TLS connections to APIs. For self-managed systems like vCenter or CMDBs, verify certificates and CAs; never disable TLS verification as a long-term fix.
- Note that `ansible-inventory --list` can print full hostvars, sometimes containing sensitive metadata. Store or share outputs only in authorized locations.
- Control tags/labels editable by users: they can influence Ansible host groups and thus playbook scope. Combine tag filtering, RBAC, and inventory output inspection.
- Evaluate retries, timeouts, API quotas, and behavior when a source returns empty data. Critical pipelines should detect abnormally low or high host counts before running tasks.

Use Ansible Vault or an organization-approved secret store when sensitive variables exist. Vault does not manage API permissions itself and does not replace least-privilege access control for inventory accounts.

## 10. Troubleshooting Collection and Inventory Plugin Selection

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `Failed to parse inventory`, `plugin not found` | Collection not installed, incompatible plugin, or filename does not match pattern | `ansible-galaxy collection list`, `ansible-doc -t inventory <FQCN>`, check filename suffix and `-vvv` logs |
| `ModuleNotFoundError` for cloud SDK | Missing Python package in the interpreter running Ansible | Check `ansible --version` and install dependencies per collection docs in the controller's Python |
| API returns `401/403` | Missing credentials, wrong account/project, or missing read permission | Re-verify identity, API permissions, and scope; do not broaden permissions indiscriminately |
| Empty inventory | Wrong region, filter/tag, missing permissions, or no matching resources | Check regions, tag values, states, source identity, logs, and actual platform data |
| Hosts present but `UNREACHABLE` | `ansible_host` is an unreachable IP, wrong connection, user/key/bastion | Review hostvars, routes, SSH/WinRM, and inventory group vars |
| Two machines merged into one host | `hostnames` configuration is not unique across sources | Choose namespaced stable instance IDs/identifiers; check for duplicates before running |
| Group `role_web` missing | Missing/misspelled `Role` tag, renamed plugin variable, wrong `keyed_groups` | Inspect `--list` and `--graph`, compare against actual fields (e.g., `ec2_tags.Role`) |
| Slow execution, rate limit warnings | Querying too many regions/accounts or low API quota | Narrow scope, review caching/timeouts/retries, and schedule queries |
| CI results differ from local machine | Different collection/Python SDK versions, credentials, or config paths | Pin dependencies, use identical inventory config, verify identity and collection paths |
| Old VMware plugin stops working | Legacy plugin was replaced or removed in newer collection | Check `vmware.vmware.vms` and perform migration per docs |

### Diagnostic Order

```bash
# 1. Runtime and collection versions
ansible --version
ansible-galaxy collection list
ansible-doc -t inventory -l

# 2. Read docs for the specific plugin in use
ansible-doc -t inventory amazon.aws.aws_ec2

# 3. Inspect inventory results without SSHing to hosts
ansible-inventory -i staging.aws_ec2.yml --graph -vvv
ansible-inventory -i staging.aws_ec2.yml --list
```

If inventory already loads the correct hosts while playbook connections still fail, move on to checking **the connection plugin and target host management permissions**. Do not swap inventory plugins just because SSH times out when host/IP data is already accurate.

## 11. Practice Exercise: Defending an Inventory Selection Decision

Choose one of three scenarios:

| Scenario | Suggested collection/plugin | Key verification questions |
| --- | --- | --- |
| Auto-scaling EC2, target only staging VMs with tag `Role=web` | `amazon.aws.aws_ec2` | Do filters exclude production? Is the role group created properly? |
| Application VMs inside a dedicated Azure resource group | `azure.azcollection.azure_rm` | Are subscription/resource group scope and IP type correct? |
| Internal VMs managed by vCenter | `vmware.vmware.vms` | Is VM identity unique? Does the controller have API permissions and connectivity to management IPs? |

Steps to perform:

1. Record the **authoritative source system**, plugin FQCN, and collection; explain why it is better than a static inventory source.
2. Check Python, Ansible, SDK, API permission, and filename rules using `ansible-doc`; choose a secret-free authentication method.
3. Create the YAML source file in an authorized test environment; restrict scope using account/project, region/resource group, and filters.
4. Run `ansible-inventory --graph` and `--list`, and inspect `ansible_host` values, groups, and host counts.
5. Explain how the controller connects to hosts after loading inventory and propose how to verify changes before deployment.
6. Propose how to pin collection and SDK versions and handle caching/observability when moving into CI.

**Completion criteria:** you can select a plugin matching the real data source, understand installation and access requirements, inspect generated hosts/groups, and provide evidence that the inventory includes only intended targets before running configuration management playbooks.

## References

- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugin and script architecture.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): YAML file syntax, `keyed_groups`, `compose`, caching, and multi-source loading order.
- [Ansible — AWS EC2 inventory](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): filename rules, configuration options, and AWS source requirements.
- [Ansible — Azure Resource Manager inventory](https://docs.ansible.com/projects/ansible/latest/collections/azure/azcollection/azure_rm_inventory.html): authentication, resource group filtering, hostvars structure.
- [Ansible — Google Compute inventory](https://docs.ansible.com/projects/ansible/latest/collections/google/cloud/gcp_compute_inventory.html): GCP source requirements and filenames.
- [Ansible — VMware VM inventory](https://docs.ansible.com/projects/ansible/latest/collections/vmware/vmware/vms_inventory.html): supported VMware plugin and migration notes.
- [Ansible — OpenStack inventory](https://docs.ansible.com/projects/ansible/latest/collections/openstack/cloud/openstack_inventory.html): fetching hosts from OpenStack.
