# Verification in the Authentication Flow — Verifying Authentication Evidence

> **Chapter:** Authentication flow  
> **Topic:** Verification (verification step)  
> **Scope:** Security Authentication Fundamentals — checking credentials, passwords, MFA, passkeys, certificates, and federated login results before establishing a session or token.

## Learning objectives

After this lesson, you will be able to:

1. Explain which step **verification** occupies in an authentication flow, which component supplies evidence, and which component decides validity.
2. Separate **authentication evidence verification**, **identity proofing during registration**, **session/token validation**, and **resource authorization**.
3. Design verification criteria for passwords, OTPs, passkeys/WebAuthn, digital certificates, and Identity Provider (IdP) assertions.
4. Identify defenses against **phishing, replay, brute force, credential stuffing, MFA fatigue, session hijacking**, and handling account state changes mid-authentication.
5. Build a verification flow with explicit policies, auditable outcomes, safe error messages, and tests covering success, failure, concurrency, and edge cases.

## 1. Where does verification sit in the authentication flow?

**Verification** is the step where the verifying party (**verifier**) checks whether the evidence presented by a claimant satisfies established criteria for an identity and **a specific login transaction**. If all conditions hold, the system records that the authentication event succeeded; if incomplete or invalid, the system must reject or prompt for the appropriate supplemental factor.

For example, for `lan@example.com`, the browser submits a password. The server must never trust a `"passwordValid: true"` message from the client; it must fetch the password verification record belonging to Lan's account, validate it with a password hashing algorithm, and apply relevant policies. If the system requires MFA, a valid password **completes only part** of verification.

A simplified flow:

```mermaid
flowchart LR
    A["1. Claim / identifier"] --> B["2. Submit or generate evidence"]
    B --> C{"3. Verifier checks"}
    C -- "Invalid / incomplete" --> D["Reject or require additional factor"]
    C -- "Valid and policy satisfied" --> E["4. Record authentication event"]
    E --> F["5. Create session / issue token"]
    F --> G["6. API checks permissions on use"]
```

Step 3 is the focus of this lesson. Steps 4–6 depend on verification results, yet **these decisions should never be conflated**.

| Concept | What is verified | Example |
| --- | --- | --- |
| **Identity proofing** | Does the identifier/account correspond to the claimed real-world person or organization? | Verifying government documents at account onboarding |
| **Authentication verification** | Does the current evidence prove control over an authenticator bound to the account? | Checking password hash, WebAuthn signature |
| **Session/token validation** | Is the prior authentication context still valid for the current request? | Checking cookie, token signature, expiration, revocation |
| **Authorization** | Does the authenticated principal have permission to act on a specific resource? | An employee viewing orders belonging only to their organization |
| **Transaction confirmation** | Did the user confirm intent to execute a specific transaction? | Confirming transfer amount and recipient |

Successful verification **does not prove the real-world owner is operating the keyboard** if the credential was stolen. Nor does it grant access to all resources or confirm intent for a high-value transaction.

## 2. Components and trust boundaries

| Component | Role in verification | Boundary to protect |
| --- | --- | --- |
| **Claimant** — requesting principal | Claims an identity and controls the authenticator | Person or machine can be compromised, phished, or replaced |
| **Client / user agent** | Forwards requests, renders challenges, and collects responses | Client-side data, JavaScript, and UI can be altered |
| **Authenticator** | Produces evidence: password, OTP, signature, or local approval | Secrets/private keys, device integrity, and usage policy |
| **Verifier** | Matches evidence against trusted records, challenges, and policies | Authentication decisions must occur inside the trusted domain |
| **Credential store** | Stores verification material: password hashes, public keys, protected TOTP keys | Read/write access controls, secret protection, lifecycle management |
| **Identity provider (IdP)** | May perform user verification and issue federated evidence | Relying party must check exact issuer, audience, and protocol |
| **Session/token issuer** | Issues access context only after a valid verification decision | Never issue sessions before all mandatory steps pass |
| **Resource API** | Validates session/token and permissions at access time | Never trust client-declared auth flags; check account status |

