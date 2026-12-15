# Binding token to client context

A recovery link can be copied from email, browser history, messaging apps, or unintended logging locations. If merely possessing the link suffices to perform the action, someone who obtains the token can attempt to use it on their own client.

**Binding token to client context** means the server requires additional proof of the usage context established for the recovery token or grant. For example, requiring the secret of the recovery-initiating session, or proving possession of a private key attached to that grant.

The goal is to narrow where a leaked token can be used. This binding must still accompany identity verification, permission scoping, expiration, single-use semantics, and session controls.

The API paths, cookie names, schemas, and flows below are an illustrative design for an account recovery service. They are not a standard protocol to copy verbatim into every application.

## 1. What does "client context" include?

In a recovery flow, "client" can refer to an application, a browser session, or a key pair. Those concepts carry different levels of assurance.

| Context component | What does the server learn? | Limitations |
| --- | --- | --- |
| Tenant, account, case, and purpose | Which target and action the token was issued for | Does not prove who is holding the token |
| Public session or case ID | Which session or case the request references | A non-secret ID does not prove possession |
| Random secret in recovery cookie | Request holds the secret of a server-issued context | Cookies can be stolen; not a hardware identifier |
| Bound public key and valid proof | Client can sign using the corresponding private key | Does not prove the human user's identity by itself |
| IP, User-Agent, language, timezone | Certain request characteristics | Can change, collide across users, or be spoofed |
| Pre-registered authenticator | Can provide proof per its authentication method | Only valid after completing all checks of that method |

You cannot replace proof of possession by adding a `deviceId` field to JSON. If the client chooses a string itself and the server merely compares that string again, anyone who knows the value can send it too.

It must be clearly defined: **what is the binding requiring proof of, who issued the proof, and how could an attacker copy it?**

## 2. Distinguishing mandatory bindings from risk signals

A design can use two groups of conditions:

| Group | Examples in this article | Decision rule |
| --- | --- | --- |
| Mandatory conditions | Matching case, purpose, cookie secret, or proof from bound key | If missing or wrong, do not execute the protected action |
| Risk signals | Network change, browser change, inferred geography | Adjust risk evaluation or require additional proof per policy |

Do not silently turn a mandatory condition into an optional one when it causes friction. Nor should every risk-signal change be treated as proof that the user's account was compromised.

