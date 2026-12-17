# Rotating Certificates with a Transition Window and Rollback Plan

Certificate rotation is the process of replacing an active certificate with a new certificate on schedule or in response to an incident. A safe rotation coordinates issuance, distribution, deployment, verification, and retiring trust in the old certificate. Replacing a certificate too early can catch dependent parties unprepared; keeping the old certificate too long allows an old key or identity to continue posing risks.

A transition window is a planned period during which related systems adapt together to the new certificate. During this window, old and new certificates may coexist, yet every party must know precisely which certificate is accepted and under what conditions. A rollback plan defines how to restore service if the cutover fails, while setting guardrails so that a compromised or untrusted key or certificate is never restored.

This lesson presents certificate rotation principles at a general system security level, independent of programming language or deployment platform.

## Objectives

After this lesson, learners can:

- Distinguish certificate renewal from key rotation and new certificate issuance.
- Explain the purpose, prerequisites, and limits of a transition window.
- Plan preparation, deployment, monitoring, and retirement of the old certificate.
- Identify the conditions for safe rollback and the cases where rollback is forbidden.
- Establish verification criteria, accountable owners, and incident response options when cutover fails.

## 1. What Is Certificate Rotation?

A digital certificate has a finite lifetime, is issued to a subject, and is bound to a public key. During operations, organizations need to replace certificates when nearing expiration, when subject details change, when policy requires key rotation, or when an incident involves a private key or CA.

Rotation can involve one or more changes:

- Issuing a new certificate with the same public key.
- Generating a new key pair and requesting a corresponding new certificate.
- Changing the issuing CA or certification path.
- Changing the certificate's purpose, attributes, or usage constraints.
- Revoking the old certificate and moving relying parties to the new certificate.

These cases must not be treated identically. Renewing with the same key may change little for verifiers pinning the public key, yet still changes certificate contents and validity dates. Rotating to a new key affects the certificate, key material, pinning configurations if present, and parties that must trust the new key.

### Renewal vs. Key Rotation

| Approach | Primary change | Key considerations |
|---|---|---|
| Renewal, keeping key | Issue new certificate reusing current public key | Evaluate age and security of the old key; full-certificate pins may still need updating |
| Issuing certificate with new key | Generate new key pair and issue corresponding certificate | Must distribute the new public key, update pins or trust configs, and protect the new private key |
| CA migration | Change CA or certification path | Parties must trust the new CA and be able to build an appropriate certification path |
| Emergency revocation | Stop trusting certificate prematurely | Must eliminate affected key or certificate; prioritize blocking risk over maintaining compatibility |

When private key compromise is suspected, issuing a new certificate while reusing that exact key does not address the root cause. A new key must be generated, blast radius assessed, and related certificates revoked per incident response procedures.

## 2. Why Is a Transition Window Needed?

Certificates are often used by multiple components: issuing services, servers, devices, users, partners, load balancers, monitoring systems, and verifiers. These components are not always updated simultaneously.

If cutover occurs at a single instant before all dependent parties are ready, the following can happen:

- Clients do not yet know the new key or CA and reject connections.
- Some service nodes still present the old certificate while others already use the new one.
- Trust stores or pinning configurations on a group of devices have not yet been updated.
- New intermediate certificates have not been fully distributed for verifiers to build the path.
- Runbooks, monitoring systems, or partners still reference the old certificate.

A transition window creates time to distribute and verify the change. It may allow two certificates to remain valid concurrently, yet **concurrent validity does not mean every party automatically accepts both**. Verifiers still require the proper trust chain, configuration, pins, and policy.

### Illustrating the Overlap Window

~~~text
Time       ---------------------------------------------------->

Old certificate:   [===========================]
New certificate:               [===========================]
                    <--- transition window --->

Deployment:
Prepare new pins/trust ---> Switch services ---> Monitor ---> Remove old
~~~

The overlap window is the time period during which both the old and new certificates may remain valid. Organizations must size this window based on configuration propagation time, system distribution, client update timelines, and security risk. The overlap window should not be prolonged merely to avoid addressing unmanaged dependencies.

## 3. Conditions for a Transition Window to Work

A transition window is useful only when technical and operational conditions are met.

### New Certificate Is Issued and Verified

Before putting it into service, check:

