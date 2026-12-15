# Federation Assurance: Trust Levels in Federated Authentication

> **Chapter:** Assurance Levels  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** studies authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson explains how an application places trust in authentication results supplied by another identity system, how to quantify the risks of a **federated identity transaction**, and what controls prevent phishing, replay, assertion injection, or session abuse.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **identity federation**, the roles of the **Identity Provider (IdP)**, **Relying Party (RP)**, logging-in principal, and the basis for establishing trust relationships.
2. Distinguish **Identity Assurance Level (IAL)**, **Authenticator Assurance Level (AAL)**, and **Federation Assurance Level (FAL)**; understand why they evaluate different risks.
3. Describe assertions, subject identifiers, sessions, and flows conveying authentication results via OIDC or SAML.
4. Analyze controls against forgery, substitution, replay, assertion injection, RP confusion, issuer confusion, and mislinked accounts.
5. Understand the general meaning of FAL1/FAL2/FAL3 and how to select assurance requirements based on specific transactions, without confusing a technical configuration with certification at a given FAL level.
6. Design and test federated authentication flows with clear trust boundaries, authorization checks, and identity lifecycle management.

## 2. What Is Federation, and Why Evaluate Its Assurance?

**Identity federation** is a model in which an application (**RP**) receives and uses identity information or authentication events from another party (**IdP**) based on a trust agreement and protocol. The RP does not necessarily check the user's password, passkey, or MFA directly; the IdP performs authentication and provides an **assertion** or protocol messages that the RP verifies.

For example: employee An logs into a work management application using the company's identity system. The work management app does not receive An's corporate password. Instead, the app redirects An to the IdP, the IdP verifies the login method, and the app processes the returned result via the OIDC protocol. After valid verification, the app can create its own session for An.

This model reduces the need to issue separate passwords per application, yet introduces **new trust boundaries**:

- The RP must determine **which IdPs are permitted to make statements about users**.
- The RP must know **whether the message was truly issued by that IdP, intended for this RP, and still valid**.
- The RP must correlate the received message with a **login request initiated by the RP itself**, avoiding acceptance of an assertion injected from another flow.
- The RP must identify **which subject** at the IdP maps to **which internal account**.
- The RP must understand whether **the authentication strength at the IdP** meets its risk requirements.
- The RP must still verify **authorization** for the current action and resource.

**Federation assurance** evaluates the degree of confidence in the very act of transmitting and consuming identity/authentication results **across the IdP → RP boundary**. An IdP with strong authentication mechanisms can still cause erroneous logins if the RP accepts assertions for the wrong audience, skips checking the issuer, or merges the wrong account.

## 3. Components and Trust Boundaries

| Component | Role | Key Security Question |
|---|---|---|
| **Subscriber / user** | Person or entity whose identity is managed by the IdP | Do they control the proper authenticator/credential? |
| **Identity Provider (IdP)** | Authenticates users and issues federated information per protocol | Is the IdP trustworthy and using proper keys and policies? |
| **Relying Party (RP)** | Application receiving results from the IdP, creating sessions, and serving users | Does the RP verify messages, map accounts, and check permissions properly? |
| **Assertion** | Statement about a subject, potentially including authentication time, methods, or context | Is the assertion protected against forgery, substitution, replay, and misuse by wrong recipients? |
| **Federation protocol** | Conventions for redirects, message exchange, and verification among parties | Is the flow bound to the right request and are transfer points protected? |
| **Federation trust agreement** | Policy and technical agreement between IdP and RP | Who is responsible for checking what, what data is trusted, and how revocation works during incidents? |
| **Local account and session** | RP account/session used after accepting an assertion | Does mapping and session management prevent account takeover and privilege escalation? |
| **Policy enforcement** | Permit/deny decisions for operations and resources | Is the linked principal allowed to perform this action in this tenant? |

