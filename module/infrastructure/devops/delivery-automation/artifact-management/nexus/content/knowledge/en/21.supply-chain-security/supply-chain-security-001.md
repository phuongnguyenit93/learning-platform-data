# Determining Trust Levels of Artifact Sources and Publishing Accounts

> **Chapter:** Supply Chain  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Evaluating artifact sources, publisher identities, and artifact flow in Sonatype Nexus Repository; designing trust policies for hosted/proxy/group, CI/CD, signatures, provenance, digests, permissions, approvals, and incident response.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between the trustworthiness of an artifact source, publisher identity, and byte integrity.
2. Identify direct and indirect sources through hosted, proxy, and group repositories.
3. Evaluate publishers based on identity, permissions, pipeline, source revision, and build evidence.
4. Verify artifacts using digests, signatures, provenance, and SBOM according to policy.
5. Design trust boundaries between upstream, CI candidate, hosted release, and consumer.
6. Restrict publishing accounts using roles, tokens, repository scope, and approvals.
7. Prevent dependency confusion, namespace collision, tag overwrite, and artifact substitution.
8. Record trust decisions and respond when a publisher, token, upstream, or artifact is suspected of compromise.

**Principle:** an artifact is trustworthy only when its source, publisher, creation process, and content all have appropriate evidence. Successful repository storage only proves that Nexus received the bytes; it does not prove that the bytes are safe or were produced by the right organization.

## 2. Three Questions When Evaluating an Artifact

When receiving a package, image, chart, or file from Nexus, answer three independent questions:

| Question | What to Verify | Typical Evidence |
|---|---|---|
| Where did the artifact come from? | Repository, upstream, namespace, path, and distribution history | Repository configuration, proxy remote URL, component path, audit/log |
| Who published it? | User/service account, pipeline, identity, and permissions at upload time | Publisher identity, token owner, CI run, approval, audit event |
| Is the content accurate and intact? | Bytes, version, source revision, and build process | Digest/checksum, signature, provenance, SBOM, test/scan result |

Do not use one piece of evidence as a substitute for all others. TLS protects the transport channel to the endpoint; it does not prove that the uploader was authorized to release the package. A digest identifies bytes; it does not prove who created the bytes. A signature proves that an identity signed the content with a verified key; it does not by itself prove that the code or build process is safe.

```mermaid
flowchart TD
  A["Artifact requested"] --> B["Source and repository"]
  B --> C["Publisher identity"]
  C --> D["Build provenance"]
  D --> E["Digest and signature"]
  E --> F["SBOM, scan, and policy"]
  F --> G{"Sufficient evidence and policy passed?"}
  G -->|Yes| H["Approve and promote"]
  G -->|No| I["Quarantine / reject / investigate"]
  H --> J["Consumer deploys exact digest"]
```

## 3. Mapping Artifact Sources in Nexus

Nexus can store artifacts published by the organization and proxy content from upstream. A group creates a unified read endpoint spanning multiple members. This is convenient for clients, but consumers need to know where the content actually originates.

### 3.1. Hosted Repository

Hosted is where the organization publishes artifacts:
- Internal Maven/npm packages.
- Docker/OCI images built by CI.
- Helm charts released by the platform team.
- Raw binaries, documentation, checksums, and release bundles.

Hosted indicates where bytes are stored, but it does not automatically verify the source commit or whether the publisher had valid authorization. For hosted releases, link the upload event with the service account, pipeline run, approval, and digest.

### 3.2. Proxy Repository

Proxy fetches artifacts from a remote repository and caches them:
- The remote URL defines the trusted upstream.
- Upstream credentials determine whether Nexus can access private sources.
- Cache age and negative cache affect when revalidation occurs.
- Upstream can change content under the same name/version if there is no immutability policy.

A proxy does not automatically make an upstream a trusted source simply because caching succeeded. Evaluate the upstream owner, TLS, namespace, signing/provenance, release process, and how compromises at the source are handled.

