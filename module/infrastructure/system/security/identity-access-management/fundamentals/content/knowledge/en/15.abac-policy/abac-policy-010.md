# Policy Versioning

## 1. Why Do Policies Need Version Management?

In ABAC (Attribute-Based Access Control), access decisions depend on attributes of the subject, resource, action, and environment. A small change in a policy's conditions can grant extra permissions to thousands of users or revoke permissions needed for work.

For example, an invoicing system currently allows employees to read invoices of the same department within the same tenant. The security team wants to add a requirement: confidential invoices may be read only from organization-managed devices. That is a change in authorization behavior, even if the policy code adds just one condition.

If operations only edit the live file directly, the following questions become very hard to answer:

- Which policy evaluated the request denied at 09:05?
- Have all policy decision points received the new version, or only some of them?
- Did a user lose permission because the policy changed or because their department attribute changed?
- Can we roll back to the previous version without reopening the vulnerability just fixed?
- Who approved the change and which permission cases were tested?

**Policy versioning** is managing the identity, content, dependencies, and deployment history of policies across traceable versions. The goal is to know exactly which ruleset produced which decision, introduce changes into operation in a controlled manner, and recover when needed.

In an IAM platform, this supports the principle of least privilege: permission changes must be intentional, backed by evidence, and scoped for impact analysis. Versioning does not by itself make a policy correct; it enables evaluating and operating policies reliably.

## 2. Distinguishing Different Kinds of Versions

The word "version" easily causes confusion if applied to different objects.

| Object | Illustrative example | Used to answer |
| --- | --- | --- |
| Policy identity | invoice-read | Which business rule is this? |
| Policy revision | invoice-read/r19 | Which specific content of the rule? |
| Source commit | A full Git commit | Where are source content and edit history? |
| Artifact digest | SHA-256 of the deployment bundle | Are the deployed bytes the exact approved bundle? |
| Policy release | authz-release-105 | Which policy set and static data were published together? |
| Input contract version | authorization-input/v3 | What names, types, and meanings do attributes have? |
| Engine version | A specifically pinned engine build | Which component interprets the policy? |
| Activation generation | activation-generation 805 | Which deployment state transition is newer? |

Policy ID stays stable while the rule continues serving the same purpose. Revision changes when creating new content. A release can contain multiple policies, shared libraries, and lookup data tables serving decisions.

One policy revision can appear across multiple releases if its content does not change. Conversely, the same release label should not point to different content over time.

### 2.1. Human-Readable Labels and Immutable Identities

Labels like v2.1.0 help humans communicate. Digests identify content. The two values serve two different purposes.

If label v2.1.0 points to bundle A today and bundle B tomorrow, logs recording only that label will no longer suffice to reconstruct history. Therefore, once published, the mapping between revision and content must remain immutable. To fix something, publish a new revision.

A Git commit is also insufficient to identify the full runtime artifact if the build pulls unpinned dependencies or external data. Record both build inputs and the actual artifact deployed.

A digest verifies integrity when a trusted expected digest exists. Computing the hash of an arbitrary file by itself does not prove that file came from an authorized party. Signatures and trusted distribution mechanisms additionally solve provenance.

### 2.2. Do Not Confuse Policy Version with Language Version

A policy may carry revision r19 while written in a different policy language version. Similarly, input schema v3 does not imply the policy is at its third revision.

