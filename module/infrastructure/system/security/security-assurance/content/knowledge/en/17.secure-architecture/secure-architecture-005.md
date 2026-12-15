# Secure Default: Designing Safe Default System States

A development team deploys a new API to manage reports. In the local environment, the endpoint holds only mock data, so the team temporarily permits unauthenticated access. When the configuration moves to production, a missing environment variable causes the application to fall back to the default `permitAll`. The endpoint runs smoothly, health checks are all green, yet anyone knowing the URL can access reports.

There is no sophisticated flaw in any cryptographic algorithm. The problem stems from the **default state**: when configuration is omitted, the system selects the less secure behavior.

**Secure default** is a design principle in which a system starts in an appropriately protected state: access is restricted, sensitive features remain disabled until explicitly configured, data is protected by default, and missing critical information never causes privileges to open unintentionally. Operators may adjust settings for legitimate needs, yet every exception must be intentional, authorized, and evidenced.

In the **Secure Architecture** chapter of the `SECURITY_SECURITY_ASSURANCE` module, secure default is an assessable architectural principle. You must prove that **a secure baseline is designed, deployed in the target environment, not overridden by another configuration, and continuously monitored as the system changes**.

> **Core rule:** If configuration, identity, authority, tenant context, or verification of a critical security condition is missing, the system must choose the behavior approved by policy as safe. **Never silently open permissions just to keep a request running.**

## 1. What is Secure Default?

**Secure default** is the design of initial configurations, behaviors, and permissions so that a system—upon fresh install, startup, account creation, resource creation, or missing configuration values—retains protection aligned with its threat model.

A secure default typically exhibits these traits:

- **Default deny:** actions are permitted only when an explicit allow rule exists.
- **Least privilege:** accounts, workloads, and users hold only the minimum permissions required for their tasks.
- **Safe configuration:** sensitive options stay restricted; debug modes, anonymous access, and admin rights do not enable themselves.
- **Secure bootstrap:** initial setup avoids shared default passwords or unprotected administrative accounts.
- **Fail-safe behavior:** when authorization or policy checks fail, the system never grants unauthorized access.
- **Data protection by default:** do not collect, share, or retain data beyond default necessity.
- **Explicit opt-in:** features expanding attack surface are turned on only after deliberate configuration and decision.
- **Observable configuration:** security state can be inspected, audited, and compared against a baseline.

Secure default does not mean every feature must be off. The system still needs to operate usefully out of the box. Distinguish **essential functionality with secure configuration** from **sensitive features requiring deliberate enablement**.

### 1.1. Examples of default states

| Component | Insecure default | More secure default |
|---|---|---|
| API | Every route is anonymous | Authentication required; public routes sit in an allowlist |
| Authorization | Allow if no deny rule matches | Deny if no allow rule matches |
| Admin account | Shared `admin/admin` | Controlled bootstrap, MFA, and unique credentials |
| Database | App user is superuser | Dedicated role with required permissions only |
| CORS | `*` for all origins | Approved origins only; no wildcard with credentials |
| TLS | Legacy protocols/ciphers enabled for compatibility | Approved protocol and cipher baseline |
| Session cookie | Missing protection flags | `Secure`, `HttpOnly`, `SameSite` per flow |
| Debug | Detailed output enabled in production | Disabled by default; time-bounded and controlled when enabled |
| Object storage | Public read | Private; access granted per need |
| Kubernetes pod | Runs as root, privileged | Non-root, minimal capabilities, restricted filesystem |
| Logs | Records full request bodies | Records only needed fields; strips secrets and sensitive data |
| Feature flag | New features auto-enabled for everyone | Disabled by default or rolled out under approval |
| Tenant context | Taken from query parameter | Derived from verified identity/context |
| Secret | Sample or hardcoded value | Provisioned from secret manager; sensitive features refuse startup if missing |

This table is directional. Real baselines must reflect architecture, business purpose, environment, and risk; for example, a minimal liveness health endpoint may be public in a deployment model, provided it leaks no configuration details or business data.

## 2. How Secure Default Connects to Secure Architecture Principles

Secure default is typically implemented alongside these principles:

| Principle | Meaning | Relationship to secure default |
|---|---|---|
| **Least privilege** | Grant minimum permissions | New accounts do not receive broad roles |
| **Fail-safe defaults** | Deny by default lacking permission basis | Unknown/undefined policies never resolve to permit |
| **Defense in depth** | Multiple independent protection layers | Safe defaults at gateway, service, database, and storage |
| **Secure by design** | Security embedded into architecture upfront | Defaults are architectural decisions, not post-release hardening |
| **Secure by default** | Product installs/starts securely | Deployers need not hunt down every weak toggle manually |
| **Complete mediation** | Verify authority on every protected access | Not checked solely at login or in the UI |
| **Separation of duties** | Split sensitive tasks | Bootstrap accounts and operators do not auto-gain total power |
| **Minimization** | Shrink data, privilege, and exposed surface | Unneeded data collection/sharing does not auto-enable |
| **Fail securely** | Security errors do not create bypasses | Policy service errors do not fall back to anonymous permit |

### 2.1. Secure by design and secure by default

These two concepts complement each other:

- **Secure by design** requires the architecture to address risks from the moment data flows, trust boundaries, authentication, authorization, and operations are selected.
- **Secure by default** requires the initial configuration of that design to provide appropriate protection without forcing operators to discover every weak option manually.

For example, supporting tenant authorization in the architecture is secure-by-design; if tenant isolation defaults to off so each deployment must remember to enable it, the product is not yet secure-by-default.

### 2.2. Default deny and fail-safe defaults

**Default deny** is the authorization rule: if no matching allow policy is found, the action is rejected.

**Fail-safe default** is the broader principle: when information is missing or an essential security check cannot complete, the system chooses a state that does not weaken protection.

Examples:

- No authenticated principal → deny access to login-required routes.
- No trusted tenant context → do not query tenant data.
- Policy engine timeout → do not auto-approve sensitive transactions.
- No explicit retention policy → do not auto-purge irrecoverable data.
- No valid TLS config → do not downgrade to weak protocols just to connect.
- Cannot retrieve signing secret → do not fall back to a sample private key in a file.

**Fail-safe does not always mean halting the entire system.** Determine which actions can degrade safely. For example, a system may continue serving public information pages while temporarily refusing money transfers or document signing.

