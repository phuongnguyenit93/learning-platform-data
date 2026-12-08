# Environment Parity and Configuration Validation

An API may behave safely in staging yet expose an administrative endpoint in production, accept an unexpected JWT issuer, or skip TLS verification when connecting to an internal service. Often the root cause lies not in business code, but in configuration, topology, or differences between deployment environments. If staging fails to replicate production's security boundaries accurately, staging test results cannot reliably predict real-world behavior.

**Environment parity** is the intentional equivalence across development, test, staging, and production environments for attributes that govern application behavior. For API Security, parity must span authentication, authorization, TLS, network exposure, secret handling, gateways, rate limits, logging, dependencies, and how configuration is loaded. Parity does not mean all environments share the same data, credentials, accounts, or resources.

**Configuration validation** is the process of verifying that configuration is complete, strongly typed, within permitted bounds, and appropriate for the target environment before serving requests. Missing issuers, production debug flags, wildcard CORS, or disabled certificate validation must fail deployment or be blocked by policy rather than silently falling back to dangerous defaults.

In API Security, code is only part of a security control. The exact same binary can behave very differently when profiles, environment variables, secrets, ingress, gateway policies, or service identities change. This lesson explains how to design parity, validate configuration, detect drift, and test runtime configurations so every environment maintains appropriate protections.

After this lesson, readers will be able to:

- Distinguish environment parity from blindly cloning production into staging.
- Identify security invariants that must hold across all environments.
- Manage intentional differences in data, credentials, endpoints, and access permissions.
- Design typed configuration schemas with bounds and fail-fast validation.
- Inspect Spring Boot configuration, Kubernetes manifests, ingress, and secret references.
- Detect hazardous configurations such as debug mode, wildcard origins, trust-all TLS, and unexpected anonymous endpoints.
- Detect configuration drift across declarations, deployments, and runtime.
- Integrate configuration validation into CI/CD and post-deploy testing.

## 1. What Is Environment Parity in API Security?

An application typically runs across several environments:

- Local development: developers running the application on personal machines.
- Development/shared dev: integration environment for in-progress code.
- Test/QA: automated testing and functional verification environment.
- Staging/pre-production: release rehearsal environment closely matching production topology.
- Production: environment serving real users and live data.

Each environment serves a different purpose and need not be identical in every detail. However, differences that affect security decisions must be identified, controlled, and tested.

For instance, production and staging can use separate databases, domains, keypairs, and datasets. Yet both must verify JWT signatures, issuers, and audiences; enforce object/tenant authorization; enforce TLS verification; bound request bodies; and protect management endpoints. If staging disables authorization for testing convenience, test results no longer reflect production policies.

### 1.1. Parity means equivalent security behavior

Define parity by category:

| Category | Must be equivalent | May differ by environment |
|---|---|---|
| Authentication | Same verification mechanism, issuer/audience policy, and expiry rules | Separate test issuers, test keys, tenants, and client registrations |
| Authorization | Same function/object/property/tenant policies | Different test users, fixtures, and datasets |
| TLS | Verification always enabled; protocol/cipher policies meet baseline | Certificates, hostnames, and CA bundles per domain |
| Network | Trust boundaries and least-privilege principles | CIDRs, subnets, and firewall rules per topology |
| API Gateway | Auth, rate limits, request sizes, and route policies | Hostnames, test quotas, and backend targets |
| CORS | Same allowlist principles and credential policy | Distinct origins for local, staging, and production |
| Secrets | Never hardcoded; least privilege; rotation | Distinct secret values and secret references |
| Logging | Same schema, redaction, and event semantics | Sinks, retention, and sampling per environment |
| Resource limits | Limits enforced with defined overflow behavior | Thresholds scaled to measured capacity |
| Dependencies | Same contracts and security requirements | Test services/sandboxes instead of production providers |

Parity should be expressed as testable invariants. For example: every endpoint holding private data must require authentication; every object access must check tenant scope; every outbound TLS connection must verify certificates; no environment may use a trust-all certificate manager.

### 1.2. Do not confuse parity with identical absolute configuration

Copying production config verbatim into staging introduces risks:

- Staging accidentally connects to the production database or sends real emails/SMS.
- Production credentials end up in CI logs or test runners.
- Staging gains unnecessary access to real customer data.
- Staging callbacks or webhooks emit events to production systems.
- Autoscaling, quotas, and resource allocations mismatch test loads.

The goal is preserving security invariants and behavioral fidelity while isolating secrets, data, identities, destinations, and access permissions. Any difference that could affect security must be documented as an exception with an owner, justification, and compensating tests.

