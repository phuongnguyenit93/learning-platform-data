# Stable subject identifier

## 1. Goal: keeping the right subject when information changes

In IAM, a **subject** is the principal that a system needs to identify in order to attach permissions, login sessions, resources, and activity history. A subject can be a user account or a workload identity. This lesson focuses on user accounts; identification principles also apply to service accounts if the system clearly defines their scope.

A **stable subject identifier** is an identifier that remains unchanged for the same subject within a defined scope. Email addresses, display names, authentication methods, and roles can change, but those changes do not turn the account into a different subject.

For example, a learning platform has a user:

```text
subject_id   = 71e8c059-69cd-4b52-a185-efcb08693ed0
display_name = Nguyễn An
email        = an.nguyen@example.com
```

After the user changes their email:

```text
subject_id   = 71e8c059-69cd-4b52-a185-efcb08693ed0
display_name = Nguyễn An
email        = an@example.org
```

Purchased courses, submissions, comments, and audit records remain associated with the same `subject_id`. If the application used email as the owner key, changing the address could make data appear lost or create opportunities for misidentifying the account.

After this lesson, learners should be able to explain the stability and uniqueness scope of an identifier, design mappings from external identities to internal accounts, and distinguish between knowing a subject identifier and having permission to access a resource.

## 2. Subject, account, credentials, and attributes

One person can have multiple independent accounts: a personal account, a corporate account, or an administrative account. Therefore, it is necessary to specify **which account** an identifier identifies, rather than assuming one identifier always represents one person across all systems.

| Component | Question it answers | Example |
| --- | --- | --- |
| Subject identifier | Which subject is this within this scope? | UUID of the internal account |
| Login identifier | What does the user enter to look up the account at login? | Email, username |
| Credential | What does the user prove account control with? | Password, passkey |
| Profile attribute | How does the system describe the subject? | Display name, language |
| Authorization attribute | Where do policies evaluate permission-granting conditions from? | Membership, role, department |
| Session identifier | Which active session is this? | Session ID generated after login |
| External identity key | Which identity does an external provider confirm? | OIDC issuer and subject pair |

An account can change its password multiple times, add a passkey, and then delete an old method. These actions change **how authentication occurs**, not necessarily the subject.

Similarly, an employee who changes departments or has administrative permissions removed is still the same account. Authorization attributes must be updated and re-evaluated; a stable identifier does not automatically keep old permissions valid.

Do not use national ID numbers or HR employee IDs as account keys merely for a sense of "certainty." They belong to different data domains with separate protection requirements and management workflows; embedding them into every URL, log, and foreign key creates unnecessary dependencies.

## 3. Properties needed in the design

An identifier contract should describe at least five things:

1. **Uniqueness scope:** Is the identifier unique within a single application, a single tenant, or the entire identity domain?
2. **Immutability:** Which events are allowed to occur while the identifier stays unchanged?
3. **Non-reassignment:** After an account ends, can the old identifier be reused for another subject?
4. **Issuing authority:** Which component is allowed to generate it, and which components may only reference it?
5. **Comparison rules:** Is comparison case-sensitive, whitespace-sensitive, or sensitive to string representation?

One option for the learning platform is:

```text
Scope:
  subject_id is unique within the platform's account domain.

Issuance:
  the account service issues the identifier upon account creation;
  client applications do not choose an identifier to gain access.

Immutability:
  changing email, name, password, MFA, or role does not change subject_id.

Termination:
  a deleted account does not return subject_id to the pool of available identifiers.

Comparison:
  internal subject_id is handled as a UUID type;
  external identifiers are compared according to the protocol contract.
```

"Stable" is always tied to a specific scope and lifecycle. An internal account identifier does not mean it must match the identifier seen by partners, or match the login identifier from every provider.

Uniqueness and stability are two different requirements. A new random string on every login may be very unlikely to collide, but it is not stable. Conversely, a username that stays unchanged for a long time can still be reassigned after a user leaves an organization.

## 4. Why email and username are usually unsuitable as subject keys

Consider the following scenario:

```text
Day 1:
  Lan uses lan@example.com and owns report R.

Day 30:
  Lan switches to lan.private@example.org.

Day 60:
  the organization assigns lan@example.com to another employee.

Flawed design:
  report.owner = "lan@example.com"

Consequence:
  the new employee may be recognized as the owner of the old report.
```

The problem is **reassignment of an attribute**, not necessarily an email verification bug. The new employee can prove they control the current mailbox in a completely valid way.

Usernames can also be changed to correct spelling, align naming conventions, or support reorganization. Phone numbers can change owners. Display names have no uniqueness requirement to begin with.

In the recommended design, the resource stores:

```text
report.owner_subject_id = 71e8c059-69cd-4b52-a185-efcb08693ed0
```

Email is only a contact attribute and may serve as one way to look up an account in the login flow. Changing an email does not change the ownership key.

What a `verified` email flag proves depends on the verification process. It does not prove by itself that accounts in two systems belong to the same person, nor is it sufficient to automatically merge access permissions.

Do not fix the issue by hashing the email:

```text
subject_id = SHA-256(email)
```

When the email changes, the hash value changes. When the email is reassigned, the hash value repeats. A hash function does not add a lifecycle contract that the input lacks; for a guessable set of emails, it does not provide an anonymity guarantee either.

## 5. Internal identifiers and external identities

When supporting SSO, an application should separate two layers:

```mermaid
flowchart LR
    A["Identity from IdP A"] --> M["Controlled mapping table"]
    B["Identity from IdP B"] --> M
    M --> S["Internal subject_id"]
    S --> P["Profile"]
    S --> T["Per-tenant membership"]
    S --> R["Resources and audit"]
```

The diagram illustrates an application design: multiple login methods can lead to the same account if they have been validly linked. Do not infer that two identical emails automatically justify creating two mapping edges.

