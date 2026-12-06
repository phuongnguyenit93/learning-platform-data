# Preparing the Editor, HCL Extension, and Command-Line Tools

In the **Setup and Initialization** chapter, learners prepare the environment to read, edit, format, and validate Terraform configurations written in HCL (HashiCorp Configuration Language). In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the `plan/apply` workflow and dependency graph; they also learn how to protect state, use backends and locking, detect drift, test changes, and integrate CI/CD. This lesson prepares the foundational toolset so those steps proceed consistently.

There are three components to distinguish:

- **The editor** helps read HCL structure, suggest attribute names, display errors, and navigate within source code.
- **The Terraform/HCL extension** connects the editor to the language server, supporting syntax highlighting, autocompletion, and diagnostics.
- **Terraform CLI** is the command-line program that executes operations such as `init`, `fmt`, `validate`, `plan`, and `apply`.

The editor extension does not replace Terraform CLI. The machine needs the CLI installed separately, and the terminal must locate that executable through the `PATH` environment variable.

## 1. Workspace environment components

| Component | Role | Necessity |
|---|---|---|
| Source code editor | Opens the project directory, edits `.tf` and `.tfvars` files, searches, and views diffs | Essential |
| HashiCorp Terraform extension | Provides Terraform/HCL language support in the editor | Highly recommended |
| Terraform CLI | Initializes the working directory, downloads providers/modules, formats and validates configurations, plans changes | Required |
| Terminal or shell | Runs Terraform CLI and related tools | Required |
| Git | Tracks change history, enables collaboration, and supports configuration reviews | Highly recommended |
| Cloud platform CLI | Supports logging in or configuring identity for AWS, Azure, Google Cloud, and corresponding platforms | Depends on provider and environment |

In the examples in this lesson, **Visual Studio Code (VS Code)** is used as the illustrative editor because it has a widely used Terraform extension and an integrated terminal. You can use another IDE if it supports HCL and can run Terraform CLI from a terminal.

Another concept to distinguish is the **provider plugin**. A provider is a component Terraform downloads to communicate with a platform or service, such as a cloud provider. Providers are usually downloaded when running `terraform init` in a project. It differs from the VS Code extension: the extension assists with writing code, whereas the provider enables Terraform to interact with the target platform's API.

## 2. Installing and preparing the editor

### 2.1. Choosing and installing an editor

VS Code is a suitable choice for beginners because it can open the entire project directory, integrates a terminal, manages Git, and supports extensions. Install VS Code from its official website, then open a terminal and check the command:

```shell
code --version
```

If the shell reports that the `code` command is not found, VS Code may still be installed. You can open the application from the operating system menu and use VS Code's integrated terminal. If you want to invoke `code` from an external terminal, enable the option to add the command to `PATH` according to your OS installation guide.

When working with Terraform, open the **project root directory** rather than just opening a single `.tf` file. This helps the editor recognize related configuration files, display the directory structure, and run commands in the right working directory.

### 2.2. Installing the HashiCorp Terraform extension

In VS Code:

1. Open the **Extensions** view.
2. Search for the extension named **HashiCorp Terraform**, published by HashiCorp.
3. Install and enable the extension.
4. Open a `.tf` file to verify that the Terraform language mode is recognized.

You can install it via terminal if the `code` command is available:

```shell
code --install-extension hashicorp.terraform
```

The extension assists with common tasks such as:

- Syntax highlighting for HCL and Terraform constructs.
- Context-aware suggestions for keywords, attributes, and values.
- Displaying diagnostics when the language server detects issues.
- Navigating to related declarations or references when sufficient information is available.
- Integrating code formatting with Terraform CLI.

The extension may launch or manage the Terraform Language Server to provide language intelligence features. If you have just installed it and do not see suggestions yet, wait for initialization to finish, verify the extension is enabled, and reopen the project folder. When exact formatting verification is needed, still run `terraform fmt` from the CLI because it is Terraform's standard formatter.

### 2.3. Configuring format on save

You can enable format-on-save for Terraform files in VS Code settings. For example, in `settings.json`:

```json
{
  "[terraform]": {
    "editor.formatOnSave": true
  }
}
```

This setting helps reduce whitespace and layout differences between edits. For team projects, standardize formatting rules and check with `terraform fmt -check` in the review or CI process. Automatic formatting does not replace configuration validation.

## 3. Installing Terraform CLI

### 3.1. Choosing an installation method for your OS