## 3. Designing Context-Aware Secure Baselines

A baseline is the minimum configuration and behavior set approved by the organization for a given workload class or environment.

Do not apply the exact same configuration set to a developer laptop, staging, production, batch workers, and systems handling sensitive data. Equally, do not let individual teams redefine core security defaults without governance.

### 3.1. Baseline layers

| Layer | Scope | Baseline example |
|---|---|---|
| **Platform baseline** | OS, runtime, containers, Kubernetes, cloud accounts | Non-root, patch policy, restricted metadata, logging |
| **Network baseline** | Ingress, egress, segmentation, DNS, TLS | Open only needed ports, egress allowlists per use case |
| **Identity baseline** | Users, service accounts, workload identities | MFA for admins, short-lived credentials, least privilege |
| **Application baseline** | APIs, sessions, authorization, input validation | Authenticated by default, deny unknown routes |
| **Data baseline** | Databases, object storage, logs, backups | Private storage, encryption, retention, tenant isolation |
| **Operations baseline** | Monitoring, incident response, deployment, backups | Audit logs, alerting, recovery tests |
| **Privacy baseline** | Data collection, notice, choice, retention | Disable unneeded tracking, schema minimization |

### 3.2. Baselines must have an owner and version

A baseline can record:

- ID and version.
- Scope of applicability and workload types.
- Mandatory configurations and default values.
- Cases permitted for customization.
- Approving owner and implementation owner.
- Drift detection methods.
- Testing methods.
- Effective date, review date, and change history.

Do not keep baselines solely as prose documents. Express automatable parts as **configuration-as-code**, policy-as-code, or CI/CD checks, linked back to documentation explaining the rationale.

## 4. Secure Default in Authentication and Account Bootstrap

### 4.1. No shared default accounts

A product must not ship pre-installed accounts like `admin/admin`, hardcoded passwords in images, or a shared private key across all customers.

A secure bootstrap workflow may:

1. Create an initial administrative identity via an authenticated deployment mechanism.
2. Require changing temporary credentials or completing enrollment before opening admin functions.
3. Enforce MFA or strong authentication per policy.
4. Assign minimal privileges to the bootstrapper; special privileges are granted separately.
5. Emit audit events capturing creator, timestamp, source, and scope.
6. Invalidate bootstrap tokens/secrets upon completion.
7. Maintain a separate, monitored, and post-audited break-glass workflow.

If the system starts without an initial admin user, initialize safely through an identity provider or deployment control plane; never let a public admin UI create the first user simply by visiting a URL.

### 4.2. Password and authentication policy

Secure defaults commonly include:

- No default passwords or shared credentials.
- Never store plaintext passwords; use an appropriate password hashing scheme with reviewed parameters.
- MFA for sensitive roles per risk policy.
- Login attempt throttling and anomaly detection without creating easily abused lockouts.
- Short-lived, single-use reset/recovery tokens not leaked via logs or referrers.
- Never bypass authentication merely because an environment is internal.
- Separate service identities from human identities.

Specific password rules must align with the standards/guidelines adopted by the organization. Never hardcode a universal length or rotation cadence for every system.

### 4.3. Sessions and tokens

| Component | Default to verify |
|---|---|
| Session cookie | Appropriate `Secure`, `HttpOnly`, `SameSite`; minimal domain/path scope |
| Session lifetime | Idle/absolute lifetimes matched to risk level |
| Logout | Destroy or invalidate sessions per model |
| Token audience | Scoped strictly to the target API/resource |
| Token expiry | Bounded lifetime; controlled refresh/renewal |
| CSRF | Protections matched to authentication and request style |
| CORS | Explicit origins; never wildcard with credentials |
| Recovery | Never weaker than normal authentication |

An application must not issue admin-level tokens simply because a user completed login. **Authentication establishes identity; authorization decides permitted actions.**

## 5. Secure Default in Authorization and Tenant Isolation

This is one of the areas where wrong defaults cause the greatest damage.

### 5.1. Deny when no rule matches

An authorization engine should distinguish:

- **Explicit allow:** a specific policy permits the action on the resource.
- **Explicit deny:** a policy forbids the action.
- **No matching rule:** no basis to allow; default result is deny.
- **Unknown/error:** policy cannot be evaluated; sensitive actions are denied or routed to appropriate review.

Avoid logic like `if (policy == null) return true;` or treating a policy-service exception as “temporarily allowed.”

### 5.2. Tenant context must come from a trusted source

Suppose a tenant A user calls:

```http
GET /api/reports?tenantId=tenant-B
```

If the backend trusts `tenantId` from the query parameter, the user can attempt to access tenant B’s data. Secure default requires:

- Deriving tenant context from a verified principal/identity or controlled delegation.
- Checking resource tenant ownership server-side.
- Always attaching tenant scope to repositories/queries.
- Including tenant context in cache keys.
- Carrying verified context into exports, background jobs, and queue consumers.
- Exposing no admin/debug bypass endpoints outside policy.
- Denying unknown tenants or missing context.

Never treat UI filtering showing only tenant A’s data as tenant isolation. Enforcement must happen at the backend/data access boundary.

### 5.3. Minimal default permissions

When creating a new user, never auto-assign `ADMIN` or all roles just to avoid onboarding friction. Some roles may need minimal read access; write/delete/admin privileges must be granted explicitly.

When creating a new service account/workload, never grant read access to all buckets, calls to all APIs, or secrets across an entire namespace by default. Assign permissions strictly by workload purpose.

## 6. Secure Default for APIs, Networks, and Browsers

### 6.1. API exposure

- New routes require authentication by default.
- Public routes must be explicitly listed with an owner and rationale.
- Sensitive methods (write/delete/admin/export) require explicit authorization.
- Never expose debug, schema explorers, admin consoles, or actuator details publicly.
- Never return stack traces, internal hosts, SQL, tokens, or secrets in error responses.
- Rate limits/abuse protections must have baselines per endpoint class.
- Input sizes, upload types, timeouts, and pagination must have bounds.
- Never let clients specify arbitrary callback URLs or outbound targets without appropriate SSRF controls.

**Allowlisting public endpoints** is far safer than trying to list every route requiring protection on a deny list that becomes incomplete whenever a new route is added.

