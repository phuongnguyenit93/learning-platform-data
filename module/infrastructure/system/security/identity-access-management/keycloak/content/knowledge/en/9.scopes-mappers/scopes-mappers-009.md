# Consent and presenting shared information

Consent in Keycloak is the mechanism allowing users to review and approve a client's request for information scopes per system configuration. This mechanism connects the technical configuration of scopes and mappers to a decision users can understand.

A good consent screen must accurately describe the shared data, recipient, and declared purpose. It must not use vague labels to mask a broad set of claims, nor lead users to believe that approving profile data grants additional business permissions.

This lesson belongs to the **Scopes and mappers** chapter, focusing on consent for OIDC integrations in Keycloak, along with designing content, handling scope changes, and verifying behavior. The content applies to a centralized identity platform and many types of applications, independent of programming language or security framework.

## 1. What question does consent answer?

Suppose an online learning application requests:

```text
Display name
Email address and verification status
Preferred language
```

Users need to know which application will receive that data and what it is used for. Consent provides an interaction point to proceed or decline per the deployed flow.

Separate three decisions:

| Decision | Example | Who or what manages it? |
|---|---|---|
| Is the identity authenticated? | User just logged in successfully | Authentication flow and IdP |
| Did the user approve the sharing scope? | Agreed to share email with client | Configured consent mechanism |
| What may the subject do? | Which courses may be edited | Roles, policies, and enforcement points |

A user clicking approve to share an email does not become an administrator. Conversely, holding an edit role does not prove they consented to every data use by an external client.

## 2. Keycloak configurations involved

### 2.1. Requiring consent at the client level

An OIDC client has a consent-required setting depending on version capabilities. When enabled, Keycloak can prompt users to approve relevant scopes during login/authorization, factoring in stored consents and protocol parameters.

Setting names and locations may vary by UI version. Check the exact client and realm rather than relying on defaults seen elsewhere.

Enabling consent does not automatically shrink the set of shared data. Data is still determined by client scopes, mappers, and issuance policies.

### 2.2. Displaying client scopes on the consent screen

A client scope can have options such as **Display on consent screen** and **Consent screen text**. These translate technical names into human-readable explanations.

For example:

```text
Technical name: learning-contact
Display text: Share your email address and verification status with the application
```

The technical name serves configuration and protocol requests. Display text must accurately explain meaning to users, without necessarily repeating raw scope names verbatim.

### 2.3. Mappers determine actual data

If the `learning-contact` scope has mappers emitting email, email verification, and phone number, while the screen says only `Share email`, consent text no longer reflects the configured scope accurately.

Therefore, review consent text alongside mappers rather than treating it as standalone copywriting done at the end.

## 3. Four easily confused controls

| Configuration | What it decides | What it does not decide automatically |
|---|---|---|
| Default or optional client scope | Whether the scope applies by default or must be requested via corresponding mechanism | That the user definitely sees a specific consent line |
| Display on consent screen | Whether the scope is presented per consent settings | Whether mappers stop emitting claims when the scope is hidden |
| Consent screen text | How the scope is described to users | Source data, claim types, or user permissions |
| Include in token scope per config | Whether the scope name appears in the `scope` claim | Entire consent screen content or every emitted claim |

Hiding a scope from the screen does not automatically stop its data from being emitted. Changing descriptive text does not change how APIs consume data. Manage each layer according to its responsibility.

### 3.1. Default scopes still require honest description

A scope applied by default may supply data the application always needs. That does not make it trivial or exempt from review in data-sharing design.

### 3.2. Optional scopes do not automatically grant new permissions

A client requesting an optional scope does not guarantee the user is allowed to use that scope. Keycloak still checks client linkage and applicable conditions.

Even when a scope applies and the user consents, business roles or permissions must still be granted and enforced independently.

## 4. From login request to consent screen

High-level flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant K as Keycloak
    C->>K: Login request with scope set
    K->>K: Check client and applicable scopes
    K->>U: Authenticate if needed
    K->>K: Check stored consents
    K->>U: Display consent when interaction is needed
    U->>K: Approve or decline
    alt Approved and conditions met
        K-->>C: Protocol result to continue token issuance
    else Declined
        K-->>C: Error response per protocol
    end
