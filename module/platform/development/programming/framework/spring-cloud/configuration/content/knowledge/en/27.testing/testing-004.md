# Testing the Config Server API with Known Configuration Data

## 1. Objective of Config Server API Testing

Config Server serves configuration by application name, profile, and label. An HTTP `200 OK` response only proves that the request succeeded at the HTTP layer. It does not prove that the server returned the right repository, right revision, right property sources, or right values required by the application.

Testing the API with known configuration data verifies the contract between Config Client and Config Server:

- Correct application name, profile, and label.
- Correct Git repository revision.
- Presence of both shared property sources and application-specific property sources.
- Property source ordering reflecting the precedence rules.
- Effective values of the test keys matching the prepared fixture.
- Proper response format and enforced access control.
- Missing config, invalid labels, or backend failures handled according to the running version's contract.

This testing is especially useful in CI before releasing changes to a configuration repository. Instead of merely checking whether YAML parses, the pipeline queries Config Server against a known fixture and compares the response with expected outcomes.

## 2. Distinguishing API Tests from Client Integration Tests

Config Server API tests and Config Client integration tests verify two different boundaries:

| Test Type | Component Under Test | What Can Be Concluded |
|---|---|---|
| Config Server API/contract test | Config Server HTTP endpoints and Environment response. | The server returns the expected application/profile/label, revision, property sources, and data. |
| Config Client integration test | Spring Boot application with Config Client. | The client loads property sources, binds `@ConfigurationProperties`, and applies local/remote overrides in the right order. |
| Refresh test | Running client and refresh mechanism. | The client re-fetches configuration and refresh-capable beans receive updated values. |

An API test does not prove that client beans bound successfully, that environment variables or command-line arguments do not override remote properties, or that `@RefreshScope` recreated its target. Those must be tested separately at the client layer.

## 3. Preparing a Git Fixture with Deterministic Data

A reliable test requires knowing the exact configuration contents and revision Config Server will read. Use a dedicated test repository, dedicated test branches/tags, and data free of real secrets.

Example repository structure:

```text
config-repo-test/
├── application.yml
├── application-qa.yml
├── catalog-service.yml
└── catalog-service-qa.yml
```

Contents of `application.yml` providing shared values:

```yaml
platform.region: ap-southeast-1
feature.audit-enabled: false
catalog.max-page-size: 100
catalog.source: shared-default
```

`application-qa.yml` overrides a shared value per profile:

```yaml
feature.audit-enabled: true
```

`catalog-service.yml` provides application-specific configuration:

```yaml
catalog.max-page-size: 80
catalog.source: catalog-default
```

`catalog-service-qa.yml` overrides application-specific configuration per profile:

```yaml
catalog.max-page-size: 40
catalog.source: catalog-qa
```

For a request to `catalog-service` with profile `qa`, expected results across Config Server property sources:

| Property | Expected Effective Value | Highest-Priority Source Containing the Key |
|---|---:|---|
| `platform.region` | `ap-southeast-1` | `application.yml` |
| `feature.audit-enabled` | `true` | `application-qa.yml` |
| `catalog.max-page-size` | `40` | `catalog-service-qa.yml` |
| `catalog.source` | `catalog-qa` | `catalog-service-qa.yml` |

The values `80` and `100` may still appear in lower-priority property sources. Tests must verify the effective value according to property source order, rather than merely checking that an expected value appears somewhere in the response.

## 4. Pinning Labels and Revisions for Repeatable Tests

Do not use a branch actively updated by developers as the sole fixture. If the branch contents change between runs, tests can fail even though no test code changed.

Fixture creation workflow:

1. Commit test configuration files to a dedicated repository.
2. Create an immutable tag, e.g., `config-fixture-2026-11`.
3. Capture the commit SHA the tag points to.
4. Configure Config Server to point to the test repository and allow requests to use that tag as a label.
5. Call the API with the explicit label in every test.
6. Compare the `version` field in the response against the recorded commit SHA.

