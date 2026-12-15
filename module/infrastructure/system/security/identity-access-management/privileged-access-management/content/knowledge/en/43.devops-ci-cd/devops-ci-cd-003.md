# Pipeline Identity

## 1. Why Does a Pipeline Need Its Own Identity?

A CI/CD pipeline can download source code, build artifacts, sign releases, read secrets, or deploy to production. These actions typically require higher privileges than a normal application user holds. If every pipeline shares a single administrative account and a password that lasts for months, a single compromised job can open a path into many sensitive systems.

**Pipeline identity** is an identity that a target system can verify to recognize the CI/CD workload requesting access. This identity must be bound to trusted execution context: which pipeline, belonging to which repository, running which workflow, in which environment, and during which run. Based on the authenticated identity, the system decides what privileges to grant and for how long.

In PAM, a pipeline is a non-human privileged principal. It must be inventoried, assigned an accountable owner, adhere to least privilege, have time-bounded privileges, and leave behind audit evidence. Automated execution does not eliminate these control requirements.

For example, the payment service pipeline needs to deploy an approved image into a designated namespace. The legitimate need is deployment privilege scoped strictly to that target for a short period, not a cluster-wide administrative account stored in a CI variable.

After this lesson, learners should be able to explain the trust boundaries of pipeline identity, design a short-lived privilege issuance flow, and evaluate whether a job can escalate privileges by altering repository, workflow, environment, or artifact.

## 2. Distinguishing Identities Involved in a Run

A pipeline run does not involve just one identity. The triggerer, workload identity, runner, and the account used by the application post-deployment can all be present simultaneously.

| Component | Question to Answer | Role in Access Control |
| --- | --- | --- |
| Triggerer | Who requested or approved the run? | Human accountability, trigger and approval rights |
| Pipeline/workflow | Which automated process is allowed to perform the work? | Identifies trusted workload and process version |
| Job/run | Which specific execution is requesting privilege? | Event correlation, time limits, investigation |
| Runner | On what infrastructure is the code executing? | Host control, isolation, and trust level of the runtime environment |
| Deployment identity | Which subject does the target system see modifying resources? | Permissions to act on clusters, servers, or deployment services |
| Runtime identity | Under which name does the running application access other services? | Application permissions after the pipeline finishes |

The person who clicks run on a pipeline is not necessarily the principal recorded by the target system. If a job uses a shared `production-admin` account, target logs may show only that account. Tracing back to the requester, workflow, and artifact requires an evidence correlation mechanism across CI/CD, the granting authority, and the target system.

A runner identity also cannot automatically substitute for a pipeline identity. A self-hosted runner may run multiple jobs. If every job inherits administrative credentials present on the host, repository checks at the CI layer are no longer enough to isolate privileges.

Similarly, deployment credentials should not become the application's runtime credentials. A pipeline may hold permission to update an application version without needing to read business data accessed by the application afterward.

## 3. Identity, Credential, and Permission Are Three Distinct Concepts

**Identity** describes who the principal is. **Credential** is the evidence presented to authenticate the principal. **Permission** defines what the principal is allowed to do after successful authentication.

A descriptive string like `payments-prod-deployer` is merely a name. It carries security meaning only if the target system verifies evidence issued by a trusted source and maps that exact name to policy.

A pipeline credential can be a token, certificate, or another proof mechanism. Credentials may be short-lived or long-lived, used directly against the target system, or exchanged for other credentials. Replacing a password with a token while still sharing a multi-month administrative token does not solve long-lived privilege risk.

Permissions should not be inferred from a job name. A job naming itself `deploy-production` does not qualify it to receive production privileges. That name may be controlled by anyone editing source code. Permissions must rely on attributes from a verifiable source and conditions actually enforced by the granting authority.

Example of an explicit access request:

```text
Subject: controlled deployment workflow of repository payments
Context: run 4821, verified commit, environment production
Target: namespace payments-prod
Action: deploy artifact approved by digest
Duration: maximum 10 minutes for this grant session
Conditions: passed approval gate, running on suitable runner
```

These values become security conditions only when corresponding verification and enforcement mechanisms exist. Writing them in a job description or in a file arbitrarily editable by the job provides no such guarantee.

## 4. Long-Lived Credential Model vs. Workload Identity Federation Model

### 4.1. Long-Lived Credentials Stored in CI

