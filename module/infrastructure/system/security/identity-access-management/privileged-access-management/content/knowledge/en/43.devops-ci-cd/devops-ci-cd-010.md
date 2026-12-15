# Do Not Store Admin Keys in CI Variables

## 1. Lesson Objectives

A pipeline can automatically build, test, and deploy applications without holding standing administrative keys. Sound design begins with the question: **which operation does this job need to perform, on which resources, for how long, and based on what identity evidence?**

Within Privileged Access Management (PAM), CI/CD must be treated as a workload capable of holding sensitive privileges. Runners execute code, fetch dependencies, call infrastructure APIs, and sometimes touch production. When a pipeline holds long-lived admin keys, anything compromising the job's execution context can become a path to administrative privilege.

After this lesson, learners will be able to:

- Identify privileged keys and tokens stored in CI/CD variable stores.
- Distinguish masking secret values from controlling privilege to use secrets.
- Design short-lived privilege issuance paths based on workload identity.
- Separate build, artifact publishing, and deploy into distinct privilege domains.
- Migrate off static keys incrementally with verification, evidence, and safe stop plans.
- Handle cases where target systems do not yet support federated identity.

This lesson focuses on vendor-neutral principles and designs. Illustrative role names, policies, and config fields must be mapped to actual mechanisms of the target deployment platform.

## 2. What Is an "Admin Key in a CI Variable"?

A CI variable is a value supplied by the CI system to a pipeline or job. Depending on the platform, variables may be configured at organization, group, project, environment, or single-run scope. Some values are flagged as secret, masked, or protected.

"Admin key" is a general term for credentials holding administrative privileges or capable of creating administrative privileges, such as:

- Cloud account access keys holding near-full subscription, project, or account rights.
- API tokens capable of creating users, modifying IAM, minting tokens, or granting additional roles.
- SSH private keys logging in as root or accounts with broad sudo rights.
- Database credentials capable of managing users and broadly reading sensitive data.
- Cluster admin tokens or kubeconfigs carrying high-privilege identities.
- Vault credentials capable of reading most secrets, altering policies, or issuing new credentials.
- Admin tokens for the CI/CD platform itself, able to modify variables and environment protection settings.

Variable names do not determine risk level. A variable named `DEPLOY_TOKEN` may still hold administrative credentials. Conversely, a variable named `ADMIN_TOKEN` might already have narrowed permissions. Inspect **effective privileges and privilege-expansion capabilities**, rather than merely reading labels.

Example of a problematic configuration:

~~~yaml
# Illustrates a design needing replacement, not a configuration to use.
ci_variables:
  CLOUD_ADMIN_KEY: "<long-lived administrative credential>"
  DATABASE_ADMIN_PASSWORD: "<production admin password>"

deploy_job:
  receives:
    - CLOUD_ADMIN_KEY
    - DATABASE_ADMIN_PASSWORD
  actions:
    - build
    - run_tests
    - change_infrastructure
    - deploy_production
~~~

This design bundles excessive privileges into a single place executing diverse code. A build dependency, test script, or pipeline edit can reach privileges needed only for a narrow slice of the deploy step.

**Core principle:** do not use CI variable stores to hold standing administrative credentials for convenient retrieval on every run.

## 3. What Do Secret Variables Protect, and What Do They Not Protect?

Secret storage and log masking remain useful. They reduce value exposure via UIs, backing stores, or platform-supported log streams. However, they do not make code running inside a job trustworthy.

Three control layers must be distinguished:

| Control Layer | Question Addressed | Limitations to Remember |
|---|---|---|
| Secret storage | Who can read or edit stored values? | Credentials still must be handed to some component at time of use |
| Log value masking | Which outputs might expose the value? | Does not stop jobs from using credentials to call unauthorized APIs |
| Target-system authorization | What can the credential do, where, and when? | Effective only when policy, trust, and credential lifecycle are designed properly |

If a job is permitted to receive a secret, code executing inside the job can use that secret, even when the UI hides the value from users. Attackers do not necessarily need to copy the credential out; calling APIs directly from the runner also causes impact.

Flags like `masked`, `protected`, and `environment-scoped` carry platform-specific semantics. Never infer that one flag automatically delivers run-source authentication, production approval, untrusted PR blocking, and session revocation.

Encryption at rest also cannot solve compromise of a legitimate job. Once a secret is decrypted for use, the storage mechanism has finished its job; remaining risk belongs to privileges and execution context trustworthiness.

## 4. Path from Pipeline to Administrative Privilege

