# Distinguishing Resource Provisioning from In-Host Configuration

When deploying an application to the cloud, one group of engineers needs to create networks, virtual machines, disks, firewalls, and load balancers; another group needs to install packages, create accounts, configure settings, and start services. Because these two groups of tasks often happen sequentially, they are easily lumped together under "infrastructure deployment", yet they have **their own targets, lifecycles, verification methods, and risks**.

This lesson belongs to the **Cloud and Containers** chapter in the Ansible infrastructure configuration management track. The focus is distinguishing:

- **Provisioning:** creating, modifying, or deleting resources such as VMs, VPCs/subnets, security groups, load balancers, block storage, Kubernetes clusters, and certain managed cloud services.
- **Configuration management:** bringing the OS and software on an existing host to the desired state: users, packages, files, services, permissions, and application configurations.
- **Container packaging and operations:** building images containing the application, standardizing the host/runtime, and deploying images through an orchestration platform.

Ansible can participate in **all three** via inventories, playbooks, modules, roles, and collections. This distinction is about **the responsibility of the operation**, not a rule saying "tool A only creates VMs, tool B only installs software." Understanding the boundary properly helps split code, manage secrets via Vault, choose inventories, and verify changes before operating across many machines.

## 1. Two State Layers of a Cloud Server

A virtual machine has at least two state layers to manage:

| Layer | Controlled Targets | Questions to Answer |
| --- | --- | --- |
| **Cloud resources** | VM, CPU/RAM, base image, subnet, IP, disks, security groups, identity | "Does the machine exist in the right place, with the right size, connectivity, and permissions?" |
| **OS inside the VM** | Packages, users/groups, files, applications, services, OS firewall, certificates | "Is the machine standardized to run the workload?" |

For example, a Linux machine serving an API:

**At the provisioning layer**, we create a VM in a private subnet, attach a security group opening only required ports, provision disks with the right capacity, and set ownership/environment tags.

**At the configuration layer**, we install the runtime, create a least-privilege service account, render configuration files with Jinja2, ensure the systemd service is running, and verify the API via an internal endpoint.

```mermaid
flowchart TD
    A["API deployment request"] --> B["Provisioning"]
    B --> C["Network / firewall / VM / disk / IP"]
    C --> D["Machine exists with management path"]
    D --> E["Bootstrap SSH/WinRM"]
    E --> F["Configuration management"]
    F --> G["Package / user / file / service"]
    G --> H["Health check and put into service"]
```

**Bootstrap** is the phase bridging the two layers: the newly created machine must satisfy the prerequisites for Ansible to connect and execute modules, such as working SSH/WinRM, a valid account, and a compatible Python on Linux.

## 2. Separating by Target and Control Interface

| Criterion | Provisioning | Configuration management |
| --- | --- | --- |
| Target | Cloud/hypervisor resources, platform resources | OS, middleware, files, and services inside the guest |
| Interface | Cloud API, hypervisor API, platform API | SSH/WinRM, modules running on host, service APIs |
| Sample operations | Create VM, attach disk, change subnet, open security group | Install package, render template, manage service |
| Timing | Initial creation, scaling, architecture changes, resource destruction | Bootstrap, upgrades, config patching, routine operations |
| Risks | Accidentally deleting VM/disk, changing IP, opening wrong rules, increasing cost | Restarting at the wrong time, wrong file permissions, broken config, leaking secrets |
| Verification | Compare declared state against actual resources via API | Check host state and expected module changes |

Some requests sound similar yet belong to different layers:

- "Open TCP 443 on the **VPC security group**" is cloud resource management.
- "Allow TCP 443 on **firewalld or Windows Firewall inside the VM**" is OS configuration.
- "Have Nginx listen on port 443 and use a certificate" is service configuration.
- "Create listener 443 on the **cloud load balancer**" is cloud resource management.

The same network port may need to be declared at multiple layers. Opening one layer does not prove the application is already reachable.

## 3. Role of Ansible and IaC Tools

A familiar pattern is using Terraform/OpenTofu or an equivalent Infrastructure as Code (IaC) tool to manage networks and VMs, followed by Ansible managing configuration inside the hosts.

```mermaid
flowchart LR
    A["IaC: describe resources"] --> B["Cloud API: VM + network + disk"]
    B --> C["Host addresses and metadata"]
    C --> D["Inventory"]
    D --> E["Ansible roles: guest configuration"]
    E --> F["Health check"]
```

