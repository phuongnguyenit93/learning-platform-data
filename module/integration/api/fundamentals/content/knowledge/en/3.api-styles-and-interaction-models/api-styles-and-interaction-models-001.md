# Comparing Local APIs and Network APIs

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish an **in-process** API call from an API call that **crosses a process or machine boundary**.
- Describe how a request is executed, how data is transferred, and how errors occur in each model.
- Compare the impact on data contracts, performance, security, reliability, versioning, and operations.
- Choose an API organization suited to a specific integration need, rather than assuming every capability must become an HTTP service by default.

## 1. Same "API" Label, Different Communication Boundaries

An API (*Application Programming Interface*) is an interface or contract specifying what a caller may request, what data it must pass, and what result it receives. An API can be a function in a library, a method of a software component, or an entry point exposed by another system. The crucial distinction here is **which boundaries the call must cross**.

A **local API**, in the primary sense used in this lesson, is an API called directly between components running **in the same process**. For example, the order-processing component calls `calculateShippingFee()` from a fee-calculation library loaded into the same application. The caller passes arguments and receives a return value or exception via the language/runtime mechanism; typically, no network message needs to be constructed.

A **network API** allows a program to request a capability or data from a receiver over a communication protocol. The two sides may run on different machines, on the same machine, or within the same internal network. For example, an ordering application sends an HTTP request to a shipping-fee service and receives a JSON response. REST/HTTP, gRPC, and other communication protocols can all be used to build network APIs.

```mermaid
flowchart LR
    subgraph P1[Ordering application process]
        A[Order processing component]
        B[Shipping fee library]
        A -->|Direct function call| B
    end
    subgraph P2[Standalone shipping fee service]
        C[Shipping fee API]
        D[Fee calculation logic]
        C --> D
    end
    A -->|Request and response over protocol| C
```

Two areas commonly cause confusion:

- **Inter-process communication on the same machine (IPC)** such as Unix domain sockets, named pipes, or shared memory is not a direct in-process function call. It has its own overhead and failure modes, sitting between the two models above depending on the mechanism used.
- **HTTP to `localhost`** is still a protocol call between a client and a server (typically over the network stack), even though it never leaves to the Internet. Conversely, an **SDK installed in an application** may merely be a wrapper calling a remote server's API; having an SDK does not imply a local API.

Therefore, **internal API** (for internal organizational use only), **public API** (open to partners), and **local API** (execution boundary) are concepts along different axes. Internal APIs very commonly run over a network.

## 2. How Does a Call Happen?

### 2.1. Local API: Calling Directly Under a Program Contract

Suppose a sales system has a shipping-fee calculation library. The caller passes `weightKg` and `zone`; the library validates the input, calculates, and returns `feeVnd`.

```ts
type ShippingQuote = { feeVnd: number; currency: "VND" };
type Zone = "HCM" | "OTHER";

function quoteShipping(weightKg: number, zone: Zone): ShippingQuote {
  if (!Number.isFinite(weightKg) || weightKg <= 0) {
    throw new Error("INVALID_WEIGHT");
  }

  const baseFee = zone === "HCM" ? 20_000 : 35_000;
  return {
    feeVnd: baseFee + Math.ceil(weightKg) * 5_000,
    currency: "VND",
  };
}

const quote = quoteShipping(2, "HCM");
// { feeVnd: 30000, currency: "VND" }
```

In this example, the contract is expressed through the function name, parameter types, return type, and error rules. TypeScript helps catch certain mistakes before runtime, but data at runtime still needs validation. The fee logic and formula are purely illustrative and do not represent actual shipping rates.

A typical call goes through the steps: `arguments → function execution → return value/exception`. There is no DNS lookup, connection establishment, HTTP status code, or object-to-JSON serialization merely to invoke the function. However, if that function itself accesses a database or calls another service, **the overall operation can still be slow and fail due to external resources**; the word "local" only describes the API call boundary under consideration.

### 2.2. Network API: Exchanging Messages Under a Protocol Contract

When fee calculation belongs to a separate service, the ordering application does not directly call a function in the service's memory. It sends a request according to an agreed protocol, for example:

```http
GET /v1/shipping/quotes?weightKg=2&zone=HCM HTTP/1.1
Host: shipping.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"feeVnd":30000,"currency":"VND"}
```

