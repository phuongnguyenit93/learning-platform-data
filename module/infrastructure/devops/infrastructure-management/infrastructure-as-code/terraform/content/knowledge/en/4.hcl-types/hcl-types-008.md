# Writing Multi-Line Strings, String Interpolation, and Character Escaping

In Terraform, HCL uses strings to describe names, labels, paths, messages, and configuration content passed to providers. Many real-world cases require creating multi-line strings, inserting values from input variables or local values, or preserving syntax from another language such as Bash, JSON, or YAML. Without understanding how HCL processes templates and special characters, configurations can produce malformed output, extra whitespace, or inadvertently interpret a shell expression as a Terraform expression.

This lesson focuses on three skills: creating multi-line strings with heredocs, interpolating expressions into strings, and escaping template opener tokens. These skills are frequently used when writing user data, cloud-init, configuration file contents, VM initialization scripts, and file-based templates in Terraform modules.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish quoted strings from heredoc strings in HCL.
- Choose `<<EOT` or `<<-EOT` to write multi-line strings and control indentation.
- Use `${...}` to interpolate values and `%{...}` to write conditionals or loops in templates.
- Use escape sequences properly in double-quoted strings and distinguish them from heredocs.
- Preserve literal `${...}` or `%{...}` when output is forwarded to Bash or another template engine.
- Use `templatefile`, `jsonencode`, `yamlencode`, and string functions to generate maintainable content.
- Verify resulting strings before running plan/apply.

## 2. Strings in HCL

### 2.1. Double-Quoted Strings

Standard strings in HCL are enclosed in double quotes. This style fits short, single-line values such as environment names, resource names, or descriptions:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
}

