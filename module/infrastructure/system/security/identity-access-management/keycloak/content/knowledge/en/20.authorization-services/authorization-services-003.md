# Distinguishing Policy Decision Point from Policy Enforcement Point

Keycloak can evaluate an authorization request and conclude whether a subject is allowed to perform an action on a resource. For that conclusion to protect data, a component on the actual processing path must inspect the result and block unauthorized actions.

These two responsibilities belong to the **Policy Decision Point — PDP**, where decisions are made, and the **Policy Enforcement Point — PEP**, where decisions are enforced. Understanding this boundary helps avoid a situation where policies in Keycloak are completely sound, yet the API still allows access because the corresponding check is missing.

This lesson uses the `invoice-api` service as an example: a user wants to read or approve an invoice. The architecture applies to applications and services across platforms, independent of programming language or framework.

## 1. Decision and Enforcement Are Two Different Actions

Suppose the system has a rule: only someone in the accounting department who meets the tenant condition may approve an invoice.

- The PDP receives an authorization request, evaluates the relevant policies, and produces a result for the queried resource and action.
- The PEP receives the business request, identifies the exact resource and action, fetches or inspects the applicable decision, and then permits or blocks execution.

The PDP does not automatically know about every HTTP request entering `invoice-api`. If the API does not send a request to the PDP or check permissions granted in a token, centralized policies have no opportunity to affect that request.

| Aspect | PDP | PEP |
|---|---|---|
| Primary question | Given these inputs, should permission be granted? | Does the current request meet the conditions to proceed? |
| Typical inputs | Identity, resource, scope, attributes, and policies | Live request, token, route, business object, and decision |
| Output or action | Decision or set of granted permissions | Block the request or allow protected processing to run |
| Typical location in this lesson | Keycloak Authorization Services | API middleware, properly designed gateway, or service-level check layer |
| Dangerous mistake | Mis-evaluating policies or lacking trusted data | Failing to call the check, querying the wrong permission, ignoring the result, or checking after modifying data |

These names describe roles; each role does not have to be a separate server. A single application can contain multiple enforcement points. Within the resource authorization scope of this lesson, Keycloak serves as the PDP, while the application serving the resources needs a PEP. [Authorization Services Architecture](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_overview_architecture) describes this separation.

## 2. Placing PDP and PEP in the Full Picture

Two other roles help clarify where decision data comes from and who manages the rules:

| Role | Responsibility | Example |
|---|---|---|
| PAP — Policy Administration Point | Manage the resource, scope, permission, and policy model | Administrator configures Authorization Services via UI or appropriate API |
| PDP — Policy Decision Point | Evaluate requests against policies and available data | Keycloak computes the `approve` permission on an invoice resource |
| PIP — Policy Information Point | Provide information for the evaluation process | Identity, roles, groups, or attributes placed into a trusted context |
| PEP — Policy Enforcement Point | Apply the result where the request can take effect | `invoice-api` blocks an invoice approval call when unauthorized |

