# Password length — Password Length

Password length is the number of characters that the system actually includes in verifying the user's secret. A meaningful policy must specify the minimum length, maximum length, how characters are counted, and how input is processed across the entire authentication flow.

In an Identity and Access Management (IAM) platform, this policy protects one authentication factor. It does not determine which resources a user may access, nor does it by itself replace MFA, session management, or the principle of least privilege. An account with a long password still requires appropriate permission and access lifecycle controls.

After this lesson, learners will be able to choose well-founded length limits, explain why a long password can still be easy to guess, handle Vietnamese and Unicode consistently, and identify points where a system only checks part of a password.

## 1. What Does Length Protect Against?

An attacker can attempt to guess passwords in two main ways:

| Scenario | What Does the Attacker Do? | Role of Length |
| --- | --- | --- |
| Online guessing | Sends many sign-in requests to the service | Makes guessing harder when the secret is well chosen; rate limiting is still required |
| Offline guessing | Obtains hash data and tests candidates on their own infrastructure | Increases search cost when there is sufficient unpredictability; hash algorithm and cost parameters remain critical |
| Credential stuffing | Reuses account and password pairs leaked elsewhere | Does not protect if the user reused the exact leaked password |
| Phishing for passwords | Tricks the user into supplying the secret to a fake site | Does not prevent the user from sending the full password to the attacker |

The last two scenarios show the limits of a length policy: once the attacker knows the secret, they do not need to guess it. When evaluating an IAM design, one must ask both "is the password hard to guess?" and "how does the system prevent use of a stolen secret?".

### Conditional Mathematical Model

If each character is chosen **randomly, independently, and uniformly** from a set of `R` characters, a password of length `L` has a selection space of:

```text
Number of possibilities = R^L
Generation entropy = L × log2(R) bits
```

Holding the generation method fixed, adding one character multiplies the number of possibilities by `R`. However, this formula describes a random generation process, not an automatic measurement for any string a user types.

A long familiar sentence, a company name followed by the current year, or a single character repeated many times does not have unpredictability equivalent to a random string of the same length. Similarly, four words chosen by a user following a familiar story differ from four words chosen independently by a generator from a word list.

Mathematical example: independently choosing four words from a `7,776`-word list yields about `4 × log2(7,776) ≈ 51.7` bits of entropy for the **generation process**. That figure does not apply to an arbitrary four-word sentence and does not directly yield cracking time. Cracking time also depends on the hash algorithm, resources, and the attacker's knowledge.

Strings appearing in documentation or public examples are not secrets to use for real accounts.

## 2. Choosing Minimum and Maximum Lengths

NIST SP 800-63B-4, section 3.1.1.2, specifies:

| Case | Requirement or Recommendation |
| --- | --- |
| Password is the sole authentication factor | Minimum 15 characters — `SHALL` |
| Password used only in an MFA flow | May be shorter, but minimum 8 characters — `MAY` and `SHALL` |
| Maximum supported length | Should allow at least 64 characters — `SHOULD` |

