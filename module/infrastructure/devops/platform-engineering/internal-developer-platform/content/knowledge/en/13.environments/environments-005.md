# Separating Data, Configuration, and Secrets Across Environments

A backend team can develop and test **orders-api** from the same source code, yet that service must never use the **production database**, **live payment keys**, or **write permissions to customer systems** when running in development or testing. At the same time, changing a database address or toggling a feature flag should not force developers to rebuild source code per environment. These seemingly simple requirements form the foundation of **separating data, configuration, and secrets across environments**.

Without boundaries, a test command can wipe real data; a pull request pipeline can read production tokens; or a deployment reported as “tested in staging” actually uses configurations completely different from production in behavior-defining respects. If separated too rigidly, developers end up maintaining duplicate codebases, redundant config files, and manual permission requests, slowing delivery.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is designed as an **internal product** enabling developers to self-create services, provision resources, and deploy via **golden paths**. The service catalog, software templates, self-service APIs, guardrails, CI/CD, operational observability, and support processes must coordinate so each environment receives **the right data, right configuration, right identity, and right permissions** without forcing application teams to rebuild every safeguard themselves.

Overarching principle:

> **Artifacts and deployment mechanisms can be shared, but data, access permissions, secrets, and integration behaviors across environments must not be shared by default. Any sharing requires an explicit purpose, boundary, and accountable owner.**

This lesson covers data, config, and secret models; separating dev/test/preproduction/production; self-service contract design; deployment, rotation, and cleanup flows; security tests; and measuring both safety and developer experience.

## 1. Why Separate Three Layers Instead of Just Creating Four Namespaces?

An **environment** is a logical context comprising purpose, owner, permissions, policies, resources, and lifecycle. Clusters, accounts, namespaces, or regions are merely execution locations mapped to that context. Creating namespaces named `staging` and `production` **does not prove** data, configuration, or identities are separated.

| Layer to separate | Contents | Example when boundary breaks |
| --- | --- | --- |
| **Data** | Business records, test fixtures, datasets, backups, queues, and object storage. | Integration tests write into the real orders database. |
| **Configuration** | Endpoints, resource profiles, timeouts, feature flags, logging levels, and policy references. | Preview points to the live payment gateway instead of sandbox. |
| **Secrets** | Tokens, passwords, private keys, API credentials, signing material. | CI build from an unreviewed PR reads production keys. |
| **Identity and permissions (identity/authorization)** | Permissions of developers, pipelines, and workloads accessing resources. | Staging role has write permission to a production bucket. |
| **Network paths (network/egress)** | Endpoints workloads are allowed to call. | Test service can reach the production database even though disallowed by contract. |

The three core layers must tie into **identity and networking**. If API keys differ yet both environments share an overly broad account, the new secret provides insufficient protection. Conversely, if databases are separate yet test code calls a real email-sending endpoint, the environment can still cause production side effects.

### Two goals to balance

1. **Safety and correctness:** reduce blast radius, prevent data/credential leaks, and stop test operations from affecting real users.
2. **Speed and reproducibility:** create environments and deploy via standard contracts, with declarative config, controlled test data, and zero manual secret copy-pasting.

Good environment separation makes **the safe option the easiest default**, rather than just writing a document telling developers to “be careful.”

## 2. Responsibility Map: Platform Mechanisms vs. Business Semantics

Platform teams and application teams usually collaborate, yet own different decisions.

| Decision / activity | Shared platform typically owns | Application/domain typically owns |
| --- | --- | --- |
| **Provisioning per-env databases** | Provisioning, networking, IAM, encryption, backup primitives, inventory. | Schemas, migrations, data, queries, business retention. |
| **Providing configuration** | Config storage/delivery mechanisms, validation, versioning, auditing, and rollback. | Business flag semantics, dependency choices, app-behavior timeouts. |
| **Issuing secrets** | Secret manager integration, workload identity, access enforcement, rotation primitives. | Which credentials are needed, how the app handles changes, required business scopes. |
| **Access control** | Authentication, identity boundaries, guardrails, and API/runtime auditing. | Authorization for end users, orders, and domain data. |
| **Test data** | Sandbox resources, seed/reset tooling, lifecycle, and isolation. | Fixtures, edge cases, representative data, migration logic, and correctness testing. |
| **Releases** | Templates, CI/CD, policy gates, immutable artifact promotion. | Domain testing, release selection, accepting business risk. |
| **Incidents** | Investigating secret injection, provisioning, network/runtimes, and policy enforcement. | Investigating code, schemas, domain-semantic misconfigs, and business data. |

**A shared domain service is not automatically an IDP capability.** For example, a payment sandbox may be owned by the payments domain team; the platform provides secure connectivity/credential paths. The principle is keeping **business decisions with the right domain owner** and repeatable technical mechanisms in the platform.

## 3. Environment Model Independent of Execution Location

A service can have multiple deployments and resource bindings:

~~~mermaid
flowchart TB
    CODE["Source commit / immutable artifact"]
    IDP["IDP deployment contract"]
    subgraph ENV["Logical environments"]
      DEV["development"]
      TEST["testing / PR preview"]
      PRE["preproduction"]
      PROD["production"]
    end
    DDATA["Synthetic / developer-owned data"]
    TDATA["Test fixtures / sandbox data"]
    PDATA["Release validation data"]
    RDATA["Production business data"]
    DCONF["Dev config + identity"]
    TCONF["Test config + identity"]
    PCONF["Preprod config + identity"]
    RCONF["Prod config + identity"]
    CODE --> IDP
    IDP --> DEV
    IDP --> TEST
    IDP --> PRE
    IDP --> PROD
    DEV --> DDATA
    TEST --> TDATA
    PRE --> PDATA
    PROD --> RDATA
    DEV --> DCONF
    TEST --> TCONF
    PRE --> PCONF
    PROD --> RCONF
~~~

This is a **conceptual model**: four environment classes do not require four clusters. Parts of a runtime can be shared with adequate IAM, network, and data isolation; production can span multiple regions and accounts. Physical placement decisions must rely on data, risk, SLOs, and compliance requirements.

### Relationships needed in the catalog and control plane

- **`serviceId`:** logical identifier of the application.
- **`environmentId`:** identifier of the logical instance/environment.
- **`deploymentId`/`artifactDigest`:** actual deployed version.
- **`configProfileRef`/`configVersion`:** versioned configuration and its source.
- **`dataResourceRefs`:** databases, buckets, queues, datasets, and consumers.
- **`workloadIdentityRef`/`secretRefs`:** scoped identities and credential references.
- **`ownerTeamId`/`policyProfileRef`:** accountable owner and active policy.
- **Observed status and timestamps:** provenance of runtime/assessment results.

Do not use an `ENV=production` variable inside a container as proof that production permissions, data, and networking are protected. **Environment classification must be determined and enforced at an authoritative layer.**

## 4. Defining Boundaries for dev, test, preprod, and prod