### 6.2. CORS

CORS is not an authentication mechanism. It is a browser policy controlling which web origins may read responses under specific conditions.

Suitable defaults usually include:

- Disable broad CORS when cross-origin browser access is unnecessary.
- Specify explicit origins when required.
- Never combine `Access-Control-Allow-Origin: *` with credentials.
- Restrict methods/headers to what is required.
- Verify preflight and origin normalization.
- Never blindly reflect any incoming `Origin` header from the request.

### 6.3. TLS and security headers

Baselines typically require:

- HTTPS for paths carrying sensitive data or credentials.
- Disabling weak protocols/ciphers per approved crypto policy.
- Managed certificates with monitored renewal.
- HSTS once full domain/subdomain HTTPS operations are ready.
- Content Security Policy matched to the web application.
- `X-Content-Type-Options: nosniff`, framing policy, and Referrer Policy as appropriate.
- Never putting secrets or sensitive data in URLs.

Do not blindly enable HSTS `includeSubDomains` or `preload` if subdomains do not yet support HTTPS. An overly broad header can break legitimate services; test baselines across the full domain scope.

## 7. Secure Default in Data Protection and Privacy

Systems should protect data by default from the moment records, files, logs, and events are created.

### 7.1. Data minimization

- Collect only fields required for defined purposes.
- Do not enable optional telemetry/tracking without an explicit decision.
- Do not log raw request bodies, passwords, tokens, secrets, or sensitive data.
- Bound retention; never retain indefinitely by default.
- Use synthetic or artificial data in development environments where suitable.
- Restrict exports, downloads, and sharing by default.

### 7.2. Encryption and key management

- Encrypt sensitive data per policy and threat model.
- Never use sample, shared, or default keys in production.
- Scope key permissions by service/purpose.
- Never hardcode secrets in repositories or container images.
- Ensure key rotation and revocation have owners, evidence, and procedures.
- Never treat encryption as a substitute for authorization, retention, or disposal.

### 7.3. Privacy settings

If a data-collection feature is unnecessary for the core service, do not leave it enabled just because an SDK defaults to enabled. Assess purpose, legal basis, opt-in/choice, affected individuals, and server-side enforcement paths.

**Secure default and privacy by default intersect**: minimizing data, restricting permissions, and avoiding automatic intrusive behavior. Still, privacy impact/assurance assessments must still evaluate purpose, necessity, transparency, and impact on individuals.

## 8. Secure Default for Secrets and Configuration

### 8.1. Secrets have no default values

Dangerous example:

```java
String signingKey = System.getenv().getOrDefault(
        "SIGNING_KEY", "development-secret");
```

If the environment variable is missing in production, the app starts using a well-known secret. A safer default is **refusing to start sensitive features or the application** when a mandatory secret is missing, logging an error without exposing any value.

```java
String signingKey = System.getenv("SIGNING_KEY");
if (signingKey == null || signingKey.isBlank()) {
    throw new IllegalStateException(
            "Required signing configuration is missing");
}
```

In production, secrets should be supplied by a secret manager/HSM/KMS per an appropriate model with rotation and access auditing. Environment variables are not automatically safe secret stores; examine how runtimes, orchestrators, crash dumps, and diagnostics handle them.

### 8.2. Fail-safe configuration

Sensitive configs should distinguish:

- **Missing:** not supplied.
- **Invalid:** malformed or out-of-range value.
- **Explicitly disabled:** intentionally turned off by authorized personnel.
- **Enabled:** configured and approved.
- **Unknown:** state cannot be determined.

Do not collapse all of these into a default `false` boolean if that prevents the app from noticing an unconfigured mandatory control. For critical controls, **missing must fail startup** or lock the feature rather than silently disabling it.

For example, production must refuse to run if `authorization.defaultDecision` is not `DENY`, or if the public route list is not approved per policy.

### 8.3. Configuration precedence

When settings come from files, environment variables, command-line flags, secret managers, and remote configs, you must know **which source wins**. A stale environment variable silently overriding the baseline can render secure file defaults ineffective.

Best practices:

- Document precedence order.
- Validate effective configuration after merging.
- Separate ordinary configuration from secrets.
- Enforce schemas/versions and allowed values.
- Audit runtime changes.
- Restrict who can edit remote configs/feature flags.
- Alert when production drifts from baseline.

## 9. Secure Default in Errors, Logs, and Monitoring

### 9.1. Error handling

Return generic messages to clients by default while keeping technical details inside controlled log channels. Never expose:

- Unneeded stack traces and internal class names.
- SQL queries, table names, hostnames, or sensitive topology.
- Session IDs, access tokens, API keys, or secrets.
- Personal data inside exception messages.
- Keys, PINs, or HSM details.

Never swallow exceptions and return success. Security check errors must be distinguished from business errors and logged adequately for investigation.

### 9.2. Logging

A logging baseline should specify:

- Authentication/authorization events, admin actions, and policy changes.
- Actor/principal, resource/action, outcome, timestamp, and correlation ID.
- Which fields may be logged and which must be redacted.
- Log access permissions and retention limits.
- Tamper/deletion protections and time synchronization.
- Alerts for privileged actions, deny spikes, config drift, and audit pipeline failures.

**More logging does not mean more security.** Logging entire payloads can create extra sensitive data stores and increase compromise impact.

## 10. Secure Default in Containers, Kubernetes, and Cloud

### 10.1. Container baseline

Containers should run with minimal defaults:

- Run non-root where supported by the application.
- Avoid privileged mode unless specifically justified and approved.
- Drop unnecessary Linux capabilities.
- Use a read-only root filesystem where suitable.
- Enforce CPU/memory and process limits.
- Do not mount host paths or Docker sockets by default.
- Use minimal images, pin digests/versions, and verify provenance.
- Never bake secrets into image layers.

