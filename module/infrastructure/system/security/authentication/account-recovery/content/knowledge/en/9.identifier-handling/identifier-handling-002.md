# Email Identifier Normalization in Account Recovery

In the **Identifier Handling** chapter, email identifier normalization is the step that transforms a user-supplied string into a lookup key according to a defined policy. For **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** systems, errors at this step can prevent a recovery request from finding the account owner, erroneously merge two accounts, or send a recovery link to the wrong person.

Account recovery may begin when a user loses their password, MFA, passkey, or authentication device. Email helps locate the account and can serve as a challenge delivery channel, but knowing an email address does not prove account ownership. This lesson establishes a normalization policy, a storage model, and safe usage of lookup results within the recovery flow.

## 1. Why Is a String Operation a Security Decision?

Suppose the system stores `Minh.Nguyen+work@example.com`. A developer wanting to help users converts the entire email to lowercase, strips dots, and removes everything after `+`. The result is `minhnguyen@example.com`.

This transformation is safe only if the system has a solid basis to treat those forms as equivalent within the applicable scope. You cannot take one email provider's behavior and generalize it to every domain. On another mail system, the following two addresses may be two different mailboxes:

```text
minh.nguyen@example.com
minhnguyen@example.com
```

If user A registers the first address and user B registers the second, stripping dots only in the forgot-password flow can point B's lookup key to A. If the system also sends mail to the address taken directly from B's request, an identifier mismatch can become an account takeover path.

Two types of mismatch must be distinguished:

| Mismatch | Example | Consequence in Recovery |
|---|---|---|
| Erroneously merging two distinct addresses | Blindly stripping dots or `+tag` across all domains | Selects the wrong account or causes key collisions |
| Splitting two forms the product treats as one | Lowercasing domain at registration, but preserving domain case in recovery | Account owner cannot find their own account |

A sound policy must explicitly specify both permitted transformations and differences that must be preserved.

## 2. Separating Four Often-Conflated Tasks

**Syntax validation** answers: does the application accept this format? A product may support only a simple subset of email syntax, provided the rule is clear and consistent.

**Normalization** answers: for accepted input, which comparison key does the application use? This is a deterministic function, not an operation to guess what address the user meant to type.

**Email channel verification** answers: can someone receive and complete a challenge sent to this address? The challenge must bind to a specific address, purpose, and expiration. Syntax checks or DNS lookups alone do not prove this.

**Recovery authorization** answers: is the available proof sufficient to perform the requested action? Resetting a password, removing MFA, and registering a new passkey may require different assurance levels.

Proper normalization does not automatically grant permission to remove MFA, replace risk evaluation, or allow creating a full login session.

## 3. Local-Part and Domain Follow Different Rules

For a simple address within application scope:

```text
Minh.Nguyen+work@EXAMPLE.COM
└──── local-part ────┘ └ domain ┘
```

### 3.1. Domain

For standard ASCII domains, uppercase and lowercase letters are considered equivalent when comparing domain names. Therefore, converting `EXAMPLE.COM` to `example.com` is an appropriate normalization step.

Internationalized domain names require an explicitly chosen IDNA policy and a library implementing that policy. IDNA handles domain names; it does not automatically address internationalized local-parts. If Unicode domains are supported, the system must align on the form used as the key, the display form, and the processing version across services.

Do not hand-roll Unicode-to-Punycode conversion with a few string replacements. Nor should you assume every API containing `IDN` behaves identically for all characters and configurations.

### 3.2. Local-Part

There is no single safe rule to lowercase, strip dots, or strip `+tag` for all local-parts. A mail system operator may decide that multiple addresses are aliases of the same mailbox; external applications should not invent that rule on their own.

A conservative policy preserves the accepted local-part as-is. If a product chooses case-insensitive local-part comparison, that must be an explicit identity decision, applied starting at registration and checked for collisions against existing data. Do not silently add that decision only to the recovery endpoint.

