# Responding to CA Compromise and Restoring Trust at Scale

A CA (Certificate Authority) is a root component of a certificate-based trust system. When a CA's signing key, issuance system, or request verification process is compromised, certificates issued within the affected scope may no longer be trustworthy. An incident can propagate across many services, devices, organizations, and certification chains. Recovery therefore requires coordinating investigation, containment, revocation, key replacement, distribution of new trust stores, and re-verification of dependent systems.

Not every CA-related incident means the CA's key was exposed. A responder outage, an altered issuance database, a hijacked admin account, or unauthorized signing key usage vary in severity and remediation. Response teams must determine what was compromised, the timeframe, and which CAs and certificates are affected, then choose the appropriate recovery scope.

This lesson covers response and recovery at a general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- Distinguish CA key compromise, issuance system compromise, and status service availability incidents.
- Determine blast radius across root CAs, intermediate CAs, RAs, and issued certificates.
- Organize containment, evidence preservation, and prevention of unauthorized certificate issuance.
- Select revocation or trust anchor removal measures suited to the compromised CA type.
- Plan key replacement, building a new CA, and certificate reissuance.
- Distribute updated trust stores and revocation status to dependent systems.
- Handle caches, OCSP stapling, CRLs, resumed sessions, and offline clients.
- Restore services in phases, validate broadly, and retire temporary exceptions.

## 1. Why Can a CA Incident Impact Systems at Scale?

A certificate is accepted when a verifier builds a path to a trust point and all related checks pass. A higher CA can issue certificates for subordinate CAs; subordinate CAs in turn issue certificates for users, devices, or services.

If an intermediate CA is compromised, forged certificates can be issued within the names or purposes that CA is permitted to issue. If a root CA is compromised, risk can span multiple subordinate CAs and multiple identity domains. If the RA system or issuance workflow is hijacked, attackers can request certificates with valid signatures issued to wrong subjects.

~~~text
                    ROOT CA
                       |
          +------------+------------+
          |                         |
   Intermediate CA A         Intermediate CA B
          |                         |
   Services / devices        Users / services
          |
    Leaf certificates

Compromise of a CA or issuance workflow
          |
          v
Unauthorized certificates may be accepted
          |
          v
Many services and clients rely on trust chain
          |
          v
Requires containment, trust replacement, and broad re-verification
~~~

Incidents can reach systems not directly connected to the CA. Offline devices may still hold old certificates and old trust stores; services may hold OCSP responses or CRLs in cache; resumed TLS sessions may skip full certificate re-validation.

## 2. Classifying the Incident Before Selecting Countermeasures

The right response depends on which component was affected. Do not purge a CA from every trust store or replace all certificates solely for an OCSP responder connectivity error.

| Incident Type | Observable Symptoms or Scope | Primary Response |
|---|---|---|
| CA private key exposed or used without authorization | Certificates signed outside workflow may exist | Isolate key and CA, identify unauthorized certs, revoke or remove trust |
| CA/RA system hijacked | Requests, approvals, or subject data altered | Halt or restrict issuance, preserve logs, audit records, and reissue certs |
| CA admin account hijacked | Unusual changes to configs, profiles, or approval rights | Disable account, rotate credentials, audit changes and permissions |
| OCSP responder key compromised | Status responses may be forged | Isolate responder, replace responder key/cert, verify and republish status |
| CRL/OCSP unavailable | Clients cannot fetch fresh status | Restore status service and apply approved fail-closed or fallback policy |
| Trust store or profile misconfiguration | Out-of-scope certs accepted or valid certs rejected | Narrow trust, fix profile, and test paths |
| CA expired or unable to operate | Unable to issue or renew as planned | Plan CA migration and reissue certs before service disruption |

### Key Compromise Differs from Availability Outage

If an OCSP responder becomes temporarily unreachable, that alone does not prove the CA was compromised. Distinguish network faults, operational errors, data sync errors, and evidence of response forgery.

