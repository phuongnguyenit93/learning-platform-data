# Using a Read-Only Identity for Pull Request Testing

## 1. Context and Objectives

A development team uses Sonatype Nexus Repository as a unified dependency source. CI runs lint, unit tests, integration tests, and builds when a pull request (PR) is opened. Runners need to download packages from internal Maven, npm, PyPI, NuGet, or Docker registries.

An insecure implementation is to give every job a shared Nexus account with publish permissions. A PR can modify source code, build scripts, workflows, dependency hooks, Dockerfiles, or test harnesses. Code running in the job can read environment variables and configuration files provided to the runner. If a credential has add, edit, delete, or repository administration permissions, an untrusted PR can make changes beyond testing purposes.

This lesson designs a **dedicated read-only identity for pull request testing**. The identity only accesses the repositories needed to download dependencies and metadata for testing. It has no permission to publish, modify configuration, or delete artifacts.

This lesson belongs to the **CI/CD** chapter in the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release chain. The specific topic is **using a read-only identity for pull request testing**.

After this lesson, you will be able to:
1. Determine the minimum Nexus permissions for a PR test job.
2. Distinguish between browse and read, and grant the correct download permissions.
3. Choose group/proxy endpoints instead of granting write permissions to hosted repositories.
4. Create dedicated service identities/tokens for CI workloads.
5. Separate credentials for PR, main build, and release pipelines.
6. Understand secret limitations for PRs from forks on GitHub Actions.
7. Avoid passing Nexus secrets into workflows executing untrusted code.
8. Verify positive/negative authorization using HTTP and package managers.
9. Check caches, credential helpers, and logs to avoid false conclusions.
10. Establish procedures for rotation, auditing, and incident handling when a PR job leaks a token.

> Example Nexus URLs, repositories, roles, workflows, and secret names in this lesson are illustrative. Privilege names depend on the Nexus version, format, and created repositories. Check actual privileges on your instance. GitHub Actions is used as a concrete example; the same least-privilege principles apply to GitLab CI, Jenkins, Azure Pipelines, and other CI runners.

## 2. Why Do PRs Need a Separate Identity?

### 2.1. PRs Run Code Proposed by the PR Author

A PR can modify:
- Build scripts and test scripts.
- Pipeline YAML/workflows.
- Dependency manifests and package lifecycle hooks.
- Dockerfiles/build containers.
- Plugins, compilers, or test harnesses.
- Artifact download configurations and registry endpoints.

This code can run on runners that have network access and the job's environment variables. Therefore, any token passed into the job must be treated as readable or usable by code executing inside the job.

### 2.2. Risks of Using a Publisher Token in a PR

Suppose CI uses a Nexus identity with permissions:

~~~text
maven-public: read
maven-releases: add, edit, delete
npm-hosted: add, edit, delete
repository administration: update
~~~

A PR job only needs to download Maven dependencies, yet the token also has publish permissions. If PR code is abused to obtain the token, consequences can include:
- Publishing counterfeit packages into hosted repositories.
- Replacing artifacts at the same path if the deployment policy allows it.
- Deleting components needed for builds or rollbacks.
- Modifying repository configuration if admin privileges are present.
- Accessing other repositories assigned to the same identity.
- Polluting audit trails because multiple jobs share one identity.

A PR test job that only needs to resolve dependencies does not need publisher or administrator permissions.

### 2.3. Separating Identities Across the Pipeline Lifecycle

| Job Type | Purpose | Nexus Identity |
| --- | --- | --- |
| Pull request validation | Resolve dependencies, build, test | Read-only PR identity |
| Main branch build | Resolve dependencies, build package | Read-only build identity |
| Release publish | Upload approved package | Publisher identity |
| Promotion/release management | Promote artifacts between hosted repos | Release manager identity |
| Cleanup/retention | Delete expired artifacts | Operator/retention identity |

Separating identities limits the impact if a job, runner, or token is compromised. It also helps audits show what purpose each credential was used for.

## 3. Choosing Endpoints for PRs

### 3.1. Consumers Use Approved Groups or Proxies

An illustrative Maven structure:

~~~text
maven-releases       hosted
maven-snapshots      hosted
maven-central        proxy
maven-pr-validation group
  - maven-releases
  - maven-central
~~~

