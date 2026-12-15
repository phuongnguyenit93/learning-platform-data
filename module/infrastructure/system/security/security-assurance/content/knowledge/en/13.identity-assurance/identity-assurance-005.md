# Federation in Identity Assurance

## 1. Why do systems need Federation?

A SaaS platform serving hundreds of enterprises typically does not want to issue separate passwords for every customer employee. Instead, customers log in using their existing enterprise identity system; the SaaS provider receives an authentication message from that system and creates an access session within its own application. This approach supports **Single Sign-On (SSO)** and reduces the cost of managing multiple login accounts, while simultaneously creating a **cross-organizational trust relationship** that must be designed and verified.

**Identity federation** means a system or organization **relies on identity information, authentication events, or attributes confirmed by another party**, based on established trust agreements and protocols. In user contexts, the party providing authentication is typically called the **Identity Provider (IdP)**; the application receiving and relying on the result is called the **Relying Party (RP)** or **Service Provider (SP)** depending on the protocol.

For example: an accounting employee at Enterprise A logs into the Invoice SaaS application using Enterprise A's IdP. The SaaS does not verify the employee's password directly; it must **verify that the assertion/token originates from a trusted IdP, is intended for the exact application, remains valid, and corresponds to the exact login transaction**.

Federation solves several challenges:

- Reusing authentication mechanisms and personnel lifecycles at the organization that owns the identity.
- Allowing partners or customers to log in with their own IdPs, avoiding excessive issuance of local credentials.
- Centralizing certain authentication policies such as MFA, device conditions, or risk management at the IdP.
- Reducing login friction and supporting scalable B2B/B2E models.
- Providing a **controlled way to convey identity attributes** across trust domains.

However, Federation **does not automatically make an application secure**: valid tokens can still be accepted for the wrong audience, assigned to the wrong tenant, linked to the wrong account, mapped to excessive privileges, or persist in long-lived app sessions after the IdP has locked the user.

In the **Identity assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is evidence-based assessment that a system meets security objectives—from risks, requirements, and controls to testing, auditing, detection, and remediation. For Federation, the core question is not merely **"Does SSO login work?"** but **"Are trust relationships accurate, are assertions thoroughly validated, are accounts bound to the right subjects and tenants, and how are those conditions proven on the actual deployment?"**

## 2. Concepts to distinguish

| Term | Meaning in Federation | Notes |
| --- | --- | --- |
| **Identity Provider (IdP)** | Party authenticating identities or issuing information about a subject under a trust relationship. | An IdP may be an enterprise system, cloud identity, or identity broker. |
| **Relying Party (RP)** | Application relying on IdP results to create sessions or inform identity decisions. | The RP must still control authorization over its own data. |
| **Service Provider (SP)** | Term common in SAML for the system consuming assertions. | In this lesson, SP and RP may both refer to Invoice SaaS depending on context. |
| **Federation assertion / token** | Subject authentication/attribute information provided by the issuer per protocol. | Must validate issuer, recipient, expiration, integrity protection, and linked transaction. |
| **Trust relationship** | Agreement and configuration specifying who is trusted, for what, for which client/tenant, and for how long. | Trusting an IdP does not mean trusting every claim and every subject from that IdP. |
| **Authentication session** | Authentication session at the IdP or local session at the RP. | Both sessions may have separate lifecycles and termination mechanisms. |
| **Claim / attribute** | Attribute describing the subject, authentication event, or context. | Email, group, tenant, or MFA claims do not automatically become app permissions. |
| **Subject identifier** | Subject identifier within a scope defined by the issuer. | Typically must combine with issuer and tenant context when binding accounts. |
| **Provisioning / deprovisioning** | Creating, updating, and disabling accounts or privileges. | Does not automatically occur upon federation login success/failure. |
| **Identity broker** | Intermediary connecting multiple IdPs and RPs, potentially transforming or re-issuing assertions. | Adds flexibility yet introduces extra trust boundaries and failure points. |

### Federation, SSO, authentication, and authorization

- **Federation** concerns **trusting identity information across domains**.
- **SSO** concerns **the experience of using one authentication across multiple apps/sessions by design**.
- **Authentication** answers "Which subject was authenticated by which mechanism?"
- **Authorization** answers "What is that subject permitted to do on which resource, under what conditions?"

An application can support SSO via internal sessions without any Federation relationship with another enterprise. Conversely, supporting Federation does not guarantee users will never re-authenticate; the RP may require fresh authentication for sensitive operations.

**OAuth 2.0 is primarily an authorization framework**, not by itself a user identity authentication protocol. **OpenID Connect (OIDC)** builds an identity authentication layer atop OAuth 2.0; **SAML 2.0** provides assertion exchanges, commonly used for enterprise logins. Do not use an access token issued for an API as proof of user login to an RP unless design/protocol permits it.

## 3. Participating parties and trust boundaries

Suppose an employee of Enterprise A uses Invoice SaaS via A's IdP:

~~~mermaid
flowchart LR
    U["User / Browser"] --> RP["Invoice SaaS / Relying Party"]
    U <-->|"Redirect and authenticate"| IDP["Enterprise Identity Provider A"]
    RP <-->|"Trust metadata, token/assertion verification"| IDP
    RP --> IAM[("Local account + tenant + roles")]
    RP --> DATA[("Invoice data / tenant A")]
    RP --> AUD[("Audit / Assurance evidence")]
    B["Tenant B / IdP B"] -. "Separate trust" .-> RP
~~~

**Boundaries to examine:**

1. **B1 – Browser ↔ RP:** redirect URLs, cookies, state, callbacks, and local sessions can be tampered with or misused.
2. **B2 – RP ↔ IdP:** the RP receives assertions/tokens from another trust domain and must confirm provenance, message integrity, and intended scope.
3. **B3 – IdP ↔ User:** the IdP authenticates per its own policy; the RP cannot look only at a signed token to know exactly what MFA or identity proofing occurred without trusted attributes and agreements.
4. **B4 – RP ↔ Local account:** email, subject, and groups map to a principal in the SaaS. Misbinding can lead to **account takeover** or wrong-tenant access.
5. **B5 – RP ↔ Data/business logic:** successful login does not replace object-level read/edit/export permission checks.
6. **B6 – Metadata/keys/configuration:** changes to keys, issuers, endpoints, or trust relationships can cause the system to accept invalid messages or disrupt all users.

If the application uses an **identity broker**, the trust chain **Origin IdP → broker → RP** must also be analyzed. The RP may only see the broker's issuer; it must understand what the broker commits regarding the source IdP, attribute reliability, and tenant mapping rules.

## 4. Assets, threat scenarios, and security objectives

A Federation threat model should be defined before choosing a protocol:

| Asset | Consequence if wrong | Security objective |
| --- | --- | --- |
| **Federation configuration** | Trusting wrong IdP, wrong redirect, or wrong audience. | Only approved sources may issue assertions for the exact RP/tenant. |
| **Signing keys / certificates** | Forged assertions/tokens or inability to verify. | Keys protected, rotated, and validated against the right source. |
| **Subject-account binding** | Person A bound to Account B. | Each session receives the exact internal identity without relying on mutable attributes. |
| **Tenant binding** | Tenant A login enters Tenant B data. | Tenant context verified via trust config and internal permissions. |
| **Authentication assurance** | Weak auth session accepted for dangerous ops. | Method, auth freshness, and assurance level meet approved requirements. |
| **Roles/claims** | Claim abused to become admin. | Permission mapping uses allowlists, owners, and app-level checks. |
| **RP session / cookies** | Session hijacked or persists after privilege revocation. | Session lifecycle, cookies, and reauthentication have proper controls. |
| **Audit trail** | Cannot identify who logged in, which tenant, or why privileges were granted. | Events include source, request/correlation, outcome, and protected logs. |
| **IdP availability** | Customers cannot log in when dependency breaks. | Define failure behavior, recovery capabilities, and risk-based SLAs. |

