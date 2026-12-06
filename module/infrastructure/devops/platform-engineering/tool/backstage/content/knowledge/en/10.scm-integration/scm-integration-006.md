# Restricting Catalog read access and Scaffolder repository write access

## 1. Lesson objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. Two SCM flows are used frequently:

- **Catalog reading repositories** to retrieve `catalog-info.yaml`, discover Components, and synchronize metadata.
- **Scaffolder writing repositories** to create new projects, push source code, or create branches or pull requests from Software Templates.

The two flows have different purposes and risk levels. Catalog typically only needs read permissions. Scaffolder may need write permissions, repository creation, or pull request creation. Sharing a single write-enabled credential across both means a bug in the read flow or a compromised plugin could cause a larger impact than necessary.

This lesson focuses on **separating credentials, constraining scope, and controlling who can request write operations**. After this lesson, learners can:

- Distinguish backend SCM permissions from Backstage user permissions.
- Design separate read credentials for Catalog and separate write credentials for Scaffolder.
- Restrict repositories, organizations, operations, and expiration for credentials.
- Configure read/write flows according to SCM and plugin capabilities.
- Protect templates, actions, secrets, and audit logs.
- Verify that Catalog has read-only access and Scaffolder writes strictly within permitted boundaries.

## 2. Two SCM flows with different risk profiles

### Catalog read flow

The Catalog backend or providers need to read repositories to:

- Load descriptors such as `catalog-info.yaml`.
- Discover Components and other entities.
- Read metadata, branches, or documentation contents when required by integrations.
- Sync organizational data from the SCM provider if configured.

For this flow, credentials should have **read-only** permissions on only the repositories and organizational resources genuinely required.

### Scaffolder write flow

The Scaffolder backend executes actions on behalf of users when running templates, such as:

- Creating a new repository from a template.
- Writing source code and configuration files.
- Creating branches/commits.
- Creating pull requests.
- Writing CI workflows if the template includes that step.

Credentials for this flow require write permissions matching the actions. Not every template needs repository creation, workflow writing, or repository administration rights.

### Comparison

| Criterion | Catalog read | Scaffolder write |
| --- | --- | --- |
| Goal | Read and sync metadata | Bootstrap or update source repositories |
| Operations | Read contents, metadata, list repositories when needed | Create repository, write contents, create branch/PR, workflow write when needed |
| Target default permissions | Read-only | Minimum write per template/action |
| Frequency | Refresh/discovery on schedule | When users run templates or publish tasks |
| Impact if credential leaked | Exposes metadata/source within read scope | Can modify code, create repositories, or alter workflows |
| Operating subject | Catalog backend/providers | Scaffolder backend/actions |

~~~mermaid
flowchart LR
  SCM["GitHub / GitLab"]
  ReadCred["Credential A<br/>read-only"]
  WriteCred["Credential B<br/>write scope"]
  Catalog["Catalog backend"]
  Scaffolder["Scaffolder backend"]
  User["Developer"]
  SCM --> ReadCred --> Catalog
  User -->|"run approved template"| Scaffolder
  Scaffolder --> WriteCred --> SCM
~~~

Key point: Catalog and Scaffolder may run inside the same Backstage backend process, but that does not mean they must share the same credential or permissions.

## 3. Distinguishing four permission layers

When designing permission separation, distinguish:

1. **SCM credential permissions:** which repositories GitHub/GitLab allows the backend to read or write.
2. **Backstage permissions:** which users are allowed to execute actions, use templates, or manage entities.
3. **Catalog location/kind rules:** limit the locations and entity kinds Catalog accepts from a source; this is not repository write permission.
4. **Template/action policies:** control which templates can run, which inputs are permitted, and how far actions can reach.

For example, a developer may be allowed to run a service-creation template, yet Scaffolder's credential is only permitted to create repositories inside the `acme-services` organization. Users cannot freely pick arbitrary organizations. The Catalog backend uses a separate read credential to ingest approved repositories.

Do not confuse `catalog.rules` or allowed-kind lists with SCM authorization. A rule allowing Catalog to accept `Component` from a location neither grants the backend repository read access nor constrains Scaffolder's write capabilities.

## 4. Designing dedicated credentials for the two flows

### 4.1. Read credentials for Catalog

For GitHub, a read-only GitHub App or repository-scoped fine-grained PAT is generally better suited than a classic PAT with broad scopes.

Permissions to check by function:

| Requirement | Reference GitHub App permission |
| --- | --- |
| Read descriptors and source | Repository Contents: Read |
| Read repository info | Metadata: Read |
| Multi-repository discovery | Contents: Read, Metadata: Read, and appropriate org permissions if provider must list repos |
| Read teams/members | Organization Members: Read, if using Org provider |
| Read pull request/commit metadata | Add corresponding read permission only if a plugin actually calls that endpoint |

