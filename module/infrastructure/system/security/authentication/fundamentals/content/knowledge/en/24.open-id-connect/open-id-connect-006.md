# Claims in OpenID Connect

> **Chapter:** OpenID Connect  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on claims in OpenID Connect (OIDC): what data an IdP asserts about a user and an authentication event, whether claims appear in the ID token or UserInfo, how to request and validate claims, and how to use them safely in an application.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what a claim is and distinguish claims from scopes, roles, permissions, and client-supplied data.
2. Distinguish the ID token, access token, and UserInfo response, knowing what each serves.
3. Identify standard claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, `auth_time`, `acr`, `amr`, `name`, `email`, and `email_verified`.
4. Request claims via scopes or the `claims` request parameter and understand consent/policy limits.
5. Verify signature, issuer, audience, expiration, `nonce`, and subject binding before trusting claims.
6. Design stable identity mapping using issuer and subject, avoiding account linking by email alone.
7. Minimize personal data, govern custom claims, and prevent stale claims from granting invalid access.
8. Read and map claims in Java/Spring and build an OIDC testing matrix.

## 2. What Is a Claim?

In OpenID Connect, a **claim** is a piece of information asserted by an issuer about a subject or an authentication context. A claim has a name and a value; the value may be a string, number, boolean, timestamp, or JSON structure depending on the claim type.

For example, an Identity Provider may assert:

- The subject has a specific stable identifier within the issuer's scope.
- The subject's display name is An Nguyen.
- The email was verified by the issuer at the time of issuance.
- The user authenticated at a particular timestamp.
- The login session used a specific authentication method or achieved a particular authentication context.

A claim is **an assertion by the issuer**. The RP must verify the issuer and token/response before using it. A JSON field named `email` in a request body sent by the browser does not become an OIDC claim merely because it shares the same name.

Claims help the RP understand identity and authentication context, but do not automatically decide all access rights. The application must still enforce authorization, tenant membership, ownership, and business policies.

## 3. Claims, Scopes, Roles, and Permissions Differ

| Concept | Meaning | Example |
|---|---|---|
| **Claim** | Information asserted by an issuer about a subject or authentication context | `email_verified = true` |
| **Scope** | Range of data or permissions requested by the client under the protocol | `openid profile email` |
| **Role** | Principal's role within an organization or application | `HR_ADMIN` |
| **Permission** | Right to perform an action on a specific resource | `invoice:read` on `INV-42` |
| **Client input** | Data supplied directly by the client/browser | `displayName` in request body |
| **Authentication evidence** | Proof verified by a verifier | Valid passkey assertion |

Scopes typically help request a group of standard claims. For example, the `profile` scope requests basic OIDC profile information. A scope does not mean every claim in the group will definitely be present; issuance also depends on available data, consent, policy, and IdP configuration.

A role or permission may be represented by a custom claim in a system, yet the RP must clearly understand the issuer, semantics, freshness, and data source of that claim. Never treat an arbitrary role string in an ID token as administrative privilege without an explicit trust contract.

## 4. Where Do Claims Live in OIDC?

OIDC has three components to distinguish:

- **ID token:** a JWT issued by the OpenID Provider to the client to convey the authentication outcome and claims about the subject/authentication event.
- **UserInfo endpoint:** an access-token-protected endpoint returning user claims according to permissions and policy.
- **Access token:** a credential intended for resource servers/APIs. It can be a JWT or an opaque token; do not assume it is where the RP reads user profiles, and never use it in place of an ID token.

~~~mermaid
flowchart TD
    C["OIDC client / RP"] -->|"Authorization request + scopes / claims"| OP["OpenID Provider"]
    OP -->|"Authenticate user and apply policy"| OP
    OP -->|"ID token: subject + auth claims"| C
    OP -->|"Access token"| C
    C -->|"Access token"| UI["UserInfo endpoint"]
    UI -->|"User claims + sub"| C
    C -->|"Verify issuer, audience, signature, nonce and subject"| V["Trusted identity context"]
    V --> A["Application session and authorization"]