### From scenario to testable requirement

**Scenario:** a token issued by IdP A for a different application is accepted by Invoice SaaS RP because it checks only the signature and skips audience.

**Requirement:** "The RP must verify that tokens/assertions are issued for the exact registered client/SP, matching issuer, unexpired, and bound to a valid login session per the implemented protocol."

**Controls:** pinned issuer and client configurations, maintained protocol libraries, audience/recipient/destination validation, transaction binding, tests with modified/swapped tokens, and rejection logging.

**Evidence:** trust registry, client/service provider configuration, negative test cases, results on the assessed release, sanitized logs, and exception lists.

## 5. Two common Federation models: OIDC and SAML

| Criterion | OIDC | SAML 2.0 |
| --- | --- | --- |
| Primary message type | ID Token (typically JWT), authorization code, and flow artifacts. | SAML assertion inside a SAML Response. |
| Issuer | OpenID Provider (OP), the IdP in OIDC context. | SAML Identity Provider. |
| Consumer | Relying Party/client. | Service Provider. |
| Identity data | Subject and claims aligned with scopes/protocol. | NameID and agreed attributes. |
| Discovery/config | OIDC discovery metadata and trusted key sets when used. | SAML metadata or trusted endpoint/certificate configs. |
| Message protection | Verify signatures/token conditions; encrypt if required by profile. | Verify assertion/response signatures per profile; encrypt assertions when needed. |
| Transaction binding | state, PKCE, nonce per flow and protocol contract conditions. | AuthnRequest ID, InResponseTo, and RelayState per binding/flow. |
| Common risks | Audience/issuer confusion, login CSRF, token substitution, flawed redirects. | Flawed XML signature verification, assertion replay, wrong recipient/audience, untrusted metadata. |
| Implementation traits | Typically convenient for modern web/mobile/API apps. | Common in long-standing enterprise SSO integrations. |

**Neither protocol is automatically safer in all cases.** Libraries, profiles, IdP/RP configurations, assertion/token validation, identity governance, and auditability determine actual protection.

### OIDC vs. OAuth 2.0

An **access token** is typically used to call protected resources/APIs according to that resource's audience and scopes/permissions. An **ID Token** supplies user authentication event info to an OIDC client. Do not use an ID Token as a general bearer credential for APIs, nor use an access token meant for another API to infer login identity into an RP.

In API architectures, the **resource server** must validate access tokens per its own design, including issuer, audience, expiration, and scopes/permissions. Validating an ID Token at login and validating an access token at API call time are **two distinct assurance claims**.

## 6. An OIDC Authorization Code flow with PKCE

A widely recommended flow for many modern browser logins is the **Authorization Code Flow** with current protections such as **PKCE**, TLS communication, issuer validation, and redirect URI checks.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant RP as SaaS / RP
    participant IDP as IdP / OP
    U->>RP: Open login page
    RP-->>U: Redirect to IdP with state, challenge, and request
    U->>IDP: Authentication request
    IDP->>U: Authenticate per policy
    IDP-->>U: Redirect to RP callback with authorization code and state
    U->>RP: Callback
    RP->>RP: Validate state and login transaction
    RP->>IDP: Exchange code at token endpoint with code_verifier and client auth if applicable
    IDP-->>RP: ID Token and flow tokens
    RP->>RP: Validate issuer, signature, audience, lifetime, nonce/claims if applicable
    RP->>RP: Bind account, tenant, privileges; create local session
    RP-->>U: Protected session cookie
~~~

This diagram shows an overview flow, not every profile or detailed constraint of specific SDKs.

### How state, PKCE, and nonce differ

| Component | Primary function | Common mistakes |
| --- | --- | --- |
| **state** | Binds response/callback to client-initiated transaction, helping prevent login CSRF and protecting redirect context. | Skipping state check, accepting reused state, or using data not bound to the session. |
| **PKCE** | Binds authorization code to client-held code_verifier, reducing risk of stolen codes being exchanged illicitly. | Only checking parameter presence while skipping actual flow/verifier validation. |
| **nonce** | Binds ID Token to authentication request in applicable cases/profiles; helps prevent replay/substitution. | Sending nonce without matching it, or misapplying nonce rules without understanding the flow. |
| **Exact redirect URI** | Restricts where the IdP sends codes/responses. | Allowing wildcards or open redirects enabling code diversion to other targets. |
| **Issuer / audience** | Identifies exact issuer and intended recipient. | Checking only valid token signature while ignoring which app the token was meant for. |

In OIDC, **nonce must be handled according to flow and profile requirements**. In flows returning ID Tokens via the front channel, nonce is especially important; if a client sends a nonce, it must verify the matching value inside the ID Token. Many code-flow implementations also use nonce for added protection. Never state "nonce alone suffices against CSRF"; state, transaction binding, redirects, and other controls each play distinct roles.

### Crucial checks for ID Tokens

The RP should use a trusted OIDC library and verify per applicable profile, usually including:

1. **Source and signature:** permitted algorithm, trusted issuer key, valid signature; never blindly trust a key URL embedded in the token.
2. **Issuer (iss):** matches the registered IdP identifier for the login transaction, not merely a URL "looking like" the IdP.
3. **Audience (aud):** intended for the appropriate OIDC client/RP; check `azp` and multi-audience cases per OIDC rules where relevant.
4. **Timestamps:** `exp` and other time conditions per protocol/SDK, handling bounded clock skew with rationale.
5. **Subject (sub):** valid value used within issuer scope; never replace with email.
6. **Nonce, auth_time, acr/amr, and other claims:** check when requested or required by policy, using **agreed semantics**.
7. **Transaction and client:** response bound to the exact login process for the right tenant/client/redirect and not replayed.

**A validly signed token is not enough to trust** if issuer, audience, session, or tenant is wrong. Do not accept algorithms automatically from untrusted headers, disallow prohibited signing types, and never fetch JWKS from an arbitrary endpoint pointed to inside the token by an attacker.

## 7. SAML 2.0 Federation: what the SP must check

In SAML, the SP initiates or receives login flows per agreed bindings/profiles and processes **SAML Responses/Assertions**. Data commonly traverses the browser; the SP must prevent assertions valid for another target from being diverted into its own session.

### Basic verification groups

| Group | Security assurance question |
| --- | --- |
| **Trust metadata** | Do IdP entityID, endpoints, certificates, and profiles come from a verified source for the right tenant/partner? |
| **Signature** | Are Response/Assertion signatures verified per config, using trusted keys and covering the exact consumed content? |
| **Issuer** | Is the assertion from an IdP authorized to issue for this SP/tenant? |
| **AudienceRestriction** | Is the assertion intended specifically for this SP? |
| **Recipient/Destination** | Was the response/assertion sent to the exact registered Assertion Consumer Service/endpoint? |
| **Time Conditions** | Are NotBefore, NotOnOrAfter, and other time limits valid with controlled clock skew? |
| **InResponseTo** | For SP-initiated flows, does the response match the ID of an active pending auth request? |
| **SubjectConfirmation** | Are recipient, transaction, timing, and confirmation method conditions satisfied? |
| **Replay protection** | Are previously consumed Assertion IDs or transaction proofs rejected if replayed? |
| **Subject/attributes** | Are NameID and attributes mapped to the exact identity/tenant per contract? |

