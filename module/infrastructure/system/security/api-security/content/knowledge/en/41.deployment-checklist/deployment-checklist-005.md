# Rate limit, quota, SSRF, and dependency checklist

Before deploying an API, development teams must verify four frequently overlooked control areas: request rate limiting, resource usage quotas, Server-Side Request Forgery (SSRF) protection, and dependency security. These areas directly affect abuse resistance, operational costs, server-side network access, and software supply chain risk.

Use this checklist for pre-release reviews, go-live readiness, and periodic audits. Each item should have a status, evidence, owner, and resolution. Do not mark an item complete simply because a library or configuration was added; prove the policy is enforced across all replicas, all invocation paths, and the actual target deployment environment.

## 1. Define scope and threat model before release

Before choosing thresholds or enabling scanners, inventory what the API can do:

- Public, partner, internal, and administrative endpoints.
- Unauthenticated endpoints, user-token endpoints, and service-identity-only endpoints.
- High-cost operations: search, reporting, export, upload, import, image/PDF processing, webhook delivery, and batch mutations.
- Flows where the server actively accesses URLs supplied by users or tenants.
- Outbound dependencies: payments, email, storage, identity providers, webhook destinations, internal services, and package registries.
- Direct/transitive dependencies, base images, build plugins, CI actions, and tooling.
- Tenants, users, API clients, provider accounts, and resources with separate quotas.

For each flow, identify actors, data, consumed resources, trust boundaries, abuse consequences, and detection signals. Internal endpoints still require controls because requests may originate from compromised workloads or buggy sibling services.

## 2. Endpoint inventory and resource cost

| Endpoint group | Primary risks | Required controls |
|---|---|---|
| Login, token, password reset | Brute force, credential stuffing, OTP abuse | Per-account/IP/device limits, anti-automation, controlled lockout policy |
| Read/list/search | Enumeration, CPU/DB-heavy queries | Principal/tenant limits, page-size caps, query timeouts, object authorization |
| Create/update/delete | Spam, mass mutation, state abuse | User/tenant quotas, idempotency, authorization, and auditing |
| Export/report | CPU, memory, storage, and data exfiltration | Job quotas, concurrency caps, cost budgets, download authorization |
| Upload/import | Oversized files, archive bombs, parser abuse | Byte/file count limits, content validation, scanning, processing isolation |
| Webhook/callback | SSRF, retry storms, destination abuse | Destination policy, egress controls, signing, retry budgets |
| URL preview/fetch | SSRF, redirects/DNS rebinding | URL validation, IP policy, redirect revalidation, egress proxy |
| Admin/bulk operation | Large blast radius | Strong authorization, step-up/approval, strict quotas, and auditing |

Do not apply a single global rate limit across all routes. Reading metadata and generating a large report carry vastly different costs. Classify endpoints by operation, cost, and sensitivity.

## 3. Identity and quota keys

- [ ] Rate limits bind to verified identities when endpoints require authentication.
- [ ] Tenant keys come from server-verified tenant context, never trusting caller-supplied headers/bodies.
- [ ] API keys are mapped to client/key references; raw secrets are never used as Redis keys or logged.
- [ ] Public endpoints enforce appropriate IP/network/device signals and anti-distributed-abuse controls.
- [ ] Separate limits exist for accounts, users, tenants, API clients, routes, and global services where needed.
- [ ] Service-to-service requests are differentiated by workload/client identity.
- [ ] Proxy/CDN forwarding headers are trusted only when requests arrive from trusted configured proxies.
- [ ] IP alone is not used as the sole identity for authenticated users; many users may share NAT.

IP-based rate limits help on pre-auth endpoints but can impact users sharing networks. For authenticated APIs, principal and tenant are usually more important keys. Combining multiple dimensions prevents callers from rotating IPs to evade quotas or using multiple tokens to stack budgets.

## 4. Rate limits and algorithms

