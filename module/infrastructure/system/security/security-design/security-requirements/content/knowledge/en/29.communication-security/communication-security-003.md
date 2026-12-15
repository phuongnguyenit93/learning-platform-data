# Certificate rotation

## 1. What is certificate rotation?

**Certificate rotation** is the process of introducing a new certificate into use and retiring an old certificate under a controlled policy. Its goal is to maintain identity authentication, protect communication channels, and prevent outages when certificates expire, configurations change, or security incidents occur.

In the **Communication security** chapter of the security-requirements module, requirements must not stop at "automatically renew certificates". You must specify which certificate protects which flow, who verifies it, when replacement must happen, what evidence proves the new version is actually in use, and how the system behaves if rotation cannot complete on time.

For example, a system issues a new certificate and writes the file to the configured location, yet the running process keeps the old certificate in memory. The management dashboard reports renewal success while new TLS handshakes continue receiving the soon-to-expire certificate. This is the gap between generating an artifact and controlling the actual communication channel.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish certificate replacement, key replacement, CA replacement, and trust-store updates.
2. Specify certificate inventory, owners, trust flows, and replacement deadlines.
3. Write requirements for rollout, coexistence windows, and retirement conditions for old versions.
4. Identify the impacts of mTLS, long-lived connections, and session resumption.
5. Define acceptance criteria for normal operation, failures, and key-compromise incidents.

## 2. Distinguishing changes in the certificate lifecycle

| Change | What actually changes | What must NOT be assumed implicitly |
|---|---|---|
| Certificate renewal or re-issuance | A new certificate with corresponding identity and validity | That the private key changed or the process loaded the new artifact |
| Key rotation | A new key pair and a certificate binding the new public key | That all copies of the old key have been invalidated |
| Leaf certificate rotation | Replaces the endpoint or workload certificate | That all trust anchors must be changed |
| Intermediate CA rotation | Replaces an intermediate CA or chain-building path | That every client automatically fetches and interprets the new chain identically |
| Root or trust-anchor migration | Changes the set of trusted sources | That changing only the server certificate is sufficient |
| Trust or pinning configuration change | Changes accepted identities, issuers, or keys | That unmanaged external clients have already updated |
| Certificate revocation | Publishes or enforces non-acceptance of a certificate per chosen mechanism | That all peers, caches, and open sessions stopped trusting it immediately |

A certificate contains a public key and signed metadata; the private key must be protected separately. A new certificate may be issued for the same key or for a new key depending on the process. If the objective is to limit key usage duration or remediate key exposure, the specification must explicitly require a new key and specify how the old key is retired.

Do not bundle every change into a single operation. A CA migration may require deploying trust first, whereas replacing a leaf under the same CA may not require touching trust stores. Unnecessary trust changes also enlarge rollout scope and complexity.

## 3. Starting from assets and trust diagrams

### 3.1. Risks that must be turned into requirements

| Scenario | Impact | Requirement to clarify |
|---|---|---|
| Certificate expires while serving traffic | New handshakes fail, service outage | Trigger deadlines, alerts, and handling budget |
| Some instances keep the old version loaded | Intermittent failures by route or region | Per-binding verification and detection of incomplete rollouts |
| New certificate has wrong identity or usage | Rejected or authenticates wrong entity | Profile, service name, key usage, and pre-rollout checks |
| Peer does not yet trust the new CA | mTLS or TLS fails even though certificate is unexpired | Trust-update ordering and compatibility matrix |
| Disabling verification to bypass errors | Accepts wrong peer or unassured connection | Failure behavior does not lower protection |
| Old key exposed while only a new cert is issued | Old identity can continue to be used | Real revocation or blocking, handling key copies and sessions |
| Existing connections or tickets retain old auth state | Target to stop accepting old identity is unmet | Connection deadlines, resumption, and peer verification |

### 3.2. Enumerate every hop

A path may consist of:

```text
Client → TLS-terminating gateway → TLS or mTLS connection to backend
Batch client ────────────────────→ backend over mTLS
```

