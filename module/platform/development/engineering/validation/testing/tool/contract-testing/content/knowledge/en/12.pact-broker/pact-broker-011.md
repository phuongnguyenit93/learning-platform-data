# Access Authentication and Authorization for Publishing, Reading, and Administration

Pact Broker typically sits at the center of multiple development teams: consumers publish Pacts, providers download Pacts needing support and submit verification results, CI/CD queries deployability, while the platform team manages the server and access rules. Therefore, **an authorization flaw in the Broker does not merely expose contract contents**; it can also allow an actor to write fraudulent verification or deployment data, causing the system to make release decisions based on untrustworthy evidence.

For example, `order-service` uses Pact to protect communication with `catalog-service`. If a token intended only for **reading contracts** can also **publish provider verification results**, an unauthorized job could falsely record that a new catalog build was verified. If a Pact-publishing account has permission to edit admin settings or webhooks, the security boundary between application teams and platform operations also breaks down.

This lesson focuses on **access authentication and authorization for publishing, reading, and administration** in Pact Broker, grounded in Java/Spring practice with Pact JVM, Pact Broker, and CI/CD. The permission examples below are **policy design models**; actual role names, token scopes, and granular authorization support depend on the **product, version, and deployment type** (self-managed Broker, managed hosted service, or gateway/proxy mechanisms). Do not treat illustrative role tables as built-in roles present in every Pact Broker.

## 1. Pact Broker Is a Source of Compatibility Evidence, Not Just a File Store

A typical contract testing workflow proceeds as follows:

1. `order-service` (consumer) runs Pact consumer tests and generates a Pact for provider `catalog-service`.
2. Consumer CI publishes the Pact under a specific **consumer version**.
3. `catalog-service` (provider) retrieves relevant Pacts and verifies the real implementation.
4. Provider CI publishes the **verification result** under a specific **provider version**.
5. Release CI asks the Broker whether an application version can deploy to the target environment.
6. After successful deployment, the pipeline records a **deployment record** for the version actually running.

```mermaid
flowchart LR
    CC["Consumer CI"] -->|"Publish Pact"| PB[("Pact Broker")]
    PC["Provider CI"] -->|"Read Pact"| PB
    PC -->|"Publish verification"| PB
    RC["Release CI"] -->|"can-i-deploy"| PB
    RC -->|"Record deployment"| PB
    OP["Platform admin"] -->|"Manage config / permissions"| PB
```

Key point: **each arrow is an action with a distinct privilege level**. There is no reason for a consumer CI token to automatically hold permission to administer the Broker or record production deployments.

To make compatibility decisions, the Broker needs real, accurate, and properly sourced data. Thus, securing the Broker means both protecting data confidentiality and protecting **evidence integrity**.

## 2. Three Concepts That Must Be Separated: Authentication, Authorization, and Auditing

### 2.1. Authentication — Verifying Identity

Authentication (*AuthN*) answers: **"Who or which workload sent this request?"**

Examples:

- A developer opens the Broker web UI using a company-authorized account.
- Job `order-service-consumer-ci` uses a dedicated credential to publish Pacts.
- Job `catalog-service-provider-ci` uses a different credential to read Pacts and submit verification results.
- The release pipeline uses another identity to query deployability and record deployments.

Identities may be verified via HTTP Basic, bearer tokens, SSO/gateway, or other mechanisms depending on deployment. **Holding valid credentials does not automatically grant every permission.**

### 2.2. Authorization — Governing Permitted Operations

Authorization (*AuthZ*) answers: **"What can this identity do, on which resources, and in what context?"**

Examples:

- Consumer CI may publish Pacts for `order-service`, but not publish verifications on behalf of `catalog-service`.
- Provider CI may read Pacts requiring verification and write results for `catalog-service`, but not manage tokens or webhooks.
- Developers only looking up the compatibility matrix do not need write permissions.
- Platform admins may alter access policies, yet critical admin operations should have auditing and approval controls.

**Knowing an endpoint's URL is never proof of access permission.** Enforcement must exist at the server, gateway, or identity provider layer, depending on the chosen architecture.

### 2.3. Auditing — Tracing Actions

Auditing answers: **"Who did what, when, from where, on which resource/version, and with what outcome?"**

For the Broker, actions worth tracing include:

- Publishing Pacts and updating consumer version links.
- Submitting provider verification results.
- Recording deployments or releases.
- Modifying credentials, permissions, or webhook configurations.
- Deleting/editing administrative resources if allowed by the system.

Built-in audit capabilities vary across deployment types. **Never assume every Pact Broker includes detailed, immutable, permanently stored audit logs out of the box.** You may need supplemental logs from reverse proxies, identity providers, CI, monitoring systems, and retention per organizational policy.

## 3. Classifying Permissions by Action Rather Than Creating One "All-Powerful" Role

To design policies, start from the **actions that must be granted**:

| Action group | Examples | Security purpose |
|---|---|---|
| **Read contracts** | View/download Pacts, query versions, view verification results | Protect confidentiality of contract data |
| **Publish Pacts** | Publish new Pacts and consumer versions/branches | Protect provenance of consumer expectations |
| **Publish verifications** | Record PASS/FAIL for a provider version and Pact | Protect integrity of provider evidence |
| **Release management** | `can-i-deploy`, record deployments/releases | Protect data on coexisting running version sets |
| **Administration** | Configure identities, credentials, roles, webhooks, Broker settings | Prevent privilege escalation or unintended infra changes |

Distinction to note: `can-i-deploy` is usually a **read/evaluation query** over existing evidence; `record-deployment` or recording releases is a **write operation** affecting subsequent evaluations. Do not bundle them into one read permission just because both appear in release pipelines.

### A Reference Permission Matrix

| Workload identity | Read Pacts/results | Publish Pact | Publish verification | Record deployment | Administer |
|---|---|---|---|---|---|
| Read-only developer | Yes | No | No | No | No |
| `order-consumer-ci` | As needed by job | Yes, for order | No | No | No |
| `catalog-provider-ci` | Yes, for Pacts to verify | No | Yes, for catalog | No | No |
| Evaluation-only release gate | Yes | No | No | No | No |
| Deployment recorder | Minimal needed read | No | No | Yes, for assigned app/env | No |
| Platform administrator | Per duty | Per need | Per need | Per need | Yes, via admin channel |

**The table above expresses desired permissions, not a claim that every Broker can enforce "only write Pacts for order-service" via native config.** If a Broker deployment supports only coarser permissions, add compensating controls via gateways, separate instances, CI identities, workflow policies, or another verifiable mechanism. Never state in operational docs that a restriction is enforced when it is only a design goal.

### Principle of Least Privilege

**Least privilege** means a workload receives only the operations it genuinely needs, within the narrowest timeframe and scope the system supports.

For example, consumer CI publishing Pacts:

- Needs Broker connectivity and appropriate publish permission.
- Does not need permission to delete other Pacts or edit webhooks.
- Does not need admin-level credentials.
- Does not need to share secrets with providers or production pipelines.

Overly broad permissions do not improve test accuracy; they only amplify blast radius when a pipeline or secret is compromised.

## 4. Permission Granularity Can Differ Between Self-Hosted Pact Broker and Managed Services

Before designing authorization, determine **where the Broker runs** and **who serves as the source of truth for identities/roles**.

### 4.1. Self-Hosted Broker

With a self-hosted Pact Broker, a system may use authentication mechanisms supported by its deployed version or place the Broker behind a reverse proxy/API gateway. Authorization may be enforced partly in the Broker and partly in the front layer, depending on product/version/config.

Design checks:

- Does the Broker support Basic auth, bearer tokens, or other methods in this specific version?
- If a proxy authenticates upfront, is direct access bypassing the proxy blocked?
- Does the proxy enforce **authorization**, or only validate tokens?
- Are read/write/admin endpoints protected uniformly?
- Do API and web UI pass through the same control point?
- Do monitoring health checks require separate policy rules?
- Is there logging of who published results and who altered configuration?

**Never assume a "self-hosted Broker" always has per-pacticipant granular RBAC.** When native controls are insufficient, explicitly document that limitation in risk assessments.

### 4.2. Managed Broker Services

With managed services, vendors may offer different account/token types, organizations/teams, project permissions, or governance policies. Token scopes and role names **do not necessarily match self-hosted Brokers**.

Therefore, before writing names like `viewer`, `publisher`, or `admin` in runbooks, verify those are **actual roles of the service in use**, not internal team labels. If the service supports dedicated CI tokens or read-only tokens, issue the right token type; otherwise design alternatives within supported limits.

### 4.3. Do Not Rely on a Proxy if Bypass Paths Exist

A dangerous configuration:

```mermaid
flowchart LR
    CI["CI client"] --> GW["Gateway with auth"]
    GW --> B[("Pact Broker")]
    X["Internal client"] -.->|"Direct access"| B
```

If the Broker listens directly on an address reachable by clients outside the gateway, they can bypass gateway policies. When relying on a proxy layer for AuthN/AuthZ, ensure **backend network paths are restricted** and no admin endpoints are directly exposed.

## 5. Authentication Mechanisms: HTTP Basic, Bearer Tokens, and User Identities

### 5.1. HTTP Basic Authentication

In HTTP Basic, clients send account/password in the `Authorization` header encoded per HTTP Basic syntax. Basic **does not encrypt secrets semantically**; therefore always use TLS/HTTPS and protect the entire transport path.

Depending on Broker deployment, CI can load username/password from secret stores. **Illustrative** variable names:

```text
PACT_BROKER_BASE_URL=https://broker.example.internal
PACT_BROKER_USERNAME=<CI username>
PACT_BROKER_PASSWORD=<CI password from secret store>
```

Never put passwords into Git repositories, Pact files, or output logs. When configuring Basic authentication at a reverse proxy, ensure Broker APIs/CLIs actually consume those credentials as configured.

### 5.2. Bearer Tokens

With token mechanisms supported by the deployment, clients send headers of the form:

```http
Authorization: Bearer <access-token>
```

