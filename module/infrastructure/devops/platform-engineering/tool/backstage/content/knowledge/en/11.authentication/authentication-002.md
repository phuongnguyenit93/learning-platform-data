# Choosing and Configuring an Auth Provider for an Organization

## Learning Objectives

After completing this lesson, you will be able to:

1. Identify your organization's identity and access requirements before selecting a Backstage authentication provider.
2. Distinguish **authentication**, **sign-in identity resolution**, **access delegation**, and **authorization**.
3. Compare common options such as OIDC, GitHub, proxy providers, and the Guest provider by environment.
4. Install the provider module in the backend, configure the provider in `app-config.yaml`, and wire it to the frontend sign-in page.
5. Set up callback URLs, client credentials, sessions, scopes, and resolvers per environment.
6. Plan testing, deployment, and secure operations of auth providers for a developer portal.

> **DEVOPS_BACKSTAGE Context:** The portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience while integrating DevOps tooling, identity management, and secure deployment. The auth provider is the front door to this experience: it authenticates users and can grant delegated access to external services. Provider selection must match your identity source, workforce management, and the systems the portal integrates with.

## 1. What Problems Does an Auth Provider Solve?

A developer portal typically connects to multiple systems:

- An enterprise Identity Provider (IdP) for signing in with corporate accounts.
- GitHub, GitLab, or Azure DevOps for repository access.
- CI/CD systems to view or trigger pipelines.
- Catalog and permission framework to determine permissions on Components, Groups, Systems, and Templates.
- Other internal services requiring user identity or delegated tokens.

A Backstage auth provider integrates with an external provider to execute OAuth/OIDC or equivalent authentication flows. Depending on configuration, a provider can serve two distinct purposes:

1. **Sign-in:** signing users into Backstage and creating a Backstage user identity.
2. **Access delegation:** issuing tokens for Backstage to call external system APIs on behalf of the user.

These two purposes are not enabled together automatically. By default, providers are configured for access delegation; to use a provider for sign-in, an organization must enable sign-in and explicitly specify identity mapping via a sign-in resolver. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/).

### 1.1. Distinguishing Four Concepts

| Concept | Question | Responsible Component | Example |
| --- | --- | --- | --- |
| Authentication | Has the user proven their identity? | IdP and auth provider | Employee signs in with OIDC via Okta |
| Identity resolution | Which Backstage User corresponds to this external account? | Sign-in resolver | OIDC subject maps to user:default/jane.doe |
| Access delegation | Can Backstage call an external service on the user's behalf? | Provider and OAuth access token | Plugin uses GitHub token to read repository |
| Authorization | Is the user permitted to perform this action? | Permission policy and target system | Only owners can run unregister Component |

Signing in successfully does not mean a user can perform every operation. Likewise, having a GitHub token to read a repository does not mean that token defines all of the user's permissions within Backstage.

### 1.2. Typical Sign-In Flow

```mermaid
sequenceDiagram
    actor U as Developer
    participant FE as Backstage frontend
    participant AUTH as Auth backend
    participant IDP as Enterprise IdP
    participant CAT as Software Catalog
    U->>FE: Select Sign in
    FE->>AUTH: Start OAuth/OIDC flow
    AUTH->>IDP: Redirect to authorization endpoint
    IDP->>U: Authenticate, MFA, and policy consent
    U->>IDP: Complete sign-in
    IDP-->>AUTH: Authorization response / callback
    AUTH->>AUTH: Verify response and fetch profile
    AUTH->>CAT: Sign-in resolver looks up User entity
    CAT-->>AUTH: User entity and membership
    AUTH->>AUTH: Issue Backstage identity token
    AUTH-->>FE: Return sign-in result
    FE->>U: Render portal
```

Specific steps may vary by provider and frontend system. However, the general principle is that the provider authenticates the external identity, the resolver links that identity to Backstage, and Backstage issues an identity token used across the portal.

## 2. Gathering Requirements Before Choosing a Provider

Do not start with the question "Which providers does Backstage support?". Start with your identity model and how users will use the portal.

### 2.1. Identifying User Populations