The PAP, PDP, PIP, and PEP roles are presented in [Keycloak's architecture documentation](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/auth-services-architecture.adoc).

You should not infer that Keycloak automatically reads every state in the business database. If an authorization condition needs the invoice's tenant or document status, there must be a design to supply that information into evaluation or check it in the API. Self-declared caller data does not become trustworthy just because it is sent to the PDP.

For instance, an `X-Tenant: tenant-a` header might represent the tenant the user wants to access; it does not prove the user belongs to that tenant. The API needs to cross-check the authenticated identity against the actual tenant and object.

## 3. Separating Authentication, Authorization Decisions, and Business Operations

A valid token answers part of the question about identity and context confirmed by the issuer. It does not inherently permit every operation at the API.

The processing chain should have clear steps:

1. The API verifies the token per the security contract: signature mechanism or appropriate validation, issuer, expected audience, and lifetime.
2. The API identifies the subject and necessary context from verified data.
3. The PEP maps the request to a specific resource and scope.
4. The PEP obtains or verifies the decision matching that resource and scope pair.
5. Only when permitted may the business logic execute the protected effect.

Do not replace step 4 with the condition "the token has a valid signature". Nor should you use an arbitrary role in the token to conclude every resource is permitted if the actual authorization model requires per-resource conditions.

An endpoint may require both authorization and business invariants. For example, a user has the `approve` permission, but the invoice was already cancelled or the amount changed during processing. The API must still protect transaction correctness using current data and appropriate consistency mechanisms.

## 4. The Resource Model Must Match What the PEP Protects

Suppose in Keycloak, `invoice-api` is configured as a resource server. The system has a resource representing invoice `1042`, with scopes `view` and `approve`.

| Component | Example | Role |
|---|---|---|
| Resource server | `invoice-api` | Authorization Services configuration space for the API |
| Resource | Resource for invoice `1042` | Object queried for permission |
| Scope | `view`, `approve` | Protected action |
| Policy | Condition on department, tenant, or designed attributes | Evaluation rule |
| Permission | Links resource or scope to policies | Specifies which policies apply to a permission request |
| PEP mapping | `POST /invoices/1042/approve` → corresponding resource, scope `approve` | Connects real requests to the authorization model |

Resources, scopes, policies, and permissions belong to the Authorization Services model; the level of detail should fit the application's scale. You can use per-object resources or a resource-type model, but you must understand the granularity each model actually protects.

If Keycloak only knows a generic "invoice" resource, a decision on that resource does not by itself prove the user can read invoices of every tenant. Object-level checks must be expressed in policies and evaluation data, or consistently supplemented in the API.

Mapping in the PEP must be server-managed. For an invoice approval endpoint, do not take a raw scope from the request body and check that scope. A caller could send `view` to bypass the `approve` check if the API lets the caller pick which permission to verify.

Similarly, do not query permission on invoice `1042` and then use ID `2048` from another field to update. The checked object and the modified object must be the exact same object per the system's identifier convention.

## 5. Approach One: PEP Queries PDP During Request Handling

In this approach, the API authenticates the request and asks Keycloak for permission on the operation about to be executed.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as invoice-api / PEP
    participant K as Keycloak / PDP
    participant D as Invoice Data
    C->>P: POST /invoices/1042/approve + token
    P->>P: Verify token, identify resource and scope approve
    P->>K: Request decision for this resource and scope
    K->>K: Evaluate policies and permissions
    alt Permitted
        K-->>P: Permit result
        P->>D: Approve invoice after business checks
        P-->>C: Result
    else Not permitted
        K-->>P: Deny
        P-->>C: Deny, do not approve invoice
    end
```

### 5.1. Example Decision Request to Keycloak

Keycloak 26.2.5 supports requesting permissions at the token endpoint using the UMA grant. The following example queries a resource and scope pair, with `response_mode=decision` to obtain a decision result. `KC_RESOURCE_ID` is the resource ID determined server-side; `SUBJECT_ACCESS_TOKEN` is the token representing the subject to be evaluated.

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/token' \
  --header "Authorization: Bearer ${SUBJECT_ACCESS_TOKEN}" \
  --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:uma-ticket' \
  --data-urlencode 'audience=invoice-api' \
  --data-urlencode "permission=${KC_RESOURCE_ID}#approve" \
  --data-urlencode 'response_mode=decision'
```

A permit result looks like:

```json
{
  "result": true
}
```

`audience` selects the resource server whose permission model is to be evaluated; `permission` indicates the resource and scope being queried. This is a specific Authorization Services protocol, not an arbitrary JSON API with subject, action, and resource fields. Syntax and response modes are described in [Obtaining permissions in Keycloak 26.2.5](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-authorization-obtaining-permission.adoc).

Do not replace the subject token with the API's own `client_credentials` token if the goal is to evaluate the caller's permissions. Doing so can cause the PDP to evaluate the API's machine identity instead of the user. For complex delegation models, an explicitly designed identity-passing mechanism is needed.

If querying multiple permissions at once, do not infer that an overall permit means every resource and scope was granted. You must understand the response semantics and verify the full set of permissions required by the business operation. The example in this lesson intentionally queries a single resource and scope pair so the decision boundary is clear.

### 5.2. PEP Must Also Handle Technical Errors

The PEP should only let the operation run when it receives a valid permit result that matches the request sent and satisfies the integration contract. Timeouts, TLS errors, HTTP errors, or malformed JSON are not permit results.

Two situations must be distinguished:

- The PDP evaluated and denied: return an access-denied response per the API contract, typically `403` for an authenticated subject lacking sufficient permission.
- The PEP could not determine permission because a dependency failed: keep the operation unexecuted and return an appropriate service error, potentially `503`, so operations can identify the true cause.

Neither allows the protected effect to occur, but their operational meanings differ. Never turn a Keycloak outage into a reason to automatically grant access.

## 6. Approach Two: PDP Grants Permissions in a Token, PEP Checks on Request Receipt

Keycloak Authorization Services can issue an access token containing granted permissions, called a **Requesting Party Token — RPT**. The PEP uses these permissions to control access to resources. Issuing and enforcing permissions in an RPT is described in the [Authorization Services overview](https://www.keycloak.org/docs/26.2.5/authorization_services/#_overview_architecture).

General flow:

1. The subject or integration component, following the designed flow, requests permissions from Keycloak.
2. The PDP evaluates policies and issues an RPT containing approved permissions.
3. The client sends the RPT to the API.
4. The PEP validates the token and checks the exact resource and scope of the current request.
5. The PEP permits or blocks the operation.

An illustrative payload excerpt might look like:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-of-invoice-1042",
        "scopes": ["view"]
      }
    ]
  }
}
```

This is only an illustration of permissions; a real token still requires other claims and validation checks per configuration. Never accept a standalone JSON object forged by the caller as authorization evidence.

With this payload, the PEP can recognize the `view` permission on the corresponding resource. It must not infer `approve` permission, nor permit viewing another invoice simply because the `permissions` array is non-empty.

In this approach, the PDP is still where the decision was made to grant permissions. The PEP is applying the result carried in the token; it does not necessarily re-query the PDP on every request. This reduces network calls, but the decision may reflect policy and attribute state from the earlier evaluation time.

| Criterion | Query PDP online | Check permissions in RPT |
|---|---|---|
| Decision timing | During the request flow or from decision cache | When permissions are issued into the token, then checked at use time |
| Network dependency on call path | Usually requires calling Keycloak unless suitably cached | Can be verified locally per token architecture |
| Impact of policy changes | Evaluated on the next check; input data may still be stale | Old tokens may still carry previously granted permissions |
| PEP responsibility | Send the right question, receive and enforce the right result | Validate token, verify exact permissions for resource and action |

Do not choose an integration approach solely because it makes fewer HTTP requests. You need to balance latency requirements, availability, rate of permission changes, and how long stale permissions can remain valid.

## 7. Where to Place the PEP So It Cannot Be Bypassed?

### 7.1. PEP in the API

A PEP inside the API is usually close to business data: it knows the actual object, tenant, operation, and object state. This is advantageous for per-invoice permission checks and for ensuring no side effects occur before checking.

All equivalent entry points must be covered: REST endpoints, GraphQL resolvers, message consumers, background jobs, or internal call paths. Protecting an HTTP route does not automatically protect a consumer that can modify the same data.

### 7.2. PEP at the Gateway

A gateway can act as a PEP if it has enough information to query or check the right permissions, and every relevant request is forced to pass through it.

For coarse-grained checks, a gateway typically knows the method, path, and identity. For object-level checks, it may not know which tenant an invoice belongs to or what its current status is. In that case, the API still needs an appropriate enforcement point for the missing conditions.

If the API can be called directly via an internal address without equivalent checks, callers can bypass the gateway's PEP. The design must enforce network and identity boundaries between the gateway and the API, or perform checks in the API itself per the chosen model.

### 7.3. The UI Is Not a Data Protection Boundary

The frontend can use permission results to hide the approve button for a more consistent user experience. However, users can send HTTP requests directly without using the UI. The API or a trusted component on the processing path must still enforce permissions.

If the frontend calls the PDP and gets `true`, then sends a field `allowed=true` to the API, that field is not trustworthy evidence. The API must enforce according to a decision or token verified through the designed protocol.

## 8. Pseudocode for a PEP with Clear Boundaries

The code below illustrates the order of responsibilities, not a Keycloak SDK or execution API:

```text
handleApproveInvoice(request):
    identity = verifyAccessToken(request.token)
    if identity is invalid:
        rejectAuthentication()

    invoice = loadMinimalInvoiceMetadata(request.invoiceId)
    target = resolveTrustedAuthorizationResource(invoice)
    requiredScope = "approve"

    decision = evaluatePermission(
        subject = identity,
        resource = target,
        scope = requiredScope,
        trustedContext = buildContext(invoice, identity)
    )

    if decision is unavailable or malformed:
        recordAuthorizationDependencyError()
        stopWithoutApproving()

    if decision does not explicitly allow target and requiredScope:
        recordAuthorizationDenied()
        rejectAuthorization()

    approveInvoiceWithBusinessConsistencyChecks(invoice)
    recordBusinessOutcome()