A common risk chain looks like:

~~~text
Untrusted code or configuration
            |
            v
Job runs on runner able to receive secrets
            |
            v
Valid administrative credential
            |
            v
Modify IAM / read secrets / alter infrastructure / access data
            |
            v
Create persistent access paths surviving after job ends
~~~

Untrusted code sources are not limited to external pull requests. They can come from compromised developer accounts, third-party dependencies, actions, plugins, runtime-fetched scripts, swapped artifacts, or compromised shared runners.

Another path is editing the pipeline definition itself to request privileges within an otherwise trusted job. Therefore, protecting application branches while leaving workflow configurations or shared pipeline templates freely editable still leaves privilege paths open.

Blast radius does not end at the deployed resource. If the credential can alter IAM, mint new keys, or assign roles to other identities, an attacker can create privileges outlasting the initial credential. That is why PAM must evaluate both **direct privileges** and **indirect privilege-creation capability**.

## 5. Target Design: Pipelines Request Privileges Per Task

The target design separates run identity from credentials used against target resources:

~~~text
Eligible CI Job
    |
    | 1. Obtain short-lived workload identity evidence
    v
CI Identity Issuer
    |
    | 2. Signed token with run-origin claims
    v
Identity Exchange Service / PAM Broker / Vault
    |
    | 3. Verify issuer, audience, run origin, and policy
    | 4. Map to exact permitted role
    v
Short-lived credential or access session
    |
    | 5. Perform operation within restricted scope
    v
Deployment API / Target resource
~~~

Identity evidence may be an OIDC token issued by the CI platform to the job, or an equivalent workload identity mechanism. Target services may support direct federation; some architectures use a broker or vault as intermediary.

Administrative credentials must not simply be moved from a CI variable to another location and handed back intact to the job. The goal is for the job to receive **narrow, short-lived privileges**, or only be allowed to request a constrained operation without ever receiving the underlying administrative credential.

Desired properties:

1. No static admin keys in normal job contexts.
2. Identity binds to run origin and intended purpose.
3. Roles are determined by granting-side policy, not self-declared as admin by the job.
4. Effective privileges suffice only for approved operations.
5. Credentials have lifetimes suited to the task.
6. Every privilege grant and usage leaves correlated evidence.
7. Mechanisms exist to block new grants and handle active sessions when incidents occur.

JIT applies at grant time: jobs receive privileges only upon reaching the step needing them. JEA applies at execution scope: even after receiving privileges, jobs may perform only the necessary set of operations.

## 6. Separating Privileges Across Build, Publish, and Deploy

Do not use one shared identity across the whole pipeline. Stages carry different trust levels and privilege requirements.

| Stage | Legitimate Needs | Privileges Usually Unneeded |
|---|---|---|
| Build and test | Read code, fetch dependencies via allowed sources, record test results | Administer production, edit IAM, read production secrets |
| Publish artifact | Write into exact artifact repository or namespace | Modify production resources, org-wide registry admin |
| Deploy staging | Update staging application within granted scope | Access production, assign roles to itself |
| Deploy production | Deploy locked artifact to exact production app | Create new admins, edit trust policies, read all secrets |
| Data migration | Apply approved changes on exact database | Administer users or other databases unless required |
| Privilege bootstrap | Create or update authorization configs via separate process | Become default privilege on every routine deploy |

An application deploy pipeline does not inherently need platform-wide administrative privileges. If current deploy operations demand admin rights, identify exactly which API causes that requirement. Separating bootstrap or IAM changes from routine deployment may be necessary.

Permission to "create any resource" can also be dangerous if it allows creating workloads carrying privileged identities, attaching roles to new resources, or accessing another environment's data. Constraining resource names is insufficient if the job can attach an overly broad execution role.

### Example with a Java Service

A payment service is packaged as a container. The pipeline can split into:

- Build job runs tests and builds the image, holding no production identity.
- Publish job pushes images only to the payment service's artifact repository.
- Staging deploy job updates only staging workloads for that service.
- Production deploy job updates only production workloads using approved image digests.
- Migration job, if needed, uses a separate identity scoped to the exact schema and runs within a defined window.

There is no reason for a Java unit-test job to hold production database admin passwords merely because it sits in the same pipeline.

## 7. Trust Constraints: Authenticate the Exact Job, Not Just the Provider

Eliminating static keys while accepting any token from the CI platform trades one risk for another. Token receivers must validate tokens and explicitly decide which workloads may exchange them for privileges.

Checks include:

- **Issuer:** identity issuer belongs to trusted set.
- **Signature and algorithm:** verify using pre-configured trusted keys and algorithms; never rely solely on info supplied inside an untrusted token.
- **Audience:** token was issued for the intended consumer or exchange service.
- **Expiration:** token remains valid; enforce time validation per verifier mechanisms.
- **Run-origin identity:** organization, project, or repository strictly within scope.
- **Execution context:** workflow, event type, ref, environment, or equivalent attributes genuinely attested by the platform.
- **Target role:** map solely to roles permitted by policy.

Claim names and condition representations vary across platforms. Some systems pack details into `subject`; others provide dedicated claims. Never copy a subject pattern from another environment without checking actual tokens and verifier documentation.

Crucially, a string self-set by a script like `environment=production` is not production evidence. Decisions must rest on attributes attested by trusted sources and controls enforced outside the job's arbitrary control.

### Conceptual Policy Template

~~~yaml
# Pseudocode describing security requirements; not a product schema.
identity_exchange_policy:
  issuer: "<trusted configured CI issuer>"
  audience: "<intended exchanger audience>"
  source:
    project_id: "<permitted project identifier>"
    workflow_identity: "<controlled deployment workflow>"
    event_class: "<permitted deployment event class>"
    ref: "<protected and verified ref>"
    environment: "<environment with independent protection>"
  target_role: "<production payment app deploy role>"
  privilege:
    resource_scope: "<exact application and environment>"
    allowed_operations:
      - "<update application version>"
      - "<read deployment status>"
    iam_mutation: false
    secret_administration: false
  lifetime:
    maximum_session: "<duration sufficient for job>"
  audit:
    require_run_correlation: true
~~~

This policy must be translated into conditions actually supported and enforced by real products. Lines like `iam_mutation: false` or `environment` create no protection if they exist only in documentation.

If a required condition cannot be verified by the mechanism in use, do not treat it as satisfied. Add another control layer or narrow the privilege-grant design.

## 8. Pull Requests, Protected Branches, and Production Environments

A pipeline routinely handles both untrusted code and accepted code. These two groups must never share the same path to production privileges.

Basic model:

~~~text
Unapproved pull request
        |
        v
Build / test in restricted environment
        |
        v
Review and merge under source control
        |
        v
Build or verify artifact from permitted source
        |
        v
Environment and specific artifact approval
        |
        v
Grant short-lived production deploy privilege
~~~

Never automatically run pull request scripts inside a job holding secrets or able to request production deploy tokens. Pay special attention to cases where a workflow holds trusted context yet checks out or executes code supplied by untrusted parties.

Supporting controls include:

- Protect changes to workflow configs, templates, and deployment scripts.
- Place production approvals at a layer that cannot be bypassed by editing one script line in a job.
- Restrict who can alter trust policies and deploy role permissions.
- Bind approved artifacts by digest or equivalent immutable identifier.
- Ensure deployed artifacts have verifiable linkage to allowed run origins.
- Separate runners or execution domains when trust levels differ.

Branch protection is only one piece. If people able to edit workflows can also loosen environment protections and self-approve production, separation of duties may fall short.

## 9. Short-Lived Privileges Do Not Replace Least Privilege

Short-lived credentials reduce how long a stolen credential remains usable. They do not block dangerous actions while the credential stays valid.

For instance, an admin session lasting eight minutes still suffices to create new admin users, read secrets, or alter trust. Privileges created by those actions can outlast eight minutes.

Thus combine:

- TTL short enough and suited to job duration.
- Operation and resource limits.
- Blocking or controlling self-escalation paths.
- Restricting reissuance, renewal, and pivoting to other roles.
- Monitoring usage outside intended purposes.
- Mechanisms to block new grants and handle active sessions.

Do not make TTL vastly longer merely so a stalled job keeps running. Split work into stages or require conditional re-issuance. If re-issuance is allowed, ensure the job still satisfies trust and cannot renew infinitely.

CI identity token lifetimes, target credential lifetimes, and application session lifetimes may differ. Account for each separately when designing revocation.

## 10. Illustrative Keyless Deploy Flow

Below is pseudocode depicting sequence. It makes no real API calls and defines no runnable pipeline syntax.