The familiar model creates a service account, grants it permissions, and puts its password or API key into the CI secret store. At runtime, the job reads the secret and calls the target system.

This model can be mitigated via vaults, rotation, account separation, and usage restrictions. However, if the credential can be used independently of the pipeline run, an attacker who obtains it can continue using it outside CI until expiration or revocation.

Secret stores protect storage and distribution, yet once a job is allowed to receive a credential, code executing inside the job can access it. Therefore, privileged secrets must not be provided to jobs processing untrusted code simply because the secrets reside in a vault.

### 4.2. Workload Identity Federation

With workload identity federation, the CI system or a trusted issuer issues cryptographic evidence about the workload. The granting authority verifies the evidence, checks conditions, and issues a credential with appropriate scope and lifetime. OIDC is a commonly used mechanism to convey these identity claims.

```mermaid
sequenceDiagram
    participant Job as CI/CD Job
    participant Issuer as CI Identity Issuer
    participant Broker as Broker or STS
    participant Target as Target System
    Job->>Issuer: Request evidence for exact audience
    Issuer-->>Job: Signed identity token
    Job->>Broker: Send token and role request
    Broker->>Broker: Validate token and grant conditions
    Broker-->>Job: Short-lived, scoped access credential
    Job->>Target: Perform granted operation
    Target-->>Job: Result and correlation ID
```

The broker can be a token exchange service, part of a cloud platform, a vault, or a PAM integration component. Not every architecture requires a PAM product sitting inline on every request. What matters is that authentication, authorization, and evidence retention have clear ownership.

An identity token used to prove workload identity is not automatically an access token accepted by the target system. In the exchange model, the first token is for the broker; the second credential is for the target resource. Audiences, permissions, and lifetimes of the two may differ.

Short lifetimes reduce the abuse window, yet do not stop malicious behavior while the credential remains valid. Job isolation, workflow content control, and least privilege remain necessary.

## 5. What Must the Granting Authority Trust?

Designing pipeline identity begins with trust policy: who is allowed to assert identity, and which assertions suffice to receive privileged access.

### 5.1. Issuer and Cryptographic Evidence

A token that looks like a JWT proves nothing on its own. The verifier must verify signatures using trusted mechanisms and keys, accept only configured issuers and algorithms, and validate token usage constraints.

Do not extract an arbitrary issuer URL or key endpoint from the token and immediately trust that source. Trusted sources must be pre-configured. Likewise, decoding a payload or seeing a `repository` field is not authentication.

Common concepts:

| Attribute | Meaning to Verify | Common Mistakes |
| --- | --- | --- |
| `iss` | Does the issuer match the configured source? | Accepting any issuer with downloadable public keys |
| `aud` | Was the token issued for this intended recipient? | Using a token meant for another service to request privilege |
| `sub` | Which principal is described by the issuer? | Overly broad string matching or misunderstanding how the issuer constructs subjects |
| `exp` | Is the token still valid? | Checking signature only, ignoring expiration |
| `nbf`, `iat` if present | Are not-before and issued-at times valid per contract? | Allowing unbounded clock skew |
| Repository, workflow, environment IDs if present | Does context match grant conditions? | Trusting environment variables self-declared by the job |
| Run or token ID if present | Can events be correlated and anomalous usage detected? | Assuming an ID automatically makes the token single-use |

Claim names, availability, and exact semantics depend on the issuer. Do not assume every CI platform provides the same set of claims or encodes `sub` identically.

If policy requires a claim the issuer does not provide, an additional trusted evidence source or architectural change is needed. Never substitute a missing claim with a value submitted by the privilege-requesting job itself.

### 5.2. Protected Repositories and Workflows

Checking only organization or repository name is usually too broad. You must specify the exact repository, workflow edit permissions, release branch or tag protections, and the origin of executed code.

When the issuer provides suitable immutable identifiers, those IDs help avoid relying solely on mutable names. Still, immutable IDs do not guarantee workflow contents are safe: someone with permission to edit the workflow can change the behavior of the trusted workload.

For reusable workflows, understand whether the issuer attests the calling repository, the called workflow, or both. Trusting a shared workflow without constraining callers can widen the privilege grant scope beyond intent.

### 5.3. Event Types and Untrusted Code

A test job for a pull request has different needs than a release job. Code from forks or external contributors must have no path to production credentials simply by editing a workflow file, renaming a branch, or setting `ENVIRONMENT=production`.