NIST requires counting each Unicode code point as one character and verifying the full password without truncation. This is a requirement within the scope of NIST guidance, not a claim that every system has the same legal obligation. [Source: NIST SP 800-63B-4, Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

When applying this to a product, actual sign-in paths must be identified. An "MFA enabled" toggle in the UI does not prove every sign-in completes two factors. For instance, if a legacy API issues sessions from username and password alone, that path still allows single-factor password authentication.

A simple implementation choice is applying a 15-character minimum to all new passwords, regardless of whether an account has MFA yet. This is a design decision in the example, not a requirement to raise all MFA passwords to the same threshold.

For administrative accounts, increasing length alone does not solve high-privilege risks. Privilege decisions must be paired with appropriate MFA, session limits, and controls over sensitive actions.

### Why Not Set the Maximum Too Short?

A low maximum limit can reject passwords created by password managers or memorable passphrases. For example, if only 16 characters at most are allowed, a user with a 32-character random secret will have to create another secret to use the service.

Conversely, accepting arbitrarily long input incurs transmission, parsing, and processing costs. Two limits must be separated:

- **Business limit:** the number of code points allowed when setting a password, such as a maximum of 128 in this lesson's example.
- **Resource limit:** HTTP body size, memory, or input amount before processing, to reject oversized requests early.

The value 128 and specific resource limits are system choices. They must be tested against the hashing library, protocols, and supported clients.

## 3. Characters, Code Points, and Bytes Are Three Different Units

In Vietnamese applications, two visually identical strings can have different Unicode representations. Some emojis also occupy more code units than an ASCII letter.

| Unit | Meaning | Where Used? |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit in Java string representation | String indexing and `String.length()` |
| Unicode code point | A Unicode code value; a character outside the BMP requires two UTF-16 code units | Counting length under the policy under consideration |
| UTF-8 byte | Size after encoding into bytes | Data transmission and hashing library input |
| Grapheme cluster | A sequence of characters that users generally perceive as a single displayed character | UI presentation; not identical to code points |

Java uses UTF-16 for `String`. Therefore, `length()` is not always equal to the number of code points. The `codePointCount()` method counts code points in the specified range. [Source: Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)

```java
String sample = "A😀é";

int utf16Units = sample.length();                    // 4
int codePoints = sample.codePointCount(0, sample.length()); // 3
int utf8Bytes = sample.getBytes(
        java.nio.charset.StandardCharsets.UTF_8).length;   // 7
```

If the UI shows "15 characters reached" based on a unit different from the backend's, users may be rejected after submitting the form. The UI counter must use the same definition as the server; the server remains the authority deciding input acceptance.

### Unicode Normalization Must Be Consistent

The letter `é` can be represented by a single code point `U+00E9`, or by `e` followed by a combining acute accent `U+0301`. NFC brings canonically equivalent representations into the appropriate composed form. NFC does not mean stripping Vietnamese diacritics, converting uppercase to lowercase, or removing spaces. [Source: Unicode UAX #15](https://www.unicode.org/reports/tr15/)

```java
String composed = "\u00E9";
String decomposed = "e\u0301";

String a = java.text.Normalizer.normalize(
        composed, java.text.Normalizer.Form.NFC);
String b = java.text.Normalizer.normalize(
        decomposed, java.text.Normalizer.Form.NFC);

boolean sameAfterNormalization = a.equals(b); // true
```

`java.text.Normalizer` provides Unicode normalization forms, including NFC. [Source: Java SE 21 — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)

NIST recommends NFC before hashing if Unicode is accepted. [Source: NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

In the illustrative design below, length counting occurs **after NFC**. Registration, password reset, and sign-in must use the same representation rules for the same credential version. If registration normalizes while sign-in keeps the raw input string, two visually identical entries can still produce different bytes for verification.

Do not add `trim()`, `strip()`, lowercasing, or diacritic stripping to a shared input-handling helper. Those operations can collapse different secrets into the same input without the user's knowledge.

## 4. The Entered Length Must Be the Verified Length

A form allowing 128 characters does not prove the system checks all 128 characters. The entire pipeline must be inspected:

```text
Client → HTTP/API → Unicode handling → policy check → encoding → hash library
```

If a component truncates the string along the way, the truncated portion contributes nothing to the secret the system verifies. Two passwords differing at the tail could be treated as identical.

Bug example:

```java
// Wrong: claims to accept the whole password but only uses the first 16 code units.
String shortened = password.substring(0, Math.min(password.length(), 16));
```

With this bug, `two_strings_with_same_prefix_A` and `two_strings_with_same_prefix_B` go into the same hash input. Raising the UI limit does not fix that bug.

One case requiring attention is bcrypt: many implementations have a 72-**byte** input limit. Never mistake 72 bytes for 72 Unicode characters, or silently discard what exceeds the limit. [Source: OWASP Password Storage Cheat Sheet — Input Limits of bcrypt](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#input-limits-of-bcrypt)

If a system uses a library with a byte limit, the implementation team must resolve compatibility between the policy's promise and the library's actual capability. Setting a 64-Unicode-character maximum does not automatically guarantee the input fits within 72 bytes. Algorithm migration or credential format solutions must be designed and tested separately; do not fix this by truncating the string or arbitrarily chaining an extra hash step.

## 5. Java Example: Checking Length When Setting a Password

The following example illustrates the policy for a **new password**:

- Minimum 15, maximum 128 code points after NFC.
- Reject oversized input before normalization.
- Reject invalid UTF-16 strings before encoding.
- Preserve uppercase, lowercase, diacritics, and spaces aside from the declared NFC transformation.

```java
import java.text.Normalizer;

public final class PasswordLengthPolicy {
    private static final int MIN_CODE_POINTS = 15;
    private static final int MAX_CODE_POINTS = 128;

    // Example resource limit, not maximum password length.
    private static final int MAX_RAW_UTF16_UNITS = 4096;

    private PasswordLengthPolicy() {
    }

    public static String prepareForEnrollment(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Password is required.");
        }
        if (raw.length() > MAX_RAW_UTF16_UNITS) {
            throw new IllegalArgumentException("Input is too large.");
        }

        requireValidUtf16(raw);
        String normalized = Normalizer.normalize(raw, Normalizer.Form.NFC);
        int length = normalized.codePointCount(0, normalized.length());

        if (length < MIN_CODE_POINTS || length > MAX_CODE_POINTS) {
            throw new IllegalArgumentException(
                    "Password must be between 15 and 128 Unicode characters after NFC.");
        }
        return normalized;
    }

    private static void requireValidUtf16(String value) {
        for (int i = 0; i < value.length(); i++) {
            char current = value.charAt(i);
            if (Character.isHighSurrogate(current)) {
                if (i + 1 >= value.length()
                        || !Character.isLowSurrogate(value.charAt(i + 1))) {
                    throw new IllegalArgumentException("Invalid Unicode.");
                }
                i++;
            } else if (Character.isLowSurrogate(current)) {
                throw new IllegalArgumentException("Invalid Unicode.");
            }
        }
    }
}
```

The return value is prepared input for subsequent steps to check and hash; it is not data permitted to be stored as plaintext. The function also does not yet perform common/compromised-password screening, rate limiting, MFA, or session management.

Surrogate checking avoids situations where an encoder replaces malformed Unicode data with replacement characters, making the actual secret differ from the original input. At the HTTP/JSON boundary, how to reject malformed encoding must also be defined; this helper only handles a `String` already received by the application.

The constant 4096 caps the amount of data the helper continues processing; it does not replace request limits at the gateway or server. The example also assumes the subsequent hashing path can fully process all accepted passwords.

### Why Not Use This Same Function for Every Sign-In?

Suppose a legacy account was created when the policy allowed 10 characters. Later the service raised the minimum to 15. If the sign-in endpoint calls `prepareForEnrollment()`, users could be rejected before the system even verifies their existing secret.

Two purposes must be implemented explicitly:

| Operation | How Length Is Applied |
| --- | --- |
| Registration, password setting, or password change | Apply the current enrollment policy before storing the new credential |
| Sign-in with an existing credential | Process according to that credential's representation rules and algorithm, then verify; do not blindly apply the new minimum |
| Raising policy for legacy accounts | Define migration after successful verification or via a controlled recovery flow |

If legacy data did not use NFC, do not normalize new inputs and compare them against old hashes across the board. Processing-version metadata may be needed to know which credential was created with which rules. Only change rules after a valid verification/migration flow; new password hashes cannot be recomputed from old hashes without the original secret.

## 6. User Experience Must Support the Policy

A helpful message is: "Use 15 to 128 characters. You may use spaces and a password manager." If the system counts by NFC and code points, the UI counter must reflect the same calculation.

OWASP recommends supporting password managers and allowing pasting into password fields. This helps users use tool-generated secrets rather than having to retype every character. [Source: OWASP Authentication Cheat Sheet — Password Managers](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#password-managers)

Length is an acceptance condition, not a certificate of "absolute security." On a password-creation form, "not long enough" messages can be distinguished from "this password is too common" messages. NIST requires checking the entire proposed password against a blocklist when setting or changing a password. [Source: NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)

Do not log the full password to investigate character-counting bugs. Error codes, policy versions, and aggregate operational information may be logged. If a form reports sufficient length yet the server rejects it, reproduce with dummy data of the same Unicode pattern rather than asking the user to send their real secret.

## 7. Application Scenario in an IAM System

A company has an employee portal, a mobile app, and a centralized authentication service. The web portal has MFA enabled, but the legacy mobile app can still obtain tokens using only a password.

The development team considered lowering the minimum for all accounts because "the system already has MFA." When auditing token-issuance paths, they discovered that assumption did not hold for the legacy app. Length decisions must be based on how the credential is actually used, not merely the status displayed on the web portal.

The team chose a uniform minimum of 15 code points for new passwords and a maximum of 128. During compatibility testing, they found the legacy backend had a 72-byte limit at the hashing step. Thus, before publishing the new policy, they had to resolve the hashing path and credential migration plan. A UI accepting 128 characters is not sufficient to conclude the backend supports the policy.

For SSO sign-in through an identity provider (IdP), passwords managed by the IdP are not sent back to the SSO-consuming application to re-check length. The application must identify who owns the credential policy. If local fallback accounts remain, the local sign-in path is a separate scope to manage.

This scenario connects three IAM concerns: where identities are managed, which authentication paths can issue sessions, and each component's ability to enforce policy.

## 8. Meaningful Test Cases

The table below is an illustrative dataset to test the design in section 5. "Passes length check" does not mean it is permitted as a real password; other checks may still reject it.

| Input or Scenario | Expected Result | Bug That Can Be Caught |
| --- | --- | --- |
| `"a".repeat(14)` | Rejected as too short | Wrong minimum boundary |
| `"a".repeat(15)` | Passes length check alone | Confusing minimum 15 with greater than 15 |
| `"a".repeat(128)` | Passes length check alone | Wrong maximum boundary |
| `"a".repeat(129)` | Rejected, not truncated to 128 | Silent data truncation |
| `"😀".repeat(8)` | Rejected: 8 code points despite 16 code units | Using `String.length()` for policy |
| `"e\u0301".repeat(15)` | NFC becomes 15 `é` code points; passes length check alone | Counting at a different time than normalization |
| Leading or trailing spaces | Handled per published policy, not auto-trimmed | Unexpected secret modification |
| Two inputs differing only at the tail | Only the exact set secret verifies successfully | Silent limit in client, API, or hash library |
| Unpaired surrogate, e.g. `"\uD800"` | Rejected as invalid Unicode | Replacement encoding altering input |
| Valid legacy account password shorter than new minimum | Handled per migration plan, not blocked by enrollment function | Applying new policy at the wrong stage |

An important integration test is setting a password with a distinct tail, then attempting to sign in with a string sharing the same prefix but a different tail. This test must run through the application's actual hashing and verification path. Testing only the form or the character-counting function will not catch a library dropping the trailing portion.

## 9. Key Takeaways

Length is effective when the added portion creates unpredictability and is verified in full by the system. Policy must have the same meaning across the UI, API, Unicode processing, and hashing step.

When deploying in IAM, one must know which system owns the credential, which paths can issue sessions, and how legacy accounts migrate. Raising the minimum is a credential lifecycle change, not just editing a number in a form.

## References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management, section Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
- [Java SE 21 — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)
