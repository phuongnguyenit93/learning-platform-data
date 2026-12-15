# Preventing Requesters from Self-Assigning Privileged Claims

## 1. The Problem: A Signed Token Can Still Carry Wrong Privileges

A JSON Web Token (JWT) typically carries assertions (*claims*) created by an *issuer*. A digital signature enables the recipient to detect post-signing tampering and verify the token was created with the corresponding key. However, a signature **does not prove that claim contents are valid from a business standpoint**.

Suppose a client sends a token-issuance request with the payload:

```json
{
  "username": "user_42",
  "role": "admin",
  "permissions": ["orders:read", "orders:delete"],
  "tenant_id": "tenant_99"
}
```

If the token issuance service copies request fields verbatim into the payload and signs it, the resulting token carries a valid signature while containing privileges declared by the requester itself. An attacker does not need to break the signing algorithm; they only need to get the issuer to sign an assertion the issuer has no authority to attest to.

This is a **trust boundary** failure during token issuance. The requester may suggest an access scope or select a context, but must never decide the roles, permissions, verification status, or privileges that the issuer embeds into the token.

Key principle:

> **The client may send a request; the issuer must independently determine which claims are permitted to be issued.**

## 2. Which Claims Need Protection?

Not all claims carry the same risk. Identify claims capable of altering identity, data scope, or authorization decisions:

| Category | Examples | Risk If Client Self-Assigns |
| --- | --- | --- |
| Roles and privileges | role, roles, is_admin, is_superuser | Self-elevation to administrative privileges |
| Operation permissions | permissions, scope, entitlements | Calling functions or actions beyond granted permissions |
| Data scope | tenant_id, organization_id, account_id | Cross-tenant / cross-organization / cross-account access |
| Trust state | email_verified, phone_verified, mfa, acr, amr | Bypassing verification steps or required authentication assurance levels |
| Identity and source | sub, iss, aud, client_id | Spoofing subject, issuer, or target audience |
| Delegation and representation | act, may_act, delegated_by, or profile-equivalent claims | Spoofing representation relationships or authority to act on another's behalf |

Exact claim names and semantics depend on the protocol/token profile. Not every name in the table is an RFC 7519 registered claim. What they share is that consumers may use them for security decisions, so issuing sources and value-generation rules must be strictly controlled.

A display claim such as display_name is generally less sensitive, yet still should not be used as an identifier or proof of privilege. Any custom claim becomes a privileged claim the moment an API uses it in an access decision.

## 3. Trust Boundaries Across Request, Issuer, and Resource Server

### 3.1. The Requester Only Provides Input Data

Values coming from request bodies, query parameters, headers, cookies, forms, client metadata, or user-editable profiles must all be treated as requester-controlled input until independently verified.

Examples:

- role=admin in a registration request does not prove the user is an admin.
- email_verified=true sent by the client does not prove the email was verified.
- tenant_id=tenant_99 in a header does not prove the user belongs to that tenant.
- scope=orders:delete in a token request does not prove delete permission was granted.

### 3.2. The Issuer Decides Which Claims Are Issued

The issuer must authenticate the subject, check grant/consent and issuance policy, query authoritative data, and then construct the Claims Set itself. The issuer is accountable for the assertions it signs.

### 3.3. The Resource Server Verifies the Token and Enforces Policy

The API receiving the token trusts claims only after verifying cryptographic protection, issuer, audience, timestamps, token type, and profile. Afterward, the API must still check permissions on the specific action and resource.

```text
Requester
    |
    | Sends credentials + permission/context request
    v
Authorization Server / Token Issuer
    |
    +--> Authenticate subject and client
    +--> Check grant, consent, membership, policy
    +--> Independently select claims from authoritative sources
    +--> Sign token with controlled key
    |
    v
JWT with issuer-determined claims
    |
    v
Resource Server
    |
    +--> Verify signature, iss, aud, exp, token type
    +--> Validate claims and resource-level policies
    |
    v
Allow or deny
```

