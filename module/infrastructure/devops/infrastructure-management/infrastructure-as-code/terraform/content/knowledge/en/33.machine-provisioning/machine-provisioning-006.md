# Distinguishing `local-exec`, `remote-exec`, and the `connection` Block

## Why Distinguish Them?

In Terraform, resources describe infrastructure that should exist, while provisioners allow running a command or script at a point in a resource's lifecycle. Three components often appear together—`local-exec`, `remote-exec`, and the `connection` block—yet they serve three distinct roles:

- `local-exec` runs commands on the machine executing Terraform, such as a developer workstation or a CI/CD pipeline runner.
- `remote-exec` connects to the target machine and executes commands on that machine itself.
- `connection` declares how Terraform connects to the target machine, typically via SSH or WinRM. This block supplies connection details to provisioners that require remote access; it does not execute commands itself.

The deciding factor when choosing a provisioner is where the command must execute. The term "local" is always interpreted from the perspective of the Terraform process, not necessarily the configuration author's personal computer.

## `local-exec`: Running on the Machine Executing Terraform

`local-exec` spawns a process on the machine currently running `terraform apply` or the corresponding lifecycle operation. It suits work that needs to happen in the control environment, such as recording a newly created machine's address, invoking an internal script, or sending data to another system.

The following example writes the VM's IP address to a file on the machine running Terraform:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  provisioner "local-exec" {
    command     = "printf '%s\\n' $INSTANCE_IP >> created-instances.log"
    interpreter = ["/bin/sh", "-c"]
    working_dir = path.module

    environment = {
      INSTANCE_IP = self.public_ip
    }
  }
}
```

In this example:

- `command` is the shell command executed on the machine running Terraform.
- `interpreter` specifies the program used to run the command. The example above targets an environment with `/bin/sh`; a Windows runner requires a Windows-compatible interpreter and command syntax.
- `working_dir` sets the working directory for the process. `path.module` points to the directory containing the current module.
- `environment` passes environment variables into the child process. `self.public_ip` reads an attribute of the instance being configured.

The command above does not automatically connect to the instance. If the script needs to call an API or reach the target machine, the machine running Terraform must have appropriate network connectivity, tools, and credentials. Consequently, `local-exec` is generally better suited for pipeline-side orchestration tasks than for installing software inside the VM.

## `remote-exec`: Running on the Target Machine

`remote-exec` executes commands on the machine that Terraform is creating or managing. Terraform must have a network path to that machine, authenticate successfully, and have permissions to run the requested commands.

The following example uses SSH to create a directory and a marker file on a Linux machine:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  connection {
    type        = "ssh"
    host        = self.public_ip
    user        = var.ssh_user
    private_key = file(var.private_key_path)
    timeout     = "5m"
  }

  provisioner "remote-exec" {
    inline = [
      "sudo install -d -m 0755 /opt/app",
      "sudo touch /opt/app/READY",
    ]
  }
}
```

Terraform creates the instance, waits for the SSH connection to become ready within the allowed timeout, and then sends and runs the commands in `inline` on the target machine. In this example, the `connection` block is placed at the resource level so it can be shared by any provisioners requiring remote access inside that resource. You can place `connection` inside a specific provisioner if you want connection settings to apply only to that provisioner.

`remote-exec` offers three ways to supply command content:

| Attribute | Usage |
|---|---|
| `inline` | A list of command strings to run on the target machine. |
| `script` | Path to a local script; Terraform transfers the script to the target machine and executes it. |
| `scripts` | A list of paths to multiple local scripts to transfer and execute on the target machine. |

Use only one of these three attributes in a single `remote-exec` configuration. With `script` and `scripts`, paths are read from the Terraform execution environment while script contents execute on the target machine. Ensure the target machine has the required shell, interpreter, and permissions for the scripts.

## The `connection` Block: Declaring How to Reach the Target Machine

The `connection` block describes the information Terraform needs to open a connection to a remote machine. It does not create the machine, open network ports, install an SSH server, or replace firewall configuration. Those prerequisites must be prepared by infrastructure or network configuration.

Common attributes include:

| Attribute | Meaning |
|---|---|
| `type` | Connection type: `ssh` or `winrm`. SSH is the default if omitted. |
| `host` | Target machine address that Terraform will connect to. |
| `user` | Login account on the target machine. |
| `private_key` | Private key used for SSH authentication. |
| `password` | Authentication password, commonly used with WinRM or matching setups. |
| `port` | Connection port; if omitted, Terraform uses the protocol's default port. |
| `timeout` | Maximum time to wait while establishing the connection. |

