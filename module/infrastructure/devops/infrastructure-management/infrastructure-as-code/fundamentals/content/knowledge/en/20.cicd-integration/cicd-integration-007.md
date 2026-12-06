# Managing Preview Outputs as Data That May Contain Sensitive Information

In an Infrastructure as Code (IaC) workflow, the change preview step produces outputs so engineers and approvers understand what Terraform or the deployment tool intends to do. With Terraform, this output is typically a terminal-rendered plan, a saved plan, a JSON representation of the plan, or a summary posted to pull requests and CI/CD interfaces.

Preview outputs are valuable for review, yet they can contain far more information than the text displayed on screen. They can include configuration values, network addresses, account names, ARNs, internal endpoints, data read from state, input values, and even secrets. In particular, saved plans and JSON outputs must be handled as sensitive data even when configurations mark certain attributes as `sensitive`.

The operational principle is to publish only the information reviewers need, while protecting the full plan as an artifact that may hold sensitive data. Masking a few lines in logs is no substitute for data classification, access restrictions, encryption, retention limits, and artifact lifecycle controls.

## What do IaC preview outputs contain?

Preview outputs are more than a plain text diff. Depending on tooling and export format, they can include:

| Output type | Contents | Common usage |
| --- | --- | --- |
| Terminal plan | Description of resources to create, update, replace, or destroy | Quick engineer reading during development |
| Saved plan | Binary artifact storing the computed plan | Reviewing and applying that exact plan |
| Plan JSON | Machine-readable structure of the plan | Policy engines, dashboards, or reporting tools |
| Plan summary | Action counts and key resources | Pull request comments or approval UIs |
| Policy result | Findings, decisions, severities, and evaluated rules | Blocking, warning, or requiring additional approvals |
| Pipeline logs | Executed commands, job status, and partial output | Investigating and auditing deployments |

These formats carry different sensitivity levels, but never assume human-readable versions are safe to share broadly. A plan summary can still reveal database names, account IDs, subnets, IP addresses, or network topology changes. Saved plans and JSON can contain additional configuration values needing protection.

### Terraform plan and export commands

A common workflow produces a saved plan and readable views as follows:

```bash
terraform plan -input=false -out=tfplan

# Generate human-readable view for reviewers
terraform show -no-color tfplan > tfplan.txt

# Generate JSON structure for policy engines or other tools
terraform show -json tfplan > tfplan.json
```

`tfplan` is the artifact used in the apply step. `tfplan.txt` is a human-readable representation; `tfplan.json` is structured data for automated processing. Do not treat `tfplan.txt` or `tfplan.json` as safe substitutes for the saved plan. They can contain sensitive information and must be classified and protected independently.

### Types of information that may appear

Preview outputs can expose:

- **Authentication secrets:** passwords, tokens, private keys, connection strings, or credentials passed into configurations.
- **Network details:** internal CIDRs, subnets, routes, security groups, firewall rules, IP addresses, and private hostnames.
- **Identity details:** account/project/subscription IDs, ARNs, resource names, database names, and bucket names.
- **Architectural details:** dependency relationships, topology, deployment regions, endpoints, and internal services.
- **Data details:** schema names, table names, attributes, or partial values read from data sources.
- **Operational details:** input variables, tags, backup configs, policies, and replace/destroy actions.
- **State data:** before-and-after attributes used by providers or Terraform to compute the plan.

Even without passwords or tokens, these details help outsiders map system architecture or prepare targeted attacks. Protection levels must match actual contents and organizational data classification policies.

## Why `sensitive` does not make a plan safe data

Terraform supports marking inputs, outputs, and certain values as `sensitive`. This annotation hides values in standard console displays, but it is neither an encryption mechanism nor a guarantee values are stripped from all artifacts.

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Terraform can mask values in standard plan output. However:

- Saved plans can store data required to execute the plan, including sensitive values.
- `terraform show -json` can represent sensitive values in plaintext; sensitivity metadata flags do not mean the value itself was removed.
- State can store sensitive values managed by providers.
- Values not marked `sensitive` may still be internal or confidential under organizational policy.
- Terraform or provider debug logs can record details that normal display output masked.

Therefore, protect saved plans, plan JSON, and state with appropriate access controls rather than relying solely on whether HCL declares `sensitive = true`.

### Distinguishing display masking from data protection

