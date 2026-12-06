# Listing and inspecting objects with terraform state list and state show

Terraform stores information about managed objects in state. When you need to know which resources the current configuration is tracking or want to inspect attributes recorded by the provider, two commonly used commands are `terraform state list` and `terraform state show`. The first command lists the addresses of objects in state; the second displays the details of a single resource instance by that address.

These two commands are useful when reviewing infrastructure, locating a resource to inspect, verifying which objects a module manages, and preparing controlled state operations. They read existing state data; they do not automatically query to refresh infrastructure and do not replace `terraform plan` when detecting drift.

## 1. What does Terraform state store?

State is the data Terraform uses to map configuration addresses to real-world objects on the target platform. It stores resource identification information, attributes returned by the provider, and metadata required for Terraform to continue managing objects in subsequent plan/apply runs.

For example, a configuration has a resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

After the resource is created and recorded in state, Terraform can store the address `aws_instance.web`, the AWS-assigned ID, machine type, IP addresses, and attributes read by the provider. `terraform state list` tells you which addresses are in state; `terraform state show` lets you view the stored values of an instance.

State is not a complete copy of the entire cloud account. It tracks objects within the configuration's management scope and stores attributes provided by the provider. Resources, data sources, module instances, and workspaces are distinguished by their respective addresses and state contexts.

## 2. Checking the right backend and workspace before reading

State commands operate on the state of the current configuration: the working directory, initialized backend, and currently selected workspace. Before inspecting, make sure you are in the right root module and environment.

```bash
terraform init
terraform workspace show
terraform workspace list
```

`terraform init` prepares the backend and providers for the configuration directory. `terraform workspace show` displays the current workspace; `terraform workspace list` lists the workspaces supported by the backend. If the project uses a remote backend, access permissions and backend configuration determine which state is read.

A valid resource address in the development workspace may not exist in the production workspace. Therefore, if `state list` does not show an expected resource, check the workspace, backend, working directory, and access permissions before concluding the resource was deleted.

Workspaces allow one configuration to use multiple separate states in the same backend. Switching workspaces should not be viewed as a resource-moving operation; each workspace has its own state and can point to a different set of resources.

## 3. Listing objects with `terraform state list`

Basic command:

```bash
terraform state list
```

The command returns the list of resource instance addresses recorded in the current state. Results typically include managed resources and data sources, with the `data.` prefix for data sources.

Example output:

```text
aws_instance.web
aws_security_group.web
aws_vpc.main
data.aws_ami.ubuntu
module.database.aws_db_instance.primary
module.network.aws_subnet.private[0]
```

This is an illustrative example. Actual addresses depend on resource names, modules, `count`, `for_each`, and the project's configuration structure.

`state list` only lists addresses. It does not display detailed attributes such as CIDR, ID, tags, or endpoints. Once you have identified the address to inspect, use `terraform state show`.

## 4. Filtering the list by address

You can pass an address or address prefix to narrow down the results:

```bash
terraform state list 'aws_instance.web'
terraform state list 'module.network'
terraform state list 'module.application["production"]'
```

The first example finds instances belonging to the resource `aws_instance.web`; the second restricts to the `network` module; the third restricts to the module instance with key `production`. When filtering by module, results may include resources in corresponding child modules.

For resources using `count` or `for_each`, results show addresses per instance:

```text
aws_instance.worker[0]
aws_instance.worker[1]
aws_instance.service["api"]
aws_instance.service["batch"]
```

If a resource has multiple instances, use the full address when you need to inspect a specific instance. An address without an index or key may refer only to the root resource configuration address without identifying a particular instance.

## 5. Filtering by ID with the `-id` option

When you know the provider-assigned ID but do not know the Terraform address, you can use `-id` to find resources with a matching ID:

```bash
terraform state list -id=i-0123456789abcdef0
```

This command is useful when you have an ID from the console or operational logs and need to find the resource address in state. The ID must match the value stored by the provider for the object. Not all resource types use the `id` field the same way, so results depend on the schema and how the provider represents the object.

If there are no results, the object may not belong to the current state, may reside in another workspace, the ID may be mistyped, or the resource type may not have an ID matching this filter. Do not use a lack of results in one state to conclude the resource does not exist on the platform.

