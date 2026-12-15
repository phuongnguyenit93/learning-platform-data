# AuthnRequest, Response, and Assertion

In SAML Web Browser SSO, three structures frequently appear together yet carry distinct responsibilities: `AuthnRequest` requests authentication, `Response` returns the protocol processing result, and `Assertion` contains the issuer's claims about the subject. Properly understanding these three structures helps configure Keycloak, read integration errors, and verify trust boundaries without mistaking a syntactically valid XML document for a trustworthy login result.

This lesson uses the model where Keycloak is the Identity Provider, abbreviated IdP, and a reporting application is the Service Provider, abbreviated SP. When Keycloak brokers to an external SAML IdP, roles on the upstream connection reverse: Keycloak is the SP sending requests and receiving responses.

## 1. A login transaction seen through three messages

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as SP Application
    participant K as Keycloak IdP
    B->>S: Open page requiring login
    S->>S: Generate request ID and store pending transaction
    S-->>B: Redirect with AuthnRequest
    B->>K: Send AuthnRequest
    K->>K: Validate request and identify client
    K->>B: Authenticate or use appropriate SSO session
    K-->>B: Form containing SAMLResponse
    B->>S: POST Response to ACS
    S->>S: Verify Response and Assertion
    S->>S: Consume transaction and create application session
    S-->>B: Open authorized resource
```

In this typical flow:

| Structure | Creator | Receiver | Core meaning |
|---|---|---|---|
| `AuthnRequest` | SP | IdP | "Please authenticate the subject according to this request and return the result to the agreed endpoint" |
| `Response` | IdP | SP | "Here is the request processing result, with status and returned data" |
| `Assertion` | IdP | SP | "I assert this information about the subject, under the specified conditions" |

`Assertion` typically sits inside `Response`. It is not a separate HTTP call in the diagram. An error response may contain no assertion usable for login; a response with `Status=Success` must still pass all trust and context checks before creating a session.

The browser acts as a message carrier. Never consider data trustworthy just because it arrives in a form submitted by the browser.

## 2. Example contract between SP and Keycloak

The following values are used throughout this lesson:

| Information | Illustrative value |
|---|---|
| SP Entity ID | `https://reports.example.org/saml/metadata` |
| SP Assertion Consumer Service, abbreviated ACS | `https://reports.example.org/saml/acs` |
| IdP Entity ID | `https://sso.example.org/realms/workforce` |
| IdP SSO endpoint | `https://sso.example.org/realms/workforce/protocol/saml` |
| Request ID | `_req_8c31` |
| Response ID | `_resp_b192` |
| Assertion ID | `_assert_71e4` |
| SessionIndex | `_session_4a72` |

Entity ID is a protocol identifier. Even when formatted like a URL, it is not necessarily a login-receiving endpoint or an address that must be fetched during message processing. The ACS and SSO endpoints are the addresses that receive messages according to the agreed binding.

In Keycloak, the SAML client's Client ID usually corresponds to the SP Entity ID. Actual endpoints and issuer values should be obtained from the deployment's configuration/metadata, especially when reverse proxies or custom root paths exist.

## 3. AuthnRequest: authentication request and result constraints

The example below illustrates structure only; it is unsigned and not meant as a production-ready request to send:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_req_8c31"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://reports.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>https://reports.example.org/saml/metadata</saml:Issuer>
  <samlp:NameIDPolicy
      Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
      AllowCreate="true"/>