- The certificate is issued by a CA trusted under policy.
- The identity or subject name matches the intended service, device, or user.
- `Not Before` and `Not After` align with the deployment plan.
- Intended usage and certificate constraints are appropriate.
- The certification path is complete and buildable by target parties.
- Revocation status and related checking requirements are satisfied.
- The corresponding private key is protected and usable by the right subject.

If pinning is used, determine which pin type applies and confirm the new pin has been distributed over a trusted channel. Never assume a PKI-valid certificate will automatically pass a client's pin check.

### Both Private Keys Are Properly Managed

When rotating to a new key pair, the old and new private keys may coexist for a period of time. This requires controls:

- Restrict which people or components can access each key.
- Record which key is in use for each service.
- Never copy private keys over unprotected channels.
- Avoid using the old key to sign or authenticate after the scheduled cutover time.
- Have a workflow to revoke access and destroy old key material once complete.

If the old key is suspected of compromise, do not keep it around merely to provide a convenient transition window.

### Verifiers Are Ready

The organization must know who verifies the certificate and how those parties receive updates. This includes organization-managed clients, external partners, infrequently connected devices, legacy systems, and indirectly dependent services.

A plan that updates only servers without accounting for clients with pins, custom trust stores, or dedicated policies can cause connection failures even when servers are properly configured.

## 4. Planned Rotation Workflow

A workflow can be broken into phases to reduce risk and define clear checkpoints.

### Phase 1: Discovery and Planning

1. List certificates nearing expiration or needing replacement.
2. Identify the subject, service, CA, public key, private key, and all dependent systems.
3. Determine whether the change is a same-key renewal, key rotation, or CA migration.
4. Check whether verifiers use pinning, custom trust stores, or additional validation checks.
5. Define start time, transition duration, old-certificate retirement time, and accountable owners.
6. Define success criteria, deployment halt conditions, and rollback criteria.

The output of this phase is a verifiable change plan including a dependency list, timeline, and accountable owners.

### Phase 2: Provisioning and Preparing the New Certificate

1. Generate a new key if the plan requires key rotation.
2. Protect the private key and confirm the proper subject has usage permissions.
3. Submit a certificate request with appropriate identity and purpose info.
4. Verify certificate contents, validity dates, certification path, and status.
5. Prepare required intermediate certificates and related trust configurations.
6. Generate or update backup pins if pinning applies.
7. Distribute the new configuration to dependent parties over a source-authenticated, integrity-protected channel.

In this phase, the service can continue using the old certificate. The new certificate is staged and verified before shifting live traffic.

### Phase 3: Pre-Cutover Testing

Testing should cover representative cases:

- Verifiers receive the new certificate and can build a trusted path.
- Subject name, validity period, intended usage, and certificate status are accepted.
- New pins match the expected certificate or key.
- Different client versions can connect according to policy.
- Dependent services can perform mutual authentication if required.
- The rollback workflow has been rehearsed and does not rely on a key or CA being decommissioned.

Do not test only one service node or one client type. Different configurations can yield different outcomes.

### Phase 4: Controlled Cutover

1. Begin within the approved change window.
2. Shift a small group of services or a portion of traffic to the new certificate if architecture allows.
3. Verify connectivity, identity, and required functions.
4. Expand the cutover in batches once verification criteria pass.
5. Monitor authentication errors, certification path errors, pin errors, and connection failure rates.
6. Keep the old certificate on standby only within the defined time window and conditions.

If the system does not support phased cutover, an atomic cutover may be needed. In that case, advance preparation and testing are even more critical because blast-radius containment during rollout is more limited.

### Phase 5: Completing the Cutover

1. Confirm critical dependent parties are using the new certificate.
2. Confirm no legitimate traffic still depends on the old certificate.
3. Stop using the old private key.
4. Revoke the old certificate where appropriate per policy and plan.
5. Remove old pins, old configurations, or old trust paths once no longer needed.
6. Destroy or archive old key material per security and retention policy.
7. Update asset records, expiration dates, and the next rotation schedule.

Completion must not be declared merely because the primary server presents the new certificate. Verify dependent systems and fallback paths as well.

## 5. Rollback Plan

Rollback means returning a service to a known-working state when the new cutover causes severe failures. A rollback plan must be defined prior to deployment, covering actions, decision authority, maximum time allowed, and safety conditions.

