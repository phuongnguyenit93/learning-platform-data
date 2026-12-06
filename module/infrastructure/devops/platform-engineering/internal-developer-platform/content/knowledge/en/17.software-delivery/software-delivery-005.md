# Providing a Same-Artifact Promotion Flow Across Environments

A development team just tested <code>booking-api</code> successfully on staging and wants to promote that version to production. If the production pipeline **rebuilds from source**, production may receive a different image than the one tested: a base image changed, an unlocked dependency updated, the build timestamp shifted, or the toolchain upgraded between runs. Developers believe they are deploying "the same commit," yet production is actually running a **different artifact**.

An **Internal Developer Platform (IDP)** must turn this promotion journey into a controlled self-service capability: **build once, create an immutable artifact, verify once against a specific subject, then sequentially approve and deploy that exact artifact across environments**. Each environment has its own configuration, permissions, quality rules, and risk level, yet none may silently mutate the bytes of a built and verified artifact.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. Within this module, the IDP is designed as **an internal product** enabling developers to self-create services, provision resources, and deploy along golden paths—combining service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience measurement. Here, **artifact promotion** is modeled as a delivery product with clear contracts rather than just a "Deploy production" button in the portal.

The APIs, YAML, policies, and <code>idp.example/v1</code> entity names are **hypothetical architectural examples**. They are not official APIs of any specific CI/CD engine, OCI registry, GitOps controller, or cloud provider.

> **Core principle:** Promoting **the same artifact** means deciding to use and deploy the **exact same verified content identity**. Everything that varies by environment—runtime config, secret bindings, identities, rollouts, approvals—must be managed **separately**, remain traceable, and never turn a verified release into an uncontrolled rebuild.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **build**, **publish**, **release candidate**, **promotion**, **deployment**, and **runtime readiness**.
2. Explain why **same commit** or **same tag** does not guarantee **same artifact**.
3. Design a build-once → staging → verification → production promotion → rollout chain using immutable digests.
4. Separate **artifact identity** from **environment-specific configuration and permissions**.
5. Define evidence and policy gates before/after each promotion alongside authoritative decision owners.
6. Design promotion records, release eligibility, approvals, operation statuses, and deployment intents.
7. Integrate this flow with existing CI/CD and GitOps without creating dual writers for a deployment.
8. Handle registry mirrors/copies, multi-CPU architectures, missing evidence, unknown states, and safe retries.
9. Choose between canary, progressive rollout, pause, rollback, and forward-fix strategies.
10. Evaluate promotion lead times, traceability, reliability, and developer experience.

## 2. Running Scenario: booking-api Across Three Environments

Suppose the booking system has component <code>booking-api</code> owned by <code>team-rentals</code>. The team uses one Git repository, an organization-operated CI system, an internal OCI registry, and a GitOps controller for staging/production.

Desired flow:

~~~mermaid
flowchart TD
    C["Protected source commit C"] --> B["Trusted CI: build/test once"]
    B --> D["Immutable image digest D"]
    B --> E["Tests + provenance + SBOM + signature"]
    D --> QA["Candidate verification"]
    E --> QA
    QA --> DEV["Development / sandbox: D"]
    DEV --> STAGE["Staging: D + config S"]
    STAGE --> ST["Integration/smoke evidence on D + S"]
    ST --> GATE{"Production policy & approval"}
    GATE -->|"Allowed"| PROD["Production: D + config P"]
    GATE -->|"Blocked"| FIX["Remediate / add evidence"]
    PROD --> ROLLOUT["Canary → progressive rollout"]
    ROLLOUT --> OBS["Observe runtime digest D + config P"]
~~~

**Core invariant:** OCI image digest D **does not change** across build, artifact testing, staging, and production. **Configurations S/P may differ** and are validated against each environment's policy.

| Entity | Development | Staging | Production |
| --- | --- | --- | --- |
| Source commit | C | C | C |
| Build run | B | No rebuild needed | No rebuild needed |
| Artifact image digest | D | D | D |
| Artifact provenance | Evidence for D | Reused, verified | Reused, verified |
| Runtime config | DevConfig | StageConfig | ProdConfig |
| Identity/secret refs | Dev permissions | Staging permissions | Production permissions |
| Policy/approval | Experimental gate | Staging eligibility | Production eligibility |
| Deployment observation | Separate | Separate | Separate |
| Health/SLOs | Dev targets | Staging targets | Production targets |

**Key point:** Staging Ready does not prove production Ready; the artifact is identical, yet network, secrets, data, quotas, and runtime may differ sharply.

### 2.1. Four Questions to Answer Before Production

1. **Which artifact?** Digest D, which artifact record, which source and build run?
2. **How was it verified?** Which tests ran on source/build/artifact; which signer and builder are trusted?
3. **Where is it allowed?** Which approvals and release policies authorize D for production?
4. **Has it actually run?** Did CD/runtime observe digest D and config P at the right generation and health?

Never use a single Boolean "Released=True" to replace all four questions.

## 3. Glossary: Promotion Differs from Build, Tag, and Deploy

| Concept | Action | Changes artifact bytes? |
| --- | --- | --- |
| **Build** | Transform source + inputs into output | Yes, creates new output |
| **Package** | Wrap output into image/package | Can create a new object |
| **Publish** | Store content in registry and confirm digest | Content must not change after publish |
| **Release candidate** | A specific artifact entering evaluation | No |
| **Promotion** | Authorize a verified artifact for a higher scope | No in a build-once flow |
| **Copy/replicate** | Distribute object to another registry/region | Ideally preserves manifest bytes/digest; must verify |
| **Retag** | Create/move an alias pointing to content | Does not change bytes, though alias can move |
| **Deployment** | Apply digest + runtime config to an environment | No image rebuild needed |
| **Rollout** | Distribute deployment revision to replicas/traffic | Does not change revision's digest |
| **Rollback** | Redeploy an authoritative known-good digest/config | No rebuild; may require a different config |

A **promotion record** for production may already succeed even while CD is still deploying. Conversely, a deployment creating pods does not prove artifact policies were enforced if a bypass path exists.

### 3.1. Promotion Does Not Equal Copying Images

Two valid architectural implementations exist:

- **Metadata/authorization promotion:** one immutable image D in the registry is granted eligibility for staging/production; CD pulls D from where it holds permissions.
- **Copy-based promotion:** a service copies/replicates a verified artifact to a repository or registry in a higher trust zone, then verifies bytes, digest, metadata, and policy at the destination.

In both, **never rebuild from source during promotion**. If copying rewrites the manifest and alters the digest, treat it as a content identity change—never keep asserting an outdated digest.

### 3.2. Promotion Differs from Release Trains

A release train schedules coordinated releases across multiple services. Artifact promotion can participate in a release train, yet each artifact still needs its own ID, evidence, and decision. A release train never lets an unverified image inherit another image's evidence.

## 4. Why "Build Once, Deploy Many" Matters

Suppose commit C is built at 09:00 for staging and rebuilt at 17:00 for production.

~~~text
09:00  Commit C + base-image:stable (digest X)
       → staging build → digest D1 → tests Passed

17:00  Same commit C + base-image:stable (now digest Y)
       → production build → digest D2

Result: source C is identical, yet D1 differs from D2.
D1 was tested on staging; D2 lacks that same evidence.
~~~

Another case: a build tool embeds a timestamp into the binary. Two builds produce different byte outputs even with pinned dependencies. Same source commit **is not proof of content identity**.

### 4.1. Value of Build-Once

- Preserves the exact subject that was tested, scanned, and signed.
- Reduces changing variables during production incidents.
- Enables rolling back to a previously stored digest.
- Avoids needing production-specific credentials inside CI builds.
- Simplifies commit → build → digest → environment traceability.
- Eliminates redundant build costs and developer friction.
- Prevents "staging tested one thing, production runs another."

### 4.2. What Build-Once Does Not Guarantee Automatically

- Does not guarantee production config is valid.
- Does not guarantee API/downstream dependency compatibility.
- Does not guarantee database migrations are reversible.
- Does not guarantee runtime can pull from the registry.
- Does not guarantee the artifact is completely secure.
- Does not guarantee rollout success when resource quotas or traffic differ.

Therefore, the golden path requires **environment-specific release gates** and **post-deployment verification**.

## 5. Invariants of a Promotion Flow

A contract can declare:

1. **Immutable subject:** every promotion points to a **specific artifact digest**, never just a tag or branch.
2. **Source traceability:** digests trace back to verified build runs, source revisions, and builder profiles/identities.
3. **Evidence binding:** tests/provenance/signatures/SBOMs bind to the exact subject or carry a published trusted link.
4. **No rebuild at promotion:** staging → production never rebuilds the image.
5. **Authorization per target:** each environment has its own permissions, policies, and approvals.
6. **Config is separate:** changing config/secret bindings does not create a new image in the standard flow.
7. **Single deployment writer:** when CD/GitOps manages deployments, the IDP never patches runtime competitively.
8. **Observed truth:** Ready only after target digest, config, and health are confirmed by runtime/CD.
9. **No silent policy bypass:** missing evidence or approvals never flip automatically to Passed.
10. **Auditable decisions:** decision, actor, timestamp, policy revision, and target are persisted.
11. **Safe retry:** API/webhook retries never trigger unintended duplicate promotions/deployments.
12. **Recoverability:** known-good artifacts/configs and rollback windows are protected from GC.

Not every organization needs every gate on day one, but it must **transparently document what is currently enforced versus unsupported**.

## 6. Reference Architecture: IDP Orchestrates, CI/CD Executes

~~~mermaid
flowchart TD
    DEV["Developer / portal / CLI"] --> IDP["IDP: catalog + self-service"]
    SOURCE["Source repository C"] --> CI["Existing CI: build/test"]
    CI --> REG["Registry: immutable digest D"]
    CI --> EVID["Test reports + attestations"]
    REG --> ART["Artifact catalog"]
    EVID --> ART
    IDP --> PROMO["Promotion control plane"]
    ART --> PROMO
    PROMO --> POLICY["Release policy + approval"]
    POLICY --> TARGET{"Target environment"}
    TARGET -->|"Staging"| CD1["Existing CD / GitOps staging"]
    TARGET -->|"Production"| CD2["Existing CD / GitOps production"]
    REG --> CD1
    REG --> CD2
    CD1 --> OBS1["Staging observed D + S"]
    CD2 --> OBS2["Production observed D + P"]
    OBS1 --> IDP
    OBS2 --> IDP
~~~

The IDP provides **one entry point**; existing CI builds the image, the registry holds bytes, release policy decides eligibility, and CD executes rollouts. There is no need to build a second runner fleet or a competing deployment controller inside the IDP if stable execution systems already exist.

### 6.1. Authoritative Source by Action

| Data/action | Authoritative system |
| --- | --- |
| Source commit and protected branch | Source provider |
| CI build execution/test results | CI/test evidence system |
| Artifact manifest bytes/digest | Registry |
| Builder provenance/trust evaluation | Trusted attestation/verifier |
| Service/component ownership | Service catalog + directory governance |
| Release eligibility and approval | Release policy/approval authority |
| Desired deployment | GitOps repository or deployment API—choose one |
| Observed rollout/health | CD/runtime |
| Portal aggregate status | Source/time-stamped projection, never replaces authority |

The IDP can cache aggregated status to improve UX, yet must display **source, observation time, and freshness** whenever decisions affect production.

### 6.2. Do Not Turn the Portal Into a New CI Runner

If CI already provides branch protection, job isolation, and registry credentials, the IDP should **integrate** those capabilities via adapters and reusable workflows. Running <code>docker build</code> inside the portal's web service opens a new execution path risking trust, audit, and quota bypasses.

## 7. PlatformProduct Contract: Promotion as a Capability

A product in the service catalog can describe:

~~~yaml
# Illustrative PlatformProduct, not a native OCI / Kubernetes schema
apiVersion: idp.example/v1
kind: PlatformProduct
metadata:
  name: artifact-promotion-standard
  tenant: org-rental
spec:
  capability: promote-immutable-artifact
  supportedArtifactKinds:
    - oci-image
  sourceTrustProfiles:
    - protected-branch-trusted-build
  environmentClasses:
    - development
    - staging
    - production
  policy:
    requireDigest: true
    requireTrustedProvenance: true
    requireReleaseDecision: true
  deliveryBackendRef: delivery-backend:org-rental/existing-cd
  ownerTeamRef: team:org-rental/team-platform-delivery
  supportTeamRef: team:org-rental/team-platform-oncall
~~~

This is capability metadata, not proof that every backend enforces it. **The platform team must run conformance tests:** for example, does production CD actually reject mutable-tag images and require valid signatures?

### 7.1. What Can Developers Choose?

| Field | User/owner chooses | Platform manages |
| --- | --- | --- |
| <code>componentRef</code> | Selects owned component | Verifies ownership/tenant |
| <code>artifactRef/digest</code> | Selects eligible candidate | Verifies digest/source/evidence |
| <code>targetEnvironmentRef</code> | Selects authorized target | Resolves CD target/policy |
| <code>configRevisionRef</code> | Selects registered/permitted config | Enforces env policy/secret mapping |
| <code>rolloutProfileRef</code> | Picks canary/standard from options | Quotas, risk gating, execution |
| <code>changeReason</code> | Supplies justification | Records audit/approval |
| Registry credentials | No | Distributes by identity |
| Policy decision and Ready | No | Policy/controller observation |
| Runtime namespace/admin token | No | Platform/CD mapping |

Self-service never means callers grant themselves arbitrary permissions or assert <code>testsPassed=true</code>.

## 8. Artifact Candidates Carry Distinct IDs, Digests, and Evidence

Promotion should only begin from a published artifact carrying sufficient verifiable metadata.

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
    builderIdentityRef: builder:org-rental/trusted-pool
  artifact:
    type: oci-image
    registryRef: registry:org-rental/internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Verified
  lastVerifiedAt: "2026-12-01T08:30:00Z"
~~~

Values are **illustrative data**. <code>status</code> must be confirmed by the registry and verifier; clients cannot submit Verified themselves.

### 8.1. Candidates Differ from Release Records

Artifact D may be a candidate without yet being approved by production policy. A release record approving D for production only expresses an **eligible decision**; it does not mean deployment has completed.

### 8.2. One Candidate Can Be Used Multiple Times

The same digest D can be:

- Deployed multiple times to staging with configs S1/S2.
- Used in a production canary prior to full rollout.
- Deployed across two production regions.
- Reused to recover when deployment config changed while the image did not.

Never create duplicate logical artifacts merely for a new deployment attempt.

## 9. Test Evidence: Trust Only Verified Subjects

"Staging tests Passed" is insufficient if tests ran on an older D-old or a different config.

| Evidence | Subject to record | How it is used |
| --- | --- | --- |
| Unit/static tests | Source commit C or build run B | Evaluates source/build |
| Artifact smoke test | Image digest D | Proves D boots/responds in a test environment |
| Integration/contract tests | D + specific config/environment | Validates live interactions within scope |
| Performance/load tests | D + workload profile + environment | Bounded non-functional evidence |
| Provenance | Subject digest D and build inputs | Artifact origin |
| SBOM | Subject digest D + tool/scope | Component inventory for risk control |
| Signature/attestation | Signed digest D/statement | Integrity and signer identity for verifier |
| Release approval | Digest D + target + sometimes config revision | Authoritative decision |
| Post-deploy health | Observed runtime revision D+P | Execution outcome in target environment |

### 9.1. Do Not "Borrow" Reports from Another Artifact

If staging ran digest D1 while a production request targets D2, every test report bound to D1 must be re-evaluated; never let D2 inherit them just for sharing a release tag. Some source-level tests can be reused **when subject and policy match**, yet never label them artifact-level evidence for D2.

### 9.2. Reusable Evidence Types

A trusted CI build result for digest D can be reused when promoting D to staging and production **if the active policy version accepts that evidence's conditions**. Environment-dependent tests (smoke, load, access controls) must re-run or supply target-specific evidence.

### 9.3. Evidence Can Expire

A new vulnerability feed, revoked signer, or updated test policy can disqualify a previously eligible artifact D. The release service should **evaluate at decision time**, record the policy revision, and handle existing deployments via incident/exception workflows without silently erasing history.

## 10. Permissions and Trust Boundaries Before Promotion