~~~

The ID token and UserInfo may carry partially overlapping claims, but the RP must verify each source according to its respective rules. The UserInfo response must be retrieved over TLS from a trusted issuer's endpoint, and its `sub` claim must match the ID token's subject.

## 5. Standard Claims in the ID Token

An ID token typically contains foundational claims:

| Claim | Meaning | How the RP Uses It |
|---|---|---|
| **iss** | Issuer that issued the token | Exact match against configured issuer |
| **sub** | Subject identifier scoped to the issuer | Used with `iss` as the federated identity key |
| **aud** | Audience, usually containing the RP's client ID | Confirms the token is intended for the right client |
| **exp** | Token expiration time | Reject tokens after this time, with small bounded clock skew per policy |
| **iat** | Token issued-at time | Validate reasonableness and freshness per policy |
| **auth_time** | Time when the user last actually authenticated | Assess freshness when re-authentication is required |
| **nonce** | Value binding the token to the authorization request | Match against the nonce the RP sent |
| **acr** | Authentication Context Class Reference | Interpret authentication level/context per agreement with IdP |
| **amr** | Authentication Methods References | Info on authentication methods used |
| **azp** | Authorized party, typically the authorized client when `aud` is multi-valued | Validate per OIDC rules when required |
| **at_hash** | Hash of the access token in certain response flows | Verify relationship between ID token and access token when applicable |
| **c_hash** | Hash of the authorization code in certain response flows | Verify code/token relationship when applicable |

Optional claims do not necessarily appear in every ID token. The RP should not require an optional claim if the use case does not need it, and should not infer a missing value as a specific authentication result.

### Issuer and Subject Must Be Used Together

A `sub` value is meaningful only within the scope of an issuer. Two different IdPs can issue the same `sub` string for two different people. The federated identity key should be:

~~~text
federated_identity_key = (iss, sub)
~~~

Never use `sub` alone across multiple issuers. Never assume email or username is an immutable identifier.

## 6. User Profile Claims

OIDC defines standard profile claims so clients can request user information. Examples:

| Claim | Common Data Type | Meaning |
|---|---|---|
| `name` | string | Full name or display name |
| `given_name` | string | Given name |
| `family_name` | string | Family name |
| `middle_name` | string | Middle name |
| `nickname` | string | Nickname |
| `preferred_username` | string | Preferred username provided by the issuer |
| `profile` | string | Profile URL |
| `picture` | string | Avatar picture URL |
| `website` | string | Website |
| `gender` | string | Gender information if provided |
| `birthdate` | string | Date of birth per OIDC convention |
| `zoneinfo` | string | Time zone |
| `locale` | string | Preferred language/region |
| `updated_at` | number | Time profile info was last updated |
| `email` | string | Email address |
| `email_verified` | boolean | Issuer asserts email has been verified |
| `phone_number` | string | Phone number |
| `phone_number_verified` | boolean | Issuer asserts phone number has been verified |
| `address` | JSON object | Structured address |

Key notes:

- `name`, `email`, and `preferred_username` can change; never use them as primary keys.
- `email_verified = true` means the issuer verified the email per its policy at the time of assertion. It does not prove the email will always remain under the same person's control in the future.
- `phone_number_verified` must likewise be interpreted within the context of the issuer's verification timing and policy.
- `picture`/`profile` are external URLs or references; do not automatically fetch and trust content from those URLs.
- `birthdate`, `address`, `phone_number`, and other profile attributes may be sensitive; request them only if the application genuinely needs them.

## 7. Standard Scopes and Requested Claims

OIDC Core defines standard scopes for requesting claim groups:

| Scope | Commonly Associated Claims |
|---|---|
| `openid` | Required to turn an OAuth authorization request into an OIDC authentication request |
| `profile` | Profile claims such as `name`, `family_name`, `given_name`, `picture`, `locale`, `updated_at` |
| `email` | `email` and `email_verified` |
| `address` | `address` |
| `phone` | `phone_number` and `phone_number_verified` |

