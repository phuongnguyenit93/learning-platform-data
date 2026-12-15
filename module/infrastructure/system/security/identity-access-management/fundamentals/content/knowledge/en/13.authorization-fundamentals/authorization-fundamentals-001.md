# Authorization Decision — Access Granting Decision

A learner has logged in successfully and completed MFA. They send a request to view another learner's progress by changing the ID in the URL. The login proof is still valid, but that does not permit reading the newly selected resource.

An **authorization decision** is the result of evaluating whether a subject is allowed to perform an action on a resource within a specific context, according to the applicable policy. The decision is meaningful when the component serving the resource enforces the exact result before disclosing data or producing an effect.

In an IAM platform, this decision connects identity and authentication proof with RBAC, ABAC, object relationships, privileges, and the entitlement lifecycle. A correct password, a valid session, or a signed token are inputs that may be required; they do not by themselves become permission to do everything.

After this lesson, learners can identify the inputs of a decision, distinguish policy evaluation from enforcement, handle outcomes other than allow, and build an example of resource-level permission checking.

## 1. An authorization decision answers a specific question

One way to describe the concept:

```text
decision = evaluate(subject, action, resource, context, policy)
```

| Component | Question | Example |
| --- | --- | --- |
| Subject | Who or what identity is making the request? | Learner, instructor, service account |
| Action | What action is requested? | View progress, edit grades, export data |
| Resource | Which object does the action target? | A learner's progress within a tenant |
| Context | What are the relevant current conditions? | Session, authentication level, time, request state |
| Policy | Which rules determine the permission? | Owners can view; instructors edit only assigned classes |

NIST SP 800-162 describes ABAC as evaluating attributes of the subject, object, operation, and in some cases environmental conditions based on policies or relationships. [Source: NIST — Guide to ABAC Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)

The model above is useful even when an application does not yet use a dedicated policy engine. A conditional statement in a service is also making a decision, even if the author has not called it a PDP or ABAC.

### Do not ask only “what role does this person have?”

Suppose the subject has the `INSTRUCTOR` role. We still need to know:

- Which tenant does the instructor belong to?
- Which class or course are they assigned to?
- Is the action viewing grades or modifying grades?
- Is the gradebook still open for editing or already locked?
- Is the granted permission still within its validity period and unrevoked?

If an application sees the instructor role and allows editing every gradebook, it has ignored the scope of the permission. The principle of least privilege must be expressed in the decision, not only in the role name.

## 2. Authentication, session, and authorization are three different questions

| Check | Core question | What does a successful result not prove? |
| --- | --- | --- |
| Authentication | Is the identity proof accepted? | Access to all resources |
| Session/token validation | Is the current context or artifact valid for its intended purpose? | Permission on the exact requested object |
| Authorization | Is the subject allowed to perform this specific action? | That the request is valid in every business aspect |

A request can pass authentication and session checks yet still be denied authorization. Conversely, a public resource can be permitted by policy without requiring a logged-in subject.

MFA adds authentication proof. If the policy only allows instructors to edit grades, a learner who has just completed MFA does not become an instructor. A step-up requirement for a sensitive operation is a condition of the decision, not a way to self-grant new roles.

Authorization also does not replace business validation. An instructor authorized to edit grades must still submit values within the allowed range and follow update rules. Both permission and business validity must be satisfied before persisting changes.

## 3. Inputs must come from trustworthy sources

A correct policy can still produce the wrong result if the application supplies forged or stale attributes.

| Data | Suitable source in the illustrative design | Mistake to avoid |
| --- | --- | --- |
| Subject ID | Context verified by the authentication component | Trusting `X-User-Id` sent by any client |
| Allowed tenant | Verified membership or identity binding | Using `tenantId` from the body as permission to pick any tenant |
| Roles, grants | Authoritative authorization source and appropriate version state | Letting the client self-submit `role=ADMIN` |
| Resource owner | Metadata fetched by the server from a trusted store | Trusting a client-declared `ownerId` instead of the real record |
| Resource state | Current data meeting consistency requirements | Using a stale snapshot for an operation whose state has changed |
| Time, authentication freshness | Trusted server/issuer clock and trace | Trusting a self-declared `recentMfa=true` flag |

