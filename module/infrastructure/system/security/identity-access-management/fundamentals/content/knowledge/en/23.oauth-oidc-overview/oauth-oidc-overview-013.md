# PKCE

## 1. What Problem Does PKCE Solve?

**PKCE** stands for **Proof Key for Code Exchange**, commonly pronounced "pixy". This mechanism adds proof to the step of exchanging an authorization code for tokens in OAuth: the client must present a secret created specifically for the transaction, rather than merely presenting the received code.

Consider a task management application wanting to access an employee's calendar. The user authenticates and grants authorization at the company identity system. The Authorization Server — AS — redirects the browser back to the application with an authorization code. If a malicious application intercepts the code, it may try to exchange the code before the legitimate application does.

With PKCE properly enforced, having only the code is not enough. The party exchanging the code needs the **code verifier** matching the **code challenge** bound to the transaction. This is a constraint on the code exchange step, not a user authentication method like a password or MFA.

In IAM, PKCE helps protect the path from an authorization transaction to token issuance. Decisions on whether the user has calendar read permission, is allowed into the application, or has administrative rights still belong to other policies.

## 2. Two Values and One Transformation Method

| Component | Created by whom? | Sent where? | How it is handled |
|---|---|---|---|
| `code_verifier` | Client, unique per transaction | Token endpoint, when exchanging code | Kept secret during the transaction |
| `code_challenge` | Client, derived from verifier | Authorization endpoint | AS binds to the authorization code |
| `code_challenge_method` | Client chooses per capability and policy | Authorization endpoint | Specifies how AS verifies the verifier |

In the **S256** method:

```text
V = code_verifier
C = BASE64URL_NO_PADDING(SHA256(ASCII(V)))

Authorization request: send C and method S256
Token request: send V

AS checks:
Does BASE64URL_NO_PADDING(SHA256(ASCII(V))) equal the stored C?
```

