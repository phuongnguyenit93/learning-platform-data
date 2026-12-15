# Password breach check — Compromised Password Screening

## 1. Why Does IAM Need Compromised Password Screening?

A user creates an account on a learning portal with a long password containing uppercase letters, lowercase letters, digits, and special characters. The password passes the complexity checker, yet that person used that exact password on a service that once suffered a data breach. An attacker can replay the collected login credentials without needing to break the learning portal's hashing algorithm.

**Password breach check** is checking a candidate password against a set of passwords known to have been exposed. In an Identity and Access Management system, this check helps prevent a publicly exposed secret from continuing to become a valid credential.

This lesson belongs to the Password authentication chapter of the IAM platform. Its scope is protecting password setup and usage in the account lifecycle, while connecting that decision with MFA, session management, account recovery, and auditing. A password passing the check does not decide which roles or permissions the user is granted; RBAC, ABAC, and the principle of least privilege remain enforced independently.

After this lesson, learners will be able to:

- Distinguish compromised password screening from strength checks and searching for accounts in breaches.
- Describe how lookup using a partial hash value limits secret disclosure.
- Design check results with explicit error states.
- Place the check step properly within registration, password change, and password reset.
- Build operational policies for when the data source or lookup service is unavailable.

## 2. What Does the Check Result Tell Us?

### 2.1. Three Different Questions

| Mechanism | Question Answered | Limitation |
|---|---|---|
| Strength check | Is the password easy to guess according to recognized patterns? | Strength estimation does not prove the password has not been exposed. |
| Compromised password check | Is this password value present in the data source being checked? | Does not identify which account used it. |
| Searching email in breach data | Is the email address associated with a known breach? | Does not prove the current password matches a breached password. |

A password found in a dataset may have been used by many people. Do not infer that the current user caused an incident, that their account is definitely compromised, or that our own system just suffered a breach.

Conversely, not finding it reflects only the limits of the data source at check time. A newly stolen password, a weak password not yet appearing in the dataset, or a password containing easily guessed personal information can still pass this step.

### 2.2. Result Model Must Have Three States

| State | Condition | Meaning for Business Logic |
|---|---|---|
| `KNOWN_COMPROMISED` | Successfully checked and a real record matching the password was found | Reject for use as a new password. |
| `NOT_FOUND` | Successfully checked, valid data, and not found | Proceed to or continue remaining checks. |
| `UNAVAILABLE` | Timeout, network error, data source error, or invalid response | Apply the defined outage policy. |

A function returning only `true` or `false` easily lumps service errors into the not-found result. When that happens, the system may accept a password that was never actually checked.

If the source provides an occurrence count, that number is data about the observed corpus. It is not the probability of account takeover and not the number of unauthorized sign-ins into the application. With a policy blocking breached passwords, a single real match is enough to reject; there is no need to wait for a high prevalence threshold.

## 3. Placing the Check in the Password Lifecycle

According to [NIST SP 800-63B, section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver), when setting or changing a password, the system checks the entire candidate password against a blocklist containing common, expected, or compromised values. If blocked, the user needs an explanation of why and guidance to pick another value. This is the basis for treating breached password data as an input to password policy alongside other suitable rules.

### 3.1. When Checks Should Occur

| IAM Flow | Password to Check | Ordering Notes |
|---|---|---|
| Account registration | New password | Check before storing the credential and completing activation. |
| Password change | New password | Verify permission to make the change first, then evaluate the candidate. |
| Password reset | New password | Verify token or recovery proof before accepting the change. |
| Admin-issued temporary password | Issued value, if the model uses one | Centralized policy must cover administrative paths as well. |
| Successful sign-in | Just-verified password, if a re-check policy exists | Clearly specify how to restrict the session and require remediation when risk is detected. |

Client-side UI checking gives early feedback, yet the backend must enforce the final decision. A mobile app, admin endpoint, or legacy API can bypass browser logic.

### 3.2. Illustrative Password-Change Flow

```mermaid
flowchart TD
    A[Receive password-change request] --> B[Verify session and credential-change permission]
    B --> C[Check input rules and resource limits]
    C --> D[Check against blocklist and compromised-password data]
    D --> E{Result}
    E -->|Compromised| F[Reject and guide choosing another password]
    E -->|Not found| G[Create password verifier with suitable KDF]
    E -->|Unable to check| H[Apply outage policy]
    G --> I[Save credential and update account state]
    I --> J[Apply session policy and log audit event]
```

Proceed to storing the credential only when all mandatory checks pass. If the decision is to defer, the current password remains valid per account state; the system does not write half a change and wait for the lookup service to recover.

