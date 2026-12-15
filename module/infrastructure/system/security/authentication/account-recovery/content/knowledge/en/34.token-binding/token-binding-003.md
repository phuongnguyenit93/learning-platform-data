# Binding token to device

## 1. What problem does binding a token to a device solve?

A bearer recovery token allows whoever holds the token to exercise the permission it represents, provided other conditions remain valid. When a recovery link is copied from email, browser history, or a compromised channel, an attacker can try using it on another machine.

**Binding token to device** adds a condition: the server only accepts the token when the caller proves control over a previously bound key or context. In an asymmetric-key design, obtaining the token is not enough; the caller must also produce proof using the corresponding private key.

What needs to be described precisely is what the system is binding to:

- A cookie inside a browser profile.
- A key managed by an application installation.
- A registered WebAuthn credential.
- A key with hardware-backed attestation meeting a specific policy.

These objects are not synonymous with "the exact physical phone of the account owner." A key can be synced, backed up, or invoked remotely. A cookie can be copied. A client-sent `device_id` label does not by itself constitute proof of device possession.

In account recovery, device binding must achieve two goals at once:

1. Reduce the chance a token is used outside its authorized context.
2. Avoid forcing a user who lost their device to use that very lost device to recover.

Therefore, device binding is a protective condition on recovery authority—not a substitute for identity verification, token expiration, single-use semantics, or anti-abuse policies.

## 2. Distinguishing identifiers, risk signals, and proof of possession

| Mechanism | What does the server learn? | Limitations to understand |
| --- | --- | --- |
| `device_id` string in request | Client declares an identifier | Can be forged or copied if not paired with proof |
| User-Agent, OS type, screen resolution | Certain environment-provided attributes | Not secrets; insufficient for authentication |
| IP address | Network origin observed by the server | Can change on mobile networks, VPNs, or be shared by many users |
| Server-issued random cookie | Request holds a browser secret | Bearer-style protection; losing the cookie can break the binding |
| Signature from a bound key | Caller can use the corresponding private key | Does not prove account-owner identity or a single physical device |
| Credential and attestation meeting policy | Additional metadata on credential or key environment | Trust chain must be properly verified; attestation does not verify account owner by itself |

Do not enforce a rule that "IP and User-Agent must match token issuance" and call it cryptographic binding. These attributes can serve as risk signals, but must be distinguished from proof that someone holding only the token cannot produce.

For example, a user requests recovery on home Wi-Fi, then opens the email on the same phone over cellular data. An IP change does not prove the device changed. Conversely, an attacker on the same corporate network may share the victim's public IP.

A sound policy should clearly state:

```text
Mandatory conditions:
  Valid token and proof of the exact bound key.

Additional evaluation signals:
  New network, new browser, anomalous geography,
  attempt count, recovery history, and account state.
```

When risk signals worsen, the system can require additional verification or route to another flow. Do not silently drop the key-possession requirement just because browser attributes look familiar.

## 3. Two types of binding to keep distinct

### 3.1. Binding to an already trusted device or credential

The account already has a pre-registered key. A recovery token can only be used with proof from that key.

This fits cases where the user lost their password while still possessing an eligible authentication factor. However, if that device or credential itself is lost, this recovery path becomes unusable. The system needs an independent path with an appropriate level of verification.

Do not allow the client to replace `trusted_device_key_id` with a new key in the final request. A new key has no trust relationship with the account merely because the client labels it "my device."

### 3.2. Binding to the device executing a new recovery flow

A user can initiate recovery on a new device. The device generates a flow-scoped key; the server stores the public key and requires proof of possessing that key before proceeding.

Here, the new key only proves **client continuity within the same flow**. It does not verify the account owner. Independent recovery evidence still determines whether the flow is allowed to reset a password, remove MFA, or enroll a new passkey.

Example:

```text
New key K belongs to recovery flow F.
F has completed the evidence required by policy.
Token T is issued for account A, flow F, purpose P, and key K.

To use T:
  must present T;
  must prove ability to use K's private key;
  F must still be eligible to perform P.
```

If an attacker can open a flow themselves, bind their own key, and receive a token using just an email address, key binding alone does not prevent account takeover. The decisive factor remains how the flow is verified and authorized by the user.