Illustrative manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reports-api
  namespace: reports-prod
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/reports-api@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
```

This is an example configuration to adapt to actual images/runtimes. If the application must write temporary files, mount a dedicated volume with appropriate permissions and capacity limits rather than making the entire filesystem writable.

### 10.2. Service accounts and RBAC

- Do not automount Kubernetes API tokens if the workload does not need them.
- Dedicate service accounts per workload/purpose.
- Never grant `cluster-admin` by default.
- Restrict permissions to create pods, `exec`, read secrets, modify role bindings, and impersonate.
- Separate namespaces/environments along trust boundaries.
- Also audit permissions of workload creators, as they might attach privileged service accounts.
- Maintain an inventory and periodic review to clean up ownerless service accounts.

### 10.3. Network policies and cloud security groups

Default-deny ingress/egress shrinks network attack surface, but explicit allow rules must be designed for required DNS, identity providers, logging, dependencies, and health checks. Accidentally breaking dependencies often tempts ops teams to open overly broad temporary firewalls.

Verify that the **network policy engine actually enforces rules**, not merely that manifests apply. In Kubernetes, behavior depends on the CNI/provider; unsupported policies may silently provide zero enforcement.

### 10.4. Cloud resources

- Object storage is private by default.
- Databases have no public endpoints unless backed by an approved architecture and controls.
- Security groups/firewalls open only required sources/destinations.
- IAM roles avoid `*` wildcards unless backed by clear rationale and scope.
- Metadata services are protected against improper access.
- Audit trails and encryption are enabled per baseline.
- New resources require owner, classification, tags, and policy.

## 11. Secure Default for Feature Flags and New Features

Feature flags control rollouts, yet can become a **bypass path** if security flags are misconfigured.

Examples:

- `skipAuthorization=true` enabled for testing and forgotten.
- `debugEndpoints=true` in production.
- `allowCrossTenant=true` left over from a migration.
- `disableMfa=true` for a user cohort.
- `legacyTokenValidation=true` with no sunset date.

Principles:

1. Never create security-bypass flags as a normal way for the application to work.
2. Sensitive flags need an owner, approval, scope, expiry, and auditing.
3. Missing or failed flag loads must follow a defined safe behavior.
4. Flags must be evaluated server-side, never solely by hiding UI elements.
5. Test flag on/off states, config-service outages, and stale caches.
6. Enforce cleanup of old flags to avoid accumulating legacy bypasses.
7. Never allow a flag to grant broader privileges than the baseline without a formal risk decision.

For feature rollouts, defaulting to off can be safe; however, if the change is a mandatory security fix, handle it through a dedicated rollout/rollback process so feature flags cannot accidentally disable protections.

## 12. Fail-Safe Behavior and Graceful Degradation

A critical design question is: **what happens when a security dependency becomes unavailable?**

| Failing component | Dangerous fallback | Safe behavior to consider |
|---|---|---|
| Authorization service | Allow all requests to preserve uptime | Deny sensitive actions; continue serving public parts |
| Identity provider | Temporarily skip authentication | Reject new logins; handle valid existing sessions per policy |
| KMS/HSM | Use hardcoded/software fallback keys | Defer sensitive crypto operations or use approved DR |
| Policy/config service | Use permissive default config | Use verified last-known-good or deny per risk policy |
| Audit pipeline | Continue sensitive actions without auditing | Controlled queueing or pause actions requiring mandatory audit |
| Tenant registry | Fall back to a shared default tenant | Deny data access if tenant cannot be determined |
| Secrets manager | Use placeholder secret | Refuse to start functions needing that secret |
| Rate limiter | Disable limits on service error | Apply safe local limits or deny per policy |

### 12.1. Fail-closed can impact availability

If every dependency failure halts the entire application, it can cause DoS or operational disruption. Therefore, **classify operations**:

- **High-impact:** transaction signing, privilege changes, PII exports, fund transfers → fail closed.
- **Low-risk/public:** public content or minimal liveness health → may continue.
- **Degraded read-only:** may serve cached data if authorization and freshness remain guaranteed.
- **Recovery/emergency:** authorized, monitored, and post-audited break-glass path.

Do not apply one blanket default to every endpoint. Each degraded mode needs a **threat model, scope, owner, and tests**.

```mermaid
flowchart TD
    A[Request arrives] --> B{Principal authenticated?}
    B -- No --> X[DENY]
    B -- Yes --> C{Tenant and resource verified?}
    C -- No --> X
    C -- Yes --> D{Explicit allow policy?}
    D -- No --> X
    D -- Yes --> E{Policy service healthy and result valid?}
    E -- No --> F[Fail-safe per risk policy]
    E -- Yes --> G[Check action and scope]
    G --> H{Permitted?}
    H -- No --> X
    H -- Yes --> I[Execute and audit]
```

## 13. Secure Default in Java 17: Default-Deny Policy

The example below illustrates a simple authorization policy. A request is permitted to read a report only when:

- The principal was authenticated by a trusted component.
- It holds the `REPORT_READER` role.
- The principal’s tenant matches the resource’s tenant.
- The route is supported.

All other cases are denied. This example **does not replace** framework authentication, database row-level security, or endpoint authorization in a real application.

```java
import java.util.Objects;
import java.util.Set;

record VerifiedPrincipal(
        String subject,
        String tenantId,
        Set<String> roles) {}

record ReportResource(
        String reportId,
        String tenantId) {}

enum AccessDecision {
    ALLOW,
    DENY
}

final class SecureDefaultPolicy {
    private SecureDefaultPolicy() {}

    static AccessDecision canReadReport(
            VerifiedPrincipal principal,
            ReportResource report) {

        if (principal == null || report == null
                || principal.subject() == null
                || principal.subject().isBlank()
                || principal.tenantId() == null
                || principal.tenantId().isBlank()
                || principal.roles() == null
                || report.reportId() == null
                || report.reportId().isBlank()
                || report.tenantId() == null
                || report.tenantId().isBlank()) {
            return AccessDecision.DENY;
        }

        if (!Objects.equals(
                principal.tenantId(), report.tenantId())) {
            return AccessDecision.DENY;
        }

        if (!principal.roles().contains("REPORT_READER")) {
            return AccessDecision.DENY;
        }

        return AccessDecision.ALLOW;
    }
}
```

### 13.1. JUnit 5: testing default deny

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SecureDefaultPolicyTest {
    private static ReportResource report(String tenant) {
        return new ReportResource("report-42", tenant);
    }

    @Test
    void allowsReaderWithinOwnTenant() {
        var principal = new VerifiedPrincipal(
                "user-1", "tenant-A", Set.of("REPORT_READER"));

        assertEquals(AccessDecision.ALLOW,
                SecureDefaultPolicy.canReadReport(
                        principal, report("tenant-A")));
    }

    @Test
    void deniesCrossTenantAccess() {
        var principal = new VerifiedPrincipal(
                "user-1", "tenant-A", Set.of("REPORT_READER"));

        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        principal, report("tenant-B")));
    }

    @Test
    void deniesWhenRoleIsMissing() {
        var principal = new VerifiedPrincipal(
                "user-1", "tenant-A", Set.of("REPORT_WRITER"));

        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        principal, report("tenant-A")));
    }

    @Test
    void deniesUnknownPrincipalOrResource() {
        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        null, report("tenant-A")));
        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        new VerifiedPrincipal(
                                "user-1", "tenant-A",
                                Set.of("REPORT_READER")), null));
    }

    @Test
    void deniesMissingTenantAndEmptyRoleSet() {
        var missingTenant = new VerifiedPrincipal(
                "user-1", null, Set.of("REPORT_READER"));
        var noRoles = new VerifiedPrincipal(
                "user-1", "tenant-A", Set.of());

        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        missingTenant, report("tenant-A")));
        assertEquals(AccessDecision.DENY,
                SecureDefaultPolicy.canReadReport(
                        noRoles, report("tenant-A")));
    }
}
```

