# Searching, Classifying, and Filtering Services by Usage Context

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **search**, **browse**, **classification**, and **filtering** in a software catalog.
2. Design metadata and a taxonomy so developers can find the right service by **task, owning team, business domain, lifecycle, component type**, and operational conditions.
3. Choose search, ranking, autosuggest, and facet strategies suited to onboarding, development, incident response, API changes, and deployment contexts.
4. Describe the architecture for data sync, indexing, access control, and handling stale information in an Internal Developer Platform (IDP).
5. Measure search task success, diagnose causes of wrong or empty results, and design a continuous improvement loop.

## 1. The Problem: Knowing What You Want to Do Without Knowing the Service Name

A new developer receives the task "add promotion validation before confirming an order." They know the concepts **order placement**, **promotions**, and **shopping cart**, yet do not know whether the system uses technical names like `checkout-api`, `pricing-worker`, `cart-service`, or something else.

In the same organization, an SRE asks: "Which **production** services owned by the Checkout team have a runbook and relate to payments?" An API developer wants to find "Which API provides order data?" Meanwhile, a platform engineer needs "Kubernetes services without a valid owner to plan onboarding."

If the catalog only supports exact repository-name lookup, all four people waste significant time. They need **task-context-driven lookup**, combining business keywords, entity kinds, attributes, and cross-system relationships.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the goal is to design the **Internal Developer Platform as an internal product**: developers can self-create services, provision resources, deploy via **golden paths**, and use the service catalog, templates, self-service APIs, guardrails, and operational capabilities. The search experience is a vital entry point: developers must find the right service or action to self-serve effectively.

**Core principle:** Success does not mean the search bar returns lots of results; success means the user **identifies the right entity, understands whether it fits their task, and knows the next step to take**.

## 2. Four Complementary Activities

| Activity | Where Does the User Start? | What Must the Product Do? | Example |
|---|---|---|---|
| **Search** | Vague keyword or question | Find and rank relevant entities | Enter "order placement" to find `checkout-api` |
| **Browse** | Familiar hierarchy or grouping | Guide users through domain, system, or team | Domain Commerce → System Checkout |
| **Classification** | Org-defined metadata conventions | Assign each entity to meaningful, stable groups | `type=service`, `lifecycle=production` |
| **Filtering** | A result set or entire catalog | Narrow down by structured criteria | `owner=checkout-team` and `lifecycle=production` |

**Classification** builds the foundation for reliable **filtering**. **Search** finds candidates by relevance; **filter** removes candidates that fail criteria. **Browse** helps when users do not yet know what keywords to search.

For example, these two queries do not behave the same way:

- `"checkout"` is free-text search, which may match `name`, `description`, `tags`, `system`, aliases, or related API names.
- `owner=checkout-team AND lifecycle=production` is a structured constraint: results must satisfy **both conditions** and cannot be included merely for a similar name.

### 2.1. Software Catalog vs. Platform Service Catalog

In an IDP, "catalog" can refer to two things:

- **Software catalog:** inventory of components under development or operation, such as Component, API, Resource, System, and Group.
- **Self-service capability catalog:** platform-provided templates and workflows, e.g., "Create REST API," "Request PostgreSQL," or "Provision test environment."

A user searching for "PostgreSQL" may want to **find an existing resource** or **create a new database**. The UI must clearly indicate which category a result belongs to; if unified search is offered, distinguish "existing entities" from "creation actions" using clear titles, descriptions, and appropriate permissions.

## 3. Usage Context Shapes How Search Works

Before picking a search engine, describe **user tasks**. Different tasks call for different defaults, filters, and display layouts.

| Context | Real Question | Key Search/Filter Criteria | Post-Search Action |
|---|---|---|---|
| **New developer** | "What is the service that handles orders?" | Name, description, aliases, domain, system, business terms | Open overview, docs, repo, owner |
| **Bugfix/feature** | "What handles pricing and related APIs?" | Component, API, functional tags, `providesApi`, `consumesApi` | Read contracts, check dependencies, edit code |
| **SRE/incident** | "Where is the failing Checkout production service?" | Owner, lifecycle, system, environment, on-call | Open dashboards, logs, runbooks |
| **Migration** | "Who still consumes API v1?" | API, consumer relations, version, owner | Plan compatibility and contact teams |
| **Platform engineering** | "Which services lack a runbook or owner?" | Kind, maturity/quality, missing metadata, org scope | Fix metadata, notify owners, improve golden paths |
| **Service creation** | "Which worker template fits Kafka?" | Template, technology, resource provisioning, support tier | Run policy-backed self-service workflow |

