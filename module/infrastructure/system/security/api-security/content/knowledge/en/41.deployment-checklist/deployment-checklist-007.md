# Deprecation, revocation, and audit evidence checklist

Both APIs and credentials have lifecycles. An API version may need time for consumers to migrate to a newer version; an API key may require scheduled rotation; an access token or certificate may require immediate revocation upon compromise. Disabling only the UI or sending a notice without checking every access path leaves legacy endpoints and old credentials active. Conversely, poorly planned revocation can disrupt legitimate integrations, scheduled jobs, or disaster recovery workflows.

**Deprecation** is announcing and managing the transition period before an API, endpoint, field, or integration ends support. **Revocation** is invalidating a credential, token, certificate, or grant before its natural expiration. **Audit evidence** is verifiable proof demonstrating that decisions, changes, notifications, revocations, and verification steps actually occurred.

Within `SECURITY_API_SECURITY`, deployment checklists must tie to specific endpoints, objects, callers, tenants, and business flows. Know which consumers use an API, which credentials represent them, which data/actions could be impacted, and how to prove endpoints/credentials have stopped working. Deprecation does not automatically revoke credentials; revoking a key does not automatically remove old routes; and a ticket marked "revoked" is insufficient evidence without verifying real access paths.

## 1. Distinguish deprecation, disable, revoke, and sunset

These terms are related but not synonymous:

| Action | Meaning | Example |
|---|---|---|
| Deprecation | Announce an API/field/version will end support; open migration window | Announce version 1 will sunset on a published date |
| Disable | Temporarily pause a route, client, or credential via config | Disable an integration during investigation |
| Revoke | Withdraw validity of an issued credential/grant | Revoke a leaked API key or refresh token |
| Expire | Credential expires at its configured lifetime | Access token expires after a short duration |
| Sunset/retirement | End support and stop serving an API/version | Remove old route from gateway and service |
| Rotate | Replace an old credential with a new one via an overlap process | Issue new API key then revoke old key |

Deprecation is typically planned with advance notice; revocation may need immediate execution upon compromise or privilege changes. Disabling can be temporary and reversible; revocation is an audited security action usually requiring a new credential to restore access. Sunset removes the endpoint from serving paths, whereas credential revocation stops a specific identity from continuing access.

### 1.1. Examples illustrating differences

- `/v1/orders` is deprecated so consumers migrate to `/v2/orders`; during the migration window, the old version stays active while enforcing current security policies.
- An integration's API key leaks; that key must be revoked immediately even though the endpoints it calls are not deprecated.
- A tenant terminates its contract; the tenant's client credentials and grants are disabled/revoked per procedure, followed by data retention and dedicated route cleanup if applicable.
- A debug endpoint has no legitimate consumers; the endpoint must be removed from gateway/runtime rather than merely tagged deprecated.

## 2. Scope of lifecycle-managed assets

Do not think of deprecation solely as changing URLs. An API system contains many asset types requiring lifecycle tracking and status:

| Asset | Examples | Lifecycle actions |
|---|---|---|
| API version/endpoint | `/v1/payments`, legacy routes | Deprecate, migrate consumers, sunset |
| Request/response field | Legacy fields, sensitive fields | Deprecate, stop accepting/returning, remove |
| OAuth client/integration | Partner apps, service clients | Disable client, rotate secret, revoke grants |
| API key | Per-integration or per-tenant keys | Rotate, revoke, verify old key rejection |
| Access/refresh token | JWTs, opaque tokens | Expire, revoke, introspection/denylist |
| Signing/encryption key | Webhook signing keys, KMS keys | Rotate, revoke/disable versions, re-sign if needed |
| TLS/mTLS certificate | Gateways, workload identities | Rotate, revoke certificates, update trust stores |
| Service account/role grant | Workload permissions, support grants | Withdraw scopes/roles, disable identities |
| Webhook subscription | Callback URLs and signing secrets | Disable subscriptions, rotate secrets, halt delivery |
| Network/gateway policy | Routes, allowlists, ingress mappings | Remove routes/rules, verify runtime |
| SDK/client configuration | Mobile apps, partner SDKs | Publish migrations, halt legacy behavior |

