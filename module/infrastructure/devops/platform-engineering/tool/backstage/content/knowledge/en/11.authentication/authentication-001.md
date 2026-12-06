# Distinguishing Backstage Sign-In and External Service Access Delegation

## 1. Why Distinguish Authentication and Authorization?

A developer portal typically connects many systems: GitHub/GitLab, CI/CD, cloud platforms, Kubernetes, identity management systems, and internal APIs. Developers need to sign in to Backstage to obtain a unified identity, while actions such as reading private repositories, viewing pipeline status, creating repositories, or calling deployment APIs also require permissions in the target systems.

Two distinct questions need to be answered:

- **Authentication:** who is accessing the system? For example, a user signs in with GitHub or Microsoft Entra ID and Backstage identifies them as `user:default/alice`.
- **Authorization:** what is that identity allowed to do, and on which resources? For example, Alice can view the Catalog, but only the Platform group is allowed to run a template that creates a production cluster.

In the **DEVOPS_BACKSTAGE** module, Backstage combines the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps plugins into a self-service experience. A successful sign-in only establishes an identity within Backstage. It does not automatically grant permission to run every Software Template, read every private repository, or perform administrative operations in the cloud.

Backstage also provides mechanisms for **external service access delegation** and **service-to-service authentication**. These flows differ from user sign-in as well. Understanding these boundaries helps prevent misusing tokens, granting overly broad permissions, or accidentally exposing backend secrets to the frontend.

## 2. Four Common Authentication Flows

| Flow | Authenticated Principal | What Is the Credential Used For? | Example |
| --- | --- | --- | --- |
| User sign-in | Human user | Establishing a Backstage identity | Alice signs in via GitHub or Entra ID |
| User-to-service delegation | User toward an external service | Calling an external service on behalf of the user with granted scopes | Frontend obtains an OAuth access token to call a Git provider |
| Backend service-to-service | Backend plugin or service | Authenticating calls between plugins/backends | Portal plugin calls the Catalog backend |
| Machine/external caller | CI/CD, webhook, or external system | Calling an allowed Backstage endpoint | A pipeline sends a completion event to the Events plugin |

Authorization is the layer that decides whether to permit an action and can be applied in each flow. For example, a valid user token can still be denied by a permission policy when running a production template.

```mermaid
flowchart TD
    U[User] -->|OAuth / OIDC sign-in| IDP[Identity Provider]
    IDP -->|Verified identity| AUTH[Backstage Auth Backend]
    AUTH -->|Backstage user identity/token| APP[Backstage Frontend]
    APP -->|Request with user identity| BE[Backstage Backend Plugin]
    BE -->|Check policy| PERM[Permission Framework]
    PERM -->|ALLOW / DENY / CONDITIONAL| BE
    BE -->|Delegated token or service credential| EXT[Git / CI-CD / Cloud API]
    CI[CI/CD or webhook] -->|Machine credential| BE
```

## 3. Authentication Providers and the `auth` Plugin

Backstage provides the `auth` backend plugin to handle OAuth/OIDC flows and built-in sign-in methods. Common providers include GitHub, GitLab, Google, Microsoft/Azure, Okta, Auth0, Cloudflare Access, and many others. Each provider has its own configuration for client ID, client secret, callback, scopes, and profile.

Providers are configured under the `auth.providers` section of `app-config.yaml`. GitHub example:

```yaml
auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

`auth.environment` selects the corresponding environment block under the provider, such as `development` or `production`. You can declare multiple providers and multiple environments, but only enable the providers you need.

With the new backend system, you need to register the Auth backend and the corresponding provider module. GitHub example:

```ts
// packages/backend/src/index.ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

backend.start();
```

The provider package must be added to the backend's dependencies. Other providers have corresponding modules/packages; follow the exact instructions for the provider and Backstage version in use. Projects using the legacy backend have a different registration pattern, so do not copy the new backend entrypoint directly into a legacy project.

## 4. Sign-In and Sign-In Resolvers

After the Identity Provider authenticates a user successfully, Backstage needs to map the external identity to a **Backstage user identity**. This task is handled by a sign-in resolver.

For example, GitHub returns a user ID/login. The resolver must determine which User entity in the Catalog corresponds to that login and issue a Backstage token for that entity. Illustrative configuration:

```yaml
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
```

`userIdMatchingUserEntityAnnotation` is a resolver for GitHub. Available resolvers depend on the provider. Some generic resolvers can match an email against the User entity's profile email or use the local part of an email as the User name. Do not choose a resolver solely for convenience; verify whether the external identity is stable, unique, and verified.

### User Entities and Group Membership

A Backstage identity consists of an entity reference representing the user and a set of ownership references. Example:

```text
sub: user:default/alice
ownership references:
  - user:default/alice
  - group:default/platform-team
  - group:default/developer-experience
