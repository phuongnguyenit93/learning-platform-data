# Admission approval

## Lesson objectives

In the Kubernetes PAM chapter of the Privileged Access Management (PAM) module, **admission approval** is the practice of tying approval of a sensitive change to the allow/deny decision for requests at the Kubernetes API.

The problem does not stop at whether someone has permission to call the API. An organization also needs to know who approved the specific change, which object it applies to, whether it is still valid, and whether it matches permitted contents.

For example, an engineer may have permission to update a Deployment in a namespace. That should not mean arbitrary changes to images, workload identities, or sensitive configurations are allowed without additional control.

This lesson distinguishes Kubernetes mechanisms from organization-built approval models. Approval records, controller names, and pseudocode are illustrative designs, not built-in features or production-ready complete configurations.

After this lesson, you can:

- Distinguish authentication, authorization, admission, and human approval.
- Design approvals bound to the right principal, cluster, object, and change.
- Choose appropriate checking methods using policies or validating webhooks.
- Handle mutation, controllers, retries, dry-run, and expiration.
- Avoid self-declared annotations becoming proof of approval.
- Retain evidence from approval decision through actual outcome.

## 1. Where does admission sit in the processing path?

Admission runs after authentication and authorization, before changes are persisted. It applies to applicable mutating/writing operations and certain connections; read requests such as `get`, `list`, and `watch` do not pass through this layer. Therefore, admission cannot replace read-permission controls on Secrets. [Kubernetes: Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)

The control flow can be pictured as:

```text
User or workload sends request
             |
             v
Authentication: who is the subject?
             |
             v
Authorization: allowed to call this operation?
             |
             v
Admission: are contents and context acceptable?
             |
             v
Persist change if all relevant steps succeed
             |
             v
Controllers and workloads react to new state
```

A valid approval does not turn an unauthorized request into an authorized one. Conversely, having permission to update an object is not enough to prove the change was approved under organizational workflows.

PAM can participate in two distinct places:

- Granting API-calling capability inside a JIT window.
- Providing approval evidence for admission to verify a specific change.

The two complement each other. Do not grant `cluster-admin` by default simply because an approval-checking webhook exists.

### "Approval" does not mean waiting for a human inside the admission call

The design should decouple the approval step from the API call being checked. When approval is not ready, the request is denied with suitable guidance; the user or pipeline retries once valid approval exists.

Do not block a webhook call for minutes waiting for a manager to click approve. That creates a synchronous dependency that is hard to operate and unsuited to admission's fast-check role.

## 2. Threats admission approval must address

Suppose a pipeline is allowed to update a production application. An approver authorized changing the image from version A to version B. After approval, someone edits the manifest to:

- Use a different image.
- Select a stronger ServiceAccount.
- Add a volume holding sensitive data.
- Escalate container privileges.
- Switch the target namespace or object.
- Add an unplanned RBAC change.

If the system only checks an `approved=true` annotation, all of the above changes could pass through.

Thus, what must be approved is not an "approved" label, but **a well-defined change intent** together with enforceable constraints.

| Risk | Control question |
|---|---|
| Self-adding an approved annotation | Who holds authority to issue approval evidence? |
| Reusing approval for another object | Does approval bind cluster, namespace, object kind, and name? |
| Editing manifest after approval | Are approved contents or state transitions verified? |
| Reusing in another cluster | Does evidence restrict audience or cluster? |
| Compromised pipeline | Is the executing principal still constrained outside application logic? |
| Concurrent resubmissions | Are one plan, multiple admission attempts, and commit outcomes distinguished? |
| Bypassing policy via labels | Who can modify scope-selection or exemption labels? |
| Disabling webhooks | Who can modify admission configurations and enforcement components? |

The goal is not adding a click step for every operation. The goal is ensuring sensitive changes cannot exceed defined authority.

## 3. Out-of-band approval model for admission

An architecture can comprise four components:

```text
Requester or pipeline
    |
    | submits change plan
    v
PAM / approval system
    |
    | approves immutable plan
    v
Evidence store or approval issuer
    |
    | trusted state / verifiable evidence
    v
Admission validator
    |
    | allows or denies Kubernetes request
    v
API outcome and post-save reconciliation loop
```

This is a design model. Organizations may store approvals outside the cluster or use a dedicated resource with proper protection. Creating a CRD does not by itself make its contents trustworthy.

### Component responsibilities

| Component | Responsibility |
|---|---|
| Requester | States purpose and change scope |
| Approver or approval mechanism | Verifies authority for the exact environment and contents |
| Approval issuer | Generates evidence bound to the approved plan |
| Validator | Verifies the current request falls within a still-valid plan |
| Controller or execution system | Applies the change under an allowed identity |
| Reconciler | Links admission decisions to actual outcomes |
| Evidence system | Protects request, approval, and execution history |

Separate permissions for requesting, approving, and modifying checking components. If the requester can change a record to `APPROVED` or swap verification public keys, the workflow can be defeated.

## 4. What must an approval bind?

A conceptual record:

```yaml
# Teaching model; not a built-in Kubernetes approval API.
approvalId: change-842
revision: 3
requester:
  identityRef: engineer-18
executor:
  identityRef: gitops-production
target:
  clusterRef: cluster-prod-A
  namespace: payments
  apiGroup: apps
  resource: deployments
  name: payment-api
operation: UPDATE
approvedChange:
  baselineRef: observed-object-revision
  desiredIntentDigest: approved-canonical-intent-digest
  policyProfile: deployment-image-change
validity:
  notBefore: approved-start
  expiresAt: approved-deadline
decision:
  state: APPROVED
  approverRefs:
    - service-owner
    - independent-approver
```

Each field must have a trusted source and real verification method. Do not treat the YAML example as a guarantee that Kubernetes checks these values automatically.

### Binding cluster and namespace

Deployment names can match across multiple namespaces and clusters. Approval for `payment-api` in a test cluster must not be reused for `payment-api` in production.

The cluster reference must come from protected deployment configuration, not arbitrary client annotations. If a namespace name can be reused after deletion, the model should consider namespace version identifiers or mechanisms preventing old approvals from applying to a new namespace with the same name.

### Binding principals

Distinguish the requester from the identity calling the Kubernetes API. In GitOps, the requester is an engineer, while the executor may be a controller's ServiceAccount.

Do not mechanically compare the end user to the executor and then exempt all controllers. Require a verified link between the approved change and the executing controller.

### Binding operations

An approval for `UPDATE` Deployment does not implicitly allow `CREATE` RoleBinding, editing a subresource, or `DELETE` on the object.

For updates, the system must evaluate both old state and proposed state. "Final object looks valid" may be insufficient if the actual change opens unplanned permissions.

### Binding time and status

Check expiration at request evaluation time using a controlled clock. Do not check only at ticket creation or UI opening.

If an approval is revoked before its deadline, the validator needs a suitable detection mechanism. Cached copies or self-contained tokens still have update latency limits that must be explicitly designed.

## 5. Approving what content: full manifest or security intent?

Hashing the entire manifest sounds simple, yet easily diverges due to server-managed fields, defaulting, mutation, or unrelated metadata.

Conversely, hashing only the image name can miss changes to ServiceAccount, command, volumes, and permission settings.

One design approach defines **controlled content fields** per task type. For instance, an "image change" plan might require:

- Exact target object and identified baseline.
- Only permitted field paths changed.
- New image matching an approved immutable artifact identifier.
- Other sensitive fields unchanged or matching approved rules.
- Metadata used for approval unable to alter authority by itself.

### Canonicalization must be a specification, not string tricks

If using digests, specify:

1. Which fields enter the digest computation.
2. Data representation and meaningful element ordering.
3. Which fields are excluded and why.
4. Handling of missing values, defaults, and API versions.
5. Handling of changes legitimately added by mutating components.
6. When a change forces requesting a new approval.

Do not join a few values with a delimiter and treat that as safe canonicalization. Different representations can be misinterpreted or miss security significance.

