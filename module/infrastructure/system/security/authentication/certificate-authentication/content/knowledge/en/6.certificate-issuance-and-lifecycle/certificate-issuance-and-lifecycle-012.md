# Updating Trust Stores When Changing Root or Intermediate CAs

A trust store defines which trust points a system accepts when validating digital certificates. When an organization changes a Root CA or Intermediate CA, the change is more than simply installing a new certificate. It can affect certification path building, authentication decisions, active services, and the scope of trusted organizations.

A trust store change must be managed as a planned security change: define objectives and scope, inventory dependencies, distinguish trust anchors from intermediate certificates, distribute configurations over trusted channels, test paths prior to cutover, and monitor post-deployment outcomes. Removing an old CA is safe only once systems and certificates still depending on it have been addressed.

This lesson explains how to update trust stores when changing Root or Intermediate CAs, plan transitions, manage cross-signing, handle revocations, and test compatibility. The principles apply generally across all authentication systems and are independent of programming language or deployment platform.

## 1. Trust Stores and Trust Anchors

A trust store is the collection of trust points used by a verifier. In X.509 PKI, a trust anchor is typically a CA's public key together with attributes required to define the starting point of trust. Many systems represent a trust anchor using a self-signed root CA certificate, yet logically trust stems from the organization intentionally installing or approving that trust point.

Distinguish three types of data:

- **Trust anchor:** the starting point a verifier accepts under its policy.
- **Intermediate CA certificate:** a certificate linking the target certificate to the trust anchor. It is typically sent along with the chain or retrieved from permitted certificate sources.
- **Target certificate (leaf/end-entity):** the certificate of the server, user, device, or service being verified.

One trust store may hold trust anchors while another certificate store or cache holds intermediates to aid path building. Some implementations store multiple certificate types inside the same structure, yet meaning and trust level must still be distinguished by policy.

**Do not place every Intermediate CA into the trust anchor list merely to fix a missing-chain error.** Promoting an intermediate CA to a trust anchor can bypass part of the path and broaden trust scope. If the issue is simply a missing intermediate certificate, distribute the proper intermediate or fix path-building mechanisms.

### Example Structure

```text
Verifier trust store
  +-- Root CA A (trust anchor)
  +-- Root CA B (new trust anchor, during transition)

Certificate path:
  Service certificate
       |
       v
  Intermediate CA
       |
       v
  Root CA A or Root CA B
```

A certificate is accepted only if a path can be built to an appropriate trust anchor and passes checks for signatures, validity period, intended usage, CA constraints, policies, and revocation status. Having a certificate in the store does not mean all related certificates are trusted for every purpose.

## 2. Why Must Trust Stores Change?

Changes can stem from several causes:

- A Root CA nears expiration and needs replacement with a new root.
- A CA's private key is at risk of exposure or has been compromised.
- The old CA's algorithm or parameters are no longer acceptable.
- The organization changes PKI model, vendor, or issuing unit.
- A new trust domain needs to be connected.
- An Intermediate CA is replaced, split, or moved under a different root.
- A CA no longer complies with policy or is no longer permitted to issue.
- The organization narrows trust scope, removing unnecessary CAs.

Not every CA change requires editing the trust store. If a new Intermediate CA is signed by an already trusted Root CA, and issued certificates comply with current policy, verifiers may only need to receive the new intermediate to build paths. Conversely, if the new chain terminates at an untrusted Root CA, the new trust anchor must be distributed and approved before the system can accept that path.

## 3. Distinguishing Root CA Changes from Intermediate CA Changes

The two change types carry different impact levels.

