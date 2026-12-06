# Connecting Organizational Sign-In and Testing Two Access Roles

## 1. Objectives and Expected Outcomes

In Backstage, signing in with an organizational account allows employees to use a unified identity to access the Developer Portal. However, a successful login does not mean the user is allowed to perform every action. The portal also needs to map the external identity to a User in the Software Catalog, determine which groups the user belongs to, and apply policies to each action.

This hands-on exercise uses **Microsoft Entra ID** as an illustrative sign-in provider. You will connect Backstage to Entra ID, map Entra ID accounts to User entities, declare two groups **developers** and **platform-admins**, and use the Permission Framework to test both roles.

After completing this exercise, you will be able to:

- Register a Backstage application in Microsoft Entra ID and configure callbacks.
- Enable the Microsoft authentication provider on the backend and the sign-in page on the frontend.
- Map Entra ID identities to User entities using a stable identifier.
- Bring organizational memberships into Groups/Users in the Software Catalog.
- Write a permission policy distinguishing Developer and Platform Admin.
- Test read, create, and delete Catalog entity permissions using two different accounts.
- Distinguish authentication errors, identity mapping errors, and authorization errors.

### Practice Model

| Role | Permissions in the Lab |
|---|---|
| Developer | Sign in, view the Software Catalog, and register test entities |
| Platform Admin | Has all Developer permissions and is allowed to delete test entities |
| Person outside the organization / without a User entity | Not granted a Backstage identity by this lab's resolver |

The two roles are represented by Groups in the Catalog. The role names in this exercise follow organizational convention; Backstage does not automatically turn a Group into RBAC simply by creating an entity. A permission policy must read memberships and decide `ALLOW` or `DENY`.

## 2. Understanding the Authentication and Authorization Flow

There are three layers that must be wired correctly:

1. **Identity Provider (IdP):** Microsoft Entra ID verifies accounts, passwords, MFA, and organizational sign-in policies.
2. **Backstage identity:** The Auth backend maps an Entra ID account to a User entity in the Software Catalog, then issues a Backstage token for the frontend and plugins.
3. **Authorization:** The Permission Framework receives a request to perform an action, reads the identity and memberships, and returns a decision to the plugin backend.

~~~mermaid
flowchart TD
    U[Employee] -->|Sign in| E[Microsoft Entra ID]
    E -->|OAuth identity| A[Backstage Auth Backend]
    A -->|Resolver: Entra Object ID| C[Software Catalog]
    C -->|User + Group membership| I[Backstage identity]
    I --> P[Permission Framework]
    P -->|ALLOW / DENY| B[Catalog / plugin backend]
    B --> R[API response and UI]
~~~

This flow separates three questions:

- **Authentication:** Who is signing in?
- **Identity resolution:** Which User in Backstage corresponds to the external account?
- **Authorization:** Which actions is that User allowed to perform?

For example, Entra ID successfully verifies account **dev.alex@company.example**. The resolver finds the User entity with the matching Entra Object ID. The Catalog indicates the User belongs to **group:default/developers**. The permission policy allows reading and creating entities, but denies deleting entities.

If you only configure OAuth without a sign-in resolver, Backstage does not know which User to bind the sign-in session to. If the resolver works but there is no Group membership, the policy cannot distinguish between the two roles. If the frontend hides a button without backend permission checks, a user can still try calling the API directly.

## 3. Preparing Two Test Accounts and Groups

Prepare two test accounts in the Entra ID tenant:

- **dev.alex@company.example:** member of the Backstage Developers group.
- **admin.sam@company.example:** member of the Backstage Platform Admins group.

Create two corresponding groups in Entra ID or in the organizational data source synced into the Catalog:

| Group in Entra ID | Entity reference used in policy | Member |
|---|---|---|
| Backstage Developers | group:default/developers | dev.alex |
| Backstage Platform Admins | group:default/platform-admins | admin.sam |

Use two dedicated test accounts; do not use tenant admin accounts or broad-privilege production accounts. Record the Object ID of each user in Entra ID. The resolver will use the Object ID to map identities.

In this lab, Group and User entities can be declared in a Catalog YAML file to test the flow first. In real deployments, synchronize them from an organizational data source such as Microsoft Graph or an appropriate Org Entity Provider.

## 4. Registering the Backstage Application in Microsoft Entra ID

Open the Azure Portal and go to **Microsoft Entra ID → App registrations**. Select an App Registration provisioned for Backstage or create a new application according to organizational procedures.