Every asset should track a non-secret identifier, owner, environment, tenant/client scope, purpose, creation date, expiration or review date, status, dependencies, and change evidence. Never record raw secret values in the inventory.

## 3. Inventory and identify owners before deprecating

You cannot safely sunset an asset without knowing who relies on the endpoint or credential. Combine multiple sources to avoid missing low-frequency consumers:

- API gateway/ingress routes and access logs.
- OpenAPI/contract registries and API catalogs.
- OAuth client registries, API key stores, certificate inventories, and service account lists.
- Usage ledgers, rate-limit records, and audit events.
- Distributed traces, job schedulers, and batch configurations.
- Partner integration registers, support tickets, and owner metadata.
- Source code/SDK versions and deployment manifests.
- Webhook subscriptions, callback delivery logs, and retry queues.

### 3.1. Endpoint/consumer inventory

| Field | Purpose |
|---|---|
| Service/API/version | Identify the managed API |
| Host, route template, method | Identify actual access paths |
| Consumer/client ID | Identify registered integrations |
| Tenant/account | Identify data scope and quotas |
| Owner/contact | Person accountable for migration |
| Credential ID/key ID | Link credentials without storing secrets |
| Last seen/usage window | Evaluate usage patterns |
| Operation/data scope | Identify side effects and sensitivity |
| Replacement/version | Migration target |
| Deprecation/sunset date | Lifecycle milestones |
| Status/evidence reference | Track progress and evidence |

### 3.2. Do not assume "unused" from a short window

Consumers may run only at month-end, quarter-end, during reconciliation, or during disaster recovery. Older mobile apps may also connect infrequently. Before marking an endpoint/credential unused:

1. Select a usage window spanning relevant business cycles.
2. Check successes, denials, retries, and asynchronous deliveries.
3. Cross-check batch, webhook, and operational job schedules.
4. Consult owners/partners if consumers hold active contracts or SLAs.
5. Check for traffic arriving via alternate gateways or direct backend calls.
6. Document confidence level and data sources behind the conclusion.

Zero traffic in logs does not prove an endpoint is unreachable or lacks consumers. Runtime route inventories and network exposure must still be inspected.

## 4. Planning deprecation

A deprecation plan defines objectives, scope, affected parties, milestones, and completion criteria. Do not apply a single sunset date across all APIs when consumers, contracts, and risks differ.

### 4.1. Decisions before announcing

- Which endpoints/versions/fields are being deprecated?
- Why is the change occurring: security, compatibility, performance, product lifecycle, or compliance?
- What is the replacement API/field?
- Which consumers are using it and who are their owners?
- Are authentication, scopes, tenant behaviors, or response fields changing?
- Does the old API contain a vulnerability requiring immediate disablement, or can it remain available during the migration window?
- What are the announcement date, deprecation effective date, and sunset date?
- How much time do consumers need for development, testing, and release?
- Are SDKs, sample code, and migration guides available?
- What criteria allow proceeding to sunset?

### 4.2. Risk-based migration windows

Deprecation duration should factor in consumer count, call frequency, schema complexity, credential replacement feasibility, downtime impact, SLAs, security risks, and contractual/legal obligations. No fixed timeline suits every API.

If a legacy endpoint exposes cross-tenant access or permits unauthorized actions, fix or disable it immediately per the incident process; never retain a live vulnerability until sunset solely for compatibility.

### 4.3. Deprecation notices

Notices must state affected endpoints/versions/fields, deprecation and sunset timestamps in explicit timezones, replacements and migration steps, changes to authentication/permissions/schemas/errors/rate limits, sandbox testing instructions, support owners, and post-sunset behavior.

Use appropriate HTTP headers such as `Deprecation`, `Sunset`, and `Link` with `rel="deprecation"` if supported by the API contract and gateway. Headers are supplementary signals; they do not replace direct outreach to consumers or migration documentation.

Illustrative response header example:

~~~http
Deprecation: @1780272000
Sunset: Wed, 30 Jun 2027 00:00:00 GMT
Link: <https://api.example.com/docs/migrate-v1>; rel="deprecation"
~~~

Timestamps illustrate format only; use approved real dates and test client parsers. Never infer sunset dates directly from deployment timestamps.

## 5. Phased deprecation checklist

### 5.1. Before announcement

- [ ] Affected endpoints/versions/fields and environments are precisely identified.
- [ ] Security review determines whether the legacy endpoint can safely remain active during the migration window.
- [ ] Consumer, tenant, client ID, owner, and credential ID inventory is up to date.
- [ ] Usage window sufficiently covers batch jobs, webhooks, and infrequent consumers.
- [ ] Replacement API and migration guide are ready.
- [ ] Contracts/OpenAPI and SDK documentation are updated.
- [ ] Announcement, deprecation, and sunset dates are approved.
- [ ] Post-sunset error behavior is defined.
- [ ] Monitoring/dashboards and alerts for legacy version traffic are ready.
- [ ] A rollback/forward-fix plan and accountable owner exist.

### 5.2. During the migration window

- [ ] Consumers receive notices via registered channels.
- [ ] Deprecation metadata is returned per contract where applicable.
- [ ] Old and new traffic are measured separately by route/version/client.
- [ ] Migrated consumers are confirmed via telemetry or owner sign-off.
- [ ] Legacy endpoints continue enforcing authentication/authorization.
- [ ] No sensitive fields or security bypasses exist exclusively on old versions.
- [ ] Error rates, retries, and support issues are monitored.
- [ ] Inactive consumers are contacted on an appropriate business schedule.
- [ ] Extension exceptions specify owner, rationale, scope, and expiration.
- [ ] Extensions are not granted merely due to unreliable usage metrics.

### 5.3. Before the sunset date

- [ ] Owners confirm consumers have migrated or exceptions are approved.
- [ ] Traffic during the final window shows no unhandled legitimate consumers.
- [ ] Gateway, ingress, CDN, and service route removals are staged.
- [ ] Tests confirm the new endpoint works for required consumers.
- [ ] Tests confirm the old endpoint produces no business side effects after sunset.
- [ ] Plans exist for caches, SDKs, webhook retries, and scheduled jobs.
- [ ] Support/on-call have runbooks and messaging for callers still hitting the legacy endpoint.
- [ ] Audit evidence and change approvals are stored.

### 5.4. After sunset

- [ ] Gateway mappings and legacy backend handlers are removed or disabled.
- [ ] No direct backend or alternate host routes continue serving the legacy endpoint.
- [ ] Old requests receive the published response without falling back to weaker implementations.
- [ ] Zero database mutations, outbox events, queue jobs, or downstream calls stem from sunset requests.
- [ ] CDN/proxy/client caches do not keep serving stale data contrary to policy.
- [ ] Telemetry records remaining callers and routes follow-ups to appropriate owners.
- [ ] Credentials used solely for the legacy endpoint are revoked if no valid purpose remains.
- [ ] API catalogs, contract registries, and SDK docs reflect the `retired` status.
- [ ] Evidence packages include runtime verification results and closure approval.

## 6. Credential and grant revocation planning

Revocation can directly impact availability and business operations. Prior to revoking, identify which credentials, identities, scopes, and resources are affected. When a credential is compromised, containment generally outweighs migration windows; never delay revoking a compromised credential merely to wait for consumer responses.

### 6.1. Scenarios requiring revocation

- Secrets/keys/tokens are leaked or suspected leaked.
- Employees/service accounts/partners no longer require access.
- Tenants/accounts are closed or suspended per policy.
- Scopes/roles/grants were issued erroneously or overly broadly.
- Certificates are compromised or workload identities are no longer trusted.
- Integrations are replaced and old credentials are unused.
- Signs of abuse, credential sharing, or improper usage appear.
- Credentials exceed policy review/rotation deadlines.

### 6.2. Revocation types