In **OpenID Connect (OIDC)**, the RP is commonly called the *client*, and the IdP corresponds to the *OpenID Provider (OP)*. In **SAML**, the terms are usually *Identity Provider* and *Service Provider (SP)*; the SP plays a role close to the RP. Both protocols differ in representation and sequence, yet both require trust relationship controls.

**Distinguishing what is asserted from what is inferred:**

- The IdP asserts "subject X underwent an authentication event under conditions Y" within the IdP and protocol scope.
- The RP verifies "this assertion came from a trusted IdP, is intended for me, and corresponds to the current transaction."
- Only then does the RP map "X at this IdP corresponds to internal account A."
- The RP subsequently evaluates "Does A have permission to perform action Z on resource R?"

Do not collapse these four decisions into a single condition of "token exists."

## 4. Three Axes: IAL, AAL, and FAL

In the **NIST SP 800-63** digital identity guidelines family, three assurance aspects are typically considered separately:

| Axis | What Does It Evaluate? | Example Question | Typical Failure if Missing |
|---|---|---|---|
| **IAL — Identity Assurance Level** | Assurance of the process vetting/binding an identity to a subject | To what degree was this person verified to match a real-world identity record? | The system properly authenticates an account impersonating a real identity |
| **AAL — Authenticator Assurance Level** | Assurance that the person logging in controls the account's authenticator | Which method was used to log in; how well does it resist phishing, replay, and credential compromise? | Attacker uses a leaked password or phished OTP |
| **FAL — Federation Assurance Level** | Assurance of the transaction conveying authentication/identity results from IdP to RP | Does the RP prevent forgery and misuse of assertions, ensure the right recipient, and bind to the right transaction? | Assertion is injected, replayed, sent to the wrong RP, or attached to another session |

### Examples to Avoid Confusing the Three Axes

An employee had their identity verified by the company via HR onboarding (IAL at an appropriate level) and logged into the IdP with a phishing-resistant passkey (AAL per specific method and configuration), yet the RP application accepts any ID token without checking **audience**. The flaw at the RP is a **federation risk** despite a very strong authentication method.

Conversely, if the RP thoroughly validates federated messages but the IdP only checks a weak stolen password, the federation channel may be well protected yet **AAL or authentication policy fails to meet the transaction's requirements**.

**IAL, AAL, and FAL do not add up to a simple "total score."** A system must choose requirements for each axis based on user type, impact of abuse, data handled, and the applicable standard/edition.

### Authentication Differs from Authorization

Even when all three assurance aspects satisfy policy, **authorization** remains a separate decision: a valid employee account may still not view colleagues' salary records, edit admin privileges, or access documents in another tenant.

## 5. Understanding FAL1, FAL2, and FAL3 in Principle

Across editions of NIST SP 800-63C, **FAL** is tiered to describe protective strength when an RP relies on federation results. Actual classification, mandatory requirements, and verification methods must follow the **exact edition and protocol profile applied by the organization**; one cannot infer FAL merely from seeing a signed JWT, using TLS, or enabling PKCE.

| Conceptual Level | Risk Objective | Mental Model of Protection |
|---|---|---|
| **FAL1** | Protects federation transactions at a baseline level | Assertions/tokens must be verified by the RP for proper source, recipient, validity, and usage flow; required protocol protections remain mandatory |
| **FAL2** | Increases protection against assertion exposure, substitution, or injection per the applied profile | Adds stronger controls on how assertions are transmitted and bound to the transaction; may include message confidentiality protection and assertion injection defenses per edition rules |
| **FAL3** | Very high assurance that an assertion cannot be successfully used by a party lacking control of related cryptographic proof | Cryptographic binding mechanisms and proof of control over a subscriber key/device at the RP per the applied profile; focuses on preventing assertion theft or relay |

**Normative note:** the table above explains risk direction, **not** a NIST compliance audit checklist. Specific editions and profiles may differ on encryption, assertion injection, proof-of-possession, subscriber-controlled keys, mandatory components, or exceptions. When documenting compliance, cite the exact document, version, clauses, and implementation evidence; do not label "FAL2" or "FAL3" based on a single feature.

