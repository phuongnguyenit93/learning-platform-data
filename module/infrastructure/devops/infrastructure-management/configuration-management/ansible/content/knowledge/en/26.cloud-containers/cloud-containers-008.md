# Controlling SDK Dependencies, Access Permissions, and Lab Resource Lifecycles

When using Ansible to manage clouds or containers, a playbook can be syntactically valid yet still fail due to **a missing Python SDK on the module execution machine**, **incompatible collection versions**, **insufficient account permissions**, **the wrong cloud account or Kubernetes context**, or **uncleaned lab resources**. These failures rarely stem from YAML syntax; they occur at the boundary between the automation runtime and platform APIs.

This lesson belongs to the **Cloud and Containers** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. The goal is to apply inventories, playbooks, modules, Jinja2 variables, roles/collections, Vault, and pre-change checks to establish a repeatable, least-privilege workflow managing the full lifecycle of lab resources.

After this lesson, you should be able to:

1. Identify **which machine runs each Ansible module** and which SDKs or libraries must be installed there.
2. Pin and verify **ansible-core, collections, and Python SDK** versions before execution.
3. Verify **identity, account/project/cluster scope, namespace, and least-privilege permissions**.
4. Create, verify, and delete **labeled lab resources** without impacting production data.
5. Collect **preflight, post-check, and cleanup** evidence while controlling secrets, costs, quotas, and orphaned resources.

## 1. Three Common Failure Layers in Cloud/Container Automation

Calling a cloud API via Ansible passes through multiple layers:

~~~mermaid
flowchart LR
    A[Playbook and inventory] --> B[Ansible collection / module]
    B --> C[Python SDK or HTTP/API client]
    C --> D[Credentials and API endpoint]
    D --> E[Cloud, Kubernetes, or Docker]
    E --> F[Managed resource]
~~~

Each layer has distinct failure modes and verification steps:

| Layer | Examples | Typical Error Signals | How to Verify |
| --- | --- | --- | --- |
| Ansible | **ansible-core**, Python interpreter | Module not found, wrong interpreter | **ansible-playbook --version**, inventory |
| Collection | **amazon.aws**, **kubernetes.core**, **community.docker** | Cannot resolve FQCN, unsupported option | **ansible-galaxy collection list**, **ansible-doc** |
| SDK/API client | **boto3/botocore**, Python **kubernetes** | **ModuleNotFoundError**, version conflicts | **python -m pip show**, module docs |
| Authentication | Cloud identity, kubeconfig, Docker socket | Unauthorized, AccessDenied, 401/403 | Verify identity and read-only API call |
| Authorization | IAM, Kubernetes RBAC, socket rights | Can read but cannot create/delete | Verify each required action/resource |
| Execution target | Cloud account, region, cluster/context | Created in wrong environment | Cross-check account/context/region before writes |
| Lifecycle | Owner, TTL, cleanup | Orphaned resources, billing, quota limits | Inventory/tags/labels, post-delete checks |

**Do not lump every error into "missing SDK."** A properly installed SDK still receives 403 if the account lacks permissions; a privileged account is still dangerous if the playbook targets the wrong cluster or region.

## 2. Identify Where Modules Run Before Installing SDKs

Not all Ansible modules execute on managed nodes. Cloud API control modules usually execute **on the control node or execution environment**, sending API requests over the network. Conversely, OS management modules run on managed nodes via their configured connection.

Examples:

| Task | Where Module Typically Runs | Key Dependencies to Check |
| --- | --- | --- |
| Create/read EC2 with **amazon.aws** | Control node/runner when using **hosts: localhost** | AWS collection, boto3/botocore, credentials, region, and IAM |
| Query Kubernetes with **kubernetes.core.k8s_info** | Control node/runner when running locally | Kubernetes collection, Python Kubernetes client, kubeconfig, RBAC |
| Manage Docker containers with **community.docker.docker_container** | Host chosen as Docker API client | Compatible collection, Docker API/socket, and exact module-required libraries |
| Install Docker engine on a VM | Managed VM when using OS modules | Python/modules on VM, package manager, and OS privileges |
| Configure inside a container via SSH/connection | Specific connection target | Target interpreter and privileges, depending on module |