These tests verify several logic branches. They **do not prove** `VerifiedPrincipal` is constructed properly from verified tokens or that every repository/API invokes the policy. Integration tests are needed for authentication, route mapping, database tenant filters, cache keys, exports, and background jobs.

### 13.2. Never create bypasses via exceptions

Anti-pattern:

```java
try {
    return authorizationService.isAllowed(principal, resource);
} catch (RuntimeException ex) {
    return true; // FAIL OPEN: insecure
}
```

Safer behavior for a sensitive operation:

```java
try {
    return authorizationService.isAllowed(principal, resource);
} catch (RuntimeException ex) {
    securityAudit.recordAuthorizationUnavailable(
            principal.subject(), resource.id());
    return false; // DENY when unable to verify
}
```

In production, categorize failures, ensure logging never leaks sensitive data, and handle null principals/resources. If the audit service also fails, enforce policy for sensitive actions along with durable buffering/alerts; do not assume a single log line satisfies all audit requirements.

## 14. Sample Secure Configuration Baseline in YAML

This is a learning configuration example. Values must be tailored to your framework, architecture, and organizational policy.

```yaml
baseline_id: "APP-SECURE-DEFAULT-01"
version: "1.0"
environment: "production"

authentication:
  required_by_default: true
  anonymous_routes:
    - "/health/live"
  admin_mfa_required: true
  default_credentials_enabled: false

authorization:
  default_decision: "DENY"
  unknown_principal: "DENY"
  unknown_tenant: "DENY"
  cross_tenant_access: "DENY"
  privileged_roles_require_explicit_grant: true

session:
  secure_cookie: true
  http_only_cookie: true
  same_site: "LAX"
  idle_timeout_minutes: 20
  absolute_timeout_minutes: 480

network:
  https_required: true
  cors:
    enabled: false
    allowed_origins: []
    allow_credentials: false
  debug_endpoints_public: false

data:
  collection_minimized: true
  encryption_required_for_sensitive_data: true
  retention_schedule_required: true
  public_storage_default: false

secrets:
  hardcoded_defaults_allowed: false
  missing_required_secret: "FAIL_STARTUP"
  source: "approved-secret-manager"

runtime:
  debug_mode: false
  run_as_non_root: true
  read_only_root_filesystem: true
  privileged_container: false
  default_service_account_token_mount: false

logging:
  redact_credentials: true
  redact_sensitive_payloads: true
  audit_admin_actions: true
  audit_retention_policy_required: true

change_control:
  baseline_owner: "<security-platform-owner>"
  approval_reference: "<approved-baseline-decision>"
  review_due: "<date>"
```

Do not copy this YAML into every application without review. For example, `/health/live` must genuinely return only minimal liveness status; if it leaks version, dependencies, database status, or topology, it is no longer a safe public route.

## 15. Secure Default for Databases, Storage, and Messaging

### 15.1. Database

- Application accounts never use superuser/root.
- Separate read/write roles per use case if needed.
- Enforce tenant scoping at query/data access boundaries.
- Database listeners are non-public by default.
- TLS, encryption at rest, and backups follow policy.
- Separate migration accounts from runtime accounts.
- Disable SQL debug logging containing sensitive data in production.
- Database errors never expose schemas or credentials.

### 15.2. Object storage

- Buckets are private by default.
- Public ACLs/policies are disabled unless explicitly decided.
- Signed URLs are short-lived and scoped by object/method.
- Versioning, lifecycle, and retention match data purpose.
- Uploads/downloads enforce content, size, ownership, and authorization checks.
- Never rely on unguessable object keys as an access control mechanism.

### 15.3. Queues and event buses

- Producer/consumer identities are authenticated.
- Topic/queue permissions are scoped per workload.
- Messages include schema/version and tenant context from a trusted source.
- DLQ/retry retention is bounded.
- Replays never bypass authorization or privacy policies.
- Sensitive payloads are omitted from broker consoles/logs.
- Failing consumers never skip validation just to continue processing.

### 15.4. Backup and restore

- Backup encryption and access controls match the baseline.
- No public snapshots or exports.
- Periodic restore tests.
- Deletion/tombstone reconciliation so disposed data does not resurrect out of policy.
- Restore into an isolated environment before opening traffic where appropriate.
- Audit restore actions and operator permissions.

## 16. Testing Secure Defaults and Configuration Drift

A baseline requires **positive tests** to prove legitimate features work and **negative tests** to prove out-of-policy paths are blocked.