Gateway and backend have separate channels. Seeing the new gateway certificate from the client does not prove the backend certificate or the client certificate used for mTLS has rotated.

For each hop, record who presents a certificate, who verifies it, expected identity, allowed issuer or trust anchor, TLS termination point, and owner. If encryption or authentication does not span a segment, that must be an explicit, documented architectural decision.

### 3.3. Separate server and client roles

In standard TLS, the client verifies the server certificate under an identity contract. With mTLS, the server also verifies the client certificate and maps that identity to application permissions.

The same process can act in both roles across different connections. Manage each binding individually: which certificate or key reference is used on which endpoint, port, SNI, listener, or outbound call. Never infer one binding is updated just because another binding on the same process uses the new version.

## 4. Inventory and certificate contracts

### 4.1. Actionable inventory

The inventory must capture enough data to know what must rotate and who is responsible:

| Group | Information to specify |
|---|---|
| Scope | Environment, service, region, instance or workload group, binding |
| Identity | Issued service name or identity, approval source, and expected peer |
| Artifact | Certificate fingerprint or identifier, issuer, serial, deployed chain |
| Validity | `notBefore`, `notAfter`, time source, and permitted skew bounds |
| Key | Key reference or secret version, where generated, and where authorized for use |
| Trust | Trust stores, pinning, relevant client and server sets |
| Operations | Owner, pipeline, reload method, verification, alerting, and recovery |
| Retirement | When to stop presenting the old version, stop accepting if required, invalidate keys, and retain evidence |

The inventory must not store private keys, issuance tokens, or secret contents for lookup convenience. References to key-management locations must suffice for operations while properly access-controlled.

The target set must include running instances, older versions still active during rolling deployments, and templates used by autoscaling or restarts. If base images or startup configs still point to the old version, a new instance can reintroduce a state thought to be resolved.

### 4.2. Profile and pre-deployment validation

New certificates must be verified for relevant properties:

- Configured private key matches the public key in the certificate.
- Identity, SAN, and key usage match role, environment, and service.
- Time validity is appropriate at cutover time.
- Chain and certificate constraints align with the trust policy of real peers.
- Algorithm suite and parameters match the organization-approved cryptographic profile.
- Identity scope is not broadened beyond need just to make rollout easier.

Cryptographic profiles need a governance source and version. Do not copy a static algorithm list into every requirement and ignore environmental or policy changes. This lesson focuses on lifecycle and execution evidence rather than picking a single profile for all systems.

Intermediate chains must be deployed per the contract of supported peers. Do not assume clients will fetch missing chain elements from the network. Chain-building and verification must be tested with actual clients.

### 4.3. Time is a system condition

Monitor clocks at the issuer, deployment targets, and verifiers. A new certificate may not yet be considered valid by a peer if clocks are inconsistent.

Do not fix time errors by disabling validity checks. Define skew bounds, detection, and behavior when reliable time cannot be assured for the requirement.

## 5. Computing deadlines from a handling budget

### 5.1. Rotate ahead of expiration using a grounded budget

Let `E_old` be the expiration time of the old certificate and `now` be the time per the specified source. Remaining time is:

```text
remaining = E_old - now
```

The trigger threshold must cover the entire pipeline, not merely CA signing time:

```text
required_headroom = B_issue + B_precheck + B_deploy
                    + B_observe + B_recovery + B_buffer
```

Hypothetical example:

| Stage | Budget |
|---|---|
| Certificate and key issuance per workflow | 12 hours |
| Pre-rollout checks | 6 hours |
| Deployment across all targets | 12 hours |
| Observation and confirmation | 24 hours |
| Handling failed rollout or safe recovery | 6 hours |
| Buffer | 12 hours |
| Total | 72 hours |

An illustrative policy may use a 30-day leaf and trigger at 10 days remaining. These are example values, not mandatory standards. Real choices must reflect certificate lifetime, CA capacity, operations teams, and dependent peers.