| Mechanism | Where it helps | What it does not guarantee |
| --- | --- | --- |
| `sensitive = true` | Masks certain values in standard CLI output | Does not encrypt state/plans or omit values from JSON |
| CI secret masking | Masks registered values in log output | Does not mask encodings, transformations, substrings, or uploaded artifacts |
| Deleting PR comments | Removes one display copy from the UI | Does not delete already-sent copies, notifications, caches, or logs |
| Artifact hashing | Detects whether contents changed | Does not hide contents or encrypt the artifact |
| Artifact store encryption | Protects stored data via key management | Does not stop authorized users from downloading and reading artifacts |
| Artifact download RBAC | Restricts who can read | Does not replace encryption, auditing, and retention |

A value can be masked in the terminal yet remain inside the saved plan. A log scrubber may mask a raw secret yet miss a URL-encoded version or a string assembled from parts. Treat masking as a supporting layer, not the primary security boundary.

## Classifying and handling each artifact type

Define upfront which artifacts are produced, who needs to read them, and how long they are retained.

| Artifact | Recommended handling level | Notes |
| --- | --- | --- |
| Saved plan binary | High sensitivity; private storage, encrypted, restricted access | May hold sensitive values and state details required for apply |
| Plan JSON | High sensitivity; expose only to policy jobs and strictly authorized people | Easily parsed by scripts; sensitive values may appear in plaintext |
| Raw terminal output | Internal; inspect before pushing to logs or comments | May include resource names, network addresses, and unmasked values |
| Sanitized summary | Shareable with review group within scope | Must strip secret values and excessive metadata |
| Policy report | Internal or sensitive depending on findings | Can reveal weaknesses, resources, and violated rules |
| Debug logs | High sensitivity | May capture requests/responses, headers, tokens, or provider payloads |
| State snapshot | Highest sensitivity per state policy | May contain extensive configuration values and secrets |

Not every organization uses the exact same classification labels. What matters is defining an owner, storage location, authorized readers, retention limit, and deletion method for each artifact type.

## Creating a safe summary for pull requests

Reviewers usually need to know the change scope and key risks, not every before/after attribute value. Therefore, generate a sanitized summary instead of posting raw plans or JSON in comments.

A safe summary may include:

- Commit SHA and target environment.
- Account/project or region in a format approved for disclosure.
- Total counts of resources created, updated, replaced, and destroyed.
- List of resource addresses needing review if names are not classified as sensitive.
- High-risk actions such as opening ingress, changing IAM policies, deleting databases, or altering encryption.
- Policy check results and finding IDs.
- Link to a private artifact for authorized users.
- Plan creation time and expiration window.

Example summary:

```text
Terraform preview — staging
Commit: 7a91d0e4
Plan ID: plan-1842

Actions:
  3 to add
  2 to change
  0 to destroy

Review highlights:
  - Security group rule updated
  - Application role policy updated
  - Database resource unchanged

Policy: PASS (platform-baseline 2.3.0)
Sensitive values: omitted
Full plan: restricted artifact link
Expires: 2 hours after creation
```

This is an illustrative example. In practice, even resource names or environment names must be checked against disclosure policies. Summaries should not print raw before/after values, secrets, connection strings, private endpoints, or full plan JSON.

### Do not rely on simple regexes to sanitize everything

Searching for strings like `password=` or `token` and replacing them with `***` can miss values inside nested objects, encoded strings, or differently named attributes. A better approach uses a parser that understands the plan schema and classifies fields by attribute path, sensitivity metadata, resource type, and organizational rules.

If the summary generator cannot determine whether a value is safe to publish, omit that value from the summary. You can retain action types, rule names, or approved quantitative info so reviewers understand impact without seeing confidential contents.

### Separating the summary from the saved plan

Summaries are shared more broadly; saved plans are restricted to authorized reviewers and apply jobs. Never bundle a raw plan inside a single artifact with broad permissions simply because it also contains a summary.

If your CI/CD platform supports multiple artifacts, store the summary and raw plan as separate objects with distinct access policies. Otherwise, store the raw plan in a private artifact store and post only the summary in the pull request UI.

## Protecting artifacts in CI/CD

### Private storage and encryption

Saved plans, plan JSON, and state must be stored in organization-approved artifact stores or backends. Enable encryption at rest and in transit; manage keys per policy; restrict download and access permissions per environment.

Never place plans into:

- Git repositories or pull request patches.
- Public artifacts or public build pages.
- Caches shared across repositories or teams of different trust levels.
- Container images or user-facing release packages.
- Tickets, chats, or emails lacking proper access controls.

Do not assume a private repository means every contributor, app integration, bot, or artifact reader is authorized to view raw production plans.

### Role-based access control

Separate permissions across plan creators, reviewers, apply jobs, and artifact administrators:

| Role | Appropriate permissions | Permissions to avoid unless needed |
| --- | --- | --- |
| Source scan job | Read source code and write scan summaries | Read state or download production plans |
| Plan job | Read exact backend/state and write plan to private store | Delete audit history or read all runtime secrets |
| Plan reviewer | Read summary and raw plan if required by duty | Overwrite artifacts or apply infrastructure |
| Apply job | Read exact approved saved plan and assume deploy role | Approve own changes or download plans for any environment |
| Artifact administrator | Manage retention, permissions, and artifact incidents | Also hold production deployment rights without justification |

Use workload identity/OIDC and short-lived credentials for pipelines whenever possible. Jobs should receive artifact and state read access only within their required scope. Separating plan read rights from apply rights reduces the risk of a single actor or job altering contents and self-approving.

### Artifact IDs and integrity

Each plan should carry a unique ID bound to commit, environment, backend/state key, workspace, and creation time. Compute a SHA-256 hash to detect artifact tampering:

```bash
sha256sum tfplan > tfplan.sha256

# Before apply
sha256sum -c tfplan.sha256
```

A hash checks integrity only; it neither hides contents nor proves the artifact came from a trusted source. Store the hash in a protected manifest/approval record linked to the pipeline run, commit SHA, and target. For stronger origin authentication, use cryptographic signing or attestation where supported by the platform.

### Applying the exact reviewed saved plan

When the process requires reviewing a specific plan, the apply job should download that exact approved saved plan and run:

```bash
terraform apply -input=false tfplan
```

Never generate a new plan after approval and apply the new plan without re-review. If the saved plan becomes stale due to state changes, or if commits, variables, modules, providers, or targets change, generate a new plan and seek fresh approval.

Saved plans must be protected until apply or expiration. Once no longer needed, delete them per retention policy; never leave them indefinitely in runner workspaces or caches.

## Limiting leakage through logs and CI interfaces

### Pipeline logs

Print only operational information needed to run and troubleshoot. Avoid:

- `cat tfplan.json` or printing full saved plan JSON.
- Enabling shell tracing (`set -x`) around commands handling secrets or sensitive variables.
- Enabling `TF_LOG=TRACE` in production pipelines without review and proper protections.
- Dumping all environment variables or provider requests/responses.
- Logging secret values inside error messages when commands fail.

Terraform/provider debug logs can capture far more detail than standard output. When troubleshooting, enable the minimum necessary log level briefly, restrict log readers, and verify redaction before sharing.

### CI masking is not the sole defense

Many CI platforms provide secret masking, but usually mask only registered values or specific patterns. Encoded, chunked, concatenated, base64-transformed, or restructured values may bypass masking.

Never intentionally transform secrets to evade masking, and do not rely on masking to catch leaks. Keep secrets out of logs from the start; use secret managers, protected temporary files/pipes, or SDKs; and inspect tool outputs before publishing.

### Comments and notifications

Pull request comments can be forwarded via email, chat integrations, or notification bots and persist across multiple external systems. Deleting a comment later does not guarantee copies vanish. Post only sanitized summaries in comments. Never post raw plans, state, plan JSON, or screenshots containing sensitive data.

If a plan is posted by mistake, treat it as a data exposure incident: remove the public copy, tighten permissions, audit notifications and mirrors, assess what secrets/state were included, and rotate credentials if needed. Never just delete the comment and consider the incident closed.

## Controlling workspaces, caches, and runners

Plans can remain on the filesystem after a job ends. Shared or self-hosted runners require strong job isolation and cleanup.

- Use ephemeral runners or isolated workspaces per run where appropriate.
- Set restrictive file permissions on `tfplan`, `tfplan.json`, and variable files.
- Never cache saved plans, state, or secret-bearing files across jobs.
- Never reuse production workspaces for jobs from untrusted pull requests.
- Clean up temporary artifacts and working directories after job completion.
- Restrict access to runner hosts, volumes, caches, and logs.
- Separate runners holding production privileges from runners executing code from forks or external pull requests.