However, Ansible also has collections dedicated to calling cloud APIs, such as `amazon.aws`, `azure.azcollection`, or `google.cloud`. When an Ansible playbook calls an API to create a VM, that is still **provisioning**. When the same playbook uses `ansible.builtin.package` to install a package inside the guest, that is **configuration management**.

This distinction matters more than the tool name. You should clarify:

1. Who owns the **resource lifecycle** of VMs/networks/disks?
2. Who is responsible for **bringing guest configuration to the desired state**?
3. Which source of truth is used to detect manual modifications (*drift*)?
4. How are cloud API credentials and SSH/WinRM credentials scoped and separated?
5. When resources are replaced, who updates the inventory or provides dynamic inventory?

Avoid letting two tools manage the same attribute without a clear contract. For example, Terraform and an Ansible playbook both updating the same security group with two different rule sets will easily cause them to "overwrite" each other.

## 4. Example Workflow: Provision Two VMs, Then Configure with Ansible

Suppose the staging API team needs two Linux VMs in a private subnet. Creating the VMs and network is one phase; applying OS configuration is another phase.

### 4.1. Phase A — Create Cloud Resources

The provisioning tool is responsible for:

- Selecting an approved image and VM size.
- Placing the VMs in the appropriate subnet and zone.
- Configuring security groups, identity/role, disks, and tags.
- Providing an access address for the management system.
- Exporting host information for the configuration phase to consume.

The HCL snippet below illustrates an AWS VM. This is an **excerpt**, not a standalone runnable Terraform file: a real project must configure providers, variables, subnets, security groups, access policies, and state.

```hcl
resource "aws_instance" "api" {
  ami                    = var.approved_ami_id
  instance_type          = var.api_instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [var.api_security_group_id]

  tags = {
    Name        = "staging-api-01"
    Environment = "staging"
    Role        = "api"
    ManagedBy   = "iac"
  }
}

output "api_private_ip" {
  value = aws_instance.api.private_ip
}
```

The code above represents a **cloud resource state change**. It has not installed the application, created configuration files, or ensured the API process is running.

If two VMs are needed, the IaC project can use an appropriate resource iteration mechanism and output a list of IPs. The Ansible phase only starts once outputs are available and the hosts meet connectivity requirements.

### 4.2. Phase B — Create Inventory and Environment Variables

The following inventory example uses two IPs from the documentation address range; **they are not live host addresses**.

**`inventories/staging/hosts.yml`**

```yaml
---
all:
  children:
    api:
      hosts:
        staging-api-01:
          ansible_host: 192.0.2.21
        staging-api-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: automation
```

**`inventories/staging/group_vars/api.yml`**

```yaml
---
api_service_name: demo-api
api_listen_port: 8080
api_log_level: info
api_config_dir: /etc/demo-api
```

`ansible_host` points to an address the controller can actually reach. In a private subnet, this may require a VPN, bastion, or a controller located in the same network. Do not assume that because a VM has a private IP, the controller can automatically SSH to it.

For autoscaling environments, VM information can change continuously. In that case, use **dynamic inventory from the cloud API** or a controlled inventory synchronization workflow instead of manually copying IPs and forgetting to update them when VMs are replaced.

### 4.3. Phase C — Configure the Guest with an Ansible Role

Project structure:

```text
config-automation/
├── ansible.cfg
├── playbooks/
│   └── configure-api.yml
├── inventories/
│   └── staging/
│       ├── hosts.yml
│       └── group_vars/
│           └── api.yml
└── roles/
    └── api_base/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        └── templates/
            └── api.conf.j2
```

**`ansible.cfg`**

```ini
[defaults]
roles_path = ./roles
```

**`roles/api_base/defaults/main.yml`**

```yaml
---
api_service_name: demo-api
api_listen_port: 8080
api_log_level: info
api_config_dir: /etc/demo-api
```

**`roles/api_base/tasks/main.yml`**

```yaml
---
- name: Validate configuration parameters
  ansible.builtin.assert:
    that:
      - api_listen_port | int >= 1
      - api_listen_port | int <= 65535
      - api_config_dir is string
      - api_config_dir | length > 1
    fail_msg: "Invalid API configuration input"

- name: Create configuration directory
  ansible.builtin.file:
    path: "{{ api_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render configuration file
  ansible.builtin.template:
    src: api.conf.j2
    dest: "{{ api_config_dir }}/api.conf"
    owner: root
    group: root
    mode: "0644"
```

**`roles/api_base/templates/api.conf.j2`**

