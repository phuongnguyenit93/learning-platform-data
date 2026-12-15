# Scope and Consent

## 1. What Is Scope in OAuth?

In OAuth 2.0, a **scope** is a string identifier for an access permission that a client requests the authorization server (AS) to grant to an access token. Scopes describe what types of operations the client wants to perform on protected resources, such as reading a profile, viewing orders, or generating reports.

For example, an order management application needs:

- `orders.read` to read orders.
- `orders.write` to create or update orders.
- `customers.read` to view customer information.

The client sends the needed scopes in the authorization request. The AS checks policies, user permissions, client configuration, and requests consent if needed. The issued token may carry all or a subset of the requested scopes. The resource server (RS/API) must check the token's actual scopes before executing operations.

Scope is neither a user role nor an automatically enforced permission by itself. It is part of the OAuth authorization model that both the AS and RS must interpret according to an agreed contract.

| Component | Role Related to Scope |
| --- | --- |
| **Resource owner** | User or entity with authority to allow a client to access resources. |
| **Client** | Requests scopes to perform necessary functionality. |
| **Authorization server (AS)** | Validates client, user, policies, and decides which scopes are granted. |
| **Resource server (RS)** | Validates access token and scopes before permitting API operations. |
| **Consent UI** | Explains to the user what types of permissions the client is requesting, when consent applies. |

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, scope and consent are critical parts of the trust boundary: a user may permit a client to request permissions, yet the application must still enforce permissions by resource, tenant, policy, and current status.

## 2. Scope Is Not Synonymous with Role or Identity Claim

These three concepts are related but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| **Scope** | What kind of API access is the client permitted to request under an authorization grant/token? | `invoices.read`, `payments.create`. |
| **Role** | Which responsibility or functional group does the principal belong to in the system? | `billing-admin`, `support-agent`. |
| **Identity claim** | Who is the user or what attributes do they have? | `sub`, `email`, `department`. |

A user holding role `billing-admin` does not mean every client automatically receives scope `payments.write`. The AS must evaluate the client, resource, user, and policies. Likewise, a token containing scope `invoices.read` does not prove the user is permitted to read every invoice in every tenant. The RS must still verify permissions on the specific object.

Scope is also not a complete permission engine. An API typically needs a combination of:

- Token scope: types of operations granted to the client.
- Principal/user: the user or service behind the request.
- Tenant/resource ownership: which organization or subject owns the resource.
- Business policy: state, limits, separation of duties, and additional conditions.

Example: a token with `orders.read` permits calling the read-order function, but the RS must still determine whether the order belongs to a tenant the principal is allowed to access.

## 3. Scope Syntax and Semantics

In OAuth 2.0, the `scope` parameter is a space-separated list of scope values. Scope values are strings defined by the authorization server and resource server; OAuth core does not prescribe a universal scope catalog across all APIs.

Example:

~~~http
scope=orders.read%20customers.read
~~~

Key principles:

- Scope values are case-sensitive per OAuth rules.
- Each scope value is a separate unit; spaces separate values.
- The exact meaning and permissions of each scope are published and enforced by the AS/RS.
- Never assume hierarchy or inheritance among scopes unless explicitly defined by the system.
- Never interpret `admin`, `read`, or `write` with universal assumptions; semantics must belong to the API contract.

For example, `orders.read` and `orders.write` may be two independent scopes. Having `orders.write` does not necessarily imply having `orders.read`, unless the system's policy explicitly states so.

### 3.1. Intentional Scope Naming

An understandable naming convention typically expresses resource and action:

| Scope | Intended Meaning |
| --- | --- |
| `profile.read` | Read a defined set of profile information. |
| `orders.read` | Read orders within permitted bounds. |
| `orders.create` | Create orders. |
| `orders.cancel` | Cancel orders per business policy. |
| `reports.export` | Export reports, which may contain sensitive data. |
| `users.manage` | Manage users, requiring strict controls. |