If a CA signing key is exposed, merely restoring the responder is insufficient. An untrusted party may have already used that key to sign forged certificates. You must assess all certificates potentially issued without authorization and replace the trust foundation.

### Determining Blast Radius

Initial assessment must answer:

- Which CA is affected: root, intermediate, issuing CA, or responder?
- Was the private key exposed, copied, or used outside workflow?
- Were the issuance system, RA, admin accounts, or key store hijacked?
- Can start and end timestamps be established?
- Which profiles, namespaces, subject types, and purposes fall in scope?
- Which certificates were issued during the suspected timeframe?
- Which services, clients, devices, and organizations trust this path?
- Were any leaf certificates or keys exposed outside the CA scope?

If scope cannot yet be determined, apply temporary protections to high-risk services while continuing investigation.

## 3. Activating Response and Preserving Evidence

A CA incident impacts the authentication foundation of many systems. Designate a single coordination lead and assign clear owners across PKI, service operations, identity, networking, legal, and communications.

### Roles to Coordinate

- **Incident lead:** coordinates priorities, decides containment scope, and tracks progress.
- **PKI/CA owner:** knows CA structure, profiles, keys, issuance workflows, and revocation.
- **Security operations:** analyzes intrusion indicators, logs, endpoints, and unauthorized activity.
- **Service owners:** identify dependent services, assess impact, and confirm recovery.
- **Identity/device owners:** manage subjects, devices, keys, and certificate reissuance.
- **Communications/legal/compliance:** manage notifications, contractual obligations, and reporting requirements where applicable.

### Preserving Evidence

Before altering systems, preserve appropriate evidence without delaying urgent containment:

- Logs of certificate requests, approvals, issuances, revocations, and profile changes.
- Administrative access, strong authentication, and privilege change logs.
- HSM or key-protection device logs, including key usage operations.
- Configuration state of CA, RA, OCSP responder, and CRL distribution.
- Copies of suspicious certificates, chains, and related status responses.
- Network and host monitoring data during the impact window.
- Timestamps, actors, and rationale for every response action.

Store evidence copies under integrity-preserving and access-controlled procedures. Never share private keys, passwords, or sensitive data over unprotected channels.

### Halting Unauthorized Issuance

If the issuance workflow may be controlled by an attacker, suspend or restrict certificate issuance from affected CAs/profiles. Isolate compromised accounts or systems, secure key hardware, and revoke suspicious admin privileges.

If a CA key is still needed for an emergency operation, strictly control its usage with independent approval and logging. Never keep routine issuance running simply because services remain up.

## 4. Scoping Affected Certificates

Investigation scope must not rely solely on certificates responders have already seen. Cross-reference multiple data sources to find issued certificates, active certificates, and certificates potentially issued outside workflow.

### Data Sources

- CA issuance database.
- RA logs and request approval systems.
- Certificate inventories for devices, services, and users.
- Managed certificate stores and deployment configurations.
- Authentication logs at proxies, gateways, servers, and services.
- CRLs, OCSP responses, and status update history.
- Certificate Transparency (CT) logs for certificates within public logging scope.
- Pre-incident change, reissuance, and revocation records.

CT is helpful for certain public web PKI systems, yet does not cover all internal PKIs or all certificate types. Never treat absence from CT as proof that an internal certificate does not exist.

### Classifying Certificates

Build a list organized by:

- Issuer and serial number.
- Certificate fingerprint.
- Subject or mapped principal.
- Certificate type and profile.
- EKU, Key Usage, SAN, and name scope.
- Issuance, validity start, and expiration timestamps.
- Intermediate CA and path to trust anchor.
- Consuming services, devices, or partners.
- Current status and required action.

### Establishing the Suspected Time Window

If evidence pinpoints CA key exposure at a specific time, the suspected window can begin at the earliest instant unauthorized key access could have occurred. If the timestamp is unclear, do not pick an overly narrow cutoff. Examine the entire period since the last confirmed assurance that keys and issuance workflows were clean.