Pay special attention to high-privilege workflows that check out or run scripts from untrusted sources. An approval gate before a job cannot protect the system if after the gate the job executes arbitrary code from an unreviewed change.

Permission to request identity tokens is itself a sensitive capability. Grant it only to jobs that need it and ensure tokens from test jobs cannot satisfy production trust policies.

### 5.4. Environments and Approvals

A claim valued `production` is only useful if the issuer binds it to a protected environment mechanism that job editors cannot bypass. An environment name declared by a script is not equivalent to proof that an approval gate was enforced.

If using an external approval service, the broker may need to verify the decision over a trusted channel, binding the decision to the exact run, scope, and artifact. Do not accept an `approved: true` flag sent by the job as independent proof.

## 6. Mapping Identity to Privileges Under PAM

After successful authentication, the system still needs to determine exact permissions. Authenticating the right pipeline does not mean the pipeline is allowed to request any role.

### 6.1. Separating Identities by Task and Environment

A practical separation:

| Logical Identity | Valid Scope | Privileges That Should Not Exist by Default |
| --- | --- | --- |
| `payments-test` | Run tests and read required dependencies | Reading production secrets, altering IAM configuration |
| `payments-build` | Build and push artifacts to designated area | Deploying to production, deleting audit logs |
| `payments-deploy-staging` | Update application in staging | Modifying production resources |
| `payments-deploy-prod` | Deploy approved release within assigned production scope | Platform-wide administration, creating new privileged credentials |

It is not strictly necessary to create a long-lived account per run. Stable logical workload identities can be used alongside short-lived privilege sessions and run-specific metadata. The goal is privilege isolation and traceability, not multiplying unowned accounts.

### 6.2. Least Privilege and Just Enough Administration

Grant only the privileges the deployment operation actually requires. For instance, permission to update a deployment differs from permission to read all secrets or edit cluster-wide role bindings.

However, a seemingly narrow permission can still open a path to higher privilege. If a pipeline can change the image or pod configuration of a workload running with a powerful service account, the pipeline can cause new code to execute under that runtime privilege. Therefore, evaluate both direct privileges and privileges achievable via resources the pipeline can modify.

Additional layers may include admission policies, runtime service account restrictions, approved-digest image constraints, prohibiting privileged workloads, and namespace isolation. The system must check conditions where they can be enforced, rather than merely writing rules in guidelines for pipeline authors.

### 6.3. Just-in-Time for Workloads

JIT for pipelines can be structured as follows:

1. The job reaches the stage requiring privilege and sends a request.
2. The broker verifies identity and current preconditions.
3. The broker grants a time-bounded privilege session.
4. The job uses the privilege for the granted operation.
5. Upon expiration, any new requests must be re-verified under policy.

Avoid requesting production privileges at the start of a multi-hour pipeline and passing credentials across multiple jobs. The larger the surface where credentials appear, the greater the chance of leakage or misuse.

TTL must fit the operation. Session expiration does not necessarily cancel work already accepted by the target system. For example, an asynchronous deployment operation may keep running after the token that submitted the initial request expires. Both credential lifecycle and operation lifecycle must be tracked.

### 6.4. When Static Secrets Are Still Required

A legacy system may support only passwords or API keys. In that case, the pipeline can authenticate to a vault using workload identity to retrieve the secret for that exact target system. This removes the need to store the underlying secret in CI, yet does not convert the target secret into a short-lived credential if the target system does not support it.

Restrict accounts, manage checkouts where appropriate, rotate after use according to integration capabilities, detect out-of-hours access, and retain evidence of who retrieved the secret. Do not report that a secret has been revoked merely because the job finished.

## 7. Design-Level Policy Example

Suppose a team wants to allow deploying the payment service to production. Policy must separate token validation from authorization decision-making. Below is **pseudocode**, not deployment configuration for a specific product.

