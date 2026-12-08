# Endpoint Structure, HTTP Methods, Query Parameters, and JSON Bodies

## 1. REST API as the Gateway to Elasticsearch

Elasticsearch provides an **HTTP REST API** for applications to create indices, write documents, read data, search, aggregate, and perform certain administrative tasks. An API call consists of: an **HTTP method**, an **endpoint (URL/path)**, **query parameters** if needed, **request headers**, and a **request body** if the endpoint accepts one. The response returns an **HTTP status**, **headers**, and usually a **JSON response body**.

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, mastering API syntax is the foundation for practicing indexing, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, security, backups, and connecting from Java or Spring Data Elasticsearch. This lesson focuses on **how to design, send, and read an Elasticsearch HTTP request**, without yet going deep into optimizing each type of query.

Objectives after this lesson:

- Distinguish the **API path** from the **query string** and **JSON body**.
- Choose the right GET, HEAD, PUT, POST, or DELETE method for common operations.
- Understand endpoints with path parameters such as index names and document IDs, as well as endpoints starting with an underscore.
- Read the JSON bodies for indexing, update, and search operations, and understand how NDJSON differs in the Bulk API.
- Recognize HTTP status codes and response data to handle errors properly in Java programs.

## 2. Anatomy of an HTTP Request

Consider a search command:

~~~http
POST /products/_search?pretty=true HTTP/1.1
Host: es.example.com
Authorization: ApiKey <API_KEY>
Content-Type: application/json
Accept: application/json

{
  "query": {
    "match": {
      "name": "bluetooth"
    }
  },
  "size": 5
}
~~~

Reading the components from the outside in:

| Component | Example | Function |
|---|---|---|
| Scheme | https | Connection protocol; use HTTPS to protect data and credentials |
| Host/port | es.example.com:443 | Elasticsearch endpoint address; port depends on deployment |
| HTTP method | POST | Specifies the operation on a resource or API |
| Endpoint path | /products/_search | Searches within the *products* index |
| Query parameter | pretty=true | Requests more readable JSON response formatting |
| Header | Authorization: ApiKey … | Authenticates the request; the key's permissions determine allowed actions |
| Header | Content-Type: application/json | Indicates the data type sent in the body |
| JSON body | query, size | Describes the search logic and desired number of results |

In self-managed environments, Elasticsearch typically uses the default HTTP port **9200** when not placed behind a reverse proxy or load balancer. For managed services, use the exact **HTTPS endpoint provided by the service**; do not assume port 9200 always needs to be specified. Examples throughout this lesson use the **ES_URL** environment variable containing the base URL without a trailing slash.

General form:

~~~text
METHOD {scheme}://{host}:{port}/{resource-path}?param1=value1&param2=value2
Headers

Request body (if any)
~~~

Not every request has all components. For example, a GET to read a document usually needs no body, whereas a PUT to create an index typically has a JSON body describing configuration.

### 2.1. Endpoint Path and Path Parameters

Some typical endpoints:

| Endpoint | Main task | Example |
|---|---|---|
| / | Connection info and cluster version | GET / |
| /_cluster/health | Check cluster health | GET /_cluster/health |
| /_cat/indices | Human-readable list of indices for operators | GET /_cat/indices?v |
| /{index} | Create, view, or delete an index depending on the HTTP method | PUT /products |
| /{index}/_mapping | View or update mappings per supported API | GET /products/_mapping |
| /{index}/_doc/{id} | Write, read, check existence, or delete a document | GET /products/_doc/101 |
| /{index}/_doc | Create a document with an Elasticsearch-generated ID | POST /products/_doc |
| /{index}/_update/{id} | Partially update a document | POST /products/_update/101 |
| /{index}/_search | Query documents | POST /products/_search |
| /_search | Search within the API's default scope and access permissions | POST /_search |
| /_bulk | Perform multiple write operations in one request | POST /_bulk |

A **path parameter** is a segment in the path replaced by an actual value: **{index}** is an index name or alias appropriate for the endpoint; **{id}** is a document ID. For example:

~~~text
/products/_doc/101
  |        |   |
  |        |   +-- document ID = 101
  |        +------ _doc operation
  +--------------- index = products
~~~

Segments starting with **_** such as **_search**, **_mapping**, and **_doc** usually denote special Elasticsearch APIs or resources. Application-chosen index names must follow Elasticsearch naming rules; lowercase and business-meaningful names are typically used, such as *products*, *orders-v1*, *application-logs*.