- [ ] Choose an appropriate algorithm: token bucket, sliding window, fixed window, or leaky bucket.
- [ ] Explicitly define burst capacity, refill rate, and time windows.
- [ ] Use shared/distributed state or a global gateway limiter for system-wide quotas.
- [ ] Consume counters atomically; avoid separate read-modify-write cycles across replicas.
- [ ] Local limiters act only as per-process protection, never as global quotas.
- [ ] Quotas do not scale up automatically when autoscaling adds pods/instances.
- [ ] Counter TTLs match windows and do not prematurely reset budgets.
- [ ] Clock skew across nodes cannot mint extra tokens or unexpectedly reset quotas.
- [ ] Key space is bounded; clients cannot generate unbounded keys via arbitrary inputs.
- [ ] Dedicated limits exist for expensive routes, authentication, uploads, and batches.

Illustrative policy example:

~~~yaml
rateLimits:
  - scope: user
    operation: profile-read
    capacity: 60
    refillPerSecond: 1
  - scope: tenant
    operation: report-create
    capacity: 10
    refillPerSecond: 0.1
  - scope: global
    operation: payment-provider
    capacity: 100
    refillPerSecond: 20
~~~

Values are illustrative only. Tune thresholds via load testing, SLAs, provider contracts, and customer plans. Policies must be versioned, reviewed, and rolled out safely.

## 5. Quotas, concurrency, and cost budgets

Rate limits count request velocity; quotas count total periodic usage; concurrency limits bound active in-flight work. An endpoint may need all three.

- [ ] Per-tenant/plan quotas exist for reports, exports, storage, messages, or API credits.
- [ ] Global caps protect databases, provider accounts, and service capacity.
- [ ] Concurrency caps guard exports, PDF/image processing, payments, and background jobs.
- [ ] Payload sizes, batch element counts, page sizes, and exported record counts are capped.
- [ ] Resource-intensive requests/jobs carry cost weights or estimates; clients cannot self-declare cost.
- [ ] Reservations/settlements use idempotency to avoid double-charging on retries.
- [ ] Failed/canceled jobs release reservations under clear state transitions.
- [ ] Queues enforce backlog caps, per-tenant fairness, and admission control.
- [ ] Retries use exponential backoff, jitter, max attempts, and retry budgets.
- [ ] Provider `429`/`Retry-After` responses are respected; avoid immediate synchronized retries.
- [ ] Database pools/concurrency are sized for max replicas alongside other workloads.

Do not rely on CPU autoscaling to enforce business quotas. Autoscaling adds application compute capacity, but it does not raise limits on tenants, databases, or external services.

## 6. Responses and behavior when exceeding limits

- [ ] Return HTTP `429` for exceeded rate limits per the API contract.
- [ ] Provide `Retry-After` when the retry window can be determined.
- [ ] Error bodies are stable and never leak other tenants, raw keys, or internal quota details.
- [ ] Distinguish `RATE_LIMIT_EXCEEDED`, `USAGE_QUOTA_EXCEEDED`, and `CONCURRENCY_LIMIT_EXCEEDED` if clients need different handling.
- [ ] Different responses do not inadvertently disclose the existence of sensitive accounts/objects.
- [ ] Client SDKs do not immediately retry `429` or ignore `Retry-After`.
- [ ] Fail-open/fail-closed policies are defined when the quota store is unavailable.
- [ ] Local fallbacks enforce ceilings designed not to multiply total quota by pod count.
- [ ] Payment endpoints, expensive job creators, or provider egress paths use appropriate fail-closed/throttled behavior.

Fail-open preserves availability at the cost of allowing quota bypasses; fail-closed protects resources at the cost of rejecting legitimate traffic. Decisions must match operation type and business impact, never left to implicit limiter library defaults.

## 7. Anti-abuse and enumeration protection