A scope requests a group of information without guaranteeing every claim will be present. The IdP may lack the data, the user may decline consent, or policy may restrict issuance.

Example authorization request:

~~~http
GET /authorize?
  response_type=code&
  client_id=portal-web&
  redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback&
  scope=openid%20profile%20email&
  state=random-state&
  nonce=random-nonce
~~~

In the Authorization Code Flow, the RP should use PKCE, `state`, `nonce`, and an exact registered redirect URI. The example illustrates only the main parameters, not a complete production URL.

## 8. The Claims Request Parameter

Beyond scopes, OIDC supports the **claims request parameter** allowing clients to request specific claims and optionally specify whether claims should appear in the ID token or UserInfo. This mechanism supports finer-grained requests than scope bundles.

Illustrative example:

~~~json
{
  "userinfo": {
    "email": {
      "essential": true
    },
    "name": null
  },
  "id_token": {
    "auth_time": {
      "essential": true
    },
    "acr": {
      "values": ["urn:example:loa:2"]
    }
  }
}
~~~

Meaning:

- The client requests `email` and marks it `essential` to express that the claim is required for the use case.
- The client requests `name` in UserInfo.
- The client requests `auth_time` in the ID token.
- The client requests a specific `acr` value according to a profile agreed upon with the IdP.

Marking `essential` does not force the IdP to issue the claim if it cannot or policy forbids it. The authorization server may reject the request or act according to policy; the RP must handle cases where the claim is not returned.

A claims request is not a way to bypass consent. The client should request only needed information and clearly state the purpose of use.

## 9. ID Token and UserInfo: Same Subject, Different Timestamps and Sources

An ID token is a snapshot of the subject and authentication event at issuance time. The UserInfo endpoint can return current profile claims or values governed by IdP policy at the time the endpoint is called.

Example:

1. The user logs in at 09:00; the ID token contains `email` and `auth_time`.
2. The user changes their email at the IdP at 10:00.
3. The RP calls UserInfo at 10:05 and receives the new email.
4. The old ID token still holds the email claim from when the token was issued.

The RP should not assume every claim in an ID token always remains synchronized with UserInfo or the directory at all times.

### Verifying the UserInfo Subject

After calling UserInfo with an access token:

- Verify the TLS connection and that the endpoint belongs to the configured issuer.
- Send the access token via the specified mechanism, typically the `Authorization: Bearer` header.
- Parse the response according to schema/profile.
- Match the `sub` claim in UserInfo with `sub` in the verified ID token.
- If the subjects do not match, never merge the two responses into one identity context.

Never use an access token from another issuer or resource to call an arbitrary UserInfo endpoint.

## 10. Authentication Context: `auth_time`, `acr`, and `amr`

Authentication context claims help the RP decide whether the current session meets the authentication requirements of an operation.

### `auth_time`

`auth_time` indicates when the user actually authenticated. It is useful when the RP needs to know whether the most recent authentication is too old.

For example, an application might require the user to have authenticated within the last 5 minutes before changing an MFA method. The RP must compare timestamps using a trusted clock and its own policy, rather than relying solely on when the token was issued (`iat`).

### `acr`

`acr` describes the Authentication Context Class. Specific values depend on the profile and contract between the RP and IdP. A string such as `urn:example:loa:2` does not automatically correspond to a standard AAL or a universal assurance level across all providers.

The RP must:

- Predefine accepted `acr` values.
- Confirm the IdP genuinely enforces those semantics.
- Handle unknown or missing values per policy.
- Use `max_age` or appropriate authentication requirements when freshness is needed.

### `amr`

`amr` is a list of authentication methods used, per issuer/profile semantics. Examples may include `pwd`, `otp`, `sms`, `hwk`, or other methods per corresponding conventions.

Do not infer that two elements in `amr` necessarily represent two independent factors, or that a given `amr` value is phishing-resistant. The RP must have an agreement on meanings, how the IdP verifies them, and actual assurance.

