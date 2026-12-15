# Testing PKCE success and failure

An application receives an **authorization code** after the user signs in. To exchange the code for an access token, the application sends **code_verifier** to the Authorization Server's token endpoint. If the verifier does not match the **code_challenge** sent when starting the flow, must the system reject issuing tokens? **Yes.** That is the core security guarantee of **Proof Key for Code Exchange (PKCE)**.

However, having a single "valid verifier gets HTTP 200" test is insufficient. A secure PKCE implementation must prove both directions: **success when proofs and the entire grant are valid**, and **failure whenever any essential proof is missing, wrong, swapped, replayed, or downgraded**. Crucially, failure cases must **never create a valid access token or refresh token**.

This lesson belongs to the **PKCE** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its scope covers testing PKCE in the OAuth 2.0/OIDC Authorization Code Flow, connecting to Authorization Server and Resource Server trust models, JWT/opaque tokens, claims, scope, audience, refresh tokens, storage, revocation, and defense against credential theft or replay.

After this lesson, you will be able to generate compliant verifier/challenge pairs, write test vectors, test success flows from authorization request to token response, build negative and concurrency tests, distinguish PKCE failures from client/redirect/code failures, and set up regression testing for real systems.

## 1. What must be tested in PKCE?

PKCE per **RFC 7636** adds a secret **per authorization transaction** to protect the Authorization Code Flow against **authorization code interception**. The client generates a random **code_verifier** and sends a derived **code_challenge** to the Authorization Server (AS) in the authorization request. When exchanging the code at the token endpoint, the client proves it holds that exact verifier.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant A as Authorization endpoint
    participant T as Token endpoint
    C->>C: Create random V1
    C->>C: Challenge H1 = BASE64URL(SHA256(ASCII(V1)))
    C->>A: client_id, redirect_uri, state, H1, S256
    A->>U: Authentication / consent per flow
    U-->>A: Complete
    A-->>C: Authorization code C1 + state
    C->>C: Match state and transaction
    C->>T: C1 + code_verifier V1
    T->>T: Check client, code, URI, S256(V1) == H1
    T->>T: Consume C1 once
    T-->>C: Token response if all conditions pass
~~~

Four commitments to verify:

| Commitment | Positive test | Negative test |
|---|---|---|
| **Challenge bound to code** | C1 is exchanged with flow F1's verifier V1 | Flow F2's verifier V2 cannot exchange C1 |
| **Accurate S256 transformation** | AS accepts challenge matching RFC 7636 | AS rejects verifier not matching stored challenge |
| **PKCE enforced when applicable** | Flow with valid challenge completes token exchange | No path to drop verifier, swap method, or fall back to code-only |
| **Single-use authorization code** | First valid exchange succeeds | Consumed code mints no further tokens, even under concurrent requests |

**PKCE does not replace** confidential client authentication, exact redirect URI matching, client **`state`**, issuer checks, or Resource Server permissions. Therefore, integration tests must isolate PKCE failures from related protocol conditions.

## 2. Preparing accurate PKCE data per RFC 7636

**code_verifier** must be an unpredictable string using URI unreserved characters:

~~~text
unreserved = ALPHA / DIGIT / "-" / "." / "_" / "~"
code_verifier = 43*128unreserved
~~~

That means the verifier is **43–128 characters** long, using only Latin letters, digits, and `- . _ ~`. Use a cryptographic random number generator (**CSPRNG**) to ensure real entropy; a common pattern generates **32 random bytes**, then Base64url-encodes **without padding**, yielding a **43-character** verifier.

With the **S256** method:

~~~text
code_challenge = BASE64URL-ENCODE(
    SHA256(ASCII(code_verifier))
)
code_challenge_method = S256
~~~

