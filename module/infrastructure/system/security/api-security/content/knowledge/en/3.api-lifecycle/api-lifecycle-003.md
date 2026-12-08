# Build, Testing, and Dependency Checking

In the API development lifecycle, build, testing, and dependency checking are three interconnected activities that determine whether a version is secure enough to release. Building produces artifacts from source code and defined inputs. Testing verifies API behavior in normal and abnormal situations. Dependency checking evaluates the libraries an application includes, including those pulled in transitively.

For API security, these three activities must verify the security boundaries of every endpoint, data object, and business flow. An application that compiles cleanly or returns HTTP 200 on the happy path can still have object-level authorization flaws, permit unauthorized function calls, accept dangerous input data, be exploited to access internal networks, or consume excessive resources. Therefore, the pipeline needs to verify both technical quality and security conditions prior to release.

## 1. Goals of Each Activity

| Activity | Question to answer | Expected outcome |
|---|---|---|
| Build | Do source code and declared inputs produce a valid, traceable artifact? | Artifact is created from a specific source version; build configuration and tool versions are reproducible. |
| Test | Does the API execute business logic properly and maintain security boundaries in both valid and invalid cases? | Automated test suites cover critical flows, including rejected scenarios. |
| Dependency checking | Do direct and transitive libraries have vulnerabilities, suspicious origins, or maintenance risks? | Dependency inventory is reviewed; vulnerabilities are remediated or have time-bound approved exceptions. |

No single activity can replace the other two. A successful build does not prove the API is secure; tests cannot cover every vulnerability in third-party libraries; and dependency scanning does not detect authorization flaws written in the application itself.

## 2. Reproducible and Controlled Builds

Building is the process of turning source code into a runnable or deployable artifact, such as a JAR, WAR, or container image. A secure build must control its inputs and avoid accidentally embedding secrets or environment configuration into the artifact.

### 2.1. Pinning Build Inputs

Typical inputs include:

- Source version or commit being built.
- JDK and build tool versions.
- Build plugin and dependency versions.
- Build parameters, profiles, and packaging configurations.
- Dependency download sources, such as controlled internal repositories.

Use the Maven Wrapper or Gradle Wrapper stored alongside the repository so team members and CI use the exact same toolchain. JDK, plugin, and library versions must be explicitly declared. With Gradle, you can enable dependency locking and dependency verification to control resolved versions and artifact integrity. With Maven, declare versions explicitly or via `dependencyManagement`, and use appropriate version-checking rules; do not assume Maven has a standard lockfile mechanism identical to Gradle.

Examples of common build commands in Java projects:

~~~bash
# Maven: clean, compile, run checks bound to the verify lifecycle
./mvnw --batch-mode clean verify

# Gradle: clean, run check and build tasks
./gradlew --no-daemon clean check build
~~~

These are tool-specific examples. Projects should select commands suited to their actual plugins, tasks, and profiles. CI should use the repository's wrapper rather than relying on pre-installed Maven or Gradle versions on runner machines.

### 2.2. Separating Source Code from Configuration and Secrets

Do not place tokens, passwords, private keys, connection strings, or authentication credentials into:

- Source code, committed configuration files, or hardcoded default parameters.
- Build logs, test logs, and error messages.
- JAR/WAR files, container images, or release artifacts.

Environment details should be supplied through a secret store or the deployment platform's configuration management mechanism. Build outputs should not contain pre-baked credentials for development, staging, or production environments. If a committed secret is discovered, revoke or rotate that secret; merely deleting the string from the latest commit does not invalidate the old secret.

### 2.3. Producing Traceable Artifacts

An artifact must be traceable to the commit, pipeline run, tool versions, and dependency set used to create it. After building and testing in CI, store the artifact along with its corresponding metadata or provenance. When deploying through staging to production, promote the exact same tested artifact rather than rebuilding from source in each environment. This practice reduces the risk of two environments running different artifacts despite carrying the same version label.

If the application is packaged as a container image, inspect both the base image and operating system packages inside the image. Scanning Java libraries does not replace scanning image components.

## 3. Testing APIs by Layer and Security Boundary

A useful test suite must check both what the API is allowed to do and what the API must reject. Tests should be designed around endpoints, caller roles, tenants, data objects, and business states.

### 3.1. Testing Layers

