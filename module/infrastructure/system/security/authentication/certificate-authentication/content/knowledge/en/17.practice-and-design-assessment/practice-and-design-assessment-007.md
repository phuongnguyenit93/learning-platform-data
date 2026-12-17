# Evaluating Design Against Threat Models and Operational Requirements

A certificate-based authentication design can be cryptographically sound yet still insecure in deployment. A system might verify certificate signatures yet trust the wrong CA; authenticate a client yet map to the wrong principal; revoke a certificate while old sessions retain privileges; or deploy mTLS while another access path bypasses checks. Therefore, design evaluation must examine the threat model, trust boundaries, business requirements, and operational capability across the entire lifecycle simultaneously.

Threat modeling identifies assets to protect, potential attackers, data flows, and ways controls can fail. Operational requirements turn controls into procedures with owners, deadlines, monitoring, and recovery plans. A design is considered sufficient only when it explains how every critical risk is addressed and proves the system maintains a secure state under both normal operations and incidents.

This lesson guides evaluating certificate-based authentication designs at a general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- Identify assets, subjects, trust boundaries, and data flows in a certificate authentication system.
- Build a threat model covering issuance, key storage, handshakes, identity mapping, authorization, and revocation.
- Evaluate attack scenarios against CAs, certificates, private keys, proxies, trust stores, and revocation status.
- Translate security and operational requirements into testable design criteria.
- Evaluate availability, scalability, recovery, compatibility, and lifecycle governance.
- Create a risk register identifying controls, owners, and risk-acceptance evidence.
- Conduct a structured design review and make evidence-based decisions.

## 1. Why Combine Threat Modeling with Operational Requirements?

Threat modeling answers: what can be attacked, who can attack, what attack paths exist, and which controls prevent or detect them?

Operational requirements answer: who deploys and maintains controls, how does the system handle incidents, what state is monitored, how are changes approved, and how quickly does the service recover?

Both perspectives complement each other:

| Perspective | Core Question | Example in Certificate Authentication |
|---|---|---|
| Threat model | What can an attacker do? | Impersonate client, use cert from out-of-scope CA, steal key |
| Control design | What prevents or detects that behavior? | Chain verification, CA constraints, key protection, identity mapping |
| Operations | How is the control sustained? | Renewal, revocation, trust store updates, responder monitoring |
| Resilience | What happens when a control or dependency fails? | CA outage, OCSP failure, CA key compromise |
| Evidence | How do we know the design truly satisfies requirements? | Test results, logs, configs, drills, and owner sign-off |

For example, the requirement "use mTLS" is insufficient to conclude a design is secure. You must know which CAs are accepted, through what workflow clients receive certificates, how private keys are protected, how identities map, whether backends can be called directly, and how active sessions are handled when a certificate is revoked.

## 2. Defining Design Scope and Context

Before analyzing threats, agree on scope. If scope is unclear, the review team may miss dependencies or review too broadly without reaching actionable decisions.

### Defining Business Purpose

Document clearly:

- Which users, devices, services, or organizations the system must authenticate.
- Whether one-way or mutual authentication is required.
- Which resources and actions must be protected.
- Sensitivity level and impact if identity is spoofed.
- Authorized user groups, devices, and partners.
- Relevant legal, contractual, or internal policy requirements.

Do not start by picking a technology or a certificate field. Start from the security decisions the system must support.

### Defining Technical Scope

List components inside and outside scope:

- Root CA, intermediate CAs, issuing CAs, and Registration Authority (RA).
- Certificate request, approval, issuance, and management systems.
- Key stores, key protection devices, and backup mechanisms.
- Clients, devices, services, and applications using certificates.
- Proxies, gateways, load balancers, and TLS termination points.
- Trust stores, identity registries, and application-specific certificate stores.
- CRLs, OCSP responders, and status distribution mechanisms.
- Identity mapping, authorization services, and subject data sources.
- Logging, monitoring, alerting, and incident response systems.

### Identifying Assumptions and Dependencies

Each assumption needs an owner and a verification method. For example:

- "All backends accept traffic only from the proxy" must be proven via network configuration and direct access path tests.
- "CA issues certificates only to current employees" must be proven via RA workflows and HR data sources.
- "Private keys are non-exportable" must be confirmed via device configuration and administrative permissions.
- "Clients check revocation" must specify mechanism, cache lifetime, and behavior when responders are unavailable.

An unverified assumption must be recorded as a risk or prerequisite, never treated as an existing control.

## 3. Mapping Assets, Subjects, and Data Flows

### Assets to Protect

In a certificate system, assets extend beyond certificates themselves:

| Asset | Value to Protect | Consequence if Compromised |
|---|---|---|
| CA private key | Authenticity of issued certificates | Fraudulent certificates can be created within CA scope |
| Client/service private key | Subject's cryptographic identity | Others can impersonate the subject |
| Issuance records and RA data | Accuracy of identities and attributes | Certificates issued to wrong subjects or privileges |
| Trust store | Basis for deciding which issuers are trusted | Out-of-scope CAs accepted or valid CAs rejected |
| Principal mapping table | Link between certificate and business identity | Valid certificate bound to wrong account |
| Authorization policy | Decides permitted actions | Privilege escalation / over-privileged access |
| Revocation status | Ability to stop trusting certificates | Revoked certificates remain accepted |
| Session tickets and tokens | Ongoing access grants | Revoked identity retains active sessions |
| Logs and evidence | Detection, investigation, and audit capability | Cannot determine incident scope or root cause |

### Subjects and Roles

List legitimate subjects and potentially malicious actors:

- Legitimate users, administrators, PKI operators.
- Managed devices and unmanaged devices.
- Internal services, partner services, and public clients.
- CAs, RAs, OCSP responders, and trusted providers.
- External attackers, privilege-abusing insiders, and malware.
- Intermediary components that may be misconfigured or compromised.

Do not model only external attackers. Administrative mistakes, over-privileged service accounts, weak approval workflows, and synchronization bugs can produce identical security consequences.

### Authentication Flow Diagram

~~~text
Subject / Device
       |
       | certificate issuance request
       v
RA: verify identity and approve
       |
       v
CA: sign certificate
       |
       v
Protected certificate and private key store
       |
       | TLS / mTLS
       v
Proxy or Verification Service
       |
       +--> Trust store / chain validation
       |
       +--> CRL / OCSP
       |
       +--> Identity mapping
       |
       v
Authorization Policy
       |
       v
Protected Resource

Logs, monitoring, and response span the entire flow
~~~

The diagram must show which data crosses which boundaries, which components hold signing rights, which components can modify trust, and which components make final decisions.

## 4. Identifying Trust Boundaries

A trust boundary is where data or authority crosses from one control domain to another. This is where checks, authentication, and monitoring must sit.

Common boundaries:

1. Certificate requester to RA.
2. RA to CA or signing service.
3. Key store to application using the key.
4. Client to TLS termination point.
5. Proxy to backend.
6. Authentication service to identity mapping system.
7. Service to authorization source.
8. Internal system to external CAs or partners.
9. Administrative systems to trust stores and PKI configurations.

For each boundary, determine:

- Who are the sender and receiver?
- What data is transmitted?
- How does the receiver authenticate the sender?
- How are data integrity and freshness protected?
- Who is allowed to alter configurations or policies?
- If verification fails, does the system deny or fall back to a weaker mechanism?

### Example: TLS Termination at a Proxy

If a proxy verifies client certificates and forwards identity via headers, the backend cannot merely trust the header name. The backend must authenticate the proxy, accept requests only over trusted paths, and ensure the proxy strips client-supplied headers. If the backend can be reached directly, the design has an authentication bypass.

### Example: Inter-Organizational Trust

If a service accepts partner certificates, restrict the CAs, profiles, namespaces, and identities the partner is permitted to issue. Adding a partner's root to a shared trust store without purpose limits can extend trust to unrelated certificates.

## 5. Building the Threat Model

You can use STRIDE or an equivalent methodology for systematic review. STRIDE groups threats into spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.

