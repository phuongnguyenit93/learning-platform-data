# Drawing the Flow from Source Code to Served User Request

An application is only truly deployed successfully when a change from source code passes through the build, verification, packaging, distribution, configuration, and rollout process, and then serves real user requests. A green pipeline or a Pod in the `Running` state does not prove that the entire chain works correctly. The artifact might not be the one that was tested, the configuration might point to the wrong dependency, routing might not reach the new workload, or a request might return the wrong result even with an HTTP 200 status.

This capstone practice asks you to draw and explain two interconnected flows: the **software delivery flow from source to runtime** and the **request processing flow from the user through the system to the response**. You will link technical steps with identifiers, verification conditions, and evidence to answer: which code produced the running artifact, where that artifact is deployed, how the change was verified, and which components a specific request traversed before being served.

## 1. Practice Objectives

After this practice, learners will be able to:

- Draw the chain from source repository, CI/CD, artifact registry, and deployment target to the running workload.
- Distinguish between source revision, build execution, artifact digest, release ID, deployment ID, and request trace ID.
- Explain gates for testing, security, provenance, approval, configuration, and readiness.
- Describe the request path through DNS, TLS, gateway/load balancer, service, application, and dependencies.
- Correlate the runtime version with metrics, logs, traces, and deployment markers.
- Identify control points for data, traffic, and rollback capability during a rollout.
- Analyze an end-to-end failure by following evidence rather than guessing from a single symptom.
- Propose ways to verify that users actually receive the correct business outcome.

## 2. Problem Context

You are responsible for releasing an online ordering service named `orders-api`. Users submit order creation requests via web or mobile applications. The system needs to authenticate the user, read product information, check inventory, write the order to the database, emit an event for a worker to process delivery, and return the result to the client.

The sample system consists of:

| Component | Responsibility |
|---|---|
| Source repository | Stores version-controlled source code, tests, build definitions, and deployment configurations |
| CI runner | Checks out source, runs checks, and builds the artifact |
| Artifact registry | Stores container images by version and digest |
| Provenance/signing service | Records build origin and signs artifacts or attestations |
| Configuration/secret manager | Provides configurations and secret references per environment |
| Deployment controller | Applies workloads, tracks rollouts, and orchestrates traffic |
| DNS/CDN/WAF/gateway | Receives requests from clients, protects, and routes to backends |
| orders-api | Authenticates requests, orchestrates business logic, and returns responses |
| PostgreSQL | Stores orders and transaction states |
| Catalog/inventory service | Provides product information and inventory |
| Message broker | Receives `OrderCreated` events |
| order-worker | Processes events and creates delivery tasks |
| Observability platform | Collects metrics, logs, traces, alerts, and change markers |

To make the practice verifiable, assume the development team is preparing release 2.5.0 from a specific commit. The pipeline builds an OCI image, tests that image, signs the digest, and promotes the exact same digest through staging and then production. Production uses a rolling or canary rollout. During the transition, old and new versions may coexist, so schema and message contracts must remain compatible.

## 3. Two Flows to Draw and Link

Do not merge all activities into a single hard-to-read diagram. Draw two diagrams that share common identifiers:

1. **Software delivery flow:** describes how a change from source becomes a deployed and verified artifact.
2. **User request flow:** describes how a request travels from the client to the workload, through dependencies, and back to the user.

The two flows meet at the runtime deployment. The artifact digest and release/deployment ID link the delivery flow to the version serving requests. The trace ID links a specific request to the logs and spans of the components processing that request.

The main delivery flow: **Source repository → Pull request/review → CI tests and policy checks → Build artifact → Digest and provenance → Sign and publish → Verify artifact → Deploy staging → Integration/smoke tests → Release approval → Deploy production → Runtime workload → User request served.**

In the diagram, add branches for when a gate fails, when a rollout pauses, and when rolling back or rolling forward. Clearly indicate where the artifact is created, where the digest is verified, and where it is proven that the workload actually receives traffic.

## 4. Software Delivery Flow Diagram

The delivery flow should describe inputs, outputs, and step transition conditions. A reference pipeline:

1. Developer creates a change and opens a pull request.
2. Reviewer inspects content, tests, and risks.
3. CI checks out a specific commit.
4. Pipeline runs lint, unit tests, static analysis, dependency scans, and policy checks.
5. Builder creates a container image.
6. Registry stores the image and returns a digest.
7. Pipeline generates provenance, SBOM, and required attestations.
8. Signer signs the digest or attestation under an authorized identity.
9. Verifier checks the signature, signer, provenance, and policy.
10. Pipeline deploys the exact digest to staging.
11. Integration tests, migration tests, smoke tests, and security verification run in the staging environment.
12. Authorized person or policy approves the production release.
13. Deployment controller applies the artifact, config, and rollout strategy to production.
14. Readiness, traffic shift, and post-deployment verification are checked.
15. Release record stores the results and links to metrics, logs, traces, and change markers.

Each step needs to define:

- What is the exact input?
- What output or evidence does that step produce?
- What condition allows proceeding?
- On failure, how is the state recorded?
- Can it be retried, and is the operation idempotent?
- Who or which system is responsible?

For example, the build step takes the source revision and build definition and produces the image digest and build metadata. The deploy step takes the digest and config revision; it should not rebuild from a branch or resolve a mutable tag.

## 5. Identifiers Linking Steps in the Delivery Flow

Do not use a single ID for all activities. Each identifier has its own scope and must be linked in the release record.

| Identifier | Question Answered | Illustrative Example |
|---|---|---|
| Source revision | Which source code was selected? | a1b2c3d |
| Build execution ID | Which build run created the artifact? | build-8421 |
| Artifact digest | What exact content was produced? | sha256:... |
| Provenance reference | From which source and builder was the artifact built? | attestation://build-8421 |
| Release ID | Which logical release change? | rel-orders-2.5.0 |
| Deployment ID | Which application to which environment/target? | prod-orders-042 |
| Config revision | Which configuration was applied? | orders-prod-r18 |
| Request trace ID | Which spans did a specific request traverse? | trace-7f31... |
| Change event ID | Which specific change milestone was recorded? | evt-9f12 |

The release record must link source revision, build execution, artifact digest, provenance, test evidence, approval, and deployment. When requests hit runtime, telemetry must identify the service version or release group so traces and metrics can be analyzed by version.

## 6. Source and Change Checks Before Build

Before creating an artifact, the source revision and quality conditions must be determined.

Checks may include:

- Code review and approval per repository rules.
- Unit tests and business logic tests.
- Lint, formatting, and static analysis.
- Secret scanning and checks for accidentally committed credentials.
- Dependency/license policy.
- Checks for unusual changes in build definitions and scripts.
- Verification that the branch/tag/revision is permitted for release.

Do not record only the branch name because a branch can advance to another commit. Record the commit SHA or immutable source revision to identify the content that was reviewed and built.

If the pipeline runs again after source changes, that is a different build execution. Test results or approvals tied to an old artifact do not automatically apply to a new artifact.

## 7. Build, Artifact Digest, and Provenance

Artifacts must be identified by digest so staging and production use the exact same content. Versions/tags are useful for humans but do not replace digests.

The pipeline needs to record:

- Artifact name and version.
- Full digest returned by the registry or build tool.
- Source revision and build execution ID.
- Builder identity and critical toolchain versions.
- Base image and dependencies pinned by version/digest.
- Provenance and SBOM references if required by policy.
- Test/scan results tied to the digest.

Before deployment, the verifier checks the signature and signer identity, whether the provenance subject has a matching digest, whether the source/builder is authorized, and whether required attestations pass policy.

A valid signature does not prove the software is vulnerability-free. Provenance describes how the artifact was created, but its issuing source must be verified. Hashes detect changes relative to a reference digest, but the reference digest itself must come from a trusted source.

## 8. Environment-Specific Configuration and Secrets

The same artifact can run in multiple environments with different configurations. Configuration must be managed and verified as part of the release.

Example:

| Attribute | Staging | Production |
|---|---|---|
| Database endpoint | orders-staging-db | orders-prod-db |
| Catalog endpoint | catalog-staging | catalog-prod |
| Broker | orders-staging-topic | orders-prod-topic |
| Feature flag | test cohort | rollout cohort per policy |
| Resource profile | testing capacity | production-load capacity |
| Secret reference | secret/staging/orders | secret/prod/orders |

