# Inactive account: managing inactive accounts securely

## 1. What is an inactive account?

An **inactive account** is an account with no qualifying authentication or usage activity within a time period defined by the organization. Accounts that have not logged in for a long time can become attractive targets: owners rarely check login alerts, recovery emails/phone numbers may have gone stale, passwords may have been reused, or verifiers may still use legacy algorithms or parameters.

However, **no recent login does not automatically mean an account is compromised, abandoned, or valueless**. Users may be on leave, work seasonally, use a service only quarterly, or sign in via SSO without visiting the application directly. Therefore, inactive account management needs clear definitions, accurate measurements, advance warnings, verification procedures, and safe recovery.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this topic connects the account lifecycle to secure password storage and verification. When a long-inactive account returns, the system must still verify the password using the **stored scheme, salt, encoding, and work factor**, before considering an upgrade to Argon2id, bcrypt, scrypt, or PBKDF2. You cannot rehash a user's password when they have not provided a valid secret.

> **Principle:** Measure the right activity, classify accounts, warn before restricting, revoke credentials/sessions on state transitions, and offer verified reactivation. **Inactive does not mean locked, disabled, deleted, or compromised.**

## 2. Distinguishing inactive, dormant, disabled, locked, and deleted

| State | Meaning | Can the user log in? | Typical action |
| --- | --- | --- | --- |
| **Active** | Account is currently permitted use | Yes, upon successful authentication | Monitor normal activity |
| **Inactive / dormant** | No qualifying activity within the policy period | Depends on policy; may warn or require reactivation | Reminders, review, step-up |
| **Disabled** | Account deactivated by admin/lifecycle decision | No | Deny authentication, revoke sessions |
| **Locked** | Temporarily locked by protective policy or investigation | Usually disallows login until expiry/unlock | Brute-force defense, risk handling |
| **Suspended** | Temporarily suspended due to incident, violation, or authorized request | No or restricted | Review by reason and approval |
| **Pending** | Activation/onboarding incomplete | Not yet | Verify email/identity, finish signup |
| **Deletion pending** | Waiting in deletion or data-processing grace window | Usually no | Retention, export, or recovery per policy |
| **Deleted** | Account deleted/anonymized per process | No | Keep minimal tombstone if needed to prevent re-creation/meet obligations |

**Dormant** typically describes activity level; **disabled/locked/suspended** are access-control states. An account can be dormant while still active in access rights until policy transitions its state.

Do not collapse all these states into a single boolean `is_active`: the system will struggle to tell why login was denied, when auto-unlock applies, whether investigation is needed, or whether self-service reactivation is allowed.

## 3. Why are inactive accounts a risk?

Dormant accounts often exhibit these traits:

- Owners rarely monitor login alerts or security changes.
- Recovery emails/phone numbers are outdated or belong to someone else.
- Reused passwords have appeared in another breach.
- Enrolled MFA factors, passkeys, or trusted devices are no longer used.
- High-privilege accounts lack a clear current owner.
- API keys, refresh tokens, or old sessions remain valid despite user inactivity.
- Password verifiers were created with old algorithms or costs not yet upgraded.

Attackers target long-unused accounts because the chance of the owner noticing is low. If the account holds admin privileges, data access, or system integrations, the impact can exceed that of a regular user account.

### Inactivity is a risk signal, not proof of compromise

Not logging in for 180 days **does not prove** an attacker controls the account. Likewise, logging in yesterday does not prove an account is safe: an attacker could be using a stolen session.

Therefore, combine time since the last **successful interactive authentication**, account type and privilege tier, MFA/passkey status, active sessions/refresh tokens/API credentials, signs of password breaches/resets/anomalous logins, plus contractual and retention obligations.

## 4. Defining what counts as “activity”?

Do not rely on a single `last_seen_at` column without knowing what updates it. Background token refreshes or app syncs can bump the timestamp even when the user abandoned the account.

| Timestamp / signal | What does it measure? | Sufficient alone to decide the user is active? |
| --- | --- | --- |
| `last_interactive_auth_at` | Most recent successful interactive login | Usually a good baseline signal |
| `last_step_up_at` | Most recent MFA/step-up completion | Useful for high-risk actions |
| `last_user_action_at` | Most recent meaningful post-login action | Useful if events are clearly defined |
| `last_token_refresh_at` | Token refresh time | No; may be background jobs |
| `last_api_token_use_at` | API key/access token usage | Must separate machine identities from humans |
| `last_session_seen_at` | Session still observed | Does not prove active human presence |
| `last_password_change_at` | Password change time | Not an activity signal |
| `last_profile_update_at` | Profile update time | Not necessarily authentication activity |
| `last_successful_auth_at` | Successful authentication across methods | Useful, but must distinguish interactive vs. machine |

