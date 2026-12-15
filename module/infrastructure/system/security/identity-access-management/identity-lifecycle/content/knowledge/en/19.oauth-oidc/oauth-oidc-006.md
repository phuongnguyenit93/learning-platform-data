# ID Tokens in OAuth and OpenID Connect (OIDC)

An **ID token** is a **security token** issued by an **OpenID Provider (OP)** under the **OpenID Connect (OIDC)** protocol to convey information about a **user authentication event** to the application that requested login, typically called the **Relying Party (RP)**. An ID token usually takes the form of a **JSON Web Token (JWT)** with claims such as `iss`, `sub`, `aud`, `exp`, and `iat`.

An ID token answers the crucial question: **“Which subject did this application receive authentication proof for, from which issuer, intended for which application?”** It is **not** a general license to call APIs, nor does it by itself define all of a user's access permissions.

In **Identity and Access Management (IAM)**, the ID token is the link connecting the **Identity Provider (IdP)**, **Single Sign-On (SSO)** login, and the **Joiner–Mover–Leaver (JML)** lifecycle. Even so, **SCIM** provisioning, **RBAC/ABAC** authorization, session management, service accounts, and Leaver revocation still require their own mechanisms. Understanding the exact scope of an ID token prevents mis-granting permissions or leaving residual access behind.

## 1. How ID Tokens Differ from Access Tokens and Refresh Tokens

| Token Type | Primary Recipient / Purpose | Verifier | What Not to Do |
| --- | --- | --- | --- |
| **ID token** | Delivers authentication outcome to the **OIDC client/RP** | The RP that requested login | Use as a bearer token to call arbitrary APIs |
| **Access token** | Authorizes access to a **resource server/API** within granted scope | The resource server/API | Treat as login proof for arbitrary RPs |
| **Refresh token** | Lets the client request new access tokens when permitted | Authorization Server / token endpoint | Expose in URLs, logs, or unsuitable browser contexts |

The same authorization server may issue all three token types, yet **their purposes and intended recipients differ**. An API must never accept an ID token as a credential merely because the JWT carries a valid signature. Likewise, an RP should not inspect an API-bound access token and treat it as an ID token.

**OAuth 2.0** is an authorization framework, whereas **OIDC** adds an authentication layer built on OAuth 2.0. When a client requests the `openid` scope and executes a supported OIDC flow, the ID token is the core artifact for identifying the authenticated subject.

## 2. ID Tokens in a Login Flow

Example of an HR management application using the OIDC Authorization Code Flow:

```mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant OP as Identity Provider / OP
    U->>RP: Request login
    RP-->>U: Redirect to OP with openid scope, state, PKCE
    U->>OP: Authenticate and complete MFA per policy
    OP-->>U: Redirect back to RP with authorization code and state
    U->>RP: Browser delivers code to callback
    RP->>RP: Validate state / transaction session
    RP->>OP: Exchange code at token endpoint
    OP-->>RP: ID token and issued tokens
    RP->>RP: Validate ID token per OIDC
    RP->>RP: Link subject to valid account
    RP-->>U: Establish controlled application session
```

**The ID token is processed by the RP after receiving the result from the issuer.** Values like `state` and PKCE protect the authorization flow; they are not claims that replace ID token validation. In flows and configurations using `nonce`, the RP must also bind the ID token's `nonce` to the value sent when initiating the request.

Distinguish **successful authentication at the OP**, a **valid ID token at the RP**, and **authorized access to resources**: these are three separate decisions.

## 3. JWT Structure of an ID Token

A JWT-formatted ID token consists of three base64url-encoded segments separated by dots:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

**Illustrative payload** example, not a usable token:

```json
{
  "iss": "https://login.example.org",
  "sub": "subject-7d42",
  "aud": "b2b-portal-client",
  "exp": 1795450200,
  "iat": 1795449900,
  "auth_time": 1795449840,
  "nonce": "request-bound-value",
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
```

A specific token may contain fewer or more claims depending on the flow, request, and issuer. **Do not assume `email`, `roles`, or `groups` are present**: these claims are not part of the mandatory set of an ID token under OIDC Core. If an application needs profile attributes, it can request appropriate scopes/claims or call the **UserInfo Endpoint** using an access token issued for that purpose.

**Base64url decoding is not validation.** A JWT payload is data presented by the sender; the RP must verify the signature and all protocol constraints before trusting its contents.

