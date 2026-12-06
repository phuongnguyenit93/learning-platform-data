# Configuring Inventory Sources from Cloud Infrastructure or Asset Systems

When a system has hundreds of virtual machines and containers, the host list changes constantly: new machines are created through autoscaling, old ones are deleted, IP addresses change, and resources move between staging and production environments. If you have to manually update a `hosts.ini` file on every change, the inventory quickly stops reflecting reality.

**Dynamic inventory** allows Ansible to query an **external data source**, such as a cloud provider API or an asset management/CMDB system, to generate hosts, groups, and host variables at runtime. This allows the same playbook to manage the exact set of existing machines without rewriting individual host addresses into Git.

This lesson belongs to the **Dynamic Inventory** chapter of the Ansible module. You will configure two common source types — **AWS EC2** and **NetBox** (a network and infrastructure asset management system) — while learning how to scope queries, build groups from metadata, choose connection addresses, protect credentials, and verify inventory before deploying to multiple machines.

## 1. How Does Dynamic Inventory Work?

Simplified flow diagram:

```text
                       Control node / CI runner
                  ┌──────────────────────────────┐
                  │ ansible-inventory / playbook │
                  └──────────────┬───────────────┘
                                 │ reads plugin config file
                                 ▼
                  ┌──────────────────────────────┐
                  │ Inventory plugin             │
                  │ - authenticates & calls API  │
                  │ - filters resources          │
                  │ - creates host / group / vars│
                  └──────────────┬───────────────┘
                                 │ read-only API call
                 ┌───────────────┴────────────────┐
                 ▼                                ▼
          Cloud provider API              CMDB / Asset API
          EC2, Azure, GCP, ...            NetBox, internal systems
                 │                                │
                 └───────────────┬────────────────┘
                                 ▼
                       Runtime inventory
                    host + group + hostvars
                                 │
                                 ▼
                        Select host pattern
                                 │
                                 ▼
                   Connect via SSH / WinRM / ...
                   and execute playbook tasks
```

In this model, **calling the API to read resource information** and **connecting to configure target machines** are two separate operations. For example, you may be allowed to use the AWS API to list EC2 instances yet be unable to SSH into them due to missing network routing, SSH keys, or access permissions. A successful `ansible-inventory --graph` does not prove connectivity for running tasks.

### Comparing Static and Dynamic Inventory

| Criterion | Static inventory | Dynamic inventory |
| --- | --- | --- |
| Host source | INI/YAML file maintained by the team | Cloud API, CMDB, or an external source |
| Updates when adding/removing machines | Usually requires editing files | Reflects source data on each query or per cache |
| External dependencies | Can be viewed offline | Depends on API, permissions, connectivity, and SDKs |
| Groups | Declared directly | Can be generated automatically from tags, roles, sites, regions |
| Data freshness | Depends on file update process | Depends on query timing and cache duration |
| Main risks | Stale lists, editing the wrong host | Overly broad queries, broken credentials, API errors, bad metadata |

Ansible supports **inventory plugins** and **external inventory scripts**. For new work, prefer plugins because they integrate better with Ansible's configuration system and collections. Scripts can still be used for legacy systems or specialized sources, but you must maintain the output interface and error handling yourself.

## 2. Components of an Inventory Plugin Configuration

A dynamic inventory source is typically described by a YAML file containing a `plugin` field with the plugin's full name (*FQCN*). Common concepts:

| Component | Role | Example |
| --- | --- | --- |
| `plugin` | Selects the data-reading plugin | `amazon.aws.aws_ec2`, `netbox.netbox.nb_inventory` |
| Query scope | Retrieves only resources authorized for management | Region and tags, site, or role |
| Credentials | Allows the plugin to read the API | IAM role/profile, API token supplied via environment |
| `hostnames` | Chooses the host identifier in inventory | EC2 instance ID or standardized tag |
| `compose` | Computes additional host variables from API attributes | `ansible_host` taken from private IP |
| `keyed_groups` / `group_by` | Automatically creates groups by metadata | `role_web`, grouping by site |
| `groups` | Creates groups by conditional expressions | Hosts matching conditional logic |
| Cache | Reduces API calls and latency | Bounded TTL, appropriate cache backend |

Option names **are not identical across plugins**. For instance, the EC2 plugin supports `keyed_groups` and `filters`, while the NetBox plugin also has `group_by` and `query_filters`. Therefore, always consult the documentation for the installed collection and version.

