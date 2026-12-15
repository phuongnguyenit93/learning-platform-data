# Test environment

## Learning objectives

After this lesson, you can:

- Distinguish development, test, QA, staging, UAT, performance, sandbox, and ephemeral environments.
- Inventory assets, owners, data, identities, network paths, cloud accounts, and dependencies for each environment.
- Identify trust boundaries across non-production, production, CI runners, developer workstations, and external services.
- Assess risks when test environments share production credentials, networks, cloud roles, or data.
- Design synthetic data, masking, and secure data copy management workflows.
- Protect secrets, service accounts, test users, certificates, API keys, and tokens per least privilege.
- Isolate networks, cloud accounts, storage, databases, queues, and endpoints of test environments.
- Control test code, dependencies, fixtures, test runners, ephemeral environments, and workflows from untrusted pull requests.
- Maintain necessary production parity without copying production privileges or data uncontrollably.
- Monitor, respond to incidents, and test environments within an approved scope.

## 1. What is a test environment?

A **test environment** is an environment provisioned to develop, verify, test, evaluate, or rehearse software before introducing changes into production. Environments may run on developer machines, shared servers, dedicated cloud accounts, Kubernetes clusters, containers, or ephemeral platforms spun up automatically per pull request.

Test environments typically include:
- Applications and APIs.
- Databases, caches, message brokers, and object storage.
- Identity providers, test users, and service accounts.
- Networks, DNS, ingress, load balancers, and firewalls.
- Secrets, certificates, tokens, and configurations.
- CI runners, test agents, and build artifacts.
- Mock servers, service virtualization, and external sandboxes.
- Logging, metrics, tracing, and test reports.
- Test data, fixtures, snapshots, and backups.
- IaC, deployment manifests, and automation.

A test environment may hold sensitive data, credentials authorized for real systems, or connectivity to production. Therefore, the "non-production" label does not automatically imply low risk.

## 2. Why is a test environment part of the attack surface?

Test environments typically experience frequent changes, broad user access, and numerous temporary components. Teams may enable debugging, open ports, share accounts, or relax controls for testing convenience. Those exceptions can create attack paths to data, cloud resources, or production.

A compromised test environment can become a pivot point if it:
- Reuses production passwords, tokens, or SSH keys.
- Has network routes to production databases, control planes, or management endpoints.
- Shares cloud accounts or overly broad IAM roles.
- Contains unmasked copies of production data.
- Has CI runners holding deployment or package publishing credentials.
- Has webhooks or integrations capable of invoking production services.
- Allows test artifacts or images to promote straight to production without provenance.
- Exposes debug endpoints, mock services, or test admin interfaces publicly.
- Shares credentials or caches across developer workstations and runners.

### 2.1. Assets to inventory

- Environments and deployment targets.
- Cloud accounts, subscriptions, projects, and regions.
- Clusters, namespaces, VMs, containers, and servers.
- Applications, APIs, databases, caches, queues, and storage.
- DNS, certificates, ingress, and network rules.
- Users, groups, service accounts, and workload identities.
- Secrets, tokens, keys, and test credentials.
- CI runners, build agents, test workers, and automation.
- Datasets, fixtures, snapshots, and data exports.
- Mocks, sandboxes, and external integrations.
- Artifacts, images, packages, and release candidates.
- Monitoring, logs, test reports, and backups.
- IaC, config repositories, and environment variables.

### 2.2. Minimum inventory

| Field | Content |
|---|---|
| Environment ID | Environment identifier |
| Type | Dev, test, QA, staging, UAT, performance, or ephemeral |
| Owner | Engineering team and accountable person |
| Purpose | Testing or development objective |
| Lifecycle | Creation time, expiry, and deletion workflow |
| Hosting | Cloud account, project, cluster, or data center |
| Network zone | Private, isolated, shared, or public |
| Application/version | Running services and artifacts |
| Data classification | Type of data used |
| Identity | Users, service accounts, and roles |
| Secrets | Provisioning source, scope, rotation, and owner |
| Dependencies | Databases, APIs, brokers, and external services |
| CI/CD | Pipelines, runners, and deployment permissions |
| Access policy | Authorized users and workloads |
| Monitoring | Logs, metrics, alerts, and audits |
| Evidence/review | Evidence, exceptions, and review date |

The inventory must capture relationships between test environments and production, pipelines, data sources, external services, and owners.

## 3. Environment types and trust levels

Not all non-production environments share the same purpose or risk.

| Type | Purpose | Control points |
|---|---|---|
| Development | Development and debugging | Local secrets, dependencies, and test data |
| Unit/integration test | Validate components and connectivity | Test fixtures, mocks, and runners |
| QA/system test | Verify cross-service functionality | Test identities, data isolation, and integrations |
| Staging/pre-production | Rehearse near production | Access, data, release candidates, and parity |
| UAT | Business user acceptance | Test accounts, data, and auditing |
| Performance/load test | Assess load and capacity | Load limits, data, and downstreams |
| Security test | Verify security controls | Scope, test credentials, and evidence |
| Sandbox | Experiment with tech or integrations | Quotas, external access, and cleanup |
| Preview/ephemeral | Temporary per PR or branch | TTLs, isolation, and workflow permissions |
| Disaster recovery test | Rehearse recovery | Data copies, networking, and credentials |

