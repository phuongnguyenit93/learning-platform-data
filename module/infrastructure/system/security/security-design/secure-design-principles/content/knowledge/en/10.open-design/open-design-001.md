# What Is Open Design?

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **open design** principle in secure system design and its relationship to Kerckhoffs's principle.
2. Distinguish between **disclosing a protection mechanism** and **exposing secret keys, sensitive data, or information that could enable direct attacks**.
3. Identify designs that rely on an attacker not knowing URLs, token formats, source code, or custom-made algorithms.
4. Apply open design together with **least privilege, secure defaults, defense in depth, and fail secure** when evaluating trust boundaries.
5. Define review criteria and test under the assumption that "the attacker knows the design" for APIs, authentication mechanisms, and service-to-service integrations.

## 1. The Core Meaning of Open Design

**Open design** is a security design principle stating that **the security of a mechanism must not depend on hiding how that mechanism works**. Someone may know the authentication model, data flows, protocols, algorithms, where permission checks occur, and how the system handles errors, yet still be **unable** to perform unauthorized actions without the appropriate identity, permissions, or cryptographic material.

This does not mean every implementation must publish its source code. Open design is a requirement on the system's **security assumptions**: if one day architecture documentation, application code, or message formats become known, the primary security controls must remain effective.

For example:

- An administrative API is secure because it **authenticates the caller and checks administrative permissions on every operation**, not because the route has a hard-to-guess name.
- A webhook signature is secure because it uses a **cryptographic algorithm that has been analyzed and secret keys that are properly managed**, not because two parties invented a character-reversal scheme that other partners do not know.
- A report export feature is secure because it verifies the **user, tenant, and data permissions**, not because the download URL has not been added to a menu.
- A database is protected by **network controls, identity, privileges, and access policies**, not merely because outsiders do not know the server address.

A useful thought experiment:

> **If an attacker reads full documentation describing the protection mechanism—but lacks valid secret keys, permissions, or sessions—can they bypass the control?**

If the answer is "yes, simply by knowing how it works," the design likely relies on **security through obscurity**.

## 2. Open Design Does Not Mean Making Everything Public

A common misconception is that practicing open design requires putting source code, internal network diagrams, passwords, or private keys on the Internet. That is **incorrect**.

We need to distinguish:

| Information Category | Can It Be Published or Widely Reviewed? | What Must Be Kept Confidential / Controlled |
|---|---|---|
| **Algorithms and protocols** | Methods, algorithms, formats, and verification rules can be published for expert review. | Do not use secrecy of the algorithm as the primary layer of protection. |
| **Authorization model** | Roles, allow/deny conditions, and evaluation rules can be described. | Actual privilege assignments, personal data, or sensitive configurations are provided only on a need-to-know basis. |
| **Source code** | Can be open-source, internally reviewed, or independently audited; it does not have to be public. | Secrets, credentials, signing keys, user data, and sensitive operational details must not be embedded in code. |
| **API documentation** | Contracts, errors, authentication methods, and limits can be described for partners. | Real data, tokens, keys, access rights, and internal details not needed for integration. |
| **Architecture diagrams** | Should be clear enough for reviewing trust boundaries and authorization flows. | Private IPs, infrastructure control details, and specifics that could increase risk must be distributed based on authorization. |
| **Cryptographic keys** | Algorithm, key length, key management procedures, and appropriate public keys can be published. | Private keys, shared secrets, secret seeds, recovery keys, and credentials. |
| **Vulnerability disclosures** | Have a policy for reporting, remediation, impact verification, and coordinated disclosure. | Do not disclose unpatched exploit details in a way that creates unnecessary risk. |

**Explaining how a lock is built is different from handing over the key.** Open design requires that a design does not become weak just because others understand the locking mechanism; it does not require revealing the key.

### Distinguishing Legitimate Secrets from Dangerous Secrets