### Distinguishing Host Name from Connection Address

Consider an EC2 instance with:

- Instance ID: `i-0123456789abcdef0`.
- Private IP: `10.20.3.15`.
- Tag `Name`: `web-prod-01`.

You can use the instance ID as `inventory_hostname` to avoid identifier collisions while setting `ansible_host = 10.20.3.15` so Ansible SSHs to the private IP. Changing the `Name` tag then does not alter the inventory name.

Conversely, choosing the `Name` tag as the hostname can be more readable, but an edited or non-unique tag will cause hard-to-spot issues. Before deploying, establish a **stable naming convention** for your data source.

## 3. Preparing the Control Environment

Illustrative project layout:

```text
ansible-project/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── cloud.aws_ec2.yml
│   │   └── group_vars/
│   │       ├── all.yml
│   │       └── role_web.yml
│   └── prod/
│       └── netbox.yml
└── playbooks/
    └── inspect.yml
```

The AWS and NetBox examples here are **two separate illustrative sources**. The `staging` and `prod` directory names simply show how to separate scopes; replace them with your organization's actual accounts, regions, sites, and access controls.

An inventory plugin may belong to a collection **not bundled in `ansible-core`**. Declare dependencies, for example in `collections/requirements.yml`:

```yaml
---
collections:
  - name: amazon.aws
  - name: netbox.netbox
```

Install collections using Ansible's tooling:

```bash
ansible-galaxy collection install -r collections/requirements.yml
ansible-galaxy collection list
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t inventory netbox.netbox.nb_inventory
```

For reproducible projects, **pin or constrain versions** of collections and `ansible-core` to match the Python/SDK versions on the control node. In real deployments, also verify the Python libraries required by each plugin. The EC2 plugin relies on AWS SDK libraries such as `boto3` and `botocore`; installing the collection does not mean all Python dependencies are present.

Example project configuration in `ansible.cfg`:

```ini
[defaults]
inventory = ./inventories/staging/cloud.aws_ec2.yml
host_key_checking = True
forks = 10
```

That setting makes the staging AWS inventory the default **only when Ansible actually loads that `ansible.cfg` file**. Verify with `ansible --version`, and prefer passing `-i` explicitly when working with production. Never put cloud access keys or tokens inside an `ansible.cfg` committed to Git.

## 4. Example 1: Inventory Source from Amazon EC2

The **`amazon.aws.aws_ec2`** plugin uses the AWS API to find EC2 instances by region, state, tags, and other filter criteria. This is a classic example because cloud machine counts and IP addresses fluctuate.

### 4.1. Granting Read-Only Permissions for the Inventory Source

The machine running Ansible or the CI runner needs an **AWS identity** with permission to read metadata of the relevant resources. Typically this uses an IAM role (in supported environments), an AWS profile, or short-lived credentials supplied by the CI platform. A minimal policy must be based on the APIs actually used by the plugin, regions, and configuration; usually it requires EC2 read actions such as `DescribeInstances` and potentially other metadata describe APIs.

Prefer read permissions following the **principle of least privilege** and short-lived credentials. Do not put `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or session tokens into inventory files or source repositories. On a personal workstation, you can select a preconfigured profile:

```bash
export AWS_PROFILE=ansible-staging
```

This variable selects an **existing profile**; it does not grant permissions by itself. On CI, platform-issued identities—such as roles or federation mechanisms established by the organization—are generally better than storing long-lived keys.

### 4.2. Creating a Properly Named Source File

Place the following content in `inventories/staging/cloud.aws_ec2.yml`:

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

filters:
  instance-state-name: running
  'tag:Environment': staging

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address

keyed_groups:
  - prefix: env
    key: ec2_tags.Environment
  - prefix: role
    key: ec2_tags.Role

strict: false
```

**Filename matters:** the EC2 plugin requires the inventory YAML file to end with `aws_ec2.yml` or `aws_ec2.yaml`, such as `cloud.aws_ec2.yml`. Using an arbitrary name like `cloud.yml` can prevent the plugin from recognizing the source even if the contents include `plugin: amazon.aws.aws_ec2`.

Configuration breakdown:

| Field | Meaning |
| --- | --- |
| `plugin` | Selects the EC2 inventory plugin |
| `regions` | Restricts queries to the specified region |
| `filters.instance-state-name` | Selects only `running` EC2 instances |
| `filters.'tag:Environment'` | Selects only instances tagged `Environment=staging` |
| `hostnames: instance-id` | Uses instance ID as the inventory host name |
| `compose.ansible_host` | Assigns `private_ip_address` to the SSH connection variable |
| `keyed_groups` | Generates groups based on `Environment` and `Role` tags |
| `strict: false` | Allows skipping certain compose/group expressions with missing data instead of failing the entire inventory |

For an EC2 instance tagged `Environment=staging` and `Role=web`, the plugin can generate groups like `env_staging` and `role_web`. These are groups **derived from metadata**, not groups you have to list manually. Any host lacking a `Role` tag may not join the corresponding group.

Choosing the **private IP** assumes the control node can reach the AWS internal network via VPC, VPN, bastion, or another connectivity architecture. If the control node lacks this network path, the inventory may still build successfully, but SSH will fail. Do not blindly switch to public IPs to work around network issues; follow your project's secure connectivity model.

**Version note:** EC2 plugin metadata variable names can change across collection versions. Newer examples use `ec2_tags` for tag data; when inheriting older configurations using `tags`, check the documentation for your exact version and actual output rather than assuming both are always present.

### 4.3. Inspecting Results Without Running a Playbook

```bash
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --graph
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --list
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --host i-0123456789abcdef0
```

The `--host` line uses an illustrative ID; replace it with an actual host from the `--graph` output. These commands call the API to build the inventory without **executing tasks on EC2**. They help verify scope before running `ansible-playbook`.

Sample output:

```text
@all:
  |--@aws_ec2:
  |  |--i-0123456789abcdef0
  |--@env_staging:
  |  |--i-0123456789abcdef0
  |--@role_web:
  |  |--i-0123456789abcdef0
```

Exact group names and contents depend on API data. If `--graph` returns an empty inventory, **do not immediately conclude the cloud has no instances**: the region may be wrong, filters too strict, credentials pointing to the wrong account, or the plugin not loaded.

## 5. Example 2: Inventory Source from NetBox or an Asset Management System

Not every infrastructure runs in the cloud. In a datacenter, network gear, physical servers, VMs, and site/tenant/role information may be tracked in a **CMDB** or a *source of truth* system like **NetBox**.

The **`netbox.netbox.nb_inventory`** plugin queries the NetBox API to generate inventory. Unlike EC2, the inputs are entities managed in NetBox, and inventory accuracy depends on the quality of asset records, device states, primary IPs, and tags entered into the system.

### 5.1. Preparing the API and Access Permissions

Before configuring, confirm:

- A valid HTTPS NetBox endpoint exists, e.g., `https://netbox.example.net`.
- The control node/CI can reach the API and verify its TLS certificate.
- An API token exists with read-only permissions for the queried objects.
- Devices/VMs have appropriate hostnames, roles, sites, and primary IPs to form reachable hosts.
- The `netbox.netbox` collection and any Python dependencies required by your version are installed.

Do not store the token directly in the YAML file. The plugin supports reading the token from the `NETBOX_TOKEN` environment variable; a CI system or secret manager can inject this variable into the Ansible process.

### 5.2. Illustrative Configuration File

Create `inventories/prod/netbox.yml`:

```yaml
---
plugin: netbox.netbox.nb_inventory

api_endpoint: https://netbox.example.net
validate_certs: true

query_filters:
  - tag: ansible-managed

device_query_filters:
  - has_primary_ip: 'true'

group_by:
  - site
  - role

config_context: false
```

In this example, NetBox must have the `ansible-managed` tag applied to assets intended for Ansible management. The URL is a placeholder and must be replaced with your actual endpoint. `query_filters` selects records carrying that tag; `device_query_filters` avoids listing devices without a primary IP; `group_by` generates groups based on site and role stored in NetBox.

Be especially careful with **NetBox filter semantics**: items inside `query_filters` can be combined with **OR** logic (union of results) depending on how the plugin translates them into API queries. Therefore, do not add multiple entries assuming they act as an AND. Verify the actual host list or combine conditions per verified NetBox API behavior.

`validate_certs: true` enforces HTTPS certificate validation. If a certificate is untrusted, install the trusted CA or configure proper trust; avoid fixing errors by disabling TLS verification in production environments.

