# Synthesizing Connection Variables from Discovered Host Data in Ansible

## 1. From a Discovered Machine List to a Usable Inventory

When infrastructure changes continuously, writing individual IP addresses into a static inventory quickly becomes inaccurate: virtual machines are created or deleted, IPs change, hosts move between environments, and operational groups scale out. **Dynamic inventory** lets Ansible pull the host list from a source such as a cloud API, server management platform, CMDB, or deployment system.

However, merely knowing "which machines exist" is not enough for Ansible to connect properly. Each discovered host also needs its **connection information synthesized** into appropriate inventory variables. For example, an API returns a machine ID, internal IP, operating system, state, environment label, and access policy; Ansible needs a stable host name, a reachable address, and the corresponding login method.

Typical processing flow:

~~~mermaid
flowchart TD
    DISCOVERY["API / Cloud / CMDB<br/>Discovered host information"]
    FILTER["Filter: scope, state, management label"]
    ID["Determine unique host name<br/>inventory_hostname"]
    MAP["Normalize connection info<br/>ansible_host, ansible_user, ansible_port..."]
    GROUP["Build groups from attributes<br/>env_prod, env_stage, os_linux..."]
    INVENTORY["Synthesized inventory<br/>groups + hostvars"]
    EXEC["Playbook selects hosts<br/>and connects to managed nodes"]
    DISCOVERY --> FILTER --> ID --> MAP --> GROUP --> INVENTORY --> EXEC
~~~

Two common ways to generate dynamic inventory are:

- **Inventory plugin**: Ansible loads a provider or collection plugin that queries the data source and creates hosts, groups, and variables. This is usually the preferred choice when a suitable plugin exists.
- **Inventory script**: A program outputting JSON in Ansible's required format; suitable when the data source is specialized or needs custom synthesis logic.

This lesson focuses on **turning discovered machine data into accurate connection variables and host groups**, and explains how to verify results before applying playbooks, roles, or Jinja2 templates across many machines.

## 2. Distinguishing Source Data, Host Names, and Connection Variables

Suppose a VM management system returns a record:

~~~json
{
  "id": "vm-prod-21",
  "state": "running",
  "managed": true,
  "os_family": "linux",
  "environment": "prod",
  "private_ip": "10.20.1.21",
  "public_ip": "198.51.100.21",
  "connection_profile": "linux_standard"
}
~~~

This is **metadata from the discovery source**, not yet Ansible variables. We must decide how to map it:

| Source field | Meaning | How to use in inventory |
|---|---|---|
| `id` | Unique identifier of the VM within discovery scope | Can be used as `inventory_hostname` |
| `state` | Machine state | Select only eligible machines, usually `running` |
| `managed` | Is the machine within Ansible's managed scope? | Filter before creating the host |
| `os_family` | Operating system family | Select connection type, groups, and profile |
| `environment` | Managed environment | Build groups like `env_prod`, `env_stage` |
| `private_ip` | Internal IP | Candidate for `ansible_host` if reachable from control node |
| `public_ip` | Public IP | Do not automatically use as connection target just because it exists |
| `connection_profile` | Agreed connection policy name | Look up profile table to select user, port, and connection |

The result might look like:

~~~yaml
# Illustrative hostvars for vm-prod-21
ansible_host: 10.20.1.21
ansible_connection: ssh
ansible_user: automation
ansible_port: 22
deployment_env: prod
discovered_id: vm-prod-21
~~~

The logical host name `vm-prod-21` is the **inventory hostname**. `ansible_host` is the address used by the connection plugin to connect; the two values do not need to match. Variables prefixed with `ansible_` directly affect how Ansible executes, whereas `deployment_env` and `discovered_id` are custom data variables.

> IP addresses and VM names in this lesson are illustrative data. `198.51.100.0/24` is reserved for documentation; `10.x.x.x` private addresses are reachable only if the actual network environment permits.

## 3. Essential Connection Variables to Know

