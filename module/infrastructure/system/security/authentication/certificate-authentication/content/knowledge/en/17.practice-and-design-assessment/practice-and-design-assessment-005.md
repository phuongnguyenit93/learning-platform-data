# Simulating Renewal, Key Rotation, and Trust Anchor Migration

The certificate lifecycle does not consist solely of issuance and waiting for expiration. Organizations regularly need to renew certificates, rotate key pairs, transition CAs, or migrate trust anchors. These changes often occur simultaneously across multiple services, devices, and administrative domains. If a component switches too early or too late, legitimate connections may break; if old credentials remain trusted too long or an unverified trust anchor is accepted, the system may unintentionally widen its trust scope.

This lesson is a design exercise: learners simulate a renewal, a key rotation, and a trust anchor migration for a service using digital certificates. The goal is to build a controlled plan, specify before-and-after state for each step, anticipate failures, design tests, and establish acceptance criteria. The exercise is independent of programming language or deployment platform; roles, checklists, and decisions apply to PKI, servers, devices, workloads, and authentication systems in general.

## 1. Exercise Objectives

After this exercise, learners should be able to:

1. Distinguish key-preserving certificate renewal from renewal with key rotation (rekey).
2. Determine when emergency rekeying is required instead of ordinary renewal.
3. Build an inventory linking subject, principal, certificate, issuer, SPKI, and deployment points.
4. Plan a time-bounded overlap window to transition from old credentials to new credentials.
5. Migrate trust anchors in a sequence ensuring verifiers receive the new trust anchor before services present the new chain.
6. Distinguish planned migrations from emergency containment when a CA or key is compromised.
7. Design compatibility, revocation, rollback, and certificate path control tests.
8. Make go/no-go decisions based on evidence rather than a single successful test connection.

The expected deliverable is a change plan that operators, service owners, PKI teams, and application teams can jointly review.

## 2. Simulation Scenario

An organization operates a partner authentication service and internal APIs. The service uses X.509 certificates to authenticate servers and clients. The current PKI has an old Root CA, an Intermediate CA issuing server and client certificates, and multiple relying parties storing the old trust anchor.

The organization is preparing three changes:

- Several server certificates are nearing expiration and require renewal.
- A group of workloads requires key rotation under periodic policy; another credential requires rekeying because there is suspicion its private key is no longer properly protected.
- The old Root CA will be replaced with a new Root CA due to algorithm updates, governance changes, and trust scope updates.

Participating roles and components:

| Component / Role | Role in Simulation |
|---|---|
| Old Root CA | Trust anchor currently accepted by relying parties |
| New Root CA | Target trust anchor for future use |
| Intermediate CA | Issues leaf certificates per approved profiles |
| Authentication service | Presents server certificate and may require client certificates |
| Partner workloads | Clients connecting with certificates |
| Relying parties | Clients, servers, gateways, or devices validating chains |
| Service owner | Approves timing and operational impact |
| PKI team | Manages CAs, profiles, issuance, revocation, and trust bundles |
| Operations team | Deploys certificates, monitors, and recovers |

### Initial State

| Attribute | Simulated Value |
|---|---|
| Current trust anchor | Root CA R0 |
| Current Intermediate | ICA-0 |
| Server certificate | SVC-OLD, issuer ICA-0, expiring soon |
| Client certificate | CLIENT-OLD, issuer ICA-0, still valid |
| Key of SVC-OLD | KEY-SVC-0 |
| Key of CLIENT-OLD | KEY-CLIENT-0 |
| Relying party trust store | Contains R0 only |
| CRL/OCSP status | Operational |
| Availability requirement | Service must maintain connectivity during transition |

Names R0, ICA-0, SVC-OLD, and KEY-SVC-0 are simulated identifiers used to clarify the steps.

## 3. Step 1 — Pre-Change Inventory

Do not start by issuing new certificates. First, identify which components depend on the current certificates and trust anchors.

Minimum inventory fields to record:

| Field | Information to Collect |
|---|---|
| Principal / subject | Represented service, workload, device, or organization |
| Credential ID | Internal identifier of the certificate |
| Issuer | Issuing CA and intermediate chain |
| Serial number | Serial within issuer scope |
| Certificate fingerprint | Identifies the exact certificate artifact |
| SPKI fingerprint | Identifies the public key |
| SAN / identifier | DNS, IP, URI, or profile identifier |
| EKU / Key Usage | Permitted purposes |
| Not Before / Not After | Validity interval |
| CRL / OCSP source | Status checking endpoint |
| Trust anchor | Root or trust anchor used by relying parties |
| Deployment locations | Endpoints, nodes, gateways, devices, or credential stores |
| Owner | Responsible team |
| Criticality | Impact if connectivity is disrupted |

### Exercise 1A: Identify Dependencies

List every relying party verifying the service's certificate. Include direct clients, gateways, proxies, devices, background jobs, standby environments, and recovery systems.

For each relying party, record:

- Where is the trust store located and who manages it?
- Does it pin certificates or public keys?
- Does it use an application-specific trust anchor?
- Does it support multiple chains or multiple roots concurrently?
- Does it check revocation, and how does it behave when CRL/OCSP is unavailable?
- Does it cache intermediates or certificate status?
- Are there offline nodes or devices that update slowly?

Never assume updating a trust store on one gateway automatically updates every other application and device.

### Exercise 1B: Map the Chain

Draw the current chain:

~~~text
Relying party
    |
    v
Trust anchor: Root R0
    |
    v
Intermediate: ICA-0
    |
    v
Leaf: SVC-OLD / CLIENT-OLD
~~~

Clearly mark which component is the trust anchor and which is merely an intermediate aiding path building. Never promote an intermediate to a trust anchor just to work around a missing-chain error.

**Step 1 Output:** credential inventory, relying party list, and current chain diagram. If a deployment point or owner remains unidentified, do not proceed to broad rollout.

## 4. Step 2 — Distinguish Key-Preserving Renewal vs. Key Rotation

Renewal and rekey are two distinct decisions.

### Key-Preserving Renewal

The CA issues a new certificate with a new validity period while keeping the same public key. The certificate fingerprint changes because the new certificate has a different serial, validity, or contents; the SPKI fingerprint stays the same.

Advantages:
- Can reduce key replacement work across deployment points.
- Can support lifetime transitions without reconfiguring every key store.

Limitations:
- Eliminates zero risk if the old key was weak or compromised.
- Keeps the same key in service longer.
- Having the same key appear in multiple certificates increases blast radius if compromised.

### Renewal with Rekey

The subject generates a new key pair and submits a request for a new certificate. Both the certificate fingerprint and SPKI fingerprint change.

Advantages:
- Establishes a fresh cryptographic boundary.
- Allows changing algorithms or key protection level.
- Reduces dependency on the old key.

Limitations:
- Requires updating key storage and usage points.
- May require updating HSMs, devices, workloads, pinning, or configurations.
- Requires managing an overlap window and retiring/revoking old credentials.

| Attribute | Key-Preserving Renewal | Renewal with Rekey |
|---|---|---|
| Certificate fingerprint | Changes | Changes |
| SPKI fingerprint | Unchanged | Changes |
| Private key | Continues using old key | Generates new private key |
| Primary goal | Extend validity period | Renew and replace key foundation |
| Appropriate when | Key is still deemed secure and policy permits | Periodic rotation due or algorithm/protection upgrade needed |
| If key is suspected compromised | Unsuitable | Must rekey and handle all related credentials |

### Exercise 2: Choose the Approach

Evaluate three scenarios:

1. SVC-OLD has a few days of validity remaining; KEY-SVC-0 is well protected, shows no signs of compromise, and policy permits key reuse.
2. CLIENT-OLD is due for scheduled key rotation; the workload can generate a new key and update within a maintenance window.
3. A private key is suspected of having been copied outside its protected boundary.

For each scenario, record the choice of renewal or rekey, rationale, risks, and other certificates that might share the same SPKI.

**Critical rule:** if a key is suspected of compromise, never issue a new certificate with the same public key and consider the issue resolved. Generate a new key pair and review every certificate containing the old public key.