Get the SHA of the tag:

```bash
git rev-parse 'config-fixture-2026-11^{commit}'
```

Do not assume `main`, `master`, or `HEAD` is a stable fixture. If a moving branch must be tested, the pipeline must capture the expected SHA at the same point in time and record the tested revision in the report.

## 5. Primary Endpoint to Test

The standard Environment endpoint has the form:

```text
GET /{application}/{profile}/{label}
```

Example:

```text
GET https://config-test.internal/catalog-service/qa/config-fixture-2026-11
```

Components:

- `application`: application name, usually corresponding to `spring.application.name`.
- `profile`: one or more profiles requested by the client.
- `label`: branch, tag, or commit selected in the backend repository.

The JSON response typically contains metadata and a list of property sources:

```json
{
  "name": "catalog-service",
  "profiles": ["qa"],
  "label": "config-fixture-2026-11",
  "version": "EXPECTED_COMMIT_SHA",
  "propertySources": [
    {
      "name": ".../catalog-service-qa.yml",
      "source": {
        "catalog.max-page-size": 40,
        "catalog.source": "catalog-qa"
      }
    },
    {
      "name": ".../catalog-service.yml",
      "source": {
        "catalog.max-page-size": 80,
        "catalog.source": "catalog-default"
      }
    }
  ]
}
```

This is a condensed response to illustrate structure; the actual count, names, and ordering of property sources depend on the backend, profile, search paths, and Spring Cloud Config version. Do not hardcode full source path names if they contain temporary clone directories or changing environment details.

## 6. Quick Checks with curl and jq

Call the endpoint and request JSON:

```bash
curl --fail-with-body \
  --header "Accept: application/json" \
  "https://config-test.internal/catalog-service/qa/config-fixture-2026-11"
```

If Config Server requires a Bearer token:

```bash
curl --fail-with-body \
  --header "Accept: application/json" \
  --header "Authorization: Bearer ${CONFIG_TEST_TOKEN}" \
  "https://config-test.internal/catalog-service/qa/config-fixture-2026-11"
```

Do not place real tokens directly in command text or URLs. Provide tokens through a secret store/CI secret and ensure shell traces, process logs, and CI outputs do not print those values.

Inspect metadata:

```bash
curl --silent --show-error \
  --header "Accept: application/json" \
  "${CONFIG_SERVER_URL}/catalog-service/qa/config-fixture-2026-11" \
  | jq '{name, profiles, label, version}'
```

Inspect values in property sources:

```bash
curl --silent --show-error \
  --header "Accept: application/json" \
  "${CONFIG_SERVER_URL}/catalog-service/qa/config-fixture-2026-11" \
  | jq '[.propertySources[] | .source]'
```

The second command displays sources for debugging. In production pipelines, filter specifically for non-sensitive keys instead of printing the entire response; Config Server might return properties containing internal information or decrypted secrets.

## 7. Determining Effective Values from propertySources

Config Server returns the `propertySources` list in precedence order: earlier sources take higher priority than later ones. When multiple sources contain the same key, the first source containing that key determines the value in Config Server's Environment.

With the fixture above:

- `catalog-service-qa.yml` overrides `catalog-service.yml`.
- Application-specific files override shared files `application-qa.yml` or `application.yml` when keys overlap.
- `application-qa.yml` overrides shared values in `application.yml`.

For general-purpose testing, write a helper to find the first occurrence of a key in the source list:

```java
static Object effectiveValue(
        List<Map<String, Object>> sources,
        String propertyName) {

    for (Map<String, Object> source : sources) {
        if (source.containsKey(propertyName)) {
            return source.get(propertyName);
        }
    }

    throw new AssertionError(
            "Property not found in Config Server response: " + propertyName);
}
```

This helper tests the property source order returned by Config Server. It does not simulate the client's full Spring Boot `Environment`, which may also include system properties, environment variables, command-line arguments, local config data, and other property sources.