### 3.3. Group Repository

A group provides consumers with a single URL to read multiple hosted/proxy members. When the same name/path/version exists in multiple members, the order and format-specific rules can affect the result. A consumer looking only at the group URL may not realize whether an artifact came from an internal hosted repository or an upstream proxy.

Therefore:
- Document the group member order.
- Use separate namespaces for internal and vendor packages.
- Do not let private package names collide with uncontrolled public namespaces.
- Verify the source component/repository during investigations.
- Only add members to a production group after review.

### 3.4. Source Mapping and Trust Levels

| Source | Primary Risk | Required Evidence |
|---|---|---|
| Hosted release published by internal CI | Compromised CI or credentials | Pipeline identity, approval, provenance, signature |
| Hosted manually uploaded by user | Wrong person, lack of review, non-reproducible | Owner, ticket/change, checksum, approval |
| Public upstream proxy | Hijacked package, spoofed namespace, upstream change | Remote URL, upstream publisher identity, signature/digest |
| Private vendor proxy | Wrong credentials/tenant/endpoint | Vendor account, TLS, token scope, contract/source |
| Group | Member collision or unexpected source | Member order, component origin, policy |
| Manually shared raw file | No package metadata or lineage | Manifest, hash, signature, uploader, and path policy |

Trust levels depend on evidence and intended use. An artifact trustworthy enough for a test environment is not necessarily qualified for production.

## 4. Verifying Publisher Identity

### 4.1. Individual Users and Service Accounts

Separate identities by purpose:
- **Humans:** review, approve, or perform controlled uploads.
- **CI publisher:** pipeline that publishes to a specific hosted repository.
- **CI consumer:** pipeline that only resolves/pulls artifacts.
- **Proxy credential:** used by Nexus to access private upstreams.
- **Repository administrator:** configures repositories, permissions, and members.
- **Security administrator:** manages users, realms, roles, and tokens.

Do not share an admin account for build jobs. Do not use a token with read, add, edit, and delete if the pipeline only needs add. Separate identities help trace upload events and revoke the exact affected credential.

### 4.2. What Should Be Verified About an Account?

| Attribute | Verification Question |
|---|---|
| Owner | Who is accountable for the user/service account? |
| Purpose | Which pipeline or operation does the account serve? |
| Repository scope | Which hosted repositories can it write to? |
| Privileges | Does it have browse/read/add/edit/delete/admin? |
| Credential | Which password/token/realm is used? |
| Lifetime | Does the token have expiration, rotation, and a revocation process? |
| Source network | Which runner/identity does the pipeline execute on? |
| Audit | Are there logs linking the principal to the upload? |

A username resembling a pipeline name is not sufficient proof. Verify the account record, owner, role assignments, token lifecycle, and job identity.

### 4.3. Separating Readers and Publishers

| Account | Recommended Permissions | Permissions Usually Not Needed |
|---|---|---|
| build-resolver | Read on required resolution groups | Add/delete/admin |
| image-publisher | Add on docker-hosted; read if inspecting | Delete/admin |
| maven-publisher | Add on maven-releases | Delete across entire repository |
| docs-publisher | Add on raw-docs | Repository administration |
| repository-admin | Manage repositories per change process | Use as CI credential |

Assign permissions per specific repository. Periodically review role/group memberships and check whether effective permissions are broader than necessary.

## 5. Trust Boundaries Across Release Stages

Do not move an artifact from a new source into production with a single upload. Split the flow into stages with separate policies:

```mermaid
flowchart LR
  U["Upstream / source"] --> P["Proxy or source checkout"]
  P --> C["CI builds candidate"]
  C --> T["Candidate hosted"]
  T --> V["Verify: tests, scan, SBOM, provenance"]
  V --> A{"Approval"}
  A -->|Reject| Q["Quarantine / reject"]
  A -->|Approve| R["Release hosted"]
  R --> G["Consumer group"]
  G --> D["Deploy by digest/version"]
```

