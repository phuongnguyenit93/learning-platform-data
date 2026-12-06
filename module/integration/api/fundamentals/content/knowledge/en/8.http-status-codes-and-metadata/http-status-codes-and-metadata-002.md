# Distinguishing 200, 201, 202, and 204 by Processing Outcome

## 1. Same 2xx class, different promises

In **INTEGRATION_API_FUNDAMENTALS**, an API is designed as a **communication contract between systems**. When a client calls an API, the HTTP status code is a crucial part of the contract: it tells the caller **what has completed**, **whether a new resource was created**, **whether further tracking is needed**, and **whether to read a response body**.

Four common codes in the success class are **200 OK**, **201 Created**, **202 Accepted**, and **204 No Content**. All four belong to the **2xx** class, but using them interchangeably causes clients to misinterpret results and makes building reliable integration flows difficult.

Start with four questions:

1. **Has the server finished processing the request?** If it was only accepted for later processing, consider **202**.
2. **Did the server create a new resource?** If created successfully, **201** is usually used.
3. **If finished without creating a resource, is there a representation/result to return in the body?** If yes, **200** is usually used.
4. **What if it finished and does not need to return a body?** **204** indicates success with no response content.

| Code | Outcome guaranteed by server at response time | Response body present? | Notable headers/metadata | Typical example |
| --- | --- | --- | --- | --- |
| **200 OK** | Request succeeded; method-appropriate result is available | Usually yes; **HEAD** sends no body | **Content-Type**, **ETag**, **Cache-Control** when appropriate | GET order, update returning the new record |
| **201 Created** | One or more new resources were created | **Optional (may or may not be present)** | **Location** pointing to primary newly created resource URI; **Content-Type** if body present | POST creating an order |
| **202 Accepted** | Request accepted for processing, **completion not yet guaranteed** | May return tracking info | Task tracking URI in body or header, per API contract | Report export request, bulk data import |
| **204 No Content** | Request succeeded and **no response content is returned** | **Must not have a body** | May include **ETag** and related metadata | Successful DELETE, PATCH/PUT not returning the resource |

**Key takeaway:** HTTP codes describe the **request processing outcome**, not merely whether a body exists. For example, **201** is still valid when the server creates a resource without returning JSON; do not switch it to **204** just because the response body is empty.

## 2. How to choose a code based on actual outcome

The following flow suits many HTTP APIs used to create, retrieve, update, and process tasks:

~~~mermaid
flowchart TD
    A["Request is valid and authorized"] --> B{"Operation completed per contract?"}
    B -- "No: accepted for later processing" --> C["202 Accepted"]
    B -- "Completed" --> D{"New resource created?"}
    D -- "Yes" --> E["201 Created"]
    D -- "No" --> F{"Need to return result/representation?"}
    F -- "Yes" --> G["200 OK"]
    F -- "No" --> H["204 No Content"]
~~~

This is a **practical decision tree**, not a rule that replaces the entire HTTP standard. You must also consider the **method**, operation semantics, and specific contract. For example, GET usually returns **200** with a representation, while a successful HEAD returns **200** with **no body**. Codes like **206 Partial Content** or **205 Reset Content** serve distinct semantics outside these four codes.

If the request is invalid, unauthenticated, conflicting, or encounters a server error, choose an appropriate **4xx/5xx** code instead of forcing one of the four above.

## 3. 200 OK — Completed and returning a method-appropriate result

**200 OK** confirms the request succeeded. The body content, when present, depends on the method:

- **GET:** typically returns a representation of the requested resource.
- **POST:** may return the result of an action, calculation, or operation that does not necessarily create a new resource.
- **PUT/PATCH:** may return the representation after updating.
- **HEAD:** carries the same success meaning as GET, except the response **contains no body**.

Example GET of an order:

~~~http
GET /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-742-v4"
Cache-Control: private, max-age=30

{
  "id": "ORD-742",
  "status": "paid",
  "total": 350000
}
~~~

The server provided the current representation of the order. The client reads **Content-Type** to parse the body and can use **ETag** for future conditional retrievals or updates.

Another example is POST to **calculate and return an immediate result** without creating a new resource:

~~~http
POST /v1/shipping/quotes HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"postalCode":"700000","weightKg":2.5}

HTTP/1.1 200 OK
Content-Type: application/json

{"fee":32000,"currency":"VND","estimatedDays":2}
~~~

Because the fee calculation finished and the API returns the result, **200** makes sense. Not every POST must return **201**. The deciding factor is the **actual outcome**, not just the method.

**Note on body:** 200 usually carries a body, but **having a body cannot be used as the definition of 200**. HEAD is a clear exception; a 200 response can also carry zero-length content when semantically appropriate. If the API's intent is to confirm an operation finished and return no response content at all, **204** usually expresses that intent more clearly.

## 4. 201 Created — New resource was created successfully

**201 Created** indicates the request succeeded **and resulted in one or more new resources being created**. This is a stronger commitment than 202: the referenced resource **already exists** at the moment the server returns the response.

Example client creating an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku":"BK-01","quantity":2}]
}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-743
Content-Type: application/json

{
  "id": "ORD-743",
  "status": "new",
  "items": [{"sku":"BK-01","quantity":2}]
}
~~~

The client can store the returned ID and URI to track the order. **Location** is an important header: when present, it identifies the primary created resource; if absent, the primary resource identifier by specification semantics may be the target URI of the request. In resource-creating API design practice, **Location should be returned whenever there is a distinct new URI**, making integration easier for callers.

A **201** response does not require a body. The following example **is still 201**, not 204:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-744
~~~

### 201 is not only for POST

**PUT** sometimes creates a resource at a client-chosen URI. If no resource existed at that URI previously and PUT succeeds in creating it, the server returns **201**:

~~~http
PUT /v1/preferences/CUS-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"emailNotifications":true}

HTTP/1.1 201 Created
Location: /v1/preferences/CUS-81
~~~

Conversely, if PUT successfully **replaces/updates an existing resource**, the response is usually **200** (with representation) or **204** (without returning content). The same method can lead to different codes depending on **whether the resource already existed or was newly created**.

### A common confusion in business systems

Creating an order with status **new**, **pending_payment**, or **awaiting_fulfillment** can still return **201** if **the order record has been created**. Those business states do not mean the HTTP request is still being processed.

Conversely, if the server only placed the **order creation request** into a queue and **has not yet created the order record**, **202** reflects the acceptance state more accurately. Distinguish clearly:

- **Finished creating the order resource** while the order awaits subsequent business steps → **201**.
- **Only accepted the work to create the resource later** → **202**.

## 5. 202 Accepted — Accepted, final outcome not yet determined

**202 Accepted** states that the server received the request for processing, but the work **has not completed** and might not even have started. Afterward, the task may **succeed or fail**. HTTP does not automatically send a follow-up final response for a request that received 202.

Example request to import 50,000 products:

~~~http
POST /v1/product-imports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sourceUri":"s3://imports.example.com/catalog-2026-11.csv"}

HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/IMP-91

{
  "operationId": "IMP-91",
  "state": "queued",
  "statusUrl": "/v1/operations/IMP-91"
}
~~~

This response confirms **the import request was recorded for processing**; it does **not** confirm all products were imported. In this example, the API contract defines **Location** and **statusUrl** pointing to the operation tracking resource. This is a **specific API convention**, not an HTTP standard requirement that every 202 response must include Location.

The client can query:

~~~http
GET /v1/operations/IMP-91 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "running",
  "processed": 12000,
  "total": 50000
}
~~~

Here **GET operation returns 200**, because the **status query command** was processed successfully. The **state: running** field is the status of the **business operation**, not a reason for GET to return 202. The two status layers should not be conflated.

When the operation finishes, the same tracking endpoint can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "succeeded",
  "processed": 50000,
  "failed": 0,
  "resultUrl": "/v1/import-results/IMP-91"
}
~~~

Or when it fails:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "failed",
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "The import source could not be accessed."
  }
}
~~~

**Why can a failed operation state still come with HTTP 200?** Because the **GET /operations/IMP-91** request succeeded in returning the status. The **HTTP status of the read** and the **business status of the job being read** are two separate things. Only if the GET itself encounters an error should the server return an appropriate HTTP error code.

### What should a 202 contract specify?

