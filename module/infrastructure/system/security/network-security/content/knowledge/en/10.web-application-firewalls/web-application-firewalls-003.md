# SQL Injection Detection in Web Application Firewalls (WAF)

**SQL injection (SQLi)** is a risk that occurs when externally controlled data is inserted into an SQL statement in a way that causes the database management system to interpret part of that data as **query syntax**. Consequences can include unauthorized data access, data modification or deletion, business check bypass, or system availability impact. **SQL injection detection** in a **Web Application Firewall (WAF)** focuses on recognizing potential SQLi indicators in HTTP/HTTPS traffic before they reach the application and executing actions aligned with policy.

In the **SECURITY_NETWORK_SECURITY** module, a WAF is an application-protection layer within a network defense architecture alongside segmentation, firewalls, VPNs, IDS/IPS, DNS, traffic monitoring, and access management. A WAF can contribute to detecting and blocking requests with SQLi indicators, but **it does not replace secure source code, parameterized queries, and least-privilege database permissions**.

This lesson explains how to analyze the root cause of the risk, understand a WAF detection pipeline, interpret alert logs and scores, control detection errors, test within authorized scope, and handle real-world incidents.

## 1. Understanding SQL Injection Before Detection

A web application typically receives input via query strings, forms, JSON, cookies, HTTP headers, or other API streams. The server uses these values to search, filter, log in, or update records in a database.

Business example: a user accesses an order list by **customer_id**. If the program concatenates the input string directly into an SQL statement, the boundary between **data** and **code** can break down.

### 1.1. Unsafe Code Pattern

```java
// Illustrative DESIGN FLAW; do not use in applications.
String sql = "SELECT id, total FROM orders WHERE customer_id = "
        + request.getParameter("customer_id");
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

If client-supplied values are concatenated into SQL without forcing them to remain data, the program can construct a statement with a different meaning than the author intended. The root problem lies in **how the query is constructed**, not in which characters appear in the request.

### 1.2. Safe Handling Pattern: Prepared Statements

```java
// Defensive example for a simple query.
String sql = "SELECT id, total FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Process results per the authenticated user's permissions.
        }
    }
}
```

The **?** placeholder acts as a data parameter, separating the value from SQL structure. **customerId** should be type-converted/validated beforehand, and the query must still scope data to the authorized identity. If the application needs dynamic table names, column names, or sort directions, **SQL identifiers/syntax** cannot always be passed as bind parameters; select them from a **fixed allowlist** defined by business logic.

**Prepared statements + application authorization checks + least-privilege DB accounts** directly address many primary causes of SQLi. A WAF serves as an additional layer to reduce suspicious requests reaching the application and enhance visibility.

## 2. What Does a WAF See?

A WAF protecting an HTTP/HTTPS application may sit at a CDN/edge, reverse proxy, API gateway, or application layer depending on deployment. The WAF must see the request in an analyzable form; for HTTPS, an effective enforcement point typically must terminate TLS or be integrated where valid decrypted HTTP data is available.

```mermaid
flowchart LR
    Client["Browser / API client"]
    Edge["CDN / WAF / reverse proxy"]
    App["Web / API application"]
    DB[("Database")]
    Log["WAF logs / SIEM"]
    AppLog["App / DB audit logs"]
    Client -->|"HTTPS request"| Edge
    Edge -->|"Allowed request"| App
    App -->|"Parameterized query"| DB
    Edge -. "Rule match, action" .-> Log
    App -. "Trace, error" .-> AppLog
    DB -. "Audit, query metadata" .-> AppLog