The S256 output is the Base64url encoding of the 32-byte digest, always **43 characters** long without **=** padding. Never use standard Base64 containing **+**, **/**, or padding when the protocol requires unpadded Base64url. Never hash the challenge a second time at the token endpoint or use MD5/SHA-1.

### Public test vector from RFC 7636

RFC 7636 provides a vector to verify the algorithm:

~~~text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

code_challenge_method:
S256

expected code_challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

If a challenge-generation library does not match the expected string **exactly**, fix the algorithm before running end-to-end tests. This vector is **public test data**; never use that static verifier for real authorization transactions.

### Two types of data for two test levels

- **Unit tests:** use the fixed RFC vector to verify the algorithm and test types/lengths; no browser or Authorization Server needed.
- **Integration/E2E tests:** each flow generates a **fresh verifier** and stores it with the right transaction/state; never reuse verifiers from prior tests, except when deliberately simulating a swap.

When a test creates an invalid verifier, distinguish **invalid syntax** from **syntactically valid yet challenge-mismatching**; both must fail, yet root cause and error codes may differ per protocol/policy.

## 3. Setting up a safe OAuth test environment

For PKCE tests to be meaningful, test against a **real running Authorization Server in a test environment**, rather than merely confirming the client generates challenges properly.

Hypothetical configuration example:

~~~text
issuer:                  https://auth.test.example.org
authorization_endpoint:  https://auth.test.example.org/authorize
token_endpoint:          https://auth.test.example.org/oauth2/token
client_id:               shop-web-test
client_type:             public
redirect_uri:            https://app.test.example.org/oauth/callback
expected_audience:       orders-api-test
requested_scope:         orders:read
PKCE policy:             require S256
authorization_code TTL:  short, per test config
~~~

This is merely a test contract; never assume every provider shares identical URLs or settings. In production, endpoints must come from **trusted issuer/metadata** or managed configuration rather than unverified URLs.

**Test harness setup** should include:

1. Test client registered with the exact **redirect URI** and **`authorization_code`** grant.
2. Test account or user with permitted scopes/resources, never production credentials.
3. A way to create fresh authorization transactions, capture callbacks, and obtain single-use codes.
4. HTTP client posting **`application/x-www-form-urlencoded`** requests over TLS to the token endpoint.
5. Means to inspect AS-side outcomes: token issuance records, grant states, or safe audit events where permitted.
6. Test Resource Server or token introspection proving successful tokens **are actually valid for the API**.
7. Data isolation between test cases so sessions/cookies/codes/verifiers from prior tests never pollute results.

Never log raw authorization codes, code_verifiers, access tokens, refresh tokens, or ID tokens for "convenient comparison" in CI. Use **request IDs and test outcomes**; use only short-lived synthetic credentials in isolated environments.

## 4. Positive test: Authorization Code + PKCE S256 succeeds

A complete positive test must verify both the initial request and token exchange:

**Given:** client **shop-web-test** registered, PKCE S256 enabled, valid redirect URI, test user permitted **orders:read**.

**When:** client creates verifier V1, challenge H1 from V1, starts authorization flow, receives code C1, checks state, then sends **that exact V1** to the token endpoint with C1.

**Then:** AS accepts the grant, marks C1 consumed, issues an **access token with approved scope/audience**; may issue a refresh token or ID token **only if** allowed by flow and policy.

### Step 1. Authorization request

~~~http
GET /authorize?response_type=code&client_id=shop-web-test&redirect_uri=https%3A%2F%2Fapp.test.example.org%2Foauth%2Fcallback&scope=orders%3Aread&state=<random-state-S1>&code_challenge=<S256-of-V1>&code_challenge_method=S256 HTTP/1.1
Host: auth.test.example.org
~~~

Values in angle brackets are placeholders. Real requests require proper **URL-encoding** per form/query encoding rules. **Never send `code_verifier`** in the authorization request.

### Step 2. Client handles callback

AS redirects to the registered URI with authorization code C1 and state S1. The test client must:

- Confirm **state matches transaction F1** and has not yet been processed.
- Retrieve the exact **V1** created with transaction F1.
- Confirm the active issuer/AS matches the expected AS in multi-issuer setups.
- Never route codes through open redirects or record codes/states in analytics.

### Step 3. Token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.test.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<C1>&redirect_uri=https%3A%2F%2Fapp.test.example.org%2Foauth%2Fcallback&client_id=shop-web-test&code_verifier=<V1>
~~~

This illustrates a public client. **Confidential clients** must authenticate using their registered method; PKCE **supplements**, rather than replaces, client authentication.

### Step 4. Verify token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<test-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

This is an **example**, not a universal mandatory field list across all profiles. **expires_in=900** is an illustrative access token TTL, not the code TTL. Never assume **refresh_token** must always appear: that depends on client, flow, and policy. In OIDC, **id_token** may appear per profile.

### Assertions for the success path

- Token endpoint succeeds **only when code, client, redirect URI, and verifier are valid**.
- Response contains a valid access token, token_type, and metadata per contract.
- Test Resource Server **accepts the access token** with matching issuer, audience, expiration, scope, and object permissions.
- For JWT access tokens, the verifier library checks signature, profile, and claims—not merely Base64url-decoding the payload. For opaque access tokens, use introspection or a trusted status source.
- AS enforces **single-use** consumption of the authorization code; submitting C1 a second time fails.
- No raw credentials appear in logs, traces, analytics, or test reports.

## 5. Failure test 1: syntactically valid yet mismatched verifier

This is the **most critical** negative test to prove the AS actually validates PKCE, rather than just checking for the **`code_verifier`** field.

~~~text
Flow F1:
  V1 = valid random verifier
  H1 = S256(V1)
  Authorization request sends H1
  AS issues code C1

Token request:
  code = C1
  code_verifier = V2   # V2 differs from V1, yet obeys RFC syntax

Expected:
  Token endpoint rejects, typically error=invalid_grant
  No access/refresh token issued from this request
~~~

**V2 must be a valid verifier in length and character set.** If the test deliberately sends a malformed string, you only prove the AS checks formatting, **not that it verifies hash/challenge matching**.

A subtle assertion pitfall: after a failed V2 request, the AS may apply its own policy on whether code C1 **allows retries or is immediately invalidated**. Do not assume one universal RFC 7636 mandate across all implementations. The core assertion is that **a wrong verifier request mints zero tokens**. Write separate tests for post-failure code consumption policy.

## 6. Failure test 2: missing or malformed verifier

### 6.1. Omitting `code_verifier` at token endpoint

If the authorization request used an **S256 challenge**, the token request redeeming the code **must prove the verifier**. Test sending code C1 while omitting `code_verifier`:

~~~text
grant_type=authorization_code
code=C1
client_id=shop-web-test
redirect_uri=https://app.test.example.org/oauth/callback
# No code_verifier
~~~

**Expectation:** AS rejects and **issues no tokens**. Error code may be **invalid_request** for a missing parameter or **invalid_grant** depending on how the AS/profile handles missing proofs; avoid asserting a single strict code unless specified by contract.

### 6.2. Empty value, wrong length, or invalid charset

Cases to run independently:

| `code_verifier` sent to token endpoint | Case | Expected outcome |
|---|---|---|
| Field omitted | Missing | Reject |
| Empty string | Empty | Reject |
| 42 valid characters | Below 43 limit | Reject |
| 43 valid characters differing from V1 | Wrong proof despite valid syntax | Reject |
| 128 valid characters, matching challenge and valid bindings | Maximum valid boundary | May succeed |
| 129 valid characters | Exceeds 128 limit | Reject |
| Contains spaces or **+**, **/**, **=** | Violates verifier charset | Reject |
| Contains Unicode outside unreserved set | Violates ABNF | Reject |
| V1 with trailing newline appended | Value no longer matches / invalid syntax | Reject |