A token is a **secret equivalent to the permissions granted to its bearer**. Anyone holding a valid token can execute every action the server permits that token. Therefore:

- Issue tokens only to jobs needing them.
- Separate tokens for consumer publishing, provider verification, and administration.
- Keep tokens in a secret manager / CI credential store.
- Enforce expiration, rotation, and revocation policies.
- Never put tokens in URLs/query strings or logs.
- Protect tokens in transit with HTTPS.

Not every Pact Broker deployment issues or verifies bearer tokens identically. **A token issued by one system is not automatically accepted by another Broker.** Verify actual authentication methods.

### 5.3. Human User Access and Service Accounts Should Be Separated

A developer viewing Pacts in a browser can use personal login/SSO. A CI runner should use a separately managed **service identity**.

Benefits:

- Revoking an offboarded employee's access does not break CI.
- CI tokens have dedicated scopes, lifecycles, and auditing.
- Each job is accurately identified when writing Pacts or verifications.
- Personal developer passwords never enter automation.

Never configure one long-lived shared admin token for all humans and pipelines just to "keep setup simple."

## 6. Read Permission: Lower Write Risk Yet Not Always Harmless

Reading Pacts is typically needed for:

- Provider CI downloading contracts to verify.
- Release CI querying the matrix and `can-i-deploy` outcomes.
- Developers inspecting version history and mismatches.
- Integrated quality reporting tools.

Pact content usually consists of **request/response examples or message metadata**, which can inadvertently hold sensitive info if test authors put real data in fixtures:

```json
{
  "customerId": "C-08",
  "email": "sample.user@example.test",
  "paymentToken": "dummy-value-not-real"
}
```

Even when values are fake, Pacts can reveal API structure, endpoint names, auth headers, or internal fields. Therefore:

1. Use synthetic data, never real PII or secrets in Pact examples.
2. Restrict read access per business need and Broker capabilities.
3. Never expose a Broker holding internal contracts publicly without clear justification.
4. Consider classifying Pact info similarly to internal API documentation.
5. When debugging, avoid posting raw Pacts containing potentially sensitive data to public forums.

**Read-only permission** must be verified with a **denied write operation**, not just a successful read. If a token labeled "read-only" still publishes Pacts in testing, permission config violates policy.

### Does "Read" Always Mean "GET"?

An API may expose query endpoints using other HTTP methods or operations causing side effects. Do not define read access **simply by allowing all GETs and blocking all POSTs** without reviewing the actual API. Permissions must align with **operation semantics and supported routes**, checking any "read" endpoints that trigger notable processing/reporting.

## 7. Pact Publish Permission: Who Can Introduce "New Expectations" Into the Broker?

In consumer-driven contract testing, **consumer tests** describe the data the consumer actually needs. Consumer CI publishes Pacts under the consumer's name and version, e.g., `order-service@o-102`.

```mermaid
sequenceDiagram
    participant CI as order-service consumer CI
    participant AUTH as AuthN / AuthZ
    participant B as Pact Broker
    CI->>AUTH: Consumer CI credentials
    AUTH-->>CI: Validate publish permission
    CI->>B: Publish Pact + consumer version/branch
    B-->>CI: Publication result
```

Example environment variables for Pact Broker CLI:

```text
PACT_BROKER_BASE_URL=https://broker.example.internal
PACT_BROKER_TOKEN=<secret provided by CI>
```