```jinja2
name = {{ api_service_name }}
listen_port = {{ api_listen_port }}
log_level = {{ api_log_level }}
```

**`playbooks/configure-api.yml`**

```yaml
---
- name: Standardize API configuration on staging machines
  hosts: api
  become: true
  gather_facts: true
  serial: 1

  roles:
    - role: api_base
```

These tasks create **a directory and file inside the guest OS**; they do not change the number of VMs, subnets, or security groups.

The example does not install or run an actual `demo-api` service because no specific package/executable is provided. In a real project, you can extend the role with `ansible.builtin.package`, `ansible.builtin.user`, `ansible.builtin.systemd_service`, handlers, and health checks.

### 4.4. Pre-Apply Verification

From the `config-automation/` root directory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --check --diff --limit staging-api-01
```

`--list-hosts` and `--syntax-check` do not deploy anything themselves. `--check --diff` may require host connectivity/privileges and only simulates within what each module supports. With documentation IPs, the connection step will not succeed.

After replacing them with real lab hosts and obtaining proper access, you can run it for real on a single machine:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-api.yml --limit staging-api-01
```

**Credential boundary:** creating VMs requires cloud API permissions. Configuring the OS requires SSH/WinRM and `become` or an equivalent privilege escalation mechanism. The two credential types should have separate permissions and lifecycles.

## 5. Bootstrap: The Critical Bridge Step

A newly created VM might not yet meet the requirements for Ansible to run modules:

- SSH/WinRM is not running yet or not reachable through routing/firewall rules.
- Management accounts/keys have not been provisioned yet.
- The Linux image lacks an Ansible-compatible Python.
- Cloud-init or the package manager is still running, keeping the package manager locked.
- DNS, hostname, or CA trust is not ready yet.

**Bootstrap** brings the host to a manageable state. It can be performed via a standard image, cloud-init/user data during VM creation, or an organization-approved machine standardization mechanism.

```mermaid
flowchart LR
    A["Create VM"] --> B["Image / cloud-init bootstrap"]
    B --> C["SSH or WinRM ready"]
    C --> D["Ansible role"]
    D --> E["Health check"]
```

Do not put all system configuration logic into a very long user-data script. That makes it hard to test and update independently, hard to preview changes, and hard to recover a single step. Reserve bootstrap for minimal prerequisites, then move frequently changing configuration into roles/playbooks.

On minimal Linux lacking Python, `ansible.builtin.raw` can be used for an OS-appropriate bootstrap command. The `raw` module has limitations regarding idempotency and check mode compared to state-based modules, so use it only where necessary.

**Security note:** avoid putting passwords, private keys, or tokens into unprotected user data; bootstrap data may be stored in metadata/control plane or logs depending on the platform.

## 6. When a Single Request Has Two Phases

Not every task sits strictly in one layer. Some requests involve a chain of operations:

| Requirement | Provisioning Part | Configuration Part |
| --- | --- | --- |
| Provision data disk | Create and attach cloud volume | Partition/filesystem, mount, OS permissions |
| Provide web service | Create VM/LB/network | Install Nginx/app, configure service, certificates |
| Provision database environment | Create managed database instance | Create schema, DB roles, permissions, and migrations |
| Open connectivity to service | Security group, route, listener | OS firewall, bind address, application |
| Increase processing capacity | Increase VM count/size | Ensure new VMs have configuration/application |
| Kubernetes cluster | Create cluster and node pools | Deploy workloads and policies via Kubernetes API |

For example, attaching a volume does not mean the application can immediately use the disk. The guest still has to recognize the device, create a filesystem if appropriate, and mount it. Conversely, formatting a disk must follow data requirements and verify the target device to avoid wiping real data.

Similarly, Terraform reporting a VM as `running` does not prove the application endpoint is ready. Post-configuration must include process/service checks and business health checks.

## 7. How Does the Boundary Shift When Containers Enter the Picture?

In a containerized system, two additional layers appear:

1. **Image:** the application components and dependencies packaged at build time.
2. **Runtime/orchestrator:** how the image is run, volumes attached, config/secrets injected, networks exposed, scaled, and readiness checked.

```mermaid
flowchart TD
    A["IaC creates VM or cluster"] --> B["Configure host / runtime"]
    C["Dockerfile + source"] --> D["Build image"]
    D --> E["Registry: image by tag/digest"]
    B --> F["Container runtime / scheduler"]
    E --> F
    F --> G["Workload and health check"]
```

A common mistake is SSHing/execing into a running container to install packages, edit files, or drop in new application code. Such changes can be **lost when the container is recreated**. For reproducible deployments:

- Need to add libraries, application code, or files inside the image → modify source/Dockerfile, build, and release a **new image**.
- Need to change environment variables, external config, secrets, or volumes → update the workload definition and configuration injection mechanism.
- Need to change the kernel, host runtime, or physical disks → manage the **host/platform**, potentially with IaC and Ansible roles.
- Need to change replica counts or Kubernetes policies → manage via the **Kubernetes API** or GitOps tools.

In containers, software is usually not managed by systemd **inside each container**. The main process is managed by the runtime/scheduler. Ansible operations with systemd remain valuable on the **Linux host** if you directly operate that host.

## 8. Example: Building an Image Instead of Editing a Running Container

A minimal example:

```text
container-demo/
├── Dockerfile
└── public/
    └── index.html
```

**`Dockerfile`**

```dockerfile
FROM nginx:stable-alpine
COPY public/ /usr/share/nginx/html/
```

**`public/index.html`**

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Sample App</title></head>
  <body><h1>Application packaged in an image</h1></body>
</html>
```

On a test machine with Docker:

```bash
docker build -t example-web:1.0.0 .
docker run --rm -p 127.0.0.1:8080:80 example-web:1.0.0
```

Changing the HTML content means building and deploying a **new image**. There is no need to use Ansible to copy `index.html` into the ephemeral filesystem of a running container.

The example uses the `stable-alpine` base tag for illustration; this tag can change over time. In a production pipeline, pin base images by approved digest/version, test, scan for vulnerabilities, and manage immutable artifacts.

**Do not bake production secrets into images:** an image is typically distributed via a registry and may be used across multiple environments. Secrets should be passed at runtime through an approved secret management mechanism.

## 9. Ansible Remains Useful in Container Infrastructure

Ansible can be used to manage hosts running containers:

```yaml
---
- name: Prepare container data directory on host
  hosts: container_hosts
  become: true

  tasks:
    - name: Create data directory
      ansible.builtin.file:
        path: /srv/container-data
        state: directory
        owner: root
        group: root
        mode: "0750"
```

The task above acts on the **host filesystem**, not inside an image/container. When mounting a directory into a real workload, check the container process UID/GID, POSIX/SELinux/AppArmor permissions, and backup strategy.

Beyond host configuration, Ansible provides collections such as `community.docker` and `kubernetes.core` to work with container APIs or the Kubernetes API.

Example creating a Kubernetes ConfigMap (assuming the cluster and namespace already exist):

```yaml
---
- name: Declare ConfigMap for demo application
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Ensure ConfigMap has desired data
      kubernetes.core.k8s:
        state: present
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: example-web-config
            namespace: demo
          data:
            LOG_LEVEL: info
```

This lab requires the `kubernetes.core` collection, the Kubernetes Python library, and a kubeconfig/credentials with sufficient permissions where the module runs. The `demo` namespace must already exist.

The task **updates a Kubernetes resource via the API**, not a file inside a pod. If the application consumes ConfigMap values via environment variables, existing pods usually must be rolled out/recreated to pick up new values; updating the ConfigMap alone does not automatically change environment variables of running containers.

With managed Kubernetes, the cloud provider may own part of the OS/node lifecycle. Do not assume you should SSH into every node to apply roles if the managed service model does not support or require it.

## 10. Static vs. Dynamic Inventory When Resources Change

**Static inventory** is suitable when hosts rarely change and the list is managed and updated alongside provisioning.

**Dynamic inventory** is suitable when VMs appear/disappear due to autoscaling, or when you want to filter via cloud APIs by tag, region, account, and metadata.

```text
Cloud tag: Environment=staging, Role=api
                  |
                  v
       Dynamic inventory plugin
                  |
                  v
          Host group staging_api
                  |
                  v
             Ansible role
