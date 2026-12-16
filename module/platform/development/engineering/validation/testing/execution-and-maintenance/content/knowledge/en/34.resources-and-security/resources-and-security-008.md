# Ensuring Tests Do Not Accidentally Target the Wrong Endpoint or Environment

A test can be written correctly and still cause severe damage if it connects to the wrong endpoint. For example, a data-deletion test might hit a production base URL, a cleanup script might connect to a live database, browser automation might sign into a real customer tenant, or a CI job might pull deployment credentials by mistake. These incidents usually stem from ambiguous environment configuration, convenient fallbacks, dynamically concatenated URLs, or overly broad access permissions.

Endpoint and environment verification is a mandatory safeguard before tests create, modify, delete, or transmit data. The goal is to declare destinations explicitly, allow only approved targets, use narrowly scoped credentials, and enforce blocks across multiple layers when configuration is wrong. Never rely on a flag like `NODE_ENV=test` to assume requests will hit a test system; such variables typically configure application mode rather than verifying the destination server.

## 1. Endpoints Requiring Control

A test run can communicate with many systems beyond the primary API:

| Endpoint / Resource | Examples | Risk If Misconfigured |
|---|---|---|
| Web/API base URL | Web app, REST, or GraphQL API | Logging in, creating orders, updating, or deleting real data |
| Database | JDBC URL, connection string, schema | Running migrations, truncates, or cleanup against the wrong database |
| Identity provider | OAuth/OIDC issuer, SSO, token endpoint | Creating sessions or affecting real accounts |
| Message broker | Queue, topic, event bus | Publishing messages into production processing flows |
| Object storage | Bucket, container, blob endpoint | Overwriting or deleting real files |
| Email/SMS/payment | SMTP, notifications, payment gateway | Sending real communications or live financial transactions |
| Webhook/callback | Event receiver or callback URL | Calling unintended external services or production endpoints |
| Browser/Grid | Selenium Grid, Playwright browser service | Launching sessions on non-test infrastructure |
| Cloud control plane | Region, project, subscription, account | Creating or deleting resources outside test scope |

Inventory endpoints by environment and document owner, hostname, port, protocol, tenant/project, data type, and allowed actions. A "staging" environment may still connect to live payment gateways or hold production-like data; an environment's name alone does not prove all its dependencies are safe.

## 2. Distinguishing Execution Mode from Target Environment

The following variables serve distinct purposes:

- `NODE_ENV=test`, `SPRING_PROFILES_ACTIVE=test`, or similar profiles typically select application/test framework settings.
- `TEST_TARGET_ENV` specifies the target environment tests are permitted to interact with, such as `local`, `qa`, or `staging-test`.
- `API_BASE_URL`, `DB_URL`, `OIDC_ISSUER`, and `STORAGE_ENDPOINT` specify the actual addresses of each dependency.
- Credentials and tenant/project define the identity and permission scope of requests.

Never infer `TEST_TARGET_ENV` from `NODE_ENV`. Never fall back to `localhost`, staging, or production when a URL variable is missing. If any required configuration is absent, tests must abort before sending requests.

The target environment should be a constrained allowlist enum. For instance, a test runner may accept `local`, `qa`, and `staging-test`—never declaring `production` as a valid option. Provide a complete, cohesive set of endpoints and credentials per environment rather than mixing partial profiles.

## 3. Explicit Declarations and Fail-Closed Behavior

Fail-closed means denying operations whenever the endpoint or environment cannot be verified. This is vital for tests with side effects because a "helpful" default value could point to a live system.

Example configuration explicitly declaring environment and endpoints:

```yaml
testTarget:
  environment: qa
  apiBaseUrl: https://api.qa.example.test
  webBaseUrl: https://web.qa.example.test
  oidcIssuer: https://identity.qa.example.test
  databaseName: app_test_qa
  tenantId: qa-automation
  allowedHosts:
    - api.qa.example.test
    - web.qa.example.test
    - identity.qa.example.test
```

This is an illustrative configuration. The `.example.test` domain is used as an example and should be replaced with approved organizational test hostnames. Never set a production URL as a fallback. Even when endpoints come from a secret/config store, validate them against version-controlled policy.

Configuration rules should enforce:

- Target environment must be explicitly provided and belong to the allowed enum.
- Every required endpoint must be present; any missing endpoint fails preflight.
- Hostname and port must match a concrete allowlist.
- Protocol must comply with policy—typically HTTPS outside localhost.
- Reject URLs containing usernames/passwords, fragments, or unexpected queries.
- Never silently fall back to application defaults.
- Record verified configuration in run metadata while masking credentials and sensitive data.

## 4. Validating URLs with Parsers and Exact Allowlists

Never validate hostnames using loose string checks such as `host.includes("qa.example.test")` or `endsWith("example.test")` without domain boundaries. A spoofed hostname can contain the allowed substring while belonging to a completely different domain, such as `api.qa.example.test.attacker.invalid`.

A validator should parse URLs using a standard library and compare normalized hostnames against an allowlist. TypeScript example:

```ts
type TestEnvironment = 'local' | 'qa' | 'staging-test';

type EndpointPolicy = {
  environment: TestEnvironment;
  allowedHosts: string[];
  allowedPorts: number[];
  allowedHttpHosts: string[];
};

function validateTestEndpoint(raw: string, policy: EndpointPolicy): URL {
  if (!raw) throw new Error('TEST_ENDPOINT_REQUIRED');

  const url = new URL(raw);
  const hostname = url.hostname.toLowerCase().replace(/\.$/, '');
  const port = Number(url.port || (url.protocol === 'https:' ? 443 : 80));
  const allowedHosts = new Set(
    policy.allowedHosts.map((host) => host.toLowerCase().replace(/\.$/, '')),
  );

  if (!['local', 'qa', 'staging-test'].includes(policy.environment)) {
    throw new Error('TEST_ENVIRONMENT_NOT_ALLOWED');
  }
  if (!allowedHosts.has(hostname)) throw new Error('TEST_HOST_NOT_ALLOWED');
  if (!policy.allowedPorts.includes(port)) throw new Error('TEST_PORT_NOT_ALLOWED');
  if (url.protocol !== 'https:' && !(
    policy.environment === 'local' &&
    url.protocol === 'http:' &&
    policy.allowedHttpHosts.includes(hostname)
  )) {
    throw new Error('TEST_PROTOCOL_NOT_ALLOWED');
  }
  if (url.username || url.password || url.hash || url.search) {
    throw new Error('TEST_URL_CONTAINS_UNEXPECTED_COMPONENTS');
  }

  return url;
}
```

This example permits exact hostnames only. When multiple hostnames are required, enumerate each explicitly rather than using broad wildcards. Adapt the validator for default ports, IPv6, proxies, and URLs carrying base paths according to your architecture. Never embed passwords in URLs.

If subdomains must be allowed, verify suffix boundaries explicitly—such as `hostname === base || hostname.endsWith('.' + base)`—and apply only to organization-controlled domains. Never use bare `endsWith(base)`. Exact host allowlists remain best for endpoints with write/delete capabilities.

## 5. Verifying Hostname, Port, Scheme, and Path Together

Checking only the hostname may be insufficient. A valid host can run multiple services on different ports; a reverse proxy can route paths to different backends; plain HTTP can expose tokens over the wire.

Verify:

- Scheme: `https` by default; allow `http` only on controlled local loopback addresses.
- Hostname: exact allowlist match.
- Port: in the approved list, rejecting arbitrary ports.
- Base path: allow only expected API prefixes if systems share a host.
- URL components: reject unexpected userinfo, query strings, or fragments.
- TLS: verify certificates; never disable certificate validation to "fix" a test.
- Redirects: never automatically follow redirects to unverified hosts.

For write or delete endpoints, consider restricting allowed methods and routes as well. For instance, a test that only reads a health endpoint should not receive a client authorized to issue DELETE across the entire API. Client-side route checks are a helpful guardrail; true enforcement must still reside on the server.

## 6. Controlling Redirects and DNS

An initially valid URL can return a redirect pointing to another host. If an HTTP client follows redirects automatically, the subsequent request can escape the allowlist. For clients performing side effects, disable auto-follow or revalidate each `Location` header before proceeding. Never forward `Authorization` headers to another host.

DNS is also part of destination resolution. Hostname allowlists do not fully protect against misconfigured DNS, DNS rebinding, or misrouted proxies. For sensitive environments:

- Use managed internal DNS zones and verify runner resolvers.
- Restrict outbound traffic via firewalls, proxies, or network policies.
- Block routes from test runners to production subnets/accounts unless explicitly approved.
- For internal endpoints, verify hostnames and IP addresses per network policy; avoid hardcoding IPs when using dynamic service discovery.
- Verify redirect and proxy configurations before sending credentials.