The pipeline must record the config revision and secret reference/version, without logging secret values into logs or evidence. Before deployment, validate config schema, required fields, endpoints, ports, identities, access permissions, and certificates.

A wrong config revision can cause the application to connect to the wrong database even with the right artifact. Therefore, when investigating, check both the artifact digest and the config revision for each target.

## 9. Deployment Target and Rollout

A deployment target can be a cluster, namespace, VM group, serverless service, or edge site. The release record must state the specific target, not just the service name.

Before rollout, verify:

- The target has the correct environment, region, cluster, and namespace.
- Capacity and quota are sufficient for the rollout strategy.
- Workload identity can read the config/secret references.
- Network, DNS, storage, and dependencies are ready.
- Migrations have been evaluated for compatibility and recoverability.
- Artifact digest and signature pass policy.
- Readiness/liveness/startup probes accurately reflect application state.
- Dashboards, alerts, and monitoring owners are in place.

With a rolling update, old and new versions coexist for a period. With canary, a portion of traffic is shifted first for comparison. With blue-green, the new environment is verified before cutover. Each strategy needs its own stop conditions, traffic policy, and recovery plan.

## 10. Rollout Flow and Release Gates

A rollout should not advance phases just because the apply operation finished. Actual state must be verified at each step.

Reference gates:

1. Artifact digest and config revision match the release.
2. Signature, provenance, and policy verification pass.
3. New workload starts up and readiness passes.
4. Dependencies are reachable with no initialization errors.
5. Traffic is shifted according to the expected ratio.
6. Error rate, latency, saturation, and business outcomes are within thresholds.
7. Data invariants, migrations, and message contracts show no critical discrepancies.
8. The observation window has a sufficient sample size.
9. Human/automation records the continue, pause, or recover decision.

If telemetry is insufficient for evaluation, pause the rollout and restore observability. If data integrity or security gates violate mandatory stop conditions, perform containment per the runbook.

## 11. Request Flow from User to Application

Once the workload is running, requests pass through multiple layers before reaching business logic code. A typical HTTP path is: **Browser/mobile client → DNS resolution → TLS and edge/CDN/WAF → Load balancer/API gateway → Ingress/service routing → orders-api instance → Authentication/authorization → Application validation → Catalog/inventory and PostgreSQL → Outbox/event publisher → Message broker → order-worker.** The response travels from `orders-api` through the gateway and network back to the client.

This is a logical example. Real systems may add a service mesh, API aggregation, cache, rate limiter, fraud check, or payment provider. When drawing the diagram for your system, show the components actually on the critical path and distinguish synchronous from asynchronous processing.

## 12. Explaining Each Request Stage

| Stage | Questions to Answer | Available Evidence |
|---|---|---|
| Client | Which request was sent, method/path, and timestamp? | Client logs, request ID, synthetic test |
| DNS | Which endpoint did the hostname resolve to? | DNS answer, resolver log, TTL |
| TLS/edge | Did the certificate, WAF, and edge policy accept the request? | TLS handshake, edge log, WAF decision |
| Load balancer/gateway | Which backend was the request routed to? | Route revision, target health, gateway log |
| Ingress/service | Which backend endpoint/Pod received the request? | Endpoint list, service mesh access log |
| Application | Which version processed it, and did validation and auth pass? | Application log, service version, trace |
| Dependency | Did the database/API/broker respond properly? | Dependency span, query metric, broker event |
| Response | What status and payload did the client receive, and at what latency? | Access log, trace root span, client result |
| Async processing | Did the event/worker complete the task after the response? | Message ID, consumer log, business state |

Not every step occurs within a single synchronous request. For example, the API may return 202 Accepted after writing an event to the outbox; the worker completes the task afterward. The practice must clearly state when the user receives acknowledgment of request acceptance and when the business process actually completes.

## 13. Tracing a Request End-to-End

A Trace ID links spans of a request across multiple services. A trace typically has a root span at the gateway or first service, followed by child spans for auth, catalog, database, or other APIs.

