# Recovery contract tests

## 1. What do contract tests protect in the recovery flow?

**Recovery contract tests** verify that the provider and consumer of an API or event agree on the structure, semantics, and observable guarantees of that interface. In an account recovery flow, a small contract change can cause a client to grant permissions too early, send alerts to the wrong recipient, or leak account existence.

For example, one consumer understands the `RecoveryInitiated` event as "request recorded", whereas a newer version begins interpreting it as "user has been verified". Both sides still exchange valid JSON yet disagree on what actions are authorized. Contract tests must help catch this kind of semantic drift, not only missing-field errors.

A recovery contract typically needs to answer:

- Which party has authority to supply data or establish an event?
- What structure and limits apply to the request or payload?
- Which responses appear in each defined state?
- What does that state allow the client or consumer to do?
- What data must never be exposed on this surface?
- Which changes are compatible with currently supported versions?

Contract tests are one part of a testing strategy. They do not by themselves prove that tokens are consumed atomically in the DB, that all race conditions are prevented, or that sessions are revoked across all nodes.

## 2. Distinguishing contract tests from other test layers

| Test type | Primary question | Example in account recovery |
|---|---|---|
| Unit test | Does one component handle local rules properly? | Mapper converting internal state to response codes |
| Contract test | Are two parties compatible on communication and committed semantics? | Provider returns the exact public response for a prepared state |
| Integration test | Do real components coordinate properly at boundaries? | HTTP, DB, and credential store together handle token usage |
| End-to-end test | Does a broad journey work under deployment configuration? | User requests recovery, receives instructions, verifies, and regains access |

A contract test can run a real provider against a test database, so technically it also integrates multiple components. The distinction here lies in the goal: contract tests focus on commitments between two parties rather than covering all internal execution details.

If the provider is replaced entirely by a mock programmed to return expected values, the test only proves the consumer understands that mock. A **provider verification** step is needed to replay published interactions against the actual provider version to be deployed.

## 3. Surfaces needing separate contracts

Do not lump all interfaces into one giant "recovery" schema. Each surface has different consumers and trust levels.

| Surface | Commitments to clarify |
|---|---|
| Public initiation API | Enumeration-resistant responses, permitted data disclosure, and input limits |
| Case tracking API | Read permissions, data scope, and meaning of current state |
| Verification or completion API | Required capabilities, operation purpose, success and error responses |
| Internal Identity/Session API | Caller permissions, account and tenant bindings, and effect scope |
| Recovery events | Emitter, business timing, schema, and version semantics |
| Notification send requests | Notification type, recipient binding, send deadline, and allowed rendered data |
| Provider callbacks | Source verification method, job identifier, and meaning of delivery signals |

Public API contracts should not reuse internal DTOs directly. A field needed by Risk Service may be completely inappropriate to return to an unauthenticated caller.

In this lesson, endpoint names, states, and result codes are design examples. They do not claim the current module contains those corresponding APIs or fixtures.

## 4. Contracts cover structure, semantics, and permissions

### 4.1. Structure

The structural part describes method, path, headers, content type, required fields, data types, sizes, allowed values, and response shapes. For events, include event type, schema version, and correlation identifiers.

A string field type alone is not enough to express all constraints. `requestId`, `locale`, `actionUrl`, and `token` may all be strings yet have vastly different purposes, validation rules, and protection requirements.

### 4.2. Semantics

Semantics answer what a state or code means. For example:

| Value | Valid meaning | Misinterpretation to block |
|---|---|---|
| `REQUEST_ACCEPTED` in public response | System returns a generic acceptance notice per contract | A corresponding account definitely exists |
| `WAITING` | Request is inside a policy-mandated waiting period | Timer expiry guarantees recovery will succeed |
| `READY_FOR_NEXT_STEP` | Can perform the specified step if corresponding permissions are met | Authorized to perform any security modification |
| `RecoveryInitiated` | Record has been initialized per producer contract | Sender's identity has been verified |
| `NotificationDelivered` | Delivery signal exists per channel definition | Account owner read and consented to recovery |

Contract tests can verify consumer mappings and reactions to these values. Decisions affecting an account must still be enforced by the authoritative service, not merely by client-side display conditions.

### 4.3. Permissions and data classification

Contracts must specify which credentials or capabilities are required and which data callers are allowed to see. An account ID in the request body does not replace authorization checks; a `producer` field in JSON does not replace source authentication.

A schema with `additionalProperties: true` may suit a consumer that tolerates extra fields, but it does not guarantee the provider avoids leaking data. Separate **consumer forward-compatible reading** from **provider data egress policy**. Public responses need field-limiting mechanisms by purpose, even when consumers normally ignore unknown fields.

## 5. Example public initiation API contract

Suppose an API has the following illustrative contract:

```http
POST /recovery-requests
Content-Type: application/json

{
  "identifier": "user@example.test",
  "declaredLoss": "MFA_DEVICE"
}
```