~~~mermaid
flowchart TD
    CI["Trusted CI identity: publish D"] --> REG["Artifact registry"]
    REG --> CAND["Verified candidate D"]
    DEV["Developer/service owner"] --> REQUEST["Promotion request"]
    CAND --> REQUEST
    CAND --> RELEASE["Release policy authority"]
    REQUEST --> RELEASE
    RELEASE -->|"Allowed"| CD["CD identity: deploy/pull D"]
    RELEASE -->|"Blocked"| ERROR["Reason + next action"]
    CD --> RUN["Environment workload: pull-only"]
~~~

| Principal | Typical allowed actions | Disallowed by default |
| --- | --- | --- |
| Developer team owner | View candidates, request promotions per role | Push directly to production registry |
| Trusted CI publish job | Publish artifacts to designated repository | Registry admin, deploy to any environment |
| Untrusted PR job | Run tests in bounded sandbox | Sign releases/push to protected repositories |
| Release service | Verify digest/evidence, record decisions | Mutate artifact bytes |
| CD/GitOps controller | Apply digest/config per target and policy | Rebuild images to deploy |
| Runtime pull principal | Pull permitted artifacts/repositories | Push or delete artifacts |
| Platform operator | Operate registry/CD and incidents | Bypass data ownership/approvals |
| Security/approval authority | Update policies/approve per rights | Alter test results/provenance |

### 10.1. Publishing Does Not Grant Production Access

CI successfully pushing D does not mean D enters production. Production authorization depends on release policy, environment scope, classification, owner, and gates. CD/admission must enforce critical rules at the **target**, not just behind a portal button.

### 10.2. Never Let Arbitrary Workflows Pick Environments

<code>targetEnvironmentRef</code> must resolve via catalog/permissions. Never let callers pass cloud account IDs, raw kubeconfigs, or CD project admin URLs for the integration token to execute on their behalf.

## 11. Environment Contract: What Different Environments Require

A standard promotion flow should publish **requirements by environment class**:

| Condition | Development/sandbox | Staging | Production |
| --- | --- | --- | --- |
| Build provenance | Per trust profile | Required for standard candidates | Required, trusted builder |
| Test suites | Fast feedback and unit | Integration/contract/smoke | Release suite and env-specific checks |
| Artifact digest | Recommended/required on golden path | Required | Required |
| SBOM/signature | Per product class | Checked per policy | Verified per production policy |
| Approval | Can be automatic | Usually automatic when policy passes | Risk-based/owner/change approval |
| Network/identity | Non-prod scopes | Staging identity | Production-scoped identity |
| Config secret refs | Dev | Staging | Production, no secret exposure |
| Rollout | Direct or basic rolling | Rolling/canary test | Progressive, canary/rollback strategy |
| Observability | Build/runtime logs | Smoke + health | SLOs, error budgets, on-call |
| Retention | Shorter if valid | Tied to candidates/releases | Protects running and rollback candidates |

This is an **illustrative framework**, not a mandate for every industry. Do not copy heavy production gates onto personal experiments if doing so slows feedback needlessly. Conversely, never use sandbox policies to release to production.

### 11.1. What Role Does Staging Play?

Staging validates **D's behavior when deployed with production-like configuration**, network/auth, migration compatibility, and rollout mechanics. However, staging differs in data volume, IAM, regions, traffic, and downstreams, so staging tests **never replace** production admission and post-deploy checks.

### 11.2. Environment Promotions Need Not Be Strictly Linear

Organizations may follow dev → QA → staging → production or sandbox → integration → production-canary → production, and support hotfixes under dedicated policies. Publish an **environment graph and edge policies** rather than hardcoding "everything goes through three linear steps" when real architectures differ.

## 12. Separating Runtime Config from the Image

This is what makes a single digest genuinely reusable.

### 12.1. What Belongs in Runtime Configuration

- Logical database/queue/resource binding refs.
- Feature flags and application settings.
- Environment-specific endpoints/domains per contract.
- Workload identities, IAM, and secret references.
- Replicas/resources/timeouts per environment class.
- Network/routing and policy attachments.
- Canary percentages, rollout profiles, and health objectives.

### 12.2. Reference ConfigurationRevision

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    gitopsRepositoryRef: repository:org-rental/deploy-config
    gitopsCommit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
    policyRevisionRef: policy:org-rental/workload-prod-v6
  runtime:
    replicas: 3
    databaseRef: logical-db:org-rental/booking-production
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
    featureFlagsRef: feature-flags:org-rental/booking-prod-22
  rolloutProfileRef: rollout-profile:org-rental/production-canary
status:
  phase: Resolved
~~~

Never store plaintext secrets in manifests, images, attestations, the portal, or CI logs. **Secret rotation** can change runtime behavior without changing image digest or GitOps commit; track safe version metadata and observed state.

### 12.3. When Build-Time Config Is Unavoidable

Some frontend bundles or binaries require parameters embedded at build time. In those cases:

- Seek runtime configuration alternatives if feasible.
- If baking config is required, identify separate **artifact variants** and digests.
- Never claim different variants are "the same artifact."
- Produce evidence and release policies per variant.
- Document build-once boundaries in the product contract so developers are not misled.

Stuffing plaintext production secrets into an image "for easy promotion" is a security anti-pattern.

## 13. PromotionRequest: Controlled Self-Service Request

A release request can point to an **artifact record, target environment, and configuration revision**.

~~~yaml
apiVersion: idp.example/v1
kind: PromotionRequest
metadata:
  name: booking-api-prod-42
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  artifactRef: artifact:org-rental/artifact-booking-api-build-381
  expectedDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  sourceEnvironmentRef: environment:org-rental/staging
  targetEnvironmentRef: environment:org-rental/production
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  reason: "Release booking API per verified change"
~~~

This is **request intent**, not proof of success. A source environment may be omitted if policy lets a verified artifact enter the target directly; when a source field is present, clarify whether policy requires **evidence from that source environment** or simply records provenance.

### 13.1. Why Include <code>expectedDigest</code>?

If a user selects an artifact record whose mapping shifted due to inconsistent state, <code>expectedDigest</code> lets the server detect the conflict. The server must still **independently query and verify the registry object**, never trusting a client-supplied digest to self-approve.

### 13.2. Restricted Write Permissions

Callers can request promotions, yet cannot submit <code>status.phase=Succeeded</code>, <code>approvalGranted=true</code>, <code>signatureVerified=true</code>, or <code>runtimeReady=true</code>. Those are observed/authority-owned fields.

## 14. PromotionDecision and ReleaseRecord

~~~yaml
apiVersion: idp.example/v1
kind: PromotionDecision
metadata:
  id: decision-booking-prod-42
spec:
  requestRef: promotion-request:org-rental/booking-api-prod-42
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  targetEnvironmentRef: environment:org-rental/production
  approvedConfigRevisionRef: config-revision:org-rental/booking-production-19
  policyRevisionRef: policy:org-rental/release-prod-v5
  evaluatedEvidenceRefs:
    - test-report:org-rental/booking-api-381
    - provenance:org-rental/booking-api-381
    - signature:org-rental/booking-api-381
    - staging-verification:org-rental/booking-api-42
  approvalRef: approval:org-rental/change-42
status:
  decision: Allowed
  evaluatedAt: "2026-12-01T09:00:00Z"
~~~

The existence of a record named like this **does not guarantee** a legitimate decision unless created by an authorized policy authority. Status fields must be access-controlled and audited.

### 14.1. What Must the Decision Bind To?

At minimum, record:

- Artifact digest D.
- Target environment/class.
- Approved configuration revision or config boundaries where applicable.
- Policy revision and data snapshot/evidence refs used.
- Caller, approver, and timestamps.
- Remaining conditions to verify at deployment.
- Expiry/revocation rules when required by policy.

If approval covers D+P19, never reuse that approval to deploy D with P22 if P22 alters material risk.

### 14.2. Promotion Results Do Not Replace Deployment Results

The promotion service may return <code>Eligible</code> while a GitOps PR remains unmerged or the runtime has not converged. The portal must display **eligibility**, **deployment operation**, and **observed runtime revision** separately.

