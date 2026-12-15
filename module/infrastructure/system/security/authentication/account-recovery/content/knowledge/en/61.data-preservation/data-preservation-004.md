# Preserving user preferences during account recovery

## 1. Recovering access should not lose configured experiences

When a user loses a password, MFA, passkey, or authentication device, the primary goal of recovery is to help the legitimate principal regain secure access. Users naturally expect that after signing back in, their language, theme, time zone, and accessibility settings remain as before.

If a password reset accidentally creates a new profile or overwrites the entire configuration with default values, users can lose important settings. For accessibility preferences, the impact is more than inconvenience: the post-recovery interface may become difficult to use right when the user needs to complete account-protection steps.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, preserving user preferences means retaining valid choices belonging to the right identity and right scope, while updating authentication credentials, assessing risk, handling single-use tokens, and controlling sessions per policy.

That does not mean preserving everything named `settings`. A configuration object might hold both a background color and a recovery email. Data affecting access control must be handled through dedicated security workflows, even if it appears on the same product preferences page.

## 2. Classifying data by meaning rather than UI placement

Before designing preservation, you need to know what each field actually controls.

| Data group | Examples | Handling during recovery |
|---|---|---|
| Presentation preferences | Light or dark theme, display density, UI layout | Keep valid choices of the right principal if there is no reason to change |
| Display language and time | UI language, time zone, date format | Preserve and apply through valid-value checking mechanisms |
| Accessibility preferences | Reduced motion, supported font sizes | Prioritize usability during and after recovery |
| Utility preferences | Start page, dashboard layout | Keep if the associated resource or feature is still permitted |
| Optional notifications | Product newsletters, study reminders | Preserve according to the semantics of each notification group |
| Security configuration | Recovery email, MFA phone number, authentication factors, trusted devices | Do not treat as ordinary preferences to copy or auto-restore |
| Permissions and identity state | Roles, tenant, resource owner, verification state | Must not be re-granted merely because they sit in the same profile |
| Privacy or consent decisions | Data-sharing choices, consent records | Have separate policies and history; do not infer or re-enable from old copies |

A field that appears purely presentational can still have indirect effects. For instance, `defaultWorkspaceId` should open only a workspace to which the user currently still has access; `notificationSettings` might contain both marketing newsletters and MFA change alerts.

Therefore, preservation decisions should rely on an allowlist of fields with clear semantics. Do not use a rule like "copy every key in JSON except `password`." That exclusion approach easily misses new sensitive fields added later.

## 3. Keeping stable identity and separating authentication data from preferences

A clean design attaches preferences to a system-managed stable account identifier, while credentials and sessions have their own lifecycles.

```text
identityId
  ├── Personal profile and preferences
  ├── Per-tenant or per-workspace preferences
  ├── Authentication credentials
  ├── Recovery paths
  └── Issued sessions and tokens
```

Resetting a password or replacing MFA usually does not require creating a new `identityId`. If the identity does not change, the simplest way to preserve preferences is often not to write to the preferences store during recovery at all. The authentication service updates only data under its authority, while preferences remain on the existing identity.

Email is not a suitable stable key for every system. If changing an email causes the preferences service to create a new record under the new email, the experience can look like losing the entire configuration even though old data still exists. Conversely, looking up preferences solely by email can fetch the wrong data when an address changes or is reused.

If the system genuinely needs to switch to another identity, that is an authoritative identity migration task with explicit mapping. Do not infer permission to copy preferences from the fact that two profiles share a name, email, or phone number.

## 4. Defining personal, tenant, and device scopes

Not all of a person's preferences belong to the same scope.

### 4.1. Account-level preferences

Default UI language or reduced-motion choices may be stored at the account level to apply across devices. Recovering credentials should not clear these choices if identity and policy remain unchanged.

### 4.2. Per-tenant or per-workspace preferences

An account can have different layouts across organizations. The data key should express both the user identifier and the relevant scope, such as `(identityId, tenantId, preferenceKey)`.

Account recovery does not automatically renew revoked memberships. A tenant-scoped preference may be retained in storage per retention policy, but must not be displayed or used to open resources when the user no longer has permission.

### 4.3. Device-local preferences

A lost device might hold choices in cookies or browser storage that the server never saved. The system should not claim it can recover those values without a valid data source.

On a new device, it can start with appropriate defaults or account-level preferences. There is no need to restore the "trusted device" state of the old device just to keep dark mode. Those two types of data have different meanings and risk levels.