### 5.1. Candidate Repository

Candidate holds newly built but unreleased artifacts:
- Only the corresponding CI publisher has add permissions.
- QA/security/release approvers have necessary read permissions.
- Production consumers do not resolve from candidate.
- Artifacts are tagged with build ID and source revision.
- Tags/paths are not reused unless policy allows it.

### 5.2. Release Repository

Release hosted contains only artifacts that passed quality gates:
- Separate promotion publisher identity.
- Promotion requires approval or a policy gate.
- Release versions/paths cannot be overwritten.
- Production consumers read only from approved endpoints.
- Digests and evidence are stored before opening access to consumers.

Nexus repositories do not automatically enforce full separation of duties. Use CI workflows, repository privileges, approval systems, and audits to ensure the artifact creator cannot silently self-approve and release if policy requires two-person control.

### 5.3. Promoting the Exact Same Content

If an artifact is rebuilt after QA, the content may differ even if the source tag/version is identical. Prefer promoting the exact artifact that was tested:

1. Push candidate.
2. Resolve digest/checksum.
3. Test and scan the exact digest.
4. Store approval bound to the digest.
5. Promote/copy via a verified workflow.
6. Read back the release artifact and compare digests.
7. Consumer deploys the approved digest.

For Maven/npm/Helm/Raw, version/path and checksums can be used. For Docker/OCI, record the manifest/index digest and platform digests. Do not assume every format shares the same promotion mechanism or write policy.

## 6. Provenance and Integrity Evidence

### 6.1. Digests and Checksums

Digests or checksums verify that bytes have not changed:
- SHA-256 of archive files.
- OCI manifest/index digest.
- Maven/npm package checksums.
- Hash of Helm chart archives.
- Hashes of Raw files and release manifests.

Compare hashes after readback or via the consumer endpoint. Clearly specify what object is hashed: archive, manifest, image index, or layer. Two different types of digests do not need to match.

A checksum downloaded alongside a file from the same source can be replaced simultaneously. Checksums are useful for detecting transmission/storage errors, but a signature or independent trusted source is required to authenticate the publisher.

### 6.2. Signatures

A signature binds an artifact digest to a signing identity:
- Verify the signature using a trusted public key or trust root.
- Check the signer identity/key ID and key status.
- Verify that the signature subject matches the exact digest of the artifact being consumed.
- Reject signatures from unknown sources or failing policy.
- Maintain a key revocation/rotation and key compromise response process.

A signature does not guarantee an artifact has no vulnerabilities. It provides evidence that a key signed the specified content; policy determines whether that key is trusted for the product/repository/production.

### 6.3. Provenance/Attestation

Provenance describes how an artifact was created:
- Source repository and commit.
- Build platform/builder identity.
- Build invocation/parameters.
- Dependencies/base image.
- Pipeline run and workflow.
- Subject digest.
- Timestamp and signer/issuer.

Consumers verify provenance against policy: whether the source repo is allowed, whether the branch/tag is valid, whether the builder has a trusted identity, whether the workflow is approved, whether any dependencies are banned, and whether the subject digest matches the artifact being installed.

Do not treat the mere existence of provenance JSON as trustworthy evidence without verifying the signature, issuer, subject, and predicate.

### 6.4. SBOM

An SBOM lists software components:
- Package and version.
- Ecosystem/source.
- Dependency relationships.
- License metadata if collected.
- Vulnerability matching context.

An SBOM supports inventory and risk analysis but does not prove the publisher. Bind the SBOM to a specific digest; if the image/package changes, generate or evaluate an SBOM for the new digest.

## 7. Evaluating Upstreams and Proxies

### 7.1. Upstream Allowlist

Maintain a list of reviewed upstreams:
- Canonical HTTPS URL.
- Owner/vendor.
- Allowed formats and namespaces.
- Authentication mechanism.
- TLS trust chain.
- Signing/provenance policy.
- Contact/security advisory channel.
- Cache and retention expectations.

