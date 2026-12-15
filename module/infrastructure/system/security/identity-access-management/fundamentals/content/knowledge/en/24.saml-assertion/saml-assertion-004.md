# SAML assertion

## 1. An assertion is a claim about a subject

A **SAML assertion** is an XML structure containing claims made by an issuer about a subject. Its contents can relate to authentication, attributes of the subject, or an authorization decision. SAML 2.0 standardizes the structure and semantics of this information. [OASIS SAML Core 2.0](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

In enterprise federated sign-in, an **Identity Provider — IdP** typically issues assertions and a **Service Provider — SP** consumes them. For example, a corporate IdP authenticates an employee and sends an assertion to a travel management application. The SP verifies the result, links it to an internal account, and decides whether to allow access.

An assertion is not automatically trustworthy simply because the XML is readable or because a username is inside. The SP must identify the proper issuer, verify cryptographic protection, intended recipient, timing, transaction, and conditions of the profile in use.

This article focuses on assertions in **SAML 2.0 Web Browser SSO**. Other SAML profiles may impose different processing requirements; one should not turn a browser sign-in example into a rule for all uses of SAML.

## 2. Assertion differs from Response and application session

In an SP-initiated sign-in flow, one can visualize:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Service Provider
    participant I as Identity Provider

    U->>B: Open travel application
    B->>S: Request access
    S->>S: Store AuthnRequest transaction
    S-->>B: Redirect to IdP
    B->>I: AuthnRequest
    I->>U: Authenticate per policy
    I-->>B: SAML Response containing assertion
    B->>S: Send Response to ACS
    S->>S: Verify protocol and assertion
    S->>S: Link account, check permissions
    S-->>B: Create application session if permitted
```

**Assertion Consumer Service — ACS** is the SP endpoint that receives and processes responses according to configuration.

The following three objects have distinct responsibilities:

| Object | Role |
|---|---|
| `samlp:Response` | Protocol reply message, carrying status and response-related information |
| `saml:Assertion` | Claim about a subject, accompanied by conditions and statements |
| Application session at SP | Access state maintained by the application after accepting the result and checking policy |

A Response can contain multiple assertions, or assertions may be encrypted per configuration. Do not arbitrarily select the first assertion found and read attributes from it.

A Response reporting success is not sufficient to create a session. Similarly, an assertion still within its validity window does not mean the user is allowed to perform every action at the SP.

## 3. Assertion structure map

```text
Assertion
├── ID, Version, IssueInstant
├── Issuer
├── Signature if present per structure/usage policy
├── Subject
│   ├── NameID or supported identifier form
│   └── SubjectConfirmation
│       └── SubjectConfirmationData
├── Conditions
│   ├── NotBefore, NotOnOrAfter
│   └── AudienceRestriction
└── Statements
    ├── AuthnStatement
    ├── AttributeStatement
    └── AuthzDecisionStatement if used
```

This is a conceptual map, not the complete XML schema. The general schema allows some parts to be optional, whereas a specific profile may require them. Therefore, "XML valid against schema" and "assertion valid for this sign-in flow" are two distinct checks.

### ID, Version, and IssueInstant

- `ID` identifies the assertion, supporting signature references and reuse detection.
- `Version="2.0"` indicates the assertion version.
- `IssueInstant` is the timestamp when the assertion was issued.

`IssueInstant` is not synonymous with the time the user just entered a password. The IdP may issue a new assertion based on an existing authentication session.

### Issuer

`Issuer` identifies the party making the claim. In the example, this is the entity ID of the corporate IdP.

An Entity ID is the identifier of a SAML entity. If it takes the form of a URL, it does not automatically become a directive for the SP to download keys or metadata from that URL.

The SP needs an established trust relationship with the permitted IdP. Do not accept an assertion from an arbitrary IdP simply because the issuer possesses a signing key of its own.

## 4. XML example for reading structure

The example below illustrates an employee identified at an IdP and a travel management SP. IDs, timestamps, and attribute values are illustrative data.

**The digital signature and enclosing Response message are omitted for readability. This is not complete sign-in evidence and must not be accepted directly in production.**

```xml
<saml:Assertion
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_assertion_demo_01"
    Version="2.0"
    IssueInstant="2026-11-26T02:30:00Z">

    <saml:Issuer>urn:company:idp</saml:Issuer>

    <!-- Valid digital signature omitted in example. -->

    <saml:Subject>
        <saml:NameID
            Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">employee-opaque-4821</saml:NameID>

        <saml:SubjectConfirmation
            Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
            <saml:SubjectConfirmationData
                InResponseTo="_request_demo_01"
                Recipient="https://travel.company.example/saml/acs"
                NotOnOrAfter="2026-11-26T02:35:00Z"/>
        </saml:SubjectConfirmation>
    </saml:Subject>

    <saml:Conditions
        NotBefore="2026-11-26T02:29:30Z"
        NotOnOrAfter="2026-11-26T02:35:00Z">
        <saml:AudienceRestriction>
            <saml:Audience>urn:company:travel-sp</saml:Audience>
        </saml:AudienceRestriction>
    </saml:Conditions>

    <saml:AuthnStatement
        AuthnInstant="2026-11-26T02:29:00Z"
        SessionIndex="_idp_session_demo"
        SessionNotOnOrAfter="2026-11-26T03:00:00Z">
        <saml:AuthnContext>
            <saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef>
        </saml:AuthnContext>
    </saml:AuthnStatement>

    <saml:AttributeStatement>
        <saml:Attribute Name="department">
            <saml:AttributeValue>engineering</saml:AttributeValue>
        </saml:Attribute>
        <saml:Attribute Name="travelRole">
            <saml:AttributeValue>traveler</saml:AttributeValue>
        </saml:Attribute>
    </saml:AttributeStatement>
</saml:Assertion>
```

In real configurations, identifier values must be issued and processed verbatim according to the contract; do not add whitespace, change case, or normalize arbitrarily based on XML formatting.

The example expresses different facts: which IdP issued it, which subject is referenced, which SP may use it, which ACS receives it, which request is answered, what time window is accepted, and which attributes are declared. Each fact requires a corresponding check.

## 5. Subject and NameID: who is the assertion about?

`Subject` describes the subject of the statements. In the example, `NameID` carries the employee identifier value within the federation context between IdP and SP.

Common NameID formats:

| Format | Understanding to maintain |
|---|---|
| Persistent | Identifier used stably within the agreed federation scope |
| Transient | Temporary identifier, unsuitable on its own as a long-term account key |
| Email address | Email-formatted value; still requires rules on trustworthiness and lifecycle |
| Unspecified | Specific semantics cannot be inferred solely from the format label |

Do not treat the string `employee-opaque-4821` as a global identifier. Another IdP could use the same string for a different person.

An account linking key needs to include the issuer context and configured identifier, such as:

```text
Trusted IdP
  + relevant NameID format and scope
  + verified NameID value
  → internal SP account
```

Qualifiers, if used, also belong to the context that must be processed, not arbitrarily discarded.

Email, display name, or department are mutable data. Automatically merging accounts just because two assertions share an email can mistakenly link an external identity to a privileged account.

Adding or changing identity links requires a process proving control or authoritative approval. A valid assertion does not replace an account linking process.

## 6. SubjectConfirmation: why does the SP accept the presenter?

`SubjectConfirmation` describes the mechanism for confirming the subject in the usage context. The example uses the **bearer** method, common in Web Browser SSO.

Bearer does not require the presenter of the assertion to prove possession of a private key bound to the subject, unlike the holder-of-key mechanism. This makes protecting the assertion, checking context, and preventing replay critical.

Values in `SubjectConfirmationData` in the example:

| Value | Meaning in the transaction |
|---|---|
| `Recipient` | Designated ACS to receive it |
| `InResponseTo` | AuthnRequest ID that the response is answering |
| `NotOnOrAfter` | Time limit for presenting this bearer confirmation |

The SP must match Recipient against its exact ACS, not just check that it belongs to a familiar domain. In an SP-initiated flow, InResponseTo must correspond to a pending request in the proper sign-in context.

Do not infer that any SubjectConfirmation containing the word `bearer` is sufficient. Required data must be present and conditions of the supported profile must be met.

In an IdP-initiated flow without a corresponding AuthnRequest, the InResponseTo rules differ. Accepting that kind of response must be configured and evaluated separately; do not enable it just to bypass "request not found" errors. [OASIS SAML Profiles, Sections 4.1.4–4.1.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

## 7. Conditions: where and when can it be used?

### 7.1. Time window

For the two attributes in `Conditions`, the model without clock skew is:

```text
NotBefore <= evaluation time < NotOnOrAfter
```

`NotOnOrAfter` is an exclusive upper bound that does not include the exact instant itself. Do not interpret it as "still accepted at the exact second of expiration".

An assertion can have multiple timestamps serving different purposes:

| Location | Question answered |
|---|---|
| `Assertion.IssueInstant` | When was the assertion issued? |
| `AuthnStatement.AuthnInstant` | When does the IdP assert the authentication event occurred? |
| `Conditions.NotBefore/NotOnOrAfter` | Within what conditional window may the assertion be used? |
| `SubjectConfirmationData.NotOnOrAfter` | Until when may the bearer confirmation be presented? |
| `AuthnStatement.SessionNotOnOrAfter` | When must the session referenced by the statement be considered ended? |

These values do not substitute for each other. The SP needs to check all relevant limits; still being valid in `Conditions` does not rescue an expired SubjectConfirmation.

Clock skew is a bounded configured tolerance to handle clock drift between systems. It is not an arbitrary grace period. When errors stem from clocks, fix time synchronization rather than widening the acceptance window indefinitely.

A newly issued assertion may describe an older authentication event. If a sensitive operation requires fresh authentication, the SP must request and evaluate appropriate conditions, not merely look at IssueInstant.

### 7.2. AudienceRestriction

In the example, `Audience=urn:company:travel-sp` targets the travel management SP entity. An HR SP may trust the same IdP yet still is not an entity permitted to use this assertion.

Audience is the identifier of the relying party; Recipient is the endpoint receiving bearer confirmation. They can be completely different strings and must not be used interchangeably.

If an assertion has multiple AudienceRestriction elements, the SP must satisfy every condition group. Within a single group, Audiences are alternatives:

```text
Group 1: SP is A or B
Group 2: SP is B or C

Result: must satisfy Group 1 and Group 2
```

Do not lump all Audiences into a single OR list. This combination rule is described in SAML Core. [OASIS SAML Core, Section 2.5.1.4](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

If a mandatory condition is not understood or cannot be validly evaluated, the SP must not silently ignore it and accept.

## 8. What do the statements say?

### AuthnStatement

`AuthnStatement` describes the subject's authentication, including the timestamp and corresponding context. `SessionIndex`, when used, helps reference the session between the subject and the authenticating party, for example to support enabled logout processing.

In the example, AuthnContextClassRef carries the value PasswordProtectedTransport. It must not be reinterpreted as "the user passed MFA". The SP needs a clear agreement on authentication context semantics and how the IdP enforces them.

A valid authentication statement also does not assert that the internal account at the SP is active. Account status and admission conditions must still be checked.

### AttributeStatement

`AttributeStatement` conveys attributes. The example includes department and a travel-related role.

The SP must explicitly specify:

- Which attribute names and formats are accepted.
- Which IdP source or tenant has authority to assert those attributes.
- Data types and how multi-valued attributes are handled.
- How values map to internal permissions.
- How missing, invalid, or unknown values are handled.

Do not infer permissions from friendly display names, do not treat any arbitrary attribute named `role` as administrative privilege, and do not use "admin" as a default when an attribute is missing.

An illustrative mapping might be:

```text
Approved corporate IdP
  + travelRole = traveler
  + account belongs to permitted tenant
  → travel request submission role

travelRole unknown or absent
  → do not automatically grant extra permissions
```

This is an illustrative application policy, not a default SAML rule.

### AuthzDecisionStatement

SAML also has a statement type describing an authorization decision for a resource and action. However, a typical SSO flow does not automatically contain decisions for every business API.

The SP must know which statement types it supports and trusts. Using SAML for sign-in does not transfer all application authorization responsibilities to the IdP.

## 9. Signatures, encryption, and trust relationships

### 9.1. Signatures must be bound to the data being used

XML Signature helps check integrity and identify the signer via a trusted key. Signatures do not make data confidential on their own.

The illustrative configuration in this article requires the assertion to be signed with an IdP key trusted by the SP; the Response signature, if present, must also be checked. Real integrations must enforce the exact requirements of the selected profile, binding, and policy, rather than lowering requirements simply because a response reports success.

The SP must use the exact verified object to extract Subject and Attributes. A dangerous flaw is checking the signature of element A while subsequently extracting data from an unprotected element B. This is the core issue in **XML Signature Wrapping** variants.

Do not hand-write a routine that "finds all Assertion tags, checks that one signature is valid, and takes the first tag". Use a SAML library with clear handling of structure, IDs, signature references, and verification outputs. [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html#validate-signatures).

### 9.2. Do not let the message decide its own trusted key

A certificate or key info in `KeyInfo` does not establish trust on its own. The SP needs to verify against IdP configuration and metadata received through a trusted process.

An attacker can generate a key and self-sign their data. A signature matching a key supplied by the message itself does not prove it is the corporate IdP.

Operations must manage signing key lifecycles, update metadata, and rotate keys on schedule. Do not resolve rotation incidents by accepting all certificates or disabling verification.

### 9.3. Three protection layers serve different purposes

| Mechanism | Role | What it does not provide on its own |
|---|---|---|
| Base64 in message transport | Data representation per binding | Confidentiality or integrity |
| Digital signature | Protects integrity and authenticates signer per trust relationship | Hiding content from readers |
| Assertion encryption | Protects confidentiality for the party holding the proper decryption key | Right to trust all content after decryption |
| TLS | Protects the transport channel between involved endpoints | Replacing protocol and assertion checks |

Being able to decrypt an assertion does not mean you can skip checking issuer, policy-required signature, audience, timing, or replay.

## 10. Safe ingestion workflow at the SP

The steps below are a responsibility model for understanding the processing flow, not replacement code for a SAML library.

1. **Identify trust context.** Know which SP, tenant, IdP, ACS, and transaction are expected.
2. **Receive and parse safely.** Limit size and resources; configure the XML parser to avoid dangerous DTDs/external entities; use trusted schemas per library mechanisms.
3. **Check structure and cryptographic protection.** Verify the proper elements, signatures, keys, and policy-accepted algorithms; handle encryption per configuration.
4. **Check protocol message.** Check status, issuer, destination, request correlation, and binding per profile.
5. **Check assertion.** Check SubjectConfirmation, Recipient, timing, audience, statements, and related conditions.
6. **Prevent replay and complete transaction once.** Accept only assertions/transactions not yet used per applicable rules.
7. **Link account and evaluate permissions.** Use only verified data to look up the account and enforce admission policy.
8. **Create application session.** Apply session limits and log required events.

All mandatory steps must pass before creating a privileged sign-in context. Do not create a temporary session with roles taken from XML while deferring signature checks to a later task.

### Replay requires SP-side state

An assertion with a valid signature can still be resent. The SP must record used IDs within an appropriate trust scope, such as by issuer/assertion ID pair, until the acceptance window has ended, accounting for configured skew.

In a multi-node system, the marking mechanism must prevent two nodes from simultaneously accepting the same assertion. Storing IDs only in each node's local memory can allow reuse through another node.

Web Browser SSO processing rules require checking bearer confirmation and have anti-replay rules when using POST. [OASIS SAML Profiles, Sections 4.1.4.3–4.1.4.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

### RelayState must be handled separately

RelayState can help preserve navigation context per binding and bilateral agreement. It is not proof of identity and is not automatically protected just because the assertion has a signature.

If using RelayState to determine a return page, the SP must validate the target against policy, such as allowing only defined internal paths. Do not let it become an open redirect or allow selecting a higher-privileged tenant.

## 11. Expired assertions and application sessions

The window for using an assertion to establish context is not the same as the lifetime of an application session cookie. An expired assertion does not automatically emit a logout event to every SP that received it.

However, the SP must not ignore relevant session limits. If AuthnStatement has SessionNotOnOrAfter, profile rules and session policies must handle that limit; do not extend an established context simply because an internal cookie has not expired.

A system needs to coordinate different tasks:

- Restrict time windows and reuse of assertions.
- Manage SP sessions and IdP sessions.
- Perform federated logout if supported by configuration and protocol.
- Revoke permissions, lock accounts, and handle employee offboarding.
- Audit sign-ins, identity mappings, and permission changes.

A single successful SAML sign-in does not replace provisioning or deprovisioning. If an application does not ingest account lifecycle changes, a user may retain an access path even when information at the IdP has changed.

## 12. Personal data and operational observability

An assertion can contain identifiers, emails, groups, and organizational attributes. In bearer SSO, the assertion itself also has security value within its usage window.

Do not send real assertions to unapproved online decoding tools. Base64 can be decoded back; do not rely on "looking like an unreadable string" to treat data as secured.

The IdP should only release attributes needed for the SP and agreed purpose. The SP should only store what is needed for account linking, policy, and auditing, with appropriate retention limits. Signatures do not solve over-sharing of data. [OASIS SAML Security and Privacy Considerations](https://docs.oasis-open.org/security/saml/v2.0/saml-sec-consider-2.0-os.pdf).

Logs should record transaction ID, configured IdP, SP/tenant, and necessary error categories. Avoid logging full SAMLResponse, assertions, cookies, or all employee attributes.

## 13. Scenarios to distinguish

| Scenario | Assessment |
|---|---|
| Valid signature, audience belongs to HR app | Travel SP must not use assertion just because it trusts the same IdP |
| Conditions valid, SubjectConfirmation expired | Confirmation does not meet acceptance window |
| Assertion already used successfully | Do not create additional sessions by replaying the same evidence |
| Two IdPs share the same NameID string | Must preserve issuer context and identifier scope when linking |
| Attribute with value `admin` from a source not permitted to map | Do not automatically grant administrative privileges |
| Response has no corresponding request | Handle per supported flow policy; do not bypass SP-initiated checks |
| Assertion decrypts successfully but issuer is untrusted | Do not use contents to create a session |

In the business travel example, an accepted assertion helps the SP link the employee to their account and grant a session for permitted functions. When that person opens a colleague's travel request, the application must still check permissions on the specific object.

Keeping the chain of trust clear prevents confusion: the IdP makes claims; the SP verifies claims in the proper context; the application decides permissions and maintains sessions per policy.
