# Rich Authorization Requests and Structured Permissions

OAuth 2.0 commonly uses scopes to describe the access range a client requests. Scopes are suitable for relatively coarse-grained permissions such as reading a profile or viewing an order list. However, many business workflows need finer-grained permissions: accessing a specific account, performing an action on a group of resources, reading only a specific type of data, or creating a transaction within a defined limit.

**Rich Authorization Requests (RAR)** is an OAuth 2.0 extension defined in RFC 9396. RAR enables clients to describe authorization requests using structured JSON data via the authorization_details parameter. The authorization server can use this information to evaluate policy, display appropriate consent, and determine the scope of permissions granted.

Structured permissions express the client's intent more clearly than simple scopes, yet a JSON request by itself does not grant permission. The authorization server must still decide permissions based on the user, client, resource, policy, and required consent. The resource server must also check the granted permissions before executing an action.

In the OAuth 2.0 and OpenID Connect (OIDC) module, RAR adds fine-grained authorization expression for web, mobile, and service applications. This lesson focuses on the data model, request and grant flow, how APIs verify permissions, as well as mistakes that can lead to over-privileged grants.

After this lesson, learners can:

- Explain the limitations of coarse-grained scopes and the role of RAR.
- Describe the structure of authorization_details and the meaning of the type field.
- Design structured permissions by resource, action, data, and business constraints.
- Distinguish permissions requested by the client from permissions actually granted by the authorization server.
- Describe how consent screens and resource servers use structured permissions.
- Inspect tokens or introspection results to enforce permissions under a default-deny principle.
- Identify errors involving schema, audience, tenant, transaction limits, and JSON interpretation.

## 1. Why Are Simple Scopes Not Enough?

A scope is a string or set of strings representing an access range. For example:

- profile:read: read profile.
- orders:read: read orders.
- orders:write: create or update orders.
- payments:create: initiate payment.

Scopes are useful because they are easy to request, grant, and check. However, when business logic involves many resource types and conditions, the number of scopes can grow rapidly or scopes become overly broad.

Suppose a financial application needs to access a user's account data. Actual permissions may need to express:

- Only account account-4821.
- Only read balances and transactions.
- Not allowed to create transfer orders.
- Only access data within a specific time period or range.

If using only the accounts:read scope, the API still needs another way to know which account and which data types are permitted. If creating scopes for every combination such as account-4821:balance:read, account-4821:transactions:read, the number of scopes becomes difficult to manage and scale.

RAR allows describing those conditions as structured data. Instead of encoding every combination into scope names, the client sends one or more authorization details objects whose type and fields are defined by contract among the client, authorization server, and resource server.

### 1.1. Scopes and RAR Complement Each Other

| Criterion | Scope | Rich authorization details |
|---|---|---|
| Representation | String or set of strings | Array of JSON objects |
| Typical granularity | Coarse permissions at API or feature group level | Fine-grained permissions by resource, action, data, and condition |
| Example | accounts:read | Read balance and transactions of specified accounts |
| Extensibility | May proliferate many scopes when permissions have many dimensions | Can add fields according to each permission type's schema |
| Checking | Match granted scopes | Parse and enforce each field according to schema and policy |
| Role | Often a functional-level authorization condition | Expresses fine-grained context and permission boundaries |

RAR does not require eliminating scopes. A system can use scopes to limit APIs or features at a coarse level while using authorization details to specify the exact resources and permitted conditions. How they combine must be clearly defined in the system contract.

Never infer that having a coarse scope means every fine-grained permission is granted. For instance, payments:create does not automatically permit creating payments to any beneficiary, from any account, or for any amount.

## 2. Structure of authorization_details

RAR uses the authorization_details parameter in the authorization request. The parameter value is a JSON array consisting of one or more objects describing the permissions the client wishes to request.

Each object must have a string type field. The type field identifies the permission type and corresponding schema. Remaining fields depend on that type and the agreement among system components.

Illustrative example for an account management application:

~~~json
{
  "response_type": "code",
  "client_id": "mobile-banking-client",
  "redirect_uri": "https://app.example.com/oauth/callback",
  "scope": "openid",
  "state": "transaction-state",
  "code_challenge": "challenge-value",
  "code_challenge_method": "S256",
  "authorization_details": [
    {
      "type": "account_access",
      "resource_ids": ["account-4821", "account-9130"],
      "actions": ["read_balance", "read_transactions"],
      "data_types": ["balance", "transaction"],
      "constraints": {
        "transaction_period_days": 30
      }
    }
  ]
}
~~~