**Do not assume every Docker module needs the Docker SDK for Python.** Some modules in **community.docker** include bundled API client code, while others carry different dependencies. Always check **Requirements** in **ansible-doc** for the specific module and installed collection version.

For cloud API playbooks on the control node, a standard pattern is:

~~~yaml
---
- name: Call API using libraries on control node
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Verify Python interpreter running Ansible
      ansible.builtin.debug:
        msg: "Python: {{ ansible_playbook_python }}"
~~~

Here, **ansible_playbook_python** is the Python running **ansible-playbook**. Setting the interpreter this way ensures SDKs are imported from the exact Python environment prepared by the operator. When using **delegate_to: localhost** inside a play targeting other hosts, still verify the delegated host's interpreter and variables; never assume a pip package installed on a target machine exists on the runner.

With containerized **Ansible Execution Environments**, SDKs must reside **inside the execution environment image**. Installing packages on a local laptop does not place them inside the container image.

## 3. Controlling Versions of Ansible, Collections, and Python SDKs

### 3.1. Three version tiers to record

- **ansible-core:** provides the executor, connection plugins, inventory, and execution mechanics.
- **Ansible collections:** distribute modules, plugins, roles, and platform integrations.
- **Python SDKs/libraries:** imported by corresponding modules when talking to APIs.

A newer collection version may require a different `ansible-core` and Python SDK version range than a previous one. Recording merely "Ansible installed" in deployment docs is insufficient.

Example **requirements.yml** ready to **fill in tested versions**:

~~~yaml
---
collections:
  - name: kubernetes.core
    version: "REPLACE_WITH_TESTED_VERSION"
  - name: amazon.aws
    version: "REPLACE_WITH_TESTED_VERSION"
  - name: community.docker
    version: "REPLACE_WITH_TESTED_VERSION"
~~~

The **REPLACE_WITH_TESTED_VERSION** strings are placeholders, **not valid installable versions**. Before running, substitute real versions verified compatible. If your project does not use AWS or Docker, omit unused collections to shrink the dependency footprint.

Similarly, a Python dependency manifest should list specific approved versions, following a template like:

~~~text
ansible-core==<tested-version>
kubernetes==<tested-version>
PyYAML==<tested-version>
boto3==<tested-version>
botocore==<tested-version>
~~~

This is an **illustrative template**, not a pip-ready file because angle brackets and placeholder text have not been replaced. In practice, maintain **valid pinned requirements or lockfiles**, resolved and tested in CI. Do not manually pair incompatible `boto3`/`botocore` releases; use a dependency resolver and cross-check against **amazon.aws** requirements.

### 3.2. Verifying the installed environment

After creating a virtual environment and installing from requirements **populated with valid versions**, check:

~~~bash
ansible-playbook --version
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s_info
ansible-doc -t module amazon.aws.ec2_instance_info

python -m pip show ansible-core kubernetes PyYAML boto3 botocore
python -c "import sys; print(sys.executable)"
~~~

**ansible-doc** commands show which options the installed module supports and its SDK requirements. If a playbook uses other FQCNs, inspect those exact FQCNs.

Projects can document verified versions in a matrix:

| Component | What to Record | Evidence |
| --- | --- | --- |
| Python | Version and interpreter path | **python --version**, **sys.executable** |
| ansible-core | Exact version | **ansible-playbook --version** |
| Collections | Name, version, install source | **ansible-galaxy collection list** |
| SDKs | Resolved packages/versions | Lockfile, **pip show**, CI logs |
| Platform APIs | Cluster/Kubernetes version, cloud region, Docker API version | Read-only API output, environment report |
| Execution environment | Immutable image digest/tag | Image digest and build pipeline |