For GitLab, use a project/group token or token suited to your instance. Repository/API read scopes should be based on the endpoints used by providers and plugins. Never grant `write_repository` to Catalog solely to read descriptors.

Read credentials should be restricted to:

- Only configured SCM hosts.
- Only organizations/repositories the portal needs to read.
- Only required read permissions.
- Expiration and rotation per organizational policy.
- Never serving as the default credential for publish actions.

### 4.2. Write credentials for Scaffolder

Write credentials should be tailored to each operation:

| Action in template | Permissions that may be needed |
| --- | --- |
| Create repository in organization | Endpoint may require Organization Administration: Write; this is broad, so consider pre-provisioning repositories or a dedicated broker |
| Push source code | Contents: Read/Write or equivalent Git repository write permission |
| Create branch/commit | Repository contents write |
| Create pull request | Pull requests: Read/Write per API used |
| Create workflow file | Workflows: Write in addition to required content write permissions |
| Modify repository settings | Grant Administration or specific permissions only when genuinely required |

Write credentials should:

- Use a machine-to-machine identity such as a GitHub App or managed service token.
- Restrict target organizations and repositories.
- Grant permissions solely for actions the template is authorized to perform.
- Be provisioned inside the backend runtime or a secure credential broker.
- Never appear in template YAML, public form inputs, task logs, or outputs.

A GitHub App can be installed on specific repositories with matching repository permissions. If a template needs to create new repositories in an organization, GitHub's endpoint may require Organization Administration: Write. That is a broad permission; consider creating repositories through a separate service/broker with an allowlist, or requiring a pre-provisioned repository workflow and granting only Contents Write to the publisher on created repos. Grant Organization Administration: Write to an app only if the use case strictly requires it and the organization accepts that risk boundary.

### 4.3. Should you use two separate GitHub Apps?

For production, a clean design is:

- **Catalog Reader App:** has only Metadata Read and Contents Read on repositories to be ingested.
- **Scaffolder Publisher App:** installed only on target organizations/repositories, with exact permissions to create repositories/write source/open PRs as needed.

The two apps have separate App IDs, private keys, and installation scopes. This enables independent auditing and revocation. If an organization opts to use one app with multiple permissions, carefully evaluate which backend consumers share access to that credential.

In principle, if the write app's private key is loaded into the same backend process, any code/plugin able to access that config becomes part of the trust boundary. Separating apps is a helpful step; for stronger isolation, use a credential broker or dedicated backend service that issues write tokens only for authenticated/authorized actions.

## 5. Configuring read-only Catalog

### 5.1. GitHub integration with read-only token

Illustrative root `app-config.yaml` configuration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_CATALOG_READ_TOKEN}
~~~

`GITHUB_CATALOG_READ_TOKEN` is supplied from a secret manager/runtime and holds read permissions solely for needed repositories. If using a GitHub App, configure the app per Backstage documentation and install it with read-only repository permissions.

### 5.2. GitHub Enterprise

~~~yaml
integrations:
  github:
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_CATALOG_READ_TOKEN}
~~~

Replace host and base URLs with your actual instance details. The token must be scoped to permitted GitHub Enterprise organizations/repositories.

### 5.3. GitLab integration

~~~yaml
integrations:
  gitlab:
    - host: gitlab.example.net
      apiBaseUrl: https://gitlab.example.net/api/v4
      token: ${GITLAB_CATALOG_READ_TOKEN}
~~~

Required scopes depend on GitLab version, providers, and endpoints. If a plugin requires a broad scope like `api`, check whether a read-only credential or plugin/feature separation is possible before granting it.

### 5.4. Verifying Catalog lacks write permissions

After configuration:

1. Verify Catalog reads descriptors in permitted repositories.
2. Verify out-of-scope repositories are not discovered/read.
3. Verify the provider reads teams/members if required by the use case.
4. Confirm the token has no permission to create repositories, write contents, or create workflows.
5. Monitor 401/403 errors and processing status.

Do not verify permissions solely by reading one repository successfully. Confirm the credential cannot perform write operations by inspecting granted permissions in the SCM or testing in a safe environment.

## 6. Configuring Scaffolder with write permissions strictly as needed

### 6.1. Separating credentials from the Catalog token

Do not configure a broad write token in `integrations.github` and let every consumer use it implicitly. If the integration token is the default credential across multiple backend plugins, Catalog may inadvertently hold a write-capable token.

One design pattern is using a dedicated GitHub App/credential for Scaffolder and supplying that credential only along the publish action execution path. Depending on your Backstage version, built-in actions may accept an input token or resolve integration credentials via their own mechanism. Inspect the action implementation and documentation for your version to see where credentials are sourced.

### 6.2. Illustrative publish action

