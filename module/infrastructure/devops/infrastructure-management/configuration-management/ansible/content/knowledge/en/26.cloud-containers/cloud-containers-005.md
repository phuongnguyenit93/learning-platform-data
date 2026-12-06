# Creating Resources, Waiting for Readiness, and Updating Inventory When Needed with Ansible

## 1. The Cloud and Container Problem: Created Does Not Mean Usable

When managing infrastructure with Ansible, a workflow often needs to **create resources** on a cloud or container platform, **wait for those resources to become ready**, and only then **configure or deploy the application**. For instance, a cloud API returns an instance ID while the OS is still booting; the Docker daemon confirms a container is running while the HTTP server is not accepting connections yet; Kubernetes accepts a new Deployment while Pods have not reached the Ready condition.

If you chain steps without verification, playbooks fail intermittently: an SSH task runs before port 22 opens, a package installation runs while cloud-init still holds the apt lock, or a health check fires before the application actually returns expected responses.

In the **Cloud and Containers** chapter of the Ansible track, this lesson enables you to:

- Break a workflow into **provision → wait → discover/target → configure → verify**.
- Distinguish cloud provider resource state, network port state, Ansible connectivity, and application state.
- Use `ansible.builtin.add_host`, dynamic inventory, and `ansible.builtin.meta: refresh_inventory` in the right scenarios.
- Organize **two plays** when creating a new host and configuring that host in the same run.
- Build AWS EC2, Docker, and Kubernetes examples with appropriate readiness conditions.
- Reduce risk via IAM, Vault, inventory scoping, check mode, idempotency, and post-deployment verification.

The examples focus on playbook organization and may require separate collections/credentials. Provision real resources only in authorized environments because cloud usage can incur costs.

## 2. Four Readiness Levels That Must Not Be Conflated

A resource provisioning workflow must answer **precisely which condition has been met**:

| Level | Meaning | Verification Tool | What Is Not Guaranteed Yet? |
| --- | --- | --- | --- |
| **API accepted / resource exists** | Cloud/Kubernetes/Docker accepted the creation request. | Provisioning module output, object status. | OS, network, and application may not be ready. |
| **Network ready** | Controller sees the address and the connection port is open. | `ansible.builtin.wait_for` on controller, port 22/5986 or HTTP. | Open port does not guarantee login or module execution works. |
| **Ansible connection ready** | Ansible logs in via connection plugin and can run check modules. | `ansible.builtin.wait_for_connection`, followed by `setup`. | Application or dependencies may still not be working. |
| **Application ready** | Endpoint, health status, or business condition is satisfied. | `ansible.builtin.uri`, Docker healthcheck, Kubernetes Ready/Available. | One healthy endpoint does not validate the entire user experience. |

EC2 example:

1. `amazon.aws.ec2_instance` creates the VM and returns an IP.
2. VM state is `running`, and even EC2 status checks pass.
3. The controller can connect via SSH and Ansible runs `ping`.
4. Nginx has started and the HTTP health endpoint returns status 200.

**Steps 1 and 2 do not replace steps 3 and 4.** With containers, sometimes there is no per-container SSH/Ansible step: we manage containers via the Docker API and wait for the app via an HTTP probe.

```mermaid
flowchart TD
    A["Define desired state and access permissions"] --> B["Create / update resource via module"]
    B --> C{"Provider reports resource exists?"}
    C -->|No| E["Stop, handle provider error"]
    C -->|Yes| D{"Need to manage host via Ansible?"}
    D -->|Yes| F["Register host / refresh inventory"]
    F --> G["Wait for network + wait_for_connection"]
    G --> H["Apply role / playbook configuration"]
    D -->|No| I["Wait for container/Deployment and endpoint"]
    H --> J["Check application health"]
    I --> J
    J --> K{"Readiness passed?"}
    K -->|Yes| L["Record result / hand off"]
    K -->|No| M["Halt rollout / investigate"]
```

Replacing a hardcoded `sleep 60` with real conditions prevents workflows from waiting too long when hosts boot quickly or running too early when hosts boot slowly.

## 3. Static Inventory, Dynamic Inventory, and In-Memory Inventory

Ansible needs a target host set before executing a play's tasks. However, a host may appear **after** a playbook creates an instance. There are three ways to manage this:

| Approach | Mechanism | Advantages | Limitations |
| --- | --- | --- | --- |
| Static inventory | INI/YAML describing known hosts. | Easy to audit and review at small scale. | Must be updated whenever addresses, instances, or host counts change. |
| **`add_host`** | Adds a host and variables to the **in-memory inventory** for the current run. | Fits well when a module just returned an IP/ID and you want to manage it in the next play. | Does not persist to static inventory files; the new host does not become a target of the current play. |
| **Dynamic inventory plugin** | Reads state from cloud/APIs using tags, regions, and filters. | Suited for continuously changing fleets; cloud acts as host discovery source. | Requires API permissions, accurate filters, caching handling, and data consistency. |
| **`meta: refresh_inventory`** | Reloads configured inventory sources, re-running inventory plugins/scripts as appropriate. | Allows discovering newly provisioned hosts. | Does not alter the host list of the currently running play; external caches may remain stale. |