- [ ] Limit how many distinct IDs and objects can be probed within a time window.
- [ ] Monitor `403/404` bursts, sequential object references, and multi-tenant request patterns.
- [ ] Enforce object authorization independently from rate limits.
- [ ] List/search/count/export endpoints return only data within authorization scope.
- [ ] Batch endpoints authorize each individual object and cap element counts.
- [ ] Require idempotency keys for retryable resource-creation actions.
- [ ] Limit OTPs, password resets, invitations, webhook registrations, and API key creations.
- [ ] Detect tenants/users consuming high cost even at low request rates.
- [ ] Do not automatically lock out entire tenants based on a single unverified signal.

Rate limits slow abuse down, but they do not fix BOLA, broken function authorization, or business-flow abuse. Object, action, and business-state checks must still happen server-side.

## 8. Inventory SSRF-prone flows

SSRF occurs when the server accesses a caller-controlled address and can be tricked into connecting to unauthorized resources. Risk is not limited to endpoints named `fetch-url`. Look for every feature accepting URLs/hostnames or triggering network fetches:

- Webhook destinations and callback URLs.
- Data imports from URLs, remote files, or feeds.
- Avatar/image/document previews and thumbnail generators.
- PDF renderers, HTML-to-PDF tools, screenshot services, and headless browsers.
- Link unfurling, metadata previews, and URL scanners.
- XML/SVG/document parsers capable of external entities or external resource loading.
- OAuth/OIDC discovery or JWKS/custom issuer URLs if user-configurable.
- Package/dependency mirrors, plugin loaders, and integration endpoints.
- Backend proxies or APIs taking URLs and fetching content.

For each flow, document scheme, host, port, redirects, DNS resolver, HTTP client, proxy, network egress, and returned data. If server-side fetching of user-supplied URLs is unnecessary, remove that capability from the design.

## 9. Validate input URLs

- [ ] Allow only required schemes, typically HTTPS; permit HTTP only with explicit business justification.
- [ ] Reject schemes like `file`, `ftp`, `gopher`, `data`, `jar`, and unsupported schemes.
- [ ] Reject URLs containing usernames/passwords in the authority component.
- [ ] Parse with a standard URL parser; never rely on simple regexes as the primary validator.
- [ ] Canonicalize hostnames/IDNA, trailing dots, and IP representations before policy evaluation.
- [ ] Check ports against an allowlist; do not permit all ports by default.
- [ ] Disallow IP-literal URLs unless business requires them; if allowed, apply full IP policies.
- [ ] When using hostname allowlists, match exact domain boundaries; never use naive `endsWith` checks.
- [ ] Prevent clients from controlling proxies, `Host` headers, or TLS verification.
- [ ] Limit URL lengths and reject invalid characters/control syntax.

For example, a subdomain allowlist must check that the hostname equals the exact domain or ends with a dot plus the domain. Simple string matching could mistakenly accept `evil-example.com` or `example.com.attacker.invalid`. Even after canonicalization, DNS/IP and egress checks are still mandatory.

## 10. DNS resolution and IP address policy

- [ ] Resolve both `A` and `AAAA` records using a controlled resolver.
- [ ] Reject loopback, private, link-local, multicast, unspecified, reserved, and disallowed special-purpose ranges.
- [ ] Block IPv4-mapped IPv6 addresses and non-standard IP encodings after canonicalization.
- [ ] Reject hostnames if any DNS answer falls into a blocked range, unless explicitly permitted by policy.
- [ ] Check the actual IP at connection time, not merely during a prior DNS check.
- [ ] Prevent DNS rebinding and TOCTOU by pinning/validating the resolved address at the connection layer or using a policy-enforcing egress proxy.
- [ ] Never let the HTTP client re-resolve the hostname to a different IP after validation.
- [ ] Disallow IPv6 zone identifiers or special address syntax outside policy.
- [ ] Include tests for DNS returning multiple `A`/`AAAA` records, changing records, and mixed public/private results.

