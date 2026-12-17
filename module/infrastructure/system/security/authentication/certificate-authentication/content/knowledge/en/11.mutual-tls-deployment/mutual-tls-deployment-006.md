# Certificate Selection CA Hints Do Not Replace Authorization Policy

In mutual TLS authentication (mTLS), the server can request that the client present a certificate to prove its identity. A client may manage multiple certificates: certificates issued by public CAs, internal certificates, device certificates, or certificates belonging to different environments. To help the client choose an appropriate certificate, the server can send a list of accepted CA names in the certificate request message.

This list is typically represented via the `certificate_authorities` extension in `CertificateRequest`. It helps the client filter and choose a certificate whose issuance chain matches the server's request. However, a CA appearing in the list does not prove a specific certificate is valid, does not verify subject identity, and does not grant resource access permissions. After receiving the certificate, the server must still verify the chain, identity, subject status, and enforce a separate authorization policy.

This lesson explains the role of the CA list in mTLS, how the client uses it during certificate selection, how the server verifies the received certificate, and why authentication must be separated from authorization. The content falls within general security, independent of programming language and deployment platform.

## 1. Context: A Client May Have Multiple Certificates

A client may represent multiple identities or purposes. For example, the same entity may hold:

- A user authentication certificate within an organization.
- A workload authentication certificate within an internal namespace.
- A device certificate issued by a device management system.
- A certificate used in a testing environment.
- A certificate used for another protocol or cryptographic purpose.

When the server requests client authentication, the client must select a certificate suited to the current request. Sending the wrong certificate can cause the handshake to fail because the certificate lacks the right purpose, its CA chain is unaccepted, or its identity does not match server policy.

The server can send a CA list to indicate the issuers it expects to accept. The client uses that information as a selection signal before sending `Certificate`. The list reduces the likelihood of the client sending a certificate from an unrelated PKI domain, especially when the client holds multiple certificates.

### Conceptual Flow in mTLS

```text
Client                                      Server
------                                      ------
ClientHello  ------------------------------->
                         <------------------- ServerHello
                         <------------------- Certificate (server)
                         <------------------- CertificateVerify
                         <------------------- Finished
                         <------------------- CertificateRequest

Certificate (client)  ---------------------->
CertificateVerify     ---------------------->
Finished              ---------------------->

Server verifies client chain and identity
Server checks status and authorization policy
```

The diagram only illustrates message roles; specific ordering and messages depend on the TLS version, authentication flow, and when client authentication is requested. In TLS 1.3, `CertificateRequest` is sent during the handshake or in a protocol-supported post-handshake authentication context. The core point is that the CA list is sent before the client selects and presents a certificate.

## 2. What Is `certificate_authorities`?

In TLS, the `certificate_authorities` extension carries a list of Distinguished Names (DNs) of CAs that the requesting party indicates it can accept. In mTLS, the server can include this extension in `CertificateRequest` so the client knows which CAs fit the server's authentication policy.

The CA names in the list are typically used to guide certificate selection based on issuance relationships. The client can examine the direct issuing CA or CAs in the certificate chain it can send. Exact matching depends on chain structure, available certificates, and protocol rules.

### What Does This List Help the Client Do?

- Filter out certificates whose issuance chain does not match any CA stated by the server.
- Prioritize certificates belonging to the PKI domain the server expects to accept.
- Avoid sending certificates unrelated to the current service or environment.
- Reduce failed handshake attempts caused by picking the wrong certificate.
- Limit unnecessary disclosure of multiple certificates over a connection.

The list is protocol-level selection guidance. It is not cryptographic proof that a CA is authorized to authenticate every identity, nor is it an authorization decision for the client.

### The List Contains CA Names, Not Allowed Accounts

A Distinguished Name identifies a CA's name in certificate structure. It does not enumerate users, workloads, devices, or roles permitted access. If a CA issues certificates for multiple subject groups, relying solely on the CA name will not distinguish among those groups.