**Distinction:** `add_host` proactively inserts a host from a task's return data. `refresh_inventory` instructs Ansible to **re-read inventory sources** (e.g., `amazon.aws.aws_ec2`) so those sources discover hosts themselves. The two mechanisms are not synonymous, though both can appear in the same project.

Important note per current `meta` documentation: `refresh_inventory` preserves hosts added via `add_host` and groups created via `group_by` in memory. However, **neither mechanism adds hosts to the list the current play is iterating over**. To run tasks on the new host normally, move to **the next play** or use `delegate_to` deliberately.

## 4. Project Structure and Prerequisites

A project managing cloud/container environments can be organized as:

```text
ansible-cloud-lab/
├── ansible.cfg
├── inventories/
│   ├── lab.ini
│   └── lab.aws_ec2.yml
├── playbooks/
│   ├── 01-local-inventory-demo.yml
│   ├── 02-ec2-create-and-configure.yml
│   ├── 03-ec2-refresh.yml
│   ├── 04-docker-web.yml
│   └── 05-k8s-deployment.yml
└── roles/
    └── app_baseline/
        └── tasks/main.yml
```

These paths illustrate a learning structure, not pre-existing files. Trying AWS, Docker, or Kubernetes requires specific permissions and environments; the local example in section 5 creates no cloud resources.

On the **controller**:

```bash
ansible --version
ansible-galaxy collection list amazon.aws
ansible-galaxy collection list community.docker
ansible-galaxy collection list kubernetes.core

# Install only the collections actually used, inside the appropriate Ansible environment.
ansible-galaxy collection install amazon.aws
ansible-galaxy collection install community.docker
ansible-galaxy collection install kubernetes.core
```

These collections are not bundled in `ansible-core`. Alongside collections, install SDKs listed under each version's **Requirements**—for example, AWS uses `boto3`/`botocore`, Kubernetes uses the Kubernetes Python client, and Docker needs an accessible daemon API/socket. Install libraries into the exact Python environment executing the modules (usually the controller for `hosts: localhost` or `delegate_to: localhost`).

For cloud, use IAM roles/temporary credentials or authorized profiles rather than writing access keys into playbooks. For Kubernetes, the executing identity's `kubeconfig` and RBAC permissions must be appropriate; for Docker, access to the Docker socket grants strong administrative control over the daemon host and must be restricted.

## 5. Cloud-Free Lab: Add a Host and Walk Through Two Plays

This example **creates no real VMs**. It simulates discovering a new host via alias `local-demo-node`, pointing back to the controller with `ansible_connection: local`. The goal is to verify the exact sequence **add host → next play → connect → task** without a cloud account.

Create `playbooks/01-local-inventory-demo.yml`:

```yaml
---
- name: Play 1 - Register new host in in-memory inventory
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Add demo host to newly created group
      ansible.builtin.add_host:
        name: local-demo-node
        groups: just_created
        ansible_host: 127.0.0.1
        ansible_connection: local
        ansible_python_interpreter: "{{ ansible_playbook_python }}"

    - name: Verify host exists in temporary inventory
      ansible.builtin.assert:
        that:
          - "'local-demo-node' in groups['just_created']"

- name: Play 2 - Execute on newly added host
  hosts: just_created
  gather_facts: false

  tasks:
    - name: Wait for Ansible connection to work
      ansible.builtin.wait_for_connection:
        timeout: 30
        sleep: 2

    - name: Display target host
      ansible.builtin.debug:
        msg: "Configured {{ inventory_hostname }}"
```

From `ansible-cloud-lab`:

```bash
ansible-playbook -i localhost, playbooks/01-local-inventory-demo.yml
```

The trailing comma after `localhost,` matters: it signals a **host-list inventory**, not a filename. When Play 1 runs, Ansible adds the alias to memory. Play 2 can then target group `just_created`. On the next independent run, Play 1 recreates this host; `add_host` does not write a static inventory file.

**Note on `--limit`:** if you pass `--limit localhost`, `local-demo-node` falls outside the limit so Play 2 is skipped. In-memory added hosts **cannot bypass** `--limit` specified at invocation. Avoid passing `--limit` out of habit when a workflow dynamically introduces new targets.

## 6. AWS EC2 Example: Create an Instance, Then Configure with Ansible

This realistic example illustrates an Ubuntu instance in a private subnet. It assumes:

- VPC, subnet, security group, EC2 key pair, and AMI are prepared by the infra team; the AMI includes Python 3 for Ansible.
- The controller has required IAM permissions to manage EC2 and has **network routing to the instance's private IP** (e.g., inside the VPC or via an approved VPN/bastion).
- The security group permits SSH only from approved management sources—never open `0.0.0.0/0` for admin access just to test a lesson.
- Input variables `aws_ami_id`, `aws_subnet_id`, `aws_security_group_id`, `aws_key_name`, `aws_ssh_private_key_path`, and `aws_instance_type` are provided. Values must match a real AWS region and account; never use fake IDs to provision.