In OPA, a bundle manifest has a revision field to identify the bundle revision. This is an identifier string, not a guarantee that the system understands numeric ordering or business meaning of the label. [OPA documentation on bundle manifests](https://www.openpolicyagent.org/docs/management-bundles).

## 3. What Must Be Versioned Besides Policy Code?

A simple model of an ABAC decision is:

~~~text
decision = evaluate(
    policy_release,
    trusted_attribute_input,
    engine_configuration
)
~~~

If the policy looks up additional external data, actual inputs also include the data it reads during evaluation. Thus, storing policy code is necessary but insufficient.

### 3.1. Rules and Static Dependencies

Objects that should be tightly bound to a release when they affect decisions include:

- Policy entry points and indirectly invoked policies.
- Shared libraries comparing tenants, data classifications, or handling time.
- Action catalogs and role-to-capability mappings.
- Document classification hierarchy tables, if used by the system.
- Multi-policy combining configuration and error handling.
- Input schemas, output schemas, and corresponding test suites.

For example, if the policy does not change yet the mapping table adding "support may export" is updated, the permission set has changed. If that table lives in the bundle, changing it must produce a new release.

### 3.2. Dynamic Attributes

Employee status, active tenant, resource ownership, and device trust level usually change independently of policies.

There is no need to publish a new policy every time an employee transfers departments. However, you must know the attribute source, read time, and data freshness. When investigation is needed, minimal snapshots or reference IDs to attribute history can be retained per the system's retention policy.

Policy versioning does not replace account revocation or permission updates. A completely correct policy can still permit wrong access if it receives stale tenant or account-status attributes.

### 3.3. Contracts Between IAM Components

Four common roles help pinpoint where changes must be managed:

- PAP (Policy Administration Point) is where policies are authored, approved, and managed.
- PDP (Policy Decision Point) evaluates policies to produce decisions.
- PIP (Policy Information Point) supplies attributes for decisions.
- PEP (Policy Enforcement Point) blocks or allows operations per decisions.

These roles can run in the same process or be split into services. Versioning must account for relationships among them, especially when one side changes attribute names or outcome meanings.

If the PDP adds an obligation "mask account number" while the PEP does not yet understand that obligation, receiving Permit does not guarantee safe enforcement. Output contracts and obligation enforcement capabilities are also release dependencies.

## 4. End-to-End Example: Changing Invoice Read Permissions

Consider a multi-tenant SaaS application. Common rules across both revisions are:

1. Subject is authenticated and account is active.
2. Subject and invoice belong to the same tenant.
3. Subject belongs to the department owning the invoice.
4. Action is invoice:read.

The new version adds a device requirement for confidential invoices. This is an example constructed for the lesson; field names and revision IDs are not a default product schema.

### 4.1. Normalized Input

~~~json
{
  "subject": {
    "id": "employee-27",
    "tenant_id": "tenant-a",
    "department": "finance",
    "active": true
  },
  "resource": {
    "id": "invoice-91",
    "tenant_id": "tenant-a",
    "owner_department": "finance",
    "classification": "confidential"
  },
  "action": "invoice:read",
  "environment": {
    "device_managed": false
  }
}
~~~

This is the input the PDP receives after the system fetches and verifies attributes from trusted sources. Do not let callers self-declare tenant, department, or device state and treat them as authorization evidence.

The input contract specifies required fields, true boolean types for active and device_managed, and the supported classification value set. Do not convert the string "false" to true or map an unknown classification level to public.

### 4.2. Two Revisions in Pseudocode

~~~text
# Pseudocode; not the syntax of a specific engine.

base_allowed(input):
    require subject.tenant_id is a non-empty trusted string
    require resource.tenant_id is a non-empty trusted string
    require subject.department is a non-empty trusted string
    require resource.owner_department is a non-empty trusted string
    require subject.active is a boolean
    require resource.classification is one of:
        public, internal, confidential

    return subject.active == true
       AND subject.tenant_id == resource.tenant_id
       AND subject.department == resource.owner_department
       AND action == "invoice:read"

invoice_read_r18(input):
    return base_allowed(input)

invoice_read_r19(input):
    if NOT base_allowed(input):
        return false

    if resource.classification == "confidential":
        return environment.device_managed is exactly boolean true

    return true
~~~

The require statements represent contract validation: missing or wrongly typed inputs lead to an evaluation error or non-permit result, depending on the published design. They must not be skipped to keep granting permission.

With the input above, r18 permits while r19 denies. If the device changes to managed and all other conditions remain true, both permit.

If device_managed is missing for a confidential document, r19 does not grant Permit. When integrating a real engine, define clearly whether that outcome is represented as Deny, NotApplicable, or Indeterminate and how the PEP handles it. Do not assume every engine shares the same outcome model.

### 4.3. What Change Actually Occurred?

Let A18 be the set of inputs permitted by r18 and A19 be the set permitted by r19.

~~~text
A19 is a subset of or equal to A18

Permissions narrowed:
    A18 minus A19

Permissions widened:
    A19 minus A18
~~~

For the exact pseudocode above and valid inputs, r19 opens no extra permissions. It narrows permissions for confidential invoices on non-compliant devices.

This does not mean the change is definitely safe to deploy immediately. Finance workflows might currently rely on unregistered devices. Moreover, a user losing read access might switch to an export endpoint if that endpoint is inconsistently protected.

When assessing a change, examine both security goals and permitted workflows. Do not use a higher Deny rate as the sole proof of policy quality.

## 5. Is Semantic Versioning Enough?

MAJOR.MINOR.PATCH can be used if the team agrees on an explicit numbering contract. However, policies do not share the simple compatibility model of a programming library.

A single-line edit can open cross-tenant access. A change keeping a field name while switching time units from seconds to milliseconds can break condition semantics.

| Change type | Impact to examine |
| --- | --- |
| Edit description unused in evaluation | May not change decisions; still needs source traceability |
| Add permitted action | Widens permission set; needs scope review |
| Add MFA or device condition | Narrows permissions; can disrupt business flows |
| Rename or change attribute meaning | Can break contracts among PIP, PDP, and PEP |
| Change multi-policy combining method | Can shift Allow/Deny precedence broadly |
| Upgrade engine or shared library | Re-verify behavior on target input sets |

A practical convention is keeping immutable machine revisions, human-readable labels, and separately recording change classification: widening, narrowing, contract change, or maintenance not expected to alter decisions.

Never infer "it's a patch so no permission review is needed." Review depth depends on actual impact and protected resources, not the version label alone.

## 6. Release Bundles and Approval Evidence

A release should enable tracing back from the running artifact to source and change intent. A release record separate from the policy bundle can be used.

~~~yaml
# Illustrative record defined by the release system.
# Values in <> are placeholders, not deployment data.
release_id: authz-release-105
policy_revisions:
  invoice-read: r19
source_commit: "<full-git-commit>"
artifact:
  digest_algorithm: SHA-256
  digest: "<sha256-of-the-final-policy-artifact>"
input_contract: authorization-input/v3
output_contract: authorization-decision/v2
engine_build: "<exact-engine-build>"
static_data_revision: authorization-catalog-42
change_reference: IAM-248
approved_test_evidence: "<immutable-test-report-reference>"
rollback_target: authz-release-104
~~~

The digest in the example is the hash of the policy artifact, while the release record lives outside that artifact to avoid requiring it to hash itself. If signing records is needed, specify what content is signed and how signing keys are verified.

The record must link to genuine approval evidence. Recording `approved: true` without controlling who may set it and retaining history does not create a trustworthy approval process.

An artifact that passed testing should be promoted from test environments to production with the exact same digest. Rebuilding in each environment can introduce different dependencies or data, making test evidence no longer directly applicable.

Environment-specific configuration may still differ, yet values affecting permissions must be governed and traced. Never let an undocumented environment variable silently turn a "same tenant only" policy into "all tenants."

## 7. Change Workflow from Proposal to Activation

~~~mermaid
flowchart TD
    A["Propose permission change"] --> B["Author policy and tests"]
    B --> C["Business and security review"]
    C --> D["Build immutable artifact"]
    D --> E["Test and compare decisions"]
    E --> F["Shadow on appropriate data"]
    F --> G["Enforcing canary"]
    G --> H["Expand rollout"]
    H --> I["Verify active revision"]
    G --> J["Halt or rollback per criteria"]
~~~

The diagram illustrates a reference workflow. A small system may combine several stages, yet must still preserve evidence: what content changed, who approved, what was tested, and which version the actual environment is enforcing.

### 7.1. Describe Changes by Permission Behavior

The proposal for r19 should state clearly:

"Users in the same department and same tenant may read confidential invoices only when the device is organization-managed."

Saying "add device_managed check" is insufficient. Reviewers need to know which user group's permissions change, how missing inputs are handled, which endpoints are affected, and whether exceptions are allowed.

If an exception is needed, it must be a permission change with concrete conditions, an accountable owner, and an expiration. Do not add a broad bypass group just to avoid handling cases denied during testing.

### 7.2. Separate Authoring and Approval Appropriately

IAM workflows usually require participation from both resource owners and security owners. One side confirms business allowability; the other checks tenant boundaries, least privilege, and security impact.

Repository write access should not automatically equate to production policy release permission. Creating, approving, and activating releases are IAM administrative privileges requiring controls and auditing.

## 8. Testing Policy Changes

Tests must state expected decisions per business requirements. Do not take the new policy's own output as ground truth and conclude tests pass.

### 8.1. Decision Matrix for the Invoice Example

Rows below assume unmentioned conditions are valid.

| Case | r18 | r19 | Meaning |
| --- | --- | --- | --- |
| Same tenant, same department, internal | Permit | Permit | Valid flow continues working |
| Confidential, managed device | Permit | Permit | Flow meets new requirement |
| Confidential, unmanaged device | Permit | Non-Permit | Intentional permission narrowing |
| Confidential, missing device attribute | Permit | Non-Permit | Lacks evidence meeting condition |
| Confidential, device_managed is string "true" | Permit | Non-Permit | Wrong type not accepted as evidence |
| Different tenant, managed device | Non-Permit | Non-Permit | Tenant boundary preserved |
| Different department | Non-Permit | Non-Permit | No out-of-scope opening |
| Inactive account | Non-Permit | Non-Permit | Account revocation remains effective |
| Action invoice:export | Non-Permit | Non-Permit | Read policy does not grant export |
| Unsupported classification | Non-Permit | Non-Permit | Out-of-contract input not treated as public |

"Non-Permit" here describes enforcement requirements: the PEP does not execute the protected operation. Integration tests must also verify specific decision or error codes per the chosen contract.

### 8.2. Testing Layers

Unit tests verify policies against specific inputs, covering both Allow and Deny. Integration tests confirm attributes genuinely flow from PIP through PDP to PEP with exact names, types, and trusted sources. End-to-end tests verify endpoints actually block operations, including alternate access paths.

Key invariants can be tested across many inputs:

- No Permit when subject.tenant_id differs from resource.tenant_id.
- Inactive accounts cannot read invoices.
- Read policy grants no permission for export actions.
- Under r19, confidential invoices cannot be read unless device_managed is boolean true.

These are expected properties of the example, not automatic conclusions for every ABAC design. When a system allows explicitly delegated cross-tenant access, invariants must be rewritten to reflect the exact permitted scope.

OPA provides mechanisms to write and run Rego policy tests. Engine test support helps build automated checks, though the implementation team still must define scenarios and business answers. [OPA documentation on policy testing](https://www.openpolicyagent.org/docs/policy-testing).

### 8.3. Comparing Two Versions on the Same Input Set

For the same input x, compute decisions of old and new versions and classify:

~~~text
Permit     -> Permit        Permission preserved
Permit     -> Non-Permit    Permission narrowed
Non-Permit -> Permit        Permission widened
Non-Permit -> Non-Permit    No observed permission change
~~~

If output also contains data filters, allowed return fields, or enforcement obligations, compare those parts as well. Two Permit outcomes can still expose different data.

A replay set showing zero diffs does not prove two policies are equivalent across all inputs. It provides evidence only within evaluated cases. Rare cases like cross-tenant access must have proactive tests rather than waiting for them to appear in logs.

## 9. Shadow Evaluation and Canary

### 9.1. Shadow: Observing Without Changing Enforced Permissions

In shadow mode, effective decisions still come from the current release. The candidate release receives the exact same normalized input and produces results for comparison, without yet granting or denying live permissions.

~~~text
One input snapshot captured at evaluation time
    -> Current PDP   -> PEP enforces
    -> Candidate PDP -> log diffs for analysis
~~~

If the two evaluations fetch attributes at two different times, differences could stem from changed data rather than policy. Current-time calls or external data sources must also be controlled for meaningful comparison.

Shadow mode should avoid producing side effects. Sending notifications or mutating data from candidate output causes trial evaluations to affect the system even before decisions are enforced.

For r19, measure which confidential cases would be denied and verify whether they belong to genuinely non-compliant devices or to missing attribute collection.

### 9.2. Canary: Real Enforcement on a Small Scope

Canary uses the new release to enforce on a controlled cohort, such as a ready internal tenant group.

Canary scope should be selected stably to match business flows. If each request randomly hits a different revision, users may alternate between reading and being denied the exact same resource.

Useful metrics include Deny rate by action, missing-attribute counts, evaluation errors, PDP latency, and distribution of active revisions. Slice by tenant or appropriate resource group so averages do not mask incidents affecting a small group.

Stop criteria should be agreed before rollout. For example, any unauthorized widening diff must be investigated; the r19 cohort should show zero new cross-tenant access allowances.

## 10. Deployment in Distributed Systems

### 10.1. Distinguishing Desired State from Actual State

The configuration store might already point to release-105 while some PDPs still run release-104. Causes can include bundle download failures, auth failures, incompatible bundles, or lost connectivity.

A simple state model is:

~~~text
desired_release    = release requested by control plane
downloaded_release = fetched release
active_release     = release currently used for decisions
~~~

A "deployed" notification from a pipeline does not prove requests are using the new version. Collect activation status from PDPs serving the rollout scope and cross-check against decision logs.

OPA provides a Status API reporting successfully activated bundle revisions and activation errors. This is a concrete example of observing runtime state rather than relying solely on the artifact store state. [OPA Status documentation](https://www.openpolicyagent.org/docs/management-status).

### 10.2. Activating a Consistent Policy Set

Suppose policy invoice-read/r19 needs library tenant-check/r7 and table classification-42. Do not update components one by one by overwriting files in place while requests read them.

One deployment approach prepares the entire new release, verifies all dependencies, and atomically switches the active pointer to the new snapshot within a PDP. In-flight requests need a clear convention on which snapshot they use.

Atomicity inside one PDP does not mean the entire cluster switches versions simultaneously. To guarantee consistency per tenant, transaction, or risk level, the system needs additional coordination, routing, or refusal-to-serve mechanisms when requirements are unmet.

Do not assume every engine supports multi-bundle transactions. When policies are tightly coupled, package and test the engine's activation mechanics before choosing to split bundles.

### 10.3. Clients Must Not Pick Easier Policies

A revision field in requests can be useful for internal testing, yet untrusted users must never select an old revision to bypass new conditions.

Selecting the effective release must be system-controlled per tenant, environment, or rollout stage. Client-sent data may be an input needing verification; it must not become a choice of authorization mechanism.

## 11. Versioning and Decision Caching

Caches can retain Permits produced by r18 after the system moves to r19. When that happens, the PDP updated properly while the PEP still lets confidential invoices be read on unmanaged devices.

Cache keys must reflect factors that change decisions. A conceptual example is:

~~~text
cache_key = hash(
    effective_policy_release,
    normalized_action,
    subject_authorization_context,
    resource_authorization_context,
    relevant_environment_context
)
~~~

This is not guidance to put raw sensitive data into cache keys. Systems can use IDs, state versions, and appropriately designed fingerprints.

Putting only revision into the cache key is also insufficient. If an account is locked or a resource changes tenant while release stays unchanged, old outcomes can still be wrong. Combine TTLs, attribute version updates, or cache invalidation matching permission revocation requirements.

During rollback, handle caches according to the release actually activated. Do not keep results computed by the new policy and label them as results of the old policy.

For high-impact operations, also consider the gap between permission check and resource use. If resources or security attributes change in that window, policy versioning alone does not solve time-of-check/time-of-use issues.

## 12. Rollback and Controlling Replay of Old Versions

Rollback restores a known release as the effective version. It requires an explicit target that is compatible with the current environment and still permissible to use.

### 12.1. Reference Rollback Sequence

1. Identify the faulty release, affected scope, and artifacts actually running.
2. Verify the rollback target still meets current security requirements and data contracts.
3. Issue a new activation command pointing to the verified target artifact.
4. Monitor every PDP in rollback scope and handle caches accordingly.
5. Run critical permission checks, confirm enforcement state, and save evidence.

Do not edit bytes of an old release to "fit the present." If content must change, that is a new release.

### 12.2. When Does Rollback Reopen Prohibited Permissions?

In the example, r19 blocks unmanaged devices. Reverting to r18 reopens that exact permission group. If requiring managed devices is necessary to contain an ongoing incident, a full rollback may be inappropriate.

Options include publishing r20 fixing attribute collection, deploying enforcement blocks within approved scope, or pausing affected operations. The specific choice must depend on incident root cause and granted operational authority.

"The previous version ran fine" does not mean it still fits the current security posture.

### 12.3. Separating Old Content from New Activation Commands

If anti-replay mechanisms accept only monotonically increasing revision numbers, rolling back to old content may be blocked. If sequence checks are dropped completely, a late old deployment command can overwrite a new release.

Two identities can be separated:

~~~text
Generation 804 -> artifact of release-105
Generation 805 -> artifact of release-104  # approved rollback
Generation 803 -> rejected as stale activation command
~~~

Generation represents trusted deployment command ordering; artifact represents policy content. A new activation can point to old content when permitted.

This is a reference orchestration design, not a default feature of every engine. Anti-replay also requires authenticating the command source; an arbitrary client-supplied increasing number provides no guarantee.

## 13. Schema Compatibility and Attribute Migration

Suppose r19 uses device_managed while the old PIP does not yet provide this field. Deploying r19 before updating the attribute source causes many valid requests to lose permission.

A migration plan might include:

1. Publish the new input contract and define the attribute's trusted source.
2. Update PIP and input normalization to supply data while measuring missing rates.
3. Run candidate release in shadow mode, checking both data and permission diffs.
4. Start canary only when the target cohort can supply accurate attributes.
5. Keep ability to read old contracts during rollback windows if needed.
6. Remove old contracts after the defined compatibility window expires.

Adding a field to JSON might not break syntax for old consumers, yet a policy requiring that field can break authorization behavior. Check compatibility at the semantic level.

Do not use permissive defaults just to mask missing data during migration. For device_managed, lacking evidence should not be interpreted as a managed device.

Similarly, changing department to departments is not just a rename. Define explicitly whether the new comparison means "belongs to at least one department," "belongs to all," or "current active department," then verify permission impact.

## 14. Auditing: Binding Decisions to Executed Versions

When investigating a decision, logs should help answer who requested what, when, under which release, and which outcome the PEP enforced.

An illustrative record, not OPA's standard log schema:

~~~json
{
  "decision_id": "decision-8f21",
  "timestamp": "2026-01-15T02:05:00Z",
  "subject_ref": "employee-27",
  "resource_ref": "invoice-91",
  "action": "invoice:read",
  "effective_release": "authz-release-105",
  "policy_revision": "invoice-read/r19",
  "pdp_instance": "pdp-zone-a-03",
  "input_contract": "authorization-input/v3",
  "attribute_evidence_ref": "evidence-371",
  "result": "Deny",
  "reason_code": "MANAGED_DEVICE_REQUIRED"
}
~~~

Timestamp is illustrative data only. Reason codes are system-designed and must align with information permitted for disclosure to each audience.

effective_release must come from the snapshot the PDP actually used, not the control plane's latest label retrieved after the decision occurred.

Full inputs, tokens, or personal information do not necessarily belong in logs. Data can be masked, essential fields kept, and references pointed to access-controlled evidence. Decision reproducibility must balance investigation needs with retention and data protection policies.

OPA supports decision logs containing query info alongside bundle metadata, linking decisions to policy content. Stored data scope must still be configured appropriately for the specific system. [OPA Decision Logs documentation](https://www.openpolicyagent.org/docs/management-decision-logs).

### 14.1. Investigative Replay Differs from Current Decisions

When replaying to answer "why was it allowed back then," use the policy, data, and context corresponding to that time within retained evidence limits.

When evaluating "is it allowed now," use current state. Never use a historical Permit to allow a current operation after an account or permission has been revoked.

When full attribute snapshots or external dependencies are unavailable, document replay limits rather than concluding with certainty that policy was the sole cause.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Overwriting content under the same revision | Logs cannot identify actual bytes | Create new revisions and keep mappings immutable |
| Versioning only code, forgetting lookup tables | Cannot explain permission changes | Bind static dependencies to the release |
| Letting clients choose revisions | Allows reverting to laxer conditions | Trusted system determines release |
| Testing only permitted cases | Misses out-of-scope openings | Add Deny, cross-tenant, missing, and wrong-type cases |
| Stopping when pipeline succeeds | Some PDPs may still run old builds | Verify active release across rollout scope |
| Keeping Permit cache across policy changes | Enforces prior version's permissions | Bind caches to releases and manage attribute freshness |
| Rolling back without checking schemas | Old version misreads current data | Maintain compatibility matrix and verify target |
| Inferring safety from PATCH label | Misses permission semantic changes | Review actual changed permission set |
| Stamping latest on all logs | Loses trace of deciding revision | Record actual revision at evaluation time |

Another mistake is classifying every Deny after deployment as a policy bug. First verify active revision, input sources, evaluation outcome, and PEP behavior. Policies, attribute data, integration contracts, and caches are distinct causes that can all manifest as "users cannot access."

## 16. Practical Exercises

### Scenario 1: r19 Unchanged Yet User Loses Access

An employee who used to read confidential invoices is later denied even though the policy revision remains r19.

Check account status, department, tenant, invoice classification, device evidence freshness, and caches. Same revision does not mean same inputs, so a different outcome does not prove unauthorized policy modification.

### Scenario 2: Rollback Still Leaves One Group Denied

The control plane points back to release-104 yet some requests remain denied with MANAGED_DEVICE_REQUIRED.

Cross-check the active release of the PDPs serving requests, inspect routing and caches, and check whether any PEP layer still enforces the new condition. The control plane's desired label is insufficient to conclude rollback took effect everywhere.

### Scenario 3: Change Thought to Narrow Actually Widens Permissions

The development team adds a device condition while simultaneously modifying the tenant-checking library. Comparing two versions surfaces a cross-tenant case shifting from Non-Permit to Permit.

Never conclude a release only narrows permissions based on one new condition. Inspect the full diff and release dependencies, keep a regression test reproducing the widening case, then fix and release a new artifact through the verification workflow.

### Scenario 4: Designing Release Evidence

For a requirement adding an MFA condition to invoice:export, determine:

- Which policies, schemas, and attribute sources need changes?
- Which cases must continue receiving Permit, shift to Deny, or be blocked due to missing evidence?
- Which cohort fits canary rollout and which metrics should be monitored?
- Which release can be rolled back to, and does rollback reopen newly restricted permissions?
- Which logs distinguish missing MFA, tenant mismatch, and PDPs running the wrong revision?

A solid plan links business requirements to tests, approved artifacts, and active runtime state. That is the core value of policy versioning in IAM operations.