Preserving the local-part also does not prove two addresses belong to two different individuals. One person can control multiple aliases. Email normalization is not a mechanism for detecting duplicate accounts registered by one person.

### 3.3. Unicode and Lookalike Characters

Two visually similar strings are not necessarily equivalent identifiers. A domain containing Cyrillic characters resembling Latin letters must not be automatically mapped to the Latin domain. Unicode normalization forms such as NFC, NFKC, and case folding operations must also not be applied arbitrarily to the entire address.

When internationalized local-parts are supported, a dedicated policy and end-to-end delivery support are required. If not yet supported, reject such inputs with a format message; do not strip Vietnamese diacritics or convert them to a guessed ASCII address.

## 4. A Concrete Application Policy

To provide a clear implementation example, this lesson uses the **`email-ascii-v1`** policy. This is an application-chosen subset, not a parser for all valid email syntax.

| Component | `email-ascii-v1` Policy |
|---|---|
| Leading/trailing whitespace | Strip only ASCII space character `U+0020` at both ends |
| Internal whitespace, tabs, newlines, control characters | Reject; do not strip to concatenate into another address |
| Non-printable or non-ASCII characters | Reject under this policy |
| Structure | Exactly one `@`; both local-part and domain non-empty |
| Local-part | Accept ASCII letters, digits, `.`, `_`, `+`, `-`; preserve case |
| Dots in local-part | Not at start/end; no consecutive dots |
| Domain | ASCII labels consisting of letters, digits, `-`; lowercase using locale-independent rules |
| `-` in domain labels | Not at start/end of a label |
| Domain for public product example | At least two labels; no trailing dot |
| Application limits | Local-part max 64 bytes; each domain label max 63 bytes; total address max 254 bytes |
| Aliases | Preserve dots and `+tag`; do not equate different domains |

Because only ASCII is accepted, the character count and UTF-8 byte count of normalized input are equal. Do not retain this assumption if Unicode is added later.

Requiring at least two domain labels is a choice for the public product example. Internal systems may have different policies. Similarly, quoted local-parts and other email-valid characters fall outside this subset; report them as unsupported rather than claiming every rejected address is invalid under email protocols.

The examples only describe string-processing outcomes. The `example.com` domain is used for illustration and does not imply real mailboxes exist.

| Input | Result Under Policy |
|---|---|
| ` Minh.Nguyen+work@EXAMPLE.COM ` | `Minh.Nguyen+work@example.com` |
| `Minh.Nguyen@example.com` | Preserved |
| `minh.nguyen@example.com` | Preserved; different key from the example directly above |
| `minhnguyen@example.com` | Preserved; not merged with the dotted address |
| `minh+work@example.com` | Preserves `+work` |
| `minh @example.com` | Rejected due to internal space |
| `minh..nguyen@example.com` | Rejected per local-part policy |
| `minh@example.com.` | Rejected; do not silently strip trailing dot |
| `Minh <minh@example.com>` | Rejected as this is not a supported address form |
| `minh@exаmple.com` with Cyrillic `а` | Rejected due to non-ASCII character |

When encountering typos like `minh@exampel.com`, the UI may suggest corrections for the user to fix themselves. Do not silently rewrite the address and then perform lookup or send mail.

## 5. Illustrative Normalization Function in Java

The following example uses Java with `record` support. The function only creates a key per the ASCII policy just described; it does not check mailbox existence and does not perform account recovery.