| Aspect | Changing Root CA | Changing Intermediate CA |
|---|---|---|
| Role | Changes root trust point | Changes CA along the path |
| Primary impact | Systems must trust the new root or stop trusting the old root | Paths through old/new intermediates must be updated |
| Trust store | Typically requires adding or removing trust anchors | Typically does not require adding intermediate as trust anchor if root stays the same |
| Dependencies | Can broadly impact many CAs and services | Typically limited to branches managed by the intermediate |
| Transition | Usually requires concurrent trust phase or controlled transition plan | Can deploy new intermediate in parallel and gradually replace leaf certs |
| Risk | Widespread loss of validation capability or unintended trust expansion | Missing chains, wrong purpose, wrong constraints, or continued use of old CA |
| Removal criteria | All valid dependencies transitioned with formal closure decision | No valid certificates or services still depend on the old intermediate |

### Changing Root CA

The Root CA is the trust anchor for many paths. When changing a root, verifiers must be updated to accept the new root if new certificates will verify through it. The old root should be removed only once remaining valid dependencies have transitioned or have a clear remediation plan.

### Changing Intermediate CA

An Intermediate CA is usually not a trust anchor. If the new intermediate is signed by a root already in the trust store, systems can continue trusting under the same root without adding a new trust anchor. Typically required tasks are distributing the intermediate certificate, reissuing or replacing leaf certificates, testing paths, and retiring the old intermediate on schedule.

If the new intermediate is signed by a new root, the change effectively includes changing the trust domain. In that case, evaluate and distribute the new trust anchor as part of the Root CA migration plan.

## 4. Identifying Precisely What Is Changing

Before modifying trust stores, distinguish scenarios often loosely grouped as "changing CA":

1. **Renewing a CA certificate while keeping the key pair:** the new CA certificate may have a new validity period and serial while using the same public key. Paths and identification may vary by system; still verify issuer, signature, attributes, and policy.
2. **Replacing the CA certificate and rotating the key pair:** a new public key alters cryptographic relationships. Subordinate CA or leaf certificates may need reissuance.
3. **Replacing an Intermediate CA with another CA under the same root:** the trust anchor can remain unchanged, yet paths and dependent certificates must be replaced.
4. **Replacing a Root CA with a new root:** requires distributing the new trust anchor and migrating issuance branches to the new root.
5. **Adding an independent trust domain:** the trust store expands to accept an additional root without necessarily replacing the existing root.
6. **Incident-driven revocation:** requires invalidating trust or affected certificates urgently; normal transition workflows cannot apply if the CA key was compromised.

Each scenario requires a different plan. In particular, renewing a CA certificate while keeping the key is not equivalent to rotating the CA key. Compare Subject, Issuer, public key, SKI/AKI, serial, validity period, Basic Constraints, Key Usage, Name Constraints, and Certificate Policies to determine impact.

## 5. Inventorying Dependencies Before Cutover

Safe planning is impossible without knowing which systems rely on the old CA. The dependency inventory should include:

- Root and Intermediate CAs currently trusted or in use.
- Active leaf certificates and the CAs that issued them.
- Services, endpoints, devices, users, and workloads using those certificates.
- Applications with dedicated trust stores or pinning mechanisms.
- Partners and external systems relying on the CA.
- Development, staging, production, standby, and disaster recovery environments.
- Offline or infrequently updated systems.
- Intermediate distribution sources and path-building mechanisms.
- Checking workflows for CRL, OCSP, or other revocation status sources.
- Business owners, operations teams, and incident contacts.

One should not merely scan active servers and conclude all dependencies are found. Certificates may reside in offline devices, standby replicas, recovery environments, third-party services, or applications with independent trust stores.

### Classifying Dependencies

Dependencies can be classified by criticality:

| Group | Characteristics | Handling approach |
|---|---|---|
| Critical | Transaction auth, governance, core services | Assigned owner, integration testing, transition and recovery plan |
| Standard internal | Internal services and managed devices | Update in batches, monitor errors and deadlines |
| External | Partners, customers, vendors | Advance notice, guidance, and transition window |
| Offline / update-constrained | Legacy devices, closed systems, or standby environments | Separate distribution plan and verification of update evidence |
| Unknown owner | Legacy assets or undocumented certificates | Investigate; do not blindly delete trust anchor before assessment |

