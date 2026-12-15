# Device inventory review — Reviewing the device list during account recovery after device loss

## 1. Objective and scope

The **Device inventory review** lesson, in the **Device Loss Recovery** chapter, presents how to help users and systems identify access privileges that may still exist on a lost device. This lesson belongs to the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module: designing secure recovery when losing passwords, MFA, passkeys, or authentication devices, with risk assessment, single-use tokens, identity verification, anti-abuse, and session control.

In this context, a "device inventory" is not merely a table of phone and computer names. It is a view of login sessions, applications, tokens, and authentication methods known to the service, along with information helping the user recognize entries and choose appropriate actions.

A lost phone may hold signed-in browsers, apps with refresh tokens, passkeys, a TOTP app, and a SIM receiving recovery codes. Signing out one browser session does not invalidate all of those privileges. Conversely, revoking a synced passkey may affect devices the user still holds.

After this lesson, learners should be able to explain:

- Which data actually represents devices, sessions, credentials, and recovery privileges.
- What the service knows for certain, only infers, or cannot observe.
- How to organize review, verify the requester, and plan revocation with accurate scope.
- How to prevent race conditions among revocation, refresh tokens, and creating new sessions.
- How to confirm outcomes without promising data erasure or device locking beyond the service's control.

The data models, APIs, and state names below are **illustrative designs**. They must be adapted to the architecture and account impact level; they do not claim a system automatically meets NIST assurance levels.

## 2. Distinguishing devices from security objects

### 2.1. One "device" row can represent many things

| Object | Meaning | What does deleting or revoking it affect? |
| --- | --- | --- |
| Physical device | Phone, computer, security key owned by the user | Typical web services do not manage the entire device |
| Application installation | An app install or a client instance | Has security value only when instance binding and key are properly verified |
| Browser session | Access privilege tied to a service session | Revokes that session; does not auto-revoke other privileges on the same machine |
| Token family | Relationship between refresh tokens and related re-issuances | Must also block continued token requests along the family |
| Credential | Passkey, security key, TOTP seed, or other bound factor | Blocks future authentication with that credential per policy |
| "Trusted device" record | Privilege to skip or reduce verification steps within permitted scope | Revokes trust privilege; does not necessarily sign out open sessions |
| Push registration | Delivery destination for notifications or challenges to the app | Removing delivery target does not auto-revoke sessions or login keys |
| Recovery channel | Phone number, email, or backup method | Changes need a dedicated workflow; not implicitly done by deleting a device row |
| Application authorization | Permission for another app to access the account | May exist outside sessions displayed in a typical list |

Do not use a single `device_id` field to stand in for all the identifiers above. If each privilege type has a different lifecycle, keep separate identities and states for them.

### 2.2. One device has multiple sessions; one credential can be used on multiple devices

A user can sign into the same service via two browsers and one app on a phone. Three logins can create three different privilege groups. One computer using multiple profiles can also appear multiple times.

