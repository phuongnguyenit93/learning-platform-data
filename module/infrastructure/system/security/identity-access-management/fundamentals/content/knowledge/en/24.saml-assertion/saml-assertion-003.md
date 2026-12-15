# SAML service provider

## 1. A service provider is an application that relies on authentication results from an IdP

In SAML, a **service provider**, abbreviated **SP**, is the party that provides services to users and relies on information from an identity provider, abbreviated **IdP**, to establish an appropriate identity context. With Web Browser SSO, the SP is typically the application the user wants to access: a learning portal, an HR system, or a work management tool.

Suppose employee Lan wants to access the company's learning portal:

- **SP:** learning portal at `https://learning.example.com`.
- **IdP:** enterprise identity system at `https://identity.example.com`.
- **User:** Lan, interacting through a browser.

The learning portal directs Lan to the IdP to perform or check authentication. The IdP sends the SAML result back to the learning portal through the agreed flow. The SP must verify that result before creating a sign-in session for Lan.

The SP is the party that **relies on and verifies claims from the IdP**, not a party that implicitly trusts any XML sent to it. This role in Web Browser SSO is described in [OASIS SAML 2.0 Profiles, Section 4.1](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

In the illustrative model, the SP does not need to collect Lan's enterprise password. However, the SP remains responsible for whether the internal account is permitted to access the learning portal, which actions it can perform, and how long the local session persists.

## 2. Division of responsibilities between IdP and SP

| Responsibility | IdP | SP in the learning portal example |
| --- | --- | --- |
| Managing enterprise authentication | Authenticates Lan, enforces MFA and authentication policy | Requests appropriate authentication context if supported by the flow and verifies the result |
| Issuing SAML results | Creates response/assertion per trust relationship | Receives and verifies results |
| Protecting keys | Protects IdP signing key | Trusts the proper IdP key; protects SP private key if signing or decrypting |
| Identifying user in application | Provides agreed identifier and attributes | Maps to internal account using safe rules |
| Business authorization | May provide related groups or attributes | Decides who can manage courses, view reports, edit content |
| Application session management | Has its own session at IdP | Creates, maintains, and terminates the learning portal's local session |

For example, the IdP confirming that Lan has authenticated does not mean Lan can administer all courses. The SP must still check granted permissions, account status, and resource scope.

A SaaS provider can act as an SP toward a customer's IdP. Conversely, a system can act as an SP in one relationship while acting as an IdP or broker in another. Role names attach to each protocol relationship, not as fixed labels for an entire product.

## 3. SP identifiers and endpoints

### 3.1. Entity ID is not synonymous with response-receiving address

**Entity ID** is the identifier of a SAML entity. For the learning portal, the design team might choose:

```text
SP entityID: https://learning.example.com/saml/metadata
ACS URL:     https://learning.example.com/saml/acs
IdP entityID: https://identity.example.com/saml
IdP SSO URL:  https://identity.example.com/saml/sso
```

The URLs here are examples only. An Entity ID may look like a URL in form, but its function is an identifier; it is not necessarily an endpoint that a browser must visit.

**Assertion Consumer Service**, abbreviated **ACS**, is the endpoint on the SP that receives SAML sign-in results under a supported binding. In the example, the browser may send `SAMLResponse` to `/saml/acs` via HTTP POST. The endpoint receiving a request does not prove the request is valid.

This distinction helps explain a common configuration mistake: an assertion intended for the right Entity ID can still be sent to the wrong ACS URL, or a response arrives at the right ACS while the audience is intended for a different SP.

### 3.2. Metadata describes integration relationships

SAML metadata can describe identifiers, endpoints, bindings, and public keys used for related functions. The SP side uses the `SPSSODescriptor` role structure; result-receiving endpoints are published using `AssertionConsumerService`. Requirements such as `AuthnRequestsSigned` and `WantAssertionsSigned` can also be declared in metadata. See [OASIS SAML 2.0 Metadata](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf).

Example of an integration contract for the learning portal:

| Item | Illustrative value or decision |
| --- | --- |
| SP entityID | Dedicated identifier of the learning portal in production |
| ACS URL and binding | HTTPS endpoint and HTTP POST registered with the IdP |
| Accepted IdP | IdP identifier of the exact enterprise |
| IdP signature verification key | Obtained from metadata or configuration with verified source and approval |
| SP request signing | Enabled and configured with keys as required by the integration relationship |
| Assertion encryption | Applied only when both parties have agreed and the SP can decrypt |
| User identification attribute | Stable identifier with clear semantics between both parties |
| Group/role attributes | Only accept and map values belonging to the permitted contract |

Do not fetch a metadata URL supplied by an arbitrary caller and trust the keys inside. Metadata is trust-establishing data, so introducing it into configuration must follow a source-authentication and change-control process.

### 3.3. Distinguishing IdP keys from SP keys

| Operation | Party holding corresponding private key | Party using public key |
| --- | --- | --- |
| IdP signs SAML results | IdP | SP verifies signature |
| SP signs requests when required by integration | SP | IdP verifies signature |
| IdP encrypts assertion for SP when configured | SP holds decryption private key | IdP uses SP's public key to encrypt |

Do not ask the IdP to send its private key for the SP to "verify". Signing and encryption solve different goals: source/integrity authentication and content confidentiality. Successful decryption configuration does not replace verifying the issuer.

## 4. How does the SP participate in the SSO flow?

A common flow starts at the application, called **SP-initiated SSO**:

```mermaid
sequenceDiagram
    actor U as Lan
    participant B as Browser
    participant SP as Learning portal - SP
    participant IDP as Enterprise IdP
    U->>B: Open courses page
    B->>SP: GET /courses
    SP->>SP: Create AuthnRequest and store pending transaction
    SP-->>B: Redirect to IdP per binding
    B->>IDP: Send SAML request
    IDP->>IDP: Authenticate or use IdP session per policy
    IDP-->>B: Return SAML result to send to ACS
    B->>SP: POST SAMLResponse to ACS
    SP->>SP: Verify protocol, source, conditions, and anti-replay
    SP->>SP: Map account, check status, create local session
    SP-->>B: Set session cookie and redirect to permitted page
    B->>SP: Access courses using local session
```

In the example, the SP stores a pending transaction, which may include the request ID, expected IdP, expiration, association with the browser, and permitted return destination. The specific design depends on the library, but it must protect the relationship between the initiated request and the received result.

`AuthnRequest` represents the SP's authentication request. `Response` is the result message; inside it may contain assertions. An assertion carries statements about the subject, authentication, or attributes, along with usage constraints. The structure and semantics of these elements are defined in [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

The browser transports messages between parties but is not an authoritative source to self-declare identity. Users can control data sent from the browser; the SP must rely on protocol and cryptographic checks, not on whether a form has a field named `SAMLResponse`.

## 5. What must the ACS check before creating a session?

This is a list of verification layers to understand when implementing an SP. It does not replace the full rules of the profile, binding, and SAML library used.

| Check layer | What to confirm | Example rejected in illustrative system |
| --- | --- | --- |
| Structure and status | Message valid per protocol; success result before processing sign-in | Error response yet application still tries to extract NameID |
| Issuer | Issuer is the accepted IdP for this relationship | Assertion from a different enterprise's IdP |
| Cryptographic protection | Signature valid against trusted key and meets profile/binding/config requirements | `Signature` element present but key does not belong to trusted IdP |
| Recipient and destination | Audience, Recipient, and Destination checked per applicable semantics | Assertion intended for HR portal sent to learning portal |
| Timing | Time conditions and subject confirmation limits remain valid | Result has passed the acceptance deadline |
| Transaction correlation | For request-based flows, `InResponseTo` matches pending transaction and right context | Response for an expired request or one not created by the SP |
| Anti-replay | Used assertion cannot be reused to sign in again | Same assertion submitted a second time to another SP node |
| Application data | Identifier, required attributes, and account status meet policy | Local account has been disabled |

Rules for Web Browser SSO, including Recipient, bearer subject confirmation validity, request correlation, and anti-replay, are specified in [OASIS SAML 2.0 Profiles, Section 4.1.4](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

### Signatures must protect the exact data being used

A critical flaw is checking a signature on one XML portion while extracting the identity from another unprotected portion. This type of confusion is associated with XML Signature Wrapping.

The SP must use the result properly verified by the library, rather than manually searching for an arbitrary `NameID` element with a broad XML query. Use a hardened parser, limit XML processing, and avoid disallowed external entities. See [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html).

Signature requirements on the response and/or assertion depend on the profile, binding, and agreed configuration. Do not weaken signature requirements just to fix an integration error. In the example, if the SP's contract requires signed assertions, an assertion failing that requirement must be rejected even if the response contains seemingly plausible information.

### Short expiration is not enough for anti-replay

Suppose an assertion is valid for a few minutes. If someone intercepts the message and resends it immediately within that window, checking time alone will not detect that it has already been used.

In a multi-node learning portal model, the mechanism recording used assertions must operate cluster-wide and perform first-use detection appropriately. If each node only remembers in its local memory, an attacker replaying it can try another node. This is an operational design requirement of the illustrative system, not merely an XML parser choice.

## 6. Mapping authentication results to accounts and permissions

After protocol verification succeeds, the SP needs to transition from the federated identity to the identity used by the application.

An illustrative design can organize the relationships as:

```text
Verified IdP + agreed subject identifier
                         |
                         v
               Internal identity link
                         |
                         v
             Account in learning portal
                         |
                         v
          Permissions by course, class, and organization
```

### 6.1. Do not assume every NameID is stable

NameID has multiple formats and different semantics; the transient format is unsuitable to be treated by default as a durable account key. Both parties must agree on which identifier is suitable for long-term account linking.

Do not take a NameID string ignoring the issuer and merge accounts across enterprises. Also do not automatically merge privileged accounts just because an assertion has an email matching an existing email. NameID semantics are specified in [OASIS SAML 2.0 Core, Section 2.2 and Section 8.3](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

In the example, the IAM team can approve linking between a stable employee identifier from the enterprise IdP and the internal ID of the learning portal. Changing a display email will not automatically create extra accounts or transfer privileges to someone else.

### 6.2. JIT provisioning needs its own policy

**Just-in-time provisioning**, abbreviated JIT, is the option of creating an internal account when a user signs in for the first time. SAML SSO does not require an application to enable JIT or automatically grant high privileges to new accounts.

For example, the learning portal can choose one of two policies:

| Policy | Behavior on first sign-in |
| --- | --- |
| Pre-provisioned accounts | Only allow sign-in when an admin-provisioned link/account already exists |
| Controlled JIT | Create a minimal account when coming from a permitted IdP and organization, with required attributes present |

Both approaches still need disabled-status controls. Do not automatically reactivate a locked account just because the IdP just issued a valid assertion.

### 6.3. Group attributes do not automatically become administrative permissions

Suppose the IdP sends a group attribute with the value `training-authors`. The SP can map this group to authoring permissions within the agreed scope. That does not mean every group value sent by any IdP is automatically converted into a role of the same name.

An illustrative policy:

```text
If:
  verified SAML result from enterprise A's IdP
  AND local account is active
  AND group training-authors belongs to approved contract
Then:
  map to course authoring permission within enterprise A

When updating a course:
  still verify the course belongs to the granted scope
```

The final check connects SSO to the application's RBAC or ABAC. Federated authentication provides identity; the application still needs to control operations on specific objects.

## 7. IdP session, assertion, and SP session have different lifecycles

| Component | Role | Example |
| --- | --- | --- |
| Session at IdP | Helps IdP recognize the user has authenticated | Lan accessing another application may not need to re-enter password if policy permits |
| SAML assertion | Carries statements and conditions used in the SAML transaction | SP receives and validates when processing sign-in result |
| Local session at SP | Maintains application sign-in state | Session cookie for learning portal after successful SSO |

In the illustrative flow, after creating a local session, the learning portal does not need to resend the same assertion on every course-viewing request. The browser uses the established application session mechanism.

The assertion validity window for accepting sign-in is not automatically the sole lifetime of the local session. The SP must configure appropriate idle timeout, absolute timeout, and other constraints, while handling session limits applied by the message/profile. If `SessionNotOnOrAfter` is present, its limit semantics must not be silently ignored.

When creating a session, the SP must rotate the session identifier per the application's mechanism to avoid retaining an inappropriate pre-authentication session. Cookies need appropriate protection attributes. In particular, SAML HTTP POST can be a cross-site request; cookie configuration, SameSite, and transaction correlation must be designed for the actual flow, not fixed by disabling all CSRF protection in the application.

### Signing out at SP does not automatically sign out everywhere

Lan clicking sign out on the learning portal may only end the SP's session. If the IdP session remains, subsequent access may succeed via SSO again per policy.

Single Logout, abbreviated SLO, is a separate mechanism requiring support and configuration from all parties. Do not treat having SSO as proof of having complete SLO, or treat SLO as a mechanism that automatically revokes all permissions and credentials across the entire system.

For employee departures or special privilege revocation, appropriate account and permission lifecycle mechanisms are needed, including handling existing local sessions. Do not merely wait for the next SAML sign-in to discover that state has changed.

## 8. SP-initiated, IdP-initiated, and RelayState

### 8.1. IdP-initiated flow is a separate support policy

In **IdP-initiated SSO**, Lan clicks the learning portal icon on the IdP's dashboard. The SP may receive a result without a prior AuthnRequest it initiated, also known as an unsolicited response.

Do not apply correlation against a nonexistent request as if it were SP-initiated SSO. Conversely, do not disable correlation checks system-wide just to permit this flow. The SP must explicitly decide whether to support unsolicited responses and apply the corresponding constraints. See [OASIS SAML 2.0 Profiles, Section 4.1.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

For a learning portal that only needs sign-in initiated from the application, the design team can enable only SP-initiated SSO. If the enterprise requires signing in from the IdP dashboard, the additional flow must be intentionally evaluated and implemented, especially risks related to lacking an SP-initiated transaction.

### 8.2. RelayState is not proof of identity

RelayState helps carry state alongside a SAML exchange. In the example, the SP can use a random value referencing a server-side stored return destination:

```text
RelayState: unpredictable reference value
    -> pending sign-in transaction
    -> return destination: /courses/iam-fundamentals
```

The SP should not redirect to any external URL simply because the caller placed it in RelayState. Integrity protection, binding to transaction context where applicable, and limiting allowed destinations are required. RelayState does not replace signatures, assertion checks, or `InResponseTo` correlation.

## 9. Operating the SP in an IAM system

A SAML integration needs to continue operating securely after day one of configuration. For the learning portal, the following operational responsibilities can be assigned:

| Task | Objective |
| --- | --- |
| Metadata and key change management | Rotate IdP/SP keys following process, test beforehand, and avoid trusting an unapproved key |
| Time synchronization | Keep expiration checks reliable; do not increase tolerance indefinitely to mask clock errors |
| Multi-node monitoring | Pending transactions, sessions, and anti-replay work properly when requests traverse different nodes |
| Public address verification | Entity ID, ACS, and URLs behind reverse proxies match production configuration |
| Permission lifecycle management | When accounts are disabled or demoted, application sessions/permissions reflect required policy |
| Auditing | Log results, IdP, internal identifier, rejection reasons, and appropriate correlation IDs |

Do not write raw SAMLResponse or assertions into normal logs: they can contain personal data and high-value data within an authentication transaction. When diagnostics are needed, use access controls, data masking, and appropriate retention periods.

Some symptoms help guide troubleshooting:

| Symptom | What to check first |
| --- | --- |
| IdP reports application does not exist | Entity ID, SP registration, and correct environment |
| Response reaches ACS but is rejected on receiving side | ACS URL, Destination, Recipient, audience, and public address behind proxy |
| Errors start after a key rotation | Current trusted keys, metadata, and key transition plan |
| Intermittent errors across nodes | Transaction storage, session mechanism, replay cache, and clocks |
| Sign-in succeeds but cannot manage courses | Attribute mapping, account status, and permissions on specific courses |

Do not fix the above errors by disabling signature verification, skipping audience checks, or granting administrative privileges by default to all SSO accounts.

## 10. Applying to the learning portal

Suppose Lan belongs to the authoring group of enterprise A and wants to edit a course belonging to enterprise B. IdP A authenticates Lan successfully; the SAML result is validly checked by the SP and Lan's local session is created.

The SP must still deny the edit operation if Lan's permissions are restricted to enterprise A. Successful sign-in proves part of the identity context; it does not expand permission scope over resources.

A complete design for this scenario must answer:

1. Which IdP does the SP trust, and which claims does it trust from that IdP?
2. How does the ACS verify the result and bind it to the right transaction?
3. Which internal account is the subject linked to, and what is its current status?
4. Within what scope are received attributes mapped to permissions?
5. How do local sessions and permissions change when Lan transfers units or has privileges revoked?

That is the core responsibility of the SP in IAM: receiving federated identity results in a verifiable manner, then governing the use of that identity within the service the SP provides.