This is a design decision that must be tested with intentional modification cases, not just one "valid" manifest.

### Mutation must not implicitly expand approval

If a component adds a sidecar, swaps an image, or alters sensitive attributes, the final validator needs to verify the result still lies within approved intent.

A defined set of mutations can be pre-approved by policy profile. However, the profile must be specific and versioned. Saying "all system-added changes are trusted" opens overly broad scope.

Do not rely on assuming a specific webhook always runs at a desired position to serve as the final check. The design should cross-check the state received by the validator against all invariants that must hold.

## 6. Annotations are references, not self-proving evidence

An object may carry:

```yaml
metadata:
  annotations:
    pam.example.org/approval-id: change-842
    pam.example.org/approval-revision: "3"
```

This example only carries identifiers to look up an approval. If callers have permission to edit the object, they can edit annotations. The validator must verify the real record or evidence and cross-check scope.

Do not rely solely on forms such as:

```text
approved=true
approver=security-team
expiresAt=client-chosen timestamp
```

### When using signed evidence

One design option is having the issuer create signed evidence containing scope and duration. The validator must verify issuer, trust keys, audience, principal, approved contents, and relevant conditions.

A valid signature only indicates the evidence came from a holder of the corresponding key and was not altered under that mechanism. It does not by itself prove the approval was not revoked or the current principal remains eligible.

Define verification-key rotation, behavior upon key compromise, and state staleness limits. Never accept a public key supplied by the very object under review as a trust root.

Evidence should also not act as a broad bearer token. Copying annotations to another object or submitting under another principal must be denied if outside scope.

## 7. Choosing policy or webhook

Kubernetes provides `ValidatingAdmissionPolicy` to declare CEL checks in the control plane; policies need bindings to take effect. This is an option for rules expressible with supported data and parameter mechanisms. [Kubernetes: Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)

A design split:

| Need | Direction to consider |
|---|---|
| Structural checks and limits on objects | Declarative policy or built-in validation mechanisms |
| Protecting always-forbidden fields | Guardrails independent of approval |
| Cross-checking a separate approval record | Suitable parameter mechanism or validator designed to read trusted state |
| Verifying complex evidence | Webhook or dedicated suitable component |
| Waiting for human decision | Approval system outside admission calls |
| Terminating workloads after expiration | Lifecycle controller or separate enforcement mechanism |

Do not assume a CEL expression can arbitrarily query any ticket API or approval store. Verify exact data and libraries supplied by the deployment environment.

### Webhooks are privileged components

In an AdmissionReview, responses must bind the matching request UID and the `allowed` decision. Dry-run must be handled consistently with declared `sideEffects`. `failurePolicy` governs webhook invocation errors; a valid deny response still rejects the request. [Kubernetes: Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)

These details drive design requirements:

- Endpoints must be protected to accept context only from trusted calling paths.
- Never trust `userInfo` inside JSON sent by an arbitrary external client.
- Connections to endpoints, trust configurations, and permissions to edit webhooks must be governed.
- Validators hold minimal read permissions for required verification data.
- Validators do not need cluster-wide admin credentials just to inspect an approval.
- Error messages must not leak secrets or details exceeding the caller's permissions.

TLS configuration, connection authentication, and rule scope must be implemented according to actual versions, platforms, and operating models.

## 8. Illustrative validation flow

The pseudocode below illustrates a validator checking an update request. Functions are design concepts, not built-in Kubernetes libraries:

```text
function evaluateAdmission(trustedConnection, review):
    require trustedApiServerRequest(trustedConnection)
    request = parseSupportedAdmissionReview(review)

    if not inProtectedScope(request):
        return allow(request.uid)

    if not requestShapeSupported(request):
        return deny(request.uid, "Unsupported protected operation")

    reference = approvalReferenceFrom(request)
    approval = readTrustedApprovalSnapshot(reference)

    if approval is missing:
        return deny(request.uid, "Approval required")

    if not approval.authenticAndApproved:
        return deny(request.uid, "Approval invalid")

    if not approval.validAt(trustedNow()):
        return deny(request.uid, "Approval expired or not active")

    if not approval.matchesCluster(configuredClusterIdentity):
        return deny(request.uid, "Cluster mismatch")

    if not approval.matchesExecutor(request.userInfo):
        return deny(request.uid, "Executor mismatch")

    target = trustedTargetFromRequest(request)
    if not approval.matchesTargetAndOperation(target, request.operation):
        return deny(request.uid, "Scope mismatch")

    oldIntent = projectProtectedFields(request.oldObject)
    newIntent = projectProtectedFields(request.object)

    if not approvedTransition(approval, oldIntent, newIntent):
        return deny(request.uid, "Change exceeds approval")

    if not mandatoryGuardrailsSatisfied(request):
        return deny(request.uid, "Mandatory policy violation")

    return allowWithEvidenceReference(request.uid, approval.reference)
```

An actual implementation needs separate branches for `CREATE`, `UPDATE`, `DELETE`, or `CONNECT` if within protected scope. Do not attempt to read identical object structures for every operation.

`inProtectedScope` is part of the control. If a user can modify a label to leave scope, subsequent checks no longer apply.

### Do not grant additional permissions inside the validator

The validator should not create RoleBindings or open permissions when seeing an under-privileged request. Granting permissions must be a separate flow with clear ownership and evidence.

Similarly, do not turn an unapproved request into approved just to "help the pipeline pass." When valid grounds are absent, return the appropriate decision and let the approval system handle it externally.

### Do not equate an allow decision with a persisted outcome

A validator may allow, yet the request can still fail at another step. Thus, a record saying "validator allowed" is only part of the evidence.

Reconcile API outcomes and subsequent object state. For changes, record the actual object identifier or revision when available, rather than storing only the manifest the client intended to send.

## 9. Retries, dry-run, and single-use approvals

Kubernetes documentation recommends avoiding side effects and dependency loops in webhooks, while keeping the path fast and available. Changes outside the object under evaluation require special consideration. [Kubernetes: Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/)

One consequence for approval design is avoiding naively marking an approval "consumed" every time the webhook is invoked.

### Why marking used immediately inside admission easily fails

Consider the sequence:

```text
1. Validator A sees a valid approval.
2. Validator A marks the approval as used.
3. Another check rejects the request.
4. The object is not persisted.
5. Client retries and is denied because the approval is already used.
```

The opposite case is also problematic: two concurrent requests both read an unused approval and both receive `allow`.

Admission request UIDs correlate a single invocation and should not be treated as long-lived identifiers of a business plan. A retry can trigger a new evaluation.

### Explicitly choose approval consumption semantics

Designs can follow one of these models:

| Model | Meaning |
|---|---|
| Approval for a desired state | Reconciles or retries with the same state verify against the same plan |
| Approval for a state transition | Only accepts changing from a defined baseline to an approved outcome |
| Approval for an execution job | A dedicated-identity controller manages the job and links outcomes |
| Count-limited approval | Requires counters, concurrency handling, and reconciliation tighter than a simple read |

Do not claim "exactly once" merely because a `used` column exists in an approval store.

If single execution is required, design a controller or broker to coordinate, protect state, handle races, and reconcile after the API returns. A local transaction does not automatically span both the API server and an external approval store.

For `UPDATE`, bind baselines and use appropriate update controls. For `CREATE`, handle names, creation success, delete-then-recreate, and ownership. Do not assume an object UID already exists before the object is created.

### Dry-run must not exhaust approvals

In the proposed design, dry-run only evaluates acceptability. It does not consume approvals, grant new permissions, or schedule infrastructure changes.

A dry-run result is also not a promise that a later submission will succeed. Approvals can expire, baselines can change, or policies can change before real submission.

Test dry-run as a separate path. Do not use dry-run to skip approval checks, because test outcomes would no longer reflect actual decisions.

## 10. Controllers and GitOps: who is the executor?

A human updates a Deployment, then controllers create ReplicaSets and Pods. Those requests do not necessarily share the initial human principal.

