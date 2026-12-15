# What is SAML?

## 1. SAML solves sharing authentication results

**SAML — Security Assertion Markup Language** — is an OASIS standard for exchanging security information between systems. SAML 2.0 uses messages and assertions represented in XML. An application can rely on authentication results issued by a trusted identity provider, instead of prompting the user for a password itself. [OASIS, SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html).

For example, an employee needs to use a training portal, an HR system, and a task management service. If the three applications authenticate independently, the organization must manage multiple sign-in points and multiple account protection configurations. With an identity federation model, applications can trust the organization's IAM service to receive authentication results.

One use of SAML is **Web Browser Single Sign-On**, commonly called SAML SSO. When session conditions and policies permit, a user already signed in at the identity provider can access federated applications without re-entering credentials. SSO does not mean every access bypasses MFA or re-authentication requirements.

## 2. Three parties in the SAML SSO example

| Participant | Role | Example |
|---|---|---|
| **Principal** | The subject being authenticated | Employee Mai |
| **Identity Provider — IdP** | Authenticates the principal and issues authentication information to federated parties | Enterprise IAM service |
| **Service Provider — SP** | Application that uses that result to establish an access context | Training portal |

The browser transports some messages between the IdP and the SP, but does not become a source of trust simply because it sends data to the SP. These roles and trust relationships form the foundation of the SAML SSO model. [OASIS, SAML 2.0 Technical Overview, Section 3](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html).

In the example, Mai enters credentials at the IdP. The training portal receives an identity federation result to process, and does not receive Mai's password through the assertion. The IdP may use passwords, passkeys, or other methods according to the organization's policy; the choice of authentication method is not dictated solely by the name "SAML".

## 3. An assertion is a structured claim

An assertion contains information about the subject along with statements from the issuer. SAML defines statement groups such as:

| Element | Information expressed |
|---|---|
| `AuthnStatement` | The authentication event of the subject and related context |
| `AttributeStatement` | Attributes of the subject |
| `AuthzDecisionStatement` | Decision on accessing a resource under the corresponding model |

