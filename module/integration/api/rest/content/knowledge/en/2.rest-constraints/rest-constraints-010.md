# Code-on-Demand as an Optional Constraint

## 1. Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson introduces **code-on-demand**: the ability for a server to supply executable code for a client to download and run, thereby extending client behavior.

Code-on-demand is an optional constraint in REST. An API that does not supply executable code to clients can still comply with REST if it satisfies the remaining constraints. Conversely, loading JavaScript alone is not enough to prove a system complies with REST.

After this lesson, you will be able to:

- Distinguish when a server is sending data versus supplying code for client-side execution.
- Explain what optionality means for REST API design.
- Describe the benefits and trade-offs of downloading code to clients.
- Design a feature enhanced by downloaded code while keeping business validation on the server.
- Make appropriate choices for browser apps, Java clients, and other integrating systems.

## 2. Starting from Two Ways to Supply Capabilities to Clients

An ordering app needs to display an estimated total when the user changes product quantity.

### 2.1. Client Already Has Built-In Logic

A mobile app or Java program ships with pre-installed calculation logic. It calls the API to get product price:

```http
GET /products/P-100 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server returns data:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "P-100",
  "name": "Notebook",
  "unitPrice": 125000,
  "currency": "VND"
}
```

The client uses its existing program to multiply unit price by quantity and format the result. In this interaction, the server provides only product data, not a new calculation program for the client.

### 2.2. Client Downloads Additional Logic from the Server

A browser can load an HTML page and then fetch a referenced JavaScript resource:

```html
<script src="/assets/order-preview.v1.js" defer></script>
```

The server supplies JavaScript code. The browser downloads that code, executes it, and gains behavior to update the estimated total whenever quantity changes.

This is a familiar example of code-on-demand: an execution environment already present in the browser runs code provided by the server.

It does not require waiting for the user to click a separate download button to count as code-on-demand. A browser fetching a script on page load can also exemplify this mechanism.

## 3. What Is Code-on-Demand Really?

### 3.1. Code Transferred to Where It Will Execute

Three parts must be identified:

1. The code provider, such as a server serving a JavaScript resource.
2. A client with a suitable execution environment, such as a browser with a JavaScript runtime.
3. The client executing the downloaded code to add or adjust behavior.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Page and Code Server
    participant A as REST API
    B->>W: GET /order-form
    W-->>B: HTML referencing script resource
    B->>W: GET /assets/order-preview.v1.js
    W-->>B: JavaScript
    Note over B: Execute script, add UI behavior
    B->>A: POST /orders with order data
    Note over A: Validate and process business logic on server
    A-->>B: 201 Created and order representation