| STRIDE Category | Question in a Certificate System | Example |
|---|---|---|
| Spoofing | Whom can an attacker impersonate? | Using stolen certificate or forging identity headers |
| Tampering | Which data or config can be altered? | Modifying trust store, profile, or mapping table |
| Repudiation | Which actions can be denied? | Issuing certificates without approval logs |
| Information Disclosure | Which secrets or identity data can leak? | Private keys, device IDs, or subject details |
| Denial of Service | Which component can halt authentication? | CA or OCSP responder outage |
| Elevation of Privilege | Which identity can gain higher privileges? | CN/OU mapped to administrative role |

### Flow-Based Analysis

For each data flow:

1. Identify assets transmitted or used.
2. Identify sender source and receiver target.
3. Determine which components an attacker could control.
4. Enumerate ways to spoof, tamper, replay, intercept, or disrupt.
5. Identify existing controls and failure points.
6. Determine impact if controls fail.
7. Record residual risk and responsible owner.

### Distinguishing Likelihood vs. Assumptions

A scenario does not have to be easy to exploit to merit recording. However, clearly state the prerequisites for the scenario to occur. For instance, stealing a CA key may require compromising an HSM or hijacking admin privileges; forging a header may only require a backend accepting requests from an untrusted network. Scenarios with different prerequisites and impacts must be prioritized accordingly.

## 6. Threat Catalog Specific to Certificate Authentication

### Issuance and CA Governance

- Requester self-asserts unverified identity or attributes.
- RA approves erroneously or one account can both request and approve.
- CA key is leaked or used outside ceremony.
- Admin accounts, issuance APIs, or automation systems are compromised.
- CA issues certificates with wrong namespace, wrong profile, or wrong purpose.
- Certificates are reissued to another subject due to identifier reuse.

### Key Storage and Usage

- Private keys are exported, copied, or stored insecurely.
- Multiple subjects share one key, making accountability impossible.
- Applications hold broader key usage permissions than needed.
- Hardware keys lose availability or are misconfigured.
- Backups contain unprotected keys or fail to restore.

### Certificate Verification

- Trust store is overly broad or contains out-of-scope CAs.
- Incomplete checking of chain, EKU, Key Usage, SAN, or constraints.
- Ignoring revocation status or using overly stale responses.
- Improperly handling expired, invalid, or intermediate-missing certificates.
- Accepting cross-signed paths outside policy.
- Verifying names using unsuitable attributes or faulty normalization.

### Mapping and Authorization

- Using CN, email, or OU as a unique identifier.
- Mapping certificates from different CAs to the same principal.
- Using stale static attributes to grant permissions.
- Failing to separate identity authentication from authorization.
- Failing to check disabled principal status.
- Permitting fallbacks when identity is missing or ambiguous.

### Proxies, Gateways, and Integration

- Clients self-send forged identity headers.
- Proxy fails to strip inbound headers or appends values.
- Backend can be reached directly.
- Proxy–backend channel is unauthenticated.
- Multiple hops are allowed to rewrite identity without rules.
- Headers or assertions lack audience, lifetime, or replay protection.

### Operations and Resilience

- Mass certificate expiration due to failed renewals.
- CA or OCSP responder outages.
- Un-updated CRLs or clients using stale caches.
- Revoking certificates while session tickets or tokens remain valid.
- Root compromised yet only CRLs are issued without removing trust anchor.
- Offline devices fail to receive new trust stores.
- Restoring from backup without verifying integrity.

## 7. Translating Threats into Design Requirements

Every critical threat must lead to one or more testable requirements. Avoid vague statements like "protect keys well" or "verify certificates securely".

| Threat | Concrete Design Requirement | Verification Evidence |
|---|---|---|
| Unauthorized CA key access | Keys protected, signing permissions bounded, sensitive operations approved | Key protection device config, usage logs, access audit records |
| Certificate issued to wrong subject | RA verifies authoritative identity sources and separates request/approval | Procedures, sample records, request logs, and test results |
| Out-of-scope CA accepted | Trust policy restricts CAs by purpose and profile | Trust config, test certs from unauthorized CAs |
| Client impersonation | Mandate proof of key control and check certificate status | mTLS tests, auth logs, key-less certificate test cases |
| Wrong principal mapping | Use stable identifiers in right trust domain and require unique outcome | Mapping table, duplicate/ambiguity tests, audit logs |
| Forged identity headers | Proxy strips inbound headers, authenticates proxy–backend, blocks bypass | Forged header tests, direct backend access attempts |
| Revoked certificates remain usable | Revocation status and sessions/tokens handled within defined timeframes | CRL/OCSP tests, session invalidation, propagation time |
| CA or responder outage | Redundancy, alerting, and defined fail-safe behavior exist | Incident drills, recovery metrics, and test results |