IP blocklists should rely on maintained parser libraries and special-purpose IP registries. Do not check only the three RFC 1918 ranges; loopback, link-local, CGNAT, IPv6 ULA, IPv6 link-local, multicast, and metadata endpoints must all be covered. Keep lists updated alongside infrastructure changes.

## 11. Redirects and HTTP clients

- [ ] Disable automatic redirects for untrusted URL fetch flows, or handle redirects manually with strict limits.
- [ ] Re-parse, canonicalize, resolve DNS, and check IP/hostname from scratch for every redirect hop.
- [ ] Limit maximum redirect hops and detect loops.
- [ ] Never forward `Authorization`, `Cookie`, proxy credentials, or internal headers to redirected hosts.
- [ ] Never automatically attach server credentials when fetching caller-supplied URLs.
- [ ] Keep TLS certificate and hostname verification enabled at all times.
- [ ] Configure connect, read, and overall timeouts.
- [ ] Bound response bytes, decompressed bytes, header sizes, and processing time.
- [ ] Restrict allowed content types and parse only required formats.
- [ ] Prevent redirect responses or bodies from triggering unintended follow-up requests outside policy.

An initially public URL can redirect to localhost or a metadata IP. Validating the initial URL once with auto-redirects enabled is therefore insufficient. Configure a dedicated HTTP client for untrusted outbound fetches; never share clients carrying cookie stores, internal auth interceptors, or proxy credentials.

## 12. Egress network and metadata protection

Application validation can have bugs or bypasses. The network layer must restrict where workloads may connect:

- [ ] URL-fetching workloads can egress only to designated DNS/HTTP proxies or required destinations.
- [ ] Network policies/firewalls block private subnets, loopback, link-local, and unnecessary management networks.
- [ ] Cloud metadata endpoints are blocked on both IPv4 and IPv6; enforce platform protections such as hop limits and identity controls.
- [ ] API workloads cannot access the control plane, node management, database admin interfaces, or secret services unless needed.
- [ ] Egress proxies enforce matching hostname, resolved IP, port, and redirect policies.
- [ ] DNS resolvers prevent callers from arbitrarily querying internal zones through fetch flows.
- [ ] Isolate network zones for URL fetchers, document renderers, and credential-bearing workloads.
- [ ] Never rely on CORS or browser same-origin policy to mitigate server-side SSRF.

Network egress provides defense in depth. If a workload needs a specific internal service, allowlist that exact service/port and authenticate workload identity; never open the entire private network.

## 13. Limit the blast radius of URL fetches and parsers

- [ ] Enforce overall timeouts and per-stage timeouts for DNS/connect/TLS/read.
- [ ] Cap downloaded bytes and decompressed bytes.
- [ ] Cap redirect counts, child resource counts, and parse depths.
- [ ] Block archive bombs, XML external entities, and unnecessary external resource loading.
- [ ] Run browsers/PDF/image parsers inside least-privilege sandboxes/containers.
- [ ] Never mount secrets, Docker sockets, or host filesystems into URL-processing workers.
- [ ] Bound CPU, memory, processes, file descriptors, and concurrency.
- [ ] Clean up temporary files securely and avoid logging sensitive URLs/tokens.
- [ ] Enforce per-tenant quotas on fetch, import, preview, and rendering jobs.

SSRF can combine with resource exhaustion. A URL pointing to an infinite stream, a massive compressed archive, or a page referencing thousands of subresources can exhaust CPU, memory, and bandwidth even when the destination is public.

## 14. Webhooks and callback URLs

- [ ] Only authorized roles/services can create or modify webhook destinations.
- [ ] Destinations are validated under the same DNS/IP/redirect/egress policies.
- [ ] Webhooks cannot call arbitrary internal hosts/ports.
- [ ] Signing secrets are stored in a secret manager and never returned in raw form after creation.
- [ ] Signatures cover the raw body and timestamp/nonce per protocol.
- [ ] Consumers verify signatures in constant time and prevent replay via timestamps/idempotency.
- [ ] Delivery enforces timeouts, concurrency/rate quotas, retry budgets, and dead-letter policies.
- [ ] Avoid inappropriate retries on `4xx`; handle `429`/`Retry-After` with backoff.
- [ ] Secrets/headers are never forwarded to different redirect hosts.
- [ ] Test DNS rebinding, redirects to private IPs, and destinations mutated after registration.