| Type | Action | Considerations |
|---|---|---|
| API key | Mark key ID revoked at key verification store | Verify all gateway/backend replicas receive updated state |
| OAuth client secret | Disable old secret, issue new secret, or revoke client | Check overlaps and client credentials grants |
| Opaque access token | Revoke/update introspection state | Introspection caches require aligned TTL/invalidation |
| JWT access token | Denylist by `jti`, revoke session/grant, or shorten lifetime | Self-contained JWTs do not automatically invalidate when DB state changes |
| Refresh token | Revoke token/family/session | Prevent refreshes from minting new access tokens |
| Signing key | Distrust key ID, rotate key, and handle signed tokens/events | Distinguish token signing keys, webhook keys, and encryption keys |
| TLS/mTLS certificate | Revoke certificate/identity and re-issue | Verify trust stores, CRL/OCSP, or workload CA behavior |
| Service account/grant | Disable identity or withdraw roles/scopes | Check dependent jobs and workloads |
| Webhook secret | Rotate signing secret, reject old signatures per policy | Support time-bound overlap when not a compromise |

### 6.3. JWTs and immediate revocation limits

Self-contained JWT access tokens remain acceptable to resource servers until expiration if verifiers check only signatures and claims. Changing user status or revoking a refresh token does not automatically invalidate already-issued access JWTs.

Options include short access token lifetimes; token introspection/session lookups with controlled cache TTLs; denylists by `jti` or token/session identifiers; key rotation/revocation when signing keys are compromised; and sender-constrained tokens or workload certificates where appropriate.

Never place raw tokens in denylists/logs. Use appropriate identifiers or secure hashes by design. Measure propagation delays between revocation stores, gateway caches, and resource servers.

### 6.4. Overlap rotation and explicit revocation timing

For routine rotation, issue new credentials, update consumers, verify traffic using the new credential, and then revoke the old credential. Overlaps require start/end times, old/new credential IDs, consumer owners, scopes, failure rollback plans, and old-credential revocation conditions.

If the old key is compromised, do not extend overlaps merely because an integration is unready. Execute the containment plan, issue new credentials via secure channels, and coordinate with owners under the incident process.

## 7. Revocation runbook: from decision to verification

A reliable revocation workflow covers:

1. **Identify target:** credential/grant ID, principal, client, tenant, environment, and scope.
2. **Identify reason:** compromise, owner departure, contract termination, over-privilege, routine rotation, or incident.
3. **Assess blast radius:** affected endpoints, services, jobs, webhooks, data access, and downstream dependencies.
4. **Approve per policy:** record requester, approver, and any emergency exceptions.
5. **Containment:** disable/revoke at the source of truth and required verifiers.
6. **Propagate:** invalidate caches/sessions, update gateways/meshes/resource servers or trust stores.
7. **Verify negative path:** test the old credential across all relevant entry points and confirm rejection.
8. **Verify zero side effects:** confirm no jobs, mutations, events, or downstream calls occur.
9. **Issue replacement if needed:** issue new credentials with least privilege and appropriate expiry.
10. **Monitor:** watch for ongoing attempts using old credentials, consumer errors, and credential reuse signals.
11. **Close:** retain evidence, update inventories, and record the verifier.

During credential compromises, prioritize containment and revocation; consumer outreach can proceed in parallel. Never wait for a full audit report before invalidating leaked credentials.

### 7.1. Verify revocation across all paths

Check public API gateways across all regions/zones; internal gateways or alternate hostnames; direct backend paths within authorized test network zones; service mesh/workload paths; API key validation caches and token introspection caches; background workers, batch jobs, and message consumers; webhook delivery/retry queues; and credentials copied into secret stores, deployments, or old replicas.

A single `401` at the gateway is insufficient if the backend can be reached directly or a region has not received the revocation event. Evidence should demonstrate old credentials are rejected across all relevant verifiers.

### 7.2. Avoid accidentally revoking shared credentials

If multiple integrations share one key/service account, revocation can impact multiple tenants. This indicates poor credential scoping design. Check dependencies before revoking; during an active compromise, containment remains necessary per the incident plan. Afterwards, split credentials by client/tenant/workload so future revocations can be targeted.