Scope names should be stable, specific, documented, and non-misleading. Avoid overly broad scopes like `all` or `full_access` when the client only needs a few operations. If semantics must change, manage versions or define explicit compatibility; never silently alter permissions that existing clients rely on.

### 3.2. Scopes Do Not Carry Inherent Meaning Across APIs

Two systems may both use the name `profile.read` while defining different datasets. Do not forward tokens or scopes between two resource servers unless audience and contracts allow it.

A scope must be interpreted within the context of its issuer, client, resource/audience, and corresponding policy. The RS must never accept a scope merely because its string looks familiar.

## 4. Scope in the Authorization Request

In the Authorization Code Flow, the client sends an authorization request to the AS. Illustrative example:

~~~http
GET /authorize?
  response_type=code&
  client_id=web-portal&
  redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback&
  scope=orders.read%20profile&
  state=random-state-value&
  code_challenge=BASE64URL_CHALLENGE&
  code_challenge_method=S256
~~~

Key components:

- `client_id` identifies the registered client.
- `redirect_uri` must match the registered URI per AS rules.
- `scope` lists permissions the client needs.
- `state` helps the client correlate the response and protects the flow against CSRF.
- `code_challenge` and `code_challenge_method` support PKCE, binding the authorization code to the client holding the code verifier.

This example only illustrates structure. Clients must use an appropriate OAuth/OIDC library and generate standard-compliant random values; never use static strings for state or PKCE.

The AS may:

1. Verify the client and redirect URI.
2. Check whether the client is registered to request those scopes.
3. Authenticate the user if no session exists.
4. Apply policies by user, tenant, resource, and risk.
5. Determine whether to display consent.
6. Issue an authorization code with the decided grant and scopes.

A client sending a scope is only a **request**. A client cannot grant itself permissions by adding an arbitrary scope to the URL.

## 5. Granted Scopes Can Differ from Requested Scopes

The AS does not necessarily grant all scopes requested by the client. Policies may restrict based on:

- User's current permissions.
- Scopes the client is permitted to request per registration.
- Previously granted or revoked consent.
- Resource type, audience, and tenant.
- Sensitivity, risk level, or step-up requirements.
- Organizational policies and grant type.

Example:

~~~text
Client requests:
  orders.read orders.write customers.read

AS decides to grant:
  orders.read customers.read

Client must not assume orders.write was granted.
~~~

In OAuth 2.0, the token response may contain a `scope` field. If the granted scopes are identical to the requested scopes, this field may be omitted per standard rules; if the granted scopes differ from the requested scopes, the authorization server must return the actually granted scopes. The client should handle scope reduction and never assume requests are always granted in full.

The resource server must rely on the actual scopes in the access token or introspection result, never on the scopes the client originally requested.

## 6. What Is Consent?

**Consent** is the decision allowing a client to access a dataset or perform a set of actions on behalf of the resource owner, according to the presentation and process provided by the AS. Consent commonly appears when a user connects a third-party app to their account.

For example, a budgeting app requests:

- Read account balances.
- Read transaction history.
- Does not request money transfers.

The Consent UI must clearly explain which application is requesting permissions, what data will be accessed, which actions can be performed, time bounds or purpose if applicable, and how to revoke permissions.

Consent is not a generic "agree" button. A screen asking for `full access` without explaining specific permissions prevents users from assessing risk.

### 6.1. Consent Does Not Replace AS Policy

User agreement does not mean the AS must grant every scope. The AS can reject prohibited scopes, scopes unregistered for the client, scopes requiring admin rights, or scopes inconsistent with tenant/policy.

Similarly, consent does not replace authorization at the RS. The RS must still verify tokens, scopes, principal, tenant, ownership, and business conditions on every request.

### 6.2. Consent Is Not Identity Authentication

Consent answers whether the user permits the client's requested access. Authentication verifies who the signed-in principal is or which credential they control. Both steps may occur in the same browser flow but serve different purposes.

An active IdP login session does not prove the user has read or approved new consent. For sensitive scopes, the AS may require reauthentication or step-up before recording consent.

## 7. Designing an Understandable Consent Screen

A good consent screen should show the user:

| Element | Content to Display |
| --- | --- |
| Client identity | Application name, developer, or publisher verified per policy. |
| Resource | Data or services the application wants to access. |
| Actions | Read, create, modify, delete, share, or execute transactions. |
| Scope detail | Explained in user-friendly language, not just technical strings. |
| Duration | How long permissions remain valid or how tokens/sessions expire, if the system can describe it accurately. |
| Revocation | Where the user can view and revoke granted permissions. |
| Decision | Clear approve or deny controls; avoid misleading buttons. |

Example content:

~~~text
Application: Budget Planner

The application wants to:
  [x] View account balances
  [x] Read transaction history
  [ ] Make money transfers

The application is not granted permission to transfer money in this request.

[Deny]  [Allow Access]
~~~

This is a UI example, not a standard scope list. The UI should display the exact permissions the AS intends to grant, rather than blindly echoing what the client sent.

Avoid dark patterns such as hard-to-find deny buttons, pre-selected sensitive scopes, vague permission descriptions, or pressuring users to consent.

## 8. Recording and Managing Consent

If the AS persists consent long-term, the record should contain enough detail to know who approved what, for which client, in what context, and under which policy version.

A conceptual record:

~~~json
{
  "consentId": "consent_123",
  "subject": "user_42",
  "clientId": "budget-planner",
  "resource": "banking-api",
  "scopes": ["balance.read", "transactions.read"],
  "grantedAt": "2026-11-22T10:00:00Z",
  "policyVersion": "consent-ui-v3",
  "status": "active"
}
~~~

Specific fields depend on product and legal requirements. Records must protect integrity, tenant isolation, retention periods, and access control. Avoid storing excessive data solely to build detailed history.

The AS can use consent records to decide which scopes may be re-issued without prompting the user again. However, re-consent must be requested when:

- The client requests new or more sensitive scopes.
- Scope semantics change significantly.
- Client identity or publisher changes in a way that affects trust.
- Consent has expired or been revoked.
- Policy or regulations require reconfirmation.

Old consent must never be interpreted more broadly than what the user originally approved.

## 9. Incremental Authorization and Least Privilege

**Incremental authorization** is the practice of requesting additional scopes only when the user begins using a feature that needs new permissions, rather than asking for all permissions at initial setup or sign-in.

Example:

1. The user connects an app and grants only `profile.read`.
2. Later, they choose "Export transaction report."
3. The client starts a new authorization request for `transactions.read`.
4. The AS explains the new permission and requests consent if policy requires.
5. The client receives a token with the granted scope and executes the feature.

Benefits:

- Reduces permissions held by the client when users do not yet need a feature.
- Shorter and clearer consent screens.
- Limits blast radius if the client is compromised.
- Lets users evaluate permissions at the moment they understand the intended use.

Incremental authorization must still use state/PKCE, valid redirect URIs, and scope checks at the RS. Never silently expand scopes on an existing token.

## 10. Scopes in Access Tokens and Resource Servers

Access tokens can be opaque tokens or JWTs. How scopes are represented depends on the profile and provider:

- Opaque tokens: the RS typically calls an introspection endpoint or internal verification mechanism to learn active status, client, subject, audience, and scope.
- JWT access tokens: scopes may reside in the `scope` claim as a space-separated string or in another claim per profile/provider. Never assume claim names without an agreed contract.

Illustrative JWT payload example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user_42",
  "aud": "orders-api",
  "client_id": "web-portal",
  "scope": "orders.read customers.read",
  "exp": 1795345200
}
~~~

This is only a claim example, not a mandatory schema for all access tokens. The RS must verify signature or introspection, issuer, audience, expiry, status, and scope per the actual profile.

Authorization logic example:

~~~ts
function canReadOrder(token, order) {
  const scopes = new Set(token.scope.split(" "));

  if (!scopes.has("orders.read")) return false;
  if (token.tenant_id !== order.tenantId) return false;
  if (!policyAllows(token.sub, "order:read", order)) return false;

  return true;
}
~~~

