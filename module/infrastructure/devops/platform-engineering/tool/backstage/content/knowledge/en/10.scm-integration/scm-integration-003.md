# Distinguishing SCM integration credentials and sign-in auth providers

## Learning objectives

After this lesson, you can:

- Distinguish **SCM integration** configuration in `integrations.*` from **authentication provider** configuration in `auth.providers.*`.
- Explain how service credentials used by Backstage to read/write repositories differ from credentials representing the signed-in user.
- Identify when a GitHub/GitLab integration token, GitHub App, OAuth provider, or `ScmAuthApi` is needed.
- Properly configure flows for reading Catalog metadata, importing repositories, publishing Software Templates, and signing into Backstage.
- Diagnose errors by layer: host mapping, SCM tokens/permissions, OAuth callbacks, sign-in resolvers, and user identities.
- Design least-privilege access, secret management, and credential rotation workflows for a developer portal.

## 1. Why are the two credential types often confused?

Backstage can connect to GitHub, GitLab, Bitbucket, or Azure DevOps to read source code, fetch metadata files, create new repositories, open pull requests, or display repository details. At the same time, Backstage can let developers sign in using their GitHub account or another identity provider.

Both needs may share the same SCM ecosystem, yet they answer two different questions:

- **SCM integration:** Which credential does Backstage need for a plugin or backend service to access a repository/organization on the SCM system?
- **Sign-in auth provider:** Who is accessing the portal, and which Backstage User identity should Backstage map that external identity to?

For example, the portal reads `catalog-info.yaml` from a private repository. The backend needs a credential with repository read permissions. When an engineer opens the portal, they sign in with their organizational account and get mapped to `user:default/alex`. A repository-reading token does not prove the user is Alex; Alex's OAuth login does not automatically grant permission for every backend task to read or write repositories.

**You must distinguish the intended purpose, the identity a credential represents, and where it is consumed.** Some configurations may share the same platform or the same OAuth/GitHub App, but that does not merge the two flows into one.

## 2. Three access layers to recognize

In a Backstage portal with SCM integration, three layers commonly appear:

| Layer | Who does the credential represent? | Purpose | Typical config/consumption site |
| --- | --- | --- | --- |
| **Backend SCM integration credential** | Backstage service or GitHub App installation | Reads content, runs discovery, publishes, or performs SCM operations per granted permissions | `integrations.*`, backend integration/connection services |
| **Auth provider credential** | Backstage application performing an OAuth/OIDC flow with a provider | Authenticates users or requests third-party resource access | `auth.providers.*`, Auth backend |
| **User-delegated SCM credential** | The currently signed-in user | Performs certain SCM operations on behalf of the user | `ScmAuthApi`, OAuth APIs, and frontend plugins like Repository Picker |

A Backstage identity token is yet another type of token: it asserts the user's identity and ownership claims **inside Backstage**. Do not confuse this token with an access token used to call GitHub/GitLab.

~~~mermaid
flowchart TD
    Dev[Developer] -->|OAuth sign-in| Auth[Backstage Auth Provider]
    Auth -->|Sign-in resolver| Identity[Backstage User Identity]
    Identity --> Portal[Backstage Portal]
    Portal -->|Backend service credential| SCM[GitHub / GitLab / Bitbucket]
    Portal -->|User-delegated credential via ScmAuthApi| SCM
    Integration[SCM Integration Config] -->|Token / App installation| SCM
~~~

The diagram illustrates the conceptual flows. Some plugins only use backend credentials; some UI components may request user-delegated permissions; a single OAuth provider can support both sign-in and access delegation if properly configured.

## 3. SCM integration: credentials for Backstage to read or write SCM data

SCM integrations are declared at the root level of `app-config.yaml`, under the `integrations` key. Backstage packages and plugins can use them to read or publish data through external providers.

Public or private GitHub example:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

This is a **GitHub integration** configuration, not a user sign-in configuration. The token is supplied to the backend so components supporting GitHub integration can use it when accessing matching hosts.

For GitHub Enterprise:

~~~yaml
integrations:
  github:
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_TOKEN}
~~~

