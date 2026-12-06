# Understanding Provisioners as a Limited Option Rather Than a Default Configuration Mechanism

Terraform is designed to describe infrastructure through desired state. We declare virtual machines, networks, disks, access permissions, and services supported by providers; Terraform analyzes dependencies, plans changes, and calls APIs to bring infrastructure to the declared state. This approach can be verified in advance via plans, tracked in state, and repeated reliably through CI/CD.

A provisioner is a supplementary mechanism for situations where Terraform lacks a suitable resource or API. It executes a command on the machine running Terraform or on the target machine at a specific point in a resource's lifecycle. Because commands can produce external effects that Terraform neither understands nor tracks completely, provisioners should be treated as a last resort. Using them as a default server configuration tool sacrifices many key benefits of the declarative model.

This lesson explains the types of provisioners, how they behave in plan/apply and state, alternatives that are usually better suited, and workflows for limiting risk when running commands is genuinely unavoidable.

## Learning Objectives

After this lesson, learners can:

- Distinguish provisioners from resources and configuration management tools.
- Explain the differences between `local-exec`, `remote-exec`, and `file` provisioners.
- Predict when a provisioner runs, the impact of command failures, and state limitations.
- Choose provider-native resources, cloud-init, image baking, or configuration management tools when they are more appropriate.
- Design a small provisioner with explicit trigger conditions, safe re-run behavior, and no credential exposure.

## 1. What Do Provisioners Do in Terraform?

A `provisioner` block attaches to the lifecycle of a resource. For creation-time provisioners, Terraform creates the resource first and then executes the command. For destroy-time provisioners, the command runs before Terraform destroys the resource under the conditions Terraform supports.

A provisioner is not a resource describing software state inside the machine. For example, a VM resource describes a virtual machine with its size, image, subnet, and provider-managed attributes. A `remote-exec` command might install Nginx on that machine, but Terraform does not understand that the machine's desired state is "Nginx version X installed and running." Terraform only knows the command was invoked during an apply.

This distinction shapes system design:

- Resources suit things that can be described and read back via provider APIs.
- Provisioners execute arbitrary actions; the outcomes are usually not represented as resource attributes.
- Configuration management tools suit maintaining software, services, configuration files, and policies on machines throughout their lifecycle.

Provisioners can help bridge a small automation step into infrastructure creation, but they cannot replace the resource model or configuration management tools.

### Three Common Provisioner Types

| Type | Where It Runs | Purpose | Limitations to Remember |
|---|---|---|---|
| local-exec | Machine running Terraform, such as a developer workstation or CI runner | Invoke a local script, update an integrated system, or run an auxiliary task | Shell environment, paths, permissions, and installed tools may differ across runners |
| remote-exec | Target machine over SSH or WinRM | Run commands on a newly created machine | Depends on network, credentials, remote access service, and machine readiness |
| file | Machine running Terraform sends files to target machine over configured connection | Copy a script or configuration file onto the machine | Does not manage versioning, ownership, lifecycle, or file consistency after copying |

### `local-exec`

`local-exec` runs on the machine executing Terraform, not on the newly created virtual machine. This is a common point of confusion when reading configurations. If a command invokes a local script, the script must exist and be executable on the runner. If the pipeline runs on Linux while a developer workstation runs Windows, shell commands may work in one environment and fail in the other.

Illustrative example:

~~~hcl
resource "terraform_data" "register_instance" {
  triggers_replace = [
    aws_instance.app.id
  ]

  provisioner "local-exec" {
    command     = "bash ${path.module}/scripts/register-instance.sh"
    working_dir = path.module
    interpreter = ["/bin/bash", "-c"]
  }
}
~~~

This snippet assumes the runner has Bash and the script is tracked in the repository. It illustrates where `local-exec` runs; it is not a required command for every project. If a script merely registers an external resource, consider using a corresponding provider so Terraform manages that object directly.

### `remote-exec`

`remote-exec` connects to the target machine via SSH or WinRM and executes the declared commands. Terraform needs the machine's address, account, authentication method, and connection timeout. The target machine must also have the remote access service running, and networking must permit the runner to connect.