### Writing Testable Requirements

A good requirement should include:

- **Subject and condition:** who or which component must act?
- **Behavior:** what must the system do?
- **Scope:** which endpoints, profiles, or subject groups does it apply to?
- **Failure outcome:** deny, isolate, alert, or which fallback mechanism?
- **Evidence:** what config, log, test, or drill verifies it?

Example:

~~~text
Insufficient requirement:
"The system must check client certificates."

Testable requirement:
"At the administrative endpoint, accept only client certificates with
a path to a trust anchor in the approved trust domain, matching the
client authentication profile, currently valid, unrevoked per
policy, and uniquely mapped to an active principal. Certificates from
CAs outside the allowlist must be rejected."
~~~

## 8. Evaluating Operational Requirements

A control without an owner or maintenance process degrades over time. Design reviews must evaluate both daily operations and anomalous situations.

### Issuance and Renewal

- Who verifies identity before issuance?
- Who approves privileged certificates?
- How are duplicate or wrong-namespace requests detected?
- Over what channel do subjects receive certificates?
- Where are keys generated and are they exportable?
- Who monitors expiration dates?
- Is renewal automated, and who receives failure alerts?
- Is there an overlap window between old and new certificates?

### Revocation and Identity Changes

- Who is authorized to request revocation?
- How long from reporting key loss until the certificate is rejected?
- How does the system behave when OCSP/CRL is unreachable?
- Are personnel, device, or permission changes reflected promptly?
- Does revoking a certificate invalidate associated sessions, tickets, and tokens?
- Can a single principal be blocked without revoking an entire CA?

### Availability

- Do CA, RA, and responders have appropriate redundancy?
- If the CA cannot issue new certificates, how long do existing services keep running?
- If OCSP fails, is policy fail-open or fail-closed? Why?
- Are there limits on status and certificate cache lifetimes?
- Is there capacity to handle mass renewals or post-incident reissuance?
- Does the system rely on a single trust store or single distribution point?

### Monitoring and Support

- Are there alerts for expiring certificates and renewal failures?
- Are handshake failure rates monitored by issuer, profile, and cause?
- Are sudden anomalies in issued certificate counts detected?
- Can logs correlate certificate, principal, permission decision, and session?
- Who responds to after-hours alerts?
- Is there a support workflow for clients losing keys, replacing devices, or failing to update?

### Recovery and Drills

- Are protected backups tested for recoverability?
- Is there a plan to replace roots/intermediates when a CA is compromised?
- Is there an independent channel to distribute new trust anchors?
- Is there an inventory of services and clients dependent on each CA?
- Are incident drills conducted with clear closure criteria?

## 9. Evaluating Key Design Decisions

### Mandatory or Optional mTLS?

Mandatory mode fits when every permitted client must hold a certificate identity. Optional mode should only be used when a group of clients requires certificate-less access and that group's permissions are clearly bounded. Never treat a successful TLS connection as proof a client was certificate-authenticated.

Design review must ask:

- Which endpoints mandate mTLS?
- Can clients without certificates proceed?
- Are invalid certificates rejected or downgraded to anonymous access?
- Do other endpoints bypass the mandatory policy?
- Is there a plan to transition from optional to mandatory?

### Single CA or Multiple Trust Domains?

A single CA simplifies administration but can create an overly broad trust scope. Multiple CAs or separated profiles bound purposes but increase operational, renewal, and monitoring costs.

Reviews must balance:

- Subject and purpose scope.
- Isolation level if one CA is compromised.
- Key governance and operational capacity.
- Compatibility with clients and partners.
- Trust store distribution and revocation costs.

### Attributes in Certificate vs. Dynamic Lookup?

Infrequently changing attributes with trustworthy issuance workflows can reside in certificates per profile. Frequently changing roles, departments, or permissions should be queried from an authoritative source after mapping the principal.

