# Trust Anchors and Roots of Trust

## Learning Objectives

After this lesson, you can:

1. Define **trust anchor** and **root of trust**, distinguishing them from self-signed certificates, CAs, KMS root keys, and administrative accounts.
2. Describe how systems establish initial trust (*trust bootstrap*) prior to verifying TLS, configuration signatures, boot chains, and workload identities.
3. Explain why a valid signature chain is **insufficient**: scope, key purpose, audience, destination name, version, time, and authorization policy are still required.
4. Design trust paths from issuance source, distribution channel, and verifier to enforcement point with **least privilege, defense in depth, and deny-by-default**.
5. Analyze differences among **Secure Boot**, **measured boot/TPM**, **hardware root of trust**, **PKI trust stores**, **KMS/HSM**, and identity services.
6. Design procedures to rotate, revoke, replace, and recover trust anchors without silently expanding privileges during incidents.
7. Build a test matrix, illustrative code, and architectural decisions containing damage if a key or component in the trust chain is compromised.

## 1. Why Does a System Need an Initial Point of Trust?

Suppose a gateway receives a new configuration bundle:

```json
{
  "target_service": "payments-gateway",
  "revision": 104,
  "auth_mode": "enforce",
  "routes": [{"path": "/pay", "upstream": "payments-api"}]
}
```

The gateway needs to know this bundle was genuinely issued by an authorized control service, has not been tampered with, and targets the right environment. If it extracts the verification public key from the incoming bundle itself, an attacker can replace both bundle and key. If it relies solely on the URL `https://config.internal` without verifying certificates, peer identity, and issuance authority, redirecting traffic to a spoofed target can trick the gateway into trusting the wrong source.

This problem appears at every layer:

- Browsers need an initial basis to trust that a TLS certificate belongs to the visited server.
- Devices need to know which firmware or bootloader is allowed to execute.
- Workers need to verify that configs, jobs, or artifacts truly came from authoritative systems.
- Services need to identify which public keys may verify token signatures, and which audience tokens target.
- Operators need to verify update download channels, not merely glance at a "signed" label.

Trust decisions must ultimately terminate at an initial basis established and protected via a separate mechanism. That basis is a **trust anchor** or resides within a **root of trust**, depending on context.

> **Invariant:** Never let an unverified data source choose and authorize the very key, policy, or identity used to verify itself.

This connects directly to module goals: defining trust boundaries, shrinking attack surface, preserving secure defaults, and evaluating architectural decisions prior to deployment.

## 2. Easily Confused Concepts

| Term | Core Meaning | Example | Do Not Infer |
|---|---|---|---|
| **Trust anchor** | Object/key or data configured to be **trusted directly** to start chain verification | Trusted Root CA in a trust store; pre-installed firmware-release public key | "All related signatures are permitted to do everything" |
| **Root of trust (RoT)** | Foundational component or capability set assumed initially trustworthy for a security function | Immutable ROM verifying bootloader; hardware protecting keys and boot measurements | "Having a TPM/HSM guarantees all policies are safe" |
| **Root CA** | Top-tier CA in a PKI model that can serve as a trust anchor | Root certificate/public key in OS CA store | "Any self-signed cert is a trusted root" |
| **Intermediate CA** | CA authorized to issue within granted delegation constraints | CA issuing organization server certificates | "A signed intermediate automatically holds unlimited authority" |
| **Self-signed certificate** | Certificate signed with the key matching itself | Root certificate; test certificate | "Self-signed means automatically trusted" |
| **Hardware-backed key** | Key protected/operated through appropriate hardware | HSM, secure element, TPM key | "Non-exportable means signing/decrypting functions cannot be abused" |
| **Trust store** | Set of trust anchors and trust rules distributed to verifiers | OS/browser CA store, update public key set | "Trust store needs no versioning or write-access controls" |
| **Chain of trust** | Sequence of verification/trust-derivation steps from an anchor per rules | Root CA → intermediate → leaf; boot ROM → bootloader → OS | "Any valid signature suffices" |
| **Key hierarchy** | Key relationships used to protect or derive other keys | KEK wrapping DEK; root key protecting lower keys | "Encryption hierarchy is the same as authorization hierarchy" |

**Crucial distinction:** a trust anchor is an anchor point **within a verification model**. A root of trust can be a **foundational mechanism** comprising code, keys, hardware, and immutable or protected state. A root public key stored in firmware may serve both as the trust anchor for firmware updates and part of the Secure Boot root of trust. Yet the two concepts are not always identical.

### 2.1. "Root" Does Not Always Mean More Trusted in All Situations

A data-encryption root key (root KEK) plays a central role in a key hierarchy; it is not automatically a trust anchor for verifying software provenance. An OS `root` account holds broad operational rights, yet is not cryptographic proof that booted firmware is legitimate.

The label "root" must always accompany the question: **root for which security purpose, under what assumptions, and to what authority?**

### 2.2. A Trust Anchor Is an Assumption, Not Absolute Proof

A verifier trusts a public key because it was provisioned into the device, image, OS, or config via an **authoritative bootstrap process**. It cannot take all initial assumptions solely from the very artifact under verification.

If a trust store is modified without authorization, the verifier can accept attacker-generated signature chains even while cryptographic math executes flawlessly. Therefore protect the **distribution, storage, modification, and recovery of trust anchors**.

## 3. Trust Bootstrap: Solving "Who Verifies the Verifier?"

Consider a self-updating application. Before its first update, the verifier must hold an **initial public verification key or matching anchor** installed through a trusted channel. Updates carry signatures verifiable by that key. If updates are permitted to **replace the trust anchor itself**, there must be a rotation policy signed/authorized by the currently trusted anchor or an independent recovery mechanism.

```mermaid
flowchart TD
    B["Trusted bootstrap: image / ROM / trust-store"] --> A["Protected trust anchor"]
    U["Untrusted update bundle"] --> V["Verifier"]
    A --> V
    V --> C{"Signature, scope, version, policy valid?"}
    C -- "No" --> X["Reject, do not execute"]
    C -- "Yes" --> D["Apply content per permissions and conditions"]
    D --> L["Audit and update anti-rollback state"]
```

Strengths of this model:

