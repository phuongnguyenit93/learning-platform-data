# Nonce in cryptographic protocols

When authenticating users, signing a message, encrypting data, or sending a proof to an API, a system often needs to answer **"is this message meant for the current transaction, or just a copy of an old message?"** One tool designed to solve that problem is a **nonce**, short for *number used once*: a value used under single-use rules or within a non-repeating domain defined by the protocol.

Nonces appear in many contexts, yet there is **no single way to generate, store, and validate them** across every context. With AES-GCM, the IV/nonce **must never repeat under the same encryption key**. With OpenID Connect (OIDC), `nonce` lets the client bind an **ID token** to a specific login request. With DPoP, `jti`, `iat`, and sometimes a **server-issued nonce** help the resource server or authorization server limit replay of signed proofs. With challenge–response, the verifier issues a fresh value so the key holder proves live participation in the transaction.

Crucial point: **a nonce is not a password, access token, refresh token, or signature**. Sending a random string in every request does not prevent replay on its own if the server fails to verify that value, fails to bind it to the content/time/participants, or permits reuse against protocol rules.

This lesson, **"Nonce in cryptographic protocols"**, belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to clarify trust models and token lifecycles, distinguish JWTs from opaque tokens and access tokens from refresh tokens, cover OAuth 2.0/OIDC, claims, audience, scope, token validation, revocation, and preventing token theft/replay through real nonce usage scenarios.

> **Principle:** **Requirements for a nonce come from the protocol.** Some places only need **uniqueness**, some need **unpredictability**, and some need **freshness plus server-side replay state**. A syntactically valid nonce that is not cryptographically bound to the request and checked in the right place **provides no real protection**.

## 1. What is a nonce, and what is it not?

A nonce is a value chosen to guarantee **freshness or uniqueness within a defined scope**. The word *number* is historical; in practice a nonce may be a random byte sequence, a counter, a Base64url string, or an algorithmically derived value.

Examples:

~~~text
Case A: AES-GCM encryption
  key = K
  nonce = IV_001
  ciphertext_1 = Encrypt(K, IV_001, message_1)
  -> Never encrypt message_2 under K with IV_001 again.

Case B: OIDC login
  browser transaction = TX_42
  nonce = N_42
  authorization request carries N_42
  returned ID token must contain nonce = N_42.

Case C: DPoP
  HTTP request #1 carries proof jti = J_101
  HTTP request #2 must carry fresh proof jti = J_102
  RS verifies signature and replay window; rejects replaying J_101.
~~~

Across these three cases:

- AES-GCM requires **per-key uniqueness**, not secrecy of the nonce.
- OIDC `nonce` must be generated and stored inside the **specific authorization transaction**, rather than merely checking "seen before".
- DPoP `jti` prevents replay **only when the verifier checks it and retains state long enough**, per profile and policy.

### 1.1. Nonces are not secret by default

An AES-GCM nonce is normally transmitted **publicly alongside the ciphertext**. A server challenge is also usually sent publicly to the client. Security relies on **meeting the required uniqueness/unpredictability property** and keeping the **cryptographic key secret**, not hiding every nonce.

However, some protocols require a nonce to be **unpredictable before issuance** so an attacker cannot precompute responses or manipulate transactions. Therefore, never assume "a nonce can be public, so a predictable `timestamp` works everywhere".

### 1.2. A nonce is not an access token

An unexpired Bearer access token is normally used across **many** legitimate HTTP requests; it is not a "number used once". A `nonce` in a DPoP proof or proof `jti` carries different semantics. Never revoke or block an access token after the first API call merely because the JWT has a `jti` claim.

### 1.3. A nonce does not replace authentication or authorization

A perfectly unique nonce without **a signature, HMAC, or AEAD authentication** can be altered alongside the message by an attacker. Likewise, a valid cryptographic proof still requires checking **issuer, audience, scope, expiry, tenant, and resource ownership** before permitting an action.

## 2. Easily confused properties: unique, unpredictable, fresh

| Property | Meaning | When is it needed? | What it does **not** imply |
| --- | --- | --- | --- |
| **Unique** | Never reused within the specified domain | AES-GCM key/nonce, many sequence numbers | Does not guarantee unpredictability |
| **Unpredictable** | Attacker cannot guess future values before disclosure | Challenge–response, OIDC nonce/state per threat model | Does not stop replay after disclosure |
| **Fresh (at verification time)** | Accepted by the verifier for the current transaction/window | Login transactions, DPoP proofs, challenges | Does not protect content without cryptographic binding |
| **Single-use** | Verifier rejects any second presentation per policy | One-time challenges, authorization codes | Does not apply automatically to every nonce/IV |
| **Bound to context** | Included inside MACed/signed message tied to action/recipient | API proofs, OIDC ID tokens, challenge–response | Does not replace permission checks |

### 2.1. A counter can be unique yet predictable

~~~text
K = AES-GCM key for a single sender
nonce[0] = 000000000000000000000001
nonce[1] = 000000000000000000000002
nonce[2] = 000000000000000000000003
~~~

When a protocol permits counter-based nonces, outside predictability **does not necessarily break security**. Still, the counter must **never repeat on process restarts, multi-node key sharing, or counter overflow**. For a login challenge requiring unpredictability, a plain counter is **not suitable**.

### 2.2. Random does not guarantee absolute uniqueness

A randomly generated nonce still has a nonzero collision probability. For \(n\) independent, uniformly distributed random values in a space of \(2^b\) possibilities, collision probability approximates via the *birthday bound* for small \(n\):

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

Do not use this formula to declare an "absolutely safe" number. Consider encryption limits per key, total bytes/blocks processed, and algorithm/protocol constraints. For instance, **AES-GCM with a 96-bit IV** often uses random IVs when per-key encryption counts are bounded; high-volume or multi-node deployments need an explicit nonce strategy and key rotation instead of calling `SecureRandom` indefinitely without tracking.

### 2.3. Freshness is relative to time and state

If a user logs in at 10:00, an ID token carrying a valid nonce from a **09:00 login attempt** must not be accepted for the new transaction. If a DPoP proof has an `iat` inside the allowed window yet its `jti` was already used in that window, the verifier must reject it as a **replay** per policy.

**A fresh-looking nonce is not proof of a fresh transaction** unless client/server stored and matched it against **previously established context**.

## 3. Distinguishing nonces from related cryptographic values

| Value | Primary purpose | Typical requirements | Do not confuse with |
| --- | --- | --- | --- |
| **Nonce/challenge** | Freshness, resisting stale responses | Unpredictable random or unique + TTL/replay state | Access token, password |
| **AES-GCM IV** | Safe encryption under one key | Never reused under the same key | OTP, secret, HMAC key |
| **Password-hash salt** | Defeating precomputed tables, separating hashes | Unique/random per password-hashing scheme; usually public | HTTP anti-replay nonce |
| **ECDSA signing nonce `k`** | Ephemeral scalar during signing | Unique, secret, safely generated or deterministic RFC 6979 | Public AES-GCM IV |
| **OIDC `nonce`** | Binding ID token to authentication request | Random, transaction/session-bound, and compared | OAuth `state`, PKCE |
| **OAuth `state`** | Binding authorization response to request, mitigating CSRF/mix-up per design | Unpredictable, tied to user session, checked for equality | OIDC ID token nonce |
| **PKCE `code_verifier`** | Proving the right client exchanges the code | High-entropy random, kept secret until token exchange | Public nonce |
| **JWT `jti`** | Token identifier | Unique per profile, used for lookup/revocation | Automatic one-use |
| **DPoP proof `jti`** | Identifying a proof to prevent replay | Unique + replay tracking within window | JWT access-token `jti` |
| **DPoP server nonce** | Server-enforced proof freshness/context | Issued by AS/RS and verified per policy | Client-generated proof `jti` |
| **Authorization code** | Transactional credential exchanged for tokens | Single-use, short-lived, client/redirect/PKCE bound | Generic random nonce |
| **Device code** | Polling credential for Device Authorization Grant | High entropy, TTL, client binding, consumed on exchange | OIDC nonce/IV |

**Sharing the name "nonce" does not mean sharing validation rules.** An AES-GCM IV byte value can be reused after rotating to a fresh key under the algorithm's rules, whereas an old OIDC transaction nonce must never be reused for a new login simply because the issuer rotated signing keys.

## 4. Threat model: what attacks do nonces help prevent?

### 4.1. Replay attacks

An attacker records a valid message:

~~~text
Message M:
  action=transfer
  amount=500000
  signature=valid
~~~

If the verifier accepts identical `M` repeatedly without transaction identifiers, idempotency, or replay state, the attacker can resend it to execute **multiple transfers**. Including a fresh nonce/challenge inside the **signed payload** plus server-side *seen/consumed* state helps reject stale messages.

**Important:** HTTP idempotency keys, transaction IDs, and nonces can coexist without being identical. A payment system still needs **business-level idempotency**, authorization/state checks, and auditing—never treat a random string alone as enough to prevent duplicate transfers.

### 4.2. Precomputation / predictable challenges

If a verifier always sends `nonce=1234` or `nonce=currentMinute`, an attacker can precompute responses in certain protocols and gain impersonation opportunities. For challenge–response, use a **CSPRNG** and TTL bound to the session/action, ensuring the nonce is consumed strictly per contract.

### 4.3. Chosen-context / relay attacks

An attacker does not even need to *replay an old message*: they can **forward the current challenge** to a victim, collect a valid response, and submit it elsewhere. Defending against relay requires **binding target origin, audience, resource, action, HTTP method/URL, and session** inside the signed/MACed payload while securing the transport channel. A standalone nonce **does not stop real-time relay/MITM**.

### 4.4. Cryptographic nonce reuse

In algorithms like AES-GCM, reusing a key/nonce pair does more than weaken freshness—it can **break confidentiality and authenticity completely**. That is a failure of the **encryption primitive itself**, unlike sending a Bearer access token twice.

## 5. General architecture: a nonce must travel from creation to verification

A sound nonce design defines the **nonce issuer**, **protected target**, **verifier**, and **lifecycle**.

