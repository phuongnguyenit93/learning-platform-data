# Attribute Release Policy

## 1. What Is an Attribute Release Policy?

An **attribute release policy** is the set of rules determining which identity attributes an IAM system may provide to a recipient, in what form, and for which purpose and context.

Attributes can include subject identifier, display name, email, language, organizational unit, roles, or a derived result such as "belongs to active employees group." They can appear in identity federation messages, tokens, userinfo responses, or profile APIs.

Just because a system has enough data to authenticate and manage identities does not mean every integrated application needs to receive all of that data. An attribute release policy sets a boundary between **what the system knows** and **what a specific party is permitted to receive**.

For example, a learning portal may need a stable application-scoped identifier, display name, and language. It does not inherently need date of birth, phone number, home address, or all internal groups just to let a user sign in.

This policy applies the principle of least privilege to identity data sharing: the right recipient, the right attribute set, the right purpose, and satisfied conditions at the time of release.

## 2. Distinguishing Attribute Release from Other Decisions

| Decision | Core Question | Relationship to Attribute Release |
|---|---|---|
| Authentication | Which authentication requirements has the subject met? | Provides trusted context for release decisions |
| Attribute release | Which identity data is the recipient allowed to know? | The primary scope of this lesson |
| Authorization | What action may the subject perform on a resource? | May use released attributes, yet still must evaluate permissions |
| Consent | What has the user chosen or agreed to within permitted scope? | May be a condition; does not replace all other rules |
| Provisioning | Which accounts and attributes are created, updated, or disabled in target systems? | A separate data channel requiring independent governance |

If an application receives `department=engineering`, that does not automatically grant it permission to read all engineering documents. The application or resource server must still apply the corresponding authorization policy.

Conversely, merely allowing an application to read an attribute is already a data-sharing decision. "Not used for granting permissions yet" is not a reason to send unbounded data.

Permitting SSO also does not mean permitting full profile sync, and having provisioned a few attributes does not mean tokens must carry all of those attributes again.

## 3. Model of Parties and Release Channels

In a simple model:

```text
Authoritative attribute source
    -> identity service / policy decision point
    -> filter and transform by recipient, purpose, context
    -> protected message, token, or response
    -> receiving application / service
```

An authoritative source may be an identity store, HR system, or data verified through a workflow. Not every attribute sitting in the same profile carries the same trust level or business owner.

Common release channels include:

- Identity federation messages sent to an application.
- ID tokens or profile info sent to a client in the appropriate flow.
- Access tokens carrying claims required by the target resource server.
- Userinfo endpoint responses.
- Profile APIs or directory queries.
- Provisioning and attribute sync to target systems.

Related channels must be governed consistently. Filtering email out of a token while letting the same client fetch email through a more broadly authorized profile endpoint can still defeat the policy's goal.

This does not mean every channel uses the exact same claim set. Each message type, token, and API has a distinct recipient, contract, and purpose; decisions must fit each specific channel.

## 4. Inputs to a Release Decision

A sound decision needs enough information to distinguish cases that look similar on the surface.

| Input Group | Examples | What Must Be Controlled |
|---|---|---|
| Recipient | Registered client, relying party, service provider, or target resource | Do not take a self-asserted request identifier as sole proof |
| Subject | User, workload, tenant, or relevant organization | Avoid mixing up accounts or crossing tenant boundaries |
| Attribute | Name, data type, sensitivity, source, and freshness | Release only values with appropriate meaning and provenance |
| Purpose | Learning portal login, profile display, receiving notifications | Purpose must tie to an approved contract |
| Context | Flow, environment, authentication level, account status | Trust only signals verified to the required degree |
| Authority and choice | Organizational policy, approvals, user choices if applicable | A single condition does not override all other limits |
| Data channel | Token type, API, or message | Right recipient, audience, and data contract |

For instance, a client must not be able to send `purpose=payroll` itself and receive extra HR data. That purpose must be bound to the client, feature, and governed access permissions.

Similarly, a stronger authentication level may be a necessary condition to release sensitive data, but it does not by itself give the recipient a valid need for that data.

## 5. Designing from the Recipient's Minimal Need

### 5.1. Establishing an Attribute Contract