`playbooks/02-ec2-create-and-configure.yml`:

```yaml
---
- name: Play 1 - Create EC2 and add new host to temporary inventory
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    aws_region: ap-southeast-1
    aws_vm_name: ansible-learning-web

  tasks:
    - name: Validate inputs before calling AWS API
      ansible.builtin.assert:
        that:
          - aws_ami_id | default('') | length > 0
          - aws_subnet_id | default('') | length > 0
          - aws_security_group_id | default('') | length > 0
          - aws_key_name | default('') | length > 0
          - aws_ssh_private_key_path | default('') | length > 0
          - aws_instance_type | default('') | length > 0
        fail_msg: "Must supply AMI, subnet, SG, key pair, and instance type."

    - name: Ensure lab instance is running
      amazon.aws.ec2_instance:
        name: "{{ aws_vm_name }}"
        region: "{{ aws_region }}"
        image_id: "{{ aws_ami_id }}"
        instance_type: "{{ aws_instance_type }}"
        vpc_subnet_id: "{{ aws_subnet_id }}"
        security_group: "{{ aws_security_group_id }}"
        key_name: "{{ aws_key_name }}"
        state: started
        wait: true
        tags:
          ManagedBy: ansible
          Environment: lab
      register: created_ec2

    - name: Ensure exactly one instance with a private IP is returned
      ansible.builtin.assert:
        that:
          - created_ec2.instances | default([]) | length == 1
          - created_ec2.instances[0].private_ip_address | default('') | length > 0
        fail_msg: "Did not find exactly one EC2 instance with a private IP."

    - name: Register new host so Play 2 can connect
      ansible.builtin.add_host:
        name: "{{ created_ec2.instances[0].instance_id }}"
        groups: newly_provisioned
        ansible_host: "{{ created_ec2.instances[0].private_ip_address }}"
        ansible_connection: ssh
        ansible_user: ubuntu
        ansible_ssh_private_key_file: "{{ aws_ssh_private_key_path }}"
        ansible_python_interpreter: /usr/bin/python3

- name: Play 2 - Wait for OS and apply baseline
  hosts: newly_provisioned
  gather_facts: false

  tasks:
    - name: Wait for SSH and Ansible modules to actually work
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10
        connect_timeout: 10

    - name: Gather facts once connection is ready
      ansible.builtin.setup:

    - name: Verify machine image distribution
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
        fail_msg: "Lab example expects an Ubuntu AMI."

    - name: Ensure ca-certificates package is installed
      become: true
      ansible.builtin.apt:
        name: ca-certificates
        state: present
```

**Points to read carefully:**

- `amazon.aws.ec2_instance` executes in the `localhost` play, calling the AWS API from the controller. `state: started` with `wait: true` waits for EC2 to reach started state and status checks as supported by the module; it **does not check SSH or application readiness**.
- `created_ec2.instances` holds instance data. The example enforces **one** instance to avoid accidentally configuring the wrong machine. In practice, lookup/identification criteria must be idempotent to prevent launching duplicate VMs when tags, AMIs, or filters change.
- `add_host` registers the instance ID as the internal hostname and private IP as `ansible_host` so identity stays stable if IPs change. It exists **only for the duration of the playbook run**.
- `wait_for_connection` in Play 2 uses the connection plugin and verifies Ansible modules end-to-end. If the AMI lacks Python, bootstrap with `raw` first or pick a standardized image.
- The example commands can create resources and incur costs. Do not run verbatim in production; IAM, networking, AMIs, and ownership must be approved.

With cloud-init, another condition applies: SSH may accept logins while image package/user initialization scripts are still running. If your tasks depend on cloud-init finishing, add an explicit wait—such as a controlled `command` running `cloud-init status --wait` before `apt` tasks. Do not assume every image includes cloud-init or uses the exact same bootstrap mechanism.

## 7. Wait at the Right Layer: `wait_for`, `wait_for_connection`, and Health Checks

Three common wait mechanisms serve different purposes:

| Tool | Observed Condition | Where It Runs | When to Use |
| --- | --- | --- | --- |
| `ansible.builtin.wait_for` | TCP port, file, or log pattern depending on parameters. | On the host running the module; can `delegate_to: localhost`. | Wait for SSH/WinRM port or a service to open a port. |
| `ansible.builtin.wait_for_connection` | Ansible actually connects and executes the test module. | Action plugin using the target host's connection. | Wait until a new host is ready to run roles/playbooks. |
| `ansible.builtin.uri` + `until` | HTTP status/body/headers match expectations. | Task execution host, or controller when delegated. | Wait for application/API endpoint readiness. |

Example waiting for the SSH port **before** Ansible connects to a newly created host when the controller routes to its private IP:

```yaml
- name: Wait for TCP 22 to be reachable from controller
  ansible.builtin.wait_for:
    host: "{{ created_ec2.instances[0].private_ip_address }}"
    port: 22
    state: started
    delay: 10
    timeout: 300
  delegate_to: localhost
```