~~~mermaid
sequenceDiagram
    autonumber
    participant V as Verifier / Server
    participant P as Prover / Client
    participant S as State store
    V->>S: Create transaction + nonce + expiry + context
    V-->>P: Challenge nonce
    P->>P: Produce MAC/signature over nonce + context
    P->>V: Proof + transaction reference
    V->>V: Verify key, signature, context, freshness
    V->>S: Atomic check-and-consume nonce / proof ID
    S-->>V: Accepted once or already used/expired
    V-->>P: Allow next step or reject
~~~

The steps vary by protocol: AES-GCM has no verifier issuing a challenge as shown here—instead the sender generates an IV and the decryptor checks the authentication tag. **This diagram depicts challenge–response**, not a universal template for all nonce modes.

### 5.1. Four specifications to nail down

| Dimension | Questions to lock down |
| --- | --- |
| **Scope/namespace** | Must the value be unique **per key**, per issuer, per user session, or system-wide? |
| **Creator** | Generated by client, generated by server, or deterministically derived from sequence/key? |
| **Verifier** | Who holds expected nonces, replay caches, trusted keys, and expiration policies? |
| **Lifecycle** | When is it created, revealed, used, consumed, expired, and cleaned up? |

### 5.2. What if there is no nonce store?

A protocol can guarantee uniqueness via sender-side counters or deterministic state, **without requiring a distributed "seen nonce" store** for every message. Conversely, if a protocol requires **rejecting proof replays**, the verifier must track prior use over the relevant window: stateful set, monotonic sequence window, server-issued transaction state, or an equivalent design.

**Never add Redis to every nonce solely because of the word "used once", and never omit replay state in DPoP merely because the proof is signed.**

## 6. Nonce/IV in AES-GCM: a catastrophic failure mode

**AES-GCM** is an authenticated encryption (AEAD) mode. On encryption:

~~~text
Inputs:
  K   = AES encryption key
  IV  = nonce / initialization vector
  P   = plaintext
  AAD = additional authenticated data

Outputs:
  C   = ciphertext
  TAG = authentication tag

(C, TAG) = AES_GCM_Encrypt(K, IV, P, AAD)
~~~

On decryption, the recipient supplies the matching key, IV, and AAD and **verifies the authentication tag**. The IV **is not secret** and is commonly stored next to the ciphertext.

### 6.1. Uniqueness of the `(key, nonce)` pair

~~~text
Safe under nonce design:
  Encrypt(K1, IV001, plaintext_A)
  Encrypt(K1, IV002, plaintext_B)

Forbidden:
  Encrypt(K1, IV001, plaintext_A)
  Encrypt(K1, IV001, plaintext_B)  <-- key/nonce reuse
~~~

Reusing an AES-GCM nonce with the same key can expose relationships between plaintexts and let attackers **forge authentication tags** under certain conditions. Never downplay it as "just slightly higher guessability." **Nonce reuse is a high-severity cryptographic design failure.**

### 6.2. Random 96-bit IVs vs. deterministic IVs

Two common strategies:

1. **Random 96-bit IV** via CSPRNG: straightforward at moderate scale; must track **per-key encryption quotas** and collision risk, including when multiple nodes share a key.
2. **Deterministic 96-bit IV** combining a fixed sender/instance identifier and a properly partitioned counter: enforces structural uniqueness, yet must handle restarts, failovers, overflows, and counter-range allocation safely.

**Never use bare `System.currentTimeMillis()`, `Random`, PIDs, or counters that reset to 0 on restart under the same key.** Define domains and quotas explicitly; follow NIST SP 800-38D and applicable profiles rather than assuming any 12-byte IV is automatically safe.

### 6.3. Multi-instance collisions are easy to overlook

~~~text
Node A holds K, counter=001 -> IV001
Node B holds K, counter=001 -> IV001

Outcome:
  same (K, IV001) used by two nodes.
~~~

Mitigations include **distinct keys per node/epoch**, authoritative non-overlapping counter-range leasing, or a CSPRNG/nonce policy matched to total volume. If counters are persisted, **commit before releasing ciphertext** or prevent counter reuse after crash/rollback.

### 6.4. AAD, nonces, and business metadata

AES-GCM supports **AAD** (unencrypted yet integrity-protected). For example:

~~~text
AAD = protocol_version || issuer_id || tenant_context
~~~

The decryptor must pass the **exact AAD**; if an attacker alters the AAD or ciphertext, tag verification fails. Still, AAD values must come from **trusted sources**. Never place an unverified HTTP header `tenant_id` into AAD and infer the user is authorized for that tenant.

### 6.5. Key rotation does not undo past nonce reuse

Rotating to a new key prevents future encryptions from sharing that key/nonce pair, yet **does not restore confidentiality to past ciphertexts** encrypted under the reused pair. If production evidence shows nonce reuse, treat it as a **crypto incident**, assess data and key exposure, revoke/rotate keys, and plan re-encryption.

## 7. ECDSA signatures and ephemeral signing nonce `k`

Another meaning of *nonce* arises in **ECDSA signing**: the random/ephemeral scalar `k` used **internally when generating a signature**. Unlike an AES-GCM IV that may travel in plaintext, **ECDSA `k` must stay protected**.

### 7.1. Why must `k` never be reused?

ECDSA (simplified illustration, never use as signing code):

\[
s = k^{-1}(H(m)+r d)\pmod n
\]

Here \(d\) is the private signing key, \(k\) is the per-signature secret, \(H(m)\) is the message digest, and \(r,s\) are signature components. If `k` is reused across two distinct messages or leaked, an attacker can in many cases **recover the private signing key**.

**That is why you must never construct an ECDSA nonce from timestamps or `Random`.** Always rely on vetted signing libraries and secure key management.

### 7.2. Deterministic ECDSA per RFC 6979

RFC 6979 defines deterministic derivation of `k` from the private key and message hash, avoiding weak runtime entropy sources during signing. **Deterministic does not mean `k` repeats across two distinct messages**; the algorithm prevents dangerous reuse while keeping `k` infeasible to derive without the private key.

### 7.3. Nonces in other signature algorithms differ

RSA-PSS uses a **salt** defined by its signature scheme, not an AES-GCM IV. EdDSA derives ephemeral values per its own specification; never apply ECDSA `k` rules to invent an ad-hoc "EdDSA nonce".

**Rule:** pick a **vetted crypto library**, standardized algorithm, and profile; never build custom signature primitives merely from knowing the nonce equation.

## 8. Challenge–response: tying a nonce to proof of key possession

Suppose a server asks a client to prove possession of a **private signing key** without sending the key over the network.

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Server / verifier
    participant C as Client holding private key
    S->>S: Generate random challenge N + expiry
    S-->>C: N, transaction ID, audience, action
    C->>C: Sign(domain || N || audience || action)
    C->>S: Transaction ID + signature
    S->>S: Verify public key, context, TTL
    S->>S: Atomically consume challenge
    S-->>C: Accept or reject
~~~

### 8.1. The signature must cover context

Wrong:

~~~text
signature = Sign(privateKey, nonce_only)
~~~

If a proof can work across multiple endpoints and the verifier ignores purpose, signing only a bare challenge allows **relay** or cross-protocol misuse.

Sounder by design:

~~~text
signed_payload = canonicalEncode(
  protocol_id,
  protocol_version,
  nonce,
  transaction_id,
  issuer_or_verifier_id,
  target_audience,
  operation,
  expiration
)
signature = Sign(privateKey, signed_payload)
~~~

**Do not invent custom signing-string formats for production**: canonicalization, domain separation, cross-protocol reuse, and downgrade attacks are subtle. Prefer standardized profiles (such as WebAuthn, DPoP, or mTLS) where applicable.

### 8.2. One-time consumption must be atomic

Checking "nonce exists", processing the request, and deleting afterward **is unsafe** if two concurrent requests pass the lookup before deletion:

~~~text
Request A: lookup N -> unused
Request B: lookup N -> unused
Request A: allow
Request B: allow    <-- replay race
~~~

The server needs an **atomic check-and-consume** operation or transactional state transition. In distributed deployments, a per-node `ConcurrentHashMap` protects **only inside one JVM process**, not across multiple nodes.

### 8.3. Nonces do not prevent real-time relay

If an attacker can induce a victim to sign a live challenge **in real time** and immediately forward the signature to the server, a unique nonce still validates once. Mitigation requires **user presence/verification, origin binding, audience/action binding**, and anti-phishing/anti-relay protocol protections.

## 9. Nonces in OAuth 2.0 and OpenID Connect: never conflate the parameters

An Authorization Code + PKCE login request may include:

~~~http
GET /authorize?response_type=code
  &client_id=reports-web
  &redirect_uri=https%3A%2F%2Freports.example.com%2Fcallback
  &scope=openid%20profile
  &state=<random-state>
  &nonce=<random-oidc-nonce>
  &code_challenge=<s256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

Line breaks above are **for readability only**; on the wire it must be properly encoded as a valid single URL. Each value has a distinct responsibility:

| Parameter | Who creates it? | Where is it verified? | Primary guarantee |
| --- | --- | --- | --- |
| **`state`** | OAuth/OIDC client | Client checks on authorization response, tied to browser session | Response correlation / CSRF defense; aids mix-up defense when paired with issuer checks |
| **`nonce`** | OIDC client | Client checks `nonce` claim inside the **verified ID token** | Binds ID token to the specific authentication request |
| **`code_challenge`** | Client derived from verifier | AS compares against `code_verifier` at code exchange | Defends against authorization-code interception/substitution per PKCE |
| **`code_verifier`** | Client, high entropy | AS checks at the token endpoint | Proof the legitimate client is exchanging the code |
| **Authorization code** | AS | AS consumes during token exchange | Single-use short-lived credential |

### 9.1. `state` does not replace `nonce`

OAuth `state` lets the client tie a callback to the request it initiated. OIDC `nonce` travels in the authentication request and **reappears inside the ID token**, letting the client confirm the ID token belongs to that specific login transaction. Validating `state` does not prove `nonce` was verified when present; conversely, validating only ID token `nonce` does not replace CSRF/session binding on the authorization callback.

### 9.2. PKCE is not a generic replay nonce

`code_verifier` has high entropy and `code_challenge=S256(code_verifier)`, yet PKCE **binds an authorization code to the client that started the flow**. Never rename the verifier to `nonce` and assume arbitrary JWT proofs or tokens gain replay protection.

### 9.3. JWT access tokens do not necessarily carry a `nonce` claim