~~~text
deploy_production(run):
    require run.source_is_allowed
    require run.workflow_is_allowed
    require production_approval_matches(run.artifact_digest)

    identity = CI.obtain_workload_identity(
        audience = EXPECTED_EXCHANGE_AUDIENCE
    )

    session = BROKER.exchange(
        identity = identity,
        requested_role = PAYMENT_PRODUCTION_DEPLOY_ROLE,
        correlation_id = run.id
    )
    # Broker independently validates token and selects role.
    # Never trust self-declared attributes submitted by the job.

    try:
        TARGET.deploy(
            resource = PAYMENT_PRODUCTION_APPLICATION,
            artifact_digest = run.artifact_digest,
            session = session
        )
        TARGET.wait_for_result_with_timeout()
    finally:
        discard_local_session_material()
        release_or_revoke_lease_if_supported()

    AUDIT.record_non_secret_result(
        run_id = run.id,
        artifact_digest = run.artifact_digest,
        target = PAYMENT_PRODUCTION_APPLICATION,
        outcome = deployment_result
    )
~~~

In real implementations, tokens and session material must never be printed to logs, placed in artifacts, written to caches, or saved into CI variables for future runs. If tooling mandates credential files, files require restricted permissions, suitable temp directories, and cleanup on completion.

Deleting local files does not automatically revoke copied credentials. Similarly, closing a job or runner does not guarantee all target-system sessions have expired. Service-side revocation and lease handling must follow actual system mechanisms.

## 11. Protecting Runners and Credential Transport Paths

Workload identity authenticates run origin; it does not prove all code inside the runner is benign. Compromised runners can use valid tokens immediately during job execution.

Areas to design:

### 11.1. Isolate Execution Environments

Avoid letting low-trust jobs share environments with production jobs in ways allowing cross-reading of files, caches, processes, or sockets. For self-hosted runners, evaluate underlying machine credentials, service accounts, OS permissions, and attached mounts.

Runners must never carry baseline host privileges broader than what the pipeline attempts to govern. If production roles are narrowed yet runners still reach admin cloud identities via host metadata, jobs can bypass the broker.

### 11.2. Control Dependencies and Extensions

External actions, plugins, or scripts execute within the privileged context. Restrict them during privileged stages, govern sources and versions, and review changes.

Pinning versions or digests reduces unexpected changes, yet is not absolute proof of content safety.

### 11.3. Control Outputs and Auxiliary Storage

Never put credentials into:

- Debug logs, shell tracing, or error messages.
- Config files uploaded alongside artifacts.
- Build caches or dependency caches.
- Published container images, build layers, or packages.
- Output variables passed to other jobs outside designed grant paths.
- Downloadable test reports or diagnostic bundles.

When recording evidence, record session IDs, roles, run IDs, and outcomes. Never log full tokens or secret values.

### 11.4. Restrict Network Paths

Where feasible, privileged jobs should reach only required services. Network controls reduce exfiltration and unintended access paths, yet do not replace authorization: a job can still abuse legitimate APIs it is permitted to call.

## 12. When Target Systems Do Not Yet Support Federation

Not every service accepts workload identities or issues dynamic credentials. Transitional approaches can be used, provided residual risks are explicit.

| Option | How Privilege Is Implemented | Points to Control |
|---|---|---|
| Dynamic credentials via vault | Job authenticates via workload identity to receive short-lived credentials | Vault policies, target permissions, leases, and revocation |
| Broker executes operation | Job requests operation; broker holds underlying credentials | APIs must constrain parameters and actions, not become an arbitrary admin proxy |
| Narrow static service credentials | Stored in vault, delivered only to eligible jobs at time of use | Rotation, privilege scope, usage trails, and exception expiry |
| Emergency admin session | Approved and granted via separate break-glass path | Accountable owner, validity duration, evidence recording, post-use review |

Moving an admin key from CI variables into a vault and letting any job read it only partially improves storage. It does not eliminate standing privileges or credential blast radius.

If temporary use of static credentials is unavoidable:

1. Use separate service accounts per application and environment.
2. Strip unnecessary administrative privileges.
3. Restrict which jobs and identities may retrieve the credential.
4. Inject only at the step needing it, avoiding exposure across the whole pipeline.
5. Define rotation schedules and non-disruptive replacement procedures.
6. Monitor usage activity and assign an exception owner.
7. Set a review date to reassess migration to short-lived identities.

High-privilege bootstrap credentials, if still needed, must be governed as separate privileged assets. Never make them default variables in application pipelines.

## 13. Roadmap for Eliminating Existing Admin Keys

### Step 1 — Inventory by Effective Privilege

List credentials used by pipelines and identify:

- Where declared, inherited, and which environments can receive them.
- Which jobs actually use them.
- Corresponding accounts, roles, and effective privileges.
- Accessible resources and data.
- Capability to create new credentials or edit privilege configs.
- Owners, expiration, and last rotation.
- Jobs still able to fetch credentials via runners or config files.

