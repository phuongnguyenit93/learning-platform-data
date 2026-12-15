# Enumeration security test for account recovery flows

## 1. What kind of leak is the test looking for?

**Account enumeration** occurs when an unauthorized party can infer that an account exists, belongs to a specific tenant, or has a particular security state by observing the system. Recovery flows are often vulnerable to this because a caller can initiate them while unauthenticated.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may have lost a password, MFA, passkey, or authenticator device. A recovery endpoint should not inadvertently expose a list of users, their registered authentication methods, or their recovery addresses before the caller meets the conditions to view that information.

For example, the same API returns "Instructions sent" for an existing account but "Email not found" for a non-existent account. This is a direct leak. Even if both branches return the exact same message, a consistent difference in HTTP status, cookies, or response timing can still form a distinguishing channel.

[OWASP WSTG-IDNT-04](https://github.com/OWASP/wstg/blob/v4.2/document/4-Web_Application_Security_Testing/03-Identity_Management_Testing/04-Testing_for_Account_Enumeration_and_Guessable_User_Account.md) describes testing for enumeration via responses, redirects, and timing. This lesson applies that goal to a recovery test plan with specific fixtures, authorization boundaries, and verdict criteria.

This is a test of **information observable by the caller**, not merely a check of the wording in a single message. The result must answer: before proving authority over an account, can a caller distinguish between groups that must remain confidential using repeatable signals?

## 2. Define what must stay confidential and who is allowed to know

You cannot set a blanket expectation that every response at every step is identical. Someone who has proven authority over an account may need information to complete recovery, whereas a stranger who only knows an email address should not receive the same level of detail.

| Caller context | Examples of potentially valid information | Information to consider keeping confidential |
| --- | --- | --- |
| Unauthenticated, identifier submitted only | Public instructions and input format errors | Whether the account exists or which tenant it belongs to |
| Holds a public tracking ID without sufficient proof | Minimal intake status per contract | Actual delivery channel, phone number, MFA, or passkeys of the account |
| Presented valid proof for a step | Information required for the exact authorized step | Other memberships or reset capabilities outside the proof's scope |
| Assigned support staff | Profile portion matching their role and tenant | Identities or profiles of other tenants |
| Signed-in user with step-up authentication | Settings of their own account per policy | Information about other users merely by knowing their identifier |

A test plan should state its hypothesis before running:

```text
For a caller who has not proven ownership,
two syntactically valid identifiers in the same public context,
differing only in whether an eligible recovery account exists,
must not produce distinguishing signals beyond the accepted disclosure.
```

"Same public context" includes the endpoint type, target tenant, locale/language, session state, rate-limit tier, and input structure. Do not compare a syntactically invalid email against a valid email and treat every difference as enumeration.

If a product intentionally publishes a member directory or an organization's SSO provider name, document clearly what data is already public. That does not automatically permit disclosing whether a specific account has MFA enrolled or holds membership in a sensitive organization.

## 3. Prepare accurately labeled fixtures

Comparative testing requires knowing the exact state of the data with certainty. An email guessed to be non-existent might actually belong to a legacy account, alias, or linked principal, leading to false conclusions.

In a managed test environment, the following groups can be prepared:

| Fixture | Confirmed state | Comparison purpose |
| --- | --- | --- |
| E1 | Active account with a valid recovery channel | Baseline existing group |
| N1 | No account exists under the same lookup rules | Baseline non-existent group |
| E2 | Account exists, email unverified | Verification state leak |
| E3 | Account is disabled or pending | Administrative state leak |
| E4 | Account managed by an external identity provider | Identity type or sign-in method leak |
| E5 | Account has MFA or passkey enrolled | Security method leak |
| T1 | Has membership in tenant A, not in B | Cross-tenant membership leak |
| R1 | Account has an active recovery flow or cooldown | Ongoing recovery activity leak |

Fixture names are only internal labels for this lesson. Never put labels such as `E1`, `exists=true`, or fixture states into public responses of a real system.

A sample identifier pair:

```text
member01@recovery-fixture.test   -> exists in fixture
absent01@recovery-fixture.test   -> does not exist in fixture
```

Both addresses share a similar structure and length to reduce noise in the initial step. Multiple independent fixtures are needed in each group to avoid conclusions skewed by caching, sharding, or a single specially configured account.

The environment should use a mail sink, SMS sandbox, and managed synthetic identity data. The plan should define the request budget, concurrency level, fixture reset permissions, and abort thresholds when the system behaves abnormally. This ensures results reflect security behavior rather than side effects from generating too many emails or exhausting quotas.

## 4. Map the entire recovery surface

Testing only the "forgot password" page is not enough. A later step may reveal a result that the first step hid.

| Surface | Example test questions |
| --- | --- |
| Password recovery initiation | Do HTTP status or body differ based on account existence? |
| MFA or passkey recovery initiation | Is a factor list returned only when the account exists? |
| Recovery method selection | Are phone numbers, partially masked emails, or channel types leaked too early? |
| Challenge resend | Do cooldowns, counters, or `Retry-After` reveal account state? |
| Incorrect code or token check | Does it distinguish "no account" from "wrong code" before sufficient authorization? |
| Flow status polling | Does the ID returned from the first step allow distinguishing a real flow from a non-existent branch? |
| Flow cancellation or continuation | Do different messages reveal an existing profile? |
| Support lookup | Can staff or low-privilege clients probe accounts outside their scope? |
| Web, mobile, legacy APIs, and localized UIs | Does an older path return more detailed errors than the others? |

A generic response on `/recovery/start` fails the objective if `/recovery/status/{id}` subsequently returns `ACCOUNT_NOT_FOUND` to the same caller. You must test the sequence of operations at the same privilege level, not just isolated individual requests.

A valid token that a tester retrieves from the fixture's mail sink represents proof at a different privilege level. Information that appears only after presenting that proof must be evaluated under the new authorization level; do not mix it with the observation set of a stranger who only knows the email.

## 5. Define what needs to be collected

Each invocation should retain a full observation record in an access-controlled evidence store, then produce a representation for comparison. Avoid discarding data at collection time simply because you assume a field is unimportant.

| Component | Signals that can leak information |
| --- | --- |
| HTTP status | One group receives 202, another receives 404 or 409 |
| JSON or HTML | Different error codes, extra fields, boolean values, titles, or messages |
| Headers | `Location`, `Retry-After`, cache headers, or debug headers differing by branch |
| Cookies | Only the existing group receives a cookie or a different session type |
| Redirects | 302 chains leading to different pages, query strings containing error types |
| Size | Body length, cookie structure, or payload size correlating with group |
| Timing | Existing branch waits to send email, non-existent branch returns immediately |
| Next steps | Polling, resending, or channel selection reveals the lookup result |
| Browser signals | UI masks the message, but API calls or asset-loading flows still differ |

Date headers and request IDs typically vary independently across requests. They can be compared using formatting and presence rules rather than requiring equal values. However, do not strip a field from analysis just because it is named `requestId`: the ID may carry different prefixes or lengths between real and dummy branches.

When normalizing JSON, only drop or transform fields confirmed by the contract as non-sensitive variance. Preserve and report any new unaccepted fields. A comparator that strips all unknown fields might accidentally hide a newly introduced `accountExists` bug.

## 6. Example of testing direct response differences

Suppose the illustrative API accepts:

```http
POST /api/recovery/start HTTP/1.1
Host: recovery.staging.example.test
Content-Type: application/json
Accept-Language: en

{"identifier":"member01@recovery-fixture.test","purpose":"PASSWORD_RESET"}
```

The second request keeps the same context, replacing the identifier with the fixture `absent01@recovery-fixture.test`. Do not include an `accountExists` field in the request; the existence label belongs solely to test data.

An illustrative public response contract for both branches:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"code":"RECOVERY_REQUEST_ACCEPTED","message":"If the request matches, instructions will be sent through the registered channel."}
```

Here, 202 describes accepting the request per the contract; it does not assert that the account exists or that an email was sent. Another product may choose a different appropriate status; testing must follow the agreed contract.

Illustrative differences that must be detected:

| Existing group | Non-existent group | Conclusion |
| --- | --- | --- |
| 202 | 404 | Leak via status despite identical body |
| Has `recoveryMethods: ["SMS"]` | Missing that field | Leak via structure and method type |
| Has `recovery_context` cookie | No cookie | Must investigate distinguishing signal via cookie |
| `Retry-After: 60` | No header | May leak cooldown applied only after finding an account |
| Redirects to code-entry page | Redirects to help page | Leak via redirect chain |
| Same public body | Same public body | Inconclusive without checking other channels |

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent response messages and avoiding timing differences that reveal account existence. The responses and fixture matrix in this lesson are design examples to test that goal, not a schema mandated by OWASP.

## 7. Java code illustrating a narrow contract check

The following snippet checks a response already collected by a test adapter. It uses basic Java types, sends no requests, and does not represent a complete enumeration test suite.

```java
import java.util.Objects;