Certificates issued during the suspected window must be evaluated by request source, approver, profile, identity, public key, and usage traces. A certificate validly issued prior to the incident can still be affected if the subject's or device's private key was exposed separately.

### Distinguishing Legitimate Workflow Certs from Unauthorized Certs

A certificate with a valid CA signature is not necessarily issued to the right subject. Cross-check original requests, identity verification proof, approvals, and certificate attributes. Certificates missing request records, bearing unusual attributes, or issued by suspicious accounts warrant priority investigation.

## 5. Containing Compromised CAs and Keys

Containment must prevent continued use of compromised keys or workflows while avoiding evidence destruction or erasing data needed for recovery.

### Component Containment

- Halt or restrict issuance from affected CAs.
- Block anomalous admin accounts, service accounts, and access rights.
- Isolate CA, RA, or management hosts showing signs of compromise.
- Secure HSMs, tokens, or signing-key devices.
- Disable automated integrations that may keep submitting signing requests.
- Restrict access to admin interfaces and signing services.

### Handling Signing Keys

If a CA key is suspected of compromise, stop using it to sign new certificates. Generate new keys in a controlled environment with proper approvals and protections.

Do not copy old keys onto another device to resume operations before determining compromise scope. If key backups exist, verify whether backups were affected or accessed without authorization.

### Responder Key Compromise Case

If an OCSP response-signing key is compromised while the issuing CA key remains safe, isolate the responder, replace its key/certificate, and check for potentially forged responses. Verify whether clients trust authorized responders under proper chains and OCSP purposes.

Replacing a responder key does not automatically remediate wrongly issued leaf certificates. Investigate both scopes separately.

## 6. Revocation and Trust Removal by CA Type

Revocation is part of response, yet the mechanism required depends on the certificate's position in the chain.

### Compromised Intermediate or Issuing CA

The superior CA can revoke the intermediate CA certificate via the appropriate status mechanism. Verifiers must check revocation status of intermediate CA certificates along the path and ensure no unintended alternate paths are accepted.

Beyond publishing revocation, distribute removal or block configurations for the affected CA if systems have custom trust management. Some clients or devices may cache intermediates or hold other cross-signed paths.

### Compromised Root CA

Root CAs are typically configured directly as trust anchors. In many systems, trust anchors are not processed like standard CA certificates during revocation checking. Therefore, merely publishing a CRL or OCSP response does not guarantee every client will stop trusting a compromised root.

The core action is usually removing the compromised trust anchor from relevant trust stores and transitioning to a securely generated new root. Determine how to distribute trust stores across each device group, service, and partner.

### Unauthorized Leaf Certificates

Revoke leaf certificates identified as unauthorized or affected per policy. If the subject's private key was also exposed, rotate keys rather than merely issuing a new certificate with the old key.

### When CRL or OCSP Is Insufficient

Do not rely solely on a single status mechanism if clients do not support it or fail to update promptly. You may need:

- Emergency blocklists at gateways or services.
- Trust store updates removing affected CAs or certificates.
- Rejection policies by issuer, serial, or fingerprint within defined scope.
- Revocation of sessions, tickets, or tokens that may continue representing affected identities.
- Configuration updates on offline devices once they reconnect.

Supplementary blocklists require clear scope, expiration, and owners. Never leave temporary exceptions active indefinitely.

## 7. Building a New CA and Rotating Keys Safely

If a CA key is compromised or trust in the issuance workflow cannot be restored, build a new trust domain. Creating a new CA must occur in a cleaned, controlled environment.

### Prerequisites Before Creating a New CA

- Confirm compromised systems and accounts are isolated and remediated.
- Verify key generation environments and key protection hardware are secure.
- Review admin permissions, approvals, and separation of duties.
- Define namespaces, profiles, policies, and issuance purposes.
- Inventory services, devices, users, and partners requiring migration.
- Define revocation status publication and certificate distribution points.
- Prepare fallback plans if trust store rollout fails.