If policy requires every Pod to carry the Deployment creator's approval while comparing `userInfo` directly, rollouts can be blocked. If all controllers are exempted, changes can pass without full verification.

### Designing along a trusted provenance chain

One design approach:

1. Verify and bind the approved plan to the parent workload change.
2. Protect templates and privilege-determining fields.
3. Link child objects to the exact revision or plan provenance.
4. Verify controller identity and actual ownership relations.
5. Allow only generated changes falling within defined rules.

Do not trust `ownerReference` or annotations merely because they resemble system resource formats. Users can craft plausible-looking metadata; checkers must verify using authoritative data and real permission models.

If caches check parent-child relationships, handle cases where the cache has not seen new objects or holds stale copies. Lookup errors should not become blanket exemptions for all controllers.

### Rollout approval differs from workload lifetime

Two distinct requirements exist:

- Allowing an approved configuration to deploy and stay running per application lifecycle.
- Allowing a temporary workload to exist only until a deadline.

For the first model, determine whether controller recreation of Pods after approval time remains authorized by plan. Always requiring the initial approval to remain unexpired can block post-incident rescheduling.

For the second model, a separate workload-termination mechanism is needed. Admission does not continuously re-evaluate running Pods simply because an approval record expired.

Therefore, submission windows, rollout plan durations, and workload lifetimes must be expressed clearly rather than merged into one ambiguous `expiresAt` field.

## 11. Rule scope and missed paths

Before selecting rules, list sensitive change categories:

| Category | Design items to examine |
|---|---|
| Parent workloads | Image, template, command, ServiceAccount, and data sources |
| Direct Pods | Workload creation paths outside intended controllers |
| Debug and connections | Subresources, calling identity, purpose, and operation duration |
| RBAC | Recipient subjects, referenced roles, scope |
| Admission configuration itself | Who can edit, drop rules, or swap endpoints |
| Namespaces and policy parameters | Who edits scope labels, exemptions, or check data |
| Extension-managed resources | Paths from custom resources to privileged workloads |

These categories are an analytical list, not a complete match configuration. Map them to exact groups, resources, subresources, and operations sent by the API server.

A policy checking only Pod `CREATE` should not be claimed to control all RBAC, workload, and debug changes.

### Privilege escalation controls beyond admission

Kubernetes notes that workload-creation permissions and using ServiceAccounts can open indirect privilege paths; Secret read permissions must also be fully evaluated. [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)

In the lesson's model, that leads to these principles:

- Do not grant permission to edit all RoleBindings just to satisfy a small need.
- Do not let ordinary principals edit policy profiles themselves.
- Restrict permissions to use strong workload identities.
- Review paths editing images, pipelines, and controller configurations.
- Do not use a webhook as an excuse to drop foundational RBAC constraints.

### Approval does not automatically exempt Pod Security

Pod Security Admission has its own control levels and modes; a violating Pod in `enforce` mode can be rejected. [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)

Approval from an organizational webhook does not automatically bypass independent controls. If a task genuinely needs an exemption, design and manage the exemption in the exact relevant mechanism, with clear owner and scope.

Do not downgrade namespace-wide policy or broadly exempt all controllers just so one approved request can run.

## 12. Availability, failure policy, and approval state

An admission validator on the production change path is critical for availability. Designs must avoid ticket-system outages leaving the entire cluster unable to self-recover.

### When approval state cannot be read

Distinguish:

- No approval exists.
- Approval exists but is invalid.
- Unable to verify due to dependency failure.
- Snapshot is too stale for policy decision.

Do not turn every error into a valid approval. At the same time, define which scopes must block and which sit outside this mechanism.

For protected sensitive changes, a design may choose to deny when evidence is insufficient. Then pair that with commensurate availability and recovery paths, rather than merely setting fail-closed and calling the task complete.

### Ignore does not mean overriding a deny decision

Distinguish errors calling a validator from valid deny decisions. `failurePolicy` is not a toggle for callers to bypass every deny.