If business requires webhooks to arbitrary customer domains, route traffic through a dedicated outbound gateway to enforce policies and auditing. Avoid letting every service build its own custom HTTP client with inconsistent filters.

## 15. Dependency inventory and lockfiles

- [ ] Manifests cover both direct and transitive dependencies.
- [ ] Lockfiles are committed and builds use reproducible/locked modes where supported by the ecosystem.
- [ ] Dependency versions are pinned per policy; avoid wildcards or unbounded ranges in releases.
- [ ] Maven/Gradle/npm/pip/NuGet packages and build plugins are included in the inventory.
- [ ] Base images, OS packages, compilers, build actions, and CI tools are also managed.
- [ ] Allowed package sources/registries are defined; restrict fetching dependencies from arbitrary URLs or repositories.
- [ ] Check for typosquatting, dependency confusion, and namespace ownership.
- [ ] Untrusted build steps cannot alter dependency sources or lockfiles without review.
- [ ] Critical dependencies and unmaintained dependencies have identified owners.

Checking only `pom.xml`/`build.gradle` or `package.json` is insufficient without reviewing transitive dependencies, plugins, base images, and pipeline tools. Lockfiles pin resolution, but they do not prove packages are secure.

## 16. Vulnerability scanning and remediation

- [ ] Run SCA scans covering direct and transitive dependencies.
- [ ] Scan container base images and OS packages.
- [ ] Scan IaC, build plugins, CI actions, and runtime images where tools support them.
- [ ] Run scans on pull requests, builds/releases, and periodic schedules.
- [ ] Reports include package/version, ecosystem, advisory/CVE, severity, and fixed version.
- [ ] Assess reachability/exploitability and exposure of affected components.
- [ ] Prioritize critical/high vulnerabilities with active exploits or on public-facing components.
- [ ] Remediation deadlines follow severity and SLAs.
- [ ] Exceptions have an owner, rationale, compensating controls, expiry, and review.
- [ ] Re-scan after upgrading versions or updating base images.

Do not rely on CVSS scores alone. A critical CVE in an unreachable dependency may carry different priority than an actively exploited flaw on a public request path. Conversely, do not ignore a flaw solely because a scanner rates reachability low if runtime configuration exposes that code path.

## 17. Provenance, integrity, and registries

- [ ] Use trusted registries/repositories with TLS verification.
- [ ] Pin artifacts by version/digest where immutability is required.
- [ ] Verify artifact checksums/signatures against trust policies.
- [ ] Build in isolated, least-privilege environments without exposing production secrets to untrusted pull requests.
- [ ] Generate SBOMs for release artifacts/container images.
- [ ] Store build provenance: source revision, builder identity, build parameters, and artifact digests.
- [ ] Sign artifacts/images and verify signatures prior to deployment when required by the release process.
- [ ] Allow deploying only scanned artifacts with valid provenance.
- [ ] Track the actual running image digests, not merely mutable tags.
- [ ] Maintain procedures to quarantine/revoke artifacts if a package or builder is compromised.

An SBOM is a queryable inventory for assessing impact when new advisories emerge; it is not certification that an artifact is vulnerability-free. Provenance and signatures verify origin/integrity, but they do not prove source code or builders are completely secure.

## 18. Dependency and base image updates

