# Retiring Old Versions on Schedule

Old API versions often continue to exist long after a new version has been released. Some consumers have not migrated, old SDKs remain installed, batch jobs run on periodic schedules, or integration partners do not track change notices. Keeping an old version indefinitely forces the organization to keep patching, operating, and protecting multiple contracts simultaneously. Shutting it down too early can disrupt customers and business workflows.

**Retiring old versions on schedule** is a planned process to announce deprecation, support consumer migration, measure remaining usage, stop accepting requests, and remove old routes/implementations at the published time. The process requires an owner, a schedule, usage evidence, go/no-go criteria, and an exception-handling procedure.

In API Security, a live old version is also an attack surface. It may contain endpoints lacking authorization, weak validation, outdated token algorithms, or data policies that are no longer appropriate. Therefore, deprecation and sunset are part of security lifecycle governance: consumers must be transitioned to supported contracts, and old access paths must actually be shut down once the transition period ends.

## 1. Distinguishing Versioning, Deprecation, Sunset, and Retirement

These concepts are related but not synonymous:

| Concept | Meaning | Expected Outcome |
| --- | --- | --- |
| Versioning | Identifying distinct API contracts, e.g., `/v1` and `/v2` | Consumers know which contract they are using. |
| Deprecation | Announcing that a version/endpoint is no longer recommended and support will end | Consumers have time to plan migration. |
| Sunset | Planned or published time when the API is no longer provided | Consumers know the deadline to finish migration. |
| Retirement / removal | Discontinuing old routes, methods, credentials, or implementations | Requests to the retired version no longer execute business logic. |

An API may be marked deprecated months before sunset. Deprecation does not automatically disable a route; sunset also has no effect if the gateway or application continues dispatching requests as before. Retirement is the technical action that actually removes the access path.

### 1.1. API Version Is Not Necessarily Application Version

A service might deploy build `2026.11.18` while still supporting API `/v1` and `/v2`. Conversely, API `/v2` may be served by multiple different builds during a rollout. Sunset decisions must be tied to specific contracts, routes, methods, and consumers—not merely artifact version numbers.

If the API version is selected via URL, media type, or header, the inventory must specify that routing mechanism. The same path can serve multiple contracts when content negotiation is used; deleting only a URL route is not enough to retire an old media type.

### 1.2. Deprecation Is Not an Abrupt Breaking Change Notice

Deprecation must be accompanied by a successor version, migration guide, support window, sunset date, and support channel. A notice that simply says “v1 will stop soon” without telling consumers which endpoints, schemas, scopes, or business behaviors must change is insufficient for migration.

## 2. Building a Version Support Policy

Before releasing a new version, an organization should define a support policy so consumers can predict the API lifecycle.

The policy typically needs to specify:

- Which versions are current, supported, deprecated, or retired.
- Minimum support durations for public, partner, and internal APIs.
- The interval between deprecation announcement and sunset.
- Notification methods: response headers, developer portal, email/partner contacts, changelogs, and API catalog.
- Level of support during the transition period: bug fixes, security fixes, migration assistance, and SLAs.
- Conditions for exceptions, extensions, and who holds approval authority.
- How to handle versions with severe vulnerabilities or compromised credentials requiring early retirement.

Do not apply a rigid support duration across all API types. Public APIs with many external consumers may need longer windows than internal APIs controlled by the organization. Internal APIs can migrate quickly if all consumers have owners and synchronized deployment pipelines. Partner APIs may require contractually defined windows and coordinated processes.

| API Type | Considerations When Setting Timelines |
| --- | --- |
| Public API | Number of consumers, client release cycles, ability to update mobile apps, and notification obligations. |
| Partner API | Contracts, integration schedules, bilateral testing time, and technical points of contact. |
| Internal API | Control over consumers, ability for coordinated rollout, inter-service dependencies, and release trains. |
| Admin/operations API | Sensitivity level, administrative network reachability, and compatibility needs with operational tooling. |

Deadlines must be published with clear dates and timezones. For APIs with consumers across multiple regions, UTC prevents timezone confusion. Avoid vague notices such as “end of quarter,” “in the next few months,” or “closing soon.”

## 3. Building a Consumer Inventory Before Deprecation

A version cannot be safely retired without knowing who is using it. The inventory must map versions to actual consumers, not just list routes in source code.

Data sources may include:

- API gateways, ingress controllers, and access logs by version, route template, method, and client identity.
- Registered OAuth clients, API keys, service accounts, or workload identities.
- Developer portals, partner registries, contracts, and integration owner lists.
- SDK/client versions, normalized user-agents, and consumer-registered metadata.
- Service dependency maps, service mesh telemetry, tracing, and job schedulers.
- Batch jobs, webhook callbacks, mobile apps, and long-cycle consumers.

