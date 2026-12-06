# Limitations of Masking Sensitive Values in the UI

In Infrastructure as Code (IaC), configurations often require data such as database passwords, API tokens, private keys, or service credentials. IaC tools can mask these values in certain screens or output lines to prevent viewers from accidentally seeing them. However, UI masking is only a display-layer safeguard. It does not encrypt data on its own, does not prevent anyone with state read access from retrieving the value, and does not guarantee secrets will not appear in logs, plan files, or artifacts.

In Terraform, the `sensitive = true` attribute marks a value as sensitive so Terraform restricts displaying that value in certain CLI outputs. State, saved plans, and structured data export interfaces can still contain the raw value. Therefore, secrets must be protected across their entire lifecycle: during input injection, while processed by the tool, when stored in state or plans, when logged, when passed between jobs, and upon expiration.

## 1. What Does `sensitive` Actually Do?

Terraform allows marking an input variable as sensitive:

```hcl
variable "database_password" {
  description = "Database administrative password"
  type        = string
  sensitive   = true
  nullable    = false
}
```

When the variable is used in configuration, Terraform can mask the value in standard plan/apply messages. Instead of printing the password, the UI typically displays an indicator such as `(sensitive value)`.

The `sensitive` attribute is metadata about how Terraform displays and handles the value. It is not an encryption mechanism. It also does not create a secret store, does not control who can read state, and does not prevent providers from sending the value to APIs needed to perform operations.

For example, a resource can receive a password from a variable:

```hcl
resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = "db.t3.small"
  username          = "app_admin"
  password          = var.database_password
  skip_final_snapshot = false
}
```

This snippet illustrates passing a sensitive variable into a resource attribute; an actual deployment configuration also requires networking, storage, encryption, backup attributes, and provider requirements. Terraform can mask the password in plan output, yet the provider still needs the value to send the request to the service.

## 2. Masking in the CLI Does Not Mean the Value Is Gone

In standard CLI output, Terraform tries to hide values marked sensitive. This reduces the chance of someone viewing a terminal or simple log seeing the secret. However, several export mechanisms can reveal the raw value.

Exercise particular caution with:

- `terraform output -raw <name>`: prints the output value directly, even when the output is marked sensitive.
- `terraform output -json`: exports outputs as JSON and can display sensitive values in plaintext.
- `terraform show -json <plan-file>`: represents a plan in JSON; sensitive data may be present inside the value structure alongside metadata marking it sensitive.
- `terraform state pull`: outputs the state contents to stdout; state may contain secrets.

These commands are useful for integration and troubleshooting, but should only be run in authorized environments where stdout is not collected into public logs or stored in broadly accessible locations. Do not add them to pipelines merely for convenient debugging without assessing the printed data.

Marking outputs should also be done explicitly if an output could contain a secret:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

This example shows how to declare a sensitive output; good designs generally avoid exposing passwords via outputs when consuming components can fetch secrets directly from a secret manager. Marking an output does not remove the value from state.

## 3. State Can Store Sensitive Values

Terraform state maps resources in configuration to real resources and stores attributes that providers need to manage the lifecycle. Depending on the resource and provider, state may contain:

- Passwords or tokens passed into resources.
- Values returned by APIs or connection attributes.
- Root module outputs, including outputs marked `sensitive`.
- Identifiers, network details, and internal configurations useful to an attacker.

Thus, the terminal showing `(sensitive value)` does not mean state only stores a mask. Anyone with state read access can retrieve the original data. Similarly, an older state backup can still hold secrets that have already been rotated or revoked.

Required safeguards:

1. Use an appropriate remote backend for the team, with encryption in transit and at rest.
2. Restrict state read/write permissions by environment and role.
3. Protect state versions, backups, and downloaded copies alike.
4. Never commit `terraform.tfstate`, `terraform.tfstate.backup`, or state dumps to Git.
5. Enable audit logs and monitor state read, download, write, and delete operations.
6. Treat state as sensitive data even if the configuration contains no obvious passwords.

Backend encryption protects stored data at rest, but users or workloads with state read permissions can still obtain the contents once decrypted by the backend. Encryption and access control must be used together.

## 4. Saved Plans Can Also Contain Secrets

When saving a plan to a file, Terraform records the information needed to apply that plan. The plan file can contain sensitive values or detailed infrastructure data, even when terminal output masks those values.

```bash
terraform plan -out=change.tfplan
```

Do not treat `change.tfplan` as a harmless report. Protect it similarly to state:

- Store it in a private artifact store with encryption and restricted download permissions.
- Tie the artifact to a specific commit, run ID, environment, and review.
- Do not attach binary plans to public pull requests or chat.
- Set appropriate retention periods and delete when no longer needed.
- Do not route plans through places that log contents or expose them to unauthorized users.

If a pipeline separates plan and apply jobs, the apply job must download the exact reviewed artifact and verify its provenance. Never silently regenerate a plan and substitute it for an approved artifact. When a plan becomes invalid, generate a new plan and re-review it.

