# Transforming Data with jsonencode, jsondecode, yamlencode, and yamldecode

Terraform frequently exchanges data with external systems: creating IAM policies in JSON, generating cloud-init configuration in YAML, reading environment config files, or consuming data from an API. HCL has its own data types, whereas those systems typically use JSON or YAML. The four functions `jsonencode`, `jsondecode`, `yamlencode`, and `yamldecode` bridge these two representations.

Understanding these functions properly helps configure structured data safely, avoid quote and escaping bugs from manual string concatenation, and control data type differences when converting back and forth between HCL, JSON, and YAML. This is an important skill when practicing Terraform from resources, modules, and expressions to controlled infrastructure deployment.

## 1. Two Directions of Data Conversion

The encode and decode functions operate in opposite directions:

| Function | Input | Result | Purpose |
| --- | --- | --- | --- |
| `jsonencode(value)` | Terraform value | JSON string | Generate JSON from HCL data |
| `jsondecode(string)` | Valid JSON string | Terraform value | Parse JSON into data accessible in expressions |
| `yamlencode(value)` | Terraform value | YAML string | Generate YAML from HCL data |
| `yamldecode(string)` | Valid YAML string within Terraform's supported subset | Terraform value | Parse YAML into data accessible in expressions |

A simple way to remember: `encode` converts a Terraform value into formatted text; `decode` parses formatted text into a Terraform value. These functions handle data representation during configuration evaluation. They do not send data to APIs, create resources, or save content to files on their own.

For example, an HCL object can be converted into a JSON string to assign to a resource's `policy` attribute. Conversely, a JSON file can be read with `file` and parsed with `jsondecode` to access configuration fields.

## 2. Converting Terraform Values to JSON with jsonencode

`jsonencode` takes a Terraform value and returns a JSON string. This function is appropriate when a resource attribute, provider, or external tool expects JSON content.

For example, creating an access policy for a bucket:

```hcl
variable "bucket_arn" {
  description = "ARN of the bucket storing documents"
  type        = string
}

locals {
  read_policy = {
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${var.bucket_arn}/*"
      }
    ]
  }

  read_policy_json = jsonencode(local.read_policy)
}
```

`local.read_policy` is a Terraform object containing a statement list. `jsonencode` converts the entire structure into a valid JSON string, automatically handling quotes, commas, braces, and necessary character escaping. When a resource needs a JSON string, you can pass `local.read_policy_json` to the corresponding attribute per the provider schema.