```text
function authorizeProductionDeploy(rawToken, requestedRole, requestContext):
    claims = verifyUsingConfiguredIssuer(
        rawToken,
        issuer = TRUSTED_CI_ISSUER,
        allowedAlgorithms = CONFIGURED_ALGORITHMS,
        requiredAudience = PRODUCTION_BROKER_AUDIENCE,
        validateTimes = true
    )

    denyUnless(claims.signatureAndTimesValid)
    denyUnless(claims.repositoryId == PAYMENTS_REPOSITORY_ID)
    denyUnless(claims.workflowIdentity == APPROVED_DEPLOY_WORKFLOW)
    denyUnless(claims.ref == PROTECTED_RELEASE_REF)
    denyUnless(claims.eventType in ALLOWED_RELEASE_EVENTS)
    denyUnless(claims.protectedEnvironment == "production")
    denyUnless(requestedRole == "payments-prod-deployer")

    approval = trustedApprovalService.lookup(claims.runId)
    denyUnless(approval.validFor(
        runId = claims.runId,
        artifactDigest = requestContext.artifactDigest,
        target = "payments-prod"
    ))

    denyUnless(artifactPolicy.allows(requestContext.artifactDigest))

    return issueSession(
        role = "payments-prod-deployer",
        targetScope = "payments-prod",
        ttl = min(REQUESTED_TTL, POLICY_MAX_TTL),
        correlationId = trustedRunCorrelation(claims)
    )
```

Names such as `workflowIdentity`, `eventType`, and `protectedEnvironment` are logical design attributes. In real implementation, each attribute must map to a claim with a clear contract or data retrieved via a trusted channel. If the origin of an attribute cannot be proven, conditions relying on it offer no real protection.

Policy must also handle missing claims, single vs. multi-valued audiences per contract, issuer key rotation, clock skew, and approval service failures. For privileged requests, verification failures or missing mandatory conditions must result in denial, never automatic fallback to a broader role or backup credential.

Another check is where artifact digest is enforced. If the broker only checks the digest declared by the job, while the issued credential lets the job deploy any image, the job can still select a different digest. Binding to a specific artifact requires enforcement at the deployment service or target system controlling the artifact actually applied.

## 8. Credential Lifecycle Within a Job

### 8.1. Before Issuance

The job must know what it is requesting privilege for, from whom, and for which resource. Parameters such as audience, role, and target must reside within controlled design boundaries. Do not accept arbitrary administrative roles from parameters editable by untrusted pipeline callers.

Before a privileged job runs, verify the boundary between reviewed code and external code. Dependencies, actions, plugins, or scripts invoked afterward also run in the zone with credential access. A workflow with a stable name is insufficient if execution dependencies can change uncontrollably.

### 8.2. During Use

Credentials should exist only within the job and processes that need them, for the practical minimum duration. Avoid passing tokens through artifacts, caches, shared outputs, or visible command-line arguments. Minimize writing credentials to disk; if a tool requires a file, restrict file permissions and lifecycle.

Log masking helps, but is not a complete exfiltration prevention mechanism. Malicious code inside a job can send credentials externally or transform them before printing. Do not rely on string masking to decide that arbitrary dependencies can safely run alongside production credentials.

Privileged runners must be isolated from untrusted jobs. For self-hosted runners, assess leftover processes, shared volumes, caches, socket access, and whether subsequent jobs can read credentials. Ephemeral runners reduce some persistence paths, yet do not stop malicious code executing inside the privileged job itself.

### 8.3. When a Job Finishes or Is Canceled

The job should clean up credentials and temporary files within its scope, close sessions if supported, and record outcomes. With ephemeral runners, environment termination must be enforced by the management platform, not merely by an internal job cleanup script.

Do not conflate these three events:

| Event | What Can Be Inferred | What Cannot Yet Be Inferred |
| --- | --- | --- |
| Job finished | Job is no longer executing on the managed runner | All copies of the credential have vanished |
| Trust policy blocked | New exchanges failing the policy will be denied | Previously issued credentials are immediately invalid |
| Credential expired or invalidated at target | That credential can no longer be used for new requests per target contract | Previously submitted asynchronous operations have been canceled |

Session invalidation capability must be tested per system. Some credentials can be centrally revoked; others remain valid until expiration unless an additional blocking layer exists.

## 9. Linking Pipeline Identity to Artifacts and Audit Evidence

Knowing who received privilege solves only part of the problem. You must know what that pipeline deployed and whether target-system actions matched the approved scope.

A useful evidence chain consists of:

```text
Release request
  -> repository + commit + workflow version
  -> run/job + runner trust class
  -> artifact digest + provenance evidence
  -> approval bound to artifact and environment
  -> privilege grant decision + session/correlation ID
  -> actual operation at target system
  -> deployment result and session termination
```

Digests identify artifact contents, avoiding reliance on mutable tags. Signing or provenance evidence helps verify artifact build origin within the guarantees of that mechanism. A valid signature does not itself prove an artifact is non-malicious: if the build process or signing identity was compromised, a bad artifact can carry a valid signature.

