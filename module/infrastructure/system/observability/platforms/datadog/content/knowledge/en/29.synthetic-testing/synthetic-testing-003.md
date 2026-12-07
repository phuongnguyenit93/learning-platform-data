# Multistep API tests and authenticated transaction chains

An API returning 200 does not prove a caller can complete a workflow. Real journeys often require obtaining a token, sending an authorized request, receiving a resource identifier, and then using that exact identifier to read back the result. Checking each URL independently with static data can miss failures at the handoffs between steps.

This lesson belongs to the **Synthetic Testing** chapter and guides you through designing a Datadog Synthetic Multistep API test for an authenticated chain with linked data. The primary example uses a lab environment: obtaining an access token, creating a synthetic draft, reading back that exact draft, and deleting it. Domains, endpoints, permissions, payloads, and thresholds are fabricated for explanation; replace them with lab contracts you are authorized to use. No live tests, real transactions, notifications, or external changes are executed in this article.

## 1. When a multistep test is needed

A Multistep API test lets you chain requests and use data from an earlier step's response in subsequent steps. Datadog supports authenticated API journeys running from managed or private locations. See [Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/).

Choose multistep when your questions have dependencies:

```text
Obtain a valid token
  -> can that token call the draft creation API?
  -> can the returned ID read back the exact data just written?
  -> is the test resource cleaned up?
```

A set of single API tests remains useful for measuring individual endpoint health. However, four independent checks using manually entered tokens and IDs do not prove data flow and permissions between them.

An API chain also does not replace a Browser test. Using a machine identity to obtain a token does not test the login screen, MFA, browser cookies, or UI interactions. It protects a defined API contract from the chosen execution location.

## 2. Map states and dependencies before creating steps

```mermaid
flowchart LR
    A[Obtain token for lab identity] --> B[Create synthetic draft]
    B -->|DRAFT_ID and RUN_KEY| C[Read and verify draft]
    C --> D[Delete exact test draft]
    B -.-> E[Fallback cleanup via lab TTL]
    C -.-> E
```

Solid arrows represent the desired flow when all steps execute. Dotted lines remind you that a test can be interrupted before cleanup; fallback cleanup is a capability of the lab environment, not something automatically created by adding a DELETE step.

For each step, write down three things: what data it needs, what it proves, and what state it leaves behind. For example, the create step needs a token, returns an ID, and can leave a draft behind even if the response is lost in transit.

A multistep test is a sequence of separate calls. It does not wrap the entire journey in a database transaction and does not automatically roll back side effects when a later step fails.

## 3. Lab contract used throughout this lesson

| Step | Example request | Key conditions | Data passed forward |
| --- | --- | --- | --- |
| 1. Get token | `POST TOKEN_URL` | Token response matches contract | `LAB_ACCESS_TOKEN` |
| 2. Create draft | `POST BASE_URL/synthetic/drafts` | 201 and draft belongs to current run | `DRAFT_ID` |
| 3. Read draft | `GET BASE_URL/synthetic/drafts/DRAFT_ID` | 200, ID/runKey/state match | Business evidence |
| 4. Clean up | `DELETE BASE_URL/synthetic/drafts/DRAFT_ID` | 204 per lab contract | Cleanup result |

`BASE_URL` is a lab API with a namespace reserved solely for synthetic data. `TOKEN_URL` is a trusted lab authentication endpoint. Both must be HTTPS and confirmed by the lab owner; do not take an arbitrary next-call host from a response and send credentials to it.

Drafts do not send emails, place orders, charge money, or hold customer resources. If the lab lacks a similar contract, start with a read-only chain or prepare suitable fixtures before practicing write operations.

The token needs permissions scoped for the chain, such as hypothetical scopes `drafts:read`, `drafts:write`, `drafts:delete`. These are example application permission names, not Datadog permissions or API keys.

## 4. Choose authentication based on observation goals