When inserting dynamic index names or IDs into a path, properly **URL-encode** special characters. Do not concatenate unvalidated user input directly into URLs or allow users to arbitrarily specify administrative indices.

### 2.2. Document Endpoints and Search Endpoints Are Different

- **/{index}/_doc/{id}** targets **a single document with a specific ID**. This is not a content-based search.
- **/{index}/_search** targets **a set of documents** and usually accepts Query DSL in the JSON body. This API can filter, rank, paginate, and compute aggregations.
- **/{index}/_mapping** operates on the **index structure**; it is not meant to return documents matching a query.

A common mistake is sending JSON Query DSL to a document retrieval path, or sending a JSON document to a search path. Elasticsearch cannot infer intent if the path/method is wrong.

## 3. Meaning of HTTP Methods

| Method | When used in Elasticsearch | Example |
|---|---|---|
| GET | Read a resource or retrieve info; some search APIs also accept GET | GET /products/_doc/101 |
| HEAD | Check existence/availability via HTTP status without a response body | HEAD /products |
| PUT | Place resource content at a specified identifier, e.g., create an index or write a document with an ID | PUT /products/_doc/101 |
| POST | Invoke operations such as search, update, bulk, or creating a document with an auto-generated ID | POST /products/_search |
| DELETE | Delete an index or document according to the endpoint and permissions | DELETE /products/_doc/101 |

Elasticsearch **does not use HTTP PATCH as a standard interface for partial document updates**. Instead, use **POST /{index}/_update/{id}** with a JSON body containing a *doc* field or an API-supported update script.

### 3.1. PUT and POST Are Not Arbitrarily Interchangeable

To write a document with an application-decided ID:

~~~http
PUT /products/_doc/101
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth",
  "price": 1290000
}
~~~

To have Elasticsearch generate an ID:

~~~http
POST /products/_doc
Content-Type: application/json

{
  "name": "Loa Bluetooth",
  "price": 890000
}
~~~

If **PUT /products/_doc/101** is called again with a new document, Elasticsearch performs an index operation on the same ID, creating a new version of the content (replacing the stored document content). This is not a single-field update. For partial updates:

~~~http
POST /products/_update/101
Content-Type: application/json

{
  "doc": {
    "price": 1190000
  }
}
~~~

The *doc* field contains only the values to update; other fields of the document are preserved according to Update API semantics. The Update API may return an error if the document does not exist and the request does not specify an appropriate upsert behavior.

Regarding **idempotency**, PUT with the same ID and same content aims to produce the same document state, though calling it again can still create a new write/version. POST creating a document with an auto-generated ID is generally not idempotent: calling it twice can create two documents. Therefore, retries must consider the endpoint and data duplication consequences rather than inferring solely from the method name.

### 3.2. DELETE Requires the Right Scope

The following two requests have very different impacts:

~~~http
DELETE /products/_doc/101
~~~

Deletes a single document with ID 101.

~~~http
DELETE /products
~~~

Deletes **the entire products index** along with its data. Application accounts should be granted restricted permissions to avoid accidentally deleting indices, especially when building administrative endpoints or automation.

## 4. Query Parameters: Options on the URL

Query parameters appear after **?**, with multiple key-value pairs joined by **&**. Values must be URL-encoded when containing spaces or special characters. Parameters affect the behavior of **that specific request**, not all subsequent requests.

~~~text
PUT /products/_doc/101?refresh=wait_for&pretty=true
                             |                |
                             |                +-- readable JSON response
                             +------------------- wait for searchability after write
~~~

Some useful parameters:

| Parameter | Example | Meaning / note |
|---|---|---|
| pretty | ?pretty=true | Formats JSON for easier reading during debugging; increases response size |
| human | ?human=true | Represents certain metrics in human-readable form when supported by the API |
| filter_path | ?filter_path=took,hits.hits._source | Returns only specific parts of the response; this is response filtering, **not an authorization mechanism** |
| refresh | ?refresh=wait_for | For write APIs supporting this parameter, waits for a refresh so changes become searchable |
| routing | ?routing=customer-42 | Specifies the routing value in custom routing models; must be consistent across writes and queries |
| if_seq_no, if_primary_term | ?if_seq_no=7&if_primary_term=2 | Optimistic concurrency conditions for supported APIs |
| q | ?q=name:bluetooth | Quick query-string search syntax on the Search API; limited for complex business queries |
| from, size | ?from=0&size=10 | One way to request pagination on the Search API; usually placed in the JSON body for easier management alongside Query DSL |

