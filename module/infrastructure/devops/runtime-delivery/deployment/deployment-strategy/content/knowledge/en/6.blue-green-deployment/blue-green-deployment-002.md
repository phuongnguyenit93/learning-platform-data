# Preparing the New Environment with the Right Artifact, Configuration, and Dependency Versions

## 1. The Green Environment Must Be Ready Before Receiving Traffic

In the **Blue-Green** strategy, Blue is the environment currently serving users; Green is the new environment provisioned in parallel to prepare for the next release. Operations deploys the new version to Green, verifies artifacts, configuration, runtime, and supporting dependencies, and only then shifts traffic from Blue to Green via a load balancer, gateway, ingress, or service mesh.

The goal of the preparation step is to prove Green can operate as a complete production environment. A Green Pod in the `Running` state is not enough. Green needs the right image, the right configuration, the right secrets, the right runtime version, the right access permissions, connectivity to dependencies, sufficient capacity, and compatible data to execute business logic.

Overall flow:

~~~mermaid
flowchart TD
    A[Blue serving traffic] --> B[Provision Green environment]
    B --> C[Deploy immutable artifact to Green]
    C --> D[Attach right config and secret revisions]
    D --> E[Verify runtime, IAM, network, and dependencies]
    E --> F[Verify data and capacity]
    F --> G[Health checks and internal smoke tests]
    G --> H{Does Green meet criteria?}
    H -- No --> I[Keep traffic on Blue and remediate]
    I --> G
    H -- Yes --> J[Approve traffic switch]
    J --> K[Gateway / Load Balancer shifts to Green]
    K --> L[Observe and keep Blue for rollback]
~~~

Preparing Green must happen prior to cutover. Waiting until Blue has stopped or traffic has switched before pulling images, provisioning secrets, running migrations, or creating load balancers significantly increases downtime and risk.

## 2. Understanding the True Scope of a Green Environment

A Blue-Green environment typically consists of multiple layers. Depending on the architecture, the two environments may be two sets of Deployments in the same Kubernetes cluster, two namespaces, two clusters, two VM groups, or two independent cloud environments. Whichever approach is chosen, clearly define which components are isolated and which are shared.

| Layer | What to prepare for Green | Questions to verify |
| --- | --- | --- |
| Application artifact | Release image/package, digest, build metadata | Is it the exact artifact that was tested and approved? |
| Configuration | ConfigMap, environment variables, feature flags, endpoints, and parameters | Are they the right revision for Green and the production environment? |
| Secrets and identity | Secret versions, certificates, workload identity, IAM/RBAC | Does Green have required permissions without exposing or misusing credentials? |
| Runtime | Kubernetes/cloud runtime, OS/base image, CPU architecture, node pool | Is the runtime compatible and adequately sized? |
| Network and traffic | DNS, ingress, gateway, service mesh, firewall, TLS | Can Green be tested internally and receive traffic upon cutover? |
| Data | Database/schema, queues, cache, object storage, sessions | Does Green read/write the right data and stay compatible with Blue during transition? |
| Dependencies | Payment, identity, search, email, external APIs, and telemetry | Are endpoints, protocols, permissions, quotas, and load limits appropriate? |
| Observability | Dashboards, logs, metrics, traces, alerts per release | Can Blue and Green be distinguished for cutover/rollback decisions? |

Before deploying, draw a topology diagram documenting:

- Where Blue and Green run, and whether they share a cluster, namespace, VPC, subnet, or database.
- Which components are duplicated and which are shared.
- Which endpoint receives user traffic and which is used solely to test Green.
- Which services may cause side effects such as sending emails, charging payments, emitting events, or running scheduled jobs.
- How traffic is switched and how traffic is returned to Blue if an error is detected.

Do not call two groups of Pods two independent environments if they still share all configurations, databases, queues, and dependencies without evaluating blast radius. Any layer separation must be explicitly documented in the release plan.

## 3. Locking Down the Artifact: The Exact Content Built and Tested

### 3.1. Use Immutable Artifacts

An artifact is a deployable unit: a container image, binary, package, or bundle that has already been built. Green must receive the exact artifact that was tested, without rebuilding another version during deployment.

Identify artifacts using:

- Human-readable application name and release version.
- Immutable image digest or checksum.
- Commit ID and build ID.
- Build timestamp, pipeline run, and artifact source.
- SBOM, signature, or provenance if required by organizational policy.
- Schema/API versions and dependency contracts supported by the artifact.