Logical trace example:

1. Gateway receives the request and creates/propagates the trace context.
2. `orders-api` creates a server span.
3. Application creates spans for validation and authorization.
4. Catalog client creates a client span calling the catalog service.
5. Database instrumentation records a span querying PostgreSQL.
6. Outbox publisher records the event or message reference.
7. Response span ends when the API returns the response.
8. Worker may start a new trace linked to the message context for asynchronous processing.

When a request times out, traces help pinpoint whether the time was spent in the gateway, application, or dependency. If the trace never reaches the application, check DNS, TLS, WAF, load balancer, and routing. If the database span is prolonged, check queries, locks, connection pools, and database health.

A Trace ID does not replace a deployment ID. A trace identifies a specific request; the deployment ID and artifact digest identify which version is deployed. Linking both sets of metadata helps determine which version handled a failing request.

## 14. Runtime Identity and Version-Scoped Telemetry

Workloads should emit metadata identifying the service and version:

- Service name and service namespace.
- Service version/release version.
- Environment, region, cluster, and namespace.
- Artifact digest in logs/resource metadata where appropriate.
- Config revision.
- Deployment ID or rollout phase in events/logs.

Metrics should use cardinality-controlled labels such as service, environment, region, and version. Do not attach unique request IDs, user IDs, or deployment IDs to every metric series. Detailed IDs are better suited for logs, traces, and change events.

During a rolling update, dashboards must distinguish between old and new versions. Looking only at aggregate metrics can mask errors from a small canary group under heavy traffic from the old version.

## 15. Data Flow and Business Consistency

For an ordering flow, the HTTP response is only part of the outcome. The system must also ensure data is written accurately and events are processed safely.

A reference design:

1. API authenticates the request and checks the idempotency key.
2. API reads product/inventory information per contract.
3. Database transaction writes the order and outbox event in the same transaction.
4. Publisher forwards the committed event to the broker.
5. Worker receives the event and processes it with deduplication/idempotency.
6. Worker updates delivery status or creates follow-up tasks.
7. Reconciliation verifies that the order state aligns with emitted events.

If the database commit succeeds but event publishing fails, the outbox ensures the event is retried later. If the worker receives a message twice, idempotency prevents duplicate business side effects. These checks must appear in integration tests and post-deployment verification.

## 16. Data Compatibility During Rollout

During rolling/canary deployments, old and new versions may read and write simultaneously. Migrations must maintain compatibility during the transition window.

An expand-and-contract sequence:

1. Expand the schema by adding new structures that old code can safely ignore.
2. Deploy code compatible with both old and new data formats.
3. Backfill in batches with checkpoints and concurrency control.
4. Gradually shift read/write paths to the new structure.
5. Reconcile data and consumers.
6. Wait for the rollback/compatibility window to close.
7. Contract old structures in a separate release.

Before rolling back, verify that the old version still understands the current schema, data, messages, cache, and sessions. If new data is incompatible, rolling forward or applying compensation may be safer than rolling back code.

## 17. Observability and Deployment Markers

To correlate changes with runtime behavior, the pipeline/controller should emit change events at actual milestones:

- Deployment requested/started.
- Artifact applied.
- Workload ready.
- Traffic shifted by phase/weight.
- Verification completed/failed.
- Rollout paused/resumed.
- Rollback started/completed.
- Configuration or feature flag changed.

Markers should include event time, recorded time, service, environment, region, release ID, deployment ID, artifact digest, config revision, phase, status, and actor. Markers must reflect actual state from the target system, not just pipeline command status.

Dashboards should display markers alongside error rate, latency, throughput, saturation, queue lag, and business metrics. When errors appear, on-call responders can check markers to see which digest/config just changed, then query logs/traces by service version.

## 18. Post-Deployment Verification

Post-deployment verification must check from infrastructure up to business logic:

- Workload is running the exact artifact digest and config revision.
- Readiness, restart count, and replica count meet expectations.
- DNS, TLS, gateway, and routing send requests to the right target.
- Synthetic requests traverse the same access path as clients.
- Error rate, latency, throughput, and saturation are within thresholds.
- Database, broker, cache, and API dependencies are functioning.
- Sample business workflows produce the correct results.
- Events/workers complete without creating duplicate side effects.
- Data invariants and reconciliation pass.
- Alerts and telemetry have no critical blind spots.

