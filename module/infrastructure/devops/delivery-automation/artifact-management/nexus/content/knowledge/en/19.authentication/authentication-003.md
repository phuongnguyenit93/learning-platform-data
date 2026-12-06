# Designing Dedicated Accounts for Build Machines and Automation

## 1. Why Does CI/CD Need Dedicated Identities?

In a build and release chain, many processes need to access **Sonatype Nexus Repository** without a human logging in interactively: build machines downloading dependencies, pipelines publishing packages, image scanning jobs, artifact sync tools, or maintenance tasks. If all of them use an administrator account or a developer's personal credentials, controlling permissions, tracing actions, and revoking access become difficult.

A single credential shared across multiple pipelines creates three problems:

- You cannot tell which pipeline/job performed an action when an incident occurs.
- A job that only needs to download packages may accidentally hold publish or delete permissions.
- When personnel change roles or a token is exposed, revoking it can disrupt multiple systems at once.

The solution is to design **dedicated identities for build machines and automation**. Each identity represents a specific workload with a clear owner, purpose, role, repository scope, credential expiration, and revocation procedure.

This lesson is part of the **Authentication** chapter in the Nexus Repository operations learning module for managing, distributing, and controlling artifacts in build/release workflows. The content focuses on designing service identities, least-privilege permissions, issuing and using tokens, managing secrets in CI, rotating credentials, and responding when a pipeline is compromised.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish Nexus users, service account tokens, and the OS account running Nexus.
2. Determine which workloads need read, publish, administration, or metadata-only lookup permissions.
3. Create narrow roles and dedicated identities per pipeline/environment.
4. Choose between service account tokens and user tokens based on version, edition, and client.
5. Store credentials in a secret manager, inject them into jobs just-in-time, and prevent leaks via logs/caches.
6. Build procedures to rotate, revoke, audit, and recover pipelines after incidents.

> **Scope:** This lesson uses self-hosted Nexus Repository 3 as the baseline. Some service account token features depend on edition and version; Sonatype marks this feature as available starting in 3.97.0 for supported editions. Always check your actual release/edition before implementing.

## 2. Distinguishing Identity Types

A build system may involve several different identities. Do not label them all "service account" and grant them identical permissions.

| Identity | Where It Exists | What It Is Used For | Example |
|---|---|---|---|
| **Nexus user** | Nexus security realm, local or LDAP/IdP | Authenticating a user or workload via user account and roles | ci-nexus-reader |
| **Nexus service account token** | Nexus Repository | Named token bound to a role, intended for automation/CI | gh-payments-release |
| **Nexus user token** | Bound to a Nexus user | Credential replacing a user's password in certain clients/formats | User token of ci-nexus-reader |
| **OS service account** | Host/container OS running Nexus | Running the Nexus process with required file/process permissions | Linux user nexus |
| **CI runner identity** | GitHub Actions/GitLab/Jenkins or CI platform | Identifying runners/jobs permitted to fetch secrets and execute pipelines | GitLab protected runner |
| **Cloud workload identity** | Cloud IAM/OIDC provider | Allowing runners to obtain access to cloud resources | OIDC role of release runner |

**Two identities that must never be confused:**

- The OS account running Nexus needs read/write permissions on the installation and data directories for operational needs. It is not the account Maven, npm, dotnet, or Docker uses to download packages.
- A Nexus service account/token is used to call repository APIs or download/upload artifacts. It does not need shell access, server admin rights, or direct read access to the blob store.

### 2.1. Identity Model Along the Workflow

~~~mermaid
flowchart TD
    DEV["Developer"] -->|"SSO / user identity"| NEXUS["Nexus Repository"]
    RUNNER["CI runner"] -->|"OIDC / CI identity"| SECRETS["CI Secret Manager"]
    SECRETS -->|"Nexus token at runtime"| JOB["Build or release job"]
    JOB -->|"read role"| GROUP["Group / proxy endpoint"]
    JOB -->|"publish role"| HOSTED["Hosted repository"]
    ADMIN["Nexus operator"] -->|"admin identity + approval"| NEXUS
    OS["OS account: nexus"] -->|"process/file permissions"| PROCESS["Nexus process and data directory"]
~~~

Developers, runners, jobs, Nexus tokens, and the OS process are separate layers. Each layer needs authentication and least-privilege permissions suited to its responsibility.

## 3. Designing Identities from Workloads

Before creating an account, document which **workload** will use it. One token should represent one explainable, independently revocable purpose.

### 3.1. Common Workload Groups