| User Group | Possible Identity Sources | Requirements to Clarify |
| --- | --- | --- |
| Internal employees | Microsoft Entra ID, Okta, Keycloak, or corporate OIDC IdP | SSO, MFA, conditional access, account lifecycle |
| Developers in GitHub organization | GitHub or GitHub Enterprise | GitHub user ID mapping, organization membership, repository permissions |
| Contractors/partners | B2B IdP or organization-approved tenant | Tenant restrictions, contract duration, access scope |
| Community or trial users | Dedicated sandbox provider or Guest locally | Data separation, no shared production identity |
| Automated services | Service-to-service credentials | Do not use interactive human sign-in flows |

An organization may have multiple user groups, but they do not all need to be placed on the same sign-in page. Clarify who actually needs the portal and who is responsible for approving accounts.

### 2.2. Selection Criteria

Evaluate each provider against these criteria:

- **Source of truth:** which system manages accounts, employee status, and groups?
- **Stable identifier:** does the provider return a unique, rarely changing subject or ID?
- **MFA and access policies:** does it support enterprise MFA, trusted devices, locations, and conditional access?
- **Account lifecycle:** how are locked accounts, team transfers, or departures reflected?
- **Membership:** can group information be synced into User/Group entities?
- **Access delegation:** do plugins need tokens to call the provider's APIs; what are the minimal scopes?
- **Deployment topology:** can the backend receive callbacks from the IdP; does the portal sit behind a reverse proxy or gateway?
- **Operations:** who manages client registration, secret rotation, callback URLs, and incident response?
- **Compatibility:** do the provider module, frontend auth API, and resolver match your project's Backstage version?

### 2.3. Common Provider Options Comparison

| Option | Best Fit When | Advantages | Controls Needed |
| --- | --- | --- | --- |
| OIDC with enterprise IdP | Company already uses Entra ID, Okta, Keycloak, or OIDC-compatible IdP | Uses single organizational identity, existing SSO and policies | Metadata URL, subject mapping, client secret, session, and callback |
| GitHub / GitHub Enterprise | Developer identities are tied to a GitHub organization | Convenient for code- and SCM-centric portals | Usernames can change; prefer GitHub numeric user ID for User mapping |
| Proxy provider | Infrastructure already uses oauth2-proxy, ALB, Cloudflare Access, or identity-aware proxy | Reuses authentication at the ingress layer | Backend must be protected so it cannot be accessed bypassing the proxy |
| Guest | Local development or demos without sensitive data | Fast setup | Everyone may share one identity; unsuitable for production |
| Custom provider | Internal IdP has custom protocols/claims without an existing module | Full control over mapping rules | Higher development, maintenance, and security testing cost |

**Recommendation for enterprise portals:** if your organization already has an OIDC-capable IdP, start with an OIDC provider as the primary sign-in method. Use GitHub/GitLab providers separately when plugins require SCM access delegation or when there is a clear reason to use GitHub as the login source. Keeping a single primary sign-in method reduces identity confusion and account-linking risks.

Backstage includes many built-in providers, but you should enable only the ones actually needed. [Backstage — Authentication](https://backstage.io/docs/auth/).

## 3. OIDC, GitHub, or Proxy?

### 3.1. OIDC with an Enterprise IdP

OIDC is typically the right choice when an enterprise has a central identity system. The IdP handles login, MFA, account policies, and can supply required claims. Backstage receives the result via OIDC and maps the user to the Catalog.

Examples of OIDC-capable IdPs:

- Microsoft Entra ID.
- Okta.
- Keycloak.
- Google Identity.
- An internal SSO system with an OIDC discovery endpoint.

With OIDC, you register a client application for Backstage, obtain the client ID and client secret, and specify the metadata URL and callback URL. The resolver must use a trustworthy claim to locate the right User entity.

Backstage's generic OIDC provider is not enabled by default. You must install the backend module, configure the provider, set up the resolver, and add the provider to the frontend Sign-in page. [Backstage — OIDC provider from scratch](https://backstage.io/docs/auth/oidc/).

### 3.2. GitHub and GitHub Enterprise

The GitHub provider fits when portal users are primarily developers with GitHub accounts. It can support both sign-in and GitHub API access depending on configuration.

Key distinctions:

- GitHub OAuth Apps and GitHub Apps have different permission/scope models.
- GitHub Enterprise requires configuring `enterpriseInstanceUrl` properly.
- Homepage URL points to the Backstage frontend.
- Authorization callback URL points to the auth backend, e.g., `https://backstage.example.com/api/auth/github/handler/frame`.
- To map User entities, use the `userIdMatchingUserEntityAnnotation` resolver with the `github.com/user-id` annotation.

GitHub usernames can change and can later be claimed by someone else. Therefore, using an immutable numeric user ID is safer than using username as the mapping key. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/).

