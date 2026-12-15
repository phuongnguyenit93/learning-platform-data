# Integration Testing with HTTP and a Language-Neutral Sample App

## 1. Goal: Proving Behavior Between Keycloak and the Application

Saving a client configuration in Keycloak does not prove an application is integrated correctly. You must verify whether real tokens are issued as expected, whether the API validates properly, and whether unauthorized requests are blocked before causing side effects.

HTTP testing observes boundaries between components without framework lock-in. The same contract can be implemented in many languages, provided the application uses an appropriate OIDC/JWT library and meets the defined behavior.

This lesson builds a small sample comprising web login, application sessions, and a documents API. It has two test groups:

- User flow: the browser executes Authorization Code + PKCE, and the backend verifies the result and creates a session.
- Direct API flow: an HTTP client uses real access tokens to test allowed and rejected cases.

Service account tokens are very useful for automated API testing, yet they do not replace testing interactive user login, callbacks, MFA, or user session cookies.

## 2. Designing a Clean Test Environment

The example uses these addresses; replace them with valid hostnames and certificates from the real test environment:

```text
Issuer:  https://sso.lab.example/realms/integration-lab
Web:     https://web.lab.example
API:     https://api.lab.example
Callback https://web.lab.example/oidc/callback
```

Components:

```mermaid
flowchart LR
    B[Test browser] <-->|OIDC redirects| KC[Keycloak: integration-lab]
    B <-->|Session cookie| WEB[Sample web app]
    WEB -->|Access token| API[Sample documents API]
    H[HTTP test runner] -->|Request token for test client| KC
    H -->|Direct request with bearer token| API
    API -->|Trusted metadata and JWKS| KC
```

Use a dedicated realm, accounts, clients, and data for testing. Realm-management admin rights are unnecessary in tokens used to call the documents API.

If the environment uses an internal CA, configure tool and application trust stores properly. Never rely on disabling TLS verification as a permanent condition for tests to run.

Record the Keycloak version, application configuration, and seed data for every test run so results remain reproducible.

## 3. Client Configuration and Test Identities

A sample configuration may include:

| Client | Role |
| --- | --- |
| `lab-web` | Web backend logging users in, holding client credentials server-side |
| `lab-api` | Represents the API domain receiving tokens and business roles |
| `lab-http-reader` | Test service account with read-only API access |
| `lab-http-writer` | Test service account able to read and edit permitted data |

For `lab-web`, configure Authorization Code, PKCE `S256`, callback, and logout destinations appropriately. Enable only needed flows.

For HTTP clients, enable client authentication and service accounts per deployment config. Assign `lab-api` business client roles, such as:

```text
lab-http-reader -> lab-api:read
lab-http-writer -> lab-api:read, lab-api:write
```

These roles belong to the sample app, not `realm-management` administrative roles. Never grant `realm-admin` merely to test a business API.

Ensure the caller's access token carries the `lab-api` audience per contract. An audience mapper or appropriate client scope may be needed. Inspect fresh tokens after configuration rather than assuming the caller's client ID automatically produces the desired audience.

Create additional test users for browser flows, such as a read-only user and a user with write permissions. If MFA or required actions exist in the design, keep them in the corresponding test cases.

## 4. Contract of the Sample Application

The sample does not require a large UI. The following endpoints suffice to observe key boundaries:

| Component | Endpoint | Behavior |
| --- | --- | --- |
| Web | `GET /login` | Initiates OIDC transaction and redirects |
| Web | `GET /oidc/callback` | Verifies transaction, exchanges code, and creates session |
| Web | `GET /session` | Returns minimal session info or unauthenticated status |
| Web | `POST /logout` | Ends local session via appropriate protection mechanism |
| API | `GET /api/me` | Returns minimal identity info after token validation |
| API | `GET /api/documents/{id}` | Requires `read` role and permission on the document |
| API | `PATCH /api/documents/{id}` | Requires `write` role, checks document and updated fields |
| Service | `GET /health` | Health check per contract, returns no secret data |

`/api/me` should not return the full token or every claim just for debugging convenience. A test response can return issuer, subject, and business roles permitted for exposure in that environment.