Example of a credential-scrubbed audit record:

```json
{
  "event": "pipeline_privilege_granted",
  "repository_id": "repo-payments-42",
  "workflow_identity": "approved-payments-release",
  "run_id": "4821",
  "job_id": "deploy-prod",
  "source_commit": "commit-example-7f2c",
  "artifact_digest": "sha256:<artifact-digest>",
  "target": "payments-prod",
  "role": "payments-prod-deployer",
  "session_id": "session-9c18",
  "approval_id": "approval-771",
  "decision": "allow",
  "ttl_seconds": 600
}
```

The values above are illustrative data. In operations, decision-governing fields must come from verified sources; logs need system-recorded timestamps and links to target events. Never log full JWTs, access tokens, private keys, or secrets for correlation purposes.

If the target system records only a generic account, platform-protected session tags, an access gateway, or an intermediary deployment service may be needed to preserve linkage to individual runs. Client-self-reported metadata should not be the sole evidence for attribution.

## 10. Privilege Escalation Paths to Consider

### 10.1. Token Has Valid Issuer, Wrong Workload

A token issued by the same CI platform may come from another repository. A policy checking only `iss` and `aud` could allow unintended workloads to receive production privileges. Subject and context conditions must be checked strictly within scope.

### 10.2. Attacker Controls Executed Code After Approval

An approver reviews commit A, yet the post-approval job fetches a mutable branch or downloads an unpinned script. Executed code may then no longer match the approved code. Bind the run to the accepted commit, workflow revision, and artifact.

### 10.3. Credentials Leaked from a Valid Job

A compromised dependency can read credentials inside a deployment job. Short-lived tokens limit duration, not immediate exploitation. Minimize executed code during privileged phases, restrict egress where suitable, and monitor actual target actions.

### 10.4. Overly Broad Permission to Request or Self-Renew Credentials

If a job can continuously request new sessions without re-checking preconditions, short TTLs may fail to achieve short privilege duration. Each fresh grant must face current policy; session limits, active duration, and approval conditions must be explicitly designed.

A copied bearer token can be reused while valid. Token ID fields aid correlation, yet provide replay resistance only if the verifier actually enforces corresponding rules. Do not treat the presence of `jti` as proof a token is single-use.

### 10.5. Pipeline Modifies Its Own Trust Foundation

If the deploy identity is allowed to modify trust policies, add credentials, assign roles to itself, or disable auditing, it can turn a JIT session into persistent privilege. Separate permissions to manage the granting mechanism from application deployment permissions and govern trust configuration changes as a distinct privileged operation.

### 10.6. Fallback Paths Bypassing Controls

A secure workflow can still be neutralized if, when federation fails, the job automatically grabs a legacy administrative key to continue. Break-glass mechanisms require an owner, reason, lifetime, and separate evidence; they should not be an automatic fallback branch for routine deployments.

## 11. Design and Testing Lab Exercise

Suppose two repositories, `payments` and `sandbox`, use the same CI system. The goal is that only the controlled release workflow of `payments` can receive permission to deploy to `payments-prod` in the lab.

### 11.1. Creating the Design Document

Document the issuer, audience, and how repository, workflow, ref, environment, and run are identified. For each attribute, specify the source of evidence and who has permission to modify that source. If an attribute is unavailable in the token, describe how the granting authority verifies it via another channel.

Define the deployment role, affected resources, maximum TTL, role owner, and audit destination. Specify prohibited permissions—especially reading unnecessary secrets, altering IAM, disabling logs, and runtime privilege escalation.

Separate test jobs from deployment jobs. In the lab exercise, use only lab resources and credentials; never put production credentials into negative test cases.

### 11.2. Testing Allow and Deny Cases

| Test Case | Expected Result | Evidence to Retain |
| --- | --- | --- |
| Valid workflow, matching artifact and approval | Grant exact role, scope, and TTL | Grant decision and deployment event with correlation ID |
| Token from `sandbox` repository | Deny | Wrong repository reason, no session issued |
| Token with different audience | Deny | Audience validation error |
| Expired token or invalid signature | Deny | Authentication error, no privileged action |
| Job from disallowed ref or event | Deny | Trust policy condition failed |
| Job self-declaring `production` without protection mechanism | Deny | No valid environment/approval evidence |
| Requesting platform administration role | Deny | Requested role outside allowed mapping |
| Valid job attempting to read out-of-scope secret | Target system denies | Target audit for prohibited operation |
| Deploying digest different from approved digest | Artifact enforcement gate denies | Evidence of policy checking actual artifact |
| Job canceled then attempting to use issued credential in lab | Result matches designed revocation mechanism | Cancellation time, attempt time, and credential status |

