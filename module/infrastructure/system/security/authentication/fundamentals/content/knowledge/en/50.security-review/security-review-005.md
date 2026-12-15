# Dependency review: Reviewing dependencies in authentication systems

Dependency review is the practice of inventorying, evaluating, and managing the risks of software components a system depends on. These components can be direct libraries, transitive libraries, frameworks, build plugins, identity provider SDKs, JavaScript packages in login UIs, container images, or operating system components.

In an authentication system, even a small dependency can sit on the credential path or decide whether a token is accepted. A vulnerability in a JWT parsing library, cryptographic library, HTTP client, certificate parser, OIDC SDK, or session middleware can undermine the entire trust boundary. A malicious package during build time can also read CI secrets, inject code into artifacts, or steal credentials when the application starts.

Therefore, dependency review must answer four questions:

1. Which components does the system actually use, where, and at what versions?
2. Which components carry concerning security, provenance, or maintainability risks?
3. Which authentication flows, data, tokens, or privileges could those risks affect?
4. With what evidence should we update, replace, isolate, or grant a time-bound risk acceptance?

This lesson situates dependency review within the SECURITY_AUTHENTICATION_FUNDAMENTALS module: evaluating components involved in processing credentials, passwords, MFA, passkeys, certificates, tokens, sessions, and identity linking. It is a security review and software supply chain management activity; it complements security testing and configuration review rather than replacing them.

## Learning Objectives

After this lesson, learners can:

- Distinguish direct, transitive, runtime, build-time, and bundled application dependencies.
- Build a dependency inventory and identify which dependencies sit on authentication paths.
- Interpret dependency trees, lock files, SBOMs, and Software Composition Analysis (SCA) findings.
- Evaluate CVE alerts by affected versions, reachability to vulnerable code, exploit preconditions, and system impact.
- Recognize supply chain risks such as typosquatting, dependency confusion, maintainer compromise, and artifact substitution.
- Plan controlled dependency updates or replacements, then verify them through builds, tests, and deployment evidence.
- Write review conclusions with clear scope, severity, evidence, actions, and deadlines.

## 1. What is a dependency in an authentication system?

A dependency is any component software needs to compile, package, launch, or execute functionality. A dependency may provide business features, yet also handle sensitive data or enforce critical security checks.

### 1.1. Types of Dependencies to Inventory

| Type | Examples in Authentication Systems | Why Review It |
|---|---|---|
| Direct dependency | JWT libraries, OIDC clients, WebAuthn, password hashing, or identity provider SDKs declared by the app | Actively chosen by the development team and usually directly updatable |
| Transitive dependency | JSON parsers, ASN.1 libraries, HTTP clients, or crypto providers pulled in by other libraries | May contain vulnerabilities even though the team did not declare them directly |
| Runtime dependency | Libraries loaded when the application runs | Can directly affect requests, tokens, sessions, or credentials |
| Build-time dependency | Compiler plugins, annotation processors, code generators, Gradle/Maven plugins | Can execute code in pipelines and access source, artifacts, or CI secrets |
| Test dependency | Mock servers, test frameworks, fixture parsers, integration-test containers | Usually absent in production, yet can affect CI environments or be bundled by mistake |
| Frontend dependency | Packages handling login forms, WebAuthn browser helpers, OAuth redirects, or MFA UIs | Can affect login origins, user data, and browser flows |
| Container / OS component | Base images, OpenSSL, CA bundles, shell utilities, OS packages | Applications may rely on these even when absent from app dependency manifests |
| External SDK / agent | Identity provider SDKs, telemetry agents, APM agents, service mesh sidecars | Can receive tokens, claims, headers, or identity information during operation |

Do not inspect only direct dependency declaration files. The resolved dependency tree, packaged artifacts, and deployed images reflect far more accurately what the system actually runs.

### 1.2. Distinguishing Dependencies from External Services

An identity provider or MFA service called over the network may not be a library bundled into the application, yet it remains an operational and trust dependency. A review should document:

- Which organization operates the service and who owns its security?
- Which data does the application send: identifiers, emails, IPs, tokens, assertions, or device metadata?
- How does the service verify callbacks, signatures, issuers, audiences, and transaction state?
- When the service goes down or is compromised, does the system fail open, fail closed, or fall back?
- Are mechanisms in place to rotate secrets, certificates, signing keys, and revoke grants?

This lesson focuses on software dependencies, but conclusions must explicitly note if risk also depends on external services or configurations.

### 1.3. Why Authentication Dependencies Have High Impact

A dependency may sit at any of these positions:

- Receiving passwords and passing them to password verifiers.
- Generating, storing, or verifying MFA codes.
- Generating challenges, checking origins, or verifying WebAuthn signatures.
- Parsing and verifying JWTs, SAML assertions, or OAuth responses.
- Building certificate trust chains and checking revocation status.
- Creating sessions, cookies, CSRF tokens, or handling logout.
- Looking up identity links and handling callbacks from identity providers.
- Sending requests to token endpoints or user-info endpoints.
- Writing logs, traces, metrics, or error reports containing sensitive information.

Flaws in dependencies at these positions can allow attackers to spoof identities, hijack sessions, bypass MFA, steal tokens, or leak sensitive data. However, actual impact depends on how the application calls the library, configurations, process privileges, and remaining layers of control.

## 2. Building a Dependency Inventory and Defining Scope

A good review starts with a reproducible inventory tied to a specific application, version, commit, build, or artifact.

### 2.1. Data Sources to Collect

- Manifests: `pom.xml`, `build.gradle`, `build.gradle.kts`, `package.json`, `requirements`, or equivalent manifests.
- Lock files: Gradle dependency locks, npm lock files, or ecosystem lock files.
- Resolved dependency trees.
- SBOM (Software Bill of Materials) of released artifacts or images.
- Lists of build plugins, compiler plugins, annotation processors, and CI actions.
- Container image digests and OS package lists.
- Results from SCA, vulnerability scanners, secret scanners, and license scanners.
- Artifact repositories, package registries, download sources, and provenance metadata if available.
- Actual runtime versions and profile-specific dependency toggles.

Record when the inventory was generated. Dependency trees can change by repository, profile, platform, version catalog, variant, or build configuration. An outdated report does not automatically represent a new artifact.

### 2.2. From Manifest to Dependency Tree

Manifests state declared intent. Dependency trees show what the resolver selected at build time. The two can diverge due to:

- Version ranges or dynamic versions.
- BOMs and dependency management.
- Conflict resolution across multiple versions.
- Optional dependencies or environment profiles.
- Plugins and platform-specific variants.
- Dependencies pulled in by frameworks or SDKs.

For Java projects using Maven, you can start with:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dscope=runtime
~~~

For Gradle projects:

~~~bash
./gradlew dependencies
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Adjust configuration and module names to match the project. Viewing a dependency tree does not prove the production artifact was deployed with that exact tree; tie the results to the commit, build, and artifact digest.

### 2.3. Lock Files and Reproducibility

Lock files record the exact versions selected by the resolver so subsequent builds produce consistent results. Dependency locking helps prevent today's build and tomorrow's build from silently pulling two different versions due to dynamic declarations.

Example Gradle configuration to enable dependency locking:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Once configured, teams generate and manage lock state per project workflows. Lock files must be reviewed alongside dependency changes; never blindly run bulk updates.

Locking ensures version stability, but it does not prove a locked version is secure. A malicious or vulnerable version can still be locked consistently.

### 2.4. What Does an SBOM Answer?

An SBOM describes the components included in a software product. Common formats include CycloneDX and SPDX. Depending on the tool, an SBOM can record:

- Package names, versions, suppliers, and package identifiers.
- Relationships between components.
- Licenses.
- Hashes or artifact identifying metadata.
- Direct and transitive dependencies.
- Build metadata or SBOM generation source.

SBOMs enable rapid cross-referencing when a new vulnerability is disclosed. Still, SBOMs can omit OS packages, dynamically loaded components, plugins, or provenance details. Understand which artifact types the generating tool scanned and the limitations of its output.

## 3. Identifying Dependencies on Authentication Paths

Not every dependency carries the same risk. Diagram authentication flows and highlight components that actually process sensitive data or make security decisions.

| Flow | Related Dependency Groups | Review Questions |
|---|---|---|
| Password authentication | Security frameworks, password encoders, KDF providers, database drivers | Are passwords hashed with an appropriate algorithm? Are they logged or leaked in exceptions? |
| MFA / OTP | TOTP libraries, QR encoders, SMS/email SDKs, push providers | Are MFA secrets exposed? Are time windows, replays, and rate limits checked? |
| Passkeys / WebAuthn | WebAuthn server libraries, CBOR/COSE parsers, browser helpers | Are challenges, origins, RP IDs, signatures, and credential states verified accurately? |
| Certificate authentication | TLS providers, X.509 parsers, PKIX validators, OCSP/CRL clients | Are chains, SANs, EKUs, validity periods, and revocation verified per policy? |
| OAuth / OIDC / federation | OAuth clients, OIDC libraries, JWT/JWS parsers, SAML parsers, HTTP clients | Are issuers, audiences, state, nonces, PKCE, and redirect URIs checked? |
| Session management | Web frameworks, cookie/session middleware, CSRF libraries, distributed cache clients | Are session IDs protected, rotated, expired, and revoked properly? |
| Identity linking / recovery | Email/SMS SDKs, account-linking modules, workflow engines | Are erroneous account links and multi-use recovery tokens prevented? |
| Logging / observability | Logging facades, encoders, tracing agents, APM exporters | Are tokens, cookies, passwords, recovery codes, and assertions redacted? |