If unmanaged external peers must update trust or pinning across a longer release cycle, include that budget in the plan. A 72-hour budget cannot guarantee a dependency process known to take longer.

### 5.2. Alert before recovery runway runs out

Alerting must evaluate certificates **actually being presented or accepted in managed scope**, not only newly created certificates. For example, milestones at 7 days, 3 days, and 1 day may have different recipients and escalation levels.

Define start and end points of measurements: issuance success, deployment completion, and handshake confirmation are distinct milestones. A pipeline must not exit successfully simply because it received an artifact from the CA.

When remaining time drops below the safe handling budget, raise an insufficient-headroom state and escalation workflow. Do not wait for handshakes to fail before treating it as an owner-actionable incident.

## 6. Gate-based rotation workflow

### 6.1. State model

A reference flow:

```text
PLANNED → ISSUED → VALIDATED → STAGED → CANARY
                                        ↓
                     RETIRED ← VERIFIED ← ROLLOUT
```

Failures at each step must have dedicated states and actions. `VERIFIED` means the deployment scope met required evidence; `RETIRED` means the old version has been disposed of per chosen retirement criteria, not merely deleted from one config directory.

| Step | Precondition before advancing |
|---|---|
| PLANNED | Owner, targets, dependent peers, budget, and recovery method known |
| ISSUED | Valid artifact and key reference obtained from authorized source |
| VALIDATED | Passes profile, identity, time, key match, and chain verification |
| STAGED | Candidate stored with versioning and access control without automatically replacing all runtimes |
| CANARY | Subset of scope uses new version and passes connectivity, identity, and authorization checks |
| ROLLOUT | Controlled expansion, handling failed targets, and keeping startup configs consistent |
| VERIFIED | Required targets confirmed via runtime and connection checks per contract |
| RETIRED | Old version no longer used outside permitted scope; keys, trust, and sessions handled per policy |

### 6.2. Putting the candidate into consistent use

Key reference, leaf, intermediate chain, and related config must form a consistent configuration generation. Never let a runtime read a new key with an old certificate while individual files are written separately.

Specify the reload mechanism: secret watching, admin API call, config reload, or controlled restart. File modification does not by itself prove the process reloaded successfully.

If reload fails, the runtime must not switch to a certificate with a different identity, skip peer verification, or use an unprotected channel. Retaining the old generation is permitted only if it remains valid, has not been marked unsafe, and stays within the approved fallback window.

### 6.3. Canary must traverse real paths

Canary checks must test connections from representative peer groups using the exact hostname or identity, SNI where applicable, both client and server roles, and relevant proxy or gateway paths.

Probes must prove a full fresh handshake observes the expected certificate. A successful request over an existing connection or resumed session may not read the new certificate as the test assumes.

Do not test only the default path. Secondary bindings, admin ports, other SNIs, other regions, or an un-reloaded pool may still present the old version.

### 6.4. Confirm every target

Compare the expected target set against the set of targets with evidence. A metric can be:

```text
rotation_coverage = required bindings with valid new evidence
                    / total required bindings in verified inventory
```

Evidence must have a maximum age and tie to the specific certificate generation, configuration, endpoint, or instance. Loss of inventory data must not shrink the denominator to report 100%.

Random probing through a load balancer does not prove every backend rotated. Use per-binding observation or an equivalent verification method capable of accounting for coverage. New instances launched during rollout must also receive the right configuration generation.

## 7. Replacing CAs and updating trust

### 7.1. Determine who must trust what

During a CA change, construct a matrix of peers and accepted certificate generations. Cover both server-certificate verification and client-certificate verification in mTLS.

A typical sequence when the old CA is still safe:

1. Grant trust in the new CA or chain to the exact required peers.
2. Verify peers still work with the old version and can verify the new candidate.
3. Move endpoints or workloads to the new certificate via canary and rollout.
4. Confirm no required consumers still depend on the old trust path.
5. Narrow or remove the old trust path per published criteria.