```

User entities can be stored in the Software Catalog along with Groups and `memberOf` relations. This helps the resolver locate the right user and determine membership for permission policies. Some resolvers require the User entity to exist in the Catalog; if no matching data is found, sign-in can fail with an identity resolution error.

A Backstage token is a JWT containing identity information. `sub` represents the user entity reference; ownership information is exposed according to the backend system mechanism and the corresponding user info API. Entity references should be in full form such as `user:default/alice` and `group:default/platform-team`, without relying on short names that omit the namespace.

### Configuring Resolvers Safely

- Configure only the resolvers needed for providers used for sign-in; the resolver is part of deciding who enters the portal and under which identity.
- Avoid multiple resolvers that could map the same external account to different Backstage identities, as this can create account hijacking risks.
- If using an email resolver, trust only emails verified by the provider or provisioned from a trusted organizational source.
- If using `emailLocalPartMatchingUserEntityName`, restrict `allowedDomains` to organizational domains.
- Do not enable options that allow sign-in without a User entity in the Catalog unless you have an equivalently secure way to verify users.
- Do not infer owners/groups from email strings without checking an authoritative directory source.

Domain restriction example:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailLocalPartMatchingUserEntityName
              allowedDomains:
                - acme.example
```

This is an illustrative example; domains and resolvers must match actual identity data. Do not use this sample domain in production.

## 5. Guest Authentication Is for Development Only

Apps scaffolded with `@backstage/create-app` often include a guest provider for quick startup. The guest provider makes all users share a single `guest` identity, which is useful for local development or isolated demos.

Guest auth is not a production sign-in model. When multiple users share one identity, Backstage cannot reliably distinguish individual ownership and permissions. Some guest providers also refuse to operate in production environments.

Before deploying a real portal, choose a provider suited to your organization's identity platform, configure resolvers, and verify membership. Do not leave guest sign-in as an unconditional fallback if the primary sign-in provider fails.

## 6. Authentication Does Not Equal Authorization

Authentication answers **who is accessing**. Authorization answers **what actions that identity can perform on which resources**.

Examples in a developer portal:

| User | Signed In? | Action | Desired Authorization Decision |
| --- | --- | --- | --- |
| Alice, Platform Team member | Yes | View Component Catalog | Allow |
| Alice | Yes | Run template to create an experimental service | Allow if policy permits |
| Alice | Yes | Delete production cluster | Deny if lacking operations permissions |
| Bob, member of another team | Yes | Edit metadata of a Platform-owned service | Deny or require approval workflow |
| CI/CD webhook with machine token | Has machine credential | Send events to granted Events endpoint | Allow only the restricted plugin/action |

The Backstage Permission Framework lets you define permissions, policies, and how plugins enforce decisions. Policies can be based on RBAC, ABAC, or custom logic. Plugins are responsible for declaring permissions and enforcing results; the policy decides allow, deny, or conditional.

### Permission Framework

A permission represents an action such as reading an entity, running a Software Template, or operating on a resource. A central policy receives user and permission information and returns a decision. For resource permissions, the policy can return conditions for the plugin to evaluate per resource.

```mermaid
flowchart LR
    U[User request] --> P[Plugin backend]
    P -->|Permission + identity| F[Permission Framework]
    F -->|Policy decision| P
    P -->|ALLOW| A[Execute business logic]
    P -->|DENY| D[Deny]
    P -->|CONDITIONAL| R[Evaluate rule on resource]
    R --> A
    R --> D
```

Enabling authentication does not automatically create granular policies. If authorization by owner, group, or environment is required, you must enable and configure the permission framework, provide accurate group membership, and ensure backend plugins actually enforce permissions.

Configuration snippet example:

```yaml
permission:
  enabled: true
```

The backend needs to register the permission backend and a policy module appropriate for the project version. Do not use an allow-all policy as a production policy when the goal is to restrict access; if no real policy is in place yet, clearly recognize that actions may remain broadly permitted.