In this example, account_access is a type value defined by a hypothetical system. The fields resource_ids, actions, data_types, and constraints also belong to that permission type's custom schema. They do not automatically become universal standard fields simply because they appear in JSON. The authorization server and resource server must agree on the same schema, value validation rules, and meaning of each field.

### 2.1. The type Field

type is a mandatory component specifying how an authorization details object is interpreted. For example, a system might define:

- account_access: permission to access account data.
- payment_initiation: permission to initiate a type of payment.
- document_access: permission to view or download documents.
- inventory_operation: permission to perform operations on inventory.

The values above are just examples of type names a system may define. RFC 9396 defines the mechanism for carrying authorization details and structural rules; it does not define a universal business schema for all resource types. Parties must agree on types and accompanying fields.

A type must not be interpreted solely based on similar names. For example, payment_initiation at two different authorization servers may carry different semantics if they do not share the same profile. You must identify the issuer, schema documentation, version, and scope of applicability.

### 2.2. Common Fields in Permission Models

RAR allows permission types to define fields as needed. Several field names commonly appear in structured permission models:

| Field | Possible Schema-Defined Meaning |
|---|---|
| locations | Relevant locations, endpoints, or resource areas |
| actions | Requested actions, such as reading, listing, or initiating |
| datatypes | Types of data permitted to be accessed |
| identifier | Identifier of a resource or business object |
| privileges | Finer-grained permissions per the system model |

Specific field names and meanings must follow the type's schema. Do not assume every type supports every field, or that a value like read has the same meaning across all APIs.

Custom fields can describe limits such as maximum amount, currency, expiration, beneficiary, or transaction count. When using these fields, the system must explicitly define data types, units, precision, normalization rules, and comparison logic.

### 2.3. A Request Can Contain Multiple Objects

The authorization_details array can express multiple permission requests in a single authorization. For example, an application needs permission to read accounts and permission to initiate a payment:

~~~json
{
  "authorization_details": [
    {
      "type": "account_access",
      "resource_ids": ["account-4821"],
      "actions": ["read_balance", "read_transactions"],
      "data_types": ["balance", "transaction"]
    },
    {
      "type": "payment_initiation",
      "source_account": "account-4821",
      "actions": ["initiate"],
      "constraints": {
        "currency": "VND",
        "maximum_amount": 5000000,
        "beneficiary_ids": ["merchant-73"]
      }
    }
  ]
}
~~~

In this example, both types and fields are hypothetical system schemas. Account reading permission does not automatically grant payment permission. The authorization server must evaluate each part according to corresponding policies and consent.

Combining multiple permissions into one request allows the client to present overall intent in a single flow. However, the system must decide how to handle partial validity: reject the entire request, grant a subset if supported by protocol and policy, or ask the user to adjust. The client must use the final confirmed permissions and never assume every submitted object was granted.

## 3. Request and Grant Flow with RAR

RAR is used within OAuth 2.0 flows, typically alongside Authorization Code Flow and PKCE for public clients. General steps are as follows:

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant U as User
    participant API as Resource server

    C->>C: Build authorization_details
    C->>AS: Authorization request + scope + authorization_details
    AS->>AS: Authenticate client and validate schema
    AS->>AS: Evaluate policy and resources
    AS->>U: Display detailed consent request
    U-->>AS: Approve or deny
    AS-->>C: Authorization response
    C->>AS: Token request per granted authorization
    AS-->>C: Token and granted permissions per profile
    C->>API: Request with access token
    API->>API: Verify token and check fine-grained permissions
    API-->>C: Allow or deny operation
~~~

### 3.1. Client Builds the Request

The client determines the actions the application needs to perform and constructs authorization details according to the schema supported by the authorization server. Data should come from known business context, such as the account selected by the user or the transaction being prepared.

The client should not send permissions broader than actually needed. Overly broad requests make consent confusing, prone to rejection, or risky once granted. A client also must not invent arbitrary fields expecting the authorization server to understand them.

If the authorization server publishes metadata or configuration docs for supported permission types, the client must use the corresponding types and schemas. When a system uses a custom profile, version and compatibility must be managed across client, authorization server, and resource server.

