# Cleaning Up Tokens and Keys After Tests

## Learning Objectives

After this lesson, you will be able to:

- Explain why leftover tokens, signing keys, encryption keys, and test credentials after integration tests create security risks.
- Design a test resource lifecycle based on dedicated creation, scope limitation, revocation, and cleanup verification.
- Distinguish cleanup strategies for JWTs, opaque tokens, refresh tokens, JWK/JWKS, KMS/HSM keys, certificates, and test data.
- Write safe, repeatable teardown routines that run reliably whether tests pass or fail.
- Verify that old tokens can no longer be used, test keys are no longer published, and sensitive artifacts are not retained.

## 1. Why Is Cleanup Part of Security Testing?

Integration tests often require an authorization server, resource server, database, cache, message broker, and token-signing keys. Tests may create access tokens, refresh tokens, opaque tokens, client secrets, private keys, certificates, or data containing credentials. If you only check assertions without cleaning up these resources, the test environment can retain valid credentials after the pipeline finishes.

Scenarios that can occur:

- A test refresh token remains valid in the token store and can continue requesting access tokens.
- An unrevoked opaque access token still returns active from introspection.
- An issued JWT remains accepted because the resource server continues trusting the test signing key.
- Private keys, client secrets, or keystore files are left behind in build directories, logs, test reports, or CI artifacts.
- JWKS caches retain old public keys, causing tests not to reflect key rotation or key removal state.
- Test tenants, sessions, revocation records, or messages are accidentally reused in the next run.

Cleanup is not merely deleting files. It must end credential usability, remove associated trust state, revoke or delete test resources, and verify the outcome. **A test is considered complete only when both functional assertions and mandatory teardown succeed.**

## 2. Classifying Resources to Clean Up

| Resource | Examples | Cleanup Action |
| --- | --- | --- |
| Access token | JWT or opaque token | Revoke, delete token record, or render token unaccepted per system mechanism |
| Refresh token | Token in a token family | Revoke token and entire related family/session if required by policy |
| Authorization code | Single-use code | Mark used/expired and delete test record |
| Client credential | Client secret, test password | Disable/delete test client; never log secrets |
| Signing key | RSA, EC, HMAC key for JWT signing | Delete test key or key version in KMS/HSM; remove from test config/JWKS |
| Encryption key | Test DEK/KEK or wrapping key | Delete test key per policy; handle related ciphertext and wrapped keys |
| Certificate | Test certificate and private key | Delete files/keys, revoke, or remove trust entry per test PKI model |
| Cache/session | Access decisions, sessions, JWKS cache | Clear by run namespace; confirm no entries remain |
| Test data | Users, tenants, orders, audit records | Delete by test run ID or reset test database |
| Artifacts | Keystores, token dumps, reports, temp files | Delete or ensure sensitive artifacts are never uploaded/published |

Not every resource is cleaned up the same way. For example, deleting a JWT string from test memory does not invalidate its signature. If the resource server still trusts the issuer and signing key, the JWT may remain accepted until it expires or an additional state/revocation check intervenes.

## 3. Principles of Safe Cleanup Design

### 3.1 Each Test Run Owns Dedicated Resources

Generate a unique namespace per run, such as an ID prefixed with `it-` and a run ID, and attach that namespace to:

- Client IDs and test subjects.
- Token families, sessions, and authorization grants.
- KMS key aliases or key labels.
- Test database schemas/tenants.
- Cache prefixes, queues/topics, and object storage prefixes.
- Temporary directories and artifact names.

Cleanup must delete only resources within the namespace created by the test. Never share production signing keys, real clients, real tenants, or shared test keys across parallel tests.

### 3.2 Clean Up in Dependency Order

Reference order:

1. Stop generating new requests/jobs from the test client.
2. Revoke refresh tokens, opaque access tokens, sessions, and related grants.
3. Disable created test clients or credentials.
4. Delete test keys from KMS/HSM or the key registry and remove them from test JWKS/configuration.
5. Clear JWKS/introspection/authorization caches and namespaced cache entries.
6. Delete test data, files, messages, and artifacts.
7. Read back state to verify tokens are no longer active, keys are no longer trusted, and data is cleared.

