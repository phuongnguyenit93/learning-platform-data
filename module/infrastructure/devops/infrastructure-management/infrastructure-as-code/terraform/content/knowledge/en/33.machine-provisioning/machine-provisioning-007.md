# Evaluating Execution Timing, Failures, and Repeatability of Provisioners

Provisioners allow Terraform to run commands or transfer files when a resource is created or destroyed. This capability helps when you need a configuration step that the provider does not support directly, but it also introduces an imperative step into the infrastructure lifecycle. To use provisioners safely, you must know exactly where commands run, when they run, what conditions indicate the machine is ready, and what happens if a command fails or runs again.

In Terraform modules, provisioners should be treated as a last resort. Prefer provider-managed resources, initialization mechanisms like cloud-init or user data, pre-built images, and dedicated configuration management tools. Those mechanisms express desired state more clearly and generally recover better when `apply` runs multiple times.

## 1. How Do Provisioners Participate in the Resource Lifecycle?

Terraform does not execute provisioners during `terraform plan`. Provisioners run during the `apply` phase, bound to a resource creation or destruction event. Therefore, a successful plan does not prove the machine has booted, services are running, or configuration scripts will succeed.

| Provisioner Type | Execution Location | Common Tasks |
| --- | --- | --- |
| `local-exec` | Machine or runner executing Terraform | Invoke local tools, generate auxiliary files, call APIs, or run orchestration commands |
| `remote-exec` | Target machine via SSH or WinRM | Run commands on a newly created machine |
| `file` | Reads files from the machine executing Terraform and transfers them to the target | Upload scripts, configurations, or required content to a remote machine |

By default, provisioners run at creation time. A provisioner with `when = destroy` runs during resource destruction before Terraform asks the provider to delete that resource. Multiple provisioners within the same resource execute in declaration order. A `connection` block can sit at the resource level to be shared across remote provisioners, or inside an individual provisioner.

```hcl
resource "aws_instance" "app" {
  # Infrastructure attributes such as ami, instance_type, and subnet are declared here.

  connection {
    type        = "ssh"
    host        = self.public_ip
    user        = "ubuntu"
    private_key = file(var.ssh_private_key_path)
    timeout     = "10m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 0755 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh",
    ]
  }
}
```

In the example's connection block, `self.public_ip` references an attribute of the instance being configured. This tells Terraform that the provisioner depends on that resource's address. The machine executing Terraform still needs a network path to the target machine, valid credentials, and appropriate permissions.

With `local-exec`, commands run in the Terraform execution environment. When using Terraform CLI locally, that is usually the operator's machine; with remote execution, it is the service's runner or agent. Never assume a `local-exec` command always runs on the configuration author's personal workstation.

## 2. Evaluating Machine Readiness Timing

A provider reports instance creation as successful once the platform-side resource creation operation finishes. That does not guarantee the OS has finished booting, cloud-init has finished, SSH is accepting connections, or the application is ready to serve. This is a common reason `remote-exec` runs too early.

Define readiness criteria according to the work to be performed:

- If running commands over SSH, verify the machine accepts connections and the authentication account has been created.
- If a script depends on cloud-init, wait for cloud-init to finish and check its exit status.
- If installing or verifying an application, confirm the service is active or a health endpoint returns the expected result.
- If accessing package repositories or registries, confirm DNS, routes, firewalls, and network access permissions are ready.

`connection.timeout` sets the upper bound for Terraform waiting to establish a connection. A timeout value does not replace an application readiness check: SSH may work while the service has not yet started.

A controlled approach uses a status-checking script with bounded retries and a finite deadline. The example below targets Linux machines with `timeout` and `systemctl`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Wait for cloud-init to finish, up to 5 minutes.
timeout 300s cloud-init status --wait

# Check the service up to 30 times, 5 seconds apart.
for attempt in $(seq 1 30); do
  if sudo systemctl is-active --quiet myapp; then
    echo "myapp is ready"
    exit 0
  fi
  sleep 5
done

