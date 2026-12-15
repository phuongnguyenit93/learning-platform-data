# Phone Number Identifier Normalization in Account Recovery

## 1. Purpose and Scope

In the **Identifier Handling** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, phone number normalization is the step that converts user input into a consistent identifier for lookup and processing. Users may enter the same number in many ways: national format, international format, with spaces, or with separators. If each step interprets the number differently, the system may locate the wrong account, create multiple rate-limit buckets for the same destination, or verify one number while updating another.

This lesson explains how to design a shared normalization path for registration, contact updates, and account recovery when a user loses their password, MFA, passkey, or authentication device. After this lesson, you will be able to:

- Distinguish raw input, normalized number, display formatting, and the account-phone binding record.
- Choose an explicit country context and handle ambiguous inputs without guessing.
- Integrate normalized numbers into lookup, anti-abuse, and recovery challenge binding.
- Recognize the limitations of phone numbers when used as proof for account recovery.

**Critical invariant:** identical input and identical country context must produce the same normalized output under the same policy. However, two equal normalized strings only indicate they represent the same number; that does not prove the same person controls that number.

## 2. Four Concepts to Keep Separate

| Concept | Illustrative Example | Role |
|---|---|---|
| Raw input | `090 123 4567` | Untrusted data entered by the user |
| Parsing context | `VN` selected by the user | Interprets a national number according to the corresponding numbering plan |
| Normalized value | `+84901234567` | Comparison key, lookup key, and controlled delivery destination |
| Account-phone binding | `binding_id`, `account_id`, version, verification state | Records which account the number was verified for and when |

Phone numbers in this article are illustrative strings for format processing, not destinations for test SMS delivery.

### 2.1. E.164 Format in Applications

A common way to store international numbers is a string beginning with `+`, followed by the country calling code and the national significant number, using only ASCII digits. An E.164 number has at most **15 digits**, excluding `+`. A preliminary shape check can be written as:

```text
^\+[1-9][0-9]{1,14}$
```

This expression checks syntax shape only. It does not determine valid lengths for specific numbering plans, whether a number is assigned, or whether it can receive SMS. A string matching this pattern may still be an invalid number.

Store phone numbers as strings, never integers: a phone number is not a numeric quantity for arithmetic; the `+` sign and leading/trailing digits carry identifier meaning.

### 2.2. Normalized Numbers and Display Numbers

The UI may display `+84 90 123 4567` or a masked form. These forms are for human presentation, not for use as data keys. If the UI sends back a masked string like `+84•••••4567`, the server must not attempt to recover the masked digits to find an account.

Similarly, do not match by the last four digits, an arbitrary suffix length, or fuzzy string distance. Two numbers in two different countries can share the same suffix while being completely different destinations.

## 3. Determine Country Context Before Parsing

A UI region code like `VN` is the parsing library's context; a country calling code like `+84` is part of the international number. These two concepts are not interchangeable. A single country calling code may also be shared by multiple numbering regions.

### 3.1. Input Already Starting with `+`

Parse it as an international number; do not prepend the country calling code currently selected in the UI. If the user selects Vietnam yet enters a number with a different country calling code, the system must apply the product's supported-country policy. It may ask the user to confirm the selection, but must never silently turn that international number into a Vietnamese number.

### 3.2. National Number Input

Require an explicit country selection. Browser language, IP address, timezone, or device location should only populate UI suggestions; they are insufficient to decide which numbering plan the number belongs to. Users may be traveling, using a VPN, or keeping a foreign number.

Do not iterate through multiple countries and pick the first account found. Doing so both risks selecting the wrong account and turns account existence data into a mechanism for disambiguating input.

### 3.3. Prefixes `0`, `00`, and Numbers with Extensions

Do not write a global rule like “strip the first `0` and prepend the country code”. The meaning of leading digits depends on the numbering plan; in some cases, a leading `0` is a required part of the international number.

`00` is not the international dialing prefix everywhere. A product may support dialing prefixes given an explicit origin context, or choose a simpler policy: require the `+` form for international numbers. The examples in this lesson adopt the second policy and reject inputs starting with `00`.

Extensions, `ext` strings, pause characters, and `tel:` URI syntax do not belong in an SMS-receiving identifier here. Do not strip the extension and silently accept the remaining digits. If the product supports voice-call recovery or enterprise numbers, a separate data type and policy are required.

## 4. A Well-Bounded Normalization Pipeline