**Version pinning** enables reproducibility, yet does not replace security patching. When upgrading versions, retest key modules, API permissions, and cleanup workflows.

## 4. Verifying Identity and Target Environment Before Mutating

A playbook can invoke the right API yet hit the wrong account or context. Therefore, preflight must confirm **who is executing** and **where operations will land**.

### 4.1. Cloud: account, region, and IAM

On AWS, verify identity via CLI tools configured in a trusted environment:

~~~bash
aws sts get-caller-identity
aws configure list
~~~

**get-caller-identity** identifies the current principal's account and ARN. **aws configure list** helps trace CLI configuration sources, though it does not guarantee a specific Ansible module uses identical credentials if module environment vars or profiles differ. Verify **profile, region, environment variables, and active identity inside Ansible steps** when needed.

Example read-only playbook querying EC2 instances by tag:

~~~yaml
---
- name: Query lab EC2 instances without modifying resources
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_region: "ap-southeast-1"

  tasks:
    - name: Verify allowed lab region
      ansible.builtin.assert:
        that:
          - lab_region == 'ap-southeast-1'

    - name: List instances carrying lab tag
      amazon.aws.ec2_instance_info:
        region: "{{ lab_region }}"
        filters:
          "tag:managed-by": "ansible-lab"
      register: lab_instances

    - name: Print only count of discovered instances
      ansible.builtin.debug:
        msg: "Lab instances: {{ lab_instances.instances | length }}"
~~~

This performs solely a **read-only query**. It requires an identity permitted to read EC2 instances, the SDK, and a compatible AWS collection. Account, region, and tags are illustrative; do not assume a returned count means no other lab resources exist outside the filter.

**IAM least privilege:** audit/read-only accounts need appropriate read access; create/modify/delete operations should use separate principals granted only required actions, resources, and conditions. **Describe**-style actions differ in resource-level authorization from create/delete actions, so design policies according to AWS documentation and action constraints. Never attach administrator access just to bypass `AccessDenied` in a lab.

### 4.2. Kubernetes: kubeconfig, context, namespace, and RBAC

For Kubernetes, verify context before running playbooks:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl --context training-lab auth can-i get configmaps -n ansible-lab
kubectl --context training-lab auth can-i create configmaps -n ansible-lab
kubectl --context training-lab auth can-i delete configmaps -n ansible-lab
~~~

These commands use **training-lab** and **ansible-lab** as sample names; substitute real contexts and namespaces. **kubectl auth can-i** is a useful permission check, though actual operations can still depend on identity, impersonation, admission policies, quotas, or API errors.

In Kubernetes, creating a **Namespace** typically requires cluster-wide privileges. To practice **least privilege**, have administrators pre-create the lab namespace and grant learners permissions solely on target resource kinds within that namespace.

Illustrative **Role** to manage only ConfigMaps in namespace **ansible-lab**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ansible-lab-configmaps
  namespace: ansible-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "create", "patch", "update", "delete"]
~~~

A Role defines only a **set of permissions**. It must be bound via a **RoleBinding** to a specific user or service account; creating a Role alone grants nothing to any identity. With **kubeconfig**, confirm the authenticated account matches the bound principal. Never grant **secrets**, **pods/exec**, **namespaces/delete**, or **cluster-admin** if the lab does not use them.

### 4.3. Docker: the API socket is also a privilege boundary

With Docker, socket files like **/var/run/docker.sock** or endpoints like **DOCKER_HOST** grant control over containers, filesystem mounts, and highly privileged workloads. Docker daemon access generally equates to very high privilege on the Docker host.

During labs, verify the Docker endpoint, allowed accounts, TLS configuration for remote daemons, permitted networks/volumes, and container cleanup steps. Never assume "containers are just a lab" and mount a production Docker socket into untrusted runners.