If policy aims to detect **users who no longer log in**, use `last_interactive_auth_at`. To clean up **unused API keys**, measure `last_api_token_use_at` per key. To govern service accounts, track workload invocations and owner reviews.

Never update `last_interactive_auth_at` on failed logins, background token refreshes, incoming emails, or health-check calls. Otherwise, inactivity data loses meaning.

## 5. Classify accounts before setting thresholds

| Group | Examples | Considerations |
| --- | --- | --- |
| **Regular users** | Personal accounts used daily | Notices, grace period, self-service reactivation |
| **Seasonal users** | Tax, admissions, insurance, travel services | Usage cycles may be quarterly/annual |
| **Employees** | Enterprise accounts | Sync with HR lifecycle, leave, termination |
| **Privileged accounts** | Admins, operators, security owners | Periodic review, step-up, restrict dormant privileges |
| **Service identities** | Workloads, cron jobs, integrations | Never measure by human interaction |
| **Break-glass** | Emergency accounts | Retain per policy, test, and alert on every use |
| **Test accounts** | Demos, sandboxes, temporary users | Short TTL, clear owner, controlled auto-expiry |
| **Legal/retention accounts** | Accounts under data preservation | May block login while retaining records per obligations |

A seasonal account might go 10 months without logging in and remain legitimate. Conversely, an admin account logging in weekly without a current owner is still a risk.

## 6. Designing a risk-based inactivity policy

A policy must define account/tenant/environment scope; activity signals; warning/review/restriction timelines; exceptions; notification channels; reactivation requirements; session revocation scope; retention; auditing; and approvers.

### Illustrative timeline

| Example milestone | Reference action |
| --- | --- |
| 60 days without interactive login | Record on dashboard, verify owner/channel |
| 75 days | Send reminder via verified channel |
| 90 days | Send final warning stating date and how to keep the account |
| 120 days | Transition to dormant or require reactivation per policy |
| 180 days | Special review/disable for approved account cohorts |

**These milestones only illustrate how to structure a policy, not a universal recommendation or standard mandate.** Organizations must choose based on usage cycles, risk levels, legal obligations, account types, and user support capacity.

Never apply the same threshold across service accounts, seasonal accounts, break-glass accounts, and admin accounts. Maintain policy versions, owners, review dates, and time-bound exceptions.

## 7. Inactive account lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Complete verification/onboarding
    Active --> Active: Valid interactive login
    Active --> Dormant: Inactivity threshold reached
    Dormant --> Active: Verified reactivation
    Dormant --> Disabled: Grace period ends / review approved
    Disabled --> Active: Admin or authorized recovery
    Disabled --> DeletionPending: Retention due and eligible
    DeletionPending --> Active: Request canceled per policy
    DeletionPending --> Deleted: Deletion/anonymization complete
    Active --> Locked: Security lock
    Locked --> Active: Lock expires or verified
    Active --> Suspended: Admin/incident decision
    Suspended --> Active: Review and approval
~~~

A sound state model records **state**, **reason**, **changed_at/by**, **policy_version**, and review/recovery metadata. Storing `reason` separately helps login flows return appropriate outcomes without leaking to attackers, while helping support/audits distinguish dormant accounts from investigative locks.

## 8. Detecting dormant accounts with accurate data

Conceptual inventory query:

~~~sql
-- PSEUDOSQL: adapt to actual schema, account types, and policy.
SELECT
    account_id,
    account_type,
    last_interactive_auth_at,
    created_at,
    privilege_tier,
    status
FROM accounts
WHERE status = 'ACTIVE'
  AND account_type = 'HUMAN'
  AND COALESCE(last_interactive_auth_at, created_at) < :inactive_cutoff;
~~~

`COALESCE` handles accounts that have never had an interactive login using their creation date; production needs a **separate onboarding grace period** so new users who have not finished setup are not deactivated prematurely.

An inventory query only identifies **candidates for review**. Before changing state, verify UTC timestamps and login paths; exclude service identities, break-glass, and seasonal accounts; check owners, HR/tenant status, and exceptions; re-read account version/activity inside a transaction/CAS; and emit audit events alongside a session/credential revocation plan.

