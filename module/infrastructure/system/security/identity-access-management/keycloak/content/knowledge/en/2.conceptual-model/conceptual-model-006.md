# Authentication Flow, Execution, and Required Action

## 1. Why do we need an authentication flow model?

A login screen may show only two fields—username and password—yet the policy behind it is often more complex. The system may detect an existing SSO session, redirect the user to an identity provider, require an additional factor, or force the user to complete account setup before returning to the application.

Keycloak organizes this work using an **authentication flow**. Understanding flow structure helps administrators answer accurately which steps a user must go through and under what conditions a branch may be skipped.

This lesson uses three concepts:

| Concept | Role | Example |
|---|---|---|
| Authentication flow | Structure organizing steps and branches in a process | Browser login flow |
| Execution | One placement of a step or subflow in the structure, with requirement and configuration | Password entry step inside a branch |
| Required action | A task the user must complete to finish accessing per account requirements | Changing a temporary password or configuring OTP |

The foundational definitions are presented in the concepts section of the [Keycloak documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/overview/concepts.adoc). The sections below place them in design scenarios without treating an illustrative diagram as the default configuration of every version.

## 2. A flow is a multi-level structure

A flow can contain steps and subflows. Subflows in turn contain other steps. This structure allows expressing rules such as "use one of these login methods" or "when entering this branch, complete all steps in the branch."

Illustrative model:

```text
Browser entry
├── Existing session                         ALTERNATIVE
└── Login by credentials                     ALTERNATIVE
    ├── Username and password                REQUIRED
    └── Additional factor                    REQUIRED
```

In this hypothetical example:

- At the top level, a valid session and credential login are two alternative paths.
- If the credential branch is taken, both steps inside it are required.
- Requiring two steps inside the credential branch does not mean every user with an SSO session will be prompted for both steps again.

The third point is crucial. To require re-authentication for a sensitive context, you must explicitly design a re-authentication policy or authentication level. Simply adding a step beneath a branch that can be skipped will not express that requirement.

Flows are not only for browser login. Processes such as registration, credential recovery, or first-time linking via an identity provider also have their own contexts and flow configurations. Do not assume changing the Browser flow changes every entry path into an account.

## 3. Authenticator and execution are not the same object

An authenticator can be understood as a type of step capable of performing a task. An execution is where that step type is used in a specific flow, with its position, requirement, and corresponding configuration.

Learning example: a step type for verifying OTP may be used in two flows with different purposes. The requirement or configuration of an execution in flow A must not be inferred from an execution in flow B.

The [Server Developer Guide](https://www.keycloak.org/docs/latest/server_development/index.html) distinguishes authenticators, executions, and per-execution configuration. Understanding at this model level is sufficient for administering flows; you do not need to implement extension code to use built-in steps.

An execution does not necessarily display a screen. Checking an existing session can complete without interaction; a credential entry step requires user input. Thus, the number of rows in a flow table does not equal the number of screens a user sees.

## 4. Requirements control evaluation behavior

In the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html), requirements include these key values:

| Requirement | Core meaning |
|---|---|
| `REQUIRED` | Required elements at the level under evaluation must succeed |
| `ALTERNATIVE` | One succeeding alternative path can satisfy that level when the structure allows |
| `DISABLED` | The element does not participate in evaluation |
| `CONDITIONAL` | Used for subflows; conditions determine whether the subflow is treated as required or skipped |

Do not treat `ALTERNATIVE` as "the user can skip at will." It is a flow evaluation rule. Whether an alternate selection screen appears also depends on which steps are configured and which credentials the user holds.

Nor should you mix `REQUIRED` and `ALTERNATIVE` at the same level and assume everything runs in visual order. The documentation notes that required elements at a level can prevent alternative elements at the same level from executing. When you need "A or (B and C)", express it using a clearly structured subflow.

```text
Login choice
├── Option A                          ALTERNATIVE
└── Option B with two steps           ALTERNATIVE
    ├── B                             REQUIRED
    └── C                             REQUIRED
```

This is an illustrative logical structure. Replace A/B/C with real steps only after verifying which requirements those steps support and their behavior on your target version.

## 5. Conditional subflows and credential-configured conditions

A conditional subflow uses conditions to determine whether the branch is required. Distinguish **evaluating the condition** from **executing the authentication steps** inside the branch.

Conceptual example:

```text
Primary authentication step                REQUIRED
Additional authentication branch           CONDITIONAL
├── Condition: user already has suitable credential
└── Additional credential check step       REQUIRED
```

If the condition asks "does the user already have OTP?", someone without OTP may not enter the branch. That configuration expresses using an already-enrolled factor, not a policy forcing every account to register MFA.

The official documentation on [authentication conditions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/conditions.adoc) points out the meaning of conditional configurations when no 2FA credential exists. When designing a mandatory policy, handle both factor enrollment and subsequent factor usage.

An illustrative requirement matrix:

| Account state | Business requirement | Design needed |
|---|---|---|
| No additional factor yet | Must register before using the application | Enrollment path and required action or corresponding configuration |
| Already has additional factor | Must prove the factor in required contexts | Execution and applicable conditions |
| Lost factor | Recover access via a controlled procedure | Dedicated recovery flow and support process |
| Already has session | Must elevate authentication level for sensitive operations | Appropriate re-authentication or step-up policy |

A single checkbox or a single execution does not automatically solve all four rows.