Deleting files in the workspace is good hygiene, but does not replace protecting artifact stores, disk snapshots, backups, and logs. On self-hosted runners, understand disk lifecycles and how data persists across runs.

## Artifact retention and deletion

Retention periods should reflect purpose and sensitivity:

| Data type | Suggested purpose-based retention | Rationale |
| --- | --- | --- |
| Raw saved plan | Short; only long enough for review/apply and short-term triage | May hold sensitive values; no need to retain long after expiration |
| Plan JSON | Short, similar to raw plan | Can expose plaintext values and is easy to parse |
| Sanitized summary | Longer, per review/audit needs | Lower sensitivity if properly sanitized |
| Policy report | Per compliance and investigation requirements | Can reveal weaknesses or architecture |
| Approval/deployment record | Per organizational audit retention | Needed to trace decisions and deployment outcomes |
| State backup | Per separate backup/state policy | May contain sensitive data and requires managed recovery |

No single retention period fits every organization. Define who can configure retention, who is authorized for early deletion, and how legal holds or audit requirements apply. Expired raw plans should be purged from temporary storage and artifact stores per policy.

## When a plan or artifact is exposed

If a raw plan, plan JSON, or state is accessed without authorization, first determine what contents were exposed and who may have downloaded them. Never assume a `sensitive` annotation prevented secrets from appearing in the artifact.

A response workflow may include:

1. **Contain the artifact:** revoke links, restrict permissions, stop sharing, and remove the artifact from public locations if possible.
2. **Preserve evidence:** record artifact ID, hash, access logs, pipeline run ID, timestamps, and involved identities in a controlled investigation store.
3. **Classify exposed contents:** identify whether secrets, state, account IDs, topology, or sensitive data were inside the artifact.
4. **Revoke/rotate:** if credentials or secrets were present, assess usage risk and rotate/disable them per incident response procedures.
5. **Check copies:** inspect logs, caches, notifications, PR comments, artifact mirrors, and runner workspaces.
6. **Assess access:** determine who viewed/downloaded the artifact and whether subsequent infrastructure or data access occurred.
7. **Fix root cause:** remediate permissions, retention, workflows, redaction, or summary generation.
8. **Verify:** confirm the artifact is no longer exposed outside scope and rotated credentials are inactive.

If only topology or metadata leaked, still assess sensitivity under organizational policy. Not every exposed artifact requires rotating all credentials; decisions should match actual contents, exposure scope, and usage evidence.

## Designing a secure preview workflow

An IaC pipeline can decouple display from execution:

```text
Pull Request / identified commit
          |
          v
Code and static policy checks
          |
          v
Verify environment, backend, workspace, and identity
          |
          v
Terraform plan -> saved plan
          |
          +-------------------------------+
          |                               |
          v                               v
Plan JSON in restricted area      Sanitized summary
          |                               |
          v                               v
Policy scan / controls             Pull request / review UI
          |                               |
          +---------------+---------------+
                          |
                          v
              Approval bound to plan hash
                          |
                          v
              Apply exact saved plan
                          |
                          v
              Delete artifacts per retention
```

### Step 1: generate the plan in a trusted job

The plan job checks out an immutable commit, uses pinned Terraform/providers/modules, and verifies the exact backend, workspace, account/project, and region. The job receives only required state and metadata read access. Do not grant application runtime secrets if the plan does not need them.

### Step 2: store raw artifacts in a restricted zone

Saved plans and JSON are stored in a private, encrypted artifact store with an ID and hash. Only policy jobs, designated reviewers, and the apply job have access. Avoid public artifacts or shared caches.

### Step 3: produce a sanitized summary

A schema-aware summary generator strips secrets and classified values, retaining only allowed actions and metadata. If unsure whether a value is safe to disclose, omit it from the summary. The pull request receives only the summary and a link to the private artifact area.

### Step 4: approve the exact plan

The approval record references commit SHA, environment, state key, workspace, plan artifact ID, and hash. If any element changes or the plan goes stale, generate a new plan and require re-approval.

### Step 5: apply and clean up

The apply job downloads the exact saved plan, performs a final check of hash and target, and runs `terraform apply tfplan`. After completion, record the deployment and retain artifacts only as required. Delete raw plans/JSON from runners and artifact stores upon policy expiration.