For example, an internal CA may issue certificates for both employees and servers. A CA appearing in `certificate_authorities` does not mean every employee and every server issued a certificate by that CA may call an administrative API. The server must inspect the specific identifier in the certificate, map it to a subject record, and evaluate that record's permissions.

## 3. The CA List Is a Selection Signal, Not a Trust Store

A client receiving a CA list in `CertificateRequest` should not treat that list as a new trust store to install or trust automatically. The list sent by the peer only describes CAs the peer named in its request. The client must continue using its own trust policy and certificate store to evaluate certificates it intends to present.

Similarly, the server cannot rely on a CA being listed to skip certificate path verification. The server needs independently governed trust anchors and verification policies. A CA name in the request does not replace the CA's public key, certificate signatures, CA constraints, or trust-anchor distribution procedures.

| Component | Purpose | What It Does Not Prove |
|---|---|---|
| CA list in `CertificateRequest` | Guides client to select a certificate with matching issuer/chain | Does not prove a specific certificate is valid or the client has access permissions |
| Server Trust Store | Contains trust anchors and trust basis used to verify paths | Does not alone determine the subject's account or business permissions |
| Client certificate chain | Links the client's public key to CAs in the path | Does not itself prove the client controls the private key or is authorized |
| CertificateVerify | Proves private key usage rights and binds to handshake transcript | Does not itself prove the account is active or the action is allowed |
| Authorization policy | Decides what a subject may do to which resources | Does not replace prior cryptographic verification steps |

### CA Names Are Not Unique Cryptographic Identifiers

A DN is a structured name, not signature proof. Different CAs in different PKI domains can share the same DN. Therefore, a single DN string should not serve as the sole basis for trusting a CA. Verification must rely on the path, public key, signatures, trust anchor, and configured policy.

A CA name can also appear at multiple tiers in a path. The client should examine the actual certificate chain and path-building capability, rather than matching a single name field and assuming the certificate fits.

## 4. How the Client Selects a Certificate

Upon receiving `CertificateRequest`, the client may hold multiple certificates and private keys. Selection must weigh the entire request, not just CA names in the list.

Factors typically considered:

1. Does the certificate's intended use match client authentication?
2. Is the certificate still valid and not known by the client to be revoked?
3. Can the certificate chain link to a CA stated by the server or determined by policy?
4. Is the public key compatible with signature schemes supported by the server?
5. Does the certificate have suitable Key Usage and Extended Key Usage?
6. Does the identity in the certificate belong to the right organization, tenant, environment, or service?
7. Does the client have permission to use the corresponding private key in the current session?
8. Does local policy permit disclosing this certificate to the connected server?

### Selection Example

A client manages three certificates:

| Certificate | Issuer | Purpose | Scope |
|---|---|---|---|
| C1 | Internal HR CA | User authentication | Employees |
| C2 | Internal Workload CA | Workload authentication | Services and workloads |
| C3 | Testing CA | Testing | Isolated environment |

A server dedicated to workloads sends a CA list matching the Internal Workload CA. The client should prioritize C2 if the certificate, key, and identity satisfy the remaining conditions. C1 may chain to a different internal CA and C3 belongs to a test environment; they should not be sent merely because they reside in the same certificate store.

If the client has no suitable certificate, it may send an empty `Certificate` message in flows permitted by the protocol. The server must handle the result per policy: it may allow continuing if client authentication is optional, or terminate the handshake/deny access if authentication is mandatory. Absence of a certificate must never be interpreted as an authenticated identity.

## 5. What Must the Server Verify After Receiving a Certificate?

The CA list only aids selection before the client sends a certificate. Once a certificate is received, the server must perform independent verification according to its policy.

### Certificate Chain Verification

- Verify signatures on the client certificate and every intermediate CA.
- Build a path to a trust anchor accepted by the server.
- Check validity periods of involved certificates.
- Check Basic Constraints, Key Usage, Name Constraints, and other constraints.
- Check algorithms, key types, and strength against policy.
- Check revocation status as required.
- Verify certificate intended usage aligns with client authentication.

