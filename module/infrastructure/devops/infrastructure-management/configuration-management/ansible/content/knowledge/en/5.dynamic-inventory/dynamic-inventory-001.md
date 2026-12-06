# Distinguishing Inventory Plugins from Inventory Scripts in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain why **dynamic inventory** is needed when hosts, IP addresses, and host groups change over time.
- Distinguish how Ansible retrieves data from an **inventory plugin** versus an **inventory script**, in terms of configuration interface, operation, and maintainability.
- Recognize the JSON format that an inventory script must return, including host groups, `_meta.hostvars`, `--list`, and `--host`.
- Read an inventory plugin configuration for a cloud provider and know how to verify actual hosts before running a playbook.
- Choose the appropriate approach for cloud providers, internal CMDBs/APIs, and legacy systems; handle permissions, caching, errors, and deployment scope limits.

## 1. Why Does Static Inventory Become Inconvenient in DevOps?

Suppose a DevOps team operates an application with multiple web and worker servers. Initially, a simple static inventory is sufficient:

```ini
[web]
web01 ansible_host=10.20.1.11
web02 ansible_host=10.20.1.12

[worker]
worker01 ansible_host=10.20.2.11
```

However, when using autoscaling or provisioning servers via pipelines, this list is no longer stable. A server is deleted, a new server is created with a new IP, a server changes its tag from `staging` to `production`, or a service group scales out during peak hours. If every change requires editing the inventory in Git, update lag can cause three types of errors:

1. **Missed hosts:** the playbook only runs on servers still present in the outdated inventory.
2. **Targeting the wrong host:** an old address may have been reassigned to another resource, or environment metadata may be wrong.
3. **Difficult data lineage:** the server list in Ansible does not match the cloud provider, CMDB, or provisioning platform.

**Dynamic inventory** enables Ansible to build the list of hosts, groups, and variables from a mutable data source, such as a cloud API, a CMDB system, or a resource management service. That data source acts as the **source of truth** for the selected information being synchronized.

```mermaid
flowchart LR
    A["Cloud API / CMDB / management system"] --> B["Dynamic inventory source"]
    B --> C["Hosts, groups, and host variables"]
    C --> D["Ansible playbook"]
    D --> E["Managed nodes via SSH/WinRM/appropriate connection"]
```

Dynamic inventory **does not automatically run a playbook** when a new server appears. It only provides the host list at the moment Ansible loads the inventory, which may be affected by caching. Applying configuration still requires a run triggered by an operator, CI/CD, or an orchestration system.

## 2. What Are Inventory Plugins and Inventory Scripts?

Ansible supports two common ways to retrieve inventory from an external source.

### 2.1. Inventory Plugin

An **inventory plugin** is a component integrated into Ansible's inventory loading mechanism. A plugin may be provided in `ansible-core` or in a **collection**, such as a plugin for a cloud provider. Depending on the plugin, the user declares the data source, regions to query, filters, host naming rules, grouping rules, and caching mechanism in a **YAML configuration file**.

For example, the `amazon.aws.aws_ec2` plugin retrieves EC2 metadata through the AWS API; the `ansible.builtin.constructed` plugin creates additional groups/variables from hosts already present in the inventory. Not every plugin calls an external API itself: some plugins read local files or transform inventory data loaded earlier.

When a plugin configuration is recognized by Ansible, the steps of loading data, creating hosts/groups, and providing host variables happen inside Ansible's inventory subsystem. Connecting to the actual API and the supported options depend on the **specific plugin and collection version**, so you need to check the documentation for the installed version.

### 2.2. Inventory Script

An **inventory script** is an external program invoked by Ansible to retrieve inventory data. The script can be written in Python, Bash, or another language with an appropriate runtime on the **control node**. Following the traditional inventory script interface, the program must support:

- `--list`: outputs JSON describing groups, hosts, and optionally host variables.
- `--host <hostname>`: outputs JSON of a single host's variables when Ansible needs to query it individually.

Typically, a script should return complete per-host variables inside `_meta.hostvars` in the `--list` output. In that case, Ansible does not need to call `--host` again for each server, reducing the number of script/API invocations. The script should still accept `--host` for compatibility with the traditional interface.

An inventory script is especially useful when a team already has an internal tool that outputs a server list, or when the source system is highly specialized and lacks a suitable inventory plugin. In return, the development team is responsible for writing and maintaining API calls, JSON mapping, error checking, and caching if needed.

