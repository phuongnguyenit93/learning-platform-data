# Federation Assurance Level

## 1. What Does FAL Assure?

**Federation Assurance Level — FAL** is the assurance level for an identity federation transaction: how authentication results and identity information are conveyed from an identity provider to a relying party, and then verified to establish the right session for the right subject.

In an IAM system, users may sign in at an **Identity Provider — IdP**, while an application acts as a **Relying Party — RP**. The RP receives an assertion—a verifiable statement about an account or authentication event. In OIDC, an ID token is a form of assertion; in SAML, there is a SAML assertion. FAL focuses on the trustworthiness of this federation process, not just the sign-in action at the IdP. [NIST: Introduction](https://pages.nist.gov/800-63-4/sp800-63c/introduction/)

For example, a user authenticates strongly at the IdP, yet the application accepts a response issued for a different application. The initial authentication step may be sound, while incorporating that result into a session at the RP is flawed. This is the type of gap federation design must address.

This lesson uses **NIST SP 800-63C-4, final release July 2025**, as the baseline for terminology and requirements. Always specify the version when discussing FAL because this revision's requirements have changed compared to the previous version. [Official publication information](https://csrc.nist.gov/pubs/sp/800/63/c/4/final)

The goal is to understand FAL1, FAL2, and FAL3, distinguish FAL from other assurance levels, and know what evidence is required before claiming an integration meets a specific level.

## 2. Distinguishing FAL from IAL, AAL, and Access Permissions

The three assurance axes answer different questions:

| Axis | Focus | Illustrative Question |
|---|---|---|
| Identity Assurance Level — IAL | Process of proving and binding the applicant to the claimed identity | Through which process was this account linked to a real-world identity? |
| Authentication Assurance Level — AAL | Proving control of an authenticator bound to an account | What assurance level does this authentication event have? |
| Federation Assurance Level — FAL | Protecting the transaction transferring and receiving identity evidence | Did the RP receive and properly process evidence for this transaction? |

Levels are selected based on service risk and functionality. There is no general rule that the three numbers must be equal. [NIST: Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

A practical perspective is separating three evidence dossiers: identity enrollment evidence, authentication evidence, and federation handling evidence. Complete documentation in the first dossier does not automatically fill gaps in the third.

**Authorization** is a separate question: what a subject may do on which resources. A session meeting FAL requirements can still be denied because the user lacks an approver role, does not belong to the resource's tenant, or is attempting to self-approve a request they created.

Therefore, do not use an FAL label as a business role like `admin` or treat it as grounds to bypass RBAC, ABAC, and the principle of least privilege.

## 3. Risks to Identify

### 3.1. Forged or Altered Assertions

The RP must determine that evidence originates from an accepted issuer and has not been modified. Merely decoding a JWT's contents or reading a username in XML does not prove the evidence is valid.

### 3.2. Wrong Recipient

An assertion intended for application A must not be automatically accepted at application B. If recipient scope is ignored, a response valid in one place can be misused in another.

### 3.3. Replay and Assertion Injection

**Replay** is the reuse of evidence outside permitted conditions. **Assertion injection** is inserting an assertion or assertion reference into an RP's flow to trick the RP into binding a session to the wrong subject. A response may be stolen or generated for a different context; signature verification alone does not solve the entire problem. [NIST: Common Federation Requirements, Section 3.11.1](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#protection-from-assertion-injection-attacks)

Illustrative example: The RP is awaiting a response for browser X's login, yet a response from login Y is submitted to the callback endpoint. The question to verify is whether the RP detects the mismatch with the original request and session, rather than merely asking whether the response was signed by the IdP.

### 3.4. An Assertion Alone Does Not Prove Additional Authenticator Control

With bearer assertion presentation, the presenting party does not provide additional proof of authenticator control at the RP as in FAL3 mechanisms. This does not mean all bearer assertions are trivial to reuse: protocols can still employ other transaction protections.

One must analyze the presentation path, transaction binding, and checks at the RP. A single check does not represent the entire assurance level.

## 4. The Three FAL Levels Under SP 800-63C-4

| Criterion | FAL1 | FAL2 | FAL3 |
|---|---|---|---|
| Audience | One or more RPs | Single RP | Single RP |
| Replay protection | Required | Required | Required |
| Injection protection | Recommended | Required | Required |
| RP-initiated transaction | Recommended | Required | Required |
| Trust agreement | Pre-established or via subscriber | Pre-established | Pre-established |
| Party identity establishment | Dynamic or manual | Dynamic or manual | Manual |
| Evidence presentation | Bearer assertion | Bearer assertion | Holder-of-key or bound authenticator |

Higher levels inherit requirements from lower levels unless specifically modified. All levels require assertion verification; FAL1 does not permit skipping signature, audience, or replay checks. The table is a summary, not a complete checklist to conclude compliance. [NIST: Federation Assurance Level, Section 2](https://pages.nist.gov/800-63-4/sp800-63c/fal/)

When reading the table, distinguish identity establishment from key operations. For instance, "manual" should not be interpreted as requiring manual copy-pasting of every key on every rotation. Initial relationship establishment and verification material update mechanisms must be clearly documented.

A common evaluation mistake is counting enabled features. Having signatures, HTTPS, and MFA is insufficient to infer an FAL level without knowing how the RP binds responses to transactions and satisfies the remaining conditions.

## 5. Why Not Use the Old Encryption Formula?

In the previous version, learners may encounter a shorthand description like "FAL1 signed, FAL2 signed and encrypted, FAL3 adds holder-of-key." That formula should not be used to explain SP 800-63C-4.

Revision 4 decouples encryption requirements from FAL tiering; protection requirements depend on transport paths and whether assertions containing personal information traverse untrusted parties. FAL2 emphasizes injection resistance, while FAL3 expands to allow bound authenticators. [NIST: Change Log](https://pages.nist.gov/800-63-4/sp800-63c/changelog/)

Implications when reviewing an integration:

- Enabling assertion encryption does not fix an RP accepting responses for the wrong transaction.
- An assertion unencrypted at the message layer does not automatically indicate which level the entire transaction achieves; one must inspect the presentation channel and contained data.
- HTTPS protects a transport hop, whereas assertion encryption and transaction binding solve different problems.
- A document merely stating "FAL2" without noting the version can cause teams to interpret requirements differently.

Do not use level numbers as marketing labels. Design records must specify which requirements are met by which mechanisms and who is responsible for verifying them.

## 6. Understanding the FAL3 Addition Correctly

FAL3 requires the RP to verify control of an additional authenticator alongside the assertion. The two main approaches differ in where the authenticator is managed and how it is identified:

| Approach | Characteristic |
|---|---|
| Holder-of-key | Assertion identifies the authenticator; RP verifies the user controls the corresponding authenticator |
| Bound authenticator | Authenticator is bound to the account at the RP and managed by the RP; assertion indicates it must be checked |

The authenticator must meet phishing-resistance requirements. Simply prompting for an extra password at the RP does not create a bound authenticator mechanism in this sense. [NIST: FAQ on HoK and Bound Authenticators](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/index.html#sp-800-63c-federation)

### Illustrative Flow with a Properly Bound Authenticator

```mermaid
sequenceDiagram
    actor User as User
    participant RP as RP Application
    participant IdP as Identity Provider
    participant Auth as RP-Bound Authenticator
    User->>RP: Initiate access to FAL3-required feature
    RP->>IdP: Initiate transaction per trust agreement
    User->>IdP: Satisfy authentication requirements at IdP
    IdP-->>RP: Assertion requiring bound authenticator processing
    RP->>RP: Validate assertion and transaction binding
    RP->>Auth: Request evidence per authenticator protocol
    User->>Auth: Perform required interaction
    Auth-->>RP: Proof of authenticator control
    RP->>RP: Verify against correct account's authenticator
    alt All conditions satisfied
        RP-->>User: Establish session meeting verified requirements
    else Invalid assertion or proof
        RP-->>User: Do not establish FAL3 session
    end
```

The diagram intentionally starts with an already validly bound authenticator. Initial binding, adding new authenticators, lost authenticators, and recovery are sensitive workflows with separate requirements. One should not turn any arbitrary login callback into permission to self-bind a new authenticator to a privileged account.

Design example: if account A has a registered authenticator, a request to add authenticator B needs confirmation based on management procedures. The fact that a caller holds an assertion with subject A is not a reason to bypass new enrollment controls.

FAL3 helps reduce certain risks associated with relying solely on the IdP, yet it does not grant immunity against account-mapping bugs, verification bugs at the RP, or flawed recovery workflows.

## 7. OIDC, SAML, and MFA Do Not Automatically Determine FAL

A protocol name is insufficient to conclude an assurance level. NIST provides examples showing how OIDC, SAML, or wallet configurations can support different levels, while emphasizing that the entire federation process must be examined. Protocol example tables are not mandatory compliance mappings. [NIST: Protocol Examples](https://pages.nist.gov/800-63-4/sp800-63c/examples/#mapping-fals-to-common-federation-protocols)

In an OIDC design, mechanisms such as Authorization Code, PKCE, nonce, and callback context checks can participate in protecting the flow. However, the answer "we use Code + PKCE" does not provide evidence for all FAL requirements.

Similarly, an application using SAML must know how the assertion is presented, how it binds to the request, and how it is verified at the SP. Merely having a certificate in configuration does not explain the remaining parts.

MFA at the IdP also does not automatically raise FAL. NIST explicitly states that using a strong credential for direct authentication, such as PIV, does not by itself constitute an FAL3 federation transaction. [NIST: FAQ on PIV and FAL3](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/index.html#sp-800-63c-federation)

Furthermore, an ID token serving login results at an RP and an access token serving API access are objects that must be distinguished. Applying sender-constrained access tokens for APIs does not replace the FAL3 requirement regarding the subscriber's authenticator at the RP. [NIST: Example Distinguishing Federation and API Protection](https://pages.nist.gov/800-63-4/sp800-63c/examples/)

## 8. Trust Agreements and Declaring Assurance Levels

The IdP and RP must agree on who is accepted, which attributes are exchanged, which assurance levels serve which purposes, and each party's responsibilities. A trust agreement is not just storing an IdP's URL or downloading a public key. [NIST: Trust Agreements](https://pages.nist.gov/800-63-4/sp800-63c/GenIdP/#trust-agreements)

A practical integration dossier can record:

| Item | Questions to Clarify |
|---|---|
| Reference version | Evaluating under SP 800-63C-4 or another requirement set? |
| Protected function | Which logins or operations do the required levels apply to? |
| Trusted entities | Which issuers, RPs, tenants, and account groups are in scope? |
| Transaction | Who initiates, and how does the RP correlate responses to requests? |
| Evidence | How are source, audience, validity period, and reuse verified? |
| FAL3 if applicable | Who manages the authenticator and how does the RP verify the right account? |
| Operations | How are key rotation, configuration changes, outages, and recovery managed? |
| Exceptions | When conditions are missing, is access denied, restricted, or routed to another process? |

Assurance information must have consistent semantics and a trusted source. A `fal=3` field self-submitted by the client is not evidence. Similarly, an RP cannot merely accept a label from the IdP and skip obligations that the RP itself must perform.

For example, if the IdP indicates a transaction requires a bound authenticator but the RP has not verified that authenticator, the RP must not record that its verification step is complete. What is claimed externally must be separated from what the system actually verifies.

## 9. Design Example: Partner Operations Portal

Suppose a company has an operations portal accepting sign-ins from a partner IdP. The portal allows viewing job statuses and includes a set of functions that modify sensitive configurations. This example illustrates the line of reasoning; it does not mandate an FAL level for every similar portal.

### 9.1. Identifying Risk by Function

The design team should ask: if a response is bound to the wrong session, what can an attacker view or alter? Is the impact limited to one account or multiple customers? If the partner IdP is compromised, what can the RP still verify independently?

Assurance level selection should be based on a risk assessment of the service and user population, recording relevant conditions and deviations. [NIST: Risk Management and Selecting FAL](https://pages.nist.gov/800-63-4/sp800-63/dirm/#selecting-initial-fal)

### 9.2. Documenting the Login Path

Suppose the organization sets FAL2 as the target for a login path. The implementation team must gather evidence against the applicable requirements rather than just writing "SSO works."

Examples of technical evidence that may be needed within the design scope:

- A response outside an expected transaction is rejected.
- A response intended for another RP is not accepted.
- Reuse of evidence is handled properly.
- Issuer configuration, identifiers, and key sources are controlled.
- User-editable attributes do not become grounds for privilege escalation.

This list is an example for organizing work, not a replacement for all normative requirements.

### 9.3. Adding an FAL3-Compliant Path When Selected

If assessment leads to an FAL3 requirement for a function, the RP must have a corresponding mechanism to verify the additional authenticator. Simply asking the user to reauthenticate at the IdP does not prove this part was done.

Operations teams also need a workflow when a user loses an authenticator, along with conditions protecting re-enrollment. If support allows bypassing that step simply because an email claims to be the user, design boundaries can be broken.

### 9.4. Checking Business Permissions After Federation

Even when a transaction satisfies assurance requirements, the user may still perform only granted actions. The RP checks tenant, role, and resource; it does not treat FAL3 as default administrative permission.

If an automated pipeline calls APIs on behalf of a user, keep workload context, user context, and delegation scope separate. Do not automatically assign FAL3 to the entire API chain merely because the initial login session achieved that level.

## 10. Via a Broker: Do Not Self-Elevate by Re-Issuing

In a proxy or broker model, there may be an IdP -> broker hop and a broker -> RP hop. Under SP 800-63C-4, the FAL to downstream RPs is bounded by the lowest link along the federation path; the broker must accurately represent that level. [NIST: Proxied Federation](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#proxied-federation)

For example, the first hop only meets FAL1. Having the broker sign a new assertion with better settings on the downstream hop does not automatically turn the entire transaction into FAL2.

When reviewing a diagram containing a broker, require evidence for each hop. A single label placed next to the broker does not explain which data is trusted, who verifies it, and which conditions are lost during protocol translation.

## 11. Sessions, Auditing, and Data to Protect

### 11.1. Recording What Was Actually Verified

It should be possible to distinguish the requested level, information supplied by the IdP, and verification results at the RP. An illustrative event could be:

```json
{
  "event": "federation.acceptance_failed",
  "transaction_id": "fed_739",
  "rp_id": "operations-portal",
  "issuer_id": "partner-idp",
  "requested_fal": "FAL3",
  "idp_intended_fal": "FAL3",
  "assertion_validation": "passed",
  "bound_authenticator_validation": "failed",
  "session_created": false,
  "reason": "required_authenticator_not_verified"
}
```

This is an illustrative internal log structure, not a standard OIDC or SAML claim set. Fields must be generated from verified context, not copied from client-declared labels.

Do not log full assertions, access tokens, or secret keys for troubleshooting convenience. Use transaction IDs and minimal data sufficient to explain the decision, while restricting who can view audit trails.

### 11.2. Do Not Prolong Assurance Levels with a Fixed Flag

The application needs to know which transaction created a session and which conditions still apply. A `high_assurance=true` flag persisting indefinitely easily loses information about the actual verification event.

For instance, if a function requires a context meeting specific conditions yet the current session lacks proving information, the application must execute the appropriate workflow rather than assuming a user profile flag suffices.

Logout, session revocation, authenticator changes, and account lifecycle termination remain necessary tasks. FAL does not replace session management or guarantee that all issued tokens are revoked immediately when account status changes.

### 11.3. High Assurance Must Still Consider Privacy

Federation can create linkability of the same person's activity across multiple RPs. Certain authenticators or attributes can also provide identifiers for cross-service tracking. Data exchanged must be minimized to the purpose, evaluating those risks alongside security design. [NIST: Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63c/privacy/)

For example, an application needing only a stable identifier and an eligibility attribute should not default to receiving an entire HR record. Assurance evidence and business data must be distinguished when deciding collection, sharing, and retention.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "We have MFA so we achieved FAL2." | Federation transaction protection must be evaluated separately. |
| "Encrypted assertions are enough for FAL2 Revision 4." | Encryption does not replace transaction, trust-source, and injection-resistance requirements. |
| "FAL3 means using three factors." | The number indicates the federation assurance level, not the count of login factors. |
| "Adding a password at the RP is a bound authenticator." | The mechanism must meet corresponding requirements; it cannot be inferred from an extra input step. |
| "OIDC or SAML defaults to a fixed FAL." | Configuration, processes, and the entire federation path must be evaluated. |
| "If the IdP declares a high level, the RP just trusts it." | The RP must execute and prove its own obligations. |
| "A broker re-issuing a new token elevates the whole chain's FAL." | The weaker hop still bounds the level expressible downstream. |
| "FAL3 lets you skip resource permission checks." | Authorization is still enforced per specific action and scope. |

## 13. Self-Check Scenarios

**Scenario 1:** A user authenticates strongly at the IdP, yet the RP does not check whether the response belongs to a transaction it initiated. Is there sufficient basis to conclude a high federation level?

Not sufficient. One must evaluate the reception path and ability to prevent mis-binding a session, alongside all requirements of the claimed level. Authentication quality at the IdP does not fix missing verification at the RP.

**Scenario 2:** An integration team uses old documentation, targeting FAL2 by enabling assertion encryption. What needs clarification first?

The standard version must be determined and the requirement table rebuilt against that baseline. If using SP 800-63C-4, one cannot rely on the old formula to conclude compliance.

**Scenario 3:** The assertion indicates a bound authenticator is required, yet the RP has not verified it. Should the system create an FAL3 session first so the user can proceed?

Do not record a session as meeting FAL3 when a mandatory condition remains unverified. Handle it via the designed rejection or exception flow, maintaining the allowed functional scope.

**Scenario 4:** A session meets federation requirements, yet the user accesses another tenant's resource. Does FAL decide whether to allow it?

No. That remains an authorization and resource isolation decision. The application must still verify roles, tenants, and relationships to the requested object.

## 14. Key Takeaways

- FAL focuses on federation transaction assurance; it must be distinguished from identity proofing, authentication, and authorization.
- Always specify the standard version when describing or evaluating a level.
- Signatures, encryption, MFA, and protocol names are component facts, not complete proof of an FAL level.
- FAL3 mechanisms require additional verification at the RP, paired with an appropriate authenticator management process.
- Evaluation must cover both sides and intermediate hops, not just IdP features.
- Only record a level proven within the right transaction and scope; continue managing permissions, sessions, and access lifecycles according to IAM design.