echo "myapp was not ready after 150 seconds" >&2
exit 1
```

Bounding wait time ensures `apply` fails with a clear error if the machine never reaches the required state. In real environments, choose checks appropriate to the application; for example, a service may report `active` before finishing data initialization or accepting external connections.

Avoid using a fixed `sleep` command as the sole proof that a machine is ready. Fast-booting machines wait unnecessarily, while slow-booting machines may still not be ready when the delay ends. Bounded polling against an observable condition reflects readiness far more accurately.

## 3. Analyzing Execution Failures

When a provisioner fails, classify the error before retrying. A timeout message could stem from the machine still booting, a wrong address, a missing route, a security group blocking the port, SSH not running yet, or the runner lacking the matching key. Command errors can come from a script not being uploaded, missing binaries, wrong execute permissions, wrong working directory, or a process returning a non-zero exit code.

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| SSH/WinRM connection timeout | Machine address, DNS, routes, firewall, service port, boot time | Verify network path from the actual runner; confirm remote access service is ready; set a finite timeout |
| `Permission denied` | Wrong user, mismatched private key, key not installed, insufficient sudo rights | Confirm user and authentication setup; grant least-privilege permissions needed |
| `command not found` | Missing package or PATH differs from interactive sessions | Install dependencies explicitly; use proper command paths; log tool versions |
| Command returns non-zero exit code | Prerequisites unmet or script detected an error | Read stdout/stderr and target machine logs; identify the last completed step |
| `file` provisioner fails to transfer file | Wrong `source`, missing read permission, target directory missing or unwritable | Use `path.module`-based paths; create target directories and check permissions |
| Fails after partial modifications | Script produced side effects before hitting an error | Inspect actual state on the machine; make steps safe to re-run before applying again |

By default, if a creation-time provisioner fails, Terraform reports an error and marks the resource as `tainted`. A tainted resource is scheduled for replacement on the next apply. This happens because Terraform cannot know for certain how far the script altered the machine before failing. If `on_failure = continue` is configured, Terraform proceeds and ignores the provisioner error; this option also means the resource state may be unsatisfactory while `apply` continues.

```hcl
provisioner "remote-exec" {
  inline = ["sudo /usr/local/sbin/optional-report.sh"]

  # Use only when the task is genuinely optional for infrastructure state.
  on_failure = continue
}
```

Do not set `on_failure = continue` on installation or configuration steps required for the application to work. It can mask failures and leave a running yet unusable instance behind. When an error occurs, inspect Terraform logs and target machine logs, verify any side effects applied, and inspect whether the next plan proposes replacing the resource. Do not blindly re-run scripts or untaint resources without inspecting the actual machine.

## 4. Evaluating Repeatability

A script is idempotent when running it multiple times with the same inputs brings the system to the same desired state without creating unintended side effects. This property matters because provisioners can fail midway, resources can be replaced, or operators may need to recover from a failed apply.

Configuration scripts should prefer operations that declare target state:

- Install packages by name and desired state using the package manager rather than downloading and installing a fresh copy on every run.
- Create directories with explicit permissions; write configuration files with desired contents rather than appending the same line on every run.
- Create users or rules only after checking whether the identifier already exists; avoid generating random names on each execution.
- Restart services only when configuration changes; verify active status afterward.
- Design cleanup operations to handle cases where the object no longer exists safely.
- Log enough detail to determine which steps finished, without printing passwords, tokens, or secret keys.

An important distinction: a script may be idempotent, yet Terraform does not automatically re-run a provisioner whenever script contents change. Provisioners bind to resource lifecycles; if a resource is not recreated, editing a script file alone does not trigger a new provisioner run. When execution genuinely needs to track script versions, `terraform_data` can track values that trigger replacement.

```hcl
resource "terraform_data" "app_bootstrap" {
  # Re-run when the instance is replaced or script content changes.
  triggers_replace = [
    aws_instance.app.id,
    filesha256("${path.module}/scripts/bootstrap.sh"),
  ]

  connection {
    type        = "ssh"
    host        = aws_instance.app.public_ip
    user        = "ubuntu"
    private_key = file(var.ssh_private_key_path)
    timeout     = "10m"
  }

  provisioner "file" {
    source      = "${path.module}/scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "remote-exec" {
    inline = [
      "chmod 0755 /tmp/bootstrap.sh",
      "sudo /tmp/bootstrap.sh",
    ]
  }
}
```

`terraform_data` is a built-in Terraform resource introduced in Terraform 1.4. `triggers_replace` replaces this resource whenever an item in the list changes. In this example, the instance ID changes when the instance is replaced, and `filesha256` changes when script content changes. As a result, provisioners attached to `terraform_data.app_bootstrap` receive a new creation event to execute. Ensure the script remains idempotent: Terraform detecting a change only determines when to run, not whether the task succeeds or behaves safely when repeated.

Do not use `terraform_data` to turn all machine configuration into an opaque chain of scripts. Whenever work can be expressed via provider resources, cloud-init, pre-built images, or configuration management tools, prefer those approaches. Binding script hashes into `triggers_replace` also requires care because editing a script triggers re-execution and may impact live serving machines.

## 5. Destroy-Time Provisioners and Cleanup Limitations

Provisioners with `when = destroy` suit certain auxiliary revocation steps, but they must not be the sole mechanism guaranteeing data or external resources are cleaned up. Terraform can only run a destroy-time provisioner when the resource configuration still contains that provisioner at destruction time. If the entire resource block is deleted from configuration prior to destruction, Terraform no longer has the provisioner configuration to run. Destroy-time provisioners also face limitations in cases such as resources already marked `tainted` or resources using `create_before_destroy`.

```hcl
resource "aws_instance" "temporary" {
  # Instance attributes are declared here.

  provisioner "local-exec" {
    when    = destroy
    command = "./scripts/revoke-temporary-registration.sh ${self.id}"
  }
}
```

The example above invokes a script in the Terraform execution environment before the instance is destroyed. The script must exist on the runner, handle cases where the registration was already revoked safely, and not rely on a target machine that has already shut down. If revocation is critical, model the related resource via a provider or an operational workflow with independent retry and observability. Never rely on destroy-time provisioners to guarantee backups, mandatory data erasure, or secret revocation in all scenarios.

## 6. Evaluation Checklist Before Introducing a Provisioner into a Module

Before accepting a provisioner, answer the following questions:

1. Does the provider or platform service offer a resource or attribute that performs this work directly?
2. Should the work run on the runner or on the target machine? Does that execution environment have the needed network access, tools, and permissions?
3. What readiness condition proves the next step can run? Is that condition verified against actual state?
4. If the command fails after making partial changes, what state will the resource be in and what must operators inspect?
5. Could re-running the script create duplicate users, append duplicate config lines, create extra resources, or disrupt service?
6. Do script edits trigger new runs in a way that can be predicted and reviewed in the plan?
7. Can outcomes be observed via logs, exit codes, and health checks without exposing secrets?

If questions around timing, failure handling, and repeatability cannot be answered clearly, the provisioner is not ready for automated deployment pipelines. Clarify readiness conditions, design error handling, and verify idempotence first; only then evaluate plans and run `apply` in an appropriate environment.