## 15. States of a Promotion Flow

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> AwaitingEvidence: Missing required evidence
    Validating --> AwaitingApproval: Policy requires approval
    Validating --> Eligible: Gates passed
    AwaitingEvidence --> Validating: Evidence resolved
    AwaitingApproval --> Eligible: Approved and revalidated
    Validating --> Rejected: Policy denied
    AwaitingApproval --> Rejected: Approval denied
    Eligible --> Dispatching: Target deployment requested
    Dispatching --> Progressing: CD acknowledged
    Progressing --> Ready: Target digest/config observed healthy
    Progressing --> Failed: Rollout failed
    Dispatching --> Unknown: Dispatch result uncertain
    Unknown --> Progressing: Reconciled
    Failed --> [*]
    Rejected --> [*]
    Ready --> [*]
~~~

This is an **illustrative composite state machine**. Real systems should separate **PromotionOperation**, **ReleaseEligibility**, and **DeploymentOperation** so nobody mistakes <code>Ready</code> for a property of the policy decision itself. If rendering a composite state machine in UI, show each source's sub-status clearly.

### 15.1. Accepted Differs from Eligible and Ready

- <code>Accepted</code>: API received the request.
- <code>Eligible</code>: policy approved the artifact for the target.
- <code>Dispatched</code>: request sent to CD/GitOps.
- <code>Progressing</code>: runtime converging.
- <code>Ready</code>: digest/config/health confirmed on the target revision.
- <code>Unknown</code>: insufficient evidence; not synonymous with Failed.

### 15.2. Clear Terminal Definitions

An operation can terminate in <code>Succeeded/Failed/Cancelled/Rejected</code>; <code>AwaitingApproval</code> is a waiting state requiring timeouts/expiry and next actions. Never leave clients hanging forever if an approver leaves the company.

## 16. Self-Service APIs: Request, Inspect, Promote

Illustrative endpoints:

~~~http
GET  /api/v1/components/{componentId}/release-candidates
GET  /api/v1/artifacts/{artifactId}/eligibility?environment=production
POST /api/v1/promotions
GET  /api/v1/promotions/{promotionId}
GET  /api/v1/operations/{operationId}
GET  /api/v1/deployments/{deploymentId}/revision
POST /api/v1/deployments/{deploymentId}:rollback
~~~

Endpoint names depend on organizational conventions. Direct rollback actions need not be exposed to callers if only CD/GitOps controllers may mutate desired deployments.

### 16.1. Example Request

~~~http
POST /api/v1/promotions HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-d-prod-p19-change42

{
  "componentRef": "component:org-rental/booking-api",
  "artifactRef": "artifact:org-rental/artifact-booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "targetEnvironmentRef": "environment:org-rental/production",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-canary"
}
~~~

### 16.2. Accepted Response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-promote-42

{
  "promotionId": "promotion-booking-prod-42",
  "operationId": "op-promote-42",
  "phase": "Validating",
  "links": {
    "operation": "/api/v1/operations/op-promote-42",
    "promotion": "/api/v1/promotions/promotion-booking-prod-42"
  }
}
~~~

Never return <code>200 Ready</code> merely because the request passed validation. Policy checks, registry replication, or approvals may still be pending.

### 16.3. Useful Error Envelope

~~~json
{
  "error": {
    "code": "PROMOTION_EVIDENCE_MISSING",
    "category": "policy",
    "message": "Artifact lacks required evidence for production eligibility.",
    "retryable": false,
    "artifactRef": "artifact:org-rental/artifact-booking-api-build-381",
    "violations": [
      {
        "requirement": "STAGING_SMOKE_TEST_FOR_DIGEST",
        "reason": "EVIDENCE_SUBJECT_NOT_FOUND"
      }
    ],
    "nextActions": [
      {
        "action": "RUN_APPROVED_STAGING_VERIFICATION",
        "label": "Run staging verification for the selected digest"
      }
    ],
    "requestId": "req-promotion-42"
  }
}
~~~

Errors must clarify **which rule failed, who owns remediation, and whether retry is valid**—without leaking other tenants' resources.

## 17. Promotion Pipeline: Where Are Gates Enforced?

A sound promotion pipeline:

~~~mermaid
flowchart TD
    REQUEST["Promotion request D + target E + config P"] --> AUTH["Authn/Authz + ownership + tenant"]
    AUTH --> DIGEST["Registry: verify digest D exists"]
    DIGEST --> TRUST["Provenance/signature/SBOM checks"]
    TRUST --> TEST["Required tests + staging evidence"]
    TEST --> CONFIG["Validate config P and environment policy"]
    CONFIG --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Yes"| WAIT["Approval workflow"]
    APPROVAL -->|"No"| DECIDE["Promotion policy decision"]
    WAIT --> DECIDE
    DECIDE -->|"Allowed"| DISPATCH["CD/GitOps desired D + P"]
    DECIDE -->|"Denied"| BLOCK["Blocked + reason/next action"]
    DISPATCH --> OBS["Observe rollout and target digest"]
    OBS --> HEALTH{"Current revision Ready?"}
    HEALTH -->|"Yes"| SUCCESS["Deployment success"]
    HEALTH -->|"No"| REMEDIATE["Investigate / pause / rollback"]
~~~

### 17.1. Pre-Promotion Gates

- Artifact exists and is not quarantined/revoked.
- Repository/source/caller/target are valid.
- Builder identity, provenance, and signature meet policy.
- Required tests bind to the exact subject.
- No blocking vulnerabilities/license violations per risk policy.
- Staging or prior-stage evidence is valid if required.
- Config revision is allowed for target and contains no secrets.
- Approval/change policy is satisfied.

### 17.2. Gates at Deployment/Admission

Do not check solely at the portal. CD/admission at the target should verify release eligibility, digest, and workload policy, preventing callers from bypassing the portal to deploy unapproved images.

### 17.3. Post-Rollout Gates

- Observed runtime digest matches desired digest.
- Effective configuration matches the approved revision where observable.
- Readiness/health satisfies contract.
- Canary metrics pass against baseline and published thresholds.
- Rollout does not breach SLOs/critical dependencies.

A failing post-deploy gate does not flip CI BuildRun from Succeeded to Failed; it is a failure of the current deployment/release operation.

## 18. Separating Approval from Verification

Approvers can authorize deployment risk within a change window, yet **cannot turn an invalid signature into a valid one**. Conversely, a properly signed image does not automatically earn production deployment permission.

| Decision | Authority | Example |
| --- | --- | --- |
| Artifact integrity | Registry/verifier | Digest exists, signature subject matches |
| Source/build trust | Supply-chain policy | Trusted builder/approved source |
| Tests accepted | Quality policy | Required suites match subject |
| Configuration valid | Platform/security policy | Network/IAM/secret references |
| Change approval | Authorized approver/workflow | Timing and business risk |
| Deployment permission | Environment/CD authority | Component/target entitlement |
| Rollout healthy | Runtime/CD observer | SLOs and Ready conditions |

### 18.1. Avoiding Two Competing Approval Authorities

If existing CD already enforces production environment approvals, the IDP should **delegate to/display** that authority's status or establish clearly documented layered approvals. Never add a separate portal "approved" Boolean that bypasses native approvals.

### 18.2. Scope Approvals to Exact Subjects

An approval can bind to D, P19, production region A, policy v5, and an expiration window. Changing target region or material config requires checking whether approval remains valid—never treat "approved booking-api" as an unbounded grant.

## 19. Environment Models and Promotion Graphs

~~~mermaid
flowchart LR
    C["Verified candidate D"] --> DEV["dev/sandbox"]
    DEV --> INT["integration"]
    INT --> STAGING["staging"]
    STAGING --> CANARY["production canary"]
    CANARY --> PROD["production full"]
    C --> HOTFIX["Emergency exception path"]
    HOTFIX --> CANARY
~~~

Illustrative graph. Emergency paths must never silently **drop signatures/provenance or allow uncontrolled production access**. They may shorten review steps or observation windows under governed break-glass procedures.

### 19.1. Policy-Annotated Graph Edges

Instead of hardcoding a fixed sequence of stages, model **promotion edges**:

| Edge | Illustrative conditions | Decision owner |
| --- | --- | --- |
| Candidate → development | Build profile and environment permissions | Developer/IDP policy |
| Development → staging | Required integration/contract checks | Quality policy |
| Staging → production canary | Provenance + approval + staging evidence | Release authority |
| Canary → production full | Canary health/SLO gates | Progressive CD controller |
| Production → region B | Regional capacity/compliance/pull readiness | Release/environment policy |
| Emergency → production canary | Break-glass scope + audit + baseline security | Authorized incident workflow |