## 5. Step 3 — Plan Issuance of New Certificates

Before requesting issuance, verify profile and identity.

Checklist for a new leaf certificate:

- Are subject and principal accurate?
- Does SAN match the exact identifier relying parties verify?
- Do EKU and Key Usage match the role?
- Are Issuer and Certificate Policies accepted by relying parties?
- Do key algorithm and size meet policy?
- Where is the private key generated and protected?
- Is an HSM or key protection device required?
- Does lifetime fit renewal and monitoring capabilities?
- Are CRL Distribution Points or OCSP responders available?
- Have Credential ID and SPKI fingerprint been recorded in inventory?

### Issuing New Certificates in the Scenario

Assume the organization decides:
- SVC-NEW is issued for the service using new KEY-SVC-1.
- CLIENT-NEW is issued for partner workloads using new KEY-CLIENT-1.
- Both are issued by ICA-0 in the first phase to decouple leaf changes from trust anchor changes.

Interim chain:

~~~text
Relying party (trusts R0)
    |
    v
Root R0
    |
    v
ICA-0
    |
    +--> SVC-NEW / KEY-SVC-1
    |
    +--> CLIENT-NEW / KEY-CLIENT-1
~~~

Keeping ICA-0 unchanged in the first phase reduces simultaneous variables. Changing leaf, intermediate, and root in a single step makes compatibility failures hard to diagnose.

### Exercise 3: Create an Issuance Plan

Draft an issuance ticket for SVC-NEW and CLIENT-NEW. Do not record private keys or secrets in the document. Record public fingerprints, issuer, SAN, EKU, validity, owner, and deployment points.

## 6. Step 4 — Design the Overlap Window

In a planned transition, old and new credentials can both be valid for a bounded period. Overlap lets relying parties transition at different paces.

An illustrative timeline:

~~~text
Phase A           Phase B              Phase C               Phase D
Preparation       Install new cred     Shift traffic         End overlap
    |                    |                   |                      |
    v                    v                   v                      v
Inventory         Canary node test     Monitor errors        Decommission old cred
Issue certs       Refresh caches       Roll out by cohort    Revoke/remove
Verify chains     Verify new path      Reconcile inventory   Close change
~~~

Overlap must define:
- Start and end timestamps.
- Owner and approver.
- Which credentials are accepted during the window.
- Which relying parties have updated.
- How usage of old credentials is still detected.
- Rollout halt criteria.
- Rollback criteria.
- Plan to revoke and remove old credentials.

Never leave an overlap window open indefinitely. If it is unclear which nodes still use old certificates, investigate and identify owners before extending exceptions.

### Exercise 4: Set Phase Transition Gates

Write entry criteria to move from "install new credential" to "shift traffic". For example:
- All canary nodes validate the new chain successfully.
- SAN and EKU are accurate.
- CRL/OCSP works.
- Handshake errors do not exceed approved thresholds.
- Ability to revert to old credential within overlap window exists.
- Monitoring and auditing identify which credential is in use.

Never use a single test connection as proof for the entire environment.

## 7. Step 5 — Controlled Key Rotation

Rekeying requires generating a new key and transitioning usage points to that key.

Reference workflow:

1. Confirm principal, old credential, and rekey reason.
2. Generate new key pair inside an appropriate protection boundary.
3. Never export or transmit private keys outside approved procedures.
4. Create CSR or issuance request per profile.
5. Verify identity and certificate request authority.
6. Receive new certificate and inspect contents.
7. Register new credential in inventory.
8. Deploy to a canary group of nodes.
9. Test handshake, identity, and purpose.
10. Expand deployment cohort by cohort.
11. Monitor usage of the new key.
12. Stop accepting old credential once criteria are met.
13. Revoke old credential if required by policy or incident.
14. Remove old key from deployment points per secure retention/deletion rules.
15. Confirm zero remaining dependencies on old key.

### Design Questions

- Do any other certificates share the old key's SPKI?
- Are there offline devices or standby nodes not yet updated?
- Does the new key have equivalent or stronger protection?
- Do pinning configurations or allowed key lists need updating?
- While a node is un-updated, can it safely continue using the old credential?
- If the old key is compromised, can all related sessions and credentials be blocked immediately?