### 4.4. Preferences on unauthenticated screens

Users may select a language or font size directly on the recovery page. That local choice helps complete the flow, but does not prove authority to modify preferences of the account being looked up.

Before verifying the principal, do not return an account's saved language or accessibility settings simply because the caller entered a valid email. Doing so can leak account existence or profile details. After authentication and authorization, the product can ask whether the user wants to save the current device's choices to the account.

## 5. Authoritative sources and data freshness

Preservation does not mean taking an old copy and overwriting current state. Authoritative sources and data versions must be identified.

A preference record might have a structure like:

```json
{
  "identityId": "identity-482",
  "scope": "ACCOUNT",
  "schemaVersion": 3,
  "revision": 27,
  "values": {
    "locale": "vi-VN",
    "timeZone": "Asia/Ho_Chi_Minh",
    "theme": "DARK",
    "reducedMotion": true,
    "textScale": "LARGE"
  }
}
```

This is an example model, not a mandatory schema. What matters is identifying the owner, scope, structural schema version, and update revision of the data.

If current preferences remain valid and unaffected, there is no need to snapshot and restore them on every password reset. A recovery copy is only needed when the workflow actually has to migrate or transform data.

If account compromise is suspected, "latest value" does not automatically mean "choice of the legitimate principal." An attacker may have changed those values. History, incident scope, and policy must guide whether to keep them, restore a more trustworthy checkpoint, or prompt the user again.

An old snapshot should also not resurrect data the user intentionally deleted. Deletion semantics must be preserved—for example via history or versioned deletion state—if the system must merge multiple data sources.

## 6. Preserving the exact meaning of values

### 6.1. Distinguishing missing fields, null values, and explicit choices

A field absent from a record may mean using the default. An empty or null value may represent a deletion choice or an invalid state, depending on the schema. `false` is a specific choice, not a missing field.

For example, if a user chose `reducedMotion: false`, code that treats any falsy value as defaulting to `true` will alter their choice. Conversely, an empty notifications array may reflect an intent to opt out of optional categories, not an invitation to reload all defaults.

The system needs explicit conventions per field rather than applying a generic JSON merge across all data.

### 6.2. Separating stored choices from effective values

An organization may apply policies restricting preferences. The value requested by the user and the value actually applied can differ.

```text
Stored preference
       + product defaults
       + current-scope policy
       + device capabilities
       → effective value
```

For example, a start-page preference is kept, but that page is no longer available. The UI can open a permitted alternative page and explain appropriately, instead of deleting all preferences or attempting to access a forbidden resource.

Do not use a copy of effective values to unconditionally overwrite stored choices. Without separating the two layers, a temporary restriction can turn into a permanent change the user never selected.

### 6.3. Checking schema compatibility

While a user lacked access, the product might have renamed a theme value or changed preference structure. Legacy data needs to be converted via versioned rules.

Migrate only well-understood fields. If an unsupported value is encountered, use a safe per-field fallback and record it for explainability. Do not drop all valid language, time zone, and accessibility settings because of one old theme name.

## 7. Separating utility notifications from security alerts

A user may turn off product newsletters or reminder notifications. Preserving that choice must not inadvertently disable mandatory alerts for recovery processes required by system policy.

Notifications should be categorized by purpose rather than a single global flag like `notificationsEnabled`. Password reset, MFA change, or recovery channel change events may require separate rules for recipients, timing, and content.

The security alert delivery channel is also not just a UI preference. If the channel was recently changed or shows signs of compromise, delivery must consider risk policy and avoid exposing tokens or sensitive details.

Do not use a choice like "do not receive marketing emails" to infer that the user wants to suppress authentication change alerts. Conversely, do not use account recovery as an excuse to re-enable optional notifications they previously turned off.

Time zones or quiet hours may apply to certain reminders. They should not alter token expiration times or delay security alerts in violation of policy. Token expiration must rely on authoritative server time, while time zone serves display only.

## 8. Avoiding overwrites on concurrent updates

Suppose the recovery workflow reads preferences at revision 27. While the case is being processed, another valid session updates the font size and creates revision 28. If the completion step writes back the entire snapshot 27, the new choice will be lost.

For recovery on the same identity, the best approach is usually to update only authentication data and not write to the preferences table. That way, choices at revision 28 remain untouched.

If preferences must be migrated or converted, a mechanism such as version checking before update is required. A conceptual rule can be used:

```text
Apply the migration plan only if:
  identityId and scope match
  current revision matches the revision read by the plan
  schema and field list are within permitted scope
```

When revisions do not match, reload and resolve field by field or move to a state requiring handling. Do not default to "recovery copy wins" or blindly pick the value with the latest timestamp in every situation.

Field-level merging also needs semantics. A newer theme update might be kept if determined to be a valid change, but do not resolve conflicts over data sharing or security alerts the same way as a background color conflict.

Operation identifiers help handle duplicate requests. If the same recovery completion is retried due to a network error, the system should not re-copy an old snapshot, re-enable defaults, or create duplicate sync jobs.

## 9. Designing data boundaries in Java services

A common implementation mistake is using one large profile object for both preference updates and recovery completion. Data from a browser or from a copy may contain fields that the current operation is not authorized to modify.

An example request that should not be interpreted as follows:

```text
completeRecovery(newCredential, entire_profile_JSON)
  → replace credential
  → overwrite all fields of profile_JSON onto account
```

Instead, the recovery completion contract accepts only data required for the authorized action. Modifying preferences is a separate operation or a strictly bounded migration step.

A Java type describing presentation preferences might look like:

```java
record DisplayPreferences(
        String locale,
        String timeZone,
        Theme theme,
        boolean reducedMotion,
        TextScale textScale) {
}

enum Theme {
    SYSTEM,
    LIGHT,
    DARK
}

enum TextScale {
    DEFAULT,
    LARGE,
    EXTRA_LARGE
}

record PreferenceSnapshot(
        String identityId,
        long revision,
        int schemaVersion,
        DisplayPreferences display) {
}
```

This is an illustrative model only. It does not implement locale validation, time zone checks, authorization, tenant scoping, or conditional updates. What is useful is that fields such as roles, recovery email, MFA state, and trusted devices are absent from the type preserving presentation preferences.

Do not use an identifier inside a caller-supplied snapshot as proof of ownership. The identity permitted for processing must come from an authoritative server verification context, then be matched against the data owner.

If no preference migration is needed, the recovery service does not necessarily need to load `PreferenceSnapshot`. Just because a data class exists for use when needed does not mean every password reset must read and rewrite preferences.

Values read back still need to pass through standard display and data validation mechanisms. An unexpected string must not turn into HTML, a file path, or executable configuration simply because it came from an old stored profile.

## 10. Sequence during and after recovery

A common flow on the same identity can be organized as follows:

```mermaid
flowchart TD
    A[Verify request and identify stable identity] --> B[Apply recovery policy and assess risk]
    B --> C[Update credentials and session state per plan]
    C --> D[Commit authoritative recovery result]
    D --> E[Grant appropriate post-authentication access state]
    E --> F[Read preferences for the exact identity and scope]
    F --> G[Apply current schema, policies, and permissions]
    G --> H[Render personalized interface]
    F -->|Preference store temporarily failing| I[Use accessible fallback interface]
    I --> J[Retry read or sync under controlled mechanism]
```

The diagram only describes the relationship between recovery and preferences; authentication conditions, single-use token consumption, and session issuance must be fully enforced according to system design.

When authentication data and preferences reside in the same database, avoid a broad update operation that accidentally modifies both. When they reside in separate services, define which service holds write authority and how committed-outcome events are emitted.

If events are used to trigger preference re-reads or syncing, events need an operation identifier, identity, scope, and appropriate version. They should not contain new credentials or recovery tokens. Receivers must handle duplicates and detect stale events rather than applying every message in arrival order.

A local transaction does not automatically guarantee atomic updates across all services. Recovery outcome and preference sync progress must be represented separately so errors can be handled without corrupting security state.

## 11. Handling errors without deleting data or weakening authentication

### 11.1. Preference store temporarily unreachable

If credentials have been properly recovered and all security conditions are met, a failure to read a theme does not necessarily force the user to redo the entire recovery. A fallback interface can be rendered and re-read when the service is ready.

Do not write fallback values as permanent choices merely because a single read failed. "Could not fetch data" is different from "user has no data." Confusing the two can cause the system to erase real configuration when the store comes back online.

Local accessibility settings chosen by the user to complete the flow can continue to be used on the device while waiting. Saving them to the account must go through an authorized operation rather than silently overwriting server choices.

### 11.2. Partially incompatible preferences

If a layout value is no longer supported, it can be replaced with a fallback layout while preserving other valid fields. Which fields were converted or skipped per policy should be clearly recorded.

