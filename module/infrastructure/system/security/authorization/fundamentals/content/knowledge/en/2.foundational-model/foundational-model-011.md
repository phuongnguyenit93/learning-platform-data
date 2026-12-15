# Advice — Recommendations Accompanying Authorization Decisions

In the foundational model of **SECURITY_AUTHORIZATION_FUNDAMENTALS**, an authorization system answers the question: **can a subject perform an action on a resource within the current context?** In addition to an allow or deny outcome, a policy engine sometimes returns guidance for the enforcing component. That information is called **Advice**.

Advice helps a system explain or assist with handling a decision, yet **does not itself create access permissions**. Understanding Advice properly is especially helpful when implementing RBAC, ABAC, object-level permissions, multi-tenancy, centralized policies, and access-decision auditing.

## 1. What Is Advice?

**Advice** is advisory or recommended information returned **alongside an authorization decision** so that the decision consumer can perform supplementary behavior, such as showing a notice, suggesting an access-request workflow, or enriching observability data. Advice is **optional**: the enforcement component can ignore Advice and still process the access outcome according to the primary decision.

In systems using **XACML (eXtensible Access Control Markup Language)** terminology, Advice is a structured piece of information that a **Policy Decision Point (PDP)** can return alongside policy evaluation results. The purpose of Advice is to assist the **Policy Enforcement Point (PEP)**, not to replace the decision's effect.

```text
authorizationRequest = (subject, action, resource, context)

authorizationResult = {
  decision: Permit | Deny | NotApplicable | Indeterminate,
  advice: [ ... ],       // information that may be processed or ignored
  obligations: [ ... ]  // mandatory requirements if specified by policy
}
```

The snippet above is a **conceptual model**, not a mandatory API or JSON format across all libraries. A simple system might only use `allow: true/false`; a standards-based policy engine might use multiple decision states. Regardless of representation, Advice remains supplementary information accompanying a decision.

For example, an employee is permitted to view an internal document. The PDP returns `Permit` and Advice `SHOW_CLASSIFICATION_NOTICE` so the UI displays an “Internal Document” label. If the UI does not display the label, the `Permit` decision **does not automatically become `Deny`**. Conversely, someone not permitted to view a document may receive `Deny` and Advice `SHOW_ACCESS_HELP` to display a help link; that Advice **does not grant them permission to read the document**.

> **Remember:** The decision states **whether access is granted**; Advice states **what else may be done when acting on the decision**.

## 2. Where Does Advice Fit in Authorization Architecture?

In an architecture separating policy from business code, common components include:

| Component | Primary Responsibility | Relationship with Advice |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Blocks/allows operations at the API, service, or access gateway | Receives decisions, enforces effect, and **may** handle Advice |
| **PDP — Policy Decision Point** | Evaluates policies against subject, action, resource, context | Produces decisions and returns Advice matching applied rules |
| **PAP — Policy Administration Point** | Manages, versions, and approves policies | May manage configuration generating Advice alongside policies |
| **PIP — Policy Information Point** | Supplies attributes, relationships, and context data | Provides inputs for PDP evaluation; never grants rights via Advice |

```mermaid
flowchart TD
    A[Client requests access] --> B[Server-side PEP]
    B --> C[PDP evaluates policy]
    D[PIP: identity, membership, resource, context] --> C
    C --> E{Decision outcome}
    E -->|Permit + Advice| F[PEP allows operation]
    E -->|Deny + Advice| G[PEP denies operation]
    E -->|Indeterminate / NotApplicable| H[PEP applies safe default]
    F --> I[May process Advice appropriately]
    G --> I
    H --> J[Never infer permissions from Advice]
```

A proper processing flow typically looks like this:

1. **The server authenticates the request** and builds the subject from verified identity; loads resources, attributes, and relationships from trusted sources.
2. **The PDP evaluates** `(subject, action, resource, context)` under applicable policies, optionally producing Advice attached to the outcome.
3. **The PEP enforces the decision**: proceeds with the protected operation only if the final decision permits and mandatory requirements have been handled.
4. **The PEP or presentation layer may handle Advice**, e.g., mapping advice codes to safe messages; such handling must never escalate privileges or bypass enforcement.
5. **The auditing system** records the decision and necessary metadata at an appropriate level of detail to avoid leaking sensitive data.

Never forward the entire raw PDP result object straight to clients. The PEP must explicitly decide what data is safe to expose externally, especially on `Deny` outcomes or cross-tenant resources.

## 3. How Does Advice Differ from Obligation?

This is the most important distinction in this lesson. In the XACML model, an **Obligation** is a **mandatory** action or requirement accompanying a decision that the PEP must satisfy when enforcing that decision; if an applicable Obligation cannot be fulfilled, the PEP must not execute access as though required conditions were met. **Advice** may be ignored by the PEP without altering the decision's validity.

| Criterion | **Advice** | **Obligation** |
| --- | --- | --- |
| Role | Recommendation, guidance, or supplemental information | Mandatory condition/action for enforcing the decision |
| Can be ignored? | Yes, if not needed for the security decision | No, when an Obligation applies and must be executed |
| If unprocessable | Original decision remains unchanged | Must not allow access by default; handle failure safely |
| `Permit` example | Suggest displaying an “Internal” badge | Write mandatory audit log before disclosing data |
| `Deny` example | Show instructions to request access | Record a mandatory denial event, if required by policy |
| Where handled | PEP, UI, or auxiliary services depending on design | PEP and trusted enforcement components coordinated by the PEP |

**Question to pick the right one:** “If this side action fails, is the system still permitted to carry out the decision without violating security policy or compliance requirements?” If the answer is **no**, that action must be designed as an Obligation or another mandatory enforcement mechanism, never merely labeled as Advice.

For example: “Show a hint to contact an administrator” is reasonable Advice. “Must write an audit log before exporting sensitive data” is a mandatory requirement and should be handled as an Obligation or equivalent control. Placing audit logging into Advice risks allowing access even when auditing was skipped.

## 4. How Is Advice Attached to a Decision Outcome?

In **XACML 3.0**, policies can define an **AdviceExpression** with an `AdviceId` and an `AppliesTo` attribute indicating whether the Advice applies to `Permit` or `Deny`. As rules and policies are evaluated, the PDP collects relevant Advice according to the policy evaluation semantics and returns it with the decision. Advice is not a new condition that converts `Deny` into `Permit`.

**Policy pseudocode** example (for explanation only, not valid XACML syntax):

```yaml
policy: read-internal-document
target:
  action: document:read
rules:
  - when: subject.hasActiveMembership(resource.tenantId)
          && subject.canRead(resource)
    effect: Permit
    advice:
      - id: SHOW_INTERNAL_NOTICE
        appliesTo: Permit

  - when: subject.hasActiveMembership(resource.tenantId)
          && !subject.canRead(resource)
    effect: Deny
    advice:
      - id: SHOW_ACCESS_HELP
        appliesTo: Deny
```

These rules describe intent only. A real policy must also specify rule-combining behavior, handling for non-matching rules (`NotApplicable`), and evaluation failures (`Indeterminate`). Emitted Advice must stay consistent with the **final combined decision**, avoiding showing an “allowed” message when the effective result is actually a denial.

### Advice Should Have a Stable Structure

Instead of returning free-form message strings from the PDP, Advice can be defined using controlled codes:

```json
{
  "decision": "Deny",
  "advice": [
    {
      "code": "SHOW_ACCESS_HELP",
      "messageKey": "authorization.accessHelp"
    }
  ]
}
```

The application maps `messageKey` to approved copy in the user's language. This allows changing UI wording without changing authorization logic, while reducing the risk of injecting policy strings unsafely into HTML or logs. `messageKey` is not proof of authorization and should never be used as an input to access decisions.