A smoke test that only hits a health endpoint is insufficient to prove users can complete business transactions. At least one end-to-end check with safe test data and clear cleanup/reconciliation is required.

## 19. Response Plan When a Gate Fails

| Failure Point | First Action | Evidence to Preserve |
|---|---|---|
| Source/test gate | Stop build/release, fix root cause | Commit, test report, CI logs |
| Build/artifact verification | Block artifact, inspect digest/signer/provenance | Build ID, digest, signature, attestation |
| Config/preflight | Stop before applying, fix config revision | Redacted config diff, validation result |
| Migration | Stop writers/rollout per runbook, determine migration state | Migration history, checkpoint, data snapshot |
| Readiness/startup | Keep traffic on old version, inspect process/config/dependencies | Pod events, startup logs, probe results |
| Traffic/routing | Pause traffic shift, verify routes and target health | Gateway logs, route revision, traffic markers |
| Business verification | Halt expansion, isolate affected data/business flow | Traces, audits, business invariants |
| Data integrity/security | Containment and engage owners/incident process | Audits, operation IDs, security/data evidence |

Do not blindly retry when an operation's outcome is unknown. Query the target system's state using the operation/deployment ID before repeating. Do not use code rollback as a substitute for data recovery.

## 20. Capstone Scenario: Releasing orders-api 2.5.0

### Scenario

Version 2.5.0 adds the `delivery_note` field and emits `OrderCreated` event version 2. Production sites are currently running 2.4.x. The release must be deployed via canary at 10%, 25%, 50%, and then 100%. Old workers may still receive events during the rollout.

### Tasks

1. Identify the source revision and required pull request checks.
2. Describe the build process and artifact identity.
3. Specify provenance, signature, and SBOM evidence.
4. Select test suites for API, database migration, broker, and worker.
5. Describe staging/production configurations and secret references.
6. Design a migration compatible with version 2.4.x.
7. Determine the deployment order for producer, consumer, and API.
8. Define canary gates for error rate, p95 latency, business success, and data mismatch.
9. Describe the order creation request flow from client to response.
10. Link request traces with release/deployment IDs and artifact digests.
11. Define actions for readiness failure, rising consumer lag, or data errors.
12. Define conditions for code rollback, roll-forward, or compensation.
13. Write a post-deployment verification checklist.
14. Store the decision record and evidence bundle for the release.

### Practice Assumptions

- Artifacts are pinned by digest and not rebuilt upon promotion.
- Database migrations use expand-and-contract.
- Consumer version 2 can read event version 1; consumer version 1 ignores optional fields if allowed by the contract.
- Canary traffic is routed proportionally and has version-differentiated metrics.
- Order creation requests use an idempotency key.
- Workers process messages with deduplication.
- All production operations have an execution/deployment record.

If any assumption does not fit your real system, explicitly note the adjustment and its impact on the compatibility window or recovery plan.

## 21. Exercise 1: Draw the Software Delivery Flow

Create a diagram from source repository to production workload. The diagram must include at minimum:

- Pull request/review.
- CI tests and policy checks.
- Build runner.
- Artifact registry and digest.
- Provenance/signature verification.
- Staging deployment and integration tests.
- Approval/release gate.
- Production target and rollout phases.
- Runtime verification and observability.
- Failure, pause, and recovery branches.

For each node, specify input, output, owner, and gate. Use the artifact digest across environments to prove staging and production run the exact same content.

## 22. Exercise 2: Draw the User Request Flow

Draw a `POST /orders` request from client to response. The diagram must show:

- DNS, TLS, and edge security.
- Load balancer/API gateway.
- Ingress/service routing.
- Application instance and service version.
- Authentication/authorization.
- Catalog/inventory dependency.
- Database transaction and outbox.
- Broker and asynchronous worker processing.
- Response back to client.
- Metrics, logs, and traces emitted at appropriate stages.

Mark components on the synchronous critical path versus components processed after the response. Note points where timeouts, retries, or side effects can occur.

