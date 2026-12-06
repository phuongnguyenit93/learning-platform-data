# Combining Ansible with Terraform Outputs Without Overlapping Ownership

When deploying applications on the cloud, Terraform typically creates infrastructure such as virtual machines, subnets, security groups, and network addresses; Ansible continues by configuring the operating system, installing software, deploying files, and managing services inside those machines. The two tools complement each other because each manages a different kind of state. Risk arises when **both Terraform and Ansible assume they determine the final value of the exact same resource**: Terraform sets a configuration at VM creation, Ansible modifies it, and then the next `terraform apply` overwrites it or replaces the machine.

This lesson belongs to the **Cloud and Containers** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. The goal is to connect knowledge of inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, and secret management to an infrastructure deployment flow created by Terraform. The focus is **using Terraform outputs as input data for Ansible**, while establishing clear resource ownership boundaries so changes can be applied repeatedly and consistently.

After this lesson, you will be able to:

- Distinguish Terraform managing *infrastructure resource lifecycles* from Ansible managing *configuration state on target machines*.
- Design an ownership table to prevent two tools from modifying the same resource.
- Export minimal host information via `terraform output -json` and convert it into an Ansible inventory.
- Deploy in the order `terraform apply → export inventory → validate → Ansible canary/rollout`.
- Identify risks from state files, outputs containing secrets, `user_data`, remote provisioners, and stale inventories after machine replacement.
- Choose when to switch to dynamic inventory or an appropriate container workload management tool.

## 1. Two Tools Managing Two Kinds of State

Terraform primarily interacts with infrastructure provider APIs to define, create, modify, and destroy **resources**. It compares HCL configuration, state, and data read from the provider to plan changes. Ansible connects to targets and executes **tasks** to bring machine configuration, files, packages, and services to the desired state.

Example of a web application running on two EC2 instances:

```mermaid
flowchart TD
    I["Terraform code: VM, subnet, SG, tags"] --> T["Terraform plan / apply"]
    T --> C["Virtual machines and cloud resources"]
    T --> O["Terraform output: hosts + management addresses"]
    O --> G["Generated inventory for Ansible"]
    P["Ansible playbooks + roles"] --> A["Ansible controller"]
    G --> A
    A --> S1["Host app01: packages, files, services"]
    A --> S2["Host app02: packages, files, services"]
    C --> S1
    C --> S2
```

Terraform output **is not an authorization mechanism for Ansible**. It is data describing values Terraform knows, such as IP addresses and hostnames after VM creation. To run a playbook, Ansible still needs connectivity to the hosts, appropriate execution permissions, modules compatible with the OS, and any required secrets.

### Reference Ownership Table

| Resource or State | Owning Tool in Example | Explanation |
| --- | --- | --- |
| VPC, subnet, route table, cloud security group | **Terraform** | These are resources with lifecycles managed via cloud APIs. |
| EC2 instance, image ID, instance type, volume, and cloud tags | **Terraform** | Creates/replaces machines and updates cloud attributes. |
| Cloud-assigned IP address/hostname | **Terraform exports**, Ansible **reads only** | Used to identify targets; do not update cloud IPs with Ansible. |
| SSH account and minimal Python upon initial boot | **Predefined bootstrap** | Cloud image/cloud-init can prepare prerequisites so Ansible can connect. |
| Nginx package, web config, content files, guest OS services | **Ansible** | Configuration managed repeatably via playbooks/roles. |
| Access secrets, DB passwords, tokens | **Secret manager/Ansible Vault and access policy** | Terraform output is not a secret store; secret issuance ownership must be clear. |
| Kubernetes workload deployment | **Choose one consistent owner** | Helm/GitOps/Ansible or Terraform depending on architecture; avoid both managing one Deployment. |

**Boundaries do not depend on tool names:** technically, Terraform *can* manipulate certain application resources and Ansible *can* create VMs via cloud modules. What matters is that within **a specific system**, each resource has **one source of truth** and other tools do not silently overwrite its state.

## 2. Example of Overlapping Ownership and How to Separate It

### Conflict scenario: Terraform and Ansible both configure Nginx

Suppose Terraform declares `user_data` to install Nginx and write `/etc/nginx/sites-available/default`, while an Ansible role also edits this same file. Right after running `ansible-playbook`, the server may match Ansible's desired state. However, when the instance is recreated, **cloud-init may write a different version** from `user_data` before Ansible runs. If the two definitions drift apart, deployment outcomes become unpredictable and it becomes unclear who is responsible when configuration diverges.