### Creating a New Root

A new root requires a new key pair, approved identifiers and policies, an appropriate validity period, and key protection procedures. Private keys should be generated and stored in appropriate protective environments; usage rights must be restricted with multi-party controls for sensitive operations.

Never reuse the private key of an old CA suspected of compromise. Never create a new root from an unverified host.

### Creating Intermediate CAs and Profiles

If architecture uses intermediate CAs, issue intermediate certificates from the new root and constrain scope with Basic Constraints, Key Usage, path length, Name Constraints, and suitable profiles.

Separate profiles for users, devices, services, and other purposes. Issue only attributes the RA workflow actually verifies. Separate issuance, approval, and operational privileges to reduce the risk of a single account self-requesting and self-approving privileged certificates.

### Testing the New CA Before Use

- Verify chain from leaf to new root.
- Verify KU, EKU, SAN, policies, and constraints.
- Test issuance, renewal, revocation, and status queries.
- Test compatibility across target clients and services.
- Verify authorization outcomes for valid, wrong-purpose, and out-of-scope certificates.
- Test backups, recovery, and key-usage workflows.
- Verify logging, alerting, and approvals.

## 8. Reissuing Certificates and Rotating Keys

Once the new CA is ready, reissue certificates according to verified identities and profiles. Do not blindly copy attributes from old certificates without confirming subjects remain accurate.

### Risk-Based Reissuance

Prioritize in order:

1. Authentication services, network infrastructure, identity management, and core security systems.
2. Public-facing services or services accessing sensitive data.
3. Administrative devices, endpoints, and internal service identities.
4. Users, partners, and lower-risk systems by dependency impact.

Actual ordering must reflect impact analysis and transition capability. Do not break authentication for essential dependent systems by removing the old CA before the new trust is distributed.

### Rotating Keys When Needed

If a leaf key was exposed or potentially copied, generate a new key pair in an appropriate environment and issue a new certificate. Revoke the old certificate and handle related key copies, backups, or devices.

If the leaf key was unaffected while the issuing CA was compromised, you still must issue a new certificate under the new CA because the old trust chain is no longer accepted. Retaining the leaf key is permissible only when risk assessment confirms the key is safe and policy allows; for sensitive identities, key rotation is usually the safer choice.

### Keeping Subject Identities Stable

When changing CAs or keys, the user, device, or service principal often remains the same entity. Keep stable identifiers per verified records while updating certificate issuer, serial, and fingerprint. Never use certificate serials or fingerprints as long-term subject identifiers.

### Retiring Old Certificates

Once new certificates are live and clients have migrated, revoke or block old certificates per plan. Monitor connections still using old issuers to spot un-updated devices or missed services.

## 9. Distributing New Trust Stores at Scale

Restoring trust depends on verifiers receiving the right new trust store. A newly created CA not yet distributed to clients will not restore connections. Conversely, if the old root remains in trust stores, clients can keep accepting certificates from the compromised domain.

### Identifying All Trust Consumers

List:

- Servers and services verifying client certificates.
- Browsers, workstations, and endpoints.
- Proxies, gateways, load balancers, and service meshes.
- Automation tools, agents, and integration systems.
- Network devices, IoT devices, and managed appliances.
- Partners, vendors, and inter-organizational systems.
- Applications using private trust stores or bundled CA files.

Do not assume every application on a host shares one trust store. Identify the exact trust source for each group.

### Distribution Channels

New trust stores must be distributed via authenticated, integrity-protected management channels. Updates need versioning, publisher identity, target scope, and post-install verification.

Do not deliver a new root over a channel controlled by the compromised old CA. Provide independent verification so clients confirm the new trust anchor is genuinely approved by the organization.

### Group-Based Rollout

Divide into:

- Pilot group managed by PKI and service owners.
- Critical infrastructure group.
- Centrally managed devices and users.
- Partner services and infrequently connected devices.
- Offline groups or systems with special update workflows.