### 3.1. Classifying by data and privilege

Trust levels must reflect:
- Types of accessible data.
- Principal and workload privileges.
- Network paths to other systems.
- Ability to alter resources or release artifacts.
- Lifetime and deletion procedures.
- Trustworthiness of executed code.

A staging environment holding real data and production deployment credentials can carry higher risk than an isolated production-like environment using synthetic data and dedicated identities.

### 3.2. Do not assume test is inherently lower-tier than production

Classify security controls based on threat models and actual data. Never exempt an environment from patching, access reviews, auditing, or backups merely because it is named dev/test.

## 4. Architecture and trust boundaries

A typical flow begins with a developer or pull request, passes through CI runners, deploys into a test environment, connects to test data and external sandboxes, and produces test results or artifacts.

~~~mermaid
flowchart LR
    A[Developer / Pull request] --> B[Source repository]
    B --> C[CI runner]
    C --> D[Build and test artifact]
    D --> E[Test environment]
    E --> F[Test database / queue / storage]
    E --> G[Mock / external sandbox]
    C --> H[Test reports and logs]
    I[Identity and secret manager] --> C
    I --> E
    J[Production environment] -. restricted boundary .- E
    K[Monitoring and audit] --> E
~~~

The diagram shows a conceptual flow. Some platforms run runners inside clusters or spin up ephemeral environments per PR. Determine precisely where credentials are provisioned, where data is stored, and whether tests can invoke production endpoints.

### 4.1. Key boundaries

- Developer workstations and repositories.
- Pull requests from untrusted contributors or forks.
- CI control planes and runners.
- Build artifacts and package registries.
- Test environments and test data stores.
- Production networks, identities, and data stores.
- External sandboxes and partners.
- Secret managers and key management services.
- Monitoring, reports, and log storage.
- Shared services or shared clusters across multiple teams.

### 4.2. Mapping questions

- Who can create, modify, or delete environments?
- Which pipelines can deploy to the environment?
- Which networks or secrets can runners access?
- Does the test environment have routes to production?
- Is data freshly generated, masked, or copied from somewhere?
- Are secrets separated by environment?
- Do test users have administrative or cross-tenant permissions?
- Which environments can external sandboxes send webhooks to?
- Are artifacts promoted across environments?
- Do temporary environments enforce TTLs and verified cleanup?

## 5. Environment separation and production boundaries

Separating environments limits blast radius when test code or credentials are compromised.

### 5.1. Separating cloud accounts or subscriptions

For critical workloads, prefer separate accounts/projects/subscriptions for production and non-production. Account-level separation reduces unintended sharing of IAM, quotas, networks, and resource policies.

If sharing an account is unavoidable, partition via projects, VPCs/VNets, namespaces, IAM boundaries, resource policies, tags, and guardrails; evaluate cross-boundary permissions.

### 5.2. Network separation

- Use dedicated VPCs/VNets or subnets.
- Restrict peering and transit routes.
- Never open routes to production databases solely to run tests.
- Restrict egress to needed dependencies.
- Separate management access from user traffic.
- Inspect IPv4, IPv6, DNS, and private endpoints.

### 5.3. Identity separation

Use separate users, service accounts, roles, tokens, and certificates. Never use production credentials in tests, even when validating a similar flow.

### 5.4. Data store separation

Use dedicated databases, buckets, queues, and caches. Verify backups, replicas, snapshots, and exports do not target production unintentionally.

### 5.5. Production connectivity exceptions

If integration testing with production is necessary:
- Record the use case and owner.
- Restrict endpoints, methods, data, and duration.
- Use a dedicated least-privilege identity.
- Use non-sensitive or approved data.
- Enforce rate limits and auditing.
- Maintain kill switches and stop conditions.
- Revoke access immediately upon completion.

Never establish broad or long-lived connectivity merely because a single test needs validation.

## 6. Configuration parity and drift

Test environments need enough parity with production for test results to remain meaningful. However, parity does not mean copying all production privileges, data, and networks.

### 6.1. Components to compare

- Application versions and runtimes.
- OS, container base images, and kernels where relevant.
- Database engines and schema versions.
- API gateways, proxies, and TLS policies.
- Authentication providers and authorization rules.
- Network routes, DNS, and firewalls.
- Feature flags and application configurations.
- Message brokers, queues, and retention.
- Storage classes, backups, and encryption.
- CI workflows, build tools, and dependencies.
- Observability agents and alert rules.

### 6.2. Configuration drift

Drift occurs when actual configurations diverge from baselines or IaC. Test environments can accumulate open ports, leftover roles, stale secrets, or debug endpoints after repeated manual edits.

Use IaC, configuration management, and policy checks to detect drift. Document manual changes and reconcile back to the source of truth per workflow.

### 6.3. Controlled parity

Maintain parity across versions, schemas, protocols, security settings, and tested integration flows. Separate data, credentials, accounts, network boundaries, and release privileges.

### 6.4. Do not assume staging equals production

Staging may differ in scale, regions, service dependencies, or traffic. Document differences affecting test outcomes and verify critical controls remain enforced.

## 7. Test data and production data

Test data can be synthetic data, masked data, mock data, or copies from production. Production copies increase privacy and data exposure risks.