1. Keys are **pinned/configured from a prior trusted source**; a bundle-supplied key ID only selects an already-trusted entry rather than introducing a new anchor.
2. The verifier separates **origin/integrity verification** from **execution authorization**.
3. Version state is never taken from a field suggested by the untrusted bundle.
4. Issuance and execution hold distinct privileges; compromising one step does not alter another step's rules.
5. On verification failure, never fall back to "run if downloaded from internal network."

### 3.1. Common Bootstrap Paths

| Environment | How Initial Anchor Is Distributed | Additional Protections Needed |
|---|---|---|
| Browser/OS | Trust store and OS/browser update mechanism | Trust store write controls, broad CA trust, revocation |
| Embedded devices | Public key or hash in protected ROM/OTP/fuses | Re-write locks, boot-path selection, recovery, anti-rollback |
| Containers/workloads | Root CA, bundle, or workload identity via protected platform | Bundle distribution channel, identity-issuing roles, Pod–workload binding |
| Gateway verifying config | Config-issuing public key and target policy pre-installed/synced safely | Bundle spoofing, anchor tampering, and rollback protection |
| CI/CD checking artifacts | Signing system public keys/identity policy alongside trust store | Release approval, build provenance, signing rights, artifact metadata |
| KMS/HSM | Org/tenant root keys and policies in key-management service | IAM, admin permissions, audits, backups, recovery, key usage |

Not every trust anchor must be "burned into hardware." What matters is that the **bootstrap channel's assurance matches the privileges the anchor unlocks**.

## 4. Hierarchical Trust: Conditional Inheritance

A trust chain is not an unconditional addition like "A trusts B, B trusts C, therefore C can do everything A does."

PKI example:

```mermaid
flowchart TD
    R["Trust anchor: Root CA in trust store"] --> I["Intermediate CA: path/name constraints"]
    I --> S["Leaf certificate: server.example.test"]
    S --> C["Connecting TLS peer / service"]
    C --> P{"Hostname, usage, time, policy valid?"}
    P -- "No" --> X["Reject identity"]
    P -- "Yes" --> Y["Verified TLS identity"]
    Y --> Z{"Permitted for this action/resource?"}
    Z -- "No" --> X
    Z -- "Yes" --> A["Execute operation within scope"]
```

A proper verifier combines multiple layers:

- **Signature path:** each certificate's signature in the chain verifies against the right issuer key.
- **Terminates at trusted anchor:** never blindly accept a root sent by the peer.
- **CA constraints:** issuing certificates must carry CA capability and appropriate constraints.
- **Validity, usage, and target name:** leaf matches expected hostname/identity, Key Usage/Extended Key Usage, and validity requirements.
- **Constraints, algorithm policy, path length, and related rules:** delegation cannot silently widen.
- **Revocation and org policy:** check depth depends on risk model, application, and platform capability.
- **Authorization:** a valid TLS identity may still be **barred from reading tenant B or editing IAM**.

**Anti-pattern example:** an API sees a certificate signed by an internal CA and immediately grants `admin`. The CA proves only an issued identity or attribute; granting `admin` requires a separate policy matching exact workload/tenant/action.

## 5. Trust Anchors in TLS/PKI

### 5.1. Sequence for Verifying a TLS Peer

When a client connects to `https://api.example.test`, a trusted TLS library must verify the exact endpoint. Conceptually:

1. Establish connection and receive certificate chain from peer.
2. Build and verify path to an anchor **present in the permitted trust store**.
3. Check certificates, algorithms, issuance constraints, validity periods, and applicable library/policy rules.
4. Verify server identity against the **expected** hostname or service identity, not a peer-asserted name.
5. Apply additional policies such as revocation, CT requirements, or pinning if truly mandated by the app.
6. Only then use the secure channel to send credentials or sensitive data.
7. At the API layer, enforce **authorization** on action/resource/tenant.

Never hand-write X.509 validation when vetted TLS libraries exist. Most real-world bugs occur when apps disable hostname verification, accept any certificate, or swap trust stores from untrusted sources.

### 5.2. Root CA Need Not Be Sent by the Server

A peer may send leaf and intermediate certificates to assist path building. The final deciding trust anchor must be **the anchor the client already configured as trusted**. A root certificate appearing inside a handshake does not make it trustworthy.

### 5.3. Overly Broad Trust Stores

System CA stores fit many public web connections. Yet a service needing to verify only **one internal config issuer** likely should not trust all public CAs. Consider purpose-restricted trust stores or internal workload identity models with planned rotation.

If pinning to a fixed key, weigh tradeoffs: reduces exposure to out-of-scope CAs yet increases outage risk when keys rotate or are lost. Establish **safe pin/anchor replacement mechanisms**, never writing runbooks saying "temporarily disable TLS checks" during incidents.

### 5.4. Certificate Transparency and Revocation

Certificate Transparency aids **detection and auditing** of certificate issuance in matching ecosystems; it does not replace chain/hostname validation or application authorization. Revocation also faces practical limits on availability, latency, status reachability, and client behavior when checks fail.

Never claim "an unexpired certificate is guaranteed safe." Define the threat model, revocation requirements, and policy when status cannot be determined.

## 6. Hardware Roots of Trust: Secure Boot and Measured Boot

Some systems require trust right from device power-on, before an OS or TLS exists.

### 6.1. Secure Boot: Verify Before Executing

Simplified model:

```mermaid
flowchart LR
    ROM["ROM / initial trusted foundation"] --> BL["Verify bootloader"]
    BL --> FW["Verify firmware / OS loader"]
    FW --> OS["Boot next component"]
    OS --> AP["Application / workload"]
```

In secure/verified boot, an initial trusted component verifies the signature or authorization conditions of the next component against platform policy. If verification fails, the device must take a **defined safe action**: halt, enter protected recovery, or boot a verified fallback image. Do not let users arbitrarily choose "boot anyway" in environments holding sensitive data/keys if doing so breaks trust requirements.

**Note:** platforms differ in implementation. A Secure Boot chain does not guarantee booted applications are bug-free, does not stop all physical attacks, and does not replace runtime authorization.

### 6.2. Measured Boot: Measure and Record, Not Necessarily Block

**Measured boot** measures hashes/states of boot components and may extend them into protected registers like TPM PCRs. Measurements are **evidence of what occurred** under the platform model; on their own they do not equate to **blocking** unauthorized code from running.

Key differences:

| Property | Secure/Verified Boot | Measured Boot |
|---|---|---|
| Direct goal | Execute only policy-permitted components | Record/attest boot component state |
| Behavior on mismatch | Can block or enter recovery per policy | May continue booting while producing different measurements |
| Foundations to protect | Verifier/anchor, update policy, boot path | Root of trust for measurement, logs/PCRs, attestation key |
| Benefit | Reduces risk of unauthorized code booting | Generates evidence for verifiers to assess machine trust |
| Limitation | Does not prove runtime is unexploited | Measurements are not themselves authorization decisions |

### 6.3. Remote Attestation Requires an Independent Verifier

When a machine sends attestation to a control service, the verifier must check:

1. **Attestation origin:** attestation cert/key and chain linking to a trusted anchor.
2. **Freshness:** nonce/challenge and anti-replay, rather than accepting old logs.
3. **Measurement:** PCRs/event logs or claims matching permitted baselines/software.
4. **Binding:** result bound to the exact device, environment, workload, or session key requesting access.
5. **Policy:** valid attestation **does not auto-grant permission to read all data**; verify current scope and request.
6. **Revocation/updates:** vulnerable firmware or updated measurement baselines handled per workflow.

There is no single "good" hash for every version. Baselines must be managed, signed/approved, and updated properly after valid patches. Flawed baselines can block valid patches or wrongly trust old images.

## 7. Trust Anchors in Workload Identity

In service-to-service architectures, workloads may use short-lived certificates, JWTs, SPIFFE-like identities, or cloud-issued identities. What matters is **how the identity issuer is trusted** and whether privileges can leak out of scope.

For example, a document service receives `report-worker`'s mTLS certificate:

- The chain verifies to the configured internal CA.
- SAN or workload identity matches the expected `report-worker`.
- Certificate is unexpired and issuance conditions satisfy policy.
- Server still verifies **which objects** `report-worker` may read, for which tenant, and for how long.
- If another Pod accidentally receives the same workload identity, privilege partitioning fails even though TLS stays valid.

### 7.1. Two Directions of Trust

| Axis | Question |
|---|---|
| Workload → CA / identity issuer | Is the CA genuinely trusted to issue identities for this trust domain? |
| Workload → target service | Does the target verify exact identity, audience/namespace, and action? |
| Control plane → workload | Who can issue and rotate certificates? Can service accounts be spoofed? |
| Workload → data plane | Can a valid identity read cross-tenant or invoke admin APIs? |

**mTLS verifies peers and protects channels**, yet does not convert an authenticated identity into operation rights. This links hierarchical trust with **complete mediation** and **least privilege**.

### 7.2. Separate or Shared Trust Domains?

An enterprise can use one shared workload CA/trust domain across clusters or multiple separate CAs. Sharing lowers management cost yet widens **blast radius** if the admin issuer/key is compromised. Splitting trust domains limits identity confusion yet adds federation/rotation overhead.

When cross-domain interoperability is required, use **controlled federation rules**, rather than dropping external CAs into every trust store and giving all workloads equal permissions.

## 8. Trust Anchors for Artifacts, Configurations, and Supply Chains

A deployment team may sign container images, manifests, model files, or OTA updates. Before executing, the data plane needs to know:

- **Who may publish?** Which keys/identities are trusted for this artifact type?
- **What was signed?** Does the signature bind to exact artifact bytes/digest, metadata, and target?
- **Where is deployment allowed?** Production or staging, which namespace, service, or tenant?
- **Which version?** Could a newer release be rolled back to a vulnerable older release?
- **Who approved?** Does the signing technical key hold authority for production releases?
- **Can it be revoked?** If a signing key leaks, how do verifiers handle old artifacts and anchor updates?

### 8.1. Digital Signatures Do Not Prove Content Safety

A container image with a valid signature can still harbor vulnerabilities. A signature proves **origin/integrity under the signing model**, not that the image was reviewed, has an accurate SBOM, or is malware-free. To bind build/release steps, enforce policy on provenance/attestation and artifact origin while still checking **identity, claims, digest, and release policy**.

### 8.2. Prevent Signature-Type Confusion

Never accept a public key meant for signing test docs as a production firmware-release key simply because both use Ed25519/RSA. **Key purpose and target scope** must be bound in policy, protected metadata, and verifier configuration.

### 8.3. Do Not Trust Bundle Metadata Before Verification

A release bundle may contain `key_id`, `signature`, and `payload`. `key_id` is merely a **lookup hint into pre-configured anchors**, never a URL from which the verifier blindly downloads public keys.

If a manifest embeds a `root_certificate` and code accepts it as a root, attackers can sign forged manifests completely valid under their own "root." That is a severe bootstrap flaw.

## 9. Hierarchies in KMS/HSM: Distinct From Certificate Chains

A KMS/HSM may hold **KEKs/master keys** wrapping data encryption keys (DEKs), or hold private keys signing configurations/tokens. These are distinct security models:

| Model | What Is Protected | Sensitive Privileges | Risk if Over-Granted |
|---|---|---|---|
| PKI chain | Provenance/identity via signature chain | Issue/Sign and alter trust anchor | Issuing forged trusted identities |
| Signing key in HSM | Private key material and signing operation | `Sign`, `ManageKey`, `UpdatePolicy` | Key unextractable yet arbitrary payloads signed |
| Envelope encryption | DEKs wrapped by KEK, data encrypted by DEK | `Decrypt`, `GenerateDataKey`, `Rewrap` | Decrypting data outside tenant/purpose |
| TPM measurement/attestation | Platform state evidence | Quote/attestation key, verifier policy | Reporting false state or misinterpreting claims |
| Release trust store | Accepted keys/issuers list | Add/remove anchors, grant publish rights | Low-trust source becomes production publisher |

**A root KEK is not automatically a code-verification trust anchor.** When HSMs sign firmware or issue certificates, signing/issuance privileges tie directly into the software trust chain.

### 9.1. Non-Exportable Private Keys Can Still Be Abused

Suppose an HSM protects a private signing key and exposes only a `Sign` API. If a worker processing untrusted data holds `Sign` on any content, an attacker compromising the worker can obtain valid signatures on malicious payloads.

Control **who may request signing of what**, using approval workflows, scope, rate limits, audits, and checks against wrong-type signing. Never let a `sign_anything(payload)` helper become a policy bypass merely because the private key lives safely in an HSM.

### 9.2. Compromised Root Keys Require Separate Analysis

A compromised root signing key allows forging trust chains or artifacts within its trusted scope, harder to clean up than a single leaked service token. Conversely, losing a root decryption key can render data and backups **unrecoverable**.