Each group needs an owner, completion deadline, and trust store version confirmation method. Never declare full recovery solely because central servers updated.

## 10. CRL, OCSP, Caches, and OCSP Stapling During Transition

CRL and OCSP are the two main revocation status distribution mechanisms. When a CA or responder is compromised, stale responses may persist in caches and must be handled per policy.

### CRL

A CRL is a CA-signed list of revoked certificates. Post-incident, publish an updated CRL from a verified source ensuring revocation data reflects affected certificates.

Clients may cache CRLs until the next update timestamp. If a new CRL is un-distributed or unreachable, devices may keep using stale status per their behavior. Check `nextUpdate`, distribution points, and policies when CRLs are unavailable.

### OCSP

An OCSP responder returns status for a specific certificate. If the responder key or status data was affected, verify response trustworthiness before continuing use.

When replacing a responder or CA, update addresses, authorized responder certificates, trust paths, and related configs. Clients must check response signatures, CertID, status, and timestamps; never treat stale or unverifiable responses as `good`.

### OCSP Stapling

Servers can cache signed OCSP responses and attach them during TLS handshakes. Post-incident, servers may keep serving stale staples until caches refresh or expire. You must:

- Refresh responses from a verified responder.
- Purge or invalidate staples tied to affected certificates/CAs.
- Check `nextUpdate` and timestamps.
- Confirm all TLS termination nodes received updated status.
- Test client behavior when staples are missing or invalid.

### Caches and Stale Status Data

Caches may live in clients, proxies, gateways, TLS libraries, responders, or intermediaries. During recovery, inventory where caching exists and define how to refresh or purge it. Never assume a single CRL or OCSP update instantly alters every client's decisions.

## 11. Handling Sessions, Tokens, and Offline Devices

Revoking a certificate does not automatically terminate all previously authenticated sessions. Connections may continue via session resumption, session tickets, or post-auth application tokens.

### Resumed TLS Sessions

When a certificate is revoked or a CA is distrusted, evaluate:

- Session ticket lifetimes and resumption capability.
- Rotating or invalidating ticket encryption keys.
- Purging session caches at proxies and services.
- Enforcing full handshakes following trust changes.
- Policies rejecting sessions tied to affected principals or certificates.

Never assume all implementations share identical ticket revocation mechanisms. Verify per actual component and apply application-layer controls where needed.

### Tokens and Application Sessions

If certificates are used to log in or acquire tokens, tokens may outlive certificate revocation. Check token lifetimes, revocation mechanisms, account status, and session invalidation methods. For sensitive operations, re-verify identity or status before permitting actions.

### Offline Devices

Offline devices may miss new trust stores or revocation lists for extended periods. You must:

- Define when devices must reconnect to update.
- Enforce access restriction policies for trust-unsynced devices.
- Prepare authenticated update channels for remote devices.
- Verify devices post-update before restoring privileges.
- Handle lost, un-updatable, or unmanaged devices.

Never allow offline devices to keep trusting a compromised CA indefinitely simply because updates are hard.

## 12. Phased Recovery

A phased plan reduces the risk of reopening a compromised trust path while restoring operations.

### Phase 1: Stop Ongoing Incident

- Activate incident coordination and preserve evidence.
- Halt issuance from affected CAs or profiles.
- Isolate compromised keys, accounts, and hosts.
- Block certificates or access paths confirmed dangerous.
- Protect high-risk services during investigation.

### Phase 2: Scope and Design Replacement

- Inventory affected CAs, certificates, services, and clients.
- Determine which roots, intermediates, responders, or workflows must be replaced.
- Create a new trust domain if needed.
- Design profiles, namespaces, issuance flows, and revocation status.
- Plan trust store distribution and certificate reissuance.

### Phase 3: Deploy New Trust

- Generate and test new root/CA in a secure environment.
- Distribute new trust anchors via independent authenticated channels.
- Deploy intermediate CAs and status configurations.
- Issue new certificates to services and clients in priority order.
- Configure proxies, gateways, and backends to use the new trust domain.

