# Binding Flows for Browser, Registration, and Reset Credentials

After creating or copying an authentication flow, Keycloak does not use it automatically. You must **bind the flow to the right type of operation**, commonly referred to as setting up **flow bindings**. For common interactive workflows, three critical binding points are Browser, Registration, and Reset credentials.

Binding the right flow determines which steps users go through when logging in, creating an account, or recovering credentials. However, binding does not automatically enable registration, does not replace email configuration, and does not automatically reapply policies to already logged-in sessions.

This lesson explains how to configure bindings via the Admin Console and Admin REST API, determine the effective flow, and test these three entry points in a centralized Keycloak identity management system.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish the roles of the three bindings: Browser, Registration, and Reset credentials.
- Bind customized flow copies to the right points of use.
- Distinguish realm-level bindings from client-level flow selection mechanisms or overrides.
- Check accompanying prerequisites such as User registration, Forgot password, email, and required actions.
- Perform rollback-capable changes and verify them with an end-to-end flow from an application.

The examples use HTTP and general administrative configuration, independent of Java, Spring, or application frameworks.

## 2. Flow Existence and Flow Usage Are Two Different States

Suppose realm `training` has the following flows:

```text
browser
browser-training-v1
registration
registration-training-v1
reset credentials
reset-credentials-training-v1
```

Even though the `*-training-v1` versions have been created and edited, they do not replace the current flows if the configuration remains:

```text
Browser binding           → browser
Registration binding      → registration
Reset credentials binding → reset credentials
```

A recognizable flow name carries no special activation meaning. Keycloak needs a reference from the proper point of use to that flow.

### 2.1. Binding Model to Understand

```mermaid
flowchart LR
    A[Browser login request] --> B[Effective Browser flow]
    B --> C[User authentication branch]
    B --> D[Select Register if enabled]
    B --> E[Select Forgot Password if enabled]
    D --> R[Registration binding]
    E --> P[Reset credentials binding]
    R --> RF[Selected registration flow]
    P --> PF[Selected recovery flow]
```

The diagram illustrates common paths. Applications can also request opening the registration screen directly or starting the forgot password workflow in ways supported by Keycloak. Those paths still require the right realm, client, and protocol context.

### 2.2. Bindings Are Not HTTP Parameters from the Browser

Users cannot arbitrarily pick an alias by appending `flow=...` to the URL to force Keycloak to use it. The actual flow is determined by administrative configuration and valid flow selection mechanisms.

Applications should initiate authentication via appropriate protocol endpoints and integration libraries. Do not take a `login-actions` URL from an old browser session and treat it as a stable public endpoint to invoke a flow.

## 3. Role of Each Binding

| Binding | When Used | Should Not Be Confused With |
| --- | --- | --- |
| Browser | Interactive browser login and related authentication branches | OAuth Authorization Code Flow protocol or client authentication with a secret |
| Registration | Self-registration workflow enabled in the realm | Creating users via Admin API or creating/linking users via an IdP |
| Reset credentials | User credential recovery workflow, usually started from Forgot Password | Admin setting passwords directly or any Update Password required action |

### 3.1. Browser Binding

Browser flow may use SSO cookies, passwords, OTP, passkeys, IdP redirects, and other steps. Actual steps depend on flow structure, session state, registered credentials, and enabled features.

A login using an SSO cookie may not display a password form. Therefore, changing Browser binding and testing in a tab that already has SSO is not a complete test of the credential-entry branch.

### 3.2. Registration Binding

Registration flow handles self-registration steps such as entering and validating information and actions configured for account creation.

Binding a registration flow does not automatically enable self-registration permission. Check the realm's **User registration** setting alongside related user profile, password, and email verification policies.

Creating accounts via an IdP or via Admin REST is a separate business path. Do not use the fact that they can still create accounts to conclude that Registration binding is not working.

### 3.3. Reset Credentials Binding

Reset credentials flow orchestrates the recovery process, typically including user identification, sending email, and handling credential updates. The exact tree may vary by version and customization.

