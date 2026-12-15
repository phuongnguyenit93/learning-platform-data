# Public page: inventorying public web pages and the interactive surface

A **public page** is a web page or route that users can access from the Internet without prior internal authorization. A public page can be an informational page, product page, documentation, status page, login page, contact form, search page, file upload page, or part of a customer service portal. Some pages allow open viewing of content while providing functions to submit data or initiate business workflows.

In web attack surface management, inventorying public pages helps identify which pages are published, how users interact with them, what data is received or displayed, which backend services sit behind them, and which third-party components are loaded into the browser. A public page is not just HTML content. A single page can invoke multiple APIs, load scripts from CDNs, submit forms to backends, set cookies, redirect to identity providers, or embed external content.

A **public page inventory** is a structured catalog of public web pages and routes along with their URLs, purposes, owners, content types, interactive behaviors, data, protective controls, dependencies, and lifecycle status. This catalog helps teams understand the surface visible to and interactive for Internet users, discover legacy pages or unmanaged functionality, and prioritize reviewing points that can affect data and services.

## 1. Why inventory public pages?

Public pages are often the first point of contact between users and the system. A page that only displays information may carry lower risk than a form accepting input, a file upload function, or a login page. Even so, a static content page can load third-party scripts, set cookies, redirect users, or leak information through metadata and cache configurations.

Inventorying public pages helps an organization:

- Know which pages and URL routes are published on the Internet.
- Find test pages, legacy pages, campaign microsites, or hostnames without owners.
- Identify forms, search functions, file uploads, logins, and data-intake points.
- Link pages to APIs, backends, CDNs, CMSs, databases, and third-party services.
- Assess displayed data, transmitted data, and information that may be stored in the browser.
- Review web security configurations such as HTTPS, cookies, security headers, CSP, and caching.
- Track content, scripts, libraries, and endpoints changing over time.
- Assign responsibility to the right team when obsolete pages or features are discovered.

A website may have hundreds of pages, yet only a handful create sensitive interactions. Therefore, the catalog must record both page scope and page functionality to prioritize by impact rather than merely counting URLs.

## 2. Classifying public pages and routes

Before collecting fine-grained details, classify pages by purpose and how users interact with them. A single URL may belong to multiple categories; for instance, a login page is both a public page and the starting point of an authentication workflow.

| Page category | Examples | Points of attention |
|---|---|---|
| Informational content | Home page, company overview, product pages | Published content, external links, scripts, and metadata |
| Editorial content | News, blog, articles, campaign pages | CMS, user-generated content, media files, and publishing history |
| Public documentation | API docs, guides, FAQs, knowledge bases | Technical details, old versions, examples containing sensitive data |
| Account and authentication | Login, registration, forgot password, email verification | Authentication, sessions, tokens, anti-automation, and account recovery |
| Forms | Contact, quote request, newsletter signup, feedback | Input data, storage, anti-spam, and forwarding to other systems |
| Transactions and actions | Ordering, checkout, scheduling, lookups | Authorization, integrity, duplicate submission protection, and business data |
| Search and filtering | Product search, content lookup, category filtering | URL parameters, backend queries, returned data, and resource limits |
| Upload / download | Document upload, report download, software download | File types, sizes, storage, access permissions, and distributed content |
| Status and support | Status pages, help pages, support portals | Operational information, ticket data, and support integrations |
| Redirects and callbacks | OAuth callbacks, redirects, verification links | Redirect targets, transaction state, and source verification |

Classification should describe actual functionality. A page named `/contact` may merely display an email address, or it may host a form storing data in a CRM. The two cases have different interactive surfaces and protection requirements.

## 3. Defining scope and discovery sources

Before inventorying, confirm which domains, subdomains, websites, web applications, and environments are in scope. Distinguish assets directly managed by the organization from pages hosted or operated by vendors. A page being linked from the main website does not automatically prove that every component behind it falls within testing scope.

### 3.1. Internal sources

Sources that should be used include:

- Service catalogs, CMDBs, application inventories, and architecture diagrams.
- DNS zones, CDNs, load balancers, reverse proxies, WAFs, and API gateways.
- CMSs, content repositories, static site generators, and routing configurations.
- IaC, deployment manifests, CI/CD pipelines, and artifact registries.
- Sitemaps published by the website or generated during the build process.
- Approved web access logs, analytics, and telemetry.
- Campaign records, release tickets, and content owner lists.

Internal sources help determine purpose, status, and ownership. However, declarative configs may not reflect pages created manually in a CMS or dynamic routes generated by the application.

### 3.2. User-perspective observation

You can start from the home page, menus, footers, sitemaps, and navigation links to compile a URL list. Browsing pages within permitted scope helps identify real behaviors such as forms, download links, redirects, embedded content, and API calls. Record the authentication state required to view a page; do not attempt to access private areas or data outside scope.

### 3.3. Logs and usage data

Access logs and analytics can show which URLs are accessed, HTTP methods, response codes, referrers, and usage trends. Personal data must be handled per internal policy, minimizing identifying details and using only necessary data. URLs may contain tokens or sensitive data in query strings; do not copy raw values into the inventory or routine reports.

Absence of hits in logs does not prove a page does not exist. A page may be rarely used, appear only during campaigns, or be accessed via links absent from menus. Reconcile with the CMS, routing, and owners before drawing conclusions.

### 3.4. Sitemaps and robots.txt

XML sitemaps list URLs the website wants search engines to discover. `robots.txt` gives instructions to crawlers on which paths should or should not be crawled. Both files are useful as clue sources, but neither is a complete catalog nor an access control mechanism.

Do not place secrets or sensitive information in sitemaps. Do not rely on `Disallow` in `robots.txt` to protect administrative pages or private data; resources must be protected with server-side authentication and authorization.

## 4. Collecting and normalizing URLs

A single page can have multiple equivalent URLs due to query strings, letter casing, trailing slashes, languages, campaign parameters, or aliases. Before aggregating metrics, normalize URLs to reduce duplicate records while preserving meaningful differences.

Fields to consider:

- Scheme and hostname, including HTTPS and subdomains.
- Path and route pattern, for example `/products/{productId}`.
- Query parameters that affect content or behavior.
- HTTP method if the URL represents an interactive endpoint.
- Language, version, or tenant if the application supports multiple scopes.
- Response status, redirect chains, and observation timestamp.
- Discovery source and associated owner or service.

Do not strip all query parameters mechanically. `utm_source` may serve analytics only, whereas `page`, `sort`, `category`, or `returnUrl` can alter behavior. Parameters that may contain sensitive data must be masked or removed when saving sample URLs.

### 4.1. Static and dynamic routes

Static pages have fixed URLs such as `/about` or `/privacy`. Dynamic pages can be generated from templates and data, such as `/products/12345`, `/articles/security-basics`, or `/users/{id}`. For dynamic routes, store the route pattern and sanitized examples rather than creating a separate record for every ID.

For object-based routes, determine which data is publicly displayed and which requires authentication. Do not assume an unguessable URL is private. Access permissions must be enforced server-side for every object and action.

### 4.2. Single-page applications and dynamically loaded content

A single-page application (SPA) can display multiple screens via client-side routing without reloading the HTML document. Some views only appear after calling an API or selecting a specific state. Therefore, the inventory must record browser-side routes, invoked APIs, and conditions for rendering content.

For dynamically loaded content, distinguish public routes from APIs requiring authentication. A public HTML page could call an API returning private data if backend permission checks are incomplete. Conversely, an API may be properly protected even when the browser route displays a generic UI shell.

## 5. Inventorying interactive points and data

Interactive points are components that allow users to submit data, change state, or trigger system actions. These points typically require deeper review than read-only pages.

### 5.1. Forms and input fields

For each form, record its purpose, data fields, submission method, target destination, authentication requirement, anti-spam mechanism, and post-submission messaging. Examples include contact, signup, search, feedback, ordering, and support requests.

Pay special attention to personal data, payment data, file attachments, login credentials, and free-text fields. Check whether data is validated server-side along with size limits, data types, and submission rates. Hiding a field in the UI does not replace backend validation.

### 5.2. Search, filters, and URL parameters