For **43- and 128-character boundary** tests, generate a matching challenge from that exact verifier to distinguish **syntax checks** from **hash checks**. Never use an overly short string and label the failure "PKCE mismatch" when the server actually rejected it for invalid format.

### 6.3. Invalid body and encoding

Standard OAuth 2.0 token requests use **POST** and **application/x-www-form-urlencoded**. Test clients must URL-encode fields properly so **+** or **%** during form encoding does not unintentionally mutate the verifier. Invalid bodies should fail as request errors without logging raw bodies containing codes/verifiers.

## 7. Failure test 3: insecure challenge or method at authorization endpoint

PKCE testing **does not start at the token endpoint**. The Authorization Server must persist the exact **code_challenge and code_challenge_method** from the authorization request and bind them to the issued code.

### Cases to test

| Authorization request | What to verify |
|---|---|
| Valid S256 | AS binds exact challenge and method to code |
| Missing `code_challenge` when client/AS policy requires PKCE | **Reject or refuse issuing a code exchangeable via code-only path** |
| Challenge present yet `code_challenge_method` missing | RFC 7636 defines default as **plain**; an S256-only policy must reject rather than treating missing as S256 |
| Unsupported `code_challenge_method` | Reject at authorization endpoint per protocol rules |
| Method altered from S256 to plain | Never downgrade established binding |
| Challenge with invalid characters/length | Reject per RFC/profile rules |
| Client sends **`code_verifier`** in authorization request | Never use exposed verifier in place of challenge; keep out of telemetry |
| Start flow F1 then start F2 | AS must bind challenge **per code**, not store a global "client's latest challenge" |

**Key specification point:** In RFC 7636, if **`code_challenge_method` is omitted**, the default method is **plain**. Therefore, a test asserting **"missing method must default to S256" is wrong**. An implementation mandating S256 should **reject** requests omitting the method rather than accepting a downgrade.