A tag like `orders:2.4.0` helps humans identify a release, but tags can be reassigned if a registry allows overwrites. A digest identifies the exact image contents and is better suited to ensuring Blue and Green do not accidentally run two different builds carrying the same tag.

Example image reference in a Deployment:

~~~yaml
containers:
  - name: orders
    image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

The digest string above is a placeholder; at release time, replace it with the digest verified by the registry and pipeline. Do not copy a digest from another environment without checking the artifact source and access permissions.

### 3.2. Create a Release Manifest

Consolidate release details into a release manifest so operators know the exact combination Green is running. Example descriptive structure:

~~~yaml
release:
  service: orders
  version: 2.4.0
  image: registry.example.com/orders
  digest: sha256:REPLACE_WITH_APPROVED_DIGEST
  source_commit: REPLACE_WITH_COMMIT
  build_id: REPLACE_WITH_BUILD_ID
  config_revision: orders-prod-r17
  secret_references:
    - orders-db-credential-v8
    - orders-payment-certificate-v3
  schema:
    minimum_supported: 12
    maximum_supported: 14
  runtime:
    platform: kubernetes
    namespace: prod
    architecture: amd64
~~~

This is an example of release management metadata, not a complete Kubernetes manifest to apply directly. Never place password, token, or private key values into a release manifest. Record only references or versions of secrets in a secret manager.

The manifest should be stored alongside the pipeline run or release record for future auditing. When Green runs, there must be a way to observe the digest, config revision, and release ID from Pod annotations, labels, or telemetry.

### 3.3. Verify the Artifact Before Deploying

Before creating Green:

1. Verify the image exists in the target registry and nodes have pull permissions.
2. Match the digest against the tested and approved artifact.
3. Confirm the architecture/OS matches the node pool.
4. Check signatures/provenance if required by policy.
5. Review release notes to identify migrations, API contracts, new configs, and dependency changes.
6. Ensure Blue's old artifact remains accessible throughout the rollback window.

Do not check only the tag name. If Blue runs digest A and Green runs digest B under the same `v2.4.0` tag, comparing by tag will miss the discrepancy.

## 4. Binding the Right Configuration Revision to the Artifact

### 4.1. Configuration Is Part of the Release

The same image can behave differently if configuration changes. A Green release must clearly specify:

- Endpoints for databases, caches, queues, and internal services.
- Timeouts, retries, connection pools, concurrency, and circuit breakers.
- Feature flags and rollout modes.
- Log levels, tracing, metrics, and sampling rates.
- Locale, timezone, upload limits, payload sizes, and business parameters.
- CPU/memory resources, autoscaling, and application limits.

Do not take development or staging config and assume it fits production. Likewise, do not copy Blue's config verbatim if Green needs different endpoints or feature flags. Every difference must be confirmed by its owner.

### 4.2. Version ConfigMaps and Secrets

In Kubernetes, ConfigMaps can be named by revision instead of editing contents in place, such as `orders-config-r17`. The Pod template references that revision directly. When configuration needs to change, create a new revision and update the Pod template so the rollout can be tracked.

Example:

~~~yaml
envFrom:
  - configMapRef:
      name: orders-config-r17
  - secretRef:
      name: orders-secret-r8
~~~

Secret values do not appear in the example manifest. Secrets must be protected with RBAC, encryption, auditing, and proper secret management. A Secret version name is only a reference; verify that the Green workload actually has permission to read that specific secret.

Notes:

- Environment variables are loaded at container startup; running Pods do not automatically pick up new values if a ConfigMap/Secret is edited.
- Volume mounts can update contents after a delay, but the application must support reloading; mounts using `subPath` do not receive automatic updates this way.
- Secret rotation can invalidate old credentials. If Blue still needs old credentials for rollback, do not revoke them too early.
- ConfigMaps/Secrets with the same name in two namespaces do not necessarily share the same contents. Verify the exact namespace and revision.

### 4.3. Prevent Green from Triggering Unintended Features or Side Effects

Green is typically provisioned before receiving user traffic. During this phase, certain functions may need to be disabled or pointed to a sandbox:

- Sending emails/SMS/push notifications.
- Payments, refunds, invoicing, or partner API calls.
- Publishing messages to production topics.
- CronJobs, schedulers, periodic workers, and sync tasks.
- Webhooks or callbacks that can affect external systems.

