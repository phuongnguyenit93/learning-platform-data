# Decision Advice: Advisory Information Accompanying an Authorization Decision

When a system evaluates permissions, the most important result is **whether the action is allowed to execute**. However, the same `DENY` decision can be more helpful if the policy engine attaches a hint code such as "manager approval required for access request"; similarly, a `PERMIT` decision may carry a reminder "document belongs to internal data". That supplementary information is commonly called **decision advice**.

**Decision advice** is **non-mandatory** guidance or explanatory information returned alongside an authorization decision. It can help the system display suitable messages, add context for support operations, or suggest next steps. However, advice **never replaces the authorization decision**, nor does it create new access permissions.

This lesson belongs to the **Policy decision** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Learners will connect advice to the **subject – action – resource – context** model, RBAC, ABAC, object-level and tenant permissions, the Policy Decision Point (PDP), Policy Enforcement Point (PEP), auditing, and server-side policy testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe **decision advice** and distinguish it from `PERMIT/DENY` decisions, **obligations**, policy conditions, and execution errors.
- Identify the component producing advice, the component consuming it, and how to handle unsupported advice.
- Design structured, scoped advice payloads that do not leak sensitive information.
- Implement server-side and UI interpretation of advice while preserving **deny by default** and independent authorization enforcement.
- Understand how advice is used for notifications, UX, operational support, and access-request workflow guidance.
- Write tests proving advice can be ignored **without altering decisions or skipping mandatory obligations**.

## 2. Where Does Decision Advice Fit in the Authorization Model?

A request is evaluated based on four core inputs:

| Component | Role | Example |
| --- | --- | --- |
| **Subject** | Authenticated identity | `user-17` is a `viewer` in tenant A |
| **Action** | Action requiring authorization | `document:publish` |
| **Resource** | Exact target resource affected | `document-42`, status `IN_REVIEW` |
| **Context** | Attributes relevant to the decision | Membership, document state, tenant policy |

Suppose an editor requests to publish a document yet lacks the `publisher` role. The PDP returns:

```json
{
  "effect": "DENY",
  "policyVersion": "documents-v4",
  "advice": [
    {
      "id": "suggest_permission_request",
      "version": 1,
      "parameters": {
        "permission": "document:publish",
        "helpTopic": "request-publisher-access"
      }
    }
  ]
}
```

In this example:

1. `effect: DENY` is the actual permission decision.
2. `suggest_permission_request` merely suggests the user can learn about the access-request process.
3. The PEP **must still block publishing** whether the UI displays the hint or not.
4. The hint may be displayed only when its contents do not reveal resources or internal policies the caller is not allowed to know about.

The example above is an **illustrative JSON format**, not a mandatory wire format across every policy engine. In XACML, advice is modeled via `AdviceExpression` and can attach to `Permit` or `Deny` effects; the PEP is not required to enforce advice. Other products may use different field names or mechanisms. The common invariant to preserve is that **advice is advisory**.

### Decision, Reason, and Advice Are Not the Same

| Data | Meaning | Example |
| --- | --- | --- |
| **Decision/effect** | Allow or deny per policy | `PERMIT`, `DENY` |
| **Reason code** | Supports policy analysis, typically for trusted systems | `ROLE_NOT_ALLOWED` |
| **Advice** | Guidance that may be used or ignored | `suggest_permission_request` |
| **Obligation** | Work that **must be completed** when enforcing the decision | `write_audit`, `mask_fields` |
| **Policy condition** | Condition evaluated to compute the decision | `resource.state == "APPROVED"` |

Advice sometimes carries a user-friendly explanatory code, yet **reason code and advice are not necessarily synonymous**. A system may withhold the denial reason while still returning a general reminder. Likewise, attributes used to **compute a decision** do not automatically become data permitted to send to the client.

## 3. How Does Decision Advice Differ from an Obligation?

This is the most important boundary.