Sample data:

```json
{
  "id": "D-A",
  "tenantId": "tenant-a",
  "title": "Test document A",
  "version": 1
}
```

Also create `D-B` belonging to another tenant. Establish fixtures mapping test identities to allowed tenants on the trusted side. Never treat a caller-supplied `tenantId` as proof of authorization.

An API-wide read role does not automatically govern every tenant boundary. The sample must explicitly test both role conditions and data conditions.

## 5. Language-Neutral Pseudocode for the API

```text
function handleDocumentRequest(request):
    identity = oidcLibrary.validateAccessToken(
        bearerToken = readBearerHeader(request),
        issuer = trustedIssuer,
        audience = "lab-api",
        algorithms = configuredAllowlist,
        expirationRequired = true,
        trustedKeySource = configuredJwksSource
    )

    tenant = resolveAllowedTenant(identity, request)
    document = findDocument(request.documentId, tenant)
    if document does not exist:
        return configuredResourceUnavailableResponse()

    if request.method == "GET":
        require identity has client role "lab-api:read"
        return allowedDocumentFields(document)

    if request.method == "PATCH":
        require identity has client role "lab-api:write"
        require request changes only permitted fields
        update with appropriate consistency checks
        return updated allowed fields

    return methodNotAllowed
```

Function names describe responsibilities only. Never replace `validateAccessToken` with a base64 decode operation. The library must verify signature, issuer, audience, timestamps, and the accepted access token profile.

The API contract must also define explicit responses: missing or invalid tokens typically return `401`; valid identities lacking permission typically return `403`; out-of-scope resources may return a non-disclosing response per consistent policy.

For apps using Authorization Services and resource/scope permissions, replace or supplement role checks with contract-compliant permission checks. Do not treat this simple role example as proof that all object-level authorization cases are covered.

## 6. Verifying Discovery and JWKS Before Testing Login

Discovery request:

```http
GET /realms/integration-lab/.well-known/openid-configuration HTTP/1.1
Host: sso.lab.example
```

Confirm:

- `issuer` matches the application's trusted configuration.
- Authorization endpoint and token endpoint carry correct external addresses.
- `jwks_uri` belongs to an accepted domain and configuration.
- TLS validates cleanly in both the application and the test runner.

Next, verify the API can fetch and use keys to validate real tokens. A JWKS endpoint returning `200` does not prove the API has configured the right audience or issuer.

Never switch configuration to "trust all issuers" to bypass hostname mismatches between proxy and Keycloak. Fix URL configuration consistency instead.

## 7. Testing User Flow with a Browser and HTTP Observation

Start with no application session:

```http
GET /session HTTP/1.1
Host: web.lab.example
```

The application must return an unauthenticated state per contract. Then visit `/login` and observe the redirect response to the authorization endpoint.

The authorization request must include appropriate parameters:

```text
response_type=code
client_id=lab-web
redirect_uri=<registered callback>
scope=openid ...
state=<transaction-specific value>
nonce=<transaction-specific value>
code_challenge=<S256 challenge>
code_challenge_method=S256
```

Complete login using a real browser. If MFA, required actions, or identity provider linking exist in the design, test those steps within the interactive flow itself.

When the callback returns, verify:

1. The backend matches the exact transaction and validates `state`.
2. The code is exchanged server-side with the verifier and proper client authentication.
3. The OIDC result is verified before creating a session.
4. The new session cookie carries protective attributes per design.
5. `/session` returns the right user without leaking tokens.
6. Access tokens and refresh tokens do not appear in application URLs or out-of-design frontend data.

Plain HTTP clients cannot independently prove full MFA, login page, WebAuthn, or browser redirect behaviors. Browser automation can test those with test accounts alongside direct HTTP API tests.

Never enable the password grant or add a fake login endpoint into the app just so all tests can run with one curl command. If using test doubles in unit tests, keep them isolated and never treat their results as real Keycloak integration tests.

## 8. Obtaining an Access Token for HTTP API Testing

Illustrative request for the read-only service account:

```http
POST /realms/integration-lab/protocol/openid-connect/token HTTP/1.1
Host: sso.lab.example
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=lab-http-reader&client_secret=<reader-secret>
```

The shell example below uses real `curl` and `jq`. The secret is provisioned in a file readable only by the test runner; never embed real values in source code or command history.

```bash
set -eu
set +x
umask 077

ISSUER='https://sso.lab.example/realms/integration-lab'
API_BASE='https://api.lab.example'
READER_SECRET_FILE='/run/secrets/lab-http-reader'
TEST_OUT=$(mktemp -d)

TOKEN_RESPONSE=$(curl --silent --show-error --fail \
  --request POST "$ISSUER/protocol/openid-connect/token" \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'client_id=lab-http-reader' \
  --data-urlencode "client_secret@${READER_SECRET_FILE}")

READER_TOKEN=$(printf '%s' "$TOKEN_RESPONSE" | jq -er '.access_token')
unset TOKEN_RESPONSE
```

Never enable shell tracing or verbose HTTP logging around authentication data. Restrict permissions on the output directory because API responses may also contain protected data.

Always use real tokens from the prepared environment; for example, never craft a fake JWT with roles and ask the API to skip signature validation.

## 9. Positive Tests: Valid Token Accesses Permitted Data

Example checking `/api/me`:

```bash
ME_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --header @- \
    --output "$TEST_OUT/reader-me.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/me")

test "$ME_STATUS" = '200'
jq -e '.issuer == "https://sso.lab.example/realms/integration-lab"' \
  "$TEST_OUT/reader-me.json" > /dev/null
```

This example assumes `/api/me` returns an `issuer` field per the sample contract. Assertions must match the application's actual schema, not merely check that the response is JSON.

The token is passed via stdin for the header to avoid exposing token values directly in the curl process's argument list. This requires a curl version supporting header reads from stdin.

Continue reading a document permitted by fixtures:

```bash
READ_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --header @- \
    --output "$TEST_OUT/reader-document.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/documents/D-A")

test "$READ_STATUS" = '200'
jq -e '.id == "D-A" and .tenantId == "tenant-a"' \
  "$TEST_OUT/reader-document.json" > /dev/null
```

Do not treat every `200` as success. Verify the exact object, tenant, fields, and absence of out-of-contract data.

## 10. Negative Tests: Read-Only Caller Cannot Modify

Send a write request with the reader token:

```bash
DENIED_STATUS=$(printf 'Authorization: Bearer %s\n' "$READER_TOKEN" |
  curl --silent --show-error \
    --request PATCH \
    --header @- \
    --header 'Content-Type: application/json' \
    --data '{"title":"Unauthorized change"}' \
    --output "$TEST_OUT/reader-write-denied.json" \
    --write-out '%{http_code}' \
    "$API_BASE/api/documents/D-A")

test "$DENIED_STATUS" = '403'
```

Do not stop at the HTTP status code. Re-read using an authorized identity and confirm title, version, and side effects remained unchanged. If the API returns `403` after writing data or emitting events, the authorization boundary still failed.

Next, obtain a writer token the same way using `lab-http-writer`'s own secret. On dedicated test data, confirm the writer can modify permitted fields and restore fixtures per test procedure.

Never grant extra roles to the reader just to make the PATCH test succeed. The objective is to prove the two profiles behave differently.

## 11. Testing Authentication Failures

Some cases need no sensitive data:

```http
GET /api/me HTTP/1.1
Host: api.lab.example
```

```http
GET /api/me HTTP/1.1
Host: api.lab.example
Authorization: Bearer not-a-token
```

Both must be rejected per the authentication contract. Continue preparing real tokens for cases such as:

| Test Token | What Is Verified |
| --- | --- |
| Expired | API enforces `exp` within configured tolerance |
| Issued from another test realm | Issuer validation |
| Valid issuer but intended only for another API | Audience validation |
| Tampered payload with old signature | Signature validation |
| Disallowed algorithm | Algorithm allowlist |
| ID token instead of access token | Prevents token substitution per API profile |
| Rotated key per test scenario | JWKS cache and key rotation behavior |