The solution is to define boundaries clearly:

- Terraform is responsible for **creating the machine and minimal bootstrap conditions** so the machine can be managed (for example, an image with Python installed and an authorized SSH user key).
- Ansible is responsible for **installing and configuring Nginx**, not a `user_data` script duplicating the role's logic.
- If configuration is needed in an immutable image (*golden image*), treat that configuration as the baseline state, and do not let Ansible and the image build process both keep altering the same file outside an agreed contract.

Bootstrap should only do what is needed for Ansible or a management agent to begin. The pattern "have Terraform run `remote-exec` with dozens of configuration commands and then have Ansible run those same commands again" creates two places to maintain logic, making runs hard to repeat and recover.

### Different layers are not necessarily overlapping ownership

Terraform managing a cloud security group and Ansible managing the firewall inside Linux **can** coexist, because they are two different types of resources. However, policies on which ports are allowed must remain consistent: opening port `443` in the security group while blocking `443` in the host firewall still leaves the application unreachable. Splitting ownership per layer comes with a requirement to coordinate design and test network flows.

## 3. How Are Terraform Outputs Used to Generate Inventory?

Terraform outputs act as the data exchange interface between the two phases. A good output should contain **enough information to select targets**, such as hostname, IP or DNS, group/role, and required routing metadata; it should not dump the raw state, passwords, private keys, or tokens.

### 3.1. Output format

Terraform supports reading outputs in machine-readable format:

```bash
terraform output
terraform output -json
terraform output -json ansible_inventory
```

- `terraform output`: displays output values in human-readable form.
- `terraform output -json`: outputs a JSON object for **all outputs** in state, including associated metadata.
- `terraform output -json ansible_inventory`: outputs **the JSON value of a single named output**; ideal for feeding directly into inventory generation.

Key point to remember: `terraform output` reads values already stored in **Terraform state**; it does not scan every live VM in the cloud account. If resources were modified outside Terraform, outputs may not reflect reality until Terraform reconciles state through an appropriate workflow. Avoid using stale output data right after replacing machines.

### 3.2. Why not read `terraform.tfstate` directly?

State stores detailed resource information and **may contain sensitive data**, including values marked `sensitive` in the CLI. Reading or distributing the raw state just to fetch two IPs widens the exposure surface. Instead, the Terraform module should **export a small, well-typed data contract**:

```text
Terraform is responsible for:
  - VM resources
  - hostnames used in inventory
  - VM management addresses

Ansible only receives:
  - group: app
  - hosts: app01, app02
  - ansible_host: corresponding addresses
```

In real infrastructure, private management addresses, environment labels, or host metadata can also be sensitive; restrict read permissions on generated inventory files according to organizational policy.

## 4. Lab: Terraform Exports JSON Inventory for Ansible

The example below illustrates **two EC2 instances running an Ubuntu image**, assuming you already have a valid AWS account, subnet, and security group. The security group permits SSH connections **from the Ansible controller or an appropriate bastion**. The AMI you provide must match the deployment region and have SSH, Python 3, and a login user configured. To avoid ownership confusion, **Terraform in this example does not install Nginx**.

This is an architectural lab, not a complete production security configuration. Commands will create billable resources if run on real AWS; execute only in an authorized test environment.

### 4.1. Directory structure

```text
terraform-ansible-lab/
├── infra/
│   └── main.tf
├── roles/
│   └── web/
│       ├── tasks/main.yml
│       └── templates/index.html.j2
├── site.yml
└── .generated/
    └── inventory.json      # Generated after terraform apply, do not commit
```

The `.generated/` directory holds temporary pipeline-generated data. Add it to `.gitignore` if inventory data is not meant to be stored in Git. Terraform state and plan files also require an appropriate backend/access controls and must not be committed to the repository.

### 4.2. Terraform creates infrastructure and declares output

**`infra/main.tf`**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "aws_region" {
  type = string
}

variable "ubuntu_ami_id" {
  type = string
}

variable "app_subnet_id" {
  type = string
}

variable "app_security_group_ids" {
  type = list(string)
}

variable "ssh_key_pair_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "app" {
  for_each = toset(["app01", "app02"])

  ami                    = var.ubuntu_ami_id
  instance_type          = "t3.small"
  subnet_id              = var.app_subnet_id
  vpc_security_group_ids = var.app_security_group_ids
  key_name               = var.ssh_key_pair_name

  tags = {
    Name        = each.key
    Environment = "lab"
    ManagedBy   = "Terraform"
  }
}

