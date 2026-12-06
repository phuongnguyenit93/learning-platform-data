# Isolating Configuration Across Environments and Preventing Accidental Copying

A service typically runs across multiple environments such as development, test, staging, and production. Environments may share the same source code and artifacts, yet generally require distinct endpoints, resources, access permissions, load limits, and data. If configuration is accidentally copied between environments, a test application might write to a production database, a staging job might send real emails, or a production secret might leak into logs and source repositories.

Configuration isolation is an operational capability that must be proven before promoting a service to production. Teams must know which configuration belongs to which environment, who can change it, where values originate, how secrets are provisioned and rotated, and how the system prevents misusing resources or credentials. In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, these controls form part of ORR, safeguarding data and ensuring safe handovers.

The goal is for the same tested artifact to be deployed in a controlled manner across environments with the right configuration set and access permissions for each target. Configuration must be traceable, verifiable, and recoverable; secrets must be protected separately; copying operations must carry strict limits and explicit verification.

## 1. Distinguishing configuration, secrets, and artifacts

### 1.1. What is configuration?

Configuration comprises parameters determining how an application or infrastructure operates in an environment. Examples:

- Dependent API URLs, hostnames, ports, and database names.
- Queue, topic, bucket, namespace, or cloud resource names.
- Feature flags, timeouts, retry policies, batch sizes, and concurrency limits.
- Log levels, sampling rates, alert levels, and observability endpoints.
- Replica counts, CPU/memory requests and limits, autoscaling bounds.
- CORS policies, callback URLs, domains, locales, or timezones.

A value is not automatically non-sensitive just because it resides in a config file. For example, bucket names or internal hostnames are not authentication credentials, yet they can still reveal architecture and require restricted visibility under organizational policy.

### 1.2. What is a secret?

A secret is information capable of granting access, authenticating, signing, or decrypting, such as:

- Passwords, API keys, access tokens, refresh tokens, and client secrets.
- Private keys, certificate key pairs, or signing keys.
- Database credentials, broker credentials, and provider authentication details.
- Encryption keys, recovery keys, and backup credentials.
- Access tokens for CI/CD, registries, cloud accounts, or management systems.

Secrets must be stored in an appropriate secret management system with authorization, auditing, expiration, or rotation procedures. Never place secrets in source code, standard config files, container images, logs, public tickets, or handover documentation.

### 1.3. What is an artifact?

An artifact is a deployment package built from source code, such as a container image, binary, or package. A reliable release process typically builds an artifact once, identifies it by version or digest, tests it, and promotes that exact artifact across environments.

Do not rebuild a separate artifact for production just to embed production endpoints or secrets. Rebuilding can introduce untested differences. Environment configuration should be provided at deployment or runtime via managed mechanisms, while secrets are retrieved from secret stores or scoped identities.

### 1.4. Classify before storing

| Data type | Examples | Management approach |
|---|---|---|
| Standard configuration | Timeouts, feature flags, queue names | Config files or versioned, reviewed config service |
| Sensitive configuration | Internal hostnames, topology, restricted operational data | Access-controlled configuration store |
| Secrets | Passwords, tokens, private keys | Secret manager, vault, or secure credential provisioning |
| Artifacts | Images, packages, binaries | Artifact registry with versions, digests, and provenance |
| Business data | Orders, customer details, transactions | Data stores governed by classification, retention, and access controls |

Do not use the label "config" to lump all data types into one place. Proper classification guides appropriate storage, permissions, validation, and rotation.

## 2. Why separate configuration by environment?

### 2.1. Preventing accidental operations against production

A single configuration error can have severe consequences even when source code has not changed. For example, staging's `DATABASE_URL` pointing to the production database; a test task running data deletion against the live environment; or a production callback URL pointing to a staging endpoint.

Environment isolation reduces the likelihood that an action in one place affects another. Boundaries must be enforced across multiple layers: cloud accounts/projects, networks, databases, identities, secret stores, namespaces, pipelines, and approval gates. Merely renaming environment variables or adding a `-prod` suffix to resource names is insufficient for a safe boundary.

### 2.2. Protecting data and credentials