</samlp:AuthnRequest>
```

### 3.1. Important fields

| Field | Role | What to verify |
|---|---|---|
| `ID` | Request identifier | Unique per protocol requirements and tied to a pending transaction at the SP |
| `Version` | Protocol version | Matches SAML 2.0 |
| `IssueInstant` | Request creation timestamp | Not confused with the time the user authenticated |
| `Destination` | IdP endpoint receiving the request | Matches expected endpoint |
| `Issuer` | SP issuing the request | Matches registered client/SP |
| `AssertionConsumerServiceURL` | Where to receive response | Must be within the SP's trusted configuration at the IdP |
| `ProtocolBinding` | Binding SP requests for response | Does not describe how the current request itself is transmitted |
| `NameIDPolicy` | Subject format policy requested by SP | Both IdP and SP must support it; do not infer semantics from field names |

An SP can also select an ACS via an index published in metadata per the corresponding configuration/profile. Never accept an arbitrary URL sent by the browser as a safe place to return an assertion.

### 3.2. Options related to how authentication occurs

A request can include additional requirements:

- `ForceAuthn` requests fresh authentication in SAML semantics rather than relying purely on a prior session. It does not automatically mean requiring MFA.
- `IsPassive` requests processing without direct user interaction. If unachievable, the IdP can return an appropriate error instead of displaying an interactive login flow.
- `RequestedAuthnContext` expresses the desired authentication context and comparison method as agreed by both parties.

Do not assume that merely setting a value in the request guarantees every IdP enforces the application's exact security requirement. Support and actual outcomes must be verified, especially when Keycloak brokers to an external source.

### 3.3. Why sign AuthnRequest?

Request signatures allow the IdP to verify that the request came from a trusted SP and that the protected parts were not altered. Signature requirements, verification keys, and bindings must be agreed upon between the SP and Keycloak.

A signed request still must not be allowed to choose an ACS outside the registered scope or claim privileges beyond policy. A signature proves origin and integrity; it does not replace checking message contents and client permissions.

## 4. Response: the protocol result envelope

A successful response can contain an authentication assertion. The following example is unsigned, unencrypted, and intended solely for reading structure:

```xml
<samlp:Response
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_resp_b192"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:02Z"
    Destination="https://reports.example.org/saml/acs"
    InResponseTo="_req_8c31">
  <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>
  <!-- Signature omitted in this illustrative example. -->
  <samlp:Status>
    <samlp:StatusCode
        Value="urn:oasis:names:tc:SAML:2.0:status:Success"/>
  </samlp:Status>

  <saml:Assertion
      ID="_assert_71e4"
      Version="2.0"
      IssueInstant="2026-11-30T03:00:02Z">
    <saml:Issuer>https://sso.example.org/realms/workforce</saml:Issuer>

    <saml:Subject>
      <saml:NameID
          Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">opaque-user-47</saml:NameID>
      <saml:SubjectConfirmation
          Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
        <saml:SubjectConfirmationData
            InResponseTo="_req_8c31"
            Recipient="https://reports.example.org/saml/acs"
            NotOnOrAfter="2026-11-30T03:05:00Z"/>
      </saml:SubjectConfirmation>
    </saml:Subject>

    <saml:Conditions
        NotBefore="2026-11-30T02:59:30Z"
        NotOnOrAfter="2026-11-30T03:05:00Z">
      <saml:AudienceRestriction>
        <saml:Audience>https://reports.example.org/saml/metadata</saml:Audience>
      </saml:AudienceRestriction>
    </saml:Conditions>

    <saml:AuthnStatement
        AuthnInstant="2026-11-30T03:00:01Z"
        SessionIndex="_session_4a72">
      <saml:AuthnContext>
        <saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef>
      </saml:AuthnContext>
    </saml:AuthnStatement>

    <saml:AttributeStatement>
      <saml:Attribute
          Name="email"
          NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:basic">
        <saml:AttributeValue>linh.nguyen@example.org</saml:AttributeValue>
      </saml:Attribute>
      <saml:Attribute
          Name="roles"
          NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:basic">
        <saml:AttributeValue>report-view</saml:AttributeValue>
      </saml:Attribute>
    </saml:AttributeStatement>
  </saml:Assertion>
