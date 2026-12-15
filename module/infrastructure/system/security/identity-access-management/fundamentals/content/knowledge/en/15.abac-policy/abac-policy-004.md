# Action Attributes

## 1. Attributes of an Action in an ABAC Decision

A user may be allowed to read a document, yet not allowed to export the document to a file, share it externally, or transfer ownership. If the system only knows the caller's identity and the document ID, it lacks sufficient facts to distinguish these requests.

In ABAC, **action attributes** are properties describing the requested operation. They help policies answer: what is the specific operation, what category of impact does it have, and which characteristics of the operation are relevant to access permissions?

```text
Subject:  Lan, member of project-a in org-a
Resource: document doc-18, belonging to org-a, classified internal
Action:   document.export, outputting data to a downloadable file
Context:  current session meets required authentication conditions
```

An action is not merely a label for logging. It is an input to the authorization decision and must match the action the system actually executes after authorization is granted.

NIST describes ABAC as evaluating attributes related to subjects, objects, requested operations, and environmental conditions against policies. Action attributes are the part describing the operation in that picture. [Reference: NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

## 2. Distinguishing Action from Other Fact Groups

Suppose a policy evaluates exporting a report:

| Fact group | Example | Meaning |
|---|---|---|
| Subject | Active account, assigned auditing task | Who is requesting? |
| Resource | Report of org-a, internal classification | Which data or object is affected? |
| Action | `report.export`, characterized by outputting data to a file | What business operation is desired? |
| Environment/context | Current time, session with step-up authentication | What are the conditions of the access attempt? |

The state of the report is not an attribute of the action. The user's role is not a property of `report.export` either. Keeping fact groups distinct makes policies easier to read and avoids misusing sources.

A field like `requestedFormat=CSV` might be placed in the application's operation data group. However, a field's location in JSON does not determine whether it is trustworthy. Each attribute still needs its own definition, source, and validation.

## 3. Action ID: Precisely Identifying the Operation

### 3.1. Business-Oriented Naming

A document application might define:

```text
document.read
document.list
document.updateContent
document.export
document.shareExternal
document.transferOwnership
document.archive
```

Names must be specific enough for policies to distinguish different authorities. `document.updateContent` does not automatically allow editing the document's tenant, changing permission lists, or transferring ownership.

Conversely, there is no need to create a separate action for every UI button if they perform the same business operation with the same permission requirements. Actions should follow the operation's meaning and impact rather than screen names or implementation details that change frequently.

### 3.2. Namespace and Semantic Versioning

If multiple applications have an `approve` action, distinguish approving a request, approving content, or approving a permission assignment. Application namespaces or a fully qualified identifier suited to the system can be used.

Action IDs also need stable semantics. If `document.export` initially exports one document but later exports the entire workspace, that is a change in effective authority. Policies must be re-evaluated, or a different action defined when permission boundaries have changed.

Do not keep an old label while expanding its impact without reviewing principals already granted that label.

### 3.3. Do Not Infer Permissions Across Actions

The following relationships are not default rules:

```text
can read   -> can export data
can update -> can share externally
can create -> can transfer ownership
can read one -> can list all objects
```

If an application wants one action to imply another, that relationship must be explicitly designed and verified. Two operations using the same read query does not give them the same security requirements.

## 4. What Additional Metadata Can Describe

Besides the action ID, a server-side catalog can store attributes supporting policies:

| Illustrative attribute | Example value | Possible usage |
|---|---|---|
| `action.id` | `document.export` | Select policy for the right business operation |
| `action.family` | `document` | Limit the group of operations handled by a policy |
| `action.effect` | `READ`, `MUTATE`, `ADMINISTER` | Apply common conditions by impact type |
| `action.dataEgress` | `true` | Identify operations moving data outside normal viewing flows |
| `action.sensitivity` | `ELEVATED` | Require additional conditions if specified by policy |
| `action.catalogVersion` | `actions-v3` | Trace the metadata definition used |

The names and values in the table are an illustrative application schema, not a required set of attributes every ABAC system must use.

### Metadata Does Not Replace Permissions

`action.sensitivity=ELEVATED` only describes a characteristic defined by the application. It does not answer whether the caller may perform that operation. The policy still needs to check permissions, scope, and target object.

Similarly, `action.effect=READ` does not prove an action is low risk. Exporting all data may modify no records yet still heavily affect confidentiality. Thus, multiple characteristics can coexist: an action can both read data and have `dataEgress=true`.

### Avoid Turning Policy Outcomes into Self-Asserted Facts

An `isAuthorized=true` field sent by a request is not a useful attribute for deciding whether that very request is allowed. If one component decides permissions on behalf of another, a delegation contract and mechanism to protect that decision are needed, not just a boolean flag in the payload.

Conditions such as whether step-up authentication or two-person approval is needed should generally be decided in policies from authoritative facts. Do not let the client self-declare its operation as "non-sensitive" to bypass conditions.

## 5. Obtaining Action Attributes from Trustworthy Sources

### 5.1. Action Determined by Server-Side Business Branch

Suppose the server provides an endpoint to share a document externally. The action to check must be `document.shareExternal`, regardless of whether the body declares another action.

```http
POST /documents/doc-18/share-external
Content-Type: application/json

{
  "recipient": "external-recipient",
  "action": "document.read",
  "sensitivity": "LOW"
}
```

If the service reads `action` and `sensitivity` from the body to ask permission yet still executes sharing, the caller could downgrade the operation's label. The server catalog and actual execution branch must establish the metadata used for the decision.

The client may select a business operation via a route or valid command. That does not mean the client gets to define the security properties of the chosen operation.

### 5.2. HTTP Methods Are Only Protocol Facts

| Illustrative request | Business action that may need checking |
|---|---|
| `GET /documents/doc-18` | `document.read` |
| `POST /documents/doc-18/export` | `document.export` |
| `POST /documents/doc-18/transfer-owner` | `document.transferOwnership` |
| `PATCH /documents/doc-18` | Action(s) corresponding to changes actually accepted |

A `POST` might just initiate an export task; a `GET` might return highly sensitive data. Do not use a formula like "GET is always allowed, POST is always write" instead of identifying the business action.

Idempotency is also not proof that the caller has permission. Repeated operations that do not alter results can still delete data or leak confidential information unauthorizedly.

### 5.3. The Catalog Is Permission-Controlling Data

If `dataEgress` or `sensitivity` metadata alters policies, permissions to edit the catalog must be protected. Changing an action from `ELEVATED` to `NORMAL` can open a new access path without modifying any role or permission.

It should be possible to trace catalog changes, detect missing configurations, and confirm the version used by both enforcement points and policy evaluators.

## 6. Static Attributes and Dynamic Parameters of an Operation

### 6.1. Static Facts by Action Type

Characteristics like "external sharing" or "ownership transfer" can usually be determined from the server-side action definition. They do not need to be guessed anew from each request.

A fixed execution branch can use fixed metadata:

```text
document.shareExternal
  effect = ADMINISTER
  dataEgress = true
  sensitivity = ELEVATED
```

This remains an application classification choice. Characteristics must reflect real impact; assigning a label does not by itself make the operation policy-compliant.

### 6.2. Dynamic Facts by Execution Plan

An operation may require additional facts such as export format, requested field set, share target, or number of objects processed. These values do not necessarily all sit in the action group in every schema, but must be resolved properly before being used in permission conditions.

For example, the client may request `visibility=PUBLIC`. The server needs to validate the value and evaluate permission to transition to public state. If the client claims `targetCount=1` while the executor will process 10,000 records, the client-claimed count cannot be used to apply a single-object policy.

The execution plan and the facts used for authorization must match. The request can be normalized into a command or execution plan and the exact same data used for both authorization evaluation and execution, along with checks for conditions that could change.

### 6.3. Distinguishing Preview from Execution

`dryRun=true` is meaningful only if the executed branch truly produces no prohibited side effects. A preview can still leak data, object counts, or sensitive processing outcomes, so it still needs an appropriate policy.

A request must not be permitted under a preview label and then have the flag dropped or branch switched to a real operation after the permission check.

## 7. Combining Action Attributes in Policies

Suppose an application allows exporting a document when all of the following are simultaneously met:

```text
action.id is document.export;
subject has document export permission in the right organization;
subject has permission on the exact selected document;
document allows export under current classification;
session satisfies step-up authentication conditions required by policy.
```

A regular document-read rule may not require step-up authentication, yet still must check the object and scope. Differences are determined per action and actual characteristics, not by whether two handlers share the same repository.

| Request facts | Result under illustrative policy |
|---|---|
| Has read permission, action is `document.read` | Can be permitted if remaining conditions hold |
| Only has read permission, action is `document.export` | Deny due to lacking export permission |
| Has export permission, but document forbids export | Deny per resource attribute |
| Has export permission on right object, but session fails condition | Export not yet permitted |
| Has export permission in org-a, but document belongs to org-b | Deny due to scope mismatch |

A policy checking `action.family=document` to apply common conditions still needs to avoid opening permissions for every new action in the family. Actions like `transferOwnership` or `shareExternal` may require separate authorities.

## 8. Java Illustration: Server-Managed Action Metadata

The example below uses Java 17. Each permission in `tenantGrants` is valid only within the subject's `tenantId`. The catalog classifies normal reading and data exporting; export requires a session satisfying step-up authentication and a document allowed to be exported.

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class ActionAttributePolicy {
    public enum ActionId {
        DOCUMENT_READ, DOCUMENT_EXPORT
    }

    private enum Sensitivity {
        NORMAL, ELEVATED
    }

    private record ActionMetadata(
            boolean dataEgress,
            Sensitivity sensitivity) {
    }

    public record SubjectFacts(
            UUID principalId,
            UUID tenantId,
            boolean active,
            Set<ActionId> tenantGrants) {
        public SubjectFacts {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            tenantGrants = Set.copyOf(tenantGrants);
        }
    }

    public record DocumentFacts(
            UUID documentId,
            UUID tenantId,
            boolean exportAllowed) {
        public DocumentFacts {
            Objects.requireNonNull(documentId);
            Objects.requireNonNull(tenantId);
        }
    }

    public record SessionFacts(boolean recentStrongAuthentication) {
    }

    private static final Map<ActionId, ActionMetadata> CATALOG = Map.of(
            ActionId.DOCUMENT_READ,
            new ActionMetadata(false, Sensitivity.NORMAL),
            ActionId.DOCUMENT_EXPORT,
            new ActionMetadata(true, Sensitivity.ELEVATED)
    );

    public static boolean permits(
            SubjectFacts subject,
            DocumentFacts document,
            ActionId requestedAction,
            SessionFacts session) {
        if (subject == null || document == null
                || requestedAction == null || session == null) {
            return false;
        }

        ActionMetadata action = CATALOG.get(requestedAction);
        if (action == null || !subject.active()) {
            return false;
        }
        if (!subject.tenantId().equals(document.tenantId())) {
            return false;
        }
        if (!subject.tenantGrants().contains(requestedAction)) {
            return false;
        }
        if (action.sensitivity() == Sensitivity.ELEVATED
                && !session.recentStrongAuthentication()) {
            return false;
        }
        if (action.dataEgress() && !document.exportAllowed()) {
            return false;
        }

        return true;
    }
}
```

The document-export business branch must pass `ActionId.DOCUMENT_EXPORT` as determined by the server. Do not let the client pick `DOCUMENT_READ` for the same export operation, and do not let the body alter metadata values in `CATALOG`.

`recentStrongAuthentication` is a fact evaluated by session management according to application requirements, bound to the exact principal and session. It is not an `mfa=true` flag trusted directly from the request. The code does not implement authentication, validity duration calculation, or step-up challenge triggers.

`exportAllowed` must also be derived from authoritative resource metadata per the defined contract. Callers must not mark their own document as "exportable" via a field in the authorization request.

The example assumes organization-wide permissions sufficiently scope documents for this simple problem. If documents are also private by project or owner, object-specific checks must be added. The action catalog does not replace those resource conditions.

This is an illustrative boolean-returning policy, not a complete ABAC engine. When adding actions or changing metadata, evaluate both the action's conditions and the business logic using the outcome; do not merely add an enum element to open execution paths by default.

## 9. Action Attributes in XACML

XACML 3.0 includes a category for actions. The `action-id` identifier represents the requested action; applications can define additional attributes per their contract.

The following XML fragment illustrates only the action part in a request context, not an entire request:

```xml
<Attributes
    Category="urn:oasis:names:tc:xacml:3.0:attribute-category:action">
  <Attribute
      AttributeId="urn:oasis:names:tc:xacml:1.0:action:action-id"
      IncludeInResult="false">
    <AttributeValue
        DataType="http://www.w3.org/2001/XMLSchema#string">document.export</AttributeValue>
  </Attribute>
</Attributes>
```

The XACML specification describes the action category and action attribute identifiers in the request context section and Appendix B.6. Metadata such as `dataEgress` in the Java example are application-chosen attributes, not all predefined by XACML. [Reference: OASIS — XACML Version 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

Putting an attribute into a request context does not verify its source. The component constructing the context must retrieve the exact action and metadata from trusted sources.

An evaluator can distinguish permit, deny, not-applicable, or indeterminate results. Integration must specify how those results are handled and execute only when an appropriate permit decision exists. Do not turn "action not found" or "missing required attribute" into default read permission.

If a permit decision comes with mandatory obligations, such as masking fields or limiting returned data, the enforcement point must fulfill those obligations before returning results. Having the right action label while skipping enforcement can still leak unauthorized data.

## 10. Binding Decisions to Real Operations

An execution flow can be organized as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant A as Action catalog
    participant P as Policy evaluator
    participant E as Business execution
    C->>S: Request document export
    S->>S: Normalize command and identify document.export
    S->>A: Fetch action metadata from trusted source
    A-->>S: Metadata and catalog version
    S->>P: Subject, resource, action, context
    P-->>S: Decision and execution constraints
    alt Permitted and conditions still hold
        S->>E: Execute exact checked command
        E-->>C: Results within permitted scope
    else Not permitted or unable to verify
        S-->>C: Block operation
    end
```

### 10.1. Changing the Action After Checking Invalidates the Decision

If the service checks permission for `document.read` and then calls `shareExternal`, the read permit does not grant sharing authority. Similarly, checking export for one document does not allow expanding to export the entire folder.

Passing a normalized command helps reduce the chance that the action or parameters change between steps. However, facts like document state or membership can still change concurrently; appropriate coordination mechanisms are needed at execution time.

### 10.2. One Request Can Contain Multiple Actions

A `PATCH` updating both title and owner may require two distinct authorities. Checking only `document.updateContent` and applying the entire body would skip ownership-transfer permissions.

Commands can be split by business operation, unsupported fields rejected, or a set of actions built that all require authorization. If an operation may run only when all conditions are met, all relevant actions and resources must be checked before producing side effects.

For batches, do not use the action and resource of one representative item to authorize the entire batch. If the product supports partial results, define clearly which parts run and ensure denied objects are neither modified nor leaked unauthorizedly.

### 10.3. Other Entry Points Still Need the Same Semantics

An action can be invoked via REST, GraphQL, scheduled jobs, or message consumers. A client-chosen operation name or message name does not prove the underlying operation is read-only.

Each entry point must map to the actual action. When a consumer receives a request with source and context protection, it still must verify that the action is supported, within scope, and authorized at processing time.

## 11. Action Attributes in Distributed IAM

### 11.1. Token Permissions or Scopes Differ from the Requested Action

A token may carry a scope or claim representing granted authorities. The action in an API call describes what the caller wants to perform. The service must map and verify them per the API contract.

Do not take the strongest permission in a token as the action for every request. Nor assume successful SSO login grants every action in the application. Identity, granted permissions, and requested action are facts that must be combined.

### 11.2. Workloads Calling on Behalf of Users

A service may have technical permission to create an export file, yet the user the service represents might not have permission to export that document. Designs must keep clear the acting caller, represented principal, action, resource, and delegation scope.

If the initial action is viewing a document but downstream switches to generating a downloadable file, authority for the new impact must be evaluated. A workload's strong privileges do not substitute for the user's permissions.

### 11.3. Catalogs and Policies Can Skew in Version

A new service may define `document.exportAll`, while an older policy engine knows only `document.export`. Do not fall back to a similar-sounding name just to keep allowing access.

The contract between producer, enforcement point, and evaluator must define supported actions, required metadata, and handling for incompatible versions. When permission for the new operation cannot be confirmed, block that operation.

### 11.4. Caches Must Distinguish Actions and Related Metadata

A permit result to read a document must not be reused for exporting data just because subject and resource match. Decision caches must reflect the action alongside any facts that can alter the outcome, such as scope, policy/catalog version, resource metadata, and relevant session conditions.

Putting the action ID in the cache key is still insufficient if the action's metadata just changed. Expiration or invalidation mechanisms meeting policy freshness requirements are needed.

## 12. Verification and Traceability

### 12.1. Scenarios to Verify

| Change from a permitted request | What to verify |
|---|---|
| Change action from read to export | Read permission does not automatically grant export permission |
| Client sends lower-sensitivity action metadata | Server-managed metadata is still used |
| Action absent from catalog | Does not fall back to a lighter action |
| Document forbids export yet allows read | Policy distinguishes the two actions per requirements |
| Request updates both content and owner | Ownership-transfer permission is not missed |
| Expand object set after authorization step | Old decision does not authorize the expansion |
| Same business operation invoked via consumer | Still checks right action, scope, and context source |
| Cache holds prior read result | Result is not used for export action |
| Policy requires obligation but executor cannot fulfill it | Does not return data outside permitted conditions |

These scenarios serve integration verification. They do not replace business decisions on who may perform which action and what data may leave the system.

OWASP recommends checking permissions on every request and enforcing them on the server or appropriate trusted components. Action normalization must be applied across all protected business entry points. [Reference: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 12.2. Logs Sufficient to Explain Decisions

A log record might contain:

```text
requestId       = req-814
principalId     = u-27
tenantId        = org-a
resourceId      = doc-18
actionId        = document.export
actionCatalog   = actions-v3
policyVersion   = document-policy-v5
decision        = DENY
reasonCode      = EXPORT_NOT_ALLOWED_FOR_RESOURCE
```

If action metadata determines an important policy branch, there must be a way to reconstruct the definition matching the logged version. Storing only `document.export` without knowing the metadata at processing time makes investigating policy changes difficult.

Access tokens or full document contents do not need to be logged to explain an action. Parameters like recipient, field sets, and export targets can also be sensitive; store only what is necessary within controlled log access boundaries.

## 13. Practical Exercise

An HR application has three features: viewing one's own profile, downloading a team report, and exporting the entire organization's employee directory. All three read data, yet object counts, data fields, and external data egress differ.

Design:

1. Action IDs for each business operation and server-managed metadata.
2. Subject, resource, or context attributes to combine with the action.
3. How to prevent clients from declaring `action=profile.readSelf` when requesting a full-organization export.
4. How to handle a request that both edits a profile and changes a user's role.
5. Facts to store to explain why an export attempt was denied.

When analyzing, do not use the property "read-only" as a shared allow condition across all three features. Specify the boundaries of each action and how the service ensures execution does not exceed the decision made.
