# Unique identifier

## 1. What problem does a unique identifier solve in IAM?

A **unique identifier** is a value enabling a system to distinguish one object from other objects within **a defined identification scope**.

In directories and identity stores, that object can be a user account, group, membership, external identity link, or credential. Not every string that looks like an ID carries the same meaning.

For example:

~~~text
userId = U-81
displayName = Nguyễn An
email = an@example.test
~~~

`userId` answers "which account is this?" Name and email serve other purposes. If email changes, project ownership and operation history must still point to the right account.

In IAM, an ID-linking bug can:

- Bind a signing-in person to someone else's account.
- Transfer old permissions to a new account receiving the same email or username.
- Mix up users across tenants or directories.
- Make audits unable to identify which principal performed an action.
- Restore revoked permissions when data is re-imported.

Therefore, ID design is not just picking a primary key data type. It also encompasses namespace, lifecycle, issuance, modification permissions, and lookup usage.

After this lesson, learners can:

1. Determine an ID's uniqueness scope and distinguish IDs from login names.
2. Explain immutability and non-reassignment in the account lifecycle.
3. Map IDs across directories, IdPs, and applications within the proper namespace.
4. Compare sequential IDs, UUIDs, and data-derived IDs.
5. Design storage constraints, parsing, and conflict handling.
6. Identify cases where a valid ID still does not prove access permission.

## 2. Properties that must not be equated

| Property | Question | Example |
| --- | --- | --- |
| Unique | Can two different objects be issued the same value in the same namespace? | Two accounts do not share `userId` |
| Immutable | Does the ID change when the same object updates its profile? | Changing email does not change `userId` |
| Non-reassignable | Can an old object's ID be handed to a new object? | New account does not reuse a closed ID |
| Opaque | Does the consumer need to interpret internal structure? | Client only stores and sends the ID back |
| Unpredictable | Can outsiders easily guess the next ID? | Random IDs versus sequences |
| Authoritative | Does the value come from a party authorized to issue/confirm it? | Server issues ID per contract |
| Authorized | Is the principal permitted to operate on the identified object? | Having an order ID still requires permission checks |

A sequential ID can be unique and immutable yet predictable. A random string can be unpredictable yet still issued twice if the generator fails. An email unique today can be reassigned to someone else in the future.

One should not use a single word "unique" as a stand-in for all the guarantees above.

In this lesson, the illustrative system chooses a server-issued `localUserId` that is stable across the account lifecycle and never reassigned to another account. This is an internal ID contract, not an assertion about every field returned by an arbitrary provider.

## 3. Unique within which namespace?

### 3.1. A single value alone may be insufficient

Two directories may both have:

~~~text
Directory D-A: userId = 1001
Directory D-B: userId = 1001
~~~

There is no bug if each party only guarantees ID uniqueness within its own directory. When an application consumes data from both, the namespace must be preserved:

~~~text
(D-A, 1001)
(D-B, 1001)
~~~

Similarly, member code `42` can exist across multiple tenants. Depending on the contract, the key may be:

~~~text
(tenantId, localMemberId)
~~~

If internal IDs are already application-wide unique, the tenant does not necessarily need to be in the key to distinguish accounts. Yet tenant can still be a mandatory condition in access policies.

### 3.2. Scope by object type

`userId = X` and `groupId = X` are not necessarily a collision if the two types use different namespaces. However, a cache using only key `X` can confuse the two objects.

Reference keys can be represented by:

~~~text
resourceType + namespace + resourceId
~~~

Or use separate data types in code, such as `UserId` and `GroupId`.

A prefix like `usr_` or `grp_` aids format recognition. It does not by itself prove the caller is allowed to access that resource type.

### 3.3. Environment and issuing-source scope

An ID from a staging environment is not automatically accepted in production. Two systems replicating data may carry identical IDs while belonging to different trust domains.

When receiving an ID from outside, one must know:

~~~text
Who is the issuer?
What is that issuer's uniqueness scope?
Which object type does the ID belong to?
In which environment is the ID used?
What are the comparison and lifecycle contracts?
~~~