| Criterion | **Advice** | **Obligation** |
| --- | --- | --- |
| Meaning | Supplementary suggestion/guidance | Mandatory duty attached to the decision |
| May the PEP ignore it? | **Yes**, if unsupported or unnecessary | **No**, if the obligation applies and is mandatory per contract |
| Does failure alter permissions? | Must not turn `DENY` into `PERMIT` or vice versa | Must fail safely; never execute `PERMIT` in violation of obligations |
| Valid example | Suggest reading access-request guide, show internal-data banner | Mask national ID before returning response, write mandatory audit |
| Primary goal | UX, explanation, guidance, and support | Ensure enforcement satisfies policy constraints |

Consider the decision:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {
      "id": "mask_fields",
      "parameters": { "fields": ["personalId"] }
    }
  ],
  "advice": [
    {
      "id": "show_internal_data_notice",
      "parameters": { "messageKey": "data.internal_notice" }
    }
  ]
}
```

With this decision, the PEP must **mask the `personalId` field** per the obligation before sending data. The internal notice is merely advice; the UI may omit the banner and the authorization result remains valid, provided no other policy mandates the banner.

**Design rule:** if a step is necessary to guarantee safety, security, or compliance, **do not express it solely as advice**. For example:

- "Suggest the user contact an administrator" can be advice.
- "Require MFA confirmation before editing bank details" must be a reliably enforced condition/additional authentication flow, not just advice.
- "Suggest viewing confidential data notice" can be advice when not mandatory.
- "Require watermarking exported files" needs an obligation or mandatory pipeline step.
- "Should log an audit" is insufficient to satisfy a mandatory audit requirement.

Emitting advice cannot "compensate" for a wrong authorization decision. If an actor in tenant A sends a request to tenant B, a reminder like "Be careful with cross-tenant data" **does not legitimize the access**.

## 4. Advice in Permit, Deny, and Other Outcomes

Many PDP models have states beyond `PERMIT` and `DENY`:

| Outcome | Meaning | Safe PEP Behavior |
| --- | --- | --- |
| `PERMIT` | Policy allows given evaluated inputs | Check mandatory obligations; execute strictly within proper scope |
| `DENY` | Policy denies the action | Block operation; may process non-sensitive advice |
| `NOT_APPLICABLE` | No policy/rule applies | Do not allow by default; handle per combining algorithm and system rules |
| `INDETERMINATE` | Unable to evaluate due to error/missing data | Fail closed at enforcement point; log error appropriately |

These names are common descriptions, similar to the XACML decision set. Not every product uses these exact four values. **An indeterminate outcome must never turn into `PERMIT` merely because advice suggests "try continuing"**.

In some standards, advice is attached to a specific effect: `Permit` or `Deny`. Do not assume every error decision includes advice. If the PDP returns no advice, the PEP must handle an **empty list** while still blocking/allowing based on the decision and mandatory obligations.

### Which Decisions Should Carry Advice?

Several common types of advice:

| Effect | Advice | Appropriate Usage |
| --- | --- | --- |
| `DENY` | `suggest_permission_request` | Point to guide docs or access-request workflow without granting permission itself |
| `DENY` | `suggest_switch_workspace` | Remind to check selected workspace **only if it does not reveal secret tenants** |
| `DENY` | `show_generic_access_denied_help` | Generic help for missing-permission errors |
| `PERMIT` | `show_internal_data_notice` | Display internal data warning via localized key |
| `PERMIT` | `suggest_optional_review` | Suggest voluntary review for content outside mandatory workflows |
| `PERMIT` | `show_expiration_hint` | Display an expiration time verified and permitted to disclose by policy |

Never use advice to assign roles, update ACLs, transition resource states automatically, or bypass approval workflows. Those actions require **dedicated actions, policies, and enforcement**.

## 5. PDP – PEP – Client Processing Flow

```mermaid
flowchart TD
    A["Client sends request"] --> B["Authentication: verify identity"]
    B --> C["PEP builds trusted subject, action, resource, context"]
    C --> D["PDP evaluates policies"]
    D --> E{"Effect?"}
    E -- "DENY" --> F["PEP blocks action"]
    E -- "NOT_APPLICABLE / INDETERMINATE" --> G["Fail closed per system policy"]
    E -- "PERMIT" --> H{"Can mandatory obligations be enforced?"}
    H -- "No" --> G
    H -- "Yes" --> I["PEP executes operation within permission scope"]
    F --> J["Select safe advice to present if needed"]
    I --> J
    G --> K["Return safe error and record telemetry"]
    J --> L["Authorized response + optional hints"]
    L --> M["UI may display or ignore advice"]