In OIDC, `nonce` belongs to the **ID token**, not as a mandatory default claim on OAuth JWT access tokens. An API receiving access tokens should validate `iss`, `aud`, `exp`, scopes, and token type per profile; **never arbitrarily require an OIDC `nonce` on access tokens**.

## 10. OIDC `nonce`: binding an ID token to a login request

**OpenID Connect Core 1.0** defines the `nonce` parameter in the Authentication Request. When a client sends `nonce=N`, the OpenID Provider (OP) includes that value in the ID token's `nonce` claim per profile, and **the client must verify it matches the value stored for that transaction**.

Simplified flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as OIDC Client / BFF
    participant OP as OpenID Provider
    B->>C: Start login
    C->>C: Generate state S, nonce N, PKCE verifier V
    C->>C: Store S → (N, V, session, issuer, expiry)
    C-->>B: Redirect to OP with state=S, nonce=N, challenge(V)
    B->>OP: Authorization request
    OP->>B: Login and consent per policy
    OP-->>B: Redirect callback with code + state S
    B->>C: Callback
    C->>C: Verify S matches session/transaction and issuer
    C->>OP: Exchange code + PKCE verifier V
    OP-->>C: Signed ID token with nonce=N (+ access token)
    C->>C: Verify ID token signature, iss, aud, exp, nonce=N
    C-->>B: Establish local session per policy
~~~

### 10.1. Why have `nonce` when `state` already exists?

`state` binds the **authorization response/callback** to the client transaction. `nonce` binds a **specific ID token** to its authentication request. Together they mitigate variants of replay, token injection, and mix-up **when checked at the right place and trust boundary**.

Suppose an attacker tries to inject an older ID token for user A into user B's fresh login transaction. If the client checks only signature and `exp` while skipping `nonce`, the old ID token might still verify cryptographically. Sending a fresh `nonce` and matching it against the ID token rejects tokens with a mismatched `nonce`.

**Never claim `nonce` alone stops all login CSRF or mix-up attacks.** Clients still need `state`, issuer/authorization-response binding, PKCE, exact redirect URI registration, and full ID token validation per OIDC profile.

### 10.2. Flow-dependent requirements

In the **OIDC Authorization Code Flow**, sending `nonce` may be optional per OIDC Core rules, but once sent the client **must verify the matching value in the ID token**. For **Implicit/Hybrid Flows**, OIDC Core imposes stricter mandatory `nonce` rules. New designs should prefer **Authorization Code + PKCE** rather than picking Implicit just to require `nonce`.

### 10.3. Storing expected nonce at the client/BFF

Illustrative transaction record:

~~~text
oidc_transaction:
  transaction_id: random reference
  state_hash: HMAC/hash per scheme and policy
  expected_nonce: N
  expected_issuer: https://auth.example.com
  client_id: reports-web
  redirect_uri: https://reports.example.com/callback
  browser_session_binding: session-xyz
  pkce_verifier: V  [kept secret until token exchange]
  created_at / expires_at
  consumed_at
~~~

This is a **custom conceptual model**, not a mandated standard schema. The point is ensuring the callback cannot pull expected nonce from an application-wide "latest nonce" global variable, cannot read another browser's transaction, and never puts `code_verifier` in URLs or logs.

### 10.4. Verifying ID token `nonce` in the right order

Safe sequence:

1. Receive callback at the registered endpoint/redirect; verify `state` and issuer per flow.
2. Exchange the authorization code with the proper PKCE verifier and client authentication (if confidential).
3. Validate the ID token's **signature/key/issuer/audience/expiry and OIDC claims** using the OP's trust config.
4. Load expected nonce from the **previously created transaction**.
5. Compare the ID token's `nonce` claim **exactly** against the expected value; if missing or mismatched when sent, reject.
6. Mark the transaction consumed/closed per policy so it cannot establish another login.

**Never treat a matching `nonce` with an invalid signature as acceptable.** An attacker can construct arbitrary JSON containing any observed `nonce`; only an ID token verified for integrity and trusted OP origin matters.

### 10.5. Two login tabs in parallel

~~~text
Tab A: state=S_A, nonce=N_A, verifier=V_A
Tab B: state=S_B, nonce=N_B, verifier=V_B

Callback A -> lookup transaction S_A -> expect N_A.
Callback B -> lookup transaction S_B -> expect N_B.
~~~

If a client stores a single `expectedNonce` field in the session and Tab B overwrites it, Tab A either breaks or gets **cross-wired context**. Use a transaction store keyed by `state` and bound to the browser session with TTL and pending/consumed status—never drop nonce validation to "fix multi-tab errors".

### 10.6. Nonce must never act as a bearer session ID

An OIDC nonce correlates a request with an ID token; it is **not a session cookie usable to call APIs**. Never send `nonce` to a Resource Server as `Authorization: Bearer`, and never substitute it for an `id_token` or access token.

## 11. OAuth `state`, PKCE, and authorization code: three mechanisms distinct from OIDC nonce

A modern login client often uses **`state`**, **PKCE**, and OIDC **`nonce`** simultaneously. Keep each role clear:

~~~text
STATE:
  Client creates S and binds S to the browser transaction.
  AS returns S in the authorization response.
  Client verifies S before processing callback.

PKCE:
  Client creates secret verifier V.
  AS receives challenge = BASE64URL(SHA256(ASCII(V))).
  At code exchange, client sends V; AS matches it against challenge.

OIDC NONCE:
  Client creates N and sends it in the Authentication Request.
  OP embeds N in the ID token.
  Client verifies ID token and compares N against transaction.

AUTHORIZATION CODE:
  AS creates short-lived code C bound to client/redirect/PKCE.
  Code is consumed once at the token endpoint.
~~~

### 11.1. Never reuse one value across all parameters

An implementation might think "we already generated random nonce `N`, so let's send `N` as `state` and `code_verifier` too". That introduces unnecessary **secret reuse and context confusion**. Generate each independently according to its requirements, store for the right duration, and bind separately. `code_verifier` remains **confidential** until token exchange, whereas `state` and OIDC `nonce` traverse the front channel.

### 11.2. `state` defeats CSRF via transaction binding

An unpredictable `state` is pointless if the client does:

~~~text
if state.length >= 10:
    acceptCallback()
~~~

The client must compare the callback's `state` against the exact protected value created for that request, bound to browser session and (where required) issuer, enforce TTL, and prevent unintended reuse. `state` is not merely "any string of length 10".

### 11.3. PKCE does not replace issuer/audience validation

Successfully exchanging an authorization code with the right verifier does not prove the resulting access token targets Orders API or that the ID token has the right issuer/audience. Validate each token against its own profile—never let PKCE skip those checks.

### 11.4. A single-use code does not make access tokens single-use

An OAuth authorization code is a **single-use credential**, whereas the Bearer access token returned from exchanging it normally serves **multiple API requests** over its lifetime. Never impose one-time check-and-consume on JWT access tokens merely because the code exchange used PKCE/nonce.

## 12. DPoP: proof `jti`, server nonces, and anti-replay

**DPoP (RFC 9449)** (*Demonstrating Proof of Possession*) lets an OAuth 2.0 client sign a **DPoP proof JWT** with the private key matching the public key declared in the proof. The AS/RS verifies the proof and **binds the access token** to that key when using sender-constrained tokens.

DPoP typically appears in two places:

1. **Authorization Server / token endpoint**: the client sends a proof when requesting a key-bound access token.
2. **Resource Server / API endpoint**: the client sends the access token plus a fresh proof bound to HTTP method/URI and token hash where applicable.

### 12.1. Fields in a DPoP proof

Illustrative protected header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x>",
    "y": "<public-y>"
  }
}
~~~

Illustrative payload for an API call:

~~~json
{
  "jti": "unique-proof-id-9283",
  "htm": "GET",
  "htu": "https://api.example.com/orders",
  "iat": 1800000000,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-issued-nonce-if-required>"
}
~~~

These are placeholders only, not a validly signed proof. **`ath`** binds the proof to the presented access token on resource requests; at the token endpoint when no access token exists yet to hash, proof semantics differ. The **`nonce` claim** appears only when requested or provided by the server/profile.

### 12.2. Role of each component

| Component | Purpose | Stops replay on its own? |
| --- | --- | --- |
| **DPoP proof signature** | Proves proof was signed by private key matching public JWK | No, while a copy remains within the acceptance window |
| **`htm`** | Binds HTTP method | No, for identical methods |
| **`htu`** | Binds target URI normalized per RFC | No, for identical URIs |
| **`iat`** | Limits age via freshness window | No, on immediate replay |
| **`jti`** | Unique proof identifier | Requires **replay tracking** |
| **`ath`** | Binds proof to the access token | Does not replace access-token or key-binding checks |
| **AS/RS-issued `nonce`** | Adds server-enforced freshness per policy | Does not replace `jti`/replay checks |
| **Access token `cnf.jkt`** | Binds access token to the DPoP key thumbprint | Does not replace scope/audience/expiry |

### 12.3. DPoP `jti` must be fresh per proof, not per access token

~~~text
Access token AT1:
  used across 10 legitimate API calls.

DPoP proof for call #1:
  jti = J1

DPoP proof for call #2:
  jti = J2

Replay of call #1:
  jti = J1   <-- verifier catches duplicate inside replay window
~~~

**Never delete/revoke access token AT1 after call #1** simply because proof J1 was single-use. Access tokens and DPoP proofs have **distinct lifecycles**.

### 12.4. DPoP server-provided nonces

An Authorization Server or Resource Server may require clients to include a **server-issued nonce** in proofs. The server delivers the nonce via the `DPoP-Nonce` header and requests a fresh proof per RFC 9449, such as with the profile-defined `use_dpop_nonce` error signal.

Important points:

- **AS nonces and RS nonces belong to separate trust domains**; clients should scope them per origin/endpoint authority rather than storing a single "global nonce".
- A server nonce may be **reused within a bounded validity window** by design; never assume every DPoP server nonce must be consumed once. **Each proof's `jti` must still be unique and replay-checked**.
- Clients must mint a fresh proof incorporating the server's required `nonce`, **never replay the old proof** while tweaking HTTP headers.
- Servers must verify that the nonce was **issued by itself** (or a properly shared verifier authority), check TTL, and validate binding/context if required by policy.
- Signed/MACed server nonces or server-side stores can verify nonces without storing raw plaintext lists; replay resistance and abuse controls still must hold under the security model.

