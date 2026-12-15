# Client Authentication with Configured Secrets or Keys

A service account should only be used by authorized workloads. Before issuing an access token, Keycloak needs to identify the calling client and verify the evidence presented by the client. That evidence can be a shared secret, a JWT signed with a private key, or another configured and supported mechanism.

Choosing a method is not just changing one field in an HTTP request. Keycloak, the workload's OAuth library, secret storage, and rotation procedures must all agree on one authentication contract.

This lesson explains the options for using secrets or keys, how requests are read at the token endpoint, and required checks when operating service accounts. The content applies to services and automated tasks in general, independent of language or framework.

## 1. Separating Client Authentication from Authorization and Token Issuance

In a client credentials request, there are three distinct questions:

1. **Who is the client?** Identified by its client ID and registration configuration.
2. **How does the client prove its identity?** By secret, signature, certificate, or configured method.
3. **What is the client allowed to do?** Depends on permitted grants, service account, roles, scopes, audience, and related policies.

The flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant W as Workload
    participant K as Keycloak token endpoint
    participant A as Target API
    W->>K: client_credentials and client authentication proof
    K->>K: Verify identity, method, and credentials
    K->>K: Check grant and service account permissions
    K-->>W: Access token if valid
    W->>A: Access token
    A->>A: Verify token and enforce permissions
```

A valid secret does not automatically grant administrative roles. A valid client assertion signature also does not make a forbidden grant permissible.

Conversely, assigning roles to a service account does not replace client authentication at the token endpoint. Both the workload identity and its permissions must be configured.

## 2. Methods to Distinguish

| Method | Client-Side Proof | Data Keycloak Needs to Verify | Key Characteristics |
|---|---|---|---|
| `client_secret_basic` | Client ID and secret in HTTP Basic | Client's shared secret | Common; requires protecting the same secret on both sides |
| `client_secret_post` | Client ID and secret in form body | Client's shared secret | Must be permitted by product; body may still be logged |
| `private_key_jwt` | JWT signed by client's private key | Client's public key or trusted JWKS | Private key is never sent in the request |
| `client_secret_jwt` | JWT signed with shared secret | Shared secret and algorithm policy | Still a symmetric model, unlike private key JWT |
| Client certificate authentication when supported | Proof of key possession in connection or configured mechanism | Trust and certificate matching rules | Depends on TLS design, proxies, and actual support |

The table describes models to recognize, not a replacement for the capability list of a specific Keycloak version. Authenticator display names in the UI may differ from OAuth method names.

Before deploying, cross-check:

- Methods permitted by Keycloak and client policy.
- Supported and accepted algorithms.
- Capabilities of the library or product calling the token endpoint.
- How the client is registered and how Keycloak retrieves verification keys.

Server discovery metadata can help identify general capabilities, but does not prove every individual client is allowed to use every advertised method.

## 3. Using a Secret with HTTP Basic

A conceptual request:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Authorization: Basic <encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

The Client ID identifies the client registration. The secret is that client's secret, not an administrator's or end user's password.

### 3.1. Base64 Is Not Cryptographic Encryption

HTTP Basic uses Base64 encoding for credential data. Anyone observing the header can recover its contents; there is no cryptographic confidentiality just because the string looks unreadable.

Therefore:

- Use HTTPS and verify the server.
- Do not log the Authorization header.
- Do not place credentials in URLs.
- Do not paste real headers into tickets or shared examples.

### 3.2. Do Not Manually Concatenate Credentials When Special Characters Exist

OAuth specifies how client ID and secret are represented for this method, including appropriate form encoding before constructing the Basic value. Special characters can render manual concatenation incompatible.

Use an OAuth or HTTP client library that supports the required method and test with actual platform-provisioned secrets. Do not strip characters or replace a secret with a weaker value just to avoid encoding errors.

### 3.3. Limitations of Shared Secrets

Keycloak must hold the information needed to check the same secret the workload uses. If the secret is exposed, whoever holds it can impersonate the client within the scope of active methods and policies.

Separate secrets per workload and environment enable independent revocation. Sharing one secret across multiple jobs makes it hard to tell who called and forces multiple components to rotate simultaneously during an incident.

## 4. Using a Secret in the Form Body

When configuration and policy permit `client_secret_post`, the request takes the conceptual form:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=stock-report-job-prod&client_secret=<form-encoded-secret>
```