### 7.1. Prefer synthetic data

Synthetic data is generated for testing and does not directly represent real individuals. It can model:
- Relationships across tables and objects.
- Data distributions and edge cases.
- High-volume data and load.
- Tenants, users, and business states.
- Errors, nulls, duplicates, and malformed inputs.

Synthetic data should be structurally realistic so tests reflect actual behavior, yet never created by superficially tweaking real data and calling it synthetic.

### 7.2. Masking and pseudonymization

If production copies are required:
- Identify sensitive fields and data owners.
- Mask or tokenize prior to entering test environments.
- Preserve referential integrity without keeping original identifiers.
- Strip unneeded tokens, credentials, emails, phone numbers, and identifiers.
- Inspect free-text, logs, attachments, metadata, and file exports.
- Restrict authorized viewers and retention periods.

Pseudonymization can still permit re-identification if mappings or auxiliary data persist. Protect mappings and assess re-identification risk.

### 7.3. Mask more than just databases

Sensitive data can reside in:
- Object storage and attachments.
- Caches and search indexes.
- Message queues and event logs.
- Backups, snapshots, and replicas.
- Logs, traces, and crash dumps.
- Test reports and screenshots.
- Analytics exports and notebooks.

Process all copies across the entire test data flow.

### 7.4. Synthetic accounts and test identities

Create dedicated test users per role and tenant. Never use real customer or employee accounts for automation. Tag test data with explicit markers to prevent accidental external delivery.

### 7.5. Data retention

Set expirations for fixtures, snapshots, and datasets. Delete temporary data once its purpose concludes and verify backups/replicas comply with policy.

## 8. Environment-specific secrets and credentials

Test environments typically need database passwords, API keys, certificates, signing keys, OAuth client secrets, and tokens. Credentials must never be embedded in source, images, or test reports.

### 8.1. Separate secrets by environment

- Development secrets access only dev resources.
- Test secrets access only test resources.
- Staging secrets hold only staging permissions.
- Production secrets are provisioned only in controlled production deployments or runtimes.

Never reuse secrets across environments because a compromised test runner could expose production.

### 8.2. Secret managers

Use secret managers or workload identities to inject secrets at runtime. Restrict principals permitted to read secrets, audit accesses, and rotate.

### 8.3. CI secrets

Withhold secrets from jobs that do not need them. Specifically, pull requests from forks or untrusted code must never receive production credentials or tokens with broad write permissions.

### 8.4. Secrets in fixtures and reports

Never store passwords or tokens in test fixtures, snapshots, screenshots, assertion messages, or test reports. Use placeholders and controlled secret injection.

### 8.5. Rotation and cleanup

When ephemeral environments are deleted, revoke their credentials, tokens, and certificates. Never let temporary secrets outlive deleted workloads.

## 9. Identity and access control

Distinguish human users, workload identities, and automation privileges.

### 9.1. Human access

Grant permissions by team and purpose. Enforce SSO/MFA per policy, session expiries, and access reviews. Admin access should traverse controlled management paths.

### 9.2. Test users

Test users need clear roles and appropriate data. Create distinct accounts for anonymous, basic user, operator, admin, and tenant fixtures where needed. Never grant admin solely to simplify test setup.

### 9.3. Service accounts

Every application, test runner, data seeder, and integration needs its own identity. Restrict required resources and actions.

### 9.4. Temporary access

Temporary access requires an owner, expiry, and auditing. Automatically revoke when tests or engagements finish.

### 9.5. Break-glass

If emergency access is needed, use a break-glass workflow with approval, MFA, auditing, and post-event review. Never use emergency accounts for routine automation.

## 10. Network, DNS, and endpoint isolation

Test environments need access to their own dependencies and select shared services. Control inbound, east-west, and outbound paths.

### 10.1. Inbound

Open only ports needed by users, runners, monitoring, and admins. Never expose databases, debug servers, or mock endpoints publicly just for convenience.

### 10.2. East-west

Restrict inter-service communication within the same environment. One compromised service should not automatically access every database, queue, or admin endpoint.

### 10.3. Egress

Allowlist required endpoints such as package registries, identity providers, test sandboxes, and telemetry. Outbound restrictions reduce exfiltration and production access risks.

### 10.4. DNS

Use clear zones or naming for non-production. Inspect split-horizon, wildcard records, search domains, and stale DNS aliases. Prevent test hostnames from accidentally resolving to production.

### 10.5. IPv6 and private endpoints

Inspect routes and firewalls for both IPv4 and IPv6. Private endpoints still require authentication and authorization; private routes do not replace identity controls.

## 11. Cloud accounts, IAM, and metadata services

Cloud-hosted test workloads can query metadata services for temporary credentials. SSRF or workload compromise can leak credentials if metadata access and role scopes are unconstrained.

### 11.1. Dedicated IAM roles

Use roles dedicated to test environments. Never attach production administrator roles to test VMs, containers, functions, or CI runners.

### 11.2. Workload identities

Prefer workload-bound identities over static keys. Restrict audience, namespace, service account, and resource scope.

### 11.3. Metadata services

Enable cloud-provider metadata protections, restrict hop limits, or require tokens where supported. Control SSRF and outbound paths so workloads cannot arbitrarily query metadata endpoints.