**Scope note:** not every parameter applies to every endpoint. For example, *refresh* is an option on certain write requests, not a general parameter for a GET document read. Consult the specific API signature when using a less common parameter.

### 4.1. How Do Query Parameters and the JSON Body Differ?

Consider two parts of this request:

~~~http
POST /products/_search?pretty=true
Content-Type: application/json

{
  "query": {
    "term": { "brand": "Acme" }
  },
  "size": 10
}
~~~

- **pretty=true** governs how Elasticsearch **formats the response**.
- **query** and **size** in the JSON body describe the **data to find** and number of results.
- **brand** and **Acme** are part of the business query, not HTTP query parameters.

Some APIs allow expressing the same option in either the URL or the body. Choose **one consistent place**, avoiding sending two conflicting values and guessing precedence between them.

### 4.2. `refresh` and Near Real-Time Behavior

Elasticsearch uses a **near real-time search** mechanism. A successfully written document does not necessarily appear instantaneously in search results because index refreshes occur on their own schedule.

- **Omitting refresh**: uses normal refresh behavior, suitable for most write pipelines.
- **refresh=wait_for**: waits for a refresh that makes changes eligible to be visible in search; useful for labs or controlled read-after-write requirements.
- **refresh=true**: forces an immediate refresh of the relevant shards, which can degrade performance if overused.

Therefore, do not add **refresh=true** by default to every production write just to avoid visibility latency. Balance throughput, latency, and business requirements.

## 5. JSON Request Body: Content Sent to the Server

The JSON body describes data or instructions for the API. When sending JSON, set the headers:

~~~http
Content-Type: application/json
Accept: application/json
~~~

JSON has basic types: **object**, **array**, **string**, **number**, **boolean**, and **null**. Fields in JSON can be Elasticsearch configuration (such as *mappings*, *query*) or business fields (*name*, *price*).

### 5.1. Index Creation Body: Configuration and Mapping

~~~http
PUT /products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name":      { "type": "text" },
      "brand":     { "type": "keyword" },
      "price":     { "type": "long" },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Here, *mappings.properties* declares fields and data types for **documents in the index**. For example, *name* is of type `text` for full-text search, *brand* is of type `keyword` for exact filtering/aggregations, *price* is of type `long` for integer currency amounts, and *created_at* is of type `date`. Do not use type *text* and expect exact grouping like *keyword* without proper design.

### 5.2. Indexing Body: Business Document

~~~http
PUT /products/_doc/101
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chong on",
  "brand": "Acme",
  "price": 1290000,
  "available": true,
  "created_at": "2026-11-29T08:00:00Z"
}
~~~

The entire body is the **document content**. Fields do not need to be wrapped inside a *doc* object when using the Index API. Elasticsearch automatically attaches metadata such as *_index*, *_id*, and *_version* in the response; do not stuff these metadata fields into your business JSON.

### 5.3. Search Body: Query DSL and Result Control

~~~http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "bluetooth" } }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  },
  "from": 0,
  "size": 5,
  "_source": ["name", "brand", "price"],
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": { "field": "brand", "size": 10 }
    }
  }
}
~~~

Distinguish the field groups:

| JSON field | Role |
|---|---|
| query | Selects documents matching the query |
| bool.must | Query clauses that generally participate in relevance score calculation |
| bool.filter | Filter conditions that do not contribute to relevance score; suitable for boolean, keyword, and range |
| match | Full-text search that analyzes content depending on mapping/analyzer |
| term | Matches exact term values; suitable for keyword, boolean, and exact fields |
| from, size | Retrieves a page of results; check deep pagination limits before implementing |
| _source | Specifies which source fields to return in results; not a security rule |
| sort | Sorts results; when sorting by price, order is no longer purely by score |
| aggs | Computes aggregations over the query's document set |

A syntactically valid JSON body does not imply a **semantically** valid query. For instance, a *brand* field of type *text* may not work for *terms aggregation* as desired; verify the mapping. For Vietnamese full-text search, analyzer choice directly affects tokens and relevance scores, which is covered in depth in other lessons.

### 5.4. Common JSON Syntax Errors

**Wrong:** trailing comma after an element, single quotes instead of double quotes, or writing a boolean as a string:

~~~json
{
  "available": "true",
  "price": 1290000,
}
~~~

**Right:**

~~~json
{
  "available": true,
  "price": 1290000
}
~~~