Illustrative pipeline command:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch main
```

The command assumes Pact Broker CLI has URL and credentials configured via environment variables or another mechanism supported by the CLI version. `./build/pacts` must contain Pacts generated by consumer tests from the build corresponding to `o-102`. Never embed tokens on the command line or in source files.

### Why Must Publish Permission Be Protected?

An unauthorized actor able to publish Pacts could:

- Inject a fake contract on behalf of a consumer.
- Add bogus expectations causing provider verification to fail continuously and block CI.
- Publish versions lacking proper provenance, misleading teams about deployed consumer needs.
- Pollute Pact history with untrusted versions or branches.

Hence consumer CI should have:

- A dedicated identity for the Pact sources it owns.
- Build/test steps proving Pacts come from the consumer code under test.
- Immutable versions tied to commits/build artifacts.
- Publish permissions scoped to actual Broker capabilities.
- Controls on which branches/repositories may access publish secrets.

When a Broker mechanism does not support per-pacticipant publish restrictions, **never document that a token is app-restricted merely because it is named `order-ci-token`**. Add compensating controls in CI, gateways, or deployment architecture.

## 8. Verification Publish Permission: An Especially Sensitive Write Permission

A provider verification result is evidence that a provider version did or did not satisfy a Pact. Example:

```text
Consumer:        order-service@o-102
Pact provider:   catalog-service
Provider build:  catalog-service@c-202
Verification:    PASS
```

If an untrusted token can write a fake `PASS` or attach results to a different provider version, release pipelines can make deployment decisions on corrupted data. Thus **publishing verification results is not "read + harmless little write."**

### Proper Flow in Provider CI

1. `catalog-service` fetches Pacts needing support from the Broker.
2. JUnit Jupiter + Pact JVM run verification against the real provider implementation.
3. CI sets `pact.provider.version` to the version of the build just tested.
4. Verifier publishes results to the Broker if authorized and properly configured.
5. Pipeline verifies publication succeeded, not just green JUnit output.

Gradle Groovy DSL example:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_BASE_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def ciRun = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    // Only publish when full CI metadata is present.
    def publish = ciRun && brokerUrl && brokerToken && providerVersion
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

This illustrates common Pact JVM provider properties. Property names and credential handling depend on Pact JVM/Broker versions; apps using Basic auth or other schemes must pass matching properties. In real CI, **fail fast** when required credentials or versions are missing rather than silently disabling publish and marking the whole job successful.

### Provider Tests Must Use the Right Code and Version

In Java/Spring, provider verification typically looks like:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort int port;

    @BeforeEach
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an illustrative skeleton; imports, JUnit Jupiter/Pact JVM dependencies, provider state setup, and proper Broker wiring are required to run. **`@Provider("catalog-service")` identifies only the pacticipant name, not the provider version.** Result-publishing permissions are governed separately at the Broker and job credentials; having this annotation in Java code grants zero security authorization.

### Why Not Reuse Consumer CI's Token for Provider CI?

Because they produce two distinct kinds of evidence: **consumer expectations** and **provider fulfillment capability**. Separating identities isolates incidents. If consumer CI is compromised, it should have no easy path to forge provider verification results.

## 9. Matrix Read Permission and Deployment Write Permission Are Two Different Things

A release pipeline typically performs two steps:

- **Query compatibility** before deploy: `can-i-deploy`.
- **Record actual deployed state** after successful deploy: `record-deployment`.

Example:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

After the exact-version artifact has deployed successfully:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

These commands are illustrative, assuming Pact Broker CLI/Broker versions support environments workflows and CI supplies URL/auth. Version names must match published data and the actually deployed artifact.

**Why is `record-deployment` sensitive?** If an actor falsely records that `catalog@c-202` runs in production when `catalog@c-201` actually remains there, subsequent `can-i-deploy` queries evaluate against a **fake environment**. Therefore, deployment-write permission must belong strictly to the pipeline identity responsible for actual deployment.

Sensible permission separation:

- Pre-deploy check job: read/evaluation permission.
- Post-deploy confirmation job: deployment write permission for assigned apps/environments.
- Environment management job: does not automatically inherit Pact or verification publish rights unless needed.

Even if the Broker lacks per-environment granular scoping, restrict which humans/jobs can access deployment-recording credentials and add CI or gateway protections.

## 10. Admin Permissions: Changing "the Rules of the Game," Not Just Data

When operating Pact Broker, the platform team may need to manage:

- Authentication config and accounts/tokens.
- Access control policies.
- Webhooks, triggers, CI/CD integrations.
- Reverse proxy, TLS, network, logging, and backup settings.
- System configuration, version upgrades, retention/cleanup, or supported data management actions.

These actions carry broader impact than publishing a Pact. If a consumer CI token has webhook-admin rights, anyone holding that token could alter notification flows, probe other systems, or disrupt verification.

### Webhook Administration Requires Extra Care

Webhooks can trigger provider CI after a Pact is published. When adding/editing a webhook, admins should verify:

- Is the target URL permitted? Is there SSRF risk into restricted internal systems?
- Are secrets or tokens used inside the webhook? How are they stored and rotated?
- Can webhooks be redelivered? How do pipelines handle idempotency?
- Who is authorized to add/edit/delete webhooks?
- Do webhook logs expose sensitive headers or payloads?
- Are auditing and config rollback available when mistakes happen?

**Never grant broad admin permissions just to satisfy a tiny need like reading the compatibility matrix.**

### Break-Glass and Temporary Privilege Elevation

Occasionally emergency access is needed to restore the Broker or fix broken configs. Establish a **break-glass** process: separate privileged identity, controlled access scope, approval/logging per organizational policy, and revocation afterward. Never turn an admin token into a daily CI credential.

## 11. Safe Secret Configuration in CI/CD

### 11.1. Separate Identities per Pipeline

An organization may use independent credentials:

```text
order-consumer-publisher
catalog-provider-verifier
catalog-prod-deployment-recorder
broker-platform-admin
```

These are **design identity names**, not claims of built-in Pact Broker roles or token types. Permission enforcement depends on actual architecture.

Operational practices should ensure:

1. Every secret has a clear owner and purpose.
2. Secrets are never stored in repositories, Pact files, or Docker images.
3. Secrets are granted only to trusted jobs.
4. Secrets are never injected into pipelines executing untrusted code (e.g., unreviewed external pull requests) where the job could read them.
5. Logs, artifacts, reports, exceptions, and URLs never contain secrets.
6. Clear ownership exists for rotation, revocation, and incident response if exposed.

### 11.2. Avoid Putting Tokens Directly in Commands

An easy way to leak tokens:

```bash
# Do not do this:
pact-broker publish ./build/pacts --broker-token REAL_SECRET_HERE
```

Tokens on the command line can appear in pipeline logs, shell history, or process listings depending on the OS. Use secret stores and environment/config mechanisms supported by the CLI, and keep token-printing debug modes off. Input-describing example only:

```text
CI secret:   PACT_BROKER_TOKEN
CI variable: PACT_BROKER_BASE_URL
CI variable: PROVIDER_VERSION
```

If your CLI version does not support those exact variable names, configure per your CLI's documentation while ensuring credential passing never surfaces in logs.

### 11.3. Watch Out for Pull Requests and Untrusted Code

An often-overlooked risk: a Pact publish job triggers on a pull request and runs scripts from an externally controlled branch. If Broker secrets are injected into the job, malicious code in the branch could read and exfiltrate the token.

Countermeasures:

- Separate secret-less test jobs from publish jobs running only in trusted contexts.
- Inject credentials only after code/branch passes review per CI policy.
- Scope CI token permissions as narrowly as possible.
- Never use admin tokens to publish from pipelines executing arbitrary modified code.
- If the platform supports short-lived workload identities or per-job tokens, prefer revocable and traceable mechanisms.

Principle: **the source of a job's code directly impacts the safety of any secret granted to that job**.

## 12. HTTPS/TLS, Networking, and Gateway Layer

A sound role policy is useless if credentials leak in transit or the backend is reachable via unauthenticated paths.

### Recommended Connectivity Model

```mermaid
flowchart LR
    DEV["Developer / CI"] -->|"HTTPS"| GW["Gateway / Ingress"]
    GW -->|"Protected backend channel"| BR[("Pact Broker")]
    BR --> DB[("Broker database")]
    AT["Audit / monitoring"] -.-> GW
    AT -.-> BR