Periodic schedulers must be **idempotent**: re-running must not spam notifications, increment auth version repeatedly, or emit duplicate state-transition events for the same account.

## 9. Warning before transitioning to dormant or disabled

Advance notifications help users realize their account is nearing restriction and act:

1. **Initial notice:** state reason, last recorded activity milestone, and projected deadline.
2. **Reminder:** send near the end of the grace period via verified channels with frequency limits.
3. **Transition notice:** explain which access is affected, how data is retained, and how to reactivate.
4. **Post-reactivation confirmation:** report security changes via previously registered channels where appropriate.

Messages should include service name, general reason, projected transition date, official domain, verification steps, and support channels. **Never send passwords/verifiers**, never embed long-lived bearer tokens in tracking URLs, never send reset links to a newly changed email from a suspicious session, and never leak account existence via differing responses.

Email is only a notification channel; **it does not by itself prove the reader is the account owner**.

## 10. Logging into a dormant account

~~~mermaid
flowchart TD
    A["Login request"] --> B["Rate limit + resolve account"]
    B --> C["Read state, verifier, and auth_version"]
    C --> D{"Account allowed to attempt auth?"}
    D -->|"No"| E["Generic response; no session issued"]
    D -->|"Yes"| F["Verify using stored scheme/cost"]
    F --> G{"Password correct?"}
    G -->|"No"| H["Reject + appropriate event"]
    G -->|"Yes"| I{"Dormant policy requires reactivation?"}
    I -->|"Yes"| J["Step-up/MFA/owner recovery"]
    I -->|"No"| K["Check account state and credential version"]
    J --> L{"Reactivation valid?"}
    L -->|"No"| M["No session issued; recovery guidance"]
    L -->|"Yes"| K
    K --> N["CAS state/activity + session policy"]
    N --> O["Rehash if needed, only after valid verify"]
    O --> P["Issue session after commit and full auth"]
~~~

**Never issue a session first and check dormant status later.** If policy requires reactivation or step-up, complete it before granting an actionable session.

If an account is **suspended due to a security incident or legal hold**, never auto-reactivate merely because the password matches. Status reasons and reactivation authority must be checked separately.

Login endpoints generally need generic responses for failed authentications to avoid disclosing account existence or specific status. Internal events must still distinguish `invalid_credentials`, `dormant_reactivation_required`, `disabled`, `locked`, `suspended`, and dependency errors.

## 11. Safe reactivation

Reactivation is a **security state transition**, not merely flipping a status column:

1. Verify the user via valid methods: correct password plus MFA/passkey if required by policy.
2. If old factors are unusable, go through designed recovery; do not let support reset without verification.
3. Check for takeover signs, password breaches, recovery-channel changes, and anomalous sessions.
4. Confirm the account still belongs to the tenant/organization and a valid owner.
5. If needed, require a new password and enforce policy/denylist.
6. Update status, auth generation, and activity via transaction/CAS.
7. Revoke old sessions/refresh tokens; evaluate related API keys and grants.
8. Create an audit event and send a security notice via previously registered channels.

If a dormant account returns requesting an email/phone change and immediately uses that new channel to reset the password, an attacker may have seized control before reactivation. Verify through **previously registered channels**, independent factors, or an approved support workflow with a risk-based waiting period.

## 12. Password hashing and legacy credentials on dormant accounts

An account inactive for years may hold a verifier built with legacy bcrypt cost, low PBKDF2 iterations, old scrypt parameters, outdated Argon2id cost, or a format no longer supported by current readers.

When the account returns:

1. Read scheme/version/cost and Unicode rules from the **record**.
2. Confirm format and cost are inside the reader allowlist before running the KDF.
3. Verify using the exact parameters used to create the old verifier.
4. If the password matches and the record needs upgrading, generate a new verifier with the current writer policy and a fresh salt.
5. Update via CAS; do not overwrite a concurrent password reset/change.
6. Complete reactivation/MFA/account-state checks before issuing a session.

**You cannot offline-rehash all dormant accounts from old verifiers alone.** Password KDFs cannot invert plaintexts. If an old reader was retired due to risk or incompatibility, use a verified reset/credential recovery workflow rather than falling back to SHA-256.

Never weaken password verifiers to make it easier for old users to log in or to save resources. If the legacy KDF cost remains in the allowlist, verify per record and upgrade; if no longer accepted, require a secure reset.