## 11. Requesting Fresh Authentication with `max_age` and `prompt`

OIDC provides parameters allowing clients to request interaction or recent authentication:

- **max_age:** maximum elapsed time since the user authenticated; if exceeded, the OP must re-authenticate the user per OIDC rules.
- **prompt=login:** requests that the OP display an authentication flow instead of silently reusing an existing session, per OP semantics.
- **prompt=none:** requests non-interactive processing; if it cannot complete, the OP returns an appropriate error rather than showing UI.
- **acr_values:** hints at or requests an authentication context per supported profile/contract; the OP's specific semantics must be understood.

Example:

~~~text
scope=openid profile
max_age=300
prompt=login
~~~

`max_age` and `auth_time` are directly related: the RP can inspect the authentication timestamp asserted by the IdP. Never confuse `iat` (token issuance time) with `auth_time` (user authentication time).

## 12. Verify Claims Before Trusting Them

Claims in an ID token are trustworthy only after the RP verifies the token according to OIDC:

1. Obtain the issuer from trusted configuration or verified discovery; never take an arbitrary issuer from untrusted input.
2. Fetch signing keys from the JWKS endpoint belonging to the configured issuer, handling key rotation safely.
3. Verify the signature using an allowed algorithm and suitable key.
4. Match `iss` exactly.
5. Check `aud` contains the RP's client ID; check `azp` when OIDC rules require it.
6. Validate `exp`, `iat`, and time boundaries.
7. Match `nonce` if the request sent a nonce.
8. Validate token type/profile and application-required claims.
9. Only then create the authenticated principal and consume profile claims.

Never just Base64-decode the payload and trust the values. Never accept a token merely because it contains plausible `sub`/`email` claims.

### JWT Claims Are Not Secret Data

JWTs are usually signed only, not encrypted. Headers and payloads can be read by any party receiving the token. Never place passwords, private keys, client secrets, recovery codes, or unnecessary sensitive data inside an ID token.

If claim confidentiality is needed, use an appropriate encryption mechanism/profile and clearly define which RP is authorized to decrypt. Signatures protect integrity and issuing origin; they do not conceal contents.

## 13. Identity Mapping and Account Linking

The RP needs a stable key to recognize the same subject across logins:

~~~text
identity_key = issuer + subject

Example:
issuer  = https://identity.example.test
subject = 00u123example
~~~

Never use the following fields as the sole federation key:

- `email`: can change, be recycled, or collide across issuers.
- `preferred_username`: can change and is not necessarily unique.
- `name`: can collide and is unstable.
- `phone_number`: can change or be reassigned to someone else.

If supporting linking a local account to a new IdP, require the user to prove control over both the existing account and the linked account through a workflow with appropriate assurance. Never auto-merge merely because email addresses match.

### Pairwise Subject Identifiers

OIDC allows subject identifiers to be `public` or `pairwise` depending on configuration. Pairwise subjects can differ across sectors/clients to reduce the ability of RPs to correlate user activity with one another.

Consequences:

- The same person may have different `sub` values across two clients/sectors.
- An RP should not compare `sub` between two different clients to conclude they are the same person.
- If cross-application linking is needed, use an account-linking mechanism or organization-approved identifier, never guessing from public claims.

## 14. Custom Claims and Namespacing

An IdP or authorization server may issue custom claims to convey organizational attributes or custom context, for example:

~~~json
{
  "https://claims.example.test/tenant_id": "tenant-42",
  "https://claims.example.test/department": "finance",
  "https://claims.example.test/employee_type": "staff"
}
~~~

Use stable namespaces to avoid name collisions with standard claims or custom claims from third parties.

Before using a custom claim, determine:

- Who is the authoritative source of truth?
- How frequently is the claim updated and synchronized?
- Can the claim be missing, null, or have a different data type?
- Is the claim sensitive or does it contain PII?
- Is the RP using the claim for display, routing, or authorization decisions?
- When an attribute changes, how long do old tokens remain valid?