Edges can reference **exact artifact digests and configuration revisions**, not merely source stage names.

### 19.2. Do Not Attach "Passed Staging" Permanently to an Artifact

If staging evidence from an older D+S no longer satisfies a new production policy, re-verify or gather fresh evidence. A bare "passed-staging" label lacking subject, timestamp, and policy revision is untrustworthy.

## 20. Progressive Delivery: Production Canaries and Rollouts

A production promotion need not shift 100% of traffic immediately. CD can deploy D to a canary and monitor before expanding.

~~~mermaid
stateDiagram-v2
    [*] --> Admitted
    Admitted --> Canary
    Canary --> Evaluate
    Evaluate --> Paused: Metric inconclusive
    Paused --> Evaluate: Resume after review
    Evaluate --> Expand: Health gates passed
    Evaluate --> Aborted: Health gates failed
    Expand --> Complete: All targets Ready
    Expand --> Aborted: Regression
    Complete --> [*]
    Aborted --> [*]
~~~

### 20.1. Gate Signals

| Signal | Meaning | Watch out for |
| --- | --- | --- |
| HTTP/server error rate | Request failures | Separate app vs dependency faults |
| Latency p95/p99 | User impact | Requires representative traffic volume |
| Pod readiness/restarts | Container health | Does not replace business SLOs |
| Queue lag/retry rate | Worker/consumer behavior | Can spike due to upstream volume |
| Database errors/connections | Data-path regressions | Migrations and pool configuration |
| Business success rate | Completed bookings | Requires context and privacy care |
| Resource utilization | CPU/memory/GC | Compare against workload baseline |
| Alert/incident severity | Operational risk | Tie to onset time and blast radius |

**Never treat thresholds like 1% errors or 5 minutes of observation as universal rules.** Thresholds, windows, and actions must reflect SLOs, traffic levels, service tier, and risk tolerance.

### 20.2. Canary Uses the Same Digest with Different Traffic Scope

Both canary and full deployment run D. They differ in **traffic share, replica count, and rollout state**—never by building a fresh image. If D only runs 1/20 replicas, overall status should report "canary running" rather than "production full Ready."

### 20.3. When Canary Results Are Inconclusive

Too little traffic, broken telemetry, or noisy metrics → enter <code>Inconclusive/Paused</code> or trigger manual review; never auto-mark Passed or Failed without sufficient evidence.

## 21. Desired, Effective, and Observed: Preventing False Greens

An admitted DeploymentIntent does not mean the runtime has converged.

~~~yaml
metadata:
  id: deploy-booking-prod-42
  generation: 5
spec:
  environmentRef: environment:org-rental/production
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-production-19
effective:
  resolvedGeneration: 5
  policyRevisionRef: policy:org-rental/release-prod-v5
  rolloutProfileRef: rollout-profile:org-rental/production-canary
status:
  phase: Progressing
  observedGeneration: 4
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-production-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: PreviousRevisionHealthy
      status: "True"
      reason: ServingTraffic
~~~

Here production **is still serving the older revision**; do not report deploying D/P19 as successful.

### 21.1. Core Concepts

- **Desired:** D+P19 was requested.
- **Effective:** D+P19 resolved through policy/placement/rollout.
- **Observed:** live runtime confirms actual digest/config.
- **Ready:** mandatory conditions for the active revision are satisfied.
- **Operation succeeded:** a change operation completed per contract; never alters build history.

### 21.2. Policy Changes Independently of Desired Spec

With DeploymentIntent generation 5 unchanged, release policy could shift to v6. To verify production meets the new standard, track **effective/policy revision** and matching observations—not generation alone.

### 21.3. Stale Observations

If CD becomes unreachable, an aging <code>lastObservedAt</code> must transition status to <code>Unknown/Stale</code> per freshness policy rather than showing "Ready" forever.

## 22. GitOps Integration: Promoting via Desired Source

When CD uses GitOps, the IDP must not patch Kubernetes directly to swap images. The clean path updates the repository holding **desired deployment state**.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Promotion API
    participant POL as Release Policy
    participant REG as Artifact Registry
    participant GIT as GitOps Repo
    participant CD as CD Reconciler
    participant RUN as Runtime
    Dev->>IDP: Promote artifact D to production
    IDP->>REG: Verify digest D and evidence
    IDP->>POL: Evaluate D + config P + target
    POL-->>IDP: Allowed + decisionRef
    IDP->>GIT: Create change/PR pinning D + P
    GIT-->>IDP: Change ID, status
    GIT->>CD: Desired commit after merge
    CD->>RUN: Reconcile image D + config P
    RUN-->>CD: Observed digest/config/health
    CD-->>IDP: Verified deployment status
    IDP-->>Dev: Promotion + rollout outcome
~~~

### 22.1. Two Separate Commits

- **Application commit C:** source that built artifact D.
- **GitOps config commit G:** desired deployment pointing to D and P.

Never conflate the two. A config-only change produces a new GitOps commit even while image D stays unchanged.

### 22.2. Merged Does Not Equal Ready

A merged PR only proves the desired source changed. The CD controller may not have synced yet, may fail pulling the digest, or rollout may fail. The IDP must wait for the **observed revision** from CD/runtime.

### 22.3. No Dual Writers

If GitOps owns <code>booking-api</code>, an IDP directly patching cluster images gets reverted by GitOps. Maintain **one write path** for the same resource/field; migrating authority requires a controlled cutover.

## 23. Registry Models: Single Store, Trust Zones, and Mirrors

### 23.1. Pattern A — Single Immutable Registry

Artifact D is stored once. The release service authorizes staging/production runtimes to pull per policy. Benefit: zero duplicate bytes; requires tight entitlement control so targets never pull unreleased artifacts.

### 23.2. Pattern B — Per-Stage or Per-Trust-Zone Repositories

Candidate D is published to a build repository, then the promotion service **copies identical content** to a release repository. Read/write grants follow trust zones, strengthening governance and network isolation while requiring target object verification.

### 23.3. Pattern C — Multi-Region Replicas

Artifact D replicates near production runtimes. Track <code>SourceVerified</code>, <code>TargetObjectAvailable</code>, <code>TargetDigestVerified</code>, and <code>TargetPullAuthorized</code> prior to rollout.

| State | Ready to deploy against target mirror? |
| --- | --- |
| Source D verified, missing on target | No, unless policy permits approved source-pull fallback |
| Target has matching tag, digest unverified | Insufficient |
| Target holds digest D and valid pull rights | Conditionally yes, pending release/admission/health |
| Target digest shifted due to manifest rewrite | Must re-evaluate content identity/evidence |
| Target artifact quarantined | Disallow new deployments per policy |
| Target pull token expired | Unusable despite existing bytes |

### 23.4. When Copying Changes the Digest: Be Honest

Not every mirror/copy tool preserves manifest bytes; media-type conversion, manifest rewriting, or index alteration can change digests.

- If target preserves manifest/index bytes and digest, verify D as published.
- If digest becomes D2, **D2 is a distinct content identity**. Document how D2 differs, verify bytes/semantics, and generate/verify attestations/eligibility bound to D2.
- Never claim "deployed the same digest D" when runtime actually pulls D2.
- If the product requires **exact artifact identity preservation**, select digest-preserving copy tooling or document the limitation explicitly.

## 24. OCI Multi-Platform: Promoting the Exact Subject

An OCI image can be a single-platform manifest or an image index referencing multiple platform manifests.

~~~text
OCI image index digest I
    ├── linux/amd64 manifest digest A
    └── linux/arm64 manifest digest B

Production rollout references I.
Runtime selects A or B by node architecture.
~~~

If tests only ran on amd64 yet production includes arm64 nodes, never claim "all platforms fully tested" for I. Build profiles and release policies need a **supported platform matrix** with target-appropriate evidence.

### 24.1. Avoid Mutable Tags in Deployments

A release UI may let humans browse tags, yet the server must **resolve digest I/D at admission time** and pin it. If the tag moves between approval and rollout, deployment continues using the approved content—or surfaces a conflict if required by contract.

### 24.2. Signatures Bind to Specific Subjects

Verifiers must confirm signatures/provenance match the exact digest deployment will pull, issued by an approved signer/trust root. A signature on digest A does not automatically validate index I or manifest B under every policy.

## 25. Idempotency, Concurrency, and Race Conditions

