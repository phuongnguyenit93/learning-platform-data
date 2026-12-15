# FAL2

## Objectives and Context

Within the **Identity assurance** chapter of the identity and access management (IAM) curriculum, FAL2 helps designers evaluate the trustworthiness of transferring authentication outcomes from an identity provider to an application. This is the link connecting centralized login, SSO, and application work sessions.

After this lesson, learners will be able to:

- Distinguish federation assurance from authentication assurance and identity assurance.
- Explain the main requirements of FAL2 and the significance of assertion injection resistance.
- Read an OIDC flow and identify where transaction binding and replay protection are needed.
- Connect federation outcomes to internal accounts, authorization, revocation, and auditing.

**Version scope:** this lesson uses NIST SP 800-63C-4, official release July 2025. When evaluating an older system or document, state explicitly which standard version an FAL2 claim relies upon. [NIST publication page](https://csrc.nist.gov/pubs/sp/800/63/C/4/final).

## 1. Which Step in IAM Does FAL2 Protect?

### 1.1. Parties and Messages

A federated login system typically includes:

| Component | Role in the HR Portal Example |
| --- | --- |
| User, also called subscriber | Employee wanting to view their profile |
| Identity Provider — IdP | Enterprise identity system authenticating the employee |
| Relying Party — RP | HR portal trusting results issued by the IdP |
| User agent | Browser moving the user between the RP and IdP |
| Assertion | Message issued by the IdP for the RP to establish identity and authentication context |

In OIDC, the ID Token acts as the assertion. An assertion may also carry identity attributes. The RP must process this message before creating a login session at the application. [NIST — Common Federation Requirements](https://pages.nist.gov/800-63-4/sp800-63c/Federation/).

For example, employee Lan opens the HR portal. The portal redirects Lan to the IdP; after authentication, the IdP sends the result back to the portal. If the portal simply sees a JWT with a valid signature and immediately creates a session, the portal still does not know whether that JWT belongs to the transaction Lan's browser just started.

The question to solve is: **is the application receiving the exact right result, from the right source, intended for itself, within the exact right login attempt?**

### 1.2. FAL, AAL, and IAL Are Three Separate Axes

| Assurance Axis | Primary Question | Design Decision Example |
| --- | --- | --- |
| IAL — Identity Assurance Level | How trustworthy is the identity proofing process? | Verifying the applicant is indeed the claimed person |
| AAL — Authentication Assurance Level | How strong are the authentication process and authenticator control? | Selecting an MFA mechanism matching login requirements |
| FAL — Federation Assurance Level | How well protected is transferring authentication results and attributes from IdP to RP? | Preventing the application from accepting injected or replayed results |

Selecting levels must rely on service risk and user population. One FAL level does not determine the other two levels. [NIST — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

In the HR portal example, enabling MFA at the IdP addresses authentication risk. The portal must still protect its callback and federation transaction itself. Conversely, a well-bound callback does not prove the employee used two authentication factors.

Similarly, FAL2 does not decide whose profiles Lan may read. After establishing identity, the application must still check permissions per specific resource and action.

## 2. Core Requirements of FAL2

FAL2 inherits FAL1 requirements, including signing assertions and verifying signatures using keys bound to the expected IdP. The following points require attention when reading 800-63C-4:

| Requirement | Meaning |
| --- | --- |
| Strong assertion injection protection | Prevents mistakenly accepting results from another transaction |
| RP-initiated transaction | RP holds a pending request to match responses against |
| Single RP per assertion | Restricts audience and verifies at the RP |
| Replay protection | RP does not accept the same assertion again |
| Federation identifiers contain no plaintext PII | Avoid using email, username, or employee ID as the federation identifier |
| Pre-established trust agreement | Parties agree on responsibilities prior to the transaction |

For IdPs operated by or on behalf of U.S. federal agencies, signing keys used at FAL2 and above must be protected by mechanisms validated at FIPS 140 Level 1 or higher. [NIST — Federation Assurance Level](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

This table is a starting point for learning and design review. Any claim of FAL2 compliance must consider all applicable requirements of the standard, protocol, deployment model, and trust agreement.

### 2.1. A Valid Signature Is Not Enough to Accept a Login Result

Suppose the HR portal and training portal both trust the enterprise IdP. A validly signed result issued for the training portal could still reach the HR portal's callback due to integration bugs or attack behavior.

The HR portal must answer several independent questions:

1. Who issued the message?
2. Was the message altered?
3. Is the message intended exclusively for this portal?
4. Which pending login request does it belong to?
5. Is that request bound to the right browser?
6. Has the result already been used to create a session previously?

Checking only the signature solves just one part of that chain of questions.

### 2.2. Audience Restriction Does Not Replace Authorization

In this lesson's OIDC example, the RP has `client_id` set to `hr-portal`. The integration profile is designed to accept only the single audience `hr-portal`.

If receiving `aud = "training-portal"`, the RP must reject. If receiving a list containing both `hr-portal` and `training-portal`, this FAL2 design must also reject, even if generic OIDC libraries may support multiple audiences.

Once audience is valid, the application still has no conclusion that Lan is an administrator. Audience describes the message recipient; profile access permissions are a separate decision.

### 2.3. Federation Identifiers and Emails Have Different Roles

Internal data can be modeled as follows:

| Field | Illustrative Value | Usage |
| --- | --- | --- |
| `issuer` | `https://id.example.test` | Distinguishes identity source |
| `subject` | `p_7f3b28a0` | Opaque identifier within the source's namespace |
| `internal_user_id` | `user-1042` | Links to application account |
| `email` | `lan@example.test` | Contact or display when permitted |
| `employment_status` | `active` | Policy input with defined provenance and freshness |

The design's mapping key is the pair `(issuer, subject)`. Emails can change upon name changes, domain changes, or reassignment to someone else, so auto-linking accounts by email should be avoided in this example.

An opaque subject also does not automatically make all activity anonymous. The system can still correlate the subject to an internal account; therefore mapping data and logs must be protected.

## 3. Understanding the Change Regarding Encryption Correctly

In NIST SP 800-63C under the 800-63-3 suite, FAL2 descriptions required assertions to be signed and encrypted to the RP. This is the origin of the familiar interpretation "FAL2 means encrypted assertions." [NIST SP 800-63C — previous version](https://pages.nist.gov/800-63-3/sp800-63c.html).

Version 800-63C-4 changed how tiers are defined: encryption is no longer a tier-defining condition of FAL; content protection requirements depend on whether personal information traverses untrusted parties and other applicable conditions. Assertion injection protection became mandatory at FAL2. [NIST — Change Log](https://pages.nist.gov/800-63-4/sp800-63c/changelog/).

Protection purposes can be separated to analyze design:

| Mechanism | Question the Mechanism Helps Answer |
| --- | --- |
| Signature | Who issued it and was the content altered? |
| Content encryption | Which parties can read the assertion? |
| Authenticated TLS channel | Is the exchange over this connection protected? |
| Transaction binding | Does the result belong to the exact pending login attempt? |
| Single-use mechanism | Can the result be accepted a second time? |

For example, encrypting an ID Token for the HR portal does not make the portal recognize which login tab the token belongs to. Conversely, a valid nonce does not hide the contents of a token written into logs.

Thus, when an integration team says "encryption is enabled so we meet FAL2," ask them to point out both the standard version and the transaction protection mechanisms. When they say "the new version does not mandate encryption per FAL tier so we can send all attributes in plaintext through the browser," the data path must also be re-evaluated.

## 4. Illustrative OIDC Flow

The example below selects a web application with a backend, OIDC Authorization Code Flow, and PKCE with `S256`. This is a design option to explain control points; flow names or a few config options do not certify FAL2 on their own.

### 4.1. Processing Sequence

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as HR Portal
    participant IDP as Enterprise IdP

    U->>B: Open portal and choose sign in
    B->>RP: Initiate sign in
    RP->>RP: Store transaction bound to browser
    RP-->>B: Redirect to authorization endpoint
    B->>IDP: code challenge, state, nonce
    IDP->>U: Authenticate per policy
    U->>IDP: Complete authentication
    IDP-->>B: Redirect back to callback with code and state
    B->>RP: Callback
    RP->>RP: Validate and atomically claim transaction once
    RP->>IDP: Exchange code with verifier and client auth
    IDP-->>RP: ID Token and token response
    RP->>RP: Validate assertion and account policy
    RP-->>B: Create new application session
```

OIDC specifies retrieving tokens via the token endpoint and ID Token checks, including issuer, audience, timestamps, and nonce when sent in the request. [OpenID Connect Core — Authorization Code Flow](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth).

The example design uses three distinct values simultaneously:

| Value | Where Stored in Example | Purpose |
| --- | --- | --- |
| `state` | Unpredictable value in RP-side transaction | Links callback to login initiation |
| `nonce` | In RP transaction and request sent to IdP | Matches authentication result inside ID Token |
| `code_verifier` | Only at RP backend | Proves code exchange request belongs to the corresponding initiation |

PKCE derives `code_challenge` from the verifier; with `S256`, the challenge is computed via SHA-256 and base64url-encoded without padding. The IdP verifies the verifier before returning tokens. [RFC 7636 — Protocol](https://www.rfc-editor.org/rfc/rfc7636.html#section-4).

RFC 9700 requires public clients to use PKCE and recommends PKCE for confidential clients. Anti-injection values must be unique per transaction and securely bound to the client and user agent. RPs supporting multiple issuers also need mix-up defenses; redirect URIs must be validated per strict protocol rules. [RFC 9700 — Protecting Redirect-Based Flows](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

### 4.2. Temporary State of a Login Attempt

Example logical record, not data to put into URLs or logs:

```text
login_transaction:
  state_digest: digest-of-random-state
  browser_binding: temporary-session-reference
  expected_issuer: https://id.example.test
  client_id: hr-portal
  redirect_uri: https://hr.example.test/oidc/callback
  expected_nonce: separate-random-nonce
  pkce_verifier: temporary-transaction-secret
  expires_at: expiration-timestamp
  status: PENDING
```

`browser_binding` must be verified via a browser context managed by the RP. Finding a database record with a matching state is insufficient if the RP does not verify that record belongs to the browser sending the callback.

If multiple login tabs are permitted, each transaction needs its own record. Storing a single nonce in the session and repeatedly overwriting it can cause the earlier tab to fail or cause result-mixing bugs.

Transaction timeouts, clock skew, and retention times of anti-replay data must be deliberately designed configurations. Those values should not be derived from the number "2" in the name FAL2.

### 4.3. Callback Verification Pseudocode

The following illustrates sequence and responsibility boundaries. Functions are conceptual; real applications require maintained protocol libraries and suitable storage mechanisms.

```text
handle_callback(request):
    require_single_values_for_security_parameters(request)

    tx = transaction_store.find_by_state_digest(
        digest(request.state)
    )

    require(tx exists)
    require(tx.status == PENDING)
    require(now < tx.expires_at)
    require(browser_binding_matches(request, tx))
    require(expected_callback_route_matches(request, tx))

    # Error responses must also belong to a valid transaction.
    if request.contains_oidc_error:
        transaction_store.finish_once(tx, FAILED)
        reject_login()

    require(request.code exists)

    # Atomic operation: only one callback claims the transaction.
    require(transaction_store.claim_once(tx) == SUCCESS)

    try:
        tokens = oidc_client.exchange_code(
            issuer = tx.expected_issuer,
            redirect_uri = tx.redirect_uri,
            code = request.code,
            code_verifier = tx.pkce_verifier,
            client_authentication = configured_method
        )

        claims = oidc_client.validate_signed_id_token(
            token = tokens.id_token,
            expected_issuer = tx.expected_issuer,
            allowed_algorithms = configured_allowlist,
            trusted_keys = keys_for_expected_issuer,
            expected_audience = tx.client_id,
            expected_nonce = tx.expected_nonce,
            validate_time_claims = true
        )

        require(unique_audiences(claims.aud) == {tx.client_id})
        require_authorized_party_if_applicable(claims, tx.client_id)
        require_accepted_authentication_context(claims, local_policy)

        account = account_store.find(claims.iss, claims.sub)
        require(account exists and account.status == ACTIVE)

        # Single-use completion before issuing session to browser.
        require(transaction_store.complete_once(tx) == SUCCESS)

        session = session_service.create_fresh_session(account)
        audit_login_success(tx, account, session)
        issue_protected_session_cookie(session)

    catch validation_or_processing_error:
        transaction_store.finish_as_failed_if_possible(tx)
        audit_login_failure_without_credentials(tx)
        reject_login_and_require_new_transaction()
```

Certain choices in the pseudocode are policy decisions of the example:

- A transaction failing after being claimed does not revert to a usable state. The user starts a new login attempt.
- Multiple RP instances share a state store supporting atomic updates. Two callbacks hitting two instances must not concurrently create two sessions.
- The account must exist and be active before creating a session. If a product uses just-in-time provisioning, the provisioning step requires separate approval and mapping rules.
- Do not accept an arbitrary ID Token from a browser request in place of the ID Token just received from the token endpoint in the chosen flow.

If using a separate replay store keyed by assertion identifier, the deduplication key must be retained across the entire window in which the assertion could still be accepted. A TTL shorter than that window could allow the same result to be accepted again.

### 4.4. Example Payload for Reading Comprehension

```json
{
  "iss": "https://id.example.test",
  "sub": "p_7f3b28a0",
  "aud": "hr-portal",
  "iat": 1900000000,
  "exp": 1900000300,
  "nonce": "value-matching-pending-transaction",
  "auth_time": 1899999980,
  "acr": "urn:example:authn:employee-mfa"
}
```

This is merely an illustrative payload with hypothetical timestamps. It lacks the signature layer and is not a usable token.

`acr` in the example is an organization-defined value. Both sides must agree on what it denotes and the RP must check it per policy. Having a string containing "mfa" does not by itself prove AAL2 compliance; adding `"fal": 2` to JSON also does not make a transaction satisfy FAL2.

ID Token validation rules must be performed by libraries and integration profiles, not stopping at base64-decoding and reading the payload. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

## 5. Why Does Injection Protection Differ from Replay Protection?

NIST describes assertion injection as forcing an RP to accept an assertion or assertion reference to establish a wrong identity context. Countermeasures may include back-channel presentation, nonces, RP authentication, and continuous transaction state tracking. [NIST — Protection From Assertion Injection Attacks](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#protection-from-assertion-injection-attacks).

### 5.1. Two Different Scenarios

**Injection scenario:** Lan has never used token T. An attacker extracts T from another transaction and tricks Lan's browser into submitting it to the callback. The token has not been replayed yet, yet it still does not belong to Lan's login attempt.

**Replay scenario:** a valid callback created a session. Due to page refresh, proxy retry, or attack behavior, the same result arrives again. The RP must reject reuse to create a new login session.

A mechanism storing only "seen tokens" can block the second scenario while still accepting the first arrival of an injected token. A mechanism checking only "valid state" while letting state be reused multiple times also fails to fully handle the second scenario.

### 5.2. Suggested Design Tests for the Example

These are integration test cases suggested for the illustrative application, not test results of a running system.

| Scenario | Expected Outcome |
| --- | --- |
| Callback with no pending transaction | Reject, do not create session |
| State from transaction A sent via browser B | Reject due to browser binding mismatch |
| Code from transaction A paired with state from transaction B | Do not complete login |
| Nonce in ID Token differs from stored nonce | Reject |
| Token for a different RP | Reject |
| Token with two audiences even though one matches | Reject in the example's FAL2 profile |
| Identical callback arrives concurrently at two instances | At most one processed successfully |
| Valid signature but expired token | Reject |
| Token from an issuer outside trusted configuration | Reject |
| Internal account disabled | Do not create session even with valid assertion |

The concurrency test example helps catch a bug rarely seen in manual testing: two requests both read PENDING status, both validate successfully, and both write COMPLETED. Reading and transitioning state must be combined into an atomic operation.

## 6. Trust Agreements and Operations

In the illustrative HR portal, the IAM team and application team should maintain a concrete integration profile answering:

- Which issuers are trusted and who has authority to approve adding issuers?
- Which RPs are registered, and which redirect URIs are permitted?
- How are metadata sources and verification keys authenticated?
- Which authentication contexts are accepted for each operation group?
- Which attributes are issued, for what purpose, and how long are they retained?
- When keys are compromised, the IdP goes down, or an employee leaves, who handles it?
- What audit trail links IdP events to RP transactions without logging credentials?

Key rotation workflow example: the IdP team publishes new keys via an already trusted source; the RP updates per cache policy and agreed transition windows. Upon encountering an unknown `kid`, the RP must not arbitrarily fetch keys from a token-supplied URL and trust them.

Incident handling example: if a signing key is compromised, key rotation must accompany evaluating sessions created from affected assertions. Blocking new logins does not automatically invalidate all older application sessions.

These questions turn the claim "IdP supports SSO" into verifiable operational responsibilities. Details of approval, durations, and assignments are organizational choices, not inferred from product names.

## 7. How Does FAL2 Relate to Sessions and Access Permissions?

### 7.1. Creating a Session at the RP Is a Responsibility Handoff

After verifying the federation result, the RP creates its own session. In the HR portal design, that session should have a fresh identifier, appropriately protected cookies, and policy-driven expiration mechanisms.

ID Token lifetime and session lifetime must be treated as two different values. If an assertion is only valid for a few minutes yet the portal creates an eight-hour session, token expiration does not log out that eight-hour session.

Therefore, the development team must determine when reauthentication is required, when fresh account status checks are needed, and when sessions must be revoked.

### 7.2. RBAC, ABAC, and the Principle of Least Privilege

Suppose Lan has an employee role. The portal can apply:

```text
Allow viewing profile when:
    account is active
    AND profile belongs to Lan
    AND session is valid

Allow manager to edit subordinate profiles when:
    holds HR_MANAGER role
    AND belongs to assigned unit
    AND action is within granted scope
    AND satisfies additional auth conditions if policy requires
```

The federation result supplies the identity input for this decision. The application must enforce permissions per operation, avoiding assuming anyone logged in via SSO holds broad permissions.

If the IdP sends groups or roles, the RP must know which permissions that source has authority to grant. One should not automatically treat every `admin` string from every issuer as application admin permissions.

### 7.3. Provisioning, Revocation, and Privileges

An example complete lifecycle:

1. HR hires staff and provisions an account per organizational processes.
2. RP maps the federated identity to the right person's internal account.
3. Permissions are granted per job duty and reviewed when transferring departments.
4. Account is disabled upon termination; related sessions and tokens are handled per policy.
5. Logs record permission change events and rejected login attempts.

In step 4, disabling at the IdP blocks new logins, yet the RP still needs mechanisms to handle existing sessions. This is why good federation design must sit inside the broader IAM lifecycle.

For privileged accounts, additional authentication, approvals, or higher assurance mechanisms may be required per risk assessment. Having used FAL2 does not automatically satisfy all privileged access management requirements.

### 7.4. Limits Regarding Workload Identities

The example in this lesson is user identity federation. One service calling another via OAuth client credentials does not share the same browser and user context.

Do not assign FAL2 to every machine-to-machine flow simply because they also use JWT, OAuth, or the same IdP. Workload identities require separate analysis of subjects, credentials, audiences, permissions, lifetimes, and key rotation.

## 8. Logs and Evidence to Retain

To investigate failures while limiting data exposure, events can be structured as:

```text
event: federation_login_rejected
transaction_id: login-82c1
rp_id: hr-portal
expected_issuer_id: corporate-idp
reason: NONCE_MISMATCH
occurred_at: event-timestamp
```

Do not put ID Tokens, access tokens, refresh tokens, authorization codes, PKCE verifiers, or session cookies into this event. Internal account references should only be added once verified trustworthy and genuinely needed for audit purposes.

In the example, useful evidence includes approved issuer and audience configurations, descriptions of atomic anti-reuse updates, rejection test results, and compromised-key handling procedures.

A dashboard showing only "SSO succeeded" rarely helps identify why a strange callback was accepted. Clear rejection reason codes and transaction IDs aid root-cause tracing without copying tokens into logs.

## 9. Misconceptions to Correct

| Misconception | What to Re-Check |
| --- | --- |
| Having MFA means achieving FAL2 | MFA belongs to authentication; federation needs its own control set |
| A validly signed JWT is enough | Also issuer, recipient, transaction, timestamps, and single-use |
| HTTPS automatically prevents replay | A valid message can still be re-sent |
| Sending a nonce means protected | RP must store, match, and manage the nonce lifecycle |
| Audience containing your RP is enough in all cases | FAL2 profile requires single-RP restriction |
| Enabling JWE automatically meets current FAL2 | Must specify version and evaluate full transaction protection |
| Successful SSO grants admin permissions | Permissions must be decided by application policy |
| Locking account at IdP vanishes all RP sessions | Requires revocation or session re-evaluation mechanisms at the RP |

## 10. Applying to a Design Decision

For the HR portal, the implementation team can start by describing concrete behavior: employees log in from the portal, may only view profiles within their permission scope, and the outcome of one login cannot be used to create a session in another browser.

From there, the team assigns the IdP responsibility for authenticating and issuing assertions compliant with the integration profile; the RP bears responsibility for binding transactions, verifying results, mapping accounts, and enforcing permissions. Both sides agree on handling key changes, incidents, and account lifecycle changes.

When evaluating FAL2, valuable evidence is verified behavior across the entire transaction alongside applicable requirements. Protocol names, a claim inside a token, or an "enable SSO" toggle describe only one part of the design.
