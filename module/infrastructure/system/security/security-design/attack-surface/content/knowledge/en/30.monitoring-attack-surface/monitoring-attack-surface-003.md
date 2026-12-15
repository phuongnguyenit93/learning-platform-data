# Certificate change monitoring: monitoring certificate and trust chain changes

**Certificate change monitoring** is the activity of tracking the issuance, renewal, replacement, revocation, installation, and configuration changes of certificates in a system. The goal is to detect new certificates or anomalous changes before they create unauthorized trust paths, spoof endpoints, expand authentication privileges, or disrupt services.

Certificates are used for TLS servers/clients, mutual TLS, workload identity, VPNs, SSH certificate authorities, code signing, email signing, device identity, and many other authentication mechanisms. A new certificate may be technically valid yet still unapproved by the organization. For example, a certificate with a new Subject Alternative Name (SAN) can expand trusted hostnames; a certificate from an unfamiliar CA can be installed into a trust store; a new mTLS certificate can allow a workload to impersonate a service identity; or a new code-signing certificate can be used to sign unapproved artifacts.

Monitoring must observe both certificate objects and changes across the trust chain: CAs, keys, trust stores, issuance policies, enrollment profiles, certificate bindings, DNS, endpoints, and identity mappings. Tracking expiration dates alone misses intentional or unauthorized modifications.

## 1. Certificates in the attack surface

Certificates are part of the trust infrastructure. They bind a public key to an identity or purpose under a trust model. Certificates are typically verified alongside their chain, validity, key usage, name constraints, policies, and trust anchors.

Certificate types to inventory:

- TLS server certificates for public/private endpoints.
- Client certificates used in mTLS.
- Workload/service identity certificates.
- VPN and network access certificates.
- User/device certificates.
- SSH host/user certificates and SSH CAs.
- Code-signing and package-signing certificates.
- Firmware/update-signing certificates.
- Email signing/encryption certificates.
- Internal CA and intermediate CA certificates.
- Certificates for databases, brokers, service meshes, and control planes.

A certificate may be used across multiple endpoints or environments. You need to know exactly where a certificate is bound, who has permission to use its private key, and which systems trust the issuing CA.

### 1.1. Why is a certificate change a security event?

A certificate change can:

- Add new hostnames or service identities.
- Allow a new principal to authenticate to a workload.
- Change the CA or trust anchor.
- Expand key usage or extended key usage.
- Change algorithms, key sizes, or signature algorithms.
- Alter validity periods, policies, or revocation behavior.
- Change the certificate binding on a load balancer/API gateway.
- Install a certificate into trust stores across many machines.
- Enable code or firmware signing capabilities.
- Break verification due to improper revocation/expiration.
- Cause outages if renewal or chaining fails.

Monitoring needs to distinguish approved changes from out-of-process changes while detecting impactful modifications even when the certificate remains valid.

### 1.2. Certificate, key, and trust store

These objects are related but distinct:

| Object | Role | Change risk |
|---|---|---|
| Certificate | Public identity and key binding | Incorrect SAN, issuer, validity, or usage |
| Private key | Proves possession of identity | Key compromise or key replacement |
| Trust store | Defines trusted CAs/certificates | Unauthorized trust anchor added |
| CA policy | Governs who can obtain which certificates | Enrollment expanded out of scope |
| Binding | Attaches a certificate to an endpoint/service | Endpoint serves the wrong certificate |
| Revocation data | Certificate status | Revocation unchecked or spoofed |

Monitoring certificates without monitoring private keys, CA policies, and trust stores leaves gaps in the trust chain.

## 2. Trust chain model and certificate lifecycle

Certificates are typically issued by a root CA or intermediate CA, distributed to endpoints, and then verified by clients against trust stores and policies.

~~~mermaid
flowchart LR
    A[Identity and certificate request] --> B[Enrollment policy]
    B --> C[Root or intermediate CA]
    C --> D[Issued certificate]
    D --> E[Key and certificate storage]
    E --> F[Endpoint binding]
    F --> G[Client validation]
    H[Trust store] --> G
    I[CT, CA audit and inventory] --> J[Change monitoring]
    C --> J
    D --> J
    E --> J
    F --> J
    H --> J
    J --> K[Alert and response]