```

Checks:

- Clients reach the Broker via **HTTPS**; verify TLS certificates, never disabling TLS checks permanently.
- The Broker cannot be called directly bypassing the gateway if the gateway enforces AuthN/AuthZ.
- Credentials come from secret managers, never hardcoded.
- Broker database and backups have independent, non-public access controls.
- All required endpoints, including admin APIs and UI, follow consistent policies.
- Monitoring/health checks have isolated configs without opening admin privilege holes.
- Access logs suffice for investigation without storing plaintext Authorization headers.

**TLS protects transport; it does not replace authorization.** A client with a valid HTTPS connection can still be denied publish rights.

## 13. Distinguishing 401, 403, 404, and System Errors

When integrating Pact Broker, never treat every error as "wrong token."

| HTTP status / symptom | Common interpretation | Investigation direction |
|---|---|---|
| `401 Unauthorized` | Unauthenticated; credential missing/expired/unaccepted | Check auth mode, credential source, token expiry |
| `403 Forbidden` | Identity recognized yet lacks permission for the action | Check authorization/role/scope; never escalate to admin automatically |
| `404 Not Found` | Resource or route missing; some systems mask unauthorized resources | Check URL/endpoint/version/permissions without jumping to one guess |
| `429 Too Many Requests` | Rate-limited if service/gateway layer enforces quotas | Reduce frequency, retry with backoff per policy |
| `5xx` / timeout | Broker, database, gateway, network, or infra error | Check availability/telemetry; do not alter permissions blindly |
| TLS/certificate error | Invalid certificate, hostname, or trust chain | Fix TLS/trust store; do not skip verification |

This follows standard HTTP semantics; **a proxy/identity layer may return different codes depending on configuration**. If the Broker returns `401` when publishing verification while `can-i-deploy` works, the token may not have been forwarded to the *test JVM*, or the two jobs use tokens with different permissions.

### Secret-Safe Debugging Procedure

1. Identify which request failed: reading Pact, publishing Pact, publishing verification, or recording deployment.
2. Check URL, TLS, and client CLI/Pact JVM version.
3. Confirm the right credential is injected into the right job and JVM; **never print secret values**.
4. Inspect identity and permissions configured in Broker/gateway.
5. Test using a narrowly scoped test credential in a test environment.
6. Cross-check access/audit logs by request ID or timestamp if available.
7. After fixing, rerun the operation and verify the Broker recorded data under the exact version.

Never solve `403` by handing admin tokens to every pipeline. If an endpoint genuinely needs higher access, determine why and grant the **narrowest permission possible**.

## 14. When Permissions Lack Granularity: Practical Mitigations

Not every deployment supports native authorization per pacticipant, environment, or operation type. You may encounter credentials permitting more actions than a job truly needs.

Mitigations to consider per infrastructure capability:

| Solution | Benefit | Limits / caveats |
|---|---|---|
| Use native roles/scopes if product supports them | Policies enforced directly at service | Depends on edition/version |
| Place gateway with action-level authorization | Adds enforcement point before Broker | Must cover all routes/methods and block bypass; rules break easily if API changes |
| Separate Brokers/tenants by trust boundary | Isolates teams with differing requirements | Increases ops load, can fragment compatibility matrix |
| Separate pipeline identities and harden CI | Isolates secrets and job provenance | Creates no API boundary if backend still grants full rights to token |
| Add auditing/approvals for sensitive actions | Improves detection and change control | Does not replace preventive controls |
| Supply secrets only in trusted publish jobs | Reduces risk from untrusted PRs/branches | Requires proper CI rules and workflow protection |

**Distinguish "procedural restriction" from "server-enforced restriction."** For example, giving a token only to a specialized job reduces risk, yet if that token leaks and still carries Broker admin rights, the damage can be severe. Least privilege must be verified at the enforcement layer, not merely inferred from job names.

## 15. Testing Authorization With a Positive and Negative Matrix

Security config is trustworthy only when tested. In a test environment or test tenant, teams can execute checks using **dedicated test identities**, never real production credentials.

An expected matrix:

| Identity | Action | Expected result |
|---|---|---|
| Viewer | Read permitted Pact | Allow |
| Viewer | Publish new Pact | Deny |
| Viewer | Record deployment | Deny |
| Consumer publisher | Publish Pact for assigned consumer | Allow |
| Consumer publisher | Publish verification result for another provider | Deny if policy requires |
| Provider verifier | Fetch Pacts for verification | Allow |
| Provider verifier | Publish result for assigned provider | Allow |
| Provider verifier | Edit webhook / admin token | Deny |
| Deployment recorder | Record deployment per policy | Allow |
| Deployment recorder | Administer credentials | Deny |
| Broker admin | Manage valid configuration | Allow via admin channel |

Important: "deny" rows conditioned on app/environment scope are meaningful only when backend/gateway supports enforcing them. If unsupported, testing may uncover a **design gap** to document and address rather than treating it as passed.

### Four Minimum Test Criteria

1. **Positive test:** credential is permitted to perform its intended action.
2. **Negative test:** read-only credential cannot perform write actions.
3. **Cross-boundary test:** one app's credential cannot write another app's data if policy requires isolation.
4. **Revocation test:** once a credential is revoked, old requests lose access; note cache/token TTL and effective timing.

Never test dangerous admin actions like deleting data or altering production webhooks "just to see if it's blocked." Use safe test environments/resources or side-effect-free permission checks.

## 16. Protecting Release Evidence Integrity

A sound access policy clarifies **which trusted source produces each type of evidence**.

```mermaid
flowchart TD
    A["Consumer build + Pact tests"]
    B["Publish Pact via consumer CI identity"]
    C[("Pact Broker")]
    D["Provider build + Pact verification"]
    E["Publish result via provider CI identity"]
    F["Release gate: can-i-deploy"]
    G["Deploy verified artifact"]
    H["Record deployment via release identity"]

    A --> B --> C
    D --> E --> C
    C --> F --> G --> H --> C