Do not rely solely on a preflight DNS lookup and then permit arbitrary subsequent connections. Network egress controls provide stronger protection because they enforce policy on the actual traffic path.

## 7. Server-Side Environment Identity Verification

After validating URLs, call a side-effect-free identity endpoint—such as `/health/identity` or an automation metadata endpoint. The response can return environment ID, project ID, tenant, or deployment identity.

Before running tests with write operations:

1. Call the identity endpoint using test credentials.
2. Confirm the returned environment ID matches `TEST_TARGET_ENV`.
3. Confirm tenant/project matches the automation namespace.
4. Confirm service version or build if tests require version verification.
5. Abort if identity mismatches or the endpoint fails to respond.

Identity responses serve as an extra verification layer, not a substitute for allowlists and network controls. A misconfigured production service could return an incorrect header or body; never treat a string like `environment=qa` as sole proof.

Example metadata to record in the run:

```json
{
  "target_environment": "qa",
  "api_host": "api.qa.example.test",
  "environment_id": "qa-cluster-2",
  "tenant_id": "qa-automation",
  "identity_verified": true
}
```

Never log access tokens, passwords, cookies, or connection strings containing credentials in metadata. Record only non-sensitive identifiers needed for traceability.

## 8. Dedicated Credentials and Least Privilege

Even if a test hits the wrong endpoint, narrowly scoped credentials limit damage. Each environment should have dedicated automation service accounts scoped strictly to the test tenant/schema/project with short token lifetimes.

Practices:

- Never use production credentials in pull requests, nightlies, or test runners.
- Separate secret stores by environment and pipeline trust level.
- Use roles carrying only needed permissions, e.g., CRUD inside an isolated test tenant.
- Use read-only roles for read-only tests.
- For migration tests, grant DDL permissions strictly on an isolated test database/schema.
- Scope deletion permissions by namespace or tenant if supported by the application.
- Use short-lived tokens, revoke when runs end, and rotate on suspected exposure.
- Never print secrets in exceptions, debug logs, URLs, or command lines.
- Never grant cloud, database, or identity provider admin rights for test setup convenience.

Staging credentials may still grant access to sensitive data or live integrations. Audit permissions per dependency rather than trusting secret names alone.

## 9. Protecting Databases and Migrations

Test databases need dedicated verification because connection strings encode hostnames, database names, schemas, users, and SSL modes. Merely checking that `DB_URL` contains the word `test` is insufficient.

Before running migrations, seeds, or cleanup:

- Verify hostname/port against the database allowlist.
- Verify database name and schema are on the approved test list.
- Verify the user is a test service account, not a production account.
- Verify roles and grants cover only the intended scope.
- Check tenant/project and environment markers from server metadata when available.
- Reject missing database URLs or fallback values.
- Run destructive tests on ephemeral databases/schemas created specifically for the run.

For hazardous operations such as `DROP`, `TRUNCATE`, destructive migrations, or broad cleanup, enforce guards at the migration/cleanup layer and constrain DB privileges so statements cannot affect anything outside the test schema. Never rely on developers "remembering to pick the right database."

Example pre-migration guard logic:

```ts
type DatabaseTarget = {
  host: string;
  database: string;
  username: string;
  environment: string;
};

function assertSafeDatabase(target: DatabaseTarget): void {
  const allowedHosts = new Set(['db.qa.example.test', '127.0.0.1']);
  const allowedDatabases = new Set(['app_test_qa', 'app_test_local']);

  if (!allowedHosts.has(target.host)) throw new Error('DB_HOST_NOT_ALLOWED');
  if (!allowedDatabases.has(target.database)) throw new Error('DB_NAME_NOT_ALLOWED');
  if (!['qa', 'local'].includes(target.environment)) {
    throw new Error('DB_ENVIRONMENT_NOT_ALLOWED');
  }
  if (!target.username.startsWith('test_')) throw new Error('DB_USER_NOT_ALLOWED');
}
```

This is a sample guard and does not replace TLS authentication, database-side grants, or server identity checks. Never rely on username prefix checks as your sole security mechanism; database roles themselves must be strictly constrained.

## 10. Protecting Accounts, Tenants, and Business Data

Tests creating or deleting accounts must operate inside a dedicated namespace. Test accounts should carry explicit markers such as `automation_run_id` and be created inside an automation-specific tenant. Cleanup must only delete account IDs registered by that exact run.