output "ansible_inventory" {
  description = "Minimal inventory for Ansible"

  value = {
    all = {
      children = {
        app = {
          hosts = {
            for name, vm in aws_instance.app :
            name => {
              ansible_host = vm.private_ip
            }
          }
        }
      }
    }
  }
}
```

Key takeaways:

1. `aws_instance.app` is a resource owned by **Terraform**. Do not create, delete, or modify the same instance from Ansible cloud tasks.
2. `for_each` creates instances with stable logical names `app01` and `app02`, even if IPs change after a replacement.
3. `output "ansible_inventory"` contains only the host group and `ansible_host`, using `private_ip` for internal management networking; the controller must have an appropriate network path (VPN, bastion, or running on the same network).
4. The output **does not contain** passwords, SSH private keys, cloud access keys, user-data, or the entire state.

`ubuntu_ami_id`, subnet, security group, EC2 key pair, AWS permissions, and other prerequisites must be supplied from the lab environment. The example intentionally avoids recreating network resources because they belong to infrastructure that may be managed by another Terraform module. Real workflows must manage provider versions, state backend/locking, CIDRs, and IAM permissions according to organizational standards.

### 4.3. Apply, then export the exact output

From the project root directory, on a Unix shell:

```bash
# Initialize provider/backend
terraform -chdir=infra init

# Preview and save the change plan for review
terraform -chdir=infra plan -out=tfplan

# Apply the exact reviewed plan
terraform -chdir=infra apply tfplan

# Export only the output value for Ansible
mkdir -p .generated
terraform -chdir=infra output -json ansible_inventory \
  > .generated/inventory.json

# Verify the file is non-empty and Ansible parses the inventory structure
test -s .generated/inventory.json
ansible-inventory -i .generated/inventory.json --list
ansible-inventory -i .generated/inventory.json --graph
```

The commands `mkdir -p`, `test -s`, and line continuation `\` follow Unix shell syntax; when using PowerShell, adapt to the corresponding PowerShell syntax. `.generated/inventory.json` is a **post-apply generated artifact**, not a new cloud resource, and does not need to be managed by Terraform.

**Sample output** after Terraform exports JSON (addresses are illustrative only):

```json
{
  "all": {
    "children": {
      "app": {
        "hosts": {
          "app01": {
            "ansible_host": "10.20.1.11"
          },
          "app02": {
            "ansible_host": "10.20.1.12"
          }
        }
      }
    }
  }
}
```

The JSON format above is also syntactically valid YAML and is parsed by Ansible's inventory loader when loaded appropriately. Because Ansible plugins and versions can vary, **always run `ansible-inventory --list` or `--graph` to confirm** that the `app` group and both hosts are parsed properly before running playbooks.

Do not confuse `terraform output -json` with `terraform output -json ansible_inventory`: the first outputs an object containing multiple outputs and metadata, whereas the second retrieves the **value** of the named output. Writing the wrong format to the inventory file will produce an unexpected structure.

### 4.4. Ansible configures the OS and application

Terraform has provided the host addresses. Ansible simply uses that inventory to connect and manage Nginx inside the two Ubuntu machines.

**`site.yml`**

```yaml
---
- name: Install demo page on Terraform-created machines
  hosts: app
  gather_facts: false
  become: true
  serial: 1

  pre_tasks:
    - name: Wait for SSH and Python on the host to be ready
      ansible.builtin.wait_for_connection:
        delay: 3
        timeout: 180

    - name: Gather facts for roles
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Accept Ubuntu only for the demo role
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
        fail_msg: "The demo role is designed for Ubuntu only."

  roles:
    - web
```

`serial: 1` makes Ansible process one host at a time rather than the entire group simultaneously; this makes observation easier in a lab. `wait_for_connection` handles the delay between when the cloud API reports the VM created and when the OS allows logins. This check requires the target machine to support the corresponding connection module, including Python in the Linux example. If the image lacks Python, design a separate bootstrap before running these modules.

**`roles/web/tasks/main.yml`**

```yaml
---
- name: Install Nginx on Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Create homepage from Jinja2
  ansible.builtin.template:
    src: index.html.j2
    dest: /var/www/html/index.html
    owner: root
    group: root
    mode: "0644"

- name: Enable and start Nginx
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true

