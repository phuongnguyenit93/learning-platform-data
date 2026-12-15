# Case Folding Rules in Account Recovery

In the **Identifier Handling** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **case folding rules** are the rules that decide whether two identifiers differing only in uppercase and lowercase are treated as the same identifier during account recovery.

Someone may register with the name “Minh.An” and then enter “minh.an” when they forget their password or lose their authentication device. The product must know whether that refers to the same account, a different account, or unsupported input. This decision must align with the established identity model, independent of server locale or how a database component happens to compare strings.

An accurate lookup only identifies the target account. Permission to reset a password, change MFA, recover a passkey, or control login sessions still requires separate proof and conditions. A flawed comparison rule can route an otherwise secure verification process to the wrong account.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish lowercasing, case folding, and Unicode normalization.
- Determine which identifiers are compared case-insensitively and which must remain case-sensitive.
- Design lookup keys consistent across registration, login, and recovery.
- Identify risks caused by locale, collation, data collisions, and rule version changes.
- Ensure casing variants cannot bypass anti-abuse rate limits.
- Keep recovery privileges bound to a stable internal account after the lookup step.

## 2. What Does Case Folding Solve?

**Case folding** produces a form used for case-insensitive string comparison according to a deterministic rule set. That form serves as a comparison key and is not necessarily suitable for display to users.

With a policy supporting only ASCII letters and case-insensitive matching:

~~~text
Display name at login: Minh.An

Lookup key:
Minh.An  -> minh.an
MINH.AN  -> minh.an
minh.an  -> minh.an
~~~

All three inputs map to one key. That is valid only if product policy defines them as belonging to the same identifier space and name provisioning follows the same rule.

If the product allows two separate accounts “Minh.An” and “minh.an”, the recovery system must not silently merge them. In that case, the active policy is case-sensitive, or data must be reconciled before switching to another comparison rule.

### Operations Commonly Confused

| Operation | Purpose | Key Distinction |
| --- | --- | --- |
| Lowercasing | Produces lowercase form per conversion function rules | Not automatically equivalent to full Unicode case folding |
| Case folding | Produces form for case-insensitive comparison | May change character count; requires explicit policy |
| Unicode normalization | Handles Unicode representations per chosen canonical/compatibility form | Does not automatically decide all casing relationships |
| Stripping accents or separators | Creates a different equivalence relation | Not a default consequence of case folding |
| Matching lookalike characters | Detects visual similarity | Must never automatically decide common account ownership |

For example, “An” and “an” sharing a key does not imply “an.nguyen” and “annguyen” also share a key. Stripping dots is a separate rule that can erroneously merge accounts.

Similarly, two characters that look nearly identical yet belong to different scripts are not automatically the same identifier. Case folding is not an algorithm for identifying users by how a name looks.

## 3. Choose Policy by Identifier Type and Scope

Do not pass every input string through a single “universal normalizer”. First determine which identifier type is being processed and within which scope.

| Data | Policy-Level Handling |
| --- | --- |
| Case-insensitive username | Use the exact key-generation rule applied during registration and login |
| Case-sensitive username | Preserve case distinction; do not automatically lowercase during recovery |
| Email | Use a dedicated email policy; do not mechanically apply username rules to the entire address |
| Identity provider identifier | Follow the contract of the identifier type and provider |
| Opaque internal account identifier | Preserve system-defined comparison; do not parse or alter the string |
| Passwords, tokens, alphanumeric OTPs, backup codes | Do not apply username case folding rules |

An email has multiple components with different semantics. Just because one part is compared case-insensitively does not prove the whole address can be transformed arbitrarily. Stripping dots or address suffixes must also not be generalized from one mail service's behavior.

If a product adopts an equivalence relation for login emails, that relation must be managed throughout the address lifecycle. The recovery flow must never invent a broader relation on its own.

### Organization Scope Remains Part of the Key

A lookup key can be understood as:

~~~text
lookup_target =
    determined_scope
    + identifier_type
    + policy_comparison_key
~~~

Two organizations may both have the username “minh.an”. Even though the folded key is identical, they do not automatically become the same account.

The server must determine scope per supported product journeys and verify the received context. A client-sent tenant value does not by itself confer authority to act on accounts in that tenant.