- **Legitimate secrets:** passwords, private keys, session tokens, random seeds, personal data, and certain operational configuration details. They require dedicated issuance, privilege scoping, rotation, revocation, and protection mechanisms.
- **Dangerous secrets when used as the sole condition:** administrative URL names, custom token formats, rules like "anyone who knows the special header name is an admin," hidden strings in client applications, or field ordering when computing a signature.

Keeping an endpoint unpublicized may reduce opportunistic scanning, but **it must not be counted as an authentication or authorization mechanism**.

## 3. Relationship to Kerckhoffs's Principle

In cryptography, **Kerckhoffs's principle** emphasizes that a cryptographic system should remain secure even if everything about the system, except the secret key, is public knowledge. Open design extends this mindset to **system protection mechanisms**: authentication, authorization, access control, administrative workflows, and attack surface reduction must not rely solely on hiding how they operate.

For example, when using HMAC-SHA-256 to authenticate messages:

- How HMAC is computed and the SHA-256 algorithm **do not need to be secret**.
- Both sender and receiver must protect the **HMAC key** and clearly define which message bytes are signed.
- The receiver must verify the signature, sender identity, validity window, permission to perform the action, and replay risk.
- When a key is exposed, **you cannot hope the algorithm stays secret**; you must revoke and rotate the key and investigate the impact.

The key idea is to **separate what may be publicly reviewed from the factors designed to remain secret**. A custom algorithm may look hard to guess, but if exposing the rule immediately breaks security, it fails this objective.

## 4. Identifying Security Through Obscurity

Not every information-restriction measure is useless. Risk arises when the design team treats that concealment as **sufficient protection**.

| Design or Statement | Problem | Open Design Remediation |
|---|---|---|
| "Nobody knows the `/private-admin-9f8c` path." | Outsiders can probe for it or discover it via logs, JavaScript, history, docs, or referrer headers. | Strong authentication, admin authorization, network restrictions, and auditing; disable the route if unneeded. |
| "The API is only called by the mobile app, so permission checks aren't needed." | Clients can be analyzed, modified, or bypassed with direct HTTP requests. | The API must verify identity and per-resource permissions on the server. |
| "JWTs are Base64-encoded so users can't read them." | Base64 is an encoding format, not encryption; JWT payloads are typically readable. | Do not put secrets in payloads; verify signature/algorithm, issuer, audience, expiry, and permissions. |
| "Our encryption algorithm is unpublished." | Its strength is unproven; a design flaw can persist undetected. | Use standard, peer-reviewed cryptography and actively maintained libraries. |
| "Just hide the Export button in the UI." | The underlying route can still be called directly. | Enforce permissions and data scope at the API/worker/storage layers; do not register disabled features. |
| "The DB port isn't in the docs, so it's safe." | Services can still be discovered or reached from a compromised network. | Do not expose unnecessary ports, enforce least-privilege DB roles, and restrict connectivity. |
| "Only someone who knows the special header name can approve." | Headers can be copied, leaked, or guessed; they are not trustworthy identities. | Bind approval authority to a verified session/identity and authoritative policy. |

**Renaming routes or hiding information can still serve as an auxiliary measure** to reduce noise or keep the user experience clean. However, during a risk assessment, strip away the assumption that "nobody knows the path" and verify whether the essential control still holds.

## 5. How Does Open Design Apply to Architecture?

A design can publicly describe its mechanisms while still enforcing proper boundaries:

```mermaid
flowchart LR
    U["Untrusted client"] -->|"Request with token"| G["Gateway: traffic filtering"]
    G --> A["API: identity and resource-level authorization"]
    A -->|"Permission/tenant-scoped query"| D[("DB: restricted roles and data policies")]
    A -->|"Job with verified context"| Q[("Queue")]
    Q --> W["Worker: dedicated identity and scope checks"]
    W --> S[("Private object storage")]
    K["Secret manager / identity provider"] -. "Scoped credential issuance" .-> A
    K -. "Scoped credential issuance" .-> W
```

Key trust boundaries:

1. **Client → Gateway:** the client is untrusted; knowing paths, schemas, and algorithms does not allow impersonating another user.
2. **Gateway → API:** the API must not blindly trust a user/tenant header supplied by the client; there must be a mechanism to attest the identity source and enforce authorization at the point of action.
3. **API → DB:** end users and the application's DB account have different privileges; data access permissions must be bound in the API and may be reinforced by DB policies.
4. **API → Queue → Worker:** messages may be duplicated or originate from an untrusted source; the worker must verify job scope and ensure it cannot read another tenant's data.
5. **Workload → Secret manager:** understanding how credentials are issued does not grant permission to read credentials; the system must enforce access control by identity and purpose.

A design achieves open design when **even someone who knows the diagram above cannot gain unauthorized access** without the corresponding identity, permissions, or secrets. A diagram does not replace testing; it is a tool to identify where checks must occur.

### Do Not Confuse Open Design with a Single Mechanism

Open design does not, by itself:

- Prevent implementation bugs, misconfigurations, or zero-day vulnerabilities.
- Prove that a cryptographic library is used correctly.
- Replace authorization, authentication, encryption, rate limiting, auditing, and input-source validation.
- Guarantee that open-source code is always secure or closed-source code is always insecure.

Open design is a **way of framing assumptions** so that exposures like "someone knows the algorithm" or "the URL leaked" do not become sufficient to bypass all defenses.

## 6. End-to-End Example: Webhook Verification with a Public Specification

An e-commerce platform receives webhooks from partners when payment statuses change. Design requirements:

- Partners can know the **exact specification** for signing and verifying messages.
- An attacker who knows that specification still cannot forge an accepted message without the key.
- Knowing partner A's secret must not grant the ability to impersonate partner B.
- Tampered signed messages must be rejected.
- Replayed old messages must be detected and controlled.
- The receiving service must verify **permissions over the transaction, tenant, and business state** before updating data.

### Weak Mechanism: Custom "Secret Signature"

An insecure approach:

```python
# ANTI-PATTERN: do not use in production.
def weak_signature(body: str) -> str:
    return str(sum(ord(ch) for ch in body) % 10000)
```

This value uses no secret, collides easily, and can be computed by anyone. Even if developers hide the algorithm, once the algorithm becomes known, anyone can forge a "signature." Even adding a secret string into the sum does not turn an ad-hoc construction into a secure authentication mechanism.

### Design Following Open Design

Suppose both parties agree on a public specification:

| Component | Rule |
|---|---|
| Algorithm | HMAC-SHA-256, widely used and analyzed |
| Key | Strong shared secret, provisioned individually per partner over a trusted channel, stored in a secret manager |
| Signed data | Domain separator string, timestamp, event ID, and **exact body bytes** |
| Invalid signature handling | Reject before causing any business side effects |
| Time window | E.g., 5 minutes, per policy and acceptable clock skew |
| Replay protection | Store verified event IDs or nonces using an atomic storage mechanism with an appropriate retention window |
| Business authorization | Partner may only act on authorized tenants, transactions, and event types |
| Key rotation | Defined rotation/revocation workflow and key mapping bound to partner identity |

**A public specification does not expose the key.** Details about the algorithm, signature format, time window, and permission checks can be tested, reviewed, and scrutinized by partners without weakening authentication guarantees.

## 7. Technical Illustration: HMAC with a Well-Defined Mechanism

This example uses Python's standard library to illustrate the signing/verification method. This code is **only the cryptographic verification core**; it does not include the HTTP server, secret lookup, partner authorization checks, or replay store.