```java
import java.util.Locale;

public final class EmailNormalizer {
    private static final String POLICY = "email-ascii-v1";

    public record NormalizedEmail(String key, String policyVersion) {}

    public static NormalizedEmail normalize(String input) {
        if (input == null) {
            throw invalid();
        }

        // Strip only outer U+0020; do not strip all whitespace.
        int start = 0;
        int end = input.length();
        while (start < end && input.charAt(start) == ' ') start++;
        while (end > start && input.charAt(end - 1) == ' ') end--;
        String email = input.substring(start, end);

        if (email.isEmpty() || email.length() > 254) {
            throw invalid();
        }
        for (int i = 0; i < email.length(); i++) {
            char c = email.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw invalid();
            }
        }

        int at = email.indexOf('@');
        if (at <= 0 || at != email.lastIndexOf('@')
                || at == email.length() - 1) {
            throw invalid();
        }

        String local = email.substring(0, at);
        String domain = email.substring(at + 1).toLowerCase(Locale.ROOT);

        if (local.length() > 64
                || !local.matches("[A-Za-z0-9._+-]+")
                || local.startsWith(".")
                || local.endsWith(".")
                || local.contains("..")) {
            throw invalid();
        }

        String[] labels = domain.split("\\.", -1);
        if (labels.length < 2) {
            throw invalid();
        }
        for (String label : labels) {
            if (label.isEmpty() || label.length() > 63
                    || !label.matches("[a-z0-9-]+")
                    || label.startsWith("-") || label.endsWith("-")) {
                throw invalid();
            }
        }

        return new NormalizedEmail(local + "@" + domain, POLICY);
    }

    private static IllegalArgumentException invalid() {
        // Do not include raw email in exceptions or default logs.
        return new IllegalArgumentException("Unsupported email format");
    }
}
```

`split("\\.", -1)` preserves a trailing empty label so addresses whose domain ends with a dot are rejected. `Locale.ROOT` prevents lowercasing rules from depending on the server's locale.

A label starting with `xn--` is still only checked as an ASCII string in this example. The snippet is neither an IDNA validator nor a lookalike-domain assessment tool. If a product accepts Unicode domains and normalizes equivalence with A-labels, an IDNA processor with the same policy must be added across all relevant flows.

The API must limit request size before calling the function. Do not let a huge input consume resources just to discover it is not an accepted email.

Desirable properties of the function are:

- **Deterministic:** identical input and policy version produce the same result.
- **Idempotent:** if `N(x)` succeeds, then `N(N(x).key).key` equals `N(x).key`.
- **Well-bounded:** only differences recognized by policy are removed.
- **Shared:** registration, login, adding/changing email, and recovery requests invoke the same server-side policy.

Browser-side JavaScript can provide early feedback, but must never be the sole authority determining the identifier key.

## 6. Store Address, Lookup Key, and Verification State Separately

Do not use a single `email` column to hold every meaning simultaneously. An illustrative model:

```text
AccountEmail
  id                       immutable identifier of the email record
  account_id               account owning the record
  lookup_key               normalized key used for lookup
  normalization_version    e.g. email-ascii-v1
  delivery_address         specific address used to send mail
  verified_at              timestamp when verification completed, nullable
  verification_version     increments when address or trust state changes
  state                    PENDING / VERIFIED / RETIRED
```

Under the ASCII policy above, `delivery_address` can equal the normalized key because the local-part is preserved and only the domain is lowercased. If the application uses a different comparison policy, keep the verified delivery address separately; do not re-derive it from a lossy lookup key.

You may store the user-entered form for display if there is a clear need, but limit retention and avoid unnecessary collection. Display data does not automatically become a trusted delivery address.

Uniqueness constraints must reflect the product's account scope. If an address is unique only within a tenant, every query and unique constraint must include the tenant obtained from a trusted context. If an endpoint cannot determine the tenant and finds multiple matches, do not randomly pick one account.

Database collation must be controlled. The Java function preserves `Minh` and `minh`, yet a case-insensitive database column comparison creates two conflicting definitions of equivalence. Keys must be compared strictly per policy, without accidentally inheriting database accent-stripping or case-folding rules.

Unique constraints must be enforced by the database on insert or update rather than checking and then inserting at the application layer. Two concurrent requests can both pass the pre-write check.