- [ ] Monitor security advisories for ecosystems, vendors, and base images.
- [ ] Maintain a regular dependency update cadence alongside an emergency patch procedure.
- [ ] Prefer vendor-supported versions still receiving security fixes.
- [ ] Verify breaking changes, migrations, and compatibility prior to rollout.
- [ ] Rebuild images from patched base images; do not merely edit manifest tags.
- [ ] Invalidate stale cache layers containing old packages when clean rebuilds are required.
- [ ] Inspect actual built runtime artifacts, not only source manifests.
- [ ] Record dependency exceptions and expiration dates.
- [ ] Maintain the ability to roll back to a known-good artifact that does not reintroduce actively exploited vulnerabilities.

Do not blindly auto-upgrade all production dependencies without testing. At the same time, avoid endless review cycles when active exploits exist. Maintain an emergency path with an owner, minimal verification tests, phased rollout, and post-deploy validation.

## 19. Secrets used by dependencies and CI/CD

- [ ] Never hardcode registry tokens, package repository credentials, or signing keys in source/build files.
- [ ] Use a secret manager or CI workload identity/federation whenever possible.
- [ ] Credentials grant only required dependency-read permissions; publish/sign permissions are separated.
- [ ] Tokens have narrow scopes, short lifetimes, and tested rotation/revocation.
- [ ] Never expose secrets to pipelines running code from forks/untrusted contributors.
- [ ] Never print environments, command lines, or package manager configs containing credentials in logs.
- [ ] Never store credentials in Docker `ARG`/`ENV` or image layers.
- [ ] Scan source code, build logs, artifacts, and images for leaked secrets.
- [ ] Dependency update bots are never granted automatic production deployment permissions.

Package lifecycle scripts or build plugins can execute arbitrary code during builds. Therefore, tokens inside build environments must be strictly minimized and exposed only to steps that genuinely need them.

## 20. Pre-publish CI/CD gates

| Gate | Minimum criteria | Evidence |
|---|---|---|
| Rate-limit policy | Sensitive routes have limits and shared enforcement | Policy version, integration tests |
| Quota/cost | Tenant, global, concurrency, and job limits defined | Quota config, load tests |
| SSRF | URL fetch paths have validation, redirect/DNS/IP, and egress controls | SSRF test matrix, network policy |
| Dependency SCA | No findings exceeding release thresholds | Scan report/SBOM |
| Integrity | Lockfiles, digests, and signatures/provenance valid per policy | Build attestation |
| Secret scan | No blocking secret findings | Redacted scan report |
| Runtime config | Timeouts, pools, egress, resource limits, and secret injection verified | Deployment manifest/config review |
| Observability | Metrics/logs/alerts for denials, 429, SSRF blocks, CVEs, and dependency outages | Dashboard/alert tests |

Pipelines must distinguish `passed`, `failed`, `partial`, and `not_scanned`. Scanner timeouts or unreadable archives/images must never be treated as passes. Exceptions require approval, scope, compensating controls, and expiry.

## 21. Post-deployment observability and alerting

**Rate limits and quotas**

- [ ] Track allowed/denied requests by route, principal class, and reason code.
- [ ] Track usage/reserved/limit by tenant and meter.
- [ ] Alert when a tenant exhibits anomalous bursts, cost, or job backlogs.
- [ ] Monitor quota-store latency/errors and fallback mode activation.
- [ ] Monitor provider `429`s, retry counts, concurrency, and circuit breakers.

**SSRF and outbound traffic**

- [ ] Record canonicalized destinations, policy decisions, and reason codes; avoid logging sensitive credentials/queries.
- [ ] Alert when requests are blocked for private/link-local/metadata IPs or suspicious redirects.
- [ ] Monitor DNS resolution failures, redirect hops, and response-size limits.
- [ ] Monitor egress to destinations/ports outside allowlists.
- [ ] Correlate request IDs, tenants, workers/jobs, and outbound connections.

**Dependencies and supply chain**

- [ ] Track newly disclosed findings in dependencies/runtime images.
- [ ] Track artifacts lacking SBOM/provenance or failing signature verification.
- [ ] Alert on anomalous usage of registry/builder/CI credentials.
- [ ] Track mean time from advisory to patch/deploy.
- [ ] Monitor scanner failures and drops in coverage.

