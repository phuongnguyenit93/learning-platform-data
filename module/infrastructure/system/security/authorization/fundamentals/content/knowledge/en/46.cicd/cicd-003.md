# Environment Approval: Secure Environment Approvals in CI/CD

## 1. Lesson Objectives

In CI/CD, a change may pass build and tests yet still not be authorized for deployment to staging, production, or environments holding sensitive data. **Environment approval** is a control gate requiring an authorized person or group to review and accept a deployment into a protected environment before the pipeline continues.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, environment approval is a form of authorization control for **deployment and system-change actions**. It maps to the **subject – action – resource – context** model:

- **Subject:** approver, deployment requester, service account, or pipeline identity.
- **Action:** deploy a release, apply a migration, modify an IAM policy, release configuration, or roll back.
- **Resource:** target environment, application, cluster, subscription/project/account, or set of modified resources.
- **Context:** commit, artifact digest, test results, timestamp, risk level, ticket, actor, and environment state.

After this lesson, learners will be able to:

- Explain how an approval gate differs from passing build/test checks, authentication, and cloud IAM permissions.
- Design protected environments, approver groups, separation of duties, and risk-based approval rules.
- Bind approval decisions to the exact commit, artifact, configuration, environment, and expiration window.
- Protect workflows/pipelines from self-modification or gate bypasses, including from untrusted pull requests.
- Combine approvals with policy-as-code, workload identity federation, least-privilege deployment permissions, and auditing.
- Test cases of self-approval, swapping artifacts post-approval, expired approvals, bypasses, and wrong-environment deployments.

**Core principle:** allow a pipeline to execute a deployment action only when the right principal, right action, right environment, and right release have been verified and approved. Approval is part of authorization for changes; it does not replace runtime application authorization.

## 2. Where Does Approval Fit in the CI/CD Flow?

A pipeline typically has the following steps:

1. Receive changes from a repository or artifact source.
2. Build and test.
3. Scan dependencies, images, IaC, and policies.
4. Package an immutable artifact and generate provenance evidence.
5. Submit the release to the environment gate.
6. An authorized party reviews and approves or rejects.
7. The pipeline obtains an appropriately scoped deployment credential and releases the exact artifact.
8. Verify post-deployment, record audits, and monitor.

~~~mermaid
flowchart TD
    C[Commit / release request] --> B[Build + unit/integration tests]
    B --> S[Security scan + policy checks]
    S --> A[Immutable artifact + digest]
    A --> G{Environment approval}
    G -->|Reject / expired| X[Stop pipeline]
    G -->|Approve exact release| I[Obtain deployment identity]
    I --> D[Deploy to exact environment]
    D --> V[Smoke test / verify]
    V --> L[Audit + monitoring]
~~~

Approval sits **after enough information exists to evaluate the release** and **before granting the capability to deploy to the target environment**. If approval occurs before the build completes, the reviewer may not know the actual artifact, scan results, or final changes. If production credentials are provided to jobs prior to approval, another job could use those credentials to bypass the gate.

### 2.1. Approval Is Not a Build Pass

| Mechanism | What It Proves | What It Does Not Automatically Prove |
| --- | --- | --- |
| Build succeeded | Code can compile/package per pipeline | Release is permitted in production |
| Automated tests pass | Executed tests met expectations | Zero remaining risk or owner acceptance |
| Security/policy scan pass | No violations detected under executed rulesets | All changes are business-appropriate and have accountable ownership |
| Environment approval | Authorized principal accepted the release within described scope | Artifact wasn't altered post-approval or runtime permissions are correct |
| Cloud IAM permission | Deployment identity is allowed to call certain cloud APIs | Requester was approved for this specific release |
| Runtime authorization | Users/services may operate on data per application policy | Pipeline is allowed to modify production |

These mechanisms complement one another. A production release requires automated checks, proper approval, constrained deployment credentials, and post-deployment verification.