## 2. Why Do Environment Differences Create Vulnerabilities?

Several defects only surface after deployment:

### 2.1. Divergent authentication policies

Staging might use a mock identity provider or accept overly broad test tokens. Production might use a dedicated issuer while leaving the audience field blank. A profile that accidentally disables JWT validation or permits anonymous access for UI testing can slip into a release.

### 2.2. Authorization enforced at only one layer

Staging traffic may flow solely through the API Gateway where policies sit, whereas the production service is directly reachable via a load balancer. If authorization resides only at the gateway, bypass paths circumvent enforcement. Conversely, differing gateway rules between staging and production can hide an exposed production endpoint during testing.

### 2.3. Relaxed TLS in test environments

Developers may add a trust-all certificate manager to call a service using a self-signed certificate. If that code reaches production, attackers can impersonate downstream services. Inspect both outbound HTTP clients and inbound TLS termination.

### 2.4. Divergent CORS and cookies

Staging may allow all origins or enable broad credentials for frontend testing convenience. If that configuration reaches production, untrusted origins may read browser responses under matching conditions. Cookie domains, `SameSite`, and `Secure` flags may also differ, skewing authentication behavior under test.

### 2.5. Shared secrets and service identities

Sharing API keys, database passwords, or signing keys between staging and production widens blast radius if one environment is compromised. A test runner or developer workstation could become an entry point into production.

### 2.6. Divergent gateway, network, and resource controls

Staging may omit WAF rules, request size limits, rate limits, or timeouts matching production. An upload or export endpoint might pass functional tests yet exhaust production resources. Internal APIs can be exposed due to incorrect ingress annotations or firewall rules.

### 2.7. Inconsistent logging and monitoring

Staging might log payloads for debugging while production uses different redaction; or production might omit security events because logging config failed to load. Security testing is only meaningful if event emission, alerting, and audit paths actually work.

## 3. Establishing Security Invariants Across All Environments

Rather than merely diffing config files, define security conditions every environment must satisfy.

Examples:

| Invariant | Verification condition |
|---|---|
| Token verification | Never accept tokens with missing/invalid signatures, wrong issuers, or wrong audiences |
| Account state | Disabled/locked users cannot authenticate |
| Object authorization | Cannot read/modify objects outside owner/tenant scope |
| Property filtering | Clients cannot write sensitive fields outside an allowlist |
| TLS | Certificate chains and hostnames are always verified |
| CORS | Only registered origins may read responses; credentials never pair with wildcards |
| Secrets | No plaintext secrets in source, images, or manifests |
| Admin exposure | Management endpoints reside only within permitted network/identity boundaries |
| Resource controls | Body size, pagination, timeouts, concurrency, and quotas are bounded |
| File handling | Unscanned files cannot be downloaded, previewed, or forwarded |
| Webhooks | Signatures, timestamps, and replay protection are always checked |
| Logging | Tokens/passwords/cookies never appear in logs or traces |

Every invariant needs:

- An accountable owner.
- The configuration source or enforcing code.
- Automated verification methods.
- Applicable environments.
- Violation severity.
- Time-bound exceptions if truly necessary.

### 3.1. Security baseline and environment overlays

Configuration can be split into two layers:

1. **Security baseline:** rules that cannot be relaxed per environment, such as JWT validation, TLS verification, authorization enforcement, and secret redaction.
2. **Environment overlay:** environment-specific values such as hostnames, test issuers, database URLs, storage buckets, quotas, and log sinks.

Overlays must never disable the baseline. If a difference is needed—such as a test endpoint not requiring login—confine it to an isolated test fixture/profile, never inside production artifacts or profiles.

## 4. Managing Configuration with Typed Schemas

Configuration validation begins by defining which settings are required, their data types, valid ranges, and cross-field dependencies.

A schema should specify:

- Required/optional status.
- Data type and format.
- Allowed values/ranges.
- Whether defaults are safe.
- Environment scope.
- Secret vs. non-secret classification.
- Inter-field dependencies.
- Validation rules.
- Owner and version.

Example partial API security configuration:

~~~yaml
security:
  jwt:
    enabled: true
    issuer: https://identity.example.test
    audience: order-api
    jwksUri: https://identity.example.test/.well-known/jwks.json
    clockSkew: 30s
  cors:
    allowedOrigins:
      - https://app.example.test
    allowCredentials: true
  tls:
    verifyCertificates: true
  request:
    maxBodyBytes: 1048576
    timeout: 5s