| Ansible variable | Function | Notes when synthesizing |
|---|---|---|
| `ansible_host` | Target IP address or DNS name | Must have a valid network route from the control node or execution point |
| `ansible_connection` | Connection plugin, e.g., `ssh` or `winrm` | Choose based on target system and administration model |
| `ansible_user` | Connection user account | Source from a trusted management policy; avoid arbitrary unverified tags |
| `ansible_port` | Connection port | Can keep the plugin default if no override is needed |
| `ansible_ssh_private_key_file` | Path to SSH key file on the control node | Only use paths existing in the runtime environment; protect file permissions |
| `ansible_ssh_common_args` | Extra SSH connection options, such as ProxyJump settings | Manage syntax and data sources carefully |
| `ansible_become`, `ansible_become_user` | Privilege escalation rules after connecting | An execution privilege decision, distinct from the SSH login account |
| `ansible_python_interpreter` | Python interpreter used for Python modules on target host | Set only with reliable info; otherwise let Ansible auto-detect |

For Windows, the connection plugin may be `winrm` or `psrp` with the matching port, authentication method, and TLS settings. For network devices, plugins like `ansible.netcommon.network_cli` or `ansible.netcommon.httpapi` and `ansible_network_os` may be needed. Do not blindly assign `ssh` or `ansible_python_interpreter` to all hosts regardless of platform.

### When Do You Need to Set `ansible_host`?

Suppose the inventory hostname is `vm-prod-21`, but DNS does not resolve that name. If you set:

~~~yaml
ansible_host: 10.20.1.21
~~~

Ansible will use `10.20.1.21` as the connection target when using the corresponding connection plugin. `vm-prod-21` continues to be used in `hosts`, `--limit`, and `inventory_hostname`.

If the host name is already a reachable DNS name matching the connection policy, setting `ansible_host` may be unnecessary. Adding too many unnecessary connection variables increases the places where conflicts can occur.

### Which IP Should You Choose When a Machine Has Multiple Interfaces?

A VM may have a management IP, an application IP, a public IP, and multiple network interfaces. There is no universal "pick the first IP" rule. You must determine the **network path from the control node**:

1. If the control node runs inside the same private network or over a VPN, typically pick the appropriate management/private IP.
2. If access goes only through a bastion, configure SSH ProxyJump/connection plugins per policy rather than switching to a public IP.
3. If a public IP must be used, ensure explicit approval and matching network access policies; never treat a public IP as an unconditional fallback.
4. If no usable address can be found, mark the host invalid or exclude it per an explicit policy and log the reason.

Having an API return a `private_ip` **does not prove** that IP is reachable. Reachability also depends on routing, firewalls, security groups, DNS, VPNs, and credentials.

## 4. Designing Synthesis Rules Before Writing Code

A good synthesis policy cleanly separates observed data from operational decisions.

| Step | Question | Illustrative decision |
|---|---|---|
| Scope | Which hosts are allowed to appear in this inventory? | Only machines with `managed=true` and `state=running` |
| Identity | How will hosts get unique, stable names? | Use VM `id`, or combine region/account if ID is not globally unique |
| OS | Which profile can be applied? | `os_family=linux` uses an approved SSH profile |
| Connection target | Which address is reachable from the control node? | Pick `private_ip` from the known management network |
| User/port | Which trusted source supplies them? | Look up a controlled `connection_profile` table |
| Groups | Which attributes select plays/roles? | `env_prod`, `env_stage`, `os_linux` |
| Validation | What if data is missing, duplicate, or inconsistent? | Fail with source identifier; never silently connect to another address |

Key principles:

- **Normalize names before creating groups**: tag values may have spaces, invalid characters, or inconsistent casing. Build groups using a controlled rule.
- **Keep host identifiers stable**: using only an IP as the host name causes Ansible to treat every IP change as a brand-new host. If VM IDs can collide across accounts/regions, prepend a scope identifier.
- **Do not treat metadata as trusted secrets**: tags editable by many users should not automatically become privileged accounts or raw SSH option strings.
- **Do not mix access policy with business attributes**: `Environment=prod` tag can decide grouping; it does not grant production login permissions.
- **Never ignore duplicate host names**: two records sharing an inventory hostname must be handled explicitly to avoid dropping a host or merging variables mistakenly.

## 5. Complete Example: From Discovery Data to Inventory JSON

To see the synthesis clearly, we will build an **illustrative inventory script** reading a JSON snapshot. This approach works for the lesson without requiring cloud accounts, APIs, or real SSH machines. In production systems, inputs come from an API/CMDB or are replaced by a built-in inventory plugin.

