# Reading Files and Rendering Templates with file and templatefile

Terraform can use the contents of existing files in the configuration directory to produce values for resources, outputs, or other expressions. The `file()` function reads a UTF-8 text file verbatim; the `templatefile()` function reads a template file, substitutes passed variables, and returns the rendered string. These two functions help separate static data and template content from HCL code, making configurations easier to read, reuse, and maintain.

In Infrastructure as Code workflows, files read this way are typically application configurations, startup scripts, cloud-init data, policies, or service config templates. Understanding how Terraform resolves paths, how templates receive data, how special characters are handled, and the timing limits of file reading prevents creating dependencies that Terraform cannot manage.

## 1. What Is the `file()` Function Used For?

`file(path)` reads the contents of the file at `path` and returns a string. This function suits text files that already exist before Terraform starts running, such as banners, scripts, sample configs, or policy documents.

For example, a project has the structure:

```text
terraform-project/
├── main.tf
└── assets/
    └── application.conf
```

Contents of `assets/application.conf`:

```text
server_name = app.internal
log_level = info
```

You can read the file in HCL:

```hcl
locals {
  application_config = file("${path.module}/assets/application.conf")
}

output "application_config" {
  description = "Read application configuration contents"
  value       = local.application_config
}
```

`local.application_config` contains the entire text content of the file, including newlines. The function does not parse the content into an HCL object, JSON, or YAML; it only returns a string. If you need to convert JSON or YAML strings into data structures, use the corresponding decoding functions such as `jsondecode()` or `yamldecode()`.

`file()` requires valid UTF-8 content. For binary data, use `filebase64()` to read the content and represent it in Base64 instead of trying to read it with `file()`.

## 2. Resolving Paths with `path.module` and `path.root`

Relative paths in Terraform should be constructed intentionally so configurations work reliably when run from different directories or when a module is reused in another project.

| Expression | Meaning | Use Case |
|---|---|---|
| `path.module` | Filesystem path of the current module directory | Reading files packaged with the module |
| `path.root` | Filesystem path of the root module directory | Reading files belonging to the project's root configuration |
| `path.cwd` | Current working directory of the Terraform process | Only use when behavior truly depends on the directory where the command is invoked |

For a module with its own `templates/` or `assets/` directory, use `path.module`:

```hcl
locals {
  policy_document = file("${path.module}/policies/read-only.json")
}
```

If the module lives under `modules/network/`, the expression above still points to that module's `modules/network/` directory regardless of where the root module invokes it from. This is how files bundled with a module are packaged so consumers can reuse the module without editing paths.

`path.root` is useful when a file belongs specifically to the root project, for example:

```hcl
locals {
  environment_banner = file("${path.root}/environment/${var.environment}/banner.txt")
}
```

Do not default to `path.cwd` for files bundled with a module because the working directory can differ across local machines, pipelines, and Terraform invocations. Paths should reflect the actual location of the configuration asset they belong to.

## 3. The `templatefile()` Function and Input Data

`templatefile(path, vars)` reads a UTF-8 template file, renders template expressions using data in the `vars` object, and returns a string. The first argument is the path to the template file; the second argument is an object containing the values the template is allowed to use.

Example:

```hcl
variable "application_name" {
  type        = string
  description = "Application name"
}

variable "listen_port" {
  type        = number
  description = "Port the application listens on"
  default     = 8080
}

locals {
  application_config = templatefile("${path.module}/templates/application.conf.tftpl", {
    app_name = var.application_name
    port     = var.listen_port
  })
}
```

File `templates/application.conf.tftpl`:

```text
application = ${app_name}
listen_port = ${port}
```

If `application_name` is `catalog-api` and `listen_port` is `8080`, the result will be:

```text
application = catalog-api
listen_port = 8080
```

Inside the template, `app_name` and `port` are the attribute names passed in the `vars` object. Templates do not automatically receive all variables in the module. If a template needs a value, pass that value explicitly in the `templatefile()` call; this makes the data interface between HCL and the template file visible.

The `.tftpl` extension is a common convention for identifying Terraform template files. Terraform does not require this extension, but using a consistent convention helps editors, reviewers, and pipelines recognize which files are rendered.

## 4. Interpolation and Directive Syntax in Templates

Terraform templates use string template syntax. There are two main construct groups:

- Interpolation `${...}` evaluates an expression and inserts the result into the string.
- Directives `%{...}` control how content is generated, such as `if` conditionals, `for` loops, and `else` branches.

Example template with a conditional:

```text
application = ${app_name}

%{ if enable_metrics }
metrics = enabled
%{ else }
metrics = disabled
%{ endif }
```

If `enable_metrics` is `true`, the output contains `metrics = enabled`; if `false`, it contains `metrics = disabled`.

Example loop:

```text
packages:
%{ for package in packages }
  - ${package}
%{ endfor }
```

