# Selecting Sign-In Resolvers and Verifying User Entity Mapping

## Learning Objectives

After completing this lesson in the **Authentication** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain why Backstage requires a sign-in resolver even after a user signs in successfully with GitHub, Microsoft, Google, or OIDC.
2. Distinguish authentication at the Identity Provider, identity mapping to a User entity, and ownership references in Backstage.
3. Choose a resolver based on trustworthy identity data: immutable provider ID, verified email, or organization-specific rules.
4. Configure the resolver under the right provider/environment and verify the corresponding User entity in the Software Catalog.
5. Write a custom resolver when built-in resolvers do not meet requirements while issuing standard subject and ownership claims.
6. Test valid sign-ins, non-existent Users, missing/untrusted emails, multiple providers, and incorrect memberships.
7. Identify configurations that could inadvertently open access, especially guest sign-in, uncontrolled email matching, and bypassing Catalog Users.

## 1. Why Is a Sign-In Resolver Needed?

Someone can sign in successfully with GitHub or Microsoft, yet Backstage still does not know which User in its own system that person corresponds to.

For example, GitHub authenticates an account with ID `12345678` and username `mai-nguyen`. In the Software Catalog, the organization manages that person with the entity:

~~~text
user:default/mai
~~~

Backstage needs a rule to map the identity returned by GitHub to this entity reference. That rule is the **sign-in resolver**.

Basic flow:

~~~mermaid
flowchart TD
    U["User"] --> IDP["Identity Provider<br/>GitHub / Microsoft / OIDC"]
    IDP --> AUTH["Backstage Auth Provider<br/>Verify login"]
    AUTH --> RES["Sign-in Resolver<br/>Map identity"]
    RES --> CAT["Software Catalog<br/>Find User entity"]
    CAT --> TOKEN["Backstage Identity<br/>User ref + ownership refs"]
    TOKEN --> APP["Backstage App and plugins"]
~~~

There are three distinct steps:

- **Authentication:** the Identity Provider verifies that the user controls the account or login session.
- **Identity mapping:** the sign-in resolver determines which User in Backstage corresponds to the newly authenticated person.
- **Authorization:** the permission framework and backends/APIs decide which actions that person is permitted to perform.

A correct resolver ensures Backstage recognizes users consistently. It does not by itself grant admin rights, deploy permissions, or Git repository access.

### 1.1. An Auth Provider Is Not Automatically a Sign-In Provider

An auth provider can be used for **access delegation**: Backstage obtains access to an external service on behalf of the user, such as getting a token to access GitHub or trigger CI. That purpose is separate from signing the user into Backstage.

To use a provider for sign-in, you must enable the sign-in flow and configure a resolver. Backstage does not pick a default resolver for every provider. Because this decision impacts identity and access control, it must be configured explicitly.

### 1.2. Role of the Software Catalog

The Catalog can store User profiles, for example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

The GitHub resolver can find the User via the `github.com/user-id` annotation. Once found, Backstage can use the User entity and its memberships to build ownership references.

Therefore, if your organization already syncs Users/Groups from a GitHub Organization, Microsoft Entra ID, LDAP, or an HR source, identify the shared key between that source and the Auth Provider before enabling sign-in.

## 2. What Does a Backstage Identity Contain?

A Backstage identity has two main parts:

1. **User entity reference:** identifies the user in Backstage, e.g., `user:default/mai`.
2. **Ownership references:** the list of entity references the user is considered to have ownership relations with, e.g., `user:default/mai` and `group:default/payments`.

Example:

~~~text
User reference:
  user:default/mai

Ownership references:
  user:default/mai
  group:default/payments
  group:default/oncall
~~~

A Component whose owner is `group:default/payments` can be recognized by Backstage as falling within Mai's ownership scope if Mai's token contains that ownership reference.

### 2.1. Subject and Ownership Claims

In a Backstage token:

- The User entity reference is in the `sub` claim.
- In the legacy backend system, ownership references are represented by the `ent` claim in the JWT.
- In the new backend system, ownership information is served through the auth backend's user info API.

References should use the full form containing kind, namespace, and name—for example, `user:default/mai` and `group:default/payments`. Avoid passing only `mai` or `user:mai`, as shorthand forms can cause namespace or kind ambiguity.

