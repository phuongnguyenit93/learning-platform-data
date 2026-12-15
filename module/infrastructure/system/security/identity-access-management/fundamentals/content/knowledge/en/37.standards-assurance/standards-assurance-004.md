# Federation Assurance Level

## 1. What Does FAL Assure in Identity Federation?

Federation Assurance Level (FAL) is the assurance level of a federation transaction. It describes the protections applied when an Identity Provider (IdP) conveys authentication results and subject information to a Relying Party (RP) so the RP can establish a session for the right user.

For example, an employee signs in at the enterprise IdP and then opens the contract management portal. The contract portal does not directly verify the password at the IdP; it receives an assertion and decides whether to trust the conveyed result. The assertion may be an OpenID Connect (OIDC) ID Token or a SAML Assertion.

The core question is: "Is the RP receiving the right result, from the right issuer, for the right application, and for the user's actual transaction?" The user having signed in successfully at the IdP is only one part of this chain.

This lesson uses NIST SP 800-63C-4, part of Revision 4, as its baseline. A single IdP may serve transactions at multiple FALs; FAL should not be treated as a fixed attribute attached once to an SSO product name. See [NIST's Federation Assurance Level](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

## 2. Placing FAL Alongside IAL, AAL, and Authorization

| Evaluation Dimension | Core Question | Mistake to Avoid |
| --- | --- | --- |
| IAL — Identity Assurance Level | How thoroughly was the real-world identity verified? | Treating a self-asserted account as identity-proofed |
| AAL — Authentication Assurance Level | How did the subject prove control over the authenticator? | Treating a username as sufficient to trust an auth session |
| FAL — Federation Assurance Level | How is the result transmitted and received within the federation transaction? | Accepting a valid assertion in the wrong transaction or wrong application |
| Authorization | Is the subject allowed to perform the action on this resource? | Treating successful SSO login as granting all permissions |

MFA at the IdP does not fix an RP ignoring audience checks or failing to correlate responses with initiated transactions. Likewise, a well-protected federation transaction does not prove the user is authorized to approve contracts.

In enterprise IAM, these dimensions jointly participate in access decisions but must be evaluated separately. Which levels to apply depends on business needs, user populations, and risk; combinations must still satisfy constraints of applicable standards and policies.

## 3. Why a Valid Signature Is Not Enough

Suppose an ID Token is validly signed by a trusted IdP. The RP can still create the wrong session if it does not validate context.

| Scenario | Why the Signature Alone Does Not Solve It | What Needs Control |
| --- | --- | --- |
| Assertion intended for another app | Content is intact, but wrong intended recipient | Audience and RP configuration |
| Assertion replayed a second time | Signature does not change when data is copied | Replay protection |
| Response from another transaction inserted into current session | Assertion may be genuine, yet bound to the wrong context | Correlation of request, response, and browser session |
| Token signed by an IdP outside the accepted list | Verifiable with a key, yet source is untrusted | Issuer and trust configuration |
| Employee has left the company | Assertions do not replace permission lifecycles | Account status and authorization policies |

Assertion injection is when an attacker causes an RP to process an assertion or assertion reference inserted into the wrong context. It can involve stolen data or data generated for an attack. Therefore, protections must span the protocol, transaction state, and how the RP receives responses. NIST describes this issue in [Protection From Assertion Injection Attacks](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#protection-from-assertion-injection-attacks).

## 4. Three FAL Levels in Revision 4

The levels are cumulative: higher FALs satisfy requirements of lower levels, except where replaced or tightened.

| Level | Key Characteristics to Remember |
| --- | --- |
| FAL1 | Assertion signature is verified; audience is restricted; each RP must prevent accepting the same assertion again. Injection protection is recommended. |
| FAL2 | Adds mandatory injection protection, RP-initiated transactions, single-RP audience, and a pre-established trust agreement. |
| FAL3 | Builds on FAL2 and requires the RP to verify additional authenticator control via holder-of-key assertion or bound authenticator. |

The table is directional, not the complete set of compliance requirements. For example, FAL2 also includes requirements for federated identifiers; FAL3 has specific requirements for identifier and key establishment. Check [all FAL1, FAL2, and FAL3 requirements](https://pages.nist.gov/800-63-4/sp800-63c/fal/) before claiming a level for an implementation.

### FAL1 Still Has Protection Requirements

FAL1 should not be interpreted as "accept any signed JWT." The RP still needs to know which issuer owns the key, whether the assertion is intended for itself, and whether the assertion has already been consumed.

For instance, an RP that skips audience validation cannot cite "we only need the baseline level" to justify that bug. Foundational requirements must still be met.

### FAL2 Binds Responses to RP-Initiated Transactions

A design targeting FAL2 must control the path from when the RP initiates sign-in to when it creates a session. The RP does not simply receive an assertion and look up a matching user.

In the contract portal, the backend can persist a transaction record containing expected issuer, client identifier, anti-CSRF state, nonce, and expiration time. When the callback arrives, the backend matches the response against that record. Any callback not tied to a valid transaction must be rejected.

The trust agreement must also specify participating parties, shared attributes, and accepted assurance levels. Do not use plain email addresses or employee IDs as federated identifiers at FAL2; this identifier must comply with the standard's specific requirements. Sharing an email attribute for a legitimate purpose is separate from using email as the federation identifier.

### FAL3 Adds Evidence at the RP

Two approaches must be distinguished:

- **Holder-of-key assertion:** the assertion identifies an authenticator; the RP verifies the subject controls that authenticator.
- **Bound authenticator:** an authenticator already bound to the account at the RP; the RP verifies it when processing the FAL3 transaction.

Both have phishing-resistance and subject-binding requirements under the standard. Merely adding a public-key field or a `fal=3` claim to a token does not create proof of key control. Initial authenticator binding and recovery procedures are also critical parts of the trust foundation.

These mechanisms are described in [Holder-of-Key Assertions and Bound Authenticators](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#holder-of-key-assertions). MFA performed at the IdP does not replace the additional verification the RP must perform for FAL3.

## 5. Do Not Mix Revision 3 and Revision 4 Definitions

Older material often summarized FAL2 as a signed assertion encrypted for the RP, with FAL3 adding holder-of-key. That was the presentation in [NIST SP 800-63C Revision 3](https://pages.nist.gov/800-63-3/sp800-63c.html#sec4).

Revision 4 organizes FAL requirements around a broader set of controls, particularly around injection, audience, trust agreements, and assertion presentation. Thus, do not use the formula "turn on JWE to achieve FAL2" to evaluate an implementation against Revision 4.

Three goals must be separated:

- Signatures provide origin verification and integrity.
- Encryption protects content confidentiality.
- Transaction correlation, replay protection, and authenticator verification address distinct risks.

An encrypted assertion can still be processed out of context. Conversely, describing FAL per Revision 4 does not permit omitting sensitive-data protection required by the protocol, trust agreement, or applicable regulations.

## 6. Example OIDC Flow with Transaction Controls

Suppose the contract portal is a web backend operating as a confidential client using OIDC Authorization Code Flow with PKCE. The flow below illustrates how controls are organized; by itself it is not proof that the entire system achieves FAL2.

```mermaid
sequenceDiagram
    participant U as Browser
    participant R as RP - Contract Portal
    participant I as Enterprise IdP
    U->>R: Start sign-in
    R->>R: Store transaction, state, nonce, PKCE verifier
    R-->>U: Redirect to IdP
    U->>I: Login request
    I->>I: Authenticate user per policy
    I-->>U: Redirect to callback with code and state
    U->>R: Submit callback
    R->>R: Verify state and browser context
    R->>I: Exchange code, authenticate client, send PKCE verifier
    I-->>R: Return ID Token over back channel
    R->>R: Verify token, nonce, and replay protection
    R->>R: Check assurance, account, and permissions
    R-->>U: Establish application session if compliant
```

In this example:

- `state` binds the callback to the RP's transaction and context, helping prevent CSRF.
- `nonce` is sent by the RP in the request and verified in the ID Token, binding the assertion to the corresponding request.
- PKCE binds authorization code exchange to the transaction's verifier value.
- Client authentication authenticates the confidential client at the token endpoint.
- Checking the expected issuer and token endpoint avoids applying responses against the wrong IdP.

Random values must be unpredictable, time-bounded, and bound to the right transaction. Never accept an arbitrary value supplied by the callback and treat it as RP-generated state.

PKCE, nonce, and state have protocol-specific complementary relationships, yet they should not be lumped into a single "security enabled" toggle. These mechanisms are discussed in [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

## 7. What Does the RP Check When Receiving an ID Token?

An OIDC configuration must handle at least the following validation groups appropriate to the flow and policy:

1. **Issuer:** `iss` matches the configured issuer exactly.
2. **Keys and algorithms:** only use keys belonging to the trusted issuer and permitted algorithms; never let the token specify an arbitrary key source.
3. **Audience:** `aud` is valid for the client; if FAL2 or higher applies, the assertion must target a single RP per NIST requirements.
4. **Timestamps:** token is not expired; handle `iat`, clock skew, and recency per policy.
5. **Correlation:** nonce and response data match the pending transaction.
6. **Replay protection:** protocol mechanisms and state store prevent accepting the same result again.
7. **Subject:** identify the account from the verified issuer and subject.

OIDC also has flow- and claim-dependent conditions, such as handling `azp`, `auth_time`, and `acr`. Use an appropriate protocol library and configure it properly; the list above does not replace the [OIDC Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation) specification.

Do not use an ID Token as an access token to call APIs merely because it is also a JWT. The two token types have different purposes and audiences. Nor assume every access token contains enough data to prove the FAL of the initial login.

## 8. Storing Transaction Context Rather Than Just Reading a Claim

An internal record might look like this:

```json
{
  "transactionId": "login-tx-4f29",
  "expectedIssuer": "https://idp.example.org",
  "clientId": "contracts-portal",
  "framework": "NIST-SP-800-63C-4",
  "requiredFal": 2,
  "federationProfile": "enterprise-oidc-profile-v3",
  "status": "PENDING",
  "createdAt": "2026-11-26T03:00:00Z",
  "expiresAt": "2026-11-26T03:05:00Z"
}
```

This is an illustrative application schema, not a standard OIDC claim set. `requiredFal` is the RP's requirement; it does not prove the result achieved that level. The five-minute window is merely an illustrative choice.

Secrets and correlation values such as PKCE verifier, nonce, and state must be stored, protected, and context-bound per the concrete design. They should not be logged or returned in full to the browser.

A conceptual algorithm:

```text
completeFederation(callback, browserContext):
    tx = transactionStore.lookup(callback.state)

    require tx exists and tx.status == PENDING
    require tx not expired
    require tx is bound to browserContext

    profile = trustedProfiles.lookup(tx.federationProfile)
    require profile is active
    require profile.issuer == tx.expectedIssuer

    tokens = oidcClient.exchangeCode(
        callback.code,
        tx.pkceVerifier,
        profile.clientAuthentication
    )

    identity = oidcValidator.validate(
        tokens.idToken,
        expectedIssuer = tx.expectedIssuer,
        expectedClient = tx.clientId,
        expectedNonce = tx.nonce
    )

    assurance = federationPolicy.evaluateVerifiedTransaction(
        profile, tx, identity, additionalSubscriberProof
    )

    require assurance satisfies tx.requiredFal
    require transactionStore.consumeOnce(tx.id)
    require replayProtection.acceptOnce(identity.assertionReference)

    account = accountStore.resolve(identity.issuer, identity.subject)
    require account is active

    return sessionService.establish(account, assurance)
```

`evaluateVerifiedTransaction` and `replayProtection` represent engineered controls, not functions that guess FAL from a few claims. `additionalSubscriberProof` must be verified via an appropriate mechanism when FAL3 is required.

`assertionReference` is a protocol-appropriate internal replay reference; it does not imply every ID Token must carry a `jti` claim. Nonce correlation and single-use transaction state can participate in this mechanism.

The pseudocode also omits error handling and concurrency. In multi-instance deployments, marking consumption must be atomic and effective cluster-wide. A local per-process cache could allow the same data to be accepted on two instances.

## 9. Applying the Same Principles to SAML

SAML uses different formats and bindings than OIDC, yet the RP must still verify issuer, recipient, validity period, signature, transaction correlation, and replay protection.

For example, in an SP/RP-initiated flow, the application must match the response against the issued request; a signed response not belonging to a pending request must not be automatically bound to the current session. Fields such as audience, recipient, destination, or correlation data must be handled properly according to the applicable profile and binding.

Ensure the object the application consumes is the exact object whose signature the library verified. Having one validly signed XML element does not mean all other data in the message is trustworthy.

For Revision 4 FAL2 requirements, design an RP-initiated journey. Do not keep an endpoint accepting assertions untied to RP transactions and assume isolated signature checks are enough.

## 10. Selecting FAL Based on Risk and Operability

An application can separate requirements between viewing general information and performing sensitive tasks. Illustrative example: an internal portal requires federation under an approved profile for login, while the admin section requires a stronger transaction alongside privileged permissions.

When considering FAL3, additionally analyze the risk of IdP compromise and the feasibility of using an extra authenticator at the RP. This mechanism mitigates specific risks in the trust chain; it does not make the system immune to compromise of the RP, user device, or provisioning workflow.

A service unable to satisfy the required level needs well-defined behavior: deny the task or route to an approved exception process. Never silently downgrade requirements just to let sign-in finish.

## 11. Session, Key, and Access Lifecycles

FAL describes the completed federation transaction; it does not replace subsequent session management policies.

In the contract portal, a session created from a compliant transaction still needs expiration times, re-authentication policies, and current permission checks. A suspended user or revoked contractor must not retain access simply because an earlier session logged in successfully.

Operationally, prepare for IdP key rotation, compromised key revocation, metadata fetch failures, loss of the transaction correlation store, or lost authenticators. Never resolve incidents by disabling signature verification or accepting unconfigured issuers.

For FAL3 using bound authenticators, adding, replacing, and recovering authenticators directly affect the trust base. If recovery allows attaching an attacker's key, subsequent key verification may operate properly yet protect the wrong person.

## 12. Operational Evidence and Data Minimization

Logs should support investigating which transactions were rejected and why—for example, unaccepted issuer, wrong audience, nonce mismatch, already-used transaction, or missing FAL3 proof.

Store transaction IDs, applied profiles, check outcomes, and appropriate subject references rather than full tokens. Assertions can contain personal data or be abused in attacks if exposed; authorization codes, PKCE verifiers, and tokens should not appear verbatim in routine logs.

Useful evidence for evaluating an implementation includes trust configurations, key policies, transaction binding mechanisms, replay protections, and handling of unmet assurance requirements. A screenshot saying "SSO succeeded" proves none of those conditions.

## 13. Self-Check Scenario

An employee signs in with MFA at the IdP. Afterward, the contract portal receives an ID Token with a valid signature, yet `aud` contains only the HR portal's client identifier.

The contract portal must reject it. User authentication at the IdP does not turn a token into an assertion valid for every RP. Allowing it because "it is the same enterprise IdP" breaks audience boundaries.

In a second scenario, the audience matches, yet the nonce belongs to a different transaction. The portal must also reject it because the assertion is not properly bound to the transaction being completed.

In a third scenario, the transaction meets the required federation level, yet the user lacks permission to read contracts for the current tenant. The application must deny at the authorization step. FAL provides a trust foundation for accepting identity; RBAC, ABAC, tenant isolation, and permission lifecycles still govern which resources may be used.