In the Authentication section:

1. Add a **Web** platform.
2. Set the Redirect URI for the local environment:

   http://localhost:7007/api/auth/microsoft/handler/frame

3. For production deployments, add the exact callback URI of the production backend, for example:

   https://backstage.company.example/api/auth/microsoft/handler/frame

4. Do not enable Implicit grant or Hybrid flows for this configuration.
5. Save the Application (client) ID and Directory (tenant) ID.

Under **API permissions**, add the Microsoft Graph delegated permissions required by the Microsoft provider:

- email
- offline_access
- openid
- profile
- User.Read

If the tenant requires admin consent, ask an administrator to grant consent following organizational procedures. Create a client secret under **Certificates & secrets** and store it in a secret manager or environment variable in the Backstage runtime environment. Do not commit the client secret to Git.

The backend needs access to the Microsoft endpoints used in the authentication flow and user profile retrieval, typically including **login.microsoftonline.com** and **graph.microsoft.com**. If outbound network access is restricted, check firewall/proxy settings before testing sign-in.

## 5. Installing and Configuring the Microsoft Auth Provider on the Backend

At the Backstage root directory, install the provider module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-microsoft-provider
~~~

In **packages/backend/src/index.ts**, register the Auth backend and the Microsoft provider:

~~~ts
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-microsoft-provider'));
~~~

If the Auth backend is already registered, keep a single registration and only add the Microsoft provider module.

Add the following configuration to **app-config.yaml**:

~~~yaml
auth:
  environment: development
  providers:
    microsoft:
      development:
        clientId: ${AZURE_CLIENT_ID}
        clientSecret: ${AZURE_CLIENT_SECRET}
        tenantId: ${AZURE_TENANT_ID}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The three environment variables must come from the App Registration:

- **AZURE_CLIENT_ID:** Application (client) ID.
- **AZURE_CLIENT_SECRET:** client secret.
- **AZURE_TENANT_ID:** Directory (tenant) ID.

**userIdMatchingUserEntityAnnotation** finds the User entity based on the **graph.microsoft.com/user-id** annotation. Mapping by Object ID is more stable than relying on display names or emails that can change. The User entity must be ingested into the Catalog before the account's first sign-in.

In production, change **auth.environment** to the corresponding environment name and configure a provider block with the same name. Provide secrets via the deployment platform's secret manager or environment injection. Do not enable guest sign-in in production if the goal is to restrict access to organizational employees only.

## 6. Adding Microsoft Sign-In to the Frontend

For applications using the New Frontend System, open **packages/app/src/App.tsx** and add the imports:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import { microsoftAuthApiRef } from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';
~~~

Create the `SignInPage` extension:

~~~tsx
const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => (
      <SignInPage
        {...props}
        provider={{
          id: 'microsoft-auth-provider',
          title: 'Microsoft Entra ID',
          message: 'Sign in with your organizational account',
          apiRef: microsoftAuthApiRef,
        }}
      />
    ),
  },
});
~~~

Register the extension in **createApp**, keeping the existing application features:

~~~tsx
export default createApp({
  features: [
    catalogPlugin,
    navModule,
    createFrontendModule({
      pluginId: 'app',
      extensions: [signInPage],
    }),
  ],
});
~~~

Here **catalogPlugin** and **navModule** represent existing features of the application; do not replace or remove other features just to add the sign-in page. If the project still uses the legacy frontend system, the way `SignInPage` is declared differs; use the guide matching the running application structure.

Once configured, the sign-in page should display the **Microsoft Entra ID** option. When the user selects it, the browser redirects to Entra ID, completes authentication, and returns to Backstage's callback.

## 7. Creating User and Group Entities in the Software Catalog

### 7.1. Declaring Groups

In the local example, create the file **examples/org.yaml**:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: developers
  description: Software development engineers
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-admins
  description: Backstage platform administrators
spec:
  type: team
  children: []
~~~

### 7.2. Declaring Two Users

Add two User entities to the same file. Replace the Object ID placeholders with the real IDs of the test accounts in the tenant:

~~~yaml
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: dev-alex
  annotations:
    graph.microsoft.com/user-id: "<ENTRA_OBJECT_ID_DEV_ALEX>"
spec:
  profile:
    displayName: Alex Developer
    email: dev.alex@company.example
  memberOf:
    - developers
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: admin-sam
  annotations:
    graph.microsoft.com/user-id: "<ENTRA_OBJECT_ID_ADMIN_SAM>"