```

A WAF sitting in front of an application can typically observe:

| Request Component | Example Data | Significance for Detection |
| --- | --- | --- |
| HTTP method and path | `GET /orders`, `POST /search` | Identifies endpoint, function, request type |
| Query parameter | `customer_id=123` | Inspects for suspicious syntax indicators, checks expected type |
| Form field | Login form, search filters | Analyzes values that may reach queries |
| JSON/XML body | API query attributes | Requires parsers understanding structure, encoding, and content limits |
| Cookie/header | Session, routing values, custom headers | Potential source of data passed into SQL by app; often holds sensitive data |
| HTTP response | Status, size, some content if WAF inspects responses | Aids correlating errors or outcomes; not always enabled |
| Source and context | Verified IP, route, user/role if integrated | Distinguishes expected behavior from suspicious requests |

**A WAF does not inherently see the actual SQL statement** sent by the application to the DB. Requests may be transformed across multiple layers, or queries may originate from background jobs or previously stored data. Conversely, not every SQL-like string in an HTTP request is used to build SQL.

### 2.1. Conditions for Accurate Observation

- The WAF must lie on the endpoint's **actual traffic path**; if the origin accepts direct traffic bypassing the WAF, part of the traffic falls outside inspection scope.
- TLS termination and origin connection policies must be properly configured; avoid assuming encrypted HTTPS content can be read without decryption.
- The WAF must support the **Content-Type** and formats used by the application; JSON, multipart, GraphQL, XML, and forms parse differently.
- Body size limits, timeouts, and streaming/upload behavior must be clearly known. “No alerts seen” when a body is only partially processed **does not prove the request is safe**.
- Multiple proxy hops can alter source IPs, headers, paths, or encoding; configure trusted proxy lists and preserve consistent correlation IDs.

## 3. SQLi Indicators a WAF Can Detect

Several ways of categorizing SQLi behaviors are useful for detection design:

| Signal Group | Core Idea | Defensive Observation Focus |
| --- | --- | --- |
| **Suspicious SQL syntax patterns** | Input contains keywords, operators, or structural sequences commonly tied to queries | Token- and field-context-based signatures/rules |
| **Boolean-based behavior** | Application response changes under anomalous logical conditions | Related request sequences and response diffs during testing/investigation |
| **Error-based indicators** | Application returns DB or parser error messages | Response logs, app errors, and DB error codes; avoid leaking stack traces to clients |
| **Time-based indicators** | Certain requests produce noticeable response latency differences | Latency telemetry, correlation, ruling out normal system load |
| **Union/query-shape manipulation** | Input shows signs of attempting to alter data retrieval structure | Parser signatures and endpoint path logs |
| **Second-order SQLi** | Data stored earlier only causes harm when used in a subsequent query | Code review, database auditing, controlling all SQL construction points; WAF may miss initial request |
| **Blind SQLi** | Application returns no direct error data but exhibits differential responses | Interaction sequence recognition, rate/behavior, and application telemetry |
| **Schema-violating input** | Field expected to be numeric contains invalid structure or anomalous length | API gateway/application schema validation, per-endpoint rules |

These categories are **analytical concepts**, not a guarantee that a WAF can recognize every attack. For example, increased response time can also stem from database locks, cache misses, or network congestion. An SQL error message might result from a legitimate programming bug rather than adversarial activity.

### 3.1. Keyword Pattern Matching Is Not Enough

A training application might let users enter text like “Learn SELECT and JOIN statements” in a description box. The string contains SQL command names yet **does not prove SQLi**, and blocking every request containing the keyword **SELECT** will cause severe false positives.

Signals carry higher value when combined:

- Which field contains the string? **order_id** expecting a number differs from **lesson_text** potentially containing SQL examples.
- Which endpoint receives the request? Search API, comment form, reporting endpoint, or product query?
- Does an anomalous structure align with how data typically enters the DB?
- Is it an isolated request or a sequence tied to the same session/source?
- Does the server return HTTP errors, slow down abnormally, or respond normally?
- Does the WAF have the right body parser and active rule set?

The goal of detection is **distinguishing potentially harmful intent from legitimate data in context**, not merely counting keywords.

## 4. The WAF Detection Pipeline

A WAF generally executes steps similar to the following:

```mermaid
flowchart TD
    A["HTTP request received at WAF"]
    B["Check limits, format, and metadata"]
    C["Parse query, form, JSON, XML, cookie, header"]
    D["Normalize representations per rules"]
    E["Apply signatures / parser / schema / behavior"]
    F{"Do signals exceed\ndetection policy?"}
    G["Allow or monitor"]
    H["Block / challenge / log\nor configured action"]
    I["WAF event and correlation ID"]
    A --> B --> C --> D --> E --> F
    F -- No --> G --> I
    F -- Yes --> H --> I