### 12.5. How do nonces help with clock skew?

A DPoP proof carries `iat`, which depends on client clock accuracy. When client clocks drift, servers can issue a server nonce requiring clients to produce a fresh proof anchored to server time/state; however, **server nonces do not authorize disabling all `iat` or replay checks required by the RFC/profile**. Design clear validity windows and client retry limits to prevent infinite retry loops.

### 12.6. DPoP does not eliminate XSS risks completely

If an attacker runs arbitrary JavaScript inside a SPA origin, they can **ask the application/keystore to sign fresh proofs** or perform actions within the user's session even when the private key is non-exportable. DPoP mitigates off-device token-only replay, not XSS, malicious browser extensions, or grant abuse. XSS hardening, short TTLs, minimal scope/audience, authorization, and revocation remain essential.

### 12.7. Logical steps to verify a DPoP proof at a Resource Server

~~~text
1. Accept only on valid endpoints/methods over HTTPS.
2. Parse proof within strict size/format limits.
3. Verify typ=dpop+jwt and allowed JWS alg/key type per policy.
4. Verify signature with the embedded public JWK.
5. Verify htm matches HTTP method and htu matches target URI per RFC.
6. Verify iat falls within acceptance window; check nonce if required by RS.
7. Verify ath matches SHA-256 hash of the presented access token.
8. Verify access token issuer, aud, exp, scope, and token type.
9. Match access token cnf.jkt against the DPoP JWK thumbprint.
10. Perform atomic replay check on jti scoped to proof key/verifier/window.
11. Enforce business authorization: tenant, ownership, limits.
12. Allow action or return appropriate error without logging raw token/proof.
~~~

**This is a logical checklist**, not a replacement for a full RFC 9449 validator. Execution order may be tuned for DoS resistance, yet **never admit a request merely because `jti` has not been seen before**.

## 13. JWT `jti` and nonces: an identifier is not automatic replay protection

A JWT may carry a `jti` (*JWT ID*) claim per RFC 7519:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "orders-api",
  "jti": "access-token-unique-id",
  "scope": "orders.read",
  "exp": 1800000900
}
~~~

`jti` supports auditing, denylists, and correlation, yet **merely including `jti` does not make a token single-use**.

### 13.1. Comparing lifecycles

| Credential/proof | Reusable across requests? | Controls |
| --- | --- | --- |
| **Bearer access token** | Usually **yes**, across many calls before expiry | `exp`, `aud`, `scope`, revocation, sender binding if configured |
| **DPoP proof JWT** | **No** replay of identical proof inside replay window | `jti`, `iat`, method/URI, `ath`, server nonce |
| **OIDC ID token** | Validated in its login transaction per profile; never an API bearer | Signature, `iss`, `aud`, `exp`, expected nonce |
| **Authorization code** | **Single-use** at token endpoint | Short TTL, client, redirect, PKCE |
| **Rotated refresh token** | Prior value forbidden after rotation | AS state / rotation family / reuse detection |
| **OAuth Device `device_code`** | Polled **repeatedly while PENDING**, exchanged once | Status, TTL, interval, client binding, atomic consume |

**A blanket rule treating "any credential seen twice = replay attack" breaks legitimate OAuth flows.** Always enforce **the exact semantics of each artifact**.

### 13.2. `jti` denylists track revocation, not proof nonces

If an administrator revokes JWT access token `jti=AT7`, the RS queries an **authoritative denylist/version state** to reject it before `exp`. That is **revocation**. By contrast, an RS maintains a replay set of DPoP proof IDs to keep **the exact same proof from executing twice**, usually over a narrow time window.

Never merge access-token revocation tables and DPoP-proof replay caches without separating namespaces, token types, and issuers.

### 13.3. Refresh token rotation relies on Authorization Server state

A refresh token may be opaque or JWT-formatted depending on the AS. Even with `jti` or nonces, the AS must know **which refresh token is currently valid in a rotation chain**. Reuse of a rotated token triggers **token-family reuse detection**. Simply signing or encrypting a refresh token does not create one-time semantics automatically.

### 13.4. Device authorization must not be treated like a single-use nonce

Under RFC 8628, `device_code` must be an unpredictable high-entropy credential; the device legitimately **polls with the same code repeatedly** while `PENDING` per `interval`/`slow_down`. Only upon approval and successful exchange does the AS issue tokens once. Never apply a DPoP `jti` replay store to block device polling attempts.

## 14. Nonces in TLS: managed by the protocol, not injected by the application

TLS uses multiple random, sequence, and nonce values during handshake and record protection. In **TLS 1.3**, AEAD record nonces are derived by combining per-direction IVs with sequence numbers per specification; applications do not supply per-record IVs themselves.

~~~text
Application:
  HTTPS request carrying Bearer token

TLS implementation:
  handshake: key schedule, random shares/values
  record layer: secret keys + unique per-record nonce
  AEAD encrypt/authenticate record
~~~

### 14.1. Adding an arbitrary `X-Nonce` header does not block replay

If a client sends:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
X-Nonce: random-string
~~~

and the RS **fails to verify `X-Nonce` is signed/MACed, bound to scope, and unconsumed**, an attacker can copy the request verbatim or swap `X-Nonce`. Such headers **do not bind a Bearer token to its sender**.

### 14.2. TLS 1.3 0-RTT and replay

TLS 1.3 **early data (0-RTT)** has weaker anti-replay guarantees: early data can be replayed by an attacker under certain conditions. Application endpoints performing **non-idempotent actions** (fund transfers, order creation, privilege changes) should not permit 0-RTT indiscriminately. Configure server/CDN rules and business idempotency/replay policies rather than assuming "TLS has nonces so HTTP requests cannot replay".

### 14.3. TLS does not protect a token after termination

An access token can leak from logs, error tracking, browser memory, or a compromised backend **after TLS termination**. Internal TLS nonces cannot stop an attacker holding a stolen Bearer token from presenting it over a brand-new TLS connection. Sender constraints, short TTLs, and revocation remain necessary based on your threat model.

## 15. WebAuthn/passkeys: fresh challenges signed with exact origin/RP binding

**WebAuthn** exemplifies server challenges in user authentication. The Relying Party (RP) generates an **unpredictable challenge** and sends it to the client; the authenticator returns a signed assertion binding the challenge alongside RP ID, origin, authenticator data, flags, and sign counter per protocol. The server validates everything against the WebAuthn profile.

### 15.1. Conceptual flow

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User + authenticator
    participant B as Browser
    participant RP as Relying Party / Server
    RP->>RP: Generate challenge C + session + TTL
    RP-->>B: WebAuthn request options with C, RP ID
    B->>U: Request user presence/verification
    U-->>B: Signed authenticator assertion
    B->>RP: clientDataJSON + authenticatorData + signature
    RP->>RP: Verify challenge, type, origin, rpIdHash,
    Note over RP: credential public key, UP/UV, counter/policy
    RP->>RP: Consume challenge/session transaction
    RP-->>B: Establish login per policy
~~~

### 15.2. Challenge alone cannot replace full WebAuthn verification

A WebAuthn assertion with a **matching challenge** yet wrong `origin` or `rpIdHash` must be rejected. Likewise, a bad signature, mismatched credential public key, or unmet user-verification flag must never create a session. Random challenges never replace **origin/RP binding**.

### 15.3. Never fake a "passkey protocol" by signing a bare nonce

If your application needs passkeys/WebAuthn, use a compliant WebAuthn library enforcing challenge TTL/single-use, origin, RP ID, credential metadata, and user verification. Never accept `signature=Sign(challenge)` as equivalent to WebAuthn—doing so strips out critical anti-phishing bindings.

## 16. Generating nonces: choose entropy and encoding to fit requirements

**First define the protocol and required properties**, then select the generator. Examples:

| Use case | Reference generation | Storage / transport | Notes |
| --- | --- | --- | --- |
| OIDC nonce | 16–32+ bytes from CSPRNG, Base64url | Auth request; expected value at client | Random, transaction-bound |
| OAuth state | 16–32+ bytes from CSPRNG | Auth request/callback, session-bound | Prevents guessing and CSRF |
| PKCE code verifier | Per RFC 7636, high entropy | Keep verifier secret; send challenge first | Never substitute a public nonce |
| WebAuthn challenge | CSPRNG random bytes per RP policy | WebAuthn options; expected challenge on server | TTL, origin/RP binding |
| AES-GCM IV | 96-bit CSPRNG random or deterministic unique policy | Stored alongside ciphertext | **Unique per key**, invocation cap |
| DPoP proof `jti` | Unique high-entropy identifier | Inside signed proof JWT | Server anti-replay window |
| Server DPoP nonce | Server-generated per RFC/profile | Header + proof claim | Separate AS/RS scope, validity policy |
| ECDSA ephemeral `k` | Generated/derived inside crypto library per scheme | **Never exposed publicly** | Never reuse/leak; RFC 6979 where applicable |

These sizes are **design examples/recommendations**, not substitutes for protocol caps or normative RFC MUSTs. A 12-byte AES-GCM IV and a 32-byte OIDC nonce **do not share rules** merely because both consist of random bytes.

### 16.1. Nonce sources never to use

~~~text
new java.util.Random()
Math.random()
currentTimeMillis() without cryptographic design
process ID + timestamp
sequential database ID for unpredictable challenge
UUID derived from non-CSPRNG source without validation
hardcoded nonce = "abc123"
~~~

Java's **`SecureRandom`** is appropriate for random nonces and challenges. Type-4 UUIDs may come from a CSPRNG in proper implementations, yet when protocols call for explicit bit-lengths or throughput guarantees, prefer **raw CSPRNG bytes** encoded directly rather than picking UUIDs purely because they look random.

### 16.2. Base64url adds no entropy

If a source nonce holds only 8 bits of entropy and gets Base64url-encoded into 12 characters, it **still holds only 8 bits of entropy**. Encoding is representation; security stems from the CSPRNG and unpredictable bit count.

### 16.3. Randomness quality must align with key lifecycles

Even a strong CSPRNG cannot prevent **nonce reuse caused by cloned VM snapshots**, counter resets, or multiple processes sharing a key and sequence range. In AES-GCM, nonce strategy must align with key domain and failure modes; for challenge replay, server storage, TTL, and concurrency matter as much as random generation.

