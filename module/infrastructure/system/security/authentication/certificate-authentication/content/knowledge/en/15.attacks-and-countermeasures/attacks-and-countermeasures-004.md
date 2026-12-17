# Man-in-the-Middle Attacks When Skipping Identity Verification or Adding Arbitrary Trust Anchors

In certificate-based authentication, TLS can establish an encrypted channel, yet that channel only protects against the wrong peer when the connecting party fully verifies both the certificate and the target identity. If an application skips hostname checking, accepts any certificate, or arbitrarily adds an untrusted CA to its trust store, an intermediary can position itself between the two parties and establish separate encrypted channels with each side. Data remains encrypted on each leg, yet the user or service may be communicating with an impersonated peer.

This is a form of Man-in-the-Middle (MITM) attack that exploits trust-establishment flaws. The risk does not come only from weak encryption algorithms. The root cause often lies in a system failing to verify the expected identity or expanding its trust domain without control. This lesson focuses on how to recognize, assess, and defend against these flaws in PKI generally, independent of programming language and deployment platform.

## 1. TLS Must Verify Both the Trust Chain and the Target Identity

When a client connects to a service using TLS, certificate validation must typically answer at least two separate questions:

1. **Was the certificate issued through a trusted path?** The client verifies signatures, the certificate chain, CA conditions, validity period, revocation status, and applicable policies up to a configured trust anchor.
2. **Does the certificate represent the exact peer the client intends to connect to?** The client matches the identity inside the certificate against the expected target identity, such as a DNS name or IP address according to protocol rules.

These two conditions complement each other. A certificate can be signed by a trusted CA yet issued for a different domain. Conversely, a certificate can contain the right domain yet be signed by a CA the client does not trust. Both cases must be rejected if they do not satisfy policy.

For example, a client wants to connect to `payments.example`. The server presents a certificate with a valid chain to a trusted root CA, but the SAN contains only `reports.example`. A valid trust chain does not make the certificate the identity of `payments.example`. If the client skips name matching, the client may accept a peer that is not the intended service.

## 2. Man-in-the-Middle Attacks When Identity Checking Is Skipped

In a normal scenario, the client verifies the server's certificate, checks the target name, and establishes session keys with the genuine server. If an intermediary controls the network path, it can attempt to convince the client that it is the target server.

When identity checking is disabled or misconfigured, the client may accept a certificate unrelated to the target name. The intermediary can then:

- Establish a separate TLS connection with the client using a certificate the client erroneously accepts.
- Establish another TLS connection to the genuine server.
- Forward, observe, or alter data between the two connections within its control capabilities.
- Return forged content or modify requests before forwarding them to the genuine server.

Each leg may still use encryption and integrity authentication. However, the client has encrypted data to the intermediary, while the genuine server receives data from a different connection. Encryption does not protect a client from sending data to the wrong peer if the peer's identity is not verified.

### Common Forms of Identity Bypass

- Disabling certificate verification entirely to "fix" connection errors.
- Accepting every certificate presented by the server, regardless of chain or identity.
- Verifying only the CA signature while skipping DNS/IP name matching.
- Checking only the name in Subject or Common Name the legacy way while bypassing current SAN rules.
- Allowing wildcards or alternative names beyond the intended policy scope.
- Bypassing certificate errors in a test environment and deploying that exact configuration into production.

A certificate error message may indicate misconfiguration, an expired certificate, or an attack. Suppressing the error only removes the protective signal; it does not fix the cause.

## 3. Attacks When Adding Arbitrary Trust Anchors

A trust anchor is the configured starting point of trust for certificate path validation. In many systems, a trust anchor is represented by a root CA certificate or corresponding key and identity information. Adding a root CA to the trust store expands the set of CAs capable of issuing accepted certificates.

If a CA certificate whose provenance has not been verified is added to the trust store, the client may begin trusting certificates issued by that CA. If the new CA can issue certificates for domains the client accesses, it can generate spoofed certificates that the client accepts under the new configuration.

Risk scenarios include:

- A user installs a root CA of unknown origin by following deceptive instructions.
- Compromised software or a compromised device adds a trust anchor into the system trust store.
- A configuration bundle distributed over an unauthenticated channel contains an unapproved CA.
- A test or personal CA is added to a production trust store without scope restrictions.
- An organization retains an old CA or partner CA in the trust store after the trust relationship has ended.

Once a new trust anchor is added, the client may trust new certificates that would previously have been rejected. Therefore, modifying a trust store is a high-impact security policy change, not a harmless configuration tweak.