Do not report "all preferences recovered successfully" when some items were actually dropped. User-facing messaging can be simple, but technical status and support details must accurately reflect limitations.

### 11.3. Conflicts or suspected tampering

Do not automatically resolve every conflict with an old copy. Current data may be kept pending verification, a related feature restricted, or the user asked to re-confirm choices after authentication, depending on impact.

If the conflict lies in security configuration, switch to the policy of that domain. Do not treat a disabled MFA alert as a minor utility error that can be ignored to increase completion rates.

### 11.4. Preference errors are not a reason to skip safety checks

Using a fallback interface applies only once security conditions permitting access have been met. Do not bypass user verification, mandatory session revocation, or token checks just to make the personalized page load faster.

Conversely, do not roll back validly changed credentials and re-enable a lost factor merely because a font-size sync step failed. The two types of changes need separate outcomes and recovery mechanisms.

## 12. Copies, logs, and data access rights

Preferences can reveal usage habits, language, or accessibility needs. Although not login secrets, they still require restricted read access and appropriate retention.

If a workflow must create a snapshot, capture only fields needed for the task and bind them to the right identity, scope, version, and purpose. Do not export the entire profile to a support file that might contain credentials, evidence data, or administrative privileges.

Snapshots must be protected at rest and in transit per system design, with defined retention periods and cleanup mechanisms. Do not turn every recovery into a profile copy living indefinitely outside the primary store.

Useful logs may record operation ID, revisions read and applied, schema version, groups of fields kept or converted, reasons for defaults, and sync outcomes. It is usually unnecessary to log all preference values into operational logs.

Support agents might only need to know "preferences re-read for the right identity" or "an old layout is no longer supported." Do not automatically grant them permission to view all personal preferences just because they are handling a password reset.

## 13. End-to-end scenario: losing a phone while keeping language and accessibility

Minh loses his phone containing MFA. Account `identity-482` has Vietnamese UI, dark theme, large text size, reduced motion enabled, and a custom layout in tenant A.

The recovery workflow identifies the right stable identity and allows Minh to enroll a replacement factor per policy. The authentication service invalidates the lost factor and handles sessions within the revocation scope. It does not create a new user profile and does not overwrite the preference record.

While the case is being processed, Minh uses another valid session to switch the theme to light. Preferences advance from revision 27 to 28. Upon recovery completion, the application reads the current revision, so the new theme is retained along with accessibility preferences. There is no step copying snapshot 27 back.

On the new device, Minh picks extra-large text size on the recovery screen for ease of operation. This choice is used locally. Once authentication completes, the UI can let Minh choose whether to keep the saved text size or update the account to match the current device; it does not treat pre-authentication cookies as a profile-modification decision.

Suppose Minh's access to tenant A was revoked by an independent administrative workflow. Recovering MFA does not re-grant that access. The old layout may remain in storage per policy, but the application does not open tenant A's workspace simply because it used to be the start page.

If the preference store temporarily fails, the application displays an accessible fallback UI and re-reads later. It does not write the default theme to storage, does not report that all preferences were deleted, and does not ask to redo MFA recovery just to load dark mode.

## 14. Common mistakes and design principles

| Mistake | Impact |
|---|---|
| Creating a new user when resetting credentials | Preferences are separated from identity or related data loses links |
| Overwriting entire profile from recovery request | May alter permissions, recovery channels, or security state out of scope |
| Copying an old snapshot after user updated | Loses newer choices and can resurrect deleted data |
| Using email as sole basis to fetch preferences | Risk of fetching wrong data when email changes or is reused |
| Treating read errors as empty records and writing defaults | Erases valid data due to a temporary failure |
| Promoting local pre-auth preferences into account | Lets unauthenticated data overwrite principal's choices |
| Using one notification flag for both utility and security alerts | May hide authentication changes or re-enable notifications the user turned off |
| Restoring tenant preferences while restoring lost permissions | Re-opens resources no longer authorized for access |
| Keeping all keys in settings object without classification | Pulls along trusted devices, recovery methods, or sensitive data |

Preserving preferences starts with keeping the right identity, separating data write boundaries, and avoiding updates to fields that do not need to change. When migration is required, an allowlist of fields, versioned schemas, and proper concurrency handling are necessary.

A single recovery can simultaneously replace authentication credentials, terminate old sessions, and keep the personalized experience intact. That result is trustworthy only when preferences are applied under current permissions, do not weaken recovery controls, and do not become a backdoor for restoring revoked privileges.