The PR runner uses a single URL:

~~~text
https://nexus.example.internal/repository/maven-pr-validation/
~~~

The group provides a single endpoint for consumers. The pipeline does not need to know all members. If PRs do not need internal dependencies, the group should only contain approved upstream proxies. If private packages are needed, include only the appropriate hosted members in the group.

### 3.2. Group and Direct Member Permissions Differ

Permissions on a group are scoped to requests going through the group endpoint. They do not automatically grant access to direct member URLs.

- Read on `maven-pr-validation` allows downloading content through the group.
- It does not implicitly allow calling `maven-releases` directly.
- If a workflow points directly to a hosted member, the identity needs a separate privilege on that member.

Therefore, package manager configuration must use the correct group URL. Do not grant read on all hosted members just to fix an error caused by a job using the wrong endpoint.

Source: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html).

### 3.3. Do Not Use a Group as a Publish Endpoint

Groups serve aggregated read access. Release pipelines upload to a specific hosted repository endpoint using a separate publisher identity.

~~~text
PR resolve:     /repository/maven-pr-validation/
Release upload: /repository/maven-releases/
~~~

Do not put publisher credentials into a PR workflow just to share a script.

### 3.4. Listing Required Read Content

Before creating a role, determine:
- Formats: Maven, npm, Docker, PyPI, NuGet, or Raw.
- Repositories/groups to read.
- Public or private dependencies.
- Whether clients need download only or browse/search metadata as well.
- Whether multiple groups are needed per environment.
- Whether the endpoint contains snapshots or unapproved packages.

The fewer repositories a PR identity can access, the smaller the blast radius if leaked.

## 4. Browse and Read in Nexus

### 4.1. Read Allows Downloading Artifacts

Nexus distinguishes repository content actions:

| Action | Meaning |
| --- | --- |
| read | Download content via client, REST, or HTTP |
| browse | View content in UI Browse/search; does not replace download permission |
| add | Add content |
| edit | Edit content via supported requests |
| delete | Delete content |

PR package managers typically need **read**. Browse is only needed when a workflow actually uses search/browse endpoints or an operator needs UI Browse.

Source: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html) and [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html).

### 4.2. Do Not Confuse Browse with Read

A role with only browse can view metadata or content in the UI, but package managers cannot download artifacts. Conversely, read allows downloading via clients without granting UI Browse navigation.

If Maven/npm reports 403 during resolution:
1. Determine whether the request is for metadata or a binary.
2. Check the identity.
3. Check read on the group endpoint.
4. Do not rush to add wildcards or add/edit.
5. Try the same request with a lab account that has only the read privilege.

### 4.3. Search Has Version-Specific Nuances

Sonatype notes the history: Nexus 3.57.0 required repository read for search in some cases; starting from 3.76.0, search was restored to no longer require read as before. If a job only needs to search metadata without downloading, check the specific version and privileges. Do not reuse old sample roles without re-testing.

### 4.4. Privileges Are Additive

Nexus privileges grant permissions; they are not deny rules. If a user has read on a group and another role grants a wildcard on a hosted repository, the broader permission remains in effect.

When a PR identity can unexpectedly upload:
- Check all direct roles.
- Check nested roles.
- Check external group mappings.
- Check default/anonymous roles.
- Look for wildcard privileges.
- Remove the broad privilege at the source role.

Do not try to create another read-only role to negate already-granted add/delete permissions.

## 5. Creating a PR Identity in Nexus

### 5.1. Use a Dedicated Service Account for Workloads

Do not use a developer's personal account for CI. Create a service identity with a name describing the job:

~~~text
ci-pr-maven-reader
ci-pr-node-reader
ci-pr-container-puller
~~~

Separate identities per workload/format make request audits easier to understand, let you rotate one token without affecting other pipelines, grant exact repository scopes, and attach clear owners/lifecycles.

### 5.2. Service Account Tokens

Sonatype Service Account Tokens were introduced in Nexus Repository **3.97.0** in supported products/deployments. These are named, role-bound tokens that support expiration and are intended for automation/CI/CD.

Self-hosted setups require an administrator to enable the Service Account Realm in Security > Realms. Nexus Cloud has a realm managed by Sonatype. The token is displayed once upon creation; it must be saved immediately in a secret manager. Basic authentication uses the service account name as username and the token as password with the `sat` prefix. Bearer may be used if the format/client supports it.