```

The page server, code server, and REST API can be separate components. They can also reside in the same deployed application. Code-on-demand does not dictate how many services they must be split into.

### 3.2. Not the Same as Server-Side Code Execution

A Java program on the server can handle requests, read a database, and build responses. If that code runs only on the server, it is not code-on-demand for the client.

Likewise, a server rendering HTML from templates does not mean it sent an executable program to the browser. Inspect what content is sent and how the recipient uses it.

### 3.3. Not Restricted to One Language

JavaScript in browsers is an easily observed practical example. Mechanically, code can take another form if the client has a compatible runtime to execute it.

What decides it is whether the server supplies code to extend client-side behavior, not the language name or file extension. A REST API does not have to return Java source code just because its backend is written in Java.

## 4. Why Is This an Optional Constraint?

### 4.1. REST Does Not Require Every Client to Download Code

The other core REST constraints include client-server, stateless, cache, uniform interface, and layered system. Code-on-demand is designated optional.

Optionality has direct consequences:

- Servers are not required to expose endpoints returning executable client code.
- Clients are not required to support downloading and running API-supplied code.
- A Java program calling an API and processing data alone can still participate in REST interactions.
- Using code-on-demand does not exempt a system from the other REST constraints.

Similarly, the cache constraint does not mean every response must be cached. Understand each constraint accurately rather than turning the list of names into a checklist of features to force-enable.

### 4.2. Optionality Reflects an Architectural Trade-Off

Downloading code lets the server extend client functionality without requiring every capability to be pre-installed. Yet messages then carry programs whose behavior is fully revealed only when executed in a suitable environment.

That reduces **visibility of interactions**, often termed visibility in REST architectural discussions. An intermediary can inspect methods, headers, or content types, but struggles to deduce all behavior that will occur after the client executes arbitrary code.

This is a primary reason code-on-demand is situational rather than mandatory for all REST systems.

Visibility here is not merely whether logs are written. It refers to the ability to understand interaction meaning and effects from observable elements without executing full programs in the client's context.

### 4.3. Optional Does Not Mean Always Avoid

An interactive website can benefit significantly from JavaScript loaded with pages. A business-to-business integration API may only need to exchange data with fixed-logic clients.

The two options address different needs. Do not add code-loading mechanisms merely to make an API seem more complete, and do not remove a useful script solely because REST allows omitting it.

## 5. Distinguishing Data, Configuration, and Executable Code

### 5.1. Data Processed by Existing Programs

For instance, this response provides data and a bound:

```json
{
  "unitPrice": 125000,
  "currency": "VND",
  "maxQuantity": 10
}
```

The client uses existing logic to read fields and update the screen. Changing `maxQuantity` does not mean the server supplied new code.

### 5.2. Configuration Can Select Built-In Behavior

Another response may toggle capabilities already implemented in the client:

```json
{
  "showPricePreview": true,
  "layout": "COMPACT"
}
```

If the client already knows these options and only enables or disables pre-existing branches, that is configuration control in this scenario. Do not label every piece of data influencing behavior as code-on-demand.

### 5.3. Inspect How Content Is Interpreted

A program could also be embedded inside a JSON string or custom description language. If the client interprets and executes that content as a program, wrapping it in JSON does not make it ordinary business data.

Therefore, you cannot judge solely by `Content-Type: application/json` or a `.js` extension. Examine whether the payload supplies executable instructions to the client or merely inputs to an existing algorithm.

| Scenario | Classification in Example |
|---|---|
| Client receives product list and renders with pre-installed UI logic | Data transfer |
| Client receives flag enabling an already-implemented feature | Configuration transfer |
| Browser downloads script and runs it to add behavior | Code-on-demand |
| Server runs Java logic and returns only JSON result | Server-side processing |
| Server returns string containing a program and client executes it | Code-delivery mechanism; evaluate by actual runtime behavior |

## 6. Example: Downloading Code to Preview Estimated Total

### 6.1. Scope of the Example

A website wants to update an estimated total immediately when the user changes quantity. The server supplies a script supporting the UI; the server still decides valid prices and the official total when creating the order.

This example computes only unit price times quantity, excluding shipping, taxes, or discounts. Monetary amounts are represented as integer Vietnamese dong within this scope.

### 6.2. HTML Referencing Supporting Code

```html
<section>
  <label for="quantity">Quantity</label>
  <input id="quantity" type="number" min="1" step="1" value="2">

  <p>
    Estimated total:
    <output id="price-preview" data-unit-price="125000">
      Will be calculated when confirming order
    </output>
  </p>

  <p>Official total is determined by the server when creating the order.</p>
</section>

<script src="/assets/order-preview.v1.js" defer></script>
```

In this example, HTML and script agree on element IDs and the `data-unit-price` attribute. That is a contract between document and UI code that must remain compatible across changes.

### 6.3. Server Returns JavaScript

```http
GET /assets/order-preview.v1.js HTTP/1.1
Host: shop.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=3600

const quantityInput = document.querySelector("#quantity");
const previewOutput = document.querySelector("#price-preview");
const unitPriceVnd = Number(previewOutput.dataset.unitPrice);

const moneyFormat = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
  maximumFractionDigits: 0
});

function updatePreview() {
  const quantity = Number(quantityInput.value);
  const total = unitPriceVnd * quantity;

  if (!Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0 ||
      !Number.isSafeInteger(quantity) || quantity <= 0 ||
      !Number.isSafeInteger(total)) {
    previewOutput.textContent = "Unable to estimate total yet.";
    return;
  }

  previewOutput.textContent = moneyFormat.format(total);
}

quantityInput.addEventListener("input", updatePreview);
updatePreview();
```

The code targets the specific HTML structure above and assumes both elements exist when the script runs. The `defer` attribute on the external script ensures execution after document parsing, fitting element access.

`Content-Type: text/javascript` declares the code content type. The cache directive allows reusing this public script resource for the stated period. Having the right media type does not replace the client's decision on whether to load and execute the resource.

The script uses `textContent` to display plain text output. It never needs to turn API data strings into executable code.

### 6.4. Client Still Submits Ordering Intent

When placing the order, the application's request sender submits:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

The illustrative script only adds preview behavior; it does not implement the whole order-submission flow. Submission must be designed in the application per the API contract.

The server checks product, quantity, ordering permissions, and applicable price. It then creates the order and returns accepted data:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/ord_8421

{
  "id": "ord_8421",
  "status": "PENDING",
  "totalAmount": 250000,
  "currency": "VND"
}
```