| Aspect | Development | Testing / preview | Preproduction | Production |
| --- | --- | --- | --- | --- |
| **Data purpose** | Debugging, development, simulation. | Repeatable tests and reviews. | Verify releases, migrations, and key integrations. | Serve real business operations. |
| **Default data source** | Synthetic or policy-permitted data. | Deterministic fixtures, generated datasets. | Safely processed representative datasets. | Authoritative real business sources. |
| **Configuration** | Debug-friendly, sandbox endpoints. | Test profile, mocks/sandboxes, TTL/quota. | Critical mechanisms aligned with production. | Live endpoints, SLO-based profile, controlled changes. |
| **Secrets** | Dev-scoped, potentially short-lived. | Test-only, carrying zero production privilege. | Preprod-specific secrets, audited. | Production secrets/workload identities tightly controlled. |
| **Developer access** | Self-service within sandbox. | CI/reviewers per policy, no production admin. | Task-restricted permissions. | Least privilege, risk-based change/approval authority. |
| **Network** | Block dangerous paths to production. | Restricted egress/ingress, per-PR/team isolation. | Isolate side effects from production. | Business/SLO-aligned network and data boundaries. |
| **Retention** | Short or recreatable. | Per test run/TTL, essential logs kept separately. | Per verification needs and data policy. | Per applicable laws/regulations/business rules. |
| **Lifecycle** | Ephemeral or shared. | Usually ephemeral, cleanup on PR/TTL. | Usually relatively stable. | Long-lived, dedicated decommissioning. |

**“Like production” does not mean using production secrets or real data.** Preprod should mirror mechanisms needing verification—runtime, IAM patterns, network policies, schema versions, deployment controls—while using **separate identities and credentials**, policy-compliant data, and sandbox endpoints when needed.

## 5. Threat Model: Paths Across Boundaries

Proper separation requires knowing what can cross from one environment to another.

| Threat | Failure scenario | Controls to examine |
| --- | --- | --- |
| **Writing to real data** | Unit/integration tests use a production connection string. | Network denial, separate IAM, endpoint allowlists, data policy. |
| **Secret leak via CI** | PR modifies build script to print tokens or exfiltrate. | Untrusted build isolation, no prod secret injection, scoped credentials. |
| **Misconfigured deploy** | Preprod calls the production payment endpoint. | Schema/config profile checks, integration target allowlists. |
| **Data leak in logs** | Request payloads/DB rows logged and shipped to broad viewers. | Data minimization, redaction, RBAC, retention. |
| **Secret leak in Git/IaC** | Credentials committed or written into state/outputs. | Secret scanning, references, state encryption, and read limits. |
| **Cross-tenant access** | Shared cluster or cache lacks team/tenant permission isolation. | Tenant-aware IAM, network, data partitioning, negative tests. |
| **Loss of rotation control** | Secret revoked, yet workload caches old credential. | Rotation/rollout plan, expiration, observed verification. |
| **Incomplete env cleanup** | Test databases, tokens, and snapshots remain after PR close. | TTLs, ownership inventory, revocation, deletion verification. |
| **Privilege escalation** | Dev pipeline has permission to create, edit, or delete prod resources. | Separation of duties, OIDC/workload identity, policy-as-code. |

**Namespaces or environment variables alone do not solve the threat model.** Inspect enforcement layers: can a test process reach the production database over the network; what can its token do; what data actually lands in logs/buckets?

### Useful rule of thumb

Evaluate data and permission paths along:

> **actor or workload identity → network path → resource/data scope → permitted actions → audit/evidence**.

If a path lacks a clear justification, deny it by default or require an authoritative exception.

## 6. Data: Classify Before Choosing How to Copy

Data separation decisions must start with **data classification and usage purpose**, not picking whichever export/import technique is easiest.

| Data group | Example | Default non-production handling |
| --- | --- | --- |
| **Synthetic** | Fake orders, customers, addresses not based on real people. | Suitable for most tests, resettable. |
| **Public/non-sensitive** | Permitted public data. | Usable per license and policy. |
| **Internal** | Non-public operational or internal info. | Use only when justified, authorized, and with proper retention. |
| **Confidential/restricted** | Customer data, financial records, trade secrets. | Never copy by default; requires review and controls. |
| **Security-sensitive** | Tokens, credentials, private keys, incident evidence. | Never use as ordinary test fixtures; store in dedicated systems. |
| **Derived/aggregated** | Production statistics. | Must assess ability to infer source data and usage scope. |

A dataset that looks “anonymized” may still allow **re-identification** via transaction timestamps, IDs, locations, rare attributes, or combining multiple fields. A “masked” label does not replace a privacy assessment.

### Ownership

The platform provides test data provisioning and control mechanisms, but **data owners/domain owners** must participate in deciding data sources, sensitivity, retention obligations, and criteria verifying data is used as intended. Security/privacy/compliance contribute policies within organizational scope.

## 7. Synthetic Data and Reproducible Fixtures

For most development and integration tests, the best data is **fake, structurally valid, and reproducible**.

A useful dataset should cover:

- **Happy paths:** order creation, simulated payment, status updates.
- **Edge cases:** zero quantity, large amounts, expired coupons, timeouts.
- **Relational consistency:** orders, order items, payment intents, and refunds linked validly.
- **Contract changes:** schema versions and consumer compatibility.
- **Negative scenarios:** cross-tenant access denied, invalid state transitions.
- **Test determinism:** seeds/versions making results reproducible.
- **Cleanup:** data and resources reset/deleted per lifecycle.

### Illustrative test data manifest

~~~yaml
# Example schema for an IDP, not a standard DB configuration.
apiVersion: platform.example.org/v1alpha1
kind: TestDatasetRequest
metadata:
  name: orders-integration-v3
spec:
  serviceId: orders-api
  environmentId: orders-pr-217
  profile: synthetic
  generator:
    name: orders-fixture-generator
    version: "3"
    seed: 21701
  schema:
    migrationTarget: "orders-schema-v18"
  safety:
    prohibitProductionConnections: true
    prohibitExternalSideEffects: true
  lifecycle:
    deleteWithEnvironment: true
~~~

With versioned fixtures, when a test fails developers can determine whether the failure came from **application code, schema migration, or changed test data**. Even fake data must avoid containing sensitive customer strings as “examples.”

### Reset does not mean arbitrary deletion

An integration test environment dedicated to one test run can be auto-reset. A UAT environment actively evaluated by multiple people may require **notifications, safe snapshots, or reset schedules**. The contract must state who can reset and which consumers are affected.

## 8. When Production-Derived Data Is Unavoidable

Sometimes bugs reproduce only with production data relationships or distributions; synthetic fixtures are insufficiently representative. This **does not create an automatic right to copy real data** into less-protected environments.

### Controlled evaluation workflow

1. **Prove the need:** which testing goal cannot be achieved with synthetic/representative data?
2. **Identify owners and permissions:** who owns the data, who approves, and who can view outputs?
3. **Classify:** personal data, sensitivity, data residency, and applicable regulations.
4. **Minimize data:** take only necessary fields, records, timeframes, and volume.
5. **Select safeguards:** synthetic generation, tokenization, masking, de-identification, or other fitting methods.
6. **Assess re-identification risk:** check rare attributes, cross-linking, and recoverability of real data.
7. **Isolate transfer path:** restricted accounts/networks/storage, encryption, auditing, zero secrets transferred.
8. **Lifespan and cleanup:** define TTLs for datasets, backups, snapshots, and access sessions.
9. **Verify:** audit processing outputs and real permissions before publishing the dataset for tests.

### Do not equate anonymization with masking

Masking can obscure display strings without removing all links to individuals. Pseudonymization/tokenization often retains risks or linkability to original data. Evaluate against data types and applicable legal/policy standards rather than treating a script replacing names with “User123” as enough.

### What if it cannot be done safely?

Change how you test: test in a tightly guarded production zone, use statistical data, build additional synthetic cases, or simulate bugs from sanitized logs. **Never lower data protection standards in exchange for a more convenient test environment.**

