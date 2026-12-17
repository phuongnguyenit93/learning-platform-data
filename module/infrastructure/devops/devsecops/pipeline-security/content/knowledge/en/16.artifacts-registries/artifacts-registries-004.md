# Separating Test Output Storage from Trusted Release Storage

Pipelines typically generate many types of outputs: test logs, coverage reports, test packages, container images, intermediate binaries, SBOMs, provenance, and release artifacts. These outputs do not carry the same level of trust. Artifacts from pull requests or test jobs may be produced by unreviewed code, unapproved dependencies, or lower-privilege runners. If they are stored in the same area as release packages and can overwrite tags, alter contents, or be consumed directly by release jobs, an experimental output could cross a trust boundary and become a release.

Within **DEVSECOPS_PIPELINE_SECURITY**, storage areas must be separated by purpose and trust level. The test zone serves to exchange results during verification; the release zone accepts only policy-compliant artifacts verified by digest with valid provenance. Promoting between the two zones must be a controlled step recording producer, consumer, approver/approval, digest, and security gate results. Never treat successful pipeline generation of an artifact as sufficient proof for release.

## 1. Why Separate Test Zones from Release Zones?

A test job may execute contributor-proposed code, install new dependencies, or generate arbitrary files. That job may need to upload logs, test reports, or packages for reviewers to inspect. While valid, this does not mean the job needs write access to the official registry or package namespace trusted by production systems.

When storage and permissions are shared, common risks include:

- A pull request job can overwrite a tag or version used by a release job.
- Test artifacts share names with official packages and are accidentally pulled by consumers.
- Release jobs pull artifacts by name or mutable tag without verifying the producer.
- Low-trust jobs can write manifests, checksums, or metadata trusted by privileged jobs.
- Shared upload tokens for testing and release unnecessarily expand write privileges.
- Test zone cache, retention, or cleanup policies can accidentally purge required artifacts or retain sensitive data.
- Users confuse "build succeeded" status with "approved for release" status.

Separating storage zones establishes a clear trust boundary. Test jobs can write data only to designated testing areas. Release jobs operate under separate principals, read verified inputs, and write to the release zone only after mandatory conditions pass.

## 2. Classifying Storage Zones by Trust Level

You do not necessarily need a separate registry product for each artifact class. Boundaries can be enforced via separate projects, repositories, namespaces, buckets, storage accounts, registries, ACLs, or policies. What matters is that permissions and policies are enforced by the storage system itself rather than relying merely on workflow naming conventions.

| Zone | Typical Contents | Authorized Producers | Suitable Consumers |
|---|---|---|---|
| Test/PR artifacts | Logs, test reports, coverage, test packages | Test jobs, including jobs from unreviewed code per policy | Reviewers, check jobs, and developers |
| Development artifacts | Builds from reviewed development branches | Protected development workflows | Integration testing, restricted staging |
| Quarantine | Suspicious artifacts, missing provenance, or failed gates | Scanners, importers, or controlled investigation workflows | Security team and investigators |
| Release candidate | Artifacts passing pre-release gates | Protected build/promote workflows | Final verification jobs and approvers |
| Trusted release | Packages/images approved for distribution | Dedicated release identities | Deployments, production consumers, and customers |
| Evidence store | SBOMs, provenance, signatures, scan results, approval records | Authorized builders, scanners, signers, and audit systems | Verifiers, auditors, and deployment policies |

Quarantine is not a substitute for release candidates. It holds artifacts requiring inspection or investigation without exposing them to normal consumers. The evidence store should separate edit/delete permissions from package upload permissions so an artifact-producing job cannot alter its own verification evidence.

## 3. Enforcing Boundaries with Real Permissions

A namespace named `test` or `release` provides no isolation if the same token can write to both. Use separate identities and ACLs per role:

- Test jobs have upload access only to the test namespace of their corresponding repository/project.
- Pull request jobs have no write access to official release repositories or package namespaces.
- Protected builders write only to controlled build zones.
- The promotion service reads source artifacts and writes destination artifacts per policy without receiving registry-wide admin rights.
- Release jobs publish only verified digests and have write access only to the exact package/repository.
- Deployment identities only read released artifacts; they cannot alter package contents.
- Registry administrators and retention administrators are separate roles with proper auditing and approvals.

Prefer short-lived tokens or per-job workload identities. Test upload credentials should never be reused for releases. If a registry only supports broadly scoped credentials, place a proxy/gateway in front or split projects/registry accounts to enforce separate permissions. Do not treat hiding a token in a secret store as isolation if an untrusted job can still read that token.