## 8. Writing API Contract Tests with JUnit and REST Assured

REST Assured helps send HTTP requests and assert JSON responses in JUnit. Tests should receive the Config Server URL, test token, and expected commit SHA from CI environment configuration.

Example test:

```java
import io.restassured.http.ContentType;
import io.restassured.response.Response;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static io.restassured.RestAssured.given;
import static org.junit.jupiter.api.Assertions.*;

class ConfigServerApiTest {

    private final String baseUrl = System.getenv("CONFIG_SERVER_URL");
    private final String expectedVersion = System.getenv("EXPECTED_CONFIG_SHA");

    @Test
    void returnsExpectedEnvironmentForKnownApplicationProfileAndLabel() {
        Response response = given()
                .baseUri(baseUrl)
                .accept(ContentType.JSON)
            .when()
                .get("/catalog-service/qa/config-fixture-2026-11")
            .then()
                .statusCode(200)
                .extract()
                .response();

        assertEquals("catalog-service", response.jsonPath().getString("name"));
        assertTrue(response.jsonPath().getList("profiles", String.class).contains("qa"));
        assertEquals("config-fixture-2026-11",
                response.jsonPath().getString("label"));
        assertEquals(expectedVersion, response.jsonPath().getString("version"));

        List<Map<String, Object>> sources =
                response.jsonPath().getList("propertySources.source");

        assertEquals("ap-southeast-1",
                effectiveValue(sources, "platform.region"));
        assertEquals(true,
                effectiveValue(sources, "feature.audit-enabled"));
        assertEquals(40,
                ((Number) effectiveValue(sources, "catalog.max-page-size")).intValue());
        assertEquals("catalog-qa",
                effectiveValue(sources, "catalog.source"));
    }

    private static Object effectiveValue(
            List<Map<String, Object>> sources,
            String propertyName) {
        for (Map<String, Object> source : sources) {
            if (source.containsKey(propertyName)) {
                return source.get(propertyName);
            }
        }
        throw new AssertionError("Missing property: " + propertyName);
    }
}
```

The example assumes the YAML fixture is loaded as dotted property keys and the JSON parser returns `feature.audit-enabled` as a Boolean. If the backend or version in use represents data differently, adjust assertions to the actual response instead of making unsafe casts.

In real projects, verify that `baseUrl` and `expectedVersion` are non-empty before running tests. You can pass a Bearer token via a REST Assured request filter; do not hardcode tokens in source code.

## 9. Verifying Precedence Order, Not Just Value Presence

An assertion like `contains("catalog.max-page-size", 40)` is insufficient if a lower- or higher-priority source also contains that key. You must check the effective value using the first source containing the property, and optionally verify that lower-priority values remain present as expected.

Example verifying the order of two sources with overlapping keys:

```java
int appQaIndex = indexOfSourceContaining(sources, "catalog.max-page-size", 40);
int appDefaultIndex = indexOfSourceContaining(sources, "catalog.max-page-size", 80);

assertTrue(appQaIndex >= 0, "QA application source must be present");
assertTrue(appDefaultIndex > appQaIndex,
        "QA-specific source must have higher precedence than application default");
```

Illustrative helper:

```java
static int indexOfSourceContaining(
        List<Map<String, Object>> sources,
        String key,
        Object expectedValue) {
    for (int i = 0; i < sources.size(); i++) {
        if (expectedValue.equals(sources.get(i).get(key))) {
            return i;
        }
    }
    return -1;
}
```

If multiple sources share the same value, identify the source via `name` metadata matching the fixture or use a distinct marker value per file. Do not tie tests to Config Server's temporary clone path if that path varies by environment.

## 10. Testing Application, Profile, and Label Separately

Each segment of the endpoint can expose different configuration issues. Create separate tests to pinpoint where a failure lies.