## 9. Isolating Databases, Queues, Buckets, and External Side Effects

A service typically holds state outside its primary database. Changing only the DB connection string is rarely sufficient.

| Component | Cross-environment risk | Appropriate design |
| --- | --- | --- |
| **Relational DB** | Tests write/delete prod records, migrations hit wrong env. | Separate DB/schema and identity per policy; check target pre-migration. |
| **Object storage** | Test files write to prod buckets or read real data. | Separate bucket/prefix + scoped IAM, environment-isolated policies. |
| **Queue/topic** | Test events trigger prod consumers or vice versa. | Separate topics/namespaces, credentials/consumer groups, controlled routing. |
| **Cache** | Test data overwrites prod keys; sessions mix. | Separate cache instances/key namespaces and ACLs; do not rely solely on prefixes. |
| **Search index** | Test/indexed data visible to real users. | Index/tenant isolation, dedicated permissions, deletion lifecycle. |
| **Email/SMS** | Sends fake messages to real customers. | Sink/sandbox endpoints, recipient allowlists, and side-effect guards. |
| **Payment** | Charges/refunds on live gateway. | Payment sandbox credentials, separate webhook endpoints, live-blocking policy. |
| **External partners** | Tests alter partner data or incur API charges. | Sandbox/contract mocks, restricted credentials, and rate/cost controls. |
| **Analytics** | Test events pollute production reports. | Separate sinks/streams/tenants and environment labels. |

### When resources must be shared

A broker or database server can be shared at the infrastructure level if **data, tenants, IAM, networking, and quotas** are isolated per policy. However, sharing increases blast radius and operational coupling. Environment owners may only delete **their own binding/data partition**, never a shared resource with other consumers.

### Verify egress paths, not just input config

A `paymentMode=sandbox` config can be ignored by code, or another URL hardcoded in a dependency. Thus, **runtime network/IAM controls and integration tests** are needed to verify test workloads cannot reach live endpoints outside allowlists.

## 10. What Is Configuration, and How Does It Differ from Secrets?

**Configuration** is the set of values controlling how an application behaves in a context. A **Secret** is a value requiring protection because exposing it can enable unauthorized access, authentication, or decryption.

| Example | Category | Reason |
| --- | --- | --- |
| `LOG_LEVEL=debug` | Non-secret config | Adjusts telemetry, carries no credentials itself. |
| `DB_HOST=orders-test-db.internal` | Config that may need access limits | Reveals endpoints; can expose topology, though not a password. |
| `FEATURE_NEW_CHECKOUT=false` | Application config | Controls business behavior, needs versioning/audit. |
| `TIMEOUT_MS=1500` | Technical/application config | Tunes operation, may need load testing. |
| `DB_PASSWORD` / `API_TOKEN` | Secret | Exposure permits access or actions. |
| `PRIVATE_SIGNING_KEY` | Highly sensitive secret | Exposure permits forging signatures/tokens. |
| `SECRET_REF=secret://...` | Reference | Contains no secret value; may still reveal metadata requiring control. |
| `KMS_KEY_ID` | Governed reference/metadata | Not a private key; exposing topology may still pose risk. |

Calling a value “config” in code **does not mean it is safe to commit to Git or logs**. Classify based on impact if disclosed and organizational policy.

### Three layers to separate

1. **Application artifact:** built code, immutable by digest.
2. **Non-secret configuration:** declared per service/environment, with schema, versioning, and review.
3. **Credentials/identity:** secrets or tokens issued from an authoritative system per environment/workload.

Mixing all three into a Docker image or a shared config file makes environments hard to separate, secrets hard to rotate, and deployments hard to trace.

## 11. Designing Configuration with Precedence-Ordered Profiles

An IDP should save developers from duplicating an entire file per environment when most values match. Use **base config + environment profile + service-specific overrides** with explicit rules.

Example (illustrative schema):

~~~yaml
serviceId: orders-api
configuration:
  base:
    httpPort: 8080
    requestTimeoutMs: 2000
    telemetryEnabled: true
  profiles:
    development:
      logLevel: debug
      paymentMode: sandbox
      replicas: 1
    testing:
      logLevel: debug
      paymentMode: mock
      replicas: 1
    preproduction:
      logLevel: info
      paymentMode: sandbox
      replicas: 2
    production:
      logLevel: info
      paymentMode: live
      replicas: 6
  secretReferences:
    development: secret://team-checkout/dev/orders-api
    testing: secret://team-checkout/test/orders-api
    preproduction: secret://team-checkout/preprod/orders-api
    production: secret://team-checkout/prod/orders-api
~~~

**This is not a manifest supported out of the box by any specific tool.** Values are illustrative. Production policies must not let users switch `paymentMode` to `live` from testing without authoritative checks. Secret references must have **workload identity** permissions verified at execution time.

### Precedence questions to settle

- Which values belong in **base**, and which are overridden per environment?
- Are team/region/tenant overrides supported, and in what order?
- Which keys **cannot be overridden** because they are global guardrails?
- Which value changes require a **rollout**, and which support hot reload?
- Are schemas, data types, allowed values, and cross-field constraints validated?
- When the config source is unreachable, do we use cached values, fail startup, or degrade gracefully?

A contract with unclear override order can cause the same repository to behave differently across CI, staging, and production without anyone able to explain why.

## 12. Versioned Configuration, Provenance, and Verification

A configuration change can cause incidents just as severe as a code change. Increasing a timeout, changing an API endpoint, or toggling a feature flag can alter load, cost, data flow, and behavior.

Bind each deployment to:

- **Artifact digest** and commit/build provenance.
- **Config version or hash** of non-secret configuration.
- **Active environment/profile/region**.
- **Secret reference/version** as safe metadata, without raw values.
- **Actor and policy decision** for significant changes.
- **Desired vs. observed config/deployment state** if the platform reconciles.

### Example deployment record

~~~json
{
  "serviceId": "orders-api",
  "environmentId": "orders-preprod",
  "artifactDigest": "sha256:example-digest-placeholder",
  "configuration": {
    "profile": "preproduction",
    "version": "cfg-42",
    "schemaVersion": "3"
  },
  "secretReferences": [
    {"ref": "secret://team-checkout/preprod/orders-api", "version": "v7"}
  ],
  "deploymentRunId": "deploy-2048",
  "status": "ready",
  "observedAt": "2026-12-01T09:30:00Z"
}
~~~

All IDs, digests, versions, and timestamps above are examples; the placeholder digest string **is not a valid real image system digest**. Never store raw secret values in manifests or deployment records.

### Drift and source of truth

If Git desires config A while runtime uses B, the catalog should display both **desired** and **observed** rather than silently declaring one right. Git/config service can be authoritative for intent; runtime/controller is authoritative for observed state. Reconciliation needs policies for handling direct edits and emergencies.

## 13. Promote the Same Artifact, Swap Config by Environment

A useful practice is to **build an immutable artifact**, test it, and then promote the same digest through appropriate environments; each environment provides its own configuration and secret references.

~~~mermaid
flowchart LR
    COMMIT["Code commit"]
    BUILD["Build, test, scan"]
    ART["Immutable artifact digest"]
    TEST["Testing + test config + identity"]
    PRE["Preprod + preprod config + identity"]
    GATE{"Policy / release gates"}
    PROD["Prod + prod config + identity"]
    OBS["Health / SLI / audit"]
    COMMIT --> BUILD --> ART
    ART --> TEST --> PRE --> GATE
    GATE -->|"allow"| PROD --> OBS
    GATE -->|"deny"| HOLD["Fix / review / exception"]