```

Threats to prevent:

**Forged expectations:** an unauthorized actor publishes a new Pact under any consumer version. Countermeasure: restrict publish rights, harden CI sources, tie Pacts to valid builds.

**Forged provider results:** a job skips real verification yet publishes PASS. Countermeasure: separate credentials, harden verification jobs, tie results to build versions, track provenance.

**Forged environment state:** a pipeline records a new catalog build deployed while production still runs an old build. Countermeasure: let only verified-successful deploy jobs record deployments and reconcile against real deployment systems.

**Tampered controls:** a privileged user edits roles or webhooks to bypass pipelines. Countermeasure: separated governance, auditing, approvals, and privileged secret protection.

**Leaked integration docs:** overly broad read permissions or Pacts holding real data expose APIs/PII. Countermeasure: synthetic fixtures, data classification, read restrictions.

Pact Broker can compute very sound `can-i-deploy` answers from stored data, yet it **cannot prove on its own that an identity maps to the real commit/build if pipelines submit false metadata**. Security architecture must span both Broker and CI/CD.

## 17. Realistic Story: Two Teams, Three Pipelines, One Broker

Suppose a system has:

- `order-service`: HTTP consumer of catalog API.
- `catalog-service`: HTTP provider API.
- Pact Broker at `https://broker.example.internal`.
- Staging and production, with independent CI/CD.

### Step 1 — Order Consumer CI Publishes Pact

`order-service@o-102` requires field `priceMinor`. Consumer tests pass and output the Pact.

Consumer CI uses a **publish Pact** credential, not an admin token. The Pact is tagged with version `o-102` and appropriate branch. The Broker stores that consumer's requirements.

### Step 2 — Catalog Provider CI Fetches and Verifies

Provider CI holds **read Pact** and **publish verification result** credentials. It downloads Pact `o-102`, runs Pact JVM provider verification against `catalog-service@c-202`, and gets PASS.

Provider CI publishes the result under version `c-202`. This job has no reason to edit webhooks, create accounts, or record production deployments.

### Step 3 — Release CI Queries can-i-deploy

Catalog's release CI uses **read/compatibility-evaluation** permission to ask the Broker whether `c-202` fits consumer versions currently running in production.

If data indicates eligibility, the pipeline deploys artifact `c-202`. If results are missing or FAIL, the pipeline halts for investigation.

### Step 4 — Record Deployment After Success

Once deployment completes and systems confirm the live version, a job with **deployment write** permission submits the record to the Broker. Never place this credential inside developer PR jobs.

### Step 5 — Separate Administration