### 11.4. Resource policies

Inspect bucket policies, KMS key policies, secret policies, database access, and cross-account roles. Prevent test roles from reaching production resources via wildcards or inherited permissions.

### 11.5. Billing and quotas

Load tests or ephemeral environments can incur costs and exhaust quotas. Enforce budgets, quotas, TTLs, and cleanup automation.

## 12. Databases, caches, and storage in tests

Test data stores must be separated across networking, identity, data, and lifecycle.

### 12.1. Databases

- Use separate instances/schemas per environment.
- Never use production credentials.
- Restrict public listeners.
- Enable TLS where needed.
- Restrict database roles and migration permissions.
- Mask or synthesize data.
- Delete datasets upon expiration.

### 12.2. Caches

Never share cache namespaces with production. Sessions, tokens, and cache keys can mingle data or affect real users.

### 12.3. Object storage

Use dedicated buckets/containers, policies, and encryption. Check public access, presigned URLs, retention, and file upload fixtures.

### 12.4. Backups and snapshots

Test snapshots can hold entire source datasets. Control permissions to create, copy, restore, and delete snapshots; apply masking before granting access.

## 13. External integrations and sandboxes

Test environments may connect to payment gateway sandboxes, email provider test modes, SMS sandboxes, identity providers, webhook receivers, or partner APIs.

### 13.1. Verify endpoints

Ensure test configs point to sandbox endpoints. Do not rely on hostnames alone; verify provider account, tenant, keys, and mode.

### 13.2. Dedicated credentials

Sandbox credentials must differ from production credentials. Never let test workflows read production secrets to call sandboxes.

### 13.3. Webhooks and callbacks

Callbacks may originate from the Internet or providers. Verify signatures, timestamps, replay protections, and destinations. Prevent test webhooks from invoking production endpoints due to misconfigured URLs.

### 13.4. Email, SMS, and payments

Use provider-supplied sinks, test mailboxes, test phone numbers, or test payment instruments. Ensure tests never notify real customers or trigger real transactions.

### 13.5. Mocks and service virtualization

Mocks isolate dependencies, yet do not prove production integrations work properly. Protect mock endpoints, fixtures, and behavior so mocks do not become authorization bypasses.

## 14. CI runners and test execution

CI runners execute source, dependencies, scripts, and test fixtures. Runners may hold access to repositories, artifacts, secrets, and networks.

### 14.1. Runner isolation

Separate runners by trust level. Runners executing code from untrusted pull requests must never share hosts, workspaces, or credentials with release runners.

### 14.2. Ephemeral runners

Temporary runners reduce workspace and credential persistence. Verify runners are truly destroyed or reset after jobs, including disks, caches, processes, and network identities.

### 14.3. Least privilege

Grant only tokens and secrets needed for the job. Separate test, package publish, release, and deployment jobs.

### 14.4. Network access

Runners should reach only necessary source, dependency registries, test environments, and artifact stores. Never give test runners broad routes into production management networks.

### 14.5. Artifacts and caches

Caches can store dependencies, source, build outputs, or sensitive data. Never share caches across different trust domains if caches can be poisoned or cross-read.

### 14.6. Forks and pull requests

Treat fork workflows as untrusted code. Never run contributor scripts with secrets or write tokens. Separate secret-free validation jobs from credentialed jobs.

## 15. Test frameworks, fixtures, and dependencies

Test code is also executable code. Test dependencies can hold privileges to read files, networks, environment variables, and runner credentials.

Verify:
- Test frameworks and plugin versions.
- Dependency manifests and lockfiles.
- Fixtures, mock servers, and test data.
- Setup/teardown scripts.
- Browser drivers and test agents.
- Container images and base images.
- Package registries and artifact sources.
- Test report generators and upload actions.

### 15.1. Test dependencies

Never skip security scanning solely because dependencies are dev/test-only. Malicious packages can execute scripts during install or testing.

### 15.2. Fixtures

Fixtures must not contain secrets, personal data, or production exports. Inspect binary files, snapshots, and test database dumps.

### 15.3. Test plugins

Plugins can run code inside runners. Pin versions, inspect origins, and grant only needed permissions.

### 15.4. Test commands

Never execute shell commands built from untrusted inputs. Validate parameters and avoid concatenating commands from test data.

## 16. Ephemeral and preview environments

Ephemeral environments are spun up for a PR, branch, or test run and live briefly.

Benefits:
- Reduces state sharing across teams.
- Tests integrations per individual change.
- Creates repeatable environments.
- Reduces costs with automated cleanup.

Risks:
- Each environment spawns new endpoints and identities.
- DNS, certificates, or ingress can survive cleanup.
- Secrets and test data get abandoned.
- Resources get created with broad permissions.
- Preview apps can become public or search-indexed.
- Failed cleanup jobs leave resources running long-term.

### 16.1. TTLs and owners

Every environment needs an owner, creation timestamp, expiry, and cleanup policy. Use TTL tags or controllers to automatically delete expired resources.

### 16.2. Unique identities

Use separate namespaces, databases/schemas, bucket prefixes, and credentials per environment. Never reuse one shared secret across all previews.

### 16.3. Cleanup verification

