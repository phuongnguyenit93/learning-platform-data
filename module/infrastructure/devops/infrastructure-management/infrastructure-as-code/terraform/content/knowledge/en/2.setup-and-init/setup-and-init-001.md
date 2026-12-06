# Installing Terraform CLI and Checking the Active Version

Terraform is an Infrastructure as Code (IaC) tool. Operators describe the desired resources using the HCL language, then use Terraform to read the configuration, plan changes, and manage resource lifecycles through providers. The Terraform CLI is the command-line program that performs these operations on a workstation or in a CI/CD pipeline.

In the workflow of managing infrastructure with Terraform, installing the right Terraform CLI is the environment preparation step. The CLI version must be compatible with the project's configuration and the team's workflow. If team members or pipelines use incompatible versions, the same configuration may produce different validation results or fail to run.

After this lesson, learners will be able to:

- Choose the Terraform CLI package suitable for the operating system and CPU architecture.
- Install Terraform CLI using a binary package or an appropriate package manager.
- Configure `PATH` so the `terraform` command can be invoked from the terminal.
- Check the version and identify which Terraform executable is being called by the operating system.
- Understand how a project declares supported CLI versions.

## 1. What does Terraform CLI do?

Terraform CLI is the command-line interface for working with Terraform configurations. Some commonly used commands in the deployment lifecycle include:

| Command | Role |
| --- | --- |
| `terraform init` | Initializes the working directory, downloads required providers and modules, and prepares the configured backend. |
| `terraform fmt` | Standardizes the formatting of Terraform configuration files. |
| `terraform validate` | Checks the syntax and internal validity of the configuration. |
| `terraform plan` | Calculates and displays the proposed changes. |
| `terraform apply` | Executes the approved changes. |
| `terraform destroy` | Plans and executes the destruction of resources managed by the configuration. |

These commands are part of the workflow; installing the CLI does not automatically create infrastructure, nor does it grant access to a cloud provider. To interact with a specific platform, users also need to configure the appropriate provider and credentials. Those topics will be covered in subsequent steps.

Terraform CLI must also be distinguished from providers. The CLI reads the configuration and orchestrates operations; a provider is an extension component that communicates with a specific platform or service, such as a cloud provider. Providers are typically downloaded during the `terraform init` step, so the CLI version and provider version are two separate pieces of information.

## 2. Preparation before installation

Before downloading Terraform, identify three pieces of information:

1. **Operating system:** Windows, macOS, or a Linux distribution.
2. **CPU architecture:** usually `amd64` (x86-64) or `arm64` (AArch64). The installation package must match the machine's architecture.
3. **Version required by the project:** if working in an existing repository, check the `terraform` block and the project's environment guide to know the minimum CLI version or supported version range.

Download Terraform only from HashiCorp's official distribution pages:

- Installation guide: [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install)
- Release packages: [releases.hashicorp.com/terraform](https://releases.hashicorp.com/terraform/)

The official installation page provides options tailored to each operating system. Avoid downloading executables from unverified archive sites. In enterprise environments, follow the approved software list and internal distribution process if the organization has specific policies.

## 3. Installing on Windows

You can install Terraform on Windows using the official ZIP package. This approach is suitable when you need to control the installation directory and avoid depending on a package manager.

### Step 1: Download the appropriate package

Open the Terraform installation page, select Windows and the architecture matching your machine. Download the ZIP file for the version required by the project or approved by your team.

### Step 2: Extract the program

Extract `terraform.exe` into a stable directory, for example:

```text
C:\Tools\Terraform\terraform.exe
```

Do not place the program in a temporary downloads folder because that folder may be cleaned up or moved.

### Step 3: Add the directory to PATH

Add `C:\Tools\Terraform` to the `Path` environment variable of the user account or system:

1. Open **Edit the system environment variables**.
2. Select **Environment Variables**.
3. Select the `Path` variable under User variables or System variables and click **Edit**.
4. Add the entry `C:\Tools\Terraform` and save the changes.
5. Close and reopen PowerShell or Windows Terminal so the new session picks up the updated environment variable.

You can temporarily add the path for the current PowerShell session using the following command. This change disappears when the terminal is closed:

```powershell
$env:Path += ";C:\Tools\Terraform"
```

### Step 4: Verify

In a new PowerShell window, run:

```powershell
terraform version
Get-Command terraform
```

The first command displays the Terraform version. The second shows where PowerShell found the executable. You can use `where.exe terraform` to list all executables with the same name found by Windows.

## 4. Installing on macOS

On macOS, you can install Terraform using Homebrew or the official binary package.

### Option A: Using Homebrew

If Homebrew is already installed, you can add HashiCorp's official tap and install Terraform:

```bash
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

When you need to update a package installed from this tap, run:

```bash
brew update
brew upgrade hashicorp/tap/terraform
```

Homebrew manages the installation location and command symlinks. On Apple Silicon machines, Homebrew's default directory typically differs from Intel Macs; therefore, ensure your shell configuration includes Homebrew's `bin` directory in `PATH`.

### Option B: Using the binary package

1. Determine the machine architecture using `uname -m`. The output is usually `arm64` on Apple Silicon or `x86_64` on Intel machines.
2. Download the macOS package with the matching architecture from the official page and extract the ZIP file.
3. Place the `terraform` executable into a directory included in `PATH`, such as `/usr/local/bin`.

For example, if you are in the directory containing the extracted `terraform` file:

```bash
sudo install -m 0755 terraform /usr/local/bin/terraform
```

If `/usr/local/bin` is not yet in `PATH`, add this directory to your active shell configuration and open a new terminal. Administrative privileges are not required to run Terraform; administrative privileges in the example above are only used to install the file into a system directory.

## 5. Installing on Linux

On Linux, choose the package that matches the system architecture. Check the architecture with:

```bash
uname -m
```

Common examples:

| `uname -m` output | Typical corresponding Terraform package |
| --- | --- |
| `x86_64` | `linux_amd64` |
| `aarch64` | `linux_arm64` |

Architecture names and package names may be presented differently across tools; cross-check the selection on the official download page.

### Installing with the official binary package

After downloading the right ZIP file for Linux, extract and install the program into a shared executable directory. The example below illustrates an `x86_64` machine; replace the filename with the package matching the downloaded version and architecture:

```bash
unzip terraform_<VERSION>_linux_amd64.zip
sudo install -o root -g root -m 0755 terraform /usr/local/bin/terraform
```

Replace `<VERSION>` with the actual version number in the package name, such as `1.x.y`. After installing, check whether `/usr/local/bin` is in `PATH`:

```bash
printf '%s\n' "$PATH"
command -v terraform
```

If `command -v terraform` does not return a path, re-check the installation location and `PATH` configuration. You can also install via the distribution's package repository or HashiCorp's official repository if machine administration policies require it; repository configuration steps and package names depend on the distribution, so follow the corresponding official instructions.

## 6. Verifying the download and checking the CLI

For environments requiring software supply chain control, verify package integrity before installation. HashiCorp's release page provides checksum files and signature information for releases. Download the verification files from the same release page, then compare the checksum of the downloaded package against the published value. Proceed only when the values match; if your organization requires signature verification, perform the additional signature verification step according to the official documentation.

Common commands to compute SHA-256:

```powershell
# Windows PowerShell
Get-FileHash .\terraform_<VERSION>_windows_amd64.zip -Algorithm SHA256
```

```bash
# Linux
sha256sum terraform_<VERSION>_linux_amd64.zip

# macOS
shasum -a 256 terraform_<VERSION>_darwin_arm64.zip
```

Replace the filenames in the examples with the actual package filename. Computing a checksum locally only produces a value for comparison; it does not prove package origin unless compared against a trusted checksum or signature published through an official channel.

After installation, open a new terminal and run:

```bash
terraform version
```

The output typically looks like:

```text
Terraform vX.Y.Z
on <os>_<architecture>
```

Where `X.Y.Z` is the running CLI version, and `<os>_<architecture>` describes the executable's platform. For example, `windows_amd64`, `darwin_arm64`, or `linux_amd64` indicates the corresponding operating system and architecture.

You can also check the help command:

```bash
terraform -help
```

If the commands above run and display the expected version, Terraform CLI can now be invoked from the current terminal.

## 7. Checking when multiple Terraform versions exist on a machine

A machine may contain multiple Terraform installations due to manual installation, Homebrew or package manager installation, or remnants from a previous installation. When you type `terraform`, the operating system usually runs the first executable found according to the order of directories in `PATH`. Therefore, a successful `terraform version` command alone is not enough to confirm it is the version the project team intends to use.

On Windows, use:

```powershell
Get-Command terraform -All
where.exe terraform
```

On macOS and Linux, use:

```bash
type -a terraform
command -v terraform
```

Read the returned paths to determine which version is taking precedence. If multiple installations exist, choose a single standardized installation method, remove old paths from `PATH`, or adjust the `PATH` order according to team guidelines. After changing `PATH`, open a new terminal; in some shells, you can run `hash -r` to clear the command path cache.

## 8. Declaring supported CLI versions in a project

A Terraform project should explicitly state the tested CLI version range. This declaration helps team members and pipelines detect incompatible environments early.

For example, in a `.tf` file of the project:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

This is an illustrative syntax example; the project team must choose version bounds based on the actual tested version and the features the configuration uses. The constraint above allows CLI versions `1.6.0` and above, but lower than `2.0.0`. When the running CLI falls outside this range, Terraform reports a version constraint error.

`required_version` only checks the Terraform CLI version. It does not automatically install, upgrade, or switch the CLI on the machine. Team members need to install an appropriate version using the agreed software management method. In environments with multiple projects requiring different versions, teams may use a Terraform version manager for controlled switching, while still ensuring CI/CD uses a compatible version.

Do not confuse the CLI constraint with `required_providers`. `required_providers` declares the providers the configuration needs and their version constraints. The `.terraform.lock.hcl` file is used by Terraform to record selected provider versions for more consistent subsequent initializations; this file does not lock the Terraform CLI version.

## 9. Common installation errors

| Symptom | Possible Cause | How to Check and Resolve |
| --- | --- | --- |
| `terraform` is not recognized or `command not found` | The directory containing the program is not in `PATH`, or the terminal has not loaded the new environment variable. | Check the executable location, inspect `PATH`, add the right directory, and open a new terminal. |
| Command runs but displays an old version | Multiple Terraform installations exist and an older one appears earlier in `PATH`. | Use `Get-Command -All`, `where.exe`, or `type -a` to find all paths; adjust the order or remove the old version. |
| `Permission denied` on Linux or macOS | The executable lacks execute permission or the installation directory is inappropriate. | Reinstall with proper permissions; if installed manually, check execute permission with `chmod +x terraform` before placing the file in the target directory. |
| `Exec format error` or the program fails to launch | Downloaded the wrong operating system or CPU architecture. | Check `uname -m` and select the right package for the machine's OS and architecture. |
| CLI version does not satisfy `required_version` | The project requires a different version range than the one running. | Read the constraint in the configuration, install a project-supported version, and recheck with `terraform version`. |
| Failed to download package or checksum mismatch | Issue with network connection, proxy, DNS, downloaded file, or download source. | Re-download from the official page; check proxy settings and verify checksum/signature before installing. Do not use a package with a checksum mismatch. |

When troubleshooting, first determine which executable the terminal is calling. This helps distinguish installation errors, `PATH` errors, architecture mismatches, and version compatibility errors.

## 10. Quick verification checklist before working on a project

Before running commands that modify infrastructure, you can perform the following steps in order:

1. Confirm Terraform is installed on the machine from an approved source.
2. Run `terraform version` and note the displayed version and platform.
3. Check the executable path using the OS-appropriate command to detect duplicate installations.
4. Read `required_version` in the project configuration and confirm the active CLI satisfies the condition.
5. If working in a team or on CI/CD, compare the installation method and CLI version between your personal machine and the pipeline.

Once these steps pass, you can proceed to initialize the working directory with `terraform init`. The initialization step downloads the providers and modules declared in the configuration and prepares the backend if the project uses a remote backend.

## Conclusion

Terraform CLI is the tool that drives the workflow for infrastructure described in HCL. Installing the right package for your OS and architecture, configuring `PATH`, verifying the download source, and checking with `terraform version` ensure the terminal runs the intended executable. Declaring `required_version` in the project and aligning versions between development machines and CI/CD reduce errors caused by environment differences before making infrastructure changes.