| Testing layer | Scope | Examples to test |
|---|---|---|
| Unit test | Individual functions, services, policies, or validators | Calculation rules, ownership checks, input limits. |
| Component/integration test | Multiple components working together, potentially with databases or mocked services | Authentication filters, transactions, tenant-scoped data queries, error mapping. |
| API/contract test | Requests and responses at the HTTP boundary | Schemas, data types, status codes, headers, required fields, and forbidden response fields. |
| End-to-end test | Business flows across multiple endpoints or services | Creating a resource, updating, reading back, and checking permissions at each step. |
| Security test | Attack or unauthorized access scenarios | BOLA/IDOR, BFLA, injection, SSRF, mass assignment, resource abuse. |
| Performance/resilience test | Behavior under high load, timeouts, or dependency failures | Rate limits, concurrency limits, timeouts, retries, and recovery capability. |

Not every test has to run on every single commit. Unit tests and fast checks should run frequently; integration, security, and performance tests can be scheduled by execution time or risk level. However, critical security flows must have verification gates prior to release.

### 3.2. Authentication and Authorization

Authentication answers who the caller is. Authorization answers which actions that caller is permitted to perform on which objects. Testing only that a valid token succeeds is insufficient.

For each endpoint, verify at least:

- Are missing tokens, invalid signatures, expired tokens, or wrong-audience tokens rejected?
- Are authenticated users lacking functional permissions rejected?
- Are users who have functional permissions but do not own the requested object rejected?
- Can a user in Tenant A read or modify Tenant B's data?
- Are administrative roles verified at the right endpoints and sensitive operations?

For example, with `GET /accounts/{accountId}`, tests must create two accounts belonging to two different owners. User A reading User A's account must succeed; User A reading User B's account must be rejected per system policy. Do not treat the fact that an endpoint requires login as proof that BOLA/IDOR has been prevented.

Illustrative service test example in Java/JUnit:

~~~java
@Test
void userCannotReadAnotherUsersAccount() {
    var caller = authenticatedUser("user-a", "tenant-a");

    assertThrows(
        AccessDeniedException.class,
        () -> accountService.getAccount("account-owned-by-b", caller)
    );
}
~~~

The user creation helper and service in this example are illustrative fixtures; when applying this in practice, replace them with the project's actual authentication mechanisms and test data. At the API layer, add integration tests to verify that identity from the incoming request actually reaches the authorization layer.

### 3.3. Validation and Data Protection

Validation tests should include:

- Missing required fields, wrong types, out-of-range values, and invalid formats.
- Oversized strings, oversized arrays, deeply nested JSON, or payloads exceeding limits.
- Non-updatable fields, admin-only fields, and sensitive properties injected into requests.
- Special characters, potential injection payloads, and unusual encoding edge cases.

Test for mass assignment by sending extra fields such as `role`, `ownerId`, `tenantId`, or `isAdmin` in update requests. The API must bind only permitted fields via DTOs or allowlists; input data must never be allowed to alter permissions, owners, or internal state on its own.

Response tests must also verify that unauthorized data is never leaked—such as password hashes, access tokens, internal secrets, unnecessary identifiers, or attributes of other tenants. Inspect both logs and error messages to ensure they do not contain tokens, passwords, or personal data beyond operational needs.

### 3.4. SSRF and Outbound Flows

If an API accepts a URL or hostname from a user and calls an external service, test this network path as a dedicated security boundary. Test cases should cover:

- URLs using unsupported schemes or malformed formats.
- Loopback addresses, private networks, link-local addresses, and cloud platform metadata addresses.
- Domain names resolving to prohibited IPs after DNS resolution.
- Redirects leading from an allowed host to a prohibited host.
- DNS changing between check time and connection time.
- Oversized responses, slow connections, or unresponsive target servers.

Defenses must be tested in the exact component making the outbound request: scheme/host allowlists when business logic allows, post-DNS-resolution IP validation, policy enforcement across every redirect, response timeout and size caps, and network-level blocking of sensitive network ranges. Checking URL strings with a simple regex is generally insufficient to stop SSRF.

### 3.5. Resource Abuse and Failure Behavior

Tests must verify that resource limits are enforced server-side:

- Pagination enforces a maximum page size; clients cannot request a gigantic page.
- Payloads and uploads have size limits.
- Resource-intensive endpoints have appropriate rate limits, timeouts, and concurrency caps.
- Filter, search, or input expression queries cannot trigger unbounded work.
- Retries do not amplify load when a dependency is failing.
- Upon hitting limits, the API returns consistent errors (e.g., HTTP 429 for rate limiting) without leaking internal details.

Tests must include concurrent request scenarios and slow-dependency scenarios. Testing only a single sequential request can miss exhaustion of connection pools, threads, or memory.

### 3.6. Headers, CORS, and HTTP Errors

Depending on API type and deployment, verify that CORS permits only approved origins and does not arbitrarily reflect client-supplied `Origin` values. Verify security headers appropriate for the protocol and usage surface; do not blindly copy one set of headers across every API without considering how clients access it.