## 5. Debug Logs and Error Messages Can Leak Secrets

Sensitive values can appear outside plans and state. Common leak sources include:

| Source | Why It Is Risky | Control Measure |
|---|---|---|
| Terraform debug log (`TF_LOG`) | Detailed logs can record requests, responses, or processed values | Enable only when needed, restrict access and retention, filter before sharing |
| Provider logs | Providers may log attributes or API payloads | Inspect logging behavior, avoid long-term debugging in production |
| Crash logs and error reports | May contain contextual data or sensitive structures | Store privately, inspect before sending to support |
| Shell history | Values passed directly in commands can be saved | Never put literal secrets on the command line |
| Process arguments | Arguments can be observed by other processes or users on the host | Use secure secret injection instead of CLI flags |
| CI/CD console output | Scripts may echo variables or print errors containing secrets | Avoid unnecessary tracing, use masking mechanisms and review logs |
| Artifacts and caches | Temporary files may retain state, plans, or rendered configs | Classify, restrict access, and clean up per lifecycle |

Masking a value in one log line does not guarantee every representation is masked. If a secret has a prefix/suffix appended, is encoded, split, Base64-transformed, or appears in an error message in a different format, log filters may fail to recognize it.

Do not use `TF_LOG=TRACE` or verbose debug logging as a permanent setting. When enabled for investigation, restrict duration, access scope, and storage location; then inspect logs before sharing externally.

## 6. CI/CD UI Masking Has Limitations

Many CI/CD systems support secret masking: when a registered value appears in logs, the system attempts to replace it with `***`. This is a helpful safeguard, not an absolute guarantee.

Common limitations include:

- Filters only recognize the exact registered value; encoded or concatenated variants may go unmasked.
- Multi-line secrets, binary data, or values split into chunks may bypass masking rules.
- Scripts may write secrets to files, artifacts, caches, or error messages instead of the console.
- A job with permission to read a secret can still intentionally exfiltrate the value.
- People with access to runners or logging systems may have other ways to read environments and temporary files.
- Masking does not prevent secrets from appearing in API requests, state, or plans.

Therefore, masking is only a display risk-reduction layer. It must be combined with job permissions, runner isolation, secret managers, log policies, artifact controls, and auditing.

## 7. Secrets Can Leak Through Outputs and Expressions

A module can accidentally expose a secret by placing it into an output, local, message, or exported structure. Some Terraform expressions propagate sensitive metadata from inputs; however, do not rely solely on this inference to protect every value.

Carefully inspect cases such as:

- Outputs directly or indirectly containing passwords/tokens.
- Using `nonsensitive()` to strip sensitivity markings.
- Concatenating secrets into resource names, tags, URLs, or error messages.
- Passing secrets through intermediate modules or unnecessary environment variables.
- Printing large objects containing both regular and sensitive fields.

The `nonsensitive()` function actively removes the sensitivity label from a value. Use it only when you have proven the value no longer contains secret data. Using it to make outputs or plans "more readable" without evaluating contents can cause Terraform to display data that should have remained masked.

The preferred design is passing identifiers or secret reference names rather than passing secret values across multiple modules. Components needing the secret should read it from a secret manager with their own permissions and only when required.

## 8. Supplying Secrets Securely to Terraform

Never write secrets directly in `.tf` files, committed `.tfvars` files, or shell commands. Common sources include:

- Cloud or organizational secret managers.
- Built-in CI/CD secret stores.
- Workload identities or short-lived roles to access services.
- Environment variables injected by the runner from a secret store during job execution, if aligned with the runner's security model.

Example of Terraform receiving a variable from the environment via the `TF_VAR_` prefix:

```powershell
$env:TF_VAR_database_password = <secret provided by CI>
terraform plan
```

This is merely a variable-passing method, not a complete protection mechanism. Environment variables can be observed by other processes with the same privileges on the runner; do not use untrusted shared runners or print the entire environment in logs. Secret delivery must align with the capabilities of the CI/CD platform and secret manager.

Prefer workload identity or short-lived credentials so runners retrieve secrets with scoped permissions and bounded lifetimes. Never use a single long-lived administrative access key for all jobs and all environments.

## 9. Ephemeral Values and Their Limitations

Some Terraform versions support ephemeral input variables and ephemeral resources in permitted contexts. Ephemeral values are designed not to be written to plans or state in the standard manner, fitting certain data that only needs to exist during execution.

However, ephemeral is not a universal solution for every variable or attribute. Terraform permits using them only in supported contexts; the Terraform version and provider/resource must meet corresponding requirements. Values can still pass through process memory, providers, APIs, logs, or secret injection systems during execution.

Before using them, check Terraform and provider version documentation, confirm supported usage sites, and evaluate whether the value could be persisted elsewhere. Never mechanically replace `sensitive = true` with `ephemeral = true`.

## 10. Protection Boundaries Across the Entire Secret Lifecycle

