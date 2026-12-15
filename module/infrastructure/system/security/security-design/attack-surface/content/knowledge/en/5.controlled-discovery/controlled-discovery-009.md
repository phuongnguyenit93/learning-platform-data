# Archive URL review

Archive URL review is a passive discovery technique that uses historical web records and snapshots stored over time to identify paths a domain previously published. Results can reveal legacy endpoints, prior API versions, administrative pages, documentation files, login flows, URL parameters, and hostnames formerly used.

In attack surface assessments, historical URLs are valuable because they reflect deployment footprints across multiple phases. An application may have removed a feature while its URL remains in documentation, external links, or archive records. An endpoint no longer advertised may still exist in the current environment. Conversely, a URL existing in an archive does not prove the endpoint is still active or remains under the organization's control.

Reviews require an approved scope, clear limits, and appropriate data handling. The goal is to build a candidate list for owner verification, locate forgotten assets, and update the attack surface map. Discovering URLs from archives does not authorize accessing every URL found, bulk-downloading sensitive content, or testing endpoint exploitation.

This lesson covers defining scope, choosing archive sources, querying and collecting URLs, normalizing data, classifying endpoints and parameters, assessing confidence, safely verifying state, prioritizing findings, preserving evidence, and tracking changes.

## 1. What is archive URL review?

**Archive URL review** is the process of searching, analyzing, and verifying historical URLs recorded by web archiving services or authoritative historical data sources. These sources can store crawler-discovered URLs, capture timestamps, response codes, content types, content fingerprints, and page snapshots.

Reviewing historical URLs helps answer:

- Which hostnames and paths were previously published?
- Which APIs or interfaces previously existed?
- Which routes or parameters did earlier application versions use?
- Were admin, debug, documentation, or test features ever exposed to the Internet?
- Are there legacy endpoints related to upload, export, search, login, or integrations?
- Which URLs should owners verify in the current system?
- How has the attack surface changed across release phases?

Archives are solely a historical evidence source. Records may be incomplete, duplicated, erroneous, or captured during page redirects. Snapshots may differ from current content due to versioning, geography, cookies, caches, or access controls. Therefore, separate three states:

| Status | Meaning |
|---|---|
| Recorded in archive | URL record or snapshot exists in historical source |
| Currently verified | Safe evidence shows the URL or corresponding resource currently still exists |
| Confirmed in scope | Owner or management evidence confirms the asset belongs to the assessed system |

A URL should be treated as a current finding only after an appropriate verification step. A historical URL that is no longer active remains valuable for understanding architectural changes, yet should not be reported as an exposed endpoint.

## 2. When should archive sources be used?

Archive sources are particularly useful when an assessment needs to understand the publication history of an application or domain. Common cases include:

- Preparing an attack surface inventory for a long-running application.
- Locating legacy endpoints after refactoring or API versioning changes.
- Reconciling current URL lists against previously published routes.
- Checking hostnames and paths that previously appeared in public documentation.
- Reviewing forgotten test functions or administrative pages.
- Identifying old URLs that may still be linked from external pages.
- Supporting change reviews before and after platform or provider migrations.
- Preparing candidate lists for application owners to review.

Archives do not replace DNS inventories, API gateways, cloud inventories, repositories, API documentation, or runtime data. Those sources reflect state from different angles. Archives show what was once observed externally; current inventory and configurations identify what is managed; runtime logs show what actually receives traffic.

Do not use archives as the sole source to confirm an endpoint was deleted, a feature no longer exists, or a system is out of scope. Those conclusions must be cross-checked with owners and current data.

## 3. Defining scope and authorization conditions

Before querying, explicitly document what is permitted for review. The fact that a domain can be found on the Internet does not automatically prove the assessor has permission to test related systems.

### 3.1. Identifying target assets

Scope may include:

- Root domains owned by the organization.
- Confirmed subdomains belonging to the application.
- Hostnames for APIs, documentation, or user portals.
- Legacy domains still under organizational control.
- Staging environment domains or hostnames if authorized.
- Related hostnames confirmed by owners in the scoping document.

For each target, record canonical name, owner, related application, environment, and source verifying control. If a hostname transitioned to another provider or owner, verify review authorization before proceeding.

### 3.2. Specifying inclusions and exclusions

A review scope should specify:

| Component | Details to define |
|---|---|
| Domain | Root domains and specific hostnames permitted for searching |
| Subdomain | Whether historical subdomains, wildcards, or legacy hostnames are included |
| Timeframe | Archive timeframe to examine |
| Source | Permitted archive services or internal data sources |
| Method | Read-only querying, selective snapshot download, or current URL verification |
| Limits | Query count, frequency, volume, and execution duration |
| Data | Rules for handling personal info, secrets, and sensitive documents |
| Exclusions | Third-party domains, unmanaged systems, and excluded content types |
| Contacts | Owner, approver, and contact when sensitive data is discovered |

If scope authorizes only collecting URLs from archives, do not expand into directly accessing current endpoints. If current-state verification is needed, corresponding steps and limits must exist in the approved scope.

### 3.3. Respecting third-party boundaries

An application may embed scripts, images, fonts, or APIs from external providers. URLs for these resources may appear in snapshots, yet that does not make them organizational assets. Record them as dependencies or external references, and verify ownership before adding them to direct testing lists.

Do not attempt logins, submit data, alter state, or run tests on third-party endpoints without separate authorization.

## 4. Archive data sources

### 4.1. Internet Archive Wayback Machine

The Wayback Machine stores web page snapshots over time. One can search by URL or use the CDX index to gather metadata on recorded URLs.

A CDX record typically includes these fields:

| Field | Meaning |
|---|---|
| original | Original URL recorded by the crawler |
| timestamp | Time the snapshot was created |
| statuscode | Recorded response code |
| mimetype | Content type |
| digest | Content fingerprint in the archive system |
| length | Record or content size per source format |

Fields can vary by source, query, and output format. Do not assume every record contains complete metadata.

### 4.2. Common Crawl

Common Crawl provides web crawl datasets and indexes usable for finding historical URLs. Data is organized by crawl runs; results depend on collection timing, crawler scope, and dataset policies.

When using Common Crawl:

- Record the crawl index name or identifier.
- Store crawl timestamp and index source.
- Distinguish indexed URLs from retrievable snapshot content.
- Do not treat a single absence as proof a URL never existed.
- Comply with the service's terms of use and query limits.

### 4.3. Internal historical sources

Beyond public archives, organizations may possess:

- Attack surface reports from prior assessments.
- Crawler logs and URL inventory systems.
- Legacy API documentation or route diagrams.
- Approved security testing results.
- Configuration snapshots of reverse proxies, gateways, or CDNs.
- Change tickets and release history.

Internal sources must be classified by confidence, access permissions, and creation time. Do not mix sensitive internal data into shared result stores without authorization.

## 5. Collecting URLs from archives

Collection should start with narrow queries for approved domains, then expand in a controlled manner as needed. The goal is obtaining a candidate list with clear provenance, not generating as many URLs as possible.

### 5.1. Querying CDX by domain

Example read-only query for an illustrative domain:

~~~bash
curl -G 'https://web.archive.org/cdx/search/cdx' \
  --data-urlencode 'url=example.org/*' \
  --data-urlencode 'output=json' \
  --data-urlencode 'fl=original,timestamp,statuscode,mimetype,digest,length' \
  --data-urlencode 'filter=statuscode:200' \
  --data-urlencode 'collapse=urlkey'
~~~

In this example:

- Replace example.org with an authorized domain.
- The `fl` field requests metadata needed for review.
- The `statuscode:200` filter retrieves only records with a 200 status per archive data; it does not prove the URL currently still returns 200.
- `collapse=urlkey` helps reduce duplicate records by URL key in matching results.
- Queries may require pagination or date bounds depending on data volume.