Production typically contains live data and high-privilege credentials. Copying configs or secrets into lower environments can turn a test account into an entry path to production. Using production data to debug in staging can leak personal data or business secrets through logs, snapshots, or shared accounts.

Each environment needs dedicated credentials and identities. Non-production environments may access production resources only for approved use cases with minimal scope, explicit expiration, and full auditing.

### 2.3. Keeping test results meaningful

Staging should closely match production in behavior-affecting traits such as runtime versions, schemas, protocols, network policies, and secret delivery. However, staging must use dedicated endpoints, data, and permissions. If staging accidentally shares a production database or queue, test runs can mutate live state and cease to be safe tests.

Configuration isolation lets teams test an artifact under representative conditions without mistakenly connecting to live systems. Any intentional differences in scale, quotas, or dependencies must be documented to assess the limits of test results.

## 3. Designing boundaries between environments

### 3.1. Environment naming and identifiers

Organizations should define standard environment names, such as `dev`, `test`, `staging`, `production`, and `dr`. Avoid mixing `prod`, `prd`, and `live` to refer to the same environment without explicit mapping rules.

Environment identifiers should remain consistent across:

- Cloud accounts, subscriptions, projects, or tenants.
- Networks, VPCs/VNets, subnets, and private DNS zones.
- Kubernetes clusters, namespaces, and service accounts.
- Databases, buckets, queues, topics, and caches.
- Secret paths, identity roles, and policies.
- Pipelines, approval gates, deployment records, and monitoring dashboards.

Resource names may embed the environment for readability, but protection decisions must rely on identities, policies, and infrastructure boundaries, not merely naming strings.

### 3.2. Separating accounts or projects when appropriate

In cloud environments, separate accounts/subscriptions/projects for production and non-production typically create stronger boundaries for IAM, quotas, billing, networking, and auditing. Some organizations use multiple projects in one account or multiple namespaces in one cluster; in such cases, evaluate whether permission boundaries and blast radius adequately match risk levels.

Shared resources such as DNS, identity providers, artifact registries, or observability platforms must have clear platform owners and authorization models. Record which services depend on shared platforms and how they behave if a shared platform experiences an outage.

### 3.3. Network and connectivity isolation

Production and non-production should have appropriate network boundaries. Control routes, firewalls, security groups, private endpoints, and DNS so test workloads cannot arbitrarily reach production databases or management endpoints.

Any cross-environment connection must document its purpose, source, destination, port/protocol, owner, expiration, and auditing. Avoid opening entire network ranges merely for debugging convenience. Use approved administrative access paths with strong authentication and logging.

### 3.4. Data and dependency isolation

Each environment should have dedicated databases, queues, buckets, caches, and integration endpoints. If a service depends on external providers, use sandbox/test tenants in test environments whenever available. If no sandbox exists, implement mocks or action limits to avoid triggering live transactions.

Do not share a production database with staging solely to match data. When representative data is needed, create an approved copy, mask or de-identify it, restrict access, encrypt it, and apply appropriate retention.

## 4. Managing configuration per environment

### 4.1. A structured configuration layout

Applications should have an explicit configuration schema: key names, data types, valid values, defaults, scope, and missing-value handling. Group configuration by function such as database, messaging, external APIs, observability, and feature flags.

Illustrative structure example:

```yaml
app:
  environment: <environment-name>
  feature_flags:
    new_checkout: false

http:
  connect_timeout: 2s
  read_timeout: 5s
  max_retries: 2

database:
  host: <environment-specific-host>
  port: 5432
  name: <environment-specific-database>
  credential_ref: <secret-manager-reference>

messaging:
  broker_endpoint: <environment-specific-endpoint>
  topic: <environment-specific-topic>

observability:
  metrics_namespace: <environment-specific-namespace>
  log_level: INFO
```

This is an example of configuration without credentials. `credential_ref` is only a reference to a secret provisioned via the environment's identity; never put passwords or tokens directly into YAML.

### 4.2. Separating shared and environment-specific configuration

Configuration can be organized into layers:

1. **Safe defaults:** shared values independent of environment that expose no sensitive data.
2. **Environment-specific configuration:** dedicated endpoints, resource names, feature flags, and bounds.
3. **Runtime configuration:** values supplied by the deployment platform or config service.
4. **Secret references:** reference identifiers pointing to the secret store, authorized per workload.

