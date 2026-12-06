# Restricting the Guest Provider to Appropriate Development Environments

## 1. What Is the Guest Provider Used For?

Guest authentication enables opening Backstage quickly in a development environment without configuring a full Identity Provider. Users select **Guest** on the sign-in page and enter the portal using a shared identity. This is convenient for local runs, isolated internal demos, or UI checks before setting up GitHub, GitLab, Microsoft Entra ID, or another provider.

In the **DEVOPS_BACKSTAGE** module, the developer portal combines the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps integrations. When developing these pages, guest access helps frontend/backend teams test basic flows quickly without provisioning individual developer accounts.

However, guest does not identify who is actually using the portal. All guest users share the same identity, so the Catalog, audit logs, and permission policies cannot distinguish Alice's actions from Bob's. If guest is granted overly broad permissions, anyone reaching the portal can perform those actions.

**The guest provider should only be enabled in `development`.** The current provider shipped by Backstage checks the environment and refuses to operate outside development by default to prevent exposing unauthenticated data access. Production configurations should disable the guest provider completely.

## 2. Distinguishing the Current Guest Provider from Legacy Guest Authentication

Across Backstage versions, two different guest implementations may appear:

| Implementation | Characteristics | Notes |
| --- | --- | --- |
| Legacy guest authentication | Guest state stored on the frontend; does not issue Backstage tokens under the new auth backend mechanism | Does not satisfy the new backend system's secure-by-default model |
| `@backstage/plugin-auth-backend-module-guest-provider` | Auth backend module that issues Backstage tokens for the guest identity | Suitable for developing with permissioned plugins, but for development only |

This document focuses on the **current token-issuing guest provider**. When working with older repositories or migrating, identify the exact packages and auth flows used by your version. Do not install multiple guest mechanisms side by side from examples of different versions without a migration plan.

Current guest provider package:

```text
@backstage/plugin-auth-backend-module-guest-provider
```

This provider is an extension module for `@backstage/plugin-auth-backend`. It allows local development to work with the new backend auth services, where requests to backend plugins generally require user or service credentials.

## 3. Installing the Guest Provider for Backend Development

In a Backstage repository using the new backend system, add the package to the backend workspace:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-guest-provider
```

Then register the module in `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-guest-provider'));

backend.start();
```

`plugin-auth-backend` provides the auth backend; `plugin-auth-backend-module-guest-provider` adds the provider with ID `guest`. If the backend already includes the auth plugin, add only the guest module to avoid duplicate auth plugin registration.

Having the package installed in the backend does not mean guest is enabled. The provider activates only when `auth.providers.guest` configuration is provided for the running environment.

For projects on the legacy backend system, provider registration differs. Follow the migration guide or documentation matching your repository's Backstage version; do not paste `backend.add(...)` from the new backend system into a legacy backend.

## 4. Enable Guest Only in `app-config.local.yaml`

Keep guest configuration in the file dedicated to local development, typically `app-config.local.yaml`:

```yaml
# app-config.local.yaml
auth:
  environment: development
  providers:
    guest: {}
```

`guest: {}` enables the provider with default settings. For this to take effect, the local startup command must load this configuration file. Check `package.json` scripts or repository CLI commands to confirm `app-config.local.yaml` is passed.

Example development command specifying configs explicitly:

```bash
yarn backstage-cli backend:dev \
  --config app-config.yaml \
  --config app-config.local.yaml
```

This illustrates config loading order; actual startup commands may be `yarn start` or another script defined in the repository. Later configs supplement or override earlier ones following Backstage's configuration merging rules.

Never place `guest: {}` in a shared configuration file used across all environments. If guest appears in base configuration, it can easily leak into staging or production if a pipeline merges configs unexpectedly.

## 5. Disabling Guest in Production Configuration

In production, explicitly set the guest provider to `null` to override configuration from any other layer if present:

```yaml
# app-config.production.yaml
auth:
  environment: production
  providers:
    guest: null
