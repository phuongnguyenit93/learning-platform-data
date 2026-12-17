# Handling Compromised Keys, Missing Evidence, or Mismatched Provenance

Signatures and provenance protect pipelines only when systems can trust issuing identities, signing keys, statement contents, and the link between statements and artifacts. When a private key leaks, a certificate is revoked, an attestation goes missing, or provenance claims conflict with CI/registry data, the pipeline lacks sufficient grounds to automatically release artifacts. Continuing to deploy because a signature "still verifies" can push unverified packages into production; immediately deleting keys or artifacts can destroy evidence needed for investigation.

Within **DEVSECOPS_PIPELINE_SECURITY**, establish a dedicated incident response procedure for signing identities and build evidence. The procedure must halt promotion/deployment, isolate affected artifacts, scope affected time windows and privileges, revoke or replace keys, cross-check evidence across independent systems, rebuild artifacts from trusted builders when needed, and resume publishing only once verifiers accept new digests and provenance. Rotating keys does not automatically render historical signatures trustworthy or untrustworthy; each artifact must be evaluated by timestamp, origin, and remaining evidence.

## 1. Distinguishing Three Different Incident Types

Not all verification failures share the same root cause or severity. Classify incidents before selecting responses.

| Scenario | Indicators | Security Meaning |
|---|---|---|
| Compromised key or signing identity | Private key appears outside protected zones, anomalous signing requests, stolen signer tokens | Unauthorized actors may craft seemingly valid signatures or attestations |
| Missing evidence | Absent mandatory provenance, signature, SBOM, scan results, or approval records | Release criteria cannot be proven; insufficient alone to conclude artifact compromise |
| Mismatched provenance | Digest, commit, workflow, builder, signer, or materials conflict with independent data | May indicate process bugs, misconfiguration, unintended changes, or tampering |

This classification avoids two pitfalls: treating every omission as definitive malware proof, or treating every mismatch as a harmless technical glitch to bypass. For artifacts entering trust gates, missing mandatory evidence must result in rejection or quarantine until resolved.

## 2. Signals That Should Trigger Response Procedures

Incidents can surface via verifiers, signing services, CI providers, registries, cloud audits, or release reviewers. Key signals include:

- Private keys, seeds, signer tokens, or backup keys appearing in logs, workspaces, artifacts, caches, or unauthorized systems.
- Signing services receiving requests from repositories, workflows, branches, events, runners, or environments outside policy.
- One digest signed multiple times by different principals or signing requests outside expected build windows.
- Certificates revoked, keys disabled, or trust roots changed while artifacts continue promoting.
- Attestation subject digests mismatching registry artifacts or deployed digests.
- Provenance listing commits, workflow revisions, builder IDs, or materials conflicting with the CI control plane.
- SBOMs or scan results referencing different digests, outdated policy versions, or implausible timestamps.
- Signatures verifying cleanly while signer identities are unauthorized for that release type or environment.
- Transparency/audit logs missing events, carrying anomalous timestamps, or failing to link to runs/jobs.
- Published artifacts lacking corresponding provenance evidence.

Never rely on a single alert. Capture detection source, timestamp, artifact digest, key/certificate ID, signer identity, run ID, and involved systems for cross-investigation.

## 3. Immediate Actions: Halt Releases and Limit Blast Radius

Upon reasonable suspicion regarding signing keys or provenance:

1. Pause promotion, publishing, and deployment for affected artifacts, signers, or pipelines.
2. Quarantine involved artifacts; block consumers from automatically pulling or deploying them.
3. Disable signing identities or block new signing requests if key exposure or principal takeover is indicated.
4. Isolate involved runners/workflows and stop them from receiving new privileged jobs.
5. Preserve signatures, attestations, certificate chains, audit logs, artifacts, and metadata required for investigation.
6. Identify packages, images, releases, and environments that consumed that signer or builder.
7. Notify service owners, security/incident response, and release managers per organizational procedures.

If only a single evidence record went missing due to storage downtime, revoking every key is not automatically necessary. Nevertheless, artifacts must not pass mandatory gates until reliable evidence is recovered or checks are rerun. If private key exposure is indicated, prioritize containment and credential revocation even before enumerating every unauthorized signature.

## 4. Handling Exposed Private Keys or Signing Credentials

The goal is stopping unauthorized signing, scoping potentially impacted signatures, and establishing a verifiable new identity.

### 4.1. Contain and Revoke

