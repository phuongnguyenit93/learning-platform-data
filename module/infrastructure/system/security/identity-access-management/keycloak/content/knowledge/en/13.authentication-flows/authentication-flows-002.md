# Flow, Subflow, Execution, and Execution Order

In Keycloak, an authentication flow is not simply a list of screens displayed from top to bottom. It is a tree of authentication steps and processing branches. Each step is evaluated within its parent's scope, according to its requirement, current state, and the outcomes of related steps.

Therefore, two configurations containing the same authenticators but nested differently into subflows can produce completely different login policies. Changing a step from Required to Alternative also does more than make it "optional." It changes how Keycloak determines whether a group has met its requirements.

This lesson explains how to read and design flow trees in the Keycloak identity management platform, using language- and framework-neutral examples. The goal is to deduce the actual path of an authentication attempt rather than just recognizing row names in the admin interface.

## 1. Four Concepts to Keep Separate

### Flow: A Workflow Definition

A flow is a container of steps and step groups for an authentication context. Keycloak has distinct contexts such as browser login, registration, credential recovery, or handling login via an identity provider.

A flow can serve as the entry point selected by the system for a type of request. Creating a flow definition does not make every login request use it automatically. You must examine how the flow is selected or bound to the context in question.

In this lesson, examples primarily cover browser login flows. Do not infer that a step displaying a browser form can be used as-is for every other protocol or authentication flow type.

### Subflow: A Nested Group Inside the Tree

A subflow is a group containing child elements that helps represent policy scope. It is placed inside a parent flow and has a requirement at that position. The elements inside have their own requirements relative to this subflow.

The key point is the **direct parent level**. An OTP Form set to Required inside an Alternative subflow does not mean OTP always runs on every login. It is mandatory when the corresponding parent branch is actually executed and requires that step.

### Execution: An Execution Position

An execution represents a configured step in a flow. For an authenticator step, it binds execution logic with the corresponding requirement, position, and configuration. Examples include checking an SSO cookie, displaying a username and password form, or validating an OTP.

An authenticator type is not identical to a specific execution. The same type may appear at different positions with different configurations or scopes. When analyzing an incident, simply saying "OTP is Required" is insufficient; you must specify which OTP, in which subflow, and what requirement the parent subflow holds.

### Order: Execution Relationship Within a Scope

Executions and subflows are ordered within their parent group. Order determines which step is evaluated first, subject to requirement rules and authenticator behavior. You cannot take all visible rows, ignore indentation, and read them as a flat list.