Do not generate a self-signed token and interpret a signature failure as having tested repository conditions. Each test case should vary the specific condition under test while keeping other conditions valid, so you know which control layer actually enforces the denial.

If arbitrary claims cannot be produced through the real issuer, policy decision logic can be tested with a trusted test harness alongside separate integration tests in the lab for token validation. Simulated results must be distinguished from end-to-end runs over the real chain.

### 11.3. Observing Outcomes

Cross-check three places: which run CI recorded, which session the broker issued, and which operation the target system received. Inspect both allowed and denied actions. A successful deployment proves only that the allow path works, not that privilege scope is narrow enough.

For TTL and job cancellation, measure how long credentials remain usable via controlled tests. If credentials remain valid after job cancellation, document that as actual behavior to design blocking layers and response procedures.

## 12. Responding to Pipeline Identity Abuse

An alert may originate from an unscheduled session grant, unusual target resources, or activity not matching an approved artifact. Investigate the workload, credentials, and resources touched by those credentials simultaneously.

A practical response sequence:

1. **Contain the identity:** identify the relevant repository, workflow, run/job, runner, role, and sessions; preserve evidence without secrets.
2. **Block new privilege issuance:** halt the affected release path and fix or disable the abused trust condition within the identified scope.
3. **Handle already-issued privileges:** revoke sessions if supported; otherwise apply target-side blocking and monitor until credentials expire. Rotate static secrets that may have been exposed.
4. **Isolate execution environment:** prevent suspected runners from picking up new jobs, preserve forensic data per procedure, and check for persistence into other jobs.
5. **Assess impact:** look for new accounts, credentials, roles, deployment configurations, artifacts, or privileged workloads created during the timeframe.
6. **Restore trust chain:** fix root causes in workflows, dependencies, trust policies, or runners; verify allow and deny tests before re-enabling privileges.

If issuer signing key compromise is suspected, incident scope exceeds a single pipeline. Coordinate with the issuer operator, identify affected relying parties, and handle evidence that may have been forged. Do not resolve an issuer incident simply by renaming a job.

## 13. Self-Check Questions

**1. If a pipeline already uses OIDC, does it still need PAM?**

Yes. OIDC can help prove workload identity, yet does not by itself define appropriate privileges, approval gates, ownership, revocation capability, or target activity evidence. These PAM controls still require accountable people and systems.

**2. Why not use the identity of the person clicking run to deploy directly?**

The triggerer and the workload are two distinct subjects. Using personal credentials for automation complicates privilege separation, rotation, and handover. Authenticate the workload separately and link it to the requester or approver via audit.

**3. Does a 5-minute token prevent token leakage?**

No. It reduces the usability window of that credential, yet malicious code in the job can use it immediately. Control executed code, runners, privilege scope, and fresh credential requests.

**4. Are checking issuer and repository alone enough to grant production privileges?**

Usually not. You must consider workflow, code origin, event type, ref, environment, and approval conditions per design. These conditions must rest on verified evidence and be enforced at the proper layers.

**5. Why can permission to update a single deployment still be highly sensitive?**

The pipeline can change code running under the workload's runtime identity. If runtime holds strong permissions or workload settings allow escaping isolation boundaries, deployment privilege can become a path to higher privilege than the initial API permission suggests.

**6. Once a job finishes, can we assume all credentials have lost validity?**

No. Check expiration or revocation mechanisms of the credential at the target system. Copied credentials may still work, and an already-accepted asynchronous operation may continue running.

## 14. Key Design Principles to Preserve

Pipeline identity must answer three sequential questions: which workload is requesting, why its evidence can be trusted, and what minimum privilege is permitted at that moment. Missing one answer creates a gap between identity on paper and real control.

An operational design requires identities separated by task and environment, clear trust policies, time-bounded credentials, privilege constraints at the target system, and an audit chain extending from release request to artifact and actual operation. That is how CI/CD pipelines are brought under the same privileged governance framework as other administrative and service accounts.
