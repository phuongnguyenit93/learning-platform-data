# REQUIRED, ALTERNATIVE, CONDITIONAL, and DISABLED

A requirement is the rule Keycloak uses to decide how an execution or subflow participates in authentication. The four values—REQUIRED, ALTERNATIVE, CONDITIONAL, and DISABLED—control more than whether a screen is shown; they determine which paths can lead to a successful login.

Most importantly, a requirement only has meaning within the flow structure. An OTP set to REQUIRED inside an ALTERNATIVE branch does not necessarily require OTP for every login. To evaluate it properly, you must read the parent level, sibling elements, and any paths that might bypass that branch.

This lesson focuses on the semantics of the four requirements at the Keycloak configuration level. The examples are independent of the language and framework of the application using OIDC or SAML.

## 1. Read the Flow as a Scoped Tree

A flow can contain direct executions and subflows. Subflows in turn contain child elements. Always draw indentation:

```text
Login flow
├─ Existing session recognition branch          ALTERNATIVE
└─ Interactive authentication branch             ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

At the outer level, the two branches are alternatives to each other. Inside the interactive branch, password and OTP are mandatory steps of that specific branch.

From this tree, two different questions can be asked:

- Once inside the interactive branch, is OTP mandatory? Yes, because it is REQUIRED within that branch.
- Does every successful login path go through OTP? Not necessarily, because the outer session recognition branch can succeed first.

Mistakes often come from answering the second question just by looking at a single line showing OTP REQUIRED.

Whenever reading a configuration, note the immediate parent element. Two lines with the same name sitting in different subflows do not share the same decision scope.

## 2. Meaning of the Four Requirements

| Requirement | Meaning in the Evaluated Scope |
|---|---|
| REQUIRED | Mandatory elements must complete successfully; a mandatory step failing prevents the corresponding flow from completing |
| ALTERNATIVE | One option can suffice to satisfy the group of alternatives; not all options need to complete |
| CONDITIONAL | Used for subflows; conditions determine whether the subflow behaves as REQUIRED or DISABLED |
| DISABLED | Excludes the element from execution and from determining flow success |

A special rule: if REQUIRED and ALTERNATIVE are placed at the same level in the same flow, the ALTERNATIVE elements are not executed. See [Keycloak execution requirements](https://www.keycloak.org/docs/latest/server_admin/).

The words AND and OR can help remember intent, but a flow is not a pure Boolean expression. Executions can display challenges, wait for user input, handle redirects, or terminate with errors. Do not ignore those behaviors when designing fallbacks.

## 3. REQUIRED: Mandatory Within the Actually Selected Branch

Example of a group with no alternative branches:

```text
Interactive authentication                      REQUIRED
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     REQUIRED
```

The intent is that both steps must be satisfied in this subflow. If the password is invalid, the user is not considered done merely because they can provide an OTP. If OTP is not completed, a valid password alone is not enough to finish the branch.

However, the word REQUIRED does not automatically create preconditions for an execution. OTP requires proper identification of the user and the associated credential. Placing OTP before the user identification step does not create a valid flow simply because both are marked REQUIRED.

### REQUIRED and Credential Enrollment

It is also necessary to distinguish:

```text
Performing an authentication factor during login
                         versus