An old CA remaining in a trust store may still be used by a system the organization is unaware of. That is why reconciliation is necessary before removal.

## 6. Phased Root CA Replacement Workflow

For routine Root CA replacement, the safe approach is usually a controlled transition. A general plan includes:

### Phase 1: Prepare the New Root CA

- Approve target, algorithm, parameters, validity period, and issuance scope.
- Establish root key protection, separation of duties, and signing controls.
- Issue the root certificate and intermediates per the approved hierarchy.
- Verify the root certificate and public key via an independent, trusted channel.
- Prepare metadata, fingerprints, policies, and distribution instructions.

Never treat a root file downloaded from an arbitrary source as trustworthy merely because its self-signature is valid. Fingerprints or public keys must be verified through an approved channel.

### Phase 2: Distribute the New Trust Anchor

- Add the new Root CA to target trust stores via change management workflows.
- Keep the old Root CA during the transition phase if valid certificates still depend on it.
- Check actual configuration post-distribution rather than relying solely on deployment tool status.
- Confirm applications with dedicated trust stores have been updated.
- Check offline device groups and standby systems.

### Phase 3: Shift Issuance to the New Root

- Issue new intermediates under the new Root CA.
- Issue or gradually replace leaf certificates per plan.
- Update certificate chains on services and endpoints.
- Test paths to the new Root CA across representative verifier groups.
- Monitor authentication, path-building, and revocation-status errors.

### Phase 4: Confirm Cutover

- Reconcile active certificates and relying parties.
- Verify no critical service still depends on the old Root CA.
- Check standby, disaster recovery, and offline systems as well.
- Assess still-valid certificates that have not yet transitioned.
- Obtain sign-off from system owners and PKI leads.

### Phase 5: Remove the Old Root CA

- Approve removal timing based on cutover evidence.
- Remove the old Root CA from trust stores within the defined scope.
- Verify removal results and check applications with dedicated trust stores.
- Monitor for errors appearing after removal.
- Retain change records and remediation plans for residual assets.

Removal deadlines should not be based solely on the new root's issuance date. Timing must reflect actual dependencies and acceptable risk.

## 7. Changing an Intermediate CA Under the Same Root CA

When replacing an Intermediate CA without changing the root, the workflow can be simpler yet still requires chain management.

A typical scenario:

```text
Before:
Root CA A (trusted)
   |
   +-- Old Intermediate CA
          |
          +-- Service 1 certificate
          +-- Device 2 certificate

After:
Root CA A (unchanged)
   |
   +-- New Intermediate CA
          |
          +-- New service certificate
          +-- New device certificate
```

Key steps:

1. Identify the reason for replacing the intermediate: expiration, key rotation, scope change, policy change, or incident.
2. Verify the new intermediate is signed by Root CA A and meets Basic Constraints, Key Usage, Path Length, Name Constraints, and policy.
3. Distribute the new intermediate to components needing path building, or ensure it is sent in protocol certificate chains.
4. Issue or replace leaf certificates per approved profile.
5. Test paths from leaf certificates through the new intermediate to Root CA A.
6. Monitor services still using the old intermediate.
7. Stop issuing via the old intermediate and handle remaining dependent certificates.
8. Revoke the old intermediate if warranted and per policy; verify revocation status is handled properly by relying parties.

If the old intermediate is compromised, apply incident response workflows. Rapid retirement and revocation may be necessary rather than maintaining a long parallel phase. Keeping a compromised intermediate solely for compatibility can preserve an untrustworthy path.

### Do Not Habitually Add Intermediates as Trust Anchors

If the root remains trusted and the new intermediate is validly signed by that root, verifiers can normally build paths through the intermediate. Adding an intermediate directly as a trust anchor can alter validation policy, drop constraints inherited from the parent CA, and broaden trust scope. Do this only when the trust model intends it, has been evaluated, and is approved.