A `PENDING` address must not become a recovery channel simply because it is syntactically valid. If there is a reservation mechanism for unverified addresses, enforce time limits and prevent bulk reservations from blocking other users.

## 7. Using the Normalized Key in the Recovery Flow

The recovery flow should clearly separate **finding the account** and **selecting the challenge delivery channel**:

```mermaid
flowchart TD
    A[Receive email and tenant context] --> B[Validate and normalize per policy]
    B --> C[Rate limit and lookup key]
    C --> D{Exactly one matching account?}
    D -->|No| E[Generic response and internal handling]
    D -->|Yes| F[Select active verified email record]
    F --> G[Evaluate risk and recovery policy]
    G --> H[Create challenge bound to account and email version]
    H --> I[Send to stored delivery_address]
    I --> J[Return generic response]
```

### 7.1. Lookup Does Not Mean Permission to Send

After locating the account, select only a verified recovery address eligible under policy. If the account no longer has such a channel, guide the user to another recovery method per product workflow; do not substitute a new email supplied by the request.

Do not use fuzzy queries, prefix matching, typo correction, or edit distance to automatically pick an account. Support search may surface hints in a protected context, but must not grant recovery privileges based on an approximate match.

Specifically avoid this pattern:

```text
account = findByNormalizedEmail(request.email)
sendRecoveryLink(to = request.email, tokenFor = account.id)
```

The delivery address must come from the verified record bound to the selected account. The request provides only the lookup input and has no authority to alter the token delivery destination.

### 7.2. Bind Challenges to Immutable Identifiers

A challenge record should contain at minimum the bindings appropriate to the design:

```text
RecoveryChallenge
  account_id
  email_record_id
  email_verification_version
  purpose
  token_digest
  expires_at
  consumed_at
```

Random tokens must have sufficient entropy, expire, be stored as an appropriate digest, and be consumed once via an atomic operation. Do not put the email in the URL; use an opaque token and server-side binding to reduce data exposure.

When the token is used, re-verify that the email record still belongs to the account, remains in a permitted state, and `verification_version` has not changed. If the user changes or removes the email after token issuance, the old token must be invalidated per policy. State verification and recovery step progression must be protected against concurrent updates.

If the system sends via a queue, the delivery job must also carry the necessary email reference and version. Never let a mail worker take the destination from an arbitrary email field in the request, or send using a snapshot that has been revoked without checks.

### 7.3. Email Proof Has Limits

Completing an email challenge proves access to the channel at that moment within the system's assumptions. It does not prove the recipient is the legitimate owner in all situations: a mailbox can be compromised, shared, or reassigned.

For requests to change MFA or register a new authentication device, evaluate additional risk and proof required by policy. Post-recovery revocation of sessions, refresh tokens, or restrictions on new sessions must depend on the action type and assurance level achieved. Do not use email normalization results to bypass these steps.

## 8. Anti-Abuse Without Disclosing Accounts

Recovery endpoints typically return a generic message such as:

> If the information matches an eligible account, instructions will be sent via the registered channel.

For syntactically valid requests, do not return different messages distinguishing between an existing account, unverified account, locked account, or account lacking email recovery. Format errors may be explained per public policy because they do not depend on whether the email exists in the database.

HTTP status codes, response structure, and processing-time differences must all be controlled. Asynchronous processing and similar response paths help reduce distinguishing signals, though they do not guarantee all observations are identical. Do not rely on a fixed sleep as the sole measure.

Rate limiting should combine multiple dimensions:

| Control Dimension | Purpose |
|---|---|
| Normalized email key within proper tenant scope | Prevent changing domain case or adding outer spaces to bypass limits |
| `account_id` once a valid match is found | Aggregate quotas across multiple emails or identifiers pointing to the same account |
| IP, network, and appropriate device signals | Reduce automation and requests distributed across many emails |
| System-wide and outbound mail quotas | Protect infrastructure and avoid flooding a victim's inbox |

