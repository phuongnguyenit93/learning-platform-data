# Using Cloud Collections and Authenticating with Least Privilege

> **Chapter:** Cloud and containers  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible through inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, pre-run change validation, and consistent multi-host operations.

## 1. Scenario and Objectives

A DevOps team uses Ansible to configure Linux servers, install Java applications, and manage Windows hosts. When moving systems to the cloud, the team also needs tasks such as **querying VMs by tag, managing networks, retrieving resource metadata, and deploying Kubernetes workloads**. These tasks do not necessarily execute on target machines via SSH or WinRM: many operations are performed via **cloud APIs from the controller**.

The team may use the same playbooks across lab and production, but identities and access permissions must stay separated. If a job only needs to list EC2 instances to build an inventory, granting create/delete permissions is overly broad. If a pipeline shares production credentials across all jobs, a misconfigured playbook could impact resources outside its intended scope.

This lesson addresses two closely related questions:

1. **How do you use cloud collections?** Find the right collection/plugin FQCN, install dependencies, place API tasks in the right execution location, and combine dynamic inventory with host configuration.
2. **How do you authenticate with least privilege?** Choose the automation identity, scope APIs/resources/regions/projects, prefer short-lived credentials, protect secrets, and verify effective permissions before running.

After this lesson, you will be able to:

- Distinguish cloud collections, cloud API modules, dynamic inventory plugins, and connection plugins.
- Write a `requirements.yml` and a playbook querying AWS resources using `amazon.aws`.
- Build tag-based dynamic inventories without confusing **inventory filtering** with **IAM access control**.
- Select appropriate credential sources for developers and CI, favoring roles/federation over long-lived access keys.
- Analyze a read-only IAM example and extend the principles to Azure RBAC, Google Cloud IAM, and Kubernetes RBAC.
- Combine Vault, secret managers, pre-change checks, and small-scope rollouts.
- Diagnose errors originating from collections, SDKs, tokens, authorization, regions, and execution environments.

Throughout the examples, **AWS EC2 in region `ap-southeast-1`** is used, performing read-only queries to practice safe governance. Account/profile names, tags, and hosts are illustrative; substitute your organization's values when applying.

## 2. Where Do Cloud Collections Fit in Ansible Architecture?

An Ansible collection is a package with a namespace and collection name containing components such as modules, plugins, roles, and documentation. Cloud collections provide components that communicate with cloud provider or container platform APIs.

| Component | How It Is Used | Example | Where Does It Primarily Execute? |
|---|---|---|---|
| **Cloud API module** | Task in a playbook | `amazon.aws.ec2_instance_info` | Usually on the controller or execution environment with the SDK |
| **Dynamic inventory plugin** | Inventory config file loaded by Ansible at runtime | `amazon.aws.aws_ec2` | Controller, when querying the host list |
| **Connection plugin** | How Ansible connects to discovered machines | `ssh`, `winrm` (depending on platform and config) | Controller opens session to target host |
| **Kubernetes module** | Calls Kubernetes API | `kubernetes.core.k8s_info` | Machine executing the module with kubeconfig/credentials |
| **Role** | Packages a task sequence with stable inputs | `namespace.collection.role_name` | Depends on tasks inside the role |

Note the name **WinRM**: when managing Windows, `ansible_connection` is typically `winrm`. Do not invent an FQCN like `ansible.builtin.winrm` if that plugin does not exist. **An FQCN must be an actual component name present in a collection**, not guessed from a provider's name.

Common collections:

| Platform | Collection | Example Components |
|---|---|---|
| Amazon Web Services | `amazon.aws` | `amazon.aws.ec2_instance_info`, `amazon.aws.aws_ec2` |
| Additional AWS services | `community.aws` | Community modules for corresponding services |
| Microsoft Azure | `azure.azcollection` | `azure.azcollection.azure_rm_resourcegroup_info` |
| Google Cloud | `google.cloud` | GCP resource modules, depending on corresponding SDKs |
| Kubernetes | `kubernetes.core` | `kubernetes.core.k8s_info`, `kubernetes.core.k8s` |
| Docker Engine | `community.docker` | Modules for managing Docker containers/images |