In the proposed design, error messages should carry stable classification codes, for example:

```text
APPROVAL_REQUIRED
APPROVAL_SCOPE_MISMATCH
APPROVAL_EXPIRED
APPROVAL_STATE_UNAVAILABLE
APPROVAL_INTENT_MISMATCH
MANDATORY_GUARDRAIL_FAILED
```

Do not return full approval contents or sensitive resource lists to callers lacking permission to read them.

### Avoid locking out recovery paths

Analyze dependency relationships:

- Does the webhook need the very Pods it blocks in order to start?
- Does it depend on a network service or secret currently needing recovery?
- Does the approval system depend on workloads for which it requires approval?
- When losing a zone or node, can components still render decisions?

Recovery exemptions must be narrow and protected. A user-set label to "skip webhook" is not a suitable emergency path.

### Caches and approval revocation

Caches reduce synchronous dependencies yet create a gap between source state and validator decisions.

Specify maximum staleness, how changes are received, out-of-sync behavior, and expected revocation time. If using self-contained evidence, define how early revocation is enforced.

Do not promise instant revocation if the design relies solely on an unexpired token with no status-update path.

## 13. Evidence: from approval to actual objects

A reconciliation chain must distinguish:

```text
Approved plan
    --> admission evaluation
    --> API outcome
    --> actual object and revision
    --> controller action
    --> workload status
```

An `allowed=true` record does not prove the Deployment updated successfully. A persisted Deployment also does not prove the rollout completed.

| Evidence type | Content to link |
|---|---|
| Approval | ID, revision, requester, approver, scope, and expiration |
| Admission | Request reference, executing principal, target, policy revision, verdict |
| API | Outcome, object identifier, and revision when applied |
| Controller | Relationship to approved change and child objects |
| Lifecycle | Rollout outcome, exceptions, and termination actions if any |

Do not assume AdmissionReview UID, approval ID, and audit ID share the same value. Systems must have an explicit correlation strategy relying on actually supplied fields and data issued by trusted components.

Kubernetes auditing supports multiple recording levels; Metadata omits request or response bodies, while more detailed levels can include contents. Choose policy based on data sensitivity and reconciliation needs. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)

Do not log tokens, credentials, Secret contents, or full sensitive payloads just for easier troubleshooting. Principal, resource, and approval details also need appropriate read permissions, retention, and protection.

### Signals worth investigating

- One approval used across multiple unplanned targets.
- Unusual spikes in intent-mismatch denials.
- A principal modifying scope labels right before submitting sensitive requests.
- Webhook or policy bindings modified near operation time.
- Sensitive objects persisted without linking back to mandatory approvals.
- Periods where validators cannot verify state exceeding operational limits.
- Temporary workloads not terminated as planned.

Each signal needs an accountable person and investigation procedure. Increasing log volume alone does not create control capability.

## 14. Scenario: changing production image via GitOps

### Context

Operations wants to change the image of `payment-api` in namespace `payments`. A GitOps controller holds permissions to apply changes. Requirements allow changing only to an identified artifact, keeping workload identity and sensitive configurations unchanged.

### Approved flow

1. The system creates a plan bound to cluster, object, and baseline.
2. Authorized persons approve the change content.
3. The issuer creates an immutable approval revision.
4. The pipeline places the exact approval reference into the manifest.
5. The controller submits the request under its registered identity.
6. The validator checks subject, target, expiration, and state transition.
7. The reconciler links the API outcome to the approval and tracks rollout.

### Three scenarios to block

**Changing the image after approval:** contents no longer match; a new approval must be requested.

**Changing ServiceAccount simultaneously:** change exceeds the "image-only" profile; must be denied even if the image is right.

**Copying approval to another cluster:** cluster reference or audience mismatches; must be denied.

### When rollout has not finished

Do not record "success" solely from the validator's verdict. Distinguish accepted change, persisted Deployment, and rollout meeting operational criteria.

If rollback is required, that too is a change. It can be covered by an approved rollback plan or require a new approval per policy. Do not let the word "rollback" become an unrestricted exemption for any old manifest.