## 5. Designing Lifecycles for Lab Resources

A lab resource needs a **clear start**, **verification gate**, **expiration date**, and **provable end**. Automated creation without cleanup leaves orphaned resources racking up cloud bills, consuming IPs, quotas, and storage, or prolonging exposure risks.

~~~mermaid
flowchart TD
    A[Define lab ID and owner] --> B[Verify identity, permissions, SDK, and target]
    B --> C{Preflight passed?}
    C -- No --> X[Stop before creating]
    C -- Yes --> D[Create labeled resource]
    D --> E[Verify resource and functionality]
    E --> F[Collect secret-redacted evidence]
    F --> G[Cleanup exact ID and scope]
    G --> H{Resource gone?}
    H -- No --> I[Flag orphan, remediate]
    H -- Yes --> J[Record lab completed]
~~~

Minimum recommended labels/metadata:

| Attribute | Example | Rationale |
| --- | --- | --- |
| **managed-by** | ansible-lab | Identifies automation source |
| **owner** | training-team | Assigns responsible person or team |
| **environment** | lab | Distinguishes from production |
| **run-id** | lab-20261201-001 | Differentiates separate runs |
| **expires-on** | 2026-12-08 | Resource cleanup deadline |
| **purpose** | ansible-training | Audits why resource was created |

An **expires-on** tag/label is strictly metadata: **Kubernetes, Docker, and most cloud platforms do not automatically delete resources just because that tag exists**. You need scheduled cleanup jobs or controlled teardown processes with verified permissions and resource lists.

When creating multiple resource types, document dependency graphs so cleanup runs in proper order. For instance, cloud VMs have volumes, static IPs, security groups, and snapshots; deleting the VM does not guarantee all associated resources and charges disappear.

## 6. Complete Example: ConfigMap Lifecycle in a Kubernetes Lab

The following lab uses a **ConfigMap with dummy non-secret data** to avoid provisioning billable VMs or heavy workloads. **Namespace ansible-lab must exist beforehand**, prepared by cluster admins; the executing principal only needs ConfigMap permissions inside that namespace. This example is designed to be repeatable on an authorized lab cluster.

### 6.1. Preparing SDK, context, and project structure

Sample project layout:

~~~text
cloud-container-lab/
├── requirements.yml
├── requirements-python.txt
├── create-and-verify.yml
└── cleanup.yml
~~~

On a Bash shell, use a Python virtual environment to install Ansible and SDKs matching your organization's tested versions:

~~~bash
python3 -m venv .venv
source .venv/bin/activate

# After replacing placeholders with approved versions:
python -m pip install -r requirements-python.txt
ansible-galaxy collection install -r requirements.yml

ansible-playbook --version
ansible-doc -t module kubernetes.core.k8s
python -m pip show kubernetes PyYAML
~~~

**requirements-python.txt** must be created and version-pinned based on the template in section 3 before running these install commands. On Windows or in CI, virtualenv activation differs; the rule remains running Ansible from **the exact Python environment containing the SDK**.

Before running playbooks, point to **a single lab kubeconfig file** with the approved context:

~~~bash
export KUBECONFIG="$HOME/.kube/training-lab.yaml"
kubectl --context training-lab get namespace ansible-lab
kubectl --context training-lab auth can-i create configmaps -n ansible-lab
~~~

**KUBECONFIG** here must reference **one valid file** so the Kubernetes module's **kubeconfig** parameter parses it directly. If your environment joins multiple kubeconfig files, flatten or resolve them per tool/collection guidance before passing them in. Never commit kubeconfigs holding credentials or tokens to Git.

### 6.2. Create and verify a lab-only ConfigMap

Create **create-and-verify.yml**:

~~~yaml
---
- name: Create and verify temporary ConfigMap
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_context: "training-lab"
    lab_namespace: "ansible-lab"
    lab_resource_name: "ansible-lab-marker-demo-001"
    lab_owner: "training-team"
    lab_expires_on: "2026-12-08"
    lab_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"

  pre_tasks:
    - name: Block operations outside lab scope
      ansible.builtin.assert:
        that:
          - lab_context == 'training-lab'
          - lab_namespace == 'ansible-lab'
          - lab_resource_name is match('^ansible-lab-[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$')
          - lab_resource_name | length <= 63
          - lab_kubeconfig | length > 0
        fail_msg: Invalid context, namespace, resource name, or kubeconfig.

    - name: Verify kubeconfig exists on control node
      ansible.builtin.stat:
        path: "{{ lab_kubeconfig }}"
      register: kubeconfig_stat

    - name: Require kubeconfig to be a regular file
      ansible.builtin.assert:
        that:
          - kubeconfig_stat.stat.exists
          - kubeconfig_stat.stat.isreg

  tasks:
    - name: Inspect existing ConfigMap before writing
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: existing_configmap

    - name: If resource exists, require matching lab owner
      ansible.builtin.assert:
        that:
          - existing_configmap.resources[0].metadata.labels.owner | default('') == lab_owner
          - existing_configmap.resources[0].metadata.labels['managed-by'] | default('') == 'ansible-lab'
        fail_msg: Resource exists but does not belong to this lab's managed scope.
      when: existing_configmap.resources | length > 0

    - name: Create or update lab ConfigMap
      kubernetes.core.k8s:
        state: present
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: "{{ lab_resource_name }}"
            namespace: "{{ lab_namespace }}"
            labels:
              managed-by: ansible-lab
              owner: "{{ lab_owner }}"
              environment: lab
              expires-on: "{{ lab_expires_on }}"
          data:
            purpose: ansible-training
            sample-value: non-secret-demo

    - name: Read resource back from Kubernetes API
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: created_configmap

    - name: Verify data and labels match
      ansible.builtin.assert:
        that:
          - created_configmap.resources | length == 1
          - created_configmap.resources[0].metadata.labels.owner == lab_owner
          - created_configmap.resources[0].metadata.labels['managed-by'] == 'ansible-lab'
          - created_configmap.resources[0].data.purpose == 'ansible-training'

    - name: Log verification result without credentials
      ansible.builtin.debug:
        msg:
          context: "{{ lab_context }}"
          namespace: "{{ lab_namespace }}"
          resource: "{{ lab_resource_name }}"
          verified: true
~~~

This creates **one non-sensitive ConfigMap** in the pinned context/namespace. **kubernetes.core.k8s_info** inspects the object before and after; **kubernetes.core.k8s** applies the declaration. The owner guard prevents overwriting an identically named resource belonging to someone else.

**Security note:** pinning context/namespace strings aids basic checks, yet cannot defend against a mispointed kubeconfig or a context name reused for another cluster. Production requires verifying cluster IDs/identities, reviewing kubeconfigs, and enforcing independent access controls.

### 6.3. Run and verify

~~~bash
ansible-playbook create-and-verify.yml --syntax-check
ansible-playbook create-and-verify.yml
kubectl --context training-lab -n ansible-lab \
  get configmap ansible-lab-marker-demo-001 \
  -o jsonpath='{.metadata.labels.owner}'
~~~

The final expected output is **training-team**. If kubeconfig is missing, cluster connectivity fails, the SDK is absent, the namespace does not exist, or permissions are insufficient, the run fails cleanly. Never escalate to `cluster-admin` to force an exercise through; fix the missing dependency or scope permissions properly.

Re-running the same playbook sees the existing resource with matching owner labels, and **k8s** typically reports no changes needed. If labels or data were modified manually, the playbook restores declared values; this demonstrates **idempotency** and desired-state reconciliation, never authorization to overwrite another team's objects.

## 7. Guarded Cleanup and Verifying Resource Removal