The secret must still be protected by HTTPS and properly form-encoded. Placing it in the body does not make credentials disappear from tracing tools, reverse proxies, or application logs if those components record bodies.

Do not switch from Basic to POST simply because a product rejects the current request without verifying the registered method. Fix the contract on both sides properly.

Nor should a single request present multiple client authentication methods simultaneously, such as both Authorization Basic and a client assertion, hoping the server picks the right one. Use the single agreed-upon method for that request.

## 5. private_key_jwt: Proving Possession of a Private Key

With `private_key_jwt`, the client builds a short-lived JWT and signs it with a private key. Keycloak verifies the signature using the public key trusted for that client.

```text
Workload holds private key
       │
       ├── signs client assertion
       │
       ▼
Keycloak holds or fetches trusted public key
       │
       └── verifies client assertion before issuing token
```

The private key is not sent to the token endpoint. Administrators typically configure a public key, public certificate, or trusted JWKS URL depending on version and authenticator capabilities.

This separates the signing key from the shared verification data. However, security still depends on preventing the private key from being copied or used without authorization.

### 5.1. A Client Assertion Is Not an Access Token

A client assertion is proof that the workload sends **to Keycloak** to authenticate the client itself.

An access token is the result **Keycloak issues** for the workload to call APIs.

The two JWTs may look structurally similar, yet they differ in issuer, audience, signing key, and purpose. Do not send a client assertion to an API instead of an access token, and do not pass an old access token as a private key JWT proof to the token endpoint.

### 5.2. Important Claims

Redacted header and payload example:

```json
{
  "alg": "RS256",
  "kid": "report-job-key-2026-11",
  "typ": "JWT"
}
```

```json
{
  "iss": "stock-report-job-prod",
  "sub": "stock-report-job-prod",
  "aud": "https://sso.example.org/realms/workforce/protocol/openid-connect/token",
  "iat": 1796011200,
  "exp": 1796011260,
  "jti": "unique-random-assertion-reference"
}
```

The example illustrates a short-lived assertion; it is not a usable JWT because it has no signature and the values are not tied to an actual call.

| Claim or Header | What to Confirm |
|---|---|
| `iss` | Identifies the client issuing the assertion per method rules |
| `sub` | Identifies the client being authenticated |
| `aud` | Identifies the authorization server or token endpoint per Keycloak's required value |
| `exp` | Limits how long the assertion can be used |
| `iat`, if used or required | Issuance timestamp for freshness checks per policy |
| `jti` | Unique identifier for replay protection per server mechanism |
| `alg` | Configured and permitted algorithm |
| `kid` | Hint to select the right key from the trusted key set |

Do not use the target API's audience as the client assertion's audience merely because the subsequent access token will be used at that API. Use the exact value required by the token endpoint, including the appropriate public hostname and path.