- Disable keys or certificates inside KMS/HSM/signing services via emergency procedures.
- Revoke certificates or update trust policies so verifiers reject affected signers within the identified scope.
- Revoke tokens/sessions of workloads that may have accessed the signing service.
- Remove or lock key copies across secret managers, runners, backups, and deployment systems; deleting copies is cleanup, not a substitute for revocation.
- Audit IAM/API permissions governing key creation, export, signing requests, and policy edits.
- Block old signer identities from release workflows.

Even when keys reside inside HSM/KMS and cannot be exported, investigate potential principal abuse calling the signing API. Preventing private key reads does not stop an authorized caller from arbitrarily invoking the service. Revoking signing API access and associated identities matters just as much as disabling keys.

### 4.2. Provision and Deploy New Identities

1. Generate new keys/certificates inside approved secure boundaries.
2. Verify public keys, certificate chains, issuers, subjects, and policies.
3. Update signing services to accept strictly authorized workload identities.
4. Update verifier trust policies through change-control workflows.
5. Sign a non-sensitive test artifact and verify end-to-end.
6. Confirm old jobs or suspect runners cannot request signatures under the new identity.
7. Re-enable releases progressively by trust tier once evidence and audits function properly.

Never leave old and new keys mutually accepted indefinitely. If a transition window is needed, define exact artifact types, signers, timeframes, and allowed conditions; log expiration dates and approvers.

## 5. Scoping the Exposure Window and Potentially Affected Artifacts

Discovery time cannot serve as the incident start time. Keys may have been compromised earlier. Determine the window from the last time evidence confirmed the key/identity was intact until revocation.

Collect:

- Key IDs, certificate serials, issuers, subjects, statuses, and revocation timestamps.
- Audit events for key creation, reads, exports, rotations, disablements, or policy edits.
- Signing requests over time, principals, source IPs, runners, run IDs, and digests.
- Transparency logs or timestamp records if available.
- Corresponding CI runs/jobs and workflow revisions.
- Registry publish, retag, delete, and download events.
- Deployment events recording actual digests per environment.
- Backups, replicas, secret versions, and runner images that may have held credentials.

Compile all artifacts signed by involved keys/identities within the suspect window. Classify statuses: independently verified, requires deeper investigation, unverifiable, or suspected unauthorized signing. Never assume every artifact in the window is malicious; nor automatically trust artifacts solely because timestamps precede discovery.

### 5.1. Evaluating Historical Signatures

Expired certificates or revoked keys do not by themselves answer whether an older signature was valid at signing time. Examine:

- Are there trusted timestamps or transparency entries proving the signature existed at a specific time?
- Did that timestamp precede the suspected key-exposure window?
- Was the certificate/key revoked for compromise with retroactive effect under policy, or merely retired from a cutoff time?
- Does evidence verify valid signer identity and workflow for that artifact?
- Does the current artifact digest match the signed subject?
- Does retention policy permit verifying historical signatures post-rotation?

If trustworthy conditions at signing time cannot be proven, do not rely solely on that signature to keep distributing the artifact. Rebuilding and re-signing from verified source using a new identity may be necessary.

## 6. Handling Missing Provenance or Evidence

Evidence can go missing due to upload errors, short retention, service outages, workflow misconfigurations, or producers skipping statement generation. Missing evidence does not prove artifact tampering, yet undermines proving origin.

Procedure:

1. Identify which evidence types are missing and which gates require them.
2. Inspect CI providers, registries, scanners, signing services, and evidence stores for corresponding independent records.
3. Verify current artifact digests and hold artifacts in quarantine during investigation.
4. If evidence can be reconstructed from trusted sources, regenerate statements including provenance of the recovery process and data sources.
5. Never fabricate retroactive claims from memory or artifact-self-declared metadata.
6. When sufficient evidence cannot be recovered, rebuild from reviewed source on trusted builders and rerun security gates.
7. Document root cause of the omission, owner, decision, and retention/telemetry fixes.

Post-incident reconstructed reports must never masquerade as build-time attestations. Clearly distinguish original evidence, recovered evidence, and subsequent re-verification results.

## 7. Handling Mismatched Provenance

Discrepancies can stem from non-reproducible builds, misconfigurations, artifact tampering, metadata pulled from untrusted sources, or spoofing. Compare claim by claim rather than reporting merely "provenance invalid".