## 8. Audit evidence: what must be proven?

Audit evidence is more than a log line saying `"revoke succeeded"`. It must allow a reviewer to reconstruct who made the decision, which assets changed, what modifications took effect, and how results were verified.

A strong evidence record answers:

- **Who:** who requested, approved, executed, and verified?
- **What:** which endpoints/versions/credentials/grants changed?
- **Why:** rationale and which ticket/incident/change reference applies?
- **When:** request, approval, execution, and verification timestamps in UTC?
- **Where:** which environments, regions, gateways, services, and verifiers?
- **How:** which policy/config/API operations ran?
- **Result:** succeeded, failed, partial, or pending?
- **Verification:** are old credentials/routes rejected with zero side effects?
- **Exception:** are there exceptions, overlaps, or rollbacks; who owns them and when do they expire?

### 8.1. Minimum evidence for deprecation

- Approved deprecation plan and owner.
- Inventory of affected consumers/tenants/clients.
- Sent notices, timestamps, and recipient/channel lists.
- Before-and-after contract/OpenAPI/SDK versions.
- Usage reports covering the migration window.
- Migration confirmations or approved exceptions.
- Sunset change/deployment records.
- Test results for old routes, new routes, and side effects.
- Post-deployment runtime/gateway verification.
- Closure approval and residual risk.

### 8.2. Minimum evidence for revocation

- Non-secret credential/grant IDs and linked principals/clients.
- Revocation reason, incident/change ticket, and approver.
- Request timestamp and timestamp when the source of truth updated state.
- Revoke operation outcome from identity/key/certificate providers.
- Cache/session/replica propagation status.
- Negative tests using the old credential.
- Tests across all required entry points.
- Proof of zero side effects following rejection.
- Replacement credential ID if issued, excluding the secret.
- Post-revocation monitoring results and verifier identity.

### 8.3. Evidence for audit integrity

Audit trails must be protected against unauthorized modification/deletion:

- Write append-only or use storage with immutability/WORM where required.
- Synchronize clocks and record UTC timestamps.
- Attach actor, operation ID, correlation ID, and change reference.
- Separate audit read/export permissions from configuration edit permissions.
- Monitor modifications to retention, exports, and deletions.
- Enforce checksums/signatures or chaining/integrity controls when required by the threat model.
- Back up and test evidence retrievability.
- Track log pipeline drops, ingestion delays, and storage failures.

Never store raw secrets/tokens in audit evidence. For credentials, record key IDs, certificate serials/thumbprints, or appropriate token/session identifiers; never store private keys, API key values, or bearer tokens.

## 9. Sample audit events and change records

Illustrative structured audit event:

~~~json
{
  "eventType": "api.credential.revoked",
  "eventId": "evt-01J...",
  "occurredAt": "2026-11-18T13:00:00Z",
  "actor": {
    "id": "operator-17",
    "type": "human"
  },
  "subject": {
    "clientId": "partner-reporting",
    "tenantId": "tenant-15"
  },
  "credential": {
    "type": "api_key",
    "credentialId": "key-42",
    "version": 3
  },
  "action": "revoke",
  "reasonCode": "SUSPECTED_COMPROMISE",
  "changeReference": "SEC-4821",
  "environment": "production",
  "result": "success",
  "verification": {
    "oldCredentialRejected": true,
    "entryPointsChecked": 4,
    "sideEffectsObserved": 0
  }
}
~~~

This is an illustrative example; align schemas with your audit platform. Never include secrets, raw tokens, private keys, or full requests in events. `entryPointsChecked` is only a count; detailed reports should reference restricted-access evidence artifacts.

### 9.1. Sample change record

~~~yaml
change:
  id: SEC-4821
  type: credential-revocation
  environment: production
  owner: api-platform
  approver: security-on-call
  reason: suspected-compromise
  target:
    client_id: partner-reporting
    credential_id: key-42
    credential_type: api-key
  requested_at: "2026-11-18T12:55:00Z"
  executed_at: "2026-11-18T13:00:00Z"
  verification:
    old_credential_rejected: true
    direct_backend_checked: true
    side_effects_observed: 0
  evidence:
    - audit-event: evt-01J...
    - test-run: run-2026-11-18-042
  status: closed