## 13. Sessions, refresh tokens, and trusted devices

A user might not log in interactively while **sessions or refresh tokens remain active**. When transitioning an account to dormant/disabled, review all authority-granting credentials:

| Type | What to do on state transition? |
| --- | --- |
| **Web session** | Revoke sessions per account/policy |
| **Refresh token** | Revoke token families or increment auth version |
| **JWT access token** | Understand TTL, introspection, or revocation strategy; self-contained tokens may remain valid until expiry |
| **Remember-me cookie** | Invalidate token/digest and cookie per policy |
| **Trusted device** | Revoke or require re-registration on reactivation |
| **Personal access token (PAT)** | Inventory scope, owner, and usage; revoke when account is disabled |
| **OAuth grant** | Revoke consent/tokens if account or integration is no longer valid |
| **Recovery code** | Invalidate old codes on factor/credential reset per policy |
| **API key** | Handle separately by key owner, scope, and dependencies |

A design may store `auth_version` on the account and embed that version in sessions/tokens. On disablement or credential reset, increment the version; subsequent requests compare against the current version or use an equivalent revocation mechanism.

Offline JWT verification does not automatically learn that the DB changed versions without introspection, denylists, key/session version checks, or short TTLs. **Never claim all access tokens are revoked if the system only deleted refresh tokens while access JWTs remain alive.**

When an account becomes disabled, actively issue revocations with retries and monitoring. Do not wait for the next login to clean up old sessions.

## 14. Service accounts and machine identities differ from human accounts

Service accounts may have no interactive logins: monthly cron jobs, quarter-end accounting integrations, event-driven workloads, backup/DR identities, or seasonal API clients. Disabling these based on `last_interactive_auth_at` can break legitimate services.

Governing service identities requires:

- **Individual/team owner**, purpose, dependent systems, and operational contact.
- Workload identity/short-lived credentials where platform-supported.
- `last_token_use_at` or workload invocation, scope, and audience.
- Periodic permission and owner reviews, not just last-login checks.
- Key/secret rotation and decommissioning plans.
- Separating machine principals from user accounts and blocking interactive login for service accounts.
- Approved operational/maintenance windows for seasonal accounts.

### Break-glass identities

Break-glass accounts are rarely used yet needed for incident recovery. Never auto-delete them for long login inactivity. Keep them in a dedicated workflow with strict access/MFA controls, periodic access checks, alerts on every use, and verified owner/secret custody.

## 15. Privileged accounts and departing employees

Dormant admin accounts carry high risk because broad privileges may persist after the owner stops using them. For employees:

- Sync lifecycles from trusted HR/identity provider systems.
- On departure/role change, disable via offboarding workflows—**do not wait for inactivity thresholds**.
- Revoke sessions, refresh tokens, PATs, OAuth grants, and admin privileges.
- Inventory secondary accounts, local accounts, break-glass access, and service ownership.
- Transfer ownership of service identities; never delete credentials used by active workloads before migrating.
- Review admin groups periodically and require step-up for sensitive actions.

**Inactivity policies do not replace offboarding.** An employee leaving today may have logged in yesterday; the account still must be disabled upon the HR event.

## 16. Password policy, breached passwords, and reactivation

When a user reactivates, the system may require a password change if the verifier uses a disallowed scheme/cost, there is evidence of password exposure, the account suffered compromise/forced reset, the user lost old factors, or policy requires it after a specific incident.

Do not by default **force periodic password changes solely because an account went dormant** without a risk signal or specific requirement. Overly frequent forced changes push users toward predictable or reused passwords. Instead, use long passwords, denylists, MFA/passkeys, and rotate passwords on compromise evidence or risk changes.

If the user is permitted to keep their old password, still verify the KDF record properly. If creating a new password, apply current writer policy, fresh salt, input bounds, and denylists. Never let admins write plaintext or arbitrary hashes directly into the DB.

## 17. Notifications, privacy, and user rights

Login history, activity timestamps, devices, and recovery info can constitute personal data. Inactivity policies should transparently explain what activity counts, warning timelines, expected consequences, and how to correct wrong timestamps. Avoid excessive device/location tracking solely to prove user activity.

Set retention for inactivity events/metadata; support export/deletion per applicable rights and obligations; restrict who can view dormant account lists and status reasons.

Lists of inactive accounts can help attackers find unmonitored targets. Only authorized admin roles should view those lists, with auditing and defined purpose. General dashboards can show aggregate counts rather than emails/usernames.