Promotion flows are long-lived and exposed to retries, timeouts, and concurrent users.

### 25.1. Retrying the Same Request

~~~text
Caller POST /promotions with key K, payload (D, prod, P19).
IDP creates operation O42.

Client times out, resends same K and payload.
→ Returns same O42 / current status.

Caller reuses K but switches digest to D2.
→ Conflict; never repurposes O42 for a different intent.
~~~

Scope <code>Idempotency-Key</code> by caller/tenant/action and request fingerprint—never just tag or commit.

### 25.2. Two Competing Promotions

Suppose user A promotes D1 → production while user B promotes D2 → production. Without concurrency control, an older request arriving late could overwrite the newer one.

Solutions:

- Fetch current desired deployment revision/ETag.
- Enforce optimistic concurrency or a per-component+environment release queue/lock.
- Define clear ordering and supersession semantics.
- Return <code>CONCURRENT_PROMOTION_CONFLICT</code> on stale revisions rather than silently overwriting.
- Log actors and affected operation IDs.

### 25.3. Unknown Dispatch Result

If the API invokes CD successfully yet drops the connection before saving the native deployment ID, blind retries spawn duplicate rollouts. Record <code>DispatchUnknown</code> and look up the native operation by correlation/desired revision before re-sending. Never promise exactly-once execution when the backend lacks support.

### 25.4. Webhooks Can Arrive Duplicate or Late

A generation-4 <code>RolloutCompleted</code> event arriving after a gen-5 <code>Progressing</code> event does not mean gen-5 is Ready. Always check <code>deployment ID + generation/effective revision + source</code> before updating observed state.

## 26. Error Taxonomy and Next Actions

| Illustrative error code | What went wrong? | Owner / next step |
| --- | --- | --- |
| <code>ARTIFACT_NOT_FOUND</code> | Selected digest missing from registry | Check ref/retention, platform/CI owner |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Content/evidence mismatch | Halt, investigate integrity |
| <code>UNTRUSTED_BUILDER</code> | Builder identity lacks trust | Rebuild via trusted profile |
| <code>REQUIRED_TEST_EVIDENCE_MISSING</code> | Missing matching test subject | Run additional verification |
| <code>STAGING_VERIFICATION_STALE</code> | Staging evidence expired or wrong revision | Re-run staging tests per policy |
| <code>ARTIFACT_QUARANTINED</code> | Artifact blocked from release | Security/owner remediation |
| <code>CONFIG_POLICY_DENIED</code> | Config P violates env boundaries | Fix config/secrets/IAM refs |
| <code>APPROVAL_REQUIRED</code> | Missing authorized decision | Request approval |
| <code>APPROVAL_EXPIRED</code> | Approval no longer valid | Re-approve per policy |
| <code>NOT_AUTHORIZED_FOR_TARGET</code> | Caller lacks production permission | Check entitlements/team |
| <code>REGISTRY_REPLICATION_PENDING</code> | Target lacks image D | Wait for verified target or approved fallback |
| <code>RUNTIME_PULL_DENIED</code> | CD/nodes lack pull access | Fix scoped grant/token |
| <code>PROMOTION_CONFLICT</code> | Desired revision changed mid-request | Read latest revision and review |
| <code>DEPLOYMENT_DISPATCH_UNKNOWN</code> | Unclear if CD received request | Reconcile native request |
| <code>ROLLOUT_HEALTH_FAILED</code> | Canary/rollout missed SLOs | Pause/rollback/runbook |
| <code>OBSERVATION_STALE</code> | CD/runtime stopped updating status | Do not fake Ready; check telemetry |
| <code>ROLLBACK_INCOMPATIBLE</code> | Older version incompatible with live data/config | Forward-fix or migration plan |

### 26.1. Error Envelope

~~~json
{
  "error": {
    "code": "RUNTIME_PULL_DENIED",
    "category": "deployment",
    "message": "Production runtime is not authorized to pull the selected artifact.",
    "retryable": false,
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "targetEnvironmentRef": "environment:org-rental/production",
    "nextActions": [
      {
        "action": "VERIFY_RUNTIME_PULL_GRANT",
        "label": "Verify runtime pull permissions in the target environment"
      }
    ],
    "operationId": "op-promote-42",
    "requestId": "req-promotion-42"
  }
}
~~~

Base <code>retryable</code> on error nature: registry timeouts can retry with backoff, whereas authz denials require fixing permissions first. Never expose secret values or other tenants' configurations in errors.

## 27. Rollback and Forward-Fix During Production Incidents

Post-canary, new digest D may introduce errors. "Rollback" must specify **which artifact, which config, and which data state** to restore.

### 27.1. Known-Good Deployment

~~~yaml
# Illustrative known-good record
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
knownGood:
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  configurationRevisionRef: config-revision:org-rental/booking-production-18
  releaseRef: release:org-rental/booking-api-prod-41
  observedHealthRef: health:org-rental/booking-prod-41
  verifiedAt: "2026-11-30T17:00:00Z"
~~~

A **known-good** target is not just a <code>previous</code> tag. It requires digest, config, policy/approval, and timestamped observed health.

### 27.2. Rollback Is a New Deployment Operation

1. Stop or pause the current rollout.
2. Confirm the known-good artifact exists in registry and is pullable.
3. Check compatibility across DB schemas, event contracts, feature flags, and secrets.
4. Obtain approval/emergency authorization per policy.
5. Submit a new deployment intent to the old digest/config, preserving history.
6. Observe the live runtime revert and regain health.
7. Record the incident, causality analysis, and follow-up fixes.

### 27.3. Why Rollback Is Not Always Safe

If new D wrote data under an incompatible schema, old D may fail to read it—or old D may harbor a revoked vulnerability. Such cases call for a **forward-fix**, compatibility shim, or data recovery workflow rather than forcing a rollback just to turn the UI green.

### 27.4. Artifact Retention for Rollback

Production image D and known-good rollback candidates must be retained per policy. Garbage collection must query release/deployment refs and holds rather than deleting based on tag age.

## 28. Configuration and Database Migrations During Promotion

Artifact D stays identical between staging and production, yet data mutations can complicate rollbacks.

### 28.1. Rollout Sequencing with Database Schemas

A compatible migration often follows **expand → migrate → contract**:

1. Expand the schema so both old and new app versions operate safely.
2. Deploy new application D and monitor.
3. Backfill/switch data or traffic as planned.
4. Drop old columns/behaviors only after old consumers no longer depend on them.

Not all DB changes fit this pattern; verify schemas, data volume, locking, rollback envelopes, and owners.

### 28.2. Do Not Bundle Arbitrary Migrations Into App Images

A service may ship **application image** and **migration bundle** as two separate artifacts with distinct digests, evidence, and ordering contracts. When migrations run inside the app image, still log explicit operations, outcomes, and idempotency. Avoid running destructive migrations on every pod startup without coordination.

### 28.3. Staging Tests Do Not Prove Production Data Compatibility

Staging holds smaller datasets and different permissions. Production gates must assess real data migration impact, SLOs, and recovery options—never promise "zero downtime" solely because D booted on staging.

## 29. Hotfixes and Exception Paths

Production incidents may require a hotfix before completing a lengthy staging cycle. An emergency path **must still identify artifact D-hotfix, trusted builder, digest, and release authority**.

~~~text
Incident opens
  → protected hotfix source C-hotfix
  → trusted CI build → D-hotfix
  → minimum required tests/evidence per emergency policy
  → emergency approval with owner + expiry + audit
  → production canary within safe limits
  → verify observed digest/health
  → follow-up tests, review, and closure
~~~

### 29.1. Never "Fix Production" by Overwriting the Same Tag

If image bytes change while keeping the <code>production</code> tag, audits and rollbacks become untrustworthy. Mint a new artifact digest, new record, and separate release decision.

### 29.2. Break-Glass Must Expire and Be Audited

An emergency approval can shorten wait times yet requires scope, reason, approver, expiration, incident reference, and follow-up. Never let emergency paths become the default shortcut skipping tests and provenance.

### 29.3. Do Not Forget Other Environments

After a production hotfix, reconcile branches/release history and other environments so an older build does not overwrite the hotfix later. This requires clear release graphs and concurrency policies.

## 30. Observing the Promotion Product: DX and Operations