### 5.1. Discovery Data `discovered.json`

~~~json
{
  "instances": [
    {
      "id": "vm-prod-21",
      "state": "running",
      "managed": true,
      "os_family": "linux",
      "environment": "prod",
      "private_ip": "10.20.1.21",
      "public_ip": "198.51.100.21",
      "connection_profile": "linux_standard"
    },
    {
      "id": "vm-stage-07",
      "state": "running",
      "managed": true,
      "os_family": "linux",
      "environment": "stage",
      "private_ip": "10.30.2.7",
      "public_ip": null,
      "connection_profile": "linux_custom_ssh"
    },
    {
      "id": "vm-old-09",
      "state": "stopped",
      "managed": true
    }
  ]
}
~~~

Two running machines are managed; `vm-old-09` is excluded because it is stopped. Assume both Linux VMs sit on private networks reachable from the control node, and the infrastructure team manages two connection profiles:

| Profile | Connection | User | Port |
|---|---|---|---|
| `linux_standard` | `ssh` | `automation` | 22 |
| `linux_custom_ssh` | `ssh` | `ops` | 2222 |

This policy is an example to clarify synthesis; in real environments, the SSH port must match the running service and firewall rules.

### 5.2. Inventory Script `inventory_dynamic.py`

~~~python
#!/usr/bin/env python3
"""Teaching example: generate dynamic inventory from discovered.json."""

import json
import sys
from pathlib import Path


PROFILES = {
    "linux_standard": {
        "ansible_connection": "ssh",
        "ansible_user": "automation",
        "ansible_port": 22,
    },
    "linux_custom_ssh": {
        "ansible_connection": "ssh",
        "ansible_user": "ops",
        "ansible_port": 2222,
    },
}
ALLOWED_ENVIRONMENTS = {"prod", "stage"}


def build_inventory(instances):
    hostvars = {}
    group_hosts = {
        "os_linux": [],
        "env_prod": [],
        "env_stage": [],
    }

    for vm in instances:
        if vm.get("state") != "running" or vm.get("managed") is not True:
            continue

        host_name = vm.get("id")
        if not host_name or not isinstance(host_name, str):
            raise ValueError("Running host missing valid id")
        if host_name in hostvars:
            raise ValueError(f"Duplicate inventory hostname: {host_name}")

        if vm.get("os_family") != "linux":
            raise ValueError(f"{host_name}: no profile for operating system")

        environment = vm.get("environment")
        if environment not in ALLOWED_ENVIRONMENTS:
            raise ValueError(f"{host_name}: invalid environment")

        private_ip = vm.get("private_ip")
        if not private_ip:
            raise ValueError(f"{host_name}: missing management IP")

        profile_name = vm.get("connection_profile")
        if profile_name not in PROFILES:
            raise ValueError(f"{host_name}: disallowed connection profile")

        hostvars[host_name] = {
            **PROFILES[profile_name],
            "ansible_host": private_ip,
            "discovered_id": host_name,
            "deployment_env": environment,
        }
        group_hosts["os_linux"].append(host_name)
        group_hosts[f"env_{environment}"].append(host_name)

    inventory = {
        "_meta": {"hostvars": hostvars},
        "all": {"children": list(group_hosts)},
    }
    for group_name, hosts in group_hosts.items():
        inventory[group_name] = {"hosts": hosts}
    return inventory


def main():
    data_path = Path(__file__).with_name("discovered.json")
    instances = json.loads(data_path.read_text(encoding="utf-8"))["instances"]
    inventory = build_inventory(instances)
    arguments = sys.argv[1:]

    if arguments == ["--list"]:
        print(json.dumps(inventory))
    elif len(arguments) == 2 and arguments[0] == "--host":
        print(json.dumps(inventory["_meta"]["hostvars"].get(arguments[1], {})))
    else:
        raise SystemExit("Use --list or --host HOST_NAME")


if __name__ == "__main__":
    main()
~~~

The script performs key steps:

1. Filters out stopped or unmanaged machines.
2. Validates minimum required fields on each accepted host.
3. Uses `id` as the inventory hostname and checks for duplicate names.
4. Uses private IP as `ansible_host` under the management network assumption.
5. Looks up a trusted profile table to produce `ansible_connection`, `ansible_user`, and `ansible_port`.
6. Builds `os_linux`, `env_prod`, and `env_stage` groups and returns hostvars inside `_meta.hostvars`.