### 3.2. Authorization Server Validates the Request

The authorization server must authenticate the client and validate authorization details before using them in decisions. Checks typically include:

- Valid JSON and proper array structure.
- Each element is an object with a valid type.
- Type is supported for the client, API, and current flow.
- Required fields are present with exact data types.
- Values fall within allowed bounds, such as resource counts or limits.
- Resource identifiers exist and fall within grantable scope.
- Requested actions align with client and user policies.
- No unsupported fields alter interpretation unexpectedly.

After syntax and schema checks, the authorization server applies policy: does the user have rights to the resources, is the client allowed to request this permission, is consent required, and are business conditions met?

Never treat successful JSON parsing as proof that a request is security-valid.

### 3.3. Consent Presents Understandable Permissions

If consent is required, the UI must help the user understand which resources the application will access and what actions it will take. For example, the consent screen should distinguish:

- Reading balance and transaction history of which account(s).
- Initiating payment for which beneficiary(ies).
- Which amount limits or time windows apply.
- Within what scope and duration the permission remains effective if supported by policy.

Avoid displaying a vague message like "Allow application to access account" when the actual request covers multiple accounts or payment initiation. Consent content must be generated from validated data interpreted using a controlled schema.

One risk is a consent screen displaying fewer permissions than the actual authorization details. This could cause the user to agree without understanding the impact. The authorization server must use the exact same normalized permission representation for both display and issuance, avoiding discrepancies between what is shown and what is stored.

### 3.4. Granted Permissions May Differ from Requested Permissions

The client's request is a proposal. The authorization server can deny, require consent, restrict, or grant only a subset depending on system policy and capabilities. Therefore:

- The client must not assume all submitted authorization details were approved.
- If the server returns granted authorization details, the client must use that exact result.
- The resource server must rely on granted permissions and trusted information from the token or introspection.
- If the response does not provide permission details in the profile the client/API needs, components must use an agreed mechanism to determine effective permissions; never infer them from the initial request.

In RAR deployments, authorization details may be returned in response parameters or represented in token information per profile. How granted permissions are transported and stored must be defined in the authorization server and API contract. RAR does not mandate that every access token be a JWT or use a specific claim in the exact same way across deployments.

## 4. Resource Server Enforces Structured Permissions

The authorization server decides granted permissions, while the resource server enforces access control when an API is called. The API must verify the access token and read permissions from a trusted source, such as verified claims in a JWT or introspection data for an opaque token.

Never take authorization details from the API request body or client-set headers to decide permissions. The client may send business inputs such as target account, amount, or resource ID, but the API must compare those values against the granted permissions.

### 4.1. Checking Each Dimension of Permission

Suppose the granted permission has the structure:

~~~json
{
  "type": "account_access",
  "resource_ids": ["account-4821"],
  "actions": ["read_balance"],
  "data_types": ["balance"]
}
~~~

When the client calls the balance-reading endpoint, the API must verify:

1. Access token is valid and issued for the exact API.
2. Subject in the token is identified by issuer and subject.
3. A permission with type account_access is granted to the current token or grant.
4. Requested account is account-4821 or belongs to the granted identifier set.
5. Action read_balance is permitted.
6. Data type balance falls within the granted scope.
7. Additional constraints such as tenant, account status, or current policies are still satisfied.

If the request asks for read_transactions when the permission only has read_balance, the API must reject it. If the request targets account-9130 when the permission only has account-4821, the API must also reject it.

### 4.2. Checking Business Constraints

Structured permissions can include business conditions such as limits, currency, beneficiaries, or timeframes. The API must compare values according to defined semantics:

- Monetary amounts must be compared using exact decimal types or smallest currency units, avoiding floating-point inaccuracies.
- Currency codes must be normalized per agreed conventions.
- Beneficiaries must be matched by stable identifiers, not merely display names.
- Expiration times must use a consistent timezone and time rules.
- Quantity or amount limits must be checked at execution time, not only when creating the authorization request.

For example, a token permits creating a payment of up to 5,000,000 VND for merchant-73. A payment request for 6,000,000 VND or sent to another merchant must be rejected, even if the coarse scope payments:create is present.

### 4.3. Combining with Scope and Current Policies

A policy may require both scopes and authorization details:

~~~text
allow =
    valid_access_token
    AND expected_audience
    AND required_scope
    AND matching_authorization_detail
    AND current_resource_policy