| Mismatched Claim | Sources to Cross-Check | Investigation Focus |
|---|---|---|
| Subject digest | Package files, registry manifests, deployment digests | Check repackaging, overwrites, copies, or wrong artifact selection |
| Source commit | CI checkout events, source provider commit APIs | Check mutable refs, wrong SHA checkouts, or altered source |
| Workflow revision | CI control plane, workflow files, and action pins | Check modified workflows, divergent action revisions, or forged metadata |
| Builder identity | Runner managers, instance identities, build services | Check runner pools, images, and machine identities |
| Materials/dependencies | Lockfiles, registry digests, package manager logs | Check dependency drift, mirrors, or poisoned caches |
| Invocation/parameters | CI job logs, command records, build configs | Check unexpected build flags, scripts, or processing steps |
| Timestamps | CI, registries, signers, and transparency logs | Check clock skew, stale data, or timestamp edits |
| Scans/approvals | Scanner services, policy versions, environment audits | Check scans on wrong digests, stale results, or missing approvals |

Never edit original statements to force matching fields. Preserve originals and open incident records. If discrepancies stem solely from mapping or metadata-sync bugs, prove it via independent sources and issue corrective evidence linked to the prior statement.

## 8. Quarantine and Artifact Disposition Decisions

Artifacts with missing or mismatched evidence must be blocked from automated release paths. Enforce quarantine at the registry/deployment layer rather than merely adding dashboard labels.

A quarantine record should contain:

- Artifact coordinates and digest.
- Associated signer/key/certificate IDs.
- Producer repository, commit, workflow, run/job, and builder.
- Quarantine rationale and mismatched claims.
- Timestamp, actor, and incident/reference ID.
- Consumers or environments that pulled/deployed the artifact.
- Investigation status and criteria to lift quarantine.

Only authorized roles may lift quarantine. Never allow producer jobs to move artifacts into trusted zones or edit metadata to clear alerts. If the artifact is already deployed, record running digests and evaluate rollback/redeployment per incident procedures.

## 9. Rebuilding Artifacts from Trusted Sources

When older artifacts cannot be verified, rebuild from accepted source and materials. Rebuild workflows should:

1. Select a reviewed commit SHA and verify the source repository.
2. Verify workflow revisions, actions/plugins, and build definitions.
3. Use ephemeral runners or clean builders from images with verified provenance.
4. Restore dependencies from authorized registries and verify lockfiles/hashes.
5. Never reuse caches or workspaces from suspect runners; if using caches, verify producers and digests.
6. Rebuild, produce final packages, and compute fresh digests.
7. Scan final artifacts, generate SBOMs and provenance for the new digests.
8. Sign using the new verified identity.
9. Verify signatures, subjects, signer policies, and independent evidence.
10. Promote new artifacts; mark old artifacts explicitly as superseded or quarantined.

Do not try to reuse old version strings if doing so risks confusing consumers. Use release metadata indicating replacement builds, log old/new digests, and issue notifications per organizational change/release procedures.

## 10. If Artifacts Were Already Published or Deployed

Response scope expands beyond the pipeline once artifacts reach public registries, mirrors, customers, or production.

- Block further downloads or promotions if registries support quarantine/disablement.
- Identify distributed package/image digests, which tags pointed to them, and replicated mirrors.
- Identify which deployments currently run affected digests.
- Evaluate rolling back to previously verified artifacts.
- If no trustworthy prior artifact exists, rebuild and release replacements from clean builders.
- Revoke application credentials or signing/deployment credentials if exposure is possible.
- Audit post-deployment activity across cloud, cluster, registry, and application logs.
- Log notification timestamps, recipients, and decisions per incident communication protocols.

Never immediately purge all copies if forensic evidence or download tracking is needed. Manage distribution disablement, preserve forensic evidence, and honor retention per incident response guidance.

## 11. Preventing Key and Provenance Incidents

Preventive controls:

- Keep private keys inside HSM/KMS or signing services; avoid raw keys on runners.
- Use short-lived workload identities and trust policies restricting repository, workflow, ref, event, and environment.
- Separate artifact creation, signing requests, promotion approvals, and deployment permissions.
- Audit signing requests by principal, digest, run ID, and policy.
- Maintain explicit key IDs/versions and rotation schedules; test revocation before emergencies.
- Restrict key exports, backups, and administrative privileges; control recovery operations.
- Bind attestations to final digests and store evidence in independent systems.
- Cross-check provenance against CI control planes, registries, scanners, and deployment records.
- Retain audits/attestations long enough for investigation and historical verification.
- Drill key compromise, missing evidence, and provenance mismatch scenarios.

### 11.1. Separation of Duties Inside Signing Services

Signing services should authenticate workload identity and policy per request. A job may hold permission to sign one statement type with a subject digest from its own run, yet must never arbitrarily sign for other repositories or release environments.