spec:
  profile:
    displayName: Sam Platform Admin
    email: admin.sam@company.example
  memberOf:
    - platform-admins
~~~

**spec.memberOf** declares the Groups that the User directly belongs to. When the resolver finds the User, Backstage can use membership relations to generate ownership references for the signed-in identity. The policy in the next section will check full entity references such as **group:default/developers**.

In this lab, assign members directly to the two groups. The default resolver retrieves Groups where the User has a direct **memberOf** relation; if the organization uses nested groups, configure the sync source or a custom resolver to include transitive memberships in identity claims.

Do not place users into high-privilege groups by arbitrarily editing files in production. Memberships must come from a governed and audited organizational source.

### 7.3. Ingesting the Organization File into the Catalog

If using a local file for practice, declare the location in **app-config.yaml**:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, User, Group]
  locations:
    - type: file
      target: ../../examples/org.yaml
~~~

When **catalog.rules** is declared, the new list replaces the default list. Therefore, keep the default kinds still used by the application, and add **User** and **Group**. The **target** path must be adjusted based on the actual location of **app-config.yaml** in the repository.

Start Backstage and verify that the Catalog has the two Groups and two Users. Open each User to confirm that the **memberOf** relation points to the correct Group. If a User has no membership, login may succeed, but the policy will not recognize the role.

### 7.4. Syncing from Microsoft Graph in an Organizational Environment

Instead of maintaining a YAML file manually, you can install the Org Entity Provider:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
~~~

Register the modules:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
~~~

Example configuration to ingest the two test groups and their members:

~~~yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ${AZURE_TENANT_ID}
        group:
          filter: >
            displayName eq 'Backstage Developers'
            or displayName eq 'Backstage Platform Admins'
        userGroupMember:
          filter: >
            displayName eq 'Backstage Developers'
            or displayName eq 'Backstage Platform Admins'
        schedule:
          frequency: PT1H
          timeout: PT50M
~~~

The Org Entity Provider requires appropriate Microsoft Graph permissions. For the App Registration used to sync, required Application permissions typically include **GroupMember.Read.All** and **User.Read.All**, along with admin consent if required by the tenant. Managed Identity can be used on supported platforms to avoid storing client secrets.

After the first sync, open the Catalog and verify:

- Both Groups are ingested with the correct entity references.
- Both test Users are ingested.
- Each User has a membership relation to the correct Group.
- Each User's **graph.microsoft.com/user-id** annotation matches the Object ID from Entra ID.

Group names are converted into entity names by the provider according to the installed version's transformer. If the generated names differ from **developers** or **platform-admins**, adjust the policy to match the actual entity references or normalize names using a transformer. Do not guess group names from display names.

For large tenants, consider incremental ingestion to avoid loading the entire directory into memory on every sync. Filter the scope of users and groups as needed rather than importing every object if the portal only serves a subset of the organization.

## 8. Enabling the Permission Framework and Creating a Two-Role Policy

### 8.1. Enabling the Permission Backend

In **app-config.yaml**, enable the permission framework:

~~~yaml
permission:
  enabled: true
~~~

Ensure the backend has **@backstage/plugin-permission-backend** registered. Generate a custom permission policy module using:

~~~bash
yarn new --select permission-policy-module
~~~

If the Permission backend is not registered yet, add it to **packages/backend/src/index.ts**:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
~~~

Choose module ID **custom** when prompted by the CLI. Register the CLI-generated policy module in the backend using the exact import path/package name scaffolded; do not guess the package name. Use the scaffolded policy class and replace the **handle** method with the logic for this exercise.

If the backend currently registers **@backstage/plugin-permission-backend-module-allow-all-policy**, remove the allow-all module when switching to the custom policy. Do not leave the allow-all policy handling requests instead of the new policy.

### 8.2. Policy Reading Group Membership