Or respond to invalid input with a predictable structure:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid weight","status":422,
 "detail":"weightKg must be greater than 0"}
```

A Node.js client can call this API as follows (example for a runtime with `fetch` and `AbortSignal.timeout`):

```ts
async function quoteShippingRemote(weightKg: number, zone: string) {
  const token = process.env.SHIPPING_API_TOKEN;
  if (!token) throw new Error("MISSING_API_TOKEN");

  const url = new URL("https://shipping.example.test/v1/shipping/quotes");
  url.searchParams.set("weightKg", String(weightKg));
  url.searchParams.set("zone", zone);

  const response = await fetch(url, {
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    signal: AbortSignal.timeout(3_000),
  });

  if (!response.ok) {
    throw new Error(`SHIPPING_API_HTTP_${response.status}`);
  }

  return (await response.json()) as {
    feeVnd: number;
    currency: "VND";
  };
}
```

On the client side, `fetch` must prepare the URL, headers, and deadline; data is represented as a message; the server authenticates, validates input, processes, and sends a response; and the client decodes the response. The `as` cast at the end is only a TypeScript type assertion and **does not validate the JSON content at runtime**. For data crossing a trust boundary, a real application should use a schema validator, check required fields, and handle decoding errors.

Key differences illustrated by the example:

1. A local function can `throw` directly to the caller; an HTTP API must establish conventions for **status codes** and **error bodies** so the client can understand failures.
2. The client can experience a `timeout`, dropped connection, or invalid response even when the server's calculation logic is completely correct.
3. Each side can be implemented in different languages and release cycles, provided both still adhere to the published contract.
4. A network service must establish caller identity, access permissions, how data is protected in transit, and how to handle service unavailability.

## 3. Design Criteria Comparison Table

| Criterion | Local API (in-process call) | Network API |
| --- | --- | --- |
| **Boundary** | Between modules, objects, and libraries within the same process | Between client and receiver over a protocol; may span processes, machines, or environments |
| **Data representation** | Runtime arguments, data types, and objects; typically no message encoding required | Data must follow an agreed format/protocol such as JSON, Protobuf, and HTTP headers |
| **Call overhead** | Typically lower because no network round trip is required | Adds network latency, serialization/deserialization, TLS, and proxies or gateways depending on architecture |
| **Typical failures** | Exceptions, programming bugs, out-of-memory errors, errors in resources used by the function | Adds connection loss, DNS/TLS errors, timeouts, HTTP 4xx/5xx, delayed/missing responses, or ambiguous outcomes |
| **Availability** | Depends on the current process and the resources the function uses | Additionally depends on the receiving service, network path, and intermediary infrastructure |
| **Contract form** | Function signatures, types, interfaces, library documentation | Paths/methods or RPC methods, schemas, error codes, authentication rules, timeouts, versioning |
| **Deployment and upgrades** | Usually upgrade library version, then rebuild/redeploy the consuming application | Client and server can deploy independently; must manage compatibility when multiple versions coexist |
| **Security** | Module, runtime, and process permission boundaries; still need to protect sensitive data in memory | Adds authentication, authorization, TLS, endpoint protection, rate limiting, and network access control |
| **Observability and operations** | Logs, profilers, and stack traces within one application | Requires logs and metrics on both sides, correlation/request IDs, distributed tracing, and error/latency tracking |
| **Reusability** | Shared via packages; depends on runtime/language or binding mechanisms | Serves multiple applications, platforms, or partners over open protocols |

The descriptions in the table represent **common tendencies**, not absolute guarantees. A local API running heavy algorithms can still be slow; a network API inside the same data center can respond very quickly. Always measure under realistic load and inspect the downstream dependencies behind each call.

## 4. Differences That Govern API Quality

### 4.1. Contracts and Data Exchange

With local APIs, developers usually have IDEs, type checkers, and unit tests to catch invalid calls early. Data types can include complex objects, references, or callbacks within the same runtime. While convenient for programming, calling a library from another language may require a compatibility layer.

With network APIs, the two sides must not assume shared memory or the same type system. The contract must explicitly specify:

- **Inputs and outputs:** field names, types, requiredness, default values, units, and date/currency formats.
- **Semantics:** `weightKg` is in kilograms; `feeVnd` is an amount in VND; what numeric values are allowed; how an omitted field differs from `null`.
- **Outcomes and errors:** error codes, error bodies, and behavior when data is invalid or a resource does not exist.
- **Communication conditions:** authentication, access permissions, rate limits, timeouts, versioning, and compatibility rules.

A JSON object that looks like a TypeScript type does not prove it is valid. Both client and server must validate untrusted input and should have **contract tests** to catch breaking integration changes.

### 4.2. Failure Models and Uncertainty

Local calls are usually easier to isolate: the function returns or throws an exception within the execution flow, even though it may still have side effects or I/O dependencies. With a network API, **not receiving a response does not mean the server has not processed the request**.

For example, a client sends `POST /orders`, the server creates the order, and the response is lost. If the client immediately resends it, **two orders** may be created. Therefore:

- Set a **timeout/deadline** so the client does not wait indefinitely; a timeout only bounds how long the client waits and does not automatically cancel side effects on the server.
- Only **retry in a controlled manner** when the operation is safe to repeat or the server supports duplicate prevention, such as an **idempotency key**. Be sure to limit retry attempts and apply backoff and jitter.
- Distinguish **business errors** (e.g., invalid weight), **HTTP/protocol errors**, **transport errors**, and **timeout errors** to decide on the appropriate reaction.
- For critical operations, design a way to **query status** after a timeout to determine whether the request was processed.

Do not automatically retry every `POST` request, and do not assume a `GET` request can always be retried infinitely: overload, rate limits, and time budgets still need to be respected.

### 4.3. Latency, Call Volume, and Scalability

In-memory calls are usually cheap enough to invoke many times per item. Over a network, the full cost of a request includes round-trip transit, data encoding, server processing, and sometimes intermediate layers.

Suppose a list screen shows 100 products. If each product triggers a sequential call to the inventory service, network wait time alone can accumulate substantially. An appropriate approach is to provide a **batch** lookup endpoint, fetch only the required fields, issue parallel calls within safe limits, or use caching with a clear consistency policy. Caching reduces load but risks returning stale inventory; it cannot be applied indiscriminately to a stock-reservation decision.

A simple estimation formula for **100 sequential calls**, each taking 20 ms on average:

`T ≈ 100 × 20 ms = 2,000 ms` (excluding other processing steps).

This is only an illustration of cumulative impact, not a benchmark for network APIs. Measure p50/p95/p99 latency, traffic, error rates, and CPU/network costs on the real system before deciding to split or merge services.

### 4.4. Security and Trust Boundaries

Local APIs often leverage the permissions of the running process, though that does not mean input validation, dependency control, or the risk of leaking sensitive information in logs can be ignored. Network APIs expose an additional access surface and must define explicit trust boundaries:

- Use appropriate **TLS** to protect transport; verify certificates and secure configuration.
- **Authenticate** who is calling, then **authorize** which actions they may perform; do not rely solely on an endpoint residing inside a VPC.
- Protect tokens/secrets at rest and in transit, enforce rate limits, validate inputs, and avoid logging sensitive information.
- Distinguish **service-to-service authentication** from end-user permissions; when acting on behalf of a user, design context forwarding and least-privilege scoping appropriately.

### 4.5. Versioning and Deployment Lifecycle

When changing the parameters of a local function, callers in the same codebase are typically updated and tested within one build cycle; if publishing a shared library, compatibility with applications still using older versions must still be maintained.

With network APIs, clients and servers are usually upgraded at **different times**. A new server must handle old clients for a transition period, while a new client may encounter a server that has not yet upgraded. Useful rules include:

- Prefer **adding optional fields** with clear defaults; avoid changing the meaning or unit of existing fields.
- Do not arbitrarily remove fields, rename endpoints, tighten allowed value sets, or change error formats.
- Publish the contract using OpenAPI/JSON Schema or Protobuf depending on the protocol; test against the versions actually supported.
- When a breaking change is unavoidable, provide a migration strategy, deprecation timeline, and upgrade path for clients.

Putting `/v1` in a URL is **one versioning option**, not a substitute for compatibility design and a migration process.

## 5. Choosing a Local API or a Network API

Before choosing a technology, ask: **Who owns the data and business rules? Who needs to consume this capability? How independently must the two sides deploy? What latency, availability, and security does each request require?**

| Scenario | Preferred Direction | Rationale and Conditions |
| --- | --- | --- |
| String normalization or tax/fee calculation with stable rules used within one app | Local API via module/library | Frequent calls, low communication overhead, compact deployment; requires library version management if shared across apps |
| Inventory service acting as shared data owner for web, mobile, and partners | Network API | Single place to enforce rules and control updates; requires auth, duplicate prevention, timeouts, observability, and a data contract |
| Multiple systems in different languages must access the same capability | Network API or suitable integration protocol | Protocol/schema is more neutral than sharing an in-runtime library |
| Pure computation called thousands of times inside a loop | Local API or batch processing | Avoids excessive round trips; if data is owned by another service, consider controlled batching/caching |
| Long-running task that does not require an immediate result | Network API with asynchronous job or messaging | Returns a job ID and allows status polling/callbacks; consider retries, duplicates, and reconciliation |
| Application needs the latest data from a third-party payment system | Network API provided by the third party | Depends on partner contract and infrastructure; requires failure handling, rate limits, security, and compatibility planning |

The two can be **combined**: a network API receives partner requests; inside the service, modules call local APIs for computation; and the service calls the network API of the system that owns the data. A boundary should only be split out when the benefits of independent data ownership, operations, security, or scalability outweigh the costs of distribution.

An important note: **local/network** is a different axis from **synchronous/asynchronous**. A local function can return a `Promise` or execute asynchronously; a network API can wait for an immediate response (HTTP request-response) or accept a job and return the result later (job, webhook, message/event). You cannot determine where an API runs simply from the word "async."

## 6. Common Misconceptions

| Claim | Accurate Assessment |
| --- | --- |
| "Using HTTP means calling an API on the Internet." | HTTP can run on the same machine, an internal network, a VPC, or the Internet. |
| "Internal APIs are always local APIs." | "Internal" refers to audience/access scope; many internal APIs are service-to-service communication over a network. |
| "Using an SDK means you don't need to design network error handling." | An SDK may send HTTP/gRPC underneath; timeouts, authentication, retries, and service errors still exist. |
| "Local APIs never fail and are always fast." | A function can still have logic bugs, heavy computation, or underlying I/O calls. |
| "Splitting services over a network always makes a system more scalable." | It enables independent deployment, at the cost of latency, runtime dependencies, distributed data, and higher operational effort. |
| "Turning on retries is enough to fix network errors." | Misconfigured retries can cause duplicate writes, overload, or higher latency; you must design idempotency and retry budgets. |

## 7. Practice Exercise: Designing an Order-Placement Flow

An e-commerce system performs these steps: (1) validate the format of a promo code; (2) check inventory owned by the warehouse system; (3) create the order; (4) send a confirmation email. How should the engineering team choose between local and network APIs for each step?

**Analysis guide:**

1. **Validate promo code format:** can be a local function because it is a simple syntax check. If it needs to verify whether the code is active and has remaining uses, it must ask the system that owns those rules/data.
2. **Check and reserve inventory:** typically calls a network API on the inventory service if the warehouse is the authoritative data source. Note that "viewing quantity" and "reserving quantity" are not equivalent; reserving stock requires managing concurrency, uncertain failures, and idempotency.
3. **Create the order:** use a local component if the ordering system owns order data; if a standalone order service owns the data, a network contract is needed. For a network order-creation request, include an idempotency key and a way to query status after a timeout.
4. **Send email:** typically offloaded as a background job or message to an email service so it does not block the order-creation response. Requires retry and duplicate-prevention policies aligned with business rules.

**Self-check question:** If the order-creation endpoint times out after 3 seconds, can the client conclude that the order does not exist? **No.** The server may have persisted the order and lost the response in transit. The client must check status using a request ID/idempotency key before deciding to create it again.

## 8. Takeaways for Integration API Design

Local APIs fit best when components share a process and deployment lifecycle and need frequent, low-overhead communication. Network APIs fit when systems must communicate across deployment boundaries or data ownership lines, requiring clearer contracts around data, security, errors, timeouts, and compatibility.

The right decision is not based solely on single-call speed. Evaluate **responsibility and data boundaries**, **operational cost**, **reliability requirements**, and **how to recover when communication fails**. This forms the foundation for choosing API styles and interaction models in the lessons that follow.