In federated architectures, the **IdP may act as the user verifier**, while the application verifies assertions/tokens issued by the IdP. These are **two distinct verification layers**: the IdP authenticates the user; the application verifies the **source and validity** of the federated result.

### Foundational questions

- Who is the source of truth for **account status, credentials, and MFA policy**?
- Who generates the challenge, which transaction is it bound to, how long does it live, and when is it invalidated?
- Does the verifier check evidence **server-side or in a trusted environment**, or blindly trust a client-sent flag?
- Can freshly verified evidence be replayed, used on another website, or applied to a different account?
- What mid-flow events force the system to **re-evaluate**: account lockout, authenticator revocation, policy changes, or permission changes?

## 3. Verification contract: inputs, decisions, and outputs

A verification transaction should have its own ID to prevent cross-contamination between concurrent logins. Picture a server-side record:

```text
VerificationTransaction {
    transaction_id: random_unpredictable_id
    account_id: resolved_account_or_pending_identification
    purpose: LOGIN | STEP_UP | REGISTER_AUTHENTICATOR | RECOVERY
    challenge_digest_or_reference: optional_by_method
    created_at: server_time
    expires_at: server_time
    attempts_remaining: policy_bound
    required_methods: policy_decision
    verified_methods: server_verified_evidence_only
    state: PENDING | REQUIRE_MORE | VERIFIED | DENIED | EXPIRED | CONSUMED
}
```

This is a **mental model**, not a fixed protocol standard or schema. Implementations must bind the transaction ID to the appropriate account, method, purpose, and context; a challenge issued for login must never be arbitrarily reused as proof to change a recovery email.

**Baseline conditions before permitting session creation:**

1. Account and credential belong to the registered relationship, are **active and eligible**, and the account is not disabled/blocked by policy.
2. Evidence was actually **verified** by the verifier, not merely decoded or accepted from a client flag.
3. Evidence is unexpired, matches the challenge/context and expected party, and has not been improperly reused.
4. All policy-required factors have passed; evidence from non-independent sources is not double-counted as MFA.
5. Current risk policy does not demand step-up, blocking, or further review.
6. The transaction completes **once**, with no race condition allowing unintended duplicate sessions.

Outcomes should carry **clear semantics**: `VERIFIED`, `REQUIRE_ADDITIONAL_FACTOR`, `DENIED`, `EXPIRED`, `RATE_LIMITED`, or `INTERNAL_ERROR`. Never lump system errors into "wrong password" in telemetry, as that skews analysis; however, **user-facing messages** may be intentionally uniform to avoid revealing account existence.

## 4. Password verification

Passwords belong to the **knowledge** factor. The verifier compares the presented password against a registered verification record, typically via a dedicated salted **password hashing** function with current cost parameters.

### Process

1. Receive identifier and password over a protected HTTPS connection.
2. Apply attempt limits and abuse monitoring tailored to the account and request context.
3. Look up the account record; if missing, execute a matching dummy verification path where needed to reduce timing side channels.
4. Verify the password with a dedicated hash function such as **Argon2id** using the stored salt/parameters; environments needing compatibility may use scrypt or PBKDF2 when appropriate.
5. Check account, credential, and risk policy; if MFA is required, mark **only the password factor passed**, without creating a full authenticated session.
6. Record success/failure **without passwords** and either finish or advance to the MFA challenge.

```text
verifyPassword(identifier, password, requestContext):
    if loginAttemptIsThrottled(identifier, requestContext):
        return RATE_LIMITED

    account = findAccount(identifier)
    password_ok = verifyStoredHashOrDummyHash(account, password)

    if not password_ok or account is null or account.status != ACTIVE:
        recordGenericLoginFailure(requestContext)
        return DENIED

    if credentialRevokedOrPolicyBlocks(account, requestContext):
        return DENIED

    return PASSWORD_FACTOR_VERIFIED
```

**Pseudocode is not a complete implementation.** Real systems must enforce sensible input length limits, bound CPU/memory consumption of hashing, normalize Unicode consistently, protect hash storage, and upgrade hash parameters on legitimate logins. Never use bare SHA-256, MD5, or plaintext storage for password verification.

### Mistakes to avoid