An inventory table should include:

| Field | Purpose |
| --- | --- |
| API/version/route/method | Identify the exact contract and operation to retire. |
| Consumer/client ID | Identify the calling application or workload. |
| Owner/contact | Person accountable for migration. |
| Tenant/partner | Associated organization or contract scope. |
| Last seen / request volume | Measure latest activity and usage volume over a time window. |
| Data/action sensitivity | Assess impact if the old version remains live. |
| Successor version | Identified replacement version. |
| Migration status | Not started, testing, migrated, exempted, or unknown. |
| Sunset date / exception expiry | Support cutoff and exception expiration deadline. |

### 3.1. Reliable Consumer Identification

Do not rely solely on IP or user-agent to identify consumers. Many applications share NATs, proxies, or user-agents; user-agents can also be spoofed. For machine-to-machine traffic, use OAuth client IDs, workload identities, managed API keys, or mTLS identities. For user-facing APIs, you may need to combine application/client metadata with authenticated user and tenant context.

Do not record raw access tokens in inventories or logs to distinguish consumers. Use verified client identifiers, pseudonymous subjects, or minimal token metadata.

### 3.2. Measuring Across Full Business Cycles

Zero traffic for 7 days does not prove a version has no remaining consumers. A job may run monthly; a partner may sync only at period-end; an old app may be used only during special events. Choose an observation window matching the longest known cycle, and confirm via registries and owners.

When a consumer cannot be identified, record it as an unknown consumer and investigate further. Do not assume an endpoint can be removed simply because recent logs show no requests.

## 4. Process from Deprecation to Retirement

A workflow can be divided into the following phases:

```mermaid
flowchart TD
    A[Propose replacing old version] --> B[Inventory consumers and assess impact]
    B --> C[Approve successor, migration guide, and schedule]
    C --> D[Announce deprecation]
    D --> E[Monitor usage and support migration]
    E --> F{Sunset criteria met?}
    F -->|Not yet| G[Controlled extension or resolve blockers]
    G --> E
    F -->|Met| H[Send final notice and freeze changes]
    H --> I[Disable route/version at gateway and service]
    I --> J[Test that no side effects remain]
    J --> K[Retire old code, config, credentials, and docs]
    K --> L[Audit and update inventory]
```

### 4.1. Phase 1: Evaluate Rationale and Successor

Document the reason for deprecation: breaking change, unsuitable schema, duplicate endpoint, legacy auth model, weak algorithm, security flaw, operational cost, or business change. Identify the replacement version and migration path. If no successor or data migration path exists yet, do not issue a firm sunset announcement.

Assess compatibility across requests, responses, error codes, pagination, idempotency, authorization scopes, rate limits, webhooks/events, and business semantics. A new API with the same path that changes permissions or states can still be a breaking change for consumers.

### 4.2. Phase 2: Announce Deprecation

Notify consumers across multiple channels. Response headers help technical consumers detect deprecation automatically; developer portals and direct notices help owners understand impact and plan migration. Clearly state:

- Deprecated version/route/method.
- Deprecation start date.
- Exact sunset date in UTC.
- Successor version and link to the migration guide.
- Required changes: URL, schema, auth scopes, credentials, pagination, retries, or workflows.
- Support channels, blocker reporting process, and exception policy.

Do not announce only in a changelog. Legacy consumers may not follow changelogs; information must reach owners via the developer portal, email/partner contacts, or registered administrative channels.

### 4.3. Phase 3: Support Migration

During the deprecation period, provide new request/response examples, SDKs, test environments, contract tests, or compatibility adapters where appropriate. You can run migration windows, per-client dashboards, and partner office hours. Monitor `4xx`/`5xx` errors, new-version request ratios, missing scopes, and response schema mismatches.

Do not silently alter old-version responses to force consumers to migrate. If risk mitigation is needed, apply announced and planned limits. Old versions must still receive security fixes during the support window according to policy.

### 4.4. Phase 4: Go/No-Go Decision Before Sunset

Before the sunset date, owners must evaluate agreed criteria:

- Critical consumers have migrated or have approved exception plans.
- No high-risk unknown consumers remain.
- The new version delivers equivalent or stronger functionality and security controls.
- Dashboards show remaining traffic is at an acceptable level and accounted for.
- Partners, mobile apps, and batch jobs have been notified within required timelines.
- Runbooks for disabling routes, rolling back, and incident support are ready.
- Legal/compliance and contracts have been reviewed if data or services carry retention obligations.