```

The critical point is that `requiredScope` is decided by server functionality and `target` is resolved from the real object. The `evaluatePermission` function must be implemented according to the chosen integration approach: calling the PDP online or checking permissions in a verified token.

Loading metadata must be restricted to supporting the check, without accidentally leaking sensitive data to the caller before authorization. If it is necessary to avoid disclosing whether an object exists, design response codes and response timing consistently per system requirements.

After the PDP permits, data can still change before the update runs. For example, the invoice changes tenant, changes owner, or is cancelled. Consistency must be controlled at the data service: using transactions, object versions, or conditional updates. A remote decision call does not automatically form an atomic transaction with the business database.

## 9. Caching and Permission Changes: Decisions Have a Shelf Life

Caching can appear in multiple places: tokens held by the client, decision caches at the PEP, resource metadata caches, or identity attributes used during evaluation. You must know precisely which layer is in use.

Never cache results by user ID alone. Someone may be allowed to `view` invoice `1042` but not `approve` it, nor view invoices of another tenant.

A decision cache key must include all factors that actually affect the policy, such as issuer, subject, resource server, resource, scope, and relevant context. When dynamic context cannot be safely represented in a cache key or staleness cannot be controlled, reduce cache scope or re-query on demand.

Changing a policy does not mean every already-issued result disappears immediately. With an unexpired RPT or active cache, the PEP may continue seeing old permissions by design. Tokens carrying roles or attributes can also reflect values from issuance time, even if the PEP queries the PDP online.

For sensitive operations such as approving large disbursements, set clear requirements on permission and data freshness. Short TTLs, re-evaluation, or appropriate invalidation mechanisms are architectural choices that must be verified, not automatic consequences of using Keycloak.

## 10. Misconceptions That Frequently Cause Control Gaps

| Misconception | Consequence | Boundary fix |
|---|---|---|
| Creating policies in Keycloak means the endpoint is protected | API still runs without querying or checking permissions | Specify the PEP and where it blocks requests before side effects |
| A valid token means invoice approval is permitted | Resource- and scope-based authorization is bypassed | Separate authentication from operation-level decisions |
| Having any permission is enough | View permission is used to approve, or another resource's permission is reused | Match the exact resource and required scopes |
| If PDP times out, let requests pass to avoid disruption | Dependency outage becomes an authorization bypass | Execute only when a valid permit result is obtained |
| API calls PDP with its own machine identity to check user permissions | Wrong subject evaluated | Preserve the identity that the business request represents |
| Gateway already checked, so internal paths can skip checks | Callers bypass the gateway | Ensure every entry path is covered |
| Hiding UI buttons enforces permissions | Users sending raw requests can still execute actions | Enforce at a trustworthy server component |
| Evaluate simulator permits, so the entire integration is right | Correct policy but wrong mapping or PEP goes undetected | Test with real requests through business paths |

In addition, distinguish Keycloak's resource server policy enforcement mode from the presence of a PEP in the API. A centralized mode may allow when policies are missing or bypass evaluation depending on configuration; even with a strict centralized setting, it cannot force an unintegrated API to call the PDP. The [resource server settings documentation](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_resource_server_settings) describes Keycloak's modes.

## 11. Observing Both Decisions and Enforcement

To explain an access event, data should be recorded at the enforcement point:

- Request ID or trace ID, service, and environment.
- Verified issuer and subject identifier.
- Exact resource and scope checked by the PEP.
- How the decision was obtained: online, token permissions, or cache.
- Separate authorization outcome, dependency errors, and business outcome.
- Evaluation timestamp or cache age when available and operationally relevant.

Do not log access tokens, credentials, or full business payloads just to prove a permission check occurred. If logging a policy version or decision ID, only log values actually provided by the integration or managed by the deployment; do not assume Keycloak always returns such fields in every response mode.

A permit result at the PDP proves what was evaluated in that context. A log record at the PEP proves the real request was checked and allowed or blocked. Subsequent business records show whether the invoice approval actually completed.

## 12. Criteria for Evaluating a PDP/PEP Design

When reviewing an architecture diagram or integration document, verify:

1. Which component evaluates policies and which component blocks actual operations.
2. Which identity is evaluated, where it comes from, and how it was verified.
3. By what server-side rules the request is mapped to a resource and scope.
4. Which permissions must all be present, rather than just checking for any positive result.
5. What happens when mapping is missing, policies are missing, the token is invalid, the PDP denies, or dependencies lose connectivity.
6. Whether every data access path passes through an appropriate enforcement point.
7. How long tokens and caches can hold stale decisions, and to what extent the system tolerates that limit.

A design meets requirements when centralized decisions are bound to the right request, right subject, right object, and right action before any effect takes place. Separating the PDP from the PEP enables centralized policy management; actual protection still depends on the enforcement point applying that decision completely and consistently.