### 3.1. Least-Privilege Permission Matrix

| Principal | Test Zone | Quarantine | Release Candidate | Trusted Release |
|---|---|---|---|---|
| PR/test job | Write within assigned namespace | No | No | No |
| Protected build job | Read if needed | No | Write candidates per policy | No |
| Scanner/verifier | Read | Write results/quarantine per role | Read | Read metadata |
| Promotion service | Read | Read if investigation required | Read/write per policy | Write exact package |
| Release job | No write needed | No | Read approved digests | Write release |
| Deployment job | No | No | No or read-only | Read by digest |
| Registry administrator | Scoped admin | Scoped admin | Scoped admin | Scoped admin |

Never grant every permission simply because one job performs multiple steps. If a workflow needs to test, sign, and publish, split it into separate jobs or service principals so each step holds only the permissions it requires.

## 4. Never Use Filenames or Mutable Tags as Proof of Origin

Artifact names like `app.zip`, `latest`, `main`, `release`, or `build-123` can be reused, overwritten, or repointed to different content. They are useful for lookup but insufficient to identify exact content.

When moving artifacts between zones, carry along:

- Cryptographic content digest (e.g., SHA-256 or registry-native digest format).
- Repository/project and package coordinates.
- Source commit SHA and workflow revision.
- Producer run ID, job ID, and builder identity.
- Creation timestamp, platform/toolchain, and dependency materials.
- SBOM, provenance, signatures, and security gate results referencing the exact digest.

Consumers must fetch artifacts by digest or immutable version, then verify the actual digest. If pulling only by a mutable tag, the tag may have shifted to a different artifact after gates passed.

For OCI registries, use the image digest of the manifest or index to be deployed. For packages/archives, hash the final file. A digest does not prove an artifact is safe; it only identifies the content. Combine digests with provenance, signatures, and policy.

## 5. Promotion Is a Security Decision

Promotion transitions an artifact from a lower-trust zone to a higher-trust zone. It must not be a plain file copy. Promotion must verify conditions and create an audit record proving why the artifact was accepted.

A promotion workflow may include:

1. Identify the source artifact by repository, package coordinates, and digest.
2. Verify the producer workflow, source commit, builder identity, and run/job metadata.
3. Verify provenance and signatures against trust policy.
4. Check SBOM, vulnerability results, malware scans, secret scans, and mandatory security gates.
5. Confirm the final artifact matches the exact digest inspected by the gates.
6. Verify approvals, branch/tag protections, environment, and change records per policy.
7. Copy or promote the exact content to the target zone without rebuilding or altering bytes outside declared processes.
8. Recompute/read back the digest in the target zone and compare it against the source digest.
9. Write a promotion record containing actor/service principal, timestamp, source/target digests, gate results, and approval reference.

If promotion must convert formats or repackage, the converted artifact is a new object. Compute a new digest, generate provenance authorizing the transformation, rerun appropriate gates, and verify the destination object before marking it trusted.

### 5.1. Promotion Flow

~~~mermaid
flowchart TD
    A["PR/test job"] --> B["Test artifact zone"]
    B --> C["Verify producer and digest"]
    C --> D["Security gates: scan, SBOM, provenance"]
    D --> E{"Policy and approval passed?"}
    E -->|No| F["Keep in test/quarantine"]
    E -->|Yes| G["Promotion service"]
    G --> H["Trusted release registry"]
    H --> I["Read back and verify digest"]
    I --> J["Release/deploy by digest"]
~~~

The transition from the test zone to the release zone may occur only via an authorized promotion service or workflow. Never let a test job select a package and write directly into the release namespace.

## 6. Separating Test Pipelines from Release Pipelines

Separation can be implemented using distinct workflows, jobs, runner groups, or repositories depending on the platform. The objective is that unaccepted code cannot impact release credentials or storage.

**Test workflows** typically:

- Run on pull requests or development branches.
- Have read access to source and write access to test reports in an isolated namespace.
- Hold no publish tokens, signing keys, or production credentials.
- Use ephemeral runners and test data.
- Upload results with clear producer metadata.

**Release workflows** typically:

- Run only on protected sources/refs and reviewed workflows.
- Use protected runners or builders with controlled configurations.
- Receive artifacts by digest from accepted producers.
- Verify provenance, signatures, SBOMs, and security gates.
- Require approvals/environment protections where mandated by policy.
- Use dedicated credentials to promote/publish to exact namespaces.

Never rely solely on `if` conditions inside YAML to protect releases. Enforce branch protection, workflow edit permissions, environment protection, runner group policies, and registry ACLs. If a contributor can modify the release workflow or swap a trusted action, in-file conditions can be bypassed.

