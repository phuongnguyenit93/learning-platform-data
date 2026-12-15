# Unicode Identifier Handling

In an account recovery flow, a user-entered string must resolve to the right account and the right verified contact channel. Unicode makes this harder: two visually identical strings can have different character code points; the same letter can have multiple representations; and casing rules depend on policy and language.

This lesson belongs to the **Identifier Handling** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. Its scope covers handling usernames, emails, and Unicode identifiers when users lose their password, MFA, passkey, or authentication device. The goal is to avoid looking up the wrong account, sending recovery messages to the wrong recipient, and letting Unicode variants bypass anti-abuse limits.

After this lesson, you will be able to:

- Distinguish display form, lookup key, and stable account ID.
- Select normalization rules per identifier type, consistent with registration.
- Handle internationalized emails without treating two distinct mailboxes as one.
- Design lookup, rate limits, tokens, and support interfaces to preserve identity boundaries.

## 1. One Identifier Serves Multiple Different Roles

Never use a single string field for every purpose. Separate at least the following roles:

| Component | Example | Role |
|---|---|---|
| User-submitted data | Username pasted into a form | Untrusted input; does not prove ownership |
| Display form | Accented login name | Helps the user recognize their account |
| Lookup key | Username after published normalization policy | Uniquely finds an account within a namespace |
| Internal account ID | Random, stable `account_id` | Binds privileges, sessions, and recovery requests |
| Recovery channel | Verified email in the profile | Address receiving messages under current policy |

Display names may collide. Lookup keys must have a uniqueness constraint within the appropriate scope, such as tenant and identifier type. Internal IDs must never change merely because a user edits their username or email.

A username or email only helps **find** an account. Knowing that string is insufficient to reset a password, remove MFA, or replace a passkey. Those actions require proof and assurance levels commensurate with the risk.

## 2. Why Visually Identical Strings Are Not Necessarily Equal

### 2.1. Precomposed Characters and Combining Marks

The letter `é` can be represented as:

```text
Form A: U+00E9                 LATIN SMALL LETTER E WITH ACUTE
Form B: U+0065 U+0301          LATIN SMALL LETTER E + COMBINING ACUTE ACCENT
```

Both forms usually render identically yet differ in code point sequences and UTF-8 bytes. Under a username policy using NFC, they share the same key after normalization. If registration stores Form A while recovery compares Form B directly, legitimate users may fail to recover their account.

NFC handles canonical equivalence; it does not strip accents. `café` and `cafe` remain distinct under this policy.

### 2.2. Compatibility Forms and Lookalike Characters

NFKC has a broader transformation scope than NFC. For instance, fullwidth Latin letters can be folded to standard ASCII Latin letters via compatibility normalization. This is an equality-relation decision, not merely visual cleanup.

Conversely, Latin `a`, code `U+0061`, and Cyrillic `а`, code `U+0430`, may look virtually identical yet do not become the same letter under NFC. Never replace Cyrillic letters with Latin letters automatically to look up an account.

| Case | Risk in Recovery | Remediation |
|---|---|---|
| Two accent encodings | Cannot find the registered account | Apply the proper normalization for that identifier type |
| Lookalike characters | User or support agent picks the wrong account | Warn and display clearly; keep identities separate |
| Fullwidth letters | Two services produce different keys | Unify policy; do not introduce NFKC ad-hoc in recovery |
| Invisible characters | User sees no difference | Apply a defined character profile; do not silently strip |
| Bidirectional controls | UI or log display misleads reviewers | Restrict per policy and escape when inspecting |
| Locale-dependent casing | Same string maps differently across servers | Do not depend on default locale |

Confusable detection or generating a “skeleton” can assist warnings and risk assessment. A skeleton is neither a key proving two accounts are one nor a basis for automatically merging accounts.

## 3. Normalization Contracts Must Exist Before Recovery

Each identifier type requires a clear contract: what inputs are accepted, what the equivalence relation is, what limits apply, and which policy version is used.

For example, a product may choose this username contract:

```text
Type: USERNAME
Uniqueness scope: tenant_id + identifier_type + lookup_key
Normalization: NFC
Case: sensitive
Vietnamese diacritics: preserved
Leading/trailing spaces: invalid, not auto-trimmed
Allowed characters: per product-defined Unicode profile
Fuzzy lookup: disabled in recovery
Policy version: username-v1
```

This is a design example, not a mandatory rule for all systems. A case-insensitive product must define the corresponding mapping from registration onward, ensuring consistency and collision control.

In Java, a standalone NFC step can be illustrated with:

```java
import java.text.Normalizer;

String precomposed = "caf\u00E9";
String decomposed = "cafe\u0301";

String keyA = Normalizer.normalize(precomposed, Normalizer.Form.NFC);
String keyB = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

boolean sameUnderNfc = keyA.equals(keyB); // true
```

