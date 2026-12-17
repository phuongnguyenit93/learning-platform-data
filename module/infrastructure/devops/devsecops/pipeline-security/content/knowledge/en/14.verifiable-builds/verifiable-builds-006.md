# Separating Packaging Environments from Environments with Publish Permissions

In a CI/CD pipeline, the packaging step often has to execute project code: installing dependencies, running build scripts, creating archives, or building images. These steps process source code and dependencies, so they must be treated as environments that can be influenced by source code or third-party components. If that same environment holds registry write tokens, release creation permissions, or production credentials, a malicious script could use those release permissions to replace a legitimate package with different content.

In the **Verifiable Builds** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **separating packaging environments from environments with publish permissions**. The module scope covers securing the entire CI/CD pipeline from source code and workflow definitions to runners, dependencies, secrets, and release artifacts. The goal is to build packages in a low-privilege job, transfer immutable artifacts across a controlled boundary, verify origin and digest, and grant publish permissions only in a dedicated job with appropriate runners, identities, and approvals.

## 1. Distinguishing Packaging, Publishing, and Deploying

These steps often sit close together in a workflow, yet have different goals and permissions:

| Activity | Task | Typical Permissions |
|---|---|---|
| Build | Compile source, run tests, produce binaries or images | Read source; read dependencies; no publish permission needed |
| Package | Package built files into tarballs, archives, or images | Write temporary workspace/artifacts; no registry write permission needed |
| Verify | Inspect digests, provenance, SBOM, signatures, and security gates | Read artifacts and evidence; typically read-only |
| Publish | Push the exact verified package to a registry or release store | Write access to the exact package/namespace; credentials present only in this job |
| Deploy | Deliver the released artifact to a runtime environment | Separate deploy identity, resource-scoped role, and environment with approvals |

**Building a package is not synonymous with publishing a package.** Commands such as `npm pack`, `dotnet pack`, `mvn package`, or `docker build` can run in the build job. Uploading a candidate to an internal artifact store also does not require write access to the release registry. Publish permissions only need to appear once the artifact has passed inspection steps and needs to be placed in the official repository.

It is also necessary to distinguish publishing from deploying. A package published to a registry is not necessarily deployed to production. The two actions can have different approvers, identities, credentials, and audit trails. Do not use a single broad-scoped token for both publish and deploy merely to shorten the workflow.

## 2. Threat Model When Sharing an Environment

Suppose a build job installs dependencies, runs project scripts, and creates a package. If this job also has a `packages: write` token, code running inside a dependency or build script can read the token from the environment, call registry APIs, or tamper with the package before publication. A pull request from a fork especially must never run in an environment with publish permissions.

Scenarios to model:

- A build script or lifecycle hook is modified to read the publish token.
- A dependency is hijacked to execute code during installation.
- A third-party action in the job can access the token and workspace.
- The job uses a long-lived self-hosted runner where credentials or files from prior runs persist.
- The artifact is altered after the test step but before the publish step.
- The publish job downloads the wrong artifact from a pull request, another workflow run, or another commit.
- The publisher executes a script from the package in an environment holding registry credentials.
- Someone with workflow edit permissions can remove conditions or inject secrets into the build job.

If build and publish run together in one job, the publish token is typically present throughout the entire job context. Splitting steps within the same job does not create a strong boundary: steps share the runner, filesystem, and much contextual data. Separating into distinct jobs with fresh runners, distinct permissions, and verified handoff data reduces the blast radius.

## 3. Environment Separation Architecture and Promotion Flow

A basic design has three domains:

1. **Build/package:** receives identified source, runs the build, and creates a candidate. The job only has read permissions for source and dependencies, and receives no release credentials.
2. **Verify/promotion:** checks the candidate, verifies digest, provenance, source revision, and security gates. The job only reads artifacts and evidence; it does not execute package contents.
3. **Publish:** runs in a protected environment, receiving the exact verified artifact and write credentials for the exact registry. The job does not check out and re-run project scripts, does not rebuild the package, and does not execute candidate contents.

```mermaid
flowchart LR
    A["Reviewed source commit"] --> B["Build/package job<br/>read-only permissions"]
    B --> C["Candidate artifact<br/>immutable digest"]
    C --> D["Verify job<br/>check provenance and gates"]
    D --> E{"Passes policy?"}
    E -->|No| X["Halt promotion"]
    E -->|Yes| F["Publish job<br/>separate runner and identity"]
    F --> G["Official registry"]
    G --> H["Deploy job<br/>separate approval and role"]
```

Artifacts pass across jobs as data requiring verification. The publish job only accepts a candidate with an explicit identity: repository, workflow run, source commit, artifact name, and digest. If the artifact changes after verification, the digest no longer matches and promotion must stop.