Design reviews must evaluate update latency, source unavailability, and behavior when data conflicts.

### Which Revocation Checking Mode?

Fail-closed reduces the risk of accepting certificates whose status cannot be verified, but responder outages can cause downtime. Fail-open increases availability, but may keep accepting revoked certificates.

There is no universal choice for every system. Classify endpoints by risk level, define outage tolerance, caching, redundancy, and exceptions. Every fallback must be bounded and monitored.

### Hardware Keys or Software Keys?

Hardware keys can reduce key exportability and support usage controls, but require accounting for device availability, recoverability, cost, PIN management, and integration. Software keys may be simpler, but require securing storage systems, access rights, and backups.

Evaluate based on risk level and practical operational capability, not technology labels alone.

## 10. Quantifying and Prioritizing Risks

A risk register keeps teams from forgetting risks after the meeting. Each risk must describe scenario, asset, prerequisites, impact, likelihood, controls, and residual risk.

### Sample Risk Register

| ID | Scenario | Impact | Existing Controls | Residual Risk | Owner | Status |
|---|---|---|---|---|---|---|
| R-01 | Unauthorized CA key usage | Widespread identity spoofing | HSM, separation of duties | Relies on admin and backup controls | PKI owner | Needs verification |
| R-02 | Backend trusts client-sent headers | Principal spoofing | Proxy strips headers | Need to test all listeners and bypass paths | Service owner | Open |
| R-03 | Out-of-scope CA accepted | Unauthorized client access | Dedicated trust store | Profiles and cross-signing unverified | Security owner | Open |
| R-04 | Revocation propagates too slowly | Revoked certificates retain access | OCSP/CRL | Caches and old sessions | Operations owner | Needs verification |

### Risk Scoring

Qualitative or quantitative scales may be used. A simple method evaluates:

- **Likelihood:** low, medium, high.
- **Impact:** low, medium, high, critical.
- **Detectability:** easy, medium, hard.
- **Blast radius:** single subject, single service, multiple services, or entire trust domain.

Never multiply two numbers and treat the product as objective truth. Scores are a prioritization tool; decisions must explain conditions, evidence, and uncertainty.

### Handling Residual Risk

Each residual risk must be:

- Remediated with additional controls.
- Reduced in scope or impact.
- Transferred via contracts or vendors with clear accountability.
- Time-boundedly accepted by an authorized party with compensating controls.

Engineering teams should not unilaterally accept critical business risks without authority. Exceptions must specify rationale, scope, expiration, approver, and closure criteria.

## 11. Example Design Review of an Internal Service mTLS Architecture

### Context

An internal service receives requests from other services. Each client is issued a certificate matching its registered service identity. TLS terminates at the gateway. The gateway verifies the client and passes the identity to the backend. The backend uses that identity to decide permissions for business APIs.

### Assets and Requirements

- CA and client private keys must be protected.
- Only registered services may connect to internal endpoints.
- Client identity must uniquely map to a principal.
- Each principal holds permissions only for approved APIs and data.
- Revoked certificates or locked principals must stop being accepted within a defined deadline.
- Gateway and backend must preserve trust boundaries.
- System must continue operating or fail safely when CA/OCSP experiences outages.

### Threat Scenarios

| Scenario | Weakness to Look For | Control Requirement |
|---|---|---|
| Foreign service uses cert from public CA | Client trust store too broad | Accept only internal trust domain and profile |
| Client spoofs admin service header | Gateway fails to strip inbound headers | Strip then recreate header post-authentication |
| Backend called directly | Listener does not restrict sources | Block bypass paths and authenticate gateway |
| Certificate stolen | Private key unprotected | Protect keys, restrict privileges, revoke rapidly |
| Principal locked while cert valid | Checks certificate only | Query current principal status and authorization |
| OCSP down | No failure policy | Specify fail-safe, redundancy, and cache lifetime |
| CA compromised | No trust replacement plan | Isolation workflow, new root, and trust store distribution |

### Proposed Control Architecture

~~~text
Service client
   |
   | client certificate + private key proof
   v