## 3. Direct Comparison Table

| Criterion | Inventory plugin | Inventory script |
| --- | --- | --- |
| How Ansible integrates | Loaded by the inventory plugin subsystem | Ansible executes an external program |
| Typical input | YAML configuration file with a `plugin:` field and options | Path to an executable script, `--list`/`--host` arguments |
| Output | Plugin adds hosts, groups, and variables to Ansible's inventory | Script prints valid JSON to `stdout` |
| Distribution unit | `ansible-core` or a namespaced collection | Repository, package, or binary maintained by the team |
| Configuration declaration and readability | Usually centralized in YAML following the plugin schema | Depends on how the script author designs arguments and configuration |
| API handling and authentication | Leverages features already supported by the plugin | Self-implemented or uses the source system's library |
| Caching | Some plugins integrate Ansible's cache mechanism | Script must implement its own design if caching is desired |
| Testing and maintenance | Requires managing collection/plugin versions and dependencies | Requires managing code, runtime, dependencies, and the script's JSON contract |
| Extensibility | Write a custom plugin when deep integration is needed | Writing a script is faster for some simple internal use cases |

**There is no rule that plugins are always faster or scripts are always obsolete.** Performance depends on host count, APIs, filters, caching, implementation, and code quality. When a well-maintained plugin already exists for your data source, the plugin usually reduces the amount of custom logic to maintain. When an internal API is specialized and only a small list is needed, a script can be a reasonable solution.

## 4. Inventory Plugin Example: Fetching EC2 Instances via AWS API

Suppose the DevOps team runs web servers on AWS EC2 and only wants to manage **running** instances tagged with `Environment=production`. We can use the inventory plugin from the `amazon.aws` collection.

### 4.1. Prerequisites

On the control node, you need:

- Compatible versions of `ansible-core` and the `amazon.aws` collection.
- The Python SDK libraries required by the plugin version, typically `boto3` and `botocore`, in the Python environment running Ansible.
- Valid AWS authentication with permission to **read EC2 metadata** in the target region; this can be an IAM role on the runner or another supported credential method.
- Network reachability from the control node to the AWS API and from the runner to the management addresses of the target instances.

Example collection installation commands:

```bash
ansible-galaxy collection install amazon.aws
ansible-galaxy collection list amazon.aws
```

In real projects, you should declare and pin **tested collection versions** in `requirements.yml` rather than letting everyone install the latest version independently. You can create a dedicated Python environment for deployment tooling to manage Ansible and AWS SDK dependencies. The commands in this lesson are illustrative; do not query AWS without the corresponding account, permissions, and network configuration.

### 4.2. Plugin Configuration File

Create the file `inventories/production.aws_ec2.yml`:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  "tag:Environment": production
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
keyed_groups:
  - key: tags.Environment
    prefix: env
  - key: tags.Role
    prefix: role
```

Explanation of each part:

1. `plugin: amazon.aws.aws_ec2` identifies the plugin by its **Fully Qualified Collection Name (FQCN)**.
2. `regions` restricts the AWS regions to query; each additional region can increase API cost and latency.
3. `filters` selects only instances in the `running` state with tag `Environment` equal to `production`.
4. `hostnames: [instance-id]` uses the instance ID as the logical name in inventory, avoiding full reliance on the `Name` tag, which may have duplicates.
5. `compose.ansible_host` maps the connection address to `private_ip_address`. The control node must have network routing to those private addresses, such as a runner inside the VPC or an appropriate VPN connection.
6. `keyed_groups` creates dynamic groups from tag values. If instances have `Role=web`, the resulting group can be named `role_web`; the tag `Environment=production` can create `env_production`.

The filename **must match the plugin's recognition rules**. For `amazon.aws.aws_ec2`, the YAML configuration file must have the suffix `aws_ec2.yml` or `aws_ec2.yaml`; `production.aws_ec2.yml` satisfies this rule. Simply renaming it to `hosts.yml` may prevent Ansible from recognizing the file as an AWS EC2 plugin configuration. Other plugins may use different recognition rules.

The example above assumes instances have private IPs and consistently managed tags. If the infrastructure only allows connections through a bastion, VPN, or SSM, you must design the corresponding transport/access path; dynamic inventory **does not automatically solve** connectivity to target hosts.

### 4.3. Inspecting Inventory Before Running a Playbook

Run from the project directory:

```bash
# View groups and hosts generated by the plugin
ansible-inventory -i inventories/production.aws_ec2.yml --graph