### 2.2. Approval Is a Contextual Decision

An approval request should display at a minimum:

| Attribute | Example |
| --- | --- |
| Requester | `alice@example.internal` |
| Action | `deploy` or `apply_database_migration` |
| Target environment | `production` |
| Application/service | `documents-api` |
| Commit | Full SHA of the built source |
| Artifact | Image/package digest |
| Configuration | Digest or version of manifests/IaC |
| Evidence | Links to tests, scans, SBOM, provenance, and change ticket |
| Risk | IAM, schema, data, or downtime impact |
| Validity window | Approval valid only within a defined deployment window |

If a request simply says "Deploy now?" without identifying the artifact and environment, reviewers cannot easily tell what exactly they are authorizing.

## 3. Subject, Action, Resource, and Context of Approval

| Authorization Component | Application in CI/CD |
| --- | --- |
| **Subject** | Release submitter, approver group, pipeline/job identity, deployment service account |
| **Action** | `deploy`, `promote`, `rollback`, `apply_migration`, `change_iam_policy` |
| **Resource** | `staging`/`production` environment, application, cluster, project, subscription, account, or resource scope |
| **Context** | Commit SHA, artifact digest, branch/tag, scan status, ticket, timestamp, author/approver, risk level |

**RBAC:** only groups like `production-approvers` or `security-reviewers` are permitted to approve certain change types. Roles must bind to specific environments and actions; members of the developer group are not automatically permitted to approve production.

**ABAC:** may require the approver to belong to operations, the release to reference an approved ticket, the branch to be a protected branch, scans to have no findings exceeding thresholds, the artifact to be built from a reviewed commit, and the deployment time to fall within a maintenance window.

**Separation of duties:** the change author cannot self-approve their own change when policy requires independence. Changes affecting IAM, secrets, encryption, or security controls may require an additional security/platform reviewer.

**Least privilege:** approvers can only approve releases into their assigned environments; pipeline identities can only deploy the necessary resource types. Approvers do not necessarily need cloud admin credentials, and deployment identities do not need permission to manage approver group membership.

### 3.1. Risk-Based Approval Matrix

This is an illustrative policy; organizations should tailor it to criticality and change processes:

| Change Type | Automated Checks | Approver(s) | Additional Conditions |
| --- | --- | --- | --- |
| Routine staging deploy | Unit, integration, basic scans | Can be automated per policy | Artifact built from protected branch |
| Application production deploy | Tests, scans, provenance, smoke plan | Independent release approver | Fixed commit and digest |
| Risky database migration | Migration test, backup/rollback plan | Service owner + DBA/Platform | Confirm window and compatibility |
| IAM or trust policy change | Policy lint, privilege escalation analysis | Security/IAM reviewer | Diff effective permissions and duration |
| Secrets/encryption change | Secret/config validation | Security/platform approver | Rotation and rollback plan |
| Emergency rollback | Known-good artifact, health check | Incident commander or emergency approver | Log reason, duration, and post-mortem review |

Not every change requires the same number of reviewers. The goal is to align independence and evidence with actual risk rather than turning approval into rubber-stamping.

## 4. Protecting Environments and Approvers

### 4.1. Protected Environment

A protected environment should have:

- A list of authorized approvers or groups.
- Rules for minimum reviewer count and separation of duties as needed.
- Wait timers or deployment windows when appropriate.
- Required checks: build, tests, security scans, policy checks, artifact provenance.
- Secrets and deployment credentials available only to jobs that have passed the gate.
- Rules for rejection, cancellation, or expiration of approvals.
- Auditing of who requested, who approved/rejected, when, and for which release.

Naming and level of support vary across GitHub Environments, GitLab protected environments, Azure DevOps approvals/checks, and other CI/CD systems. Inspect the platform's actual capabilities, gate configuration admin permissions, and bypass cases; never assume a UI toggle protects every workflow.

### 4.2. Who Can Modify the Gate?