If Green shares a production queue or runs scheduled jobs on its own, it may process real data even before receiving web traffic. Clearly define which consumers are allowed to operate, how leader election/locks are used, and when processing ownership shifts. Green workers can be kept paused until cutover.

Feature flags should clearly reflect pre- and post-cutover states. Enabling a flag may depend on new schemas, permissions, and dependencies; do not turn them on solely because Pods are Ready.

## 5. Preparing Runtime, Permissions, and Infrastructure for Green

### 5.1. Runtime Must Match the Target Environment

Green needs a runtime suitable for the artifact and expected load:

- Kubernetes version, API version, node OS, and CPU architecture.
- Container runtime, base image, and JVM/Node/Python/.NET runtime if the app depends on them.
- Namespace, service account, security context, and Pod Security policies.
- Requests/limits, node selectors, taints/tolerations, affinity, and topology spread.
- Storage class, PVC, CSI driver, volume permissions, and mount paths.
- DNS, CNI, ingress controller, service mesh sidecar, and certificates.

If Blue and Green are in two clusters, compare versions, policies, admission webhooks, node pools, storage, DNS, and networking. If in the same cluster, still check quotas, network policies, and resource contention between the two groups.

### 5.2. Identity and Access Permissions

Distinguish between:

1. **Deployer identity:** permission to create Green, update routes, and read deployment status.
2. **Runtime identity:** permissions that Green Pods use to read secrets and access databases, queues, object storage, and cloud APIs.
3. **Operator identity:** permission to approve cutover or rollback if intervention is needed.

Check permissions according to the principle of least privilege. Green may need a dedicated workload identity or IAM role for testing, while production permissions must be granted at the right time. Do not grant broad admin privileges merely to run smoke tests.

In Kubernetes, the following read commands help verify context and some RBAC permissions:

~~~bash
kubectl config current-context
kubectl -n prod auth can-i get deployments
kubectl -n prod auth can-i create deployments
kubectl -n prod auth can-i get secrets
kubectl -n prod auth can-i patch services
kubectl -n prod auth can-i get endpointslices
~~~

Run these using the exact pipeline identity or authorized test identity. `can-i` results do not verify all admission policies, cloud IAM, network permissions, or database privileges; check those layers separately.

### 5.3. Network and Traffic Path

Green must be tested before public traffic is shifted to it. You can provide:

- An internal Service or private load balancer accessible only to testers.
- An internal gateway route using a test header or hostname.
- A service mesh route to the `green` subset not yet added to the public weighted route.
- Synthetic tests running inside the same network zone as the application.

Verify DNS, TCP, TLS, certificates, SNI, firewalls/security groups, NetworkPolicies, egress allowlists, and authentication permissions. Test from the exact network namespace or a runner with a path equivalent to the Pods. Running `curl` from a laptop does not prove Green Pods can reach their dependencies.

## 6. Preparing the Right Dependency Versions

### 6.1. Build a Dependency Matrix

A release typically depends on many components outside the image. Build a version matrix to specify what Green needs and what state each dependency is in.

| Dependency | Information to lock down | Check against Green |
| --- | --- | --- |
| Database | Engine/version, schema revision, migrations, connection policy | Can authenticate, right permissions, required queries work, and schema is compatible |
| Cache | Engine/version, key prefix, TTL, serialization format | Does not read wrong namespace/keys from another release; cache can warm up |
| Queue/event bus | Broker, topic, schema/contract, ACLs, consumer group | Producers/consumers understand messages and do not duplicate processing |
| Internal APIs | Host, API version, authentication, timeouts, rate limits | Contract compatible and routed to the right environment |
| Payment/email/SMS | Endpoint, credential version, idempotency, sandbox/live mode | No real side effects during tests; permissions and quotas sufficient at cutover |
| Object storage | Bucket/container, region, encryption, IAM, lifecycle | Reads/writes to right location without mixing data across environments |
| Identity provider | Issuer, audience, client ID, certificate/JWKS | Tokens verified and callback/redirect URIs valid |
| Telemetry | Metrics/log/trace endpoints, tenant, labels | Green appears distinctly on dashboards and alerts |

Record both versions and endpoints/data scopes. Recording "database works" is not enough if Green is mistakenly connecting to a staging database or wrong schema.

### 6.2. Choosing a Data Model: Shared vs. Separate

There are two common approaches:

**Shared database or data service:** Blue and Green read/write the same data source. This reduces synchronization complexity, but requires the schema and data to be compatible with both versions during the overlap period. Green smoke tests must use safe test data to avoid writing side effects into real transactions.