## 4. Issuing tokens with server-managed binding info

An illustrative flow for a new device includes these steps:

1. Client generates a key pair in an appropriate storage environment.
2. Server creates a recovery flow and a short-lived challenge to verify key usage rights.
3. Client sends the public key along with proof answering the challenge.
4. Server verifies the key and proof, and records the binding on the flow.
5. Flow completes identity-verification proofs and approvals per policy.
6. Server issues a narrowly scoped token bound to the flow's stored key.

In a real product, some steps may reorder depending on the verification channel. The invariant is **never let the party merely presenting the token decide which key will be trusted to use that token**.

The server can store a record such as:

```json
{
  "token_record_id": "rt_601",
  "account_id": "account_148",
  "tenant_id": "tenant_032",
  "recovery_flow_id": "rf_492",
  "purpose": "CREATE_LIMITED_RECOVERY_GRANT",
  "binding_mode": "RECOVERY_CLIENT_KEY",
  "device_key_id": "key_825",
  "device_key_thumbprint": "<server-computed-thumbprint>",
  "binding_version": 1,
  "expires_at": "2026-11-23T09:10:00Z",
  "consumed_at": null,
  "revoked_at": null
}
```

This is illustrative server-side metadata, not the token sent to the user. The token secret must be stored using an appropriate protection mechanism, separate from the record identifier.

Bindings for account, tenant, flow, and purpose remain necessary. Two accounts might share a device or the same key in some designs; proof of a key does not by itself identify which account may be modified.

### 4.1. Do not trust client-declared thumbprints

The server must validate public key structure, allowed algorithms, and proof validity, then compute the key identifier itself according to the chosen rule.

