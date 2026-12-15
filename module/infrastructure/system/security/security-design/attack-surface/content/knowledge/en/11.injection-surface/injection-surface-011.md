# Search query injection: inventorying and protecting the search query surface

**Search query injection** occurs when user-controlled data alters the structure or semantics of queries sent to a search engine. Queries may be processed by SQL full-text search, Lucene, Elasticsearch, OpenSearch, Solr, MongoDB, or a custom query parser. If an application concatenates input strings into query syntax, users can influence operators, search fields, filters, scope, or query complexity beyond the application's intent.

Unlike an ordinary keyword matching many results, search query injection happens at the boundary between **search data** and the **query language**. Impact is not limited to unauthorized access. Altered queries can bypass tenant filters, search disallowed fields, expose documents, alter result ordering or scope, exhaust resources, trigger parser errors, or distort business results.

In attack surface management, the **search query injection surface** is the set of points accepting queries, translating syntax, building query DSLs, calling search backends, and returning results. The inventory must document input sources, parsers, search APIs, permitted fields and operators, permission filters, resource limits, returned data, logs, and owners. Trace the entire path from search boxes or APIs to the backend, as a system may contain multiple parsers and translation layers.

## 1. What is search query injection?

A search feature typically accepts keywords, filters, sort order, and pagination. The application translates these values into backend queries. When users are only meant to provide a keyword, the application should treat it strictly as data inside a predefined query structure. Risk arises when input strings are concatenated into an expression with its own syntax and a parser interprets user-supplied characters or keywords as operators.

For instance, an application wants to search for phrases in the `title` field. The safe design builds a structured query where `title` is fixed by the server and the search term is passed as a parameter. The risky design builds a query-language string by concatenating field names, operators, and user input before sending it to a parser. In the latter case, input can alter query structure.

### 1.1. Common query types

| Query type | Example usage | Boundary to protect |
|---|---|---|
| Full-text search | Searching articles, products, documents | Keywords must not become unintended syntax |
| Fielded search | Searching by `title`, `author`, `status` | Users may select only permitted fields |
| Boolean query | Combining multiple `AND`/`OR`/`NOT` conditions | Operators and expression depth must be bounded |
| Filter query | Filtering by tenant, status, data type | Security filters must be server-controlled |
| Range query | Filtering by date, price, or quantity | Types, bounds, and domains must be validated |
| Wildcard/fuzzy/regex | Approximate or pattern matching | Prevent resource-heavy queries and overly broad scope |
| Facet/aggregation | Grouping counts, result statistics | Restrict fields, sizes, and aggregated data |
| Sort/highlight | Sorting or highlighting results | Fields and options must be allowlisted |

### 1.2. How search query injection differs from SQL injection

SQL injection occurs when input alters the structure of a SQL statement. Search query injection can occur in another parser, such as Lucene syntax or a database's full-text query language. Both flaws can occur simultaneously if an application builds dynamic SQL to call a search function.

Parameterized SQL prevents user data from altering SQL statement structure, yet does not automatically turn input strings into plain text if those values are subsequently passed to a full-text query parser. For example, a safely bound SQL parameter can still be interpreted as syntax by `to_tsquery` if the application intentionally supplies a query language. Protect both the SQL boundary and the search parser boundary.

### 1.3. Distinguishing query injection from intentional advanced search

A product may deliberately support advanced syntax such as field search, phrase quotes, operators, or filter expressions. That is not automatically a vulnerability. Risk emerges when the supported language is unbounded, lacks permission checks, or allows users to target fields and features beyond the intended scope.

If providing advanced search, publish explicit grammars, fields, operators, depths, and limits. Parsers should produce a structured intermediate representation, after which the server enforces permissions and translates it into backend queries. Never forward raw user-entered strings straight to a backend with broad privileges.

## 2. Why inventory the search surface?

Search is ubiquitous across public websites, customer portals, internal tools, document repositories, CRMs, log platforms, and operational dashboards. A single search feature may query multiple indexes or databases, each with distinct schemas and access rights.

Inventorying helps organizations:

- Identify all search interfaces across web, APIs, internal tools, and integrations.
- Determine the parser or query language used at each layer.
- Distinguish plain keywords from syntax-bearing advanced queries.
- Restrict fields, operators, sorting, aggregations, and expensive features.
- Ensure tenant, owner, classification, and access permissions are enforced server-side.
- Detect queries capable of expanding search scope or bypassing mandatory filters.
- Reduce risks of leaking documents, metadata, aggregate counts, and internal info.
- Monitor anomalous queries, parser errors, and backend configuration drift.

Search backends often hold data replicated from multiple sources. A document may be deleted or have its permissions revoked at the source system while still lingering temporarily in an index. Therefore, assessments must examine not only query syntax, but also permission synchronization, freshness, and pre-response access checks.

## 3. Entry points and discovery sources

Do not inventory only website search boxes. Any API or job capable of turning data into queries is in scope.

| Entry point | Example | What to identify |
|---|---|---|
| Web search box | Searching products, articles, or FAQs | Keywords, autocomplete, filters, and sorting |
| Advanced search UI | Users picking fields and operators | Supported grammar and allowlists |
| Search API | `GET /search` or `POST /query` | Request schema, auth, tenant, and query builder |
| GraphQL filters | `where`, `filter`, `orderBy` | Depth, selectable fields, and operators |
| Admin console | Searching users, logs, or configs | Elevated privileges and sensitive data |
| Document portal | Searching contracts, records, or files | ACLs, classifications, and document permissions |
| Logs/observability | Searching logs, traces, or events | Log-viewing rights and regex/aggregation queries |
| Database full-text | PostgreSQL, MySQL, or SQL Server | SQL parameterization and separate query parsers |
| Search clusters | Elasticsearch, OpenSearch, Solr, Lucene | Query DSL, query string parsers, and index permissions |
| Background jobs | Searching records for reconciliation or batch runs | Query source, service identity, and limits |
| Third-party integrations | CRM, SaaS, or search providers | Credentials, scopes, and outbound data |

### 3.1. Internal sources

Gather data from API specs, repositories, query builders, schemas, search clients, database functions, index mappings, API gateways, service meshes, IAM, and backend configs. Inspect both request receivers and final query builders. One endpoint may call an intermediary service that constructs the backend query.

### 3.2. Runtime observation

Access logs, application logs, tracing, query metrics, and audit logs can reveal endpoints, backends, latencies, parser errors, and query patterns. Sanitize logged data; never log raw queries if they may contain personal information, secrets, or sensitive data.

Absence of queries in logs does not prove a feature does not exist. Functionality may be rarely used, triggered only in scheduled jobs, or invoked by another service. Cross-check against code, configuration, and owners.

## 4. Parsers and query languages to identify

Every backend has distinct syntactic rules. Never reuse one generic escape function across different query languages.

| Technology | Search mechanism | Risks to consider |
|---|---|---|
| Elasticsearch/OpenSearch | JSON Query DSL and query string parser | String concatenation, exposing unnecessary fields/operators, overly broad wildcards or regexes |
| Apache Solr/Lucene | Lucene query syntax, eDisMax, and other parsers | Special characters, fielded queries, local parameters, and parser options |
| PostgreSQL | Full-text search via `tsquery`/`tsvector` | Distinction between query-language strings and plain search text |
| MySQL/SQL Server | Full-text search functions/operators | Dynamic SQL concatenation, full-text syntax, and parser limits |
| MongoDB | Text search or document filters | Building filter objects from input and collection access permissions |
| GraphQL | Filter/sort arguments mapped to backend queries | Field exposure, query depth, resolver authorization, and query cost |
| Custom search service | Application-defined grammar or DSL | Custom parsers, tokenization, precedence, and expression limits |

### 4.1. Lucene query syntax

Lucene query parsers can support fields, phrases, Boolean operators, ranges, wildcards, fuzzy matching, and regexes depending on parser/configuration. If an application intends users to search simple text yet feeds their string straight into a query-string parser, syntactic characters can alter search semantics.

Appropriate controls depend on intent:

- For ordinary keyword search, use term/match APIs or query structures that do not interpret strings as an advanced query language.
- If a query-string parser is required, escape per the exact parser and version, and restrict permitted fields, operators, and features.
- Never allow users to target internal fields or sensitive data fields.
- Bound wildcards, fuzzy searches, regexes, ranges, and expression complexity.

Do not write guesswork escape functions replacing only a few characters. Use official libraries or APIs matching the parser and test encodings, Unicode, and special characters.

### 4.2. Elasticsearch and OpenSearch

JSON Query DSL lets the server build `match`, `term`, `bool`, `filter`, or other structured queries. Use client libraries or builder APIs to construct query objects rather than concatenating JSON or Query DSL strings with user data.

Query-string parsers are a separate feature capable of interpreting field syntax, operators, and special characters. If the product needs no advanced search, favor structured Query DSL. If advanced search is offered, restrict fields, parser options, wildcards/regexes, clause counts, timeouts, and results.

### 4.3. SQL full-text search

Parameterized SQL protects SQL structure, yet full-text functions may accept a separate query language. For instance, PostgreSQL distinguishes `to_tsquery` from plain-text functions like `plainto_tsquery` or `websearch_to_tsquery`. Select functions matching product intent and never feed untrusted strings into a query language when users only need plain text search.

If building dynamic SQL for column names, sort orders, or table names, parameter binding typically does not apply directly to identifiers. Use fixed allowlists for identifiers and parameterize values. Never let users pass raw SQL fragments or full-text query fragments without a dedicated parser and policy.

## 5. Boundaries between input, parser, and backend query

To identify risks, trace data across each step:

```mermaid
flowchart LR
    USER[User / client] --> INPUT[Search API or UI]
    INPUT --> VALIDATE[Validate schema and permissions]
    VALIDATE --> PARSER[Parser or query builder]
    POLICY[Policy: tenant, ACL, field allowlist] --> BUILDER[Server-side query builder]
    PARSER --> BUILDER
    BUILDER --> BACKEND[Search engine / database]
    BACKEND --> RESULTS[Search results]
    RESULTS --> FILTER[Check permissions and data minimization]
    FILTER --> RESPONSE[API response]
    BACKEND --> OBS[Metrics / audit / trace]
```

A safe pipeline clearly separates:

1. **Raw input:** user-sent data, untrusted.
2. **Validated search intent:** keywords, filters, sorting, and pagination validated against schema.
3. **Authorized query model:** structured query representation with attached permission filters and limits.
4. **Backend query:** structure constructed by server/client libraries, not arbitrary user strings.
5. **Authorized result:** results checked for permissions and allowed fields prior to returning.

Never let user input overwrite tenant, owner, visibility, or classification filters. Security filters must originate from verified identity and server-side policy, not client-modifiable query parameters.

## 6. Safe query construction

### 6.1. Prefer query builders and structured APIs