## 5. End-to-End Example: Reading Documents in a Multi-Tenant System

Suppose a document management app has two classification levels: `internal` and `restricted`. Each user may be a `viewer`, `editor`, or `tenant_admin` in one or more tenants. The read policy specifies:

- The subject must hold an active membership **in the document's tenant**.
- Members of any role may read `internal` documents belonging to their tenant.
- Only `editor` and `tenant_admin` may read `restricted` documents in that tenant; this is an **illustrative business assumption**, not a universal RBAC rule.
- For any denial, the app may show general help guidance provided doing so leaks no resource details.
- When allowing a read of a `restricted` document, the app may display a classification notice label. Because the label is informational only, this example models it as Advice. If the label is mandatory, switch to an enforced mechanism.

| Subject, Action, and Resource | Decision | Possible Advice Returned | Meaning |
| --- | --- | --- | --- |
| `viewer` in tenant A reads A's `internal` document | `Permit` | None | Permitted to read per policy |
| `viewer` in A reads A's `restricted` document | `Deny` | `SHOW_ACCESS_HELP` | May suggest how to request access, without returning content |
| `editor` in A reads A's `restricted` document | `Permit` | `SHOW_RESTRICTED_NOTICE` | Permitted to read and may see warning badge |
| `tenant_admin` in B reads A's document | `Deny` | `SHOW_ACCESS_HELP` or none | Admin rights in B carry no weight in A |
| Subject without active membership in A | `Deny` | General help hint or none | Never disclose owner, title, or classification |

### Implementing a Minimal PDP in TypeScript