For an asynchronous API to be usable, clearly specify:

1. **Acceptance criteria:** how far the request is validated before returning 202; which input errors immediately return **400/422/409**.
2. **Tracking method:** status URI, query method, and states such as **queued**, **running**, **succeeded**, **failed**, **cancelled**.
3. **Result retrieval:** result URI, webhook/callback if used, or fields describing the result upon completion.
4. **Durability and lifecycle:** how long operation state persists, how lost/expired tasks are handled, and maximum wait time.
5. **Resend safety:** whether duplicate requests create new tasks, and whether **Idempotency-Key** or a business identifier is used for deduplication.
6. **Polling cadence:** clients should use bounded polling with backoff to avoid unnecessary load.

**202 does not mean “the server will definitely succeed”.** Without a path to track the result, the caller has no reliable way to know whether the work completed or failed.

## 6. 204 No Content — Done and intentionally returning no content

**204 No Content** confirms the server successfully fulfilled the request and **there is no response content**. This is a common choice when the client only needs to know the operation succeeded.

Example updating an order's note:

~~~http
PATCH /v1/orders/ORD-743 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"note":"Deliver during business hours"}

HTTP/1.1 204 No Content
ETag: "order-743-v5"
~~~

The resource was updated and the server sends no JSON back. The **ETag** header, if supported, can inform the client of the post-update representation version.

Example DELETE:

~~~http
DELETE /v1/orders/ORD-743 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

**204 does not mean the server must physically delete the record.** The business contract may use soft delete or hiding; what 204 states with certainty is that **the request succeeded and there is no response content**. If deletion is only queued and not yet completed under the API's semantics, **202** may be more suitable.

### Important technical rules

- A **204 response must not contain a message body**. Do not send empty JSON **{}**, the string **null**, or **{"success":true}** in the body.
- Do not use **Content-Length** to declare body length for 204; per HTTP specifications, a server **must not** send this header in 204.
- **Content-Type: application/json** generally makes no sense when there is no representation to parse; clients should not invoke JSON decoding on a 204 response.
- **204 may still include useful response headers**, such as **ETag** or **Cache-Control**, depending on semantics.

If you want to return status or a representation after an operation, using **200** with a body is clearer. **204** also differs from **205 Reset Content**: 205 instructs the user agent to reset its input view, not merely indicate the absence of content.

## 7. One order system, four different outcomes

Consider a scenario: a sales platform integrates with a warehouse system. Under the same orders API group, each operation has a different completion point.

| Business request | Completion level at response time | Code to use | What does the client do next? |
| --- | --- | --- | --- |
| GET /v1/orders/ORD-742 | Read and have order representation | **200** | Parse JSON; optionally save ETag |
| POST /v1/orders | New order record created | **201** | Save ID/Location; optionally GET order |
| POST /v1/large-order-imports | Bulk import job accepted for later processing | **202** | Track task URI until result is ready |
| PATCH /v1/orders/ORD-742 | Note updated, no need to return order | **204** | Confirm success; do not parse body |

### The same update operation can return 200 or 204

Suppose PATCH supports two modes under the contract:

**Returning the updated representation:**

~~~http
PATCH /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Prefer: return=representation

{"note":"Leave at reception"}

HTTP/1.1 200 OK
Preference-Applied: return=representation
Content-Type: application/json

{"id":"ORD-742","status":"paid","note":"Leave at reception"}
~~~

**Confirming update success only:**

~~~http
PATCH /v1/orders/ORD-742 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Prefer: return=minimal

{"note":"Leave at reception"}

HTTP/1.1 204 No Content
Preference-Applied: return=minimal
~~~

Here **Prefer: return=representation** and **Prefer: return=minimal** are optional mechanisms in HTTP (RFC 7240); both client and server **must support them** if used. An API may also choose one fixed response style. What matters is that **status and body match** and are stably documented for clients to rely on.

### Why not change 201 to 202 just because the order is awaiting delivery?

Separate the two boundaries:

1. **Order creation request:** new record created successfully → **201**.
2. **Delivery workflow:** the order may remain in **waiting_for_pickup** for hours afterward.