## 6. Understanding resource addresses in the output

A Terraform address identifies the location of an object in configuration. Common forms include:

| Address form | Meaning |
|---|---|
| `aws_vpc.main` | Resource not using `count` or `for_each` |
| `aws_instance.web[0]` | First instance of a resource using `count` |
| `aws_instance.web["api"]` | Instance with key `api` of a resource using `for_each` |
| `module.network.aws_vpc.main` | Resource inside the `network` module |
| `module.network.aws_subnet.private[0]` | Subnet instance with index 0 inside the `network` module |
| `module.application["production"].aws_instance.web` | Resource inside the module instance with key `production` |
| `data.aws_ami.ubuntu` | Data source named `ubuntu` |

Addresses of resources inside nested modules can be longer, such as `module.platform.module.network.aws_vpc.main`. Each `module.<name>` segment represents one level in the module tree; an index or key immediately after the module name indicates the instance when the module uses `count` or `for_each`.

When copying an address from `state list` output to use in another command, keep brackets, indices, and keys intact. Missing part of an address can cause the command not to find the right instance.

## 7. Viewing details with `terraform state show`

Once you have the address, run:

```bash
terraform state show aws_instance.web
```

The command displays the attributes stored in state for that resource instance. Abridged example output:

```text
# aws_instance.web:
resource "aws_instance" "web" {
    ami                         = "ami-0123456789abcdef0"
    arn                         = "arn:aws:ec2:ap-southeast-1:123456789012:instance/i-0123456789abcdef0"
    id                          = "i-0123456789abcdef0"
    instance_type               = "t3.micro"
    private_ip                  = "10.20.1.15"
    public_ip                   = "198.51.100.20"
    subnet_id                   = "subnet-0123456789abcdef0"
    vpc_security_group_ids      = ["sg-0123456789abcdef0"]
}
```

The values are illustrative examples only, not data from a real environment. Actual output depends on the resource type, provider version, and the attributes stored in state.

`state show` displays the recorded state, including configured and computed attributes stored by the provider. It does not display the entire configurable schema of the resource, nor is it a rendering of the HCL file.

## 8. Viewing an instance using count or for_each

For resources with multiple instances, specify the exact index or key:

```bash
terraform state show 'aws_instance.worker[0]'
terraform state show 'aws_instance.service["api"]'
```

For resources inside modules:

```bash
terraform state show 'module.network.aws_vpc.main'
terraform state show 'module.application["production"].aws_instance.web'
```

Using single quotes around the address helps the shell preserve square brackets and key double quotes. This works well in Bash, PowerShell, and many other shells when addresses contain special characters.

If you only pass the root resource address when the resource has multiple instances, Terraform may ask you to specify a particular instance. Run `terraform state list` first to copy the exact full address.

## 9. Viewing data sources in state

Data sources can also appear in state and are listed with the `data.` prefix:

```bash
terraform state list 'data.aws_ami.ubuntu'
terraform state show 'data.aws_ami.ubuntu'
```

For example, a data source querying an AMI may store the ID, image name, owner, architecture, and metadata returned by the provider. These attributes can be referenced by other resources, such as `data.aws_ami.ubuntu.id` passed into the `ami` argument of an EC2 instance.

A data source is a query result, not a resource whose lifecycle Terraform creates and manages. When queried data needs refreshing, Terraform re-evaluates the data source during plan/apply based on dependencies and when query arguments become known. `state show` only displays the stored result; it does not re-run the query.

## 10. Distinguishing `terraform state show` from `terraform show`

The two commands have similar names but different scopes:

| Command | Content |
|---|---|
| `terraform state show ADDRESS` | View details of a single resource instance in state |
| `terraform state list` | List addresses of objects in state |
| `terraform show` | Display the entire current state or saved plan contents in a readable format |
| `terraform show -json` | Output state or saved plan in JSON structure for other tools to process |

`terraform state show` is suitable when an operator needs to inspect a single instance. `terraform show` is suitable when needing an overall view of state or reading a plan artifact. If automated processing is needed, do not parse the human-readable text of `state show`; use the supported JSON interface and protect the output data as sensitive data.

## 11. State show does not detect drift

`terraform state show` reads data currently present in state. The command does not call the provider to refresh attributes from the API. Thus, if someone changed a security group in the console after the last apply, `state show` may still display the old stored value.