This order is conditional: never use it to keep an unsafe CA merely for operational convenience. For CA compromise, an emergency plan and a trustworthy new trust-distribution source are required.

### 7.2. Dual-trust overlap window

Overlap windows support compatibility, yet also represent a period when multiple credentials or issuers may be accepted. Define start time, end deadline, identity scope, and owner.

Trusting a CA must not waive identity, environment, key-usage, or service-permission checks. The specification must ensure a new issuer cannot inadvertently broaden permissions for every certificate it can sign.

Do not remove the old CA merely because primary servers rotated. Batch clients, infrequently run workloads, standby systems, or scheduled jobs may still use certificates under the old trust path.

### 7.3. Unmanaged clients and pinning

If a client pins certificates or keys, a new candidate may be rejected even if the chain matches general trust stores. Identify whether the pin binds a leaf, key, or trust anchor and document the actual update process.

Obtain evidence that clients in mandatory scope have updated before cutting the old path. Clients unable to update in time must be managed as a plan dependency rather than resolved by telling them to disable verification.

Standby systems and recovery images also need the new trust. A failover can revert the entire service to the old trust store if only active nodes were updated.

## 8. mTLS and service identity permissions

### 8.1. A valid certificate is not enough for authorization

mTLS authenticates a credential under peer policy; the application still maps identity to permissions. Rotation must not alter identity or permission scope outside approved changes.

For instance, a new client for the reporting service must remain restricted to its authorized APIs. Do not open access to all services merely because the new certificate was signed by an issuer in the trust store.

Requirements must define which attribute serves as identity, how the issuer is bound to that attribute, and profiles for client or server roles. Never infer authorization from display names or arbitrary unverified fields.

### 8.2. Replacing a leaf under the same CA

When the CA and identity contract stay unchanged, peers can verify the new leaf without changing trust anchors. However, allowlists by fingerprint, serial, or pin still require handling.

Distinguish three milestones:

- **Stop presenting the old version:** managed runtimes no longer use it for new handshakes.
- **Stop allowing use of the old key:** points authorized to sign with or load the key are disabled per policy.
- **Stop accepting the old credential:** peers actively reject the old version when required.

These three milestones do not happen automatically together. Deleting a secret from a pipeline does not make another peer stop trusting an unexpired leaf, nor does it erase an already-loaded key from a running process.

### 8.3. Revocation must be enforced at the peer

If using CRL, OCSP, or a credential-blocking policy, specify where checks happen, maximum status staleness, behavior when status is unavailable, and how to test it.

Do not assume all TLS clients or servers enforce revocation checks identically. Publishing revocation at a source that peers do not consult provides no evidence that peers have stopped accepting the credential.

When blocking a specific credential, the block identifier must be unambiguous—such as fingerprint or authoritative issuer identifier plus serial. Subject name or issuer display name alone may fail to distinguish affected credentials.

## 9. Long-lived connections and session resumption

### 9.1. Existing open connections are not new handshakes

An established connection can continue using prior authentication state after the runtime swaps certificates. Routine rotation needs a policy governing connection lifetime, draining, or re-establishment by a deadline.

If a reference profile for a hop specifies a maximum connection age of 2 hours from connection start, test enforcement alongside the application protocol. Do not change a single setting and assume all long-lived streams recover properly.

Assess impact on in-flight requests, transactions, streams, retries, and idempotency. Closing a connection does not mean an in-flight business side effect did not already occur.

### 9.2. Resumption can preserve old state

Connections using session caches or session tickets may follow a different verification path than full handshakes. Inspect actual stack behavior, especially during trust changes, revocation, or mTLS identity changes.

Requirements must specify lifetime, scope, and the ability to invalidate resumption state when needed. Replacing a leaf certificate is not evidence that old tickets or sessions are invalidated.

Managing session-ticket encryption keys is a related but separate lifecycle from leaf private keys. If an incident objective requires terminating all old authentication state, the plan must cover resumption mechanisms and open connections.