Map dependencies with attributes: consuming module, associated endpoints or flows, input data, process privileges, version, and owner. This map helps distinguish a parser used only in tests from one invoked on untrusted production requests.

### 3.1. Assessing Data Exposure and Privileges

For each critical dependency, ask:

- Does it receive data from users, browsers, IdPs, or only internal configurations?
- Is input validated before being passed to the library?
- Does the library run with access to the filesystem, network, environment variables, or secret stores?
- Can it invoke externally supplied callbacks or plugins?
- Would a flaw cause denial of access, acceptance of forged identities, or data leakage?
- Can the feature be disabled or the library swapped without breaking login flows?

A parser processing tokens from the Internet has a different attack surface than a utility processing test fixtures. A build plugin may never run in production yet still hold access to signing keys and repository credentials in CI; thus build-time dependencies also require review.

## 4. Dependency Risk Categories

### 4.1. Disclosed Vulnerabilities

Vulnerabilities may be published as CVEs or ecosystem advisories. Determine:

- Do the package and version match the component inside the artifact?
- Which module, classifier, or platform does the advisory apply to?
- Is the active version within the affected range or patched?
- Which configurations or preconditions are needed to trigger the vulnerability?
- Is the vulnerable code reachable from real flows?
- Are there public exploits, active exploitation, or signs of abuse?
- Is there a patch, replacement version, or vendor-recommended workaround?

Do not conclude “not affected” merely because a scanner found no CVEs. Scanners may fail to identify packages accurately, lack advisories, or lack support for newer versions. Conversely, do not conclude “exploitable” solely from a high CVE severity score.

### 4.2. Unmaintained Dependencies

Warning signs:

- No releases or bug fixes over an extended period.
- Maintainers unresponsive to security issues.
- Current version is past end-of-life.
- No clear advisory disclosure or patching process.
- Dependency retains legacy APIs, uses deprecated algorithms, or requires unsupported runtimes.

Lack of recent commits does not automatically prove a project is unsafe; stable libraries may change infrequently. Evaluate patch responsiveness, reliance level, and replacement options.

### 4.3. Provenance and Supply Chain Risks

| Risk | How It Happens | Signals to Inspect |
|---|---|---|
| Typosquatting | Package name closely mimics a popular package | Name, namespace, maintainer, release history, and unusual popularity |
| Dependency confusion | Resolver pulls a same-named package from an untrusted registry | Repository config, internal namespaces, priority order, and registry policies |
| Maintainer compromise | Maintainer account or publishing rights hijacked | Maintainer changes, anomalous releases, artifact diffs, or registry warnings |
| Malicious release | New version contains malware or unrelated behavior | Install scripts, code obfuscation, anomalous network/file/secret access |
| Repository takeover | Old package name re-registered after abandonment | Ownership changes, namespace changes, or release history anomalies |
| Build plugin compromise | Plugin executes code inside pipelines | Overly broad plugin privileges, dynamic code loading, artifact tampering, CI secret access |
| Artifact substitution | Downloaded artifact differs from the reviewed artifact | Mismatched hashes/signatures, unauthenticated download sources |
| Compromised CI action | Action or runner altered | Mutable branch references, broad CI token scopes, anomalous build logs |

Never download or run a suspicious package on developer workstations or production pipelines just to “try it out.” Use isolated analysis environments without real credentials and with controlled networking if behavioral analysis is required.

### 4.4. Cryptographic and Protocol Risks

For dependencies handling cryptography or authentication protocols, review both algorithm support and how the application invokes the library:

- Does it still support deprecated algorithms or protocols?
- Does it use safe-by-default APIs, or did the application enable weak modes?
- Are signatures, MACs, and certificates validated properly?
- Are secure random sources and proper error handling used?
- Are hostnames, certificate chains, and TLS validity verified?
- Are parsers vulnerable to DoS via oversized, deeply nested, or malformed inputs?
- Are tokens distinguished across issuers, audiences, or purposes?