~~~

Trust boundaries include:

- Identity provider to certificate enrollment.
- Enrollment agent to CA.
- Root CA to intermediate CA.
- CA to certificate repository.
- Key vault/HSM to application or endpoint.
- Deployment controller to load balancer/service.
- Trust store update to client/workload.
- Revocation service to verifier.
- External CA/ACME provider to domain control.

Each boundary requires an owner, identity, approval, auditing, policy, and a revocation path.

### 2.1. Inventory and certificate registry

Each certificate record should include:

- Certificate fingerprint and serial number.
- Subject, SAN, and issuer.
- Public key algorithm, size/curve, and signature algorithm.
- Not Before/Not After.
- Key usage and extended key usage.
- CA chain and trust anchor.
- Environment, account, region, and endpoint binding.
- Private key location/reference (do not store private keys in the inventory).
- Owner, purpose, and enrollment profile.
- Renewal method and automation identity.
- Revocation status and evidence source.
- Last observed, last changed, and next review.

The inventory must consolidate data from CAs, cloud certificate managers, load balancers, Kubernetes secrets, service meshes, endpoint agents, HSM/KMS, DNS, and certificate transparency.

### 2.2. Effective certificate state

The certificate in a repository may differ from the certificate currently served by an endpoint. Load balancers, proxies, ingresses, or applications may not have reloaded after an update.

Observe all of the following:

- Certificate issued by the CA.
- Certificate stored in the secret manager.
- Certificate referenced in deployment configuration.
- Actual certificate returned by the endpoint.
- Client-side chain and trust store.
- Certificate loaded by the process/runtime.
- Certificate actively used in mTLS or signing operations.

Do not conclude a rotation succeeded merely because a new file was uploaded.

## 3. Data sources for tracking certificate changes

Combine issuance, storage, deployment, and external observation sources.

| Source | Detectable changes |
|---|---|
| CA audit log | Requests, issuances, renewals, revocations, policy changes |
| ACME provider | Orders, challenges, issuances, renewals |
| Certificate transparency | Newly issued public certificates |
| Cloud certificate manager | Creations, imports, bindings, deletions, renewals |
| HSM/KMS | Key creation, import, rotation, export attempts, usage |
| Secret manager | Certificate/key secret updates and accesses |
| Load balancer/API gateway | Listener certificate bindings |
| Kubernetes | Secret, ingress, and service mesh certificates |
| Endpoint telemetry | Actual certificates being served |
| DNS | Domain ownership and challenge records |
| Trust store inventory | Added or removed CAs/certificates |
| Code signing service | Signing identities and certificate usage |
| Device/MDM | Certificate enrollment and installation |
| CMDB/service catalog | Owners, purposes, and expected bindings |

### 3.1. Certificate Transparency

Certificate Transparency (CT) logs enable observation of public certificates issued for a domain. They can detect new SANs, unfamiliar issuers, or certificates issued outside internal workflows.

CT does not cover all private/internal certificates. Nor does it prove a certificate is in use or that a private key is compromised. Correlate with DNS, CA audits, endpoint scans, and ownership.

### 3.2. CA and enrollment audits

CA audits are a critical source to identify who requested a certificate, which enrollment profile was used, which approver authorized it, and which CA issued it. Also monitor changes to policies, templates, permissions, RA/registration authorities, and auto-enrollment.

### 3.3. Endpoint observation

Observe actual certificates from endpoints at appropriate vantage points. Record fingerprint, chain, SAN, issuer, validity, and binding. Compare against the approved registry.

For internal endpoints, use scanners/agents within authorized networks or telemetry from the service mesh/load balancer. A single TLS scan cannot cover all listeners, SNI mappings, or client-auth configurations.

## 4. Classifying certificate changes

Not all changes carry the same risk. Normalize events by type:

- **New issuance:** a new certificate is issued.
- **Renewal:** a new certificate replaces an expiring one.
- **Reissue:** reissued due to SAN, key, or metadata changes.
- **Replacement:** certificate binding changed on an endpoint.
- **Revocation:** certificate is revoked.
- **Trust-store update:** a CA/certificate is added or removed.
- **CA hierarchy change:** root/intermediate or cross-signing changes.
- **Key change:** key creation, rotation, import, or revocation.
- **Policy change:** enrollment template, EKU, or issuance conditions change.
- **Unexpected observation:** endpoint returns a certificate differing from inventory.
- **Expiry event:** certificate is approaching expiration or has expired.
- **Failed validation:** chain, name, usage, or revocation check fails.

### 4.1. Expected and unexpected changes

Expected changes require a ticket/change record, owner, environment, expected fingerprint, timing, and target binding. Unexpected changes are changes that do not match the baseline or lack approval evidence.

A new certificate may be issued automatically by ACME or a managed service. Automation does not eliminate the need for monitoring; policies must define acceptable issuers, domains, key types, validities, and bindings.

### 4.2. Risk context

Evaluate changes by:

- Public versus private exposure.
- Identity/service represented by the certificate.
- SAN and wildcard scope.
- CA/issuer trust.
- Key usage and EKU.
- Key algorithm and strength.
- Private key storage/exportability.
- Endpoint criticality.
- Consumers and blast radius.
- Audit and revocation capabilities.

## 5. Monitoring Subject, SAN, and domain scope

Subject and Subject Alternative Names define the identities a certificate can represent. SAN changes can expand the scope of authenticated hostnames.

Monitor:

- Added or removed hostnames.
- Wildcard SANs.
- Internal hostnames appearing in public certificates.
- Domains outside the organization's ownership.
- SANs exceeding service/tenant boundaries.
- Certificates containing multiple unrelated hostnames.
- CN/SAN mismatches.
- Domain aliases or legacy subdomains.
- SAN overlap between production and non-production environments.

Do not compare only the common name. Modern clients typically verify hostnames via SANs. Baselines must store all normalized SANs.

### 5.1. Wildcard certificates

Wildcards can cover many subdomains. Assess actual scope, where the private key is distributed, and whether the key could be used by other services. A wildcard key shared across many workloads has a large blast radius.

### 5.2. Domain validation and DNS control

ACME/domain validation often relies on DNS or HTTP challenges. Permissions to modify DNS can affect the ability to issue certificates. Monitor TXT challenge changes, DNS API tokens, delegated zones, and validation methods.

Do not treat a valid certificate as proof that the requester has internal authorization for a service. The CA only verifies conditions according to its own policy.

## 6. Monitoring issuer, CA chain, and trust anchors

Issuer changes can cause clients to trust a different CA or alter the verification path.

Check:

- Issuer DN and issuer key identifier.
- Root/intermediate CAs.
- Cross-signing and chain paths.
- Certificate policy OIDs.
- Name constraints.
- Path length constraints.
- Trust anchors and root stores.
- Certificate pinning or private trust bundles.
- CA migrations and cross-organization trusts.

Alert when a certificate for a critical endpoint is issued by an issuer not on the allowlist or when the chain changes unexpectedly.

### 6.1. Intermediate CAs

An intermediate CA can issue many certificates. If an intermediate key is compromised, the impact can be wide. Monitor issuance volume, enrollment profiles, policy changes, and key usage of intermediates.

### 6.2. Trust store changes

Adding a CA to a trust store can cause many new certificates to be accepted. Monitor trust bundles, OS root stores, Java truststores, browser trust stores, container images, and application-specific CA bundles.

Trust store updates require a source, approval, version, distribution evidence, and rollback plan.

## 7. Monitoring public keys and cryptographic parameters

Certificates contain public keys and algorithm metadata. Key/algorithm changes may reflect legitimate rotation or unexpected key replacement.

Monitor:

- Public key fingerprint.
- RSA key size or EC curve.
- Signature algorithm.
- Key usage and extended key usage.
- Basic constraints.
- Certificate policies.
- Key identifiers and serial numbers.
- Hardware-backed versus software keys.
- Exportability and key access policies.

Do not store private keys in monitoring events. Use key references, HSM/KMS identifiers, or public key fingerprints.

### 7.1. Key reuse

Reusing the same key across multiple certificates or purposes increases blast radius. Separate keys by service, environment, and purpose where appropriate. Monitor for the same public key appearing across unrelated certificates.