To check differences between state, configuration, and actual infrastructure, run:

```bash
terraform plan
```

A regular plan refreshes resources that the provider can read and compares them with the configuration. If drift exists, plan can report that objects changed outside Terraform and propose corresponding actions. `state show` is useful for seeing what data Terraform has stored; `plan` is useful for assessing the current status and proposed actions.

Do not use `terraform state show` as proof that the actual infrastructure currently has the exact displayed values. Cross-check with plan or platform observability tools when current status needs verification.

## 12. Protecting sensitive information when viewing state

State may contain sensitive data such as passwords, tokens, connection strings, internal addresses, or metadata that should not be public. Depending on the resource, provider, and Terraform version, detailed output may contain values that must be protected. Therefore, treat `terraform state show` output as sensitive operational data.

Safe practices:

- Run commands only in terminals and environments with appropriate access permissions.
- Do not paste raw state output into tickets, public chats, or CI/CD logs.
- Do not save outputs to shared files without restricting read permissions and retention time.
- Protect remote backends with least privilege, encryption, and audit logs.
- Do not commit state files to Git or source code repositories.
- Use `sensitive` variables/outputs to limit display in supported Terraform interfaces, but do not treat this as state encryption.

If you need to share results for review, excerpt only non-sensitive attributes or redact values before sending. There is no need to share the entire state to explain an issue with a resource address.

## 13. Options and usage notes

`terraform state list` supports filtering by address and ID. `terraform state show` accepts a single resource instance address. These commands may require backend authentication or read permissions from the remote storage system.

Examples of common usage:

```bash
# List all addresses
terraform state list

# List only resources in a module
terraform state list 'module.network'

# Find a resource by ID
terraform state list -id=i-0123456789abcdef0

# Inspect a resource instance
terraform state show 'aws_instance.web'

# Inspect an instance managed with for_each
terraform state show 'aws_instance.service["api"]'
```

The commands above are only for reading state. There is no need to add `-lock=false` to inspect data; disabling locking without understanding the impact can increase risk when another process is concurrently writing state. If the backend reports a lock or permission error, check running processes and access permissions rather than trying to bypass protections.

## 14. Common errors and solutions

| Situation | Common cause | Solution |
|---|---|---|
| `No state file was found` or no state | Not yet applied/imported, wrong directory, or backend not initialized | Check root module, run `terraform init`, and verify backend/workspace |
| Address not found in state | Wrong address, instance does not exist, or in another workspace | Run `terraform state list`, copy the exact address, and check workspace |
| Resource has multiple instances and state show cannot identify one | Missing `count` index or `for_each` key | Use the full address such as `[0]` or `["api"]` |
| No results when filtering with `-id` | Wrong ID, resource is in another state, or provider stores the identifier differently | Check ID and address using the full list; verify backend/workspace |
| Backend denies reading state | Missing permissions, wrong backend config, or remote storage unreachable | Check identity, read permissions, and environment backend config |
| Output contains sensitive data | State contains secret or internal attributes | Do not share output verbatim; restrict terminal and log access |
| State show does not match console | State has not been refreshed since an out-of-band change | Run `terraform plan` to refresh and detect drift |

Do not directly edit the state file to alter `state show` results. If an address or metadata needs adjustment, clarify the exact goal and follow a state operation workflow with review, backup, and before/after verification.

## 15. Safe resource inspection workflow

When you need to find and inspect an object, follow this sequence:

1. Navigate to the correct root module directory and verify the backend is initialized.
2. Check the workspace using `terraform workspace show`.
3. Run `terraform state list` to view managed addresses.
4. If the address is unknown, filter by module, resource address, or ID.
5. Copy the exact address, including module path, index, or key if present.
6. Run `terraform state show ADDRESS` to inspect stored attributes.
7. Protect the output because state may contain sensitive data.
8. If the goal is to verify drift or current infrastructure status, generate a `terraform plan` and review the results.

`terraform state list` helps answer "Which addresses is Terraform tracking?", while `terraform state show` helps answer "What attributes is state storing for this instance?". When properly combined with workspace, backend, and `terraform plan`, operators can investigate state accurately, identify discrepancies, and prepare controlled infrastructure changes.