~~~

Where:

- valid_access_token: verified and unexpired token.
- expected_audience: token intended for the current API.
- required_scope: coarse-grained functionality granted.
- matching_authorization_detail: type, resource, action, and constraints match the request.
- current_resource_policy: current policies such as tenant, ownership, account status, and business rules.

This combination prevents a broad scope from bypassing fine-grained permissions. If any required condition fails, the API rejects per policy and does not return unauthorized data.

## 5. Examples of Business-Driven Permission Design

### 5.1. Account Reading Permission

A financial management app wants to read the balance and recent transactions of an account. The schema for type account_access may define:

~~~json
{
  "type": "account_access",
  "account_ids": ["acc-1008"],
  "actions": ["read_balance", "read_transactions"],
  "data_types": ["balance", "transaction"],
  "constraints": {
    "transaction_days": 30
  }
}
~~~

The resource server permits reading only account acc-1008, the two stated data types, and transactions within at most 30 days. If the client requests data from another account, more sensitive data, or a longer range, the API must verify permissions and reject anything beyond scope.

### 5.2. Payment Initiation Permission

A payment application wants to create a transaction for a specific beneficiary. Illustrative schema:

~~~json
{
  "type": "payment_initiation",
  "source_account": "acc-1008",
  "actions": ["initiate"],
  "constraints": {
    "currency": "VND",
    "maximum_amount": 5000000,
    "beneficiary_ids": ["merchant-73"]
  }
}
~~~

The payment API must check source account, action, currency, amount, and beneficiary. If the application sends extra fields not in the schema, the API must not silently ignore them if ignoring them could alter the meaning of the transaction.

Having permission to initiate a payment does not mean the transaction is automatically approved. The API still needs to apply business controls such as balance checks, account status, step-up authentication, current limits, and required approval workflows.

### 5.3. Document Access Permission

A records management application wants to read several shared documents:

~~~json
{
  "type": "document_access",
  "document_ids": ["doc-210", "doc-211"],
  "actions": ["view", "download"],
  "constraints": {
    "expires_at": "2026-12-31T23:59:59Z"
  }
}
~~~

The API allows only viewing or downloading the two specified documents before the deadline. This permission does not grant edit, delete, re-share, or parent folder access. If document policies change or sharing is revoked, the API must verify current state as required by the system.

The examples above use illustrative schemas defined by hypothetical applications. In actual deployments, you must use types and schemas supported by both the authorization server and resource server.

## 6. Protecting Schemas and Permission Data

Authorization details are inputs that can directly affect access rights. Treat them as security-critical data, not ordinary JSON.

### 6.1. Strict Schema Validation

For each type, define:

- Required and optional field lists.
- Exact data types: string, array, number, object, or boolean.
- Permitted enum values.
- Limits on array size, string length, and object count.
- Rules for handling unrecognized fields.
- Units, precision, and data normalization rules.
- Inter-field dependencies.

Do not perform arbitrary implicit type coercion. For example, if maximum_amount requires an integer in VND, do not accept the string "5000000" and silently convert it unless the schema explicitly specifies so. Never default to broad permissions when a required field is missing.

### 6.2. Validating Resource Identifiers

A syntactically valid resource_id does not necessarily belong to the current user or tenant. The authorization server and resource server must verify ownership, management scope, and status of the resource against an authoritative data source.

Do not trust URLs or locations merely because they appear inside authorization details. If a type allows locations, the system must verify they belong to governed endpoints/resources, avoiding SSRF or contacting unintended hosts when backend components use that URL for downstream calls.

### 6.3. Do Not Expand Permissions on Unrecognized Data

If a type is unsupported, a required field is missing, a value has the wrong type, or the schema version is incompatible, the safe behavior is to reject the request or deny the corresponding permission per published policy.

Do not interpret unknown fields as default permissions. Do not ignore misunderstood constraints and still grant broader access. If backward compatibility is required, explicitly define schema versions and handling behavior before deployment.

### 6.4. Protecting Data in Tokens and Logs

Authorization details may contain account identifiers, documents, transactions, or sensitive data. Therefore:

- Include only necessary information in tokens.
- Choose token lifetimes appropriate to the sensitivity of the permissions.
- Never log full tokens or sensitive authorization details.
- Mask identifiers and business data in telemetry when full values are unnecessary.
- Restrict access to logs and introspection data.
- Avoid exposing authorization details in URLs, browser history, or analytics systems.

