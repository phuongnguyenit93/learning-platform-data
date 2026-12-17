# Authenticating Clients and Restricting Read or Publish Package Permissions

In Bitbucket, source code lives in a **Git repository**, while distributable outputs such as Docker images, npm libraries, Maven artifacts, NuGet, and PyPI packages can reside in the **Bitbucket Packages registry**. Developers need to **read and install** packages; a release pipeline needs to **write or publish** new ones; administrators occasionally need to create or delete packages or change visibility. Combining all these permissions into one shared credential increases the risk of token theft, accidental version releases, or overwriting tested artifacts.

This lesson belongs to the **Packages and Releases** chapter of the **`COLLABORATION_BITBUCKET`** module. Its goal is to guide **client authentication and restricting read or publish package permissions** within the context of workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. It includes Docker, npm, and Maven examples alongside guidance applicable to PyPI/NuGet.

> **Scope:** Uses **Bitbucket Cloud Packages**—do not confuse with Git tags, Repository Downloads, Pipelines artifacts, or external registries. Per Atlassian documentation checked in December 2026, Packages currently supports container, npm, Maven, NuGet, and PyPI, requiring an eligible workspace on the Standard/Premium plan. Addresses, identities, package names, and versions below are **illustrative**; verify plan, URLs, and client versions against current Atlassian docs before running in production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **workspace namespace**, **linked repository**, **package**, **version/tag**, and **client registry endpoint**.
2. Understand **Read, Write, and Admin** repository roles when accessing packages.
3. Explain how **Private** differs from **Internal**: Internal extends read access to workspace members without exposing the source repository or granting publish rights.
4. Create an **Atlassian API token** with `read:package:bitbucket` and add `write:package:bitbucket` only when publishing is genuinely required.
5. Distinguish **token scopes** from **repository permissions**: both must align.
6. Authenticate Docker, npm, and Maven, and recognize PyPI/NuGet specifics without committing secrets to Git.
7. Use `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` in Pipelines, understanding their **same-repository-only** limitation.
8. Design a publishing workflow using protected branches, PR reviews, merge checks, pipelines, and release approvals.
9. Reduce credential exposure across runners, config files, caches, Docker layers, logs, and artifacts.
10. Diagnose rejected reads/publishes, uncreated packages, wrong URLs, or immutable tag policies.

## 2. Bitbucket Packages in the Development Flow

A package is a deliverable built for **distribution and reuse**, distinct from the repository holding source code. Examples:
- `payments-api` produces Docker image `crg.apkg.io/acme-engineering/payments-api:1.7.0`.
- `payments-shared` produces npm library `@payments/shared-utils@1.7.0`.
- `payments-contracts` produces Maven artifact `com.example.payments:contracts:1.7.0`.
- The .NET team distributes NuGet; the Python team distributes PyPI.

~~~mermaid
flowchart LR
    G["Git commit + PR"] --> Q["Review + tests + merge checks"]
    Q --> B["Build specific version"]
    B --> P["Publisher with write permission"]
    P --> R["Bitbucket Packages registry"]
    R --> C["Consumers with read permission"]
    A["Repo permission + token scope"] --> P
    A --> C
~~~

**Do not confuse these three address types:**

| Object | Example | Purpose |
| --- | --- | --- |
| Git SSH clone | `git@bitbucket.org:acme-engineering/payments-api.git` | Clone/push source code. |
| Repository web page | `https://bitbucket.org/acme-engineering/payments-api` | Review, browse, settings. |
| Container registry | `crg.apkg.io/acme-engineering/payments-api:1.7.0` | Pull/push images. |
| npm registry | `https://npm.apkg.io/acme-engineering/` | Install/publish npm. |
| Maven registry | `https://maven.apkg.io/acme-engineering` | Download/deploy Java artifacts. |

Logging into Git does not mean you are authenticated to the package registry. Likewise, someone allowed to read an Internal package does not automatically gain permission to clone the source repository.

### 2.1. Packages Must Be Linked to a Repository

The registry has a **workspace-level namespace**, yet each package **links to one repository** and derives its permissions from that repository. Distinguish:
- **Package:** object created by an admin and linked to a repository.
- **Package version:** published release, e.g., `1.7.0`.
- **Image tag:** container image reference name, potentially mutable per policy.
- **Package owner:** team responsible for the package, release policy, and security.
- **Consumer:** person or CI job needing only install/pull.

Before trying `npm publish` or `docker push`, the package must be **created with the exact type, name, and repository** in the Bitbucket UI. Do not assume the registry auto-creates packages on first push.

## 3. Two Permission Layers Must Align: Token Scopes and Repository Roles

For clients outside Pipelines using Atlassian API tokens, check two factors:

1. **Does the credential permit the action?** Does the token carry read or write package scope?
2. **Does the identity have permission on the target package?** Repo Read/Write/Admin or workspace-wide Internal read access?

A token with `write:package:bitbucket` **does not grant write access to every repository**; a user with only Read still cannot publish. Conversely, a user with repo Write who passes a read-only token to a client cannot publish with that token.

### 3.1. Repository Permission Matrix for Packages

| Role on Linked Repository | Consume / pull / install | Publish version / push tag | Delete version/tag | Create/delete entire package |
| --- | --- | --- | --- | --- |
| **Read** | Yes | No | No | No |
| **Write** | Yes | Yes | Yes, per registry policy | Does not automatically allow creating/deleting entire package |
| **Admin** | Yes | Yes | Yes | Yes |
| **Workspace member without repo access** | Can read if package is **Internal** | Not granted by Internal | No | No |
| **External user without repo access** | Cannot read Internal by default | No | No | No |

Atlassian documentation defines **Read** for consuming, **Write** for publishing and deleting versions, and **Admin** for creating/deleting entire packages. Version deletion and whole-package deletion permissions **differ**; avoid granting Admin to a bot just for publishing.

### 3.2. Different Actions Require Different Permissions

- **Create a new package**: repository admin creates the package and attaches it to the right repository.
- **Read a Private package**: user must hold corresponding access on the linked repository.
- **Read an Internal package**: workspace members can pull/install without needing source repo read access.
- **Publish/push**: requires repository **Write** and a credential with the appropriate package write scope.
- **Delete a version**: at least repo Write; govern via policy since deletion can break consumers.
- **Delete an entire package**: repo Admin, not part of routine build jobs.
- **Change Private/Internal access**: administrative package operation; not for daily publishers.

Source: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 4. Private and Internal: Expanding Read Access Does Not Expand Write Access

### 4.1. Private — The Default

A **Private** package can only be consumed by principals with read permissions on the linked repository. For example, `@payments/shared-utils` in private repo `payments-shared`:
- A Payments developer with Read on the source repo can read the package when properly authenticated.
- A Billing developer with permissions on `billing-web` but **no** access to the source repo **cannot read** the Private package.
- The package read token must belong to an identity actually authorized to read the source repo.

This is the right choice for packages shared strictly within the team that has source access.

### 4.2. Internal — For Workspace Members

A repo admin can set a package to **Internal**, allowing **Bitbucket workspace members** to view/pull/download/install the package without opening source repository access to them.

Scenario:
- `payments-shared` remains private.
- `billing-web` needs the built library without reading the source code.
- The source repo admin sets the library package to Internal.
- Billing workspace members can **consume** the package using valid credentials.
- Billing **does not thereby** gain permission to clone the source repo, modify the package, change visibility, or publish.

Atlassian notes that members without source repo access may not see full source breadcrumbs/URLs/package links in the same way repo members do. The ability to **consume Internal** and the ability to **browse repo/package metadata** are not identical.

### 4.3. Internal Is Not Public

| Criterion | Private | Internal |
| --- | --- | --- |
| Readers | Users with repo access | Users with repo access **and eligible workspace members** |
| Can outsiders outside the workspace read it? | No | No |
| Automatically opens source repo? | No | **No** |
| Automatically grants publish to entire workspace? | No | **No** |
| Use when | Assets limited to owning group | Dependency shared across multiple teams in the workspace |

**Security note:** An Internal package can contain source maps, binaries, metadata, configs, or internal details; Internal is no excuse to skip secret scanning or release content reviews.

## 5. Creating Read-Only or Publish-Capable API Tokens

### 5.1. Preparation Steps

1. Verify the workspace has Packages on a supported plan, and the package is created and linked to the right repository.
2. Determine whether the workload is a **read-only consumer** or a **publisher**.
3. Verify the identity has repo access or Internal read access.
4. Prepare an organization-approved credential manager/secret store.
5. Record owner, purpose, expiry, rotation/revocation plan, and audit details.

### 5.2. Scoped Atlassian API Tokens