Therefore incident, backup, rotation, and recovery plans should never lump all "root keys" into one generic procedure.

## 10. Threat Modeling Across the Trust Chain

Assume each link in the chain is compromised and state the maximum impact:

| Weakness | Attacker Capability | Impact Without Controls | Controls |
|---|---|---|---|
| Trust store editable by unprivileged app | Add new CA/key | Accepts forged TLS/config/artifacts | ACLs, secure updates, reviews, trust store integrity |
| Root signing key compromised | Sign forged releases | Spoofs many downstream components | Key protection, separation of duties, revocation, anchor recovery |
| Intermediate CA over-scoped | Issue certs outside valid domain | Spoofs other system identities | Path/name constraints, key usage, issuance policy |
| Public key read from manifest | Chooses both content and verifier | Any forged manifest looks "validly signed" | Pin/distribute anchors independently |
| Verifier skips audience check | Uses app A token/bundle on app B | Confused deputy, privilege escalation | Check target, tenant, purpose, environment |
| Verifies signature, ignores revision | Replays older vulnerable image | Rollback defeats newer policy | Persistent monotonic revision/epoch |
| Revocation fails to reach data plane | Continues honoring revoked cert/key | Stale privileges persist too long | TTL, invalidation, revoke SLA, safe fallbacks |
| Shared bootstrap credential | Compromise one service → alter trust everywhere | Platform-wide blast radius | Separate identities and trust domains, JIT, and SoD |
| TPM measures boot, verifier omits nonce | Replays prior good attestation | Grants rights to unhealthy machine | Challenge freshness, measurement policy |
| Signing service ignores content | Signs unapproved artifacts | Abuses valid signatures | Publish policy, approval, and audit outside HSM |
| Clock or version state editable | Allows expired or old configs | Bypasses revocation/policy | Protect time sources, anti-rollback state, and recovery |

### 10.1. Sample Attack Chain

```mermaid
flowchart LR
    W["Compromise low-privilege worker"] --> S{"Holds admin secret / Sign rights?"}
    S -- "Yes" --> K["Generate forged signature or policy"]
    K --> P["Data-plane verifier accepts"]
    P --> D["Open routes / read out-of-scope data"]
    S -- "No" --> F["Contained within worker scope"]
    F --> A["Audit, revoke identity, recover"]
```

Break the chain at multiple points:

- Workers hold no credentials managing trust stores, release keys, or policies.
- Signing services enforce scope/approval per signing operation.
- Data planes verify signatures **and** target, policy, revision, expiration.
- Backends still enforce object-level data authorization.
- Audits and revocation lie beyond the same attacker's write permissions.

**Defense in depth** does not make root keys "impossible to leak," yet shrinks the impact when a weaker component is compromised.

## 11. Provisioning and Protecting Trust Anchors

### 11.1. Define Owner and Purpose

Each anchor should carry clear operational metadata:

- Purpose: TLS CA, workload CA, config signing, firmware boot, or artifact release.
- Trust domain: organization, environment, product, region, tenant, or device group.
- Target scope: which services/hosts/audiences, and which actions are permitted.
- Where verifiers reside and how distribution/rotation occurs.
- Who/which role may update the anchor and approval workflow.
- Version, validity, fingerprint/key ID, and appropriate audits.
- Revocation conditions, recovery plan, and acceptable completion SLA.

### 11.2. Minimize Anchor Count and Each Anchor's Scope

Fewer anchors simplify review, yet **one shared root for all purposes** widens blast radius. Balance:

- Never include unnecessary public CAs or internal signers.
- Never use a staging trust root as a production trust source.
- Never let one signing key issue firmware, IAM policies, and reports without genuine need.
- Never allow every tenant to edit the platform trust store.
- When federation is needed, map accepted identities and trust domains explicitly.

### 11.3. Provision Trust Anchors via Independent Channels

Options include:

- Burn/pin root key hashes in ROM or protected hardware.
- Distribute alongside signed OS/application images deployed via trusted pipelines.
- Supply trust bundles via an already-bootstrapped config service with independent integrity verification.
- Provision manually with independent fingerprint verification where appropriate.

Never download `root.pem` over HTTP from a partner-supplied URL and drop it straight into production trust stores **just because the filename says root**.

## 12. Python Example: Verifying a Manifest Against Installed Anchors

This example uses Ed25519 from `cryptography` to illustrate **signature verification over exact bytes**, followed by checks on signer, environment, service, revision, validity window, and artifact digest. It is a **minimal verifier** example, not a replacement for full key-management/PKI/CI systems.

Assumptions:

1. Public keys in `trusted_keys` **come from trusted configuration**, not the manifest.
2. `allowed_signers` is a server-side policy mapping target/environment to authorized key IDs.
3. `last_revision` loads from **durably protected** anti-rollback state.
4. `artifact_bytes` are the actual bytes about to be used, not a caller-asserted digest.
5. Signer signed the **exact payload bytes** Base64-encoded in the envelope.
6. Before actually running the artifact, the next layer still checks schema/contents and business invariants.