### When Is Rollback Permitted?

Rolling back to the old certificate or key may be considered only if all required safety conditions hold true:

- The old certificate is still within its validity period at the time of use.
- The old certificate has not been revoked and still satisfies policy.
- The old private key is not suspected of compromise or loss of control.
- The old CA and trust path remain acceptable.
- Reusing the old certificate does not violate security requirements or incident response decisions.
- The root cause of the new certificate failure is understood well enough that rollback does not mask an ongoing security incident.

If any safety condition is unmet, never restore the old certificate or key merely to bring the service back online.

### When Is Rollback Forbidden?

Do not roll back to the old key or certificate if:

- The old private key was leaked, stolen, or shows signs of unauthorized use.
- The old certificate has already been revoked.
- The old CA was compromised or removed from the trust set for security reasons.
- The old certificate has expired or no longer complies with policy.
- Rolling back would reopen an access path blocked due to a security incident.

In these cases, switch to a recovery plan using verified replacement keys and certificates, or keep denying access to the unsafe component until recovery finishes.

### Reference Rollback Workflow

1. Halt rollout expansion and isolate the failing group if needed.
2. Record the timestamp, scope, error type, and recent changes made.
3. Determine whether the error is a compatibility issue, configuration bug, certification path failure, pinning mismatch, or sign of key compromise.
4. Evaluate the safety conditions for reusing the old certificate.
5. If eligible, restore the previous configuration via a trusted management channel.
6. Re-verify identity, certification path, validity period, revocation status, and service functionality.
7. Monitor post-rollback and plan a fix for the root cause before the next rollout attempt.

Rolling back configuration does not necessarily mean rolling back keys. Part of a service configuration may be restored while keeping the new key, if the bug lies in a configuration component and doing so does not reduce security. Clearly identify which component is restored to avoid accidentally bringing back the old key.

## 6. Example: Scheduled Server Certificate Replacement

A service currently uses certificate A, scheduled to expire in a few weeks. The organization decides to issue certificate B with a new key pair. Many clients verify the service via public certification paths; some clients also pin public key A.

The plan can proceed as follows:

| Phase | Service | Clients and verifiers | Checkpoint |
|---|---|---|---|
| Discovery | Continue using A | Inventory clients pinning key A | Identify all dependencies |
| Preparation | Generate new key and receive certificate B | Distribute pin B and needed trust configs | Verify B and pin B |
| Testing | Test environment uses B | Representative clients test connectivity | Confirm chain, identity, validity, and pin |
| Cutover | Gradually switch to B | Clients accept A and B during planned window | Monitor errors and success rate |
| Completion | Use only B | Remove pin A after confirming dependencies switched | Confirm no party still needs A |
| Cleanup | Retire key A and handle certificate A | Update records and rotation schedule | Verify final state |

If B causes failures because a group of clients has not received the new pin, the organization may pause expansion and roll back briefly to A if A remains secure, valid, and unrevoked. Afterward, distribute pin B via a trusted update channel and retry.

If private key A is discovered to have been copied without authorization, the situation is completely different. Never roll back to A even if it remains within its validity period. Block trust in A, rotate the key and certificate, distribute new configuration via an independent channel, and handle un-updated clients per security policy.

## 7. Rotating CAs and Certification Paths

When migrating CAs, the transition window can be more complex because verifiers must trust a new certification path. Issuing a new end-entity certificate is insufficient if clients do not yet trust the new CA or do not receive needed intermediate certificates.

A CA migration plan should verify:

- The new CA has been added to relevant parties' trust stores via an approved workflow.
- Intermediate certificates are fully distributed and paths can be built.
- New end-entity certificates have appropriate identities and purposes.
- CA pins or public key pins are updated where used.
- Old and new paths are tested across representative client configurations.
- The retirement date for trusting the old CA is clearly defined.

Some organizations use cross-signed certificates to ease transition between trust systems. This can create multiple valid paths, yet does not guarantee every client chooses the same path. Test against actual target verifiers and remove the old path once it is no longer safe or needed.

If the old CA is compromised, trust in the old CA should not be maintained merely because some clients are not yet updated. Assess risk, revoke or remove trust per the incident response decision, and provide an independent update channel for clients.