```

The diagram highlights several responsibilities:

1. **Authentication** verifies identity. Unauthenticated requests to endpoints requiring login return the appropriate authentication error.
2. **PEP** lives on the server, never relying on the UI to block access. It constructs the authorization request from verified identity, tenant principal, action, and resource.
3. **PDP** evaluates policies and returns the decision along with supplementary data (obligations/advice if supported).
4. **PEP** enforces the decision and mandatory obligations; only afterward does it consider using advice for messages/guidance.
5. **Client/UI** may ignore advice. Grant outcomes and data restrictions must never depend on whether the client processed advice.

Separating PDP/PEP is an architectural model; small apps may combine policy checks and enforcement in the same service. The rules regarding advice's non-binding effect remain unchanged.

## 6. Advice Data Contract

Structured advice is easier to process and test than free-form text strings. Example:

```json
{
  "id": "suggest_permission_request",
  "version": 1,
  "parameters": {
    "permission": "document:publish",
    "helpTopic": "request-publisher-access"
  }
}
```

The contract may include:

| Field | Purpose |
| --- | --- |
| `id` | Hint type within the PEP/UI supported list |
| `version` | Ensures compatibility as advice structures evolve |
| `parameters` | Values with explicit schema, validated at runtime |
| `appliesTo` (if needed) | Constrains the effect for which advice is valid |
| `audience` (if needed) | Indicates internal-only vs. safe to display |
| `messageKey` (if needed) | Message key for client-side translation/contextualization |

This is an illustrative model; not every tool is required to return all fields. Some systems use `AdviceId` and standard attribute lists, while others return custom metadata.

**Never allow client-supplied advice to make authorization decisions.** Advice must originate from the policy engine or an authenticated component, and consumers must validate its schema before sending to UI or logs. `id` or `parameters` values are never executable code, SQL commands, auto-opened URLs, or raw HTML rendered directly.

### Use Codes, Not Arbitrary HTML

Instead of having a policy emit:

```json
{ "messageHtml": "<a href='https://unknown.example'>Click here</a>" }
```

emit:

```json
{
  "id": "show_access_help",
  "version": 1,
  "parameters": { "messageKey": "authz.request_access_help" }
}
```

The application maps `messageKey` to a localized message already built into the system. If links are needed, use a **route/help-topic allowlist**, never navigating automatically to unverified URLs supplied by policies or object data. This reduces HTML injection, XSS, malicious redirects, and metadata leakage.

## 7. Server-Side Implementation Example

Suppose a user calls the document publishing API:

```http
POST /api/tenants/tenant-A/documents/doc-42/publish
Authorization: Bearer <access-token>
```

The actor may be an `editor` in tenant A, yet the policy requires `publisher` and the document in `APPROVED` state. The outcome will be `DENY` if permissions are lacking. The PDP may emit advice suggesting reading the access-request process, while the server must still halt the operation.

### Data Types and Handling Advice

```ts
type Effect = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Advice =
  | {
      id: "suggest_permission_request";
      version: 1;
      parameters: {
        permission: "document:publish";
        helpTopic: "request-publisher-access";
      };
    }
  | {
      id: "show_internal_data_notice";
      version: 1;
      parameters: { messageKey: "data.internal_notice" };
    };

type Obligation =
  | { id: "write_audit"; version: 1; eventType: string }
  | { id: "watermark_file"; version: 1; templateId: string };

type Decision = {
  effect: Effect;
  advice?: unknown[];       // External payloads must be validated at runtime.
  obligations?: unknown[];  // Also require validation and mandatory enforcement.
  policyVersion?: string;
};

const DISPLAY_ADVICE = {
  suggest_permission_request: {
    messageKey: "authz.request_publisher_access",
    helpTopic: "request-publisher-access"
  },
  show_internal_data_notice: {
    messageKey: "data.internal_notice",
    helpTopic: null
  }
} as const;