**Context does not always have to be guessed automatically by the system.** Users can actively pick a mode like "Incident," "Find API," or "Find Template," or open the catalog from a specific system page. Context can come from the route or selected filters; any inference based on role or history must be transparent and user-overridable.

### 3.1. Goal of a Results Page

Each search result should help the user decide whether it is worth opening. A useful result row might include:

- **Name and kind:** `checkout-api · Component / service`.
- **Short description:** "Accepts cart, validates order rules, and creates orders."
- **Owner and system:** `checkout-team · commerce`.
- **Lifecycle:** `production` (management stage, not runtime health state).
- **Match reason:** e.g., matched tag `checkout` or matched description "order placement."
- **Next steps:** detail page, docs, repository, or actions the user is permitted to take.

A page showing only `component:default/checkout-api` without a description, owner, or context forces users to open multiple pages just to identify the right service.

## 4. Taxonomy: A Controlled Classification Model

A **taxonomy** is a set of classification conventions and accepted values. It supports filtering, reporting, navigation, and policies. Do not let every team invent endless spellings like `prod`, `production`, `live`, `prd` and treat them as four different lifecycles.

### 4.1. Commonly Needed Classification Dimensions

| Classification Dimension | Examples | Purpose |
|---|---|---|
| **Entity kind** | Component, API, Resource, System, Group | Identify what type of entity is being sought |
| **Component type** | `service`, `website`, `library`, `worker` | Distinguish component responsibilities |
| **Lifecycle** | `experimental`, `production`, `deprecated` | Understand support/management stage |
| **Domain / System** | `sales` / `commerce` | Navigate by architecture and business area |
| **Owner group** | `checkout-team` | Filter by support accountability |
| **Functional tags** | `checkout`, `payments`, `reporting` | Search by capability/topic |
| **Technology** | `java`, `go`, `nodejs`, `kafka` | Helpful for technical examples or stack upgrades |
| **Criticality / tier** | `tier-1`, `tier-2` | Support operations and tiered policies |
| **Compliance / data class** | `internal`, `confidential` | Governance use where visibility permits |
| **Metadata quality** | `owner-verified`, `missing-runbook` | Track catalog readiness |
| **Environment presence** | `dev`, `staging`, `production` | Look up where deployments exist, backed by runtime sources |

**Not all of these dimensions are standard Backstage fields.** For instance, `kind`, `metadata.tags`, `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.system` on a Component have standard representations; however, criticality, deployment environments, compliance data, or metadata quality usually require extended schemas or separate integrations.

### 4.2. Classify by Entity, Avoid Mixing Layers

A `Component` can have lifecycle `production` even while its production workload is **Degraded**. A service belonging to the `commerce` system does not imply it **runs in the same cluster** as all other components. The `Group` owning a service is not necessarily the 24/7 alert-response team.

When designing facets, name them accurately:

- **Lifecycle: production** — the component is in its production lifecycle stage.
- **Has deployment in: production** — an integration observed a production deployment.
- **Runtime health: Degraded** — timestamped measurement from an observability tool.

Combining all three into a single "Production OK" filter misleads users, especially when ingestion lags or data is missing.

### 4.3. Controlled Values, Aliases, and Free-Form Tags

A taxonomy typically needs both:

1. **Controlled vocabulary:** fields used for exact filtering or policy enforcement, such as lifecycle, type, domain, owner, tier. Provide a picker from valid lists.
2. **Governed free-form tags:** functional keywords like `checkout`, `promotions`, `order-fulfillment`. Allow extensibility with naming normalization rules and duplicate-meaning detection.

For example, "payments," "payment," and "thanh-toán" can map to one search keyword group while the canonical metadata value remains `payments`. Distinguish **search aliases** from automatically renaming canonical tags. Taxonomy changes affect filters, dashboards, saved queries, and policies, so maintain a migration process.

### 4.4. Hierarchy and Graph Are Not the Same

**Domain → System → Component** supports structured browsing, yet in reality a component has cross-system dependencies or API consumers outside its domain. Breadcrumbs show logical organizational placement; the dependency graph expresses different semantic relationships.

Never treat "same Domain" as proof that two services depend on each other.

## 5. Designing Metadata for Discoverability

Searchability depends on **input data quality**. A great search engine cannot deduce a service's purpose if metadata contains only cryptic abbreviations.