## 6. Required actions are tasks still to be completed

A user may prove their current credentials yet still not complete login because the account has pending tasks. For example, a user logging in with a temporary password must set a new password; an account missing mandatory fields must update its profile.

Actions such as Update Password, Configure OTP, Verify Email, or profile updates depend on system capabilities and configuration. A required action can be assigned to an individual user, set as a default for new users, or triggered by policy. [Source: Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Do not assume a required action is a screen that appears on every login. Behavior depends on action type and trigger conditions. A completed action may no longer be needed next time, while policy changes or account state changes can introduce new requirements.

Conceptual diagram:

```mermaid
flowchart TD
    A[Begin login request] --> B[Execute appropriate authentication flow]
    B --> C{Authentication satisfies requirements?}
    C -->|No| D[Deny or handle error]
    C -->|Yes| E{Any applicable required actions remain?}
    E -->|Yes| F[User completes action]
    F --> E
    E -->|No| G[Complete process and return to application]
```

This diagram expresses responsibility relationships, not a fixed ordering across every action or protocol-specific edge case.

### Configure OTP differs from OTP Form

A helpful way to remember by task:

- **Configure OTP:** enrolls an OTP credential for the account.
- **OTP Form:** verifies OTP proof during authentication within the flow.

Merely enrolling the factor does not prove the factor will be checked on every login path that needs protection. Conversely, requiring factor verification without an enrollment or recovery process can trap users in a blocked state.

## 7. Bindings determine which flow is actually used

Creating or editing a flow is not enough for it to serve login requests. You must verify which context the flow is bound to, such as realm-level bindings or client overrides where supported by the version and configuration.

A common scenario:

```text
Administrator copies and edits flow "employee-login"
The client under test still uses the old Browser binding
Result: the login screen does not change
```

During troubleshooting, check which flow is actually selected before continuing to edit individual executions. Also check whether an existing SSO session, an IdP login path, or another mechanism is causing the observed branch to be bypassed.

Administrative procedures should copy an existing flow to create the tailored configuration, give it a meaningful name, and switch the binding after testing. Before changing administrative flows, ensure a defined recovery path exists to avoid locking operators out of the system.

## 8. Design example for an employee portal

Hypothetical requirements:

1. Employees must prove a primary factor.
2. New employees must enroll an additional factor before completing access.
3. Subsequent logins must satisfy the additional authentication policy.
4. Sensitive operations may require re-authentication in their specific context.
5. Losing a factor must go through a managed recovery procedure.

Responsibility breakdown:

| Requirement | Where to examine |
|---|---|
| Prove primary factor | Authentication flow and accepted credentials |
| Enroll new factor | Required actions and account policy |
| Verify enrolled factor | Executions, subflows, conditions, and flow requirements |
| Re-authenticate when needed | Sessions, client context, and authentication level policy |
| Recovery | Recovery flow, support procedures, and verification mechanisms |

Do not turn these rows into "every account must always use password and OTP" when real requirements allow other methods. First determine the required assurance level, then choose accepted methods and design each path.

## 9. Testing a flow across multiple states

Testing only an account that already has all credentials and a fresh session will miss many branches. A meaningful test suite might include:

| Scenario | What must be observed |
|---|---|
| New account without additional credential | Does it complete mandatory enrollment? |
| Account with additional credential | Which branch executes and what proof is requested? |
| Incorrect credential entered | Is it blocked at the expected checkpoint? |
| Existing SSO session | Which branches are skipped, and does that match requirements? |
| Access from a client with an override | Is the expected flow selected? |
| User authenticating via external IdP | Where are policies enforced and what proof is trusted? |
| Canceling a required action | Does it block completing access as required? |
| Lost or deleted credential | Does a policy-compliant recovery path exist? |

For MFA, include both a test verifying that an unenrolled user cannot bypass the policy and a test verifying that legitimate users are not trapped with no recourse.

Do not rely on hiding a UI button to replace a flow condition. Other clients or protocol paths must still be evaluated against the same assurance requirements.

## 10. Structured diagnosis instead of random edits

When a step does not appear, ask step by step:

1. Which realm and client is the request hitting?
2. Which flow is selected by bindings or overrides?
3. Did an existing session or an alternative branch already succeed?
4. Are subflow and execution requirements set at the right level?
5. Which account or credential is the condition evaluating?
6. Is the step disabled or misconfigured?
7. Is a required action blocking at a later stage?

When a step appears too often, re-check its purpose: is it a per-login credential check, an enrollment action, or a requirement caused by an unsatisfied policy? Do not remove actions or change requirements just to skip a screen without understanding the cause.

Logs and events should be correlated using appropriate correlation IDs, avoiding writing credentials or OTP codes into logs to trace flows.

## 11. Self-check

**Question:** Does placing OTP in a conditional branch that runs only when an account already has OTP force all new users to set up OTP?

**Answer:** That cannot be inferred. You need an enrollment policy and execution path for users without the factor, and you must test the actual paths.

**Question:** Does assigning Configure OTP replace checking OTP on subsequent logins?

**Answer:** No. Credential enrollment and credential verification are two distinct tasks.

**Question:** A new flow already has all executions configured, yet users still see the old behavior—what should you inspect first?

**Answer:** Verify which flow is actually selected, session state, and alternative branches before making further execution edits.

The flow, execution, and required action model turns authentication requirements into paths that can be analyzed, verified, and operated per account state.
