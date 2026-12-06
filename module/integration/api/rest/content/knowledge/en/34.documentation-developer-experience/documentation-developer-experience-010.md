# Keeping Documentation, Examples, and Implementation Aligned via CI

In the **INTEGRATION_API_REST** module, a REST API is easy to integrate only when its documentation accurately describes what the server actually accepts and returns. URIs, HTTP methods, status codes, data schemas, pagination, caching, idempotency, authentication, and error handling are all part of the **API contract**. If the documentation states that `GET /v1/books/42` returns `200` with a `title` property while the application returns `200` with `name`, clients break even though the server compiles and deploys cleanly.

This lesson shows how to turn API documentation, request/response examples, and implementation behavior into **artifacts that can be automatically verified in Continuous Integration (CI)**. The focus is on establishing an authoritative source of truth, designing verification layers capable of catching drift, handling breaking compatibility changes, and bringing verified documentation into the same Java/Spring software release pipeline.

## 1. Objectives and Success Criteria

After this lesson, you can:

1. Distinguish drift among **specification (contract)**, **examples**, **rendered documentation**, and **live runtime behavior**.
2. Structure a repository so OpenAPI and examples have clear ownership without maintaining multiple manual copies.
3. Write tests that load examples directly from OpenAPI to verify actual Spring application responses.
4. Design a CI pipeline checking OpenAPI syntax, endpoint behavior, built documentation, and compatibility before permitting merges.
5. Investigate CI failures, determine whether to fix the contract, code, or example, and avoid weakening test assertions merely to make the pipeline green.

**Definition of done:** for every published API behavior, CI must produce matching evidence that (a) the contract is valid, (b) examples are structurally and semantically valid, (c) the implementation satisfies committed cases, and (d) the published documentation site builds from the exact tested contract revision.

## 2. Why Can Drift Happen Even When Unit Tests Pass?

A unit test verifies only what the test author encoded. If both a controller and its unit test rename `title` to `name` while OpenAPI and client docs still publish `title`, tests pass while live integrations break.

| Drift type | Symptom | CI gate that should catch it |
| --- | --- | --- |
| **Endpoint** | OpenAPI lists `GET /v1/books/{bookId}` while server changed to `GET /v1/items/{id}` | Request/response tests driven by OpenAPI; detects missing routes |
| **Schema / serialization** | Docs require numeric `id`; server returns string or omits `title` | JSON Schema / OpenAPI response validator and data tests |
| **Status / media type** | Docs state `404 application/problem+json`; server returns `200` or HTML | Assertions on status code, `Content-Type`, and error structure |
| **Stale examples** | Guide examples use a removed property | Load examples from the same authoritative source; check against schema and app response |
| **Operational rules** | Docs promise `Idempotency-Key` prevents duplicates; code does not enforce it | Replay and concurrency behavior tests, not just schema checks |
| **Release version** | Docs site shows the new version while production still runs the old one | Stamp version/revision across docs, OpenAPI, and app in releases |

There are three distinct verification layers:

- **Static checks:** valid spec syntax, naming rules, declared statuses, schemas, and security definitions.
- **Dynamic contract checks:** live requests hit the application and real responses are compared against OpenAPI, covering both success and error cases.
- **Semantic checks:** examples and business rules hold—for example, cursor pagination does not duplicate records, `ETag` works properly with `304`, and retrying the same idempotency key does not create two orders. OpenAPI alone cannot prove all of these rules.

## 3. Establishing the Authoritative Source of Truth

Two common strategies exist:

| Strategy | Authoritative source | How drift is prevented |
| --- | --- | --- |
| **Contract-first** | OpenAPI file reviewed in Git | Generate docs from OpenAPI; validate every implementation response against the spec; optionally generate interfaces/SDKs |
| **Code-first** | Annotations/controllers or metadata in code | Generate OpenAPI during build; diff against published baseline and prior snapshots; validate examples and docs against generated output |

Pick **one** strategy as the primary path. Throughout this lesson we use **contract-first**: `api/openapi.yaml` is the reviewed contract, sample responses live inside OpenAPI itself, the documentation site builds from OpenAPI, and tests read those sample responses to verify the Spring controller. Never copy and independently edit the same JSON response in four separate places.

Reference layout:

```text
project/
├── api/
│   └── openapi.yaml                 # Reviewed contract
├── src/
│   ├── main/java/.../BookController.java
│   └── test/java/.../BookContractTest.java
├── docs/
│   └── integration-guide.md         # Explains flows; links to API reference
├── package.json                      # Lint and doc-build scripts
├── package-lock.json                 # Locks Node tool versions
├── pom.xml                           # Java tests and pinned dependencies
├── mvnw
└── .github/workflows/api-ci.yml
```