</samlp:Response>
```

Timestamps are static example data. Do not use this response to test login; a genuinely usable response must satisfy signatures, timing, transaction state, and configured policies.

### 4.1. What does Response convey beyond Assertion?

`Response` has its own identifier, issuer, destination address, request correlation, and processing status. It is the protocol layer wrapping the returned data.

`InResponseTo="_req_8c31"` helps the SP recognize which request the response is answering. The SP must verify that the request genuinely exists in a pending transaction and belongs to an appropriate login context; merely comparing against a string supplied by the response itself is insufficient.

`Destination` is the endpoint receiving the response. It does not replace `Audience`: one constrains where the message is delivered, while the other constrains who is permitted to consume the assertion.

### 4.2. An error status is not a failed Assertion

An IdP can return a response with an error status code without issuing an authentication assertion. Top-level codes such as `Requester` or `Responder` and sub-codes help both sides distinguish request errors from processing errors.

For example, an unachievable passive request can result in a `NoPassive` status under the corresponding code hierarchy. The SP must handle errors and never create a session simply because it received a syntactically valid XML document.

Error messages shown to users should be just sufficient to continue handling; diagnostic details can live in controlled logs, avoiding exposure of user data or sensitive configuration.

## 5. Assertion: who asserts what, and under what conditions?

An assertion is not simply "user logged in." It has an issuer, subject, usage conditions, and statements. In Web Browser SSO, common components include:

| Component | Content |
|---|---|
| `Issuer` | Party making the assertion |
| `Subject` | The subject and how the subject is confirmed |
| `Conditions` | Time limits and usage scope |
| `AuthnStatement` | Information about the authentication event |
| `AttributeStatement` | Attributes about the subject, such as agreed emails or roles |

SAML also has other statement types and profiles. This lesson does not treat every assertion in every context as a browser login result.

### 5.1. Subject and NameID

`NameID` is the subject's identifier in an agreed format. It is not automatically Keycloak's username, email, or internal ID.

- Persistent NameID aims to support stable linking per the scope and policy between parties.
- Transient NameID should not be used as a long-term profile key if its value changes per context/session.
- Email-format NameID must be evaluated for uniqueness, mutability, and email reuse.

The SP should store both the issuer context and an appropriate identifier, rather than merging everyone with the same NameID string from different IdPs into a single account.

### 5.2. SubjectConfirmation and bearer assertions

With bearer subject confirmation, the bearer of the assertion does not prove possession of a private key bound to the assertion in the manner of a proof-of-possession mechanism. Therefore, binding recipient, request, timing, replay protection, and transport are all critical.

`Recipient` in the example is the SP's ACS, and `InResponseTo` ties to the original request. These checks belong to profile-mandated subject confirmation and must not be skipped just because `Conditions` already has an audience.

### 5.3. Conditions and timing

`NotBefore` specifies the earliest time the assertion is valid. `NotOnOrAfter` is the upper bound meaning it is no longer valid at or after that instant.

In the example:

```text
NotBefore:      02:59:30 UTC
IssueInstant:   03:00:02 UTC
NotOnOrAfter:   03:05:00 UTC
```

Do not use `IssueInstant` in place of validity conditions. Clocks across parties must be synchronized, allowing only appropriately bounded clock skew. Raising allowable skew very high to mask timing errors widens the assertion usage window.

If multiple conditions or limits are present, the receiver must enforce all relevant semantics; never pick one easy condition to pass and ignore the rest.

### 5.4. AudienceRestriction

Audience in the example is the SP Entity ID:

```text
https://reports.example.org/saml/metadata
```

It is neither the ACS URL nor a username. A validly signed assertion intended for another SP must not be used to create a session for the reporting application.

### 5.5. AuthnStatement

`AuthnInstant` describes the time of authentication for the issued context. It can differ from the response creation time, especially when the IdP reuses an SSO session.

`SessionIndex` relates to the session described by the IdP and can be used in corresponding logout flows. It is not a request ID, not an assertion ID, and must not be treated as an access token for calling APIs.

`AuthnContext` describes the authentication context per agreement. The value `PasswordProtectedTransport` in the example does not by itself prove MFA was used. An application requiring MFA must have a corresponding contract and verification for the authentication context.

### 5.6. AttributeStatement

Attribute names, NameFormat, value cardinality, and semantics form a contract between the two parties. `email` and `roles` in the example are illustrative choices, not two mandatory names understood by every SP.

Keycloak uses SAML client mappers to emit appropriate attributes. The SP still decides how to use them according to application policy. Receiving a `report-view` string does not mean every resource is authorized for access.

Only issue data needed by the application. Assertions can contain personal data and should not be logged verbatim into ordinary logs.

## 6. Four types of IDs that must not be mixed up

| Value | Represents | Primary use |
|---|---|---|
| Request ID | Authentication request | Correlating a response with a pending transaction |
| Response ID | Result message | Identifying and processing the message per implementation |
| Assertion ID | Assertion issued by the IdP | Identifying the assertion and supporting replay protection per profile/policy |
| SessionIndex | Described IdP-side authentication session | Associating with appropriate session management/logout |

In the example, both `Response.InResponseTo` and `SubjectConfirmationData.InResponseTo` reference `_req_8c31`. They do not reference `_resp_b192` or `_session_4a72`.

Pending request state needs an expiration and must be consumed as part of the login procedure. For multi-node SP deployments, transaction storage and replay protection must work consistently when a response returns to a different node or when a request is replayed.

## 7. Response signatures and Assertion signatures have different scopes

An implementation may sign the response, sign the assertion, or sign both per the contract between IdP and SP. One should not infer "both must always be present" or "any signature at all is enough."

What matters is:

1. Both parties' policies agree on what must be signed.
2. Signatures are verified using the trusted key of the right issuer.
3. The data used to establish identity and permissions is precisely the data that was protected and verified.
4. Remaining protocol conditions are still checked.

If only the assertion is signed, do not automatically treat all outer response fields as having integrity guaranteed by that signature. If the response is signed, the receiver must still process the assertion inside the response properly and per an accepted profile.

Use a maintained SAML library or product to handle signatures, XML canonicalization, ID-based element selection, and profile checks. Never write custom logic like "find the first Signature element and take the first Assertion." That can lead to consuming data different from the data that was verified.

Verification keys must come from trusted configuration or verified metadata. A certificate carried inside the message itself does not make the issuer trustworthy.

## 8. Encryption and Base64 do not replace signatures

A response may contain an `EncryptedAssertion` instead of a directly readable assertion. The receiver needs the matching decryption key and then continues verifying signatures and context according to policy.

Distinguish between:

| Mechanism | What does it protect? |
|---|---|
| XML signature or binding signature | Integrity and origin within the signed scope |
| Assertion encryption | Confidentiality of contents against parties without the decryption key |
| TLS | Transport channel between endpoints |
| Base64 | Data encoding representation, not a confidentiality or authentication mechanism |

A Base64 response can be decoded effortlessly. Do not send assertions, session data, or sensitive fields to public logging systems just because they are Base64-encoded.

## 9. Bindings determine how messages are transported

A SAML message is the protocol payload; a binding is how it is carried over a specific transport mechanism.

### HTTP-Redirect

`AuthnRequest` is usually compressed per the binding's specified format, Base64-encoded, and URL-encoded into the `SAMLRequest` query parameter. When using Redirect binding signatures, the signature covers the encoded parameters per binding rules, not simply decompressing the XML and validating it like an embedded XML signature.

Parameters such as `RelayState`, `SigAlg`, and `Signature` must be processed by the library according to the rules. Rebuilding query strings manually or altering encoding across a proxy can break the signature.

### HTTP-POST

Messages are Base64-encoded inside a form, typically in the `SAMLResponse` field when the IdP returns results to the ACS. Requests can also be transported via POST when both parties support the corresponding configuration.

A browser automatically submitting a form does not mean the response has been verified by the SP. The SP must validate everything upon receipt.

### RelayState

`RelayState` helps maintain state outside the SAML XML per the binding and deployment contract. It is not a subject identifier or authentication proof.

If used to remember a navigation target, bind it to the transaction and validate permitted destinations. Never accept an arbitrary URL in `RelayState` and redirect users there after login.

## 10. A verification sequence on the receiving side

The exact execution order is determined by the library/profile. In terms of responsibilities, the receiver must cover the following check groups:

1. **Receive on the right endpoint and binding.** Enforce size limits, encoding handling, and safe XML parsing; ensure XML parsing cannot trigger unintended external resource access.
2. **Identify issuer/trust configuration.** Accept only IdPs or SPs registered for the connection in question.
3. **Cryptographic verification per policy.** Verify the proper signature, key, and protected elements; decrypt when needed.
4. **Check status and allowed structure.** Never pick an arbitrary assertion out of a response with abnormal structure.
5. **Check transaction context.** Pending request, `InResponseTo`, `Destination`, `Recipient`, and audience.
6. **Check timing and replay protection.** Enforce validity conditions and consume the message per rules.
7. **Interpret subject and attributes.** Use NameID/issuer per contract, verify required fields.
8. **Create session and decide permissions.** Perform only after the result is accepted; permissions still follow application policy.

Do not turn this list into a hand-rolled SAML parser. It is a model for evaluating the configuration and behavior of an appropriate SAML implementation.

## 11. When Keycloak acts as broker: there are two independent transactions

Suppose a SAML application uses Keycloak, and Keycloak sends users to an enterprise IdP:

```text
Transaction 1:
  Application SP → AuthnRequest A → Keycloak IdP
  Application SP ← Response A     ← Keycloak IdP