Avoid copying a full production file to create staging and tweaking a few lines. That method easily leaves behind production endpoints, secrets, or callbacks. Generate configurations from schemas and standard templates, then declare environment-specific overrides. Sensitive values must originate from the secret store, never inherited from another environment's files.

### 4.3. Defining precedence order

If an application receives configuration from multiple sources such as defaults, files, environment variables, config services, and command-line arguments, define an explicit precedence order. Record the winning source for critical keys or provide a mechanism to inspect resolved configuration with secrets masked.

Unclear precedence can cause operations teams to edit a file while the application continues using a stale environment variable. During investigations, verify the exact value loaded by the application, when it was loaded, and whether changes require a restart or reload.

### 4.4. Validating schemas and valid values

Before deployment, validate configuration against the schema:

- Required keys exist and match expected data types.
- Endpoints belong to the target environment and permitted domains.
- Ports, timeouts, retries, pool sizes, and concurrency fall within bounds.
- Feature flags are not enabled outside approved scopes.
- No unrecognized keys or deprecated settings remain.
- Secrets appear only as references or are injected by a secret provider.
- Values contain no unreplaced placeholders.

If configuration is missing or invalid, fail fast in the pipeline or at startup rather than falling back to unsafe defaults. For configurations affecting data or security, never silently fall back to production endpoints or shared credentials.

## 5. Safe secret management

### 5.1. Storing secrets in dedicated systems

Secrets should be stored in a secret manager or vault supporting workload authentication, access control, encryption, auditing, and rotation. Each environment needs its own path, namespace, or secret object. Never put secrets in Git, committed `.env` files, image layers, build arguments, logs, chats, or documentation.

`.env` files can be helpful for local development if excluded from version control, protected by file permissions, and populated with non-sensitive test values. Do not use them to store production secrets or share them over unprotected channels.

### 5.2. Using identity instead of long-lived credentials

When supported by the platform, prefer workload identity, managed identity, or short-lived token issuance. Workloads authenticate using environment-bound identities and receive scoped permissions. This reduces static access key distribution and enables centralized revocation.

If static credentials are unavoidable, maintain an owner, purpose, least-privilege scope, storage location, expiration, rotation schedule, and revocation procedure. Never share one credential across dev, staging, and production.

### 5.3. Authorizing by environment and workload

A staging service account should only read required staging secrets. It must not have permission to list or read production secrets. Production workloads should likewise receive only the secrets required for their function, rather than administrative access to the entire vault.

Apply least privilege, separate vault administrators from application deployers where appropriate, enable audit logging, and review permissions periodically. Break-glass access requires approval, short lifetimes, monitoring, and post-use recording.

### 5.4. Injecting secrets into runtime

Common approaches include:

- Application fetches secrets directly from the secret manager using workload identity.
- CSI driver or external secrets controller syncs secrets to workloads per policy.
- Deployment platform injects secrets into processes or protected volumes.

Choose the method suited to reload capability, rotation, auditing, and security boundaries. Avoid passing secrets via command-line arguments since they can appear in process lists or logs. Avoid writing secrets to unprotected temporary files.

### 5.5. Rotation and revocation

Rotation procedures must define how new credentials are generated, secret stores updated, workloads transitioned, connectivity verified, old credentials revoked, and switchover failures handled. For systems supporting overlap, old credentials can remain active briefly to prevent outages; overlap duration and permissions on old credentials must be bounded.

Certificates must also be tracked for expiration, issuers, SANs, private key locations, and renewal procedures. When secret compromise is suspected, prioritize revocation or rotation, investigate usage scope, inspect audits, and verify old credentials no longer work.

## 6. Preventing accidental copying across environments

### 6.1. Never use production config as a template for lower environments

A safe rule is that non-production configuration must be generated from standard templates and environment-specific values. Do not download a production config file and manually edit hostnames or credentials to build staging. Manual copying easily leaves behind production endpoints, buckets, queues, callback URLs, or feature flags.

When referencing production configuration for comparison, use access-controlled diff tools that mask secrets and return only permitted fields. Do not export full secrets or sensitive data to local workstations for comparison.