If NetBox stores multiple object types (devices and VMs), examine the scope of `query_filters`, `device_query_filters`, and `vm_query_filters`; a filter intended for devices does not necessarily apply identically to VMs. When using NetBox as the source of truth, keeping asset records up to date is the responsibility of the asset management workflow.

### 5.3. Inspecting Returned Hosts and Groups

```bash
ansible-inventory -i inventories/prod/netbox.yml --graph
ansible-inventory -i inventories/prod/netbox.yml --list
```

If a machine exists in NetBox but does not appear, check sequentially: whether it has the right tag, whether a primary IP exists, whether a filter excluded it, whether the token has permission to read that object, and whether the plugin version supports the corresponding attribute.

For a specific host:

```bash
ansible-inventory -i inventories/prod/netbox.yml --host web01.example.net
```

Replace `web01.example.net` with **the exact name returned by the plugin**. Do not assume the name in NetBox always equals the DNS address/`ansible_host`. When debugging, verify host identity, connection address, groups, and resulting variables together.

## 6. Filtering Resources, Grouping, and Using Metadata Intentionally

A sound inventory source configuration must clearly define **which machines are managed** and **the conventions playbooks use to select them**.

### Filtering at the Source to Reduce Scope and Query Time

In the cloud, filtering typically uses region, state, and environment tags. In a CMDB, it can use management tags, sites, or roles. Filters should match the scope the operations team is authorized to touch; an overly broad source could accidentally pull another team's or production machines into scope.

**Operational example:** only instances tagged `Environment=staging` and currently running belong to the staging inventory. Even if a new `Role=web` tag is added later, the host remains inside the staging source and is automatically placed into the `role_web` group if `keyed_groups` is configured properly.

### Creating Groups from Metadata by Convention

If the team has a playbook:

```yaml
---
- name: Configure web application
  hosts: role_web
  gather_facts: false
  tasks:
    - name: Display hosts to be managed
      ansible.builtin.debug:
        msg: "Selecting {{ inventory_hostname }}"
```

then the `role_web` group must actually be created by the inventory plugin, and every web host must carry the corresponding metadata. If a tag has inconsistent casing (e.g., `Web` instead of `web`), the generated group may differ or omit hosts. Standardize tags and verify groups with `--graph` before running playbooks.

`gather_facts: false` in the illustration allows the `debug` example to run without gathering facts over target connections; real playbooks still need valid connectivity and permissions when executing tasks.

### Separating Raw Metadata from Ansible Variables You Use

Metadata returned by a cloud or CMDB can have complex structures. Rather than making every playbook depend on the API schema, you can use `compose` to produce stable variables like `ansible_host` or an internal business variable. Because expressions are evaluated while building inventory, some runtime magic variables such as `hostvars` or `groups` are not yet available, so do not reference them as if a playbook had already started running.

## 7. Combining Multiple Inventory Sources

An environment may contain both cloud and on-premises machines. Ansible lets you load **multiple sources** in a single invocation:

```bash
ansible-inventory \
  -i inventories/staging/cloud.aws_ec2.yml \
  -i inventories/prod/netbox.yml \
  --graph
```

This command only illustrates the combination mechanism; **do not mix staging and production in the same real deployment command** unless intentionally designed, because a `hosts: all` playbook could target both sources. In practice, combine sources sharing the same management scope and enforce explicit host limits.

You can also use an inventory directory containing multiple sources. When passing a directory via `-i`, Ansible applies source discovery rules and ignores certain file extensions. Therefore, **do not assume every file in the directory is loaded**; check with `ansible-inventory --graph` and the inventory directories documentation.

### Identifying and Handling Duplicate Host Names

If AWS has a host named `web01` and the CMDB also has `web01`, Ansible may merge the same `inventory_hostname` across sources, mixing variables and making the chosen connection address unpredictable. Establish unique identifier rules or keep sources separated by scope. In AWS, instance IDs collide far less often than display-name tags; in a CMDB, you can use domain-qualified hostnames.

When loading multiple sources, groups can also share names. Before using `hosts: all` or a shared group, verify the exact aggregated host set.

## 8. Inventory Caching and Data Freshness

If every inventory read triggers large API calls, runs can become slow and consume API rate limits. Many inventory plugins support caching, but require configuring an **appropriate cache plugin/backend**. Writing `cache: true` alone does not guarantee persistent caching across runs.

Example cache configuration supported by an inventory plugin:

```yaml
cache: true
cache_plugin: ansible.builtin.jsonfile
cache_connection: ./.ansible-cache/inventory
cache_timeout: 300
```

This is an **illustrative configuration snippet** placed inside a plugin source file that supports those keys, not a standalone inventory. The cache path must exist and be writable on the control node; depending on the backend, the path may have different semantics. Check `ansible-doc -t inventory <plugin_name>` and the cache plugin documentation. Cache data must be protected because it can contain internal metadata.

| Priority | Suggested setup | Trade-off |
| --- | --- | --- |
| Immediate change detection | Cache disabled or very short TTL | More API calls, more exposed to rate limits |
| Repeated consecutive CI runs | Moderate TTL, suitable shared backend | May still see recently deleted hosts or miss new ones |
| Multi-account/multi-region environment | Separate cache per source and scope | Additional operational overhead and path misconfiguration risk |
| Production changes requiring accuracy | Re-verify inventory immediately before deployment | Time spent querying and reconciling with the source |

**Caching does not mean the inventory is always accurate.** It stores results from a point in time. If autoscaling changes host counts within the TTL, runtime results may differ from current infrastructure; a failing API can also prevent cache refresh from completing.

Dynamic inventory also **does not continuously watch for new hosts while a playbook is running** by default. Once a run has built inventory and started executing, newly created machines are not automatically added to the current play's host set.

## 9. Safety Verification Before Running a Playbook

A verification workflow ordered by increasing risk:

1. **Verify collections and plugins:** `ansible-galaxy collection list`, `ansible-doc -t inventory ...`; verify SDKs and API permissions.
2. **Verify active configuration:** `ansible --version`, `ansible-config dump --only-changed`, `-i` paths, and environment variables.
3. **Query inventory without running tasks:** `ansible-inventory -i <source> --graph`.
4. **Inspect host set and key attributes:** `--list` and `--host <host_name>`; avoid storing sensitive output in public logs.
5. **Preview playbook scope:** `ansible-playbook -i <source> playbooks/site.yml --list-hosts`.
6. **Test connectivity once scope is confirmed:** use an ad-hoc command or test playbook on a small group in an authorized environment.
7. **Preview changes** with `--check --diff` for supported modules; only then proceed with the real run according to deployment procedures.

Example that only **lists hosts**, making no changes on target machines:

```bash
ansible-inventory -i inventories/staging/cloud.aws_ec2.yml --graph
ansible-playbook \
  -i inventories/staging/cloud.aws_ec2.yml \
  playbooks/inspect.yml \
  --list-hosts
```

If a command shows an unusually large number of hosts, stop at the source verification step: re-read filters, cloud accounts, regions, and groups. Before touching production, confirm against an independent criterion (such as owner tag or an approved asset list) if strict governance applies.

### When Should You Use `--limit`?

`--limit` narrows the selected hosts **after the inventory has already been built**. It is useful for test runs or phased rollouts:

```bash
ansible-playbook \
  -i inventories/staging/cloud.aws_ec2.yml \
  playbooks/inspect.yml \
  --limit role_web \
  --check --diff
```

`--limit` reduces blast radius, but **does not replace source-level filtering**. If the inventory configuration is querying unexpected accounts, fix the query scope first to prevent metadata leakage or accidental host inclusion.

### Securing Inventory Information

- Create an IAM role or API token with sufficient read-only permissions; inject credentials via the runtime environment, role identity, or secret manager.
- Avoid printing `ansible-inventory --list` in pipelines with public logs: metadata can expose IPs, hostnames, internal tags, or other sensitive details.
- Keep `validate_certs: true` on HTTPS calls to CMDBs; protect network paths from the control node to both the API source and target machines.
- Never put secret keys into inventory files stored in Git. **Ansible Vault** is suitable for encrypting secret data stored in files, but it does not replace IAM/token management and does not automatically redact secrets in output.
- Pin collection versions and evaluate hostvars structure changes when upgrading. Inventory data directly determines which hosts are targeted.

## 10. Common Errors and How to Handle Them