Create **cleanup.yml**. Avoid putting broad deletes inside an unconditional **always** block that deletes everything regardless of name/owner, since on failure you need diagnostic evidence and protection against out-of-scope deletions.

~~~yaml
---
- name: Clean up ConfigMap from lab exercise
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_context: "training-lab"
    lab_namespace: "ansible-lab"
    lab_resource_name: "ansible-lab-marker-demo-001"
    lab_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"
    lab_cleanup_confirm: false

  tasks:
    - name: Confirm deletion is authorized for exact lab resource
      ansible.builtin.assert:
        that:
          - lab_cleanup_confirm | bool
          - lab_context == 'training-lab'
          - lab_namespace == 'ansible-lab'
          - lab_resource_name is match('^ansible-lab-[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$')
          - lab_resource_name | length <= 63
          - lab_kubeconfig | length > 0
        fail_msg: Cleanup runs only after confirming exact lab scope.

    - name: Inspect resource before deletion
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: cleanup_target

    - name: Require resource exists and matches owner
      ansible.builtin.assert:
        that:
          - cleanup_target.resources | length == 1
          - cleanup_target.resources[0].metadata.labels.owner | default('') == 'training-team'
          - cleanup_target.resources[0].metadata.labels['managed-by'] | default('') == 'ansible-lab'
        fail_msg: Refusing to delete missing or out-of-scope resource.

    - name: Delete exact ConfigMap by name and namespace
      kubernetes.core.k8s:
        state: absent
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"

    - name: Re-read state after cleanup
      kubernetes.core.k8s_info:
        api_version: v1
        kind: ConfigMap
        name: "{{ lab_resource_name }}"
        namespace: "{{ lab_namespace }}"
        kubeconfig: "{{ lab_kubeconfig }}"
        context: "{{ lab_context }}"
      register: after_cleanup

    - name: Confirm resource is gone
      ansible.builtin.assert:
        that:
          - after_cleanup.resources | length == 0
        fail_msg: Cleanup incomplete; check API and delete permissions.
~~~

Run when the lab finishes:

~~~bash
ansible-playbook cleanup.yml \
  --extra-vars '{"lab_cleanup_confirm": true}'

kubectl --context training-lab -n ansible-lab \
  get configmap ansible-lab-marker-demo-001
~~~

The final **kubectl get** should report that the resource no longer exists. Use a standalone **get** post-cleanup solely for verification—never to justify deleting additional namespaces or objects.

In production, deletion privileges must belong to approved principals; separating creation and cleanup principals fits environments needing separation of duties. **Bulk label-based cleanup** should happen only after a query lists and verifies every target resource belongs strictly to the authorized scope.

**Kubernetes resources do not always vanish instantaneously.** Pods, Namespaces, PVCs, or resources with finalizers can enter a terminating phase requiring waits and real verification. ConfigMaps here are simpler; if an API returns unexpected results, never assume cleanup finished solely because a delete task completed.

## 8. Managing Costs, Quotas, and Real Cloud Resources

A ConfigMap consumes negligible resources, whereas cloud VMs, databases, load balancers, static IPs, storage, and real Kubernetes workloads carry costs and complex dependencies.

For cloud labs, establish upfront:

| Control Area | Mandatory Questions |
| --- | --- |
| Budget | What is the maximum cost and runtime duration for a lab session? |
| Region/account/project | Are we strictly inside the assigned sandbox? |
| Quotas | Are VM, storage, IP, and load balancer quotas sufficient and capped? |
| Network | Could resources become internet-exposed, acquire public IPs, or open broad security rules? |
| Data | Are there volumes, snapshots, databases, or secrets needing retention before cleanup? |
| Owner/TTL | Are resources tagged with owner/run-id/expires-on, and does a real cleanup job exist? |
| Dependencies | In what order must objects be deleted to avoid errors or leftovers? |
| Evidence | Are create/delete manifests, cost reports, or post-cleanup inventories captured? |

