# Just-in-time provisioning

## 1. Creating accounts when users actually need to sign in

Just-in-time provisioning, commonly abbreviated as JIT provisioning, is a pattern that creates a local account or profile in a target system the first time a user goes through an accepted authentication flow. An application does not necessarily need pre-existing directory accounts for everyone before they use the service.

For example, Lan already holds a corporate account at an identity provider (IdP), but has never used the learning portal. The first time Lan signs in via SSO, the learning portal verifies the identity transaction, checks usage eligibility, and creates a local profile linked to Lan's federated identity. On subsequent logins, the application looks up that profile rather than creating a new user.

NIST SP 800-63C-4 describes JIT among relying party (RP) provisioning models: the RP account is created or resolved from the federation transaction and bound to the corresponding federated identifier. The RP account must be provisioned before establishing an authenticated session at the RP under the chosen model. [Source: NIST SP 800-63C-4 — Provisioning Models](https://pages.nist.gov/800-63-4/sp800-63c.html).

JIT is a way to manage *when* accounts are created. It does not by itself prove the user may enter every tenant, hold administrative roles, or be restored after suspension.

After this lesson, learners should be able to:

- Distinguish authentication, SSO, provisioning, and authorization.
- Explain the first-login account creation flow and handling of pre-existing accounts.
- Choose stable identity correlation keys instead of emails or display names.
- Define attribute mapping and per-tenant account creation permissions.
- Handle retries, concurrent logins, and post-provisioning side effects.
- Prevent JIT from accidentally re-creating or re-enabling deprovisioned accounts.
- Understand why JIT must be paired with lifecycle management outside login time.

The schemas, states, and application policies below are illustrative designs, not default configurations of a specific product.

## 2. Distinguishing four activities around the first login

| Activity | Primary question | Example outcome |
| --- | --- | --- |
| Authentication | Who is signing in according to a trusted mechanism? | Verified federated identity |
| Federation/SSO | How does the app receive and validate IdP assertions? | A valid login transaction for the right RP |
| Provisioning | Does the app have the required profile and account relationship? | Create local user, binding, or membership |
| Authorization | Which actions may the subject perform on which resources? | Allowed to read courses, not yet tenant admin |

SSO can succeed at the protocol layer while the application still refuses to create an account because the tenant disallows JIT or the user is not permitted to use it. Conversely, an account pre-created via SCIM does not mean that person has authenticated in a current session.

A secure JIT flow must keep these steps distinct. Never treat receiving a signed assertion from an arbitrary IdP as sufficient condition to create a privileged account.

### JIT provisioning vs. JIT access

JIT access usually refers to activating short-lived permissions on demand, such as approved administrative access. JIT provisioning in this lesson refers to creating or setting up an account profile when needed for use.

You can deploy JIT provisioning without granting any special privileges. You can also have long-existing accounts whose privileges activate only under a JIT access model. Do not use the same "JIT" term to merge both processes into an automatic privilege-elevation step.

## 3. Comparing JIT with other account-provisioning approaches

| Approach | When does the target account appear? | Advantages in the example | Points requiring governance |
| --- | --- | --- | --- |
| Manual creation | Admin creates beforehand | Direct review step | Slow and error-prone at scale |
| Batch import | Pre-login, on a schedule | Bulk account preparation | Latency, change handling, and import errors |
| Provisioning API or SCIM | Event-driven or scheduled cycles | Supports lifecycle independent of login | Connectors, mapping, correlation, and reconciliation |
| JIT | During the first accepted login flow | Creates profiles only for active users | First-login latency, race conditions, and deprovisioning |
| Ephemeral provisioning | Per session or transaction, without retaining the same long-lived profile | Reduces persistent state if business fits | Account semantics and links must follow contract |

JIT does not mean "no governance." Enabling JIT on a connection decides who can cause accounts to materialize in the application. You must define the IdP source, eligible population, target tenant, and mandatory attributes.

A product may support toggling JIT, updating attributes on login, or separate directory sync. For example, Clerk documentation describes JIT for SAML and distinguishes it from identity synchronization that does not wait for login events. That reflects that product's capability, not a rule that all platforms share the same defaults. [Source: Clerk — JIT Provisioning during SAML SSO](https://clerk.com/docs/guides/configure/auth-strategies/enterprise-connections/jit-provisioning).

## 4. Full JIT flow inside an application

```mermaid
flowchart TD
    A[User initiates sign-in] --> B[Verify transaction with configured IdP]
    B --> C[Check tenant, connection, and app eligibility]
    C --> D[Look up binding via stable identifier]
    D --> E{Linked account exists?}
    E -->|Yes| F[Check lifecycle and update permitted attributes]
    E -->|No| G[Check JIT permission and block post-revocation recreation]
    G --> H[Atomically create account, binding, and access state]
    F --> I[Check session setup conditions and access rights]
    H --> I
    I --> J[Issue session if eligible]
    H --> K[Outbox or audit for post-commit tasks]
```

The diagram has no "if not found, always create" branch. An authenticated identity may still be ineligible for account creation. Similarly, the existing-account branch must check local state rather than merely updating and letting the user in.

### 4.1. Verify the transaction before trusting attributes

For OIDC or SAML, use suitable libraries and proper trust-relationship configurations. Checks on issuer, audience, lifetime, request binding, and replay protection must match the protocol in use.

Never decode a token or parse XML on your own and create users from extracted fields. Syntactically valid data is not a valid authentication result.

An email or domain typed by the user during IdP discovery can help pick a login flow, but is not proof they belong to that enterprise. Tenant authority must be established via configuration and verified transactions.

### 4.2. Check eligibility separately from authentication

Account-creation conditions in the example might include:

```text
connection is configured for the tenant and enabled;
issuer matches the connection;
identity is permitted to use this application;
tenant allows JIT in the corresponding workflow;
no active block or revocation decision exists;
mandatory attributes come from accepted sources;
necessary business conditions are satisfied.
```

If the application has invitations, seat licenses, or audience restrictions, JIT must obey them. Do not create access simply because a user can authenticate against a large organization's IdP.

### 4.3. Create the profile first, grant permissions per policy

An application can create the account in a state awaiting permissions or onboarding completion. Creating a user row need not grant immediate access to business screens.

If policy permits automatic baseline access, that permission set must be narrowly defined and tenant-scoped. Rights like administration, viewing sensitive data, or managing members should never become defaults just to make first sign-in smoother.

## 5. Correlation: linking the right identity to the right account

### 5.1. Maintain a stable binding key

For OIDC, the ID Token's `iss` and `sub` pair is the stable identifier RPs can rely on under the specification's semantics; email or `preferred_username` is not guaranteed as a unique substitute key. [Source: OpenID Connect Core, section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

In a multi-tenant application, an internal binding key might be:

```text
tenantId + connectionId + issuer + subject
```

Scope components must follow the real account design. The example above isolates accounts within a tenant; systems with one global principal and multiple tenant memberships may model it differently. What must be preserved are namespaces and trust boundaries.

For SAML, agree on an appropriate stable identifier between IdP and SP. Do not use a transient session-only identifier as a key to create long-lived accounts. Semantics of `NameID` or identifying attributes belong in the integration contract.

### 5.2. Email is a contact attribute, not proof for account linking

Two identity providers can issue the same email for two distinct identities. Emails can also change or be recycled over a source's lifecycle.

A dangerous mistake:

```text
Receive email from new IdP.
Look up local user with matching email.
Auto-attach new IdP to that local user.
Allow sign-in into the already-privileged account.
```

That flow performs unintended account linking. Even when an email is marked verified by the source, an explicit linking policy across sources and accounts is still needed. Do not treat a matching email string as sufficient proof to inherit another account's permissions.

If manually created pre-existing accounts exist, implement a governed migration, account resolution, or linking workflow. When identity cannot be established reliably, pause in an action-required state rather than guessing by name.

### 5.3. JIT and SCIM must agree on correlation

A user may have been pre-created by SCIM, yet first SSO login sends a different identifier than the key the app stored. JIT misses the binding and creates a second user, producing duplicate profiles or failing on unique username collisions.

Align correlation fields across provisioning and authentication sources. An integration's `externalId`, SAML `NameID`, and OIDC `sub` do not automatically equal or substitute for each other without an explicit mapping.

Correlation decisions must be tested with pre-existing users, email changes, multiple tenants, and IdP migrations—not solely with brand-new users in an empty environment.

## 6. Attribute mapping and authoritative sources

### 6.1. Update only fields the source is authorized to manage

JIT may use verified claims to populate profiles. However, never map the raw payload wholesale onto the user entity.

| Local field | Source in the example | Behavior on subsequent logins |
| --- | --- | --- |
| Issuer/subject binding | Identity transaction and connection config | Do not change arbitrarily to match a new email |
| Enterprise display name | IdP per approved mapping | Update if the integration owns the field |
| Work email | Configured source | Update per contract; do not auto-link accounts |
| UI preferences | User or application | Do not overwrite just because assertion omits it |
| Local suspension status | Lifecycle governance system | Do not auto-re-enable while IdP still allows login |
| Privileged roles | Entitlement workflow or approved mapping | Never accept arbitrary role names from payload |
| Audit and revocation reasons | Access governance system | Never let external claims overwrite |

An IdP trusted for authentication does not necessarily hold authority to assign every role or override every local restriction. Trust scope must be defined per claim type.

### 6.2. Missing attributes carry no single default meaning across all fields

If an optional field is omitted, the app may preserve the local value per contract. If memberships represent a complete set from an authoritative source, an old membership absent from the new set may mean removal. These two situations differ.

Do not apply one blanket rule like "missing field deletes everything" or "missing field keeps all old permissions" to all data. Know whether the payload is exhaustive, who owns each field, and whether updates are merge or replace.

### 6.3. Do not accumulate roles across logins

Logic that merely unions new roles into old roles lets role-changers keep prior access. If an IdP is designated to manage an assignment set, sync logic must handle removals within that source's exact scope.

Conversely, do not delete valid local roles granted by another workflow merely because they do not appear in the assertion. Provenance and management scope distinguish grant paths.

JIT updates at login time also provide no continuous guarantee between logins. Permission changes in between require mechanisms matching the application's requirements.

## 7. Idempotency, transactions, and concurrent logins

### 7.1. A user can submit multiple first-login requests simultaneously

Two browser tabs or a retry can concurrently hit the "user not found" branch:

```text
Request A: finds no binding for Lan.
Request B: finds no binding for Lan.
Request A: creates local user U1.
Request B: creates local user U2.
```

Checking before inserting without a write-time constraint allows both to succeed. Caches or lagging read replicas heighten this risk.

### 7.2. Unique constraints on bindings

A minimal SQL schema for a single-tenant-per-user model:

```sql
CREATE TABLE app_user (
    user_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    lifecycle VARCHAR(32) NOT NULL,
    display_name VARCHAR(200),
    UNIQUE (user_id, tenant_id)
);

CREATE TABLE federated_identity (
    tenant_id UUID NOT NULL,
    connection_id VARCHAR(100) NOT NULL,
    issuer VARCHAR(500) NOT NULL,
    subject VARCHAR(500) NOT NULL,
    user_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, connection_id, issuer, subject),
    FOREIGN KEY (user_id, tenant_id)
        REFERENCES app_user (user_id, tenant_id)
);
```

This is illustrative DDL, not a drop-in migration. Data types, lengths, collations, and identifier comparisons must match the source's contract; never arbitrarily lowercase or truncate `issuer`/`subject` strings to fit a column.

The unique constraint prevents one external key from creating two bindings in the same scope. The tenant-scoped foreign key in the example prevents linking a tenant A binding to a tenant B user.

Creating the user and binding must sit inside an appropriate transaction. If inserting the binding hits a conflict, the transaction creating the extra user must roll back or handle per design, then re-read the winning binding and check its lifecycle. Never swallow all database errors and treat provisioning as succeeded.

### 7.3. Side effects should not run repeatedly by accident

Welcome emails, license assignments, workspace creation, or external role grants can fire twice if triggered directly inside every login callback. Decide which operations must be atomic in the store, which go through an outbox, and which require separate idempotency keys.

For example, write user, binding, and account-creation event in the same transaction; a worker processes events post-commit. An outbox reduces event loss between database and queue, though consumers must still handle retries and duplicate deliveries.

Do not issue an application session granting usage before the account and required access state are successfully persisted. If only a pending-access profile was created, the flow outcome must reflect that state.

## 8. JIT must not reverse deprovisioning

### 8.1. Unintended re-creation flow

```text
T0: Application removes Lan's account upon access termination.
T1: IdP or a federation path still lets Lan authenticate.
T2: JIT finds no local user.
T3: JIT creates a new user and re-grants default permissions.
```

If a system simply deletes the user row without retaining or recognizing a block decision, JIT can bypass deprovisioning.

Remedies depend on the data model: retain binding lifecycle state, store a block decision keyed by external identity, or query an authoritative eligibility source before creating. Blocking metadata must be protected and have its own lifecycle; keeping full personal profiles is not strictly required just to remember the block decision.

### 8.2. Pre-existing accounts must not auto-re-enable

If a local account is `SUSPENDED` or `DEPROVISIONED`, a successful SSO login must not transition its state to `ACTIVE`. Re-activation requires an explicit workflow and conditions.

Returning employees must also follow rehire policy: whether to retain old accounts, restore data, and which permissions require re-review. Never automatically restore all previous roles merely because email or employee ID matches.

### 8.3. Races between JIT and revocation events

A JIT request may check eligibility right before a deprovisioning event arrives. When it writes moments later, it must not overwrite the newer revocation decision.

Establish consistent rules for lifecycle, versions or security epochs, and write paths. One single-store approach has JIT and deprovisioning lock the same coordination key per external identity, re-read current state inside the transaction, and forbid the JIT path from overwriting terminal states.

Locking a non-existent row does not automatically provide mutual exclusion across every database. Adapters may need a guard row with a unique key or appropriate synchronization. When JIT and deprovisioning span two separate systems, local transactions do not create global atomicity; define windows and protocols accordingly.

## 9. Java example: planning JIT before writing

### 9.1. Scope of the example

This Java 17+ example illustrates decision logic after the federation layer has verified the transaction. It does not validate JWTs or SAML, execute transactions, or issue login sessions.

Design choices:

- Only connections and issuers configured for the tenant are accepted.
- Eligibility must match the identity key and lie within the validity window supplied by the managed source.
- Blocked accounts cannot be restored by JIT.
- New users are created in a pending-access state without default admin roles.
- Only display name enters the profile plan; no email-based auto-linking.

### 9.2. Data types

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

record ExternalIdentityKey(
        UUID tenantId,
        String connectionId,
        String issuer,
        String subject) {
    ExternalIdentityKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(connectionId);
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(subject);
        if (connectionId.isBlank() || issuer.isBlank() || subject.isBlank()) {
            throw new IllegalArgumentException("Missing external identity");
        }
    }
}

record VerifiedLogin(ExternalIdentityKey key, Optional<String> displayName) {
    VerifiedLogin {
        Objects.requireNonNull(key);
        Objects.requireNonNull(displayName);
    }
}

record JitConnection(
        UUID tenantId,
        String connectionId,
        String issuer,
        boolean creationEnabled) {
}

record Eligibility(
        ExternalIdentityKey key,
        boolean appAccessPermitted,
        Instant confirmedAt,
        Instant validUntil) {
    Eligibility {
        Objects.requireNonNull(key);
        Objects.requireNonNull(confirmedAt);
        Objects.requireNonNull(validUntil);
        if (!validUntil.isAfter(confirmedAt)) {
            throw new IllegalArgumentException("Invalid eligibility interval");
        }
    }
}

enum LocalState {
    PENDING_ACCESS,
    ACTIVE,
    SUSPENDED,
    DEPROVISIONED
}

record LocalBinding(UUID userId, ExternalIdentityKey key, LocalState state) {
    LocalBinding {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(key);
        Objects.requireNonNull(state);
    }
}

enum JitOutcome {
    DENY,
    RETRY_REQUIRED,
    CREATE_PENDING_ACCESS,
    WAIT_FOR_ACCESS,
    USE_ACTIVE_ACCOUNT
}

record JitPlan(JitOutcome outcome, Map<String, String> managedProfile) {
    JitPlan {
        Objects.requireNonNull(outcome);
        managedProfile = Map.copyOf(managedProfile);
    }
}
```

The name `VerifiedLogin` expresses an input contract, not a guarantee enforced by Java itself. If a controller binds client JSON directly into this record, the flow already violated the assumption before the planner ran.

`JitConnection` comes from server configuration; `Eligibility` comes from a managed source. Timestamps must never come from client clocks. Missing or unconfirmed eligibility must be handled distinctly from confirmed denial.

### 9.3. Planner separating account creation from access rights

```java
final class JitPlanner {
    JitPlan plan(
            VerifiedLogin login,
            JitConnection connection,
            Eligibility eligibility,
            Optional<LocalBinding> existing,
            boolean recreationBlocked,
            Instant now) {
        Objects.requireNonNull(login);
        Objects.requireNonNull(connection);
        Objects.requireNonNull(existing);
        Objects.requireNonNull(now);

        ExternalIdentityKey key = login.key();
        boolean trustedContext = key.tenantId().equals(connection.tenantId())
                && key.connectionId().equals(connection.connectionId())
                && key.issuer().equals(connection.issuer());
        if (!trustedContext) {
            return result(JitOutcome.DENY);
        }

        if (eligibility == null
                || !key.equals(eligibility.key())
                || eligibility.confirmedAt().isAfter(now)
                || !now.isBefore(eligibility.validUntil())) {
            return result(JitOutcome.RETRY_REQUIRED);
        }
        if (!eligibility.appAccessPermitted() || recreationBlocked) {
            return result(JitOutcome.DENY);
        }

        if (existing.isPresent()) {
            LocalBinding binding = existing.get();
            if (!key.equals(binding.key())) {
                return result(JitOutcome.DENY);
            }
            return switch (binding.state()) {
                case ACTIVE -> result(JitOutcome.USE_ACTIVE_ACCOUNT);
                case PENDING_ACCESS -> result(JitOutcome.WAIT_FOR_ACCESS);
                case SUSPENDED, DEPROVISIONED -> result(JitOutcome.DENY);
            };
        }

        if (!connection.creationEnabled()) {
            return result(JitOutcome.DENY);
        }

        Map<String, String> profile = login.displayName()
                .filter(value -> !value.isBlank())
                .map(value -> Map.of("displayName", value))
                .orElseGet(Map::of);
        return new JitPlan(JitOutcome.CREATE_PENDING_ACCESS, profile);
    }

    private JitPlan result(JitOutcome outcome) {
        return new JitPlan(outcome, Map.of());
    }
}
```

In the example, `creationEnabled=false` stops creating new accounts without automatically blocking existing users. Disabling an entire connection is a separate policy that should be checked earlier or added to configuration.

`recreationBlocked` must reflect a managed decision for the exact identity key and be sufficiently fresh. Never let clients supply this boolean or rely on stale caches without evaluating revocation requests.

`USE_ACTIVE_ACCOUNT` only permits proceeding to appropriate session checks and setup. It does not return roles, issue tokens, or prove all business actions are allowed. `CREATE_PENDING_ACCESS` is stricter: the new account cannot be used like an already-authorized account.

The example does not update profiles for existing accounts. If an integration requires login-time updates, add planning for source-owned fields and appropriate version checks—never serialize the whole assertion onto the entity.

### 9.4. Applying the plan requires transactions and re-checks

An application flow might be:

```text
verify federation and load managed conditions
    -> begin local transaction
    -> read latest binding state and block decisions as needed
    -> compute or re-verify plan
    -> create user + binding + access state + outbox when allowed
    -> commit
    -> continue session flow or show pending-access screen
```

A plan computed before the transaction may already be stale when applied. Lifecycle and uniqueness guards must sit at the actual write site. On conflict, re-read current state and re-evaluate; never turn retries into a path bypassing deprovisioning.

A unique table only prevents duplicate keys; it does not ensure external eligibility sources stayed unchanged. Designs must explicitly state freshness and guarantees of those inputs rather than claiming a local transaction made all of federation atomic.

## 10. First-login experience and partial failures

### 10.1. Do not block login callbacks on long external tasks

First login might require creating workspaces, assigning licenses, or preparing data. Pulling every network call into a long transaction invites timeouts, extended locks, and hard-to-recover states.

Separate prerequisites required before access from tasks that can finish asynchronously. If a mandatory resource is not ready, the account can remain pending with appropriate user messaging. Never report full success when only part of the setup completed.

### 10.2. Errors to distinguish

| Situation | Meaning | Behavior in hypothetical design |
| --- | --- | --- |
| Invalid assertion | Identity not authenticated | Do not provision from that payload |
| Connection disallowed by tenant | Missing trust context | Do not create target tenant account |
| Confirmed ineligible | Not permitted to use app | Deny per policy |
| Eligibility source timeout | Outcome unknown | Do not assume allowed; allow controlled retry |
| Pending account | Profile exists, access unready | Do not grant full permissions |
| Suspended/deprovisioned account | Lifecycle restriction active | Do not re-enable via JIT |
| Unique conflict on same external key | Another request already created binding | Re-read and check current state |
| Post-commit task fails | Account may already exist | Retry task by ID; do not create new user |
| Email collides with another account | Account linking unproven | Do not auto-merge; route to appropriate workflow |

User-facing messages should clarify next steps without leaking tenants, investigation statuses, or other people's account info. Internal reason codes must be clear enough for operations and auditing.

### 10.3. Missing mandatory attributes must not be guessed

Do not fabricate stable IDs from display names when `subject` is missing. Do not pick a default tenant if the authorized tenant cannot be determined. When a field required for correlation or scope is absent, the flow lacks sufficient data to create the right account.

For purely UI display fields, a neutral fallback display value may be used by design. Never let that fallback become an identifier key or a basis for granting access.

## 11. JIT and deprovisioning must operate outside login time

### 11.1. Without logins, JIT has no events to update

If a user leaves the company and stops returning to the app, login-only update mechanisms will never detect the change via the JIT path. Local accounts, personal data, and access contexts may linger.

Therefore, JIT must pair with appropriate lifecycle management: provisioning APIs, SCIM, event signals, status checks, or reconciliation per architecture. NIST notes RPs can accumulate obsolete accounts from IdPs without termination notices, and describes synchronizing state and attributes. [Source: NIST SP 800-63C-4 — Attribute Synchronization and Time-Based Removal](https://pages.nist.gov/800-63-4/sp800-63c.html).

### 11.2. Blocking SSO does not automatically end all old sessions

Someone unable to obtain a new assertion may still hold an RP session or issued access token. Deprovisioning must specify objects to handle: local accounts, memberships, sessions, tokens, API keys, and jobs tied to the event's scope.

Do not claim "that person lost all access" solely because the IdP disabled the account. Evidence is required that enforcement points within the request scope reflect the new state.

### 11.3. JIT and SCIM can complement each other with clear field ownership

One design uses JIT to create profiles when users first arrive, then out-of-band sync to receive updates and revocations. Another requires accounts to be pre-created via SCIM before sign-in, with JIT creation disabled.

SCIM is an API protocol for managing identity resources with dedicated creation and update operations; it does not authenticate login sessions for provisioned users. [Source: RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644.html).

What must be locked down is which source owns which fields and which event wins on contention. Never let JIT updating from a stale assertion overwrite a disabled status just delivered by the lifecycle governance source.

## 12. Protecting permissions and data in JIT

### 12.1. Restricting who can be created

Connection allowlists, tenant constraints, and eligibility limit unintended account creation. Open public-signup apps have different policies from employee-only apps; do not share identical rules across both without explicit decisions.

Service or workload accounts should not be created through user JIT handlers if credential models, owners, and lifecycles differ. Determine principal type before applying policy.

### 12.2. Do not create unnecessary local credentials

If an account uses federation exclusively, do not auto-generate a default password just to populate an entity field. An unintentionally enabled local login path can bypass SSO policies or deprovisioning.

If fallback or recovery login is needed, it must be a purposely designed feature with its own bindings, permissions, and lifecycle. Never use JIT as an excuse to attach backup authenticators implicitly.

### 12.3. Minimize stored attributes

Applications should ingest and store only attributes required for functionality. Do not dump entire assertions, ID tokens, or corporate group lists into profiles or logs solely for debugging convenience.

Creating accounts only upon first use reduces unused target profiles, yet created accounts still require retention, synchronization, and end-of-purpose cleanup. JIT is not itself a data deletion mechanism.

### 12.4. Privileged JIT handlers must be scoped down

JIT handlers often hold write permissions on users or memberships. Grant only privileges needed for the exact operation and scope. Never run a shared handler with system-wide admin privileges just to create basic reader accounts.

Fields like `isAdmin`, `accountState`, `tenantOwner`, or `approvalLimit` require separate authoritative sources and policies. Claims with those names sent by a customer IdP do not automatically carry authority to alter those fields.

## 13. Audit, observability, and reconciliation

Hypothetical account creation event:

```json
{
  "event": "jit_account_created",
  "tenantId": "tenant-a",
  "connectionId": "corp-sso-a",
  "localUserId": "user-example-042",
  "externalIdentityAuditRef": "external-ref-example-17",
  "initialState": "PENDING_ACCESS",
  "mappingVersion": "jit-mapping-example-v3",
  "policyVersion": "jit-policy-example-v5",
  "correlationId": "login-example-501"
}
```

IDs are dummy data. Audit reference IDs can still correlate activity, so restrict access and retention. Do not log secrets or full token contents to explain why JIT created an account.

Events worth distinguishing include:

- Reused an existing binding.
- Created a new pending-access account.
- Denied due to connection or eligibility.
- Blocked recreation due to deprovisioning decision.
- Concurrent creation conflict and readback result.
- External post-commit tasks pending or failed.
- Re-activation via a separate workflow, if permitted.

Metrics such as creation rate, binding collision rate, aging pending accounts, and frequency of JIT hitting revoked accounts help surface bad mappings and operational issues.

Reconciliation can find orphaned bindings, duplicate accounts, lingering permissions, and drift between lifecycle sources and applications. Do not mass-remediate from a timed-out source read or incomplete dataset.

## 14. Common implementation mistakes

| Practice | Potential failure | Better design direction |
| --- | --- | --- |
| Valid assertion always creates a user | Unauthorized outsiders get accounts | Check tenant, assignment, and JIT permissions |
| Look up user by email and auto-link | Account takeover or wrong merge | Stable bindings and dedicated linking workflow |
| Default role is admin to avoid onboarding errors | Unintended privileges | Pending state or narrow policy baseline |
| Check existence only before insert | Two requests create two users | Transactions and scoped unique constraints |
| JIT writes `active=true` on every login | Re-enables suspended accounts | Respect lifecycle and recovery workflows |
| Delete binding without remembering block decision | Re-creates deprovisioned accounts | Block registry or authoritative eligibility |
| Merge roles via union forever | Privilege accumulation across moves | Sync per ownership and full-set semantics |
| Missing payload fields delete all old data | Drops valid configurations or external permissions | Per-field and per-source mapping |
| JIT and SCIM use different keys | Duplicate users or broken logins | Unified correlation and tested migrations |
| Every retry resends emails/licenses | Duplicate side effects | Outbox and business-level idempotency |
| Update only at login time | Misses departed personnel | Lifecycle management outside JIT |
| Issue session before commit | Access context issued for unready account | Confirm persistence and session preconditions before granting access |

## 15. Verifying the JIT flow

| Test case | Outcome to observe |
| --- | --- |
| New user, valid trust and eligibility | Only one account/binding created per policy |
| User with existing binding | Reuses exact account; no new profile created |
| Same email, different issuer/subject | Does not inherit old account's permissions |
| User changes email, external key unchanged | Binding still finds the right account |
| Tenant A sends identity trying to create in B | Does not cross tenant boundary |
| Claim carries admin role outside mapping | No privilege created |
| Two first-login requests run concurrently | No extra users or duplicate license grants outside contract |
| Retry after commit but before response | Result converges on created account |
| Suspended/deprovisioned account | JIT does not auto-re-enable |
| Revocation event arrives between check and write | Lifecycle guard blocks stale overwrite per contract |
| JIT create off, valid account exists | Behaves per existing policy; not inferred from create flag |
| Optional attributes omitted | Does not wipe out-of-scope fields |
| Eligibility source errors | Does not create privileged account from permissive assumption |
| User pre-created by SCIM | SSO locates right binding or routes to governed resolution |
| Post-account-creation task fails | Pending status and retries reflect actual progress |
| Departed user never logs in again | Non-JIT mechanisms still handle lifecycle properly |

Do not check only user row counts. Check bindings, tenants, access states, roles, issued sessions, and side effects. A request that returned an error yet created uncontrolled permissions or licenses still requires remediation.

Concurrency verification must run against real adapters and stores in test environments. Planner unit tests validate decision branches, not that unique constraints, transactions, or event ordering actually hold.

## 16. Applied exercises

### Scenario 1: Same email, different identity provider

Someone signs in from IdP B with an email matching an old admin account from IdP A. The handler attaches them to the old user to avoid duplicates. What decision is being made unintentionally?

**Hint:** this is account linking, not simple provisioning. Separate evidence and linking workflows are required; matching emails do not suffice to inherit permissions.

### Scenario 2: Account deleted, then reappears

An app deletes local accounts upon access termination. The IdP still issues assertions, and JIT re-creates the user on the next login. Which guard is missing and where does it belong?

**Hint:** examine eligibility sources, block-recreation decisions, and how scoped lifecycle metadata is retained. Guards must sit on the actual creation path and coordinate with transactions, not just in the admin UI.

### Scenario 3: User has never used the app, yet needs pre-assigned access

Business operations require admins to assign profiles and prepare data days before the user signs in. Does pure JIT directly satisfy this?

**Hint:** JIT creates profiles on first usage need; pre-provisioning, invitations, or decoupling business objects from login accounts may be required. Choose the flow fitting the need rather than forcing everything into SSO callbacks.

### Scenario 4: Two tabs create two workspaces

A unique constraint kept only one user, yet two callbacks still created two workspaces and sent two emails. Which constraint is missing?

**Hint:** user uniqueness does not make side effects idempotent. Post-commit event control and business keys per task are needed.

### Scenario 5: Old roles never disappear

The handler appends every new role from assertions into local roles. When Lan transfers departments, old roles vanish from assertions yet remain in the app. Which contract needs clarification?

**Hint:** whether group/role data is exhaustive, which assignments the source owns, and whether updates are merge or replace. Remove old permissions strictly within the source's scope without deleting assignments from other workflows.

### Scenario 6: SSO locked, yet application sessions keep running

Operations disabled the account at the IdP assuming JIT would finish the job on next login. Meanwhile, old RP sessions persist. Which handling path is missing?

**Hint:** JIT does not run on every request and is not a session-deprovisioning mechanism. Lifecycle, sessions/tokens, and enforcement points must match defined revocation requirements.

## 17. Questions to answer before enabling JIT

1. Which connections and issuers may create accounts in which tenants?
2. What is the stable correlation key, and does it align with pre-provisioned accounts?
3. Which conditions allow creation, pending-only creation, or denial?
4. Which fields are owned by the IdP, and which by the application or user?
5. Do retries and concurrent logins duplicate accounts or side effects?
6. How are suspended or deprovisioned accounts protected from re-creation and re-activation?
7. When users stop logging in, how does the system receive lifecycle changes?
8. What evidence shows accounts, bindings, permissions, and sessions are in the desired state?

JIT provisioning streamlines bringing users into applications when genuinely needed. That benefit comes with the duty to preserve accurate identity linking, tenant boundaries, and access lifecycles. An authenticated login is an input to controlled provisioning—not an automatic command to re-create accounts or restore old permissions.
