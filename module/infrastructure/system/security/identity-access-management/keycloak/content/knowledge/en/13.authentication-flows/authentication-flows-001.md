# Built-in Flows and How to Copy Them for Customization

Keycloak organizes login, registration, and credential recovery into **authentication flows**. A flow describes which steps are executed, their order, and the conditions for the overall process to be considered successful.

Keycloak provides built-in flows, called **built-in flows**, to serve as a foundation for common scenarios. When changes are required by an organization's policy, a controllable approach is to copy the appropriate flow, edit the copy, and only bind the copy at the point of use after testing.

This lesson focuses on administration tasks and general authentication flow design. The examples are independent of the programming language or framework of the integrating application.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Identify the roles of common built-in flows.
- Read the execution and subflow tree in the Admin Console.
- Distinguish between Required, Alternative, Conditional, and Disabled.
- Copy a flow and know what a copy does not change automatically.
- Identify the binding, client override, or IdP configuration that actually selects the effective flow.
- Perform trial rollouts and roll back to the previous configuration when the customized copy does not meet requirements.

## 2. How Does an Authentication Flow Differ from an OAuth/OIDC Flow?

The word "flow" appears at two different layers:

| Layer | Example | Problem Solved |
| --- | --- | --- |
| Protocol | OIDC Authorization Code Flow | How the application and the identity provider exchange messages, codes, and tokens |
| Keycloak internal authentication flow | Browser authentication flow | How Keycloak authenticates the user with cookies, passwords, OTP, passkeys, or an identity provider |

An application using the Authorization Code Flow can direct the user into Keycloak's Browser authentication flow. Copying the Browser flow does not create a new OIDC protocol and does not require the application to collect user passwords itself.

Similarly, authenticating a client with a secret or a JWT signature proves the application's identity. It is different from a user entering a password or OTP in the Browser flow.

## 3. Common Built-in Flows

Display names, aliases, step trees, and default states may vary across versions or enabled features. The following table helps select the right category, and is not an exhaustive catalog for every Keycloak release.

| Flow or Flow Group | Purpose |
| --- | --- |
| Browser, usually with alias `browser` | Interactive browser login, including the ability to use an SSO session |
| Registration, usually with alias `registration` | User registration processing steps when the corresponding feature is enabled |
| Reset credentials, usually with alias `reset credentials` | Credential recovery or reset workflow |
| Direct grant, usually with alias `direct grant` | Handling user authentication in Direct Access Grants |
| Client authentication, usually with alias `clients` | Authenticating applications/clients according to configured mechanisms |
| First broker login, usually with alias `first broker login` | Handling the first login of an identity from an external IdP, including creating or linking accounts |

The existence of a flow does not mean that feature is enabled for all applications. For example, the existence of the Registration flow does not automatically enable self-registration. Likewise, the existence of the Direct grant flow does not mean every client is permitted to use Direct Access Grants.