For Linux machines, configurations typically use SSH with a private key. For Windows machines, WinRM can be used with the corresponding account and credentials. Condensed WinRM example:

```hcl
connection {
  type     = "winrm"
  host     = self.public_ip
  user     = var.admin_user
  password = var.admin_password
  https    = true
  timeout  = "10m"
}
```

The `host` value must be reachable from the machine running Terraform. If the runner is outside a private network, using `self.private_ip` does not magically make that address reachable. When using a private IP, the runner must be in the same network or have a VPN, peering, bastion, or appropriate network route. For SSH, traffic to the SSH port must be allowed and the SSH service must be running; for WinRM, the WinRM service and firewall must be configured for the chosen port.

Inside a resource-attached provisioner, `self` represents the instance of that resource. Thus, using `self.public_ip` or `self.private_ip` in `host` references the attribute of the machine being created without introducing a circular dependency by referring back to the resource via its full address.

## Comparing the Three Components

| Component | Where Do Commands Run? | Requires Connecting to Target Machine? | Usage Example |
|---|---|---|---|
| `local-exec` | Machine running Terraform | No, unless the local command itself accesses the network | Writing inventory, invoking pipeline scripts or tools |
| `remote-exec` | Managed target machine | Yes | Running simple initialization commands on Linux or Windows machines |
| `connection` | Does not run commands | Declares how to establish a connection | Providing host, protocol, account, and credentials for `remote-exec` |

A single resource can contain both `local-exec` and `remote-exec`. Each provisioner still runs in its own environment. The `connection` block serves only provisioners requiring remote connectivity; `local-exec` does not use this connection.

## Execution Timing and Error Handling

By default, provisioners run during resource creation after Terraform has asked the provider to create the resource. `terraform plan` plans changes and does not execute provisioner commands; commands execute when applying the plan via `terraform apply`. Provisioners can also be configured to run on resource destruction using `when = destroy`, though critical cleanup tasks should not depend solely on a provisioner command.

If a creation-time provisioner fails, the default behavior is to report an error and mark the resource as tainted. Terraform may propose destroying and recreating the resource on the next apply to avoid treating a half-configured machine as complete. The `on_failure = continue` attribute allows execution to proceed despite a provisioner error, but this requires careful consideration since the resource may exist in an unready state. Only use this option when downstream workflows can detect and handle incomplete states.

Provisioners are not a continuous configuration maintenance mechanism. Terraform does not fully track every change made by shell commands inside a machine. Modifying a command in configuration also does not guarantee the command will automatically re-run on an existing resource. When you need repeatable, inspectable, and convergent machine configuration, consider cloud-init or `user_data`, pre-built images using tools like Packer, or dedicated configuration management tools.

## Choosing the Right Approach

Choose `local-exec` when the task belongs to the control machine or runner, such as creating a deployment record or invoking a local tool. Choose `remote-exec` when you need to run a few commands on the target machine after it is created and reachable. Declare `connection` when a provisioner requires a protocol, address, and credentials to access a remote machine.

Before using a provisioner, check whether the provider already offers a dedicated resource or attribute for the task. Changes that can be described directly with Terraform resources are generally easier to plan, update, and destroy. When a provisioner is necessary, keep commands short, safe to re-run, verify exit codes, and document required network conditions.

Credentials must be managed as secrets: never hardcode passwords or private keys in configuration, never commit key files to repositories, and avoid exposing secrets in pipeline logs. Retrieve values from a secret management system or execution environment authentication mechanism, and limit the permissions of the account used to connect.

## Self-Check

1. A pipeline running `terraform apply` needs to write the IP of a newly created machine into a file on the runner. Which provisioner should be used, and why?
2. A Linux machine needs to run an `install` command after creation. Beyond `remote-exec`, what prerequisites must be ready for the command to succeed?
3. If `host = self.private_ip`, what must be checked regarding the runner's network location?
4. Why does editing a command inside `remote-exec` not guarantee the command will re-run on an existing machine?

If you can answer these questions, you have distinguished where commands execute, the role of connection configuration, and the limits of provisioners in the Terraform lifecycle.