A well-maintained cryptographic library cannot fix application code that skips signature verification, accepts any audience, or disables hostname verification.

### 4.5. Licensing and Terms Risks

Licenses are not technical vulnerabilities, yet they can pose release and operational risks. Document licenses, source/notice distribution obligations, usage restrictions, and organizational approval workflows. Do not conflate license risk with vulnerability severity; keep the two conclusions separate in reports.

## 5. Reading and Verifying SCA Alerts

SCA (Software Composition Analysis) matches a dependency inventory against vulnerability databases, license data, and sometimes provenance data. Tools assist discovery, but reviewers must validate context.

### 5.1. Fields to Read in a Finding

| Field | Meaning | How to Verify |
|---|---|---|
| Package identity | Name, namespace, ecosystem, and version | Cross-check manifest, lock file, and SBOM |
| Advisory / CVE | Alert identifier | Read the description and original advisory source |
| Affected range | Vulnerable version range | Compare using the ecosystem's exact versioning rules |
| Fixed version | Version claimed to fix the issue | Verify changelogs, release notes, and advisories |
| Severity / CVSS | Technical severity score | Inspect vector string and scoring assumptions |
| EPSS / exploitation signal | Exploitation likelihood or activity signals | Use for prioritization, not as proof of system compromise |
| Reachability | Whether vulnerable code can be invoked by the app | Inspect call paths, features, endpoints, and configurations |
| Runtime exposure | Whether the dependency exists in the artifact or runtime | Cross-check image, package, and deployment |
| License | Usage/distribution terms | Verify license of the exact artifact against org policy |
| Evidence / confidence | Data quality and certainty | Record sources, timestamps, and scanner limitations |

### 5.2. Do Not Rely Solely on CVSS Scores

CVSS describes vulnerability characteristics and severity under generalized assumptions. Remediation priority in a real system also depends on:

- Is the dependency actually deployed?
- Is the affected flow enabled in production?
- Can an attacker control inputs reaching the vulnerable code?
- Are special privileges, user interactions, or network conditions required?
- Does the component handle credentials, tokens, signing keys, or sensitive data?
- Are verified mitigations in place?
- Does the system have public exposure, multi-tenancy, or high admin privileges?
- Is the vulnerability actively exploited or do exploits exist?

A high-CVSS CVE affecting only a test tool absent from production may be prioritized lower than a medium-severity flaw in a JWT verifier handling Internet traffic. Conversely, a build tool flaw can still be high risk if the pipeline holds production secrets.

### 5.3. Reachability Requires Evidence

Reachability assesses whether the application can invoke vulnerable code under real conditions. Examine:

1. Which dependency tree contains the dependency?
2. Is the affected module packaged and loaded?
3. Are the vulnerable APIs or classes invoked?
4. Can inputs originate from untrusted sources?
5. Are the configurations needed to trigger the bug enabled?
6. Do tests or traces demonstrate the path?

If reachability cannot be proven, mark it “undetermined” and propose verification. Never turn a scanner's failure to find a call path into a firm conclusion that the vulnerability is unexploitable.

## 6. Reviewing Dependencies by Authentication Flow

### 6.1. Passwords and Password Hashing

For password hashing libraries or crypto providers:

- Verify supported algorithms and actual configured parameters.
- Prefer dedicated password hashing algorithms like Argon2id, bcrypt, or scrypt per policy and platform capability; never use plain fast hashes to store passwords.
- Check that unique salts are generated per password and cost parameters are tunable.
- Verify the library supports hash migration when cost parameters increase.
- Confirm APIs never log passwords, hashes, salts, or sensitive request bodies.
- Check resource limits to prevent inputs from causing excessive CPU/RAM consumption.

Dependency review cannot stop at the library name. Inspect actual configurations and verify hashes are generated with the expected algorithm, parameters, and format.

### 6.2. MFA and OTP

For TOTP/HOTP libraries or delivery SDKs:

- Verify counter/time-step checks, time windows, and replay handling.
- Check whether codes can be accepted multiple times within the same transaction.
- Evaluate rate limits, lockouts, and anti-enumeration at the application layer.
- Protect secret seeds, QR enrollments, and recovery codes.
- Check whether SMS/email SDKs log OTP contents or write payloads to analytics.
- Verify callbacks from push providers use signatures or appropriate authentication.

A library providing TOTP does not automatically ensure brute-force resistance. Attempt limits and code consumption state typically live in the application layer or data store.

### 6.3. Passkeys and WebAuthn

WebAuthn dependencies may parse CBOR, COSE, authenticator data, and client data. Reviews must check:

- Is the library version supported with parser patches applied?
- Are challenges generated for the right transaction and single-use?
- Are origin and RP ID validated against exact configurations?
- Are signatures, credential public keys, and allowed algorithm types verified?
- Are user presence / user verification checked per policy?
- Are counters or clone signals handled appropriately for modern authenticators?
- Are credential IDs, attestations, and sensitive metadata handled safely?
- Are policies updated when the library changes how extensions are parsed or checked?

Never treat a library returning “verification successful” as sufficient if the application passes the wrong expected origin, RP ID, challenge, or user context.

### 6.4. Certificates and PKI

For X.509, TLS, and PKIX dependencies:

- Check certificate chain construction and validation.
- Check SAN, EKU, key usage, issuer, subject, and validity periods.
- Check hostname verification and trust stores.
- Determine CRL/OCSP policies, caching, and behavior when status services are unavailable.
- Check how parsers handle malformed certificates or large chains.
- Ensure private keys are never logged or exported outside policy.

Specifically avoid custom certificate verification logic that compares subject strings or checks only expiration dates. Use supported PKI libraries with explicit trust anchors.

### 6.5. OAuth, OIDC, JWT, and Federation

For protocol libraries:

- Check issuer, audience, signature, algorithm allowlists, and lifetimes.
- Check `state`, `nonce`, and PKCE per flow.
- Enforce exact redirect URI binding.
- Distinguish ID tokens, access tokens, and authorization codes.
- Verify token endpoints, JWKS endpoints, and TLS hostnames.
- Handle key rotation and JWKS caching safely.
- Check SAML signature wrapping, XML parser hardening, and external entity options if SAML/XML is used.
- Verify clock skew and handling of missing or wrong-type claims.

JWT libraries can parse tokens without verifying signatures. A `parse` API is not equivalent to a `verify` API. Reviews must confirm the application calls the right API and rejects tokens if any mandatory check fails.

### 6.6. Sessions, Cookies, and HTTP Clients

Evaluate frameworks and middleware handling:

- Do session IDs rotate after login or privilege elevation?
- Do cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags?
- Are idle timeouts and absolute lifetimes enforced?
- Does logout invalidate server-side state and associated tokens?
- Do HTTP clients verify TLS and hostnames?
- Can redirects leak `Authorization` headers or tokens to other hosts?
- Can retries re-send authorization codes, OTPs, or sensitive operations?
- Do error messages contain headers, cookies, or tokens?

An HTTP client with unsafe redirect behavior can forward credentials to a different origin. Reviews must inspect both default behaviors and application wrappers.

## 7. A Repeatable Dependency Review Process

### Step 1 — Lock Scope and Version

Record repository, module, commit, build profile, artifact, environment, and review date. Specify whether the target is a source tree, container image, production artifact, or all of them. Do not mix results across different versions.

### Step 2 — Collect Inventory

Generate dependency trees, lock files, and SBOMs. Collect relevant build plugins, CI actions, container base images, and OS packages. Note any components that cannot be identified or lack data.

### Step 3 — Scan and Cross-Check Sources

Run SCA/vulnerability scanners and license scanners in the pipeline or review environment. Cross-check advisories against maintainer sources, ecosystems, or trusted databases. Verify package identity to avoid name or version confusion.

### Step 4 — Verify Authentication Impact

For each finding, map the dependency to authentication flows, endpoints, data, privileges, and configurations. Assess reachability, runtime exposure, exploit preconditions, and mitigations.

### Step 5 — Prioritize and Decide

Rate severity by impact, exploitability, exposure, data sensitivity, and evidence quality. Select one of the decisions:

- Update: upgrade to a patched version.
- Replace: swap the dependency for a supported alternative.
- Remove: eliminate unnecessary dependencies.
- Mitigate: reduce exposure or disable vulnerable features while awaiting a patch.
- Accept temporarily: time-bound acceptance with owner, rationale, and mitigations.
- Investigate: gather more evidence before deciding.

### Step 6 — Modify and Test

Update dependencies in a reviewed branch. Check release notes, breaking changes, migration notes, and API changes. Run builds, unit tests, integration tests, and security regression tests covering authentication flows.

Minimum testing should cover:

- Valid logins and rejection of invalid credentials.
- Tokens with wrong signatures, issuers, audiences, expiries, or nonces.
- Reused authorization codes or mismatched PKCE.
- Expired or reused MFA codes.
- Wrong WebAuthn challenges/origins/RP IDs.
- Expired certificates, wrong SANs, or untrusted chains.
- Old sessions after logout or privilege changes.
- Dependency failures not causing the system to fail open.