Never place raw API keys, tokens, full signed URLs, or sensitive query strings in metric labels/logs. Use pseudonymized references and restrict audit access.

## 22. Testing rate limits, quotas, and autoscaling

- [ ] Test a single user sending bursts above the limit.
- [ ] Test multiple users within one tenant and multiple concurrent tenants.
- [ ] Test requests across multiple replicas; total quota must not multiply by pod count.
- [ ] Test concurrency and queue backlogs under autoscaling.
- [ ] Test slow/unreachable quota backends and verify fail modes.
- [ ] Test retries, duplicate requests, idempotency, and reservation settlements.
- [ ] Test oversized batches/page sizes/payloads and high-cost operations.
- [ ] Test providers returning `429`/`Retry-After` and `5xx`.
- [ ] Test scale-in/restarts do not reset active usage counters.
- [ ] Test fairness so one tenant cannot exhaust global capacity.

Load tests must monitor latency of limiters, DB pools, queues, and providers. An accurate limiter that becomes a single bottleneck can bring down the entire system.

## 23. SSRF testing

Tests must run in controlled environments against simulated endpoints; never probe real production metadata or internal systems.

| Scenario | Expected result |
|---|---|
| Disallowed schemes like `file`/`ftp`/`gopher` | Rejected before initiating outbound request |
| URL with userinfo or out-of-allowlist port | Rejected |
| Hostname pointing to loopback/private/link-local | Rejected |
| DNS returning both public and private IPs | Rejected per policy |
| IPv4-mapped IPv6 or unusual IP encodings | Canonicalized then subjected to identical IP policy |
| DNS rebinding between validation and connection | Connection still blocked at egress/connection layer |
| Public URL redirecting to private IP | Redirect blocked after re-validation |
| Redirect loop or excessive hops | Stopped at limit |
| Oversized response or decompression bomb | Stopped within resource limits |
| Slow response/slow headers | Timeout frees worker |
| URL fetcher receives internal auth header | Header not forwarded to untrusted destination |
| Proxy bypass/direct egress | Network policy blocks non-proxy paths |
| Webhook destination changed after registration | Each delivery resolves/validates per policy |

Verify HTTP clients, DNS resolvers, and actual network policies together. Unit tests on a URL validator alone cannot prove the final connection cannot reach blocked IPs.

## 24. Dependency and supply chain testing

- [ ] CI detects dependencies with CVEs exceeding defined thresholds.
- [ ] Transitive dependencies, plugins, base images, and OS packages have scan coverage.
- [ ] Lockfile drift or non-reproducible builds are detected.
- [ ] Packages from untrusted registries/namespace confusion are blocked per policy.
- [ ] SBOM matches the released artifact digest.
- [ ] Failed signature/provenance verification causes the deploy gate to reject.
- [ ] Scanners never print raw secrets or registry credentials to logs.
- [ ] Pipelines from forks cannot read publish/sign/deploy secrets.
- [ ] Emergency dependency patches are built, scanned, tested, and rolled out per playbook.
- [ ] Running artifacts trace back to source revision and builder.

Test scanners using safe fixtures/canaries; never introduce real production credentials or real malicious packages into test pipelines.

## 25. Rollout, rollback, and incident response

**Before rollout**

- [ ] Policies and rule versions are reviewed and owned.
- [ ] Thresholds are tested in staging with production-like traffic.
- [ ] False-positive baselines and expiring exception lists are clear.
- [ ] Dashboards and alerts exist prior to broad enforcement.
- [ ] Plans exist to roll back limiter/egress/dependency configs if unexpected failures occur.

**During rollout**

- [ ] Enable by canary/tenant cohort/route where appropriate.
- [ ] Monitor `429`s, latency, error rates, queue depth, and provider throttling.
- [ ] Verify SSRF blocks do not break legitimate flows outside allowlists.
- [ ] Verify exact running image digests and dependency versions.
- [ ] Do not disable the entire policy on a single false positive; narrow the scope safely.

