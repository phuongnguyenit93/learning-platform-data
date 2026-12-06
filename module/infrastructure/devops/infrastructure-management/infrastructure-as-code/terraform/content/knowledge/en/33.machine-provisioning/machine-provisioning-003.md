# Rendering Initialization Content with Controlled `templatefile`

## Why Separate Initialization Content from HCL?

When creating virtual machines or application nodes, Terraform often needs to pass initialization data such as cloud-init, shell scripts, service configurations, or PowerShell scripts for Windows. Embedding all multi-line content directly inside a `user_data` attribute or a long HCL expression makes configurations hard to read, review, and reuse. Terraform's interpolation characters also easily conflict with shell, YAML, or target configuration file syntax.

The `templatefile` function lets you keep template content in a separate file, pass in an object containing the required variables, and render it into a string. This approach separates infrastructure control logic from machine bootstrap content, making changes clearer to review and allowing outputs to be inspected before applying.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, machine initialization requires a clear input contract, stable template paths, proper escaping for the target language, and control over sensitive data. A template can render to syntactically valid output and still produce dangerous commands or misconfigurations if inputs are not properly validated and encoded.

## How `templatefile` Works

General syntax:

```hcl
templatefile(path, vars)
```

- `path` is the path to a UTF-8 template file present on the filesystem when Terraform starts running.
- `vars` is an object/map containing values passed to the template. Each key becomes a variable name referenceable inside the template.
- The return value is a rendered string; Terraform can pass this string into `user_data`, `local_file`, or an appropriate resource attribute.

Example:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    app_name    = var.app_name
    environment = var.environment
    listen_port = var.listen_port
  })
}
```

The file `templates/startup.sh.tftpl` can reference `${app_name}`, `${environment}`, and `${listen_port}`. These names exist only within the template scope because they were passed through the `vars` object; templates cannot directly access `var.*`, `local.*`, or variables outside that object.

### Template Path and Read Timing

For templates located alongside the module, prefer `${path.module}`:

```hcl
templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
  hostname = var.hostname
})
```

`path.module` points to the directory of the module containing the expression. This allows the module to work when called from a root module or reused across multiple locations. Avoid relying on the runner's working directory with relative paths like `templates/cloud-init.yaml.tftpl` if pipelines may execute Terraform from a different directory.

`templatefile` reads an existing file before Terraform executes the apply graph. Reading a file does not create a dependency edge to a resource that creates that file. Therefore, do not generate a template during the same apply run and expect `templatefile` to wait for that resource to finish before reading it. If you need data generated during apply, pass resource attributes directly via expressions or design a separate step with explicit dependencies.

Terraform does not require the `.tftpl` extension, though it is a common convention to distinguish templates from final configuration files. Keep templates close to the module that uses them, commit them to version control, and review them alongside HCL; never store files containing secrets or real environment data inside the template directory.

```text
modules/
  compute/
    main.tf
    variables.tf
    outputs.tf
    templates/
      cloud-init.yaml.tftpl
      windows-bootstrap.ps1.tftpl
```

## Interpolation and Control Syntax

Terraform templates support expression interpolation and control directives.

### Value Interpolation

```text
hostname: ${hostname}
environment: ${environment}
```

`${...}` is evaluated by Terraform when `templatefile` is called. Values are converted to strings per Terraform rules; this does not automatically guarantee the string is valid for YAML, JSON, or shell syntax. Use the appropriate encoding function for the target format.

### Loops

```text
packages:
%{ for package in packages ~}
  - ${yamlencode(package)}
%{ endfor ~}
```

The `for` directive iterates over the `packages` list. The `~` marker trims adjacent whitespace to avoid unintended blank lines. When generating YAML, using `yamlencode` on each value escapes strings according to YAML syntax rather than inserting package names verbatim when they might contain special characters.

### Conditionals

```text
%{ if enable_monitoring ~}
  - [ systemctl, enable, --now, node-exporter ]
