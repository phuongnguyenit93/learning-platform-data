# Deprecation Schedule and Client Notifications

In the **Versioning and Deprecation** chapter of the `SECURITY_API_SECURITY` module, discontinuing support for an API version must be managed as a change affecting both security and business workflows. An old endpoint may remain live because clients have not upgraded yet, but extending support indefinitely increases operational costs, preserves weak authentication mechanisms or outdated parsers, and makes it harder for teams to remove unsafe behavior.

**Deprecation** is the announcement that an API, version, endpoint, field, or behavior is no longer recommended and may be removed in the future. **Sunset** is the point in time when an API or resource is scheduled to stop operating. These two concepts must be distinguished: deprecation starts the transition period; sunset marks the deadline for clients to complete migration.

A good deprecation schedule must answer: which components are affected, which clients are using them, what alternative to migrate to, how much time remains, who is responsible for support, and how the system will respond after the sunset date. The goal is to give clients enough information to upgrade on schedule while enabling the organization to retire old versions on time and reduce the attack surface.

## Why Is Deprecation Part of API Security?

Old APIs may contain risks that newer versions have fixed:

- Old authentication mechanisms accept weak tokens, outdated algorithms, or insecure credential transmission methods.
- Old endpoints lack object-level authorization, tenant checks, or consistent validation.
- Old schemas allow sensitive fields to be overwritten, return excessive data, or use inappropriate data types.
- Parsers, TLS libraries, signing algorithms, or dependencies are past security end-of-life.
- Body, pagination, timeout, or rate limits are insufficient to prevent resource abuse.
- URL structures or backward-compatible behaviors force the system to maintain a code branch that is no longer thoroughly tested.

For example, `POST /v1/transfers` might allow clients to pass `ownerId` in the body and have the server trust that value. Version `v2` derives the owner from the authenticated principal and checks permissions on the source account. If `v1` continues to be maintained indefinitely, the authorization flaw persists even though `v2` is more secure.

Deprecation must not be viewed merely as changing URLs. A change can affect semantics, access permissions, returned data, retries, idempotency, error states, resource limits, or storage requirements. Those differences must be clearly documented in the migration guide and communicated to clients.

## Distinguishing Lifecycle Milestones

An API lifecycle policy should clearly define states and transition conditions:

| State | Meaning | Client Action |
|---|---|---|
| Active | Version is under normal support | New integrations may use it per current documentation |
| Deprecated | End-of-support plan has been announced | New integrations discouraged; existing clients begin migration |
| Sunset announced | Stop-service date has been set | Complete upgrade before deadline; monitor notices and usage |
| Read-only / restricted (if applicable) | Pre-announced restricted phase | Only explicitly stated operations allowed, e.g., reading data for reconciliation |
| Retired | No longer provided | Requests to the old API are rejected per published policy |

`Deprecated` and `Sunset announced` can be combined into one process if the sunset date is already known at announcement time. What matters is that status remains consistent across documentation, portals, response headers, dashboards, and support communications.

Milestones do not need to be identical for all API types. Public APIs with many uncontrolled clients often require longer windows than internal APIs with clear owners. Endpoints handling sensitive data or actively exploited vulnerabilities may require a shortened schedule and immediate mitigations. Transition durations must be based on risk, impact level, service contracts, and the ability to contact clients.

## Building a Deprecation Policy

### 1. Define the Exact Scope Being Discontinued

Notices must identify one or more of the following targets:

- API version: e.g., `/v1` or a version selected via media type.
- Specific endpoint and HTTP method: e.g., `POST /v1/transfers`.
- Field or parameter: e.g., `legacyAccountNumber` in the request.
- Enum value or state: e.g., legacy `PENDING_REVIEW` status replaced by a new state machine.
- Authentication or signature mechanism: e.g., an API key type or signing algorithm about to be retired.
- Behavior: e.g., the server no longer automatically retries a write operation.
- SDK, webhook schema, or callback version.

Do not state vaguely “API v1 will be removed soon” if only certain endpoints are affected. An ambiguous scope leaves clients unsure what to change and easily leads to incomplete upgrades.

### 2. Choose the Replacement Version and Describe Differences

Every notice needs a concrete migration target: new version, replacement endpoint, corresponding SDK, or alternative workflow. If no replacement exists yet, clearly state what clients must do and which team can provide support.

The migration guide should list differences by category:

| Change Category | Details to Describe |
|---|---|
| URL and method | New routes, new methods, or how to select the API version |
| Authentication | Scopes, audience, token claims, key rotation, or new signatures |
| Authorization | New permissions, tenant/owner conditions, and per-object permissions |
| Request schema | Removed/renamed fields, required fields, types, and new limits |
| Response schema | Added/removed fields, enums, pagination, and error formats |
| Business semantics | Changes to states, processing order, calculations, or side effects |
| Reliability | Timeouts, retries, idempotency, rate limits, and consistency |
| Data handling | Retention periods, masking, encryption, or data no longer returned |

For security changes, explain the new behavior and rationale at the level clients need to know. Do not disclose exploit details, secrets, internal configurations, or information that could help attack the old version.

### 3. Set Evidence-Based Transition Timelines

A deprecation schedule must include the announcement date, deprecation start date, sunset date, reminder milestones, and actual end-of-support date. A sample schedule for a public API might look like this:

| Reference Milestone | Activity |
|---|---|
| T-180 days | Announce deprecation, migration guide, and replacement version; open support channels |
| T-120 days | Send direct notices to clients with active usage; provide SDKs and migration examples |
| T-90 days | Remind unmigrated clients; share dashboards or reports of endpoints in use |
| T-30 days | Final deadline notice; confirm plans with high-traffic or business-critical clients |
| T-7 days | Final reminder and check readiness and approved exceptions |
| T0 | Stop serving as planned; return consistent error responses and record metrics |

This is a reference schedule, not a mandatory timeline for every API. For internal APIs, shorter windows can be used if each consumer has an owner and clear release schedule. For external clients with long certification, procurement, or deployment cycles, factor those dependencies into the notice period.

Avoid changing the sunset date repeatedly without reason. If an extension is unavoidable, announce the new date, cause, affected clients, and impact on support plans. If it must be shortened due to a security incident, clearly state urgent actions and temporary mitigations clients must take.

### 4. Define Exception Rules

Some clients may miss the migration deadline due to third-party dependencies or operational constraints. Exceptions should only be approved when the following exist:

- Client name, application/client ID, and accountable owner.
- Endpoints, versions, and data flows covered by the exception.
- Justification, residual risk, and compensating controls.
- Expiration date, migration milestones, and approver.
- Method to revoke access or block traffic when the exception expires.

Do not create indefinite exceptions solely because a client has high traffic. Critical clients need a clearer migration plan, not permanent permission to use an outdated version. If the old version has a severe, actively exploited vulnerability, exceptions must not override mandatory remediation.

## Notifying Clients

### 1. Maintain a Contactable Client List

To notify the right people, the system must know who is calling the API and who owns that integration. Depending on the model, you can use:

- OAuth `client_id`, API key ID, or credential ID (store identifiers only, never store secrets for reporting).
- Application name, organization/tenant, environment, and technical owner.
- Email or contact registered for operational notifications.
- Endpoints/versions used and timestamp of most recent request.
- Business criticality and agreed support channel.

Do not rely solely on `User-Agent`, IP, or self-reported strings to identify clients, as these values can be missing, volatile, or spoofed. If clients cannot be identified, improve onboarding and application registration; do not collect excessive personal data merely to send notifications.

### 2. Use Multiple Notification Channels

Deprecation information should appear where clients are likely to see it:

- Developer portal and API status page.
- Changelogs, release notes, and OpenAPI documentation.
- Email to the application owner's registered contact.
- Dashboards showing usage by version and endpoint.
- SDK warnings or notices in admin tools, if an appropriate mechanism exists.
- Support channels or account managers for clients with contracts and critical business flows.
- HTTP response headers during the deprecation phase, if supported by protocol and infrastructure.

Do not send one client's sensitive data to another client. Dashboards or emails must scope data by the application owner's and tenant's permissions. Do not include tokens, request bodies, or personal data in deprecation reports.

### 3. Required Notification Content

An actionable notification should include:

1. Name of the deprecated API/version/endpoint or field.
2. Deprecation start date and sunset date with explicit timezone (prefer UTC in technical documentation).
3. Reason at an appropriate level, e.g., security upgrade, contract change, or endpoint consolidation.
4. Replacement version and link to the migration guide.
5. Specific changes in requests, responses, permissions, and semantics.
6. How to verify whether an application is still calling the old API.
7. Instructions for testing and confirming successful migration.
8. Support contact, exception request process, and submission deadline.
9. Post-sunset behavior, including status/error responses and recovery options (if any).

Avoid phrases like “please upgrade soon” without stating deadlines and next steps. Clients need to know exactly what must be completed and how to confirm it.

### 4. HTTP Response Headers Supporting Notifications

Two useful HTTP standards are `Deprecation` and `Sunset`:

- **Deprecation** is defined in RFC 9745. Its value is a Structured Field Date representing when the resource was deprecated as a Unix timestamp prefixed with `@`.
- **Sunset** is defined in RFC 8594. Its value is an HTTP-date for when the resource is expected to become unavailable.
- `Link` with relation `deprecation` can be used to point to explanatory documentation and migration guides.

Illustrative response example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798675200
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://developer.example.com/deprecations/transfers-v1>; rel="deprecation"
Cache-Control: no-store
```

The timestamp and date in the example only illustrate syntax; in implementation, replace them with approved timestamps and ensure both headers refer to the actual schedule. `Deprecation` signals deprecated status, whereas `Sunset` signals the planned end of operation. If a sunset date has not been set, do not fabricate a dummy date just to populate the header.

Headers are supplementary signals. Proxies, caches, or clients may not surface or process them, so portals, emails, changelogs, and dashboards remain necessary. Do not rely on headers to replace contractually committed notification obligations.

## Measuring Usage and Readiness

You cannot safely decide on a sunset time without knowing which clients still use the old API. Telemetry should be designed before announcing deprecation.

### 1. Collecting Usage in a Controlled Manner

Useful metrics include:

- Request counts by version, endpoint, method, and client ID.
- Timestamp of each client's most recent successful request.
- Error and retry rates after clients begin migration.
- Percentage of requests still using fields or behaviors scheduled for removal.
- Number of clients confirmed migrated, migrating, or unresponsive.
- Traffic from clients with unidentified owners.

Use stable, pseudonymous client identifiers where appropriate and apply suitable retention. Avoid placing full URLs that may contain sensitive IDs, request bodies, tokens, or personal data into metric labels. High cardinality from arbitrary client IDs can also inflate telemetry costs; apply limits and use an appropriate reporting system.

### 2. Distinguishing No Traffic from Unobserved Traffic

A client that generates no requests for 30 days has not necessarily stopped using the API. It could be a seasonal integration, quarterly batch, or failover flow that runs only during incidents. Combine:

- An observation window long enough for business cycles.
- Direct confirmation from application owners.
- Batch schedules, seasonal events, and registered dependencies.
- Gateway, service mesh, and application logs to identify blind spots.
- Synthetic tests for critical flows, where appropriate.

Do not treat missing metric data as proof that a client has migrated. Dashboards should distinguish `no observed usage`, `unknown client`, and `confirmed migrated`.

### 3. Defining Sunset Readiness Criteria

Before the sunset date, confirm the appropriate conditions:

- Owned clients have been notified and given sufficient transition time.
- Critical clients have confirmed migration or hold valid exceptions.
- The replacement version is stable, with documentation and SDKs available.
- Contract tests, security tests, and production smoke tests have passed.
- No legitimate traffic remains, or remaining traffic has been assessed and handled via exceptions.
- Support teams, on-call staff, dashboards, and runbooks are prepared for end-of-service.
- A rollback or recovery plan exists within technical and data policy constraints.

Do not set a universal “zero traffic for 24 hours” rule for every API. The observation window must reflect the endpoint's business cycle and risk level.

## Migration Example from API v1 to v2

Suppose the old API accepts the account owner from the request body:

```http
POST /v1/transfers
Authorization: Bearer <token>
Content-Type: application/json

{
  "ownerId": "user-123",
  "sourceAccountId": "acc-100",
  "destinationAccountId": "acc-200",
  "amount": "250000.00"
}
```

API v2 derives the owner from the authenticated identity and checks permissions on the account:

```http
POST /v2/transfers
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: 7a13f9a2-8d21-4a3f-a2b1-6f32e1d40a10