The broader name beyond "password change" is intentional: a flow may process additional credentials. Before binding a custom version, identify precisely which passwords, OTPs, or related states it alters.

Setting a password directly in the Admin Console is not a test for the user's Forgot Password path.

## 4. Three Configuration Layers to Check Together

For a workflow to operate properly, examine at least three layers:

| Layer | Question |
| --- | --- |
| Flow selection | Which alias is the binding, override, or flow selection mechanism pointing to? |
| Enablement and dependencies | Are registration/forgot password enabled, and do email and providers work? |
| Internal behavior | Do executions, requirements, conditions, and required actions satisfy policy? |

For example, "not seeing the Register link" may be due to User registration being off, not a wrong flow alias. "Not receiving recovery email" may be due to email settings or account info, not Browser binding.

This check avoids modifying an unrelated layer just to force a UI change.

## 5. Preparing Target Flows

The example uses a test realm `training-lab` and the flows:

```text
browser-training-v1
registration-training-v1
reset-credentials-training-v1
```

Before binding:

1. Create copies from suitable sources or prepare tested custom flows.
2. Confirm each flow is a top-level flow usable for its corresponding purpose.
3. Review structure, requirements, order, and execution configurations.
4. Identify dependencies such as IdPs, credential policies, required actions, and email.
5. Record current bindings for rollback.

Do not use a child subflow as if it were an entire Browser flow. Also do not bind a client authentication flow to Browser just because a specific app will use it: "client authentication" authenticates application identity, whereas Browser flow typically authenticates humans via a browser.

A preparation table might look like:

| Binding Type | Current | Planned |
| --- | --- | --- |
| Browser | `browser` | `browser-training-v1` |
| Registration | `registration` | `registration-training-v1` |
| Reset credentials | `reset credentials` | `reset-credentials-training-v1` |

These aliases are examples only. In real work, read existing names in the realm rather than inferring from documentation of another environment.

## 6. Binding via Admin Console

### 6.1. Confirm the Right Realm

In the Admin Console, select `training-lab`, then go to **Authentication** and the **Flows** list. Changes in this realm do not automatically alter another realm's bindings.

If tenants use separate realms, actions must be performed and checked in each target realm. If multiple tenants share a realm, realm-level bindings can affect multiple tenants.

### 6.2. Bind Browser Flow

Open the `browser-training-v1` flow. In the action menu, choose **Bind flow**, select type **Browser flow**, and save.

Some versions have a **Bindings** section or tab to choose flows by type instead of doing it from the detail screen. Regardless of UI placement, the goal is:

```text
Browser flow = browser-training-v1
```

After saving, reopen the configuration area and verify the value. Do not rely solely on a success message.

### 6.3. Bind Registration Flow

Repeat similarly for `registration-training-v1`, selecting **Registration flow**. Then verify:

```text
Registration flow = registration-training-v1
```

Continue checking the realm's self-registration setting. Only enable the feature when that is the desired business scope; a registration flow test should take place in a test realm with appropriate accounts and data.

### 6.4. Bind Reset Credentials Flow

Open `reset-credentials-training-v1`, select Bind flow, and choose **Reset credentials flow**. Verify:

```text
Reset credentials flow = reset-credentials-training-v1
```