A syntactically valid UUID string does not answer these questions.

## 4. Stable identifiers differ from mutable aliases

### 4.1. Email and username

Email can change when a user changes names, switches domains, or changes organizations. Username can be changed per product workflow or reassigned after an old account closes.

A dangerous flow:

~~~text
1. Alice has email an@example.test and owns resource R.
2. Alice leaves the organization; old account is closed.
3. Bob is reassigned an@example.test.
4. Application finds R's owner by email only.
5. Bob is mistakenly identified as the old principal.
~~~

If R references Alice's stable `localUserId`, reassigning the email does not automatically transfer R to Bob.

Email can still be used for contact or as a login method per policy. What must be avoided is assuming it is also an immutable link key.

### 4.2. Employee numbers and organization names

An employee number may have meaning within a specific HR system. When integrating multiple sources, it may require:

~~~text
(hrSystemId, employeeNumber)
~~~

Even if codes do not collide within a current source, one must still know whether the source reassigns them and whether it identifies a human, an employment contract, or an HR record.

Company names, tenant names, and group names are typically display labels. Renaming a label should not be used to change the referenced object.

### 4.3. Entry addresses in a directory

In LDAP, a DN is not a stable identifier: an object can be renamed and a DN can later be reused for another object. RFC 4530 describes server-issued `entryUUID` to distinguish objects and find them again after a rename. [Source: RFC 4530, Section 1](https://www.rfc-editor.org/rfc/rfc4530.html#section-1).

One must use the stable attribute that the directory actually provides per contract, without assuming every product has the same attribute or representation.

A DN change of the same entry differs from deleting an entry and creating a new object with the same DN. Comparing path strings alone will not suffice to distinguish the two situations.

## 5. Mapping identifiers across systems

### 5.1. Internal IDs and external IDs serve different roles

An application may manage:

~~~text
localUserId:
    Issued by the application, used for internal references.

externalIdentityKey:
    Account identifier at a specific provider/source.

sourceRecordKey:
    Record key of the provisioning or HR system.
~~~

Not all of them need to share the same value. A mapping table lets the application keep internal IDs stable while login methods or integrated sources change in a controlled way.

For example:

~~~text
(provider P-1, subject S-81) -> local user U-81
(provider P-2, subject Z-27) -> local user U-81
~~~

Two links are valid only if created through a process with sufficient evidence. Do not auto-merge merely because two providers return the same email.

### 5.2. Issuer–subject pair in OpenID Connect

OpenID Connect specifies that `sub` is interpreted within the scope of `iss`; this pair is the basis for stably identifying users per the issuer's contract. Do not replace it with email or display name. [Source: OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

An application may use an internal `providerId` representing a trusted issuer/client configuration. The configuration must preserve subject semantics, including when the provider uses pairwise subjects.

Do not swap the issuer behind the same `providerId` and assume old subject strings still point to the exact same objects. Changing trust domains is a link migration, not just swapping a config URL.

A subject extracted from an unverified token remains untrusted data. ID uniqueness does not replace authentication protocol verification.

### 5.3. `id` and `externalId` in SCIM

SCIM distinguishes service-provider-issued `id` from `externalId` managed by the provisioning client. `id` must be stable and non-reassigned; `externalId` is interpreted within the corresponding provisioning domain. [Source: RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

For example:

~~~text
HR source:
    sourceRecordId = EMP-17

SCIM application:
    id = user-81
    externalId = EMP-17
~~~

Do not assume `EMP-17` is unique across every connector or HR system. Also do not let clients specify the `id` of an existing account to take over a link.

### 5.4. Composite keys need unambiguous representation

If combining components with a separator that the components themselves might contain, two distinct sets of values can produce the same string.

~~~text
(namespace = a:b, subject = c)
(namespace = a,   subject = b:c)
~~~

Both can become `a:b:c` if concatenated arbitrarily.

Use database tuples or an encoding format with a clear contract. Do not concatenate strings yourself and assume the result is definitely a unique key.

## 6. Choosing an ID issuance strategy

### 6.1. Common strategies

| Strategy | Useful aspect | What must be controlled |
| --- | --- | --- |
| Sequence / incrementing numbers | Easy to issue through a coordinated store | Namespace, multi-node, restore, and predictability |
| Random UUID | Supports distributed issuance with very low collision probability when implemented properly | Random source, unique constraints, and error handling |
| Time-ordered ID | Can assist time-based data layout | Clocks, generator state, and exposed timing info |
| Deterministic ID from input data | Same input can produce same output per algorithm | Namespace, changing data, collisions, and relationship leakage |
| External-source-issued ID | Keeps link to directory/provider | Scope, immutability, and source trustworthiness |

No single strategy automatically satisfies all IAM requirements. Choose an issuance method after defining lifecycle contracts and namespaces.

### 6.2. UUIDv4 and UUIDv7

A UUID is a 128-bit value. RFC 9562 describes UUIDv4 based on random/pseudorandom numbers and UUIDv7 having a Unix millisecond timestamp prefix. [Source: RFC 9562, Sections 5.4 and 5.7](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.4).

UUIDv4 fits this lesson's random internal ID issuance example. UUIDv7 can be useful when time-sortability is needed, though its embedded timestamp should not be treated as a verified business time or a global commit order.

For any stateful or clock-dependent generator, check behavior when multiple nodes run concurrently, clocks jump backward, processes restart, or data is restored. Do not check output syntax alone.

### 6.3. Do not derive account IDs from name/email just for convenience

The following approaches do not well represent an immutable account contract:

~~~text
userId = lowercase(email)
userId = hashCode(displayName)
userId = current timestamp
~~~

Emails and names can change. Finite hashes can collide. Timestamps can collide across requests or nodes.

Hashing an email into an unreadable string also does not automatically make it anonymous or an immutable key. If the input domain is predictable, others can test candidate inputs; changing email still creates linking issues under that same generation contract.

## 7. Collision probability and enforcement constraints

UUIDv4 has 122 bits dedicated to the random component after reserving version/variant bits per format. [Source: RFC 9562, Section 5.4](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.4).

Assuming values are generated independently and uniformly over `N = 2^122` possibilities, for `n` small relative to the square root of `N`, the birthday approximation gives collision probability:

~~~text
p ≈ n(n - 1) / (2N)
~~~

With `n = 1,000,000,000`:

~~~text
N ≈ 5.3169 × 10^36
p ≈ 9.4 × 10^-20
~~~

This is a calculation under ideal assumptions, not a guarantee that every real deployment achieves that probability. Bad seeds, improperly cloned generator state, value truncation, serialization bugs, or duplicate imports can break those assumptions.

Therefore, the data store still needs primary key/unique constraints per the defined namespace.

In particular, if inserting a new ID hits a conflict, do not automatically return the account holding that ID as if it were the newly created user. Technical collision and "this is the same account" are two different conclusions.

## 8. Knowing an ID does not mean having permission

An API:

~~~http
GET /api/users/0f8fad5b-d9cb-469f-a165-70867728950e
~~~

still must verify which accounts the caller may read and which fields they may read.

OWASP describes BOLA as the flaw when an API fails to check permissions on the referenced object. IDs can be numbers, UUIDs, or other strings; changing ID formats does not replace permission checks. [Source: OWASP — API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

An unpredictable ID may reduce sequential enumeration. It can still appear in URLs, emails, logs, or shared data.

Do not use `userId` as a password, recovery token, or API secret merely because the value looks random. Credentials/capabilities need separate contracts for recipient, permissions, expiration, storage, and revocation.

In a multi-tenant system:

~~~text
Application-wide unique ID
    does not mean
permission to skip tenant or membership conditions.
~~~

## 9. Java example: internal ID type and external identity key

### 9.1. Contract of the example

The illustrative application chooses:

~~~text
LocalUserId:
    Server issues UUIDv4.
    API accepts full 36-character UUID text format.
    May accept uppercase or lowercase hex letters.
    On output, uses canonical representation from UUID.toString().
    Does not trim or auto-correct malformed strings.
    Does not use this type to parse arbitrary external provider IDs.
~~~

Java 17 provides `UUID.randomUUID()` to generate UUIDv4 using a cryptographically strong pseudorandom generator. [Source: Java SE 17 — UUID.randomUUID](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/UUID.html#randomUUID()).

This is a choice for the example's internal ID. A system already using UUIDv7 or another format needs a matching contract; do not arbitrarily impose the version 4 condition on existing data.

~~~java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

final class Identifiers {
    private static final Pattern UUID_TEXT = Pattern.compile(
        "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
        + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        + "[0-9a-fA-F]{12}"
    );

    record LocalUserId(UUID value) {
        LocalUserId {
            Objects.requireNonNull(value);

            if (value.version() != 4 || value.variant() != 2) {
                throw new IllegalArgumentException(
                    "Expected a UUIDv4 local user identifier"
                );
            }
        }

        static LocalUserId create() {
            return new LocalUserId(UUID.randomUUID());
        }

        static LocalUserId parse(String raw) {
            if (raw == null || !UUID_TEXT.matcher(raw).matches()) {
                throw new IllegalArgumentException(
                    "Invalid local user identifier syntax"
                );
            }

            return new LocalUserId(UUID.fromString(raw));
        }

        @Override
        public String toString() {
            return value.toString();
        }
    }

    record ExternalIdentityKey(
        String providerId,
        String subject
    ) {
        ExternalIdentityKey {
            Objects.requireNonNull(providerId);
            Objects.requireNonNull(subject);

            if (providerId.isEmpty() || subject.isEmpty()) {
                throw new IllegalArgumentException(
                    "External identity key cannot be empty"
                );
            }
        }
    }
}
~~~

`ExternalIdentityKey` preserves the subject string verbatim. Verification of provider, subject, and linking permissions must take place in a separate flow; the constructor does not perform authentication.

### 9.2. What the code guarantees and does not guarantee

The code supports:

- Keeping internal IDs as `UUID` rather than arbitrary strings in the domain.
- Separating account IDs from external identity keys.
- Checking syntax before parsing.
- Applying the exact version/variant chosen by the example contract.
- Consistently canonicalizing internal ID output.

The code does not prove:

~~~text
The ID was issued to a user record.
That user record is active.
The ID belongs to a tenant the caller can access.
The caller controls the referenced identity.
The external ID issuer is trustworthy.
Two systems are talking about the same human person.
~~~

Those require lookups and corresponding policies.

If needing to prevent mixing up IDs across types, additional types such as `TenantId`, `GroupId`, or `CredentialId` can be created with separate contracts. Do not use one generic UUID type and rely solely on parameter names to prevent confusion.

### 9.3. `hashCode()` is not a unique identifier

Java `hashCode()` serves data structures like hash tables. Two distinct values can share the same hash code while not being `equals`.

Do not store `userId.hashCode()` instead of an ID, do not truncate a UUID to a few characters just to save space, and do not infer permissions from a hash value. Shortening the value space changes both the contract and collision probability.

## 10. Storage and unique constraints

### 10.1. Constraining by the exact logical key

An illustrative SQL schema:

~~~sql
CREATE TABLE local_users (
    user_id VARCHAR(36) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    account_state VARCHAR(16) NOT NULL
);

CREATE TABLE external_identity_links (
    provider_namespace VARCHAR(128) NOT NULL,
    external_subject VARCHAR(255) NOT NULL,
    local_user_id VARCHAR(36) NOT NULL,
    link_state VARCHAR(16) NOT NULL,
    PRIMARY KEY (provider_namespace, external_subject),
    FOREIGN KEY (local_user_id) REFERENCES local_users(user_id)
);

CREATE TABLE projects (
    project_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    owner_user_id VARCHAR(36) NOT NULL,
    FOREIGN KEY (owner_user_id) REFERENCES local_users(user_id)
);
~~~

The schema only illustrates identifiers and references. Tenant/provider tables, permissions, lifecycles, audits, and business constraints are not exhaustively listed.

Internal IDs are stored in a unified canonical representation. For external IDs, data types and collations must preserve source semantics. A case-insensitive unique constraint may be inappropriate for case-sensitive subjects.

Do not let the DBMS silently truncate IDs exceeding column width and treat the truncated string as valid. Length limits, error reporting, and source compatibility must be checked before accepting data.

### 10.2. Referencing resources to ID, not email

When changing email:

~~~text
local_users.user_id stays unchanged.
projects.owner_user_id stays unchanged.
Contact info is updated in a separate use case.
~~~

Editing a label does not alter the principal granted permissions.

Foreign keys support referential integrity. They do not verify whether the caller has permission to edit the project, do not ensure the owner has suitable membership, and do not prove the account is active.

### 10.3. Check-then-insert is insufficient against duplicates

Two processes can run concurrently:

~~~text
A: checks external key does not exist yet.
B: checks external key does not exist yet.
A: creates account.
B: creates account.
~~~

Without an atomic constraint at the data store, both can produce results violating the contract.

Primary key/unique constraints or equivalent mechanisms must finalize uniqueness. Pre-checks can aid UX, yet do not replace constraints under concurrency.

## 11. Provisioning, retries, and conflict handling

### 11.1. A controlled account-creation flow

Given a verified external key eligible for provisioning:

~~~text
1. Look up existing link by exact namespace + subject.
2. If present, handle that account per status and policy.
3. If absent, generate a new LocalUserId.
4. Within a transaction:
       create local user;
       create external identity link;
       create initial data belonging to the same atomic unit.
5. Commit.
6. Return only committed results.
~~~

This flow still requires policies deciding who gets provisioned an account and into which tenant. A valid subject at a provider does not automatically gain the right to join every tenant.

### 11.2. Properly classifying conflict causes

| Conflict | Possible meaning | Handling per contract |
| --- | --- | --- |
| Duplicate newly generated `localUserId` | Collision or generator/import bug | Rollback; inspect and bounded retry when appropriate |
| Duplicate external key | Another request just linked the same identity | Rollback creation; reread exact key and inspect outcome |
| Email or login name violates separate policy | Alias conflict; does not prove same account | Handle via alias/linking workflow |
| Foreign key or schema failure | Data/config/business error | Report appropriate error; do not retry like a random collision |

Do not catch every unique violation and return an account found via whichever field collided.

Specifically:

~~~text
Random ID collision
    must not be interpreted as
permission to use the account holding that ID.
~~~

If retrying newly generated IDs, cap attempts and monitor errors. Repeated collisions can indicate a deployment bug, not a condition to loop over indefinitely.

### 11.3. Idempotency does not mean the same human person

A resent provisioning request should not create extra accounts outside the contract. A source record key or appropriate idempotency key can be used.

However:

~~~text
Same email -> same person
Same person -> same account
Same account -> gets all permissions from every provisioning run
~~~

are none of them valid automatic deductions.

Idempotency keys also need corresponding operation scope, caller, and request data. Do not let a key from another tenant or actor cause returning wrong out-of-scope results.

## 12. Parsing, serialization, and comparison across APIs

### 12.1. An ID must keep its meaning across all layers

The path may be:

~~~text
Database -> Java -> JSON -> JavaScript -> URL -> Java -> Database
~~~

If a layer changes types, truncates, or normalizes outside contract, the same ID can turn into a different value.

For large integer IDs, a JSON number can be syntactically valid while a consumer fails to preserve the exact value. RFC 8259 notes the commonly interoperable exact integer range is `-(2^53)+1` to `(2^53)-1`. [Source: RFC 8259, Section 6](https://www.rfc-editor.org/rfc/rfc8259.html#section-6).

An option for large IDs is exchanging them as strings per API contract:

~~~json
{
  "userId": "9007199254740993"
}
~~~

Do not convert that string into an intermediate numeric type if conversion could lose precision.

### 12.2. Canonicalization must match ID type

In the `LocalUserId` example, uppercase/lowercase hex representations parse to the same UUID value and serialize to one canonical form.

For opaque subjects, the same rule must not be applied automatically. Operations such as:

~~~text
trim
lowercase
strip accents
Unicode normalization
strip leading zeros
strip delimiters
~~~

can collapse two distinct IDs into one or make the ID stop matching the source.

Human-facing login names may have separate normalization rules. Do not implicitly apply those rules to machine-issued identity keys.

If a value participates in a signature, MAC, or format-specific protocol, canonicalization must follow that protocol itself. Do not alter the string yourself and expect the verification mechanism to keep the same meaning.

### 12.3. Do not use ordering as business evidence

Sequential or time-ordered IDs can assist certain storage operations. However:

~~~text
Larger ID
    does not automatically prove
newer permission, newer version, or later committed transaction.
~~~

If `createdAt`, version, event stream sequence, or transaction order is needed, have corresponding data and contracts. Do not infer all of them from account IDs.

## 13. Non-reassignment of IDs in the account lifecycle

### 13.1. Renames do not create new accounts

The following changes typically do not require changing the ID of the same account:

~~~text
Changing display name.
Changing contact email.
Changing username per policy.
Moving OU in directory.
Adding a verified login method.
~~~

Aliases or mappings should be updated per use case, keeping references stable.

### 13.2. Delete-then-recreate is not a rename

If an old account terminates and a new account is created, do not reassign the old ID merely because name or email matches.

Other systems may still retain:

- Resource ownership.
- Grants or group memberships.
- Historical events.
- Audits.
- Remaining caches or credentials.
- Links in data replicas.

Reassigning an ID can point those old references to the new principal.

### 13.3. Tombstones do not necessarily keep the entire profile

The system can retain minimal information to recognize that an ID was issued and its terminated status, according to its data policy.

The goal is avoiding improper ID reuse and keeping required references accurate. One does not have to assume all personal data must be kept indefinitely.

If using sequences, relying solely on the maximum ID currently in the table may be insufficient to know every ID ever issued. Deleted records and external systems may still hold old references.

### 13.4. Backup restoration must account for issued ID space

An old backup may not know about IDs issued after the snapshot time. Restoring counters or generator state can also re-emit already-used values.

Recovery must be designed alongside ID-consuming systems, reservation/tombstone mechanisms, and data replay capabilities. Do not merely verify that the restored table has no two duplicate rows.

Even with random generators, state cloning, imports, and re-issuance workflows must be checked. Do not use ideal probability to skip the entire recovery procedure.

## 14. Migration, linking, and merging accounts

### 14.1. Changing physical keys does not require changing public identifiers

A system can change primary key types in the database while keeping public IDs or external mappings stable via a mapping layer.

Distinguish:

~~~text
Changing how an ID is stored.
Changing the published ID.
Changing the object the ID references.
~~~

These three tasks carry different risks and acceptance criteria.

### 14.2. Migration needs a mapping table and integrity checks

An illustrative plan:

~~~text
1. Identify namespaces and source/target identifiers.
2. Build old key -> new key mappings.
3. Detect duplicates or ambiguities before applying.
4. Migrate references authorized for migration.
5. Verify foreign keys, mappings, and account status.
6. Handle caches, events, and consumers per compatibility contract.
7. Retain appropriate audit trails or rollback paths within feasible scope.
~~~

Do not arbitrarily pick one account as "correct" and overwrite another when finding matching emails or colliding normalized keys.

If IDs come from multiple directories, source keys in the migration table must include namespace. A standalone `oldId = 1001` can be ambiguous.

### 14.3. Account merging is a sensitive permission change

Two accounts believed to belong to the same person may still serve different purposes, such as a regular account and an administrative account.

When merging or linking, determine:

- Who has authority to permit it?
- What evidence proves the relationship?
- Which account remains the active object?
- How are old permissions, resources, and sessions handled?
- How are historical audits interpreted?
- May grants be merged, or must each type be re-evaluated?

Do not take the union of all permissions by default. Also do not rewrite old audits as if the target account performed every past action.

An alias for an old ID can support compatibility, but must have a clear policy. It must not inadvertently become an access path for the new account to inherit every permission outside migration intent.

## 15. IDs, privacy, and observability

### 15.1. Opaque IDs can still correlate activity

A UUID containing no username can still link logs, requests, and data if the same value is used broadly.

One should not infer that "no name/email in the ID" means exposing the ID everywhere has zero impact. Consider what data recipients can correlate using the ID.

If a product needs to reduce cross-application correlation, different identifiers per usage domain with a controlled internal mapping may be required. Do not send platform-wide internal IDs to every third party if they only need a private reference.

### 15.2. Do not embed sensitive data for readability

Formats such as:

~~~text
date-of-birth + employee-code
email + company-name
tenant-code + admin-title
~~~

can leak information or tie IDs to mutable data.

A prefix indicating resource type can be helpful if it contains no data that should stay unexposed. Technical labels must be distinguished from personal information or permissions.

### 15.3. Audits use stable, properly typed IDs

An event may record:

~~~text
actorUserId
actorWorkloadId if applicable
targetResourceType
targetNamespace
targetResourceId
tenantId if operation is tenant-scoped
action
outcome
requestId
occurredAt
~~~

Do not put `sessionId` into `actorUserId` just because both look like UUIDs. An account can have many sessions and credentials; their lifecycles differ.

IDs are traceability data, not a reason to log tokens, passwords, or related secrets.

## 16. Test matrix

Per the example's `LocalUserId` contract:

| Scenario | Expectation |
| --- | --- |
| Well-formed UUIDv4 and variant | Parses into `LocalUserId` |
| Same UUID with upper/lower hex | Same internal value, outputs in one canonical form |
| String with leading/trailing whitespace | Rejected per example profile |
| String missing characters or wrong hyphen positions | Rejected |
| UUID version differing from internal v4 profile | Rejected; do not apply this rule to external source IDs |
| Syntactically valid ID without a user record | Not treated as an existing account |
| Two directories return the same local source ID | Namespaced keys still distinguish them |
| Same subject yet different issuer/provider | Not auto-mapped to the same account |
| Two tuples colliding when joined by colon | Unambiguous encoding/composite key |
| Email changes yet account is the same object | `LocalUserId` and references remain intact |
| Email/DN assigned to a new account | Does not inherit old mappings or resources |
| Two concurrent provisioning requests with same external key | Unique constraint locks in one mapping per contract |
| Newly generated `LocalUserId` collision | Does not return the account holding that ID as the new account |
| Provisioning retry after timeout | Does not create duplicates or hijack out-of-scope links |
| Numeric ID exceeding consumer precision range | Value over API remains intact per string contract |
| Group ID passed in place of user ID | Appropriate types/lookups/policies prevent type confusion |
| Request with valid ID but wrong tenant/permissions | Blocked by policy |
| Restore or migration with duplicate old keys | Detected and resolved before corrupting links |

Properties hard to spot via isolated unit tests must also be checked:

1. Do unique constraints match exact namespaces and comparison semantics?
2. Does any layer truncate, lowercase, or cast types outside contract?
3. Do cache keys include resource type and necessary namespace?
4. Does unique-violation handling distinguish ID collisions from idempotency?
5. Do delete/recreate or data imports reassign previously issued IDs?
6. Does migration preserve owners, memberships, identity mappings, and audits?
7. Do endpoints check permissions on the object after parsing the ID?

The matrix is a guide for building tests, not a report that the Java snippets or schemas in this lesson were run on a real system.

## 17. Practice exercise

A project platform currently uses email as its user key. It needs to integrate two directories, support multiple tenants, and allow users to change emails.

Design:

- Stable internal account ID.
- Namespace for each identity source.
- Mapping key from source identities to accounts.
- How to store email/username aliases without using them as IDs.
- Foreign keys for project owners and group memberships.
- Creation, retry, and conflict handling workflows.
- How to distinguish renames from delete-then-recreate.
- Migration plan for references currently stored by email.
- Permission checks when a request provides another user's ID.
- Handling audits and issued data after account closure.

A sufficiently clear design must answer: **which object does this ID identify, who issues it, in which scope is it unique, how long is it kept stable, and can it ever be handed to another object?**