Never shift the issuer's privilege-determination responsibility onto the client. Nor should successful signing by the issuer be treated as a reason for the resource server to skip audience, token type, or resource-level checks.

## 4. Common Bug: Copying Request Fields into the Claims Set

### 4.1. Mass Assignment During Token Issuance

A dangerous design flaw is using the entire request body as the source for constructing the payload:

```json
{
  "sub": "user_42",
  "role": "admin",
  "is_admin": true,
  "scope": "orders:read orders:delete",
  "tenant_id": "tenant_99"
}
```

If the issuer automatically copies all attributes into the token, a client can supply fields outside the official UI or exploit attributes omitted from an allowlist. This is a form of **mass assignment**: bulk-binding user input into an object containing sensitive properties.

Do not construct a Claims Set via direct merging:

```text
claims = trusted_claims + request_body
```

or:

```text
claims.update(client_supplied_claims)
```

because request fields can overwrite sub, role, scope, tenant_id, or other claims. The safe approach is to construct a fresh claims object from an allowlisted set of fields, sourcing each value from an appropriate authority and never passing the raw request into the payload.

### 4.2. Blocking Only a Few Sensitive Names Is Insufficient

A denylist such as "reject role and is_admin" can miss roles, permissions, privilege_level, access_level, or custom claims trusted by an API.

Prefer a **per-token-type allowlist**:

- Define upfront which claims are permitted to appear.
- For each claim, specify the value source and data type.
- Separate which claims the client may request from those only the issuer may generate.
- Reject or ignore unsupported fields according to published policy.
- Never allow arbitrary claim names from a request to become part of a token.

The allowlist must cover custom and namespaced claims accepted by the system. Never rely on whether a claim name looks unfamiliar to determine trustworthiness.

## 5. Requested Scope Is Not Granted Scope

### 5.1. A Scope Request Is Only a Proposal

In OAuth 2.0, a client may request a set of scopes when asking for an access token. The requested scope expresses the **client's desire**, not proof that the client is entitled to receive all of those scopes.

For example, the client requests:

```text
scope=orders:read orders:create orders:delete
```

The authorization server must evaluate client, subject, grant type, resource/audience, consent, and policy. The outcome may be:

```text
granted_scope = orders:read orders:create
```

The token must contain only actually granted scopes. Never copy the client-requested scope string verbatim into the access token's scope claim.

### 5.2. Determining the Granted Scope Set

A general model:

```text
requested_scopes
       |
       v
Verify client and grant type
       |
       v
Determine subject permissions and consent
       |
       v
Apply policy per resource/audience
       |
       v
granted_scopes = subset allowed under all conditions
       |
       v
Issue access token with granted_scopes
```

The granted permission set must be bounded by the issuer's policy. If the client requests disallowed scopes, the authorization server handles it per protocol and policy: rejecting the request or issuing an allowed subset when permitted by the profile. There is no rule that every requested scope must be granted.

### 5.3. Resource Server Still Validates Scope

The resource server must verify the token was issued for that resource and that the scope covers the requested action. Having scope=orders:read does not mean permission to read every order; access to an individual order still depends on tenant, owner, state, and policy.

## 6. Never Trust Client-Selected Tenant or Organization

A client may need to pick a working tenant. Sending tenant_id can be valid as **a context-selection request**, yet the issuer must verify the user is entitled to use that tenant before embedding it in the token.

Example request:

```json
{
  "requested_tenant": "tenant_17"
}
```

The issuer must verify:

1. The subject is authenticated and identified from a trusted session/grant.
2. tenant_17 exists and falls within the scope managed by the issuer.
3. The subject is currently a member or authorized to access that tenant.
4. The client/audience is permitted to use this tenant context.
5. Additional conditions such as tenant status, account status, or organizational policies.

Only after these checks pass can the issuer emit the claim:

```json
{
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "tenant_id": "tenant_17",
  "scope": "orders:read"
}
```

The API must still match the token's tenant against the resource's tenant. Never trust a tenant_id sent back by the client in a URL or header to override verified context. If the API supports tenant switching, it must be a controlled operation and may require issuing a new token/context.

## 7. Separating User Profiles from Authorization Attributes

Many systems allow users to edit display names, avatars, descriptions, languages, or certain metadata. These fields may be useful for the UI, but should never automatically become a source of privileges.

For example, a profile contains:

```json
{
  "display_name": "An",
  "department": "Finance",
  "job_title": "Administrator",
  "custom_metadata": {
    "role": "admin"
  }
}
```

If a user edits job_title or custom_metadata.role themselves, the API must not infer administrative privileges. Authorization attributes must come from a separate authoritative source, such as a role management system, organizational membership store, or policy service.

Key principles:

- Separate user-declared data from organization-managed data.
- Do not automatically map arbitrary custom metadata into JWT claims.
- Do not use display names, emails, or job titles as proof of privilege.
- Verification claims like email_verified must be issued only by an authoritative verification process.
- If a profile attribute is used for authorization, it must have governance, an authoritative source, change history, and edit-permission controls.

## 8. Building Claims from Authoritative Sources

The issuer should assemble the Claims Set step by step rather than accepting a ready-made payload from the requester:

### Step 1 — Authenticate Client and Subject

Identify which client is requesting the token, which grant is used, and which subject has been authenticated. Never accept an arbitrary client-supplied sub as a verified identity.

In machine-to-machine flows, the subject may be a client or workload. In user-involved flows, the subject must be tied to user authentication results and authorization rules. Never assume sub is always human.

### Step 2 — Determine Resource and Audience

Tokens must be issued for intended resource servers. Audience comes from registered resources or trusted authorization server rules; never allow a client to supply an arbitrary aud string and have the issuer sign it unchecked.

### Step 3 — Evaluate Requested Permissions

Compare requested scopes against client, subject, grant, consent, and policy permissions. The result is the actually granted permission set. If there is no basis to grant a permission, it does not appear in the token.

### Step 4 — Retrieve Attributes from Authoritative Sources

Examples:

| Intended Claim | Appropriate Value Source |
| --- | --- |
| sub | Authenticated/identified identity within issuer |
| iss | Issuer configuration |
| aud | Identified and permitted resource |
| exp, iat | Issuer lifetime policy and clock |
| scope | Outcome of permission/grant/consent evaluation |
| roles | Authoritative role management system |
| tenant_id | Result of membership and tenant-context verification |
| email_verified | Result from email verification process |
| acr, amr | Authentication result per protocol and actual assurance level |

### Step 5 — Construct Claims Set via Allowlist

Include only claims defined for the token profile. Validate types, value domains, sizes, and cross-claim relationships. Never put unknown fields or client-sent privileged fields into the payload.

### Step 6 — Sign with an Issuer-Controlled Key

Sign the token using a securely managed private key. Signing keys should reside solely within the control boundary of the issuer or an authorized signing service. Never let clients supply keys, arbitrary algorithms, or untrusted key-selection parameters.

## 9. Example of a Safe Issuance Flow

An authenticated client sends a token request:

```json
{
  "requested_scope": "orders:read orders:delete",
  "requested_tenant": "tenant_17"
}
```

The issuer executes:

1. Verify the client and current grant.
2. Obtain the subject from the verified authentication context.
3. Verify the subject holds valid membership in tenant_17.
4. Check whether client and subject may receive orders:read.
5. Check whether orders:delete is granted for this grant/resource.
6. Select granted scopes, e.g., only orders:read.
7. Build the Claims Set from trusted data.