Illustrative example of connection and commands:

~~~hcl
connection {
  type        = "ssh"
  host        = aws_instance.app.public_ip
  user        = "ubuntu"
  private_key = var.ssh_private_key
  timeout     = "5m"
}

provisioner "remote-exec" {
  inline = [
    "sudo install -d -m 0755 /opt/example",
    "sudo install -m 0644 /tmp/app.conf /opt/example/app.conf",
    "sudo systemctl enable --now example-app"
  ]
}
~~~

This is a fragment to explain structure; it must reside inside a resource supporting provisioners and requires a step that places the config file onto the machine before commands reference it. For Windows machines, connection settings and commands must match WinRM and PowerShell environments.

### `file` provisioner

The `file` provisioner copies a file or directory from the machine running Terraform to the target machine. It requires a `connection` block to identify the destination. Source files are read from the Terraform execution environment, so source paths must exist on the runner.

~~~hcl
provisioner "file" {
  source      = "${path.module}/files/app.conf"
  destination = "/tmp/app.conf"
}
~~~

Copying a file does not equal configuration management. If the file is edited manually afterward, Terraform does not compare target contents against the source file or restore it. If a configuration file must be maintained, choose a mechanism that can inspect and converge state regularly.

## 2. Why Provisioners Should Not Be the Default

### Terraform Does Not Fully Understand Command Side Effects

Terraform can analyze resource attributes and dependency relationships, but it cannot fully deduce every effect of a shell command. A script might install packages, modify files, create accounts, call APIs, start services, or delete data. Those changes do not automatically become resources in state.

Suppose a provisioner runs a command to install Nginx. After the initial apply, an operator removes Nginx manually. If the VM's attributes have not changed, the next plan typically has no reason to recreate the machine or re-run the provisioner. Terraform has no idea the Nginx package disappeared. This is the fundamental difference between an imperative action and managed desired state.

### Provisioners Run on Lifecycle Events, Not as Continuous State Reconcilers

Creation-time provisioners run when the resource is created. They do not re-run on every apply just to verify software configuration is still accurate. When a resource is replaced, provisioners bound to that lifecycle may run again; when there are no relevant changes, they generally do not run.

This makes provisioners unsuitable for tasks requiring ongoing maintenance, such as:

- Ensuring a service stays running and starts automatically after reboot.
- Keeping package versions consistent across multiple machines.
- Managing users, permissions, configuration files, and security policies.
- Detecting and remediating manual changes inside the operating system.

These tasks require configuration mechanisms capable of inspecting actual state and converging toward desired state.

### Commands May Not Be Idempotent

An idempotent command can run multiple times while yielding the same final outcome. For example, creating a directory if it does not yet exist is usually safer than unconditionally overwriting data. In practice, scripts can be re-run after an interrupted apply, resource replacement, or trigger change. If a script inserts duplicate records, provisions redundant resources, rotates keys at the wrong time, or deletes data, re-running can cause errors or unintended side effects.

You cannot rely on the assumption that a provisioner runs strictly once. Design scripts to check state before making changes, handle already-completed conditions, and return clear exit codes.

### Provisioner Failures Can Leave Resource State Hard to Handle

By default, when a creation-time provisioner fails, Terraform treats resource creation as incomplete and marks the resource as tainted so it can be replaced on the next apply. The actual impact depends on the resource holding the provisioner and what work completed before the command failed.

For example, a VM may have been created successfully, while the application installation script failed midway. Terraform cannot automatically determine which parts of the script ran and which did not. A subsequent apply may replace the entire machine even though the root cause was just a failed configuration command.

Provisioners support the `on_failure` attribute with values `fail` or `continue`. The default is `fail`. `continue` lets Terraform proceed despite a command failure, but it can cause a pipeline to report success while the machine is unconfigured. Only use `continue` when the step is genuinely non-essential, has separate error detection, and has a clear owner responsible for handling it.

### Execution Environments Increase Complexity