In OpenID Connect, the identifier key uses the `(iss, sub)` pair; `sub` is scoped to the issuer and is case-sensitive. Do not use `sub` alone to identify across multiple issuers. [OpenID Connect Core, §2 and §5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Application example:

```text
iss = https://login.alpha.example
sub = 7391

iss = https://login.beta.example
sub = 7391
```

These are two different keys even though the `sub` string is the same. In this lesson's model, they map to two different `subject_id` values unless an account-linking workflow has confirmed another relationship.

Do not construct keys via unstructured concatenation:

```text
issuer + ":" + sub
```

Delimiters can appear inside the components. Use two columns, a two-field key object, or an unambiguous serialization format.

A connection name configured by the application, such as `corporate-sso`, is an operational configuration. It does not replace the trusted issuer during authentication.

## 6. Identification happens only after verifying the identity source

A JSON object containing `iss` and `sub` is not enough to authenticate a user. Anyone can send:

```json
{
  "iss": "https://login.alpha.example",
  "sub": "7391"
}
```

The application only uses the external key after the authentication layer has completed the checks required by the protocol and deployment configuration: trusted issuer, signature, token audience, validity period, and login-flow bindings such as nonce when applicable.

This is the design boundary between **credential verification** and **account lookup**:

```text
Evidence received from browser
    -> authentication layer verifies
    -> confirmed identity
    -> mapping lookup
    -> account state check
    -> tenant and resource permission evaluation
```

Do not take `subject_id` from the request body and treat it as the logged-in user. For an endpoint that edits one's own profile, the actor is taken from the server-established security context. Any account ID sent by the client, if accepted by the endpoint, is only the target of the requested operation and must be authorized separately.

Nor should one assume every access token uses JWT format or use an ID token to call every API. Token types, audiences, and verification rules belong to the authentication system's contract; this lesson illustrates identity handling behind that boundary.

## 7. Illustrative data model

The PostgreSQL example below chooses a globally unique `subject_id` across the application. One subject can belong to multiple tenants. This is a design decision for the example, not a mandatory requirement for every IAM system.

```sql
CREATE TABLE iam_subject (
    subject_id UUID PRIMARY KEY,
    subject_kind TEXT NOT NULL
        CHECK (subject_kind IN ('HUMAN', 'WORKLOAD')),
    lifecycle_state TEXT NOT NULL
        CHECK (lifecycle_state IN ('ACTIVE', 'DISABLED', 'DELETED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    CHECK (
        (lifecycle_state = 'DELETED' AND deleted_at IS NOT NULL)
        OR
        (lifecycle_state <> 'DELETED' AND deleted_at IS NULL)
    )
);

CREATE TABLE subject_profile (
    subject_id UUID PRIMARY KEY
        REFERENCES iam_subject(subject_id),
    display_name TEXT NOT NULL,
    contact_email TEXT
);

CREATE TABLE external_identity (
    issuer TEXT COLLATE "C" NOT NULL,
    external_subject TEXT COLLATE "C" NOT NULL,
    subject_id UUID NOT NULL
        REFERENCES iam_subject(subject_id),
    binding_state TEXT NOT NULL
        CHECK (binding_state IN ('ACTIVE', 'REVOKED')),
    linked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (issuer, external_subject)
);

CREATE TABLE tenant_membership (
    tenant_id UUID NOT NULL,
    subject_id UUID NOT NULL
        REFERENCES iam_subject(subject_id),
    membership_state TEXT NOT NULL
        CHECK (membership_state IN ('ACTIVE', 'SUSPENDED', 'LEFT')),
    PRIMARY KEY (tenant_id, subject_id)
);

CREATE TABLE learning_submission (
    submission_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_subject_id UUID NOT NULL,
    answer_text TEXT NOT NULL,
    FOREIGN KEY (tenant_id, owner_subject_id)
        REFERENCES tenant_membership(tenant_id, subject_id)
);
```

Key points to understand from the model:

- `subject_profile` is separated from core identity so profile changes do not entail key changes.
- One external key has only one mapping row. Do not allow the same `(issuer, external_subject)` to silently point to two accounts.
- `binding_state` allows revoking a login method while preserving mapping history.
- `tenant_membership` represents an account's relationship to a tenant; an account's existence does not mean it is a member of every tenant.
- The submission's foreign key checks that a membership record exists; it **does not check** whether the membership is active or whether the caller has permission. The authorization layer must still evaluate those conditions.

The `"C"` collation in the example preserves exact byte/string comparison for external identifiers. Do not automatically lowercase, trim, URL-decode, or strip trailing slashes from issuers to "clean up data." Such transformations can collapse two distinct keys into one. The authentication layer must match the issuer per the protocol contract; the storage layer must preserve the same comparison semantics.

The example does not enforce uniqueness on `contact_email` because it is only contact information. If a product uses email as a unique login identifier within a tenant, design a dedicated table and workflow for login identifiers, covering verification, status, uniqueness scope, and address changes. Do not use that requirement to replace the account key.

This DDL does not yet include a mechanism to forbid all `DELETE` statements or `subject_id` updates. To enforce immutability operationally, restrict write privileges, provide appropriate administrative APIs, and add database-level protections where needed. A promise implied in a column name does not stop someone with SQL privileges from altering data.

## 8. Identifier issuance: format is a small part of the contract

Identifiers can be sequential numbers, UUIDs, or strings issued by an identity service. What matters most is the generation rule, uniqueness scope, non-reassignment policy, and how all components use the identifier.

UUIDs can be convenient when multiple components need to generate identifiers; choosing a variant requires considering generation and storage characteristics. Even when choosing UUIDs, a uniqueness constraint is still needed. An unguessable format does not replace authorization checks. [RFC 9562, §6.7, §6.9, and §8](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.7).

In a Java example, an internal identifier can be issued with:

```java
UUID subjectId = UUID.randomUUID();
```

`UUID.randomUUID()` generates a version 4 UUID using a cryptographically strong pseudo-random number generator per the Java API contract. [Java SE 17 — UUID.randomUUID()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/UUID.html#randomUUID()).

Do not regenerate the identifier on every login:

```java
// Wrong if executed on every login of an existing account.
UUID currentUserId = UUID.randomUUID();
```

Distinguish between "issuing an identifier when creating an account" and "looking up the identifier when the user returns." A repeat login must retrieve the already-mapped account, not create a new subject just because there is a new session.

Sequential numeric IDs can also be stable if the system manages the lifecycle properly. However, exposing predictable numeric IDs must not become a way to bypass authorization. Conversely, a low probability of guessing a UUID cannot be used to conclude that an endpoint is secure.

## 9. Java example: mapping the right issuer and preserving the account

The following program illustrates only an in-memory identity lookup layer. It uses Java 17 or later with no external libraries. The input values in `main` are illustrative fixtures for identities **already confirmed by the authentication layer**; the program does not verify tokens.

```java
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

public class StableSubjectDemo {

    enum State {
        ACTIVE, DISABLED, DELETED
    }

    record ExternalKey(String issuer, String subject) {
        ExternalKey {
            Objects.requireNonNull(issuer, "issuer");
            Objects.requireNonNull(subject, "subject");

            if (issuer.isBlank() || subject.isBlank()) {
                throw new IllegalArgumentException("Empty identity key");
            }
        }
    }

    record Account(UUID id, State state, String contactEmail) {
        Account {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(state, "state");
        }

        Account withEmail(String email) {
            return new Account(id, state, email);
        }
    }

    record IdentityBinding(UUID subjectId, boolean active) {
    }

    static UUID resolve(
            ExternalKey verifiedIdentity,
            Map<ExternalKey, IdentityBinding> bindings,
            Map<UUID, Account> accounts) {

        IdentityBinding binding = bindings.get(verifiedIdentity);
        if (binding == null || !binding.active()) {
            throw new SecurityException("No active identity binding");
        }

        Account account = accounts.get(binding.subjectId());
        if (account == null || account.state() != State.ACTIVE) {
            throw new SecurityException("Account is not active");
        }

        return account.id();
    }

    public static void main(String[] args) {
        UUID anId = UUID.fromString(
                "71e8c059-69cd-4b52-a185-efcb08693ed0");
        UUID binhId = UUID.fromString(
                "c6edcf59-b76e-4dcc-9e6b-b938056bf211");

        ExternalKey alpha = new ExternalKey(
                "https://login.alpha.example", "7391");
        ExternalKey beta = new ExternalKey(
                "https://login.beta.example", "7391");

        Map<ExternalKey, IdentityBinding> bindings = Map.of(
                alpha, new IdentityBinding(anId, true),
                beta, new IdentityBinding(binhId, true)
        );

        Account an = new Account(
                anId, State.ACTIVE, "an.nguyen@example.com");
        Account renamed = an.withEmail("an@example.org");
        Account binh = new Account(
                binhId, State.ACTIVE, "binh@example.com");

        Map<UUID, Account> accounts = Map.of(
                anId, renamed,
                binhId, binh
        );

        UUID resolvedAlpha = resolve(alpha, bindings, accounts);
        UUID resolvedBeta = resolve(beta, bindings, accounts);

        System.out.println("Email changed, same subject: "
                + an.id().equals(renamed.id()));
        System.out.println("Same sub, different issuers: "
                + !resolvedAlpha.equals(resolvedBeta));
        System.out.println("Alpha resolves to An: "
                + resolvedAlpha.equals(anId));

        Map<UUID, Account> disabledAccounts = Map.of(
                anId, new Account(
                        anId, State.DISABLED, renamed.contactEmail()),
                binhId, binh
        );

        try {
            resolve(alpha, bindings, disabledAccounts);
        } catch (SecurityException expected) {
            System.out.println("Disabled account rejected");
        }
    }
}
```

Expected output:

```text
Email changed, same subject: true
Same sub, different issuers: true
Alpha resolves to An: true
Disabled account rejected
```

`record ExternalKey` keeps the two components separate, so `Map` distinguishes issuers using Java's string comparison rules. The `withEmail` method preserves `id`. The `resolve` method rejects revoked bindings and inactive accounts.

The parameter name `verifiedIdentity` is not a security control: any Java code permitted to call the method can still construct an `ExternalKey`. In real integration, the adapter pulls data from a verified security context; it does not map an arbitrary request body onto this parameter.

The program also does not perform authorization on submissions or tenants. The result of `resolve` answers "which account is being identified"; the next layer still has to answer "is that account allowed to perform this action in this tenant?"

## 10. Stable identifiers in authorization and resource ownership

Suppose An wants to read submission `submission-42`. Identification is part of the decision, but it is not enough.

A rule for reading one's own submission could be:

```text
allow when:
  subject is ACTIVE
  AND subject's membership in the tenant is ACTIVE
  AND the resource's tenant matches the authorized selected tenant
  AND the resource's owner_subject_id equals the actor's subject_id
```

This is only the "owner" branch. An instructor role allowed to read class submissions needs a separate rule tied to the class, tenant, and permitted action.

A data-scoping query pattern:

```sql
SELECT s.submission_id, s.answer_text
FROM learning_submission s
JOIN tenant_membership m
  ON m.tenant_id = s.tenant_id
 AND m.subject_id = s.owner_subject_id
JOIN iam_subject p
  ON p.subject_id = m.subject_id
WHERE s.submission_id = :submission_id
  AND s.tenant_id = :authorized_tenant_id
  AND s.owner_subject_id = :actor_subject_id
  AND m.membership_state = 'ACTIVE'
  AND p.lifecycle_state = 'ACTIVE';
```

`:actor_subject_id` comes from the server-resolved identity. `:authorized_tenant_id` is the tenant verified for the actor and request. Parameterizing queries is necessary for handling SQL input, but it does not turn a client-supplied tenant into an authorized tenant.

If using a subject identifier that is only unique per tenant, the logical key must include the tenant. In that case, omitting `tenant_id` from a cache key, foreign key, or query predicate can cause an account to be confused with an account sharing the same ID in another tenant.

Do not infer roles from how an identifier is named:

```text
admin_001
teacher_002
```

Prefixes may help display resource kinds by internal convention, but permissions must come from authoritative data and policies. Changing a role should not require changing a subject identifier.

## 11. Lifecycle: locking, deleting, and returning

Stability must be explained for specific lifecycle scenarios.

| Event | Handling in the example design | Impact to consider |
| --- | --- | --- |
| Changing name or email | Keep subject, update profile | Do not change ownership keys |
| Changing password or adding passkey | Keep subject | Update credentials and sessions per policy |
| Revoking an SSO binding | Keep subject, mark binding revoked | Disallow login using that binding |
| Disabling an account | Keep subject, transition state | Block access and handle active sessions |
| Leaving a tenant | Keep subject, update membership | Remove permissions belonging to that tenant |
| Deleting an account | End lifecycle, do not reassign old ID to another person | Handle personal data and remaining references |
| Creating a new account after deletion | Issue a new subject | Do not automatically inherit permissions from the old account |
| Recovering an account per workflow | May restore the same subject if policy permits | Verify this is recovery of the old account |

"Creating a new account" must be distinguished from "recovery." Someone returning with an old email is not enough to conclude they have the right to restore a terminated account.

In the SQL model, the `iam_subject` row can act as a tombstone after profile data is processed per retention policy. A minimal tombstone helps protect the non-reassignment rule and preserve referential integrity. Real designs must consider what data still needs to be retained and who can access it.

Not reassigning identifiers does not mean keeping all personal profile data forever. Conversely, deleting profile data does not mean the old identifier may be assigned to someone else. Those two decisions serve different purposes.

For `external_identity`, the example design keeps rows in the `REVOKED` state to prevent automatic re-attachment to a new account. If a mapping needs to change, there must be a dedicated administrative operation with evidence, conflict checks, and an audit trail.

## 12. Account linking and merging

One subject can have multiple bindings after a linking workflow:

```text
(login.alpha.example, alpha-7391) -> subject S
(login.beta.example, beta-8520)   -> subject S
```

The linking workflow should confirm control of both the existing account and the new identity at a level commensurate with risk, verify the new binding is not already attached to another account, and then record the change within a transaction.

Steps an application can perform:

1. Require the user to have a valid session for the target account; require re-authentication if the operation calls for it.
2. Execute the authentication flow with the provider to be linked and bind the result to the initial linking request.
3. Check organizational rules: is this provider allowed to link to that account type or tenant?
4. Create the binding if it does not exist; if it already points to this same account, handle it as a valid idempotent outcome.
5. If the binding points to a different subject, report a conflict and route to a designed duplicate-account resolution workflow.
6. Write an audit record of the actor, target account, linking source, and outcome; send notifications per product policy.

Do not overwrite a binding belonging to another account with a convenient statement like:

```sql
-- Dangerous in an automatic account-linking flow.
ON CONFLICT (issuer, external_subject)
DO UPDATE SET subject_id = EXCLUDED.subject_id;
```

That statement can turn an identity conflict into a transfer of login access. In a creation flow, conflicts must be re-read and checked; do not default to "last write wins."

Two first-time login requests can also run concurrently. The transaction that creates the subject and binding must handle uniqueness constraints: one transaction wins, and the other rolls back the extra creation and reads the valid binding. Do not let each request create a different account and arbitrarily pick one.

**Merging two accounts** is more complex than linking a login method. It requires deciding which account continues to exist, which resources migrate, how conflicting permissions are handled, and preserving history of the terminated account. Do not rewrite past logs to make it look as though two accounts were never independent.

## 13. Identity provider migration and provisioning integration

When changing IdPs, external subjects may change. The system should preserve internal accounts with an evidence-backed migration plan:

```text
Before:
  binding from old IdP -> internal subject S

During migration:
  verify and add binding from new IdP -> S

After:
  confirm new logins work;
  revoke old binding according to plan.
```

Do not assume matching emails are enough to create new mapping rows for all accounts. An authoritative matching source, uniqueness checks, handling of duplicate accounts, exceptions, and a rollback path when migration fails are required.

Changing the issuer hostname or path must also be treated as a change in the identity contract, not just editing a URL in the database. Do not run a bulk `replace` on issuer values to make old and new keys look identical.

In SCIM, `id` assigned by the service provider is stable and not reassigned; `externalId` is managed by the provisioning client. The two fields have different roles. [RFC 7643, §3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

From that distinction, integration designs should explicitly store the provisioning source and the identifier that source uses for correlation. Do not assume by default that SCIM `id`, HR employee ID, OIDC `sub`, and internal `subject_id` are the same value. Aligning them requires an explicit contract and verification across creation, update, disable, and recovery lifecycles.

## 14. Privacy and identifier disclosure scope

Stable identifiers help link data to the right person, but they can also allow parties to correlate activity history if the same identifier is widely exposed.

OIDC has `public` and `pairwise` subject types. Pairwise supports separating identifiers by sector, so clients in the same sector can receive the same identifier. [OpenID Connect Core, §8 and §8.1](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

For this lesson's application design, the takeaway is that a global internal subject does not need to be sent to every partner. A partner-scoped exposed identifier layer can be maintained with a controlled mapping back to the internal subject.

However, changing `client_id`, sector, or IdP configuration must be evaluated for identification impact. If a binding changes, it must be handled via a migration workflow; do not automatically merge identities based on email to "fix" the disruption.

A random identifier that does not contain a person's name can still be linked to personal data when the organization holds a mapping table. Replacing names with IDs alone is not enough to conclude data is anonymous.

For operational logs, the internal identifier needed for tracing can be recorded with restricted reader access. Do not put entire tokens, credentials, or all profile attributes into logs just to identify the subject. In metrics, using a subject identifier as a label on every event can also cause high-cardinality time-series explosion.

## 15. Sessions, caching, and auditing

One subject can have multiple concurrent sessions. Each login creating a new session should not create a new subject; conversely, disabling an account must not be bypassed by a cache that only remembers "subject existed."

Separation example:

```text
subject_id     = S
session_id     = session on browser A
session_id     = session on phone B
membership     = S belongs to tenant T with current state
credential     = one or more authentication methods of S
```

If the system caches the mapping `(issuer, sub) -> S`, it must define how the cache detects revoked bindings. If caching authorization decisions, it must account for tenant, action, resource, policy version, and mutable state. Having a stable subject identifier alone does not keep old decisions valid.

Status checks can use current-data queries, cache invalidation, or a designed token and revocation strategy. Which option is chosen must align with the desired enforcement latency when locking accounts or removing permissions.

An illustrative audit record:

```json
{
  "eventType": "SUBMISSION_READ",
  "actorSubjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
  "tenantId": "b2f1f4b1-c648-4fc6-8a09-0c774a2b518f",
  "resourceType": "LEARNING_SUBMISSION",
  "resourceId": "submission-42",
  "decision": "ALLOW",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

This is an example event structure, not a real access log. Real systems also need a correlation ID and appropriate policy context to explain the decision.

When an admin acts on behalf of a user, separate the actual actor and the affected subject. If all actions record the assisted user as the actor, history will obscure who actually made the change.

## 16. Common design mistakes

| Error-prone design | Problem | Handling in the recommended model |
| --- | --- | --- |
| Storing email as resource owner | Email changes or is reassigned | Store a stable subject key |
| Using `sub` alone across multiple IdPs | Collisions across issuers | Use structured key `(issuer, sub)` |
| Lowercasing all external identifiers | Loses key distinction | Follow protocol-contract comparison rules |
| Generating a new subject on every login | Account and data fragmentation | Look up binding before creation flow |
| Auto-linking on matching email | Misidentification or account takeover | Use verified linking and conflict handling |
| Accepting subject from client as actor | Request identity spoofing | Derive actor from security context |
| Skipping permission checks due to unguessable UUIDs | Leaking ID exposes resource | Check action, tenant, and relationship |
| Caching permissions by subject only | Ignores tenant and permission changes | Key cache by full decision context |
| Deleting and reassigning ID to a new person | Attaches old data and history wrongly | Never reuse identifiers |
| Forcing all IDs to the same string | Confuses issuing domains and lifecycles | Maintain mappings with clear provenance |

## 17. Practice scenarios

### Scenario A: email change

A person changes `mai@company.example` to `mai@example.org`. The course purchases table still stores `buyer_subject_id = S1`.

**Expected outcome:** the same account can still read its valid purchase history. The email-change workflow updates the attribute and verifies the address per policy; it does not create a new subject or rewrite foreign keys across all transactions.

### Scenario B: email reassignment

After account S1 terminates, the organization assigns the old email address to someone else. The new person signs in via an IdP with a new external key.

**Expected outcome:** do not automatically inherit S1's permissions. If creating a new account, assign S2. Any account recovery or data transfer must go through a dedicated workflow; controlling the current mailbox does not by itself prove authority over the old account.

### Scenario C: two issuers return the same subject

```text
https://idp-one.example, sub = 900
https://idp-two.example, sub = 900
```

**Expected outcome:** look up two distinct keys. A record storing only `external_subject = 900` is insufficient as a key in this environment.

### Scenario D: user leaves a tenant

Subject S1 remains active in tenant A but has left tenant B.

**Expected outcome:** S1 cannot use global account status to continue accessing B. Membership and permissions in the resource's tenant must be evaluated, even if the token or session was created before departure.

### Scenario E: conflicting link

A user signed into account S1 wants to link an external identity that currently points to S2.

**Expected outcome:** report a controlled conflict. Do not overwrite the binding target to S1. If the product supports merging, run a separately verified and audited merge workflow.

### Scenario F: account disabled while identifier stays unchanged

An account with an active login session is transitioned to `DISABLED`.

**Expected outcome:** the identifier still identifies the right account in history, while subsequent requests are subject to designed state checks and revocation mechanisms. Identifier stability is not a reason to maintain access.

## 18. Key takeaways for application

A good subject identifier enables the entire system to refer to the exact same principal even as profile data, authentication methods, and permissions change. The contract for scope and lifecycle matters more than picking a string that looks like an identifier.

When designing an IAM feature, clearly specify where identifiers are issued, where evidence is verified, where accounts are mapped, and where permissions are decided. Resources reference stable subjects; external identities are namespaced; attributes can change; account linking requires evidence; locking and deleting accounts must take effect on current access.

The SQL models, Java programs, and scenarios in this lesson are design examples to practice separating responsibilities. When implementing in a real system, specify provisioning workflows, data immutability protections, concurrency handling, and state updates according to product requirements.