- Matching passwords **in the browser and sending `valid=true`**; the client is an untrusted zone.
- Creating a session after a valid password when policy requires MFA.
- Returning "email not found" distinctly from "wrong password" if doing so raises **account enumeration** risk.
- Locking accounts indefinitely after a few failures, enabling **denial of service** against legitimate users.
- Writing passwords, secret-bearing bodies, or tokens into logs, APM, analytics, or exception traces.

## 5. Verifying OTP codes and possession factors

OTPs provide useful evidence, though verification differs by type:

| Type | What does the verifier check? | Security notes |
| --- | --- | --- |
| **TOTP** | Code derived from registered secret within allowed time window | Clock skew, attempt limits, and preventing reuse of the same code |
| **HOTP** | Code from secret and synchronized counter | Must bound resynchronization window and prevent replay |
| **SMS OTP** | Server-generated random code bound to purpose/session and expiration | Exposed to number hijacking, SIM swaps, message interception, phishing |
| **Email code / magic link** | Context-bound, unused, unexpired single-use code or token | Security depends on the mailbox and delivery path |
| **Push confirmation** | Response from registered device bound to auth challenge/context | MFA fatigue and accidental approvals if missing number matching/details |

### TOTP example

Under TOTP, the authenticator and verifier share a protected secret. The code depends on the secret and a **time step**; the system checks the code across a policy-defined skew allowance.

```text
verifyTotp(account, submittedCode, loginTxn):
    assert loginTxn.state == PENDING
    assert loginTxn.accountId == account.id
    assert not expired(loginTxn)
    assert account.status == ACTIVE

    enforceAttemptLimits(account, loginTxn)
    secret = loadProtectedTotpSecret(account)
    matchedStep = findMatchingAllowedTimeStep(secret, submittedCode)
    if matchedStep is null:
        recordFailedAttempt(loginTxn)
        return DENIED

    if alreadyAcceptedForThisAuthenticator(account, matchedStep):
        return REPLAY_DENIED

    markTimeStepAcceptedAtomically(account, matchedStep)
    recordFactorVerified(loginTxn, "totp")
    return FACTOR_VERIFIED
```

Real implementations must consider request concurrency, clock synchronization across servers, acceptance window size, and network latency. Marking a code "used" must be **atomic**; otherwise, two racing requests can spend the same code simultaneously.

**A short OTP does not become strong merely because it expires quickly.** Enforce attempt limits per transaction/account and block reuse. An OTP typed into a phishing site can be relayed instantaneously to the real site; thus ordinary OTPs **lack phishing resistance comparable to WebAuthn**.

### Push MFA

Push MFA should bind responses to a **specific challenge**, registered device, requesting service, and where appropriate, operation details or **number matching**. The verifier must never let a generic "Approve" complete an unrelated request. Challenges must expire, be rate-limited, and offer a safe "that wasn't me" reporting path.

## 6. Verifying passkeys/WebAuthn

Passkeys/WebAuthn rely on **public-key cryptography**. At registration, the application stores a **credential ID and public key** linked to the account. At login, the authenticator proves private-key capability by signing a **fresh challenge** within the relying party's (RP) context.

Biometrics or a PIN may unlock the authenticator locally on the device; the server verifies the **signed assertion and protocol flags**, without needing fingerprint images or facial scans. The `UV` flag indicates user verification was satisfied by the authenticator—**it does not specifically prove biometrics were used instead of a PIN**.

```mermaid
sequenceDiagram
    autonumber
    participant RP as Server / Relying Party
    participant C as Browser
    participant A as Authenticator
    RP->>RP: Generate fresh challenge and store transaction
    RP-->>C: PublicKeyCredentialRequestOptions
    C->>A: navigator.credentials.get(...)
    A->>A: Verify user locally if required
    A->>A: Sign authenticatorData + hash(clientDataJSON)
    A-->>C: Assertion
    C->>RP: credentialId, clientDataJSON, authenticatorData, signature
    RP->>RP: Verify challenge, origin, RP ID hash, flags, signature
    RP->>RP: Verify active credential/account and complete transaction
    RP-->>C: Create session once policy passes
```

### Verifier checklist for WebAuthn assertions