### Three Questions When Choosing a FAL Level

1. **What is the consequence if the RP accepts the wrong assertion?** Logging into an internal news portal differs from approving money transfers, accessing health data, or system administration privileges.
2. **What is the realistic attack model?** Can an attacker hijack a browser, capture assertions, control another client, alter redirects, use untrusted networks, or impersonate an IdP?
3. **What does the RP actually verify?** Are there valid controls for issuer, audience, transaction binding, replay resistance, and assertion protection at the required level?

The FAL level should be chosen **before** labeling the protocol deployment; assurance requirements must be verified from design through operation, not only in initial configuration.

## 6. Assertions, Tokens, and Evidence to Understand Properly

In OIDC, an **ID token** is typically a JWT containing information about the authentication event and subject intended for the **RP/client**. In SAML, a **SAML assertion** is a structured document providing statements about the subject and authentication context. Assertions differ in format yet are equally sensitive to out-of-context usage.

| Field/Concept | Practical Meaning | Mistake to Avoid |
|---|---|---|
| **Issuer (`iss`)** | Issuing party and identifier namespace | Accepting any issuer or mapping a subject from one IdP onto another |
| **Subject (`sub`) / `NameID`** | Subject identifier per IdP and profile rules | Using email, display name, or bare `sub` as a universal key across all IdPs |
| **Audience (`aud`)** | Intended recipient designated for the message | Using an ID token issued for app A to log into app B |
| **Expiration / validity** | Valid time interval | Accepting expired tokens/assertions |
| **Nonce / request correlation** | Binds the response to the appropriate login transaction per profile | Accepting unsolicited responses injected from another session |
| **Signature / validation key** | Verifies issuer and integrity per profile | Only decoding the payload, trusting a key self-referenced inside the token without checking trusted sources |
| **Encryption / confidentiality** | Protects assertion contents if required by profile | Thinking encryption replaces checking signature, issuer, or audience |
| **Authentication context** | Info on how/how recently authentication happened at the IdP | Assuming an arbitrary `acr`/`amr` string satisfies the desired AAL |
| **Binding / proof of possession** | Proves the presenter controls the associated key when required by profile | Treating a bearer assertion as proof that cannot be reused by someone else |

A **bearer assertion/token** is a form that whoever possesses the value can use under permitted conditions. Therefore, exposure creates risk if replay resistance, time limits, transaction binding, or other controls are insufficient.

**Proof-of-possession (PoP)** adds a requirement to prove key control rather than merely presenting a string value. However, PoP in a type of access token between client and API **does not automatically prove** that the federated login flow achieved FAL3; one must examine the exact standard, verification point, and which principal controls the key.

### ID Token Differs from OAuth Access Token

- **ID token** is consumed by the RP/client to receive OIDC statements about the authentication result and subject.
- **Access token** is verified by a resource server/API to handle resource access per authorization scopes and applied policies.
- **Refresh token** serves to re-issue tokens under issuance and lifecycle rules; it is not identity proof to send to arbitrary APIs.

Do not place an ID token into an API's `Authorization` header merely because it is a signed JWT; APIs need an **access token** with the right issuer, audience, expiration, permissions, and usage constraints.

## 7. OIDC Authorization Code Flow: Boundaries to Protect