The **plain** method exists for RFC compatibility, yet modern deployments should **require S256** whenever possible. Never write a negative test claiming "plain is always forbidden by the RFC" for all systems; assert **plain is rejected under the tested application's S256-only policy**.

### Testing downgrade resistance

A meaningful test:

1. Configure AS/client to **require PKCE S256**.
2. Send an authorization request stripped of **code_challenge** or switched to **plain**.
3. If the AS still issues a code, try exchanging that code **without a verifier**.
4. **Overall expectation:** no path from the downgraded request ever yields a valid access token.

An AS that checks PKCE only when a challenge is present—yet lets a PKCE-mandatory client **drop the challenge to exchange code-only**—still has a bypass vulnerability. Tests must evaluate **both the authorization endpoint and token endpoint**, not just the hash function.

## 8. Failure test 4: verifier swapped between two flows

This catches bugs where the client uses a **global/`latestVerifier`** variable or the AS stores challenges by `client_id` instead of per code.

~~~text
Flow F1:
  state=S1, code=C1, verifier=V1, challenge=H1

Flow F2:
  state=S2, code=C2, verifier=V2, challenge=H2

Case A: redeem C1 with V1 => succeeds if other conditions pass
Case B: redeem C2 with V1 => reject
Case C: redeem C1 with V2 => reject
Case D: redeem C2 with V2 => succeeds if C2 unused
~~~

To prevent single-use code state from skewing results, create fresh transactions for **each case**, or control execution order strictly. For instance, do not run **C1 with V1 successfully** and then reuse C1 to test mismatch claiming "PKCE rejected": the AS may be rejecting an already-consumed code.

**Good tests isolate each failure reason**:

- Test mismatch with an **unexpired, unused** code.
- Test reuse with an **already-used** code and valid verifier.
- Test redirect mismatch with an unused code and valid verifier.

Specifically in SPAs, mobile apps, or multi-session servers, clients must store **state → code_verifier + issuer + redirect_uri** per transaction. Never share one verifier across all login sessions.

## 9. Failure test 5: client, redirect URI, and issuer binding

PKCE must not be tested in isolation from the rest of the Authorization Code Flow's bindings.

| Altered input | Expectation | Protection layer |
|---|---|---|
| Code C1 issued to client A, client B tries exchanging with V1 | Reject | **Client binding** |
| Matching client and verifier, yet token request `redirect_uri` differs from authorization request | Reject | **Redirect URI binding** |
| Authorization request uses unregistered redirect URI | AS sends no code or OAuth error to untrusted URI | **Exact redirect URI matching** |
| Client uses AS1's code to call AS2's token endpoint | Reject; never transmit credentials to unexpected issuer | **Issuer/AS binding** |
| Confidential client sends valid verifier yet wrong client authentication | Reject | **Client authentication** |
| Client callback receives **`state`** mismatching transaction | Client rejects prior to exchanging code | **Client-side CSRF/transaction defense** |

Testing note: **A valid verifier must never "rescue" a grant with the wrong client or redirect URI**. Test each variation in a fresh transaction with all other parameters valid so you know precisely which check triggered rejection.

In OIDC, the client must also verify the **ID token** matches issuer/audience/nonce per flow. PKCE success does not prove an ID token valid, and **an ID token can never substitute for an access token** at a Resource Server.

## 10. Failure test 6: code replay and race conditions

**An authorization code is strictly single-use**, regardless of how many times the right verifier is sent. Under **RFC 6749**, reuse must be rejected; upon detecting replay, the AS should consider **revoking tokens already issued from that code if possible**.

### Sequential replay

~~~text
Given:
  C1 is unexpired, verifier V1 matches challenge H1.

When:
  POST /token with (C1,V1) attempt 1
  POST /token with (C1,V1) attempt 2

Then:
  Attempt 1 may succeed.
  Attempt 2 must reject (typically invalid_grant).
  Attempt 2 issues no additional access/refresh tokens.
~~~

### Concurrent replay

~~~text
AS instance A receives (C1,V1)
AS instance B receives (C1,V1)
Both requests start nearly simultaneously.

Expected:
  At most ONE request wins redemption of C1.
  Never two valid token sets issued from the same C1.
~~~

Never rely solely on **single-instance in-memory** locks to guard codes when the AS runs across multiple nodes. Use atomic compare-and-swap, row locking, database transactions, or equivalent primitives on **shared state**.

### Conceptual state transition

~~~text
ISSUED
  |
  | atomic consume with valid code/client/redirect/PKCE
  v
