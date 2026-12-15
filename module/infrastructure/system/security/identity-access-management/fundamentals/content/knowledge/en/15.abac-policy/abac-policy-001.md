# Attribute-Based Access Control

## 1. Why Does Access Control Need More Than a Role Name?

An and Binh are both engineers in a company. An participates in project Alpha, and Binh participates in project Beta. Both need to read documents for their own projects, but neither is allowed to read every engineering document in the organization. Some confidential documents also require a managed device and appropriate step-up authentication evidence.

If the application only checks `role == ENGINEER`, it cannot yet answer these questions: which tenant does the document belong to, which projects does the user participate in, is the document sensitive, and are the current access conditions met?

**Attribute-Based Access Control — ABAC** is an approach to making authorization decisions by evaluating relevant attributes against policies. Attributes can describe the subject, the resource, the requested action, and the access environment.

NIST SP 800-162 defines ABAC based on evaluating these attribute groups against policies, rules, or relationships that describe allowed operations. It is an access control model, not the proper name of a library or a login protocol. [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

In an IAM system, ABAC helps connect identity information with business context at the time of access. It still requires trustworthy authentication, authoritative attribute data, and a place to enforce decisions.

## 2. Four Attribute Groups in a Request

An authorization request can be described as follows:

```text
decision = evaluate(policy, subject, action, resource, environment)
```

### 2.1. Subject — the Requesting Principal

A subject can be a user or a workload identity. Common attributes include identifier, tenant, active status, department, role, assigned projects, and training status required for a task.

Example:

```json
{
  "subjectId": "user-an",
  "tenantId": "tenant-a",
  "active": true,
  "department": "engineering",
  "projectIds": ["alpha"]
}
```

A role can be an attribute of the subject. ABAC does not require removing RBAC, and does not prohibit using roles in policies.

### 2.2. Resource — the Target Asset

A resource can be a document, record, API, secret, service, or dataset. Attributes needed for a policy may include owning tenant, project, owner, data classification level, and business state.

```json
{
  "documentId": "doc-42",
  "tenantId": "tenant-a",
  "projectId": "alpha",
  "ownerId": "user-an",
  "classification": "CONFIDENTIAL",
  "state": "DRAFT"
}
```

The client may send an ID to select a document. Attributes used as the basis for authorization must be fetched or verified by the server from an authoritative source. The caller must not be allowed to change `classification` to `INTERNAL` in the request to bypass access conditions for confidential documents.

### 2.3. Action — the Requested Operation

Actions should accurately represent the business operation to be controlled:

```text
document:read
document:update
document:export
document:delete
```

Read permission does not automatically imply update, export, or delete permission. Nor does an HTTP method necessarily correspond uniquely to a single action: `POST` could create a document, request an export, or approve a change.

The application must map the request to a trustworthy action. Do not let the client self-declare `action=document:read` while the actual handler exports the entire document.

### 2.4. Environment — Conditions of the Access Attempt

This group may include server evaluation time, device state, session authentication level, or verified network context.

```json
{
  "managedDevice": true,
  "strongAuthVerified": true
}
```

These are simplified values for the example. In a real system, you need to determine who provides the evidence, which session the evidence is bound to, and whether it is still sufficiently fresh.

An `X-Managed-Device: true` header sent by the caller does not by itself prove the device is managed. Similarly, an IP in an unverified header does not by itself prove the user is on the internal network.

## 3. From Business Requirements to Policy

For the document application above, suppose the organization chooses the following policy:

1. The subject must be active.
2. The subject and document must belong to the same tenant.
3. The subject must participate in the document's project.
4. Reading `INTERNAL` documents is allowed when the three general conditions are met.
5. Accessing `CONFIDENTIAL` documents additionally requires a managed device and verified strong authentication.
6. Updating a document is allowed only for the owner, while the document is still a draft, and from a managed device; confidential documents must still meet the strong authentication condition.
7. Other actions are not granted by this policy.

This is an illustrative policy, not a default rule for every organization. `INTERNAL` and `CONFIDENTIAL` are two labels of the example application; do not infer a universal classification standard from the label names alone.

One way to write the logic for read permission is:

```text
PERMIT document:read when:
    subject.active
    AND subject.tenantId == resource.tenantId
    AND resource.projectId in subject.projectIds
    AND (
        resource.classification == INTERNAL
        OR (
            resource.classification == CONFIDENTIAL
            AND environment.managedDevice
            AND environment.strongAuthVerified
        )
    )
```

Parentheses carry security meaning. If the `classification == INTERNAL` branch is separated from the tenant and membership conditions by a misplaced `OR`, the policy could accidentally open read access to internal documents across all tenants.

| Scenario | Outcome under example policy | Deciding condition |
| --- | --- | --- |
| An reads an internal Alpha document in tenant A | Permit | Matching tenant, matching project, active account |
| Binh only participates in Beta, reads an Alpha document | Deny | Fails project membership |
| An reads a tenant B document | Deny | Fails tenant boundary |
| An reads a confidential Alpha document on a non-compliant device | Deny | Device condition not met |
| An reads a confidential document, missing required authentication evidence | Not executed | Sufficient basis for permit not established |
| An updates her own document that has already been approved | Deny | No longer in draft state |
| An invokes export even though reading the document is allowed | Deny by default | No rule granting export permission |

A useful policy must explain both permitted and blocked cases. Merely listing existing attributes does not constitute an access control policy.

## 4. How Does ABAC Differ from RBAC?

RBAC organizes permissions through roles and role assignments. ABAC allows expressing decisions based on relevant attributes of the access attempt. Both approaches can work together in the same system.

| Perspective | RBAC | ABAC |
| --- | --- | --- |
| Common unit of permission organization | Roles and role permissions | Attributes and policy expressions |
| Typical question | Which role does this person have that allows doing this? | Do the current attributes satisfy the policy for this operation? |
| Example | `EDITOR` has permission to update documents | Only update documents you own, in the same tenant, while still a draft |
| Area requiring careful governance | Role definitions, assignments, hierarchy | Schema, attribute sources, policies, and consistency |
| How they combine | Roles provide groups of business capabilities | Attributes constrain scope and usage conditions |

One should not conclude that RBAC always lacks conditions or that ABAC is always better. An RBAC system can add constraints; an ABAC policy can still be overly broad or hard to govern.

Combined example:

```text
Has role DOCUMENT_EDITOR
AND same tenant
AND participates in project
AND is owner
AND document is still a draft
```

Adding an attribute does not automatically solve every authorization problem. If the requirement is primarily "who may perform which groups of business functions," clear roles may still be an easier-to-govern foundation. When requirements depend on resources and context, attribute expressions help describe more specific limits.

A relationship such as project membership can be provided as a `projectIds` set to the policy. For large or complex relationships, the system can use a relationship service or appropriate query instead of stuffing the entire set into a token. How inputs are represented does not eliminate the requirement to govern the source relationship.

## 5. Policy Decisions and Policy Enforcement

An ABAC architecture can separate logical responsibilities:

- **Policy Administration Point — PAP:** manages policies, versions, and approved changes.
- **Policy Information Point — PIP:** provides necessary attributes from relevant sources.
- **Policy Decision Point — PDP:** evaluates policies against input data.
- **Policy Enforcement Point — PEP:** blocks or executes the operation according to the decision.

This is a separation of responsibilities, not a requirement to deploy four independent services.

```mermaid
flowchart LR
    A[Access request] --> B[PEP]
    B --> C[PDP]
    D[PAP: managed policies] --> C
    E[PIP: authoritative attributes] --> C
    C --> F[Decision and applied constraints]
    F --> B
    B --> G[Operate on resource if permitted]
```

The PDP does not perform all controls on behalf of the application. The PEP must sit before the point that returns data or produces business side effects. If the PDP denies the request but the handler still exports the file, the system still has an authorization flaw.

Policies can be centrally administered yet evaluated close to the application—for example, via a library, an in-process component, or a local service. Calling a remote evaluation service is also possible. The choice should be based on latency, availability, data freshness, and policy distribution requirements.

Open Policy Agent is an example of an engine that decouples policy decisions from application enforcement, receiving structured data and evaluating it against policies. Using OPA does not by itself guarantee that the provided attributes are accurate or that all access paths pass through a PEP. [Open Policy Agent — Introduction](https://www.openpolicyagent.org/docs).

## 6. Attributes Must Be Trustworthy and Clearly Defined

### 6.1. Identifying Authoritative Sources

An attribute design should answer who issues it, who may modify it, what its data type is, how long its value remains valid, and how the system behaves when the attribute cannot be retrieved.

| Example attribute | Possible authoritative source | What needs to be controlled |
| --- | --- | --- |
| Employment status | Identity lifecycle management system | Update upon transfer or departure from the organization |
| Project membership | Authorized project management system | Who may add and remove members |
| Document tenant | Managed server metadata | Do not rely solely on the client request |
| Document classification | Data classification workflow | Who may downgrade classification |
| Device state | Trusted device management source | Bind to the right device and ensure freshness |
| Authentication level | Authentication and session management system | Bind to the right subject, session, and timestamp |

The sources above are architectural examples; each organization must select its actual authoritative sources. A system may both hold business data and serve as an attribute source, but permission to modify data used for access decisions needs separate review.

NIST SP 800-205 focuses on attribute considerations and attribute assurance in access control systems. The value of ABAC depends on how attribute data is organized as well, not just how policy expressions are written. [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final).

### 6.2. Changing Attributes Can Change Permissions

If a policy permits access when the subject's project tag matches the resource's tag, modifying a tag can change permissions without modifying the policy.

AWS IAM is an example of implementing ABAC using tags on principals and resources, with policies that can compare tag values. Specific support must be checked per service. [AWS IAM — Define permissions based on attributes](https://docs.aws.amazon.com/IAM/latest/UserGuide/introduction_attribute-based-access-control.html).

In the document application, if An adds `alpha` to her own project list or downgrades a document from `CONFIDENTIAL` to `INTERNAL`, An can alter the authorization outcome. Therefore, permissions to modify membership, classification metadata, and attribute mappings must be protected like permission-administration paths.

ABAC can reduce the number of policies written per resource, but it does not eliminate governance work. Part of that work shifts to managing data and the authority to modify attributes.

### 6.3. Data Types and Vocabularies Must Be Consistent

Common mistakes include treating the string `"false"` as boolean true because it is non-empty, comparing numbers with the wrong type, failing to distinguish an empty set from unloaded data, or using different names for the same tenant.

A managed schema and vocabulary are required. For example, `CONFIDENTIAL`, `confidential`, and an unknown value must not be arbitrarily treated as the same label. Normalization can be performed intentionally at an adapter; an unknown label should never be silently downgraded to a less restrictive level.

For time and location, the time zone, clock source, and data trustworthiness must be defined. A business-hours policy should not depend on an arbitrary time zone chosen by the client.

## 7. Missing Attributes and Deny by Default

An engine or application can represent multiple result types. In this lesson's teaching model:

| Result | Meaning | Behavior at PEP |
| --- | --- | --- |
| `PERMIT` | Valid basis to permit | Execute within the permitted scope |
| `DENY` | Required condition not met or an explicit deny rule applies | Block operation |
| `NOT_APPLICABLE` | Policy does not grant permission for this request | Block by default |
| `INDETERMINATE` | Insufficient data or unable to evaluate reliably | Block and distinguish data/operational errors |

Exact names and detailed semantics may differ across engines. The contract must ensure that only a valid permit decision opens the execution path.

Not finding a required attribute does not mean the condition is met. Failing to load membership does not mean the subject belongs to every project. An unrecognized classification label does not mean the document is public.

However, not every request needs to carry every imaginable attribute. Reading an internal document in the example policy does not use device state; lacking that attribute is not a reason to invent requirements outside the policy. Irrelevant attributes must be distinguished from missing required attributes.

When multiple policies apply together, how they combine must be specified: which conditions are mandatory guardrails, which policies can grant permission, and how conflicts are resolved. Merely saying "use ABAC" does not determine ordering or precedence between permit and deny.

OWASP recommends deny-by-default and checking permissions on every request. With ABAC, this also requires that attribute error or engine error paths never automatically turn into a permit. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default).

## 8. Java Example: Evaluating Attributes for Document Read and Update Requests

The example below uses Java 17 and implements the policy from Section 3. It uses already-verified data and only evaluates the decision; it does not validate tokens, load metadata, handle HTTP, or write data.

Using `Boolean` in `Environment` allows representing missing evidence as `null`, distinct from knowing that the condition is not met. The input adapter must verify sources and data types before constructing these objects.

```java
import java.util.Set;

public final class AbacDocumentDemo {
    enum Decision {
        PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
    }

    enum Classification {
        INTERNAL, CONFIDENTIAL
    }

    enum State {
        DRAFT, APPROVED
    }

    record Subject(String id,
                   String tenantId,
                   boolean active,
                   Set<String> projectIds) {
        Subject {
            projectIds = projectIds == null ? null : Set.copyOf(projectIds);
        }
    }

    record Document(String id,
                    String tenantId,
                    String projectId,
                    String ownerId,
                    Classification classification,
                    State state) {
    }

    record Environment(Boolean managedDevice, Boolean strongAuthVerified) {
    }

    private static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static Decision evaluate(Subject subject,
                             String action,
                             Document document,
                             Environment environment) {
        if (subject == null || document == null || missing(action)) {
            return Decision.INDETERMINATE;
        }

        if (missing(subject.id()) || missing(subject.tenantId())
                || subject.projectIds() == null
                || missing(document.id()) || missing(document.tenantId())
                || missing(document.projectId())
                || document.classification() == null) {
            return Decision.INDETERMINATE;
        }

        if (!subject.active()
                || !subject.tenantId().equals(document.tenantId())
                || !subject.projectIds().contains(document.projectId())) {
            return Decision.DENY;
        }

        boolean reading = action.equals("document:read");
        boolean updating = action.equals("document:update");
        if (!reading && !updating) {
            return Decision.NOT_APPLICABLE;
        }

        boolean confidential =
                document.classification() == Classification.CONFIDENTIAL;
        if (updating || confidential) {
            if (environment == null || environment.managedDevice() == null) {
                return Decision.INDETERMINATE;
            }
            if (!environment.managedDevice()) {
                return Decision.DENY;
            }
        }

        if (confidential) {
            if (environment.strongAuthVerified() == null) {
                return Decision.INDETERMINATE;
            }
            if (!environment.strongAuthVerified()) {
                return Decision.DENY;
            }
        }

        if (reading) {
            return Decision.PERMIT;
        }

        if (missing(document.ownerId()) || document.state() == null) {
            return Decision.INDETERMINATE;
        }

        return subject.id().equals(document.ownerId())
                && document.state() == State.DRAFT
                ? Decision.PERMIT : Decision.DENY;
    }

    public static void main(String[] args) {
        Subject an = new Subject(
                "user-an", "tenant-a", true, Set.of("alpha"));
        Document ownDraft = new Document(
                "doc-42", "tenant-a", "alpha", "user-an",
                Classification.CONFIDENTIAL, State.DRAFT);
        Document otherTenant = new Document(
                "doc-99", "tenant-b", "alpha", "user-an",
                Classification.CONFIDENTIAL, State.DRAFT);
        Environment verified = new Environment(true, true);

        System.out.println(evaluate(an, "document:read", ownDraft, verified));
        System.out.println(evaluate(an, "document:update", ownDraft, verified));
        System.out.println(evaluate(an, "document:read", otherTenant, verified));
        System.out.println(evaluate(an, "document:read", ownDraft, null));
        System.out.println(evaluate(an, "document:export", ownDraft, verified));
    }
}
```

Expected output:

```text
PERMIT
PERMIT
DENY
INDETERMINATE
NOT_APPLICABLE
```

Three points can be observed. The tenant boundary and membership are checked before the grant branches. Device and authentication evidence are required only when the corresponding policy needs them. The export action has no rule and therefore is not inferred from read permission.

The example uses `projectIds` as an immutable snapshot of membership. An immutable snapshot prevents changes mid-evaluation, but does not guarantee the data is always fresh. A real system must also manage the source, expiration, and how the snapshot is updated.

The enforcement layer may return content or update the document only when the result is `PERMIT`. All other results must halt the operation, while preserving distinct reasons to separate lack of permission from data or dependency errors.

## 9. Dynamic Decisions Depend on Data Freshness

ABAC allows outcomes to change when attributes change. However, the system does not recognize changes immediately if it continues evaluating with stale data.

Suppose An is removed from Alpha at 10:00, but a token or cache still contains `projectIds=[alpha]` until 10:30. If the policy only looks at that snapshot, the old permission may continue to be accepted under the current design.

Similarly, a document just changed to `CONFIDENTIAL` could be read under its old label if metadata is cached too long. Having the right policy expression does not compensate for using the wrong attribute version.

Freshness requirements should be defined per attribute, for example:

- Within what latency bound must account status and project permissions reflect changes?
- Is document classification updated in the same transaction as content?
- Is device and authentication evidence bound to the current session and still valid?
- When an attribute source is unavailable, what local data may still be used?
- When rapid revocation is needed, what mechanism invalidates old tokens, caches, or sessions?

Decision caching must also be tied to all factors affecting the result: subject, action, resource or scope, policy version, and relevant attributes and context. Reusing the result "An may read doc-42" for all of An's documents is a scope error.

Even a short TTL leaves a window where stale data may be used. If the business requires faster revocation than that window, appropriate additional mechanisms are needed rather than simply calling the system "dynamic authorization."

## 10. Covering Access Paths and Data Outputs

### 10.1. Do Not Check Only at the UI or Gateway

Hiding an edit button does not prevent a user from calling the API directly. A gateway can verify identity and some general conditions, but without document metadata it may not be able to evaluate owner, project, or state.

The enforcement point must have sufficient basis for the action it protects. Controls are needed across HTTP handlers, background jobs, internal APIs, file download paths, and tasks using workload identities.

A technical worker having permission to read many documents does not prove the person who requested the job may read all of those documents. The delegated scope of the business request must be preserved across processing stages.

### 10.2. Lists, Aggregations, and Exports Also Need Scoping

A policy for a single document does not automatically filter an API returning thousands of documents. The application needs to apply authorization conditions to the query or use a filtering mechanism verified to match policy semantics.

Filtering after pagination can produce incorrect results or leak signals about out-of-scope data. Computing sums, record counts, or exporting files from an unfiltered dataset can also leak information even if displayed rows are filtered.

Do not arbitrarily translate every policy into an SQL condition unless equivalence between the two evaluations is ensured. Some context- or relationship-dependent policies cannot easily be expressed in the same simple query.

### 10.3. Constraints Attached to a Decision Must Be Enforced

A system may return a decision accompanied by requirements to mask data fields, limit rows, or write mandatory audit logs. If the PEP does not support a required obligation, it must not treat receiving `PERMIT` as sufficient and return all data.

For example, a policy allowing viewing a report without viewing personally identifiable information must be enforced on the output. A boolean flag must not drop the constraints on which the decision depends.

### 10.4. Attributes Can Change Between Check and Use

A document might still be a draft when checked, yet already approved before the update runs. Or the document might be moved to another tenant or project in another transaction. If the operation still relies on the old basis, the result could violate the conditions that were permitted.

Depending on the storage system, transactions, appropriate locks, resource versions, or conditional update statements may be needed. The goal is that the actual operation still matches the state and scope evaluated by the policy.

## 11. Managing Policies as Part of the Authorization System

### 11.1. Policies Need Owners and Versions

A policy should be tied to business requirements, an accountable owner, applicable scope, and a version. Someone editing a policy can change permissions for many subjects at once, so appropriate authority and review processes are needed.

Policies should not be treated as arbitrary expression strings that any user can edit. If an application supports customer-authored policies, tenant boundaries, allowed attribute sets, and limits on evaluation language capabilities must be defined.

### 11.2. Policy Changes Need Impact Checks

A small change like turning `AND` into `OR`, opening a wildcard action, or adding a branch "if no tenant, allow" can affect many resources.

Before putting changes into enforcement, compare allowed cases, denied cases, missing attributes, and conflicts with other policies. Decisions from old and new versions can be compared on a representative set of requests, though comparison results only hold within the observed data scope.

If using a mode that only logs prospective decisions, that phase does not yet enforce the new policy. Shadow logs do not replace current protective controls.

### 11.3. Explainability Without Data Leakage

A decision event might log:

```json
{
  "requestId": "req-204",
  "subjectId": "user-an",
  "action": "document:read",
  "resourceId": "doc-42",
  "policyVersion": "document-access-v3",
  "decision": "DENY",
  "reasonCode": "PROJECT_MEMBERSHIP_REQUIRED",
  "attributeSnapshotId": "snapshot-891"
}
```

Full tokens, lists of sensitive attributes, or document contents do not need to be logged to enable investigation. Log fields, log read permissions, and retention periods must be chosen appropriately for the system's data.

Responses to callers should not necessarily contain every internal policy detail. Operational reasons and information permitted to be disclosed to clients are two separate scopes.

## 12. Testing ABAC Against Properties and Invariants

| Test category | Representative scenario | Outcome to verify |
| --- | --- | --- |
| Valid case | Matching tenant, membership, and document conditions | Only intended operation permitted |
| Tenant boundary | Keep all other data identical, change resource tenant | No cross-tenant access |
| Membership | Remove project from participation set | Loss of permissions relying on that membership |
| Classification | Change from internal to confidential | Additional conditions begin applying |
| Missing attributes | Missing required evidence | Not treated as meeting the condition |
| Irrelevant attributes | Reading internal when device state is not needed | Do not invent conditions outside the policy |
| Data types | Boolean sent as string or invalid label | Adapter does not interpret in a permission-opening direction |
| New action | Call export when only read and update rules exist | Blocked by default |
| Dependency failure | Unable to load required attributes | Protected operation is not executed |
| Stale data | Membership revoked while cache has not updated | Meets designed latency bound |
| Enforcement | Deny decision while handler has side effects | No unauthorized side effects occur |
| Lists and exports | Data across multiple tenants and projects | No out-of-scope rows or metrics leaked |
| Concurrency | Document state changes after check | Does not update under stale conditions |
| Policy combination | One policy permits, mandatory constraint fails | Outcome matches specified algorithm |

An important invariant of the example is: changing a resource's tenant to a different tenant cannot cause the request to become permitted. Another invariant is that an ungranted action does not automatically open simply because the request has plenty of attributes.

One should not assume "adding an attribute only increases permissions" or "adding an attribute only decreases permissions." Depending on the policy, a new attribute can grant access, trigger a restrictive condition, or have no effect. Testing must be based on specific policy semantics.

## 13. When Is ABAC Appropriate and What Needs Preparation?

ABAC is often useful when many requirements depend on tenant, project, ownership relationships, data labels, or usage conditions; or when creating roles for every combination of conditions makes the model hard to manage.

In return, the system must govern attribute schemas, authoritative sources, data modification permissions, freshness, explainability, and policy testing. A complex engine is not required just because an application has a few conditions; what is essential is clear policies, trustworthy data, and thorough enforcement.

One incremental rollout approach is to select a group of resources, write explicit allow cases, identify attribute sources, and place enforcement points first. Then expand based on needs and verification results, rather than adding many attributes without owners or clear usage.

## 14. Scenario Exercise

An application allows reading a document when `subject.project == resource.project`. Subjects can edit their own project in their profile. The client sends the document's project in the request. When both values are missing, the adapter replaces both with an empty string, making the comparison evaluate as equal.

Identify the design flaws and the conditions that need to be added.

### Analysis Hints

First, two equal values are insufficient if the data sources are untrustworthy. Subject membership must be managed by an authoritative source; the document's project must come from verified metadata. Permissions to edit these attributes must also be controlled.

Next, missing data must not be normalized into a value that creates permission. Missing data must be distinguished from a valid project value, schemas must be validated, and requests must be blocked when required attributes are missing.

Finally, the policy must also specify tenant, action, subject status, and relevant business conditions. Two resources with the same project code in two different tenants do not automatically belong to the same permission scope. ABAC produces correct results only when policies, attributes, and enforcement points all accurately reflect the designed boundaries.

## 15. References

- [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): definitions and foundational considerations for ABAC.
- [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final): implementation issues and attribute assurance.
- [AWS IAM — Define permissions based on attributes](https://docs.aws.amazon.com/IAM/latest/UserGuide/introduction_attribute-based-access-control.html): example of ABAC using tags in AWS IAM.
- [Open Policy Agent — Introduction](https://www.openpolicyagent.org/docs): model separating policy decisions from enforcement and structured input data.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): principles for implementing access control in applications.