For each application or recipient group, define clearly:

- Which feature needs the data and why.
- Which minimal attributes are required for that feature.
- Which attributes serve only optional features.
- Data type, source, freshness, and semantics of each attribute.
- How missing or disallowed attributes are handled.
- Who approves changes, who owns the data, and who operates the integration.

An illustrative table for a learning portal:

| Attribute | Need | Illustrative Decision |
|---|---|---|
| Application-scoped subject identifier | Correctly link account | Required per identity contract |
| Display name | Personalize UI | Optional; local display name may be used |
| Language | Select UI language | Optional; sensible default when missing |
| Email | Send notifications per approved feature | Release only if need and conditions are satisfied |
| All internal groups | Not needed for basic sign-in | Do not release |
| Date of birth, home address | Serves no defined feature | Do not release |

Do not mark all attributes as required just to reduce the number of edge cases the application must handle. Application design must tolerate the absence of data that is not genuinely needed.

### 5.2. Preferring Derived Results When Sufficient

If a feature only needs to know "eligible to use the service," consider releasing a derived result instead of the entire source data, provided the transformation and result semantics are clearly governed.

For instance, an application that only needs to know whether a user may access internal courses can receive an application-specific entitlement. Sending the entire org tree, job titles, and organizational groups usually exceeds that need.

Derived attributes can still disclose information or influence authorization decisions. They require a trusted source, freshness, owner, contract, and error handling; they do not automatically become harmless merely because they are condensed.

## 6. Default Rules and Evaluation Order

A design typically starts from **do not release attributes not explicitly permitted for the corresponding recipient and channel**.

Evaluation can be modeled as follows:

```text
1. Verify recipient and request context.
2. Retrieve approved attribute contract for recipient and message type.
3. Determine candidate set from contract and valid request.
4. Apply restrictions by subject, tenant, purpose, and context.
5. Check source, freshness, and additional conditions.
6. Produce permitted values, including approved transformations.
7. Check required fields of the output contract.
8. Release filtered set or return appropriate error result.
9. Record decision evidence with minimal required data.
```

The candidate set may include identifying attributes required by the contract, not only optional attributes listed by the client in the request. Request parameters must never expand the recipient's permitted set.

Conflicting rules must have clear semantics: for example, a specific deny rule may be designed to take precedence over a general allow rule. This is a choice that must be declared and verified in the policy system; do not assume every policy engine resolves conflicts identically.

If a required attribute is disallowed or its source is insufficiently trusted, do not silently fall back to other data or widen permissions just so the flow "keeps working." Apply the failure behavior defined in the protocol and integration contract.

For optional attributes, omit the attribute when conditions are not met and let the corresponding feature degrade as designed. Applications must distinguish missing data from business values like `false` or an empty string.

## 7. Example Policy for an Application

The following example uses an invented schema to explain design, not configuration ready for direct use in a specific IAM product:

```yaml
policyId: learning-portal-attribute-release
version: example-v1
recipient:
  registeredClient: learning-portal
  environment: production
  channel: identity-profile-response
purpose: learning-account-and-display
defaults:
  releaseUnlistedAttributes: false
requiredAttributes:
  - subjectForRecipient
optionalAttributes:
  - displayName
  - preferredLanguage
conditionalAttributes:
  email:
    requires:
      - approvedNotificationFeature
      - recipientAllowedToReceiveEmail
      - subjectConditionsSatisfied
prohibitedAttributes:
  - birthDate
  - homeAddress
  - fullDirectoryGroups
audit:
  includePolicyVersion: true
  includeAttributeNames: true
  includeAttributeValues: false
```

Names such as `subjectConditionsSatisfied` represent conditions that must be concretely defined in implementation. Do not use a vague label in place of a verifiable rule.

In a scenario where email does not meet conditions, an illustrative response might only contain:

```json
{
  "subjectForRecipient": "lp-subject-example-7f3a",
  "displayName": "Learner A",
  "preferredLanguage": "vi"
}
```

The application can still link the account using the issued identifier in the right context, display the name, and render the Vietnamese interface. The email notification feature must handle the absence of email per its contract.