The `host`, `apiBaseUrl`, `rawBaseUrl`, and `token` fields help Backstage identify the SCM host and access API/raw content. Use exact URLs matching your organization's GitHub Enterprise setup.

### 3.1. Where are integration credentials used?

Common usages:

- **Catalog URL reader:** reads `catalog-info.yaml` or descriptor files from private repositories.
- **Catalog discovery/import:** discovers repositories, fetches metadata, and registers entities through the import workflow.
- **TechDocs:** reads documentation content from SCM during build or publishing pipelines, depending on configuration.
- **Software Templates / Scaffolder:** creates repositories, pushes starter content, creates pull requests, or configures repositories per the actions used.
- **Other SCM/DevOps plugins:** read commits, branches, pull requests, or repository metadata if the plugin integrates with that provider.

Not every plugin automatically uses every integration type. Check the documentation and credential mechanism supported by each specific plugin.

### 3.2. Choosing a token or GitHub App?

For GitHub, Backstage supports Personal Access Tokens (PATs) and GitHub Apps for backend integration.

| Authentication method | Characteristics | When appropriate |
| --- | --- | --- |
| PAT | Quick to set up; permissions depend on account/token and granted scopes | Testing or a small, tightly scoped integration |
| GitHub App | Has installations, per-repository/organization permissions, and installation tokens with separate lifecycles | Production integrations needing clear permissions, org-level management, and tight scoping |

A GitHub App is generally better suited for organization-scale backend integrations because permissions can be scoped per installation and repository. Backstage uses App credentials to obtain installation tokens; static App credentials are not installation tokens used directly for every API call.

Example configuring App credentials via an include file:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app-credentials.yaml
~~~

The included file contains sensitive data and must not be committed to version control. You can use a secret manager or environment variables to supply the required fields. Never place private keys, client secrets, or real tokens in examples, documentation, or logs.

### 3.3. Integration permission scope

Tokens must have the right permissions for the task rather than broad permissions "just in case."

For example:

- Reading Component metadata from private repositories requires the corresponding repository read permission.
- Reading Users/Groups or organization data requires appropriate organization read permission.
- Template publishing may require repository write permission; if a template creates GitHub Actions workflows, workflow-related permissions may also be needed.
- Creating pull requests or updating repositories must be granted the corresponding write permissions.

Exact scopes/permissions depend on token type, GitHub App/PAT type, provider, and actions used. Consult provider documentation to determine least-privilege permissions.

## 4. Auth provider: authenticating users and creating a Backstage identity

Authentication providers are declared under `auth.providers`. For GitHub:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

This is a **GitHub authentication provider** configuration. `clientId` and `clientSecret` are used in the OAuth flow; the callback URL must match the OAuth/GitHub App configuration on GitHub. The `environment` value selects the matching configuration block.

When a user signs in, the high-level flow is:

1. Frontend displays the GitHub sign-in option.
2. Auth backend initiates the OAuth flow and redirects the user to GitHub.
3. GitHub authenticates the user and redirects the result back to Backstage's callback.
4. Auth provider verifies the response and returns the external profile/identity.
5. **Sign-in resolver** maps the external identity to a User identity in Backstage.
6. Auth backend issues a Backstage token; the frontend uses that token when calling Backstage APIs.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant G as GitHub
    participant C as Software Catalog
    U->>F: Select Sign in with GitHub
    F->>A: Start OAuth flow
    A->>G: Authorization request
    G->>U: Authenticate / consent
    U->>G: Complete
    G->>A: OAuth callback
    A->>A: Verify profile
    A->>C: Resolver looks up User (if using Catalog)
    C-->>A: User entity / ownership
    A-->>F: Backstage identity token
    F-->>U: Render portal
~~~

### 4.1. A sign-in resolver is not an SCM integration

A resolver determines which Backstage user corresponds to an external identity. For example, a resolver may use the GitHub user ID to find a User entity with a matching annotation, or use a suitable profile attribute per organizational policy.

With the `userIdMatchingUserEntityAnnotation` resolver, the User entity needs the `github.com/user-id` annotation containing the stable GitHub user ID. Illustrative example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex
  annotations:
    github.com/user-id: '1234567'