function safeAdviceForClient(rawAdvice: unknown[] | undefined) {
  const output: Array<{
    messageKey: string;
    helpTopic: string | null;
  }> = [];

  for (const item of rawAdvice ?? []) {
    const advice: Advice | null = validateKnownAdvice(item);
    if (!advice) continue; // Unsupported advice may safely be ignored.

    // Server determines message/route using a fixed allowlist.
    const display = DISPLAY_ADVICE[advice.id];
    output.push({
      messageKey: display.messageKey,
      helpTopic: display.helpTopic
    });
  }
  return output;
}
```

`validateKnownAdvice` is a runtime check that must be implemented with valid schema validation. The example illustrates the principle only; TypeScript casts alone cannot guarantee safety. Advice parameters from external sources **must never be placed directly into HTML, queries, or URLs**.

The `safeAdviceForClient` function intentionally **ignores unsupported advice**. It outputs only allowlisted message keys and routes. Fields like internal roles, admin emails, or sensitive document states must never flow automatically into client responses.

### PEP Enforcing the Decision

```ts
async function publishDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 if unauthenticated
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Server verifies active tenant principal.
  const principal = await principals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Tenant-scoped lookup; never load solely by document ID.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  const rawDecision: unknown = await pdp.evaluate({
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId,
      roles: principal.roles
    },
    action: "document:publish",
    resource: {
      id: document.id,
      tenantId: document.tenantId,
      state: document.state,
      ownerPrincipalId: document.ownerPrincipalId
    },
    context: { policyScope: "document-workflow" }
  });

  // Validate decision and obligations/advice; never blindly trust network payloads.
  const decision: Decision = parseDecision(rawDecision);

  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDecision(actor, tenantId, documentId, decision);

    // Advice is included only if policy permits disclosure.
    const hints = safeAdviceForClient(decision.advice);
    return res.status(403).json({
      error: "ACCESS_DENIED",
      hints
    });
  }

  // Execution function ensures transaction, resource state, current permissions,
  // and all mandatory obligations. Never use advice to decide permission.
  const result = await documentService.publishWithEnforcement({
    actor,
    principal,
    documentId,
    tenantId,
    obligations: parseRequiredObligations(decision.obligations)
  });

  return res.status(200).json({
    id: result.id,
    state: result.state,
    hints: safeAdviceForClient(decision.advice)
  });
}
```

This is illustrative code. `parseDecision`, `parseRequiredObligations`, and `publishWithEnforcement` require concrete implementations. Production systems should distinguish `DENY` from `NOT_APPLICABLE/INDETERMINATE` to return appropriate internal/HTTP codes; the snippet returns a generic `403` to highlight the rule **never grant access when effect is not `PERMIT`**. On `PERMIT`, unsupported or unfulfillable obligations must fail safely before releasing resources.

**Note on data and timing:** the actual publish operation must verify role, tenant, object, and state at update time using appropriate transactions/conditional updates to avoid TOCTOU. Advice never serves as proof that these conditions were satisfied.

## 8. When Should Advice Be Used?

### Help After Denial

Someone holding `document:read` without `document:publish` may receive `DENY` with `suggest_permission_request`. The UI shows a neutral message such as "You are not yet permitted to perform this operation. View access request guide." The link takes the user to a governed process; **actual permission granting still requires a separate admin action** and server-side checks.

Do not use prompts like "Ask the tenant B administrator to grant access" when the very existence of tenant B is protected information. In that case, use a generic message.

### Notices When Access Is Permitted

When `PERMIT` allows viewing an internal document, `show_internal_data_notice` advice can help the UI display a reminder. If policy requires the viewer to **mandatorily accept terms** or the file must be watermarked before download, a separate mandatory enforcement mechanism is needed.

### Operational Support and Guidance

Advice can attach troubleshooting codes like `check_access_request_status` or suggest contacting support. Those codes must be designed under strict control: an unauthorized account must not gain extra ability to infer roles, owners, data locations, or memberships merely from differing messages.

### Capturing Info for UX Analysis

Within trusted boundaries, the system can aggregate frequencies of advice such as `suggest_permission_request` to see where users get stuck in workflows. However, collection must respect personal data limits, tenant boundaries, and report viewing permissions; never log raw tokens or full attributes returned by the PDP.

## 9. Security Risks When Handling Advice

### Information Leakage via Advice

Suppose a user calls `GET /tenants/B/documents/secret-1` despite belonging only to tenant A. The PDP denies; if the hint says "Document is locked by tenant B's director", the system **leaked metadata** despite returning `DENY`.

Preventive principles:

- Expose only advice **independently reviewed for disclosure safety**.
- Never return info about specific roles, owners, classification labels, or tenants when the actor lacks permission to know them.
- Generic error messages paired with internal codes restricted to authorized support staff can be used.
- Never place advice from one tenant into another tenant's cache or response.

### Treating Advice as Privileged Commands

A field like `id: "grant_admin"` or `url: "..."` is not an instruction for the server. If code reads advice from the PDP and automatically modifies roles, fetches arbitrary links, or runs commands based on advice contents, the system creates a privilege-escalation surface. Permission-changing actions require **separate authorization actions**, enforced by the PEP.

### Offloading Security Controls to the Client

Wrong example: the PDP returns `PERMIT` with `hide_personal_id` advice; the server sends raw data and lets the UI optionally hide it. Anyone calling the API directly still receives `personalId`. If a field must be protected, the server requires **field-level authorization** or a **mandatory redaction obligation**, not mere advice.

### Confusing Advice Errors with Authorization Errors

If a UI component rendering advice fails, the PEP must never flip `DENY` to `PERMIT` to "avoid disrupting UX". Conversely, failing to display an optional hint must not turn a safe `PERMIT` into an implicit ACL change. This applies strictly to **failures of optional advice**; if the PDP fails to evaluate or a mandatory obligation fails, handle it per authorization safety rules.

### Caching and Changed Policies

Advice can depend on policy version, tenant, role, or resource state. If caching PDP outcomes, cache keys and TTLs must account for **subject, tenant, action, resource, context, and policy version** per system requirements. Avoid serving tenant A results to tenant B. Permission revocation requires an invalidation/re-evaluation strategy; **cached advice never determines access rights**.

## 10. Managing Advice as a Product Interface

Advice should have a registry or schema describing:

1. **ID and version**: accepted advice types; compatibility rules.
2. **Applicable effect**: `PERMIT` or `DENY`, preventing out-of-context hints.
3. **Audience**: internal-only, allowed for display, or stripped before response.
4. **Parameters**: data types, allowlisted values, max sizes, runtime validation.
5. **Localization**: message keys, languages, friendly phrasing without leaking policy internals.
6. **Fallback**: ignore unsupported advice; authorization decision remains in force.
7. **Telemetry**: log needed metrics and policy version when appropriate, without spreading sensitive info.

When updating policies, verify that older PEPs handle new advice without **altering enforcement**. Unsupported advice can be safely ignored regarding permission semantics, yet should still be logged in internal telemetry if rollout quality needs tracking.

### Do Not Use UX Messages as Policy

For example, a label "Only admins can publish" helps users understand the situation, yet **actual policy must live on the server**. If roles change, an outdated UI translation must never cause the server to allow invalid operations. Advisory copy should also avoid hardcoding claims about policies that vary by tenant or object.

## 11. Testing Decision Advice

Tests must verify **effect, mandatory obligations, and data impact** before checking UX messages.

Assumed environment:

- Lan is an `editor` in tenant A without `document:publish`.
- Minh is a `publisher` in tenant A; document `doc-A-1` is `APPROVED`.
- Tenant B has `doc-B-1`; Lan and Minh have no permissions in B.
- Policy can return `suggest_permission_request` advice when lacking permission and `show_internal_data_notice` when allowed to view internal documents.

| Test Case | Input/Scenario | Expectation |
| --- | --- | --- |
| `DENY` with advice | Lan calls publish on `doc-A-1` | Blocked; advice may be displayed; state unchanged |
| `DENY` without advice | PDP returns `DENY` with empty list | Still blocked, no hint needed |
| `PERMIT` with advice | Minh publishes eligible document | Valid operation; UI may display or ignore hint |
| Unsupported advice | PDP adds `id`/version without handler | Does not change effect; hint safely ignored |
| Invalid advice schema | Parameters have wrong type or exceed length | Not rendered unsafely; appropriate telemetry logged |
| Advice with untrusted HTML/URL | Payload contains script tags or arbitrary URLs | No HTML rendered / script run / URL auto-opened |
| Cross-tenant info | Lan calls tenant B document | Never reveals owner, state, or existence of resource B |
| Advice when obligation fails | `PERMIT`, mask/audit obligation cannot complete | No data released; advice never causes "ignore error" |
| `INDETERMINATE` | PDP times out or missing data | Fail closed; never rely on advice to grant permission |
| UI-only disable | Publish button hidden per hint, yet API called directly | API still uses PEP, blocking unauthorized user |
| Role changed | Revoke Minh's permission then send new request | Decision uses current permissions; advice never preserves old access |
| Cross-tenant cache | Cached data from tenant A, request for tenant B | Never returns tenant A advice/metadata to B |
| Localized advice | One `messageKey` across multiple languages | Effect unchanged, independent of translation |
| No advice handler | Legacy client or PEP ignores `advice` | Permissions and mandatory obligations remain correct |

### Key Invariant Tests

With the exact same authenticated input, policy, and decision attributes, run two pairs of cases:

```text
Case A: effect = DENY, advice = [suggest_permission_request]
Case B: effect = DENY, advice = []
Expectation: neither executes the action, neither writes unauthorized data.