Verify compute, volumes, snapshots, DNS, certificates, IAM roles, tokens, secrets, firewall rules, and artifacts. Deleting a Pod does not mean all associated resources were deleted.

### 16.4. Public previews

If preview endpoints require external access, enforce authentication, expiries, rate limits, and zero real data. Disable indexing or discovery where appropriate, without relying on obscurity as security.

## 17. Staging and pre-production

Staging typically simulates production to verify release candidates, migrations, and configurations.

### 17.1. Production-like with separate boundaries

Maintain parity for versions, schemas, protocols, TLS, and tested policies. Use separate accounts, identities, data stores, networks, and secrets.

### 17.2. Do not implicitly trust staging

Staging can hold debug settings, test accounts, copied data, or temporary routes. Apply access controls, patching, and monitoring suited to its actual data and privileges.

### 17.3. Release candidates

Record commit SHAs, image digests, package versions, and build provenance. Staging should test the exact artifact destined for promotion, avoiding rebuilds from different sources lacking traceability.

### 17.4. Migrations and rollbacks

Test migrations on properly processed data copies. Verify backups, rollbacks, and compatibility. Never use staging for long-term storage of production copies outside policy.

## 18. Performance and load test environments

Performance tests can generate high volumes of requests, connections, messages, or data.

Risks:
- Overloading shared networks or cloud quotas.
- Sending traffic to production due to misconfiguration.
- Generating real emails, SMS, or transactions.
- Exhausting databases, queues, or storage.
- Incurring high costs.
- Impacting shared tenants or services.

Mitigations:
- Confirm targets and scopes before running.
- Use dedicated test data stores and downstreams.
- Enforce rate, duration, concurrency, and stop conditions.
- Use synthetic data.
- Monitor latency, errors, costs, and resources.
- Assign owners and operational communication channels.
- Never run stress tests against production without explicit approvals and dedicated plans.

### 18.1. Safe load profiles

Start with low load, step up gradually, and halt at thresholds. Never use uncontrolled loops or uncapped traffic generators.

### 18.2. Shared services

If tests depend on shared services, define quotas and usage schedules. Distinguish test-environment errors from cross-team impact.

## 19. Security test environments

Security testing may involve scanners, proxies, fuzzers, test accounts, and test payloads. This environment requires clear scope and data controls.

### 19.1. Data and accounts

Use test fixtures and test accounts. Never use customer data or production credentials unless governed by an approved workflow.

### 19.2. Tooling

Security tools can also read source, store requests/responses, or send traffic. Control versions, plugins, telemetry, and report storage.

### 19.3. Scope

Record hostnames, IPs, APIs, accounts, time windows, rates, and permitted actions. Prevent scanners from automatically expanding onto production or third-party targets.

### 19.4. Evidence

Protect reports, screenshots, packet captures, and payloads. These artifacts may contain tokens, PII, or exploitation details.

### 19.5. Cleanup

Revoke test accounts, reset data fixtures, and delete temporary listeners post-test. Verify no temporary webhooks, tokens, or firewall exceptions linger.

## 20. Containers, Kubernetes, and shared clusters

Multiple teams may share clusters for dev/test/staging. Namespaces are organizational layers, not complete isolation boundaries.

Inspect:
- Namespaces and RBAC.
- NetworkPolicies and CNI enforcement.
- ServiceAccounts and token automounting.
- Pod Security Standards and `securityContext`.
- Node pools and workload placement.
- Secrets and ConfigMaps.
- Persistent volumes and snapshots.
- Ingress, LoadBalancers, and NodePorts.
- Admission policies and image registries.
- ClusterRoles, CRDs, and operators.
- Runtime classes and privileged workloads.

### 20.1. Shared clusters

When sharing clusters, separate namespaces, RBAC, networks, quotas, secrets, and storage. Untrusted workloads should not share nodes with or hold cluster-admin privileges.

### 20.2. Test namespaces

Never grant `cluster-admin` to test runners. Use namespace-scoped roles and resource limits. Disable service account token automounting if workloads do not call the Kubernetes API.

### 20.3. Pods and containers

Run non-root, drop capabilities, use read-only root filesystems where appropriate, enforce seccomp/LSM, and set resource limits. Never mount runtime sockets or sensitive hostPaths into test workloads.

### 20.4. Preview ingress

Require authentication and expiries for preview endpoints. Delete ingress, DNS, and certificates when environments expire.

## 21. Logging, monitoring, and observability

Test environments still require telemetry to detect unauthorized access, misconfigurations, and anomalous behavior.

### 21.1. Events to collect

- Environment creation/update/deletion.
- User, service account, and role changes.
- Secret accesses and rotations.
- Network rule, DNS, and ingress changes.
- Deployments and image digests.
- CI jobs, runner identities, and workflow permissions.
- Database connections and authentication failures.
- Test data imports/exports.
- External sandbox requests and webhooks.
- Artifact uploads/downloads.
- Resource creations and cleanup.
- Policy violations and configuration drift.

### 21.2. Anomalous signals

- Test workloads connecting to production endpoints.
- Runners accessing out-of-scope secrets.
- Public ingress created without an owner.
- Test accounts holding admin or cross-tenant permissions.
- Production datasets appearing in test environments.
- Overdue ephemeral resources remaining undeleted.
- Secrets or tokens appearing in logs/reports.
- CI runners making outbound connections to unexpected destinations.
- Image digests altered outside pipelines.
- Shared caches read by jobs of different trust domains.

