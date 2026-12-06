# Preventing Untrusted Proposals from Accessing Production Environment Permissions

Infrastructure as Code (IaC) CI/CD pipelines often run code produced by multiple sources: pull requests from feature branches, changes from external forks, reviewed commits, releases, and automated workflows. These sources do not share the same level of trust. A pull request may contain malicious Terraform code, modules, scripts, or workflows; if the pipeline runs that code with production credentials, the code can read state, access secrets, or modify infrastructure.

The core principle is that **production permissions must only be granted to workflows running from trusted sources that have passed defined control gates**. A job succeeding, a valid plan, or someone clicking approve does not by itself prove that code and artifacts are safe. Boundaries must be engineered across untrusted code checks, plan generation, approval, and apply using separate identities, runners, artifacts, and permissions.

## 1. Threat model in IaC pipelines

IaC is code capable of affecting infrastructure and executing logic during validation. An untrusted change can:

- Declare resources to open network ports, create accounts, or grant administrative privileges.
- Use data sources or providers to read data from the cloud and backend.
- Modify workflows to exfiltrate tokens, print environment variables, or send data externally.
- Introduce modules, providers, actions, or packages containing unsafe executable code.
- Alter check scripts, validation steps, or approval conditions.
- Produce a plan artifact whose contents differ from the change inspected by reviewers.
- Exploit shared runners, caches, or workspaces still holding credentials from a previous job.

Therefore, treat code from forks, unreviewed pull requests, unprotected branches, and unverified artifacts as untrusted input. Even `terraform plan` can launch provider plugins, read data from APIs, or execute configuration helper components. Planning is not a completely harmless operation if run with broad credentials and permissive environments.

The protection boundary goes beyond `terraform apply`. It spans the entire path from receiving code, downloading dependencies, running checks, generating plans, storing artifacts, and approving, all the way to the job receiving an identity with production privileges.

## 2. Classifying change sources by trust level

Pipelines should identify the source of a change before deciding which permissions to grant:

| Source | Default trust level | Appropriate action |
|---|---|---|
| Pull request from external fork | Untrusted | Static checks, linting, and policy tests in a secret-free environment |
| Pull request from unreviewed internal branch | Not yet trusted | Run scoped checks; never grant production apply permissions |
| Commit on a protected branch | Conditionally trusted | May generate plans per policy and scoped permissions |
| Commit merged into release branch | Trusted per review process | Generate commit-bound plan and await approval gate |
| Verified release/tag | Trusted per release policy | May deploy via environment approval and dedicated identity |
| Unreviewed third-party workflow or action | Untrusted | Do not grant access to secrets or sensitive credentials |

"Internal" does not automatically mean "trusted." A compromised internal account or an unprotected branch can still introduce malicious code into the pipeline. Trust must be grounded in branch protection, reviews, workflow origin, triggerer identity, and required checks.

## 3. Separating pull request check pipelines from deployment pipelines

A common design separates the workflow into two tracks:

**Pull request check pipeline**

- Runs formatting, linting, validation, unit tests, and policy checks.
- Receives no production secrets.
- Receives no OIDC tokens exchangeable for production roles.
- Does not touch production backends or state.
- Uses ephemeral runners or sandbox environments if executable code must run.
- Emits only check results and commit-bound reports.

**Deployment pipeline from trusted sources**

- Runs only after changes merge into a protected branch or a verified release.
- Uses a dedicated identity for the target environment.
- Generates plans against the right backend, account/project, and workspace.
- Stores plan artifacts with provenance and access controls.
- Waits for environment approval before granting production apply permissions.
- Applies the exact reviewed and verified plan.

~~~mermaid
flowchart TD
    A["Pull request / fork"] --> B["CI without production secrets"]
    B --> C["Format, lint, validate, unit, and policy checks"]
    C --> D["Check results for reviewers"]
    D --> E["Review and merge into protected branch"]
    E --> F["Deployment pipeline from trusted commit"]
    F --> G["Plan with scoped identity"]
    G --> H["Plan review and approval"]
    H --> I["Production environment gate"]
    I --> J["Apply with production role"]
    J --> K["Audit and post-deployment verification"]