## 7. Delegating External Service Access on Behalf of Users

Some operations need to execute with the user's own permissions in an external system. For example, Alice signs in to Backstage and then opens a private GitHub repository that Alice has read access to, or triggers a CI/CD build re-run under Alice's identity.

This is **access delegation**. A Backstage Auth Provider can obtain an OAuth access token from the provider and supply it to a frontend plugin or backend flow. The token represents the user's permissions in the external system, typically with scopes and lifetimes defined by the provider.

Overview flow:

1. The user signs in or connects the provider through an OAuth flow.
2. Backstage receives an external access token from the provider.
3. A plugin requests a token with the appropriate scopes when performing an action.
4. The request is sent directly to the external service or through a backend plugin.
5. The external service checks the token, scopes, and the user's actual permissions.

For example, a plugin uses the GitHub Auth API to obtain an access token for requests to the GitHub API. On the frontend, provider API refs typically end with `AuthApiRef`, such as `githubAuthApiRef`. The exact way to obtain a token depends on the frontend system, provider, and packages in use.

Key point: **a Backstage sign-in token and an external OAuth access token are two different credentials**. The Backstage token proves user identity within Backstage; the external access token authorizes API calls to the provider. Do not send a Backstage token to GitHub expecting GitHub to accept it, and do not store external tokens in `catalog-info.yaml`.

### Delegation vs. Backend Integration Credentials

Not every integration needs to act on behalf of a user. For instance, the Catalog backend periodically reads metadata from repositories using a GitHub App or a service credential managed by the platform team. That is backend-to-service access using the application's identity, not Alice's token.

| Criterion | Delegated User Access | Backend Service Credential |
| --- | --- | --- |
| Principal in external system | Human user | Application / service account |
| Permissions depend on | User's permissions and granted scopes | Permissions granted to the workload |
| Where used | Frontend or backend depending on supported flow | Backend runtime |
| Best suited for | Personal actions, per-user resource access | Background jobs, Catalog sync, webhooks, system integrations |
| Primary risks | Overly broad scopes, exposed or long-lived tokens | Over-privileged service credential, multiple users sharing backend permissions |

Choose the model according to business requirements. If an action must respect each user's individual permissions in the external system, delegated access is usually more appropriate. If it is a background task owned by the portal itself, a dedicated service identity with least privilege is usually better.

## 8. Authentication Between Backend Plugins

Backend plugins can call one another—for example, a Portal plugin fetching entities from Catalog or a TechDocs plugin calling another service. With the new backend system, Backstage provides the `auth` and `httpAuth` core services to issue and verify inter-plugin tokens.

Example in a request handler, extracting the caller's credentials and creating a token for Catalog:

```ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
```

If the request is initiated entirely by the service itself, not representing a user/caller, use the plugin's own service credentials:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

The token is sent to the target backend plugin via the `Authorization: Bearer ...` header. The token carries source/target plugin information and is verified using the calling plugin's public keys. This mechanism distinguishes forwarded user requests from service-initiated requests.

Do not disable inter-plugin authentication by default with `backend.auth.dangerouslyDisableDefaultAuthPolicy` just to work around API call errors. Disabling this removes a protective layer from backend plugins; only consider it in special situations with compensating ingress/network boundaries and an explicit risk assessment.

## 9. Authenticating Calls from CI/CD or External Systems to Backstage

Some external systems need to call Backstage APIs, such as CI/CD sending webhooks, automation reporting deployment status, or an operations tool calling the Events plugin. These are **external machine callers**, not user sign-ins and not plugin-to-plugin auth.

Backstage supports configuring external access, including static tokens for simple callers:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_BACKSTAGE_TOKEN}
          subject: cicd-deployment-events
        accessRestrictions:
          - plugin: events