CONSUMED  ---> all subsequent redemptions: REJECT

ISSUED  ---> EXPIRED/REVOKED: REJECT
~~~

**Verification tip:** Count both **token issuance records** and **Resource Server access outcomes**, not merely HTTP 200 counts. An AS might return HTTP 500 on one request while still committing a valid token in the backend—a bug that must be caught.

## 11. Failure test 7: timeouts, retries, and already-consumed codes

Suppose the client sends C1+V1 to the token endpoint, the AS consumes the code and issues tokens, yet the response drops over the network. The client does not know if the request succeeded and automatically resends C1+V1.

**Safe expectation:** the AS issues no new tokens from the same code. The client must not retry token requests as standard idempotent operations; absent a separately protected protocol-compliant recovery mechanism, initiate a **fresh authorization flow**.

| Scenario | Expected outcome |
|---|---|
| Client receives success response | Persist valid tokens, stop using C1 |
| Response lost after C1 was consumed | Retrying same C1 is rejected; client starts fresh flow |
| AS fails before consume state commits | Issues no tokens without valid commit; retries subject to re-validation and policy |
| Browser callback reloaded | Client does not resubmit C1 as a new authorization |
| Two tabs handle same callback | Client uses single-use state/transaction to avoid double redemption; AS still protects atomically |

**Never fix retry issues by extending code TTL or allowing codes to be exchanged twice**. TTL and single-use are independent requirements. Any custom recovery mechanism requires thorough security analysis and must preserve replay protection.

## 12. Error codes: assert exact cause and contract

PKCE failures usually manifest via OAuth 2.0 token endpoint error responses:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

**invalid_grant** is the standard code when **the code is invalid or the verifier mismatches**. Still distinguish:

| Context | Typical error code | More important assertion |
|---|---|---|
| Wrong verifier despite valid syntax | **invalid_grant** | Zero tokens issued |
| Expired/used code or wrong binding | **invalid_grant** | Zero tokens issued |
| Token request missing required field or malformed | **invalid_request** or profile-appropriate grant error | Zero tokens issued |
| Authorization request uses invalid method/challenge | Error at authorization endpoint, typically **invalid_request** or matching code | No code issued that could be exchanged via bypass |
| Confidential client authentication failed | **invalid_client**, possibly HTTP 401/challenge | Never bypass client authentication |
| Client unauthorized for grant | **unauthorized_client** | Zero tokens issued |

**Not every error returns HTTP 400**, especially client authentication errors. Tests should assert **error codes per applicable spec/profile** without forcing identical `error_description` strings across ASs. Never include **code, verifier, access token, or refresh token** in error responses.

**HTTP 4xx alone does not prove PKCE is protected.** After a negative request, verify that token issuance counters did not increment and no newly minted token can call the Resource Server.

## 13. Java: generating verifier/challenge and unit tests with RFC vector

The Java code below **illustrates client-side PKCE calculation and unit testing**, not a complete OAuth client or Authorization Server.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.regex.Pattern;

public final class Pkce {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Pattern VERIFIER =
            Pattern.compile("[A-Za-z0-9._~-]{43,128}");

    private Pkce() {}

    public static String newVerifier() {
        byte[] randomBytes = new byte[32];
        RNG.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }

    public static String s256(String verifier)
            throws NoSuchAlgorithmException {
        if (verifier == null ||
                !VERIFIER.matcher(verifier).matches()) {
            throw new IllegalArgumentException("Invalid PKCE verifier");
        }
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(hash);
    }
}
~~~

**Why choose 32 random bytes?** Unpadded Base64url of 32 bytes produces a 43-character string satisfying RFC 7636 while preserving 256 bits of CSPRNG entropy. Never derive verifiers from timestamps, emails, user IDs, fixed UUIDs, or **Math.random**.

JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public class PkceTest {
    @Test
    void rfc7636S256Vector() throws Exception {
        String verifier =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        assertEquals(
                "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
                Pkce.s256(verifier));
    }

    @Test
    void generatedVerifierHasValidShape() throws Exception {
        String verifier = Pkce.newVerifier();
        assertEquals(43, verifier.length());
        assertTrue(verifier.matches("[A-Za-z0-9._~-]{43,128}"));
        assertEquals(43, Pkce.s256(verifier).length());
    }

    @Test
    void changedVerifierProducesDifferentChallenge() throws Exception {
        String original =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        String changed = "A" + original.substring(1);
        assertNotEquals(Pkce.s256(original), Pkce.s256(changed));
    }

    @Test
    void verifierOutsideRfcSyntaxIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> Pkce.s256("too-short"));
        assertThrows(IllegalArgumentException.class,
                () -> Pkce.s256("a".repeat(129)));
    }
}
~~~