For high-assurance systems, use immutable artifact stores or digest-based promotion mechanisms. Do not re-pull a package by a mutable name like `latest` and publish different content. Do not rebuild in the publish job after the candidate has been inspected; if a rebuild is required, it is a new build and must re-run tests, scans, provenance, and approvals.

## 4. Scoping Permissions per Job and Resource

Permissions must be granted at the minimum required scope. Example for GitHub Actions:

| Job | `GITHUB_TOKEN` or Identity | Secret/Credential |
|---|---|---|
| `build-package` | `contents: read` | No publish or production credentials |
| `verify-candidate` | Only required read permissions | No registry write token |
| `publish` | `packages: write` for GitHub Packages or write access to exact registry | Token/credential present only in publish step |
| `deploy` | Artifact read access and `id-token: write` if using OIDC | Cloud role restricted to deploying target resources |

Points to note:

- Set `permissions: contents: read` at the workflow level as the default. Explicitly declare permissions for each job that needs additional scopes.
- Do not grant `packages: write`, `contents: write`, or `id-token: write` to the build job if it does not need them.
- Do not expose repository-level secrets to the entire workflow when only the publish job needs the secret. Use environment secrets or pass them to the exact step.
- If the registry supports trusted publishing via OIDC, only the publish job should receive `id-token: write`; the trust policy must bind repository, workflow/ref, or environment.
- If using long-lived tokens, scope tokens to specific packages/namespaces, give them expiration or rotation schedules, and revoke them when no longer needed.
- Runner, network, and filesystem access are also permissions. Build jobs must not run on runners holding pre-configured cloud credentials or access to production networks.

GitHub Actions `permissions` only constrains `GITHUB_TOKEN`. It does not automatically constrain custom tokens, secrets, runner credentials, or network privileges. Therefore, inspect every identity and environment a job can use.

## 5. Boundary Between Build Runners and Publish Runners

Job separation is only meaningful when execution environments are genuinely isolated.

**Build runners** should be single-use or reproducible environments with read access to source/dependencies and access to required build endpoints. Because they can execute project code, they must be treated as potentially compromisable. Never place registry tokens, signing keys, cloud credentials, or production secrets on these runners.

**Publish runners** should be clean hosted runners or a dedicated hardened self-hosted runner group restricted exclusively to reviewed release workflows. Do not share workspaces, Docker sockets, home directories, or credential caches with build runners. Restrict network egress so only required artifact stores, registries, and verification services are reachable.

If using self-hosted runners:

- Create a dedicated runner group for publishing; allow only approved repositories and workflows.
- Prefer ephemeral/JIT runners and destroy instances after the job.
- Never run pull requests/forks on publish runners.
- Prevent build runners from accessing runner management hosts or production networks.
- Reconcile runner IDs against provisioning inventory and approved images.
- Revoke runner credentials, wipe workspaces/volumes, and update inventory upon completion.

Labels like `publisher` or `production` only aid routing. Usage authorization must be enforced via runner group access, registration permissions, and platform policies.

## 6. Artifact Promotion Must Preserve Verified Bytes

Candidates need stable identifiers to prove that the published package is the exact package that was tested and scanned.

A promotion record should contain:

- Repository URI/ID and source commit SHA.
- Ref, event, workflow path/revision, and run ID.
- Builder identity, runner/image version, and toolchain.
- Artifact name, package type, size, and digest.
- Provenance/attestation and signer/builder identity.
- SBOM, test results, scans, license checks, and policy gates.
- Approver or approval policy, target registry, and package version.
- Publish result, registry digest/immutable version, and timestamp.

The digest should be computed on the candidate file itself, such as SHA-256 for a tarball or OCI digest for an image. The publisher must compare the digest of the downloaded data against the verified digest. If the registry returns a digest after pushing, save and match it against the expected digest where the registry format supports it.

Do not place a digest manifest next to an artifact and implicitly trust both if both were produced by the same untrusted job. The manifest must be linked to verifiable provenance/attestation or recorded via an independent control channel. Checksums only detect changes relative to a trusted value; they do not by themselves prove package creation origin is valid.

## 7. Verifying Provenance Before Granting Publish Permissions

Provenance must answer: from which repository/commit was this artifact created, by which workflow and builder, and with which inputs? The publish gate should check at minimum:

1. Repository and owner are in the allowlist.
2. Workflow identity and revision correspond to a protected release workflow.
3. Event/ref is appropriate, such as a push to a protected branch or a controlled release tag.
4. Source commit SHA matches the reviewed and tested commit.
5. Builder identity belongs to a trusted identity.
6. Artifact digest matches the candidate about to be published.
7. Required security gates succeeded on the exact artifact or exact build.
8. SBOM/provenance/signatures comply with organizational policy.

