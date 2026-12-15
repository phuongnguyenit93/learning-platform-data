# Certificate Renewal

Within the **Certificates and Public Keys** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains the digital certificate renewal process and how to coordinate renewal with cryptographic key management. Digital certificates have a validity period; before expiration, an organization must issue and deploy a new certificate to maintain TLS, mTLS, digital signing, or other PKI functions. The process must ensure the right identity, right public key, right intended usage, and an unbroken chain of trust throughout the transition window.

## 1. What Is Certificate Renewal?

**Certificate renewal** is the process of requesting a CA to issue a new certificate to replace or succeed an active certificate before the old certificate expires or no longer complies with policy. The new certificate typically has a new validity period, a new serial number, and may contain a new public key or updated subject or Subject Alternative Name (SAN).

A digital certificate is a CA-signed data structure binding an identity or service name to a public key along with attributes and usage constraints. A certificate is not the private key itself. Upon renewal, the system must decide whether to continue using the existing key pair or generate a new key pair and submit the new public key in a CSR.

Timely renewal avoids outages caused by expired certificates. It is also an opportunity to review algorithms, key lengths, SANs, Extended Key Usage (EKU), CA policies, and the security posture of the private key. A new certificate is only effective when issued by a trusted CA and properly deployed on all relevant endpoints.

## 2. Distinguishing Renewal, Rekey, and Reissue

These terms may be used slightly differently across CAs or products. Operationally, clearly identify what change is actually being performed:

| Operation | What Changes | Key Pair |
|---|---|---|
| Renewal | Issuing a new certificate to succeed the current certificate, usually keeping similar purpose and identity | May be kept or replaced depending on policy and workflow |
| Rekey | Generating a new key pair and requesting a certificate bound to the new public key | Replaces the key pair; the old private key is not used for the new certificate |
| Reissue | CA re-issuing a certificate, typically to fix info, replace the public key, or alter attributes | May keep or replace the key pair depending on cause and policy |
| Revoke | Revoking the trust status of a certificate before expiration | Does not automatically delete the private key; key must be handled via a separate workflow |

Renewal does not automatically imply rekeying. Some systems automatically renew using the same key pair to reduce manual effort, but retaining a private key longer increases exposure time if the key has been copied. For critical server certificates, generating a new key pair during the renewal cycle is often the better choice if platform and policy allow.

If the old private key is suspected of exposure, do not merely renew the certificate with the same public key. You must generate a new key pair, issue a new certificate, deploy it, revoke the old certificate via the incident workflow, and assess the scope of impact.

## 3. Why Is Timely Renewal Necessary?

An expired certificate can cause verifiers to reject connections or signatures, even though the private key still functions mathematically.

- **TLS servers:** clients may reject HTTPS when a certificate expires, breaking connections to APIs, websites, or internal services.
- **mTLS:** either side may reject an expired client/server certificate, breaking mutual authentication between services.
- **Email and digitally signed documents:** applications may reject expired certificates depending on verification-time checking policies.
- **Devices and embedded systems:** offline or hard-to-update devices may continue holding old certificates and lose connectivity upon expiration.
- **Partner integrations:** expired certificates can disrupt B2B connections, gateways, VPNs, or data exchange channels.

Renewing early provides buffer time to handle CSR errors, identity verification, approvals, issuance, deployment, and testing. When to begin renewal should be based on certificate lifetime, CA SLA, deployment time, and client update capabilities. No single day threshold fits every system.

## 4. Participants in Renewal

The renewal workflow typically involves multiple roles and systems:

| Participant | Responsibility |
|---|---|
| Certificate owner | Accountable for certificate purpose, identity, SANs, environment, and validity period |
| PKI/CA | Verifies requests, enforces certificate policy, and issues certificates |
| Key custodian or HSM administrator | Protects private keys, controls key generation, import/export, and usage permissions |
| Application/platform owner | Deploys certificates and chains to load balancers, servers, gateways, or applications |
| Trust store administrator | Updates trust anchors if CA or required chain changes occur |
| Monitoring/operations | Tracks expirations, alerts, deployment state, and verification errors |
| Security/audit | Approves exceptions, reviews permissions, and retains change evidence |

