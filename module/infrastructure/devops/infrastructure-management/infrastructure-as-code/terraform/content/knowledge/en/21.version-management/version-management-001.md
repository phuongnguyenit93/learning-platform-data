# Declaring required_version for Terraform CLI

A Terraform configuration can depend on features that only exist in certain Terraform CLI versions. If an engineer's machine and a CI/CD runner use different versions, the same repository can produce different check results or fail to run in some environments. Declaring version constraints helps Terraform refuse to run a configuration with a CLI that does not meet the defined requirements.

The **required_version** attribute sits inside the **terraform** block and describes the range of Terraform CLI versions that the configuration supports. It helps a team declare the minimum version, restrict unsupported versions, and clarify upgrade plans. This attribute does not download or install Terraform itself; choosing the binary remains the responsibility of the operator, a version management tool, or the pipeline.

This lesson explains version constraint syntax, how to choose appropriate bounds, how modules coordinate version requirements, and the workflow for aligning the Terraform CLI between development machines and CI/CD.

## 1. Why declare the Terraform CLI version?

The Terraform CLI includes Terraform Core and accompanying components to parse configuration, create plans, orchestrate providers, and perform state operations. Different versions can add HCL syntax, language features, CLI options, or behavior changes.

A configuration using a newer feature may fail to run on an older CLI. For example, if a module uses syntax supported only from a specific version onward, users on an older version may encounter parse or configuration validation errors.

Version constraints help:

- Declare the minimum required Terraform version.
- Prevent running the configuration with a version outside the range supported by the project.
- Align expectations between development machines and pipelines.
- Limit accidental use of an untested major version.
- Support a planned and reviewed upgrade process.

Without version constraints, users can run a very old or very new CLI that the repository has not been tested against. As a result, errors can appear late during plan/apply, or behavior across environments can be inconsistent.

## 2. Where is required_version declared?

Declare it inside the **terraform** block of a module:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

The example above allows Terraform CLI versions from 1.6.0 upward but below 2.0.0. Comma-separated conditions are interpreted as needing to be satisfied simultaneously.

A real-world root module may declare both the CLI version and providers:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

These two requirements control two different components:

- **required_version** restricts the Terraform CLI version.
- **required_providers** specifies the provider source and allowed provider versions.

Do not place **required_version** inside the **required_providers** block. It is a direct attribute of the **terraform** block.

### 2.1. A more complete root module example

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = ">= 3.6.0, < 4.0.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

This configuration states that the root module requires a Terraform CLI in the 1.6.x range or newer while not yet supporting 2.x; the AWS provider must belong to the compatible 5.x branch per the declared constraint; and the Random provider must be from 3.6.0 up to before 4.0.0.

Terraform checks these constraints when processing the configuration. If the current CLI version does not satisfy them, Terraform reports an error and asks for a suitable version.

## 3. Version constraint syntax

The **required_version** value is a constraint string. Terraform supports common comparison operators:

| Operator | Meaning | Example |
|---|---|---|
| **=** | Exact version match | = 1.10.5 |
| **!=** | Exclude a version | != 1.9.0 |
| **>** | Greater than | > 1.6.0 |
| **>=** | Greater than or equal to | >= 1.6.0 |
| **<** | Less than | < 2.0.0 |
| **<=** | Less than or equal to | <= 1.10.5 |
| **~>** | Pessimistic constraint, limiting upgrades to the specified version segment | ~> 1.6.0 |

Multiple conditions can be combined with commas. Terraform only accepts a version when it satisfies all conditions in the string.

### 3.1. Minimum version bound

Example:

~~~hcl
terraform {
  required_version = ">= 1.6.0"
}
~~~

The configuration accepts version 1.6.0 and newer versions. This approach is appropriate when a project only needs to guarantee a feature available from a minimum version and already has a policy for testing newer versions.

However, setting only a lower bound can allow an entire new major version that the team has not evaluated yet. If the organization has not tested a new major release, add an upper bound.

### 3.2. Both minimum and maximum version bounds

Example:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

This constraint allows versions from 1.6.0 up to before 2.0.0. It is typically suited for repositories that want to receive compatible releases within the same major version while requiring a separate evaluation when Terraform moves to the next major version.

An upper bound does not replace testing. A minor release can still change behavior in ways that affect a specific configuration or provider; the team should test the new version in the pipeline before broad adoption.

### 3.3. Pinning an exact version

You can require one exact version:

~~~hcl
terraform {
  required_version = "= 1.10.5"
}
~~~

This makes it explicit that every environment must use Terraform 1.10.5 specifically. It is useful when a project needs to reproduce a fixed test environment or is undergoing a controlled upgrade phase.

The downside is that every patch or new release is rejected until the constraint is updated. If the team chooses exact pinning, someone must monitor security patches, bugs, and the upgrade plan; avoid letting exact pins become a barrier that keeps an overly old CLI around for too long.

### 3.4. Using the pessimistic operator ~>

The **~>** operator sets an upper bound based on the number of version components written.

Example:

~~~hcl
terraform {
  required_version = "~> 1.6.0"
}
~~~

This constraint is equivalent to the range from 1.6.0 up to before 1.7.0. It allows patch releases in the 1.6 branch, but does not automatically accept 1.7.

If written as:

~~~hcl
terraform {
  required_version = "~> 1.6"
}
~~~

This constraint is equivalent to the range from 1.6.0 up to before 2.0.0. The rightmost specified version component determines how wide the allowed range is.

| Constraint | Accepted version range |
|---|---|
| **~> 1.6.0** | >= 1.6.0 and < 1.7.0 |
| **~> 1.6** | >= 1.6.0 and < 2.0.0 |
| **~> 1.10.2** | >= 1.10.2 and < 1.11.0 |

Do not choose **~>** out of habit. Decide clearly whether the team wants to allow only patch updates or minor releases as well.

### 3.5. Excluding a specific version

When a version has a known bug, it can be excluded:

~~~hcl
terraform {
  required_version = ">= 1.6.0, != 1.8.2, < 2.0.0"
}
~~~

This constraint allows versions satisfying the general bounds while excluding 1.8.2. This is a targeted way to avoid a specific release; document the reason in an issue or upgrade notes so the team knows when the exception can be removed.

Do not accumulate many exclusion conditions without a review date. Once the root cause no longer applies, clean up the constraint in a reviewed change.

## 4. Choosing an appropriate version range

A good constraint balances compatibility and flexibility. It should express the minimum version the configuration actually needs while limiting the scope the team is not yet ready to support.

There are three common strategies:

| Strategy | Example | When appropriate |
|---|---|---|
| Open range from minimum | >= 1.6.0 | Projects that continuously test new versions and adopt new majors by policy |
| Range within a single major | >= 1.6.0, < 2.0.0 | Projects that want 1.x versions after testing |
| Exact pin | = 1.10.5 | Pipelines or environments requiring a fixed version during a defined period |

### 4.1. Choosing the minimum based on features in use

If a module uses syntax or features only available from a specific version onward, `required_version` should set the corresponding minimum. Do not set it lower just to look broadly compatible; users on an older CLI will hit errors when parsing or running the configuration.

Conversely, do not raise the minimum just because the team happens to have the latest version installed. If the configuration still runs properly on a lower version that the organization wants to support, consider keeping the minimum lower and testing it.

### 4.2. Choosing the upper bound based on support policy

The upper bound is commonly set before the next major version:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

When Terraform releases 2.x, the configuration will require evaluating and updating the constraint before using the new major version. This creates a control point for testing syntax, providers, pipelines, and state workflows.

If the organization has a policy for automatically testing and adopting new major versions, a different range can be chosen. What matters is that the constraint reflects the range that is actually supported.

### 4.3. Do not confuse the constraint with the installed version

**required_version** only describes allowed versions. It does not indicate which version is currently installed on a machine and does not install that version.

Check the current binary with:

~~~bash
terraform version
~~~

Example output:

~~~text
Terraform v1.10.5
on linux_amd64
~~~

If the actual version does not satisfy the constraint, install or select a different binary using the organization's environment management tool.

## 5. How is required_version checked?

Terraform reads the configuration and compares the running CLI version against the constraints in the modules. When any constraint is not satisfied, Terraform stops the operation and displays an error.

For example, if a module requires:

~~~hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
~~~

If the machine is running Terraform 1.6.6, that version is below the minimum. The error message may look like:

~~~text
Error: Unsupported Terraform Core version

This configuration does not support Terraform version 1.6.6.
A version satisfying the configured constraint is required.
~~~

The exact wording of the error depends on the Terraform version and the location of the constraint. The fix is to switch to a CLI satisfying all requirements, or intentionally change the constraint after confirming the configuration actually supports that version.

### 5.1. Constraints can appear in multiple modules