**Separate database per environment:** Green uses a copy, replica, or dedicated database. This isolates testing better, but requires a sync plan, monitoring replication lag, consistency checks, write-path cutover, and handling data generated during the switchover. An old copy is not sufficient if production data changes continuously.

Do not automatically duplicate every database just because application instances are duplicated. Choose the model based on consistency requirements, cutover duration, data volume, and tolerance for data loss. If sharing a database, test backward/forward compatibility. If separating databases, rehearse synchronization and write-ownership transfer.

### 6.3. Schema Migrations and the Rollback Window

Blue and Green often coexist simultaneously. If both access the same database, the schema must support both the active version and the new version during the transition, including after traffic shifts while Blue is kept for rollback.

Apply the Expand–Migrate–Contract pattern:

1. **Expand:** add new columns, tables, or fields in a way that does not break the current version.
2. **Migrate:** backfill data in batches, verify invariants, and monitor database load.
3. **Switch:** shift traffic to Green once the application and data meet criteria.
4. **Observe:** keep Blue and the old schema long enough to cover the rollback window.
5. **Contract:** remove old structures only in a subsequent release once Blue, old jobs, consumers, and old clients no longer need them.

If Green writes values that Blue does not understand, rolling the route back to Blue can cause application errors even though Blue ran fine before cutover. Verify both the schema and the **actual data values** produced by Green.

### 6.4. Queues, Workers, and Scheduled Jobs

When Blue and Green coexist, two groups of consumers might read from the same queue or run the same job. Decide:

- Should only Blue consume before cutover, or can Green consume with a separate consumer group?
- If Green test-consumes, are messages processed for real or only replayed in an isolated environment?
- Who holds the lock for exclusive tasks?
- How do you prevent sending emails, charging payments, or emitting events twice?
- At cutover, how are consumer groups/offsets transitioned?

Use idempotency, deduplication, leases/leader election, and appropriate pause/resume mechanisms. Do not merely scale Green workers to 0 while forgetting that a CronJob or scheduler can spin up new Pods automatically.

## 7. Ensuring Green Has Enough Capacity for Full Traffic

Blue-Green typically requires two application groups running concurrently during preparation and observation. Green must be capable of handling post-cutover load, not merely having enough resources for smoke tests.

Estimation:

- If Blue has N replicas, Green generally needs capacity prepared for N replicas or a count calculated from production load and SLOs.
- Total CPU/memory requests during overlap are roughly the sum of Blue requests plus Green requests.
- Add headroom for sidecars, ingress/gateway, cache warm-up, connection pools, HPA, and migration tasks.
- Cloud quotas may limit load balancers, targets, IPs, volumes, or instances.
- Databases/queues also need capacity for Green startup, cold caches, and increased concurrent connections.

Example: Blue has 8 Pods, each requesting 500m CPU and 1 GiB memory. Green is planned to also have 8 Pods with similar requests. During overlap, the two app groups alone need about 8 CPU and 16 GiB memory in requests, excluding sidecars, system components, and headroom. If the node pool only has capacity for Blue, Green may remain `Pending` and cutover cannot proceed.

Check on Kubernetes:

~~~bash
kubectl -n prod get resourcequota
kubectl -n prod describe resourcequota
kubectl -n prod get limitrange
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl -n prod get hpa
kubectl -n prod get pdb
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Note that the scheduler makes decisions based on requests and allocatable capacity, not just average CPU/memory usage. Check node affinity, taints, topology spread, Pod IPs, volume attach limits, zone capacity, and autoscaler node-provisioning time. Do not treat autoscaling as instant capacity unless you have measured its response time.

### 7.1. Different Preparation Requirements Across Strategies

| Strategy | Preparation focus | Differences when preparing the environment |
| --- | --- | --- |
| **Recreate** | Downtime window, stopping/draining old group and starting new group | Usually does not require keeping two app groups running concurrently; must accept a gap with no endpoints |
| **Rolling Update** | Compatibility between old and new Pods, maxSurge, readiness, and batch capacity | One Deployment can run two versions simultaneously; configs and data contracts must support the overlap phase |
| **Blue-Green** | Provisioning the full Green environment and verifying before cutover | Requires capacity nearly equal to a complete serving environment, dedicated route for testing, and a plan to retain Blue for rollback |
| **Canary** | Small canary group, weighted routing, and per-version telemetry | Requires traffic splitting and weighted health gates; shared dependencies can still suffer side effects from canary |

