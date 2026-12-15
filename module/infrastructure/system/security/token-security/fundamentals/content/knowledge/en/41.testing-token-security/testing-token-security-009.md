# Testing PKCE When `code_verifier` Does Not Match

## 1. Purpose of the Test

PKCE (Proof Key for Code Exchange, RFC 7636) adds a proof-of-possession check to the OAuth 2.0 Authorization Code Flow. The client generates a high-entropy random secret `code_verifier`, derives `code_challenge`, and sends the challenge in the authorization request. When exchanging the authorization code for tokens, the client submits the verifier. The Authorization Server recomputes the challenge from the verifier and compares it against the challenge bound to the authorization code.

If the two values do not match, the Authorization Server must reject the code exchange. This test confirms that someone possessing only the authorization code without the matching verifier cannot obtain an access token. With OpenID Connect, the failed response must also not issue an ID token or refresh token.

This topic falls within token security testing: verifying binding between the authorization code and the client transaction, checking error handling, preventing multiple code redemptions, and ensuring logs do not leak the verifier. Examples use fictional domains and pseudocode; helper names in examples are not mandatory APIs of Spring Security or any specific OAuth library.

## 2. Understanding the PKCE Comparison

A client generates a verifier with high randomness. Per RFC 7636, `code_verifier` is 43 to 128 characters long using only unreserved characters: letters, digits, hyphen (`-`), period (`.`), underscore (`_`), and tilde (`~`). The client computes the challenge using one of the supported methods.

For the `S256` method:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

`BASE64URL-ENCODE` uses URL-safe Base64 without `=` padding. The authorization request carries `code_challenge` alongside `code_challenge_method=S256`. When the token request arrives, the Authorization Server retrieves the challenge and method stored with the authorization code, computes the challenge from the received `code_verifier`, and compares them.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Generate random code_verifier
    C->>C: Compute code_challenge = BASE64URL(SHA256(verifier))
    C->>AS: Authorization request + challenge + S256
    AS->>AS: Store challenge/method with authorization code
    AS-->>C: Authorization code
    C->>AS: Token request + code + code_verifier
    AS->>AS: Recompute challenge and compare
    alt Challenge matches and code is valid
        AS-->>C: Access token (and OIDC tokens if requested)
        C->>RS: Call API with access token
    else Challenge does not match
        AS-->>C: invalid_grant, issue no tokens
    end