### 5.3. Request Using an Assertion

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=stock-report-job-prod&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<form-encoded-signed-jwt>
```

The `client_assertion_type` value identifies the proof type. The client assertion must be signed and form-encoded using an appropriate library.

Do not send the private key, private key passphrase, or secret store contents in the body. Keycloak needs only the proof and the configured verification public key.

## 6. Key and Algorithm Controls for private_key_jwt

### 6.1. Public Key Must Belong to the Right Client

A valid signature with an arbitrary key is insufficient to authenticate `stock-report-job-prod`. That key must be configured as trusted for the calling client.

`kid` only helps select a key from the trusted key set; it does not establish trust on its own. Likewise, do not let a JWT arbitrarily specify a `jku` or external key source and have the server trust that source automatically.

If using a JWKS URL:

- The URL must be governed and validated per policy.
- Use HTTPS and verify the server.
- Control permissions to modify the URL configuration.
- Understand caching, refresh, timeouts, and behavior when keys fail to load.
- Never allow key-loading failures to bypass signature verification.

### 6.2. Algorithms Must Be Locked on Both Sides

Asymmetric methods must use an algorithm matching the key type and Keycloak policy. Do not alter `alg` or accept `none` to work around compatibility errors.

Also, do not interpret a JWT using a shared secret as a private key JWT merely because it has an `alg` field. Method and key type must match the authenticator configuration.

### 6.3. Replay Protection Must Be Enforced

The client should generate a fresh assertion with a unique `jti` and short lifetime per call as designed. However, the presence of `jti` does not prevent replay if the recipient does not check it.

Verify the time, clock skew, and replay protection policies of the actual deployed version, including clustered behavior. Retrying a request with an old assertion may be rejected if the assertion has already been consumed; libraries must handle this per agreed contract.

Do not create a single client assertion lasting hours or shared across all instances just to reduce signing operations. Protecting keys and using short-lived assertions address different parts of the risk.

## 7. client_secret_jwt Is Still Shared-Secret Authentication

Some deployments support JWTs signed with a shared secret, commonly known as `client_secret_jwt`.

This method differs from sending the secret directly in the form, yet both sides still rely on the same symmetric secret. It lacks the private/public key separation of `private_key_jwt`.

When using it, verify:

- The secret is strong enough for the algorithm and generated appropriately.
- The HMAC algorithm is allowed on both sides.
- Claims, audience, and expiration conform to method rules.
- Replay protection and rotation are supported.
- Public keys or certificates are not mistakenly used as HMAC secrets.

Do not choose a method solely because its name contains "JWT" and infer it is inherently safer than all other options. Evaluate the secret storage model and operational manageability.

## 8. Client Certificates and mTLS: An Option to Distinguish

When supported by version, infrastructure, and policy, a client may be authenticated using certificates per the corresponding mechanism. The design must specify where TLS terminates and how Keycloak identifies the client from the certificate.

If TLS terminates at a proxy, never trust a certificate header sent arbitrarily by external requests. A trust chain and a mechanism passing information exclusively from the authorized proxy per platform guidance are required.

Also distinguish:

- Using a certificate to **authenticate the client at the token endpoint**.
- Binding the access token to a certificate or key so **the API requires proof of possession when using the token**.

The two capabilities are not automatically identical. Similarly, using `private_key_jwt` does not automatically make the issued access token bound to that private key. If the access token remains a bearer token, any party possessing it can use it within applicable limits.

## 9. Three Trust Directions Use Different Key Sets

A system typically has multiple keys coexisting:

| Direction | Who Holds the Secret Key? | Who Uses Public Data to Verify? |
|---|---|---|
| Workload authenticates via private_key_jwt | Workload | Keycloak |
| Keycloak signs access tokens | Keycloak | API or token recipient |
| HTTPS connection to Keycloak | Server or appropriate TLS termination point | HTTP client per TLS trust configuration |

Do not take the realm's JWKS used for verifying access tokens and treat it as the public key set for all workload clients. Do not give Keycloak's token-signing private key to a workload so it can "self-sign requests".

A key might technically be allowed for multiple purposes, but using separate keys per role reduces blast radius and makes rotation clearer.

## 10. Configuration Procedure in Keycloak

### Step 1: Choose Identity and Environment

Create or select a dedicated client for the workload and appropriate environment. Record owner, purpose, target APIs, and permission requirements.

Do not use production credentials on developer machines or test jobs.

### Step 2: Enable Required Capabilities

Confirm the client has authentication configured and is permitted to use service accounts and the intended grant. Option names and locations may vary by version.

Enabling client authentication does not by itself prove client credentials and service account permissions are properly set up.

### Step 3: Select Authenticator and Verification Data

For secrets, use credentials generated by a supported process and stored securely.

For private key JWT, register the public key or JWKS source per supported capabilities, lock the algorithm, and verify the key source. The private key stays on the workload or an authorized signing service, and must never be entered into the public key field.

### Step 4: Configure the Caller Library

Select the right token endpoint authentication method. Check public URL, client ID, encoding, and required claims.

Do not configure a silent fallback from a key method to a secret unintentionally. Failures in one method must be observed and fixed, not masked by another unmanaged credential.

### Step 5: Assign Least-Privilege Permissions

Successful authentication only opens the door to authorization. Check service account roles, role scopes, mappers, and audience so tokens are no broader than the task.

### Step 6: Test Both Success and Failure

Issue a new token, call the target API, and verify requests with missing or invalid proof are rejected. Do not stop once the HTTP token endpoint returns success.

## 11. Rotating Secrets and Keys

### 11.1. With Shared Secrets

Inventory every location using the credential before changing it. Shared or manually copied secrets often leave a forgotten instance behind.

Procedure includes:

1. Prepare distribution of the new secret via the secret management system.
2. Determine whether Keycloak supports an overlap window for old/new secrets under the current version and policy.
3. If no overlap exists, schedule a cutover window and account for downtime.
4. Update workloads, force a fresh token retrieval, and observe all instances.
5. Revoke acceptance of the old secret and confirm it is rejected.
6. Clean up old copies per data policy and record the event without storing the secret value.

Do not assume a client can always accept two secrets simultaneously. Rotation behavior depends on actual features and configuration.

### 11.2. With private_key_jwt

A rollover plan typically needs:

- Generate a new key pair in an authorized key store.
- Publish the new public key before the workload starts signing with it, if supported by the mechanism.
- Use clear and unambiguous `kid` values.
- Confirm Keycloak has the new key via configuration or live JWKS cache.
- Switch the workload to the new key and test a fresh assertion.
- Retain or revoke the old key per approved window, then confirm final state.

Overlap windows must consider assertions currently in flight, clock skew, and caching behavior. Do not leave old public keys trusted indefinitely because rollover cleanup was forgotten.

If a private key is exposed, the plan must prioritize revoking impersonation ability and updating trust. Do not maintain an overlap window with a compromised key merely because it is standard rollover procedure.

### 11.3. New Credentials Do Not Modify Issued Tokens

Changing a client secret or authentication key does not alter the signatures or contents of access tokens Keycloak has already issued. APIs verifying tokens locally may continue accepting old tokens until they expire per policy.

Incident procedures must separately address blocking new token issuance and handling existing tokens, sessions, or caches.

## 12. Diagnosing Failures at the Right Layer

| Symptom | Where to Check |
|---|---|
| `invalid_client` or client authentication failure | Correct realm/client, method, secret or public key, client status |
| Valid credentials yet grant rejected | Service account capability, allowed grants, and client policy |
| private_key_jwt rejected after key change | `kid`, actual public key, JWKS cache, and algorithm |
| Valid JWT signature yet still failing | `iss`, `sub`, `aud`, expiration, freshness, and replay protection |
| Errors on only one workload instance | Stale secret or private key, un-updated config, clock drift |
| TLS failure | CA, hostname, certificates, proxy, or mTLS per design |
| Token obtained yet API returns error | Audience, roles, issuer, expiration, or resource policy |
| Error after retrying same assertion | Assertion already consumed, expired, or violates replay policy |

Exact error codes vary by version and response policy. Do not rely on a generic string to conclude with certainty whether a secret or key is wrong.

When diagnosing JWTs, decoding the payload only reads data. Verify signatures and policies using proper tools in an authorized environment. Never upload live valid assertions or private keys to public inspection websites.

## 13. Required Test Suite

| Test | Expected Outcome |
|---|---|
| Correct method and credentials | Token issued within permitted permissions |
| Wrong secret or untrusted key | Rejected |
| Using method not permitted for client | No authentication bypass created |
| private_key_jwt with wrong audience | Rejected per policy |
| Expired assertion or outside validity skew | Rejected |
| Client A's assertion presented as Client B | Rejected |
| Disallowed algorithm | Rejected |
| Reusing an assertion per replay scenario | Handled per confirmed policy |
| New key or secret after rollover | Works across all required instances |
| Old credentials after revocation | Cannot obtain new tokens |
| Token issued yet missing write permission | API still rejects write operations |

Tests that tamper with claims inside an already-signed JWT may only invalidate the signature. To test audience or timestamps independently, generate test assertions properly signed with an authorized test key and vary only the condition under test.

Execute in an appropriate environment with test data; never put production private keys or credentials in shared test suites.

## 14. Selection and Operational Exercise

A reporting job currently uses a shared secret copied onto three servers. The organization wants to migrate to `private_key_jwt`. One group proposes using the realm's access-token signing key to sign client assertions and setting `aud` to the Warehouse API's name. They also assume that after rotating the key, all old access tokens will automatically become invalid.

Propose a plan covering:

1. Pointing out the misconceptions regarding key purpose, audience, and token lifecycle.
2. Identifying who holds the private key and who trusts the client's public key.
3. Describing the client credentials request using a client assertion.
4. Locking down the claims, algorithm, and replay policy to verify.
5. Planning the cutover across all three servers, including JWKS or public key configuration.
6. Listing tests before revoking the old secret.
7. Explaining why key-based authentication does not replace assigning least-privilege roles on the service account.

A satisfactory design must clarify identity, authentication proof, secret storage, and revocation mechanisms. A method is only valuable when configured consistently on both sides and operable in both normal flows and credential rotation or incident scenarios.
