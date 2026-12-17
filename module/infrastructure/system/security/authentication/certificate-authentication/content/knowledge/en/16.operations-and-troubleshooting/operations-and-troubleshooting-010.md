# Diagnosing Incompatible Algorithms and Unselected Certificates

In a TLS connection, both sides must find a set of cryptographic parameters that both support and security policies permit. During certificate authentication, simply having a certificate in a store does not guarantee it will be selected for a connection. The certificate must also fit the role, target identity, signature algorithm, key type, intended purpose, issuing chain, and peer requirements sent during the handshake.

Consequently, a "no certificate selected" error can stem from multiple layers: no matching candidate, candidates filtered out by EKU/KU or CA, non-overlapping algorithms, inaccessible private keys, or certificate selection config mismatching SNI and target identity. Pinpoint the exact failing step before altering configuration. This content applies to PKI and TLS authentication generally, independent of programming language and deployment platform.

## 1. Distinguishing TLS Negotiation from Certificate Selection

A TLS handshake involves several related yet distinct decisions:

- **Protocol version negotiation:** both sides choose a supported, policy-approved TLS version.
- **Cipher suite and key parameter negotiation:** both sides choose cipher suites, groups/curves, signature algorithms, and parameters permitted by the TLS version.
- **Certificate selection:** the authenticating side picks a certificate and matching key satisfying peer requirements and local policy.
- **Certificate verification:** the receiving peer checks trust chain, identity, validity, revocation status, KU/EKU, and other constraints.
- **Proof of private key control:** the presenting side proves ability to use the corresponding private key, typically via a handshake signature.

Successfully picking a cipher suite does not mean the certificate fits. Likewise, a certificate may exist in the store while the handshake still fails due to no common signature algorithm or an unusable private key.

In TLS 1.3, cipher suites primarily govern symmetric encryption and HKDF hash functions; certificate key types and authentication signatures are negotiated separately. Therefore, never diagnose TLS 1.3 solely by looking at cipher suite names. In TLS 1.2, certain cipher suites also express authentication and key exchange methods, so account for differences between the two versions.

## 2. Algorithm Categories Requiring Compatibility

A session can fail if both sides lack a shared option across one or more of these categories:

| Category | Compatibility Requirement | Example Problem |
|---|---|---|
| TLS version | Enabled and permitted versions | One side allows only TLS 1.3 while the other supports only TLS 1.2 |
| Cipher suite | Supported encryption and hash suite | No shared cipher suite left after applying policy |
| Signature schemes | Signature algorithms used in handshake and key proof | Peer accepts only ECDSA while selected certificate uses RSA, or vice versa |
| Certificate signing algorithm | Algorithm used to sign certificates in chain | Intermediate or leaf signed with a policy-banned algorithm |
| Supported groups | Supported key exchange groups or curves | No common group for ECDHE, or EC key uses an unpermitted curve |
| Key type and size | Key type, length, parameters, and strength | RSA key too short, unsupported curve, or invalid parameters |
| CA algorithms | Algorithms and constraints of CAs in path | Chain contains signatures using disabled algorithms |
| Local policy | Minimum security level, providers, and crypto config | Algorithm supported by library yet prohibited by organizational policy |

Not all categories are negotiated in the same message or identically across TLS versions. Determine the protocol version and handshake step before concluding a specific parameter caused the failure.

## 3. Signature Schemes and Certificates

Signature schemes specify how handshake signatures are generated and verified, including algorithm and parameters. Common examples include RSA-PSS, ECDSA with a suitable curve, or EdDSA where supported by TLS version and implementation.

In TLS 1.3, the client sends `signature_algorithms` listing signature algorithms supported for relevant handshake signatures. The `signature_algorithms_cert` extension, if sent, specifies signature algorithms accepted on certificates in the chain; if absent, protocol rules define how `signature_algorithms` applies. Read each extension and its role accurately instead of lumping all signature errors together.

Common scenarios:

- Certificate holds an RSA key while policy or peer allows only signature schemes that key cannot produce.
- Certificate holds an EC key whose curve or signature scheme is unsupported.
- Certificate was signed by a CA using an algorithm rejected by the peer.
- End-entity certificate fits, yet an intermediate certificate in the chain uses a prohibited algorithm.
- Private key resides inside a key protection device supporting only certain signing operations, omitting the scheme demanded by handshake.

Note that the certificate-signing algorithm and the handshake proof-of-possession signing algorithm apply at two separate points. A certificate can be signed by a CA using RSA while carrying the subject's EC public key; verifying the CA signature and signing `CertificateVerify` each require their respective algorithms.

## 4. Supported Groups and Key Types