# View full inventory data when inspecting variables
ansible-inventory -i inventories/production.aws_ec2.yml --list

# Check the host group that the playbook intends to target
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --list-hosts
```

The `ansible-inventory` command only **loads and displays the inventory**; it does not configure target hosts. Depending on the plugin, this still makes API queries to the cloud source and may be subject to quotas/rate limits. The `--list` output may contain IPs, hostnames, metadata, or sensitive variables; do not automatically dump the entire JSON into public logs.

Example playbook consuming a tag-generated group:

```yaml
---
- name: Configure production web servers
  hosts: role_web
  become: true
  roles:
    - nginx_web
```

The playbook above can only run when the actual inventory produces the `role_web` group and the `nginx_web` role already exists in the project or collection. Always **verify with `--graph` and `--list-hosts`**, because group names depend on tag data, characters, and plugin settings. Also note that instances only appear in the inventory when they satisfy the `Environment=production` filter; do not assume that the `role_web` group from this source contains servers from every environment.

## 5. Inventory Script Example: Fetching Hosts from an Internal CMDB

Suppose an organization has an internal CMDB API `GET /api/v1/ansible-hosts`. The API returns JSON like this:

```json
{
  "hosts": [
    {
      "name": "web-prod-01",
      "address": "10.30.1.10",
      "environment": "production",
      "role": "web"
    },
    {
      "name": "worker-dev-01",
      "address": "10.40.1.21",
      "environment": "dev",
      "role": "worker"
    }
  ]
}
```

This is a **hypothetical API contract for this lesson**, not a standard Ansible API. In a real system, you must align with the CMDB owning team on authentication, response structure, host states, host selection criteria, and what data is permitted to be exposed in the inventory.

### 5.1. Script to Fetch Host List and Return JSON

Create the file `inventories/cmdb_inventory.py`:

```python
#!/usr/bin/env python3
"""Inventory script: load hosts from CMDB and output JSON for Ansible."""

import json
import os
import sys
from urllib.request import Request, urlopen


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def main():
    # When --list already provides full _meta.hostvars, Ansible does not need
    # to call --host for each machine; still support --host for compatibility.
    if len(sys.argv) == 3 and sys.argv[1] == "--host":
        print("{}")
        return

    if len(sys.argv) != 2 or sys.argv[1] != "--list":
        fail("Usage: cmdb_inventory.py --list | --host HOST")

    url = os.environ.get("CMDB_INVENTORY_URL", "")
    token = os.environ.get("CMDB_INVENTORY_TOKEN", "")
    if not url.startswith("https://") or not token:
        fail("Missing CMDB_INVENTORY_URL (HTTPS) or CMDB_INVENTORY_TOKEN")

    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except Exception:
        # Do not print URL/token or full error responses to logs.
        fail("Unable to query or parse CMDB data")

    if not isinstance(payload, dict) or not isinstance(payload.get("hosts"), list):
        fail("CMDB returned invalid format: expected hosts[] object")

    inventory = {"_meta": {"hostvars": {}}}
    for host in payload["hosts"]:
        if not isinstance(host, dict):
            fail("Invalid host record")

        try:
            name = host["name"]
            address = host["address"]
            environment = host["environment"]
            role = host["role"]
        except KeyError:
            fail("Host record missing name/address/environment/role")

        if not all(isinstance(value, str) and value for value in
                   (name, address, environment, role)):
            fail("Host record contains invalid values")

        if name in inventory["_meta"]["hostvars"]:
            fail("CMDB contains duplicate host names")

        inventory["_meta"]["hostvars"][name] = {
            "ansible_host": address,
            "deployment_environment": environment,
            "service_role": role,
        }
        for group_name in (f"env_{environment}", f"role_{role}"):
            inventory.setdefault(group_name, {"hosts": []})["hosts"].append(name)

    print(json.dumps(inventory, ensure_ascii=False))


if __name__ == "__main__":
    main()