~~~

**Do not rebuild differently just to swap a database address or password** when the same artifact can read external config. Rebuilding per environment increases the risk that production runs something different from what passed preprod tests.

However, **same artifact does not mean identical behavior**: different configs, data, dependencies, and permissions can produce different outcomes. Critical environment variables, migrations, IAM, and side effects must still be verified at each meaningful gate.

### Meaningful preproduction parity

The goal is **parity in mechanisms needing verification**: runtime, authentication model, networking constraints, deployment strategy, schema migrations, observability. It does not require identical secrets, real customers, or full resource scale. If production performance testing is needed, create a dedicated load and capacity plan rather than assuming a small staging setup reflects everything.

## 14. Who Owns Feature Flags and Business Configuration?

Feature flags, discount limits, order processing priorities, and business retry behaviors normally belong to the **application/domain owner**. The platform can supply **storage, distribution, auditing, rollout, and rollback mechanisms**, yet should not dictate the semantics of every business flag.

| Case | Appropriate decision authority |
| --- | --- |
| Enabling a new checkout flow for a user cohort. | Application/product owner per release policy. |
| Restricting secret access and network paths to the live payment API. | Security/platform policy authority. |
| Creating a test config profile with a fake payment gateway. | Application chooses fitting dependency; platform enforces boundary. |
| Changing default logging/telemetry settings for workloads. | Platform provides standards; application configures within limits. |
| Enabling live mode in production. | Application/domain approves per release policy; IAM and network still constrain. |

**A business flag does not replace IAM.** Setting `paymentMode=sandbox` expresses intent, yet does not guarantee code cannot call the live endpoint. Controls at identity, network, and secret layers are required to block cross-environment paths.

## 15. Secrets: Storage, Issuance, and Consumption by Reference

A **secret manager** or sensitive-information management system is the right place to store and control credentials. The IDP should provide **secret references and workload identity bindings** instead of sending passwords via API responses, Git files, or catalogs.

A foundational design:

~~~mermaid
flowchart TB
    DEV["Developer / CI request"]
    API["IDP service / environment API"]
    POLICY["Identity + policy / admission"]
    WF["Provisioning / deployment"]
    ID["Scoped workload identity"]
    STORE["Secret manager / KMS"]
    WORK["Workload in environment"]
    RES["Environment-scoped DB / API"]
    DEV --> API --> POLICY --> WF
    WF --> ID
    ID --> STORE
    WF --> WORK
    WORK -->|"authenticated read if allowed"| STORE
    WORK -->|"permitted operations"| RES
~~~

Point to clarify: a secret manager **does not automatically prove the workload is secure**. If a workload identity can read production secrets, or PR code runs under that identity, secrets can still leak. IAM and runtime/network isolation must be configured and tested.

### Methods to deliver secrets to workloads

| Method | Strengths | Risks and considerations |
| --- | --- | --- |
| **Runtime fetch from secret manager** | Decouples secrets from artifacts, checks access at read time, supports rotation. | Depends on network/availability, caching, and retries. |
| **Mounted file/secret volume via proper controller** | Avoids baking secrets into images, supports refresh. | File permissions, logs, lifecycle, and refresh semantics need testing. |
| **Environment variable injection** | Easily supported by many frameworks. | Secrets can leak via process dumps, diagnostics, subprocesses, or logging; rotation often needs restart. |
| **Short-lived credentials / dynamic secrets** | Limits exposure window if leaked and supports revocation. | Requires renewal, expiry handling, and policy limits. |
| **Direct workload identity instead of passwords** | Reduces static secrets for supported services. | Must govern role mapping, scopes, and token lifetimes. |

No single mechanism fits all workloads. Prefer **workload-bound identities, least privilege, and short lifetimes**, ensuring credential-retrieval code never logs secrets into telemetry.

## 16. Identities Must Separate Actor, Pipeline, and Workload

A serious mistake is letting all environments share one admin service account and one set of secrets. In reality, there are at least three identity categories:

1. **Human actor:** developer, reviewer, or authorized user submitting an IDP request.
2. **Provisioning identity:** machine/controller executing resource provisioning per policy with bounded permissions.
3. **Workload identity:** application running in an environment, allowed only to reach authorized dependencies.

In CI/CD there are also **build identities** and **deploy identities**; do not assume both carry the same permissions.

### Illustrative permission matrix

| Actor/identity | Test DB | Preprod DB | Production DB | Prod secret | Create test env |
| --- | --- | --- | --- | --- | --- |
| Authorized team developer | Per policy, usually via team API/role. | Usually restricted. | No direct write by default. | Cannot read values unless permitted. | Can request via IDP. |
| Untrusted PR build runner | No automatic access. | No. | No. | No. | Cannot provision directly with admin token. |
| Test workload identity | Assigned DB only. | No. | No. | No. | No. |
| Preprod workload identity | Unnecessary unless defined. | Per service scope. | No. | No. | No. |
| Prod workload identity | No. | Unnecessary by default. | Service's own data/resources only. | Only workload-assigned secret references. | No. |
| Environment controller | Provision/delete within assigned scope. | Per dedicated policy. | Per defined workflow and permissions. | Does not read plaintext if task doesn't require it. | Manages per contract. |

**This matrix is not a ready-to-use enforcement policy.** High-risk environments or data may need stricter privileges and separation of duties. Verify **who can impersonate a workload identity**, who can edit service account annotations, and who can run pods under that identity.

### Negative permissions must be tested

Do not just verify a test workload connects to the test DB; verify it is **denied** when attempting to reach the production DB, prod secrets, and other teams' resources. These are **negative authorization tests**, catching boundaries defined on paper that remain unenforced.

## 17. Network Isolation Is a Complementary Layer of Defense

Separating secrets is insufficient if a test workload can still connect to a production service using an accidentally leaked credential. Separating databases is insufficient if a test service can push events onto a production queue.

Controls to consider:

- **Ingress:** which users and services can call an environment; do preview URLs require SSO?
- **Egress:** which networks and external APIs an environment may call; deny dangerous paths by default.
- **East-west traffic:** can teams, namespaces, accounts, or tenants call one another directly?
- **DNS and service discovery:** do not resolve production names to test targets via ambiguous config.
- **Cloud endpoints:** distinguish sandbox/live, regions/accounts, and IAM.
- **Runtime admission:** can workloads select `hostNetwork`, `privileged` mode, or alter firewall/network policies?
- **Shared gateways:** tag traffic with environment and tenant context to prevent bleed.

### Do not leave NetworkPolicy only on paper

In Kubernetes, NetworkPolicy can help restrict traffic provided the underlying network plugin supports enforcement. Having a NetworkPolicy object created **does not prove** all ingress/egress paths are blocked as intended. Test from real workloads and verify cluster/CNI enforcement plus cloud/private endpoints outside policy scope.

## 18. CI/CD, GitOps, and Untrusted PR Code

Pull requests can edit Dockerfiles, build scripts, test commands, or dependencies; these can execute arbitrary code. Therefore, **never expose production secrets to build/test environments running untrusted PR code**.

### Common leak paths