## 7. Example Namespace Separation in a Pipeline

The YAML below is pseudocode illustrating boundaries. Action names, permissions, and inputs must be mapped to your real CI provider/registry; ACLs must be enforced at the registry or storage layer.

~~~yaml
jobs:
  test:
    permissions:
      contents: read
    steps:
      - name: Run tests
        run: ./ci/test.sh
      - name: Upload test result
        uses: organization/ci/upload-test-artifact@<reviewed-full-commit-SHA>
        with:
          destination: test-zone/repository-123

  verify-release-candidate:
    needs: test
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Fetch protected build by digest
        uses: organization/ci/fetch-artifact@<reviewed-full-commit-SHA>
        with:
          source-digest: <approved-source-digest>
      - name: Verify provenance and security gates
        run: ./ci/verify-release-candidate.sh

  promote:
    needs: verify-release-candidate
    environment: production-release
    permissions:
      id-token: write
    steps:
      - name: Promote verified digest
        run: ./ci/promote-by-digest.sh
~~~

This example does not by itself prove `source-digest` validity or enforce registry permissions. In a real implementation, the promotion service must obtain the digest from verified metadata, authenticate workload identity, evaluate policy independently, and record audits. Never accept a digest supplied arbitrarily by a pull request input as a trusted input.

## 8. Controlling Content Uploaded to the Test Zone

The test zone can still receive malicious code, accidentally uploaded secrets, or malformed archives. Therefore, control both upload and download paths:

- Limit file sizes, file types, file counts, and retention lifetimes.
- Block uploading credentials, private keys, tokens, or configuration files containing secrets.
- Scan files/archives in a sandbox before consumers open or extract them.
- Block path traversal, dangerous symlinks, archive bombs, and colliding filenames that may cause confusion.
- Namespace uploads by repository/project and run ID.
- Record producer identity, commit, workflow revision, digest, and timestamp.
- Never allow consumers to automatically execute artifacts simply because download succeeded.
- Enforce short retention on logs/test outputs and policy-driven data deletion procedures.

If test artifacts must be downloaded by reviewers, clearly indicate their unreleased status and producer origin. Avoid naming or tagging patterns that make users mistake them for official packages.

## 9. Registries and Package Namespaces Must Prevent Overwriting

The official registry should enforce the following properties:

- Immutable package/release versions after publishing, or overwriting permitted only through controlled processes.
- Push permissions scoped by repository, package namespace, and environment.
- Delete/retag permissions separated from normal publish permissions.
- Mutable tags never used as the sole identifier in deployments.
- Internal package namespaces protected against dependency confusion and package name collisions.
- Audit logs recording principal, package coordinates, digest, tag, timestamp, and action.
- Replication/mirroring preserving digests and provenance while recording origin.

If the registry supports immutable tags or immutable versions, enable them for the release zone. Otherwise, use policy or a release service to block overwrites while consumers always verify digests. Package deletion must also be controlled since it can break reproducibility or investigations.

## 10. Quarantining Artifacts Lacking Evidence or Showing Anomalies

Not every policy-failing artifact should be deleted immediately. Quarantine lets you retain content for analysis while blocking release pipelines or deployments from consuming it.

Reasons to quarantine:

- Missing provenance or builder identity not on the allowlist.
- Digest mismatch across producer, storage, and consumer.
- Invalid signature, untrusted signer, or wrong subject digest.
- Scans detecting malware, secrets, or vulnerabilities above policy thresholds.
- Artifact produced by an unauthorized workflow/ref/event.
- Package containing unlisted files or anomalous archive structures.
- Evidence that the artifact was written by an incorrect principal.

Quarantine entries require an owner, reason, timestamp, digest, producer, check results, and review deadline. Only authorized people/roles may release an item from quarantine. Never let ordinary jobs clear quarantine status or copy objects directly into the release zone.

## 11. Differing Retention and Cleanup Policies Across Zones

Test artifacts typically have short lifecycles; release artifacts and evidence must be retained longer for operations, auditing, and rollback capabilities.

| Zone | Policy-Suggested Retention | Required Controls |
|---|---|---|
| Test/PR artifacts | Short, tied to run or pull request | Automatic expiration, quota limits, and access control |
| Development artifacts | Per test/staging needs | Clean up by branch/release lifecycle; must not affect releases |
| Quarantine | Long enough to investigate and decide | Legal/security hold, access auditing, and approved deletion |
| Release artifacts | Per support, rollback, and compliance policy | Immutable versions/digests, backups, and restricted delete rights |
| Evidence | Duration required to prove release/deployment | Centralized storage, integrity protection, and digest binding |