According to the PKCE format, the verifier is 43–128 characters long from the set `A-Z a-z 0-9 - . _ ~`. It must have cryptographic randomness; a suitable way to generate it is generating 32 random bytes and Base64url-encoding without padding. The S256 challenge is computed over the ASCII bytes of the verifier string. [RFC 7636, Sections 4.1–4.2](https://www.rfc-editor.org/rfc/rfc7636.html#section-4.1).

Valid length alone does not prove unpredictability. A string of 43 `a` characters, an extended timestamp, or a repeated user identifier remains a weak choice.

The challenge does not need to be kept secret like the verifier. However, that does not mean request integrity can be ignored or transaction details can be freely dumped into logs.

## 3. Flow of Operation

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server

    C->>C: Generate new verifier V, compute challenge C from V
    C->>C: Store V in transaction context
    C->>A: Authorization request, challenge C, method S256
    A->>A: Process authentication and authorization
    A->>A: Bind code to C, S256, and OAuth constraints
    A-->>C: Return code via browser/callback
    C->>A: Token request, code and verifier V
    A->>A: Recompute challenge from V, verify code
    A-->>C: Tokens if all checks pass
```

The authorization and callback arrows in the diagram traverse browser or platform redirect mechanisms. The token request is the client's call to the token endpoint. For a web application with a backend, the backend can make that call and keep tokens server-side.

The AS must maintain the association between the code, the challenge, and the received method. Storage details may vary across products, but the AS must never use transaction B's challenge to verify transaction A's code.

When the verifier matches, the AS must still check the remaining OAuth conditions. Passing PKCE does not make an expired code, wrong redirect URI, or failed client authentication valid.

## 4. Protocol Example with a Public Client

This example uses a public client with `client_id=work-planner`. Uppercase strings are placeholders, not valid random values for literal use. Scope `calendar.read` is a hypothetical scope of the illustrative system.

### Step 1: Send the Challenge in the Authorization Request

```http
GET /authorize?response_type=code&client_id=work-planner&redirect_uri=https%3A%2F%2Fplanner.example%2Fcallback&scope=calendar.read&state=STATE_OF_THIS_TRANSACTION&code_challenge=CHALLENGE_OF_THIS_TRANSACTION&code_challenge_method=S256 HTTP/1.1
Host: login.company.example
```

The client keeps `VERIFIER_OF_THIS_TRANSACTION` in the corresponding context. It does not send the verifier in the URL above.

`state` is used in the example design to bind the callback to the initiated transaction and browser context. It serves a different role from verifier checking at the AS.

### Step 2: Receive the Code at the Callback

```http
HTTP/1.1 302 Found
Location: https://planner.example/callback?code=CODE_RECEIVED&state=STATE_OF_THIS_TRANSACTION
```

The client checks the transaction, `state`, expiration, and expected AS per design before proceeding. Do not treat every piece of data arriving at the callback as a valid response.

### Step 3: Exchange the Code Using This Transaction's Verifier

```http
POST /token HTTP/1.1
Host: login.company.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=work-planner&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fplanner.example%2Fcallback&code_verifier=VERIFIER_OF_THIS_TRANSACTION
```

The request uses HTTPS. The AS recomputes the challenge from the verifier and compares it with the challenge bound to the code.

A public client does not have a confidential client secret to prove identity the way a backend can. A confidential client still performs client authentication via its registered method alongside PKCE; the verifier does not replace the client credential.

## 5. S256 Must Be Exact Down to Every Encoding Step

The S256 formula has three consecutive operations:

1. Take the ASCII bytes of the verifier string.
2. Compute SHA-256, obtaining 32 result bytes.
3. Directly encode those 32 bytes using Base64url and omit `=` padding.

Do not convert the digest to a hex string before Base64 encoding. That is a different computation.

```text
Correct:
verifier → ASCII bytes → SHA-256 bytes → Base64url without padding

Incorrect:
verifier → SHA-256 bytes → hex string → Base64

Incorrect:
verifier → Base64url

Incorrect:
verifier → SHA-256 → standard Base64 with +, / and padding
```

Public test vector pair in the PKCE specification:

```text
verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

challenge S256:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

This pair is only for verifying calculation logic; never reuse it for real transactions. [RFC 7636, Appendix B](https://www.rfc-editor.org/rfc/rfc7636.html#appendix-B).

Errors such as adding a newline character, changing uppercase to lowercase, Base64-encoding twice, or trimming corrupted data can all cause mismatches. When the verifier is generated properly from the start, no arbitrary "normalization" step is needed before sending.

## 6. Example Generating Verifier and Challenge in Java

The following snippet illustrates only generating PKCE data using the Java standard library. It is not a complete OAuth/OIDC client.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class Pkce {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder BASE64URL =
            Base64.getUrlEncoder().withoutPadding();

    private Pkce() {
    }

    public static String newVerifier() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        return BASE64URL.encodeToString(randomBytes);
    }

    public static String s256(String verifier)
            throws NoSuchAlgorithmException {
        if (verifier == null
                || !verifier.matches("[A-Za-z0-9._~-]{43,128}")) {
            throw new IllegalArgumentException("Invalid PKCE verifier");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));

        return BASE64URL.encodeToString(digest);
    }
}
```

Each call to `newVerifier()` generates data for a new transaction. Reusing the `SecureRandom` instance does not mean reusing the verifier: each generation draws fresh random output.

The client must save the verifier before leaving the application for the AS. After the callback, it retrieves the exact saved verifier rather than calling `newVerifier()` to create a replacement value.

A string passing the format check in `s256()` can still have low entropy. Format validation does not replace generating from a cryptographic random source.

In real applications, the OAuth/OIDC library typically owns generating, storing, and retrieving the verifier. Understand which parts the library handles before adding custom code, avoiding two components generating two different verifiers for one transaction.

## 7. Managing the Verifier Per Transaction

The verifier is a short-lived transaction secret. A client-side record may link:

```text
transactionId
  ↔ initiating browser or application context
  ↔ state
  ↔ verifier
  ↔ expected AS
  ↔ client registration
  ↔ redirect URI
  ↔ expiration and processing status