Error responses should be consistent and must not reveal stack traces, SQL queries, internal paths, hostnames, or credentials. Tests should verify status codes and error structures against the published contract. For access errors, the system may choose `403` or `404` per resource-existence hiding policy; what matters is consistent behavior without data leakage.

## 4. Checking Direct and Transitive Dependencies

Dependencies are part of the attack surface. An application may use one library directly, while that library pulls in many other dependencies. Therefore, inspecting only directly declared libraries is not enough.

### 4.1. Risks to Consider

| Risk category | What to examine |
|---|---|
| Known vulnerabilities | Whether the version has affecting CVEs or advisories; severity and exploitation conditions. |
| Exploitability in the application | Whether the vulnerable component sits on an active execution path, receives untrusted data, or is reachable from an endpoint. |
| Provenance and integrity | Whether packages come from trusted repositories; signs of spoofed packages, typosquatting, or tampered artifacts. |
| Maintenance status | Whether the project is actively maintained with patches and a trustworthy release process. |
| Licensing | Whether the license aligns with the organization's distribution and usage policies. |
| Necessity | Whether the dependency is truly needed, or can be removed or replaced with a lower-risk component. |

### 4.2. Distinguishing Direct and Transitive Dependencies

Direct dependencies are declared by the application. Transitive dependencies are pulled in through other dependencies. A vulnerability can sit deep in the dependency tree and still affect the application if vulnerable code is loaded or invoked under the right conditions.

With Maven, view the dependency tree using:

~~~bash
./mvnw dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies
~~~

These commands help understand resolved dependencies, but they do not replace Software Composition Analysis (SCA) tools. SCA tools match components against vulnerability databases and advisories, and can provide license or policy information depending on configuration. Ecosystem examples include OWASP Dependency-Check, `osv-scanner`, and commercial SCA services.

### 4.3. Evaluating Alerts in Context

Do not look solely at a CVSS score and automatically treat every alert with the same urgency. When triaging a finding, check:

1. Are the affected dependency and version actually included in the released artifact?
2. Can the vulnerability be triggered given how the application uses that library?
3. Which endpoints or untrusted data flows can reach the vulnerable code?
4. Is there a compatible patched version; does upgrading change APIs or behavior?
5. If upgrading is not yet possible, what practical mitigations exist and what is the residual risk?

In-application exploitability helps prioritize work, but "no call path observed" must not be used as an excuse to ignore critical alerts without evidence and an accountable owner. A dependency can be triggered via indirect call paths or runtime configuration changes.

### 4.4. Managing Versions and Dependency Sources

To reduce the risk of unexpected dependency changes:

- Declare versions explicitly; avoid version ranges or dynamic versions in release builds unless controlled.
- Use organization-approved repositories or internal proxies to manage package download sources.
- Enable dependency locking and verification appropriate to the build tool.
- Verify checksums or signatures when supported by the ecosystem and package source.
- Restrict write access to package repositories; protect internal artifact publishing workflows.
- Remove unused dependencies and avoid adding libraries just to solve a trivial task.

Do not automatically mass-upgrade dependencies in production without running compatibility tests and reviewing changes. Dependency update bots can open pull requests, but each change still must pass build, tests, SCA, and the project's review process.

### 4.5. SBOM and Exception Handling

A Software Bill of Materials (SBOM) is an inventory of software components inside an artifact, which can include package names, versions, dependency relationships, and identifying metadata. An SBOM helps teams know which running versions contain a library when a new vulnerability is disclosed. Common formats like CycloneDX or SPDX can be generated and stored alongside the exact release artifact.

If a vulnerability cannot yet be fixed, an exception record must specify the dependency and version, why upgrading is not yet possible, impact assessment, compensating mitigations, approver, and expiration date. Exceptions must be revisited when patches become available, dependency usage changes, or exploitability changes. Avoid unscoped rules that suppress an entire library or whole family of alerts.

## 5. Integrating Checks into CI/CD

Pipelines should automate repeatable checks so every change is evaluated against the same criteria. A reference flow:

~~~mermaid
flowchart TD
    A[Commit / Pull request] --> B[Check wrapper and toolchain]
    B --> C[Controlled dependency resolution]
    C --> D[Build and unit tests]
    D --> E[SAST and secret scan]
    E --> F[SCA and license check]
    F --> G[Integration and API security tests]
    G --> H[Produce artifact and SBOM]
    H --> I[Inspect image if present]
    I --> J[Deploy to staging]
    J --> K[Smoke tests and post-deploy checks]
    K --> L[Promote verified artifact]
~~~

Actual ordering can vary depending on tools and runtimes. For example, SCA can run right after dependency resolution for fast feedback, then run again on the final artifact to confirm the exact packaged component set.