```

If base configuration omits guest, omitting it from production config may suffice. Still, `guest: null` provides an explicit safeguard when multiple config files are merged or when local config could accidentally slip into a deployment.

Configuration layering should look like:

```text
Local development:
  app-config.yaml
  + app-config.local.yaml
      auth.environment = development
      auth.providers.guest = {}

Production:
  app-config.yaml
  + app-config.production.yaml
      auth.environment = production
      auth.providers.guest = null
```

Ensure production deployments load only production config files. Never include `app-config.local.yaml` in production images/runtimes, and never run development start commands in live deployment environments.

### Never Enable `dangerouslyAllowOutsideDevelopment`

The guest provider has a configuration option:

```yaml
auth:
  providers:
    guest:
      dangerouslyAllowOutsideDevelopment: true
```

This option permits guest to operate outside development, such as in production. Its name clearly indicates dangerous behavior. **Never enable this option for a production portal.** Do not use it to work around the provider refusing to run in a non-development environment.

If staging requires login testing, use a test provider with distinct identities, user restrictions, and appropriate permissions. Staging should not become an open guest portal merely because it is not production.

## 6. Guest Identity and Ownership References

The guest provider issues a shared Backstage user identity. By default, the guest entity reference is:

```text
user:development/guest
```

This identity does not represent a real person. Everyone signing in as guest is seen as the exact same user in Backstage, making per-employee authorization checks and individual auditing impossible.

The provider supports several configuration options:

```yaml
auth:
  providers:
    guest:
      userEntityRef: user:default/local-developer
      ownershipEntityRefs:
        - user:default/local-developer
```

- `userEntityRef` specifies the entity reference used for the guest user.
- `ownershipEntityRefs` specifies the set of ownership references attached to the guest user if the corresponding User entity is not found in the Catalog.
- `dangerouslyAllowOutsideDevelopment` controls whether the provider may run outside development; keep the default `false`.

Customize the identity only when specific tests require it. Attaching guest to `group:default/platform-team` can cause permission policies to treat guest as having Platform team privileges, skewing test results and granting broad permissions to anyone using guest. Never assign guest to Groups holding administrative, repository-publishing, or production-deployment privileges.

## 7. Showing the Guest Button Only on the Development SignInPage

Besides locking down the provider in the backend, hide the Guest option on the sign-in page in production so users do not see an option inappropriate for the environment.

With the **new frontend system**, you can read `auth.environment` via `configApiRef` to select the provider list. The example below keeps Guest in development and displays only GitHub in other environments:

```tsx
import {
  configApiRef,
  githubAuthApiRef,
  useApi,
} from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';

const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => {
      const configApi = useApi(configApiRef);
      const isDevelopment =
        configApi.getString('auth.environment') === 'development';

      if (isDevelopment) {
        return (
          <SignInPage
            {...props}
            providers={[
              'guest',
              {
                id: 'github-auth-provider',
                title: 'GitHub',
                message: 'Sign in using GitHub',
                apiRef: githubAuthApiRef,
              },
            ]}
          />
        );
      }

      return (
        <SignInPage
          {...props}
          provider={{
            id: 'github-auth-provider',
            title: 'GitHub',
            message: 'Sign in using GitHub',
            apiRef: githubAuthApiRef,
          }}
        />
      );
    },
  },
});