```mermaid
flowchart TD
    A[User input and selected country] --> B[Enforce length limits, validate characters and syntax]
    B --> C{Starts with +?}
    C -->|Yes| D[Parse international number]
    C -->|No| E[Require explicit country context]
    E --> F[Parse national number]
    D --> G[Validate number and product policy]
    F --> G
    G --> H[Format as E.164]
    H --> I[Lookup by normalized number within proper scope]
    I --> J[Apply recovery and anti-abuse policy]
    J --> K[Bind challenge to account and phone binding]
```

### Step 1: Validate Input Boundaries

Enforce length limits before deep processing. Accept only the character set published by the product, such as ASCII digits, a single leading `+`, and specific presentational separators. Reject control characters, newlines, and invisible characters so logs, UI, and parsers cannot interpret them differently.

For Unicode digits, adopt an explicit policy. You can reject them and prompt for re-entry, or map a strictly defined digit set to ASCII prior to parsing. Do not collapse all digit-like characters through an overly broad Unicode transform without evaluating ambiguous cases.

The code snippet below adopts an ASCII-digits-only policy. This is an example choice, not a mandatory property for every multilingual interface.

### Step 2: Strip Only Permitted Separators

Never strip all non-digit characters wholesale:

```java
// Do not use this to normalize phone number identifiers.
String digits = raw.replaceAll("[^0-9]", "");
```

This strips `+`, hides inputs containing letters or extensions, and loses which country a national number belongs to. For example, a string with an `ext 123` suffix can be turned into a longer digit sequence with no trace that the original input was unsupported.

### Step 3: Parse with a Library Backed by Numbering Plan Metadata

Libraries such as libphonenumber help parse prefixes, lengths, and number patterns by region. Distinguish between:

- **Structurally possible:** mostly based on length and general structure.
- **Valid per metadata:** conforms to the rules known by that library version.
- **Currently assigned and routable:** cannot be confirmed by a parser alone.
- **Receives SMS and controlled by the requester:** requires proof during challenge delivery and verification.

A parser may be more permissive than product policy, such as accepting characters or notations the UI does not intend to support. Therefore, boundary validation must occur before calling the library, and library outputs must still pass application policy.

### Step 4: Produce a Single Canonical Value

Format the parsed number to E.164. From this point onward, lookup, rate limiting, and destination selection must use that same value or the resolved binding record. Never allow downstream components to re-normalize from the raw string using different rules.

If the input cannot be interpreted unambiguously, ask the user to re-enter it or select a country. Do not auto-correct the number based on which account the system wants to find.

## 5. Input Behavior Examples

The table below illustrates the example policy: national numbers require a country; only ASCII digits are accepted; spaces, hyphens, and dots are supported; international numbers use `+`.

| Input | Selected Country | Expected Result |
|---|---|---|
| `090 123 4567` | `VN` | Normalized to `+84901234567` if it passes metadata checks |
| `090-123-4567` | `VN` | Same normalized value as above |
| `+84 90 123 4567` | Not needed | Parsed as international number, same normalized value |
| `0901234567` | None | Prompt to select country; do not probe multiple regions |
| `0084 90 123 4567` | `VN` | Prompt to enter in `+84...` format per example policy |
| `+84 090 123 4567` | Any | Reject if parser would have to drop an extra digit to build the canonical number |
| `0901234567 ext 123` | `VN` | Reject because extensions are unsupported |
| `+84•••••4567` | Any | Reject because this is a masked number |
| String containing newline or invisible characters | Any | Reject at input boundary |
| Digit-only string exceeding max length | Any | Reject before account lookup |

Parsing outcomes depend on library metadata. Do not use these examples as proof that a real number exists or can receive SMS.

## 6. Java Example: Creating a Normalized Value at the System Boundary

The following snippet illustrates a normalization boundary using the libphonenumber API. A project must declare the corresponding dependency; the snippet omits dependency configuration, database lookup, and OTP issuance logic.

The `64`-character input limit and the region set `VN`, `US`, `GB` reflect the illustrative policy. In production, supported regions must be configured per product scope. The example uses `String.strip()`, available since Java 11.