Supported modules and versions can change across collection releases. Always check the documentation for **the exact installed version** rather than inferring syntax solely from module names.

### 2.1. FQCN identifies the component; it does not grant API permissions

A task like:

~~~yaml
- name: List EC2 instances
  amazon.aws.ec2_instance_info:
    region: ap-southeast-1
~~~

specifies namespace `amazon`, collection `aws`, and module `ec2_instance_info`. However, the FQCN **does not supply credentials**, grant `ec2:DescribeInstances` permission, or establish network connectivity to AWS. The SDK on the controller and a valid AWS identity must still be configured.

### 2.2. Separating two types of operations

~~~mermaid
flowchart TB
    C["Ansible controller / execution environment"] -->|"API + cloud credentials"| API["Cloud control-plane API"]
    API -->|"Describe instances/tags/IPs"| INV["Dynamic inventory plugin"]
    INV --> HOSTS["Host list for playbook"]
    C -->|"SSH or WinRM"| HOSTS
    API --> RESOURCE["Cloud resource operations via API modules"]
    SEC["IAM/RBAC/STS"] -->|"Enforce permissions at API"| API
~~~

**Control-plane layer:** tasks using cloud API modules to view or modify cloud resources. **Host configuration layer:** once IPs/hostnames are obtained, playbooks can connect via SSH/WinRM to install packages, render Jinja2 templates, and manage services on target machines.

Dynamic inventory helps discover hosts; it **does not replace SSH keys, WinRM credentials, or security groups/firewalls**. Conversely, successful SSH connectivity does not prove the controller has permission to call EC2 APIs.

## 3. Design Identities and Least Privilege Before Writing Playbooks

**Principle of least privilege:** grant only the required actions, on the appropriate resources, for the appropriate duration, to the specific job identity.

A suggested matrix:

| Job | Purpose | Identity | Recommended Cloud Permissions |
|---|---|---|---|
| Discover EC2 inventory | Read instances/tags/IPs | `ansible-discovery-lab` | Only minimal read APIs needed for inventory |
| Provision lab infra | Create instances and apply lab tags | `ansible-provision-lab` | Create/read/modify APIs scoped by region, resources, and conditions |
| Deploy config to existing machines | SSH/WinRM to hosts | `ansible-config-lab` | May **need no cloud API write permissions** |
| Inspect Kubernetes workloads | List pods in designated namespace | `ansible-k8s-audit` | RBAC `get`/`list` (and `watch` if needed) in namespace |
| Production job | Modify approved production resources | Dedicated prod identity | Only APIs/resources needed by the workflow, under approval process |

Separating identities between lab and production limits blast radius when a playbook or pipeline is misconfigured. Limiting hosts with `--limit` in Ansible **does not restrict which APIs the credentials can call**.

### 3.1. Four dimensions of permission control

1. **Action:** grant only `Describe`/`Get`/`List` if a job is read-only; do not grant delete or IAM management permissions.
2. **Scope:** account, subscription, project, namespace, region, resource group, resource ARN, or tags where supported.
3. **Time:** prefer short-lived credentials with expiration and revocation capability; avoid sharing static access keys across people.
4. **Conditions and additional guardrails:** role trust policies, workload identity, permission boundaries, organization/SCPs, network controls, audit logs, and approvals.

**Important limitation:** not all APIs support restricting permissions to a specific resource ARN or tag. For instance, `ec2:DescribeInstances` in AWS typically requires `Resource: "*"`. Tag filters in inventory only narrow **the results selected by the playbook**, not what the API caller is allowed to read. When strong isolation is required, use separate accounts/projects/subscriptions rather than relying on filters.