These tests verify the **client algorithm**. They **do not prove the Authorization Server enforces PKCE**. An AS with a bug ignoring `code_verifier` still lets the unit tests above pass. Therefore, **integration tests running through real test-environment authorization/token endpoints** are mandatory.

## 14. Designing integration tests: Given – When – Then

A test harness should expose operations like:

~~~text
newAuthorizationFlow(client, redirect, scopes, challenge, method)
    -> { code, state, expectedIssuer, flowId }

redeem(code, verifier, client, redirect)
    -> { httpStatus, oauthError, tokensOrNone }

inspectIssuedTokens(flowId)
    -> token issuance records / safe counters

callTestResourceServer(accessToken)
    -> Permit or Reject per audience/scope/policy
~~~

This is a **conceptual interface** for writing tests, not a specific library's built-in API. Do not bypass the authorization step by fabricating an authorization code directly in the database if your goal is to test whether the AS **genuinely stores the challenge bound to the code**.

### Success case

~~~text
given:
  V1 = randomValidVerifier()
  H1 = s256(V1)
  F1 = beginAuthorizationWithS256(H1)
when:
  result = redeem(F1.code, V1, expectedClient, expectedRedirect)
then:
  assert result.success
  assert tokenIsValidForExpectedResource(result.accessToken)
  assert exactlyOneRedemption(F1.code)
~~~

### Wrong verifier case

~~~text
given:
  V1, V2 = twoDifferentValidVerifiers()
  F1 = beginAuthorizationWithS256(s256(V1))
when:
  result = redeem(F1.code, V2, expectedClient, expectedRedirect)
then:
  assert result.rejected
  assert noNewAccessOrRefreshTokenForThisRequest()
~~~

### Downgrade case

~~~text
given:
  AS policy requires S256
when:
  authorization request omits code_challenge
  OR declares code_challenge_method=plain
then:
  assert noAuthorizationCodeUsableWithoutS256Proof()
  assert noSuccessfulCodeOnlyExchange()
~~~

**Core point:** tests must ensure inputs do not accidentally fail other checks. To prove **PKCE mismatch** is caught, keep **client, redirect, code, and TTL all valid** and vary only the verifier.

## 15. PKCE success and failure test matrix

| ID | Test case | Expected outcome |
|---|---|---|
| **S01** | Valid S256, valid verifier, unused code, valid client/redirect | **Success**, tokens issued within permitted rights |
| **S02** | Valid 43-char verifier, challenge computed properly | Success when entire flow is valid |
| **S03** | Valid 128-char verifier, challenge computed properly | Success when entire flow is valid |
| **S04** | RFC 7636 known vector | Challenge matches exact standard value |
| **F01** | Valid-format verifier differing from original verifier | **Reject**, no tokens issued |
| **F02** | Missing `code_verifier` | Reject |
| **F03** | Empty `code_verifier` | Reject |
| **F04** | 42-character verifier | Reject |
| **F05** | 129-character verifier | Reject |
| **F06** | Verifier with spaces, Unicode, or non-ABNF characters | Reject |
| **F07** | S256 challenge computed wrong, verifier matches what client kept | Reject due to challenge mismatch |
| **F08** | Challenge omitted when client/AS requires PKCE | No code-only path yields tokens |
| **F09** | `code_challenge_method` omitted on S256-only system | Reject, no fallback to plain |
| **F10** | Unsupported method | Reject |
| **F11** | Method switched from S256 to plain | Reject per policy, no downgrade |
| **F12** | Flow F2's verifier submitted for Flow F1's code | Reject |
| **F13** | Client A's code exchanged by Client B | Reject |
| **F14** | Valid code yet token request `redirect_uri` differs from initial URI | Reject |
| **F15** | Expired code | Reject |
| **F16** | Used code resubmitted with matching verifier | Reject, no new tokens issued |
| **F17** | Two token requests with same code across two AS instances | At most one redemption succeeds |
| **F18** | Callback state mismatches flow | Client does not exchange code |
| **F19** | Issuer A's code sent to Issuer B's token endpoint | Reject/block wrong issuer |
| **F20** | Confidential client has valid PKCE yet client authentication fails | Reject |
| **F21** | Token endpoint response lost after code consumed | Retry mints no new tokens; client recovers safely |
| **F22** | Valid JWT/opaque access token yet lacks API scope | API denies authorization despite PKCE success |
| **F23** | ID token sent as access token to Resource Server | API rejects wrong token type/audience |
| **F24** | Debug/tracing enabled on callback and token endpoint | Zero raw codes/verifiers/access/refresh tokens in telemetry |