Do not run only happy-path tests. Updating parsers, crypto providers, or authentication frameworks can alter how malformed inputs and verification errors are handled.

### Step 7 — Verify Artifacts and Deployment

Regenerate the SBOM for the new artifact, verify package versions and hashes, and match against the deployed artifact. Check container image digests, dependency lock states, and provenance per release workflows.

For critical authentication systems, consider canary rollouts or monitored deployments. Monitor login failure rates, token validation errors, TLS errors, callback errors, MFA enrollments, and anomalous alerts post-update.

### Step 8 — Record and Track

Each finding needs an owner, severity, evidence, decision, due date, status, and closure criteria. Temporary acceptances require an expiration date and re-review triggers, such as patch releases or active exploitation.

## 8. Practical Examples with Maven and Gradle

### 8.1. Maven: Inspecting Dependency Trees

~~~bash
mvn dependency:tree
mvn dependency:tree -Dscope=runtime
~~~

Read the output to identify which dependency pulls in a library and which version is resolved. If a JWT library enters through an identity provider SDK, record the full dependency path to determine where upgrades must occur.

You can use `dependencyManagement` or a BOM to manage versions consistently:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example.security</groupId>
      <artifactId>security-bom</artifactId>
      <version>1.2.3</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

This is an illustrative structural example; coordinates and versions must come from the project's actual BOM. Never copy an illustrative version into production.

### 8.2. Gradle: Viewing Dependencies and Version Sources

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jose --configuration runtimeClasspath
~~~

Adjust dependency and configuration names per project. `dependencyInsight` reveals why a version was chosen—for example, due to a constraint, platform, or another dependency's requirement.

You can declare a version catalog for centralized management:

~~~toml
[versions]
security-lib = "1.2.3"

[libraries]
security-core = { module = "com.example.security:security-core", version.ref = "security-lib" }
~~~

Version catalogs improve manageability and reviewability; they do not by themselves verify a package is secure.

### 8.3. Dependency Verification

Gradle supports verification metadata to check artifacts against configured checksums or signatures. When using it:

- Obtain checksums or signatures from independent trusted sources.
- Review verification metadata changes like sensitive source code changes.
- Never automatically accept new checksums merely because a build reports a mismatch.
- Protect signing keys and artifact release processes.
- Check both plugins and dependencies within the tool's supported scope.

Checksums prove an artifact matches a reference value. If that reference value comes from the same compromised source, it does not prove the artifact is trustworthy.

### 8.4. SCA and SBOM in Pipelines

A pipeline can be structured as follows:

~~~text
Checkout source
    |
    v
Resolve dependencies with locked versions
    |
    v
Build and run tests
    |
    v
Generate SBOM for the produced artifact
    |
    v
Run SCA and license policy checks
    |
    v
Review high-risk findings and exceptions
    |
    v
Verify artifact provenance and digest
    |
    v
Publish only approved artifact
~~~

Tooling may include ecosystem scanners, SCA scanners, SBOM generators, and image scanners. Choose tools based on ecosystem, package identification accuracy, advisory freshness, CI support, and evidence export. No single scanner covers every dependency or supply chain risk.

## 9. Illustrative Scenario: Vulnerable Transitive JWT Library

A login service uses an identity provider SDK. The SDK pulls in a JWT parser library as a transitive dependency. SCA alerts that the parser version has a vulnerability related to token header processing.

The review team should not stop at the CVSS score. Follow this sequence:

1. Verify the package identity and version in the runtime dependency tree.
2. Check whether the parser library is included in the production artifact.
3. Read the advisory to determine exploit preconditions and affected modules/APIs.
4. Determine whether the service parses JWTs from untrusted requests using the affected API.
5. Check whether tokens verify signature, issuer, audience, and algorithm allowlists before claims are used.
6. Check patched versions and SDK compatibility.
7. Upgrade the dependency or SDK along a vendor-supported path; avoid forcing a transitive override if the SDK relies on incompatible APIs.
8. Run regression tests with valid tokens, invalid signatures, wrong audiences, malformed headers, and oversized tokens.
9. Generate a new SBOM, verify the new artifact, and monitor authentication errors post-deployment.

**Sample review conclusion:** The finding affects a parser bundled in the runtime artifact with a call path from the token verification endpoint. The team updated the SDK to a patched release, tested valid/invalid token cases, and verified the new artifact's SBOM. If a call path cannot be proven, record reachability as undetermined and set a verification deadline; never close a finding on assumptions.

## 10. Supply Chain Scenario: Modified Login Package