## 17. Java 17: generating nonces and challenges with `SecureRandom`

A Java backend component can use `java.security.SecureRandom` to generate nonces for **OIDC transactions, OAuth `state`, WebAuthn challenges, or transaction challenges**. Example:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class SecureNonceFactory {
    private static final int CHALLENGE_BYTES = 32;
    private final SecureRandom secureRandom = new SecureRandom();

    /** 32 random bytes = 256 random bits before encoding. */
    public String newChallenge() {
        byte[] bytes = new byte[CHALLENGE_BYTES];
        secureRandom.nextBytes(bytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }

    public byte[] newGcmIv() {
        byte[] bytes = new byte[12];
        secureRandom.nextBytes(bytes);
        return bytes;
    }
}
~~~

**Do not conflate the two methods merely because both use `SecureRandom`:**

- `newChallenge()` yields 32 bytes of entropy before Base64url, suitable as an example of generating unpredictable random challenges.
- `newGcmIv()` yields a 96-bit IV for a **single AES-GCM encryption operation**. That is only the IV generation step; the system must still enforce **zero reuse across all encryptions under the same key** and respect quotas/rotation. Never invoke it unboundedly without tracking collision limits.

### 17.1. Why not `java.util.Random`?

`Random` is not designed as a **cryptographically secure pseudorandom number generator**. An attacker observing outputs can predict future/past values under feasible conditions. Whenever unpredictability or key-related randomness is needed, use a CSPRNG like `SecureRandom`, and never seed it manually with a timestamp.

### 17.2. Generate distinct values per role

~~~java
SecureNonceFactory nonceFactory = new SecureNonceFactory();

String oauthState = nonceFactory.newChallenge();
String oidcNonce = nonceFactory.newChallenge();
String webAuthnChallenge = nonceFactory.newChallenge();

// Three independent values, each stored inside its specific transaction.
~~~

Sharing a **factory** for randomness does not justify reusing **the same output** across `state`, `nonce`, and `challenge`. Protocol-specific domain separation and transaction binding can strengthen isolation further, without inventing non-standard protocols.

### 17.3. Avoid logging nonces/challenges alongside identifying context

Even non-secret nonces can correlate authorization transactions, clients/sessions/users, or code-exchange parameters. Avoid logging raw `state`, OIDC nonces, or WebAuthn challenges together with emails or authorization codes across observability pipelines; prefer **non-secret correlation IDs** and categorized event names.

## 18. Java 17: AES-GCM with a fresh IV per encryption

The **Java 17 JCA** example below illustrates generating **one fresh random IV per encryption** with AES-GCM and checking the authentication tag on decryption. It is **not a JWE implementation** and omits key management or multi-node nonce allocation.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class GcmNonceExample {
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Envelope(byte[] iv, byte[] ciphertextAndTag) {}

    private GcmNonceExample() {}

    public static Envelope encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] aad) throws Exception {
        byte[] iv = new byte[IV_BYTES];
        RNG.nextBytes(iv); // fresh IV for every encryption call.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new Envelope(iv, ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey key,
            Envelope envelope,
            byte[] aad) throws Exception {
        if (envelope == null || envelope.iv() == null
                || envelope.iv().length != IV_BYTES) {
            throw new IllegalArgumentException("Invalid GCM envelope");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, envelope.iv()));
        cipher.updateAAD(aad);
        // doFinal verifies the authentication tag; throws on mismatch.
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        // Demo only: production keys must come from KMS/secret manager.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] data = "account=user-42"
            .getBytes(StandardCharsets.UTF_8);
        byte[] aad = "purpose=secure-storage"
            .getBytes(StandardCharsets.UTF_8);

        Envelope envelope = encrypt(key, data, aad);
        byte[] recovered = decrypt(key, envelope, aad);
        System.out.println("Round trip: "
            + Arrays.equals(data, recovered));

        byte[] tampered = envelope.ciphertextAndTag().clone();
        tampered[0] ^= 1;
        try {
            decrypt(key, new Envelope(envelope.iv(), tampered), aad);
            throw new AssertionError("Tampering accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Authentication tag rejected tampering");
        }
    }
}
~~~

### 18.1. What this snippet does not guarantee

- **No proof of collision-freedom across billions of encryptions.** A strong CSPRNG lowers collision probability rather than eliminating it; per-key operation limits still apply.
- **No persistent counter or distributed coordination.** When multiple nodes share a key or VM snapshots clone state, a system-wide key/nonce policy is required.
- **No JWE, OAuth token signing, DPoP, or OIDC nonce validation.** This only demonstrates JCA AES-GCM.
- **No production key protection**, as the demo generates an ephemeral in-memory key.
- **No bounds on huge untrusted inputs**; enforce payload size and memory caps before decrypting.
- **No business authorization**; decrypting successfully does not prove the caller owns the underlying data.

### 18.2. Essential negative tests

Tamper with **ciphertext**, **tag**, **AAD**, **key**, and malformed **IVs** → decryption must reject every case. Also test nonce generators across **restarts, multi-instance deployments, snapshot restores**, and monitor encryptions per key. **Never intentionally deploy AES-GCM nonce reuse on live data "just to see what happens".**

## 19. Java 17: atomic in-process replay guard

To illustrate replay tracking for **proof IDs** (such as DPoP `jti` after signature and claim checks), `ConcurrentHashMap.compute` can provide an atomic **check-and-insert** within a single JVM.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public final class LocalProofReplayGuard {
    private final ConcurrentHashMap<String, Instant> seen =
        new ConcurrentHashMap<>();

    /**
     * Returns true when key is unseen or the previous window expired.
     * Caller must pass a canonicalized key from verified proof context.
     */
    public boolean markFirstUse(
            String replayKey,
            Instant now,
            Duration window) {
        if (replayKey == null || replayKey.isBlank()
                || now == null || window == null
                || window.isZero() || window.isNegative()) {
            throw new IllegalArgumentException("Invalid replay input");
        }

        AtomicBoolean accepted = new AtomicBoolean(false);

        seen.compute(replayKey, (key, expiresAt) -> {
            if (expiresAt != null && expiresAt.isAfter(now)) {
                return expiresAt; // Proof already seen; reject.
            }
            accepted.set(true);
            return now.plus(window);
        });

        return accepted.get();
    }

    /** Evicts expired entries; production requires memory/rate caps. */
    public void evictExpired(Instant now) {
        seen.forEach((key, expiresAt) -> {
            if (!expiresAt.isAfter(now)) {
                seen.remove(key, expiresAt);
            }
        });
    }
}
~~~

Call example (only *after* **DPoP signature + HTTP binding + `iat` + `ath` + key-binding validation**):

~~~java
LocalProofReplayGuard replayGuard = new LocalProofReplayGuard();

String replayKey = "trusted-rs/orders/"
    + verifiedDpopKeyThumbprint + "/" + verifiedProofJti;

boolean fresh = replayGuard.markFirstUse(
    replayKey,
    java.time.Instant.now(),
    java.time.Duration.ofMinutes(5)
);

if (!fresh) {
    throw new SecurityException("DPoP proof was already used");
}
~~~

**`verifiedDpopKeyThumbprint` and `verifiedProofJti` must come from verified JOSE/DPoP validation**, never global state or unverified inputs. The replay key format here is illustrative; production code should canonicalize/encode fields cleanly, bind verifier/trust domains, avoid delimiter collisions, and never log raw keys.

### 19.1. Key limitations of the local pattern

1. **Atomic only within one JVM process.** Identical proof J1 sent concurrently to RS nodes A and B passes both if each node holds an isolated map.
2. **State vanishes on restart.** A proof still inside its time window can replay after an application restart.
3. **No persistence or automatic TTL eviction.** Periodic cleanup, max entry caps, rate limits, and memory monitoring are needed to prevent DoS.
4. **The 5-minute window is illustrative**, not a fixed RFC 9449 value; match your `iat` acceptance window, nonce policy, and clock skew.
5. **Does not replace signature verification.** Marking an attacker-supplied `jti` before verifying the signature allows attackers to pollute the replay cache and cause DoS.

### 19.2. Why must marking be atomic?

Wrong:

~~~java
// Non-atomic: two threads can pass containsKey concurrently.
if (!seen.containsKey(jti)) {
    seen.put(jti, expiration);
    allow();
}
~~~

Correct in principle: **check-and-insert must be one atomic operation** across the enforcement domain. In Redis, commands like `SET key value NX PX ttl` under a clean schema can provide atomicity; in SQL databases, unique indexes/transactions apply. Across multiple nodes, ensure a shared authoritative store or strict sticky routing with verified guarantees.

## 20. Server-side nonces in Java apps: transaction + TTL + consume

For challenge–response or OIDC authentication transactions, the server can store:

~~~text
ChallengeRecord:
  transaction_id: random opaque reference
  nonce_value_or_secure_digest
  browser_session_id / registered_client_id
  expected_issuer_or_verifier
  target_audience / operation
  expires_at
  status: PENDING | CONSUMED | EXPIRED | CANCELLED
~~~

This is an **illustrative schema**, not a mandatory RFC table or claim set. Each record should map cleanly to its **source of truth** and authorization session—never rely on one global nonce across all users.

### 20.1. Pseudocode for an OIDC callback flow

~~~text
beginOidcLogin(browserSession):
  state = CSPRNG(32 bytes)
  nonce = CSPRNG(32 bytes)
  verifier = PKCE.createCodeVerifier()
  storePending(state, nonce, verifier, browserSession, issuer, ttl)
  redirectToIssuer(state, nonce, challenge(verifier), ...)

handleCallback(browserSession, response):
  tx = lookupByState(response.state)
  require tx exists && tx.pending && notExpired
  require tx.browserSession == browserSession
  require response.issuer == tx.issuer (when required by profile)
  validateCallbackAndExchangeCodeWithPkce(tx.verifier)
  idToken = verifyIdTokenSignatureIssuerAudienceExpiry(...)
  require idToken.nonce == tx.expectedNonce
  atomicallyMarkTransactionConsumed(tx)
  createApplicationSessionForVerifiedPrincipal()
~~~

### 20.2. Never simplify to "nonce appeared in response so pass"

Wrong:

~~~text
if response.nonce != null:
    loginSuccess()
~~~

Also wrong:

~~~text
if idToken.nonce == request.query.nonce:
    loginSuccess()
~~~

In the second snippet, if `request.query.nonce` comes from incoming request/response data instead of a **previously created, protected transaction**, an attacker can pick both sides to match. Always compare against the **expected nonce safely stored for that transaction**, after verifying the ID token.

### 20.3. When callbacks arrive twice

If a user refreshes the callback URL or an attacker replays it, the authorization code should already be consumed once. Even so, the server-side transaction must enforce state transitions so it never spawns unexpected extra sessions or grants. **A duplicate callback must never revive a `CONSUMED` transaction.**

### 20.4. Expiration and cleanup

Once a nonce or transaction expires, it must **stop being accepted immediately, even before background cleanup runs**. TTL sweep jobs reclaim storage; they never substitute for `now < expires_at` checks during verification.

## 21. Distributed replay defense: multiple servers, regions, and failure events

A cluster of Resource Servers behind a load balancer is exactly where **nonce and replay bugs pass unit tests yet fail in production**.

~~~mermaid
flowchart TD
    C["Client with proof J1"] --> LB["Load balancer"]
    LB --> A["RS node A"]
    LB --> B["RS node B"]
    A --> R["Shared atomic replay store"]
    B --> R
    R --> D{"J1 already seen?"}
    D -->|No| F["Insert with TTL and allow once"]
    D -->|Yes| X["Reject replay"]
~~~

### 21.1. Check-then-insert is a race condition

~~~text
RS A: GET replay:J1 -> absent
RS B: GET replay:J1 -> absent
RS A: SET replay:J1
RS B: SET replay:J1
Both allow -> replay defense defeated.
~~~

Replace this with an **atomic insert-if-absent** against an authoritative store. If the store replicates asynchronously and fails over, test **node/region failover paths** to confirm the same proof is not accepted twice under your stated guarantees.

### 21.2. Replay cache keys need namespaces and binding

A cache key might look like:

~~~text
HMAC_SHA256(
  K_cache,
  canonical(
    verifier_trust_domain,
    proof_type,
    authenticated_key_thumbprint,
    jti
  )
)
~~~

`K_cache` is a dedicated cache/audit key, not a DPoP private key or JWT issuer signing key. Schema must match RFC and security contracts; **never share namespaces or keys** across OIDC nonces, DPoP `jti`, WebAuthn challenges, and access-token revocation `jti` when their semantics differ.

### 21.3. TTL and proof validity windows

If a verifier accepts proofs with `iat` within window \(W\) plus clock skew \(\delta\), the replay store must retain markers **long enough that an already-accepted proof cannot re-enter within that exact acceptance window**. Never pick a 3-second TTL merely because requests finish quickly if proofs remain acceptable for 5 minutes.

When using DPoP server nonces, design and test the interaction between server-nonce lifetime, proof timestamps, and `jti` replay rules per RFC; a server nonce might still be unexpired while an old proof `jti` **must still be rejected**.

### 21.4. Failing open on store outages is dangerous

~~~text
try:
    wasUsed = replayStore.checkAndInsert(jti)
catch timeout:
    wasUsed = false  // WRONG: blindly allow when state is unknown
~~~

On endpoints requiring replay prevention, if the authoritative store is unavailable, **fail closed** and return an appropriate dependency error per API contract. Never treat a network timeout as evidence that a proof was never used.

### 21.5. Snapshots, rollbacks, and network partitions

A replay store can lose recent entries during replica failover; a client or attacker could resend a proof that the new RS leader considers "unseen". Assess durability, replication, consistency, snapshot restores, lag metrics, and fallbacks. Never claim "Redis has TTL" guarantees replay protection across arbitrary partitions.

### 21.6. Rate limiting and cache exhaustion

If a server writes into the replay store **before validating signatures**, attackers flooding millions of fake `jti` values can exhaust memory. Validate format/size, cryptographic signature, key binding, and freshness first; then execute atomic replay insertion with TTL, quotas, and resource bounds.

## 22. Nonce lifecycle, privacy, and observability

Nonces may be cryptographically public, yet **not every nonce belongs in application logs**. An OIDC nonce links an authorization request to an ID token; a WebAuthn challenge ties to a login session; a DPoP proof carries URI and key thumbprints. Dumping all of them into centralized tracing creates avoidable identity correlation trails.

### 22.1. Define lifecycles per purpose

| Purpose | Created | Checked | Ends | Safe data to retain |
| --- | --- | --- | --- | --- |
| **AES-GCM IV** | Per encryption, per key policy | On decryption with IV/tag/AAD | Ciphertext retention ends; key nonce quota | IV next to ciphertext, key version; no secret logs |
| **OIDC nonce** | At auth transaction start | During ID token verification | Transaction complete/expired/cancelled | Outcome/category/transaction alias; no raw token |
| **OAuth state** | At redirect | At callback | Consumed/expired | Non-secret correlation ID, not bearer secret |
| **WebAuthn challenge** | At operation start | On assertion verification | Consumed/expired | Audit success/failure, credential alias |
| **DPoP proof `jti`** | Per proof | During AS/RS proof verification | Replay window expires | Key thumbprint hash / aggregate metrics if needed |
| **DPoP server nonce** | When server challenges | When validating nonce claim | Policy window expires | Version/expiry; do not force one-use if reuse allowed |
| **ECDSA ephemeral `k`** | Per signature / deterministic step | Inside algorithm | Never stored in logs | Never expose raw `k` |

### 22.2. Do not substitute "clean up later" for TTL checks

An expired transaction must be rejected immediately even if background cleanup has not deleted the row yet. For AES-GCM, a previously used nonce under a key **must never be reused** simply because log records or DB rows expired; uniqueness spans the **entire lifetime of that key**, not a cache window.

### 22.3. Never accidentally turn a nonce into a bearer token

A challenge ID echoed in requests turns into a credential if a backend permits:

~~~text
GET /approve?nonce=N -> approve_action()
~~~

If knowing `N` alone authorizes approval, `N` is actually acting as a **capability token** and requires full capability controls (entropy, TTL, audience, action binding, single-use, leak defense). For sensitive operations, never trigger state changes on `GET`, and never equate a nonce with user authentication or explicit consent.

### 22.4. Keep error messages from becoming an oracle

Depending on the protocol, telling an unauthenticated caller "nonce N belongs to user A and was used at 10:42" leaks user/session state. Client-facing errors should stay minimal (invalid/expired/replay as needed), while detailed forensics go to **protected backend audit logs**.

### 22.5. Useful metrics

~~~text
oidc_nonce_mismatch_count
oidc_transaction_expired_count
dpop_proof_replay_rejected_count
dpop_nonce_challenge_count
replay_store_unavailable_count
replay_store_capacity_used
webAuthn_challenge_reused_count
aes_gcm_encryptions_per_key
nonce_allocator_epoch_changes
nonce_collision_or_counter_rollback_alerts
~~~

Never put **raw nonces, JWTs, or key thumbprints** into metric labels. Aggregate counts by **issuer alias, route category, verifier instance, and time window**, and alert on unusual collision or replay spikes.

### 22.6. Values that must never be logged

- Access tokens, refresh tokens, ID tokens, authorization codes, and PKCE `code_verifier`;
- JWT client assertions, private signing/decryption keys, and ECDSA `k`;
- Raw DPoP proofs in shared or long-retention logs;
- Full `Authorization`/cookie headers and query URIs carrying transaction credentials;
- Session store secrets and nonce material that could act as capabilities.

An AES-GCM nonce sits publicly next to its ciphertext by design, yet there is **still no reason to dump ciphertext + key ID + user PII together into every log line**.

## 23. Nonce reuse: differences in severity across contexts

"Reuse" means very different things across protocols. One rigid rule cannot fit all cases:

| Situation | Valid behavior or flaw? | Severity and response |
| --- | --- | --- |
| **Same AES-GCM key + IV encrypts two plaintexts** | **Critical flaw** | Breaks confidentiality/integrity; halt key usage, investigate |
| **ECDSA reuses secret `k` on two messages** | **Critical flaw** | Risk of private-key recovery; trigger key-compromise response |
| **OIDC ID token nonce mismatches transaction** | **Security failure** | Reject login; investigate injection/replay |
| **OIDC login in tab A checked against tab B nonce** | Application/context bug | Fix per-`state` transaction store; do not disable nonce check |
| **DPoP proof `jti` reused within replay window** | **Replay** per policy | Reject, audit, rate-limit |
| **DPoP server nonce reused across new proofs** | **Potentially valid** per server-nonce policy | Each new proof still needs a fresh `jti` and full checks |
| **Bearer access token reused across multiple API calls** | **Normally valid** | Verify signature/expiry/audience/scope; monitor anomalies |
| **Old rotated refresh token resent** | **Invalid** after rotation | AS triggers reuse detection / token-family revocation |
| **Device code polled repeatedly while PENDING** | **Valid** per RFC 8628 | Enforce `interval`, `slow_down`, expiry |
| **Authorization code exchanged a second time** | **Invalid** | AS rejects used code |
| **Consumed WebAuthn challenge accepted again** | **Replay/state flaw** | Reject and fix transaction state machine |

### 23.1. Why you cannot judge by the word "nonce" alone

In AES-GCM, uniqueness belongs to **per-key encryption**. In DPoP, replay resistance belongs to **the verifier and proof lifecycle**. In OIDC, `nonce` binds **an ID token to an auth transaction**. Identical Base64url formatting hides totally different security semantics.

### 23.2. Absent state is not proof of "never used"

An empty local replay cache after a restart **does not prove proof J1 was never used before**. A deterministic nonce allocator whose counter reset on restore does not guarantee fresh IVs. Systems must plan **durability, epochs, and key rotation** aligned with their guarantees.

### 23.3. Nonces do not revoke compromised tokens

Even with a matching OIDC nonce or an un-replayed DPoP proof J1, the underlying access token can still be **revoked**, or the user can lose tenant access. Resource Servers still enforce **issuer/audience/scope/time/authorization/revocation checks**, never substituting proof freshness for current privilege state.

## 24. Common misconceptions

### 24.1. "A nonce must always be secret"

**False.** AES-GCM nonces are normally public; DPoP server nonces and challenges are sent to clients. Many protocols require **uniqueness or freshness**, not confidentiality. Meanwhile values like ECDSA secret `k` have strict secrecy rules.