| Symptom | Cause to investigate | Resolution |
| --- | --- | --- |
| Unable to load `amazon.aws.aws_ec2` | Missing collection/SDK or incompatible versions | Check `ansible-doc`, Python environment, and collection list |
| EC2 file is ignored | Filename does not end with `aws_ec2.yml` or `aws_ec2.yaml` | Rename per plugin rules and re-run `--graph` |
| API returns 401/403 | Token/IAM identity lacks permissions, expired, or wrong account | Verify active identity and required **read** API permissions |
| Inventory has no hosts | Wrong region/scope, overly strict filters, objects lack tags | Compare against raw API results and check each filter condition |
| `--graph` works but SSH fails | Unroutable IP, wrong account/key, blocked by security group/firewall | Check `ansible_host`, network, and machine access permissions |
| Hosts join the wrong group | Inconsistent tags/roles/sites or renamed fields | Check `--host`; standardize metadata and plugin version |
| Deleted hosts still appear | Stale cache data or API/CMDB not yet updated | Check TTL, refresh source, and fix the source of truth |
| Cloud and CMDB hosts merged | Duplicate `inventory_hostname` across multiple sources | Design unique names and narrow combined scope |
| NetBox reports TLS error | Untrusted CA or wrong endpoint | Verify certificates and install valid CA; do not disable verification arbitrarily |
| Deployment touches unexpected hosts | Overly broad source filters, wrong `--limit`, or `hosts: all` | Check `--graph`, `--list-hosts`, and `-i` sources before running |
| Slow inventory query | Too many regions/objects, repeated API calls, or rate limits | Filter early, reduce scope, consider caching with an appropriate TTL |

When troubleshooting, clearly separate **four layers**: *plugin discovery and YAML parsing → authentication/API calls → host/group/vars generation → target connection and task execution*. Expanding IAM permissions will not fix a wrong filename; conversely, changing SSH settings will not resolve an API 403 error.

## 11. Practice and Self-Check Questions

### Lab Exercise in an Authorized Environment

1. Pick a source you have read access to: a test AWS account or a NetBox sandbox. Confirm a few machines/assets have clear metadata tags.
2. Install the collection matching your Ansible version. Inspect the plugin via `ansible-doc -t inventory`.
3. Create a `*.aws_ec2.yml` or `netbox.yml` file in your project following the examples, adjusting region/tags/API endpoint to match reality. Supply credentials securely without writing them into the file.
4. Run `ansible-inventory -i <source_file> --graph`; record host and group counts. Inspect one host with `--host` to verify its connection address.
5. Change a tag or role value **in the test environment**, refresh inventory, and see whether the group updates. If caching is enabled, note the effect of TTL.
6. Add a filter to narrow the asset set; verify the inventory only retains hosts within scope.
7. Write a playbook targeting `hosts: <dynamic_group>` with a `debug` task, and inspect the host list with `--list-hosts` before considering a real run.

### Self-Check Questions

**1. Why is dynamic inventory well suited for autoscaling environments?**  
Because the host list is queried from an up-to-date source instead of manually editing static files whenever machines are created or deleted.

**2. What naming rule must an EC2 plugin configuration file follow?**  
It must end in `aws_ec2.yml` or `aws_ec2.yaml`, such as `cloud.aws_ec2.yml`.

**3. Why separate `inventory_hostname` from `ansible_host`?**  
The inventory name can be a stable ID, while `ansible_host` is the actual IP/DNS used to connect, which may change with networking.

**4. NetBox API returns assets, but Ansible cannot SSH; is the inventory necessarily wrong?**  
Not necessarily. The inventory may be reading accurately while network routing, authentication, or connection plugin settings are invalid.

**5. Does setting `cache: true` alone ensure hosts are always up to date?**  
No. You need an appropriate backend, an understanding of TTL, and awareness that cached data can be older than the API.

**6. Does `--limit role_web` stop the plugin from querying other cloud accounts?**  
No. `--limit` narrows execution hosts, whereas the inventory plugin's account/region/filters determine API query scope.

**7. What happens if API access is lost at runtime?**  
Inventory generation or refresh may fail or return incomplete data depending on the plugin/cache. You must inspect errors rather than assuming an empty result means no machines exist to manage.

The core skill is **turning external resource data into a scoped host set with meaningful groups and accurate connection variables**, then carefully verifying the host set before running playbooks. A well-configured dynamic inventory keeps Ansible synchronized with changing infrastructure while preserving reproducibility, secret management, and consistent multi-host operations.

## Official References

- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — amazon.aws.aws_ec2 inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — AWS EC2 dynamic inventory guide](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/docsite/aws_ec2_guide.html)
- [Ansible — netbox.netbox.nb_inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/netbox/netbox/nb_inventory_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