This snippet illustrates NFC equivalence only, not a complete username processor. It does not check length, allowed characters, tenant, uniqueness, or recovery privileges.

### 3.1. Do Not Chain “Convenience” Transformations

Avoid a generic function applied to every identifier type such as:

```text
lowercase(removeAccents(removeInvisible(NFKC(trim(input)))))
```

Such a function can collapse two previously distinct accounts into the same key. It also gives recovery a different equality relation than registration and login.

Cases requiring explicit decisions:

- `An` and `an`: depends on the username casing contract.
- `café` and `cafe`: not equal under NFC alone.
- `I`, `i`, `İ`, `ı`: do not infer equality using the server locale's casing rules.
- Strings containing joiners or combining marks: may be valid in certain scripts; do not bulk-strip them with naive regular expressions.

`toLowerCase()` under the default locale is not a stable identity contract. Even locale-independent lowercasing is not equivalent to full Unicode case folding. If opting for case-insensitivity, specify the shared algorithm, normalization order, and library; never patch only the recovery endpoint.

### 3.2. Processing Order and Limits

A typical pipeline is:

1. Limit request and input field sizes before expensive processing.
2. Decode strictly; reject malformed encodings instead of substituting replacement characters.
3. Parse the exact identifier type per supported syntax.
4. Apply mappings and normalization per that type's contract.
5. Validate outputs: character profile, length, and storage or delivery limits.
6. Produce the lookup key and execute an exact query within the namespace.

One visible character to a user may span multiple code points. Java's `String.length()` counts UTF-16 code units, not visible characters directly. Byte, code point, and grapheme limits serve different purposes; document what each limit protects.

Input limits defend against excessively long combining-mark sequences and normalization resource exhaustion. Post-normalization limits protect databases and downstream services. If any layer might receive unpaired surrogates, reject them before byte conversion or key comparison.

## 4. Unicode Usernames and Unicode Emails Need Different Policies

An email comprises a local-part and a domain. Never normalize the entire email using the username policy and assume the result refers to the same mailbox.

### 4.1. The Domain Part

Internationalized domain names have both a Unicode form and an ASCII form used in IDNA processing. If supported, the system must use a chosen IDNA processor with explicitly configured mappings, label validation, and length limits.

Domain comparison rules must be consistent across registration, email verification, login, and recovery. Do not simply call a “Punycode encode” function and assume every input domain is valid. Punycode encodes labels; accepting a domain still requires IDNA policy checks.

Two visually similar domains can still be two distinct domains. Confusable detection can warn users when adding a new recovery channel; it does not authorize sending mail to a domain that “looks more right”.

### 4.2. The Local-Part

Never assume the local-part is always case-insensitive or that all Unicode representations are equivalent. Which mailboxes a provider delivers to is separate from the application's identifier key policy.

Applications must retain the verified address and the comparison rules applied at registration. Never graft one provider's rules onto all emails, such as:

- Stripping dots in the local-part.
- Stripping everything after a plus sign.
- Removing Vietnamese diacritics.
- Converting lookalike characters to Latin.
- Applying NFC or NFKC to the local-part only at the recovery endpoint.

If supporting addresses with Unicode local-parts, the entire delivery pipeline must support internationalized email accordingly, including SMTPUTF8 where required. Never downgrade to ASCII by stripping accents just to make mail delivery work.

If the product does not yet support such addresses, enforce the boundary when adding and verifying emails. Recovery must never claim to have established a new channel merely because a user typed a syntactically valid address.

### 4.3. Lookup and Delivery Are Two Separate Operations

Suppose a user enters a valid variant sharing the same key under the published email contract:

```text
Input → lookup key → account_id
account_id → verified channel record → send message
```

The delivery destination comes from the verified record, never directly from the request, from the display name, or from a “fuzzy correction” of the entered address.

A system may store a display form, a verified delivery form, and a comparison key. They relate according to policy, yet should not be collapsed into one field and swapped interchangeably.

## 5. Organizing Data to Prevent Wrong Lookups

A conceptual model may include:

```text
AccountIdentifier
  tenant_id
  identifier_type
  display_value
  lookup_key
  policy_version
  account_id

RecoveryChannel
  channel_id
  account_id
  verified_destination
  verified_at
  version
  state
```

Uniqueness constraints apply to `(tenant_id, identifier_type, lookup_key)` for active identifiers. If policy allows name reuse after deletion, lifecycle and hold periods must be handled explicitly; never rely on a query missing state filters.

Database collation must be compatible with the key contract. An accent-stripping or case-insensitive collation can cause the database to treat two distinct keys as equal. Exact comparisons on normalized keys with appropriate data types and indexes can be used; whitespace padding and database-specific comparison quirks must also be checked.