The server must not consider a CA listed in the request automatically trusted if the actual path is invalid or fails to terminate at a configured trust anchor. If the organization wants to restrict certificates to a specific CA set, that restriction must be enforced in path-validation config or a dedicated policy.

### CertificateVerify Verification

In TLS, the client must prove the right to use the private key corresponding to the public key in the certificate. The server verifies the `CertificateVerify` message against the handshake transcript and negotiated signature scheme. A client sending a certificate with a valid CA signature does not prove the client holds the private key.

If `CertificateVerify` is invalid or absent in a flow requiring it, the server must not treat the client as having proven key control. Checking the certificate and checking `CertificateVerify` are two distinct steps.

### Client Identity Verification

After verifying the chain and key control, the server must read the identity attribute per profile, such as URI, SAN, or an organization-managed identifier. The attribute must map to a unique internal identity within the right tenant or administrative domain.

Do not infer identity from the CA name or solely from the Subject field. The same CA can issue certificates to many subjects; display names may collide or change. Policy must specify which attribute is the primary identifier, which source verifies it, and how missing or multi-valued attributes are handled.

## 6. Why Doesn't a CA List Replace Authorization Policy?

Authentication answers "who is connecting and is the proof trustworthy?" Authorization answers "which actions is this subject permitted to perform on which resources?" Both questions must be handled separately.

A client may:

- Have a certificate issued by a CA in the list.
- Have a valid certificate chain to a trust anchor.
- Prove private key usage rights via `CertificateVerify`.
- Have an accurately mapped identity.
- Have an active account.

Yet the client may still lack permission to call an API, read another tenant's data, or perform administrative actions. Presence in the CA list grants no roles, groups, permissions, or privileges.

### Complete Decision Flow

```text
Server sends CertificateRequest
          |
          v
CA list helps client choose certificate
          |
          v
Client sends Certificate and CertificateVerify
          |
          v
Server verifies chain and trust anchor
          |
          v
Server verifies CertificateVerify
          |
          v
Server matches client identity
          |
          v
Check account/subject status
          |
          v
Authorization policy evaluates action/resource
          |
          v
Allow or deny
```

If any mandatory authentication step fails, the connection must not be considered certificate-authenticated. If authentication succeeds but authorization policy denies, the client is still not permitted to perform the action.

## 7. Designing Authorization Policy After mTLS

After authenticating the client, the server must map identity to permissions according to current policy. Permissions can depend on:

- Stable identifier of the user, device, or workload.
- Organization, tenant, namespace, or environment.
- Roles and groups governed in an authoritative source.
- Specific resource and action being requested.
- Account, device, or workload status.
- Session context, authentication assurance level, and risk conditions.
- Certificate validity, scope, and purpose.

### Principle of Least Privilege

Grant only the permissions needed for the task. A workload certificate issued by an internal CA should not by default receive system-wide administrative privileges. A valid user certificate should not automatically be treated as a member of every group. Permissions must come from authorization policy and authoritative identity data.

### Identity Mapping Does Not Equal Authorization

Mapping a certificate to an account only identifies the corresponding internal subject. Afterward, the system still needs to verify that the account is active and has specific permissions. If mapping relies on a non-unique attribute or an overly broad CA name, a certificate may be mistakenly assigned to another account.

For example, two workloads in two tenants are issued certificates by the same CA. The server must verify the namespace and tenant in the identifier, then apply per-tenant permissions. Permissions must never be granted simply because the issuing CA is an accepted internal CA.

## 8. Relationship Between the CA List and the Server Trust Store

The CA list sent to clients and the trust store used for server-side verification should be managed consistently, though they serve different functions.

| Aspect | CA List in Request | Server Trust Store / Verification Policy |
|---|---|---|
| Direct user | Client selecting certificate | Server verifying client chain |
| Data typically represented | DNs of CAs stated as accepted | Trust anchors and verification config |
| Time of effect | Before client sends certificate | After server receives certificate and during validation |
| Role | Hints or expresses CAs the server expects to accept | Decides which paths are actually trusted |
| Grants business permissions? | No | No; authorization is a separate step |

