# User-Based or Context-Based Authentication Conditions

A system may need different authentication requirements for administrators, regular staff, sensitive applications, or access attempts showing anomalous signals. Keycloak supports conditions inside authentication flows to select subsequent steps. However, policy quality depends on input data, condition placement, and behavior when information is insufficient.

The problem to solve is not just "does the condition return true," but also "who has authority to make that data true" and "which login paths might bypass the condition." This lesson guides designing and verifying those decisions at the identity management platform layer, applicable to applications in any language or framework.

## 1. Describe a Condition Using All Five Components

A testable policy should clearly state:

```text
Subject → Input data → Authoritative source
        → Evaluation time → Action on match or mismatch
```

Example:

```text
Subject:
  Users accessing the learning platform admin portal

Data:
  Role security-sensitive and valid authentication level

Source:
  Role managed by authorized administrators;
  authentication level established by Keycloak per verified flow

Timing:
  After user identification, before completing
  the protected authentication request

Action:
  Require additional method if assurance is insufficient;
  do not allow completion if mandatory requirement is unmet
```

Compare this with "users with the role get OTP": the short sentence fails to specify which realm the role belongs to, who assigns it, how un-enrolled users are handled, and whether an old SSO session can skip that step.

## 2. Separate User Data from Request Context

| Input Group | Example | What to Verify |
|---|---|---|
| Identity profile | Role, policy attribute, group data | Who has write permission, updated from which source? |
| Credential state | OTP enrolled, has security key | Checking availability or proof of actual use? |
| Authentication outcome | Credential used, prior subflow succeeded | Which authentication attempt and scope does the outcome belong to? |
| Client context | Client, client scope, requested authentication level | What is fixed in config vs. chosen by caller? |
| Connection context | Network address, proxy-supplied headers | Are transport path and data-producing source protected? |
| Existing session | SSO, assurance level, and authentication freshness | Does it still satisfy this access attempt's policy? |

There is no universal trust score based solely on field names. An attribute stored in the Keycloak database can still be user-editable. A header named "trusted" can still be sent by the client if the proxy fails to sanitize it.

In multi-tenant systems, input identifiers require scope. Roles with the same name in two realms do not automatically represent the same policy; matching emails are likewise no basis for mixing authentication states of two identities.

## 3. Conditions Provided by Keycloak

Conditions described in admin documentation include:

| Condition | Information Evaluated |
|---|---|
| `Condition - User Role` | User's role |
| `Condition - User Attribute` | User attribute; optional group attribute check |
| `Condition - User Configured` | Whether related authenticators are configured for the user |
| `Condition - client scope` | Effective client scope of the request |
| `Condition - sub-flow executed` | Outcome of a previous subflow |
| `Condition - credential` | Credential type used or not used |
| `Conditional - Level Of Authentication` | Authentication level and reusability per step-up policy |