| Field | Use in Search | Recommended Rule |
|---|---|---|
| Canonical ID | Exact lookup, link resolution | Unique per kind/namespace/name |
| Display title | Human-readable display | Short, clear, no secrets |
| Description | Natural-language lookup | Explain "what it does" and responsibility boundaries |
| Aliases / synonyms | Historical keywords, Vietnamese/English terms, old names | Maintained and tested mapping |
| Tags | Capability, technology, purpose | Normalize word forms; avoid vague tags |
| Kind/type | Classification facet | Use standardized values |
| Owner | Facet, contact, and filter | Must resolve to a real group |
| System/domain | Browse and filter | Do not infer solely from repo path |
| Lifecycle | Filter by lifecycle | Controlled vocabulary maintained by owner |
| APIs/dependencies | Search by relationship | Resolvable refs with provenance |
| Docs/repo links | Post-search next step | Valid links, proper access control |
| Source and updatedAt | Assess freshness, troubleshoot | Separate declared metadata from runtime state |

You do not need to put every field into the full-text index. Internal endpoint addresses, account IDs, or paths revealing sensitive details may require restricted permissions or indexing only for authorized users.

### 5.1. Writing Good Descriptions Enables Business Search

**Weak description:** "Service handling checkout."

**Useful description:** "Accepts shopping carts, validates order eligibility, and creates orders; provides Checkout API for web and mobile. Does not process refunds."

The second description matches queries for "shopping cart," "order placement," and "checkout API," while helping users rule out the result if they are looking for refunds.

### 5.2. Different Names, Same Meaning

In multilingual organizations, business names and technical names do not always match:

| User Enters | Related Terms/Identifiers to Expand |
|---|---|
| order placement ("đặt hàng") | `order`, `checkout`, `order-create` |
| pricing, promotion ("giá, khuyến mãi") | `pricing`, `promotion`, `discount` |
| payment ("thanh toán") | `payment`, `billing`, `charge` |
| reporting ("báo cáo") | `reporting`, `analytics` |
| shopping cart ("giỏ hàng") | `cart`, `shopping-cart` |

These mappings are **examples**, not a universal dictionary for every company. For instance, "billing" sometimes means invoicing rather than payment processing. Synonym expansion must be governed by context and observed real queries to avoid flooding results with false matches.

### 5.3. Catalog Descriptor Example

Illustrative example of a `Component` in the Backstage model; paths and group names are placeholders:

~~~yaml
# catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: >
    Accepts shopping carts, validates order requests, and creates orders.
    Provides the checkout API for customer frontends.
  tags:
    - checkout
    - order
    - commerce
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/docs/checkout-api
      title: checkout-api Documentation
    - url: https://example.org/runbooks/checkout-api
      title: Operational Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

Here, data can be indexed for name, title, description, tags, type, lifecycle, owner, system, and API/dependency relations. Referenced `Group`, `System`, `API`, and `Resource` entities must exist or be discovered by providers for links to be complete.

**Note:** This YAML snippet does not define Vietnamese aliases or a standard `environments` field. To match "đặt hàng" to "checkout," configure synonyms at the search layer or add governed metadata via a custom schema. Deployment environments must come from CI/CD, GitOps, or inventory; do not infer them solely from `spec.lifecycle`.

## 6. Queries: Keywords, Exact Fields, and Relationships

Depending on the product, multiple query modes can be combined:

| Query Type | Best Used When | Example |
|---|---|---|
| **Exact ID / prefix** | User knows the identifier or part of the name | `checkout-api`, `component:default/checkout-api` |
| **Full-text** | Knows the concept, not the name | "create order" |
| **Fuzzy / typo tolerance** | Typos or missing characters | `checkuot` → `checkout` |
| **Synonym expansion** | Business terms differ from technical names | "order placement" → "checkout" |
| **Structured filters** | Mandatory criteria are known | `owner=checkout-team AND lifecycle=production` |
| **Graph-based query** | Finding providers, consumers, or dependencies | "Which service provides checkout-public-api?" |
| **Browse taxonomy** | No keyword in mind or exploring groupings | Domain Sales → System Commerce |

Support for these query modes varies across search engines, entity models, and plugins. Do not promise that arbitrary natural-language questions will automatically work merely because metadata is stored in the catalog.

### 6.1. Query Normalization

For Vietnamese (or bilingual environments), consider:

- Normalizing Unicode and letter casing per search engine conventions.
- Supporting both diacritic and non-diacritic queries, e.g., "thanh toán" and "thanh toan".
- Mapping Vietnamese/English terms, aliases, and legacy service names.
- Language-appropriate tokenization; technical identifiers with hyphens or special characters need special handling.
- Preserving **exact match** for canonical IDs, API names, and identifiers copied from code.

Turning fuzzy matching to maximum is not always good. For similar names like `billing-api` and `build-api`, overly broad typo correction can return a completely different system. Prioritize exact matches first, expanding only as needed.

### 6.2. Relevance Ranking

An illustrative ranking strategy:

1. Prioritize exact matches on **canonical ID** or entity name.
2. Next, `title`, governed aliases, related API names, and system names.
3. Next, descriptions and functional tags.
4. When applicable, boost by selected context such as owner, system, or entity kind.
5. Metadata confidence can serve as a secondary signal, but never hide a needed result solely because quality fields are incomplete.

A conceptual ranking function might look like:

~~~text
relevance(query, entity, context)
  = text_match_score(query, name/title/description/tags)
  + alias_match_bonus(query, verified_aliases)
  + exact_id_bonus(query, canonical_ref)
  + context_fit_bonus(context, kind/system/relations)
  - stale_or_unverified_penalty(entity)
~~~

This is a **mental model**, not a standard Backstage formula or ready-to-use configuration. Weights, BM25/vector algorithms, and caps must be tuned using a suite of real user queries.

**Do not use popularity as the sole signal.** Always pushing heavily viewed services to the top can bury smaller, niche services that accurately match the function. Results should indicate why they matched so users can judge for themselves.

## 7. Faceted Filtering: Designing Filters That Narrow Accurately

A **facet** is a selectable classification dimension for filtering, typically showing result counts per value. Example:

~~~text
Search: "checkout"

Entity Kind
  Component (12)    API (4)       Resource (2)

Owner
  checkout-team (9) commerce-team (5) platform-team (2)

Lifecycle
  Production (13)   Experimental (3)   Deprecated (2)

System
  Commerce (15)     Retail Platform (3)
~~~

Numbers are illustrative. When a user selects `kind=Component`, `owner=checkout-team`, and `lifecycle=production`, the result set must satisfy **all active constraints**.

### 7.1. Combining Multiple Values

An intuitive rule:

- **OR within the same facet** when multiple values are selected, e.g., owner is `checkout-team` **or** `commerce-team`.
- **AND across facets**, e.g., owner is in those two teams **and** lifecycle is `production` **and** kind is `Component`.
- **Text query** applies alongside filters; items failing filters must not be ranked back into results.

Example:

~~~text
query = "order placement"
kind IN ["Component", "API"]
owner IN ["checkout-team", "commerce-team"]
lifecycle IN ["production"]

predicate = text_matches("order placement")
        AND kind IN ("Component", "API")
        AND owner IN ("checkout-team", "commerce-team")
        AND lifecycle = "production"
~~~

Not every API entity shares the exact same fields as a Component. If a facet like `lifecycle` does not apply to certain kinds, the UI must make the rule clear: hide/disable depending on kind or exclude entities lacking the field. Avoid treating a missing value as a valid value like "production."

### 7.2. Choosing Facets by Task

- **Find component to edit code:** owner, system, kind/type, technology, repository.
- **Find API:** provider, consumer, lifecycle, API type, contract version, system.
- **Incident response:** owner/on-call, system, production deployment, timestamped health status, runbook availability.
- **Improve catalog quality:** missing owner, broken docs link, stale metadata, unverified relation.
- **Find self-service template:** workload type, runtime, support tier, resource provisioning capabilities, approval requirements.

Do not dump every facet onto one screen. Show a few common facets upfront, provide an expandable "Advanced filters" section, and allow saving frequently used combinations.

### 7.3. Facet Counts

Facet counts must reflect **the dataset the user is authorized to see and active filters**. For example, while filtering `kind=Component`, the count for `owner=checkout-team` should not include excluded Resources.

For multi-select facets, clearly **define how counts are computed** under current filters: whether other selections in the same facet are included or excluded from the count condition. Different approaches can be valid; the UI must be consistent and behavior-tested.

**Security requirement:** never leak how many confidential services exist via unauthorized total facet counts. Search, facet aggregation, autocomplete, and related suggestions must all enforce the same access controls.

## 8. Search Architecture in an IDP

A common design:

~~~mermaid
flowchart LR
    G["Git / Catalog descriptors"] --> I["Ingestion"]
    A["API registry / Docs / Group directory"] --> I
    R["CI/CD / Cloud / Kubernetes / GitOps"] --> I
    I --> N["Normalize identity, metadata & relations"]
    N --> V["Validation / Reconciliation / Provenance"]
    V --> C["Catalog data & entity graph"]
    C --> X["Search indexing & facets"]
    X --> Q["Query API / Authorization"]
    Q --> UI["Developer Portal"]
    UI --> S["Docs / Repo / Dashboard / Self-service workflow"]
    UI -.->|Report wrong metadata or missing results| V
~~~

This is a logical diagram. In real deployments, some plugins may fetch data live from sources at page render time, or indexes may be populated by separate processors.

### 8.1. Separation of Responsibilities

**Ingestion:** collects data from catalog descriptors, SCM, providers, and operational systems. Supports scheduled sync, retries, error logging, and graceful handling of missing data.