Never copy secret values into inventory tables. Use credential identifiers or controlled references.

### Step 2 — Separate Tasks and Define Minimal Roles

Separate application deployment from IAM bootstrap, vault administration, cluster administration, and tasks unneeded on every release. Specify required APIs and target resources for each task.

Usage logs can help identify needs, yet never copy every historically used permission straight into new policies. Historical activity may include over-privileged operations or one-off admin tasks.

### Step 3 — Establish Identity and Trust Paths

Configure trusted identity issuers, audiences, and run-origin conditions. Create per-environment roles. Protect who can change trust, policies, workflows, and environment approvals.

Choose session lifetimes based on observed execution times and job termination capabilities. Never pick long lifetimes merely to avoid handling grant failures.

### Step 4 — Test in a Bounded Scope

Test in staging or a recoverable scope. Confirm eligible jobs receive privileges and invalid run origins are denied.

During testing, prevent jobs from silently falling back to admin keys when the new path fails. Such fallback makes tests look successful even when federation is not working.

### Step 5 — Controlled Production Cutover

Roll out to one service or bounded resource group first. Verify the role actually used from target-system evidence, not solely from "deploy succeeded" logs.

Watch mid-flight failures, cleanup, rollback, and migration paths. These steps often trigger privilege needs differing from happy-path deployments.

### Step 6 — Invalidate Old Credentials at the Issuer

Deleting a CI variable does not invalidate credentials at target systems. Once confirming consumers have migrated, disable or revoke old credentials via the issuer's mechanisms.

Separately assess active sessions, child credentials, or derived privileges. Never treat deleting the original key as proof all related access paths are closed.

### Step 7 — Clean Up Copies and Finalize Evidence

Remove old references from pipelines, runbooks, and related configs. Check whether credentials ever appeared in logs, caches, artifacts, or code history.

Do not keep active admin keys around as a rollback plan. Recovery should use a controlled, separately approved access path. If exceptions must remain, assign explicit scope, owner, and end date.

## 14. Verifying with Allow and Deny Test Cases

A successful deployment proves only that one path works. You must prove disallowed paths are genuinely blocked.

| Test Case | Expected Result | Evidence to Inspect |
|---|---|---|
| Valid workflow deploys exact approved production app | Granted deploy role and updated successfully | Run ID, approval, session grant event, target API logs |
| Build job requests production role | Denied | Policy decision and run-origin identity |
| Another repository or project requests same role | Denied | Trust condition mismatch |
| Run origin outside allowed ref or context | Denied per policy | Verified claims and authorization decision |
| Token with wrong audience or expired | Not exchanged | Authentication logs containing no token |
| Deploy role attempts to edit IAM or mint new credentials | Denied | Denial event at target system |
| Staging role attempts to touch production | Denied | Resource scope and denial log |
| Job tries to deploy artifact differing from approved artifact | Blocked before or at deployment layer | Approved digest vs. actual digest |
| Block new issuance for suspected identity | No new sessions granted | Policy change event and subsequent attempts |
| Test old credential post-cutover | Cannot authenticate or obtain new privileges | Issuer status and controlled verification test |

Tests touching IAM or sensitive resources must run within authorized test scopes using appropriate test actions. Never try to break production systems to prove policies.

For sessions issued prior to trust changes, behavior depends on the service's revocation mechanism. Test cases must distinguish testing **issuing new sessions** from **using existing sessions**; the two are not equivalent.

## 15. Evidence for Auditing and Incident Response

Every privileged deployment must produce a correlated chain:

```text
Approved code / config change
        ->
Run ID and workflow
        ->
Immutable artifact
        ->
Environment approval
        ->
Authenticated identity
        ->
Granted role and session
        ->
Operations on target resources
        ->
Outcome and session / lease closure
```

A record might include:

```json
{
  "run_id": "run-example-1042",
  "project_id": "payment-service",
  "workflow": "production-deployment",
  "source_revision": "<verified commit>",
  "artifact_digest": "<approved artifact digest>",
  "environment": "production",
  "approval_reference": "<approval reference>",
  "role": "payment-production-deployer",
  "session_reference": "<non-secret identifier>",
  "target_resource": "payment-production-application",
  "outcome": "succeeded"
}
```

This is illustrative data. Real systems must distinguish job-self-reported info from evidence recorded by the CI platform, broker, and target services. Never allow jobs to self-declare "approved" and use that field as the sole decision input.