### 7.2. Weak algorithms and downgrades

Alert when a new certificate uses an algorithm or key size below baseline. Monitor TLS protocol/cipher policy changes alongside certificate bindings because downgrades can occur in endpoint configuration even when the certificate does not change.

## 8. Monitoring issuance and enrollment policies

CA enrollment policies determine who can request which types of certificates. Policy changes can grant issuance authority to unauthorized principals.

Monitor:

- Enrollment templates/profiles.
- Allowed requesters/groups.
- Approval requirements.
- SAN supply permissions.
- Subject supply permissions.
- EKU/key usage.
- Validity periods.
- Key exportability.
- Auto-enrollment scope.
- CA administrator and RA roles.
- ACME accounts and DNS challenge permissions.
- API credentials and automation identities.

### 8.1. SAN supply and identity impersonation

If a requester can supply arbitrary SANs or subjects for sensitive certificates, they may request out-of-scope identities. Restrict requesters, templates, and name constraints; audit any SAN differing from the baseline.

### 8.2. Auto-enrollment

Auto-enrollment aids operations but can distribute certificates broadly if groups/policies are misconfigured. Monitor group membership changes, GPO/MDM profiles, enrollment scope, and issuance volume.

### 8.3. ACME automation

Monitor ACME account creation, orders, challenges, authorizations, and certificate issuance. Protect account keys, DNS API tokens, and renewal automation. Detect abnormal issuance volumes or hostnames.

## 9. Certificate binding and endpoint drift

Certificates can be bound to load balancers, API gateways, ingresses, web servers, service meshes, or applications. Changing bindings is security-sensitive.

Check:

- Listener/hostname bindings.
- SNI mappings.
- TLS termination points.
- Backend re-encryption.
- mTLS client CA lists.
- Service mesh identities.
- Secret references.
- Deployment revisions.
- Rollback versions.
- Actual endpoint behavior after reload.

### 9.1. SNI and multi-tenant listeners

One listener can serve multiple hostnames and certificates via SNI. Check hostname-to-certificate mappings, the default certificate, and behavior when SNI is missing or mismatched. A default certificate should not inadvertently serve out-of-scope hostnames.

### 9.2. mTLS

For mTLS, monitor both server certificates and client CA/trust policies. Changes to trusted client CAs can allow new workloads or clients to authenticate. Check certificate-to-identity mappings, SPIFFE/SVID, or subject mappings per the architecture.

### 9.3. Endpoint drift

Compare actual endpoint certificate fingerprints with the registry and deployment configuration. If an endpoint returns a different certificate, determine whether it is an in-progress rollout, stale cache, load balancer node drift, or an unauthorized binding change.

## 10. Monitoring renewal, expiry, and revocation

Expiry monitoring helps prevent outages; revocation monitoring helps prevent compromised certificates from continuing to be accepted.

Monitor:

- Days to expiry.
- Renewal success/failure.
- Certificate chain validity.
- OCSP/CRL availability.
- Revocation status and timestamps.
- Client revocation checking behavior.
- Renewal identities and automation logs.
- Old certificates still in use after rotation.
- New certificates not yet bound.
- Overlap windows and rollbacks.

### 10.1. Renewal failure

Renewals can fail due to DNS challenges, CA rate limits, permissions, clock skew, or expired secrets. Alert early enough to fix before expiration. Never auto-renew by disabling verification or accepting certificates from arbitrary issuers.

### 10.2. Revocation

Upon revocation, verify that endpoints, clients, and workloads actually stop accepting the certificate. Some clients may skip revocation checks or cache OCSP/CRL responses. Check actual verifier behavior and plan revocation of related sessions/credentials.

### 10.3. Emergency revocation

During key compromise, you need to know which certificates use that key, which endpoints bind them, and which clients trust them. The registry should support lookups by fingerprint, public key hash, serial, issuer, and owner for rapid scoping.

## 11. Monitoring trust stores and certificate distribution

Certificates can be distributed via:

- OS root stores.
- Java/application truststores.
- Container base images.
- Kubernetes secrets/configs.
- Service mesh control planes.
- MDM/device management.
- Browser policies.
- VPN client profiles.
- Application bundles or firmware.