If criteria are not met, any extension decision must have an approver, justification, consumer scope, and new expiration date. Do not extend indefinitely or let exceptions become the default state.

### 4.5. Phase 5: Disable and Verify

At the announced cutoff time, disable the version at the gateway/ingress and application router; stop issuing credentials/scopes dedicated to the old version if appropriate; verify across all regions and internal access paths. Old requests must not trigger side effects.

You can return `410 Gone` for retired versions so consumers know the endpoint was removed and can refer to the migration guide. Some systems may choose `404` under route-hiding policies or contracts; behavior must be consistent. Do not return `200` with empty data or silently forward requests to the new version if semantics differ.

### 4.6. Phase 6: Complete Cleanup

Once old traffic is blocked and no dependencies remain, delete unneeded old routes, controllers, serializers, feature flags, schemas, database compatibility code, gateway mappings, DNS aliases, SDK generation configs, and old documentation. Revoke API keys/client registrations/scopes dedicated to the version if no valid consumers remain. Retain audit records and necessary data according to retention policy.

## 5. Using HTTP Deprecation and Sunset Headers

Two standard HTTP response headers can communicate lifecycle information:

- `Deprecation` per RFC 9745: indicates since when the resource has been deprecated. Its value is a Structured Field Date, e.g., `@1794960000`.
- `Sunset` per RFC 8594: indicates when the resource is expected to stop operating. Its value uses HTTP-date, e.g., `Wed, 30 Jun 2027 23:59:59 GMT`.

You can add `Link` with relation `deprecation` pointing to policy documentation, and `successor-version` pointing to the replacement version where appropriate.

Illustrative response example:

```http
HTTP/1.1 200 OK
Deprecation: @1794960000
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
Link: <https://developer.example.com/deprecations/orders-v1>; rel="deprecation"
Link: <https://api.example.com/v2/orders>; rel="successor-version"
Content-Type: application/json
```

Headers only communicate lifecycle state; they do not automatically disable endpoints and do not replace direct consumer notifications. Ensure date values are properly formatted, in UTC, and consistent across gateways, applications, and developer portals. Do not use `Sunset` as the deprecation start time; the two milestones have distinct meanings. If consumers run in cross-origin browsers, configure CORS `Access-Control-Expose-Headers: Deprecation, Sunset, Link` so JavaScript can read these headers; exposing headers does not replace authorization.

### 5.1. Attaching Headers at the Gateway or Application

If a gateway manages all routes, headers can be added centrally by version. If responses originate from multiple services or have internal paths bypassing the gateway, the application needs corresponding configuration. Do not leave error responses or paginated responses missing headers that normal responses include.

Illustrative Spring filter example for an old route:

```java
@Component
public class ApiDeprecationHeaderFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String path = request.getServletPath();
        if ("/api/v1/orders".equals(path) || path.startsWith("/api/v1/orders/")) {
            response.setHeader("Deprecation", "@1794960000");
            response.setHeader("Sunset", "Wed, 30 Jun 2027 23:59:59 GMT");
            response.addHeader("Link",
                "<https://developer.example.com/deprecations/orders-v1>; rel=\"deprecation\"");
            response.addHeader("Link",
                "<https://api.example.com/v2/orders>; rel=\"successor-version\"");
        }

        filterChain.doFilter(request, response);
    }
}
```

The example must be adapted to the application's route matching, date configuration, and filter registration. In production, do not hard-code dates in source code; place milestones and links in version-controlled configuration with validation and an owner. If routes have overlapping prefixes, use exact route matchers so headers are not mistakenly attached to new versions.

### 5.2. Post-Sunset Behavior

After a route is retired, the response can be:

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Link: <https://developer.example.com/migrations/orders-v2>; rel="deprecation"