```

The verifier must belong to the exact authorization transaction that generated the code. Using a verifier from another login, a newly generated random string, or a string differing by even a single character must fail. The Authorization Server must never let a client-submitted verifier overwrite the stored challenge.

`S256` is the method recommended in modern deployments. `plain` sends the verifier directly as the challenge and offers no protection against an observer of the authorization request; retain it only under controlled compatibility requirements. The Authorization Server must support S256, and client policies should require PKCE, especially for public clients.

## 3. Sample Data for Testing

RFC 7636 provides a useful test vector for checking the S256 computation:

```text
code_verifier = dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
code_challenge = E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
code_challenge_method = S256
```

In integration tests, you can use this fixed vector to verify the algorithm, then use random verifiers for realistic flow tests. Also generate another verifier with the exact same valid format yet a different value, such as changing one trailing character. Never use a malformed string as your only test case, because the server might reject it on syntax before executing the comparison.

Example authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&
  code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Example valid token request using the matching verifier:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&
code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

If the client is a confidential client, the token request must also authenticate the client per configuration (e.g., `private_key_jwt`, mTLS, or registered method). PKCE does not replace confidential client authentication. To test mismatch accurately, keep client authentication, authorization code, redirect URI, and all other parameters unchanged; vary only the verifier.

## 4. Core Scenario: Validly Formatted Yet Mismatched Verifier

This is the most critical negative test case:

1. Build an authorization request with a challenge derived from `verifier-A` and method `S256`.
2. Complete login/consent in the test environment to receive authorization code `code-A`.
3. Send a token request with `code-A`, the matching client, the matching redirect URI, and `verifier-B`.
4. Ensure `verifier-B` is syntactically valid yet differs from `verifier-A`.
5. Verify the Authorization Server returns `invalid_grant` and issues no tokens.

Illustrative OAuth token endpoint error response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

RFC 7636 specifies that an invalid verifier must result in `invalid_grant`. Detailed messages may vary across products, yet they must not disclose the stored challenge, expected verifier, session details, or internal hints useful for guessing. The client should treat it as a failed code redemption and restart the authorization flow when necessary.

**PASS criteria:** the response is an error; no `access_token`, `refresh_token`, `id_token`, or other token is returned; no authorization side effects occur; the server does not log the verifier. Whether the authorization code remains valid or is invalidated after a failed attempt depends on implementation policy; define that policy explicitly and test consistently rather than assuming the RFC mandates one specific retry behavior after a mismatch.

## 5. PKCE Test Matrix

| Case | Data Sent to Token Endpoint | Expected Result |
| --- | --- | --- |
| Matching verifier | Verifier that generated the code's challenge | Code exchange succeeds; tokens bound to right client and transaction. |
| Off-by-one character | Syntactically valid verifier differing in value | `invalid_grant`; no tokens issued. |
| Verifier from another transaction | Code A paired with verifier B | `invalid_grant`; no cross-session usage. |
| Missing verifier | Code issued with PKCE, token request omits `code_verifier` | Reject; do not skip PKCE. |
| Verifier too short | Fewer than 43 characters | Reject per verifier validation rules. |
| Verifier too long | More than 128 characters | Reject per verifier validation rules. |
| Disallowed characters | E.g., spaces or invalid characters | Reject; do not normalize in ways that alter meaning. |
| Wrong letter casing | Verifier differs in case from original value | Mismatch; comparison is case-sensitive. |
| Corrupted stored S256 challenge | Stored challenge does not match original verifier | Issue no tokens; incident caught via tests and safe logs. |
| Code reuse after success | Resend redeemed code with matching verifier | Reject; authorization codes are single-use. |
| Another client uses the code | Client A's code submitted by client B | Reject; code must bind to the initiating client. |
| PKCE omitted from auth request | Client required to use PKCE sends no challenge | Authorization Server rejects request or refuses issuing code redeemable without PKCE per policy. |

Cases involving wrong client, wrong redirect URI, expired code, or already-used code must also be tested, yet placed in separate tests. Combining them into the mismatch test allows the test to pass via another failure without proving PKCE comparison works.

### Distinguishing Mismatch from Other Input Errors

- **Mismatch:** code and client transaction are valid, verifier is syntactically valid, yet recomputed challenge differs from stored challenge.
- **Malformed verifier:** verifier violates length or character set rules. The server rejects on format; this does not prove mismatch comparison works.
- **Invalid/expired code:** no valid code exists to look up the challenge; this error does not verify PKCE.
- **Client/redirect mismatch:** another OAuth binding fails; requires independent testing.

When designing tests, build fixtures and assertions proving only one variable changed. This avoids false positives and isolates faults across parser, transaction store, S256 calculation, or token validation.

## 6. Checking the S256 Algorithm in Java

The Java snippet below illustrates deriving a challenge from a verifier and comparing two challenge strings. Use UTF-8/ASCII for valid verifiers, SHA-256, and URL-safe Base64 encoding without padding.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

final class PkceSupport {
    static String s256Challenge(String verifier) {
        validateVerifier(verifier);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }

    static void validateVerifier(String verifier) {
        if (verifier == null || verifier.length() < 43 || verifier.length() > 128) {
            throw new IllegalArgumentException("Invalid code_verifier length");
        }
        if (!verifier.matches("[A-Za-z0-9._~-]+")) {
            throw new IllegalArgumentException("Invalid code_verifier characters");
        }
    }

    static boolean matchesS256(String verifier, String storedChallenge) {
        String calculated = s256Challenge(verifier);
        return MessageDigest.isEqual(
            calculated.getBytes(StandardCharsets.US_ASCII),
            storedChallenge.getBytes(StandardCharsets.US_ASCII));
    }
}
```

`MessageDigest.isEqual` is used to avoid short-circuiting string comparison on the first differing character. Although a challenge is not itself a secret, constant-time comparison is good defensive practice. The server must verify `storedChallenge` is present and the stored method is supported before calling the comparison; never treat an empty challenge as valid.

Testing the test vector:

```java
@Test
void computesRfc7636S256Vector() {
    String verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
    String expected = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

    assertEquals(expected, PkceSupport.s256Challenge(verifier));
}

@Test
void rejectsDifferentValidVerifier() {
    String original = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
    String other =   "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjYk";
    String challenge = PkceSupport.s256Challenge(original);

    assertFalse(PkceSupport.matchesS256(other, challenge));
}
```

These are unit tests for computation and comparison. They do not replace integration tests across the authorization and token endpoints, since common bugs also occur when saving challenges on the wrong transaction, failing to bind challenges to codes, or skipping verification at the token endpoint.

## 7. Integration Test Example for the Token Endpoint

The pseudocode below outlines a framework-agnostic test structure. `authorizeForTest`, `redeem`, and `TokenResponse` are helpers provided by the application's test suite:

```java
@Test
void tokenEndpointRejectsPkceVerifierMismatch() {
    String verifierA = randomValidVerifier();
    String verifierB = randomValidVerifierDifferentFrom(verifierA);
    String challengeA = s256Challenge(verifierA);

    AuthorizationResult authorization = authorizeForTest(
        "web-client", challengeA, "S256");

    TokenResponse response = redeem(
        "web-client",
        authorization.code(),
        authorization.redirectUri(),
        verifierB);

    assertEquals(400, response.status());
    assertEquals("invalid_grant", response.error());
    assertNull(response.accessToken());
    assertNull(response.refreshToken());
    assertNull(response.idToken());
}
```