### 6.2. Endpoint allowlists and denylists

Pipelines can validate endpoints against environment allowlists. For example, staging config may only reference domains and resource IDs belonging to staging; production may only reference registered production resources. Denylists can block production domains or IPs in tests, though allowlists are typically easier to govern when resource catalogs are clear.

Checks should evaluate resolved hostnames, CNAMEs, private endpoints, and redirects. Checking only raw `https://...` strings can miss hostname aliases pointing to production.

### 6.3. Validating resource IDs and accounts/projects

Do not check resource names alone. Pipelines should cross-check accounts, subscriptions, projects, regions, tenants, database IDs, or cloud resource IDs against the target environment. A resource named `orders-staging` could still reside inside a production account or use a production role.

For Terraform or IaC, isolate state and apply permissions by environment. Never allow a staging pipeline to hold credentials capable of writing to production state or resources. Destroying or replacing critical resources requires separate approvals and policy guardrails.

### 6.4. Confirming environment at runtime

Applications may log environment name, build version, and config revision at startup, without logging secrets or sensitive values. Internal health/info endpoints can expose approved metadata to aid investigations. Do not expose such endpoints publicly if they reveal internal topology.

Before executing destructive or data-writing actions, require cross-checking environment ID, account ID, and resource labels. For critical administrative operations, require explicit environment confirmation and prominent warnings.

## 7. Configuration and artifact promotion workflow

### 7.1. Separating build, config, and deploy

Workflows should separate three activities:

1. **Build:** create the artifact from an identified commit, generating checksums/digests and provenance.
2. **Validate config:** check schema, policies, endpoints, resource IDs, and secret references for the target environment.
3. **Deploy/promote:** deploy the exact tested artifact alongside the target environment's configuration set and permissions.

Promoted artifacts should preserve the exact digest between staging and production. If artifact differences are required, run a fresh traceable build and test cycle instead of silently mutating artifacts during deployment.

### 7.2. Reviewing configuration changes

Every config change should state its purpose, owner, environment, secret-redacted before/after values, expected impact, validation method, and rollback plan. Changes affecting databases, DNS, networking, identities, or critical feature flags require domain-owner review.

Never put secret values in pull requests. For secret rotations, review references, policies, and procedures while entering actual secret values into the secret manager through protected channels.

### 7.3. Approval gates per environment

Development and test may deploy automatically within permission bounds. Staging may require integration checks and result verification. Production requires risk-appropriate approval gates, designated approvers, change records, and pre-deploy condition checks.

Approvals must bind to a specific artifact, commit, config revision, and environment. Do not reuse a blanket approval for a modified payload after contents have changed.

### 7.4. Configuration rollback

Configuration needs versioning or change history to identify previous states. However, rollback is not always safe: old values may reference retired endpoints, revoked secrets, or incompatible schemas.

Runbooks must identify which fields can roll back automatically, which require approval, how to verify restored values, and how to handle rotated secrets. For data or permission changes, rolling forward may be safer than reverting to old configurations.

## 8. Environment configuration examples

### 8.1. Illustrative comparison table

| Component | Development | Staging | Production |
|---|---|---|---|
| Cloud account/project | Dev account | Pre-prod account | Dedicated prod account |
| Database | Dev DB, synthetic data | Staging DB, synthetic/de-identified data | Production DB, live data |
| Message broker | Dev broker | Staging broker | Production broker |
| External API | Mock or sandbox | Provider sandbox | Production endpoint |
| Secrets | Dedicated test credentials | Dedicated staging credentials | Dedicated production secrets, least privilege |
| Network | Dev-restricted | Pre-prod isolated | Strict production policy, full audit |
| Logging | Controlled debug, no secrets | Near-production | Appropriate log levels, sensitive data protected |
| Approval | Automated per policy | Test gate | Change- and risk-based approval |

This table is a design illustration. Some systems add QA, performance, DR, or dedicated sandboxes. The goal is to illustrate boundaries and verification, not prescribe rigid environment names.

### 8.2. Illustrative Kubernetes configuration

Use ConfigMaps for non-secret configuration and Secrets or external secret providers for authentication credentials. Each namespace and service account must be authorized by environment.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api-config
  namespace: order-staging