Place this task in **Play 1** on localhost, or in a play with an already valid host to delegate from. Do not place a plain `wait_for` inside tasks targeting a brand-new host that cannot accept SSH yet, because Ansible will attempt to connect to that host before running the module. `wait_for_connection` directly solves the pre-session bootstrap scenario.

After connecting and configuring the web service:

```yaml
- name: Wait for endpoint to return healthy response
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health_result
  retries: 20
  delay: 5
  until: health_result.status | default(0) == 200
```

This example assumes `/health` actually exists **on the host executing the task**; if probing from the controller or load balancer, add `delegate_to: localhost` and use the reachable address. Some applications must finish connecting to a DB, cache, or migrations before returning HTTP 200; checking that TCP 8080 is open is not enough.

**Avoid `ignore_errors: true` or `failed_when: false` on wait steps.** If the timeout expires, the workflow should fail explicitly and halt subsequent configuration/rollouts for investigation rather than turning a readiness failure into a "false success."

## 8. AWS EC2 Dynamic Inventory: Letting the Cloud Be the Host Discovery Source

When machine counts fluctuate constantly, storing individual EC2 names in `hosts.ini` easily causes drift. Collection `amazon.aws` provides the `amazon.aws.aws_ec2` inventory plugin: it queries instances by region and filter, then constructs hosts, groups, and host variables from cloud metadata.

Create the file with the **required naming convention** `inventories/lab.aws_ec2.yml` (suffix must be `aws_ec2.yml` or `aws_ec2.yaml`):

```yaml
---
plugin: amazon.aws.aws_ec2

regions:
  - ap-southeast-1

filters:
  "tag:ManagedBy": ansible
  "tag:Environment": lab
  instance-state-name: running

hostnames:
  - instance-id

compose:
  ansible_host: private_ip_address
  ansible_user: "'ubuntu'"
  ansible_connection: "'ssh'"

keyed_groups:
  - key: ec2_tags.Environment
    prefix: env

cache: false
```

Key parts to note:

- `filters` restricts instances to **the exact lab environment** with tags `ManagedBy=ansible` and `Environment=lab` in `running` state. Never filter solely by `running` across a whole region, or you risk selecting another team's systems.
- `hostnames: instance-id` creates hostnames by instance ID, which are more stable than IP addresses; `compose.ansible_host` tells Ansible the IP to connect to. Requirement: the controller has network reachability to **private IPs**.
- `keyed_groups` creates groups based on the environment tag. With `Environment=lab`, the expected group is `env_lab`.
- `ec2_tags` is the variable holding EC2 tags in recent collection releases. New configs should use `ec2_tags`, avoiding the deprecated `tags` host variable.
- `cache: false` disables source data caching in the plugin, useful for discovering new resources in lab exercises. When caching in production, design TTLs and refresh workflows carefully; do not assume `refresh_inventory` invalidates all external cache layers.

Verify inventory parsing **before running any playbook**:

```bash
ansible-inventory -i inventories/lab.aws_ec2.yml --graph

# Inspect hostvars when investigating (do not share output casually).
ansible-inventory -i inventories/lab.aws_ec2.yml --list
```

The controller needs AWS `DescribeInstances` and related describe permissions required by the plugin. The IAM profile must belong to the authorized account/region; never place access keys inside inventory files. Use `--graph` to verify the `env_lab` group before targeting it in playbooks.

> **Supported options depend on version:** fields such as `ec2_tags`, `keyed_groups`, and filters depend on the installed `amazon.aws` collection version. Run `ansible-doc -t inventory amazon.aws.aws_ec2` to verify exact fields and values rather than copying old configs.

## 9. When to Use `refresh_inventory` After Creating an Instance?

Normally, Ansible loads inventory at startup. When a task in Play 1 creates a new EC2 instance, the initial data does not include the new host. The task:

```yaml
- name: Refresh inventory sources to discover newly created EC2
  ansible.builtin.meta: refresh_inventory
```

tells Ansible to reload inventory sources. With `amazon.aws.aws_ec2`, this triggers re-querying EC2 inventory according to its config. **No new hosts are injected into the currently running Play 1.** Therefore, you still need Play 2 targeting the refreshed group.

Example using the inventory plugin instead of `add_host`:

```yaml
---
- name: Play 1 - Create resource and request inventory refresh
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    aws_region: ap-southeast-1

  tasks:
    - name: Validate AWS input variables
      ansible.builtin.assert:
        that:
          - aws_ami_id | default('') | length > 0
          - aws_subnet_id | default('') | length > 0
          - aws_security_group_id | default('') | length > 0
          - aws_instance_type | default('') | length > 0
          - aws_key_name | default('') | length > 0

    - name: Ensure lab EC2 instance is started
      amazon.aws.ec2_instance:
        name: ansible-learning-web
        region: "{{ aws_region }}"
        image_id: "{{ aws_ami_id }}"
        instance_type: "{{ aws_instance_type }}"
        vpc_subnet_id: "{{ aws_subnet_id }}"
        security_group: "{{ aws_security_group_id }}"
        key_name: "{{ aws_key_name }}"
        state: started
        wait: true
        tags:
          ManagedBy: ansible
          Environment: lab

    - name: Reload inventory to update hosts and groups
      ansible.builtin.meta: refresh_inventory

- name: Play 2 - Configure EC2 group discovered via cloud tags
  hosts: env_lab
  gather_facts: false

  tasks:
    - name: Wait for Ansible connection on each host
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10

    - name: Gather OS facts once host is ready
      ansible.builtin.setup:
```