With `packages = ["nginx", "curl"]`, the template generates the corresponding two-line list. You can use any loop variable name; that name only exists within the scope of the loop.

Directives can be nested to render complex configurations, but keep templates simple and readable. If there is substantial selection logic or data computation, handle most of the logic in HCL and pass the prepared results into the template.

## 5. Safely Rendering YAML or JSON

When a template generates YAML or JSON, pay attention to quotes, newlines, and special characters. Manual string concatenation can produce syntactically invalid output if input data contains quotes or newlines.

For scalar values that must be represented as strings, you can use `jsonencode()` for safe string escaping. A properly quoted JSON string is also a valid scalar in YAML:

```text
application:
  name: ${jsonencode(app_name)}
  port: ${port}
```

If `app_name` contains quotes or special characters, `jsonencode()` handles escaping instead of inserting a raw string. For complete JSON structures, it is usually better to build an HCL object and call `jsonencode()` directly instead of writing all braces and commas in a template:

```hcl
locals {
  application_json = jsonencode({
    name = var.application_name
    port = var.listen_port
    tags = var.tags
  })
}
```

Similarly, `yamlencode()` can convert an HCL object or collection to YAML:

```hcl
locals {
  application_yaml = yamlencode({
    application = var.application_name
    port        = var.listen_port
    packages    = var.packages
  })
}
```

If custom text layout is not needed, `jsonencode()` or `yamlencode()` is usually easier to verify and less prone to escaping bugs. `templatefile()` is appropriate when you need a template with custom structure, comments, formatting, or manually controlled text blocks.

## 6. Complete Example: Generating cloud-config from a Template

Suppose a module deploys a server that needs a cloud-init configuration. Module directory:

```text
modules/application-server/
├── main.tf
├── variables.tf
└── templates/
    └── cloud-config.yaml.tftpl
```

File `variables.tf`:

```hcl
variable "application_name" {
  type        = string
  description = "Application name configured on the server"
}

variable "listen_port" {
  type        = number
  description = "Listening port of the application"
  default     = 8080
}

variable "packages" {
  type        = list(string)
  description = "List of packages to install"
  default     = ["nginx", "curl"]
}

variable "enable_metrics" {
  type        = bool
  description = "Whether to enable metrics configuration"
  default     = false
}
```

File `templates/cloud-config.yaml.tftpl`:

```yaml
#cloud-config
hostname: ${jsonencode(app_name)}
packages:
%{ for package in packages }
  - ${jsonencode(package)}
%{ endfor }
write_files:
  - path: /etc/application/config.yaml
    content: |
      name: ${jsonencode(app_name)}
      port: ${listen_port}
%{ if enable_metrics }
metrics:
  enabled: true
%{ else }
metrics:
  enabled: false
%{ endif }
```

File `main.tf`:

```hcl
locals {
  cloud_config = templatefile("${path.module}/templates/cloud-config.yaml.tftpl", {
    app_name       = var.application_name
    listen_port    = var.listen_port
    packages       = var.packages
    enable_metrics = var.enable_metrics
  })
}

output "rendered_cloud_config" {
  description = "Rendered cloud-config for the server"
  value       = local.cloud_config
}
```

When calling the module with `application_name = "catalog-api"`, port `8080`, the default package list, and `enable_metrics = true`, Terraform generates the cloud-config string with the hostname, packages to install, and enabled metrics section. In a real project, this string can be passed to a server resource's initialization attribute supported by the provider, such as `user_data` on certain AWS resources.

This example also shows that the template only receives the data passed in the object: `app_name`, `listen_port`, `packages`, and `enable_metrics`. When adding a new variable to the template, add the corresponding attribute to the `templatefile()` call.

## 7. Reading Static Files and Rendering Templates in the Same Module

A module can combine both functions: reading a static file with `file()` and rendering variable-driven content with `templatefile()`.

```hcl
locals {
  legal_notice = file("${path.module}/assets/legal-notice.txt")

  service_config = templatefile("${path.module}/templates/service.conf.tftpl", {
    service_name = var.service_name
    port         = var.service_port
  })
}
```

`legal-notice.txt` is read verbatim; `service.conf.tftpl` is rendered according to input data. Each local can be used where appropriate, such as passing `service_config` to a resource configuration attribute and `legal_notice` to an output or another content file.

Separating static files, templates, and HCL logic keeps component responsibilities clear. Plain text files do not need template syntax; `.tftpl` files should only be used when interpolation or content control is actually needed.

## 8. Important Limitation: Files Must Exist Before Terraform Runs

`file()` and `templatefile()` are functions operating on existing files, not resources. They do not participate in the Terraform dependency graph. Therefore, Terraform can only read files that already exist when execution begins; creating a file via a resource during the same `apply` does not create a dependency edge for these functions to wait for the file to appear.