data:
  APP_ENV: "staging"
  DATABASE_HOST: "orders-db.staging.internal"
  DATABASE_NAME: "orders_staging"
  MESSAGE_TOPIC: "orders-staging"
---
apiVersion: v1
kind: Secret
metadata:
  name: order-api-credentials
  namespace: order-staging
type: Opaque
stringData:
  # Illustrative value; real secrets must be provisioned via a secret manager.
  DATABASE_PASSWORD: "<injected-at-deploy-time>"
```

This example shows staging identifiers on namespaces and endpoints. In production, use dedicated namespaces and resources, dedicated secret references, dedicated service accounts, and policies blocking staging workloads from reading production secrets. Do not commit real secret values into manifests; in production, consider external secrets or CSI integration to fetch secrets directly from the secret store.

Before applying, verify context and namespace:

```bash
kubectl config current-context
kubectl config view --minify
kubectl get namespace
kubectl diff -f deployment.yaml
```

These commands only assist in verifying context and expected diffs; they do not replace approvals or policies. In pipelines, contexts and credentials must be configured explicitly per environment rather than relying on an engineer's default workstation context.

### 8.3. Illustrative Terraform structure by environment

An IaC layout can use shared modules and environment-specific variable files:

```text
infra/
  modules/
    order-api/
  environments/
    dev/
      main.tf
      values.tfvars
    staging/
      main.tf
      values.tfvars
    production/
      main.tf
      values.tfvars