Never disable signature, audience, or expiration checks in the API to make test inputs "run easily." Negative tokens must be rejected by real security configuration.

For expiration tests, use short lifetime configurations in a dedicated environment and wait per scenario. Never alter production clocks or increase tolerance indefinitely.

## 12. Testing Object-Level and Tenant Authorization

Have a tenant A caller request tenant B's document `D-B`. The result must neither return data nor cause unauthorized changes, even if the caller holds `read` or `write` roles in the application.

Test request tampering variations:

```text
Change ID in URL
Add another tenantId in query
Send another ownerId or tenantId in body
Send resourceId of a permitted object to act on another object
Call export or download endpoints instead of the primary read endpoint
```

Responses may be `403` or a non-disclosing status per contract. The test suite must define the policy upfront rather than accepting any error code alike just to make tests pass.

Also test lists, counts, and pagination. APIs must not filter content while leaking total record counts or statistics from other tenants outside the contract.

If the sample uses resource/scope permissions, add cases where a token holds `read` on `D-A` yet requests `write`, or uses `D-A`'s permissions to call `D-B`.

## 13. Sessions, Refresh, and Logout Need Dedicated Integration Cases

A service account access token working at the API does not prove web sessions work properly. With test users, verify:

| Test Case | Evidence to Observe |
| --- | --- |
| Successful login | Correct identity, new session ID, cookie per policy |
| Callback with wrong state or replayed | Does not create or hijack session |
| Access token expired while session remains valid | Refresh is coordinated and requests continue cleanly |
| Concurrent requests needing refresh | Does not lose new refresh token or mix sessions |
| Refresh rejected | Reaches stopping point or interactive prompt, no redirect loop |
| Local logout | Cookie and session record no longer grant access |
| SSO logout or back-channel logout | App session reflects change per verified configuration |
| Logout during refresh | Late response does not resurrect session |
| Permissions modified | Effective timing matches token and cache policy |

When automating the browser, use the tool's mechanism to persist cookies across steps for test accounts. Never export real user session cookies to a shared file for curl convenience.

Never add a public "create test session" endpoint into deployed applications. Any fixtures or mocks must remain strictly in test scope and never replace real OIDC integration testing.

## 14. Infrastructure Failures and Alternate Access Paths

Other critical cases:

- Keycloak unavailable when the application needs new tokens or decisions.
- JWKS temporarily unreachable with vs. without valid cached keys.
- Session store unavailable or web node replaced.
- Requests hitting the API directly, bypassing the UI or gateway.
- Legacy API versions, download endpoints, bulk endpoints, or background jobs accessing the same data.
- Clock skew near permitted timing boundaries.

Outcomes must follow design: never skip authentication or fail open on infrastructure failures; caches are used only within agreed scope and lifetimes.

Do not equate "no data returned" with "correct system" in every case. A config rejecting even a legitimate reader may prevent unauthorized access yet still fail functionally. Keep both positive and negative cases.

## 15. Reporting with Evidence, Not Just Pass Status

A useful test record may include:

| Field | Example |
| --- | --- |
| Case ID | `API-READER-CANNOT-WRITE` |
| Version and environment | App version, Keycloak, lab realm |
| Caller profile | Tenant A reader, without logging raw tokens |
| Request | Method, endpoint, and relevant fixtures |
| Expected | `403`, no data changes or side effects |
| Observed | HTTP status, checked fields, before/after state |
| Result | Pass or fail with reason |
| Correlation ID | Correlation ID for investigation |

Never attach raw access tokens, refresh tokens, Authorization headers, session cookies, codes, or client secrets to reports. Masking a few token characters may not suffice if tools retain full requests elsewhere; check artifact and log storage settings.

Clean up fixtures and sensitive data per defined test-environment scope. Steps modifying realms, clients, or token policies must stay isolated from production data and remain reproducible in lab configuration.

A language-neutral sample application should keep its contract small yet authentic: login via OIDC, verified tokens, managed sessions, and protected data. HTTP testing has value when it proves both permitted and forbidden behaviors on that exact boundary, rather than merely showing the token endpoint can return an access token string.