Transaction 2:
  Keycloak SP → AuthnRequest B → Enterprise IdP
  Keycloak SP ← Response B     ← Enterprise IdP
```

Request A and Request B have separate IDs. Audience, issuer, recipient, and trust keys also belong to two different connections.

Keycloak does not take Response B and forward it intact to the application. It validates the external source result, processes the user in the realm, and issues Response A per the client configuration.

If the application uses OIDC, Transaction 1 is the corresponding OIDC flow. The external SAML content is still not the application's OIDC access token.

## 12. Assertion expiration does not equal application session expiration

Assertions are used to complete a login transaction within a time window. After the SP accepts it, the SP usually creates its own session with the application's lifecycle policy.

Therefore:

```text
Assertion is no longer allowed to be used to log in again after 03:05 UTC
≠
Application session is guaranteed to terminate automatically at 03:05 UTC
```

Session-related attributes, SP policies, Keycloak sessions, and logout integrations must be evaluated separately. Changing a password or locking an account at the IdP also does not automatically alter every existing application session.

If rapid access revocation is required, you must verify the entire session chain and logout/status-checking mechanisms rather than merely shortening assertion validity.

## 13. Read errors by field instead of changing settings at random

| Symptom | Areas to inspect |
|---|---|
| Client/SP not recognized | AuthnRequest Issuer and SP Entity ID/Client ID |
| ACS rejected | ACS URL/index, binding, and registered URLs |
| Invalid audience | Audience in assertion vs. SP Entity ID |
| Invalid destination/recipient | Public URLs, proxy, ACS, and actual endpoint |
| Matching request not found | InResponseTo, login state, browser session, multiple SP nodes, or expired request |
| Assertion expired/not yet valid | Clocks, NotBefore, NotOnOrAfter, clock skew, and latency |
| Invalid signature | Trusted key, signature placement, binding, algorithm, and payload alteration in transit |
| Login succeeds but permissions missing | Attribute mappers, attribute names, value count, and SP policy |
| Re-login skips password prompt | SSO session, ForceAuthn, and behavior of participating sources |

If a response is POSTed through the browser yet the SP cannot find the transaction, also inspect session/cookie mechanisms and browser behavior. Do not resolve it by disabling `InResponseTo` checks or accepting every unsolicited response.

## 14. Integration verification matrix

The table below describes test cases to run in a test environment; these are not executed results:

| Case | Expectation |
|---|---|
| Valid request and response | Creates proper session for the right user |
| Response has Success but invalid signature | Rejected |
| Validly signed assertion but audience is another SP | Rejected |
| Recipient or Destination differs from agreed endpoint | Rejected per profile/policy |
| InResponseTo does not belong to a pending transaction | Not accepted as a valid SP-initiated response |
| Expired assertion | Rejected |
| Reusing an already consumed result outside policy | Does not create an unauthorized extra session |
| NameID/attributes with Unicode characters | Preserves meaning and values accurately |
| Attribute required by SP is missing | Clear error, no broader default permissions granted |
| Planned signing key rotation | Parties verify using the right keys during transition |
| Response returns to a different SP node | Request state and replay protection remain consistent |
| Logout after login | Session behavior matches contract, not inferred from assertion expiration |

IdP-initiated login does not share the same pending-request context as SP-initiated login. If it must be supported, configure and test it separately rather than disabling correlation checks for all clients.

## 15. How to read a SAML transaction systematically

When reviewing a diagnostic record, answer in order:

1. Who is the SP and who is the IdP on this connection?
2. What is the Request ID and is it still in a pending state?
3. Who issued the Response, where was it sent, and which request is it answering?
4. For which subject, which audience, and which time window was the Assertion issued?
5. Which part of the data is signed and which key is trusted?
6. Does subject confirmation match the recipient and transaction?
7. Which attributes are used to create the account or grant permissions?
8. After accepting the assertion, which session is created and how is it revoked?

The three structures carry sequential responsibilities: `AuthnRequest` describes the request, `Response` reports the processing result, and `Assertion` makes conditional claims. A login session should only be formed when all of these match the established trust contract and transaction context.