Source: [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

If Nexus does not yet support service account tokens, use the identity mechanism supported by that version; do not assume 3.97 features exist on older versions. Avoid using personal admin/passwords as a substitute.

### 5.3. Sample Read-Only Role

~~~text
Role: ci-pr-artifact-reader

Privileges:
  - repository-view:maven2:maven-pr-validation:read
  - repository-view:npm:npm-pr-validation:read
  - repository-view:docker:docker-pr-pull:read
~~~

This is a human-readable representation, not role import syntax. Select the actual repository view privileges in the Nexus UI/API. Only add browse if the use case requires it.

Do not add:
- add
- edit
- delete
- repository-admin
- nx-admin
- repository administration
- permissions to manage users/roles/realms/scripts/tasks

If a role spans multiple formats, verify each repository/client. A Docker read privilege does not grant Maven read.

### 5.4. Verifying Effective Permissions

After assigning the role:
1. Use the PR account/service account.
2. Download dependencies through the group.
3. Attempt to publish to a lab hosted repository.
4. Attempt PUT or DELETE in a lab repository.
5. Check UI/API administration permissions.
6. Check nested roles/wildcards.
7. Use a clean test account; do not reuse admin credentials.

The PR identity passes when required reads succeed and all out-of-scope write/admin actions are denied.

## 6. Should Secrets Be Passed to PR Jobs?

### 6.1. Public Dependencies: Prefer No Secret Needed

If a PR only needs public dependencies, consider:
- A Nexus proxy/group for public dependencies.
- Anonymous read for the exact public repository if policy allows.
- An egress allowlist so the runner only reaches Nexus.
- Passing no token into the PR job.

Anonymous access is only appropriate when content is genuinely public. Do not enable anonymous on a group containing private hosted members. Test with an unauthenticated client to prove the public access path.

### 6.2. Private Dependencies: Tokens Only for Trusted PRs

If a PR needs private dependencies, a read-only credential may be required. Before granting it:
- Determine whether the PR comes from an internal branch or a fork.
- Determine who has permission to modify workflows/build scripts.
- Control approvals and runner isolation.
- Scope the token to read-only on required repositories.
- Do not use the token on publish endpoints.
- Consider short-lived/ephemeral tokens if supported by the platform.

A read-only token is still a secret: PR code can extract the token and use it outside the job to download all content permitted by the role. Read-only reduces impact; it does not eliminate private data exposure risk.

### 6.3. PRs from Forks: Do Not Inject Nexus Tokens by Default

PRs from forks usually contain code controlled by external contributors. Workflows may run PR code, package hooks, test scripts, and build tools. If a Nexus token is passed into the environment, code can read and exfiltrate it.

With GitHub Actions, workflows triggered on `pull_request` from a fork receive a read-only `GITHUB_TOKEN` by default and do not receive repository secrets. However, this does not protect a Nexus token that a workflow deliberately injects from secrets or retrieves via another step.

Principles:
- Do not pass Nexus secrets into jobs running code from forks.
- Public dependencies should use restricted anonymous access or a secretless proxy.
- Private dependencies require a different trust flow: controlled internal PRs, maintainer-run workflows, or an isolated job that only fetches required artifacts.
- Do not enable write tokens/secrets for fork PRs as a way to fix failing builds.
- Do not check out/execute fork code inside a privileged workflow.

Source: [GitHub fork PR settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), [Compromised Runners](https://docs.github.com/en/actions/concepts/security/compromised-runners).

### 6.4. Be Cautious with pull_request_target

GitHub `pull_request_target` runs workflows in the context of the base repository and can have higher permissions/secrets than `pull_request`. It is useful for controlled metadata/label/comment tasks, but dangerous if it checks out and executes fork-submitted code inside the same privileged job.

Do not:
- Use `pull_request_target` and then check out the fork head.
- Run scripts/tests/builds from a fork PR in a job holding Nexus secrets.
- Load fork-created configuration files into privileged scripts.
- Download untrusted actions/scripts and run them with credentials.
- Use shared caches containing secrets or private data for untrusted jobs.

Source: [Securely Using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).

## 7. GitHub Actions Examples

### 7.1. Public Dependencies via Anonymous Nexus Group

If the repository/group permits anonymous read, the PR workflow may need no Nexus credentials:

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Maven mirror
        run: |
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings>
            <mirrors>
              <mirror>
                <id>nexus-pr</id>
                <mirrorOf>*</mirrorOf>
                <url>https://nexus.example.internal/repository/maven-pr-public/</url>
              </mirror>
            </mirrors>
          </settings>
          EOF

      - name: Test
        run: ./mvnw -B verify
~~~

This sample assumes the endpoint is publicly readable from the runner and certificate trust is valid. If the repository is private, do not switch to a publisher token just to make the workflow pass.

### 7.2. Private Dependencies in Trusted Internal PRs

If the organization allows PRs from internal branches to receive a read-only secret, separate jobs/conditions by event and trust policy. The workflow can use secret references injected by the CI platform:

~~~yaml
name: pull-request-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-private-dependencies:
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Configure private Maven mirror
        env:
          NEXUS_USER: (inject NEXUS_PR_READ_USER secret here)
          NEXUS_TOKEN: (inject NEXUS_PR_READ_TOKEN secret here)
        run: |
          test -n "$NEXUS_USER"
          test -n "$NEXUS_TOKEN"
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<EOF
          <settings>
            <servers>
              <server>
                <id>nexus-pr</id>
                <username>$NEXUS_USER</username>
                <password>$NEXUS_TOKEN</password>
              </server>
            </servers>
            <mirrors>
              <mirror>
                <id>nexus-pr</id>
                <mirrorOf>*</mirrorOf>
                <url>https://nexus.example.internal/repository/maven-pr-private/</url>
              </mirror>
            </mirrors>
          </settings>
          EOF
          chmod 600 "$HOME/.m2/settings.xml"

      - name: Test
        run: ./mvnw -B verify
~~~

Placeholders in `env` must be replaced with the CI platform's official secret reference syntax. This is illustrative and requires thorough review before use. Checking fork origin is only one layer for distinguishing PR sources; it does not by itself prove an internal branch or contributor is trustworthy. Anyone with branch creation rights could still modify workflows/test scripts. Secrets injected into a job can be read by code running in that job.

For high-trust workflows:
- Only run private-dependency jobs after approval/merge into a protected branch.
- Separate secretless validation for forks from jobs fetching private dependencies.
- Use ephemeral runners; do not reuse sensitive workspaces/caches.
- Separate environments/secrets with reviewer protection.
- Pin actions to commit SHAs per policy.
- Restrict network egress and token scope.
- Maintain a rotation/revocation plan.

### 7.3. Release Publish Only Runs on Protected Branches/Tags

Publisher credentials appear only in a separate release workflow:

~~~yaml
name: release-publish

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  publish:
    environment: production-release
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Build
        run: ./mvnw -B verify

      - name: Publish to Nexus
        env:
          NEXUS_PUBLISH_USER: (inject protected NEXUS_PUBLISH_USER secret)
          NEXUS_PUBLISH_TOKEN: (inject protected NEXUS_PUBLISH_TOKEN secret)
        run: |
          test -n "$NEXUS_PUBLISH_USER"
          test -n "$NEXUS_PUBLISH_TOKEN"
          ./mvnw -B deploy
~~~

The example must be adapted to your actual Maven server ID, profiles, and release policy. Enable environment protection, reviewers, branch/tag protection, and workflow permissions. Do not use the same secret/value for PR read and release publish.

### 7.4. Limitations of Sample Workflows

- GitHub Actions trigger policies vary by repository visibility and organization settings.
- Fork PRs do not receive repository secrets by default, but orgs can change policies.
- `permissions: contents: read` restricts `GITHUB_TOKEN`, not Nexus tokens.
- Checking out fork code does not make secrets safe if the job already injected secrets.
- Not printing secrets does not stop malicious code from sending secrets over the network.
- Workflow snippets do not replace threat modeling and reviews.

See [Workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) and [Fork PR settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository).

## 8. Configuring Package Managers to Use a Read-Only Identity

### 8.1. Maven

Maven consumers use the group URL and read-only credentials in `settings.xml` if the endpoint is private:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-pr</id>
      <username>ci-pr-reader</username>
      <password>REDACTED_IN_EXAMPLE</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-pr</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-pr-group/</url>
    </mirror>
  </mirrors>
</settings>
~~~

The server ID must match the mirror ID. Do not place plaintext passwords in Git. In CI, generate the runtime file from secrets, set restricted permissions, and delete it after the job. Maven deploy uses `distributionManagement`/server and a separate publisher identity in the release job.

### 8.2. npm

Configure reading through the npm group registry:

~~~ini
registry=https://nexus.example.internal/repository/npm-pr-group/
always-auth=true
~~~

If the registry is private, configure credentials scoped to host/path in a runtime secret. Do not commit tokens in `.npmrc`. PR jobs only need `install`; do not run `npm publish` with a read identity.

npm lifecycle scripts can run code from dependencies during installation. For untrusted PRs, tokens can be read by dependency scripts. Use public/anonymous dependencies or separate steps holding secrets from untrusted code execution. Lifecycle scripts can be reduced if the build allows it, but check the impact before applying.

### 8.3. Docker/OCI

PRs typically only need to pull base images or dependency images. Grant read on the appropriate Docker proxy/group. Do not grant push permissions to hosted registries.

Credentials can be stored using a Docker credential helper/store. Avoid writing `config.json` containing tokens into artifacts/caches. Test on a clean runner to prevent local image caches from masking credential or permission errors.

### 8.4. Python/PyPI

pip consumers use the index/group endpoint; grant only download/read. Do not put upload tokens in pip configs. Credentials for twine/publish belong exclusively to release jobs. Check index URLs, package sources, and dependency confusion risks; read-only does not automatically guarantee packages come from the right source if the index policy is wrong.

### 8.5. NuGet and Other Formats

NuGet restore needs read credentials according to format/client. NuGet push needs a separate API key/publish credential. Use tokens according to version/format documentation and test that push operations are denied for the PR identity.

## 9. Positive/Negative Tests for the PR Identity

### 9.1. Positive Test: Download Succeeds

Use a known artifact on the group:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_PR_USER:$NEXUS_PR_TOKEN" \
  --output /tmp/pr-smoke-artifact.jar \
  "https://nexus.example.internal/repository/maven-pr-group/com/acme/demo/1.0/demo-1.0.jar"
~~~

Check the HTTP status, non-empty file, checksum matching a trusted manifest, that the request goes to the right group URL, and that the access log records the right PR identity.

### 9.2. Negative Test: Cannot Upload

In a lab repository, attempt to upload using the PR identity:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --user "$NEXUS_PR_USER:$NEXUS_PR_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/maven-internal-hosted/pr-authz-test/smoke-test.txt"
~~~

The result must be denied per policy. Status codes depend on endpoint, reverse proxy, and security configuration; check Nexus logs to confirm the authorization reason.

Do not attempt direct writes on production release repositories.

### 9.3. Negative Test: Cannot Delete

In a lab repository, create a test asset using an operator identity, then attempt `DELETE` with the PR identity. The result must be denied. If the API needs additional read/browse to locate the asset, distinguish a not-found error from an authorization error.

### 9.4. Verify No Administrative Permissions

Evaluate effective roles:
- No wildcard repository privileges.
- No `repository-admin` privileges.
- No `nx-admin`.
- No user/role/realm management.
- No script execution.
- No out-of-scope delete/add/edit.

Check nested roles, group mappings, and anonymous/default roles. Just looking at the role name `ci-pr-reader` is not enough.

### 9.5. Acceptance Matrix

| Check | Expected |
| --- | --- |
| GET via group | Succeeds |
| GET out-of-scope private asset | Denied |
| Browse UI/search if unneeded | Not granted |
| PUT/POST upload | Denied |
| DELETE asset | Denied |
| Repository configuration update | Denied |
| User/role/realm management | Denied |
| Release publish credential | Absent from PR job |
| Token value in logs | Does not appear |
| Fork PR receives private Nexus secret | No |
| Fresh runner downloads uncached dependency | Succeeds with proper permissions |

## 10. Caches and Verification Traps

### 10.1. Local Caches Can Mask Errors

Maven local repositories, npm caches, pip caches, Docker image caches, and CI caches can retain downloaded dependencies. A PR job may pass even if the Nexus identity is wrong or the token has been revoked.

To verify credentials:
- Use a separate cache key for testing.
- Use a clean runner/container.
- Pick an uncached artifact in the test repository.
- Check the Nexus access log.
- Do not arbitrarily delete shared production caches.

### 10.2. CI Caches Must Not Contain Secrets

Do not cache `settings.xml` containing passwords, `.npmrc` containing tokens, Docker `config.json` containing auth, `pip.conf` containing credentials, `NuGet.Config` containing passwords/API keys, or environment dumps.

If caching dependencies, cache package content without credentials. Check cache keys to prevent untrusted PRs from writing data reused by privileged workflows.

### 10.3. Dependency Lifecycle Scripts

`npm install`, Maven plugins, Python build backends, or Docker builds can execute code. Never assume "downloading dependencies" is always a passive data operation. Secrets in process environments can be read by plugins/hooks.

For external PRs:
- Do not inject secrets into jobs running untrusted dependency code.
- Prefer anonymous public proxies with approved content.
- Or separate fetching private artifacts into a protected job that does not run PR code.
- Pass only verified artifacts to untrusted jobs via safe mechanisms, never credentials.

## 11. Protecting Runners and Networks

### 11.1. Ephemeral Runners

Shared runners can retain credentials, workspaces, Docker configs, Maven settings, or processes from previous jobs. For untrusted PRs:
- Prefer ephemeral/one-job runners.
- Do not run fork PRs on runners holding persistent Nexus credentials.
- Do not mount the Docker socket or host credentials unless required.
- Delete workspaces and secret files after the job.
- Restrict network egress per policy.
- Do not share caches between untrusted PRs and release jobs if caches can be cross-read/written.

### 11.2. Allow Runners Access Only to Needed Nexus Endpoints

Network controls can restrict Nexus host/port, organization-approved upstream proxies, Git hosting, and required CI services. Do not allow PR jobs holding credentials to arbitrarily send secrets to the Internet.

Egress restrictions do not replace least privilege. If a job has permission to read private artifacts, it could still exfiltrate artifact bytes. Assess package sensitivity, not just write permissions.

### 11.3. Do Not Use Runner Credentials as Developer Credentials

PR tokens should belong to CI-managed service accounts. Do not copy personal passwords into shared variables. Independent credentials have clearer owners and lifecycles.

## 12. Rotation, Expiry, and Incident Response

### 12.1. Periodic Rotation

Each PR identity needs an owner team, repository scope, secret reference, issue/expiry date, consumer pipelines, last check date, rotation window, and revocation procedure.

Nexus Service Account Tokens from 3.97.0 support expiration and named/role-scoped tokens. Choose an appropriate expiry; avoid "Never" without an operational reason. Tokens are shown once on creation, so store them immediately in the secret store.

### 12.2. When a Token Is Exposed in a PR

1. Revoke the token or narrow its permissions immediately per incident policy.
2. Identify which repositories the token had access to.
3. Identify which PRs/workflows/runs/runners had access to the token.
4. Check access logs from the time the token was issued.
5. Audit for unusual downloads, publishes/deletes, and configuration changes.
6. Create a new token with minimal scope if the job still needs one.
7. Do not grant a new token to an untrusted workflow before fixing the root cause.
8. Check caches, artifacts, logs, and forks that might hold the secret.
9. Record incident evidence without including the token value.

### 12.3. Read-Only Does Not Mean Zero Risk

A read-only token cannot modify repositories, but it can read private packages in scope, retrieve source archives/internal binaries, download internal models/images/docs, consume bandwidth, and expose topology/versions via metadata.

Grant read only for content the job needs and avoid secrets in fork PRs. If private dependencies cannot be safely accessed in fork PRs, separate jobs/approvals or design tests that do not require private dependencies.

## 13. Other CI Deployment Models

### 13.1. GitLab CI

Separate jobs:
- Merge request validation: read-only variable only for trusted internal contexts or secretless for forks.
- Default branch build: read-only build identity.
- Release: protected variables and publisher identity.

Use protected variables/runners per GitLab policy and check pipeline source/branch before exposing secrets. Do not rely solely on variable names or rules editable by the PR itself.

### 13.2. Jenkins

Separate credential IDs:
- `nexus-pr-read`.
- `nexus-main-read`.
- `nexus-release-publish`.

Folder/job permissions and credential scopes must match. PR jobs should not run on nodes with persistent publisher credentials or access to the Jenkins credential store outside their scope. PR-controlled scripted pipelines can read credentials bound into a step; masking does not prevent exfiltration.

### 13.3. Azure Pipelines and Other Runners

Use separate service connections/variable groups, branch/environment checks, protected resource approvals, and job identities. Only authorize secret variable groups for required pipelines/jobs. Verify whether fork builds receive protected resources under your actual configuration.

### 13.4. General Rules

Regardless of CI platform:
- Separate PR, main build, and release identities.
- Do not pass publisher secrets into untrusted PRs.
- Read-only tokens only for required groups.
- Untrusted runners do not share state with privileged runners.
- Every permission has positive and negative tests.
- Rotation/auditing has an owner.
- Do not let logs/caches/artifacts store credentials.

## 14. Troubleshooting

| Symptom | Causes to Check | Verification Approach |
| --- | --- | --- |
| Maven/npm restore returns 401 | Missing/wrong secret, auth scheme, or expired token | Check secret reference, service account, and realm |
| Restore returns 403 | Identity valid but missing read on group | Role and `repository-view` read |
| Browse UI shows nothing but Maven resolves | Has read without browse | May be intended by design |
| Browse works but restore fails | Only has browse, missing read | Test download via client |
| PR can upload packages | Add/edit or wildcard granted from another role | Effective roles and negative test |
| Direct hosted URL returns 403 while group URL succeeds | Permission granted only on group | Check request endpoint |
| Fork PR cannot fetch private dependencies | Secrets not passed under default policy | Separate trusted job/approval or anonymous public proxy |
| Fork PR still receives Nexus token | Workflow explicitly injects token or policy was opened | Check events, secret scope, and audit |
| PR job exposes token | Secret present in job running untrusted code | Revoke, audit, isolate runner |
| Build passes despite invalid token | Local/CI cache already has dependencies | Use clean runner/cache and uncached artifact |
| Release job uses read-only token | Wrong secret/credential mapping | Publish smoke test and release configuration |
| 401 after rotation | Runner still using old secret | Secret rollout, runner/cache, and token metadata |
| Read-only token still reads sensitive packages | Group scope too broad | Split groups/repositories and token scopes |
| Client hits Internet directly | Mirror/index not forced through Nexus | Verbose client logs and egress policy |
| Docker pull passes after revocation | Image cached or anonymous access | Clean runner, new image digest, and unauthenticated test |

### 14.1. Quick Investigation Runbook

1. Determine whether the PR is an internal branch or a fork.
2. Identify the event/trigger and workflow file actually executed.
3. Check whether the job received Nexus secrets.
4. Identify the Nexus identity, token name/ID, and role.
5. Identify the endpoint: group or direct member.
6. Check read/browse/add/edit/delete and wildcards.
7. Run tests with a clean runner and empty cache.
8. Inspect Nexus access logs, HTTP status, and request identity.
9. If the token may be exposed, revoke and review audit logs.
10. Separate private dependency jobs from untrusted PRs if secrets cannot be protected.

Do not ask contributors to send tokens/passwords for debugging. Only share credential-free secret references, roles, endpoints, timestamps, statuses, and run IDs.

## 15. Lab Exercise: Setting Up a PR Reader and Proving No Write Access

### 15.1. Lab Context

Lab Nexus has:

~~~text
maven-pr-group       (group)
maven-pr-hosted      (hosted, internal test)
maven-releases       (hosted, release)
npm-pr-group         (group)
~~~

Create service identity:

~~~text
ci-pr-reader
Role: ci-pr-read-only
~~~

The role only has read on required groups. Publisher identities are kept separate for the release lab.

### 15.2. Part A — Create Role

1. Create role `ci-pr-read-only`.
2. Add `repository-view` read on `maven-pr-group`.
3. Add `npm-pr-group` read if the pipeline needs npm.
4. Do not add add/edit/delete.
5. Do not add repository administration or system administration.
6. Check nested roles and external group mappings.
7. Create a dedicated service account/user and assign the role.

If Nexus supports Service Account Tokens on the running version, create a token bound to the role with an appropriate expiry. Otherwise, use the supported identity mechanism and record the version.

### 15.3. Part B — Configure Consumer

Configure Maven mirror to `maven-pr-group`. Use anonymous access if the public repository is approved; if private, provide secrets only to allowed trusted contexts.

Run dependency resolution on a clean runner. Verify requests appear in Nexus logs under the exact identity.

### 15.4. Part C — Negative Tests

Using test repositories:
1. GET artifact via group: must succeed.
2. PUT file to `maven-pr-hosted`: must be denied.
3. DELETE test asset: must be denied.
4. Modify repository configuration: must be denied.
5. Open Security/Users UI: no administrative access.
6. Access direct hosted URL: permission must not be granted solely from group.

Record HTTP responses and check logs; do not rely solely on job exit codes.

### 15.5. Part D — Fork PR Threat Test

In a test repository:
1. Create a PR from a fork.
2. Confirm the workflow runs without receiving Nexus secrets.
3. Add a test step that only records whether the secret variable exists, without printing its value.
4. Confirm the private PR token is absent from the fork job's environment.
5. Confirm the job can still use the public dependency route if configured.
6. Test private dependencies: the workflow must route to a trusted/approval process instead of injecting a publisher token.
7. Verify `pull_request_target` does not check out/run fork code alongside secrets.

Do not put secret values in test code, logs, or commits.

### 15.6. Part E — Verify Release Separation

1. Run PR validation with the read-only identity.
2. Confirm publisher secrets are not declared in the PR job.
3. Run a separate release workflow in a protected environment.
4. Publish to the lab hosted release repository using the publisher identity.
5. Verify the PR identity cannot run the same publish command.
6. Record logs/audits and credential names.

### 15.7. Evidence Sheet

~~~text
Nexus version/edition:
CI platform:
PR event/source:
Nexus repository groups:
PR service identity:
Role:
Token name/expiry (do not record token):
Group read test:
Direct member test:
Upload negative test:
Delete negative test:
Admin privilege negative test:
Anonymous/public dependency result:
Fork PR secret availability:
Trusted PR secret policy:
Runner type/ephemeral:
Cache state:
Release publisher identity:
Nexus access log reference:
HTTP status and timestamp:
Reviewer/owner:
~~~

### 15.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Separate identities | PR reader and release publisher are distinct |
| Minimal repository scope | Only groups needed for dependencies |
| Read granted properly | Client downloads artifacts via group |
| Browse granted only when needed | Browse not used in place of read |
| No write | Add/edit denied |
| No delete | Delete denied |
| No admin | Repository/system administration denied |
| Group/direct member clarity | URLs and privileges tested separately |
| Fork PR has no Nexus secret | Workflow test proves it |
| Private dependencies have trust boundary | Clear approval or trusted job |
| Clean cache test | Proves requests actually hit Nexus |
| Release credentials separated | Used only by protected release jobs |
| No secret leaks | Logs/caches/artifacts contain no tokens |
| Audit has owner | Run ID, identity, endpoint, status, and timestamp |

## 16. Self-Assessment Questions

1. Why does a PR test job only need permission to read dependencies?
2. How do read and browse differ in Nexus?
3. Does read on a group grant access to direct member URLs?
4. Why are Nexus permissions additive across multiple roles?
5. What risks can a read-only token still pose if leaked?
6. Why should fork PRs not receive Nexus secrets even though `GITHUB_TOKEN` is read-only by default?
7. What risk does `pull_request_target` pose when a workflow runs code from a fork?
8. Why can public dependencies via an anonymous proxy be safer than injecting secrets into fork jobs?
9. When is a trusted/approved job required to download private dependencies?
10. Why must publisher tokens be separated from the PR identity?
11. How can local caches cause an invalid credential test to pass?
12. How do you prove a PR identity has no add/edit/delete permissions?
13. Why should personal developer credentials not be used for CI?
14. When a token is leaked, what must be revoked and audited?
15. What evidence confirms release publishing runs only in a protected context?

**Completion criteria:** the learner can design a dedicated PR identity with minimal read permissions via group/proxy and no publish/delete/admin permissions; configure pipelines so secrets are not passed to untrusted fork PRs; separate publisher identities into protected release jobs; and prove the behavior with positive/negative authorization tests, clean caches, and audit evidence.