Datadog offers authentication options for API/multistep tests such as Basic, Digest, OAuth 2.0, NTLM, AWS Sigv4, and client certificates depending on request type support. OAuth Client Credentials can configure a token URL and client info. See [Use Authentication in API and Multistep API Tests](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

There are two distinct designs:

- **Pre-configured auth on the request:** suitable when you want to measure an authorized API and let the built-in mechanism handle authentication.
- **Explicit token acquisition step:** suitable when the token issuance process itself is part of the journey you want to observe, with its own assertions and failures.

This lesson uses the second design to make the data flow visible. Do not also enable an automatic auth mechanism that might overwrite `Authorization` on the same request without understanding the order of precedence.

Client Credentials represents a confidential client in the OAuth model, not an end user completing an interactive login. See [RFC 6749, Client Credentials section](https://www.rfc-editor.org/rfc/rfc6749#section-4.4). Only use it when the API and authorization server explicitly permit a machine identity to perform the lab operations.

If the goal is user-specific permissions, an SSO session, or login UI, design a measurement matching that flow. Do not substitute a high-privilege token and claim you have tested the entire user login journey.

## 5. Partition variables by data lifecycle

| Example variable | Source | Design lifecycle | Notes |
| --- | --- | --- | --- |
| `BASE_URL` | Lab config | Test configuration | Confirmed origin |
| `TOKEN_URL` | Lab config | Test configuration | Do not change from untrusted data |
| `LAB_CLIENT_ID` | Auth config | Per lab credential | Do not confuse with RUM application ID |
| `LAB_CLIENT_SECRET` | Protected secret/variable | Per credential rotation | Mask value and restrict access |
| `RUN_KEY` | Unique value per test run | Per defined test attempt | For correlation and collision prevention |
| `LAB_ACCESS_TOKEN` | Step 1 response | Used within current chain | Mask value; do not share token across runs |
| `DRAFT_ID` | Step 2 response | Current chain resource | No fallback value from an old run |

Global variables can be reused across test suites; local variables serve test scope. Both have value-obfuscation options as supported. See [Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/) and [authentication guide](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

Do not declare the same name `LAB_ACCESS_TOKEN` as both a global variable holding a manually entered token and the expected output of the token step. Duplicate names and fallback values can cause the test to run with stale credentials when extraction does not occur as expected.

`RUN_KEY` should be unique across operations you want to keep separate, yet stable across retries considered part of the same operation. Verify the actual value across attempts in the lab rather than guessing that a generator always yields the lifecycle you want.

## 6. Step 1: obtain and verify the access token

In this example, the lab server supports OAuth Client Credentials with Basic Auth client authentication. In the token request's auth settings, use `LAB_CLIENT_ID` and the protected secret; do not paste a Base64 header containing secrets into docs or alerts.

Illustrative request body for this contract:

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=drafts%3Aread%20drafts%3Awrite%20drafts%3Adelete
```

Client authentication method, scopes, and fields like audience/resource must follow the lab authorization server, not be inferred from variable names.

Synthetic response for illustration:

```json
{
  "access_token": "FAKE_NONFUNCTIONAL_LAB_TOKEN",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "drafts:read drafts:write drafts:delete"
}
```

Example assertions include success status per contract, JSON body, non-empty string `access_token`, and `token_type` as Bearer. Check that TTL covers the expected chain duration if the contract provides `expires_in`; do not accept a nearly expired token and pass it into a long journey.

Do not require every provider to return this exact body. Access tokens can be opaque; do not assume they are JWTs. Reading a JWT payload also does not equate to verifying its signature or validity; usage permissions still must be checked by the protected API.

## 7. Extract the token for subsequent steps

In the token step, extract `$.access_token` from the response body via JSONPath into `LAB_ACCESS_TOKEN`. Datadog lets you extract response data and inject it into later steps; see [Extract variables in Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/#extract-variables-from-the-response).

Configure obfuscation for the extracted token value as supported. The API model includes a `secure` field for extracted values; refer to [Create an API test](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/). Do not print the token in assertion messages, step names, or custom error messages just to check extraction.

In the next API request, reference the variable in the header field using Datadog syntax:

```http
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
Accept: application/json
```

Carrying a Bearer token in the `Authorization` header is described in [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750#section-2.1). Protect the token in transit and do not place it in query strings.

Assertions verifying the response and extraction are two separate tasks. If the auth step fails, stop business requests that depend on the token. Do not let a failed extraction result in sending an empty string, `undefined`, or a default token from a previous run.

When previewing a later step in isolation, remember it may need data from earlier steps. Evaluate the chain's success with a full run using data generated during that run, not solely via a manual test filled with a pre-supplied valid token.

## 8. Step 2: create a draft in the test namespace

The fabricated request below applies only when the lab implements the corresponding contract. `RUN_KEY` is the attempt variable, configured and lifecycle-verified before running.

```http
POST /synthetic/drafts HTTP/1.1
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
Content-Type: application/json
Accept: application/json
Idempotency-Key: {{ RUN_KEY }}

{
  "name": "synthetic-draft",
  "runKey": "{{ RUN_KEY }}",
  "synthetic": true
}
```

`Idempotency-Key` here is a hypothetical lab API contract, not an automatic feature Datadog adds to every POST. Only use it when the backend actually enforces deduplication by key, payload, and defined identity scope.

Suppose the lab response is:

```json
{
  "id": "draft_demo_a1",
  "runKey": "run_demo_b2",
  "state": "draft",
  "synthetic": true
}
```

The strings `draft_demo_a1` and `run_demo_b2` are illustrative only. In a real run, verify `runKey` equals the sent `RUN_KEY` value, not this example string. Expect 201, a non-empty ID matching lab format, `state` as draft, and `synthetic` as true.

Extract `$.id` into `DRAFT_ID` for subsequent use. Do not grab the first element from a shared list of all runs' drafts, because another location or retry might create resources concurrently.

If the API lacks permission or capability to write isolated test data, change the journey to obtain a token and read an existing fixture. The learning goal is chaining data and proving a contract, not creating write side effects on an unprepared system.

## 9. Step 3: read back the exact resource just created

Configure the read step URL using the trusted base URL and the extracted ID:

```text
{{ BASE_URL }}/synthetic/drafts/{{ DRAFT_ID }}
```

The request uses GET with the current run's Bearer header. Example assertions:

| Condition | Why needed |
| --- | --- |
| Status code is 200 | Endpoint returns expected success status |
| `$.id` equals `DRAFT_ID` | Reading the exact object just created |
| `$.runKey` equals `RUN_KEY` | Data belongs to the current attempt |
| `$.state` equals `draft` | Business state meets contract |
| `$.synthetic` equals true | Maintains test data scope |
| Response time within lab budget | Detects latency on the read step |

HTTP assertions can check status, headers, body, and timing as supported. See [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/). The condition set above is a lab design, not a Datadog API configuration payload to copy verbatim.

A 200 response returning a different draft must be caught. This is where multistep adds value over checking if a URL exists: it proves the relationship between input data, creation output, and read output.

If the system has eventual consistency, define a valid wait window and bounded observation mechanism. Retrying the GET step may fit a defined lab model; do not increase waits indefinitely or accept any 404 to mask a read that never succeeds.

## 10. Dynamic variables must not become arbitrary endpoints

IDs in the lab are assumed to have a safe format for a path segment, such as letters, numbers, hyphens, and underscores. If real data contains special characters, apply appropriate encoding and inspect the rendered request URL. Encoding for URLs, forms, and JSON are different tasks.

For JSON bodies, placing a placeholder inside quotes does not guarantee every substituted value forms valid JSON. `RUN_KEY` should use a controlled format; if arbitrary values are used, choose proper serialization/escaping per supported configuration.

Do not turn a `Location` header or an unverified returned URL into a destination for sending the Bearer token. Keep origins within the trusted API set and verify redirects per contract. A test that both extracts values and sends credentials needs clear trust boundaries on every value.

Do not include quotation marks as part of the token value, do not prepend `Bearer` twice, and do not dump the entire JSON response into a header. Previews and assertions can check format without exposing secrets in notes.

## 11. Step 4: clean up the exact ID with proper permissions

The example cleanup request sends DELETE to the exact path containing `DRAFT_ID`, using the still-valid Bearer token. Expecting 204 is a fabricated contract; if the lab API defines a different status, use that exact definition and document it.

```http
DELETE /synthetic/drafts/{{ DRAFT_ID }} HTTP/1.1
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
```

Do not add JSON assertions to a 204 response that has no body. If you want to verify deletion completed, design an extra read or confirmation signal matching the lab's consistency model; do not assume every system deletes synchronously.

Cleanup may only delete the resource confirmed to belong to the test. Do not use a bulk delete endpoint to compensate for losing `DRAFT_ID`. When the ID is missing or fails format/scope checks, prefer halting dangerous actions and relying on the prepared fallback cleanup mechanism.

The fallback mechanism can be a TTL on synthetic drafts or a sweep job owned by the lab owner. It must be implemented by the lab system with clear labels and limits; adding a comment in the test does not create that mechanism.

If the token expires before the delete step, distinguish a cleanup permission failure from a business error on the read step. Plan adequate TTL or an independent narrow-scope cleanup mechanism instead of granting a token full permissions just to avoid cleanup errors.

## 12. Execution flow must preserve meaningful failures

Datadog provides options to continue after a step failure while still marking the test failed, or to ignore that failure's impact on the final result. Attributes such as `allowFailure`, `isCritical`, and `exitIfSucceed` are described in the [Synthetic test API model](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/). Use the UI and capabilities of the exact step type being configured.

A policy for the four lab steps:

| Step | When it fails | Design handling |
| --- | --- | --- |
| Get token | No usable token | Stop business flow and report failure |
| Create draft | No confirmed ID | Stop dependent steps; rely on fallback cleanup if server created it |
| Read/verify | Draft created but assertion fails | Can continue to cleanup, keep test status failed |
| Cleanup | Unable to remove resource | Keep failure and record owner to handle leftover |

The key distinction is between "allow execution to proceed" and "treat that step as irrelevant to success." If reading data fails and cleanup returns 204, the test must still show the read failure per the stated goal.

Avoid configuring exit-and-pass right after auth or draft creation in this flow. It could terminate before business verification and before cleanup. A passing first step does not replace completion criteria for the whole journey.

Runner-based cleanup remains best-effort along the execution flow, not a guarantee to run under all conditions: worker disconnection, test cancellation, or lost creation responses can leave state that requires separate handling.

## 13. Distinguish single-step retries from full-chain retries

Datadog offers step-level retries in multistep tests as supported, as well as test-level fast retries when evaluating results. See examples in [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/) and [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Retrying a read step usually just re-reads the same object. Retrying the entire chain can acquire a new token, call create again, then read and clean up in another iteration. The impact on the auth server, data, and backend load differs.

POST does not automatically gain idempotent semantics just by being inside a test. Per [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2), resending an operation requires understanding the semantics and repeatability of the method/contract.

Scenario to anticipate:

```text
Runner sends POST to create draft
Server saves the draft
Response is lost, runner sees timeout
Runner retries POST
```

If the backend lacks deduplication, two drafts may be created. If the first attempt's ID never reached the runner, a DELETE using the second attempt's ID will not remove the first resource.

With the lab's `Idempotency-Key` contract, verify the backend returns the same reasonable result when receiving the same key and payload again. Inspect the actual key across attempts; do not assume a random variable or run ID stays identical across every retry layer.

Without a safe repeatability mechanism, disable write retries or start with a read-only journey. Increasing retries to turn a monitor green can worsen data pollution and load without fixing the root cause.

## 14. Tokens, cookies, and interactive auth have different boundaries

The Bearer pattern does not assume a cookie jar across steps. For systems authenticating via session cookies, inspect which cookies must be passed, applicable domain/path, CSRF tokens, and server conditions per exact contract.

Do not copy a raw `Set-Cookie` line containing all attributes directly into a `Cookie` header. Also do not use an option that persists cookies across redirects as proof that the entire session state across all steps or browser behavior has been tested. The API model describes `persistCookies` for redirects; see [Synthetic API test request model](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

Interactive SSO or MFA may require a Browser test depending on organizational login policy. A machine token obtained via Client Credentials does not prove end users can complete those challenges.

401 and 403 responses must also be read per the system's contract. Distinguish missing/expired tokens, wrong audience, missing scopes, restricted accounts, and resource access rights. Do not solve every error by expanding scopes or switching to an admin account.

A multistep chain brings the auth server into Synthetic's dependency path. That is desirable if the goal is the entire journey, but must be documented so the API team is not blamed for failures at the token issuance step.

## 15. Time budget for a multi-component chain

Design request timeouts, per-step assertion thresholds, and overall journey completion targets separately. Fabricated example:

```text
Get token:          threshold 800 ms
Create draft:       threshold 1,000 ms
Read verification:  threshold 800 ms
Cleanup:            threshold 800 ms
```

These numbers are illustrative only. Actual total time can include retries, waits, and runner overhead beyond individual requests. Do not treat the sum of entered thresholds as an automatic end-to-end assertion created by Datadog.

A token valid long enough for the happy path can still expire if backoff and retries are added. When changing wait policies, review required TTL and the cleanup step. Do not demand multi-day token lifetimes just to avoid acquiring tokens cleanly per lifecycle.

If waiting for data synchronization is needed, use a bounded interval or retry count per contract. A fixed wait step slows the test even when data is already ready; conditional read retries can provide better evidence when that execution mechanism is supported and verified.

Distinguish slow requests from steps waiting due to worker scheduling or execution limits. Record the timeout type and available timings; missing results for a step do not always mean that step's endpoint was slow.

## 16. Locations must reach the entire chain

A multistep run needs network paths to both the token endpoint and the resource API. A private location may reach the internal API while egress to auth is blocked; a managed location may get a token but cannot reach a private backend. Choose based on the real path, not whichever single step is most convenient.

Private locations execute within the deployed network environment and report results to Datadog; see [Run Synthetic Tests from Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Create a table per location:

| Target | What to check |
| --- | --- |
| Token endpoint | DNS, HTTPS, trust, access rights from execution host |
| Draft API | Route, host, port, and API policies |
| Proxy/edge hops | Do they alter auth headers or redirects? |
| Telemetry path | Can the worker fetch configs and submit results? |

Do not use `localhost` on a learner's laptop and expect a worker elsewhere to see the same endpoint. Verify the network namespace, resolver, and CA trust of the actual execution environment.

If two locations share a rate-limited credential, they can affect each other. If every location writes to the same draft fixture, they can delete each other's resources. Isolate data per attempt and understand quotas on shared identities.

## 17. Read results by the first failure and leftover state

When a chain fails, locate the first step that failed to meet the contract, then check whether later steps ran, were skipped, or ran for cleanup. Do not blame every failure on the final red step.

| Symptom | Hypothesis to check | Appropriate evidence |
| --- | --- | --- |
| Token step errors | Credentials, token URL, scopes, or auth service | Redacted response and error type |
| Token extraction empty | Body/error differs from contract or parser wrong | Status, JSON shape, and extraction config |
| Create returns 401/403 | Unusable token or missing create permission | Token type/audience/scopes per system and auth logs |
| Create times out | Not created, created with lost response, or slow backend | Trace/request correlation and lab data by run key |
| Read returns different object | Wrong ID extracted or data mixed across runs | `DRAFT_ID`, `RUN_KEY`, and expected/actual |
| Read does not find resource | Slow consistency, wrong routing, or create failed | Attempt history and corresponding backend |
| Cleanup fails | Token, delete permission, ID, or backend | DELETE result and leftover data by test label |
| Test passes too early | Exit-on-success or failure marked non-critical | Execution settings and executed step list |

A request can fail before assertions due to DNS, TCP, TLS, or timeout. See [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/). Editing JSONPath will not help a request that never reached the server.

Record leftover resource state after a failure as well. "Test failed at create step" is insufficient to decide whether cleanup is needed: the backend may have received and executed the operation even though the runner missed the response.

Keep technical IDs and run keys within permitted investigation scope; do not copy access tokens, client secrets, or full auth responses into issues for colleagues to inspect.

## 18. One business chain can involve multiple traces

Datadog provides Synthetic–APM integration when HTTP endpoints are instrumented and accept distributed tracing; see [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

Each HTTP request in the chain can correspond to a separate backend processing trace. Do not require token fetch, create, read, and delete to share a single Trace ID. Business correlation across the chain is understood through the run, step, resource ID, and run key, while traces explain each linked request.

If the read step is slow, open the trace for the read step specifically, verify endpoint and timing, then inspect downstream spans. Next, compare logs in the available context and resource metrics over the same period.

If create times out after the server already wrote data, backend evidence can help determine whether the operation finished. Do not manually resend a write request just because no trace appears in the UI; missing links can also stem from instrumentation or ingestion/retention.

When auth fails in a component outside the team's APM scope, use the response and authorized evidence from the provider. Do not fabricate an auth service trace or treat an absent resource API trace as the primary cause.

Synthetic signals detect contract failures; APM, logs, and metrics provide explanatory mechanisms. A coinciding resource chart spike still requires evidence to tie it to the specific request and impact under investigation.

## 19. Alerts must clearly state which part of the journey is affected

Separate attempt results, test run results, and monitor state. Fast retries, location rules, and minimum duration jointly affect when a monitor changes state; see [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

The designed alert message should include minimal context:

```text
Lab journey: get token -> create -> read -> delete draft
Environment and related services:
First failing step and error type:
Locations in the time window:
Run ID or link to results per access permissions:
Whether test resources might remain behind:
Corresponding auth / API / cleanup owners:
First investigation check:
```

This is a handover message template, not a notification already sent. Do not include tokens or credentials in notification templates, even to explain an authentication failure.

If the goal is to detect a single-region outage, a rule requiring all locations to fail can hide localized impact. If a shared auth provider fails, multiple locations failing does not mean every resource API broke independently.

When gating CI/CD, clarify pipeline gate criteria and lab data. A single failure does not automatically grant permission to roll back or alter deployments; those actions require separately designed workflows and permissions.

## 20. Coverage and cost scale with actual requests executed

A four-step test running in two locations is not equivalent to a single API call. When all steps run with no retries:

```text
Baseline business and auth requests/day
  = scheduled runs × locations × requests in chain

Fabricated example:
  288 runs/day × 2 locations × 4 requests = 2,304 requests/day
```

This example assumes a 5-minute schedule all day. It is a traffic estimate against endpoints, not a Datadog billing formula. Early stops, retries, manual runs, pipelines, and hidden auth requests inside configuration mechanisms can make actuals differ.

Track token issuance volume, write operations, failed cleanups, and leftover resources separately. Adding locations or shortening intervals can turn auth quotas or lab write limits into bottlenecks caused by the tests themselves.

If extracting auth into a reusable component, keep inputs/outputs explicit and re-verify extraction and token lifecycles. Reusing configuration does not mean sharing a single mutable global token across concurrent runs.

Assign owners for credential rotation, test schemas, and data cleanup. A chain still calling an old endpoint with a nearly expired secret can generate operational noise while real user applications have already moved to a new flow.

## 21. Lab practice with one passing run and one controlled failure

The lab exercise is an instruction set for learners to carry out, not executed results. You need a lab endpoint with a clear contract, dedicated credentials, synthetic data, authorized locations, and verified cleanup capability.

1. **Draw the four-step diagram.** Define inputs, assertions, outputs, write side effects, and stop conditions for each step. If no test draft API exists yet, use a read-only fixture first.
2. **Create variable configurations.** Separate trusted URLs, secrets, token outputs, and ID outputs. Enable sensitive value masking, and do not use an existing token as a fallback.
3. **Configure the token step.** Use the auth method matching the lab server, verify the response, and extract the token. Confirm no real tokens appear in messages or step names.
4. **Configure create and read steps.** Pass data from the current run; assertions must verify both ID and run key. Only add `Idempotency-Key` when the backend implements that contract.
5. **Configure cleanup.** DELETE the exact created ID; allow continuing past verification failures where appropriate while keeping the test failed. Prepare fallback cleanup for interrupted runners.
6. **Run a few intentional executions.** Verify every step and linked data via a full run. Observe running two iterations or two locations if the lab allows, to catch fixture collisions.
7. **Induce a failure via expectations in an isolated lab test.** For example, intentionally set an expected state differing from the contract on the read step. Confirm that failure still marks the test failed even if cleanup passes; do not break the auth server to create a lesson.
8. **Conclude the experiment.** Pause configurations not kept, sweep leftover data, and handle credentials as agreed. Store evidence with sensitive data redacted.

If testing write retries, use simulation capabilities prepared by the lab and carefully observe the count of created resources. Do not induce timeouts or generate load against shared services to guess idempotency behavior.

Pass criteria include proving later requests use exact outputs from earlier requests, critical failures are not masked, and test data is managed even when the chain is interrupted. Do not mark unexecuted branches as "verified."

## 22. Handover template for an authenticated chain

```text
Scope:
  Test name, env, service, and owner:
  API-level business goal:
  Locations and paths to auth/API:

Authentication:
  Identity type and auth mechanism:
  Trusted URLs, scopes/audience per contract:
  Where secrets are managed, rotation, and required TTL:
  Masked token output and where it is used:

Inter-step data:
  RUN_KEY and lifecycle across retries:
  Extracted ID, parser, and related assertions:
  Create/read/cleanup rules for test resources:

Execution flow:
  Steps that stop on fail, steps that continue, and final state:
  Step retries, test retries, and write repeatability:
  Cleanup and fallback sweep:

Evidence:
  Run/location/time and first failing step:
  Redacted expected/actual values:
  Corresponding trace/logs/metrics if available:
  Executed branches and newly designed branches:

Operations:
  Time budget, schedule, and request scale:
  Alert rule, acting owner, and pause/teardown conditions:
```

Keeping inter-step relationships intact is the core of the test: tokens must belong to the current flow, IDs must come from the just-created result, and assertions must prove the exact contract. When auth, schemas, or paths change, update the chain to match real application changes and re-verify the data lifecycle. That way, Synthetic results lead to data-driven investigation rather than merely reporting that a URL returns success.