locals {
  service_name = "orders-api"
  log_level    = "INFO"
}
```

Inside quoted strings, HCL supports escape sequences for double quotes, backslashes, tabs, or newlines. Quoted strings do not span physical lines directly to form multi-line text; use `\n` or switch to heredocs when readable multi-line content is needed.

### 2.2. Heredocs for Multi-Line Strings

Heredocs let you write multi-line content without concatenating strings with `\n`. The syntax starts with `<<` and a delimiter marker chosen by the author. The closing marker must appear on its own line:

```hcl
locals {
  startup_script = <<EOT
#!/usr/bin/env bash
echo "Starting ${var.service_name}"
echo "Environment: ${var.environment}"
EOT
}
```

Everything between the opening line and the closing marker line becomes a multi-line string. Heredocs are still template strings: `${...}` expressions and `%{...}` template directives inside are still evaluated by Terraform. Thus, if the content is a script or configuration file whose syntax overlaps HCL template markers, those markers must be escaped.

Choose an easily recognizable marker such as `EOT`, `SCRIPT`, `CLOUD_CONFIG`, or a distinctive name to avoid colliding with a line of content. The closing marker line is not part of the resulting string.

### 2.3. Indented Heredocs

When you want to align content with surrounding HCL structure, use `<<-MARKER`. Terraform strips common leading indentation from content lines, preventing extra spaces from entering the resulting string just because the code sits inside a block:

```hcl
locals {
  cloud_init = <<-CLOUD
    #cloud-config
    packages:
      - nginx
      - jq
    runcmd:
      - systemctl enable nginx
      - systemctl start nginx
  CLOUD
}
```

With `<<-`, lines can be indented inside the HCL file and Terraform removes the shared indentation prefix. Relative indentation levels inside the content still preserve YAML structure. With standard `<<`, leading whitespace on each line is preserved verbatim.

Choose the heredoc form based on target content. YAML, cloud-init, and structured config files often require exact relative indentation. After changing indentation, inspect the rendered string because a single wrong indentation level can make the output file invalid.

## 3. String Interpolation with `${...}`

### 3.1. Inserting Variable Values and Expressions

The `${...}` marker denotes a Terraform expression to evaluate and convert into string content. Example:

```hcl
variable "service_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  resource_name = "${var.service_name}-${var.environment}"
  description   = "Deploy ${var.service_name} into ${var.environment}"
}
```

Expressions inside `${...}` can reference input variables, local values, module outputs, or function results. Terraform evaluates the expression when computing the configuration and produces the corresponding string value.

For a single expression, assign it directly without template interpolation:

```hcl
locals {
  service_name  = var.service_name
  resource_name = "${var.service_name}-${var.environment}"
}
```

In the example above, `service_name` only needs the variable's value, whereas `resource_name` combines multiple parts and therefore uses a template string.

### 3.2. Concatenating and Formatting Strings

Multiple expressions can be interpolated within the same string. When structured formatting rules are needed, `format` is often easier to read:

```hcl
locals {
  display_name = format("%s-%s", var.service_name, var.environment)
  endpoint     = format("https://%s.%s.example.net", var.service_name, var.environment)
}
```

Other commonly used string functions include:

| Function | Purpose | Example |
|---|---|---|
| `format` | Formats a string using placeholders | `format("%s-%02d", "node", 3)` produces `node-03` |
| `join` | Joins a list into a string with a delimiter | `join(",", var.subnet_ids)` |
| `formatlist` | Formats each element of a list | `formatlist("%s.example.net", var.hosts)` |
| `replace` | Replaces matching substrings | `replace(var.name, "_", "-")` |
| `indent` | Adds leading spaces to lines after the first line | `indent(4, local.config_text)` |
| `chomp` | Removes trailing newline characters | `chomp(local.multiline_text)` |
| `trimspace` | Strips leading and trailing whitespace | `trimspace(var.description)` |

You do not need to turn every concatenation into a long template. Use `join` for lists, `format` for recurring string patterns, and `trimspace` or `chomp` to manage whitespace intentionally.

### 3.3. Interpolating Complex Values

Template interpolation produces a string. When representing lists, maps, or objects in a structured format, do not assemble brackets and quotes by hand. Use `jsonencode` or `yamlencode` so Terraform serializes values with valid syntax:

```hcl
locals {
  application_config = {
    name        = var.service_name
    environment = var.environment
    ports       = var.application_ports
    labels      = var.common_tags
  }

  application_json = jsonencode(local.application_config)
  application_yaml = yamlencode(local.application_config)
}
```

This approach properly handles quotes, newlines, booleans, numbers, and nested structures. It also reduces the risk of generating malformed JSON or YAML when an input contains special characters.

## 4. Character Escaping in Quoted Strings

Inside double-quoted strings, a backslash `\` starts an escape sequence. Common escape sequences include:

| Syntax in HCL | Resulting character | Meaning |
|---|---|---|
| `\n` | Newline | Starts a new line |
| `\r` | Carriage return | CR control character |
| `\t` | Tab | Indents with a tab character |
| `\"` | `"` | Inserts a double quote inside the string |
| `\\` | `\` | Inserts a single backslash in the output |
| `\uNNNN` | Unicode character | Four-hex-digit Unicode code point |
| `\UNNNNNNNN` | Unicode character | Eight-hex-digit Unicode code point |

Example creating a multi-line message using a quoted string:

```hcl
locals {
  summary = "Service: ${var.service_name}\nEnvironment: ${var.environment}\nStatus: ready"
}
```

The output has three lines. Use escape sequences when strings are short and need only a few control characters. For long text, scripts, or structured content, heredocs are usually easier to read and less error-prone.

**Note:** heredocs do not process escape sequences the way quoted strings do. Inside a heredoc, `\n` is literally a backslash followed by the letter `n`; to break a line, insert an actual newline. Heredocs still evaluate `${...}` interpolations and `%{...}` template directives.

## 5. Escaping Interpolation and Template Directives

Sometimes Terraform needs to generate content containing literal `${` or `%{` for another program to process later. A common example is a Bash script using `${HOME}` or `${PATH}`.

### 5.1. Preserving `${` with `$${`

In both quoted strings and heredocs, write `$${` so Terraform outputs a literal `${` without starting a Terraform expression:

```hcl
locals {
  shell_script = <<-SCRIPT
    #!/usr/bin/env bash
    echo "Deploying ${var.service_name}"
    echo "Home directory: $${HOME}"
    echo "Current path: $${PATH}"
    printf "Application: %s\n" "$${APP_NAME:-unknown}"
  SCRIPT
}
```

In the rendered result, `${var.service_name}` is replaced by Terraform with the variable's value. `$${HOME}`, `$${PATH}`, and `$${APP_NAME:-unknown}` become `${HOME}`, `${PATH}`, and `${APP_NAME:-unknown}` for Bash to evaluate when the script runs.

Do not use `\${` to escape interpolation. HCL's template escaping syntax is `$${` for `${` and `%%{` for `%{`.

### 5.2. Preserving `%{` with `%%{`

`%{` starts an HCL template directive such as `if`, `for`, `else`, `endif`, or `endfor`. If output must contain a literal `%{`, write `%%{` in the template:

```hcl
locals {
  literal_template_marker = "%%{ this is text for another template engine }"
}
```

The result starts with `%{`. This mechanism is useful when Terraform generates configuration files for another tool with its own template syntax.

## 6. Template Directives `%{...}`

Besides expression interpolation, HCL templates support directives to control generated content. Common directives are `if` and `for`.

### 6.1. Conditionals in Templates

```hcl
locals {
  nginx_config = <<-NGINX
    server {
      listen 80;
      server_name ${var.hostname};
    %{ if var.enable_status_endpoint }
      location /status {
        return 200 "ok";
      }
    %{ endif }
    }
  NGINX
}
```

When `enable_status_endpoint` is `true`, the `location /status` section is included in the string. When `false`, that section is omitted. The condition should evaluate to a boolean for predictable results.

### 6.2. Iterating Over Lists

```hcl
variable "backend_addresses" {
  type = list(string)
}

locals {
  upstream_config = <<-NGINX
    upstream application {
    %{ for address in var.backend_addresses }
      server ${address};
    %{ endfor }
    }
  NGINX
}
```

For each item in `backend_addresses`, Terraform generates a `server` line. The `for` directive can iterate over lists, tuples, or maps; when iterating over a map, it can bind both key and value. Use a deterministic ordering if output order matters, such as sorting keys before constructing a list.

### 6.3. Controlling Whitespace in Templates

Directives can leave blank lines or extra spaces from the lines holding the directives themselves. The `~` marker strips adjacent whitespace:

- `%{~` strips whitespace immediately before the directive.
- `~}` strips whitespace immediately after the directive.

Example:

```hcl
locals {
  hosts = <<-EOT
    %{ for host in var.hosts ~}
    server ${host.name} ${host.address};
    %{ endfor ~}
  EOT
}
```

The `~}` at the end of the `for` directive strips trailing whitespace after the directive—in this case, the newline before the first item. Use strip markers carefully: stripping too much whitespace can merge lines together or break output formatting. Inspect the rendered output directly.

## 7. Using File Templates with `templatefile`

When a template is long or shared across multiple configurations, placing its content in a separate file can improve maintainability. `templatefile(path, vars)` reads a UTF-8 file and evaluates HCL template syntax inside it. The `.tftpl` extension is a common naming convention to distinguish template files from Terraform files.

Example structure:

```text
terraform-project/
  main.tf
  variables.tf
  templates/
    cloud-init.tftpl
```

In `main.tf`:

```hcl
locals {
  rendered_cloud_init = templatefile("${path.module}/templates/cloud-init.tftpl", {
    hostname = var.hostname
    packages = var.packages
    region   = var.region
  })
}
```

Contents of `templates/cloud-init.tftpl`:

```yaml
#cloud-config
hostname: ${hostname}
package_update: true
packages:
%{ for package in packages ~}
  - ${package}
%{ endfor ~}
write_files:
  - path: /etc/app/region
    content: ${region}
```

Inside the template file, `hostname`, `packages`, and `region` are attributes of the object passed as the second argument. Templates cannot directly access `var.hostname` or `local.*` from the outer module; all required data must be explicitly passed in the `vars` object.

`templatefile` reads an existing file when Terraform begins evaluating the configuration. It cannot read a file created by a resource during the same `apply`. If content must be built from Terraform values, use template functions inside the configuration and pass the result to the appropriate resource.

Distinguishing `file()` and `templatefile()`:

| Function | Behavior | When to use |
|---|---|---|
| `file(path)` | Reads UTF-8 file contents as a string without evaluating `${...}` or `%{...}` as templates | Complete static text files |
| `templatefile(path, vars)` | Reads UTF-8 file and renders interpolations/directives with the passed variables object | Template files needing variable substitution or loops/conditionals |

## 8. Generating JSON and YAML Safely

When the goal is producing JSON or YAML, prefer Terraform's built-in encoders instead of writing templates full of quotes and escapes.

```hcl
locals {
  app_settings = {
    service     = var.service_name
    environment = var.environment
    enabled     = true
    ports       = var.application_ports
    metadata = {
      managed_by = "terraform"
      team       = var.team_name
    }
  }

  app_settings_json = jsonencode(local.app_settings)
  app_settings_yaml = yamlencode(local.app_settings)
}
```

`jsonencode` serializes a Terraform object into valid JSON; `yamlencode` serializes it into YAML. Encoders properly handle quotes, backslashes, newlines, numbers, booleans, lists, and nested objects. If you need a conditional field, adjust the Terraform object prior to encoding instead of concatenating a JSON fragment by hand.

For example, generating cloud-init content can use `yamlencode` for the structured data:

```hcl
locals {
  cloud_config = yamlencode({
    hostname      = var.hostname
    package_update = true
    packages      = var.packages
  })
}
```

The emitted YAML may differ in indentation or formatting style from a hand-written YAML file, yet it represents the exact same data. If a service requires a specific layout, inspect the final output and test it with an appropriate parser.

## 9. Security and Correctness Considerations for Generated Content

Terraform only evaluates HCL templates and substitutes values into strings. It does not automatically escape data for the target language's context. A valid HCL value can still break JSON, YAML, shell scripts, SQL, or web server configs if inserted directly without proper encoding.

Follow these principles:

- Use `jsonencode` for JSON and `yamlencode` for YAML instead of manually concatenating quotes, commas, and braces.
- For shell scripts, separate Terraform variables to interpolate from shell variables preserved with `$${...}`.
- Do not treat interpolation as a shell quoting mechanism or input validation. Validate inputs and use safe argument-passing mechanisms for the target tool.
- Never hardcode tokens, passwords, or access keys into heredocs or committed `.tftpl` files.
- If a template receives sensitive values, manage secret sources properly and remember values can appear in state, plans, or resource user data.
- Restrict template file read permissions and access to rendered outputs according to data sensitivity.

Marking a variable or output `sensitive` redacts some CLI output, but does not remove the value from state. State encryption, backend access control, and protecting plan artifacts still need separate configuration.

## 10. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Writing literal multiple lines inside a quoted string | Quoted strings do not support heredoc syntax | Use `\n` for short strings or switch to a heredoc |
| Bash `${HOME}` is treated by Terraform as a variable | `${` opens interpolation | Write `$${HOME}` to preserve it for Bash |
| Another tool's template gets evaluated by Terraform | Content contains `%{`, matching HCL directive syntax | Write `%%{` when a literal `%{` is needed |
| Heredoc outputs `\n` literally instead of a newline | Heredocs do not interpret quoted-string escape sequences | Insert actual line breaks inside the heredoc |
| Emitted YAML/JSON file is invalid | Manual string concatenation broke quotes or escaping | Build an object and use `yamlencode` or `jsonencode` |
| Output has unexpected blank lines or bad indentation | Heredoc or template directives introduced unintended whitespace | Check `<<-`, strip markers, and rendered output |
| `templatefile` reports missing variable | Variable used in template is absent from `vars` object | Pass all required attributes in the second argument |
| `templatefile` cannot find a newly created file | Template file must exist when Terraform evaluates configuration | Include the file in source before running Terraform |
| Template produces a broken script | Inserted value was not escaped for shell syntax | Validate inputs and apply proper quoting/parameter passing |

## 11. Verifying Strings Before Deployment

### 11.1. Using `terraform fmt` and `terraform validate`

`terraform fmt` standardizes HCL formatting, while `terraform validate` checks configuration structure and certain expression errors. Both commands belong in regular verification workflows:

```bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
```

`validate` does not prove that generated cloud-init, shell scripts, or JSON are valid for the target program. Also inspect the resulting string and test it with the corresponding parser or test harness.

### 11.2. Using `terraform console` to Inspect Expression Results

`terraform console` lets you evaluate Terraform expressions in the current configuration context. You can test heredocs, escapes, `jsonencode`, `yamlencode`, or string functions before applying infrastructure:

```bash
terraform console
```

Example expressions you can enter in the console:

```hcl
"first line\nsecond line"
join(", ", ["web", "worker", "scheduler"])
jsonencode({ name = "orders-api", enabled = true })
```

When inspecting multi-line content, examine the full output and confirm that line breaks, spacing, and special characters match what the target program expects. Exit the console with `exit` or your terminal's end-of-session shortcut.

### 11.3. Testing Templates with Representative Data

For a template with multiple branches, build test cases covering:

- Plain strings without special characters.
- Strings containing double quotes, backslashes, `$`, or `%`.
- Empty lists, single-item lists, and multi-item lists.
- Enabled and disabled conditional branches.
- Optional values absent or empty per the input contract.
- Unicode characters and multi-line text.

Verify both rendered content and target tool behavior. For JSON, parse output with a JSON parser; for YAML or cloud-init, run an appropriate validator; for shell scripts, run syntax checks and test in a sandbox environment. You do not need to apply real infrastructure just to verify a string expression.

## 12. Hands-On Practice Workflow

You can practice using these steps:

1. Declare `service_name`, `environment`, `hostname`, and a list of packages as input variables.
2. Write a short quoted string using interpolation and an escaped newline.
3. Write a multi-line cloud-init heredoc, trying both `<<` and `<<-` to compare whitespace.
4. Add an `%{ if }` conditional to include or omit an optional configuration section.
5. Loop over a list of backends with `%{ for }` and observe blank lines in the output.
6. Add a shell variable such as `${HOME}` to a script and use `$${HOME}` so Terraform preserves it.
7. Move a long template into a `.tftpl` file, render it with `templatefile`, and pass variables via an object.
8. Build a configuration object and serialize it to JSON/YAML using built-in encoders.
9. Verify outputs using `terraform console`, target format parsers, and a sandbox environment.

## 13. Checklist Before Using Template Strings

- [ ] Chosen quoted string or heredoc suited to content length and format.
- [ ] Identified which expressions Terraform should interpolate and which tokens must remain literal for another program.
- [ ] Used `$${` for literal `${` and `%%{` for literal `%{`.
- [ ] Distinguished quoted-string escape sequences from heredoc behavior.
- [ ] Checked indentation, blank lines, and trailing newlines in rendered output.
- [ ] Used `jsonencode` or `yamlencode` for structured data where appropriate.
- [ ] For `templatefile`, passed all variables in `vars` and ensured the file exists prior to execution.
- [ ] Validated inputs and escaped them appropriately for the target language context.
- [ ] Protected potentially sensitive rendered content in state, plans, and target environments.
- [ ] Tested rendered output with appropriate tools before applying.

## 14. Self-Assessment Questions

1. When should you use a heredoc instead of a quoted string?
2. What is the difference between `<<EOT` and `<<-EOT`?
3. Inside a quoted string, what does `\n` produce? What does the same sequence mean inside a heredoc?
4. What two kinds of processing do `${var.name}` and `%{ if ... }` perform?
5. Why must Bash `${HOME}` be written as `$${HOME}` inside a Terraform template?
6. What syntax makes Terraform output a literal `%{`?
7. Where does `templatefile` get its variables from, and how does it differ from `file`?
8. Why should you use `jsonencode` instead of concatenating JSON manually with interpolation?

Learners are ready for the next lab when they can construct a properly formatted multi-line string, explain every interpolation and escape point, and verify that the final output is valid for the program that consumes it.