Not every assertion must contain all three types of statements. In SSO, applications usually care about the authentication result and the attributes needed to identify the user. [OASIS SAML Core, Section 2.7](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

Names such as `Issuer`, `Subject`, `NameID`, and `Conditions` express the issuer, subject, identifier, and conditions of use. `NameID` is not an email address by default. [OASIS SAML Core, Sections 2.2–2.5](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

The example below only outlines the meaning; it is not XML or an assertion that can be used to sign in:

```text
Response
  In response to request: _request_81
  Status: success
  Assertion
    Issuer: Enterprise IAM
    Subject: employee-1042
    Event: subject has been authenticated
    Attribute: department=Engineering
    Intended audience: training portal
    Conditions: permitted time window
```

A status field saying "success" is not enough for the SP to sign the user in. The SP must also verify the authenticity of the message and its corresponding constraints. Otherwise, a self-declared JSON or XML stating "I am an administrator" could be mistaken for an IAM result.

## 4. An SP-initiated SSO flow

Consider an illustrative configuration using HTTP Redirect for the request and HTTP POST for the response:

```mermaid
sequenceDiagram
    actor U as Mai
    participant B as Browser
    participant S as Training portal - SP
    participant I as Enterprise IAM - IdP
    U->>B: Open training portal
    B->>S: Request resource
    S-->>B: Redirect with AuthnRequest
    B->>I: Send authentication request
    I->>U: Authenticate or use appropriate session
    U-->>I: Complete required steps
    I-->>B: Form containing SAMLResponse
    B->>S: POST response to ACS
    S->>S: Verify and map identity
    S-->>B: Establish application session
    B->>S: Access using SP session
```

`AuthnRequest` is the authentication request. The response is received at the SP's **Assertion Consumer Service — ACS**. After valid processing, the SP establishes its application context or session. This is one flow of the Web Browser SSO Profile, not the only transport mechanism for every SAML deployment. [OASIS SAML Profiles, Section 4.1](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

### How do protocol, binding, and profile differ?

- **Protocol** defines message types and interactions, such as authentication requests and responses.
- **Binding** specifies how messages are placed onto a transport mechanism, such as HTTP Redirect or HTTP POST.
- **Profile** combines those components and adds rules for a specific scenario, such as web sign-in.

With HTTP POST Binding, the XML is Base64-encoded in a form field; the response uses the name `SAMLResponse`. **Base64 is a data representation, not security encryption.** [OASIS SAML Bindings, Section 3.5](https://docs.oasis-open.org/security/saml/v2.0/saml-bindings-2.0-os.pdf).

Diagnostic example: the training portal's ACS receives a form with a `SAMLResponse` field. This only indicates that data arrived at the endpoint. It does not prove the form was created by a trusted IdP or that the data is authorized for use by the training portal.

## 5. Metadata establishes federation configuration

Before users sign in, the IdP and SP need to agree on identifiers, endpoints, and related key information. **SAML metadata** provides a format to describe this information. `entityID` identifies the SAML entity; ACS is the SP's endpoint for receiving responses. The two values serve different purposes even though both may look like URLs. Metadata must also be obtained and accepted through a trusted mechanism. [OASIS SAML Metadata, Sections 2 and 4](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf).

Example of information two operations teams need to reconcile:

| Illustrative item | Value or decision |
|---|---|
| IdP entityID | `https://iam.example.com/saml/idp` |
| SP entityID | `https://learning.example.com/saml/sp` |
| SP ACS | `https://learning.example.com/saml/acs` |
| Employee identifier | Both parties agree on an appropriate value and format |
| Attributes to send | Only data used by the training portal |
| Signature verification key | Configured or updated via a trusted metadata source |

A certificate attached to a message does not create a trust relationship on its own. For example, a sender could generate their own key pair and sign data they fabricated themselves. If the SP only checks "there is a valid signature with the certificate inside the XML", the SP has not proven that the signer is the approved IdP.

Operationally, the IAM team and the application team must have designated owners for endpoint changes and key rotation. When the training portal changes its domain name, updating the ACS must be coordinated with the IdP configuration; it should not be solved by allowing any URL to receive responses.

## 6. What must the SP verify?

In the SP-initiated flow above, the checks have direct relationships with one another:

| Check group | Question the SP must answer |
|---|---|
| Issuer | Is it the trusted IdP for this federation? |
| Signature and integrity | Is the content being used properly authenticated according to the profile and configuration? |
| Audience | Is the assertion intended for this SP? |
| Destination | Do Recipient and Destination match the receiving endpoint according to the applicable rules? |
| Timing | Are validity bounds and allowed clock skew satisfied? |
| Transaction correlation | Does the response match a pending request via `InResponseTo`? |
| Anti-replay | Has this assertion been used previously? |

Processing rules for bearer assertions and SSO responses are specified in SAML Profiles. Checking only the signature while ignoring audience, timing, or transaction correlation is insufficient. [OASIS SAML Profiles, Section 4.1.4](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

XML Signature verification must also ensure the application **uses the exact element that was verified**. If the library verifies one assertion while application code reads the identity from a different assertion, a valid signature still fails to protect the misused data. This is a form of XML Signature Wrapping risk. Use a SAML library with comprehensive parsing and verification mechanisms, rather than combining XPath manually with an isolated signature check. [W3C, XML Signature Best Practices, Section 3.1.5](https://www.w3.org/TR/xmldsig-bestpractices/).

Signatures protect authenticity and integrity; encryption protects confidentiality within the encrypted scope. Encryption does not prevent replay of an intercepted message on its own. Protection of transport, assertion data, and acceptance conditions must be designed together. [OASIS SAML Security and Privacy Considerations](https://docs.oasis-open.org/security/saml/v2.0/saml-sec-consider-2.0-os.pdf).

For example: an assertion intended for the HR portal must not be accepted by the training portal just because both are signed by enterprise IAM. The two applications are different recipients. Similarly, a response that has already been used should not be able to create multiple new sessions simply by resubmitting the old form.

## 7. Federated sign-in does not complete authorization and account lifecycle

After identifying Mai, the training portal still must decide which courses Mai can take, which department's data she can view, and whether she can administer content. In the example design, the attribute `department=Engineering` can be an input to policy; it is not automatically synonymous with an administrative role.

An appropriate processing workflow can be described as follows:

```text
Verified SAML result
  -> identify the correct employee within the right federation
  -> look up the application account using agreed rules
  -> verify the account is still permitted to be used
  -> apply application authorization policy
  -> create application session
```

If an email address is used to link accounts, the implementation team must consider email changes, address reuse, and duplicate data across organizations. Do not automatically merge two accounts just because the email strings match without a trusted rule for that federation.

It is also necessary to distinguish three states in the example:

| State | Meaning |
|---|---|
| Assertion within acceptance window | The federation result can be processed under the corresponding conditions |
| Training portal session active | The user can continue interacting according to the SP's session policy |
| Employee account still permitted access | Current lifecycle and authorization decisions for the account |

These three states are not a single clock. When Mai leaves the company, the organization needs a process to handle existing accounts, permissions, and active sessions. Do not treat deploying SAML sign-in as having automatically solved account provisioning or deprovisioning across all applications.

## 8. Misconceptions to avoid

| Misconception | Appropriate understanding |
|---|---|
| Having SAML automatically means having MFA | MFA depends on policy and the requested, verified authentication context |
| With a signature, an assertion can be used anywhere | It must also satisfy audience, timing, and profile constraints |
| Base64 makes an assertion unreadable | Base64 is only an encoding; data still needs protection |
| SSO means sharing passwords with every application | The SP uses the federation result instead of receiving passwords from the assertion |
| Signing in grants all permissions | The application still enforces authorization policies |
| Signing out of one application guarantees ending all sessions | Must consider logout mechanisms and session state of each party |

Self-check with a scenario: Mai has signed in to IAM, opened the training portal, and received an audience error. Re-entering the password will not fix a recipient configuration error. One must check the IdP–SP relationship, the SP identifier, and the audience for which the assertion was issued.

When reviewing a SAML integration, identify who issues the result, who consumes it, where messages travel, and what conditions the SP relies on to establish trust. Only then can federated sign-in be properly connected with session management, identity lifecycle, and the principle of least privilege in IAM.