```

The script above is written to **explain the inventory script interface**. It uses the control node's Python standard library, reads URL/token from environment variables, sets a timeout, and writes errors to `stderr`. For a real environment, you need to strengthen input validation, normalize host/group names, handle pagination, add bounded retries, TLS/CA verification, schema validation, and API monitoring.

Returning `{}` on `--host` is only valid in this example because `--list` provides **all variables for every host** in `_meta.hostvars`. If a script omits this section, `--host <hostname>` must return the variables for the requested host itself; never assume `{}` is always a complete response.

### 5.2. JSON Format Received by Ansible

If the CMDB returns the two records above, the `--list` output will be equivalent to:

```json
{
  "_meta": {
    "hostvars": {
      "web-prod-01": {
        "ansible_host": "10.30.1.10",
        "deployment_environment": "production",
        "service_role": "web"
      },
      "worker-dev-01": {
        "ansible_host": "10.40.1.21",
        "deployment_environment": "dev",
        "service_role": "worker"
      }
    }
  },
  "env_production": {"hosts": ["web-prod-01"]},
  "role_web": {"hosts": ["web-prod-01"]},
  "env_dev": {"hosts": ["worker-dev-01"]},
  "role_worker": {"hosts": ["worker-dev-01"]}
}
```

Structure meaning:

- **Group keys** such as `role_web` or `env_production` are inventory group names; the `hosts` field lists hosts belonging to the group.
- **`_meta.hostvars`** is a map of variables keyed by host name, including the connection address `ansible_host` and metadata for use in playbooks.
- **`all`** is a special group built by Ansible for the inventory, so the example script does not need to list it explicitly.
- Group and host names must be stable, non-duplicate, and never derived directly from unvalidated data. API data must be validated before turning it into group names or values used for deployment.

### 5.3. Granting Execute Permissions and Testing the Script

On a Linux/Unix control node, grant execute permissions and configure CMDB access credentials using the runtime environment's secret mechanism:

```bash
# Make the script file executable; requires a shebang on the first line
chmod 700 inventories/cmdb_inventory.py

# Assume CMDB_INVENTORY_URL and CMDB_INVENTORY_TOKEN
# have been injected into the environment by CI or a secret manager.

# Test the script interface directly
./inventories/cmdb_inventory.py --list
./inventories/cmdb_inventory.py --host web-prod-01

# Use the script as an Ansible inventory source
ansible-inventory -i inventories/cmdb_inventory.py --graph
ansible-playbook -i inventories/cmdb_inventory.py \
  playbooks/site.yml --list-hosts
```

In this example, the script must be runnable on the **control node**, and `stdout` must contain only inventory JSON; if you use `print` to log messages to `stdout`, Ansible will fail to parse the JSON. Write logs or diagnostics to `stderr`, and never print tokens there. `--list` and `--graph` may pull data from the CMDB multiple times if there is no cache, so pay attention to quotas and latency.

Do not store `CMDB_INVENTORY_TOKEN` in source code, inventory files, shell history, or public CI logs. If passing the token via an environment variable, ensure narrow access scope and appropriate token lifetime; using a secret manager helps support this.

## 6. How Does Ansible Invoke Both Mechanisms?

```mermaid
flowchart TD
    A["ansible-inventory / ansible-playbook -i <source>"] --> B{"Inventory source"}
    B -->|"YAML with plugin:"| C["Inventory plugin"]
    B -->|"Executable script"| D["External inventory script"]
    C --> E["Plugin queries source and adds hosts/groups/vars"]
    D --> F["Ansible runs --list, reads JSON stdout"]
    E --> G["Inventory normalized by Ansible"]
    F --> G
    G --> H["Playbook selects hosts and runs tasks"]
