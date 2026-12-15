# Binding Client-Specific Flows According to Supported Capabilities

Within the same Keycloak realm, a learner portal and an admin portal may need different login experiences. The learner portal uses the general policy, while the admin portal requires a tighter authentication path. Client flow overrides let you choose a dedicated flow at points Keycloak supports without replacing the default binding of the entire realm.

However, an override is not a blanket rule covering every way tokens are obtained. To bind correctly, you must know which protocol and grant the application uses, where Keycloak selects the flow, which successful paths the flow permits, and how existing SSO sessions are handled.

This lesson explains how to determine supported scope, configure verifiable bindings, and manage changes safely at the system level, independent of application language or framework.

## 1. Distinguish Three Objects Before Configuring

| Object | Function |
|---|---|
| Flow definition | Tree of executions, subflows, requirements, and authenticator configs |
| Realm binding | Selects the default flow for a realm operation type |
| Client override | Selects an alternate flow for a client at a supported binding type |

A newly created flow is not used automatically. A client with an override also does not necessarily invoke the exact operation type that override applies to.

Design example:

```text
Realm employees

Browser default:
  browser-standard-v1

Client learning-portal:
  no Browser override

Client platform-admin:
  Browser override → browser-admin-v1
```

If no other dynamic flow selection mechanism participates, the intent is that browser requests for `learning-portal` use the default, while `platform-admin` uses the individually selected flow.

Binding `browser-admin-v1` to a client does not create a private copy of the flow. If multiple clients reference the same flow, editing that flow definition can affect all of them.

## 2. What Must Be Checked for "According to Supported Capabilities"?

Do not infer override capability merely because a flow type appears in the Authentication list. Check all of the following together:

1. Which override points the deployed Keycloak version supports.
2. Which protocol the client uses.
3. Which login path or grant the application uses.
4. Whether the selected flow has executions suitable for that path.
5. Whether Client Policies or other settings affect flow selection.