Lists and options must be checked against the deployed Keycloak version. See [Conditions in conditional flows](https://www.keycloak.org/docs/latest/server_admin/).

Conditions do not replace authenticators that perform authentication. Inside a conditional subflow, conditions jointly decide whether to enable the execution portion. Thus, checking "has role" does not prove the user satisfied password, OTP, or passkey.

## 4. "No Match" May Skip a Step, Not Deny Access

A conditional subflow behaves as REQUIRED when all conditions are true; if any condition is false, the whole subflow is skipped as DISABLED. Remember this semantics when building policies. See [Keycloak condition processing rules](https://www.keycloak.org/docs/latest/server_admin/).

Example:

```text
MFA for sensitive accounts                      CONDITIONAL
├─ Condition - User Role                       REQUIRED
│  role = security-sensitive
└─ Additional authentication step              REQUIRED
```

If an account lacks the role, this structure skips the additional authentication step. It does not automatically deny that account from logging in.

Therefore, these two intents must be designed differently:

- Users with role A need MFA; others use the baseline policy.
- Only users with role A may proceed with login in this scope.

If denial is needed, implement explicit deny behavior and test it. Do not rely on an MFA-controlling condition to replace authorization checks at the application or API.

## 5. Role-Based Conditions: Secure the Role Assignment Source

Roles are suitable for expressing policy classification when role management permissions are controlled. For example, operations creates a `security-sensitive` role for users who can bulk-export data or configure tenants.

Before using a role to trigger an authentication requirement, verify:

1. Is the role a realm role or client role; is the right scope referenced?
2. Is the role assigned directly, via groups, or from another identity source?
3. Who has permission to add, remove, or alter the role assignment path?
4. When adjusting roles, how are old sessions and in-flight requests handled?
5. Does the condition run after the step that accurately identifies the user?

An account missing a role due to a sync error can skip MFA even while the flow behaves accurately for the available data. Thus, test classification data accuracy as well as the flow tree.

### Do Not Use Lack of Enrollment as an Exemption

If policy requires MFA for all accounts with role `security-sensitive`, adding an "OTP configured" condition to the same conditional subflow can break intent:

```text
sensitive role = true
OTP enrolled = false
→ not all conditions are true
→ subflow is skipped
```

The path without credentials should direct users to enrollment or a policy-defined denial. It should not become a basic-factor-only login path when MFA is mandatory.

## 6. Attribute-Based Conditions: Who Can Write the Deciding Data?

Suppose an organization uses an attribute `auth_policy`:

```text
standard
strong
restricted
```

This is a data design example, not a special built-in attribute Keycloak automatically understands.

If users can edit `auth_policy` via a profile page, they can influence authentication decisions. Storing that field in Keycloak is not enough; check edit permissions, registration, required actions, directory sync, and IdP mappers.

A data contract should look like:

| Contract Property | Policy Example |
|---|---|
| Data owner | Identity management team |
| Authorized writers | Authorized administrators or verified sync source |
| Valid values | Explicit list of values |
| Missing or invalid | Apply specified fallback outcome |
| Audit | Record who changed it, when, and why |
| Scope | Relevant realm and target user population |

Distinguish "not strong" from "confirmed standard." A missing value might result from a sync failure, not an approved exemption.

If enabling group attribute evaluation, test users belonging to multiple groups with potentially conflicting values. Do not assume one group always wins in a desired order; verify against actual condition behavior and configuration.

## 7. Client Scope Conditions: Requesting Extra Assurance vs. Opting Out of Protection

Keycloak distinguishes default scopes from optional scopes. With `Condition - client scope`, an optional scope must be requested by the client for the corresponding condition to match; default scopes apply per configuration. See [client scope condition description](https://www.keycloak.org/docs/latest/server_admin/).

Suppose an application allows requesting:

```text
scope=openid sensitive-operation
```

A condition can use scope `sensitive-operation` to select a stronger authentication path. But if the same client can also log in omitting this scope, answer: is a weaker authentication result allowed to invoke sensitive operations?

A flawed design is:

```text
With scope → require MFA
Without scope → no MFA required
Sensitive API → accepts any token from the client
```

In that design, a caller can omit the scope and obtain a token the API still accepts. The condition worked properly, yet the end-to-end policy is missing an enforcement check.

A complete design connects both responsibilities:

```text
Keycloak:
  enforces and records the authentication level meeting policy

Application or API:
  only permits sensitive operations when appropriate proof and permissions
  are genuinely present in the verified context
```

A requested scope can signal a need for higher assurance, not certify itself that assurance was achieved. For requirements mandatory across an entire client, consider fixed client configurations or policies rather than relying solely on an optional parameter callers can drop.

## 8. Connection Context: Only Trust Data Along Protected Paths

A policy might want to heighten requirements when accessing from outside the corporate network. However, IP, headers, user-agent, or device names do not share the same trust level.

```mermaid
flowchart LR
    C[Browser or client] --> P[Reverse proxy controlling inbound input]
    P --> K[Keycloak]
    C -. direct path must be controlled .-> K
    P --> H[Set or overwrite context headers]
    H --> K
```

To use infrastructure-supplied headers, ensure clients cannot retain self-asserted values for the same header. The proxy must sanitize incoming data, and direct paths to Keycloak must not undermine the policy's trust assumptions. Refer to [Keycloak reverse proxy configuration](https://www.keycloak.org/server/reverseproxy).

A risky design example is waiving OTP if the request includes:

```http
X-Company-Trusted: true
```

If clients can send that value themselves and it passes unchanged to Keycloak, the condition evaluates a client claim rather than an infrastructure verification result.

### Distinguish Conditional Subflows from Conditional OTP Authenticator

An authenticator can provide its own rules to require or skip OTP based on supported data. It is not the same object as a conditional subflow containing condition executions. When configuring, verify exact component type, rule order, and fallback behavior.

The Keycloak 26.8.1 upgrading guide notes that **Skip OTP for Header** rules check reverse proxy mode and trusted proxy sources; **Force OTP for Header** has a different direction of handling. This is a concrete example showing why you must read behavior for the exact version rather than relying on old-version settings. See [Conditional OTP header changes](https://www.keycloak.org/docs/26.8.1/upgrading/).

Do not assume every header type is sanitized simply because `proxy-headers` is enabled. Determine which component creates which header, how it overwrites them, and what value Keycloak actually receives.

### IP Is Only a Signal

NAT, VPNs, or network changes can make observed addresses differ from physical location or device. "From internal network" does not prove the user used a more phishing-resistant factor. If using network signals to relax requirements, establish strict criteria and verification; if insufficiently trustworthy, using them to require extra verification is usually easier to defend than waiving mandatory steps.

Do not assume Keycloak includes built-in risk scoring, device fingerprinting, or geolocation checks. Before designing a condition, inventory exact supported features and the systems providing the corresponding data.

## 9. Distinguish "Enrolled," "Used," and "Still Fresh"

These three questions can yield three different answers:

| Question | Example |
|---|---|
| Does the user have the credential? | Enrolled a security key |
| Which credential did this authentication use? | Logged in with password instead of that key |
| Does the proof still satisfy freshness? | Used MFA, but too long ago for the current operation |

`Condition - User Configured` checks configured availability; `Condition - credential` checks credentials used during authentication. `Condition - sub-flow executed` evaluates prior subflow outcomes. Do not substitute these three types of facts for one another.

If relying on prior subflow outcomes, renaming or restructuring flows can break links the policy depends on. Dependent conditions must be updated and tested alongside tree changes.

In brokered systems, a user picking "enterprise login" is insufficient to conclude they used MFA at the IdP. You need assurance contracts, message verification, and proper result mapping. Provider name is routing metadata, not proof of authentication method.

## 10. SSO and Step-Up: Conditions Must Sit on the Right Execution Path

Someone with a valid SSO session may take a different path than someone opening a fresh browser. If a condition lies inside a forms branch bypassed by a succeeding Cookie, that condition may not be evaluated on this visit.

The mental model should be:

```mermaid
flowchart TD
    A[Authentication request] --> B[Identify user via SSO or interactive means]
    B --> C[Read trusted data and context]
    C --> D{Sufficient data and assurance?}
    D -->|Need extra proof| E[Execute additional authentication step]
    D -->|Cannot satisfy policy| F[Deny per defined rule]
    D -->|Satisfied| G[Complete and record outcome]
    E --> G
    G --> H[Application verifies and checks authorization]
```

This diagram describes intent, not a flow tree to import verbatim. It must be translated into structures supported by Keycloak, including session reuse and appropriate authentication level conditions.

OIDC defines `acr` for authentication context class, `amr` for methods used, and `auth_time` for authentication timestamp. Do not assume these values are automatically present or carry identical meaning across all deployments; both sides must agree on the contract and validate tokens. See [context claims in OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

An LoA label does not create assurance by itself. The flow, mapping configuration, and application verification must together express that level's meaning. A newly issued token also does not prove the user just re-verified a factor; distinguish issuance time from authentication time and context.

## 11. Combining Multiple Conditions and Handling Unknown Data

Inside a conditional subflow, multiple conditions must all match to activate execution. Thus, the requirement:

```text
Has sensitive role AND requesting special operation
```

differs from:

```text
Has sensitive role OR requesting special operation
```

Writing a decision table before configuring helps catch confusion:

| Sensitive Role | Special Operation | AND Policy | OR Policy |
|---|---|---|---|
| No | No | Do not enable extra step | Do not enable extra step |
| Yes | No | Do not enable | Enable |
| No | Yes | Do not enable | Enable |
| Yes | Yes | Enable | Enable |

If requirements are independent, two subflows executing the same factor can prompt the user twice. Merging them improperly can skip a case needing protection. Design the exact combination using supported components, then test both security semantics and user experience.

### Missing Data Differs from Safe-Result Data

A policy evaluator may conceptually need to distinguish three states:

```text
match
no match
unknown or data error
```

This is a design model, not a claim that every Keycloak condition presents a three-state UI. If a component only returns true/false, know which state missing or erroneous data maps to and whether that accidentally turns off a mandatory step.

For instance, an unresponsive context service should not automatically mean "device is managed." Policy may demand extra verification or denial; whichever choice is made must be decided upfront per usage scope.

## 12. Sample Policy for the Learning Platform

Suppose the platform has a learner portal and an admin portal. The design team selects illustrative rules:

| Input | Managing Source | Policy Behavior |
|---|---|---|
| User has data-admin role | Authorized identity admin | Require strong authentication level before admin operations |
| Access bulk data export feature | App/API config and related auth requests | Ensure strong condition cannot be bypassed by omitting optional scope |
| User has strong method enrolled | Credential store | Allow using method if appropriate; do not treat enrollment as use |
| Policy attribute missing | Sync source or profile | Do not infer auth exemption; apply fallback outcome |
| Context header of unverified source | Infrastructure path | Do not use to lower requirements |
| SSO session lacks level or is too old | Verified auth state | Perform step-up per policy |

The rules are product and architecture decisions, not built-in defaults. Implementation teams must document whether each rule is enforced by flow, client policy, application config, or API checks.

A decision record may contain:

```text
Policy ID: data-export-auth-v1
Subject: tenant bulk data export operation
Trusted inputs: issuer, client, user classification, auth level
Do not use as exemptions: user-editable attributes, client-sent headers
Missing data: require extra verification or deny per defined cases
Result to verify: application only accepts contexts meeting policy
```

Preserve tenant identity in data authorization decisions. Achieving a strong authentication level proves more about the authentication event, not permission to read another tenant's data.

## 13. Rollout and Observing Decisions

Before applying, copy or create a test flow per the system's configuration management process. Confirm exact bindings, client overrides, and IdP login paths; a correct condition in an unselected flow will not affect real requests.

Each change should have:

- Policy stated in business language and a decision table.
- Flow tree showing parents, requirements, and condition configurations.
- Data source contract and write permissions per field.
- List of in-scope clients, realms, providers, and session types.
- Positive, negative, and missing-data test results.
- How to roll back to prior config if essential login paths are disrupted.

Logs should indicate which policy applied, which conditions matched, which steps were required, and the final outcome. Store only enough data for investigation; do not log OTPs, cookies, tokens, or entire user profiles in decision logs.

When a condition relies on synced data, record appropriate data freshness or version. This helps distinguish "flow used wrong logic" from "flow ran right logic on stale data."

## 14. Test Matrix Covering Condition Bypass Vectors

| Test Case | What Must Be Proven |
|---|---|
| User with and without role | Both branches match decision table |
| Roles assigned via different admin paths | Effective data matches scope and subject |
| Valid, invalid, missing, multi-valued attributes | Creates no unintended exemptions |
| User attempts editing policy attribute | Write permissions prevent self-lowering requirements |
| Optional scope present and absent | Sensitive operation protection cannot be skipped by dropping scope |
| Valid header via proxy | Decision relies on controlled infrastructure source |
| Client injects header or takes alternate route | No auth waiver from self-asserted values |
| Has credential but did not use it this time | Does not confuse enrollment with authentication proof |
| Valid SSO session with insufficient level | Step-up still happens in right scope |
| Session has sufficient level but exceeds allowed age | Not reused beyond policy |
| Direct login and brokered login | Same assurance requirements met per design |
| Failing data or context system | Fallback outcome does not silently disable protection |

For critical cases, test through to the protected application or API. Seeing a challenge only confirms part of the flow; verify the issued result, context accepted by the app, and subsequent resource permissions.

## 15. Scenario Exercise

An admin portal waives OTP when attribute `managed_device=true` or when header `X-Company-Trusted: true` is present. Users can edit attributes via their profile. The reverse proxy forwards headers sent by browsers untouched. Furthermore, the conditional branch sits only inside Forms, so a valid SSO session can bypass that branch.

Identify three independent issues.

A sound answer is:

1. A user-editable exemption attribute is not proof of a managed device. An authoritative source must be defined and write permissions protected.
2. A header forwarded untouched from callers does not prove an infrastructure check passed. Source control, overwriting, and access paths must be secured.
3. Conditions only take effect on paths that actually traverse them. Policy must be placed in a structure compatible with SSO reuse and tested with cookies present.

After fixing, still test requests with and without context data, test spoofed data, and check permissions at the admin portal. A syntactically valid condition only becomes an effective control when data sources and all execution paths jointly satisfy policy intent.