### 3.2. Choosing credential sources by execution environment

| Execution Location | Preferred Auth Source | Things to Verify |
|---|---|---|
| Developer laptop | SSO/federation and profile with read-only or scoped lab access | Identity, account, session expiry, region |
| CI/CD | Workload identity/OIDC bound to a scoped role or service principal | Trust policy restricted by repository, branch, environment, and audience |
| EC2 controller | IAM role attached to compute if appropriate | Instance profile permissions, IMDS, and audit |
| Automation Controller/AWX | Credential/identity of execution environment or secret manager | Job template, access controls, and credential lifecycle |
| Kubernetes controller | Workload identity via service account or cloud provider integration | Service account, namespace, trust, and cloud IAM scope |

For example, AWS can use **STS AssumeRole** or **OIDC federation** for temporary credentials. Azure offers **managed identities** or **federated service principals**; Google Cloud offers **Workload Identity Federation** and **service account impersonation**. These mechanisms reduce the need to store long-lived API keys.

Credentials **provisioned in an environment must be valid in the exact runtime where the module executes**. If a job runs inside an execution environment container, profiles and SDKs on a developer's laptop do not automatically appear inside the container.

## 4. AWS Example: Preparing the Collection and a Read-Only Identity

### 4.1. Project structure

~~~text
cloud-ansible/
├── requirements.yml
├── inventory/
│   └── lab.aws_ec2.yml
└── playbooks/
    └── discover-ec2.yml
~~~

The `requirements.yml` file declares the exact collection:

~~~yaml
# requirements.yml
---
collections:
  - name: amazon.aws
    version: "9.0.0"
~~~

**`9.0.0` is an illustrative version** showing how to pin versions; real projects must substitute a version tested against `ansible-core`, Python, boto3/botocore, and their support policy. The example version should not be assumed to be the latest release.

Install and inspect the collection on the controller:

~~~bash
ansible --version
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Inspect installed module documentation
ansible-doc -t module amazon.aws.ec2_instance_info

# Inspect inventory plugin documentation
ansible-doc -t inventory amazon.aws.aws_ec2
~~~

AWS cloud modules require the Python AWS SDK where the module executes, typically `boto3` and `botocore` on the controller/execution environment:

~~~bash
# Install into the exact Python environment running Ansible
python3 -m pip install boto3 botocore
~~~

If Ansible runs from a virtualenv or different container, running pip outside that environment will not fix import errors. Install dependencies in the exact execution environment. In production, pin versions and manage dependencies via manifests/image builds rather than installing manually on every run.

### 4.2. Verify the active AWS identity

Suppose the team has an AWS profile `ansible-lab-readonly` from centralized login or a preconfigured AssumeRole. From a Linux shell:

~~~bash
# Verify current account and role/identity
AWS_PROFILE=ansible-lab-readonly aws sts get-caller-identity
~~~

This command uses the AWS CLI and requires the CLI to be installed and the profile valid. The output returns the account ID and calling AWS identity ARN; while not a password, avoid exposing internal logs publicly if security policy restricts it.

A job running in the **wrong AWS account** may have valid syntax and credentials yet target unintended resources. Preflight checks should verify account, region, role, and job purpose before any mutating tasks.

**Never put access keys directly into playbooks** like `aws_access_key: AKIA...` or `aws_secret_key: ...`. Prefer the SDK credential chain using profiles, roles, or workload federation. If a managed secret key is unavoidable, inject it via a secret manager/credential facility with strict permissions and lifecycle, never hardcoding or printing to stdout.

### 4.3. Illustrative IAM policy for EC2 discovery jobs

An AWS policy for reading instance lists in a specific region might look like:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeEC2InOneRegion",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-southeast-1"
        }
      }
    }
  ]
}
~~~