### 9.3. Match retirement criteria to the objective

For routine rotation, the objective may be that all new full handshakes on managed targets use the new version by the deadline and old connections terminate by maximum age. For credential exposure, the objective may be stricter: peers reject the old credential and related authentication state is terminated within a containment deadline.

Do not use evidence from the first objective to claim the second has been met. Test new handshakes, existing connections, and resumption according to the chosen contract.

## 10. Key protection, automation permissions, and recovery

### 10.1. Issuance and deployment privileges

Automation accounts may request certificates only for permitted identities, environments, and profiles. Permission to edit issuance templates or policies must be controlled separately from permission to trigger routine rotation.

Private keys must be generated, stored, and used per policy: least privilege, protection in transit and at rest, export restrictions where supported, and auditing of meaningful uses or changes. Never place keys in logs, diagnostic artifacts, or public configs.

If the reference profile requires a new key on every rotation, provide evidence that the candidate uses a different public key and that usage rights for the old key are terminated on schedule. Re-issuing a certificate with the same key does not satisfy that requirement.

### 10.2. Failures in routine rotation

A recovery plan must specify rollout-stop conditions, updated targets, un-updated targets, and safe usable configs. Rollback is permitted only to a generation that still satisfies identity, time, trust, and safety status.

Never roll back to an expired certificate, a key considered exposed, or a CA removed from the trust set just to keep the service running. Nor restore a broader trust bundle outside approved decisions.

When a candidate is faulty, it may be necessary to issue another candidate rather than reverting to the old version. Pipelines must track generations accurately to avoid a late prior rollout overwriting a newer rollout's state.

### 10.3. Rotation during key or CA incidents

An emergency plan must specify a trusted source to issue and distribute new credentials, affected scope, containment deadline, where old credentials are blocked, and behavior for connections, tickets, or caches.

Do not wait out routine overlap windows if the incident model forbids continued trust in the old version. Conversely, abrupt revocation can cause disruption; impacts and ways to sustain priority flows must be prepared in the response design.

Disabling a secret version restricts only retrieval through that system's mechanisms. It does not prove all copies in runtimes, standby hosts, or prior exports lost usability. Gather evidence at relevant loading, usage, and acceptance points.

### 10.4. Restarts and disaster recovery

New nodes, failovers, and recovery environments must pull the current approved generation rather than inadvertently restoring old credentials from images or backups. Check key references, chains, trust, and authorization policies.

Retaining historical evidence and metadata does not mean keeping old keys active forever. Key-retention policies, recoverability, and deactivation or destruction timing must reflect business needs, permissions, and key-management system limits.

## 11. Monitoring, auditing, and completion evidence

### 11.1. Observe both artifacts and runtime

Metrics should be broken down by service, binding, and environment:

- Minimum remaining lifetime of certificates actually being served.
- Age of inventory data and latest handshake evidence.
- Expected, verified, still-old, and unobserved target counts.
- Duration of issuance, validation, deployment, confirmation, and old-version retirement.
- Handshake errors grouped by appropriate cause: time, identity, trust, profile, or key config.
- Count of peers or bindings still depending on old CAs, pins, or credentials.
- Count of connections and resumption states remaining from a generation due for retirement, when observation is required.

In the illustrative profile, probe each binding at least every 5 minutes and do not use evidence older than 10 minutes to declare rollout completion. Prove measurements traverse the real path rather than merely reading config files.

If an endpoint has multiple certificate slots or selects chains differently by client group, test all supported selections. A probe using one client type does not automatically observe every runtime selection.

### 11.2. Unobserved differs from compliant

Unreachable bindings, missing inventory, or insufficient samples must have an unknown status. Never drop failing targets from the denominator just to inflate completion rates.

When a target is removed from scope, provide decommissioning evidence or an approved inventory change. A pod disappearing from a dashboard does not prove no template or failover path can recreate the old version.

### 11.3. Auditing and reporting