An often-overlooked risk is a developer who cannot self-approve production yet can edit the workflow to remove the approval step. Therefore, protect both **the pipeline definition and the environment**:

1. Protect branches containing workflows, pipeline templates, IaC, and policies.
2. Require independent review for changes to files controlling releases, roles, and environments.
3. Prevent untrusted pull requests from running jobs with access to production secrets.
4. Administer environment/approver lists via a narrow admin group, audit changes, and review periodically.
5. If the platform permits bypasses, restrict who can bypass and require justification/audits; never let bypasses become the normal release path.

### 4.3. Approvals Must Bind to Immutable Artifacts

Suppose a reviewer inspects image `documents-api:release-42`, but that tag is overwritten after approval. The pipeline could deploy an image different from the one approved.

Therefore:

- Build the artifact once and promote the same artifact across environments.
- Use immutable digests (such as image digests), not solely mutable tags.
- Bind the approval to commit SHA, artifact digest, configuration, and target environment.
- If the artifact, config, migration, or target environment changes after approval, require re-evaluation/re-approval per policy.
- Verify signatures/provenance and build source; protect the registry and artifact write permissions.

~~~mermaid
flowchart LR
    SRC[Protected commit] --> BUILD[Build once]
    BUILD --> DIGEST[Image/package digest]
    DIGEST --> TEST[Tests + scans + provenance]
    TEST --> STAGE[Promote digest to staging]
    STAGE --> VERIFY[Staging verification]
    VERIFY --> APPROVE[Production approval binds digest + environment]
    APPROVE --> PROD[Promote same digest to production]
~~~

Approval is meaningful only if the system ensures the job executes the exact artifact and configuration accepted. If material changes occur after approval, the old approval no longer represents the new content.

## 5. Issuing Deployment Identity After Approval

Pipelines need credentials to deploy, but production credentials should not exist in every job. A good model is **test jobs having no production permissions**, while deployment jobs receive an identity only after passing the gate.

~~~mermaid
sequenceDiagram
    participant P as Pipeline
    participant G as Environment gate
    participant H as Human approver
    participant ID as Identity provider / STS
    participant C as Cloud API
    P->>P: Build, test, scan, produce artifact digest
    P->>G: Request deploy digest to production
    G->>H: Display release, diff, evidence
    H-->>G: Approve or reject
    alt Approved and still valid
        G-->>P: Allow deployment job to proceed
        P->>ID: Exchange identity under constrained trust
        ID-->>P: Temporary, narrowly scoped credential
        P->>C: Deploy exact artifact and resources
        C-->>P: Outcome
    else Rejected or expired
        G-->>P: Halt pipeline
    end
~~~

**Workload identity federation** lets a pipeline exchange a CI provider's identity token for temporary cloud credentials, avoiding long-lived access keys. Trust policies should bind issuer, audience, repository/project, branch, workflow/environment, and subject claims as supported by the provider.

Approval should not be represented by a client-submitted boolean (`approved=true`) that the backend blindly trusts. The gate must be verified by the CI/CD system or a trusted service; the deployment job proceeds only upon receiving valid approval status tied to the specific release.

### 5.1. Distinguishing Approvers from Deployment Principals

| Principal | Responsibility | Permissions They Should Have |
| --- | --- | --- |
| Release requester | Propose release | Create requests; cannot issue production credentials for themselves |
| Human approver | Review and approve/reject | Decision authority within assigned environments |
| CI orchestration identity | Orchestrate jobs | Read gate status and launch jobs per policy |
| Deployment workload identity | Call cloud APIs to deploy | Only permissions needed for corresponding app/resource/environment |
| Runtime application identity | Serve production requests | Separate runtime permissions; no deploy permissions |

Do not reuse the deployment identity as the runtime identity if they require different permissions. The runtime API may need to read objects/secrets; the deployment job may need to update services, images, or configurations. Merging the two increases the blast radius if either credential leaks.