1. **Transaction:** Challenge generated by server, high entropy, unexpired, matching this login attempt, and unconsumed; bound to transaction/context.
2. **Client data:** Correct operation type (e.g., `webauthn.get`), matching challenge, and **origin** inside the application's trusted allowlist.
3. **RP ID:** `rpIdHash` in authenticator data matches the RP ID accepted by the server for this transaction.
4. **Credential:** Credential ID is registered, belongs to the properly resolved account, and is not revoked.
5. **Signature:** Verified with the stored public key over the exact protocol-defined data structure; never trust client-asserted values.
6. **Flags and policy:** Check **user presence (UP)**; require **user verification (UV)** when policy mandates it. Evaluate other flags/metadata per chosen policy.
7. **Counter and alerts:** Handle signature counters per authenticator characteristics; counters may not increment on synced passkeys, so never use them as the sole indicator of key cloning.
8. **Lifecycle:** Re-check account status at completion, risk policy, and credential eligibility before issuing a session.

**Note on attestation:** Attestation primarily applies during **credential registration** and device-trust policies; you do not require fresh attestation on every WebAuthn login. For standard passkeys, use a reputable WebAuthn library rather than hand-rolling binary parsing and signature checks.

**Phishing resistance** comes from binding evidence to the legitimate recipient's **RP ID/origin** and challenge. A spoofed website generally cannot persuade the authenticator to produce an assertion valid for the real website. This does not stop every session hijacking, XSS exploit, or recovery abuse; strong verification is only one layer of defense.

## 7. Verifying certificates and machine identities

In backends, microservices, or managed devices, authentication can use **digital certificates, mTLS, and private keys** instead of user passwords.

For instance, service A calls service B's API via mTLS:

1. B verifies A's **certificate chain** against allowed trust anchors and CA policies.
2. Checks validity period, key/certificate usage policies, identity in SAN or appropriate attributes, and revocation status where deployment requires.
3. The TLS protocol proves A actually **controls the corresponding private key**, rather than just presenting a public certificate file.
4. B maps the trusted certificate identity to an internal **service principal**.
5. B must still enforce **authorization**: service A may call only its granted endpoints, resources, and scopes.

**A validly signed certificate is not necessarily an accepted certificate.** It must be issued by a trusted authority, unexpired, fit for purpose/identity, and compliant with current policy. A certificate issued for a server connection does not prove an employee's human identity.

### Common mistakes

- Accepting any certificate signed by a widely trusted CA **without verifying service identity**.
- Treating an `X-Client-Cert` HTTP header from the Internet as a TLS-verified certificate; if a reverse proxy forwards certificate metadata, a **trusted proxy boundary** is mandatory.
- Failing to handle key rotation, expiration, or revocation; losing track of which service uses which credential.
- Authenticating a service and granting unrestricted access without least privilege.

## 8. Verification in federated SSO/OIDC login

When an application uses an **Identity Provider (IdP)**, user verification may happen at the IdP. The application (*relying party/client*) validates the evidence supplied by the IdP and maps the user to an internal account.

Clearly distinguish:

- **OAuth 2.0:** Resource access delegation framework; **does not by itself prove the user logged into the application**.
- **OpenID Connect (OIDC):** Adds a user authentication layer with an **ID token** and explicit verification rules.
- **Access token:** Proof to access an API within granted scopes; never arbitrarily treat an API access token as an ID token.

In the common **Authorization Code + PKCE** web flow, confirm that:

1. The returned response matches the **exact initiated transaction**; verify `state` or equivalent CSRF binding per protocol config.
2. The authorization code is exchanged securely, **PKCE** is enforced per client design, and the redirect URI matches registration; never trust browser-fabricated login results.
3. The ID token is checked for **signature and allowed algorithms**, keys from the exact issuer, `iss`, `aud`, `exp`, and mandatory conditions; handle claims like `azp` and `nonce` per protocol context.
4. If the app requires an assurance level or freshness, interpret `acr`, `amr`, and `auth_time` per the **agreement with the IdP** and only after verifying token authenticity. These claims cannot be set by the client.
5. Use the stable **(issuer, subject)** identifier pair for account linking; matching emails alone is insufficient to merge two identities.
6. After all checks pass, the app **still checks local account status**. An IdP reporting a successful login must not bypass a `DISABLED` local account.