Do not allow users to create proxies to arbitrary URLs if doing so could open paths for SSRF, credential leakage, or uncontrolled artifact downloads.

### 7.2. Namespaces and Dependency Confusion

Dependency confusion occurs when a system resolves a package from an unintended source due to package name, priority, or configuration. For example, a private package `company-auth` is unintentionally resolved from a public registry containing a package with the same name.

Reduce risk:
1. Use dedicated namespaces/scopes for internal packages.
2. Use repository groups with controlled member order.
3. Configure package managers to use the internal registry for private namespaces.
4. Do not mix ambiguous private/public namespaces.
5. Pin versions and lockfiles.
6. Check package origin during resolution.
7. Block unauthorized publishers from publishing into internal namespaces.

For Maven, manage `groupId` and repository policies; for npm, scope registries; for Docker, namespace/path; for Helm, chart name/repository; for Raw, path prefixes. Rules vary by ecosystem.

### 7.3. Cache Controls

Proxy caching improves availability and reduces upstream load, but can retain outdated artifacts:
- Monitor cache age and remote status.
- Negative cache may hold 404 responses for the TTL duration.
- When an upstream is compromised, identify the affected package/version/path and which caches distributed it.
- Invalidation does not revoke bytes already downloaded by consumers.
- Record the remote URL and when the artifact was cached/discovered.

If an upstream changes bytes under the same version, compare digests and check redeploy/immutability policies. Do not automatically accept replacements just because the version string did not change.

## 8. Verification by Artifact Type

| Format | Identifiers to Record | Source/Publisher Checks |
|---|---|---|
| Maven | groupId:artifactId:version, file hash | POM/source, repository origin, signer/provenance if available |
| npm | package name/version, tarball integrity | Scope/registry, lockfile integrity, publisher token |
| Docker/OCI | image reference and manifest/index digest | Registry namespace, publisher, signature/attestation, SBOM |
| Helm | chart name/version, archive hash or OCI digest | Chart source, provenance/signature, dependencies |
| Raw | Path, filename, SHA-256 | Uploader, release manifest, signature, approval |
| Generic ZIP | Version/path, archive hash | Build record, signed manifest, source revision |

There is no single verification command for all formats. Use the appropriate client and integrity mechanisms, while keeping a unified release evidence schema.

### 8.1. Docker/OCI

For images, a tag is a mutable reference name; a digest identifies the manifest or image index. Record registry/repository/tag, index digest if multi-architecture, child manifest digests per platform, publisher identity, pipeline run, signature/provenance/SBOM subject digests, and the digest in deployment/runtime.

Production should pin approved digests instead of relying solely on mutable tags.

### 8.2. Maven and npm

Maven coordinates and npm name/version specify a logical package; they do not prove the package was created by the intended publisher. Use repository origin, POM/package metadata, lockfile integrity, build evidence, and source policies. Separate publisher credentials from read-only credentials.

npm lockfile integrity verifies tarball bytes against the lockfile; lockfiles must be reviewed and protected in source control. Do not automatically update lockfiles from unapproved sources in release pipelines.

### 8.3. Helm and Raw

Helm charts require verifying the chart version, dependencies, package hash, and appropriate provenance/signatures. For OCI charts, distinguish the archive hash from the OCI manifest digest.

Raw files lack automatic package metadata. Use versioned paths, release manifests, SHA-256, and signatures; verify the uploader, approval, and direct/group endpoints. If multiple files belong to a release, the manifest should list the path, size, and hash of each file.

## 9. Publishing Permissions and Separation of Duties

| Role | Permissions | Should Not Have by Default |
|---|---|---|
| Artifact consumer | Browse/read approved groups/repositories | Add/edit/delete |
| CI candidate publisher | Add to candidate hosted | Release approval, admin |
| Release promoter | Read candidate, promote/publish release | User/realm management |
| Repository administrator | Create/edit repositories, members, and config | Used as a build token |
| Security administrator | Manage identities/roles/realms | Routine artifact publishing |
| Cleanup operator | Run authorized cleanup | Broad publishing |

