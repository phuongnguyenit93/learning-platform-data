# FAL3: Assuring Identity Federation with Proof of Authenticator Control

## 1. What Problem Does FAL3 Solve?

In a federated login system, applications typically do not verify a user's password directly. An **Identity Provider (IdP)** authenticates the user and then issues an **assertion** for the **Relying Party (RP)** to establish a login session. For example, an enterprise admin portal is the RP, while the centralized login system is the IdP.

The signature on an assertion helps the RP verify the issuer and integrity. However, that signature does not by itself prove that the person completing the transaction at the RP controls an authenticator belonging to the subject named in the assertion. If the design permits using assertions as bearer artifacts, an attacker may try to steal, inject, or use assertions out of context to impersonate the user.

**FAL3 — Federation Assurance Level 3** adds a critical constraint: beyond verifying the assertion, the RP must verify the user controls an authenticator via a holder-of-key or bound authenticator mechanism. This is the highest of the three FAL levels in NIST SP 800-63C-4. The transaction must satisfy all applicable requirements, not merely have a data field stating it achieved FAL3. [Source: NIST SP 800-63C-4, Section 2](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

Within an identity and access management (IAM) platform, FAL3 connects three pieces often deployed separately: centralized login, user authenticators, and application sessions. It is especially useful when designing privileged access, yet must still coordinate with account provisioning, permission lifecycles, RBAC/ABAC, auditing, and the principle of least privilege.

After this lesson, learners will be able to:

- Distinguish FAL3 from IAL3, AAL3, and enabling MFA at the IdP.
- Explain the difference between holder-of-key and bound authenticators.
- Read a login flow and pinpoint when the RP is allowed to create an FAL3 session.
- Identify points where assurance is easily lost during authenticator enrollment, recovery, key rotation, and session management.
- Evaluate an OIDC or SAML design without equating protocol names with actual assurance levels.

## 2. Lock In the Standard Version Before Designing

This lesson uses **NIST SP 800-63C-4** as its foundation. This detail must be explicitly noted in architecture documentation because FAL tier descriptions changed across revisions.

In SP 800-63C from the SP 800-63-3 suite, the summary table described FAL2 as a bearer assertion signed and encrypted to the RP; FAL3 was a holder-of-key assertion signed and encrypted to the RP. SP 800-63C-4 describes tiers across more attributes, emphasizes protection against assertion injection, and permits bound authenticators at FAL3. One must not mix the old version's table with the new version's workflows and treat it as the same compliance profile. [Source: previous SP 800-63C FAL table](https://pages.nist.gov/800-63-3/sp800-63c.html#sec4), [SP 800-63C-4 FAL table](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

In Revision 4, assertion encryption still plays a data protection role and may be required by trust agreements or deployment choices. Yet merely seeing a JWE, an encrypted SAML assertion, or a TLS connection is insufficient to conclude a transaction achieved FAL3. Assertion validation, transaction binding, and authenticators at the RP must all be examined. [Source: NIST SP 800-63C-4, Section 3.13](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#assertion-protection).

## 3. Roles and the Three Assurance Axes

### 3.1. Who Is Responsible for Which Part?

| Component | Responsibility in the Federated Login Example |
| --- | --- |
| Subscriber | User holding an account and using an authenticator to authenticate |
| Credential Service Provider (CSP) | Manages accounts, identity proofing processes, and authenticator binding per applicable model |
| IdP | Authenticates users, issues assertions to RPs per trust agreements |
| RP | Validates assertions, resolves local accounts, verifies authenticators required for FAL3, and creates sessions |
| User agent | Browser or app forwarding messages; not a trusted source to self-assert assurance levels |

The CSP and IdP may be operated by the same organization, yet the two roles must be distinguished when assigning responsibilities. This lesson focuses on the enterprise shared-IdP model; separate requirements for user-controlled identity wallets must be further evaluated if deploying that model. [Source: NIST SP 800-63C-4, Sections 3.1–3.2](https://pages.nist.gov/800-63-4/sp800-63c/Federation/).

### 3.2. IAL, AAL, and FAL Answer Three Different Questions

| Axis | Primary Question | Cannot Automatically Infer |
| --- | --- | --- |
| IAL — Identity Assurance Level | How thoroughly was the account holder's identity proofed? | Does not decide whether the federation transaction resists assertion theft |
| AAL — Authentication Assurance Level | Which assurance level do authentication and authenticator management satisfy? | Does not automatically prove the RP verified an authenticator outside the assertion |
| FAL — Federation Assurance Level | How is the transaction transferring authentication results from IdP to RP protected? | Does not automatically grant business permissions or establish IAL3/AAL3 |

A user can authenticate with a very strong mechanism at the IdP while the RP receives results through a transaction not meeting FAL3. Conversely, a transaction achieving FAL3 does not mean the account underwent identity proofing at IAL3.

Therefore, policies must specify each required axis. For example, an organization might choose IAL2, AAL2, and FAL3 for a function after risk assessment; this is an example of how to express policy, not a mandatory default combination for every system. [Source: NIST SP 800-63C-4, Section 2.5](https://pages.nist.gov/800-63-4/sp800-63c/fal/#requesting-and-processing-xals).

## 4. Foundational Conditions of an FAL3 Transaction

FAL3 inherits requirements of lower tiers except where replaced by specific or stricter requirements. The following table summarizes key differences of Revision 4 without replacing the full standard.

| Property | FAL1 | FAL2 | FAL3 |
| --- | --- | --- | --- |
| Assertion audience | May target multiple RPs; single RP recommended | Single RP | Single RP |
| Replay protection | Required at each RP | Required | Required |
| Assertion injection protection | Recommended | Required; RP-initiated transaction | Required; RP-initiated transaction |
| Trust agreement | May be subscriber-established or pre-established | Pre-established prior to transaction | Pre-established prior to transaction |
| Party identity and key establishment | Dynamic or manual | Dynamic or manual | Manual identity establishment, bound to verification keys via trusted mechanisms |
| Presentation method | Bearer assertion | Bearer assertion | Holder-of-key assertion or bound authenticator |

[Source: NIST SP 800-63C-4, Table 1 and Sections 2.2–2.4](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

When translating the table into design, understand these points:

1. **The assertion must actually be valid.** The RP verifies signature, expected issuer, audience, validity window, nonce, replay protection, and agreement conditions. Good authenticators do not compensate for trusting an unauthorized issuer.
2. **The transaction must bind to an RP-initiated request.** A callback containing a valid assertion not belonging to a pending transaction can still be an injection attempt. At FAL2 and above, the assertion must contain the RP request's nonce.
3. **Trust agreements precede transactions.** Agreements must clarify assurance levels, shared attributes, accepted algorithms and keys, authenticator types, operational duties, and incident handling.
4. **Trust establishment does not rely on self-asserted URLs inside tokens.** At FAL3, CSP, IdP, and RP identifiers are manually established, each explicitly bound to verification keys. Delivering or loading keys can still be automated via already-trusted mechanisms; it does not mean every key rotation requires manual copy-pasting.
5. **Federation identifiers contain no plaintext PII at FAL2 and above.** RPs must also scope subjects within issuers, avoiding merging two people from two IdPs merely due to matching subject values or emails.
6. **The RP must verify an authenticator outside the assertion.** An FAL3 indicator inside a message is a requirement to process, not proof that the RP finished processing it.

[Source: NIST SP 800-63C-4, Section 2](https://pages.nist.gov/800-63-4/sp800-63c/fal/), [Section 4.9 on assertion contents and validation](https://pages.nist.gov/800-63-4/sp800-63c.html#assertion-contents).

## 5. Two Ways to Verify an Authenticator at the RP

### 5.1. Holder-of-Key Assertion

With **holder-of-key (HoK)**, the assertion designates the authenticator the RP must check, such as a user's public key or certificate identifier. The user must prove control over that authenticator to the RP.

For example, an employee has a smart card containing a private key. The IdP issues an assertion naming the corresponding certificate. At the RP, an appropriate cryptographic authentication process proves the employee controls the private key, and the RP matches the verified authenticator against the information signed by the IdP in the assertion.

The RP must verify both propositions:

- The assertion is valid and designates the exact authenticator to be used.
- Received evidence actually belongs to that authenticator within the right authentication context at the RP.

A string containing a thumbprint is not proof of key possession. Similarly, uploading a public certificate to the RP only supplies public data; anyone can copy a certificate without holding the private key. In the HoK model, the designated authenticator must use an appropriate phishing-resistant mechanism. This authenticator may differ from the one used at the IdP. [Source: NIST SP 800-63C-4, Sections 3.15 and 3.17](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#holder-of-key-assertions).

### 5.2. Bound Authenticator

With a **bound authenticator**, the RP manages the binding between the local account and the authenticator. The IdP's assertion carries an indicator that the RP must verify a bound authenticator to complete the FAL3 transaction. The RP looks up the authenticator bound to the account and verifies the user controls that authenticator.

For example, an employee uses a WebAuthn-capable security key:

- When authenticating at the IdP, the device uses credentials and keys dedicated to the IdP.
- When authenticating at the RP, the device uses separate credentials and keys dedicated to the RP.
- Even though the user operates the same physical device, the two parties see two distinct keys. The IdP does not need to know the private key at the RP.

A bound authenticator must use a phishing-resistant mechanism, be uniquely bound to one subscriber at the RP, and have a trustworthy basis for the RP to evaluate its security properties. This step cannot be replaced with a password or OTP simply because they are prompted on a second screen. Selecting a specific WebAuthn credential type must still satisfy applicable authenticator policies and deployment requirements. [Source: NIST SP 800-63C-4, Section 3.16](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#bound-authenticators), [Example 9.7](https://pages.nist.gov/800-63-4/sp800-63c/examples/#fal3-with-a-non-pki-bound-authenticator).

### 5.3. Comparing Binding Approaches

| Question | Holder-of-Key | Bound Authenticator |
| --- | --- | --- |
| Where does the RP learn which authenticator to verify? | Authenticator identifier in the assertion | Authenticator binding in the RP account |
| What must the assertion express? | Reference to the authenticator whose control must be proved | Requirement to use a bound authenticator at the RP |
| Who manages the binding at the RP? | RP processes the reference in the assertion per trust agreement and account resolution rules | RP directly manages the account–authenticator binding |
| Typical example | Smart card and certificate in an appropriate PKI environment | WebAuthn credential bound to the RP account |
| Common pitfall | Matching only the certificate name without verifying key control | Allowing new keys to be bound via any arbitrary SSO session and using them for privileged access |

Both approaches require a valid assertion and valid authenticator proof before completing an FAL3 session. A failure in one step must not become grounds to silently degrade to bearer login for resources requiring FAL3.

## 6. Sample Flow: SSO Combined with a Bound Authenticator

Suppose the admin portal already has Lan's account and a properly enrolled bound authenticator. The portal requires FAL3 for administrative access sessions. The diagram below illustrates the logical flow; message encapsulation depends on protocols and deployment profiles.

```mermaid
sequenceDiagram
    actor U as Lan
    participant B as Browser
    participant RP as Admin Portal RP
    participant IDP as Enterprise IdP
    participant K as Lan's Authenticator
    U->>B: Open admin portal
    B->>RP: Initiate login
    RP->>RP: Create transaction, nonce, and pending state
    RP-->>B: Redirect to IdP with assurance request
    B->>IDP: Submit authentication request
    IDP->>U: Authenticate per required AAL
    IDP-->>RP: Assertion within agreed protocol flow
    RP->>RP: Validate assertion and transaction
    RP->>RP: Resolve account and bound authenticator
    RP-->>B: Prompt authenticator auth at RP
    B->>K: Execute RP's challenge
    K-->>B: Return cryptographic result
    B->>RP: Submit authenticator result
    RP->>RP: Verify challenge, context, and bound key
    alt Both assertion and authenticator are valid
        RP->>RP: Complete transaction, create FAL3 session
        RP-->>B: Establish application session
    else Any step fails
        RP-->>B: Deny FAL3 session
    end
```

The decision point lies between receiving the assertion and creating the application session. The RP needs a protected pending state to complete the authenticator step, yet that state must not yet allow the user to access administrative features as a completed FAL3 session.

If using WebAuthn, the verification library must handle signatures, challenges, origins, RP IDs, allowed credentials, and authentication flags per policy. These checks must bind to the right account and pending transaction. One should not write a standalone signature-checking function and assume it implements the entire protocol.

This is a concrete realization of requiring the RP to verify both assertion and authenticator before establishing a session, not a new protocol. [Source: NIST SP 800-63C-4, Sections 3.9 and 3.17](https://pages.nist.gov/800-63-4/sp800-63c/Federation/), [Example 9.7](https://pages.nist.gov/800-63-4/sp800-63c/examples/#fal3-with-a-non-pki-bound-authenticator).

## 7. Enrolling, Adding, Losing, and Revoking Authenticators

### 7.1. Initial Authenticator Binding Is a Trust Boundary

If an attacker can bind their own key to Lan's account, verifying the key on subsequent logins only proves the attacker holds the mis-bound key. Therefore, the authenticator lifecycle is an essential part of FAL3 design.

NIST distinguishes RP-issued authenticators from subscriber-provided authenticators:

- **RP-issued:** the RP needs an independent way to determine the authenticator recipient is indeed the account subject, follow proper authenticator binding procedures, and store the authenticator identifier in the RP account.
- **Subscriber-provided:** the RP can support a binding ceremony to establish initial binding, with dedicated constraints rather than using an ordinary add-key page.

During the initial binding ceremony for a subscriber-provided authenticator:

1. The RP processes an assertion satisfying the remaining FAL3 requirements and explicitly indicating intent to use a bound authenticator.
2. The RP establishes a session solely for the binding ceremony, immediately requesting presentation and authentication of the proposed authenticator.
3. Upon successful verification, the RP stores the authenticator identifier and binds it to the transaction's exact account.
4. The ceremony session has a maximum timeout of **5 minutes** and must not be used as an authenticated session for any other purpose.
5. The RP immediately requests a fresh FAL3 assertion from the IdP, then prompts for and verifies the newly bound authenticator before completing the application session.

This is an initial binding workflow permitted by the standard, acknowledging trust-on-first-use risks. It does not mean every key addition may bypass existing authenticators. If the account already has a bound authenticator, a binding ceremony to add a subscriber-provided authenticator must use an existing authenticator to achieve FAL3 in the initial authentication step. [Source: NIST SP 800-63C-4, Sections 3.16.1–3.16.2](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#bound-authenticators).

### 7.2. Replacing and Revoking Authenticators

When adding or removing a bound authenticator, the RP must notify the user via an appropriate out-of-band channel. When removing an authenticator, the RP must terminate all active FAL3 sessions of the subscriber and require reauthentication from the IdP at FAL3. The RP must not force the user to authenticate with the exact authenticator being removed, as that device may be lost or compromised. If no bound authenticators remain, the user cannot achieve FAL3 this way until a new authenticator is bound. [Source: NIST SP 800-63C-4, Section 3.16](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#bound-authenticators).

For an admin portal, operational procedures may add support verification, approvals for privileged accounts, change audit logs, and a pre-registered backup authenticator. These are risk-management design choices suited to context, not excuses to bypass binding ceremony requirements.

An email recovery path can help initiate incident verification, yet must not immediately turn into permission to bind a new key and gain admin access. If policy permits a lower-assurance recovery mode, that mode must be explicitly recorded and must not carry the FAL3 label for operations requiring FAL3.

## 8. Do Not Confuse Three Types of Keys

| Key Type | Controlling Party | What Does It Prove? |
| --- | --- | --- |
| Assertion signing key | IdP | Assertion comes from trusted IdP and was not tampered with |
| RP client authentication key | RP | Caller to token endpoint or corresponding service is the registered RP |
| User's authenticator key | User via authenticator | Authenticating person controls the authenticator needed for the FAL3 transaction |

For example, an RP using a private-key JWT to authenticate to the token endpoint is an RP authentication measure. That key resides on the RP server; it does not prove Lan controls Lan's authenticator.

Similarly, TLS between two servers protects transport and can authenticate the server or client of the connection. If the client is the RP server, that client certificate does not substitute for user authenticator evidence. In an HoK design using a smart card, it must be clearly established which connection proves the subscriber's key and across which trust boundaries the RP receives that proof.

## 9. FAL3 When Deploying OIDC, SAML, and API Protection

### 9.1. OIDC

In OIDC, the **ID Token** is the assertion serving sign-in. Authorization Code Flow, PKCE, nonces, callback binding, and client authentication are vital components of a secure design, yet on their own they do not prove the user presented an authenticator to the RP per FAL3 requirements.

NIST SP 800-63C-4 notes that ID Tokens can carry claims needed for holder-of-key or bound authenticators, yet at publication time no industry-standard profile existed for this. Thus, when building an OIDC solution, parties must explicitly agree on how requirements, assertion contents, and verification obligations are represented; do not treat a custom claim as a universal OIDC convention. [Source: NIST SP 800-63C-4, Section 9.1](https://pages.nist.gov/800-63-4/sp800-63c/examples/#mapping-fals-to-common-federation-protocols).

`acr` and `amr` can help convey authentication context or methods per an agreed profile. The RP still needs to know what those values mean, which policy they satisfy, and whether the authenticator step at the RP has completed. A string containing the word `mfa` or the number `3` does not replace those checks.

### 9.2. SAML

SAML has a Holder-of-Key profile that can suit the assertion portion of FAL3 when paired with other deployment choices. However, choosing an appropriate SubjectConfirmation method is only part of the work. The SP/RP must validate signed contents, recipient/audience, timestamps, request–response binding, replay protection, and authenticator evidence per the applicable profile. [Source: NIST SP 800-63C-4, Section 9.1](https://pages.nist.gov/800-63-4/sp800-63c/examples/#mapping-fals-to-common-federation-protocols).

### 9.3. Access Tokens and Workload Identities

A sender-constrained access token protects API calls by requiring additional key proof. The API caller's key must be distinguished from the user's authenticator key in the login transaction. NIST gives an example where a system might both require a holder-of-key assertion for FAL3 and use sender-constrained access tokens for APIs; the two mechanisms protect different relationships. [Source: NIST SP 800-63C-4, Section 9.1](https://pages.nist.gov/800-63-4/sp800-63c/examples/#mapping-fals-to-common-federation-protocols).

Similarly, a workload using a certificate or private key to access services does not automatically constitute a user login transaction achieving FAL3. When evaluating workload identity, define subject type, identity issuance and revocation mechanisms, key holders, and delegation models, rather than transferring an FAL3 label from an SSO flow onto every cryptographically protected connection.

## 10. RP-Side Processing Model

The pseudocode below outlines processing boundaries when the account already has a bound authenticator. It is not an OIDC, SAML, or WebAuthn library and does not replace protocol verifiers.

```text
When starting login:
    create short-lived transaction bound to browser context
    store expected issuer, audience, nonce, and required policy
    redirect federation request to pre-configured trusted IdP

When receiving federation response:
    find pending transaction; reject if missing or expired
    validate response per protocol and verify assertion
    check issuer, audience, timestamps, nonce, and replay protection
    check assurance levels meet trust agreement and policy
    require assertion explicitly indicates bound authenticator mode
    resolve account via verified federation identifier
    reject if account is disabled
    fetch account's set of active bound authenticators
    if empty: route to permitted enrollment flow, do not issue FAL3 session
    generate fresh challenge bound to this account and transaction
    store pending authenticator state; do not grant FAL3 app permissions yet

When receiving authenticator result:
    require transaction is still valid and incomplete
    verify result using appropriate protocol verifier
    verify exact challenge, RP context, and bound authenticator
    re-check account and authenticator status
    if failed: reject completion, do not silently downgrade assurance level
    if succeeded:
        complete transaction and consume challenge exactly once
        ensure concurrency handling cannot create multiple sessions from one result
        create or replace app session to reflect FAL3 outcome
        store audit evidence and enforce authorization policy
```

Replay protection may require storing assertion identifiers or equivalent state depending on the protocol. In multi-instance systems, recording usage and completing transactions must execute consistently across instances. Keeping local memory on a single instance could allow the same result to be accepted on another instance.

Suggestions like re-checking account status at the final step or atomic handling upon completion are implementation practices to prevent state races; specify them according to real architecture. They complement the standard's verification requirements.

## 11. FAL3 Sessions and Access Permissions Are Two Related Decisions

Suppose Lan completed an FAL3 transaction to enter the admin portal. That does not automatically give Lan permission to modify every IAM policy.

| Decision Step | Example in Admin Portal |
| --- | --- |
| Identify account | Valid assertion maps to Lan's account at the RP |
| Verify assurance | Transaction and authenticator meet FAL3 policy |
| Check account | Lan is still employed and account is not locked |
| Check permissions | RBAC permits Lan's role to manage a specific resource group |
| Check conditions | ABAC requires matching tenant, resource scope, and approval conditions |
| Record operation | Logs capture who changed what, when, and based on which session |

The RP should retain enough context to know which transaction created the session, which assurance levels were achieved, and which authenticator was verified, instead of merely storing `loggedIn = true`. If a feature requires FAL3 and the current session does not satisfy it, the RP must run the assurance-elevation flow and allow the feature only after the flow succeeds.

Do not treat the assertion lifetime as the RP session lifetime. Assertions have a validity window to be accepted by the RP when establishing a session; sessions have their own lifecycle subject to applicable reauthentication and session management policies. FAL3 also does not dictate a single timeout value for all applications. [Source: NIST SP 800-63C-4, Sections 4.7 and 4.9](https://pages.nist.gov/800-63-4/sp800-63c.html).

If a session cookie is stolen post-login, earlier assertion protections do not automatically protect every use of that cookie. Design still requires session protection, server-side access control, appropriate XSS/CSRF defenses, reauthentication when policy demands, and incident revocation.

## 12. Threats FAL3 Helps Mitigate and Remaining Limits

| Scenario | Related Mechanism | Limit to Understand |
| --- | --- | --- |
| Copied assertion | RP additionally requires authenticator evidence | Still need injection, replay, and session protections |
| Assertion meant for another RP | Audience checks and issuer configuration | Valid signature does not make wrong audience valid |
| Response injected into someone else's transaction | RP initiation, nonces, and state binding | Authenticators are not a reason to drop transaction bindings |
| Attacker tries a different key | Matching authenticator to account or HoK assertion | Allowing arbitrary key re-binding can break the binding |
| IdP compromised | Extra authentication at RP provides another check layer | Protection depends on key-binding model and remaining trust components |
| RP or user device compromised | Additional system and session controls required | FAL3 does not turn compromised devices or apps safe |

In a properly bound authenticator design, an attacker capable of forging assertions for Lan's account must still get past the local authenticator stored by the RP. However, if that same attacker can edit the authenticator-binding table or control the recovery path, this protection weakens substantially.

With HoK, authenticator reference info inside the assertion remains within the trust scope granted to the IdP under the trust agreement. Therefore, one should not state that every FAL3 system is immune to malicious or compromised IdPs. When analyzing risk, state clearly which components remain trusted and which data an attacker controls. [Source: NIST SP 800-63C-4, Section 2.4](https://pages.nist.gov/800-63-4/sp800-63c/fal/#federation-assurance-level-3-fal3), [Section 3.17](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#rp-processing-of-holder-of-key-assertions-and-bound-authenticators).

## 13. Application Example in IAM Governance

An enterprise allows employees to view profiles through normal SSO. Specifically, modifying production authorization policies must satisfy a higher assurance policy chosen by the enterprise, including FAL3.

The handling flow can be designed as follows:

1. User opens the policy-editing feature. Backend checks permissions and access conditions, noticing the current session does not satisfy FAL3.
2. RP initiates a new federation transaction requesting the agreed assurance levels for this operation.
3. IdP performs required authentication and returns an assertion. RP validates the assertion and prompts for the bound authenticator linked to the account.
4. After authenticator verification succeeds, RP updates server-side session context. When processing the edit command, backend re-evaluates permissions against the specific resource.
5. RP records the authentication outcome and policy change to enable investigation, approval reconciliation, and revocation when needed.

If the user loses their key, the policy-edit request stays blocked until appropriate recovery and authentication processes complete. An emergency account, if designed by the organization, carries its own policy and logs; it must not automatically count as an FAL3 session merely for being used during an incident.

This example illustrates that FAL3's practical value lies in the additional binding before creating or elevating a session. The principle of least privilege still determines which resources the user may modify afterward.

## 14. Operational Evidence to Retain

A useful log may record transaction ID, issuer, internal account identifier, assertion check outcome, HoK/bound authenticator mode, authenticator reference, verification timestamp, accepted assurance level, and rejection reason codes.

Storage design should favor minimal references sufficient for investigation, read-access protection, and suitable retention limits. Do not log private keys, OTP codes, session cookies, or full tokens just for easier debugging. Tokens and assertions can contain personal information or data useful to attackers.

Notable indicators include multiple valid assertions followed by repeated authenticator failures, attempts using credentials not belonging to the account, mismatched nonces, replays, key replacements immediately before privileged actions, and unusual spikes in incomplete binding ceremony sessions. These are operational monitoring suggestions, not standalone proof that transactions meet FAL3.

## 15. Common Misconceptions

| Claim | Correct Understanding |
| --- | --- |
| "IdP enabled MFA so all RPs achieve FAL3." | MFA at IdP does not replace the authenticator step at the RP and federation transaction requirements. |
| "Having a signed JWT is FAL3." | Signatures are only one part of assertion verification; many bindings and authenticator proofs are still missing. |
| "Using the same security key on two websites means the same cryptographic key." | One device can use distinct credentials and keys per RP. |
| "RP sending a client certificate to IdP authenticates the user at FAL3." | Must distinguish RP authentication from subscriber authenticator verification. |
| "Adding OTP after SSO is an FAL3 bound authenticator." | Bound authenticators must use phishing-resistant mechanisms per applicable requirements. |
| "PKCE or sender-constrained access tokens automatically create FAL3." | Must inspect exact key holder and protected relationship. |
| "A claim stating FAL3 is enough to create a session." | RP creates an FAL3 session only after verifying all conditions, including the authenticator. |
| "FAL3 equates to administrative permissions." | Authorization remains decided by RBAC/ABAC policies and account state. |
| "Lost key? Allow email and keep the FAL3 label." | Recovery paths must not silently bypass a resource's assurance requirements. |

FAL3 should be viewed as a property of a completed federation transaction under specific conditions. Good design clarifies which parties are trusted, which keys belong to the user, which evidence the RP verifies, and which sessions are allowed to rely on that result.

## References

- [NIST SP 800-63C-4 — Federation Assurance Level: FAL levels and xAL requirements](https://pages.nist.gov/800-63-4/sp800-63c/fal/).
- [NIST SP 800-63C-4 — Common Federation Requirements: trust agreements, sessions, HoK, and bound authenticators](https://pages.nist.gov/800-63-4/sp800-63c/Federation/).
- [NIST SP 800-63C-4 — Full text: Section 4.9 on assertion contents and validation](https://pages.nist.gov/800-63-4/sp800-63c.html).
- [NIST SP 800-63C-4 — Examples: protocol mappings, smart cards, and non-PKI authenticators](https://pages.nist.gov/800-63-4/sp800-63c/examples/).
- [NIST SP 800-63C in SP 800-63-3 suite — used only to compare previous version definitions](https://pages.nist.gov/800-63-3/sp800-63c.html).