## 18. Retention and deleting inactive accounts

Never auto-delete an account based solely on one timestamp. Before deletion, evaluate legal/contractual/audit retention obligations, transaction records to preserve, user deletion requests, tenant links, legal holds, fraud investigations, backups/replicas/CDC, and grace-period recovery.

You can **disable login access** while retaining required data under retention rules. Conversely, once deletion is due, erase/anonymize credentials and personal data per policy—do not merely set `status='DELETED'` while verifiers/tokens linger in other tables or copies.

Some systems must keep tombstones or transaction records while purging password verifiers, reset tokens, sessions, and unneeded identifiers. Designs must specify kept vs. deleted fields, backup lifetimes, how to stop restores from resurrecting deleted credentials, and how re-registration with the same email/username is handled.

## 19. Database state transitions and race conditions

Inactivity schedulers can run concurrently with logins. If a job reads a stale `last_interactive_auth_at` and updates state right after a user logs in, an active account can be marked dormant by mistake.

~~~text
T0: Scheduler reads ACTIVE account; last_interactive_auth_at is past cutoff.
T1: User logs in validly; auth service updates last_interactive_auth_at.
T2: Scheduler uses stale snapshot, sets status to DORMANT.
T3: User who just logged in gets deactivated or has session revoked.
~~~

### Using optimistic concurrency / CAS

~~~sql
UPDATE accounts
SET status = 'DORMANT',
    status_reason = 'INACTIVITY',
    status_changed_at = CURRENT_TIMESTAMP,
    auth_version = auth_version + 1,
    row_version = row_version + 1
WHERE account_id = :account_id
  AND status = 'ACTIVE'
  AND row_version = :observed_row_version
  AND last_interactive_auth_at < :inactive_cutoff;
~~~

The application must check affected row count. If 0 rows, the account changed or is no longer eligible; re-read before deciding. For accounts that have never logged in, add a separate condition based on `created_at` and the onboarding grace period.

### Transactions and outbox

Account state transitions typically trigger revocation of sessions, refresh tokens, and API grants. One pattern:

1. Transaction updates state/auth version via CAS.
2. Within the **same transaction**, write an outbox event `account.dormant` or `account.disabled`.
3. Worker delivers events idempotently to session/token services.
4. Consumers revoke by account/auth version and persist results.
5. Metrics/alerts monitor event lag, retries, and revocation failures.

If the outbox has not published or a consumer fails, the account changed state while some tokens may still work; **retry and alert**, never report full success without verification.

## 20. Successful login racing with deactivation

Beyond the scheduler, login must also guard state:

- Read `status`, `auth_version`, and verifier.
- Verify password per record.
- At the final step, recheck state/version inside a transaction or equivalent mechanism.
- Issue a session only if the account remains permitted and auth generation has not changed.
- Update `last_interactive_auth_at` in the same appropriate commit.

If the scheduler marked dormant before login's final commit, login must detect the changed version/state and **refuse to issue a session** until reactivation completes. If login commits first, the scheduler sees the newer timestamp or fails CAS.

**Never rely on application-server timing order** to resolve races. Use versions/locks/transactions and authoritative DB state.

## 21. Alerts and telemetry for inactive accounts

| Event | Purpose |
| --- | --- |
| `account.inactivity.warning_sent` | Track sent warnings |
| `account.dormant_marked` | Record transition to dormant |
| `account.disabled` | Record disablement |
| `account.reactivation_started` | Reactivation flow started |
| `account.reactivated` | Verification and reactivation completed |
| `account.reactivation_denied` | Denied per policy |
| `account.session_revocation_requested` | Session revocation initiated |
| `account.session_revocation_completed` | Revocation confirmed |
| `account.credential_rehashed` | Verifier upgraded after valid login |
| `account.password_reset_completed` | Reset completed |
| `account.owner_review_overdue` | Service/admin identity review overdue |

Alert when large volumes of accounts turn dormant/disabled suddenly; scheduler runs with an unapproved policy version; reactivation failures spike; a dormant privileged account logs in/reopens; a dormant account changes recovery factors and creates a session; session revocation fails or outbox backlogs; or a long-unused service account suddenly calls sensitive APIs.

Never record passwords, full verifiers, reset tokens, or session tokens in events. Use controlled account references, event IDs, and status metadata.

## 22. Avoiding account enumeration and notification abuse