This is an **example policy for a role needing only `DescribeInstances`**. It does not grant `RunInstances`, `TerminateInstances`, security group edits, or IAM management. `Resource: "*"` reflects the resource-level authorization support of this read API, not write access to every instance. The `aws:RequestedRegion` condition restricts the request region; other policies such as SCPs, permission boundaries, and identity-attached policies still determine effective permissions.

An inventory plugin may require additional permissions like `DescribeRegions` or other APIs if multi-region auto-discovery or extra features are enabled. **Do not grant those permissions out of habit**: run the exact use case, inspect missing permission errors, and expand scope minimally with justification.

**Note:** a policy does not assign itself to a role or define role trust. IAM administrators must attach the policy to the appropriate identity and restrict which principals/workloads may assume the role. For CI using OIDC, trust policy conditions `aud`/`sub` should be scoped to authorized repositories, branches, or environments.

## 5. Read-Only Playbook Calling a Cloud API

Create `playbooks/discover-ec2.yml`:

~~~yaml
# playbooks/discover-ec2.yml
---
- name: Query EC2 instances tagged lab
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    cloud_region: ap-southeast-1
    cloud_environment: lab

  tasks:
    - name: List EC2 instances by tag
      amazon.aws.ec2_instance_info:
        region: "{{ cloud_region }}"
        filters:
          "tag:Environment": "{{ cloud_environment }}"
      register: ec2_info
      changed_when: false

    - name: Print discovered instance IDs
      ansible.builtin.debug:
        msg: "{{ ec2_info.instances | map(attribute='instance_id') | list }}"
~~~

Run:

~~~bash
# Run on a controller with a valid read-only AWS profile
AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook playbooks/discover-ec2.yml
~~~

**Key points:**

- `hosts: localhost` and `connection: local` show that the AWS API task runs from the **controller**, without SSHing into EC2 instances.
- `amazon.aws.ec2_instance_info` is a **read-only** module retrieving data via API. `changed_when: false` explicitly expresses the lookup semantics.
- `filters` are passed to the API to select instances tagged `Environment=lab`, but filters **do not restrict the IAM permissions** of the identity.
- Region `ap-southeast-1` is explicitly specified to avoid calling an unintended default region.
- Only instance IDs are printed. Avoid printing the full response if metadata contains information the team does not want logged.
- If no instances are found, the result may be an empty list; that alone does not prove the API failed. Distinguish **zero results** from **AccessDenied**.

Cloud APIs have latency and post-change consistency can be eventual. Even though this example is read-only, provisioning or deletion playbooks need appropriate waits/retries and final state checks rather than assuming a single API response means all dependent resources are complete.

## 6. Dynamic Inventory: Discovering Cloud Machines by Tag

In cloud infrastructure, instance lists and IPs can change. Dynamic inventory plugins build the host list at runtime from APIs instead of storing static IPs.

Create `inventory/lab.aws_ec2.yml`:

~~~yaml
# inventory/lab.aws_ec2.yml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1

filters:
  "tag:Environment": lab

hostnames:
  - private-ip-address

keyed_groups:
  - key: tags.Environment
    prefix: env

compose:
  ansible_host: private_ip_address
~~~

The filename must match inventory plugin recognition rules (e.g., suffix `aws_ec2.yml`). This file assumes instances have private IPs and the controller can reach those IPs; in practice, a different hostname strategy may be chosen.

Inspect inventory:

~~~bash
AWS_PROFILE=ansible-lab-readonly \
  ansible-inventory -i inventory/lab.aws_ec2.yml --graph

AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook -i inventory/lab.aws_ec2.yml \
  playbooks/configure-linux.yml --list-hosts
~~~

`configure-linux.yml` is an **illustrative playbook for a later host-configuration step**, not created in this lesson. `--list-hosts` only lists machines a playbook would target; it does not run any tasks modifying systems.

A host discovered by the plugin still needs execution variables such as `ansible_user`, SSH private key/SSM or an appropriate connection mechanism, along with security groups/firewalls. Auto-generated group names from tags do not grant login permissions.