### Phase 4: Migrate and Remove Old Trust

- Migrate client and service groups onto new certificates.
- Monitor connections still using old issuers or trust anchors.
- Remove the compromised root from trust stores per plan.
- Revoke or block old certificates and related sessions.
- Retire temporary exceptions, fallbacks, and transition configs.

### Phase 5: Verify and Close Incident

- Verify new chains, purposes, identities, and revocation status.
- Verify online, offline, and partner client groups.
- Confirm no unintended trust paths remain.
- Review logs, alerts, and post-recovery issuance activity.
- Conduct post-incident review and update procedures.

## 13. Broad Recovery Verification

Recovery is complete only when dependent components are verified—not merely when the new CA issues a single test certificate.

### Verification Matrix

| Check Category | Verification Question | Expected Outcome |
|---|---|---|
| New root | Do trust stores hold the right approved new root? | Yes, signatures and distribution origin verified |
| Old root | Where is the compromised CA still trusted? | Removed or blocked within scope |
| Intermediate | Do paths terminate at authorized CAs? | Yes, matching constraints and profiles |
| Leaf certificate | Do new certs have accurate subjects, purposes, and validity? | Yes, no compromised keys used |
| Revocation | Do CRL/OCSP reflect fresh, verifiable status? | Yes, no invalid stale responses accepted |
| Proxy/gateway | Do they trust the right CA and client profile? | Yes, identity headers originate solely from verified sources |
| Backend | Are proxy-bypass paths blocked? | Yes, accepting connections only from authenticated proxies |
| Session/token | Were affected sessions and tokens handled? | Yes, per policy and lifetime |
| Offline clients | Updated prior to restoring privileges? | Yes, or restricted until synced |
| Partners | Received new trust and confirmed cutover? | Yes, with owner confirmation |

### Negative Testing

Beyond successful connections, verify:

- Certificates from the compromised old CA are rejected.
- Out-of-scope CA certificates are not accepted.
- Revoked old leaf certificates cannot authenticate.
- New certificates with wrong EKU, wrong SAN, or wrong profile are rejected.
- Unauthorized cross-signed paths cannot establish unintended trust.
- Clients lacking updated trust stores cannot retain indefinite exception access.
- Resumed sessions or old tokens do not preserve revoked privileges.

### Service Owner Sign-Off

Each service owner must verify their application uses the right trust store, CA, certificate, and revocation status. The PKI team cannot certify every application independently without knowing its private stores or internal validation logic.

## 14. Communicating and Coordinating with Dependent Parties

A CA incident can affect customers, partners, and vendors. Notifications must be clear, consistent, and avoid disclosing details that increase risk.

Coordination details should include:

- Affected CA, profiles, or certificate groups.
- Required actions and deadlines.
- New trust anchors and channels to verify authenticity.
- Instructions to reissue certificates and rotate keys.
- Handling for offline or unsupported devices.
- Points of contact and transition error reporting.
- Completion confirmation criteria.

Never send private keys or passwords in notifications. When distributing trust anchors, provide independent verification methods so recipients confirm files were not swapped.

## 15. Post-Incident: Preventing Recurrence

After recovery, address root causes and improve early detection.

### Protecting CA Keys

- Use HSMs or key protection environments commensurate with risk.
- Restrict key usage rights and separate requesters, approvers, and operators.
- Require multi-party approvals for critical operations.
- Control backups and run periodic restore tests.
- Monitor anomalies in signing volume, types, and timing.
- Maintain rehearsed key rotation and CA replacement procedures.

### Protecting Issuance Workflows

- Verify identity and request rights per profile.
- Restrict attributes permitted in certificates.
- Never allow requesters to self-grant special roles or privileges.
- Log requests, approvals, issuances, and revocations.
- Audit accounts, APIs, and automated integrations holding issuance rights.
- Monitor for out-of-workflow or out-of-namespace issuance.

