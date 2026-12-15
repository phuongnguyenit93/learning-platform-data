# Creating a Test Realm Instead of Using the Administrative Realm for Applications

When first installing Keycloak, learners often manage to sign in to the Admin Console in the `master` realm and immediately begin creating clients and application users right there. That approach mixes the platform administration space with the application identity space, causing configuration experiments to affect a more sensitive scope than intended.

This lab creates a dedicated realm named `learning-lab`, verifies the realm's issuer, adds a test user, and verifies sign-in within that exact space. The goal is to build the habit of selecting the right realm before every administrative action. The steps apply to any application integrated with Keycloak, regardless of language or framework.

## 1. Understand the role of a realm before taking action

A realm is an identity management space in Keycloak. A realm has its own configuration for users, clients, roles, groups, login policies, and many related components.

`master` is a special realm dedicated to administering Keycloak. An administrator with appropriate platform-level privileges can create or manage other realms. Application realms should be created separately so that experimenting with users, clients, and authentication flows takes place within a defined scope.

| Item | `master` realm | `learning-lab` realm |
| --- | --- | --- |
| Purpose in this lesson | Platform admin sign-in according to granted permissions | Holds configuration and users for the test application |
| Example user | Existing admin account | `learner01` |
| App client created by learner | Do not create here for the lab | Created in subsequent app integration steps |
| Expected issuer | Has path `/realms/master` | Has path `/realms/learning-lab` |
| Change scope | Requires caution because it relates to administration | Bounded to practice purposes |

Do not delete built-in clients, roles, or components in `master` to "clean up" the environment. They may serve administrative functions. Separating a realm for the lab keeps test changes intentional and easier to inspect.

### 1.1. Realm separation is logical separation

A separate realm does not automatically create a separate process, server, or database. Realms can share the same Keycloak cluster, compute resources, and data layer.

Therefore:

- Cluster outages can still impact multiple realms.
- Administrators with platform permissions may still have permission to manage the lab realm.
- Issuer, audience, and permissions must be checked in the application to enforce identity boundaries.
- Stronger operational isolation needs may require separate deployments in addition to separating realms.

Creating a dedicated realm is a foundational step for identity separation; it does not replace all protection requirements of a multi-tenant system.

## 2. Prepare inputs for the lab

Assume Keycloak is already running at the following address:

```text
https://id.auth-lab.test:8443
```

If the environment uses another address, substitute it consistently throughout all examples. Browsers and HTTP tools must trust the HTTPS certificate in use.

Preparation:

- An account with permission to create realms.
- A dedicated browser profile for administration.
- Another browser profile for the test user.
- An HTTP tool such as cURL or an equivalent HTTP client.
- A realm name not already used for another purpose.

Lab value set:

| Property | Value |
| --- | --- |
| Realm name | `learning-lab` |
| Display name if used | `Learning Lab` |
| Realm status | Enabled |
| Test user | `learner01` |
| Synthetic email | `learner01@example.test` |
| Issuer | `https://id.auth-lab.test:8443/realms/learning-lab` |

The realm name is part of protocol URLs and the issuer. Display name is mainly for presentation and does not replace the realm name in endpoints.

If a realm named `learning-lab` already exists, verify whether it belongs to your own exercise. Do not overwrite, delete, or import configuration into a realm with an unclear owner. You can choose another name for a personal lab, provided you update all URLs consistently during the practice.

## 3. Step 1: Sign in to the Admin Console and confirm context

1. Open the Admin Console using the admin profile.
2. Sign in with an account granted permission to create realms.
3. Observe the realm selector in the UI.
4. Confirm you are in the appropriate administrative context before creating anything new.

Button names and locations may vary by version, but the UI must show which realm is currently being managed. Do not just look at a list of users or clients and assume it is the application realm.

There is an important distinction: switching the selector to another realm does not necessarily mean signing in again as a user belonging to that realm. An administrator authenticated via the administrative realm may be managing the target realm by virtue of granted permissions.

```mermaid
flowchart LR
    Admin[Platform administrator]
    Console[Admin Console]
    Master[master realm: administration]
    Lab[learning-lab realm: test application]
    User[User learner01]
    Admin -->|Admin sign-in| Console
    Console -->|Admin context and permissions| Master
    Console -->|Create and manage by permission| Lab
    User -->|App or account sign-in| Lab
```

The diagram distinguishes the operator from the user created for the application. Do not grant platform admin privileges to a lab user just to make a regular sign-in succeed.

## 4. Step 2: Create the `learning-lab` realm

In the realm selector or realm management view:

1. Select the action to create a new realm, usually labeled something like `Create realm`.
2. Enter the realm name `learning-lab`.
3. Enable the realm so it can be used after creation.
4. Create the realm following the UI flow.
5. Verify the selector now displays `learning-lab`.

Do not import a configuration file from an unclear source just to create a realm quickly. In this foundational lesson, creating an empty realm helps you observe exactly what gets added.

After creating it, open realm settings and cross-check:

```text
Selected realm: learning-lab
Name used in URLs: learning-lab
Realm enabled: yes
```

If using a display name, you can set `Learning Lab`. Do not use the display name to infer endpoints; endpoints must follow the actual realm name.

### 4.1. Treat the realm name as a stable identifier for the lesson

Changing the realm name mid-way can cause URL-dependent configurations to stop matching: trusted issuer in the API, discovery URL, sign-in endpoints, or client configuration.

During learning, keep the chosen name stable. If you need to test a different model, creating another clearly named lab realm makes it easier to distinguish than continually renaming the identifier currently used by applications.

## 5. Step 3: Check initial settings intentionally

There is no need to enable every feature as soon as the realm exists. Pick a minimal configuration sufficient to test sign-in, then add pieces incrementally in later lessons.

| Setting | Choice for initial practice | Rationale |
| --- | --- | --- |
| Realm enabled | Enabled | Allows using the realm's endpoints |
| User self-registration | Disabled if lesson does not test registration | Keeps user count and sources controlled |
| Email password reset | Enable only when SMTP and flow are ready | Avoids a UI flow that cannot send emails |
| Email verification | Per lab plan; not required yet if using synthetic emails and no mail service | Avoids creating a required step that cannot be completed |
| HTTPS policy | Keep aligned with environment's HTTPS URLs | Properly tests connection-protection behavior |
| Authentication flow | Keep initial configuration for the first step | Separates realm creation from MFA or custom flow experiments |

Exact label names depend on the UI version. Inspect the actual state rather than assuming all environments share the same defaults.

Choices regarding synthetic email serve an isolated lab. In real deployments, email and account recovery policies must be designed alongside the mail system, user verification, and organizational security requirements.

Do not disable connection-protection requirements just to hide certificate errors. If HTTPS is not working yet, fix the address, certificate, or proxy configuration before using them as the base for login lessons.

## 6. Step 4: Verify the realm's discovery and issuer

OIDC metadata helps verify that the realm exists and is published under the right address.

Open the following URL in a browser or HTTP client:

```text
https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
```

Example with cURL on Windows:

```powershell
curl.exe --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration"
```

On other operating systems, invoke `curl` equivalently. If the tool uses a separate trust store, configure the appropriate CA rather than disabling TLS verification.

A portion of the expected response looks like:

```json
{
  "issuer": "https://id.auth-lab.test:8443/realms/learning-lab",
  "authorization_endpoint": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth",
  "token_endpoint": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token",
  "jwks_uri": "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/certs"
}
```

This is an illustrative excerpt, not the full discovery document. Actual values must be read from your own deployment.

Confirm that:

- The response is Keycloak JSON metadata, not a proxy's default page.
- `issuer` ends with `/realms/learning-lab`.
- Scheme and hostname match the chosen external URL.
- Endpoints do not accidentally point to `master`, `localhost`, or an unintended internal service name.

You can compare this with the `master` issuer to see that they are two distinct issuing spaces. Having metadata for two realms served by the same host does not make their tokens interchangeable for an application.

### 6.1. Why must this check be done early?

If an application is configured to trust `master`'s issuer and users are later switched to `learning-lab`, the login flow may hit issuer errors or the API may reject tokens. Checking discovery before creating clients helps prevent copying the wrong URL into multiple places.

A token with a valid signature must still belong to an issuer permitted by the API and carry an appropriate audience. Do not modify the verifier to "accept any realm on the server" just to make the lab work.

## 7. Step 5: Create a test user in the right realm

Return to the Admin Console and confirm the selector shows `learning-lab` immediately before creating the user.

1. Open the realm's user management section.
2. Create a user with username `learner01`.
3. Enable the user in the UI configuration.
4. If an email is needed, use `learner01@example.test` to indicate synthetic data.
5. Save the user.
6. Reopen details to verify the user resides in `learning-lab`.

Do not use email addresses or passwords from real personal accounts as lab data. Do not assign administrative permissions just to support a regular user sign-in.

### 7.1. Set an initial password

In the user's credentials management section, set a temporary password dedicated to the lab. When marked temporary, the first sign-in may prompt the user to change the password.

This choice lets you observe a common required action:

```text
Enter temporary password
    -> Authentication succeeds
    -> Complete password change prompt
    -> Proceed to application or account page
```

If another mandatory step appears, cross-check required actions and realm configuration. Do not conclude the account is broken just because the first sign-in did not go straight to the landing page.

Setting passwords through the admin UI is a privileged operation. In real environments, password delivery or account activation must be managed properly; do not copy the lab procedure into sending passwords over unprotected channels.

## 8. Step 6: Sign in using the user profile

Use the user browser profile to avoid cookie collisions with the admin session. A basic way to verify is to open the realm's account page, if that feature is deployed and enabled:

```text
https://id.auth-lab.test:8443/realms/learning-lab/account/
```

The account page uses Keycloak's built-in components. It is useful for verifying that a user can sign in within the realm, but it does not replace integrating a separate application client.