Avoid broad domain queries on domains outside scope. If the source supports filtering by time, content type, or hostname, use appropriate filters to reduce irrelevant data.

### 5.2. Searching by hostname

When subdomains need inclusion, check how the source handles queries. Some services support domain-and-subdomain searches; others match exact hostnames or require wildcards. Verify source syntax before concluding result coverage.

Record separately:

- Root domain.
- Currently confirmed subdomains.
- Historical hostnames with unknown owners.
- Hostnames of external providers or platforms.

Do not automatically add every hostname appearing in archives into direct testing scope.

### 5.3. Recording provenance and timestamp

Each result set needs collection metadata:

- Operator or process executing collection.
- Domain and query conditions.
- Archive source.
- Query timestamp.
- Requested snapshot time range.
- Filters and pagination approach.
- Number of records received.
- Errors, limits, or incomplete results.

Store raw data in read-only or version-controlled form so analysis can be reproduced. Do not modify raw records during normalization; store normalized results in separate fields or datasets.

## 6. Normalizing and deduplicating URLs

Archive data often contains multiple representations of the same URL. Normalization helps compare and group results, yet the raw URL must be preserved because minor changes can alter request semantics.

### 6.1. Normalization steps

A comparison normalization key can be built by:

1. Trimming extra whitespace around records.
2. Parsing scheme, hostname, port, path, query, and fragment.
3. Lowercasing hostnames and handling IDNA consistently.
4. Stripping default ports if doing so does not lose source meaning.
5. Stripping fragments when comparing server requests, since fragments are typically client-side only.
6. Cautiously normalizing percent-encoding representations.
7. Preserving the original path and query in `raw_url`.
8. Recording `normalized_url` separately along with rationale for each transformation.

Do not automatically lowercase paths. Servers may distinguish `/Admin` from `/admin`. Do not strip trailing slashes, decode or re-encode entire query strings, or sort parameters unless you know the system treats order as insignificant.

### 6.2. Deduplication

Deduplicate at multiple levels:

- **Exact match:** identical raw URLs.
- **URL-key match:** identical URLs per the archive source's rules.
- **Content match:** snapshots sharing the same digest.
- **Route match:** identical hostname and path yet differing query or timestamp.

Do not collapse URLs with differing parameters into one single URL. Parameters can represent distinct functions or objects. Preserve parameter lists and variants in linked datasets.

### 6.3. Example post-normalization data

| Raw URL | Host | Path | Query keys | Notes |
|---|---|---|---|---|
| https://example.org/docs?lang=vi | example.org | /docs | lang | Documentation page |
| https://example.org/api/v1/orders?id=123 | example.org | /api/v1/orders | id | URL with object ID parameter |
| https://old.example.org/login | old.example.org | /login | — | Historical hostname |
| https://example.org/assets/app.js?v=4 | example.org | /assets/app.js | v | Static asset |

These URLs are illustrative examples only. Do not treat parameter values in examples as evidence of real data.

## 7. Classifying endpoints and functions

After normalization, classify URLs to determine asset types and questions to ask. Do not infer vulnerabilities solely from path names.

| Group | Common indicators | Review questions |
|---|---|---|
| Public pages | Content pages, product pages, docs | Do they belong to the current application? |
| Authentication & accounts | Login, logout, callback, reset, profile | Are legacy auth flows still in use? |
| APIs | Version, resource, data endpoints | Does the API have documentation and an owner? |
| Administration | Portal, console, management route | Is it still active and properly protected? |
| Debug & operations | Health, metrics, status, diagnostics | Does it expose operational info or belong internal-only? |
| Upload & import | Upload, attachment, import, media | Are file types and access permissions controlled? |
| Export & reporting | Export, download, report | Could old exports or data be exposed? |
| Search & query | Search, filter, query, lookup | Can parameters access out-of-scope data? |
| Webhooks & integrations | Callback, webhook, notify | Are sender origin and signatures verified? |
| Static assets | JS, CSS, image, font, source map | Are internal metadata or docs published? |
| Config & backup files | Manifest, backup, archive, config | Is there risk of exposing data or secrets? |
| Legacy endpoints | Legacy routes, old API versions, old hostnames | Are there active dependencies or replacement routes? |