| Leak vector | Example | Mitigation |
| --- | --- | --- |
| **CI env variables** | Broadly privileged token present in job running PR code. | Do not inject into untrusted jobs; issue short-lived scoped tokens. |
| **Build logs** | Script prints command flags or process environment. | Mask/redact where possible; avoid passing secrets where unneeded. |
| **Container layers** | Copying credential files into image during build. | Use secrets only via secure build/runtime mechanisms without storing in layers. |
| **Artifacts/test reports** | Config files or logs containing keys. | Scanning, access control, and retention. |
| **IaC state/plan** | Secret values present in state/outputs. | Restrict access, encrypt, avoid outputting sensitive values, use references. |
| **GitOps manifests** | Secrets committed in plaintext to Git. | Never commit plaintext; use references/appropriate encryption workflows. |
| **PR comments/status** | Posting preview access tokens in public comments. | Return only permission-checked URLs; never publish credentials. |

### Separating trusted and untrusted workflows

~~~mermaid
flowchart LR
    PR["Untrusted PR code"]
    BUILD["Restricted build/test runtime"]
    ART["Scanned artifact + provenance"]
    REQ["Authenticated deployment request"]
    CTRL["Trusted IDP controller + policy"]
    TEST["Isolated testing workload"]
    PR --> BUILD --> ART
    ART --> REQ
    REQ --> CTRL --> TEST
    PR -. "No direct access to admin credentials" .-> CTRL
~~~

The build runner may only need permission to read source code/push artifacts as required. The provisioning/deployment controller has different permissions yet **never executes PR code in the same credential context**. For fork contributions, maintainer authorization or stronger sandbox isolation may be needed. Specific policies depend on SCM/CI and risk; the goal is preventing untrusted code from gaining administrative rights.

## 19. IaC and GitOps: Declaring Resources Without Embedding Secrets

Infrastructure as Code and GitOps reduce drift, yet “declared in Git” does not mean everything in a manifest is safe to share widely.

### Components that should be declared

- Service ID, environment ID, owner team, and resource plans.
- Desired deployment artifact digest and config references.
- Network, policy, and quota profiles within permitted scopes.
- Secret references or identity bindings, never plaintext values.
- Data fixture profiles and retention policies per environment.

### What must be controlled

1. **IaC state access:** state can contain sensitive attributes even when manifests omit raw passwords; require encryption, restricted read access, and auditing.
2. **Plan/diff output:** changes can expose values in logs/reviews; apply appropriate redaction/secret handling.
3. **Drift:** an admin altering network/IAM/config outside Git must be detected, compared, and handled per policy.
4. **Deletion:** destroying data-bearing resources requires verifying owner, dependencies, backups, and retention.
5. **Versioning:** policy/template updates can affect older services; contracts and migrations are needed.
6. **Segregation:** production apply permissions separated from CI test execution, even in shared repositories.

### Is secret encryption in Git enough?

Encrypting secrets before committing to Git can help when keys are tightly managed, yet you must still define **who can decrypt where**, which runners hold key access, how rotation works, and auditing. If an untrusted PR job can read the decryption key, encrypted data in Git creates no security boundary.

## 20. Self-Service Contracts Binding Data, Config, and Secret Policies

A self-service API can let developers select workload, environment, and plan while the platform resolves identity/network, data permissions, and secret injection per guardrails.

### Example deployment request in testing

~~~yaml
# Illustrative hypothetical contract, not a ready-made standard API.
apiVersion: platform.example.org/v1alpha1
kind: ServiceDeploymentRequest
metadata:
  name: orders-api-test
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environment:
    id: orders-pr-217
    class: testing
    profile: preview-small
  artifact:
    digestRef: "registry.example.org/orders-api@sha256:example"
  configuration:
    profile: testing
    version: cfg-test-17
  data:
    profile: synthetic-orders-v3
    databasePlan: ephemeral-small
  identity:
    workloadProfile: orders-test-restricted
  secrets:
    profileRef: secret://team-checkout/test/orders-api
  lifecycle:
    deleteWithEnvironment: true
~~~

Never accept passwords in the request. The backend must validate **owner, actor, source revision, artifact, environment class, target, data profile, `secretRef`, workload identity, quota, network, and TTL**. The digest notation is illustrative only, not a real runnable image hash.

### Distinguishing user inputs from authoritative values

| Declared item | Who can request? | Who validates/decides finally? |
| --- | --- | --- |
| Service/environment/profile | Authorized developer or automation. | Environment API, registry, and policy. |
| Data fixture set | Application owner selects from supported sets. | Data policy + resource provisioner. |
| Config version | Application/deployment owner requests. | Config service/CI policy verifies version and target. |
| `SecretRef` | May declare a valid reference. | IAM/secret manager verifies workload read permission. |
| Workload identity profile | User selects published capability. | Identity backend enforces actual scope. |
| Production live endpoint | Must not be an arbitrary string in preview. | Policy allowlist per environment and risk. |

From the developer's perspective, a golden path may only ask for a template and environment; underlying constraints are **automatically checked and explained upon denial**, rather than pushing authorization complexity onto users.

## 21. Provisioning and Deployment: Executing Against Readiness Conditions

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP API
    participant POL as IAM + policy engine
    participant WF as Provision/deploy workflow
    participant DATA as Data services
    participant SEC as Identity / secret manager
    participant RUN as Runtime
    participant CAT as Catalog / observability

    Dev->>API: Request test deployment + profiles
    API->>POL: Validate actor, env, artifact, data, network
    alt Policy denied
      POL-->>API: Deny + reason
      API-->>Dev: Rejection, remediation
    else Authorized
      POL-->>API: Allow
      API->>WF: Start run + request ID
      API-->>Dev: Accepted + status link
      WF->>DATA: Provision isolated test DB + fixtures
      DATA-->>WF: Resource ID + readiness
      WF->>SEC: Bind restricted identity + secret references
      SEC-->>WF: Binding/permission status
      WF->>RUN: Deploy immutable artifact + test config
      RUN-->>WF: Observed revision + readiness
      WF->>CAT: Publish env/owner/config version/source
      WF-->>API: Ready or Failed with conditions
      API-->>Dev: Result + logs + support link
    end
~~~

**Accepted does not mean Ready.** Verify the data service is usable, config schema matches, workload identity holds proper (not overly broad) permissions, network policy is enforced, artifact matches revision, and health checks pass.

### Example per-condition status