If the client additionally requests `fullDirectoryGroups`, the system does not release it merely because the attribute exists in the directory. If an unregistered client copies the same request, it likewise does not inherit `learning-portal`'s policy.

Environment changes or adding new API paths require separate appropriate governance decisions. Do not automatically grant production and development the same permissions to receive sensitive attributes.

## 8. Application in Tokens and Identity Federation

### 8.1. Claims, Scopes, and Recipients

In token-based integrations, scopes and claim requests are inputs to evaluation, not proof that the client is entitled to receive all corresponding attributes.

For example, an application requesting profile info is still subject to release restrictions designated for that application. The actual dataset must follow the protocol, granted permissions, and identity provider policies.

Do not use an "all claims for all clients" configuration just to simplify integration. ID tokens, access tokens, and profile responses have distinct purposes, recipients, and uses. A claim needed by a resource server does not automatically belong in a client-facing token or in every profile response.

With identity federation messages, attribute mappings must also be bound to configured and verified recipients. Do not release based on a destination URL or service provider name supplied by unverified input.

### 8.2. Signatures Do Not Create Confidentiality

Signatures protect integrity and support source verification per the mechanism used; they do not automatically make claim contents secret from any party holding the token.

A signed token can still contain data readable by the recipient or anyone obtaining the token, depending on format and protection mechanisms. Transport encryption also does not prevent a legitimate recipient from reading or storing contents after receipt.

Therefore, minimize data before issuance. Do not put unnecessary sensitive information into tokens and then treat signatures or HTTPS as sufficient reason to bypass sharing boundaries.

### 8.3. Consistency Across Access Channels

Inspect tokens, profile responses, provisioning, directory APIs, and related channels that the same recipient can use. Each channel has its own contract yet must preserve the established sharing boundaries.

If email is restricted on one channel, check whether the recipient can still fetch it via a broader API permission. What needs fixing may be an API permission, mapping, or integration contract, not merely a claim filter.

## 9. Recipient-Scoped Identifiers and Cross-Correlation Risk

A global identifier used across multiple applications makes joining data across parties easier. When compatible with protocol design and linking needs, distinct identifiers can be used per recipient or per governed group of recipients.

Illustrative example:

```text
Same account in identity source
    -> learning portal: subject LP-A1
    -> room booking system: subject MR-B8
```

These values are illustrative only and do not describe an identifier generation algorithm. Implementations must ensure stability, proper scoping, avoid reassignments that confuse accounts, and establish migration procedures when configuration changes.

Using recipient-scoped identifiers can reduce direct linkability, but does not guarantee anonymity. If both sides still receive the same email or sufficiently distinctive combinations of attributes, they can still correlate data.

Hashing email and using the result as a shared identifier also fails to achieve this goal on its own. Input data can be guessable, and a shared value still enables joining data across applications.

Identifiers must be interpreted in the context of their issuer and corresponding scope. Do not use a display name, changeable email, or out-of-context identifier as sole proof to link two accounts.

## 10. Consent, Purpose, and Required Attributes

Some sharing flows may involve user choices. Where applicable, the UI should explain the recipient, purpose, and data categories in clear language while accurately reflecting technical decisions.

User choices must not allow a client to exceed the attribute set the organization permits it to receive. Conversely, a client being on an allowlist does not automatically satisfy conditions related to the subject and purpose.

Do not treat a single successful login as unlimited consent for all future sharing. Manage scope, status, and choice changes via system mechanisms.

For attributes labeled as required, check necessity at the feature level. If only the notification feature needs email, design so that lacking email affects only that feature rather than forcing the entire login flow to receive email.

If a feature genuinely cannot execute without necessary data, the system should clearly indicate the limitation and return an appropriate result. Do not use vague messages to hide that an application is demanding excessive data.

Purpose must also be controlled after sharing. Release policy governs only the moment data leaves; it does not by itself ensure the recipient stores, uses, and onward-shares properly for the intended purpose. Those obligations must be reflected in application governance and recipient-side controls.

## 11. Data Provenance, Freshness, and Permission Lifecycle

### 11.1. Accurate Attributes Must Come from Appropriate Sources