### 5.1. Designing Quality Gates

Teams need to define explicit pass/fail criteria. A reference policy:

- Failed build, failed critical unit test, or failed mandatory security check: block release.
- Secret detected in a change: block merge and require remediation, including revoking the secret if exposed.
- Dependency with critical vulnerability: block release per policy threshold; allow only exceptions with an approver, rationale, and expiration date.
- Failed object-level authorization, function-level authorization, or tenant isolation test: block release.
- Low-severity alerts: log, assign, and track against SLA rather than ignoring without an owner.

Severity thresholds should be agreed upon organization-wide and can be tuned based on exposure, processed data, and exploitability. Never set thresholds simply to keep the pipeline green.

### 5.2. Keeping Check Results Traceable

Each release should store at minimum:

- Commit or source code version.
- Build and test results, including critical security tests.
- SCA reports and active exceptions.
- SBOM of the released artifact.
- Identifier or digest of the artifact/container image.
- Pipeline run details and deployment timestamp.

When investigating an incident or assessing the impact of a new CVE, the team can identify which artifacts contain the affected dependency and which environments are currently running them.

## 6. Example Applied to an API Change

Suppose a team adds the `GET /orders/{orderId}` endpoint for users to view orders. A complete change should go through these steps:

1. **Define security requirements:** caller must be authenticated; only the order owner or an authorized role may view it; returned data must not contain sensitive payment details.
2. **Build:** use the wrapper and declared JDK version; do not include tokens or environment info in the artifact; record the commit producing the build.
3. **Unit tests:** verify the policy allows the owner, denies other users, and denies other tenants.
4. **Integration/API tests:** send requests with no token, expired token, non-existent `orderId`, another user's `orderId`, and valid `orderId`; verify status codes, response schemas, and hidden fields.
5. **Abuse checks:** verify the endpoint does not permit bulk enumeration by iterating `orderId` values without proper limits; verify pagination if a list endpoint is supported.
6. **SCA:** scan artifact dependencies, remediate new alerts or document time-bound exceptions.
7. **Release:** store test reports, dependency reports, and SBOM linked to the artifact; deploy to staging and run smoke tests before promoting that exact artifact.

If tests only verify that a logged-in user can retrieve an order, object-level authorization bugs can still slip through. If only dependencies are scanned without access control tests, the pipeline will still miss this business-logic vulnerability.

## 7. Common Mistakes in Organizing Builds and Tests

- **Testing only the happy path:** testing resource creation and retrieval with a valid account without trying another account, another tenant, or an under-privileged role.
- **Checking only roles:** verifying the user has the right role without verifying permissions on the specific object passed via path or query parameter.
- **Trusting compile success:** a successful build does not prove validation, authorization, SSRF defenses, or rate limits work properly.
- **Scanning only direct dependencies:** missing transitive libraries pulled in by frameworks or SDKs.
- **Upgrading dependencies without regression tests:** a patch may fix a CVE while simultaneously changing behavior or breaking compatibility.
- **Silencing alerts to keep pipelines green:** destroys risk visibility and leaves the team unaware of remaining vulnerabilities.
- **Rebuilding per environment:** creates artifact differences between staging and production, undermining trust in test results.
- **Testing only at the service layer:** misses bugs in security filter configuration, endpoint mappings, serialization, or HTTP middleware.
- **Failing to store evidence:** after release, makes it impossible to pinpoint the exact source code, dependencies, and test outcomes of a running artifact.

## 8. Pre-Release Checklist

- [ ] Build uses controlled versions of wrapper, JDK, and plugins.
- [ ] Artifact contains no secrets or environment-specific configuration.
- [ ] Artifact can be traced back to its commit and pipeline run.
- [ ] Critical unit and integration tests pass.
- [ ] Sensitive endpoints have authentication, function-level authorization, and object-level authorization tests.
- [ ] Tenant isolation, validation, and mass assignment tests exist where appropriate.
- [ ] Outbound URL flows are tested for SSRF if business logic calls user-supplied URLs.
- [ ] Rate limits, request sizes, timeouts, and concurrency are tested on endpoints with abuse risk.
- [ ] Direct and transitive dependencies are scanned; alerts have owners handling them.
- [ ] Dependency exceptions have rationale, approver, and expiration date.
- [ ] SBOM is generated for the exact artifact; container image is scanned if applicable.
- [ ] Verified artifact is deployed to staging and promoted using the same identifier.

Build, testing, and dependency checking must become a regular part of the API lifecycle. When checks are tied to specific endpoints, data objects, and business flows, teams gain clearer evidence that the released version both functions properly and preserves its designed security boundaries.