Attestations only have value when both signer/builder identity and claims are verified. A self-written JSON file inside a build job does not automatically become trustworthy provenance. If the publisher merely re-signs the artifact after downloading it, that signature proves which file the publisher signed; it does not by itself prove the file was built from reviewed source.

If provenance is missing or fails verification, stop publishing and route the candidate to an investigation/review process. Never lower security gates merely because the build job reported success.

## 8. Publisher Must Not Execute Package Contents

The goal of the publish job is to push a verified artifact to the registry. This job must not execute scripts, plugins, or binaries taken from the candidate package itself.

Practices to avoid:

- Checking out source and running `npm install`, `npm run build`, or project scripts in a job holding a publish token.
- Installing the candidate package to test it by executing lifecycle hooks in a credentialed environment.
- Running a packaged binary for a "quick check" before publishing.
- Using a repository Dockerfile or build script to rebuild the image directly in the publisher job.
- Passing `packages: write` tokens to unnecessary third-party actions.
- Leaving the publish token present in the environment of all steps.

Instead, inspect archive structure, metadata, digests, signatures, and provenance using organization-approved tools. Use pinned and reviewed publisher tools/actions. Pass credentials directly to the publish command, avoiding writing tokens to files or logs.

With npm, when publishing a pre-built tarball, consider `npm publish <tarball> --ignore-scripts` to prevent lifecycle scripts from executing in the publisher context. Verify behavior for your pinned npm version and ensure required build/packaging steps already completed in an environment without publish permissions.

## 9. GitHub Actions Example: Building Candidate Separately, Publishing via Protected Job

The following example builds a tarball in a source-read-only job, then downloads the artifact into a publish job. Actions use full SHA placeholders; replace with reviewed commit SHAs. The example uses GitHub Packages and job-scoped tokens. Build scripts run in an environment without package write permissions; the publisher receives only the tarball and does not check out source.

```yaml
name: package-release

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build-package:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - uses: actions/setup-node@<40_HEX_COMMIT_SHA>
        with:
          node-version-file: .nvmrc

      - name: Install locked dependencies
        run: npm ci

      - name: Test and build
        run: npm test && npm run build

      - name: Create package candidate
        run: |
          mkdir -p dist
          npm pack --ignore-scripts --pack-destination dist

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: package-candidate
          path: dist/*.tgz
          if-no-files-found: error
          retention-days: 7

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build-package
    runs-on: ubuntu-24.04
    environment: package-publish
    permissions:
      contents: read
      packages: write
    steps:
      - name: Download candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: package-candidate
          path: dist

      - name: Verify artifact and provenance
        uses: ORG/trusted-artifact-verifier@<40_HEX_COMMIT_SHA>
        with:
          artifact-path: dist/
          source-repository: ${{ github.repository }}
          source-sha: ${{ github.sha }}
          expected-workflow: .github/workflows/package-release.yml

      - name: Publish verified tarball
        env:
          NODE_AUTH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: npm publish dist/*.tgz --ignore-scripts --registry=https://npm.pkg.github.com
```

Conditions that must be completed before using this example:

1. Replace all placeholder SHAs with verified commit SHAs for the respective actions. `ORG/trusted-artifact-verifier` is an illustrative action; the organization must substitute a reviewed, pinned verifier configured to its provenance policy.
2. `build-package` has only `contents: read`. It has no `packages: write`, publish secrets, or OIDC permissions.
3. `npm ci`, testing, building, and candidate creation run on the build runner. Any project scripts execute here without publish credentials.
4. `publish` runs on a fresh runner/job, only after the build succeeds and on push to `main`. The `if` condition does not replace branch protection and mandatory workflow reviews.
5. The `package-publish` environment needs required reviewers and deployment branch rules allowing only approved refs. Control who can modify environments and workflows.
6. The verifier must verify repository, workflow identity, source SHA, builder, provenance, and digest of the exact downloaded tarball. Do not merely check that the file exists.
7. The publisher does not check out source and does not run package scripts. The token is passed only to the publish command. For GitHub Packages, the repository and package must be configured so `GITHUB_TOKEN` has write access to the target package.
8. If using another registry, replace `packages: write` and authentication with credentials scoped strictly to the target package/namespace. Do not grant unnecessary repository/cloud permissions.

In high-assurance systems, an independent verify job can be separated further and attestations generated by a trusted builder can be used. The publish job must still re-verify the digest on the exact artifact it is about to send to prevent changes between verify and publish.

## 10. Protecting Approvals and Workflow Changes

Separating jobs is insufficient if unauthorized individuals can edit publish conditions, swap the verifier action, or add secrets to the build job.

Required measures:

- Protect branches containing release workflows with required reviews and `CODEOWNERS` for `.github/workflows/`.
- Restrict who can bypass branch protection, environment approvals, or tag protection.
- Use a dedicated environment for publishing; required reviewers and branch/tag deployment rules must be explicitly configured.
- Audit all changes to runner groups, secrets, permissions, and trusted verifiers.
- Pin reusable workflows and actions to SHAs; review changes before upgrading.
- Never use `pull_request_target` to check out and run PR code in a context with publish permissions.
- Never allow fork workflows to produce artifacts and feed them directly into publish jobs.
- Verify `workflow_run` by repository, workflow ID, event, head SHA, and run ID before accepting artifacts.

Approvals should bind to a specific promotion: package/version, digest, source commit, and target registry. Generic approval to "run release workflow" without specifying which artifact will be published weakens auditability.

## 11. Error Handling and Responding When Artifact Tampering Is Detected

If digests mismatch, provenance is invalid, builder identity is untrusted, or approvals are missing, halt publishing. Do not retry by pulling `latest` or doing a quick rebuild in the publisher job.

When build/publish compromise is suspected:

1. Halt promotion and disable affected publish workflows.
2. Preserve run ID, source SHA, artifact name/digest, provenance, actor, environment approvals, and registry logs.
3. Identify which job held write permissions and which runner executed the job.
4. Revoke/rotate potentially exposed registry tokens, signing credentials, or OIDC roles.
5. Identify which package/version/digest was published and which consumers may have downloaded it.
6. Yank, deprecate, or quarantine affected packages per registry capabilities; notify via organizational incident procedures.
7. Recreate the artifact in a clean builder from verified source and dependencies, re-running tests/scans/provenance.
8. Re-publish only after new approval and recording of the new digest.
9. Fix policies, runner isolation, verifiers, and permissions to prevent recurrence.

If the registry does not support deleting packages or tags, use a deprecation/revocation workflow, block downloads/deployments via policy, and publish a replacement version. Do not delete logs or evidence before investigation is complete.

## 12. Audit Evidence for the Promotion Process

Every publish event should produce an evidence chain linking the build to the registry:

| Evidence | Contents to Store |
|---|---|
| Source identity | Repository/ID, ref, commit SHA, and related pull request/review |
| Build record | Workflow revision, run ID, job, builder/runner identity, and toolchain |
| Candidate | Artifact name, media type, size, digest, and creation timestamp |
| Provenance | Signer/builder identity, source claims, workflow claims, and external inputs |
| Security gates | Tests, SCA/SAST, licenses, malware/image scans, and policy results |
| Approval | Approver, environment, package/version, digest, and target registry |
| Publish record | Actor/job, credential identity, registry response, immutable version/digest, and timestamp |
| Deployment linkage | If deployed, environment, artifact digest, approver, and deployment ID |

IDs such as workflow run ID, artifact digest, package version, and deployment ID help connect CI logs to registry and deployment audit logs. Never store tokens or secrets in audit records; store only non-sensitive identifiers and metadata.

## 13. Checklist for Reviewing Build and Publish Environment Separation

- **Build:** Does the packaging job only have read access to source/dependencies and receive no release credentials?
- **Runner:** Do build and publish use separate runners/workspaces; do publish runners only accept protected workflows?
- **Artifact:** Does the candidate have a name, run ID, source SHA, and immutable digest?
- **Provenance:** Are builder, repository, workflow, commit, and external inputs verified?
- **Verify:** Do security gates run on the exact candidate to be published?
- **Promotion:** Does the publish job download the exact artifact from the exact repository/run and perform a final digest check?
- **Permission:** Does only the publish job hold write permissions to the exact package/namespace?
- **Secret:** Are tokens passed only to the publish command, absent from builds, caches, or artifacts?
- **Execution:** Does the publish job avoid checking out source or running scripts/package contents from the candidate?
- **Approval:** Does the environment have required reviewers and branch/tag rules?
- **Workflow:** Are workflow files, verifiers, and publisher actions protected, SHA-pinned, and reviewed?
- **Audit:** Can source SHA, artifact digest, approvals, registry records, and deployments be correlated?

Security gates should reject promotion if the build job has publish permissions, the artifact lacks valid provenance, the digest changed, source/ref is unapproved, the publisher uses a runner outside the permitted group, or the environment is unapproved. Exceptions require an owner, justification, scope, compensating controls, and expiration date.

## Conclusion

Separating packaging environments from environments with publish permissions reduces the ability of a compromised build script or dependency to abuse release credentials. Build candidates in low-privilege jobs, transfer immutable artifacts across controlled boundaries, verify provenance and digests, and publish on dedicated runners with narrow write scopes and explicit approvals. Publishers should treat artifacts as verified data and perform only the publication action. When source, builder, artifact, approver, and registry digest are linked in audit records, organizations can prove that the published package is the exact package that passed security gates.