If the CA list and trust store fall out of sync, clients may pick certificates the server cannot verify, or skip certificates the server could actually accept. This causes compatibility failures, extra connection retries, and diagnostic difficulty.

### Controlled Synchronization

- Identify permitted trust anchors for each client type and purpose.
- Generate a CA list matching the set of certificates the server can actually verify.
- Update the list when CAs are rotated, added, or removed.
- Test valid and invalid certificates after every change.
- Monitor errors where clients fail to find a suitable certificate and where servers fail to build paths.
- Do not use the CA list to bypass trust-anchor approval workflows.

A CA list cannot express full fine-grained policies such as namespace, subject type, account status, or business permissions. Those conditions must be enforced at their respective layers.

## 9. Intermediate CAs, Root CAs, and Certificate Chains

When selecting a certificate, the client must consider the chain it can send and paths the server can build. A listed CA may be a root CA or an intermediate CA depending on configuration and PKI structure. Clients should not inspect only the subject certificate's Issuer and ignore upper CAs.

### Chain Example

```text
Client certificate
       |
       v
Intermediate CA: Workload Issuing CA
       |
       v
Root CA: Organization Root CA
       |
       v
Server-configured trust anchor
```

The server can advertise CA names it accepts so the client picks a certificate with a matching path. However, the server still must check signatures and constraints on every certificate. A matching CA name in the list does not replace public key verification or actual path validation.

### Cross-Signing and Multiple Paths

An intermediate CA may have multiple certificates or be cross-signed by different CAs. The same subject certificate may have multiple candidate paths. The CA list helps the client pick a chain suitable for the environment, while the server must verify the selected path against current trust anchors and policies.

A path should not be accepted merely because it contains a DN appearing in the list. Signatures, CA constraints, validity, algorithms, purpose, and trusted termination point must all be verified.

## 10. The CA List May Be Empty or Omitted

Not every certificate request supplies a specific CA list. Depending on the TLS version and configuration, the extension may be absent or the list may not offer a useful filter for the client.

When no list is present:

- The client must still select a certificate according to authentication requirements, signature schemes, purpose, and local policy.
- The server must still verify the certificate against its trust store and policy.
- The absence of a list must not be interpreted as the server accepting every CA.
- A client sending a certificate outside the list (when a list is present) must not be interpreted as automatic authorization.

Server policy must define whether client authentication is mandatory or optional. If mandatory and the client presents no suitable certificate, the server must reject authentication completion or deny actions requiring an authenticated identity. If optional, the server may continue in an unauthenticated state, but must not grant permissions requiring mTLS.

## 11. Compatibility and Certificate Selection

The CA list is only one factor in certificate selection. A client may possess a certificate from a listed CA yet be unable to use it because the key is incompatible with signature schemes, the certificate lacks the right EKU, the private key is unavailable, or the profile fails requirements.

Common reasons no suitable certificate is found:

- No certificate from the CA or chain stated by the server.
- Certificate is expired or known by the client to be revoked.
- Certificate does not permit client authentication via Key Usage/EKU.
- Key type or signature algorithm is incompatible with supported schemes.
- Client lacks permission to use the private key or the key-protection device is unavailable.
- Certificate belongs to another tenant, environment, or purpose.
- Client lacks sufficient intermediate CAs to build the chain the server requires.

Servers and clients should have diagnostic workflows distinguishing these cases. Errors should not be resolved by accepting all certificates or disabling chain validation.

## 12. Risks of Misusing the CA List