The client may supply an ID to **select** a resource. The server still needs to verify that the ID belongs to the subject's accessible scope. Knowing or guessing an ID does not create permission.

If identity comes from a token, verifying the signature and token usage conditions is only the first step. Attributes must be interpreted according to the issuer and integration contract; a token sent to the wrong service or for the wrong purpose does not become a valid source of permissions merely because its payload can be read.

### Missing attributes differ from unsatisfied conditions

“The account is not active” may be a determined fact. “Unable to retrieve the account state” is missing information or a processing failure. Both may lead to not granting access in a deny-by-default design, but the reason and operational handling differ.

If every membership lookup failure is converted into an empty grant list, the system struggles to distinguish a user without permissions from a broken authorization service. If an error is converted into “skip check”, the protection boundary is lost.

## 4. Separate where decisions are made from where they are enforced

The PDP evaluates requests against policy; the PEP uses the result to control returning data or executing actions. These are two distinct responsibilities, even if they reside in the same process. [Source: OWASP — Authorization Decisions and Output Handling](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Decisions_And_Output_Handling_Cheat_Sheet.html)

Architectural roles are commonly described as follows:

| Role | Responsibility | Example location |
| --- | --- | --- |
| PEP — Policy Enforcement Point | Requests a decision and enforces the result | Service handling the view or edit operation |
| PDP — Policy Decision Point | Evaluates policy for a specific request | Policy function or evaluation service |
| PIP — Policy Information Point | Supplies required attributes | Membership store, resource metadata |
| PAP — Policy Administration Point | Creates and manages policies | Policy configuration and publishing workflow |