Never embed broad admin privileges in a claim simply to simplify code if roles can change rapidly or depend on resources. For sensitive permissions, consider server-side policy lookups or short token lifetimes.

## 15. Aggregated and Distributed Claims

OIDC supports advanced claim models:

- **Aggregated claims:** claims obtained from another source and included by the issuer in the response as data signed by that source, per the OIDC structure.
- **Distributed claims:** the response indicates an endpoint and reference info for the client to fetch claims from an external source.

These models are useful when a profile combines attributes from multiple sources, yet introduce additional trust boundaries:

- The RP must verify the claim source per the protocol structure.
- Distributed endpoints must be trusted and protected.
- Access tokens used to fetch claims must match the right audience/endpoint.
- SSRF must be mitigated and arbitrary claim URLs supplied by untrusted input must never be called.
- Fetch only needed claims, enforce timeouts, and handle data-source errors.

Never turn URLs in responses into arbitrary HTTP calls. Access only endpoints that are authenticated and permitted by policy.

## 16. Privacy and Data Minimization

Claims often contain personal data. Clients should request and store the minimum:

1. Request only scopes/claims needed for a specific feature.
2. Do not request `birthdate`, `address`, `phone`, or full `profile` just to get an email address.
3. Explain purpose and display clear consent.
4. Avoid storing profile claims longer than necessary; resynchronize when needed.
5. Never log full ID tokens/UserInfo responses in logs or analytics.
6. Restrict access to databases storing profiles and audit sensitive data access.
7. Handle deletion, correction, and retention per applicable privacy policies.
8. Never share claims across tenants or clients without a clear legal basis and purpose.

An IdP issuing a claim does not authorize the RP to use it for every purpose. Receiving data and processing data are two distinct responsibilities.

## 17. Claim Freshness and Stale Data

Claims in an ID token are a snapshot at issuance time. Some attributes change slowly, like names; others, like roles, employment status, tenant membership, or disabled account status, can change immediately afterward.

Strategies:

- Use the ID token to establish initial identity, not as a perpetual source of truth.
- For low-sensitivity attributes, cache with explicit TTLs.
- For sensitive permissions, check server-side state/policies.
- Use events/provisioning to update roles, with an emergency revocation path when synchronization lags.
- Bound local session lifetimes or require re-authentication when claims/authentication context become stale.
- Record synchronization timestamps and data sources for custom claims.

Never treat `email_verified` or group membership claims as immutable state. Policy must define the maximum acceptable staleness for each attribute.

## 18. Java/Spring: Reading Claims from an OIDC Principal

Spring Security supports OIDC Login and provides `OidcUser` after the token has been verified by the framework. Example:

~~~java
@Service
class OidcProfileMapper {

    UserProfile map(OidcUser oidcUser) {
        String subject = oidcUser.getSubject();
        String issuer = oidcUser.getIdToken()
            .getIssuer()
            .toString();

        String email = oidcUser.getEmail();
        Boolean emailVerified = oidcUser.getEmailVerified();
        String displayName = oidcUser.getFullName();

        return new UserProfile(
            issuer,
            subject,
            email,
            Boolean.TRUE.equals(emailVerified),
            displayName
        );
    }
}
~~~

This is a skeletal example; `UserProfile` is application-defined. `emailVerified` may be null/omitted; a missing claim must never be interpreted as `true`.

### Storing a Stable Federated Identity

~~~java
@Service
class FederatedAccountService {
    private final FederatedAccountRepository repository;

    FederatedAccountService(FederatedAccountRepository repository) {
        this.repository = repository;
    }

    Account resolve(OidcUser user) {
        String issuer = user.getIdToken()
            .getIssuer()
            .toString();
        String subject = user.getSubject();

        return repository.findByIssuerAndSubject(issuer, subject)
            .orElseThrow(UnknownFederatedIdentityException::new);
    }
}
~~~

Never automatically fall back to looking up an account by email if the `issuer`/`subject` pair does not exist. Enrollment or linking requires a separate flow that verifies control over the existing account and writes an audit log.