Enrolling that factor for the account
```

If the user lacks the needed credential, the outcome depends on the authenticator and related required action configuration. When deploying mandatory OTP, test the enrollment path, recovery path, and accounts without OTP; do not test only accounts that are already enrolled.

A sound configuration must answer: how will a user subject to mandatory MFA who has not enrolled yet be guided to enroll, and is there any path that issues a login result before that requirement is met?

## 4. ALTERNATIVE: One Option Can Satisfy, Not Every Failure Is Skipped

A choice group could look like:

```text
Second authentication proof                      REQUIRED
├─ OTP method                                    ALTERNATIVE
└─ Security key method                           ALTERNATIVE
```

This is a conceptual tree for allowing one of two methods. Actual methods must be supported by authenticators, credentials, and the Keycloak version. Do not create two rows and assume users will automatically get the desired choice experience.

ALTERNATIVE does not mean "nothing is mandatory." If the subflow containing alternatives is REQUIRED, it still needs one sufficient option to succeed for completion. Setting all options to DISABLED does not turn that group into valid authentication proof.

### Order and Challenges

If one option can reuse an already authenticated session successfully, subsequent options may not need to run. If an option requires interaction, Keycloak can return a challenge and resume upon user response.

Do not treat an ALTERNATIVE list as a program that "tries a wrong password, then automatically switches to a weaker method." An actual authentication failure may terminate or keep the user in the active step; switching methods depends on the authenticators and UI support.

When policy permits multiple methods, explicitly test:

| Case | What Must Be Observed |
|---|---|
| User has one credential | Can use the permitted and configured method |
| User has multiple credentials | Priority order and switch-method path match design |
| Method not configured | Does not create an empty success path |
| Invalid proof entered | Does not silently downgrade to an out-of-policy method |
| Challenge cancelled | Consistent outcome; cancellation is not treated as success |

## 5. Do Not Mix REQUIRED and ALTERNATIVE at the Same Level

A misleading configuration:

```text
Login group
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     ALTERNATIVE
```

Many people read this tree as "password mandatory, OTP used if available." However, the same-level rule causes ALTERNATIVE to be ignored when REQUIRED is present. This is not how conditional MFA is expressed.

Do not fix this by changing both lines to ALTERNATIVE if the intent is password plus OTP. Doing so changes the intent into mutually substitutable options.

A clearer expression separates responsibilities:

```text
Login group
├─ Primary authentication                        REQUIRED
│  └─ Username Password Form                    REQUIRED
└─ Policy-based additional factor                CONDITIONAL
   ├─ Policy condition                           REQUIRED
   └─ OTP Form                                  REQUIRED
```

The condition must be an appropriate condition execution placed in a conditional subflow. The name "Policy condition" here is a descriptive label, not the literal name of an authenticator selectable in every Keycloak release.

This is also why indentation must be preserved when discussing configurations. A screenshot or record listing only names and requirements without parent levels can completely hide structural errors.

## 6. CONDITIONAL: Gate Enabling or Disabling a Subflow

Keycloak evaluates the condition executions of a conditional subflow. When all conditions are true, the subflow behaves as REQUIRED; if any condition is false, it behaves as DISABLED. A succeeding condition does not itself produce authentication proof; a flow containing only condition checks is not enough to log in. See [flow processing model in Keycloak documentation](https://www.keycloak.org/docs/latest/server_development/index.html).

Truth table for two conditions:

| Condition A | Condition B | Effective Subflow State |
|---|---|---|
| True | True | REQUIRED |
| True | False | DISABLED |
| False | True | DISABLED |
| False | False | DISABLED |

Two sibling conditions in a conditional subflow express simultaneous satisfaction, not "A or B." If the business requirement is OR, a supported structure or condition expressing OR is needed; do not combine two conditions and guess the outcome.

### Example Requiring OTP for a Defined Group

```text
Primary authentication                         REQUIRED
└─ Username Password Form                      REQUIRED

Role-based OTP                                 CONDITIONAL
├─ Condition - User Role                       REQUIRED
│  role setting: require-mfa
└─ OTP Form                                    REQUIRED
```

`Condition - User Role` checks the configured role. In this example, the intent is that users with role `require-mfa` must pass through OTP; users without the role skip that subflow.

The role condition requires the user to be identified, so the order in the example is intentional. Role assignment policy is also part of the control: if an account should have the role but was not assigned it, the conditional subflow may be disabled accurately per configuration yet wrongly relative to business requirements.

### "False Condition" Does Not Mean "Deny Login"

In the conditional subflow above, a non-matching role causes the OTP step to be skipped. It does not automatically reject the user. If the intent is to allow only one group to log in, explicit deny behavior must be designed; do not use an MFA-enabling condition as if it were an application access gate.

In particular, do not replace API authorization checks with conditions in the login flow. An authenticated user must still be checked for permissions on the resources they request.

## 7. `Condition - User Configured` Can Make MFA Apply Only to Enrolled Users

An easily misunderstood pattern:

```text
OTP Group                                      CONDITIONAL
├─ Condition - User Configured                 REQUIRED
└─ OTP Form                                    REQUIRED
```

In this simple pattern, the condition checks whether the user is configured for the related authenticators. If the user does not yet have OTP, the condition can be false and the whole subflow is skipped. Hence this pattern fits the intent "use OTP when configured," and does not automatically express "everyone must enroll and use OTP." This behavior is explained in [Keycloak conditional 2FA example](https://www.keycloak.org/docs/latest/server_development/index.html).

Distinguish three policies:

| Policy | Deciding Question |
|---|---|
| Voluntary MFA | Has the user enrolled the method? |
| Group-mandatory MFA | Does the user fall within the scope requiring MFA? |
| Globally mandatory MFA | Do all successful paths guarantee the required factor? |

Do not use un-enrolled status as an excuse to bypass a mandatory requirement. Enrollment paths and recovery paths must be designed alongside authentication policy.

When a subflow contains multiple methods, `Condition - User Configured` can evaluate multiple authenticators depending on the requirement structure. Do not carry conclusions from a single-OTP pattern to a complex tree without checking the specific configuration.

## 8. Changing Parent from CONDITIONAL to REQUIRED Does Not Keep Condition Evaluation

A common quick fix is changing a subflow's requirement to REQUIRED while leaving conditions inside. That changes the container's role; it should not be interpreted as "still checks conditions but enforces them more strongly."

Condition executions are used inside conditional subflows; if a flow does not carry the CONDITIONAL requirement, conditions are not evaluated as that conditional gate. Keycloak requirement documentation notes this limitation. See [conditional subflow rules](https://www.keycloak.org/docs/latest/server_admin/).

Example to distinguish:

```text
Before:
  Role-based OTP                               CONDITIONAL
    Condition - User Role                      REQUIRED
    OTP Form                                   REQUIRED