- name: Verify HTTP on the host itself
  ansible.builtin.uri:
    url: http://127.0.0.1/
    status_code: 200
    timeout: 5
```

**`roles/web/templates/index.html.j2`**

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Ansible Demo</title></head>
<body>
  <h1>Web page configured with Ansible</h1>
  <p>Host: {{ inventory_hostname }}</p>
</body>
</html>
```

The `web` role installs packages, writes files inside the guest OS, and ensures the service is running. It **does not create EC2 instances**, modify cloud security groups, or alter `tags` managed by Terraform. The template assumes the Ubuntu image uses Nginx's default layout with `/var/www/html` as web root and an HTTP listener on port 80; adjust the role for other OSes/images. The `uri` check only proves HTTP returns `200` from the host itself; it does not prove the load balancer or end-user path works.

This example targets idempotency: re-running the playbook with the same package and template contents generally requires no file changes or service restarts. The `apt` task may still update the package index depending on cache policy; inspect `changed` output and actual state rather than assuming every task is always `ok`.

### 4.5. Verify before deploying to the whole group

```bash
# Check syntax and host scope
ansible-playbook -i .generated/inventory.json site.yml --syntax-check
ansible-playbook -i .generated/inventory.json site.yml --list-hosts

# Run canary first (SSH account and key must be validly configured)
ansible-playbook -i .generated/inventory.json site.yml \
  -u ubuntu --limit app01

# Once canary passes, run on the remaining app group
ansible-playbook -i .generated/inventory.json site.yml -u ubuntu
```

You can use `--check --diff` if the modules and target machine state support it. On a brand-new VM, check mode will not actually install Nginx, yet subsequent tasks expect directories and services created by the package; therefore, simulated results **do not guarantee a live deploy will succeed**. Testing on an authorized canary host remains essential.

Sudo/SSH passwords, keys, and cloud auth credentials must be supplied from an appropriately protected source; do not place private keys or tokens in Terraform outputs. In production, use a pipeline with environment-specific identities and restrict permissions to exact resources.

## 5. Ownership Boundaries in Repeated Runs

When resizing an instance, Terraform may modify or replace the VM depending on attributes and provider. Ansible **must not be expected to preserve configuration residing on a destroyed disk**. After infrastructure changes, the workflow must re-export inventory and re-run playbooks on the new machines.

| Event | Terraform Handles | Ansible Handles |
| --- | --- | --- |
| Add `app03` | Creates instance, updates output | Loads new inventory, configures new host. |
| Change `app01` image | Plans; may replace instance depending on resource | Waits for new host readiness, re-runs role. |
| Nginx config edited manually | Does not manage this file | Next Ansible run detects and restores role-defined state. |
| Cloud security group drifted | Terraform detects/reconciles per its config | Only verifies connectivity; does not directly modify Terraform-owned resources. |
| IP changes after VM recreation | Output/state changes after apply | Regenerates inventory; do not use stale file. |
| Host stops responding to SSH | Terraform may still see the instance exists | Ansible reports connection error; investigate rather than modifying cloud resources out of scope. |
| Environment needs decommissioning | Terraform handles resource deletion per approved plan | Ansible may perform app cleanup if required by contract, but does not replace infra teardown. |

Multi-stage orchestration does not mean Ansible and Terraform share a single transaction. A successful `terraform apply` followed by a failed Ansible run leaves a **partially completed deployment state**; the pipeline must report the failure, preserve diagnostics, and support safe retries or planned recovery.

### Difference between cloud drift and in-host drift

- **Terraform drift:** a cloud resource differs from Terraform configuration, such as a manually added security group rule.
- **Ansible drift:** Nginx configuration on the guest OS differs from the template or desired service state.

A sound workflow lets each tool detect drift within **its assigned scope**. If recurring drift occurs between the two tools, review the ownership table: very likely the same object is being configured in two places.

## 6. Three Anti-Patterns to Avoid

### 6.1. Terraform provisioners doing the role's job

Terraform has `local-exec`/`remote-exec` provisioners or hooks to run commands on resource creation. They fit specific edge cases, but should not be used by default for installing packages, managing service files, and long-term application deployment when Ansible is present.

Example to avoid as primary structure:

```hcl
# Anti-pattern illustration: configuring app during VM creation
provisioner "remote-exec" {
  inline = [
    "sudo apt-get update",
    "sudo apt-get install -y nginx",
    "sudo systemctl enable --now nginx"
  ]
}
```