```

Dynamic inventory does not guarantee safety on its own. An overly broad filter can pull production into the host target set. You need to control API credentials, filter accurately by account/region/tag, exclude unavailable hosts, and inspect `--list-hosts`.

Cloud collections have inventory plugins with their own configurations; cross-check the plugin version and environment credential requirements. Do not copy configuration from one cloud provider and assume option names match another provider.

In autoscaling, you generally should not manually configure each replacement machine without an automated pipeline: you need a reliable bootstrap + configuration flow so replacement VMs can become ready to serve.

## 11. Separating Environment Values and Secrets by Layer

The same application may have:

| Configuration | Development | Staging | Production |
| --- | --- | --- | --- |
| VM count | 1 | 2 | Based on load demand |
| VM size | Small | Medium | Based on benchmark/SLO |
| API log level | debug | info | warning |
| Database endpoint | Dev DB | Staging DB | Production DB |
| DB access secret | Dev-specific | Staging-specific | Production-specific |
| Container replicas | 1 | 2 | Based on load level |

**VM count and size** are provisioning inputs. **Log level and endpoint** are configuration/runtime inputs. **Replicas** are resources at the orchestrator layer. **Secrets** must be stored and delivered via an appropriate secret management system.

In Ansible roles, use `defaults/main.yml` for shared low-precedence defaults and `group_vars`/`host_vars` for environment overrides.

Example:

**`roles/api_base/defaults/main.yml`**

```yaml
---
api_log_level: info
```

**`inventories/development/group_vars/api.yml`**

```yaml
---
api_log_level: debug
```

Fields such as database passwords, private keys, or API tokens should not have plaintext defaults in roles or inside images. Use **Ansible Vault**, a secret manager, workload identity, or runtime secret injection according to organizational policy.

Ansible Vault protects encrypted files at rest; **logs, diffs, rendered files on hosts, and workload permissions** still need to be controlled. For tasks handling secrets, consider `no_log: true` and enforce appropriate file permissions.

## 12. Idempotence and Drift at Each Layer

Both provisioning and configuration aim for desired state, but verification methods differ:

- At the cloud layer, IaC tools compare live resources via API against declarations and state. Changes may update in-place or force **replacement** of VMs/disks, depending on the attribute/provider.
- At the guest layer, Ansible modules are typically idempotent: if a file has the right content, a package is present, or a service is running, no change is needed.
- At the image layer, reproducibility relies on the Dockerfile, source, and built artifacts; assign immutable identifiers.
- In Kubernetes, workload desired state is managed via manifests/API and controllers reconcile state over time.

| Layer | Drift Example | How to Verify |
| --- | --- | --- |
| Cloud resource | Security group edited via console | Plan/reconcile provider API against IaC declarations |
| Guest OS | `/etc/demo-api/api.conf` edited manually | Ansible `template` with `--check --diff` |
| Container image | Tag points to different content than before | Pin image digest, inspect artifact |
| Kubernetes | Deployment replica count or image changed out-of-band | Reconcile manifests/GitOps against cluster state |

**An application returning an error is not necessarily caused by host misconfiguration.** Trace by layer: cloud resources → network/identity → bootstrap/connectivity → files/services → application health.

An Ansible task reporting `changed: false` does not prove all business requirements are met. For example, the file may be right while the service crashed, or the VM is running while unable to reach the database.

## 13. Coordinating Order and Permissions Across Phases

A reference pipeline:

```mermaid
flowchart TD
    A["Review change request"] --> B["Plan / check infrastructure"]
    B --> C["Apply provisioning"]
    C --> D["Export IPs / tags / inventory"]
    D --> E["Wait for bootstrap and connectivity"]
    E --> F["Ansible syntax-check and check/diff"]
    F --> G["Deploy to staging / single host"]
    G --> H{"Health passed?"}
    H -- "Yes" --> I["Roll out in batches"]
    H -- "No" --> J["Investigate and recover"]