Backstage normalizes entity references when issuing tokens and deduplicates ownership references. If a custom resolver omits `ent`, ownership defaults to the subject only.

### 2.2. Must the User Entity Exist in the Catalog?

Not every resolver requires the User entity to exist. However, Backstage recommends having a matching entity in the Catalog because:

- It stores profile and organizational metadata.
- It links Users with Groups.
- It enables membership-based ownership references.
- Some plugins require the User entity to display info or perform features.

Built-in resolvers normally look up the User entity in the Catalog. If no match is found, sign-in may fail with `User not found` or `unable to resolve user identity`.

A custom resolver can issue a token without querying the Catalog, but then the organization must verify allowed users and determine ownership claims itself. This should not be used to skip onboarding without an alternative policy.

## 3. Built-In Resolvers and How to Choose

The appropriate resolver depends on the data provided by the Auth Provider and how the organization identifies Users in the Catalog.

### 3.1. Comparing Mapping Strategies

| Strategy | Matched Data | Advantages | Risks / Limitations |
| --- | --- | --- | --- |
| Provider immutable ID | Stable external account ID matched to an annotation on User | Prevents username/email changes from breaking identity | Must sync the ID into the Catalog |
| Full email | Email from provider matched to `spec.profile.email` | Easy to understand and implement | Email must be authoritative, verified, or provisioned from a trusted source |
| Email local-part | Portion before `@` matched to `metadata.name` | Convenient when username conventions match email | Easy name collisions across domains and identity takeover risks |
| Custom mapping | External subject, employee ID, or custom org key | Flexible for enterprise models | Must verify uniqueness, trustworthiness, and lifecycle yourself |

**Prefer an immutable identifier when supported by the provider.** Usernames can change or be reused; emails can change due to marriage, name changes, or domain changes. If the external identifier is not stable, the resolver must have processes for updating mappings and resolving conflicts.

### 3.2. GitHub: Prefer Immutable User IDs

GitHub provides these resolvers:

- `userIdMatchingUserEntityAnnotation`: compares the GitHub user ID with the `github.com/user-id` annotation on the User entity.
- `emailMatchingUserEntityProfileEmail`: compares email with `spec.profile.email`.
- `emailLocalPartMatchingUserEntityName`: compares the part before `@` with `metadata.name`.
- `usernameMatchingUserEntityName`: older username-based resolver, now deprecated.

GitHub usernames can change and can be reused by someone else. Backstage documentation recommends `userIdMatchingUserEntityAnnotation` because the GitHub user ID is more stable than the username.

Example User entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

GitHub sign-in configuration:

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

The resolver looks up a User whose annotation matches the GitHub ID. If none is found, it returns a `NotFoundError` and sign-in is rejected.

### 3.3. Microsoft: Use Microsoft Graph User ID

The Microsoft provider can use:

- `userIdMatchingUserEntityAnnotation`: compares the Microsoft profile ID with the `graph.microsoft.com/user-id` annotation.
- `emailMatchingUserEntityProfileEmail`: compares email with `spec.profile.email`.
- `emailMatchingUserEntityAnnotation`: compares email with the `microsoft.com/email` annotation.
- `emailLocalPartMatchingUserEntityName`: compares the email local-part with the User name.

Example User entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    graph.microsoft.com/user-id: '4b1c0000-0000-0000-0000-123456789abc'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Configuration:

~~~yaml
auth:
  environment: production
  providers:
    microsoft:
      production:
        clientId: ${AZURE_CLIENT_ID}
        clientSecret: ${AZURE_CLIENT_SECRET}
        tenantId: ${AZURE_TENANT_ID}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

If Microsoft profiles lack email addresses, the Graph user ID resolver may be more suitable. Tenant ID and app registration must still be properly configured; the resolver only handles the mapping step after the provider authenticates the user.

### 3.4. Full Email: Use Only When the Email Source Is Trusted

The `emailMatchingUserEntityProfileEmail` resolver compares the email from the Auth Provider against `spec.profile.email` in the User entity.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Configuration:

~~~yaml
auth:
  providers:
    oidc:
      production:
        clientId: ${OIDC_CLIENT_ID}
        clientSecret: ${OIDC_CLIENT_SECRET}
        metadataUrl: https://identity.example.com/.well-known/openid-configuration
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
~~~