An unfinished business workflow does not automatically turn an HTTP request into **202**. Use 202 only when **the specific work the request delegated to the server** is not yet complete under the contract, and the server currently confirms only **acceptance**.

## 8. Combining method and resource state

The method expresses request intent; the status code reports what the server actually accomplished. Therefore, a single fixed 2xx code cannot be assigned to each method.

| Method and scenario | Common code | Explanation |
| --- | --- | --- |
| **GET** fetching available representation | **200** | Read request completed; returns data |
| **HEAD** querying metadata successfully | **200** | Same semantics as GET without returning a body |
| **POST** fee calculation, body-based search, or action returning immediate result | **200** | Completed and returning result; does not necessarily create a resource |
| **POST** creating a new record | **201** | Resource has been created |
| **POST** accepting a job to run later | **202** | Work not yet completed |
| **PUT** to nonexistent URI, creating new resource | **201** | Resource created at specified URI |
| **PUT** updating existing resource, returning representation | **200** | Update completed with body |
| **PUT** updating existing resource, returning no content | **204** | Update completed with no body |
| **PATCH** updating, returning representation | **200** | Client can use the result immediately |
| **PATCH** updating, returning no content | **204** | Client receives success confirmation only |
| **DELETE** deletion completed, no body | **204** | Succeeded, no response content |
| **DELETE** returning result describing the deletion | **200** | Succeeded and returning result representation |
| **DELETE** accepted for asynchronous execution | **202** | Deletion operation not yet completed per contract |

This table lists common cases and **does not replace reviewing HTTP standards, preconditions, errors, and resource characteristics**. For example, a conditional PUT with a failing **If-Match** may receive **412 Precondition Failed**, not 2xx.

## 9. Mistakes that cause integration systems to misinterpret results

### Mistake 1: Returning 200 for every successful response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-743","created":true}
~~~

This response is readable, but if the endpoint actually **created a resource**, **201 + Location** expresses it more clearly and lets clients/gateways recognize creation semantics. Do not treat 200, 201, 202, and 204 as four equivalent data presentation styles.

### Mistake 2: Queuing a job while returning 201 for an uncreated result

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"reportId":null,"state":"queued"}
~~~

If **the report does not exist yet** and the request was only accepted to generate it, **202** is more appropriate. However, if the API genuinely created a **job resource** immediately, 201 can describe creating the job. Pin down the exact resource the endpoint commits to creating, then design state and URI consistently. Do not use 201 in a way that tricks the client into thinking **the final report is ready** when it is not.

### Mistake 3: Returning 202 without letting the client know the final outcome

The client needs a path to learn whether the task **succeeded/failed**. Returning only **{"accepted":true}** without specifying a status URI, webhook, or callback leaves the calling system with no reliable way to complete the workflow.

### Mistake 4: Returning 204 while still sending JSON

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{"success":true}
~~~

This example is **wrong**: 204 prohibits a response body. If you want to send JSON, choose **200** with the corresponding body; if no body is needed, return 204 and omit the JSON.

### Mistake 5: Using 200 to mask an actual error

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"INVALID_QUANTITY"}
~~~

If the request is rejected due to invalid quantity, an appropriate error status is needed, such as **422 Unprocessable Content** per API convention. Returning 200 causes monitoring and HTTP clients to treat the request as successful. Distinguish this from **GET operation info** returning 200 with a body stating the earlier operation **failed**: that GET request itself succeeded.

## 10. Retries, idempotency, and system correctness

Choosing between **201** and **202** directly affects how clients confirm results and handle connection failures.

### When no response is received, do not assume the request failed

Suppose a client sends **POST /orders**, the server creates the order and prepares to return **201**, and the connection drops. The client only observes a timeout. Immediately resending the POST may create **two** orders.

One approach is supporting **Idempotency-Key** per the API's own contract:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: 9d6a1fe2-6c12-4d92-965d-774693ff4d3d

{"customerId":"CUS-81","items":[{"sku":"BK-01","quantity":2}]}
~~~

The server stores the mapping between key and processing result for a published retention window, verifies whether the same key matches the same payload, and prevents duplicates when the client retries. **Idempotency-Key** in this example is a mechanism that both sides must agree upon; it is **not automatically present in every HTTP API**.