```python
import base64
import binascii
import hashlib
import json
import hmac
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def _strict_json_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate JSON field")
        result[name] = value
    return result


def _decode_b64(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Invalid input size")
    return base64.b64decode(value, validate=True)


def may_accept_release(
    envelope: dict,
    artifact_bytes: bytes,
    *,
    trusted_keys: dict[str, bytes],
    allowed_signers: dict[tuple[str, str], frozenset[str]],
    revoked_keys: frozenset[str],
    expected_target: str,
    expected_environment: str,
    last_revision: int,
    now_epoch: int,
) -> bool:
    # Policy, state, and trust anchor parameters must come from authoritative
    # sources, never the artifact sender's request.
    try:
        if not isinstance(envelope, dict):
            return False
        key_id = envelope["key_id"]
        if not isinstance(key_id, str) or len(key_id) > 128:
            return False
        if key_id in revoked_keys or key_id not in trusted_keys:
            return False

        payload_bytes = _decode_b64(envelope["payload_b64"], 44000)
        signature = _decode_b64(envelope["signature_b64"], 256)
        if len(payload_bytes) > 32000 or len(signature) != 64:
            return False

        # Do not read algorithm from envelope; policy fixes Ed25519.
        verifier = Ed25519PublicKey.from_public_bytes(trusted_keys[key_id])
        verifier.verify(signature, payload_bytes)

        payload = json.loads(
            payload_bytes.decode("utf-8"),
            object_pairs_hook=_strict_json_object,
        )
        if not isinstance(payload, dict):
            return False
        required = {
            "key_id", "target", "environment", "revision",
            "not_before", "expires_at", "artifact_sha256",
        }
        if set(payload) != required:
            return False
        if payload["key_id"] != key_id:
            return False
        if payload["target"] != expected_target:
            return False
        if payload["environment"] != expected_environment:
            return False
        if key_id not in allowed_signers.get(
            (expected_target, expected_environment), frozenset()
        ):
            return False
        if type(payload["revision"]) is not int:
            return False
        if type(payload["not_before"]) is not int:
            return False
        if type(payload["expires_at"]) is not int:
            return False
        if payload["revision"] <= last_revision:
            return False
        if not (payload["not_before"] <= now_epoch < payload["expires_at"]):
            return False
        if payload["expires_at"] - payload["not_before"] > 3600:
            return False

        actual_digest = hashlib.sha256(artifact_bytes).hexdigest()
        if not isinstance(payload["artifact_sha256"], str):
            return False
        return hmac.compare_digest(
            actual_digest, payload["artifact_sha256"]
        )
    except (
        KeyError, ValueError, TypeError, UnicodeError,
        binascii.Error, InvalidSignature,
    ):
        return False
```

**Important security points:**

- Envelope's `key_id` only picks a **trusted** public key; embedding another key inside the envelope never makes it trusted.
- Verification algorithm never comes from an attacker-chosen `alg` field; mitigates algorithm confusion.
- Verify **signed bytes** before interpreting metadata for authorization decisions.
- Duplicate JSON keys are rejected to prevent parser differential ambiguity.
- A valid signer can release only to `target + environment` allowed by **verifier-side policy**.
- The actual artifact digest must match signed metadata; signing metadata without binding the artifact is insufficient.
- `revision` and `last_revision` provide anti-rollback checking; **persisting state after apply requires an atomic/durable mechanism**, omitted in this example.
- `revoked_keys` is revocation state that must be distributed and protected, never asserted by the bundle sender.
- `now_epoch` must come from a sufficiently trustworthy time source.
- No `allow_all_on_error` branches.

### 12.1. Illustrative Tests for Real Signatures, Scope, and Downgrades

Below are **sample tests** assuming `cryptography` is installed, without claiming tests were executed. Private keys are generated in-test and never for production.

```python
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def example_release():
    signer = Ed25519PrivateKey.generate()
    trusted = signer.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw
    )
    artifact = b"reviewed-artifact-fixture"
    now = 1800000000
    body = {
        "key_id": "release-prod-1",
        "target": "payments-gateway",
        "environment": "production",
        "revision": 42,
        "not_before": now - 60,
        "expires_at": now + 600,
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
    }
    payload_bytes = json.dumps(
        body, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    envelope = {
        "key_id": "release-prod-1",
        "payload_b64": base64.b64encode(payload_bytes).decode("ascii"),
        "signature_b64": base64.b64encode(
            signer.sign(payload_bytes)
        ).decode("ascii"),
    }
    return envelope, artifact, trusted, now


def verify(envelope, artifact, trusted, now, **overrides):
    args = {
        "trusted_keys": {"release-prod-1": trusted},
        "allowed_signers": {
            ("payments-gateway", "production"):
                frozenset({"release-prod-1"})
        },
        "revoked_keys": frozenset(),
        "expected_target": "payments-gateway",
        "expected_environment": "production",
        "last_revision": 41,
        "now_epoch": now,
    }
    args.update(overrides)
    return may_accept_release(envelope, artifact, **args)


def test_valid_release():
    envelope, artifact, trusted, now = example_release()
    assert verify(envelope, artifact, trusted, now)


def test_tampered_artifact_or_signature_is_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(envelope, b"modified-artifact", trusted, now)
    forged = dict(envelope)
    forged["signature_b64"] = base64.b64encode(b"x" * 64).decode("ascii")
    assert not verify(forged, artifact, trusted, now)


def test_wrong_target_and_revoked_signer_are_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(
        envelope, artifact, trusted, now,
        expected_target="identity-service"
    )
    assert not verify(
        envelope, artifact, trusted, now,
        revoked_keys=frozenset({"release-prod-1"})
    )


def test_replay_expiration_and_untrusted_anchor_are_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(
        envelope, artifact, trusted, now, last_revision=42
    )
    assert not verify(envelope, artifact, trusted, now + 3600)
    assert not verify(
        envelope, artifact, trusted, now,
        trusted_keys={"release-prod-1": b"0" * 32}
    )
```

**Limitations of the exercise:**

- This is a **single-signer** verifier using a static trusted-key map and mapping policy. It does not handle X.509 chains, threshold signatures, trust root distribution, or TUF-style metadata.
- Production verifiers require byte/size limits, error handling, durability, **atomic activation** of configs/artifacts, version policies, recovery, and audit logging.
- Never use in-memory `last_revision` as anti-rollback across restarts. Protect state against rollback per threat model and handle migration/recovery.
- A signer permitted to sign does not prove safe content; **release approvals** and execution policies must be enforced independently.
- Passing unit tests does not prove the real image holds the right trust store, IAM, secret mounts, or anchor-write controls. Integration/runtime tests are needed.
- Code is purely pedagogical: do not deploy a production release system without cryptographic review, key lifecycle, recovery processes, and real testing.

## 13. Trust Anchor Rotation: Higher Risk Than Rotating a Service Token

Changing a trust anchor affects **everything the entire system will accept in the future**. Simply placing a new key inside a payload signed by that new key and asking verifiers to trust it becomes **self-authorization**.

### 13.1. Two-Phase Transition Pattern

Suppose verifiers currently trust only `root-A` and must transition to `root-B`:

1. **Prepare:** generate `root-B` via proper key management, assign purpose permissions, verify sign/read rights and recovery plan.
2. **Approve:** update trust policy/bundle **using the currently trusted workflow**, e.g., a trust store update signed/approved by `root-A` per policy.
3. **Distribute:** verifiers fetch and verify the bundle adding `root-B` to the allowed set, bound with scope and version.
4. **Transition window:** publish content using authorized keys for a defined window; monitor updated verifiers.
5. **Retire old path:** stop signing with `root-A`, revoke rights, and remove the old anchor on schedule after confirming un-upgraded devices will not lose update ability.
6. **Verify:** test rollback, cold starts, failovers, offline clients, and compromising either key.