### Two special flaws to guard against

**XML Signature Wrapping:** if an application verifies a signature over one XML element yet later reads subject or privilege data from another unsigned element, an attacker can exploit the mismatch. Use maintained SAML libraries, harden XML parsers, and ensure **the exact verified content** is what creates the principal.

**Replay/unsolicited assertions:** reusing an assertion or sending one to the SP unattached to an expected transaction can trigger illicit logins. For IdP-initiated SSO, transaction controls differ from SP-initiated because there is no matching AuthnRequest; evaluate the profile separately alongside compensating controls like anti-replay, recipient/audience checks, session conditions, and flow restrictions.

### Encryption does not replace verification

SAML assertions may be encrypted to reduce attribute exposure in transit or through intermediaries, depending on configuration. **An encrypted assertion lacking properly verified provenance and intended recipient still poses risks.** Signature, audience, timestamp, and transaction checks cannot be skipped merely because encryption is present.

## 8. Trust configuration and metadata/key lifecycle management

Federation is **configured trust**, not blind trust in any HTTPS endpoint.

A solid trust record should specify:

- **Partner/tenant:** which organization and systems are in scope.
- **Issuer/entityID:** approved IdP identifier and how provenance is assured.
- **Client ID / SP entityID:** intended recipient and pinned callback/ACS endpoints.
- **Allowed algorithms/profiles:** only approved methods safely supported by libraries.
- **JWKS/certificates:** trusted metadata/key sources, rotation controls, and trust termination.
- **Claims/attribute contract:** required attributes, meanings, sources, and confidence levels.
- **Tenant/account binding:** rules assigning people and apps, preventing tenant confusion.
- **Authentication requirements:** MFA, methods, freshness, and assurance signals when needed.
- **Provisioning/deprovisioning:** who maintains user state, privileges, sessions, and post-departure data.
- **Incident/revocation contacts:** points of contact for key compromise, IdP outages, wrong claims, or account takeover.
- **Change/review/expiry:** approver, trust version, and reassessment triggers.

### Proper key rotation

IdPs may rotate signing keys on schedule. The RP should fetch keys from **trusted metadata endpoints**, govern caching and refreshes per SDK, and handle old/new key transition windows per agreement. If an unknown key appears in a token, refresh keysets from the **registered pinned source**, never reading arbitrary URLs from token headers or bypassing signature checks.

**Availability vs. security trade-off:** when an IdP rotates keys unannounced, logins may fail. Never "temporarily skip signature verification" to restore service; follow trust incident procedures, coordinate with the IdP, and restore valid configuration.

### Terminating trust relationships

When contracts end or compromise is detected: disable affected issuers/clients, handle linked accounts, sessions, provisioning, API rights, and active tokens through actual enforcement mechanisms. **Deleting config in an admin UI** does not prove every session or replicated permission expired.

## 9. Subject identity, account linking, and misbinding risks

This is one of B2B Federation's foremost business risks. An RP may verify tokens cryptographically accurately, yet **bind them to the wrong local account**.

### Why email should not be the sole identity key

Emails can change when employees change names, organizations switch domains, or addresses are recycled. Multiple issuers may emit identical email values; email verification standards and address ownership can vary.

If the SaaS auto-logs into an old account solely because the token email matches a stored email, a new IdP or different user may become **misbound**, leading to unauthorized access.

### Practical binding keys

In many OIDC designs, a **federated subject key** can rest upon:

**Tenant/internal trust context + trusted issuer + stable subject ID.**

However:

- **Tenant context must be independently verified** via trust configuration and login transaction, not read directly from untrusted forms/headers.
- **Issuer and subject** must come from a verified ID Token, not unverified messages.
- One issuer may serve **multiple tenants**; never assume one issuer equals one customer.
- In some systems, subjects are **pairwise identifiers** differing per client; establish agreements on stability when switching clients/apps.
- If changing IdPs or re-linking accounts is required, use a **verified and approved account recovery/linking workflow**, never auto-merging by email.

### Secure account linking workflow

1. RP determines the chosen tenant via a **controlled login transaction** bound to state and trust config.
2. Verify assertions/tokens come from an IdP **approved by that tenant**.
3. Use the stable subject identifier to look up registered federated identity mappings.
4. On first login, create or invite account linking per **provisioning/approval rules** and verify roles.
5. Upon collisions of email, subject, or legacy accounts, **do not auto-merge**; route to an ownership verification workflow.
6. Audit who/what source linked it, tenant scope, and decision; test email changes, IdP switches, and account re-issuance.

**A verified corporate email domain is insufficient to prove every user bearing that domain has access to all enterprise data.** Domains may help identify organizations in some flows, yet membership, privileges, and account linking require separate grounding.

## 10. Multi-tenant Federation: boundaries between customers

A SaaS serves multiple customers, each with its own IdP or sharing a multi-organization IdP platform. Common design choices:

| Organization pattern | Benefits | Risks to consider |
| --- | --- | --- |
| **One IdP config per tenant** | Simplifies ownership and limits trust sources. | Config drift across tenants; onboarding wrong issuers/keys. |
| **One platform issuer serving multiple tenants** | Easy integration with major identity providers. | Issuer alone does not prove subject belongs to right tenant; requires matching claims and bindings. |
| **Intermediary identity broker** | RP uses one mechanism connecting many IdPs. | Broker becomes assertion source and concentrated risk point; source IdP mapping must be transparent. |
| **Supporting both SAML and OIDC** | Fits diverse customer needs. | Policies and evidence across the two paths easily diverge; may create weak fallbacks. |

### A tenant-confusion attack

Customers A and B share an email address across two IdPs (or an address was recycled). The RP looks up accounts by email instead of **issuer + sub + tenant binding**. Someone in B can be bound to A's account even though the token is validly signed by IdP B.

**Risk category:** identity spoofing/misbinding, cross-tenant privilege escalation, and data exposure. Required controls: separate trust registries, stable identity keys, verified account linking, tenant/object authorization, and cross-tenant negative tests.

### One small check does not cover the whole system

When a Tenant A user logs in, the RP may establish Tenant A accurately, yet an **invoice export worker** reads data via a broad service account and trusts only a `tenantId` in a queue message. Valid login tokens do not prove export jobs are properly authorized. Verify the chain **login identity → principal → authorization → job → storage** end to end.

## 11. Claims, roles, and authorization: boundary between IdP and RP

IdPs can send attributes like name, email, groups, department, roles, or MFA info. Yet **an issuer emitting a claim does not automatically create permissions in the application**.

### Safe mapping rules

- Define **claim allowlists** and agreed semantics per IdP/tenant.
- Bind claims to issuer, client, tenant, and timestamp; reject group or role values from IdPs unauthorized to grant those privileges.
- Avoid turning any role string containing "admin" into internal admin rights without an approved mapping.
- Apply **least privilege**, denying out-of-contract privileges by default.
- For sensitive privileges, incorporate approval workflows, SoD, JIT/PAM, or RP-side checks where needed.
- Record claim-mapping change history and test unexpected/missing claim values.
- Enforce object-level authorization and data ownership at the RP for every operation.