If using a JWK thumbprint, compute it per the canonicalization rules of [RFC 7638](https://www.rfc-editor.org/rfc/rfc7638.html). Hashing arbitrary JSON strings directly easily produces different values for the same key due to property ordering or representation differences.

A thumbprint is a public key identifier, not a secret and not a signature. Presenting the right thumbprint without proof of using the private key must be rejected.

Do not allow request payloads to update `device_key_id`, `binding_version`, or active token bindings. If a key change is required, it must be a separately approved state transition, not a convenient client-editable metadata field.

### 4.2. Non-exportable keys do not automatically mean hardware keys

A browser or app can generate keys whose private key cannot be exported through normal APIs. That is a useful layer of protection, but the server should not rely solely on a `non_exportable=true` claim in the request to conclude the key resides in hardware.

If policy requires a specific level of protection, platform-appropriate attestation and verification mechanisms are needed. Without such proof, the accurate assurance statement is "the request proved ability to use key K," not "the request definitely originated from unique phone X."

## 5. Verifying proof when using a token

A valid signature over a fixed string like `"recover-account"` is not enough. That proof can be copied and replayed on another request.

The design needs to tie the proof to:

- An appropriate server-issued challenge or nonce.
- The recovery flow and current binding version.
- The exact token or a challenge permanently linked to the token by the server.
- The exact permitted operation.
- Expiration and anti-replay conditions.

[DPoP in RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html) is a standard example for binding OAuth tokens to a sender's key. It is not an account recovery protocol. If a product uses OAuth with DPoP, it should implement the standard completely; do not rename a custom signature as DPoP.

For a custom recovery flow, the section below describes data and transaction relationships, not a new signature format to copy into production. Cryptographic verification must use appropriate protocols and libraries.

### 5.1. Challenges must be bound to server-side context

Suppose the operation is exchanging a token for a limited recovery grant. The server issues a challenge and stores:

```text
challenge_id        = ch_214
recovery_flow_id    = rf_492
token_record_id    = rt_601
device_key_id      = key_825
binding_version    = 1
authorized_action  = CREATE_LIMITED_RECOVERY_GRANT
expires_at         = server-side expiration timestamp
used_at            = unused
```

The client must not alter the challenge's meaning by sending a different `account_id` or `authorized_action` in the request. The server takes the relationships from the stored record and checks them against the current execution path.

If using WebAuthn, the challenge goes through WebAuthn assertion verification; if using another proof mechanism, all checks required by that mechanism must be performed. Do not verify a signature over arbitrarily reconstructed data while skipping the protocol's contextual fields.

For operations involving sensitive business data, clarify exactly which data the proof authorizes. For instance, authorizing grant creation to reset a password must not equate to authorizing a change of the recovery email address. Do not assume every proof signature protects the entire HTTP body.

### 5.2. Processing flow and atomic consumption

```text
Receive token and proof with size/format limits.
Look up token while protecting the secret per design.
Fetch public key from the server-stored binding.
Verify proof per allowed protocol and algorithm.

BEGIN
  Lock or version-check the flow, token, and challenge.
  Re-verify the verified key_id and binding_version.
  Check account, tenant, purpose, expiration, and revocation.
  Check flow still meets mandatory recovery conditions.
  Check challenge matches context, is unexpired, and unused.

  Mark challenge used via conditional update.
  Consume token via conditional update.
  Create limited recovery grant, bound to the same key.
  Write audit and outbox if applicable.
COMMIT
```

Mandatory updates must succeed together. If the challenge was already used, the token expired, or the binding version changed, do not create the grant only to discover the error later.

Signature verification may happen before the transaction to shorten lock duration. When doing so, inside the transaction the system must still re-verify that the binding used for verification has not been replaced or revoked.

Single-use challenges in this model must be controlled via state shared across instances. Storing `used=true` solely in each server's local memory does not prevent a request from being replayed to another node.

Similarly, binding does not replace token single-use. The same private key can sign multiple valid requests; the server must still prevent a token from producing multiple recovery outcomes.

## 6. Using WebAuthn or passkeys requires understanding the exact assurance level

If using a registered WebAuthn credential, the server must verify the assertion per the protocol, including challenge, allowed origin, RP ID, signature, and matching credential; user verification must be checked if policy requires it. Do not merely check that the response contains a familiar `credentialId`.

Passkeys can be backed up or synced. WebAuthn distinguishes credentials by backup eligibility and backup state; thus the same credential does not always mean the same physical device. See [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

Accordingly, choose phrasing and policy carefully:

| Product goal | What must be defined upfront |
| --- | --- |
| Only require caller to still control the bound credential | Which credentials are accepted and how revocation status is checked |
| Require a user-interactive step | Which mechanism truly provides interaction and what conditions the server verifies |
| Require verifying the person using the authenticator | User verification policy and fallback when unmet |
| Require a key not synced to another device | Evidence and policy on credential properties, key environment, and trust level |
| Require proving legitimate account owner | Identity proofs of the recovery flow beyond credential usage rights |

A newly created credential during recovery does not automatically become a trusted login passkey. Enrolling a long-term authentication factor must be a separately authorized action after the flow meets the corresponding conditions.

Likewise, verifying the user on the device does not automatically prove they consented to every account change. UI and challenges must be tied to the action being performed, rather than using one generic interaction to grant unlimited authority.

## 7. Old device is lost or user opens email on another machine

### 7.1. Losing the bound device

Suppose token T is bound to key K on a lost phone. The user still has the token but no longer has a way to use K.

The safe handling is:

1. Do not accept the token without proof merely to help the user proceed.
2. Allow starting another recovery flow with appropriate verification.
3. Define how to invalidate the old flow or token according to policy and available evidence.
4. Only issue a new token bound to a new key after the new flow's conditions are met.
5. Record the change and notify via an appropriate channel.

Do not design a `rebind(token, newPublicKey)` endpoint requiring only the old token. That endpoint allows whoever obtains the token to transfer the binding to their own key.

If key switching within the same flow is allowed, it needs an explicitly approved protocol: proving the old key if still usable, or re-performing the required level of recovery verification. Changing it must invalidate obsolete challenges and temporary grants; do not leave both old and new keys usable unintentionally.

Escalating to manual support is also not an exception to skip verification. Support staff must have workflows, authorization, and audits for decisions that change recovery context.

### 7.2. Email opened on another device

For example, a user starts recovery on a laptop, then clicks the email link on a phone. The token is bound to the laptop's key, so the phone cannot directly execute the final action.

One UX approach is guiding the user back to the original browser to enter a confirmation code, or using a purpose-built cross-device confirmation mechanism. When a relay mechanism exists:

- Confirm only the exact pending flow and key, with a short lifetime.
- Show the user the action they are authorizing.
- Prevent the code or link from being used to mistakenly approve an attacker-initiated flow.
- Do not automatically register the phone as a long-term trusted device.
- Do not fall back to bearer mode for the token when the key is missing.

Do not treat someone clicking an email as consent to bind the account to whatever key is waiting. If an attacker creates a flow first and convinces the victim to confirm it, the system can still be compromised even when all cryptographic proofs are valid.

### 7.3. Clearing browser data or reinstalling the app

Temporary keys can vanish when users clear data, switch browser profiles, reinstall apps, or reset devices. Not every key loss should be treated as an attack, yet convenience cannot be an excuse to drop binding.

The product should clearly communicate scope: "Complete this step in the browser where you started recovery" or guide restarting. On shared devices, avoid leaving lingering recovery authority in a profile that another person continues using.

## 8. Threats that binding does not solve on its own

| Scenario | How does key binding help? | Controls still needed |
| --- | --- | --- |
| Only the token is copied to another machine | Blocks token use without ability to use the bound key | Short-lived, single-use tokens; anti-leakage and anti-guessing |
| Both token and private key are compromised | Binding layer no longer separates two secrets | Revocation, key store protection, investigation, and scope limits |
| Malware can ask the key to sign right on the client | Action may proceed without exporting private key | Client protection, signing scope limits, and proper confirmation |
| Attacker creates own flow and binds own key | Proves the attacker's own key | Identity verification and protection against mistaken flow approval |
| Email account is compromised | Does not restore trust in email | Independent evidence policy when risk warrants |
| Proxy or instance skips binding check | Token can be accepted through the weaker path | Enforce identical policy on all consumption paths |

RFC 9449 also notes the limitation when untrusted code runs in the client context: a non-exportable key can still be instructed to generate proofs locally. Thus binding does not replace XSS prevention and client-side code protection. [RFC 9449, Section 11.4](https://www.rfc-editor.org/rfc/rfc9449.html#section-11.4).

Fallback paths must also be audited by design: legacy API versions, old apps, or support tasks must not accept the same token without proof. If a client does not support the mandatory mechanism, it must transition to another permitted flow rather than silently downgrading.

If the challenge-checking or revocation-status infrastructure is down, the binding condition cannot be assumed satisfied. For sensitive operations, return a retryable error or pause the flow per policy instead of accepting the token as bearer.

## 9. Key lifecycle management and operational data

Keys dedicated to a recovery flow should share the flow's lifecycle. Do not silently turn temporary keys into long-term tracking identifiers.

When a flow ends, is revoked, or expires:

- Invalidate associated tokens, challenges, and grants in their proper states.
- Retain necessary audits per retention policy.
- Delete temporary material or terminate usage rights when no longer needed.
- Only retain long-term login or device keys if an independently authorized enrollment workflow occurred.

Audits may include flow ID, token record ID, key ID, binding version, outcome, and internal error category. Do not log raw tokens, private keys, cookies, recovery grants, or full replayable proofs. Public keys and thumbprints can also enable activity correlation, so access rights and usage purposes must be restricted.

External messages should guide the user without unnecessarily disclosing account or registered device details. Distinguishing internal errors like `BOUND_KEY_MISMATCH`, `CHALLENGE_EXPIRED`, and `FLOW_REVOKED` aids operations; exposing all of those classifications to every caller is not necessary.

## 10. Example authorization decisions

Suppose token T belongs to flow F of account A, with the purpose of creating a recovery grant and bound to key K:

| Request | Decision | Reason |
| --- | --- | --- |
| Has T, no proof | Reject | Key-possession condition unmet |
| Has T, valid proof from another key K2 | Reject | Valid signature but wrong binding |
| Has T, proof from K, but challenge from another flow | Reject | Wrong authorized context |
| Has T, proof from K, valid challenge, but F revoked | Reject | Binding does not override revocation decision |
| Has T, proof from K, flow eligible, token unused | Can allow and consume atomically | All mandatory conditions satisfied |
| Resubmitted after a successful attempt | Do not create another grant | Binding does not waive single-use |

The value of binding lies in the server verifying a pre-authorized relationship: **this token, this account, this flow, this purpose, and this key**. The recovery experience should allow establishing a new relationship when an old device is lost, but only through a new verification decision with sufficient assurance.