Running two anchors simultaneously is not always permitted. If `root-A` was compromised, "trust both A and B indefinitely" is dangerous. Independent recovery channels or pre-staged emergency update mechanisms may be required.

### 13.2. Do Not Strand Offline Devices From Updates

Devices offline for long periods can miss a root transition. If a device trusts only `root-A` while servers stopped supporting metadata signed by A, it may lose update capability permanently.

Therefore rotation plans must define:

- Support windows for older devices/agents.
- Transition sequence and valid intermediate steps.
- Pre-verified offline fallback/update paths.
- Handling devices lacking reliable RTCs or with reset version state.
- Revocation rules when a root is genuinely compromised vs. routine expiration.

### 13.3. Must Trust Anchors Maintain Decryption Access to Old Data?

For signing certificates/roots, the goal is primarily **verifying signatures and delegation**. For decryption KEKs, older data/backups must remain decryptable per retention and rewrap procedures. Never conflate these two lifecycles.

## 14. Revocation and Response When a Trust Anchor Is Compromised

A leaked leaf certificate, misused intermediate CA, and compromised root anchor carry vastly different scopes.

| Incident | Scope to Assess | Typical Required Actions |
|---|---|---|
| Service token leaked | One identity and granted resources | Revoke token/role, review audits, rotate credentials |
| Leaf private key leaked | Matching identity; channels using key | Revoke/replace cert, rotate key, check for spoofing |
| Intermediate CA key leaked | All certificates issuable by intermediate | Block/revoke related chain, replace issuer, evaluate trust stores |
| Root CA / release root key leaked | Entire trust domain anchored by root | Activate anchor recovery plan, update verifiers, audit for forged artifacts/identities |
| Hardware RoT flawed or defeated | Boot/attestation of affected hardware line or config | Scope affected devices, update hardware/firmware/recovery per platform |
| KMS root KEK lost or leaked | Data/DEKs and backups under key | Isolate privileges, rewrap/re-encrypt as needed, verify recoverability |

### 14.1. Revocation Cannot Rely on a Log Entry Alone

Writing "root-B revoked" in a dashboard achieves nothing if offline verifiers keep trusting B for days. Design **revocation distribution, validity windows, offline state handling, freshness checks, and fail-secure behavior**.

### 14.2. A Compromised Root Can Sign Assertions That "Itself Remains Valid"

Once a root is compromised, you cannot solely trust updates signed by that root to return the system to a clean state. An **independent trust recovery channel**, pre-protected backup root, or out-of-band verified recovery mechanism may be required.

Thus recovery is an **upfront architectural decision**, never improvised by disabling signature checks during an emergency.

## 15. Fail Secure When the Trust Chain Breaks

| Failure | Dangerous Behavior | Safe Choice |
|---|---|---|
| Trust anchor not found | Accept certificate/root from payload | Reject verification, alert / use controlled bootstrap workflow |
| Invalid signature | Treat content as "internal so trusted" | Do not apply config/artifact/credential |
| Root key revoked | Allow use because cert/manifest is unexpired | Enforce authoritative revocation policy, limit continued use |
| Certificate mismatches hostname/audience | Skip name check to connect | Reject, fix endpoint/certificate configuration |
| Bundle has older revision | Directly roll back to weaker policy to save system | Issue new revision via approved rollback procedure |
| Revocation source unreachable | Trust stale status indefinitely | Enforce defined freshness/availability policy per task risk |
| Device clock untrusted | Ignore cert/metadata expiration | Use reliable time source or restricted recovery mode |
| HSM/KMS timeout | Fall back to default key or shared private key | Halt sensitive sign/decrypt; bounded retries |
| Corrupted trust store | Fetch arbitrary root from Internet | Restore from trusted source/verified backup |
| Partial rotation | Enable "skip signature" for un-updated nodes | Controlled rollout, support transition period properly |

**Fail secure** does not mean **every system must completely halt** when the control plane loses connectivity. A data plane may continue using a **verified last-known-good configuration** within permitted lifetime and scope; yet it must never use verification errors as permission to open new routes or grant new privileges. For emergency revocations, define concrete freshness requirements.

## 16. Preventing Control-Plane and CI/CD Bypasses of Trust Anchors

Even with a sound verifier, an administrative path can subvert the model:

- Engineers add a CA to production trust stores without review.
- Operators set `VERIFY_SIGNATURE=false` in environment variables.
- A pipeline can alter signer policy, build artifacts, and self-approve deployment.
- Maintenance scripts directly edit `last_revision` in DB to run older versions.
- Data-plane workers hold release signing keys for "debugging convenience."
- One person can both edit signer policies and delete audit logs.
- Endpoint `/internal/trust/bootstrap` accepts arbitrary public keys over the private network.

These are **non-bypassability** paths to evaluate. A system with a theoretical chain-of-trust where anyone can switch off verification when operations get difficult **fails** security requirements.

### Architectural Controls

1. **Separate identities:** signers, policy administrators, publishers, verifiers, and workers have distinct credentials/roles.
2. **Separate duties:** key usage rights, signer authorization, trust store updates, version edits, and audit deletion are never bundled by default.
3. **Protected releases:** artifacts undergo policy review/approval, binding hashes to signed metadata.
4. **Block bypass flags:** production lacks configurations letting routine callers skip chain validation.
5. **Immutable or tamper-resistant trust anchors where appropriate:** anchor modification rights are controlled independently of data-processing workloads.
6. **Audits and alerts:** root changes, revision downgrades, granting `Sign`, recovery activation, and new trust domains are critical events.
7. **Runtime testing:** verify the verifier uses real key policies, real anti-rollback state, and real IAM.
8. **Break-glass:** exceptions require scope, lifetime, identity, approval/audit, and defined recovery channels, never shared root passwords.

## 17. Test Matrix T01–T26