For long-form explanations or manually authored business workflows, reference tested OpenAPI paths/snippets; if embedding HTTP examples directly in Markdown is unavoidable, use tooling to extract and validate them in CI. Generated docs cut down synchronization work, yet never replace prose explaining semantics.

## 4. Designing an Evidence-Based Pipeline

```mermaid
flowchart TD
    A[Pull request: code + OpenAPI + docs] --> B[Lint and parse OpenAPI]
    B --> C[Validate schemas and examples]
    C --> D[Build, unit tests, contract tests]
    D --> E[Check compatibility against released version]
    E --> F[Build docs from the same OpenAPI]
    F --> G[Check links, publish versioned artifact]
    G --> H[Review and merge]
    H --> I[Deploy app + matching docs artifact]
    I --> J[Post-deployment smoke tests]
```

Every gate needs clear inputs, reproducible execution, and actionable failure signals:

| Gate | Inputs | When does it fail? |
| --- | --- | --- |
| 1. Lint/parse | `api/openapi.yaml` | Invalid YAML, unresolved `$ref`, missing descriptions/statuses per project rules |
| 2. Example/schema | `example` and `schema` in OpenAPI | Example misses required fields, wrong type, violates enum or format |
| 3. Runtime contract | Application server started in tests, OpenAPI | Path, method, status, headers, content type, or body mismatch |
| 4. Semantic tests | Published business rules | Non-idempotent retries, pagination drops records, stale caches, missing scope checks |
| 5. Compatibility diff | Currently published OpenAPI vs. candidate | Breaking change under compatibility policy lacking version/migration plan |
| 6. Docs build | The exact tested OpenAPI and guide pages | Site fails to build, broken references, missing files |
| 7. Post-deploy | Staging/production deployment and release metadata | Live instance unhealthy or running a version differing from published docs/contract |

**Ordering is deliberate:** fast, cheap static checks run first; integration tests run later. Merges must be blocked if any required gate fails. When deploying across multiple environments, compare against **the contract currently serving clients**, not just the latest commit on the default branch.

## 5. Running Example: OpenAPI Contract

Suppose a library service exposes `GET /v1/books/{bookId}`. Books have `id` and `title`; missing books return `404` formatted as Problem Details (RFC 9457).

Place this illustrative content at `api/openapi.yaml` in the practice project:

```yaml
openapi: 3.0.3
info:
  title: Library API
  version: 1.0.0
servers:
  - url: http://localhost:8080
paths:
  /v1/books/{bookId}:
    get:
      operationId: getBook
      summary: Get book information
      parameters:
        - name: bookId
          in: path
          required: true
          description: Book identifier
          schema:
            type: integer
            format: int64
      responses:
        '200':
          description: Book found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Book'
              example:
                id: 42
                title: REST in Practice
        '404':
          description: Book not found
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
              example:
                type: about:blank
                title: Book not found
                status: 404
                detail: Book not found 999
components:
  schemas:
    Book:
      type: object
      additionalProperties: false
      required: [id, title]
      properties:
        id:
          type: integer
          format: int64
        title:
          type: string
    Problem:
      type: object
      required: [type, title, status, detail]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
```

Notable points:

- `operationId` provides a stable name for client generation; renaming it can break SDKs even when the HTTP path stays unchanged.
- `required` and `additionalProperties: false` help catch responses missing fields or leaking uncontracted attributes. If clients must tolerate newly added fields, define your schema evolution policy before tightening this constraint.
- Response examples sit right alongside the corresponding `schema` and `response`. CI must verify examples **conform to schemas**, because OpenAPI allows invalid examples inside valid YAML.
- `404` uses `application/problem+json`. You cannot swap it for `200` containing `{"error":"not found"}` and claim compatibility.

In real systems, also accurately declare `401`, `403`, `400`, `429`, and headers like `Retry-After`, `ETag`, or `Cache-Control` when endpoints support them. Never invent fake statuses merely to satisfy a checklist; document behaviors that are designed and tested.

## 6. Spring Implementation and Example Verification

