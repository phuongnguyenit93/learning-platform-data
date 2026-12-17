# Practicing CSR Creation, Certificate Issuance, and Full Chain Installation with Language-Independent Tools

The digital certificate issuance workflow begins with a key pair, continues with a Certificate Signing Request (CSR), undergoes CA vetting and issuance, and concludes with deploying the certificate and CA chain on the service requiring authentication. These steps can be executed with command-line PKI tools like OpenSSL or a CA administration interface. The workflow does not depend on the application's programming language; what matters is key management, inspecting request contents, verifying the issued certificate, and installing the correct trust chain.

In this lab, OpenSSL is used as an example of a language-independent tool. The illustrative commands use fictional filenames and domain names; replace them with values from your approved test environment. Do not use sample keys, CAs, or certificates for production systems. In real environments, prefer generating keys inside protective hardware or a managed key store, and perform approvals through formal CA workflows.

This lesson belongs to general digital certificate security, independent of programming language, framework, operating system, and application platform.

## Lab Objectives and Deliverables

Upon completion, learners can:

- Distinguish private key, public key, CSR, leaf (end-entity) certificate, intermediate CA certificate, and trust anchor.
- Generate a key pair for a test service and keep the private key isolated.
- Create a CSR with an appropriate Subject and Subject Alternative Name (SAN).
- Verify the CSR signature and review the requested identifiers.
- Submit the CSR to a CA, complete vetting, and receive the issued certificate.
- Inspect certificate contents, intended usage, and match with the private key.
- Assemble a chain containing the leaf certificate and intermediate CAs in the proper order.
- Install the certificate and full chain at the TLS termination point and verify from the client side.
- Recognize common errors such as missing intermediate, wrong SAN, wrong EKU, key mismatch, and expired certificate.

Deliverables in a lab environment may include:

| File or Artifact | Contents | Is It Secret? |
|---|---|---|
| `server.key` | Service private key | Yes, must be strictly protected |
| `server.csr` | Request containing public key and proposed identity details | Does not contain private key; still requires integrity and request-authority controls |
| `server.crt` | Leaf certificate issued by the CA | Normally no |
| `intermediate-ca.crt` | Intermediate CA certificate that issued the leaf certificate | Normally no |
| `root-ca.crt` | Trust anchor certificate distributed via a trusted channel | Public, though source and integrity are critical |
| `fullchain.pem` | Leaf certificate and intermediate CAs to send to peers | Does not contain private key |
| Approval record | Vetting evidence, owner, scope, and issued lifetime | May contain sensitive details; requires access control |

Do not include `server.key`, PINs, keystore passwords, or CA secrets in a CSR, `fullchain.pem`, tickets, or logs. A CSR contains only the public key and request data; the private key must remain where it was generated and protected.

## Workflow Model and Roles

```mermaid
flowchart TD
    A[Owner defines identity and purpose] --> B[Generate private and public key pair]
    B --> C[Create CSR and sign with private key]
    C --> D[Verify CSR and SAN]
    D --> E[Submit CSR to RA/CA]
    E --> F[Vet identity and request authority]
    F --> G[CA issues certificate]
    G --> H[Verify certificate and CA chain]
    H --> I[Assemble full chain and deploy]
    I --> J[Test TLS from client side]
    J --> K[Update inventory and monitor lifecycle]
```

Common roles:

- **Service owner:** defines the service, DNS names, environment, purpose, and criticality.
- **Requester:** generates the key/CSR or submits the request through an authorized workflow.
- **Registration Authority (RA):** checks identity, request authority, and supporting evidence per policy.
- **Certificate Authority (CA):** decides issuance and signs the certificate per approved profile.
- **Deployer:** installs the certificate, intermediate chain, and TLS configuration at the endpoint.
- **Relying party or tester:** verifies chain, name, purpose, validity, and status from the connecting party's perspective.

In small environments, one team may cover multiple roles. For high-privilege or broad-impact certificates, separate the requester, approver, and CA operator to reduce the risk of self-issuing certificates.

## Step 1: Prepare Information Before Creating the CSR

Before generating a key, identify exactly which subject the certificate will represent and where it will be used. Do not start by picking an arbitrary Subject and hoping the CA will issue it.

Information to prepare:

| Attribute | Fictional Example | How to Verify |
|---|---|---|
| Subject | Example Organization API service | Confirmed by service owner |
| Environment | Lab or staging | Cross-check environment catalog |
| DNS SAN | `api.example.test` | Confirm control over DNS name |
| Additional DNS SAN | `api-internal.example.test` | Add only if endpoint genuinely needs this name |
| Purpose | TLS server authentication | Select matching profile and EKU |
| Issuing CA | Approved test CA | Verify trust anchor and CA policy |
| Lifetime | Per CA profile | Do not request longer than policy allows |
| Owner | API Operations Team | Record in inventory and request record |

For server certificates, SAN is the critical field for identifying service names. Do not rely on Common Name (CN) as a general substitute for SAN. Requested names must fall within domains the organization controls and be vetted by the CA through an appropriate method.

Do not include unnecessary hostnames, IP addresses, or emails in SAN. Every extra identifier widens the certificate's scope and may cause a single key to be used across more endpoints than intended.

## Step 2: Generate a Key Pair

Private keys must be generated in a secure environment. For labs, keys can be generated with OpenSSL to understand the process. In production, consider generating keys directly inside an HSM, smart card, or managed key service to limit export of key material.

Example generating an RSA key for a test environment:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out server.key
```

This is an example of one algorithm and key size choice, not a mandatory configuration for every organization. Select algorithms, parameters, and lifetimes according to the current cryptographic policy of your CA and relying parties. If using a password-protected key, the tool may prompt for a passphrase; do not place secrets directly in command history or shared scripts.

After generating the key:

- Verify the key file was created in the right location and did not overwrite another key.
- Restrict read/write permissions strictly to the account or service that needs to use the key.
- Never send the private key to the CA; the CA only needs the CSR containing the public key.
- Do not attach the key to emails, tickets, source repositories, or deployment packages.
- Back up only when policy permits and with protection, approval, and restore testing.
- If the key is generated in an HSM or token, keep it inside the device and use the supported reference/handle mechanism.

You can view the public key details without exposing the private key using:

```bash
openssl pkey -in server.key -pubout
```

Do not share output containing sensitive data if the tool or format includes secret fields. For hardware-protected private keys, use the device's inspection function rather than attempting to export the key to a file.

## Step 3: Create a CSR Configuration with Subject and SAN

A CSR contains the proposed subject details, public key, and a signature generated with the corresponding private key. This signature proves the requester has access to the private key at CSR creation time (proof of possession). It does not by itself prove the requester owns the DNS name, legally represents the organization, or is authorized to request issuance from the CA.

Example CSR configuration file `request.cnf`:

```ini
[ req ]
prompt = no
distinguished_name = subject_dn
req_extensions = request_extensions

[ subject_dn ]
C = VN
O = Example Organization
CN = api.example.test

[ request_extensions ]
subjectAltName = @requested_names