```

Each inventory source sits at a specific stage in the **inventory loading** process. A playbook using the `role_web` group does not need to know whether that group comes from a static INI file, the AWS EC2 plugin, or a CMDB script, as long as the group and variables are created by the time Ansible runs.

However, different data sources **do not automatically share the same semantics**: the AWS EC2 plugin might generate host names from instance IDs, while the CMDB script might use `web-prod-01`. The same `hosts: role_web` playbook still needs to be verified against each environment's data to avoid targeting the wrong servers.

## 7. When to Choose a Plugin vs. When to Choose a Script

| Scenario | Suitable starting choice | What to verify |
| --- | --- | --- |
| VMs on AWS EC2, Azure, or GCP with maintained plugins | Inventory plugin from the appropriate collection | Credentials, API permissions, tags, SDKs, versions, and group names |
| Internal CMDB with a custom REST API, few fields, and no suitable plugin | Inventory script or custom-developed plugin | API contract, JSON schema, timeouts, caching, monitoring |
| Same API source used long-term by many teams, needing standardized config and testing | Consider writing an internal inventory plugin | Plugin authoring cost, documentation, maintenance, and collection distribution |
| Legacy inventory script already running stably | Continue using the script while evaluating migration | Runtime version, permissions, security, completeness of `_meta.hostvars` |
| Need to add groups from existing variables of another inventory | `constructed` plugin | Source loading order and group/variable expressions |

In many projects, a **plugin is the first choice when a reliable integration already exists**, because you can reuse filters, dynamic grouping, authentication, and caching provided by the collection. A script is suitable when the data source is specialized, the integration is small, and the team accepts responsibility for operating custom code.

The choice depends on practical needs; **inventory plugins do not replace inventory scripts by a mandatory rule**. Both can be maintained during a transition period or combined with multiple `-i` sources, though when the same host appears in multiple sources, variable semantics and naming conflicts must be managed clearly.

## 8. Benefits, Limitations, and Risks of Dynamic Inventory

### 8.1. Data Freshness and Caching

With dynamic inventory, a host only appears according to the source data at query time or cached data. If caching is used, the inventory may **lag behind** the cloud/CMDB state; if caching is not used, every run may trigger multiple API requests, increasing startup time and hitting rate limits.

Some inventory plugins support cache and timeout options; you must check the exact plugin version to learn how to enable it, where it is stored, its validity duration, and its refresh mechanism. **Inventory cache** is different from **fact cache**: inventory cache stores the host/variable list provided by the inventory source, whereas fact cache stores data gathered from machines when running the `setup` module or fact-gathering modules.

With a script, if you implement caching yourself, you must clearly define the TTL, how to invalidate cache for emergency deployments, access permissions, and metadata exposure risks. Never treat a `--list-hosts` run from several minutes earlier as guaranteed proof that the real run will select the same set of hosts when infrastructure is changing continuously.

### 8.2. Access Permissions for the API Source

Credentials used to **read inventory information** must have the minimum necessary permissions. For example, reading EC2 metadata does not require permissions to create or delete instances. Credentials are stored and provided on the control node or runner; they do not need to be pushed to managed nodes just to load inventory.

After retrieving the host list, Ansible still needs **target host connection credentials** (SSH/WinRM or an appropriate transport) and may require privilege escalation to run tasks. These two permission sets are independent: being able to fetch a host list from a cloud API does not mean SSH connections to those hosts will succeed.

### 8.3. Accurate Filtering Matters More Than a Large List

Instead of querying an entire cloud account and using complex playbook conditionals to filter, narrow the scope directly at the source when supported by the plugin/API—for example by region, `running` state, account, and environment tag. However, you must verify tagging conventions and avoid assuming metadata from another source is always accurate. A mis-tagged instance could slip into an unintended deployment group.

When multiple accounts, organizations, regions, or namespaces exist, define clear boundaries for each inventory source; enforce naming conventions to prevent duplicate hosts or cross-environment mixing.

### 8.4. Predictability in CI/CD

In deployment pipelines, record the inventory load timestamp, source, collection/script version, configuration commit, filters, and selected host count. During post-incident review, this information helps determine **why a host was or was not included in a deployment**.

All collected data must be reviewed for access permissions: a full inventory JSON file can contain internal hostnames, IPs, and sensitive variables. Keep logs controlled instead of storing sprawling copies of the inventory.

## 9. Safety Checks Before Running Against Many Hosts

A minimal workflow with dynamic inventory should include:

```bash
# 1. Inspect actual groups/hosts from the inventory source
ansible-inventory -i inventories/production.aws_ec2.yml --graph

# 2. Inspect the host set the playbook intends to run against
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --list-hosts

# 3. Check playbook syntax
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --syntax-check

# 4. Preview changes on the confirmed host group
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --check --diff

# 5. Once approved, optionally limit the initial batch to a single host
ansible-playbook -i inventories/production.aws_ec2.yml \
  playbooks/site.yml --limit i-0123456789abcdef0