~~~

This template is not an executable revocation config. Replace identifiers, owners, approvals, and timestamps with actual change values; never record credential values.

## 10. Evidence retention, privacy, and access control

Audit evidence can contain user IDs, tenant IDs, IPs, endpoints, business references, and incident details. Retain enough for investigation without keeping unnecessary data indefinitely.

Retention design:

- Define evidence categories and purposes: security auditing, compliance, billing, operational troubleshooting.
- Enforce retention per policies/regulations and data classification.
- Distinguish raw logs, summarized audit events, and evidence artifacts.
- Redact tokens, secrets, passwords, request bodies, and unnecessary PII.
- Encrypt at rest/in transit and restrict read roles.
- Audit access/exports of evidence itself.
- Legal holds/incident holds have owners, scope, and expiration/review.
- Purge or archive per policy while preserving chain of custody where required.

Never use long retention to compensate for poor audit schemas. Evidence should be structured with timestamps and correlation IDs for retrieval without storing entire sensitive payloads.

## 11. Revocation and deprecation across caches, replicas, and async work

Updating state in one database does not guarantee every component sees it immediately. Credentials can reside in gateway caches, JWKS caches, introspection caches, secret mounts, environment variables, worker processes, or queues.

Inspect TTL/invalidation across API key caches; JWKS/key caches and behavior when keys are removed; token introspection caches and session revocation propagation; secret rotation/reloads inside pods and workers; certificate trust stores, CRL/OCSP, and mesh certificate refreshes; CDN/gateway route caches and DNS propagation; and retry queues, scheduled jobs, delayed messages, and in-flight requests authenticated prior to revocation.

### 11.1. In-flight requests

A request that passed authentication before revocation may still be executing. Policies must decide whether revocation blocks only new requests or aborts running operations. For financial, admin, or sensitive export actions, re-checking authorization near commit/side-effect time and supporting cancellation may be needed.

Never assume revoking a credential rolls back an already-committed payment or database transaction. Once an action occurs, workflow reconciliation/compensation is needed; audits must distinguish requests accepted prior to revocation from those rejected afterward.

### 11.2. Async jobs and webhooks

Enqueued jobs may execute after the originating credential is revoked. Decide whether jobs are authorized at enqueue time or must re-verify grants at execution time. For webhooks, disabled subscriptions must halt retries/deliveries per contract; rotated secrets require confirming receivers adopted new keys. Never keep sensitive payloads in queues longer than policy permits.

## 12. Emergency revocation and incident response

When credential compromise is suspected, prioritize containment and blast-radius reduction. Prepare emergency procedures in advance:

1. Identify affected credential IDs/principals/tenants without sharing secrets.
2. Identify scopes, endpoints, regions, and services used by the credential.
3. Disable/revoke the credential at the source of truth.
4. Invalidate caches/sessions and propagate to verifiers.
5. Block alternate/direct backend paths if present.
6. Audit activity since suspected compromise: successes, denials, exports, mutations, and downstream actions.
7. Identify data read or modified; trigger appropriate incident response.
8. Issue new credentials via secret manager/verified channels if the integration remains valid.
9. Monitor ongoing usage and continued attempts using the old credential.
10. Store audit evidence, timeline, approvers, and verification.
11. Review root causes: secret exposure, shared credentials, overly broad scopes, or missing rotation.

Never send new credentials over unencrypted email/chat or log them in tickets. Use secret managers or approved exchange channels. Never re-enable old compromised credentials simply because a client has not updated yet.

## 13. Safe rollbacks and exceptions

Rolling back a deprecation and rolling back a revocation carry different risks:

- A sunset route may need temporary restoration if migration causes an outage; restored routes must retain current security policies, strict time limits, and an owner.
- Credentials revoked due to compromise must never be reactivated. Issue new credentials with least privilege and investigate root cause.
- If a valid credential is revoked by mistake, execute the new-issuance procedure; avoid restoring the exact old secret if unnecessary.
- Temporary exceptions require an approver, objective, tenant/client scope, expiration, monitoring, and a removal plan.