### 6.1. Tag filters are not security boundaries

If an IAM role can read EC2 across the whole region, an inventory file filtering `Environment=lab` does not prevent someone holding those credentials from calling another API to inspect non-lab instances. For resource modifications, IAM policies must constrain **the actual APIs and resources**; tag-based restrictions should only be relied upon when the AWS action supports corresponding condition/resource authorization.

Tags are a mechanism for **selecting and organizing resources**, not an access-control replacement for IAM. When isolation between lab and production is needed, separate roles/credentials and consider separate accounts/projects.

### 6.2. Combining two plays by responsibility

A workflow can include:

1. A `hosts: localhost` play using cloud modules to read or manage cloud resources.
2. A `hosts: env_lab` play using the discovered dynamic inventory to apply software configuration roles on machines.

Do not infer that every cloud module should run on managed nodes. Conversely, `ansible.builtin.package` or `ansible.builtin.template` for host configuration typically execute on target machines over SSH/WinRM. Calling cloud APIs from target machines requires credentials/SDKs to exist on those machines, which should generally be avoided without a clear architectural reason.

## 7. Extending to Azure, Google Cloud, and Kubernetes

The principle remains: **identify components by collection FQCN, execute where the SDK/credentials live, and constrain permissions at the platform API**.

| Platform | Collection and Example | Preferred Identity Source | Example Minimum Read Permission |
|---|---|---|---|
| **AWS** | `amazon.aws.ec2_instance_info` | IAM role, SSO, STS, OIDC federation | `ec2:DescribeInstances` in required region |
| **Azure** | `azure.azcollection.azure_rm_resourcegroup_info` | Managed identity or federated service principal | RBAC **Reader** scoped to the exact resource group/subscription needed |
| **Google Cloud** | `google.cloud` and corresponding Compute module | Workload Identity Federation, service account impersonation | Appropriate Compute read access, e.g., `roles/compute.viewer` at proper scope |
| **Kubernetes** | `kubernetes.core.k8s_info` | Service account/kubeconfig with short-lived token | Namespaced Role allowing `get`/`list` on required resource kinds |
| **Docker Engine** | `community.docker` | Managed socket/TLS identity | Restrict daemon access; Docker privileges carry very high impact on the host |

**Azure note:** RBAC Reader at the resource group level may still be broader than a single read module requires; if your organization requires tighter scoping, use a custom role with the needed actions and scope. On Google Cloud, project-level viewer can likewise be broad; evaluate and narrow it when needed.

### 7.1. Kubernetes: read-only Pod lookup example

Suppose the controller has the `kubernetes.core` collection, the Python Kubernetes client, and a kubeconfig permitting Pod reads only in the `lab` namespace:

~~~yaml
# playbooks/list-lab-pods.yml
---
- name: Query Pods in lab namespace
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: List Pods
      kubernetes.core.k8s_info:
        api_version: v1
        kind: Pod
        namespace: lab
      register: lab_pods
      changed_when: false

    - name: Print Pod names
      ansible.builtin.debug:
        msg: "{{ lab_pods.resources | map(attribute='metadata.name') | list }}"
~~~

The Kubernetes API decides whether the credential has permission to list Pods in that namespace. A kubeconfig with **cluster-admin** does not become least-privileged simply because the playbook specifies `namespace: lab`. To enforce least privilege, use namespaced Kubernetes Role/RoleBinding and a dedicated identity.

When running inside a cluster, use Workload Identity/a properly scoped service account. In CI, provision kubeconfig per policy, protect it, revoke it on lifecycle completion, and never commit it to Git.

### 7.2. Docker: the socket is a sensitive boundary

Modules in `community.docker` can connect to the Docker daemon over a local socket or TCP/TLS. Access to the Docker socket usually grants high-level control over containers and the host. Do not treat adding a user to the `docker` group as a simple "least-privilege" setup. Isolate runners by trust domain, restrict daemon endpoints, and consider orchestration platforms with explicit RBAC for multi-tenant needs.