spec:
  profile:
    displayName: Alex
  memberOf:
    - team-platform
~~~

`1234567` is an example value; use the real ID from GitHub and ensure annotations are managed from a trusted organizational data source.

A Backstage identity typically consists of:

- **User entity reference:** identifies the user in the Catalog, such as `user:default/alex`.
- **Ownership references:** entities the user is considered to own, such as the User itself and the Groups they belong to.

A Backstage token identifies the user within the Backstage ecosystem. It is not a GitHub token for cloning repositories or calling the GitHub REST API.

For GitHub, resolvers based on immutable user IDs are generally safer than matching mutable usernames alone. If using email, ensure the email is verified by the provider or sourced from a trusted organizational directory; simply finding a User entity with the same email is insufficient to prove the signing-in user owns that email.

### 4.2. An auth provider can be used for access delegation without sign-in

This is a common source of confusion: auth providers in Backstage serve two purposes:

1. **Sign-in and user identity resolution.**
2. **Access delegation:** obtaining permission to access third-party resources on behalf of the user.

By default, an auth provider is configured for access delegation. To use it for sign-in, you must enable sign-in and configure a resolver. Therefore, the presence of `auth.providers.github` does not automatically mean GitHub is the portal's login method.

A provider can be used to grant access to GitHub when users select repositories, while Backstage's primary login method is Azure, Okta, or another IdP.

## 5. `ScmAuthApi`: the bridge between user auth and SCM operations

Beyond backend integration credentials, some frontend flows must perform SCM operations under the current user's permissions. For example:

- Repository Picker in Scaffolder needs to list repositories the user can access.
- Catalog Import lets users browse and select repositories to import.
- A frontend plugin needs to fetch credentials suitable for a specific SCM URL.

Backstage provides `ScmAuthApi` to request SCM credentials based on the resource being accessed. This API abstracts differences across GitHub, GitLab, Azure DevOps, Bitbucket Cloud, and Bitbucket Server.

Usage example:

~~~ts
const credentials = await scmAuthApi.getCredentials({
  url: 'https://github.com/acme/checkout-api',
});
~~~

This illustrates how to request credentials for an SCM URL. You can pass `additionalScope.repoWrite` when an operation requires repository write access; only request write scopes when genuinely needed. The API also provides options for optional sign-in or opening an OAuth popup directly.

### 5.1. Which auth providers does `ScmAuthApi` rely on?

An implementation of `ScmAuthApi` combines OAuth APIs to fetch credentials for each SCM. For instance, you can configure the GitHub OAuth API for public GitHub and another API for a GitHub Enterprise host.

In the New Frontend System, default configurations may be registered automatically for common SCM providers. For legacy apps or apps needing to restrict/customize providers, you may need to register the `ScmAuthApi` factory explicitly. Check the documentation for your project's frontend system and Backstage version.

Key distinctions:

- `integrations.github.token` is a backend integration credential.
- `auth.providers.github` configures the OAuth provider.
- `ScmAuthApi` uses auth APIs to obtain user/resource-scoped SCM credentials when requested by plugins.

The three concepts work together but do not replace each other.

### 5.2. When to use backend integration vs. user delegation?

| Requirement | Typically suitable credential approach | Reason |
| --- | --- | --- |
| Backend reads `catalog-info.yaml` from configured repositories | SCM integration | Background task requires service permissions |
| Backend discovers repositories in an organization | SCM integration or dedicated provider | Sync task executed by Backstage service |
| User selects a repository in Repository Picker | `ScmAuthApi` and auth provider | Repository list may depend on user's permissions |
| Scaffolder creates repositories using an integration account | SCM integration credential | Creation task runs under service identity |
| Scaffolder creates/publishes on behalf of the user | User-delegated credential if supported by action | Operation permissions tied to user account |
| User signs into Backstage | Auth provider + sign-in resolver | Needs to issue a Backstage identity |

Not all Scaffolder actions automatically use the same credential source. Some actions use integration credentials; some flows use tokens granted via `ScmAuthApi`; some plugins support multiple modes. Read the credential requirements of each specific action.