## 8. Cross-Signing and Parallel Trust Phases

Cross-signing can ease migration when systems do not yet trust the same Root CA. A CA can hold different certificates with the same Subject and public key signed by different roots. As a result, some parties can build paths via the old root while others go via the new root.

```text
              Root A (old trust anchor)
                    |
                    | signs cert CA-X-A
                    v
              CA X / public key Kx
                    ^
                    | signs cert CA-X-B
                    |
              Root B (new trust anchor)
                    |
                    +-- may be a different path
```

Cross-signing can be useful when:

- Some devices have not yet received the new Root CA.
- Partners need time to update trust stores.
- The organization transitions gradually between two PKI domains.
- A CA needs to maintain validation capability across environments with different trust anchors.

However, cross-signing does not automatically turn Root A and Root B into trust anchors for each other in every system. Verifiers still require an appropriate trust anchor and must validate paths per policy.

Considerations:

- Clearly define which cross-signed certificates are distributed and to which verifier groups.
- Check algorithms, validity periods, Name Constraints, Certificate Policies, and CA constraints on every path.
- Do not retain transition paths longer than needed.
- Define how cross-signed certificates are removed once transition ends.
- Test path-building behavior across different verifier implementations.

Having multiple paths does not guarantee every implementation selects the same path. One party may select the old path while another selects the new path. Test across real target system groups and record which paths are chosen.

## 9. Verifying Integrity and Authenticity of Trust Store Changes

A trust store is a high-impact security configuration. If an attacker can add a rogue root or alter a trust anchor, they can cause systems to accept certificates issued by that CA.

Therefore, update workflows must protect both content and distribution channels:

- Accept trust anchors only from organization-approved sources.
- Verify fingerprints or public keys over an independent channel.
- Require change approval from authorized parties; for critical roots, consider multi-party approval.
- Distribute configurations over authenticated, integrity-protected channels.
- Restrict permission to add, delete, or modify trust anchors.
- Log who approved, who deployed, timestamp, and scope.
- Verify configuration post-deployment by reading back actual state and reconciling against the approved version.

A new root must never be verified solely by downloading it over the same untrusted channel and checking its self-signature. An independent trusted channel is required, such as an approved distribution workflow or fingerprint confirmation via an authorized contact.

### Trust Bundle Versioning

When distributing a set of trust anchors, assign a version or configuration identifier to track which system received which bundle. Records should include:

- Trust bundle version ID.
- List of approved trust anchors.
- Fingerprints or public key identifiers.
- Intended purpose and applicability scope.
- Approval date and effective date.
- Approver and deployer.
- Deployment status by system group.

Versioning helps detect un-updated systems, wrong-version deployments, or systems still retaining removed roots.

## 10. Revocation Policies and Emergency Changes

Scheduled changes and incident response carry different requirements.

### Planned Changes

For an expiring root or planned intermediate replacement, parallel operation can be maintained during transition. The goal is zero service disruption and sufficient time to update dependencies.

### Emergency Changes

If a CA private key is compromised or a CA severely misissues certificates, continuing to trust that CA poses major risk. Plans must prioritize:

1. Confirming incident scope and severity.
2. Halting or restricting issuance operations of the affected CA.
3. Revoking the CA certificate or related certificates per authority.
4. Updating revocation status and trust stores under emergency policy.
5. Issuing a replacement CA and new certificates once the environment is assessed.
6. Identifying systems that have not received updates and applying mitigations.
7. Monitoring authentication failures and signs of abuse.

If a Root CA is compromised, impact can extend to all paths rooted in it. Revoking only an intermediate may be insufficient if the root key or root signing process was controlled. Evaluate the entire trust domain and all relevant trust anchors.

### When Revocation Sources Are Unreachable

Verifiers may fail to fetch CRL or OCSP due to network, configuration, or status-source errors. Policy must specify clear handling: reject, use status data still within allowed validity, or apply an approved fallback. Never treat "unable to check" automatically as "not revoked."