When changing `policy_version`, do not assume adding the version to the unique constraint makes things safe. Two accounts on different versions can still collide in the logical namespace served by the product.

Never use `LIMIT 1` to hide a multi-account lookup match. Ambiguous states must halt token issuance, log an internal event, and go through collision resolution. Public responses still avoid exposing account lists.

In multi-tenant systems, obtain the tenant from an established and verified context. Never allow a Unicode username in tenant A to resolve to a same-named account in tenant B.

## 6. Recovery Flow Preserving Identity Boundaries

```mermaid
flowchart TD
    A[Receive identifier type and input] --> B[Enforce request limits and syntax checks]
    B --> C[Normalize per policy used at registration]
    C --> D[Rate limit by key and exact lookup within tenant]
    D --> E{Exactly one eligible account?}
    E -->|Yes| F[Select verified channel and evaluate risk]
    F --> G[Create challenge bound to account ID and channel version]
    G --> H[Send via channel on file]
    E -->|No| I[Issue no token and send nothing]
    H --> J[Generic public response]
    I --> J
```

The diagram depicts business decisions rather than requiring synchronous mail delivery before returning HTTP. Work can be queued to manage load and reduce observable differences across cases.

An appropriate public response is:

> If the information matches an eligible account, recovery instructions will be sent via the registered channel.

Never return `account_id`, full addresses, internal normalized forms, or lists of similar accounts to an unauthenticated caller. Beyond wording, review HTTP status codes, response sizes, timing, and rate-limit behaviors to avoid account enumeration signals. A single random delay does not resolve all such differences.

### 6.1. Pseudocode for Processing Boundaries

```text
requestRecovery(tenantContext, identifierType, rawInput):
    enforceRequestSizeAndPreLookupLimits(tenantContext, requestContext)

    result = identifierPolicy.parseAndCanonicalize(identifierType, rawInput)
    if result.invalid:
        recordBoundedValidationEvent()
        return genericRecoveryResponse()

    lookupKey = result.key
    enforceIdentifierLimits(tenantContext, identifierType, lookupKey)

    account = lookupExactlyOneActiveAccount(
        tenantContext.tenantId, identifierType, lookupKey
    )
    if account.absentOrAmbiguous:
        return genericRecoveryResponse()

    enforceAccountLimits(account.id)
    channel = selectEligibleVerifiedChannel(account.id)
    decision = evaluateRecoveryRisk(account, channel, requestContext)
    if decision.requiresDifferentRecoveryPath:
        routeAccordingToPolicyWithoutDisclosingAccount()
        return genericRecoveryResponse()

    issueAndQueueChallenge(
        accountId = account.id,
        channelId = channel.id,
        channelVersion = channel.version,
        accountRecoveryVersion = account.recoveryVersion,
        purpose = requestedRecoveryPurpose
    )
    return genericRecoveryResponse()
```

Function names describe responsibilities rather than specific libraries. Error paths, missing accounts, and existing accounts must all be designed for uniform observable behavior; pseudocode alone does not guarantee anti-enumeration.

### 6.2. Tokens Must Not Use Unicode Identifiers as Final Authority

Challenges should use unpredictable random tokens that expire, are single-use, and bind at minimum to:

- Stable account ID.
- Granted purpose, such as password reset or MFA recovery workflow.
- Verified channel and channel version.
- Recovery or security state version requiring validation.

Token digests may be stored instead of raw tokens. On redemption, check bindings and consume the token atomically so parallel requests cannot both succeed. Never allow the client to swap the target account via a new email or username at this step.

Random tokens are opaque data: never run NFC, NFKC, case folding, or lookalike character fixes on tokens. Accept only the alphabet and decoding defined for the token format.

If the recovery email changes after challenge issuance, policy must invalidate or require re-verifying the old challenge per channel version. Never resend an old token to a new address just because two strings share a skeleton.

Email verification suffices for some password-reset flows, yet is not automatically enough to bypass all MFA factors or restore full passkey privileges. Following sensitive actions, apply corresponding session and refresh-token policies, notify appropriate channels, and require signing in at the necessary assurance level.

## 7. Anti-Abuse Across Both Raw Forms and Resolved Identities

If rate limits key solely on raw request strings, an attacker can submit multiple Unicode representations mapping to the same account. If limiting solely by IP, distributed traffic can still flood an inbox.

Combine these layers:

| Limit Layer | Purpose |
|---|---|
| Global, tenant, IP, and device | Reduce load prior to parsing or lookup |
| Identifier type and normalized key | Aggregate equivalent representations per contract |
| Account ID post-lookup | Aggregate usernames, emails, or aliases pointing to one account |
| Delivery channel ID and cooldown | Curb repeated email or SMS sends |
| Challenge and attempt limits | Curb code guessing or replay |