Path names are solely classification signals. For example, a path containing `admin` does not prove the page is an admin panel; a path containing `debug` does not prove the endpoint leaks info. Inspect context and evidence sources.

### 7.1. Grouping by function

URLs can be grouped by:

- Hostname and application.
- Path prefix or route.
- API version.
- Content type.
- Business group.
- Environment.
- First and last appearance timestamps in archives.

Grouping helps uncover legacy routes belonging to the same function, while keeping concrete URLs intact for owner verification.

## 8. Analyzing URL parameters

Parameters help reveal how an endpoint receives input and selects objects. Archives may record parameter names, yet URL values sometimes contain personal info, tokens, or sensitive data.

### 8.1. Listing parameter names

Record parameter names by endpoint and timestamp. Common groups include:

| Parameter group | Example names | Meaning to examine |
|---|---|---|
| Object identifiers | id, user, account, order | Selects objects or records |
| Navigation | next, return, redirect, callback | Redirects after an action |
| Search | q, query, filter, sort | Data search or filtering criteria |
| Files | file, path, name, download | Selects or downloads resources |
| Pagination | page, offset, limit, cursor | Controls result sets |
| Language & UI | lang, locale, theme | Alters presentation |
| Session or auth | token, code, state, session | May contain authentication or state data |
| Integration | signature, event, source | Processes messages from other systems |

Parameter names are merely hints. Reconcile against API documentation, source code, or owners to understand actual function.

### 8.2. Protecting sensitive values

Do not copy token, code, session, email, phone number, or personal identifier values into reports. If values appear sensitive:

- Mask values and retain only parameter names and locations.
- Do not attempt to replay tokens or verification codes.
- Do not expand access into referenced data.
- Record source, timestamp, and data type minimally.
- Notify the owner or security contact per sensitive-data handling procedures.

Historical URLs may contain expired reset tokens or share links. Even so, do not assume values are harmless; treat them as sensitive data until verified.

### 8.3. Do not infer vulnerabilities solely from parameters

A URL with an `id` parameter does not prove an object-level authorization flaw. A `redirect` parameter does not prove an open redirect. A `file` or `path` parameter does not prove path traversal. These names merely help form hypotheses requiring checks via documentation, source code, or authorized testing.

Do not inject payloads, test access to other objects, or alter values on live systems without scope authorization.

## 9. Temporal analysis and change history

Timestamps help determine during which period a URL appeared and which application version it may relate to. Do not treat archive timestamps as exact endpoint creation or deletion dates; they indicate when the crawler captured the snapshot.

For each URL, you can store:

- First snapshot found.
- Most recent snapshot found.
- Number of times recorded.
- Periods with content changes.
- Status codes recorded by the archive.
- Changes in hostname, path, query, or MIME type.
- Digest or fingerprint per snapshot.

Useful questions:

- During which release phase did the URL first appear?
- Was there a transition from API v1 to v2?
- Did an old hostname redirect to a new hostname?
- When did an admin page appear and later disappear?
- Do old documents or JavaScript files reference endpoints no longer advertised?
- Did a URL reappear after a long absence?

When comparing snapshots, distinguish substantive content changes from changes caused by banners, ads, timestamps, or personalized content. Different digests do not necessarily mean endpoint logic changed.

## 10. Assessing finding confidence

Not every archive record has equal quality. Confidence assessment prevents turning an erroneous URL or third-party URL into a security finding.

Factors:

1. **Source:** is the archive reputable and the query reproducible?
2. **Timing:** does the snapshot have a clear timestamp matching the objective?
3. **Hostname:** is the domain confirmed to belong to the organization at assessment time?
4. **Response code:** is the status code reliable and consistent with content type?
5. **Content type:** does MIME type align with the inferred endpoint?
6. **Consistency:** does the URL appear across multiple snapshots or independent sources?
7. **Application linkage:** is there documentation, asset inventory, or owner confirmation?
8. **Current verification:** is current-state evidence collected within permitted scope?

Qualitative confidence tiers can be used:

| Level | Reference criteria |
|---|---|
| High | Clear URL, confirmed hostname, multiple consistent pieces of evidence, and current state verified |
| Medium | Reliable snapshot exists, yet lacks owner confirmation or current-state verification |
| Low | Single isolated record, unclear hostname, missing metadata, or potentially third-party URL |

Clearly separate observed facts from hypotheses. For example, "the archive recorded endpoint /api/v1/orders in April" is a fact; "this endpoint remains open in production" is asserted only with current evidence.

## 11. Safely verifying current URLs

After collection and classification, certain URLs require current-state verification. This step must remain within authorized scope and use low-impact methods.

### 11.1. Prioritize verification from internal sources

Before sending requests to running systems, cross-check:

- DNS and certificate inventory.
- API gateway and reverse proxy configurations.
- Routes in source code or API specifications.
- Cloud asset inventory and load balancers.
- Release history and architecture documentation.
- Legitimately collected access logs.
- Application owners or operations teams.

Internal sources can confirm an endpoint remains configured without sending direct requests.

### 11.2. If sending requests is authorized

When scope permits direct checking:

- Use hostnames and URLs confirmed in scope.
- Prefer non-state-changing requests.
- Limit frequency, timeframe, and URL count.
- Do not send personal data, tokens, or test payloads.
- Do not attempt logins or bypass authentication.
- Do not invoke create, modify, delete, upload, or transactional actions.
- Do not automatically follow redirects to out-of-scope domains.
- Stop when signs of load, errors, or unintended impact appear.
- Record timestamps, methods, response metadata, and verification limits.

HEAD requests can be useful, yet not all servers support or handle them identically to GET. A 404 response does not prove a resource does not exist in all cases; gateways may mask routes or return generic responses. A 200 response also does not prove the function is accessible to unauthorized users or vulnerable.

### 11.3. Distinguishing snapshots from current state

A snapshot may contain sensitive content no longer published. Do not use historical captures to infer current data or to access accounts, files, and functions of others. If archives store personal data or secrets, apply appropriate data protection and reporting procedures.

## 12. Prioritizing findings and handing off for handling

The purpose of archive review is producing actionable findings. Prioritize by potential impact, likelihood of current presence, sensitivity, and evidence confidence.

Evaluation factors:

| Factor | Question |
|---|---|
| Sensitivity | Does the URL relate to administration, authentication, data, or operations? |
| Likelihood of presence | Is there evidence the endpoint or config still exists? |
| Exposure level | Was the resource public or merely referenced from documentation? |
| Required privileges | What authentication, roles, or conditions does the endpoint require? |
| Impact | If the function still exists with weak controls, what could the impact be? |
| Data age | How old is the snapshot and might it have been replaced? |
| Confidence | How many independent sources and pieces of evidence support it? |
| Owner | Is there an accountable team to verify and remediate? |

Example prioritization:

- **High priority to verify:** historical URLs related to administration or sensitive data, organization-owned hostname, and signs of current presence.
- **Medium priority:** old API versions or previously published upload/export functions whose status is unclear.
- **Low priority:** old static assets, duplicate URLs, or third-party hostnames confirmed out of scope.

This is a review order, not a conclusion of vulnerability. Owners must confirm status, purpose, and safeguards before issuing a final finding.

## 13. Preserving evidence and reporting

A finding must allow others to reproduce the search without unnecessarily storing or sharing sensitive data.