## 6. Secure Approval Workflow

### 6.1. Before Submitting a Request

The pipeline automatically collects:

- Commit SHA and source branch/tag.
- Artifact digest, signatures, and provenance.
- Test results, security scans, dependency/SBOM, and IaC policies.
- Change list, migrations, IAM diffs, and expected impact.
- Target environment, deployment window, and rollback plan.
- Ticket/change record and accountable owner.

Evidence must be stored in a controlled, traceable location tied to the exact release. Do not just link to a generic build page that could point to a different run.

### 6.2. When the Approver Reviews

The approver should answer:

1. Do I hold the right role and scope to approve for this environment?
2. Do the commit, artifact digest, and configuration match the reviewed/tested version?
3. Have required checks completed and were findings handled per policy?
4. Does the change impact IAM, secrets, network, encryption, databases, or tenant boundaries?
5. Is there a rollback/backup plan and an accountable owner if deployment fails?
6. Does the deployment timing fit the maintenance window and service state?

If evidence is missing, the approver rejects or requests more information; never approve based solely on a release name or a chat message saying "tested."

### 6.3. After Approval

- The gate records the decision, approver, timestamp, release identity, and reason.
- The pipeline verifies the approval is still valid and matches the environment and digest.
- The job obtains a temporary credential after the gate; the credential has only the needed deployment permissions.
- The job verifies target resources before mutating them.
- Post-deploy, run smoke/health checks and record results.
- If rollback is needed, rollback is also a policy-governed action; a dedicated emergency flow with auditing and post-review may apply.

### 6.4. Time-Bound and Invalidatable Approvals

Approvals should bind to a **deployment window**. An approval from last week should not automatically remain valid if artifacts, configurations, incident states, or policies have changed.

Define:

- Approval TTL/usage window.
- Invalidation triggers: changed digest/config, branch deleted/retracted, new scan findings, active environment incident, or closed ticket.
- Whether a single approval can be used across multiple deployment retries.
- Which known-good artifacts are eligible for rollback and who may approve it.
- Re-approval procedures when a pipeline pauses for too long.

## 7. Conceptual Pipeline Configuration Example

The following YAML illustrates **general logic**, not syntax runnable verbatim on every CI provider. Each platform has its own ways of declaring protected environments, required reviewers, approval checks, secret scopes, and identity federation.

~~~yaml
pipeline:
  build:
    permissions:
      repository: read
    steps:
      - checkout_protected_commit
      - build_artifact
      - run_tests
      - scan_dependencies_and_iac
      - publish_immutable_artifact
      - record_digest_and_provenance

  deploy_staging:
    needs: [build]
    environment: staging
    identity: staging-deployer
    steps:
      - verify_artifact_digest
      - deploy
      - smoke_test

  deploy_production:
    needs: [build, deploy_staging]
    environment:
      name: production
      required_approval: production-approvers
      approval_ttl: 2h
      bind_to:
        - commit_sha
        - artifact_digest
        - config_digest
        - environment
    identity: production-deployer
    steps:
      - verify_approval_is_current
      - verify_artifact_provenance
      - obtain_short_lived_deployment_identity
      - deploy_same_digest
      - verify_health
~~~

Key points are that **build/test jobs have no production permissions**, staging and production have separate identities, the production job depends on approval, and digest/provenance are re-verified before deployment. If a provider does not support binding approval to digests declaratively as shown above, design an authoritative gate/service or equivalent promotion mechanism; do not assume `environment: production` protects all workflows by itself.

## 8. Common Approval Mistakes

