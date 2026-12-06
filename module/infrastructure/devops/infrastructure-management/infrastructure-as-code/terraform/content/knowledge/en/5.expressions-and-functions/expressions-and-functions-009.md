# Understanding the Impact of Time-Dependent Functions or Changing Data on Plans

## Why Can the Same Configuration Produce Different Plans?

Terraform evaluates HCL expressions when planning and applying changes. Many expressions are deterministic: the same inputs produce the same outputs. For example, `upper("dev")` always returns `DEV`, and `sha256("hello")` always produces the same hash string. Such expressions make plans predictable.

Some expressions depend on state outside the configuration: execution time, file contents on disk, data queried from an API, or the output of an external program. This data can change between two runs even when the HCL code has not changed. When those values are used in resource attributes, conditions, `count`, `for_each`, or outputs, those changes can cause `terraform plan` to show updates, resource replacements, or differing results.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, understanding this relationship is necessary for reading plans accurately, controlling drift, protecting state, and designing reviewable CI/CD pipelines. A different plan does not necessarily mean HCL configuration was recently edited; the cause may come from time, input files, or new data from external systems.

## How Does Plan Evaluate Expressions and Data?

When running `terraform plan`, Terraform reads the configuration, loads variables, inspects state, and normally refreshes resource information via providers. Terraform then builds the dependency graph and computes expected changes. Some values can be known immediately during this phase; values determined only after creating or updating resources may appear as `(known after apply)`.

We can distinguish three common input groups:

- **Deterministic expressions from known inputs:** results depend only on provided values and pure operations, such as `format`, `lower`, `merge`, `cidrsubnet`, or `sha256` with identical inputs.
- **Time-dependent or local environment functions:** results depend on evaluation time or file contents on the machine running Terraform, such as `timestamp`, `plantimestamp`, `file`, `filesha256`, and `fileset`.
- **Dynamic data from external systems:** results come from provider data sources or the `external` data source, such as querying the latest AMI, availability zones, or information from an API.

These groups differ in when they are evaluated and how they produce changes. HCL functions do not by themselves create a resource or a dependency edge in Terraform's graph. A data source is a configuration block read by a provider, and its read can be ordered by Terraform according to dependencies.

## Time-Dependent Functions

### timestamp(): Current Time Changing on Every Run

`timestamp()` returns the current UTC time in RFC 3339 format. This value changes over time, so it is unsuitable for assigning directly to a resource attribute intended to remain stable.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Name       = "application-logs"
    UpdatedAt  = timestamp()
  }
}
```

Because the current time cannot be held constant across runs, Terraform may mark the value as unknown during plan and produce an update when applied. The next plan has a different timestamp, so the `UpdatedAt` attribute keeps changing even though no business requirement changed. Consequently, the plan may always show a new diff, increasing API updates and creating noise during review.

`timestamp()` is better suited for temporary data or content generated in a single execution when changing over time is intentional. Do not use it to store a long-term resource creation timestamp in a managed attribute unless you want every run to produce a change.

### plantimestamp(): Time Stable Within a Single Plan

`plantimestamp()` returns the start time of the current Terraform operation. Unlike `timestamp()`, this value is determined during the plan phase and remains unchanged across the corresponding plan/apply pair. This is useful when multiple expressions need to share one timestamp within the same run.

```hcl
locals {
  plan_started_at = plantimestamp()
}

output "plan_started_at" {
  value = local.plan_started_at
}
```

However, a new plan has a new start time. If `plantimestamp()` is assigned to a persistently stored resource attribute, each new plan can still produce a different value and lead to a diff. Stability within one plan does not mean stability across multiple plans.

### Choosing the Right Way to Store Timestamps

| Need | Suitable Approach | Notes |
|---|---|---|
| Displaying the timestamp of the current run | `plantimestamp()` | Stable within a single plan, changes in the next plan |
| Generating temporary content needing current time | `timestamp()` | Value changes over time; avoid attaching directly to attributes that must stay stable |
| Storing a creation timestamp once in state | `time_static` resource from the Time provider | Value is stored in state and remains unchanged until the resource is replaced |
| Intentionally rotating on a schedule | `time_rotating` resource from the Time provider | When due, the value changes intentionally and can trigger dependent changes |

Example using `time_static` to record a timestamp alongside a resource:

```hcl
terraform {
  required_providers {
    time = {
      source  = "hashicorp/time"
      version = "~> 0.12"
    }
  }
}

resource "time_static" "created" {}