```python
import hashlib
import hmac
import re


def signed_bytes(timestamp: str, event_id: str, raw_body: bytes) -> bytes:
    # This protocol explicitly specifies byte ordering, domain separator, and encoding.
    return (
        b"webhook-v1\n"
        + timestamp.encode("ascii")
        + b"\n"
        + event_id.encode("ascii")
        + b"\n"
        + raw_body
    )


def sign_webhook(
    key: bytes,
    timestamp: str,
    event_id: str,
    raw_body: bytes,
) -> str:
    return hmac.new(
        key, signed_bytes(timestamp, event_id, raw_body), hashlib.sha256
    ).hexdigest()


def verify_webhook(
    *,
    key: bytes,
    timestamp: str,
    event_id: str,
    raw_body: bytes,
    signature_hex: str,
    current_unix_time: int,
) -> bool:
    # Only accept the published timestamp/ID formats.
    if re.fullmatch(r"[0-9]{1,12}", timestamp) is None:
        return False
    if re.fullmatch(r"[A-Za-z0-9._-]{1,128}", event_id) is None:
        return False
    if re.fullmatch(r"[0-9A-Fa-f]{64}", signature_hex) is None:
        return False

    issued_at = int(timestamp)
    if abs(current_unix_time - issued_at) > 300:
        return False

    expected = sign_webhook(key, timestamp, event_id, raw_body)
    return hmac.compare_digest(expected, signature_hex.lower())
```

Example behavior checks that do not depend on hiding the algorithm:

```python
# Test data and test key; DO NOT use example keys in production.
test_key = bytes(range(32))
timestamp = "1800000000"
event_id = "evt-100"
body = b'{"order_id":"o-42","status":"paid"}'
now = 1800000020

signature = sign_webhook(test_key, timestamp, event_id, body)

assert verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=body,
    signature_hex=signature,
    current_unix_time=now,
)

# Modifying the body while keeping the old signature => must reject.
assert not verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=b'{"order_id":"o-42","status":"refunded"}',
    signature_hex=signature,
    current_unix_time=now,
)

# Valid signature but outside the time window => must reject.
assert not verify_webhook(
    key=test_key,
    timestamp=timestamp,
    event_id=event_id,
    raw_body=body,
    signature_hex=signature,
    current_unix_time=1800000500,
)
```

In a real system:

1. Read the **raw request body** with the exact bytes signed by the sender; do not parse JSON and re-serialize it with a different field order to compute HMAC.
2. Fetch the secret for the specified partner identity to select the key; **the partner ID header used for key lookup does not prove identity on its own**. Only accept that partner after the signature validates.
3. Do not accept a signing algorithm from a client-controlled header in a way that enables **algorithm downgrade**; valid algorithms are fixed by protocol version.
4. After verifying signature and timestamp, **check for replay** using the event ID/nonce in an atomic store. If the replay store is unavailable and replay protection is mandatory, fail closed.
5. Even with a valid signature, verify the partner's authorization for the **tenant, order ID, event type, and valid state transition**. HMAC proves the message came from someone holding the key; it does not automatically grant all business permissions.
6. Enforce body size limits, rate limits, and processing timeouts; write appropriate audit logs, but **never log shared secrets or raw credentials**.
7. Maintain a key rotation procedure with controlled transition and revocation of old keys; when a key is compromised, assume attackers can forge valid messages.

This combines **open design**, **least privilege**, and **defense in depth**: clearly documenting the mechanism does not break security because authority is bound to keys, identities, and data scope, with checks across multiple layers.

## 8. Threat Analysis Assuming the Design Is Known

During review, assume the tester has full documentation of URLs, message formats, header structures, processing flows, and policies. They **do not have** real keys or valid permissions; the goal is to see whether the mechanism relies on any unmanaged secrets.

| Scenario | Attacker Assumption | Invariant to Uphold |
|---|---|---|
| Knows admin endpoint | Knows exact URL/method/schema of the route | Cannot perform administrative actions without identity and permissions. |
| Knows token format | Can read token claims or structure | Cannot alter role/tenant and have the token accepted without a valid signature. |
| Knows webhook signing algorithm | Implements HMAC from the specification | Cannot produce a valid signature without the corresponding partner key. |
| Copies a valid webhook | Captures a signed request under test conditions | Cannot replay past time/event ID rules to cause duplicate side effects. |
| Knows bucket/object key name | Has an observed or guessed URL or filename | Cannot read data without permissions or a valid signed URL. |
| Knows network diagram | Knows database ports and general segmentation layout | Cannot connect from outside allowed networks or access data without DB identity/privileges. |
| Reads client application code | Sees routes, algorithms, and bundled values | No server private keys/shared secrets in the client; backend still checks permissions. |
| Holds a low-privilege account | Knows authorization policies and endpoints | Cannot read other tenants, self-grant roles, or trigger unauthorized side effects. |