Keycloak admin documentation describes flows as containers of authentications, screens, and actions; indented rows belong to subflows and may or may not execute depending on parent behavior. [Authentication flows in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

## 2. Read the Tree Before Reading the Order

Consider the following illustrative tree. This is a learning example and is not guaranteed to match the exact default flow of every Keycloak version:

```text
Browser Lab
├── Cookie                              ALTERNATIVE
└── Interactive Forms                   ALTERNATIVE
    ├── Username Password Form          REQUIRED
    └── OTP When Configured              CONDITIONAL
        ├── Condition - User Configured  REQUIRED
        └── OTP Form                    REQUIRED
```

There are three scopes:

| Parent Scope | Direct Sibling Elements |
|---|---|
| Browser Lab | Cookie, Interactive Forms |
| Interactive Forms | Username Password Form, OTP When Configured |
| OTP When Configured | Condition - User Configured, OTP Form |

Cookie and Username Password Form are not siblings. Interactive Forms and OTP Form are not siblings either. This must be established before applying Required or Alternative rules.

Each line in the tree can be described by a path:

```text
Browser Lab / Cookie
Browser Lab / Interactive Forms / Username Password Form
Browser Lab / Interactive Forms / OTP When Configured / OTP Form
```

Paths are more helpful than short names when discussing a large flow with multiple groups using OTP, WebAuthn, or condition checks.

In the admin interface, display names and indentation help read the structure. Do not rely solely on group names like "MFA Required" to infer policy; names are labels for humans, while actual requirements and the tree control the path.

## 3. Requirements Decide How a Level Is Satisfied

| Requirement | How to Understand |
|---|---|
| REQUIRED | Mandatory elements in the scope must complete successfully |
| ALTERNATIVE | One successful option can suffice for the group of alternative choices |
| DISABLED | Element is excluded from execution and success evaluation |
| CONDITIONAL | For subflows only; determines whether to apply the group based on conditions |

According to Keycloak rules, if the same level has Required elements that must execute, Alternative elements at that level are not used as a chain of supplementary options. A Conditional subflow whose conditions are all true behaves like Required; a false condition makes the group behave like Disabled. [Keycloak requirement rules](https://www.keycloak.org/docs/latest/server_admin/).

### Required Does Not Mean Always Showing a Screen

A Required execution may check state or perform an action without displaying a form. Being mandatory to succeed and having an interactive screen are two different properties.

Furthermore, Required depends on whether the parent executes. If the parent is skipped because another Alternative branch succeeded, Required steps inside that parent do not become independent external obligations.

### Alternative Does Not Mean "Skip If You Want"

In a group of alternatives, the system still needs one valid path for the group to succeed. Choosing Alternative is not a way to automatically let all users skip an authentication step.

Alternative also does not guarantee that when a user enters invalid credentials, Keycloak will automatically try every remaining branch. Failure outcomes, form challenges, and allowing selection of other methods depend on the authenticators and configuration.

### Conditional Does Not Mean "Deny When False"

A false condition usually causes the Conditional subflow not to be applied. It does not automatically turn into a denial of the entire login.

For example, a group "MFA for users with role operator" contains a role check condition and OTP. Users without the role can proceed without passing through this group. If the goal is to deny users lacking the role, design an explicit deny branch; do not use an MFA activation condition as an implicit deny rule.

### Disabled Does Not Mean Configuration Was Deleted

A Disabled step can still remain in the definition while not participating in the authentication path like an enabled step. When re-enabled, its old configuration may still take effect. Therefore, check both configuration and requirement when restoring a step.

## 4. Tracing Three Login Attempts on the Same Tree

Returning to the Browser Lab tree. Assume only the mechanisms drawn in the tree are considered, with no authentication level elevation requests or other policies altering the path.

### Case A: SSO Cookie Satisfies the Requirement

1. Keycloak evaluates Cookie at the Browser Lab level.
2. Cookie verifies an appropriate login state.
3. The top level has one successful Alternative option.
4. Interactive Forms does not need to run.
5. Password and OTP steps inside Interactive Forms are not executed in this attempt.

The conclusion is that the Forms branch was skipped. Do not log analysis as "OTP Required was wrongly skipped by Keycloak" when OTP sits inside an unselected parent branch.

However, Cookie succeeding does not imply the SSO session meets a specific MFA level. Requirements for authentication freshness, assurance level, or step-up must be represented and verified with corresponding mechanisms; merely seeing OTP in one branch does not prove every SSO usage went through OTP.

### Case B: No SSO Cookie, User Already Has OTP

1. Cookie cannot authenticate using existing SSO state.
2. Keycloak enters Interactive Forms as a remaining eligible option.
3. Username Password Form requires the user to prove identity with a password.
4. After that step succeeds, the user is identified for subsequent steps.
5. Condition - User Configured sees that the needed OTP credential is configured in the example context.
6. The OTP When Configured subflow is applied.
7. OTP Form must complete successfully for the Forms branch to complete.

Here, OTP is Required inside the activated group. A correct password alone is not enough to finish the Forms branch.

### Case C: No SSO Cookie, User Does Not Have OTP

1. Keycloak enters Interactive Forms.
2. Username Password Form completes successfully.
3. Condition - User Configured is not satisfied for the example's OTP configuration.
4. The OTP When Configured group is skipped.
5. The branch can complete without requiring OTP if there are no other requirements.

This tree expresses "ask for OTP when the user has configured it," and cannot be treated as "mandatory MFA for all users." If policy requires all users to enroll a second factor, an enrollment policy or appropriate handling path must be added.

### Summary Table

| Initial Condition | Interactive Branch | Password | OTP per Example Tree |
|---|---|---|---|
| SSO satisfies requirement | Does not need to run | Not asked again | Not asked again in this branch |
| No SSO, OTP configured | Runs | Mandatory | Mandatory after password |
| No SSO, OTP not configured | Runs | Mandatory | Conditional group skipped |
| No SSO, wrong password | Not satisfied | Fails or continues challenge per mechanism | Not treated as having passed password |

## 5. Execution Order Also Includes Pausing and Resuming

An execution does not necessarily start and finish within the same HTTP request. It may return a challenge, such as a login form, an OTP prompt, or a redirect to another authentication system.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant K as Keycloak Flow Processor
    U->>B: Open application requiring login
    B->>K: Start authentication
    K->>K: Select flow and evaluate appropriate branch
    K-->>B: Challenge for username/password entry
    U->>B: Submit credentials
    B->>K: Continue authentication attempt
    K->>K: Verify, mark step complete
    K->>K: Evaluate conditional subflow
    K-->>B: OTP challenge if group applies
    U->>B: Submit OTP
    B->>K: Continue authentication attempt
    K->>K: Complete remaining obligations
    K-->>B: Protocol authentication result
```

Thus, configuration order is logical order, not a schedule for sending all screens at once. The state of the authentication attempt lets Keycloak know which step is awaiting interaction and which steps are completed.

A displayed challenge does not mean the execution has succeeded. The user can still enter wrong input, abandon the flow, time out, or choose another supported path.

Events like refreshing the page, opening additional tabs, or using the Back button must be tested against the authentication session mechanism. Do not assume seeing the OTP page twice means there are two OTP executions in the tree; it could be a repeated challenge, another authentication session, or incomplete interaction state.

## 6. Order Must Respect Data Dependencies

Some steps only make sense after the user is known. For example, checking roles, user attributes, or registered credential types requires an appropriate identity context.

If those steps are placed before user identification, administrators may encounter:

- Conditions lacking sufficient data to evaluate as expected.
- Authenticators unable to process because the user has not been identified.
- Users routed into a path unsuitable for their credential state.
- A security check running only in one branch while skipped in another.

Distinguish between **identifying the user** and **proving the user**. A form accepting a username may identify the account without proving the sender has the right to use that account. Do not treat account lookup results as authentication.

When designing, document dependencies as:

```text
Check configured credential
  requires: user is identified in the right context

Require OTP to complete authentication
  requires: parent branch is active and an appropriate first factor exists

Check user session policy
  requires: identity is clear and check position aligns with login paths
```

A dependency list helps explain why dragging a row upward can alter security even when the requirement stays the same.

## 7. Use Subflows to Place Policy Parentheses Correctly

Boolean-like expressions can help organize thinking, provided you remember flows also involve challenges and authenticator behaviors.

Suppose the business requirement is one of two ways:

```text
Passwordless method
OR
(Password AND OTP)
```

The conceptual representation is:

```text
Choice of Authentication Methods
├── Passwordless Path                ALTERNATIVE
│   └── Passwordless authentication  REQUIRED
└── Password and OTP Path            ALTERNATIVE
    ├── Password check               REQUIRED
    └── OTP check                    REQUIRED
```

The step labels in this example describe responsibilities, not a literal list of providers to copy verbatim into the Admin Console. You must select actual authenticators, user identification context, and appropriate credential policies during implementation.

The key is that the two outer branches are alternatives; inside the password branch, both steps are mandatory. The subflow creates parentheses around the password and OTP pair.

### Mistake of Flattening Methods

```text
Authentication Methods
├── Password check                   ALTERNATIVE
├── OTP check                        ALTERNATIVE
└── Passwordless authentication      ALTERNATIVE
```

The flattened tree no longer expresses the "password and OTP" pair. One successful Alternative option can suffice at that level. Additionally, the OTP step may lack user context without an appropriate identification step.

### Mistake of Mixing Requirements at the Same Level

```text
Browser Lab
├── Cookie                           ALTERNATIVE
├── Username Password Form           REQUIRED
└── OTP Form                         REQUIRED
```

Do not read this tree as "try Cookie first; if that fails, require password and OTP." Required and Alternative at the same level do not create such a fallback pattern. Group the mandatory steps into a subflow and place that group in an Alternative relationship with Cookie if that is the desired policy.

After fixing the tree, also review what Cookie means: which sessions it allows reusing and whether they meet current requirements.

## 8. Read Conditions as Activation Gates for a Group

A condition is a special execution used to evaluate criteria for a Conditional subflow. It does not necessarily prove the user possesses an additional authentication factor.

Conceptual example:

```text
Interactive Login
├── Username Password Form           REQUIRED
└── Extra Verification for Operators CONDITIONAL
    ├── Condition - User Role        REQUIRED
    └── OTP Form                     REQUIRED
```

The condition is configured to recognize the target role. The tree above should be read as:

```text
After completing the password step,
if the group's role condition is satisfied,
then the group's OTP must be completed.
```

Do not read it as:

```text
Only users with the role may log in.
```

Without the role, the condition can cause the group not to apply and the user still proceeds according to remaining obligations.

When there are multiple conditions in the same group, determine their evaluation relationship. In the conditional mechanism described in Keycloak, all conditions must be satisfied for the group to apply. Do not place two conditions in the same group and assume they act as an OR choice.

A Conditional subflow without suitable conditions is also not a way to write "always run." Create a subflow with a requirement expressing true intent and check configuration for the version in use.

If conditional denial is desired, explicitly express the condition triggering a deny branch and the deny action. Designing allow or deny policies requires control test cases, especially users lacking roles, lacking attributes, or lacking credentials.

## 9. A Defined Flow Is Not Necessarily the Used Flow

Before analyzing an unusual path, verify the exact flow selected by the request. A realm may contain multiple definitions with similar names, test copies, or different selections based on client context and policies.

The verification procedure should be:

1. Identify the realm and client sending the request.
2. Identify the request type: browser login, another flow, or an identity brokering stage.
3. Check the effective binding or flow selection mechanism.
4. Open the selected flow and reconstruct the tree from the root level.
5. Check execution configurations along the relevant path.
6. Cross-check with the test user's session and credential state.

Do not edit a flow named `browser-test` and then conclude Keycloak failed to apply changes if the client still goes through a different flow.

Login via an external IdP also has separate stages. Do not assume placing a step after the redirector in Browser flow will always make it run after the IdP returns. For post-IdP processing requirements, inspect the exact flow designated for that broker stage. Keycloak documentation describes Post Login Flow for adding actions after IdP login. [Keycloak post login flow](https://www.keycloak.org/docs/latest/server_admin/).

This is a matter of selecting the right workflow before examining order within the workflow. A well-designed tree that is not on the actual authentication path will not protect the request in question.

## 10. Do Not Conflate Flow Executions with Required Actions

Executions in an authentication flow control the steps of the current process. Required actions require the user to complete an account action, such as updating profile info or setting up a credential, according to policy and timing.

This distinction affects how results are interpreted:

- Seeing the OTP setup page does not mean the user just proved a previously registered OTP.
- Having OTP Form Required is not enough to conclude users lacking OTP are always denied.
- A second factor needs first-factor context and a corresponding enrollment policy.

Keycloak documentation notes that some second-factor authenticators set to Required may lead users to set up a credential if they do not have one. Therefore, test both users with and without credentials when evaluating policy. [Keycloak authentication flow design notes](https://www.keycloak.org/docs/latest/server_admin/).

If the business requirement is that users must possess a previously issued factor, that is different from "let them set up the factor right after entering a password." The flow tree, required actions, and credential issuance process must together express this intent.

## 11. Method for Designing and Verifying a Flow Tree

### Start with Policy Statements

Example:

```text
Allow reusing an SSO session that meets requirements.
If interactive authentication is needed, require a password.
For users who already have OTP per the sample policy, also require OTP.
Do not treat missing OTP as a denial in this sample configuration.
```

Writing the policy in sentences first helps spot things the tree does not yet describe, such as MFA for everyone or handling users without credentials.

### Translate into a Tree with Clear Scopes

For each element, record:

| Attribute | Question |
|---|---|
| Parent | Which group is this step evaluated within? |
| Requirement | Is it required, alternative, conditional, or disabled? |
| Order | Which steps must it precede or follow? |
| Preconditions | Which user, session, or credentials must already be known? |
| Outcomes | Where do success, challenge, not-applicable, or failure lead? |
| Scope | Can another branch complete without passing through this step? |

### Test Paths with Control Cases

| Test Case | Question to Answer |
|---|---|
| No SSO, has OTP | Does it go through password then OTP in the right order? |
| No SSO, no OTP | Does skip, setup, or deny match the policy? |
| SSO satisfies requirement | Which branch is reused and which does not run? |
| Wrong password | Can any path be unintentionally treated as successful? |
| Wrong or abandoned OTP | Does the branch retain the unfulfilled obligation? |
| With and without condition role | Is the group enabled or skipped with the right meaning? |
| External IdP | Are post-broker steps in the right flow? |
| Different client or context | Does it actually select the same flow or a different one? |

When testing tree changes, record the definition version, binding, and credential state. A login still using an old SSO cookie may bypass the edited branch, making the administrator think the change had no effect.

## 12. Quick Diagnosis from Symptoms

| Symptom | Where to Check |
|---|---|
| OTP Required but not prompted | Was the parent skipped by another branch or condition? |
| SSO stops working after adding a step | Were Required and Alternative mixed at the same level? |
| User without role can still log in | Is the condition activating a group or is there an actual deny branch? |
| User without OTP still gets in | Did `Condition - User Configured` cause the group to be skipped? |
| Condition does not know the account | Did the step run before sufficient user context existed? |
| Post-IdP login misses check step | Are the right broker stage and related flow being used? |
| Edited flow but behavior unchanged | Binding, client selection, existing SSO, and right flow copy |
| Same step name but different behavior | Execution configuration, parent path, and requirement at each position |

To read a flow accurately, read the tree from the root, identify sibling elements, apply requirements within the proper scope, and trace each step's state across interaction rounds. Row order only carries full meaning alongside subflow structure, conditions, and actual authentication context.