| Test ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| `TEST-SD-01` | New route without public rule | Requires authentication/authorization | Route inventory + integration test |
| `TEST-SD-02` | Principal missing role | DENY | Authorization test |
| `TEST-SD-03` | Tenant context undetermined | DENY or policy-defined review | Missing-tenant test |
| `TEST-SD-04` | Tenant A user requests tenant B resource | DENY, no side effects | Cross-tenant E2E test |
| `TEST-SD-05` | Authorization service timeout | Does not fail-open | Failure injection test |
| `TEST-SD-06` | Mandatory secret missing | Startup fails or sensitive feature locked | Startup/config validation test |
| `TEST-SD-07` | Debug flag enabled outside approved environment | CI/deployment policy blocks | IaC/config policy test |
| `TEST-SD-08` | CORS origin not in allowlist | Browser not permitted to read response | CORS integration test |
| `TEST-SD-09` | Cookie missing `Secure`/`HttpOnly` per policy | Build/release test flags | Header/cookie inspection |
| `TEST-SD-10` | Newly created storage bucket | Private per baseline | Cloud config scan |
| `TEST-SD-11` | Container running root/privileged | Admission/CI policy rejects per baseline | Runtime manifest test |
| `TEST-SD-12` | Service account not needing Kubernetes API token | Does not automount token | Manifest/runtime inspection |
| `TEST-SD-13` | Log receives password/token/raw sensitive payload | Redacted or omitted | Log inspection with synthetic secrets |
| `TEST-SD-14` | Default credentials still work after bootstrap | Authentication denied | Bootstrap regression test |
| `TEST-SD-15` | Config service fails or lacks security setting key | Verified last-known-good or fail-safe | Config failure test |
| `TEST-SD-16` | Remote config alters public route or role | Approval, audit, and alert exist | Change audit |
| `TEST-SD-17` | Security-bypass feature flag lacks owner/expiry | Disabled or alerted/blocked | Flag inventory and policy test |
| `TEST-SD-18` | Backup restore contains disposed data | Reconciled before serving | Restore test |
| `TEST-SD-19` | Health endpoint called anonymously | Returns only minimal approved data | Response schema test |
| `TEST-SD-20` | New baseline version changes security behavior | Impact review, test, and rollout approval | Version diff + release evidence |

### 16.1. Configuration drift

**Configuration drift** is when actual configuration diverges from the approved baseline due to manual edits, IaC changes, remote configs, hotfixes, cloud console tweaks, or deployment errors.

You need to:

1. Identify the **source of truth** and baseline version.
2. Collect effective configuration from running environments.
3. Normalize/strip secrets before comparing.
4. Detect differences and classify severity.
5. Attach owner, rationale, and exception approval.
6. Remediate or roll back.
7. Retest and store post-fix evidence.

A secure Terraform file does not prove current cloud resources remain compliant if someone changed settings manually outside IaC. Always check **runtime state**.

```mermaid
flowchart LR
    A[Approved baseline] --> B[Configuration as code]
    B --> C[CI policy checks]
    C --> D[Deployment]
    D --> E[Runtime configuration]
    E --> F[Drift detection]
    F --> G{Matches baseline?}
    G -- Yes --> H[Evidence and monitoring]
    G -- No --> I[Finding / exception review]
    I --> J[Remediation or rollback]
    J --> E
```

## 17. Exceptions: When May Defaults Change?

Business needs sometimes require a public endpoint, broader egress, temporary debugging, or a special privilege. Do not assume every exception is unauthorized, yet every exception must be governed.

### 17.1. Exception record

| Field | Contents |
|---|---|
| **Exception ID** | Unique identifier |
| **Baseline rule** | Default rule being altered |
| **Scope** | Service, environment, tenant, resource, and duration |
| **Business rationale** | Specific need |
| **Risk assessment** | Scenario, impact, likelihood, and residual risk |
| **Compensating controls** | Substitute measures, limits, and monitoring |
| **Approver** | Authorized person/risk owner |
| **Expiry** | Expiration date or termination condition |
| **Verification** | How the exception is confirmed bounded to scope |
| **Reassessment trigger** | Change/incident requiring re-review |

### 17.2. Never let exceptions become a second default

- Never issue open-ended exceptions.
- Never apply one exception across unrelated services.
- Never let the requester self-approve when policy requires independence.
- Alert before expiration dates.
- Automatically revert to baseline when feasible and safe.
- Track exceptions in an inventory and audit reports.
- Never use internal exceptions to override mandatory obligations.

Hundreds of long-lived exceptions signal an ill-fitting baseline or weak governance. Examine the **root cause and redesign the baseline** instead of endlessly renewing exceptions.

## 18. Secure Default and Backward Compatibility

Changing a default can break legacy clients—for example, enabling authentication on a previously public route or stripping superuser privileges from a database account. Manage this transition deliberately rather than keeping weak defaults indefinitely.

Change workflow:

1. **Inventory:** identify affected services, clients, integrations, and tenants.
2. **Impact analysis:** pinpoint dependencies relying on legacy behavior.
3. **Migration path:** provide a clean transition to the secure mechanism.
4. **Versioning:** distinguish old and new configs/schemas.
5. **Rollout:** canary or phased deployment where suitable.
6. **Telemetry:** monitor legacy clients and compatibility errors.
7. **Deadline:** set a sunset date for legacy mode.
8. **Removal:** delete fallbacks/flags and verify no bypass remains.

If compatibility must be kept temporarily, use a **time-bounded scoped exception** with compensating controls. Never leave `allowAnonymous=true` system-wide just because one old integration has not updated.

## 19. Threat Modeling Secure Defaults

| Threat scenario | Cause of weak default | Impact | Control/assessment |
|---|---|---|---|
| **Anonymous access** | New routes default to public if unconfigured | Data disclosure or unauthorized actions | Authenticated-by-default, route allowlist |
| **Privilege escalation** | New roles receive admin permissions by default | Administrative takeover | Default least privilege, approvals, role tests |
| **Cross-tenant disclosure** | Tenant read from request or filter omitted | Exposure of another tenant’s data | Trusted tenant context, row-level tests |
| **Credential compromise** | Default password/secret in image | Account/service takeover | Secure bootstrap, secret scanning, rotation |
| **Debug exposure** | Debug/admin endpoints enabled by default | Topology, secret, or data leakage | Production baseline, admission/config tests |
| **Network exposure** | Broadly open ports/security groups | Expanded attack surface | Deny-by-default networking, egress allowlists |
| **Policy outage bypass** | Authorization exception returns permit | Unauthorized access during dependency failure | Fail-safe, timeout/failure tests |
| **Supply-chain abuse** | Unpinned images/tags, privileged runtime | Malicious code gains broad rights | Image provenance, non-root, admission policies |
| **Sensitive logging** | Entire request bodies logged | Creates extra sensitive data copies | Log schema allowlists/redaction |
| **Stale exception** | Temporary override lacks expiry | Long-lived bypass | Exception inventory, expiry alerts and retests |