**Testing principle:** never use "they won't think of calling this path" as a PASS criterion. If a boundary can be bypassed simply by knowing how the mechanism works, the design must change.

## 9. Combining Open Design with Other Secure Design Principles

| Principle | How They Work Together |
|---|---|
| **Secure defaults** | Sensitive endpoints/features are disabled unless explicitly permitted; missing configuration does not default to "allow." |
| **Least privilege** | Someone who knows the protocol can only perform actions within their granted permissions; service accounts only access required resources. |
| **Defense in depth** | Even if the gateway or WAF fails, the API/DB still enforces authentication, authorization, and data isolation. |
| **Fail secure** | If signature, token, policy, or key verification fails, deny the sensitive operation—never fall back to an easily guessed secret "backup mode." |
| **Separation of duties** | The approval workflow can be public, yet the requester cannot self-approve because controls bind to real identities and transaction state. |
| **Attack surface reduction** | Do not create extra routes, listeners, accounts, or permissions merely to support hidden mechanisms; remove unneeded components and verify after changes. |

With open design, knowing the control rules does not grant anyone the **ability to change the rules**. Permissions to modify IAM, the policy engine, gateway configuration, keys, and audit systems must be protected, because someone could bypass the mechanism by altering the mechanism itself.

## 10. Code Review and Testing Under the "Public Design" Assumption

### 10.1. Mandatory Review Questions

For each access control or cryptographic mechanism:

1. **What does the protection rely on?** Keys, tokens, identity, per-resource permissions, policies, or only hidden paths/algorithms?
2. **Which information must stay secret?** Who issues it, who can read it, where is it stored, and how is it rotated and revoked?
3. **What happens if all formats, schemas, client code, and diagrams are exposed?** Which controls remain effective?
4. **What bypass paths exist?** Do internal APIs, workers, queues, admin ports, object storage, or backups enforce equivalent protection?
5. **How do dependency failures behave?** If the key store, policy engine, or identity provider fails, does the system allow access or fall back to a sample secret?
6. **Were appropriate standards and libraries chosen?** Does a custom algorithm offer any real benefit over analyzed, maintained, and tested standards?
7. **Who can modify policies?** Can one account edit policies, mint credentials, and disable auditing on its own?

### 10.2. Illustrative Test Matrix

| ID | Test Action in Authorized Environment | Expected Outcome |
|---|---|---|
| O01 | Call admin endpoint knowing the exact URL without a valid session | Denied; no side effects created. |
| O02 | Modify `role` or `tenant` claim of a token without signing capability | Token rejected; no privilege escalation. |
| O03 | Sign webhook with a different key while knowing the algorithm | Rejected. |
| O04 | Modify one byte of the body after signing | Invalid signature; transaction not updated. |
| O05 | Resend a valid already-processed webhook | Does not create duplicate side effects against policy; replay control evidence present. |
| O06 | Send a valid webhook from partner A for a tenant B transaction outside its scope | Rejected despite valid HMAC. |
| O07 | Secret manager unreadable or configuration missing | Does not fall back to a shared/sample key; failure observed safely. |
| O08 | Call backend directly bypassing the gateway | Backend still checks identity and permissions, or network path is blocked. |
| O09 | Attempt to read an object using a known key without permission | Denied; object name is not treated as the sole secret. |
| O10 | Revoke secret/role and retry at the policy-defined cutoff | Old permission/key is no longer accepted. |
| O11 | Send a low-privilege account to another role's endpoint or message | Does not execute out-of-scope functionality. |
| O12 | Policy check tool returns malformed data or times out | Not interpreted as `allow`. |