Running this example requires the dynamic inventory file from section 8 and securely configured connection credentials (especially the SSH private key path):

```bash
ansible-playbook -i inventories/lab.aws_ec2.yml \
  playbooks/03-ec2-refresh.yml
```

Variables `aws_ami_id`, `aws_subnet_id`, `aws_security_group_id`, `aws_instance_type`, and `aws_key_name` must come from a managed variable source. A Git-reviewed vars file can hold **non-secret** resource IDs; supply secrets via IAM roles/secret stores. The inventory's `compose.ansible_user` assumes an Ubuntu AMI. Without the matching SSH key, Play 2 will fail to connect even after discovering the host.

Two practical limitations:

1. **Cloud eventual consistency:** an EC2 instance may exist before inventory APIs reflect expected tags/state immediately. `refresh_inventory` reloads once, not in an infinite retry loop; place retries on cloud observation tasks or use `add_host` with the returned IP if immediate configuration is required.
2. **Inventory cache:** when inventory scripts/plugins or proxies cache data, results can still be stale. Check `cache`, cache plugins, TTLs, and `ansible-inventory` output. Do not assume `refresh_inventory` clears every external cache.

Use this pattern only when the inventory plugin is already the authoritative host source. If you just created **one** instance and already have its IP, `add_host` is usually simpler for the current run.

## 10. Choosing the Right Mechanism: `add_host`, `refresh_inventory`, or `delegate_to`?

| Specific Requirement | Suitable Approach | Why? |
| --- | --- | --- |
| Just created a VM, already have its address, need to run a role now | `add_host` into a temp group, then Play 2. | Does not depend on immediate inventory plugin propagation. |
| Discover all instances each run from tags/cloud API | Dynamic inventory plugin. | Minimizes static host file maintenance; fits elastic fleets. |
| Play creates multiple VMs, want cloud API to return the new list | `meta: refresh_inventory`, then Play 2. | Reloads configured inventory sources. |
| Need to probe an external endpoint from controller without managing a host | `delegate_to: localhost` with `uri`/`wait_for`. | Avoids adding endpoints as inventory hosts. |
| Docker container only serves HTTP on the same host | Manage via Docker daemon and HTTP probe. | No need to SSH into containers; no `add_host` needed. |
| Kubernetes Deployment/Pod managed via API | Use `kubernetes.core.k8s` and cluster readiness. | Ephemeral Pods do not need to become Ansible hosts just to declare resources. |
| Need to manage a container as a host with a dedicated connection plugin | Design container-specific inventory/connection. | Appropriate only when the container has a supported module runtime and connection plugin. |

**Play scope and `--limit`:** `add_host` cannot bypass `--limit`; even after refreshing dynamic groups, the current play retains its original host list. In create-then-configure workflows, constrain **resource sources** via filters/tags and verify play targeting. Avoid passing `--limit localhost` and expecting Play 2 to process newly created instances.

**Do not rewrite static inventory files on every resource creation** if dynamic inventory already exists. Writing static files from API outputs invites pipeline race conditions, resulting in stale hosts and wrong IPs. For persistent records or ownership tracking, update the authoritative source (tags, CMDB, inventory plugin) rather than treating `add_host` as a database.

## 11. Docker: Create a Container and Wait for HTTP Readiness

Docker clearly illustrates the gap between **container running** and **application ready**. Collection `community.docker` provides `community.docker.docker_container` to declare container state. This example runs on a controller **with a valid Docker daemon at localhost** (Docker Desktop/Engine or an approved CI environment) and an accessible Docker socket. It may pull an image and bind a local port, so avoid port conflicts.

Create `playbooks/04-docker-web.yml`:

```yaml
---
- name: Run HTTP website in a Docker container for lab
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Ensure Nginx container is running
      community.docker.docker_container:
        name: ansible-learning-web
        image: nginx:stable-alpine
        state: started
        ports:
          - "127.0.0.1:18080:80"

    - name: Wait for HTTP port listening on Docker host
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: 18080
        delay: 2
        timeout: 120

    - name: Wait for Nginx to return HTTP 200
      ansible.builtin.uri:
        url: http://127.0.0.1:18080/
        status_code: 200
        return_content: false
      register: nginx_response
      retries: 12
      delay: 5
      until: nginx_response.status | default(0) == 200
```

`docker_container` with `state: started` only ensures the container exists and was started by the Docker daemon. `wait_for` verifies port 18080 on the **task execution host**; `uri` tests the actual HTTP endpoint. If Nginx fails configuration and exits immediately, the probe catches the failure rather than letting Ansible report a false success.

Run in a lab with Docker:

```bash
ansible-playbook -i localhost, playbooks/04-docker-web.yml

# Manual check if Docker CLI is present on controller.
docker ps --filter name=ansible-learning-web
curl -I http://127.0.0.1:18080/
```

If the Docker daemon runs on **another machine**, configure Docker API/TLS or manage the daemon host appropriately via Ansible, and adjust the probe address accordingly. You cannot probe `localhost:18080` on the controller to check a remote Docker host's port unless tunneling/port forwarding is set up.

**Docker healthchecks:** if an image declares `HEALTHCHECK`, some `community.docker.docker_container` versions support `state: healthy` and `healthy_wait_timeout` to wait until Docker reports `healthy`. Images lacking a healthcheck cannot rely on that state; define a proper healthcheck or probe the app via `uri` as shown.

**Image reproducibility:** the `stable-alpine` tag works for illustration yet can point to newer images over time; production should pin approved versions/digests. Changing container configuration can force Docker to recreate the container, losing data unless stored on persistent volumes. Always define volumes, ports, restart policies, and rollout procedures before running real services.

**There is no step adding the container to inventory in this example.** We manage the container via API, not SSH. Adding individual containers to Ansible inventory makes sense only when tasks genuinely need to run **inside** them with a compatible connection plugin and dependencies.

## 12. Kubernetes: Use Resource Readiness Instead of Waiting to SSH into Pods

In Kubernetes, standard workflows use the **Kubernetes API** to declare Deployments, Services, ConfigMaps, etc. Ansible does not need an inventory host for every short-lived Pod. Collection `kubernetes.core` includes `kubernetes.core.k8s`, supporting `wait: true` for specific resource kinds (such as Deployment, DaemonSet, and Pod when `state: present`).

Example assuming an existing cluster/kubeconfig, pre-created `lab` namespace, RBAC allowing create/update on Deployments in that namespace, and image pull capability:

`playbooks/05-k8s-deployment.yml`:

```yaml
---
- name: Create Deployment and wait for Kubernetes controller readiness
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Ensure Nginx Deployment exists and meets wait condition
      kubernetes.core.k8s:
        state: present
        namespace: lab
        definition:
          apiVersion: apps/v1
          kind: Deployment
          metadata:
            name: ansible-learning-web
          spec:
            replicas: 1
            selector:
              matchLabels:
                app: ansible-learning-web
            template:
              metadata:
                labels:
                  app: ansible-learning-web
              spec:
                containers:
                  - name: nginx
                    image: nginx:stable-alpine
                    ports:
                      - containerPort: 80
        wait: true
        wait_timeout: 300
```

Here, `wait: true` makes the module wait for Kubernetes to report the Deployment condition supported by the module. If the API accepts the resource while Pods are not yet running, the task does not immediately finish as it would without `wait`. Still, **Deployment Available does not guarantee external cluster reachability**: Services/Ingresses, DNS/TLS, and user-facing health probes are also needed depending on the workflow.

For custom resources or kinds lacking built-in `wait` logic, specify `wait_condition` matching the resource's real status condition, or query state with `kubernetes.core.k8s_info` and assert `status`. Never apply a generic `wait_condition` blindly across all object kinds; condition types vary across Kubernetes APIs and custom controllers.

Application readiness typically requires a **`readinessProbe`** inside the Pod spec if the app does not become ready instantaneously. Kubernetes uses `readinessProbe` to decide which endpoints receive traffic; Ansible should treat successful apply as one verification step rather than the whole proof.

## 13. Idempotency, Check Mode, and Provisioning Costs

Reliable playbooks must be re-runnable without duplicating resources. However, cloud idempotency goes beyond a simple `state: present`:

- **Stable identity:** use consistent tags/names/IDs, scope by account/region/subnet, and control filters. A new instance with tags resembling an old one might not represent the same resource.
- **Desired state:** `state: started`, `state: present`, and `state: running` carry module-specific semantics. For instance, `ec2_instance state: started` includes EC2 status checks when `wait=true`, whereas `docker_container state: started` checks only Docker state.
- **Mutable vs. immutable parameters:** changing AMIs, images, networks, or volumes can replace VMs or recreate containers, disrupting services and data.
- **Retry after partial failure:** if API creation succeeds and a later task fails, re-running must locate the newly created resource rather than provisioning a duplicate.
- **Source of truth:** for VMs this is typically cloud APIs/tags; for containers, the Docker or Kubernetes API; inventory is a **host-selection view**, not a complete lifecycle database.

Pre-execution verification commands:

```bash
ansible-playbook -i localhost, playbooks/01-local-inventory-demo.yml --syntax-check

ansible-inventory -i inventories/lab.aws_ec2.yml --graph

ansible-playbook -i inventories/lab.aws_ec2.yml \
  playbooks/03-ec2-refresh.yml --syntax-check

# Evaluate changes when modules and collections support check mode.
ansible-playbook -i localhost, playbooks/04-docker-web.yml --check --diff
```