If prices changed, the official outcome may differ from the previewed number. The system needs a way to notify or ask for re-confirmation per sales rules; a preview script does not solve that by itself.

## 7. Benefits and Trade-Offs

### 7.1. Benefits

| Benefit | Manifestation in Example |
|---|---|
| Extends client capability | Browser gains reactive response when quantity changes |
| Fast interactive feedback | Can preview totals without sending a request on every keystroke |
| Distributes behavior via downloadable resources | Server serves script version matching the page |
| Reduces need to pre-bundle every feature | Client uses shared runtime to execute delivered code |

Reducing request count does not automatically mean faster in every case. Downloading, parsing, and executing code also carry costs. Evaluate against resource size, devices, and real features.

### 7.2. Trade-Offs

| Trade-Off | Design Consequence |
|---|---|
| Reduced visibility | Harder to deduce full behavior just by observing messages carrying code |
| Runtime dependency | Code may fail to run across all clients or environments |
| Coupling between code and document | Updated scripts may require different HTML structures or data |
| Download and execution cost | Weak devices or slow networks may feel noticeable impact |
| Expanded trust boundary | Code origin influences application behavior on the client |

Thus, a feature suited for browsers is not automatically suited for Java API clients, background jobs, or partner integrations.

## 8. Responsibility Boundaries Still Must Hold

### 8.1. Server-Delivered Code Still Runs in the Client Environment

Being published by the server does not make client-computed results authoritative. Users can edit HTML data, block scripts, modify running JavaScript, or invoke HTTP directly from another tool.

The server must still enforce critical checks:

- Valid products and quantities.
- Caller authorization for the operation.
- Prices, fees, and totals computed per rules at processing time.
- Valid resource state transitions protected against concurrent updates where needed.

This remains the server's business responsibility whether or not clients download helper scripts.

### 8.2. Optionality at the REST Level Differs from a Product Requirement

A specific website may require JavaScript to function. That does not contradict code-on-demand being optional in the REST architectural style.

The two statements address different levels:

- REST does not force every system to adopt code-on-demand.
- A product that chooses code-on-demand may depend on downloaded code for certain features.

If non-script clients must be supported, design corresponding interaction paths. Do not assume every feature automatically has a fallback merely because this constraint is optional.

### 8.3. Downloading Code Does Not Replace the API Contract

A website may update its preview script, while older mobile apps or partner systems still call the API with pre-compiled code. URI contracts, HTTP methods, status codes, and payloads still require compatibility management.

Do not move a mandatory business rule solely into a script and expect every caller to pick it up. The server must enforce rules across all callers.

## 9. Caching, Versioning, and Code Origin

### 9.1. Code Is Also a Resource with Representations

A script resource can be fetched over HTTP and carry metadata such as `Content-Type`, `Cache-Control`, or validators when properly designed. It can be served through a CDN rather than from the same process as the business API.

This shows code-on-demand works alongside caching and layered systems. Still, serving scripts does not prove the overall design meets all REST constraints.

### 9.2. Caching Creates Versioning Coordination Needs

Suppose a client holds an older script in cache while the server deploys new HTML with changed element names. The cached script may fail to locate elements or misread data.

One management approach is publishing a new resource URI when content changes, such as:

```text
HTML version A -> /assets/order-preview.v1.js
HTML version B -> /assets/order-preview.v2.js
```

Versioned filenames here are an implementation convention, not mandatory REST syntax. Other strategies work as long as cache lifetimes and compatibility are reasoned together.

If adopting immutable content per versioned URI, honor that commitment strictly. Silently swapping contents under a long-cached URI can leave different clients running inconsistent behavior.

### 9.3. Publishing Code Is a Trust-Boundary Decision

Downloaded code can interact with whatever data and capabilities the runtime exposes. Therefore, code origin and release pipelines belong to application security design, not merely convenient static file paths.

For browser applications, script-source controls and integrity mechanisms can support the design when applied properly. They do not automatically make arbitrary downloaded code trustworthy.

Never turn a user-supplied or third-party text field into executable code just to claim code-on-demand. Client extensibility needs an explicitly bounded scope and trusted origin.