### Distinguishing Periodic Rotation vs. Emergency Rekey

| Factor | Periodic Rotation | Emergency Rekey Due to Suspected Compromise |
|---|---|---|
| Goal | Limit key usage duration | Eliminate untrusted key |
| Overlap | Short planned overlap may be allowed | Must be minimized; never keep compromised key for convenience |
| Old credential | Retired on schedule | Rapidly blocked and revoked |
| Active sessions | May continue per policy | Must close related sessions where risk exists |
| Communication | Follow change calendar | Follow incident response process |
| Evidence | Rollout tests | Blast radius, containment, and block confirmation |

When a key is compromised, availability is not a reason to keep accepting a dangerous credential without risk assessment and exception approval.

## 8. Step 6 — Trust Anchor Migration

Changing a trust anchor alters the relying party's trust scope. It differs from replacing a leaf certificate or intermediate.

In the scenario:
- Root R0 is currently trusted by relying parties.
- Root R1 is the new trust anchor.
- New intermediate ICA-1 will be signed by R1.
- New leaves will be issued under ICA-1.

Target chain:

~~~text
Relying party (trusts R1)
    |
    v
Root R1
    |
    v
ICA-1
    |
    v
New Leaf
~~~

### Planned Migration Sequence

A common approach is a bounded dual-trust phase:

**Phase 1 — Verify Root R1**

- Obtain the R1 trust anchor certificate or data via an approved channel.
- Independently verify the fingerprint.
- Inspect Subject, public key, algorithm, Basic Constraints, and Key Usage.
- Confirm it is the intended root, not an intermediate by mistake.
- Obtain approval from PKI and security owners.

A root's self-signature does not by itself prove trustworthy provenance. Fingerprint and distribution source must be independently verified.

**Phase 2 — Distribute R1 Before Using New Chain**

- Add R1 to relying party trust stores via controlled rollout.
- During overlap, relying parties may trust both R0 and R1 if policy allows.
- Confirm each client group, gateway, device, and node received the new trust bundle.
- Track distribution failures and offline nodes.

**Phase 3 — Issue and Test New Chain**

- Issue ICA-1 under R1.
- Issue new leaves under ICA-1.
- Verify chain, Name Constraints, policies, EKU, SAN, validity, and revocation.
- Test path building on representative relying parties.
- If cross-signing or alternate chains exist, confirm implementations actually select the intended path.

**Phase 4 — Transition Services**

- Install new leaves on a canary group.
- Verify clients trust R1.
- Transition cohorts of nodes or endpoints.
- Monitor handshakes, path validation errors, revocation status, and traffic.
- Expand only when agreed criteria are met.

**Phase 5 — Remove R0**

- Confirm no valid leaves or intermediates still depend on R0.
- Confirm relying parties have updated.
- Check standby systems, offline devices, and recovery procedures.
- Remove R0 on the approved schedule.
- Verify certificates are trusted only via R1.
- Close the change and archive evidence.

### Why Must the New Trust Anchor Be Installed First?

If servers start presenting chains under R1 before clients trust R1, clients will reject the chain even though the leaf certificate and signatures are valid. The "distribute trust first, switch chains second" sequence prevents this outage.

Dual trust temporarily widens the set of accepted CAs. Therefore, bound its duration, application scope, and R0 removal criteria. Never retain both roots permanently just because one device was never inventoried.

## 9. Cross-Signing and Alternate Chains During Transition

Cross-signing can aid compatibility when a new CA must link to an old trust anchor during transition. However, it creates additional certificate paths and can cause different implementations to construct different chains.

Verify:
- Issuer and subject of each involved CA certificate.
- Public keys and SPKIs of involved CAs.
- Basic Constraints, path length, and Name Constraints.
- Authority Key Identifier and Subject Key Identifier.
- Certificate Policies and algorithms.
- Which chain relying parties select when multiple paths exist.
- Whether intermediate caches might hold old copies.
- When the cross-certificate expires or is removed.

