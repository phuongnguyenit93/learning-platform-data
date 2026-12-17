# Protecting Signing Keys or Identities Authorized to Request Signing

Signatures allow recipients to check whether an artifact or provenance statement is bound to a trusted signing identity. However, signatures are only trustworthy when signing authority is controlled. If every build job can read the private key, or if any workflow can ask a signing service to sign arbitrary data, an attacker who compromises a single job can generate valid signatures for malicious artifacts. Therefore, both **signing keys** and **the identities and policies authorized to use those keys** must be protected.

Within the **Signatures and Provenance** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **protecting signing keys or identities authorized to request signing**. The module scope covers securing CI/CD pipelines from source code and workflow definitions through runners, dependencies, secrets, and release artifacts. The goal is to hold private keys in appropriate key management systems, grant signing privileges to specific workload identities, constrain what content and context may be signed, separate build/verify/sign/publish duties, and maintain rotation, revocation, and audit processes.

## 1. Signing Is a High-Impact Privilege

A private signing key enables creating signatures that recipients will accept if the public key or signer identity is in their trust policy. Thus, permission to use a key is equivalent to authority to issue an authoritative claim: this artifact came from this builder, this provenance is verified, or this package was released by the organization.

Assets to protect:

- **Private key:** cryptographic secret used to produce signatures; if copied, an attacker can sign outside controlled systems.
- **KMS/HSM key handle:** reference to a non-exportable key; anyone authorized to invoke signing operations can still abuse the key.
- **Workload identity:** service account, OIDC subject, service principal, or CI workload identity granted signing permissions.
- **Trust policy:** rules specifying which identity, repository, workflow, ref, environment, or purpose is allowed to request signing.
- **Signing service/API:** component receiving signing requests and enforcing policy; if the service over-trusts callers, it becomes a signing oracle.
- **Verification policy and trust root:** rules recipients use to decide which signatures are accepted.

Protecting a private key file while granting broad signing permissions to a shared service account is insufficient. Conversely, short-lived OIDC tokens do not automatically ensure safety if the trust policy allows any workflow in the organization to sign any artifact.

## 2. Distinguishing Signing Key, Signing Identity, and Signing Authorization

Three layers are often conflated:

| Layer | Question | Examples |
|---|---|---|
| Key custody | Where is the private key stored and used? | HSM, cloud KMS, signing service, ephemeral key |
| Signer identity | Who or which workload is requesting the signature? | Workflow OIDC subject, service account, certificate identity |
| Signing authorization | Which data may that identity sign and under what conditions? | Only protected release workflows, on allowed refs, for artifacts of a specific repository |

With KMS/HSM keys, the private key may never leave the hardware device or key service. However, a caller granted `Sign` permission can still request signing arbitrary content if policy does not constrain it. With keyless signing, an ephemeral private key is generated for the signing session and a certificate binds the signature to the OIDC identity; in this model, trust policy must verify the exact issuer, subject, and relevant claims.

Do not rely on usernames, runner names, or labels such as `release` as strong identity proof. They are typically reconfigurable metadata. Use platform-authenticated workload identities via tokens/certificates and enforce permissions at the signing service or verifier.

## 3. Choosing an Appropriate Key Custody Model

| Model | Characteristics | Primary Controls |
|---|---|---|
| HSM | Keys generated/stored and operated inside secure hardware | Segregated HSM administration, quorum/dual control, policy-governed backup and audit |
| Cloud KMS | Keys managed in KMS service with signing API | Resource-scoped IAM, separation of sign and administer permissions, per-sign logging |
| Signing service | Internal API receiving requests and applying policy before calling KMS/HSM | Caller authentication, claim validation, payload/subject restrictions, and audit logging |
| Keyless signing | Workload fetches short-lived identity token, generates session key and identity-bound certificate | Trusted OIDC issuer/subject, certificate validity, transparency evidence, and verifier policy |
| Encrypted key file | Encrypted private key stored in secret store or vault | Restricted decrypt/use, excluded from workspace/logs/images, rotation and export control |

For keys signing high-value releases or provenance, prefer HSM/KMS or a controlled signing service. Avoid storing long-lived private keys in repository secrets and injecting them into job environment variables. Environment variables, process memory, debug logs, core dumps, and workspaces can all become leakage paths.

Keyless signing reduces the burden of managing long-lived private keys, yet does not remove the need to protect signing authorization. If an attacker compromises a workflow identity accepted by trust policy, they can request certificates or signatures while the token remains valid. Thus, workflows, OIDC claims, runners, and environments must all be protected as part of the trust chain.

## 4. Constraining Identities Authorized to Sign