Download Terraform from HashiCorp's official distribution channel or use a trusted package manager with a clear package source. The official installation guide provides options by operating system and CPU architecture: [developer.hashicorp.com/terraform/install](https://developer.hashicorp.com/terraform/install).

Some common installation methods:

**Windows**

You can use Windows Package Manager:

```powershell
winget install --id Hashicorp.Terraform -e
```

If your organization already uses Chocolatey, you can install via the corresponding Terraform package:

```powershell
choco install terraform
```

If downloading the archive manually, extract `terraform.exe` into a dedicated directory, then add that directory to the `PATH` environment variable. Open a new terminal after updating `PATH` so the shell picks up the new configuration.

**macOS**

If Homebrew is installed, you can use HashiCorp's official tap:

```shell
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
```

**Linux**

You can configure HashiCorp's official package repository for your Linux distribution, then install the Terraform package using the system's package manager. Another option is to download the right binary package for your machine's architecture, extract it, and place the executable into a directory in `PATH`. Do not download binaries from unknown sources or mix multiple installations without controlling the path.

If the machine has multiple Terraform versions, check the directory order in `PATH` to see which one the shell invokes. Development teams can also standardize the CLI version using project documentation or a version management tool, avoiding situations where each member uses a different version.

### 3.2. Confirming the CLI is ready

Open a new terminal and run:

```shell
terraform version
terraform -help
```

The first command displays the Terraform version the shell is invoking. The second displays the general help and available command groups.

You can check the executable path depending on your operating system:

```powershell
# Windows PowerShell
Get-Command terraform
where.exe terraform
```

```shell
# macOS or Linux
command -v terraform
```

If the `terraform` command is not recognized, check the following in order:

1. Whether the executable exists in the installation directory.
2. Whether the directory containing the executable has been added to `PATH`.
3. Whether the terminal was reopened after changing environment variables.
4. Whether multiple Terraform installations exist and the shell is mistakenly prioritizing an older one.
5. Whether the binary architecture matches the operating system and CPU.

When the commands above run, Terraform CLI is ready at the system level. That does not yet mean a specific project has been initialized or that access to the target platform is configured.

## 4. Preparing the terminal, Git, and authentication tools

### 4.1. Terminal and shell

You can use the integrated terminal in VS Code or the OS's standalone terminal. On Windows, common options are PowerShell and Windows Terminal; on macOS or Linux, learners typically use zsh or bash.

Command examples in this lesson use the corresponding shell syntax. Pay attention to differences between PowerShell and Unix-style shells when working with environment variables, paths, or files. Regardless of which terminal you use, run Terraform from the project's root configuration directory.

### 4.2. Git for managing configurations

Terraform describes infrastructure as source code, so Git helps track who changed the configuration, which changes went into which branch, and what needs review. Check Git with:

```shell
git --version
```

A small project can start with the following structure:

```text
terraform-lab/
├── versions.tf
├── providers.tf
├── main.tf
├── variables.tf
├── outputs.tf
├── README.md
└── .gitignore
```

This is a reference layout, not a strict Terraform requirement. As the project grows, the team can split modules or directories by environment and infrastructure scope.