In the policy file of the newly created module, use the following example. Catalog permissions are imported from the alpha entrypoint; verify they exist in your project's Backstage version before building:

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogEntityCreatePermission,
  catalogEntityDeletePermission,
  catalogEntityReadPermission,
} from '@backstage/plugin-catalog-common/alpha';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const ownershipEntityRefs = user
      ? (await this.userInfo.getUserInfo(user.credentials))
          .ownershipEntityRefs
      : [];

    const isDeveloper =
      ownershipEntityRefs.includes('group:default/developers');
    const isPlatformAdmin =
      ownershipEntityRefs.includes('group:default/platform-admins');

    if (isPermission(request.permission, catalogEntityReadPermission)) {
      return {
        result:
          isDeveloper || isPlatformAdmin
            ? AuthorizeResult.ALLOW
            : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityCreatePermission)) {
      return {
        result:
          isDeveloper || isPlatformAdmin
            ? AuthorizeResult.ALLOW
            : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      return {
        result: isPlatformAdmin
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

The scaffolded permission policy module provides **UserInfoService** to the policy class. **getUserInfo** returns the Backstage identity along with **ownershipEntityRefs**, which include the User entity and direct Group memberships determined by the resolver.

The policy above enforces three decisions:

- **catalogEntityReadPermission:** both roles can read the Catalog.
- **catalogEntityCreatePermission:** Developer and Platform Admin can create/register entities.
- **catalogEntityDeletePermission:** only Platform Admin can delete entities.

Other permissions are denied in this example to avoid accidentally opening permissions beyond the lab scope. In real deployments, review all permissions used by enabled plugins, then add explicit decisions for each required action. Do not copy a sample policy into production without inspecting the enabled plugins, APIs, and workflows.

### 8.3. Ensuring the Backend Actually Enforces the Policy

The permission policy makes decisions; backend plugins must integrate permission checks to enforce those decisions. Backstage plugins that support the Permission Framework hide or disable corresponding UI actions on the frontend and verify permissions on the backend.

Do not write custom logic that only hides buttons in React. Users can call APIs directly. Testing must confirm that requests are rejected on the backend when an account lacks permission.

## 9. Running the Lab and Testing Both Accounts

### 9.1. Checking Configuration Before Running

Run configuration validation from the root directory:

~~~bash
yarn backstage-cli config:check --strict
~~~

Verify that the environment variables are present in the terminal or runtime environment:

- **AZURE_CLIENT_ID**
- **AZURE_CLIENT_SECRET**
- **AZURE_TENANT_ID**

Start Backstage:

~~~bash
yarn start
~~~

If auth provider config changes, restart the backend because provider configuration is not hot-reloaded. Open **http://localhost:3000** and check the sign-in page.

### 9.2. Testing Developer

1. Sign out of Backstage.
2. Sign in with **dev.alex@company.example** via Microsoft Entra ID.
3. Confirm the sign-in page returns to Backstage and the Catalog recognizes User **user:default/dev-alex**.
4. Check that memberships include **group:default/developers**.
5. Open the Software Catalog and confirm entities can be viewed.
6. Try registering a test entity if the Catalog Import workflow is enabled.
7. Try deleting a test entity permitted for testing.
8. Confirm the delete action is denied.

### 9.3. Testing Platform Admin

1. Sign out completely from the Developer account.
2. Sign in with **admin.sam@company.example**.
3. Confirm Backstage recognizes User **user:default/admin-sam**.
4. Check that memberships include **group:default/platform-admins**.
5. Confirm entities can be viewed and created/registered.
6. Delete a test entity permitted for deletion.
7. Confirm the delete action succeeds.

Use a recoverable test entity that does not affect production resources. If an entity is managed by a Location or automatic provider, deleting it directly may cause the entity to reappear on the next sync. Choose a test entity suited to how the Catalog is ingesting data.

### 9.4. Expected Results Matrix

| Action | Developer | Platform Admin |
|---|---|---|
| Sign in with Entra ID | Allowed | Allowed |
| View Software Catalog | Allowed | Allowed |
| Create/register entity | Allowed | Allowed |
| Delete test entity | Denied | Allowed |
| Call delete entity API directly | Denied | Allowed if entity is eligible |

### 9.5. Testing an Account Outside the Groups

Use another test account in the tenant that does not yet have a mapped User entity in the Catalog. With the **userIdMatchingUserEntityAnnotation** resolver, Backstage cannot find a corresponding User entity and must refuse to issue a Backstage identity. Check backend logs and the sign-in message to confirm the failure occurs at the identity resolution step, not from a password or Entra ID connection error.

## 10. Verifying Evidence on Both Frontend and Backend

Do not rely solely on whether an action button appears or disappears. For each account, record:

- Signed-in test email or identity.
- User entity reference in the Catalog.
- Direct Group memberships of the User.
- Requested permission.
- `ALLOW` or `DENY` result.
- HTTP status or message received by the UI.

For Developer, attempt the delete operation from the UI and call the backend API using that same account's session. The expected result is that the backend denies the operation. For Platform Admin, use the same test entity and confirm the backend allows the action.

If the policy returns `DENY` but the UI still shows the button, check whether the frontend plugin uses the Permission Framework for that action. If the UI hides the button but the API still succeeds, the backend plugin may not be checking permissions or the endpoint in use is unprotected. Fix enforcement on the backend.

## 11. Troubleshooting Common Errors

| Symptom | Common Cause | What to Check |
|---|---|---|
| `provider is not configured to support sign-in` | Missing `signIn.resolvers`, wrong provider name, or invalid YAML structure | Check `auth.providers.microsoft.development.signIn.resolvers` and run config check |
| Entra ID reports redirect URI mismatch | Callback in App Registration differs from actual backend URL | Compare full URI, scheme, host, port, and path `/api/auth/microsoft/handler/frame` |
| `Failed to sign-in, unable to resolve user identity` | No User entity matching Object ID or wrong annotation | Check `graph.microsoft.com/user-id` and Catalog entity |
| User can sign in but lacks Admin permissions | Group not synced or `memberOf` missing the right Group | Check entity relations and `ownershipEntityRefs` |
| Everyone is denied | Group reference in policy differs from actual entity name or policy not registered | Check entity ref format `group:default/<name>` and backend startup |
| Developer can still delete entities | Permission policy not attached to backend or plugin not enforcing permissions | Check permission backend, allow-all policy, and direct API requests |
| Microsoft Graph does not ingest data | Missing Application permissions, admin consent, outbound access, or wrong filter | Check `GroupMember.Read.All`, `User.Read.All`, Graph logs, and OData filter |
| Group changes have not taken effect | Catalog not synced yet or active session holds old identity | Wait for sync schedule, check membership, then sign out and sign back in |

If a user's email changes, the Object ID-based resolver can still map to the same User entity as long as the annotation remains unchanged. If the organization changes the Object ID due to deleting and recreating the account, update the Catalog source via onboarding/offboarding procedures.

## 12. Hardening Configuration for Production

- Allow only organization-approved tenants and accounts to sign in.
- Use a clear resolver for provider sign-in; avoid overlapping resolvers that could map multiple accounts unintentionally.
- Prefer immutable identifiers such as Entra Object ID over mutable emails or display names.
- Sync Users and Groups from an authoritative organizational source; do not allow users to grant themselves memberships.
- Store client secrets in a secret manager, restrict access, and maintain a rotation plan.
- Use Managed Identity or certificates for Microsoft Graph sync when supported by the platform.
- Separate the App Registration/identity used for user sign-in (delegated permissions) from the identity used for directory sync (Application permissions) if operational processes allow.
- Grant only necessary Graph permissions and filter to only the groups/users the portal needs.
- Enable the Permission Framework and ensure backend plugins enforce permissions.
- Review other plugins such as Software Templates, TechDocs, Kubernetes, and internal plugins; they may have their own permissions.
- Do not use guest sign-in or an allow-all policy in production if the portal requires organizational authentication and authorization.
- Monitor failed sign-ins, membership changes, policy denials, and sensitive administrative actions.

**Authentication does not replace Authorization.** Entra ID verifies the user owns an organizational account; the Catalog defines Users and Groups; the Permission Framework decides what that user is allowed to do in each plugin. All three parts must be tested together before opening the portal to all employees.

## 13. Completion Criteria

The hands-on exercise passes when:

- Microsoft Entra ID redirects to Backstage and the callback works.
- Backstage maps the two test accounts to two distinct User entities.
- User entities have memberships to the correct Groups.
- The permission policy receives the correct ownership references from the signed-in identity.
- Developer can read/create but cannot delete test entities.
- Platform Admin can read/create/delete test entities.
- Accounts without a User mapping are not granted a Backstage identity.
- Requests are rejected on the backend when a user lacks permission, even when calling the API directly.
- No secrets or sensitive identity information are committed to the repository.

Upon completion, save screenshots or a release record of the two test sessions, entity references, Group memberships, and `ALLOW`/`DENY` results. This is evidence that organizational sign-in, identity mapping, and two-role authorization are operating as designed.

## 14. References

- [Microsoft Azure Authentication Provider](https://backstage.io/docs/auth/microsoft/provider/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/)
- [Permission Framework: Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
