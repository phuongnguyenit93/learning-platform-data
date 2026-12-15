# Constraining Input Data Used in Permission Evaluation

## Objectives and Scenario to Address

Fine-grained authorization often requires more data than a single role: tenant, owner, monetary amount, resource status, organizational group, authentication level, or network context. The more inputs involved, the more strictly their provenance and semantics must be controlled.

A policy can have a completely valid expression yet still grant wrong permissions if it relies on data self-declared by the caller. Keycloak can accurately evaluate whatever values are supplied; that does not prove those values reflect the true identity or actual resource.

After this lesson, learners can:

- Distinguish caller-selected inputs from authoritative facts for decision-making.
- Constrain attributes fed into evaluation by name, type, count, size, and freshness.
- Protect authorization-relevant claims starting from User Profile, mappers, and identity sources.
- Prevent context overrides, tenant mixing, reusing facts for the wrong resource, or defaulting to permit when information is missing.
- Design verification for API flows integrated with Keycloak Authorization Services.

The content applies to security systems in general, independent of language or framework.

## 1. A Valid Expression Can Operate on Wrong Data

Suppose a user wants to approve an invoice:

```http
POST /invoices/INV-7001/approve
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "tenant_id": "tenant-a",
  "created_by": "someone-else",
  "amount_vnd": 1000,
  "approval_limit_vnd": 200000000,
  "network_zone": "trusted"
}
```

In the database, the actual invoice may belong to tenant B, have been created by the caller themselves, and have an amount of 300 million VND. If the API uses the raw body to build policy inputs, the caller has written the very "facts" that decide their own permissions.

The following expression is useless if every variable comes from an unverified request:

```text
permit = sameTenant
         AND callerIsNotCreator
         AND approvalLimit >= amount
         AND networkZone == trusted
```

Distinguish:

- **Request:** the caller wants to act on `INV-7001`.
- **Facts:** which tenant `INV-7001` belongs to, who created it, and what the amount is.
- **Permission:** under what conditions the caller is allowed to act on that invoice.

The caller can send an ID to ask to look up a resource. Knowing an ID does not prove access rights; nor does information sent alongside the ID replace stored data.

## 2. Every Attribute Needs an Authoritative Source

Before adding a condition to a policy, build a data-source table:

| Fact | Potential authoritative source by design | Source insufficient to grant permissions on its own |
|---|---|---|
| Caller identity | Verified token with trusted issuer | `user_id` in body or self-declared header |
| Roles, membership | Permission governance source or claims issued under a trusted contract | `roles` string sent by the frontend |
| Invoice tenant | Data store owning invoices | Tenant attached to request by the caller |
| Creator, amount, status | Current business record | Browser-side copy of data |
| Approval limit | Organizationally managed permission/limit source | Self-editable caller profile attribute |
| Network context | Architecturally trusted network component | `X-Network-Zone: trusted` from the Internet |
| Evaluation time | Server-side clock and time source | User-device-reported time |

"Authoritative" means having the right to determine that business value, not merely arriving over a TLS connection. An authenticated internal API can still forward forged user data verbatim.

OWASP emphasizes that authenticating the enforcement point does not make attributes copied from the request authoritative. You must define who can edit each policy and attribute, the management source, and acceptable permission-change lag. See [Authorization Policy and Data Distribution](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html).

In multi-tenant systems, data sources must also be scoped by tenant. Never take a limit from tenant A and use it to approve a tenant B invoice just because the subject is the same.

## 3. Signed Tokens Still Require a Claim Contract and Attribute Edit Controls

An authenticated token protects integrity and issuer provenance. However, that does not guarantee every claim inside the token is fit for granting permissions.

For instance, an application puts `approval_limit_vnd` from User Profile into the access token. If users are allowed to self-edit that attribute through a self-service flow, a user can raise their limit and obtain a new token carrying the inflated value. Keycloak's signature remains valid; the flaw lies in edit governance of the source data.

### 3.1. Checking Edit Permissions at the Source

For claims used in authorization, determine:

- Who can create and edit the source attribute?
- Which system is the attribute synchronized from?
- Can it be overwritten during registration, profile updates, or identity provider linking?
- Which mapper puts the value into tokens, and for which clients and audiences?
- Are there validators, value bounds, and processes for revocation or correcting errors?

