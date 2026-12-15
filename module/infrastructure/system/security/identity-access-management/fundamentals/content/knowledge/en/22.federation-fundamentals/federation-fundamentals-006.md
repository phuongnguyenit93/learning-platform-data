# Federation Protocol

## 1. Protocols Enable Two Identity Domains to Understand Each Other

A partner's application wants to allow company A's employees to sign in using identities managed by company A. The application does not want to store employees' passwords, while company A needs to control how authentication occurs and what information is shared.

The two parties cannot simply agree to "just send the username over here." The receiving party needs to know who issued the information, which application the information is intended for, whether it was tampered with, whether it is still valid, and whether it belongs to the exact sign-in attempt currently underway.

A **federation protocol** (identity federation protocol) is a set of rules enabling parties to exchange and process identity information across trust boundaries. The protocol specifies roles, messages, interaction sequences, and conditions for accepting results. The parties' trust relationships and policies determine which sources are trusted, within what scope they are trusted, and what the result may be used for.

A protocol establishes a uniform way to communicate, but does not automatically create a valid trust relationship. Two systems can both support the same protocol yet fail to interoperate or interoperate insecurely if endpoints, keys, identifiers, flows, or policies are misconfigured.

## 2. Roles in a Federation Relationship

A federated sign-in model typically involves the following roles:

| Role | Responsibility in the Model |
|---|---|
| Subject | The user or object being identified by the system |
| Identity provider | Authenticates the subject and issues information per the trust relationship |
| Relying party | Verifies received information and decides whether to establish a sign-in context at the application |
| Browser or client application | Participates in redirects or message transport within the flow used |
| Resource system | Enforces access requests to data or functions, if the architecture separates this role |

Specific names change by protocol. In SAML, learners commonly encounter **Identity Provider**, abbreviated **IdP**, and **Service Provider**, abbreviated **SP**. In OpenID Connect, the corresponding terms commonly used are **OpenID Provider**, abbreviated **OP**, and **Relying Party**, abbreviated **RP**. These roles may be performed by the same product, but do not share the same responsibilities as a result.

For example, an identity gateway may both serve user sign-in and issue tokens for APIs. Originating from the same system does not make sign-in evidence and API-calling credentials the same message type.

The browser is a participant in transport, not an authoritative body confirming that a message is trustworthy. A value appearing at a callback still must be verified according to the protocol and the receiving party's configuration.

## 3. What Must a Federation Protocol Agree Upon?

### 3.1. Format and Meaning of Information

Parties must agree on how to represent information such as issuer, subject, intended recipient, validity period, and shared attributes. A *claim* is information asserted by a party about a subject or an event; an *assertion* is a structured statement message defined by the protocol.

Knowing how to read JSON or XML only handles syntax. The receiving party still must understand what the information is stating and under what conditions it is permitted to rely on that information.

### 3.2. Request and Response Sequence

The protocol defines which party initiates, where requests go, where responses return, and which messages are exchanged directly between servers. Different flows can carry different protection requirements.

Steps from one flow should not be combined with verification rules from another flow merely because messages share similar names. An application must clearly specify the protocol, version, flow, and extensions being applied.

### 3.3. Transport and Profiles

A standards suite may separate message format, transport method, and how they are used for a goal. In that organization, a **binding** describes how messages map onto a transport mechanism; a **profile** combines components and constraints for a specific use case.

Therefore, claiming "supports SAML" does not sufficiently describe compatible sign-in capability. Both sides still must agree on profiles, bindings, and related configuration requirements. Nor should one infer that all protocols organize profiles and bindings in the same way.

### 3.4. Acceptance Conditions and Error Handling

A response may be syntactically well-formed yet untrusted, expired, sent to the wrong recipient, or not part of a permitted transaction. The protocol must be implemented together with appropriate verification rules; the application must not treat successful parsing as successful sign-in.

When conditions fail, the receiving party must halt the corresponding sign-in identity creation path. Error messages for users and operational logs must suffice for troubleshooting without exposing secrets or full credentials.

## 4. SAML, OpenID Connect, and OAuth 2.0

### 4.1. SAML 2.0

SAML defines XML-encoded assertions about authentication, attributes, and authorization decisions, along with protocols for exchanging that information. In federated sign-in, parties apply an appropriate profile so the SP relies on results from the IdP. An assertion is not the user's password. [OASIS SAML 2.0 Core Specification](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

When studying a SAML flow, one must distinguish the authentication request, the response carrying the result, and the assertion that the application actually consumes. Verifying one part of a response while consuming a different unverified part can break the protection semantics of the entire flow.

### 4.2. OpenID Connect