Gateway
   |-- check trust domain and profile
   |-- check chain, validity, EKU, revocation
   |-- map identifier per profile
   |-- strip inbound headers, emit canonical identity
   |
   | mTLS to backend
   v
Backend
   |-- verify gateway
   |-- accept identity only from gateway
   |-- check principal status
   |-- enforce permissions by API and resource
   v
Business Data
~~~

### Acceptance Criteria

The design passes only with evidence that:

1. Clients from out-of-scope CAs are rejected.
2. Wrong-profile, wrong-EKU, expired, or revoked certificates are rejected per policy.
3. Clients lacking the matching private key cannot complete mTLS.
4. Spoofed headers sent by clients cannot alter the principal.
5. Backends reject direct connections or connections from unauthenticated proxies.
6. Non-existent or ambiguously mapped identifiers never gain default permissions.
7. Locked principals cannot continue accessing with valid certificates.
8. Procedures exist for CA/OCSP failures and behavior is tested.
9. Monitoring covers renewals, revocations, trust changes, and authentication failures.
10. Recovery plans exist if a CA or key is compromised.

### Residual Risks

Even when the design meets the criteria above, residual risks may persist—such as a client key copied prior to detection, tampering with identity source data, misconfiguration on an un-updated gateway, or offline devices lacking new trust stores. These risks need specific owners, deadlines, and monitoring measures.

## 12. Design Review Meeting Checklist

### Context and Assets

- [ ] Business goals, endpoints, and subject groups defined.
- [ ] Assets, sensitive data, and compromise impacts enumerated.
- [ ] Components and external dependencies cataloged.
- [ ] Assumptions and scope boundaries documented.

### Threat Model

- [ ] Data flow diagrams and trust boundaries reviewed.
- [ ] External attackers, insiders, and compromised components considered.
- [ ] STRIDE categories or equivalent methodology applied.
- [ ] Spoofing, tampering, disclosure, DoS, and elevation scenarios evaluated.
- [ ] Risks across CA, keys, trust stores, proxies, mapping, and revocation recorded.

### Authentication and Authorization Controls

- [ ] Permitted CAs and profiles scoped by purpose.
- [ ] Chain, validity, KU, EKU, SAN, and constraints checked.
- [ ] Private keys protected and usage permissions restricted.
- [ ] Identifiers uniquely mapped to principals.
- [ ] Authentication separated from authorization.
- [ ] Forwarded headers or assertions have provenance and integrity protection.
- [ ] Backends have zero control-bypass paths.

### Operations and Recovery

- [ ] Issuance, renewal, revocation, and key rotation workflows exist.
- [ ] Owners assigned for CA, RA, responders, trust stores, and dependent services.
- [ ] Alerts exist for expiration, status errors, and issuance anomalies.
- [ ] Policy defined when CA, OCSP, or CRL is unavailable.
- [ ] Post-revocation sessions, tickets, and tokens addressed.
- [ ] CA compromise response and new trust distribution plans exist.
- [ ] Backups, restore tests, and drills exist.

### Evidence and Decisions

- [ ] Every security requirement has acceptance criteria and verification methods.
- [ ] Negative test cases identified.
- [ ] Residual risks have owners and deadlines.
- [ ] Exceptions have approvals and expiration dates.
- [ ] Review decision and release conditions recorded.

## 13. How to Run a Design Review Session

An effective review requires preparation artifacts and authorized participants.

### Participants

- Architect or design owner.
- PKI/CA owner.
- Security architect or threat modeling specialist.
- Service and operations owners.
- Identity, device, and authorization representatives.
- Integration or partner representatives when crossing organizational boundaries.

### Input Artifacts

- Architecture and data flow diagrams.
- Catalog of CAs, profiles, trust stores, and certificates.
- Security and operational requirements.
- Current threat model and risk register.
- Issuance, renewal, revocation, and response procedures.
- Prior test and drill results.

### Review Sequence

1. Confirm scope, objectives, and assumptions.
2. Walk the data flow from certificate issuance request to authorization decision.
3. Identify trust boundaries and decision-making components.
4. Review every critical threat scenario.
5. Inspect controls and corresponding evidence.
6. Review operability, dependency failures, and recovery.
7. Record residual risks, responsible owners, and deadlines.
8. Decide: approve, conditionally approve, or require design revisions.