Direct Access Grants also carry their own limitations and security advisories; do not choose this mechanism for a new application just because a built-in flow exists. For browser applications, protocol selection should be designed independently of customizing the Browser flow tree. [Keycloak supported grants documentation](https://www.keycloak.org/securing-apps/oidc-layers).

## 4. Reading a Flow: Execution, Authenticator, and Subflow

A flow is not just a list of screens. It contains automated steps, interactive steps, and nested groups of steps.

| Component | Meaning |
| --- | --- |
| Flow | Container for authentication steps and step groups |
| Execution | An item with a position and requirement in the flow tree |
| Authenticator | Mechanism that performs a specific authentication step or action |
| Subflow | A flow nested inside another flow, with a requirement at its embedded position |
| Authenticator configuration | Configuration parameters for the step, if supported by that authenticator |
| Binding | Flow selection point for a type of operation, such as the realm's Browser flow |

A simplified Browser flow tree for conceptual reading:

```text
Browser
├── Cookie                                  Alternative
├── Kerberos                                Disabled
├── Identity Provider Redirector            Alternative
└── Forms                                   Alternative
    ├── Username Password Form              Required
    └── Conditional 2FA                     Conditional
        ├── Condition check steps
        └── Second-factor methods
```

This is a simplified diagram. Do not use it as an exact description of every default execution in every version. A realm may have additional steps for passkeys, recovery codes, organizations, or other features.

Keycloak processes the nested structure, requirements, and execution outcomes to decide the next step. A valid Cookie may allow SSO without re-running the forms branch. Form steps are one authentication path in the tree, not necessarily executed on every login. [Keycloak authentication flows guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 4.1. Executions May Not Produce a Screen

- Cookie may succeed automatically if a suitable session exists.
- A condition may check user attributes or credentials.
- A redirector may send the browser to an IdP.
- A password entry step may pause the flow to wait for the user.

Therefore, you cannot verify the entire logic simply by counting how many screens appeared.

### 4.2. Both Order and Nesting Position Matter

Two steps with the same name placed at two different levels can have different effects. An OTP Form placed after a password inside a Required branch is not the same as an OTP Form placed next to Cookie at the top level.

Some steps need to know who the user is before running. Moving them ahead of user identification without understanding the context can cause the flow to fail or behave unexpectedly.

## 5. Understand Requirements Before Editing

| Requirement | How to Read |
| --- | --- |
| Required | Mandatory components in the group must succeed according to flow logic |
| Alternative | An alternative path that can satisfy the group of choices at the same level |
| Disabled | Does not participate in authentication execution at that position |
| Conditional | Used for subflows: conditions decide whether the branch behaves as Required or is skipped |

Requirements must be read in relation to their parent and sibling elements. Do not switch everything to Required as a generic way to "increase security."

### 5.1. Required and Alternative Are Not Priority Labels

`Alternative` does not mean "run additionally if there is time." It can represent another way to complete authentication. When a level already has Required components, sibling Alternatives do not behave as many expect; Keycloak documentation describes that Required components suffice to evaluate the group and Alternatives might not be executed.

If you want "password **and** one of OTP or WebAuthn," you must express it accurately with a nested structure rather than placing all three steps arbitrarily at the same level.

Conceptual diagram:

```text
Password-based login                             Required
├── Password                                     Required
└── Second factor                                Required
    ├── OTP                                      Alternative
    └── WebAuthn                                 Alternative
```

This diagram illustrates logical relationships, not a complete recipe for creating a production-ready flow. User identification, credential enrollment, SSO paths, and IdP paths still need to be designed.

### 5.2. Conditional Does Not Mean Mandatory MFA for Everyone

A Conditional subflow checking "has the user configured a second factor" can be skipped when the user does not yet have that method. This may be the intended behavior of the default configuration, but it does not meet the goal "everyone must have MFA" without an additional enrollment policy.

Three outcomes must be distinguished:

```text
User already has OTP → authenticate with OTP
User does not have OTP → skip branch per condition
User does not have OTP → must enroll OTP per policy
```

These three outcomes cannot be inferred merely from the presence of an OTP Form line in the tree.

### 5.3. Credential Enrollment Differs from Proving Prior Credential Possession

A second-factor step set to Required may lead a user without a credential into setting up the credential during authentication, depending on the mechanism and configuration. Freshly setting up an OTP does not prove the person possessed that factor before starting the login.

Therefore, retain an appropriate first-factor authentication mechanism and test scenarios where the user has no credential or has had their credential removed. Do not remove the password just because you see an OTP Form in the tree.

## 6. Why Copy a Built-in Flow?

The built-in copy is the reference point provided by Keycloak. For an organization-owned customization, using a copy helps:

- Preserve the original source for comparison.
- Express the purpose and version of the custom configuration through a dedicated alias.
- Test without changing the active point of use.
- Switch the binding back to the previous flow when rollback is needed.
- Review differences when upgrading Keycloak.

Operations permitted directly on built-ins can vary by change type and version. To alter structure for organizational needs, perform changes on a Duplicate copy rather than relying on editing the built-in flow.

A copy also does not mean copying the entire realm automatically. It does not create additional users, passwords, OTPs, clients, SSO sessions, or IdPs. If the flow uses features or providers requiring configuration outside the flow tree, those dependencies must still exist where it is deployed.

## 7. Copying Procedure via Admin Console

Assume we have:

```text
Test realm: training-lab
Test client: learning-web-pilot
Source flow: browser
New custom flow: browser-training-v1
```

### Step 1: Identify the Right Realm and Flow in Use

Open the Admin Console, select `training-lab`, then go to **Authentication** and the **Flows** list.

Before copying, record:

- Which flow is currently selected for the realm's Browser binding.
- Whether the test client has a flow override or separate flow selection mechanism.
- Whether IdP login, passkeys, or organizations are within the test scope.
- The Keycloak version and related enabled features.

If the current realm already uses a custom flow, decide whether the copy source should be the built-in or the currently running flow. Copying the built-in may omit previously added organizational policies. This lab assumes the `browser` source is the baseline to examine.

### Step 2: Duplicate the Flow

On the Browser flow row or in its detail screen, open the action menu and select **Duplicate**. Enter the new alias:

```text
browser-training-v1
```

After confirming, open the new flow and check its name to avoid accidentally editing the source. Menu placement may vary between UI versions; the core operation is creating a copy with a distinct name. [Keycloak guide on creating and copying flows](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### Step 3: Inspect the Copy Before Making Changes

Review the execution/subflow tree and record the requirements, order, and settings of steps that have a configuration icon.

A useful note table:

| Item | What to Record |
| --- | --- |
| Source | `browser` from the Keycloak version under test |
| New alias | `browser-training-v1` |
| Goal | Test browser login customization |
| Initial changes | No semantic changes compared to the source copy |
| Current binding | Keep the active production/current configuration |
| Rollback condition | Any critical login path behaves unexpectedly |

Do not assume the copy succeeded solely from a UI notification. Reopen the tree and verify that the necessary steps actually exist.

### Step 4: Make Incremental Changes on the Copy

You can add steps, add subflows, change requirements, adjust positions, or configure an execution, depending on requirements and provider capabilities.

After each change:

1. Identify which branch is affected.
2. Explain when that branch runs and when it is skipped.
3. Check requirements on both child steps and the parent.
4. Document expected behavior for users with and without credentials.
5. Only proceed with further changes while test results remain explainable.

There is no requirement to write a new provider just to change the order or structure of existing steps. If needs exceed built-in authenticators, that is a separate extension decision, not part of the Duplicate operation.

## 8. Bounded Customization Example: Examining the OTP Branch

The goal of this example is to understand the copy and how to modify a form login branch. This is not yet a realm-wide MFA policy.

### 8.1. Read the Current Configuration

In `browser-training-v1`, locate the forms branch and the Conditional 2FA branch. Record the actual configuration of the running version, especially:

- Which step authenticates the first factor.
- Which conditions decide whether 2FA runs.
- Which methods are Enabled, Disabled, Required, or Alternative.
- Whether there is a passkey/passwordless branch or a condition preventing extra factor prompts after passkey.

Do not copy names or structures verbatim from a screenshot of another version and assume it represents the current state.

### 8.2. Create a Variant in the Test Environment

If the test goal is to require users who have OTP to enter OTP on the password path, that branch can be designed with the relationship:

```text
Forms                                           Alternative
├── Username Password Form                      Required
└── Password branch OTP                         Required
    └── OTP Form                                Required
```

This is an illustrative structure for evaluating execution relationships. If replacing a Conditional subflow with this structure, remove or properly handle old conditions so a leftover condition from the previous tree does not mislead readers into thinking it still controls the new branch.

Other paths such as Cookie, broker, or passwordless must be reviewed separately. Do not delete these paths just to make a test produce the desired result.

### 8.3. Predict Outcomes Before Binding

| Scenario | What to Check |
| --- | --- |
| No SSO, using password, has OTP | Password branch must verify both password and OTP |
| No SSO, using password, no OTP | Check credential enrollment/required action policy or corresponding error |
| Valid SSO cookie present | Cookie branch may satisfy the flow without re-running the forms branch |
| Login via external IdP | May route to broker workflow; does not automatically go through OTP in Forms |
| Login via passkey | Evaluate the passkey path and authentication level policy properly |

If the actual requirement is "every access to critical applications must achieve a strong authentication level," you must also design SSO policy, authentication levels, and alternative paths. A local change in Forms is not sufficient to prove that requirement.

## 9. A Copy Only Takes Effect When Selected

Creating or editing `browser-training-v1` does not automatically make it the active flow. You must identify where flows are selected.

```mermaid
flowchart TD
    R[Authentication request] --> S[Determine protocol, client, and context]
    S --> F[Select flow per effective configuration]
    F --> E[Execute execution/subflow tree]
    E --> A[Complete related actions and checks]
    A --> P[Return protocol response to application]
```

### 9.1. Realm-Level Binding

For Browser flow, the UI may provide **Bind flow** in the action menu or a Bindings section depending on the version. Select the Browser type and choose the custom flow, then save.

Realm-level binding has broad scope across requests using that default. Do not bind to Client authentication just because you are testing for one client: that binding type serves application authentication, not user login screens.

Other binding types serve registration, reset credentials, and corresponding workflows. Choose a flow of the right type and for the right purpose.

### 9.2. Client Overrides or Flow Selection Mechanisms

Some client configurations allow overriding Browser or Direct grant flows. For testing, you can restrict the new version to a pilot client before considering changing the realm default.

However, check the effective configuration: a client overriding an old flow will not necessarily use the realm's new Browser binding. Mechanisms like Client Policies can also select flows under certain conditions.

Do not conclude "Keycloak did not save the change" before verifying that the test request uses the right client and is not routed to a different flow.

### 9.3. IdP First Broker Login and Post Login

For federated login, IdP configuration has separate flow selection points. The First login flow handles the first appearance of an external identity; the post login flow can perform additional steps after IdP login.

Do not attach an arbitrary Browser flow to First login flow just because it contains OTP. The two places have different contexts and purposes. In particular, account linking rules must be designed properly to avoid mislinking identities. [Keycloak guide on first broker login and post login flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_identity_broker_first_login).

## 10. Copying via Admin REST API

Admin REST is useful when preparing repeatable configurations or incorporating changes into configuration management pipelines. The following requests illustrate structure only; they contain no real tokens.

### 10.1. List Flows

```http
GET /admin/realms/training-lab/authentication/flows HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

A shortened response may contain properties such as:

```json
[
  {
    "id": "FLOW_ID_NGUON",
    "alias": "browser",
    "providerId": "basic-flow",
    "topLevel": true,
    "builtIn": true
  }
]
```

### 10.2. Copy by Source Alias

```http
POST /admin/realms/training-lab/authentication/flows/browser/copy HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

{
  "newName": "browser-training-v1"
}
```

The API documents the `newName` field to specify the new alias. Success returns `201 Created`; duplicate aliases may return `409 Conflict`. Afterward, re-read the flow list rather than guessing the new ID from the alias.

### 10.3. Read Executions of the Copy

```http
GET /admin/realms/training-lab/authentication/flows/browser-training-v1/executions HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

The endpoints above use the alias in the `{flowAlias}` position. Other endpoints use the flow ID; do not swap the two types just because the values look similar. When an alias contains special characters or spaces, properly URL-encode the path segment.

API structure and status codes should be checked against the documentation for the deployed Keycloak version. [Keycloak Admin REST API, Authentication Management](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

The identity calling the API must hold appropriate realm configuration management permissions. Admin tokens belong in backend services or operations tools, never exposed to end-user browser clients.

## 11. Testing Flows Across Entry Paths

A single successful login does not prove the flow is correct. You must test both permitted paths and paths that must be blocked.

| Case Group | Examples to Include |
| --- | --- |
| SSO session | No cookie, valid cookie, expired cookie |
| Credentials | Correct/wrong password, has OTP, no OTP, wrong OTP or OTP removed |
| Other methods | Passkey, WebAuthn second factor, recovery code if supported |
| IdP | First-time and subsequent broker logins |
| Client | Pilot client, client using realm default, client with separate override |
| Related workflows | Registration, forgot password, and active required actions |
| Account | Disabled user, user required to update credentials |
| Navigation | Cancel login, go back, try another way, and restart |

Test in a clean browser context to observe full authentication, and also re-test in a session with SSO. Using only a tab that already holds a cookie can let the Cookie branch mask errors in Forms.

### 11.1. Testing Missing Credentials

Create a test user without OTP or WebAuthn, then log in. Record whether the system skips the step, prompts for setup, or denies access. Compare against the established business policy.

Next, try removing the credential from a user who previously logged in. This is how you uncover branches the design team might not have anticipated.

### 11.2. Verify the Effective Flow Used

Record the realm, client, binding/override, custom alias, and the login path taken. Appropriate test-environment events or logs can supplement evidence, but never log passwords, OTPs, or tokens in reports.

Only conclude a change has been tested after proving the request actually selected that flow. A flow name appearing in the admin list is not sufficient.

## 12. Rollout and Rollback

Flow configuration directly affects login availability. In the test environment, maintain a valid administrative path so bindings can be switched if the new version causes errors.

Recommended rollout procedure:

1. Record current bindings and overrides.
2. Create a copy with an alias reflecting purpose and version.
3. Make an explainable group of changes.
4. Test on an appropriate test client or realm.
5. Check related SSO, IdP, and credential recovery paths.
6. Switch the point of use to the new version within the selected scope.
7. Monitor login errors and keep the previous version for rollback.

If rollback is needed, restore the exact binding or override that was changed. Fixing only the realm binding while a client still overrides the faulty version will not restore that client's previous behavior.

Do not delete a flow that is still referenced by a client, IdP, or other configuration. Inventory usage before cleaning up old versions.

Changing a binding does not automatically revoke issued access tokens or terminate all existing SSO sessions. If a new policy must apply to active sessions, design session and authentication level impacts separately. Do not treat a flow change as a system-wide logout campaign.

## 13. Managing Copies During Upgrades or Environment Promotions

### 13.1. Copies Are Not Live Links to Built-ins

`browser-training-v1` is a separate configuration. Do not assume it will automatically inherit changes from the built-in Browser flow when Keycloak upgrades.

During an upgrade:

- Compare the new version's default flow against your custom configuration.
- Review changes related to passkeys, 2FA, organizations, or credentials.
- Decide which differences need to be incorporated into the custom copy.
- Re-test against representative data and entry paths.

Maintaining descriptions of the copy's source and goal helps distinguish intentional changes from inadvertently missed new steps.

### 13.2. Aliases and IDs Across Environments

IDs of flows, executions, or authenticator configurations should not be assumed identical across realms. When automating, look up and map the exact resources, or use controlled export/import mechanisms.

Copying a flow via API within the same realm differs from migrating the entire configuration to another realm. The target environment also needs the providers, IdPs, roles, conditions, and credential settings the flow depends on.

A flow configuration does not copy user credentials. Testing with users lacking credentials in the target environment is necessary to uncover enrollment/additional requirement issues.

## 14. Common Errors and Root Cause Troubleshooting

| Symptom | What to Check |
| --- | --- |
| Duplicated flow but login did not change | Copy is not bound yet or request uses a different client override |
| Newly added screen does not appear | Cookie SSO succeeded, parent branch was skipped, or IdP path bypassed that step |
| Alternative does not run after adding Required | Required/Alternative relationship at the same level and need for subflows |
| User without OTP can still log in | Conditional subflow may only run for users with configured credentials |
| User is redirected to OTP setup | Missing credential enrollment/required action policy |
| IdP login skips step in Forms | Check first/post broker flow and actual brokering path |
| Machine-to-machine client fails after edit | Client authentication may have been changed instead of Browser flow |
| Changed realm binding but one client still fails | Client still has an override or separate flow selection mechanism |
| Missing new methods after upgrade | Copy does not automatically match the new version's built-in |
| Rollback did not restore behavior | Must restore binding, override, and dependent configurations that changed |

## 15. Complete Lab Exercise

Use a test realm and a pilot client capable of browser login.

1. Record the current Browser binding and overrides.
2. Open the source Browser flow and describe the actual Cookie, Forms, and 2FA branches.
3. Duplicate it as `browser-training-v1`.
4. Review the executions/subflows to verify the copy.
5. Bind the semantically unchanged copy to an appropriate test scope.
6. Verify basic behavior matches the source.
7. On the copy, make a targeted branch change and predict the outcome.
8. Test at least no-SSO/with-SSO and with/without relevant credentials.
9. If using an IdP, test both first-time and subsequent logins.
10. Roll back to the old binding or override, then verify login recovers.

Lab results should include the source alias, copy alias, flow selection point, change made, and an outcome table per login path. A copy only becomes a trustworthy customization when the operations team can explain why each branch runs or is skipped and can cleanly switch back to the previous configuration.