**Flawed example:** The client receives an access token from provider X, decodes the payload to grab an email, and asks the server to start a session for that email. Without issuer/audience/signature verification and proper identity binding, this flow risks **token substitution, account confusion, or account takeover**.

## 9. Verification must prevent replay and context confusion

**Replay** occurs when previously valid evidence is reused outside the attempt or purpose it was issued for. In multi-step flows, attackers may also try **account swapping**, **purpose switching**, or **factor swapping** across requests.

| Risk | Example | Defense |
| --- | --- | --- |
| **Challenge reuse** | Resubmitting a WebAuthn assertion from an earlier login | Fresh, random, short-lived, single-use challenge bound to transaction |
| **OTP reuse** | Two parallel requests both submit an already-accepted TOTP | Replay check and atomic consumption per authenticator/time step |
| **Account swapping** | Verifying A's OTP but issuing a session for B | Bind transaction to account, credential, method, and issuer |
| **Purpose switching** | Reusing a login OTP to change a recovery email | Scope challenges/codes to specific actions; use step-up when needed |
| **Audience switching** | Using a JWT meant for API X against API Y | Verify `aud`, issuer, scope, and resource server policy |
| **MFA bypass** | Calling the completion endpoint directly with `password_ok=true` | Manage factor state server-side, never accept from client |
| **Phishing / AiTM** | Fake site relays passwords, OTPs, and steals sessions | Favor phishing-resistant WebAuthn, protect sessions, monitor anomalies |
| **MFA fatigue** | Attacker spams push prompts repeatedly | Rate-limit challenges, number matching, context info, fraud reporting |

**Short lifetimes alone do not stop replay.** A 30-second OTP can still be replayed within those 30 seconds without controls; a valid JWT can still be used by a thief if it is a stolen bearer token. Design explicit bindings around **challenge, principal, purpose, audience, and consumed status**.

## 10. Multi-step verification: state machines and commit points

With password + MFA, avoid checking each factor in isolation and trusting client-sent flags. The verifier needs a **server-side login transaction** and a single commit point recording that all requirements passed.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create authentication transaction
    PENDING --> PRIMARY_OK: First factor verified
    PENDING --> DENIED: Invalid evidence / policy violation
    PRIMARY_OK --> AWAITING_MFA: Policy requires MFA
    PRIMARY_OK --> VERIFIED: No extra factor needed
    AWAITING_MFA --> VERIFIED: Valid MFA satisfying policy
    AWAITING_MFA --> DENIED: Attempt limit exceeded
    PENDING --> EXPIRED: Timed out
    PRIMARY_OK --> EXPIRED: Timed out
    AWAITING_MFA --> EXPIRED: Timed out
    VERIFIED --> CONSUMED: Issue session once
    DENIED --> [*]
    EXPIRED --> [*]
    CONSUMED --> [*]
```

The diagram is illustrative: a passkey login may transition directly to `VERIFIED`; risk-based policies can block even if technical factors pass. Crucially, **never issue a session before the transaction reaches an eligible state**.

### Pseudocode for the overall verifier

```text
finishAuthentication(txnId, evidence, requestContext):
    txn = loadTransactionFromTrustedStore(txnId)
    if txn is null or txn.isExpired or txn.isConsumed:
        return DENIED

    if retryLimitExceeded(txn, requestContext):
        return RATE_LIMITED

    # Isolate method-specific evidence verification.
    verification = verifyEvidenceForBoundTransaction(txn, evidence)
    if not verification.valid:
        recordFailureWithoutSecrets(txn, verification.reasonCode)
        return DENIED

    # Record verified factor server-side; never trust client flags.
    recordVerifiedFactorAtomically(txn, verification.factor, verification.context)

    if not requiredFactorsSatisfied(txn):
        return REQUIRE_ADDITIONAL_FACTOR

    # Recheck at completion point: account/credential may have been disabled.
    account = loadAccountCurrentState(txn.accountId)
    if account.status != ACTIVE or requiredCredentialRevoked(txn):
        denyAndInvalidateTransaction(txn)
        return DENIED

    if riskPolicyRequiresMoreEvidence(txn, requestContext):
        return REQUIRE_STEP_UP_OR_DENY

    # Commit point must prevent two requests from consuming the same txn.
    if not atomicallyConsumeVerifiedTransaction(txn):
        return DENIED

    session = issueFreshSessionWithBoundSubject(account.id)
    recordAuthSuccess(txn, session.reference)
    return session