[ requested_names ]
DNS.1 = api.example.test
DNS.2 = api-internal.example.test
```

The values in the example are strictly for test domains. Do not use fictional organizational details or domain names in production requests. Some CA profiles accept only specific fields; the CA may ignore, override, or reject disallowed attributes.

Generate the CSR:

```bash
openssl req -new -key server.key -out server.csr -config request.cnf
```

If the key resides in an HSM or protective hardware, use the CSR generation mechanism supported by that device or key management service. Never export a private key merely to run a standard CSR command.

## Step 4: Verify the CSR Before Submission

Before submitting, verify the CSR signature and requested contents:

```bash
openssl req -in server.csr -noout -verify -text
```

Review the following items:

- CSR signature is valid.
- Subject matches the request record and intended purpose.
- SAN contains only approved and necessary DNS/IP/URI/email values.
- Public key and algorithm meet the CA's profile.
- No unexpected attributes or extensions are present.
- CSR does not contain a private key or secret.

A valid CSR signature only confirms the request was signed by the private key matching the embedded public key. It is not an issuance decision and does not replace RA/CA vetting.

If the CSR has an incorrect SAN, do not edit the CSR text in an editor. Fix the source configuration, regenerate the CSR, and verify again. Never attempt to add SANs after the CA has issued the certificate; certificate contents must be signed and governed by the CA.

## Step 5: Submit the CSR and Complete CA Vetting

Submit the CSR through the registration portal, administration interface, or organization-approved workflow. Include necessary business details such as:

- Owner and responsible team.
- Service, environment, and target endpoint.
- Certificate purpose and proposed profile.
- Requested SANs and proof of name control.
- Lifetime or cycle per policy.
- Related changes, approval ticket, and deployment plan.

The RA/CA must verify that the requester has authority for that subject and those identifiers. Being able to verify the CSR signature does not prove the requester owns every SAN in the CSR. The CA must not blindly copy every extension from the CSR into the certificate. Attributes such as SAN, Key Usage, EKU, Basic Constraints, lifetime, and policies must be generated according to a controlled profile.

Possible outcomes:

| Outcome | Meaning | Next Step |
|---|---|---|
| Approved/Issued | Request approved and certificate signed | Retrieve certificate, verify contents and chain |
| Pending | Additional evidence or approval needed | Supply via official channel and track with owner |
| Rejected | Request violates policy or lacks authority | Identify cause, fix record/CSR if valid, and resubmit |
| Issued with changes | CA issued under a different profile than initially requested | Compare every attribute; deploy only if outcome still fits purpose and is approved |

Do not deploy a certificate whose SAN, EKU, lifetime, or subject differs from the approved request without an impact assessment. A certificate validly signed by a CA can still be wrong for the intended service.

## Step 6: Receive and Inspect the Issued Certificate

After CA issuance, save the leaf certificate to a separate file, e.g., `server.crt`. Inspect its contents:

```bash
openssl x509 -in server.crt -noout -text
```

Check at least:

- Subject and SAN match the service.
- Issuer is the approved CA.
- Serial number and fingerprint are recorded in inventory.
- `Not Before` and `Not After` fall within the approved validity period.
- Key Usage and Extended Key Usage match the intended purpose.
- Basic Constraints indicate an end-entity certificate, not a CA.
- Signature algorithm, public key, and parameters satisfy policy.
- Other extensions and policies match the profile.

For TLS server certificates, SAN must match the name clients use. EKU typically must permit server authentication per profile; certificates used for client authentication need the corresponding purpose. Never infer purpose solely from filename or Subject CN.

### Verify the Private Key Matches the Certificate

The certificate must contain the public key matching the private key used by the service. You can compare the digest of the DER-encoded public key:

```bash
openssl pkey -in server.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in server.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
```

Both digests must be identical. If they differ, the CSR may have been generated from another key, the certificate issued from a different CSR, or the key/certificate files mixed up. Never attempt to install a mismatched pair; locate the right CSR and ask the CA to handle it per workflow.

For non-exportable keys, perform the corresponding check using the HSM or key-holding device, or run an approved challenge-signing operation to confirm the certificate and key pair match. Do not defeat protection mechanisms by exporting keys just to compare them.

## Step 7: Determine and Install the Full Certificate Chain

A leaf certificate is typically signed by an intermediate CA; that intermediate CA may in turn be signed by another CA up to the trust anchor configured as trusted by clients. The chain must be ordered from the leaf certificate upward through the intermediate CAs.

Example structure:

```text
Client trust store
└── Root CA (trust anchor)
    └── Intermediate CA 1
        └── Intermediate CA 2
            └── Server certificate