Exact ordering depends on the system. For instance, you may need to keep a public key briefly so cache/rotation tests complete before deleting the key version. What matters is defining the final state clearly and never letting a pipeline exit with stray active credentials.

### 3.3 Cleanup Must Be Idempotent

Teardown may be invoked after a prior step already deleted a resource, after a test failure, or during a CI retry. Calling cleanup multiple times must not raise false errors or delete unrelated resources.

A cleanup operation should:

- Accept the exact ID/namespace created by the test.
- Treat an already-absent resource as success.
- Avoid broad wildcards that could touch other tests' data.
- Record success/failure status without logging secrets.
- Support verification via an independent state query after deletion.

### 3.4 Keep Fallback TTLs, Without Relying on TTL as the Sole Cleanup

Test tokens should have short lifetimes and test keys should have bounded lifecycles. TTLs reduce blast radius if teardown is missed. However, waiting for tokens to expire naturally does not replace token revocation, key deletion, or data cleanup. For opaque tokens and refresh tokens, update state at the authorization server/token store.

## 4. Cleaning Up Each Token Type

### 4.1 JWT Access Tokens

JWTs are typically self-contained tokens. The resource server checks signatures and claims such as `iss`, `aud`, and `exp` without necessarily querying the authorization server on every use. Therefore:

- Clearing the JWT string from a test variable does not revoke the issued token.
- Deleting the private key does not automatically invalidate tokens if verifiers still hold the corresponding public key.
- Removing the public key from JWKS does not take effect immediately if the resource server caches JWKS.
- If the system uses a `jti`-based denylist/revocation check, delete or update records per policy and verify that the verifier actually checks it.

Cleanup options:

1. Use a dedicated signing key per test run; after the test, remove the key from the trust set and refresh the JWKS cache in the test environment.
2. Use a very short token TTL as a risk-mitigation layer.
3. If the application supports revocation/introspection for JWTs, revoke via that mechanism and verify the resource server rejects the token.

Never share keys across parallel test suites if one test's teardown could break another test's token verification.

### 4.2 Opaque Access Tokens

Opaque tokens typically have server-side records or state at the authorization server. Cleanup should call the system-supported revocation endpoint/admin API or delete test records via a management fixture. Then:

- Call introspection and verify the token is no longer active.
- Verify the resource server rejects the token.
- Clear introspection caches by token or namespace.

Deleting only the token copy in the test client is insufficient because the token store can still hold the token active.

### 4.3 Refresh Tokens and Token Families

Refresh tokens can mint new access tokens. If tests exercise refresh token rotation, clean up the entire token family and session/grant created in the run. Verify that neither old refresh tokens nor the current token can obtain new access tokens after cleanup.

If the system uses reuse detection, do not reuse an already-revoked test family in another test. Give each scenario its own family so results do not depend on execution order.

### 4.4 Authorization Codes and Sessions

Authorization codes are short-lived, single-use credentials. Tests must verify a used code cannot be reused; after the scenario, delete authorization transactions, browser sessions, consents/grants, and test cookies by namespace. Never store cookies or session IDs in CI artifacts.

## 5. Cleaning Up Signing Keys, Encryption Keys, and JWKS

### 5.1 Test Signing Keys

Prefer generating ephemeral key pairs via cryptographic APIs or a test KMS. Public keys can be published in the test issuer's JWKS; private keys stay strictly within test scope. After tests:

- Delete private keys/key versions in the test provider if supported by the API.
- Remove the JWK from the test JWKS endpoint and issuer configuration.
- Clear the resource server's JWKS cache or run a controlled refresh.
- Verify tokens signed by the removed key are rejected after the verifier updates its trust set.

If multiple tests share one issuer/key, do not delete the key in one test's teardown while other tests still depend on it. Scope keys per run or manage lifecycles at the suite level.

### 5.2 HMAC Secrets

An HMAC secret is a shared secret for both signing and verifying. Never put secrets in source code, committed fixtures, command lines, or logs. Use dedicated test secrets fetched from the test environment's secret store or generated randomly at runtime. After tests, remove secrets from stores and test configurations per provider mechanisms.

### 5.3 Encryption Keys and Encrypted Data