## 8. Secret Management: Vault Protects Data, IAM Governs Permissions

In cloud automation, at least three categories of sensitive information must be distinguished:

| Information Type | Example | Protection/Control Method |
|---|---|---|
| Cloud identity of the job | AWS role, Azure federated principal | IAM/RBAC + trust policy, short-lived credentials |
| API secrets when federation is unavailable | API token, access key | Secret manager/credential store or Vault per policy, never in source code |
| Deployed application secrets | DB password, TLS private key | Ansible Vault or secret manager, restricted readers, no log exposure |

**Ansible Vault encrypts data stored in files**; it does not define AWS, Azure, or Kubernetes IAM policies. Encrypting an API credential with Vault does not reduce that account's permissions. Nor does Vault automatically rotate cloud secrets or protect plaintext once a module consumes the secret at runtime.

If a sensitive variable must live in the project:

~~~yaml
# Decrypted format shown for illustration only, DO NOT commit plaintext
cloud_monitoring_api_token: "<PLACEHOLDER_ONLY>"
~~~

create an encrypted file with:

~~~bash
ansible-vault create inventory/group_vars/all/vault.yml
~~~

Provide the Vault decryption password to the job via an authorized source (Vault ID/password client/credential manager). Avoid passing real credentials as inline strings in `--extra-vars` on the command line, since shell history, process logs, and job outputs can capture them. For tasks handling secrets, consider `no_log: true`, limit verbosity, and restrict access to artifacts/logs.

### 8.1. Prefer short-lived credentials for CI

Reference workflow for CI jobs calling cloud APIs:

~~~mermaid
flowchart LR
    CI["Authorized CI workflow"] -->|"OIDC token with claims"| IDP["Cloud identity provider / role trust"]
    IDP -->|"Short-lived credentials"| EE["Ansible execution environment"]
    EE -->|"API with IAM/RBAC"| CLOUD["Permitted cloud resources"]
    AUDIT["Audit logs"] <-->|"Record API calls"| CLOUD
~~~

Trust policies must verify the expected issuer, audience, repository/project, branch, or environment and grant only the required role. Do not give every workflow production privileges just because they share a repository. Once the job finishes, short-lived credentials expire per configured lifetime; still control logs, caches, runners, and artifact access.

**Do not copy a production credential into staging** just to make commands "run easier." Provision environment-specific roles and verify role/account before running.

## 9. Pre-Change Checks and Consistent Multi-Host Operations

In the cloud, a playbook can create billable resources, update networking, or delete data. Controls must be applied before taking action.

### 9.1. Sequence before calling mutating modules

1. **Verify sources:** pin Ansible/collection/SDK versions and read documentation for the exact FQCN module you plan to use.
2. **Verify identity:** account/subscription/project, role, region, namespace, and execution environment.
3. **Verify scope:** use `--list-hosts` or `*_info` modules to inspect potentially affected resources; verify tags/IDs explicitly.
4. **Preview expected mode:** run `--syntax-check` and `--check --diff` where modules support them; carefully inspect parameters, defaults, and resource deletion or replacement notices.
5. **Test small:** run in a lab account/project and on a confirmed canary target; monitor APIs/logs and final state.
6. **Expand under control:** deploy in batches with approvals, a rollback plan, and monitoring. Do not rely solely on an API success code while a resource is still transitioning.

Preflight example:

~~~bash
# Neither creates nor deletes resources
AWS_PROFILE=ansible-lab-readonly aws sts get-caller-identity

AWS_PROFILE=ansible-lab-readonly \
  ansible-playbook playbooks/discover-ec2.yml --syntax-check

AWS_PROFILE=ansible-lab-readonly \
  ansible-inventory -i inventory/lab.aws_ec2.yml --graph
~~~