**Normalization:** standardizes canonical IDs, team names, keywords, aliases, kinds, taxonomy, and relations. Handles conflicts like `checkout-svc` vs. `checkout-api` when evidence is strong enough.

**Validation:** checks schemas, owner existence, valid lifecycles, resolvable references, critical URLs, and metadata sources. Separates blocking errors from warnings so developers do not get stuck.

**Catalog graph:** stores entities and logical relationships, serving detail pages and queries for owners, API consumers, dependencies, and system exploration.

**Search index:** stores fields for full-text and faceted search. Can use a search engine or plugin suited to scale; the index is a **derived projection** that must refresh when source data changes.

**Query API + authorization:** accepts queries and filters, enforces access controls, ranks, paginates, and returns results with needed metadata.

**UI:** presents easily scannable results, enabling navigation to repos, runbooks, pipelines, or templates the user is authorized to access.

### 8.2. Eventual Consistency and Index Status

When a developer creates a service from a template, the workflow may commit `catalog-info.yaml`, yet catalog ingestion and the search index have not updated immediately. Therefore:

- Do not show "Ready for search" the moment the repository is created.
- Workflows can report `CREATED`, `REGISTERING`, `INDEXING`, `READY`, or `FAILED` per custom workflow states.
- Allow opening the entity URL directly and tracking ingestion status.
- Logs must distinguish **invalid metadata file**, **entity not yet ingested**, **ingested but not yet indexed**, **access denied**, and **query mismatch**.

These statuses are **example IDP workflow states**, not standard enums across all platforms. Eventual consistency should be communicated to developers so they do not assume their service was lost.

### 8.3. Multi-Source Indexing and Fast-Changing Data

Fields like name, description, and owner change far less often than deployment health/sync status. You do not necessarily need to index full health every few seconds if search is mainly for finding services by function. You can:

1. Use the catalog index for identity, ownership, and relatively stable information.
2. Query deployment/observability integrations on demand when displaying current runtime status.
3. If supporting filtering by health, design sync cadence, timestamps, and an `unknown` state when sources go stale.

Crucially, **a search result must never turn historical metadata into a claim about current production health**.

## 9. Query and Result Contract: Hypothetical API Example

Suppose the platform team builds a unified search endpoint. The API below is **illustrative and custom-designed**, not an endpoint guaranteed to exist out-of-the-box in Backstage:

~~~http
POST /platform/v1/catalog/search
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "query": "order placement",
  "filters": {
    "kinds": ["Component", "API"],
    "owners": ["group:default/checkout-team"],
    "lifecycles": ["production"]
  },
  "sort": "relevance",
  "pageSize": 20,
  "cursor": null
}
~~~

Illustrative response:

~~~json
{
  "items": [
    {
      "ref": "component:default/checkout-api",
      "title": "Checkout API",
      "kind": "Component",
      "description": "Accepts shopping carts and creates orders",
      "ownerRef": "group:default/checkout-team",
      "systemRef": "system:default/commerce",
      "lifecycle": "production",
      "matchedFields": ["description", "tags"],
      "catalogUrl": "/catalog/default/component/checkout-api"
    }
  ],
  "facets": {
    "kinds": [{"value": "Component", "count": 1}],
    "owners": [{"value": "group:default/checkout-team", "count": 1}]
  },
  "nextCursor": null
}
~~~

**Contract principles:**

- Use the canonical entity ref to navigate to pages, not display titles.
- `filters` are mandatory constraints; `sort=relevance` only orders the matching remainder.
- Pagination should be as stable as possible; cursors can bind to a snapshot/index version when results mutate.
- `matchedFields` helps explain why a service appeared.
- Return only information the caller is authorized to see; permissions must be enforced at the backend, not merely hidden in UI.
- Cap `pageSize` and query cost to prevent overload. Log queries in a manner that protects sensitive search terms.

### 9.1. Searching by Relationship

If a user asks "who consumes `checkout-public-api`?", use the graph or a relationship index. Instead of searching for the string `checkout-public-api` in every service's description, query `consumesApi` refs pointing to that target, returning the consumer Components, owners, and context.

Alternatively, build an enriched index containing **provider refs**, **consumer refs**, and **dependency refs**. Distinguish declared, inferred, and runtime-observed edges, and ensure filters do not conflate their meanings.

## 10. Search and Filter UI Experience

A good UI supports **rapid result identification**, easy filter adjustments, and helpful handling of zero-result searches.

### 10.1. Search Box