export const authFrontendModule = createFrontendModule({
  pluginId: 'app',
  extensions: [signInPage],
});
```

This snippet illustrates a `SignInPage` extension for the new frontend system; register `authFrontendModule` in `features` of your existing `createApp` call while keeping other application features. If using the classic frontend, configure `SignInPage` in `App.tsx` using the classic API.

**Hiding the Guest button on the frontend only improves UX and reduces confusion.** It is not a security boundary: users can still call backend endpoints directly. The backend must still disable guest outside development via configuration and provider environment checks.

## 8. Guest Provider and the Permission Framework

The current guest provider issues tokens so default-protected backend plugins recognize requests during development. This makes it more useful than legacy frontend-only guest state when testing permissioned plugins.

However, permission tests run as guest only validate behavior for **one shared identity**. They do not prove that Alice in Platform Team and Bob in Commerce Team receive different decisions. To test user- or group-based permissions, use distinct test identities through an appropriate provider and User/Group entities in the Catalog.

Example scenarios:

| Test | Is Guest Suitable? | Reason |
| --- | --- | --- |
| Render local Catalog pages | Yes | Only needs an identity to open the app and call the backend in development |
| Check whether a plugin requires a Backstage token | Yes | Guest provider issues a development token |
| Test a policy allowing only Platform Team to run a template | Insufficient | Guest does not represent real Platform members |
| Test owner-based authorization on a Component | Insufficient | Guest cannot represent multiple distinct owners |
| Test publishing to production GitHub | No | Requires real user/service credentials and an appropriate sandbox |

Never grant admin rights to `user:development/guest` just to make a demo work. Create appropriate test data and policies, and test with separate identities when validating authorization.

## 9. Verifying Configuration and Environment Isolation

After configuring, check each item in turn:

1. Is `@backstage/plugin-auth-backend-module-guest-provider` installed and registered in the backend?
2. Does the local startup command load `app-config.local.yaml`?
3. Is `auth.environment` set to `development` locally?
4. Is `auth.providers.guest` configured as `{}` locally?
5. Does `SignInPage` display Guest locally?
6. Does Guest login issue a Backstage identity/token and reach protected backend plugins under test?
7. Does production config set `auth.environment: production` and `auth.providers.guest: null`?
8. Could the production runtime accidentally load `app-config.local.yaml`?
9. Is `dangerouslyAllowOutsideDevelopment` enabled in any production config?
10. Does the production `SignInPage` display only real authentication providers?

You can validate config schemas using the Backstage CLI if your repository has the appropriate script/version:

```bash
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.local.yaml
```

And check production separately:

```bash
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Script names and CLI flags may vary by version. `config:check` validates schema and structure of loaded files; it does not prove the live deployment uses those exact files. Inspect production startup commands/manifests and backend startup logs.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Guest button missing locally | `SignInPage` omits `guest` or frontend reads a different environment | Check `SignInPage` config and `auth.environment` |
| Guest provider not configured | Missing `auth.providers.guest: {}` or local config not loaded | Check `--config` arguments in startup command |
| `provider is not configured` | Guest backend module not installed/registered or provider absent from config | Check dependencies, `backend.add(...)`, and configuration |
| Guest login fails with new backend system | Still using legacy guest auth that issues no token | Install `@backstage/plugin-auth-backend-module-guest-provider` per migration guide |
| Guest rejected in production | Provider properly enforced environment protection | Use a production auth provider; never enable `dangerouslyAllowOutsideDevelopment` |
| Guest still appears on production `SignInPage` | Frontend uses hardcoded provider list or wrong config environment | Render providers conditionally and verify production config |
| Guest cannot call backend plugins | Request missing token, module unregistered, or auth/backend mismatch | Check backend logs, auth module, and network requests |
| Permission tests grant overly broad access | Guest has ownership references or policy permits guest | Use dedicated test users/groups and tighten permissions |
| Guest identity does not match Catalog | Custom `userEntityRef` missing or wrong namespace | Check entity reference and guest provider configuration |
| Production accidentally enables guest | Local config bundled into deployment or base config includes guest | Separate configs, add `guest: null` in production, and fix deployment command |

If the provider refuses to run outside development, that is a protective safeguard. Never try to bypass it by changing production `auth.environment` to `development` or enabling dangerous flags; fix the configuration so production uses real authentication providers.

## 11. Transitioning from Guest to Production Authentication

Guest should serve only as a stepping stone during development. Before opening the portal to users, choose an Identity Provider aligned with your organization—such as GitHub, GitLab, Microsoft Entra ID, Okta, or an OIDC provider.

Transition workflow:

1. Identify the authoritative source for Users and Groups, such as an identity directory or managed catalog repository.
2. Install and configure the production auth provider with client ID/secret stored in a secret manager.
3. Choose a stable sign-in resolver mapping external identities to User entities; avoid relying solely on unverified emails.
4. Sync Users/Groups and memberships into the Catalog if permission policies require ownership.
5. Configure the production `SignInPage` to display only real providers.
6. Set `auth.environment: production` and `auth.providers.guest: null` in production config.
7. Verify the backend does not load local config and does not set `dangerouslyAllowOutsideDevelopment: true`.
8. Test sign-in, sign-out, tokens, permission policies, and SCM/CI/CD integrations in staging.
9. Revoke any high-privilege test credentials and remove guest from production runbooks.

Adding a production provider does not automatically remove guest if `SignInPage` still lists both. Inspect frontend and backend together to ensure only approved providers remain active.

## 12. Hands-On Exercise

Practice on a development Backstage app:

1. Install the guest provider module and register it in the new backend system.
2. Add `auth.environment: development` and `auth.providers.guest: {}` to `app-config.local.yaml`.
3. Confirm the local startup command loads the local config file and open `SignInPage`.
4. Include `guest` in the provider list only when `auth.environment` is `development`.
5. Sign in as Guest and verify requests to a protected backend plugin carry a Backstage token.
6. Confirm the guest identity is `user:development/guest` when `userEntityRef` is not customized.
7. Temporarily attach guest to a non-privileged test Group; observe ownership/permissions, then remove the test configuration.
8. Add `auth.providers.guest: null` to `app-config.production.yaml` and set `auth.environment: production`.
9. Run `config:check` against production config, confirm `SignInPage` hides Guest, and verify the backend rejects the guest provider outside development.
10. Verify deployment commands do not load `app-config.local.yaml` and do not set `dangerouslyAllowOutsideDevelopment: true`.

Record your results:

| Item | Expected Outcome | Notes |
| --- | --- | --- |
| Backend guest module | Registered in development backend | ... |
| Local config | Guest enabled, environment is `development` | ... |
| Local sign-in | Guest login succeeds | ... |
| Backstage token | Backend requests carry guest identity | ... |
| Production config | Guest provider is `null` | ... |
| Production SignInPage | Guest is hidden | ... |
| Production backend | Guest cannot sign in | ... |
| Dangerous override | Disabled | ... |

## 13. Checklist and Completion Criteria

Before signing off on guest provider configuration, verify:

- [ ] Guest is used only for local development or isolated development environments.
- [ ] Current token-issuing guest provider is distinguished from legacy frontend-only guest auth.
- [ ] Backend has `@backstage/plugin-auth-backend-module-guest-provider` installed and registered if using the new backend system.
- [ ] `auth.providers.guest: {}` resides solely in development configuration.
- [ ] `auth.environment` is `development` locally and `production` in production.
- [ ] Production config explicitly sets `auth.providers.guest: null` where needed to guarantee overrides.
- [ ] Production deployments never load `app-config.local.yaml`.
- [ ] `dangerouslyAllowOutsideDevelopment` is not enabled.
- [ ] `SignInPage` displays Guest only in development.
- [ ] Guest is never assigned to Groups with admin or sensitive deployment permissions.
- [ ] Guest is not used to validate per-user or per-group authorization.
- [ ] Production uses real authentication providers and appropriate sign-in resolvers.
- [ ] Tested both local guest access and guest rejection in production.

Learners complete the topic **Authentication — Restricting the Guest Provider to Appropriate Development Environments** when they can install the current guest provider, configure it in local development, explicitly disable it in production, hide the Guest option on the production `SignInPage`, and explain why guest identity is unsuitable for per-user authorization. This step enables **DEVOPS_BACKSTAGE** to iterate rapidly locally while preserving secure authentication boundaries in production.

## References

- [Backstage — Guest Authentication Provider](https://backstage.io/docs/auth/guest/provider/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Migrating to New Auth Services](https://backstage.io/docs/tutorials/auth-service-migration/)
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