~~~

This is a structural example, not universal values for every application. Hostnames, audiences, body limits, and timeouts must follow the service contract. Never put secrets directly in YAML committed to a repository.

### 4.1. Avoid dangerous defaults

Defaults like the following frequently cause fail-open behavior:

- If `issuer` is missing, skip issuer validation.
- If `allowedOrigins` is omitted, allow all origins.
- If TLS settings are absent, trust all certificates.
- If no rate limit is set, allow unlimited traffic.
- If authentication config is missing, allow anonymous access.
- If a secret is missing, fall back to a default string.

For security-critical configuration, missing values must fail startup/deployment. Defaults should only be used when they are safe, explicit, and valid across every relevant environment.

### 4.2. Distinguish unset, empty, and disabled

Do not treat these three states identically:

- **Unset:** configuration was not provided.
- **Empty:** configuration is present with an empty value.
- **Disabled:** feature is intentionally turned off.

For example, an empty `allowedOrigins` should mean cross-origin access is disallowed, not that every origin is allowed. `jwt.enabled=false` must be an explicit state, valid only within an isolated test profile. The schema must define the semantics of each state.

## 5. Fail-Fast and Fail-Closed Validation

There are two validation stages:

- **Startup/deployment validation:** checks configuration before serving traffic.
- **Runtime validation:** checks dynamic inputs and state per request or during configuration reloads.

Misconfigured security settings must be caught early. Examples:

- Production missing issuer/audience: refuse to start or fail deployment gates.
- CORS enabling credentials alongside wildcard origins: invalid configuration.
- TLS verification disabled in production: deployment blocked.
- Management endpoints publicly exposed outside policy: manifest validation fails.
- Missing secret reference or unreadable by workload: readiness fails.

Fail-fast surfaces configuration errors at deploy time instead of during live user transactions. Fail-closed means that when credentials, policies, or security dependencies cannot be verified, the system never grants access automatically.

Do not turn every dependency outage into a startup failure if the service can operate safely in a degraded mode. Classify dependencies: if JWT verification keys are unavailable, protected requests cannot be served; if a telemetry sink is temporarily down, requests might continue per policy with buffering/alerting as long as mandatory audits are not lost. Degraded behavior must be predefined.

### 5.1. Cross-field validation

Individual fields may look valid while their combination is hazardous:

- `allowCredentials=true` paired with wildcard CORS origin.
- `jwt.enabled=true` with empty issuer or audience.
- `tls.verifyCertificates=false` in production.
- `management.endpoints.web.exposure.include=*` on a public interface.
- `debug=true` in production.
- `cookie.secure=false` when session cookies run over production HTTPS.
- `rateLimit.enabled=false` on export or login endpoints.

Schemas must support cross-field relational validation, not just primitive type checks.

## 6. Spring Boot: Binding and Validating Configuration

Spring Boot supports binding configuration into typed objects and validating them with Jakarta Bean Validation. This avoids scattering arbitrary string lookups throughout code.

Example:

~~~java
@Validated
@ConfigurationProperties(prefix = "security.jwt")
public record JwtSecurityProperties(
        @NotBlank String issuer,
        @NotBlank String audience,
        @NotNull URI jwksUri,
        @NotNull Duration clockSkew
) {
    @AssertTrue(message = "clockSkew must be between 0 and 2 minutes")
    public boolean isClockSkewAllowed() {
        return clockSkew != null
                && !clockSkew.isNegative()
                && clockSkew.compareTo(Duration.ofMinutes(2)) <= 0;
    }
}
~~~

Registering properties:

~~~java
@Configuration
@EnableConfigurationProperties(JwtSecurityProperties.class)
class SecurityConfiguration {
}
~~~

The application raises binding/validation errors when configuration is missing or invalid rather than running with undefined values. Ensure the validation starter and configuration properties processing are properly enabled in the project.

### 6.1. Validating URLs and environment constraints

`@NotNull URI` only guarantees a parseable URI; it does not ensure the URL is safe. Verify:

- Scheme is HTTPS in production.
- Host belongs to an approved list of identity providers.
- No unnecessary userinfo or fragments.
- Does not point to localhost, link-local, or metadata endpoints outside policy.
- DNS/egress policies restrict runtime connections to permitted destinations.

Do not check hostnames only at startup if DNS can change; network egress and outbound clients require additional protection. For client-supplied URLs, apply dedicated SSRF defenses rather than reusing simple checks meant for trusted config.

### 6.2. Environment-conditional validation