For test O01, a `403` response is evidence that the request was rejected, but you must also inspect **the DB, queue, and logs** to prove no action was initiated beforehand. For O05, the HMAC signature remains valid when replaying the same payload; the test only passes when replay protection is implemented with appropriate evidence.

### 10.3. Testing Substitutability of Implementation Details

A good architecture question is: "If we swap libraries while still following the published protocol, can both sides interoperate?" If yes, the mechanism generally relies less on hidden quirks of a specific implementation.

For example, both sides can build **test vectors** for HMAC using dummy keys and payloads. This catches encoding, canonicalization, or cross-language differences without disclosing real keys. Still, protocol compatibility does **not** automatically prove overall security; key management, authorization, replay protection, and logging must still be evaluated.

## 11. Benefits, Limitations, and Trade-Offs

| Impact | Benefit When Applied Properly | Trade-Offs to Manage |
|---|---|---|
| **Security review** | Others can evaluate the model, spot missing assumptions, and suggest improvements. | Requires accurate, up-to-date documentation; review does not replace testing. |
| **Interoperability** | Partners can implement the protocol from a clear specification. | Requires managing versioning, encoding, algorithms, and compatibility. |
| **Maintenance and tech changes** | Less reliance on hidden "tricks" known to a single person or product. | Must test libraries, configurations, and key rotation during upgrades. |
| **Incident response** | Clear knowledge of mechanisms aids investigation of bypass paths and blast radius. | Operational docs and sensitive details still require appropriate access control. |
| **Risk control** | Forces security validation under the assumption adversaries understand how the system works. | Does not eliminate all bugs, insider collusion, or key theft. |

**Open source and open design are not synonymous.** An open-source project can implement controls incorrectly; a closed-source product can use independently evaluated protocols and security mechanisms. What matters is **whether the design depends on mechanism secrecy, how secrets are managed, and the evidence protecting trust boundaries**.

## 12. Practice Scenario: Report Download API with a "Secret" Path

A SaaS platform provides revenue reports for multiple tenants. Initial design:

- `POST /api/reports` creates reports and requires authentication.
- After export completes, the system returns a download path `/downloads/private-<random>`.
- To "reduce unauthorized access," the download endpoint **does not check sessions**, checking only for the hard-to-guess path.
- The worker stores files in a public bucket, though with long random object names.
- Some logs contain full download URLs and are forwarded to multiple monitoring systems.
- Revoking a user's permissions does not invalidate previously issued URLs.

**Question:** Which protection layers rely on keeping the URL secret? What happens if the path appears in logs, browsers, notifications, or is sent to the wrong recipient?

### Analysis

A URL with sufficient entropy and a short lifetime can be designed as a **bearer capability** (whoever holds the URL holds the scoped permission it represents). However, when choosing that model, **the URL itself is a credential**: it must be protected like a secret, with strict scope, expiration, revocation capability, and controls against appearing in logs/referrers. An arbitrary, non-expiring path in a public bucket must never be treated as a secure authorization mechanism simply because it is hard to guess.

If the product requires the current user to still hold permission when downloading a report, a better approach is to **verify identity and permissions at download time**, or use a short-lived, tightly scoped signed URL issued after authorization checks with a clear revocation strategy. Choose based on business requirements, re-authorization needs, and data sensitivity.

| Weakness | Architectural Change | Verification |
|---|---|---|
| Download endpoint lacks permission check | Authenticate and authorize per report/tenant at download grant; consider re-checking at access time. | Unauthorized users who know the URL still cannot download if policy requires authentication. |
| Public bucket | Switch to private storage; allow access only to authorized services/accounts. | Direct object access without credentials is denied. |
| Indefinite URL lifetime | If using signed URLs, enforce time and resource limits per revocation policy. | Expired or out-of-scope URLs are invalid. |
| URL leaked via logs | Do not log tokens/signatures or full credentialed URLs; govern logging and observability. | Logs/traces contain no secrets in success or failure cases. |
| Permissions revoked after URL issuance | Define the download-time permission model and link-invalidation capability clearly. | Test permission changes before and after URL issuance and observe policy compliance. |
| File created before authorization check | Check permissions before causing side effects; workers execute only authorized jobs. | Unauthorized requests create no reports, messages, or new URLs. |