Keycloak documentation describes the Bind flow operation for Browser and Reset credentials, and explains how registration/forgot password use their respective flows. Button names and locations must match the exact UI version. [Keycloak authentication flows guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 6.5. Do Not Change All Three Just to Test One Change

The three bindings are connected in user experience, but they are three separate configuration points. If only changing login behavior, there is no need to alter Registration or Reset credentials when they have no related changes.

Conversely, if a new Browser flow changes how usernames are identified, check the impact on registration and recovery paths. A change that seems confined to the login screen can invalidate assumptions in other flows.

## 7. Determining the Effective Browser Flow for a Client

Realm-level binding is an important default, but it is not necessarily the whole flow selection decision.

### 7.1. Client Override

A client may have overrides for flow types supported by Keycloak. If client `learning-web` still points its Browser override to `browser-legacy`, changing the realm's Browser binding to `browser-training-v1` does not mean that client switched to the new version.

When diagnosing, record separately:

```text
Realm Browser binding: browser-training-v1
Client under test: learning-web
Client Browser override: browser-legacy
```

Do not assume every binding type has the same per-client override capability. In particular, do not infer that having a Browser override guarantees Registration and Reset credentials overrides exist in the same place.

### 7.2. Other Flow Selection Mechanisms

Depending on version and features, Client Policies or other supported mechanisms can select flows based on context. When an organization uses them, inspect the conditions and selected flow before concluding a binding has no effect.

Brokering paths also have their own IdP first login/post login flows. A Browser flow redirecting to an IdP does not automatically mean remaining executions in the forms branch will resume after the IdP returns.

### 7.3. Scoped Testing Does Not Apply Equally to All Three Bindings

An appropriate client override can help test a Browser flow on a pilot client. However, Registration and Reset credentials are usually managed via realm selection points; do not rely on an unsupported override to assume scope has been restricted.

If full isolation of all three workflows is needed, a separate test realm is an easily verifiable option. With multi-tenant shared realms, design clear conditions and scopes within supported mechanisms.

## 8. Binding via Admin REST API

The examples below illustrate requests only and do not alter a live system. The calling identity must hold appropriate realm admin permissions, and admin tokens must stay in backend services or operations tools.

### 8.1. Read Current Configuration

```http
GET /admin/realms/training-lab HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

An illustrative partial response:

```json
{
  "realm": "training-lab",
  "browserFlow": "browser",
  "registrationFlow": "registration",
  "resetCredentialsFlow": "reset credentials"
}
```

Fields in RealmRepresentation used for flow selection include `browserFlow`, `registrationFlow`, and `resetCredentialsFlow`. Use aliases existing in the realm for these values; do not substitute an execution ID or an arbitrary subflow.

### 8.2. Update Bindings Needing Changes

```http
PUT /admin/realms/training-lab HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

{
  "browserFlow": "browser-training-v1",
  "registrationFlow": "registration-training-v1",
  "resetCredentialsFlow": "reset-credentials-training-v1"
}
```

If changing only the Browser binding, send a targeted update for that field instead of carrying an old realm configuration snapshot containing many unrelated fields.

The realm update API and flow properties are described in [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Success response codes and authorization mechanisms should be checked against the deployed version.

### 8.3. Readback and Behavioral Testing

After updating:

1. GET the realm again and compare the three values against intent.
2. Re-read the flow list if you need to confirm aliases and target resources.
3. Check overrides or flow selection policies affecting clients.
4. Execute fresh requests from the application to test behavior.

A successful response does not prove login, email, or required action workflows operate fully. Correct binding is a necessary condition; testing users completing the workflows is the next verification step.

### 8.4. Avoid Overwriting Others' Configurations

When multiple people or tools manage a realm, an outdated configuration file can overwrite recent changes. Deployment systems should check current state before altering, restrict updated fields, and save before/after values.

If the current value differs from the reviewed plan, investigate the source of change rather than automatically overwriting with an old snapshot. This is configuration concurrency control, not a built-in feature of an authentication flow.

## 9. Testing Browser Binding

Use a test client with valid OIDC configuration and initiate login in the standard way from the application.

Include at least:

| Case | What to Observe |
| --- | --- |
| No SSO | Credential entry branch and additional steps match expectations |
| With SSO | Cookie branch or re-authentication policy works properly |
| Wrong credentials | Authentication does not complete via an unintended successful branch |
| User lacks second factor | Skipped, prompts setup, or denied per policy |
| IdP login | Verify relevant broker flow and return path |
| Client with override | Effective flow matches recorded override configuration |

Do not use an API token obtained before changing the binding to verify Browser flow. The API accepting that token mainly checks token verification, not that a new browser authentication run traversed the new flow.

## 10. Testing Registration Binding

### 10.1. Check Prerequisites

Verify User registration is enabled in the test environment, required profile fields are configured, and related credential policies can be met.

If email verification is needed, the realm must have working email settings. If required actions demand credential setup or profile completion, test those steps as well.

### 10.2. Test from Login Page and from Application

There are two common ways:

- User selects the Register link on the login screen.
- Application requests opening the registration screen using `prompt=create` in the OIDC login request per Keycloak guidance.

Example additional parameter:

```text
prompt=create
```

This parameter sits inside a full login request. Requirements like `client_id`, `redirect_uri`, `response_type`, `scope`, `state`, and PKCE must still be handled per client config and integration library. Do not construct a minimal URL lacking context and treat returned errors as Registration binding bugs.

### 10.3. Verify Full Outcomes

Check:

1. Mandatory fields appear and are validated properly.
2. Valid data creates exactly one account in the target realm.
3. Duplicate or invalid data does not create unintended accounts.
4. Required actions and email verification are completed.
5. Protocol result returns to the right application and is verified by the application.

Also test when self-registration is disabled to verify the application cannot use a registration-screen parameter to bypass realm policy.

Account creation from an IdP still requires separate testing with first broker login. Disabling self-registration does not automatically describe all account creation policies across all sources.

## 11. Testing Reset Credentials Binding

### 11.1. Needed Dependencies

| Dependency | What to Check |
| --- | --- |
| Forgot password setting | Self-service recovery path is permitted per realm policy |
| Email | Connectivity, sender, deliverability, and public host in links |
| Account | Has contact data and suitable user type to execute workflow |
| Linked user store | Does the provider allow credential updates, or must it redirect to another source? |
| Required actions | Actions like Update Password are enabled and configured properly if flow needs them |
| Credential policy | New password or credential satisfies policy |

An email delivery failure should not be "fixed" by removing the account-control verification step in the flow.

### 11.2. Start from a Supported Path

Users can choose Forgot Password from the login screen. Per Keycloak documentation, an OIDC application can also use the `forgot-credentials` entry path replacing the trailing `auth` segment of the login endpoint, along with appropriate request context.

Example endpoint path:

```text
/realms/training-lab/protocol/openid-connect/forgot-credentials
```

This is a documented Keycloak integration path, not a standard OIDC endpoint uniform across all providers. Do not call internal URLs under `login-actions` or broker endpoints directly to bypass creating authentication context. [Keycloak guide on client-requested registration and reset credentials](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 11.3. Test Both Email Link and Credential Impact

A complete test includes:

1. Start recovery workflow for a test user.
2. Receive email in a controlled test inbox.
3. Open a valid link within a supported context.
4. Complete credential update per policy.
5. Check old and new passwords/credentials against the change goal.
6. Check impact on OTP or other credentials if the flow processes them.
7. Check whether the system requires re-login or continues the session as configured.

Do not assume every Keycloak version and reset configuration preserves MFA or requires re-login the same way. Read the executions and email/reset settings of the actual version.

### 11.4. Negative Cases

- Expired or already used links must not allow unintended credential updates.
- Non-existent users or invalid data must not alter other accounts.
- New passwords failing policy must be handled properly.
- Users from read-only stores must not silently gain an update path violating source policy.
- Aborting mid-workflow must not be treated as completed reset.

Messages to users should align with anti-account-enumeration policy; operational logs can provide needed details under proper access controls. Do not log recovery links containing sensitive tokens in public reports.

## 12. Required Actions Are a Related Layer, Not a Binding

A user may be prompted for:

```text
VERIFY_EMAIL
UPDATE_PASSWORD
CONFIGURE_TOTP
```

Required actions can be triggered after authentication steps or based on policy and account state. They are not alternative names for Browser, Registration, or Reset credentials bindings.

For example:

- Sending an action email requiring Update Password does not prove Reset credentials flow is selected properly.
- Creating a user successfully in Registration flow does not guarantee all required actions needed to enter the app are done.
- Browser flow succeeding does not mean the user gets to skip a remaining mandatory required action.

When testing, clarify whether you are measuring "right flow selected," "credential changed," or "user completed the whole process to enter the app." Keycloak documentation describes required actions and conditions where they can trigger beyond manual assignment to a user. [Keycloak required actions guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_required-actions).

## 13. Impact on Existing Sessions and In-Flight Workflows

Changing a binding primarily alters flow selection for corresponding authentication requests. It does not automatically expire all access tokens, delete all SSO sessions, or force all logged-in users back through every screen of the new version.

If existing sessions require a new authentication level, design re-authentication, assurance level, or session revocation policies within appropriate scope.

In-flight processes such as an already-open login page or a sent recovery email retain their own state and lifetimes. When switching flows, test them against the exact version; do not assume every existing link continues identically or automatically transitions to the new configuration.

A rollout plan should account for:

```text
New requests after the binding change
Authentication requests started beforehand
Issued email links not yet used
Active SSO sessions
```

These are four groups that can exhibit different behaviors and require separate observation.

## 14. Rollout, Recording, and Rollback

Save a brief change record:

```json
{
  "realm": "training-lab",
  "change": "FLOW_BINDINGS",
  "before": {
    "browserFlow": "browser",
    "registrationFlow": "registration",
    "resetCredentialsFlow": "reset credentials"
  },
  "after": {
    "browserFlow": "browser-training-v1",
    "registrationFlow": "registration-training-v1",
    "resetCredentialsFlow": "reset-credentials-training-v1"
  }
}
```

This is an example record for configuration management processes, not a mandatory event type generated automatically by Keycloak.

Recommended procedure:

1. Record pre-change values and where overrides exist.
2. Test target flows in an appropriate environment.
3. Update the right bindings within needed scope.
4. Read back saved configuration.
5. Execute login, registration, and recovery from the application within change scope.
6. Monitor errors in each workflow and email deliverability.
7. If rollback is needed, restore changed bindings/overrides and re-test.

Rolling back a binding does not undo accounts created, passwords changed, or credentials enrolled while the new version was active. Those data changes must be reviewed separately per actual outcome.

Do not delete old flows merely because binding switched successfully. Know where they are still referenced and retain rollback options during the monitoring period.

## 15. Quick Diagnostic Table

| Symptom | Points to Check |
| --- | --- |
| Created flow but login did not change | Actual Browser binding and client override |
| Changed Browser binding but one client still uses old UI | Override, Client Policies, realm/issuer, and SSO cookie |
| No Register button | User registration, theme, and login path used |
| Registration uses unexpected branch | Registration binding; distinguish self-registration vs. broker user creation |
| No Forgot Password link | Forgot password setting and theme |
| Not receiving reset email | SMTP, email address, email-sending flow, and delivery logs |
| Reset still asks username despite Browser asking earlier | User context and Reset credentials flow structure |
| Reset also alters OTP | Executions/reset subflows and running version settings |
| API reports success but user cannot finish | Binding is only one layer; check executions, required actions, and dependencies |
| After rollback, test users still have issues | Changed accounts/credentials do not revert with the binding |

## 16. Comprehensive Lab Exercise

In a test realm, prepare three customized flow copies and one client with working OIDC login.

1. Read the three current bindings via UI or Admin REST and record them.
2. Bind the target flows to Browser, Registration, and Reset credentials bindings.
3. Read back all three values.
4. Test fresh login without SSO, then test again with SSO.
5. Test self-registration with a new account, including invalid data.
6. Test Forgot Password via email for a local user and a federated user type if in scope.
7. Check required actions and credential effects.
8. Test at least one client with a Browser override or verify no override exists.
9. Restore old bindings and check new behaviors arising after rollback.

Lab results must demonstrate three things: which flow was selected, whether dependencies allowed the workflow to run, and whether users completed the expected business action. Only by checking all three layers can you evaluate whether binding settings meet system goals.