For standard search, use APIs accepting separate values for keywords and query structure. Illustrative Elasticsearch Query DSL example:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "quarterly planning"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-from-authenticated-context"
          }
        },
        {
          "term": {
            "visibility": "published"
          }
        }
      ]
    }
  },
  "size": 20
}
```

In a real application, `tenant_id` must come from the authenticated identity context and server-side policy rather than client-asserted values. Field names, result counts, and filter structure must be server-controlled. This JSON illustrates structure, not a template for manual string concatenation.

### 6.2. Separate data from syntax

- Use parameter binding for SQL values.
- Use client libraries or query builders for Query DSL.
- For free-text keywords, choose plain-text analysis APIs over query-language parsers.
- For advanced search, parse into an AST or structured intermediate representation.
- Translate the AST into backend queries only after validating fields, operators, and permissions.
- Never allow users to submit arbitrary JSON DSL if the backend holds broad access rights.

Parameterization protects only the boundary it was designed for. A value safely parameterized in SQL can still be interpreted by a downstream full-text parser. Each parser needs its own handling.

### 6.3. Allowlist fields and operators

If users can pick search or sort fields, map display names to fixed server-side identifiers. For example, `date` maps to `created_at`, and `name` maps to `display_name`. Never accept arbitrary backend field names.

Similarly, restrict operators per data type. Date fields may allow ranges; text fields may allow matches; sensitive fields may be non-searchable or restricted to dedicated features. Never enable wildcards or regexes across all fields by default.

### 6.4. Advanced search requires bounded grammars

If the product supports Boolean queries or fielded search, build a small, bounded grammar:

- Permitted fields and operators list.
- Maximum nesting depth and clause count.
- Keyword count, token length, and request size limits.
- Quote, escape, Unicode, and control-character rules.
- Disabled features such as arbitrary regexes or leading wildcards when unneeded.
- Parser error messages that do not leak internals.

Parsers should generate an AST and enforce authorization on every node. Do not simply strip a few keywords via regex; doing so easily misses syntactic variants or creates discrepancies between gateway and backend parsers.

## 7. Authorization and protecting search data

A syntactically valid query can still access unauthorized data. Search backends often aggregate data from multiple sources, making document- and tenant-level permission filters essential.

### 7.1. Tenant isolation

Tenant ID must be determined from verified identity or context. The server injects the tenant filter into the query in an un-overridable position. Never trust client-sent `tenant_id`, `organization`, `owner`, or `visibility` if those fields define access scope.

Even with per-tenant indexes, check routing, index aliases, credentials, and direct access paths. Index separation alone does not guarantee every API routes tenants correctly.

### 7.2. Document-level and field-level authorization

A user may be permitted to search a document yet barred from viewing every field inside it. Define permissions by document, group, owner, classification, and field. If the backend supports document-level or field-level security, verify its config alongside the query service identity.

Do not rely on the UI hiding fields. Response mappers must return only permitted fields. Highlights, snippets, aggregations, facets, and counts can also disclose content or existence of restricted data.

### 7.3. Results and aggregations

Aggregations can leak information even without returning underlying documents. For example, small bucket counts or facets can reveal the presence of sensitive groups or statuses. Enforce policies on aggregations, bound bucket sizes, and consider minimum thresholds where data may be identifying.

### 7.4. Search service identity privileges

Credentials used by applications to call search backends often hold read access across multiple indexes. Grant least privilege per index, alias, and operation; separate credentials across services or trust zones where appropriate. If the backend supports document-level security, do not bypass it merely because the API layer adds filters.

## 8. Complexity limits and resource exhaustion risks

A valid query can still be prohibitively expensive. Broad wildcards, complex regexes, fuzzy searches, numerous clauses, large aggregations, sorts on unindexed fields, or deep pagination can spike CPU, memory, and latency.

Limits to consider:

- Keyword length and total request size.
- Condition count, clause count, and AST depth.
- Number of searched fields and sort keys.
- Wildcard, fuzzy, regex, and range queries.
- Aggregation bucket counts, facets, and response size.
- Page size, `from/size` caps, or appropriate pagination mechanisms.
- Timeouts, cancellation, concurrency, and rate limits per caller/tenant.
- Quotas for exports or heavy reporting queries.

Do not rely solely on client timeouts. Backends, gateways, and workers must enforce bounds so queries do not continue consuming resources after client disconnects. Track query latency, rejected queries, queue depth, and resource utilization to tune thresholds.

## 9. Error handling, logging, and monitoring

Parser error messages should help clients fix requests without disclosing internal schemas, index names, cluster topology, full backend queries, or stack traces. Use stable error codes and request IDs tied to internal logs.

Logs may record:

- Endpoint, service, verified tenant, and appropriate caller identity.
- Backend/index alias and query type at an appropriate level.
- Processing duration, result count, clause count, or feature types used.
- Error category, status, timeout, and request ID.
- Authorization decisions and policy version.
- Indicators when queries are rejected for exceeding limits.

Never log tokens, secrets, or entire queries if queries may contain personal data, sensitive search terms, or proprietary data. If query logging is needed for investigations, apply masking, sampling, access controls, and retention limits.

Signals to watch:

- Unusual spikes in parser errors or rejected queries.
- Callers repeatedly probing fields or operators outside allowlists.
- Sudden spikes in query latency, timeouts, and resource usage.
- A tenant generating abnormal query or aggregation volumes.
- Returned results containing out-of-tenant or out-of-classification documents.
- Changes to index mappings, aliases, analyzers, or query policies.
- Search service accounts accessing out-of-scope indexes.

## 10. Prioritizing findings for remediation

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Input concatenated directly into query strings | Users alter query syntax and scope | Use query builders or allowlist-backed parsers |
| Allowing arbitrary DSL/JSON submission | Callers select unintended fields, filters, or features | Accept a narrow search schema and build queries server-side |
| Tenant filter taken from client | Cross-tenant data searching | Derive tenant from identity context and apply immutable filter |
| SQL parameterized yet full-text parser takes arbitrary query language | Alters search semantics | Choose plain-text APIs or separate bounded parsers |
| Arbitrary fields and operators permitted | Sensitive field exposure or overly broad queries | Field/operator allowlists by role and data type |
| Unbounded wildcards/regexes/fuzzy queries | Resource exhaustion or backend slowdown | Disable or bound length, depth, timeouts, and quotas |
| Aggregations/facets bypass ACLs | Leaks counts or metadata of restricted data | Apply policies pre-aggregation and cap buckets |
| Overbroad search service credentials | Flaw in one API exposes multiple indexes | Narrow index privileges and split credentials |
| Error responses disclose query/index/stack trace | Aids internal structure probing | Normalize errors and keep details in protected logs |
| Index ACLs lag behind source updates | Users see documents whose access was revoked | Sync ACLs, verify permissions on response, and monitor lag |

Prioritize highly when queries can bypass tenant/ACLs, search sensitive fields, reach broad indexes, or impose heavy load on shared services. A parser supporting advanced syntax is not inherently a vulnerability if grammars, permissions, and limits are properly controlled.

## 11. Scoped search query injection testing

Testing must be restricted to approved applications, endpoints, tenants, indexes, environments, and permissions. Start by reviewing query builders, parsers, schemas, and policies; then perform runtime checks using mock data.

Appropriate verification steps:

1. List all search endpoints and identify backing engines/parsers.
2. Inspect string concatenation, SQL construction, Query DSL creation, and cross-service query forwarding.
3. Verify free-text keywords pass strictly as data without becoming unintended syntax.
4. Check that fields, sorts, filters, and operators accept only allowlisted values.
5. Use two test tenants to verify client inputs cannot alter tenant filters.
6. Verify document, field, highlight, facet, and aggregation permissions.
7. Use harmless queries to verify length, clause count, timeout, and pagination limits.
8. Verify parser errors never return stack traces, backend queries, or internal index names.
9. Check logs and traces exclude unnecessary tokens or sensitive content.
10. Reconcile backend results against source-system permissions and ACL sync lag.

For SQL full-text, test both SQL-layer parameter binding and how the full-text function interprets strings. For Lucene or query-string parsers, use harmless test cases for special characters and unsupported syntax; avoid heavy regex or wildcard queries in production. Never test cross-tenant access with real data; use fixtures and approved test accounts.

## 12. Sample search query surface record

The example below describes a document search API in a customer portal. Values serve solely to illustrate inventory structure.

```yaml
search_query_surface:
  id: SEARCH-DOCS-001
  service: customer-document-search
  endpoint: POST /v1/documents/search
  environment: production
  backend:
    engine: opensearch
    index_alias: customer-documents-read
    query_mode: structured-query-dsl
  input:
    keyword: plain-text
    filters:
      - document_type
      - created_date_range
    sort:
      - created_at
    advanced_query_language: disabled
  authorization:
    tenant_source: authenticated-identity-context
    tenant_filter: server-enforced
    document_acl: enforced
    field_allowlist: enabled
    aggregation_acl: enforced
  limits:
    max_keyword_length: policy-defined
    max_page_size: 50
    max_filter_count: policy-defined
    request_timeout: policy-defined
    rate_limit: per-user-and-tenant
  response:
    fields: approved-document-metadata
    highlight: disabled-for-sensitive-fields
    parser_errors: normalized
  logging:
    raw_query: prohibited-by-default
    request_id: enabled
    sensitive_values: redacted
  ownership:
    owner_team: customer-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: api-schema-query-builder-and-index-policy
    validation_status: owner-confirmed