For small systems, one team may hold multiple roles. However, permissions to generate private keys, approve certificate issuance, and deploy sensitive certificates should be separated commensurate with risk.

## 5. Certificate Renewal Workflow

A standard workflow can be implemented with the following steps.

### Step 1: Detect Certificates Nearing Expiration

Inventory active certificates across CA inventories, certificate managers, load balancers, web servers, API gateways, service meshes, devices, and applications. Track at least subject/SAN, issuer, serial number, fingerprint, Not After, key type, key size, EKU, deployment location, and owner.

Configure alerts based on criticality and time required to remediate. Alerts must go to the team actually responsible; an ownerless certificate or one with an unknown usage location must be treated as an asset governance issue.

### Step 2: Review Requirements and Policy

Confirm the certificate is still needed, domains and identities remain accurate, the CA is still trusted, and the algorithm and key length remain compliant. Check SANs, Key Usage, EKU, certificate policy, maximum lifetime, and CA validation requirements.

If the domain, tenant, organization, or usage purpose has changed, renewal must reflect the current state. Do not blindly copy the old subject/SAN verbatim.

### Step 3: Decide Whether to Reuse or Generate a New Key Pair

Assess whether the current private key remains secure, properly protected, and policy-compliant. If keeping the old key pair, confirm access permissions and storage location of the private key remain controlled. If rekeying, generate a new key pair using a CSPRNG and an approved algorithm, preferring direct generation inside an HSM or key-protection device when security requirements call for it.

Do not create a new private key by copying an existing private key file or using predictable data. Do not include private keys in CSRs, tickets, or emails.

### Step 4: Generate CSR

A Certificate Signing Request (CSR) contains the public key and requested certificate details, typically signed with the corresponding private key to prove the requester holds the private key. A CSR does not contain the private key.

Example generating an RSA key pair and CSR with OpenSSL:

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout server-new.key \
  -out server-new.csr \
  -subj "/CN=api.example.com" \
  -addext "subjectAltName=DNS:api.example.com,DNS:api.internal.example.com"
```

In this example `-nodes` creates an unencrypted private key without a passphrase in the output file. This is an operational example only; in production, protect the file from the moment of creation, restrict access permissions, avoid storing on shared hosts, and consider generating keys inside an HSM or using appropriate protection mechanisms. For EC, select a curve supported by policy and the CA.

Subject/SAN details in a CSR are requested data. The CA may verify, restrict, or replace fields according to certificate policy; not every CA accepts every submitted SAN.

### Step 5: Submit CSR and Verify Identity

Submit the CSR through a CA-approved portal or API. The CA verifies domain control, organizational identity, request authorization, and issuance conditions according to certificate type. For internal certificates, the workflow may require a ticket, owner approval, or PKI admin confirmation.

For public TLS certificates, validation methods may include DNS challenges, HTTP challenges, or validation per CA-supported mechanisms. Challenge credentials must be managed securely and granted only necessary permissions.

### Step 6: Receive and Inspect the New Certificate

After the CA issues it, check:

- Subject and SAN match the service or identity to be protected.
- Public key in the certificate matches the private key being held.
- Issuer, serial number, fingerprint, and validity period match expectations.
- Key Usage, EKU, Basic Constraints, and certificate policy are appropriate.
- Signature and certificate chain lead to an accepted trust anchor.
- Revocation status can be checked per policy.

Do not rely solely on filenames or a CA issuance success notification. Cross-check the public key in the certificate against the public key derived from the corresponding private key or HSM handle.

### Step 7: Deploy Certificate and Chain

Deploy the new certificate along with required intermediate certificates to the right endpoints. Ensure the corresponding private key is linked properly and not accidentally substituted with a key from another environment. For load balancers or clusters, update consistently with version control.

If the CA and trust anchor have not changed, client trust stores usually do not need updating just because a server certificate was renewed. If the chain moves to a new CA or new trust anchor, distribute the trust anchor beforehand per transition plan and test affected clients.

### Step 8: Post-Deployment Verification

Test from the perspective of real clients:

1. TLS connection succeeds to the target hostname or address.
2. Server sends the right leaf certificate and intermediate chain.
3. New certificate is valid and has appropriate SAN and EKU.
4. Client builds a chain to the desired trust anchor.
5. Hostname verification and revocation checking operate per policy.
6. mTLS, if present, still verifies certificates in both directions.
7. All nodes, regions, listeners, and endpoints have switched to the new certificate.

You can use `openssl s_client` to inspect the chain and connection:

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts \
  -verify_return_error
```