Inactivity policies can inadvertently create endpoints letting attackers probe accounts: “check if email is active” forms returning different answers; login returning `ACCOUNT_DORMANT` only for existing emails; reset APIs distinguishing disabled vs. dormant accounts; or notification endpoints revealing whether an email was sent.

Mitigations:

- Use generic public responses for unauthenticated requests.
- Keep detailed reasons in controlled internal telemetry.
- Rate limit by source and pseudonymous identifier.
- Prevent attackers from spamming “inactivity reminders” to victims.
- Never reveal last login dates to unverified callers.
- Reactivation links need purpose, TTL, and replay protection; keep raw tokens out of analytics.

**A dormant account is still potentially sensitive data**; never expose lists or statuses to strangers.

## 23. Illustrative Python: evaluating inactivity candidates

The example below **only classifies accounts for review**; it does not directly disable accounts. It excludes service identities from human policy and uses timezone-aware timestamps. Day counts in the example are illustrative parameters, not production defaults.

~~~python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class AccountType(Enum):
    HUMAN = "human"
    SERVICE = "service"
    BREAK_GLASS = "break_glass"


class AccountState(Enum):
    ACTIVE = "active"
    DORMANT = "dormant"
    DISABLED = "disabled"
    LOCKED = "locked"
    SUSPENDED = "suspended"


@dataclass(frozen=True)
class Account:
    account_id: str
    account_type: AccountType
    state: AccountState
    created_at: datetime
    last_interactive_auth_at: datetime | None
    has_approved_inactivity_exception: bool = False


@dataclass(frozen=True)
class InactivityPolicy:
    warn_after: timedelta
    review_after: timedelta


def require_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(timezone.utc)


def evaluate_inactivity(
    account: Account,
    now: datetime,
    policy: InactivityPolicy,
) -> str:
    now_utc = require_aware_utc(now)
    created = require_aware_utc(account.created_at)

    if account.state is not AccountState.ACTIVE:
        return "no_action_not_active"
    if account.account_type is not AccountType.HUMAN:
        return "manual_service_identity_review"
    if account.has_approved_inactivity_exception:
        return "no_action_approved_exception"

    last_auth = account.last_interactive_auth_at
    reference = (
        require_aware_utc(last_auth) if last_auth is not None else created
    )
    if reference > now_utc:
        return "data_quality_review"

    inactive_for = now_utc - reference
    if inactive_for >= policy.review_after:
        return "deactivation_review_required"
    if inactive_for >= policy.warn_after:
        return "send_inactivity_warning"
    return "active_within_policy"


demo_now = datetime(2026, 11, 29, tzinfo=timezone.utc)
policy = InactivityPolicy(
    warn_after=timedelta(days=75),
    review_after=timedelta(days=120),
)
account = Account(
    account_id="acct-demo-001",
    account_type=AccountType.HUMAN,
    state=AccountState.ACTIVE,
    created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    last_interactive_auth_at=datetime(
        2026, 6, 1, tzinfo=timezone.utc
    ),
)

decision = evaluate_inactivity(account, demo_now, policy)
assert decision == "deactivation_review_required"
~~~

### Limitations of this example

- Does not query a DB, send emails, or **change state**.
- Does not replace exclusions for seasonal accounts, employees on leave, tenants, or legal holds.
- Does not automatically revoke sessions/API keys; those require transactions/outbox and result verification.
- Uses `last_interactive_auth_at`, not background token refreshes, as activity.
- Requires a separate onboarding grace period for accounts that have never logged in.
- Policies and dates are demo data; production requires approval and review.

## 24. Testing inactivity policies and reactivation

| Test group | Case | Expected outcome |
| --- | --- | --- |
| **Boundary** | Just before/after `warn_after` | Transitions to exact warning tier |
| **Review threshold** | Exactly at `review_after` | Queued for review, not auto-deleted |
| **Never logged in** | New account with no interactive login | Onboarding grace period applied |
| **Timezone** | UTC and offset timestamps | Compares same instant, no day drift |
| **Future timestamp** | Last auth in the future | Data-quality alert |
| **Service identity** | No interactive login | Human account policy not applied |
| **Break-glass** | Rarely used account | Not auto-disabled; separate review |
| **Seasonal exception** | Approved exception present | Not deactivated by job |
| **Login race** | Valid login concurrent with inactivity job | CAS/transaction guarantees consistent outcome |
| **Reactivation** | Valid password/MFA | State updates properly, audit recorded |
| **Suspended account** | Valid password while security hold active | Does not auto-re-enable |
| **Legacy KDF** | Dormant account with still-supported old hash | Verified with old metadata, then rehashed if valid |
| **Unsupported verifier** | Retired scheme/cost | Recovery/reset, never downgrade |
| **Session revoke** | Account becomes disabled | Sessions/refresh/API credentials handled per policy |
| **JWT TTL** | Issued self-contained access tokens | Revocation behavior matches actual design |
| **Outbox failure** | Session service temporarily unavailable | Retries, alerts; never claims revocation finished |
| **Notification** | Job re-runs multiple times | No duplicate notification spam |
| **Enumeration** | Existing vs. non-existent email | Public response does not reveal status |
| **Audit** | Admin override/reactivation | Records actor, reason, approval, and timestamp |
| **Deletion** | Retention/legal hold due | Deleted/retained per policy, backups checked |