### Example

A customer's IdP sends group **Finance**. The RP maps Finance to **InvoiceReader**; it does not automatically grant **RefundApprover**, because refund approval ties into the app's internal segregation-of-duties workflow.

If the IdP renames a group or removes a user from it, the RP needs **privilege update rules**. Never retain stale privileges indefinitely merely because an earlier session held old claims, unless governed by policy-approved controls and limits.

## 12. Identity assurance: IAL, AAL, and FAL are not synonymous

In widely used assurance models, three dimensions are distinguished:

| Concept | Primary question | Examples to know |
| --- | --- | --- |
| **Identity Assurance Level (IAL)** | How confident are we in how the real-world identity was established/proven? | Was identity proofing, record checking, or only self-assertion done? |
| **Authenticator Assurance Level (AAL)** | How confident are we in the authentication mechanism being used? | Methods, multi-factor, phishing resistance, and authenticator protection. |
| **Federation Assurance Level (FAL)** | What is the assurance of conveying authentication/assertion data across trust domains? | Assertion protection, recipient binding, secret handling, and matching profile requirements. |

These are **distinct dimensions**, not a single "login safety score." Specific names and levels are defined by applicable standards such as the NIST SP 800-63 family; when adopted in a compliance program, map against the **actual effective edition and criteria**.

### A signed token does not prove the user completed MFA

A signature confirms the token came from the party holding the corresponding key under verified trust conditions. It **does not automatically prove**:

- The IdP verified real-world identity via an appropriate proofing process.
- The user just performed MFA in the current transaction.
- MFA used a phishing-resistant mechanism per business requirements.
- Group/tenant claims are up to date.
- Local RP privileges match job duties and data.

If the RP needs a specific authentication level for dangerous actions, there must be an **IdP/RP contract** defining trusted signals and interpretation—such as **acr**, **amr**, or **auth_time** in OIDC where present, or corresponding authentication context info in SAML.

**acr/amr meanings depend on contracts and IdPs.** Never infer from a string like "mfa" that all organizational assurance criteria were met. Inspect IdP policies, claim generation logic, and concrete test results.

## 13. Fresh authentication, step-up, and local sessions

For high-risk actions like changing payout accounts, granting admin roles, or bulk exporting sensitive data, applications may demand **reauthentication or step-up authentication**.

### Separating three states

1. **IdP session:** IdP still recognizes the user as logged in and can issue new assertions/tokens.
2. **RP local session:** SaaS app maintains its own cookie/session and decides when reauthentication is required.
3. **Authorization state:** whether the user still holds privileges for the specific tenant, object, and action.

Disabling someone at the IdP **does not necessarily log them out of the RP immediately** if the RP still accepts old sessions. Re-authenticating does not automatically grant new privileges at the RP either.

### Appropriate security requirements

- Protected session cookies (e.g., Secure, HttpOnly, and SameSite fitting the architecture), rotated when needed, storing no secrets in easily readable places.
- Risk-based absolute/idle session limits, preventing session fixation and CSRF on state-changing operations per design.
- Step-up for sensitive actions with mechanisms **checking authentication timestamps and methods**, not just claim presence.
- Revoking privileges and sessions upon JML/incident events within defined bounds.
- Plans for handling IdP outages, active sessions, and privileged access.

### Single Logout (SLO) has limits

OIDC and SAML have differing logout mechanisms; cross-app logout capability depends on flows, library versions, IdPs, and integrated clients. **Logging out at the IdP does not guarantee every RP session terminates immediately.** An assurance program must test logout, deprovisioning, and session revocation end-to-end, documenting unsupported gaps.

## 14. JIT provisioning, SCIM, and Joiner–Mover–Leaver lifecycles

Federation handles authentication, while **account lifecycle management** requires a separate workflow. Common mechanisms:

| Mechanism | Purpose | Risks |
| --- | --- | --- |
| **Just-in-Time (JIT) provisioning** | Creates local accounts on first valid login per policy. | Auto-creating users for any valid assertion, granting overly broad default roles, or linking by email. |
| **SCIM / provisioning API** | Syncs identities, groups, statuses, and attributes via provisioning APIs/protocols. | Sync failures, accidental deletions, stale privileges lingering on connection loss. |
| **Manual approval / invitation** | Pre-decides who may enter the RP or tenant. | Slow workflow; invitees might use a different IdP if binding is flawed. |
| **Event-driven deprovisioning** | Revokes privileges on HR/account events. | Sessions/tokens stay alive or other services miss events. |

### JML scenarios

**Joiner:** new employee receives an IdP account; RP creates/links accounts only if tenant, subject, and onboarding requirements are valid; minimal default role.

**Mover:** employee transfers from finance to customer support; old privileges must update across IdP, provisioning, and RP, including sessions/caches.

**Leaver:** employee departs; IdP is disabled and provisioning sends deactivation, yet RP sessions and export privileges persist. Establish **time-to-deprovision** criteria and effectiveness checks across actual paths.

### Do not use "unable to log in" as proof privileges were removed

An IdP blocking a user may stop new logins yet leave **active access tokens**, API keys, RP sessions, other local accounts, or service account access untouched. Deprovisioning records must cover all in-scope privilege paths.

## 15. Threat modeling for Federation

Federation expands the attack surface. Use STRIDE or equivalent methods to find scenarios across trust boundaries:

| Category | Scenario | Control to verify |
| --- | --- | --- |
| **Spoofing** | Assertion/token from unapproved IdP yet trusted by RP; subject misbound. | Issuer/signature validation, trust registry, account binding, and negative tests. |
| **Tampering** | Tokens/claims altered or metadata modified without authorization. | Signature/integrity protection, metadata provenance, change reviews, anti-XML-signature misuse. |
| **Repudiation** | Cannot trace login from issuer to local account and sensitive action. | Audit chain containing issuer, minimal federated subject ref, internal principal, outcome, correlation. |
| **Information Disclosure** | Tenant A user accesses B's data; sensitive tokens logged or sent to wrong endpoints. | Tenant/object authorization, log minimization, callback/redirect restrictions. |
| **Denial of Service** | IdP outage or flawed key rotation blocks all logins. | Dependency monitoring, runbooks, rotation testing, aligned with continuity objectives. |
| **Elevation of Privilege** | IdP group claim turns into PlatformAdmin, or account linking overwrites old account. | Allowlisted mapping, sensitive privilege approvals, role/SoD and binding tests. |

Labels are **classification aids**, not substitutes for risk assessments. A scenario may carry multiple labels and must be evaluated for likelihood/impact, existing controls, evidence, and residual risk per the organization's chosen method.

### Common configuration mistakes

- Checking only signatures while omitting issuer, audience, lifetime, or login transaction checks.
- Using "common" or multi-tenant issuer configs without verifying the actual trusted tenant.
- Allowing overly broad redirect URIs or open redirects.
- Accepting admin roles directly from claims without approved mapping.
- Merging accounts by email without verifying ownership and subject binding.
- Skipping replay, login CSRF, or unsolicited IdP-initiated flow checks.
- Failing to handle key/cert revocation or IdP migrations.
- Storing ID Tokens/access tokens/refresh tokens in logs or URLs.
- Assuming IdP logout/deactivation auto-expires all RP sessions.
- Treating MFA at the IdP as blanket proof for all RP actions.

## 16. Safe configuration example in Java/Spring Security