{
  "sourceAccountId": "acc-100",
  "destinationAccountId": "acc-200",
  "amount": "250000.00",
  "currency": "VND"
}
```

The migration guide must clearly state that `ownerId` was removed and the server derives the principal from the authenticated token; the client must have transfer permissions on the source account; `currency` is now a required field; and write requests require an idempotency key under the new rules. If response or error schemas also change, provide corresponding examples.

Clients should test at least these cases: valid token lacking permission on the source account, account belonging to another tenant, amount outside limits, resent idempotency key, and timeout occurring after the server has received the request. These tests verify that migration does not unintentionally alter financial semantics or reintroduce authorization flaws.

## Behavior At and After the Sunset Date

Before the sunset date, the server can continue serving the old API within published policy limits while adding deprecation/sunset headers. Structured warnings may be added to responses, but existing schemas must not be changed in a way that breaks old client parsing.

On the sunset date:

- Reject requests to retired endpoints/versions with consistent behavior.
- `410 Gone` can be returned when a resource has been permanently removed and you want to express that status clearly; use a machine-readable error body with an error code and migration documentation link.
- Do not return stack traces, internal configurations, credential details, or backend system details.
- Do not automatically forward write requests from v1 to v2 if semantics, authorization, or idempotency differ. Silent proxy forwarding can alter side effects and cause business errors.
- Record rejected request counts by client ID and endpoint for investigation, without logging sensitive payloads.

Post-sunset error example:

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Link: <https://developer.example.com/migrations/transfers-v2>; rel="deprecation"
Cache-Control: no-store

{
  "type": "https://developer.example.com/problems/api-retired",
  "title": "API version retired",
  "status": 410,
  "code": "API_VERSION_RETIRED",
  "detail": "This API version is no longer available. Migrate to v2."
}
```

Error messages must contain enough detail for clients to handle them programmatically and find documentation, without exposing internal security rationales. `410 Gone` is appropriate when signaling that the endpoint was removed; organizations must still define exact behavior per the API contract and account for gateways, caches, and client retries. Do not let clients infinitely retry a retired request.

## Testing and Operating the Deprecation Schedule

The deprecation schedule itself must be tested like a product change:

| Scenario | Expected Outcome |
|---|---|
| Client calls deprecated version | Request still follows support policy; response has accurate deprecation headers and link |
| Sunset date not yet announced | No fabricated or inconsistent sunset date is emitted |
| Client lacks registered contact | Dashboard flags owner as unknown and generates inventory follow-up work |
| Client has seasonal traffic | Do not conclude migration is complete just because a short observation window shows no requests |
| Client calls old endpoint after sunset | Receives published machine-readable error with no side effects |
| Client sends write request with retry | Idempotency and semantics are preserved; no off-contract route forwarding |
| Exception expires | Alerts trigger and approved revocation policy executes |
| Sunset date changes | Portal, headers, emails, dashboards, and documentation are updated together |
| Metrics contain invalid or high-cardinality client IDs | Telemetry system enforces bounds and handles safely |
| Old API has severe vulnerability | Shortened timeline, mitigation, or emergency blocking workflow activates |

Track metrics: number of clients still using the old version, weekly migration rate, remaining request volume, exception count, clients with unknown owners, post-sunset error counts, and support request resolution time. Dashboards must support filtering by client, tenant, version, endpoint, and environment without exposing other clients' data.

## Common Mistakes

- Posting only a public changelog without notifying registered application owners.
- Announcing a sunset date before a replacement version or migration guide exists.
- Using `User-Agent` or IP as the sole client identifier.
- Treating a short period of zero traffic as proof that clients have stopped using the API.
- Sending deprecation warnings by adding arbitrary fields to responses parsed strictly by clients.
- Changing the sunset date in one place while forgetting to update headers, portals, or dashboards.
- Continuously extending exceptions without owners, mitigations, and expiration dates.
- Automatically forwarding write requests to a new version even though semantics or access permissions changed.
- Continuing to keep a severely vulnerable API live merely because the normal notice schedule has not ended.
- Logging full requests to find clients, accidentally storing tokens, personal data, or transaction data.

## Pre-Announcement and Sunset Checklist

- [ ] Deprecation scope clearly specifies version, endpoint, method, field, or behavior.
- [ ] Replacement version and migration guide with request/response examples exist.
- [ ] Differences in authentication, authorization, data, and semantics are documented.
- [ ] Announcement date, deprecation date, sunset date, timezone, and reminder milestones are set.
- [ ] Client registry includes application ID, owner, and appropriate contact.
- [ ] Portal, changelog, email, and dashboard use a single schedule source.
- [ ] `Deprecation`, `Sunset`, and documentation link headers are emitted accurately when applicable.
- [ ] Telemetry distinguishes migrated clients, remaining usage, unobserved traffic, and unknown owners.
- [ ] Exceptions have scope, owner, mitigations, approval, and expiration date.
- [ ] Contract/security tests and smoke tests for the replacement version pass.
- [ ] Sunset runbook defines status/error body, metrics, retries, and support.
- [ ] Emergency process for severe vulnerabilities can safely shorten the notification schedule.

Deprecation is a time-bounded, evidence-driven change management process. When an organization defines scope accurately, publishes a consistent schedule, notifies the right clients, measures usage, and tests post-sunset behavior, retiring old APIs causes less disruption and progressively eliminates mechanisms that no longer meet security requirements.
