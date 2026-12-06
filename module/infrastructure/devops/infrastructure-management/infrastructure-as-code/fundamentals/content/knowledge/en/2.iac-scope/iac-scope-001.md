# Distinguishing Infrastructure Provisioning and Configuration Management

In Infrastructure as Code (IaC), an environment can be described and reproduced using code instead of relying on manual operations. However, to organize code clearly and operate safely, it is necessary to distinguish two groups of tasks that often go together: **infrastructure provisioning** and **configuration management**.

Infrastructure provisioning creates the resources that the system needs to operate. Configuration management brings those existing resources into the desired software and operational state. The two tasks have a dependency relationship: a server must exist and be ready before software packages can be installed or services configured on that server.

## 1. What is infrastructure provisioning?

Infrastructure provisioning is the process of creating, modifying, or retiring foundational resources according to a declared description. Resources can be virtual machines, networks, subnets, load balancers, disks, managed databases, service accounts, or related access permissions.

A provisioning description typically answers the following questions:

- Which resources are needed?
- In which region, network, or environment do the resources reside?
- Which resources depend on which other resources?
- What are the size, capacity, accessibility, and protection policies?
- When requirements change, which resources are created, updated, or replaced?

For example, to run a web application, the provisioning step might create a private network, two subnets, firewall rules, a group of virtual machines, and a load balancer. The result of this step is a set of resources with specific identifiers and connectivity relationships. The virtual machines may have been created successfully, yet still might not have a web server installed or the right application configuration.

Tools such as Terraform are often used to describe and manage the lifecycle of infrastructure resources. The tool compares the desired description against the known state, plans changes, and performs the necessary operations through the platform's API.

## 2. What is configuration management?

Configuration management is the process of establishing and maintaining the desired state inside a server, operating system, or service. This work usually begins once the foundational resources already exist and are accessible.

A configuration description typically answers the following questions:

- Which packages and versions need to be installed on the server?
- How should user accounts, groups, and access permissions be set up?
- Which configuration files need what contents, ownership, and permissions?
- Which services must be running, enabled at boot, and reloaded when configuration changes?
- Across how many machines must these settings be applied consistently?

For example, after a web virtual machine is provisioned, the configuration management layer can install Nginx, create a deployment account, place the virtual host configuration file in the right location, configure the service to start automatically, and ensure Nginx is running.

Tools such as Ansible, Puppet, and Chef are commonly used for this group of tasks. They can inspect the current state and then apply the necessary changes so the system reaches the declared state.

## 3. Comparing the two scopes of work

| Aspect | Infrastructure provisioning | Configuration management |
|---|---|---|
| Goal | Make foundational resources exist and connect properly | Make the operating system and services inside resources configured properly |
| Common targets | Networks, subnets, virtual machines, disks, load balancers, cloud services | Software packages, users, configuration files, services, runtime parameters |
| Core question | Which resources need to be created or changed? | How must existing resources be configured? |
| Output | Resources with identifiers, attributes, and dependency relationships | Servers or services with the desired configuration and operational state |
| Typical execution time | When creating an environment or changing infrastructure structure | After servers/services are ready and whenever configuration needs updating |
| Typical changes | Creating a subnet, changing VM type, increasing disk size | Installing patches, editing Nginx config, creating users, enabling services |
| Tracking mechanism | Usually maintains state to map real resources to declared configuration | Usually checks state on target machines and applies missing tasks; exact mechanism varies by tool |
| Example tools | Terraform, OpenTofu, Pulumi, cloud provider IaC tools | Ansible, Puppet, Chef, Salt |

The boundary in the table is a boundary of **responsibility**, not a rigid rule that each tool can only perform one kind of task. Some provisioning tools can pass initialization data into virtual machines; some configuration management tools can also call APIs to create cloud resources. When one tool can do both, the operations team still needs to clearly define which part is responsible for each resource and each attribute.

### State and configuration state

