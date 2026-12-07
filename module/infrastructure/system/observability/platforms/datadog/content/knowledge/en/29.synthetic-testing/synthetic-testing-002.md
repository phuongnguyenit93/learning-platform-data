# Designing assertions for status, content, and response time

A synthetic test is only meaningful when its success conditions reflect what users need to accomplish. A server replying quickly with status code `200` while sending a login page instead of product data is still a wrong result. A server returning the right product after eight seconds may also violate the service commitment even without an HTTP error.

In Datadog, an assertion is a condition used to evaluate the outcome of an execution. This lesson builds assertions for an HTTP API and then extends that thinking to browser testing. The goal is to design a check that catches the failures you actually care about, provides evidence for investigation, and is not overly sensitive to harmless changes.

All service names, URLs, products, timings, and results in this article are learning examples. The `1500 ms` threshold is not a universal Datadog recommendation. When applying this, the owning team must define the API contract, fixture data, and time budget of the real system.

## 1. Three questions to answer for every run

A useful HTTP check typically needs to answer three independent questions:

| Assertion group | Question | Expected example | Failure missed if omitted |
| --- | --- | --- | --- |
| Status | What kind of response did the request receive? | HTTP `200` | Service returns `503` while the body still contains the product name |
| Content | Does the response have the right data or business state? | Exact SKU, active/available, right currency | HTTP `200` containing a different product |
| Timing | Did the result arrive within the chosen budget? | Less than `1500 ms` | Content is right but too slow to use |

In the example model:

```text
Passing run
    = request executes successfully
    AND HTTP code is right
    AND content matches contract
    AND response time < 1500 ms
```

The three groups do not substitute for one another. You cannot use low latency to make up for the wrong currency; nor can you use HTTP success to infer that the page rendered properly.

You also need to distinguish two outcomes: **an execution passing assertions** and **the monitor being in an OK state**. A monitor also evaluates results across schedules, retries, locations, and alerting conditions. Therefore, when investigating, open the run details before concluding whether an assertion is effective.

## 2. Start from a verifiable contract

Suppose the Catalog team needs to check the fixture product `obs-synthetic-item` through the endpoint:

```http
GET /api/catalog/items/obs-synthetic-item HTTP/1.1
Host: shop.example.com
Accept: application/json
```

The team creates this product specifically for operational observability. The product has stable data, is excluded from discount campaigns, and does not depend on real customer inventory. The endpoint is read-only; a single run does not place orders, send emails, or process payments.

A valid response is designed as follows:

```json
{
  "item": {
    "sku": "obs-synthetic-item",
    "status": "active",
    "available": true,
    "price": {
      "amount": 159000,
      "currency": "VND"
    }
  },
  "meta": {
    "request_id": "example-request-71",
    "generated_at": "2026-11-29T02:00:00Z"
  }
}
```

The monitoring contract is written before picking comparators in the UI:

| Component | Condition in example | Reason |
| --- | --- | --- |
| Method | `GET` | Monitor the product read path |
| URL | Exact host, exact SKU path | Avoid testing another page or environment |
| HTTP status | Exactly `200` | This read path must return the product representation |
| Content type | Matches JSON | Catch HTML pages or wrong representations |
| SKU | Exactly `obs-synthetic-item` | Confirm the queried object |
| Status | `active` and `available: true` | Confirm the fixture product can be used |
| Price | Integer `159000`, currency `VND` | Confirm fixture data and data types |
| Response time | Less than `1500 ms` | Agreed read-path budget |
| Request timeout | `5 s` | Technical wait limit of the request in the example |
| Volatile fields | Do not exact-match full request ID or timestamp | Avoid failing solely due to per-run data |

If the fixture product is not kept stable, a fixed-price assertion quickly becomes a source of noise. In that case, fix how the fixture is managed or change the test target to match the real contract. Do not arbitrarily remove the price check just because nobody knows who changed the data.

Also ask about perspective: should a public check go through the CDN and gateway like users, or only check the origin? An internal network measurement to the origin can help diagnostics, but it does not prove the public path works properly. URL, DNS, execution location, account, and headers are all part of the measurement contract.

## 3. Status assertions: pick the right code for each scenario

### 3.1. Check what is accepted