### 13.1. Data fields for a finding

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Scope ID | Approved scope identifier |
| Original URL | Raw URL, sensitive values masked if needed |
| Normalized URL | URL used for grouping and comparison |
| Hostname owner | Owner or unverified status |
| Archive source | Service and index source |
| Snapshot timestamp | Time recorded by archive |
| Status / MIME | Snapshot metadata |
| Classification | Endpoint or function type |
| Parameter names | Parameter names, without sensitive values |
| Current verification | Untested, confirmed present, not found, or unclear |
| Evidence reference | Reference to permitted stored record or snapshot |
| Confidence | High, medium, or low |
| Potential impact | Impact if URL still exists with weak controls |
| Owner | Intake handling team |
| Recommendation | Proposed verification or remediation step |
| Review date | Review date and handling status |

### 13.2. Preserving evidence

- Retain query, metadata, and retrieval timestamp.
- Store raw URLs in an appropriately access-controlled area.
- Mask tokens, verification codes, and personal data in reports.
- Note whether snapshots were downloaded or only metadata inspected.
- Use hashes or digests to verify evidence files were not altered when needed.
- Restrict who can view snapshots containing sensitive data.
- Comply with data retention and deletion policies.
- Do not distribute URLs containing secrets over ordinary tickets or chat.

Reports should separate three sections: observed archive data, current verification results, and risk assessment. This structure keeps operations teams from confusing a historical URL with an active incident.

## 14. Example: discovering a legacy API endpoint

Suppose the security team is authorized to review a customer portal domain. Archive queries record multiple snapshots of an old-version API endpoint. The URL previously appeared in public JavaScript and integration docs.

Handling workflow:

1. Record URL, snapshot timestamp, status code, and MIME type from the archive.
2. Normalize hostname and path, preserving the raw URL in the evidence store.
3. Group endpoints by API version and appearance period.
4. Check internal documentation and release history to locate the owner.
5. Reconcile API gateway, source-code routes, and current logs.
6. If scope permits, verify using rate-limited, non-state-changing requests.
7. Determine whether the endpoint was removed, is still used by legacy clients, or remains exposed.
8. If still present, the owner evaluates authentication, authorization, logging, and deprecation plans.
9. Update the endpoint catalog, evidence, and handling status.

Workflow diagram:

~~~mermaid
flowchart TD
    A[Approved scope] --> B[Query archive sources]
    B --> C[Collect URLs and metadata]
    C --> D[Normalize and deduplicate]
    D --> E[Classify endpoints and parameters]
    E --> F[Assess confidence and sensitivity]
    F --> G[Reconcile inventory and owner]
    G --> H{Current verification needed?}
    H -->|No| I[Record historical finding]
    H -->|Yes and permitted| J[Safe, bounded verification]
    J --> K[Assess impact and prioritize]
    I --> L[Report and update map]
    K --> L
~~~

This example does not assert the legacy endpoint is vulnerable. Results must clearly state the archive-recorded URL, current-state evidence, and owner decision.

## 15. Tracking changes across multiple reviews

Archive reviews can be repeated periodically or after major changes. Comparing results helps identify new routes, new hostnames, disappearing legacy APIs, or reappearing functions.

When comparing two reviews:

- Keep scope and filters consistent for meaningful comparisons.
- Record archive sources and crawl time ranges.
- Distinguish newly archived URLs from newly deployed endpoints.
- Reconcile hostnames and routes against current inventory.
- Group changes by application, owner, and endpoint type.
- Investigate newly appearing sensitive URLs or reappearing old URLs.
- Update finding status and owner verification timestamps.

A URL appearing in an archive for the first time may simply be an old URL newly discovered by a crawler. Do not conclude it was newly deployed without release or configuration evidence.

Trackable metrics can include:

- Number of historical URLs collected within scope.
- Percentage of URLs normalized and classified.
- Number of hostnames with unknown owners.
- Number of historical endpoints verified for current state.
- Number of sensitive URLs requiring owner review.
- Time from discovery to owner confirmation.
- Number of legacy endpoints deprecated or removed in a controlled manner.
- Number of unresolved findings across review cycles.