A signing identity should represent a specific workload, not a shared account used across all jobs. Trust policy design should constrain relevant attributes:

- Allowed organization and repository ID/name.
- Allowed workflow path or reusable workflow identity.
- Appropriate event type, such as push to a protected branch or release workflow.
- Specific ref/branch/tag; exclude pull requests from forks and untrusted branches.
- Protected environment, such as `artifact-signing` or `production-release`.
- Dedicated audience (`aud`) for the signing service.
- Token lifetime and issuer validation state.
- Allowed signature/predicate types and target artifact/repository namespace.

For GitHub Actions OIDC, `id-token: write` allows a job to request an OIDC token from GitHub. This permission does not itself grant cloud or signing access; the token recipient must verify issuer, audience, and claims before authorizing actions. Grant `id-token: write` only to the signing job. Never set it at the workflow level if other jobs do not need it.

Do not check only branch names. Branches can be protected by rulesets, yet event type and workflow identity must still be verified; never accept a pull request workflow merely because the ref name looks valid. For reusable workflows, pin revisions and verify the invoked workflow identity per organizational policy.

## 5. Constraining the Signing Service to Avoid Becoming a Signing Oracle

A signing service can issue signatures on behalf of the organization. If the service merely verifies that a caller has a valid token without checking what the caller is permitted to sign, it can be abused to sign unrelated artifacts.

A sound policy should:

1. Verify OIDC token signature, issuer, and audience.
2. Check subject/repository/workflow/ref/environment against an allowlist.
3. Enforce policy by object type: container image, package, provenance, or release manifest.
4. Bind the artifact namespace/repository the caller is authorized to sign.
5. Verify the digest requested for signing matches the digest of an artifact that passed gates.
6. Allow only approved predicate/types and schemas.
7. Log caller identity, verified claims, digest, key ID, policy version, and result.
8. Rate-limit, cap request sizes, and restrict API access to detect abuse.
9. Reject expired tokens, wrong audiences, missing claims, or workflows outside trust policy.

Never let the caller self-assert an identity in a JSON request body and trust that field. Identity must come from a verified token/certificate. Caller-supplied metadata fields are inputs that must be cross-checked against trusted claims.

## 6. Separating Build, Verify, Sign, and Publish Duties

Build jobs typically execute project-controlled source, dependencies, and scripts. They should be treated as potentially compromisable environments. If the same job also holds signing and publishing permissions, a dependency vulnerability can yield a validly signed malicious artifact.

A separation model:

- **Build:** produces candidates and metadata; holds read-only access to source/dependencies.
- **Verify:** checks tests, scans, digests, SBOMs, and provenance; holds no private keys or signing authority.
- **Sign:** receives verified digests/provenance, uses a dedicated workload identity, and signs only policy-permitted content.
- **Publish:** pushes exact signed artifacts to registries; holds write access only to required packages/namespaces.
- **Deploy:** uses a separate deployment identity; inherits no signing or key administration rights.

The signing job should run on a clean, ephemeral runner or dedicated runner group. Do not share workspaces, Docker sockets, credential caches, or home directories with build jobs. Transfer artifacts via a controlled store; the signing job fetches the artifact, recomputes the digest, and matches it against verification results before requesting a signature.

If the signer signs only a digest, ensure the digest is bound to verified source and provenance. A signature on a digest does not replace origin verification or security gates.

## 7. Protecting KMS/HSM Keys with Least Privilege

When using KMS/HSM, separate at least the following roles:

| Role | Recommended Permissions | Permissions to Exclude by Default |
|---|---|---|
| Key administrator | Create, configure, disable, rotate, and manage key policies | Should not automatically hold permission to sign release content |
| Signing workload | Call sign operations on a specific key per policy | No key export, policy editing, key creation, or account administration |
| Verifier | Read public keys/certificates and trust metadata | No signing, disabling keys, or editing trust roots |
| Auditor | Read audit logs and metadata | No signing or modifying key configurations |
| Break-glass operator | Handle incidents under approval/quorum | Not used for routine CI operations |

Some KMS services combine IAM and key policies; verify both layers if applicable to the platform. Scope permissions to exact keys/versions and exact sign APIs. Do not grant decrypt/export permissions if the workload only needs signing. Prevent signing workloads from modifying key policies or elevating their own access.

If using an intermediary signing service, the service identity acts as the KMS caller. KMS policy should allow only that service principal to call exact signing operations on the designated key. The service API continues checking the workflow's original OIDC identity so that not every internal caller shares equal signing rights.

## 8. Protecting File-Based Private Keys When KMS/HSM Is Not Yet Available

Some legacy systems still rely on private key files. When migration cannot happen immediately, apply compensating controls:

- Store encrypted keys in an audited secret manager/vault; only the signing workload may fetch or decrypt them.
- Never commit keys into Git, images, container layers, artifacts, caches, or shared workspaces.
- Never pass keys via command line arguments, shell history, or logs.
- Create temporary files with owner-read-only permissions inside temporary filesystems and delete them after signing.
- Restrict processes, users, and runners able to read the file.
- Never use keys on runners processing pull requests/forks or untrusted code.
- Disable debug/trace modes and core dumps in steps holding keys.
- Limit signing counts, credential lifetimes, and key scope.
- Monitor secret manager access and decryption events.
- Maintain rotation/revocation procedures and inspect artifacts signed with old keys.

Deleting files after use is necessary but does not guarantee removal of copies in memory, swap, snapshots, or logs. Therefore, prioritize migrating to non-exportable keys and short-lived workload identities.

## 9. Key Lifecycle and Rotation/Revocation Handling

Signing keys require lifecycle management like production assets:

1. **Creation:** generate inside KMS/HSM or signing platform; select algorithms and key sizes per organizational standards.
2. **Trust registration:** publish public keys/certificate identities and verification policies to consumers.
3. **Authorization:** bind signing workload identities to exact required keys and APIs.
4. **Monitoring:** log all signing operations, authentication failures, policy changes, key access, and administrative actions.
5. **Rotation:** create new keys/versions, update signer policies and verifier trust bundles; test consumers before full cutover.
6. **Revocation:** disable compromised keys or identities, update trust policies, and notify consumers to reject new signatures from that identity.
7. **Retention:** preserve public keys, certificates, key IDs, validity periods, and logs long enough to verify historical artifacts per policy.
8. **Destruction:** destroy keys only after assessing impact on older artifacts, verification needs, and retention obligations.

Rotation is not equivalent to revocation. Routine rotation transitions active signing to a new key while older signatures may still need verification. Revocation occurs when a key/identity is no longer trusted; verifiers must know from which timestamp signatures must be rejected or investigated further.

If a private key is compromised, do not simply generate a new key and move on. Determine the exposure window and potentially unauthorized signed artifacts, revoke the identity, inspect transparency/audit logs, assess distributed releases, and re-sign trusted artifacts after rebuilding/verifying.

## 10. Auditing and Detecting Anomalous Signing Behavior

Every signing request should produce an audit record linkable to the build and artifact:

- Timestamp and request ID.
- Caller identity, issuer, audience, and verified claims.
- Repository, workflow, ref, event, and run ID.
- Artifact digest, media type, and signed predicate/type.
- Key ID or certificate identity, algorithm, and trust state.
- Policy version, allow/deny decision, and rationale.
- Approver/environment approval if applicable.
- Target registry/package/release if the request is tied to publishing.

Signals requiring alerts:

- Requests from identities outside the workflow allowlist.
- Signing triggered from pull requests/forks or disallowed refs.
- A workflow signing an unusual number of digests or artifacts outside authorized repositories.
- Signing requests outside release windows or lacking matching build/verify runs.
- Changes to KMS key policies, IAM roles, OIDC trusts, or signer configurations.
- Continued usage of an old key/version after rotation.
- Multiple signatures for the same digest carrying different metadata or provenance.
- Repeated authentication errors, wrong audiences, or requests from unfamiliar workloads/runners.

Signing logs should be stored in an independent audit system that build jobs cannot edit or delete. Never write private keys, full OIDC tokens, or secrets into audit records; log only required identities/claims and non-sensitive identifiers.

## 11. Example: Keyless Signing in a Separate Job

The following GitHub Actions example illustrates signing a file bundle using a short-lived OIDC identity. Prior build/verify jobs created and verified the artifact. The signing job receives only the artifact, does not check out source, and executes no project scripts. Actions must be pinned to reviewed full commit SHAs.

```yaml
name: sign-release

on:
  workflow_run:
    workflows: ["verified-build"]
    types: [completed]

permissions:
  actions: read

jobs:
  sign:
    if: github.event.workflow_run.conclusion == 'success'
    runs-on:
      group: trusted-signers
      labels: ephemeral
    environment: artifact-signing
    permissions:
      actions: read
      id-token: write
    steps:
      - name: Download verified candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: release-candidate
          run-id: ${{ github.event.workflow_run.id }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          path: dist

      - name: Verify candidate digest and build provenance
        run: ./trusted-tools/verify-candidate.sh dist/

      - name: Sign artifact with workload identity
        run: |
          set -euo pipefail
          cosign sign-blob --yes \
            --bundle dist/service.sigstore.json \
            dist/service.tar.gz
```