The script uses `--list` to output the entire inventory. When `_meta.hostvars` is present, Ansible obtains per-host variables without calling the script again for each host. The `--host` branch is supported to illustrate the inventory script interface.

### 5.3. Output JSON Shape

When invoked with `--list`, the resulting inventory looks like:

~~~json
{
  "_meta": {
    "hostvars": {
      "vm-prod-21": {
        "ansible_connection": "ssh",
        "ansible_user": "automation",
        "ansible_port": 22,
        "ansible_host": "10.20.1.21",
        "discovered_id": "vm-prod-21",
        "deployment_env": "prod"
      },
      "vm-stage-07": {
        "ansible_connection": "ssh",
        "ansible_user": "ops",
        "ansible_port": 2222,
        "ansible_host": "10.30.2.7",
        "discovered_id": "vm-stage-07",
        "deployment_env": "stage"
      }
    }
  },
  "all": {"children": ["os_linux", "env_prod", "env_stage"]},
  "os_linux": {"hosts": ["vm-prod-21", "vm-stage-07"]},
  "env_prod": {"hosts": ["vm-prod-21"]},
  "env_stage": {"hosts": ["vm-stage-07"]}
}
~~~

This JSON separates two parts:

- **Group structure**: Ansible knows which groups each host belongs to, and plays can use `hosts: env_prod` or `hosts: os_linux`.
- **Hostvars**: Ansible knows each host's connection parameters and attributes. `ansible_host` and `ansible_user` have special meaning, while `deployment_env` can be used in conditionals or templates.

`vm-old-09` does not appear because it was filtered out. In practice, if a machine disappears from the source or stops matching conditions, it may likewise disappear on the next inventory load.

### 5.4. Testing Locally Without Connecting to Real Hosts

Create both `discovered.json` and `inventory_dynamic.py` in the same directory, then run in a Linux/WSL environment with Python 3 and Ansible:

~~~bash
# Ansible recognizes an executable inventory script
chmod +x inventory_dynamic.py

# Inspect the transformed inventory
ansible-inventory -i ./inventory_dynamic.py --graph
ansible-inventory -i ./inventory_dynamic.py --list
ansible-inventory -i ./inventory_dynamic.py --host vm-prod-21

# List only production hosts without SSHing
ansible -i ./inventory_dynamic.py env_prod --list-hosts
~~~

You will see two running hosts: `vm-prod-21` in `env_prod` and `vm-stage-07` in `env_stage`; both belong to `os_linux`. These commands read and list inventory without requiring the illustrative IPs to be reachable. To use the inventory with a real playbook, replace the illustrative data with real machines and proper connection settings.

> The example reads a JSON snapshot to demonstrate the transformation. In production systems, data must come from the live discovery source with API error handling, access controls, cache lifecycle, logging, and appropriate testing. If a stable inventory plugin already exists for the source, usually prefer the plugin over maintaining a custom script.

## 6. Synthesizing with an Inventory Plugin Instead of a Custom Script

Many collections provide inventory plugins to retrieve cloud data and convert it directly into hostvars/groups. Illustrative example with the `amazon.aws.aws_ec2` plugin (requiring the `amazon.aws` collection, libraries, and appropriate AWS permissions):

~~~yaml
# inventories/cloud.aws_ec2.yml
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  tag:ManagedBy: ansible
  tag:OsFamily: linux
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
keyed_groups:
  - key: tags.Environment
    prefix: env
~~~

Meaning of each section:

- `plugin` selects the inventory source; the filename must meet the plugin's recognition rules.
- `regions` and `filters` restrict discovered instances, here only running instances carrying the right management and OS tags.
- `hostnames` chooses the instance ID as the inventory hostname.
- `compose` sets `ansible_host` from the private IP address supplied by the plugin.
- `keyed_groups` creates groups from the `Environment` tag, e.g., `env_prod` if the tag value is `prod` and normalized per plugin rules.

This configuration illustrates **mapping metadata into variables**; it does not guarantee that the private IP is reachable from the control node or that the login user is right. For two machines in the same Linux family, you can use `group_vars` or a controlled profile to set additional SSH details:

~~~yaml
# group_vars/all.yml (only suitable if every host in this inventory uses SSH)
ansible_connection: ssh
ansible_user: automation
~~~

If host groups have different users, SSH ports, or operating systems, create separate groups and set appropriate per-group variables, or use `compose` when reliable source data exists and the plugin supports the corresponding expressions. Never apply a blanket Linux configuration to an inventory that also contains Windows hosts or network devices.

~~~bash
# Inspect inventory plugin with configured cloud permissions
ansible-inventory -i inventories/cloud.aws_ec2.yml --graph
ansible-inventory -i inventories/cloud.aws_ec2.yml --list
~~~

Exact output depends on plugin version, API data, instance read permissions, and tags. `ansible_host` values, group members, and hostnames must be verified directly in the generated inventory. Do not store cloud access keys directly in the inventory file; use an appropriate identity mechanism for the execution environment.

## 7. Combining Dynamic Hostvars with `group_vars`, Playbooks, and Roles

Dynamic inventory does not force every variable to be synthesized as a hostvar. A manageable division is:

| Data type | Recommended source | Example |
|---|---|---|
| Per-VM changing identity and connection target | Discovery source → hostvars | `ansible_host`, `discovered_id` |
| Attributes tied to machine or group | Source metadata → hostvars/groups | `deployment_env`, `env_prod` |
| Uniform policy per group | `group_vars` | `ansible_user`, `ansible_connection` |
| Application functional settings | Role defaults/vars and play vars | `nginx_listen_port` |
| Secrets | Vault or controlled secret store | Passwords, tokens, keys |

A playbook using the generated groups:

~~~yaml
# site.yml
- name: Configure discovered production Linux hosts
  hosts: "env_prod:&os_linux"
  become: true
  tasks:
    - name: Display logical name and connection address
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host }}"
          environment: "{{ deployment_env }}"
~~~

The pattern `env_prod:&os_linux` is the **intersection** of both groups: only hosts belonging simultaneously to production and Linux are selected. `inventory_hostname` holds the logical host name, while `ansible_host` comes from the synthesized hostvars.

If the playbook needs to deploy an application, replace the debug task with appropriate roles and modules after verifying hosts and connection permissions. Also use `--limit` to test on a single host or small group during real rollouts.

### Variable Precedence Across Multiple Sources

Connection variables generated in **hostvars** can take higher precedence than standard CLI options. For example:

~~~bash
ansible-playbook -i ./inventory_dynamic.py site.yml -u temporary_user
~~~

In the script example, `vm-prod-21`'s hostvar `ansible_user: automation` can override `-u temporary_user`. This is a common pitfall when operators assume `-u` always wins.

If a variable of the same name is defined in both `group_vars` and hostvars, the host-level value normally takes precedence over group variables within the same inventory context. Play/task vars, role vars, and especially `--extra-vars` can change the outcome according to Ansible's variable precedence rules. Therefore, decide in advance **which source owns each category of values** to prevent conflicts.

Never pass plaintext passwords on the command line with `-e ansible_password=...`: shell history or process inspection tools can expose secrets.

## 8. Verifying Data, Connectivity, and Execution Scope

### 8.1. Checking Inventory Before Connecting

~~~bash
ansible-inventory -i ./inventory_dynamic.py --graph
ansible-inventory -i ./inventory_dynamic.py --host vm-prod-21
ansible-inventory -i ./inventory_dynamic.py --list

# Check which hosts a host pattern will select
ansible -i ./inventory_dynamic.py 'env_prod:&os_linux' --list-hosts

# Check which hosts each play selects
ansible-playbook -i ./inventory_dynamic.py site.yml --list-hosts
~~~

In the output, confirm:

1. Are host names unique and stable?
2. Are all hosts within the intended management scope? Were any stopped machines included?
3. Is `ansible_host` on the right management network and expected interface?
4. Do `ansible_connection`, `ansible_user`, and `ansible_port` match the target machine?
5. Was any host assigned to the wrong environment or OS group?

`ansible-inventory` reveals the resolved inventory; it does not prove SSH or WinRM connectivity works. Output may expose sensitive variables if the source contains secrets, so do not dump raw output to public logging systems.

### 8.2. Testing Connectivity When Real Machines Exist