| Test Case | Sample Request | Key Assertion |
|---|---|---|
| Matching application/profile/label | `/catalog-service/qa/config-fixture-2026-11` | Metadata and values match the fixture. |
| Different application | `/billing-service/qa/config-fixture-2026-11` | Does not mistakenly receive `catalog-service`-specific properties. |
| Different profile | `/catalog-service/dev/config-fixture-2026-11` | Only property sources matching the `dev` profile are included. |
| Different label | `/catalog-service/qa/release-previous` | Response reflects the known revision of the older label. |
| Default label | `/catalog-service/qa` | Server uses configured default label; test specifies expected value. |
| Multiple profiles | `/catalog-service/qa,metrics/config-fixture-2026-11` | Metadata and source ordering match the profile list per version contract. |

With multiple profiles, profile ordering can affect the outcome. Use a fixture with overlapping keys between two profiles to prove which profile takes higher precedence in the deployed Spring Cloud Config version.

Labels containing `/` or special characters must be URL-encoded according to HTTP client and endpoint rules. Do not manually concatenate URL strings if labels come from external input.

## 11. Verifying Content Type and Response Format

Config Server can serve the Environment as JSON as well as formatted endpoints like YAML or properties. API contract tests should confirm the exact media type consumed by clients.

Example with JSON:

```bash
curl --silent --show-error --include \
  --header "Accept: application/json" \
  "${CONFIG_SERVER_URL}/catalog-service/qa/config-fixture-2026-11"
```

Verify:

- HTTP status matches the contract.
- `Content-Type` is JSON compatible with the client.
- The body parses into an Environment response.
- Metadata and property source fields are present.

If clients use YAML/properties endpoints instead of Environment JSON, test those formats separately and parse the body using the actual parser the client uses. Do not merely check if the response contains the string `catalog.max-page-size`; an HTML response from a reverse proxy or error page could contain the same string.

## 12. Testing Errors and Invalid Responses

Negative tests detect when the server returns wrong configuration or masks backend failures. They should cover:

| Case | What to Verify |
|---|---|
| Non-existent application | Status and body match version contract; does not mistakenly serve another application's config. |
| Profile without specific file | Shared configuration is still returned per rules, or error returned when required source is missing. |
| Non-existent label | Server does not silently serve another revision outside defined fallback policy. |
| Git repository unavailable | Timeout/error is observed; does not unintentionally serve stale fixture if policy forbids stale data. |
| Git authentication failure | Server reports backend error; does not leak credentials in response/logs. |
| Invalid YAML syntax | Pipeline/tests catch parse error before releasing configuration. |
| Missing property | Tests catch missing required key rather than only confirming HTTP 200. |
| Duplicate key across property sources | Tests verify the highest-priority source wins. |

Specific status codes for missing application/profile/label or backend failures can vary by endpoint, backend, and version. Before locking down assertions, record the actual response of the deployed version and treat it as an intentional API contract.

## 13. Testing API Security

If Config Server requires authentication, test both valid and invalid requests:

1. No credentials: request is rejected according to policy.
2. Invalid/expired token: request must not receive configuration.
3. Valid token lacking application permissions: allowed or denied strictly per authorization policy.
4. Properly scoped token: reads only the granted application/profile/label.
5. HTTPS requests: certificate chain and hostname are verified.
6. Responses/logs: do not expose tokens, plaintext secrets, or private keys beyond allowed scope.

Example testing an unauthenticated request:

```java
given()
    .baseUri(baseUrl)
    .accept(ContentType.JSON)
.when()
    .get("/catalog-service/qa/config-fixture-2026-11")
.then()
    .statusCode(401);
```

This example assumes the endpoint uses HTTP Basic/Bearer authentication configured to return `401` when identity is missing. If a security filter returns `403` or a gateway has its own response, test against the actual policy. The crucial requirement is that the request must not receive protected property sources.

Do not use production secrets in fixtures. Security tests should only use short-lived, narrowly scoped credentials and dummy data.

## 14. Checking Endpoints with a Shell Script Containing Assertions

A CI script can call the endpoint, save the response to a temporary file, and verify metadata/values using `jq`:

```bash
#!/usr/bin/env bash
set -euo pipefail

url="${CONFIG_SERVER_URL}/catalog-service/qa/config-fixture-2026-11"
response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

status="$(curl --silent --show-error \
  --output "$response_file" \
  --write-out '%{http_code}' \
  --header "Accept: application/json" \
  "$url")"

test "$status" = "200"
jq -e '.name == "catalog-service"' "$response_file" >/dev/null
jq -e '.profiles | index("qa") != null' "$response_file" >/dev/null
jq -e '.label == "config-fixture-2026-11"' "$response_file" >/dev/null
jq -e '[.propertySources[].source["catalog.max-page-size"]] | any(. == 40)' \
  "$response_file" >/dev/null
```

The final assertion only proves the value `40` appears in one source. To prove the effective value, check source ordering or use the Java test from earlier to locate the first source containing the key. When the fixture changes, update expected values and the commit SHA alongside it.

If the response may contain decrypted secrets, do not upload the response as a public CI artifact and do not print the body on test failure. Store temporary files with restricted permissions and report only the name of the failed assertion.

## 15. Testing Client Binding After the API Contract Passes

Once API tests confirm Config Server returns the right Environment, test an actual Config Client application.

Example client properties:

```java
@ConfigurationProperties(prefix = "catalog")
public record CatalogProperties(int maxPageSize, String source) {
}
```

The client integration test should verify:

- `spring.application.name` matches the application called in the API test.
- Active profile and label match the fixture.
- Config Client connects to the right test Config Server.
- `CatalogProperties.maxPageSize()` equals `40`.
- `CatalogProperties.source()` equals `catalog-qa`.
- Local/environment/command-line property sources do not unexpectedly override the fixture.
- Validation fails if a required property is missing or has the wrong type.

This is a client-side test. Do not try to conclude binding success solely from Config Server's JSON response.

## 16. Organizing Tests in CI/CD

A configuration pipeline can be split into stages:

1. **Static validation**: parse YAML/Properties, check schemas and file naming rules.
2. **Fixture validation**: verify fixture branch/tag and expected commit SHA.
3. **Config Server API test**: call endpoints by application/profile/label, check metadata, property sources, and effective values.
4. **Negative/security test**: check invalid labels, wrong applications, unauthorized tokens, and malformed responses.
5. **Client integration test**: launch a test client against the Config Server fixture and verify binding.
6. **Promotion gate**: allow releasing the configuration repository only when mandatory assertions pass.
7. **Post-deploy smoke test**: after release, query the target environment's endpoint and compare revision/label against the release record.

Keep test fixtures separate from the production config repository if possible. If using the same repository, use immutable tags, include no real secrets, and restrict the pipeline to read-only access.

## 17. Common Testing Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Test passes even with wrong priority value | Only checked that a value appears in any source. | Find the first source containing the key and assert the effective value. |
| Test results change between runs | Using a mutable branch/tag or an updated fixture repo. | Pin an immutable tag and expected commit SHA. |
| Test reads the wrong profile | Wrong active profile or URL path. | Assert `profiles` in the response and use explicit URLs. |
| Test gets shared source but misses specific source | Wrong application name or file naming. | Check `spring.application.name` and naming conventions. |
| API returns 200 but body is not JSON | Reverse proxy/login page/error handler returns HTML. | Assert Content-Type and parse the body before checking fields. |
| `version` mismatch | Label points to another commit or server clone/cache is stale. | Verify tag SHA, backend refresh, and response metadata. |
| Security test passes erroneously | Status code assertion does not match gateway/security chain. | Verify the body contains no protected properties and match the environment's status contract. |
| CI logs leak secrets | Test prints full response or request headers. | Filter output, use dummy fixtures, and mask credentials. |
| API test passes but client binds wrong value | Local property source or type mismatch overrides it. | Add a Config Client integration test. |

## 18. Config Server API Testing Checklist