**Limitations of `--check`:** not every cloud module supports check mode completely. Some tasks will be skipped or only partially simulated; some infrastructure changes depend on live API state and must be run for real in a test environment to verify. **`--diff` can expose sensitive configuration**, so protect log outputs and avoid applying it indiscriminately where secrets appear.

### 9.2. Idempotence does not mean risk-free

Declarative Ansible modules generally try to maintain desired state, yet:

- A misconfigured desired state will still faithfully modify or delete resources according to that wrong intent.
- Cloud APIs have eventual consistency, quotas, rate limits, and transient errors.
- Wrong tags, resource IDs, accounts/regions, or scopes can direct operations at unintended resources.
- Dependent resources may require ordering and readiness checks.
- Re-runs may detect drift and actively alter state.

Therefore, use stable resource names, ownership tags, explicit dependencies, idempotent modules, conditional API retries, and post-change monitoring. For deletion/destruction operations, apply dedicated approval workflows and cloud provider protections.

### 9.3. Separating cloud management playbooks from host configuration

A practical flow:

~~~text
Controller with read-only IAM
    |
    +--> amazon.aws.aws_ec2  (find instances by tag)
                  |
                  v
           dynamic inventory
                  |
                  v
        SSH/WinRM to target machines
                  |
                  v
       roles: install packages, templates,
       configure services, verify status
~~~

If tasks only need to install packages inside existing machines, the job can use read-only dynamic inventory and separate SSH/WinRM credentials, **with no `ec2:TerminateInstances` or `Create` permissions**. This separates cloud API permissions from host-level permissions.

## 10. Troubleshooting Common Errors

| Symptom | Typical Cause | Priority Checks |
|---|---|---|
| `couldn't resolve module/action` | Collection not installed, wrong path, non-existent FQCN | `ansible-galaxy collection list`, `ansible-doc`, and requirements |
| `No module named boto3/botocore` | SDK missing in executing Python environment | Ansible Python path, execution environment, dependency pin |
| `Unable to locate credentials` | SDK cannot find profile/role/token | Credential source, `AWS_PROFILE`, IAM role, CI federation |
| `ExpiredToken` or session timeout | Short-lived credential expired | Re-authenticate / issue new session for the proper role; avoid extending keys arbitrarily |
| `AccessDenied`/`UnauthorizedOperation` | IAM missing action, trust/scope/condition, SCP deny | Verify active identity, action, region, resource, and policies |
| Empty inventory without error | Wrong region/tags, no matching resources, or plugin config | Region name, filters, tag fields, account source |
| Inventory finds host but SSH fails | Private IP unreachable, missing key, or firewall blocking | Routing, security group, `ansible_user`, connection vars |
| Task ran against production account | Wrong credential/profile, missing identity check | `sts get-caller-identity` and account guardrails |
| Kube API returns `Forbidden` | RBAC role/service account lacks permissions | Namespace, verb, resource, kubeconfig identity |
| Azure/GCP authorization fails | Wrong RBAC/IAM scope or expired token | Tenant/subscription/project, principal, and role binding |
| Docker module cannot reach daemon | Wrong socket/TLS endpoint or daemon permissions | Docker endpoint, certificates, and process permissions |
| Check mode "succeeds" but real run fails | Incomplete module simulation or runtime API dependencies | Test in lab, inspect logs, verify live state |
| Newly created resource missing from inventory | API/propagation delay, tags not yet applied | Bounded wait/retry, verify region/tags and state |

### 10.1. Identifying which layer failed

~~~mermaid
flowchart TD
    A["Playbook calling cloud API failed"] --> B{"Module FQCN resolved?"}
    B -->|No| C["Collection/SDK/version/path"]
    B -->|Yes| D{"Valid identity present?"}
    D -->|No| E["Profile/role/federation/token"]
    D -->|Yes| F{"API call authorized?"}
    F -->|No| G["IAM/RBAC/trust/scope/condition"]
    F -->|Yes| H{"Correct account/region/resource?"}
    H -->|No| I["Inventory/tag/ID/region"]
    H -->|Yes| J["API response, quota, dependency, eventual consistency"]