The platform team manages configs, tokens, TLS, and webhooks. To rotate provider CI's token, platform issues a new credential, updates the secret store, verifies job execution, and revokes the old credential; never alter Pacts to work around auth errors.

### Responsibility Matrix

| Flow | Identity | Core permissions | Evidence produced |
|---|---|---|---|
| Order consumer CI | Consumer publisher | Publish Pact | Pact + consumer version |
| Catalog provider CI | Provider verifier | Read Pact, publish verification | Result + provider version |
| Release gate | Read/evaluate identity | Query compatibility | Gate decision per Broker data |
| Deployment confirmation | Deployment recorder | Write deployment | Deployed version |
| Platform operations | Administrator | Manage auth/config | Config, auditing, credential lifecycle |

This represents a separation-of-duties goal, not a default list of built-in roles on every Broker product.

## 18. Changing Permissions Without Breaking CI/CD

A common operational scenario is rotating a token after a secret-exposure alert.

Recommended procedure:

1. Identify which workload owns the token, what it is allowed to do, and which jobs use it.
2. Assess impact scope if exposed: reading Pacts, publishing Pacts, verification, deployment, or admin.
3. Create a replacement credential with least privilege per product capabilities.
4. Update CI secret store **without committing secrets to repositories**.
5. Run permitted verification steps in an appropriate environment; confirm reading/publishing works cleanly.
6. Revoke the old token and verify requests using it are rejected.
7. Review logs/audits and unusual publications during the exposure window.
8. If metadata/results show signs of tampering, reconcile against build artifacts and run trusted verification before releasing.

If evidence shows a credential was exposed, never keep the old token active merely to "avoid interrupting pipelines"; coordinate incident response per security policy. Crucially, know the **exposed token's permissions** to determine whether Broker data requires re-evaluation.

## 19. Common Errors and Remediations

| Symptom | Possible cause | Remediation |
|---|---|---|
| Developer views Broker fine, CI publish gets `401` | CI lacks credential or wrong auth mode | Check secret injection, URL, client config |
| CI reads Pacts fine yet publish gets `403` | Has read right but lacks write right | Inspect policy/scope of CI identity |
| Provider verification PASSES yet Broker lacks result | Publishing disabled, token lacks write right, missing version | Check verifier config and result publish permissions |
| `can-i-deploy` works yet `record-deployment` denied | Read-only identity lacks write right | Use workload granted deployment-recording rights |
| Consumer CI token can edit webhooks | Overly broad rights or missing gateway enforcement | Narrow permissions; add compensating controls |
| Self-hosted Broker bypasses gateway | Public backend or unblocked internal path | Restrict network paths and protect backend |
| CI logs print bearer token | Printing env vars/curl debug, token on command line | Rotate secret, disable sensitive logging, use secret store |
| Verification results appear under wrong version | Missing CI metadata or using `latest` | Tie immutable versions to builds and artifacts |
| Revoked token still works briefly | Auth cache layer or token TTL | Check actual revocation mechanics and response steps |
| Viewer sees unrelated internal contracts | Overly broad read rights or no tenant isolation | Review actual scope support; consider separate tenants/instances |
| HTTP 404 when reading Pact | Wrong URL/version/selector, or hidden unauthorized resource | Check routes, metadata, and policies; avoid assuming one cause |
| Webhook fails after token rotation | Integration secret stale or permission revoked | Check webhook/CI identity and change history |

Never hastily "fix" every `401`/`403` with an admin token. That can make pipelines green quickly while destroying the access boundaries the system must protect.

## 20. Differences From Spring Cloud Contract

Pact Broker ties access permissions to the **workflow of sharing Pacts and verification results**. Spring Cloud Contract typically uses provider-maintained contract DSLs, generates tests/stubs, and publishes stub artifacts via artifact repositories.

| Criterion | Pact + Pact Broker | Typical Spring Cloud Contract |
|---|---|---|
| Party usually publishing needs | Consumer publishes Pact | Provider manages contract DSL |
| Contract storage | Pact Broker | Project repository / artifact storage |
| Provider verification | Pact JVM reads Pacts and sends results | Generated provider tests |
| Sharing with consumer | Pact mock / message consumer tests | Stub artifacts / Stub Runner |
| Permissions needing attention | Read Pact, publish Pact, publish verification, deployment, admin | Git/repo permissions, build/artifact publish, stub read |
| Compatibility gate | `can-i-deploy` over Broker data | CI policies based on tests/stub versions |

Never assume restricting Git/artifact repository access automatically secures Pact Broker, or vice versa. When using both tools, design credential and audit policies for each system holding corresponding evidence.

## 21. Design and Operations Checklist

Before letting Pact Broker gate release pipelines, verify:

- [ ] Identified which AuthN and AuthZ mechanisms the actual Broker deployment supports.
- [ ] Clearly separated authentication, authorization, and auditing.
- [ ] Human identities separated from CI service identities.
- [ ] Shared admin credentials never used across consumer/provider/release jobs.
- [ ] Pact read rights suffice for work without implicitly granting write rights.
- [ ] Pact publish rights granted only to trusted consumer jobs.
- [ ] Verification publish rights granted only to provider jobs running real checks.
- [ ] Deployment record rights granted only to pipelines responsible for deployment.
- [ ] Webhook, token, and policy admin rights isolated from routine application jobs.
- [ ] If the product lacks granular scoping, documented limits and added compensating controls.
- [ ] Broker reachable only via protected channels; no gateway-bypass paths exist.
- [ ] HTTPS/TLS verified properly without disabling certificate validation.
- [ ] CI secrets managed securely, absent from Pacts, code, or logs.
- [ ] Jobs running untrusted code cannot access publish/admin secrets.
- [ ] Test cases verify allowed reads and denied writes for read-only identities.
- [ ] Revocation/rotation procedures and exposure ownership exist.
- [ ] Pacts and verification results map to exact immutable consumer/provider versions.
- [ ] `can-i-deploy` relies on environment-accurate deployment records, not green JUnit alone.
- [ ] Appropriate logs/audits trace publish, deploy, and admin actions.
- [ ] Permissions are declared "enforced" only after verifying server/gateway behavior in practice.

## 22. Scenario Exercises

### Scenario A — Read-Only Token Still Publishes Pacts

A team creates a token named `readonly-order`. A developer tests downloading a Pact successfully and concludes the token is read-only. Later, a script unexpectedly publishes a new Pact using that same token.

**Question:** What was the mistake?

**Analysis:** Token names do not create policies. No negative test proved publishing was denied. Inspect actual AuthZ enforcement in the Broker/gateway; if scope cannot be restricted, treat it as broad access and add alternative controls/design.

### Scenario B — Consumer and Provider CI Share an Admin Token

One admin token is stored under secret `PACT_BROKER_TOKEN` in both repositories. Anyone able to modify workflows in either repository can make a job access the token.

**Question:** Main risk and remediation?

**Analysis:** No separation of duties; compromising one token enables forging Pacts, faking results, or altering configs. Use separate least-privilege service identities, protect trusted CI workflows, and rotate the misused admin token.

### Scenario C — 401 When Running Pact JUnit 5

Provider tests reach Pact Broker fine via CLI, yet JUnit provider verification receives `401` when fetching Pacts. Both run in the same pipeline.

**Question:** Can we conclude the Broker is down?

**Analysis:** Not yet. CLI and the Gradle test JVM may pass credentials via two different mechanisms. Check URL, auth mode, forwarding system properties (e.g., `pactbroker.auth.token`) into the test JVM, and the actual identity each client sends, without printing tokens in logs.

### Scenario D — Verification PASSED Yet Production Still Breaks

The release pipeline records `catalog@c-202` deployed to production before rollout finishes; production still runs `c-201`. The new consumer is permitted to deploy and fails.

**Question:** Is this a contract bug or a deployment-write permission issue?

**Analysis:** This is corrupted environment evidence. Deployment write rights must belong to pipelines recording only after verified deploy completion; release gates are trustworthy only when version/environment metadata is accurate. Pact matching does not inspect which build production servers actually run.

### Scenario E — Proxy Has Auth, Backend Remains Open

A team puts the Broker behind an SSO-enabled gateway, yet an internal backend URL remains directly reachable without authentication. Developers have internal network access.

**Question:** Does the gateway fully protect the Broker?

**Analysis:** No. A bypass path exists. Restrict backend access, lock down routes/ports, verify API and UI enter through the right entry point, and test negative access from unauthorized paths.

### Scenario F — 403 "Fixed" Using an Admin Token

A provider verification job only needs to publish verification results. It hits `403`, so the team swaps the secret for an admin token.

**Question:** Why is this fix dangerous?

**Analysis:** Excess privilege escalation; if the workflow is compromised, an admin token can impact far more than publishing results. Identify the exact missing permission and issue the matching credential type, or apply compensating controls if the Broker lacks narrower scopes.

### Scenario G — Token Exposed While All Tests Stay Green

A provider CI credential with result-publish rights prints in a public build log. Afterward, the Broker still reports Pact verification PASS.

**Question:** Should results continue to be trusted?

**Analysis:** Handle the credential exposure and evaluate provenance of results published during the risk window. Green tests do not prove Broker history was not tampered with. Revoke/rotate, review logs/audits, and rerun verification in a trusted environment as needed before continuing releases.

## Conclusion

**Authentication** tells who or which workload is accessing Pact Broker. **Authorization** restricts whether they may read Pacts, publish contracts, publish verification results, record deployments, or administer the system. **Auditing** supplies a trail to identify who changed data or policies and when.

In Java/Spring practice with Pact JVM, explicitly separate the identities of **consumer publisher**, **provider verifier**, **release/deployment pipeline**, and **platform administrator**. Use purpose-scoped credentials, manage secrets in CI, protect connections with HTTPS, and never assume every Pact Broker deployment shares identical RBAC or token scopes.

Only when these permissions are properly enforced and verified can Pact Broker serve as a **trustworthy compatibility evidence source** for Pact content, provider verifications, and deployment records. A green pipeline holds release value only when **contract content**, **result provenance**, and **evidence-writer permissions** are all trustworthy.