After changing container:
  Role-based OTP                               REQUIRED
    Condition - User Role                      REQUIRED
    OTP Form                                   REQUIRED
```

Do not conclude the latter still applies OTP only to the right role based on the subflow name. Names are merely labels. To enforce unconditional OTP, design a clear unconditional execution group; to depend on a role, keep the conditional model and verify the role input.

Similarly, a conditional subflow without valid conditions is not a way to create a default always-running branch. Use a requirement that matches intent.

## 9. DISABLED: Removes a Step, Does Not Delete Credentials or Revoke Sessions

DISABLED excludes the element from execution in that flow. It does not mean:

- Deleting the user's registered OTP or security key.
- Disabling that credential in all other flows.
- Terminating existing SSO sessions.
- Revoking issued tokens.

If a parent subflow is disabled, child requirements do not make them run independently outside the branch. An OTP REQUIRED inside a DISABLED container is no longer a mandatory step of that execution run.

Exercise particular caution when using DISABLED during MFA incident handling. If policy requires an additional factor, disabling it may open a weaker login path. Recovery procedures should clearly specify target subjects, duration, auditing, and rollback conditions in the system's operational procedures.

In this lesson, test variants on a test realm and maintain an appropriate independent administrative path. Do not switch the test flow binding for the whole system without knowing which successful paths it permits.

## 10. Combined Example: Primary Identification via One of Multiple Ways, Then Check MFA

Suppose policy intent is:

1. Identify the user via a valid SSO session or via password.
2. After identification, users with role `require-mfa` must satisfy OTP in this flow.
3. Users without that role may skip the OTP step.

A conceptual tree:

```text
Main flow
├─ Primary authentication                        REQUIRED
│  ├─ Cookie                                    ALTERNATIVE
│  └─ Interactive login                         ALTERNATIVE
│     └─ Username Password Form                 REQUIRED
└─ Role-based OTP                                CONDITIONAL
   ├─ Condition - User Role                     REQUIRED
   │  role = require-mfa
   └─ OTP Form                                  REQUIRED
```

The structural point is that Cookie and the password branch sit together inside a REQUIRED container, while the MFA check sits afterward at the outer level. Cookie succeeding only completes "Primary authentication"; it does not automatically skip the outer OTP subflow.

This is an illustrative model, not a default Keycloak configuration and not a complete step-up solution. It does not yet express MFA proof age, ACR/LoA, or per-application re-authentication requirements. Those requirements need additional policy, not inference from the word REQUIRED.

### Predict Outcomes Before Running

| SSO Session | Role `require-mfa` | Expected Path |
|---|---|---|
| Valid | Yes | Cookie satisfies primary auth, then evaluates and requires OTP |
| Valid | No | Cookie satisfies primary auth, skips OTP subflow |
| None | Yes | Password, then OTP or policy-permitted enrollment path |
| None | No | Password, skips OTP subflow |

If an account has the role yet is not prompted for OTP when using Cookie, check the actual tree, the selected flow, and effective conditions. Do not rush to set OTP to REQUIRED again if it already holds that requirement in the wrong branch.

## 11. Counter-Pattern: OTP REQUIRED Can Still Be Skipped by an Outer Branch

Consider another tree:

```text
Main flow
├─ Cookie                                       ALTERNATIVE
└─ Password and OTP                             ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