| Design Mistake | Possible Consequence | Control |
|---|---|---|
| Treating a listed CA as access permission | All subjects issued by that CA may receive overly broad permissions | Map identities and authorize separately |
| Checking only CA DN | Different CAs with identical DNs could be confused | Verify path, signatures, and trust anchor |
| List out of sync with trust store | Client selects certificates server cannot verify or misses suitable ones | Sync configurations and test both sides |
| Putting too many CAs in the list | Client may pick wrong-domain certificate or leak extra information | Scope by service, purpose, and environment |
| List too narrow or outdated | Clients fail to find certificates after CA rotation | Version management and CA transition plan |
| Skipping EKU/KU | Wrong-purpose certificates still get used | Enforce profile checks on client and server |
| Not verifying CertificateVerify | Copied certificates could be presented without private keys | Verify proof of key control in handshake |
| Authenticating without authorizing | Valid subjects can access out-of-scope resources | Enforce authorization by action and resource |
| Using one CA for multiple subject types without distinction | Users, devices, and workloads can get conflated permissions | Map by identifier, namespace, and subject type |
| Not handling empty certificates | Unauthenticated connections treated as authenticated | Explicitly define mandatory vs. optional client auth |

### Internal Information Disclosure Risk

The CA list can reveal organization names, internal CA structures, or PKI domains used by the server. In some environments, this information lets outsiders infer how the organization manages identities. Advertise only the CAs necessary for certificate selection and evaluate information exposure before sending a broad list.

Large lists also increase message size and can affect compatibility or performance. Keep the list to the necessary minimum, avoiding putting every CA across the entire organization into every `CertificateRequest`.

## 13. Change Management During CA Rotation

When an organization replaces a CA, adds a new CA, or removes an old CA, both the CA list sent to clients and the server-side verification policy must be updated on schedule.

A change process may include:

1. Identify services, client groups, and certificates dependent on the current CA.
2. Vet and approve the new trust anchor or CA per PKI governance.
3. Update the server's trust store and verification policy.
4. Update the CA list in `CertificateRequest` so clients can select new certificates.
5. Distribute new certificates or chains to clients over controlled channels.
6. Test new certificates, new paths, and old certificate cases.
7. Monitor the rate of migrated clients and certificate-selection errors.
8. Close the transition window and remove the old CA from the list and trust store per policy.

Do not remove an old CA from the list before required clients have new certificates, unless the old CA is compromised and must be distrusted urgently. Conversely, do not keep an old CA indefinitely just to avoid compatibility failures. Transition windows must have deadlines and owners.

## 14. Example: Internal API Using mTLS for Workloads

An internal API permits only registered workloads to connect via mTLS. The organization has one CA for workloads and another CA for users. The API server sends `CertificateRequest` with a CA list matching the workload domain.

The client manages both workload certificates and user certificates. Based on the CA list, the client selects the workload certificate with the matching EKU and issuance chain. The client sends the certificate along with required intermediate CAs and generates `CertificateVerify` with the corresponding private key.

The server performs these steps:

1. Verify the certificate path to an approved trust anchor for workloads.
2. Check validity, revocation status, KU/EKU, and algorithms.
3. Verify `CertificateVerify` to prove the client can use the private key.
4. Read the workload URI identifier and map it to a registration record.
5. Check that the workload is still active and belongs to an allowed tenant.
6. Evaluate whether the workload has permission to call the API and specific action.

If the client sends another certificate issued by the workload CA belonging to a workload without permission to call the API, the server must still deny the action. If the client sends a user certificate from an inappropriate CA, the handshake may fail during chain or purpose verification. If the CA list is configured too broadly, the client might pick the wrong certificate; nevertheless, the server must reject it if it fails independent checks.

This example shows that the CA list helps the client choose the right certificate type, while final decisions rely on trust chain, key proof, identity, status, and permissions.

## 15. Diagnostic Workflow When Clients Fail to Select a Certificate

When a client sends no certificate or sends an unsuitable certificate, check layer by layer:

1. Did the server send `CertificateRequest` in the right authentication flow?
2. Is `certificate_authorities` present, and do the DNs in the list match expected configuration?
3. Does the client hold any certificate matching the chain or CA?
4. Is the certificate valid and does it have an appropriate client-authentication purpose?
5. Are key type and signature schemes compatible?
6. Does the client have permission to use the private key and can it generate `CertificateVerify`?
7. Does the client-sent certificate chain include sufficient intermediate CAs?
8. Are the server's trust store and verification policy synchronized with the CA list?
9. Is the server requiring mandatory or optional authentication?
10. If the certificate was accepted at TLS, did identity mapping and authorization policy deny for separate reasons?