```

This example restricts the token to the `events` plugin. The plugin name, token, and endpoint configuration must match the actual integration. Static tokens should be long, random, stored in the CI/CD secret manager, rotated, and granted only to the necessary plugins.

If the external system supports identity federation or stronger authentication mechanisms, evaluate an appropriate provider instead of creating a shared non-expiring token. Do not embed machine tokens in the frontend or pipeline logs. A machine identity does not have user membership; if actions must be controlled per user, identity must be passed/delegated explicitly and verified.

## 10. Sign-In via Reverse Proxy

Backstage can receive identity from an authenticating reverse proxy such as AWS ALB, Google IAP, or Cloudflare Access. In this setup, the proxy performs authentication upfront and forwards identity information to Backstage via the corresponding provider.

Some proxy auth providers verify signatures on forwarded requests, while others rely on headers set by the proxy. You must configure the trust boundary properly: the backend must only accept traffic from trusted proxies, the proxy must strip client-supplied identity headers, and the provider must verify the request source as documented.

Do not leave backend auth endpoints directly reachable from the Internet when relying on proxy-injected headers without signature verification. When using OAuth2 Proxy or a custom proxy, lock down direct access to auth endpoints and ensure requests cannot spoof identity headers.

Backstage is primarily designed to be deployed in protected environments. If the portal is exposed to a public network, you need reverse proxy/ingress protection, rate limiting, TLS, network policies, and a threat model review. Requiring sign-in does not by itself protect static frontend bundles from direct access.

## 11. Protecting Credentials and Sensitive Data

Credentials are among Backstage's most sensitive assets because backend plugins can use them to access Git, CI/CD, cloud platforms, or internal systems.

- Store client secrets, service tokens, and private keys in a secret manager or runtime environment variables.
- Never put secrets in committed `app-config.yaml` files, frontend config, React props, URL queries, template parameters, or entity annotations.
- Grant minimal scopes per provider and workload; separate read credentials from write credentials where possible.
- Never log access tokens, refresh tokens, cookies, Authorization headers, or response bodies containing credentials.
- Set expiration, rotation, and revocation procedures; respond immediately if a secret exposure is detected.
- Control who can modify auth config, sign-in resolvers, and permission policies, as these changes directly affect access control.
- Review third-party plugins and dependencies; backend plugins running on the same host can access configuration and secrets exposed to that host.
- Use TLS for frontend/backend, auth callbacks, and connections to external services; verify cookies, proxy settings, and redirect URIs against production domains.

Do not reuse a single admin token across all plugins just to reduce configuration steps. Each workload should have its own identity and only the permissions required for its task.

## 12. Authentication and Authorization Configuration Workflow

An implementation workflow can follow this order:

```mermaid
flowchart TD
    A[Choose Identity Provider] --> B[Configure auth provider and secrets]
    B --> C[Register auth backend/provider module]
    C --> D[Design sign-in resolver]
    D --> E[Sync Users and Groups into Catalog]
    E --> F[Configure frontend SignInPage]
    F --> G[Test sign-in and Backstage identity]
    G --> H[Enable Permission Framework]
    H --> I[Write policy and plugin enforcement]
    I --> J[Design delegated/service credentials]
    J --> K[Test positive, negative, and token rotation]