### PKI Health Checks

Monitor:

- Age and status of CAs, intermediates, and leaf certificates.
- Certificate validity, renewal rates, and renewal errors.
- Availability, freshness, and signatures of CRL/OCSP.
- Issuance volumes by profile and CA.
- Trust store and profile modifications.
- Key administration and hardware protection activity.
- Clients still using old CAs or out-of-policy trust anchors.
- Connection failures due to trust paths, revocation, or wrong purpose.

### Recovery Drills

Organizations should drill scenarios such as intermediate key exposure, root replacement, responder compromise, and offline clients missing trust updates. Drills should measure detection time, containment time, client migration rate, remaining old-CA dependencies, and backup recovery capability.

## 16. Common Mistakes

- **Revoking only leaf certs while ignoring the compromised CA:** additional forged certificates can still be issued and accepted.
- **Issuing only a CRL for a compromised root:** many clients do not evaluate trust anchors like normal certs; remove the root from trust stores.
- **Continuing to sign with the old CA key during investigation:** can create additional untrusted certificates.
- **Creating a new CA on an uncleaned system:** new keys or workflows may immediately be compromised too.
- **Overlooking intermediate CAs and cross-signing:** alternate paths can preserve unintended trust.
- **Using one shared trust store for all purposes:** a CA trusted for Internet servers may be accepted mistakenly for internal client auth.
- **Updating only central servers:** browsers, devices, private app stores, and partners may retain old trust.
- **Ignoring OCSP stapling and caches:** servers may continue sending stale status responses.
- **Assuming certificate revocation kills all sessions:** session tickets and application tokens may remain active.
- **Failing to rotate exposed leaf keys:** issuing a new cert with an old key fails to address copied private keys.
- **Failing to keep subject identifiers stable:** switching CAs can create duplicate principals or break audit links.
- **Leaving temporary exceptions open indefinitely:** un-updated devices keep trusting the compromised CA.
- **Closing an incident after testing one service:** fails to prove the full dependent ecosystem migrated.

## 17. Self-Check Exercises

1. An intermediate CA shows signs of unauthorized signing key usage, while the root CA remains safe. Outline the sequence for containment, investigation, intermediate revocation, and leaf certificate migration.
2. A root CA is compromised and installed directly in many clients' trust stores. Why might publishing a CRL alone be insufficient? Propose a trust anchor replacement plan.
3. An organization cannot determine when a CA key was exposed. Define how to choose the suspected window and which data sources to cross-check.
4. An OCSP responder key is suspected compromised while the issuing CA key remains safe. Distinguish steps to replace the responder from steps to handle leaf certificates.
5. A server keeps sending a stale OCSP staple after a certificate is revoked. List caches, TLS termination nodes, and timestamps to inspect.
6. An offline device has not received the new trust store. Propose a policy for when it reconnects and prerequisites before restoring access.
7. A client certificate was revoked, yet session tickets and app tokens remain valid. Draft a plan to invalidate related sessions and privileges.
8. Design a recovery verification matrix covering new root, intermediate, leaf, CRL/OCSP, proxy, backend, offline clients, and partners.
9. After CA migration, some services still connect via an old cross-signed path. Determine how to detect and eliminate out-of-policy paths.
10. Build a CA incident drill plan covering roles, evidence collection, containment criteria, migration deadlines, and closure conditions.

## Conclusion

Responding to CA compromise requires pinpointing affected components, halting continued use of untrusted keys or workflows, scoping impacted certificates, and moving all dependent systems onto a verified trust foundation. For intermediate CAs, address CA certificates and related paths; for compromised roots, typically remove the old trust anchor and distribute a new root rather than relying solely on CRLs. Recovery also encompasses reissuing certificates, rotating exposed keys, and updating trust stores, CRL/OCSP, caches, sessions, and tokens. Close the incident only once service groups, clients, devices, and partners are verified, old trust paths are retired per plan, and CA governance controls are hardened.