Separate at least:

- Permission to provision/rotate keys.
- Permission to invoke signing APIs.
- Permission to edit trust policies.
- Permission to verify and approve artifacts.
- Permission to publish/promote.

Each privilege requires distinct owners, scopes, and audits. Key administrators should not implicitly hold production deployment rights; artifact-producing jobs should never self-approve their own provenance.

## 12. Example Runbook for Suspected Signing Key Compromise

The following serves as an operational skeleton; replace system names and accountable owners per your actual environment:

~~~text
TRIGGER:
  Secret/key exposure, unexpected signing request, or signer identity anomaly.

CONTAIN:
  1. Pause release and deployment gates for the affected signer.
  2. Disable the signing identity/key at the signing service.
  3. Revoke workload sessions and block new token exchange where required.
  4. Quarantine artifacts signed in the suspected exposure window.

PRESERVE:
  1. Export signing audit events and key/certificate metadata.
  2. Preserve CI, registry, transparency and deployment records.
  3. Record artifact digests, run IDs, principals and timestamps.

INVESTIGATE:
  1. Establish the last known-good time and suspected compromise window.
  2. Inventory signatures and artifacts from the affected identity.
  3. Compare provenance claims with independent control-plane records.
  4. Identify consumers and deployments of affected digests.

RECOVER:
  1. Provision a new key/identity and restrictive signing policy.
  2. Rebuild affected artifacts on a verified builder if evidence is insufficient.
  3. Re-scan, create new provenance, sign and verify final digests.
  4. Resume promotion gradually after approval.
~~~

Runbooks must name who holds authority to halt releases, who can revoke keys, where evidence is stored, emergency communication channels, and recovery criteria. Never let a single individual or suspect runner hold exclusive containment and recovery authority.

## 13. Criteria for Resuming Releases

Do not re-enable releases merely because a new key was provisioned. Criteria should include:

- Old keys/identities are disabled or policy-blocked per incident scope.
- Relevant credentials/sessions are revoked or covered by approved mitigations.
- Runners/builders and signing services are verified or rebuilt.
- Affected artifacts are inventoried, quarantined, or rebuilt.
- Provenance and signatures for new artifacts match digests, sources, workflows, and builders.
- Scans/SBOMs/security gates reference exact new final digests.
- Registries and deployment records reflect exact promoted artifacts.
- Audit logs and evidence stores operate with protected edit/delete permissions.
- Incident owners and release approvers sign off on resumption per policy.

Resume progressively across trust tiers while closely monitoring signing requests, publish events, and deployments early on. If fresh discrepancies appear, return to quarantine rather than loosening policies to avoid disruption.

## 14. Checklist for Compromised Keys or Mismatched Provenance

- [ ] Releases/promotions/deployments are halted within the scope of affected signers or artifacts.
- [ ] Artifacts are quarantined by digest and blocked from routine consumer access.
- [ ] At-risk signing keys, certificates, workload identities, and sessions are revoked/disabled at authoritative points.
- [ ] Audit records for signing requests, key access, CI, registries, cloud, and deployments are preserved.
- [ ] Suspect exposure window and list of signed artifacts are established.
- [ ] Historical signatures are evaluated via timestamps, transparency records, revocation status, and trust policies.
- [ ] Missing evidence is distinguished from conflicting evidence; no unsubstantiated retroactive claims are created.
- [ ] Provenance is cross-checked across digest, source, workflow, builder, materials, and invocation.
- [ ] Unverifiable artifacts are rebuilt from trusted source/materials and builders.
- [ ] New keys/identities carry tight policies and undergo end-to-end testing.
- [ ] SBOMs, scan results, provenance, and signatures bind to new final digests.
- [ ] Published/deployed artifacts and affected consumers/mirrors are reviewed.
- [ ] Releases resume only once technical conditions, evidence, and approvals all pass.
- [ ] Incident records capture owners, timelines, decisions, and preventive actions.

## Conclusion

Exposed signing keys, missing evidence, and mismatched provenance all undermine artifact trust, yet require classification and investigation by root cause. When suspecting signer compromise, halt releases, quarantine artifacts, revoke identities/credentials, and preserve audit evidence. When evidence is missing or conflicting, cross-check independent CI, registry, scanner, and deployment records; never fabricate retroactive claims or edit statements to force consistency. If artifacts cannot be verified, rebuild from trusted source and builders to generate fresh digests, SBOMs, provenance, and signatures. Resume promotion/deployment only once verifiers confirm exact subjects, signer policies, and all mandatory security gates.