## 4. How Explicit Must the Lookup Key Contract Be?

A rule used for recovery should answer the following questions:

1. Which identifier type and scope does this rule apply to?
2. Is the product case-sensitive or case-insensitive?
3. Which input character set is supported?
4. Are leading/trailing spaces stripped or rejected?
5. Is Unicode normalization performed; if so, in what form and order?
6. Is ASCII folding, default Unicode case folding, or another rule used?
7. What are the length limits for input and output keys?
8. Where is the rule version specified?
9. Under what relation must the database compare keys?
10. When two accounts map to the same key, how does the system handle it?

Policy must be server-determined per identifier namespace. Never let the client choose “case-insensitive comparison” or send an old version number to alter which account is looked up.

Both display value and lookup key may be stored:

~~~text
account_id: stable internal account
username_display: Minh.An
username_lookup_key: minh.an
identifier_policy: username-ascii-ci-v1
~~~

This is an illustrative model. The lookup key serves identifier resolution, while `account_id` is the stable link for the recovery transaction.

The display value remains untrusted input when placed into HTML, logs, or notifications. Preserving user-chosen casing does not remove the need for output encoding and data controls.

## 5. Complete Example with an ASCII Policy

Suppose a new product chooses the following illustrative policy:

- Usernames are 3 to 64 characters long.
- Only ASCII letters, digits, dots, underscores, and hyphens are allowed.
- Case-insensitive.
- Do not strip whitespace; whitespace is invalid input.
- Do not strip dots, do not strip accents, and do not use fuzzy matching.
- The lookup key preserves allowed characters, converting only A–Z to a–z.

These limits and character sets are example choices, not universal requirements for all systems. Never apply this new policy directly onto legacy data containing Unicode or governed by other rules.

An illustrative Java function:

~~~java
public final class UsernameLookupKey {

    private UsernameLookupKey() {
    }

    public static String fromAsciiUsername(String raw) {
        if (raw == null || raw.length() < 3 || raw.length() > 64) {
            throw new IllegalArgumentException("Invalid username format");
        }

        StringBuilder key = new StringBuilder(raw.length());

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);

            if (c >= 'A' && c <= 'Z') {
                c = (char) (c + ('a' - 'A'));
            }

            boolean allowed =
                    (c >= 'a' && c <= 'z')
                    || (c >= '0' && c <= '9')
                    || c == '.'
                    || c == '_'
                    || c == '-';

            if (!allowed) {
                throw new IllegalArgumentException("Invalid username format");
            }

            key.append(c);
        }

        return key.toString();
    }
}
~~~

This function has a deliberately narrow scope: every character outside the chosen ASCII set is rejected. Because only those characters are accepted, string length and accepted character count avoid Unicode surrogate-pair issues.

Converting A–Z is performed directly so it does not depend on the process's default locale. The result also does not depend on the UI language selected by the user.

| Input | Result Under Example Policy |
| --- | --- |
| Minh.An | minh.an |
| MINH.AN | minh.an |
| minh.an | minh.an |
| minh-an | minh-an, distinct from minh.an |
| minh_an | minh_an, distinct from minh.an |
| minh.an with a trailing space | Rejected by format |
| Name containing accented letters | Rejected by example character set |
| Two-character string | Rejected by length limit |

The function only builds a key; it does not query accounts or verify the requester. A public format error may describe the rule applied to all inputs, but must never add hints like “username exists but casing is wrong”.

An equivalent function must be used during provisioning, login, username changes, alias creation, and recovery. If registration keeps two names distinct while recovery merges them, fixing only the recovery endpoint creates further risk.

### Why Not Just Call Lowercase?

In Java, lowercasing with the default locale can depend on the runtime environment. Merely changing server configuration could cause identical input to produce different results.

Specifying an explicit locale, such as `Locale.ROOT` for an appropriate operation, removes dependence on the default locale. However, lowercasing with an explicit locale still does not automatically equal full Unicode case folding.

Do not substitute a product contract with a function that sounds similar. For the ASCII policy above, direct conversion is clear enough. For Unicode identifiers, a separate design defined and tested independently is required.

## 6. When the Product Supports Unicode Identifiers

Unicode involves many casing relationships more complex than A–Z. Never extend an ASCII function with a few manual replacements and call it full Unicode support.