In configurations using ECDHE key exchange, both sides need a commonly supported group. The `supported_groups` list advertises groups a party can use in protocol context. Without overlap, the handshake can fail even with valid certificates.

Do not confuse key-exchange groups with certificate key types. A session can use ECDHE for session key agreement while the server certificate uses RSA for authentication signatures. Supporting the same key-exchange group does not automatically prove certificate or handshake signatures are compatible.

Check these factors:

- What type is the certificate's public key: RSA, EC, EdDSA, or another supported type?
- Do key length and parameters satisfy security policy?
- If EC, is the curve supported by both peer and crypto provider?
- Can the private key perform signing under the required scheme?
- Do session key-exchange groups overlap?
- Are there group or provider differences between test and production configs?

## 5. Conditions for Selecting a Certificate

Selecting a certificate requires more than the file existing. Certificate selectors typically evaluate a set of criteria to find eligible candidates.

### Role and Purpose

- Server certificates must fit server authentication roles per profile and policy.
- Client certificates must fit client authentication roles, usually involving EKU `clientAuth` if required by profile.
- Key Usage must permit actual operations; e.g., authentication signing requires `digitalSignature` when KU is present and policy applies.
- CA certificates must meet Basic Constraints and appropriate KU when used to verify or issue subordinate certificates.

### Identity and Target Name

For server certificates, SAN must match the DNS name or IP address the client connects to per verification rules. If a server holds multiple certificates, selection may depend on SNI (Server Name Indication), name type, tenant, or virtual host config.

For client certificates, the server may send a list of acceptable CAs or algorithm hints. Clients may filter out candidates outside the requested CA scope. The CA list is an input to certificate selection; do not treat it as an exhaustive list of every trusted CA across all implementations.

### Chain, Validity, and Status

Candidates may be disqualified if not yet valid, expired, revoked, missing required intermediates, or unable to build a path under policy. Some selectors filter these conditions upfront before sending; others pick first and leave the peer to verify and reject. Inspect both sender selection logs and receiver verification logs.

### Private Key Usability

The public certificate may exist while its matching private key is unusable. For example, key file missing, insufficient file permissions, key protection device locked, invalid PIN, crypto provider missing operation support, or key disabled. This differs from a missing certificate.

## 6. Why Does the Client Fail to Pick a Client Certificate?

When the server requests a client certificate, the client searches its configured certificate store or identity source. Candidates may be excluded because:

- No certificate is installed or bound to the connecting identity.
- Certificate does not chain to a requested CA or match the server's CA hint list.
- EKU does not include `clientAuth` per profile.
- KU prohibits the required signature operation.
- Key algorithm or signature scheme is incompatible with the server's accepted list.
- Certificate is expired, not yet valid, or revoked under policy.
- Corresponding private key is missing, inaccessible, or cannot sign.
- Client config selects the wrong store, alias, identity, or environment.
- Certificate can be chosen, yet the intermediate chain is sent incompletely.

In some TLS contexts, the client may send an empty Certificate message if no suitable candidate is found. If the server mandates client auth, the server rejects the handshake. If the server allows optional client auth, the handshake may continue without a certificate-authenticated client identity. Applications must never treat the latter case as mTLS-authenticated.

## 7. Why Does the Server Fail to Pick a Server Certificate?

A server may hold multiple certificates across domains, key types, or client populations. Upon receiving ClientHello, the server selects a certificate fitting the connection request.

Causes of selection failure include:

- No certificate matches the requested SNI or service name.
- Certificate SAN omits target name or has an unsuitable wildcard.
- No certificate has a key type or signature scheme supported by the client.
- Certificate or CA chain uses an algorithm no longer permitted by policy.
- Certificate is invalid or revoked under deployment policy.
- Private key is unavailable in keystore, HSM, or provider.
- Virtual host, listener, or tenant config references the wrong certificate.
- New certificate installed while process has not reloaded config or retains stale cache.

When a server holds multiple certificates, logs should record selection criteria and why each candidate was eliminated in sufficient diagnostic detail. Never log solely "handshake failure," which hides whether failure stemmed from SNI, algorithms, chains, or key access.

## 8. Distinguishing Certificate Selection Errors from Verification Errors

Both sides can record different errors during the same connection:

| Observation | Likely Source Layer | Questions to Check |
|---|---|---|
| Client sends no certificate | Client-side certificate selection | Are candidates present? Why was each excluded? |
| Client sends cert, server reports untrusted | Server-side verification | Are trust anchor, intermediate chain, issuer, and policy accurate? |
| Server presents no suitable certificate | Server-side certificate selection | Do SNI, SAN, key type, and signature schemes overlap? |
| Certificate sent, handshake signature fails | Proof of private key possession | Does private key match and can provider sign with the scheme? |
| Valid cert, wrong target name | Receiver-side identity verification | Does SAN match actual DNS/IP name? |
| Certificate has unsuitable EKU/KU | Purpose validation | What purpose does profile require and what does cert permit? |
| No shared cipher suite or group | Session parameter negotiation | Do TLS versions, cipher suites, and supported groups overlap? |