`local-exec` depends on the shell, operating system, environment variables, tools installed on the runner, and paths. `remote-exec` depends on DNS, firewalls, routing, SSH/WinRM, accounts, and machine readiness timing. A change in runner image or network policy can break a configuration that previously worked.

Additionally, a command that works on a developer workstation is not guaranteed to work in CI. Every script dependency must be identified, versioned, and tested in an environment matching the actual runner.

### Provisioners Expand Access Surface and Secret Risk

`remote-exec` requires access to target machines. Opening SSH or WinRM broadly for runners increases the attack surface. Passing private keys, passwords, or tokens via commands, logs, environment variables, or uploaded files can expose credentials across multiple channels.

Marking a variable `sensitive` causes Terraform to mask values in some outputs, but it does not replace secret management. Do not commit keys to repositories, pass secrets directly in commands, print sensitive variables to logs, or treat user data or bootstrap files as secure secret vaults. Prefer workload identities and secret managers so machines fetch secrets at runtime with least privilege.

## 3. Better-Suited Alternatives

Before adding a provisioner, define the exact desired outcome and choose the tool that owns that outcome.

| Need | Option to Consider First | Reason |
|---|---|---|
| Creating VMs, disks, networks, firewalls, load balancers, or access permissions | Provider-supplied resources | Terraform can plan, read state, and manage lifecycle via APIs |
| Running initial configuration at boot | cloud-init, user data, custom data, or platform startup scripts | The machine initializes itself using platform mechanisms, reducing the need to open SSH from runners |
| Pre-installing base packages and applications before machine creation | Image baking, such as an image pipeline with Packer | New machines start from a standardized image, reducing startup time and steps |
| Maintaining packages, services, users, and config files over time | Ansible, Puppet, Chef, Salt, or an existing configuration management system | Can inspect and converge configuration state after initial creation |
| Deploying applications, migrations, or version releases | Deployment pipelines, release tools, or application orchestration systems | Separates application lifecycle from infrastructure lifecycle and supports release rollbacks |
| Creating objects in an external service | Dedicated provider/API | Objects are modeled as resources and managed via state |

### Provider-Native Resources

If a provider already offers a resource for the object you need to create, use that resource. For instance, instead of invoking a shell command to create a firewall rule, declare the corresponding firewall resource. Terraform understands the desired attributes, can compare them with API state, and can plan updates or deletions.

Managing objects as resources also clarifies the dependency graph. One resource can directly reference outputs of another, creating natural dependencies. A provisioner merely describes a command, so Terraform cannot infer all objects that the command creates.

### cloud-init and User Data

Many platforms support passing initialization data to machines at boot. cloud-init or an equivalent mechanism can create users, install packages, write files, configure services, and run startup scripts. Runners do not need direct administrative connections to the machine just for initial steps.

Boot-time initialization still requires careful design: scripts need logging, error handling, scoped permissions, and safe re-run behavior if the platform restarts. User data content may also be stored in state or exposed via platform metadata; never put long-lived secrets in it. Have machines retrieve secrets from a secret manager using an assigned identity.

### Image Baking

If multiple machines require the same software foundation, consider building a standardized image before deployment. Images can include a patched OS, monitoring agents, runtimes, and base packages. Terraform then simply creates machines from the tested image.

Image baking makes initialization more predictable, reduces network dependencies at boot time, and shortens machine readiness time. You must manage image versioning, patching workflows, testing, and deprecation of old images.

### Configuration Management Tools

If the requirement is keeping dozens or hundreds of machines consistently configured, a configuration management tool is usually a better fit than provisioners. Such tools can inspect packages, services, files, users, and permissions; detect differences; and apply needed changes.

Terraform can still create the infrastructure and supply addresses, identities, or connection details to the configuration management system. Both tools should maintain clear ownership boundaries: Terraform manages infrastructure resources; the configuration tool manages state inside the machine.

## 4. When Is a Provisioner Acceptable?

A provisioner can be a reasonable option when all of the following hold true:

1. No provider resource or platform mechanism exists to perform the work.
2. It is a small, narrowly scoped operation tied clearly to a lifecycle event.
3. The command is safe to re-run or has a recovery path if interrupted.
4. Its effects are observable, bounded by timeouts, and return reliable exit codes.
5. Access permissions are scoped down and secrets are delivered via appropriate channels.
6. The operations team understands Terraform does not fully manage state produced by the command.

Acceptable examples to consider: calling an internal script to register a newly created machine's ID into a legacy system with no provider, or performing a tiny bootstrap step in a temporary environment when the platform lacks a suitable initialization mechanism.

The following situations are usually signs to pick a different approach:

- Installing and maintaining the entire application stack on every machine.
- Running critical database migrations inside the same apply that creates machines.
- Configuring firewalls, DNS, users, IAM, or services that already have dedicated resources.
- Handling backups, data deletion, or permission revocation inside a destroy-time provisioner.
- Passing passwords, long-lived tokens, or private keys in commands.
- Using fixed `sleep` commands to mask the lack of a readiness signal.

## 5. Organizing Provisioners with `terraform_data` When Genuinely Needed

Terraform includes a built-in resource named `terraform_data` starting in Terraform 1.4. This resource stores data in state and can attach an auxiliary action into the dependency graph without placing provisioners directly onto primary infrastructure resources. One pattern uses it to re-trigger an action when a set of input values changes.

The example below assumes `aws_instance.app` exists, `bootstrap.sh` resides in the module, and `ssh_private_key` is supplied from a secure secret source:

~~~hcl
variable "ssh_private_key" {
  type      = string
  sensitive = true
}

resource "terraform_data" "bootstrap" {
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh")
  ]

  connection {
    type        = "ssh"
    host        = aws_instance.app.public_ip
    user        = "ubuntu"
    private_key = var.ssh_private_key
    timeout     = "5m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 700 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh"
    ]
  }
}
~~~

This pattern reflects several deliberate decisions:

- `terraform_data` depends on the VM through references to the machine's ID and address.
- When the machine ID changes, `terraform_data` must be replaced and the bootstrap step runs again.
- When the script content changes, `filesha256` yields a new value; `terraform_data` is replaced to re-execute the bootstrap step.
- Trigger changes replace `terraform_data`, not the referenced virtual machine itself.
- `timeout` bounds how long Terraform waits to connect. In real deployments, ensure the machine is ready to accept connections before running commands.

`terraform_data` does not turn provisioners into a convergent configuration mechanism. It simply expresses more clearly when an auxiliary action should run. If a package is removed manually after bootstrap, unchanged machine IDs and script hashes mean Terraform still will not re-run that step.

Do not insert this pattern into modules merely to have a place to run scripts. Check cloud-init, image baking, provider resources, and configuration tools first. If a provisioner is still required, keep scripts small, versioned, and independently tested.

### Designing Safe Re-Runnable Bootstrap Scripts

A simple script should inspect state before making changes. Illustrative example on an `apt`-based OS:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y nginx
fi

sudo systemctl enable nginx
sudo systemctl start nginx
~~~

This script avoids reinstalling the package if the `nginx` binary is already present, while enabling and starting the service to match the desired state. This is an example for Debian/Ubuntu environments only; clearly specify the OS, package versions, and security update strategy in real systems.

For user creation, permission grants, external service registration, or data modifications, check existence conditions and design handling for partial completion. Idempotence is not merely checking whether a single file exists; it must reflect the true state the system needs to maintain.

## 6. Lifecycle Details to Understand Before Using Provisioners

### Creation-Time Provisioners

Creation-time provisioners run during resource creation. They normally do not re-run when the resource has no changes requiring creation or replacement. If the resource is replaced, commands may run again on the new resource.

Consider a case where apply creates the machine successfully, but the bootstrap command fails. The machine may already exist while the new software is only partially installed. If the default `fail` behavior remains, Terraform marks the associated resource as tainted for replacement on the next apply. Before re-running, determine how far external side effects progressed and whether the script is safe to run repeatedly.

### Destroy-Time Provisioners