- [ ] Fixture contains deterministic data with no production secrets.
- [ ] Repository/branch/tag is pinned with an expected commit SHA.
- [ ] Tests call the expected application, profile, and label.
- [ ] Response metadata `name`, `profiles`, `label`, and `version` are verified.
- [ ] `propertySources` includes the expected shared and specific sources.
- [ ] Effective values are evaluated by precedence order, not just presence.
- [ ] Content-Type and body format are verified.
- [ ] Different profiles, labels, and applications are tested.
- [ ] Missing config, invalid YAML, and Git backend failures are tested per contract.
- [ ] Authentication, authorization, and TLS are tested if protection is enabled in the environment.
- [ ] Responses/logs do not expose tokens or secrets.
- [ ] Separate client integration tests exist for binding and property source precedence.
- [ ] Smoke tests run after configuration promotion.

## 19. Hands-On Exercise

### Step 1: Create the Fixture Repository

Create a test repository with `application.yml`, `application-qa.yml`, `catalog-service.yml`, and `catalog-service-qa.yml` following the lesson example. Commit and create the immutable tag `config-fixture-2026-11`.

**Expected outcome:** record the commit SHA and the four expected values.

### Step 2: Call the Environment Endpoint

Call `GET /catalog-service/qa/config-fixture-2026-11` using curl. Inspect metadata and property sources.

**Expected outcome:** confirm the server is reading the right application/profile/label/revision.

### Step 3: Verify Precedence

Change `catalog.max-page-size` individually in the shared file, application file, and profile file. Call the API after each test commit and inspect the first source containing the key.

**Expected outcome:** demonstrate that application/profile files override shared files according to the active rules.

### Step 4: Write a JUnit/REST Assured Test

Create a test that calls the endpoint and asserts metadata, revision, and effective values using the helper. Run the test in CI with `CONFIG_SERVER_URL` and `EXPECTED_CONFIG_SHA`.

**Expected outcome:** the test fails when profile, label, revision, or effective value is wrong.

### Step 5: Test Negative and Security Cases

Query a non-existent application, invalid label, under-privileged token, and an HTTPS endpoint with an invalid certificate in a lab environment.

**Expected outcome:** responses match the contract without leaking protected properties or secrets.

### Step 6: Create a Client Integration Test

Start a test Config Client with application name `catalog-service`, profile `qa`, and the fixture label. Inspect `CatalogProperties` after binding.

**Expected outcome:** distinguish between a correct API response and the client actually using the right values.

## 20. Self-Check

1. Why is HTTP 200 not enough to conclude Config Server returned the right configuration?
2. What parameters does the Environment API endpoint accept?
3. Why should tests use an immutable label and expected commit SHA?
4. How does `propertySources` help verify precedence order?
5. Why does checking that a value appears in a source not prove it is the effective value?
6. How does a Config Server API test differ from a Config Client integration test?
7. What metadata fields in the response should be verified?
8. How do you test multiple profiles and labels?
9. Why should you assert Content-Type before parsing the body?
10. What negative tests should exist for application/profile/label and the Git backend?
11. How do you test authorization without putting production secrets into fixtures?
12. Why should CI avoid saving full Config Server responses as public artifacts?
13. When do client binding and refresh need to be tested separately?

Upon completing this hands-on exercise, learners can create deterministic configuration fixtures, test the Config Server API across application/profile/label, verify revisions and property precedence, and distinguish server API errors from binding or refresh issues in Config Client.

## References

- [Spring Cloud Config – Serving Configuration](https://docs.spring.io/spring-cloud-config/reference/server/serving-configuration.html): Environment endpoint, application/profile/label, and response formats.
- [Spring Cloud Config – Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html): property sources, repository backends, and Environment construction.
- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): branches, tags, commit labels, and Git repository behavior.
- [REST Assured – Usage](https://github.com/rest-assured/rest-assured/wiki/Usage): HTTP requests, response extraction, and JSON assertions.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): organizing tests and assertions.