```

During verification, confirm keywords actually enter `match` or an appropriate plain-text API, tenant filters are injected from identity context and cannot be overwritten, ACLs apply before returning results, and aggregations do not leak unauthorized data. Reconcile `policy-defined` entries against live configuration.

## 13. Lifecycle and change monitoring

The search surface shifts when adding indexed fields, analyzers, filters, parsers, advanced search, or new backends. Such changes can alter both search behavior and data access rights.

A reference lifecycle:

1. **Register:** identify endpoint, purpose, backend, data, and owner.
2. **Design:** define input schema, field/operator allowlists, ACLs, and resource limits.
3. **Review:** inspect parsers, query builders, tenant isolation, and service identity rights.
4. **Approve:** assess changes to sensitive fields, index aliases, advanced queries, and aggregations.
5. **Deploy:** version schemas, query policies, and backend configurations.
6. **Operate:** monitor query latency, parser errors, permissions, and caller behavior.
7. **Reconcile:** compare source-system ACLs against index and search outcomes.
8. **Retire:** remove obsolete endpoints, credentials, aliases, and permissions.

Changes to monitor include newly indexed fields, analyzer or parser updates, enabling query-string/regex, expanding wildcards, modifying tenant filters, adding aggregations, increasing page sizes, granting new index rights, or changing data sources.

Metrics to track:

- Percentage of search endpoints with confirmed owners, backends, and parsers.
- Percentage of endpoints enforcing server-side tenant/document ACLs.
- Count of sensitive fields searchable or exposed in facets.
- Count of queries rejected for non-allowlisted fields/operators.
- Count of queries hitting limits and p95/p99 latencies.
- ACL sync lag from source systems to search indexes.
- Count of search credentials holding privileges beyond needed indexes.
- Time to address out-of-process parser, schema, or query policy changes.

Metrics need clear scope and denominators. Without covering internal search APIs, batch jobs, and dashboard queries, the reviewed percentage does not represent the entire search surface.

## 14. Search query injection surface inventory checklist

- [ ] Located search boxes, advanced search, APIs, GraphQL filters, batch jobs, and integrations.
- [ ] Every entry point identifies backend, parser, owner, and data classification.
- [ ] Distinguished plain-text search from syntax-bearing query languages.
- [ ] Input data is separated from syntax via appropriate query builders or parameter binding.
- [ ] SQL full-text parsers are protected separately from the SQL boundary.
- [ ] Query DSL is built from controlled structures without arbitrary string concatenation.
- [ ] Fields, operators, sorts, filters, and aggregations are allowlisted.
- [ ] Tenant, document ACLs, and field-level policies are enforced server-side.
- [ ] Highlights, facets, and aggregations do not leak unauthorized data.
- [ ] Wildcards, fuzzy, regexes, query depth, page sizes, and timeouts are bounded.
- [ ] Search service identities hold least privilege on required indexes/aliases.
- [ ] Error responses do not disclose backend queries, index names, or stack traces.
- [ ] Logs exclude tokens and unnecessary sensitive raw queries.
- [ ] ACLs are reconciled between data sources and search indexes.
- [ ] Tests use approved tenants, mock data, and bounds.
- [ ] Changes to parsers, mappings, indexes, permissions, and query policies are reviewed periodically.

## Conclusion

Search query injection occurs when search data alters the structure or semantics of downstream parsers. Inventories must cover all entry points, query languages, backends, fields, operators, permission filters, and resource limits. Using appropriate query builders or plain-text APIs, bounding advanced search with grammars and allowlists, enforcing server-side tenant/document ACLs, and checking aggregated outputs reduce unauthorized data access risks. By tracking parsers, indexes, ACLs, credentials, and query behavior across the lifecycle, organizations can preserve effective search functionality while keeping reachable data and resources under control.