resource "aws_s3_bucket" "archive" {
  bucket = var.archive_bucket_name

  tags = {
    CreatedAt = time_static.created.rfc3339
  }
}
```

In this example, `time_static` is a resource with its own state. It records the time when created and does not automatically change on every plan. You must manage this resource's lifecycle like any other resource; if it is replaced or removed from state, the timestamp can be regenerated.

## Functions Producing Random or Unstable Values

`uuid()` generates a random UUID. Its result is not guaranteed to remain the same across runs, so if used directly in a resource attribute, it can cause unexpected value changes.

```hcl
resource "aws_s3_bucket" "example" {
  bucket = "logs-${uuid()}"
}
```

This creates an unpredictable name and is unsuitable for resources requiring stable identifiers. Terraform may treat this value as unknown during planning and then generate a different value on the next execution. If you need a random value stored and reused across runs, consider resources from the Random provider, such as `random_uuid` or `random_id`; resources store the result in state and only change under appropriate replacement conditions.

If you need an identifier reproducible from the same input data, use deterministic functions such as `uuidv5` with a stable namespace and name, or a hash function like `sha256`:

```hcl
locals {
  stable_key = substr(sha256("${var.environment}/${var.service_name}"), 0, 16)
}
```

The value above stays unchanged only while `environment` and `service_name` stay unchanged. If the inputs change, the result changes too. Therefore, choose inputs reflecting a stable business identifier rather than time-varying data unless you want the resource renamed or replaced.

## File-Reading Functions and Data on the Machine Running Terraform

Functions such as `file`, `templatefile`, `filesha256`, `filebase64`, `fileexists`, and `fileset` depend on the contents or existence of files on the system running Terraform. They are normally evaluated when Terraform processes the configuration during plan.

Example using `filesha256` to track initialization script contents:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  user_data = file("${path.module}/cloud-init.yaml")

  tags = {
    UserDataChecksum = filesha256("${path.module}/cloud-init.yaml")
  }
}
```

When the contents of `cloud-init.yaml` change, `file()` returns the new contents and `filesha256()` returns the new checksum. Terraform can detect the attribute change and plan to update or replace the resource depending on the provider's schema and behavior. This is useful when files are part of deployment inputs, but it also means the plan depends on the file version on the machine running Terraform.

`fileset` can produce a set of filenames from a directory. If the file list changes, a `for_each` expression using that set can add or remove resource addresses. This must be carefully controlled because changing files in a directory can change the number of resources:

```hcl
locals {
  policy_files = fileset("${path.module}/policies", "*.json")
}

resource "aws_iam_policy" "managed" {
  for_each = local.policy_files

  name   = trimsuffix(each.value, ".json")
  policy = file("${path.module}/policies/${each.value}")
}
```

If JSON files are added or removed in the `policies` directory, the `for_each` key set changes; Terraform will propose creating or destroying the corresponding resources. Therefore, review both file changes and the infrastructure plan.

File-reading functions do not create dependencies on other resources. For example, if a `local_file` resource creates a file during apply, `file()` cannot be used to read that newly created result in the same run as if it were a dependency edge. File-reading functions require the file to already exist when Terraform evaluates the configuration. For data generated by a resource, reference that resource's output attribute directly.

To keep plans reproducible, store input files in the same source repository, use stable paths like `path.module`, and ensure the pipeline runs on the right commit. Avoid letting configuration files be generated manually or silently modified on runners without review.

## Data Sources and Changing Data from Providers

A data source is a `data` block used to read information from a provider or external system. It differs from pure HCL functions: Terraform calls the provider to query data, and results can change when external systems change.

Example querying the latest AMI matching filters:

```hcl
data "aws_ami" "app" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.app.id
  instance_type = "t3.micro"
}
```

When a new AMI is published matching the filter, the next plan can read a different ID. Since AMI ID is typically an attribute that forces VM replacement, the plan may propose replacing `aws_instance.app`. Not a single line of HCL changed, yet external data changed and altered the plan outcome.

If reproducibility is needed, pin the AMI ID or use an approved version input instead of always querying the latest. If the goal is intentionally updating to new releases, keep the dynamic query but review plans thoroughly and test the application before applying.

### Are Data Sources Read During Plan or Apply?

Terraform normally reads a data source during the plan phase if its query arguments are known and there are no dependent changes requiring deferral. When data source inputs depend on unknown attributes or resources that must be applied first, Terraform may defer reading until the apply phase. In that case, the data source's attributes may also display as `(known after apply)` in the plan.

For example, a data source needing the ID of a new resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
```

If the VPC is being created in the same plan, its ID is unknown. Terraform can defer querying subnets until the VPC is created. The output may therefore be unknown in the plan and determined after apply. This is normal behavior when there is a valid dependency.

Some data sources reflect frequently changing state such as availability zones, IP addresses, software versions, or latest releases. Their results can differ between plan runs. Consider whether those changes should affect managed infrastructure or serve only as reference information.

## The external Data Source and External Programs

The `external` provider lets Terraform invoke an external program to read data and receive the result as JSON. This can be useful when no suitable provider exists, but results depend on the program, runtime environment, environment variables, and the data the program accesses.

General example:

```hcl
data "external" "build_metadata" {
  program = ["python", "${path.module}/scripts/build_metadata.py"]

  query = {
    environment = var.environment
  }
}