### 21.3. Log hygiene

Mask tokens, passwords, cookies, connection strings, and personal data. Avoid storing full requests/responses unnecessarily. Bound retention for test reports and traces.

### 21.4. Auditing and costs

Audit who creates, modifies, and deletes environments. Monitor costs, quotas, and long-lived resources to spot orphaned resources or abuse.

## 22. Backups, snapshots, and artifacts

Test environments can produce backups, database dumps, container images, packages, test reports, and logs.

Controls needed:
- Encryption at rest and in transit.
- Access control and owners.
- Retention and deletion.
- Provenance and digests.
- Secret scanning and data classification.
- Cross-account/cross-region copies.
- Restore permissions and testing.
- Cache and temporary artifact cleanup.

Never allow test artifacts production deploy rights merely because they share a package registry. Separate namespaces, roles, and promotion policies.

## 23. Configuration management via IaC

Infrastructure as Code keeps environments consistent, yet can provision wrong permissions or public exposure if templates are flawed.

### 23.1. Modules and templates

Use reviewed, versioned, owned modules. Avoid copying legacy templates containing broad security groups, IAM wildcards, or public buckets.

### 23.2. Policy as code

Add checks blocking:
- Unexempted public data stores.
- Unnecessary IAM wildcards.
- Production roles attached to test resources.
- Overly open security groups.
- Literal secrets in configs.
- Disabled encryption or auditing.
- Resources lacking owners or TTLs.

### 23.3. Plans and approvals

Review plans/diffs before applying. Separate plan and apply permissions; production approvals must never be reused for untrusted test jobs.

### 23.4. Drift detection

Compare live state against IaC. Classify drift by severity and owner; remediate per procedure without disrupting active tests.

## 24. Lifecycle and cleanup

Test environments follow a lifecycle from request, provisioning, use, and refresh to decommissioning.

### 24.1. Provisioning

Each environment needs:
- Owner and purpose.
- Classification and data policy.
- Account, network, and identity.
- Resource quotas and budgets.
- TTL or review date.
- Baseline and monitoring.

### 24.2. Refresh

When refreshing data or deploying new versions, verify masking, secret rotation, schemas, and access policies. Never restore production snapshots directly into tests bypassing data handling.

### 24.3. Decommissioning

When no longer needed:
- Block access and stop workloads.
- Revoke identities, tokens, and certificates.
- Delete data stores, volumes, snapshots, and backups per policy.
- Delete DNS, ingress, firewalls, and private endpoints.
- Revoke IAM roles and secrets.
- Purge caches, artifacts, and temporary reports.
- Update inventories and record cleanup evidence.

### 24.4. Orphaned resources

Identify resources lacking owners, tags, deployments, or environment records. Maintain a verification step before deletion to avoid deleting active resources mistakenly.

## 25. Change management and exceptions

Changes to test environments can expand the attack surface or impact production.

Changes requiring review:
- Public exposure or network peering.
- IAM roles and cross-account access.
- Copied production data.
- New secrets or certificates.
- Runner permissions and CI triggers.
- External integrations or webhooks.
- Shared cluster roles and admission policies.
- Backups, retention, and snapshots.
- TTL or cleanup policies.
- Release artifacts and promotion routes.

Exceptions require owners, purposes, scopes, approvers, expiries, compensating controls, and evidence. Automatically remind or revoke upon expiration.

## 26. Test environment incident response

When test environment compromise or production pivot risk is suspected:

### Step 1: Scope the incident

Record environment ID, account/project, cluster/namespace, application, owner, identity, data source, network path, and timestamp.

### Step 2: Preserve evidence

Collect cloud audits, CI logs, runner events, network flows, application logs, identity events, secret accesses, and configuration snapshots. Protect related reports and test data.

### Step 3: Containment

Per the incident commander:
- Isolate affected environments or runners.
- Revoke potentially exposed tokens, secrets, certificates, and roles.
- Block routes to production or invalid external destinations.
- Halt affected workflows and deployments.
- Segregate shared caches/storage if cross-access risk exists.
- Preserve evidence before destructive cleanup.

### Step 4: Assess blast radius

Determine whether attackers could reach production, cloud metadata, secret managers, repositories, package registries, data stores, or other tenants. Check for credential reuse and promoted artifacts.

### Step 5: Remediation

- Delete or rebuild runners/hosts from trusted images.
- Patch dependencies and base images.
- Fix IAM, networking, ACLs, and security policies.
- Rotate affected credentials.
- Mask or delete invalid test data per policy.
- Fix pipelines, IaC, and cleanup automation.

### Step 6: Recovery

Recreate the environment from verified templates. Verify identities, data, networks, secrets, artifacts, and monitoring before resuming tests.

### Step 7: Lessons learned

Update inventories, trust boundaries, test data workflows, runner isolation, and alerts. Add tests for the discovered attack path.

## 27. Controlled test environment verification workflow

### Step 1: Confirm scope

Document environment, account, region, namespace, hostname, application, data store, principal, time window, and permitted actions. Explicitly exclude production and third-party targets.