The diagram below depicts federated login using **OIDC Authorization Code Flow with PKCE** at a conceptual level:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant RP as RP - Application
    participant IdP as IdP - OpenID Provider
    participant Store as Identity Link Store
    participant Policy as Authorization Check

    User->>Browser: Selects enterprise login
    Browser->>RP: Initiates login
    RP->>RP: Generates state, nonce, PKCE, and temp transaction
    RP-->>Browser: Redirects to the right IdP
    Browser->>IdP: Authorization request with client and redirect URI
    IdP->>IdP: Authenticates user and applies IdP policy
    IdP-->>Browser: Authorization response containing code and state
    Browser->>RP: Callback with code and state
    RP->>RP: Checks state, matching request, and redirect/correlation
    RP->>IdP: Exchanges code at token endpoint with PKCE and client auth if needed
    IdP-->>RP: ID token and protocol tokens
    RP->>RP: Verifies token, issuer, audience, expiry, nonce, policy
    RP->>Store: Lookup (verified issuer, subject)
    Store-->>RP: Valid local account
    RP->>RP: Creates securely protected app session
    Browser->>RP: Requests action with RP session
    RP->>Policy: Principal, action, resource, tenant, and context
    Policy-->>RP: Permit or Deny
    RP-->>Browser: Result according to permissions
~~~

Steps may vary by client type and profile. Protecting **state** ties the response to the login request and prevents CSRF in the flow; **nonce** binds the ID token to the transaction as prescribed; **PKCE** binds code exchange to the proper initiator. They complement one another and do not replace checking issuer, audience, signature, or session management.

Production systems should rely on standards-compliant, properly configured OIDC libraries rather than assembling redirect/token flows from manual URL strings.

### Key Rules at the RP

1. **Trust only IdPs on the allowlist** for that app/tenant; fetch metadata and verification keys from sources where trust has been established.
2. **Use registered redirect URIs with strict matching**; do not let an external parameter arbitrarily decide where codes/tokens are sent.
3. **Bind responses to RP-initiated transactions:** `state`, `nonce`, PKCE, and profile checks, while preventing callback replay.
4. **Verify ID tokens with proper configuration:** algorithm/signature, issuer, audience, expiration, `nonce` when needed, and additional claims/checks per profile.
5. **Do not let tokens choose their own trusted keys:** avoid key confusion, algorithm confusion, trusting key URLs inside tokens from unauthorized sources, or accepting empty signatures.
6. **Map identities by source:** the `(issuer, subject)` pair is the trusted starting point after verification; a clear account-linking workflow is required.
7. **Create a secure, policy-independent RP session:** proper cookies, anti-fixation, timeouts, CSRF protection when using cookies, and revocation when needed.
8. **Check authorization on every action/resource:** a valid token is not default permission over all data.

## 8. SAML and Corresponding Points

With SAML, the RP/SP must verify according to the profile and binding in use. For Web Browser SSO, for example, check:

- Signatures over the exact trusted message/assertion element; configure XML Signature verification securely to prevent **XML signature wrapping**.
- **Issuer** belongs to an allowed IdP, certificate/key matches the configured set, and key rotation is handled procedurally.
- **AudienceRestriction**, **Recipient**, **Destination**, time conditions (**NotBefore / NotOnOrAfter**), and **SubjectConfirmationData** match the intended recipient and request.
- **InResponseTo** matches a prior login request in an SP-initiated flow, or enforce strict separate policy if IdP-initiated flows are allowed.
- Assertion IDs/message IDs are not accepted repeatedly outside rules; short lifetimes and anti-replay caches when needed.
- Subject/`NameID` maps to the right account and right tenant; do not blindly trust un-namespaced email/`NameID`.

**Note:** not all SAML systems use the same binding and request model. Calling something "signed SAML" does not prove all the above conditions were thoroughly checked.

## 9. Authentication Context: How Does the RP Know How Strongly the User Authenticated?

The RP may need to know that the IdP used a sufficiently strong method, especially when users access admin functions, change authenticators, or approve high-value transactions.

In OIDC, common claims include:

| Claim | General Interpretation | Limitations |
|---|---|---|
| **auth_time** | Timestamp when the user's authentication event occurred | Does not by itself prove a strong method; the RP must know acceptable freshness |
| **acr** | Value indicating authentication context/class per system or IdP contract | The `acr` string must have an **agreed definition between both parties**; do not infer a specific AAL from its name |
| **amr** | Information about methods used in authentication | Method list does not by itself prove phishing-resistance effectiveness, implementation, or AAL compliance |
| **max_age** (in request) | RP requests age limit on authentication at the OP | Must verify the returned result meets it and check `auth_time` rules |
| **prompt / request conditions** | Hints or constraints on user interaction per profile | Requesting a parameter should not be treated as a guarantee the IdP fulfilled it without appropriate evidence |