```java
import com.google.i18n.phonenumbers.NumberParseException;
import com.google.i18n.phonenumbers.PhoneNumberUtil;
import com.google.i18n.phonenumbers.Phonenumber.PhoneNumber;

import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class RecoveryPhoneNormalizer {
    private static final PhoneNumberUtil PHONES =
            PhoneNumberUtil.getInstance();

    private static final Set<String> SUPPORTED_REGIONS =
            Set.of("VN", "US", "GB");

    // '+' may appear only once at the start.
    // Reject parentheses, letters, extensions, tabs, or Unicode digits.
    private static final Pattern INPUT =
            Pattern.compile("\\+?[0-9][0-9 .-]*");

    private static final Pattern E164 =
            Pattern.compile("\\+[1-9][0-9]{1,14}");

    public record NormalizedPhone(String e164) {}

    public NormalizedPhone normalize(String raw, String selectedRegion) {
        if (raw == null || raw.length() > 64) {
            throw invalidInput();
        }

        // Allow only U+0020 as presentational whitespace in raw.
        // Check before strip so tabs or newlines are not masked.
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            boolean allowed = (c >= '0' && c <= '9')
                    || c == '+' || c == ' ' || c == '.' || c == '-';
            if (!allowed) {
                throw invalidInput();
            }
        }

        String input = raw.strip();
        if (!INPUT.matcher(input).matches()) {
            throw invalidInput();
        }

        // Remove only the three allowed separators, preserving '+'.
        String compact = input.replace(" ", "")
                .replace(".", "")
                .replace("-", "");

        if (compact.startsWith("00")) {
            throw new IllegalArgumentException(
                    "Please enter international numbers starting with +");
        }

        boolean international = compact.startsWith("+");
        String parseRegion = "ZZ";
        if (!international) {
            parseRegion = requireSupportedRegion(selectedRegion);
        }

        try {
            PhoneNumber number = PHONES.parse(compact, parseRegion);
            if (number.hasExtension() || !PHONES.isValidNumber(number)) {
                throw invalidInput();
            }

            String numberRegion = PHONES.getRegionCodeForNumber(number);
            if (!SUPPORTED_REGIONS.contains(numberRegion)) {
                throw new IllegalArgumentException(
                        "Numbering region is not supported");
            }

            String e164 = PHONES.format(
                    number, PhoneNumberUtil.PhoneNumberFormat.E164);
            if (!E164.matcher(e164).matches()) {
                throw invalidInput();
            }

            // For international input, disallow silent digit insertion/removal
            // by the parser. E.g., +84 090... must not auto-correct to +84 90...
            if (international && !compact.equals(e164)) {
                throw invalidInput();
            }

            return new NormalizedPhone(e164);
        } catch (NumberParseException exception) {
            // Do not include raw in error messages or logs here.
            throw invalidInput();
        }
    }

    private static String requireSupportedRegion(String selectedRegion) {
        if (selectedRegion == null) {
            throw new IllegalArgumentException("Country selection is required");
        }
        String region = selectedRegion.strip().toUpperCase(Locale.ROOT);
        if (!SUPPORTED_REGIONS.contains(region)) {
            throw new IllegalArgumentException("Country is not supported");
        }
        return region;
    }

    private static IllegalArgumentException invalidInput() {
        return new IllegalArgumentException("Invalid phone number");
    }
}
```

Using `record` requires Java 16 or later; on Java 11, substitute a standard immutable class. Error helpers describe only syntax or support-scope issues and reveal nothing about whether an account exists.

The `compact.equals(e164)` check applies only to international inputs already starting with `+`. National numbers require prefix conversion per their numbering plan, so they cannot be required to match the international string verbatim.

Being in the supported-region list does not prove a number can receive SMS. Line-type classification (mobile, landline, or VoIP), if used, belongs to a separate policy layer. Do not infer requester trustworthiness solely from line type or parsing output.

## 7. Data Model: A Phone Number Is a Lifecycle-Bound Link

Do not use a phone number as the user's primary key. An account should have a stable internal identifier, while a phone number is a contact method that can be added, verified, replaced, or revoked.

A conceptual model for recovery bindings:

```text
account_phone_binding
  binding_id
  account_id
  tenant_id
  phone_e164_encrypted
  phone_lookup_hmac
  lookup_key_version
  binding_version
  state                 # PENDING, VERIFIED, REVOKED
  verified_at
  changed_at
  normalization_policy_version
```

This is an illustrative model, not a requirement for every system to have these exact fields.

- `binding_id` identifies a single link between a phone number and an account.
- `binding_version` changes whenever recovery-relevant information or state changes.
- `verified_at` records when control over the number was proven, not that control lasts forever.
- The normalization policy version helps trace which rules produced the data during investigations or migrations.

### 7.1. How Many Accounts Can One Number Bind To?

This is a business policy decision, not an automatic consequence of E.164. If a number may serve as a recovery identifier for only one account within a tenant, enforce a database uniqueness constraint across the appropriate scope and states. Never rely solely on a pre-write select query, because two concurrent requests can still create duplicates.