## 23. Exercise 3: Link Both Diagrams with Evidence

Choose a release ID and create a traceability table:

| Evidence | Required Identifiers | Question Answered |
|---|---|---|
| Source record | Source revision | Which source code was released? |
| Build record | Build execution ID | Which build created the artifact? |
| Artifact record | Digest | What exact content was tested and deployed? |
| Provenance/signature | Subject digest, signer identity | Where was the artifact built and who signed it? |
| Test report | Digest, test suite revision | Which exact artifact passed tests? |
| Approval | Release ID, digest, environment | Who authorized deploying what content and where? |
| Deployment record | Deployment ID, digest, config revision | Which artifact/config was applied to the target? |
| Change marker | Event ID, event time, phase | When did the workload/traffic change? |
| Request trace | Trace ID, service version | Which version and dependencies did a specific request traverse? |
| Business verification | Test/operation ID, result | Did the user receive the correct business outcome? |

If a piece of evidence cannot be linked to its corresponding digest or release/deployment, note the gap and how to remediate it.

## 24. Exercise 4: End-to-End Incident Analysis

During the 10% canary, users in one region report slow order creation. The gateway returns 504 for some requests. New Pods remain Ready, CPU is normal, yet p95 increases and consumer lag rises.

Build an investigation procedure:

1. Open deployment markers to identify the traffic shift time, digest, and config revision.
2. Segment metrics by version, region, and endpoint.
3. Open traces of slow requests to identify the time-consuming span.
4. Check database queries/locks, catalog latency, broker publishing, and worker processing.
5. Verify whether timed-out requests committed orders using operation ID/idempotency key.
6. Determine whether errors affect only the canary or also the control group.
7. Decide to continue, pause, or recover per the gates.
8. If rolling back, verify data/schema/message compatibility first.
9. Run business reconciliation and verify metrics after the action.
10. Record the decision record, incident timeline, and follow-ups.

Do not conclude the fault is in the database solely because consumer lag increased. Lag can be caused by slow workers, broker issues, invalid events, or a congested worker dependency. Use traces and metrics at each hop to isolate the bottleneck.

## 25. Exercise 5: Recovery Testing

Design a scoped drill for one of the following scenarios:

- Primary artifact registry becomes unreachable.
- Wrong secret reference in production.
- Primary database loses connectivity.
- Broker stops accepting messages.
- Ingress route points to the wrong service port.
- One region loses connectivity to the control plane.

Before the drill, document:

- Failure domain and expected blast radius.
- RTO/RPO or target recovery time.
- Start conditions, stop conditions, and facilitator.
- Data/traffic/side effects that could be impacted.
- How to observe and which evidence to preserve.
- Recovery plan and exit criteria.

After the drill, record actual duration, before/after state, missing/duplicate data, deviations from targets, and remediation items. Do not run destructive tests in production without proper scoping and approval.

## 26. Deliverables to Submit

A complete capstone should include the following deliverables:

1. **Delivery flow diagram:** source-to-runtime diagram, including gates and recovery branches.
2. **Request flow diagram:** client-to-response diagram, including synchronous and asynchronous dependencies.
3. **Traceability matrix:** mapping source, build, digest, provenance, tests, approvals, deployments, and traces.
4. **Release plan:** targets, rollout strategy, phases, gates, owners, and stop conditions.
5. **Data compatibility plan:** migrations, expand-and-contract, consumer compatibility, and rollback window.
6. **Verification plan:** smoke/integration/business tests and metrics to monitor.
7. **Incident runbook:** triage, containment, rollback/roll-forward, and reconciliation.
8. **Evidence bundle:** test reports, artifact identities, approvals, deployment markers, and verification results.
9. **Review notes:** assumptions, limitations, residual risks, and design decisions.

Diagrams need legends, flow directions, trust/network boundaries, and component names. No specific cloud product is required; if choosing a platform, specify which components are managed services and which are self-operated by the team.

## 27. Capstone Evaluation Criteria