~~~json
{
  "requestId": "deploy-req-217",
  "environmentId": "orders-pr-217",
  "status": "provisioning",
  "conditions": [
    {"type": "DataIsolated", "status": "True"},
    {"type": "ConfigValidated", "status": "True"},
    {"type": "WorkloadIdentityBound", "status": "True"},
    {"type": "SecretReferenceAccessible", "status": "Unknown"},
    {"type": "DeploymentReady", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-12-01T09:45:00Z"
}
~~~

Values are illustrative. A controller must never log **secret values** when checking accessibility; checks only need outcomes and appropriate error codes, never copying credentials into logs.

## 22. Failure Modes and Recovery by Layer

Layer separation aids diagnosis, yet introduces distinct failure paths:

| Symptom | Possible cause | Appropriate response |
| --- | --- | --- |
| Application fails to connect to test DB | Wrong connection config, IAM mismatch, network block, DB not Ready. | Inspect config version, resource ID, denial logs; never switch to prod DB. |
| Secret unreadable | Wrong scope, identity unbound, secret expired, or provider error. | Fix mapping/permissions per contract, bounded retry; never log secret. |
| Preprod calls live payment | Wrong config profile or egress policy. | Block live path, isolate impact, investigate release and policy. |
| Staging deploy green yet test data wrong | Stale fixtures, incompatible migration, business logic bug. | Verify data version/schema, test suite, and ownership. |
| Rotation done yet app uses old token | Cached credentials, client connection pools, no reload. | Support dual-credential windows if suitable, rollout/reconnect, verify revocation. |
| Policy denies a secret reference | User/workload lacks scope permission. | Return reason code and access request path; do not auto-elevate. |
| CI prints plaintext token in logs | Runtime/build command or tool exposed it. | Revoke/rotate, restrict log access, investigate scope, improve prevention. |
| Environment cleaned up yet secret remains | Resource inventory/secret lifecycle unlinked. | Revoke access, reconcile secrets and resource IDs per policy. |

### Do not “fix” via dangerous shortcuts

If the testing DB lacks data, do not change `DB_HOST` to production. If a secret reference fails, do not paste passwords into chat. If CI lacks permissions, do not attach an admin role as a temporary unblock outside an exception process.

A good IDP turns failures into **diagnosable states with causes and remediation paths**, not secret coordination loops with the platform team.

## 23. Rotation, Revocation, and Credential Changes

Secrets have an **independent lifecycle** from both artifacts and single deployments. Rotation replaces old credentials with new ones to limit exposure windows if leaked or to satisfy policy.

### Stages to manage

1. **Issue/provision:** create credential in the right environment with minimal privileges.
2. **Distribute by identity:** authorized workloads read/receive needed credentials.
3. **Activate:** applications begin using the new version and connect cleanly.
4. **Verify:** confirm consumers have transitioned and no longer rely on the old version.
5. **Revoke old:** revoke previous credentials per timeframe/strategy.
6. **Audit and monitor:** track authentication errors, active versions, and anomalous alerts.

~~~mermaid
flowchart LR
    ISSUE["Issue new secret / identity grant"]
    VALID["Validate scope + access"]
    DIST["Deploy/reload consuming workloads"]
    CHECK{"Consumers healthy with new credential?"}
    REVOKE["Revoke old credential"]
    DONE["Audit + monitor"]
    HOLD["Mitigate, repair, controlled rollback if possible"]
    ISSUE --> VALID --> DIST --> CHECK
    CHECK -->|"Yes"| REVOKE --> DONE
    CHECK -->|"No"| HOLD
    HOLD -. "fix and reverify" .-> DIST
~~~

### Rotation is not always atomic

With providers supporting **two concurrent active credentials**, you can issue the new one, gradually shift consumers, and then revoke the old one. For some credentials or keys, downtime or another transition strategy may be required. **Do not auto-revoke old tokens before critical workloads can use the new ones**, unless a security incident forces emergency revocation.

### Secret compromise is a separate flow

When a secret leak is suspected:

- Isolate access, revoke/rotate based on priority.
- Identify affected workloads and integrations.
- Inspect logs/artifacts/CI outputs where the secret may have been copied.
- Execute incident response and preserve evidence per policy.
- Do not consider changing an environment variable sufficient if the old token remains unrevoked.

## 24. Cleaning Up Environments: Deleting Both Data and Permissions per Contract

Preview/test environments usually carry TTLs. Deleting a namespace while forgetting databases, backups, object storage, secrets, and IAM grants leaves lingering risks.

### Reference resource graph

~~~mermaid
flowchart TB
    ENV["orders-pr-217 environment"]
    NS["Workload / namespace"]
    DB["Dedicated synthetic DB"]
    BUCKET["Test object bucket"]
    ID["Workload identity / access grants"]
    SECRET["Test secret references"]
    DNS["Preview URL / ingress"]
    REPORT["Retained test report if authorized"]
    SHARED["Shared sandbox payment mock"]
    ENV -->|"owns/delete"| NS
    ENV -->|"owns/delete"| DB
    ENV -->|"owns/delete"| BUCKET
    ENV -->|"owns/revoke"| ID
    ENV -->|"owns/revoke reference"| SECRET
    ENV -->|"owns/remove"| DNS
    ENV -. "retention contract" .-> REPORT
    ENV -. "remove consumer binding only" .-> SHARED
~~~

### What cleanup must do

1. Verify owner, environment, policy, lease generation, and deletion reason.
2. Stop ingress/new side effects per procedure.
3. Halt appropriate workloads/jobs; protect data/evidence requiring retention.
4. Revoke workload identities, grants, test credentials, and related access sessions.
5. Delete test data/DBs/volumes/buckets/queues per ownership and retention.
6. Delete DNS, ingress, load balancers, compute, and resource bindings.
7. Check provider inventory: actual resources deleted or validly retained.
8. Reconcile quotas, cost attribution, and catalog status.

**Shared resources** must be handled by consumer relationships, never deleted when one preview expires. **Data retention** may require keeping selected evidence after compute stops; retained records need separate owners and lifespans.

### Retries and partial failures

If a cloud DB remains `Deleting` after the namespace is gone, the workflow must record `Deleting`/`CleanupFailed`/`Reconciling` with resource IDs and retry safely. Never transition to `Deleted` or release quota just because a command returned `Accepted`. Operations must be idempotent so duplicate PR-close webhooks do not delete a newly created environment.

## 25. Observability and Auditing Without Creating a New Secret Store

Logs, traces, metrics, crash dumps, snapshots, and request samples often accidentally become **cross-environment data-copy paths**. For instance, an application logs full request bodies containing customer info; the telemetry pipeline ships those records to a store with broader read access than the source database.

### Telemetry principles

- **Never log credentials, authorization headers, tokens, or private keys.**
- Limit or strip fields containing personal/payment data; apply tested redaction.
- Control metric labels/cardinality; never put secret IDs or sensitive info into labels.
- Separate access controls by team/environment/tenant on logs and traces.
- Define retention and deletion by data classification; never keep forever “for debugging.”
- When using debug logging in development, do not automatically widen data viewing permissions or turn it on in production.
- Use **request ID, `environmentId`, `serviceId`, `deploymentRunId`, `configVersion`, and `policyDecisionId`** to correlate events without storing plaintext secrets.
- For audits, log actor/action/result/source/time and resource references sufficient for investigation.

### What should the catalog show?

The service catalog can link to:

- Owner, repository, service/environment metadata.
- Deployment artifact, config version, and policy evaluation.
- Resource IDs, secret references (within authorized bounds), and owners.
- Health/alerts, logs, and runbooks respecting source permissions.

The catalog must not become a store of **secret values**, raw logs, or customer data. Summaries need provenance/freshness to avoid creating competing sources of truth.

## 26. Automated Testing of Boundaries Between Environments

A policy written in documentation is not enough. Both **positive tests** (valid access allowed) and **negative tests** (invalid access denied) are needed, with recorded outcomes and evidence.

| Test | Expected condition |
| --- | --- |
| Test workload connects to synthetic DB of the same environment. | **Allow** using exact identity. |
| Test workload attempts production DB endpoint. | **Deny**, at both IAM and network per profile. |
| Workload in team A reads team B's secret. | **Deny**, clear audit of actor and reason. |
| Untrusted PR build queries cloud production token. | **Lacks** that credential/privilege entirely. |
| Preview sends live payment/email outside sandbox. | **Blocked** with alerts on suspicious behavior. |
| Config version invalid schema or uses live endpoint in testing. | **Rejected pre-deploy** or at admission. |
| Test credential rotation. | Workload shifts to new version and old version is truly revoked. |
| Preview deletion. | DB, bucket, IAM, secret bindings, DNS, and quota reconciled. |
| Valid backups/retained evidence present. | Not wrongly deleted, explicit owner/retention. |
| Monitoring or secret provider temporarily unreachable. | Shows Unknown/Unavailable/Failed properly; never false “pass.” |
| Build artifact uses same digest in preprod and prod. | Digest traceable; config/secret references differ per policy. |

### An integration test scenario

1. Create `orders-pr-217` via self-service API with synthetic `dataProfile`.
2. Record identity and resource bindings; confirm workload reads the test DB.
3. Attempt to read prod secret using test identity; confirm denial.
4. Attempt to connect to prod DB/live payment endpoint; confirm blocked per policy.
5. Deploy same artifact digest with another permitted config version; confirm observed config matches.
6. Rotate test credential; confirm app reconnects and old version no longer works.
7. Close PR or hit TTL; confirm cleanup leaves no test DB/secrets/rights outside permitted inventory.

When tests fail, never use real production credentials inside tests to prove boundaries; use **canary/test-only targets** designed by security/platform to measure permission denials safely.

## 27. Managing Differences and Reducing Configuration Drift

Boundaries cannot hold if teams directly edit resources/configs without detection mechanisms. There are at least six types of drift:

| Drift | Example | Detection method |
| --- | --- | --- |
| **Configuration drift** | Production has a timeout differing from declared profile. | Config source vs. runtime observed values/hashes. |
| **Identity/permission drift** | Test workload granted extra prod permissions outside policy. | IAM/policy assessments and access graphs. |
| **Data drift** | Testing DB holds production-derived data outside conditions. | Dataset lineage, classification, and policy data checks. |
| **Secret lifecycle drift** | Old credentials unrevoked or secret points to wrong environment. | Secret manager inventory, version/access audits. |
| **Network drift** | Testing egress opened to live endpoints. | Policy evaluation and negative connectivity tests. |
| **Resource/cleanup drift** | Resources linger past TTL or lose owner mapping. | Environment registry ↔ cloud inventory reconciliation. |

Reconciliation should not **blindly delete or alter** resources containing critical data. For destructive or customer-impacting changes, appropriate decision policy/authority, change plans, and recovery paths are required.

### Authoritative source map

- **Config desired:** organization-designated repository/config service.
- **Secret values/versions:** secret manager or authoritative provider.
- **IAM actual permissions:** IAM provider and policy evaluator.
- **Data/resource existence:** cloud/database/storage provider, scoped IaC/state reconciler.
- **Deployment observed state:** runtime/deployment controller.
- **Catalog display:** aggregation/navigation hub, with source/timestamp.

Assign authority **attribute by attribute**, never assuming one system holds all truth.

## 28. Measuring Developer Experience and Guardrail Effectiveness

The goal is not merely passing a security checklist; developers need to provision environments and deploy **fast, clearly, debuggably, and with proper permissions**.

| Metric | Suggested definition | Meaning |
| --- | --- | --- |
| **Time to usable environment** | From valid request until DB, config, and identity are Ready. | Developer flow and provisioning speed. |
| **Self-service completion rate** | Rate of allowed requests completing without out-of-contract manual work. | Autonomy instead of ticket handoffs. |
| **Config validation failure rate** | Rate of deploys blocked by schema/profile/endpoint rules, by cause. | Template and guidance quality. |
| **Secret access failure rate** | Valid denials vs. credential provisioning/binding failures. | Distinguishes security from system outages. |
| **Cross-environment access violations** | Count of verified IAM/network/data breaches. | Risk detection; must investigate each case. |
| **Identity least-privilege coverage** | Rate of workloads using appropriate scope per assessment. | Reduces excess privileges; not measured by role count. |
| **Secret rotation effectiveness** | Rate of rotations completing with old revoked on time and healthy consumers. | Real credential lifecycle health. |
| **Data provenance coverage** | Rate of datasets with owner, classification, source, and retention metadata. | Avoids unattributed datasets. |
| **Config drift detection/repair time** | Time to detect and resolve drift by risk tier. | Deployment reliability. |
| **Ephemeral cleanup completeness** | Rate of environments cleaning up data, permissions, and resources. | Protects cost and attack surface. |
| **Developer satisfaction** | Ease of using profiles, clarity of errors, support responsiveness. | Combine telemetry and surveys. |

### Do not misread the metrics

A rise in **policy denials** could mean rules are enforced better or that the golden path is harder to use. Segment into **valid denials, misconfigurations, policy false positives, and backend errors**. Never “optimize” by dropping dangerous-action blocks just to get a higher green deploy rate.

Similarly, a service storing few secrets does not prove safety: what matters are **identity scope, rotation, visibility, and actual reachability**.

## 29. Risk-Tiered IDP Implementation Roadmap

To build safe self-service, pick one representative journey instead of redesigning every service at once.

### Phase 1 — Discover the current state

Pick a service that frequently creates dev/test environments. Document:

- Its data sources and every external system it calls.
- Where configs and secrets are currently stored; who can view/edit them.
- Network paths among dev/test/preprod/prod.
- Current permissions of CI build/deploy and workload identities.
- Past incidents of misconfiguration, lost permissions, secret leaks, and forgotten test data.

### Phase 2 — Design one golden path with clear boundaries

Choose a testing profile with **synthetic data**, **sandbox-only integrations**, **restricted workload identity**, **secret references**, and config schema. Publish input/output contracts, owners, TTLs, quotas, errors, and support.

### Phase 3 — Add enforcement points

Integrate IAM, data/resource provisioners, network policies, secret manager, and CI/CD. Run negative tests before opening self-service to more teams. For untrusted PR CI code, keep it out of trusted provisioning credential contexts.

### Phase 4 — Trial, measure, and refine

Developers self-create/deploy previews, reset fixtures, inspect logs, handle denied/missing secrets, and delete environments. Measure time to usable, errors, platform support inquiries, and control violations.

### Phase 5 — Controlled expansion

Add preprod/production profiles, managed data services, and new execution regions based on risk. Manage template/config versions, rotation, drift, incident response, and audited policy exceptions. Do not expand capabilities faster than support and verification capacity.

~~~mermaid
flowchart LR
    A["Inventory data, config, secrets, identities"]
    B["Define environment profiles and owners"]
    C["Implement IAM, network, data, and secret guardrails"]
    D["Golden path + API + CI/CD"]
    E["Negative tests + failure recovery"]
    F["Pilot developer journey"]
    G["Metrics, feedback, drift reconciliation"]
    A --> B --> C --> D --> E --> F --> G
    G -. "improve profiles" .-> B
~~~

## 30. Common Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Using one database for all environments.** | Tests can corrupt real data; cross-env migration failures. | Data isolation by environment/tenant, permissions, and policy. |
| **Copying the raw production database to staging.** | Data leaks, unclear compliance and retention. | Synthetic data or safely assessed and processed production-derived datasets. |
| **Using the same password/API key in dev and prod.** | Dev secret leak impacts production. | Dedicated identities/credentials, least privilege, rotation. |
| **Storing secrets in Git or Docker images.** | Leaks via repositories, image layers, artifacts. | Secret manager/runtime injection, scanning, and protecting state/logs. |
| **Injecting prod secrets into fork PR CI.** | Untrusted code reads high privileges. | Isolated untrusted builds, never inject secrets/privileged tokens. |
| **Treating a config flag as a security boundary.** | Code can still call live endpoints. | Egress/IAM controls and negative tests. |
| **Rebuilding images per environment just to change URLs.** | Production runs a different artifact than tested. | Promote immutable digests with external config. |
| **No precedence/versioning for config.** | Hard to tell which value wins and who changed it. | Schemas, profiles, source/version, and auditing. |
| **Secret manager with overly broad read permissions.** | Workloads read other environments' secrets. | Scoped identities, access policies, and verification. |
| **Logging all environment variables.** | Can expose credentials or topology. | Redaction and keeping secrets out of diagnostics. |
| **Letting devs alter IAM/NetworkPolicy for “quick testing.”** | Erodes boundaries and hinders auditing. | Policy-controlled exceptions, supported profiles. |
| **Treating preprod parity as copying everything from prod.** | Exposes real data and secrets, increases cost. | Targeted parity with separated data/identities. |
| **Deleting only the namespace when a PR closes.** | DBs, buckets, secrets, identities, backups remain. | Resource graph, TTLs, cleanup verification. |
| **Testing only permitted access paths.** | Misses cross-environment access holes. | Regular positive + negative tests. |
| **Catalog storing secrets or manual health.** | Creates sensitive stores / competing truth sources. | References, source/timestamps, permissions, and freshness. |
| **Fixing every error with an admin token.** | Expands blast radius, hides design flaws. | Error contracts, least privilege, runbooks, and time-bound exceptions. |

## 31. Case Study: orders-api Mixing Three Types of Information

A company has six backend teams. **`orders-api`** is deployed to development, testing, preproduction, and production. Current state:

- One config file holds `DB_HOST`, `DB_PASSWORD`, `PAYMENT_API_URL`, `FEATURE_NEW_CHECKOUT`, and logging level.
- Development and testing share a cloud account with production; one test runner has permission to access secrets across all three environments.
- On every deploy, CI rebuilds the image to change endpoints; sometimes dependency versions drift.
- Preproduction uses a copy of the production database with names masked, yet detailed timestamps, amounts, and postal/geo codes remain.
- Integration tests push events into a shared queue; production consumers pick up some test events.
- A fork PR can modify build scripts while CI still injects a token with repository write access.
- When a preview expires, the Kubernetes namespace is deleted while the bucket, DB snapshot, and workload identity remain.
- A developer fixed a secret access error by granting wildcard read to the test workload; all tests turned green again.

### Tasks

1. **Classification:** separate data, non-secret configuration, secret values, identity, and network access in the current state.
2. **Threat model:** list at least five paths through which tests could impact or leak production info.
3. **Environment design:** sketch service/environment/deployment/resource bindings, separating logical `environmentId` from cloud accounts/clusters.
4. **Data strategy:** replace copying the production database with synthetic datasets or a controlled production-derived data workflow; note re-identification risks.
5. **External side effects:** separate queues, payment endpoints, and email/SMS; verify tests have zero path to live.
6. **Config:** propose base + environment profiles, schema validation, versioning, and override order.
7. **Artifact promotion:** explain why building once and promoting the same digest reduces divergence; what environment-specific checks are still needed?
8. **Secrets:** design secret references, workload identities, rotation, and revocation per environment.
9. **CI security:** fix the fork PR workflow so untrusted code gets no privileged tokens and does not share the trusted controller.
10. **API contract:** design a request to provision database/config/secret bindings with clear policies, status, and reason codes.
11. **Negative tests:** specify tests proving test teams cannot read prod secrets, prod DB, or production queues.
12. **Cleanup:** describe reclaiming resources, IAM, snapshots, and verifying before releasing quota.
13. **Outcome measurement:** choose KPIs for self-service lead time, secret access failures, isolation violations, configuration drift, and cleanup completeness.

### A solution direction

Create environment profiles with clear data/identity/network boundaries, use synthetic datasets and sandbox integrations, distribute versioned per-environment configs, and promote the same artifact digest across stages. The backend/secret manager issues workload identities scoped by service/environment; CI runs untrusted PR code without privileged tokens. Policies block cross-environment resource/secret references; negative tests prove enforcement. The cleanup controller reconciles databases, buckets, identities, DNS, snapshots, and retention instead of just deleting namespaces.

**Key evaluation point:** the solution must distinguish **what is declared**, **what actually has access**, **what is observed at runtime**, and **who holds decision authority**. Putting `dev`/`test`/`prod` names into YAML does not prove safe isolation.

## 32. Implementation Checklist

### Data and dependencies

- [ ] Every environment has clear service ID, owner, data classification, and data source.
- [ ] Development/testing prioritize synthetic data and versioned deterministic fixtures.
- [ ] Production-derived datasets undergo classification, minimization, and proper controls.
- [ ] Tests never connect to live DBs, queues, payments, or email by default.
- [ ] Data retention, backups, and cleanup are defined separately from compute lifetime.

### Configuration and artifacts

- [ ] Non-secret config separated from secrets and immutable artifacts.
- [ ] Config schema, precedence, versioning, and authoritative sources published.
- [ ] Environments use supported profiles/overrides, with policies locking non-overridable keys.
- [ ] Artifact digests traced from build/test to deploy; no arbitrary rebuilds to swap config.
- [ ] Desired and observed deployment/config states can be reconciled.

### Secrets, permissions, and network

- [ ] Secrets managed via references/identities, never plaintext in Git, images, logs, or catalogs.
- [ ] Human, build, provisioning, and workload identities separated by role.
- [ ] Never inject production credentials into untrusted PR builds or preview workloads.
- [ ] IAM, network, tenant, and resource scopes enforced by backend/provider.
- [ ] Rotation/revocation tested including impact on consumers.
- [ ] Negative tests verify cross-environment access is denied.

### Operations and DX

- [ ] API/golden path includes status, Ready conditions, errors, and support channels.
- [ ] Catalog links only metadata, references, and evidence per permissions.
- [ ] Logs/traces/metrics apply sensitive data redaction and appropriate retention.
- [ ] Ephemeral cleanup covers data, secrets, IAM, cloud resources, and quotas.
- [ ] Owners, runbooks, drift reconciliation, and developer experience metrics are in place.

## 33. Takeaways

- **Separating environments means separating actual permissions and data flows**, not just creating four namespace names or changing an `ENV` variable.
- **Data, configuration, and secrets are three distinct layers.** Data belongs to domains and retention policies; config tunes behavior; secrets grant access and require lifecycle management.
- **Share code and immutable artifacts**, but **never share data, credentials, workload identities, or external side effects by default** across development, testing, preproduction, and production.
- **Versioned synthetic fixtures** are usually the best starting point for tests; production-derived data requires classification, minimization, safe processing, re-identification assessment, and retention.
- **Schema-validated, versioned config profiles** make releases reproducible. Business flags never replace IAM or network guardrails.
- **Secrets should flow through a secret manager/workload identity**, with least privilege, rotation, revocation, auditing, and no plaintext in Git/CI/images/logs.
- **Untrusted PR code must be separated from the trusted provisioning context**; never use privileged cloud tokens to build/test unreviewed contributions.
- **Test not only permitted paths; test forbidden paths** such as a test workload reaching prod DBs, prod secrets, or live payments.
- **Environment lifecycle includes cleaning up data and permissions**; deleting a namespace does not release databases, backups, IAM, or costs.
- **The IDP is an internal product:** contracts, golden paths, service catalog, guardrails, telemetry, and support must make the safe path easy to use and measurable.

**Self-review question:** If the same `orders-api` artifact is deployed to testing and production, yet testing needs fake data, a payment sandbox, and short-lived secrets while production uses real data and live payments, describe **how to define config profiles, issue identities/secrets, verify network/data isolation, promote the artifact, rotate, and clean up**. How do you prove testing **cannot** reach production resources rather than merely trusting that app config picked the right endpoint?