This approach is straightforward when emails are verified by the IdP and the Catalog is synced from a trusted directory.

**Never assume profile emails are always trustworthy.** An email matching a User entity does not automatically prove the signer controls that address. You must ensure the Auth Provider allows only expected users and that the email is verified or immutable from an authoritative organizational source.

### 3.5. Email Local-Part: Must Restrict Domains

The `emailLocalPartMatchingUserEntityName` resolver takes the portion before `@` as `metadata.name`.

Example:

~~~text
mai@example.com
  local-part = mai
  domain = example.com
  User entity = user:default/mai
~~~

Configuration:

~~~yaml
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
                - example.com
~~~

Use this strategy only when username rules truly match the local-part and domains are restricted. If multiple domains with the same local-part are permitted, two different people could map to the same User. Email aliases or username changes can also cause unexpected mappings.

### 3.6. Quick Decision Table

| Scenario | Preferred Choice |
| --- | --- |
| GitHub is the IdP; Catalog Users have GitHub numeric IDs | `userIdMatchingUserEntityAnnotation` |
| Microsoft Entra is the IdP; Catalog Users have Graph object IDs | `userIdMatchingUserEntityAnnotation` |
| OIDC has stable subjects; Catalog has annotations holding subjects | Custom resolver or annotation-based resolver if supported by provider |
| Corporate email is verified; User entities store canonical emails | `emailMatchingUserEntityProfileEmail` |
| Catalog usernames match email local-part and only one trusted domain exists | `emailLocalPartMatchingUserEntityName` + `allowedDomains` |
| Multiple identity sources, complex mappings, or HR rules | Custom resolver |

Resolver names and input fields differ by provider. Always check the resolver list for your specific Auth Provider rather than copying names from GitHub to Microsoft or OIDC.

## 4. Configuring Resolvers in Backstage

Sign-in configuration involves both backend and frontend. The backend verifies the provider, runs the resolver, and issues the identity; the frontend renders the sign-in page and receives the sign-in result.

### 4.1. Backend: Provider and Resolver

GitHub backend config example:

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

The provider must be installed and registered in the backend. In the modern backend system, GitHub example:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
~~~

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

backend.start();
~~~

The snippet above shows only the auth provider portion. A real backend also requires other application plugins/modules and configuration.

### 4.2. Frontend: Rendering the SignInPage

Configuring the resolver in the backend is not enough to display the login button. The frontend must configure `SignInPage` or the corresponding provider in the app.

Example wiring `SignInPage` in a legacy frontend app:

~~~tsx
import { createApp } from '@backstage/app-defaults';
import { SignInPage } from '@backstage/core-components';
import { githubAuthApiRef } from '@backstage/core-plugin-api';

const app = createApp({
  components: {
    SignInPage: props => (
      <SignInPage
        {...props}
        auto
        provider={{
          id: 'github-auth-provider',
          title: 'GitHub',
          message: 'Sign in with your organization account',
          apiRef: githubAuthApiRef,
        }}
      />
    ),
  },
});
~~~

This snippet illustrates attaching a provider to `SignInPage` in the legacy frontend; in a real app, retain existing app configuration. In the new frontend system, the sign-in page is registered as an extension using `SignInPageBlueprint` from `@backstage/plugin-app-react`. Declaring extensions differs from `components.SignInPage` in legacy apps, so follow the migration guide and frontend documentation for your version.

### 4.3. Environment Must Match

In the example above, the resolver configuration is nested under:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        ...
~~~

If the backend runs with environment `development` while the resolver is declared only under `production`, the provider may not be configured for the active flow.

Check:

- Which value `auth.environment` selects.
- Whether the provider key name is exact, e.g., `github` or `microsoft`.
- Whether client ID, client secret, and tenant/enterprise URL are loaded.
- Whether the resolver sits under the matching provider/environment.
- Whether frontend and backend use the expected provider ID and environment.

### 4.4. Configure Only Needed Resolvers

Backstage recommends configuring a single sign-in resolver per Auth Provider. Multiple resolvers can be declared for certain fallback scenarios; they are tried in order and move to the next resolver only when the previous one throws `NotFoundError`. However, multiple mapping paths increase the chance of two accounts or two login paths leading to the same identity unexpectedly.