Blue-Green requires Green to be ready to absorb 100% of traffic at cutover time. Therefore, a small group sufficient for smoke testing may lack capacity for production. If you want Green to serve partial traffic before cutover, clarify whether that is an internal testing mechanism or a Canary workflow with weighted routing and dedicated criteria.

## 8. Creating and Verifying Green on Kubernetes

### 8.1. Separating Green from Blue

One implementation pattern uses a `track` label to distinguish the two Deployments. Blue serves via the primary Service; Green has a separate internal Service for smoke tests.

Example Green Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: prod
spec:
  replicas: 4
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: orders
      track: green
  template:
    metadata:
      labels:
        app: orders
        track: green
        app-version: v2.4.0
      annotations:
        release-id: orders-2.4.0-build-1842
        config-revision: orders-prod-r17
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders
          image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-config-r17
            - secretRef:
                name: orders-secret-r8
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

The digest, release ID, and ConfigMap/Secret names are placeholders or examples. Replace them with values verified by the pipeline. The Deployment label selector must match the labels in the Pod template.

Internal Service for Green:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-green
  namespace: prod
spec:
  selector:
    app: orders
    track: green
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The main Service may currently select `track=blue`. The Green Service allows testers on the internal network to call Green without changing the user route. Control access to this Service and avoid accidentally exposing it via an Ingress.

### 8.2. Checking Green Rollout and Endpoints

~~~bash
kubectl -n prod apply -f orders-green.yaml
kubectl -n prod rollout status deployment/orders-green --timeout=5m
kubectl -n prod get deployment orders-green
kubectl -n prod get pods -l app=orders,track=green -o wide
kubectl -n prod describe deployment orders-green
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders-green
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Verify:

- Desired, updated, ready, and available replica counts match.
- Pods run the exact image digest and config revision.
- No `ImagePullBackOff`, `CrashLoopBackOff`, `Pending`, or probe failures.
- EndpointSlice contains the right Ready Green Pods.
- Pods have the right ServiceAccount, security context, resource requests, and node placement.
- Logs, metrics, and traces include the release ID or `track=green` label.

### 8.3. Checking the Internal Access Path

You can call the Green Service from a test Pod in the namespace:

~~~bash
kubectl -n prod run green-check --rm -it --restart=Never --image=curlimages/curl -- +  curl -fsS http://orders-green/health/ready
~~~

The `curl` image in this example must be allowed by your organization's registry policy. If the cluster disallows ephemeral Pods, use an approved runner or testing tool. Never put real tokens or credentials on the command line or in output.

Readiness only confirms serving readiness as defined by the application. Continue with safe read/write smoke tests, verify API contracts, dependency access, and business outcomes. Avoid creating real transactions or triggering side effects during testing.

## 9. Smoke Tests, Health Gates, and Pre-Cutover Observation

### 9.1. Multi-Layer Verification

| Check category | Examples | Passing evidence |
| --- | --- | --- |
| Process and Pod | Startup, readiness, liveness, restarts | Pods stable, required replicas Ready |
| Network | DNS, TCP, TLS, internal route | Green reaches dependencies over expected network paths |
| Identity | ServiceAccount, workload identity, IAM | Reads right secrets and calls authorized APIs |
| Application | Health endpoint, API contract, smoke test | Valid requests, expected responses and status codes |
| Data | Schema, sample records, transactions, invariants | Safe reads/writes, no data corruption |
| Dependency | DB, queue, cache, storage, external API | Correct endpoints/versions, adequate quota and latency |
| Observability | Metrics, logs, traces, dashboards, alerts | Distinguishes Green from Blue and traces release ID |
| Capacity | CPU/memory, connections, queues, latency | Green can sustain target load after cutover |

### 9.2. Smoke Tests Must Not Cause Unintended Production Impact

Prioritize testing:

- Read-only endpoints and bounded queries.
- Clearly marked synthetic tenants or test data.
- Payment/email/webhook sandboxes or mocks.
- Rolled-back transactions in a test database; if using a production database, tests must be safely designed and approved.
- Green consumers/workers kept paused until ownership transfer.

If Green shares a production database, a test order-creation call can become real data, emit real messages, or trigger invoices. Identify the side effects of every API before calling it.

### 9.3. Setting Health Gates Before Switching Traffic

Before cutover, agree on PASS criteria such as:

- All Green replicas remain continuously Ready over a sufficient observation period.
- Smoke tests via the internal route succeed.
- 5xx error rates, timeouts, and p95/p99 latency are within SLOs or approved thresholds.
- No migration errors, abnormal DB locks, growing queue backlogs, or authentication failures.
- Metrics and logs are collected; alerts can distinguish the Green release.
- Confirmed sufficient capacity for 100% of expected traffic.
- Cutover operator and rollback decision-maker are on standby.

Do not use a single generic health gate number for all systems. Choose thresholds based on baselines, SLOs, traffic volume, and business sensitivity.

## 10. Preparing Cutover and Retaining Blue for Rollback

### 10.1. Before Switching

1. Finalize the release manifest, image digest, config revision, secret references, and dependency matrix.
2. Confirm Green has passed health gates and has capacity for full load.
3. Verify database/schema/data compatibility with both Blue and Green.
4. Identify the route-switching mechanism: Service selector, ingress, gateway, service mesh, or cloud load balancer.
5. Check connection draining, session affinity, WebSockets, long polling, DNS caching, and in-flight requests.
6. Define the observation window, rollback thresholds, and authorized operators.
7. Keep Blue and old artifacts/configs in a restartable state throughout the rollback window.

### 10.2. Switching the Service Selector in Kubernetes

Example main Service initially pointing to Blue:

~~~yaml
spec:
  selector:
    app: orders
    track: blue
~~~

Once Green passes requirements, update the selector:

~~~yaml
spec:
  selector:
    app: orders
    track: green
~~~

These are two states of the same Service, not two complete manifests to apply concurrently. After changing the selector, check the EndpointSlice and send requests through the public route. Updating endpoints does not mean all open connections immediately shift to Green; consider connection draining, sessions, and gateway/load balancer propagation time.

With a cloud load balancer or service mesh, replace the selector update with updating the corresponding backend pool/target group or route. Verify the controller has accepted the configuration and traffic is actually reaching Green before declaring cutover complete.

### 10.3. Post-Cutover Observation

Monitor the same set of metrics across Blue and Green:

- Request rate, 4xx/5xx, timeouts, and p95/p99 latency.
- Business success rate, duplicate transactions, payment errors, or failed orders.
- CPU/memory, throttling, restarts, and autoscaling.
- Database connections, locks, slow queries, and replication lag.
- Queue lag, dead-letters, retries, and worker activity.
- Logs/traces by release ID, track, and config revision.

Keep Blue long enough to allow rollback. Do not scale Blue to 0 or delete it right after the route switch succeeds if the rollback window has not ended. Conversely, do not allow both groups to run scheduled jobs or exclusive consumers without coordination.

### 10.4. Rolling Back the Route to Blue

If Green exceeds error thresholds, switch the Service selector or route back to Blue, then verify endpoints and live requests. Example fallback state:

~~~yaml
spec:
  selector:
    app: orders
    track: blue
~~~

A route rollback only addresses request direction. It does not automatically undo schemas, records, messages, emails, payments, or side effects created by Green. Before falling back, verify whether Blue can read data written by Green. If not, halt data changes and evaluate a roll-forward or data recovery procedure.

## 11. Common Mistakes When Preparing Green

| Symptom | Cause | Prevention |
| --- | --- | --- |
| Green runs wrong code despite matching tag | Registry tag was overwritten, different digest | Pin image digest and verify against release manifest |
| Pod Ready but dependent API returns 403 | Green workload identity or IAM lacks permissions | Verify runtime identity and policies per dependency |
| Green connects to the wrong database | ConfigMap/Secret references wrong endpoint or namespace | Version configs, verify endpoints and schema before smoke tests |
| Green uses expired/old certificate | Secret version or trust store out of sync | Check certificate chain, expiry, and secret reference |
| Green cannot be scheduled | Insufficient CPU/memory, quota, IPs, or node placement constraints | Calculate overlap capacity per node/zone and cloud quota before creation |
| Smoke tests generate real orders | Green shares production DB/queue and side effects | Use synthetic data, sandboxes, pause workers, and control test APIs |
| Green gets traffic and errors spike | Health gate checked only Pods, not business logic/capacity | Run smoke tests via real paths, load tests, and per-release telemetry |
| Rollback to Blue still errors | Green wrote schema/values Blue cannot understand | Maintain data compatibility and test rollback before cutover |
| Both Blue and Green send emails/jobs | Workers or CronJobs run in both environments | Designate owner, leader locks, pause/resume, and idempotency |