A frontend package used on the login page releases a new version. After upgrading, the pipeline detects a new install script and network access behavior inconsistent with the package's purpose.

Response workflow:

1. Halt promotion of unreleased artifacts; identify which builds used the suspicious version.
2. Preserve package metadata, lock files, hashes, build logs, and download timestamps.
3. Check which registry and namespace served the package; compare the release with prior versions and maintainer details.
4. Determine whether the package executed in CI, during install, or in user browsers.
5. If pipelines may have exposed secrets, audit CI permissions and rotate potentially accessed credentials.
6. If the artifact reached production, evaluate potential browser execution and exposed data.
7. Remove or pin away from the suspicious version, replacing it with a verified version or alternative package.
8. Rebuild artifacts in a clean environment and verify lock files and provenance.
9. Strengthen registry controls, dependency reviews, and pipeline token permissions.

Not every install script change is malicious. Verify behavior and release provenance, but never run unverified artifacts in environments holding real secrets to test them.

## 11. Prioritization and Exceptions

The reference matrix below can align prioritization:

| Level | Reference Criteria | Resolution Expectation |
|---|---|---|
| P0 / Urgent | Dependency shows malicious indicators or active exploitation, sits on privileged auth/credential paths, or risks widespread secret exposure | Isolate, revoke affected credentials as needed, assess scope, and deploy emergency mitigations |
| P1 / High | Severe vulnerability, runtime exposed, untrusted input can reach vulnerable code or impact token/identity boundaries | Prioritize patched version or verified workaround; assign owner and short deadline |
| P2 / Medium | Vulnerability with constrained exploit conditions, low exposure, or reliable mitigating controls | Schedule upgrade, test, and monitor advisories |
| P3 / Low | Low risk, no relevant execution path, or component limited to restricted environments | Record, address in maintenance cycles, and re-evaluate if scope changes |

This is an internal reference framework, not a universal SLA. Organizations must set timelines based on severity, data classification, legal obligations, and operational capacity.

### 11.1. When Temporary Risk Acceptance Is Needed

A valid exception requires:

- Exact dependency, version, artifact, and environment.
- Reviewed advisory or risk.
- Evidence of reachability, exposure, and exploit preconditions.
- Rationale for not updating or replacing yet.
- Verifiable mitigating controls.
- Accountable risk owner.
- Expiration date and re-review conditions.
- Plan to migrate to a patched version or alternative.

Never accept indefinite exceptions simply because there is “no time to upgrade.” If the dependency sits in an authentication flow, explicitly assess impacts on identity, sessions, and access control.

## 12. Continuous Controls Across the Development Lifecycle

Dependency review works best across multiple checkpoints:

- When adding or upgrading dependencies in pull requests.
- When lock files change.
- When building releases or container images.
- On recurring schedules to catch newly published advisories.
- Upon announcements of maintainer compromises or yanked packages.
- When changing identity providers, frameworks, protocols, or runtimes.
- After incidents involving credentials, tokens, or build pipelines.

Controls should include:

1. Allowing only approved registries and namespaces.
2. Preferring pinned versions, lock files, and dependency constraints.
3. Reviewing dependency changes like high-risk source code changes.
4. Protecting CI tokens with least privilege, short lifetimes, and narrow scopes.
5. Generating SBOMs for released artifacts and linking them to build IDs.
6. Verifying hashes/signatures/provenance against established trust roots.
7. Blocking or requiring approval when findings exceed policy thresholds.
8. Enforcing an exception workflow with owners and expiration dates.
9. Tracking end-of-life dependencies and upgrade plans.
10. Periodically verifying production artifacts match reviewed dependencies.

Never automatically upgrade all dependencies to the latest versions without testing. Security updates must include compatibility checks, regression tests, and safe rollback capability.

## 13. Dependency Finding Template

Use the following structure in review reports:

~~~text
Finding ID:
Application / module:
Commit / build / artifact digest:
Dependency:
Direct or transitive:
Resolved version:
Affected version range:
Advisory / CVE:
Source and date checked:
Runtime or build-time:
Authentication flow affected:
Input and call path:
Reachability:
Exploit preconditions:
Impact on identity / credential / token / session:
Existing mitigations:
Severity and rationale:
Decision: update / replace / remove / mitigate / accept temporarily / investigate
Owner:
Target date:
Validation evidence:
Residual risk:
Exception expiry (if applicable):
Status:
~~~

A good finding enables others to reproduce the conclusion. Avoid writing “insecure library” without naming the package, version, artifact, advisory source, and impact.

### 13.1. Brief Sample Entry