## Illustrative pipeline example

The pseudocode below illustrates separating sensitive artifacts from shareable summaries. Exact syntax depends on your CI platform and summary tool.

```yaml
jobs:
  plan:
    permissions:
      contents: read
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform plan -input=false -out=tfplan
      - run: terraform show -json tfplan > tfplan.json
      - run: plan-summary --input tfplan.json --output summary.md --redact-by-policy
      - run: sha256sum tfplan > tfplan.sha256
      - upload-private-artifact:
          name: protected-plan
          files: [tfplan, tfplan.json, tfplan.sha256]
          retention: short
      - upload-review-artifact:
          name: sanitized-preview
          files: [summary.md]
          retention: review-window

  approve:
    needs: plan
    protected-environment: production
    review:
      artifact: sanitized-preview
      bind-to: protected-plan-id-and-hash

  apply:
    needs: approve
    steps:
      - download-private-artifact:
          name: protected-plan
      - run: sha256sum -c tfplan.sha256
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform apply -input=false tfplan
```

This is pseudocode, not an executable workflow. In real implementations, verify that the summary generator sanitizes strictly by schema; bind approvals to immutable artifact IDs/hashes; have the apply job check out the exact commit and verify the target; and configure appropriate artifact store permissions, encryption, and retention. Never grant cloud credentials to jobs that only format or scan source code.

## Common mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Assuming `sensitive = true` removes secrets from plans/state | Values can still be stored or appear in JSON | Protect raw plans, JSON, and state as sensitive data |
| Posting full plans to pull requests | Leaks topology, IDs, endpoints, or secrets | Post only sanitized summaries |
| Relying on log masking as the sole defense | Misses transformed values or uploaded artifacts | Prevent secrets from entering logs in the first place |
| Storing plans in public artifacts | External parties can download sensitive data | Private artifacts, encryption, and RBAC |
| Caching `tfplan` across jobs | Other jobs or repositories may read stale artifacts | Never cache plans/state; use scoped, short-lived artifact IDs |
| Retaining raw plans indefinitely | Expands exposure window and access surface | Short retention, policy-driven deletion |
| Hashing a plan and assuming it is secure | Hashing does not encrypt contents | Combine encryption with access controls |
| Applying a different plan than reviewed | Executes unapproved changes | Bind approvals to plan ID/hash and apply exact saved plan |
| Leaving debug logging enabled long-term | Can record requests, responses, and secrets | Enable strictly under control during investigations |
| Deleting comments without checking copies | Notifications, caches, and logs may still hold contents | Treat as an incident; inspect all copies and access logs |

## Checklist before publishing preview outputs

- Are raw plans, JSON, summaries, and logs clearly distinguished as separate artifacts?
- Are raw plans/JSON classified as sensitive data?
- Are secrets, internal endpoints, account IDs, IPs, or topology restricted appropriately?
- Is `sensitive` understood not to mean encryption or omission from artifacts?
- Is the summary generated using a schema-aware parser rather than simple regexes?
- Does the summary contain only what reviewers actually need?
- Are raw artifacts kept in a private, encrypted store with restricted permissions?
- Is the plan ID/hash linked to commit, environment, state, and approval?
- Does the apply job execute the exact reviewed saved plan?
- Do logs, debug traces, PR comments, and notifications avoid sensitive data?
- Are runner workspaces, caches, and temporary artifacts isolated and cleaned?
- Are retention, deletion rights, and access auditing defined?
- Is there an incident response procedure if a plan or state is exposed?

## Periodic operational checklist

- Audit who can download raw plans and plan JSON for each environment.
- Verify expired artifacts are deleted from stores, caches, and runner workspaces.
- Check logs and pull request comments for accidental sensitive values.
- Verify summary generators and policy redaction are tested with nested data, unknown values, and sensitive attributes.
- Pin and update Terraform, provider, module, and summary tool versions under control.
- Monitor for unusual plan artifact downloads or access.
- Audit that approvals bind to the exact plan hash and target.
- Drill artifact revocation and plan/state exposure response procedures.

Preview outputs are an essential part of IaC change control, yet also a potential source of configuration and secret leakage. Separating raw plans from summaries, protecting artifacts with least privilege, restricting logs and caches, setting clear retention limits, and applying the exact reviewed saved plan lets organizations preserve change reviewability while minimizing information leakage through CI/CD.