In this tree, a valid Cookie can satisfy the outer choice group. The password and OTP branch does not need to execute merely because OTP inside is REQUIRED.

Both trees contain the line "OTP Form REQUIRED," yet they represent different policies. This illustrates why checking configuration by searching for a keyword is insufficient to evaluate authentication assurance.

A useful review technique is listing all successful paths:

```text
Path 1: Cookie
Path 2: Username/Password + OTP
```

Then ask whether Path 1 satisfies the application's assurance intent. If the goal is only to reuse an SSO session that already meets policy, evaluate session state and freshness. If the goal is always to require a fresh factor, the structure above does not express that requirement.

## 12. Procedure for Designing and Testing Requirements

### Step 1: Write Policy in Full Sentences

Example: "Users in the admin group must satisfy one of the permitted MFA methods before completing login within the scope of this flow." That sentence is clearer than "enable OTP."

### Step 2: Draw the Tree and Specify Parent Levels

Record the requirement of both containers and child executions. Name them after their purpose, but always evaluate real requirements rather than inferring from names.

### Step 3: List All Successful Paths

For each ALTERNATIVE branch, note which proofs suffice for completion. For each conditional subflow, note scenarios where it becomes DISABLED.

### Step 4: Verify Conditions Have Sufficient Data

If a condition needs a user or role, ensure the user is already identified at that point. If using client scope or prior method state, document inputs and corresponding assumptions.

### Step 5: Confirm the Actually Selected Flow

A saved flow is not necessarily the one used for the current request. Check realm binding, client override, or flow selection policies if present. Browser flow also does not automatically cover every grant or other authentication path in the system.

### Step 6: Run Positive and Negative Matrices

| Test Case | Purpose |
|---|---|
| No SSO cookie | Observe full interactive path |
| Valid SSO cookie | Find branches skipped due to session reuse |
| With and without condition role | Confirm toggle boundaries of conditional subflow |
| With and without credential | Test enrollment, not just challenge |
| Enter wrong mandatory credential | Does not complete via out-of-policy path |
| Multiple alternative methods | Verify actual choice and ordering |
| Disable an execution or subflow | Observe actual impact scope |
| Client with different override | Avoid mistakenly evaluating an uncalled flow |

Record results by execution path, satisfied factors, and final state. Having "seen the OTP screen once" does not prove all successful paths comply with MFA.

## 13. Inferences to Avoid

| Inference | Problem |
|---|---|
| REQUIRED means everyone must do that step | A parent branch might be skipped |
| ALTERNATIVE is an optional extra step next to REQUIRED | Sibling alternatives may not run |
| False CONDITIONAL means login is denied | Usually disables that subflow |
| True Condition means user is authenticated | Conditions do not create authentication proof themselves |
| OTP REQUIRED definitely forces OTP enrollment | Must inspect enclosing conditions and required actions |
| DISABLED deletes user's method | Only affects the element in the configured flow |
| Two conditions mean pick one of two | Inside a conditional subflow, conditions must be true simultaneously |
| Renaming a subflow changes policy | Names do not change requirements or structure |

## 14. Self-Check Exercise

An administrator wants "password mandatory, OTP if registered" and creates:

```text
Login
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     ALTERNATIVE
```

Then they see OTP does not appear and change it to:

```text
Login
├─ Cookie                                       ALTERNATIVE
└─ Enter credentials                            ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

Explain where the two configurations differ and whether the second configuration enforces OTP for someone who already has an SSO cookie.

A correct answer is that the first configuration mixes REQUIRED and ALTERNATIVE at the same level, so OTP is not executed per that rule. The second configuration groups password and OTP into one option, but Cookie is another option outside. If Cookie succeeds, the branch containing OTP can be skipped.

To achieve the intent "OTP if registered," the credential configuration condition must be expressed in a conditional subflow at the proper position, while explicitly deciding whether that condition applies after SSO reuse or only in the interactive branch. If changing the requirement to "MFA mandatory," both enrollment design and all successful paths that could bypass MFA must be changed, not just a single requirement dropdown.