These commands are tied to the cloud resource lifecycle rather than a configuration management workflow capable of re-running when drift occurs. Do not add an Ansible role that also manages Nginx without clearly defining who owns it. If a provisioner is strictly required for a small task, document its scope, execution timing, idempotency, and failure consequences.

### 6.2. Ansible modifying Terraform resources via cloud APIs

Suppose Ansible has a task calling an API to change EC2 tags or security groups that Terraform also declares. The next `terraform plan` will detect differences and `apply` will revert attributes back to Terraform's values, creating a "ping-pong" overwrite loop.

Solution: edit **Terraform configuration** to change Terraform-owned attributes. If Ansible needs to read cloud metadata, use read-only APIs/facts where possible without writing back to the same resource. If an attribute is intentionally handed over to another controller, design the contract and `ignore_changes` carefully; never use `ignore_changes` to hide unresolved conflicts.

### 6.3. Putting full state or secrets in Terraform outputs

Risky example:

```hcl
# Avoid exporting secret values just to build inventory
output "app_connection_bundle" {
  value = {
    host     = aws_instance.app["app01"].private_ip
    password = var.database_password
  }
  sensitive = true
}
```

Marking `sensitive = true` makes Terraform **mask values in certain display outputs**; it **does not separately encrypt outputs to prevent anyone with state read access from seeing them**, and machine-readable exports (such as `terraform output -json`) can still reveal sensitive values in plaintext. Never treat `sensitive = true` as an access control mechanism.

For Ansible, keep outputs minimal: `ansible_host`, hostname, groups, or needed routing attributes. Application secrets are managed independently via Ansible Vault or a secret manager, with per-environment access separation.

## 7. Terraform State, Secrets, and CI/CD

### Terraform state is not an arbitrary exchange file

State can contain sensitive details about resources, outputs, and provider data. In team environments, use a backend with access controls, encryption, backups, and proper **state locking**. Do not commit `terraform.tfstate`, plan files containing sensitive info, or raw state dumps into Git.

**Do not couple pipelines by having Ansible parse `terraform.tfstate` directly.** Use strongly typed, explicitly named outputs, or a dynamic inventory suited to the cloud environment.

### Ansible Vault and connection credentials

The generated inventory example contains only `ansible_host`. SSH identity can be provided by the runner via SSH agent, key/credential store, or an approved connection mechanism. Application passwords can be decrypted at Ansible runtime with Vault; keep in mind:

- Do not export private keys and passwords in Terraform outputs.
- Do not put plaintext `ansible_password` in inventories committed to Git.
- Do not print decrypted variables via `debug`, callbacks, or CI logs; use `no_log: true` on relevant tasks.
- Do not overlook permissions on temporary files, logs, and artifacts on both runners and managed nodes.
- Do not combine dev and prod decryption permissions just because both use the same playbook.

### Two-stage pipeline with clear boundaries

```mermaid
flowchart TD
    A["Reviewed HCL / playbook commit"] --> B["Terraform init / validate / plan"]
    B --> C{"Plan approved?"}
    C -->|No| X["Stop"]
    C -->|Yes| D["Terraform apply with state lock"]
    D --> E["Export allowlisted output"]
    E --> F["Validate inventory and host scope"]
    F --> G["Ansible canary"]
    G --> H{"Readiness / smoke test passed?"}
    H -->|No| R["Halt rollout, investigate, recover"]
    H -->|Yes| I["Ansible batched deployment"]
    I --> J["Verify state and record results"]
```

Consider key pipeline requirements:

| Requirement | Why It Matters |
| --- | --- |
| Only one Terraform pipeline may modify the same state at once | Prevents overlapping plan/apply runs and state conflicts. |
| Do not run Ansible on inventory generated from an old apply | Prevents connecting to replaced IPs/instances. |
| Run `ansible-inventory --list` and `--list-hosts` checks | Confirms expected hosts/groups and prevents unintended scope expansion. |
| Canary and readiness verification | Terraform reporting VMs created does not mean the app works. |
| Prod identities and prod secrets granted only to prod jobs | Environment boundaries are enforced in IAM, CI, and networking, not just inventory names. |
| Prevent two concurrent configuration runs on the same host | Avoids interleaving tasks from different playbook versions. |
| Temporary artifacts have strict read permissions and job-scoped cleanup | Reduces exposure of internal hostnames, IPs, configs, or metadata. |