Record parameters that can affect queries or responses, such as search keywords, category codes, filters, sorting, and pagination. Identify result count limits, input handling, data access permissions, and content rendering. Redirect parameters such as `next`, `return`, or `redirect` require target validation rules to avoid sending users to untrusted websites.

### 5.3. File uploads and user-generated content

Upload or comment pages can accept files, images, HTML content, or user-supplied text. The inventory must record accepted file types, size limits, storage location, scanning and processing methods, download permissions, and retention duration.

User-generated content may be rendered back onto public pages. Identify context-appropriate output encoding, appropriate content moderation, edit/delete permissions, and mechanisms to handle malicious content. Do not render untrusted content directly in HTML or script contexts.

### 5.4. Login, registration, and account recovery

Login, registration, email verification, password reset, and authentication callback pages are critical entry points. Record the identity provider, protocol, redirect URI, cookies, sessions, tokens, and recovery steps. Check whether error messages disclose account existence, rate/retry limiting mechanisms, and session revocation capabilities.

A public login page does not mean the functionality behind it is public. The inventory must separate the presentation layer, authentication endpoints, and resources accessible to users after login.

## 6. Browser-side resources and third-party dependencies

Web pages typically load many components beyond the primary HTML. These dependencies also affect the attack surface because code running in the browser can access the DOM, read page data, and issue network requests with the origin's privileges.

Record the following categories:

- JavaScript bundles, frontend libraries, and frameworks.
- CSS, fonts, images, videos, and downloadable documents.
- Analytics, advertising, chat, map scripts, and embedded widgets.
- Tag managers and campaign tracking tools.
- CDNs, third-party APIs, and verification or anti-bot services.
- iframes, embeds, and content from external sources.

For each critical dependency, record the domain, purpose, internal owner, transmitted data, loading mechanism, and update process. Minimize unnecessary scripts; prefer trusted sources, managed versions, and change controls. For third-party scripts, evaluate Content Security Policy (CSP), Subresource Integrity (SRI) where appropriate, and vendor assessment requirements.

A script loaded from an external domain can change without redeploying the main website. Therefore, know who manages tag managers, vendor accounts, and embed configurations. Do not place secrets or sensitive data in browser-side variables because users can inspect them.

## 7. Assessing security configuration of public pages

The inventory should record critical controls and verification status. The objective is to identify what needs deeper inspection, not to conclude safety merely from the presence of a header.

| Item | Aspects to review | Significance |
|---|---|---|
| HTTPS and TLS | Valid certificates, HTTP-to-HTTPS redirects, appropriate TLS configuration | Protects data in transit and authenticates the server |
| Security headers | HSTS, CSP, frame-ancestors or X-Frame-Options, X-Content-Type-Options, Referrer-Policy | Reduces certain browser risks and restricts unintended behavior |
| Cookies | Secure, HttpOnly, SameSite, Domain/Path scope, lifetime | Reduces risk of leaking or sending cookies in wrong contexts |
| Cache | Cache-Control, CDN policy, personalized content | Prevents inadvertently caching private or sensitive data |
| CORS | Allowed origins and credential policy | Restricts which web origins can read API responses |
| CSP and scripts | Script sources, inline code, nonces/hashes, third parties | Reduces risk of unauthorized script execution |
| Error handling | Error messages, stack traces, debug data | Prevents disclosing configuration and internal details |
| Content and metadata | Source maps, comments, file metadata, sample data | Prevents publishing technical details or unintended data |
| Redirects | Redirect targets and callbacks | Restricts redirecting to untrusted sources |
| Logging | Access and sensitive-action logs, data masking | Supports detection without storing unnecessary secrets |

Headers must be evaluated according to page type and architecture. For example, a CSP suitable for a page with complex scripts must be deployed and tested so it does not break functionality; CORS only controls whether browsers allow cross-origin response reads and is not an API authentication mechanism. `robots.txt` and hiding links likewise do not replace authentication or authorization.

## 8. Linking public pages to backend APIs and assets

A single page may call multiple APIs, use identity services, write data to a CMS or database, and forward requests to vendors. Storing only the page URL makes it difficult for teams to understand the impact of a defect or change.

Model relationships across these dimensions:

- Which CDN, web server, CMS, or application serves the page or route.
- Which endpoints/APIs scripts or forms send requests to.
- Which identities, permissions, and data the APIs use.
- Where uploaded files are stored and who can read them back.
- Which domains or vendors provide embedded content.
- Which DNS, certificates, WAFs, API gateways, and authentication services the page depends on.
- Which teams manage content, source code, configuration, and releases.

Example flow of a quote request page:

```mermaid
flowchart LR
    VISITOR[Visitor] --> PAGE[Public quote page]
    PAGE --> FORM[Form and input validation]
    FORM --> API[Quote API]
    API --> CRM[(CRM / Lead database)]
    API --> NOTIFY[Notification service]
    PAGE --> TAG[Analytics / Tag manager]
    PAGE --> CDN[CDN and static assets]
    API --> LOG[Audit and application log]
```

The diagram shows that a public page can submit data to an API and CRM while loading analytics scripts and assets from a CDN. During assessment, determine what data is sent to each destination, whether it is approved, and who is accountable for each component.

## 9. Prioritizing pages and functionality for review

Not all public pages carry equal risk. You can prioritize using the following factors:

- **Reachability:** Is the page accessible from the Internet, and are there hidden routes or legacy endpoints?
- **Interactivity:** Does the page accept input, upload files, execute transactions, or alter state?
- **Data:** Does the page handle personal data, account information, payment data, or internal data?
- **Privileges and impact:** Can the page trigger business actions, call privileged APIs, or affect multiple users?
- **Dependencies:** Does the page use third-party scripts, a CMS, plugins, or critical APIs?
- **Control status:** Are HTTPS, appropriate authentication/authorization, security headers, logging, and clear ownership present?
- **Lifecycle:** Does the page have old versions, no owner, an ended campaign, or a retired backend?

For example, login pages and file upload forms typically warrant closer review than static informational pages. A public documentation page can have significant impact if it contains internal endpoints, valid sample tokens, or operational details not approved for publication. Prioritization must be based on evidence and real context.

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Unexpectedly public admin or debug page | Exposure of privileged functionality or operational details | Verify owner, exposure, and permissions; restrict access as designed |
| Form accepting data without server-side validation | Malformed data or invalid actions reaching the backend | Review validation, rate limits, anti-spam, and data handling |
| Personalized page with public caching | User data may be delivered to the wrong user | Check cache keys, Cache-Control, and CDN configuration |
| Third-party script without a clear owner | External code could alter page behavior | Verify source, purpose, administrative permissions, and necessity |
| Old page with active endpoints or forms | Unmaintained backend still accepting requests | Verify dependencies, retire routes, and revoke integrations per process |
| Public debug info or source maps | May disclose structure and implementation details | Review published content and adjust the build process |
| Arbitrary-target redirect | Users could be sent to untrusted websites | Restrict targets using an allowlist or appropriate verification mechanism |

## 10. Scoped testing and verification

Testing public pages must follow approved domains, hostnames, environments, and permissions. Before executing, confirm the approver, schedule window, methodology, load limits, test data, and incident contact.

Safe verification steps may include:

1. Reconcile the URL list against sitemaps, CMS, routing, DNS, and the service catalog.
2. Browse pages in scope using approved accounts or access states.
3. Record routes, forms, links, redirects, loaded assets, and invoked endpoints.
4. Inspect headers, cookies, TLS, caching, and browser configuration via appropriate read requests.
5. Verify owners and purposes of scripts, iframes, APIs, and third-party integrations.
6. Use test data for forms and actions that could create records or trigger notifications.
7. Compare observations against configurations and logs, noting limitations and observation timestamps.

Do not submit real user data, execute real transactions, upload dangerous files, or generate high request volumes in production without prior approval and safeguards. Do not attempt to access other users' personal data to prove authorization defects. If sensitive data exposure is discovered, collect only minimal evidence and escalate via the incident handling process.

## 11. Lifecycle and change tracking

Public pages change when content teams publish new posts, development teams add routes, marketing launches campaigns, or vendors update widgets. The inventory must be updated alongside publishing and release workflows.

A reference lifecycle includes:

1. **Proposal:** define page purpose, audience, owner, and data types.
2. **Design:** document routes, forms, APIs, scripts, redirects, content, and security requirements.
3. **Approval:** confirm publication authorization, third-party dependencies, and data scope.
4. **Release:** link the URL to build artifacts, CDN/WAF configuration, and backend services.
5. **Operation:** monitor traffic, errors, content changes, and anomalous behavior.
6. **Review:** confirm whether the owner, functionality, endpoints, and dependencies are still needed.
7. **Decommissioning:** remove routes, content, forms, tokens, DNS, and related integrations; handle data per retention policy.

Changes to track include new URLs, removed routes, new forms, new data fields, changed target APIs, new third-party scripts, CSP changes, new redirects, cache policy changes, and hostnames becoming public. Comparing snapshots over time helps detect out-of-band changes or unretired legacy pages.

Metrics that can track quality:

- Percentage of critical public pages with confirmed owners.
- Percentage of critical routes with interaction and data classification.
- Number of public pages or endpoints missing from the inventory.
- Number of forms and upload points reviewed.
- Number of third-party scripts or integrations without an owner.
- Number of obsolete or unnecessary pages still active.
- Time from new route appearance to inventory recording.
- Percentage of public page changes with appropriate documentation and approvals.

Metrics require clear scope, data sources, and denominators. If a sitemap covers only part of a website, the percentage of reviewed URLs based on the sitemap cannot represent all public pages.

## 12. Example public page record

The example below describes a quote request page. Values are solely for illustrating inventory structure.

```yaml
public_page:
  id: WEB-PAGE-QUOTE-001
  url: https://www.example.com/request-quote
  route: /request-quote
  service: public-website
  purpose: Collect quote requests from prospective customers
  environment: production
  ownership:
    content_owner: marketing-operations
    technical_owner: web-platform
  classification:
    page_type: interactive-form
    criticality: medium
    data: contact-and-business-requirements
  exposure:
    access: public
    protocol: HTTPS
  interactions:
    - type: form-submit
      method: POST
      destination: quote-api
      server_side_validation: required
      rate_limit: enabled
  dependencies:
    - cdn-static-assets
    - analytics-tag-manager
    - crm-integration
  controls:
    security_headers: reviewed
    cookie_policy: reviewed
    cache_policy: no-store-for-personalized-response
    logging: centralized
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: sitemap-cms-and-runtime-review
    validation_status: owner-confirmed
```

During verification, check which API the form actually submits to, what data is passed to the CRM, what information analytics scripts receive, and whether responses are cached unintentionally. Values in the record must be checked against runtime configurations; a `reviewed` field does not substitute for concrete evidence.

## 13. Public page inventory checklist

- [ ] In-scope domains, subdomains, websites, and environments are confirmed.
- [ ] Content, documentation, login, form, search, upload, and transactional pages are categorized.
- [ ] Each critical route has a URL or route pattern, purpose, and owner.
- [ ] Query parameters and redirects affecting behavior are recorded.
- [ ] Forms, input fields, received data, and backend targets are identified.
- [ ] Dependent APIs, CDNs, CMSs, storage, and services are linked.
- [ ] Scripts, iframes, tag managers, and third-party integrations have owners and purposes.
- [ ] HTTPS, cookies, security headers, CSP, CORS, and caching are reviewed appropriately.
- [ ] Admin, debug, staging pages, and legacy endpoints are identified.
- [ ] Sitemaps and robots.txt are used only as clue sources, not as access controls.
- [ ] Logs and analytics are used according to sensitive data minimization principles.
- [ ] Active testing has clear scope, approvals, and impact limits.
- [ ] Changes to URLs, content, forms, APIs, and scripts are updated across the lifecycle.
- [ ] Obsolete pages are retired per process with related dependencies addressed.

## Conclusion

A public page inventory describes public web pages along with their routes, interaction points, data, dependencies, and owners. Combining CMS sources, routing, DNS, CDNs, API gateways, logs, and user-side observations helps uncover both known pages and overlooked endpoints. By classifying by functionality and impact, linking pages to backend APIs and services, inspecting browser configurations, and tracking lifecycle changes, organizations can prioritize protecting critical web touchpoints and maintain an accurate public surface.
