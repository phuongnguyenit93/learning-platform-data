# FAL1

## 1. What Is FAL1?

**Federation Assurance Level 1 — FAL1** is the baseline assurance level for identity federation transactions in the NIST guidelines. This level focuses on the identity consumer receiving and verifying an assertion from an identity provider to establish a session for the right subject.

This lesson uses **NIST SP 800-63C-4, final release July 2025**, as the baseline for requirements. Always state the version when describing or evaluating an FAL level, as how requirements are organized has changed across revisions. [Official publication information](https://csrc.nist.gov/pubs/sp/800/63/c/4/final)

In common architectures:

- **Identity Provider — IdP** authenticates the user and issues an assertion.
- **Relying Party — RP** receives and validates the assertion, and establishes a session at the application.
- **Assertion** is a verifiable statement about a subject or authentication event. ID tokens in OIDC and SAML assertions are examples.
- **Subscriber** is the person whose account is used in the federation process.

FAL1 permits several deployment choices, yet still carries mandatory requirements. An application that simply decodes a token and extracts a username lacks sufficient basis to conclude the transaction is protected at FAL1.

After this lesson, you will be able to distinguish the key requirements of FAL1, explain bearer assertions, design verification at the RP, and recognize the limits of this assurance level within an IAM system.

## 2. FAL1 Does Not Mean IAL1, AAL1, or Low Permissions

| Aspect | Primary Question |
|---|---|
| Identity Assurance Level — IAL | Through which process was the account linked to a real-world identity? |
| Authentication Assurance Level — AAL | What assurance level does the authenticator-based authentication have? |
| Federation Assurance Level — FAL | How is the transaction conveying and receiving identity evidence protected? |
| Authorization | Which actions may the subject perform on which resources? |

Axes are selected according to service risk and purpose; they do not have to share the same level number. [NIST: Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

For example, a user may authenticate with a strong mechanism at the IdP, yet the RP still accepts a response from the wrong transaction. Strong protection at the authentication step does not fix bugs at the federation step.

Conversely, proper federation validation at the RP does not grant permission to view all resources. After establishing a session, the application still enforces RBAC, ABAC, resource relationships, and designed least-privilege conditions.

FAL1 should not be represented as a business role. This label does not mean the user is read-only, cannot write, or certainly holds no privileges; authorization policy must decide those separately.

## 3. Notable Requirements of FAL1 Under Revision 4

| Item | Position in FAL1 |
|---|---|
| IdP signs assertion using an accepted cryptographic mechanism | Required |
| RP verifies signature using keys bound to the expected IdP | Required |
| Assertion restricts audience; RP confirms it belongs to the recipient set | Required |
| Assertion replay protection at each RP | Required |
| Assertion injection protection | Recommended in the FAL1 definition |
| RP-initiated transaction | Recommended |
| Audience restricted to a single RP | Recommended; may include multiple RPs |
| Trust agreement | May be pre-established or subscriber-driven |
| Identifier and key establishment | May be dynamic or manual |

FAL1 is also subject to common federation requirements. The table does not replace evaluating all applicable clauses. In NIST documents, **SHALL** denotes mandatory requirements, **SHOULD** denotes recommendations, and **MAY** denotes permitted options. [NIST: Federation Assurance Level, Section 2.2](https://pages.nist.gov/800-63-4/sp800-63c/fal/#federation-assurance-level-1-fal1)

A recommendation in the tiering section does not permit dropping mandatory requirements of the protocol or assertion presentation method. For instance, specific clauses for front-channel and back-channel flows still mandate RP protections. Integration profiles must consider those clauses together.

## 4. Bearer Assertions and Recipient Scope

### 4.1. What Is a Bearer Assertion?

With a bearer assertion, the RP does not require the presenter to supply additional proof of authenticator control via FAL3's holder-of-key or bound authenticator mechanisms. The RP must still validate the assertion and transaction conditions.

"Bearer" does not mean any string is accepted or an assertion may be reused indefinitely. Checks on source, integrity, audience, timestamps, and replay protection still play a protective role. [NIST: Bearer Assertions](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#bearer-assertions)

For example, an attacker obtains a genuine assertion intended for a different RP. Having a valid signature does not make it valid evidence for the current RP.

### 4.2. Single or Multiple Audiences

FAL1 allows assertions intended for one RP or a defined set of RPs. Each RP must confirm it is an intended recipient and enforce replay protection within its own scope.

A conceptual data model might look like:

```json
{
  "assertion_id": "assertion_739",
  "issuer": "company-idp",
  "subject": "subject_1042",
  "audiences": ["portal-a", "portal-b"],
  "issued_at": "2026-11-25T03:00:00Z",
  "expires_at": "2026-11-25T03:02:00Z"
}
```

This is an illustrative model, not a complete token or mandatory OIDC field set. Content must be protected per protocol; JSON alone does not create a trustworthy assertion.

In the example above, portal C must not accept the assertion merely because it also uses `company-idp`. Portal A and portal B manage acceptance within their separate scopes; acceptance at A does not allow multiple acceptances at A.

In new designs, restricting to a single RP reduces where an assertion can be used. Permitting multiple audiences is a capability of the assurance tier, not a reason to issue assertions to all applications.

### 4.3. Do Not Confuse Assertions with Access Tokens and Sessions

| Object | Usage to Keep Distinct |
|---|---|
| Login assertion | Represents an authentication event, processed to establish a session at the RP |
| Access token | Checked by APIs per access model and granted scopes |
| Session cookie or identifier | Binds subsequent requests to the application session |

Assertion replay rules do not mean every access token or cookie must become single-use. Each object must be handled per its proper protocol and lifecycle.

For example, after an assertion is accepted, the browser uses the application session for subsequent page loads. The application does not need to re-receive the same assertion to log in again on every page load.

## 5. What the RP Must Verify

### 5.1. Keys Must Belong to an Accepted Source

Cryptographic verification must accompany trust-source checking. A token may be validly signed using an attacker's key; that does not prove it came from an IdP the RP is permitted to trust.

The RP must tie the IdP identifier to corresponding keys and configurations per the trust agreement. Do not take an arbitrary key URL from the request or token and blindly trust any data verified by that key.

Key management also covers rotation, updates, and handling failures to load appropriate keys. One should not fall back to skipping signature verification just to keep sign-in working.

### 5.2. Checking Conditions Beyond Signatures

In a shared IdP model, checks include expected issuer, validity window, audience, nonce when applicable, assurance level conditions, and ensuring the assertion has not been replayed at the RP. [NIST: Assertion Contents and RP Checks](https://pages.nist.gov/800-63-4/sp800-63c.html#assertion-contents)

Corresponding implementation questions are:

1. Was the right response type received for the current protocol step?
2. Is the issuer within the accepted scope?
3. Are cryptographic mechanisms, keys, and protected data configured properly?
4. Is the RP the intended recipient of the assertion?
5. Does the validity window match processing time?
6. Is it properly linked to the original request or session per protocol?
7. Has this evidence been processed previously at the RP?
8. Does the assurance information satisfy policy for the accessed feature?

This list organizes responsibilities, not complete validation code. Proven protocol-handling components should be used while understanding their configuration and error handling.

### 5.3. Mapping Subjects to the Right Account

Once an assertion is valid, the RP must still map to the right account. With OIDC, the subject identifier must be scoped within the issuer's namespace; do not treat a standalone `sub` value as unique across all IdPs.

For example, two IdPs both issuing `sub=42` may refer to two different people. If the RP only stores `42`, a user from one domain could be attached to an account from the other domain.

Similarly, matching emails are insufficient to automatically transfer an old account's data to a new person. A properly verified assertion can still lead to account takeover if internal application linking is flawed.

## 6. Replay Protection: Short Lifetimes Are Not Enough

### 6.1. Replay Within the Validity Window

Suppose an assertion is valid for two minutes. After being accepted by the RP, it is resubmitted within that same window. If the RP only checks timestamps, the resubmission passes that condition.

Thus, a mechanism is needed to distinguish and prevent an assertion from being re-accepted outside permitted conditions. Protocols may use assertion identifiers, nonces, or related fields; do not assume every format shares the same field name `jti`.

Short lifetimes limit exposure windows, yet do not replace replay handling. Conversely, having a usage-tracking store does not permit skipping expiration checks.

### 6.2. Concurrency and Multiple Instances

An RP may run multiple instances. If each instance keeps used-assertion records only in local memory, two concurrent requests hitting two instances may both be treated as first-time arrivals.

Design must guarantee appropriate consistency for acceptance. For instance, a usage record is created via an atomic conditional operation or equivalent protocol mechanism so two threads cannot both confirm unused evidence.

Tracking-key scope must also be right: it may need to cover IdP, RP, and assertion ID, depending on the data contract. Do not assume identical identifier strings from two different sources represent the same evidence.

If the component required for replay protection is unavailable, the RP must follow designed failure behavior to uphold requirements. Dropping checks and creating a session creates a sign-in path lacking declared controls.

### 6.3. Duplicate Requests from Browsers

Users may reload callbacks or browsers may resend requests. The system must distinguish re-displaying results or using an existing session from re-accepting an assertion as a fresh authentication.

Reload experiences should not be solved by reopening all previously used evidence. Handling must bind to the exact transaction and session, while avoiding leaking session info to third parties.

## 7. Assertion Injection Protection at FAL1

Assertion injection occurs when an RP is tricked into processing an assertion or assertion reference in the wrong context, thereby binding a session to an incorrect subject. Evidence may have been stolen or generated for another flow.

For example, the RP is waiting for a response for browser X, yet the callback receives data from transaction Y. Signature verification alone may succeed even though the response does not belong to the active login attempt.

SP 800-63C-4 recommends injection protection at FAL1; clauses covering how assertions are presented introduce further concrete requirements. Mechanisms participating in protection include transaction binding, nonces, state checks, and suitable exchange channels. [NIST: Protection From Assertion Injection Attacks](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#protection-from-assertion-injection-attacks)

The key takeaway is reading tier definitions, general requirements, and the chosen protocol together. Do not seize on a "recommended" word to disable mandatory checks of the deployed library or profile.

RP-initiated transactions help establish state to await the right response. However, merely changing where the flow starts or adding a random value without validating it at the right time does not prove the protection is effective.