```

The server typically needs to present:

1. The server's leaf certificate.
2. The direct intermediate CA that issued the leaf certificate.
3. Subsequent intermediate CAs if needed to reach the trust anchor.

Normally, servers do not send the root CA in the TLS chain because clients must have trust anchors installed or distributed through a separate trusted channel. Some devices or products have specific packaging requirements; follow endpoint documentation and policy, but never treat sending the root in the handshake as a secure way to establish trust.

### Create the Full Chain File

For example, if there is one intermediate CA:

```bash
cat server.crt intermediate-ca.crt > fullchain.pem
```

If there are multiple intermediate CAs, concatenate in order: leaf certificate first, then the closest intermediate CA, then higher intermediate CAs. Never place the private key inside `fullchain.pem`. Do not include the root CA unless a specific deployment format requires it and it is approved; trust anchors must be distributed and verified separately.

To inspect the certificates in the bundle:

```bash
openssl crl2pkcs7 -nocrl -certfile fullchain.pem | openssl pkcs7 -print_certs -noout
```

This command reads the certificates in the bundle. It does not by itself prove the chain is trusted; you still must verify against the approved root CA.

### Verify the Certificate Path

Assuming `root-ca.crt` is the trust anchor verified through a trusted administrative channel and `intermediate-ca.crt` contains the intermediate CA, you can verify the server certificate as follows:

```bash
openssl verify -CAfile root-ca.crt -untrusted intermediate-ca.crt -purpose sslserver -verify_hostname api.example.test server.crt
```

The expected output is `server.crt: OK`. If the chain has multiple intermediates, provide all required intermediate CAs in the untrusted chain file in PEM format. Verification commands must use the actual trust anchor, hostname, and purpose.

If verification fails, check:

- Whether the Root CA has the right fingerprint and trusted source.
- Whether an intermediate is missing or the chain is misordered.
- Whether the intermediate certificate is valid and has appropriate CA privileges.
- Whether the SAN matches the hostname the client uses.
- Whether EKU and Key Usage suit server authentication.
- Whether the test machine's clock is accurate.
- Whether the certificate or CA has been revoked or rejected by policy.

Do not resolve failures by adding an unknown root CA to the trust store or disabling hostname/signature verification.

## Step 8: Install Certificate and Chain at the TLS Endpoint

Each server, gateway, or appliance has its own configuration syntax, but the general principle is providing the right three logical components:

- The leaf certificate.
- The intermediate CA chain the endpoint must present.
- The corresponding private key, held and accessed per policy.

Some endpoints take separate `certificate` and `private key` paths; some take `fullchain` and a separate key; some use certificate stores or hardware devices. Confirm the product's required format, chain order, and reload mechanism. Do not assume all endpoints read the same filenames or PEM layout.

Before changing configuration:

1. Confirm the target endpoint and environment.
2. Back up the current configuration per procedure, protecting copies containing paths or secrets.
3. Confirm the certificate, chain, and key have been verified.
4. Restrict private key access permissions; only required processes should read or use it.
5. Install the bundle in the format required by the endpoint.
6. Reload/restart per approved operational procedure.
7. Check service status and startup logs.
8. Verify connectivity from an independent client.

Do not place private keys in public directories, source repositories, log directories, or certificate bundles. With hardware devices, configure the endpoint to reference the right key handle and check usage permissions rather than copying the key out.

## Step 9: Verify the Presented Chain from the Client Side

After installation, verify the endpoint actually sends the expected certificate and intermediates. A correct local configuration does not guarantee every node in a cluster has updated.

Example using OpenSSL to inspect a TLS endpoint:

```bash
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts -verify_return_error -verify_hostname api.example.test -CAfile root-ca.crt
```

Review the output:

- The first certificate is the right leaf certificate.
- Required intermediates are presented in the proper order.
- The client builds a path to the trusted root CA.
- Hostname matches SAN.
- Verification reports no validity, signature, purpose, or status errors under the test configuration.
- The endpoint does not still serve an old certificate on another node or region.

If there is a load balancer, multiple nodes, or multiple regions, verify each point or use monitoring capable of proving all endpoints have updated. Testing a single load-balanced address may hit only one node.

After TLS verification, perform a safe functional check to confirm the application still works. A successful TLS handshake only validates the channel and certificate per policy; it does not prove authorization or application business logic is correct.

## Step 10: Record and Manage the Lifecycle

After successful installation, update inventory and change records. At minimum, record:

- Subject, SAN, issuer, serial number, and fingerprint.
- `Not Before`, `Not After`, Key Usage, and EKU.
- Related intermediate CAs and trust anchor.
- Service, endpoint, environment, and deployment locations.
- Business owner, technical owner, and PKI support team.
- Protected key reference location, never recording the private key content.
- Issuance date, deployment date, approver, and renewal procedure.
- Post-deployment chain and endpoint verification results.

Configure expiration alerts based on standard lead times and criticality. Renewal must begin early enough to allow time for vetting, issuance, installation, and testing. When replacing certificates, maintain version history and mark the old certificate retired only after verifying all points have switched over.

## Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `CSR signature failure` or CSR fails verification | Corrupted CSR, improperly generated, or data modified after signing | Regenerate CSR from controlled config and key; do not manually edit CSR |
| CA rejects SAN | Cannot prove name control or name is out of scope | Confirm owner, DNS authority, and profile; request only needed names |
| Certificate issued with wrong hostname | Incorrect SAN in CSR or CA profile | Do not deploy; ask CA to reissue per workflow |
| `unable to get local issuer certificate` | Missing intermediate or trust store lacks matching root | Obtain intermediate from trusted CA source, assemble chain, and re-verify |
| `self-signed certificate in certificate chain` | Client does not trust root or wrong trust anchor | Verify root fingerprint via trusted channel and configure proper trust |
| `certificate has expired` or `not yet valid` | Certificate genuinely expired/not yet active or clock skewed | Check UTC, `Not Before`, `Not After`, and time source |
| `hostname mismatch` | SAN does not match name used by client | Issue certificate with right SAN; do not disable hostname verification |
| `unsupported certificate purpose` | EKU/Key Usage unsuitable | Ask CA to issue under right profile and purpose |
| Key does not match certificate | Wrong private key or different CSR used | Compare public keys; identify correct pair and request reissue if needed |
| Endpoint presents incomplete chain | Only leaf installed or wrong intermediate order | Install full chain per endpoint requirement and test from client |
| Some nodes still serve old certificate | Incomplete rollout or failed reload | Check individual nodes, configuration state, and reload results |
| TLS works but application rejects | Authorization, principal mapping, or application policy error | Check mapped identity and permissions; do not blame chain if TLS verified |

## Comprehensive Lab Exercise

Follow this checklist with a test CA and a controlled fictional domain:

1. Identify a lab hostname, owner, purpose, and trusted test CA.
2. Generate a private key for the service using algorithms and parameters allowed by the lab.
3. Create a CSR containing the Subject and SAN matching the hostname.
4. Verify the CSR signature and read back all requested attributes.
5. Submit the CSR to the lab CA; complete vetting and approval.
6. Retrieve the leaf certificate and intermediate CA from an authenticated source.
7. Inspect SAN, issuer, serial, validity, Key Usage, EKU, and Basic Constraints.
8. Confirm the public key in the certificate matches the private key.
9. Build `fullchain.pem` ordered leaf first, intermediate second; keep root in a separate trust store.
10. Verify the path using the exact trust anchor and hostname.
11. Install certificate, chain, and private key at the lab endpoint.
12. Test from a client using SNI, hostname verification, and the approved trust store.
13. Test a negative case in the lab, such as hostname mismatch or missing intermediate, and confirm the client rejects it.
14. Record inventory, owner, fingerprint, serial, validity, and test results.
15. Plan renewal, key rotation, and revocation for the lab certificate.

### Self-Assessment Questions

- Why does a CSR not contain the private key?
- What does a CSR signature prove and what does it not prove?
- Why must a CA check authority over SANs rather than copying all extensions from a CSR?
- Why must the leaf certificate be accompanied by intermediates when an endpoint presents a chain?
- Why is the root CA normally kept in the client's trust store rather than sent as part of the TLS chain?
- If `openssl verify` succeeds but a client still reports hostname mismatch, which attribute should be checked?
- Why must chain errors never be solved by disabling certificate verification?
- What information should be recorded in inventory and what secrets must never be stored?

## Completion Criteria and Design Review

Consider the lab complete only when all of the following can be confirmed:

- Private key was generated and protected per policy; never sent to the CA or stored in an insecure repository.
- CSR has a valid signature, accurate Subject/SAN, and no out-of-scope attributes.
- CA vetted the requester, authority over identifiers, and issued under the appropriate profile.
- Issued certificate has correct issuer, validity, SAN, Key Usage, EKU, and Basic Constraints.
- Public key in the certificate matches the deployed private key.
- Full chain contains the leaf and required intermediates in the right order.
- Trust anchor was independently verified and installed in the appropriate trust store.
- Endpoint presents the right certificate and chain; client successfully verifies hostname and purpose.
- Wrong chain or wrong hostname cases are rejected in negative tests.
- Inventory includes owner, location, fingerprint/serial, validity, and renewal plan.
- Procedures exist for replacement, revocation, and confirming endpoints no longer use old certificates.

## Conclusion

The workflow for creating a CSR, issuing a certificate, and installing the chain must be executed as a continuous chain of controls: generating and protecting the key, creating a CSR with proof of possession, inspecting contents, vetting at the RA/CA, verifying the issued certificate, combining the leaf with intermediates, installing at the endpoint, and testing from the client side. OpenSSL is an example of a language-independent tool for reading, checking, and verifying PKI structures; issuance and trust decisions must still obey organizational policy. A certificate is only ready for use once identity, purpose, key correspondence, trust chain, and endpoint are all verified, while keeping the private key protected throughout its lifecycle.