User-facing error messages may be generalized, while admin logs should distinguish no-matching-certificate errors, chain errors, `CertificateVerify` failures, identity mismatches, and insufficient permissions. Do not relax trust stores or grant broad permissions just to mask certificate-selection errors.

## 16. Testing Matrix

Testing must prove that the CA list aids selection without altering mandatory authentication and authorization checks.

| Scenario | Expected Outcome |
|---|---|
| Client has certificate from listed CA, valid chain, right purpose | Client can select; server proceeds with full verification |
| CA is in list, but certificate is expired | Server rejects certificate |
| CA is in list, but chain signature is invalid | Server rejects |
| Certificate has right CA, wrong EKU | Rejected per purpose policy |
| Certificate has right CA and is valid, but identity is outside expected tenant | Mapping or authentication rejected per policy |
| Client has certificate from CA not in list | Client selects per signal and policy; server decides per actual trust store and policy, no automatic grant |
| CA DN collides, but key/path differs | Only paths verified by the trust store are accepted |
| Client lacks suitable certificate | Handled per mandatory vs. optional client auth policy |
| Invalid CertificateVerify | Key-control proof rejected |
| Valid certificate and right identity, but account is locked | Rejected per subject status |
| Valid certificate and active account, but lacks API permission | Rejected at authorization step |
| CA list out of sync after CA rotation | Detected via compatibility tests and certificate-selection logs |
| List contains testing CA in production environment | Misconfiguration detected and remediated per policy |

### Testing Distinct Access Permissions

An important test uses two clients holding certificates issued by the exact same CA, both passing TLS verification. Client A is granted permission to read a resource; Client B lacks that permission. The correct outcome is that both can authenticate if certificates and identities are valid, yet only A is allowed to perform the action. This proves the system does not use the CA name as an authorization decision.

## 17. Design and Operations Checklist

Before using CA lists in mTLS, confirm:

1. Clearly define that the list in `CertificateRequest` serves to assist client certificate selection.
2. The list contains only CAs needed for the current service, purpose, and environment.
3. Clients do not automatically add CAs from the list to their trust stores simply upon receiving the request.
4. The server maintains independently managed trust anchors and verification policies.
5. Path, signatures, validity, algorithms, KU/EKU, and revocation status are checked.
6. `CertificateVerify` is verified to prove private key usage rights.
7. Identity in the certificate is mapped using authoritative attributes and namespaces.
8. Account, device, or workload status is checked when required by policy.
9. Access permissions are decided separately by action, resource, and context.
10. Rules when no suitable certificate exists or an empty certificate is sent are clearly defined.
11. The CA list and trust store are updated in sync when CAs change.
12. Cases with the same CA but different permissions are tested.
13. Logs distinguish certificate-selection errors, chain errors, identity errors, and authorization errors.
14. The list does not disclose internal CA info beyond necessity and is not overly large.

## 18. Key Takeaways

The CA list in `CertificateRequest` helps the client determine which certificate has an issuance chain matching the CAs stated by the server. It supports certificate selection in mTLS, especially when a client holds multiple certificates for different identities or purposes. This list is not a trust store, not signature proof, does not verify control of the private key, and does not enumerate accounts permitted access.

The server must still verify the path to an independently managed trust anchor, check purpose, validity, revocation status, and `CertificateVerify`; then match client identity against an authoritative record. Even when all authentication steps succeed, authorization policy must still decide which actions the client is permitted to perform on which resources.

Good management keeps the CA list and trust store consistent, bounds the list by purpose, updates it during CA rotations, and tests cases with the same CA but differing permissions. Separating certificate selection, authentication, and authorization ensures mTLS identifies the right subject without turning a CA hint into overly broad access.