%{ else ~}
  - [ echo, "Monitoring agent is disabled" ]
%{ endif ~}
```

Conditionals in templates should rely on explicit boolean inputs. Avoid using strings like `"yes"` or `"no"` and relying on truthiness, as callers may pass inconsistent values.

### Escaping Literal Syntax

Inside templates, `${` and `%{` have special meaning to Terraform. If you need to emit these exact sequences for a shell or another tool to process after bootstrapping, escape them:

| Desired Output | Write in Template |
|---|---|
| `${` | `$${` |
| `%{` | `%%{` |

Shell template example:

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "Bootstrapping ${app_name}"
echo "Home directory is $${HOME}"
echo "Hostname at runtime is $$(hostname)"
```

After rendering, the shell receives `${HOME}` and `$(hostname)` to evaluate when the script runs. If you forget to escape them, Terraform will attempt to evaluate `${HOME}` during plan and report a missing variable error.

## Designing a Strongly Typed `vars` Object

Do not pass dozens of loose variables or an uncontracted object. Explicitly define the values the template needs, validate inputs at the module boundary, and pass only the data actually required.

```hcl
variable "hostname" {
  description = "Hostname configured inside the machine."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", var.hostname))
    error_message = "hostname must use lowercase letters, numbers, and hyphens; maximum length is 63 characters."
  }
}

variable "app_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,30}$", var.app_name))
    error_message = "app_name must start with a lowercase letter and contain only lowercase letters, numbers, or hyphens."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "listen_port" {
  type = number

  validation {
    condition     = var.listen_port >= 1 && var.listen_port <= 65535
    error_message = "listen_port must be between 1 and 65535."
  }
}

variable "packages" {
  description = "List of packages to install."
  type        = list(string)
  default     = ["ca-certificates", "curl"]

  validation {
    condition     = alltrue([for package in var.packages : can(regex("^[a-z0-9.+-]+$", package))])
    error_message = "packages may only contain package names with lowercase letters, numbers, dots, plus signs, or hyphens."
  }
}

variable "enable_monitoring" {
  description = "Whether to install and enable the monitoring agent during bootstrap."
  type        = bool
  default     = true
}
```

These validations check input format; they do not prove that a package exists in the operating system's repository or is installable in the current region. Deeper verification should be handled in integration tests or provisioning steps with clear diagnostics.

When calling `templatefile`, construct an object containing only the required values:

```hcl
locals {
  cloud_init = templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
    hostname     = var.hostname
    app_name     = var.app_name
    environment  = var.environment
    listen_port  = var.listen_port
    packages     = var.packages
    enable_monitoring = var.enable_monitoring
    service_name = "${var.app_name}.service"
    app_config = {
      app_name    = var.app_name
      environment = var.environment
      listen_port = var.listen_port
    }
  })
}
```

The `app_config` object groups related configuration data into a structure; the template can serialize it to JSON. Keeping the object small helps reviewers clearly see what is placed onto the machine and reduces the risk of passing sensitive data by mistake.

## Controlled cloud-init YAML Example

File `templates/cloud-init.yaml.tftpl`:

```yaml
#cloud-config
hostname: ${hostname}

packages:
%{ for package in packages ~}
  - ${yamlencode(package)}
%{ endfor ~}

write_files:
  - path: /etc/${app_name}/config.json
    owner: root:root
    permissions: '0640'
    content: |
      ${indent(6, jsonencode(app_config))}

runcmd:
  - [ systemctl, daemon-reload ]
  - [ systemctl, enable, --now, ${yamlencode(service_name)} ]
```

Here:

- `yamlencode(package)` protects package strings when inserted into a YAML list.
- `jsonencode(app_config)` generates valid JSON for the application configuration file.
- `indent(6, ...)` keeps the JSON content aligned at the proper indentation level of the YAML block scalar.
- `runcmd` uses a list-of-arguments form rather than concatenating a long shell string, avoiding several quoting errors.

`app_name` was validated against character rules before being used in the path. If an input could contain `/`, spaces, or control characters, stricter validation or a module-fixed path value is required.

For complex YAML/JSON configurations, consider constructing the entire object in HCL and calling `yamlencode`/`jsonencode` on the whole document instead of assembling YAML fragments manually. `templatefile` works well when a file layout is fixed or contains multi-line bootstrap scripts; encoders work best when data is structured and syntax correctness must be guaranteed.

## Attaching Rendered Content to a Virtual Machine

Example with the AWS provider and `aws_instance`:

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  user_data                   = local.cloud_init
  user_data_replace_on_change = false

  tags = {
    Name        = var.hostname
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

With `aws_instance.user_data`, the AWS provider takes string content and handles encoding according to the resource schema. Do not call `base64encode` again if the attribute expects plaintext. On certain other resources, such as a launch template, the `user_data` attribute may require Base64-encoded data:

```hcl
resource "aws_launch_template" "application" {
  name_prefix   = "${var.app_name}-"
  image_id      = var.ami_id
  instance_type = var.instance_type
  user_data     = base64encode(local.cloud_init)
}
```

Always check the resource schema and pinned provider version. Do not apply `aws_instance` encoding rules to `aws_launch_template` or other providers.

### Changing `user_data` Can Affect Instance Lifecycle

Changing `user_data` can trigger different behaviors depending on the resource, provider, and lifecycle attributes. With AWS `aws_instance`, `user_data_replace_on_change` controls whether changing user data requires instance replacement according to provider behavior. When set to `false`, the provider may update user data via a stop/start API operation; when set to `true`, changes may replace the instance. Read the plan and specific provider version documentation before applying.

Furthermore, updating user data metadata on the cloud does not guarantee cloud-init will re-run the entire bootstrap on an existing machine. Cloud-init usually enforces per-module frequency rules; scripts must be idempotent and have an intentional re-run mechanism if operations require it. Do not assume template edits will automatically reinstall packages or restart services on every running machine.

## Shell Script and PowerShell Templates

For bootstrap scripts, separate templates into standalone files to simplify syntax checking and review.

### Shell Template

File `templates/startup.sh.tftpl`:

```bash
#!/usr/bin/env bash
set -euo pipefail

APP_NAME=${jsonencode(app_name)}
ENVIRONMENT=${jsonencode(environment)}
LISTEN_PORT=${listen_port}

install -d -m 0755 "/etc/$${APP_NAME}"
cat > "/etc/$${APP_NAME}/environment" <<EOF
ENVIRONMENT=$${ENVIRONMENT}
LISTEN_PORT=$${LISTEN_PORT}
EOF

%{ if enable_monitoring ~}
echo "Monitoring enabled for $${APP_NAME}"
%{ else ~}
echo "Monitoring disabled for $${APP_NAME}"
%{ endif ~}
```

The template uses `jsonencode` to produce clearly quoted string literals for inputs and escapes shell `${...}` as `$${...}` so the shell evaluates them at runtime. However, `jsonencode` is not a general-purpose escaper for every shell context: do not inject arbitrary strings into command syntax, URLs, or file formats without understanding that context's rules. For free-form data, prefer writing it out to a file using an appropriate encoder and reading it back safely.

The example above also illustrates the `if` directive. `enable_monitoring` must be passed in the `vars` object as a boolean; it cannot come from an undeclared implicit variable.

### PowerShell Template

File `templates/windows-bootstrap.ps1.tftpl`:

```powershell
$AppName = ${jsonencode(app_name)}
$Environment = ${jsonencode(environment)}
$ListenPort = ${listen_port}

New-Item -Path "C:\ProgramData\$AppName" -ItemType Directory -Force | Out-Null
Set-Content -Path "C:\ProgramData\$AppName\environment.txt" -Value "ENVIRONMENT=$Environment"
Set-Content -Path "C:\ProgramData\$AppName\environment.txt" -Value "LISTEN_PORT=$ListenPort" -Append
```

PowerShell has its own `$variable` syntax, while Terraform starts interpolation at `${...}` or directives at `%{...}`. This example uses `jsonencode` to create string literals, though rendered output should still be checked with a PowerShell parser and untrusted data must never be concatenated into command expressions.

## Using `yamlencode` and `jsonencode` Instead of String Concatenation

`templatefile` does not inherently understand whether target content is YAML, JSON, or shell. If you insert a string containing quotes, colons, or newlines directly into a file, the output can break syntax or alter meaning.

Example of avoiding manual JSON assembly:

```hcl
locals {
  # Fragile when app_name contains quotes or special characters.
  config_json = "{\"app_name\": \"${var.app_name}\", \"port\": ${var.listen_port}}"
}
```

Use an encoder instead:

```hcl
locals {
  config_json = jsonencode({
    app_name = var.app_name
    port     = var.listen_port
  })

  config_yaml = yamlencode({
    app_name = var.app_name
    port     = var.listen_port
  })
}
```

Encoders handle quoting and escaping per format. If the target file is cloud-init YAML with specialized fields, you can build the entire YAML object in HCL and pass it to `yamlencode`, or use a template for fixed layout while encoding each dynamic value.

Do not use `yamlencode` to construct shell command lines or `jsonencode` to build PowerShell expressions unless you have verified exactly how the target parser interprets strings. Encoding must match the format the consumer actually reads.

## Managing Secrets in Bootstrap Content

User data and bootstrap templates are often stored or exposed across multiple layers: Terraform plans/state, cloud APIs, instance metadata, initialization logs, cloud-init output, and machine management systems. Consequently, you should not embed passwords, access keys, private keys, or long-lived tokens directly into templates.

Unsafe:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    database_password = var.database_password
  })
}
```

Even when a variable is marked `sensitive`, the value can still be stored in state or appear elsewhere when passed to a resource. `sensitive = true` primarily controls how Terraform displays the value; it does not encrypt state and does not prevent the provider from sending user data to the API.

A better design is to pass the secret's identifier or name, then have the machine retrieve the secret at runtime using a least-privilege identity:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    secret_id = var.database_secret_id
  })
}
```

The machine can use an instance role or managed identity to read the secret from a secret manager after initialization. The secret ID itself should not contain confidential information; access permissions should be scoped by workload, environment, and secret path. Bootstrap logs must never print secrets to stdout/stderr.

If passing sensitive data at machine creation time is unavoidable, evaluate its visibility across cloud APIs, state, plans, metadata, and logs; use platform protection mechanisms and have a rotation plan. Do not treat marking a variable `sensitive` as a complete security solution.

## Testing Templates and Rendered Content

Templates should be tested as part of the module before deploying real machines.

### Checking Structure and Expressions

```bash
terraform fmt -check
terraform validate
```

`terraform validate` checks configuration and can catch many expression/template errors during evaluation. However, it does not replace validating rendered output against cloud-init, YAML, JSON, shell, or PowerShell schemas.

### Checking Plan and Rendered Output

You can create temporary outputs in a test environment to verify non-sensitive properties of the rendered string:

```hcl
output "rendered_cloud_init" {
  value     = local.cloud_init
  sensitive = false
}
```

Do not expose this output in a production root module if it contains private data or internal configuration. In a test fixture, you can assert required lines:

```hcl
run "renders_cloud_init" {
  command = plan

  assert {
    condition     = strcontains(output.rendered_cloud_init, "hostname: orders-api")
    error_message = "Cloud-init must contain hostname orders-api after rendering the template."
  }

  assert {
    condition     = strcontains(output.rendered_cloud_init, "listen_port")
    error_message = "Cloud-init must write a configuration file containing the listen_port attribute."
  }
}
```

This test illustrates checking rendered content via module output. In real projects, test optional toggles enabled/disabled, empty vs. multi-element lists, special characters, and boundary values; avoid asserting on outputs that contain secrets.

### Validating Target Formats

After rendering in a test environment:

- Parse YAML with an appropriate parser to verify cloud-init structure.
- Parse JSON with `jq` or a JSON library to verify valid config files.
- Run `shellcheck` on rendered shell scripts if available in your pipeline.
- Use a PowerShell parser to verify Windows script syntax.
- Check newlines, encoding, and file permissions if the template writes config files onto the machine.

These steps test rendered output; they do not replace reviewing the plan for resource lifecycle impact. A syntactically valid template can still cause `user_data` to change and trigger a stop/start or replacement depending on the provider.

## Common Mistakes When Using `templatefile`

**Using the wrong path.** Paths tied to the working directory succeed locally but fail in CI. Use `${path.module}` for module-owned files and ensure files are packaged with the module source.

**Template does not exist before Terraform runs.** `templatefile` does not wait for a resource to create a file in the same apply. Store templates in the repository or pass dynamic values via appropriate expressions/resource dependencies.

**Forgetting to escape shell syntax.** `${HOME}` in a template is treated as interpolation by Terraform. Use `$${HOME}` to emit a literal `${HOME}` for the shell.

**Inserting raw strings directly into YAML/JSON.** Quotes or newlines can break structure. Use `yamlencode` or `jsonencode` for dynamic values.

**Concatenating untrusted input into shell commands.** A string containing control characters can alter command meaning. Validate inputs, avoid free-form shell interpolation, and prefer list-form arguments or encoded configuration files.

**Passing too many variables into a template.** A large, uncontracted `vars` object makes templates hard to review. Pass only needed values and group related settings into typed objects.

**Embedding secrets in user data.** User data can appear in state, APIs, or logs. Use a secret manager and instance identity to fetch secrets at runtime.

**Assuming user data changes automatically re-run bootstrap.** Cloud-init has per-module run frequencies and providers have specific update/replacement behaviors. Design idempotent scripts and verify lifecycle and plans.

**Encoding the wrong way for a provider attribute.** One resource expects plaintext while another requires Base64. Check the provider schema and encode only once when required.

**Checking only HCL without checking rendered output.** A template can render invalid YAML/JSON/shell syntax. Validate rendered output with appropriate parsers or tests.

## Machine Initialization Template Review Checklist

| Item | Passing Criteria |
|---|---|
| Template file | UTF-8, exists before plan, version-controlled, placed in the appropriate module |
| Path | Uses `path.module` or a well-defined path |
| Vars contract | Object contains only necessary inputs, with explicit types/validation |
| Template syntax | Interpolation, `for`, `if`, and whitespace trimming verified |
| Escaping | Literal `${`/`%{` escaped as `$${`/`%%{` |
| Output encoding | Uses format-appropriate YAML/JSON encoders; no arbitrary concatenation |
| Shell safety | Inputs validated; command injection and bad quoting avoided |
| Cloud-init | Valid YAML and script runs idempotently |
| Provider field | Plaintext/Base64 requirement and user data change behavior verified |
| Lifecycle | Plan has no unexpected replacements or stop/starts |
| Secrets | No secrets in user data or logs; runtime identity uses least privilege |
| Tests | Tests exist for rendered output, boundary inputs, and toggle options |
| Operations | Bootstrap logs, health checks, and cloud-init failure handling in place |

## Conclusion

`templatefile` separates bootstrap content from HCL and renders machine initialization files from a controlled input object. Store UTF-8 templates inside the module, use `path.module`, pass only necessary variables, validate inputs, and escape Terraform syntax when shells or other tools need to evaluate variables at runtime. For YAML/JSON, prefer `yamlencode`/`jsonencode`; for user data, verify encoding and lifecycle per resource/provider. Never embed secrets directly into bootstrap content; let the machine retrieve secrets at runtime via a least-privilege identity. Finally, test both the rendered content and the resource plan to ensure templates are syntactically valid, carry accurate data, and do not introduce unintended machine lifecycle changes.
