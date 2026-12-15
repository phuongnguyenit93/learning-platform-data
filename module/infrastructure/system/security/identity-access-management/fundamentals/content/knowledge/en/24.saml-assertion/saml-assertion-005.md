# Authentication statement

## 1. What is an authentication statement?

In SAML 2.0, an **authentication statement** is a claim by the assertion issuer about an authentication event that took place for the subject. The corresponding XML element is `AuthnStatement`.

In a typical federated sign-in model, the Identity Provider (IdP) authenticates the user and issues an assertion. The Service Provider (SP) receives the assertion, verifies it against the configured trust relationship, and uses the authentication statement to know when and in what context the user was authenticated.

For example, an employee signs in to an HR portal with an enterprise account. The IdP confirms that subject `employee-1842` was authenticated at 08:00 UTC using a specific authentication context. The HR portal does not need to receive the employee's password; it relies on the IdP's valid assertion and local policy to decide whether to establish a session.

An authentication statement does not automatically grant permission to approve payroll or manage accounts. It provides information about authentication; the SP must still enforce access controls appropriate for the application.

## 2. Position in a SAML assertion

A SAML assertion can contain a subject, conditions of use, and statements. The statement types to distinguish include:

| Element | Question answered |
|---|---|
| `Subject` | Which subject is the assertion about? |
| `Conditions` | Within what constraints may the assertion be used? |
| `AuthnStatement` | What authentication event occurred for the subject? |
| `AttributeStatement` | What attributes about the subject does the issuer provide? |
| `AuthzDecisionStatement` | What authorization decision does the issuer render for a resource and action? |

In SSO, the authentication statement is typically used alongside subject information and may accompany attributes such as department or groups. Not every statement type appears in every assertion or every integration profile.

```text
SAML Response
└── Assertion
    ├── Issuer
    ├── Subject
    ├── Conditions
    ├── AuthnStatement
    │   ├── AuthnInstant
    │   ├── SessionIndex, if present
    │   ├── SessionNotOnOrAfter, if present
    │   ├── SubjectLocality, if present
    │   └── AuthnContext
    └── AttributeStatement, if present
```

The diagram omits signatures and other details to show the position of `AuthnStatement`. A standalone authentication statement is not a complete SAML sign-in response acceptable in a real environment.

## 3. Structure of AuthnStatement

Abbreviated XML example:

```xml
<saml:AuthnStatement
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    AuthnInstant="2026-01-15T08:00:00Z"
    SessionIndex="_idp-session-example-1842"
    SessionNotOnOrAfter="2026-01-15T09:00:00Z">

    <saml:AuthnContext>
        <saml:AuthnContextClassRef>
            urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport
        </saml:AuthnContextClassRef>
    </saml:AuthnContext>
</saml:AuthnStatement>
```

Timestamps and identifiers in the example are illustrative data. This element lacks the enclosing assertion, subject, usage conditions, or signature proof required for an actual sign-in response.

| Field or element | Meaning | Presence in AuthnStatement |
|---|---|---|
| `AuthnInstant` | Timestamp when the authentication event occurred | Required |
| `SessionIndex` | Reference to the authentication session managed by the issuer | Optional |
| `SessionNotOnOrAfter` | Instant after which the described session is no longer considered valid | Optional |
| `SubjectLocality` | Network address or DNS information about where authentication occurred | Optional |
| `AuthnContext` | Context of the authentication event | Required |

Field names are case-sensitive. `AuthnInstant` is an attribute of `AuthnStatement`, not a user attribute inside `AttributeStatement`.

## 4. AuthnInstant: time of authentication

### 4.1. Different from assertion issuance time

`AuthnInstant` indicates when the described authentication event occurred. `IssueInstant` on the assertion indicates when the assertion was issued. The two timestamps may differ.

Example:

| Event | UTC timestamp |
|---|---|
| User authenticates at IdP | 08:00 |
| User accesses application A and receives assertion | 08:05 |
| User continues to access application B using existing SSO session | 08:25 |

The assertion for application B may be issued at 08:25 while still describing the authentication event at 08:00. Receiving a new assertion does not automatically prove the user just re-entered a password or just performed MFA.

### 4.2. Relation to authentication freshness

An application may require sufficiently fresh authentication before allowing sensitive operations. In that case, it must evaluate the authentication timestamp alongside the corresponding policy, rather than only checking whether the assertion is still valid.

```text
Age of authentication event
    = SP evaluation time - AuthnInstant
```

This is a calculation that supports policy. The SP must also handle bounded clock skew, time formatting, and conditions of the SAML profile in use. Do not automatically accept an unreasonable authentication timestamp in the future by widening the tolerance window arbitrarily.

If the re-authentication requirement is not met, the application can initiate a new authentication flow per supported configuration. Do not modify `AuthnInstant` in the assertion to make the event look fresher.

## 5. AuthnContext: in what context was authentication performed?

`AuthnContext` describes the authentication context provided by the IdP. A common representation is `AuthnContextClassRef`, referencing a context class by URI.