Some processes require two-person approval: one principal builds/publishes the candidate, another approves promotion. If the same token/job can create, approve, and release, separation of duties exists only on paper.

### 9.1. Publisher Review

Before granting publisher access:
- Confirm owner and purpose.
- Bind roles to specific repositories.
- Restrict namespaces/paths if supported.
- Issue dedicated tokens with narrow scope and expiration/rotation.
- Record pipeline identity and runner trust.
- Test uploading to the intended hosted repository; verify denial on other hosted repositories.
- Test that the publisher cannot delete or modify configuration unless required.

### 9.2. Credential Protection

- Store credentials in the CI secret manager.
- Do not store them in source code, Docker images, chart values, Raw artifacts, or build logs.
- Do not use long-lived personal credentials for automation.
- Rotate per policy and after incidents.
- Revoke tokens when a runner/job/user is decommissioned.
- Monitor for off-schedule usage or anomalous networks.
- Do not enable anonymous writes.

If a token is exposed, assume all artifacts published using that token during the exposure window may be affected until investigation concludes.

## 10. Trust Policy: Accept, Quarantine, or Reject

| Condition | Example Decision |
|---|---|
| Repository/namespace allowlist, valid publisher, matching digest and signature, compliant provenance | Accept/Promote |
| Valid source but missing SBOM or approval | Hold/Quarantine to complete evidence |
| Invalid signature or mismatched subject digest | Reject |
| Unauthorized publisher for the repository | Reject and investigate |
| Version/path overwritten outside policy | Quarantine, compare digests, and audit |
| Unknown upstream or compromise alert | Stop consumption, investigate |
| Vulnerabilities exceeding policy threshold | Reject or exception with owner/expiry |
| Provenance shows unauthorized source/builder | Reject |

Do not use arbitrary trust scores without an organization-approved model. Start with hard gates, then add risk scoring when data and accountable owners are in place.

### 10.1. Example Production Policy

An artifact is promoted only when:
1. It comes from the designated candidate hosted repository.
2. The publisher is an allowlisted CI service account.
3. The build run references an approved commit/tag.
4. The digest in the release record matches the digest read from Nexus.
5. Signature/attestation is valid and the signer is trusted.
6. SBOM is generated and scans pass policy.
7. Unit/integration/security tests pass.
8. Approval exists per the release workflow.
9. Path/version does not violate immutable release policy.
10. Evidence is stored per retention/audit requirements.

## 11. Investigating Suspected Source or Publisher Compromise

### 11.1. Warning Signals

- Publisher token used outside normal runners/networks.
- New digest appears under the same version/tag.
- Package metadata/source revision does not match the release record.
- Unknown signer, invalid signature, or revoked key.
- Unexpected changes to proxy remote URL or member order.
- Artifact with a name similar to an internal package.
- Group returns different bytes across time or endpoints.
- Publisher holds unnecessary delete/admin permissions.
- Pipeline run does not exist in the CI system or lacks approval.

### 11.2. Response Procedure

1. **Contain:** disable/revoke suspected credentials; pause publishing/promotion.
2. **Scope:** identify affected user, token, repository, path, version, digest, timestamps, and consumers.
3. **Preserve:** retain audit/request logs, CI runs, repository configs, manifests, signatures, and checksums.
4. **Compare:** compare digests against release records, backups, signed copies, and consumer runtimes.
5. **Quarantine:** block new consumers from downloading suspected artifacts using appropriate policies/repository workflows.
6. **Notify:** contact owners, security, and artifact-consuming teams per the incident process.
7. **Recover:** rebuild from clean source/build environment; publish new version/digest after verification.
8. **Review:** identify root cause, rotate keys/tokens, adjust roles/selectors/allowlists/retention.
9. **Document:** record timeline, affected versions, remediation, and evidence.