## 25. Runbook for handling a returning dormant account

1. **Confirm status:** dormant from inactivity, disabled by admin, or suspended from an incident?
2. **Check request origin:** interactive login, SSO, support recovery, or automation?
3. **Verify credential:** is the password KDF record still supported and cost within allowlist?
4. **Verify additional factors:** are MFA/passkey/device or recovery flows still valid?
5. **Assess compromise signs:** breached password, recent recovery-channel change, session replay, strange logins.
6. **Check owner/tenant:** does the account still belong to the org and are current privileges appropriate?
7. **Pick action:** reactivate, reset password, re-enroll MFA, support review, or deny.
8. **Commit state:** CAS/transaction, auth version, and audit event.
9. **Revoke old credentials:** sessions, refresh tokens, PATs/API keys, and trusted devices by scope.
10. **Upgrade verifier:** only after successful password verification; use current salt/cost and CAS.
11. **Notify:** send via verified channels without leaking secrets.
12. **Monitor:** alert on session revocations, new logins, MFA changes, and recovery events.

If DB/KDF/session services fail, **fail closed** on session issuance. Never automatically flip suspended to active, skip MFA, or send recovery tokens over unverified channels.

## 26. Common mistakes

**“No login for 90 days means the account is definitely unneeded.”** False. Seasonal accounts, leaves, or quarterly users may remain valid.

**“A recent `last_seen_at` means the user is active.”** False. Token refreshes, background syncs, or health checks can update that timestamp.

**“Inactive and locked are the same state.”** False. Locked is usually immediate protection; dormant reflects activity level and may need a grace period.

**“Disable every inactive account, including service accounts.”** False. Machine identities have schedules unlike human users.

**“Raising the inactivity threshold is enough to protect accounts.”** No. You also need MFA, session lifecycles, recovery, password KDFs, and alerts.

**“We can rehash dormant passwords from verifiers in the database.”** False. Without plaintext, a valid new verifier cannot be computed.

**“If the old password matches, any account can reactivate.”** False. Security suspensions, legal holds, or offboarding require separate decisions.

**“Deleting an account deletes all credentials.”** Not automatically. Sessions, refresh tokens, API keys, backups, replicas, and CDC have their own lifecycles.

**“Deleting the refresh token immediately invalidates issued JWTs.”** False if self-contained access tokens remain unexpired and resource servers do not check revocation/versions.

**“Inactivity warning emails prove account ownership.”** False. Email is only a notification channel; reactivation still requires verification.

**“Admins can reopen accounts with an ad-hoc SQL query.”** False. Actor, approval, reason, audit, and security-hold checks are required.

**“Daily schedulers can blindly update status.”** False. Concurrent logins may have just updated activity; CAS/transactions are required.

**“Rehash and password change are the same event.”** False. Rehashing preserves the password; change/reset alters the secret and typically affects auth version/sessions.

**“Forcing periodic password changes handles dormant accounts.”** Not by default. Use risk-based policies; rotate on compromise or specific requirements.

## 27. Inactive account implementation checklist