```

Each environment needs its own state backend, identity, and apply permissions. Variable files should not contain secrets; use secret manager references or identity provisioning mechanisms. Never share production state with staging pipelines if doing so would let staging pipelines read or modify production resources.

## 9. Test data and safe copying

### 9.1. Do not copy production data arbitrarily

Database dumps, snapshots, object backups, and production logs can contain personal data, payment details, tokens, emails, or sensitive business records. Copying them as-is into staging expands access scope and retention beyond their original purpose.

Prefer synthetic data. When near-realistic data is needed, apply policy-approved masking or de-identification, evaluate re-identification risks, restrict access, encrypt in transit/at rest, and enforce deletion schedules. Do not treat renaming columns or masking a few fields as sufficient if individuals remain identifiable via attribute combinations.

### 9.2. Controlling backup and snapshot copies

Production backups must have dedicated access policies. Never copy snapshots into non-production accounts merely for debugging convenience without approval, data sanitization, and key controls. When copies are needed, use an approved de-identification pipeline tracking executor, destination, purpose, and deletion timestamp.

Ensure staging copies cannot write back to production or share keys/credentials holding production permissions. Afterward, delete temporary data per retention rules and retain deletion verification records.

### 9.3. Mocks and sandboxes for external integrations

In development/test, use mock servers or sandbox tenants to avoid initiating real payments, emails, SMS messages, or data mutations. Mocks should simulate critical failure modes such as timeouts, rate limits, duplicate callbacks, and authentication failures; mocking only happy paths misses operational risks.

Staging should use provider sandboxes if available. If calling live endpoints is unavoidable, require feature allowlists, dedicated test accounts, quotas, non-sensitive data, and explicit approval. Document which actions can trigger live side effects.

## 10. Automated checks and guardrails

### 10.1. Schema and placeholder checks

Pipelines should reject configurations containing leftover placeholders, missing required keys, wrong data types, or unpermitted values. Validate config files, environment variables, manifests, Helm values, and IaC plans.

### 10.2. Detecting secrets committed to repositories

Use secret scanning at pre-commit, pull request, and CI stages. When a secret is detected, do not merely remove the line in a newer commit: treat committed secrets as potentially compromised, rotate or revoke them, inspect history, and audit per incident response procedures. Never echo secret values in scanner outputs or unprotected tickets.

### 10.3. Policy-as-code

Policies can verify that:

- Staging workloads do not reference production accounts, databases, buckets, or hostnames.
- Non-production service accounts hold no production roles.
- Production secrets are accessible only by approved workloads.
- Resources carry valid environment and owner tags.
- Sensitive storage enforces encryption, retention, and appropriate access policies.
- Public endpoints or broad permissions require approved exceptions.
- Deployed artifacts match tested digests.

Policies must evaluate real identifiers like account IDs, resource IDs, roles, and network boundaries, not just resource names. Warning mode can help triage false positives initially before enforcing critical checks in blocking mode.

### 10.4. Checking drift and runtime configuration

Periodically compare desired state against actual state. When drift appears, determine whether it represents an approved change, an emergency mitigation, or uncontrolled configuration. Do not automatically overwrite a production change supporting active recovery before understanding its impact.

Resolved runtime configuration may be exported for investigation, provided secrets are masked and viewer permissions are restricted. Record config revision, artifact digest, and reload timestamps to correlate application behavior with configuration versions.

## 11. Safe configuration change workflow

1. **Create request:** state service, environment, reason, owner, and affected resources.
2. **Classify data:** identify whether the change affects standard config, sensitive config, secrets, or business data.
3. **Edit authoritative source:** update versioned files or config service; update secrets via the secret manager.
4. **Review:** check values, scope, endpoints, accounts, resource IDs, permissions, and impact.
5. **Validate:** run schema validation, secret scans, policy checks, and environment-specific diffs.
6. **Approve:** obtain risk-based approvals, especially for production and security/data changes.
7. **Deploy:** promote the identified artifact alongside the matching config revision; never manually copy production files to other environments.
8. **Verify:** confirm the application loaded the right config, connects to right endpoints, uses right secrets, and maintains stable metrics.
9. **Rollback or forward-fix:** execute per runbook and verify post-action state.
10. **Record:** log modifier, approver, revision, environment, outcome, and findings.

Secret changes may need separate workflows to avoid exposing values in reviews or logs. Permission changes must verify both newly granted access and revocation of old permissions.

## 12. Evidence for Operational Readiness Review

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Environment model | Account/project, network, namespace, and resource boundary diagrams | Trace a workload from its identity to target databases/queues |
| Configuration | Schemas, config repositories, versions, and precedence rules | Inspect resolved values in each environment with secrets masked |
| Secrets | Secret manager paths, IAM policies, audits, and rotation procedures | Verify workloads read only their environment's secrets; review rotation drills |
| Pipeline | Artifact digests, config revisions, validation, and approval records | Reconcile identical artifacts across staging and production promotion |
| Guardrails | Secret scans, policy-as-code, endpoint allowlists, environment checks | Test invalid config in test environments and confirm pipeline blocks it |
| Data | Data classification, masking procedures, retention, access logs | Confirm staging copies contain no unsanitized production data |
| Runtime | Deployment manifests, service accounts, config reloads, log masking | Verify workloads connect to intended endpoints without leaking secrets |
| Recovery | Config history, secret rotation/rollback runbooks, and owners | Practice config recovery without relying on revoked credentials |

Evidence must correspond to the exact service, environment, artifact, and timestamp. A screenshot of a config file is insufficient if you cannot prove which workload loaded it. Combine repositories, deployment records, runtime metadata, and test results.

## 13. Example: preventing staging from connecting to the production database

Suppose Order API runs in development, staging, and production. A recent change copied `application-production.yml` to create staging configuration. The author changed the database hostname but forgot to update `DATABASE_NAME` and the secret reference. Upon deploy, staging could use production credentials or hit the live database.

**Prevention:** staging configuration is generated from a shared template and staging-specific values. Database hostname, database ID, and secret reference all belong to staging. The staging service account holds read permissions only for staging secrets. Network policies block staging workloads from reaching the production database.

**Pipeline checks:** policy compares account ID, resolved DNS hostname, database resource ID, and secret path against the target environment. The pipeline rejects staging configs containing production endpoints or roles. Secret scanners inspect repositories and manifests for committed credentials.

**Runtime checks:** the application reports environment, artifact digest, and config revision in redacted startup logs. Health checks verify connectivity to the staging database and query a synthetic record. Connection strings and passwords are never logged.

**Response if discovered post-deploy:** halt rollout or shut down the staging workload, block network paths if needed, check whether production credentials were read or used, rotate secrets if compromise is possible, inspect audit and database logs, then deploy the corrected configuration. Document the incident and strengthen guardrails to prevent recurrence.

**ORR evidence:** retain negative policy test results, IAM checks, network rules, deployment metadata, audit logs, and response runbooks. Reviewers can confirm under controlled testing that staging cannot write to the production database.

## 14. Common mistakes

**Copying production files and editing a few values.** Leaves behind production endpoints, secret references, callbacks, or feature flags. Generate configs from standard templates and environment-specific values.

**Sharing secrets across environments.** Compromising one environment opens a path into production. Provision separate identities and secrets with least privilege and independent rotation.

**Putting secrets in images or build arguments.** Secrets persist in image layers, build logs, or caches. Fetch secrets at runtime from protected stores.

**Relying solely on resource names.** A name like `db-staging` does not prove the resource sits in the staging account. Check accounts, projects, resource IDs, networks, and identities.

**Using unsanitized production data in staging.** Expands the footprint of sensitive data. Use synthetic data or approved masking pipelines.

**Not checking runtime configuration.** Files in repositories may differ from values injected or overridden at runtime. Inspect resolved configs with secrets masked.

**Rolling back configuration without considering secret rotation.** Old credentials may have been revoked. Runbooks must separate config rollback from secret and permission recovery.

**Lacking automated guardrails.** Manual reviews easily miss endpoints or resource IDs. Combine schema validation, allowlists, policy-as-code, and runtime checks.

**Reusing one approval for different contents.** If artifacts or configs change post-approval, the prior approval is no longer valid. Bind approvals to specific revisions and environments.

## 15. Pre-production configuration isolation checklist

### Environments and boundaries

- [ ] Standard environment names and identifiers exist.
- [ ] Production and non-production have appropriate account/project, network, and identity boundaries.
- [ ] Databases, queues, buckets, and integration endpoints are separated per environment.
- [ ] Cross-environment connections have documented purposes, owners, scopes, and audits.
- [ ] Shared resources have clear owners and support models.

### Configuration and artifacts

- [ ] Schemas, valid values, and configuration precedence rules exist.
- [ ] Environment-specific configuration is versioned and reviewed.
- [ ] Artifacts are built once and promoted by verified digest.
- [ ] Pipelines validate endpoints, accounts, resource IDs, and placeholders.
- [ ] Runtime configuration is inspectable with secrets masked.
- [ ] Config rollback has documented procedures and compatibility checks.

### Secrets and data

- [ ] Secrets reside in a secret manager or equivalent protection mechanism.
- [ ] Each environment/workload has dedicated identities and least-privilege access.
- [ ] Rotation, revocation, auditing, and break-glass procedures exist.
- [ ] No secrets appear in Git, images, build logs, command lines, or documentation.
- [ ] Staging data is synthetic or sanitized per policy.
- [ ] Snapshots and backups are not arbitrarily copied to lower environments.

### Controls and evidence

- [ ] Secret scanning, schema validation, and policy-as-code are active.
- [ ] Desired/actual state reconciliation and drift checks exist.
- [ ] Approval gates bind to specific artifact/config revisions.
- [ ] Tests prove staging cannot access out-of-scope production resources.
- [ ] Dashboards, runbooks, and owners exist for configuration/secret failures.
- [ ] Open findings have owners, deadlines, and mitigations.

## 16. Maintaining configuration and secrets over the service lifecycle

Whenever adding environments, changing providers, swapping databases, migrating regions, adding workloads, or updating permissions, the service owner must review related configurations and secrets. Every change must update the authoritative source and re-verify boundaries. Secrets must rotate per policy and upon suspected exposure; unnecessary permissions must be revoked.

Periodically audit unused secrets, expiring credentials, overly broad roles, stale endpoints, config drift, and cross-environment resources. Automation can detect issues and file tasks for owners, while production revocations or modifications require impact-appropriate workflows.

Service profiles should link to config repositories, secret manager paths, owners, pipelines, policies, dashboards, and runbooks without revealing secret values. When handover recipients can tell which configuration belongs to which environment, how secrets are fetched under proper permissions, and how to verify applications connect to the right resources, teams have a solid foundation for safe operations and incident handling.

Configuration isolation is not a one-time file renaming exercise. It is a combination of technical boundaries, governance rules, automated checks, approvals, and operational evidence. When these layers work together, the same artifact can move consistently across environments without dragging along another environment's data or access permissions.