An example output has an equivalent structure:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::example-documents/*"
    }
  ]
}
```

The actual output of `jsonencode` is normally compact single-line JSON. The line breaks above are only for readability. Do not depend on whitespace or formatting of the generated string; focus on the JSON structure and values.

### Mapping Terraform Types to JSON

JSON has string, number, boolean, null, array, and object types. Terraform maps its data types to corresponding forms:

| Terraform Value | JSON Form |
| --- | --- |
| `string` | String |
| `number` | Number |
| `bool` | Boolean |
| `null` | Null |
| `list` or `tuple` | Array |
| `set` | Array |
| `map` or `object` | Object |

JSON does not have separate types for `set`, `tuple`, or schema-bound `object`. Therefore, during encoding, some Terraform type distinctions are lost. For example, both `list` and `tuple` become arrays; `set` also becomes an array and should not be used to represent data where element order matters. For string sets, Terraform sorts elements lexicographically when encoding; for other element types, do not rely on the generated array's order.

## 3. Reading JSON into Terraform Values with jsondecode

`jsondecode` takes a valid JSON string and returns the corresponding Terraform value. This function is often combined with `file` to read an existing JSON file in the project:

```hcl
locals {
  application_config = jsondecode(
    file("${path.module}/application-config.json")
  )
}

resource "example_service" "app" {
  name = local.application_config.service_name
  port = local.application_config.port
}
```

Suppose `application-config.json` contains:

```json
{
  "service_name": "catalog-api",
  "port": 8080,
  "enabled": true,
  "allowed_origins": ["https://app.example.com", "https://admin.example.com"]
}
```

After decoding, Terraform can access attributes such as `local.application_config.service_name`, `local.application_config.port`, and `local.application_config.enabled`. JSON objects become Terraform objects; JSON arrays become tuples; string, number, boolean, and null values retain their corresponding meanings.

The exact type of the result is inferred from the JSON content. Therefore, if a file can vary across environments, verify that required fields still exist and have appropriate types before passing them into resources or modules.

### Accessing Attributes and Elements

For a decoded object, attributes can be accessed using dot notation when the attribute name is valid:

```hcl
local.application_config.service_name
```

If a key name contains special characters or does not fit attribute syntax, use index syntax:

```hcl
local.application_config["service-name"]
```

For arrays or tuples, use zero-based indices, such as `local.application_config.allowed_origins[0]`. Before accessing, confirm whether the JSON structure contains that key or element; accessing a non-existent key can cause an evaluation error.

## 4. Converting Terraform Values to YAML with yamlencode

`yamlencode` converts a Terraform value into a YAML string. YAML is commonly used in cloud-init, Kubernetes manifests, configuration tools, and systems requiring human-readable configuration files.

For example, generating cloud-config data for a virtual machine:

```hcl
variable "app_port" {
  type    = number
  default = 8080
}

locals {
  cloud_config = {
    package_update = true
    packages       = ["nginx", "curl"]
    write_files = [
      {
        path        = "/etc/catalog/config.json"
        permissions = "0644"
        content = jsonencode({
          port    = var.app_port
          log_dir = "/var/log/catalog"
        })
      }
    ]
  }

  cloud_config_yaml = yamlencode(local.cloud_config)
}
```

`yamlencode` generates YAML content from objects, lists, and primitive values. In this example, the `content` attribute is a JSON string produced by `jsonencode`; when `yamlencode` processes the outer object, that JSON string is represented as a YAML scalar. This combination is useful when an external configuration format embeds a sub-file in another format.

YAML supports multiple presentation styles such as block style and flow style. `yamlencode` chooses an appropriate representation for the input value; do not depend on whitespace, quotes, or formatting order to test the output. Inspect the parsed content if you need to verify structure.

## 5. Reading YAML into Terraform Values with yamldecode

`yamldecode` takes a YAML string and converts it into a Terraform value. When reading a YAML file in a repository, you can combine it with `file`:

```hcl
locals {
  deployment = yamldecode(
    file("${path.module}/deployment.yaml")
  )
}

resource "example_service" "app" {
  name     = local.deployment.service.name
  replicas = local.deployment.service.replicas
}
```

File `deployment.yaml`:

```yaml
service:
  name: catalog-api
  replicas: 3
  enabled: true
  ports:
    - 8080
    - 8443
```

After decoding, you can access `local.deployment.service.name`, `local.deployment.service.replicas`, and the elements in `local.deployment.service.ports`. YAML mappings become Terraform objects; sequences become tuples; scalars are converted into string, number, bool, or null according to Terraform's supported YAML parsing rules.

### YAML Scalar Typing Rules

YAML can infer types from how scalars are written. Example:

```yaml
port: 8080
enabled: true
description: "true"
empty_value: null
```

In this example, `port` is read as a number, `enabled` as a bool, `description` remains a string because it is quoted, and `empty_value` becomes null. If a value must remain a string, enclose it in quotes to prevent the parser from interpreting it as a number, boolean, or null.

Strings like region codes, mock account numbers, versions with leading zeros, or dates require special attention. For example, `version: "01.02"` explicitly indicates a string; omitting quotes lets the parser interpret it under scalar rules and alter the type or value. For identifier data, explicitly declare it as a string.

## 6. YAML Type Mapping and Limitations of yamldecode

Terraform supports a subset of YAML 1.2 and maps YAML structures to Terraform types:

| YAML Construct | Terraform Value |
| --- | --- |
| String scalar | `string` |
| Integer or float scalar | `number` |
| Boolean scalar | `bool` |
| Null scalar | `null` |
| Sequence (`- item`) | `tuple` |
| Mapping (`key: value`) | `object` |
| Recognized timestamp scalar | `string` |

Several important limitations:

- Input content must be a single YAML document. `yamldecode` cannot read a stream containing multiple YAML documents separated by `---`.
- Mapping keys must be strings to be converted into a Terraform object.
- Terraform supports a subset of YAML types and tags; custom tags or structures that cannot map to Terraform types will fail.
- YAML anchors and aliases are supported within the function's limits; aliases must reference previously declared anchors, and circular references are not supported.
- YAML timestamps are converted to strings rather than a dedicated Terraform date/time type.

When receiving YAML generated by another system, verify formatting, tags, anchors, and document count. If a system outputs multi-document YAML, split each document in an appropriate preprocessing step before passing each string into `yamldecode`.

## 7. Comparing JSON and YAML for Data Exchange

| Criterion | JSON | YAML |
| --- | --- | --- |
| Syntax | Strict, uses braces, commas, and quotes | Flexible, commonly uses indentation and scalars |
| Readability | Clear for small structures; brace-heavy when deeply nested | Easy to read for multi-level structures |
| Data types | String, number, boolean, null, array, object | Scalar, sequence, mapping, and some tags |
| Comments | Comments not supported in standard JSON | Comments supported |
| Compatibility | Very common in APIs and policies | Common in deployment configs and DevOps tools |
| Terraform functions | `jsonencode`, `jsondecode` | `yamlencode`, `yamldecode` |

Choose the format according to the contract of the receiving system. If an API requires JSON, use JSON even if YAML is easier to read. If cloud-init or a deployment tool requires YAML, use YAML. Do not pick a format solely based on personal preference because the format is part of the interface between Terraform and external systems.

## 8. Round-Trips Do Not Preserve Every Detail

Encoding and then decoding usually preserves data semantics representable in both formats, but does not preserve every original detail.

Example:

```hcl
locals {
  original = {
    name  = "catalog-api"
    ports = [8080, 8443]
  }

  json_text = jsonencode(local.original)
  decoded   = jsondecode(local.json_text)
}
```

`decoded` has an equivalent data structure to `original`, but exact structural types may differ: decoded objects become objects, arrays become tuples; Terraform cannot recover whether the original intent was `list`, `set`, `tuple`, `map`, or `object` from JSON alone.

Similarly, `yamlencode` followed by `yamldecode` does not preserve comments, indentation, quoting style, or formatting of the original YAML file. YAML-specific types can also be normalized to the closest Terraform type in the supported subset. Therefore, do not use a round-trip as a formatter for source files if comments or presentation layout must be preserved.

For data requiring a specific target type, declare a type constraint on an input variable or convert explicitly with appropriate functions. For example, if a decoded value is a tuple while a resource or module requires `list(string)`, use `tolist(...)` after ensuring the elements are compatible.

## 9. Validating Data Before Use

A syntactically valid JSON/YAML file can still lack required fields or contain types incompatible with the module. Separate two steps: parsing the format and validating data structure/semantics.

### Checking Whether a JSON String Can Be Parsed

When receiving JSON via an input variable, you can use `can` in validation to test parsing:

```hcl
variable "raw_config_json" {
  description = "Service configuration in JSON format"
  type        = string

  validation {
    condition     = can(jsondecode(var.raw_config_json))
    error_message = "raw_config_json must contain a valid JSON document."
  }
}
```

If the root value must be a JSON object, you can check whether keys can be extracted right inside variable validation:

```hcl
variable "raw_config_json" {
  description = "Service configuration as a JSON object"
  type        = string

  validation {
    condition     = can(keys(jsondecode(var.raw_config_json)))
    error_message = "JSON configuration must have an object at the top level."
  }
}
```

This condition checks whether keys can be retrieved from the decoded value, matching a top-level JSON object. After parsing, continue checking required fields, data types, and allowed ranges.

### Handling Optional Fields

When external data has optional fields, `try` can supply a fallback value if access causes an error:

```hcl
locals {
  deployment = yamldecode(file("${path.module}/deployment.yaml"))
  replicas   = try(local.deployment.service.replicas, 1)
}
```

In this example, if `service.replicas` does not exist or cannot be accessed, Terraform uses `1`. Only use fallbacks when the default has valid business meaning. For required fields such as resource names, let validation report a clear error rather than silently supplying a substitute value.

### Testing Configuration in the Console

`terraform console` helps test encode/decode functions and inspect result types within the module context:

```bash
terraform console
```

Some expressions to test:

```hcl
jsondecode("{\"port\": 8080, \"enabled\": true}")
yamldecode("service:\n  name: catalog-api\n  replicas: 3")
jsonencode({ name = "catalog-api", port = 8080 })
yamlencode({ name = "catalog-api", enabled = true })
```

You can use `type(...)` in Terraform console to view the decoded result's type, such as `type(jsondecode("[1, 2, 3]"))`. The `type` function is a console inspection tool, not a function to call directly in ordinary configuration expressions.

## 10. Reading Data Files and Terraform Evaluation Boundaries

A common pattern is:

```hcl
locals {
  json_config = jsondecode(file("${path.module}/config.json"))
  yaml_config = yamldecode(file("${path.module}/config.yaml"))
}
```

`path.module` helps reference files relative to the module directory containing the expression. This is useful when a module is called from multiple root modules or different locations in a repository.

`file`, `jsondecode`, and `yamldecode` process files already present in the environment where Terraform runs. Terraform cannot use `file()` to read a file that will be created by a resource during the same `apply`, because file-reading functions are evaluated before resource actions execute. If data is generated during deployment, use resource/provider outputs or attributes to pass data along the dependency graph instead of expecting `file()` to read a future file.

For templated content, `templatefile` can read a template file and substitute passed variables. When a template needs embedded JSON, use `jsonencode` for structured values rather than manually concatenating quotes and commas:

```hcl
locals {
  rendered_config = templatefile("${path.module}/templates/app.conf.tftpl", {
    service_name = var.service_name
    settings = jsonencode({
      port    = var.app_port
      enabled = var.enable_app
    })
  })
}
```

Inside the template file, the `settings` value can be inserted as an encoded JSON string. This ensures data containing quotes or special characters is properly JSON-escaped.

## 11. Security and Data Quality

Encoding data does not make it secret. If JSON/YAML contains passwords, tokens, access keys, or sensitive information, the encoded string still contains that data in readable form once decoded. State, plans, CI logs, and deployment artifacts may also store or display these values.

Several principles to follow:

- Do not commit JSON/YAML files containing secrets to public repositories.
- Restrict read permissions for input files, state, plans, and pipeline logs.
- Fetch secrets from a secret manager or controlled source; avoid hardcoding them into HCL or templates.
- Use `sensitive = true` for appropriate inputs/outputs to reduce unintended display, while remembering this does not remove the data from state.
- Validate decoded data using type constraints and validation before using it to create resources.
- Use `jsonencode` or `yamlencode` to serialize structures rather than manual string concatenation, reducing escaping bugs and syntax errors.

In particular, never run `jsondecode` or `yamldecode` on untrusted data and assume every field is safe. Parsers only validate format structure; the module still must validate which fields are allowed to affect resources, permissions, or network configurations.

## 12. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `jsondecode` raises an error | JSON string has invalid quotes, commas, escaping, or brackets | Inspect source string and test in `terraform console` |
| `yamldecode` raises an error | Bad indentation, multiple documents, unsupported tags, or unsupported constructs | Check YAML with a proper parser and ensure a single document |
| Attribute access raises an error | Key does not exist or key name cannot be used with dot syntax | Use `["key"]` syntax and inspect decoded contents |
| Resource receives wrong type | JSON/YAML inferred scalar as number/bool/null instead of string | Quote scalars that must remain strings |
| Duplicate elements or order lost | Data was passed through a `set` | Use `list` if order and duplicates must be preserved |
| File not found | Relative path is wrong for the module or file does not yet exist | Use `${path.module}` and verify input file |
| Data exposed in plan/logs | Encoding does not hide sensitive content | Audit access permissions and secret delivery |

## 13. Practical Workflow

When integrating JSON or YAML into a Terraform module, follow this workflow:

1. Determine whether the receiving system requires JSON or YAML and the exact structure of the contract.
2. Declare data using Terraform objects, maps, lists, or other appropriate types.
3. Use `jsonencode` or `yamlencode` to generate output strings; avoid manually concatenating quotes and commas.
4. When reading files, combine `file` with `jsondecode` or `yamldecode`.
5. Validate decoded data: required fields, types, allowed values, and optional fields.
6. Run `terraform fmt`, `terraform validate`, and `terraform plan` to check the configuration before apply.
7. Protect data files, state, plans, and logs if they may contain sensitive information.

For example, you can validate the module with:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

These commands verify the module and planned changes. They do not replace verifying the JSON/YAML contract against the consuming system; test the actual output structure in an appropriate environment before integrating.

## 14. Misconceptions to Avoid

**“`jsonencode` creates a JSON file.”** Incorrect. The function returns a JSON string; writing that string to a file requires another mechanism and does not happen automatically.

**“`jsondecode` returns a string.”** Incorrect. The function parses JSON and returns a Terraform value such as string, number, bool, null, tuple, or object depending on the data.

**“JSON/YAML preserves all Terraform collection types.”** Incorrect. These formats do not store the full distinction between list, tuple, set, map, and object; several types map to arrays or objects.

**“`yamlencode` followed by `yamldecode` preserves YAML comments and formatting.”** Incorrect. These functions transform data; they do not preserve document presentation style.

**“Encoded data is secured.”** Incorrect. Encoding only changes representation; secrets remain in the string and can appear in state or logs.

**“Terraform can use `file()` to read a file created by a resource in the same apply.”** Incorrect. File-reading functions process files already on disk when Terraform evaluates the configuration.

## 15. Self-Check Questions

1. When should you use `jsonencode` instead of building a JSON string via interpolation?
2. Which Terraform types does `jsondecode` convert a JSON array and a JSON object into?
3. Why does a YAML scalar need quotes if it must remain a string?
4. Do `yamlencode` and `yamldecode` preserve comments, original ordering, and indentation?
5. Why can `file()` not be used to read a file that is only created by a resource in the same `apply`?
6. What checks should be performed after decoding a configuration file supplied by an external system?
7. Why does secret data still need protection even after being converted to JSON or YAML?

When you can answer these questions, you can select the right exchange format, convert HCL structures to JSON/YAML and back, validate input data before use, and avoid common pitfalls with types, formatting, and security.