| Metric | Reference measurement | What improves |
| --- | --- | --- |
| **Time from artifact verified to staging Ready** | D verified → observed staging Ready | Self-service speed |
| **Time from staging Ready to production Eligible** | Staging complete → policy approval | Release gate friction |
| **Time from Eligible to production Ready** | Decision allowed → observed Ready | CD/rollout efficiency |
| **Promotion lead time** | Request → release/deployment outcome | Overall experience |
| **Same-digest promotion rate** | % of prod deployments matching approved candidate digest | Artifact integrity |
| **Rebuild-at-promotion incidents** | Occurrences of rebuilding images along promotion | Invariant violations |
| **Evidence validity coverage** | % of releases with subject/trust-matched evidence | Control quality |
| **Policy rejection clarity** | % of denials with reason and next action | Self-remediation |
| **Approval waiting time** | Wait duration by risk class | Governance streamlining |
| **Canary false-green rate** | Reported passed yet runtime/SLO failed | Progressive delivery trustworthiness |
| **Deployment drift/stale rate** | Desired/observed mismatches or stale data | Orchestration and freshness |
| **Rollback success and latency** | Restoring known-good within policy | Recovery readiness |
| **Duplicate promotion rate** | Unintended duplicate operations | Idempotency/trigger ownership |
| **Support escalations per 100 promotions** | Tickets requiring platform intervention | Self-service quality |
| **Developer satisfaction** | Post-promotion feedback | Internal product value |

### 30.1. Do Not Measure Speed Alone

A fast production path achieved by stripping all gates invites severe risk. Pair speed with reliability, evidence quality, security incidents, and rollback/forward-fix rates.

### 30.2. Segment by Risk Tier

A sandbox service and a payment/booking-critical service need different gates. Report metrics segmented by environment class, criticality, rollout strategy, platform/backend, and change complexity.

### 30.3. Prioritize Self-Service Error Resolution

When blocked, developers should immediately see artifact D, missing conditions, test/evidence links, and the required approver/path. If they constantly message the platform team asking "why isn't this promoting?", self-service is falling short.

## 31. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Rebuilding from source for production | Production artifact differs from staging | Build once, promote same digest |
| Relying on branches/tags instead of digests | Mutable references, untraceable | Pin verified digests |
| Assuming same commit = same image | Toolchains/dependencies may shift | Record build inputs and digests |
| Tagging <code>prod</code> = approval | Lacks trust/evidence | Policy-driven release decisions |
| Reusing D1's test report for D2 | False evidence | Subject-aware verification |
| Checking only that a signature exists | Could be signed by an untrusted signer | Verify identity/trust root/digest |
| Treating SBOMs as "guaranteed safe" | Misses vulnerabilities/quality checks | Scan, triage, policy |
| Staging Ready = production Ready | Environments differ, prod hasn't run | Target-specific observation |
| Baking production secrets into images | Leakage, breaks reuse | Runtime secret refs |
| Mirror-copying without digest check | Subject can change | Verify target manifest/evidence |
| Runtime pulling with CI publish tokens | Overly broad permissions | Identity separation |
| Portal approves while native CD blocks/bypasses | Dual authorities | Clear delegation and target enforcement |
| IDP directly patches GitOps-managed runtimes | Drift and writer conflicts | Update desired GitOps source |
| HTTP 202 returned as "Deployed" | False green | Operation + observed status |
| Blindly retrying dispatch on timeout | Duplicate rollouts | Correlation/reconciliation |
| Old webhooks overwriting newer generations | Stale status | Transition/generation checks |
| Advancing canary to 100% without metrics | Wide outage blast radius | Progressive gates + pause |
| Rolling back only via <code>previous</code> tag | Tag moved / config differs | Known-good digest+config |
| Deleting old images immediately after deploy | Breaks rollbacks | Dependency-aware retention |
| Omitting config-only changes from release audit | Cannot pinpoint root causes | Version configurations independently |
| Emergency paths without expiration | Permanent bypass | Scoped break-glass + audit |
| Forcing one workflow onto every workload | Hidden workarounds, fragile | Per-class promotion capabilities/profiles |
| Measuring only green deployments | Hides policy bypasses and approval waits | DX + trust + reliability metrics |

## 32. Contract Tests and Failure Scenarios

| Test case | Expected outcome |
| --- | --- |
| Promote D from staging to production | Production intent references **exact D** |
| Promotion request supplies mutable tag only | Rejected or digest resolved/pinned before admission |
| Same source C yet artifact D2 differs from D1 | Artifact-level evidence not reused on D2 |
| D missing required test subject | Blocked with reason code |
| Signature binds to a different digest | Not production-eligible |
| Builder signer outside trust root | Blocked by supply-chain policy |
| Previously Eligible artifact quarantined | New promotions blocked, reevaluation runs |
| Developer lacks production rights | Authz denied at API/backend |
| Caller submits <code>approvalGranted=true</code> | Ignored by policy decision |
| Staging D Ready, production D not pulled | Production not Ready |
| Runtime uses D yet config P differs from approved | Condition ConfigNotApplied/NotReady |
| 1/3 replicas still on old digest | Not FullRolloutReady |
| GitOps PR merged, CD not reconciled | Desired updated, observed pending |
| Release gate missing approval | WaitingForApproval or Denied per contract |
| Duplicate CI/CD webhook | No duplicate operation created |
| Delayed old generation success | Does not overwrite new generation |
| API timeout after CD dispatch | Reconciles before retrying |
| Concurrent D1/D2 promotions to same target | Clear conflict/supersession handling |
| Registry mirror tag matches, digest mismatches | Rejected or re-verified as new subject |
| Multi-arch release lacks arm64 evidence | Never marked all-platform verified |
| Canary metrics lack sufficient sample | Paused/Unknown, no fake Passed |
| Rollback candidate targeted by GC | GC blocked beforehand; runbook recovery |
| Old D rollback incompatible with new DB | Blocked/requires recovery plan |
| Secret version rotated while D unchanged | Observability records runtime config change |
| Production target CD unavailable | Unknown/Stale, no false green |
| Expired emergency approval | Rejected on new requests |

### 32.1. Properties to Preserve Across Tools

- **Digest preservation:** approved candidate digest matches live runtime digest at the target.
- **Evidence subject consistency:** reports/provenance/signers bind to exact D.
- **Authorization isolation:** callers, CI, CD, and runtimes hold strictly scoped actions.
- **Policy fidelity:** decisions bind to target, config, and policy revision.
- **No duplicate execution:** retries never spawn unintended rollouts.
- **Revision freshness:** Ready is proven against the active generation/effective revision.
- **Rollback safety:** known-good images/configs are retained and checked before rollback.
- **Audit completeness:** actor, operation ID, timestamp, and source of truth are clear.
- **No destructive surprises:** artifacts are never GC'd while held by deployments/rollbacks.

### 32.2. Tests Must Reach the Real Backend

If the IDP API rejects tag-only deployments while a CD runner still lets anyone deploy arbitrary tags directly, that guardrail is not truly enforced. Test **direct backend bypass** and **provider admission** using real principals safely alongside mocked unit tests.

## 33. Practice Exercise: Designing the Golden Path Promotion for booking-api

**Context:** <code>team-rentals</code> owns <code>booking-api</code>. CI builds an OCI image from protected commit C, publishes digest D, and emits unit/integration reports plus signed provenance. GitOps manages staging and production. Production requires change-manager approval and canary rollout; the runtime pulls images from a regional mirror. At deployment, the service connects to PostgreSQL with environment-specific secrets and feature flags.

### 33.1. Task A — Artifact and Promotion Model

1. Trace C → build B → test T → digest D → staging → production.
2. Assign sources of truth for commit, tests, artifact, approval, desired state, and observed state.
3. Write an ArtifactRecord with digest, builder/profile, and evidence refs.
4. Write a PromotionRequest for D and the production <code>configurationRevisionRef</code>.
5. Design a release decision capturing target, policy revision, approval, and evidence.
6. Explain why <code>tag:latest</code> is inadequate for promotion.

### 33.2. Task B — Config and Runtime

1. Write staging config S and production config P referencing the same digest D with distinct DB/secret refs.
2. Explain how to keep secrets out of images and provenance.
3. Describe how a GitOps PR pins D+P and how CD confirms rollout.
4. Define conditions <code>ArtifactVerified</code>, <code>ConfigApplied</code>, and <code>RolloutReady</code>.
5. If production runs 2 replicas of D and 1 of D-old, what must the UI report?
6. If a feature flag changes without altering the GitOps commit, how is the config version observed?