Audits must record the acting principal or automation account, requested identity, profile, before/after certificate and key references, trust policy, targets, timestamps, outcomes, and intervention reasons.

Never log private keys, CA access credentials, secret-manager tokens, or session tickets in shared evidence. Distribute fingerprints and certificate metadata on a need-to-know basis since they can reveal internal topology.

Completion reports must state explicitly what was achieved: whether the new version was issued, all targets present the new version, peers block the old credential, or old key usage rights ended. These evidences are not interchangeable.

## 12. Illustrative security requirement set

The following requirements use the lesson's illustrative parameters. Beyond routine rotation, suppose the incident procedure sets a 15-minute containment deadline from `T0`, the time when an authoritative incident source declares the old credential untrusted. This deadline applies within system-managed peer scope and must be verified before serving as a commitment.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| CR-01 | Every required binding must have an identity, profile, lifetime, key reference, trust dependencies, and owner; inventory must cover templates and failover targets | Cross-check configs, runtime, inventory, and recovery targets |
| CR-02 | Candidates must pass key-match, identity, usage, validity, chain, and profile checks before rollout | Candidates failing each property are rejected prior to release |
| CR-03 | In the reference profile, every rotation uses a new key; keys and issuance rights are scoped strictly to permitted service, environment, and profile | Compare before/after public keys and test issuance/usage permissions |
| CR-04 | With the example 30-day leaf, trigger at 10 days remaining under the allocated 72-hour budget; insufficient headroom triggers escalation | Exercise triggers, issuance failures, and milestone alerts |
| CR-05 | Key reference, leaf, chain, and related config deploy as a consistent generation; all startup templates use approved generations | Reload, restart, autoscaling, and partial-update failures |
| CR-06 | Do not mark rollout complete if any required binding lacks valid connection verification; probe at least every 5 minutes, concluding evidence no older than 10 minutes | Fresh full handshakes, exact identity checks, and target-set reconciliation |
| CR-07 | When migrating CAs while the old CA remains safe, verify new trust before switching leaves; removing old trust requires scoped zero-dependency evidence | Peer matrix, canary, and low-activity clients |
| CR-08 | mTLS rotation preserves identity and permission mappings; expanding issuers must not automatically expand service privileges | Valid new certificate remains denied on unauthorized APIs |
| CR-09 | Long-lived connections and resumption must have dedicated policy; on the reference hop with 2-hour max connection age, verify draining and resumption state per contract | Pre-rollout connections and resumed reconnects |
| CR-10 | All failure and rollback branches preserve peer verification, identity, and channel policy; never reuse credentials marked unsafe | Faulty candidates, expiration, wrong trust, and blocked rollbacks |
| CR-11 | In the reference incident scenario, after `T0 + 15 minutes`, managed peers must reject blocked credentials; related connections and resumption state must be handled so removed auth rights do not persist | Test old credentials, old tickets, and open connections past deadline |
| CR-12 | Audits must tie changes to bindings, generations, and runtime evidence; secrets must not leak into reports or out-of-policy logs | Trace a rotation across the pipeline and inspect evidence payloads |
| CR-13 | Restarts, failovers, or recoveries must not reintroduce retired old generations; key permissions and trust must reflect current state | Boot from old image or backup in test environment |

CR-09 describes the routine limit of the reference hop. CR-11 is a stronger incident requirement that must not wait out the 2-hour connection age. Containment actions must genuinely meet the deadline, including rejecting or shutting down a path that can no longer be safely authenticated.

Products must still lock down session lifetimes, revocation behavior, CA-failure conditions, and handling for each client group. Unsettled parameters must be recorded as open items in the implementation specification rather than hidden behind phrases like "rotate periodically" or "zero downtime".

## 13. Acceptance criteria and drills

### 13.1. New version used on every binding

```gherkin
Given the candidate is approved for the new generation
And the inventory identifies all required bindings
When the rollout is reported complete
Then each binding has valid evidence within the defined age limit
And new full handshakes receive the expected identity, chain, and certificate
And no serving binding presents an old generation outside policy
And newly launched instances also use the new generation
```