### 6.1. Folding Can Change Character Count

Under Unicode default full case folding, “ß” can map to “ss”. Thus, names like “Straße” and “STRASSE” may receive the same comparison form under that policy.

Sigma variants “Σ”, “σ”, and “ς” also demonstrate that comparison equivalence does not always match character-by-character lowercasing.

Design consequences:

- Do not assume one input character always produces one output character.
- Do not truncate output keys to fit a database column.
- Validate length limits on the post-transformation key in addition to input limits.
- Detect collisions before treating a new name as unique.
- Never use a folded key to replace the display name.

If two existing accounts have names that fold to the same key, recovery privileges must not be decided by whichever record happens to be queried first.

### 6.2. Locale and Default Rules Are Two Separate Decisions

The letters I, i, İ, and ı are classic examples showing how case conversion can depend on linguistic rules.

A product-wide identity system usually needs stable policy-driven rules independent of server locale, browser locale, or notification language. If a product chooses language-specific variants, those variants must be part of the identity contract and applied consistently.

Never try multiple locales sequentially until an account is found. Doing so expands the equivalence relation based on data matches and can select the wrong identity.

### 6.3. Unicode Normalization Must Be Decided Separately

An accented letter can be represented by a precomposed code point or a base letter plus combining marks. Case folding and Unicode normalization solve different problems.

A Unicode specification must explicitly define the step sequence, for example:

~~~text
Limit input size
    -> validate input per policy
    -> normalize per chosen form
    -> full case folding per chosen rules
    -> post-folding normalization if required by spec
    -> validate resulting key
    -> exact lookup within proper scope
~~~

This is an explanatory template to clarify the contract, not a one-size-fits-all algorithm.

NFC and NFKC cannot be swapped interchangeably just because both are called normalization. One form preserves distinctions that the other collapses via compatibility equivalence. Choosing a form directly affects whether two names collapse to one key.

Do not strip accents or remove all “invisible” characters indiscriminately. A policy may reject certain inputs, yet silently stripping characters and finding another account is an identity decision requiring separate evaluation.

### 6.4. Rules Must Be Reproducible

When using Unicode libraries or data tables, track the version and configuration generating the keys. Components implemented in different languages must produce identical outputs for the supported data set.

Never assume the browser, Java, and database interpret “case-insensitive” the same way.

Properties to verify when choosing an implementation include:

- Identical input, scope, and policy always yield the same key.
- A normalized key remains unchanged when passed through the same transformation again.
- Pairs of names declared equivalent truly produce the same key.
- Distinctions meant to be preserved do not disappear.
- New versions are never deployed to production before checking data collisions.

These properties verify consistency. They do not replace choosing the right equivalence relation for the product.

## 7. Database and Components Must Share One Contract

A clean implementation computes the key in an authoritative component and compares keys using the exact chosen relation. Database collation must be compatible with that approach.

Collation governs string comparison and sorting rules. A case-insensitive collation may include additional accent-insensitivity or character-folding behavior. Never see a “case insensitive” label and assume it matches the application's algorithm.

For example, if the application intends to keep “cafe” and “café” distinct while the database treats them as equal, unique constraints or queries may no longer reflect the published policy.

Explicitly specify:

- Which column stores the display value and which stores the comparison key.
- Which organization scope and identifier types the unique constraint covers.
- How active aliases factor into uniqueness.
- Whether key comparisons perform any unexpected extra transformations.
- Whether caches, search indexes, and secondary services use the same rule version.

A critical invariant is:

~~~text
Within the same scope and identifier type,
an active key must never resolve to two different accounts.
~~~

One account may have multiple spellings or aliases, but an active key must never select among multiple account owners.

### Lookup Must Return Internally Structured Outcomes

~~~text
resolveRecoveryTarget(rawIdentifier, serverContext):
    scope = determineSupportedScope(serverContext)
    policy = loadActiveIdentifierPolicy(scope, identifierType)

    key = policy.createLookupKey(rawIdentifier)
    matches = authoritativeLookup(scope, identifierType, key)

    if matches points to no account:
        return INTERNAL_NO_MATCH

    if matches points to multiple accounts:
        return INTERNAL_AMBIGUOUS

    account = loadAccount(matches.singleAccountId)

    if account is not eligible for this recovery purpose:
        return INTERNAL_UNAVAILABLE

    return INTERNAL_TARGET(account.id, scope, policy.version)