OWASP notes that IP and User-Agent can help detect anomalies, yet attackers can share a network or spoof a User-Agent. Those attributes do not provide reliable binding to defend against all session attacks on their own. [OWASP Session Management Cheat Sheet, Binding the Session ID to Other User Properties](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#binding-the-session-id-to-other-user-properties)

For example, Huy starts recovery over Wi-Fi and then switches to cellular data. A new IP is a normal change that can happen. If the system hard-locks the token to the initial IP, the legitimate user may be blocked despite still holding the right context secret.

Conversely, people on the same corporate network can share the same public IP. IP is not an independent possession factor.

### Signals must have clear provenance

If network addresses are used in evaluation, the server must know which proxies are authorized to supply client information. An `X-Forwarded-For` header sent directly by a caller does not automatically become a verified address.

A missing User-Agent or unreadable fingerprint attribute should be represented as "unknown." Do not assign a default value and then treat requests sharing that default as the same device.

## 3. Choosing when to establish the binding

A question that determines the mechanism's strength is: **is the token bound to a context before potential exposure, or does whoever presents the token first get to pick the context?**

Consider two options:

| Option | Progression | What is protected |
| --- | --- | --- |
| Bound at issuance | Session A is created first; token T is stored with A's binding | Harder for someone who only gets T to use T in session B |
| Bound after first privilege exchange | Any valid holder of T can exchange it for a grant tied to their session | Narrows reuse of the grant post-exchange; does not stop a thief from exchanging T first |

The second option can be useful, but must not be described as protecting the original token from use on another client.

An attribute like a public `client_id` or app name also does not prove a request came from a legitimate installation of that app.

### Binding does not automatically create an extra authentication factor

A token sent via email and a newly created browser cookie represent two secrets in a flow. That does not automatically become MFA.

An attacker can initiate a recovery case in their own browser. If they also control the victim's token delivery channel, they possess both their initiated context and the token. The binding still matches, yet that person is not necessarily the account owner.

Therefore, MFA or passkey recovery requires evidence proportional to the action's risk. Matching binding is only one condition in the decision.

## 4. Illustrative flow: binding to the recovery-initiating session

This design uses a server-generated context secret stored in a cookie on the browser that starts recovery.

### Step 1 — Create context before issuing token

1. The user starts on the official recovery page.
2. The server creates context C with an unpredictable random secret and a finite lifetime.
3. The browser receives a cookie containing C's secret.
4. When policy permits issuing token T, T's record is linked to C, the recovery case, and purpose.
5. Only T is sent via the recovery channel; C's secret is not included in the email.

An illustrative header:

```http
Set-Cookie: __Host-recovery_ctx=<opaque-random-value>; Secure; HttpOnly; SameSite=Lax; Path=/
Cache-Control: no-store
```

With the `__Host-` prefix, the cookie requires `Secure`, `Path=/`, and no `Domain`. `HttpOnly` restricts JavaScript from reading the cookie value, though malicious scripts can still trigger requests carrying the cookie. [OWASP Session Management Cheat Sheet, Cookies](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#cookies)

`Path=/` does not grant system-wide privilege. Recovery permissions remain restricted by the server to appropriate endpoints and operations. `SameSite` choices must fit the link-opening flow; cookie attributes do not replace anti-CSRF design.

### Step 2 — Open link to view continuation page

A GET from an email link only serves to open the page. It does not change passwords, remove MFA, enroll passkeys, or consume single-use authority.

Link scanners, email app previews, and prefetching must be accounted for. Those requests cannot be treated as confirmation actions by the account owner.

Do not place cookie secret C into the URL to "help open it in any browser." If both T and C appear in one copied link, the benefit of requiring two components drops significantly.

### Step 3 — Exchange token via protected request

When the user actively continues, the client sends a POST to the exchange endpoint, including token T per the API contract. The browser attaches cookie C per cookie rules.

The server verifies:

- The token has a valid format, valid secret, and is still permitted for use.
- T is linked to the exact tenant, account, case, and purpose.
- The cookie secret verifies the stored context C.
- T's binding matches C; the case has not been canceled or superseded.
- The request satisfies anti-CSRF mechanisms and policy conditions.
- The action does not exceed attempt budgets and resource limits.

Do not take a `contextRef` from the body and treat it as a substitute for cookie proof. The client may declare a desired identifier; only the server verifies the relationship and secret.

### Step 4 — Issue narrow recovery grant

If checks pass, the server can consume T to create a grant G allowing continuation strictly for the identified case and action.

OWASP describes exchanging a code or URL token for a limited session, such as permitting only password reset. A recovery token should not implicitly open a full login session. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In this example, G has a fresh server-generated secret bound to C. Consuming T and creating G require consistency guarantees; never leave a gap where two requests exchange T for two valid grants.

The grant issued after authorization checks does not reuse a client-supplied session identifier. Nor does the pre-recovery context automatically promote to a login session.

### Step 5 — Re-verify at the final operation

When actually changing the password or performing another recovery step, the server re-verifies G, C, expiration, purpose, and current case status.

A binding match when opening the form does not hold permanent authority. The case may be revoked while the user is typing data.

```mermaid
sequenceDiagram
    participant A as Initiating Browser
    participant S as Recovery service
    participant M as Recovery channel
    A->>S: Start recovery
    S-->>A: Context cookie C
    S->>S: Bind token T to C and case
    S->>M: Send T via permitted channel
    A->>S: GET continuation page
    S-->>A: Page making no state change
    A->>S: POST exchange: T, cookie C, CSRF proof
    S->>S: Verify and exchange T for grant G atomically
    S-->>A: Narrow grant G
    A->>S: POST action with G and C
    S->>S: Re-verify permission and commit change
```

## 5. What should the data model retain?

An illustrative token record can be described as follows. The `Ref` fields are placeholder internal references, not secrets.

```json
{
  "tokenRecordRef": "tr_example",
  "tenantRef": "tenant_example",
  "accountRef": "acct_example",
  "recoveryCaseRef": "rc_example",
  "purpose": "PASSWORD_RESET",
  "bindingMode": "RECOVERY_CONTEXT_COOKIE",
  "bindingRef": "ctx_example",
  "tokenVerifierRef": "verifier_example",
  "issuedAt": "2026-11-23T05:00:00Z",
  "expiresAt": "2026-11-23T05:12:00Z",
  "state": "ACTIVE",
  "version": 1
}
```

The timestamps above are for data illustration only, not a fixed TTL recommendation.

The server stores secret verification data per an appropriate design; never return verifiers to the client. Contexts have their own expirations, states, and verification data. Protecting short codes must also account for offline brute-force risk if verification data leaks.

If using signed self-contained tokens, the signature protects claim integrity—not that the presenter holds the right cookie or private key. The server must still check the corresponding client proof and required revocation state.

### Disallowing binding changes via normal requests

Fields such as `bindingMode`, `bindingRef`, account, and purpose are determined by the server after authorized steps. Clients have no right to mutate them simply through a completion request.

Scenarios that must be blocked in this model include:

- C1's token, while the client sends C2's cookie.
- Case A's token, while the body specifies account B.
- Password-reset token sent to an MFA-removal endpoint.
- Binding requires a key, yet the request asks to use a cookie instead.
- Request supplies a new public key to replace the public key bound to the token.

If policy permits transferring a binding, it must be a dedicated procedure with authorization grounds, not an arbitrary attribute edit.

## 6. CSRF and binding protect different dimensions

A cookie sent automatically by the browser can help verify context, yet also introduces the need to control requests triggered by other websites.

OWASP recommends protecting state-changing requests with appropriate anti-CSRF mechanisms and avoiding GET for those changes. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

In the illustrative flow:

| Component | Question to answer |
| --- | --- |
| Recovery token | Does the client have recovery proof issued for this case? |
| Context cookie | Does the request carry the context bound to the token? |
| Anti-CSRF mechanism | Does the cookie-bearing request meet the origin and interaction contract? |
| Recovery policy | Is the currently held evidence sufficient for this action? |
| Final state check | Is the permission still valid at execution time? |

Do not use the recovery token as an application-wide anti-CSRF value. Both token types need distinct purposes and lifecycles.

Origin and Fetch Metadata can participate in browser request controls per policy. They do not by themselves prove a human or a native app installation; non-browser clients can craft many headers.

When checking Origin, match allowed origins structurally and exactly, including scheme, host, and port. A string merely containing a trusted domain name is insufficient to count as a valid origin.

## 7. When binding to a client key is needed

An application can hold a private key pair and use the private key to generate proof. The token or grant is linked by the server to the corresponding public key.

The idea is that someone who steals the token without access to the key lacks the required proof. However, binding only has value when the server knows exactly which public key was accepted at the right authorization step.

A recovery design must address at least:

1. How the key is established and permission to attach the key to the case is proven.
2. How proof is verified against the exact request and presented grant.
3. Proof freshness, challenges or nonces, and replay controls.
4. Accepted algorithms and key lifecycle management.
5. Handling key loss and device switching without lowering authorization conditions.

A newly generated public key proves ability to use a new key. It does not prove the key creator is the account owner. Enrolling a new passkey during recovery also requires pre-established enrollment authority.

### DPoP is a specifically scoped reference

RFC 9449 defines DPoP to bind OAuth access/refresh tokens to a client key. Proofs must be checked per the protocol, including relationship to the token-bound key, the request, and anti-replay. A valid proof by itself is not an authentication mechanism or access decision. [RFC 9449, Concept and Checking DPoP Proofs](https://www.rfc-editor.org/rfc/rfc9449.html#section-4.3)

If the system uses OAuth with DPoP, implement the protocol contract fully using appropriate components. Adding a self-signed JWT to a recovery endpoint does not turn that endpoint into a DPoP implementation.

DPoP also does not inherently protect the entire request body; transport security and proper action-data handling remain necessary. [RFC 9449, Request Integrity](https://www.rfc-editor.org/rfc/rfc9449.html#section-11.7)

Do not infer that a "non-exportable" key means the client cannot be abused. Malicious scripts in the same context can invoke signing functions or trigger requests while the client is active. Unauthorized key usage must be considered alongside private-key extraction.

## 8. What if the user opens email on another device?

This scenario must be designed from the start, especially when the module serves users who lost an authentication device.

For example, Minh starts recovery on laptop A but opens email on phone B. B has T, but does not have A's C.

A policy locked to the initiating session must handle that absence properly; never mint a new C and rewrite the token to the new C merely because T is valid.

Illustrative options:

| Option | How security semantics are preserved |
| --- | --- |
| Continue in original browser | User enters code or continues on A; A still holds C |
| Start a new case on B | B gets a new context and must complete the new case's recovery proofs |
| Approved context transfer | A protected procedure confirms transferring from the currently authorized context |
| Alternate flow when A is lost | Policy requires other appropriate proof; does not assume old cookie remains |

If allowing a code read from email to be entered on A, the code still needs expiration, attempt limits, and single-use per design. Never ask users to send both the code and cookie to support staff.

A QR code containing both the token and context secret simply transfers all authority to whoever scans it. A QR code does not by itself create approval or ensure the right recipient.

### When the original device is completely lost

Recovery cannot always depend on a device the user lost. Yet having an alternate path does not mean skipping all bindings upon error.

The system needs a path with evidence commensurate to the risk: a registered recovery method, a still-usable authenticator, or an approved identity verification workflow.

If that path does not meet requirements for removing MFA or adding a passkey, a valid token and a new browser alone remain insufficient.

## 9. Handling mismatches without opening shortcuts

In the example, a request with a mismatched binding is denied from performing the action. The public response can guide continuing in the original browser or restarting via the official flow.

Avoid returning:

```text
Token is valid, but your cookie belongs to another session.
Set contextRef to ctx_123 to continue.
```

That message leaks partial check results and encourages the client to manipulate an identifier that should be server-managed.

A safer phrasing:

> Unable to continue recovery in the current context. Please follow the instructions on the official recovery page.

Internal details may distinguish `CONTEXT_MISSING`, `CONTEXT_EXPIRED`, `BINDING_MISMATCH`, and dependency errors, under appropriate viewing permissions.

### Do not consume the token just because someone sent a wrong binding

If an outsider knows a token reference but lacks the secret or cookie, auto-revoking the token on a single mismatch could create a way to disrupt real users.

Anti-abuse policy must separate rejecting a request, attempt rate-limiting, and revoking grants. Never let an unauthenticated endpoint lock out all logins or delete a user's authentication methods merely by supplying an account identifier.

Conversely, never skip binding verification because the context store timed out. When a mandatory condition cannot be verified, there is insufficient basis to grant authority.

## 10. Keeping binding intact across races, retries, and state changes

Binding must be enforced at the grant-exchange point and the action-execution point, not solely in middleware before reading data.

Illustrative pseudocode:

```text
exchange(tokenSecret, contextSecret, request):
    enforceRequestBudget(request)
    verifyRequestProtection(request)

    beginTransaction()
    token = loadAndLockToken(tokenSecret)
    context = loadAuthoritativeContext(contextSecret)

    require token is active and not expired
    require token secret is valid
    require context secret is valid and context is active
    require token.bindingMode == RECOVERY_CONTEXT_COOKIE
    require token.bindingRef == context.ref
    require token.caseRef belongs to the same allowed recovery flow
    require currentPolicyAllowsExchange(token, context)

    grant = createFreshRestrictedGrant(
        caseRef = token.caseRef,
        purpose = token.purpose,
        bindingRef = context.ref
    )
    consumeToken(token)
    recordSafeTransition(token, grant)
    commitTransaction()

    return grant through the protected delivery mechanism
```

This is a logic model, not complete production-ready code. Lookup, secret verification, not-found handling, rollback, and error control require corresponding design.

If context state or policy can change concurrently, isolation levels and versioning must prevent decisions based on stale data.

A still-valid proof or cookie does not give a consumed token new authority. Retrying the same operation needs a dedicated anti-duplication contract; do not use retries to reissue grants indefinitely or alter bindings.

Replicas may have lag. Single-use and revocation conditions must rely on authoritative mechanisms meeting the system's guarantees, rather than whichever stale replica a request happens to read.

## 11. Protection boundaries to state clearly

A scenario table helps articulate the design's exact value:

| Scenario | How does binding to cookie C at issuance help? | Remaining limitations |
| --- | --- | --- |
| Only T is copied to B | B lacks C so protected exchange cannot run | Other flows may have separate conditions |
| Both T and C are stolen | No longer distinguished by those two secrets | Requires scope limits and additional controls |
| Attacker shares IP with victim | Does not gain C merely from sharing a network | IP is only a signal |
| User switches networks while keeping C | Can continue if other policy permits | Still evaluates current risk |
| XSS on recovery page | Cannot rely on HttpOnly to stop all actions | Scripts can act inside the browser context |
| Attacker starts recovery and controls email | Can hold their own matching C and receive T | Binding does not replace owner verification |
| User loses original browser | C may be gone | Needs alternate recovery flow with appropriate proof |

Do not describe every cookie as "device binding." A browser profile can be moved, copied, or run across environments; actual properties depend on the platform and data protection.

Likewise, proof from a newly generated key does not guarantee a specific device is uncompromised. State accurately what was verified without extrapolating to full-device trust.

## 12. Logging binding without exposing recovery authority

A proposed audit event:

```json
{
  "event": "recovery.binding_check_rejected",
  "requestRef": "req_example",
  "caseRef": "rc_example",
  "tokenRecordRef": "tr_example",
  "bindingMode": "RECOVERY_CONTEXT_COOKIE",
  "reasonCode": "BINDING_MISMATCH",
  "stateMutation": "NONE",
  "policyVersion": "policy_example"
}
```

Only log references once the server has a basis to map them. Junk requests may not yet belong to an identified account or case.

Do not log tokens, context cookies, grants, private keys, proofs containing sensitive data, or full recovery URLs. When public-key binding investigation is needed, prefer key references managed by purpose and retention period rather than collecting unbounded device fingerprints.

Useful metrics include missing-context rates, mismatches by client version, restart counts, and rates of users unable to proceed when opening email on another device.

Do not use a high mismatch rate to immediately conclude an attack. It may also reflect blocked cookies, email apps opening different webviews, or an incompletely designed cross-device flow.

## 13. Choosing for a specific recovery flow

To select a binding approach, answer these questions for the exact action being protected:

1. Where could the token be intercepted individually, and could an attacker also obtain the cookie or use the key?
2. Is the context established before issuance or after someone presents the token?
3. Does the normal flow transition across email apps, webviews, browsers, and devices?
4. Could the user lose the very client holding the binding?
5. To what degree is the available recovery evidence sufficient for password reset, MFA removal, or passkey enrollment?
6. When binding is missing, does the system have an approved continuation path or does it accidentally weaken conditions?
7. Does the post-exchange grant preserve restrictions and get re-checked at the final operation?

Binding a token to client context is valuable when conditions are established by the server at the right time, checked with appropriate proof, and paired with clear lost-context handling. Keep the goal concrete: reduce the ability to take a stolen recovery grant into another context, while still verifying the true account owner and exact action scope.