Some settings are mandatory only in production. Use custom validators or validation groups to express rules clearly:

- Production requires an approved real issuer, TLS verification, and secure cookies.
- Local may use a test issuer and HTTP loopback, restricted strictly to the local profile.
- CI tests may use a mock JWKS server and test keys.
- Staging uses dedicated domains and secrets while preserving the same validation chain.

Avoid scattering profile conditionals throughout services. Centralize environment policies and inspect both bound configuration and effective configuration.

### 6.3. Never log secrets when validation fails

Configuration binding errors can print property values. For secrets or URIs containing credentials, never include values in exceptions or logs. Log the property name, configuration source, and reason code while masking values. Never put tokens, passwords, or private keys in property names or command-line arguments.

## 7. Managing Profiles and Configuration Precedence

Spring Boot loads configuration from multiple sources: default files, profile-specific files, environment variables, system properties, command-line arguments, config trees, or external config providers. Final values depend on precedence rules.

Risks arise when:

- An environment variable overrides a secure setting with a weak value.
- Both production and staging profiles are activated unintentionally.
- Stale config files remain inside the image and load ahead of or after other sources.
- A config server serves inconsistent versions across instances.
- A property is declared in multiple places and nobody knows the effective value.

### 7.1. Profiles are not security boundaries

Profiles select configurations, but they do not guarantee an environment is secure by themselves. Never treat `prod` being the profile name as proof that all production settings took effect. Verify:

- Actual active profiles.
- Property sources and precedence.
- Effective values of security-critical fields.
- No test/debug profiles co-active in production.
- No endpoints or beans disabled only by a config condition that could be overridden.

### 7.2. Never store secrets in profile files

Config files may reference a secret store or config tree, but should never commit real secrets. Example:

~~~yaml
spring:
  config:
    import: optional:configtree:/run/secrets/
~~~

Names and mount mechanics depend on deployment. For secrets mandatory to authentication or webhook signing, never mark them `optional` if a missing secret prevents the service from operating safely. Check filesystem permissions and secret volumes; never mount them into containers that do not need access.

## 8. Secrets, Keys, and Identities Must Be Environment-Isolated

Every environment needs dedicated credentials for:

- JWT signing/verification keys when the service issues tokens itself.
- API keys and client secrets.
- Database usernames/passwords.
- Webhook signing secrets.
- mTLS private keys/certificates.
- Cloud workload identities and storage credentials.
- Encryption keys and key-encryption keys.

Never share production secrets with staging, local, or CI. If staging is compromised, an attacker must not be able to use staging secrets to authenticate to production or decrypt production data.

### 8.1. Separating signing keys from verification keys

Resource servers usually need only the public key to verify asymmetric JWTs; they do not need the identity provider's private signing key. Avoid storing private keys on services not responsible for signing. With HMAC, shared secrets must be scoped strictly to the specific provider/service with a rotation plan.

### 8.2. Secret references and rotation

Configuration should reference a secret manager or mounted secret rather than embedding secret values in manifests. Every secret needs:

- An owner and purpose.
- Environment/scope.
- Least-privilege read access for workloads.
- Rotation/revocation processes.
- Expiration and pre-expiry alerts where applicable.
- Access and change auditing.

During rotation, define valid overlap windows, refresh verifier/key caches, and revoke old keys. Rehearse rotation in staging with separate keypairs before applying to production.

### 8.3. Keep secrets out of build artifacts

Never pass production secrets via Docker build `ARG`s, image layers, source maps, test reports, or CI artifacts. Build artifacts should be immutable and environment-agnostic regarding credentials; inject secrets at runtime from protected management systems.

## 9. Network, Ingress, and TLS Parity

API security depends on how traffic enters and exits the service. Inspect:

- Public/private ingress and host routing.
- Gateway authentication, rate limits, body limits, and timeouts.
- Network policies, security groups, and firewalls.
- Service mesh/mTLS identities.
- Outbound egress and DNS.
- TLS termination and forwarded header trust.
- Whether direct service exposure bypasses the gateway.

### 9.1. Inbound TLS

Production and staging need equivalent TLS baselines: HTTPS, valid certificate chains, hostname verification, and protocol/cipher policies matching organizational standards. Certificates may differ by hostname/environment; verification behavior must not differ.

If TLS terminates at a load balancer, inspect the leg from load balancer to service. Internal networks are not automatically trustworthy. Use mTLS or equivalent protections when required by the threat model.

### 9.2. Outbound TLS