When input is syntactically valid and not rate-limited, the public response does not distinguish whether a corresponding account exists:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "code": "RECOVERY_REQUEST_ACCEPTED",
  "message": "If the information matches, instructions will be sent via the registered channel."
}
```

In this example, `202` represents an acceptance response under the public contract, not a claim that a real case record was created for every input. The provider may create a record only when the account and internal policies qualify.

### What to verify

1. Method, path, and content type match the contract.
2. Both provider states—"eligible account exists" and "no matching account"—produce the same public response shape and identical message in the same language.
3. No `accountExists`, `accountId`, `mfaEnabled`, partially masked recipient address, or internal risk reasons appear.
4. Clients do not use `RECOVERY_REQUEST_ACCEPTED` to authorize proceeding into a sensitive operation.
5. `Cache-Control` satisfies the no-store caching rule chosen for this API.

The contract can still specify different responses for malformed JSON, oversized payloads, or rate limits. Test these cases separately and avoid letting differing error reasons leak account state unintentionally. Do not require every request under every condition to return `202`.

Checking identical responses also does not prove the two branches have no timing differences. Timing analysis requires appropriate measurements and tests in a controlled environment.

## 6. Java example verifying a provider over real HTTP

This example uses JUnit and Java's HTTP client. It is a base test class: projects must supply provider state setup and a JSON parser. That setup must not replace the endpoint under test with a mock returning fixed answers.

```java
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Arrays;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

abstract class RecoveryInitiationContractTest {
    protected abstract InitiationFixture given(ProviderState state);
    protected abstract Map<String, Object> parseJsonObject(String json);

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    @Test
    void publicAcknowledgmentDoesNotRevealAccountExistence()
            throws Exception {
        Map<String, Object> known = invokeAndVerify(
                given(ProviderState.KNOWN_ELIGIBLE_ACCOUNT));
        Map<String, Object> unknown = invokeAndVerify(
                given(ProviderState.UNKNOWN_IDENTIFIER));

        assertEquals(known, unknown);
    }

    private Map<String, Object> invokeAndVerify(InitiationFixture fx)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(fx.endpoint())
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept-Language", "en")
                .POST(HttpRequest.BodyPublishers.ofString(fx.requestJson()))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        assertEquals(202, response.statusCode());

        String mediaType = response.headers()
                .firstValue("Content-Type").orElse("")
                .split(";", 2)[0].trim();
        assertTrue("application/json".equalsIgnoreCase(mediaType));

        String cacheControl = String.join(",",
                response.headers().allValues("Cache-Control"));
        boolean noStore = Arrays.stream(cacheControl.split(","))
                .map(String::trim)
                .anyMatch("no-store"::equalsIgnoreCase);
        assertTrue(noStore);

        Map<String, Object> body = parseJsonObject(response.body());
        assertEquals(Set.of("code", "message"), body.keySet());
        assertEquals("RECOVERY_REQUEST_ACCEPTED", body.get("code"));
        assertInstanceOf(String.class, body.get("message"));
        assertFalse(((String) body.get("message")).isBlank());
        return body;
    }

    enum ProviderState {
        KNOWN_ELIGIBLE_ACCOUNT,
        UNKNOWN_IDENTIFIER
    }

    record InitiationFixture(URI endpoint, String requestJson) {}
}
```

Assumptions of the example:

- `given(...)` prepares persistent data and appropriate inputs for each state, with the endpoint pointing to the provider under test.
- `parseJsonObject(...)` uses a real JSON parser; do not compare JSON strings by field order.
- The same language is used across both interactions so localization does not affect the comparison.
- This response's contract permits only two public fields. If fields are added, the change must be reviewed under data classification rather than letting consumers ignore fields and assuming it is safe.
- Timeouts are illustrative test choices, not general service performance requirements.

The test does not hardcode the verbatim message sentence to a client constant; it verifies the text is non-blank and does not distinguish the two internal states in the same context. The `code` field is the machine-readable value with a stable contract in this example.

Using synthetic data keeps assertions from exposing real information. In tests containing tokens or evidence, prevent failure messages from dumping entire sensitive payloads.

## 7. Provider state must be real, verifiable state

Provider state describes the initial conditions required for the provider to return an outcome. For example:

| Provider state | Conditions to prepare | What to avoid |
|---|---|---|
| Record waiting | Consistent record, timestamps, and view permissions | Mocking only the mapper to force returning `WAITING` |
| Valid token | Matching account, purpose, and unused state | Disabling all token checks in the test profile |
| Expired token | Time source and matching expiration data | Changing only a fixture label while the provider still uses a real clock |
| Insufficient permission to view record | Caller's real identity fails permission checks | Calling the controller directly and bypassing security filters |
| Notification destination revoked | Binding and policy prepared appropriately | Having a mock resolver return any arbitrary email |

The mechanism for setting up provider state must be isolated from production surfaces. If an internal setup API is used for verification, it must exist or be accessible only in the test environment with proper controls; never expose token generation or verification bypass on a public endpoint.

State must also be independent across tests. One test must not rely on a token created by a previous test, because changing execution order can cause flakiness and mask contract mismatches.