## 12. Hands-on Exercise: Preparing Green for the Orders Service

**Scenario:** Blue is running `orders` v1 with four replicas. The team prepares Green for `orders` v2, using a new image, new ConfigMap revision, new Secret reference, and an expanded database schema. Green must pass checks before receiving user traffic.

### Part A – Create the Release Manifest

1. Record release version, commit, build ID, and image digest.
2. Record config revision, secret references, runtime, and schema revision.
3. List dependency endpoints, API versions, queues/topics, caches, and IAM permissions.
4. Compare Blue and Green release manifests to identify intentional differences.

**Deliverable to record:** a release manifest containing no secret values and traceable to the tested artifact.

### Part B – Provision Green

1. Create the `orders-green` Deployment with label `track=green`.
2. Reference the approved image digest and the right ConfigMap/Secret revisions.
3. Configure requests/limits, service account, probes, and graceful shutdown.
4. Create an internal `orders-green` Service for testing without altering the public route.
5. Wait for rollout completion and verify the EndpointSlice contains the right Ready Pods.

**Deliverable to record:** digest, config revision, Pod status, endpoints, node placement, and any resolved errors.

### Part C – Verify Dependencies and Data

1. Check DNS/TLS and access permissions for databases, queues, caches, and storage.
2. Confirm Green uses the right schema and can read existing data.
3. Run safe smoke tests using synthetic records or a test tenant.
4. Inspect workers/CronJobs and ensure no unintended side effects are generated.
5. Measure CPU/memory, connection pools, latency, and capacity for full load.

**Deliverable to record:** a dependency matrix with PASS/FAIL, evidence, and an owner for each item.

### Part D – Rehearse Cutover and Rollback

1. Send requests via the internal Green Service and verify logs/metrics by release ID.
2. Confirm health gates and cutover approver.
3. In the lab environment, switch the public Service/gateway to Green.
4. Verify live requests, endpoints, and post-switch telemetry.
5. Simulate an error, switch the route back to Blue, and verify Blue can read data written by Green.
6. Measure cutover/rollback time and document the limits of data reversal.

**Completion criteria:** learners demonstrate that Green runs the exact artifact, config, and dependencies; verify health, data, and capacity before cutover; switch traffic under control; and explain the conditions for safe rollback.

## 13. Green Environment Preparation Checklist

### Artifact and Configuration

- [ ] Image/package built, tested, and identified by digest/checksum.
- [ ] Release manifest includes commit, build ID, config revision, and schema revision.
- [ ] ConfigMaps/Secrets reference exact revisions; no secret values written to files/logs.
- [ ] Feature flags and external integrations are in the appropriate pre-cutover state.
- [ ] Blue artifacts and configs remain available for rollback.

### Runtime and Permissions

- [ ] Cluster/namespace/runtime version and CPU architecture match.
- [ ] ServiceAccount, workload identity, IAM/RBAC, and registry pull verified.
- [ ] Requests/limits, node placement, storage, and security policies are appropriate.
- [ ] DNS, TLS, firewalls, NetworkPolicies, ingress/gateway, and service mesh are ready.

### Dependencies and Data

- [ ] Database/schema revision and data are compatible with Blue during the rollback window.
- [ ] Queues, consumers, CronJobs, and schedulers have pause/resume/ownership plans.
- [ ] Caches, object storage, identity provider, and external APIs point to the right endpoints.
- [ ] Smoke tests do not cause unintended production side effects.
- [ ] Backup/restore, RPO/RTO, and roll-forward plans are clear.

### Health, Capacity, and Cutover

- [ ] Green has enough Ready replicas and an accurate EndpointSlice.
- [ ] Health checks, smoke tests, metrics/logs/traces, and dashboards work.
- [ ] Capacity is sufficient for full expected traffic plus required headroom.
- [ ] Internal and public routes are separated; cutover/rollback rehearsed.
- [ ] Stop thresholds, approvers, rollback operators, and Blue retention window are defined.

**Remember:** Blue-Green only works when Green is prepared as a complete production environment. Artifacts must match the exact digest, configs must match the exact revision, runtime and permissions must align, dependencies must be compatible, data must be safe, and capacity must handle full load. Switch traffic only after these conditions are verified; retain Blue during the rollback window and remember that switching routes does not automatically undo data or side effects produced by Green.