```

This is a model for interpreting relationships, not a mandatory schema.

If two tabs initiate flows simultaneously, they need two separate datasets:

```text
Tab A: state_A, verifier_A, challenge_A
Tab B: state_B, verifier_B, challenge_B
```

A global variable named `currentVerifier` can be overwritten by tab B before tab A's callback returns. A token request using code A with verifier B will fail even though both values were generated properly.

With a backend, context can be stored in a server-side transaction store and bound to the browser via an appropriate session mechanism. When running multiple nodes, the callback must be able to access the corresponding record; do not assume requests always return to the node that generated the verifier.

With browser or native clients, storage must fit the redirect mechanism and threat model. In-memory storage may be lost across full-page navigations; more persistent storage introduces more exposure surface. No storage choice by itself defeats every XSS case or on-device malware.

Practical guidelines:

- Generate a new verifier for every transaction, even when retrying sign-in.
- Keep the verifier unchanged throughout its corresponding transaction.
- Do not put the verifier into a readable `state`, authorization URL, callback URL, or logs.
- Bound the lifetime of transaction records.
- Control duplicate callbacks and concurrent exchanges of the same code.
- Clean up data when the transaction completes, is canceled, or expires per policy.

Do not delete the verifier immediately upon redirecting to the AS, because the client still needs it at the token endpoint. Conversely, do not retain the verifier indefinitely "just in case a retry is needed".

## 8. State, Nonce, and Client Authentication

PKCE often appears alongside several other mechanisms. Identify what each mechanism binds.

| Mechanism | Relationship verified | What must not be inferred |
|---|---|---|
| PKCE | Code exchange with the transaction's verifier | User used MFA or holds admin rights |
| `state` | Response with the initiated transaction and browser context, when designed properly | AS checked the verifier |
| `nonce` in OIDC | ID Token with the value of the corresponding authentication request, when sent and verified | Access token was accepted by the API |
| Client authentication | Client with credential or key per registration | Code belongs to the right transaction merely because the client secret is valid |
| TLS | Transport channel with corresponding security properties | Protocol parameters inside were properly checked |

PKCE does not turn a public client into a confidential client. The verifier is a secret created for a transaction, not a long-lived client secret issued to a registered application.

The OAuth Security BCP requires public clients to use PKCE and recommends confidential clients use PKCE. This guidance applies to web applications as well, not just native apps. [RFC 9700, Section 2.1.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

Regarding CSRF, the BCP allows clients to rely on PKCE when ensuring the AS supports this mechanism and required bindings are met. Thus, saying "PKCE is never related to CSRF" is overly absolute. Nor may one conclude that merely adding a challenge to the URL permits skipping all transaction checks. [RFC 9700, Section 2.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

In the lesson's example, the client keeps a separate `state` to manage and check responses, while using PKCE at the code exchange step. With OIDC, if a nonce was sent, the client also verifies the nonce in the ID Token per the protocol contract.

## 9. Enforcement at the AS and Downgrade Protection

### 9.1. Having Parameters Does Not Mean Protection Is Enforced

An implementation might send `code_challenge` while the AS fails to store it or the token endpoint ignores the verifier. Seeing the parameter in network tools does not prove PKCE is enforced.

Conceptually, the following cases must be distinguished:

| Transaction's authorization request | Token request | PKCE outcome |
|---|---|---|
| Valid S256 challenge present | Matching verifier present | Passes PKCE step; continue other OAuth checks |
| Challenge present | Missing verifier | Reject |
| Challenge present | Non-matching verifier | Reject |
| Missing challenge when policy requires PKCE | Has not reached exchange step | Reject request per policy/protocol |
| No challenge bound to code | Verifier present | Reject to prevent downgrade |
| Unsupported method present | Any | Do not fall back to a weaker method |

The AS must bind both the presence of the challenge and the method to the code. Ignoring the verifier when a code lacks a challenge is a behavior pattern that can create a downgrade vulnerability. [RFC 9700, Section 4.8.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.8.2).

### 9.2. Why Not Automatically Fall Back to Plain?

The `plain` method uses the verifier itself as the challenge. When the authorization request is observed, the separation between the pre-sent value and the retained secret no longer exists as in S256.

For a design using S256, errors caused by configuration, libraries, or the AS must not be handled by automatically retrying with `plain` or dropping PKCE. Fix compatibility based on verified capabilities and chosen policy.

An AS advertising PKCE support in metadata still needs proper configuration for the registration. Clients must determine capabilities through trusted sources, rather than probing randomly and accepting any response that "lets the user log in".

### 9.3. Codes Still Need Short Lifetimes and Single Use

PKCE does not replace the fundamental constraints of an authorization code. The AS still checks code expiration, issued client, redirect URI, and consumed status. Code exchange must prevent repeatedly issuing tokens from the same code. [RFC 6749, Section 4.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1).

Resubmitting the same code with a different verifier does not form a new transaction. A fresh authorization round needs a new context and a new verifier.

## 10. Limits of Protection

### Leaking Only the Code vs. Leaking Both Code and Verifier Are Different Situations

Suppose the challenge was properly bound at the AS:

```text
Attacker has code, no verifier:
  → PKCE blocks the code exchange if other checks are also enforced.