### Reading Authentication Context

~~~java
Instant authTime = oidcUser.getIdToken().getClaimAsInstant("auth_time");
String acr = oidcUser.getIdToken().getClaimAsString("acr");
List<String> amr = oidcUser.getIdToken().getClaimAsStringList("amr");
~~~

Claims may be absent or have different data types per profile. Perform null checks, verify semantics against the IdP contract, and never use arbitrary `acr`/`amr` names to claim compliance with a standard assurance level.

### UserInfo

~~~java
OidcUserInfo userInfo = oidcUser.getUserInfo();
if (userInfo != null) {
    String userInfoSubject = userInfo.getSubject();
    if (!oidcUser.getSubject().equals(userInfoSubject)) {
        throw new IllegalStateException("OIDC subject mismatch");
    }
}
~~~

Frameworks support calling UserInfo per client configuration. Applications must still handle endpoint errors, responses missing claims, and subject mismatches; never merge data if subjects do not match.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting claims before verifying ID token | Attacker can spoof issuer, subject, or role | Verify signature, `iss`, `aud`, `exp`, `nonce`, and profile |
| Using email as primary key | Incorrect account linking on email change/collision/reuse | Use `issuer + subject` pair |
| Using ID token to call APIs | Confuses authentication token with access token | Use access token with the right audience |
| Assuming `profile` scope guarantees all profile claims | Code breaks when claims are absent | Handle optional claims and policies |
| Treating `email_verified` as permanent | Trusts stale or reassigned email | Check timestamp, issuer policy, and re-verify when needed |
| Trusting `acr`/`amr` without a contract | Misjudges assurance / phishing resistance | Agree on semantics with IdP and test |
| Using stale role claims to grant perpetual access | Permissions remain unrevoked after org changes | Re-evaluate policy and limit freshness |
| Failing to match UserInfo `sub` | Mixes in another subject's profile | Enforce exact subject match |
| Logging full tokens/UserInfo | Leaks PII and credentials | Log minimal metadata, redact tokens |
| Requesting all claims needlessly | Over-collection and increased privacy liability | Data minimization and consent |
| Calling arbitrary distributed claim URLs | Risk of SSRF or token leakage | Call only trusted endpoints, verify host/audience |
| Treating pairwise `sub` as a global identifier | Wrong linking or failure to recognize same subject | Respect sector boundaries and dedicated linking flows |

## 20. OIDC Claims Testing Matrix

| Test | Expected Result |
|---|---|
| ID token has invalid signature | RP rejects |
| Issuer not in trusted configuration | RP rejects |
| Audience lacks client ID | RP rejects |
| Nonce does not match request | RP rejects |
| ID token expired | RP rejects |
| Token missing optional `name` claim | Application handles per policy without crashing |
| `email_verified` missing or null | Do not assume email is verified |
| Email changes between ID token and UserInfo | RP applies freshness rules; does not change identity key |
| UserInfo `sub` differs from ID token `sub` | RP refuses to merge responses |
| Same email from two issuers | Do not auto-link accounts |
| Same `sub` from two issuers | Create two separate federated identities |
| Pairwise `sub` differs across two clients | Do not infer they are two different people or the same person |
| `auth_time` too old for sensitive action | Require re-authentication/step-up |
| `acr` not on allowlist | Do not treat as sufficient assurance |
| `amr` contains unknown value | Do not infer MFA/phishing-resistance level |
| Custom role claim altered | Permissions checked against trusted source/policy |
| JWT payload tampered with invalid signature | RP rejects |
| UserInfo endpoint error | Do not fabricate claims or skip verification |
| Distributed claim points to untrusted host | RP does not call that endpoint |
| ID token sent to resource API | API rejects token with wrong purpose/audience |
| Claims request marked `essential` but IdP omits claim | Client handles missing data/error per use case |
| Logs during callback | Contain no ID token, access token, or unnecessary PII |

Test using simulated issuers, clients, and users in a test environment. Never use real users' ID tokens, emails, phone numbers, or profile claims in public fixtures.