**S01–S03** require not only token endpoint success, but tokens issued for the **actually approved issuer/audience/scope**. **F01, F07, F12** must avoid interference from consumed or expired codes. **F16/F17** must inspect backend token issuance, not just HTTP status codes.

## 16. PKCE success does not replace token validation and authorization

Once the AS issues tokens from a valid PKCE-protected authorization code, the Resource Server must still check other requirements:

| Requirement | JWT access token | Opaque access token |
|---|---|---|
| **Issuer** | Signature/keys and **`iss`** of trusted AS source | Introspection/status source from configured trusted AS |
| **Audience** | **`aud`** includes intended API | Metadata/audience binding per introspection contract |
| **Lifetime** | **`exp`**, **`nbf`**, and profile conditions | **`active`** status and expiry from trusted source |
| **Token type** | Access token matching profile, not ID/refresh token | Introspection source distinguishes access vs. refresh tokens |
| **Scope** | Granted permissions match endpoint | Scope confirmed per contract |
| **Resource permissions** | Tenant, ownership, role, current state | Same business policies |

**Never treat PKCE success as sufficient proof to call any API.** For instance, a code exchanged for an access token with **aud=orders-api, scope=orders:read** does not permit calling **payments-api** or executing **orders:write**. The Resource Server continues enforcing its own issuer trust and authorization policies.

Refresh tokens, if issued, must be **sent only to the Authorization Server** when refreshing, with client binding, rotation, or sender-constraining per policy; they must **never** substitute for access tokens in Bearer headers at Resource Servers.

With OIDC, the client must also verify the ID token for issuer, audience matching **`client_id`**, expiration, and nonce/flow conditions where applicable. PKCE does not turn an OIDC ID token into an access token.

## 17. Preventing credential leaks in tests and CI reports

PKCE tests handle sensitive values:

- **Authorization code:** short-lived, single-use credential.
- **`code_verifier`:** transaction secret; combined with the code, can suffice to attempt code exchange in some models.
- **Access token:** replayable at target Resource Servers while valid.
- **Refresh token:** usable to obtain fresh access tokens if valid and unblocked by binding controls.
- **Client secret/private key:** confidential client authentication credential, requiring independent protection.

**Never print raw Authorization headers, token request bodies, redirect URLs with codes/states, full JWT payloads, or token responses into CI artifacts**. Debugging a failed PKCE test should emit normalized reasons:

~~~json
{
  "test": "pkce_wrong_verifier_rejected",
  "outcome": "passed",
  "expected_error": "invalid_grant",
  "observed_error": "invalid_grant",
  "trace_id": "test-trace-184",
  "issued_token_count_delta": 0
}
~~~

This is synthetic data. Fields like **`trace_id`** must be safe values generated by the test/app, never a raw token used as a correlation ID. When identifying a transaction inside the AS, use a protected **internal flow/grant reference**, never raw codes or verifiers.

Never paste production tokens into online tools to "check signatures or decode JWTs". Use test environments, test issuers, test clients, and short-lived test secrets; purge test data, restrict CI artifact visibility, and monitor log/tracing collectors.

## 18. Mistakes that let tests pass while leaving the system insecure

1. **Testing only client S256 math.** The client function may be right while the AS ignores the verifier.
2. **Testing only the happy path.** Misses paths skipping PKCE or accepting wrong verifiers.
3. **Using a malformed verifier to test mismatch.** The AS may reject solely on regex without checking S256.
4. **Using an already-consumed code to test wrong verifier.** Rejection may stem from replay rather than mismatch.
5. **Testing `plain` without knowing policy.** RFC permits plain in compatibility contexts while the system may mandate S256-only; verify the test contract.
6. **Mocking only the client without hitting the AS.** Misses an AS failing to bind challenges to codes.
7. **Trusting `client_id` as client authentication.** A public client ID is not a secret; confidential clients must still authenticate.
8. **Skipping redirect URI and state.** PKCE passes while codes get processed in the wrong session/callback.
9. **Skipping race-condition tests.** Two requests can redeem the same code if the AS uses non-atomic read-then-update.
10. **Asserting HTTP status only.** The AS might have minted tokens or saved a refresh token despite returning 500.
11. **Resending the same code after timeout as an idempotent retry.** Can trigger replay alerts or session errors; unsafe by design.
12. **Logging entire token requests to debug.** Leaks `code_verifier`, code, and credentials—recreating the risk PKCE mitigates.
13. **Treating post-PKCE tokens as full authorization.** APIs must still verify issuer, audience, scope, expiration, and resource rights.
14. **Mixing verifiers across tabs/flows.** Using a global/`latestVerifier` variable instead of keying by state/transaction.