A basic `.gitignore` file can ignore the local working directory, state, and plan files:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
terraform.tfvars
terraform.tfvars.json
```

Do not add `.terraform.lock.hcl` to the ignore list. This provider lock file records selected provider versions and checksums, helping subsequent initializations produce more consistent results; it should normally be committed to Git. Variable files containing sensitive information must be excluded from the source repository by specific filename and according to team conventions. Never put passwords, tokens, or access keys in Terraform code or Git history.

### 4.3. Target platform CLI and credentials

Depending on the provider, Terraform may need an identity to call the target platform's API. For example, a team working with AWS, Azure, or Google Cloud may need the corresponding CLI to log in, select a subscription/project, or configure a profile.

Not everyone learning Terraform needs to install all of these CLIs. Install only the tools suitable for the provider used in your lab or project. Credentials should be provided through identity mechanisms, profiles, environment variables, or platform-supported secret stores. Do not write secrets directly into `.tf` files or commit them to Git.

## 5. Verifying the environment with a Terraform project

After installing the tools, verify them in two layers: tool-level verification on the machine and configuration-level verification in a project.

### 5.1. Tool-level verification on the machine

Run the commands matching the installed tools:

```shell
terraform version
terraform -help
git --version
code --version
```

If a command is not needed for your environment, you may skip it. The important outcome is that the terminal invokes the right Terraform CLI and you can open the project folder in the editor.

### 5.2. Running basic commands in a project directory

To test the CLI without needing a provider connection or cloud account, you can create a minimal `versions.tf` file:

```hcl
terraform {
  required_version = ">= 1.0.0"
}
```

This example verifies that Terraform can read the configuration and initialize the working directory. It does not test authentication or access permissions on a target platform. In the project's root directory, commands are typically run in the following order:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Each command serves a distinct purpose:

| Command | Purpose | Notes |
|---|---|---|
| `terraform fmt -recursive` | Formats Terraform configuration files in the current directory and subdirectories | Can be run before initializing the project |
| `terraform init` | Initializes the working directory, downloads required providers and modules, and prepares the configured backend | Usually run when starting work on a project or when dependency/backend configurations change |
| `terraform validate` | Checks the validity of the Terraform configuration | Usually run after `terraform init`, once required providers are installed |
| `terraform plan` | Generates a change plan based on configuration, state, and information from providers | May require backend access, credentials, and connectivity to the target platform |

In CI, you can use check mode to verify formatting without modifying files:

```shell
terraform fmt -check -recursive
```

If the command reports differences, run `terraform fmt -recursive`, review the diff, and commit the result. This helps the team avoid changes that differ only in formatting.

`terraform init` does not install Terraform CLI system-wide. It prepares the **current project directory**, downloads declared dependencies, and writes provider lock information when needed. Therefore, verify the terminal is in the right directory before running it.

`terraform validate` focuses on configuration and structure, whereas `terraform plan` additionally needs provider, state, and target environment information to compute changes. A configuration can pass validation yet still fail to plan if permissions or connection settings are missing.

Only run `terraform apply` after reviewing the plan, understanding which resources will be created, modified, or destroyed, and having authorization to perform those changes. Do not use `apply` as a routine installation test.

## 6. Common issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| `terraform` is not recognized | CLI is not installed or the install directory is not in `PATH` | Check the executable, update `PATH`, open a new terminal, and run `terraform version` again |
| VS Code does not highlight or suggest HCL | Extension is not enabled, wrong language mode is selected, or Language Server has not initialized | Check the HashiCorp Terraform extension, open a `.tf` file, check extension output messages, and reload the window if needed |
| `terraform fmt` and editor produce different results | Inconsistent formatter or extension settings | Use `terraform fmt` as the standard and verify with `terraform fmt -check` |
| `terraform init` fails to download providers/modules | Network, proxy, DNS, registry, or module source configuration issue | Check connectivity, proxy settings, and registry address; do not download binaries or providers from untrusted sources |
| `terraform validate` reports missing provider or schema | `terraform init` has not been run, or dependencies failed to download | Re-run `terraform init` in the right project directory and read dependency download errors |
| `terraform plan` reports authentication error | Not logged in, wrong profile, or identity lacks sufficient permissions | Check the authentication mechanism and minimum permissions required by the provider |
| Multiple Terraform installations on the machine | Multiple installation directories present in `PATH` | Use `Get-Command` or `command -v` to identify the running binary, then standardize the version |

When troubleshooting, read the error message from the first command that failed. Errors in later steps may simply be consequences of an earlier incomplete step, such as `validate` failing because `init` could not download the provider.

## 7. Checklist before starting the lab

- [ ] Editor is installed and able to open the project root directory.
- [ ] HashiCorp Terraform extension is installed and enabled.
- [ ] `.tf` files are recognized as Terraform/HCL in the editor.
- [ ] Terraform CLI is installed from a trusted source and `terraform version` runs successfully.
- [ ] Terminal is using the right Terraform version required by the project.
- [ ] Git is ready to track changes.
- [ ] Understand the role of provider plugins and know that `terraform init` downloads dependencies per project.
- [ ] Appropriate authentication is prepared if the lab requires access to a target platform.
- [ ] No tokens, passwords, or access keys are stored in source code or the Git repository.
- [ ] Know how to run `terraform fmt`, `terraform init`, `terraform validate`, and `terraform plan`.

## References

- [Install Terraform CLI](https://developer.hashicorp.com/terraform/install)
- [Terraform CLI Documentation](https://developer.hashicorp.com/terraform/cli)
- [Terraform Language Documentation](https://developer.hashicorp.com/terraform/language)
- [HashiCorp Terraform extension for VS Code](https://marketplace.visualstudio.com/items?itemName=HashiCorp.terraform)
