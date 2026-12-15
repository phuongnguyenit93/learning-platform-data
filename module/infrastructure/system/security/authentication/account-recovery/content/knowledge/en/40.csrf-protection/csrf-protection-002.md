# CSRF token for recovery — Anti-CSRF tokens in account recovery

## 1. Why can recovery flows still be vulnerable to CSRF?

A user who lost their password may not be logged in yet, but their browser may still hold a temporary session to continue recovery. If that session is identified by a cookie, the browser can automatically attach the cookie when sending requests to the recovery service. An external page could try to make the browser submit an action the user did not intend to perform.

Hypothetical example: a user has passed a verification step and holds a session permitted to reset their password. The endpoint accepting the new password relies solely on the recovery cookie without an appropriate anti-forgery defense. A page controlled by an attacker could attempt to submit a password of their choice to that endpoint. Whether the attack succeeds depends on the cookie policy, HTTP method, request format, and the server-side controls in place.

CSRF does not require the attacker to read the response. Having the server accept an unwanted state change is enough to cause harm. In account recovery, that change could be setting a password, canceling a request, confirming an MFA replacement, or registering a new authentication method.

An anti-CSRF token adds a value that a legitimate page receives and actively submits back. A cookie automatically attached to a request is not enough to satisfy this condition.

## 2. Distinguishing three values commonly called "tokens"

| Value | Purpose | What it does not prove |
| --- | --- | --- |
| Recovery token | Proves access to a recovery step, such as an email link | Does not automatically prove every subsequent request is an intentional action |
| Recovery session credential | Lets the server locate temporary context and permissions | If sent automatically via cookie, does not itself prevent CSRF |
| CSRF token | Helps the server reject forged requests missing a value bound to a valid context | Does not prove the caller is the account owner or authorized to remove MFA |

A valid CSRF token in session A must never be used to modify the account of session B. Conversely, having a CSRF token for an unverified session does not grant permission to reset a password.

Do not assume every recovery token lacks CSRF protection. If an action always requires a secret that is never automatically sent by the browser, is not exposed to external origins, and is properly bound to the action, that property can help prevent forged requests. However, once the system exchanges that secret for a recovery cookie, each endpoint must be re-evaluated based on the credentials it actually accepts.

## 3. Choosing protection scope by action

An illustrative policy might classify steps as follows:

| Step | Role of CSRF controls |
| --- | --- |
| Opening an instruction page via GET | Must not modify credentials merely because the page was opened |
| Submitting an initial recovery request | Consider browser context and abuse risk; not being logged in is not a reason to automatically exempt all protection |
| Exchanging a link token for a recovery session | Protect attaching or replacing browser context according to the bootstrap design |
| Submitting additional verification codes using a cookie session | Verify the CSRF token of that exact session and challenge access rights |
| Resetting a password, replacing MFA, or changing auth methods | Verify CSRF before business impact and check full recovery authorization |
| Canceling a recovery request | Requires cancellation authorization and appropriate anti-forgery protection |

A CSRF token does not replace rate limiting, bulk email prevention, or OTP attempt limits. An automated program can open its own session and obtain a valid CSRF token. CSRF protection and abuse protection address different conditions.

## 4. Synchronizer token bound to the recovery session

For applications maintaining server-side state, one option is a synchronizer token: the server generates a secret value, stores it in the session, issues it to a legitimate page, and compares it against the submitted value. The token should be unpredictable and unique to the session; if missing or mismatched, reject the protected request. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#synchronizer-token-pattern).

A recovery design might operate as follows:

1. The server creates or looks up a temporary context using the system's session management mechanism.
2. The server generates a CSRF token with a cryptographic random number generator and stores the expected value in that context.
3. The recovery page receives the token through HTML or an allowed readable response; responses containing secrets must not be shared through public caches.
4. When the user confirms, the client actively sends the token in the designated form body or header.
5. The server loads the expected value from the exact context being processed, verifies the token, then checks recovery permissions and performs the action if eligible.

The relationship to preserve clearly is:

```text
session credential -> recovery context -> expected CSRF token
                           |
                           +-> request + account + purpose + allowed actions
```

The expected value must never be taken from another field in the same request and compared against itself. Two matching strings supplied by the client create no binding to a server-side session.

Obtaining a CSRF token in a session created by the attacker themselves also does not help them forge the victim's session: the two contexts must have separate values and bindings. If the entire application uses a single static token, this separation is lost.

## 5. Embedding the token in forms and JavaScript requests

### Server-rendered form

Illustrative template example:

```html
<form method="post" action="/recovery/password">
  <input type="hidden" name="_csrf" value="{{csrfToken}}">
  <label>
    New password
    <input type="password" name="newPassword"
           autocomplete="new-password" required>
  </label>
  <button type="submit">Confirm new password</button>
</form>
```

`{{csrfToken}}` is a placeholder replaced by the server with the session's actual value, with proper HTML attribute encoding. It is not a fixed value inserted into every form.

The hidden field is only a transport mechanism. The server must read and validate it. Having the browser send a field named `_csrf` means nothing if the backend only checks that the field is present or accepts an arbitrary string.

### JavaScript request to a fixed endpoint

The server can render the token into a location on the page:

```html
<meta name="csrf-token" content="{{csrfToken}}">
```

Example function submitting data from a form:

```javascript
async function submitRecoveryPassword(form) {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
  if (!csrf) {
    throw new Error("Session confirmation information is missing.");
  }

  return fetch("/recovery/password", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrf
    },
    body: JSON.stringify({
      newPassword: form.elements.namedItem("newPassword").value
    })
  });
}
```

This is an example for a same-origin endpoint. The client only attaches the token to a known target; do not read a URL from a query parameter and send the token there. An interceptor that automatically adds a CSRF token to every request can leak the secret to external services.

Header names, field names, and token format must match the server mechanism. Receiving the token via JSON, form field, or header does not change the requirement to bind it to the right session. Do not put the CSRF token in query strings or email links merely for frontend convenience.

## 6. Java example for generating and comparing values