Illustrative result:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "iat": 1893456000,
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read"
}
```

The client cannot force the issuer to include orders:delete simply by requesting it. If membership is revoked or permissions change, the issuer must apply appropriate refresh/revocation policies; already-signed claims do not update automatically with source data.

## 10. Token Exchange and Claims from Another Token

In multi-service architectures, one service may receive a token and request exchanging it for another token with a new audience or purpose. Never blindly copy claims from the input token into the new token.

For token exchange or delegation:

- Verify the input token against accepted issuer, audience, signature, timestamps, token type, and profile.
- Determine whether the party requesting the exchange is authorized to perform that action.
- Constrain the new token's audience and scope according to granted permissions and delegation policy.
- Keep subject and actor identities distinct when supported by the protocol/profile; do not confuse the user with the service acting on their behalf.
- Forward only claims that are necessary and authorized to be issued for the target token.
- Do not retain privileged claims from the input token if the new token has a different purpose or audience.

RFC 8693 defines OAuth 2.0 Token Exchange. Actor/subject and delegation relationships must follow the specification, not ad-hoc designs that arbitrarily copy role, scope, or tenant_id.

## 11. Checks at the Resource Server

The issuer decides which claims are issued, yet the resource server must still verify independently:

1. Accept only configured algorithms and token types; never trust algorithm choices proposed by the header.
2. Select keys from a trusted source tied to the configured issuer; never fetch keys from arbitrary URLs specified inside the token.
3. Verify the signature or corresponding protection mechanism before using claims.
4. Validate iss, aud, expiration, token type, and profile constraints.
5. Validate types and semantics of privileged claims.
6. Enforce authorization on the specific endpoint and resource.

Never treat a merely Base64URL-decoded payload as verified data. Never accept an ID token or a token meant for another API as an access token simply because the signature looks valid. RFC 8725 recommends binding issuer/audience, validating algorithms, and distinguishing JWT types to prevent token confusion.

## 12. Defense Layers During Claim Issuance

| Layer | Control | Goal |
| --- | --- | --- |
| Input | Request schema/allowlist, reject unsupported privileged fields | Prevent clients from directly controlling the Claims Set |
| Identity | Authenticate client and subject from trusted sources | Prevent spoofing sub or client |
| Authorization | Evaluate grant, consent, role, membership, and policy | Issue only justified permissions |
| Token creation | Profile-based claims allowlist, no mass assignment | Keep arbitrary data out of payload |
| Signing | Key, algorithm, and signing-permission management | Protect issuing authority |
| Token consumption | Verify issuer, audience, token type, timestamps, and signature | Reject tokens from wrong sources or purposes |
| Authorization | Check resource permissions and current state when needed | Prevent out-of-scope access |
| Monitoring | Audit issuance decisions and entitlement changes | Detect anomalous privilege grants |

### 12.1. Policy for Extra Client-Sent Fields

Two common approaches exist:

- **Reject unknown/reserved fields:** deny the request if the client sends role, is_admin, permissions, or fields unsupported by the token-issuance API. This makes errors easy to detect.
- **Ignore non-supported fields:** drop unsupported fields while ensuring they are never merged into the token and do not influence decisions. Consider whether silent ignoring masks client bugs.

For token-issuance APIs, explicitly rejecting client-supplied privileged fields helps detect anomalous behavior early. Whichever policy is chosen, the issuer must never place those fields into the Claims Set without independently verifying the source and issuing authority.

### 12.2. Do Not Let Users Edit Authorization Metadata

If the system supports custom attributes, separate:

- User-editable attributes: display name, language, UI preferences.
- Admin-managed attributes: department, employee status, org classification.
- Authorization attributes: roles, permissions, entitlements, memberships.

These groups have different edit permissions and sources of truth. Only authorized administrative workflows may modify attributes that affect authorization.

## 13. Testing Against Self-Assigned Privileged Claims

Include specific test cases on both issuer and resource server:

| Case | Expected Outcome |
| --- | --- |
| Client sends role=admin in token request | Reject unsupported field or ignore; do not put in token |
| Client sends is_admin=true | Does not alter granted permissions |
| Client requests out-of-privilege scope | Reject or grant only allowed subset per profile |
| Client sends tenant_id the subject does not belong to | Reject tenant-selection request |
| Client sends another user's sub | Issuer does not use that value as the authenticated subject |
| User edits custom metadata to role=admin | Does not alter authoritative entitlements/roles |
| Input token contains privileged claim from untrusted issuer | Reject input token or ignore/reject claim |
| Cryptographically valid token with wrong audience | Resource server rejects |
| Token has privileged claim with wrong type or profile | Reject per schema/profile |
| Token has valid scope but accesses another tenant's resource | Deny per resource authorization |
| Client sends unusual fields attempting to overwrite issuer claims | No fields are overwritten in Claims Set |

Tests should verify the actual issued token payload, not just the HTTP response status. A success response alone does not prove the token contains no unexpected privileged claims.

## 14. Auditing and Incident Response for Mis-Issued Claims

The issuer should log token issuance events at a level sufficient for investigation:

- Involved client, subject, and issuer.
- Audience/resource and grant type.
- Actually granted scopes/entitlements.
- Policy decision and active configuration version.
- Correlation ID, timestamp, and token identifier such as jti if used.

Never log complete tokens or signing secrets. When discovering that the issuer signed incorrect privileged claims:

1. Stop further mis-issued tokens by fixing claim-generation rules or disabling the issuance flow.
2. Scope affected tokens, issuers, audiences, clients, subjects, and time window.
3. Revoke tokens/sessions or disable privileges using supported mechanisms; wait for exp only if risk permits.
4. Inspect audit logs to identify which requests were accepted based on the wrong claims.
5. Remediate source entitlement data and re-test trust boundaries.
6. Evaluate key rotation if signing keys were exposed or misused; a claim-generation logic bug does not automatically imply key compromise.

## 15. Self-Check Scenario

A regular user logs in successfully. The client sends an access token request:

```json
{
  "requested_scope": "orders:read",
  "role": "admin",
  "is_admin": true,
  "tenant_id": "tenant_99"
}
```

The identity system shows the user is only an order-reading employee of tenant_17, does not belong to tenant_99, and has no administrative privileges.

**Question 1:** Can the issuer sign the client-sent fields verbatim because the request was authenticated?

**Answer:** No. Request authentication only confirms who sent the request; it does not prove privileged assertions in the body are true. The issuer must obtain subject, roles, and membership from authoritative sources.

**Question 2:** What should the Claims Set contain?

**Answer:** The issuer may emit the authenticated user's sub, the valid API's aud, tenant_id=tenant_17 after verifying membership, and scope orders:read if permitted by grant/policy. Client-sent role=admin, is_admin=true, and tenant_99 must not be accepted as verified permissions or context.

**Question 3:** If the new token is properly signed with the issuer's key, can the resource server trust is_admin=true?

**Answer:** Only if the issuer has a contract and authoritative workflow to issue that claim, and the resource server has verified the right issuer, audience, and token profile. A signature alone does not prove the issuer built the claim from the right source; ensuring that is the responsibility of the issuance process.

## 16. Takeaways

Never let requesters self-assign privileged claims. Clients may request scopes or select a tenant, but the issuer must verify permissions and independently construct claim values from authoritative identity, grant, consent, membership, and policy sources. Use a per-profile allowlist, avoid mass assignment, separate user metadata from authorization attributes, and restrict claims forwarded across tokens.

The resource server must verify issuer, audience, token type, signature, and expiration before using claims, and still enforce resource-specific permissions afterward. **A properly signed token is trustworthy only when the issuance process is trustworthy as well.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and JWT Claims Set.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying algorithms, issuer, audience, and distinguishing token types.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization requests, scope, and authorization server authority.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and subject/actor context.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile in OAuth 2.0.