Never assume every client selects the same alternate chain. Test across actual relying party implementations and record the constructed chains.

Cross-signing does not make a compromised CA trustworthy. If the old root or CA key is compromised, retaining a cross-signed path back to that root preserves the risk. In that case, execute emergency containment and trust replacement rather than normal overlap procedures.

## 10. Rollback Controls and Stop Conditions

Rollback must be designed before rollout. However, not every change can be safely reverted to the previous state.

### Rollback May Be Appropriate When

- The new certificate has a configuration error, while the old key is still considered secure.
- A relying party cohort is not yet compatible with the new chain.
- Deployment errors prevent a service from starting.
- Reverting to the old credential stays within an approved overlap window.

### Never Blindly Roll Back When

- The old key is suspected or confirmed compromised.
- The old CA is compromised.
- The old trust anchor was removed for security reasons.
- The old credential was issued with the wrong identity or purpose.
- Policy already mandated an emergency block.

In these cases, rolling back restores the exact attack path the organization is trying to eliminate.

### Decision Matrix

| Failure | Can Roll Back? | Conditions |
|---|---|---|
| New leaf has wrong SAN | Possible | Old key and credential remain secure and unexpired |
| New intermediate missing extension | Possible | Old chain remains permitted and trusted |
| Some clients lack R1 | Can pause rollout | Only within approved dual-trust window |
| Root R0 compromised | Never revert to trusting R0 | Switch to containment and new trust |
| Old leaf key exposed | Never resume using old key | Rekey, revoke, and block sessions |
| New chain CRL/OCSP not ready | Pause traffic shift | Never disable revocation checks to finish rollout |
| One node un-updated | Can keep node out of traffic | Never open weaker auth path for that node |

## 11. Step 7 — Testing Before, During, and After Transition

Testing must prove both success paths and rejection paths. Test each layer individually: leaf, key pair, intermediate, trust anchor, revocation, and application identity.

### Leaf Certificate Tests

- SAN matches reference identity.
- EKU and Key Usage match purpose.
- Validity period is valid.
- Signature and chain are valid.
- CRL/OCSP can be checked.
- Matching private key works and is protected.
- New credential maps to the right principal.

### Key Rotation Tests

- New SPKI differs from old SPKI when rekeying is required.
- No endpoints use the old key after closing overlap.
- Credentials sharing the old SPKI are inventoried and handled.
- Private keys do not appear in logs or unauthorized copies.
- Revoking one credential does not misclassify status of others.

### Trust Anchor Tests

- R1 is verified via independent fingerprint.
- Relying parties received R1 before the new chain is presented.
- New chain builds properly under R1.
- Old chain still works during overlap if policy permits.
- After R0 removal, chains relying solely on R0 are rejected.
- No intermediate was accidentally promoted to a trust anchor.
- Cross-signing and alternate chains tested on real implementations.

## 12. Comprehensive Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Key-preserving renewal | New certificate fingerprint, unchanged SPKI; principal preserved if policy allows |
| T02 | Renewal with rekey | Certificate fingerprint and SPKI both change; new credential registered |
| T03 | New certificate wrong SAN | Relying party rejects identity |
| T04 | New certificate wrong EKU | Rejected for unsuitable purpose |
| T05 | New certificate expired or not yet valid | Rejected |
| T06 | New key mismatches deployed private key | Proof of possession or handshake fails |
| T07 | Old key suspected exposed | Block affected credential, rekey, and handle certs with same SPKI |
| T08 | Two credentials for same principal in overlap | Accepted per policy, distinct credential IDs retained |
| T09 | Old credential after overlap ends | Rejected and logged |
| T10 | R1 absent from trust store | New chain rejected |
| T11 | R1 pre-installed, valid new chain | Relying party verifies successfully |
| T12 | Root fingerprint mismatch | Do not install trust anchor |
| T13 | New chain wrong intermediate | Path validation fails |
| T14 | Name Constraints violated | Chain rejected |
| T15 | CRL/OCSP unavailable | Freshness policy applied; never default to good |
| T16 | Root R0 removed after migration | Chains relying solely on R0 rejected |
| T17 | Offline node lacks R1 | Keep node out of traffic using new chain |
| T18 | Alternate chain presented | Relying party builds exact path per policy |
| T19 | Stale intermediate in cache | Check path building and version; do not use wrong chain |
| T20 | Rollback due to deployment error | Revert to old credential only if uncompromised and permitted by policy |
| T21 | Rollback after key incident | Never accept old key; continue containment |
| T22 | Missed relying party | Detected via inventory, telemetry, or testing before removing old root |
| T23 | Server farm has unsynchronized node | Non-compliant node receives no traffic |
| T24 | Recovery appliance has old trust store | Detected and updated before returning to service |