Provisioners can set `when = destroy` to run a command before a resource is destroyed. Do not rely on destroy-time provisioners for critical cleanup tasks. Commands may not execute in certain lifecycle paths—such as when a resource block is removed from configuration in a way that leaves Terraform without the provisioner block to run, or when a resource is tainted. A destroy run can also be interrupted by connection or script errors.

If an external object must be deleted, prefer a corresponding resource so Terraform manages its lifecycle. If permissions must be revoked or data protected, use a dedicated operational workflow with result verification and retry capability.

### `depends_on` and Readiness

Attribute references typically establish natural dependencies. `depends_on` can add ordering when a dependency cannot be expressed via references. However, resource creation order does not mean services inside a machine are ready.

For example, the platform API reporting a VM as created does not mean SSH is ready or the application has started. If a provisioner must connect, implement bounded readiness waiting and check specific conditions. A fixed `sleep` statement merely delays failures; it does not prove the machine is ready.

### `triggers_replace`

With `terraform_data`, `triggers_replace` defines values whose changes cause replacement of the `terraform_data` resource. This explicitly declares that an auxiliary action must run again when an input changes. Choose meaningful triggers: machine ID, script hash, or configuration version to apply.

Do not place continuously changing or unrelated values inside `triggers_replace`. If triggers change on every plan, actions will re-run unnecessarily. Also do not confuse replacing `terraform_data` with replacing the target machine; the two resources have independent lifecycles.

## 7. Relationship with Plan, Apply, State, and CI/CD

### Plans Do Not Fully Simulate Commands

`terraform plan` shows what Terraform intends to create, update, replace, or destroy according to provider-managed attributes. A plan cannot accurately predict every effect of an arbitrary shell command. A command might call other APIs, alter data, or depend on external state at runtime.

Therefore, when reviewing plans, review both provisioner code and invoked scripts. A plan showing only resource creation could hide a script that opens network ports, creates accounts, or deletes data. Scripts must be reviewed like deployment code capable of mutating systems.

### State Is Not an In-Machine Software Inventory

Terraform state tracks Terraform-managed resources and the data needed to map them to real objects. It does not automatically become a complete inventory of packages, processes, files, and OS configurations created by provisioners.

Refreshing state from the provider does not automatically inspect every change inside a machine either. Consequently, infrastructure-layer drift can be detected by providers, while software-configuration drift requires other tools to detect.

### Backends and State Locking Do Not Make Scripts Transactional

Remote backends and state locking help multiple users or pipelines work safely on the same state, preventing concurrent Terraform runs from overwriting state simultaneously. However, state locking does not make `remote-exec` commands atomic transactions. If apply is interrupted after a script modifies a machine but before Terraform completes, external side effects may still persist.

Pipelines should capture sufficient logs for investigation without leaking secrets, restrict who can run apply, and establish recovery procedures when bootstrap steps fail. Before retrying, determine what the script already completed.

### A Controlled CI/CD Workflow

A sound workflow can include:

1. Format checking and validating Terraform configuration.
2. Generating a plan in an environment with required state read permissions.
3. Reviewing infrastructure changes alongside all related provisioner scripts.
4. Applying through a controlled pipeline using short-lived, least-privilege identities.
5. Verifying machine readiness and application health via signals independent of a command returning exit code 0.
6. Recording deployed image, script, and configuration versions for auditing and investigation.

If application deployment has an independent lifecycle, place it in an application pipeline. That way, releasing a new application version does not force VM replacement or re-running the entire infrastructure provisioning workflow.

## 8. Security When Provisioners Must Connect to Machines

When `remote-exec` or `file` provisioners require SSH/WinRM, apply these principles:

- Permit only authorized runners or deployment systems to connect to target machines; avoid exposing administrative ports to the entire Internet.
- Use dedicated automation accounts, grant only required permissions, and maintain revocation procedures.
- Prefer workload identities or short-lived credential issuance. If SSH keys are unavoidable, inject them via CI secret stores and rotate per policy.
- Never write keys, passwords, tokens, or secret content into HCL, repositories, command lines, or logs.
- Do not treat `sensitive = true` as encryption or removal of secrets from all storage locations.
- Verify host identities and configure connections securely; never disable host key verification just to bypass connection errors.
- Run scripts with minimal privileges. Use `sudo` only for commands genuinely requiring administrative rights.
- Restrict the contents of files sent by the `file` provisioner, set proper file permissions, and remove temporary files afterward if needed.
- Avoid passing secrets via user data or readable metadata. Have machines retrieve secrets from a secret manager using an assigned identity.

With `local-exec`, the runner is also part of the trust boundary. Runners may hold access to state, cloud credentials, and repositories. Never execute scripts from unreviewed sources; restrict runner permissions and separate pipelines allowed to deploy from pipelines that only validate code.

## 9. Real-World Scenario: Deploying a Web Server

A team needs to create a web server for an application. The initial approach creates a VM and uses `remote-exec` to update the OS, install Nginx, download application code, write configs, create users, register a service, and start the application.

This bundles multiple responsibilities into one script. If downloading code fails after Nginx is installed, the next apply may have to deal with a tainted resource or half-configured state. If the team edits a config file manually, Terraform does not know the file on the machine drifted. When the application releases a new version, application changes become tightly coupled to the machine lifecycle.

Split the requirements into distinct parts:

| Task Area | Appropriate Management Method |
|---|---|
| VM, subnet, firewall, and addresses | Provider Terraform resources |
| OS, runtime, and shared foundational agents | Pre-built and tested image |
| Initial boot config such as hostname or agent registration | Narrowly scoped cloud-init or startup script |
| Service configuration requiring maintenance and drift remediation | Configuration management tool |
| Application versions, migrations, and rollouts | Application deployment pipeline |
| Registering machine ID in a legacy system with no provider | Potentially a small provisioner with explicit triggers and verification |

Once separated, Terraform owns infrastructure lifecycle. The image pipeline owns building machine foundations. Configuration management owns OS state. The application pipeline owns releases. Provisioners remain only a narrow bridge where no API or integration mechanism exists.

## 10. Decision Process Before Adding a Provisioner

Before writing a `provisioner` block, answer each question in sequence:

1. **What outcome needs to be managed?** If it is an infrastructure object, look for a provider resource.
2. **Does the platform provide built-in initialization?** Check cloud-init, user data, custom data, startup scripts, or images.
3. **Is this configuration that must be maintained over time?** If yes, use a configuration management tool or an appropriate convergence mechanism.
4. **Can it be decoupled from infrastructure lifecycle?** If it is application deployment or a migration, move it to a dedicated pipeline.
5. **Is a provisioner truly unavoidable?** Document the reason and scope of impact.
6. **What causes it to re-run?** Declare meaningful triggers, especially when using `terraform_data`.
7. **What happens on partial failure or re-run?** Design idempotence, timeouts, exit codes, and recovery steps.
8. **Which permissions and secrets does it use?** Restrict permissions and protect credentials and logs.
9. **Who verifies the result?** Ensure independent health checks or verification run after apply.

If lifecycle, state, and recovery questions cannot be answered clearly, the provisioner is not ready to enter a deployment pipeline.

## 11. Common Errors and Resolution

| Symptom | Common Cause | Resolution |
|---|---|---|
| `local-exec` works on developer laptop but fails in CI | Runner lacks shell, tools, or env vars; paths differ | Define runner environment, pin tool versions, and test scripts in the same runner type |
| `remote-exec` timeout | Machine not ready, bad route/firewall, SSH/WinRM not up yet | Check machine state, DNS, routes, security rules, and readiness; set finite timeout |
| Connection refused / denied | Wrong user, wrong key, remote access service disabled, or bad key permissions | Verify account, key permissions, SSH/WinRM config, and OS logs |
| Apply fails after machine is created | Provisioner failed mid-execution | Inspect applied side effects, read logs, assess tainted state, retry only if script is safe |
| Provisioner does not run after script edit | Resource holding provisioner was not created or replaced | With `terraform_data`, put script hash in `triggers_replace`; evaluate whether to move to config management |
| Machine configured but Terraform misses drift | Script side effects are not provider-managed | Use configuration auditing tools or move state to an appropriate resource |
| One apply creates duplicate objects | Script is not idempotent or trigger fired multiple times | Check existence before creation, use API idempotency keys, and record state |
| Destroy fails to clean up auxiliary resources | Destroy-time provisioner skipped or cleanup command failed | Manage auxiliary objects as separate resources or use a verified cleanup workflow |