For Java/Spring applications, generally **use maintained OIDC/SAML libraries** rather than manually verifying JWTs, parsing XML, or building login callbacks from scratch. Still, using an SDK does not eliminate the need for proper configuration and testing.

### 16.1. OIDC login configuration at the web layer

Spring Security example in modern Java configuration style, assuming **ClientRegistration** and provider metadata are configured separately:

~~~java
@Configuration
@EnableWebSecurity
public class FederatedLoginSecurity {
    @Bean
    SecurityFilterChain appSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/login/**").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults());

        // Do not disable CSRF, session fixation protection, or
        // token validation as a "quick fix" for SSO issues.
        return http.build();
    }
}
~~~

This is only a **configuration skeleton**; imports, dependencies, OIDC client/issuer settings, logout, session, approval, and authorization logic matching the framework version are still required. This snippet alone **does not depict tenant authorization or claim-mapping rules**. Also ensure callback endpoints truly follow OAuth2 Login config without inadvertently permitting sensitive business endpoints.

### 16.2. Binding federated identity to local accounts

The Java pseudocode below illustrates **an account binding decision** after the SDK has verified the ID Token; it is not ready-to-use API code:

~~~java
record FederatedKey(String tenantId, String issuer, String subject) {}

LocalAccount resolveLocalAccount(
        VerifiedOidcIdentity identity,
        VerifiedLoginContext loginContext) {

    String tenantId = loginContext.tenantId();
    String issuer = identity.issuer();
    String subject = identity.subject();

    if (!trustRegistry.isIssuerAllowedForTenant(tenantId, issuer)) {
        throw new AccessDeniedException("Untrusted federation");
    }
    if (!trustRegistry.isClientAllowedForTenant(
            tenantId, loginContext.clientRegistrationId())) {
        throw new AccessDeniedException("Wrong federation client");
    }

    FederatedKey key = new FederatedKey(tenantId, issuer, subject);
    return localAccountRepository.findByFederatedKey(key)
            .orElseThrow(() -> new AccessDeniedException(
                    "Federated account is not linked"));
}
~~~

**VerifiedOidcIdentity** and **VerifiedLoginContext** are illustrative types formed only after protocol and login transaction verification. The tenant value in context must tie to **protected state/flow** and trust config, never read arbitrarily from query parameters. This snippet intentionally **does not auto-link by email** and does not auto-grant roles: onboarding/JIT and authorization belong to separately approved processes.

### What should be tested around the framework?

The library may validate tokens per standard, yet applications must still test:

- Rejecting issuers outside the tenant, ID Tokens with wrong audience, or failed time conditions.
- Invalid state, replayed login transactions, and misconfigured callbacks.
- Creating sessions for the exact local account and tenant; never confusing users sharing an email across issuers.
- Missing/changed claims and verifying role mapping grants only approved privileges.
- User permissions across logout, IdP switch, deprovisioning, and session refresh.
- Admin/batch/export paths not bypassing authorization despite SSO login.

## 17. Case study: B2B Invoice SaaS federating multiple IdPs

### 17.1. Scope

Invoice SaaS supports two customers:

- **Tenant A:** Enterprise A, IdP A, users in Finance and Viewer groups.
- **Tenant B:** Enterprise B, IdP B, with employees and contractor accounts.

The SaaS supports OIDC, stores internal users, and maps identities via a trust registry. One email was used across both domains because an employee switched companies.

**Security objective:** users must log in under their tenant's exact trust, bind to the right local account, receive only permitted roles, and never read another tenant's invoices.

### 17.2. Assurance team questions

1. When a user selects Tenant A, can IdP B send a token to the same callback and be accepted?
2. Can a valid token for Client B log into Client A because they share the same issuer key?
3. Will two users sharing an email yet having different issuer/sub get mislinked?
4. Does an IdP sending an unauthorized `Admin` group cause the RP to grant `BillingAdmin`?
5. After the IdP revokes group access or disables a user, how long does the local RP session survive?
6. Does an export job use the verified tenant or merely trust a value from a message?

### 17.3. Hypothetical findings

The testing team uncovers two discrepancies:

- **FED-01 – Email auto-link:** SaaS automatically links users by email before checking issuer and stable subject.
- **FED-02 – Role escalation:** any IdP's `"Administrators"` group claim maps straight to `TenantAdmin`.

Both findings can make the RP misbind accounts or over-grant privileges even though OIDC tokens are properly signed. These are **RP-side trust/account-mapping flaws**, not necessarily signature flaws.

### 17.4. Remediation

**FED-01:** replace email mapping with bindings constrained by tenant + issuer + subject, add audited migrations for legacy accounts, and establish linking workflows for IdP changes. Never auto-merge based on email.

**FED-02:** use an allowlisted claim-to-role mapping table per tenant/issuer with minimal default privileges; admin roles require policy-compliant decisions. Add SoD checks and negative tests.

Simultaneously update the audit trail: login sessions record issuer, minimal federated subject reference, tenant, internal account, mapping rule version, and outcome, **without storing raw tokens**.

### 17.5. Post-fix test matrix

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| **FED-TEST-01** | User A uses IdP A and matching client/tenant. | Logs into exact local account with approved roles. |
| **FED-TEST-02** | IdP B token presented in Tenant A transaction. | No Tenant A session created; denied per policy. |
| **FED-TEST-03** | Valid token yet audience belongs to another client. | Rejected. |
| **FED-TEST-04** | Users A and B share email yet have different issuer/sub. | Not auto-linked to the same account. |
| **FED-TEST-05** | IdP sends out-of-contract admin claim. | Admin role not granted. |
| **FED-TEST-06** | User with Tenant A access attempts to read Tenant B invoice. | Denied on APIs and in-scope export paths. |
| **FED-TEST-07** | User deprovisioned at IdP while holding active RP session. | Privileges/session change per defined rules and timing is measured. |
| **FED-TEST-08** | Signing key rotated on approved schedule. | Tokens with valid new key accepted; invalid/untrusted keys rejected. |
| **FED-TEST-09** | State altered or callback replayed. | Does not cross-wire transactions or create unauthorized sessions. |
| **FED-TEST-10** | Temporary IdP outage. | RP follows approved runbook; never skips assertion verification. |
| **FED-TEST-11** | Logout from IdP or RP; check remaining sessions. | Actual state matches SLO/session commitments; limits documented. |
| **FED-TEST-12** | User changes email or organization switches IdP. | Re-links only via qualifying workflow; no account takeover. |

**Tests must run in authorized environments**, using synthetic identities/data where possible. Production results must be confirmed via configs, versions, telemetry, and safe checks; never deliberately inject forged tokens into live systems without authorization.

## 18. Federation trust register and evidence config template

For audits, organizations must know **who trusts whom, within what scope, and why**. A trust registry table may contain:

| Item | Content to record |
| --- | --- |
| **trust_id / owner** | Stable link to tenant/partner and accountable party. |
| **protocol + flow/profile** | OIDC Code + PKCE, SAML SP-initiated, or other approved profile. |
| **issuer/entityID and client/SP** | Verified issuer, recipient, endpoints, and key sources. |
| **claims/assurance contract** | Subject, permitted attributes, MFA/reauthentication context if needed. |
| **account binding and role mapping** | How accounts are bound and privileges granted, rule versions. |
| **sessions/provisioning** | Deprovisioning, logout, refresh, and party responsibilities. |
| **validation/monitoring evidence** | Test runs, config diffs, alerts, and inspection periods. |
| **exceptions/incidents** | Deviations, decisions, remediation deadlines, and retests. |

### Illustrative YAML sample containing no real authentication data

~~~yaml
trust_id: FED-INVOICE-TENANT-A-001
tenant_id: tenant-a
partner_name: Example Enterprise A
protocol: OIDC
profile: authorization_code_with_pkce
relying_party:
  client_registration: invoice-tenant-a
  redirect_uri: "https://invoice.example.invalid/login/oauth2/code/tenant-a"
identity_provider:
  trusted_issuer: "https://idp-a.example.invalid"
  metadata_source: "https://idp-a.example.invalid/.well-known/openid-configuration"
  key_source_policy: "Only verified discovery metadata for trusted issuer"
token_requirements:
  validate:
    - issuer
    - signature_and_allowed_algorithm
    - audience_and_authorized_party_when_applicable
    - expiration_and_time_conditions
    - login_transaction_state
    - nonce_if_used_or_required_by_profile
identity_binding:
  local_key:
    - verified_tenant_id
    - verified_issuer
    - verified_subject
  auto_link_by_email: false
  jit_provisioning: invitation_and_owner_approval
authorization:
  role_mapping_source: approved-tenant-a-map
  default_access: deny_except_explicitly_granted
  object_tenant_enforcement: application_resource_layer
assurance_contract:
  high_risk_actions_require_fresh_authentication: true
  method_and_freshness_mapping: approved-idp-contract
session_and_lifecycle:
  deprovisioning: event_sync_and_local_session_control
  logout: verify_actual_supported_flows
control_owner_role: Federation Control Owner
risk_owner_role: Identity and Access Risk Owner
evidence:
  - "restricted://federation/trust-registry/example"
  - "restricted://federation/tests/oidc-negative-cases"
  - "restricted://federation/reviews/account-binding"
known_gaps:
  - "Legacy SAML portal assessed in separate scope"
review_triggers:
  - issuer_or_signing_key_policy_change
  - claims_or_role_mapping_change
  - new_tenant_or_account_linking_flow
  - security_incident_or_deprovisioning_failure
~~~

All domains, IDs, paths, owner roles, and outcomes are **pedagogical fictions**. The **example.invalid** domain intentionally represents no real service. This sample is a **governance/evidence record**, not a directly usable Spring config file. In real systems, every endpoint, metadata item, client, and protocol requirement must be verified against the deployed version.

## 19. Evidence needed to assert Federation is controlled

An assurance program must separate **design effectiveness** and **operating effectiveness**:

- **Design effectiveness:** if Federation works as architected, does it address the stated risk scenarios and requirements? Are mechanisms present to verify issuer/client/subject, token lifetime, sessions, roles, and tenants?
- **Operating effectiveness:** are those controls **actually applied** across the tenants, IdPs, clients, period, and builds under assessment? Is there evidence during failures, key rotations, deprovisioning, or policy changes?

### Claim – Argument – Evidence (CAE)

**Claim:** "Within the in-scope tenants and OIDC flows, Invoice SaaS creates sessions only from assertions by approved IdPs for the exact client/tenant; binds to the right local account; and enforces object-level authorization."

**Argument:** "The trust registry constrains issuers/clients, the OIDC library validates protocol rules, login context is protected, account binding uses trusted identity keys, role mapping follows allowlists, and API enforcement plus negative tests were executed."

**Evidence:** approved registry, runtime config/metadata, protocol validation outcomes, cross-tenant federation tests, account-linking tests, permission matrices, redacted login logs, release/deploy evidence, exceptions, and retest results.

### Control → test → evidence matrix

| Requirement/control | Tests to execute | Suitable evidence |
| --- | --- | --- |
| **FED-TRUST-01:** trust only approved IdPs. | Submit invalid issuers, wrong tenants, out-of-process metadata changes. | Trust registry, config diffs, negative tests, change audits. |
| **FED-TOKEN-02:** validate tokens/assertions. | Invalid signatures, audiences, issuers, expired tokens, replays, wrong transactions. | SDK/config version, integration tests, rejection logs. |
| **FED-LINK-03:** bind accounts to right person. | Subject/email collisions, rehires, IdP switches, unlinked accounts. | Mapping design, test cases, linking audits, and approvals. |
| **FED-AUTHZ-04:** tenant/object authorization. | Cross-tenant data reads, fake admin claims, exports/batches. | Access matrices, API/worker tests, policy audits. |
| **FED-ASSURANCE-05:** risk-aligned auth conditions. | Missing mandatory MFA, stale auth, step-up. | IdP contracts, auth test results, and claim mappings. |
| **FED-SESSION-06:** controlled sessions/revocation. | Logout, session expiry, deprovision/role revoke with active sessions. | Session tests, JML events, measured time-to-lose-access. |
| **FED-KEY-07:** trust/key lifecycle governance. | Key rotations, unknown keys, expired certs, IdP outages. | Metadata reviews, rotation tests, incident runbooks. |
| **FED-LOG-08:** auditing and monitoring. | Login success/denied, mapping denied, trust changes, and log loss. | Event contracts, log samples, monitoring health, alert tests. |

### What constitutes weak evidence?

**A screenshot of an "SSO Enabled" toggle** shows only partial configuration at capture time. It does not prove tokens check issuer/audience, role mappings are sound, departed users lose privileges, or another SAML path is equally secure.

**A single successful login** proves the happy path works; security assurance requires **negative tests and simulated faults**. Rejecting an invalidly signed token does not prove a token **with a valid signature yet wrong audience** is also rejected.

**IdP-side reports** can help, yet the RP must verify its own responsibilities—especially sessions, local account bindings, and data authorization.

## 20. Quality, coverage, provenance, and assessment periods

Federation evidence ages quickly when customers change IdPs, clients, or role mappings. Apply these criteria:

| Criterion | Question |
| --- | --- |
| **Coverage** | How many tenants/IdPs, clients, protocol profiles, login paths, and privileged accounts are in scope? |
| **Relevance** | Does evidence test the exact claim about issuer, binding, session, or permissions, or merely show login worked? |
| **Freshness** | Do results match the running release, libraries, metadata, keys, and trust registry? |
| **Completeness** | Does the population miss local accounts, alternate IdPs, brokers, old SAML paths, or break-glass accounts? |
| **Provenance** | Which person/tool generated test reports, where do source configs/logs live, and what are the timestamps? |
| **Integrity** | Are artifacts protected against unauthorized tampering, with access logs and versioning? |
| **Repeatability** | Are synthetic tokens, test setups, expected/observed outputs, and safe reproduction steps recorded? |
| **Confidentiality** | Does evidence strip access tokens, session cookies, keys, or unnecessary PII? |
| **Limits** | Are out-of-scope paths, untested issues, parser bugs, or missing logs disclosed? |

### Point-in-time vs. period-of-time

Inspecting issuers/clients during an audit proves configuration state **at that moment**, not that **throughout the quarter** every metadata edit was approved. To draw period conclusions, collect change histories for trust entries, key rotations, deprovisioning, log monitoring, and exception records across the period.

### Counting coverage with the right denominator

A report claiming "10/10 tenants pass SSO" is invalid if an 11th tenant uses local login or one customer has **two IdPs and a SAML fallback** left uncounted. Reconcile populations across tenant registries, IdP connections, client registrations, and actual access flows.

## 21. Incident response for Federation

Federation incidents often carry a large **blast radius** because a single IdP or broker serves many applications.

### Scenario 1: Suspected signing key compromise

The risk is another party forging assertions/tokens accepted by RPs under qualifying conditions. IdP and RP must coordinate:

1. Verify scope of compromised keys, issuers, clients, and exposure window.
2. Restrict/revoke trust in suspected keys per authorized runbooks.
3. Rotate keys and metadata from trusted sources; verify acceptance of new keys and rejection of invalid keys.
4. Assess issued sessions/tokens, potential session invalidation needs, logs, and impact investigation.
5. Test affected RPs, preserve evidence, and determine residual risk.

Never **disable signature verification or skip issuer validation** as an availability measure.

### Scenario 2: IdP outage

Users cannot establish new sessions while existing RP sessions remain active. Depending on business classification, define:

- Risk acceptance criteria for inability to start new logins.
- Behavior of open sessions, time/privilege constraints.
- Controlled break-glass access to sustain critical functions if approved.
- Notification, customer support, and trust re-verification workflows once the IdP recovers.

**Never auto-fallback to weak passwords or another IdP** without controlled design and approval; a fallback is an independent auth path requiring its own threat model and evidence.

### Scenario 3: Misbound local account or wrong tenant

Prioritize blocking/revoking erroneous access, preserving audit events, identifying accessed sessions/data, assessing customer impact, and fixing the mapping root cause. Updating display emails is insufficient; remediate **binding records, active sessions, cached permissions, and API/export paths**.

## 22. Responsibilities and RACI in a Federation program

| Role | Primary responsibility |
| --- | --- |
| **Federation control owner / IAM owner** | Defines trust policies, IdP/RP configurations, metadata/key lifecycles, review criteria, and evidence. |
| **RP application owner** | Account binding, sessions, role mapping, tenant/object authorization, implementation, and testing. |
| **Customer/partner IdP owner** | Identity governance, authentication, contracted attributes, key rotations, and IdP incident response. |
| **Data/business owner** | Defines data, privileges, and impact if tenant or account is misbound. |
| **Security architect / threat modeling lead** | Reviews trust boundaries, protocols, profiles, and risk scenarios. |
| **Security assurance / assessor** | Evaluates design/operating effectiveness, coverage, evidence quality, and deviations. |
| **Risk owner** | Decides risk treatment or acceptance within authority. |
| **Operations / incident response** | Monitors and handles login outages, account abuse, compromises, and runbook recovery. |
| **Legal/privacy/compliance** | Defines requirements for personal data, partners, logs, contracts, and notifications where applicable. |

### Example RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Federation owner | RP owner | Partner IdP owner | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Approve trust contract and issuer/client | **A/R** | C | C | C | I |
| Verify subject-account/tenant binding | C | **A/R** | C | C | I |
| Define claim/role mapping and object authz | C | **A/R** | C | C | I |
| Manage IdP-side signing key lifecycle | C | I | **A/R** | C | I |
| Independent testing and evidence conclusions | C | C | C | **A/R** | I |
| Accept residual risk within authority | C | C | C | C | **A/R** |

This RACI illustrates a B2B contract. A customer's IdP owner may sit outside the SaaS provider's internal RACI; in that case, **explicitly document contractual responsibility boundaries and contacts** rather than assuming the SaaS provider can modify customer IdPs directly.

## 23. Continuous Federation Assurance in the SDLC

Federation trust is not verified just once at onboarding. Continuous change sources include SDK libraries, IdP metadata, key rotations, new customers, role mappings, session policies, and provisioning workflows.

~~~mermaid
flowchart TD
    A["Inventory partners / trust / data flows"] --> B["Security requirements + risk scenarios"]
    B --> C["Protocol, identity binding and authorization controls"]
    C --> D["CI tests + config / trust verification"]
    D --> E["Production telemetry + evidence"]
    E --> F{"Claim met within scope?"}
    F -- "No" --> G["Finding / incident / remediation"]
    G --> H["Retest + residual risk review"]
    H --> C
    F -- "Yes" --> I["Time-scoped assurance conclusion"]
    I --> J["New IdP / key / claim / tenant / SDK change"]
    J --> B
~~~

### Lifecycle stage activities

| Stage | Activity | Evidence |
| --- | --- | --- |
| **Design** | Identify actors, trust, flows, data, requirements, MFA/step-up, and provisioning. | Threat model, draft trust registry, claim contract. |
| **IdP Onboarding** | Verify partner, issuer, client, endpoints, certificates, account linking. | Approvals, metadata validation, negative tests. |
| **Development** | Use maintained SDKs; test identity mapping and authorization. | Code reviews, regression tests, dependency evidence. |
| **CI/CD** | Test protocol/role mapping, block out-of-process trust edits. | Test runs, config diffs, reviews, and deploy IDs. |
| **Operations** | Monitor login outcomes, key errors, callback errors, deprovision/session drift. | Security events, dashboards, alert tests, JML reconciliation. |
| **Audit/review** | Reconcile populations, negative tests, change/exception results. | Evidence packs, findings, retests, scoped conclusions. |
| **Incident** | Lock/revoke affected trust, investigate account binding, handle sessions. | Incident timelines, preserved evidence, risk decisions. |

### Reassessment triggers never to ignore

- Changes to IdP issuer/entityID or metadata source.
- Signing key/certificate rotations, expirations, or suspected compromises.
- Changes to Client IDs, redirect URIs, ACS endpoints, or protocol profiles.
- Adding tenants, brokers, or local/fallback login paths.
- Changes to group/role claim mappings, subject identifiers, or account linking.
- Changes to MFA/step-up rules, timeouts, sessions, or deprovisioning.
- Vulnerabilities in SDKs, JWT/XML libraries, or updated trust policies.
- Detecting cross-tenant access, account takeover, login CSRF, or token replay.
- Prior test evidence no longer matching current releases/production.

### Monitoring metrics

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Trusted connections inventory coverage** | % of issuer/client/tenant connections governed with owners. | Incomplete inventories create false 100% rates. |
| **Trust config drift** | Out-of-process edits to issuers/keys/redirects/claims. | Zero alerts if collectors lack visibility. |
| **Protocol negative test coverage** | How many flows/tenants/clients tested wrong issuer/audience/state/replay. | Passing happy paths cannot replace negative tests. |
| **Account linking exceptions** | Collisions, manual approvals, unusual account recoveries. | One incident may outweigh statistical counts. |
| **Deprovision propagation time** | Time from trigger until privileges/sessions actually disable per rules. | IdP disable event does not equal RP privilege loss. |
| **Key rotation success / failure** | Ability to rotate keys without dropping validation or exceeding outage targets. | Rotation tests must consider real clients and versions. |
| **Federated login denial / anomalous rate** | Helps spot misconfigs or attacks. | Denial spikes can stem from IdP bugs; requires triage and context. |
| **Open findings / expired exceptions** | Tracks trust paths lacking evidence or past due dates. | Acceptance does not mean effective control. |

## 24. Exceptions, missing evidence, and residual risk

A customer might run an older IdP lacking required flows or attributes. The RP might lack full SLO or deprovisioning event ingestion. These gaps must be **documented and decided transparently**.

Exception records must capture:

1. **Trust/tenant/client ID** and the unmet security requirement.
2. **Threat scenario**, in-scope data/users, and expected consequences.
3. **Current controls** operating with appropriate evidence.
4. **Technical limitations**, such as lacking logout callbacks or MFA freshness signals.
5. **Compensating controls** if any, and evidence of how they reduce risk.
6. **Remediation owner, deadline, target state, and retest plan**.
7. **Risk owner or authorized party** decision with scope, expiry, and review triggers.

**Current residual risk** is the risk remaining with currently operating controls; **target residual risk** is the expected level after unverified future plans. A promise to "upgrade the IdP next quarter" does not lower current risk.

Not every legal/contractual requirement can be waived via internal signature. When third-party obligations or sensitive data are involved, consult authorized authorities.

## 25. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "SSO login works, so Federation is safe." | Happy paths do not prove token validation, linking, tenant isolation, or lifecycle controls. |
| "A signed token is enough." | Issuer, audience, timing, binding, and exact recipient/transaction are required. |
| "OAuth 2.0 itself is user login." | OAuth 2.0 mainly addresses authorization; OIDC adds the authentication layer. |
| "ID Tokens can be sent to APIs like access tokens." | APIs must use credentials/tokens with the right audience and purpose per design. |
| "Email is a unique stable ID." | Emails change or get recycled; linking requires trusted issuer/sub and tenant context. |
| "Verified issuer suffices to identify tenant." | One issuer can serve multiple tenants; tenant binding must be verified. |
| "IdP sends admin, so SaaS must grant admin." | The RP needs approved mappings and resource authorization. |
| "IdP has MFA, so all RP ops have high assurance." | Method, timestamp, claim semantics, and step-up must be verified when needed. |
| "IdP logout means all sessions vanished." | RP sessions and revocation lifecycles can be independent and require end-to-end tests. |
| "Deprovisioning at the IdP is enough." | Local sessions, API keys, user mappings, and RP permissions must be addressed. |
| "Any metadata over HTTPS is trustworthy." | Metadata/key sources must be registered and trust-controlled. |
| "When the IdP errors, skip signature verification so users can log in." | That severely degrades controls; use an approved availability runbook instead. |
| "Every invalid token must always return the same error." | Responses may vary per protocol, while avoiding sensitive leaks or erroneous acceptance. |
| "Screenshot of SSO enabled is sufficient evidence." | Actual configs, tests, populations, versions, periods, and limitations are needed. |
| "Correct config today proves the whole quarter was right." | Requires change history, monitoring, and period-scoped evidence. |

## 26. Practical Federation assessment checklist

1. **Scope:** are all tenants/IdPs, clients/SPs, brokers, protocol flows, and local fallbacks inventoried?
2. **Trust:** do every issuer/entityID and metadata/keys have clear provenance, owners, approvals, and expirations?
3. **Binding:** do login transactions bind to the right client/tenant; does subject mapping avoid relying solely on email?
4. **Protocol:** are signatures, issuers, audiences, lifetimes, callbacks/recipients, state, PKCE, and nonce/InResponseTo/anti-replay validated per flow?
5. **Claims:** do attributes/MFA signals have semantic contracts, trusted sources, and allowlists?
6. **Authorization:** does role mapping follow least privilege with object/tenant, SoD, and export/batch tests?
7. **Sessions:** are cookies, fixation, lifetimes, step-up, logout, deprovisioning, and token/session revocation verified?
8. **Lifecycle:** do JIT/SCIM/manual invitations and JML have owners, sync-error handling, and audits?
9. **Incident/availability:** are key compromise, rotation, IdP outages, and account takeover covered by rehearsed runbooks?
10. **Audit:** do security events record source, trust/tenant, principal, outcome, and correlation without storing tokens/secrets?
11. **Evidence:** are negative test cases, provenance, releases, scope, periods, and limitations documented?
12. **Governance:** do findings, evidence gaps, exceptions, remediation, retests, and residual risk have authoritative decisions?

## 27. Exercises and solution hints

### Exercise A — Valid token yet wrong audience

An ID Token carries a valid signature from IdP A, yet `aud` targets a CRM app. Invoice SaaS accepts it and creates a session because it checks only signatures.

**Hint:** This is a **token audience validation / token substitution** flaw. The RP must reject tokens unless the audience targets the registered OIDC client; verify issuer, transaction binding, expiry, and other claims. Evidence includes wrong-audience negative tests, validator configs, and rejection logs.

### Exercise B — Two employees sharing an email

A former employee of A moves to B and uses IdP B with an email matching an old SaaS account. The RP auto-logs into Tenant A's account.

**Hint:** Flawed **email-based account linking** and tenant binding. Require federation keys from trusted issuer/subject with tenant context, approved IdP-switch workflows, and old-permission checks; investigate accessed data and revoke erroneous sessions.

### Exercise C — IdP emits "admin" role claim

Customer B configures a custom `admin` claim, and the RP maps every `admin` to `PlatformAdmin`.

**Hint:** Never trust claims as absolute privileges. Bind mappings to IdP/tenant, contracts, and approved maps; isolate platform admin rights from tenant admins; test forged, missing, and novel claim values.

### Exercise D — MFA at IdP yet sensitive transactions skip step-up

A user authenticated hours ago. SaaS permits changing payout accounts based on an active session and a claim showing past MFA use.

**Hint:** Define requirements for **authentication freshness and method per action**; require reauthentication/step-up, check `auth_time`, and verify agreed assurance signals. Never infer MFA remains fresh solely because a session is alive.

### Exercise E — New signing key breaks logins

The IdP rotates its signing key. The RP fails to fetch new metadata, so operations proposes disabling signature checks for 24 hours.

**Hint:** Never drop validation. Use incident runbooks, trusted JWKS/metadata sources, and proper rotation policies; verify new keys and retire old keys per agreement while monitoring availability and safeguarding trust.

### Exercise F — Disabled at IdP yet RP session stays alive

A departing employee is locked at the IdP, yet still accesses Invoice SaaS via a previously received cookie.

**Hint:** IdP deactivation does not auto-delete RP sessions. Design JML/deprovisioning, local session expiration/revocation, revalidation policies, and negative tests with old sessions; measure access-loss latency per path.

### Exercise G — SAML assertion reused

A SAML app accepts a prior assertion again and starts a new session, even though it does not match any active AuthnRequest.

**Hint:** Check expiration, `InResponseTo` per flow, `SubjectConfirmation`, recipient/audience, replay caches, and explicit handling for IdP-initiated flows if permitted. Never merely check signatures and reuse assertions.

### Exercise H — Dashboard reports 100% SSO pass

A team tests 12 OIDC connections and all logins succeed. Later, a legacy SAML portal and a local admin login are found outside the list.

**Hint:** Incomplete population and happy-path-only testing; conclusions must be scope-bounded. Inventory all flows, assess SAML/local fallbacks, negative cases, and actual linking/authorization points.

## Conclusion

**Federation** lets systems trust authentication outcomes and identity attributes across domains, yet introduces risks across **trust configurations, token/assertion validation, subject-account linking, tenant binding, claims, authorization, login sessions, and account lifecycles**. OIDC/SAML provide exchange and verification mechanisms; true security depends on how they are configured and how the RP consumes verified information. In **SECURITY_SECURITY_ASSURANCE**, concluding a Federation control is effective is justified only when **claims match specific scopes, supported by negative tests, current configs, audit trails, quality evidence, owners, exception handling, retests, and continuous residual risk assessments**. It is necessary to prove **the right identity, the right trusted source, the right tenant, the right privileges, and the right timing**—not merely that a user logged in via SSO.