| Criterion | Suggested Weight | Passing Evidence |
|---|---:|---|
| Complete delivery flow | 15% | Source to production with gates, outputs, and failure paths |
| Artifact identity and supply chain | 15% | Digest, provenance, signature, and test evidence are linked |
| End-to-end request flow | 15% | Includes DNS/routing/application/dependencies/response and async path |
| Data and compatibility | 15% | Migrations, version skew, idempotency, and recovery are explained |
| Rollout and release gates | 15% | Includes baseline, canary phases, continue/pause/recover thresholds |
| Observability and traceability | 10% | Markers, metrics, logs, traces, and IDs can be correlated |
| Incident/recovery | 10% | Includes triage, containment, rollback/roll-forward, and verification |
| Documentation quality | 5% | Clear diagrams, transparent assumptions, verifiable evidence |

A passing score is not based on the number of tools listed. A simple design that accurately reflects boundaries, identifiers, step-transition conditions, and error handling is more valuable than a complex diagram that cannot be verified.

## 28. Self-Assessment Checklist

**Source and Build**

- [ ] Source revision is immutably identified.
- [ ] Review, unit tests, static analysis, and policy checks have results.
- [ ] Build execution and builder identity are recorded.
- [ ] Artifact has an immutable digest and registry reference.
- [ ] Provenance, signature, and SBOM are verified per policy.

**Release and Deployment**

- [ ] Staging and production use the same artifact digest upon promotion.
- [ ] Config revision and secret references match the target.
- [ ] Migrations and compatibility window have been checked.
- [ ] Deployment target, rollout phases, and owners are clear.
- [ ] Readiness, traffic shift, and post-deployment gates have evidence.
- [ ] Continue/pause/recover actions have thresholds and decision records.

**Request and Runtime**

- [ ] Request flow from client to response is fully drawn.
- [ ] DNS, TLS, gateway, ingress, and service routing are described.
- [ ] Authentication, authorization, and dependencies are shown.
- [ ] Synchronous/asynchronous paths are distinguished.
- [ ] Request traces can be correlated with service version.
- [ ] Business outcomes are verified beyond HTTP status.

**Observability and Recovery**

- [ ] Deployment markers include digest, config revision, and timestamp.
- [ ] Metrics are segmented appropriately by service/version/region.
- [ ] Logs and traces do not expose secrets or sensitive data.
- [ ] A mechanism exists to determine whether a request/transaction committed after a timeout.
- [ ] Rollback checks data compatibility and side effects.
- [ ] Runbooks and appropriate RTO/RPO or recovery targets exist.
- [ ] Evidence bundle is sufficient to reconstruct the release and incident.

## 29. Common Mistakes

- **Drawing only CI/CD without drawing runtime requests:** fails to prove which path serves users.
- **Drawing only the request flow without linking to the artifact:** makes it impossible to know which version is handling requests.
- **Using tags instead of digests:** fails to guarantee the same content is tested and deployed.
- **Treating a green pipeline as a successful release:** workloads, routing, or business logic can still fail.
- **Treating Pod Ready as a successful user request:** DNS, gateway, auth, or dependencies can fail.
- **Checking only HTTP 200:** the response may not reflect business outcomes or asynchronous tasks.
- **Ignoring config revision:** the same artifact with a different configuration can behave differently.
- **Not linking traces and deployment markers:** makes it hard to tell which release caused failing requests.
- **Not checking data during a rolling update:** old and new versions may read/write incompatibly.
- **Retrying after timeout without reconciliation:** can create duplicate orders or side effects.
- **Rolling back code without checking the schema:** the old version may fail to read new data.
- **Not recording decisions:** makes it hard to explain why a rollout continued, paused, or recovered.

## 30. Practice Conclusion

A reliable deployment system must connect two stories: what software was built and put into runtime, and how user requests traveled through that system. The delivery flow proves the origin, integrity, testing, approval, and deployment state of the artifact. The request flow proves the path through DNS, edge security, routing, application, and dependencies to the user outcome. Immutable identifiers, deployment markers, traces, and business verification link the two flows into an investigable chain.

Upon completing the capstone, learners should be able to pick a specific request or release and trace the evidence from source revision to artifact digest, deployment target, service version, dependencies, and business outcome. If a link in the chain lacks evidence, that is a gap to document and remediate in the operational design.