One concrete reference point: the official Keycloak 26.8.1 Admin UI provides the `browser` override field; the `direct_grant` field is shown only when the client uses `openid-connect`. The UI stores the flow ID and displays its alias to the administrator. See [Keycloak Authentication Overrides configuration code](https://github.com/keycloak/keycloak/blob/26.8.1/js/apps/admin-ui/src/clients/advanced/AuthenticationOverrides.tsx).

This information defines the configuration scope of the reference release. It does not mean every flow in a realm has a corresponding override field on a client, or that you can add an arbitrary key to invent new functionality.

### Scope Matrix to Understand

| Operation | Relation to Client-Specific Flow |
|---|---|
| OIDC browser login | Check Browser override and effective flow selection policies |
| Browser-based SAML login | Check Browser override for the SAML client and actual flow |
| OIDC Direct Access Grant | Separate Direct Grant override point if supported and used |
| Refresh token | Not treated as re-running the entire Browser flow |
| Client credentials | Application/service account authentication; not user browser login |
| Reset credential, registration | Do not assume client overrides exist merely because realm flows exist |
| First broker login, post broker login | Check configuration points on the IdP and broker relationship |
| Device flow, CIBA, token exchange | Check specific handling path; do not infer from sharing the token endpoint |

This table is a classification and investigation guide. When a capability has not been verified on the deployed version, record it as unverified rather than assuming it is covered by Browser override.

## 3. Browser Flow and Client Authentication Are Two Different Things

The phrase "client-specific flow" is easily misread as a flow that authenticates the client itself. Distinguish:

```text
Authenticating the user when logging into the app:
  Who is the user? Which proofs did they satisfy?

Authenticating the client at the appropriate endpoint:
  Is the calling app genuinely the registered client?
```

Client secret, private key, or client authentication methods belong to the second responsibility. User passwords, OTP, passkeys, and SSO session reuse belong to the first.

A confidential application can still use the Authorization Code Flow with a browser. "Confidential" does not mean it automatically uses Direct Grant, nor does it make Browser override ineffective.

Similarly, native/mobile apps can open the system browser to perform Authorization Code Flow with PKCE. Do not choose Direct Grant simply because the app is not a traditional website.

When creating or copying a flow, pick the right type and compatible authenticators for the goal. Do not use a client authentication flow as a user authentication flow just because both appear under Authentication.

## 4. Flow Selection in the Static Override Model

For the simple case using only realm defaults and static client overrides, picture:

```mermaid
flowchart TD
    A[Valid authentication request] --> B[Identify realm, client, and operation type]
    B --> C{Does operation type support this override?}
    C -->|Yes| D{Does client have a valid override?}
    D -->|Yes| E[Select client's flow]
    D -->|Not declared| F[Select realm's default binding]
    C -->|No| G[Handle via the corresponding operation's config point]
    E --> H[Execute selected flow]
    F --> H
```

This diagram does not capture all priority layers in a system with Client Policies or other flow selection features. If multiple mechanisms exist, check the actual flow selection outcome for the version rather than applying an assumed priority order.

Also distinguish "override not declared" from "override references a non-existent flow." The former uses the default configuration by design; the latter is a reference error that must be caught. Do not count on the system always falling back safely to the default flow on misconfiguration.

## 5. Setting Up a Verifiable Browser Override

Target example: only client `platform-admin` uses flow `browser-admin-v1`, while learner clients keep the default.

### Prepare the Flow

In Authentication, copy an appropriate flow or create a new one per the version's capabilities. Write down business requirements before changing executions: authentication factors to reach, SSO reuse rules, credential enrollment path, and handling for users not meeting requirements.

Do not name it "admin-strong" and treat the name as assurance. Read all successful paths in the flow tree. In particular, an outer Cookie ALTERNATIVE can cause a forms branch containing MFA to be skipped.

### Select Override on the Client

Open the right realm and client. Under the client's advanced configuration area, locate **Authentication flow overrides**, select the flow in the Browser field, and save. Tab names or layouts may vary by version; match the edited entry with the exact client and protocol.

Before concluding it is done, re-read the saved configuration and confirm:

```text
Realm: employees
Client ID: platform-admin
Binding type: browser
Displayed flow: browser-admin-v1
Referenced flow: flow ID in this realm
```

Then perform a real login request from the application. Selecting a flow in a dropdown is configuration evidence, not proof that the flow ran properly or satisfies policy.

### Verify the Application Uses the Right Client

An application may have multiple clients per environment or function. Confirm the authorization request actually sends `client_id=platform-admin` in the intended realm. Editing client `platform-admin-dev` does not affect requests sent to the production client, even if both apps display the same brand name.

## 6. Administrative Data: ID, Alias, and Client ID Are Not Identical

The Admin API represents overrides via `authenticationFlowBindingOverrides`. The following example is an **illustrative representation snippet**, not a complete payload to send verbatim:

```json
{
  "clientId": "platform-admin",
  "authenticationFlowBindingOverrides": {
    "browser": "<flow-id-trong-realm-dich>"
  }
}
```

Aliases help humans identify flows. The value referenced by the client must match the representation and API of the version in use. Do not copy an ID from a test realm and assume the target realm shares the same ID.

Read requests for cross-checking can include:

```http
GET /admin/realms/employees/clients?clientId=platform-admin
GET /admin/realms/employees/clients/{client-uuid}
GET /admin/realms/employees/authentication/flows
GET /admin/realms/employees/authentication/flows/{flowAlias}/executions
```

In client admin paths, `client-uuid` is the internal ID of the client, different from `clientId` used by the app in OIDC requests. The executions endpoint in the example uses the flow alias; URL-encode path segments properly if the alias contains special characters. See [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

During automated deployment, a pipeline can:

1. Create or update the flow definition in the target realm.
2. Read back and confirm the flow matches desired content.
3. Resolve the logical alias to the ID in the target environment.
4. Update the binding of the right client with an appropriate config management tool.
5. Read back both reference and definition and run behavioral tests.

Do not update a client from an old JSON snapshot while ignoring that other fields may have changed. Manage exact change scope and compare before/after configurations to avoid unintended overwrites.

## 7. Browser Override Does Not Cover Every Grant of the Same Client

Suppose `platform-admin` is assigned a Browser flow with MFA, yet another token issuance path remains enabled that does not go through that flow. MFA appearing during browser login does not prove tokens obtained via other paths meet the same requirement.

Create an inventory by token issuance path:

| Usage Path | What to Verify |
|---|---|
| Authorization Code via browser | Selected flow, MFA conditions, SSO, and issuance outcome |
| Refresh | Session, lifetimes, and refresh policy; no automatic new browser challenge |
| Client credentials | Service account permissions and client authentication policy |
| Direct Grant if still present | Separate configuration of that path, ability to meet requirements, and retirement plan |
| Token exchange if used | Permitted exchange conditions and resulting token permissions |

Keycloak describes the distinct roles of authorization, token, and related endpoints in [OIDC guide for applications](https://www.keycloak.org/securing-apps/oidc-layers).

For new systems, do not choose the Resource Owner Password Credentials Grant as a substitute for browser experience. OAuth Security BCP prohibits using this grant; it is unsuitable for many modern interactive authentication needs. See [RFC 9700, Resource Owner Password Credentials Grant](https://datatracker.ietf.org/doc/html/rfc9700#section-2.4).

If maintaining a legacy system still using Direct Grant, Browser override and Direct Grant override are two separate configuration points. Do not copy a flow containing browser forms into Direct Grant expecting the client to get an equivalent interactive process.

## 8. Shared SSO Can Defy Expectations of Client-Specific Flows

A realm can still provide SSO across multiple clients even when each client has a different Browser override. Overrides do not create a new realm or a separate per-client session zone.

Scenario to test:

```text
1. User logs into learning-portal under baseline policy.
2. Browser holds an SSO session in realm employees.
3. User opens platform-admin.
4. Client-specific Browser flow is selected, yet may reuse the session
   per the executions and conditions inside that flow.
```

If `browser-admin-v1` contains a succeeding Cookie branch that skips the branch with OTP, binding it properly still fails the requirement "must have higher assurance before entering admin." This is an execution-path design flaw, not necessarily a client override bug.

Clearly state the goal:

- Reuse session when it already satisfies the required assurance level.
- Require step-up if the existing session only met a lower level.
- Require sufficiently fresh proof for sensitive operations.
- Or re-execute a step in designated situations.

Different goals require corresponding structures and supporting mechanisms. Do not solve everything by deleting Cookie from the flow without evaluating SSO and user experience impact.

Applications also need to validate authentication results against resource policy. Selecting the right flow is only part of end-to-end assurance; it does not replace checking tenant, role, or resource permissions at the application/API.

## 9. Reset Credentials, Required Actions, and Brokers Have Different Config Points

A Browser override is not a full copy of all realm identity behavior for that client. The following operations need separate evaluation:

| Operation | Points to Clarify |
|---|---|
| Forgot password | Selected reset flow and return path to client |
| User registration | Registration policy and related verification |
| Required actions | Trigger conditions, user scope, and execution feasibility |
| First broker login | Account creation/linking on initial entry via IdP |
| Post broker login | Additional check steps after IdP authenticates |

In particular, users logging in via an IdP may not execute the local password branch. If a sensitive client requires an extra check, test the broker path rather than only local accounts.

Do not arbitrarily add keys like `reset_credentials` or `registration` to the override map to "bind everything." A map-typed field in an API does not mean the server has logic to read every conceivable key.

If your Keycloak version lacks a desired override point, pick a supported mechanism with suitable scope: in-flow policies, IdP config points, Client Policies, or realm boundary design when truly needed. Each choice carries different implications; do not use login-screen changes to stand in for an unavailable server constraint.

## 10. Static Overrides vs. Flow Selection via Client Policies

Static overrides suit cases where a client has a stable, dedicated authentication policy. Other needs depend on scopes or authentication levels requested per login attempt.

Keycloak documentation describes using Client Policies to select authentication flows based on conditions like scope or ACR, paired with a flow-selecting executor. See [Using Client Policies to Select an Authentication Flow](https://www.keycloak.org/docs/latest/server_admin/).

Distinguish:

| Organization Method | Conceptually Suitable Scenario |
|---|---|
| General realm binding | Baseline policy for clients without exceptions |
| Static client override | One client always needs a dedicated login structure |
| Conditional flow selection policy | Select flow based on supported requests or context |
| One flow with conditional subflows | Adjust steps inside a shared structure |

When combining multiple mechanisms, document which policy can select which flow and test intersecting cases. Do not inspect only the Browser override field and assume it is definitely the final flow for every request.

For caller-selectable conditions such as optional scopes, prevent situations where callers omit the parameter to receive lower authentication assurance yet still get permitted by the app to run sensitive operations. Assurance requirements and authorization checks must connect to verified authentication outcomes.

## 11. Managing Many Clients Without Uncontrolled Flow Sprawl

Creating a separate flow per client is easy to start but hard to maintain as counts grow. Copies can drift on enrollment, recovery, brokering, or SSO handling.

Before creating a new copy, classify the difference:

```text
Different display experience?
Different authentication methods?
Different assurance level or freshness?
Different permitted IdPs?
Different token issuance paths?
```

Not every difference warrants a new flow. Conversely, do not cram every exception into one tree too complex to verify.

An inventory table may look like:

| Client | Protocol | Dedicated Binding | Flow Logic | Policy Owner |
|---|---|---|---|---|
| learning-portal | OIDC | None | Inherits realm | Platform team |
| platform-admin | OIDC | Browser | browser-admin-v1 | Data admin team |
| reporting-legacy | SAML | Browser if supported and verified | browser-staff-v1 | Reporting team |
| nightly-sync | OIDC service account | No browser login | Client/service account policy | Integration team |

If two clients share `browser-staff-v1`, treat that flow as a shared resource. If changing only one client, create and test a new version then switch the target client's reference, instead of editing the shared flow and forgetting other consumers.

## 12. Rollout, Versioning, and Rollback

A controllable change sequence:

1. Record current binding config and affected client scope.
2. Prepare the new flow and needed dependencies in the target environment.
3. Test with a pilot client or chosen test scope.
4. Switch the target client's override to the new flow.
5. Read back configuration and test representative login paths.
6. Monitor errors and confirm out-of-scope clients retain expected policies.

Keep the old flow during verification if configuration management allows, so rollback can simply switch the reference back. Do not delete a flow before checking which clients, bindings, or policies still reference it.

Rolling back a binding does not automatically revoke issued tokens or revert active sessions. If a change weakened assurance and issued sessions need handling, run separate session management actions per incident scope.

Also do not assume a binding switch affects all in-progress login transactions identically. Test both new logins and transactions started prior to the change if deployment scope requires.

## 13. Client Binding Test Matrix

| Test Case | Outcome to Confirm |
|---|---|
| Client with override, browser has no SSO | Dedicated flow runs and satisfies policy |
| Client without override | Continues using default as designed |
| Client with override after logging into another client | Does not reuse session below required assurance |
| Users with and without mandatory credential | Enrollment/recovery matches policy, no empty pass-through |
| Local login and IdP login | Broker path does not drop dedicated requirements |
| Change realm Browser default | Overridden and non-overridden clients are affected in proper scope |
| Two clients referencing one flow | Impact understood and verified when flow changes |
| Non-browser OIDC grant | Not mistakenly assumed protected merely via Browser override |
| SAML client if in scope | Verify flow and actual SAML outcome |
| Intentionally clear override | Returns to desired default policy |
| Wrong flow ID or dependency in test env | Errors caught before wide rollout |
| Client Policies also selecting flow | Final flow selection accurate per condition |

Each result should record realm, client ID, protocol/grant, flow version, initial SSO state, and final authentication evidence. Never record passwords, OTPs, tokens, or cookies in reports.

For sensitive clients, test through to protected resources. Correct screens confirm only part of the experience; token/assertion outcomes and app decisions evaluate end-to-end policy.

## 14. Diagnosing "Bound Yet Not Running"

| Symptom | First Points to Check |
|---|---|
| Still seeing old flow | Right realm/client, override saved, other flow selection mechanisms? |
| Browser does not ask extra factor | Did Cookie/SSO or an ALTERNATIVE branch skip the part that should run? |
| Token endpoint call shows no screen | Which grant is used; is it truly browser login? |
| Only OIDC clients show Direct Grant field | That is supported scope per client type, not a missing realm flow |
| Works in staging, fails in production | Are flow ID, definition, dependencies, and version right at target? |
| Other clients changed behavior | Was realm binding or a shared flow edited? |
| Local account works, broker differs | Inspect IdP authentication path and related broker points |
| Flow has strong name yet weak outcome | Read all successful paths and session reuse; do not rely on alias |

Investigate along the chain: actual request → identified client → flow selection mechanism → selected flow → execution path → authentication outcome. This separates binding errors from internal flow design bugs.

## 15. Scenario Exercise

A realm has two clients `learning-portal` and `platform-admin`. Both use the default. Operations wants MFA for `platform-admin`, so they create `browser-admin-v1` where Cookie and a password-plus-OTP subflow are both ALTERNATIVE. They assign the Browser override to `platform-admin`.

A user logs into `learning-portal`, then opens `platform-admin` and sees no OTP. An engineer proposes changing the entire realm's Browser binding to `browser-admin-v1` to fix the bug.

Identify what to check and evaluate that proposal.

A sound answer is to first confirm the override is actually saved on the right client and that flow is selected. If selected properly, Cookie may succeed and bypass the OTP-containing subflow. In that case the root cause is execution structure and SSO reuse policy, not a missing realm binding.

Changing the realm default could broaden impact to `learning-portal` and other clients, while still keeping the Cookie bypass of OTP inside that very flow. Fix the authentication assurance design, test with existing SSO state, and verify enabled grants of the sensitive client. Then keep the binding at the proper scope instead of expanding changes just to make a screen appear.