Avoid:

- Using employee or real customer email addresses in fixtures.
- Sharing a single admin account across all tests.
- Searching users by fuzzy name match and deleting the first hit.
- Deleting all users whose email contains `test` in shared staging.
- Using production tenants to test permissions or cleanup.

Do:

- Create accounts with randomized IDs and run tags.
- Track created IDs in a resource registry.
- Verify tenant ID before updating or deleting.
- Use synthetic data and least privilege.
- Provide cleanup APIs scoped by `run_id` or namespace.
- Verify deletion results and log remaining orphaned resources.

## 11. Protecting Email, SMS, Payment, and Webhook Integrations

These integrations can trigger external side effects even when the primary API points to staging.

- Email/SMS: use mail sinks/catchers or sandbox providers; send only to approved test domains/addresses.
- Payment: use sandbox merchants, test cards/tokens, and sandbox endpoints; block production payment hosts at the network layer.
- Webhook: use dedicated test receivers, verify hostname/port, and disallow arbitrary redirects.
- Push notifications: use sandbox apps/projects and test device tokens.
- Cloud storage: use dedicated buckets/prefixes with policies denying production bucket access.

Never allow routine tests to call production integrations merely for "end-to-end realism." If a production integration flow must be verified, treat it as a separate controlled activity with explicit scope, credentials, data, and approvals—never inherited implicitly by standard test suites.

## 12. Controlling Endpoints in Browser Automation

Browser tests can navigate to URLs via config, in-app links, login redirects, or popups. Checking only the initial base URL is insufficient if pages can navigate to other domains.

Safeguards:

- Configure only verified base URLs in the test runner.
- Verify final URLs after login, redirects, and key navigations.
- Block or alert on requests to non-allowlisted hosts using route interception where appropriate.
- Never disable certificate validation or browser security settings to make tests pass.
- Use isolated profiles/contexts; never reuse real account cookies.
- Validate OAuth issuers, redirect URIs, and callback domains.
- Restrict downloads/uploads to dedicated test directories.

If a test legitimately needs an external service outside the allowlist, declare that host in a separate policy with justification, owner, and route scope. Never open a `*` wildcard just to unblock one failing test.

## 13. Enforcing Guards in the HTTP Client

All test requests should flow through a central client configured from verified endpoints. Avoid letting individual tests concatenate URLs or read environment variables directly, as this creates unprotected paths.

Example using Node `fetch` with blocked redirects:

```ts
const baseUrl = validateTestEndpoint(process.env.API_BASE_URL ?? '', policy);

async function testFetch(path: string, init: RequestInit = {}) {
  const url = new URL(path, baseUrl);

  if (url.origin !== baseUrl.origin) {
    throw new Error('REQUEST_ORIGIN_NOT_ALLOWED');
  }

  return fetch(url, {
    ...init,
    redirect: 'manual',
  });
}
```

This example rejects different origins and disables automatic redirect following. In practice, normalize paths to prevent path traversal or absolute path overrides of the origin; validate `Location` headers against the allowlist if redirects must be followed; never forward authorization headers to other hosts. Do not allow callers to pass `RequestInit` options that override `redirect` after the guard, or wrap options to expose only controlled fields.

Apply equivalent controls to other HTTP clients: redirect policy, TLS verification, proxy, timeouts, and host validation. Never spin up an unguarded secondary client for a special test without review.

## 14. Blocking at the Network and Cloud Layers

Application-level guards catch misconfigurations early, while network policies block traffic even if code takes another path or bypasses guards.

In CI runners or test subnets:

- Allow outbound traffic only to approved test endpoints, artifact stores, and dependencies.
- Block production CIDRs, production DNS zones, or production cloud projects when unnecessary.
- Route through logged proxies/egress gateways to audit hosts and destinations.
- Separate test runners from production deployment runners.
- Use dedicated cloud roles for test projects/subscriptions.
- Never grant production routes or credentials to fork pull requests.
- Review firewall rules whenever adding new dependencies.

In cloud environments, project/account/region are part of the endpoint identity. A bucket named `qa-artifacts` inside a production account is still a production resource. Verify account ID, project ID, subscription, and region via metadata APIs or credential identity—never rely on resource names alone.

## 15. Pre-Run Checks and Pre-Destructive-Action Guards