## 21. Analysis Scenarios

### Scenario A: Two Issuers Sharing the Same Email

An application already has a local account for `an@example.test`. A partner IdP issues an ID token with the same email and `email_verified=true`. The RP automatically links the two accounts.

**Analysis:** Email is insufficient to identify the same subject across two issuers. The RP must use `issuer + subject` and require a linking workflow that verifies control over the local account.

### Scenario B: Stale Role Claim Still Inside Token

An employee is removed from the Finance group, yet an old ID token still contains custom claims `department=finance` and `role=FINANCE_ADMIN`.

**Analysis:** Claims are snapshots at issuance time. For sensitive financial actions, the RP needs to check current permissions in a policy store or enforce short token/session lifetimes and synchronized revocation.

### Scenario C: UserInfo Subject Mismatch

The RP obtains An's access token, but the UserInfo response returns Bình's `sub` due to misconfigured endpoints or token mapping.

**Analysis:** Do not merge claims. Reject the response, log an incident/configuration error, and inspect issuer, audience, token, and endpoint configuration.

### Scenario D: RP Misinterprets `acr`

The IdP issues `acr` with an internal value containing the word `high`. The RP assumes it represents phishing-resistant MFA without documentation of semantics.

**Analysis:** String names do not prove assurance. The RP and IdP must agree on profile, methods, freshness requirements, and verification criteria; otherwise, the RP must request a defined context or deny the operation.

### Scenario E: Application Requests Excessive Profile Data

An application only needs a user's contact email, yet requests `profile`, `address`, `phone`, and `birthdate`.

**Analysis:** Requests exceed purpose. Reduce scopes/claims to what is necessary, explain consent, and avoid storing data that serves no functional need.

## 22. Design and Operations Process

Before using claims in an application, determine:

1. Which claims are needed for login, profile, routing, or authorization?
2. Does each claim come from the ID token, UserInfo, or a custom source?
3. Are the issuer and claim semantics documented?
4. How does the RP verify signature, issuer, audience, expiration, `nonce`, and token profile?
5. Is UserInfo `sub` matched against ID token `sub`?
6. Does the identity key use the `issuer + subject` pair?
7. Which claims can change, and what is the maximum acceptable staleness?
8. Do custom role/group claims have an authoritative source, versioning, and a revocation path?
9. Under what contract are `auth_time`, `acr`, and `amr` interpreted?
10. Are scopes and claims requests minimized, and is consent clear?
11. Is PII restricted in logs, caches, databases, and analytics?
12. Are pairwise subjects, account linking, and distributed claims handled within proper trust boundaries?
13. When the IdP or UserInfo fails, does the application have a safe fallback?
14. Are missing, mistyped, stale, wrong-issuer, and subject-mismatched claims tested?

## 23. Key Takeaways

- **A claim is an issuer's assertion** about a subject or authentication context; trust it only after verifying the source and protocol.
- **ID tokens, access tokens, and UserInfo serve different purposes.** Never use an ID token in place of an access token to call APIs.
- **Issuer + subject is the stable federated identifier.** Emails, names, and usernames can change or collide.
- **Scopes request groups of claims without guaranteeing every claim appears.** IdP consent, data availability, and policy still govern issuance.
- **`auth_time`, `acr`, and `amr` require agreed semantics.** Never infer MFA or phishing resistance from a claim string alone.
- **UserInfo `sub` must match ID token `sub`.** Never mix data from two subjects.
- **Claims can go stale.** Sensitive roles, groups, and employment states require freshness checks or server-side policies.
- **Custom claims need namespaces, owners, and lifecycles.** Never turn stale claims into permanent permissions.
- **Data minimization is a design requirement.** Request, store, and share only the data needed for defined purposes.

Claims form a data contract between the OpenID Provider and the Relying Party. When the RP understands the exact source, semantics, timestamp, and scope of each claim, the application can build a trustworthy identity context without confusing profile data with authentication proof or access rights.