```

This pipeline is a logical diagram only; the ordering of parsers, rate limits, bot detection, managed rules, custom rules, and actions varies across platforms.

### 4.1. Parsing and Canonicalization

The same application value can arrive via different representations: URL encoding, JSON escaping, multiple proxy hops, or repeated transformations. If the WAF and application interpret data **differently**, the detector may misjudge it. Thus, a WAF requires canonicalization/normalization aligned with the parser the real application uses.

However, **more normalization is not always better**. Over-decoding or over-transforming data can alter the meaning of legitimate input and cause false positives. Rules must be tested on real traffic, especially with Unicode, empty values, international characters, and rich-text fields.

Aspects to verify:

| Scenario | Defensive Question |
| --- | --- |
| Multiple query parameters with the same name | Do the WAF and framework select the first value, last value, or a list? |
| Nested JSON content | Does the WAF parse deeply enough into the fields used by the application? |
| Multipart form upload | Do rules inspect only filenames, text fields, or permitted content parts? |
| `Content-Type` differs from actual body | How does the parser handle the request; does it reject invalid inputs? |
| Very large or streamed data | Are there body inspection thresholds and defined overflow behavior? |
| Escape/Unicode variants | Do normalization results align with the application and filters? |

There is no need to author rules attempting to guess every conceivable representation. The durable solution is **standard-compliant parsers, schema validation, and parameterized queries in the application**, paired with verifying appropriate WAF detection on a representative test dataset.

### 4.2. Signature-Based Detection

**Signature-based detection** matches requests against suspicious patterns, optionally combining keywords, operators, structures, data locations, and defined transformations. Its strengths are straightforward inspection of specific indicators and rapid response to known patterns; its weaknesses are false positives on applications handling technical text and blind spots for representations outside rule coverage.

For operations, track:

1. **Rule ID** and signature set version.
2. **HTTP variables** inspected: query arguments, body fields, headers, or cookies.
3. **Transformations** applied and normalized values.
4. **Action** executed: alert, log, block, challenge, or score only.
5. **Frequency and confidence** of matches in endpoint context.
6. **Legitimate impact**: whether valid users/apps are wrongly blocked.

### 4.3. Behavioral and Anomaly Detection

**Behavioral/anomaly detection** looks further at indicators over time or across request sets, such as abnormal traffic volume to an endpoint, spikes in server errors, repeated probing patterns, or response size shifts. Some platforms employ statistical models or machine learning; application context differences and lack of representative training data can skew results.

Do not assume **anomaly = attack**. A buggy client rollout can generate high rates of schema-invalid requests or retries. Correlate application logs, releases, peak hours, DB health, and independent signals.

## 5. Rule-Based Detection and Anomaly Scoring

Many WAFs support direct blocking on a high-confidence match, or **accumulating anomaly points** across multiple rules before deciding.

Example of a request triggering indicators:

| Hypothetical Rule | Signal Description | Illustrative Score |
| --- | --- | ---: |
| WAF-SQL-101 | Type-invalid input in ID field with anomalous structure | 3 |
| WAF-SQL-202 | Query syntax pattern inappropriate for the HTTP field context | 4 |
| WAF-SQL-303 | Endpoint generating related DB error pattern, confirmed via telemetry | 3 |
| **Total** | If all rules match the same request | **10** |

Suppose the illustrative policy defines **score of 5 or above → block**. A request matching WAF-SQL-101 alone might only be logged, whereas matching WAF-SQL-202 as well crosses the threshold. This is a **simulated example**, not the default scoring table or threshold of any specific product.

**OWASP Core Rule Set (CRS)** is a widely used detection rule set for compatible WAF engines such as ModSecurity and related implementations. CRS uses multiple rule groups, including SQLi detection groups and an anomaly scoring mechanism. Variable names, processing phases, thresholds, and actual behaviors must be checked against the **deployed CRS/WAF version**. Do not copy IDs or thresholds from another version's documentation assuming they always apply.

### 5.1. Tuning Thresholds and Paranoia Levels

In CRS deployments, the **paranoia level** (PL) controls sensitivity and enabled rule groups; higher levels generally expand inspection coverage while increasing false positives and operational overhead. The **anomaly threshold** determines the score required to block when anomaly scoring is active.

These two parameters serve distinct purposes:

- **PL**: selects inspection scope/sensitivity.
- **Threshold**: decides what accumulated detection score suffices to enforce an action.

Changing either parameter shifts both detection effectiveness and false-block rates. Measure against legitimate application request sets, test in staging, and roll out incrementally. Never raise PL or lower thresholds globally simply to satisfy an unassessed “maximum security” mandate.

### 5.2. Schema-Based Custom Rules

On a **GET /orders/{id}** endpoint, the `id` parameter accepts only an identifier with a defined format. Rather than enumerating every possible SQL construct, a rule or API schema validator can require:

- `id` matches the published numeric type or identifier pattern.
- Maximum length conforms to API documentation.
- Only HTTP methods supported by the application.
- `Content-Type` and request structure obey the contract.

**Schema validation** typically yields cleaner signals than generic signatures for tightly formatted fields. However, it does not replace prepared statements; nor should overly rigid validation be imposed on fields genuinely allowing search expressions or free-form text.

## 6. HTTP Surfaces to Consider for SQLi Detection

Not all input arrives in the query string. The table below helps plan coverage:

| Surface | Path in Application | Verification Points |
| --- | --- | --- |
| **Query string** | Filters, pagination, search | Field names, types, lengths, URL normalization |
| **application/x-www-form-urlencoded** | Login, registration, search forms | Form parser, repeated keys, international characters |
| **application/json** | REST APIs and backend services | Nested objects, arrays, field paths, parser limits |
| **multipart/form-data** | Uploads with text metadata | Which text fields and metadata does the WAF read? |
| **XML/SOAP** | Legacy integration services | XML parsing, namespaces, parsing limits |
| **GraphQL** | Schema-driven queries and mutations | Argument/variable fields, persisted queries, resolver auth |
| **HTTP header/cookie** | Tracking, routing, application state | Are any fields used by the backend as query inputs? |
| **WebSocket and upgraded streams** | Real-time applications | Does the WAF inspect messages after protocol upgrade? |
| **HTTP/2 and HTTP/3** | Multiple requests/streams with distinct transport characteristics | Does the platform support corresponding parsers and logging? |

On some platforms, the WAF fully inspects only the **initial HTTP request** rather than decoding every message inside an upgraded WebSocket. If the application receives query inputs over that protocol, protect it via backend validation and other defense layers.

### 6.1. APIs Do Not Always Resemble Web Pages

APIs carry JSON, structured data, user tokens, or GraphQL variables. Generic detectors can hit false positives if bodies contain SQL like **code snippets used in lessons**, or false negatives if endpoints use uncommon schemas that the WAF fails to parse properly.

A sound API defense design combines:

1. Architecturally well-placed WAF at the ingress.
2. OpenAPI/JSON Schema/GraphQL schema validation where applicable.
3. Authentication and authorization checks on every resource/action.
4. Limits on size, depth, and data types.
5. Parameterized queries and allowlist mapping for field/sort names.
6. Appropriate logging of request IDs, WAF decisions, and DB/application errors.

## 7. Distinguishing SQLi from Other Risks

SQLi occurs at the **application data → SQL statement boundary**. Other risk categories look similar superficially yet demand distinct defenses:

| Risk | Context | Distinguishing Factor |
| --- | --- | --- |
| **SQL injection** | Data alters SQL structure or semantics | Unsafely constructed SQL query |
| **NoSQL injection** | Queries to non-traditional-SQL databases | Different query syntax/types; requires corresponding validation and safe APIs |
| **OS command injection** | Input alters operating system commands | Targets shell/process rather than SQL parser |
| **XSS** | Attacker-controlled content executes in a browser | HTML/DOM/JavaScript context |
| **SSRF** | Server is tricked into requesting unintended URLs/resources | Backend network access boundary |
| **Path traversal** | File paths resolve outside intended scope | Filesystem canonicalization rules |
| **Broken Access Control** | User reads/modifies unauthorized resources | Can occur even with completely safe SQL queries |

A WAF may provide rules for many of the above categories. Nevertheless, an event labeled “SQLi” **does not by itself prove DB data was accessed without authorization**. Incident conclusions must incorporate application/DB logs, account privileges, query results, and signs of data tampering.

## 8. False Positives: Wrongly Blocking Legitimate Traffic

**False positives** happen when a WAF flags or blocks a legitimate request as SQLi. This is prominent in applications with documentation inputs, source-code search, technical support, reporting, or SQL learning content.

Legitimate values might include:

- Articles teaching **SELECT**, **JOIN**, **WHERE**.
- Descriptions containing single quotes and punctuation.
- Product or author names with special characters.
- JSON payloads containing mathematical symbols or programming syntax.
- Documentation searches using query terminology.

### 8.1. Workflow for Handling Suspected False Positives

```mermaid
flowchart TD
    A["User reports error / WAF alert"]
    B["Record request ID, URL, rule ID,\ntimestamp, action"]
    C["Verify request belongs to legitimate flow"]
    D{"Evidence of attack\nor policy violation?"}
    E["Keep block, investigate,\nand respond to incident"]
    F["Identify over-broadly matched\nfield/endpoint"]
    G["Apply narrow exclusion,\nparser/schema, or rule fix"]
    H["Test legitimate traffic\nand defensive SQLi suite"]
    I["Monitor post-deploy,\nset owner and review schedule"]
    A --> B --> C --> D
    D -- Yes --> E
    D -- No --> F --> G --> H --> I