output "build_version" {
  value = data.external.build_metadata.result.version
}
```

The invoked program must read JSON from standard input and return valid JSON on standard output; values in the result must be strings per the external provider protocol. If the program returns the current time, reads a constantly changing file, or calls an unstable API, the data source output can differ between plans.

An external program should be read-only, deterministic given its inputs, and free of side effects. Do not use it to replace resource creation or update workflows, because Terraform cannot fully manage arbitrary side effects of external programs. If an official provider exists for the target system, prefer that provider's data sources for clearer schemas and behavior.

## Impact on Plan and State

Dynamic data can produce several types of changes:

- **Attribute updates:** a tag, template content, or configuration changes when a timestamp or input file changes.
- **Resource replacement:** an immutable attribute such as AMI ID changes because a data source found a different image.
- **Instance additions or removals:** a file set or `for_each` input key set changes.
- **Unknown values in plan:** inputs only available after apply or deferred data sources.
- **Unstable plans:** the same commit produces different plan results across runs because external data changed.

State stores the state Terraform manages, but it does not turn a dynamic data source into an immutable source. When plan refreshes resources and re-reads data sources, Terraform can receive new information. If new information differs from state or configuration, the plan reflects that difference. This may be drift from changes outside Terraform or the expected result of a dynamic query.

Do not automatically assume every diff is drift. Trace the data source: which expression produced the value, which file was read, which data source was called, and which provider attribute changed. Then determine whether the change is intended, requires pinning inputs, or requires updating the configuration.

## Strategies for Keeping Plans Predictable

To minimize unwanted changes, apply the following principles:

1. **Use pure expressions for stable identifiers.** If identical inputs must yield identical outputs, use deterministic functions like `sha256` or `uuidv5`; avoid `uuid()` for resource names meant to persist.
2. **Choose the right timestamp approach.** Use `plantimestamp()` for a single plan's timestamp; use stateful time resources if storing creation timestamps; only use `timestamp()` when time-varying values are intentional.
3. **Pin critical deployment data.** Choose approved AMI IDs, image versions, or artifacts when consistent inputs across environments are required.
4. **Manage input files in Git.** Keep templates, scripts, and policies in the source repository, review file diffs alongside plans, and run pipelines on the same commit.
5. **Keep data sources predictable.** Use explicit filters and avoid "latest" queries when automatic version changes are unwanted; if dynamic data is accepted, require review when results change.
6. **Keep external data sources read-only.** Pass explicit inputs, avoid relying on random environment variables or runner clocks, and ensure stable JSON outputs.
7. **Review plans before applying.** In CI/CD, create a plan file with `terraform plan -out=tfplan`, save the output for review, and apply the exact approved plan with `terraform apply tfplan`.

Example workflow using a plan file:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
# Review the plan and approve per team workflow
terraform apply tfplan
```

A plan file ensures the exact reviewed plan is applied, but it does not make dynamic input data stable across separate runs. Pipelines still need to ensure input files and related environments match the commit that produced the plan.

Do not use `lifecycle.ignore_changes` merely to hide diffs caused by timestamps, files, or unstable data sources. Doing so can ignore valid changes and prevent Terraform from detecting attributes that should be managed. Address the root cause at the data source or choose an appropriate storage mechanism.

## Investigating Unexpected Plan Changes

When a plan shows a diff even though HCL code has not changed, inspect in turn:

- **Time:** is `timestamp()` or `plantimestamp()` used in a persistently stored attribute? Is that value intended to change on every plan?
- **Random values:** is `uuid()` or an unstable data-generating function used directly in a resource attribute?
- **Local files:** did file contents, checksums, or file sets change on the runner? Did the pipeline check out the right commit?
- **Data sources:** did a query return a new ID or version? Did an API change data between two reads?
- **External programs:** does the program depend on time, environment variables, working directory, or external services?
- **Refresh and drift:** was the actual resource modified outside Terraform? Did the provider return a new attribute or different normalization?
- **Unknown dependencies:** was a data source deferred until apply due to unknown inputs? Are `for_each` keys and `count` values known ahead of time?

`terraform console` can help test expressions against current inputs. `terraform plan` shows changes Terraform expects, while `terraform providers` inspects providers used in the configuration. In CI, you can run plan twice on the same commit with locked inputs; if results differ, inspect dynamic data sources and the runtime environment rather than automatically accepting the diff.

## Conclusion

Time-dependent functions such as `timestamp()` and `plantimestamp()`, file-reading functions such as `file()` or `filesha256()`, and data sources querying external systems can all cause plans to change even when HCL code stays unchanged. The reason is that expression inputs vary with time, the filesystem, or APIs. To keep results under control, distinguish temporary values from persistently stored ones, pin critical deployment data, manage input files in Git, keep external data sources read-only, and review plans before applying. Understanding where each value originates helps teams reduce unwanted diffs and deploy infrastructure more consistently.