This is illustrative pseudocode. Production code must handle scope formatting safely, validate the token beforehand, use trusted tenant claims, and call the real policy engine. Never use self-reported request body data to determine tenant or principal.

**Do not check scopes only on the client.** The UI may hide buttons when permissions are lacking to improve UX, but the RS must be the final enforcer of authorization.

## 11. Scope, Audience, and Resource

Scope describes permission types; audience/resource determines which API or service the token is intended for. The two factors complement each other:

| Control | Example Question |
| --- | --- |
| Scope | Does the token have permission to read orders? |
| Audience | Was the token issued for the Orders API? |
| Subject/client | Who or which client is using the token? |
| Tenant/resource policy | Does the specific order fall within permitted boundaries? |

A token with scope `orders.read` whose audience is `reports-api` must not be accepted at the Orders API. Likewise, a token intended for the right API without the required scope must still be rejected.

OAuth Resource Indicators allow the client to specify intended resources/audiences in the authorization request via the corresponding mechanism. Regardless of mechanism, the AS must validate allowed resources and the RS must verify the token was issued for itself.

## 12. Special Scopes in OpenID Connect

OpenID Connect builds an identity authentication layer on OAuth 2.0. OIDC defines several standard scopes to request identity information:

| OIDC Scope | General Meaning |
| --- | --- |
| `openid` | Mandatory to request OIDC authentication and receive an ID Token. |
| `profile` | Requests a group of standard profile claims, depending on available data. |
| `email` | Requests the email claim and email verification status if available. |
| `address` | Requests address information per standard claims. |
| `phone` | Requests phone number and verification status if available. |
| `offline_access` | Requests eligibility to receive a refresh token for access when the user is absent, per policy and OIDC conditions. |

These OIDC scopes do not replace business API scopes. For instance, `openid profile email` requests authentication/identity info; it does not grant `orders.read` or `payments.create`.

The ID Token is for the client to represent the authentication result per OIDC. The access token is for the resource server. Never send an ID Token to an API as if it were an access token, and never use the email claim in place of authorization.

## 13. Consent Across Client and Grant Types

Consent does not always have a user interface. Handling depends on client type, the relationship between user and organization, grant type, and policy:

- **Third-party apps:** typically require explicit consent from the resource owner for access permissions.
- **First-party apps:** organizations may apply implicit consent or a different policy, while still maintaining transparency and scope control.
- **Service-to-service/client credentials:** usually has no end user in the flow. Permissions are granted based on client identity, registration, governance policy, and permitted scopes; do not simulate a user consent screen.
- **Devices or native apps:** consent UX must fit the platform, while authorization requests still require protection per OAuth/OIDC.

Do not force every grant into a "user clicks Allow" model. Client credentials has no end-user resource owner to consent during that flow; administrators or system owners grant permissions to workloads through a separate process.

## 14. Revoking Consent and Permission Lifecycle

When a user revokes consent, the AS must determine the impact on:

- Consent records.
- Related refresh tokens and token families.
- Still-valid access tokens.
- Existing sessions or grants.
- Whether the client can continue requesting tokens.

Revoking consent does not automatically invalidate self-contained JWT access tokens at every RS if the RS only checks signatures and static claims. Systems need token lifetime policies, introspection, denylists, token versions, or other revocation mechanisms if near-instant enforcement is required.

Management steps:

1. Display the list of connected apps, client identities, and granted permissions.
2. Allow revoking the entire grant or partial scopes if safely supported by the system.
3. Mark consent inactive and block issuing new tokens from the revoked grant.
4. Revoke associated refresh tokens.
5. Handle unexpired access tokens according to policy.
6. Log audit events and notify of significant changes when appropriate.

Never merely hide the app from the UI while leaving its refresh tokens active.