### 24.2. "Just make nonces random; the server needs no state"

**False whenever anti-replay or transaction binding is required.** Challenges and DPoP proofs require server verification against stored state/windows; randomness alone cannot spot duplicates.

### 24.3. "Counter nonces are predictable, so AES-GCM becomes insecure"

**Not true in general.** A sound counter scheme can satisfy AES-GCM cleanly so long as **no (key, IV) pair ever repeats** and standard rules hold. Unpredictable challenges follow different rules.

### 24.4. "Calling `SecureRandom` guarantees zero collisions"

**False.** Random output carries non-zero collision probability; respect quotas, rotation limits, and multi-node / VM snapshot safeguards.

### 24.5. "Reusing an AES-GCM IV only leaks a tiny bit of metadata"

**Dangerously false.** Reusing `(key, nonce)` can collapse both confidentiality and authentication integrity. Treat it as a cryptographic incident.

### 24.6. "ECDSA nonce `k` can be sent publicly like an AES-GCM IV"

**False.** ECDSA `k` is a **secret signing scalar**. Exposing or reusing `k` risks leaking the private key.

### 24.7. "OIDC `state` and `nonce` are two names for the same parameter"

**False.** `state` binds the authorization response/callback; OIDC `nonce` binds the **ID token** to the authentication request. Validate each in its proper place.

### 24.8. "With PKCE enabled, checking `nonce` can be skipped even if sent"

**False.** PKCE protects against code interception/substitution; whenever an OIDC `nonce` was sent, the client must verify the ID token's `nonce` claim per profile.

### 24.9. "Every JWT access token must contain a `nonce` claim"

**False.** JWT access token validation relies on token profile, issuer, audience, signature, time claims, scope, and policy. OIDC `nonce` applies to ID tokens, not standard access tokens.

### 24.10. "A DPoP server nonce can only work for one request"

**Not by default.** Server-nonce reuse rules follow RFC/profile and AS/RS policy; reuse inside a validity window is often allowed. **Fresh proof `jti` values and replay tracking** remain mandatory per proof.

### 24.11. "A fresh DPoP `jti` means signature checks are optional"

**False.** Attackers can supply arbitrary fresh `jti` values. Always verify proof signature, `htm`, `htu`, `iat`, `ath`, key binding, and server nonce when required.

### 24.12. "An RS cluster can track DPoP replay using an in-memory map per node"

**False when requests hit multiple nodes** without strict routing/state guarantees. Distributed atomic state or an equivalent proven architecture is required.

### 24.13. "Adding `X-Nonce` automatically stops request replay"

**False.** Unless the header is signed/MACed, bound to action/session, and tracked by a verifier, an attacker can replay or replace it freely.

### 24.14. "TLS 1.3 has nonces so 0-RTT requests cannot replay"

**False.** 0-RTT early data lacks full replay immunity; block or enforce idempotency on non-idempotent endpoints per protocol and business rules.

### 24.15. "A matching WebAuthn challenge means the assertion is valid"

**False.** You must also verify signature, credential public key, origin, RP ID, user presence/verification flags, and policy.

### 24.16. "Once a database nonce record expires, AES-GCM can reuse that IV"

**False.** AES-GCM IV uniqueness spans the **entire key lifetime**, never a database record's TTL.

### 24.17. "If the replay store is down, assume proofs are fresh"

**Dangerous.** When anti-replay is a mandatory security control, outages must **fail closed** or use a verified safe fallback.

### 24.18. "A nonce tells us the user is authorized to delete orders"

**False.** A nonce supports freshness and anti-replay, whereas permissions must come from verified access tokens/grants and resource/business authorization.

## 25. Practical scenarios and analysis

**Scenario A — AES-GCM IV resets to 0 after each restart.**

A service restarts, reloads the same AES key, and starts its IV counter from 0 again.

**Analysis:** High likelihood of `(key, IV)` reuse. Use persistent/unique counter allocation, key-per-epoch rotation, or a vetted scheme, and investigate ciphertexts encrypted during the overlap window.

**Scenario B — Two pods share a key with independent counters.**

Pod A and Pod B concurrently encrypt using nonce `0001` under key K.

**Analysis:** Per-process uniqueness **is not enough**. Partition nonce ranges, assign separate keys per pod/epoch, and manage rotation.

**Scenario C — OIDC `nonce` matches bytes but belongs to another transaction.**

A user opens two tabs; callback A validates against nonce B stored in one global session variable.

**Analysis:** Correlation bug; maintain per-`state` pending transactions bound to browser sessions instead of disabling nonce verification.

**Scenario D — Stale ID token replayed into a new login.**

An attacker injects an unexpired ID token from another flow into a fresh login transaction.

**Analysis:** When the OIDC client sent a fresh nonce, matching the transaction's expected value against the verified ID token's claim rejects the injection; keep `state`, issuer, and PKCE checks as well.

**Scenario E — Client exposes `code_verifier` in a URL to "reuse nonce".**

The verifier has high entropy yet leaks into query logs and browser history.

**Analysis:** The PKCE verifier must stay confidential until token exchange, never sent as a public URL parameter or public nonce.

**Scenario F — DPoP proof replayed across two API nodes.**

Node A accepts proof J1; Node B holds an independent local cache and accepts J1 too.

**Analysis:** Missing shared atomic replay enforcement. Review time windows, key binding, and infrastructure failover.

**Scenario G — Server demands a DPoP nonce, client tweaks only headers.**

Client receives `DPoP-Nonce=N` and resends the old proof (`jti=J1`) instead of signing a fresh proof containing `nonce=N`.

**Analysis:** The proof is neither bound to the fresh nonce nor unique. The client must construct and sign a new proof with fresh `jti`, accurate `htm`/`htu`/`ath`, and `nonce`.

**Scenario H — Fresh DPoP proof alongside a revoked access token.**

A client retains its DPoP private key and signs a valid proof, yet the AS has already revoked the grant/access token.

**Analysis:** Sender-binding proofs do not override revocation; the RS still enforces state/TTL/revocation policy.

**Scenario I — Nonce placed outside the signed payload.**

An attacker captures a valid signature over static data and injects `nonce=random` in an HTTP header.

**Analysis:** The nonce is not cryptographically bound to the proof; include nonce/context inside signed/MACed bytes per profile.

**Scenario J — Valid challenge signature relayed to another endpoint.**

A signer signs a challenge intended for "view profile", and the attacker relays it to "delete user".

**Analysis:** A bare nonce cannot prevent confused-deputy or cross-action relay. Bind audience, action, origin, protocol, and business permissions.

**Scenario K — WebAuthn challenge matches, wrong origin.**

The returned assertion holds the RP's challenge, while `clientDataJSON.origin` shows a phishing domain.

**Analysis:** WebAuthn verification must enforce origin/RP ID, credential signature, and flags. Matching the challenge alone is not enough.

**Scenario L — TLS 0-RTT replay duplicates an order.**

A non-idempotent API allows early data and creates two orders when the request replays.

**Analysis:** Restrict 0-RTT on sensitive endpoints and enforce business idempotency alongside TLS/CDN anti-replay settings.

**Scenario M — Access token `jti=AT1` used 10 times.**

Monitoring triggers a "token reuse attack" alert on the second API call.

**Analysis:** Access-token `jti` is not normally single-use. Distinguish normal Bearer use from stolen-token signals, DPoP proof replays, and rotated refresh-token reuse.

**Scenario N — Opaque token introspects as `active=true` without matching audience.**

The RS checks `active=true` and skips audience enforcement.

**Analysis:** Unrelated to nonces; the RS still must check issuer, audience, scope, and token purpose rather than equating `active` with blanket authorization.

**Scenario O — Redis replay guard loses recent keys on failover.**

Proof J1 was accepted, vanished on promotion of a stale replica, and gets replayed inside the validity window.

**Analysis:** Verify durability, replication, consistency, and failover semantics; strong anti-replay guarantees need authoritative durable state or fail-closed handling.

**Scenario P — Reused ECDSA signing nonce `k`.**

A custom signing routine derives `k` from timestamps and emits two signatures with the same `k`.

**Analysis:** Private signing key may be recoverable; declare a signing-key incident, rotate/distrust affected keys, and adopt a vetted crypto library rather than patching timestamp logic.

## 26. Security test matrix for nonces and anti-replay

A meaningful test case defines **protocol, verifier, namespace, time window, and expected outcome**. Never merely assert `nonce.length() > 20`.