Secure defaults curb accidental misconfigurations, but do not replace threat modeling for deliberate abuse or business-logic flaws.

## 20. Mapping Risks to Controls and Assurance Evidence

| Risk ID | Security requirement | Control | Evidence/test |
|---|---|---|---|
| `RISK-SD-01`: unintended public route | `REQ-SD-01`: routes require auth except approved allowlist | `CTRL-SD-01`: authenticated-by-default | Route inventory, anonymous route tests |
| `RISK-SD-02`: over-broad grants | `REQ-SD-02`: no matching rule must deny | `CTRL-SD-02`: default-deny authorization | Policy config, missing-role tests |
| `RISK-SD-03`: cross-tenant access | `REQ-SD-03`: tenant context must come from trusted source | `CTRL-SD-03`: tenant-aware enforcement | Cross-tenant E2E tests, query review |
| `RISK-SD-04`: default credentials | `REQ-SD-04`: no shared default credentials | `CTRL-SD-04`: secure bootstrap | Bootstrap tests, secret scans |
| `RISK-SD-05`: missing config weakens security | `REQ-SD-05`: mandatory settings must validate | `CTRL-SD-05`: fail-safe config validation | Startup failure/config tests |
| `RISK-SD-06`: debug/network exposure | `REQ-SD-06`: expose only approved interfaces | `CTRL-SD-06`: secure deployment baseline | IaC scans, runtime config snapshots |
| `RISK-SD-07`: secrets/sensitive data in logs | `REQ-SD-07`: logs must minimize/redact | `CTRL-SD-07`: secure logging defaults | Synthetic secret tests, log inspection |
| `RISK-SD-08`: lingering exceptions | `REQ-SD-08`: overrides require owner and expiry | `CTRL-SD-08`: exception governance | Exception inventory, expiry and audit tests |

These IDs are examples for building control traceability. Organizations must map them to their official risk registers and control catalogs.

## 21. Claim – Argument – Evidence for Secure Default

An assurance claim should explicitly bound **product, version, environment, baseline, workloads, and period**.

| Element | Example |
|---|---|
| **Claim** | The production reporting service in the evaluated release boots under the secure default baseline; access requires an authorized principal and valid tenant; missing configuration or policy errors do not open unauthorized access |
| **Argument** | Baseline is versioned; routes/roles/configs are controlled; runtime configs are reconciled; negative tests prove denial; exceptions carry owners/expiry |
| **Evidence: design** | Architecture, threat model, baseline rationale, route/data inventory |
| **Evidence: implementation** | IaC, Spring/security config, container manifests, IAM and network policies |
| **Evidence: testing** | Missing config, wrong tenant, unknown route, policy outage, default credential tests |
| **Evidence: operations** | Runtime config snapshots, drift reports, access logs, exception reviews, alerts |
| **Assumptions** | Identity provider, platform enforcement, and source-of-truth config are protected by related controls |
| **Limitations** | One legacy worker has not migrated to the baseline; several cloud settings lack runtime evidence |
| **Conclusion** | PASS/FAIL/INCONCLUSIVE within scope; residual risks and items requiring remediation |

### 21.1. Three tiers of effectiveness

- **Design effectiveness:** does the baseline mitigate the right risk scenarios? Are default deny, least privilege, safe bootstrap, and fail-safe adequately designed?
- **Implementation effectiveness:** have configs/code/manifests/policies been deployed in the right environment at the right version?
- **Operating effectiveness:** is the baseline sustained over time, with drift detected, exceptions reviewed, and defects remediated?

A passing unit test does not prove the production cloud security group is right. A valid YAML file does not prove remote config is not overriding it. A signed policy document does not prove runtime is enforcing that policy.

## 22. Auditing Secure Default: From Population to Runtime

### 22.1. Defining the population

Auditors should reconcile:

- All services/routes and public interfaces.
- All environments and deployment profiles.
- Identity providers, roles, service accounts, and privileged paths.
- Cloud accounts, databases, buckets, security groups, and clusters.
- Feature flags, remote configs, and exceptions.
- Secret sources, debug endpoints, health/actuator endpoints.
- Active baseline and release versions.

Auditing a single sample service cannot support claims that all products are secure-by-default. Document the sampling method and limits on generalization.

### 22.2. Practical checks

1. Provision a clean environment following official deployment instructions.
2. Omit selected mandatory security settings; verify the system fails safely.
3. Attempt access to new/unknown routes, cross-tenant resources, and privileged actions.
4. Inspect effective configuration after merging files, environment variables, and remote configs.
5. Reconcile runtime against IaC/baselines.
6. Test dependency failures in authorized environments.
7. Inspect exceptions and expirations.
8. Verify logs/alerts for denied actions and configuration drift.
9. Record versions, timestamps, environments, principals, and results.
10. Verify findings post-remediation against actual releases/configs.

### 22.3. Sampling

Suppose a platform has 40 services in scope; an auditor inspects 10 services and finds 2 with anonymous routes omitted from the allowlist. You can conclude **2/10 sampled services exhibit deviations**. Do not assert 20% of all 40 services are flawed unless the sampling design supports extrapolation.

Even more critically, if the route/service inventory is incomplete, samples drawn from an incomplete list are not representative. **Population completeness is part of assurance.**

### 22.4. Sample finding: authorization fail-open on policy service timeout

| Field | Example |
|---|---|
| **Finding ID** | `FND-SD-005` |
| **Criteria** | `REQ-SD-02` and `REQ-SD-05`: when policy cannot be verified, sensitive operations must follow the approved fail-safe default |
| **Condition** | On policy service timeout, an exception branch returns `ALLOW` to avoid disrupting requests |
| **Evidence** | Code path, failure-injection test, request trace, and runtime configuration |
| **Risk** | Users or workloads can perform unauthorized actions during dependency outages |
| **Root cause to verify** | Availability objective prioritized without classifying actions or residual risk |
| **Owner** | Application owner and IAM/platform owner |
| **Remediation** | Deny sensitive operations when policy cannot be verified; define read-only/public actions safe to degrade; add alerts and bounded retries |
| **Verification** | Test timeout, partial outage, stale cache, and recovery; verify zero side effects before DENY; confirm deployed configuration |
| **Residual risk** | Availability impact during policy service outage; requires appropriate HA/DR and runbooks |