A root module can call multiple child modules. Each module can declare its own **required_version**. The running CLI version must satisfy the constraints applicable to the entire loaded configuration.

Example:

~~~text
root module:       >= 1.6.0, < 2.0.0
module.network:    >= 1.5.0, < 2.0.0
module.database:   >= 1.8.0, < 2.0.0
module.monitoring: >= 1.7.0, < 2.0.0
~~~

In this example, the effective valid range starts at 1.8.0 and is below 2.0.0. Even though the root module allows from 1.6.0, the database module raises the effective minimum to 1.8.0.

If the constraints do not intersect, no Terraform CLI version can satisfy the entire configuration. For example, one module requires below 1.6.0 while another requires 1.8.0 or higher. You must adjust the version requirements or pick compatible module versions.

### 5.2. The root module should express operational requirements

Child modules should declare the minimum needed by that module itself. The root module should declare the version range that the deployment team has chosen and tested.

This lets users looking at the root module know which tool version is needed to deploy the environment. If a new child module raises the minimum version, the root module should evaluate that change before updating.

## 6. Distinguishing required_version from required_providers

These are two configurations that are often confused because both contain version constraints.

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

| Criterion | required_version | required_providers |
|---|---|---|
| Target | Terraform CLI/Core | Provider plugin |
| Location | Directly inside the `terraform` block | Inside `required_providers` |
| Example | >= 1.6.0, < 2.0.0 | >= 5.0, < 6.0 |
| Purpose | Restricts CLI version | Restricts selectable provider versions |
| Lock file | Does not lock CLI version | Provider selection is recorded in `.terraform.lock.hcl` |
| Installation | Operator/toolchain selects CLI | `terraform init` installs suitable providers |

### 6.1. The lock file does not replace required_version

The **.terraform.lock.hcl** file records provider selections and provider checksums. It is not a lock file for the Terraform CLI.

Therefore, a repository with a lock file still needs a separate way to manage the Terraform CLI version. You can use `required_version` in HCL to check compatibility while using a version manager or runner configuration to select the specific binary.

### 6.2. Upgrading providers and upgrading the CLI are separate changes

When upgrading providers, the team can update the constraints in `required_providers` and run `init` to update the lock file per workflow.

When upgrading the Terraform CLI, the team needs to update the toolchain or runner configuration, check `required_version`, and re-test the configuration. Do not use **terraform init -upgrade** as a way to upgrade the Terraform CLI; that option focuses on selecting newer provider versions that satisfy constraints.

## 7. Managing the Terraform CLI on development machines

Every team member should know which CLI version they are using and how to switch to the version required by the project.

### 7.1. Checking the current version

~~~bash
terraform version
~~~

You can use JSON output for automation tools:

~~~bash
terraform version -json
~~~

Version data helps scripts or pipelines verify the binary. When sharing bug reports, include both the CLI version and the OS/architecture if it affects reproducibility.

### 7.2. Using a version manager or managed installation

Teams can use a Terraform version manager or an internal installation mechanism. Common choices include `tfenv`, `tenv`, `asdf`, or `mise`; configuration and support depend on the tool version.

The desired version can be stored in the tool manager's configuration file. The filename and syntax depend on the tool; for example, some tools use **.terraform-version**. This is a tool manager convention, not an attribute that Terraform Core reads automatically like `required_version`.

An installation workflow should:

1. Read the required version or range in the repository.
2. Select a CLI version supported by the team.
3. Install or activate the corresponding binary.
4. Run `terraform version` to confirm.
5. Run `init` and `validate` in the root module.
6. Fail with an error if the version does not match.

Do not download binaries from sources not approved by the organization. In enterprise environments, use an internal mirror or controlled distribution process.

### 7.3. Keeping development machines aligned with CI

Development machines and CI should use the same CLI version or versions verified as compatible. If a developer uses 1.10.5 while the pipeline uses 1.6.6, they may not be able to reproduce pipeline errors or behavior.

You can document the toolchain version in project docs, dev container configuration, or a version manager file. Update all of these together during an upgrade.

## 8. Declaring versions in CI/CD

CI/CD is an important place to enforce version policy consistently. The pipeline needs to select the Terraform version before running `init`, `validate`, `plan`, or `apply`.

A pipeline might execute:

~~~bash
terraform version
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
~~~

The steps above assume the runner has installed the chosen Terraform version and is in the right root module directory. In real pipelines, the installation mechanism can be an action, container image, runner image, or internal script.