Example template restricting host and owner directly in the repository picker field, then passing the selected URL to the publish action:

~~~yaml
parameters:
  - title: Repository details
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme-services
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Repository created from Backstage Software Template
      defaultBranch: main
      repoVisibility: private
~~~

This example illustrates picker fields and action inputs commonly used in Software Templates; verify the action schema for your installed version before use. **Owner restrictions in templates do not replace SCM permissions**: if the credential can create repositories in multiple organizations, a bug in a template/action can still expand the blast radius. The credential itself must be scoped at the SCM level.

If an action supports passing an explicit token, provide the token from a protected secret context/backend runtime rather than asking developers to enter personal tokens into forms. Never write tokens directly into template YAML or place secrets in `parameters`.

### 6.3. Custom actions or credential brokers

If built-in actions do not allow selecting isolated credentials as needed, you can design a custom action or an intermediary backend service:

1. Verify the user is signed in and holds permission to run the template.
2. Validate that the template ID, target owner, repository name, and operation match an allowlist.
3. Request the broker to issue a short-lived credential or execute the operation on the backend's behalf.
4. The broker grants permissions solely on the matching organization/repository.
5. Log an audit event containing user, template, target repo, action, and outcome; never log secrets.

A broker must never accept an arbitrary URL or organization and hand out an administrative token. It must validate allowlists, identities, permissions, and normalized inputs.

## 7. Restricting templates and user permissions

SCM credentials are only one control layer. Scaffolder needs additional guardrails to prevent users from abusing templates to create unintended repositories.

### Input controls

- Restrict owners/organizations using an allowlist.
- Validate repository names and project types.
- Prevent users from supplying arbitrary URLs to publish to unexpected hosts.
- Constrain visibility (private/internal/public) per organizational policy.
- Allow selecting only reviewed and maintained templates.

### Action controls

- Install only necessary actions.
- Audit which actions can write to repositories, open PRs, manage secrets, or change settings.
- Never allow templates to accept arbitrary credentials from users.
- Review custom action source code because actions run inside the backend with SCM privileges.
- Separate template-runner permissions from template-administration permissions if your permission model requires it.

### User controls

The permission framework can restrict who is allowed to create tasks, view templates, or execute certain templates/actions by policy. Validate the user context and use the permission framework; never infer authorization solely from a form field value or Group name submitted by a user.

~~~mermaid
flowchart TD
  User["Developer"] --> Auth["Authentication"]
  Auth --> Perm["Backstage permission policy"]
  Perm --> Template["Approved Software Template"]
  Template --> Validate["Validate owner/name/visibility"]
  Validate --> Action["Scaffolder publish action"]
  Action --> Credential["Dedicated write credential"]
  Credential --> SCM["Allowed SCM organization/repositories"]
  Validate -. rejected .-> Deny["Task rejected"]
  Perm -. denied .-> Deny
~~~

## 8. How to verify permission separation

Do not test only that a template succeeds. Verify both permitted operations and denied operations.

| Test | Catalog credential | Scaffolder credential |
| --- | --- | --- |
| Read descriptor in allowed repo | Succeeds | Not needed |
| Read out-of-scope repo | Denied / not discovered | Not needed |
| Create repository | Denied | Succeeds only under permitted owner |
| Write source to target repo | Denied | Succeeds per action |
| Create workflow | Denied | Succeeds only if template permitted and credential holds permission |
| Manage organization/repository settings | Denied | Denied unless explicitly approved use case |

### Configuration and audit verification

1. Inspect the GitHub App permissions or token scopes in the SCM.
2. Confirm Catalog Reader has no write permissions.
3. Confirm Scaffolder Publisher has only approved installation/repository access.
4. Run a test template inside a sandbox organization/repository.
5. Attempt a disallowed owner and verify the task is blocked before calling the SCM.
6. Inspect audit logs to confirm the expected app/bot performed the operation.
7. Verify task logs and backend logs contain no tokens or private keys.
8. Revoke the test credential and verify the system reports clear errors.

Never use production repositories to test destructive or out-of-scope write operations. Use sandboxes and test repositories that can be deleted per procedure.

## 9. Credential storage and lifecycle

### Storage

- Store tokens, App private keys, client secrets, and webhook secrets in a secret manager or runtime secret store.
- Inject only the credentials needed into the respective backend/service.
- Never commit `.env` files, JSON private keys, or YAML containing secrets.
- Never pass secrets via template parameters, task outputs, or logs.
- Restrict secret read access in CI/CD and access to production configs.

Example `.env.example` containing variable names only:

~~~dotenv
GITHUB_CATALOG_READ_TOKEN=
GITHUB_SCAFFOLDER_APP_ID=
GITHUB_SCAFFOLDER_PRIVATE_KEY=
GITHUB_SCAFFOLDER_CLIENT_ID=
GITHUB_SCAFFOLDER_CLIENT_SECRET=
~~~