~~~text
Finding ID: AUTH-DEP-014
Dependency: JWT parser library (transitive)
Resolved version: 4.x.y
Runtime or build-time: Runtime
Authentication flow affected: OIDC callback and API bearer-token validation
Reachability: Confirmed for untrusted token input at callback endpoint
Impact: Token parsing may fail unsafely under the advisory's stated preconditions
Decision: Update through the supported identity SDK release
Validation: Signature, issuer, audience, expiry and malformed-token regression tests passed
Residual risk: None known for the reviewed artifact; monitor upstream advisories
~~~

The values above illustrate report structure only and do not describe an actual project finding.

## 14. Reviewer Checklist

### Scope and Inventory

- [ ] Identified repository, module, commit, build profile, and artifact.
- [ ] Collected manifests, lock files, dependency trees, and appropriate SBOMs.
- [ ] Inspected transitive dependencies, build plugins, CI actions, containers, and OS packages.
- [ ] Distinguished runtime, build-time, and test-only dependencies.
- [ ] Documented tool limitations or unidentified components.

### Authentication Risks and Impact

- [ ] Identified which dependencies process passwords, MFA, passkeys, certificates, tokens, sessions, or recovery.
- [ ] Cross-checked packages/versions against trusted advisories.
- [ ] Checked affected ranges, fixed versions, and exploit preconditions.
- [ ] Evaluated reachability and untrusted input sources.
- [ ] Inspected privileges of dependencies, CI, and runtime environments.
- [ ] Checked provenance, maintainers, registries, and anomalous release indicators.
- [ ] Evaluated licenses and maintenance status separately from vulnerability findings.

### Remediation and Verification

- [ ] Selected update, replace, remove, mitigate, accept temporarily, or investigate.
- [ ] Reviewed lock files and version changes.
- [ ] Ran builds and regression tests covering authentication flows.
- [ ] Tested negative cases such as invalid token signatures/audiences, OTP replay, and invalid certificates.
- [ ] Regenerated SBOMs and verified artifacts after updates.
- [ ] Recorded owner, due date, evidence, and residual risk.
- [ ] Exceptions have expiration dates and re-review triggers.

## 15. Knowledge Self-Check

**Question 1.** Why is reading only the direct dependency manifest insufficient for security review?

**Hint:** Direct libraries pull in transitive dependencies; build plugins, containers, and OS packages can also participate in build or runtime. You need dependency trees and SBOMs matching the artifact.

**Question 2.** A scanner reports a critical CVE in a dependency. Can you immediately conclude production is exploitable?

**Hint:** Not yet. Verify package/version, affected range, whether the artifact contains the dependency, whether vulnerable code is reachable, and whether preconditions exist. Also assess exposure and mitigations.

**Question 3.** Does dependency locking prove a dependency is secure?

**Hint:** No. Locking makes resolved versions stable and reproducible; it does not confirm a locked version has no vulnerabilities or comes from a trusted publisher.

**Question 4.** Why must build-time dependencies still be reviewed if they are not packaged into production?

**Hint:** Plugins or build tools can execute in CI and read source code, signing keys, registry credentials, and pipeline secrets. If compromised, they can tamper with artifacts or steal secrets.

**Question 5.** A JWT library verifies signatures properly, but the application fails to check the audience. Who owns the finding?

**Hint:** Inspect both the API and how the application integrates it. A library providing signature verification does not automatically enforce full token policy. The application must validate audience and mandatory claims per resource server.

**Question 6.** Why is a checksum downloaded alongside an artifact from the same registry insufficient to prove the artifact is trustworthy?

**Hint:** If both the artifact and checksum were replaced at a compromised source, they will still match each other. An independent trust root or provenance/signature proof per policy is required.

## 16. Key Principles to Remember

1. Dependency reviews must tie to the actual artifact and version built or deployed.
2. Inspect direct, transitive, build-time, frontend, container, and OS dependencies.
3. Assess vulnerabilities by version, exploit preconditions, reachability, exposure, and authentication impact.
4. A secure library cannot compensate for faulty integration or configurations that bypass checks.
5. Lock files, SBOMs, checksums, and provenance answer different questions; no single tool replaces all others.
6. Supply chain risks can emerge through maintainers, registries, build plugins, CI actions, or artifacts.
7. Updates must include regression testing, artifact verification, and post-deployment monitoring.
8. Exceptions require owners, evidence, mitigations, and expiration dates.

A dependency review is complete when the team can point to which components are used, which risks affect authentication flows, what evidence supports each treatment decision, and how the updated artifact was verified.