Implement two preflight layers:

**Run-start preflight** verifies all endpoints, environment settings, credential identities, and dependency health before tests begin.

**Action-time guard** re-validates the target immediately before write/delete/migration commands or sensitive requests. This catches configuration mutated after preflight or code bypassing the primary client.

A preflight should check:

1. Is `TEST_TARGET_ENV` in the allowed enum?
2. Are API, web, identity, DB, queue, and storage endpoints all defined?
3. Do hostnames/ports/schemes match the allowlist?
4. Are TLS certificates valid?
5. Does the identity endpoint confirm the expected environment/project/tenant?
6. Do credentials match the expected service account and scope?
7. Are database role and schema within allowed bounds?
8. Does network egress permit approved dependencies and block production?
9. Do destructive resources reside inside a run-owned namespace?

If any mandatory check fails, abort before sending any request with side effects. Report clear configuration error codes, sanitized endpoint info, and remediation steps.

## 16. Classifying Endpoint and Environment Failures

| Symptom | Possible Cause | Action |
|---|---|---|
| Host not in allowlist | Wrong profile, typo, or overridden URL | Abort test; inspect config source and owner |
| Environment ID mismatch | Endpoint points to wrong cluster/account | Do not run tests; fix profile and re-verify |
| TLS certificate failure | Wrong host, CA, or proxy | Inspect certificate chain; never disable TLS validation |
| Redirect to unexpected host | Misconfigured SSO/proxy/app redirect | Block redirect and check issuer/callback |
| Invalid DB name or role | Wrong connection string/secret | Halt migration/cleanup and check grants |
| HTTP 401/403 | Expired credential or missing scope | Issue appropriately scoped test credentials; never use production secrets |
| Request to production blocked by firewall | Code/config contains wrong call path | Keep block active, fix endpoint, and add a regression test for the guard |
| Queue receives message in wrong project | Wrong broker/namespace | Stop producer, verify project/topic, and clean up test messages if safe |

Never retry policy-rejected endpoint errors indefinitely. These are configuration errors or guard violations, not transient network glitches. Retrying increases the risk of repeating side effects if an earlier request got through.

## 17. Testing the Endpoint Guards Themselves

Guards are code and must be tested. Use unit tests and mock servers to verify both valid cases and cases that must be rejected.

Required test cases:

- Valid test URLs are accepted.
- Missing environment or endpoint is rejected.
- `production` environment is rejected by the test runner.
- Production hosts are rejected.
- Lookalike hosts such as `api.qa.example.test.attacker.invalid` are rejected.
- HTTP scheme outside local is rejected.
- Undeclared ports are rejected.
- URLs with usernames/passwords, fragments, or unexpected queries are rejected.
- Redirects to non-allowlisted hosts are blocked.
- Mismatched environment ID, tenant, or cloud project fails preflight.
- Non-allowlisted database names/schemas or roles are rejected.
- Guards apply to all write/delete clients, not just the primary API client.

Jest example:

```ts
describe('validateTestEndpoint', () => {
  const policy = {
    environment: 'qa' as const,
    allowedHosts: ['api.qa.example.test'],
    allowedPorts: [443],
    allowedHttpHosts: [],
  };

  it('accepts the approved QA endpoint', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test',
      policy,
    )).not.toThrow();
  });

  it('rejects a production or lookalike hostname', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test.attacker.invalid',
      policy,
    )).toThrow('TEST_HOST_NOT_ALLOWED');
  });

  it('rejects an unexpected port', () => {
    expect(() => validateTestEndpoint(
      'https://api.qa.example.test:8443',
      policy,
    )).toThrow('TEST_PORT_NOT_ALLOWED');
  });
});
```

This is a sample test for the validator shown earlier. Add cases for malformed URLs, credentials in URLs, protocols, redirects, and environment mismatches. Never call production to prove a guard blocks production; use fake URLs in unit tests and CI network policies to verify outbound traffic is blocked.

## 18. Configuring CI to Prevent Tests from Using Production Secrets or Endpoints

Test pipelines must hold secrets and permissions independent from deployment pipelines:

- Internal-branch PRs receive only required test secrets.
- Fork PRs receive no secrets capable of writing to environments.
- Production credentials are issued only to protected, approval-gated deploy workflows.
- Test workflows must never inherit the production environment.
- `TEST_TARGET_ENV` and allowlists come from reviewed sources, never arbitrary PR inputs.
- Test jobs run in runners/subnets with outbound traffic to production blocked.
- Log artifacts are scanned or redacted for secrets before upload.
- Changes to allowlists/egress policies require platform/security owner review.