**Limitations:** `--syntax-check` does not prove credentials or APIs will work; `--check` simulates only what each module supports. Provisioning tasks in check mode may not create VMs, leaving `register` outputs without IPs/IDs for subsequent `add_host` or wait tasks. `add_host` itself can still alter **in-memory inventory** in check mode; never treat a check-mode run as proof of a working provision → connect workflow.

Before any real cloud run, agree on cost/instance limits, resource cleanup plans, and ownership. Never automate `state: terminated` across broad resource groups without confirming exact instance IDs and data retention needs.

## 14. Access Control, Networking, and Secrets at Each Layer

A provisioning workflow spans at least three distinct permission layers:

| Layer | Required Identity/Permissions | Risks if Misconfigured |
| --- | --- | --- |
| **Cloud/API controller** | IAM role or short-lived credentials to create/read EC2, Docker socket, or Kubernetes RBAC. | Out-of-scope resource creation/deletion, credential leaks, unexpected costs. |
| **Transport to managed host** | SSH keys, WinRM/PSRP credentials, bastion/VPN, host keys/TLS. | Connecting to wrong host, overly open SSH, refused connections, or spoofing. |
| **Host/container tasks** | User with needed privileges, valid `become`, app secrets, ACLs. | Connection succeeds yet file/service tasks fail; secrets leak in logs or images. |

Practices to enforce:

1. Apply **least privilege** to IAM, Kubernetes RBAC, Docker API, and SSH accounts. Grant only what the collections require.
2. Use private subnets and approved management paths; never open SSH/WinRM to the internet just to get past a wait failure.
3. Verify SSH host keys or TLS certificates before running modules; never disable verification to "fix" errors.
4. Store tokens/passwords in Ansible Vault or a secret manager, never plaintext in public inventories; set `no_log: true` on tasks that might leak secrets.
5. Check cloud-init and login permissions provided by the AMI. SSH readiness does not mean `become` or the package manager is ready.
6. For containers, evaluate Docker socket privileges, image digests, registry credentials, port mappings, and volumes. For Kubernetes, evaluate namespaces, service accounts, network policies, and secrets.
7. Record run IDs, resource IDs, ownership tags, and health check results in **secret-free** logs for investigation or handoff.

## 15. Common Errors and Root-Cause Analysis

| Symptom | Likely Cause | Remediation |
| --- | --- | --- |
| `ec2_instance` succeeded but Play 2 has no hosts | Missing `add_host`, unrefreshed inventory, wrong `hosts` group, or `--limit` excluded host. | Check in-memory/dynamic inventory groups and play boundaries. |
| Host missing after `refresh_inventory` | Cloud API/tag propagation lag, cached plugin, or mismatched filters. | Check tags, region, IAM, `ansible-inventory --graph`, and cache policy. |
| `wait_for_connection` times out even though EC2 is `running` | SSH port/network, host key, user/key, Python, or cloud-init not ready. | Check from controller in order: network → auth → module; do not extend timeouts indefinitely. |
| `wait_for` fails to connect to port | Checked from wrong machine (unreachable host) or port/firewall closed. | Set `delegate_to: localhost` when probing from controller; verify address/routing. |
| TCP 22 open yet Ansible `ping` fails | Authentication, host keys, Python, shell, or permissions. | Use `wait_for_connection` with appropriate logging; fix host keys/credentials properly. |
| Docker container `started` but web fails to serve HTTP | App still starting or crashing, wrong port map, or image lacks endpoint. | Inspect Docker status/logs, probe `uri` from right network namespace, check healthcheck. |
| `k8s` apply succeeded but Deployment not Ready | Image pull error, resource limits, missing Secret/ConfigMap, or readinessProbe. | Inspect Deployment/Pod status and events; verify `wait_timeout` and probes. |
| Re-running creates extra duplicate instances | Unstable filters/name/tags, changed creation parameters, or failing to match existing resource. | Define stable resource identity/IDs and module/provider idempotency rules. |
| Role runs against wrong staging/production hosts | Overly broad inventory plugin filters, host in multiple groups, or wrong `--limit`. | Enforce environment tags, verify graph/hostvars, and separate IAM accounts. |
| Works in lab, fails in CI | Different SDK versions, missing IAM, no private subnet route, or different cache. | Pin collection versions, check identity/region, run in identical controller environment. |
| `--check` results differ from real run | Module cannot predict IPs or readiness for uncreated resources. | Test in a real sandbox, track costs and scope, never over-extrapolate check mode. |

When a wait step fails, do not silently skip ahead. Distinguish **provider failure**, **network unready**, **connection plugin error**, and **unhealthy application**, since each layer has a different fix and owner.

## 16. Multi-Host Operations After Resources Are Ready

While provisioning one VM and installing one package suffices for an early lab, multi-host fleets call for a controlled workflow:

1. **Tag resources:** environment, workload, owner, cloud account, and region. Confirm IAM and network scope.
2. **Provision approved counts:** create resources per desired state, keep IDs for traceability, and avoid stale hand-edited host lists.
3. **Wait and verify:** wait for provider, Ansible connectivity, cloud-init, and dependencies; surface timeouts explicitly.
4. **Configure by group:** apply roles and inventory vars, bound concurrency with `serial`, canary hosts, or small batches matching HA/quorum needs.
5. **Health check:** probe services from meaningful vantage points (host, controller, load balancer, or client). Transport readiness is only part of the picture.
6. **Update ownership records:** log resource IDs, inventory groups, playbook/role versions, runbooks, and owners.
7. **Controlled cleanup:** when resources are no longer needed, follow retention/backup policies and approvals; never bundle full teardown into routine configuration workflows.

On existing hosts, apply configuration in batches:

```yaml
---
- name: Configure fleet after inventory is updated
  hosts: env_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  tasks:
    - name: Wait for each host to be ready for Ansible
      ansible.builtin.wait_for_connection:
        timeout: 600
        sleep: 10

    - name: Gather facts after connection
      ansible.builtin.setup:

    - name: Verify only lab environment is targeted
      ansible.builtin.assert:
        that:
          - "'env_lab' in group_names"
        fail_msg: "This host does not belong to the approved lab group."
```

`serial: 1` limits execution to one host per batch; `any_errors_fatal: true` halts subsequent batches on unhandled errors. Neither option **rolls back** already updated hosts, so pair them with backups, rollback/replace workflows, and workload health checks.

## 17. Guided Practice Exercises

**Exercise A – In-memory inventory.** Run `01-local-inventory-demo.yml`. Record Play 1 and Play 2 outcomes, then retry with `--limit localhost` and explain why Play 2 does not run. Why does `add_host` not make the host a target inside Play 1 itself?

**Exercise B – Classify readiness levels.** For a new VM, design four checks: provider state, port 22, `wait_for_connection`, and HTTP health endpoint. Identify whether failures at each layer point to the cloud, network, OS, or application team.

**Exercise C – Dynamic inventory.** Use a lab AWS account authorized for `DescribeInstances`. Tag a sample instance `ManagedBy=ansible`, `Environment=lab`; run `ansible-inventory --graph` against `lab.aws_ec2.yml`. Evaluate what happens when tags change, the instance stops, or `cache` is enabled. No new EC2 creation is needed if practicing discovery only.

**Exercise D – `add_host` vs. `refresh_inventory`.** Design two workflows: (1) configure a freshly created instance immediately from module output, (2) rediscover all lab instances via an inventory plugin. Explain why each selects `add_host` or `refresh_inventory`, and why both require Play 2.

**Exercise E – Docker readiness.** On a lab Docker host, run `04-docker-web.yml` and record timestamps for three milestones: container reported started, port 18080 open, HTTP returning 200. Stop the service inside the test container to watch the probe fail. Restore the lab afterward.

**Exercise F – Kubernetes Deployment.** Using a lab cluster with namespace `lab` and proper RBAC, apply `05-k8s-deployment.yml`. Observe Deployment/Pod state before and after `wait`. Why does Deployment Available still not prove an external URL works?

**Self-check questions:**

1. How do `ec2_instance wait: true`, `wait_for`, `wait_for_connection`, and `uri` test different conditions?
2. Why is `add_host` not considered persistent inventory storage?
3. When should you use `refresh_inventory`, and how can inventory plugin caching affect it?
4. Why can passing `--limit localhost` prevent Play 2 from targeting a newly created host?
5. Does a `running` Docker container always need to be added to Ansible inventory?
6. Does Kubernetes `wait: true` automatically guarantee Ingress and DNS serve users?
7. What prerequisites are needed for the controller to SSH to an EC2 private IP?
8. Why must cloud idempotency tie to resource identity rather than only checking task `changed` status?

## 18. Official References

- [Ansible – `ansible.builtin.add_host`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/add_host_module.html): adding hosts to in-memory inventory and `--limit` scope.
- [Ansible – `ansible.builtin.meta`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html): `refresh_inventory`, reload behavior, and current-play boundaries.
- [Ansible – `ansible.builtin.wait_for`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html): waiting for ports, files, or conditions on the execution host.
- [Ansible – `ansible.builtin.wait_for_connection`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): waiting for Ansible connectivity and end-to-end module checks.
- [Ansible – `amazon.aws.ec2_instance`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_module.html): declaring EC2 instances, `state`, `wait`, and return values.
- [Ansible – `amazon.aws.aws_ec2` inventory](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html): filtering instances, `compose`, `keyed_groups`, caching, and filename rules.
- [Ansible – `community.docker.docker_container`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): container states, healthcheck options, and recreate risks.
- [Ansible – `kubernetes.core.k8s`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html): managing Kubernetes resources, `wait`, and `wait_condition`.
- [Ansible – `kubernetes.core.k8s_info`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_info_module.html): querying objects to verify actual conditions.

**Key takeaway:** In cloud and containers, **creating a resource**, **establishing connectivity**, and **application readiness** are three distinct outcomes. Define explicit wait conditions for each layer; use `add_host` to target a freshly created host within the same run, or dynamic inventory and `refresh_inventory` to discover from APIs, then transition to a subsequent play whenever configuring newly provisioned hosts.