```

**Race condition note:** If an account can be disabled between the status check and session issuance, enforce consistency around the commit point (transactions, versioning/fencing, status checks at use time, session revocation). `atomicallyConsumeVerifiedTransaction` guarantees only **single consumption of the transaction**, not immunity from all concurrent account-disablement races. Sensitive APIs must still verify **account status and access permissions** at execution time.

## 11. Error handling, rate limits, and user experience

A good verifier rejects invalid evidence while helping legitimate users complete login. Do not equate "security" with permanent lockouts on every typo.

### Client responses

| Internal case | Suggested external message | Required logs/telemetry |
| --- | --- | --- |
| Account missing or wrong password | "Invalid login credentials" | Internal reason code, never log password |
| Wrong/expired OTP | "Invalid or expired code" | Attempt count, challenge type, replay flag if detected |
| WebAuthn challenge used/expired | "Authentication request expired, please try again" | Transaction ID, reason code, device type if needed |
| Additional factor needed | "Please complete additional verification" | Which factors passed, which remain |
| Rate limited | "Too many attempts, please try again later" | Rate-limit bucket/rule, timestamp, source, protected account |
| Account disabled | Policy- and privacy-compliant message | Internal status, reason code, permitted support steps |
| Verifier service temporarily unavailable | "Unable to sign in right now, please try again" | Infrastructure error, correlation ID, alerting trigger |

**Preventing account enumeration:** Consider wording, response timing, and error codes on login/reset requests so adversaries cannot bulk-probe existing accounts. Messaging may become more specific **after trusted access proof exists**, depending on policy.

**Rate limiting:** Apply across multiple dimensions—account, IP/source, device, challenge, factor, and risk signals—so no single distributed bypass works easily. Use backoff, temporary throttling, or step-up challenges. Monitor false rejections and help real users during credential stuffing waves.

**Secret protection:** Never log passwords, OTPs, reset codes, TOTP seeds, private keys, session cookies, or raw refresh/access tokens. Keep secrets out of URLs; treat exceptions, access logs, tracing, and analytics as potential leak paths.

## 12. Verification does not end once a token is issued

After verification succeeds, a session ID or access token carries that authentication outcome for a period. Even so:

- **An unexpired session** does not guarantee the account stays active; accounts can be disabled or privileges revoked.
- **A validly signed JWT** does not mean it belongs to the current API; check `iss`, `aud`, `exp`, scopes, algorithm, and revocation state where applicable.
- **Login authentication strength** does not suffice for every action; changing a recovery email or approving large transfers may need `step-up` and **fresh** proof.
- **Password reset or account recovery** must not automatically restore access to an administratively disabled account without an authorized reactivation decision.
- **New IdP linking** requires verified identity binding; never auto-merge accounts on matching emails.
- **Authorization at resource APIs** remains mandatory. Validly authenticating a user never replaces checking whether they may read someone else's records.

For example, if a user submits a valid passkey at 08:00 and the account is disabled at 08:03, an API receiving the JWT at 08:04 must block access per designed policy; it cannot argue "verification succeeded earlier" to bypass disablement.

## 13. Real-world scenario: enterprise refund portal

An order management system lets staff sign in with password + TOTP; managers can approve large refunds using a passkey. The company integrates SSO from an IdP and runs APIs across multiple servers.

During security testing, the team finds:

1. `/login/complete` trusts an `mfaPassed=true` flag sent from the client.
2. TOTP does not track used codes; two concurrent requests pass with the same code.
3. SSO only decodes the ID token to extract email without verifying issuer/audience/signature.
4. After disabling an account, old JWTs remain accepted by the refund API until expiration.
5. The frontend hides the refund button from regular staff, yet the API checks only whether the user is logged in.

### Defect classification

| Finding | Where is the bug? | Core fix |
| --- | --- | --- |
| Trusting `mfaPassed` from client | **Verification trust boundary** | Manage factor state in trusted verifier; issue session only when policy is satisfied |
| TOTP reused across requests | **Replay/concurrency** | Check and mark accepted OTPs atomically |
| Decoding ID token unverified | **Federation verification** | Verify OIDC tokens/flows per protocol using stable identifiers |
| Stale JWT works post-disable | **Session/token lifecycle** | Revocation/status checking at resource server within SLA |
| Refund API lacks role check | **Authorization** | Enforce principal, action, and resource permissions server-side |

### Fixing the authentication flow

```mermaid
flowchart TD
    A["Login request"] --> B{"Method?"}
    B -- "Password + TOTP" --> C["Verifier checks hash and account status"]
    C --> D["TOTP checks expiration, anti-replay, attempt limit"]
    B -- "Passkey" --> E["WebAuthn checks challenge, origin, RP ID, signature"]
    B -- "SSO" --> F["OIDC checks callback and ID token from IdP"]
    D --> G{"Sufficient evidence and matching account?"}
    E --> G
    F --> G
    G -- No --> H["Reject / request additional proof"]
    G -- Yes --> I["Recheck active account and policy"]
    I --> J{"Allowed to complete?"}
    J -- No --> H
    J -- Yes --> K["Consume transaction and issue session/token"]
    K --> L["API verifies status and resource permissions"]