### Step 2: Collect read-only inventory

Gather owners, resources, versions, identities, networks, data classifications, secret sources, dependencies, and TTLs. Do not export secrets or sensitive data.

### Step 3: Verify isolation

Confirm test environments have no unintended routes or credentials to production. Check IPv4/IPv6, DNS, peering, private endpoints, and egress.

### Step 4: Verify identities

Use test principals to verify per-resource permissions. Confirm test users lack admin or cross-environment access unless required.

### Step 5: Verify data

Inspect synthetic/masked data, fixtures, and backups. Verify test reports, logs, and object storage hold no secrets or out-of-policy PII.

### Step 6: Verify secrets

Confirm secrets are environment-separated, narrowly scoped, and rotated. Do not print secrets to terminals or reports.

### Step 7: Verify CI runners

Confirm runners do not share workspaces/caches/credentials across different trust domains. Verify fork workflows receive no production secrets.

### Step 8: Verify artifacts

Inspect image/package digests, provenance, and promotion policies. Test artifacts must not deploy to production without release gates.

### Step 9: Verify ephemeral cleanup

Use an expired fixture environment to confirm compute, storage, DNS, ingress, IAM, secrets, and artifacts clean up per policy.

### Step 10: Verify monitoring

Trigger approved test events to confirm auditing, alerts, and correlation. Do not generate heavy load or send requests to production.

### Step 11: Document evidence

Record environment ID, principal, resource, policy, results, and timestamp. Mask tokens, PII, sensitive hostnames, and business data.

## 28. Example read-only inspection commands

The commands below illustrate checking state in an authorized environment. Exact syntax depends on the cloud provider, Kubernetes, and tooling used.

View current Kubernetes context:

~~~bash
kubectl config current-context
~~~

List namespaces:

~~~bash
kubectl get namespaces
~~~

View workloads and Services in the test namespace:

~~~bash
kubectl get deployments,pods,services -n test-environment
~~~

View NetworkPolicies in the namespace:

~~~bash
kubectl get networkpolicies -n test-environment
~~~

View service accounts and role bindings:

~~~bash
kubectl get serviceaccounts,rolebindings -n test-environment
~~~

Check Terraform plan without applying:

~~~bash
terraform plan -refresh-only
~~~

Terraform commands may access backends/state and provider APIs; run only with approved read-only workspaces and credentials. Never run `apply` or `destroy` during inventory steps.

View Git status of the test configuration repository:

~~~bash
git status --short --branch
~~~

Commands can disclose clusters, namespaces, resource names, and topology. Verify context before running and mask sensitive data in reports. Never use commands to access out-of-scope production.

## 29. Practical example: pull-request preview environment

An API team provisions a preview environment per pull request. CI builds an image, creates a dedicated namespace, deploys the API and temporary database, runs integration tests, and destroys the environment after merge or TTL expiry.

Assessment workflow:

1. **Source trust:** fork pull requests are treated as untrusted; build jobs receive no production secrets.
2. **Runners:** ephemeral runners; workspaces and caches are not shared with release runners.
3. **Identity:** each preview has a dedicated service account and credentials, accessing only its own namespace and fixture database.
4. **Network:** namespace accepts traffic only via an authenticated preview gateway; egress goes only to test dependencies.
5. **Data:** database uses synthetic fixtures, never copied production dumps.
6. **Secrets:** test credentials are short-lived and revoked when the environment ends.
7. **Artifacts:** images pin digests and link to commit SHAs; previews have no release publish permissions.
8. **Storage:** volumes, bucket prefixes, and queues partition by preview ID.
9. **Monitoring:** audits log create/delete, secret accesses, public routes, and deployments.
10. **TTL:** controllers delete expired environments; cleanup checks DNS, ingress, volumes, IAM, secrets, and certificates.
11. **Verification:** preview A's test principal cannot access preview B.
12. **Recovery:** if cleanup fails, alert owners and quarantine overdue resources.

The desired outcome is that every pull request receives its own test environment, untrusted code receives no production credentials, and temporary resources never persist indefinitely.

## 30. Sample test environment inventory

Illustrative metadata example:

~~~yaml
environment_id: ORDER-API-STAGING-01
type: staging
purpose: release_candidate_validation
owner: order-platform
lifecycle:
  created_at: "2027-05-01"
  expiry: "2027-05-31"
  cleanup_owner: platform-engineering
hosting:
  cloud_account: nonproduction-account
  project: staging
  region: approved-region
  cluster: staging-cluster
network:
  zone: private
  public_ingress: approved_gateway_only
  production_routes: denied
  egress: allowlisted
identity:
  human_access: sso_mfa
  workload_identity: environment_specific
  production_role: prohibited
data:
  source: synthetic
  classification: test
  production_copy: prohibited
  retention: short_lived
secrets:
  source: secret_manager
  scope: environment_only
  rotation: enabled
ci:
  runner: ephemeral
  fork_pr_secrets: denied
  production_deploy_permission: denied
artifacts:
  image_digest: recorded
  provenance: required
  promotion: approved_release_gate
monitoring:
  audit: enabled
  network_flow: enabled
  cleanup_drift: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must reflect verified accounts, networks, identities, data, secrets, and lifecycles.

## 31. Common mistakes