Do not assume hiding secrets in CI UI is sufficient. If a process can read a secret, malicious test code or dependencies can exfiltrate it. Minimizing permissions and restricting network egress are essential controls.

## 19. Recording Safe Metadata for Traceability

When a test is rejected for a bad endpoint, record enough detail to fix configuration without leaking secrets. Log:

- `run_id`, commit SHA, workflow/job ID.
- Verified `TEST_TARGET_ENV`.
- Hostname, port, and scheme with userinfo/query stripped.
- Environment/project/tenant ID returned from the identity endpoint.
- Policy version or commit containing the allowlist.
- Guard error code, timestamp, and preflight stage.
- Non-sensitive credential principal/service account ID.

Never log passwords, bearer tokens, cookies, full connection strings, signed URLs, or payloads containing personal data. When displaying endpoints, log only sanitized origins and mask paths/queries that might hold sensitive IDs.

## 20. Step-by-Step Guard Implementation Process

1. **Inventory:** list API, DB, identity, queue, storage, webhook, email/payment, and cloud targets.
2. **Classify:** identify read-only endpoints, side-effect endpoints, and endpoints banned in tests.
3. **Allowlist:** declare hosts, ports, schemes, paths, projects/tenants, and owners per environment.
4. **Credentials:** create test service accounts with least privilege and short-lived tokens.
5. **Client wrapper:** route requests through verified clients; enforce redirect, TLS, and proxy controls.
6. **Preflight:** verify environment identity and endpoints before running the suite.
7. **Destructive guards:** verify namespace/tenant/schema immediately before write/delete/migration operations.
8. **Network egress:** block production at firewall/proxy/runner network layers.
9. **Guard tests:** test invalid URLs, lookalike hosts, redirects, and environment mismatches.
10. **Observability:** log sanitized metadata and alert on every guard rejection.
11. **Review:** govern allowlist, credential scope, and network policy changes through review.

## 21. Pre-Test Checklist

- [ ] Target environment is explicitly declared, not inferred from `NODE_ENV`.
- [ ] No production endpoint or credential fallbacks exist.
- [ ] All needed endpoints have allowlisted hostnames/ports/schemes.
- [ ] URLs are parsed and matched exactly; no substring matching is used.
- [ ] Redirects, TLS, proxies, and DNS are controlled.
- [ ] Identity endpoint confirms expected environment, project, and tenant.
- [ ] Credentials are test service accounts with least privilege and TTLs.
- [ ] Database host/name/schema/role fall within test scope.
- [ ] Email/SMS/payment/webhook/storage use sandboxes or test sinks.
- [ ] Browser automation navigates only to permitted hosts.
- [ ] Runners are network-blocked from production when access is unnecessary.
- [ ] Destructive operations verify ownership immediately before execution.
- [ ] Guards have unit tests for both valid URLs and rejected cases.
- [ ] Metadata provides traceability without containing secrets or sensitive data.

## 22. Checklist When Adding a New Endpoint

When a test needs a new dependency, its owner must supply:

| Information | Details to Confirm |
|---|---|
| Purpose | Which behavior does the test need this endpoint to verify? |
| Owner | Which team owns the service and allowlist entry? |
| Environment | Does the endpoint belong to local, QA, staging-test, or sandbox? |
| Host/port/scheme | Exact address and permitted protocol |
| Identity | Corresponding project, account, tenant, or namespace |
| Credentials | Service account, scope, TTL, and secret storage location |
| Side effects | Does it create, modify, delete, send messages, or incur costs? |
| Network | Which runners may access it, and which production routes must stay blocked? |
| Cleanup | How will created resources be reclaimed? |
| Evidence | Which metadata should be saved for traceability without exposing secrets? |

Never add wildcard hosts or open all outbound traffic merely to make one test pass. If a dependency genuinely requires an external endpoint, declare the exact destination, permissions, justification, and owner, then update test guards and network policies accordingly.

Ensuring tests do not accidentally target the wrong endpoint or environment prevents tests from impacting live data, accounts, and services. When target environments are declared explicitly, URLs and identities are verified, credentials are constrained, clients/runners enforce allowlists, and network egress blocks production, misconfigurations are caught before tests cause side effects.