{
  "code": "API_VERSION_RETIRED",
  "message": "This API version is no longer available. Migrate to the supported version.",
  "migrationGuide": "https://developer.example.com/migrations/orders-v2"
}
```

Do not return old data or execute business logic before reporting sunset. If using `410`, the response should be safe, stable, and not reveal internal details. For sensitive endpoints, `404` may be chosen by policy, but this must be documented in the contract and migration guide.

## 6. Do Not Automatically Forward Old Requests to the New Version

A proxy can be configured to rewrite `/v1` to `/v2`, but this is only safe if semantics are equivalent. If `v2` changes required fields, permissions, pricing calculations, state transitions, or error behavior, rewriting can produce unintended side effects.

Only use a compatibility adapter when:

- Request/response mappings are clear and tested.
- Authorization is evaluated based on the actual consumer and action.
- Privileges are not escalated and field validation is not skipped.
- Idempotency, retries, and business semantics are preserved.
- Metrics exist for requests traversing the adapter and a deadline exists to remove it.

Do not use an adapter as a way to maintain an old version indefinitely. An adapter is also code that must be patched, tested, and operated.

## 7. Prioritizing Security Fixes and Emergency Retirement

Standard sunset policies may be shortened when an old version contains a severe vulnerability. For example:

- Old endpoints lack object-level authorization or allow mass assignment.
- Tokens use weak algorithms, compromised keys, or fail to verify audience.
- The old version exposes sensitive data or has uncontrolled SSRF.
- An integration's credentials are compromised.
- Active exploitation is occurring and risk cannot yet be mitigated by temporary controls.

When emergency retirement is needed, assess impact and obtain an incident/security owner decision. You can immediately block routes or scopes, revoke credentials, restrict IPs/workloads, mandate urgent migration, or shut down endpoints. Clearly communicate reason, scope, timing, and remediation steps; preserve evidence and audit logs.

Do not let normal support timelines force the organization to keep serving an actively exploited endpoint. Conversely, do not use a vague “security” excuse to ignore contracts or cause disruption without proper assessment and notification.

## 8. Revoking Credentials and Permissions Tied to Old Versions

A version may have dedicated OAuth clients, scopes, API keys, or mTLS certificates. Upon retirement, review:

- Client registrations used exclusively for the old version.
- Old scopes such as `orders:v1:read` or legacy permissions.
- Unneeded API keys, secrets, certificates, and workload identities.
- Webhook endpoints/callbacks and subscriptions tied to the old version.
- Refresh tokens or access tokens with permissions to call old routes.
- Allowlists at gateways, firewalls, and service meshes.

Do not revoke shared credentials if consumers still need them for the new version. Prefer separating clients/scopes by use case from the start so they can be revoked precisely. If self-contained access tokens have not yet expired, evaluate TTL, audience/scope, denylists, or introspection according to risk level. Disabling the route on the server remains the final control to ensure old tokens cannot execute actions.

## 9. Handling Data and Resources After Retirement

Retiring an API version does not mean deleting all data created by that version. Distinguish between:

- **API implementation:** old routes, controllers, adapters, and schemas can be deleted once no consumers remain.
- **Stored data:** data created via the old version may still be needed by the new version or retention obligations.
- **Migration artifacts:** staging tables, legacy fields, and data needing conversion must have their own plan.
- **Logs/audit:** retain per retention and investigative requirements; do not delete simply because the API was sunsetted.
- **Secrets/credentials:** revoke or delete when no longer needed, following secret management procedures.
- **Backups:** handle per backup/retention schedules; do not delete arbitrarily if recovery or archival obligations exist.

If the v1 schema had fields removed in v2, determine whether old data is retained, converted, hidden, or deleted per policy. Do not delete customer data simply because the route that created it was retired.

## 10. Sample Sunset Plan for Orders API v1

Suppose `orders-api v2` replaces `v1` and provides a clearer schema, action-separated scopes, and consistent tenant checks. Illustrative plan:

| Milestone | Activity | Completion Criteria |
| --- | --- | --- |
| 18/11/2026 | Announce v1 deprecated | Portal, changelog, consumer emails, and response headers updated. |
| 18/12/2026 | Complete migration testing | SDK/partner tests succeed; contract errors resolved. |
| 31/03/2027 | Mid-point review | Dashboard shows an owner for every consumer with remaining traffic; exceptions have deadlines. |
| 31/05/2027 | Final notice | Unmigrated consumers receive final notice and support guidance. |
| 30/06/2027 23:59:59 UTC | Sunset v1 | Gateway/application blocks route; no more side effects via v1. |
| Post-sunset | Cleanup | Remove mappings, dedicated scopes, adapters, and old docs; retain audit logs. |

Actual plans must be adjusted according to contracts, consumer count, and risk level. If v1 has an actively exploited vulnerability, the sunset milestone may need to move earlier and follow emergency procedures.

### 10.1. Migration Tracking Dashboard

Metrics to include:

- Request counts by version, route, method, client, and tenant.
- Distinct consumers still using v1 and their last seen timestamp.
- Ratio of v1/v2 traffic over time.
- Consumers migrated, migrating, unresponsive, and exempted.
- `4xx`/`5xx` error rates, authorization failures, and schema mismatches on v2.
- Number of active v1-only credentials/scopes.
- Requests hitting v1 after the sunset date and their sources.

Do not put raw tokens, emails, or user IDs into metric labels. Use controlled client IDs/tenant references and store investigative details in an access-controlled system.

## 11. Testing Deprecation and Retirement

Testing must cover both pre-sunset notifications and post-retirement behavior.

| Scenario | Condition | Expected Outcome |
| --- | --- | --- |
| Current version | Call supported version | Operates per contract. |
| Deprecated version | Call v1 before sunset | Still handled per policy with accurate `Deprecation`, `Sunset`, and migration link. |
| Header date | Verify format and timezone | `Deprecation` is Structured Field Date; `Sunset` is UTC HTTP-date. |
| Successor link | Consumer follows replacement link | Link points to the supported version/guide. |
| Migrated consumer | Client uses v2 | No remaining dependency on v1 routes or scopes. |
| Unmigrated consumer | Client still calls v1 at sunset | Receives retired response per contract; no side effects. |
| Gateway bypass | Call backend or internal ingress directly | v1 is still blocked per policy, not only at public gateway. |
| Old credentials | Use v1-only scope/API key after revocation | Cannot access retired routes. |
| Shared credentials | Credential still used for v2 | Not mistakenly revoked; v2 continues working. |
| Compatibility adapter | v1 request mapped to v2 | Mapping preserves authorization, validation, and idempotency; telemetry exists. |
| Exception | Consumer has approved extension | Only exempted client/route allowed, with expiration date and owner. |
| Emergency sunset | Version has severe vulnerability | Can be blocked early; full audit and incident notice. |
| Cleanup | Remove old controllers/configs | No aliases or other routes dispatch to retired implementation. |

### 11.1. Verifying No Remaining Side Effects

After shutting down a version, send previously valid requests through all supported access paths: public gateway, internal load balancer, service mesh, and test environments. Verify the retired response is returned, the database is unchanged, no messages/events are produced, no payment or downstream service calls occur, and no signed URLs are issued.

For webhooks, callbacks, and async consumers, also check old events sitting in queues. Retiring an HTTP route does not automatically process messages emitted earlier. Consumer versions, schema compatibility, and cutoffs for accepting old events must be defined.

## 12. Rollback and Post-Sunset Exceptions

Not every post-sunset incident warrants re-enabling the old version. Before rolling back, determine whether the failure is in the new version, gateway, DNS, credentials, or consumer migration. Prefer fixing the new version or using a scoped adapter if safe.

If reopening v1 is unavoidable:

- Only authorized incident/release personnel may approve it.
- Restrict consumers, routes, methods, and reopening duration.
- Keep security fixes intact; do not restore endpoints with known vulnerabilities without mitigations.
- Record audit logs, enable heightened monitoring, and announce the re-closing date.
- Create a remediation plan with an owner and deadline; do not turn a rollback into indefinite support.

Migration exceptions must record client/tenant, route, rationale, risk, approver, compensating controls, expiration date, and closure criteria. The system should alert automatically when exceptions approach expiration and disallow extensions via unreviewed config changes alone.

## 13. Checklist for Retiring Old Versions

- [ ] Support window, deprecation, and sunset policies exist per API type.
- [ ] Inventory identifies version, route, method, consumer, owner, and tenant/partner.
- [ ] Observed across full business cycles and investigated unknown consumers.
- [ ] Successor version and migration guide are ready, covering auth/schema/workflow changes.
- [ ] Deprecation announced via portal, changelog, contacts, and response headers.
- [ ] Sunset date is exact in UTC with an accountable owner.
- [ ] Consumer migration is tracked with telemetry and dashboards.
- [ ] Go/no-go has clear criteria; exceptions have approvers and expiration dates.
- [ ] Both gateway and application block the old version after sunset.
- [ ] Old requests cannot trigger side effects or access data via internal paths.
- [ ] Credentials, scopes, keys, callbacks, and allowlists dedicated to the old version are reviewed.
- [ ] Stored data, audits, backups, and retention are handled separately from API code.
- [ ] Tests cover headers, 410/404, gateway bypass, old credentials, async events, and rollback.
- [ ] Old routes, adapters, configs, SDKs, and docs are cleaned up after confirming zero dependencies.
- [ ] Inventory and API catalog updated to retired status.

Retiring old versions on schedule depends on a consumer inventory, published support policies, telemetry, and verifiable go/no-go criteria. Deprecation provides transition time; sunset sets the end date; retirement must actually block all old access paths and clean up related permissions. Completing all of these steps lets the organization minimize consumer disruption while removing the attack surface and maintenance cost of outdated contracts.