## 8. Monitoring and Success Criteria

During the transition window, monitoring needs to distinguish errors caused by the new certificate from pre-existing service errors. Metrics and events may include:

- Successful and failed connection counts by client group.
- Not-yet-valid or expired certificate errors.
- Signature, certification path, or subject name verification failures.
- Certificate or public key pin mismatch errors.
- Revocation status check failures or stale status data.
- Percentage of clients still using the old certificate or old pin.
- Propagation status of new configurations and update versions.
- Alerts on private key access or anomalous signing activity.

Completion criteria should be measurable, for example:

1. All in-scope services have switched to the new certificate.
2. Supported client groups validate the new certificate successfully.
3. No unresolved pin or certification path errors remain.
4. No legitimate traffic still relies on the old certificate.
5. The old key has stopped being used and is handled per policy.
6. The old certificate has been revoked or allowed to expire per the recorded decision.
7. Change records and test results have been saved.

Do not rely merely on seeing no errors over a short interval. Some devices connect only periodically, so factor in their operating cycles and actual update times.

## 9. Risk Management and Accountability

Certificate rotation often involves multiple teams. Responsibilities must be clearly assigned to prevent gaps in approval and incident handling.

| Role | Primary responsibilities |
|---|---|
| Service owner | Defines business impact, cutover timing, and acceptance criteria |
| PKI/CA management team | Issues, verifies, revokes, and manages certification paths |
| Operations team | Deploys configuration, monitors, and executes approved rollbacks |
| Security team | Evaluates key, pinning, and CA risks and makes incident response decisions |
| Client or partner owner | Confirms ability to receive new pins, certificates, and trust configurations |

Key decisions must be recorded: reason for rotation, which keys were replaced, which certificates were affected, transition window timing, rollback conditions, and approvers. This record aids incident investigation and makes future rotations more predictable.

## 10. Common Mistakes

- **Replacing only the server certificate:** clients with pins or custom trust stores may still reject connections.
- **Failing to distinguish renewal from key rotation:** keeping the old key may leave key-age or compromise risks unresolved.
- **Assuming an overlap window solves compatibility automatically:** two concurrently valid certificates do not ensure every party trusts both.
- **Failing to stage backup pins:** clients can be locked out of connections when the new key goes live.
- **Not checking intermediate chains:** the new end-entity certificate may be valid, yet clients cannot build the path.
- **Rolling back impulsively:** restoring the old certificate without verifying validity, revocation status, or key condition can reopen vulnerabilities.
- **Reusing a suspected compromised key:** issuing a new certificate for the same key does not eliminate risk from the leaked private key.
- **Keeping the old certificate indefinitely:** expands the trust surface and makes cleanup hard to control.
- **Having no designated halt authority:** rollout may continue despite spreading errors because nobody was empowered to pause it.
- **Failing to check infrequently active clients:** periodically connecting devices may fail after the transition window closes.

## 11. Self-Check Exercises

1. A certificate is nearing expiration and the organization wants to issue a new certificate while keeping the same key. List the benefits, risks, and checks required before deciding.
2. A service switches to a new key pair, yet clients pin the old key. Design a distribution plan for the new pin prior to switching the service.
3. Determine an appropriate transition window for a system where many devices connect only once per week. What data do you need before choosing the duration?
4. During cutover, the new certificate causes chain validation errors on a group of clients. State the steps to halt rollout, diagnose, and decide on rollback.
5. The old certificate is still within validity, yet its private key is suspected of having been copied. Is rollback permitted? Explain the safety conditions and alternative options.
6. An organization migrates from an old CA to a new CA. List the components requiring updates and criteria for stopping trust in the old CA.
7. Propose monitoring metrics and completion criteria for a certificate rotation in a system with multiple services and partners.

## Conclusion

Safe certificate rotation requires preparing the new certificate and key, updating verifiers, shifting services in a controlled manner, monitoring outcomes, and retiring trust in old assets on time. A transition window gives components time to adapt, but it must have clear boundaries. A rollback plan may be used only when the old certificate and key remain trustworthy, valid, and unrevoked. Whenever signs of key or CA compromise appear, old trust must be removed and recovery performed using verified new material. Clearly separating these cases keeps services running while protecting the trust boundary.
