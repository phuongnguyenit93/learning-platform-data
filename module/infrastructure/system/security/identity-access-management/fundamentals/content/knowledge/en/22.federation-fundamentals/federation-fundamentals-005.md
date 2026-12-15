# Federation Assertion — Verifiable Statements in Identity Federation

## 1. What Problem Does an Assertion Solve?

In a federated identity system, an application can let users sign in based on authentication results performed by an identity provider. The application needs a verifiable message to know what that provider has asserted about the signing-in account.

A **federation assertion** is a verifiable statement about a subject or account, conveyed in a federation protocol to the party consuming the result. In a sign-in context, the issuer is typically the **Identity Provider — IdP**, and the recipient is the **Relying Party — RP**; in SAML, the application-providing side is commonly called the **Service Provider — SP**. NIST describes an assertion as a verifiable statement that an RP uses in a federation transaction. [NIST SP 800-63C, Introduction](https://pages.nist.gov/800-63-4/sp800-63c.html).

For example, employee Lan opens the company's training portal. The portal redirects Lan to the corporate IdP. After handling authentication, the IdP issues a message intended for the training portal. The portal verifies the message, identifies the corresponding internal account, and creates a session according to its policies.

The core point is that the training portal relies on a trust relationship with the IdP, rather than blindly trusting a parameter like `user=Lan` sent by the browser. An assertion helps carry results across two administrative domains, yet the receiving party still must verify the message and decide whether to accept that transaction.

## 2. Three Questions to Keep Separate

When receiving an assertion, three questions must be distinguished:

| Question | Example |
| --- | --- |
| Who made the assertion? | The corporate IdP configured as trusted |
| About whom and what is the assertion? | An account with a specific identifier has been authenticated, along with certain attributes |
| What does the application permit? | The account may view courses, but does not yet have content administration rights |

A valid signature does not automatically answer the third question. A person who signed in successfully may still not be enrolled in a course or may be restricted to a different tenant.

Similarly, an assertion carrying the attribute `department=finance` does not automatically create payment approval permissions. The application must know whether it trusts the source issuing that attribute, in what scope to interpret the value, and under which policy to map it.

In practice, it is necessary to design clearly which parts the IdP has authority to confirm and which parts the application is responsible for. Without this boundary, any claim sent by a partner could accidentally turn into internal privileges.

## 3. What Does an Assertion Typically Need to Express?

Specific formats and fields depend on the protocol. The content can be understood through the following conceptual groups:

| Group | Meaning |
| --- | --- |
| Issuer | Party issuing the assertion |
| Subject | The subject or account the assertion speaks about |
| Audience | Party permitted to consume the assertion |
| Time | Issuance time, validity bounds, or related timing information |
| Authentication context | Information about the authentication event, when required by protocol and policy |
| Attributes | Additional data such as agreed organization codes or profile information |
| Transaction binding | Data to correlate against the sign-in transaction per the active profile |
| Protection mechanism | Evidence of origin and integrity per the protocol |

This is a grouping for learning purposes, not a universal schema that can be sent verbatim to any IdP. Do not infer that all assertions share the same field names, subject types, or replay protection mechanisms.

Conceptual model example, not a valid token or protocol message:

```text
Issuer: Company A's IdP
Subject: an account identifier issued by the IdP
Intended recipient: Company A's production training portal
Content: authentication information and agreed-upon attributes
Limits: may only be processed within permitted window and transaction context
Protection: verification mechanism per the established federation configuration
```

A secure design must preserve these limits throughout processing. One should not read the subject from one part of a message, check the signature on another part, and treat the whole document as trusted.

## 4. Assertions in SAML and OpenID Connect

### 4.1. SAML Assertion

SAML defines XML-encoded assertions regarding authentication, attributes, or authorization decisions. Structures such as `Subject`, `Conditions`, `AudienceRestriction`, and `SubjectConfirmation` express the subject along with usage conditions. Within subject confirmation data, `Recipient` relates to the receiving destination and `InResponseTo` relates to a prior request; mandatory verification rules depend on the profile. [OASIS SAML Core 2.0, Section 2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

In SAML sign-in, an assertion is typically carried inside a response. The assertion and the response are not the same object. Signature verification and binding-field configuration must follow the profile, binding, and deployment agreement; do not apply a simplistic rule of "having a signature somewhere in the XML is enough."

Audience typically represents the party consuming the assertion by protocol identifier; recipient relates to the receiving endpoint when used by the profile. These two concepts serve two different checks; a matching URL should not be treated as replacing all recipient constraints.

### 4.2. ID Token in OpenID Connect

In OpenID Connect, an **ID Token** conveys authentication information to the client/RP as a JWT. Common claims include `iss`, `sub`, `aud`, `exp`, `iat`; `nonce` must be matched when sent in the request. Verification rules depend on the flow used. The `iss` and `sub` pair is the stable user identifier in the issuer's context; do not substitute email to automatically merge accounts. [OpenID Connect Core, Sections 2, 3.1.3.7, and 5.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

An ID Token is not an access token for APIs. An application should not take an arbitrary JWT and decide its token type merely because it contains a `sub` field. Each token type requires its proper purpose and validation ruleset.

An authorization code is also a different object: in code-based flows, the client exchanges the code at the token endpoint to obtain the corresponding result. The raw code string must not be used as evidence that an identity has been authenticated.

### 4.3. Do Not Map Mechanically Between the Two Protocols

Two systems may address similar sign-in needs yet have different structures and rules. SAML's `InResponseTo` is not another name for an arbitrary JSON field one can add; OIDC's `nonce` and transaction state do not turn into SAML mechanisms merely by renaming.

When integrating, select the matching protocol, profile, and libraries. Conceptual tables are useful for understanding data roles, but do not replace processing specifications.

## 5. A Conceptual Sign-In Flow

```mermaid
sequenceDiagram
    participant U as User Browser
    participant R as Application RP or SP
    participant I as IdP
    U->>R: Start sign-in
    R->>R: Save expected transaction context
    R-->>U: Redirect to IdP per protocol
    U->>I: Continue sign-in transaction
    I->>I: Handle authentication and issuance policy
    I-->>R: Result delivered per protocol flow
    R->>R: Verify and correlate transaction
    R->>R: Map account, check local policies
    R-->>U: Create session if all conditions pass
```

The diagram expresses logical relationships. Results may pass through the browser or be retrieved via a server-side exchange step depending on the protocol; the arrow does not dictate that every assertion is POSTed directly from IdP to RP.

The user may already have an IdP session and thus not need to re-enter a password in every transaction. Therefore, the issuance timestamp of a new message does not automatically prove the user just performed a fresh authentication or just completed MFA.

For example, Lan signs in to the IdP at 08:00 and opens the training portal at 10:00. The portal may receive a message issued at 10:00 based on the existing session. If a special operation requires recent authentication, the portal must check that condition per protocol and policy, rather than looking solely at the new message.

## 6. Verifying an Assertion Before Creating a Session

### 6.1. Establish Trust Before Trusting Received Data

The RP needs to know which issuers are accepted and which verification configuration belongs to each issuer. NIST requires binding verification keys to the IdP identifier, and protecting configuration or key retrieval over the network. [NIST SP 800-63C, Discovery and Registration](https://pages.nist.gov/800-63-4/sp800-63c.html#discovery-and-registration).

In an enterprise system with a pre-configured set of partners, the following design requirement can be derived: do not allow an untrusted message to dynamically pick a new IdP, a new tenant, or an arbitrary key source and then sign in as an internal user. Adding trust relationships must go through an authorized workflow.

A key capable of verifying a signature only proves the corresponding cryptographic relationship. The application still must know whether that key belongs to a party authorized to make assertions for this transaction and scope.

### 6.2. Verify Cryptographic Protection and Message Type

For JWTs, the validator must restrict permitted algorithms, use keys bound to the right issuer, verify the audience, and distinguish JWT types serving different purposes. Do not let a token's header expand the algorithms the application accepts. [RFC 8725, Section 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Design example: the training portal's sign-in endpoint should not share an "accept any JWT" function with a data-ingestion API. Both tokens may be issued by the same system, yet serve different recipients and purposes. Separating validation configurations helps prevent evidence valid in one context from being misused in another.

With SAML, the library must verify the exact data protected and the exact data consumed by the application; XML processing must be configured securely. This is part of preventing flaws such as XML signature wrapping. A maintained protocol library should be used instead of finding a `Signature` node and reading other nodes ad hoc. [OWASP SAML Security, Validate Signatures](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html#validate-signatures).

### 6.3. Recipient, Time, and Transaction Must Match

A genuine message can still be intended for another application or another sign-in attempt. Therefore, beyond the issuing source, usage conditions specified by the protocol must be verified: intended recipient, time limits, request binding, and replay protection.

Three scenarios illustrate the purpose of these checks:

- If an assertion intended for the training portal is presented to the finance application, the finance application must not treat "same IdP" as sufficient to accept it.
- If a message falls outside the permitted validity window, do not widen the window just so the user can sign in; first investigate time configuration and processing flow.
- If a callback does not match the transaction the browser is waiting for, do not create a session merely because the subject looks valid.

Clock skew may be handled within a policy-configured limit, but should not become an unbounded exception. Nor is there a single skew tolerance value right for every integration.

In flows with RP-side request context, that context must be bound to the initiating browser or session and used per flow rules. IdP-initiated flows have different characteristics, must be intentionally supported with risk assessment, and one must not simply drop correlation checks when errors occur.

### 6.4. Verify Result and Local Policy

Before creating a session, the application must determine whether the protocol indicates success or error, which internal account corresponds, and whether that account is still permitted to sign in. An assertion from a trusted source does not force the application to reopen an account locally locked under valid policy.

Claims about authentication methods or context must also be interpreted as agreed. For example, if the application requires strong authentication for administration, a string containing `mfa` appearing in an arbitrary attribute is insufficient proof the requirement was met.

Do not misinterpret "authenticated" as "verified real-world identity at a high level." Trust in an identity profile, authentication strength, and federated transaction protection are related yet distinct concerns.

## 7. Mapping Subject and Attributes to an Internal Account

Suppose company A and partner B both have an account named `lan`. If the portal uses only this name as the key, two identities could be merged by mistake. The application needs an identifier with issuer context, while also checking tenant scope and established mapping rules.

In SAML, the meaning and stability of a subject identifier must be understood according to the configured format and agreement with the IdP. Do not assume every `NameID` is a long-lived identifier simply because it appears in the assertion.

Email is useful for contact or display, but automatically linking accounts solely because emails match can create an account takeover path. An identity-linking workflow needs appropriate evidence and controls over the involved accounts.

Group or role mapping also requires scoping. For example:

```text
Source: Partner B IdP
Agreed claim: partner-training-participant
Permitted local mapping: learner in partner B's tenant

Do not infer: administrator of the entire training portal
```

An `admin` name from a partner IdP should not automatically map to system-wide privileges. Local permissions must reflect the authority the organization granted to the issuer and the specific collaboration purpose.

Creating accounts upon first sign-in also needs its own policy: which population is eligible for creation, which tenant is selected, which default permissions are granted, and how to handle the end of the partnership. A valid assertion is an input, not a license to create any type of account.

## 8. Signing, Encryption, and Assertion Possession

**Signing** or protocol mechanisms verifying origin and integrity do not mean contents are kept confidential. A signed message can still be read by anyone holding it. **Encryption** protects content readability for the party holding the decryption key, but does not permit skipping checks on issuer, recipient, and context.

Some assertions follow a bearer model: possession can allow presenting the assertion under certain conditions. Consequently, transport protection and leak avoidance are necessary, yet short lifetimes also do not replace full replay protection. A leaked copy can be used immediately within the valid window.

Mechanisms bound to a key or presenter must be implemented strictly per profile when chosen. One cannot turn a bearer assertion into proof-of-possession merely by adding an arbitrary field to the payload.

Operational example: a support team asks a user to send the entire sign-in message for investigation. If the message or related data is still usable, the support channel can become a store of sensitive sign-in evidence. Error codes, timestamps, correlation IDs, and appropriately masked data should be collected instead of collecting full assertions by default.

## 9. Assertions Differ from Application Sessions

After an assertion is accepted, the RP may create a local session. From there, sessions, lifetimes, re-authentication, and access decisions must be managed separately.

For example, an assertion is accepted only within a short window while the application session lasts much longer. One cannot deduce that when the assertion expires, the local session definitely terminates as well. Similarly, locking an account at the IdP does not prove all sessions at all RPs have been closed.

Therefore, access lifecycle design must answer: how does the application update account status, when does it re-check, how does it handle revocation events, and how long can stale permissions remain effective? These answers belong to session and permission management design, not only assertion formatting.

Group or department claims can also become stale after issuance time. Do not use a statement from a previous sign-in as an immutable source of permissions for all future sensitive actions.

## 10. Pseudocode on Processing Boundaries

The following snippet only illustrates the reasoning sequence for an RP-initiated flow. It is not a complete SAML or OIDC validator:

```text
context = get_pending_login_context(transaction, browser)
trust = get_permitted_trust_config(context)

verified = protocol_library.verify(
    received_message,
    trust,
    context,
    current_time
)

if verification_failed:
    reject_and_log_appropriate_error_code

account = map_verified_subject_by_issuer_and_tenant(verified)
check_account_status_and_login_policy(account, verified)
complete_transaction_per_flow_replay_rules(context)
create_local_session(account)
```

The important point is that the application uses the result **verified by the library**, rather than re-extracting the subject from an unverified payload. Completing the transaction and preventing duplicate processing must be coordinated when multiple servers exist; exact implementation depends on architecture and protocol.

Do not infer from the pseudocode that every type of assertion is single-use in the exact same way. Single-use semantics, state storage, and replay protection must follow the contract of the deployed flow.

## 11. Scenarios to Test During Integration

| Scenario | Design Outcome Required |
| --- | --- |
| Message from an unpermitted issuer | Reject; do not open a trust relationship automatically |
| Invalid signature or out-of-policy algorithm | Reject per profile |
| Genuine evidence intended for another application | Do not create a session in the current application |
| Result does not match pending transaction | Handle per supported flow; do not skip checks to proceed |
| Payload decoded but unverified | Must not be used to identify an account |
| Unmapped subject or locally locked account | Apply local policy; do not open privileges automatically |
| Role claim from partner sharing a name with internal role | Map only within agreed scope |
| IdP rotates signing key | Update via trusted source and designed transition policy |
| User permissions change after sign-in | Use appropriate permission and session update mechanisms |

A successful sign-in case only proves the happy path works in that scenario. Rejection cases verify the trust boundary: right issuer, right recipient, right subject, right transaction, and right purpose.

A federation assertion becomes useful evidence when the RP verifies it within a bounded trust relationship, and then applies proper local account, session, and authorization policies. Merely reading the content or seeing a valid signature is insufficient to conclude a user is permitted to access all functions.