An unsuitable design is creating a file with `local_file` and expecting `file()` to read that file during the same apply. Terraform may evaluate the reading function before the resource creates the file, resulting in a file-not-found error. Adding `depends_on` to a resource does not overcome this limitation because a function call is not a node in the resource graph.

If data is generated by another resource, pass that resource's output attribute directly to the consumer. For example, use `local_file.generated.content` or the corresponding attribute provided by the resource instead of calling `file(local_file.generated.filename)` to re-read the newly created file. If a template needs dynamic data, pass that data through the `vars` object of `templatefile()`.

Similarly, changing a template file's content on disk does not by itself make it a managed resource. On the next Terraform run, the function reads the current content at evaluation time; resulting resource changes are determined by the plan and how the provider handles that attribute.

## 9. Escaping Template Characters and Preserving Literal Content

In some files, the content to render may contain symbols resembling template syntax. For example, a shell script has `${HOME}` or another config has `%{ if ... }`. Left as-is, Terraform will misinterpret these as template expressions or directives.

Terraform provides two ways to escape:

| Written in Template | Result in Rendered String |
|---|---|
| `$${` | Literal `${` |
| `%%{` | Literal `%{` |

Example shell template:

```bash
#!/bin/sh
echo "Deploying ${app_name}"
echo "Home directory: $${HOME}"
```

If `app_name` is `catalog-api`, the result is:

```bash
#!/bin/sh
echo "Deploying catalog-api"
echo "Home directory: ${HOME}"
```

Terraform replaces `${app_name}` with the passed value, while `$${HOME}` becomes `${HOME}` for the shell to process when the script runs. If you want to preserve a literal `%{` directive in the output content, use `%%{` in the template file.

## 10. Security When Reading and Rendering Files

Files read with `file()` or content generated by `templatefile()` may contain sensitive configurations. If that string is assigned to a resource attribute, output, or other Terraform-managed data, the content can appear in state or plans depending on usage and provider schema.

Several principles to apply:

- Do not commit files containing passwords, tokens, private keys, or credentials.
- Bundle only the files actually needed with the module; control read and repository access permissions.
- Use a secret management system or the deployment environment's identity mechanism to supply secrets.
- Mark sensitive variables and outputs with `sensitive` where appropriate to limit casual display, while still protecting state and plans because this flag does not encrypt data.
- Do not print entire file contents or templates containing secrets to CI/CD logs.
- Review the plan to understand what data goes into resource attributes before applying.

Do not treat `file()` as a secret store. This function only reads files from the filesystem; it does not encrypt, authorize, or conceal content.

## 11. Common Errors and How to Handle Them

| Error or Situation | Common Cause | How to Handle |
|---|---|---|
| File does not exist | Wrong path or file absent at run start | Check file location and use `path.module` or `path.root` appropriately |
| Content is not UTF-8 | Using `file()` or `templatefile()` to read binary data or another encoding | Convert the file to UTF-8 or use `filebase64()` for binary data |
| Template reports missing variable | Name used in `${...}` or `%{ for ... }` is missing from `vars` object | Add the attribute to the `templatefile()` call or fix the variable name |
| Template produces invalid YAML/JSON | Manual string concatenation, missing escapes, or bad indentation | Use `jsonencode()`/`yamlencode()` for structured data and inspect output |
| `${...}` in script is interpolated by Terraform | Content meant to stay literal was not escaped | Use `$${` to produce literal `${` |
| `%{` is interpreted as a directive | Template has literal content matching control syntax | Use `%%{` to produce literal `%{` |
| Reading file created by resource in same apply fails | File functions do not participate in the dependency graph | Pass the resource output or data directly into the template |
| Sensitive content appears in state or logs | Reading secrets as regular files and passing into stored attributes | Use a secret manager, restrict permissions, and protect state, plans, and logs |

## 12. Practice and Verification Workflow

When introducing `file()` or `templatefile()` into a module, follow this sequence:

1. Determine whether the file is static content or a variable-driven template; choose `file()` or `templatefile()` accordingly.
2. Place files in an appropriate module directory, such as `assets/` or `templates/`, and reference them with `path.module`.
3. For templates, explicitly list required values and pass all of them through the `vars` object.
4. Check UTF-8 encoding, paths, YAML/JSON indentation, and escaping for literal `${` or `%{` symbols.
5. Run `terraform fmt` and `terraform validate` to check HCL configuration.
6. Generate a plan, inspect content and expected impact; protect the plan if sensitive data is present.
7. Apply according to the team's review workflow and verify the application or service receiving the configuration after deployment.

In Terraform modules, `file()` is suitable for reading existing text data; `templatefile()` is suitable for rendering content from structured inputs. Combining clear paths, explicit variable objects, encoding functions for structured data, and understanding dependency graph limits makes configurations easier to reuse, predict, and control.
