# SAML identity provider

A SAML identity provider, commonly abbreviated as **IdP**, is the party that manages identity information and provides authentication results to other services within an identity federation relationship. Instead of each application authenticating users with separate passwords, applications can rely on information provided by a trusted IdP. [OASIS SAML 2.0 Glossary, Identity Provider](https://docs.oasis-open.org/security/saml/v2.0/saml-glossary-2.0-os.pdf)

This lesson focuses on the IdP role in SAML 2.0 Web Browser SSO: the IdP authenticates the user, applies policies, and issues an assertion for the appropriate application. This is one common use of SAML in enterprise IAM, not the entirety of the SAML standard's capabilities.

## 1. Identifying the IdP in a system

Suppose An Phu company uses an internal identity portal and the TravelDesk business travel management application:

| Component | Role in example | Responsibility |
| --- | --- | --- |
| An Phu Identity Portal | Identity provider | Authenticates employees and provides results to TravelDesk |
| TravelDesk | Service provider, abbreviated SP | Receives results, establishes application sessions, and checks business permissions |
| Lan | User | Completes the sign-in process according to company policy |
| Lan's browser | Interaction tool | Transports user navigation and messages between parties |
| Employee account store | Identity data source | Provides accounts, status, or attributes that the IdP is authorized to use |

In this hypothetical architecture, the account store and the IdP are two components that can be separated. An LDAP directory containing accounts does not automatically become a SAML IdP; a component implementing the federation protocol and policies is required.

TravelDesk does not need to receive Lan's corporate password in this SSO flow. It needs to verify SAML messages from the IdP with which trust has been established.

An IAM product may simultaneously support SAML, OIDC, and other protocols. Having the same product serve multiple roles does not turn a SAML message into an OAuth ID Token or access token.

## 2. What does the IdP do?

In the hypothetical TravelDesk scenario, the IAM team assigns the following responsibilities to the IdP:

1. Recognize the application requesting sign-in and identify its federation configuration.
2. Authenticate Lan according to policy: using passwords, passwordless methods, MFA, or an existing session if permitted.
3. Check whether Lan is permitted to use TravelDesk.
4. Select the identifier and attributes authorized to be sent specifically to TravelDesk.
5. Issue the assertion with the appropriate recipient, timing, and content.
6. Protect signing keys, log events, and return errors when requirements are not met.

This list represents a division of responsibilities for the example; it does not mean SAML mandates a specific sign-in method. How the IdP authenticates and the identity assurance level must be designed according to system needs.

For example, Lan has a corporate account but has not been assigned access to TravelDesk. The IdP can deny sign-in to this application even if Lan authenticated successfully. That separates "correct person" from "permitted to use the application".

The IdP also does not necessarily re-authenticate from scratch every time the user switches applications. An appropriate IdP session can make the SSO experience more convenient; sensitive applications still need to specify when fresh authentication or a higher assurance level is required.

## 3. Following the SP-initiated sign-in flow

In an SP-initiated SSO flow, Lan starts at TravelDesk. The SP creates an authentication request, the IdP processes it, and then sends the result back to the SP's assertion-receiving service, commonly called the ACS, short for Assertion Consumer Service. [OASIS SAML 2.0 Profiles, Section 4.1](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

```mermaid
sequenceDiagram
    actor Lan
    participant Browser as Browser
    participant SP as TravelDesk - SP
    participant IdP as An Phu Identity Portal - IdP

    Lan->>Browser: Open TravelDesk
    Browser->>SP: Request access
    SP-->>Browser: Redirect to IdP with AuthnRequest
    Browser->>IdP: Forward authentication request
    IdP->>IdP: Validate request and application policy
    IdP-->>Browser: Request authentication or MFA if needed
    Lan->>Browser: Complete authentication steps
    Browser->>IdP: Send authentication data per IdP mechanism
    IdP->>IdP: Create and sign assertion per federation config
    IdP-->>Browser: Return SAML Response to send to ACS
    Browser->>SP: Send SAML Response to ACS
    SP->>SP: Verify message and apply policy
    SP-->>Browser: Establish TravelDesk session if permitted
```

The diagram omits encoding, binding, and parameter details. It shows that in the browser-mediated transport option, data passes through the user's device before reaching the SP. The SP must not consider the content trustworthy simply because a request has a field named `SAMLResponse`.

The IdP must verify that the ACS in the request belongs to the correct SP; it must not send results to an arbitrary URL chosen by the request sender. This rule still applies whether or not the request is signed. [OASIS SAML 2.0 Profiles, Section 4.1.4.1](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

In the example, if a request asks to send TravelDesk's result to `https://other.example.test/collect`, the IdP must process it according to trusted configuration, rather than assuming a successful sign-in is sufficient to accept the return destination.

## 4. What does an assertion convey?

A SAML assertion is XML data that can contain statements about authentication, attributes, or authorization decisions. In Web Browser SSO, attention is paid to information about the authenticated user and the authentication event; additional attributes depend on the federation agreement. [OASIS SAML 2.0 Core, Part 2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)

For TravelDesk, a hypothetical result can be interpreted with the following summary:

```text
Issuer:              An Phu IdP
Subject:             person-7f2a
Receiving app:       TravelDesk
Authn timestamp:     09:00
Additional info:     Travel unit, group Travel-Users
Usage constraints:   correct app, correct recipient, within permitted time window
```

This is a description of the content, not a valid XML assertion, and cannot be used to sign in. In a real implementation, the SAML library must verify structure, signatures, and protocol rules before the application uses the data.

Elements such as `Issuer`, `Subject`, `AuthnStatement`, `AttributeStatement`, and `Conditions` represent different meanings. They should not all be collapsed into a single string "user signed in". [OASIS SAML 2.0 Core, Part 2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)

For example, the information "Lan belongs to group Travel-Users" is an attribute provided by the IdP. TravelDesk still needs a policy to decide whether that group can create travel requests, approve requests, or only view history.

## 5. Metadata is part of trust establishment

SAML metadata describes information such as entity identifiers, roles, endpoints, bindings, and keys or certificates. For an IdP supporting SSO, metadata contains the `IDPSSODescriptor` element; the SP has configuration describing its corresponding role. [OASIS SAML 2.0 Metadata](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf)

An illustrative set of values for the An Phu–TravelDesk relationship:

| Item | Hypothetical value | Meaning |
| --- | --- | --- |
| IdP entityID | `https://idp.anphu.example.test/saml` | Identifier of the IdP in the federation |
| IdP SSO endpoint | `https://idp.anphu.example.test/sso` | Address receiving sign-in requests per chosen binding |
| SP entityID | `https://traveldesk.example.test/saml` | Identifier of TravelDesk in the federation |
| SP ACS | `https://traveldesk.example.test/saml/acs` | SP address receiving results |
| IdP signature verification key | Approved public key | Used to verify content signed by the IdP |

`entityID` is an identifier, not necessarily a web page that can be opened. Two URLs that look similar do not mean the same function. The IdP SSO endpoint, SP entityID, and ACS must not be filled in interchangeably.

In the example, TravelDesk must trust the exact An Phu IdP. Another IdP with the same display name "An Phu Login" is not sufficient to be accepted. Administrators must verify configuration received from an authenticated channel, not accept an arbitrary metadata file uploaded by a signing-in user.

Metadata is also not an automatic license for every user of the IdP to enter every tenant. TravelDesk still needs to bind the IdP to the proper organization and account policy.

## 6. Signatures, encryption, and trusted keys

Signatures help the recipient verify integrity and issuer against a trusted key. Encryption protects content from parties lacking the decryption key; the two functions are distinct. One must distinguish the SAML signing certificate from the TLS certificate of the IdP's website. [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html)

In the example:

- The IdP holds the private key for signing.
- TravelDesk holds the appropriate public key for verification.
- If assertion encryption is deployed for TravelDesk, the IdP needs the SP's encryption key and the SP holds the corresponding decryption private key.

TravelDesk does not need and should not be given the IdP's signing private key. If the same signing key serves multiple SPs and is compromised, the impact can affect multiple federation relationships.

A mathematically valid signature using a key chosen by the sender does not prove it is the corporate IdP. The SP must use the configured trusted key source and only use the exact protected content. Using an appropriate SAML library helps handle XML issues, including the risk of misreading data outside the verified content. [OWASP SAML Security Cheat Sheet, Validate Signatures](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html#validate-signatures)

Operationally, rotating signing keys requires coordination with SPs. For example, the IAM team can publish the new key through a controlled metadata process, confirm TravelDesk has received the key, switch to signing with the new key, and then retire the old key as planned. The timing and transition window depend on the capabilities of the parties; do not set a single universal rule for all products.

## 7. The IdP does not verify everything on behalf of the SP

The IdP is responsible for issuing results according to policy; the SP is responsible for verifying and using results for the right purpose. An entire sign-in cannot be evaluated solely by the statement "the IdP authenticated Lan successfully".

For TravelDesk, the questions to resolve include:

| Question | Example of mistake to avoid |
| --- | --- |
| Was the result issued by the exact trusted IdP? | Accepting a message from an IdP not belonging to An Phu's tenant |
| Is the content being used properly protected? | Checking the signature on one part and reading identity from another |
| Is the result intended for TravelDesk? | Using a result created for the HR application to sign in to TravelDesk |
| Was the result sent to the correct ACS? | Accepting a result intended for a different endpoint |
| Are timing and relation to the sign-in request appropriate? | Accepting an old result again or binding it to the wrong transaction |
| Has the assertion been used before? | Allowing replay of a bearer assertion to create additional sessions |

In Web Browser SSO, checks related to audience, recipient, timing, request correlation, and replay protection belong to profile rules. Request correlation differs when supporting responses not initiated by the SP. [OASIS SAML 2.0 Profiles, Sections 4.1.4–4.1.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

The table above is a way to read responsibilities in the example, not a sufficient algorithm to write an XML verifier from scratch. Configuration and libraries must comply with the selected profile, binding, and agreement.

## 8. Identifiers and attributes need a clear contract

Suppose TravelDesk needs to link Lan to an internal account. The option "just use email" may seem convenient, but one must consider whether emails change, get reassigned, or differ across organizations.

A hypothetical An Phu contract might specify:

```text
Federation identifier: stable ID issued specifically for TravelDesk
Display attribute:     displayName
Contact attribute:     email
Groups sent:           only groups relevant to TravelDesk
Authoritative source:  employee identity system
```

This is a design decision for the example. The `NameID` type, format, and qualifiers must be agreed between IdP and SP; one should not assume every `NameID` is stable or has the semantics of an email.

In a multi-tenant environment, the same local identifier may appear across different IdPs. TravelDesk needs to consider the federation and organization context, rather than using the bare string `person-7f2a` as a system-wide key.

Regarding attributes, sending all employee groups to every application increases the amount of shared data. In the example, TravelDesk only needs to know whether Lan is allowed to use the application and which travel-processing group she belongs to. It does not need payroll administration groups or personal attributes that do not serve this function.

If a group name changes from `Travel-Users` to `Business-Travel-Users`, the IAM team and application team must understand the mapping impact. An unfamiliar group must not be handled by defaulting to the highest privilege to "avoid sign-in errors".

## 9. MFA and authentication assurance levels

Centralizing applications at a shared IdP gives the company one place to enforce authentication policies. However, "signing in through the IdP" does not automatically mean "just completed MFA".

In the example, Lan may have authenticated in the morning using a method permitted for regular applications. In the afternoon, TravelDesk requires approving a large expense. The design team must decide whether to require fresh authentication or a different assurance level.

Information about the authentication event and context can be passed in SAML, but the meaning accepted by the SP must be agreed with the IdP. Do not infer the assurance level merely from the provider name or from the assertion having a signature. [OASIS SAML 2.0 Core, Section 2.7.2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)

Nor should an account be labeled MFA just because it has two methods enrolled. What matters is which policy was applied and what evidence matches the transaction's requirements.

In the hypothetical TravelDesk, expense approval authority is still determined by business policy. Stronger authentication increases confidence in who is acting; it does not automatically turn an employee into an approver.

## 10. IdP-initiated SSO and session lifecycle

Another configuration is Lan starting from the IdP's application portal and selecting the TravelDesk icon. This is commonly called IdP-initiated SSO. The SP must actively decide whether to support and protect that flow; it should not automatically skip checks when an initial request is absent.

Compared to the SP-initiated flow, TravelDesk does not have a corresponding sign-in transaction it created itself to correlate against. Therefore, enabling support for this flow is a configuration decision requiring separate evaluation, not a quick fix for `InResponseTo` errors. [OWASP SAML Security Cheat Sheet, Unsolicited Response Considerations](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html#unsolicited-response-ie-idp-initiated-sso-considerations-for-service-providers)

After a successful sign-in, the TravelDesk session and the IdP session still have separate lifecycles. An assertion's acceptance window expiring does not automatically delete a validly created application session; the SP must manage session limits according to policy and applicable constraints.

Similarly, locking Lan's account at the IdP can block issuing new sign-in results, but is not sufficient to conclude that an existing TravelDesk session has ended immediately. During offboarding, the company must coordinate account status, application provisioning, permissions, and sessions.

SAML SSO also does not automatically synchronize creating or deleting application accounts completely. TravelDesk may use pre-provisioned accounts or an account creation mechanism at sign-in under a separate policy. Account lifecycle management must have a defined process.

If Single Logout is deployed, the participating parties must support and configure it compatibly. One should not promise "signing out in one place signs out of every application" without knowing how the participating systems handle it.

## 11. Operating the IdP as a high-impact component

At An Phu, an IdP change can affect multiple applications simultaneously. Therefore, operations teams must control federation administration rights, mapping modification rights, and signing key usage.

For example, changing the mapping of `employeeType` to TravelDesk administrative privileges is not just editing a display label. It can change who receives privileges. One must track who made edits, what values changed, and which applications are affected.

An operational log record can include the transaction ID, involved IdP and SP, appropriate internal identifier, authentication result, and rejection reason. Raw assertions and authentication data should not be written into normal logs just for easier debugging.

Availability must also be understood properly. When an IdP experiences an outage, new sign-ins may be affected, while some existing SP sessions continue to operate under their policies. Recovery plans must be based on designed behavior rather than assuming all applications always share the exact same state.

## 12. Check your understanding

**Scenario 1:** Lan authenticates successfully at the IdP but has not been assigned to use TravelDesk. Must TravelDesk sign-in be permitted?

No. User authentication and application access policy are separate decisions.

**Scenario 2:** A message has a valid signature matching a certificate embedded directly in the message. Is that enough for TravelDesk to trust it?

Not yet. The SP must verify against the trusted key source established for the proper IdP, rather than trusting a key simply because the sender included it.

**Scenario 3:** The IdP sends the attribute `department=Finance`. Should TravelDesk automatically grant permission to approve all expenses?

No. Attribute semantics and permission mappings require explicit business policy.

**Scenario 4:** Does locking an account at the IdP guarantee all application sessions end immediately?

That cannot be concluded. Session lifecycle and permission management mechanisms are required at the relevant applications.

When analyzing a SAML IdP, clarify whom it authenticates, based on what policy, what information it provides, for which SP, and through what trust relationship. Those questions help connect SSO to identity and access management across the entire system.