| Test case | Expected behavior |
| --- | --- |
| Generate 1,000 OIDC nonces with CSPRNG in tests | Valid encoding/length and collision monitoring; never treated as absolute mathematical proof |
| OIDC nonce generated via timestamp-seeded `Random` | Security review rejects generator |
| Verified OIDC ID token with nonce matching transaction | Proceeds to remaining OIDC validation steps |
| OIDC ID token invalid signature with matching nonce | Rejected |
| OIDC ID token wrong `iss` or `aud` with matching nonce | Rejected |
| ID token missing `nonce` when auth request sent one | Rejected |
| ID token nonce differs from expected transaction nonce | Rejected |
| OIDC callback `state` mismatches browser transaction | Rejected |
| Two parallel OIDC tabs using distinct state/nonce/verifier | Transactions remain isolated |
| Consumed OIDC transaction replayed via callback | Does not establish a second login session |
| Expired OIDC nonce | Rejected for expired login transaction |
| PKCE verifier accidentally used as OIDC nonce | Protocol/contract test flags misuse |
| Token endpoint receives mismatched PKCE S256 verifier | AS rejects code exchange |
| Authorization code exchanged a second time | AS rejects under single-use semantics |
| AES-GCM encrypt/decrypt with matching key/IV/AAD | Round trip succeeds |
| AES-GCM ciphertext or tag flipped by one bit | Decryption fails |
| AES-GCM AAD modified | Decryption fails |
| AES-GCM wrong key | Decryption fails |
| AES-GCM wrong IV | Decryption fails (authentication tag mismatch) |
| Counter IV resets after process restart under same key | Uniqueness test catches violation |
| Two nodes produce identical IV under shared key | Uniqueness test catches violation |
| Counter reaches cap or approaches overflow | Stops encryption / rotates key per policy without wrapping silently |
| VM snapshot restore risks IV duplication | Halts reuse under unverified key/counter state |
| Random IV reaches per-key encryption quota | Rekeys/halts per NIST/issuer policy |
| ECDSA implementation reuses `k` across two messages | Crypto test fails; triggers key-compromise response |
| ECDSA `k` exported or logged | Security test fails |
| Valid challenge-response signature with wrong context | Rejected |
| Challenge-response nonce expired or already consumed | Rejected |
| Two concurrent requests submit the same challenge | At most one atomic consumption succeeds |
| Replay cache checks `contains` then `put` | Concurrency test exposes race condition |
| DPoP proof invalid signature with unused `jti` | Rejected |
| DPoP proof valid signature, wrong `htm` | Rejected |
| DPoP proof valid signature, wrong `htu` | Rejected |
| DPoP proof `iat` too old per clock policy | Rejected |
| DPoP proof `ath` mismatches access token | Rejected |
| Access token `cnf.jkt` mismatches DPoP JWK | Rejected |
| DPoP proof `jti` reused within replay window | Rejected |
| DPoP proof `jti` submitted concurrently to two RS nodes | At most one accepted per guarantee |
| Server requires DPoP nonce; proof omits or mismatches it | Rejected with contract-compliant challenge/error |
| Client receives server nonce and replays old proof | Rejected as replay or missing nonce |
| Client mints fresh proof containing valid server nonce | Accepted if all other validations pass |
| Policy permits reusing server nonce across window | No false positive on server nonce while proof `jti` stays unique |
| AS-issued nonce sent to unrelated RS authority | Rejected via nonce domain/binding |
| DPoP replay store unavailable | Fails closed when anti-replay is required |
| DPoP cache suffers rollback/failover | Preserves stated security guarantees |
| Attacker floods unverified proof `jti` values | Cache does not fill unboundedly; validate before insert |
| Bearer access token reused across valid API calls | Allowed rather than misclassified as replay |
| Old rotated refresh token replayed | AS triggers refresh-family reuse response |
| Device code polled repeatedly while PENDING | Permitted per RFC 8628 without false replay errors |
| WebAuthn valid challenge with wrong origin | Rejected |
| WebAuthn valid challenge with wrong RP ID hash | Rejected |
| WebAuthn valid challenge with invalid signature/key | Rejected |
| Replayed old WebAuthn challenge | Rejected once consumed/expired |
| TLS 0-RTT replay hitting non-idempotent endpoint | Blocked or idempotently handled per policy |
| Logs record authorization request `state`/`nonce` with tokens | Privacy/security check fails |
| Valid proof nonce paired with wrong token issuer/audience/scope | Resource Server rejects |
| User loses tenant privilege while presenting fresh proof | Resource Server denies per business authorization |

### 26.1. Unit test tier

**CSPRNG/encoding:** correct byte lengths/entropy targets, unpadded Base64url when profiled, no time-only seeding.

**AES-GCM:** valid key/IV/tag/AAD, negative mutations, per-key IV allocation policy across restarts and multiple instances.

**Transaction validation:** state/nonce/PKCE binding, expiration, duplicate callbacks, concurrent tabs.

**Replay store:** atomic check-and-insert, accurate TTL, expired cleanup, concurrent calls on identical keys, store outage handling.

### 26.2. Integration and end-to-end tier

**OIDC:** authorization redirect → callback → code exchange → ID token signature/claims/nonce checks; cross-flow ID token injection test.

**DPoP:** client creates fresh proof per request with valid `ath`, `htm`, `htu`, `cnf.jkt`, and required server nonce; replay attempts targeting multiple RS nodes.

**WebAuthn:** RP challenge → authenticator assertion → signature/origin/RP ID/flags/counter policy; duplicate challenge test.

**TLS/HTTP:** non-idempotent APIs reject unsafe 0-RTT reliance; trusted proxy headers; fake nonces never authenticate.

**Business API:** post-proof checks still enforce token audience/scope, tenant/object ownership, grant revocation, and business idempotency.

### 26.3. Resilience and chaos tests

Test:

- Restarting an RS node while accepted proofs remain inside the replay window;
- Redis failover losing recent entries;
- Clock skew between AS/RS and clients;
- Multiple pods encrypting under a shared AES key;
- VM snapshot / counter rollbacks;
- Flooding invalid proofs prior to signature verification;
- Revocation occurring while an active proof stays fresh;
- Concurrent transactions across two browser tabs.

**Never place production tokens or private keys in test fixtures.** Security telemetry should use non-secret correlation IDs and bounded event outcomes rather than raw proofs or nonces.

## 27. Production deployment checklist

1. **Identify the protocol accurately:** OIDC `nonce`, AES-GCM IV, DPoP proof `jti`, DPoP server nonce, WebAuthn challenge, and ECDSA signing nonce have distinct semantics.
2. **Define required properties:** uniqueness, unpredictability, freshness, single-use consumption, and cryptographic context binding.
3. **Define the uniqueness domain:** per encryption key, per signer, per user transaction, per verifier/key/thumbprint, or per authorization grant.
4. **Use a CSPRNG for challenges:** sufficient entropy; encoding never adds entropy; avoid timestamps/`Random`.
5. **Enforce AES-GCM nonce uniqueness:** never reuse `(key, IV)`; apply quotas/rotation, multi-node counter partitioning, and crash recovery.
6. **Never roll your own signing:** ECDSA `k` must come from a vetted crypto library; never log or export `k`.
7. **Bind nonces to protected payloads:** sign/MAC challenges together with audience, method/URI/action/session per standard profiles.
8. **Never equate a nonce with authentication:** still check credentials, public keys, issuer, origin/target, and user context.
9. **Validate OIDC `nonce` properly:** when sent, verify the claim inside the validated ID token against the transaction's expected value.
10. **Validate OAuth `state` properly:** verify callback response and browser session without conflating it with OIDC `nonce`.
11. **Keep PKCE focused:** guard `code_verifier` until exchange; `code_challenge` is not an API credential.
12. **Support concurrent OIDC tabs safely:** per-`state` transaction stores with TTL and status avoid mixing logins.
13. **Validate DPoP proofs completely:** signature, `typ`, `htm`, `htu`, `iat`, `jti`, `ath`, and access-token key binding.
14. **Scope DPoP server nonces by authority:** isolate AS/RS domains; mint new proofs carrying required nonces without assuming server nonces are always one-time.
15. **Track replays atomically:** atomic check-and-insert on the verification domain, avoiding check-then-set races.
16. **Harden distributed deployments:** shared authoritative state or verified routing consistency, plus failover/rollback policies—a local map is not cluster-safe.
17. **Align TTL to validity windows:** hold replay markers until proofs can no longer pass acceptance; background cleanup never substitutes for expiry checks.
18. **Fail closed when mandatory:** an unavailable replay store or crypto verifier must never degrade into allow.
19. **Protect against DoS:** validate format/size/signature before recording replay state; cap caches and cleanup rates.
20. **Enforce complete WebAuthn profiles:** challenge, credential signature, origin, RP ID, user verification, and transaction state.
21. **Do not rely on TLS for app anti-replay:** restrict 0-RTT on non-idempotent APIs and enforce business idempotency.
22. **Distinguish JWT access-token `jti`:** access tokens are normally multi-use; DPoP proof IDs and rotated refresh tokens follow different rules.
23. **Redact secrets and proofs from logs:** strip access/refresh/ID tokens, authorization codes, PKCE verifiers, and private keys.
24. **Never derive authorization from a nonce:** a fresh proof grants zero scopes, audiences, tenants, or object privileges.
25. **Enforce full token lifecycles:** issuer, audience, scope, expiry, revocation, and sender constraints remain mandatory per profile.
26. **Prepare crypto incident runbooks:** covering GCM nonce collision, ECDSA `k` leaks, signing-key compromise, and replay-store rollback.
27. **Run concurrency and chaos testing:** multi-node, multi-tab, snapshots, clock skew, state loss, duplicate callbacks, and traffic bursts.
28. **Monitor safe metrics:** collision/replay rates, cache lag, per-key nonce counts, and validation errors without raw nonces as labels.

## 28. References

- [NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): IV uniqueness, authenticated encryption, and GCM usage bounds.
- [RFC 5116 — An Interface and Algorithms for Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116): AEAD interfaces and nonce requirements.
- [RFC 6979 — Deterministic Usage of DSA and ECDSA](https://www.rfc-editor.org/rfc/rfc6979): per-signature ephemeral scalars and deterministic signing.
- [FIPS 186-5 — Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final): digital signatures and key/nonce security.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof `jti`, `iat`, `htm`, `htu`, `ath`, server nonces, and key binding.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC Authentication Request `nonce`, ID token verification, and response flows.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization request `state`, authorization codes, and access/refresh token lifecycles.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE `code_verifier`/`code_challenge` and code-interception protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT `jti`, `iat`, `exp`, and token claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation, key/algorithm trust, and cross-token confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token issuer/audience/type/claims validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat models, token theft/replay, and client/grant protections.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): `device_code`, `user_code`, polling, and single token exchange.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): access-token state checks and caller authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): refresh/access-token revocation.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): record-layer AEAD nonces and 0-RTT replay security considerations.
- [Web Authentication Level 3 — W3C Working Draft](https://www.w3.org/TR/webauthn-3/): RP challenges, authenticator assertions, and origin/RP ID verification.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication hardening, sessions, and related controls.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): cryptographic algorithms, keys, IVs, and implementation hygiene.
- [Java SE 17 — `SecureRandom` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): CSPRNG in Java.
- [Java SE 17 — `GCMParameterSpec` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html): GCM IV/tag parameter handling.

**Takeaway:** A nonce is not "any random string you can plug in anywhere." **AES-GCM** demands IVs that **never repeat under the same key**; **ECDSA** requires ephemeral secret `k` to be generated and protected strictly per scheme; **OIDC `nonce`** binds an ID token to an authorization transaction; **DPoP proof `jti`** paired with server nonces, timestamps, and signatures curtails replay **only when verifiers check them and retain state over the proper scope and window**; and **WebAuthn challenges** must pair with origin, RP ID, and signatures. Nonces never replace **PKCE, OAuth `state`, TLS, JWT issuer/audience/scope validation, revocation, or resource-level permissions**. Effective anti-replay binds cryptography to **the exact request, participant, context, and lifecycle**, verified under concurrency, restarts, and network partitions.