This command helps inspect the handshake and certificate chain according to OpenSSL's trust configuration on the machine running the command. It does not replace testing from the actual production runtime or application, as each environment may use different trust stores and policies.

### Step 9: Complete Transition and Handle Old Certificate

After confirming all endpoints and clients operate with the new certificate, mark the old certificate as retired. If the old certificate is compromised or no longer trustworthy, perform revocation per workflow and notify relevant parties. If it simply expired normally, still remove the old config from endpoints to prevent accidental deployment.

The old private key must be retained or destroyed according to purpose and policy. If historical signature verification is still needed, keep the public certificate, chain details, timestamps, and related evidence; retaining the old private key is not required by default. When the private key is no longer needed, destroy all recoverable copies according to the key destruction workflow.

## 6. Renewal with Same Key Pair vs. Renewal with Rekey

Choosing to reuse or replace the key pair impacts both risk and operations.

| Criterion | Keep Key Pair | Generate New Key Pair (Rekey) |
|---|---|---|
| Private key | Continues using old key | Generates and protects new key |
| Accumulated risk | Old key continues existing longer | Reduces old key lifetime, limits impact if old key is exposed |
| Deployment | May be simpler if configuration does not change | Requires binding new certificate to new private key and deploying synchronously |
| Dependencies | Can preserve systems relying on the current key handle | May require updating HSM objects, key references, pinning, or app config |
| When suitable | Key remains secure, policy allows, and clear operational reason exists | Periodic cycles, algorithm changes, suspected exposure, or need to reduce exposure window |

For TLS servers, periodic rekeying typically helps limit how long a private key is used. However, consider systems that pin public keys, offline devices, and integrations dependent on fingerprints. If pinning is used, update pinsets as planned prior to changing keys to avoid locking clients out of the service.

## 7. Renewing Public TLS Certificates with ACME

ACME (Automatic Certificate Management Environment) enables clients to automatically request, validate, and renew certificates from supporting CAs. Automation reduces the risk of missed renewals, yet ACME accounts, private keys, DNS credentials, and deployment workflows still require protection.

A general flow:

1. ACME client creates or uses a registered account with the CA.
2. Client generates a key pair and CSR for the domain requiring a certificate.
3. CA provides challenges to verify domain control.
4. Client fulfills challenges, such as creating a DNS TXT record or HTTP resource.
5. CA verifies and issues the certificate.
6. Client downloads the certificate and chain and deploys them to endpoints.
7. A hook or automation reloads the service, then verifies connectivity.
8. Monitoring continues tracking certificate expiry and renewal status.

Automation requires controls:

- Scope DNS/API tokens to only the required zone and operations.
- Protect the ACME account key and the certificate's private key.
- Check exit codes, certificate contents, and chain before deploying.
- Deploy atomically or with rollback to avoid endpoints receiving incomplete files.
- Reload services only after verifying config and matching key pair/certificate.
- Alert when renewal fails, challenges fail to complete, or the new certificate is not served.
- Regularly test renewal and recovery workflows, rather than relying solely on scheduled jobs.