Never close this finding just because the `catch` block changed to `return false`. Inspect other call paths, cache policies, background jobs, and live releases to ensure no fail-open path remains.

## 23. Metrics and Baseline Governance

| Metric | Meaning | Limitation |
|---|---|---|
| **Baseline adoption** | In-scope workloads running an approved baseline version | Adoption does not prove runtime has not drifted |
| **Secure config validation pass rate** | Configs passing validation / configs needing validation | Must weigh severity and scope |
| **Unknown route count** | Routes lacking explicit classification/rules | Zero does not prove route inventory is complete |
| **Public exposure exceptions** | Number of exceptions exposing public interfaces | Must inspect risk and expiry |
| **Privileged default grant count** | Accounts/workloads granted special privileges by default | Must reconcile all grant sources |
| **Configuration drift age** | Duration configs remain drifted from baseline | Segment by impact |
| **Expired exceptions still active** | Overdue overrides remaining active | Should trigger escalation |
| **Fail-safe test coverage** | Security error paths covered by tests | Coverage does not prove tests are accurate/realistic |
| **Runtime evidence freshness** | Snapshots/tests valid for current version | Does not replace completeness checks |
| **Repeat configuration findings** | Default flaws recurring post-remediation | Use to find root causes in templates/processes |

Never report “100% secure” from a baseline adoption rate. Separate **design, config deployment, runtime drift, negative testing, and exception status**.

### 23.1. Baseline governance

A governance group should be accountable for:

- Defining baselines and threat assumptions.
- Approving changes to defaults.
- Reviewing compatibility and migrations.
- Maintaining test suites and policy-as-code.
- Tracking drift and exceptions.
- Recording versions, owners, and review dates.
- Updating baselines when frameworks, runtimes, cloud platforms, or the threat landscape evolve.

## 24. Scenario Exercise

A multi-tenant Java Spring Boot platform is preparing a new release. The deployment team notes:

- Endpoint `/api/admin/export` lacks an authorization annotation because developers assumed the gateway checked it.
- A config missing `AUTHZ_MODE` switches the application to `DISABLED`.
- Kubernetes pods run as root and automount service account tokens.
- CORS reflects any incoming `Origin` header.
- A new storage bucket was created with public read access for an easy demo.
- When the policy service times out, code returns `ALLOW`.
- Feature flag `skipTenantCheck` remains enabled for one tenant from migration.
- The assurance report attaches only the Helm values file, with no runtime snapshot.

**Tasks:**

1. Classify the issues across **default deny, least privilege, fail-safe, secure bootstrap, and configuration drift**.
2. Identify at least six risk scenarios and their impacts on confidentiality, integrity, or availability.
3. Draft the desired baseline for APIs, tenants, containers, CORS, storage, policy service, and feature flags.
4. Propose negative tests for unconfigured routes, missing tenants, policy timeouts, unknown CORS origins, and missing configs.
5. Identify runtime evidence sources needed to reconcile Helm/IaC with reality.
6. Design an exception record for `skipTenantCheck`, including owner, scope, expiry, approval, and retesting.
7. Write a bounded **Claim–Argument–Evidence**; do not conclude secure default solely from manifests.
8. Propose risk-prioritized remediation and post-deployment verification.

**Self-check guidance:** critical issues include the unguarded admin endpoint, policy timeout fail-open, public bucket, and CORS reflection. Lock down tenants backend-side, remove bypass flags or strictly time-bound them, fix container/network/storage baselines, validate config at startup, and inspect runtime. Without runtime evidence, the appropriate conclusion is **INCONCLUSIVE**.

## 25. Secure Default Evaluation Checklist

- [ ] Baseline has an ID, version, owner, scope, environment, and review date.
- [ ] APIs require authentication by default; public routes sit on an allowlist with rationale.
- [ ] Authorization uses default deny; unknown principals/resources/tenants are never permitted.
- [ ] Least privilege applies to users, service accounts, workloads, databases, and cloud roles.
- [ ] Secure bootstrap eliminates default/shared credentials; admin enrollment is protected.
- [ ] MFA and privileged access controls apply per risk policy.
- [ ] Sessions, cookies, token audience/expiry, and CSRF are properly configured.
- [ ] CORS permits only needed origins; never reflects arbitrary `Origin` headers.
- [ ] TLS/security headers have baselines and compatibility checks.
- [ ] Secrets carry no weak default values; missing mandatory secrets never fall back insecurely.
- [ ] Effective configuration is validated after merging all sources.
- [ ] Debug/admin endpoints are not public by default; errors do not leak stack traces or secrets.
- [ ] Logs minimize/redact sensitive data and enforce integrity/retention.
- [ ] Data collection/sharing/retention do not enable beyond default purpose.
- [ ] Databases/storage are private; permissions, tenants, and object scope are enforced server-side.
- [ ] Containers run non-root, non-privileged, with minimal capabilities per baseline.
- [ ] Kubernetes tokens/RBAC/service accounts are granted strictly by need.
- [ ] Network ingress/egress have explicit allow rules and verified enforcement.
- [ ] Security feature flags have owners, approvals, expiry, and audit; never permanent bypasses.
- [ ] Dependency outages have fail-safe behavior classified by impact and availability.
- [ ] CI/IaC/admission check baselines prior to deployment.
- [ ] Runtime drift is detected, classified, remediated, and retested.
- [ ] Exceptions carry rationale, scope, compensating controls, approver, expiry, and reassessment.
- [ ] Migrations/backward compatibility include plans to retire insecure legacy behavior.
- [ ] Evidence is tied to releases, environments, baseline versions, and runtime sources.
- [ ] Assurance conclusions distinguish design, implementation, operating effectiveness, and residual risk.

**Takeaway:** **Secure default** ensures a system’s starting state provides appropriate protection: **granting no access without basis, never opening sensitive features accidentally, avoiding weak default credentials, and never failing open when security checks fail**. In `SECURITY_SECURITY_ASSURANCE`, a credible conclusion links **baseline → effective configuration → positive/negative testing → runtime monitoring → exceptions/remediation → reassessment**. Only when default states are verified on the exact release and environment does an organization have a basis to claim its architecture operates under secure default.