## 4. Core Claims and Interpretation

| Claim | Meaning | Validation Notes |
| --- | --- | --- |
| `iss` | Issuer: identifier of the OP issuing the token | Must match the trusted issuer exactly |
| `sub` | Subject identifier at the issuer | Never use bare `sub` across all IdPs |
| `aud` | Audience: intended recipient of the token | Must contain the RP's client ID |
| `exp` | Expiration timestamp (Unix time) | RP must reject expired tokens |
| `iat` | Issuance timestamp | Validate per policy and time context |
| `auth_time` | Time the user was authenticated | Required in certain requests, e.g., `max_age` |
| `nonce` | Value binding the response to the login request | Verify when required by flow/nonce usage |
| `acr` | Authentication Context Class Reference | Never infer an assurance level from an unfamiliar string |
| `amr` | Authentication Methods References reported | Does not replace evaluating actual assurance level |
| `azp` | Authorized party in applicable cases | Check per OIDC rules when applicable |

Claims like `acr` and `amr` carry semantics **per agreement between the parties**. For example, `amr=["pwd","otp"]` describes the methods recorded by the OP, yet the RP should not assume every OTP is phishing-resistant. Organizations must align on MFA policies and assurance levels commensurate with risk.

## 5. ID Token Validation Process at the RP

The RP must use a trusted OIDC/JWT library with explicitly configured client/issuer settings rather than splitting strings manually and trusting the payload.

1. **Right source:** verify `iss` matches the configured OP; never accept an issuer arbitrarily declared by the client.
2. **Right recipient:** `aud` must contain the current RP's **client ID**; evaluate `azp` per applicable rules, especially when multiple audiences are present.
3. **Right signature/key:** verify the JWS with the OP's signing key from trusted metadata/JWKS, accepting only configured algorithms. Configurations using encryption or MAC protection must follow the corresponding client contract.
4. **Right time:** verify `exp` and other time checks per standard/policy; allow only small, controlled clock skew.
5. **Right transaction:** match `nonce` if used/required, and enforce `state` in the redirect flow to prevent response swapping.
6. **Right auth context:** inspect `auth_time`, `acr`, and `amr` when the application requires fresh authentication or high assurance.
7. **Right account linking:** map `iss` + `sub` to the right internal identity only after validating the token.
8. **No privilege escalation via untrusted claims:** verify roles, tenants, and data/contracts from authoritative sources and actual policies.

**Never fetch signing keys from an uncontrolled URL specified in a token header**, never permit the `none` algorithm automatically, never accept wrong-audience tokens, and never skip signature verification to fix login errors.

## 6. Safe Validation Algorithm Example

```text
validate_oidc_login(id_token, login_transaction, rp_config):
    claims = verify_token_with_trusted_op_keys(
        id_token,
        allowed_issuer=rp_config.issuer,
        allowed_audience=rp_config.client_id,
        allowed_algorithms=rp_config.algorithms
    )
    require_not_expired(claims.exp)
    require_required_oidc_claims(claims)
    validate_authorized_party_if_applicable(claims)
    validate_nonce_if_required(claims, login_transaction.nonce)
    validate_authentication_age_if_required(claims.auth_time)
    identity = find_account_by_issuer_and_subject(claims.iss, claims.sub)
    require_identity_eligible_for_login(identity)
    return create_controlled_application_session(identity)
```

The pseudocode above **does not replace an appropriate OIDC library** and does not list every check required across all flows/token profiles. `verify_token_with_trusted_op_keys` must fully verify signature, issuer configuration, audience, and corresponding OIDC conditions; a mere “decode JWT” call cannot perform that job.

## 7. `iss` + `sub`: Durable Identity Linking

**`sub` is typically meaningful only within a single issuer's scope**, making the `iss` + `sub` pair essential when mapping an OIDC subject to an internal account. Two different OPs may both emit `sub="123"` without referring to the same person.

**Email is not a reliable unique linking key.** Users can change emails, accounts can be reused, or emails may be unverified. With multi-partner federation, tenant configuration, issuer, and permission ownership must also be factored in.

Example linking table:

| Internal Identity | Issuer | Subject | Application Account |
| --- | --- | --- | --- |
| `EMP-0042` | `https://login.company.example` | `u-8a2` | `crm-913` |
| `PARTNER-081` | `https://login.partner.example` | `u-8a2` | `b2b-502` |