Never apply a single retention rule across all namespaces. Purging test artifacts must not accidentally remove release packages; cache cleanup must not purge release evidence; quarantine holds must stop lifecycle jobs from deleting objects before investigations conclude.

## 12. Verifying Integrity After Copy or Replication

Copying across registries, projects, or regions may alter metadata, manifests, or digests depending on format and tooling. After promotion/replication:

1. Retrieve the digest from the verified source.
2. Execute copy/promote using a content-preserving mechanism.
3. Retrieve the digest from the target zone.
4. Compare source and target digests for the matching object type.
5. Verify signatures and provenance in the target zone.
6. Record the promotion/replication event and executing principal.

For OCI images, the manifest/index digest is the content identifier; tags are mere references. For other package formats, hash the final file. If a registry converts representations, record the source/target relationship and generate evidence for the new object; never assume digests must match if formats changed.

Deployments should pull images/packages by approved digest. If tags must be used, policy should verify immediately before deployment that the tag points to the approved digest, and record the actual digest in the deployment record.

## 13. Audit Trail for Upload, Promotion, and Release

Every action modifying a storage zone must be traceable. Audit records should contain:

- Actor or service principal.
- Source/destination repository/project and namespace.
- Run ID, attempt, job ID, and workflow revision.
- Source commit SHA and builder identity.
- Package coordinates, version, tag, and digest.
- SBOM/provenance/signature references.
- Security gate results and policy version.
- Approval/environment reference when applicable.
- Action: upload, copy, promote, retag, delete, or quarantine.
- Timestamp, request ID, and outcome.

Logs must be shipped to an independent system that runners cannot modify or delete. Never store raw tokens or secrets in audit records. Separate package upload permissions from permissions to edit audit evidence and retention policies.

## 14. Detecting Boundary Violations Between Test and Release

Monitor for the following signals:

- A pull request/test job principal attempting to write to the release namespace.
- A release package produced by a workflow or runner not on the allowlist.
- An official version/tag overwritten or retagged outside the release workflow.
- An artifact promoted without digest, provenance, signature, or scan results.
- Target zone digest differing from source digest without a declared transformation.
- A release job pulling artifacts by name/tag instead of digest.
- A test artifact containing secrets, unlisted files, or anomalous executables.
- A quarantined artifact accessed, deleted, or promoted out of process.
- Audit logs missing run ID, producer identity, or actor for a publish action.

When triggered, block promotion, preserve artifacts and evidence for investigation, revoke credentials of at-risk principals, and check all consumers that downloaded the artifact. If a package reached production, identify the exact deployed digest and initiate appropriate incident response/release rollback procedures.

## 15. Separating Test and Release Storage Checklist

- [ ] Clear namespace or storage boundaries exist across test, development, quarantine, release candidate, trusted release, and evidence zones.
- [ ] ACLs are enforced at the registry/storage layer; namespace names are not the sole control.
- [ ] Untrusted jobs have write access only to dedicated test zones.
- [ ] Test and release credentials are separated; release uses a dedicated identity, narrow scope, and appropriate TTL.
- [ ] Artifacts are identified by digest, not merely by name or mutable tag.
- [ ] Promotion verifies producer, source, builder, provenance, signatures, and security gates.
- [ ] Copy/repackage is treated as a transformation requiring re-verification; target digests are verified.
- [ ] Release jobs do not rebuild or arbitrarily pick artifacts past the gate.
- [ ] Release registries enforce immutable versions/tags or overwrite blocking.
- [ ] Test artifacts are scanned and never auto-executed upon download.
- [ ] Quarantine has an owner, justification, auditing, and release-approval workflow.
- [ ] Separate retention policies exist for test, quarantine, release, and evidence.
- [ ] Audit logs link actor, run/job, source SHA, digest, and registry actions.
- [ ] Deployments reference exact verified and approved digests.

## Conclusion

Separating test output storage from trusted release storage prevents unreviewed code or low-privilege jobs from altering packages consumed by production. Boundaries must be enforced with real namespaces, identities, and ACLs; test jobs have no write access to release zones, while release jobs promote artifacts strictly by digest after verifying producer, provenance, signatures, SBOM, and security gates. Every copy, repackaging, or content modification must be treated as creating a new artifact requiring re-verification. When test zones, quarantine, release stores, and evidence stores maintain separate retention, auditing, and permissions, the pipeline supports rapid feedback while preserving release provenance and integrity.