Probes must verify peers just like real clients. When connecting directly to nodes to cover every target, still use the contract hostname and SNI rather than disabling identity checks just because the connection address differs.

Include scenarios where one instance fails to reload, a secondary SNI still presents the old version, and an autoscaling template remained unchanged. A rollout must not pass merely because random requests through a load balancer happened to hit updated targets.

### 13.2. Invalid candidates

Test expired, not-yet-valid, wrong-identity, wrong-usage, mismatched-key, and untrusted-chain certificates. They must never enter service as valid candidates, and error paths must not disable verification to continue.

Test intermediate chains with client groups that have differing caches or chain-discovery capabilities. One client that already cached the intermediate must not serve as sole evidence that the candidate is compatible with all required clients.

Time scenarios should use controlled clocks or test environments. Verify against the actual clock used by peers, not just timestamps on the certificate-issuance dashboard.

### 13.3. Trust-transition matrix

In a CA-change scenario with clearly defined old and new trust paths, build a table for each peer group:

| Presented credential | Peer trust state | Result to verify |
|---|---|---|
| Old version | Old trust, still in policy | Works as valid baseline |
| New candidate | Lacks required trust | Must not bypass checks just because rollout is underway |
| Old or new version | Approved transitional trust | Accepted with proper identity, profile, and time |
| New version | Final locked trust | Works with expected permissions |
| Old credential excluded by final policy | Past cutoff time | Rejected at the appropriate enforcement point |

Account for batch clients, standby systems, and pinned clients. If any group is unready, display incomplete status and impact rather than silently dropping it from inventory.

### 13.4. mTLS does not alter permissions

Switch a client to a new certificate with the same identity. It must continue accessing authorized APIs and remain denied on unauthorized APIs. Test credentials of other identities or environments even when the issuer is in the trust set.

Test both required directions: client verifies new server and server verifies new client. Success in one direction does not prove the entire mTLS hop meets requirements.

### 13.5. Old connections and resumption

Open a connection before rollout, rotate certificates, then send requests on that connection. Behavior must match connection-age policy and application identity rules, and must not be misinterpreted as a test that observed the new leaf.

Create sessions or tickets prior to the change, then test resumption and fresh full handshakes separately. Where resumption is disabled, verify that path is genuinely unused; where enabled, verify deadlines and revocation as specified.

In an incident drill, after the example 15-minute deadline, test blocked credentials, old resumption states, and open connections. Seeing the new leaf on one full handshake is insufficient to mark containment achieved.

### 13.6. Issuance errors, rollout errors, and rollback

Scenarios to include:

1. CA or key store unavailable when trigger runs.
2. Candidate has inconsistent key and chain.
3. Subset of instances fails reload while others switched.
4. Inventory or probe loses data, creating a coverage-evidence gap.
5. Old version is unexpired yet marked unsafe.
6. Late completion result from an earlier rollout arrives after another candidate was chosen.

Verify the pipeline halts, alerts, recovers, or issues another candidate per policy. None may be "fixed" via unauthorized HTTP, disabled verification, or reverting to an excluded credential.

Verify the 72-hour budget and 7-day, 3-day, and 1-day milestones by advancing time in a test environment. Alerts must reach the right owners along with the specific certificate and binding causing headroom loss.

### 13.7. Restarts and failovers

After rotation is verified and the old version retired, launch a new instance, execute failover, and restore configs from an old backup in a test environment. The system must converge on the current approved generation or refuse service when no valid credential exists.

Never reactivate old keys, trust, or leaves just because artifacts remain in backups. Audits must show the loaded generation and post-recovery handshake outcomes.

## 14. Traceability to architecture and the development lifecycle