On AWS, an **expires-on** tag does not auto-terminate EC2 instances. On Kubernetes, an **expires-on** label does not auto-garbage-collect resources. Scheduled automation can query tags and propose/clean expired items **after checking account, owner, provenance, exemptions, and dependencies**. Never empower broad deletion rules based solely on a mutable tag string anyone can edit.

In Docker labs, removing a container does not necessarily remove data volumes, image caches, or custom networks. In Kubernetes, deleting a namespace clears most namespaced objects, yet PVs, external databases, load balancers, or cluster-scoped resources follow separate lifecycles. Always verify dependency graphs and retention behavior per platform.

## 9. Checks Before, During, and After Playbook Runs

Apply a three-gate process across all cloud/container environments.

### Gate 1: non-mutating preflight

- Confirm **identity**, account/project/region, or cluster/context/namespace.
- Verify **ansible-core, collection, Python SDK** versions, and active interpreter.
- Check **RBAC/IAM** for the exact operations planned without defaulting to admin rights.
- Verify resource names, owners, labels, TTLs, quotas, and dependencies.
- Run **ansible-playbook --syntax-check**, inspect inventory, and review the change plan.
- Where APIs/modules support check mode, run **--check** as an extra signal; never treat it as a complete simulation of all side effects.

### Gate 2: create and verify

- Run on **one canary resource** or an authorized sandbox namespace.
- Module success is not enough: query the API back to confirm existence, ownership, expected config, and right account/cluster.
- Record **run-id**, automation revision, resource ID/UID, context, and verification outcome.
- For tasks touching secrets, enable **no_log: true** and protect CI artifacts/logs.
- Never promote to production until lab validation passes.

### Gate 3: cleanup and reconcile

- Locate exact resources by **ID/name + owner + environment**, avoiding broad label deletions.
- Snapshot or export any data requiring retention before deleting.
- Run guarded cleanup; wait if deletion is asynchronous.
- Re-query to confirm the resource is genuinely absent.
- Inspect secondary resources like volumes, IPs, snapshots, logs, or load balancers.
- Record status **cleaned**, **pending**, or **failed** with reasons and responsible owner.

### Minimal manifest summary template

Capture a credential-free summary like:

~~~yaml
---
lab_run_id: "lab-20261201-001"
owner: "training-team"
environment: "lab"
platform: "kubernetes"
context: "training-lab"
namespace: "ansible-lab"
resource_kind: "ConfigMap"
resource_name: "ansible-lab-marker-demo-001"
expires_on: "2026-12-08"
automation_revision: "REPLACE_WITH_GIT_COMMIT"
create_verification: "passed"
cleanup_verification: "passed"
~~~

The Git commit line is a placeholder—substitute the actual playbook/collection config revision before archiving official evidence. Manifests must never contain kubeconfigs, access tokens, Vault passwords, or sensitive API payloads.

## 10. Troubleshooting by Root-Cause Layer

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| **couldn't resolve module/action** | Collection missing or wrong FQCN | Collection list, `ansible-doc`, execution environment |
| **No module named kubernetes/boto3** | SDK missing in module's Python interpreter | `ansible_playbook_python`, `pip show`, delegated host interpreter |
| Package installed yet import still fails | Collection/SDK version mismatch or wrong Python environment | Lockfile, package versions, test on exact runner |
| HTTP 401 / Unauthenticated | Invalid or expired token/credentials | Check auth mechanism, credential source, clock skew if relevant |
| HTTP 403 / AccessDenied | Insufficient IAM/RBAC or policy deny | Active identity, policy/resource/namespace, admission |
| Resource created in wrong place | Wrong context, region, account, or project | Preflight identity and target checks before writes |
| Resource creation blocked by quota | Resource/namespace limits or environment policy | Quotas and API events; do not arbitrarily raise quotas |
| Re-runs continuously make changes | Dynamic metadata, timestamps, or module behavior | Check idempotency and exact changed attributes |
| Resource fails to delete | Missing delete rights, finalizers, attached volumes, or async API | Check permissions, owner, dependents, and live state |
| Cleanup done yet billing continues | Orphaned IPs/volumes/snapshots/load balancers | List related resources and review cost reports |
| Kubeconfig committed to Git | Secret accidentally pushed to repo/logs | Revoke/rotate credentials and clean history per policy |
| Label has expires-on yet resource persists | No cleanup controller/job exists | Implement scheduled cleanup and post-delete checks |