```

The final instance ID is only an example; you must take the **exact host name actually generated by the plugin** from `--graph`/`--list-hosts`. If the plugin uses instance IDs as host names, `--limit` with another hostname or IP may fail to select the host. Verify the selected host count before every real run, especially when dynamic sources or caching can change the host set between commands.

`--check` simulates changes on modules that support it; `--diff` shows differences when supported by the module. They do not guarantee that all operations or runtime errors have been caught. For production, deploy in small batches, monitor results, and have a rollback plan. If you need strictly reproducible results, manage a **controlled inventory snapshot** per your system's workflow rather than relying on repeated API queries always returning the same set of machines.

## 10. Common Issues

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| Plugin YAML file is treated as static YAML inventory or fails to load | Filename lacks the suffix required by the plugin, missing collection, wrong `plugin:` | Check FQCN, filename, installed collections, and `ansible-inventory -i ... -vvv` |
| Plugin reports missing dependency error | Missing `boto3`, `botocore`, or another library in the control node's Python | Identify the Python environment running Ansible and install the right dependencies and supported versions |
| Plugin calls cloud API but returns 0 hosts | Wrong region, filter, tag, API permissions, account, or instance state | Inspect filter conditions and actual metadata using authorized tools |
| Hosts appear in `--graph` but playbook fails to connect | Wrong `ansible_host`, unreachable private IP, SSH key, bastion, or firewall | Check routing, network, connection variables, and target access permissions |
| Script fails with invalid JSON error | Script prints logs to `stdout`, returns malformed JSON, or outputs an HTML error from the API | Run `--list` directly; print only JSON to stdout, and errors to stderr |
| Script runs directly but Ansible cannot execute it | Missing shebang, missing executable permission, or missing runtime on the control node | Check file permissions, `#!` line, interpreter, and `-i` invocation |
| `--host` is called too many times | Script omits or does not fully populate `_meta.hostvars` | Return complete hostvars in `--list` to avoid per-host queries |
| Group `role_web` does not exist | Missing Role tag/field or unexpected naming convention | Use `--graph` and inspect source data; avoid hardcoding unverified names |
| Inventory differs between two runs | Autoscaling, tag changes, cache TTL, or delayed API responses | Record snapshots, verify filters, caching, and per-batch host counts |
| Script is slow or fails intermittently | API timeouts, pagination, rate limits, DNS/proxy errors | Add timeouts, bounded retries, pagination, and appropriate caching; report clear errors |

## 11. Practice Exercises

**Exercise 1 — Choosing an approach:** A company has 300 VMs created and deleted automatically on AWS. Would you start with an inventory plugin or write a custom inventory script? State your reasons, authentication details, tags, and how to verify the groups to apply.

**Exercise 2 — Reading JSON:** In `--list` output, `_meta.hostvars` contains connection addresses for all hosts. Does Ansible need to call `--host` for each machine? What happens if the script prints a log line `Loading inventory...` before the JSON?

**Exercise 3 — Avoiding environment mix-ups:** The plugin currently returns instances from both `dev` and `production` into the `role_web` group. How would you change the filters or grouping so a production playbook cannot accidentally select dev machines?

**Exercise 4 — Unstable CMDB API:** The CMDB occasionally returns HTTP 503 and holds over 10,000 hosts paginated in batches of 500 records. Identify what components are missing from the example script for production use and how to avoid treating an empty inventory as success.

**Exercise 5 — Cache scenario:** An instance was just replaced, but the inventory cache has not expired yet. What could happen when running `--limit` with the old host name? How can you reduce the risk of using stale data?

**Reference answers:** (1) Prefer the maintained AWS plugin, least-privilege read-only API permissions, tag filtering, and `--graph`/`--list-hosts`. (2) With complete `_meta.hostvars`, per-host `--host` queries are unnecessary; logging to stdout breaks JSON parsing. (3) Filter at the plugin level using the `Environment` tag, separate inventories or groups by environment, and verify host counts. (4) Needs pagination, timeouts, bounded retries, explicit error handling, schema validation, caching/monitoring, and a non-zero exit code on invalid data. (5) Cache may retain the old host; use a TTL/refresh strategy and verify snapshots and host lists before deployment.

## Summary

Dynamic inventory bridges **a changing resource management source** and Ansible configuration management playbooks. An **inventory plugin** integrates into Ansible's inventory mechanism and typically takes YAML configuration matching the plugin's schema, making it ideal when a collection supports the cloud or platform you manage. An **inventory script** is an external program returning JSON via the `--list`/`--host` interface, useful when data comes from internal systems or custom integrations. Whichever approach you choose, verify hosts/groups/variables, API permissions, deployment scope, and caching effects before running playbooks to keep DevOps automation consistent, verifiable, and easy to operate.