- Clear search input with helpful placeholder examples, e.g., "Service name, capability, team, or API..."
- Autocomplete should prioritize valid entities and clear suggestions; avoid autofilling misleading terms.
- Support keyboard navigation, loading indicators, quick clear, and query error messages.
- Preserve entered keywords when switching facets or navigating back from detail pages.
- For capability searches, show "matched description" or "matched alias" to improve explainability.

### 10.2. Filters and Page Structure

- Display task-relevant facets upfront: kind/type, owner, system, lifecycle first; technology or metadata quality in expandable sections.
- Use **chips** or summary text for active conditions; provide remove-single and clear-all buttons.
- For long lists (hundreds of teams), allow searching within the facet and limit initially displayed options.
- Distinguish `Unknown`, `Not provided`, and `Not applicable` instead of lumping them into blanks.
- Allow sharing URLs or saved views if supported; handle URLs carefully if they contain sensitive queries.

### 10.3. Helpful Empty States

When no results match:

1. Clearly state which query and filters were applied.
2. Suggest relaxing overly narrow filters or trying alternate keywords/aliases.
3. Offer browsing by domain/system or contacting owners/platform support.
4. If a source is unindexed or syncing failed, surface the corresponding status.
5. If the user lacks permissions, do not reveal restricted entity names; explain policy at an appropriate level.

Avoid generic "Try again" messages when the system already knows the cause is ingestion lag or authorization.

### 10.4. Accessibility and Consistency

Facets, search inputs, and result cards need clear labels, keyboard navigability, visible focus states, announced result count updates when filters change, and responsive layouts on narrow viewports. Never rely solely on color to convey lifecycle or health; include descriptive text.

## 11. Authorization, Privacy, and Guardrails

A software catalog can contain sensitive data about architecture, owners, APIs, clusters, data, and partners. Good search design **enforces authorization at the query layer and returned data layer**.

### 11.1. Security-Trimming Before Display and Aggregation

A user may only view entities in `Visible(user)`. Safe results are the intersection:

~~~text
Results(user, query, filters)
  = Visible(user)
    INTERSECT MatchText(query)
    INTERSECT MatchFilters(filters)
~~~

Facet counts, autocomplete, graph queries, and exports must all respect `Visible(user)`. Counting all entities first and hiding rows only in the UI leaks the existence of restricted services via facet counts or suggestions.

At scale, permission checks can use a **security-trimmed index**, query-time authorization, or other mechanisms. The implementation depends on the permission model and stack, yet the requirement holds: **results and counts must never exceed caller privileges**.

### 11.2. Read Access Is Not Action Permission

A catalog page may link to buttons like "Deploy," "Create resource," "Rollback," or "Change owner." Every action must still be authorized by backends and execution tools such as IAM, CI/CD, provisioning controllers, or GitOps. Search only helps find the destination; it never grants permissions.

### 11.3. Query Logs and Telemetry

Search queries can contain customer names, incident IDs, or unreleased project info. Clearly define logging rules, retention periods, anonymization for usage analytics, and access controls for telemetry data. Never store secrets in catalog metadata or search payloads.

## 12. Data Quality and Troubleshooting Difficult Cases

| Scenario | Common Cause | Investigation / Remedy |
|---|---|---|
| **Exact name typed, no result** | Entity not ingested, not indexed, wrong namespace, or unauthorized | Check source, ingest state, index, and permissions in order |
| **Multiple records with same name** | Different namespaces/kinds; duplicate import or unreconciled rename | Display canonical ref, distinguish valid records, resolve duplicates |
| **Searching "order placement" misses checkout** | Description lacks business terms; missing synonym; tokenization | Update description/tags, aliases, and query test suite |
| **Owner filter returns wrong team** | Stale group ref, unresolvable owner string | Verify group, ownership transfer workflow, directory sync |
| **Production service missing in environment filter** | Conflated lifecycle and deployment presence | Separate the two facets; display source and runtime timestamp |
| **API v1 and v2 merged together** | No versioning entity/convention | Define version model and consumer relations |
| **Facet counts mismatch result count** | Multi-select logic, pagination, ACL, or index lag | Document facet semantics; check snapshots and authorization |
| **Popular results bury accurate matches** | Ranking over-weights popularity or duplicate metadata | Add relevance tests, exact-match boost, task evaluation |
| **Info updated, search stays stale** | Sync lag between catalog and search index | Monitor `lastIndexed`, retries, pipeline health |
| **Right result found, unusable** | Broken docs/repo link or user lacks access | Link checks, owner feedback, clear access-request path |

### 12.1. Diagnostic Flow for "Service Not Found"

A logical troubleshooting path:

~~~mermaid
flowchart TD
    A["User cannot find service"] --> B{"Have canonical ref/URL?"}
    B -->|Yes| C["Open entity directly"]
    B -->|No| D["Check authorized SCM/inventory sources"]
    C --> E{"Entity exists and accessible?"}
    E -->|No| F["Check ingestion, identity, and permissions"]
    E -->|Yes| G["Check index, aliases, tokenization, query"]
    D --> F
    F --> H["Fix data at authoritative source / resync"]
    G --> I["Adjust metadata or search config"]
    H --> J["Verify result is now discoverable"]
    I --> J
~~~

This is a technical support workflow, not a reason to bypass access controls: checking inventories may only be done by authorized people or tools.

### 12.2. Metadata Needs Accountable Maintainers

A search index can be rebuilt, but wrong metadata must be fixed at its **authoritative source**. For example:

- Description and functional tags: service owner edits descriptor via PR.
- Group owner: updated in the directory and ownership acceptance workflow.
- Deployment environment: integration fixes mapping from CI/CD, GitOps, or inventory.
- Business synonyms: platform team and product owners jointly review query logs.

Developers should have a "Report wrong result" or "Propose metadata fix" action that creates feedback carrying the canonical ref for the responsible party to act on.

## 13. Measuring Search Quality as an Internal Product

Because the IDP is a product for developers, metrics must reflect **task completion** and **data trustworthiness**, not just query volume.

| Metric | Measurement or Definition | What Question Does It Ask? |
|---|---|---|
| **Task success rate** | Share of users finding the right entity/API/template and completing tasks in tests or feedback | Does search help get work done? |
| **Time to find** | Median time from starting search to opening the right entity/owner/docs | Is discovery faster? |
| **Zero-result rate** | Valid queries returning zero results / total valid queries | Which terms or data are missing? |
| **Reformulation rate** | Sessions rewriting queries/filters repeatedly / total search sessions | Were initial results relevant? |
| **Top-k relevance** | Share of benchmark queries returning the right result in top k | Does ranking surface the right match? |
| **Owner/domain coverage** | Entities with valid owner and system/domain / total in-scope entities | Is metadata rich enough to filter? |
| **Index freshness** | Share of entities indexed within freshness SLA / total in-scope entities | Does search reflect source data? |
| **Broken link rate** | Broken repo/docs/action links / total checked links | Once found, is it usable? |
| **Authorization leakage** | Violations detected in permission and facet tests | Is access control consistent? |
| **Search latency** | P50/P95 query response time by load type | Is the experience responsive? |

Do not automatically equate a low **zero-result rate** with success: overly broad search can return lots of irrelevant hits. Similarly, high click counts may mean users are opening many wrong entities to guess the right one.

### 13.1. Benchmark Relevance Suite with Ground Truth

Build a query suite contributed by developers, SREs, and the platform team:

| Benchmark Query | Expected Entity/Result | Test Type |
|---|---|---|
| "order creation service" | `checkout-api` | Synonyms and description |
| "owner of checkout-api" | `checkout-team` via entity | Navigation/owner |
| "checkout API" | `checkout-public-api` | Kind + graph |
| "production services of checkout-team" | Correct set of components | AND filters |
| "who consumes checkout-public-api" | Set of declared consumers | Relation traversal |
| "template to create worker with message queue" | Supported matching template | Self-service discovery |

Run this suite after changes to taxonomy, synonyms, indexers, or ranking. With demo names and data, expected results are hypothetical test targets; in an enterprise, obtain ground truth from owner-confirmed sources.

### 13.2. Measurement Example

Suppose in a test cohort **60 service-discovery tasks were assigned to developers**, and **51 tasks were completed correctly per agreed criteria**. The task success rate is:

~~~text
51 / 60 × 100% = 85%
~~~

If search time rises or wrong-result click rates are high, review descriptions, aliases, filters, and ranking rather than simply indexing more fields.

Distinguish newcomers from experienced users, task types, and complexity. Before/after comparisons are meaningful only when measurement methodology and task sets are sufficiently comparable.

## 14. Search Implementation Roadmap for a Platform Team

A practical, needs-driven implementation plan:

1. **Research key tasks:** interview new developers, service owners, SREs, and platform operators to learn what they search for and where they fail.
2. **Lock down entity model and minimum metadata:** kind, ID, title, description, owner, system, type, lifecycle, tags, docs/repo links; separate declared from runtime fields.
3. **Standardize taxonomy:** govern owner/group refs, lifecycle, type, system/domain; standardize business terms and alias processes.
4. **Build the foundational search index:** search by ID/name/title/description/tags; filter kind/owner/system/lifecycle; verify ingestion and access control.
5. **Design task-oriented UI:** results with descriptions, owners, action links; common facets; helpful empty states and issue reporting.
6. **Integrate relationships and context:** search API providers/consumers, dependencies; pre-scope by system or owner; distinguish services from templates.
7. **Add synonyms and relevance tuning:** driven by benchmarks, real queries, and feedback—not technical naming assumptions alone.
8. **Embed into golden paths:** services created from templates ship with great searchable metadata, get ingested/indexed, and have a catalog URL upon completion.
9. **Operate and iterate:** monitor stale indexes, unresolved refs, zero-result rates, task success, latency, and permission defects; assign owners to fix gaps.