```

Each step should be verified individually:

1. Select a primary provider for sign-in; decide on the authoritative source for Users/Groups.
2. Configure the provider and secrets per environment; register the provider module in the backend.
3. Choose an appropriate sign-in resolver; verify mapping and ownership references.
4. Configure the frontend SignInPage with the matching provider and proper callback URL.
5. Test sign-in, logout, session refresh, and the case where a user does not exist in the Catalog.
6. Enable the Permission Framework and install an appropriate policy module; define permissions for Catalog, Scaffolder, and internal plugins.
7. Decide whether each external API uses a delegated user token or a backend service credential.
8. Configure service-to-service auth and external machine access if external callers exist.
9. Test both allowed and denied cases; verify tokens do not exceed intended scopes.
10. Finalize rotation, auditing, alerting, and credential revocation procedures.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Provider not configured for sign-in | `signIn.resolvers` missing or misconfigured | Check provider config and run config check |
| OAuth callback error | Wrong callback URL, client ID/secret, environment, or proxy URL | Match redirect URI with provider config and `auth.environment` |
| Sign-in succeeds but identity fails to resolve | User entity not found or resolver mismatch | Sync Users/Groups from authoritative source; verify entity reference and annotations |
| User signs in but ownership is wrong | Incorrect group membership or ownership references | Check directory provider, `memberOf` relations, and resolver |
| Email resolver maps wrong user | Unverified, mutable, or non-unique email | Use stable provider ID or trusted email source and domain allowlist |
| Guest identity appears in production | Guest provider or development SignInPage not removed | Configure production provider and remove guest from production flows |
| Signed-in user can still do everything | Permission Framework disabled, allow-all policy, or plugin lacks enforcement | Check permission backend, policy, and plugin enforcement |
| Frontend external API call returns `401` | Delegated token not requested or expired/wrong audience | Check provider Auth API, scopes, and refresh flow |
| Backend reads external API but user lacks access | Backend uses shared service credential instead of user | Switch to delegated access if per-user permissions are needed, or enforce permissions in Backstage |
| Inter-plugin backend call returns `401` | Missing plugin-to-plugin token or wrong target plugin ID | Use `auth`/`httpAuth` core services and exact `targetPluginId` |
| CI/CD call to Backstage is rejected | Missing/invalid external access token or plugin restriction mismatch | Check subject, token, and access restriction; do not widen permissions globally |
| Sign-in popup does not complete | Misconfigured cookie, popup, callback, proxy, or TLS | Check browser console, auth backend logs, and provider `/start` endpoint |

When investigating, isolate errors by stage: **provider authentication → sign-in resolver → Backstage identity → permission decision → external service credential → target system authorization**. Do not rotate tokens or broaden scopes before identifying which layer caused the error.

## 14. Hands-On Exercise

Practice in a Backstage development or staging environment with a test Identity Provider:

1. Configure a sign-in provider, such as GitHub or Entra ID, with client secrets supplied via backend environment variables.
2. Register the auth backend and corresponding provider module.
3. Sync a test User and Group into the Catalog; verify canonical entity references and membership.
4. Configure a sign-in resolver mapping the external identity to the User entity; sign in and inspect the generated identity.
5. Attempt to sign in with a user not in the allowed list and confirm the resolver rejects it.
6. Enable the Permission Framework in the test environment and create a policy allowing a group to view the Catalog while denying sensitive actions.
7. Call an external API using the test user's delegated token and compare with a backend service credential.
8. Make a plugin-to-plugin call using the `auth` and `httpAuth` core services in the new backend system.
9. Issue a machine token for test CI/CD, restrict it to one plugin endpoint, and confirm the token cannot call another plugin.
10. Rotate credentials, check that logs do not expose secrets, and verify valid flows still work.

Record your results:

| Item | Result to Verify | Notes |
| --- | --- | --- |
| Sign-in | Provider authenticates the right user | ... |
| Identity mapping | User and ownership refs are accurate | ... |
| Negative sign-in | Unauthorized user is rejected | ... |
| Permission policy | Allow/deny matches action and resource | ... |
| Delegated access | External API receives user permissions | ... |
| Service credential | Backend has only workload-required permissions | ... |
| Plugin-to-plugin auth | Token is valid only for target plugin | ... |
| External machine access | CI/CD calls only restricted plugin | ... |
| Secret handling | No credentials in logs or frontend | ... |

## 15. Checklist and Completion Criteria

Before enabling authentication and authorization in production, verify:

- [ ] Sign-in provider matches the organization's identity platform.
- [ ] Guest auth is used only for local/development, never as a production mechanism.
- [ ] Provider module, `auth.environment`, client ID/secret, and callback are properly configured.
- [ ] Sign-in resolver maps external identities to a unique Backstage user identity.
- [ ] Resolver checks a trustworthy identity; emails are verified and domains restricted where required.
- [ ] Users/Groups and memberships are synced from an authoritative source if policies need ownership.
- [ ] Sign-in is clearly separated from delegated external access and backend service credentials.
- [ ] Permission Framework is enabled, policies are not unintentionally allow-all, and plugins enforce checks.
- [ ] External OAuth tokens have minimal scopes and are used with the right audience/resource.
- [ ] Backend plugin-to-plugin auth uses `auth`/`httpAuth`; default auth policy is not disabled to bypass errors.
- [ ] Machine/external callers have appropriate subjects, tokens, and plugin restrictions.
- [ ] Reverse proxy, TLS, callbacks, cookies, and network boundaries are securely configured.
- [ ] Secrets do not appear in frontend bundles, source code, entity metadata, or logs.
- [ ] Tests cover both positive/negative access, token expiry, rotation, and revocation.

Learners complete the topic **Authentication — Distinguishing Backstage Sign-In and External Service Access Delegation** when they can configure providers and sign-in resolvers, explain Backstage identity, distinguish Authentication from Authorization, choose between delegated user access and backend service credentials, and set up authentication between plugins or machine callers. This forms the security foundation for **DEVOPS_BACKSTAGE** to deliver the Catalog, Software Templates, TechDocs, and DevOps integrations with accurate identities and permissions.

## References

- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage Permissions — Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage Permissions — Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage Permissions — Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/)