If tests create DEKs/KEKs or wrapped keys, clean up key references, wrapping metadata, and test ciphertexts per policy. Deleting ciphertext while leaving keys behind may carry different risk than leaving keys capable of decrypting sensitive data; conversely, deleting keys too early can break teardown or recovery tests. Define exact ordering per test objective.

### 5.4 Do Not Promise Complete Byte Erasure in the JVM

In Java, a `PrivateKey` object may be managed by providers and the runtime. Calling `clear()` on a reference or setting it to `null` does not prove secret bytes were overwritten in memory. Some providers implement `javax.security.auth.Destroyable`, yet capability and effectiveness depend on the implementation.

Therefore:

- Minimize how long and how broadly secrets live in memory.
- Prefer KMS/HSM so private keys never leave into application memory.
- If test key bytes must be loaded, hold them in controllable buffers and zero buffers after import.
- Never write keys, tokens, or passwords into exceptions, dumps, or logs.
- Treat key deletion in KMS/HSM and access revocation as primary controls; do not claim complete heap zeroization if the runtime/provider does not guarantee it.

## 6. Java Example: Fixture and Teardown Management

The example below illustrates fixture structure. The interfaces are adapters supplied by the application/test harness; method names are not standard OAuth or JCA APIs.

~~~java
import java.util.UUID;

interface TestTokenAdmin {
    void revokeToken(String tokenId);
    boolean isActive(String tokenId);
    void revokeTokenFamily(String familyId);
    boolean isFamilyActive(String familyId);
}

interface TestKeyAdmin {
    void deleteKeyVersion(String keyVersionId);
    boolean keyVersionExists(String keyVersionId);
    void removeFromJwks(String keyId);
    boolean isPublishedInJwks(String keyId);
    void refreshVerifierJwksCache();
}

final class TokenSecurityFixture implements AutoCloseable {
    private final String runId = "it-" + UUID.randomUUID();
    private final TestTokenAdmin tokenAdmin;
    private final TestKeyAdmin keyAdmin;
    private String accessTokenId;
    private String refreshFamilyId;
    private String keyVersionId;
    private String keyId;

    TokenSecurityFixture(
            TestTokenAdmin tokenAdmin,
            TestKeyAdmin keyAdmin) {
        this.tokenAdmin = tokenAdmin;
        this.keyAdmin = keyAdmin;
    }

    String runId() {
        return runId;
    }

    void registerAccessToken(String tokenId) {
        this.accessTokenId = tokenId;
    }

    void registerRefreshFamily(String familyId) {
        this.refreshFamilyId = familyId;
    }

    void registerSigningKey(String keyVersionId, String keyId) {
        this.keyVersionId = keyVersionId;
        this.keyId = keyId;
    }

    @Override
    public void close() {
        RuntimeException cleanupFailure = null;

        if (refreshFamilyId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure,
                    () -> tokenAdmin.revokeTokenFamily(refreshFamilyId));
        }
        if (accessTokenId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure,
                    () -> tokenAdmin.revokeToken(accessTokenId));
        }
        if (keyId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure,
                    () -> keyAdmin.removeFromJwks(keyId));
            cleanupFailure = runCleanupStep(cleanupFailure,
                    keyAdmin::refreshVerifierJwksCache);
        }
        if (keyVersionId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure,
                    () -> keyAdmin.deleteKeyVersion(keyVersionId));
        }

        if (refreshFamilyId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure, () -> {
                if (tokenAdmin.isFamilyActive(refreshFamilyId)) {
                    throw new IllegalStateException("refresh family remains active");
                }
            });
        }
        if (accessTokenId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure, () -> {
                if (tokenAdmin.isActive(accessTokenId)) {
                    throw new IllegalStateException("access token remains active");
                }
            });
        }
        if (keyId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure, () -> {
                if (keyAdmin.isPublishedInJwks(keyId)) {
                    throw new IllegalStateException("test key remains in JWKS");
                }
            });
        }
        if (keyVersionId != null) {
            cleanupFailure = runCleanupStep(cleanupFailure, () -> {
                if (keyAdmin.keyVersionExists(keyVersionId)) {
                    throw new IllegalStateException("test key version still exists");
                }
            });
        }

        if (cleanupFailure != null) {
            throw new IllegalStateException(
                    "Test security fixture cleanup failed for " + runId,
                    cleanupFailure);
        }
    }

    private static RuntimeException runCleanupStep(
            RuntimeException previousFailure, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException ex) {
            if (previousFailure == null) {
                return ex;
            }
            previousFailure.addSuppressed(ex);
        }
        return previousFailure;
    }
}
~~~