Avoid launching dozens of facets while data still lacks owners or descriptions. First, deliver one complete journey: **type goal → identify right service → open owner/repo/docs → get work done**.

## 15. Hands-On Exercise: Designing Search for an IDP

**Context:** An organization has 180 Components, 25 APIs, 40 Resources, 12 Systems, and 30 self-service templates. Teams work in both English and Vietnamese. Some services are named `order-svc`, `checkout-api`, `cart-worker`, and `payment-gateway`; 20 Components lack valid owners; some production services have dashboards but no runbooks. The platform team wants to serve three priority tasks:

- New developers finding the component that creates orders.
- SREs finding production services owned by their team that have complete runbooks.
- API developers finding consumers of `checkout-public-api` before changing its version.

**Requirements:**

1. Propose full-text indexed fields and at least five facets, stating the authoritative source for each field.
2. Build a small alias/synonym set for "order placement" ("đặt hàng"), "shopping cart" ("giỏ hàng"), and "payment" ("thanh toán"); identify one risk of over-expansion.
3. Write the filter expression for "production Components of checkout-team," optionally including runbook availability.
4. Explain how querying consumers of `checkout-public-api` via the graph differs from full-text search.
5. Explain how facet counts and query results should be computed when a user lacks permission to view certain Components.
6. Design an empty state when a user searches "order" and gets no results: distinguish query, filter, ingestion, and permission causes.
7. Select three metrics to evaluate the impact of changes, including at least one reflecting task completion.

**Suggested Solution:**

- Index name, title, description, tags, governed aliases, and related system/API names with defined mapping rules; filter by kind, owner, system, lifecycle, type, and metadata quality. Runtime health should only be a facet if backed by timestamped integrations and proper permissions.
- Map "đặt hàng" ↔ order/checkout; "giỏ hàng" ↔ cart; "thanh toán" ↔ payment after verifying business semantics. Do not merge payment with billing if they represent distinct capabilities.
- Expression: `kind=Component AND lifecycle=production AND owner=group:default/checkout-team`, plus `hasRunbook=true` when needed. `hasRunbook` only proves a checked link exists, not that the runbook is helpful.
- API consumer lookup uses `consumesApi` edges targeting the API ref, returning consumer Components with owners and verification state. Full-text only finds documents mentioning the string, without guaranteeing a true relationship.
- ACLs must apply to results, facet counts, suggestions, and graph traversal. Empty states should isolate error causes without leaking hidden entities.
- Measure task success, time-to-find, top-k relevance, or zero-result rate alongside benchmarks; track index freshness and owner coverage to uncover root causes.

## 16. Self-Check Questions

1. How does search differ from browse and filter? Why does an IDP need all three?
2. Why cannot `lifecycle=production` substitute for a filter meaning "has a Healthy production deployment"?
3. When should you use a controlled vocabulary vs. free-form tags?
4. Through which fields or mechanisms can searching "order placement" match `checkout-api`?
5. Why does selecting two owners and one lifecycle typically use OR within owners but AND between owner and lifecycle?
6. Why should canonical IDs remain stable across repo renames and be used for result navigation?
7. What sensitive information can facet counts leak if access control is not applied?
8. After committing a catalog descriptor when search still does not show the service, what stages must be distinguished?
9. Why do "high clicks" or "low zero-result queries" not prove search is good?
10. What metadata and sources are needed to filter by API consumer or runtime deployment rather than relying purely on full-text search?
11. For lesser-known yet functionally accurate services, what ranking mechanisms prevent them from being buried by popularity?
12. If a developer finds the right service yet cannot access the runbook, which layer is at fault and who should fix it?

## Conclusion

Search in a software catalog is a **task-completion experience**: it requires semantic metadata, consistent classification, intuitive filters, explainable ranking, and paths to the right people or tools. Search finds candidates; taxonomy and facets narrow them down; the relationship graph answers who provides, consumes, or depends on what.

In an **Internal Developer Platform**, these capabilities connect the **service catalog, templates, self-service APIs, guardrails, and platform operations**. The platform team must treat search as an internal product with an owner, telemetry, authorization policies, and a real-task improvement loop—enabling developers to find the right components and proceed with less friction.