Variable names are illustrative. Actual secrets must be supplied by a secret manager and accessible only to required consumers.

### Rotation and revocation

1. Create a replacement credential with minimum permissions.
2. Update the secret manager or broker.
3. Reload/deploy the backend per procedure.
4. Test Catalog read and Scaffolder write independently.
5. Revoke the old credential after confirming no consumers remain on it.
6. Check audit logs and update inventory.

If a credential is exposed, revoke/rotate immediately per incident response procedures, inspect audit logs, and remediate Git history/artifacts. Deleting a secret in a newer commit does not remove it from Git history.

### Auditing

You should record:

- Identity of the user who initiated the task.
- Template ID and version.
- Target organization/repository.
- Operation executed.
- App/bot used to call the SCM.
- Timestamp, outcome, and correlation/task ID.

Audit logs must never contain tokens, private keys, client secrets, or sensitive input data.

## 10. Common mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Using one PAT with `repo` scope across all plugins | Catalog also holds broad write credentials | Separate read credentials and write credentials |
| Using a GitHub user login token as the backend token | Confuses auth with SCM integration; hard to manage permissions and lifecycle | Configure dedicated backend credentials |
| Restricting owner in the form while the credential has broad org permissions | Template/action bugs can write elsewhere | Scope installations/tokens at the SCM and validate in backend |
| Assuming `catalog.rules` blocks write access | Confuses ingestion rules with SCM authorization | Use SCM permissions, Backstage permissions, and action policies |
| Letting users enter personal PATs in templates | Secrets leak in forms/tasks/logs and hinder auditing | Use managed app/service credentials |
| Granting Administration to create repositories | Broader permissions than the operation requires | Choose specific repository creation permissions where supported |
| Failing to check workflow permissions | Template publishes source but writing workflows fails | Add Workflows Write only when needed |
| Sharing write credentials across dev and prod | Increases blast radius | Separate credentials and installations by environment |
| Lacking auditing or rotation | Hard to detect abuse; secrets persist too long | Establish owners, expiry, auditing, and rotation |

## 11. Practice exercise

**Scenario:** An organization's Backstage instance needs to:

- Read `catalog-info.yaml` from 150 repositories in the `acme-services` organization.
- Allow developers to run templates creating new private repositories in `acme-services`.
- Have templates write source code and a GitHub Actions workflow.
- Ensure Catalog cannot write to repositories or change organization settings.

**Tasks:**

1. Design a Catalog Reader App and a Scaffolder Publisher App, specifying permissions/repository scope for each.
2. Describe how to install the apps and restrict repository installations.
3. Write the `integrations.github` configuration for the read flow.
4. Design how to supply the write credential specifically to the publish action without placing secrets in template parameters.
5. Restrict owners, visibility, and repository names in templates and backend.
6. Identify the Backstage permissions required for developers to run templates.
7. Design positive and negative tests for both credentials.
8. Create a rotation, revocation, and auditing plan.

**Completion criteria:** Catalog reads permitted repositories but cannot write; Scaffolder creates repositories and workflows per approved templates without touching out-of-scope organizations/repositories. Every write action has user/task/app identities for auditing.

## 12. Pre-deployment checklist

- [ ] Separated Catalog read and Scaffolder write use cases.
- [ ] Catalog credential has only required read permissions.
- [ ] Scaffolder credential has write permissions scoped to specific actions.
- [ ] Repository/organization installation scopes are restricted.
- [ ] Avoided using a write-capable token as the default credential for the entire backend.
- [ ] Templates restrict owners, visibility, repository names, and hosts.
- [ ] Permission framework controls who can run templates.
- [ ] Custom actions validate inputs and user context in the backend.
- [ ] Secrets are provisioned exclusively through a secret manager/runtime/broker.
- [ ] Positive and negative permission tests are in place.
- [ ] Audit logs record actor, template, repo, operation, and app identity.
- [ ] Rotation, revocation, and compromised-credential response processes are defined.

## 13. Key takeaways

Catalog and Scaffolder are two SCM flows with different risk profiles. **Catalog needs read credentials scoped by repository; Scaffolder needs dedicated write credentials scoped by operation and publish target.** SCM permissions govern what the backend can do to repositories; Backstage permissions govern who can trigger actions; template/action policies constrain inputs and workflows. When these three layers are enforced alongside secret management, auditing, and rotation, the portal enables self-service while keeping repository write scope minimal.

## References

- [Backstage — GitHub Integrations](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage — Scaffolder Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Scaffolder Permissions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-operations/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
- [GitHub — Choosing permissions for a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app)
- [GitHub — Managing installations](https://docs.github.com/en/apps/using-github-apps/installing-your-own-github-app)