Google Account documentation explains that one device can have multiple sessions and displayed activity times may include background syncing. This is a real-world example of why row count does not equal physical device count. See [Google — See devices with account access](https://support.google.com/accounts/answer/3067630?hl=en).

In the reverse direction, a synced credential can be used from multiple devices. If a user authenticates on a computer through a phone, the credential used during authentication is not necessarily stored on the computer running the browser.

### 2.3. Access privilege graph instead of one machine-name column

```mermaid
flowchart LR
    D[Phone reported lost]
    I[App installation I1]
    S1[Browser session S1]
    F1[Refresh token family F1]
    P1[Push registration P1]
    C1[Credential C1]
    T1[TOTP seed T1]
    L[Computer still held]
    D -->|system-recorded binding| I
    D -.->|user cross-checks| S1
    I --> F1
    I --> P1
    D -.->|may have stored| C1
    L -.->|may use synced copy| C1
    D -.->|user reports installed| T1
```

Dashed lines indicate relationships needing cross-checking, not proof the system knows the exact location of keys. For TOTP, the server typically lacks a complete list of places where the seed was copied. For synced passkeys, the service also typically lacks a complete map of individual copies on each machine.

The purpose of the graph is to help choose the right privileges to handle. It does not turn an application's device list into hardware inventory or remote device management.

## 3. What data should the inventory provide?

### 3.1. Minimal information for users to recognize entries

| Data | Utility | Limitations to display |
| --- | --- | --- |
| User-assigned device label | Helps recognize familiar machines | May be stale, duplicated, or altered; not proof of ownership |
| Observed client type, browser, and OS | Distinguishes apps from browsers | May have reduced detail or be spoofed |
| Creation or binding timestamp | Spots newly appearing entries around an incident | Does not prove who created it |
| Last authentication time | Cross-checks a login event | Differs from last request or sync time |
| Last communication time | Recognizes privileges still actively used | May be a background app, not someone holding the device |
| Authentication method used | Shows which credential created the session | Does not prove the credential resides only on that device |
| Approximate IP or location, if needed | Provides signal for comparison | Does not assert exact physical location or active operator |
| Related privilege groups | Indicates sessions, refresh tokens, trust, or push | Must distinguish verified bindings from inferred links |
| Server access status | Shows whether privilege is active, suspended, or revoked | Not replaced by user label "unrecognized" |
| Data source freshness | Shows the list may lag behind | Avoids inferring that no row means no privileges |

There is no need to collect serial numbers, IMEIs, MAC addresses, or precise locations just to build a basic review screen. If a device management architecture has separate needs, proper sources, permissions, and purposes must be defined; web applications must not assume these identifiers are available.

### 3.2. Three timestamps that must not all be called "last active"

```text
last_authenticated_at: most recent credential proof
last_request_at:       most recent communication accepted by the service
last_observed_at:      most recent observation received by the system, even if unsuccessful
```

A rejected request after revocation may advance `last_observed_at`, yet does not make the session valid again. If the UI updates "active now" from any request, users will misinterpret that revocation failed.

Displayed times should have clear time zones or relative formats. An old record with no recent activity can still contain an unexpired refresh token. Do not automatically classify it as safe merely because the user sees no recent activity.

### 3.3. Classifying sources and trust levels

The design can distinguish:

- **Authoritative records:** sessions or grants the server actually manages.
- **Authenticated observations:** client instances proving control of a bound key.
- **Client-self-reported info:** labels, versions, or environment data lacking independent guarantees.
- **Inferences:** grouping sessions due to similar names or signals.
- **User-confirmed info:** whether they recognize an entry or declare a device lost, with timestamp and context.

Do not mark "verified device" simply because the client sends a static installation string. That string can be copied or reset. Cryptographic binding to a client instance requires a dedicated key and verification mechanism.

## 4. How to read misleading signals

### 4.1. Same name does not mean same machine

Two rows of "Chrome on Windows" may be the same machine with two profiles, or two completely different machines. Grouping and revoking solely by name risks missing targets or affecting the wrong ones.

When no reliable association exists, display sessions separately or state explicitly that it is an inferred group. A "sign out this group" action must list the actual scope the server will apply.

### 4.2. "This device" must be determined from the current context

Mark the current session based on the session currently authenticated by the server. Do not compare User-Agent strings or accept a client-sent `currentDevice=true` to automatically exclude that row from revocation.

If the user is working from a browser they also suspect is compromised, the label "this device" does not mean safe. Guide them to switch to a trusted context if available and execute the corresponding recovery workflow.

### 4.3. Unfamiliar location alone is insufficient to conclude takeover

Mobile carrier IPs, corporate networks, VPNs, or proxies can produce an approximate location different from what the user remembers. Conversely, a familiar IP does not guarantee a legitimate caller on a shared network or if a session was stolen.

Location, time, client type, and authentication method should be viewed together. They support investigation decisions or step-up checks; they do not replace evidence of account ownership.

### 4.4. Not seeing an item in the list does not prove no access exists

The list may cover only one service's sessions, excluding API keys, app passwords, grants of other apps, identity provider sessions, or privileges in another tenant.

Disclose scope directly in the review flow in user-understandable language: which privileges the list displays, how fresh the data is, and what must be checked elsewhere. Do not present an incomplete-source screen as proof the entire account was reviewed.

## 5. Passkeys, TOTP, and methods that may reside on the lost device

### 5.1. Synced passkeys do not produce a complete map of physical machines

FIDO distinguishes passkeys synced across devices from passkeys bound to a single device. Because of syncing, a credential may still be usable from machines the user still holds. See [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).

A design consequence is that the service must not promise "delete only the passkey copy on the lost phone" if it only has authority to reject the credential server-side. Revoking that credential may block copies using the same credential on other machines as well. Conversely, signing out only a session does not revoke the ability to re-authenticate with a still-accepted passkey.

If impact needs to be narrowed, there must be a basis in credential type, bindings, and management capabilities of the ecosystem in use; do not infer from the name "phone passkey."

### 5.2. WebAuthn metadata is not a device serial number

In WebAuthn, AAGUID indicates the authenticator model, not an individual device identifier. Backup eligibility and backup state flags describe backup capability and backup state, without providing a list, count, or names of machines holding copies.

Signature counters are also a signal requiring interpretation: some authenticators use value 0, and non-incrementing values may relate to cloning, bugs, or processing order. Do not use counters alone to conclude with certainty which machine is compromised. Reference [W3C WebAuthn — Authenticator Data](https://www.w3.org/TR/webauthn-3/#sctn-authenticator-data).

The UI can use verified metadata to explain risk scope, yet the revocation decision must still state clearly which credentials will no longer be accepted.

### 5.3. TOTP, SIM, and push require separate decisions

For TOTP, the seed may have been backed up or copied without the service observing it. If the seed is determined unsafe, replace the seed via the new-factor binding workflow; deleting the "phone" row from the list does not stop old TOTP codes from being valid.

SIM and phone number are a different channel from the app. Revoking push registration does not disable the SIM; replacing the SIM also does not automatically revoke app sessions. The ability to receive email or SMS on the lost device must be assessed alongside related recovery methods.

A separate security key may still be in a safe place even when the phone is lost. Conversely, if the key was in the same lost bag, it must be included in the same incident. This physical relationship must be cross-checked by the user; the system does not automatically know the full physical location of credential carriers.

## 6. Who may view and perform the review?

### 6.1. The device inventory is itself sensitive data

The inventory can reveal activity habits, platforms used, approximate locations, and account security methods. Someone knowing only an email or username must not be allowed to read that list.

Authorization should separate capabilities:

| Illustrative permission | Scope |
| --- | --- |
| `REPORT_DEVICE_LOSS` | Intake loss report via policy-allowed channels |
| `VIEW_LIMITED_INVENTORY` | View minimal data within a verified recovery context |
| `VIEW_SECURITY_INVENTORY` | View authorized security details of one's own account |
| `REVOKE_SELECTED_ACCESS` | Revoke specific objects in an approved plan |
| `REVOKE_ALL_ACCOUNT_ACCESS` | Apply broad measures with confirmed impact |
| `MANAGE_AUTHENTICATORS` | Revoke or replace factors per dedicated policy |

A grant to view the inventory does not implicitly authorize disabling MFA, changing email, or binding a new passkey. Every reference in URLs or bodies must be verified to belong to the right account and tenant, even when IDs are hard to guess. Default-deny principles and authorization checks on every request are covered in [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 6.2. Verifying with still-appropriate methods

The user may still have a session on another machine, a backup security key, a still-safe passkey, or issued recovery codes. The system selects verification according to the action and risk level, not merely because the caller holds a cookie.

If the user has only a limited recovery grant, provide just the level of information needed for the review step. Do not expose the full IP history and security methods merely so they can pick a potentially lost device.

When sufficient evidence for change authority no longer remains, proceed with the corresponding recovery workflow. Do not use the requester's ability to recognize a machine name or activity history as substitute evidence: that information could have been leaked or viewed on the lost device itself.

### 6.3. Immediate protection does not have to wait for review completion

A well-founded loss report may allow suspending a factor per policy, even if the user does not yet qualify to bind a new factor. Authority to reduce immediate risk and authority to re-establish access are two scopes to evaluate separately.

NIST provides guidance on suspending or invalidating lost, stolen, or compromised authenticators, along with reporting via backup methods. Handling unsafe factors must be timely, not dependent on the user finishing reading the entire inventory. Reference [NIST — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b.html).

However, an unverified notice from an outsider must not automatically lock the entire account. Policy must consider reliability, impact, and abuse potential of each protective measure.

## 7. Step-by-step review workflow

### Step 1 — Work from a remaining trusted context

The user opens the security flow on a controlled device or through an appropriate recovery channel. The system verifies view and operation permissions; if re-authentication is needed, it uses a method independent of the reported-lost device per policy.

Do not require push approval on the lost device itself as the sole path. Also do not send an account-wide link to an email just entered by the requester without a verified relationship to the account.

### Step 2 — Display inventory scope and freshness

The UI indicates which groups are being inventoried: browser sessions, signed-in apps, authentication methods, and related privileges managed by the service. Each source has an update timestamp and complete or incomplete status.

If the app token source is currently unreachable, display that part as unconfirmed. Do not substitute an empty list for a source error. Already-retrieved parts can still support appropriate protective measures, yet the overall outcome must not be marked fully reviewed.

### Step 3 — Cross-check the lost device and anomalous items

The user compares labels, client types, authentication times, activity, and methods used. They can classify an item as recognized, no longer used, lost, or unrecognized.

A user classification is input data, not an automatic change to server access state. Marking "lost" can open a handling plan, yet must not silently merge every item with the same name into one physical device.

### Step 4 — Expand from selected rows to related privileges

For example, selecting an app on the phone can suggest reviewing the refresh token family, trust privileges, and push registration of that client instance. Relationships backed by evidence are used for planning; inferred relationships must be marked clearly.

At the same time, ask about privileges not shown as clear rows: TOTP seed, SMS-receiving SIM, synced credentials, signed-in email on the device, recovery codes stored in photos or a password vault. Do not ask users to submit these secrets as proof.

### Step 5 — Confirm plan impact

The server builds a plan with an explicit target list and explains the outcome. For example:

> Sign out two selected sessions, block issuing new tokens from the selected app, and revoke that app's MFA remember privilege. Passkeys and SMS reception will be reviewed separately.

If the plan revokes a synced credential or signs out the entire account, state the impact scope before confirmation. Do not use a "Delete device" button for an action that simultaneously removes display rows, removes MFA, and erases history without distinction.

### Step 6 — Execute and display partial results

Operations may include actions the service applies immediately and actions awaiting other systems. Distinguish "request recorded," "blocked at authoritative server," and "enforcement confirmed at required points."

When part fails, preserve already-revoked privileges. Do not automatically re-enable dangerous sessions to return the UI to its pre-operation state. Clearly record pending items and allow controlled retries.

### Step 7 — Re-review and reinforce safe access paths

Reload the list from the latest state, inspect newly appearing items, and verify remaining methods. Confirm the user has an appropriate way to sign in, or that the recovery case remains open if criteria are not yet met.

If the lost device held the last factor, do not keep a factor identified as dangerous merely to avoid disruption. Address the risk and continue the access re-establishment workflow using accepted evidence.

## 8. User classifications and security state

### 8.1. Distinct data dimensions

| Data dimension | Example values | Who decides? |
| --- | --- | --- |
| User recognition | `RECOGNIZED`, `NO_LONGER_USED`, `LOST`, `UNRECOGNIZED` | Verified user or authorized case handler |
| Access privilege status | `ACTIVE`, `SUSPENDED`, `REVOKED`, `EXPIRED` | Authoritative server component |
| Device link certainty | `VERIFIED_BINDING`, `OBSERVED`, `INFERRED`, `UNKNOWN` | Policy based on data source |
| Action outcome | `REQUESTED`, `ENFORCED`, `PARTIAL`, `FAILED` | Execution and confirmation process |

A session may be recognized by the user yet already revoked because it sat on a lost machine. An unrecognized row may actually be the user's own session after a device reset. Selecting "recognized" must not automatically re-enable revoked privileges.

### 8.2. State machine of a review session

```mermaid
stateDiagram-v2
    [*] --> INVENTORY_LOADED
    INVENTORY_LOADED --> CLASSIFIED: Cross-check and classify
    CLASSIFIED --> PLAN_READY: Plan has valid authority and scope
    PLAN_READY --> APPLYING: Single confirmation
    PLAN_READY --> STALE: Security configuration changed
    STALE --> INVENTORY_LOADED: Reload and re-evaluate
    APPLYING --> VERIFYING: Revocation decisions recorded
    APPLYING --> PARTIAL: Some parts could not execute yet
    PARTIAL --> VERIFYING: Retry or continue handling
    VERIFYING --> CLOSED: Defined goals in scope met
    VERIFYING --> PARTIAL: Unconfirmed points remain
    VERIFYING --> INVENTORY_LOADED: New items require review
    CLOSED --> [*]
```

The diagram describes the main flow; each grant and plan also has its own expiration, cancellation conditions, and continuation privileges. A review session can complete within service scope while the overall account recovery case has not yet ended.

`CLOSED` does not mean the service proved no data copies remain on the physical device. It reflects only the declared objective of this review session.

## 9. Illustrative data model and API

### 9.1. Separating authoritative records from the summary view

```text
AccessSession
  session_ref / account_id / tenant_id
  client_instance_ref
  authenticated_with_credential_ref
  created_at / last_authenticated_at / last_accepted_request_at
  account_epoch_at_issue
  state / revoked_at / version

RefreshTokenFamily
  family_ref / account_id / tenant_id / client_id
  client_instance_ref / originating_session_ref
  state / family_version / revoked_at

AuthenticatorBinding
  binding_ref / account_id / tenant_id
  type / state / enrolled_at / last_used_at
  backup_metadata_if_verified
  version / revoked_at

DeviceInventoryProjection
  entry_ref / account_id / tenant_id
  display_label / client_summary
  source_refs_with_relationship_quality
  last_observed_at / source_updated_at
  source_coverage / projection_revision
```

Reference fields serve management; they are not login cookies or bearer tokens. Summary projection tables aid fast display but must not be the sole decision source for accepting requests or refresh tokens.

In addition to the tables above, remembered-device grants, push registrations, and app permissions must be managed separately if the product has them. How many privilege types can be linked must be reflected in the inventory scope.

### 9.2. Two version types for two purposes

`projection_revision` can change due to display updates or recent activity. Users should not have to re-confirm an entire plan just because a background sync updated a timestamp.

`inventory_security_version` changes when security-significant components are added, revoked, or have permissions changed per orchestration model. Plans snapshot this version along with each target's version. A newly appearing credential or grant may require reviewing the plan again.

`account_security_epoch` serves account-wide revocation measures when selected. Do not increment an account-wide epoch and promise only one device is affected. For selective revocation, mechanisms at the session, token family, or corresponding client binding are required.

If sources are managed across multiple domains, do not claim a single perfect global version number. Multi-version snapshots and per-source states may be needed; plans must acknowledge insufficiently consistent parts.

### 9.3. DTOs must not contain access secrets

The following Java example illustrates data returned after authorization checks, not a complete authentication model:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record DeviceReviewItem(
        UUID reference,
        String displayLabel,
        String clientSummary,
        Instant lastAuthenticatedAt,
        Instant lastAcceptedRequestAt,
        Instant sourceUpdatedAt,
        AccessState accessState,
        LinkQuality linkQuality,
        List<UUID> relatedReferences) {

    public DeviceReviewItem {
        relatedReferences = List.copyOf(relatedReferences);
    }

    public enum AccessState {
        ACTIVE, SUSPENDED, REVOKED, EXPIRED, UNKNOWN
    }

    public enum LinkQuality {
        VERIFIED_BINDING, OBSERVED, INFERRED, UNKNOWN
    }
}
```

Do not return raw session IDs used for login, access tokens, refresh tokens, TOTP seeds, or private keys. `reference` is only an object reference and does not replace authorization checks for subsequent operations. Client labels must be rendered as text, avoiding HTML injection from user- or client-set values.

### 9.4. Illustrative API

| Endpoint | Permission and outcome |
| --- | --- |
| `GET /account/security/inventory` | Read permitted list, with scope and freshness per source |
| `POST /account/security/inventory/reviews` | Create review session in verified context |
| `PUT /account/security/inventory/reviews/{id}/classifications` | Save user recognition; does not yet alter access privileges |
| `POST /account/security/inventory/reviews/{id}/plans` | Server builds impact list based on authoritative data |
| `POST /account/security/inventory/plans/{id}/confirm` | Confirm exact plan version and action authority |
| `GET /account/security/inventory/plans/{id}/result` | Read result per permissions, including pending or failed parts |

Cookie-based APIs must protect state-changing requests via appropriate CSRF mechanisms. `GET` does not revoke privileges. Pagination must also preserve snapshot scope and context, avoiding describing page one as the entire result.

## 10. From UI selection to revocation plan

### 10.1. Do not delegate scope decisions to the client

The client can send references it wishes to handle. The server must check permissions on each object, build related associations, and calculate impact. Do not accept self-declared `account_id` or `keep_current_session` to bypass checks.

An illustrative plan:

```text
InventoryActionPlan
  plan_id / review_id / account_id / tenant_id
  plan_version
  expected_inventory_security_version
  selected_source_refs_and_versions
  session_targets
  refresh_family_targets
  authenticator_targets
  remembered_device_grant_targets
  push_registration_targets
  global_account_revocation_requested
  evidence_ref / approved_scope / policy_version
  expires_at / confirmation_consumed_at
  execution_status / per_target_results
```

Target lists belong to the approved plan. The confirmation endpoint does not accept an arbitrary extra set of IDs to expand impact after the user has reviewed the details.

### 10.2. Selective or account-wide?

| Circumstance | Potentially suitable approach | What must be made clear |
| --- | --- | --- |
| Session on an unused machine reliably identified | Revoke that session and grounded related privileges | Other sessions may still exist on the same machine |
| Phone lost with app and multiple sessions | Revoke reliably linked privilege groups; review factors on the device | Machine name alone cannot confirm all were selected |
| Uncertain which sessions belong to lost machine | Consider broad measures per policy and evidence | User may have to sign back in on remaining machines |
| Signs of account takeover | Broad incident response, checking newly added methods and privileges | Single sign-out does not block re-authentication with exposed credentials |
| Synced passkey may have unauthorized access | Evaluate revoking the credential and protecting the sync ecosystem | Impact may reach multiple machines using that credential |

Do not apply a single choice to every account. Decisions must be based on binding evidence, risk level, and enforcement capabilities, while preserving an appropriate recovery path when remaining privileges are insufficient.

### 10.3. Scoped and single-use confirmation

Plan confirmation privilege should be short-lived and bound to account, tenant, `plan_id`, `plan_version`, and scope. If represented by a bearer token, use a sufficiently strong secret, protect storage and transit, and consume atomically. Do not place account-wide authority inside a link meant only to report a lost device.

Significant plan changes render old confirmation privileges unsuitable. Do not silently extend grants when a review takes a long time; issue new authority after policy evaluation.

## 11. Enforcing revocation without creating a new access window

### 11.1. Operations that must be coordinated

Within a consistently transactable data domain, confirming the plan, marking privileges revoked, consuming confirmation authority, and recording events must be coordinated atomically.

The following pseudocode describes invariants; it is not copy-paste production service code:

```text
applyInventoryPlan(callerContext, planId, confirmation):
    validateRequestProtection()
    identity := verifyCallerContext(callerContext)

    begin transaction
        account := lockAccount(identity.accountId)
        plan := lockPlan(planId)
        permission := lockConfirmationPermission(confirmation)
        now := trustedClock()

        require sameAccountAndTenant(identity, account, plan, permission)
        require permission.planId == plan.id
        require permission.planVersion == plan.version
        require permission active and unused and unexpired at now
        require plan.state == PLAN_READY
        require now < plan.expiresAt
        require evidenceStillSatisfiesActionPolicy(identity, plan, now)
        require account.inventorySecurityVersion == plan.expectedSecurityVersion
        require eachTargetStillOwnedByAccountAndMatchesApprovedVersion(plan)
        require scopeAndImpactStillAllowed(plan, account)
        require safeContinuationOrRecoveryPathHasBeenConsidered(plan)
        require consumeConfirmationExactlyOnce(permission)

        for each local session in plan.sessionTargets:
            mark session REVOKED
        for each local refresh family in plan.refreshFamilyTargets:
            mark family REVOKED and increment family version
        for each local authenticator in plan.authenticatorTargets:
            revoke or suspend according to approved action
        for each local remembered-device grant in plan.trustTargets:
            mark grant REVOKED
        for each local push registration in plan.pushTargets:
            mark registration inactive

        if plan.globalAccountRevocationRequested:
            increment account.securityEpoch

        increment account.inventorySecurityVersion
        storePerTargetLocalResults(plan)
        recordAuditWithoutSecrets(plan)
        appendOutboxForProjectionAndExternalActions(plan)
        mark plan LOCAL_ENFORCED_OR_EXTERNAL_PENDING
    commit transaction

    return scopedReceiptWithoutCreatingLoginSession()
```

`safeContinuationOrRecoveryPathHasBeenConsidered` must not be interpreted as keeping a known dangerous factor. It requires an explicit decision on the next path, including continuing recovery when no qualifying method remains.

Targets outside the transaction domain are recorded as separate jobs with separate outcomes. Do not use a generic success label to mask partial non-enforcement.

### 11.2. Race between refresh token and revocation

A token family may be used to issue a new access token at the exact moment the user confirms revocation. If the refresh flow merely reads state and issues tokens in an independent step, it can create additional privileges after the revocation decision.

The same coordination mechanism is needed at the authoritative point: family lock or versioning, status checks at issuance, plus the ability to block related tokens at usage points. Tokens issued during the contention window must also fall under enforceable revocation scope.

For OAuth public clients, RFC 9700 requires sender-constrained refresh tokens or refresh token rotation to detect replay. Rotation still needs to handle the entire token relationship, not merely delete one old token in the family. Reference [RFC 9700 — Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

If the family is already `REVOKED`, a late-arriving old refresh must not create a new active family. Changing the client-supplied device ID must also not let that token escape the revoked relationship.

### 11.3. Race between credential authentication and session creation

Similarly, the following sequence can occur:

```text
T1: verify credential C1 signature, sees C1 is ACTIVE
T2: revoke C1 due to device loss
T3: flow T1 continues creating a new session from the old check result
```

Checking C1 only at T1 is insufficient. Session issuance must verify credential state or version via a mechanism guaranteed not to miss the revocation decision at T2.

If the system only revokes sessions while still accepting C1, signing back in with C1 may be valid behavior per the chosen scope. Therefore, the UI and plan must distinguish "ending current sessions" from "preventing re-login with this method."

### 11.4. Access tokens and in-flight requests

Deleting refresh tokens does not automatically invalidate already-issued JWT access tokens. Depending on architecture, introspection, epoch or session-status checks, an appropriate denylist, or another mechanism at resource servers is needed. Short access token lifetimes limit some windows, yet do not mean instant revocation.

For requests that already passed authorization checks and are executing, define behavior at sensitive data-write points. If effects require high assurance, re-checking state at the execution gate may be necessary. Revocation cannot automatically reverse data already read or copied earlier.

### 11.5. Account-wide revocation does not stop re-login with still-exposed secrets

A new epoch invalidates privileges issued under the old epoch when check mechanisms are applied. However, anyone holding a password or still-accepted credential can request a new session.

Therefore, when account takeover is suspected, compromised authenticators and recovery channels must also be reviewed. Device inventory review is one step of incident response, not a replacement for the rest of account recovery.

## 12. Partial results, latency, and post-execution confirmation

### 12.1. Authoritative sources and UI may diverge in timing

After revoking a session, the read model may still show the old row for several seconds or longer depending on architecture. The system should display confirmed action outcomes and source freshness, rather than inferring from a row disappearing.

A rejected request from the lost device may appear later in history. It must not update the session to `ACTIVE` or cause the system to recreate trust privileges. Separating observation data from privilege state avoids "reviving" privileges.

Late-arriving update events must also not overwrite a newer revocation decision. Consumers need to handle versions or per-object event ordering while preventing duplicate processing.

### 12.2. Accurately describing OAuth revocation scope

RFC 7009 defines token revocation and permits policies affecting related tokens; the specification also notes that propagation latency in practice should be minimized. Therefore, a response from one endpoint does not by itself prove every privilege of every client on the account has been blocked. See [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2).

Receipts must accurately state what the service knows was executed, what awaits confirmation, and which sources lie outside control scope. Do not use having enqueued a message as proof the effect is active at all resource servers.

### 12.3. Error handling and retries

A plan may produce results like:

| Target | Result | How to proceed |
| --- | --- | --- |
| Service session S1 | Revoked at authoritative source | Cross-check enforcement outcomes per system model |
| Token family F1 | Revoked | Prevent old refreshes from creating new privileges |
| Push registration P1 | External job pending | Bounded retry, separate status |
| App permission X in another system | Cannot confirm yet | Guide appropriate check step or escalate to operations |

Losing a response after commit does not permit re-applying effects arbitrarily. Idempotency keys bind to account, plan, and version; the same key with different content must be rejected.

If the current session was also revoked, the response of the already-authorized request can return a narrow receipt. Fetching results afterwards requires a context that still holds permission or a separately restricted receipt-reading mechanism. Do not automatically create a new login session to spare the user re-authentication.

### 12.4. Conditions to close a review session

A session can be closed when:

- Targeted sources were retrieved and cross-checked to the required level, or scope limits are clearly documented.
- Approved actions have outcomes matching declared assurance levels.
- Unhandled items have a responsible owner or continuing flow, rather than vanishing from the UI.
- The user has been notified of scope and next steps; re-login capability or remaining open recovery state is clear.

Do not use an "I checked" checkbox as proof the system successfully revoked privileges. Also do not ask users to affirm something they cannot know, such as no credential copies remaining on any machine.

## 13. What the device inventory cannot do on its own

### 13.1. Locking or wiping data on physical devices

Signing out at the service does not mean remote wipe. Already-downloaded data, offline documents, screenshots, or token copies in a compromised environment have separate lifecycles.

If the OS or a device management system can lock, locate, or wipe machines remotely, that is a separate control scope. The account flow can direct users to the appropriate tool, without claiming to have performed that effect when only revoking application privileges.

An offline lost device must still have future access blocked server-side per the revocation decision. However, blocking does not make the server wipe data already sitting offline on that device.

### 13.2. Identity provider sessions and sync ecosystems

Signing out of one application does not automatically sign out of an SSO provider or delete a passkey in a credential manager. If the SSO session is still safe and permitted, it can assist re-login; if compromised, it must be handled within that provider's scope.

Similarly, the service can reject credential C1 without automatically deleting every private key copy at the passkey provider. Protecting the sync account, removing the lost device from the ecosystem, and revoking the credential at the service are related decisions with different authorities.

### 13.3. Recovery at any cost

When the user loses the sole device holding necessary methods, the review may stop at receiving a report or applying permitted protective handling. Do not use the device inventory as a secret Q&A quiz to bypass verification.

Creating a new passkey, replacing TOTP, changing a phone number, or resetting a password must belong to an approved workflow for that account type. If evidence is insufficient, keeping recovery incomplete is a valid outcome.

## 14. Privacy, support, and audit

### 14.1. Provide only information needed for decisions

The review page does not need to become a dump of all telemetry. IP or location detail can be coarsened as needed, keeping deeper data for authorized investigators when necessary.

User-assigned labels may contain personal data. Device history and cross-account relationships can also be sensitive. Do not use fingerprints to track across accounts or tenants merely because it is convenient for grouping rows.

Purpose-limited retention periods are needed for history and activity data. A record past retention expiry should not be kept indefinitely just so the user can still see "old devices."

### 14.2. Do not erase audit trails via hide-from-view features

Users may be allowed to hide a historical row from the UI per policy. That action must be separated from revoking privileges and from preserving incident evidence.

If an attacker had a session and deleted rows so the victim could not see them, the system still needs protected audits and traces of that action. Convenient display data must not be the sole place storing access privilege history.

### 14.3. Support permissions

Support staff view only the exact account, tenant, case, and data volume needed for their work. They do not by default have permission to sign in on behalf of users or mark all devices safe.

Broad operations such as account-wide revocation or authenticator replacement require appropriate authority and evidence. For high-impact accounts, independent second approval may be added per policy. The number of approvers does not replace account-owner evidence.

### 14.4. Logs for investigation without access secrets

Audits should record actor, account and tenant, case, plan, target object type, decision, timestamp, and partial outcomes. References or protected values can be used to link events.

Do not log cookies, raw session tokens, refresh tokens, private keys, TOTP seeds, passwords, or recovery codes. OWASP Logging specifies removing or protecting session identifiers, access tokens, and sensitive secrets in logs. Reference [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Device names and client strings must be bounded and sanitized to prevent log injection. Audit read permissions, tamper detection, and audit-access monitoring also need to be designed.

## 15. End-to-end examples

### 15.1. Losing a phone while keeping a laptop and backup key

Lan loses her phone. In the learning service, the phone has the app, a browser session, and an MFA remember privilege; Lan still keeps her laptop and a separate security key.

1. Lan opens security settings from the laptop and verifies operation authority using a still-appropriate method.
2. The inventory displays the laptop's session, a browser session with signals matching the phone, and app instance I1. The app's link to F1 is managed by the server.
3. Lan declares the phone lost. The server builds a plan revoking the selected session, F1, and related remembered-device grant, while handling push registration per scope.
4. Lan is informed this does not yet revoke passkeys, TOTP, or SIM. She continues cross-checking the actual methods present on the lost device.
5. After confirmation, internal decisions are recorded; external handling carries separate status. Revoked sessions and tokens cannot be reused.
6. Lan checks the updated list and verifies the backup key remains a suitable access path. Physical-device handling steps are executed via separate authoritative tools.

If the system cannot identify all sessions belonging to the phone, the plan must record that limit and consider broader scope per policy, rather than promising it has "completely wiped the phone" from the account.

### 15.2. Losing a machine with a synced passkey

Minh loses his phone yet can still use a passkey from a computer via the same sync ecosystem. The service knows only credential C1 and relevant metadata, lacking a map of every copy on every machine.

Signing out the phone session does not necessarily block reusing C1 if whoever holds the phone can bypass local activation mechanisms. Revoking C1 at the service can also affect Minh's ability to use the synced copy on the computer.

The plan must explain the impact and address the risk source. If C1 must be replaced, establish a new access path per policy, revoke C1, and protect the related sync ecosystem. Do not merely rename C1 to the computer's name and assume the phone has been excluded.

### 15.3. Inventory shows two similar rows

Huy sees two rows of "Chrome on Windows" and one row near a city he does not remember visiting. One row may be an old profile; the location may come from a carrier network or proxy.

The system lets Huy view timestamps, session types, and authentication methods within permitted scope. If Huy still does not recognize them, he can revoke those sessions per policy without needing certain proof of an attack.

If there are additional signs of backup method changes or unfamiliar credential creation, scope shifts to broader incident handling. Huy recognizing a machine name must not be used to automatically trust newly appearing credentials.

### 15.4. One inventory source is down

Mai reports a lost device while the browser session source is reachable but the app token source is failing. The system can still process known sessions per granted authority, while marking the app portion unconfirmed.

It does not return an empty app list and does not report all privileges on the device were revoked. The record keeps pending items with retries or next handling paths; when the source recovers, reconciliation resumes without re-enabling previously revoked privileges.

## 16. Implementation scenarios that must be handled explicitly

| Scenario | Behavior required in the illustrative design |
| --- | --- |
| Someone knowing only an email opens inventory endpoint | Must not disclose device list or security methods |
| Session ID belonging to another account or tenant | Check permissions per target and reject cross-tenant/account access |
| One device has an app plus multiple sessions | Do not treat revoking one row as handling all privileges |
| Two devices share the same label | Do not merge into a single certain identifying proof |
| User marks a revoked item "recognized" | Must not automatically re-enable privileges |
| Revoked session continues sending requests | Record observation or reject; do not transition session back to active |
| Refresh token runs concurrently with revocation | Must not create privileges that can escape revocation scope |
| Credential revoked between assertion check and session issuance | Session-issuance flow recognizes new state or version |
| Inventory changes due to new credential or grant added | Old plan is re-evaluated, does not auto-expand or miss impacts |
| Background activity only updates timestamps | Do not force re-confirming the plan merely because activity metadata changed |
| Account-wide revocation | Old sessions handled via epoch or equivalent; also review re-login capability |
| Revoking a synced credential | Explain impact on other places using the same credential |
| Lost device is offline | Block privileges server-side when it returns; do not promise wiping offline data |
| Inventory source or external job fails | Display missing data or partial results, do not fake an empty list |
| Client loses response after commit | Controlled retries, do not re-apply effects |
| Current session is also within revocation scope | Do not auto-issue new session; provide restricted path to read receipt and proceed |
| Hiding a row only from the UI | Do not treat as revoking privileges and do not arbitrarily delete incident audits |

Operations should monitor freshness and coverage of sources, time from well-founded loss report to effective revocation, count of unfinished plans, propagation errors, and access rejections after revocation. Also observe false lockouts or users left without suitable recovery paths.

The outcome of a review is a set of privileges cross-checked and handled with grounded evidence, with explicit scope and limits. The list of machine names is merely a way to help users understand and choose; real security rests on binding evidence, authorization controls, and enforcement capability at places accepting access privileges.