A failure on the receiving end does not prove the sender picked wrongly. For example, a client may send the right certificate while the server lacks trust in its issuing CA. Conversely, a server may send a CA-valid certificate that the client rejects for target name mismatch.

## 9. Ordered Diagnostic Workflow

To avoid changing multiple settings at once, investigate in order from protocol layer down to certificates and keys.

1. **Gather context:** timestamp, client/server, hostname or SNI, target address, expected TLS version, and failing handshake step.
2. **Identify which side failed to select:** did client omit client cert, or did server omit server cert? Inspect handshake messages and logs from both sides if available.
3. **Determine TLS version:** avoid applying TLS 1.2 assumptions to TLS 1.3 or vice versa.
4. **Check negotiated parameters:** versions, cipher suites, signature schemes, supported groups, and policy limits.
5. **Inspect certificate candidates:** right role, SAN, EKU, KU, validity, revocation status, and chain.
6. **Inspect private key:** does key exist, match the certificate, have access rights, and support required signing operations?
7. **Check contextual selection:** SNI, requested CA list, alias, tenant, listener, and active certificate store.
8. **Compare configs on both sides:** algorithm lists, trust stores, certificates, and providers between working and failing environments.
9. **Change one factor at a time:** adjust algorithms or certificates only after pinpointing root cause; avoid re-enabling weak algorithms solely to pass handshakes.
10. **Re-verify:** test valid connections, wrong certificates, unsupported algorithms, and no-candidate scenarios.

## 10. Diagnostic Data to Collect

Useful data includes:

- Negotiated TLS version or last completed handshake step.
- Selected cipher suite and key exchange group, if reached.
- Signature schemes advertised or accepted by each side, as permitted in logs.
- SNI and normalized target identity type.
- Required certificate role: server or client.
- Issuer, serial, fingerprint, key type, key size, and validity of evaluated candidates.
- EKU, KU, SAN, and chain check outcomes as metadata.
- CA list or hints requested by peer, if any.
- Private key access status and signing operation outcomes, without key material.
- Reason code for each disqualified candidate and final result.
- Active config version, trust store, cryptographic policy, and provider.

Never log private keys, passphrases, PINs, PSKs, TLS traffic secrets, or decryption material. For deep diagnostics, use structured logs and approved investigation workflows; never enable secret-dumping modes in production.

## 11. Diagnostic Examples

### Example A: Client Holds RSA Cert While Server Accepts Only ECDSA

A server sends a client certificate request under a signature schemes policy allowing only ECDSA groups. The client holds a valid RSA certificate and no other candidate. Finding no match, the client sends an empty Certificate message or fails protocol auth.

Remediation: inspect actual signature schemes and policy. Issue or configure a client certificate with a fitting key and algorithm if genuinely required. Never downgrade policy to weak algorithms merely to accept existing candidates.

### Example B: Client Cert Has Right Key Yet Wrong EKU

A client holds an unexpired certificate from a trusted CA with an accessible private key. However, EKU lists only `serverAuth` while profile demands `clientAuth`.

Remediation: request a certificate with the right purpose. Never skip EKU checks on the server, as doing so permits certificates issued for another role outside intended bounds.

### Example C: Server Holds Right Cert Yet SNI Mismatches

A server stores certificates for `api-a.example` and `api-b.example`. The client sends SNI `api-c.example`. Virtual host configuration holds no certificate for that name, so the server finds no matching candidate or returns a mismatching default certificate.

Remediation: inspect client-sent SNI, listener/virtual host mapping, and certificate SANs. If `api-c.example` is a valid service name to serve, issue and deploy the right certificate, then verify from the client.

### Example D: Certificate Selected Yet Private Key Cannot Sign

A client finds a matching client certificate in its store. When the handshake demands `CertificateVerify`, the key protection device is locked or the provider does not support the negotiated signature scheme. The certificate is selected, yet proof of key possession cannot be generated.

Remediation: check device state, access rights, provider, supported algorithms, and signing capability. Never export private keys to files to bypass hardware key-device errors.

### Example E: Certificate Chain Uses Policy-Banned Algorithm

An end-entity certificate has fitting key and purpose, yet an intermediate certificate in the chain was signed using a policy-prohibited algorithm. The peer rejects the path despite the valid-looking end-entity certificate.