~~~

Do not let a pull request pipeline re-trigger the deployment workflow simply because of a label, comment, or input variable controlled by the pull request author. Such signals can be spoofed or altered unless authenticated and restricted to authorized users.

## 4. Why planning from untrusted code is still dangerous

Plans are often used to preview changes before apply. However, generating a plan may require reading state and querying APIs to refresh resources. Configuration code can also invoke providers, data sources, or external data sources during planning.

Risks include:

- State-reading credentials can expose sensitive attributes stored in state.
- Providers or scripts can read environment variables and data accessible to the runner.
- Data sources can query production resources or data that must not be disclosed to pull request authors.
- Malicious configurations can exfiltrate data to external endpoints if network egress is allowed.
- Plan artifacts can contain sensitive values or infrastructure details.

Consequently, do not grant production credentials just to generate a plan for an untrusted pull request. Run cloud-free static checks; if provider interaction is required for planning, use a sandbox account with mocked data and minimal permissions. Production plans should be generated from reviewed commits inside a trusted pipeline.

Even read-only access can be sensitive. Reading state, network metadata, identities, and security configurations can expose internal architecture. Explicitly define what data a pull request is allowed to access.

## 5. Restricting pipeline token permissions

Each job should receive only the permissions needed for its task. In GitHub Actions, permissions can be declared at the workflow or job level. If write or OIDC tokens are unnecessary, do not grant them.

Example pull request check job:

~~~yaml
name: IaC pull request checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Initialize without backend
        run: terraform init -backend=false

      - name: Validate
        run: terraform validate
~~~

This is a minimal example for configuration checks; real environments should pin third-party actions by reviewed commit SHA and verify dependencies. The job does not declare `id-token: write`, does not access production backends, and receives no cloud credentials. `terraform init -backend=false` avoids initializing remote backends in this check step, but does not make all dependencies or executable code trustworthy. Runners still need proper isolation.

For deployment workflows from trusted branches, OIDC permissions can be scoped specifically to the job needing to assume a role:

~~~yaml
name: Deploy IaC to production

on:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    environment: production-plan
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted commit
        uses: actions/checkout@v4

      - name: Obtain production session
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/iac-production-plan
          aws-region: ap-southeast-1

      - name: Verify identity
        run: aws sts get-caller-identity

      - name: Plan
        run: terraform plan -out=tfplan
~~~

This example illustrates a production plan job using a scoped read-oriented identity; configure the `production-plan` protected environment, branch restrictions, and matching trust policy accordingly. The apply job must be separate, bound to the `production` protected environment and a role with modification permissions. Never place credentials in pull request check jobs.

## 6. Protecting OIDC trust policies

When a cloud role accepts OIDC tokens from CI, the trust policy must strictly constrain which token sources can assume the role. Checking only the issuer of GitHub Actions or an organization IdP is insufficient because that issuer can mint tokens for many different repositories and workflows.

Conditions to control:

- **Issuer:** the exact expected IdP, never trusting lookalike or unverified endpoints.
- **Audience:** the exact intended token recipient service, preventing tokens issued for other purposes.
- **Subject:** constrained to a specific repository, branch, tag, or environment.
- **Event/workflow context:** where supported by platform claims, distinguish pull requests from pushes or deployments.
- **Environment:** production roles must only be assumable by jobs bound to controlled protected environments.
- **Permission policy:** the role can only create, modify, or delete resources within the required deployment scope.

Example AWS trust condition for a job using a GitHub Environment:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:ORG/REPO:environment:production"
        }
      }
    }
  ]
}
~~~