In standard JSON, field names and strings must use double quotes. JSON does not allow comments or trailing commas. Field data types must match the mapping; the string **"true"** may be coerced by some processing paths, but you should not rely on implicit conversion.

### 5.5. An Important Exception: The Bulk API Uses NDJSON

The **Bulk API** accepts multiple operations in a single request, but its body uses **NDJSON** (each line is a JSON object), not one large JSON object or a JSON array.

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products","_id":"201"}}
{"name":"Ban phim co","brand":"Acme","price":780000,"available":true}
{"index":{"_index":"products","_id":"202"}}
{"name":"Chuot khong day","brand":"Acme","price":350000,"available":true}
~~~

Each *index* action line has a document line immediately following it. The body **must end with a newline character**; preserve newlines when sending, for example by using **curl --data-binary**. Some other actions, such as *delete*, do not have a following document line. The Bulk API typically returns HTTP 200 when the overall request is processed, even though individual items can still fail; you must inspect the **errors** field and each element in **items** in the response.

## 6. Full Hands-On Practice with `curl`

The examples below use **Bash and curl** syntax; PowerShell users can adjust environment variable assignment, quoting, and curl commands for their shell. Perform these on a test environment or an index without important data.

Prepare an **HTTPS endpoint** and an **API key** authorized to operate on the lab index:

~~~bash
export ES_URL="https://your-es-endpoint.example.com"
export ES_API_KEY="your-api-key"
~~~

Do not put real API key values into documentation, Git commits, logs, or public discussions. The commands use **--show-error** to make connection errors visible and **-i** if you need to inspect HTTP status/headers.

### Step 1: Verify the Endpoint

~~~bash
curl -i --silent --show-error \
  --request GET "$ES_URL/" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Accept: application/json"
~~~

With an appropriately authorized account, the basic info endpoint can return metadata about Elasticsearch and its version. Specific accessibility depends on security policies and service type; do not conclude that search APIs are broken just because the root endpoint is restricted.

### Step 2: Create an Index and Mapping

~~~bash
curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "name":      { "type": "text" },
        "brand":     { "type": "keyword" },
        "price":     { "type": "long" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

A successful result typically includes **acknowledged: true**. If the index already exists, Elasticsearch may return an error instead of overwriting the mapping; rename the lab index or delete it in a deliberate operation after checking the data.

### Step 3: Write Two Documents with Explicit IDs

~~~bash
curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products/_doc/101?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1290000,
    "available": true
  }'

curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products/_doc/102?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Loa di dong Bluetooth",
    "brand": "Wave",
    "price": 890000,
    "available": true
  }'
~~~

If the ID is new, the response usually has HTTP **201 Created** and *result: created*; if overwriting an existing ID, the response usually has HTTP **200 OK** and *result: updated*. Also inspect *_index*, *_id*, *_version*, *_seq_no*, and *_primary_term* to identify the document and metadata for safe conditional writes.

### Step 4: Read a Document Exactly by ID

~~~bash
curl -i --silent --show-error \
  --request GET "$ES_URL/lab_rest_api_products/_doc/101" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Example response structure (metadata values are illustrative only):

~~~json
{
  "_index": "lab_rest_api_products",
  "_id": "101",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1290000,
    "available": true
  }
}
~~~

- **_source** contains the stored business data.
- **found** confirms whether the document was found.
- **_seq_no** and **_primary_term** are metadata used for optimistic concurrency; do not guess these values in update requests.

If you only need to know whether an index exists, you can use **HEAD /lab_rest_api_products** and check the HTTP status code; HEAD returns no body.

### Step 5: Search Using POST + JSON Body

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_search?pretty=true" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "name": "Bluetooth" } }
        ],
        "filter": [
          { "term": { "available": true } }
        ]
      }
    },
    "size": 5,
    "sort": [
      { "price": "asc" }
    ],
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand", "size": 10 }
      }
    }
  }'
~~~

With the two documents in the lab, two hits and an aggregation counting by brand are expected; hit order is by **ascending price** (Wave before Acme). A search response typically has this structure:

~~~json
{
  "took": 3,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": { "value": 2, "relation": "eq" },
    "hits": [
      {
        "_index": "lab_rest_api_products",
        "_id": "102",
        "_source": {
          "name": "Loa di dong Bluetooth",
          "brand": "Wave",
          "price": 890000,
          "available": true
        },
        "sort": [890000]
      },
      {
        "_index": "lab_rest_api_products",
        "_id": "101",
        "_source": {
          "name": "Tai nghe Bluetooth chong on",
          "brand": "Acme",
          "price": 1290000,
          "available": true
        },
        "sort": [1290000]
      }
    ]
  },
  "aggregations": {
    "by_brand": {
      "buckets": [
        { "key": "Acme", "doc_count": 1 },
        { "key": "Wave", "doc_count": 1 }
      ]
    }
  }
}
~~~

This is an **illustration with some metadata omitted**; *took* duration, total shard count, bucket order on ties, IDs, and version/environment-dependent fields may differ. Do not write programs that depend on specific numeric values from examples.

### Step 6: Partially Update and Read Back

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_update/101?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "doc": {
      "price": 1190000
    }
  }'

curl -i --silent --show-error \
  --request GET "$ES_URL/lab_rest_api_products/_doc/101" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Verify that *price* changed to **1190000**, while *name*, *brand*, and *available* remain intact. This demonstrates the difference between the **Update API with `doc`** and the **Index API**, which writes the entire JSON document.

### Step 7: Test a URL with `filter_path`

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "size": 2
  }'
~~~

The response is shorter because **filter_path** selects only certain returned fields. The query is still executed normally. Do not use `filter_path` to prevent data exposure: the system still needs index/field read permissions configured according to policy, restricting the data the application is allowed to access.

### Step 8: Clean Up Lab Data

~~~bash
curl -i --silent --show-error \
  --request DELETE "$ES_URL/lab_rest_api_products" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Only run this command if **lab_rest_api_products** is truly a test index you created and you no longer need its data. DELETE at the index level deletes the entire index, not just the two documents.

## 7. Reading HTTP Responses and Classifying Errors

In a real application, you must not inspect only the JSON body while ignoring the **HTTP status**. Common codes:

| HTTP status | Common interpretation | Appropriate handling |
|---|---|---|
| 200 OK | API succeeded, e.g., search or update | Parse JSON; still check partial error info if the API provides it |
| 201 Created | New document created successfully | Store required ID/metadata |
| 400 Bad Request | Invalid JSON, Query DSL, mapping, or parameter | Read *error.type* and *error.reason*; fix the request |
| 401 Unauthorized | Missing or invalid authentication | Check API key/credentials and HTTPS |
| 403 Forbidden | Authenticated but insufficient permissions | Check roles, privileges, and network/security policy |
| 404 Not Found | Index/document/endpoint does not exist in context | Distinguish missing document from wrong path |
| 409 Conflict | Write condition, ID/version, or concurrent update conflict | Read cause, reload state, then decide on retry |
| 429 Too Many Requests | Overloaded or request/resource rate limited | Retry with bounded backoff; reduce sending rate |
| 500/503 | Server error or service unavailable | Log with context, investigate, retry cautiously if safe |

**Not all 404 responses represent the same error**. For example, **GET /products/_doc/missing** may return data indicating *found: false*, whereas **POST /wrong-index/_search** may return a JSON *error* for a non-existent index.

Example error structure:

~~~json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [missing-index]"
  },
  "status": 404
}
~~~

In practice, *error* can contain additional fields such as *root_cause*, *caused_by*, or environment details. Client code should use **status + error type + controlled request metadata** to classify errors; do not write logic matching exact English *reason* strings.

Note three easily overlooked cases:

1. **Search succeeds with HTTP 200** yet you still need to check *timed_out* and *_shards.failed* to detect timeouts or shard-level errors if the API allows partial results.
2. **Bulk returns HTTP 200** yet *errors: true* means **one or more items failed**; every item must be inspected.
3. **Retrying write operations** can cause side effects if the request is not idempotent. Use an ID strategy, result verification, and appropriate backoff on timeouts/429s.

## 8. From `curl` to Java / Spring Data Elasticsearch

Any client must send the right **HTTP method + endpoint + headers + body**. A Java 17 example using the standard HTTP Client makes those components explicit:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public class ElasticsearchRestDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = Objects.requireNonNull(System.getenv("ES_URL"));
        String apiKey = Objects.requireNonNull(System.getenv("ES_API_KEY"));

        String requestBody = """
            {
              "query": {
                "match": {
                  "name": "Bluetooth"
                }
              },
              "size": 3
            }
            """;

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(endpoint + "/lab_rest_api_products/_search"))
            .timeout(Duration.ofSeconds(10))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                requestBody, StandardCharsets.UTF_8))
            .build();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        if (status >= 200 && status < 300) {
            System.out.println(response.body());
        } else {
            System.err.println("Elasticsearch status=" + status);
            // Parse error code and log safe information in a real application.
        }
    }
}
~~~