### Outputs

Review minutes should record:

- Design version and reviewed scope.
- Participants and roles.
- Agreed decisions.
- Discovered risks and priorities.
- Required additional controls.
- Missing evidence.
- Owners and due dates.
- Conditions for re-review or release.

Never simply record "security reviewed" without conclusions and evidence.

## 14. Decision Criteria

Three outcomes can be used:

| Outcome | When Applicable | Next Conditions |
|---|---|---|
| Approved | Major risks have controls and verified evidence | Track committed operational conditions |
| Conditionally approved | Residual risks can be bounded with compensating controls | Record approver, deadline, and closure criteria |
| Revisions required | Uncontrolled privilege escalation, spoofing, or trust loss paths exist | Block release until remediated and re-tested |

Release-blocking issues typically include:

- CA or client private keys unprotected relative to risk level.
- Out-of-scope CAs able to authenticate clients.
- Backends trusting identity headers clients can self-send.
- Principals mapped ambiguously or self-created.
- No mechanism to stop trusting revoked certificates or compromised CAs.
- No operational owner or response procedure for critical components.

Risk acceptance decisions must rest with authorities aligned to business impact. The design team provides information and recommendations, never silently waiving risks due to schedule pressure.

## 15. Common Review Mistakes

- **Looking only at TLS diagrams:** ignoring RA, principal mapping, authorization, sessions, and operations.
- **Treating a valid certificate as sufficient:** failing to check whether the CA has authority for the specific purpose.
- **Checking only the happy path:** failing to test bad certificates, revocation, missing keys, out-of-scope CAs, and failing status services.
- **Ignoring secondary paths:** backends, standby endpoints, or admin environments may not enforce the same policy.
- **Relying on unverified assumptions:** e.g., believing keys are non-exportable or devices always stay updated.
- **Failing to evaluate administrative privileges:** RA, CA, and trust store accounts can have wider blast radius than a leaf certificate.
- **Ignoring revocation propagation time:** stale state can persist in caches, sessions, and tokens.
- **Failing to assign owners:** nobody owns renewals, CA updates, or alert handling.
- **Scoring without acting:** risk scores never replace decisions, mitigations, and deadlines.
- **Accepting indefinite exceptions:** temporary configs become permanent trust paths.
- **Skipping recovery testing:** designs may work normally yet collapse when a CA is compromised.

## 16. Self-Check Exercises

1. Pick a certificate-based client authentication system. List at least five assets and explain the impact if each is compromised.
2. Draw the flow from certificate issuance request to authorization decision. Mark every trust boundary and component authorized to alter data.
3. Use STRIDE to build at least six threat scenarios for an internal mTLS service.
4. A publicly trusted CA issues a `clientAuth` certificate for a partner organization. Should an internal service accept that certificate? State required trust domain, profile, and identity conditions.
5. A gateway verifies certificates then passes Subject via an HTTP header to the backend. Analyze spoofing scenarios and propose controls at both gateway and backend.
6. A certificate is revoked while session tickets and tokens remain valid. Formulate operational requirements bounding how long old permissions may persist.
7. An OCSP responder is unavailable for a period. Compare fail-open vs. fail-closed for an admin endpoint and a low-sensitivity endpoint; specify fallback mechanisms and exception limits.
8. Build a risk register with at least five risks, each containing scenario, impact, controls, residual risk, owner, and due date.
9. Design a negative test matrix for out-of-allowlist CA, wrong EKU, expired certificate, locked principal, ambiguous mapping, and direct backend access.
10. Issue a review decision for a design lacking CA revocation and recovery procedures. State preconditions required before release.

## Conclusion

Evaluating a certificate authentication design requires combining threat modeling with operational requirements. Threat modeling clarifies assets, subjects, trust boundaries, and attack scenarios; operational requirements ensure controls are sustained across issuance, renewal, revocation, monitoring, and recovery. Every critical risk must become a testable requirement with an owner and acceptance evidence. A design should only pass when trust provenance, identity, permissions, failure behavior, and recoverability are verified; residual risks must be bounded, approved, and explicitly tracked.