Logs should be protected against modification or deletion by the deploy role itself to conceal activity. Clocks across systems must stay consistent enough for investigation, with evidence retention following organizational policy.

When credential or job abuse is suspected:

1. Block the suspected run origin or privilege-issuance path.
2. Revoke exposed credentials and handle related sessions, leases, or tokens per service capabilities.
3. Isolate runners and preserve required evidence.
4. Inspect IAM changes, new credentials, policies, secrets, and affected resources.
5. Restore from verified sources and artifacts.
6. Re-enable privileges only after resolving the compromise path and verifying policies.

Key expiration does not erase privileges attackers created or restore data already read.

## 16. Common Design Mistakes

### 16.1. "The Variable Is Masked, So the Admin Key Is Safe"

Masking is output control within platform-supported bounds. It does not restrict which APIs a job can call. Narrow privileges and redesign grant lifecycles.

### 16.2. "We Use OIDC, So We Can Grant Admin"

OIDC helps authenticate run-origin identity. Authorization must still specify roles, operations, and resources. A short-lived admin session is still an admin session.

### 16.3. "Just Trust the CI Platform's Issuer"

A platform can issue identities for many organizations, projects, and workflows. Trust must bind strictly to the exact workload and context, not merely the issuer's name.

### 16.4. "Only Deploy Has Secrets, So Build Is Always Safe"

If deploy executes scripts, hooks, or executable artifacts produced by an untrusted build, that code can reach deploy privileges. Evaluate which data becomes code and control artifact integrity.

### 16.5. "Deleting the Variable Means Revoked"

Credentials may already be copied or hold active valid sessions. Handle invalidation at the issuer and determine session revocation per service.

### 16.6. "Sharing One Deploy Role Across All Environments Is Simpler"

This makes it hard to prove staging jobs cannot affect production. Separating roles and trust per environment limits blast radius and clarifies evidence.

### 16.7. "If the New Path Fails, Automatically Fall Back to the Old Admin Key"

Silent fallback maintains out-of-design privileged paths and masks trust errors. Emergency paths must be triggered under control, with justification and separate audit trails.

## 17. Case Study Exercise

A team operates a payment service pipeline:

- Build and deploy share a self-hosted runner.
- A group-level CI variable holds a cloud key with admin rights.
- Both staging and production jobs receive this variable.
- Production deployment requires someone clicking a confirmation button.
- When deployment fails, the team enables debug mode to print all commands.
- Artifacts are selected using a mutable tag.

### Requirements

1. Identify at least four paths exposing administrative privileges where unnecessary.
2. Design separate identities and roles for build, publish, staging, and production.
3. Specify run-origin attributes requiring verification by the granting authority.
4. Describe how to bind approvals to deployed artifacts.
5. Outline a sequence to revoke old keys without creating an automatic admin fallback.
6. Choose evidence proving cutover is complete.

### Analysis Guidance

Group-scoped admin rights can spread across multiple projects and environments. Shared runners must be evaluated for reading credentials or preserving state between jobs. A confirmation button is insufficient if workflow editors can alter operations post-approval. Debug logging and mutable tags heighten secret exposure and deploying content differing from what was approved.

An improved design separates execution domains by trust, uses tightly scoped workload identity trust, grants narrow per-environment roles, and deploys by digest. After allow and deny tests pass, the team revokes keys at the issuer, evaluates active sessions, and confirms pipelines no longer depend on keys.

Suitable evidence includes: approved policy changes, test runs, invalid-origin denial results, actual deploy session identities, artifact digests, key revocation status, and correlated logs from CI through target resources.

## 18. Operational Completion Criteria

A design meets its objective when the following questions can be answered with evidence:

- Do routine pipelines still receive standing administrative credentials?
- Does each stage hold an appropriate identity and privilege scope?
- Are untrusted run origins blocked from production grant paths?
- Are deploy roles prevented from self-escalating or accessing other environments?
- Does the deployed artifact match the exact verified and approved artifact?
- Have credential lifetimes, reissuance, and revocation been verified?
- Do runners still carry baseline identities allowing policy bypass?
- Do logs, caches, artifacts, and debug outputs avoid storing credentials?
- Have old keys been disabled at the issuer and affected consumers addressed?
- Do any remaining static exceptions have owners, scopes, and reassessment dates?

PAM for CI/CD does not stop at storing secrets in a tighter vault. The outcome to achieve is that each workload receives only the exact privilege, at the exact time, on the exact resource, with verifiable revocation and audit paths.