## 10. Applying in Java/Spring and Integration Clients

### 10.1. Java Backends Are Not Required to Serve Executable Code

A Java/Spring application can expose data resources via a REST API, while Java clients use pre-deployed logic to read and process that data.

Example order DTO:

```java
import java.math.BigDecimal;

record OrderResponse(
        String id,
        String status,
        BigDecimal totalAmount,
        String currency
) {}
```

The client receives JSON and maps it to an appropriate type. Reading this data does not mean the client downloads a new Java class from the server to run.

The `record` definitions only model data; they do not provide authentication, HTTP conversion, or business checks.

### 10.2. Dividing Responsibilities in a System Using Scripts

| Component | Responsibility |
|---|---|
| HTML & script resources | Supply page structure and designed interactive behavior |
| Browser client | Download and execute code within environment capabilities and policies |
| HTTP controller or adapter | Receive business requests, validate input shape, map responses |
| Services & business logic | Enforce rules, permissions, and authoritative data |
| Persistence layer | Read/write resources per consistency requirements |
| Java integration client | Call API contract with deployed code; does not execute website scripts |

Java/Spring may serve static assets too or serve only the API. Where script assets live is a deployment architecture choice, not a requirement of code-on-demand.

### 10.3. Do Not Invent Execution Mechanisms for Clients That Do Not Need Them

A Java service calling the ordering API typically only needs to fetch data, check HTTP results, and run its defined integration flow. It does not need to download and execute code from responses to prove REST compliance.

If a real product requirement calls for loading programs or plugins, design that capability's contract, sandboxed runtime, permissions, and lifecycle explicitly. The fact that REST permits code-on-demand does not supply a complete plugin-platform design.

## 11. Common Misconceptions

| Statement | Appropriate Understanding |
|---|---|
| "Without JavaScript, an API isn't RESTful" | Code-on-demand is optional; evaluate the other constraints |
| "Having JavaScript makes the whole system RESTful" | Downloading code reflects one mechanism, not every constraint |
| "Every JSON response is code-on-demand" | JSON is usually data; check whether clients execute its content as a program |
| "Server-side code is also code-on-demand for clients" | Requires delivering code to and executing it on the client in that interaction |
| "If the server wrote the script, client results are 100% trustworthy" | Client results still require server validation per contract and domain rules |
| "Optional means everything must still work if scripts fail" | Graceful fallback without scripts is a product requirement to design explicitly |
| "Updating scripts removes the need for API versioning" | Other clients still depend on the existing API contract |

## 12. Practice Exercises

### 12.1. Identifying the Mechanism

Classify the following scenarios:

1. A Java client receives order JSON and displays it with pre-compiled logic.
2. A browser receives HTML, downloads a JavaScript file, and runs it to add list filtering.
3. A server runs a fee-calculation program and returns only the final JSON result.
4. A client receives `showDiscount: true` and toggles an already-implemented component.
5. A client receives a program description and feeds it into an execution runtime to add behavior.

Hints:

| Scenario | Explanation |
|---|---|
| 1 | Data transfer; no new code downloaded to run |
| 2 | Browser example of code-on-demand |
| 3 | Server-side processing, not delivering code to clients |
| 4 | Configuration selecting built-in behavior under stated assumptions |
| 5 | Mechanism delivering content for program execution; inspect concrete runtime and contract |

### 12.2. Designing a Discount Preview Feature

A website downloads a script to estimate discounts. Mobile apps and integration partners do not use this script. A developer proposes removing server-side discount validation because "the script was provided by the server."

Answer:

1. Which part of the system demonstrates code-on-demand?
2. Why must the API not trust discount results from clients?
3. What data must non-script clients send to perform the same business operation?
4. What results must the server return so all clients know the accepted price?

One solution is having clients send products, quantities, and proposed discount codes. The server checks code eligibility, expiration, applicability rules, and order data; then returns line breakdowns and official total per contract. The script only assists previewing and must clearly label preview limits.

### 12.3. Deciding Whether to Use It

For a new feature, identify target clients, available runtimes, interactive benefits, and version-coordination costs. If clients already have sufficient logic and only need data, the API can keep exchanging data representations. When downloaded code provides clear value, design it alongside contracts and each side's responsibilities.

Code-on-demand enables extending client-side behavior. Its optionality allows REST to serve both systems using downloaded code and systems relying strictly on fixed-logic clients, while authoritative business decisions remain enforced on the server per API design.