Do not hold a database transaction or row lock open while waiting on an external network call if the architecture can avoid it. After the check finishes, the write step must re-verify that the session, permissions, and credential version remain valid so a stale request does not overwrite a newer change.

### 3.3. SSO and Workload Cases

For accounts that only sign in via SSO, passwords are usually managed by the identity provider. The relying party does not need to collect passwords additionally just to run a breach check. This policy should be enforced where the credential is owned; fallback local sign-in paths, if any, must still be controlled.

Workload identities using API keys, client secrets, or certificates require dedicated secret management, leak detection, and rotation mechanisms. Never treat a human password dataset as a tool to confirm an API key or private key is still safe.

## 4. Lookup via k-Anonymity

### 4.1. Pwned Passwords Protocol Example

[Pwned Passwords](https://haveibeenpwned.com/API/v3#SearchingPwnedPasswordsByRange) supports lookup by the SHA-1 of the UTF-8-encoded password: send the first 5 hex characters, receive suffixes and occurrence counts, then match locally in the application. The request has the form:

```http
GET /range/{prefix} HTTP/1.1
Host: api.pwnedpasswords.com
Add-Padding: true
```

SHA-1 has 40 hex characters, so the retained portion for matching consists of 35 characters. This API requires no API key. An HTTP 200 response can contain many candidates; a matching suffix must be searched. The padding header adds records with count 0; ignore them. HTTP 404 is not a "clean password" result of the range API. Do not query after every single character the user types. These protocol details are described in the [official API documentation](https://haveibeenpwned.com/API/v3#PwnedPasswords).

### 4.2. Separating Outbound Data from Locally Retained Data

```text
Candidate password
       |
       v
UTF-8 representation per consistent system rules
       |
       v
SHA-1 dedicated to lookup
       |
       +---- prefix ----> Range service ----> Set of suffix:count
       |
       +---- suffix kept in application ------> Exact match
```

The purpose of splitting prefix and suffix is so many candidates share a single lookup value. The service does not directly receive the full value being checked. This reduces disclosed information; privacy levels also depend on traffic volume, logging, and query linkability.

Do not attach email, username, or account ID to URLs, custom headers, or metadata sent to the lookup service. That information is unnecessary to match a password yet can link a query to a specific identity.

### 4.3. Lookup Hashes and Storage Hashes Serve Two Purposes

| Value | Purpose | Desired Lifetime |
|---|---|---|
| Lookup SHA-1 | Create lookup key per data source protocol | Only during required processing time. |
| Salted password verifier with suitable KDF | Verify password for subsequent sign-ins | For the credential's lifecycle in the authentication store. |

Do not use the lookup SHA-1 as a password verifier in the database. Fast computation convenient for lookup does not provide the offline guessing resistance that password storage requires.

Also do not replace SHA-1 in the protocol with Argon2id, bcrypt, or an application-salted hash output: that is a different representation that does not match the keys of the queried dataset. Choice of storage KDF must follow the system's cryptographic policy and deployment constraints; this lesson focuses on the breach-check integration point.

## 5. Password Representation Consistency and Secret Protection

### 5.1. Check the Exact Value the System Will Authenticate

If the check step silently runs `trim()`, lowercases, or strips diacritics, it may check a value different from the credential actually stored. The system would be making a decision about the wrong secret.

A unified representation rule must be defined for registration, password change, reset, and sign-in. If the system normalizes Unicode, both comparison and verifier creation must apply that policy consistently. For legacy accounts, changing representation rules requires a migration plan to avoid breaking sign-in capability.

For example, a trailing space in a password may be a character the user intentionally chose. One endpoint stripping it while another preserves it causes registration and sign-in behavior to diverge. Similarly, do not append newline characters when converting a password into hash input.

### 5.2. Limiting Where the Secret Appears

- Only process passwords in components that need to perform authentication or credential changes.
- Mask password fields in request logs, APM, traces, error reports, and session-replay tools.
- Never log full lookup hashes or candidate suffixes in logs, queues, or history tables.
- Never place passwords in application API query strings, as URLs are frequently logged across many layers.
- Limit how long data is held in memory; avoid copying it to unnecessary objects.

Prefixes are also secret-related data. A single prefix alone does not fully identify a password, yet logs containing prefix, user ID, timestamp, and multiple attempts can reveal additional information. Therefore, do not use prefixes as metric labels or default fields in audit events.

### 5.3. Frontend Aids UX, Backend Owns Policy

If the UI pre-checks, it should wait until the user finishes entering the candidate value and avoid logging intermediate values. The backend still performs or verifies the check via a trusted mechanism. A `passwordChecked=true` flag sent by the client is insufficient evidence.

Do not return range hash sets to components that have no need for them. In an architecture with a centralized policy service, the UI only needs to receive the decision and filtered business messages.

## 6. Java Example: Separating the Checker from the HTTP Client

The Java 17 example below illustrates generating the lookup key, parsing results, and keeping error states separate. `RangeLookup` is the port interface; an HTTP adapter or internal data source implements this port. The passed-in password has already passed size checks and the application's consistent representation rules.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Objects;
import java.util.regex.Pattern;

public final class PasswordBreachChecker {
    public enum Verdict {
        KNOWN_COMPROMISED,
        NOT_FOUND,
        UNAVAILABLE
    }

    public record Result(Verdict verdict, long occurrences) {
        static Result unavailable() {
            return new Result(Verdict.UNAVAILABLE, 0);
        }
    }

    @FunctionalInterface
    public interface RangeLookup {
        // Accepts only prefix; never accepts password or account identifier.
        // Adapter must bound size and verify a successful response.
        String fetch(String prefix) throws IOException, InterruptedException;
    }

    private static final Pattern RANGE_LINE =
            Pattern.compile("[0-9A-Fa-f]{35}:[0-9]+");

    private final RangeLookup lookup;

    public PasswordBreachChecker(RangeLookup lookup) {
        this.lookup = Objects.requireNonNull(lookup);
    }

    public Result check(String candidate) {
        Objects.requireNonNull(candidate);
        String hash = sha1ForLookup(candidate);
        String prefix = hash.substring(0, 5);
        String suffix = hash.substring(5);

        try {
            return parseRange(lookup.fetch(prefix), suffix);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return Result.unavailable();
        } catch (IOException ex) {
            return Result.unavailable();
        }
    }

    static Result parseRange(String body, String targetSuffix) {
        if (body == null || body.isBlank()) {
            return Result.unavailable();
        }

        long matchedCount = 0;
        boolean hasRecord = false;

        for (String line : body.split("\\R")) {
            if (line.isBlank()) {
                continue;
            }
            if (!RANGE_LINE.matcher(line).matches()) {
                return Result.unavailable();
            }

            hasRecord = true;
            long count;
            try {
                count = Long.parseLong(line.substring(36));
            } catch (NumberFormatException ex) {
                return Result.unavailable();
            }

            if (line.substring(0, 35).equalsIgnoreCase(targetSuffix)) {
                matchedCount = Math.max(matchedCount, count);
            }
        }

        if (!hasRecord) {
            return Result.unavailable();
        }
        if (matchedCount > 0) {
            return new Result(Verdict.KNOWN_COMPROMISED, matchedCount);
        }
        return new Result(Verdict.NOT_FOUND, 0);
    }

    private static String sha1ForLookup(String candidate) {
        byte[] encoded = candidate.getBytes(StandardCharsets.UTF_8);
        byte[] digest = null;
        try {
            digest = MessageDigest.getInstance("SHA-1").digest(encoded);
            return HexFormat.of().withUpperCase().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("Lookup digest unavailable", ex);
        } finally {
            Arrays.fill(encoded, (byte) 0);
            if (digest != null) {
                Arrays.fill(digest, (byte) 0);
            }
        }
    }
}
```

### 6.1. Decisions in the Example

`parseRange` scans the entire response before concluding. Even if a matching line was seen, if the rest is malformed, the result is still `UNAVAILABLE`. This handling avoids treating an error response or an accidentally returned HTML page as a valid data source.

A count of 0 does not produce `KNOWN_COMPROMISED`. Numeric data too large to fit in a `long` is also treated as an invalid response. The example does not use substring search, because a hash fragment appearing at an arbitrary position does not prove a matching record.

The pattern preserves the thread interrupt flag after `InterruptedException`, allowing the orchestrating layer to handle task cancellation properly. Missing-algorithm configuration errors are separated from I/O errors; the application should detect and alert on such configuration errors at startup.

Zeroing byte arrays only partially reduces lingering data. Password `String`s, hashes, and temporary objects in Java cannot be guaranteed immediate erasure by this code snippet. In real systems, limit the number of copies, reference lifetimes, and memory-collection exposure beyond operational need.

### 6.2. HTTP Adapter Contract

An adapter implementing `RangeLookup` must ensure:

1. Call only the configured HTTPS endpoint with normal TLS verification.
2. Bound connection timeout, read timeout, and response size before converting to `String`.
3. Treat non-success HTTP statuses as errors, including unexpected HTML responses or redirects.
4. Detect read errors or truncated responses at the transport layer; a syntactically valid partial response could still miss the sought suffix.
5. Apply concurrency limits and retry budgets so upstream errors do not exhaust service threads.
6. Scrub sensitive information in logs, traces, and exceptions; never carry business request content into lookup requests.

The snippet illustrates only the matching core; it does not yet provide an adapter, caching, rate limiting, or credential-store integration. `NOT_FOUND` is meaningful only when both adapter and parser fulfill the contract. The parser alone cannot prove data completeness or freshness simply because lines are syntactically valid.

### 6.3. Business Layer Decides Acceptance

The checker core returns evidence; the policy layer decides the flow action. Pseudocode example for registration:

```text
result = breachChecker.check(candidate)

KNOWN_COMPROMISED:
    reject candidate
    respond with reason and guidance to choose another password

NOT_FOUND:
    continue remaining password conditions
    save credential only when all mandatory conditions pass

UNAVAILABLE:
    use valid internal source if available
    if mandatory check result is still missing, defer completing registration
    return retry message, do not claim password is compromised
```

Do not include `occurrences` in messages as a safety score. If decision reasons need storing, store only the filtered status and applicable policy version.

## 7. Choosing Data Sources and Handling Outages

### 7.1. Remote Lookup and Internal Sources

| Deployment Approach | Benefit | Operational Responsibility |
|---|---|---|
| Remote lookup service | Reduces dataset management effort | Control egress, privacy, timeouts, and network dependencies. |
| Internal dataset | Controls latency and reduces outbound queries | Update, verify source, manage storage, and monitor freshness. |
| Cache or hybrid model | Reduces load and per-request dependency | Define TTL, fallback source, and conditions for stale data use. |

Internal sources must be released as versioned operational data. Download or build the index in a staging area, verify success, then atomically switch the active serving version. A partially downloaded file must never become the official dataset.

If using a Bloom filter for screening, understand that a "possibly present" result can be a false positive. When policy requires a definitive conclusion, confirm against an appropriate reference set before stating the password appeared in the source. A Bloom filter's absence of false negatives applies only to properly loaded elements, not new un-updated data.

### 7.2. Caching the Right Object

Caching result sets by prefix can serve many candidates in the same bucket without retaining individual users' passwords. Caches still require size limits, TTLs, access control, and restrictions on linkage to account identifiers.

Never store plaintext or full candidate SHA-1 values as a personal cache. A `user_id → password_sha1` table for re-checking introduces an extra store of fast hashes, easily abused for offline password guessing if leaked.

Expired caches reflect data from an older point in time. If policy permits temporary use, that must be a staleness-bounded, observable decision and must not be reported as a fresh successful check.

### 7.3. Outage Policy Must Tie to Actions

| Action | Policy Example | What Must Be Preserved |
|---|---|---|
| Setting a new password for a privileged account | Defer if no valid screening source is available | Do not activate a credential when a mandatory condition is missing. |
| Regular account registration | Use unexpired internal source; if absent, ask to retry | Do not turn `UNAVAILABLE` into `NOT_FOUND`. |
| Sign-in with existing credential | Evaluate per sign-in policy and other risk signals | Avoid turning a lookup outage into a total user lockout incident. |
| Password change after signs of takeover | Prioritize prepared fallback source and controlled recovery flow | Do not postpone remediation indefinitely or silently lower requirements. |

The rows above are design examples, not a universal policy for every organization. If a system permits completing certain operations during an outage, it must accurately record that the check did not succeed and define the accepted risk level. Never claim a mandatory check requirement was met without evidence.

Do not enqueue plaintext to re-check later. One re-check option is when the user enters the password at the next valid authentication, with an explicit handling policy; one cannot assume every stored password can be recovered from its verifier.

## 8. User Feedback and Handling Existing Credentials

### 8.1. When Rejecting a New Password

Appropriate message:

> This password has appeared in leaked password data. Please choose another password unique to this account. You can use a password manager to generate and store a new password.

If unable to check:

> Unable to complete the password check right now. Please try again later.

Do not suggest merely appending a number or character to a blocked password. Never display the raw password in notifications, support emails, or confirmation screens. On public endpoints tied to account identifiers, responses must also avoid inadvertently revealing whether an account exists.

### 8.2. When Detecting That a Current Password Is Compromised

If a post-authentication re-check policy detects risk, the system can route the user into a remediation flow: require appropriate additional proof, set a different password, and adjust sessions. Privileged accounts may need sensitive actions restricted during remediation.

Session revocation must align with the actual session model. Changing the password verifier does not automatically invalidate all issued cookies, refresh tokens, or access tokens. It is necessary to define clearly which sessions are revoked and which mechanism enforces that decision.

Never lock an account merely because an unauthenticated caller sent a listed password to an endpoint. Doing so allows an attacker to weaponize the check feature to cause denial of service against other people's accounts.

MFA reduces part of the risk when a password is known, yet does not make a breached password an acceptable choice. Replacing credentials also does not replace auditing suspicious activity, protecting recovery mechanisms, or managing permissions per least privilege.

## 9. Auditing and Operational Monitoring

The system needs sufficient data to know whether policy is enforced and the checking source is operating. An internal event may contain:

```text
event_type: PASSWORD_POLICY_EVALUATED
operation: PASSWORD_CHANGE
decision: REJECTED
reason: KNOWN_COMPROMISED
policy_version: iam-password-policy-v3
source_version: internal-corpus-release-17
```

This is an example event structure, not a requirement to store every password keystroke. Attach internal identifiers only when needed for auditing business logic, applying appropriate retention periods and read permissions. Record the source version value only when the system truly knows it; do not fabricate precision for remote sources.

Useful metrics include ratios of the three states, latency per flow, fallback-source usage counts, and internal data staleness. Metric labels should have bounded cardinality, such as `operation`, `verdict`, `source`; avoid user IDs, hashes, and prefixes.

A period with zero rejections is not necessarily good news: the parser might be broken and always returning not found. Conversely, rising `UNAVAILABLE` counts signal a need to investigate network, adapter, or data-source errors, rather than increasing password-policy difficulty.

## 10. Scenarios to Verify During Implementation

The scenarios below are criteria for integration testing, executable using mock data and mock adapters. There is no need to send real user passwords to test environments.

| Scenario | Expected Result |
|---|---|
| Matching suffix at start, middle, or end of response, positive count | `KNOWN_COMPROMISED`. |
| No matching suffix in complete, valid response | `NOT_FOUND`. |
| Suffix matches only a record with count 0 | Do not treat that record as evidence of compromise. |
| Response uses CRLF or LF | Parser reads lines accurately. |
| Empty response, HTML, wrong suffix length, or malformed count | `UNAVAILABLE`. |
| Count exceeds numeric bounds or truncated transfer | `UNAVAILABLE`. |
| Timeout, thread interruption, or non-success HTTP status | Error classified; not turned into a negative result. |
| Password has Unicode or trailing spaces | Compared value matches credential creation and verification rules. |
| Same password passes through web, mobile, API, and admin | Backend policy enforced per defined scope. |
| Remote source fails and cache expired | Outage policy for the operation executes correctly. |
| Detected as compromised during password change | New credential is not saved and recovery state is not consumed contrary to transaction design. |
| Request logs, traces, and error reporting enabled | No plaintext or candidate hashes appear in collected data. |

For parser unit tests, mock suffixes of 35 hex characters and arbitrary counts can be used. For adapter tests, use a mock HTTP server to control status, latency, size, and truncated responses. Business test outcomes must observe both the decision and whether the credential was actually written.

## 11. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Sending passwords or full hashes to services that do not need them | Discloses extra secret-related information | Choose data-minimizing protocols or internal sources. |
| Interpreting HTTP 200 as password compromised | Falsely rejects batches of candidates | Parse the result set and match accurately. |
| Catching all exceptions and returning `NOT_FOUND` | Silently skips checking when the source errors | Keep `UNAVAILABLE` state and a dedicated policy. |
| Checking only on the frontend | Other API paths bypass policy | Enforce where credentials are accepted. |
| Storing candidate SHA-1 for background scanning | Creates extra data usable for password guessing | Limit stored data and design re-check timing. |
| Treating not found as a security guarantee | Overlooks weak passwords, reuse, or newly leaked data | Combine multiple protective layers and state result limits accurately. |
| Replacing verifier yet ignoring sessions | Previously issued sessions may persist | Tie remediation flows to session management mechanisms. |

## 12. Design Exercise

An admin portal uses passwords and MFA, with a dedicated password-change API for administrators. The external lookup service is down, and the internal source has exceeded the freshness window permitted by policy. Describe the behavior of three flows: existing sign-in, routine password change, and recovery after suspected takeover.

In the design, clarify the authentication evidence required before each change, conditions for accepting a new password, how outages are communicated, how sessions are handled, and what audit data is recorded. Explain why an `UNAVAILABLE` result can never automatically become proof that a password has not been exposed.

A satisfactory design must protect secrets throughout the flow, apply consistent decisions in the backend, and handle data-source failures operationally. Breach-check results are an input to credential policy; final effectiveness depends on authentication, recovery, sessions, MFA, and permission controls across the IAM system.