Do not optimize metrics by stripping URLs from reports before understanding their state. Unverified findings should retain an unknown status and an accountable owner.

## 16. Common pitfalls

**Treating every URL in an archive as an active endpoint.** Archives record history. Verify current state before reporting an endpoint as still exposed.

**Treating a single absence as proof of non-existence.** Crawlers may not have fetched the URL or archive sources may lack snapshots. Cross-check inventory and documentation.

**Querying overly broad domains.** This can pull in many third-party URLs or out-of-scope hostnames. Constrain by domain and confirm ownership.

**Collapsing URLs solely because paths match.** Queries, hostnames, casing, and encoding can change semantics. Keep raw URLs and separate normalization rules.

**Storing sensitive parameter values.** URLs can contain tokens, verification codes, or personal info. Retain only parameter names and mask values.

**Unnecessarily downloading snapshots in bulk.** Downloads may collect personal data or sensitive documents. Prioritize metadata; inspect only necessary and authorized content.

**Automatically accessing every URL found.** URLs may lead to third-party domains or state-changing functions. Verify owner and scope before sending requests.

**Following redirects out of scope.** Snapshots or endpoints may redirect to other services. Do not automatically follow redirects without confirming authorization.

**Inferring vulnerabilities from route or parameter names.** Terms like admin, debug, id, or redirect are merely signals. Configuration evidence and authorized verification are required.

**Omitting timestamps and sources.** A URL without clear timing or provenance is hard to reproduce and easy to misinterpret. Store query metadata with findings.

**Failing to hand findings to owners.** URL lists without assignees quickly grow stale. Attach owners, verification deadlines, and handling statuses.

## 17. Archive URL review checklist

- [ ] Scope of domains, hostnames, and timeframe is approved.
- [ ] Third-party domains and hostnames are identified separately.
- [ ] Archive sources, queries, and collection timestamps are recorded.
- [ ] Snapshot metadata is retained alongside raw URLs.
- [ ] URLs are normalized without losing critical paths or queries.
- [ ] Duplicate records are handled under defined rules.
- [ ] Endpoints are classified by function and sensitivity.
- [ ] Parameter names are recorded without storing sensitive values.
- [ ] URLs showing signs of tokens or personal data are handled securely.
- [ ] Archive findings are distinguished from verified current state.
- [ ] Direct access occurs only when scope permits.
- [ ] Verification requests are bounded and non-state-changing.
- [ ] Redirects and out-of-scope resources are controlled.
- [ ] Each finding includes owner, confidence, and recommendation.
- [ ] Evidence has provenance, timestamp, and appropriate access controls.
- [ ] Results are reconciled with inventory and updated periodically.

## 18. Required outputs

A quality archive URL review should produce:

1. **Scope statement:** approved domains, hostnames, timeframe, sources, and limits.
2. **Raw dataset:** URLs and archive metadata with provenance and query timestamps.
3. **Normalized URL list:** raw URLs, normalization keys, duplicate groups, and variants.
4. **Endpoint catalog:** function types, hostnames, paths, parameters, and recorded timestamps.
5. **Sensitive URL list:** items needing owner verification, with sensitive values masked.
6. **Current-state reconciliation table:** inventory, configs, logs, or safe verification results.
7. **Prioritized findings list:** evidence, confidence, potential impact, and owner.
8. **Limitations report:** sources lacking data, unowned hostnames, and unverified URLs.
9. **Monitoring plan:** review cadence, result comparison method, and update workflow.

These outputs turn historical data into actionable information for attack surface management. When an old URL is discovered, teams need to know which application it belongs to, who is accountable, what its current status is, and what evidence supports the conclusion. When these answers are recorded consistently, organizations can detect forgotten assets, eliminate unnecessary endpoints, and track attack surface changes while keeping discovery within authorized scope.