Do not simply delete the suspected package. Deletion can destroy evidence and does not recall copies already downloaded. Preserve evidence before cleanup and determine how to block consumers.

### 11.3. Impact Scope Table

Record artifact coordinates/path and digest; source repository/member; publisher principal and token ID (do not log secrets); CI run/commit; first/last seen timestamps; signature/provenance/SBOM status; consumer/deployment references; containment actions and owner.

## 12. Release Evidence Record

General evidence example:

```yaml
artifact:
  name: billing-api
  version: 1.4.2
  format: docker
  repository: docker-releases
  reference: registry.example.internal/team/billing-api
  tag: 1.4.2
  digest:
    type: oci-manifest-or-index
    value: sha256:FULL_DIGEST

source:
  repository: https://git.example.internal/platform/billing-api
  commit: FULL_GIT_SHA
  branch_or_tag: release/1.4.2

publisher:
  principal: ci-billing-release
  pipeline: billing-release
  run_id: pipeline-1842
  runner_identity: trusted-release-runner

verification:
  signature: verified
  signer_identity: release-signing-workload
  provenance: verified
  sbom: attached
  vulnerability_policy: passed
  test_run: qa-982
  approval: release-manager-approval-771

distribution:
  candidate_repository: docker-candidate
  release_repository: docker-releases
  consumer_endpoint: docker-group
  promoted_at: "2026-11-30T10:30:00Z"
```

This is an illustrative schema, not a mandatory Nexus API structure. Do not store tokens/passwords/private keys. For Maven/npm/Helm/Raw, replace fields with appropriate coordinates/paths and digest types. Clearly state whether the digest applies to an archive, OCI manifest, index, or individual file.

## 13. Combining Nexus with CI/CD

Nexus is an artifact storage/distribution point; trust controls must work across systems:
- Source control: branch protection, signed commits/tags if required by policy.
- CI: trusted runners, protected variables, isolated builds, pinned inputs.
- Artifact build: reproducible builds where feasible, provenance, and SBOM.
- Signing: managed keys/workload identities.
- Nexus: repository isolation, RBAC, proxy allowlist, hosted release policy, auditing.
- CD: verify signature/provenance/digest before deploying.
- Runtime: pin digests and record deployment evidence.

```mermaid
sequenceDiagram
  participant SCM as Source control
  participant CI as Trusted CI
  participant N as Nexus
  participant V as Verification
  participant A as Approver
  participant CD as Deployment
  SCM->>CI: Protected commit/tag
  CI->>CI: Build + test + SBOM + provenance
  CI->>N: Push candidate as scoped publisher
  N-->>CI: Stored artifact
  CI->>V: Digest + evidence
  V->>V: Verify source, signer, policy, scan
  V->>A: Approval for exact digest
  A-->>V: Approve/reject
  V->>N: Promote same artifact
  CD->>N: Pull approved digest
  N-->>CD: Artifact bytes
  CD->>CD: Verify digest and deploy
```

### 13.1. CI Pipeline Controls

- Use protected branches/tags and reviews.
- Pin build tool actions/plugins/container images by version/digest if supported by the platform.
- Never run release secrets on untrusted pull requests/forks.
- Use workload identity/short-lived tokens where available.
- Restrict publishers to the corresponding candidate/release hosted repository.
- Build the artifact once and promote the exact same bytes.
- Fail if digest, signature, provenance, or SBOM checks fail.
- Store logs/evidence outside short-lived runner lifecycles.

### 13.2. CD Controls

- Resolve only from approved consumer groups/repositories.
- Pin digests for OCI images.
- For other packages, pin coordinates/versions and check checksums/signatures.
- Verify evidence before deployment.
- Record the artifact identity in the deployment record.
- Maintain a retained rollback version/digest.
- Do not pull production artifacts directly from public upstreams if policy requires routing through Nexus.

## 14. Lab: Tracing an Image from Source to Production