If the product allows sharing a number across multiple accounts, the number alone cannot uniquely select the recovery account. Additional identifiers or an account-selection flow after an appropriate verification level are required. Never pick the first record or expose the account list immediately when the user enters a number.

A phone number colliding with an existing number never authorizes automatically merging accounts. Shared numbers, recycled numbers, and entry mistakes make such assumptions dangerous.

### 7.2. Personal Data and Lookup Keys

If there is no need to retain the raw input, do not store it. The normalized number remains personal data; access controls, retention limits, and log exclusion are required. Masking a number for display does not anonymize the underlying record.

If lookup is needed while minimizing plaintext phone numbers in indexes, a deterministic HMAC key can be used:

```text
lookup_key = HMAC(
    secret_key,
    encode("recovery-phone", tenant_id, phone_e164)
)
```

`encode` must enforce unambiguous field boundaries, such as length-prefixed encoding; avoid ambiguous string concatenation. Including tenant in the formula is appropriate only when product uniqueness and lookup are scoped per tenant.

Do not rely on unkeyed hashes of phone numbers as a strong protection: phone number spaces can be brute-forced by region and pattern. HMAC requires a secret key managed separately from the data. HMAC also does not hide duplicate relationships within an index.

To send SMS, the system still needs an authorized destination number, such as via an encrypted field. HMAC key rotation requires a versioning and data-migration strategy so lookups are not broken and duplicate bindings are not introduced.

## 8. Binding Normalization to Recovery Challenges

A critical flaw is verifying an OTP for one destination and then reading the `phone` field from the final request to decide which account to update. A user could tamper with that field, or the account could have changed its number while the challenge was still valid.

A secure flow anchors the target on the server side:

1. Normalize the input number once at the API boundary using the shared policy.
2. Look up within the proper tenant and apply the product's account-selection rules.
3. Select only bindings eligible for recovery; a `PENDING` record never automatically becomes a trusted channel.
4. Create a challenge bound to `account_id`, `binding_id`, `binding_version`, purpose, and expiration. Lock the delivery destination from the server's binding record.
5. Enforce rate limits before sending. Compare the actual delivery target against the locked destination; do not re-pass it through a separate provider normalization using a different default region.
6. Upon code submission, look up the challenge by an unpredictable identifier. Do not accept a replacement phone number or account from the client.
7. Verify the code, expiration, remaining attempts, binding state, and version. If the binding changed or was revoked, the challenge is no longer valid.
8. Consume the challenge once using an atomic update, ensuring binding changes cannot race between verification and granting recovery privileges.
9. Issue a scoped recovery privilege strictly for the specified purpose. Perform password change, MFA replacement, or login restoration only after required risk evaluations.

Example server-side challenge object:

```text
challenge_id: unpredictable random value
account_id: selected account
binding_id: selected phone binding
binding_version: version at challenge creation
purpose: RECOVER_PASSWORD
expires_at: expiration timestamp
attempts_remaining: remaining verification attempts
consumed_at: unused or consumption timestamp
```

For short OTPs, beyond attempt limits, design proper verifier storage such as keyed HMAC. An unkeyed hash of a short code offers weak protection upon data exposure because the entire code space can be exhausted. Lifetimes, attempt limits, and send quotas are risk-policy parameters and are never replaced by phone normalization.

After recovery completes, revoking old sessions, refresh tokens, or open recovery privileges may be necessary depending on the change type and threat model. An SMS code does not automatically grant permission to bypass all protections on an account with MFA or passkeys enabled.

## 9. Anti-Abuse Without Disclosing Accounts

### 9.1. Normalize Before Computing Destination Quotas

If quotas key on raw strings, inputs `0901234567`, `090 123 4567`, and `+84 90 123 4567` can create three separate counters for the exact same destination. After normalization, they must converge to the same destination key under policy scope.

Combine multiple dimensions: normalized destination, resolved account if known, request source, appropriate device or session signals, and global sending budgets. Limiting solely by phone number can be abused to block real users from receiving codes; limiting solely by IP can disrupt shared networks or be bypassed via distributed sources.

Invalid or oversized inputs still require edge rate limiting before a normalized number exists. Do not wait for parsing and lookup to succeed before enforcing anti-abuse controls.

### 9.2. Distinguish Syntax Errors from Account Existence

You may report “please select a country” or “invalid phone number format” prior to lookup. These errors concern input syntax, not account existence.