Remediation: pinpoint the exact chain certificate with the disallowed algorithm and schedule reissuance or replacement of that intermediate CA. Never weaken global policy when only one chain branch is defective.

## 12. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only cipher suites | Misses signature schemes, key types, or cert signing algorithms | Inspect every parameter group per TLS version |
| Assuming any cert in store will be selected | Fails to see why candidates are disqualified | Log selection criteria and reason codes per candidate |
| Providing only RSA certs when policy mandates another scheme | Client finds no suitable certificate | Issue certs/keys aligned with policy and peer support |
| Bypassing checks for wrong EKU or KU | Certificates used in wrong roles | Issue certs with right profiles and preserve purpose checks |
| SNI mismatching SAN or virtual host | Server picks misnamed default cert or none | Align SNI, SAN, and listener config |
| Missing intermediate CA | Peer cannot build chain | Configure proper chain delivery and verify path |
| Inaccessible private key | Certificate found yet cannot produce signatures | Check permissions, key protection device, and provider |
| Enabling weak algorithms to force success | Lowers overall system security | Pinpoint incompatible component and upgrade/reissue cert |
| Applying TLS 1.2 config assumptions to TLS 1.3 | Misdiagnoses parameter groups | Read actual protocol version and handshake extensions |
| Checking logs from only one side | Confuses selection failures with verification failures | Collect logs and handshake traces from both client and server |

## 13. Recommended Test Cases

| Case | Expected Verification |
|---|---|
| Both sides share TLS version and parameters | Negotiation succeeds per policy |
| No shared cipher suite | Handshake rejected with appropriate negotiation reason |
| No shared signature scheme | Incompatible certificate not selected or used; accurate cause logged |
| No shared supported group when ECDHE needed | Handshake fails at key exchange, not misclassified as cert error |
| Client holds multiple certs, only one qualifies | Right candidate selected by CA, EKU/KU, and algorithm |
| No qualifying client certificate | Client sends no matching cert; server handles per mandatory/optional policy |
| Client cert with wrong EKU | Candidate disqualified or server rejects verification |
| KU missing bit needed for auth signature | Rejected per profile with reason code logged |
| Server holds multiple certs and SNI matches one | Server selects certificate with matching SAN |
| SNI matches no certificate | Misnamed default certificate not accepted outside policy |
| Cert selected yet private key inaccessible | Key/provider error detected, not misclassified as missing cert |
| Chain missing intermediate or using banned algorithm | Exact offending chain element identified |
| Certificate expired or revoked | Candidate is not used |
| Production config differs from test config | Logs and comparison expose trust store/policy/provider differences |
| Planned migration from RSA to ECDSA cert | Compatibility verified across supported clients with transition plan |

Tests should run against real client/server combinations, not just one deployment pair. Record TLS versions, signature schemes, groups, selected certificates, and rejection reasons. Never verify only that handshakes succeed; confirm the selected certificate carries the right identity and purpose.

## 14. Troubleshooting Checklist

- [ ] Identified which side failed to select or rejected the certificate.
- [ ] Recorded TLS version and handshake step where failure occurred.
- [ ] Checked cipher suites, signature schemes, and supported groups separately.
- [ ] Identified key type, key size, and signature algorithm of candidate certificates.
- [ ] Checked EKU, KU, SAN, validity, and revocation status.
- [ ] Checked peer-sent CA lists/hints and how candidates are filtered.
- [ ] Checked SNI, virtual hosts, listeners, aliases, and actual certificate stores.
- [ ] Confirmed private key exists, is accessible, and supports required signing operations.
- [ ] Checked full chain and signing algorithms of every certificate in the chain.
- [ ] Compared configurations across both sides and across environments with differing behavior.
- [ ] Recorded clear reason codes without logging private keys or session secrets.
- [ ] Changed one factor at a time and retested both passing and rejecting cases.
- [ ] Did not enable weak algorithms or skip verification solely as a temporary workaround.

## Key Takeaways

- Certificate selection, TLS parameter negotiation, certificate verification, and proof of key possession are separate steps.
- In TLS 1.3, cipher suites do not determine certificate key types; inspect signature schemes and supported groups separately.
- A certificate is selected only when it satisfies role, identity, EKU/KU, chain, algorithm, and private key accessibility requirements.
- Clients may send no certificate when no candidate meets server CA or algorithm demands.
- Servers may pick wrongly or fail to pick due to SNI, SAN, key types, signature schemes, or listener configs.
- A selected certificate can still fail when its private key is inaccessible or cannot generate the required signature.
- Diagnose using two-sided logs and specific reason codes; never relax weak algorithms or disable verification to mask root causes.