Never mechanically merge account quotas using skeletons: two different people can have visually similar identifiers. Per-account quotas must also never become a way to lock out a victim's login merely via unauthenticated recovery requests.

Rate-limit keys do not need to contain raw identifiers. An HMAC can be computed over unambiguously encoded fields comprising tenant, type, policy version, and normalized key. HMAC reduces identifier exposure in counter stores, though it still requires secret key management, retention limits, and access controls.

Never concatenate arbitrary fields with a delimiter without escaping or structured encoding. Two different field tuples must never produce the same HMAC input due to ambiguous string concatenation.

## 8. User Interface and Customer Support

A support agent may see two lookalike usernames on screen and select the wrong account. Therefore, internal views need sufficient context to distinguish them, such as account ID, tenant, and appropriately masked verified channels.

When investigation is needed, provide a code point inspection view or escape control characters. For left-to-right and right-to-left strings, apply proper bidirectional isolation; never interpolate unsanitized identifiers directly into sentences containing sensitive buttons or links.

Never insert raw input into HTML, mail headers, or structured logs. Escape and encode per context; Unicode normalization does not replace HTML escaping, parameterized queries, or header validation.

Investigation logs should favor request ID, internal ID, identifier type, policy version, and reason codes. If storing raw input is genuinely required to debug Unicode failures, enforce size caps, safe escaping, access controls, and retention limits. Never write recovery tokens or full sensitive addresses to routine logs.

Customer support must never merge accounts or change recovery channels merely because names look alike. When no trustworthy channel remains, transition to the designed identity-verification and review workflow instead of “fixing the username” to bypass proof.

## 9. Changing Policies Without Losing Access

Enabling NFKC, changing casing algorithms, or upgrading IDNA configurations can alter which strings are considered equal. This is an identity data change, not just a string-utility update.

A migration process requires:

1. Defining the old policy, the new policy, and all places creating or consuming keys.
2. Computing trial new keys over existing data and listing collisions prior to rollout.
3. Resolving ambiguous cases via ownership proof; never pick the first account.
4. Synchronizing updates across registration, login, recovery, email change, and support tools.
5. Managing transitional aliases via explicit records bound to a single account, with uniqueness constraints and clear lifecycles.
6. Monitoring lookup errors, ambiguity blocks, delivery failure rates, and recovery outcomes.

If legacy key reads are allowed during migration, old and new paths must have a deterministic disambiguation rule. Never sequentially try NFC, NFKC, and accent stripping and accept whichever account happens to match first.

Changing lookup keys must never shift an already-issued challenge to another account. Binding challenges to `account_id` and state versions avoids re-relying on mutable or reassignable usernames.

## 10. Real-World Scenario and Test Criteria

Lan registers the username `café` using a precomposed character. After losing an MFA device, Lan pastes a username containing `e` plus a combining acute accent into the form. Because the system applies the same NFC policy, it resolves to the same account ID.

Someone else enters unaccented `cafe` or replaces Latin letters with lookalike Cyrillic letters. These strings do not become Lan's username under the chosen contract. The system does not suggest Lan's account and does not send tokens to an address supplied by the caller.

If a valid identifier resolves to Lan's account, the MFA recovery request still goes through its corresponding verification policy. Proper normalization only solves finding the right account; it does not manufacture proof allowing MFA removal.

The table below sets design verification criteria without requiring a specific tool run:

| Test Case | Expected Outcome |
|---|---|
| Precomposed `é` and `e` + combining acute in NFC username | Same key and shared identifier quota |
| `café` and `cafe` | Different keys under accent-preserving policy |
| Latin `a` and Cyrillic `а` | Never automatically merge accounts |
| Fullwidth letters | Follows registration contract; recovery does not add NFKC on its own |
| Server locale change | Does not change canonicalization output |
| String with bidi controls or invisible chars outside profile | Controlled rejection; logs and UI are not misled |
| Overlong combining sequence or malformed encoding | Blocked prior to expensive processing; never rewritten into another name |
| Email with Unicode local-part | Adheres to defined email policy and delivery capability |
| Email with plus sign or dots | Not stripped per another provider's rules |
| Multiple identifiers for one account ID | Governed by shared account and channel limits |
| Two colliding records after policy change | Never issue tokens by picking the first record |
| Channel changed before token use | Version checked and handled per invalidation policy |
| Token with altered casing or lookalike chars | Never auto-corrected to match the original token |
| Concurrent token redemption | Only one consumption succeeds |
| Non-existent or ineligible account | Public response reveals no private state |

A design meets requirements when registration, login, and recovery share the exact same equality relation; lookups resolve uniquely to a stable ID; delivery destinations come from verified channels; and tokens and sessions continue to honor the recovery action's assurance level. Unicode warning mechanisms support risk decisions, while recovery privileges must rest on appropriate proof of ownership.
