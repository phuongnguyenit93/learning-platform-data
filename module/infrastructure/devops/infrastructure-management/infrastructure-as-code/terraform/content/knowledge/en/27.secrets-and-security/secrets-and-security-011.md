# Managing Ephemeral Data Based on Terraform and Provider Support

## 1. What Is Ephemeral Data in Terraform?

In a deployment workflow, Terraform sometimes needs sensitive values briefly: a token to access an API, an initial database password, dynamic credentials from a secret manager, or session-issued connection details. These values are needed during plan/apply but should not persist long-term in state or saved plans unnecessarily.

Terraform provides mechanisms to avoid persisting temporary values, including ephemeral values, ephemeral resources, and write-only arguments. These features have Terraform version requirements and require corresponding provider support. You cannot simply add `sensitive = true` or rename a variable `temporary_password` and assume data will not be stored.

When designing, answer three questions:

- Does the value need to be masked in output, or kept out of state/plans?
- Which Terraform CLI version supports the required mechanism?
- Does the specific provider/resource support ephemeral resources or write-only arguments?

## 2. Distinguishing `sensitive` and `ephemeral`

These two attributes solve different problems:

| Mechanism | Purpose | Persisted in State/Plans? |
| --- | --- | --- |
| `sensitive = true` | Mask values in certain CLI outputs and Terraform interfaces | May still be persisted |
| `ephemeral = true` on eligible input variables/outputs | Mark values not to be written into state or saved plans | Ephemeral values are not persisted in state/plans |
| Ephemeral resource | Fetch or generate temporary data through a provider | Resulting values are not stored like regular resource state |
| Write-only resource argument | Send a value to a provider/resource without reading it back or storing it in state/plans | Provider/Terraform does not store that argument's value |

`Sensitive` primarily controls display. `Ephemeral` controls persistence in state and plans within Terraform-permitted contexts. A value may need both: avoiding display and avoiding persistence.

For example, a password variable with `sensitive = true` can still be written to state if passed into a regular resource attribute. Adding `ephemeral = true` does not make every usage valid; ephemeral values can only be used in ephemeral contexts supported by Terraform.

## 3. Version Milestones to Know

Temporary-value features were introduced across specific Terraform releases:

| Feature | Minimum Terraform Version | Additional Requirements |
| --- | --- | --- |
| Ephemeral input variables, ephemeral outputs, and ephemeral resources | Terraform 1.10.0 | Configuration must use values in valid ephemeral contexts; provider must define the ephemeral resource if used |
| Write-only resource arguments | Terraform 1.11.0 | Provider/resource must declare the write-only argument and document how updates work |

These are minimum Terraform CLI requirements, not a guarantee that every provider or resource supports the feature. Providers add support in their own releases, so inspect the schema and documentation for the exact provider version locked by your root module.

If a module uses `ephemeral` or write-only arguments, `required_version` and provider version constraints must reflect the minimum versions accurately. CI must run a compatible toolchain, not just the author's local machine.

## 4. Ephemeral Input Variables

Starting in Terraform 1.10.0, an input variable can be declared `ephemeral = true` so Terraform does not write its value into state or saved plans:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"
}