Both rows share the same `sub` yet are **not the same subject** because their issuers differ. If mapping is ambiguous, halt auto-linking and investigate rather than automatically merging accounts.

## 8. ID Tokens, Application Sessions, and SSO

After verifying the ID token, the RP can establish an **application session** using a protected cookie, time bounds, and appropriate reauthentication policies. The ID token does not need to be sent with every application request; apps generally authenticate their own session and enforce authorization at resource access points.

A person may simultaneously hold:

- A session at the **OP/IdP**, enabling SSO into other applications.
- A session at the **RP**, storing local login state.
- An **access token** used to call APIs with a distinct audience/scope.
- A **refresh token**, if issued for the flow and client.

**ID token expiration does not mean the RP session ends at that exact moment**, and logging out of the OP does not guarantee every RP terminates its session. Federated logout, token revocation, short sessions, or runtime status checks must be designed, implemented, and tested separately.

## 9. ID Tokens Do Not Replace RBAC/ABAC Authorization

An application may receive group or role claims from the IdP, yet **successful authentication does not mean the user can perform every action in the application**.

For example, an employee who moved from finance to data analytics:

```text
ALLOW read_report IF
    subject.lifecycle_status == "active"
    AND "analytics-reader" IN subject.current_roles
    AND resource.project_id IN subject.authorized_projects
ELSE DENY
```

This is **ABAC combined with RBAC** pseudocode, not OIDC syntax. If an ID token issued before Mover contained an outdated `finance` group, the application must not assume that remains the current permission state forever. For sensitive actions, evaluate effective permissions from a managed policy/entitlement system, accounting for cache TTLs and revocation events.

**Never use an ID token as a bearer token for an API**, because the API must validate the credential type and matching audience/scope of an **access token**. An ID token targets an RP, has a different audience from the API, and aims to prove authentication rather than authorize resource calls.

## 10. ID Tokens Across the Joiner–Mover–Leaver Lifecycle

| Phase | Role of ID Token | Accompanying IAM Requirements |
| --- | --- | --- |
| **Joiner** | RP receives proof the new hire authenticated via IdP | Create/activate accounts and permissions only on the effective date |
| **Mover** | RP sees the same subject when user transfers departments | Recompute RBAC/ABAC, revoke old permissions in applications |
| **Leaver** | IdP should block new authentication when account is disabled | Handle old sessions/tokens and deprovision target permissions |
| **Rejoiner** | May involve an old identity link or a new subject | Verify proofing, binding, and permitted entitlements before re-granting |

### Joiner: Being Able to Log In Does Not Mean Being Eligible

An employee might have an account created and MFA enrolled before their start date. If an application supports **Just-in-Time provisioning** on first login, account creation must be gated by Joiner status, valid relationship, sponsor, and entitlement policy. Never create an account with sensitive permissions simply because an ID token has a valid signature.

### Mover: Stale Claims Must Not Become Permanent Permissions

When changing roles, the IdP may update groups and issue a new ID token, yet sessions or claims cached earlier at the RP may be stale. Mover workflows must reconcile permissions at target apps, verify old-role rights are no longer active, and handle sessions/tokens per risk.

### Leaver: Disabling the IdP Does Not End All Access

A departed user may be unable to obtain a new ID token, yet still retain an **RP session**, self-contained access token, or previously issued API key. Therefore, Leaver must cover account disablement/deprovisioning, removing groups/roles, revoking sessions and refresh tokens where supported, bounding unexpired access token lifetimes, and **readback/testing actual access**.

You cannot conclude “everything is revoked” simply because an old ID token expired or the IdP switched the account status to disabled.

## 11. Relationship to IdP, SCIM, and Account Governance

| Component | Role | Limitation |
| --- | --- | --- |
| **OIDC/ID token** | Delivers authentication outcome to RP | Not an account provisioning/revocation protocol |
| **IdP/SSO** | Federated login, MFA, trust-based token issuance | Does not synchronize all application entitlements |
| **SCIM** | Syncs users/groups/attributes when supported by the app | Does not automatically end RP sessions or revoke all tokens |
| **IGA/approval** | Approves roles, scopes, effective dates, and exceptions | Does not replace runtime token validation |
| **RBAC/ABAC** | Enforces permissions on resources | Does not replace user authentication |
| **Audit/reconciliation** | Detects drift and proves revocation | Requires direct data from target systems |