Track trust bundle versions and digests. Alert when a new CA is added, a CA is removed, certificate pins change, or distribution targets exceed scope.

Do not allow an application to download trust bundles from unverified URLs. Trust updates require signatures/integrity checks, versioning, and rollback.

## 12. Certificate Transparency and external observation

CT logs provide independent visibility into public certificate issuance. They can detect:

- New SANs outside the inventory.
- Certificates for legacy subdomains.
- Unexpected issuers.
- Certificates issued during windows with no changes.
- Wildcard certificates expanding scope.
- Repeated certificates with unusual keys.

Correlate with DNS ownership, CA audits, the certificate registry, and change records. CT does not cover private/internal certificates and may experience latency or missing data depending on the observation system.

## 13. Detecting certificate anomalies

Signals include:

- A new issuer for a production hostname.
- A SAN adding an unowned domain.
- Public key fingerprint changing without a change record.
- Certificate EKU/key usage differing from baseline.
- Certificate lifetime differing from policy.
- New wildcard certificates.
- Certificates issued by an unapproved CA.
- Enrollment profile allowing broader requesters.
- New root/intermediate added to a trust store.
- mTLS client CA list modified.
- Certificate binding changed on a load balancer.
- Repeated renewal failures.
- Revoked certificate still served by an endpoint.
- New signing certificate used outside release workflows.

### 13.1. Baselines and allowlists

Baselines must be scoped by service/environment and purpose. Do not use a single shared issuer allowlist for all certificates. For example, code signing, public TLS, and internal mTLS have different trust policies.

### 13.2. Change correlation

Combine certificate events with deployments, DNS, IAM, secret managers, CA audits, and change tickets. A new fingerprint following an approved deployment may be expected; the same fingerprint appearing on an unfamiliar hostname or unknown issuer requires investigation.

### 13.3. Anomaly scoring

Scoring can consider issuer novelty, SAN expansion, key changes, requester identity, endpoint criticality, timing, and approval status. Anomaly scores assist triage but do not replace evidence verification.

## 14. Logging and monitoring event schema

Each event should include:

- Event type: issue, renew, bind, revoke, trust update.
- Certificate fingerprint and serial.
- Normalized Subject/SAN/issuer.
- Public key fingerprint and algorithm.
- Key usage/EKU.
- Validity interval.
- CA/enrollment profile.
- Requester/approver identity.
- Target endpoint/service.
- Source system and environment.
- Change ticket/reference.
- Timestamp, event ID, and result.
- Evidence source and confidence.

Do not log private keys, PFX passwords, tokens, or secrets. If key linkage is needed, use a key ID or HSM/KMS reference.

## 15. Response when an anomalous certificate change is detected

1. Identify certificate fingerprint, serial, issuer, and SAN.
2. Identify affected endpoints/services and environments.
3. Check CA audits, requester, approver, and enrollment profile.
4. Cross-check change tickets, deployments, and DNS events.
5. Determine private key location and potential compromise.
6. Find other certificates sharing the same public key.
7. Check actual endpoints and client trust stores.
8. Isolate or remove bindings per incident/change process.
9. Revoke the certificate and handle cache/revocation propagation.
10. Rotate/reissue using a verified identity and key.
11. Verify clients, workloads, and integrations have received the new certificate.
12. Retain evidence and update inventory/baseline.

Do not simply delete a certificate from one secret store while endpoints or clients still use it. Response must address bindings, trust stores, sessions, and dependent credentials.

### 15.1. When a CA is compromised

Assess all certificates issued by that CA/intermediate within the risk window. Coordinate trust-store updates, revocations/reissuances, endpoint bindings, and client compatibility. Root/CA trust changes can affect more than a single service.

### 15.2. When a private key is compromised

Identify every certificate using the key, where the key is stored, processes permitted to read it, and backup copies. Revoke/reissue with a new key; inspect HSM/KMS/secret store access logs and remove unneeded copies.

## 16. Governance and change management

Certificate changes require an owner, purpose, and approval commensurate with impact.

Change records should include:

- Certificate/endpoint ID.
- Old/new fingerprint.
- Before/after issuer and SAN.
- Key algorithm and usage.
- Target environment.
- Requester and approver.
- Reason/ticket.
- Effective time and rollback.
- Verification evidence.
- Monitoring window.

Separate permissions among CA administrator, enrollment requester, key custodian, deployment operator, and trust-store administrator where appropriate. Never let a single principal request, approve, sign, deploy, and delete audits for a certificate change.

## 17. Scoped testing of certificate change monitoring

Testing steps:

1. Reconcile the certificate inventory with CAs and cloud managers.
2. Compare actual endpoint fingerprints against the baseline.
3. Test SAN/issuer/key change alerts using a test certificate.
4. Verify CA audits record requester and approver.
5. Test enrollment policies and SAN supply restrictions.
6. Test trust-store changes in a test environment.
7. Test mTLS client CA updates and identity mappings.
8. Verify renewal failure alerts prior to expiration.
9. Test revocation and confirm verifiers handle it properly.
10. Check CT alerts for public domains in scope.
11. Correlate events with deployment/change tickets.
12. Verify no private keys or secrets are logged.
13. Test response runbooks and rollbacks.
14. Compare alerts against live endpoints after changes.

Use test CAs/keys and staging endpoints. Do not revoke production certificates or alter live trust anchors solely for testing.

### 17.1. Negative tests

Create a test certificate with an unauthorized SAN/issuer or attempt to bind a certificate to the wrong environment. Monitoring must detect it or policy enforcement must deny it. Verify denied events as well to prove auditing captures them.

### 17.2. Evidence

Retain certificate metadata, fingerprints, CA events, endpoint observations, trust-store versions, change tickets, alerts, and verification results. Do not store private keys or passwords in reports.

## 18. Common attack paths

| Starting point | Weak condition | Impact path |
|---|---|---|
| CA enrollment policy | Requester can specify arbitrary SANs | Issues certificates for unauthorized hostnames |
| Compromised DNS API token | Uncontrolled domain validation | Issues certificates for subdomains |
| Trust store update | New CA added without review | Trusts certificates from an uncontrolled CA |
| mTLS client CA change | Trust policy expanded | Workload impersonates service identity |
| Signing key compromise | Shared or exportable key | Signs unauthorized artifacts |
| Wildcard certificate | Private key widely distributed | Compromises multiple hostnames simultaneously |
| Load balancer binding | Certificate replaced without audit | Endpoint uses unexpected identity |
| Revocation gap | Clients skip revocation checks | Compromised certificate remains accepted |
| Renewal automation | Broad ACME credentials | Out-of-scope issuance or DNS changes |
| Legacy trust bundle | Old CA still trusted | Trust chain no longer appropriate |

## 19. Remediation prioritization

| Finding | Potential impact | Remediation approach |
|---|---|---|
| New certificate without change record | Spoofed identity or endpoint | Verify issuer, requester, and binding |
| Out-of-ownership SAN | Identity scope expansion | Revoke/reissue and tighten enrollment |
| Exportable private key | Key theft | Use HSM/KMS, non-exportable keys |
| Unreviewed new trust anchor | Trust expansion | Review, approve, and version trust bundles |
| Overly broad mTLS CA list | Service impersonation | Narrow CAs and identity mappings |
| Revoked cert still in use | Prolonged credential compromise | Check revocation propagation |
| Unmonitored renewals | Outage or weak fallback | Alert early and test automation |
| Certificate binding drift | Endpoint identity mismatch | Verify runtime and audit deployments |

Assign high priority to CAs, signing keys, root/intermediate trusts, wildcard certificates, mTLS trusts, and public production endpoints.

## 20. Certificate inventory example

~~~yaml
certificate:
  id: cert-api-prod-001
  fingerprint_sha256: example-fingerprint
  serial_number: example-serial
  subject: CN=api.example.com
  san:
    - api.example.com
  issuer: approved-public-ca
  key:
    algorithm: ECDSA
    curve: P-256
    private_key_reference: kms://prod/tls/api-example
    exportable: false
  usage:
    - server_auth
  validity:
    not_before: "2026-11-01T00:00:00Z"
    not_after: "2027-02-01T00:00:00Z"
  binding:
    environment: production
    endpoint: api.example.com:443
    owner: api-platform
  lifecycle:
    state: active
    renewal_method: managed-automation
    review_date: "2026-12-01"
  monitoring:
    issuance_event: required
    fingerprint_drift: alert
    expiry_days_warning: 30
    revocation_check: required