### 8.1. Pinning the version in the runner

If the pipeline needs reproducible results, pin the Terraform CLI version in the runner configuration or container image. When changing versions, update the pipeline configuration alongside compatibility testing.

Do not rely on a floating container tag if that tag does not guarantee a fixed version. You can use a version-specific image tag or a digest according to organizational policy.

### 8.2. Checking required_version before plan

The pipeline should fail early if the binary does not satisfy the constraint. Terraform also checks the constraint when processing the configuration, but an explicit version check step makes CI logs easier to understand and reduces investigation time.

Example expected log:

~~~text
Terraform CLI: 1.10.5
Required constraint: >= 1.6.0, < 2.0.0
Version check: PASS
~~~

This is an illustrative log. You do not necessarily need a custom script if existing pipeline tooling already performs an equivalent check.

### 8.3. Separating toolchains per repository or root module

An organization may have multiple Terraform repositories using different CLI ranges. Do not assume a single globally installed version fits every project.

Document the version or range per repository/root module. Each project's pipeline should read the corresponding configuration and install the right binary before executing operations.

## 9. Upgrading required_version in a controlled way

Upgrading the Terraform CLI is a toolchain change that can affect the parser, provider interactions, plans, and workflows. Do not simply change the number in HCL and assume all environments have been upgraded.

A controlled process:

1. **Define the target:** choose the new version and the reason for upgrading.
2. **Read release info:** review release notes and relevant changes.
3. **Check providers:** confirm current providers support the new Terraform version.
4. **Check modules:** review `required_version` in root and child modules.
5. **Update constraints:** adjust the version range in HCL.
6. **Update the toolchain:** change the version in runners, containers, or version managers.
7. **Check configuration:** run `fmt`, `init`, and `validate`.
8. **Generate a plan:** inspect diffs in a test environment.
9. **Review:** evaluate replacements, destroys, state changes, and unexpected differences.
10. **Roll out in stages:** upgrade dev/staging before production.
11. **Update documentation:** record supported versions, installation steps, and test results.

### 9.1. Example constraint change

Before upgrading:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

After the team decides to raise the minimum to 1.10.0:

~~~hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"
}
~~~

This change causes users on CLI 1.6.x to no longer satisfy the requirement. Update development environments, CI/CD runners, and documentation at the same time.

### 9.2. Do not lower the minimum just to bypass errors

If a new CLI reports errors due to an incompatible provider or module, do not automatically lower `required_version`. First determine whether the cause is Terraform syntax, a provider, a module source, a backend, or the pipeline.

Only lower the constraint after verifying the configuration actually supports the older version and testing on that version. If a module uses a new feature, lowering the constraint does not make that feature disappear and can cause confusing errors for users.

## 10. Coordinating required_version across modules

A repository with multiple modules should align on a unified version policy.

Example:

~~~text
root module:       >= 1.8.0, < 2.0.0
module.network:    >= 1.6.0, < 2.0.0
module.database:   >= 1.8.0, < 2.0.0
module.monitoring: >= 1.7.0, < 2.0.0
~~~

The effective minimum CLI version must satisfy the highest minimum among the called modules. In this example, the lowest usable version is 1.8.0.

If a shared module is called by multiple root modules, the module owner should notify consumers when raising `required_version` so consuming teams have time to update their toolchains.

### 10.1. Avoiding conflicting constraints

The following example has no intersecting version:

~~~text
root module:    >= 1.8.0, < 2.0.0
module.legacy:  >= 1.3.0, < 1.6.0
~~~

The root module needs at least 1.8.0, but the legacy module only allows versions below 1.6.0. Terraform cannot find a CLI that satisfies both.

How to resolve:

- Upgrade the legacy module to a compatible version.
- Use another module version with a compatible `required_version` range.
- If the legacy module is no longer needed, remove it via a refactoring workflow.
- Adjust constraints only when there is evidence of compatibility.

Do not modify the constraint of a shared module without discussing it with the owner and consuming teams.

### 10.2. Child modules should declare only the minimum needed

Child modules should set `required_version` based on the features that the module itself uses. If it does not need a new feature, do not raise the minimum just because the current root module uses a newer CLI.

Conversely, if a module uses a new feature, declare the minimum version clearly. This helps callers detect requirements immediately when combining modules.

## 11. Distinguishing required_version from other version mechanisms

In a Terraform project, multiple version layers coexist:

| Component | How it is managed | Scope |
|---|---|---|
| Terraform CLI | `required_version` and toolchain/version manager | Binary running Terraform |
| Provider | `required_providers` and `.terraform.lock.hcl` | Plugin communicating with the platform |
| Registry module | `source` and `version` in `module` block | Downloaded module version |
| Git module | `source` with `ref`/`tag`/`commit` | Module revision in a repository |
| Container image | Image tag/digest | Pipeline execution environment |
| Runner/OS | Image or runner configuration | Operating system and supporting tools |

These mechanisms complement each other. For example, a pipeline may pin a container image containing Terraform 1.10.5, the root module declares `>= 1.10.0` and `< 2.0.0`, providers are locked in `.terraform.lock.hcl`, and registry modules are pinned to specific versions.

If you only declare `required_version`, you have not locked providers or modules. If you only lock providers, you have not guaranteed the CLI meets the requirements.

## 12. Common mistakes when using required_version

### Using a CLI version lower than the minimum

Terraform reports `Unsupported Terraform Core version` or a similar error. Check with `terraform version` and install/activate a version satisfying the constraint.

### Setting only a lower bound and forgetting major policy

A constraint `>= 1.6.0` can accept a new major version. If the organization requires reviewing a major version before supporting it, add an upper bound such as `< 2.0.0`.

### Using ~> with a broader scope than intended

**~> 1.6** and **~> 1.6.0** have different upper bounds. Write the exact number of version components and verify the resulting range before committing.

### Confusing required_version with provider version

`required_version` controls the Terraform CLI. Provider versions are declared in `required_providers`, and the specific selection is recorded in the lock file.

### Assuming required_version installs Terraform automatically

Terraform only checks the running version. Use a tool manager, runner image, or internal distribution mechanism to install the appropriate binary.

### Root module and child modules declaring non-intersecting constraints

When modules require different ranges, no CLI satisfies all of them. Check module sources/versions and adjust according to verified compatibility.

### Raising the constraint without upgrading the pipeline

Developers may install a new CLI while CI still uses an old one. Update the toolchain in both the repository and runners together.

### Lowering the constraint to dodge errors

Lowering the minimum does not solve the fact that the configuration uses a new feature. Identify the root cause and verify compatibility before changing constraints.

### Exact pinning without an upgrade schedule

Exact pinning keeps environments consistent in the short term, but can leave the project on an outdated version. Pair pins with a periodic review and update plan.

## 13. required_version review checklist

Before merging changes related to the Terraform CLI version, check:

- [ ] `required_version` is placed directly inside the `terraform` block.
- [ ] The minimum version reflects the features actually used by the configuration.
- [ ] The upper bound aligns with major version policy.
- [ ] The constraint range is readable and explainable.
- [ ] `required_version` across child modules intersects properly.
- [ ] Terraform version on development machines has been updated.
- [ ] CI/CD runners or container images use a compatible version.
- [ ] Providers and module sources have been checked for compatibility.
- [ ] Provider lock files are preserved and reviewed per workflow.
- [ ] Plan on a test environment shows no unexpected changes.
- [ ] README/runbook documents how to install or activate the right version.
- [ ] There is an owner and review schedule for the next upgrade.

## 14. Standard workflow to start a root module

A short workflow can help verify the CLI and configuration before planning:

~~~bash
terraform version
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

Before running:

1. Confirm the current directory is the root module to deploy.
2. Verify the Terraform CLI version satisfies `required_version`.
3. Confirm backend, workspace, account, and region.
4. Use a reviewed provider lock file.
5. Read the `validate` and `plan` results before deciding to `apply`.

In CI/CD, record the CLI version and commit SHA along with the plan output for traceability. Do not put credentials or sensitive state into logs.

## 15. Takeaways

**required_version** is the Terraform CLI version constraint inside the `terraform` block. You can use **>=**, **<**, **=**, **!=**, and **~>** to describe the version range. Comma-separated conditions must all be satisfied simultaneously.

Choose the minimum based on features used by the configuration, the upper bound based on support policy, and exact pinning when strict toolchain control is needed. The `required_version` constraints across root and child modules must intersect; the running CLI version must satisfy all requirements.

`required_version` does not install or lock the binary, and does not replace `required_providers` and `.terraform.lock.hcl`. Combine HCL constraints with a version manager or runner image, test upgrades in lower environments before production, and keep documentation updated for both developers and CI/CD.