For **202** operations, retrying after a lost response can also create **two jobs** if the server lacks deduplication. The API should define how to look up by request ID or idempotency key.

### Practical rules

- **GET** is idempotent by method semantics, yet still subject to timeouts, caching, and rate limits.
- **PUT** is idempotent by method definition; repeating the same operation has the same intended effect on the resource, even though response codes between initial creation (**201**) and subsequent updates (**200/204**) may differ.
- **POST** has no default idempotency guarantee; deduplication mechanisms are required for operations with side effects like creating orders, payments, or queuing tasks.
- **202** is not an instruction to “resend POST to check progress”; the client must use the **status endpoint** or mechanism published by the API.
- **204** confirms success at response time; the client must not wait for extra JSON. If the updated record must be read, send **GET** to the known URI or use a **200** return style per contract.

For transient errors such as **503/504**, retries should be bounded with backoff and jitter; especially for POST, verify the outcome or prevent duplicates before resending. A 2xx status only reflects the portion of the request that reached the described outcome; it does not eliminate the need to design safely for **missing responses**.

## 11. Documenting a clear response contract

An API should document statuses **per operation and per outcome**, rather than writing generically “2xx = success”. Illustrative OpenAPI excerpt:

~~~yaml
paths:
  /v1/orders:
    post:
      summary: Create a new order
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '400':
          description: Invalid request syntax
        '409':
          description: Conflict with existing order state

  /v1/orders/{orderId}:
    patch:
      summary: Update an existing order without returning a body
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '204':
          description: Order updated; no response content
        '404':
          description: Order not found

  /v1/product-imports:
    post:
      summary: Queue a product import
      responses:
        '202':
          description: Import accepted; poll the operation status URL
          content:
            application/json:
              schema:
                type: object
                properties:
                  operationId:
                    type: string
                  statusUrl:
                    type: string
~~~

In formal documentation, add **requestBody**, full schema definitions, authentication, errors, and examples following the OpenAPI standard used by the project. Note: the **204** response defines no **content**, whereas **201** and **202** surface the exact data the client needs to continue the workflow.

### Pre-implementation checklist

1. Is there a clear distinction between **resource creation completed (201)** and **request accepted for processing (202)**?
2. Upon creation, does the client receive the **resource URI/ID** in a clearly specified location?
3. When returning 202, can the client recognize **running**, **succeeded**, **failed**, and retrieve the **final result**?
4. When returning 204, does the server truly **send no body**, and does the client handle empty responses properly?
5. When returning 200, do the body and **schema and Content-Type** match what the contract describes?
6. When a response is lost due to timeout, does the client have a **status-check/deduplication** mechanism before retrying side-effecting operations?

## 12. Scenario exercises

**Scenario A:** Client POSTs to create a customer. The server successfully saves customer **CUS-99** and returns URI **/v1/customers/CUS-99**, without needing to return JSON. Which code should be chosen?

**Scenario B:** Client POSTs to initiate a monthly report. The server only writes the request to a queue; the report may take 10 minutes and may fail. Which code should be chosen? What information must be provided?

**Scenario C:** Client PATCHes to change a display name and the server returns the updated object. Which code should be chosen?

**Scenario D:** Client DELETEs a resource successfully; the API only needs to confirm, returning no body. Which code should be chosen?

**Scenario E:** Client GETs a job's status; the query succeeds and shows **state = failed**. What should the HTTP code of the **GET call** be?

**Answers and rationale:**

- **A — 201 Created:** customer resource has been created; body is optional, URI should be in **Location**.
- **B — 202 Accepted:** work is not finished; must provide a way to track the result, failure states, and instructions for checking progress.
- **C — 200 OK:** update completed and returns representation.
- **D — 204 No Content:** operation completed, intentionally returning no response content.
- **E — 200 OK:** the status GET succeeded; **failed** is the state of the earlier job, expressed in the body.

---

**Takeaway:** Choose **200** when the request succeeded and returns a result per method semantics; **201** when a new resource has been created; **202** when unfinished work was accepted; **204** when completed with no response content. Defining the exact **completion boundary** and clearly specifying **status + headers + body** helps integrating systems share the same contract, handle requests safely, and operate reliably.