For example, `PasswordProtectedTransport` denotes a context class related to password authentication over a protected transport according to that class's definition. It does not prove on its own that the user performed two-factor authentication, nor does it fully describe all protections of the IdP infrastructure.

SAML also permits other context representations such as declarations or declaration references. Therefore, do not assume every valid `AuthnContext` uses only a single representation that application code parses manually.

### 5.1. Do not infer MFA from an arbitrary name

Some federations use agreed context classes or custom URIs to express stronger authentication levels. The SP needs to know clearly:

- Which values are issued by the IdP and committed with what meaning.
- Whether policy at the IdP actually enforces that condition.
- Which values are accepted by the application for each operation.
- How to handle cases where the context is absent, unrecognized, or fails requirements.

Do not look for a string containing `MFA` and assume it is trustworthy proof of multi-factor authentication. A value only has meaning when issued in a verified message and within an agreed trust relationship and policy.

### 5.2. Relationship with RequestedAuthnContext

The SP can send `RequestedAuthnContext` in `AuthnRequest` to express requirements for the authentication context. The IdP processes the request according to its capabilities and integration profile, then returns the corresponding result.

The SP must check whether the context actually returned satisfies policy. Do not treat having requested a context as proof that the IdP certainly satisfied it.

Context comparison methods, such as `exact` or `minimum`, must be understood according to the rules of the profile and integration relationship. Do not compare URIs alphabetically or convert all classes into a generic strength scale on your own.

### 5.3. ForceAuthn is not synonymous with MFA

`ForceAuthn` in an authentication request relates to asking the IdP to re-authenticate rather than relying solely on a prior authentication session. It does not specify using two factors or a particular method on its own.

If an application needs both freshness and an appropriate authentication level, it must design the request and check the result for both conditions. Looking only at a fresh `AuthnInstant` or only at a context name is insufficient for all cases.

## 6. SessionIndex and authentication sessions

`SessionIndex` is a reference to a session described by the IdP. It can be used in coordinating session management, including Single Logout flows when supported by the deployment.

`SessionIndex` should not be treated as:

- The SP application's session cookie.
- An access token that can be sent to an API.
- A credential proving the sender is the user.
- A global identifier that can be matched across all IdPs without context.

When storing federated session data, the application needs to retain necessary context such as issuer, subject identifier, and session index if present. A session index value alone is insufficient to safely identify all sessions or all users.

`SessionIndex` is optional in an authentication statement. Federated logout capability also depends on metadata, endpoints, bindings, logout messages, and each party's policies. Having this field does not mean Single Logout is fully operational.

## 7. Distinguishing timestamps

In a SAML SSO flow, multiple timestamps can appear together while constraining different objects:

| Timestamp | Primary object or meaning |
|---|---|
| `AuthnStatement.AuthnInstant` | Time of the authentication event |
| `Assertion.IssueInstant` | Time the assertion was issued |
| `Conditions.NotBefore` | Earliest boundary for using the assertion under conditions |
| `Conditions.NotOnOrAfter` | Final boundary for using the assertion under conditions |
| `SubjectConfirmationData.NotOnOrAfter` | Time limit of the corresponding subject confirmation data |
| `AuthnStatement.SessionNotOnOrAfter` | Limit of the authentication session described by the statement |
| SP local session lifetime | Managed by the application per policy and federation profile |

`NotOnOrAfter` means at or after that time, the corresponding condition is no longer met. Clock tolerance must be handled according to clear policy; do not treat all timestamps as a single generic expiration field while skipping the remaining checks.

An assertion may only be accepted for a few minutes to establish a session, while the application session has its own lifecycle. Conversely, an application session still having a cookie does not guarantee the initial authentication event remains fresh enough for a privileged action.

The SP must handle `SessionNotOnOrAfter` according to the agreed profile and policy, while controlling its local session. Do not treat the assertion expiration as the period allowed for resending the assertion, and do not use newly issued assertions to indefinitely extend an existing session.

## 8. SubjectLocality: supporting info, not device proof

`SubjectLocality` can provide information such as an IP address or DNS name related to where the subject was authenticated.

This information can be useful for observability or risk evaluation, but it is not guaranteed to be the address the SP sees at the callback. The IdP and SP may sit behind proxies, the user may change networks, and multiple devices may share a NAT address.

Do not grant administrative privileges just because an address considered internal appears in the statement. The SP must evaluate the data source, agreed semantics, and related policy; the presence of an address does not prove a device is managed or that the user satisfied MFA.

## 9. How does the SP use the authentication statement?

Processing `AuthnStatement` sits within verifying the entire SAML response according to the profile in use. It is not a step of extracting an arbitrary XML snippet and trusting its contents.

A conceptual sequence for SP-initiated SSO:

1. Locate the pending authentication request and corresponding IdP configuration.
2. Parse the message using a securely configured SAML/XML component.
3. Verify issuer and signature against metadata, trusted keys, and federation policy.
4. Check response status, audience, destination, recipient, request correlation, and subject confirmation per applicable profile.
5. Check time limits, previously used IDs, and conditions needed to prevent replay.
6. Read the authentication statement from the exact verified assertion; evaluate authentication timestamp and context against application requirements.
7. Map the subject to a local identity in a controlled manner, establish a session, and check business permissions.

The exact internal order depends on the library, but the user session must only be established after required checks succeed.

```text
validatedAssertion = validateSamlResponseUsingTrustedConfiguration(response)
subject = resolveSubjectFromValidatedAssertion(validatedAssertion)
authnStatement = selectStatementAccordingToConfiguredPolicy(validatedAssertion)

requireAcceptableAuthenticationTime(authnStatement)
requireAcceptableAuthenticationContext(authnStatement)

account = mapFederatedSubjectToLocalAccount(subject)
requireAccountAllowedToSignIn(account)
session = establishLocalSession(account, authnStatement)
```

This is pseudocode illustrating responsibilities, not a complete SAML verifier. Do not implement this by using arbitrary XPath to pick the first `AuthnStatement` while ignoring which assertion was protected by the signature.

If an assertion has multiple statements or a message has multiple assertions, the SP must apply a defined processing policy. Do not arbitrarily choose the statement that looks newest or strongest without considering the subject, context, and verified object.

## 10. Signatures, encryption, and trust boundaries

### 10.1. Signatures must protect the exact data being used

Authentication information is only trustworthy when located inside a message verified according to federation policy. A dangerous flaw is verifying the signature on one element while reading the identity or authentication statement from another element injected by an attacker.

This is why a proper SAML processing library is required, checking structure and clearly binding used data to the verified object. Do not solve this merely by checking whether a `Signature` element appears somewhere in the XML.

### 10.2. Encryption does not replace issuer verification

An encrypted assertion helps protect confidentiality for the intended recipient under the mechanism used. Successful decryption does not replace verifying integrity, issuer, audience, and other conditions.

Similarly, a certificate embedded in a message does not become a trusted key merely because it can verify a signature. The source of trust must come from appropriately managed metadata or configuration.

### 10.3. Authentication statement is not access permission

A statement indicating the user authenticated under an accepted context is insufficient to allow viewing salaries or granting administrative rights. The SP must also check account status, tenant, roles, attributes, and policy on the specific action.

Automatically creating accounts on federated sign-in is also a separate identity lifecycle decision. Do not automatically grant broad permissions simply because an assertion has a subject that has never appeared in the local database.

## 11. Scenario: SSO exists but operation needs fresh authentication

Lan authenticates at the IdP at 08:00. At 08:25, Lan opens the admin portal and the IdP issues an assertion based on the existing SSO session. The authentication statement may still record `AuthnInstant` as 08:00.

The portal allows viewing the dashboard, but stipulates that granting privileges must be based on fresh authentication within a short period chosen by the organization, and also requires an authentication context meeting additional requirements.

When Lan chooses to grant privileges, the application must not conclude that an assertion issued at 08:25 means Lan just re-authenticated. It must evaluate both `AuthnInstant` and `AuthnContext`, then initiate the appropriate request flow if unmet.

After receiving the new assertion, the application verifies the full message and actual result. If the IdP cannot provide the required context or the authentication timestamp fails policy, the privilege-granting action must be denied or routed to an approved handling process.

This scenario distinguishes three independent questions: who the user is, whether the authentication satisfies requirements, and whether the user is authorized to perform the action.

## 12. Common mistakes and diagnosis

| Mistake or symptom | Issue | Remediation direction |
|---|---|---|
| Using `IssueInstant` as user authentication time | Confusing assertion issuance with authentication event | Read `AuthnInstant` from the verified statement |
| Treating every `AuthnContext` as MFA | Misjudging authentication level | Map values per agreement and actual policy |
| Enabling `ForceAuthn` then skipping result check | Outgoing request is not proof it was satisfied | Evaluate returned timestamp and context |
| Using `SessionIndex` as a credential | Confusing session reference with access proof | Use only within proper federated session management |
| Treating SP session and IdP session as one | Logout or expiration fails expectations | Track each session separately and design lifecycle coordination |
| Skipping audience or recipient because signature is valid | Assertion could be used at wrong recipient | Verify fully per SAML profile |
| Reading statement outside verified element | Risk of trusting substituted XML data | Use verification output with explicit structural binding |
| Widening time tolerance to handle chronic clock drift | Unintentionally expanding acceptance window | Fix time synchronization and keep bounded tolerance |
| Sign-in succeeds but wrong permissions granted | Mixing authentication with business authorization | Check account, tenant, and RBAC/ABAC separately |

When investigating, log issuer, correlation identifier, error category, and necessary timing data per information protection policy. Avoid storing raw SAML responses or assertions in standard logs because they can contain personal data and sensitive sign-in evidence.

An authentication statement is valuable when the SP properly understands the described authentication event, verifies the assertion containing it, and applies that information within session policy and application access control.