variable "vault_token" {
  description = "Short-lived token used to authenticate with Vault"
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "vault_address" {
  description = "Vault address for the current environment"
  type        = string
}
```

Token values should be supplied from a secret manager or the runner's workload identity. Do not set a default containing a token and do not commit tfvars files with secrets.

Ephemeral input variables fit cases where Terraform only needs a value in a non-persistent context, such as configuring a provider or passing to an ephemeral resource. If used in a regular state-persisted resource attribute, Terraform rejects it because ephemeral values are prohibited from entering long-term storage locations.

## 5. Using Ephemeral Variables in Provider Configuration

One supported context for ephemeral values is provider configuration. General example:

```hcl
variable "service_token" {
  type        = string
  sensitive   = true
  ephemeral   = true
  description = "Short-lived credential supplied by CI"
}

provider "example" {
  endpoint = var.service_endpoint
  token    = var.service_token
}
```

`example` is an illustrative provider; `endpoint` and `token` must match the actual schema of the provider in use. The provider must accept credentials without writing values to state or separate logs.

Using an ephemeral variable does not create short-lived credentials by itself. The CI system or workload identity must supply a token with a bounded lifetime, least privilege, and revocation mechanism. Terraform merely consumes the value to configure the provider for that run.

## 6. Ephemeral Resources

An ephemeral resource is a distinct block type declared with the `ephemeral` keyword instead of `resource` or `data`. It lets a provider fetch or generate temporary data for use during a Terraform run without saving the result as regular resource state.

Illustrative example with an ephemeral password generator:

```hcl
ephemeral "random_password" "database" {
  length  = 32
  special = true
}
```

The `random` provider must be at a version supporting the `random_password` ephemeral resource; not every provider version includes this schema. Check the Registry and lock file before using this example in a project.

The value can be referenced in contexts that accept ephemeral values, such as a resource's write-only argument. Ephemeral results must not be placed into regular outputs or resource attributes that persist values in state.

Ephemeral resources can retrieve dynamic credentials from external systems or generate short-lived data. Issuance, renewal, and revocation depend on the provider. Never assume every ephemeral resource automatically revokes secrets at the source system; check provider documentation for lease, TTL, renew, and revoke behavior.

## 7. Write-Only Resource Arguments

Write-only arguments let Terraform send a value to a resource/provider without saving that value into state or saved plans. Terraform supports this starting in 1.11.0, provided the provider declares the corresponding argument.

General structural example:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
  ephemeral = true
}

variable "database_password_revision" {
  description = "Increment when the write-only password must be updated"
  type        = number
}

resource "example_database" "main" {
  username = var.database_username

  # These attributes exist only if supported by the provider/resource.
  password_wo         = var.database_password
  password_wo_version = var.database_password_revision
}
```

`example_database`, `password_wo`, and `password_wo_version` are illustrative names for a provider schema offering a write-only password and version trigger field. They are not universal attributes automatically added by Terraform to every resource. Use the exact argument names, data types, and semantics documented by the actual provider.

Because Terraform does not store the prior write-only argument value, it cannot diff two passwords to detect changes automatically. Some providers expose a dedicated version/revision field users increment when sending a new value. Exact trigger mechanics depend on the resource schema.

## 8. Combining Ephemeral Resources with Write-Only Arguments

A common pattern generates or fetches a temporary secret and passes it straight into a write-only argument:

```hcl
ephemeral "random_password" "database" {
  length  = 32
  special = true
}

resource "example_database" "main" {
  username            = var.database_username
  password_wo         = ephemeral.random_password.database.result
  password_wo_version = var.password_revision
}
```

This example works only when:

- Terraform CLI meets the version requirements for ephemeral resources and write-only arguments.
- The `random` provider implements the `random_password` ephemeral resource.
- The database provider implements the corresponding write-only argument.
- Ephemeral values flow solely into supported contexts.
- Revision update procedures align with how the provider handles passwords.

The password value is not written as a standard state attribute. However, the database itself still stores or processes credentials according to the target service's internal mechanisms. Terraform cannot control where the target system stores a secret after receiving it.

## 9. Contexts Where Ephemeral Values Are Permitted

Terraform restricts where ephemeral values can appear to prevent accidental persistence. Commonly supported contexts include:

- Provider configurations.
- Inputs to ephemeral resources.
- Write-only resource arguments.
- Appropriate connection/provisioner contexts.
- Child module ephemeral outputs.
- Other expressions/values that remain ephemeral and are consumed in valid contexts.

Example passing an ephemeral value into a connection context:

```hcl
variable "ssh_private_key" {
  type      = string
  sensitive = true
  ephemeral = true
}

resource "example_instance" "app" {
  # Regular resource arguments do not accept ephemeral secrets.
  image_id = var.image_id

  connection {
    type        = "ssh"
    user        = "deploy"
    private_key = var.ssh_private_key
    host        = self.public_ip
  }
}
```

This example illustrates connection syntax where a resource/provider supports provisioner connections. Not every resource supports provisioner or connection blocks.

Never put ephemeral values into `tags`, resource names, root module outputs, or standard attributes just for convenience. If Terraform must persist a value to plan future runs, that value is unsuitable as ephemeral.

## 10. Ephemeral Outputs in Child Modules

A child module can export an ephemeral value to its parent module using an output marked `ephemeral = true`:

```hcl
output "generated_token" {
  description = "Temporary token for the parent module to use in an ephemeral context"
  value       = ephemeral.example_token.session.value
  sensitive   = true
  ephemeral   = true
}
```

Ephemeral outputs are not recorded in state like regular outputs. A root module cannot export an ephemeral value as a persistent output for users to read after apply; values are only forwarded within Terraform-permitted contexts.

If a child module needs to return non-sensitive IDs or metadata, use a standard output. Mark outputs `ephemeral` only for data that genuinely has a temporary lifecycle and must avoid state/plan persistence.

## 11. Ephemeral Values Do Not Replace Secret Managers

Ephemeral features prevent persistence in state and saved plans, yet are not a secrets management system. They do not provide:

- Encrypted, access-controlled secret storage.
- Centralized rotation, revocation, and audit workflows.
- Lease/TTL management at the secret-issuing system.
- Workload authentication or CI identity binding.
- Controls over whether providers, runners, or target apps write logs.

A sound architecture typically lets CI/workload identities authenticate to a secret manager, receive short-lived credentials, feed them into Terraform as ephemeral inputs, or let the provider fetch them directly. If an application can retrieve secrets at runtime, it is usually better to grant the application a workload identity instead of having Terraform read and forward passwords.

## 12. Ephemeral Data Can Still Appear Elsewhere

Never equate "not persisted in state/plans" with "impossible to leak." During execution, values can exist in process memory, environment variables, requests sent to providers/APIs, or target systems.

Locations that still need protection:

- CI environment and runner processes.
- Shell history, command lines, and debug traces.
- Provider diagnostics, HTTP requests/responses, and crash logs.
- Secret manager audit logs and cloud audit logs.
- Provisioner outputs or applications receiving credentials.
- Target service logs and monitoring systems.

Ephemeral does not erase traces recorded by external systems. Therefore, continue restricting permissions, disabling shell tracing around secrets, avoiding printing environment variables, and using short-TTL credentials.

## 13. Saved Plans and Split Plan/Apply Workflows

Ephemeral values are not stored in saved plans. When using saved plans, ensure temporary values remain available at the execution stage that needs them, through the same approved secret manager or workload identity.

Example flow:

```text
CI plan job
  -> obtain workload identity
  -> fetch ephemeral credential
  -> terraform plan -out=tfplan
  -> store plan in protected artifact store

CI apply job
  -> environment approval
  -> obtain new workload identity
  -> fetch valid credential for apply
  -> terraform apply tfplan
```

Never transfer secrets by attaching them to plan artifacts. If plan and apply run on separate runners, configure both jobs to fetch values from trusted sources with appropriate permissions. Some ephemeral resources may be re-evaluated at apply time; check provider semantics to see whether values can change between runs.

Plan artifacts can still contain many other sensitive values besides ephemeral values. Protect saved plans as sensitive data, even though ephemeral features aim to keep those specific values out of the plan.

## 14. Provider Support Is Mandatory

Terraform CLI understands ephemeral syntax, while providers determine which resources/arguments support it. Before designing, verify:

1. Provider source address and version in use.
2. Whether the resource is exposed as an `ephemeral` block.
3. Which write-only arguments exist on regular resources and their exact names.
4. Whether the argument requires a version/revision field to detect updates.
5. Whether the provider documents leases, TTLs, renewals, revocations, or cleanup.
6. Whether values appear in diagnostics, logs, or responses outside Terraform.
7. Whether the features work with the Terraform CLI version in `required_version`.

You cannot convert a regular resource to ephemeral simply by changing the `resource` keyword to `ephemeral`. The provider must register the ephemeral resource type and implement its behavior.

Likewise, you cannot invent a `_wo` suffix on an arbitrary argument to make it write-only. Names and semantics are defined by the provider.

## 15. When Providers Do Not Yet Support Ephemeral or Write-Only

If a provider/resource lacks the required support, do not pretend `sensitive = true` gives equivalent protection. Consider:

- Letting applications or workloads fetch secrets from a secret manager at runtime.
- Using workload identities instead of long-lived passwords.
- Upgrading to provider/resource versions with official support after testing.
- Designing deployment flows that avoid Terraform reading secret values.
- Restricting state/backend scope and who can read state.
- Rotating secrets after use if supported by the system and warranted by risk.

If you must use a regular attribute that writes the value to state, explicitly document the risk, restrict state permissions, encrypt the backend, protect backups/plans, and enforce a rotation policy. Never claim data is "ephemeral" if it is still persisted.

## 16. Testing State and Plans After Design

Do not rely solely on reading HCL to conclude a secret is not stored. Verify in a test environment with actual Terraform/provider versions:

- Build test fixtures using dummy credentials—never production secrets.
- Run plan and apply in a sandbox with isolated state.
- Inspect display output and saved plans under security controls.
- Inspect state using access-restricted tools; avoid printing sensitive contents to logs.
- Confirm write-only arguments do not appear as stored values in state/plans.
- Check provider, CI, and target system logs for other leak paths.
- Test behavior when plan and apply run on two separate runners.
- Confirm secrets expire or revoke per TTL/lease when applicable.

Inspecting state/plans can also create sensitive copies. Use dummy secrets, extract only what is needed, and never push full state or plan JSON to public artifacts.

## 17. Rotation and Updating Write-Only Values

Because write-only values are not stored for Terraform to compare, a provider may require a separate revision/version input to know when to resend a secret. Example:

```hcl
variable "password_revision" {
  description = "Increment this number when a new password must be sent"
  type        = number
}

resource "example_database" "main" {
  password_wo         = var.database_password
  password_wo_version = var.password_revision
}
```

Argument names are illustrative and provider-dependent. For real resources, read the documentation to see how the provider compares revisions and whether incrementing the version triggers a resource update.

A rotation workflow should include:

1. Secret manager issues a new value.
2. Pipeline fetches the value using a short-lived identity.
3. Revision/version is incremented per provider mechanics.
4. Plan is reviewed to confirm the expected resource update.
5. Apply sends the new value via the write-only argument.
6. Application is verified to work with the new credential.
7. Old credential is revoked after cutover completes.

Do not assume rotation succeeded merely because Terraform does not store the value. Verify the application and target system after the change.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `sensitive = true` | Secrets can still reside in state/plans | Use ephemeral/write-only when supported by Terraform and provider |
| Using an ephemeral variable in a regular attribute | Terraform rejects it because the value would be stored | Switch to provider config, ephemeral resource, or supported write-only argument |
| Changing `resource` to `ephemeral` without provider support | Invalid configuration | Verify provider schema and version |
| Inventing `_wo` argument names | Provider does not recognize that schema | Use exact documented write-only arguments |
| Assuming ephemeral auto-rotates/revokes secrets | Credentials may stay valid at the source system | Check lease/TTL and design separate rotation/revocation |
| Exporting an ephemeral value as a persistent output | Invalid context and rejected by Terraform | Pass via ephemeral output or valid ephemeral contexts |
| Splitting plan/apply runners without re-supplying secrets | Apply lacks required values | Re-fetch values from secret manager/workload identity in the apply job |
| Not checking provider version | CLI supports it, but resource/argument lacks support | Pin and test a supporting provider version |
| Assuming ephemeral eliminates all logs | Secrets can still appear in runner/provider/API logs | Protect the entire path and never print values |

## 19. Checklist Before Using Ephemeral Data

- [ ] Distinguished display masking from keeping data out of state/plans.
- [ ] Terraform CLI meets minimum versions: 1.10 for ephemeral, 1.11 for write-only arguments.
- [ ] Provider version supports the exact ephemeral resource/write-only argument needed.
- [ ] `required_version` and `required_providers` accurately reflect requirements.
- [ ] Ephemeral values are used only in Terraform-permitted contexts.
- [ ] Ephemeral values are never passed into persistent resource attributes.
- [ ] No hardcoded secrets or secrets in committed tfvars.
- [ ] Credentials supplied from a secret manager or workload identity.
- [ ] Both plan and apply runners receive required values via secure channels.
- [ ] State, saved plans, backups, logs, and artifacts remain protected.
- [ ] Provider lease/TTL/revoke behavior and write-only revisions clearly understood.
- [ ] Tested with dummy secrets in a sandbox.
- [ ] Inspected state, plans, provider logs, and CI logs without exposing sensitive data.
- [ ] Rotation, revocation, and post-update application verification procedures exist.

## 20. Conclusion

Terraform supports managing temporary data through ephemeral input variables, ephemeral outputs, and ephemeral resources starting in version 1.10.0, and write-only resource arguments starting in version 1.11.0. These features prevent writing certain sensitive values into state or saved plans, but work only in valid contexts with corresponding provider/resource support.

`Sensitive` only masks display; `ephemeral` restricts persistence; write-only arguments send values without storing them back in state/plans. Verify Terraform and provider versions, design short-lived credential issuance, protect runners/logs/artifacts, and confirm behavior in sandbox tests. When providers lack support, choose a runtime secret architecture or explicitly document state storage risks instead of assuming data is protected. Proper ephemeral data management aligns Terraform semantics, provider schemas, and secret lifecycles on the target system.