## 19. CI PKCE test suite checklist

1. **Policy:** Do client and AS explicitly require **S256**, with no downgrade path to code-only?
2. **CSPRNG:** Are verifiers generated with sufficient random entropy, never reused across real flows?
3. **Format:** Is verifier 43–128 unreserved chars and challenge exact unpadded Base64url(SHA256(ASCII(verifier)))?
4. **Vector:** Does unit test match the RFC 7636 S256 vector exactly?
5. **Success:** Does full Authorization Code Flow receive code, verify state, and exchange for tokens using the right verifier?
6. **Mismatch:** Is a syntactically valid wrong verifier rejected when the code is unused and all other bindings pass?
7. **Missing/malformed:** Are missing, empty, too-short/too-long, and invalid-charset verifiers all rejected?
8. **Challenge/method:** Are invalid challenges, wrong methods, and non-PKCE requests handled per policy without bypass?
9. **Binding:** Is the code bound to the transaction's right client, redirect URI, PKCE challenge, and expected issuer?
10. **Multi-flow:** Do two concurrent authorization transactions avoid mixing verifiers/challenges/states?
11. **Single-use:** Does a consumed code issue zero extra tokens; do races across AS instances allow at most one redemption?
12. **Timeout/retry:** Does the client avoid infinitely retrying codes; does the AS avoid minting extra tokens if responses drop?
13. **Result:** Are success tokens valid for expected issuer/audience/scope; do negative requests mint zero access/refresh tokens?
14. **RS:** Does the Resource Server reject ID tokens/refresh tokens and wrong-audience/wrong-scope access tokens?
15. **Privacy:** Are CI logs, gateway/APM/tracing, and callbacks free of raw codes/verifiers/tokens?
16. **Isolation:** Do tests use dedicated test clients, accounts, keys, and tokens with per-case reset or isolation?
17. **Regression:** Does the test suite re-run on every change to AS, client SDK, redirect URI, proxy, or OAuth/OIDC config?

## 20. Self-assessment questions

**1. What must a PKCE success test prove?** The client sends the matching verifier for an issued code, the AS validates the entire grant and issues valid tokens once, and the Resource Server accepts only tokens matching audience/scope/policy.

**2. Why test a wrong yet syntactically valid verifier?** To prove the AS compares **`S256(verifier)`** against the challenge bound to the code, rather than merely checking field presence or regex syntax.

**3. Can a verifier be 42 characters long?** No. RFC 7636 requires **43–128 characters** from the unreserved set.

**4. With S256, does `code_challenge` have trailing `=` padding?** No. Base64url encoding of the digest is used **without padding**.

**5. If `code_challenge_method` is omitted, does the AS automatically assume S256?** Not per RFC 7636; the default is **plain**. An AS enforcing an S256-only policy should reject rather than inadvertently downgrading.

**6. Does PKCE replace confidential client authentication?** No. Clients must still authenticate whenever required by profile/registration.

**7. Can a client use flow F2's verifier to exchange flow F1's code?** No. Challenges bind per code/transaction; F2's different verifier must be rejected.

**8. Does redeeming the same code with the right verifier a second time issue tokens?** No. Authorization codes must be **single-use** and handled atomically by the AS across concurrent requests/instances.

**9. If the token endpoint returns 400 in a negative test, is security proven?** Not yet. Confirm **no valid new tokens were minted** and no authorization side effects occurred.

**10. Can an access token obtained after successful PKCE call any API?** No. Resource Servers still validate issuer, audience, expiration, scope, and resource permissions.

**Remember:** **PKCE testing must prove both success and failure against a real Authorization Server, not just test client hashing.** Success requires the verifier matching the S256 challenge bound to a valid code; failure covers missing/wrong verifiers, downgraded methods, mismatched code bindings, consumed codes, concurrent requests, and retries. Every failure must **mint zero new tokens**. After PKCE passes and tokens are issued, the Resource Server must still verify **issuer, audience, scope, expiration, and resource access permissions**.