After replacing illustrative IPs and users with valid details, test on one host:

~~~bash
# Run on a real Linux host with SSH and compatible Python
ansible -i ./inventory_dynamic.py vm-prod-21 \
  -m ansible.builtin.ping
~~~

`ansible.builtin.ping` tests whether Ansible can connect and run a Python module on the target host, not ICMP ping. If it reports `UNREACHABLE`, check routing, firewalls, ports, user/keys, and the connection plugin before modifying tasks/roles.

When validating a deployment:

~~~bash
ansible-playbook -i ./inventory_dynamic.py site.yml \
  --limit vm-prod-21 --syntax-check

ansible-playbook -i ./inventory_dynamic.py site.yml \
  --limit vm-prod-21 --check --diff
~~~

`--check` and `--diff` only predict changes when modules and actions support them. They do not guarantee catching network errors, authentication issues, or arbitrary task side effects.

### 8.3. Logging and Inventory Freshness

Dynamic inventory depends on the freshness and completeness of source data. If a plugin or intermediary system caches data, newly read output may not yet reflect a newly created or deleted VM. Know the cache TTL, source update timing, and refresh mechanism of the **specific plugin** in use.

In production operations, log at least the discovered host count, selected host count, excluded host count by reason, and API errors. Do not log passwords, keys, or full sensitive metadata. A sudden shift in host count can be a signal to halt deployment and verify scope.

## 9. Common Mistakes When Synthesizing Connection Variables

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Play misses a newly discovered VM | Host/group name differs from pattern, stale cache, or VM filtered out | Inspect `--graph`, `--host`, filter conditions, and source freshness |
| Host selected but `UNREACHABLE` | IP unreachable from control node, wrong port/user, firewall, or keys | Check network routing, `ansible_host`, and connection profile |
| Connects to public IP despite private network existing | Used `public_ip` as an automatic fallback | Establish a controlled target selection rule; do not fall back arbitrarily |
| Two VMs merged into one host | Duplicate alias across regions/accounts or unstable naming | Use scope-unique identifiers and raise an error on duplicates |
| Same machine has tasks applied twice | Two different aliases point to the same target | Standardize identity and check for duplicate mappings |
| `-u` option appears to have no effect | Inventory defines `ansible_user` with higher precedence | Inspect hostvars and decide which source owns the variable |
| Windows VM attempted with SSH/Linux modules | Wrong OS classification or single profile forced on everything | Use matching connection types/profiles and separate groups clearly |
| Inventory script produces JSON but Ansible fails to load | Script lacks executable permission, invalid JSON, API read error, or wrong path | Check execution permissions and `--list` output |
| Stopped machines appear in run list | Missing state filter or stale source data | Filter by state, control caching, and verify counts |
| Cloud account/token leaked | Credentials stored directly in files or logs | Move to an appropriate identity/secret management mechanism |

## 10. Controlled Practice

You can complete the steps below using the mock JSON data and inventory inspection commands, without logging into target machines:

1. Create `discovered.json` and `inventory_dynamic.py` per section 5; run `ansible-inventory -i ./inventory_dynamic.py --graph`.
2. Verify that `vm-prod-21` belongs to `env_prod` and `os_linux`, and `vm-stage-07` belongs to `env_stage` and `os_linux`.
3. Run `ansible-inventory -i ./inventory_dynamic.py --host vm-stage-07` and confirm `ansible_host=10.30.2.7`, `ansible_user=ops`, `ansible_port=2222`.
4. Change `vm-stage-07`'s `state` to `stopped`, reload inventory, and observe the host disappear from groups; restore `running` to continue.
5. Change `vm-prod-21`'s `private_ip` while keeping `id` unchanged, then confirm the alias stays the same while `ansible_host` updates.
6. Try removing `private_ip` or creating two VMs with the same `id` and observe the script raising an error instead of silently picking another address or dropping a record.
7. In an approved real environment, replace the snapshot source with an appropriate discovery source, reconcile host counts, and test connectivity on one host before running a playbook against a larger group.

When building dynamic inventory, trace the transformation **discovery metadata → logical host → connection address/method → hostvars and groups → playbook host pattern**. Each step needs explicit rules and verifiability. That way, roles and playbooks stay reusable as VMs churn while connecting to the right hosts, environments, and managed scope.