Account, organization, and repository values are placeholders. The actual subject depends on workflow and environment configuration. Inspect the claims emitted by your IdP before authoring trust conditions. Never use broad wildcards such as every repository in the organization for a production role without strong justification and compensating controls.

The trust policy defines who can assume the role; the permission policy defines what the role can do. Both must be reviewed. A tightly constrained subject paired with an account-wide administrator role still poses severe risk.

## 7. Protected branches and review rules

Production branches such as `main` must be protected so code cannot bypass the deployment path:

- Require pull requests instead of direct pushes.
- Require an appropriate number of reviews plus code owner review for sensitive IaC/workflow directories.
- Require status checks from trusted pipelines.
- Block force pushes and deletion of protected branches.
- Require branch updates when base changes or critical conflicts occur.
- Dismiss stale approvals when new commits alter reviewed content.
- Restrict who can bypass rules and log every bypass.
- Protect workflow files, policies, backends, and trust configs via CODEOWNERS or equivalents.

Workflow files, action configs, Terraform providers, module sources, and policies determine what privileges pipelines receive. Changes to those files must be reviewed by people who understand CI/CD security boundaries.

Do not allow a workflow to modify or bypass its own required status checks. Repository admin rights and protection rule editing permissions must also be restricted.

## 8. Protected environments and production approvals

Protected environments enforce a control gate before a job can access environment-bound resources or secrets. For production, require:

- Designated reviewers to approve deployments.
- Only allowed branches or tags can deploy.
- Wait timers or deployment windows per policy.
- Prevention of self-approval by the initiator where supported by the platform.
- Recording of approver, commit, plan, and deployment run.

Approvals must bind to the exact content being deployed. Reviewers should see the commit SHA, target environment, plan summary, create/update/replace/delete actions, and sensitive changes. If the source commit or plan artifact changes after approval, regenerate the plan and require appropriate re-review.

Protected environments only work when jobs needing production access are actually bound to that environment. Another job without an environment binding that can still assume the same role via an overly broad trust policy defeats the approval gate.

## 9. Separating plan and apply permissions

Plan and apply have different privilege needs. Separate identities can be used:

| Job | Execution source | Recommended permissions |
|---|---|---|
| Static checks | Pull requests, including forks | Repository read; no cloud credentials, no production secrets |
| Sandbox plan | Pull requests selected for testing | Limited permissions in a test account/project; separate state and mocked data |
| Production plan | Commits on protected branches | Required read permissions on production and state; no modification access where architecture permits |
| Production apply | Reviewed and approved commits/plans | Modification permissions scoped to target production resources |
| Test cleanup | Test environment jobs | Delete only resources tagged/identified for that test run |

In practice, `terraform plan` may require API permissions beyond basic read-only to refresh metadata or query providers. Inspect actual provider behavior and permission requirements. When plan and apply permissions cannot be fully separated, you may share a role only after the source is trusted and the environment gate has passed.

Never use the production apply role to generate plans for unreviewed pull request code. Production state and API read access must also be treated as sensitive data.

## 10. Protecting plan artifacts and binding them to commits

Saved plans let you apply exact reviewed changes, but plan artifacts themselves are sensitive and could be swapped. Pipelines must guarantee artifacts come from the exact source code and cannot be altered post-review.

Practices:

- Bind artifacts to commit SHA, repository, workflow run, backend, workspace, and environment.
- Store artifacts in repositories with restricted access, short retention, and audit logging.
- Generate checksums or digests to verify artifact integrity.
- Allow only trusted jobs to create artifacts used for production apply.
- Have the apply job verify metadata and digests before use.
- Never allow artifacts from pull requests or forks to become production plan artifacts.
- Never download an artifact of the same name from an unverified run.
- Treat plan files as sensitive data since they can hold configuration values or sensitive details.

Example flow:

~~~bash
terraform plan -out=tfplan
terraform show -no-color tfplan > tfplan-review.txt
sha256sum tfplan
~~~