**Scenario:** a team releases `billing-api` through Nexus. The goal is to verify the source and publisher, not just check whether the image can be pulled.

### Part A — Preparation

1. Create hosted candidate and hosted release repositories in the Nexus lab.
2. Create a CI publisher with add-only permissions to candidate.
3. Create a consumer with read-only access via group.
4. Create a separate release approver.
5. Record the remote/proxy/group configuration and role assignments.

### Part B — Publish Candidate

1. Check out a fixed test commit.
2. Build the image and run tests.
3. Push candidate with a tag containing the build ID.
4. Obtain the index/manifest digest.
5. Generate the SBOM/provenance/signature or corresponding lab evidence.
6. Record the publisher principal, pipeline run, and source commit.

### Part C — Verification

1. Cross-check the source commit in provenance.
2. Verify the signer identity and signature subject digest.
3. Verify the SBOM bound to the digest.
4. Check scan/test gates.
5. Attempt to alter the digest in the release record and confirm policy denies approval.
6. Attempt a consumer pull from candidate and confirm denial if disallowed by policy.

### Part D — Approve and Release

1. Approver confirms the exact digest.
2. Promote the exact same artifact to the release hosted repository per the configured workflow.
3. Read back the release artifact and compare digests.
4. Consumer pulls via the group endpoint.
5. Deploy to the lab using the approved digest.
6. Record the runtime image identity, approval, and rollback digest.

### Part E — Simulate Compromise

1. Use the lab publisher to try overwriting an old tag or publishing from the wrong account.
2. Observe whether roles/policies block it.
3. Simulate an invalid signature or non-allowlisted provenance source.
4. Confirm the artifact is held/rejected.
5. Document the procedure to revoke tokens, preserve logs, and quarantine.

## 15. Self-Check Questions

1. Why does a successful upload to Nexus not prove an artifact is trustworthy?
2. How does artifact source differ from publisher identity?
3. What does a digest prove, and what does it not prove?
4. How is a signature tied to a signer identity?
5. Why is it necessary to verify the signature subject digest?
6. What information should provenance contain?
7. How does an SBOM support trust, and where are its limits?
8. How do hosted, proxy, and group repositories establish different trust boundaries?
9. Why do group member order and namespace collisions require review?
10. In what situations does dependency confusion occur?
11. Why should CI readers and publishers use separate credentials?
12. When should candidate hosted and release hosted repositories be separated?
13. How does promoting the same digest differ from rebuilding after QA?
14. Why is a checksum downloaded alongside an artifact insufficient to authenticate the publisher?
15. If an upstream changes bytes under the same version, what must be checked?
16. What signals indicate a publisher token may have been abused?
17. Why shouldn't a suspected artifact be deleted immediately before saving evidence?
18. How should release evidence link source, publisher, and artifact?

## 16. References

1. [NIST SP 800-204D — Strategies for the Integration of Software Supply Chain Security in DevSecOps CI/CD Pipelines](https://csrc.nist.gov/pubs/sp/800/204/d/final) — supply chain controls in CI/CD.
2. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/) — provenance and build assurance levels.
3. [in-toto Attestation Framework](https://github.com/in-toto/attestation) — attestation format and subjects.
4. [Sigstore Cosign](https://docs.sigstore.dev/cosign/) — signing and verifying containers/artifacts.
5. [OpenSSF Scorecard](https://scorecard.dev/) — signals for evaluating security posture of source projects.
6. [OCI Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API, manifests, blobs, and digests.
7. [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, descriptors, and image indexes.
8. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group and repository behavior.
9. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — repository access controls.
10. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — restricting content by format/path.
11. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — authentication with Docker registries in Nexus.

> **Completion Criteria:** learners can trace an artifact back to its repository, upstream, publisher, and pipeline; verify digests/signatures/provenance/SBOM per policy; separate candidates from releases; restrict publishers via roles/tokens; handle namespaces/caches; and record complete release evidence before production deployment.