```

**Key design point:** No single check suffices for the whole diagram. Password verifier, WebAuthn verifier, IdP callback, token validator, and resource authorization must **each verify their own evidence** and pass server-verified objects between layers.

## 14. Verification acceptance test suite

| Test case | Input / condition | Expected result |
| --- | --- | --- |
| **Valid password, MFA required** | Correct password, TOTP incomplete | No full session issued; prompt for missing factor |
| **Wrong password** | Invalid credential | Rejected, brute-force controls applied; no account info leaked |
| **Nonexistent account** | Unregistered identifier | Consistent rejection; does not aid bulk enumeration |
| **Wrong or expired OTP** | Code invalid for transaction | Rejected, attempt counted, no session created |
| **Reused OTP** | Resubmitting already-accepted code in same window | Replay rejected per policy |
| **Two concurrent requests** | Same transaction completed in parallel | At most one completion or OTP usage succeeds |
| **Stale WebAuthn challenge** | Assertion signed over consumed challenge | Rejected, no session created |
| **WebAuthn wrong origin/RP ID** | Assertion from another domain or invalid RP ID | Rejected |
| **WebAuthn missing UV** | Policy requires UV, flag absent | Rejected or prompt for policy-compliant method |
| **OIDC wrong issuer/audience** | Signed ID token meant for another client | Rejected |
| **OIDC wrong state/nonce** | Callback unbound to valid transaction | Rejected |
| **Account disabled mid-flow** | Password checked, account disabled before session issuance | No valid access context created |
| **Credential revoked** | Passkey/TOTP revoked while transaction pending | Rejected per lifecycle policy |
| **API post-disable** | Unexpired old JWT | Resource API blocks per revocation/status policy |
| **Client injects `verified=true`** | Tampered browser request | Carries zero evidentiary value |
| **Verifier infra failure** | Unable to verify evidence | No session issued on unknown outcome; log ops error |
| **Unauthorized account** | Validly authenticated, calls refund for another tenant | Denied by authorization |

To test properly, **probe the resource APIs**, not just the login UI. Replay, race, and account-state tests must run in authorized test environments using test accounts and credentials.

## 15. Logging verification results and measuring assurance

Recording events from a **trusted** verifier distinguishes authentication quality from attack spikes and UX friction.

| Field / event | Purpose | Notes |
| --- | --- | --- |
| `transaction_id`, `event_id`, `occurred_at` | Correlation and deduplication | Random or minimally revealing IDs |
| `account_ref` or `subject_ref` | Per-account/cohort analysis when needed | Avoid exposing emails/sensitive IDs |
| `auth_method`, `factor_type` | **Verified** method used | Never take client-supplied `method` labels unverified |
| `verification_result`, `reason_code` | Track valid, denied, timeout, replay, rate limit | Separate infra failures from wrong credentials |
| `policy_id`, `assurance_context` | Compare outcomes against executed policy | Never assign AAL labels merely for using an MFA product |
| `account_status_at_decision` | Detect sessions issued after disablement | Include timestamp and record version if available |
| `session_issued`, `step_up_required` | Measure partial completions and step-up flows | Never count token refreshes as fresh logins |

Examples of metrics to interpret accurately:

- **Verification success rate:** Successful verification transactions / total valid initiated transactions in scope. Explicitly define whether bots, timeouts, or retries are included.
- **Replay rejection count:** Requests rejected for confirmed evidence reuse, segmented by TOTP/WebAuthn/token.
- **MFA completion rate:** Completed MFA challenges / initiated MFA challenges under consistent policy and counting units.
- **Post-disable authentication issuance:** Sessions/tokens wrongly issued after effective disablement timestamp; a high-priority safety metric to investigate.
- **Phishing-resistant authentication usage:** Sessions backed by verifier-confirmed phishing-resistant methods / total login sessions in scope. Never treat `UV=true` alone as proof that a passkey used biometrics.

You cannot declare "the system is secure" merely from a high login success rate; a lax verifier inflates success rates. Cross-reference **attack testing, policy compliance, actual incidents, false rejections, and per-branch telemetry**.

## 16. Verification design checklist

Before considering an authentication flow secure, ask:

- **Evidence:** Which credential is verified, for which account/device, and is it unrevoked? Are factor proofs distinguished from legal identity proofing?
- **Verifier:** Is the deciding component trusted? Does anything depend on client-supplied `valid`, `verified`, or `mfaPassed` flags?
- **Challenge:** Who creates it, which transaction/purpose/party is it bound to, is it unexpired and unconsumed? Are replay and concurrency handled?
- **Passwords:** Dedicated hashing, salts, rate limits, and non-enumerating responses?
- **MFA/OTP:** Are factors independent, codes protected against reuse, and challenges guarded against MFA fatigue?
- **Passkeys:** Are signature, origin, RP ID, challenge, credential ownership, UP/UV, and account status all checked?
- **Certificates:** Are trust anchors, identities, lifetimes, proof-of-possession, revocation, and service authorization all verified?
- **SSO:** Are token sources, issuer/audience, callbacks, transaction bindings, identifier stability, and local account status verified?
- **Session issuance:** Does it wait for **all** mandatory evidence before minting tokens/sessions? Is there a single-use commit point and fresh status check?
- **Risk:** Are brute force, stuffing, phishing, replay, token theft, and recovery abuse mitigated commensurately with business risk?
- **Post-login:** Do APIs verify sessions/tokens, account status, resource permissions, and step-up when needed?
- **Operations:** Are logs capturing the right events while protecting secrets, tracking failure/replay rates, and tested for races and fail-closed behavior?

### Self-check questions

1. Why is an API returning `passwordValid=true` from JavaScript insufficient as a trusted verification result?
2. When a password is correct but policy requires TOTP, may the system issue a full session yet? Why?
3. What checks beyond the signature are required on a WebAuthn assertion?
4. Does a short-lived TOTP always stop replay? How do you handle two concurrent requests sending the same code?
5. An SSO callback carries an ID token with the right email yet the wrong `aud`. Should a session be created?
6. Why doesn't authenticating a service via mTLS replace API authorization?
7. If an account is disabled after password verification but before session issuance, which state transition must the system protect?
8. If verification succeeds yet the resulting token is stolen, what protections are needed at the session/resource layer?

## Conclusion

**Verification is the decision point establishing the trustworthiness of authentication evidence within a specific transaction.** The server must not merely ask "does this password, OTP, or signature look valid", but verify **whose credential it is, which challenge/website/purpose it was created for, whether it is fresh and unspent, whether it satisfies policy, and whether account status still permits it**. Passwords, MFA, passkeys, certificates, and SSO verify differently yet all demand an **explicit trust boundary**. Issue sessions/tokens only after all mandatory steps pass; downstream APIs must still validate context and enforce authorization. That is the foundation for preventing phishing, replay, and login abuse while building flows that are secure, testable, and auditable.