Per official guidance:
1. Open [Atlassian Account — API tokens](https://id.atlassian.com/manage-profile/security/api-tokens).
2. Select **Create API token with scopes**.
3. Name it by function, e.g., `payments-package-read`.
4. Choose an expiration date.
5. For consumers, select only **`read:package:bitbucket`**.
6. For publishers, additionally select **`write:package:bitbucket`**.
7. Store the token in a secret store; never put it in Git files or tickets.
8. Test read actions first; only test publishing against an authorized test package.

**Distinguish clearly:** `read:package:bitbucket` and `write:package:bitbucket` are **Atlassian API token scopes for Packages**, not OAuth `repository`/`repository:write` or Git REST API `read:repository:bitbucket`.

### 5.3. Workload-Based Permission Assignment

| Workload | Recommended Credential | Repository/Package Role | Allowed Actions Only |
| --- | --- | --- | --- |
| Local developer | Read package API token | Repo Read or Internal read access | Pull/install |
| Verification CI | Same-repo native Pipelines token or managed read API token | Read on target package | Install dependencies, test |
| Publisher | Read+write package token or native token in protected step | Source repo Write | Publish versions after tests |
| Repo admin | Policy-governed admin credential | Repo Admin | Create/delete packages, adjust visibility |
| Deployment consumer | Package/image read-only access | Read on target registry asset | Download artifact/digest for deploy |
| Outside workspace | No access unless explicitly granted | No repo access | Cannot read Internal by default |

Personal API tokens **are tied to the creating account**; if automation requires long-lived credentials, choose an identity and credential lifecycle supported by Bitbucket and organizational policy. Never share one personal token across an entire team.

## 6. Choosing the Right Registry Endpoint and Client

| Package Type | Illustrative Registry URL | Typical Tools |
| --- | --- | --- |
| **Container** | `crg.apkg.io/acme-engineering/payments-api:1.7.0` | Docker CLI |
| **npm** | `https://npm.apkg.io/acme-engineering/` | npm, Yarn |
| **Maven** | `https://maven.apkg.io/acme-engineering` | Maven, Gradle |
| **NuGet** | `https://nuget.apkg.io/acme-engineering/index.json` | NuGet CLI |
| **PyPI** | `https://pypi.apkg.io/acme-engineering` | pip, Twine, uv, Poetry |

**Do not swap hostnames arbitrarily**: `api.bitbucket.org/2.0` is the Cloud REST API, `bitbucket.org/...git` is Git, whereas `*.apkg.io` are the ecosystem-specific package registries.

Atlassian documentation supports npm bundled with **Node 20+** and **Yarn v2+**, Maven/Gradle, NuGet CLI, and pip/Twine/uv/Poetry per registry. Other package managers may work without being officially supported; verify client versions and features before CI integration.

## 7. Docker: Read Token to Pull, Write Required to Push

Before interacting with the container registry:
- An admin has created the container package linked to the source repo.
- The image name and tag match the right workspace/registry.
- The actor holds an appropriate package token and repo permission.

### 7.1. Login and Pull Only

Shell example on an **authorized machine**, with secrets supplied by the environment:

~~~bash
set -eu
test -n "$ATLASSIAN_EMAIL"
test -n "$BB_PACKAGES_READ_TOKEN"

# Use a temporary Docker config to avoid persisting credentials in HOME.
DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG
trap 'rm -rf "$DOCKER_CONFIG"' EXIT

printf '%s' "$BB_PACKAGES_READ_TOKEN" \
  | docker login crg.apkg.io \
      --username "$ATLASSIAN_EMAIL" \
      --password-stdin

docker pull crg.apkg.io/acme-engineering/payments-api:1.7.0
~~~

This is a **read-only action** on an existing image. The token needs only `read:package:bitbucket` alongside an identity with appropriate read permissions. `write:package:bitbucket` is not needed to pull.

Docker may store credentials in `config.json` or a credential helper; a temporary directory minimizes long-term persistence. Never enable `set -x` or print tokens to logs. Deleting the config file does not revoke an already-leaked token.

### 7.2. Publishing an Image Requires Write Permissions

Example commands **for authorized publishers only** after logging in with valid credentials:

~~~bash
docker build \
  -t crg.apkg.io/acme-engineering/payments-api:1.7.0 .

docker push crg.apkg.io/acme-engineering/payments-api:1.7.0
~~~

Prerequisites:
1. Package created by an admin.
2. Caller holds repo **Write**.
3. Credential carries package **write** scope or appropriate native Pipelines authentication.
4. Build/test/scan passed and version/tag approved.
5. No secrets inside the Dockerfile, build context, or image layers.

`docker push` **does not prove** an artifact came from reviewed code. Record commit SHA, image digest, pipeline ID, and checksum/attestation where required.

### 7.3. Immutable Tags for Releases

By default, container tags in Bitbucket Packages can be **mutable**. Workspace admins can enable **immutable tag rules** so release tags like `1.7.0` cannot be overwritten after their first push. This rule applies to the **container registry**, not by default to npm/Maven/NuGet/PyPI.

When a tag is protected:
- The first push can succeed.
- Subsequent pushes attempting to overwrite that tag are rejected.
- Deleting protected tags is restricted, governed at the workspace-admin level per policy.

**Never "fix" an immutable tag error by disabling the policy to overwrite a release already running in production.** Create a new version or handle the incident through formal processes.

Sources: [Container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/), [Immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/).

## 8. npm: Authenticating Clients Without Committing Tokened `.npmrc`

### 8.1. Distinguishing the Two Uses of "Scope"

- **npm scope**: `@payments` in `@payments/shared-utils` is the package namespace.
- **Token scope**: `read:package:bitbucket` governs read permissions; `write:package:bitbucket` governs publish permissions.

These two types of scope do not substitute for one another.

### 8.2. Sample `package.json`

~~~json
{
  "name": "@payments/shared-utils",
  "version": "1.7.0",
  "private": false,
  "publishConfig": {
    "registry": "https://npm.apkg.io/acme-engineering/"
  }
}
~~~

`"private": false` is an **npm client** property and **does not** set Private/Internal visibility in Bitbucket. Visibility must be configured in package settings.

### 8.3. npm Credential Format

Per Atlassian, `.npmrc` for this registry contains:
- Mapping `@payments:registry=https://npm.apkg.io/acme-engineering/`.
- Username as the **Atlassian email**.
- `_password` as the **base64-encoded API token**, not the Atlassian account password.

**Base64 is decodable, not encryption.** Never put encoded tokens into Git, screenshots, or artifacts.

Example reading package metadata with a **temporary npm config**:

~~~bash
set -eu
test -n "$ATLASSIAN_EMAIL"
test -n "$BB_PACKAGES_READ_TOKEN"

umask 077
NPM_CONFIG_USERCONFIG="$(mktemp)"
export NPM_CONFIG_USERCONFIG
trap 'rm -f "$NPM_CONFIG_USERCONFIG"' EXIT

ENCODED_TOKEN="$(printf '%s' "$BB_PACKAGES_READ_TOKEN" | base64 | tr -d '\r\n')"

printf '%s\n' \
  '@payments:registry=https://npm.apkg.io/acme-engineering/' \
  "//npm.apkg.io/acme-engineering/:username=$ATLASSIAN_EMAIL" \
  "//npm.apkg.io/acme-engineering/:_password=$ENCODED_TOKEN" \
  > "$NPM_CONFIG_USERCONFIG"

npm view @payments/shared-utils@1.7.0 version
~~~

Prerequisites: package exists, compatible npm, `base64`/`tr`/`mktemp` available, token has valid permissions. Temporary configs prevent placing secrets inside a repo `.npmrc`. Never print the config file or encoded token to CI logs.

### 8.4. Publishing npm

Once holding **repo Write** and a package write token in an approved job:

~~~bash
npm ci
npm test
npm pack --dry-run
npm publish --registry https://npm.apkg.io/acme-engineering/
~~~

`npm pack --dry-run` helps inspect package contents before publishing: source maps, `.env`, secret files, customer data, and metadata. Do not blindly bump the version and republish just to get past an existing-version error; investigate the cause first.

Source: [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/).

## 9. Maven and Gradle: Client Auth Independent of Git

### 9.1. Maven `distributionManagement`

In a Java package's `pom.xml`:

~~~xml
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/acme-engineering</url>
  </repository>
</distributionManagement>
~~~

The `id` field must match `server.id` in Maven settings; **never put plaintext tokens in `pom.xml`**.

### 9.2. Maven Settings Using Environment Variables

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>bitbucket-packages</id>
      <username>PLACEHOLDER_ENV_USERNAME</username>
      <password>PLACEHOLDER_ENV_TOKEN</password>
    </server>
  </servers>
</settings>
~~~

In the real config file, replace placeholders with **Maven environment variable references** (e.g., `env.BITBUCKET_PACKAGES_USERNAME` and `env.BITBUCKET_PACKAGES_TOKEN` via Maven interpolation) or generate a temporary settings file from a secret manager. **Never substitute real credentials and commit the file.**

Example commands:

~~~bash
mvn --settings settings.xml --batch-mode test
# Only in an approved publish job:
mvn --settings settings.xml --batch-mode deploy
~~~

Maven can separate reading dependencies from publishing artifacts using distinct permission levels. Clients that only download dependencies should never receive write tokens.

### 9.3. Gradle

Gradle uses the Maven repository URL `https://maven.apkg.io/<workspace>` with credentials per documentation. Separate:
- `gradle build` or dependency resolution: read.
- `gradle publish`: write scope and repository Write.

Never hardcode tokens in committed `build.gradle` or `gradle.properties`. Watch out for `--info`/`--debug` and plugin logging that could expose credentials if misconfigured.

Source: [Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 10. PyPI and NuGet: Different Syntax, Same Permission Model

### 10.1. PyPI

The `https://pypi.apkg.io/acme-engineering` registry supports clients like pip/Twine/uv/Poetry per docs. Twine example for an **authorized publisher**:

~~~bash
set -eu
test -n "$TWINE_USERNAME"
test -n "$TWINE_PASSWORD"

python -m build

python -m twine upload \
  --repository-url https://pypi.apkg.io/acme-engineering \
  dist/*
~~~

`TWINE_USERNAME` and `TWINE_PASSWORD` must come from a credential store/token or be safely mapped from the two native Packages variables in Pipelines. Never store secrets in a committed `.pypirc`. Consumers only need pip/uv/Poetry auth with **read** package scope.

### 10.2. NuGet

The NuGet source has the form:

~~~text
https://nuget.apkg.io/acme-engineering/index.json
~~~

Atlassian docs describe `nuget.config` with source, username, and API token, publishing via the NuGet CLI. Because some examples use `ClearTextPassword`, never commit configs containing tokens. Prefer temporary runtime configs from a secret store or an organization-approved auth provider. If using `--api-key`, be aware of exposure via process arguments/logs.

### 10.3. Common Rules Across All Clients

- Consumers need only **read** scope and valid package read permissions.
- Publishers require **write** scope and **Write** on the source repo.
- Admins create/delete entire packages; never use Admin tokens for routine build jobs.
- Never put secrets in URLs, CLI history, Docker layers, caches, or artifacts.
- Each ecosystem registry has its own endpoint and credential format.
- Verify beforehand that the package is created and linked to the right repository.

Sources: [PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/), [NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/).

## 11. Native Authentication Inside Bitbucket Pipelines

Bitbucket Pipelines provides two variables:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

These variables allow accessing the registry without copying personal API tokens into YAML. Per Atlassian, **they are scoped to the same repository running the pipeline**, granting access only to packages linked to that repo in supported flows.

### 11.1. Example: Build and Publish Image on a Protected Branch

~~~yaml
# Structural template; requires actual Dockerfile and scripts.
image: docker:27-cli

pipelines:
  branches:
    main:
      - step:
          name: Test code before release
          script:
            - ./ci/test.sh
            - ./ci/check-release-metadata.sh

      - step:
          name: Publish version with native package auth
          trigger: manual
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - docker build -t "crg.apkg.io/acme-engineering/payments-api:$BITBUCKET_COMMIT" .
            - docker push "crg.apkg.io/acme-engineering/payments-api:$BITBUCKET_COMMIT"
~~~

**Notes before using:**
- `main` must be protected by repository permissions, PR reviews, and merge checks.
- `trigger: manual` alone does not create security approval; who may trigger the publish must be governed by matching policy.
- `./ci/test.sh` and `./ci/check-release-metadata.sh` are **team-defined scripts**, not built-in commands.
- `docker:27-cli` is illustrative; production should use a verified version/digest rather than drifting tags.
- The container package must be pre-created and linked to the right repository.
- A SHA tag aids revision traceability; production still needs digests/checksums, immutable tag policies, or release metadata.
- Never print the native token pair to logs; self-hosted runners must isolate Docker sockets, networks, caches, and artifacts.

### 11.2. Strengths and Limitations

**Strengths:**
- No need to distribute personal API tokens across every pipeline.
- Prevents granting package rights across more repositories than needed.
- Package versions published via **native Pipelines authentication** can display a link back to the publishing pipeline.

**Limitations:**
- Not available locally or in CI external to Bitbucket.
- Does not by default access packages of **another repository**, even in the same workspace.
- Does not replace branch restrictions, merge checks, approvals, or publisher authorization flows.
- Scripts inside a step can access injected credentials; log masking does not stop untrusted code from reading tokens.

Source: [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 12. Sharing a Package Between Two Repositories

Suppose:
- Source repository `payments-shared` owns npm package `@payments/shared-utils`.
- Consuming repository `billing-web` must install that package during its build.
- Both repos belong to workspace `acme-engineering`.

### 12.1. When the Package Is Private

- `billing-web`'s pipeline **cannot by default** use `billing-web`'s native Packages token to read a package linked to `payments-shared`.
- An authorized consumer identity holding **read package scope** and **Read on the source repo** can supply an API token in a client-supported way.
- Never grant Write/Admin on the source repo just to run `npm ci`.

### 12.2. When the Package Is Internal

- The repo admin switches the package to Internal so workspace members can consume it.
- The source repository **remains private**.
- `billing-web`'s native pipeline token still keeps its **same-repository** limit and does not become workspace-wide.
- For cross-repo access, use a read-package-scoped identity/token authorized to consume Internal packages.
- Verify the negative case: outsiders outside the workspace cannot read the package merely because it is Internal.

**Key decision:** Grant *consume* access on the package when sufficient; never open source code or publish permissions just for build dependency resolution.

## 13. Least-Privilege Release Workflow

~~~mermaid
flowchart TD
    A["PR modifying source/package"] --> B["Code review + dependency checks"]
    B --> C["Merge checks + tests/scans"]
    C --> D["Commit on protected branch"]
    D --> E["Build package / verify contents"]
    E --> F{"Version + policy valid?"}
    F -->|"No"| X["Halt release"]
    F -->|"Yes"| P["Publisher with Write package and Write repo"]
    P --> R["Publish exact version"]
    R --> V["Digest/checksum + commit + pipeline"]
    V --> U["Consumers use Read only"]
~~~

### 13.1. Separation of Duties

| Role | Activities | Should Not Be Granted |
| --- | --- | --- |
| Developer | Code, PRs, tests, install dependencies | Shared publish token for everyone |
| Reviewer | Inspect code, lockfiles, metadata, package contents | Package Admin if only reviewing |
| CI validation | Build/test with read-only dependency access | Production publish/delete rights |
| Release publisher | Publish versions from approved commits | Workspace Admin or tokens able to delete all packages |
| Repo admin | Create/delete packages, visibility | Admin credentials inside PR CI |
| Deployment consumer | Pull images/packages by digest/version | Publish/re-tag releases |

### 13.2. Never Use One Publisher Secret Across Every Pipeline

Specifically avoid:
- Allowing PRs from forks/unapproved contributors to read publisher credentials.
- Storing publish tokens in repo variables accessible to arbitrary branches/test scripts.
- Using workspace admin tokens instead of scoped package write tokens.
- Putting Git SSH private keys, npm tokens, or Docker configs into shared caches.
- Running untrusted PRs on self-hosted shell runners that hold permanent production credentials.

For automated releases, protect **branches/triggers, scripts, runners, and credentials**—not just the package page.

### 13.3. Integrity of Published Versions

A trustworthy package version records:
- Source commit SHA.
- Pipeline/run that built and published it.
- Version/tag and image digest or package checksum.
- Toolchain, dependency lockfile, and test/scan results.
- Releaser/approver if required by policy.
- Credentials/permissions used to publish.

For containers, deploy by digest when immutability is required; for versioned ecosystems, install verified versions instead of relying on unguarded `latest`.

## 14. Protecting Credentials on Clients and Runners

### 14.1. Common Token Leak Points

| Location | Risk | Control |
| --- | --- | --- |
| `.npmrc` or `.yarnrc.yml` | Base64 token committed. | Temporary configs, secret managers, never log files. |
| `settings.xml`/`gradle.properties` | Plaintext credentials in Git. | Env references or temporary configs. |
| `nuget.config` | `ClearTextPassword` saved. | Never commit secrets; manage files at runtime. |
| `.pypirc` | Plaintext API token. | Twine env vars / secret manager. |
| `~/.docker/config.json` | Docker login persists credentials. | Credential helpers or temporary `DOCKER_CONFIG`. |
| Docker build context/layers | Credentials baked into images. | Never COPY secrets; use proper runtime secret mounts. |
| Pipelines logs | `set -x`, env dumps, printing auth configs. | Disable tracing and minimize output. |
| Artifacts/cache | Unexpectedly uploading credentials or configs. | Minimal file globs, secret scanning. |
| Self-hosted runners | Leftover secrets between builds or containers with host mounts. | Trust-zone isolation, low-privilege users, ephemeral VMs. |

**Secured variables mask logs, yet they do not block scripts inside the step from reading the injected variable.** Never equate log masking with a security trust boundary.

### 14.2. Revocation and Rotation

When exposure is suspected:
1. Halt affected publishing steps.
2. Revoke the API token and replace it in your secret manager.
3. Inspect runners, Docker configs, npm configs, artifacts, logs, and Git history.
4. Audit any package versions/tags published during the suspected window.
5. Verify checksums/digests and check which consumers pulled suspect packages.
6. Re-audit scopes, repo permissions, and branch/runner policies.
7. Resume publishing only after re-testing read/write permissions and documenting the incident.

Removing a token in the latest commit **is insufficient** if it remains in Git history or old artifacts.

## 15. Distinguishing Packages from Git, Downloads, and Pipelines Artifacts

| Store or Interface | Purpose | Associated Permissions |
| --- | --- | --- |
| **Packages registry** | Hosts versioned packages via Docker/npm/Maven/NuGet/PyPI | Package scopes + repo role/visibility |
| **Git repository** | Hosts source, branches, tags, and PRs | Git/REST repo permissions |
| **Repository Downloads** | Hosts files downloaded via repository Downloads | Separate Downloads API/permissions |
| **Pipelines artifacts** | Passes build outputs between steps temporarily | Pipeline/artifact access |
| **External registries** | Docker Hub, ECR, npmjs, Maven Central, etc. | Provider-specific credential policies |

Never use `BITBUCKET_PACKAGES_TOKEN` as a general credential for Git REST APIs or cloud deployments. Never confuse Internal package read access with repo clone permission.

## 16. Permission Testing Matrix

Use an approved **test repository and package**; never test deletion on production packages.

| Case | Identity / Credential | Action | Expected Result |
| --- | --- | --- | --- |
| **T1** | Repo Read + package read token | Install Private package | Succeeds. |
| **T2** | Repo Read + package read token | Publish version | Denied. |
| **T3** | Repo Write + read-only token | Docker push | Denied. |
| **T4** | Repo Write + read+write token | Publish new version | Succeeds if package/config valid. |
| **T5** | Repo Read + token with write scope | Publish version | Denied due to insufficient repo permission. |
| **T6** | Workspace member, no repo Read, Internal package + read token | Install package | Succeeds under Internal permissions. |
| **T7** | Same member, Private package | Install package | Denied. |
| **T8** | External non-workspace user, no repo access | Read Internal | Denied. |
| **T9** | Native Pipelines auth in repo A | Read repo A package | Succeeds when package exists and permissions align. |
| **T10** | Native Pipelines auth in repo A | Read repo B package | Not granted by default. |
| **T11** | Repo Write, not Admin | Delete entire package | Denied. |
| **T12** | Repo Admin | Create or delete test package | Succeeds per policy. |
| **T13** | Authorized publisher | Repush immutable container tag | Denied. |
| **T14** | Expired token / wrong email | Client login | Authentication fails. |
| **T15** | Unreviewed PR | Attempt to publish release | Blocked **when workflow/credential policy is properly configured**. |

**Important:** T15 is a **testing objective**, not something Bitbucket guarantees automatically under every configuration. If a PR script receives a publisher token, the PR author can abuse that access; test it explicitly.

## 17. Client Error Diagnostics

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Docker login fails | Wrong `crg.apkg.io`, email, token, or expired token. | Verify host and credential type without printing tokens. |
| npm returns 401 | Missing `.npmrc` auth, bad base64, invalid email/token. | Inspect sanitized config/encoding/scopes. |
| npm publish returns 403 | Missing package write scope or repo Write. | Check **both permission layers**. |
| Private pull fails | Caller lacks source repo Read. | Check linked repo and visibility. |
| Internal fails to install | User not in workspace, token lacks read scope, or wrong URL. | Verify membership and package access. |
| Cross-repo CI cannot read | Native token scoped to pipeline's own repo. | Use an appropriately scoped read token. |
| Package 404/not found | Wrong name, tag, version, registry, or package not created. | Check Packages UI/metadata and permissions. |
| Maven deploy auth failure | `distributionManagement.id` mismatches `server.id`. | Align IDs; check token and repo permissions. |
| NuGet restore fails | Wrong source URL or auth. | Verify `nuget.apkg.io/.../index.json` and config. |
| PyPI/Twine upload fails | Wrong registry, version, or write permission. | Verify URL, scopes, and repo Write. |
| Image tag cannot be overwritten | Immutable tag rule enabled. | Bump version; never arbitrarily disable policy. |
| CI still gets 401 after token rotation | Runner/config still caches old token. | Update secret and rerun cleanly. |
| UI hides full details of Internal package | Member lacks source repo access. | Distinguish consuming from browsing metadata. |
| Package contains secrets | Build/publish bundled sensitive file. | Revoke, audit versions/consumers, release clean fix. |
| Storage/network quota exceeded | Plan limits / heavy downloads. | Check plan, usage, and retention. |

**Diagnostic order:** Feature/plan → package created → workspace/registry URL → token type/expiry → token scopes → repo Read/Write/Admin → Private/Internal → version/tag → release policy/logs.

Log only credential **aliases**, HTTP status codes, request IDs, and permitted package names—never tokens, `Authorization` headers, or full auth configs.

## 18. Scenario Exercise: Payments Shared

### 18.1. Context

Workspace `acme-engineering` contains:
- `payments-shared`: repo hosting npm package `@payments/shared-utils`.
- `billing-web`: repo consuming the package without needing Payments source access.
- Payments Developer, Billing Developer, a release bot, and a repository admin.
- An external contractor outside the workspace who must not read packages.

### 18.2. Tasks

1. Verify Packages availability on the plan and confirm the package links to the right source repo.
2. Design a user/role table showing repo Read/Write/Admin and token read/write scopes.
3. Create an npm package in a **test repository** as repo Admin with Private mode.
4. Have Payments Developer use a read token to run `npm view`/`npm install`.
5. Verify a read-only token cannot `npm publish`.
6. Give the release bot repo Write and a read+write token; publish a new version **in the test package** after tests pass.
7. Demonstrate that having a write token with only repo Read still cannot publish.
8. Verify a Billing member lacking source repo Read cannot read the Private package.
9. Have Admin switch the test package to Internal; verify the Billing member can read it without cloning the source repo.
10. Verify the external non-workspace contractor cannot read the Internal package.
11. Verify `billing-web`'s native token does not automatically grant cross-repository access; choose a properly scoped read credential if needed.
12. Test publishing inside a protected pipeline using PR review and merge checks beforehand.
13. Inspect package files, version/tag, digest/checksum, pipeline link, and commit SHA.
14. Revoke test tokens, delete temporary client configs, and audit logs/artifacts.
15. Write a report: pass/fail results, Private/Internal decision, least-privilege layout, and remaining risks.

### 18.3. Passing Criteria

| Criterion | Outcome |
| --- | --- |
| **Token** | Consumers hold read only; publishers hold write as needed. |
| **Repo role** | Read consumes, Write publishes, Admin creates/deletes packages. |
| **Visibility** | Internal opens workspace reads without opening source repo or publish access. |
| **Native Pipelines** | Understands tokens are scoped to same repo, not automatically cross-repo. |
| **Versioning** | No unauthorized overwrites; SHA/digest recorded. |
| **Security** | No tokens in Git/logs/artifacts. |
| **Quality gate** | Code review/merge checks precede publish. |
| **Negative tests** | Read-only publish, wrong repo, and outsider Internal reads are all blocked. |

## 19. Operational Readiness Checklist

**Permissions and visibility**
- [ ] Workspace has Bitbucket Packages on a supported plan.
- [ ] Package is linked to the right repository and has an owner.
- [ ] Consumers, publishers, and admins are inventoried.
- [ ] Private is default; Internal used only when workspace-wide reads are required.
- [ ] Source repo access is not opened merely to consume a package.
- [ ] Read, Write, Admin, and Internal member scenarios have been tested.

**Credentials**
- [ ] Clients outside Pipelines use appropriately scoped API tokens.
- [ ] Read-only tokens hold only `read:package:bitbucket`.
- [ ] Publishers add `write:package:bitbucket` only when needed.
- [ ] Package scopes are not confused with Git/REST scopes.
- [ ] Tokens have owners, expirations, and rotation/revocation procedures.
- [ ] Native Pipelines auth is used strictly within same-repo scope.
- [ ] No secrets are stored in committed `.npmrc`/`settings.xml`/`.pypirc`/`nuget.config`.

**CI and releases**
- [ ] Protected branches, PR reviews, and merge checks are verified.
- [ ] Untrusted PRs never receive publisher credentials.
- [ ] Each version/tag links to its pipeline, commit, and checksum/digest.
- [ ] Release images have immutable tags where required by policy.
- [ ] Artifacts/caches and Docker layers contain no secrets.
- [ ] Runners are isolated with least privilege.
- [ ] Auditing and incident response exist for leaked packages/tokens.

## 20. Atlassian Documentation

1. [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — repo-linked packages; Read/Write/Admin; Private/Internal; token scopes; native Pipelines variables.
2. [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/) — `crg.apkg.io`, Docker pull/push, version/tag permissions.
3. [Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/) — workspace-admin rules for container tags.
4. [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/) — npm/Yarn, `npm.apkg.io`, `.npmrc`, publish/install.
5. [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) — Maven/Gradle and `maven.apkg.io`.
6. [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/) — NuGet CLI and auth.
7. [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/) — pip/Twine/uv/Poetry and auth.
8. [Bitbucket Cloud REST API — API tokens](https://developer.atlassian.com/cloud/bitbucket/rest/) — distinguishing credential types, scopes, and least privilege.
9. [Bitbucket Pipelines — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — secret masking, environments, and runners.
10. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — quality gates before merging.

## 21. Key Takeaways

**Successful authentication does not equal permission to publish.** With **Bitbucket Cloud Packages**, clients outside Pipelines use an Atlassian API token carrying **`read:package:bitbucket`** when only downloading packages and add **`write:package:bitbucket`** when publishing; they must also hold **appropriate permissions on the linked repository**. Repo **Read** allows consuming, **Write** allows publishing, and **Admin** allows creating/deleting packages. **Private** packages are restricted to users with repo access; **Internal** lets workspace members consume without opening source code or write rights. Inside Pipelines, `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` are scoped strictly to the **same repository**. Separating consumer/publisher credentials, keeping secrets out of Git and logs, protecting branches/approvals before publishing, tying versions to commits/pipelines, and verifying digests keep package releases secure and traceable.