**Assuming non-production needs no protection:** test environments can contain data, secrets, and paths into production.

**Reusing production credentials:** compromised runners or developer workstations can expose production privileges.

**Copying entire production databases:** copies can contain PII, tokens, passwords, or sensitive data in logs and attachments.

**Masking only primary tables:** caches, queues, object storage, backups, and test reports can still hold real data.

**Using shared admin accounts:** impedes tracing and environment-level privilege restriction.

**Granting test runners broad deployment permissions:** untrusted test code can steal secrets or modify production.

**Sharing runners between fork PRs and releases:** workspaces, caches, and credentials can be cross-accessed.

**Relying on private subnets:** workloads inside the same network can still be compromised.

**Opening temporary debug endpoints and forgetting them:** endpoints may persist long after testing ends.

**Allowing staging to connect arbitrarily to production:** tests can alter data or trigger real actions.

**Omitting TTLs:** ephemeral environments become long-lived, unowned resources.

**Deleting only Pods:** volumes, snapshots, DNS, IAM roles, and secrets can still linger.

**Using mocks as proof of production parity:** mocks do not verify real dependency behavior.

**Failing to control test dependencies:** test packages can execute code inside credentialed runners.

**Failing to verify after refreshes:** restoring snapshots can reintroduce sensitive data or credentials.

## 32. Test environment review checklist

- [ ] Every environment has an ID, type, purpose, owner, and lifecycle.
- [ ] Cloud accounts/projects/subscriptions and network boundaries are defined.
- [ ] Production and non-production separate identities, networks, and data stores.
- [ ] Routes, peering, DNS, IPv4/IPv6, and egress are reviewed.
- [ ] Public ingress has authentication, owners, and expiries.
- [ ] Users, service accounts, roles, and tokens hold least privilege.
- [ ] Production credentials are never reused.
- [ ] Secrets are provisioned from secret managers and rotated.
- [ ] Pull request/fork workflows receive no production secrets.
- [ ] CI runners are separated by trust level.
- [ ] Workspaces, caches, and artifacts are not cross-shared outside policy.
- [ ] Test data is synthetic or policy-masked.
- [ ] Caches, queues, object storage, backups, and reports are checked for data.
- [ ] Test accounts and tenant fixtures hold restricted permissions.
- [ ] External sandboxes and webhooks do not call production outside approved exceptions.
- [ ] Databases, caches, and brokers use private listeners and proper ACLs.
- [ ] Containers/Kubernetes enforce RBAC, NetworkPolicies, and Pod security controls.
- [ ] IaC, policy as code, and drift detection are applied.
- [ ] Artifacts have digests/provenance and promotion gates.
- [ ] Performance tests enforce rate, duration, and stop conditions.
- [ ] Security tests enforce scope, dedicated accounts, and evidence handling.
- [ ] Ephemeral environments enforce TTLs and cleanup verification.
- [ ] Logs/reports contain no out-of-policy secrets or PII.
- [ ] Audits log environment, identity, network, data, and configuration changes.
- [ ] Alerts exist for production access, secret exposure, and orphaned resources.
- [ ] Backups/snapshots enforce encryption, access control, and retention.
- [ ] Incident response and trusted-baseline rebuild procedures exist.
- [ ] Owners, exception expiries, and review schedules are up to date.

## 33. Conclusion

Test environments are a critical part of the attack surface because they execute changing source and dependencies, store test data, use credentials, and connect to multiple services. Non-production environments can become pathways into production if they share real identities, networks, secrets, runners, or data.

Secure design requires clear inventories, classification by data and privilege, separated accounts/networks/identities, synthetic or masked data, short-lived secrets, isolated CI runners, and constrained external integrations. Staging requires controlled parity; ephemeral environments require TTLs and verified cleanup. Audits, monitoring, and response procedures must encompass temporary resources, artifacts, snapshots, and credentials. Testing with dedicated principals and fixtures confirms real-world boundaries enforce policy.

## Key terms to remember

- **Test environment:** an environment serving software development, testing, or verification.
- **Non-production:** environments not directly serving production users.
- **Staging:** a pre-production environment used to verify release candidates.
- **UAT:** User Acceptance Testing, acceptance testing by business users.
- **Ephemeral environment:** a temporary environment created and destroyed on a short lifecycle.
- **Environment parity:** consistency of configurations and dependencies across environments.
- **Configuration drift:** divergence between actual configurations and desired baselines.
- **Synthetic data:** generated data not directly representing real individuals.
- **Data masking:** replacing or concealing sensitive data fields.
- **Pseudonymization:** replacing direct identifiers with substitutes linkable via protected mappings.
- **Workload identity:** an identity bound to an application or workload.
- **CI runner:** an agent executing build, test, and pipeline jobs.
- **Sandbox:** a constrained testing environment.
- **Test fixture:** pre-prepared data or state for testing.
- **Service virtualization:** simulating dependencies for testing without calling real services.
- **TTL:** Time To Live, the lifespan of a resource.
- **Blast radius:** scope of impact when a component is compromised.
- **Least privilege:** granting only the minimum necessary permissions.
- **Artifact provenance:** evidence of an artifact's origin and creation process.
- **Cleanup verification:** verifying resources, data, and credentials were cleaned up per policy.