If a rate-limit key is needed without storing raw emails, HMAC with a server-side secret key over a structured representation containing scope, version, and email key can be used. Unkeyed hashes of emails remain vulnerable to probing via common address lists. HMAC limits one form of leakage without making the data strictly anonymous.

Do not write tokens, full recovery links, or raw emails to default logs. Investigation events can use request ID, normalization outcome, policy version, and access-controlled internal references. For invalid inputs, log only an appropriate reason code, avoiding reflecting control characters into logs.

## 9. Changing Policy on a System with Existing Data

Replacing `email-ascii-v1` with a new version changes identifier rules. You cannot simply deploy the new function to the recovery endpoint and expect data to align itself.

Suppose the database currently holds:

```text
Account A: Mai@example.com
Account B: mai@example.com
```

If the new policy lowercases the entire address, both become `mai@example.com`. A unique index only detects the technical collision; it cannot decide who the legitimate account owner is. Never merge A and B, pick the first record, or send one account's token to the mailbox inferred from the new key.

A migration plan must address steps sequentially:

1. Clearly define differences between the old and new policies, including collation and IDNA behavior if applicable.
2. Compute prospective keys over existing data in a controlled migration workflow; classify records that become invalid and colliding groups.
3. Keep colliding cases out of automated recovery under the new policy; handle them through an appropriate verification workflow.
4. Synchronize registration, login, email change, recovery, support tools, and background jobs per the versioning plan.
5. Enforce appropriate unique constraints, shift traffic in a controlled manner, and monitor not-found or ambiguity-blocked rates.

During a period supporting two versions, a single input may yield multiple candidate keys. Proceed only when all valid matches resolve to a single account within the defined scope. If versions point to different accounts, treat it as ambiguous and do not issue automated challenges.

Do not use ad-hoc fallbacks like “if not found, try stripping dots, stripping tags, stripping Vietnamese accents”. Each such fallback invents an uncontrolled identifier rule.

## 10. Scenarios Required in the Verification Specification

The table below describes behaviors to verify in real implementations; this is not a test suite that has been executed with this document.

| Scenario | Expected Outcome |
|---|---|
| Change domain case, add outer ASCII spaces | Same key under `email-ascii-v1`; shares quota per key |
| Change local-part case | Preserves distinction per illustrative policy, independent of locale or database collation |
| Strip dots or `+tag` | Does not automatically collapse to the same key |
| Input containing CR, LF, tab, or internal space | Rejected; parts are not joined into a new address |
| Unicode domain when unsupported | Rejected deliberately; characters are not dropped or fuzzily converted |
| Normalize twice | Key remains unchanged |
| Two concurrent registration requests with the same key | Database prevents creating two conflicting records within uniqueness scope |
| Request uses an allowed equivalent form | Delivers to the verified address stored in the database |
| Email replaced or revoked after challenge creation | Old challenge is no longer eligible for use |
| Token submitted twice concurrently | Only one consumption succeeds |
| Migration key matches multiple accounts | Does not automatically select one account for recovery |
| Existing vs. non-existing account with valid input | No observable difference in message or response state due to lookup outcome |

Additionally monitor operational metrics such as rejected-input rate by reason, ambiguous lookup rate, rate-limited outbound mail count, and rate of challenges invalidated due to email changes. These metrics help catch policy errors without dumping emails and tokens into logs.

## 11. Application Principles

Email normalization is part of the product's identity contract. ASCII domains may be lowercased; local-parts must be preserved or transformed strictly per chosen policy. Dots, `+tag`, Unicode, and aliases must never be handled by guesswork.

In account recovery, the normalized key is only used to locate candidates. The account must be identified unambiguously; the delivery destination must be an active verified channel; and challenges must bind to the account, email record, version, and purpose. Decisions to reset passwords, change MFA, or issue sessions continue to rely on proof and risk assessment for that specific action.