| Workload | Task | Typical Nexus Permissions Needed |
|---|---|---|
| CI build application | Restore Maven/npm/NuGet/PyPI dependencies via group | Read on required groups |
| CI build container | Pull base images and dependencies | Read on Docker group/proxy |
| Release pipeline | Publish packages/images to release repo | Add on target hosted; read if verification needed |
| Snapshot/nightly build | Publish experimental artifacts | Add to dedicated snapshot hosted repo |
| Security scanner | Read images/packages for scanning | Read on inspected repositories |
| Promotion job | Read source artifacts and write target repo or invoke promotion workflow | Read source and add/write target via approved mechanism |
| Metadata/reporting job | Search/browse component metadata | Appropriate search/browse privileges without automatically granting download |
| Repository operator automation | Create/edit repositories, groups, cleanup tasks | Specific admin privileges; separated from build pipelines |

Not every job needs the same credential. A build job restoring dependencies does not need publish permission; a release job does not need to modify repository configuration; a scanner does not need permission to delete artifacts.

### 3.2. Example Identity Matrix

| Service Identity | Purpose | Role | Environment |
|---|---|---|---|
| ci-payments-read | Restore Payments dependencies | role-payments-read | CI build |
| ci-payments-release | Publish Payments releases | role-payments-publish | Protected release |
| ci-payments-snapshot | Publish snapshots/nightlies | role-payments-snapshot | Nightly |
| scan-images-read | Pull images for scanning | role-container-scan-read | Security scan |
| nexus-audit-read | Read metadata for inventory | role-nexus-audit-read | Reporting |

Names are examples only. What matters is being able to tell the owner, system, and purpose from the name; do not use generic names like jenkins, build-user, or automation across all workloads.

### 3.3. Rule: One Identity per Operational Boundary

Separate identities whenever any of the following differ:

- Projects/teams have different read or publish permissions.
- Builds and releases have different trust levels.
- Development, staging, and production have different lifecycles/approvals.
- Runners are managed by different teams.
- A token must be revocable without disrupting remaining workloads.
- Logs/audits must identify which pipeline owns an action.

You may share a role template if permissions are identical, while creating separate tokens/accounts per workload for independent revocation and traceability.

## 4. Designing Least-Privilege Roles

Nexus uses a role-based access control (RBAC) model. Privileges are grouped into roles, and roles are assigned to users/service accounts. Granted permissions are typically **additive** across roles; a narrow role cannot negate broader permissions granted by another role.

### 4.1. Separating Actions

| Action | Meaning | Workloads Typically Needing It |
|---|---|---|
| read | Download content/artifacts via repository view | Builds, scanners, developers |
| browse | Navigate content per format/UI capabilities | Operators, inventory |
| add | Add content to repository per format | Publishers |
| edit | Modify existing content if format/policy allows | Certain artifact management workflows |
| delete | Remove content | Controlled operators/cleanup |
| Repository admin | Create/edit/delete repositories and group configurations | Repository administrators |
| Search | Search metadata | Inventory/reporting |

Starting in Nexus 3.76.0, search/browse capabilities can be granted via nx-search-read and corresponding browse privileges without granting read/download just to view results. This is useful for inventory/reporting that only needs metadata.

Example view privileges (confirm exact format/repository names in your instance):

~~~text
nx-repository-view-maven2-maven-public-read
nx-repository-view-maven2-payments-releases-add
nx-repository-view-maven2-payments-snapshots-add
nx-repository-view-docker-docker-team-a-read
~~~

### 4.2. Job-Based Role Design

**Read-only role**

~~~text
role-payments-read
  - read: maven-public
  - read: npm-team-a
  - read: nuget-group
~~~

**Publisher role**

~~~text
role-payments-publish
  - add: payments-releases
  - read: payments-releases (if verification is needed)
~~~

**Snapshot publisher role**

~~~text
role-payments-snapshot
  - add: payments-snapshots
  - read: payments-snapshots (if verification is needed)
~~~

**Metadata auditor role**

~~~text
role-nexus-audit-read
  - nx-search-read
  - browse: approved repositories
~~~

These are illustrative permission models, not syntax to paste verbatim into a role editor. When creating roles, select privileges with the exact format, repository, and action from your running version's UI/API.

### 4.3. Do Not Grant Wildcards Just to "Make the Pipeline Run"

Broad privileges such as read on all repositories, wildcard add, repository admin, or nx-admin mean a single leaked token can affect the entire instance. If a pipeline gets a 403:

1. Identify the endpoint the client actually calls.
2. Identify the action (read, add, browse, search).
3. Identify the specific repository/format.
4. Grant the narrow privilege matching the use case.
5. Re-test both allowed requests and requests that must be denied.

Do not resolve permission errors by assigning an administrator role without understanding the cause.

### 4.4. Group Repositories Are Also Permission Boundaries

If a service identity has read access on a group, member content can be read **via the group endpoint**, including nested members per group mechanics. Group permissions do not automatically grant access to a member's direct URL, but private members placed inside a broadly readable group become exposed through that group.

Therefore, do not put private repositories into public/team-wide groups if those teams should not see the content; separate groups by team/environment/data classification; review nested groups before granting read; and test both the group URL and member URLs.

Sources: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Privileges](https://help.sonatype.com/en/privileges.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 5. Choosing Credential Type: Service Account Token or User Token?

### 5.1. Nexus Service Account Token

A service account token is a named credential bound to a Nexus role, designed for applications, automation, and CI/CD without using an individual's credentials. Sonatype marks this feature as **new in Nexus Repository 3.97.0** and available only on supported editions/deployments.

Characteristics:

- Each token has a name and an assigned role.
- Can set an expiration date or choose Never.
- The token is displayed **once** upon creation; its value cannot be viewed again after closing the dialog.
- Tokens can be revoked; once revoked, they can no longer authenticate.
- The management page shows name, role, creator, expiration date, and Last Used.
- Audit events are generated when tokens are created, revoked, or removed by expiration cleanup.

Nexus service account token values start with sat. When using Basic auth, the username is the service account name and the password is the token; when the format/client supports Bearer, send the token in the Authorization header.

### 5.2. Nexus User Token

A user token is bound to a Nexus user (local/LDAP depending on configuration) and is typically used in place of regular username/password in clients supporting the user-token flow. The credential inherits the user's roles, so permissions may be broader than intended if the user holds multiple roles.

A user token can be a compatible choice for older clients/formats, or when your edition/version lacks service account tokens. However, if a single user is shared across many pipelines, revocation and traceability remain weaker than dedicated identities.

### 5.3. Comparison

| Criterion | Service Account Token | User Token |
|---|---|---|
| Identity | Named token bound independently to a role | Token bound to a Nexus user |
| Permissions | Role chosen for the token | Inherits the user's roles |
| Workload name | Can be named specifically per CI/job | Usually the user's username |
| Expiration | Chosen at creation from Nexus options | Per the instance's user-token mechanism |
| Revoke | Revoke exact token independently | Reset/revoke user's token per API/realm scope |
| Suitable for | CI/CD, automation, bots | Legacy client compatibility or cases needing user tokens |
| Prerequisites | Supported edition/version, Service Account Realm | User-token support and compatible client |

**Recommendation:** If your Nexus deployment supports service account tokens and the client is compatible, prefer creating dedicated tokens per workload. Otherwise, use a dedicated Nexus technical user with narrow roles and a separate user token; avoid using personal or admin accounts.

## 6. Enabling and Managing the Service Account Realm

### 6.1. Prerequisites

On self-hosted deployments, an administrator must enable the **Service Account Realm** under Security → Realms and place it in Active Realms. Per Sonatype documentation, this change takes effect immediately without requiring a restart. On Nexus Repository Cloud, the realm may already be active.

Administrators managing tokens also need the corresponding service account view/create/manage privileges:

| Privilege | Capability |
|---|---|
| nx-sa-viewer | View service accounts and tokens |
| nx-sa-admin | Create, view, and revoke service account tokens |
| nx-roles-read | View list of assignable roles in the token creation flow |

Do not grant nx-sa-admin to build pipelines. This is a credential management permission, not an artifact download permission.

### 6.2. Creating a Token in the UI

General workflow per Nexus UI:

1. Open **Settings → Security → Service Account Tokens**.
2. Select **Create Token**.
3. Name the token after the workload, e.g., gh-payments-release.
4. Select the reviewed narrow role.
5. Select an expiration.
6. Write a description including owner/team, pipeline, and environment.
7. Create the token.
8. Copy the token immediately from the display screen and store it directly in your secret manager.
9. Close the dialog only after confirming the token is safely saved.

The value is shown only once. If lost, you must create a new token and handle the old token per procedure; there is no option to view the value again.

### 6.3. Naming Rules

Sonatype specifies service account token names may be up to 128 characters using letters, digits, hyphens, and underscores. Apply an additional internal convention:

~~~text
<ci-platform>-<team>-<project>-<purpose>-<environment>

gh-payments-api-read-prod
gitlab-platform-release-staging
jenkins-security-scan-prod
~~~

Names must identify the owner and purpose. Do not include secrets, sensitive hostnames, or personal data in names.

### 6.4. Choosing Expiration

The Nexus UI provides documented expiration options such as 30 days, 60 days, 90 days, 1 year, and Never. Choose the lifetime based on release cycles, sensitivity, and rotation capability.

| Workload | Suggested Starting Lifetime |
|---|---|
| Frequently running pull-only CI | 90 days or shorter per policy |
| Release credential | 30–90 days, tied to approval and rotation |
| Temporary experimentation | 30 days or shorter |
| Stable automation with few changes | 90 days/1 year if rotation process exists |
| Never expire | Only by owner/security-approved exception, with periodic review |

These are design suggestions, not mandatory defaults. Sonatype documentation notes that the expired-token cleanup task runs daily by default; Never expire tokens are excluded from this cleanup.

## 7. Using Service Account Tokens in Clients

### 7.1. Basic Authentication

When a client supports username/password, configure:

~~~text
Username: <service-account-name>
Password: sat.<token-value>
~~~

HTTP Basic encodes the username/password pair into the Authorization header. Because headers can leak via proxies or debug logs, use HTTPS only and never print headers to logs.

Example checking a read endpoint with curl:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_SERVICE_TOKEN" \
  https://nexus.example.com/repository/maven-public/
~~~

Store NEXUS_SERVICE_ACCOUNT and NEXUS_SERVICE_TOKEN in a secret manager/CI environment. Do not write literal tokens into commands or source files. For some formats, the URL requires a specific path to check metadata/components.

### 7.2. Bearer Authentication

When the format/client supports Bearer:

~~~http
Authorization: Bearer sat.<token-value>
~~~

Curl example:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $NEXUS_SERVICE_TOKEN" \
  https://nexus.example.com/repository/go-proxy/
~~~

Do not pick Bearer solely because a client has a token flag; some clients use tokens in a proprietary format or only support Basic. Check the service account token compatibility matrix by format, client documentation, and live requests.

### 7.3. Format/Client Compatibility

Sonatype publishes a Basic/Bearer support table for standard client tooling. Per current tables:

| Format | Basic | Bearer |
|---|---:|---:|
| Cargo | Yes | Yes |
| Composer | Yes | Yes |
| Docker | Yes | No |
| Go | Yes | Yes |
| Helm | Yes | No |
| Maven | Yes | Yes |
| npm | Yes | Yes |
| NuGet | Yes | No |
| PyPI | Yes | No |
| Raw | Yes | Yes |
| RubyGems | Yes | No |
| Terraform | No | Yes |
| Yum | Yes | No |

This list extracts familiar formats; consult the full table in Sonatype documentation for other formats. Nexus-side support does not replace client testing: the client must actually send headers/credentials the way Nexus expects.

**Specific examples:**

- Maven/Gradle typically configure user/password in settings.xml/repository credentials; a service account token can be placed as the password for Basic.
- Standard Docker CLI uses Basic credentials to log in to the registry; the registry may return a separate Bearer challenge in the protocol flow. Do not confuse that challenge with sending the service account token directly via Bearer.
- Terraform/OpenTofu uses a Bearer token in a credentials block, not a username/password pair for service account tokens.
- Go can use .netrc/GOAUTH for Basic or a helper command to return a Bearer header, depending on Go version.
- PyPI/Twine, Helm, and NuGet use Basic per the standard client table; configure the client's appropriate credential file/source.

Source: [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html).

## 8. Designing Accounts for CI/CD Pipelines

### 8.1. Separating Build Reader and Release Publisher

~~~mermaid
flowchart LR
    BUILD["Build job"] -->|"ci-payments-read"| GROUP["maven-public group"]
    GROUP --> CENTRAL["maven-central proxy"]
    GROUP --> INTERNAL["payments-libs hosted"]
    RELEASE["Release job"] -->|"ci-payments-release"| HOSTED["payments-releases hosted"]
    SECRET["CI Secret Manager"] -.-> BUILD
    SECRET -.-> RELEASE
~~~

The build job only needs to read the group. The release job reads dependencies and writes to the exact release hosted repo. If regular builds and releases share a token with add permission, a hijacked script in a build could also publish forged artifacts.

### 8.2. Maven settings.xml Example

An example settings.xml containing only variable name placeholders; the pipeline renders the actual file from the secret store:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>NEXUS_READ_ACCOUNT_VALUE</username>
      <password>NEXUS_READ_TOKEN_VALUE</password>
    </server>
    <server>
      <id>nexus-publish</id>
      <username>NEXUS_PUBLISH_ACCOUNT_VALUE</username>
      <password>NEXUS_PUBLISH_TOKEN_VALUE</password>
    </server>
  </servers>
</settings>
~~~

Repository/mirror IDs in the POM or mirror config must match server.id exactly. The pipeline substitutes placeholders in a temporary file with runtime secrets; never commit a rendered file containing tokens. For service account tokens using Basic, the username is the account name and the password is the token starting with sat.

### 8.3. Docker Login Example

Avoid passing tokens via parameters visible in shell history. Use stdin:

~~~bash
printf '%s' "$NEXUS_SERVICE_TOKEN" |
  docker login nexus.example.com \
    --username "$NEXUS_SERVICE_ACCOUNT" \
    --password-stdin
~~~

Docker login stores credentials in the runner user's Docker config/credential helper. On reused runners, clean up credentials after the job or use an ephemeral home/appropriate credential helper. Never upload the .docker directory as a build artifact.

### 8.4. Terraform Example

Terraform uses a Bearer token for service accounts:

~~~hcl
credentials "nexus.example.com" {
  token = "sat.<token-value>"
}
~~~

In pipelines, generate a temporary Terraform CLI config from the secret store or use a supported credential helper; never commit a .terraformrc file containing tokens. Do not configure a user/password pair for Terraform service account tokens.

### 8.5. GitLab/Jenkins/GitHub Actions

Regardless of CI platform name, apply these principles:

- Store tokens in protected/masked secrets or a credentials vault.
- Inject publisher tokens only into protected release jobs.
- Do not supply tokens to pull requests from forks or untrusted code.
- Restrict which runners can read secrets; prefer ephemeral runners.
- Enable environment/release approvals for jobs writing to production.
- Do not allow untrusted users to modify scripts that have permission to read production secrets.
- Clean up credential files, Docker configs, and package manager configs after jobs.

If your CI platform supports OIDC/workload identity, you can use it to authenticate runners to a secret manager without storing long-lived cloud credentials. However, do not assume Nexus automatically accepts CI OIDC as a Nexus credential; Nexus tokens still must be issued through a mechanism supported by your Nexus version/edition.

## 9. Managing the Token Lifecycle

### 9.1. Create – Use – Review – Revoke

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Created
    Created --> Stored
    Stored --> Active
    Active --> Rotating
    Rotating --> Active: New token tested
    Active --> Revoked: Workload retired or incident
    Rotating --> Revoked: Old token
    Active --> Expired: Expired
    Revoked --> [*]
    Expired --> [*]
~~~

A token should remain active only while the workload exists, an owner is accountable, and permissions are reviewed.

### 9.2. New Provisioning Procedure

1. The workload owner submits purpose, project, required repositories, environment, and lifetime.
2. The Nexus operator checks roles/privileges, group membership, and endpoints.
3. Security/owner reviews if the token has publish/delete/admin permissions.
4. Create the token with standard naming and expiration.
5. Save the secret into the right project/environment in the secret manager.
6. Test with that account: read succeeds; publish succeeds only in the granted repository.
7. Record token ID/name, owner, role, expiry, and secret location (never record the token value).

### 9.3. Proactive Rotation

When two credentials can coexist during a transition period:

1. Create a new token with the same narrow role and appropriate expiration.
2. Update the secret manager.
3. Run a canary/read-only pipeline to confirm the new credential.
4. Run a controlled release test if it is a publish token.
5. Revoke the old token.
6. Check Last Used and audit events.

If Nexus/the format only allows one token of a kind or rotation could have immediate impact, schedule a change window and rollback runbook before revoking.

### 9.4. Revocation During an Incident

Revoke a token immediately if it appears in Git/CI logs/tickets/chat/artifacts, a runner is compromised, the owner is no longer responsible for the workload, the job is deleted, or the token shows anomalous activity.

Service account tokens can be revoked from Settings → Security → Service Account Tokens; this action invalidates the token for authentication. Deleting the secret in CI without revoking it in Nexus is not sufficient.

### 9.5. Expired Tokens and Cleanup

Nexus has an expiration cleanup task that runs daily by default. Expired tokens can no longer authenticate; Never expire tokens are not automatically cleaned up. Therefore, do not rely solely on daily cleanup to handle exposed tokens; revoke immediately for incidents; periodically review Never expire tokens; and monitor upcoming expirations to update CI secrets before expiry.

## 10. Auditing and Monitoring Activity

### 10.1. Fields to Track

Maintain a token inventory containing:

| Field | Example |
|---|---|
| Token/service identity | gh-payments-release |
| Owner/team | Payments Platform |
| Purpose | Publish release package |
| Nexus role | role-payments-publish |
| Repository scope | payments-releases |
| Environment | Production |
| CI project/workflow | payments-api / release.yml |
| Created by | Nexus operator |
| Created at | Timestamp |
| Expires | Expiration date |
| Last used | Per management page if available |
| Secret location | Secret path/variable name, not the value |
| Rotation contact | Responsible team/owner |

Never write token values into inventories, CMDBs, tickets, or audit notes.

### 10.2. Audit Events

Sonatype notes audit events for service account tokens when a token is created, revoked, or deleted by expiration cleanup. Audit logs are vital evidence after revocation because the token can no longer authenticate and its value cannot be retrieved. Periodically reconcile create/revoke events against change tickets and the inventory to spot ownerless or forgotten tokens.

### 10.3. Last Used Does Not Replace Access Reviews

Last Used helps indicate recent activity, but it does not prove all token requests were legitimate; it does not show whether the token accessed only the right namespace if logs lack request details; and a token unused for a short period may belong to a monthly/quarterly scheduled workload.

Combine token inventory, CI run history, Nexus request/audit logs, permission reviews, and release schedules to decide whether to keep, downgrade, or revoke.

## 11. Managing Tokens via REST API

Depending on Nexus version/edition, service account tokens have a dedicated REST API. Current documentation publishes routes under /v1/security/service-account-tokens:

| Method | Path | API Permission |
|---|---|---|
| GET | /v1/security/service-account-tokens | nexus:service-accounts:read |
| POST | /v1/security/service-account-tokens | nexus:service-accounts:create |
| DELETE | /v1/security/service-account-tokens/{id} | nexus:service-accounts:delete |

API permission names are not necessarily UI privilege names; consult the exact OpenAPI/API Reference of your running Nexus instance for payloads, authentication, and fields.

### 11.1. Listing Tokens

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_TOKEN" \
  https://nexus.example.com/v1/security/service-account-tokens
~~~

This is an illustrative example; the account calling the API needs appropriate service account/token management permissions. Restrict output because responses may contain sensitive identity/role metadata. Token secrets are not exported (token values cannot be read back).

### 11.2. Creating and Revoking via API

Before automating POST/DELETE:

1. Read the OpenAPI spec for the exact version/edition.
2. Confirm payload fields, expiration enums, and role IDs/names.
3. Test creating a lab token in staging.
4. Ensure the token response is written only to a secret manager, never logged.
5. Revoke using the exact ID; verify subsequent requests receive 401.

Do not guess request bodies from route names. Wrong payloads or mistaken token IDs can create misconfigured credentials or revoke the wrong workload.

### 11.3. Administrative API Permissions

Accounts that create/revoke tokens are credential-management identities. Separate them from build/read/publish identities; build pipelines do not need permissions to create tokens or call token management APIs.

Sources: [Sonatype – Service Account Tokens REST API](https://help.sonatype.com/en/service-account-tokens-905815.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

## 12. Common Design Mistakes

| Wrong Practice | Risk | Redesign |
|---|---|---|
| Using admin for all pipelines | Compromised token can administer/delete/modify all of Nexus | Dedicated roles per job and repository |
| One token across dev, staging, and prod | Hard to revoke individually; permissions and logs mixed | Separate tokens by environment |
| Using a personal account as CI identity | Dependent on HR changes, personal permissions may be broad | Dedicated service account/user |
| Granting wildcard read/write to fix 403 | Expands permissions beyond target | Inspect endpoint/action then grant narrow privilege |
| Using same token for read and publish | Build job can publish forged packages | Separate reader and publisher |
| Setting no expiry | Forgotten token persists indefinitely | Reasonable short expiry, scheduled rotation |
| Only deleting CI secret on token leak | Token remains valid on Nexus | Revoke server-side and check audit |
| Committing tokens in npmrc, settings.xml, docker config | Credentials sit in Git history/forks | Secret manager + temporary files |
| Using Basic token as Bearer or vice versa | Client gets 401 despite valid token | Follow format/client compatibility |
| Sharing account to create tokens and run builds | Build job gains credential management rights | Separate admin workflows |
| Placing private member in public group | Group users can read private packages via group | Separate groups by data boundary |
| Not checking owners/Last Used | Orphan credentials persist long-term | Inventory and periodic access reviews |

## 13. Runbook for Compromised Tokens

### 13.1. Initial Response

1. Identify token name, workload, owner, role, and repository scope. Do not copy the token value into the ticket.
2. Revoke the token in Nexus as soon as possible.
3. Lock/revoke the corresponding secret in the CI secret manager.
4. Determine the earliest time the token could have been exposed and jobs that ran after that time.
5. Inspect Nexus audit/request logs, CI logs, Git history, artifacts, caches, and runners.

### 13.2. Impact Assessment

| Question | Evidence to Collect |
|---|---|
| What permissions did the token have? | Role snapshot/privileges at time of exposure |
| Which repositories did the token access? | Request logs, repository names, and timestamps |
| Were new packages/images published? | Components created/modified, versions/tags/digests |
| Were artifacts deleted/replaced? | Audit events and repository operation logs |
| Were private packages exposed? | Group memberships, request history, account scope |
| Is the secret in Git/logs/caches? | Commits, pipeline artifacts, runner filesystems |
| Are upstream credentials inside artifacts? | Package/image scans and secret scanning |

If the token only had read access, the primary risk is unauthorized access to artifacts/metadata. If it had add/edit/delete or repository admin, assess potential supply-chain tampering and package replacement.

### 13.3. Recovery

1. Fix the root cause of the leak (log masking, file permissions, runner trust, commit).
2. Create a new token with least-privilege role and expiry.
3. Update the secret in the protected environment.
4. Run canary read/publish per release procedure.
5. Verify new artifacts via checksums/digests and provenance where available.
6. Confirm related pipelines are no longer using the old token.
7. Update inventory, audit notes, and post-incident actions.

### 13.4. Testing Revocation

With a lab token, after revoking:

- Requests before revocation must succeed with appropriate permissions.
- Revoke the token on Nexus.
- Subsequent requests with the old token must receive 401 Unauthorized.
- The new token (if issued) must work per the new role.
- A build/read token must not be allowed to publish to hosted.

Do not test revoking a production token serving live pipelines without an appropriate change/incident procedure.

## 14. Lab: Designing a Reader and Publisher for a Project

### Prerequisites

- Approved Nexus staging or lab environment.
- Test hosted and group repositories.
- Admin permissions to create roles/service account tokens.
- CI secret store or controlled shell environment.
- Do not use sensitive packages/images or admin accounts for test requests.

### Step 1 — Identify Workloads

Project payments-api has two workloads:

| Job | Need |
|---|---|
| Pull request/build | Restore packages from maven-public |
| Release tag | Restore packages and publish to payments-releases |

### Step 2 — Create Roles

Create role-payments-read with read on required groups. Create role-payments-publish with group read and hosted release add if the release job must restore dependencies before publishing.

Do not assign nx-admin, wildcard add, or delete.

### Step 3 — Create Separate Tokens

| Name | Role | Expiration | Secret |
|---|---|---|---|
| ci-payments-read | role-payments-read | 90 days | NEXUS_PAYMENTS_READ_TOKEN |
| ci-payments-release | role-payments-publish | 60 days | NEXUS_PAYMENTS_RELEASE_TOKEN |

Copy token values once into the secret store. Do not store tokens in Markdown, tickets, or source files.

### Step 4 — Positive/Negative Testing

| Test | Read Token | Release Token |
|---|---|---|
| GET group artifact | Allowed | Allowed |
| GET direct hosted without direct read | Not allowed by default | Per assigned role |
| Publish hosted release | Denied | Allowed |
| Delete artifact | Denied | Denied |
| Modify repository/group config | Denied | Denied |

Results depend on exact endpoints, repositories/formats, and any other roles on the account. Check effective privileges, anonymous access, and group memberships to avoid false positives from permissions granted elsewhere.

### Step 5 — Integrate into Pipeline

The build job receives only NEXUS_PAYMENTS_READ_TOKEN. The release job receives the release token only on protected tags/environments. Both fetch credentials from the secret store at runtime and clean up config files after the job.

### Step 6 — Rotate/Revoke

Create a new token, update the secret, run a canary, and revoke the old token. Test a request with the old credential to confirm 401; record expiry, last-used, and owner.

### Acceptance Report Template

| Field | Value |
|---|---|
| Project/team | |
| Workload/CI project | |
| Nexus URL and version/edition | |
| Token name | |
| Role/privileges | |
| Repository scope | |
| Auth method/client | |
| Expiration | |
| Secret manager path | |
| Positive tests | |
| Negative tests | |
| Rotation/revoke test | |
| Owner/review date | |

Do not write token values into the report.

## 15. Operations Checklist

### Identity

- [ ] Each pipeline/workload has a dedicated identity per trust boundary.
- [ ] Admin or personal accounts are never used for CI.
- [ ] OS account running Nexus is separated from repository service identities.
- [ ] Owner/team, project, purpose, and environment are clear for every token.

### Permissions

- [ ] Roles contain only required privileges by format/repository/action.
- [ ] Readers have no add/edit/delete permissions.
- [ ] Publishers write only to approved hosted targets.
- [ ] Token manager/admin roles are not attached to build jobs.
- [ ] Groups and nested members do not expose private repositories.
- [ ] Cumulative roles, wildcard privileges, and anonymous access have been checked.

### Credentials

- [ ] Service Account Realm is enabled if using Nexus service account tokens.
- [ ] Edition/version supports the feature and clients use exact Basic/Bearer behavior.
- [ ] Token values copied once into a secret manager.
- [ ] Tokens have appropriate expiration; Never expire has an exception approval.
- [ ] No committed tokens/rendered configs; Authorization headers are not logged.
- [ ] Old tokens are revoked server-side during rotation/incidents.

### Auditing and Recovery

- [ ] Token inventory exists with owner, role, expiry, Last Used, and secret path.
- [ ] Audit events for create/revoke/expiration cleanup are monitored.
- [ ] Access review schedule exists to catch ownerless or unused tokens.
- [ ] Positive/negative tests executed for readers and publishers.
- [ ] Runbooks exist for revoking, rotating, recovering, and assessing impacted artifacts.

## 16. Self-Check Questions

**Q1.** Why shouldn't the OS account running Nexus be used as a credential for Maven/npm/Docker clients?

*Hint:* The OS account manages processes and the filesystem; repository clients need a Nexus identity with repository/action-based roles.

**Q2.** Does a build job that only packages code and downloads dependencies need add permission on hosted release repositories?

*Hint:* No. A build reader only needs read on approved groups/repositories; publishing is the release job's responsibility.

**Q3.** A service account token has a read-only role but still receives 403 when downloading packages. What should you check before granting admin?

*Hint:* Endpoint/format, repository scope, auth method, group membership, anonymous/roles, and actual privileges.

**Q4.** After deleting a token from the CI secret store, can the old token still be used?

*Hint:* Possibly yes. You must revoke the token in Nexus to block authentication server-side.

**Q5.** Why does sharing one token for both staging and production cause problems?

*Hint:* You cannot revoke or scope one environment independently; a staging incident can impact production.

**Q6.** When is Basic needed, and when is Bearer needed for service account tokens?

*Hint:* Follow Sonatype's compatibility matrix and the client/format's capabilities; never choose by guessing.

### Key Takeaway

Dedicated accounts for build machines and automation must represent **one clear workload**, with an owner, narrow role, repository scope, and credential lifetime. Separate build readers from release publishers; separate token managers from pipelines; store tokens in a secret manager and inject them only when jobs need them. With Nexus service account tokens, enable the realm under proper prerequisites, choose Basic/Bearer by format/client, copy the token once, monitor audit/Last Used, and revoke immediately when no longer needed or suspected exposed. A secure system verifies both allowed and denied operations.

## 17. References

1. [Sonatype – Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): creation, expiration, Basic/Bearer auth, revocation, and auditing.
2. [Sonatype – Service Account Tokens REST API](https://help.sonatype.com/en/service-account-tokens-905815.html): token management endpoints and permissions.
3. [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html): least privilege, roles, permissions, and access reviews.
4. [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html): repository read/browse/add/edit/delete and role assignment.
5. [Sonatype – Roles](https://help.sonatype.com/en/roles.html): grouping privileges and assigning roles.
6. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group and permissions via groups.
7. [Sonatype – Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): protecting the instance and OS service account.
8. [Sonatype – User Tokens](https://help.sonatype.com/en/user-tokens.html): user tokens and reset/revocation.
9. [Sonatype Support – Troubleshooting service account token role options](https://support.sonatype.com/hc/en-us/articles/57178295528979-Troubleshooting-service-account-token-role-options-in-Nexus-Repository): UI role list notes on certain versions/LDAP setups.