For example: the RP requires a recent authentication step before adding an account recovery method. The RP can ask the IdP to reauthenticate and check **auth_time** along with agreed policy. An SSO login hours earlier is not necessarily sufficient for a sensitive task, even if the RP session is still alive.

**Phishing-resistant passkey/WebAuthn is a property of the authentication method and context**, part of AAL evaluation and specific requirements; it does not by itself prove the whole IdP → RP transaction achieves high FAL. Conversely, secure federation does not fix an IdP accepting phished credentials.

## 10. Characteristic Federation Flaws and Attacks

| Scenario | Failure Mechanism | Core Mitigation |
|---|---|---|
| **Assertion/token substitution** | Substituting another user's/flow's assertion into the current callback | Check `state`, `nonce`, request correlation, audience, issuer, and timestamps |
| **Assertion replay** | Reusing an exposed message | Short lifetime, transaction binding, anti-replay cache, and PoP controls per profile |
| **Assertion injection / login CSRF** | Injecting a valid auth result from a transaction initiated by someone else | RP-initiated flow with strong correlation; restrict unsolicited assertions |
| **IdP mix-up** | RP processes a response from IdP A as if from IdP B | Bind chosen issuer to the transaction, verify issuer in response/token, use protocol mix-up defenses |
| **Audience confusion** | Another RP's ID token is used as a login ticket | Check audience and related requirements when multiple audiences exist |
| **Redirect URI / open redirect abuse** | Code or secret messages diverted to attacker-controlled destination | Registered redirect URIs, exact matching, limit open redirects, PKCE, and client authentication |
| **Token/key validation flaw** | Trusting a JWT just because it parses, or trusting keys from arbitrary sources | Whitelist appropriate algorithms, fetch keys from trusted metadata, and verify signatures/claims |
| **SAML XML signature wrapping** | Valid signature on an element different from the assertion read by the application | Safe SAML libraries; process only signed elements, schema/profile, and references |
| **Account linking takeover** | Auto-merging two identities due to matching email | Use `issuer+subject` namespaces and verification of control before linking |
| **Session fixation/hijack at RP** | Valid assertion yet RP session is fixed or stolen | Rotate session at login, secure cookies, timeouts, CSRF, and device protection when needed |
| **Over-trusting `acr`/`amr`** | Treating arbitrary claim strings as compliant phishing-resistant MFA | Clear assurance contract, check claims issued by trusted IdP, and audit methods |
| **Confused deputy via service federation** | Broadly privileged service uses user assertion in the wrong context | Distinguish actor/service principal/delegation and scope permissions by audience and resource |

### Why Is a Digital Signature Not Enough?

An ID token has a valid signature from the IdP, yet was issued for application B. If application A ignores `audience`, A may wrongly accept the token. A signature only proves integrity and origin **under the trusted key**; it does not prove the token was meant for A or tied to the exact request A initiated.

Similarly, an ID token with the right issuer and audience still needs proper flow binding to a specific login transaction; skipping `state`/`nonce` and flow conditions can cause session confusion or assertion injection.

## 11. Identity and Principal Linking at the RP

A system with multiple IdPs should treat external identity as a value identified by at least:

~~~text
external_identity = (verified_issuer, verified_subject)
local_account     = linkTable.lookup(external_identity)
~~~

Two issuers can assign the **exact same subject value** to two different principals. In OIDC, subjects may also be sector-specific **pairwise identifiers** to reduce cross-application correlation.

Example:

| Verified Issuer | Subject | Internal Account | Rule |
|---|---|---|---|
| `https://id.company.example` | `emp-028` | `A-100` | Linked via enterprise workflow |
| `https://login.partner.example` | `emp-028` | `B-204` | **Do not** auto-merge into `A-100` even though subject matches |
| `https://login.partner.example` | `contractor-77` | `A-100` | Valid only if user proved control over both identities and policy permits |