## 4. Distinguishing Root CAs, Intermediate CAs, and End-Entity Certificates

Not every CA certificate is a trust anchor. Intermediate CAs are typically trusted through a path to a configured root CA or trust anchor. End-entity certificates represent servers, clients, devices, or users and should not be added to the root CA store as a CA.

| Component | Role | Risk When Misconfigured |
| --- | --- | --- |
| Trust anchor / Root CA | Directly configured starting point of trust | Adding an untrusted CA can broadly expand the set of accepted certificates |
| Intermediate CA | Issues subordinate certificates within delegated scope | Trusting the wrong intermediate CA or ignoring constraints can expand issuance authority |
| End-entity certificate | Binds peer identity to a public key | Accepting the wrong name or purpose can allow impersonation of a specific peer |
| Self-signed certificate | Certificate whose signature verifies with the key inside itself | A self-verifying signature does not prove a trustworthy origin |

The fact that a self-signed certificate has a valid signature only indicates the signature matches its own public key. Trust must come from a separate verification and distribution process. A self-signed certificate should not be turned into a trust anchor merely because a connection encounters errors with the current CA.

## 5. Why Can an Arbitrary CA Enable MITM?

Suppose a client trusts root CA A and validates certificates for `portal.example`. An unapproved CA is added to the trust store. The new CA can issue a certificate containing the `portal.example` identity in a way the client accepts. When an intermediary controls the network path or a configuration distribution point, it can present the certificate signed by the new CA.

If the client checks only that the certificate chains to "some CA in the trust store," and the new CA is able to issue for that domain, the client may accept the intermediary peer. Name checking can still succeed because the spoofed certificate has the exact target name. In this scenario, the weakness is that the trusted CA set was expanded unintentionally.

This demonstrates that two verification layers must be protected simultaneously:

- Target identity verification prevents a certificate for another name from being substituted.
- Trust anchor governance prevents an unapproved CA from issuing certificates for the target name.

Exact name matching is insufficient if an untrusted CA has been placed into the trust store. Conversely, a well-governed trust store cannot compensate for an application skipping name verification.

## 6. Indicators and Consequences of Trust-Flaw MITM

Indicators requiring investigation:

- A service's certificate suddenly changes its issuer, serial, or fingerprint without a planned renewal or CA migration.
- Clients begin accepting certificates signed by a new CA not on the approved list.
- A new root CA, test CA, or self-signed certificate appears in the trust store without a change record.
- Some clients report a hostname mismatch while others connect successfully due to differing verification configurations.
- A certificate with a SAN mismatched to the target name is nonetheless accepted.
- Traffic to sensitive services traverses an unapproved proxy or TLS termination point.
- Users are instructed to install a new CA to access a service that normally works.

Potential consequences include:

- Exposure of credentials, tokens, personal data, or business data.
- Modification of requests and responses, leading to fraudulent transactions or manipulated content.
- Intelligence gathering to conduct subsequent attacks.
- Impersonation of services or users across federated systems.
- Loss of auditability because client and server record different peers.
- Expanded blast radius if an arbitrary CA is trusted across many devices or organization-wide.

Not every issuer change is an attack. Renewals, CA rotations, organization-approved TLS inspection, or infrastructure changes can alter certificates. Findings must be cross-checked against change schedules and trusted distribution sources before drawing conclusions.

## 7. Countermeasures During Certificate Verification

### Never Disable Certificate Verification

Clients must verify both the trust chain and the target identity according to the protocol. Never use "trust all" configurations, callbacks that always return success, or certificate error bypass mechanisms in production environments.

If verification fails, investigate the root cause: missing intermediate CA, expired certificate, wrong SAN, outdated trust store, or revoked certificate. Fix the certificate and trust configuration through an approved process.

### Match the Target Identity According to Rules

- For DNS names, verify the target name against DNS SANs and current name-matching rules.
- For IP addresses, require an appropriate IP SAN; do not treat text strings in Common Name as an equivalent substitute.
- Apply wildcards strictly within allowed bounds; do not accept overly broad wildcards or arbitrary string matching.
- Never allow applications to silently ignore name mismatches due to proxies, redirects, or environment configurations.
- When using URI identifiers or internal service names, define clear namespaces and normalization rules.

### Controlled Trust Anchor Governance