With multiple Auth Providers, ensure a user who can sign in via multiple providers always maps to the same User entity if they are the same person. Unless there is a clear requirement, provide one primary sign-in method.

## 5. When Is a Custom Resolver Needed?

Built-in resolvers work when an organization can match via provider ID or trusted email. A custom resolver is needed when:

- The IdP uses a custom claim, such as `employeeNumber` or an immutable subject.
- Catalog Users are synced using an organization-specific annotation.
- One person has multiple emails or external identities that must map to the same User.
- HR status or membership must be checked against an authoritative system before sign-in.
- Certain Groups need to be excluded from ownership references.
- Ownership claims must be constructed according to custom policies.

A custom resolver runs after the Auth Provider authenticates successfully. It receives profile/result info from the provider and a context containing helpers to look up Users, resolve ownership references, and issue tokens.

### 5.1. Preparing the Mapping Key in the Catalog

For example, suppose an organization uses a verified work email and a custom annotation to map Users:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    acme.org/verified-work-email: mai@example.com
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

The annotation must come from a trusted organizational source, such as Entra or HR sync. Do not allow users to edit this annotation via a repository where they could claim another person's identity.

### 5.2. Custom Resolver Body

Illustrative body of a `signInResolver`:

~~~ts
import { stringifyEntityRef } from '@backstage/catalog-model';

async function signInResolver(info, ctx) {
  const email = info.profile.email?.trim().toLowerCase();

  if (!email || !email.endsWith('@example.com')) {
    throw new Error('Login is restricted to verified example.com accounts');
  }

  // Use email only after the Auth Provider has verified it
  // or the identity source is confirmed authoritative by the organization.
  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'acme.org/verified-work-email': email,
    },
  });

  const { ownershipEntityRefs } =
    await ctx.resolveOwnershipEntityRefs(entity);

  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
~~~

This is an illustrative resolver body, not a complete backend module. It assumes:

- The Auth Provider verified the email and permits only accounts from the expected domain.
- The User entity contains a unique `acme.org/verified-work-email` annotation.
- The Catalog has already ingested the User and required Group memberships.
- The backend provider is registered using a custom provider factory instead of the built-in resolver.

Checking only the email suffix without verifying the email from the IdP allows users to spoof profile values in a misconfigured provider. A domain allowlist is an additional guard, not a substitute for verifying the email source.

### 5.3. Using the Default Helper When Ownership Customization Is Unneeded

If you only need to look up the User and issue a token with standard membership, a custom resolver can be simpler:

~~~ts
async function signInResolver(info, ctx) {
  const email = info.profile.email;

  if (!email) {
    throw new Error('User profile did not contain an email');
  }

  return ctx.signInWithCatalogUser({
    annotations: {
      'acme.org/verified-work-email': email,
    },
  });
}
~~~

The `signInWithCatalogUser` helper searches the Catalog for the User and applies default ownership logic. If the User does not exist or exactly one matching entity is not found, the resolver rejects sign-in.

### 5.4. Computing Ownership References Manually

When you need control over which Groups are included in the identity, you can use lower-level helpers:

1. Use `ctx.findCatalogUser` to locate the User.
2. Use `ctx.resolveOwnershipEntityRefs(entity)` to get ownership references.
3. Filter or add references according to authoritative policy.
4. Use `ctx.issueToken` to issue the subject and claims.

By default, `resolveOwnershipEntityRefs` includes the User entity and Groups that have a direct `memberOf` relation with the User. It does not automatically include all transitive parent groups. If inherited membership is needed, define the data source and calculation rules explicitly.

### 5.5. Custom Provider Module and Resolver Config

When registering a custom resolver in the new backend system, an organization creates a backend module targeting the `auth` plugin, registers the provider via `authProvidersExtensionPoint`, and creates the appropriate OAuth/proxy provider factory. That module must use the exact `providerId` declared in `app-config`.

When a custom resolver is baked into the provider factory, do not configure a separate `signIn.resolvers` list in `app-config` for the same provider, as config-based resolvers can take precedence and cause your custom code to be bypassed.

Use the official example for the Auth Provider you are integrating to create a complete module; OAuth providers and proxy-based providers use different factories.

## 6. A Resolver Is Not a Permission Policy

The resolver determines **who the user is** and **which entities they claim ownership of**. The permission framework decides **what that user is allowed to do**.

Example:

- Mai signs in successfully and maps to `user:default/mai`.
- Ownership references include `user:default/mai` and `group:default/payments`.
- Component `payment-api` has `spec.owner` set to `group:default/payments`.
- Catalog pages can display Mai as belonging to the owning group of `payment-api`.
- However, Mai can deploy to production only if Backstage and CD system policies allow that action.

Do not use a resolver to grant admin roles simply because a user has a company email domain. Do not infer that every Group membership corresponds to deploy permissions, secret-reading permissions, or administrative privileges.

If group-based permissions are needed, implement a permission policy checking the appropriate ownership and enforce it in the backend. External systems such as GitHub, Kubernetes, cloud IAM, and CI/CD still require their own authorization.

## 7. Common Mapping Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Provider not configured for sign-in | Missing `signIn.resolvers` or wrong environment/config syntax | Check provider config and `config:check --strict` |
| Unable to resolve user identity | No User entity matches resolver | Check Catalog User, annotation/email, and namespace |
| User signs in as someone else | Duplicate email/local-part, reused username, or wrong annotation | Use immutable external ID and verify uniqueness |
| ID-based resolver always returns NotFound | Annotation not synced or wrong ID type used | Compare provider ID with annotation value |
| Login succeeds but ownership misses Groups | Missing `User.memberOf`, Group not ingested, or custom resolver filtered Groups | Check `memberOf` relations and ownership claims |
| Ownership includes too many Groups | Resolver adds transitive memberships or Org provider expands them | Check resolver logic and Org provider semantics |
| One person has two User refs | Multiple Auth Providers map differently | Standardize external identities and cross-provider mapping |
| Email resolver works for external accounts | Unverified email or missing `allowedDomains` | Restrict domains and ensure authoritative email |
| Auth provider misconfigured | Missing client ID/secret, tenant ID, or environment variables | Check loaded config and backend logs |
| Origin not allowed | `app.baseUrl` does not match accessed frontend URL | Match browser origin with `app.baseUrl` |

### 7.1. Provider Not Configured for Sign-In

Common error:

~~~text
The "github" provider is not configured to support sign-in
~~~

Often caused by configuring the provider only for access delegation without declaring `signIn.resolvers`. It can also result from YAML indentation errors or placing the resolver under the wrong environment.

Run:

~~~bash
yarn backstage-cli config:check --strict
~~~

Check backend logs to see whether the provider was initialized and configured.

### 7.2. User Not Found

Error:

~~~text
Failed to sign-in, unable to resolve user identity
~~~

Common causes:

- User has not been ingested into the Catalog.
- Resolver uses email, but `spec.profile.email` differs from what the IdP returns.
- Resolver uses GitHub ID, but User entity lacks `github.com/user-id`.
- Resolver looks up User in a different namespace.
- Org provider has not run or encountered processing errors.
- External identity changed while the annotation remained outdated.

Remediation: query the User entity by ref, inspect annotations/profile, verify the provider ID, and test the resolver with a known account.

### 7.3. Origin Not Allowed

If login fails with `NotAllowedError` for origin, verify whether `app.baseUrl` in the auth backend matches the origin users open. For example, if users visit `https://portal.example.com` while `app.baseUrl` is `http://localhost:3000`, the auth popup may be rejected.

If an organization requires multiple frontend origins, there is an experimental setting `auth.experimentalExtraAllowedOrigins`, though it should not be used to mask a misconfigured canonical hostname. Prefer a single unified origin.

### 7.4. Checking Session Refresh

If sign-in succeeds but reloading the page signs the user out, inspect `/api/auth/<provider>/refresh` requests in DevTools Network. Verify cookies, backend URL, session duration, and the provider's refresh response. Do not confuse session refresh failures with resolver errors: the resolver runs at sign-in, whereas refresh handles an already established session.

## 8. Pre-Production Mapping Verification Workflow

A resolver must be tested with both valid and invalid inputs—not just a single account that can sign in.

### Step 1 — Identify Identity Sources

Document the authoritative source for:

- External immutable ID or email.
- User entity reference in the Catalog.
- Group memberships.
- Account status permitted to sign in.

For example, GitHub ID comes from GitHub; User entities sync into the Catalog; membership comes from the GitHub Org provider.

### Step 2 — Verify User Entities

Look up the entity by its full reference:

~~~text
user:default/mai
~~~

Check:

- `metadata.name` and `metadata.namespace`.
- Whether the ID annotation matches the provider.
- Whether email is synced from a trusted source.
- Whether `spec.memberOf` lists the expected direct Groups.
- Whether target Groups exist in the expected namespace.

### Step 3 — Verify Resolver and Provider Config

- Is the resolver under the right `auth.providers.<provider>.<environment>.signIn.resolvers` path?
- Is the resolver supported by the current provider?
- If using local-part, is `allowedDomains` restricted?
- If using immutable ID, is the annotation synced?
- If using a custom resolver, is an old config resolver overriding it?

### Step 4 — Verify Frontend Sign-In

Confirm `SignInPage` provides the right Auth API/provider and users are directed to the right backend callback URL. Verify hostname, scheme, and callback URL in the IdP's OAuth/OIDC configuration.

### Step 5 — Test Multiple Account Types

| Test Account | Expected Result |
| --- | --- |
| Valid employee with User entity | Sign-in succeeds and maps to the right User ref |
| Valid employee missing Group | Can sign in if resolver only needs User; ownership reflects actual refs |
| Email outside allowed domains | Rejected |
| External ID missing from Catalog | Rejected by resolvers requiring a User |
| Duplicate User entity mapping | Must detect data error/ambiguity, never pick arbitrarily |
| Disabled/departed account | IdP or policy must reject sign-in |
| User signs in via second provider | If same person, must receive the exact same User ref |

### Step 6 — Inspect Identity and Ownership

After sign-in, inspect the User reference and ownership references using the mechanism appropriate for your Backstage version:

- Legacy backend system: check subject and ownership claims in the JWT.
- New backend system: use the auth backend's user info API to read ownership references.
- Never paste production tokens, cookies, or secrets into public tickets/logs.

Compare the results against the User entity and Group memberships processed by the Catalog. Verify a User receives only Groups permitted by organizational policy.

### Step 7 — Verify Actual Permissions

Use both authorized and unauthorized accounts to call a protected API. Confirm the permission policy/backend denies unauthorized requests. Never treat hidden UI buttons or ownership claims returned by a resolver as sole proof that an action is protected.

## 9. When to Allow Sign-In Without a User in the Catalog?

It is possible to issue an identity without looking up a User entity—for example, if an organization is not ready to sync its directory into the Catalog yet still needs SSO. A custom resolver can derive a subject from a verified external identity and use the User ref itself as the sole ownership reference.

However, skipping the Catalog lookup removes a natural allowlist layer from Backstage. The organization must independently verify that the user belongs to an allowed domain, tenant, group, or list; otherwise, unintended accounts could be issued identities.

### 9.1. Avoid Using the Bypass Flag as an Onboarding Shortcut

Some resolvers offer a `dangerouslyAllowSignInWithoutUserInCatalog` option. This skips checking whether a User entity exists in the Catalog. Backstage documentation warns against enabling it in production without a full risk assessment: un-onboarded users could sign in and permissions might apply unexpectedly.

If users without Catalog entries are genuinely required:

- Use a custom resolver with explicit allowlist conditions.
- Verify email/subject/tenant/group from an authoritative source.
- Issue minimal ownership claims.
- Define offboarding and session revocation procedures.
- Review permission policies for this user group.
- Audit and monitor non-Catalog accounts.

## 10. How Do Profile Transforms and Sign-In Resolvers Differ?

These two mechanisms are often used alongside auth providers, yet serve different purposes:

| Mechanism | Responsibility | Output |
| --- | --- | --- |
| Profile transform | Normalizes provider profile data such as display name, email, avatar; can validate profile conditions | Profile presented for the user |
| Sign-in resolver | Maps external identity to Backstage User ref and ownership claims | Backstage identity token |

For example, a profile transform can normalize `displayName` and `picture`. Meanwhile, the resolver determines that the external account maps to `user:default/mai` and which groups go into ownership claims.

Do not use a profile transform in place of identity mapping. Likewise, do not place runtime authorization logic inside a step meant solely for profile display.

## 11. Resolver Selection Checklist