The illustrative controller below uses Spring Framework 6 / Spring Boot 3 and Java 17 or newer:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/books")
class BookController {
    @GetMapping("/{bookId}")
    ResponseEntity<?> getBook(@PathVariable long bookId) {
        if (bookId == 42L) {
            return ResponseEntity.ok(
                new BookDto(42L, "REST in Practice")
            );
        }

        ProblemDetail error = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND, "Book not found " + bookId
        );
        error.setTitle("Book not found");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(error);
    }

    record BookDto(long id, String title) {}
}
```

This snippet uses hardcoded fixture data for deterministic output; when backed by a database, tests should seed fixtures rather than relying on row order or shared environment state. If the API applies validation to `bookId` or returns `400` when a non-numeric string is passed, add that response to both the endpoint contract and tests.

**Key idea:** never hardcode the expected string `{"id":42,"title":"REST in Practice"}` a second time inside the test. Read the `example` directly from the reviewed OpenAPI spec and assert against the application's live response.

Example using JUnit 5, Spring MockMvc, Jackson, and `io.swagger.parser.v3:swagger-parser` (pin dependency versions in `pom.xml`):

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.parser.OpenAPIV3Parser;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BookContractTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    private Object documentedExample(String code, String mediaType) {
        OpenAPI api = new OpenAPIV3Parser().read("api/openapi.yaml");
        assertNotNull(api, "Failed to read api/openapi.yaml");

        Object example = api.getPaths()
            .get("/v1/books/{bookId}").getGet()
            .getResponses().get(code)
            .getContent().get(mediaType).getExample();
        assertNotNull(example, "Missing example for HTTP " + code);
        return example;
    }

    @Test
    void successMatchesPublishedExample() throws Exception {
        String expected = mapper.writeValueAsString(
            documentedExample("200", "application/json")
        );

        mvc.perform(get("/v1/books/{bookId}", 42))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(content().json(expected, true));
    }

    @Test
    void notFoundMatchesPublishedExample() throws Exception {
        String expected = mapper.writeValueAsString(
            documentedExample("404", "application/problem+json")
        );

        mvc.perform(get("/v1/books/{bookId}", 999))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
            ))
            .andExpect(content().json(expected, false));
    }
}
```

In the `200` test, *strict* JSON matching enforces the exact expected shape, catching accidental field renames or extra properties. In `404`, *lenient* matching tolerates an `instance` property if the framework appends one, while still checking all example fields. For per-request dynamic values (timestamps, trace IDs, URLs), assert **formats and invariants** rather than hardcoding random values.

This test demonstrates **example-to-behavior synchronization on two specific cases**; it does not yet prove every response obeys the OpenAPI schema. In a real project, add OpenAPI request/response validation (e.g., an OpenAPI validator integrated with MockMvc/RestAssured or contract tests against a running service), exercising success cases, validation errors, authorization errors, null/optional fields, and boundary values. Validators must inspect paths, queries, bodies, statuses, media types, and headers—checking JSON bodies alone is insufficient.

To verify examples independently of controllers, add a test/CI script iterating over every `MediaType.example` or `MediaType.examples[*].value` in OpenAPI and validating it against its schema (including `$ref`, `required`, `enum`, and constraints). A parser opening YAML only confirms **structural validity**, not that every example satisfies its schema.

## 7. Turning Checks into CI Gates

A straightforward setup uses Redocly CLI for linting and doc builds, and Maven for Java tests. Install Redocly CLI as a *dev dependency* with an exact version and commit `package-lock.json` so `npm ci` reproduces that exact version. Declare scripts in `package.json`:

```json
{
  "private": true,
  "scripts": {
    "api:lint": "redocly lint api/openapi.yaml",
    "docs:build": "redocly build-docs api/openapi.yaml -o build/docs/api.html"
  }
}
```

Simultaneously, `pom.xml` needs Spring Boot test dependencies, the OpenAPI parser library used above, and configuration so `mvn verify` runs the contract tests. If tests are named `*IT` and run via Maven Failsafe, bind the plugin to `integration-test` and `verify`; if named `*Test` as in the example, Surefire runs them normally. Pin plugin versions compatible with your project's BOM.

Reference workflow at `.github/workflows/api-ci.yml`:

```yaml
name: REST API contract and docs

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: npm

      - name: Install locked documentation tools
        run: npm ci

      - name: Lint OpenAPI
        run: npm run api:lint

      - name: Build and run unit/contract tests
        run: ./mvnw -B -ntp verify

      - name: Build API reference from verified OpenAPI
        run: |
          mkdir -p build/docs
          npm run docs:build

      - name: Upload verified documentation
        uses: actions/upload-artifact@v4
        with:
          name: api-reference
          path: build/docs/api.html
          if-no-files-found: error
```

This is an **illustrative CI skeleton** that must be paired with the real Spring app, `pom.xml`, and `package-lock.json`. Purpose of each step:

1. `npm ci` honors the lockfile and fails if `package.json`/lockfile diverge, preventing future runs from silently pulling a different validator version.
2. `api:lint` detects OpenAPI issues against a ruleset. Add custom rules requiring `operationId`, security schemes, error descriptions, and naming conventions.
3. `mvn verify` runs tests comparing live responses directly against examples in the same `api/openapi.yaml`. Add schema and semantic tests to cover the rest of the contract.
4. `docs:build` generates documentation from the **exact OpenAPI file** linted and tested; never maintain a separate Swagger/OpenAPI copy for the website.
5. Artifacts built in CI become promotable release objects. When publishing, attach git SHA, service version, and OpenAPI version so readers know which release the docs describe.

In multi-module Maven repositories or separate frontend setups, set `working-directory` or `-f` paths accordingly. For authenticated APIs, create least-privileged test identities in the test environment; never put real tokens into OpenAPI examples, Markdown, logs, or artifacts.

**Two critical gates to add for production pipelines:** (a) a step iterating/validating **all** examples against schemas; (b) a **compatibility diff** step comparing the changed OpenAPI against the latest published version. These two gates are not enforced by the minimal workflow above alone; integrate dedicated tools or tests and mark them as required checks.

## 8. Checking Compatibility When Contracts Change

Suppose `GET /v1/books/{bookId}` returns:

```json
{"id":42,"title":"REST in Practice"}
```

A PR renames `title` to `name`. Updating both the controller and unit test keeps tests green, yet existing clients reading `title` break. Diff the PR's OpenAPI spec against the **published baseline** to catch breaking changes.

| Change | Initial assessment | Handling |
| --- | --- | --- |
| Remove path, method, response code, or required response property | Usually breaks clients | Requires a new version or deprecation/migration period |
| Turn optional response property into required | Check client deserialization tolerance | Run client tests and consult compatibility policy |
| Add response property | Usually compatible with clients ignoring unknown fields, with exceptions | Check client SDK/JSON parser behavior; test key consumers |
| Change data type, media type, auth mechanism, or error code semantics | Potentially breaking | Run contract diff and migration review |
| Add required request parameter | Breaks old requests | Provide a default, transition period, or new endpoint version |
| Add `429` response for new rate limit | May alter client behavior | Document `Retry-After`, test retry/backoff, and announce rollout |

An OpenAPI diff tool classifies changes, yet classification **does not replace team judgment**: editing a description is technically non-breaking, whereas altering a field's meaning breaks clients even when schemas stay identical. Combine diffs, consumer/Pact tests where appropriate, versioning rules, and owned reviews.

When accepting an intentional breaking change, record the rationale, target version, migration plan, retirement date for the old version, and migration guide link. Never disable checks globally or blindly overwrite snapshots just to merge a PR.

## 9. REST Behaviors to Test Beyond Schemas

Schemas describe only data shape. For REST APIs, trustworthy documentation must also be verified against these behaviors:

| Topic | Example promise in docs | CI checks to implement |
| --- | --- | --- |
| Pagination | `limit`, `cursor`, sort order, and `nextCursor` | Fetch multiple pages, zero dropped/duplicated records, handle expired cursors and size bounds |
| Caching | `ETag` and `If-None-Match` | Same version returns bodyless `304` when precondition holds; data mutations change ETag |
| Idempotency | Retry `POST` with same `Idempotency-Key` | Two requests with same key + payload create only one resource; reused key with different payload follows contract |
| Authentication | Missing token returns `401`, missing permission returns `403` | Test every scope/role, `WWW-Authenticate` header when applicable, zero data leaks |
| Standardized errors | `application/problem+json` | Assert HTTP status matches body `status`, stable error codes, zero leaked stack traces |
| Rate limits/retries | `429` with `Retry-After` | Assert header, backoff retries, and bounded max attempts |
| Versioning/deprecation | Announced sunset or deprecation | Verify old version keeps working during transition and docs match versions |

Use deterministic test data, controllable clocks, and isolated environments. To catch idempotency race conditions, write concurrent-request tests, since sequential tests miss concurrency bugs.

## 10. From PR to Production: Keeping Versions Synchronized

Green CI on commit A does not automatically ensure the docs shown to users match the binary running in production from commit B. Maintain a **release provenance trail**:

- Build the application and API reference from the same git SHA or unified build pipeline.
- Record `serviceVersion`, `openapiVersion`, and `gitSha` in internal release/artifact metadata. Do not rely solely on `info.version` if multiple builds occur across patch changes.
- Publish versioned docs, e.g., `/docs/api/v1/`, and retain pages for every server version still in service; avoid updating "latest" docs ahead of the matching rollout.
- On staging deployments, run smoke tests against the real staging URL: health/readiness, 200/404 requests, content types, auth, and key endpoints. Run an API tester/validator verifying live responses against the contract of **that same release**.
- During canary/rolling deployments, expect multiple server versions concurrently. Shared contracts must remain compatible during transition; never advertise new features to all clients until every instance supports them.
- Post-release, monitor abnormal `4xx/5xx` spikes, schema drift (if using runtime validators), and consumer feedback. CI never replaces production observability.