Emails, phone numbers, or display names can change, be recycled, or remain unverified. An **email_verified** claim within one IdP's context does not by itself prove that accounts at two issuers belong to the same person. Account linking, recovery, and changing IdPs require identity/principal verification proportional to risk.

### Lifecycle Must Be Accounted For

- **Provisioning and onboarding:** who may create a new RP account, who may self-link an IdP, who may be invited into a tenant?
- **When the IdP disables an account:** how does the RP find out? Do existing RP sessions continue or require revocation?
- **When a user loses permissions:** how are roles, tenant memberships, and permissions at the RP refreshed?
- **When the IdP rotates keys:** how does the RP fetch metadata/JWKS from a trusted source and update keys safely?
- **When the IdP has an outage:** does the RP have a sufficiently secure recovery path without creating parallel accounts or allowing MFA bypass?
- **When the user requests logout:** does logging out of the IdP automatically end the RP session? Do not assume yes; design front-channel/back-channel logout or equivalent mechanisms if required.

Federation is an **actively operating trust relationship**, not a one-time redirect setup.

## 12. Illustrative Implementation: Java Application Using OIDC

With Spring Security, the RP should use built-in OIDC client components, configure trusted issuers/registrations, and let the framework verify the flow. The illustrative configuration below permits only public login routes, while the application requires an authenticated principal to access data:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(routes -> routes
            .requestMatchers("/login/**", "/oauth2/**").permitAll()
            .anyRequest().authenticated())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
~~~

For the example to work properly, the application requires the OAuth2 Client dependency, properly registered client registration and issuer URI, redirect URIs registered accurately at the IdP, secure secret management, and proper session/CSRF/cookie configuration. PKCE, `nonce`, `state`, and token validation details must follow the actual flow/profile; do not use a short configuration snippet as proof the system achieves a specific FAL.

After the framework verifies login, the authenticated identity can be retrieved and mapped to an internal account:

~~~java
@GetMapping("/api/me")
AccountProfile me(@AuthenticationPrincipal OidcUser principal) {
    String issuer = principal.getIdToken().getIssuer().toString();
    String subject = principal.getSubject();

    // Look up by (issuer, subject), not by self-asserted email.
    Account account = accounts.findByExternalIdentity(issuer, subject)
        .orElseThrow(() ->
            new AccessDeniedException("No linked account"));

    // Verify account is active and permitted in tenant.
    if (!account.isActive()) {
        throw new AccessDeniedException("Account disabled");
    }
    return AccountProfile.from(account);
}
~~~

**This is illustrative code:** `Account`, `AccountProfile`, repositories, and exception handling are defined by the application. Do not read `issuer`/`subject` directly from request bodies or client-sent headers. Another authorization layer must still check object access permissions, especially in multi-tenant applications or with administrative privileges.

### Pseudocode for Checking Assurance Context

~~~text
verifiedLogin = protocolAdapter.verify(callback, pendingLogin)
assert verifiedLogin.issuer in configuredTrustedIssuers
account = identityLink.lookup(verifiedLogin.issuer,
                              verifiedLogin.subject)
require account.active

if action.requiresRecentStrongAuthentication:
    require trustedAssuranceContract.isSatisfied(
        verifiedLogin.authenticationContext,
        policy.requiredFreshness,
        policy.requiredAuthenticationStrength)

authorize(account, action, resource, activeTenant)
~~~

The **verifiedLogin** object is created only after the adapter performs all mandatory protocol/profile checks, and **trustedAssuranceContract** is meaningful only when RP and IdP agree precisely on claim semantics. Do not treat a claim name or lone `acr` string as assurance certification.

## 13. Selecting Federation Assurance by Business Need

Start from the **impact if a federation transaction is forged or abused**, then determine separate authentication and permission requirements.