```

**Exclusions must be as narrow as possible**: only a specific parameter, route, method, or rule group when justified. Never disable the entire SQLi protection group or blindly allowlist a customer's IP just to accommodate one legitimate text field.

When applying an exclusion, verify:

- Does the excluded field **genuinely never enter unsafe SQL**? Have code review or data-flow review confirmed this?
- Some rules may also detect issues on other routes; what scope does the change affect?
- Can fixing schema/input handling in the application be safer than skipping inspection?
- Are there regression test cases for both valid and suspicious requests after the change?
- Who owns the exception and when must it be reviewed?

### 8.2. False Negatives: Missing Indicators

**False negatives** occur when malicious traffic goes undetected or rules fail to observe the relevant data. Causes may relate to:

- Endpoints bypassing the WAF via direct origin or alternative internal routes.
- Bodies exceeding inspection limits or using formats unsupported by the parser.
- Application data built/passed through multiple steps without shared WAF context.
- Outdated signatures, incomplete configurations, or overly broad rule exclusions.
- SQLi arising from previously stored data or non-HTTP flows.
- Classification methods lacking coverage for a specialized business format.

**Zero alerts does not prove zero SQLi.** Combine source code audits, authorized DAST/SAST, application/DB logging, integration testing, and data modeling.

## 9. Logging: From WAF Alerts to Explainable Evidence

A useful SQLi detection log must show what was observed and how rules handled it.

| Field | Purpose |
| --- | --- |
| **Event time, timezone** | Correlate with client, app, DB, and SIEM |
| **Request/transaction ID** | Trace a single request across proxy, WAF, and backend |
| **Source context** | Trusted source IP, ASN/geo if needed, verified identity/session |
| **Host, method, path** | Identify route and API |
| **Matched variable** | Query argument, JSON field, cookie, or header |
| **Rule ID / rule set version** | Explain why it was flagged |
| **Score / severity / confidence** | Rule or engine assessment level |
| **Action / status** | Log-only, allow, block, challenge, HTTP response |
| **Body parsing status** | Whether sufficient content was inspected |
| **Origin response / app trace** | Correlate backend outcome where available |
| **Exception identifier** | Identify which exception was applied |

Example **hypothetical and redacted** JSON log:

```json
{
  "event_time": "2026-11-28T02:15:32Z",
  "request_id": "req-demo-013",
  "asset": "api.example.net",
  "method": "GET",
  "path": "/orders",
  "client_ip": "198.51.100.24",
  "matched_variable": "ARGS:order_id",
  "matched_data": "[redacted]",
  "rule_id": "WAF-SQL-202",
  "rule_set_version": "example-2026-11",
  "category": "sqli",
  "anomaly_score": 7,
  "configured_threshold": 5,
  "action": "block",
  "response_status": 403,
  "body_inspection": "complete",
  "notes": "Numbers, rules, and scores are illustrative only"
}
```

**198.51.100.24** belongs to the documentation address block. Rule names, thresholds, and JSON fields only illustrate record structure; they are not the schema or defaults of a specific WAF.

### 9.1. What Do Logs Prove and Not Prove?

The log above proves **the WAF flagged the request and enforced a block per recorded policy** if the log source is trustworthy and consistent. It is **not sufficient** to prove the client is an attacker, the application has an SQLi vulnerability, or the DB was accessed.

Conversely, an HTTP **403** seen by a user **does not inherently** come from the WAF: reverse proxies, applications, authorization middleware, or CDNs can also return 403. Correlate **request ID**, timestamp, rule/action, and downstream logs to confirm.

If the WAF is in *detect-only* mode, requests may still reach the origin despite matching SQLi rules. Reports must clearly separate **detected**, **blocked**, **allowed**, **challenged**, and **bypassed**.

### 9.2. Protecting Data When Logging

Query strings, JSON bodies, cookies, Authorization headers, and URLs can contain usernames, tokens, passwords, or personal data. Enabling full request logging for WAF investigations can inadvertently create a second store of sensitive data.

Principles:

- Record **rule ID, field name, request ID, action, and investigation metadata** before storing full payloads.
- When raw requests are needed, use access-controlled, time-bounded storage under formal investigation workflows.
- Mask/redact cookies, tokens, passwords, identification numbers, and sensitive data per policy.
- Synchronize clocks, protect integrity, and ensure WAF/app/DB logs can be correlated.
- Never paste raw secrets into tickets/chats merely to prove a rule match.

## 10. Layered Analysis of SQLi Alerts

A WAF detection event should be investigated as a **hypothesis**, not automatically treated as a successful exploit.

### 10.1. Questions at the WAF Layer

1. Which asset and endpoint received the request?
2. Did the request traverse all intended rules or only a subset?
3. Which field matched, and was the body fully parsed?
4. What were the rule ID, CRS/managed rule version, and transformations?
5. What was the actual action: block, log-only, or challenge?
6. Did any exception, allowlist, or higher-priority rule affect the outcome?
7. Is the source reliable per the proxy diagram? IP headers can be client-forged if the proxy chain is misconfigured.

### 10.2. Questions at the Application Layer

- Does that route actually use the input in a database query?
- Are **prepared statements/bind parameters** used across all branches, including reporting, analytics, and updates?
- Are dynamic field/sort/filter names mapped via an allowlist?
- Are there SQL error logs, exceptions, or unusual output changes?
- Does resource authorization verify user permissions before querying?
- Does the application legitimately accept SQL text for business functionality?

### 10.3. Questions at the Database Layer

- What privileges does the application DB account hold, and is least privilege enforced?
- Are there anomalous queries, syntax errors, spikes in read volume, or out-of-baseline writes?
- Were schemas/tables/privileges modified or unexpected data accessed?
- Can the request ID be linked to a query trace/transaction? If not, improve telemetry.

Only with evidence across the relevant layers should you conclude an attempt impacted the DB. A request blocked early by the WAF may **never reach the application**; the absence of an application log for that request can be expected, though log coverage and path design still merit verification.

## 11. Controlled Testing of SQLi Detection

The **purpose of testing** is evaluating detection and protection of your own application while minimizing false positives on valid data. Define scope upfront: staging/lab environment, domains, endpoints, test accounts, time window, rate limits, and recovery plan.

Build a **labeled test dataset** covering:

1. **Normal valid requests:** numeric IDs, standard filters, product searches.
2. **Valid requests prone to false positives:** SQL tutorial text, sentences with single quotes, code strings in forms.
3. **Schema-invalid requests:** overly long IDs, wrong types, or malformed bodies.
4. **Lab-approved SQLi test patterns:** use safe application test suites, minimal payloads, and synthetic data; never target real databases.
5. **Parser edge cases:** nested JSON, empty fields, valid/invalid content types, bodies near inspection limits.
6. **Path verification:** public endpoint requests must traverse the WAF; the origin must not accept unauthorized paths.
7. **Operational failure tests:** delayed log forwarding, rule updates, bad exceptions, detect-only mode, and failover.

### 11.1. Acceptance Matrix

| Test ID | Context | Expected Result | Evidence |
| --- | --- | --- | --- |
| **T01** | `GET /orders?order_id=123` | Allow; application processes normally | WAF pass log, app request ID |
| **T02** | `POST /notes` with legitimate SQL-teaching content | Allow; do not block merely for SQL command words | HTTP success, no WAF block |
| **T03** | Schema-invalid ID | Rejected at schema validator/app or appropriate rule | 4xx with clear reason, no leaked DB errors |
| **T04** | Defensive SQLi test suite in staging | Records expected rule and action per defined policy | WAF rule/score/action and client outcome |
| **T05** | Request hitting body inspection limit | Handled per published policy, never silently bypassed | Body inspection status and action |
| **T06** | Public request probing direct origin path | Restricted per architecture | Network/edge logs, access result |
| **T07** | Enable narrow exception for text field | Valid requests pass; defensive SQLi tests remain effective | Regression suite, rule diff |
| **T08** | Toggle detect-only ↔ block in lab | Action reflects accurately, never confusing detected with blocked | Policy version, log, client response |

### 11.2. Detection Evaluation Metrics

Use the basic definitions:

- **True positive (TP):** request in the SQLi test set that is detected.
- **False positive (FP):** legitimate request flagged as SQLi.
- **False negative (FN):** SQLi request not detected.
- **True negative (TN):** legitimate request not flagged.

From these:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

**Precision** reflects the reliability of issued alerts. **Recall** reflects coverage over the labeled test set. **False Positive Rate** shows the share of valid requests flagged in the test set. These measurements **depend heavily on the representativeness of the test set** and are not an “absolute security percentage” of the system.

For WAFs running anomaly scoring, you can vary thresholds and compare precision/recall, while simultaneously measuring:

- **False block rate** on legitimate requests in real traffic.
- **Performance impact**: latency, CPU, throughput, and body parsing overhead.
- **Explainability**: are rule IDs and context sufficient for analysts?
- **Coverage gaps**: which endpoints bypass the WAF or remain unparsed?
- **Operational cost**: alert triage volume and false-positive resolution time.

A configuration achieving high recall in the lab yet misblocking customer registration forms may be unfit for production.

## 12. Example Enterprise Detection Rollout

Suppose an e-commerce platform has:

- **shop.example.net**: customer storefront.
- **api.example.net**: REST API for mobile clients.
- **admin.example.net**: internal admin accessed via VPN.
- Backend application connecting to PostgreSQL with a restricted-privilege account.

Goal: detect SQLi on APIs accepting **product_id**, **search_text**, and **sort_by**.

### 12.1. Designing Protection at the Source

- **product_id** must match expected type and value bounds.
- **search_text** is free-form text; SQL keywords must be allowed when used as content.
- **sort_by** must be chosen from an application-defined fixed list (e.g., `price`, `newest`, `rating`), never interpolating raw user expressions into `ORDER BY`.
- Every query with user values must be parameterized.
- The PostgreSQL account holds only functional permissions, never DB admin privileges for the web service.

### 12.2. WAF Configuration and Observability

- Place the WAF at the edge of **shop** and **api**, while restricting the origin to approved paths.
- Enable appropriate SQLi managed rules, deploying new rules requiring evaluation in **log/monitor** mode first.
- Enforce schema validation for **product_id** and **sort_by**.
- Do not add a blanket exception for **search_text** after one false positive; verify safe backend handling first, then tune only the exact rule/field needed.
- Ship WAF events with request IDs to SIEM; have the application log trace IDs and DB errors without exposing secrets.
- Alert when spikes in SQLi events correlate with anomalous 5xx responses, rising query times, or unapproved policy changes.

### 12.3. Acceptance Criteria to Prove

1. Valid product retrieval and search requests continue to succeed.
2. Text inputs containing SQL examples are not unreasonably blocked.
3. Staging SQLi tests record the expected rule ID, action, and request ID per policy.
4. When enforcement blocks, requests are stopped before the backend per deployment architecture.
5. Backend has no string-concatenated queries from untrusted inputs in the relevant code paths.
6. Monitoring receives WAF and app logs promptly, including during rule updates/failovers.
7. After every exception, regression tests confirm rules still protect sensitive endpoints.

## 13. Real-World Incident Scenarios

### 13.1. Case A: WAF Wrongly Blocks Legitimate SQL Documentation

**Symptom:** users submit articles containing SQL command examples and receive HTTP 403.

**Evidence:** request ID matches a WAF event; an SQLi rule matched on **article_body**; the user is authorized to author articles, and the server logged no request because the WAF blocked it.

**Assessment:** likely a false positive since SQL content is valid business data. Still verify that the backend passes article data into a prepared statement and never reuses it as SQL code later.

**Action:** narrow the rule or add an exclusion for the exact field/endpoint, re-test the defensive SQLi suite, and record ticket/owner/review date. Never disable SQLi protection site-wide.

### 13.2. Case B: Rule Logs Detection While Backend Still Receives Requests

**Symptom:** SIEM shows numerous SQLi alerts, yet the web server still records corresponding requests and returns 200.

**Evidence:** WAF log shows `action=log-only`; the policy is running in **detection mode**, not blocking. Requests reach the backend per configuration.

**Conclusion:** detected, not blocked. Never report “attacks were prevented by the WAF” based solely on alerts; assess whether the application safely handled the requests and whether blocking should be enabled after testing.

### 13.3. Case C: WAF Blocks Spike After Rule Set Upgrade

**Symptom:** legitimate product queries start returning 403 after a managed rule set upgrade.

**Evidence:** rule version changed; alerts cluster on the search endpoint and a new rule ID; user complaints spike in the same window; DB/app remain healthy.

**Action:** inspect match details, false-positive rates, and sanitized sample requests; apply a narrow temporary adjustment via rollback procedures, test defensive SQLi cases, then roll forward in a controlled manner. Do not overlook the possibility that real malicious traffic rose simultaneously.

### 13.4. Case D: No WAF Alerts While App Reports DB Errors

**Symptom:** app logs show SQL syntax errors while the WAF records no SQLi events in the same window.

**Possibilities:** query construction bug in code, stored data mishandled, unparsed body, request arriving via another path, or missing rule coverage.

**Investigation:** trace request/trace ID, data flow to DB, body parser settings, rule mode, origin paths, and actual queries. **Do not jump to concluding the WAF was bypassed** before verifying root cause. Fix source code immediately if unsafe SQL string concatenation exists.

## 14. Multi-Phase Deployment of WAF SQLi Detection

### Phase 1 — Inventory and Boundary Mapping

List domains, applications/APIs, origin paths, methods, `Content-Type`s, sensitive data, owners, and legitimate flows. Identify which routes query DBs, which input fields exist, and existing app protections (prepared statements, schema validation, authz).

### Phase 2 — Enable Logging and Baseline

Enable SQLi rules in observation mode with proper logging; summarize routes, rule IDs, request types, and initial false positives. Ensure request IDs propagate across WAF, reverse proxy, and application. Limit raw payload logging per policy.

### Phase 3 — Testing and Tuning

Create a labeled test suite covering FP-prone valid traffic, varied API formats, and lab SQLi tests. Choose appropriate sensitivity/thresholds, then configure narrow rule adjustments/exclusions with documented rationale and owners.

### Phase 4 — Controlled Blocking

Transition validated policies to block mode for target assets/routes; roll out by group or canary where supported. Monitor HTTP errors, business conversions, support tickets, latency, and related WAF events.

### Phase 5 — Monitoring, Updates, and Recovery

Define who may alter rules, exception review cadence, rollback procedures, and managed rule/signature updates. Monitor API/schema changes, app releases, and network architecture shifts that could let traffic bypass the WAF.

**An SQLi finding is not closed just because the WAF blocked one request.** If application code still contains unsafe concatenated SQL, developers must fix the root cause, add regression tests, and review DB privileges.

## 15. Limitations of WAF SQLi Detection and Complementary Layers

| Limitation | Cause | Supporting Layer |
| --- | --- | --- |
| Cannot guarantee catching all SQLi | Finite signatures/heuristics, diverse app logic | Prepared statements, code review, SAST/DAST, DB audit |
| Cannot see internal queries | WAF sits at HTTP edge, misses background jobs/queues | Backend query controls, database permissions |
| Incomplete HTTPS or body visibility | TLS placement, parser/size limits, upgraded protocols | Proper WAF placement, config checks, server-side validation |
| False positives on valid text | Patterns collide with business data | Context-aware tuning, schema validation, regression tests |
| False negatives on stored data | SQLi triggers when stored data is reused later | Data-flow review, consistent query safety everywhere |
| Does not replace authorization | Safe SQL can still read unauthorized data | RBAC/ABAC, resource ownership checks |
| Does not protect DB from all paths | Other services with DB access, compromised accounts | Network segmentation, IAM, rotation, DB least privilege |
| Lost protection if origin is public | Requests bypass WAF directly | Origin access restrictions, private connectivity |
| Rule behavior shifts after updates | Managed rule/engine releases | Version control, canary, alerting, rollback |

Combine defenses across layers:

- **In code:** parameterized SQL, proper ORM usage, no dynamic SQL string concatenation from input, schema controls.
- **In application:** AuthN/AuthZ, validation, rate limits, generic error responses, privacy-safe logs.
- **In DB:** least-privilege accounts, split read/write permissions, appropriate auditing and backups.
- **In network:** segmentation, firewalls/ACLs, separate admin paths, restricted DB ports, VPN/ZTNA if needed.
- **At edge:** WAF SQLi detection, bot/rate controls, origin protection, telemetry.
- **In operations:** signature updates, periodic testing, exception management, correlating WAF/app/DB events in SIEM.

## 16. Common Mistakes

| Mistake | Problem | How to Fix |
| --- | --- | --- |
| “Enabling a WAF fixes SQLi in the app” | Code vulnerability remains | Fix unsafe queries and use bind parameters |
| “Having SELECT in input means an attack” | Business text can contain legitimate SQL | Analyze field and endpoint context |
| “No alerts means no SQLi” | WAF has parsing/coverage gaps | Code review and DB/app telemetry |
| “HTTP 403 definitely came from the WAF” | Multiple components return 403 | Correlate request ID and action |
| “Detect-only means blocked” | Requests can still reach backend | Distinguish actions clearly |
| “Max out PL on all sites” | Can cause severe false blocks | Test per application |
| “Lower threshold as far as possible for safety” | False blocks surge and drown signals | Measure precision/recall and business impact |
| “Disable all SQLi rules to fix false positives” | Creates broad blind spots | Narrow exclusions by route/field/rule |
| “WAF reads every JSON/WebSocket body” | Depends on engine, parsers, and limits | Verify coverage and backend validation |
| “Cloud WAF in front of domain secures origin” | Origin may accept direct requests | Restrict origin to approved paths |
| “WAF log alone proves a breach” | Match is only a signal, doesn't prove DB impact | Correlate request, app, and DB audit logs |
| “Full request logging is always best” | Risks leaking tokens and sensitive data | Minimize collection, redact, restrict access |

## 17. Design and Operations Checklist

- [ ] Every web/API asset has a clear owner, WAF scope, origin path, and access policy.
- [ ] SQLi is addressed at the root with prepared statements and least-privilege DB rights.
- [ ] Dynamic table/column/sort fields are controlled via allowlists.
- [ ] WAF genuinely inspects protected requests, including JSON/multipart/GraphQL where applicable.
- [ ] Behavior for oversized bodies or unparseable payloads is documented.
- [ ] Managed rules/CRS are configured with exact versions, rule IDs, actions, scoring/thresholds.
- [ ] Logs/reports separate detected, blocked, allowed, and challenged outcomes.
- [ ] Legitimate traffic baselines exist, including text fields containing SQL keywords.
- [ ] Exceptions are narrowed by field/route/rule with owners and review dates.
- [ ] Defensive SQLi test suites and regression tests exist in authorized staging.
- [ ] WAF logs include timestamp, request ID, matched field, rule ID, action, and policy version.
- [ ] Application/DB logs can be correlated without exposing secrets or unnecessary personal data.
- [ ] Direct origin paths and non-WAF API routes are protected.
- [ ] False-block rate, detection coverage, latency, and rule updates are monitored.
- [ ] Incident response and rollback/canary workflows exist for rule updates.
- [ ] Both valid and suspicious requests are tested within authorized scope.
- [ ] Investigation findings distinguish SQLi indicators from confirmed exploitation.

## 18. Key Takeaways

**SQL injection detection in a WAF** is the process of observing HTTP requests, parsing input fields and data formats, applying rules/signatures or behavioral signals, and logging or blocking per policy. Its strength lies in **reducing risk at the HTTP layer and providing observable evidence**, while its limits lie in detection accuracy, parser fidelity, non-WAF traffic paths, and false positives/negatives.

Secure design requires combining **WAF + input controls + prepared statements + application/DB authorization + network segmentation + logging and periodic testing**. A well-operated WAF can explain why a request was blocked, minimize disruption to legitimate users, and help security teams verify incidents end-to-end from client to database.