The following class only illustrates handling random tokens in a self-managed design. When the framework already provides an appropriate CSRF mechanism, integrating it avoids maintaining a parallel protocol.

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class RecoveryCsrfValues {
    private static final int BYTE_LENGTH = 32;
    private static final int TEXT_LENGTH = 43;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
            Base64.getUrlDecoder();

    private RecoveryCsrfValues() {
    }

    public static String create() {
        byte[] value = new byte[BYTE_LENGTH];
        RANDOM.nextBytes(value);
        return ENCODER.encodeToString(value);
    }

    public static boolean matches(String expected, String submitted) {
        if (expected == null || submitted == null
                || expected.length() != TEXT_LENGTH
                || submitted.length() != TEXT_LENGTH) {
            return false;
        }
        try {
            byte[] expectedBytes = DECODER.decode(expected);
            byte[] submittedBytes = DECODER.decode(submitted);
            return expectedBytes.length == BYTE_LENGTH
                    && submittedBytes.length == BYTE_LENGTH
                    && MessageDigest.isEqual(expectedBytes, submittedBytes);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
    }
}
```

32 random bytes are Base64URL-encoded without padding into 43 characters. This size is a choice of the example, not the only valid value for every CSRF mechanism. Length checks and decoding error handling ensure malformed inputs are cleanly rejected.

`MessageDigest.isEqual` is used to compare byte arrays. The Java documentation describes the implementation checking every byte of the first argument under the stated conditions, rather than writing a custom loop that stops immediately upon finding a differing byte. [Java MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)).

More important than the comparison method is the source of `expected`: it must be loaded from a valid server-side context. The class above does not manage cookies, session storage, expiration, password-reset authorization, or recovery permission consumption. Never call `create()` upon receiving a POST and treat a newly generated value as the expected token for an older form.

## 7. Session initialization and trust boundary transitions

A recovery flow may start before the user proves their identity. Therefore, a pre-session may be needed to protect the initialization form or the operation that exchanges a link token for a recovery context. The pre-session's CSRF token serves to confirm requests within that context; it does not yet grant permission to modify the account.

An illustrative flow:

```text
GET start page
  -> create pre-session and issue initial CSRF token
POST exchange opening evidence
  -> validate pre-session, CSRF, and recovery token
  -> replace session context under anti-fixation policy
  -> issue CSRF token for the new recovery context
POST reset password
  -> validate CSRF of the new context and password-reset authorization
  -> commit change, consume permission, and close context
```

Replacing the context must invalidate the old credential by design, rather than merely flipping a `verified=true` flag on a session that may have been fixed earlier. If recovery ends and transitions into a normal login, the login session must be established through the system's login mechanism; never automatically promote a recovery cookie into full access rights.

When switching target account, purpose, or privilege level, define which contexts still accept an older CSRF token. Do not keep one token across every flow simply to stop multiple tabs from showing errors. The server must maintain consistency between the token, context, and currently valid recovery request.

## 8. Integration with Spring Security

Spring Security provides CSRF protection for unsafe methods and defaults to a repository storing tokens in the HTTP session. Its filter handles missing or invalid tokens before the request proceeds. [Spring Security documentation on CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

For recovery, public access and CSRF protection are two configurations to understand separately. Allowing unauthenticated users to open pages or invoke initialization endpoints does not automatically require disabling CSRF across all of `/recovery/**`.

Key points to verify in the application architecture:

- Does the recovery context use the same `HttpSession` that the CSRF repository uses?
- Are forms and the frontend receiving the exact value provided by the framework mechanism or another custom token?
- When the application replaces or invalidates a session, does the frontend receive the new context's token?
- Does the filter chain actually applied to the final endpoint preserve CSRF protection?

A framework token sent to the client may go through the framework's masking or encoding mechanism. Do not use `RecoveryCsrfValues` to manually compare a framework token against an assumed format. An application should choose and integrate one mechanism cleanly, rather than mixing values from multiple repositories and trying to bypass mismatch errors.

## 9. Token lifecycle and error handling

CSRF tokens can be scoped per session or designed per request. In multi-tab, multi-step recovery, single-use tokens for every submit create scenarios that must be handled: an old tab holds a replaced token, the Back button returns to an older form, or a previous request reached the server while its response was lost.

Three kinds of single-use semantics must be distinguished:

| Value | Meaning of single-use |
| --- | --- |
| Per-request CSRF token | One design choice of the anti-forgery mechanism |
| Recovery token or recovery permission | Limits how many times a piece of evidence or grant can be used |
| Operation idempotency key | Helps recognize retried commands according to the application contract |

A valid CSRF token does not allow an already consumed grant to be reused. Conversely, using a per-session CSRF token does not mean passwords can be changed multiple times using the same recovery grant. The single-use limit of an action must be enforced atomically by business logic.

When a CSRF token is missing or wrong, the server should reject the request before any business impact. Do not change the password, do not mark a challenge as passed, and do not proceed simply because the recovery cookie is still valid. The response may guide the user to reload the appropriate step without disclosing the expected token.

If the recovery context has expired, obtaining a fresh CSRF token must not revive expired evidence or permissions. If a token is stale due to session rotation, the frontend must synchronize with the new context; the server must not disable validation so old forms can keep submitting.

Do not automatically revoke all recovery requests for an account solely upon receiving a single invalid-CSRF request from outside. Such a reaction can turn forged requests into a way to disrupt legitimate recovery. Auditing and abuse limits should reflect the actual event without giving the sender extra disruptive power.

## 10. Additional layers and token limitations

`SameSite`, `Origin` validation, or Fetch Metadata can add protection at the browser architecture level. Do not assume subdomains in the same organization are always trustworthy, or that CORS blocking response reads alone makes an endpoint safe against every forged request.

If an API only accepts bearer credentials actively attached by the application and uses no browser auto-sent credentials, evaluate it under that model. If the same endpoint also accepts cookies as a fallback, that cookie branch still requires an appropriate CSRF policy. Saying "the API uses JWT" does not indicate whether the JWT is sent actively in a header or automatically in a cookie.

If not storing synchronizer tokens on the server, a signed double-submit mechanism bound to the session can be used. Simply comparing a cookie and a header supplied by the client without integrity protection and context binding is a different design with different risks. Do not place raw session IDs inside a readable token merely to create a link; a signature or HMAC does not make the content itself secret.

XSS on the recovery origin can read tokens issued to the page or send requests from that exact context. A CSRF token does not replace output encoding, script restrictions, and origin protection. Likewise, tokens do not prevent clickjacking on their own; protecting pages from embedding requires a separate mechanism.

Tokens must be excluded from body logs, header logs, error reports, and analytics data. When event correlation is needed, use an appropriate internal ID rather than using an anti-CSRF token as a widely shared tracking identifier.

## 11. Implementations that create a false sense of protection

| Implementation | Issue |
| --- | --- |
| Form has a hidden field but the server does not check it | Forged requests can still be processed |
| Every session uses one static token | An outsider can obtain the value and use it against another session |
| Only requiring that a CSRF cookie exists | A cookie is still data that can be sent automatically |
| Taking both `expected` and `submitted` from the request | No trusted value bound to the session |
| Skipping validation when a header is missing to support legacy clients | Creates a bypass path around the protection |
| Disabling CSRF for all of recovery because the user is not logged in | Misses steps holding temporary cookie-backed permissions |
| Valid CSRF allows changing any account | Missing target object, purpose, and recovery permission checks |
| Refreshing CSRF also extends expired permissions | Lifecycles of the two token types are conflated |

In cookie-session recovery flows, the CSRF token must be issued to the right context, actively submitted back, and verified before the action executes. Account modification authority must still be verified separately, with scope and lifecycle aligned to the password, MFA, or authentication method being recovered.