**Never resolve failures by granting broad privileges.** If more access is required, pinpoint the exact action, affected resources, and why the current principal lacks permission. Raising privileges will not fix missing SDKs, wrong contexts, or lifecycle gaps.

## 11. Hands-On Exercises

**Exercise 1 – Identify where to install SDKs.** A playbook runs **amazon.aws.ec2_instance_info** with **hosts: localhost** and fails reporting missing `boto3`. The SDK was already installed on an EC2 instance. Explain why it still fails and how to find the Python interpreter needing the SDK.

**Exercise 2 – Build a dependency matrix.** A runner has differing versions of `ansible-core`, `kubernetes.core`, and the Python Kubernetes SDK across dev and CI. Design a version table, pinning method, verification steps, and criteria for declaring a version combination supported.

**Exercise 3 – Least privilege.** Learners only need to create/view/delete ConfigMaps in namespace **ansible-lab**. Write an appropriate Role/RoleBinding, explain why **cluster-admin** is unnecessary, and why permission to create Namespaces differs from creating ConfigMaps inside a namespace.

**Exercise 4 – Catch wrong target environment.** Kubeconfig currently points to a production context while the playbook defines **lab_namespace: ansible-lab**. Propose checks to add before any **state: present** task runs.

**Exercise 5 – Idempotency and ownership.** A ConfigMap named **ansible-lab-marker-demo-001** already exists with label **owner: another-team**. Predict the result of **create-and-verify.yml**, and explain why it should not be overwritten even if update permissions exist.

**Exercise 6 – Cleanup.** After deleting a test container, a 10 GiB volume and dedicated IP remain. Create a checklist confirming all billable resources are cleaned, including guards against deleting shared resources.

**Exercise 7 – Secrets.** An automation job dumps the entire kubeconfig and API response to logs while debugging a 403 error. Describe the risks, how to diagnose missing permissions without exposing tokens, and safer usage with Vault/secret managers.

**Exercise 8 – TTL.** Cloud resources carry tag **expires-on=2026-12-08**, yet remain active past the expiration date. Explain why and design a process to audit expired resources, owners, exemptions, dry runs, cleanup execution, and post-verification.

## 12. Key Takeaways for Managing Cloud and Containers with Ansible

- **SDKs must exist where modules execute.** For cloud/Kubernetes APIs, that is usually the control node or execution environment; identify the interpreter before installing dependencies.
- **Pin and test ansible-core, collections, and Python SDKs together.** A successful import alone does not guarantee full API/platform compatibility.
- **Verify active identity and destination before writing.** Account/region, kubeconfig/context/namespace, IAM/RBAC, and Docker endpoints are critical boundaries.
- **Least privilege is the default.** Use read-only principals for discovery and grant create/delete rights solely for exact lab resources.
- **Lab resources require owner, run-id, and expiration metadata.** TTL tags/labels do not self-delete resources; pair them with real cleanup jobs or operational workflows.
- **Verify all three stages:** preflight, post-create verification, and post-delete verification. An Ansible task reporting success does not automatically mean APIs or billing reached the intended state.
- **Keep secrets out of Git, manifests, and logs.** Use Vault/secret managers and govern artifacts and credential lifecycles.

By standardizing these steps, Ansible manages cloud and container infrastructure consistently across environments, keeps exercises reproducible, and minimizes risks from SDK mismatches, over-privileged accounts, or orphaned resources.