Attacker has code and matching verifier:
  → PKCE verification cannot be expected to distinguish them
    from the party holding the exact same data.
```

Therefore, protecting the verifier within the client remains critical. XSS, malicious extensions, or malware in the same environment can go beyond the "code-only interception" threat model.

### PKCE Does Not Bind Every API Call

After exchanging the code, the access token is used according to token type and API policy. PKCE does not turn a bearer access token into a token requiring proof-of-possession of a key on every request.

If an access token is stolen, corresponding token protections are needed. Do not send the verifier along with every API call as a homemade protection mechanism.

### PKCE Does Not Replace OIDC Checks

In OIDC sign-in, the client still verifies the ID Token, issuer, audience, time, and related conditions. A valid verifier does not prove the account is permitted into the enterprise tenant.

### PKCE Does Not Replace Permission and Session Management

The API still checks scopes, resources, subject permissions, and business conditions. The application still manages sessions, sign-out, and account lifecycles. An employee whose access was revoked does not remain permitted merely because a prior PKCE transaction succeeded.

## 11. Diagnosing Common Errors

| Symptom | Possibilities to check | Remediation |
|---|---|---|
| Code exchange reports `invalid_grant` | Wrong verifier, expired/used code, other OAuth mismatch | Use correlation ID to inspect the exact transaction; do not immediately assume PKCE error |
| Flow fails only with multiple tabs open | Verifier overwritten or wrong transaction retrieved | Store each transaction independently and verify callback binding |
| Client always computes a different challenge than AS | Hashing hex string, using standard Base64, adding newlines, or modifying verifier | Compare input bytes and S256 formula |
| Works locally, fails across multiple nodes | Verifier record exists only on one node | Design consistent transaction store and access mechanism |
| Sending challenge without verifier still gets a token | AS does not enforce PKCE for the checked code | Check AS and registration configuration; do not consider integration complete |
| Errors after rotating client secret | Confidential client authentication is wrong | Check method and credentials; do not drop PKCE to dodge the error |

A failed token request should not be fixed by trying every stored verifier. The client must know which transaction is being completed.

When a token request times out, the client may not know whether the AS issued a token. Unbounded retries with the same code may hit an already-consumed code. Handle per library and transaction state; when safe recovery is impossible, restart the flow instead of adding an exception that skips checks.

Logs should record correlation ID, client registration, AS, and error type at an appropriate level. Do not log raw codes, verifiers, tokens, or client secrets to aid troubleshooting. An error message should also not echo those values to the screen or URL.

## 12. Applied Scenarios

**Scenario 1: using the same verifier for all employees.**

Codes generated across different authorization grants share a single proof. If the verifier leaks, the risk spreads to other transactions using it. Generate a new verifier per transaction and limit its lifetime.

**Scenario 2: backend has a client secret, so PKCE is skipped.**

A client secret authenticates the client per registration, yet does not provide the same per-transaction binding as verifier/challenge. Confidential client designs should still use PKCE per the BCP while retaining the chosen client authentication mechanism.

**Scenario 3: token endpoint receives a verifier even though the code has no challenge.**

A secure server does not ignore the verifier and issue a token in this case. It must reject to prevent downgrade; if policy mandates PKCE, a request missing a challenge should already have been blocked at the authorization leg.

**Scenario 4: tab A receives a callback, yet the client lost verifier A.**

One cannot generate a new verifier and expect it to match the old challenge. The client must cancel or expire the transaction per design and initiate a fresh flow.

**Scenario 5: application receives a valid token and then lets everyone into the admin screen.**

PKCE does not make that decision. The application must identify the subject per the proper protocol, check onboarding eligibility and admin rights; the API continues checking permissions on every resource.

PKCE's value lies in keeping a per-transaction secret and forcing the code exchange step to prove that secret. The mechanism only delivers its protection when the client properly stores the verifier, the AS properly verifies the challenge, and all remaining OAuth/OIDC checks are performed in full.