```

Actual flow still depends on session, request parameters, client policies, and version. If appropriate prior consent exists, the user may not see the same screen on every login.

Do not use "no screen appeared this time" as proof that consent is disabled or data is not being shared. Inspect stored consent state and scope settings.

## 5. Writing text users can understand

### 5.1. Name the recipient accurately

The application name must let users recognize who is requesting information. A Client ID like `prod-web-03` is not an appropriate label for users to evaluate.

Display names, application info, and support links (if used) must stay under trusted governance. Do not let an unverified client impersonate the name of a critical internal application.

### 5.2. Describe specific data groups

Compare:

| Phrasing | Issue or value |
|---|---|
| `Basic information` | Too broad unless specifying which fields |
| `Profile data` | Uses technical jargon instead of actual contents |
| `Display name and preferred language` | Tells users the specific information group |
| `Email and email verification status` | Distinguishes address from emitted status |
| `Organization code and department` | Must be stated clearly if genuinely shared |

Avoid putting database field names or long JSON paths into primary user-facing text unless users need technical structure details.

### 5.3. State the application's declared purpose

Appropriate phrasing might be:

```text
Share your display name and preferred language so the application can personalize the interface.
```

Or:

```text
Share your email address and verification status so the application can contact you about your account.
```

Statements must match the product's actual purpose. Keycloak can display descriptions, yet it does not monitor everything an application does with data after receiving it.

### 5.4. Avoid promises beyond enforcement capability

Do not write `Information is never stored` if the application actually saves it to a profile. Do not write `Revoking immediately deletes all data` if the system only removes a consent grant in Keycloak.

Statements about usage, retention, or processing must be confirmed by application owners and backed by corresponding procedures.

## 6. Describing different scope categories

### 6.1. Profile and contact

Distinguish display name, email, phone number, and more sensitive data. Do not bundle mappers emitting both name and full HR details under a short, harmless-sounding label.

### 6.2. Organization and membership

If sharing organization codes, departments, or groups, explain them in understandable terms. Group path lists can reveal internal structures an application does not need to know.

Sharing groups also does not prove the application enforces tenant isolation. Consent does not replace resource access control.

### 6.3. Offline access

If the system supports and permits `offline_access`, describe continued access under offline policies accurately, including when interactive login is no longer active.

Do not use a label like `Keep me logged in` if actual behavior permits background tasks broader than users realize. Nor say `permanent access`: lifetimes, revocation, and usage conditions depend on configuration.

### 6.4. Application capabilities and received data

If a scope ties to API capabilities, explain its impact per the real contract. Do not list only `api-access` while omitting data categories or operations the application can perform.

However, do not phrase it as though consent grants users permissions they do not hold. Final permissions must be bounded by roles, policies, audience, and resource conditions.

## 7. Splitting scopes by explainable purpose

One giant scope containing email, groups, employee ID, and detailed contacts is hard to summarize concisely. Splitting scopes by purpose makes configuration and UX clearer.

For example:

```text
learning-profile
  Display name and preferred language

learning-contact
  Email and email verification status

organization-context
  Organizational details required for the defined integration