record StartRecoveryObservation(
        int status,
        String mediaType,
        String cacheControl,
        String body,
        boolean hasSetCookie,
        String location,
        String retryAfter) {
}

final class PublicRecoveryContract {
    private static final String EXPECTED_BODY =
            "{\"code\":\"RECOVERY_REQUEST_ACCEPTED\","
            + "\"message\":\"If the request matches, instructions will be "
            + "sent through the registered channel.\"}";

    static void requireBaseline(StartRecoveryObservation observation) {
        Objects.requireNonNull(observation, "observation");

        if (observation.status() != 202
                || !"application/json".equals(observation.mediaType())
                || !"no-store".equals(observation.cacheControl())
                || !EXPECTED_BODY.equals(observation.body())
                || observation.hasSetCookie()
                || observation.location() != null
                || observation.retryAfter() != null) {
            throw new AssertionError("Public recovery contract differs");
        }
    }
}
```

This example's contract chooses not to set cookies, not to redirect, and not to return `Retry-After` in the non-rate-limited baseline scenario. A system with an anti-abuse cookie or a different contract must verify its own exact properties; do not copy these conditions as universal rules.

The adapter must read the response before following redirects automatically and collect all headers, cookies, and timing separately. `mediaType` in the example is the parsed media type from the header, not the raw header string that may contain a charset parameter.

Comparing the body verbatim makes extra fields easy to spot in an example, but can be overly brittle for valid JSON with different whitespace or property ordering. A real test suite can parse JSON and validate against a closed schema while retaining sufficient raw evidence to investigate such differences.

Calling the baseline check for both E1 and N1 only verifies the listed properties in this scenario. It does not test timing, all cookie attributes, subsequent steps, or the effectiveness of the rate limiter. A PASS result here must not be labeled as "enumeration impossible."