Once input has a supported shape, the recovery initiation response should avoid publicly distinguishing “no account”, “unverified number”, or “code sent to this account”. A suitable message could be:

> If the information matches an eligible account, instructions for the next step will be sent.

Review HTTP status codes, JSON fields, response timing, masked-number display, and SMS provider feedback. Never let internal errors or delivery details leak account existence via an alternate branch. This design does not mean sending SMS for every syntactically valid input.

### 9.3. Logging and Customer Support

Prefer logging request ID, normalization error category, policy version, and permitted internal identifiers. Avoid logging raw phone numbers in exceptions, URLs, or metric names. If a deterministic correlation key is needed for investigation, use a purpose-scoped HMAC with corresponding access controls.

Support staff must not bypass normalization by searching for “similar numbers” and changing recovery channels. Access to support tools and binding modifications must leave an audit trail.

## 10. Scenarios: Formatting Variations and Ownership Changes

### 10.1. Multiple Formatting Variants of the Same Number

An account has verified `+84901234567`. The user enters `090-123-4567` and selects `VN` during forgot-password.

The system normalizes it to `+84901234567`, finds the eligible binding in the proper tenant, counts quotas against that same canonical number, and creates a challenge for that binding. Another request using `+84 90 123 4567` must share the same destination quota. When the user submits the code, the account is resolved from the challenge rather than re-looked up from a client-sent phone field.

If the account changes its phone number before the code is confirmed, the binding version no longer matches. The old challenge must be rejected even if the submitted code is correct. Version comparison must be enforced within the same transaction or equivalent concurrency control as challenge consumption.

### 10.2. Recycled or Hijacked Numbers

After some time, the former owner stops using the number. A new subscriber can receive SMS sent to the exact same E.164 string. Normalization remains completely accurate, yet concluding “this person is the previous account owner” may be wrong.

Therefore, the ability to receive a code now is only one piece of evidence. For sensitive actions like replacing MFA, replacing passkeys, or recovering long-dormant accounts, the system needs policy considering additional registered factors, trusted devices, risk signals, waiting periods, or supplemental verification workflows. Signals such as SIM swap or carrier porting, when obtained from a legitimate source, assist risk evaluation; they do not by themselves establish conclusive identity proof.

A new number entered during the recovery request itself must never replace a registered channel merely because the requester received an OTP on the new number. Verifying a new number and proving rights to an existing account are two separate things.

## 11. Behavioral Verification and Policy Changes

The scenarios below serve as test design criteria for normalization and integration. They do not replace testing SMS delivery in an authorized environment.

| Scenario Group | What Must Be Proven |
|---|---|
| Multiple supported separators | Same number and region yield the same E.164 |
| Re-normalizing a canonical value | `normalize(e164)` still returns that exact E.164 |
| National number missing region | Does not guess a country or probe multiple accounts |
| Two numbers sharing a suffix | Not treated as the same identifier |
| Input with letters, extensions, invisible chars | Not turned into an apparently valid number |
| International number with extra invalid national prefix | Not silently fixed by the parser past strict policy |
| Same number across multiple tenants | Respects product lookup domain and uniqueness rules |
| Two concurrent binding requests | Data constraints prevent unauthorized duplicate states |
| Same destination with multiple formatting variants | Does not multiply allowed SMS send count |
| Number changed after code issuance | Old challenge cannot verify against the new binding |
| Two concurrent code confirmations | Only one challenge consumption succeeds |
| Valid number without an account | Public response reveals no observable difference |

Numbering plan metadata and product policies can evolve. When upgrading libraries or adjusting normalization, evaluate the impact on stored data; never blindly re-normalize everything and overwrite verified bindings.

A controlled migration must identify values whose outcomes change, detect collisions, preserve account identities, and decide which cases require re-verification. Never merge accounts to resolve collisions. For still-valid challenges, preserve locked destinations or proactively cancel them per policy, avoiding mid-flight destination swaps.

Storing policy versions and centrally managing normalization across services helps trace discrepancies. If APIs, background jobs, and support tools use different rules, canonical values cease to be a reliable contract.

## 12. Design Takeaways

Phone number normalization produces a consistent technical identifier. It helps locate the right binding, enforce quotas against the right destination, and bind verification proof to the right recovery request.

Good design maintains three clear boundaries: **a structurally valid number**, **a number verified for the account**, and **a requester currently holding sufficient proof to recover the account**. Only when these layers are enforced alongside single-use tokens, anti-abuse, and session management does a phone number safely contribute to the recovery flow.