If the access token is a JWT, the payload is typically readable even when validly signed. Signatures protect integrity; they do not encrypt content. If data must be hidden, use appropriate token design and transport channels, or keep permission details server-side and use reference/opaque tokens per architecture.

## 7. Permission Lifecycle and Consent Updates

Structured permissions are not always valid forever. Accounts may be closed, users may revoke consent, beneficiaries may be disabled, or limits may change.

The authorization server can store grants and issue tokens containing or referencing granted permissions. The resource server must understand how to check current permission status in the architecture:

- For locally verified JWTs, permission claims reflect the state at token issuance time. If permissions change rapidly, short-lived tokens or additional status checks are needed.
- For opaque tokens, introspection can provide active status and permission details per the authorization server contract.
- When a refresh token is used, the authorization server can enforce current policy, require re-consent, or restrict permissions in the new token.
- When a user revokes consent, the system must revoke associated grants/tokens via the implemented mechanism and ensure APIs stop accepting revoked permissions beyond an acceptable latency window.

Do not assume changes to authorization details automatically propagate into already-issued access tokens. Explicitly design revocation, lifetimes, introspection caching, and permission status checks at the resource server.

## 8. Common Mistakes

### Treating authorization_details Request as Granted Permissions

**Mistake:** The client sends authorization_details and the API trusts that every field in the request was approved by the user.

**Risk:** The client can self-request broader permissions or alter the request body to access out-of-scope resources.

**Fix:** The authorization server evaluates and decides permissions. The API uses only granted permissions verified from the token or introspection, never the original request.

### Using Coarse Scopes Instead of Fine-Grained Permission Checks

**Mistake:** Having only scope accounts:read causes the API to return balances of all accounts.

**Risk:** Access exceeds the accounts, data, or actions the user consented to.

**Fix:** Combine scopes with authorization details across resource, action, data type, and constraints. Verify on every request.

### Failing to Validate Type and Schema

**Mistake:** The API accepts any type or ignores unrecognized fields.

**Risk:** Components interpret the same JSON differently, resulting in inconsistent permission enforcement.

**Fix:** Maintain versioned schemas per type; reject unsupported types, mistyped fields, and out-of-bounds values.

### Matching Identifiers with Approximate Strings

**Mistake:** The API checks resource_id using substring search or display-name matching.

**Risk:** A resource with a similar identifier or name can be accessed by mistake.

**Fix:** Use normalized identifiers and exact matching within namespace/tenant. Verify resources against an authoritative data source.

### Ignoring Transaction Limits

**Mistake:** Payment permission specifies a maximum amount, yet the API checks only scope payments:create.

**Risk:** Callers can create transactions exceeding the cap or sent to another beneficiary.

**Fix:** Check amount, currency, source account, beneficiary, and current limits server-side.

### Consent Screen Displays Different Permissions Than Actual

**Mistake:** The UI displays only "read account" while requested permissions include both transactions and payments.

**Risk:** Users do not understand the scope of what they are approving.

**Fix:** Generate consent content from normalized authorization details, clearly displaying resources, actions, and limits.

### Using Stale Permissions After Revocation

**Mistake:** The API continues trusting claims in a long-lived JWT after consent or membership has been revoked.

**Risk:** Revoked permissions remain effective until token expiration.

**Fix:** Choose appropriate token lifetimes, support revocation/introspection, or check current permission state for sensitive operations.

### Leaking Permission Data Through Logs

**Mistake:** Logging entire authorization requests, token responses, or access tokens in debug logs.

**Risk:** Exposes resource identifiers, transactions, personal data, and bearer credentials.

**Fix:** Mask sensitive data, log only transaction IDs and necessary decision outcomes; never log tokens.

## 9. RAR Deployment Checklist

Before bringing RAR to production, the development team should align on:

| Area | Questions to Confirm |
|---|---|
| Type registry | Which type values are supported? Who owns schema and version management? |
| Schema | Are required fields, data types, enums, and constraints defined for every type? |
| Client | Does the client request only permissions needed for the current task? |
| Authorization server | Does the server authenticate the client and validate schema, resources, and policy before granting? |
| Consent | Do users clearly see the exact resources, actions, and limits? |
| Granted details | Do clients/APIs know how to determine the final granted permissions? |
| Token | Are permissions carried in JWT, opaque tokens, introspection, or server-side grant storage? |
| Resource server | Does the API verify the token and match every permission dimension on every request? |
| Tenant/resource | Are resource identifiers verified against tenant and current state? |
| Revocation | Within what timeframe are revoked consent or permissions reflected at the API? |
| Logging | Are tokens and sensitive authorization details excluded from logs? |

Tests should include:

1. Malformed JSON, missing type, or unsupported type.
2. Missing required fields, wrong data types, or out-of-bounds values.
3. Client requesting resources belonging to another user or tenant.
4. Client requesting actions disallowed by the schema.
5. Granted permissions narrower than what the client requested.
6. API request using a resource different from granted authorization details.
7. Request exceeding permitted amount, currency, timeframe, or beneficiary.
8. Token with wrong audience, expired, or revoked.
9. Consent revoked while an old access token is still unexpired.
10. Unknown fields or incompatible schema versions do not expand permissions.

## 10. Real-World Scenario

A financial management app lets users view balances and initiate payments to saved suppliers. Initially, the app only requested scopes accounts:read and payments:create. The API relied on those two scopes to permit reading accounts and initiating payments.

That approach did not express which account could be read or which beneficiary could be paid. A bug in the UI or API could allow a client to target another account while the coarse scope remained valid.

The team implemented RAR with two clearly defined types: account_access and payment_initiation. For read access, authorization details list the accounts and data types. For payment access, details specify source account, action, currency, cap, and allowed beneficiary set.

The authorization server verifies the user has rights to the account, the client is allowed to request that permission type, and constraints are valid. The consent screen presents data-reading permissions separately from payment-creation permissions. The server grants only the permissions approved by policy and the user.

When the API receives a payment request, it verifies the access token, audience, scope, and granted authorization details. The API compares actual source account, beneficiary, currency, and amount against the permission. A request exceeding the limit or using an unlisted beneficiary is rejected, even though the client still holds the payments:create scope.

Later, the user revokes payment permission while keeping balance-reading permission. The system updates the grant and applies appropriate revocation or status checks so the API stops accepting payment permissions. Read permission remains active under the new grant. This allows business permissions to be managed independently and clearly reflects what the user agreed to.

## 11. Self-Check

**Scenario 1:** The client sends authorization_details requesting to read two accounts. Does that mean the client has been granted permission to read both accounts?

No. That is only a request. The authorization server must authenticate the client, verify resources and policy, handle consent if needed, and decide what permissions are granted.

**Scenario 2:** The API receives an access token with scope accounts:read. Can the API return balances of all accounts?

No. The scope may only identify coarse functionality. The API must also check granted authorization details and the subject's rights on the specific account.

**Scenario 3:** An authorization detail has a valid type, but the maximum_amount field is a string instead of the number required by the schema. Should it be converted automatically and granted?

No, unless the schema explicitly specifies that conversion. Mistyped data must be rejected or handled per defined compatibility policy; never interpret it in a way that could broaden permissions.

**Scenario 4:** The authorization server grants only balance-reading permission, even though the client requested both balance reading and transaction reading. Can the client still call the transaction-reading endpoint because the original request included it?

No. The client must use the final granted permissions. The resource server allows only reading balances and rejects reading transactions.

**Scenario 5:** The user revokes payment permission, yet an old JWT still contains authorization details allowing payments. Should the API keep accepting that token until expiration?

This depends on the revocation architecture and acceptable latency, but for sensitive operations requiring timely revocation enforcement, the API must check current state or use appropriate revocation/introspection mechanisms. Do not assume old JWTs update automatically when a grant changes.

## 12. Key Principles to Remember

- RAR enables OAuth clients to describe fine-grained permission requests using the authorization_details JSON array.
- type identifies the schema and semantics of each permission type; remaining fields must be explicitly defined across components.
- Authorization details sent by the client are a request, not granted permissions.
- The authorization server validates client, schema, resources, policy, and consent before granting permissions.
- The resource server verifies the token and matches granted permissions against the actual request's resource, action, and constraints.
- Scopes and RAR can complement each other: scopes restrict coarse-grained functionality, authorization details describe fine-grained permissions.
- When data is missing, mistyped, incompatible, or permissions have been revoked, apply a safe deny policy.