### 33.3. Task C — Gates, Security, and Rollout

1. Build a condition matrix for candidate → staging and staging → production.
2. Identify authoritative verification sources for builder, test reports, and signer; define subject checks.
3. Define permissions for developer, trusted CI, release service, CD, and runtime.
4. Diagram canary → evaluate → expand/abort with appropriate metrics and observation scopes.
5. Design approvals scoped to digest+target+config revision, avoiding generic approvals.
6. Explain why mirrors must verify digests and pull permissions before rollout.

### 33.4. Task D — Failures and Recovery

1. CI pushes D successfully yet policy cannot find provenance: what error returns, and what next action?
2. IDP times out after dispatching the deployment request: how are duplicate rollouts prevented?
3. Two developers simultaneously promote D1 and D2 to prod: how is concurrency handled?
4. Production canary degrades: how do you pause/roll back while protecting the known-good digest?
5. A DB migration already applied: why might D-old fail to roll back cleanly?
6. Design a runbook when the target registry mirror lacks D.
7. Pick five metrics measuring speed, trust, policy, and developer friction.

### 33.5. Reference Solution Approach

**Artifact:** source C is built by trusted CI into D; ArtifactRecord stores build run, profile, verified digest, and evidence. Staging/prod reference **D** without rebuilding.

**Config:** staging uses S, production uses P. CD deploys the approved config without baking production secrets into images. Observed Ready requires exact D and P—never inferred from a merged GitOps PR.

**Gates:** production verifies D exists, provenance/signatures are trusted, test reports match subjects, staging evidence exists, config policy passes, entitlements hold, and approval exists. Verifiers are authoritative and ignore client Booleans.

**Canary:** deploy D to a narrow slice, monitor error/latency/business SLOs with sufficient sample size, expand on pass; pause if inconclusive; abort/roll back per policy on fail.

**Recovery:** known-good records capture D-old+P-old and health evidence, verifying migration/schema/secret compatibility prior to rollback. Dispatch timeouts reconcile native runs; conflicts use optimistic concurrency.

**Metrics:** same-digest promotion rate, verified evidence coverage, Eligible → Ready lead time, stale/false-green incidents, and support escalations/100 promotions.

## 34. Self-Check Questions

**Question 1.** Does building the same source commit in staging and production guarantee identical image bytes?  
**Answer:** No. Two builds may use different base images, toolchains, dependencies, or timestamps.

**Question 2.** Does build once–deploy many mean every environment shares the same config?  
**Answer:** No. Only artifact content identity stays constant; configs, secrets, identities, policies, and rollouts vary per environment.

**Question 3.** Is tag <code>release-42</code> inherently immutable?  
**Answer:** No. Enforce registry immutability policies and verify digests.

**Question 4.** Is promotion the act of rebuilding an artifact with production env vars?  
**Answer:** Not in a build-once golden path. Inject production config at runtime.

**Question 5.** Is a Published artifact automatically production-eligible?  
**Answer:** No. Tests, trust, policies, approvals, and target conditions still apply.

**Question 6.** Is a cryptographically valid signature enough to release?  
**Answer:** No. Verify signer identity/trust root/subject digest and all other gates.

**Question 7.** Does staging Ready mean production Ready?  
**Answer:** No. Runtimes and configs must be observed separately per environment.

**Question 8.** Does a merged GitOps PR mean production already runs D?  
**Answer:** Not yet. CD must reconcile and confirm the observed digest.

**Question 9.** When CD says Running while 1/3 replicas still run D-old, is it FullRolloutReady?  
**Answer:** No, if the readiness contract requires all replicas/traffic on the new revision.

**Question 10.** If a mirror rewrites the OCI manifest changing digest D to D2, is it still "same digest"?  
**Answer:** No. Verify D2/semantics/evidence and reflect the true identity.

**Question 11.** Does production runtime need CI publish credentials?  
**Answer:** No. Runtimes only need scoped read/pull permissions.

**Question 12.** Does production approval prove tests passed?  
**Answer:** No. Approvals and verifications are distinct decision types.

**Question 13.** When the promotion API returns HTTP 202, can production be reported Ready?  
**Answer:** Not yet. 202 only means Accepted; wait for policy/CD/runtime results.

**Question 14.** Why include an idempotency key on requests?  
**Answer:** So retrying the same intent during network errors does not create duplicate operations.

**Question 15.** If an older event arrives after a newer event, can observed status regress?  
**Answer:** No. Use generation/correlation/state transition guards.

**Question 16.** If artifact D stays constant while a secret rotates, can app behavior change?  
**Answer:** Yes. Secret versions and effective runtime config have independent lifecycles.

**Question 17.** Is rolling back to image D-old always safe after database migrations ran?  
**Answer:** No. Data/schemas may lack backward compatibility.

**Question 18.** If a canary lacks sufficient data, should it auto-pass to move faster?  
**Answer:** No. Pause/Unknown or require review per risk policy.

**Question 19.** Should older artifacts be deleted immediately once a new deployment is Ready?  
**Answer:** No. Retain rollback candidates and audit records per policy.

**Question 20.** Does running the same digest in staging and prod guarantee production will not fail?  
**Answer:** No. Config, traffic, data, policies, and dependencies still differ.

## 35. Reliable Promotion Product Implementation Checklist

- [ ] Catalog tracks component owners, artifact repositories, runtime environments, and support routes.
- [ ] Build profiles produce immutable artifact digests from verified source revisions.
- [ ] Promotion never rebuilds images; deployments pin digests.
- [ ] Tests/provenance/SBOMs/signatures bind to exact subjects and pass verifier checks.
- [ ] Release candidates and release decisions maintain separate IDs and states.
- [ ] Product contract publishes environment classes and promotion graphs/gates.
- [ ] Runtime configuration keeps separate revisions/refs; secrets are never baked into artifacts.
- [ ] Caller, CI, release authority, CD, and runtime identities are separated.
- [ ] Production policies/approvals bind to digest, target, and config revision appropriately.
- [ ] Registries/target mirrors actually hold the digest and valid pull permissions.
- [ ] OCI multi-platform targets maintain corresponding matrices and evidence.
- [ ] The IDP invokes existing CD/GitOps without creating a competing writer.
- [ ] HTTP 202, approval, eligibility, and rollout Ready have distinct semantics.
- [ ] Desired/effective/observed states and generation/policy revisions are reconciled.
- [ ] Canary/progressive rollouts include health gates, pause, and abort.
- [ ] Idempotency, concurrency control, webhook deduplication, and reconciliation are tested.
- [ ] Error codes specify clear reasons, next actions, and support owners.
- [ ] Known-good digest+config pairs and artifact retention support rollbacks.
- [ ] DB migrations and secret rotations are evaluated during rollback/forward-fix.
- [ ] Emergency paths enforce scope/expiry/audit rather than unbounded bypasses.
- [ ] Contract/E2E tests verify both APIs and backend admission.
- [ ] Portal displays artifact D, config P, policies/gates, observed runtime, and freshness.
- [ ] Metrics track same-digest rate, verified evidence coverage, promotion lead time, and false greens.
- [ ] STEP 4 content was reviewed; specialist QA remains a distinct next step.

## 36. Summary

**Providing a same-artifact promotion flow across environments** transforms releasing into **a verifiable internal product contract**, where developers choose an immutable artifact candidate, target environment, and configuration; the platform verifies sources/evidence, enforces policies/approvals, uses existing CD/GitOps to deploy, and observes the runtime before declaring success.

The design centers on **never rebuilding between staging and production**, **never using mutable tags as identity**, **never conflating approval with verification**, **never inferring runtime Ready from a desired GitOps commit**, and **never letting identical artifacts excuse skipping environment-specific config controls**. Every condition binds to its exact subject, source of truth, and revision.

When the service catalog links source–build–artifact–release–deployment, templates invoke reusable promotion workflows, self-service APIs surface clear statuses and errors, guardrails enforce at the backend, and the platform measures journey lead times and reliability, the IDP helps teams **deliver the exact tested and verified bytes** into authorized environments. That is essential to operating an **Internal Developer Platform as an internal product**: speed, consistency, and recoverability coexisting across released software.