Real fixtures must also add adapters for sessions, clients, opaque tokens, caches, and data. The example demonstrates three principles: clean up only registered resources belonging to the current run, keep attempting independent cleanup steps even if one step fails, and verify state after deletion. Adapters must treat "already absent" as success for repeatability, while permission or connection errors must still be reported.

### Usage with JUnit 5

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class TokenExchangeIntegrationTest {
    private TokenSecurityFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = createIsolatedFixture();
    }

    @AfterEach
    void tearDown() {
        if (fixture != null) {
            fixture.close();
        }
    }

    // Test methods create tokens/keys and register IDs with the fixture.
}
~~~

In real tests, the fixture factory must create resources in an isolated namespace and return adapters connected to the test authorization server/KMS. Do not share fixtures across parallel tests unless their lifecycles are safely coordinated.

For resources created incrementally where setup might fail mid-way, register cleanup immediately after each resource is created. Do not wait until the end of setup to register everything, as a mid-setup failure would leave resources unmanaged by teardown.

## 7. Verifying Cleanup Actually Completed

Do not merely assert that the delete call returned without error. Read back state using the appropriate API or data store:

| Target | Post-Cleanup Verification |
| --- | --- |
| Opaque access token | Introspection returns `active=false` or token no longer exists |
| Refresh token | Refresh fails; test family/session is no longer active |
| Test JWT | Verifier rejects after test key is removed from trust set/cache per design |
| Signing key | Key version no longer exists or is no longer usable in test KMS |
| JWKS | Test `kid` is no longer published; verifier refreshed cache |
| Client secret | Test client is disabled/deleted and credentials no longer authenticate |
| Cache/session | No entries remain bearing the run ID |
| Database | No fixture records remain belonging to the run ID |
| Files/artifacts | No keystores, token dumps, or sensitive files remain in retained output |

JWTs require careful verification: if the test key was removed from the issuer yet the verifier keeps the public key cached, the token may remain valid during the cache window. Cleanup tests should wait for or trigger a cache refresh per contract and then verify token rejection. If the system intentionally allows key overlap during rotation, expected results must account for that overlap window.

### Primary Cleanup Test

A cleanup integration test can perform:

1. Create a test issuer/key pair and publish the public key.
2. Issue a JWT and opaque token; create a refresh token family.
3. Verify the tokens are accepted before cleanup.
4. Run teardown.
5. Verify the opaque token is inactive, the refresh token cannot issue access tokens, the key is gone from KMS/JWKS, and the JWT is rejected by the verifier after cache refresh.
6. Verify the run's database/cache/storage namespace has no remaining data.
7. Run teardown a second time and verify the operation still succeeds.

This test checks both cleanup effectiveness and idempotency. You can also add scenarios for teardown when test assertions fail or when one deletion step returns an error.

## 8. Handling Cleanup When Tests Fail

### Cleanup Failures Must Be Visible

If both the main assertion and teardown fail, test reports must preserve both causes. Never catch cleanup exceptions and log them only at debug level; doing so can turn a pipeline green while live tokens or keys remain. Teardown failures must fail the job or produce a distinct failure state handled by a CI gate.

### Use try/finally for Resources Outside Framework Lifecycles

For manually created files, servers, processes, or clients, use `try/finally` or `AutoCloseable`/try-with-resources. JUnit `@AfterEach` and `@AfterAll` are useful hooks, but do not replace managing resources partially created during setup.

### Maintain a Sweeper for Killed Test Runs

CI runners may be canceled abruptly, lose connectivity, or be terminated before teardown runs. A dedicated sweeper in the test environment can locate resources by prefix and creation timestamp, then delete them after a safe TTL. The sweeper must act only on test namespaces and require auditing and dry-run verification on initial rollout.

### Never Use Arbitrary Production Cleanup APIs

Tests should run against dedicated issuers, databases, KMS projects/accounts, and tenants. Never grant fixtures permission to delete signing keys or tokens in shared environments. If integration testing against a shared service is unavoidable, issue namespace-scoped credentials permitted to clean up only the resources they created.