## 11. Testing Before, During, and After Updates

Do not test solely that the new root appears in the trust store. Verify actual paths and real usage purposes.

| Case | Setup | Expected result |
|---|---|---|
| New root added | Trust store contains new root; cert has valid path to it | Validation succeeds per policy |
| Old and new roots coexist | Old and new certificates both valid | Each path accepted properly per transition policy |
| Old root removed | New certificate uses new root | New certificate still validates successfully |
| Old certificate relies on removed root | Certificate only paths to old root | Rejected unless another valid path exists |
| Missing new Intermediate CA | Root is in trust store but intermediate unavailable | Path cannot be built unless another valid intermediate source exists |
| New intermediate under old root | Root unchanged; new intermediate valid | Validates when chain is complete and policy aligns |
| Revoked intermediate | Path passes through revoked intermediate | Handled per revocation policy |
| Mis-scoped intermediate | Unsuitable Key Usage, EKU, or constraints | Path or leaf certificate rejected |
| Rogue root or mismatched fingerprint | Proposed configuration differs from approved version | Do not deploy; alert and investigate |
| Application with custom trust store | Shared trust store updated, app store un-updated | Detect discrepancy and update proper scope |
| Offline system | Did not receive new trust bundle | Flag un-updated and handle per plan |
| CRL/OCSP source unavailable | Cannot fetch fresh status | Apply defined fail-closed or approved fallback policy |
| Restored from backup | System restores old trust store config | Detect old version and re-update before serving |
| Multiple paths exist | Certificate has paths through old and new roots | Selected path complies with trust anchor and policy |

### Testing by Representative Groups

Select representative systems across different categories:

- Applications using the shared OS/platform trust store.
- Applications with dedicated trust stores.
- Systems with pinning or CA allowlists.
- Infrequently networked devices.
- Standby systems and disaster recovery environments.
- External partners with independent update schedules.

A change may succeed on one group yet fail on another due to differing trust stores, path-building engines, or policies.

## 12. Rollback Plans and Rollback Limits

Rollback must be designed before deployment. However, rollback does not always mean restoring everything as-is.

For routine changes, the old root may be kept during transition to revert if bugs emerge. If a new root was added but not yet used for issuance, removing it can be relatively simple. If new certificates have already been issued and deployed, rollback must account for services using them.

For key-compromise incidents, **never restore trust in a compromised CA merely to bring services back online**. Use a replacement CA, issue new certificates, and restore services over trusted paths.

A rollback plan should record:

- Trigger conditions and decision authority.
- Previous trust bundle or configuration version.
- Affected systems and certificates.
- Impact of removing the new root or restoring the old root.
- How to prevent reintroducing revoked or compromised trust anchors.
- How to verify state post-rollback.
- Contact details and responsibilities of dependent parties.

Rollback must be tested in an appropriate environment before broad rollout. Trust store backups must be protected because they may contain outdated trust configurations.

## 13. Post-Cutover Monitoring

After deployment, monitor at least:

- Authentication success and failure rates by system group.
- Path-building errors, missing intermediates, or issuer-not-found errors.
- Path-validation errors such as signatures, validity dates, Name Constraints, EKU, or Certificate Policies.
- CRL/OCSP access failures and revocation status errors.
- Systems that have not received the new trust bundle.
- Connections still using certificates issued by the old CA.
- Applications with custom trust stores not yet updated.
- Out-of-process trust anchor additions or removals.
- Drift between approved configuration and actual configuration.

Logs should capture details needed for investigation, such as trust bundle ID, chosen trust anchor or path, timestamp, and failure reason. Never log private key secrets, tokens, or sensitive credentials.

If a system continues using the old path past the transition deadline, determine whether it is a valid dependency, an un-updated configuration, or out-of-control behavior. Do not automatically extend transition without an explicit decision and risk assessment.