Steps:

1. Open the account page URL in the user profile.
2. Confirm the login flow belongs to the `learning-lab` realm.
3. Sign in as `learner01` with the initial password.
4. Complete the password change if prompted.
5. Confirm the page displays the lab user's information.
6. Sign out through the UI flow.

If the account page is not included in the environment's feature scope, you can use the test client configured in the next lesson to verify the same goal. Do not create a client with administrative permissions just to replace this test page.

### 8.1. What this sign-in proves

A successful sign-in proves that:

- The realm is active and the basic authentication flow can run.
- The user and credential are processed in the expected realm.
- The browser can traverse the necessary redirects of the active flow.

It does not yet prove that a business API checks audience or authorization correctly. Those aspects must be tested once the corresponding client and resource server are in place.

## 9. Check the boundary between two realms

Realms separate users and configurations by management space. Having the same username in two realms does not automatically make them the same account.

For example:

```text
learning-lab realm:
    username = learner01
    subject = an identifier under the learning-lab issuer

Another realm:
    username = learner01
    subject = an identifier in that realm's space
```

If two realms later link to the same identity provider, users may be mapped via federation or brokering configuration. That is an intentional linking design, not behavior obtained merely by setting the same username.

Checks to perform after this lesson:

| Check | Expected outcome |
| --- | --- |
| Realm selector before creating user | `learning-lab` |
| Discovery metadata | Issuer for `learning-lab` |
| Opened account page | URL belongs to `learning-lab` realm |
| User `learner01` | Present in the lab realm's user list |
| Lab user permissions | No platform admin privileges granted by this lesson |
| New app clients in later lessons | Created inside the chosen lab realm |
| Built-in components of `master` | Not deleted or altered to serve the lesson |

There is no need to guess passwords or run repeated failed logins against `master` to prove separation. The realm selector, metadata, and object configuration already provide more direct evidence for this lesson's goal.

## 10. Diagnosing common errors

### Realm creation action is not visible

The account may lack permission to create realms, or the UI in use does not expose that action. Check the account and permission scope with the environment administrator. Do not grant a broad admin permission package to an application user to work around this issue.

### Realm created but discovery returns `404`

Check the realm name, URL casing, whether the realm is enabled, and the actual context path. Also verify the proxy routes the request to the right Keycloak instance.

### Issuer still contains `/realms/master`

You may be opening the wrong discovery URL or copying an old environment variable. Check the full URL being called before editing token signing or API trust configurations.

### Issuer contains an internal hostname or port

This may be a hostname or proxy configuration issue. Fix the published address and how forwarded information is accepted. Do not modify the application to trust arbitrary unintended issuers just to hide the mismatch.

### User created but cannot sign in

Check whether the user is in the right realm, enabled, has a credential, and whether any required actions are pending. Inspect events or messages within granted operational permissions, avoiding putting passwords in logs.

### Not receiving verification or recovery emails

Check whether the environment has working SMTP and whether the recipient address can actually receive mail. The `example.test` address in this lesson is synthetic data, not a real inbox for receiving notifications.

### UI still shows the old account

Check the browser profile and active SSO session. Identify whether it is the admin session or the lab realm user session before clearing state.

### Application client was mistakenly created in `master`

Identify which configuration belongs to the test application and recreate it properly inside the lab realm. Once the application has switched issuer and endpoints, clean up the misplaced test objects according to environment permissions and procedures. Do not delete built-in clients or objects whose purpose is unclear.

## 11. Record configuration for subsequent lessons

After completing the exercise, record non-sensitive configuration values following team conventions:

```text
Realm: learning-lab
Base URL: https://id.auth-lab.test:8443
Issuer: https://id.auth-lab.test:8443/realms/learning-lab
Discovery URL: https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
Test user: learner01
Purpose: practicing clients, roles, groups, and sign-in flows
```

Do not put passwords, client secrets, cookies, or tokens into shared configuration notes. If exporting a realm configuration, understand what that export type contains, what sensitive data it includes, and whether it can fully restore the environment. A selective UI export should not be assumed by default to be a complete system backup.

If you want to restart the lesson, prefer cleaning or recreating the exact lab realm following authorized procedures. Do not reset all of Keycloak or delete `master` just to clean up an application exercise.

## 12. Completion criteria

The lab passes when:

- A dedicated `learning-lab` realm exists, is enabled, and serves test purposes properly.
- The lesson's application objects reside inside this realm.
- Discovery returns an issuer matching the chosen address.
- A lab user exists with credentials and required actions clearly understood.
- The user can complete a test sign-in in the right realm using the provided flow.
- Platform admin permissions are not granted to a user merely to sign in to an application.
- Built-in administrative components of `master` are neither altered nor deleted for the lab.

The habit of checking the active realm before creating users, clients, or roles helps prevent scope errors from the start. When moving on to authorization, MFA, federation, or session management lessons, a dedicated test realm will serve as the place to verify behavior with clear issuers and identity boundaries.