| ID | Scenario | Invariant to Prove |
|---|---|---|
| T01 | Bundle validly signed by permitted production signer | Verified and target/version checked prior to apply |
| T02 | Bundle embeds attacker's public key | Does not become new anchor; rejected |
| T03 | Self-signed certificate absent from trust store | Not trusted merely for being self-signed |
| T04 | Valid TLS chain yet hostname mismatch | Endpoint identity rejected |
| T05 | Valid chain cert/key yet wrong usage or audience | Not usable for ungranted purpose |
| T06 | Intermediate issues cert outside name/path constraints | Verifier rejects invalid chain |
| T07 | Staging signer signs production-targeted artifact | Not deployed across environments |
| T08 | Trusted release signer lacks permission on specific target | Verifier policy blocks out-of-scope release |
| T09 | Manifest or artifact modified after signing | Digest/signature invalid; no side effects |
| T10 | Payload has duplicate JSON fields, extra fields, or oversize | Parser/schema protects; rejects ambiguity |
| T11 | Envelope declares weak/different algorithm | Sender cannot switch verification algorithm |
| T12 | Replay bundle with older revision | Rollback blocked despite valid signature |
| T13 | Verifier restarts after applying newer revision | Anti-rollback state persists |
| T14 | Valid bundle yet expired / not yet valid | Rejected per time policy |
| T15 | Signing key on revocation list | Cannot issue new content per policy |
| T16 | Leaf rights revoked while old session/token exists | Does not outlive allowed revocation window |
| T17 | Routine workload attempts to alter root trust store | IAM/ACL/admission denies |
| T18 | Worker attempts HSM `Sign` using release key | Lacks permission or blocked by signing policy |
| T19 | Data plane holds valid cert yet tries editing control policy | Identity does not turn into admin privilege |
| T20 | TPM quote lacks nonce or uses stale nonce | Attestation replay rejected |
| T21 | Measurement differs from baseline for sensitive workload | Unapproved state granted no privileges |
| T22 | Invalid firmware/bootloader | Boot policy blocks or enters protected recovery |
| T23 | Root rotation A → B with offline verifiers | Upgrade/recovery plan exists without disabling checks |
| T24 | Root A compromised mid-transition | Revocation/recovery plan does not trust A indefinitely |
| T25 | Trust store/KMS/control plane broken | Fail secure and bounded degraded mode, never `allow all` |
| T26 | Release rollback or break-glass | Leaves no lingering bypass flags, credentials, temp anchors, or bad state |

### 17.1. Verify Both Evidence and Effects

A log line saying "signature verified" is insufficient. Inspect:

- **Provenance:** where did the verifier obtain the trust anchor, and is it genuinely in the approved trust store?
- **Identity:** for which **purpose and target** is the signer/CA/workload authorized?
- **Actions:** were routes altered, privileges granted, DB updated, data exported, or artifacts deployed?
- **Versioning:** after reboot/failover/restore, will older bundles be re-accepted?
- **Revocation:** what is actual propagation time to invalidation across nodes?
- **Audit:** are actor, key ID, revision, policy version, and outcome logged without leaking secrets?
- **Rollback:** are temporary keys, policies, flags, tokens, and config copies cleanly revoked?

### 17.2. Test Result Recording Template

```text
TEST_ID: T12
ENVIRONMENT: isolated staging; synthetic artifacts
TRUST_ANCHOR: release public key supplied from test trust store
ACTOR: simulated client sending validly signed bundle with old revision
EXPECTED: rejected; active revision and running artifact unchanged
OBSERVED: <fill after execution>
VERSION_STATE: <verify state across restart>
SIDE_EFFECT: <configuration, DB, IAM, logs>
EVIDENCE: <signature check, runtime policy, secret-redacted logs>
RESULT: <PASS/FAIL>
OWNER: <accountable owner>
```

Never mark PASS before execution. Run Secure Boot/TPM or root rotation tests solely on authorized devices, cloud accounts, and environments; never destroy production keys or delete backup data to "prove" recovery.

## 18. Practical Scenario: Multi-Tenant Edge Gateway Updates

A company runs `edge-gateway` across multiple regions. The control plane pushes policies to each gateway. Initial design:

- Each gateway fetches `trust-root.pem` from the same URL as the config bundle.
- Bundle includes `key_id`, `revision`, and `auth_mode`, yet the gateway checks only signatures without audience/tenant checks.
- Staging and production share one private signing key.
- Gateways keep `last_revision` in RAM and forget it on restart.
- If loading the root fails, gateways permit `--skip-verification` to stay online.
- A `report-worker` can call KMS `Sign` with the config-release key.
- When staff discover a key leak, the team plans to "rotate the root" by shipping a new key in a bundle **signed by that new key itself**.
- CI/CD can deploy any signed bundle without checking approvals.

### Risk Analysis

| Issue | Trust Hierarchy Flaw | Fix |
|---|---|---|
| Root downloaded from same unverified source | Untrusted bundle picks its own anchor | Independent trust root bootstrap, protected updates |
| Signature-only check | Valid bundle for wrong target/tenant accepted | Bind target, environment, issuer, scope, version, and policy |
| Staging key shared with production | Trust domains collapsed | Separate signing keys/policies per environment |
| Revision only in RAM | Replay after restart | Persistent anti-rollback state, proper recovery |
| `--skip-verification` | Operational flag bypasses trust chain | Forbid fail-open; controlled recovery runbook |
| Worker has `Sign` rights | Data compromise becomes control-config release | Separate workload identities, keys/roles, and approvals |
| New root self-authorizes with new signature | No link to previously trusted anchor | Rotate via active trusted root, backup root, or recovery channel |
| CI checks only signatures | Any key holder can deploy arbitrary content | Release approval, target policy, provenance, and audit |

### Proposed Design

1. Provision the **initial trust bundle** with the verified system image, never fetching it from the payload the gateway is verifying.
2. Separate signing keys/policies by environment, purpose, and product scope; never grant signing rights to data-plane workers.
3. Bundles bind target, tenant, revision/epoch, validity window, artifact digest, and signed metadata.
4. Gateways verify **origin + integrity + authorization policy + schema + version + invariants** before applying.
5. Persist version state safely across restarts/rollbacks and verify consistency across nodes.
6. Manage phased rotation; maintain independent recovery if initial keys are compromised.
7. Backends still enforce action/object/tenant authorization; valid config does not permit cross-tenant data access.
8. Alert on new signers, root changes, signature failures, stale bundles, recovery triggers, or node version drift.

### Learner Exercises