Before rolling back a route, verify whether the older API has weaker policies, exposes sensitive fields, or violates updated business invariants. Rollbacks must never reopen known security bypasses.

## 14. Test plan and verification evidence

Do not verify only configuration file diffs. Test actual runtime behavior.

| Scenario | Expected result | Evidence to retain |
|---|---|---|
| Deprecated endpoint during migration window | Operates under current policy and emits deprecation metadata | Redacted request/response, contract version |
| Endpoint after sunset | Does not reach business handler; returns contract status | Gateway/runtime test, side-effect assertions |
| Old credential after revocation | Rejected across all required verifiers | Negative tests, audit events, propagation status |
| New credential after rotation | Operates only within granted scopes | Positive tests and credential ID |
| Revoked JWT | Rejected per chosen revocation mechanism | Introspection/denylist test and timestamp |
| Unrefreshed key cache | Creates no out-of-policy window for compromised credentials | Cache invalidation/TTL evidence |
| Direct backend path | Cannot bypass gateway authentication | Network tests and backend decisions |
| Cross-tenant request | Cannot read/modify other tenants' objects | Principal/object fixture tests |
| Async job after revocation | Behaves per enqueue-time/execute-time policy | Queue/worker audits and operation statuses |
| Webhook secret rotation | New signature key accepted; old key rejected after overlap | Delivery tests and receiver confirmation |
| Certificate revocation/rotation | Old workload cert untrusted per policy | mTLS tests, serial/identity evidence |
| Audit pipeline unavailable | Durable fallback or sensitive actions halted per policy | Failure injection and recovery records |
| Evidence export | Accessible only by authorized roles; contains no secrets | Access audits and redaction scans |

### 14.1. Negative tests for old credentials

For each revoked credential, send requests to representative endpoints through the public gateway; try related routes/versions if the credential held broad scopes; check other regions/replicas; test service-to-service paths if used internally; verify denial responses and zero side effects; and confirm logs/audits do not record raw credentials.

Use prepared test credentials; never copy production secrets into test scripts or reports.

### 14.2. Deprecation and sunset tests

- Old consumers receive notices properly.
- Migrated consumers operate against the new API.
- Legacy routes produce zero side effects after sunset.
- Legacy APIs do not become fallbacks when new APIs return `401`/`403`.
- Legacy fields are removed from all response paths.
- Gateway, application, and caches reflect consistent state.
- Post-sunset traffic is recorded and routed to owners.

## 15. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Announcing deprecation without sunsetting routes | Legacy endpoints keep running indefinitely | Owners, deadlines, traffic gates, and runtime verification |
| Removing only UI/SDK calls | APIs remain directly callable | Remove/disable routes at both gateway and backend |
| Revoking keys at only one gateway | Other regions/backends still accept the key | Verify all verifiers, caches, and direct paths |
| Assuming JWT revocation takes effect instantly | Self-contained tokens stay valid until expiry | Short lifetimes, introspection, or denylists |
| Revoking refresh tokens but leaving access tokens | Active access tokens continue working | Define access-token revocation strategy |
| Rotating without overlap/owner | Integration downtime or keeping old keys too long | Overlap plans, verification, and revocation deadlines |
| Sharing API keys across tenants | Cannot revoke selectively; huge blast radius | Dedicated credentials per client/tenant/workload |
| Keeping only "done" tickets as evidence | Fails to prove runtime rejected old credentials | Audit events and negative tests |
| Audit logs containing raw secrets | Evidence store becomes a credential leak vector | Record only appropriate IDs/thumbprints/hashes |
| Ignoring async queues | Jobs keep executing post-revocation outside policy | Re-check grants or define enqueue-time authorization |
| Re-enabling compromised credentials for rollback | Attackers regain access | Issue new credentials and keep old ones revoked |
| Overly short usage windows | Misses batch/DR consumers | Choose windows covering full business cycles |