| Scenario | Illustrative Risk Level | Additional Concerns Beyond the Federation Flow |
|---|---|---|
| SSO into general learning document library | Low to medium depending on data | Session management, document authorization, token exposure prevention, and phishing risk |
| Tenant administrator login | High | Appropriate AAL, reauthentication, tenant boundaries, logging, and revocation policy |
| Viewing HR/financial data | High | Identification-required IAL, sensitive data handling, role/object authorization |
| Approving high-value transactions | Very high | Strong/recent authentication evidence, transaction binding, business approval controls |
| Linking a new IdP to an existing account | High | Proving control over both identities, preventing account takeover, change notifications |
| Onboarding contractors from a partner IdP | Medium to high | Checking issuer and tenant, account lifecycle limits, least privilege, automatic revocation |

**Do not assign FAL from this risk table:** the same business function can have different legal, organizational, and threat-model requirements. The right process is defining the target assurance outcome, choosing the applicable **standard edition/profile**, and verifying capabilities across the IdP, RP, and operational contract.

A useful selection checklist:

1. Which IdPs does the RP trust, and what are the criteria for onboarding/removal from the list?
2. Which IAL and AAL does the RP require for this account type or operation?
3. Does the federation process provide appropriate protection against assertion injection, replay, mix-up, and token theft?
4. If a high FAL is desired, are assertion/key binding and hardware mechanisms actually **verified by the necessary party** per the applicable standard?
5. Who operates keys, metadata, certificates, and incident detection between IdP/RP?
6. How do RP accounts, sessions, tenant memberships, and permissions handle changes or revocation?
7. Are design records, configuration evidence, tests, and monitoring sufficient to substantiate the claimed level?

## 14. Scenarios for Analysis

### Scenario A: SSO with Passkey, Yet RP Skips Audience

Employee An authenticates with a phishing-resistant passkey at the IdP. An ID token is issued for app A, yet app B accepts that token because the signature is valid and the issuer matches.

**Analysis:** the weakness lies in **federation token validation**; B must check that audience matches B, intended usage, validity, and all flow protections. An's AAL at the IdP does not erase this flaw.

### Scenario B: Same Email, Different Issuer

A contractor uses a partner IdP and has an email matching a former employee record in the RP. The RP auto-merges the two accounts, granting the former employee's permissions to the contractor.

**Analysis:** **identity linking/provisioning** flaw. The RP must use verified `issuer + subject` and a verified linking workflow; do not treat email as a globally trusted key.

### Scenario C: Session Transfer from IdP to RP

An logged into the IdP in the morning, then logs into the RP in the afternoon of the same day via a still-valid SSO session. An requests to add an account recovery method.

**Analysis:** the RP must enforce policy on **authentication freshness and strength**. It may require reauthentication or step-up and inspect the appropriate result; a valid assertion does not mean MFA was just re-executed.

### Scenario D: IdP Revokes User, RP Keeps Session

The enterprise locks An's account at the IdP, yet An's session at an RP remains valid for several hours.

**Analysis:** session lifecycle and revocation/state-sync signals across systems must be designed. Initial login protocol alone does not guarantee every RP logs out immediately.

### Scenario E: Injecting Another Person's Valid Assertion

An attacker initiates login using their own account, then manages to send the callback result to the victim's browser. The RP skips checking `state` and transaction context.

**Analysis:** this is a type of **login CSRF/assertion injection**; if successful, the victim may use the app within a session bound to the attacker's account, leaking data entered by the victim or causing misattribution. The RP must bind results to the right login transaction, handle callbacks safely, and prevent message reuse.

## 15. Federation Assurance Test Matrix