| Risk | Related requirements | Enforcement points | Primary evidence |
|---|---|---|---|
| Expiration before rotation finishes | CR-01, CR-04, CR-06 | Inventory, pipeline, and monitoring | Headroom, processing milestones, and served certs |
| New files exist while runtime stays old | CR-05, CR-06, CR-13 | Reload, bindings, and deploy templates | Full handshakes per target |
| Peer lacks trust or accepts wrong identity | CR-02, CR-07, CR-08 | Trust stores and authorization mapping | Compatibility matrix and mTLS authorization tests |
| Old key remains usable after incident | CR-03, CR-09, CR-11 | Key usage sites, verifiers, and session state | Tests with old credentials, old sessions, and old connections |
| Rollback lowers security level | CR-10, CR-12 | Rollout orchestration and admin permissions | Failure paths, rollback criteria, and audits |
| Recovery reintroduces old credentials | CR-05, CR-13 | Images, backups, and authoritative config sources | Restarts, autoscaling, and failovers |

During analysis, list communication flows, assets, principals, and consequences of mis-authentication or channel disruption. Establish who manages each peer and separate stop-presenting from stop-accepting requirements.

During design, specify profiles, lifetimes, budgets, pipelines, trust transitions, mTLS, and connection lifecycles. Targets must match the enforceable capabilities of stacks, CAs, key stores, and deployment systems.

During implementation and acceptance, tie requirement IDs to configurations and drills. Cross-check artifacts against real handshakes and evidence per peer group, including negative and failure paths.

During operations, maintain inventory, alerts, audits, and incident drills. Whenever clients, proxies, TLS libraries, CAs, pinning mechanisms, or session policies change, re-evaluate rotation and revocation capabilities instead of keeping stale assumptions.

## 15. Common specification pitfalls

| Error-prone specification | Gap | How to clarify |
|---|---|---|
| "Renewal finished means rotation finished" | Runtimes and some bindings may remain old | Handshake evidence across target set and generation |
| "Replacing the certificate means replacing the key" | Same key may have been reused | Require and verify a new key when the goal demands it |
| "Added new CA, so delete old CA immediately" | Peers or rare jobs haven't switched | Dependency matrix and trust-removal criteria |
| "Valid cert grants all permissions" | mTLS identity mapped too broadly | Keep service permissions independent of issuer trust |
| "Deleting secret revokes the certificate" | Loaded keys, copies, and peer trust remain | Control usage sites and acceptance points |
| "One successful request tested the new version" | May have reused an old connection or resumed | Separate fresh full probes, old connections, and resumption |
| "Roll back to old version at all costs" | May reuse exposed key or expired cert | Mandatory safety conditions for recovery plans |
| "At expiration, old connections stop automatically" | Active auth state has its own lifecycle | Connection deadlines and tested termination mechanisms |
| "No telemetry means no failing targets remain" | Missing evidence treated as success | Unknown status and authoritative inventory denominator |
| "Routine and incident use the same overlap" | Unsafe credentials kept too long | Separate emergency policy and containment deadline |

## 16. Self-check exercise

A system issues a new leaf every month, overwrites the file, and reports success. The gateway has three instances, but probes only one URL at random. The backend uses mTLS, batch clients pin the old key, and long-lived connections exist. When a key is suspected exposed, operations deletes the secret version yet allows rolling back to the old certificate if handshakes fail. Standby images still contain the initial configuration.

Complete the following tasks:

1. Diagram the hops, certificate-presenting roles, and verification roles at each hop.
2. Write the minimum inventory and criteria for a binding to be considered rotated.
3. Separate requirements for leaf replacement, key replacement, pin updates, and trust changes.
4. Specify headroom, overlap window, and retirement conditions for the old version.
5. Write criteria for fresh full handshakes, resumption, and long-lived connections.
6. Design a key-exposure drill with a deadline and evidence that peers reject the old credential.
7. Write rollback, failover, and audit requirements so the old generation cannot automatically return.

A complete solution must prove accurate identities and policy-compliant channels in both routine rollouts and incidents. Certificate rotation is verifiable when issuance, loading, usage, acceptance, and retirement each have their own scope, deadline, owner, and evidence.