Systems with high change volume can split into two pipelines: an infrastructure pipeline publishing **inventory artifacts or version metadata** after apply, and a configuration pipeline accepting only verified artifacts and running under its own identity. This improves traceability when infrastructure and application teams hold separate permissions.

## 8. If VMs Change Frequently: Consider Dynamic Inventory

In autoscaling systems, IPs and machine counts change constantly. Exporting a static inventory after each `terraform apply` may not suffice: an autoscaling group can launch new hosts **without a subsequent apply**.

In that case you can:

1. Let Terraform own **the autoscaling group, launch template, network, and cloud tags**.
2. Use the cloud provider's dynamic inventory plugin, such as `amazon.aws.aws_ec2`, to discover matching instances by tag and current state.
3. Have Ansible read the dynamic inventory and configure in-scope machines, or move fixed bootstrap configuration into images/agents if VMs churn too rapidly.

In this approach, **Terraform owns the cloud tags**, while Ansible only uses them to select hosts. Filter tags specifically enough and configure appropriate read-only IAM permissions; filtering on generic tags like `Environment=prod` could pull in unintended machines.

Dynamic inventory does not solve everything: if machines live only a few minutes, a long-running playbook may try to connect to a host terminated mid-run. Then consider image baking, bootstrap, instance lifecycle hooks, or an agent/pull model and better-suited deployment tools.

### When the system uses Kubernetes or containers

Similar boundaries apply to clusters and workloads:

| Object | Common Owner | What to Avoid |
| --- | --- | --- |
| VPC, Kubernetes cluster, node pool, cloud IAM | Terraform | Ansible modifying resources declared in Terraform. |
| Container image | Build pipeline/registry | Multiple tools overwriting mutable tags without clear artifact IDs. |
| Kubernetes Deployment/Service/ConfigMap | Choose **one** deployment tool (Helm/GitOps/Ansible/Terraform) | Terraform and Ansible both updating the same Deployment. |
| Worker node host config (if truly needed) | Image bootstrap/agent/Ansible per contract | Ansible manually editing provider-managed nodes that may be replaced. |

With managed Kubernetes, Ansible typically does not need to SSH into every node to deploy workloads. Terraform can create the cluster and a dedicated Kubernetes deployment tool manages workloads. If Ansible performs deployments via Kubernetes modules, **make Ansible the owner of those objects** and avoid declaring the same Deployments/Services in Terraform.

## 9. Workflow to Detect Ownership Conflicts

When you encounter a change getting overwritten after every run, investigate in order:

1. **Identify the modified object.** Is it an instance type, cloud tag, `/etc/nginx/...` file, systemd service, or Kubernetes Deployment?
2. **Locate desired-state definitions.** Which Terraform resource/attribute declares it? Which Ansible task/role writes it? Is there cloud-init, an image build, or a third controller?
3. **Correlate timing.** When does the object change: during `terraform apply`, VM boot, `ansible-playbook`, or controller reconciliation?
4. **Assign the final owner.** For cloud resources, typically fix Terraform. For guest OS files/services, typically fix Ansible. For Kubernetes, select one approved controller.
5. **Remove duplicate write paths.** Remove logic from `user_data`, provisioners, or cloud API tasks outside the owner; update input contract docs.
6. **Verify across multiple cycles.** Run plan, apply, and Ansible appropriately to confirm neither tool generates diffs caused by the other.

### Distinguishing "drift" from "expected replacement"

If Terraform replaces a VM after an image change, Ansible losing configuration on the old VM is not an Ansible bug. The new machine needs to be reconfigured. Conversely, if Ansible changes a cloud tag and Terraform reverts it to the old value, that is likely **same-object conflict**. Picking the right owner clarifies which side to fix.

## 10. Practical Scenarios

**Scenario 1.** Terraform creates two EC2 instances; after apply, Ansible needs their IPs. The team wants Ansible to read `terraform.tfstate` directly. What do you recommend?

> **Hint:** Declare a typed, tightly scoped output (hostname + IP), fetch it via `terraform output -json <output_name>`, and validate the JSON as inventory. State may contain secrets or unnecessary metadata and should not be shared raw.

**Scenario 2.** Both Terraform `user_data` and an Ansible role create `/etc/nginx/sites-available/default`. Whenever an EC2 instance is replaced, Nginx config changes unexpectedly. How do you fix it?