Case C: effect = PERMIT, advice = [show_internal_data_notice]
Case D: effect = PERMIT, advice = []
Expectation: both enforce the same permissions and the same mandatory obligations.
The only permitted difference lies in the optional hints.
```

Inspect response body, HTTP status, database state, emitted events, and logs/audits. On sensitive APIs, whether a hint appears **does not prove** authorization is correct; what matters is that actual data and actions always obey policy.

## 12. Common Design Mistakes

**Using advice instead of obligations.** "Should mask data" does not stop the server from returning raw data. Use field-level authorization or mandatory obligations.

**Turning advice into automatic commands.** A hint "request publisher permission" does not mean the PEP grants the publisher role to the user.

**Sending full internal advice to the client.** Denial reason payloads can reveal roles, tenants, security labels, owners, or hidden conditions.

**Skipping parameter validation.** Rendering HTML/URL strings from a policy engine as trusted input introduces injection or redirect vulnerabilities.

**Mixing advice with cached decisions.** Hints cached in tenant A can accidentally surface in tenant B if keys use only the action.

**Flipping outcomes when advice errors.** A failing hint-rendering handler must never alter the authorization decision. Conversely, a policy evaluation error must never masquerade as a harmless advice error.

**Relying solely on notices to guard the UI.** Hiding buttons or showing tooltips in the UI still requires server-side permission checks at every endpoint.

## 13. Decision Advice Design Checklist

- Does the policy clearly separate `effect`, `obligations`, and `advice`?
- When advice is ignored or unsupported, does the authorization decision remain unchanged?
- Which advice items are allowed out to the client? Can they leak tenants, resources, roles, or states the actor cannot see?
- Do `id`, `version`, and `parameters` have schemas and allowlists in the PEP/UI?
- Is advice being used for a step that **ought to be mandatory** such as masking, MFA, auditing, watermarking, or granting?
- Does the server enforce RBAC, ABAC, tenant, and object authorization **independently** of advice?
- Do `NOT_APPLICABLE`, `INDETERMINATE`, and PDP error paths fail closed?
- When policies change, are versions, caches, localization, and legacy PEPs tested for compatibility?
- Are missing advice, unsupported advice, malicious payloads, and cross-tenant requests tested?
- Are side effects and actual data checked, rather than just status codes or hint appearance?

## Summary

**Decision advice** is advisory information that can accompany a policy evaluation outcome, helping the system guide users and explain access situations. It **grants no permissions, never replaces `PERMIT/DENY`, and does not force the PEP to act**. Security responsibility remains with authentication, policy evaluation across **subject – action – resource – context**, RBAC/ABAC/object/tenant checks, and server-side enforcement of mandatory obligations. When advice is schema-validated, scrubbed of sensitive info, and treated as optional UX data, the system delivers helpful feedback while preserving **deny by default** and **least privilege**.