To make the test reliable:

1. `verifierA` and `verifierB` must differ while both pass length and character validation.
2. `challengeA` is computed from `verifierA`; the authorization server finishes persisting the challenge with the code before the test redeems it.
3. The token request uses the exact client, redirect URI, and code obtained from that newly created transaction.
4. Assertions verify `invalid_grant`, no issued tokens, and no sensitive data in the response.
5. Check test audits/logs to confirm they do not contain `verifierA`, `verifierB`, or full request bodies.

Never mock the PKCE verification function itself in integration tests. If a mock returns `false`, the test only proves the mock was invoked, not that the server retrieves the right challenge bound to the authorization code and executes the right algorithm.

## 8. Implementation Bugs to Actively Hunt

| Bug | Why It Is Dangerous | Test to Catch It |
| --- | --- | --- |
| Not storing `code_challenge` with the authorization code | Server has no proof to check against the verifier | Create two parallel transactions and attempt cross-redemption with swapped verifiers. |
| Storing challenge in a shared session instead of per code | One login can overwrite another transaction | Run two authorization flows concurrently in the same browser/session. |
| Ignoring stored `code_challenge_method` | Server might compute wrongly or fall back unsafely | Submit S256 request and verify server enforces S256. |
| Using standard Base64 instead of Base64URL | `+`, `/`, or padding breaks challenges | Test RFC vector and verifiers yielding URL-safe characters. |
| Keeping `=` padding | Challenge differs from standard value | Compare output against RFC 7636 test vector. |
| Hashing UTF-16 or trimmed/normalized strings | Derived challenge no longer matches original verifier | Test ASCII vector and verifiers containing `-`, `_`, `~`, `.`. |
| Comparing verifier directly to challenge under S256 | Skips SHA-256 hashing | Valid verifier must pass S256 calculation; different verifier must fail. |
| Accepting codes without PKCE for PKCE-required clients | Attackers can bypass the protection layer | Send authorization request omitting challenge and verify rejection per policy. |
| Failing to bind code to client | Code can be redeemed by another client | Issue code for client A, attempt redemption as client B. |
| Logging verifier or full token requests | Secret needed for code exchange leaks via logs/APM | Scan logs and traces during tests for a fixed test verifier. |

The Authorization Server should store the challenge, method, client ID, redirect URI, and code state in a single time-limited transaction record. Authorization codes must be sufficiently random, short-lived, and single-use. Upon successful redemption, update the redeemed status atomically so two concurrent requests cannot both receive tokens.

## 9. Protecting Data in Tests, Logs, and CI Environments

The verifier is sensitive during the authorization flow. Even though a verifier is not a user's password, anyone holding both the authorization code and the verifier can complete token exchange under matching conditions. Therefore:

- Never print verifiers, authorization codes, access tokens, refresh tokens, or ID tokens to logs, CI consoles, screenshots, or test reports.
- Use synthetic data, test issuers, test clients, and internal callback URLs; never use production accounts or tokens.
- When debugging is needed, log transaction ID, allowed client ID, PKCE method, and `match/mismatch` outcome; avoid logging challenge/verifier values unless an explicit audit requirement demands it.
- Clean up fixtures, temporary secrets, and session data after tests; ensure CI artifacts do not retain sensitive request bodies.
- When a test fails, report the assertion type and correlation ID rather than attaching tokens or verifiers for reproduction.

## 10. Acceptance Criteria

An implementation satisfies this topic when all of the following are verified:

- [ ] RFC 7636 S256 test vector yields the exact expected challenge.
- [ ] Matching verifier redeems a valid code within the same transaction.
- [ ] Syntactically valid yet wrong verifier is rejected with `invalid_grant`.
- [ ] Missing or malformed verifiers do not cause the server to skip PKCE.
- [ ] A verifier from another transaction cannot redeem the current code.
- [ ] The Authorization Server issues no access token, refresh token, or ID token on mismatch.
- [ ] The code is bound to client/redirect URI and cannot be reused after successful redemption.
- [ ] Clients required to use PKCE cannot complete an authorization flow lacking a challenge.
- [ ] S256 is supported and selected per policy without unintended downgrades.
- [ ] Logs, traces, and CI artifacts contain no raw verifiers or tokens.
- [ ] Integration tests actually traverse the authorization endpoint and token endpoint without mocking away the verification under test.

**Key point:** A PKCE mismatch test must prove that an authorization code can only be redeemed when the client presents the matching verifier from the exact transaction that created that code. A single error response is not enough; tests must isolate the verifier variable, confirm no tokens are issued, and verify transaction bindings remain enforced.

## References

- IETF, **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients**: verifier format, S256 computation, and mismatch handling. <https://www.rfc-editor.org/rfc/rfc7636>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: authorization code grant, token endpoint, `invalid_grant` error, and single-use code rules. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: current OAuth 2.0 security recommendations, including PKCE usage. <https://www.rfc-editor.org/rfc/rfc9700>