| Mistake | Why It Is Dangerous | Prevention |
| --- | --- | --- |
| Author self-approves change | Lacks separation of duties | Mandate independent approvers for appropriate environments/risks |
| Approval tied only to tag name | Tags can be overwritten | Bind immutable digests and provenance |
| Workflow can be edited to skip gate | Pipeline author removes controls | Protected branches, pipeline reviews, separate gate admin rights |
| Production secrets available in build job | Unapproved jobs can deploy | Issue secrets/identities only after the gate |
| Approver group too broad | Unaccountable parties can grant access | Scope groups by environment and action; review membership regularly |
| Approvals never expire | Stale releases can deploy in changed contexts | Enforce TTLs and invalidation rules |
| Unaudited bypasses | Unknown who bypassed and why | Restrict bypasses, require reason, log and audit afterward |
| One approval valid for all environments | Risk of deploying to staging/production by mistake | Bind approval to specific environment |
| Pipeline identity has admin permissions | Compromised workflow impacts entire cloud | Least privilege, separate deploy/runtime, resource scoping |
| Trusting client-sent `approved` boolean | Approval state can be spoofed | Verify gate state from a trusted source |
| Untrusted pull requests read secrets | Attacker-controlled code steals credentials | Never grant secrets/privileged runners to untrusted jobs |
| Testing only the approval UI | Fails to prove real jobs are blocked | Test pipeline execution and cloud APIs with real principals in sandbox |

**Emergency bypass:** occasionally a rollback or hotfix must skip a normal step. Emergency paths must have designated principals, constrained actions/resources, mandatory justification, tamper-resistant audits, and post-review within a defined deadline. Never use a shared admin account or a pipeline variable to disable all approvals.

## 9. Testing Authorization for Environment Approvals

Testing does not stop at confirming an Approve button renders on screen. You must prove a pipeline/job **cannot execute a deployment action** when unapproved or when approval is no longer valid.

### 9.1. Test Matrix

| Case | Expectation |
| --- | --- |
| Valid release, checks pass, approver in right group | Pipeline proceeds to deployment |
| Missing approval | Production job does not run; no production credentials |
| Approver outside group/scope | Approval rejected |
| Requester self-approves when policy forbids | Rejected |
| Staging approval used for production | Rejected |
| Artifact digest changes after approval | Approval invalidated or requires re-approval |
| Config/IaC digest changes | Requires re-evaluation/re-approval per policy |
| Approval TTL expires | Job cannot deploy |
| Security scan or required check fails | Gate blocks progression |
| Pull request edits workflow to remove gate | Protected pipeline review/policy blocks change |
| Build job attempts to read production secret | No permission/secret in job |
| Workload identity uses wrong repository/audience | Federation/trust rejects |
| Deployment identity attempts to grant admin role | Cloud IAM denies |
| Valid emergency bypass | Only constrained actions permitted; reason and audit logged |
| Deploy exact digest to exact environment | Succeeds; audit links release and actor |

### 9.2. Three-Layer Testing

**Layer 1 – Policy/configuration:** verify branch protection, environment approver lists, workflow permissions, secret scopes, IaC policies, and trust federation. Detect out-of-band gate changes.

**Layer 2 – Pipeline integration:** run test pipelines with different requester/approver principals; verify jobs block or proceed per state. Alter artifact/config after approval to test whether the gate catches it.

**Layer 3 – Cloud enforcement:** use a real deployment identity in a sandbox to attempt both required actions and out-of-scope actions. Verify role assignments/policies prevent the pipeline from escalating its own privileges and prevent jobs from deploying to other environments.

### 9.3. Testing for No Side Effects

When an approval is rejected or expired, assert:

- No new deployment or migration runs.
- No unexpected resources are created or altered.
- No production credentials are issued to unapproved jobs.
- No successful release record is created.
- Appropriate DENY/REJECT/EXPIRED audit events and correlation IDs exist.

For ALLOW tests, verify the exact digest, exact environment, exact principal, and exact resources were modified. Merely asserting a green pipeline is insufficient.

## 10. Audit and Approval Evidence

An approval event should store at a minimum:

| Field | Purpose |
| --- | --- |
| Approval ID | Identify the decision |
| Requester / approver identity | Who proposed and who decided |
| Action / environment | Action and approved scope |
| Commit SHA / artifact digest / config digest | Approved release content |
| Required checks and outcomes | Pre-approval evidence |
| Decision / reason | Approve, reject, expire, or bypass with reason |
| Timestamp / expiry | Timing and validity |
| Pipeline run / deployment ID | Link to actual execution |
| Policy/gate version | Applied approval rules |

Audits must have access controls, retention periods, queryability, and tamper-protection. Never record access tokens, private keys, secret values, or unnecessary sensitive data in approval descriptions/logs.

During investigations, connect the evidence chain:

~~~text
Commit SHA
  -> Build run + test/scan
  -> Artifact digest + provenance
  -> Approval ID + approver + environment
  -> Deployment job + workload identity
  -> Cloud audit events + resource changes
  -> Post-deploy health result
~~~

This answers not only "who clicked approve?" but also "which version did they approve, which job deployed it, which identity called the cloud API, and which resources actually changed?"

## 11. Practice Lab: Designing Approval for Production

**Context:** a document management API is built from a repository, packaged as a container image, and deployed to staging/production. The pipeline has permissions to update the service and several cloud resources. IAM policy changes and database migrations are considered high risk.

Tasks:

1. Define requester, approver, pipeline identity, and deployment identity; separate approver roles from cloud API call permissions.
2. Design the `production` protected environment: approver groups, separation of duties, required checks, expiry, and emergency bypass.
3. Protect workflow definitions, IaC, policies, and branches; define who may modify the approver list.
4. Build the artifact once, record digest/provenance, and promote the same digest through staging then production.
5. Issue production workload identity only after valid approval; bind trust to repository/project, branch, environment, and appropriate audience.
6. Write a matrix of at least 12 tests, including self-approval, wrong approver, expired approval, changed digest, changed environment, bypass, and privilege escalation.
7. Run the pipeline in a sandbox; verify rejected requests yield no credential/deployment side effects and valid approvals deploy only the exact artifact.
8. Collect audit events from request to cloud resource changes; trace a release using Approval ID and digest.

**Passing criteria:** approval binds to the right person, action, environment, and artifact; unapproved jobs cannot obtain production credentials; the pipeline cannot remove its own gate; artifact/config changes force re-evaluation; bypasses are restricted and audited; cloud IAM of the deployment identity does not exceed deployment needs.

### Self-Check Questions

**1. If build and security scans all pass, can we auto-deploy to production?** Only if organizational policy allows that flow. If the environment requires human approval, passing checks do not substitute for an approver's decision.

**2. Why bind approval to an artifact digest instead of a tag?** Tags can have their contents overwritten; digests pinpoint the exact artifact reviewed and deployed.

**3. Do approvers need cloud admin permissions?** No. They need release decision authority within their assigned scope; a separate deployment identity executes cloud actions with least privilege.

**4. Can a staging approval be reused for production?** No if policy requires per-environment approval; the decision scope must match the target.

**5. Why protect workflow files?** Because someone able to edit the pipeline to drop the gate, inject secrets, or swap deployment identities can bypass the approval workflow itself.

**6. What if an approval expires while the pipeline is still waiting?** The gate must re-verify validity before issuing credentials/deploying; do not rely on a past approved state.

## 12. Key Takeaways

**Environment approval** is an authorization decision for releasing into a specific environment. That decision must have an authorized subject, explicit action and resource, complete context, test evidence, bounded validity, and auditing. Protecting the environment alone is insufficient if workflows can be edited to remove the gate or if production credentials exist prior to approval. Combine protected pipelines, separation of duties, immutable artifacts, short-lived workload identities, least privilege, and real execution testing. Whenever the release or context changes, re-evaluate the approval decision.

### References

- [GitHub Actions — Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
- [GitLab — Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [Azure DevOps — Approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals)
- [SLSA — Provenance](https://slsa.dev/spec/v1.0/provenance)
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