A secret can traverse many layers from creation to revocation:

```mermaid
flowchart TD
    A[Secret manager] --> B[CI runner fetches secret]
    B --> C[Terraform process]
    C --> D[Provider]
    D --> E[Target service API]
    C --> F[State / plan if stored]
    C --> G[Log / output / artifact]
    F --> H[Encrypted and permission-scoped backend]
    G --> I[Controlled log and artifact store]
```

At each step, ask:

1. Who can read the value?
2. Is the value written to disk or artifacts?
3. Could logs contain the value or an alternate representation?
4. Where is the data encrypted and access-controlled?
5. When the job ends, where does the value still reside?
6. When the secret is rotated or revoked, how are old copies handled?

Secrets cannot be protected solely by masking the final output display. Reduce the number of places secrets appear, shorten their lifetimes, restrict identities permitted to read them, and protect every copy.

## 11. Checklist for IaC Pipelines

Before running plan/apply in CI/CD, the team should verify:

- Secrets are retrieved from an approved secret manager or credential-issuance mechanism.
- Jobs receive only the secrets required for the target deployment environment.
- Credentials are short-lived and least-privilege.
- No literal secrets exist in source code, committed variable files, or command lines.
- No echoing secrets, dumping environments, or enabling unnecessary shell tracing.
- `sensitive` is declared on sensitive inputs/outputs, without mistaking it for encryption.
- The state backend is encrypted and read/write permissions are restricted.
- Saved plans and artifacts are stored privately with retention limits and download controls.
- Debug logs are enabled only when needed and reviewed prior to sharing.
- Commands like `terraform output -json`, `-raw`, `terraform show -json`, and `terraform state pull` run only in protected contexts.
- Runners are not shared with untrusted jobs and workspaces are cleaned up after runs.
- A procedure exists to rotate or revoke secrets if exposure is suspected.

## 12. When a Secret Exposure Is Detected

If a secret appears in logs, plans, state, artifacts, repositories, or tickets, treat it as a secret incident. Deleting the displayed line does not invalidate the old value and does not remove all copies.

A typical response procedure includes:

1. Identify the secret type, issuing system, and permission scope.
2. Revoke or rotate the secret; prioritize disabling credentials at risk of active abuse.
3. Inspect audit logs to identify anomalous access and potentially impacted resources.
4. Restrict access to artifacts, logs, or state containing the value.
5. Locate all copies: CI logs, caches, plans, state versions, backups, repository history, and notifications.
6. Scrub or expire copies per organizational procedures while preserving evidence needed for investigation.
7. Issue a new secret via the secret manager and verify the pipeline works with the new credential.
8. Add checks to prevent the same type of leak from recurring.

Do not delay rotating credentials just to finish scrubbing every copy. If the secret has been written to Git history or artifacts, it may already have been copied; revoking the old value is critical.

## 13. Real-World Scenario

A Terraform pipeline deploys a production database. The `database_password` variable is marked `sensitive = true`, so the terminal displays only a mask during plan. However, the job creates `change.tfplan`, saves the artifact in the CI system, and a debug step runs `terraform show -json` and prints the entire result to the log.

Log viewers can access the sensitive data even though standard plan output masked the password. At the same time, the state backend may also persist the password attribute depending on the resource/provider. Enabling CI secret masking may fail to mask the full JSON or transformed forms of the value.

Remediation includes: stopping full JSON output to logs, restricting artifact permissions, inspecting published logs, evaluating and rotating the password if exposure is possible, securing the state backend, and replacing the debug step with a filtered summary. The pipeline can still retain the run ID, commit, plan status, and non-sensitive attributes for review.

This scenario shows that masking on one interface does not automatically protect data across other channels. You must evaluate the entire path of the secret, not just the terminal screen.

## 14. Key Takeaways

- `sensitive = true` primarily controls display; it does not encrypt or enforce access control on its own.
- State and saved plans can contain sensitive values in raw form.
- `terraform output -raw`, `terraform output -json`, `terraform show -json`, and `terraform state pull` can expose data if output is unprotected.
- Debug logs, provider logs, crash reports, shell history, process arguments, and CI artifacts can all serve as leak channels.
- CI/CD secret masking does not catch every representation or storage location.
- Minimize secret outputs; prefer passing secret references and letting consumers read directly from a secret manager.
- `nonsensitive()` strips the sensitivity label and should only be used after confirming data is no longer secret.
- Ephemeral values only work in supported contexts and versions; they do not protect logs or every runtime channel.
- Backend encryption, access control, auditing, retention, and credential rotation must work together.
- When a secret is exposed, revoke or rotate first, then remediate copies and improve processes.

Masking sensitive values in the UI reduces accidental disclosure while reading routine plans or logs. Yet secrets can still persist in state, plans, logs, API requests, and artifacts. A secure IaC workflow must protect data everywhere it travels, restrict which users and processes can access it, and maintain the capability to detect and respond when a secret is exposed.