## 15. Common Security Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Client picks arbitrary scopes and AS grants without checking | Client exceeds registered permissions or policy. | Per-client/resource scope allowlist and policy checks. |
| RS trusts client-requested scopes instead of token | Request may exceed actually granted permissions. | Check scopes inside the token/introspection response. |
| Using one overly broad scope | Compromised token has huge blast radius. | Fine-grained scopes, least privilege, and incremental authorization. |
| Treating scope as role | Confuses client permissions with user roles. | Combine scope with principal, tenant, and policy. |
| Skipping audience validation | Token for another API accepted at RS. | Validate audience/resource. |
| Consent UI uses vague descriptions | Users agree without understanding data/actions. | Clearly show client name, data, actions, and boundaries. |
| Persisting overly broad or unversioned consent | Old consent interpreted for new permissions. | Store scope, resource, client, policy version, and timestamp. |
| Auto-granting sensitive scopes in incremental flows | User is not asked when privileges increase. | Require consent/step-up per policy. |
| Revoking consent while keeping refresh tokens | Client continues obtaining new access tokens. | Revoke the grant and associated token family. |
| Assuming logout/consent revoke immediately invalidates JWTs | RS continues accepting tokens until exp. | Short TTL or status check/denylist mechanism. |
| Using email or profile claims as permissions | Identity claims misused for authorization. | Policy based on stable subject and trusted authorization data. |
| Consenting service clients like end users | Permission model fails to reflect workload ownership. | Grant permissions via admin/policy for client credentials. |

## 16. Design Example: Enterprise Reporting Application

A company uses a centralized login portal and a reporting API. Employees connect the Report Builder app to view sales metrics.

**Initial request:**

- Client requests `reports.read`.
- AS verifies the client registered this scope and the employee belongs to a tenant permitted to use the app.
- Consent screen explains the app will read report data and cannot create or modify transactions.
- AS issues an authorization code; the client exchanges it with PKCE for an access token.
- Token has audience Reports API and the granted scopes.
- Reports API validates the token, scope, tenant, and permissions to read specific reports.

**When the user wants to export data:**

1. User selects the export feature.
2. Client requests additional `reports.export` via incremental authorization.
3. AS checks policy and displays consent/step-up if needed.
4. The new token includes the export scope only if granted.
5. The API validates export scope, data permissions, tenant, and data-download restrictions.

**When the user revokes the app:**

- AS marks consent/grant inactive and blocks refresh tokens from obtaining new tokens.
- Related refresh tokens are revoked.
- Existing access tokens are handled per token lifetime/revocation policy.
- Audit logs record client, subject, scope, and revocation timestamp, without logging plaintext tokens.

This example shows consent establishes user permission per policy; scope limits the types of operations the client can request; the RS still decides access to specific resources.

## 17. Scope and Consent Design Checklist

Before deploying OAuth authorization, verify:

1. Do scopes clearly describe resources and actions?
2. Can each client request only registered scopes appropriate to its purpose?
3. Does the AS check user permissions, tenant, resource, client, and policy before granting?
4. Are actually granted scopes returned and handled properly when they differ from requested scopes?
5. Does the RS validate issuer, audience, token status, expiry, and actual scopes?
6. Does the RS combine scopes with subject, tenant, ownership, and business policy?
7. Do you avoid using scopes as roles or identity claims?
8. Does the consent screen display client identity, data, actions, boundaries, and revocation instructions?
9. Are consent records bound to the exact subject, client, resource, scopes, timestamp, and policy version?
10. Do new or sensitive scopes trigger consent/step-up per policy?
11. Does incremental authorization use state/PKCE without silently expanding old tokens?
12. Does consent revocation block new tokens, revoke refresh tokens, and handle existing access tokens?
13. Are client credentials and service-to-service clients authorized via appropriate governance policies instead of fake user consent?
14. Are audits, rate limits, anomalous scope alerts, and cross-tenant access tests in place?

**Conclusion:** Scopes describe access permissions requested by and granted to a client in OAuth; consent records the resource owner's authorization per the authorization server's policy. The client only requests scopes, the AS decides which scopes are granted, and the resource server must validate tokens and enforce permissions on actual resources. Designing fine-grained scopes, clear consent, proper audiences, incremental authorization, and explicit token/grant revocation reduces excessive privileges and limits the impact if a client is compromised.