- [ ] Identified which Auth Providers are allowed for portal sign-in.
- [ ] Separated access delegation from sign-in.
- [ ] Identified an external immutable ID or authoritative email.
- [ ] Identified the matching User entity ref in the Catalog.
- [ ] Verified the resolver is supported by the provider.
- [ ] Preferred an immutable provider ID where available.
- [ ] If using email, verified email source and restricted domains where needed.
- [ ] Configured one resolver per provider unless an explicit fallback is required.
- [ ] Multiple Auth Providers for the same person map to the same User ref.
- [ ] Ownership references reconciled with User memberships.
- [ ] Direct and inherited memberships distinguished.
- [ ] Ownership claims not used in place of RBAC/permission policies.
- [ ] Guest or Catalog-User bypass not used as a default production setup.
- [ ] Verified frontend `SignInPage`, backend provider, environment, and callback URL.
- [ ] Tested valid accounts, invalid accounts, missing Users, duplicate mappings, and offboarding.
- [ ] Ran `config:check --strict` and inspected backend logs.
- [ ] Planned User/Group sync and session revocation when staff leave the organization.

## 12. Practice Exercise

A company uses GitHub Enterprise for Backstage sign-in. User entities are synced from the GitHub Organization provider. Each User has the `github.com/user-id` annotation and direct memberships in Groups. The platform team wants to ensure users always map to the right User, even if their username changes.

Perform the following:

1. Select the appropriate resolver and explain why username should not be used.
2. Write a User descriptor with `github.com/user-id`, `profile`, and `memberOf`.
3. Write the `auth.providers.github` configuration for the `production` environment.
4. Identify the required backend packages/modules and frontend `SignInPage`.
5. Verify the identity subject and ownership references after sign-in.
6. Verify behavior when the User does not exist in the Catalog.
7. Verify behavior when an account is disabled in GitHub or removed from the Organization.
8. Explain why ownership of the `payments` Group does not automatically grant production deploy permissions.

**Reference Hints:**

- Use `userIdMatchingUserEntityAnnotation`.
- The User entity stores the GitHub numeric user ID in `github.com/user-id`.
- The sign-in resolver finds the User entity and creates subject `user:default/<name>`.
- Ownership references normally include the User and direct Group memberships.
- If the User is not found, standard resolvers reject sign-in.
- Account revocation must be handled in GitHub/IdP and Backstage sessions; the Catalog provider must sync organizational data.
- Permission policies and the CD system govern deployment permissions.

## 13. Key Takeaways

- Auth Providers authenticate external identities; sign-in resolvers map those identities to Backstage Users.
- A Backstage identity has a subject (User entity reference) and ownership references.
- Resolvers are not selected automatically; they must be declared explicitly per provider/environment.
- Prefer external immutable IDs; emails must be authoritative and verified; local-part requires `allowedDomains`.
- GitHub user ID and Microsoft Graph user ID are more stable choices than username or email when synced to annotations.
- `ctx.signInWithCatalogUser` uses the Catalog User and standard ownership logic; custom resolvers can tailor lookups and claims.
- Ownership references default to the User plus direct Group memberships, without automatically inferring all parent groups.
- One person signing in across multiple providers must map to the same User entity if representing the same identity.
- Sign-in resolvers do not replace the permission framework, IAM, or RBAC in target execution systems.

## References

1. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — identity model, built-in resolvers, custom resolvers, ownership claims, and sign-in without Catalog Users.
2. [Backstage — Authentication in Backstage](https://backstage.io/docs/auth/) — Auth Provider and frontend `SignInPage` configuration.
3. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/) — GitHub resolvers, user ID annotation, and mutable username warnings.
4. [Backstage — Microsoft Authentication Provider](https://backstage.io/docs/auth/microsoft/provider/) — Microsoft resolvers, Graph user ID annotation, and provider config.
5. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — provider sign-in disabled, User not found, origin, and session refresh errors.
6. [Backstage — Authentication Threat Model](https://backstage.io/docs/overview/threat-model/) — role and risks of authentication and sign-in resolvers.
7. [Backstage — Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — User entities, profiles, and memberships in the Catalog.
8. [Backstage — Migrating Apps to the Frontend System](https://backstage.io/docs/frontend-system/building-apps/migrating/) — migrating legacy `SignInPage` configuration to `SignInPageBlueprint`.
9. [Backstage — OIDC Provider](https://backstage.io/docs/auth/oidc/) — OIDC configuration and choosing resolvers by IdP claims.