Each test case needs an executor, environment, evidence, actual result, expected result, and failure-handling decision.

## 13. Comprehensive Scenario Exercise

Use the following facts to draft a migration plan:

- Relying parties currently trust only Root R0.
- The service has SVC-OLD expiring soon, using KEY-SVC-0.
- Partner workloads have CLIENT-OLD due for scheduled key rotation.
- Another credential uses KEY-CLIENT-0 and shows signs of exposure.
- Root R1 has been generated but not yet distributed.
- Some management devices sync trust bundles only in batches.
- The service must remain available during transition.
- Policy requires revocation status checking.

### Task A — Classify Events

For each credential, determine:
- Key-preserving renewal or rekey?
- Is overlap allowed?
- Must it be revoked immediately?
- Do any other credentials share the same SPKI?
- Should the principal remain active or be disabled?

### Task B — Design Deployment Order

Order the activities:
- Inventory relying parties.
- Verify R1 fingerprint.
- Distribute R1.
- Issue ICA-1 and new leaves.
- Test chains.
- Shift traffic.
- Retire old credentials.
- Remove R0.
- Revoke credential with exposed key.

Explain why that order reduces risk. Specifically handle the exposed credential separately: it must never remain in ordinary overlap just for rollout convenience.

### Task C — Define Go/No-Go Criteria

Write at least five mandatory gates before shifting traffic, e.g.:
- Trust anchor fingerprint independently verified.
- Target relying parties have received new trust bundle.
- New chain and revocation verified.
- New credentials deployed and tested.
- Zero identity or EKU errors.
- Handling plan ready for offline nodes.
- Monitoring distinguishes old and new credentials.

### Task D — Design Rollback

Provide two plans:
1. Rollback due to technical error when old credentials remain safe.
2. Containment when the old key or CA is compromised.

State clearly when reverting to old trust is forbidden and how to maintain service without expanding trust uncontrollably.

### Task E — Write Communication and Responsibility Plan

Identify who notifies relying parties, who verifies trust bundles, who approves traffic shifts, who monitors errors, and who confirms removal of old credentials. For partners, define notification channels and update completion deadlines.

## 14. Change Plan Template

Use the following template for an actual transition:

| Item | Value to Fill In |
|---|---|
| Change ID | Change ticket identifier |
| Objective | Renewal, rekey, CA rollover, or trust anchor migration |
| Service scope | Endpoints, workloads, devices, and environments |
| Principal | Represented subject |
| Old credential | ID, issuer, serial, fingerprint |
| Old SPKI | Public key fingerprint |
| New credential | ID, issuer, serial, fingerprint |
| New SPKI | Public key fingerprint |
| Old/new trust anchors | Fingerprints and verification sources |
| Relying parties | List and owners |
| Overlap | Start, end, and conditions |
| Revocation | Mechanism, freshness, and owner |
| Testing | Test list, executors, and evidence |
| Go/no-go | Approvers and criteria |
| Rollback/containment | Scope, conditions, and boundaries |
| Monitoring | Metrics, alerts, and observation window |
| Closure | Evidence of old credential/root removal |

Never record private keys, passphrases, or secret data in the change record. Store only identifiers and public fingerprints needed for auditing.

## 15. Design Evaluation Criteria

A solid plan satisfies these criteria:

| Criterion | Passed When |
|---|---|
| Inventory | All critical credentials, keys, issuers, relying parties, and deployment points identified |
| Change classification | Key-preserving renewal is not confused with rekey |
| Key protection | New keys generated and stored per requirements; suspected compromised keys removed from use |
| Trust anchor | Fingerprint independently verified and distributed before new chain use |
| Chain validation | Path, SAN, EKU, Name Constraints, policies, and validity checked |
| Overlap | Bounded duration, owner, and termination criteria defined |
| Revocation | Status and freshness checked; never bypassed on error |
| Rollback | Never reverts to compromised credential or CA |
| Compatibility | Real relying parties tested |
| Observability | Telemetry identifies which credential and chain are in use |
| Acceptance | Evidence proves old credentials removed and migration completed |

### Self-Assessment

Answer for yourself:

1. If the certificate fingerprint changes while SPKI stays the same, what do you conclude?
2. If SPKI changes, which components must be updated?
3. Why must R1 be distributed before servers present the new chain?
4. When does dual trust become a risk?
5. Why does cross-signing not guarantee every client builds the same chain?
6. When an old key is exposed, why is ordinary rollback forbidden?
7. How do you know if an offline device still trusts R0?
8. When must an old credential be revoked versus merely decommissioned from deployment?
9. How do you prove every relying party has transitioned to R1?
10. What evidence suffices to close a change record?

## 16. Common Rollover Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Renewing while keeping a suspected compromised key | New credential still relies on untrusted key | Rekey and handle all certificates sharing the SPKI |
| Replacing leaf before relying parties trust new root | Handshake fails due to untrusted chain | Distribute and verify trust anchors first |
| Removing old root too early | Un-updated devices or clients suffer outage | Use inventory, telemetry, and clear removal gates |
| Keeping dual trust indefinitely | Trusted CA scope remains wider than needed | Set deadlines and confirm old root removal |
| Testing only one client | Misses different implementations or trust stores | Test diverse relying party types |
| Failing to check intermediate caches | Clients may build old or wrong chains | Manage caches and inspect actual paths |
| Treating cross-signing as universal compatibility | Some clients choose unexpected chains | Test path building on real implementations |
| Revoking by serial while missing certs sharing the key | Exposed key remains usable via another certificate | Inventory by SPKI |
| Rolling back after CA compromise | Restores untrusted anchor | Containment, replace trust anchor, and reissue |
| Not logging active credentials | Cannot tell which nodes still depend on old cert | Telemetry by credential ID/fingerprint |
| Disabling CRL/OCSP during rollout | Accepts revoked credentials | Keep status checks intact per policy |
| No owner for offline devices | Old trust lingers uncontrolled | Assign owners and update/retirement conditions |

## 17. Final Acceptance Checklist

Close the change only after confirming:

1. Every credential in scope has an owner and status.
2. Renewals and rekeys are properly classified.
3. New keys are generated, protected, and deployed successfully.
4. All credentials using the old key are identified.
5. New certificates have accurate SAN, EKU, Key Usage, validity, and issuer.
6. New trust anchor was verified via an independent channel.
7. Required relying parties received the new trust anchor.
8. New chain tested on real implementations.
9. CRL/OCSP and freshness operate properly.
10. Overlap is time-bounded and monitored.
11. No legitimate traffic depends on old credentials outside approved exceptions.
12. Old credentials revoked, expired, or decommissioned on schedule.
13. Old root removed only after confirming zero dependencies, unless emergency removal is required.
14. Zero rollback paths exist to compromised keys or CAs.
15. Logs and change records store sufficient evidence with no secrets.
16. Service owners, PKI, and operations confirmed completion.

## Conclusion

Certificate renewal, key rotation, and trust anchor migration are three related changes with distinct scopes. Renewal may preserve a key; rekey creates a new key; trust anchor migration alters relying parties' trust sets. You must inventory dependencies, verify profiles and fingerprints, design bounded overlap, distribute new trust before switching chains, and remove old trust only when evidence proves migration is complete.

When a key or CA is compromised, the process must shift from planned rollover to containment and emergency credential/trust replacement. Rollback is permitted only when the previous state remains secure. A sound plan concludes with evidence that all relying parties transitioned properly, old credentials are no longer accepted outside controlled exceptions, and revocation status checks remained active throughout.