| Test | Expected Outcome |
|---|---|
| Valid token whose **issuer** is not a trusted IdP | Reject |
| Properly signed token whose **audience** is another RP | Reject |
| Expired or not-yet-valid token | Reject per time rules |
| Wrong `state`, missing `state`, or no pending login transaction | Do not establish login session |
| `nonce` in ID token does not match created request when profile applies | Reject |
| Authorization code reused or exchanged by party lacking PKCE verifier | Do not accept unauthorized login result |
| Token self-specifying key/algorithm outside trusted configuration | Reject |
| Two IdPs share the same `subject` string | Do not auto-merge into one account |
| Matching email across two IdPs or changed email | Do not auto-link accounts |
| SAML assertion with wrong `audience`, `recipient`, `destination`, or `InResponseTo` | Reject per binding/profile |
| SAML assertion copied/replayed under invalid conditions | Do not establish extra unauthorized session |
| IdP returns `acr`/`amr` failing the operation's assurance contract | Require step-up or deny sensitive operation |
| Valid ID token yet RP account is disabled | Do not grant access |
| User in tenant T1 calls T2 resource | AuthZ check rejects despite valid SSO |
| Logout or revocation at IdP | RP session behaves per designed policy/integration capability |
| Routine IdP signing key rotation | RP continues verifying new key from trusted source, does not auto-accept unknown keys |

Testing should use **mock identity providers and test tokens/assertions** in a test environment to generate issuer, audience, nonce, timing, and signature cases. Avoid testing by capturing or replaying real user tokens.

## 16. Self-Check Questions

**Question 1.** An IdP requires a phishing-resistant passkey. Why does the RP still need to verify FAL?

*Answer:* Passkeys pertain to authentication assurance at the IdP (AAL). FAL pertains to conveying and accepting the result at the RP. If the RP skips checking issuer, audience, transaction binding, or assertion validity, a strong authentication result can still be misused.

**Question 2.** Can one assert "using OIDC Authorization Code + PKCE is FAL2"?

*Answer:* No. Those are useful design components, yet achieving a FAL requires meeting all requirements of the applicable standard edition/profile and having matching implementation evidence.

**Question 3.** Two IdPs issue the same `subject` value; may the RP treat them as the same user?

*Answer:* No. External identities typically require a `(issuer, subject)` namespace. Linking two identities to the same internal account requires separate policy and verification steps.

**Question 4.** An ID token has a valid signature and right audience. Can the RP skip `state`/`nonce`?

*Answer:* Not automatically. The RP must still check defenses against CSRF, injection, mix-up, and bind responses to the original transaction per protocol/profile. Signature and audience do not replace correlation.

**Question 5.** Does federation assurance determine permission to read an invoice?

*Answer:* No. Federation ensures the RP receives the right identity/authentication result; permission to read an invoice is decided by authorization based on account, action, object, tenant, and business policy.

## 17. Key Takeaways

- **Federation assurance protects the IdP → RP boundary:** the RP should trust assertions only when from the right source, for the right recipient, in the right transaction, and satisfying applicable protocol/regulatory conditions.
- **IAL, AAL, and FAL are distinct assurance axes.** Strong authentication at the IdP does not fix faulty assertion acceptance at the RP; secure federation does not by itself verify real-world identity or grant data permissions.
- **FAL1/FAL2/FAL3 must be understood and evaluated per a specific standard edition/profile.** Never self-assign a FAL merely from using JWT, TLS, encryption, PKCE, or digital signatures.
- **OIDC and SAML both require message and transaction controls:** issuer, audience, validity, signature/keys, replay resistance, correlation, and subject mapping.
- **External identities are mapped by verified issuer and subject**, not auto-linked solely by email, display name, or un-namespaced subject values.
- **RP sessions, account lifecycle, and authorization still require separate management:** successful login guarantees neither permissions, instant revocation sync, nor sufficiently fresh authentication for every operation.
- **Design by threat model and test evidence**, especially for login CSRF, assertion injection, mix-up, token theft, cross-tenant access, and account recovery.

Mastering federation assurance enables systems to harness the benefits of SSO while controlling trust across organizations and services: who authenticates, who makes identity statements, who verifies statements, and who is responsible for authorizing requests once inside the application.