> **Hint:** Assign Nginx files and service ownership to Ansible. Remove application configuration from `user_data` where responsibilities overlap; Terraform should only bootstrap prerequisites needed for Ansible to connect.

**Scenario 3.** A machine is replaced by Terraform and gets a new IP, yet the pipeline uses `.generated/inventory.json` from the previous run. What is the risk?

> **Hint:** Ansible may connect to the wrong machine, fail trying to reach an invalid IP, or miss the new machine. Regenerate inventory from outputs after apply and verify the host list before running.

**Scenario 4.** A team wants to use `community.aws.ec2_instance` in Ansible to change the instance type of an existing Terraform-managed VM. What could happen?

> **Hint:** Both tools act on the same resource. Subsequent `terraform plan` runs may detect differences and revert the configuration or replace the resource. By contract, instance type changes should be made in Terraform.

**Scenario 5.** `terraform output` is declared with `sensitive = true`; the team believes it can be printed to CI logs without anyone reading it. Is this correct?

> **Hint:** False. JSON export modes or reading state can still expose sensitive values. Do not pass secrets via inventory/output; use a secret manager or Vault with separate issuance permissions.

**Scenario 6.** A system uses autoscaling, spawning dozens of new VMs daily. Should you simply re-run Terraform to update inventory?

> **Hint:** Not necessarily. Terraform outputs may not list instances dynamically spawned by autoscaling if they are not direct Terraform resources. Consider dynamic inventory by cloud tags, image/agent bootstrap, and suitable host lifecycle workflows.

**Scenario 7.** Terraform creates a Kubernetes Deployment and Ansible also runs a module updating that Deployment's image. After the next apply, the image reverts to the old version. How do you fix it?

> **Hint:** Choose one tool to own the Deployment. Terraform can manage the cluster/IAM while handing Deployments to an application deployment tool; remove the Deployment definition from Terraform when transferring ownership and handle state carefully to avoid accidentally deleting the live object.

## 11. Pre-Flight Checklist for Combining Terraform and Ansible

| Check | Pass Criterion |
| --- | --- |
| Per-resource/attribute ownership table exists | Every object has a single source of truth. |
| Terraform outputs are restricted | Only hosts, IPs, groups, and required metadata; no secrets. |
| State and plans are protected | Proper backend/permissions, locking, and backup policies. |
| Inventory is generated after apply | No IP data from previous deployment cycles is reused. |
| Inventory is validated | `ansible-inventory --list`, `--list-hosts` show expected groups and host counts. |
| New machines meet Ansible connection requirements | SSH/agent, Python if needed, `become` permissions, and management network ready. |
| Roles manage only their own scope | Do not modify Terraform-owned instances/SGs/tags. |
| Canary and application verification in place | VM creation completion is not treated as app readiness. |
| Concurrency limits enforced | Prevent concurrent `terraform apply` or overlapping playbooks in the same environment. |
| Replacement/rollback plan exists | Clear steps to reconfigure new VMs and handle incomplete deployments. |
| Secrets separated per environment | Dev jobs lack prod keys; outputs/logs do not leak secrets. |

## 12. Key Principles to Remember

1. **Terraform owns cloud resource lifecycles; Ansible owns in-host configuration** is a simple, effective boundary for many projects; document exceptions explicitly if any exist.
2. **Terraform outputs are a data contract**: export a minimal JSON inventory, regenerate after apply, and never parse full state files just to find IPs.
3. **Never let two tools modify the same object**: overlapping `user_data`/provisioners and roles, Ansible cloud modules editing Terraform-managed resources, or two tools managing one Kubernetes Deployment all cause drift.
4. **Automate in stages**: review Terraform plan, apply, export inventory, validate targets, run Ansible canary, verify, and only then expand.
5. **Protect secrets and access independently**: Terraform output is not a vault; Ansible Vault does not replace IAM, SSH, CI permissions, or runtime security.
6. **Choose inventory strategy based on infrastructure lifecycle**: static exports fit relatively stable hosts; autoscaling and dynamic containers may require dynamic inventory or alternative deployment methods.

References: [Terraform — Output values](https://developer.hashicorp.com/terraform/language/values/outputs), [Terraform — Command: output](https://developer.hashicorp.com/terraform/cli/commands/output), [Terraform — State and sensitive data](https://developer.hashicorp.com/terraform/language/state/sensitive-data), [Ansible — How to build your inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html), [Ansible — Using dynamic inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_dynamic_inventory.html), [Ansible — Playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_intro.html).