The example below uses fixed-code `Advice`. `subject` is constructed from the authenticated session and **server-managed** memberships; `document` is authoritative data loaded by the server. Never take roles, owner, or tenant from client-submitted payloads.

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Subject = {
  id: string;
  memberships: readonly Membership[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  classification: Classification;
};

type Advice =
  | { code: "SHOW_ACCESS_HELP"; messageKey: "authorization.accessHelp" }
  | {
      code: "SHOW_RESTRICTED_NOTICE";
      messageKey: "authorization.restrictedNotice";
    };

type AuthorizationResult = {
  decision: "Permit" | "Deny";
  advice: readonly Advice[];
  // Server-only for explanation and auditing; not returned to client by default.
  reason: "ALLOWED" | "NO_MEMBERSHIP" | "ROLE_RESTRICTED";
};

function evaluateRead(subject: Subject, doc: DocumentResource): AuthorizationResult {
  // Example assumes at most one active membership per tenant.
  const membership = subject.memberships.find(
    (m) => m.active && m.tenantId === doc.tenantId
  );

  const deny = (reason: "NO_MEMBERSHIP" | "ROLE_RESTRICTED") => ({
    decision: "Deny" as const,
    reason,
    advice: [
      {
        code: "SHOW_ACCESS_HELP" as const,
        messageKey: "authorization.accessHelp" as const,
      },
    ],
  });

  if (!membership) return deny("NO_MEMBERSHIP");
  if (doc.classification === "restricted" && membership.role === "viewer") {
    return deny("ROLE_RESTRICTED");
  }

  return {
    decision: "Permit",
    reason: "ALLOWED",
    advice: doc.classification === "restricted"
      ? [{
          code: "SHOW_RESTRICTED_NOTICE",
          messageKey: "authorization.restrictedNotice",
        }]
      : [],
  };
}
```

The example intentionally separates **decision** from **advice**. `evaluateRead` computes access from membership and document classification; Advice is attached **only after the decision branch is determined**. A vital rule is: stripping the entire `advice` field from the result must never change `Permit` to `Deny` or vice versa.

### PEP Handling Decision and Advice

Server-side pseudocode handling `GET /documents/:id`:

```ts
const subject = await getAuthenticatedSubject(request); // trusted source
if (!subject) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const document = await loadDocumentFromDatabase(request.params.id);
if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

const result = evaluateRead(subject, document);
await recordAuthorizationDecision({
  subjectId: subject.id,
  action: "document:read",
  resourceId: document.id,
  tenantId: document.tenantId,
  decision: result.decision,
  reason: result.reason,
});

if (result.decision !== "Permit") {
  return reply.status(403).send({
    error: "ACCESS_DENIED",
    advice: publicSafeAdvice(result.advice),
  });
}

return reply.status(200).send({
  document: projectReadableFields(document),
  advice: publicSafeAdvice(result.advice),
});
```

Functions `getAuthenticatedSubject`, `loadDocumentFromDatabase`, `recordAuthorizationDecision`, `publicSafeAdvice`, and `projectReadableFields` are **illustrative integration points**, not complete standalone code. `publicSafeAdvice` permits only approved Advice codes to reach the client; `reason` stays on the server. If the system wishes to hide resource existence, the PEP can return `404` instead of `403` under a consistent strategy to avoid information leaks via response differences.

A **mandatory** audit record should not rely on the Advice mechanism. If audit logging failure must block access for compliance, the PEP must enforce it via a mandatory mechanism and handle errors fail closed. Calling `recordAuthorizationDecision` in the pseudocode illustrates audit placement, not the full failure-handling policy.

## 6. Advice in RBAC, ABAC, Object-Level Permissions, and Tenancy

Advice can accompany many decision models, yet **must never replace authorization inputs or rules**.

| Model | Primary Decision Data | Appropriate Advice | What to Avoid |
| --- | --- | --- | --- |
| **RBAC** | Scoped roles and assigned permissions | Suggest contacting an admin when lacking permission | Auto-assigning a new role upon receiving Advice |
| **ABAC** | Verified subject, resource, and context attributes | Suggest completing profile attributes for a workflow | Trusting new attributes sent by the client alongside Advice |
| **Object-level permissions** | Owner, share lists, per-resource relationships | Suggest requesting access from the owner through a safe flow | Disclosing resource names/owners unknown to the subject |
| **Multi-tenant** | Membership and policies in the resource's tenant | Provide guidance on the safely identified tenant's access flow | Using tenant A's Advice to bypass tenant B's boundary |

ABAC example: a policy may deny `document:export` because `subject.trainingCompleted` is unmet and return Advice pointing to the training page. Once training is finished, **the server must verify the updated attribute and re-evaluate the policy**. A client claiming “I followed the Advice” does not convert the prior decision into `Permit`.

## 7. Designing Safe and Maintainable Advice

### 7.1. Use Controlled Advice Codes

Prefer stable `code`/`messageKey` identifiers over free text. The PEP or UI uses an allowlist of codes, reviewed messages, and constrained parameters. Never let a string returned by a policy turn into unvalidated HTML, redirect URLs, or executable commands.

### 7.2. Never Disclose Data on Denial

Advice such as “Ask owner Alice of document Product X Passwords” leaks sensitive information even when `decision = Deny`. Especially for cross-tenant objects, use only generic notices or omit Advice entirely. If Advice carries parameters, verify the recipient is authorized to learn every parameter value.

### 7.3. Separate Optional Actions from Mandatory Ones

If the security team requires a mandatory action (e.g., recording consent, applying mandatory watermarks, or conditional audit logging), build an appropriate **Obligation / enforcement mechanism**. Modeling it as Advice risks users skipping essential steps.

### 7.4. Ensure Decisions Are Enforced Server-Side

Clients may display advice, yet must never unlock resources based on Advice. Every protected action must be checked at the server-side PEP, even when UI buttons are hidden. When subject, role, membership, resource, or context changes, re-evaluate decisions appropriately; Advice cached in the UI holds no value as an access ticket.

### 7.5. Policy Governance and Observability

Changing Advice can impact user experience, API contracts, or operational metrics. Version code conventions, control who may edit policies, and log decision type, rule/policy version, and emitted Advice IDs (when helpful). Never log tokens, sensitive resource data, or private details solely to support displaying Advice.

## 8. Testing Advice Behavior

When writing unit tests for the PDP and integration tests for the PEP, verify **both access outcomes and Advice handling**:

| Test Case | Expectation |
| --- | --- |
| Authorized subject, PDP returns `Permit` without Advice | API allows operation if other mandatory conditions pass |
| Authorized subject, PDP returns `Permit` with badge Advice | API still allows; badge may be displayed |
| UI/PEP does not support an optional Advice code | Allow/deny outcome stays unchanged despite missing Advice handling |
| Unauthorized subject, PDP returns `Deny` with `SHOW_ACCESS_HELP` | API denies; no document content returned |
| Client tampers with or spoofs Advice to `Permit` | Grants nothing because PEP trusts only server-side evaluation |
| Tenant B subject accesses tenant A document | Denied, with no document metadata leaked in Advice |
| One rule emits Advice but another rule overrides to deny | Returned details match the final decision; no misleading grant hints |
| Mandatory obligation fails | Do not default to allowing access just because optional Advice succeeded |
| Membership revoked after an earlier decision | Subsequent request evaluated against current state per design |

A valuable invariant check is:

```text
enforce(decision, advice = [])
    == enforce(decision, advice = [optionalAdvice])

// Considering only allow/deny outcomes; auxiliary UI/logs may differ.
```

If both sides yield **different access rights** merely due to optional Advice, the system is conflating advisory output with enforcement. Conversely, for an applicable Obligation, whether the mandatory duty can be fulfilled **can** determine whether the PEP may proceed.

## 9. Common Misconceptions

1. **“Advice is an extra permission.”** False: Advice does not authorize actions disallowed by policy.
2. **“Deny with Advice means retrying without the PDP.”** False: requesting access, completing profiles, or switching tenants are workflow steps; the server must verify and re-evaluate with updated data.
3. **“Mandatory sensitive-data warnings are also just Advice.”** Incorrect if displaying them is a legal/security requirement; design as a mandatory requirement.
4. **“Advice can always be passed straight to the UI.”** No: filter by sensitivity, tenant scope, and an approved code allowlist.
5. **“Having Advice lets you ignore `Indeterminate`.”** No: evaluation failures must be handled safely; Advice never validates an uncertain outcome.
6. **“Hiding features based on Advice already protects the API.”** No: the server-side PEP must inspect and enforce policy on every request.

## 10. Knowledge Self-Check

**Scenario A.** The PDP returns `Deny` and Advice `REQUEST_APPROVAL`. The user clicks “Approval request submitted”. May the system return the data immediately?

**Answer:** No. Access is permitted only once rights are granted and the request re-evaluates to `Permit`.

**Scenario B.** Policy mandates writing an audit log before exporting data. A developer places that requirement into the `advice` array; the logging service fails, yet the API still returns the data. Where is the bug?

**Answer:** A mandatory condition was modeled using optional Advice. Use an Obligation or equivalent enforcement mechanism with appropriate failure handling.

**Scenario C.** A tenant B user guesses a tenant A document ID. The PDP returns `Deny` along with Advice containing the document's title and owner name. Does `Deny` sufficiently protect the data?

**Answer:** Not yet. Advice leaked resource metadata. The PEP must filter contents and policies must restrict what information is disclosed upon denial.

## 11. Conclusion

**Advice is recommended guidance accompanying an authorization decision; it is neither a permission nor an enforcement condition.** In a PDP/PEP architecture, the `Permit` or `Deny` decision and mandatory requirements govern access behavior; Advice merely supports notifications, guidance, or auxiliary UX.

When designing policies for RBAC, ABAC, object-level access, or multi-tenancy, draw a crisp boundary between **access permissions**, **mandatory requirements (Obligations)**, and **optional recommendations (Advice)**. Always enforce authorization server-side, protect Advice payloads from information leaks, audit selectively, and test that adding or removing Advice never changes access outcomes.