**Key point:** if the system intentionally uses capability URLs, the secret is a **token with managed randomness, scope, and lifetime**, not hiding the URL generation algorithm or path structure. Testing must assume others know the URL format and evaluate what happens if the credential leaks.

## 13. Architecture Decision Record (ADR) Template

> **ADR-SEC-OPEN-01 — Authentication and Authorization Mechanisms Do Not Depend on Format Secrecy**
>
> **Context:** The system integrates partner webhooks and generates report download links. Proposals were made to use custom signing algorithms and hard-to-guess routes instead of standard verification mechanisms.
>
> **Goal:** Mechanisms maintain security invariants even when protocols, URLs, signing logic, and general architecture are known; only keys and valid credentials are secret material.
>
> **Options:** (A) Keep internal algorithm and hidden paths; (B) Use analyzed protocols, per-entity credentials, and object-level access control; (C) Combine hard-to-guess paths with standard controls.
>
> **Decision:** Choose B as the primary control; if hard-to-guess paths are used, they serve only as a secondary layer or a bearer capability with explicit scope, lifetime, and revocation. All sensitive operations enforce identity, action, and resource checks at the appropriate enforcement points.
>
> **Rationale:** Reduces reliance on easily leaked secrets, enables review and testing, and supports key rotation and revocation.
>
> **Trade-offs:** Requires a secret manager, protocol versioning, replay controls, and multi-boundary authorization checks; increases initial design effort while making guarantees explicit.
>
> **Residual risks:** Key compromise, misconfiguration, incomplete policies, signature implementation bugs, internal bypass routes, or replayed tokens. Requires defense in depth and periodic testing.
>
> **Acceptance criteria:** Relevant tests O01–O12 pass with evidence; missing keys/policies fail closed; no real secrets in code, clients, or logs; file and data permissions are verified within scope.

## 14. Open Design Checklist

Before approving a design or release:

- [ ] Authentication, authorization, data protection, and trust assumptions are clearly described without relying on URL names, headers, or hidden algorithms.
- [ ] You have asked: "If design docs, client code, and diagrams are known, what prevents unauthorized access?"
- [ ] Protection algorithms and protocols follow standards and appropriate reviewability; avoid custom cryptography.
- [ ] **Which secrets truly must remain confidential**, along with owners, issuance sources, lifetimes, read permissions, and revocation processes, are explicitly defined.
- [ ] No private keys, shared secrets, or server credentials are embedded in public code, clients, images, or logs.
- [ ] All active endpoints and operations enforce authentication, action/resource authorization, and fail-secure error handling.
- [ ] Hiding UI menus, gateway blocks, or hard-to-guess IPs are not treated as sufficient to protect backends and internal paths.
- [ ] Policies are enforced at workers, queues, databases, object storage, or wherever side effects occur when required.
- [ ] If using capability URLs or tokens (*bearer capabilities*), scope, entropy, expiration, exposure surfaces, and revocation are explicitly designed.
- [ ] Signed messages verify exact bytes, key provenance, algorithm, timestamps, replay protection, and business authorization.
- [ ] Tests assume the tester knows paths, schemas, token formats, algorithms, and diagrams.
- [ ] Missing credentials, policy errors/timeouts, forged tokens, replays, cross-tenant access, and revoked permissions have been tested.
- [ ] Independent review, runtime test evidence, and an ADR covering trade-offs, residual risks, and owners exist.
- [ ] After changing algorithms, routes, policies, or dependencies, documentation, tests, and misconfiguration detection are updated.

**Conclusion:** Open design does not require exposing all system information. It requires **not using secrecy of the design as the foundation of security**. Build mechanisms that others can understand and evaluate, while only principals with valid credentials and permissions can perform actions. Combining this principle with secure defaults, least privilege, defense in depth, and fail secure yields architectures far less dependent on fragile assumptions like "nobody will guess this path."