## 6. Placing both configs side by side to avoid confusion

An application can contain both blocks:

~~~yaml
# Backend credential for reading/writing SCM data
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}

# OAuth provider for authenticating users
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The two groups of environment variables are named differently on purpose:

- `GITHUB_INTEGRATION_TOKEN` represents the credential the backend uses to access GitHub via the integration config.
- `AUTH_GITHUB_CLIENT_ID` and `AUTH_GITHUB_CLIENT_SECRET` identify the OAuth client used in the auth flow.

In production, supply these secrets through a secret manager or your deployment platform's secret system. Never commit real values to Git, never expose backend tokens in frontend config, and never print them to logs.

### 6.1. Using a GitHub App for integration

A GitHub App integration can be configured separately with App ID, Client ID, Client Secret, private key, and related details. Backstage uses that information to obtain appropriate installation tokens. An App integration configuration does not replace a sign-in resolver.

A GitHub App can also be used in an auth provider configuration per the GitHub provider guide, but you must distinguish:

- App callbacks and OAuth flows serve user sign-in.
- App installations and repository permissions serve backend integrations.

Permissions, callback URLs, and token lifecycles for the two flows serve different purposes. Never copy one config block and assume it automatically satisfies both.

## 7. Matrix for selecting the right credential by task

| Task | `integrations.*` | `auth.providers.*` | `ScmAuthApi` |
| --- | --- | --- | --- |
| Read private repositories in backend | Typically required | Does not replace integration | Not necessarily |
| Sign into portal with GitHub | No | Required | No |
| Issue Backstage User identity | No | Requires provider + resolver | No |
| Read repositories under user permissions in UI | May not suffice | Requires provider supporting delegation | Usually the API layer used to obtain credentials |
| Catalog import selecting repositories | Backend integration for read/import; UI may need user delegation | May need provider delegation | May be used by the plugin |
| Publish template using service credential | Typically required | Not necessarily | Not necessarily |
| Publish template on behalf of user | Depends on action | Requires provider supporting access delegation | May be used |

This is a directional guide rather than a rigid contract for every plugin. Verify specific actions, providers, and versions.

## 8. Procedure for configuring SCM integration and sign-in

### Step 1 — List SCM tasks

Clearly list what the portal needs to do: read metadata, discover repositories, display branches/pull requests, create repositories, push code, create pull requests, or read CI status. Which tasks run in the background, and which require user permissions?

### Step 2 — Choose the SCM integration

Declare hosts and endpoints for GitHub/GitLab/Bitbucket/Azure DevOps under `integrations.*`. Select PAT, GitHub App, or a credential mechanism supported by the provider. Define organization/repository scopes and minimum permissions.

### Step 3 — Configure the auth provider

Select the IdP or provider for authenticating users. Declare `auth.providers.<provider>.<environment>`, callback URLs, and client credentials per provider docs. If using the provider for sign-in, configure sign-in resolvers to map external identities to Backstage User identities.

### Step 4 — Configure user-delegated SCM access if needed

If Repository Picker or plugins need SCM access under user permissions, verify `ScmAuthApi` and the corresponding provider APIs. Ensure the frontend has the provider API, the auth backend has registered the provider, and scopes suffice for the tasks.

### Step 5 — Validate configuration and permissions

- Run `yarn backstage-cli config:check --strict`.
- Confirm URL hosts match integration configuration.
- Test actual read/write permissions on a test repository.
- Verify OAuth callbacks, scopes, and resolvers.
- Verify users map to the right Catalog entities and ownership claims.
- Test operations with a user account holding the lowest necessary permissions.

### Step 6 — Operate and rotate credentials

Monitor expirations for PATs, GitHub App keys, OAuth client secrets, and installation permissions. Assign owners, define secret replacement workflows, verify post-rotation health, and revoke old credentials. Never leave tokens valid indefinitely or rely on a shared personal token belonging to a departed employee.

## 9. End-to-end example: reading Catalog metadata and enabling user sign-in

Suppose Acme Corp runs GitHub Enterprise at `ghe.acme.example`. The portal needs to:

1. Read `catalog-info.yaml` from private repositories.
2. Let engineers sign in using GitHub Enterprise.
3. When creating projects, allow choosing repositories the engineer has access to.

### 9.1. SCM integration for backend

~~~yaml
integrations:
  github:
    - host: ghe.acme.example
      apiBaseUrl: https://ghe.acme.example/api/v3
      rawBaseUrl: https://ghe.acme.example/raw
      token: ${GHE_BACKSTAGE_READ_TOKEN}
~~~

This credential is granted read permissions for repositories to be imported. If Scaffolder needs to write under a service identity, use a credential/installation with write permissions scoped separately as needed.

### 9.2. Auth provider for sign-in

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        enterpriseInstanceUrl: https://ghe.acme.example
        clientId: ${GHE_OAUTH_CLIENT_ID}
        clientSecret: ${GHE_OAUTH_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The callback URL in the OAuth/GitHub App configuration must point to the corresponding auth backend. The resolver config must match the GitHub user-identifying annotation on User entities in the Catalog. Verify exact field names and resolvers against the GitHub provider docs in use.

### 9.3. User-delegated repository selection

Repository Picker requires the current user's credential. The frontend needs `ScmAuthApi` configured with the GitHub Enterprise auth API matching host `ghe.acme.example`. The auth backend needs the corresponding provider and sufficient scopes to list repositories the user is permitted to see.

If only `integrations.github.token` is configured, Repository Picker will not automatically know which user account is selecting repositories. If only OAuth sign-in is configured, the backend Catalog URL reader does not automatically gain read access to every private repository. You must properly configure every flow actually used by your tasks.

## 10. Troubleshooting by symptom

| Symptom | Layer to check first | Investigation questions |
| --- | --- | --- |
| Catalog cannot read file from private repo | `integrations.*` | Does host match URL? Does Token/App have repo read access? Are raw/API URLs accurate? |
| Catalog discovery finds no repositories | Integration/discovery provider | Does token have org permissions? Is provider filtering org/repo? Is host mapping right? |
| Users cannot sign in | `auth.providers.*` and auth backend | Are callback, client ID/secret, provider module, and `signIn` config correct? |
| Login succeeds but fails to resolve identity | Sign-in resolver and Catalog User | Does User entity exist? Do annotation/user ID match? Does resolver check the right attribute? |
| Repository Picker lists no repos | `ScmAuthApi` and user delegation | Does frontend API factory/provider match host? Are OAuth scopes sufficient? |
| Scaffolder fails to create repository | Specific action's credentials | Does action use integration token or user token? Does it have repo/branch/workflow create rights? |
| Reads public repos but fails on private repos | Integration credential | Is token attached to the right host? Do permissions cover the repository? |
| GitHub API rate limit or 403 | Token/App permissions | Is token expired? Is App installed on org/repo? Are permissions and quotas appropriate? |
| Cannot connect to GitHub Enterprise | Host/API/raw URLs | Are `host`, `apiBaseUrl`, `rawBaseUrl`, TLS, and DNS accurate? |

Do not modify `auth.providers` when the actual error is the backend lacking permission to read a repository. Likewise, increasing integration token permissions will not fix login callback or resolver failures.

## 11. Security and credential governance

SCM integration credentials may carry read or write permissions across many repositories. If leaked, the blast radius can exceed that of a normal user account. Auth client secrets are also critical secrets because they can affect the OAuth flow.

Principles to apply:

1. **Separate credentials by purpose:** reading the Catalog, publishing templates, and signing in do not need to share the same secret.
2. **Least privilege:** grant access only for needed organizations/repositories and operations.
3. **Use GitHub Apps where appropriate:** prefer repository-level installations and permissions for backend automation.
4. **Store secrets outside repositories:** use a secret manager, runtime environment, or protected mounted files.
5. **Never expose secrets to the frontend:** the frontend only receives configurations marked frontend-visible; never expose PATs, private keys, or client secrets.
6. **Rotate and revoke:** enforce expiration schedules, monitor expiring credentials, and revoke compromised credentials immediately.
7. **Review resolvers carefully:** resolvers help decide who can sign in and which identity/ownership they assume.
8. **Avoid unnecessary multiple resolvers:** configuring multiple resolvers for the same provider can increase account mismatch or account hijacking risks.
9. **Do not confuse authentication with authorization:** successful sign-in does not automatically grant permission to publish, deploy, or read every repository.

Backstage Auth protects APIs and identities according to backend configuration. Actual access to the SCM is still governed by the SCM provider based on the corresponding credentials, installations, and permissions.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| `integrations.github.token` is the user's GitHub login token | It is a backend integration credential |
| Having `auth.providers.github` automatically enables GitHub sign-in on the portal | Sign-in requires configuring the frontend sign-in page and sign-in resolvers |
| Successful OAuth login lets the Catalog backend read every private repo | The backend needs an integration credential or an action-supported credential mechanism |
| A Backstage identity token can directly call the GitHub API | It identifies users inside Backstage, not an SCM access token |
| `ScmAuthApi` and `ScmIntegrationsApi` are the same API | One obtains credentials per SCM resource; the other provides integration/host info and provider configs |
| All Scaffolder actions use the same token | Credential source depends on the action and how it is configured |
| Sharing one PAT across all plugins is easier to operate | It increases the blast radius and complicates permission auditing |
| Having a User entity in the Catalog means that person has GitHub permissions | Catalog identity and SCM permissions are two separate authorization systems |
| Rotating the OAuth client secret automatically updates integration tokens | The two flows have separate credential lifecycles; rotate the right secret |

## 13. Practice exercises

### Exercise A — Classify credentials

A Backstage portal has these variables:

~~~text
GITHUB_INTEGRATION_TOKEN
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
GHE_APP_PRIVATE_KEY
~~~

Tasks:

1. Classify which variables belong to SCM integration and which belong to the OAuth/auth provider.
2. Explain why a GitHub App private key is not a Backstage user identity token.
3. State which variables can be used to fetch repository content from the backend.
4. Explain why no token or private key should ever be included in frontend bundles.

### Exercise B — Diagnose a Catalog import failure

A user signs into Backstage using Azure AD. They open Catalog Import, enter a private GitHub repository URL, and fail to load `catalog-info.yaml`.

Tasks:

1. Why should you not start troubleshooting by changing the Azure AD sign-in resolver?
2. Which fields under `integrations.github` should be checked?
3. If the UI needs to browse repositories under the user's permissions, which additional API must be checked?
4. Distinguish the credential used by the backend to read the URL from the credential requested by Repository Picker.

### Exercise C — Design a sign-in resolver

An organization uses GitHub Enterprise for sign-in. The Catalog contains User entities with annotations holding GitHub user IDs.

Tasks:

1. Describe the OAuth callback and the role of the auth backend.
2. Select an appropriate resolver based on an immutable user ID.
3. Explain what information a Backstage identity token contains.
4. State the risk of matching unverified email addresses alone to look up User entities.

### Exercise D — Scope permissions for template publishing

A Software Template creates repositories and workflows. The platform team considers using an integration PAT or user tokens.

Tasks:

1. Identify which actions need read permission, repository creation permission, and workflow write permission.
2. Compare service credentials with user-delegated credentials.
3. Propose how to use a GitHub App and restrict repository installations.
4. Outline how to rotate credentials without disrupting active templates.

## 14. Key takeaways

`integrations.*` describes how Backstage connects to SCMs to read or publish data; `auth.providers.*` describes how Backstage performs OAuth/OIDC with an identity provider or requests third-party access. When using a provider for sign-in, configure a sign-in resolver to issue Backstage user identities. When plugins require user-scoped SCM credentials, `ScmAuthApi` is the proper abstraction layer.

Before troubleshooting failures, identify **which task is failing, who the credential represents, and which component consumes that credential**. Properly separating flows keeps Catalog repository reads reliable, Software Templates publishing securely, and users signing in with accurate identities and ownership.

## Official reference documentation

- [Integrations Overview](https://backstage.io/docs/integrations/)
- [GitHub Locations and Integration Configuration](https://backstage.io/docs/integrations/github/locations/)
- [GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [ScmAuthApi API Reference](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html)