The relationship can be captured as:

```text
commit SHA
   ├── app artifact / image digest
   ├── api/openapi.yaml (contract)
   ├── built API reference
   └── contract + semantic + compatibility test results
```

If docs and the application deploy independently, the docs publishing step should read metadata from **the currently running application version** and select the matching artifact. Never infer from "current main branch" that production has finished updating.

## 11. Investigating a Red Pipeline: Fix the True Source

A common scenario:

1. A developer renames `title` to `name` in a DTO; the Java build compiles cleanly.
2. `successMatchesPublishedExample` fails because OpenAPI still expects `title`. This is a positive signal: CI caught a client-visible change.
3. The team checks intent. If unintentional, restore `title` in the response. If intentional, evaluate breaking compatibility, decide versioning/migration, and update the contract, client tests, and documentation together.
4. Re-run linting, example/schema tests, runtime contract tests, compatibility diff, and docs build. Inspect output diffs to ensure the root cause is fixed at the source.
5. Merge only once required checks pass or a scoped, time-bound exception is reviewed.

Diagnostic guidelines:

| Symptom | Possible cause | Next check |
| --- | --- | --- |
| Lint fails on `$ref` | Renamed schema or wrong path | Inspect reference path and target location in OpenAPI |
| Example/schema fails | Example missing field or wrong type | Compare against `required`, enum, and numeric/string formats |
| Runtime returns `404` instead of `200` | Route mismatch, missing fixture, auth blocking request | Inspect method/path, test seed data, and middleware |
| Contract fails on headers | Content negotiation, caching, CORS, or error handler changed | Compare request `Accept` and response headers |
| Docs build passes yet links break | Hand-written relative links unchecked | Add a link checker or site route test |
| Diff flags breaking change | Schema, status, auth, or endpoint altered | Compare against published baseline; never ignore automatically |

Never "fix" tests by replacing expected JSON with the current broken response before confirming that response is contractually right. Never delete examples or loosen schemas unconditionally; they are public commitments to clients.

## 12. Implementation Checklist for a Real API

Before considering a pipeline protective of documentation and behavior, verify:

- [ ] A single reviewed authoritative source exists for paths, methods, requests, responses, statuses, auth, headers, and versions.
- [ ] All `$ref`s resolve; OpenAPI linting and mandatory rulesets run on PRs.
- [ ] Request/response examples are validated against schemas and backed by matching executable tests.
- [ ] Contract tests send real requests through the HTTP/MVC layer, verifying statuses, media types, bodies, and headers across success, error, and boundary cases.
- [ ] Promises beyond schemas—pagination, caching, idempotency, authorization—have dedicated semantic tests.
- [ ] Compatibility diff compares against the live client-facing contract under an explicit breaking-change policy.
- [ ] Docs build from the exact tested contract, including link/snippet checks for any manual prose.
- [ ] Toolchains and test data are reproducible without production secrets.
- [ ] Build artifacts, documentation, and OpenAPI share a release identifier; post-deploy smoke tests confirm matching versions.
- [ ] Branch protection blocks merging unless required checks pass.

**Suggested hands-on lab:** create `GET /v1/books/{bookId}` and the sample pipeline. Intentionally rename `title` to `name` in the controller while keeping the old OpenAPI spec; verify the contract test turns red. Change `200` to `204` and observe which gate catches it. Finally, update both OpenAPI and the controller, run a compatibility diff against the prior release, and explain why all-green unit tests alone are never sufficient to ship.

## 13. Review Questions

1. Why does "OpenAPI lint passed" fail to prove the server honors the contract?
2. When OpenAPI, examples, and the controller disagree, what determines which change is authoritative?
3. Why assert `Content-Type` and HTTP status codes alongside JSON bodies?
4. Does comparing a response against an `example` validate the entire schema? What else must be added?
5. Why should compatibility diffs compare against the published contract rather than only the immediately preceding commit?
6. How do you ensure the "latest" documentation website never advertises features production does not yet support?
7. Give an example of idempotency or caching behavior that can be broken even when every response passes schema validation.

**Key takeaway:** Reliable documentation must become an integral part of building and releasing software. Linting protects the specification, schema/example tests protect samples, contract and semantic tests protect runtime behavior, and versioning with smoke tests preserves alignment post-release. Only when all of this evidence links to one specific release version can clients depend on your documentation for stable integrations.