Do not treat a successful ACME job run as proof that renewal succeeded. Inspect the actual certificate clients receive from every endpoint.

## 8. Internal Certificate Renewal and mTLS

In internal PKIs, certificates may be issued to services, workloads, users, devices, or service accounts. Renewal must coordinate with workload identities and certificate distribution mechanisms.

With a service mesh or mTLS system, certificates may have short lifetimes and be reissued automatically. Coordinating components include workload identity, CA issuer, certificate issuance agent, secret volumes, sidecars/proxies, and applications. Ensure new certificates are loaded before old ones expire and active connections are handled per policy.

Items to verify:

- SAN or URI SAN reflects the exact workload identity.
- EKU and Key Usage permit the proper client/server role.
- Peer trust bundles contain the CA needed to verify the new certificate.
- Private key and certificate rotation occur synchronously.
- Proxies, sidecars, and applications reload certificates without leaking private keys.
- Old certificates are retired or revoked per policy once transition finishes.

If an internal CA is replaced, distribute the new trust anchor to workloads before issuing new certificates. Renewing a leaf certificate does not automatically update client trust bundles.

## 9. Monitoring and Automating Certificate Renewal

Manual management easily misses certificates outside inventory or belonging to rarely touched systems. A lifecycle management program should feature centralized inventory and proactive alerting.

Fields to track:

- Certificate ID, serial number, fingerprint, and issuer.
- Subject, SAN, EKU, Key Usage, and certificate policy.
- Not Before, Not After, and days remaining.
- Key algorithm, key size/curve, and reference to the private key or HSM object.
- Endpoint, environment, tenant, application owner, and technical owner.
- Status: requested, issued, deployed, active, expiring, expired, revoked, or retired.
- Last renewal timestamp, last endpoint check timestamp, and deployment outcome.

Monitoring can alert at multiple thresholds—for instance, at 30 days, 14 days, 7 days, and 1 day remaining. These thresholds are examples; adjust based on certificate lifetime, CA SLA, approval speed, and rollout time. Short-lived certificates require tighter automation schedules and hourly or daily alerts.

Monitor both points: the certificate recorded in inventory and the certificate the endpoint actually presents. If the two diverge, deployment may be incomplete or one node may still be serving an old certificate.

## 10. Troubleshooting Renewal Issues

### New Certificate Issued but Does Not Match Private Key

Check whether the public key in the certificate matches the configured private key or HSM key handle. Do not attempt to force-pair a certificate with a different key. Regenerate the CSR using the right private key or request the CA to reissue with the matching public key.

### Missing Intermediate Certificate

Check the CA-provided chain and server configuration. Deploy complete intermediate certificates per CA guidance. Do not resolve this by telling users to arbitrarily install a new CA into their trust stores.

### New Certificate Has Wrong SAN or EKU

Halt the rollout, inspect the CSR and issuance profile, and request the CA to reissue with the correct attributes. Do not disable hostname verification or relax policies to make connections succeed.

### Some Nodes Still Serve the Old Certificate

Check load balancers, listeners, ingress, proxies, config caches, pods/instances, and standby regions. Use external checks to inspect which certificate each endpoint returns. Complete the rollout before the old certificate expires.

### CA or Private Key Compromised

This is a security incident, not a routine renewal. Isolate the key, identify affected certificates and systems, issue replacement key pairs and certificates, revoke old certificates per policy, update trust stores or distrust the CA if needed, and verify clients have applied the change.

## 11. Revoking Old Certificates and Managing Private Keys

Old certificates do not always need to be revoked upon normal replacement. If a certificate expires on schedule and its private key remains protected, retiring and undeploying it may suffice per policy. If a private key is exposed, a certificate was misissued, or an identity is no longer valid, revoke early and publish status via CRL/OCSP or CA-provided mechanisms.

After renewal completes:

- Update inventory to mark the new certificate active and the old certificate retired/revoked/expired accurately.
- Remove old configurations and certificate copies from endpoints when no longer needed.
- Retain public certificates, chains, serials, timestamps, and audit records when historical verification is required.
- Destroy old private keys when no longer validly needed, following key destruction policy and backup controls.
- If an old private key is retained for decryption or verification under special requirements, restrict permissions, purpose, and retention period.
- Do not destroy a CA private key simply because a leaf certificate was renewed; CA keys have their own lifecycle and dependency scope.

## 12. Security and Controls During Renewal

Renewal is a sensitive operation because it can change the identity clients trust. Both the private key and the certificate issuance process must be controlled.

- **CSR verification:** verify requester, public key, subject/SAN, and intended usage.
- **Private key protection:** restrict read and usage permissions; prefer HSM or non-exportable mechanisms where suitable.
- **Separation of duties:** requester, approver, and deployer do not necessarily need to be the same person.
- **Issuance channel protection:** retrieve certificates and chains from the CA over an authenticated channel; verify fingerprints or signatures per procedure.
- **Change control:** record version, endpoint, deployment timestamp, operator, and outcome.
- **Algorithm restrictions:** do not issue certificates with algorithms or key lengths deprecated by policy.
- **Automation protection:** manage API tokens, DNS credentials, ACME account keys, and hook execution rights under least privilege.
- **Failure testing:** simulate CA unavailability, challenge failures, endpoint reload failures, and wrong-SAN certificates.

## 13. Example: Renewing a Certificate for a Production API

An enterprise API uses a TLS certificate with SANs `api.example.com` and `api.internal.example.com`. The certificate has 30 days of validity left. Operations needs to renew it without disrupting connections.

1. Inventory triggers an alert and identifies the owner, endpoint, issuer, SANs, and current private key.
2. The owner confirms the SANs remain accurate and the CA is still accepted by client trust stores.
3. Operations generates a new key pair in an HSM or protected environment, then creates a CSR containing the required SANs.
4. The CA verifies domain control and issues the new certificate.
5. The PKI team verifies the chain, SANs, EKU, validity, and public key, cross-checking against the new private key.
6. The new certificate is deployed to staging and tested with clients representative of production.
7. Rolled out sequentially across production nodes, verifying each endpoint and confirming all nodes serve the new certificate.
8. Monitor TLS/mTLS errors and expiry alerts; once stable, retire the old certificate and handle the old private key per policy.
9. Update inventory, change records, and audit evidence.

If the CA issues a new chain, the corresponding trust anchor must be distributed and tested before switching endpoints. If the CA does not change and the chain remains trusted by clients, deploying the leaf certificate and intermediate chain properly is usually sufficient.

## 14. Certificate Renewal Checklist

- [ ] Inventoried certificates, endpoints, owners, and validity periods.
- [ ] Confirmed subject, SAN, EKU, Key Usage, and certificate policy.
- [ ] Evaluated whether to keep the key pair or rekey; decision is justified and approved.
- [ ] New private key is generated securely with appropriate access permissions.
- [ ] CSR is created from the right public key without exposing the private key.
- [ ] CA verified identity/control and issued the certificate matching requirements.
- [ ] Verified certificate, fingerprint, serial, validity, and chain.
- [ ] Certificate and intermediate chain deployed to all endpoints.
- [ ] Tested hostname verification, revocation checking, and mTLS.
- [ ] Checked actual endpoint certificates, not just files in storage.
- [ ] Handled old certificate and private key per status, retention, and policy.
- [ ] Updated inventory, audit logs, owner, and alert schedules.

Certificate renewal preserves identity verification capability as certificates approach expiration. A secure workflow must combine private key management, CSR handling, CA validation, chain checking, synchronized deployment, and live endpoint monitoring. When renewal is coordinated with appropriate rekeying, timely revocation, and controlled lifecycle management, organizations reduce service outage risks and limit private key exposure windows.