- Add CAs only from verified sources approved by the security owner.
- Independently verify fingerprint, public key, CA identity, and distribution channel.
- Scope CAs by administrative domain, device group, or purpose where supported by the system.
- Separate test and production trust stores.
- Record the approver, justification, scope, addition date, and review date.
- Remove CAs no longer needed and assess impact before changing trust anchors.

## 8. Defense at the PKI and Organizational Levels

Trust anchor governance must be treated as part of PKI lifecycle management.

**Protecting root CAs:** restrict access, protect signing keys, control issuance workflows, and log every change. Root CAs typically hold broad authority; if keys are exposed or misused, the blast radius can be massive.

**Constraining intermediate CAs:** use Basic Constraints, Key Usage, Name Constraints, and certificate policies to bound issuance scope. Do not grant broader authority than an intermediate CA requires.

**Secure trust store distribution:** use authenticated management channels, integrity verification, and approval workflows. Never allow applications or users to arbitrarily add CAs to production trust stores.

**Inventory and reconciliation:** maintain an inventory of permitted trust anchors and reconcile it against actual configurations on servers, devices, and runtime environments. Detect rogue CAs, duplicate CAs, or obsolete CAs.

**Controlling TLS inspection:** if the organization requires TLS decryption at a proxy for security inspection, the inspection CA must be approved, scope-limited, key-protected, and transparently disclosed per policy. The proxy must enforce access controls, logging, and sensitive data handling procedures. This must never be implemented by asking users to install a CA of unknown origin.

## 9. Certificate Pinning and Its Limitations

Certificate pinning is a technique that restricts the certificates or public keys accepted for a specific service instead of relying solely on the entire public CA store. Pinning can reduce risk when an unexpected CA is added to the trust store or when a trusted CA misissues a certificate.

Pinning must be designed carefully:

- Pinning the public key (SPKI) can be more stable than pinning the full certificate when certificates renew while keeping the same key pair.
- Backup keys or pin-rotation procedures are required to avoid locking out clients if the primary key is lost.
- Pin changes must be distributed through a trusted channel with transition planning before old keys or certificates expire.
- Pinning does not replace checks for validity period, signature, intended purpose, and revocation status.
- Hardcoded pinning can cause outages if a service changes CAs or rotates keys unexpectedly.

Pinning is not mandatory for every application. Threat model, client update capability, and operational risk must be assessed. Even with pinning, applications must still verify the target identity and baseline certificate conditions.

## 10. Responding When a Rogue CA or Identity Verification Bypass Is Detected

When an unapproved trust anchor or signs of MITM are detected, simply deleting a CA file is not enough to close the incident. Scope of impact and already established connections must be evaluated.

A response workflow may include:

1. **Preserve evidence:** record timestamp, device, service, issuer, serial, fingerprint, SAN, and trust store configuration source.
2. **Contain suspicious changes:** prevent further distribution of the rogue CA; restrict or isolate affected devices per risk level.
3. **Verify provenance:** cross-check the CA fingerprint and details against the trust inventory, approval records, and independent distribution channels.
4. **Determine scope:** identify devices, applications, users, and connections that trusted that CA or bypassed identity verification.
5. **Remove unauthorized trust anchors:** execute through controlled management workflows and verify configuration updates across all relevant points.
6. **Handle affected credentials:** revoke or replace certificates, rotate private keys if potentially exposed, and invalidate related tokens and sessions.
7. **Close connections and re-authenticate:** terminate suspicious connections, clear tickets or identity caches as needed, and force new connections per policy.
8. **Review data:** determine what data may have been observed or altered; assess affected transactions and credentials.
9. **Recover and monitor:** redeploy the proper trust store, verify target identity checks, monitor for anomalous issuers/fingerprints, and document lessons learned.

If a legitimate CA was compromised, apply CA-level incident response: assess subordinate certificates, revoke or replace the CA, update trust anchors, and re-verify dependent parties. Removing a rogue CA from a single client does not resolve forged certificates issued and distributed elsewhere.

## 11. Example: Right Name but Unauthorized CA

An organization approves only the `Organization Root` CA for internal services. A device gets an `Unknown Root` CA installed via an unverified configuration bundle. An intermediary can present a certificate containing the SAN `inventory.internal.example`, signed by `Unknown Root`.

If the device checks only the SAN name and accepts any CA present in the trust store, the connection may be accepted even though the new CA violates organizational policy. Here, name checking passed while trust anchor control failed.

A proper design requires:

- Accepting only paths to CAs approved for that service domain.
- Governing CA additions through an authenticated, approved process.
- Reconciling trust stores to detect `Unknown Root`.
- Recording service certificate issuers and fingerprints to detect unplanned changes.
- If TLS inspection is needed, using an organization-managed, scope-limited inspection CA rather than an arbitrary CA.

## 12. Common Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Disabling certificate verification to fix connection errors | Accepts spoofed peers and enables MITM | Fix the chain, validity, SAN, or trust store at the root cause |
| Verifying only the CA signature while skipping target name | Certificates for other services can be substituted | Match target identity via SAN and current rules |
| Adding CAs of unknown origin to the trust store | Expands the set of accepted certificates | Verify provenance, fingerprint, approval, and restrict scope |
| Trusting a self-signed certificate because its signature is valid | Confuses self-verification with trustworthiness | Establish trust anchors via an independent administrative channel |
| Putting a test CA into production | Creates an uncontrolled certificate issuance path | Separate trust stores by environment and inventory periodically |
| Allowing overly broad wildcards | One certificate can represent unintended names | Restrict wildcards per naming rules and service profiles |
| Deleting a rogue CA without handling existing sessions | Established connections may continue using old context | Close connections, invalidate tickets/caches, and re-authenticate |
| Using pinning without a backup key | Legitimate key rotation can break client connectivity | Maintain backup pins and safe pin-update plans |
| Trusting a TLS inspection proxy without key controls | Proxy becomes a point able to read or spoof traffic | Restrict privileges, protect keys, audit, and publish policy |

## 13. Recommended Test Cases

| Test Case | Outcome to Verify |
| --- | --- |
| Valid chain, approved CA, SAN matches target name | Accept if other checks pass |
| Valid chain, but SAN does not match target name | Reject |
| Right name on certificate, but signed by untrusted CA | Reject |
| Self-signed certificate not configured as trust anchor | Reject |
| New CA added via approved process and properly scoped | Accept only certificates matching granted scope |
| Rogue CA added without authorization to trust store | Detected via reconciliation and rejected per policy |
| Application encounters certificate error | Does not automatically fall back to verification bypass mode |
| Wildcard exceeds permitted scope | Reject mismatched names |
| Valid certificate that has been revoked | Reject per status policy |
| Trust anchor removed while old connections remain open | Verify connection/ticket closure and re-verification per policy |
| Primary pin changes while backup pin is valid | Transition per plan without accepting out-of-scope CAs |
| Approved TLS inspection proxy | Only the managed inspection CA is accepted within defined scope |
| Inspection proxy or CA no longer permitted | Cease trust, close related sessions, and re-verify peer identity |

Testing must verify both device-level configurations and actual application behavior. A properly governed trust store is insufficient if a component still skips name verification; an application that checks names properly is also insufficient if the trust store has been expanded without authorization.

## 14. Defense Checklist

- [ ] Every TLS connection verifies the trust chain against an approved trust store.
- [ ] Target identity is matched via SAN and appropriate DNS/IP rules.
- [ ] No "trust all" mode or certificate error bypass exists in production environments.
- [ ] Trust anchors are added via an authenticated management channel with approval and logging.
- [ ] Test and production trust stores are separated.
- [ ] An inventory of permitted root and intermediate CAs is maintained with owners and purposes.
- [ ] Intermediate CAs have appropriate constraints on Basic Constraints, Key Usage, and name scope.
- [ ] Periodic reconciliation is performed to detect new, rogue, or obsolete CAs.
- [ ] TLS inspection, if used, is approved, scope-limited, and signing-key protected.
- [ ] Pinning, if used, has backup keys and a pin-rotation process.
- [ ] Alerts trigger when issuer, serial, fingerprint, or SAN changes unexpectedly.
- [ ] Response procedures exist for rogue CAs, compromised CAs, and suspected MITM connections.
- [ ] Mechanisms exist to invalidate established sessions, tickets, and connections when trust domains change.

## Takeaways

- TLS protects against the wrong peer only when the client verifies both the trust chain and the target identity.
- Skipping hostname/SAN verification allows clients to accept impersonated peers even though the connection is encrypted.
- Adding arbitrary trust anchors expands the set of CAs able to issue accepted certificates and enables MITM.
- A valid signature alone or a matching domain alone is insufficient to establish trust.
- Trust stores are critical security configurations requiring provenance, approval, scope limits, and inventory.
- Pinning can add control but does not replace certificate verification and requires rotation planning.
- When a rogue CA or bypassed identity check is detected, trust stores, credentials, sessions, and active connections must all be addressed.