## 16. Summary checklist before closing changes

### Deprecation/sunset

- [ ] Endpoint/version/field and consumer scope are identified.
- [ ] Owners, tenants/clients, and credential dependencies are recorded.
- [ ] Usage windows are long enough and cross-checked against batch/webhook schedules.
- [ ] Replacement API, migration guide, and notices are ready.
- [ ] Deprecation/sunset dates are approved using explicit UTC/timezones.
- [ ] Legacy endpoints still enforce the security baseline during the migration window.
- [ ] Consumer migrations or exceptions are confirmed.
- [ ] Gateway/backend/cache/alternate route removals are deployed.
- [ ] Negative tests prove legacy routes produce zero side effects.
- [ ] API catalogs/contracts/SDKs/inventories reflect updated status.

### Credential revocation/rotation

- [ ] Credential ID, principal, client, tenant, scope, and environment are identified.
- [ ] Revocation reason, requester, approver, and change/incident reference are recorded.
- [ ] Blast radius and async/in-flight operations are assessed.
- [ ] Source of truth has revoked/disabled the credential.
- [ ] Caches, replicas, gateways, meshes, workers, and verifiers have received the update.
- [ ] Old credentials are rejected across all relevant entry points.
- [ ] Zero out-of-policy database mutations, jobs, events, or downstream side effects occur.
- [ ] Replacement credentials enforce least privilege, expiry, and ownership if needed.
- [ ] Shared credentials and dependencies are not overlooked.
- [ ] Monitoring shows zero successful traffic using old credentials.

### Audit evidence and closure

- [ ] Evidence answers who/what/why/when/where/how/result/verification.
- [ ] Audit events include UTC timestamp, actor, target ID, and operation/change reference.
- [ ] Test results and runtime verification exist, not merely config diffs.
- [ ] Evidence contains no tokens, secrets, private keys, or unnecessary PII.
- [ ] Storage enforces access controls, integrity protection, and retention policies.
- [ ] Exceptions/rollbacks specify owner, expiry, approval, and residual risk.
- [ ] Independent verifiers or appropriate reviewers have confirmed results.
- [ ] Inventories, API catalogs, credential registries, and runbooks are updated.
- [ ] Closure records link to evidence artifacts and test runs.

## 17. Sample closure record

A change should close only with appropriate evidence:

~~~yaml
closure:
  change_id: SEC-4821
  target:
    api: orders
    version: v1
    endpoint: /v1/orders/{orderId}
    credential_ids:
      - key-42
  lifecycle_action:
    deprecation_announced: true
    sunset_completed: true
    credentials_revoked: true
  verification:
    gateway_route_removed: true
    backend_route_unreachable: true
    old_credential_rejected: true
    cross_tenant_test_passed: true
    no_side_effect_observed: true
  evidence:
    change_record: SEC-4821
    test_run: run-2026-11-18-042
    audit_event_ids:
      - evt-01J...
  residual_risk:
    accepted: false
    exceptions: []
  reviewed_by: security-reviewer
  closed_at: "2026-11-18T15:00:00Z"
  status: closed
~~~

This structure is illustrative, not a mandatory schema. `true` values may be recorded only when backed by matching evidence. If a backend route remains reachable via any network path, never mark `backend_route_unreachable` as `true` simply because the public gateway mapping was deleted.

## 18. Principles for safe lifecycle closure

Deprecation governs time-bound changes; revocation withdraws granted rights; audit evidence proves changes occurred and were verified. All three must connect without substituting for one another. When executing, start from inventory and ownership, map consumer/credential/data scope, notify and migrate according to risk, enforce sunset or revocation at every verifier, and verify negative paths and side effects at runtime.

A change is incomplete if only configs changed without verifying gateways, backends, caches, workers, and alternate paths. Likewise, an audit record is insufficient without actor, timestamp, target ID, and test outcomes. Mark checklists complete only when evidence is traceable, secret-free, and sufficient for an independent reviewer to confirm old endpoints/credentials no longer retain unauthorized access.