In infrastructure provisioning, state typically helps the tool record which resource corresponds to which declaration block, along with the identifiers and attributes needed to plan changes. With Terraform, the state file is critical operational data; it must be stored and protected appropriately, especially when multiple people collaborate.

In configuration management, the tool typically reads the actual state on the target machine, compares it with the declaration, and applies tasks to converge toward the desired state. For example, if Nginx is not yet installed, the tool installs it; if it is already installed properly and running, the next run does not need to repeat that change. Some configuration management platforms also include a control server or their own database, so you should not assume all tools share the same state model.

## 4. Repeatability and convergence

Both infrastructure provisioning and configuration management must support repeatable operations. When running the same description again with unchanged inputs, the system should not create duplicate resources or repeatedly alter configurations that are already correct.

Two common concepts are:

- **Idempotency:** performing the same operation multiple times yields the same final result. For example, declaring that a package must be in the `present` state does not mean reinstalling that package on every run.
- **Convergence:** the process of bringing the actual state closer to the desired state. If someone manually edits a configuration file after automation has run, the next application run can restore the declared contents.

Not every provisioning operation is non-disruptive when repeated. Changing a resource attribute may cause the platform to replace the resource, reboot a machine, or interrupt connectivity. Therefore, repeatability must go hand in hand with reviewing the change plan and understanding resource lifecycle impacts.

## 5. Example: deploying a web server

Suppose the development team needs a web server in a private network. The work can be divided into two layers.

### Provisioning layer with Terraform

The following example illustrates declaring a virtual machine. Variables and network details are provided from the environment configuration:

~~~hcl
resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [var.web_security_group_id]

  tags = {
    Name        = "web-01"
    Environment = var.environment
  }
}
~~~

This declaration block asks the platform to create a virtual machine with the chosen image, instance type, subnet, and security group. It does not by itself fully describe how to install Nginx, the contents of the web configuration file, or the state of the application inside the operating system.

Before applying, the operator reviews the plan to see which resources will be created, updated, or replaced. After provisioning, the virtual machine's address or identifier can be placed into an inventory for the configuration step to use.

### Configuration management layer with Ansible

Once the server has booted and is reachable over SSH, a playbook can set up Nginx:

~~~yaml
- name: Configure web servers
  hosts: web
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Install the site configuration
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload Nginx

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
~~~

The playbook assumes the inventory already has a `web` group with reachable servers. The package task ensures Nginx is present; the service task ensures the service is running and enabled at boot; the template task manages the contents of the configuration file. The handler reloads Nginx only when the configuration file changes.

### Coordination flow

~~~mermaid
flowchart TD
    A["Declare desired infrastructure"] --> B["Review provisioning plan"]
    B --> C["Terraform creates network and VM"]
    C --> D["Wait for server readiness"]
    D --> E["Add machine address to inventory"]
    E --> F["Ansible installs packages and applies configuration"]
    F --> G["Verify services and application"]
    G --> H["Monitor drift and update when needed"]
~~~

This flow shows that the two automation layers have different outputs and input conditions. Provisioning provides resources and connectivity information; configuration management uses that information to set up software. A virtual machine in the `running` state is not enough to conclude that the application is ready: connectivity, services, listening ports, and application-level responses must be verified.

## 6. Defining boundaries when designing IaC

When deciding whether a change belongs to provisioning or configuration management, examine the object directly being modified:

- If the change creates, deletes, or adjusts a platform resource, it is usually infrastructure provisioning. Examples: adding a subnet, changing a VM type, increasing volume size, or creating a load balancer.
- If the change configures contents or behavior inside a server or service, it is usually configuration management. Examples: installing Nginx, replacing a configuration file, adding a system account, or tuning service parameters.
- If the change sits on the boundary between the two layers, clearly define the owner of each attribute. For example, Terraform can pass `user_data` to run an initial bootstrap step, while Ansible manages the long-term Nginx configuration. Avoid letting both overwrite the same file or manage the same setting without a clear convention.

Some practical decisions:

| Change to perform | Typical appropriate layer | Reason |
|---|---|---|
| Create network and subnets for an application | Infrastructure provisioning | These are platform network resources |
| Create a virtual machine with a specific instance type | Infrastructure provisioning | Defines compute resources |
| Install Nginx on Linux | Configuration management | Modifies software packages inside the OS |
| Manage contents of /etc/nginx/nginx.conf | Configuration management | Modifies a service configuration file |
| Create a security group for HTTPS port | Infrastructure provisioning | Adjusts network policy at the platform layer |
| Create a deploy user on Linux | Configuration management | Modifies an account inside the OS |
| Increase cloud volume capacity | Infrastructure provisioning | Changes storage resource capacity |
| Extend the filesystem inside the machine | Configuration management or server operations procedure | Modifies storage structure at the OS level |

For borderline cases, explicitly document which tool owns the resource, which tool owns the attribute, and the execution order. An attribute should have a single authoritative management source to prevent two processes from repeatedly overwriting each other.

## 7. Organizing a safe workflow

An IaC workflow can be organized into the following steps:

1. **Declare and review inputs:** specify the environment, deployment region, resource sizing, access permissions, and dependencies. Do not put secrets directly into source code.
2. **Review the provisioning plan:** inspect create, update, replace, or delete operations. Pay special attention to changes that could cause data loss or service disruption.
3. **Provision and wait for readiness:** apply the infrastructure configuration, then verify that the server or service is actually reachable. An API returning success does not guarantee the operating system is ready.
4. **Apply configuration:** provide the inventory or connection details to the configuration management tool; run tasks for package installation, account creation, and configuration file deployment.
5. **Verify results:** confirm the service is running, required ports are reachable, and the application responds properly. Check mode can be used before applying if the tool and modules support it completely.
6. **Monitor drift:** periodically compare the actual state against the desired description. When manual changes are detected, determine whether they are intentional changes to codify or drift to remediate.

In CI/CD, the two layers can be two consecutive stages or two pipelines with a dependency condition. The provisioning pipeline must output the required connection information; the configuration pipeline should run only once the resources are ready. For shared environments, locking or coordination mechanisms are needed to prevent concurrent runs from modifying the same state or group of servers simultaneously.

Secrets such as private keys, passwords, tokens, and database connection details must be retrieved from a secrets management system or an appropriate secret provisioning mechanism. Do not record secret values in source code, plan outputs, CI logs, or state files without understanding how the tool stores and protects that data.

## 8. Common mistakes

**Assuming a successfully created server means the application is ready.** Provisioning only proves the resource was created by the platform as requested. You must wait for the operating system to boot, establish connectivity, and finish configuration before testing the application.

**Letting multiple tools manage the same attribute.** For example, a bootstrap process writes contents to an Nginx file while an Ansible playbook also manages that same file. A later run can overwrite the earlier run's changes. Assign one authoritative management source per attribute.

**Failing to handle readiness time and dependencies.** A virtual machine may have been created while SSH is not yet active, or a cloud service has not finished initializing. The workflow needs readiness checks and bounded retries instead of assuming the resource is immediately usable after the creation API returns.

**Modifying the environment only through manual operations.** Manual changes not reflected in code create configuration drift. When a change is a valid requirement, update the code and workflow; otherwise, bring the system back to the declared state after evaluating the impact.

**Ignoring resource replacement or deletion in the plan.** A small change in code can cause the tool to replace a virtual machine or storage resource. Review the plan, check data protection policies, and choose an appropriate deployment window before applying.

## 9. Key takeaways

Infrastructure provisioning is responsible for making foundational resources exist with the right structure, attributes, and dependency relationships. Configuration management is responsible for establishing and maintaining the software, operating system, and service state inside those resources.

When combining both layers, keep ownership boundaries clear, pass outputs from the provisioning step to the configuration step, verify readiness before deploying, and monitor drift after deployment. This organization makes environments consistently reproducible, changes reviewable, and incidents easier to trace.