```

Do not fragment so finely that users must read dozens of nearly identical lines. Each scope needs a clear reason to exist, an owner, and an auditable set of mappers.

Before adding a claim to a shared scope, ask whether the existing description stays accurate and whether all consuming clients need the new data.

## 8. Example client scope configuration

The following JSON illustrates presentation attributes of an OIDC client scope, not a complete data-sharing configuration:

```json
{
  "name": "learning-contact",
  "protocol": "openid-connect",
  "attributes": {
    "display.on.consent.screen": "true",
    "consent.screen.text": "Share your email address and verification status with the application",
    "include.in.token.scope": "true"
  }
}
```

This configuration does not create the email mapper, does not link the scope to a client, and does not enable consent requirements on clients. Those pieces require separate configuration per version and architecture.

In the Admin Console, inspect the corresponding options on both the client scope and client. For localization, use translation/message-key mechanisms supported by your theme and version, then verify actual rendered text.

Do not expect technical claim names to be automatically translated into complete explanations of sharing purpose.

## 9. Stored consent and scope changes

### 9.1. Not necessarily re-prompted on every login

Keycloak can store consent state tied to user and client/scopes per version mechanisms. When a subsequent request matches existing consent, the screen may not reappear.

This reduces repetitive prompts, yet requires change management for shared data.

### 9.2. Adding mappers to an existing scope needs separate review

Suppose a user consented to `learning-contact` when it only emitted email. Later an administrator adds phone number to the same scope.

Do not assume the system automatically detects a new sharing purpose and forces everyone to re-consent. Consent may be tracked by scope rather than a full snapshot of every mapper and description line.

Determine:

- Is the current description still accurate?
- Does the new data match the declared purpose and scope?
- Is a new scope or a re-prompting campaign needed?
- What is the behavior with legacy consents on your running version?

Changing consent text also does not guarantee all users read it again. If re-interaction is needed, design and test an explicit flow.

### 9.3. Use protocol parameters for their intended purpose

In OIDC, `prompt=consent` can request consent interaction subject to deployment capabilities and conditions. It does not grant extra roles, alter mapper sets, or prove fresh authentication just occurred.

`prompt=none` requests a non-interactive flow; if user consent is required, the application must handle the interaction-required protocol error rather than assuming approval or looping silent requests indefinitely.

Consent and re-authentication are distinct needs. A sensitive action may require an appropriate authentication policy even when the user already consented to sharing scopes.

## 10. Handling denial without redirect loops

When the user declines, the client may receive a protocol error such as `access_denied` in applicable cases. The client must verify transaction correlation and display an understandable state.

An appropriate experience should:

- Explain that login/authorization was not completed because consent was declined.
- Allow returning safely to a neutral spot in the application.
- Explain which feature requires that scope if possible.
- Avoid immediately redirecting back into the same prompt in an infinite loop.

If a scope is truly optional for a secondary feature, the product can design a degraded experience when the user declines. If the scope is mandatory for the entire application, state that honestly instead of calling it optional.

Do not collect a separate "agree" checkbox in a frontend and treat it as a full substitute for Keycloak consent state. The two mechanisms correlate only with explicit design and evidence.

## 11. Consent revocation and its limits

If the Account Console and permissions/configuration permit, users can view or revoke application consents. Specific UI and actions vary by version.

Distinguish:

| Outcome | Guaranteed solely by removing consent? |
|---|---|
| Consent state updated per action | Confirm actual stored result |
| Subsequent authorizations require re-interaction per policy | Depends on flow and config |
| All client sessions and refresh tokens handled identically | Do not assume; check specific actions |
| Already issued JWTs invalidated immediately across all APIs | No |
| Application deletes previously received data | Not automatic |
| User roles/groups removed | Not automatic |

A revoke button should not be described as deleting the entire account or erasing data across all systems. If the product offers data deletion requests, provide separate orchestration and status tracking.

After revocation, test re-login, new token issuance, and use of old tokens per design. Do not rely solely on a UI success banner.

## 12. Consent between Keycloak and external IdPs

In identity brokering, users may encounter two sharing layers:

```text
External IdP → Keycloak
Keycloak → target application
```

Consent at an external IdP relates to data the IdP provides to Keycloak. Consent at Keycloak relates to scopes Keycloak provides to the client. The two screens do not replace each other.

When writing user guidance, name the right recipient at each step. Do not mislead users into thinking they are consenting only to Keycloak when the target client has a different name, or thinking revoking at one layer revokes every link at the other.

Data emitted down to the application also depends on mappings from the IdP into the profile and mappers from the profile into tokens. Consent descriptions must reflect this actual path.

## 13. Internal apps, external apps, and machine identities

Not every client type requires the same consent experience.

| Context | What to design |
|---|---|
| Organization-managed internal app | Required dataset, trust level, notice approach, and interaction policy |
| External integrated app | Clear recipient identity, bounded scopes, plain text, and revocation path |
| App with optional extra features | Request scopes when needed and handle user refusal gracefully |
| Service account/client credentials | Machine permissions governed administratively; do not simulate nonexistent user consent |

Disabling the consent screen for a client does not eliminate the obligation to design data minimization and bound permissions. Enabling the screen also does not make an unvetted client trustworthy.

Permission to register clients, edit display names, add mappers, and alter sensitive scopes must remain under controlled governance.

## 14. Verifying content and behavior

Test with a fresh account having no prior consent, then test with an account that already consented.

| Scenario | Result to confirm |
|---|---|
| First time requesting a consent-enabled scope | Displays exact application name and information groups |
| Consent accepted, then logging in again | Consent reuse behavior matches configuration |
| Consent declined | Client handles error safely without redirect loops |
| Optional scope not requested | Not described as sharing an unapplied scope |
| Scope hidden from screen | Clear awareness that mappers can still emit data when scope applies |
| Editing mapper in an already-consented scope | Do not assume automatic re-prompt; confirm and handle per plan |
| Requesting `prompt=consent` | Appropriate interaction; not confused with role grant or fresh auth |
| Silent request encountering interaction requirement | Client handles protocol error and transitions to suitable flow |
| Consent revoked | State and subsequent token issuances tested independently |
| Old token continues being sent | Behavior matches lifetime/revocation policy |
| Language switched | Translations make sense and leak no raw message keys |
| External IdP involved | Users understand which party each layer shares with |

Beyond screenshots, inspect actual tokens and UserInfo. If consent text claims two data groups are shared while tokens/UserInfo emit a third group, align the scope or text before sign-off.

## 15. Observability and operational evidence

Depending on event settings and version, the system can record grant, update, or revocation of consent. Enable relevant events as needed with appropriate access control and retention.

Operational evidence can include:

```text
Properly identified realm, client, and subject
Scopes in request and applied scopes
Configuration/consent-text version
Consent granted, declined, or revoked outcome
Timestamp and correlation ID
Post-change token verification result
```

Do not log full tokens, profiles, or sensitive claim values merely to prove a screen rendered. Excessive logging creates another place where data is exposed unnecessarily.

A technical consent log also does not prove every declared purpose statement is honored by the application. Application teams remain accountable for behavior after receiving data.

## 16. Lab exercise

In a test realm:

1. Create a client requiring consent per your version's features.
2. Attach a scope supplying display name and an optional scope supplying contact info.
3. Write specific user-facing consent text matching each mapper group.
4. Log in with a fresh account, inspect, and decline once.
5. Log in again, approve, and inspect tokens/UserInfo.
6. Compare a subsequent login against stored consent state.
7. Modify a mapper in the test environment to observe impact on prior consent.
8. Revoke via supported mechanisms and test the next authorization.
9. Check old tokens and stored application data to distinguish consent revocation from access revocation and data deletion.

The expected outcome is being able to state precisely who receives what data, which configuration emits it, and what the user is consenting to. Consent delivers value when displayed text, technical scope, and actual application behavior reflect one coherent contract.