## 12. Practice Exercises

### Exercise 1: Tool Selection

A team needs to:

- Create a security group for application machines.
- Install the same monitoring agent on every new machine.
- Ensure the agent always stays at an approved version.
- Call a legacy API to register the machine code after creation.

Categorize each requirement into Terraform resource, image/cloud-init, configuration management tool, or provisioner. For each choice, explain who owns the state and how drift is detected.

Hint: the security group should be managed by a provider resource. Foundational agents can be baked into an image or installed at boot; keeping versions compliant suits configuration management. Calling the legacy API may be a provisioner if no better provider or integration exists, but it needs duplicate-registration guards and result verification.

### Exercise 2: Reading Triggers

Consider the configuration:

~~~hcl
resource "terraform_data" "bootstrap" {
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh")
  ]
}
~~~

Answer:

1. When the machine ID changes, which resource is replaced?
2. When the script content changes while the machine ID stays the same, what happens?
3. If someone manually removes a software package on the machine without changing the machine ID or script, will Terraform automatically re-run bootstrap?

Answer: `terraform_data` is replaced whenever one of its triggers changes. It does not automatically replace the application VM just because a trigger changed. If a package is manually removed while triggers remain unchanged, Terraform does not automatically know to re-run bootstrap.

### Exercise 3: Error Handling

A `remote-exec` successfully installed a package, wrote a configuration file, and then failed while starting the service. Apply returned an error. Outline the handling procedure before retrying: where to check logs, identifying which resource is tainted, verifying whether the script is safe to re-run, verifying the service, and deciding whether to fix the config or replace the machine.

The goal of this exercise is avoiding blind retries. You must understand the machine's actual state and completed side effects before letting Terraform execute the next plan.

## 13. Self-Check

**Question 1.** Where does `local-exec` run?

- A. On the newly created virtual machine.
- B. On the machine running Terraform.
- C. On the provider control plane.
- D. On the remote state backend.

Answer: B. `local-exec` runs on the machine executing Terraform, so the runner's shell and tools directly affect the outcome.

**Question 2.** Why is `remote-exec` unsuitable for maintaining long-term software configuration?

- A. Because `remote-exec` cannot run shell commands.
- B. Because it only works on Windows machines.
- C. Because it does not continuously inspect and converge software state inside the machine.
- D. Because Terraform does not support dependency graphs.

Answer: C. Provisioners run on lifecycle events; they do not replace a configuration management system capable of detecting and fixing drift.

**Question 3.** When a creation-time provisioner fails under default behavior, what can happen?

- A. Terraform always deletes the entire state.
- B. The associated resource can be marked tainted for replacement on the next apply.
- C. Terraform automatically fixes all errors in the script.
- D. Terraform ignores the error and always reports success.

Answer: B. Terraform cannot determine all side effects that occurred inside the command, so the resource may be marked tainted. Inspect actual state before retrying.

**Question 4.** When should a provider resource be used instead of a provisioner?

- A. When creating an object that the provider already supports as a resource.
- B. When wanting to run arbitrary shell commands on the runner.
- C. When wanting to bypass state.
- D. When wanting to hide all changes from the plan.

Answer: A. Resources allow Terraform to manage lifecycles and read object state through APIs.

## Conclusion

Provisioners serve as a small connector in special cases, but they do not provide a complete state management model for software inside a machine. Prefer provider resources for infrastructure, cloud-init or images for initialization, configuration management tools for OS state, and separate pipelines for application releases. When a provisioner is the only viable option, restrict its scope, declare clear triggers, design safe re-runnable commands, protect credentials, and verify results after apply.