Note: human-readable text for reviewers can still expose sensitive values depending on configuration and tooling. Protect both the binary plan file and the summary, and never publish them in logs or artifacts readable outside authorized repository members.

Apply should execute the exact reviewed plan when using a saved-plan workflow. If the plan expires, state changes, or configuration changes, generate a new plan and re-review. Never approve one plan and apply another.

## 11. Avoiding privileged workflows processing pull request code

A critical design flaw is using high-privilege triggers to execute code supplied by a pull request. For example, GitHub Actions `pull_request_target` runs in the base repository context and can access repository permissions or secrets. If the workflow checks out and executes code from the pull request head, untrusted code runs in a privileged context.

Principles:

- Never check out and run scripts, actions, or Terraform from a pull request in a job holding privileged secrets/credentials.
- Never use `pull_request_target` to directly execute contributor-supplied content.
- If a privileged trigger is needed for labeling or commenting, process only validated metadata; never execute pull request head code.
- Never pass repository write tokens or cloud tokens into scripts controlled by a pull request.
- Separate unprivileged check workflows from privileged deployment workflows.

Inspecting pull request metadata, posting comments, or updating statuses should use minimal token permissions. If a job needs write permissions to post feedback, isolate it from jobs executing untrusted code and pass only validated data.

## 12. Isolating runners and dependencies

Runners are part of the security boundary. Self-hosted runners can retain workspaces, caches, processes, token files, or credentials across jobs if not cleaned properly.

For untrusted code:

- Prefer ephemeral runners destroyed after a single job.
- Never run fork pull requests on runners with access to internal networks or production.
- Do not share filesystems, Docker sockets, or credential stores with privileged jobs.
- Wipe workspaces, caches, and temporary files after runs.
- Restrict network egress when tests do not require arbitrary Internet access.
- Pin third-party actions and modules by reviewed version or commit SHA.
- Verify `.terraform.lock.hcl`, provider checksums, and module sources.
- Never reuse caches that a pull request could poison inside production jobs.

IaC dependencies can execute code or alter plan outputs. When upgrading providers, modules, actions, or packages, review sources, permissions, versions, and changes. A trustworthy pipeline should never pull unpinned latest versions of dependencies and run them with a production role.

## 13. Reusable workflows and inherited permissions

Reusable workflows standardize processes but introduce another trust layer. Calling workflows can pass inputs, secrets, or permissions to called workflows; if a shared workflow is modified or referenced via a mutable branch, multiple repositories can be impacted.

When using reusable workflows:

- Pin external workflows by commit SHA or verified release version.
- Declare only necessary permissions in both caller and callee.
- Avoid `secrets: inherit` when passing all secrets is unnecessary.
- Never let a workflow accept arbitrary inputs and interpolate them into shell commands or privileged paths.
- Verify the caller repository, ref, and environment before granting production roles.
- Review reusable workflow changes with the same rigor as infrastructure deployment code.
- Record the workflow version used in deployment outputs.

A trusted central workflow reduces drift across projects, but provides no safety if it accepts untrusted code or artifacts from a caller.

## 14. Preventing production actions via comments, labels, and inputs

Some pipelines let users comment `apply`, add labels, or supply inputs to trigger deployments. Such mechanisms require strict controls:

- Accept commands only from authorized users or groups.
- Verify repository, pull request, branch, and review status.
- Never pass comment text directly into shell commands, Terraform arguments, or policy expressions.
- Never let contributor-applied labels unlock production roles.
- Bind approvals to a specific commit SHA and plan digest.
- Audit who requested, who approved, and which job executed.

If manual deployment triggers exist, use `workflow_dispatch` with restricted permissions, allowlist-validated inputs, and protected environments. Never treat a comment or label alone as sufficient trust evidence.

## 15. End-to-end production control workflow

A workflow can be implemented as follows:

1. Contributor opens a pull request.
2. An unprivileged pipeline runs format, lint, validate, unit tests, and policy checks.
3. Reviewers inspect IaC code, dependencies, workflows, backends, and policies.
4. Pull request merges only after meeting required checks and review rules.
5. Trusted pipeline runs from the commit on the protected branch.
6. Plan job receives a read-scoped identity and generates a saved plan in the target environment.
7. Plan is stored with commit SHA, environment, backend, and digest; reviewers inspect the action summary.
8. Protected environment requires approval from authorized reviewers.
9. Apply job receives the production role via an OIDC trust policy scoped by repository/ref/environment.
10. Job verifies its identity, validates the plan artifact, and applies the exact reviewed plan.
11. Pipeline verifies post-deployment state and stores audit evidence.
12. Session credentials expire; no long-lived keys are stored in repositories or runners.

If any step fails or source inputs change after review, the pipeline must halt and regenerate the plan rather than bypassing control gates.

## 16. Trust boundary review checklist

Before enabling production deployments, verify:

- [ ] Pull requests from forks receive no production secrets or production OIDC tokens.
- [ ] Jobs checking untrusted code hold no repository or cloud write permissions.
- [ ] Workflows never check out and run PR code inside privileged `pull_request_target` contexts.
- [ ] Production branches require reviews and status checks; bypasses are restricted.
- [ ] Workflow files, IaC, dependencies, and trust policies have appropriate code owners.
- [ ] Production environments enforce designated reviewers and branch restrictions.
- [ ] OIDC trust policies constrain issuer, audience, subject, and environment.
- [ ] Plan and apply use separate permissions or equivalent control gates.
- [ ] Plan artifacts are protected, bound to commit SHA, and digest-verified.
- [ ] Apply uses the exact reviewed plan; modified plans require re-review.
- [ ] Runners do not share credentials, workspaces, or untrusted caches with production jobs.
- [ ] Actions, providers, and modules are pinned and source-reviewed.
- [ ] Logs and artifacts do not leak state, tokens, or secrets.
- [ ] Audits can trace commit, pipeline run, approver, and cloud identity.

## 17. Responding when an untrusted pipeline receives production access

If a job from an untrusted source is found to have received production tokens or credentials:

1. Stop the workflow and block subsequent jobs using the same permission path.
2. Revoke or invalidate the trust relationship/role session per platform capabilities.
3. Identify the issuer, subject, audience, repository, commit, and token issuance time.
4. Inspect cloud, backend state, and repository audit logs to determine actions taken.
5. Check whether state, resources, policies, or secrets were read or modified.
6. Revoke or rotate any potentially exposed secrets.
7. Isolate the runner and inspect caches, workspaces, artifacts, and temporary files.
8. Fix trust policies, workflow triggers, permissions, and environment protections.
9. Regenerate plans from a trusted commit and verify infrastructure state before reopening deployments.

Do not simply delete logs or re-run the pipeline to erase traces of the incident. Preserve required forensic evidence per investigation policy while restricting access to sensitive data.

## 18. Design principles

- Treat all code from forks or unreviewed pull requests as untrusted input.
- Never grant production secrets, state access, or cloud tokens to jobs running untrusted code.
- Separate static checks, sandbox testing, production planning, and production apply into distinct permissioned steps.
- Protect branches, workflows, reusable workflows, dependencies, and policies as part of the deployment chain.
- Constrain OIDC trust by issuer, audience, repository, ref, and protected environment.
- Use environment approvals bound to specific commits and plans.
- Protect plan artifacts and verify provenance before apply.
- Use ephemeral runners, controlled caches, and least privilege.
- Never allow unauthenticated comments, labels, or inputs to unlock production privileges.
- Maintain comprehensive auditing and an incident response procedure for misissued credentials.

Preventing untrusted proposals from accessing production permissions requires controlling the entire CI/CD chain. When code, runners, tokens, artifacts, and approval gates are segmented by trust level, teams can accept contributions from broad sources while keeping production infrastructure changes inside an auditable, traceable process.