A self-entered user field should not be used as a trusted attribute for granting critical permissions without an appropriate verification workflow. Clearly document which source owns each attribute and which systems are allowed to update it.

Values such as verified email, employment status, or roles must preserve exact semantics. That an address was once verified does not automatically prove every other identity detail or ownership of that address at every point in the future.

When multiple sources conflict, policy must define a precedence order or an explicit failure mode. Do not arbitrarily pick whichever value looks most complete just to finish a response.

### 11.2. Caches and Tokens Introduce Change Lag

A token or message may reflect a snapshot of attributes at issuance time. After an employee transfers departments or has a role revoked, already-issued artifacts may persist in clients, caches, or resource servers.

Therefore, changing a policy does not mean previously shared data vanishes instantly. Define token lifetimes, caching, update mechanisms, supported status checks or revocation, and recipient-side handling capabilities.

Attributes used for sensitive decisions require appropriate freshness. Minimal issuance still cannot compensate for an authorization claim that is too stale.

### 11.3. Users and Workloads Have Different Contracts

Workloads typically need a service identifier, usage scope, and attributes serving authorization for the workload itself. Do not copy the workload owner's profile, personal email, or all creator groups into service tokens by default.

If a workload acts on behalf of a user, model delegation and the involved principals according to the system's mechanisms. Do not merge workload identity with human identity merely because both appear in the same workflow.

## 12. Auditing Decisions Without Duplicating Sensitive Data

Audit records can store policy identifier, version, recipient, channel type, timestamp, permitted or denied attribute groups, and appropriate reason codes.

Investigations typically need to know **what categories of data were released, under which policy, and to whom**—they do not necessarily need the full value of every attribute saved in general logs.

An illustrative record:

```text
policy=learning-portal-attribute-release
version=example-v1
recipient=learning-portal
channel=identity-profile-response
released=[subjectForRecipient, displayName, preferredLanguage]
withheld=[email]
reason=email_conditions_not_satisfied
decision=partial_release_optional_attribute_omitted
```

This illustrates audit semantics, not a mandatory format. References to subjects or transactions, if needed, must sit within authorized mechanisms with appropriate data restrictions.

Do not log entire tokens, authorization headers, passwords, secrets, or response bodies just to prove the filter ran. Permissions to view audits, edit policies, and approve changes must also be governed; someone able to modify policies can alter data-sharing boundaries.

## 13. Change Management and Verification Scenarios

A change that adds a claim can affect privacy, token size, application contracts, and authorization decisions. Version control, an accountable owner, business justification, rollout scope, and appropriate rollback plans are required.

Verify both permitted cases and boundaries that must be denied:

| Scenario | Outcome to Verify |
|---|---|
| Valid client needs only identifier and language | Only contract attributes whose conditions are met |
| Client requests extra data not on allowlist | Release permissions do not expand per request |
| Unregistered or unverified client | Does not fall back to another client's policy |
| Optional attribute not permitted to share | Properly omitted; application handles per contract |
| Missing required attribute or untrusted source | Does not issue a falsely complete result |
| Subject and recipient belong to tenants disallowed from connecting | Tenant boundaries preserved |
| Both an allow condition and a deny condition match | Result follows declared policy combination semantics |
| Profile API or provisioning has another data retrieval path | Does not inadvertently bypass sharing limits via side channel |
| Email or display name changes | Does not mis-link accounts based solely on mutable attributes |
| Two applications use recipient-scoped identifiers | Stability and scoping maintain contract |
| Subject role or status just changed | Freshness, caching, and token lifecycle handled per design |
| New policy misconfigured or fails to load | Does not fall back to releasing all attributes |
| Audit and telemetry enabled | No credentials or unnecessary sensitive data copies appear |
| Workload requests token | Does not automatically include owner's personal profile |

Synthetic data can be used for verification instead of real profiles where appropriate. Evaluate outcomes at both issuer and recipient: a minimal response still requires the receiving application to use it properly without inferring permissions or fetching restricted data through another channel.

An attribute release policy turns "the application needs to know who is accessing" into a bounded identity-sharing contract. That contract must specify recipients, data, purposes, conditions, sources, and lifecycles so the IAM system supports authentication and authorization without releasing a broader profile than the established need.