The names PIP and PAP, along with this role model, are defined in XACML. They are not required to be four separate microservices. [Source: OASIS XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

```mermaid
flowchart LR
    C[Request] --> E[PEP on the resource-serving path]
    E --> D[PDP evaluates decision]
    I[PIP: trusted attributes] --> D
    P[PAP: managed policy] --> D
    D --> R[Decision and accompanying conditions]
    R --> E
    E -->|Permitted and conditions enforced| A[Read data or perform action]
    E -->|Conditions not met| X[Do not execute]
```

An API gateway can check endpoint-level permissions, but the service owning the data still needs sufficient object-level and field-level controls. A gateway knowing “allowed to call the view progress API” does not necessarily know which progress records the user may view.

Hiding a button in the UI is also not a sufficient PEP to protect the backend. Callers can send requests directly from another client. Call paths from batches, background jobs, and administrative tools must also be placed within an appropriate enforcement model.

## 5. The result is not just a Boolean

XACML distinguishes `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. An application may use a different data type, but keeping the meanings of these outcomes distinct helps avoid turning a missing rule or processing error into granted access. [Source: OASIS XACML 3.0 — Decision](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

| Outcome | Foundational interpretation | Example |
| --- | --- | --- |
| Permit | Request is allowed according to the policy outcome | Learner is allowed to view their own progress |
| Deny | Policy determines access is not allowed | Subject belongs to another tenant |
| NotApplicable | The policy under evaluation does not apply to the request | Policy only handles reads; request wants to delete |
| Indeterminate | Cannot determine outcome due to error/missing required data | Failed to fetch mandatory metadata |

`NotApplicable` is not “there is no prohibition so let it through.” It may be the outcome of a component policy; the system must combine policies according to the chosen algorithm and then enforce the final result.

A deny-by-default design executes the operation only when there is a valid final `Permit` and mandatory conditions can be enforced. OWASP recommends deny by default and checking permissions on every relevant request. [Source: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### Combining multiple policies requires rules

Suppose policy A lets instructors read gradebooks, while policy B handles gradebooks belonging to another tenant. You should not write “return immediately upon seeing one Permit” if the design requires tenant boundaries to always hold.

Similarly, do not assert that every policy engine defaults to “Deny always wins.” The outcome depends on the combining algorithm and policy structure. In this lesson's examples, mandatory boundaries are explicitly checked before granting access; privileged exceptions, if any, must be described and controlled separately.

If an algorithm is chosen that applies only the first matching rule, rule order becomes part of the policy. Changing the order during a refactor can alter permissions even though each individual condition looks unchanged.

## 6. Permit may carry enforcement conditions

A decision may allow reading data while restricting fields, rows, or accompanying side operations. For example, a support agent may view account status without receiving all personal information of a learner.

XACML distinguishes an obligation that must be fulfilled from advice that provides supplemental information. A mandatory protection condition must not be treated as a hint that can be skipped. [Source: OASIS XACML 3.0 — Result, Obligations and Advice](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

An illustrative result, not an XACML schema:

```json
{
  "decision": "PERMIT",
  "action": "profile.read",
  "resourceRef": "internal-profile-reference",
  "policyVersion": "profile-access-v4",
  "requiredOutputProfile": "SUPPORT_LIMITED_VIEW"
}
```

The PEP must not simply read `PERMIT` and serialize the raw database entity. It must construct the exact allowed representation. If the data-restriction condition cannot be fulfilled, the illustrative design does not release the full response as a fallback.

For state-changing operations, conditions may include separation-of-duties checks, prior approval steps, or recording evidence per policy. It is necessary to define what must complete before the effect is committed and how to handle failure of that condition.

Not every operational log line becomes a mandatory obligation for every operation. Mandates must originate from defined policy rather than turning every logging failure into undefined behavior.

## 7. Java example: decision to view one's own progress

Illustrative policy for a self-service endpoint:

- Only handles the read progress action.
- The account must be active.
- The subject and progress record must belong to the same tenant.
- The learner who owns the progress record must be the calling subject.

The example uses `record` and `enum` in Java 17 or later. Subject/resource values must be constructed by the server from trusted sources; do not bind client JSON bodies directly into these objects and treat them as proof.

```java
import java.util.UUID;

public final class SelfProgressPolicy {
    public enum Action {
        READ_PROGRESS,
        CHANGE_SCORE
    }

    public enum Decision {
        PERMIT,
        DENY,
        NOT_APPLICABLE,
        INDETERMINATE
    }

    public record Subject(UUID id, UUID tenantId, boolean active) {
    }

    public record Progress(UUID id, UUID tenantId, UUID learnerId) {
    }

    private SelfProgressPolicy() {
    }

    public static Decision evaluate(
            Subject subject, Action action, Progress progress) {
        if (action == null) {
            return Decision.INDETERMINATE;
        }
        if (action != Action.READ_PROGRESS) {
            return Decision.NOT_APPLICABLE;
        }
        if (subject == null || progress == null
                || subject.id() == null || subject.tenantId() == null
                || progress.id() == null || progress.tenantId() == null
                || progress.learnerId() == null) {
            return Decision.INDETERMINATE;
        }
        if (!subject.active()) {
            return Decision.DENY;
        }
        if (!subject.tenantId().equals(progress.tenantId())) {
            return Decision.DENY;
        }
        if (!subject.id().equals(progress.learnerId())) {
            return Decision.DENY;
        }
        return Decision.PERMIT;
    }
}
```

This is a narrow policy, not an entire policy engine. It does not grant exceptions for instructors or administrators, does not handle grade editing, and does not load data itself. An administrator wanting to view another person's progress needs a separate authoritative policy, not an implicit allow branch added to the self-service policy.

On the enforcement path, the illustrative principle is:

```text
Obtain subject from verified security context.
Obtain resource metadata within a controlled processing scope.
Evaluate the READ_PROGRESS request for that exact record.

If final result is not PERMIT:
    Do not return progress content.
    Classify the internal reason and respond per the API contract.

If PERMIT:
    Return the exact data representation allowed by policy.
```

Control must hold between when metadata is read and when data is used. If the object changes owner or tenant during that window, a decision based on the old record does not automatically apply to the new one.

## 8. From a single object to lists and queries

A detail endpoint and a list endpoint have different decision shapes. Being allowed to call `/progress` does not mean being allowed to read every record inside the result.

OWASP describes enforcement approaches for collections, such as checking each candidate, fetching permitted IDs, or applying authorization filters. Control must occur before unauthorized data is released. [Source: OWASP — Enforcing Access to Collections](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Decisions_And_Output_Handling_Cheat_Sheet.html#enforcing-access-to-collections)

With the self-service policy in Section 7, an illustrative query can carry direct constraints:

```sql
SELECT p.id, p.course_id, p.completion_percent
FROM learning_progress p
WHERE p.id = :requestedProgressId
  AND p.tenant_id = :trustedTenantId
  AND p.learner_id = :trustedSubjectId;
```

`requestedProgressId` is the target ID chosen by the request and handled as a parameter. The two values `trustedTenantId` and `trustedSubjectId` must come from verified context and bindings. Renaming a parameter does not make client-declared data trustworthy.

The query only illustrates row constraints for the example. Active-account conditions and other policies must still be enforced. Nor does it grant write or export permissions just because a single read was allowed.

If the same policy is used for lists, pagination, totals, and exports, those paths must preserve the same scope. Loading everything and sending it to the client to filter lets data cross the boundary even if the UI table shows only allowed rows.

For multi-resource batches, each outcome must be bound to its exact ID and action. A `Permit` for the first element must not be applied to the entire batch merely because they share an HTTP request.

## 9. Decisions have timing, scope, and freshness

### 9.1. TOCTOU: check before, use after

Suppose an instructor is authorized to edit a gradebook at check time. Before the update command is written, the gradebook is locked or the teaching assignment is revoked.

If the operation must ensure conditions still hold at execution time, it may need to check inside a transaction, use a version, or put conditions into a conditional update. Choose the mechanism based on the data source and required consistency level; merely adding an `authorize()` function at the start of the request does not prove concurrency is solved.

A decision response should also not become a reusable pass for every resource. If it is passed between components, its integrity must be protected and it must be bound to the exact subject, action, resource, and validity conditions.

### 9.2. Caches need to know what makes permissions change

For example, caching only by `subjectId` is insufficient if the same subject can read A but not B, or view but not edit.

A cache design may need to consider tenant, action, resource, policy version, grant version, and relevant context attributes. It is not necessary to put every conceivable attribute into the key; put the exact facts affecting the result and their invalidation/update mechanism.

If policy requires recent authentication, a `Permit` cached longer than the proof remains acceptable can allow an operation past its deadline. If a permission is revoked, the system must have a commitment on when the cache stops accepting the old entry.

Caching deny results can also delay newly granted permissions. Therefore, freshness is not only a security issue but also affects usability and operations.

### 9.3. Missing information does not create permission

A remote PDP timing out must be classified as an evaluation error, not defaulted to `Permit`. A system may have a defined fallback, such as a still-valid local policy, but must control the scope and version of that source.

Without valid permission proof, a deny-by-default design does not execute the action. Internally it should still record accurately that the evaluation source failed, rather than claiming the user definitely lacks a grant.

## 10. Internal decisions differ from HTTP responses

APIs need to translate outcomes and errors into meaningful responses, without exposing the entire policy structure or resource information.

Per RFC 9110, `401` relates to lacking valid authentication credentials and the response needs an appropriate challenge; `403` indicates the server refuses to fulfill the request. A server may use `404` instead of `403` to avoid disclosing the existence of a forbidden resource. [Source: RFC 9110, Sections 15.5.2 and 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2)

An example mapping, to be adjusted per API contract:

| Situation | Potentially appropriate public behavior | Internal classification |
| --- | --- | --- |
| Endpoint requires auth but lacks valid proof | Appropriate auth flow/challenge | Authentication required |
| Authenticated but lacks sufficient permission | `403`, or `404` per resource-hiding policy | Policy denial |
| No policy permits the action | Do not execute; respond per API | No applicable permission |
| Missing data or policy source failure | Appropriate service error or restricted response; do not execute | Decision evaluation failure |
| Policy requires fresher proof | Redirect/challenge per defined protocol | Additional authentication required |

Do not return an error body containing the owner's name, actual tenant, or resource content the request is not allowed to read. UI messages can be much simpler than the reasons stored in the audit system.

A `403` response also does not prove data was not leaked if the application already streamed part of the content before checking. The PEP must be placed before the step that releases protected data or effects.

## 11. Users, SSO, and workload identities

A user logging in via an IdP still needs local resource authorization from the application. Identity federation lets the application receive identity proof; it does not automatically define all permissions over courses, tenants, or business systems.

Similarly, an OAuth scope like `progress.read` can limit the token's access type, but does not implicitly permit viewing everyone's progress. The application must understand how scope combines with identity, resource scope, and grants.

For workloads, the subject can be a service account permitted to handle a type of job. If a service is acting on behalf of a user, distinguish the executing technical identity from the represented user.

A service with strong credentials that is not scope-restricted can become an avenue callers exploit to access resources beyond their own permissions. Do not let an unauthorized request pass merely because the next hop is called with a trusted service's credentials.

In the IAM lifecycle, group changes, account termination, or assignment expiration can all change decisions. Password and MFA strength cannot compensate for a privileged grant retained after it is no longer needed.

## 12. Auditing and verifying decisions

An illustrative trace:

```text
event_type: AUTHORIZATION_EVALUATED
decision_ref: internal-decision-reference
subject_ref: internal-subject-reference
tenant_ref: internal-tenant-reference
action: progress.read
resource_ref: internal-progress-reference
result: DENY
reason_code: SUBJECT_RESOURCE_SCOPE_MISMATCH
policy_version: progress-self-service-v2
enforcement_result: NO_DATA_RELEASED
```

If you only log what the PDP returned without knowing what the PEP did, the system could log `Deny` yet still return data due to an integration bug. Therefore, verification must observe both the decision and the enforcement outcome.

Do not put passwords, cookies, access tokens, or arbitrary sensitive attributes into logs just to explain policy. Resource IDs and subject IDs can also be sensitive; read access, retention periods, and data exported to observability tools need a clear purpose.

Important cases for the self-service example:

| Change from the permitted case | Expected outcome |
| --- | --- |
| Same subject, same tenant, active account, own progress | `Permit` and return only the allowed representation |
| Change progress owner | No data returned |
| Change resource tenant | No data returned, even if learner IDs unusually collide |
| Inactive account | Deny access per example policy |
| Missing mandatory metadata | Do not turn missing data into `Permit` |
| Change action from read to edit grade | Self-service policy does not grant permission for that action |
| Client self-sends admin role or owner ID | Does not replace trusted attribute sources |
| PDP error or timeout | Do not execute based on a fabricated `Permit` |
| Field-restriction condition present but PEP cannot apply it | Do not fall back to returning the full entity |
| Call list, batch, or export endpoint | Resource scope remains controlled |
| Permission revoked between check and write | Consistency mechanism enforces the operation's exact conditions |
| `Deny` in logs but data still appears in response | Identified as an enforcement bug, not considered a passing check |

Do not test only that authorized users succeed. Cases that change a single attribute such as tenant, action, or owner help catch missed conditions. Integration tests must observe both returned data and actual persisted changes.

## 13. Putting it together

A learning portal has learners, instructors, and support agents. Learners view their own progress; instructors view results for assigned classes; support agents view only a restricted profile representation.

When a learner changes the ID in the URL, the session remains valid, but the self-service decision denies access because the resource does not belong to them. When an instructor accesses a class in the same tenant to which they are not assigned, having the instructor role is also insufficient.

The support agent receives `Permit` for the restricted profile. The PEP builds the exact support DTO instead of returning the whole entity. If the representation builder fails, the application does not use the full entity as a fallback.

After an instructor transfers departments, their assignment is revoked. New decisions must reflect the change within the system's freshness commitment; an unexpired token does not preserve expired permissions.

Authorization decisions can be evaluated by a small function or a large policy system, but always require the same clarity: right subject, right action, right resource, right context, and fully enforced results.

## References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP Authorization Decisions and Output Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Decisions_And_Output_Handling_Cheat_Sheet.html)
- [NIST SP 800-162 — Guide to Attribute Based Access Control Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)
- [OASIS XACML Version 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)
- [RFC 9110 — HTTP Semantics, Client Error Responses](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5)