Never let a trust-all `TrustManager`, always-true hostname verifier, or disabled certificate validation from a test profile slip into production. Test clients should use valid test CAs/certificates. If trusting a private CA is required, install that specific CA rather than trusting all certificates.

### 9.3. Forwarded headers

Only trust `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` from authenticated proxies. Proxies must strip client-sent values and rewrite them. Proxy configuration differences between staging and production can alter scheme/host interpretation, affecting redirects, secure cookies, origin checks, and canonical signature verification.

## 10. CORS, Cookies, and Browser Security Across Environments

Frontend origins typically vary by environment:

| Environment | Sample frontend origin | Sample API host |
|---|---|---|
| Local | http://localhost:3000 | http://localhost:8080 |
| Development | https://dev-app.example.test | https://dev-api.example.test |
| Staging | https://staging-app.example.test | https://staging-api.example.test |
| Production | https://app.example.com | https://api.example.com |

These values are illustrative only. Every origin must be explicitly allowlisted. Never use wildcards in production just to avoid updating origin lists during deployments.

Verify:

- Production rejects development/staging origins unless explicitly required.
- `allowCredentials=true` is never paired with wildcard origins.
- Session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` attributes.
- Cookie domains are no broader than necessary.
- CSRF policies align with the authentication model.
- CORS preflights are not blocked by misordered authentication filters.
- Error responses and caches include `Vary: Origin` when needed.

Do not test CORS using `curl` alone; use browser automation or a real browser because CORS is browser-enforced. Nevertheless, the server must still authenticate and authorize actual requests.

## 11. Kubernetes and Container Configuration

Kubernetes manifests can alter security posture even when application code stays unchanged. Validate:

- Namespace/environment mapping.
- Service types, Ingress, and Gateway routes.
- `NetworkPolicy` and egress controls.
- `ServiceAccount` and RBAC.
- Pod security context, non-root, and read-only root filesystem where applicable.
- Secret/ConfigMap references.
- Resource requests/limits.
- Liveness/readiness/startup probes.
- Container image digests and provenance.
- Management ports and actuator exposure.

### 11.1. Safer Deployment example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/order-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: production
          envFrom:
            - secretRef:
                name: order-api-runtime
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

This is an illustrative example; image digests, secrets, ports, and resource values must come from the real release. If the application needs to write temporary files, mount a dedicated writable volume instead of opening the entire root filesystem. `automountServiceAccountToken=false` fits workloads not calling the Kubernetes API; if needed, grant minimal RBAC and test it.

### 11.2. ConfigMaps and Secrets

ConfigMaps are for non-secret config; Secrets are for sensitive data, though Kubernetes Secrets by themselves do not guarantee encryption in all cluster setups. Configure encryption at rest, RBAC, auditing, secret management, and mount restrictions. Never commit real secrets in YAML even if base64-encoded.

Do not mount all namespace secrets into every pod. Provide only the exact needed keys. Avoid injecting secrets as environment variables if process dumps/debugging could expose them; select injection mechanisms matching the threat model and platform.

### 11.3. NetworkPolicy and ingress parity

Confirm staging enforces the same deny-by-default principles and opens only necessary flows. A policy matching the wrong pod label may fail to apply altogether. Check both ingress and egress; APIs with SSRF exposure need egress restrictions blocking metadata services, loopback, private ranges, and disallowed architectural destinations.

## 12. Checking Gateway and API Management Configurations

Gateways often enforce centralized controls, yet should not be the sole defense for object-level authorization.

Inspect:

- Routes and methods match expected scopes.
- Authentication policies are never disabled in production.
- Token issuers/audiences are validated or tokens are forwarded under a defined trust contract.
- Rate limits/quotas apply to login, search, export, upload, and resource-intensive endpoints.
- Body size, header size, timeouts, and connection limits.
- CORS allowlists and credential policies.
- WAF policies and time-bound exceptions.
- Request/response logging includes redaction.
- No direct backend routes bypass the gateway unexpectedly.

If both gateway and service authenticate requests, define the trust model: does the service verify the token itself or trust identity headers from the gateway? Identity headers must be stripped/overwritten by the gateway and downstream connections authenticated; never accept similar headers directly from clients.

## 13. Configuration Drift: Declared vs. Runtime

Configuration drift occurs when desired configuration diverges from actual state. Drift can arise from:

- Manual hotfixes on the cluster.
- Environment variables differing from deployment manifests.
- Config servers updating some instances but not all.
- Out-of-sync secret rotations.
- Broken Helm/Kustomize overlays or template rendering.
- Manual ingress/firewall edits.
- An instance still running an older image/config version after a rollout.
- Framework defaults overriding properties via binding or precedence.

### 13.1. Three layers to reconcile

| Layer | Example | Question |
|---|---|---|
| Desired state | Git manifests, Helm values, policy-as-code | What configuration does the organization intend? |
| Deployed state | Live Kubernetes objects, gateway config, secret references | What was deployed to the system? |
| Effective runtime state | Active profiles, bound properties, actual TLS/CORS/auth behavior | What is the application actually doing? |

All three layers must be reconciled. A correct manifest does not prove pods run the right version; pods running the right image do not prove effective environment variables are right; valid properties do not prove gateway routes cannot bypass the service.

### 13.2. Do not dump the entire effective configuration

When investigating drift, never export the whole environment or actuator config into logs/tickets if secrets are present. Use non-sensitive field allowlists, config fingerprints, or validation reports containing only property names, expected/observed categories, and sources. Verify secrets via metadata/version/reference without printing values.

### 13.3. Continuous drift detection

Use:

- GitOps reconciliation and policy-as-code.
- Kubernetes admission policies.
- Cloud configuration/compliance scanners.
- Config fingerprints/versions published alongside artifacts.
- Runtime health checks for security invariants.
- Alerts when profiles, issuers, audiences, CORS origins, or TLS modes change unexpectedly.
- Scheduled comparisons across desired/deployed/runtime states.

Do not check for drift only at release time. Manual post-deploy edits can introduce vulnerabilities even after the initial pipeline passed.

## 14. Configuration Validation in CI/CD

Validation should run before artifacts deploy and again once runtime is ready.

Reference pipeline:

~~~mermaid
flowchart TD
    A[Commit code and config] --> B[Schema and syntax validation]
    B --> C[Secret scanning and policy checks]
    C --> D[Render environment overlay]
    D --> E[Validate cross-field security invariants]
    E --> F[Build immutable artifact]
    F --> G[Deploy staging]
    G --> H[Runtime smoke/security tests]
    H --> I[Compare desired/deployed/effective config]
    I --> J{All gates pass?}
    J -->|No| K[Block release and create finding]
    J -->|Yes| L[Approval and progressive production rollout]
    L --> M[Post-deploy verification and drift monitoring]
~~~

### 14.1. Static checks

Before deploy:

- Valid YAML/JSON syntax and schema.
- Required properties present.
- URLs/schemes/hosts within allowlists.
- No invalid wildcard CORS.
- TLS verification not disabled.
- No debug/actuator exposure outside policy.
- No plaintext secrets or private keys in repositories/images.
- Kubernetes workloads meet baseline security contexts and resource limits.
- Ingress, services, and network policies expose no out-of-scope ports/routes.

### 14.2. Post-deploy checks

Once the application is running:

- Readiness succeeds only after security-critical configuration loads.
- Send unauthenticated requests to protected endpoints and verify rejection.
- Send test tokens with wrong issuer/audience/signature and verify rejection.
- Verify cross-tenant object access is blocked using safe fixtures.
- Test TLS handshakes and hostname verification against test dependencies.
- Test CORS using browser automation.
- Verify management endpoints are not public.
- Verify request size/rate limits and security event logging.
- Verify no pod/instance runs a stale config version.

Never simply curl a health endpoint returning `200` and conclude security configuration is valid. Separate liveness and readiness; readiness must reflect prerequisites for serving requests securely.

## 15. Testing Parity Across Environments

Maintain an environment invariant matrix:

| Security control | Local/dev | Test/QA | Staging | Production |
|---|---|---|---|---|
| JWT signature verification | Enabled with test key | Enabled with test key | Enabled with staging issuer/key | Enabled with production issuer/key |
| Issuer/audience validation | Fixed test values | Fixed test values | Staging values | Production values |
| Object/tenant authorization | Enabled, fixtures | Enabled, fixtures | Enabled, test tenants | Enabled, live tenants |
| TLS verification | Enabled; local CA trusted explicitly | Enabled | Enabled | Enabled |
| CORS | Specific local origin | QA origin | Staging origin | Production origin |
| Secrets | Separate local dev secret | CI/test secret | Separate staging secret | Separate production secret |
| Debug/management exposure | Local only under control | Private test network | Restricted | Restricted, non-public by default |
| Rate/resource limits | Dev limits set | Test limits set | Near-production | Sized to production capacity |
| Logging redaction | Enabled | Enabled | Enabled | Enabled |

Values do not need to be identical; invariants and enforcement behavior must be equivalent.

### 15.1. Testing intentional differences

Document every intentional difference:

- Property/control name.
- Applicable environment.
- Differing value or policy in non-secret form.
- Business/technical rationale.
- Resulting risk.
- Compensating controls.
- Owner and review expiration date.
- Test proving the difference does not weaken security invariants.

For example, staging uses a dedicated test issuer. This is valid provided the decoder still validates signatures, issuers, audiences, expirations, and key rotation identically to production, and test keys are never accepted in production.

### 15.2. Dependency parity

Staging may use a sandbox payment provider instead of the production provider. Still verify:

- TLS and certificate validation match.
- Authentication methods and credential scopes are equivalent.
- Error, retry, timeout, and webhook signature behaviors are simulated.
- The sandbox never triggers production callbacks or uses production secrets.
- Provider contracts/versions are compatible with production.

Overly simplistic mocks can hide timeout, token audience, certificate chain, or retry bugs. Use contract tests and realistic sandboxes; mock only parts not requiring integration verification.

## 16. Runtime Security Validation and Readiness

Runtime validation confirms the running application uses the expected security configuration. Maintain two probe types:

- **Liveness:** the process is alive and able to continue running.
- **Readiness:** the instance has loaded required config, reached essential dependencies, and is ready to serve traffic.

Never let readiness expose secrets, internal issuers, or detailed configuration. Responses should report only high-level status and correlation IDs; details belong in access-controlled logs.

### 16.1. Validating dynamic configuration

If the application supports hot config reloading without restarting, test:

- Validation runs before new config takes effect.
- Invalid config is rejected while retaining the safe previous config or pulling the instance from traffic per policy.
- No half-old/half-new state across beans.
- Key rotation maintains clear overlap and revocation.
- JWKS/authorization policy caches refresh on schedule.
- Audits record who/what source modified configuration.

Never apply partial configuration updates if doing so could temporarily disable authentication or open CORS. Prefer atomic config updates or rolling out new instances.

### 16.2. Runtime fingerprints

Publish a non-secret configuration version/fingerprint to compare instances:

~~~json
{
  "configVersion": "2026.11.18.4",
  "imageDigest": "sha256:...",
  "activeProfiles": ["production"],
  "securityPolicyVersion": "api-baseline-7",
  "issuerId": "production-identity",
  "corsPolicyId": "prod-web-origins-v3",
  "tlsVerification": true
}
~~~

Do not expose this fingerprint on public endpoints if it reveals internal information. Use internal telemetry/attestation or a deployment controller to compare instances. Never include secret values in fingerprints; to confirm secret rotation, use secret version IDs from the secret manager.

## 17. Hazardous Configurations to Detect

| Configuration | Risk | Check |
|---|---|---|
| Debug/verbose errors enabled in production | Leaks stack traces, paths, configs | Validate profiles and error responses |
| JWT issuer/audience optional | Accepts tokens from wrong trust domains | Startup validation and negative token tests |
| TLS trust-all | MITM against downstreams | Static scans and TLS integration tests |
| CORS wildcard + credentials | Broken browser trust boundary | Cross-field validation and browser tests |
| Overly broad anonymous matchers | Private endpoints exposed publicly | Endpoint inventory + unauthenticated smoke tests |
| Public actuator/management endpoints | Exposes metrics/config or admin actions | Ingress/network policies and route tests |
| Default or hardcoded secrets | Predictable credentials | Secret scans, config validation |
| Secrets shared across environments | Lateral movement between environments | Secret inventories and identity tests |
| Broad network egress | SSRF or data exfiltration | Network policies and egress tests |
| Rate limits disabled | Brute force/resource exhaustion | Gateway config and load-safe tests |
| Unlimited request size | Memory/disk exhaustion | Static policies and boundary tests |
| Logging payloads/tokens | Credential and PII leaks | Log capture tests |
| Unvalidated config reloads | Runtime policies weakened | Negative reload tests |

## 18. Testing Failure Modes and Rollouts

Configuration validation must be tested under invalid configs or unavailable dependencies:

- Missing JWT issuer or audience.
- Unreachable JWKS endpoint.
- Expired certificate or mismatched hostname.
- Missing secret reference or workload lacks read permission.
- Out-of-sync ConfigMap/Secret versions.
- Malformed CORS origin or wildcard/credential conflict.
- Non-compliant management endpoint exposure.
- `NetworkPolicy` blocking an essential dependency.
- Runtime config reload containing invalid values.
- One instance still running an older image/config version.

Expected outcomes must be predefined: deployment blocked, pod not ready, protected requests rejected, or instance removed from the load balancer. Never silently degrade to anonymous access, trust-all, or unlimited behavior.

### 18.1. Progressive rollout and rollback

When changing security configuration:

1. Validate schemas and policies before deployment.
2. Deploy to a canary or small group of instances.
3. Run smoke tests for authentication, authorization, TLS, and endpoint exposure.
4. Compare effective configs/versions across instances.
5. Monitor `401`/`403`s, TLS errors, gateway rejections, readiness, and security events.
6. Expand rollout once invariants hold.
7. If incorrect, roll back to a known-safe configuration; never roll back to a version with a known vulnerability.

Secret/key rollbacks require special care: old keys may have been revoked or compromised. Never restore a revoked credential just to get a service working again.

## 19. Example CI Policy Checks

A policy gate can check rendered configuration before deployment. Illustrative logic:

~~~python
def validate_security_config(config, environment):
    errors = []

    jwt = config["security"]["jwt"]
    cors = config["security"]["cors"]
    tls = config["security"]["tls"]

    if not jwt.get("issuer") or not jwt.get("audience"):
        errors.append("JWT issuer and audience are required")

    if environment == "production":
        if tls.get("verifyCertificates") is not True:
            errors.append("TLS certificate verification must be enabled")

        if config.get("debug") is True:
            errors.append("Debug mode is forbidden in production")

        if cors.get("allowCredentials") is True:
            if "*" in cors.get("allowedOrigins", []):
                errors.append("Credentialed CORS cannot use wildcard origin")

    return errors
~~~

This is pseudocode illustrating policy checks. Real pipelines need schema validation, safe handling of missing fields or wrong types, checks across all origin patterns, endpoint exposure checks, and zero secret printing. Do not treat this snippet as a complete production validator; policies themselves should be tested and versioned.

### 19.1. Policy test cases

| Input config | Expected outcome |
|---|---|
| Production missing issuer | Fail |
| Production missing audience | Fail |
| Production TLS verification false | Fail |
| Production debug true | Fail |
| Credentialed CORS with wildcard | Fail |
| Staging using allowlisted test issuer | Pass |
| Staging referencing production secret | Fail per separation policy |
| Missing secret reference | Fail readiness/deploy |
| Public management route out of scope | Fail |
| Missing rate limit for login/export | Fail or require approved exception |

## 20. Pre-Release Checklist

- [ ] Security invariants across dev/test/staging/production are defined.
- [ ] Environment differences have owners, justifications, risks, and review dates.
- [ ] Staging preserves the same authentication, authorization, TLS, and logging logic as production.
- [ ] Data, accounts, credentials, keys, and destinations are isolated per environment.
- [ ] Security-critical configuration has schema, type, and required validation.
- [ ] Missing issuer/audience/keys or mandatory policies fail deployment/readiness.
- [ ] No fail-open defaults such as anonymous, trust-all, wildcard, or unlimited.
- [ ] Cross-field validation checks CORS credentials, TLS, debug, and management exposure.
- [ ] Active profiles and effective property sources are verified.
- [ ] Secrets are absent from source, images, manifests, command lines, and CI artifacts.
- [ ] Workloads read only needed secrets; rotation and revocation are rehearsed.
- [ ] Ingress, gateway, network policies, and outbound egress are verified.
- [ ] Forwarded headers are trusted only from authenticated proxies.
- [ ] Kubernetes RBAC, `ServiceAccount`, security contexts, and resource limits meet baseline.
- [ ] Desired, deployed, and effective runtime configurations are reconciled.
- [ ] CI enforces static config/policy gates and post-deploy security smoke tests.
- [ ] Readiness fails when security-critical config is invalid.
- [ ] Drift monitoring and alerts detect unplanned changes.
- [ ] Progressive rollouts/rollbacks never restore compromised or revoked secrets/keys.
- [ ] Logs, health endpoints, and fingerprints reveal no secrets or sensitive config.

## Conclusion

Environment parity in API Security means maintaining equivalent security invariants across environments while keeping data, credentials, identities, and destinations isolated. Configuration validation must check schemas, values, cross-field relationships, and effective runtime state; missing or dangerous configs must be blocked before serving traffic. Combine CI/CD validation, post-deploy checks, reconciliation across desired/deployed/runtime states, and continuous drift monitoring. When staging faithfully models production security behavior and configuration is verified automatically, test results become a reliable predictor for live deployments.