For the sample endpoint, `status code is 200` accurately describes the contract. A condition like "is not `500`" is too broad: `401`, `404`, `429`, and a redirect page can still pass it.

Nor should you accept every `2xx` code by default. An endpoint expected to return product data that returns `204` has lost the required representation. Conversely, a background job submission endpoint returning `202` may be completely valid at the acceptance step.

Per HTTP Semantics, `202` indicates accepted for processing without guaranteeing completion; `204` carries no response content. Thus, assertions must match endpoint semantics. Responses to `HEAD` and status `304` are likewise unsuitable for checking a JSON body like a `GET 200` response. [RFC 9110 on response content and status codes](https://httpwg.org/specs/rfc9110.html#status.202).

Example with a report export job:

```text
Step 1: Send report creation request
        Expected: HTTP 202 and a valid job ID

Step 2: Read status for that exact job ID
        Final expectation: state = completed

Step 3: Read the result
        Expected: right report type and required data
```

If you only check Step 1, the test name should state "accept report export request." Naming it "report export succeeded" misleads on-call engineers about what was actually proven.

### 3.2. When multiple statuses are valid

Sometimes a real contract accepts multiple codes. For instance, a check dedicated to tracking redirects might accept a clearly defined set of codes. When expressing a set with regex, anchor the entire value, such as `^(200|302)$`, rather than a broad pattern like `2`.

However, never add `302` just to turn an API test that is returning a login page back to green. First clarify what the test aims to monitor:

- The data endpoint after authentication.
- The unauthenticated redirect mechanism.
- Or the complete login journey.

Three goals require three different contracts. Merging them into one accepted code set can destroy the ability to detect authentication failures.

### 3.3. Redirect-following decisions must be intentional

In the Catalog example, the team chooses to check the JSON URL directly without following redirects. If the gateway redirects the request to an HTML page, the check must fail.

If you want to test a journey involving redirects, define both the destination and the final outcome. Do not stop at receiving a `200` after redirects, because the final page could be a login screen, maintenance notice, or default fallback page. When redirect-following is enabled, latency interpretation must also account for the changed path.

## 4. Content assertions: check the intended meaning

### 4.1. A string being present does not prove the data is right

Suppose you use `body contains obs-synthetic-item`. The following response still contains that string:

```json
{
  "error": {
    "code": "ITEM_NOT_AVAILABLE",
    "message": "obs-synthetic-item is unavailable"
  }
}
```

If the system mistakenly returns this body with HTTP `200`, both the status check and simple string search can pass. You must verify data location and the expected positive state.

Similarly, `body does not contain error` can pass on an empty body, an HTML document, or JSON with a differently named error field. Negative assertions are useful alongside positive outcomes—such as confirming no failure banner appears after confirming the right order—but should not be the sole proof of success.

### 4.2. Choose stable and meaningful parts

Matching the entire body is appropriate only when the entire payload is genuinely a stable contract. For the sample JSON, changes to `request_id`, generation timestamp, or key ordering do not make the product wrong.

Data fields can be divided into three groups:

| Group | Appropriate check in the example |
| --- | --- |
| Required identifiers or outcomes | Check exact values: SKU, status, currency |
| Rule-governed but changing values | Check type, format, or appropriate relationship |
| Metadata not determining success | Do not pin exact values per run |

This does not mean metadata is always unimportant. If a test targets request correlation, a non-empty request ID may be needed. If it targets data freshness, a specific timestamp rule is needed. Add conditions for the test goal, not merely because a field appears in the preview.

For monetary data, you must know the unit. `159000` in the example is an integer in VND per the application contract. A system using minor currency units or storing amounts as strings needs matching assertions. Converting everything to strings for comparison can hide type changes that break data consumers.

### 4.3. JSONPath, JSON Schema, or JavaScript?

Datadog HTTP tests have assertions for status, headers, body, and response time; body supports JSONPath, XPath, and JSON Schema. JavaScript assertions read the body via `JSON.parse(dd.response.body)` and use `dd.expect()` or supported Chai assertion styles. Response time thresholds are entered in milliseconds. [HTTP Testing documentation](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

In this lesson, choose the tool by condition complexity:

| Need | Suggested option | What to watch out for |
| --- | --- | --- |
| One JSON field with a fixed value | JSONPath to that field | Check the selected output and how comparators handle types |
| Structure and types of multiple fields | JSON Schema | Explicitly declare required fields |
| Relationships across values or array items | JavaScript assertion | Split checks so failure causes are readable |
| Short text with stable format | String or regex | Avoid overly generic terms |
| Byte-for-byte invariant content | Full match or hash | Do not use for payloads with dynamic timestamps |

The paths below describe the data to select, not a payload for importing a test via API:

```text
$.item.sku              -> exact fixture product SKU
$.item.status           -> active
$.item.available        -> boolean true
$.item.price.amount     -> integer 159000
$.item.price.currency   -> VND
```

When using JSONPath in the UI, test both valid responses and responses missing a field. Do not assume an empty result, a single-element list, and a scalar are handled identically by comparators. For hard-to-read or type-sensitive conditions, an explicit JavaScript assertion is often easier to explain.

### 4.4. Schema must express what is required

In JSON Schema, declaring a field inside `properties` does not make that field required. You must use `required`. Allowing extra fields should also be deliberate; forbidding all new fields can cause failures when the API adds backward-compatible metadata. [JSON Schema: object, properties, and required](https://json-schema.org/understanding-json-schema/reference/object).

The example below describes part of the fixture data contract. This is a learning schema; when using it in Datadog, confirm the dialect and keywords supported by the current feature's validator.

```json
{
  "type": "object",
  "required": ["item"],
  "properties": {
    "item": {
      "type": "object",
      "required": ["sku", "status", "available", "price"],
      "properties": {
        "sku": {
          "type": "string",
          "enum": ["obs-synthetic-item"]
        },
        "status": {
          "type": "string",
          "enum": ["active"]
        },
        "available": {
          "type": "boolean",
          "enum": [true]
        },
        "price": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {
              "type": "integer",
              "enum": [159000]
            },
            "currency": {
              "type": "string",
              "enum": ["VND"]
            }
          }
        }
      }
    }
  }
}
```

This schema intentionally does not forbid additional properties. If the API adds `meta.cache_age`, the check stays focused on the selected business conditions. Conversely, changing `available` from a boolean to the string `"true"` must fail because the data type changed.

A generic schema that only requires `sku` to be a string catches structural errors but misses returning the wrong product. Distinguish **shape validity** from **correct object and outcome**.

## 5. JavaScript assertion example for the Catalog response

Place the following snippet in the **post-response JavaScript assertion** section of the HTTP test. Keep status, content type, and response time assertions separate so readers can immediately see which layer failed.

```javascript
const payload = JSON.parse(dd.response.body);

dd.expect(payload, "root must be a JSON object").to.be.an("object");
dd.expect(payload, "item is required").to.have.own.property("item");

const item = payload.item;

dd.expect(item, "item must be an object").to.be.an("object");
dd.expect(item, "sku is required").to.have.own.property("sku");
dd.expect(item.sku, "unexpected catalog fixture").to.equal("obs-synthetic-item");

dd.expect(item, "status is required").to.have.own.property("status");
dd.expect(item.status, "fixture must be active").to.equal("active");

dd.expect(item, "available is required").to.have.own.property("available");
dd.expect(item.available, "fixture must be available").to.equal(true);

dd.expect(item, "price is required").to.have.own.property("price");
dd.expect(item.price, "price must be an object").to.be.an("object");

dd.expect(item.price, "amount is required").to.have.own.property("amount");
dd.expect(
  Number.isInteger(item.price.amount),
  "amount must be an integer"
).to.equal(true);
dd.expect(item.price.amount, "unexpected fixture price").to.equal(159000);

dd.expect(item.price, "currency is required").to.have.own.property("currency");
dd.expect(item.price.currency, "unexpected currency").to.equal("VND");
```

The code does not pin `meta.request_id` or `meta.generated_at`. It deliberately verifies the data users need to receive from the fixture.

Chai uses `.equal()` for strict comparison; the string `"159000"` does not equal the number `159000`. Type and property assertions help surface errors close to the violated condition. [Chai: Expect/Should API](https://www.chaijs.com/api/bdd/).

In this example, an HTML body fails to parse as JSON. JSON missing `item` fails the required-field check. A different product with the same price fails the SKU check. These are intentional failures.

Do not wrap the whole snippet in a `try/catch` and swallow errors. Also do not replace assertions with an expression statement that computes a boolean without asserting it:

```javascript
// This expression just evaluates to a boolean and discards it:
payload.item.available === true;
```

In HTTP JavaScript assertions, use supported assertions to throw when a condition fails. Do not copy the `return` pattern from browser JavaScript assertions into HTTP tests and assume both share the same execution contract.

### 5.1. When the response is a list

If the API returns a list, checking `items[0]` can fail merely because ordering changed, or pass while the target item is wrong. Identify the item using a business key.

An illustrative variant for an API returning `items` instead of `item`:

```javascript
const payload = JSON.parse(dd.response.body);

dd.expect(payload.items, "items must be an array").to.be.an("array");

const matches = payload.items.filter(
  (entry) => entry !== null
    && typeof entry === "object"
    && entry.sku === "obs-synthetic-item"
);

dd.expect(matches.length, "fixture must appear exactly once").to.equal(1);

const item = matches[0];
dd.expect(item.status, "fixture must be active").to.equal("active");
dd.expect(item.available, "fixture must be available").to.equal(true);
```

This is an alternative example for a list structure, not an addition to the `item`-body test above.

The "exactly one match" condition catches both missing data and duplicate identifiers. If the contract allows multiple variants with the same SKU, use the full composite key, such as SKU plus region or version.

Be careful with `every()`: an empty array satisfies the condition that every element is valid. When users need at least one result, check length first. Similarly, "some product is active" does not prove the queried product is active.

## 6. Timing assertions: verify the right clock and budget

### 6.1. Response time is not just application code execution time

An external check observes the full path to the service. For HTTP over HTTPS without redirects, total latency can be read across DNS, TCP connect, TLS, time to first byte, and body download components. When redirects occur, Datadog separates redirect time; the other network components reflect the final request. [Synthetic API test timings guide](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

Hypothetical measurement example, with all components converted to milliseconds:

```text
DNS                       25 ms
TCP                       45 ms
TLS                       75 ms
Time to first byte       420 ms
Body download             35 ms
--------------------------------
Total response           600 ms
```

Another run might look like this:

```text
DNS                      900 ms
TCP                       45 ms
TLS                       75 ms
Time to first byte       420 ms
Body download             35 ms
--------------------------------
Total response          1475 ms
```

In the second run, the application code path may not have changed, yet the time seen from the probe rose noticeably. If the next run exceeds `1500 ms`, the timing assertion must accurately report violating the observed budget. Attributing blame to DNS or the application is the next investigation step.

Do not directly compare a server-side APM duration against total response time and conclude the difference means "Datadog measured wrong." The two clocks have different start points, end points, and scopes. Nor should you call the entire time to first byte application CPU time.

When using metrics for dashboards, check metric units and widget conversions. Entering an assertion threshold in ms does not mean every related metric series displays in the same unit.

### 6.2. Thresholds should have an operational basis

To pick `1500 ms` for the example, the team needs a business decision: within what time must users receive product data, from which regions, and over which path?

A threshold-selection workflow can be:

1. Identify the experience to protect and the portion of time allocated to the API.
2. Measure the current path from target locations across multiple times of day.
3. Review distributions, spikes, and cold/warm system conditions.
4. Choose an actionable threshold and agree on an owner.
5. Verify that the slowness failures you need to catch actually fail the assertion.

Do not take the fastest preview run and multiply by an arbitrary factor. Nor should you take the worst run ever observed as always acceptable. Historical data helps establish a baseline; it does not automatically create a quality commitment.

If a distant location is slower due to geography, determine whether the service commits to serving that region. You may need test groups and budgets per region, but changes must reflect real commitments. Do not delete the only location detecting an issue just to make overall status look prettier.

### 6.3. Latency assertion differs from request timeout

In the example:

```text
Quality budget:      response time < 1500 ms
Request wait limit:  timeout = 5 s
```

The two numbers answer two questions:

- `1500 ms`: does the result still meet the required quality?
- `5 s`: how long will the probe wait at most before aborting the request?

With the limits above, a valid response arriving after `2100 ms` can still be evaluated for content, while the timing assertion fails. If it does not complete within the wait limit, the run may report a timeout and lack data to evaluate body assertions.

Setting the timeout equal to the quality budget can leave many slow runs with only "timed out" evidence, making it hard to know whether the service eventually returned right or wrong content. Setting the timeout reasonably higher than the budget preserves more evidence, while still respecting the test type's execution limits and waiting cost.

`DNS`, `SSL`, `TIMEOUT`, or connection errors can occur before body evaluation. Datadog distinguishes them from `INCORRECT_ASSERTION`, where the actual value fails the configured condition. [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/).

### 6.4. Check comparator boundaries too

With the comparator "less than `1500`":

| Time used for evaluation | Expected result |
| --- | --- |
| `1499 ms` | Pass |
| `1500 ms` | Fail |
| `1501 ms` | Fail |
| No complete response | Execution error or timeout; not treated as meeting budget |

This table describes the operator on the actual value used for evaluation. Values rounded in the UI are not necessarily sufficient to recalculate boundary results yourself.

If the business requirement says "at most" instead of "less than," align the wording and the comparator supported by the feature. Do not let documentation say `<=` while the UI uses `<`.

A single run below the threshold only proves that single run. It does not prove p95 or p99 across all user traffic is healthy. Nor does a scheduled probe series share the same device, connection, and behavior distribution as RUM.

## 7. Translate the contract into a Datadog HTTP test

This section is a configuration guide for the sample exercise, not an automated command to create tests.

### 7.1. Declare request and context

Create an HTTP API test for the authorized learning environment URL. Select `GET`, send `Accept: application/json`, and name it to clearly indicate the check path, for example:

```text
Catalog - read fixture obs-synthetic-item - HTTP
```

Suggested tags:

```text
env:staging
service:catalog-api
team:catalog
journey:catalog-read
purpose:synthetic-fixture
```

Choose locations fitting the goal. If testing the public path, you need a meaningful public access path. If the endpoint exists only on a private network, you need a probe able to reach that network.

Set the request timeout to `5 s` for the sample exercise. Decide explicitly on following redirects. If the API requires auth, use variable and credential management appropriate for the environment; do not put secrets into test names, sample URLs, or error messages.

### 7.2. Add the finalized conditions

A readable configuration can include:

| Assertion | Setting for sample exercise |
| --- | --- |
| Status code | `is 200` |
| Header `content-type` | `contains application/json` |
| Response time | `is less than 1500` |
| JavaScript | Content verification snippet in section 5 |

The `contains application/json` header condition here is a pragmatic check for the sample representation while tolerating parameters like charset. If the contract requires stricter media-type checking, add appropriate parsing or expressions. This header condition does not replace parsing and validating the body.

Datadog can generate basic assertions from a preview response. Cross-check them against the contract before saving; the response observed during configuration is not guaranteed to be the right response. Pre-request JavaScript also differs from the post-response assertion section. [HTTP test configuration and assertions](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

For instance, if preview currently returns `503`, do not keep an auto-generated assertion meaning "expect `503`" for a product readability test. Preview is evidence of current state, not the decider of success criteria.

### 7.3. Run controlled verification checks

Before enabling schedules and alerting, prove both sides:

- Correct data with acceptable latency passes the check.
- Wrong data or latency per the goal fails the check.

Perform verification on a learning environment, mock, or controllable fixture. There is no need to slow down production or corrupt real data to verify a comparator.

Store the design alongside it: goal, fixture, assertion layers, time budget, and who updates the test when the contract changes. An ownerless test easily turns into a permanently muted alert.

## 8. Extending to browser testing

A passing HTTP test does not prove the UI displays that data properly. The page may load successfully while showing a skeleton loader, stale price, or a different product.

Datadog Browser tests provide assertions on element content, attributes, presence, URL, and JavaScript. A journey should end with an assertion confirming the final state. Browser JavaScript assertions require `return`; the returned value is cast to boolean. [Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/).

A Catalog journey can be designed as:

```text
Open Catalog page
  -> interact with search field
  -> enter fixture product SKU
  -> trigger search
  -> confirm results region contains the right product
  -> confirm purchasable state and expected price
```

Do not stop at "clicked the search button." Performing an action does not guarantee the desired effect occurred.

### 8.1. Choose the right assertion scope

Suppose the product name appears in autocomplete suggestions, search history, and the result card. Checking whether the whole page contains that name can pass even when the main results region is broken.

The frontend team can provide a stable identifier region for the product card:

```html
<article
  data-testid="catalog-result"
  data-sku="obs-synthetic-item"
  data-state="ready"
>
  <h2>Sample observability product</h2>
  <span data-testid="price">159.000 ₫</span>
  <button type="button">Add to cart</button>
</article>
```

With this learning UI, assertions should target:

| Condition | Meaning |
| --- | --- |
| Exact search results region | Do not mistake history or suggestions |
| Right SKU attribute | Confirm exact object |
| Result state ready | Do not stop at loading skeleton |
| Price content matches test locale | Confirm displayed data |
| Required interaction works | If the goal includes the next step |

A frontend-defined attribute helps identify state, but must not be used alone to infer users actually saw the right content. Also verify the conditions users genuinely rely on.

Also distinguish "element exists in DOM" from "visible and usable by users." Depending on the goal, an assertion may need to verify visible text, control state, or the subsequent action. Do not infer all of these properties from a `present` check alone.

### 8.2. Avoid unintended truthy return values

In a browser JavaScript assertion, `return "false"` still returns a non-empty string. When cast to boolean, it is true. Therefore, return an explicit boolean expression.

An illustration for the DOM above:

```javascript
const result = document.querySelector(
  '[data-testid="catalog-result"][data-sku="obs-synthetic-item"]'
);

if (!result) {
  return false;
}

const price = result.querySelector('[data-testid="price"]');
const normalizedPrice = price
  ? price.textContent.replace(/\s+/g, " ").trim()
  : "";

return result.getAttribute("data-state") === "ready"
  && normalizedPrice === "159.000 ₫";
```

This example checks only object, app-declared state, and DOM text. It does not fully check visibility, occlusion, or button clickability. When that evidence is needed, design corresponding steps.

Price formatting rules here are tied to the chosen locale. If the browser runs another locale, normalization changes must follow the display contract. Do not strip all non-digit characters and assume `159.000 ₫` and `159.000 USD` are equivalent.

### 8.3. Wait for the right condition without hiding errors

A long fixed wait slows the test without resolving wrong states. Wait for the required result condition to appear and set an appropriate wait limit.

Datadog uses multi-signal element location and can update locators across minor UI changes. Assertions are still needed to catch locating an element whose outcome is wrong. Step options also allow continuing after errors; verify their impact on the final result. [Advanced Options for Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

If the product verification step is mandatory, do not configure it so that its failure leaves the overall test passing. Side actions like dismissing an intermittent popup may use a different policy, but final business conditions must remain strict.

A locator failure signals a need to inspect test design or UI changes. A working locator with the wrong displayed price is a different signal. Distinguishing the two sends the right evidence to the right owner.

### 8.4. Browser step duration is not identical to API time

Datadog determines step duration based on executing the action and waiting for page and network completion per the browser worker's mechanism. Some overhead like locating elements or taking screenshots is excluded from individual step durations; total execution time can differ from the sum of step durations. [How Browser Test step duration is determined](https://docs.datadoghq.com/synthetics/guide/step-duration/).

Therefore, an HTTP test's `1500 ms` threshold does not automatically translate into the right threshold for an entire browser search step. Browser steps also depend on JavaScript, rendering, and other resources.

When the requirement is "after searching, the right product must display within two seconds," define the exact start mark, target state mark, and measurement used for evaluation. Do not use element-lookup timeout as direct proof that the experience meets another performance threshold.

## 9. Verification matrix for the assertion suite

The following matrix is for testing the design in a learning environment. Conditions are evaluated against the Catalog contract, not a desire to keep the test green.

| Simulated case | Status | Body | Timing | Expected outcome |
| --- | --- | --- | --- | --- |
| A. Standard response | `200` | All required fields match | `600 ms` | Pass |
| B. Unavailable | `503` | Mentions SKU in error | `200 ms` | Fails status |
| C. Login page | `200` | HTML | `400 ms` | Fails representation/body |
| D. Wrong product returned | `200` | Valid JSON structure, different SKU | `550 ms` | Fails content |
| E. Wrong `available` type | `200` | `"available": "true"` | `550 ms` | Fails content |
| F. Wrong currency | `200` | Price `159000`, currency `USD` | `550 ms` | Fails content |
| G. Correct but slow | `200` | All match | `2100 ms` | Fails timing |
| H. Metadata changed | `200` | Only request ID, timestamp changed | `650 ms` | Pass |
| I. Missing `price` field | `200` | No `item.price` | `550 ms` | Fails content |
| J. Incomplete | Incomplete | No complete body | Exceeds timeout | Fails execution |
| K. Business error only | `200` | Has `error`, no `item` | `250 ms` | Fails content |
| L. Same data, different key order | `200` | JSON meaning unchanged | `650 ms` | Pass |

In cases B or C, multiple conditions can fail simultaneously. Do not require the UI to present errors in one fixed order before considering the design valid. What matters is that the run is rejected and details are clear enough to understand why.

Save verification results by configuration version. If assertions change later, you need to know which test cases lost detection coverage. A normal passing run alone is not enough to prove the suite catches failures.

### Specific verification for browsers

In addition to the HTTP matrix, you can prepare three UI states:

1. JSON is right, yet the component still shows an old price.
2. Product name appears in history while the results region shows an error.
3. Right product card appears with wrong currency info.

If the test only checks "page contains product name," all three states can be missed. Tune assertion scope and business conditions so each wrong state is distinguishable.

Vary one factor at a time when verifying when possible. Changing status, body, and latency at once only proves *a* failure was caught, not that all three layers work.

## 10. Keep assertions and alert policies as two clear decisions

Assertions determine whether a single result is acceptable. Alert policies determine when those results qualify to change monitor state and notify.

Datadog evaluates retries, location sets, and failure duration as configured. With fast retries, the minimum duration timer starts after the final retry fails. CI/CD runs do not participate in alert evaluation the same way scheduled runs do; manual runs also depend on test state. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

For the sample exercise, keep content and latency criteria aligned with the contract first. Only then tune alert sensitivity based on response capacity and Catalog path criticality.

An illustrative scenario:

```text
10:00:00  First run: body has wrong SKU
10:00:20  Retry: body has wrong SKU
10:00:40  Retry: body is right
```

This outcome does not make the first two bodies valid. It indicates the issue may be intermittent and retry policies can affect alerting decisions. If this is a symptom of a cache returning wrong data, investigation is still needed even if the monitor sent no notification.

If only one region fails, do not assume the alert is false. Compare network path, DNS, CDN, auth, and data by region. An incident affecting only one group of users is still a real incident.

Nor should you relax an assertion from "exact SKU" to "any SKU" to fix alert noise. If noise comes from an unstable fixture, fix the fixture. If noise comes from a flaky link, review data and alert policies. Each change should address the actual root cause.

## 11. Read failure evidence by layer

When a check reports an error, read in an order that narrows the problem:

| Evidence | Next question | Direction to check |
| --- | --- | --- |
| DNS or unreachable | Can the endpoint be reached? | Domain, network, firewall, probe location |
| TLS fails | Does the connection meet trust requirements? | Certificate, cert chain, hostname |
| Unexpected status | Which component generated the response? | Gateway, auth, rate limit, service |
| Status right, body wrong | Wrong object, schema, or business logic? | Cache, routing, data, version |
| Body right, high duration | Where did latency increase? | Waterfall, DNS, connect, TTFB, body download |
| API right, UI wrong | Was the data used properly? | Rendering, frontend state, async requests |
| Test fails only after UI change | Did the contract or locator change? | Compare test version and UI |

The table is an investigation guide, not automatic conclusions. For example, `401` could stem from expired test credentials or an auth deployment bug. Verify with the request and appropriate context.

Minimum evidence to record:

- Timestamp, environment, execution location, and test name.
- Expected condition, actual value, and error type.
- Test configuration version or most recent change.
- Timing breakdown if the request executed far enough to collect it.
- Related request ID or trace if available and authorized.
- Owners of the endpoint, fixture, and test.

If a corresponding APM trace exists, use it to dig into server-side processing. If logs exist, filter by request ID and timestamp. Do not assume every run retains a trace, or manually match a trace merely because its timestamp is close.

Error messages should state the violated condition, such as "Catalog fixture returned wrong currency," with a link to the result. Avoid embedding full bodies or tokens into notifications. Synthetic data should be designed simply enough to explain failures without bringing customer data into tests.

## 12. Manage changes, fixtures, and execution cost

### 12.1. Contract changes must be reviewed

A UI or API change may be valid, yet old assertions still need documented reasons to update.

For example, the API moves `price.amount` to `pricing.list.amount`. Before changing the assertion path, confirm:

1. This is an intentionally deployed new contract.
2. Protected consumers have moved to the new contract.
3. The verification suite still catches missing or wrong data.
4. Test name and runbook instructions still reflect real scope.

Do not update a test to match whatever response currently arrives without knowing whether it is an intended change or an incident.

If fixture prices must change, update data and test contracts through an owned process. Do not let each on-call engineer pick a new price after receiving an alert.

### 12.2. Keep fixture data meaningful

A dummy endpoint always returning `{"ok": true}` can check basic reachability. It does not replace checking the product read path if it bypasses dependencies that need protection.

Conversely, using a real product that frequently goes out of stock while requiring `available: true` turns legitimate business fluctuations into monitoring errors. Fixtures must stay close enough to the real processing path and stable enough to explain.

Document which layers the fixture traverses: gateway, auth, cache, catalog service, and datastore. Bypassed layers are limits of the evidence and should be reflected in the test name or description.

### 12.3. Schedules and retries create extra execution work

Basic execution counts can be estimated:

```text
scheduled executions
    ≈ number of tests
      × number of locations
      × scheduled runs per day
```

With `r` retries per failure, attempts can rise up to `r + 1` for that scheduled slot. This is a technical load estimate, not a billing formula for every product or plan.

For long browser journeys, each added step also increases runtime and potential failure points. Only add assertions when they protect meaningful conditions or produce useful evidence. Do not duplicate a long journey for every field if a short HTTP test already checks that exact part.

Cost optimization should preserve the ability to catch critical failures. For instance, you can separate frequent API checks from less frequent browser journeys, choosing schedules by each path's risk. Decisions must be grounded in the real system's observation needs.

## 13. Design and result-interpretation lab exercise

### Step 1: Write criteria before touching the UI

Use the lesson's Catalog fixture or an equivalent learning endpoint. Write a short description:

```text
From the selected location, users need to read the right active fixture product,
priced at 159000 VND, in less than 1500 ms.
A request is allowed to wait up to 5 s to collect the result.
```

Specify which data is fixed, which is dynamic, and who manages the fixture.

### Step 2: Configure three assertion layers

Add status, representation/body, and response time. If using JavaScript, use only the endpoint's actual response schema; do not arbitrarily combine both `item` and `items` variants into the same test.

Desired outcome: a configuration where every condition can be explained in one business sentence.

### Step 3: Verify four minimum cases

Prepare outcomes for:

1. Right status, body, and timing.
2. HTTP `200` but wrong SKU.
3. HTTP `200`, right body, but slower than budget.
4. Semantically equivalent body, differing only in metadata and key order.

Expected outcomes are pass, fail content, fail timing, and pass respectively. Record the actual condition that failed each case.

### Step 4: Separate assertions from alerting

Inspect a failed run and monitor status. Explain the roles of schedule, retries, locations, and minimum duration in the active configuration. Do not predict alerts solely by counting red rows in the results list.

### Step 5: Design an additional browser assertion

Target the specific results region after searching for the product. Confirm the right product and displayed data. Explain why checking the entire page for a keyword or only checking that a button was clicked is insufficient.

### Self-check questions

- Why is `status is not 500` weaker than `status is 200` in the Catalog example?
- Which overly broad assertions would a response containing the SKU in an error message pass?
- Why is `properties` in JSON Schema insufficient to catch missing-field errors?
- When is a `202` response a success at the current step without proving the transaction completed?
- Which assertion can a valid body arriving after `2100 ms` violate without hitting the timeout?
- Why must checks across all valid elements examine the empty-array case separately?
- Why should a changing request ID not fail the Catalog check?
- Is locating an element in a browser test enough to prove business content is right?
- If the final retry passes while the first two attempts had the wrong SKU, what still needs investigation?
- When adjusting latency thresholds, what evidence distinguishes a commitment change from hiding an incident?

A solid design for this lesson can be read back as a short contract: **right response, right object and state, right time budget, from the right perspective**. Each assertion should help prove that contract and produce an explainable failure when a condition is violated.