In production implementations, use the **Elasticsearch Java API Client** or appropriate **Spring Data Elasticsearch** integrations for request serialization, response parsing, data-type mapping, and connection management. However, these libraries still invoke Elasticsearch APIs semantically: path, mapping, permission, and invalid query errors still need to be handled.

The example above illustrates raw syntax for learning; production code should manage reusable clients, connection timeouts, retry/backoff, response classification, and JSON parsing via an appropriate library. Spring Data Elasticsearch and Java client versions must be compatible with the Elasticsearch instance being connected to.

## 9. Safety and Implementation Principles

- **Always prefer HTTPS**, store API keys in a secret manager or secure environment configuration, and restrict permissions by index and action.
- Do not put secrets, tokens, personal data, or queries containing sensitive data in URLs if URLs may be stored in proxy/access logs. Bodies can also be logged if logging is misconfigured.
- Avoid letting browser frontends call Elasticsearch directly with write/delete permissions; place an application API as a control layer for authentication, input validation, query limits, and rate limiting.
- For dynamic queries, validate allowed index names, maximum *size*, filter types, sort fields, pagination, and aggregation resources to reduce the risk of overly expensive queries.
- Use **GET/HEAD** for simple reads; use **POST with a JSON body** for complex queries to avoid GET-with-body support issues across HTTP clients/proxies.
- Do not enable **pretty=true** by default in high-volume data flows; limit payloads by selecting only necessary fields.
- Set timeouts and handle connection failures; avoid infinite retries, especially with POST creating auto-generated IDs.
- Read both **status** and **body**. If Elasticsearch returns a mapping/Query DSL error, do not try to fix it merely by increasing timeouts.

## 10. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| GET always reads only a single document | GET is also used for cluster, mapping, and some search APIs |
| POST is only used to create documents | POST is also used for search, partial updates, bulk, and many action APIs |
| Having the right URL makes the request valid | Method, permissions, headers, query parameters, and JSON body must all be appropriate |
| Every parameter can be passed to every endpoint | Each API defines its own supported parameters |
| A search JSON body is like a document JSON body | Search uses Query DSL and result options; indexing uses document data |
| Elasticsearch supports PATCH like typical CRUD REST APIs | Partial updates usually use POST /{index}/_update/{id} |
| Once written, search sees it immediately | Document searchability is governed by refresh |
| HTTP 200 means every sub-operation succeeded | Bulk can fail per item; search can contain partial error info |
| `filter_path` hides fields so it improves security | `filter_path` only filters the response; it does not replace authorization |
| If an endpoint works via `curl`, the Java client will always work | You still need proper URL, TLS, authentication, JSON serialization, timeouts, and API compatibility |

## 11. Self-Check Exercises

1. Given the URL **/catalog/_doc/abc123?refresh=wait_for**, identify the path parameters, API endpoint, and query parameter; why is this request better suited for PUT than POST with auto-generated IDs?
2. An application needs to search for products containing “bluetooth”, filter *available=true*, return 10 results, and count by *brand*. Determine the HTTP method, endpoint, required headers, and JSON body structure.
3. Why is using **POST /catalog/_search** with a JSON body generally easier to maintain than a long query string when business logic involves many filters and aggregations?
4. When receiving HTTP 200 from **POST /_bulk**, which additional fields must you check to verify that all documents were actually written successfully?
5. A **PUT /catalog/_doc/12** write succeeds, yet an immediate search fails to find the document. What mechanism explains this behavior? Describe how to verify it in a lab environment.
6. Distinguish **DELETE /catalog/_doc/12** from **DELETE /catalog**. How would you restrict API key permissions to reduce risk?
7. A request returns HTTP 409 when using **if_seq_no** and **if_primary_term**. What does that tell you about the state of the document since it was last read?
8. Write a Java/Spring example that sends a request with **Content-Type: application/json** to **/{index}/_search**, handling at least 2xx, 400, 401/403, and 429 responses.

**Key takeaway:** the path selects the resource or API, the HTTP method determines the action, query parameters adjust the request, the JSON body carries the document or query logic, and the HTTP status and response body report the actual outcome. Understanding these five parts clearly helps you read Elasticsearch documentation, test APIs with `curl`, and integrate Java/Spring Data Elasticsearch in a controlled manner.