### 3.3. Proxy Provider

Some organizations authenticate users at the reverse proxy or ingress layer. Backstage can use a proxy provider such as `oauth2Proxy` to accept proxy-authenticated identities.

Conceptual configuration example:

```yaml
auth:
  environment: production
  providers:
    oauth2Proxy:
      signIn:
        resolvers:
          - resolver: forwardedUserMatchingUserEntityName
```

With a proxy provider, headers like `x-forwarded-user` can be used to look up the User entity. Therefore, the network layer must ensure:

- The backend cannot be reached directly from the Internet or user networks bypassing the proxy.
- The proxy strips client-sent headers and sets the authenticated identity headers itself.
- Only trusted proxies are allowed to call the backend.
- TLS, network policies, and audit logging are enforced.
- The resolver never trusts header values from requests that could bypass the proxy.

Backstage documentation explicitly notes that OAuth2 Proxy does not authenticate individual requests to Backstage by itself; the organization must ensure the instance is reachable only through the proxy. [Backstage — OAuth2 Proxy Provider](https://backstage.io/docs/auth/oauth2-proxy/provider/).

### 3.4. Guest Is for Development Only

The Guest provider gives a quick local experience, but everyone can share a single `guest` identity. It does not represent individual employees, cannot reflect real membership, and is unsuitable for protecting production data.

Do not leave Guest on the production Sign-in page. Separate development config from staging/production and verify that the frontend does not inadvertently show Guest in live environments.

## 4. Installing the Provider in Backend and Frontend

For users to sign in, both backend and frontend must be configured. Simply adding YAML config or installing a package alone is not enough for a complete sign-in flow.

### 4.1. Installing the Auth Backend and Provider Module

For the OIDC provider, install the module in the backend package:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-oidc-provider
```

In the new backend system, register the auth backend and OIDC provider module in `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-oidc-provider'));

backend.start();
```

This is a condensed example. If the backend already registers `@backstage/plugin-auth-backend`, only add the corresponding provider module. Do not register an already-added plugin/module twice.

For GitHub, the corresponding provider module package is:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
```

Then register:

```ts
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));
```

### 4.2. Adding the Provider to the Sign-In Page

The frontend must provide a Sign-in page that uses the matching provider API.

In the new frontend system, the sign-in page is typically registered via `SignInPageBlueprint` and `createFrontendModule`. For providers with a built-in auth API ref such as GitHub, the Sign-in page uses `githubAuthApiRef`. For generic OIDC, Backstage documentation requires creating a custom auth API ref and wiring it to the OIDC strategy; the display title shown to users can use your IdP branding such as Keycloak or Entra ID.

In the legacy frontend system, a project can use the `SignInPage` app component from `@backstage/core-components` and pass `provider` or `providers`. Check which frontend system you are using before copying examples.

The sign-in page must match the provider ID in the backend configuration. For example, generic OIDC uses provider ID `oidc` in the backend, even if the UI button displays "Keycloak".

### 4.3. Steps to Get a Provider Working

| Step | Where Configured | Expected Outcome |
| --- | --- | --- |
| 1. Register client | IdP or developer console | Client ID, client secret, and callback URL |
| 2. Install backend module | packages/backend/package.json | Backend has the provider module |
| 3. Register module | packages/backend/src/index.ts | Auth backend loads the provider |
| 4. Configure provider | app-config.yaml | Provider has endpoint, credentials, environment, and resolver |
| 5. Sync Users/Groups | Catalog providers or entity sources | Required User entities and memberships exist |
| 6. Configure Sign-in page | packages/app | Users see the right sign-in method |
| 7. Test callback | IdP + Backstage deployment | Sign-in flow returns cleanly to backend and frontend |
| 8. Test permissions | Permission policy and plugins | User identity is enforced on API calls |

## 5. Configuring OIDC for an Organization

### 5.1. Preparing on the Identity Provider Side

Create a dedicated OIDC client application for Backstage. Gather:

- Issuer or OIDC discovery metadata URL.
- Client ID.
- Client secret.
- Redirect/callback URL.
- Required scopes/claims.
- Policy defining which users/groups may sign in.

A typical metadata URL looks like:

```text
https://sso.example.com/.well-known/openid-configuration
```

The actual path depends on the IdP and tenant. Use the metadata URL provided by your IdP rather than guessing the issuer path.

### 5.2. Configuring `app-config.yaml`

Example configuration for production:

```yaml
auth:
  environment: production
  session:
    secret: ${AUTH_SESSION_SECRET}
  providers:
    oidc:
      production:
        metadataUrl: https://sso.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_CLIENT_SECRET}
        prompt: auto
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

Field meanings:

- `auth.environment`: selects the provider config for the active environment.
- `auth.session.secret`: secret used for auth backend sessions; required by the OIDC provider.
- `metadataUrl`: discovery document URL of the OIDC provider.
- `clientId` and `clientSecret`: client credentials registered at the IdP.
- `prompt: auto`: hints to the browser to initiate sign-in if the user does not have an IdP session yet.
- `signIn.resolvers`: rules linking external identity to a User entity in the Catalog.

OIDC requests the `openid`, `profile`, and `email` scopes by default. If additional scopes are needed, use `additionalScopes`; do not declare `scope` directly in the OIDC provider config as the provider may reject that configuration. Request extra scopes only when there is a clear use case and approval. [OIDC provider configuration](https://backstage.io/docs/auth/oidc/).

### 5.3. Configuring the Callback URL

The callback URL must point to Backstage's auth backend. Example for OIDC:

```text
https://backstage.example.com/api/auth/oidc/handler/frame
```

Example for GitHub:

```text
https://backstage.example.com/api/auth/github/handler/frame
```

In local development, the frontend usually runs on `http://localhost:3000` and the backend on `http://localhost:7007`, so the GitHub callback URL in official examples is `http://localhost:7007/api/auth/github/handler/frame`.

Principles:

- Register the exact callback URL for each environment.
- Scheme, hostname, port, and path must match what the provider redirects back to.
- If the backend sits behind an ingress/reverse proxy, use the public address reachable by the IdP.
- Do not use staging callbacks in production.
- Only override `callbackUrl` when there is an explicit deployment reason, such as an intermediate service receiving callbacks on Backstage's behalf.

### 5.4. Mapping OIDC Identities

Using `emailMatchingUserEntityProfileEmail` in the example is safe only when the email supplied by the provider is authoritative and verified or provisioned from a trusted identity source. Having a User with the same email in the Catalog does not by itself prove the person signing in owns that address.

If the organization has an immutable employee identifier or stable OIDC subject, consider a custom resolver matching that key to a User entity annotation. In OIDC, subject (`sub`) must be interpreted within the scope of its issuer (`iss`); do not assume `sub` values from two different tenants/providers share the same namespace.

Ensure Users/Groups are synced from the source of truth before enabling sign-in. If the resolver cannot find a User, the user will authenticate successfully at the IdP but fail to complete Backstage sign-in.

## 6. Configuring GitHub for a Developer Organization

If GitHub is the primary login source or needs to be enabled as a separate provider, for example:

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

The User entity in the Catalog needs the corresponding annotation:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane.doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - group:default/platform-engineering
```

The resolver uses the GitHub user ID to find the User entity. GitHub usernames can change, so `usernameMatchingUserEntityName` should not be used for new designs when an immutable ID is available.

If using GitHub Enterprise, add `enterpriseInstanceUrl` with the instance hostname. When using a GitHub App, verify permissions and scopes at the App installation level; scopes passed from the frontend may not govern permissions the way an OAuth App does. Check the permissions required by each plugin and grant only the minimum needed.

## 7. Distinguishing Sign-In Providers and Access Delegation Providers

A Backstage instance can use one provider for sign-in and other providers for accessing external services.

For example:

| Provider | Purpose | Sign-in Resolver? | Token Used To |
| --- | --- | --- | --- |
| Enterprise OIDC | Employee sign-in | Yes | Create Backstage user identity |
| GitHub | Read repositories or SCM operations | Only if GitHub is also a sign-in method | Call GitHub API with granted permissions |
| GitLab | Access projects/repositories | Only if selected as a sign-in method | Call GitLab API |
| Cloud provider/proxy | Reuse identity or access respective service | Depends on provider and topology | Call API or receive identity from proxy |

A provider can serve solely for access delegation without appearing on the Sign-in page. This lets the portal use enterprise SSO as the primary identity while still connecting GitHub/GitLab for Scaffolder, Catalog Import, or SCM plugins.

When a frontend plugin needs to call the Backstage backend, use an appropriate API such as `FetchApi` to send the Backstage token. When calling an external service on behalf of the user, use the corresponding provider's auth API and request only necessary scopes. Do not confuse external system tokens with Backstage identity tokens.

## 8. Multi-Environment Configuration and Secret Management

### 8.1. Separating Development and Production Configs

`auth.environment` selects the corresponding configuration block under each provider. Example:

```yaml
auth:
  environment: development
  providers:
    oidc:
      development:
        metadataUrl: https://sso-dev.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_DEV_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_DEV_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
      production:
        metadataUrl: https://sso.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

When deploying to production, set `auth.environment: production` through the appropriate config. Do not use development client credentials in production.

### 8.2. Secret Management

The following values must be protected:

- OIDC/GitHub client secrets.
- `auth.session.secret`.
- Private keys or client credentials if required by the provider.
- Proxy secrets or internal authentication headers.

Suitable sources include Kubernetes Secrets, Vault, or an organization-approved secret manager. Only the backend needs to read secrets; never embed them into frontend bundles, public config files, entity annotations, or logs.

Never commit real secrets to Git. When rotating client secrets or session secrets, plan the IdP and deployment updates, roll out the backend, and re-verify callbacks, session refresh, and sign-in.

### 8.3. Auth Config Changes Require a Restart

Backstage does not currently support hot-reloading auth provider configurations by default. When changing provider configuration in `app-config.yaml`, you must restart/redeploy the backend for the new configuration to take effect. Therefore, changes to secrets, callbacks, or resolvers need a clear rollout and smoke-test procedure.

## 9. Security and Access Control

### 9.1. Enable Only Necessary Providers

Every enabled provider increases the integration surface area and the number of client credentials to manage. Enable only providers that are actively used. For most organizations, a single primary sign-in method is the easiest to administer and control.

### 9.2. Resolvers Are a Security Boundary

The sign-in resolver determines which Backstage identity an external user maps to. A flawed resolver can let unauthorized accounts sign in or mistakenly map someone to a privileged User.

- Choose a unique identifier from an authoritative source.
- Do not rely on display names or unverified emails.
- Restrict domains/tenants if the resolver relies on email.
- Do not fall back to another identity when an auth or system error occurs.
- If configuring multiple resolvers, understand their ordering and fallback conditions; Backstage documentation recommends configuring only one resolver per provider unless there is a specific reason.
- If multiple sign-in providers exist, ensure the same person always maps to the same Backstage identity.

### 9.3. Do Not Use Guest in Production

Guest typically creates a single shared identity for everyone. With a shared identity, permission policies cannot distinguish who is performing an action. Do not expose Guest on the production Sign-in page and do not rely on it to protect Scaffolder, Catalog, or DevOps plugin operations.

### 9.4. The Sign-In Page Does Not Replace Backend Authorization

The Sign-in page governs the login experience; it is not a backend data protection mechanism. The backend must authenticate requests and enforce appropriate permission policies. Sensitive APIs must check permissions on the server, even if the frontend hides corresponding buttons or pages.

If using a proxy provider, block direct access paths to the Backstage backend and trust identity headers only from an authenticated proxy. Target systems such as Git, CI/CD, and cloud platforms must still enforce their own ACLs.

### 9.5. Sign-In Does Not Protect Static Frontend Bundles

The sign-in page should not be treated as a mechanism that hides the entire application. According to Backstage documentation, identity management and the Sign-in page only block requests to the backend when using the new backend system without disabling the default auth policy via `backend.auth.dangerouslyDisableDefaultAuthPolicy`. Static frontend bundles can still be downloaded directly; if you need to control the frontend entry point, evaluate the experimental public entry point mechanism against your project's threat model.

Therefore, never put sensitive data or secrets into JavaScript bundles, static assets, or frontend-visible configs. Protect data via request authentication, permission policies, and ACLs on the backend/target systems; test APIs directly without a session to confirm unauthenticated requests are rejected.

### 9.6. Session and Token Lifecycle

Define session lifetimes aligned with the portal's sensitivity and IdP policies. Verify:

- Session expiration and refresh.
- Logging out of Backstage and IdP session behavior.
- Locked accounts or employee departures.
- Membership changes and updated ownership claims.
- Client secret rotation and token signing key rotation if the project manages its own keys.
- Logs and audits contain no access tokens, refresh tokens, or session secrets.

## 10. Step-by-Step Auth Provider Implementation Process

An implementation plan can be divided into phases:

| Phase | Tasks | Completion Evidence |
| --- | --- | --- |
| 1. Discovery | Identify IdP, user population, tenant, MFA, source of truth | Provider decision and user scope |
| 2. Identity design | Choose User entity reference, stable ID, Group mapping | Resolver rules and User/Group source |
| 3. Client registration | Create OAuth/OIDC client, callback, and scopes | Client credentials provisioned via secret manager |
| 4. Backend setup | Install auth backend/provider module | Backend starts and registers provider |
| 5. Frontend setup | Add Sign-in page / SignInPageBlueprint | UI shows the expected sign-in method |
| 6. Resolver setup | Choose built-in or custom resolver | Authorized users map to the right Users |
| 7. Testing | Positive/negative tests, callback, refresh, logout, permissions | Test report |
| 8. Deployment | Provide config/secrets per environment, roll out backend | Production smoke tests pass |
| 9. Operations | Rotation, onboarding/offboarding, alerts, and audits | Runbook and assigned owner |

### 10.1. Pre-Production Checklist

- [ ] Provider selected based on the organization's official IdP.
- [ ] Callback URL matches the backend's public URL.
- [ ] Frontend and backend configure the same provider.
- [ ] Sign-in resolver is explicitly configured.
- [ ] User/Group entities are synced from an authoritative source.
- [ ] Client secrets and session secrets reside in a secret manager.
- [ ] Scopes are restricted to the use cases.
- [ ] Guest does not appear on the production Sign-in page.
- [ ] Backend cannot be reached bypassing the proxy if using a proxy provider.
- [ ] Permission policies and target system ACLs are tested.
- [ ] Tested with unauthorized accounts, accounts without a Catalog User, and revoked accounts.
- [ ] Procedures exist for secret rotation, logout, deprovisioning, and incident handling.

## 11. Testing and Troubleshooting

### 11.1. Scenarios to Test

| Scenario | Expected Outcome |
| --- | --- |
| Valid employee signs in | IdP authenticates and resolver returns the matching User entity |
| External user attempts sign-in | Rejected by IdP policy or resolver |
| User not yet synced to Catalog | Sign-in fails with an appropriate message/log |
| Duplicate or unverified email | Does not map to the wrong account |
| Incorrect callback URL | Redirect/callback error detected, no session created |
| Expired client secret | Backend/provider logs an investigable error |
| Expired session | Refresh or re-authentication flow works as designed |
| Employee changes team | New ownership claims reflect membership after data and token updates |
| Employee leaves company | IdP revokes access; sessions/tokens handled per policy |
| Proxy bypassed | Network policy blocks direct requests to backend |

### 11.2. Common Errors Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| provider is not configured to support sign-in | `signIn.resolvers` not configured or provider config error | Check `auth.providers.<provider>.<environment>.signIn.resolvers` block and run config check |
| unable to resolve user identity | Resolver cannot find a matching User entity | Check Catalog User, annotation, email, or subject mapping |
| redirect_uri_mismatch | Callback URL in IdP differs from URL sent by Backstage | Compare scheme, hostname, port, and callback path |
| Provider fails to start | Missing module, bad config, or unprovided secret | Check backend registration, environment, and backend logs |
| OIDC discovery fails | Wrong `metadataUrl`, DNS/TLS/network failure | Fetch metadata URL from backend environment and verify certificates |
| Works locally but fails in production | Wrong `auth.environment`, callback, or client credentials | Check production config block and deployment secrets |
| User signs in but lacks group permissions | User/Group provider out of sync or wrong membership | Check User `spec.memberOf`, Group entity, and permission policy |
| Access delegation not working | Missing scopes or provider configured for sign-in only | Check use case, provider API, and plugin-requested scopes |
| Proxy provider receives wrong user | Header spoofed by client or backend can be bypassed | Check proxy header overwrite and network isolation |
| Config changes have no effect | Backend not restarted or loading wrong config | Check config files, `auth.environment`, and rollout |

When troubleshooting, trace in order: **IdP → callback → auth backend/provider → sign-in resolver → Catalog User/Group → Backstage token → permission policy → target system**. Do not modify the resolver to mask callback errors or alter permission policies to compensate for broken identity mapping.

## 12. Hands-On Exercise: Choosing an Auth Provider for an Enterprise

**Scenario:** A company has 300 developers, uses Microsoft Entra ID for employees, GitHub Enterprise for source code, and an internal CI system. Backstage is deployed behind an ingress, the backend runs separately, and the Catalog syncs Users/Groups from the directory.

**Tasks:**

1. Propose a primary sign-in provider and explain why it fits the organization's identity source.
2. Decide whether GitHub Enterprise serves only for access delegation or also as a sign-in provider.
3. Diagram the login flow from frontend through backend to IdP and Catalog resolver.
4. Define the User entity reference and stable mapping key for Entra ID.
5. Design OIDC configurations for development and production, including metadata URL, client ID/secret, session secret, and resolver.
6. Specify the callback URL to register at the IdP when the backend sits behind an ingress.
7. Identify the required backend packages/modules and how the frontend displays the Sign-in page.
8. Design minimal scopes for a repository-reading plugin and a CI-operating plugin.
9. Propose a policy allowing only owners or the platform team to run a Software Template that creates repositories.
10. Write test cases for non-onboarded accounts, duplicate emails, User team transfers, expired secrets, and mismatched callback URLs.
11. Propose a procedure for client secret rotation and offboarding when an employee leaves.

Notes template:

```markdown
# Authentication provider decision

- Primary sign-in provider: ...
- Identity source of truth: ...
- Sign-in audience: ...
- Backend topology: ...
- Frontend system: ...

| Provider | Purpose | Backend module | Sign-in resolver | Scope |
| --- | --- | --- | --- | --- |
| Enterprise OIDC | ... | ... | ... | ... |
| GitHub Enterprise | ... | ... | ... | ... |

OIDC configuration:
- Metadata URL: ...
- Client ID reference: ...
- Client secret reference: ...
- Session secret reference: ...
- Callback URL: ...
- Resolver: ...

Identity and access:
- Canonical User entity: ...
- Group source: ...
- Permission policy: ...
- External system ACL: ...

Operations:
- Secret rotation: ...
- User offboarding: ...
- Session revocation: ...
- Monitoring and audit: ...
```

### Self-Assessment Criteria

- Select providers based on identity source and organizational requirements, not merely popularity.
- Distinguish sign-in from access delegation.
- Define a clear resolver mapping to canonical User entities.
- Configure both backend and frontend properly.
- Manage callback URLs, sessions, and secrets per environment.
- Apply least-privilege principles to scopes and permissions.
- Include negative test cases, rotation, and offboarding.

## 13. Connecting to Other DEVOPS_BACKSTAGE Topics

The auth provider establishes the identity foundation for subsequent capabilities:

- **Software Catalog:** links signed-in users to Users/Groups and ownership metadata.
- **Software Templates:** tracks who creates resources, checks permissions, and passes user context.
- **TechDocs:** enforces access permissions if documentation or backend APIs are restricted by user/group.
- **DevOps plugins:** use provider access delegation or backend integrations to access SCM/CI/CD.
- **Permission framework:** evaluates permissions by identity, ownership, and entity conditions.
- **Secure portal deployment:** protects callbacks, sessions, credentials, proxies, and backend APIs.

Choosing the right provider is only the first step. A reliable auth setup also requires synced Users/Groups, accurate resolvers, controlled permission policies, minimal scopes, and operational procedures for the account lifecycle.

## References

Official Backstage documentation:

- [Authentication in Backstage](https://backstage.io/docs/auth/): overview of providers, frontend and backend configuration, sign-in pages, and access delegation.
- [Included Authentication Providers](https://backstage.io/docs/auth/): list of built-in providers and provider-specific docs.
- [OIDC provider from scratch](https://backstage.io/docs/auth/oidc/): installing the OIDC module, metadata URL, client credentials, session secret, scopes, and sign-in page.
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): resolvers, identity mapping, and ownership references.
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/): GitHub OAuth, callback URLs, scopes, and immutable user ID resolver.
- [OAuth2 Proxy Provider](https://backstage.io/docs/auth/oauth2-proxy/provider/): proxy provider configuration and backend protection requirements.
- [Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): provider configuration and sign-in resolver issues.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): security boundaries of authentication, authorization, and frontend bundles.