OpenID Connect, abbreviated OIDC, adds an identity layer on top of OAuth 2.0. An **ID Token** conveys information about user authentication to the RP. It serves a different purpose from an access token used to access resources. Verification rules depend on the OIDC flow used. [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

In an application architecture, identifying the user and calling an API may happen in the same journey, yet the processing purpose of each message type must remain separated. One should not pass any token-like string into a generic function and assume it is sign-in evidence.

### 4.3. OAuth 2.0 Does Not Automatically Become a Sign-In Protocol

OAuth 2.0 is a framework enabling applications to obtain limited access to an HTTP service, either on behalf of a resource owner or for the application itself. Receiving an access token alone does not fully define how an application authenticates a user's identity for sign-in. [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).

Consequently, when an integration requirement says "use OAuth to sign in," the specific identity layer or profile, party roles, and result-acceptance rules must be identified. Do not infer the resource owner from any token content the application manages to read.

| Concept | Role to Remember |
|---|---|
| SAML in an appropriate sign-in profile | Exchanges information so the SP relies on the IdP's result |
| OpenID Connect | Identity layer with ID Token and corresponding validation rules |
| OAuth 2.0 | Resource access authorization per applicable framework and profiles |
| JWT | Format for representing information; the format name alone does not define a sign-in flow |
| SSO | Experience of using one authentication across multiple applications; not the name of a single protocol |

## 5. Visualizing a Federated Sign-In Flow

The following diagram is a conceptual model of a browser-based flow. It does not replace the specific steps and requirements of SAML or OIDC:

```mermaid
sequenceDiagram
    participant U as User and Browser
    participant A as Relying Application
    participant I as Identity Provider
    U->>A: Request sign-in
    A->>A: Create transaction context
    A-->>U: Redirect to configured identity provider
    U->>I: Continue authentication flow
    I->>I: Authenticate or evaluate existing session
    I-->>U: Return result via agreed flow
    U->>A: Deliver result to application endpoint
    A->>A: Complete exchange and verify per protocol
    A->>A: Map identity, check local conditions
    A-->>U: Create application session if permitted
```

In a flow with an intermediate code, the application may also need to exchange the code with the issuer's server before obtaining identity information to verify. Not all content passes directly through the browser, and a callback does not always immediately carry the final evidence.

If the user already has a suitable session at the identity provider, that party may not require re-entering credentials on every redirect. However, the application's authentication conditions may require a different or fresher result. SSO does not mean the application must accept every existing session.

## 6. Trust Relationships Must Precede Acceptance Decisions

The application must configure or establish trust relationships through a controlled mechanism. Relevant information may include issuer identifiers, application identifiers, endpoints, keys or certificates, permitted algorithms, callback addresses, and attribute rules.

One must not take the entire trust configuration from an unverified message. For example, if a sender picks where to fetch a key and the application uses that key to verify the sender's own message, a "valid signature" outcome fails to establish the required trust.

In multi-tenant systems, selecting the trust relationship must bind to the right tenant and transaction context. A self-declared field in a message must not grant permission to pick an arbitrary identity source and sign into another tenant.

Metadata or configuration discovery mechanisms help reduce manual entry, yet received data still must bind to an accepted source and an appropriate update workflow. Automating configuration downloads does not equate to automatically trusting every endpoint on the Internet.

## 7. Verifying Results: Signatures Are Only One Part

The check groups below are a general mental framework. Exact field names, mandatory conditions, and implementation methods must come from the specific protocol, profile, and flow; do not use this table as a complete implementation specification.

| Check Group | Question to Answer | Risk If Skipped |
|---|---|---|
| Message type and context | Is this the type of result the endpoint is expecting? | Misusing credentials or responses from another flow |
| Issuer | Is this the right identity source accepted for this transaction? | Trusting information from an unauthorized source |
| Message protection | Are integrity and origin verified using the right mechanism? | Accepting tampered or forged information |
| Recipient and receiving point | Was the result issued for this application and corresponding endpoint? | Reusing a result intended elsewhere |
| Time and conditions | Is the result still valid and meeting usage conditions? | Accepting stale or out-of-scope information |
| Transaction binding | Is the result bound to the exact interaction requiring protection? | Confusing sign-in context or accepting replayed data |
| Processing status | Did the result succeed or report an error; is any part disallowed? | Creating a session from an unsatisfactory response |

In OIDC, `iss` identifies the issuer and `aud` must match the client per ID Token validation rules. With SAML, assertions may contain audience-restriction conditions alongside time conditions. One cannot check only the signature while ignoring recipient semantics and usage conditions. [OIDC ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation), [SAML Core — Conditions](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

In OAuth/OIDC flows with authorization codes, protecting redirects and code exchange is also part of the design. Security requirements appropriate to the client type must be applied, including mechanisms such as PKCE and redirect URI checks; do not treat an outdated flow example as a complete security standard. [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

When implementing, use a maintained protocol library and configure its validation mechanisms for the proper context. Manually decoding tokens to read user fields, or manually parsing XML to pick a node named like an assertion, cannot replace a secure protocol handler.

## 8. From Federated Identity to Local Accounts and Permissions

### 8.1. Identity Mapping

The receiving party must map an external identity to a local subject without confusing two people. In OIDC, the `iss` and `sub` pair is the stable identification basis per the specification; do not use email alone as an equivalent guarantee. [OIDC — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

An illustrative application model:

```text
Selected trust relationship
    + subject identifier from accepted source
    + application tenant context
    → local subject
    → local account, status, and permissions
```

This is a mapping model, not a universal identification formula for every protocol. For each identifier type, uniqueness scope, mutability, and conditions permitted for linking to existing accounts must be understood.

Account linking is a security-impacting operation. Two accounts should not be automatically merged merely because display names match or an email address appears from a source lacking sufficient authority.

### 8.2. Post-Login Authorization

Federation supplies information to identify and build context. The application still must decide permissions on its resources according to policy.

For example, a partner IdP is trusted to identify the partner's employees. That does not mean the partner is permitted to grant administrative roles for the receiving party's application. If a message includes `role=admin`, the application must know whether that source is authorized to assert that attribute in the corresponding scope and which mapping policies are permitted.

Similarly, a signal about how the user authenticated is meaningful only when both parties agree on its interpretation and trust level. One should not infer that every value named "MFA" from any source satisfies requirements for the application's sensitive actions.

## 9. Things a Federation Protocol Does Not Complete on Its Own

### 9.1. Creating and Revoking Accounts

A system may create a local account upon first receiving a valid sign-in. That is a provisioning policy combined with federation, not a mandatory outcome of every protocol.

Conversely, when an upstream account is locked, the target application may still hold its own account and session. Lifecycle workflows, session revocation, credential revocation, and permission revocation are required according to actual integration capabilities. One should not wait for the user to sign in again to discover that the access relationship has ended.

### 9.2. Unifying All Sign-In Sessions

Sessions at the identity provider and sessions at the application are different states. Expiration or logout in one place does not automatically end all sessions in the other places.

To coordinate logout or react to security events, parties must agree upon and implement corresponding mechanisms. Successful federated sign-in does not prove logout and revocation flows are covered.

### 9.3. Securing All Shared Data

Protecting integrity is not encryption for content confidentiality. Transport connections, messages, logs, and stored data each have distinct protection requirements.

Only attributes necessary for the defined purpose should be exchanged. An application's capability to receive many attributes does not create a business need to collect them all. Credentials, tokens, or full assertions should not be logged arbitrarily for debugging errors.

## 10. Operating a Federation Relationship

Parties must manage changes to endpoints, keys, certificates, and policies. An active relationship can break when keys rotate before the receiving party updates or when callbacks no longer match configuration.

Change procedures need to verify acceptance of the new configuration, permitted transition windows, error detection, and retirement of old configurations. Authentication errors should not be fixed by disabling signature, audience, or issuer checks.

Several scenarios illustrating integration quality:

| Scenario | Observable Behavior Required |
|---|---|
| Issuing source outside trust relationship | Result rejected before session creation |
| Result intended for another application | Not used to sign in to the current application |
| Expired message | Handled per time conditions of the applicable flow |
| Callback used out of context | Not bound to a mismatched sign-in attempt |
| Two tenants have users with the same email | Accounts not automatically merged and permissions not granted cross-tenant |
| Key rotated per procedure | System continues verifying the right source via controlled configuration |
| Local account is suspended | Sign-in from a valid source does not automatically bypass suspension |
| Partner sends a high-impact role | Used only if trust policy and mapping permit it |

Logs should record correlation IDs, trust relationship, error category, and appropriate handling outcome. Enough information is needed to distinguish transport errors, protocol validation errors, mapping errors, and local policy errors without exposing full sensitive messages.

## 11. Points to Remember

A federation protocol is how parties exchange and process identity information across trust boundaries. To understand an integration, one must know the roles, message types, flows, protection mechanisms, and acceptance conditions, rather than merely recognizing names like SAML, OIDC, or token formats.

A validly issued result still must have the right source, right recipient, right context, and satisfy usage conditions. Afterward, the application still must map the identity, check local status, and apply permission policies. Federation supports federated sign-in; provisioning, session management, revocation, and identity governance continue to determine the actual access lifecycle.