~~~

Do not resolve `AccessDenied` by immediately attaching `AdministratorAccess` or `Owner`. Identify the specific denied action, organization-level deny policies, resource scope, and trust policy conditions. Privilege expansion requires justification, an owner, testing, and a review plan.

## 11. Hands-On Exercise: Read-Only Cloud Discovery

**Scenario:** The team has a lab AWS account containing multiple EC2 instances in `ap-southeast-1`. Some instances carry `Environment=lab` and some carry `Environment=production`. The team wants Ansible only to **list** lab instances and build a dynamic inventory for subsequent host configuration.

### Tasks

1. Create directory structure `cloud-ansible/` and `requirements.yml` containing only truly needed collections.
2. Install `amazon.aws` and the AWS SDK into the right execution environment; verify `ansible-doc` finds `ec2_instance_info` and `aws_ec2`.
3. Prepare a profile/role `ansible-lab-readonly` issued short-lived credentials. Verify identity with `aws sts get-caller-identity`; do not put real access keys in the repository.
4. Design an IAM policy granting only the required read API. Explain why `ec2:DescribeInstances` uses `Resource: "*"` and why tag filters are not permission boundaries.
5. Write `playbooks/discover-ec2.yml` querying EC2 by `Environment=lab` in a single region and print only the instance IDs.
6. Write `inventory/lab.aws_ec2.yml` grouping by tag and using private IPs when the controller has routing to the VPC.
7. Validate inventory with `ansible-inventory --graph` and explain why a discovered host is not guaranteed to be reachable via SSH/WinRM.
8. Suppose CI needs the same job: propose how to obtain short-lived credentials via OIDC/AssumeRole with trust scoped to project/branch/environment.
9. Create a controlled `AccessDenied` scenario using a role without `DescribeInstances`. Describe how to pinpoint the missing action without granting account-wide write access.
10. Design an extension to Kubernetes: allow a service account only to read Pods in the `lab` namespace. Compare Kubernetes Role/RoleBinding with AWS IAM.
11. Build a checklist required before another job is permitted to create/delete resources: account, resource ID, tags, role, approval, check mode, canary, and rollback.

### Self-Check Questions

- Why should boto3/botocore be installed in the execution environment rather than by default on EC2 managed nodes?
- What is the difference between `amazon.aws.ec2_instance_info` and `amazon.aws.aws_ec2`?
- Does an inventory file filtering tag `lab` prevent an IAM role from reading production EC2 instances in the same region?
- Why does an account running Linux configuration over SSH not necessarily need `ec2:TerminateInstances` permission?
- Vault encrypts passwords, so why must you still design IAM policies?
- If `--check` does not sufficiently support cloud modules, how do you verify before production?

**Completion criteria:** Cloud modules execute read-only on the controller; AWS account/region are accurate; permissions match purpose; inventory selects only lab hosts; SDK/auth/IAM errors are distinguished; no real access keys or credentials are stored in YAML/console; a pre-change verification plan exists.

## 12. Key Takeaways

**Cloud collections** enable Ansible to use FQCNs to access AWS, Azure, Google Cloud, Kubernetes, or Docker APIs. Cloud API modules typically run from a controller/execution environment equipped with SDKs and authentication sources; dynamic inventory turns API results into host lists, and connection plugins then use SSH/WinRM if OS configuration is required.

**Least privilege** starts with the job identity: right actions, account/project/region/resource scope, conditions, and duration. Favor roles, managed identities, or OIDC federation for short-lived credentials; use Ansible Vault or a secret manager to protect remaining stored secrets, never treating encryption as a replacement for IAM/RBAC. Verify collection versions, active identity, inventory, and simulation capabilities, then test in a small environment before operating across many machines consistently.