~~~

These states serve internal handling. Unverified callers must not automatically learn whether an account exists, has aliases, or is restricted.

Queries must be parameterized. Never concatenate keys or raw usernames directly into query statements.

If a cache can return stale mappings after a rename or policy change, re-check authoritative data before sensitive authorization decisions. A cache must never turn an outdated lookup into a recovery privilege.

## 8. Handling Collisions and Policy Migrations

Changing case folding changes the relationship between names and accounts. It is not merely a string-storage optimization.

Suppose a legacy system was case-sensitive:

~~~text
Account A: Lan
Account B: lan
~~~

If the new rule folds both to “lan”, the system has a collision. It cannot be resolved by picking the newest account, the most recently active account, or the first record.

Design steps required for a migration include:

1. Fully specify both the old and new rules.
2. Precompute new keys for identifiers within the migration scope.
3. Identify collision groups across different accounts.
4. Resolve each group through an authoritative process, including impacts on aliases and display names.
5. Prevent new collisions from being created during the migration window.
6. Synchronize name provisioning, login, recovery, and related data simultaneously.
7. Re-verify uniqueness, caches, and in-flight transactions before considering migration complete.

A version field alone does not solve the issue. If two versions are both active and the same input string can point to two accounts, the system still requires clear disambiguation or must halt in an unresolved-target state.

Do not arbitrarily add a “try old key, if missing try new key” fallback. Dual-rule reads are appropriate only with a design that prevents ambiguity, prevents ownership switches, and controls provisioning during migration.

### Renames and Identifier Reuse

After a user changes their username, the old alias may be retained, revoked, or kept solely for auditing. Which states are permitted to initiate recovery must be explicitly defined.

If an old name is reassigned to someone else, transactions issued for the former owner must not transfer to the new owner. Storing a stable `account_id` from target resolution avoids re-interpreting the username at completion.

Changing display casing must also remain consistent: if “Minh.An” and “minh.an” share a key, updating display casing must not accidentally create a new account owner.

## 9. Post-Lookup: Pinning the Account and Scoping Privileges

Case folding applies only to identifiers per policy. It is not a generic “sanitization” step for recovery data.

A transaction may conceptually bind to:

~~~text
account_id: resolved account
tenant_id: determined scope
purpose: specific recovery action
transaction_id: current transaction
identifier_policy_version: info for consistency and auditing
expires_at: lifetime per policy
state: transaction state
~~~

Information is stored server-side or protected per the chosen token model. Never trust a client-modified `account_id` merely because the client also sent a valid username.

When continuing a transaction, the server verifies proof for that exact account and action. Do not extract a username from a form or token and run a new lookup to re-determine the principal.

### Do Not Case-Fold Authentication Secrets

If a token contains “Ab9X” and the token system is case-sensitive, changing it to “ab9x” alters its value. Likewise, passwords or backup codes must never be lowercased per username policy.

A code format may be deliberately designed to accept multiple input variants. In that case, the rule belongs to the code format itself and must be defined at issuance, never borrowed from username key generation.

Do not apply username string rules to passkey credential IDs or key material. Authentication data must preserve the exact data types and encodings specified by the protocol.

After locating the right account, remaining requirements for password, MFA, single-use tokens, identity verification, and sessions must still be enforced. Lookup outcomes must never automatically create a login session or revoke the account owner's sessions.

## 10. Anti-Enumeration and Anti-Abuse

Equivalent casing variants must be grouped together in abuse controls. If each variant is counted as a separate target, an adversary can vary casing to bypass limits.

~~~text
minh.an
Minh.An
MINH.AN
mInH.aN

If sharing the same login key:
must all count toward the appropriate limit for that target.
~~~

However, rate limiting by identifier key alone is insufficient. The system also needs appropriate dimensions such as request source, notification destination, transaction, and anomalous behavior, since an adversary can use many identifiers or many sources.

Counters must also avoid leaking account existence:

- Avoid producing a special rate-limit response only for real usernames.
- Apply consistent public policies to equivalent inputs.
- Never return “corrected casing for your account” prior to verification.
- Never disclose display name, recovery channels, or MFA status via lookup results.
- Protect resend APIs, status checks, and support steps—not only the initial form.