## 14. Example Root CA Replacement Plan

An organization has Root CA A currently trusted by many devices. It issues Root CA B as a planned replacement.

| Phase | Action | Completion evidence |
|---|---|---|
| Preparation | Approve Root B, verify fingerprint, issue new intermediates | CA records and approval decision |
| Distribution | Add Root B to target trust stores, keep Root A | Version report and configuration check |
| Shift issuance | Issue new certificates under Intermediates under Root B | Certificate catalog and paths |
| Testing | Test client groups, apps, and partners | Test results, bugs, and fixes |
| Transition | Monitor certificates still using Root A | Remaining dependency report and owners |
| Confirmation | Owners confirm systems migrated or have exception plan | Sign-off record and exception list |
| Removal | Remove Root A per approved schedule | Post-removal verification report |
| Closure | Reconcile, archive records, and update runbooks | Completed change record |

If a partner cannot update to Root B yet, explicitly decide whether to keep supporting the old path for a bounded window. Exceptions must have an owner, rationale, expiration date, and compensating controls. Root A should not be kept indefinitely merely for lack of dependency status data.

## 15. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Removing old Root CA immediately after adding new root | Old certificates and un-updated systems get rejected | Migrate in phases and reconcile dependencies |
| Adding every Intermediate CA as a trust anchor | Broadens trust scope and can bypass parent CA constraints | Keep trust anchor and intermediate roles distinct |
| Updating only the shared trust store | Apps with custom stores keep using old config | Inventory trust stores per application |
| Trusting new root solely due to valid self-signature | May install a rogue root | Verify fingerprint over an independent channel |
| Failing to test multiple paths | Some clients pick old or invalid paths | Test on representative groups and log actual paths |
| Not tracking certs issued by the old CA | Services continue depending on old CA | Reconcile issued certificates and deployments |
| Neglecting offline devices | Old trust stores persist past deadline | Dedicated distribution and verification plan |
| Rolling back a compromised root | Restores dangerous trust | Distinguish migration bugs from compromise incidents |
| Not versioning trust bundles | Unknown which config each system uses | Bundle version IDs, checks, and rollout reports |
| Not assigning exception owners | Transition phase stretches indefinitely | Exceptions require accountable owners and expiration dates |

## 16. Trust Store Change Approval Checklist

Before approving, confirm:

1. Reason for change and type of CA being changed are clearly defined.
2. CA certificate renewal, CA key rotation, intermediate replacement, and trust anchor replacement are distinguished.
3. Dependent certificates, services, devices, partners, and environments have been reviewed.
4. New root is verified via an independent channel and approved.
5. Scope of the new trust anchor aligns with purpose and policy.
6. New intermediate has appropriate Basic Constraints, Key Usage, Path Length, and constraints.
7. Custom trust stores and pinning mechanisms have been inventoried.
8. Distribution, verification, and trust bundle versioning plans exist.
9. Path building and path validation tested across expected paths.
10. Transition duration and old CA removal criteria are defined.
11. Revocation and emergency incident plans exist.
12. Rollback never restores a compromised CA or key.
13. Accountable owners are assigned for each system group and exception.
14. Monitoring, error reporting, and post-deployment reconciliation are in place.
15. Evidence confirms actual configuration matches approved configuration.

## Conclusion

Updating trust stores when changing Root or Intermediate CAs is a process of managing trust across all dependent systems. Changing a Root CA typically requires distributing a new trust anchor and migrating certificate branches; changing an Intermediate CA typically focuses on issuance chains and paths, provided the root and trust policies remain unchanged.

Distinguish trust anchors from intermediates, inventory dependencies, verify new roots via independent channels, migrate in phases, test multiple paths, and remove old CAs only with proper evidence. For compromise incidents, prioritize revocation and removing dangerous trust rather than preserving compatibility. Managing changes with owners, versioning, monitoring, and audit trails keeps the PKI operational while preserving clear trust boundaries.