```

Key points to watch:

1. **Do not run configuration too early.** A VM can report `running` before SSH/WinRM is operational.
2. **Do not assume IPs last forever.** Replacing a VM can change its address or host identity; inventory must be updated.
3. **Do not over-provision permissions.** Cloud API permissions, guest configuration permissions, and application secret permissions are distinct scopes.
4. **Do not change all of production at once.** Use batches/`serial`, `--limit`, health checks, and platform-appropriate rollout mechanisms.
5. **Do not treat check mode as a perfect simulation.** Modules and cloud APIs have limitations; test in a representative environment.
6. **Do not treat configuration rollback as data restore.** Reverting to an older image/role does not necessarily restore a database, filesystem, or deleted resources.

Steps affecting infrastructure and data must be verified before live execution according to organizational procedures.

## 14. Distinguishing Managed Services from Self-Managed Hosts

Cloud providers also offer managed databases, managed Kubernetes, serverless, and platform services. With a managed service, you may not own the underlying OS.

Examples:

- **Managed database:** provisioning creates the instance, network placement, storage, and policies; schemas/users/databases can be configured via DB APIs/clients, without SSHing into the database OS like a self-managed host.
- **Managed Kubernetes:** the cloud provides the control plane and part of the node lifecycle; workloads are managed via the Kubernetes API. Ansible roles on nodes should only be used when the platform model allows and genuinely requires it.
- **Serverless:** application configuration usually accompanies deployment artifacts/settings, environment variables, and IAM; there is no persistent VM for Ansible to configure packages on in the traditional way.

The right question is **"Who owns the OS and which API allows changing the desired state?"**, rather than "Everything running on the cloud needs Ansible to SSH into it."

## 15. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| VM appears in console but Ansible cannot connect | SSH/WinRM bootstrap, network, route, or identity not ready | Check image, access, firewall, and boot timing |
| IaC and Ansible repeatedly overwrite security group | Two tools own the same attribute | Assign a single source of truth for each resource |
| Port opened in OS but users still cannot reach it | Cloud security group/LB/routing misconfigured | Inspect multiple network layers |
| Stale inventory contains VMs replaced by autoscaling | Static list out of sync | Use dynamic inventory or controlled provisioning output |
| Ansible succeeds but app does not serve traffic | Service not started/reloaded/healthy or dependency not ready | Add handlers and readiness probes |
| Edited file inside container then lost data on restart | Change lived in ephemeral container layer | Build a new image or use managed config/volumes |
| Same image tag has different contents | Mutable tag | Pin digest and track artifacts |
| Secret leaked in user data, logs, or image | Secret mixed into unprotected data | Use Vault/secret manager and restrict outputs |
| Reverted old IaC code but data did not recover | Resource rollback does not automatically restore stateful data | Maintain separate backup and recovery plans |
| Minor cloud change triggers VM replacement | Attribute/provider requires replacement | Review plan, protect data, and approve change |

## 16. Hands-On Exercises

**Exercise 1 — Classify operations.** Classify the requests "create subnet", "open security group", "install Python", "create deploy user", "create Kubernetes cluster", "render ConfigMap", and "change replica count". For each operation, identify the target/API being modified.

**Exercise 2 — Connect provisioning to inventory.** Suppose the IaC tool outputs two documentation addresses `192.0.2.21` and `192.0.2.22`. Create a staging inventory group `api` and inspect it with `ansible-inventory --graph`. Do not attempt to connect to the illustrative IPs.

**Exercise 3 — Shared role.** Create the `api_base` role and `configure-api.yml` playbook as in section 4. Set default `api_listen_port: 8080`; only override `api_log_level` in development `group_vars`. Explain why the role does not need to know the cloud provider.

**Exercise 4 — Bootstrap.** List the prerequisites a new Linux VM needs before running Ansible modules. Map each prerequisite to image, network, identity, or guest OS.

**Exercise 5 — Image and container.** Build the Dockerfile from section 8 in your lab. Change the HTML and build a new version. Explain why building a new image is more reproducible than using `docker exec` to edit files in a running container.

**Exercise 6 — Drift across two layers.** Suppose a security group was edited manually, while `api.conf` inside the VM was edited to differ from the template. Name the verification tool and source of truth for each layer.

**Exercise 7 — Design a pipeline.** Build the sequence IaC review → provisioning → inventory update → wait for SSH → Ansible `--syntax-check`/`--check --diff` → staging rollout → health → batched production. Mark steps that could cause downtime or data loss.

### Self-Assessment Questions

1. Why are creating a VM and installing packages on that VM two different layers of work?
2. Can Ansible be used to provision cloud resources? What determines the nature of a task?
3. How does inventory connect provisioning with configuration?
4. Why is a VM reporting `running` not enough for Ansible to configure it successfully?
5. When autoscaling replaces a VM, what problems arise if static inventory is not updated?
6. Why is editing files directly inside a running container usually unsustainable?
7. When should you use an Ansible role on a host versus building a new image?
8. Why might a TCP port need to be configured at the cloud firewall, OS firewall, and application?
9. Why does `--check --diff` not replace a health check?
10. Does rolling back a role/container version automatically restore modified data?

## Key Takeaways

- **Provisioning** manages infrastructure resources; **configuration management** standardizes the OS and services inside the host.
- **Ansible can perform both**, but requires clear definition of source of truth, credentials, lifecycle, and per-layer verification.
- **Bootstrap and inventory** bridge newly provisioned machines with shared roles/playbooks.
- **In containers**, application changes are typically packaged into a new image; workload configuration should be managed via platform APIs rather than mutating running containers.
- **Verifying along the chain cloud API → connectivity → files/services → health**, combined with `--check --diff` and batched rollouts, enables safe and consistent multi-host operations.