This is an illustrative skeleton; policies must be finalized before production use:

1. `workflow_run` can receive artifacts from another workflow, including runs from untrusted sources. Verify repository ID, workflow ID/name, event, head branch, head SHA, run ID, and conclusion before downloading/verifying. Do not rely solely on workflow name.
2. `GITHUB_TOKEN` receives only `actions: read`, sufficient to download artifacts from the exact run. Do not grant workflow or repository write permissions to the signing job without a separately reviewed need.
3. `verify-candidate.sh` must be an independently pinned/published trusted tool, not a script pulled from the candidate or pull request checkout. It must verify digests and provenance against policy.
4. The job receives only `id-token: write`; it has no package write or deploy permissions. The OIDC trust policy on the signing/identity provider must bind issuer `https://token.actions.githubusercontent.com`, a dedicated audience, specific repository/workflow/ref/environment, and exclude PR/fork workflows.
5. The `artifact-signing` environment needs required reviewers and deployment branch rules. Who can edit workflows, environments, or trust policies must be controlled separately.
6. `cosign` must be a pinned version inside an approved image/toolchain. With keyless signing, signer identity is bound to the OIDC certificate; verifiers must check certificate identity, issuer, transparency evidence, and digest.
7. If using KMS/HSM instead of keyless, workload identity may call sign only on specific keys; key policies must forbid exporting keys or administering policies.

In a `workflow_run` implementation, `github.sha` of the receiving workflow is not necessarily the source SHA of the build run. Always extract the source SHA from verified source run metadata and pass it to the verifier; never infer it from the signing workflow context.

## 12. Verifying Signatures on the Receiving Side

Artifact consumers must verify signatures against an independent trust policy rather than merely checking that a signature file exists.

With keyless signing, the verifier typically needs to check:

- The artifact digest matches the subject in the signature/attestation.
- The certificate chain is issued by an accepted trust root.
- The OIDC issuer matches.
- The certificate identity/subject matches the authorized workflow/repository/ref/environment.
- Transparency log inclusion evidence is valid if required by policy.
- The signature is not revoked and the identity is not marked untrusted under current policy.
- Provenance claims point to approved source commit, workflow, and builder.

Blob verification example:

```bash
cosign verify-blob \
  --bundle dist/service.sigstore.json \
  --certificate-identity "EXPECTED_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  dist/service.tar.gz
```

`EXPECTED_WORKFLOW_IDENTITY` must match the exact certified identity and organizational trust policy; avoid broad wildcards like an entire organization if only a single release workflow is allowed to sign. With KMS key-based signing, the verifier must inspect public keys/key IDs and corresponding trust policies. A valid signature proves only that the identity signed the content; provenance and security gates must still be checked before accepting the artifact.

## 13. Key and Signing Identity Protection Checklist

- **Key custody:** Are private keys inside KMS/HSM or an appropriate management system, absent from source, images, caches, or workspaces?
- **Signer identity:** Does signing identity represent a specific workload authenticated via OIDC/certificates or service identity?
- **Trust policy:** Does it bind repository, workflow, event, ref, environment, and audience?
- **Least privilege:** Does only the signing job have permission to request signing, with no permission to export keys or alter key policies?
- **Separation:** Do build, verify, sign, publish, and deploy use separate identities/runners/permissions?
- **Runner:** Are signer runners clean, ephemeral, hardened, and restricted to protected workflows?
- **Signing service:** Does the service validate claims, digests, predicates, and namespaces without acting as a signing oracle?
- **Key lifecycle:** Are procedures defined for creation, rotation, revocation, retaining public keys/trust metadata, and destruction?
- **Audit:** Can every signing operation be linked to caller, policy, key ID, digest, run ID, and approval?
- **Verification:** Do consumers inspect certificates, issuers, identities, digests, transparency evidence, and provenance?
- **Incident:** Can identities/keys be disabled, affected artifacts identified across the exposure window, and consumers notified?

Security gates should reject signing requests if caller identity mismatches policy, tokens carry wrong issuers/audiences, source/ref is disallowed, digests have not passed verification, builders are untrusted, or approvals are missing. Exceptions require an owner, rationale, scope, compensating controls, and expiration; never grant broad signing rights merely to make a workflow succeed.

## Conclusion

Signatures produce trustworthy evidence only when signing privileges are constrained and audited. Keep private keys in KMS/HSM or use short-lived keyless identities, bind signers to specific repositories/workflows/refs/environments, separate signing jobs from build jobs, constrain signing services by digest and policy, and manage rotation/revocation. When consumers verify signer identity, signatures, provenance, and digests under an independent trust policy, the organization can trust artifact origin without handing release keys to every job in the pipeline.