A generic response may be:

> If the information matches an account and a supported recovery path is available, instructions will be sent.

Identical wording is not enough if timing, HTTP status codes, redirects, or secondary APIs still vary by outcome. All observable behavior must be reviewed.

### Identifiers in Logs and Counters

Logs may need identifier type, rule version, internal outcome, and event codes. It is unnecessary to log full usernames, emails, or lookup keys at every layer.

If using a derived key to reduce raw identifier storage in counters, clearly define its purpose, scope, and protection. Plainly hashing a predictable username does not make the data anonymous.

Do not log full tokens or recovery links for “easier debugging”. That data carries direct privilege and can enable account takeover if exposed.

Unverified requests should not automatically lock accounts or revoke all sessions. Someone knowing username variants must not be able to cause denial of access merely by sending repeated recovery requests.

## 11. Design Scenarios

### Scenario A: User Enters Different Casing

Minh registers “Minh.An”. The product's username policy is case-insensitive ASCII.

When Minh enters “MINH.AN”, the system derives the same key “minh.an”, locates the account in the proper scope, and processes recovery proof. The public response does not confirm canonical display casing before Minh is authorized to know.

**Decision point:** equivalence originates from identifier provisioning policy, not an exception bolted onto the recovery form to make users easier to find.

### Scenario B: Two Legacy Accounts Differing by Case

A legacy system has “Lan” and “lan” belonging to two accounts. The engineering team wants to switch the entire recovery path to lowercase.

Computing the new key shows both collapse to “lan”. The system must resolve collisions via a migration plan; it must never pick an account based on query order.

**Decision point:** when a unique target cannot be determined, halt privilege issuance for ambiguous requests and route the user to an appropriate support path without exposing the other account's details.

### Scenario C: Servers with Different Locales

One service uses the default locale to build keys while another uses a fixed rule. The same identifier may be interpreted differently between registration and recovery.

The fix is bringing them under a single contract and migrating affected data. Never try every locale variant until a query succeeds.

**Decision point:** runtime environment must never alter the relationship between a name and an account owner.

### Scenario D: Username Changes While Transaction Is Pending

An initiates recovery, and afterwards the old username is changed or reassigned per product policy.

The transaction retains An's `account_id`. On continuation, the server checks expiration, state, purpose, and current eligibility—never switching to the new account using the old name.

**Decision point:** the comparison key locates the initial target; it does not replace the stable account identifier across the transaction.

## 12. Specification Verification Matrix

The following scenarios help validate the design prior to implementation. Outcomes must be adapted to the product's actual identifier policy.

| Scenario | Outcome to Specify |
| --- | --- |
| Same ASCII username with varied casing | Same key if policy is case-insensitive |
| Two usernames differing only by a dot | Not merged if policy folds only case |
| Input with trailing space | Rejected or handled strictly per contract; never guessed |
| Same input on servers with different locales | Same key per chosen policy |
| Unicode input under ASCII policy | Rejected on format; never strip accents automatically |
| Unicode pairs deemed equivalent under full folding rules | Same key; provisioning collisions detected |
| Strings with precomposed and combining forms | Expected result per published normalization policy |
| Post-transformation key longer than expected | Handled per limits; never truncated for lookup |
| Same key in two tenants | Looked up within exact tenant, keeping two principals separate |
| Application and collation have differing comparison relations | Detect and fix inconsistency before granting privileges |
| Two accounts share an active key | Do not pick first record; handle ambiguity internally |
| Rule change while a recovery transaction is active | Does not change the transaction's account owner |
| Repeated casing variants targeting the same destination | Counted under appropriate anti-abuse controls |
| Token differing only by case | Compared per token contract, not username rules |
| Non-existent or ineligible username | Reveals no differences beyond allowed public scope |

Before approving a design, identify the policy source, lookup key, uniqueness scope, and the account each transaction pins. If any component invents its own equivalence relation, or a result can choose between two accounts, the recovery flow lacks a trustworthy basis to grant privileges.

Safe case folding begins with a consistent identifier contract. That contract helps the system find the right account, while authentication proof, single-use tokens, and session controls determine what the requester is allowed to do next.