~~~

The inventory contains only references to private keys, not key material. Fingerprint, serial, and validity values must come from the actual certificate.

## 21. Certificate change event example

~~~json
{
  "event_type": "certificate.binding.changed",
  "event_id": "cert-event-example-42",
  "timestamp": "2026-11-28T10:15:30Z",
  "actor": "deployment-identity-prod",
  "target": {
    "service": "customer-api",
    "endpoint": "api.example.com:443",
    "environment": "production"
  },
  "certificate": {
    "old_fingerprint": "old-example-fingerprint",
    "new_fingerprint": "new-example-fingerprint",
    "issuer": "approved-public-ca",
    "san": [
      "api.example.com"
    ],
    "key_algorithm": "ECDSA"
  },
  "change": {
    "ticket": "CHG-EXAMPLE-204",
    "approval": "approved",
    "result": "success"
  }
}
~~~

Actual events must be signed or integrity-protected per the logging system. Do not treat a caller-supplied approval field as proof of approval without cross-checking the change system.

## 22. Certificate change monitoring lifecycle

1. **Inventory:** collect certificates, key references, CAs, bindings, and owners.
2. **Baseline:** record fingerprints, SANs, issuers, usage, and trust chains.
3. **Ingest:** collect CA, ACME, HSM/KMS, registry, and endpoint events.
4. **Normalize:** standardize fingerprints, serials, SANs, and identities.
5. **Correlate:** link change events with deployments, DNS, and approvals.
6. **Detect:** alert on issuer/SAN/key/trust drift.
7. **Triage:** verify expected versus unexpected changes.
8. **Respond:** revoke, rotate, reissue, and fix bindings if necessary.
9. **Verify:** check endpoint and client trust state.
10. **Review:** update policies, owners, and baselines.

## 23. Certificate change monitoring checklist

- [ ] Certificates are inventoried by endpoint, environment, and purpose.
- [ ] Fingerprints, serials, SANs, issuers, and key usages are recorded.
- [ ] Private keys are stored only as references in the inventory.
- [ ] Root/intermediate CAs and trust stores are inventoried.
- [ ] CA issuance, renewal, reissue, and revocation are monitored.
- [ ] Enrollment templates, requesters, and SAN supply permissions are monitored.
- [ ] ACME accounts, DNS challenges, and automation credentials are monitored.
- [ ] Actual certificates served by endpoints are tracked.
- [ ] Issuer, SAN, key algorithm, and fingerprint drift are detected.
- [ ] mTLS client CAs and identity mappings are tracked.
- [ ] Trust-store and CA bundle changes are tracked.
- [ ] Events are correlated with DNS, deployments, and change tickets.
- [ ] Expiry/renewal failure alerts are configured.
- [ ] Revocation propagation and verifier behavior are checked.
- [ ] Responses exist for CA/key compromise.
- [ ] Alerts include owner, evidence, and confidence.
- [ ] Monitoring does not log private keys or secrets.
- [ ] Test certificates and staging are available for change-detection testing.
- [ ] Revoke/reissue/rollback runbooks exist.
- [ ] Inventory and baselines are updated after approved changes.

## Conclusion

Certificate change monitoring protects the trust chain by tracking certificates, private-key references, CAs, enrollment policies, trust stores, endpoint bindings, and actual verification states. Tracking expiration alone is insufficient; unexpected changes to SANs, issuers, keys, trust anchors, and mTLS policies must be detected. Combine CA audits, CT, ACME, HSM/KMS, secret managers, the cloud control plane, and endpoint observation to correlate with owners, deployments, and approvals. When anomalies occur, scope affected certificates/keys, revoke or reissue per process, verify trust propagation, and inspect live endpoints. Monitoring with clear inventory, baselines, evidence, and responses helps detect unauthorized trust expansion or certificate misuse early.