## 15. Design lab in a test cluster

Use a learning cluster, dedicated namespace, and manifests without real data. Do not deploy experimental webhooks onto production for exercises.

### Step 1: Choose one change type

Choose `UPDATE` Deployment with an "image-only" profile. Specify:

- Cluster and namespace.
- Deployment identifier.
- Permitted executing principal.
- Baseline and target image.
- Permitted changed fields.
- Duration and approvers.
- Independent policies that must still be satisfied.

### Step 2: Create an approval model

Simulate using a test datastore or custom resource. Ensure the principal submitting the Deployment cannot edit the approval decision section itself.

If using a CRD, specify the schema, who can create requests, who can change decisions, and how fields are protected. Do not treat the kind name `Approval` as a security mechanism.

### Step 3: Define execution states

Design at least these outcomes:

```text
PENDING_APPROVAL
APPROVED
ADMISSION_ALLOWED
API_CHANGE_OBSERVED
ROLLOUT_OBSERVED
REJECTED
EXPIRED
REVOKED
VERIFICATION_PENDING
```

These are illustrative application states. Choose names and transitions fitting real systems, yet never merge admission decisions with final success.

### Step 4: Test scenarios

| Scenario | Expected result |
|---|---|
| Matches plan, executor, target, and valid | Accepted by validator if other controls pass |
| Missing approval | Denied within mandatory scope |
| Self-adding approved=true | Does not grant approval authority |
| Using someone else's approval with mismatched executor | Denied |
| Switch namespace or cluster | Denied |
| Change image after approval | Denied |
| Correct image yet swapped ServiceAccount | Denied per profile |
| Baseline changed | Re-evaluated or requires new approval |
| Submitted via unplanned operation or subresource | Denied if in protected scope |
| Valid dry-run | Evaluated accurately without consuming approval |
| Client retries same intent | Behavior consistent with chosen semantics |
| Two concurrent submissions | Does not yield faulty single-use outcome or exceed scope |
| Another check rejects after validator | Does not mark object persisted |
| Controller creates child objects | Permitted chain verified, no broad exemption |
| Approval expires before new submission | Denied per policy |
| Approval expires while Pod already runs | Handled per lifecycle model, not assuming admission stops Pods |
| Approval store unavailable | Clear behavior, alerts, and recovery path |
| User edits labels to escape scope | Controlled at label-editing path or creates no bypass |
| Valid approval yet violates another guardrail | Still blocked by guardrail |
| Evidence check | Links approval, verdict, API outcome; no secret leaks |

### Step 5: Finalize documentation

The lab record should include a flow diagram, approval specification, approved-content rules, retry model, and results of appropriate checks.

If a full validator is not deployed, explicitly document which parts are models only. Never turn an illustrative YAML into proof that the cluster enforced those conditions.

## 16. Mistakes to avoid

**Using annotations as approvals:** client-written annotations should only be references; verify authoritative sources.

**Holding requests waiting for human approvers:** decouple approvals outside admission calls and resubmit when ready.

**Marking approvals used before objects persist:** separate execution, concurrency, and reconciliation models are needed.

**Exempting all controllers:** protect the path from plans to child workloads, not just principal names.

**Hashing only the image while ignoring permission fields:** approvals must cover the security significance of the change, not just one easy-to-compare value.

**Setting expirations and assuming Pods stop automatically:** terminating resources or sessions requires suitable lifecycle mechanisms.

**Letting operators edit webhooks, exemption labels, and verification keys:** separate usage permissions from permissions modifying control mechanisms.

**Treating approvals as permission to bypass all policies:** independent guardrails can still reject requests.

**Declaring success from allowed=true:** verify API outcomes and actual business states.

Admission approval is meaningful when it links an authoritative decision to the exact change the API is evaluating. PAM governs who may request, who may approve, and within what scope; admission is where part of those constraints are enforced. Post-persistence reconciliation and lifecycle management complete what a single synchronous decision cannot guarantee alone.