A SaaS account may be **pre-created by SCIM**, after which the user logs in via OIDC for the first time and receives an ID token. These two events serve different purposes; if one side fails, fix that workflow properly without relaxing the security checks of the other side.

## 12. Invalid Token or Misconfigured Trust Scenarios

| Error | Safe Handling |
| --- | --- |
| Token `iss` not in OP list | Reject; verify issuer configuration |
| Token `aud` belongs to another client | Reject; never skip audience check |
| Signature fails verification | Check metadata/JWKS and key rotation from trusted source |
| `exp` has passed | Require a fresh valid authentication flow if account remains eligible |
| `nonce` mismatch when required | Reject and check transaction binding |
| Subject has no matching account | Check provisioning, mapping, and JML status |
| Valid ID token, yet API rejects access token | Check audience, scope, permissions, and API status |
| Valid token, yet user is a Leaver | Reject per lifecycle policy; clean up residual sessions/permissions |

During a trust outage, **never fall back to “accept all JWTs” or auto-create accounts for every subject**. Remediation aims to restore legitimate flows while keeping invalid issuers, audiences, signatures, and lifecycle states blocked.

## 13. ID Tokens with Service Accounts and Workloads

**OIDC ID tokens are normally tied to authenticating an end-user for a client**, though the term *ID token* also appears in certain **workload identity federation** or service-to-service token exchange mechanisms. Therefore, read the **profile, issuer, audience, and recipient** carefully before deciding how to use one.

**Service accounts must not use an employee's login ID token to call scheduled APIs.** Machine-to-machine integrations normally require workload/resource-server credentials and access tokens, such as OAuth client credentials or deployment-specific federation. Owners, scopes, lifetimes, and credential rotation/revocation must be independent of personal password lifecycles.

When an operator leaves the organization, IAM must revoke that person's access to secrets/CI-CD and transfer workload ownership. Never blindly delete an actively used workload solely because its creator became a Leaver.

## 14. Auditing, Testing, and Completion Criteria

Never write raw ID tokens, access tokens, refresh tokens, authorization codes, cookies, secrets, or private keys into routine logs. ID tokens can contain **personal data**; store only necessary metadata such as issuer, protected correlation ID, client, timestamp, error category, trust decision, and JML event linkage per security policy.

A minimum test suite should verify:

1. Valid ID token with right issuer/audience and JML eligibility is accepted by the RP.
2. Token with invalid signature or out-of-allowlist algorithm is rejected.
3. Token with wrong issuer, wrong audience, or expired timestamp is rejected.
4. Token with wrong `nonce` when `nonce` is required is rejected.
5. Matching `sub` with different `iss` does not cross-link accounts.
6. A Mover user cannot reuse an old role simply by holding a stale claim/session.
7. A Leaver cannot start a new login; old sessions/API tokens are handled per policy.
8. APIs do not accept an ID token in place of an access token.

Useful metrics include OIDC login success rate, ID token validation failures, correlation errors, entitlement update lag after Mover, time-to-revoke access after Leaver, and counts of residual accounts/sessions. **A valid token is only one condition, not proof that all of IAM is correct.**

## 15. Self-Check Questions

**Scenario A:** An ID token has a valid signature, yet `aud` targets another application. Should login succeed? **No.** The RP must verify `aud` contains its own client ID.

**Scenario B:** The RP decodes the ID token to JSON and uses `sub` to create a session without verifying the signature. Is this safe? **No.** Decoding a payload does not establish trust.

**Scenario C:** An ID token contains the employee's `email`. Should email be used as the sole key matching existing accounts? **No.** Prefer the issuer/subject pair and a controlled correlation workflow.

**Scenario D:** A Leaver employee can no longer obtain new ID tokens, yet still accesses CRM using an old cookie. Is offboarding complete? **No.** You must terminate sessions and permissions at CRM and reconcile results.

**Scenario E:** A backend wants to forward the employee's ID token to call an analytics API. Is that proper? **No.** You need an access token with the right audience/scope and an authorization design built for the API.

## Summary

An **ID token** is **OpenID Connect** authentication evidence intended for the **client/RP**, not an API access token and not an authorization decision. To use it safely, the RP must verify **issuer, subject binding, audience, signature, timing, and transaction bindings** per the OIDC flow. In **IAM Joiner–Mover–Leaver**, authentication via **IdP/SSO** must coordinate with **SCIM, RBAC/ABAC, session/token management, workload identity, and auditing** so users hold the right permissions at the right time while minimizing residual access.