1. Draw the trust chain from **bootstrap image → root verification key → release metadata → artifact**. Mark where target and version checks belong.
2. Specify minimal IAM privileges for `report-worker`, `release-signer`, `config-distributor`, and `edge-gateway`.
3. Design a scenario where the root signing key leaks while 30% of gateways are offline. Propose a recovery plan without enabling `skip-verification`.
4. Design policies distinguishing staging updates, production updates, and intentional rollbacks.
5. Write extra tests for a valid signer trying to push a bundle for **another tenant** or a policy disabling authentication.

### Self-Check Questions

- **Is a valid bundle signature enough for the data plane to apply it?** No. Need trusted anchor provenance, signer authority, target, scope, version, validity, and safety conditions.
- **Is a self-signed certificate a trust anchor?** Only if provisioned as trusted through a sound process; self-signing creates no trust.
- **If TPM measures a boot, is the boot definitely legitimate?** No. Measurements need a verifier and baseline policy; measured boot differs from Secure Boot.
- **Does KMS blocking private-key export prevent attackers from forging signatures?** Not if attackers still hold out-of-scope permission to call `Sign`.
- **May a disconnected root continue using old policy?** Depends on policy type, freshness, TTL, and designed revoke SLA; never unbounded by default.
- **Does changing the CA fix an IDOR bug in an API?** No. Authentication and chains of trust do not replace object-level authorization.

## 19. Sample Architecture Decision Record

> **ADR-SEC-HT-008 — Root of Trust for Configuration and Identity Issuance**
>
> **Context:** A multi-tenant platform receives configs and identities from management services. If verifiers trust keys supplied in bundles or a worker shares release signing keys, a local breach can seize broad control.
>
> **Goal:** Accept only artifacts, configs, or identities with protected trust bootstrap, valid verification chains, and valid scope/version/time. Data-plane credentials cannot alter trust anchors, sign releases, or edit policies.
>
> **Options:** (A) Accept dynamic signer roots in payloads; (B) Pre-install root keys/trust stores, isolate signers by purpose/environment, and enforce policy at verifiers; (C) Add HSM/hardware RoTs, threshold approvals, and isolated trust domains for high-risk components.
>
> **Decision:** Select B as baseline; apply C where threat model, assets, and assurance demand. All trust-root updates must go through active trusted mechanisms or pre-staged independent recovery.
>
> **Safeguards:** IAM least privilege, separated signers and key admins, signed metadata bound to artifact digest, target, tenant/environment, version/expiry; verifiers check signatures **and** policies with persistent anti-rollback state.
>
> **Failure mode:** Missing valid root, signature error, revoked signer, old version, or unknown policy rejects sensitive operations. No `skip-verification` in normal production paths. Last-known-good applies strictly per defined policy type and lifetime.
>
> **Tradeoffs:** Key/anchor management, version stores, offline device recovery, CI approvals, and rotations add complexity; reduces risk of low-privilege services releasing unauthorized platform-wide configs.
>
> **Evidence:** Tests T01–T26, runtime IAM/KMS and trust store checks, root rollover drills, signer revocation, restart/failover/replay, per-tenant/target isolation, and cold-start/recovery tests.
>
> **Residual risks:** Compromise of root or signing-service admins, wrong attestation baselines, verifier implementation bugs, policy drift, overly broad ops access, clock failures, and devices unreachable for emergency updates. Assigned owners and re-review schedules.

## 20. Pre-Deployment Design and Review Checklist

- [ ] Identified **which function each root of trust serves**: TLS, firmware, artifacts/configs, workload identity, or key hierarchy.
- [ ] Diagrammed trust bootstrap, chains of trust, signing flows, distribution channels, and enforcement points; kept separate from data flows.
- [ ] Every trust anchor has an owner, purpose, trust domain, environment, target, and explicit change procedure.
- [ ] Anchors come from trusted sources **independent of the payload being verified**; peer-sent roots are never auto-trusted.
- [ ] Never equate "self-signed" = "trusted," "valid signature" = "authorized," or "mTLS connected" = "admin."
- [ ] PKI verifiers check chain, hostname/service identity, constraints, key usage, expiration, and status per policy.
- [ ] Distinguished Secure Boot from measured boot; attestation includes nonces, trust chains, baselines, and policy verifiers.
- [ ] Data planes/workers hold no root signing private keys, trust-store write access, or out-of-purpose `Sign` rights.
- [ ] Signing/issuance roles, policy admins, deployment approvers, and verifiers have risk-separated identities/privileges.
- [ ] Public verification keys and trust bundles are protected in distribution/updates with versioning and integrity checks.
- [ ] Bundles/manifests bind signatures to artifact digests, targets, environments, tenants/purposes, and signer authority.
- [ ] Verifiers never accept arbitrary algorithms or public keys from untrusted inputs to override verification policy.
- [ ] Metadata is parsed safely with size bounds, rejecting invalid fields and ambiguous interpretations.
- [ ] Anti-replay/anti-rollback uses durable revision/epoch state, not RAM alone.
- [ ] Validity periods, clocks, and unreachable-revocation handling are defined per threat model.
- [ ] Policies separate key-usage rights from key-management/rotation/deletion rights and audit-edit rights.
- [ ] Assessed blast radius for leaks of leaf, intermediate, root signer, KMS KEK, or bootstrap credentials.
- [ ] Root rotation covers distribution order, offline nodes, valid rollbacks, and compromise recovery.
- [ ] No `skip-signature`, `verify=false`, trust-any-cert flags, or unbounded emergency backdoors in production.
- [ ] If last-known-good is used, eligible policy types, validity limits, and revocation windows are specified.
- [ ] Post-authentication users/workers still pass authorization on action/resource/tenant; trust chains do not replace business policy.
- [ ] Tested both success and denial: wrong signer, wrong audience, stale version, bad signature, revoked key, restarts, and failovers.
- [ ] Test results verify side effects in DB, routes, storage, IAM, actual configs, and audits; not merely "verified" logs.
- [ ] Compromise/recovery runbooks, approval owners, data/backup preservation, and anchor recovery plans exist.
- [ ] ADR and actual runtime config evidence exist, with residual risks documented before deployment.

**Remember:** Trust anchors and roots of trust are the **foundation for a verification decision**, not absolute power flowing unconditionally down a chain. A secure system must protect bootstrap points, verify every delegation constraint, bind signatures to exact targets and data, stop rollbacks, isolate signing/admin privileges, and prepare recovery if a root of trust fails. Combining those measures with least privilege, trust-boundary controls, defense in depth, and fail-secure error handling makes it hard for a compromise at a lower component to escalate into control over the whole system.