**During an incident**

- [ ] Tighten limits or disable abused endpoints/features per the incident playbook.
- [ ] Revoke leaked credentials or compromised registry/provider credentials.
- [ ] Block exploited egress destinations and preserve audit evidence.
- [ ] Quarantine artifacts/images with compromised dependencies.
- [ ] Identify affected tenants, users, jobs, destinations, and data.
- [ ] Rebuild/redeploy clean artifacts and re-scan.
- [ ] Record timeline, root cause, scope, decisions, and follow-up owners.

Rollbacks must never reintroduce actively exploited dependency vulnerabilities or open unrestricted egress. If availability must be restored, apply scoped, time-bound mitigations and re-verify controls.

## 26. Evidence to retain for each release

Each release should hold an evidence package linked to the commit and artifact digest:

- Endpoint inventory and rate-limit/quota policy versions.
- Multi-replica integration/load test results.
- SSRF test matrix, URL policy version, and egress/network policies.
- Dependency scan reports, SBOMs, base image digests, and approved exceptions.
- Signature/provenance verification results.
- Redacted secret scan status.
- Runtime config review: timeouts, connection pools, resource limits, proxies, and secret injection.
- Dashboard/alert links or alert test results.
- Release approver, timestamp, rollback reference, and owners for open findings.

Reports must avoid containing raw tokens, passwords, signed URLs, or sensitive payloads. Store evidence with appropriate access controls and retention.

## 27. Go-live summary checklist

**Rate limits and quotas**

- [ ] Endpoints classified by cost and risk level.
- [ ] Rate limits applied appropriately per principal/tenant/client/route.
- [ ] Shared atomic limiters operate across all replicas.
- [ ] Usage quotas, concurrency, queues, and provider caps are defined.
- [ ] `429`, `Retry-After`, retry budgets, and fail modes are tested.
- [ ] Autoscaling does not multiply total quotas.

**SSRF and outbound**

- [ ] All URL/host-accepting flows are inventoried.
- [ ] Scheme, hostname, port, and URL parser policies are explicit.
- [ ] DNS `A`/`AAAA`, private/special IPs, DNS rebinding, and redirects are controlled.
- [ ] HTTP client timeouts, response limits, and TLS verification are enabled.
- [ ] Egress firewalls/proxies block metadata and unnecessary internal networks.
- [ ] Webhooks/fetchers/parsers enforce sandboxing, quotas, and auditing.

**Dependencies and supply chain**

- [ ] Direct/transitive dependencies, plugins, base images, and CI tools are inventoried.
- [ ] Lockfiles/version pinning and registry policies are enforced.
- [ ] SCA, image scans, secret scans, and remediation gates have run.
- [ ] SBOMs, digests, signatures, and provenance are stored/verified per policy.
- [ ] Exceptions have owners, rationales, compensating controls, and expirations.

**Operations**

- [ ] Dashboards, alerts, and auditing are verified.
- [ ] Rate limit, SSRF, dependency, and failure-mode tests have passed.
- [ ] Canary rollout, rollback, and incident playbooks exist.
- [ ] Release evidence ties to commits and artifact digests.

## Conclusion

Rate limits and quotas must key off verified identities/resources, use shared enforcement, and hold constant under autoscaling. SSRF defenses must span URL parsers, DNS, actual connection IPs, redirects, HTTP clients, and network egress; checking input hostnames alone is insufficient. Dependency security requires inventorying transitive packages, plugins, base images, and CI tools while combining vulnerability scanning, lockfiles, SBOMs, provenance, and owned remediation. Before go-live, require evidence of multi-replica testing, negative SSRF cases, dependency gates, observability, and rollback readiness. The checklist is complete only when policies truly operate at runtime and remain verifiable after release.