Keycloak User Profile supports schemas, validation, and view/edit permissions per user or admin context. Check `Who can edit` for data affecting permissions; do not allow self-editing merely because an attribute appears on a profile screen. See [User Profile in the Keycloak Server Admin Guide](https://www.keycloak.org/docs/latest/server_admin/#_user-profile).

Attributes such as display name may suit self-service. Granted tenants, privilege levels, monetary limits, or personnel classifications generally need an authoritative source aligned with organizational responsibilities.

### 3.2. Validating Tokens Before Using Claims

Before using identity data, the API must verify the issuer, signature using configured keys and algorithms, audience, expiration, and token constraints per the application contract. Never use an ID token as an API access token just because both are JWTs.

Never follow arbitrary key URLs from an untrusted token header. Accepting `jku`, `x5u`, or `kid` must not become an arbitrary network or data-store query primitive. These requirements align with [RFC 8725 JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

Map only necessary claims into the decision model. A token carrying extra valid claims for another application does not mean the current API's policies should consume them.

## 4. Build Context Using an Allowlist, Not by Merging the Raw Request

A common flawed pattern:

```text
facts = merge(verifiedTokenClaims, databaseRecord, request.body)
decision = evaluate(facts)
```

If later merge inputs overwrite earlier ones, the caller can replace subject, tenant, roles, or resource values. Reversing the merge order still does not fully solve accepting undefined extra fields.

A clearer design pattern:

```text
identity = verifyAccessToken(request.authorization)
invoiceId = validateInvoiceIdentifier(request.route.invoiceId)
invoice = loadInvoiceFromAuthoritativeStore(invoiceId)
limits = loadApprovalLimits(identity.issuer, identity.subject, invoice.tenantId)

facts = {
    subject: {
        issuer: identity.issuer,
        id: identity.subject,
        roles: selectExpectedRoles(identity),
        approvalLimitVnd: limits.approveInvoice
    },
    action: "invoice:approve",
    resource: {
        id: invoice.id,
        tenantId: invoice.tenantId,
        createdBy: invoice.createdBy,
        amountVnd: invoice.amountVnd,
        status: invoice.status,
        version: invoice.version
    },
    environment: {
        evaluatedAt: serverClock.now()
    }
}

validateFactsAgainstContract(facts)
decision = evaluateOnlyTheseFacts(facts)
enforceDecisionForExactOperation(decision, invoice)
```

This is application pseudocode, not a Keycloak request format or library. It illustrates the principle of assembling facts from explicit sources before mapping into the deployed authorization mechanism.

The `subject`, `resource`, and `environment` namespaces are defined by the illustrative application itself. Callers must never be able to inject fields into these namespaces to alter authoritative facts.

```mermaid
flowchart LR
    R[Request: ID and permitted operation data] --> V[Validate schema and request scope]
    T[Access token] --> A[Authenticate and select required claims]
    DB[(Business data store)] --> B[Load current resource and tenant]
    P[(Governed permission source)] --> C[Load limits and memberships]
    V --> F[Minimal fact set with clear provenance]
    A --> F
    B --> F
    C --> F
    F --> E[Evaluate with policies]
    E --> API[API enforces exact operation and resource]
```

A field like `comment` may be valid business input for an approval action without needing to participate in the permission decision. Accepting data in a request does not mean that data should be forwarded to the policy evaluation system.

## 5. Establishing an Input Contract for Each Decision

A contract should specify field name, source, type, requiredness, bounds, and invalid-input handling. Example for invoicing:

| Conceptual field | Type | Source | Illustrative rule |
|---|---|---|---|
| `subject.id` | Identifier string | Verified token | Required; bound to issuer |
| `subject.approvalLimitVnd` | Non-negative integer | Limit source | Required for approve; range-checked |
| `action` | Fixed value | API | Only `invoice:approve` for this operation |
| `resource.id` | Identifier string | Validated route and loaded record | Must match the resource being updated |
| `resource.tenantId` | Identifier string | Invoice store | Required; used for tenant-scoped permission lookups |
| `resource.amountVnd` | Non-negative integer | Invoice store | Never substitute body values |
| `resource.status` | Enum | Invoice store | Only defined statuses |
| `resource.version` | Version number | Invoice store | Used to detect data changes |

This is the application's logical contract. If the integration protocol represents values as strings or arrays, the mapping layer must deliberately convert and validate them; never leave policies guessing types from arbitrary data.

### 5.1. Check Both Syntax and Semantics

Values that look similar can yield different decisions:

```text
1000000            integer
"1000000"          numeric string
"1,000,000"        locale-dependent string
true               boolean
"true"             string
["finance"]        set of values
"finance-admin"    a different string
```

Never coerce types loosely, such as treating every non-empty string as true. For membership and scopes, use element-matching checks per contract; substring searches for `admin` can match names carrying no such privilege.

Encoding and normalization rules must be defined per identifier type. Do not blindly lowercase every subject or issuer, as that can alter identity matching. The goal is a single agreed representation, not collapsing distinct identifiers into one.

### 5.2. Define Behavior for Unknown Fields, Duplicate Keys, or Multi-Valued Inputs

For application-built fact objects, pass only defined fields. For incoming requests, reject unexpected authorization-affecting fields rather than silently merging them into context.

Establish rules for duplicate JSON keys, repeated headers of the same name, and repeated query parameters. If the gateway uses the first value while the API uses the last, callers can make layers disagree.

Do not silently truncate group or role lists when limits are exceeded. Dropping a "restricted" group from input can cause a negated policy for that group to unexpectedly permit. Return a contract input error or redesign toward controlled lookups.

OWASP recommends validating allowed fields, types, value ranges, lengths, element counts, and parser limits before processing large payloads. See the [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## 6. Controlling Supplementary Data Entering Keycloak Authorization Services

Authorization Services can consume identity, resource, and context information. Supporting pushed claims is a technical capability; the trustworthiness of each claim remains governed by the system's security contract.

Current documentation provides a mechanism to pass supplementary claims via `claim_token`. The pushing claims section describes a payload of claims whose values are string arrays, while reserving the `kc.` prefix for server-controlled context and filtering that prefix from user-supplied claims. See [Pushing claims in the Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/#_service_pushing_claims).

Verify exact capabilities and behavior against your deployed version. Do not rely on a filtering safeguard from a different version to protect the current deployment; nor should you use the `kc.` prefix for custom application namespaces.

Integration principles:

- Never let callers self-declare claims like `is_admin`, `tenant_membership`, or `approved_limit` and use them as grant evidence.
- Never treat Base64 encoding or a token-shaped JSON structure as an authenticity mechanism for a data source.
- When authenticating supplementary messages or tokens, still verify issuer, audience, expiration, and authority to assert those attributes.
- Choose clear application claim names that avoid colliding with identity, resource, or internal context claims.
- Send only data actually used by policies, conforming to validated schemas and values.

If the enforcement layer gathers data from headers, query strings, or bodies to forward onward, that data retains the trust level of its original source. Internal networks and authenticated service-to-service connections do not cure false facts self-declared by a caller.

Likewise, if a Role policy uses `Fetch Roles` or a Group policy draws membership from another source, account for that source in the evaluation contract. Do not assume every input resides inside the token inspected in the browser.

## 7. Limiting Processing Resources and Shared Data

Oversized inputs can also slow down permission evaluation, inflate memory usage, and destabilize authentication/authorization systems. Limits must be placed at layers capable of enforcing them: ingress, API, parsers, fact builders, and policy-service clients.

An illustrative trial design budget might look like:

```text
Maximum 16 custom context attributes per decision type.
Maximum 32 values per set-valued attribute.
Maximum 128 characters per short identifier.
Maximum 8 KiB for serialized supplementary context.
```

These numbers only illustrate how to write a contract, not Keycloak defaults or general production recommendations. Choose them based on real data, business needs, protocol limits, and load testing. Character limits and byte limits are also distinct quantities when Unicode is involved.

Do not impose arbitrary group limits that drop valid memberships. If real users belong to very many groups, you may need to put less data in tokens and rely on a suitable permission lookup source.

Data minimization principles also protect privacy:

- Do not send the entire user profile just to check one department code.
- Do not send the entire invoice if policies only need tenant, status, and amount.
- Never pass client secrets, raw bearer tokens, or document contents into unnecessary claims.
- Do not use personal data as resource names or context keys when an internal identifier suffices.

If calling external data sources to enrich attributes, URLs, methods, and query scopes must be server-configured or server-controlled. Never let requests specify arbitrary URLs for the authorization system to fetch on the caller's behalf. Enforce timeouts, response size caps, and schema validation on returned data.

## 8. Valid Data Must Still Match the Current Operation

Facts with valid provenance can still be stale or applied in the wrong place.

Examples:

- Minh's limit in tenant A is cached and reused in tenant B.
- Permission to export one report is used to download another report.
- An invoice's amount is increased after policy evaluation.
- A permission token issued before a user is removed from a group continues to be used for a long period.

Therefore, the contract must bind data and decisions to subject, tenant, resource, action, and point in time. Caching by user ID alone is insufficient if the same user holds different permissions across tenants.

For resource mutations, check versions or use transactions to ensure state at execution matches the evaluated state. If critical data changes, re-evaluate instead of reusing an old conclusion.

For permission changes, the organization must define acceptable revocation lag and choose token lifetimes, caching, and source-checking mechanisms accordingly. No single lifetime suits every operation from reading public data to approving large payouts.

## 9. Missing or Invalid Data Must Never Become a Permit Condition

A subtle bug occurs when reading memberships fails and the system substitutes an empty array, then evaluates the policy "users not in the restricted group are permitted". The empty array makes the negated condition pass, even though membership is actually unknown.

Distinguish three states:

```text
Valid data present and condition satisfied.
Valid data present and condition not satisfied.
Insufficient valid data to decide.
```

The third state must never be equated with a business value favorable to the caller. Missing amount does not mean amount equals 0; unreadable tenant does not mean shared resource; unavailable risk score does not mean low risk.

A handling pattern:

```text
if requiredFactsAreInvalidOrUnavailable:
    stopProtectedOperation()
    recordInternalReasonWithoutSecrets()
else:
    evaluatePolicyUsingValidatedFacts()
```

This is a control at the input boundary and enforcement point. Do not assume that one policy returning DENY automatically blocks every other permission; verify the actual model's decision combination behavior.

When an attribute source times out, you can return a transient error or deny per the API contract. What matters is leaving the protected operation unexecuted and never falling back to a broad role to "keep the system running".

## 10. Scenarios to Verify

The table below lists deployment verification criteria, not live test results in this lesson.

| Scenario | Expected behavior |
|---|---|
| Caller sends a different tenant in body | Does not override resource tenant from authoritative source |
| Caller raises approval limit in request | Value is not used to grant permission |
| User attempts to self-edit limit attribute in profile | Blocked by designed source edit permissions |
| Token with valid signature but wrong audience | Rejected before claims are used by the API |
| Internal header added by caller | Never treated as identity or privilege evidence |
| Wrong field type, null, or missing required field | Never converted into a permit-enabling value |
| Context attribute exceeds count or size limits | Handled per limits, never silently truncated in a way that alters permission meaning |
| Query, header, or JSON carry conflicting values | Layers do not interpret inputs inconsistently when deciding |
| Same subject, different tenant | Facts or caches are never reused across scopes |
| Resource changes version after evaluation | Execution blocked under stale facts per consistency policy |
| Membership source fails with a negative policy | Failure does not turn into a "not in group" conclusion |
| Caller tries to override server context or send arbitrary lookup URLs | Cannot control server clock, client identity, or fetch targets |

You can use Evaluate to observe how policies react to missing or changing data, but you must also verify live API flows: whether callers can push fake data across the trust boundary, whether parsers handle inputs consistently, and whether the enforcement point blocks operations on invalid inputs.

A good input set is not the one with the most attributes. It is a small, purpose-built fact set with clear governance provenance, validated structure, and ongoing relevance to the operation at hand. Only then does Keycloak Authorization Services have a trustworthy basis for evaluating policies, and the API can enforce permissions accurately on real resources.