## 9. Artifacts, Logs, and Secret Hygiene

Check locations that commonly retain credentials accidentally:

- `target/`, `build/`, test report directories, and temporary directories.
- Logs of the authorization server, resource server, mock server, and CI runner.
- Screenshots, HTTP traces, HAR files, heap dumps, and crash dumps.
- Environment variable captures, debug output, and command history.
- Test fixture JSON/YAML, keystores, PEM, PKCS#12, and temporary config files.
- Artifacts uploaded for debugging or passed between pipeline stages.

Never write raw access tokens, refresh tokens, private keys, HMAC secrets, passwords, or authorization headers into test reports. When correlation is needed, use synthetic IDs or non-authenticating fingerprints. Log masking is a helpful backup; avoiding emitting secrets in logs from the start is best.

For temporary keystore files, create them in a restricted-permission directory, name them with the run ID, and delete them in teardown. Verify the pipeline does not upload that directory as a generic artifact. If tests must preserve evidence, retain only reports scrubbed of secrets and sensitive data.

## 10. Cleanup Test Matrix

| Scenario | Action | Expectation |
| --- | --- | --- |
| Test passes | Run normal teardown | All test tokens/keys/data cleaned up and verified |
| Assertion fails | Intentionally fail test | Teardown still runs and cleanup failures are still reported |
| Setup fails mid-way | Create partial resources then throw | Already-created resources are cleaned up |
| Cleanup runs twice | Call close/teardown again | Succeeds without touching resources outside namespace |
| Opaque token | Revoke then introspect | `active` is false |
| Refresh token | Revoke family then refresh | No new access token issued |
| JWT with dedicated key | Remove key, refresh JWKS cache | Verifier rejects test JWT |
| Stale JWKS cache | Remove key while keeping simulated cache | Test detects token stays accepted until cache refreshes |
| Parallel tests | Clean up run A while run B is active | Run B's resources are unaffected |
| CI terminated | Simulate skipped teardown | Sweeper finds and deletes expired runs beyond TTL |
| Secrets in reports | Scan reports/artifacts | Zero raw tokens, keys, or credentials present |

## 11. Pre-Release Test Suite Checklist

- [ ] Tests use dedicated issuers, clients, tenants, and keys in the test environment.
- [ ] Each run has a unique namespace/ID for precise cleanup.
- [ ] Access tokens, opaque tokens, refresh families, sessions, and authorization grants all have revocation plans.
- [ ] Test JWTs use dedicated keys; JWKS and verifier caches are verified after key removal.
- [ ] Test KMS/HSM key versions, certificates, and client credentials are deleted or disabled per policy.
- [ ] Cleanup is registered immediately after each resource is created successfully.
- [ ] Teardown executes on assertion failures and mid-setup failures.
- [ ] Cleanup is idempotent, performs readback verification, and reports errors clearly.
- [ ] Teardown failures fail the CI job or trigger an equivalent gate.
- [ ] Caches, databases, queues, object storage, and temp files hold no leftover run data.
- [ ] Test reports, logs, and artifacts contain no raw tokens or keys.
- [ ] A namespace-scoped sweeper handles abruptly terminated runs.

## Key Takeaways

**Cleaning up tokens and keys is part of the integration test outcome.** Clearing a variable holding a JWT does not revoke the JWT; deleting a private key does not automatically make verifiers forget the public key; deleting a client's copy of a refresh token does not make the token store invalidate it. Revoke tokens where state is managed, remove keys from trust sets/KMS, refresh caches, delete artifacts, and read back state. Every test run must own isolated resources, teardown must be idempotent, and any cleanup failure must surface in CI results.

### References

- IETF RFC 7517 — JSON Web Key (JWK), key formats and JWKS: https://www.rfc-editor.org/rfc/rfc7517
- IETF RFC 7519 — JSON Web Token (JWT), claims and expiration: https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 7009 — OAuth 2.0 Token Revocation: https://www.rfc-editor.org/rfc/rfc7009
- IETF RFC 7662 — OAuth 2.0 Token Introspection: https://www.rfc-editor.org/rfc/rfc7662
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- OWASP Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