- [ ] Clearly defined inactive/dormant, disabled, locked, suspended, deletion pending, and deleted states.
- [ ] Classified human, seasonal, employee, privileged, service, and break-glass identities.
- [ ] Uses `last_interactive_auth_at` or a defined activity event; not `last_seen_at` alone.
- [ ] Separated interactive logins from token refreshes, background jobs, health checks, and machine API use.
- [ ] Per-cohort inactivity policies with owners, versions, review dates, and time-bound exceptions.
- [ ] Onboarding grace period for accounts that have never logged in.
- [ ] Thresholds chosen from usage cycles, threat models, and obligations—not treating examples as universal standards.
- [ ] Advance warnings via verified channels, rate-limited and phishing-resistant in content.
- [ ] No disclosure of account existence/status through login, reset, or notification endpoints.
- [ ] Reactivation verifies password/factors/owner appropriately; never auto-lifts security suspensions.
- [ ] Verifies passwords using the record's scheme, salt, cost, and Unicode rules.
- [ ] When upgrading KDFs, rehashes only after valid verification, with a fresh salt and current writer policy.
- [ ] Does not batch-rehash dormant records without plaintexts; uses reset when legacy readers are retired.
- [ ] Revokes sessions, refresh tokens, PATs, OAuth grants, trusted devices, and API keys within scope.
- [ ] Accounts for revocation limits and TTLs of self-contained JWT access tokens.
- [ ] Uses transactions/CAS to prevent schedulers from overwriting recent logins.
- [ ] Writes outbox/audit events inside the same transaction; idempotent revocation retries.
- [ ] Separates `verifier_revision` from `auth_version` so rehashing is not confused with password changes.
- [ ] Manages service accounts and break-glass identities with dedicated owner/usage/rotation rules.
- [ ] Syncs offboarding from HR/IdP; never waits for inactivity thresholds on departed employees.
- [ ] Evaluates retention, legal holds, backups, replicas, CDC, and actual credential erasure.
- [ ] Alerts on mass deactivations, privileged dormant logins, reactivation anomalies, and session revoke failures.
- [ ] Tests boundaries, timezones, races, unsupported KDFs, token revocation, enumeration, and notification idempotency.

## 28. Self-check questions

1. **Does an inactive account mean a compromised account?** No. It is a lifecycle signal requiring evaluation.
2. **Why can `last_seen_at` fail to indicate an active user?** Token refreshes or background processes can update it without human interaction.
3. **How does inactive differ from disabled?** Inactive/dormant describes activity; disabled is an access-denial state.
4. **Should human inactivity thresholds apply to service accounts?** Never apply the same human policy; they need owners, workload usage, and separate reviews.
5. **Why are grace periods and warnings needed?** To reduce accidental disablements and give users a chance to verify/recover.
6. **Does a notification email prove the recipient owns the account?** No; reactivation still requires authentication.
7. **Can old hashes of dormant accounts be rehashed without passwords?** A proper new password verifier cannot be derived from a one-way verifier alone.
8. **If an old hash is still in the allowlist, how should login handle it?** Verify under the old metadata, then rehash with current salt/cost after the password matches.
9. **What if the old scheme has been retired?** Use a secure reset/credential recovery flow, never fall back to weak algorithms.
10. **Why must refresh tokens and sessions be revoked on disablement?** They can still grant access even without interactive logins.
11. **Does deleting a refresh token always revoke JWT access tokens immediately?** No; it depends on TTL, introspection, and revocation mechanisms.
12. **Which race between login and an inactivity job does CAS resolve?** Prevents the job from deactivating a recently active account using a stale timestamp.
13. **Why should rehashing be separated from `auth_version`?** Same-password rehashing does not necessarily log out all sessions; password reset/change usually does.
14. **How should dormant admin accounts be handled?** Review owner/privileges, step-up, sessions/tokens, and HR status—not just day counts.
15. **Why not immediately delete an account once the inactivity window expires?** Must consider retention, legal holds, related data, backups, and recovery rights.
16. **If login succeeds while the session service fails, should a temporary session be issued?** Never skip required steps; fail closed and handle the dependency error.
17. **What do recently changed MFA factors or recovery channels signify during reactivation?** Possible takeover; requires independent verification and timeline review.
18. **Should a re-running scheduler send extra warnings and increment auth version repeatedly?** No; jobs must be idempotent and emit events only when a state transition actually succeeds.

**Key takeaway:** Managing **inactive accounts** is risk-based lifecycle and authentication governance. Measure **genuine interactive authentication**, separate humans from service identities, warn before restricting, and verify thoroughly on reactivation. On state transitions, use **transactions/CAS**, audits, and scoped revocation of sessions/tokens/API credentials. For legacy password verifiers, verify strictly under **stored scheme/cost**, then upgrade on valid passwords with a fresh salt; never batch-rehash from old hashes or fall back to weak algorithms. Retention, privacy, offboarding, and recovery must all be treated as part of the same account lifecycle.
