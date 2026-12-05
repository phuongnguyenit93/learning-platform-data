# Canary Release, Configuration Rollback, and Reconciling Every Client's State

In this project, you will build a controlled configuration release workflow for multiple Spring Boot applications using Spring Cloud Config. A change in the Git repository is packaged as an identified release, rolled out first to a canary group, tracked across every Config Client, and then expanded gradually. If a defect is detected, operations can return clients to a known-good configuration release and verify that every instance converges on the intended state.

The goal is more than simply calling the refresh endpoint. A release is complete only when you know exactly which client received which release, when it last refreshed, which instances remain out of sync, and how to recover if the new configuration causes errors. The workflow must also preserve rollback capability throughout the rollout window.

## 1. Expected Outcomes

After completing this lab, you will have:

- A Git Config repository containing shared, per-application, and per-profile configuration.
- A configuration release with an immutable label/tag and a non-sensitive `config.release-id`.
- A Config Server returning the expected Environment by application, profile, and label.
- Canary Config Clients fetching configuration from the new release while the stable group remains on the previous release.
- A mechanism to record revision, label, `lastRefreshAt`, and refresh status on each instance.
- A workflow to refresh the canary, expand the rollout, and reconcile every client's state.
- A rollback procedure to the previous release, including cases requiring a client restart to switch labels.
- Approval, observability, security, and release-closure checklists.

## 2. Lab Architecture

We simulate a platform with two applications, `orders` and `payments`. Both fetch configuration from one Config Server. Each application runs multiple instances. The Git repository holds the configuration files, while deployment configuration determines which label each client uses.

```mermaid
flowchart TB
    Repo[(Git Config Repository)] -->|tag config-r17 / config-r18| CS[Spring Cloud Config Server]
    CS -->|Environment: application/profile/label| O1[orders stable clients]
    CS -->|Environment: canary label| O2[orders canary client]
    CS -->|Environment: stable label| P[payments clients]
    GitOps[Deployment config / environment variables] -->|SPRING_CLOUD_CONFIG_LABEL| O1
    GitOps -->|candidate label| O2
    GitOps -->|stable label| P
    Broker[(RabbitMQ / Kafka)] <--> Bus[Spring Cloud Bus]
    Bus --> O1
    Bus --> O2
    Bus --> P
    O1 --> Obs[Instance status inventory]
    O2 --> Obs
    P --> Obs
```

Roles:

| Component | Responsibility |
| --- | --- |
| Git Config repository | Stores reviewed configuration content and history |
| Release tag/label | Identifies the configuration snapshot to deploy |
| Config Server | Returns `Environment` by application/profile/label |
| Config Client | Loads configuration, refreshes Environment, and updates eligible beans |
| Deployment system | Assigns labels to each client group, restarts/rolls out as needed |
| Spring Cloud Bus | Broadcasts refresh events to selected clients |
| Status inventory | Collects release markers and refresh timestamps from each instance |

In this example, `orders-canary-1` uses the new release `config-r18`, while `orders-1`, `orders-2`, and `payments-1` remain on `config-r17`. Only after the canary passes its checks does the rollout move the remaining instances to `config-r18`.

## 3. Release and Rollback Principles

Before taking action, agree on these principles:

1. Every configuration release has a unique identifier.
2. Prefer immutable Git tags or commit SHAs for exact content reproducibility.
3. The label a Config Client uses must be supplied from deployment/local configuration before Config Data import runs.
4. Never attempt to change `spring.cloud.config.label` solely by editing a remote property and assuming the client will re-query the new label on its own.
5. Expand the rollout only after the canary passes functional, safety, and operational checks.
6. Retain the previous release throughout the rollback window.
7. Never delete tags, commits, secret versions, or artifacts still referenced by running releases.
8. Never treat HTTP 200 from Config Server or a successful Bus publish as proof that all clients applied the configuration.

**Note on labels:** A Config Client needs its label before calling Config Server. It can be supplied via the `SPRING_CLOUD_CONFIG_LABEL` environment variable, a command-line argument, or local configuration. When switching a running client from one tag to another, the simplest and most predictable workflow is updating deployment configuration and restarting/rolling out that client. The standard refresh endpoint reloads configuration using current lookup parameters; it does not change the client's bootstrap label by itself.

## 4. Prepare the Git Config Repository

Create a dedicated repository for the lab, for example:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders.yml
├── orders-prod.yml
├── payments.yml
└── payments-prod.yml
```

`application.yml` contains shared values. Application files contain service-specific settings. `-prod` profile files override values suitable for production.

### Initial Release: `config-r17`

`application.yml`:

```yaml
config:
  release-id: config-r17
  published-at: "2026-11-27T09:00:00Z"

platform:
  connect-timeout: 500ms
  logging:
    level: INFO
```

`orders.yml`:

```yaml
orders:
  checkout:
    enabled: true
    max-items: 20
  api:
    read-timeout: 3s
```

`orders-prod.yml`:

```yaml
orders:
  checkout:
    max-items: 20
  api:
    read-timeout: 3s
```

`payments.yml`:

```yaml
payments:
  authorization:
    strict-mode: true
  api:
    read-timeout: 2s
```

`payments-prod.yml`:

```yaml
payments:
  authorization:
    strict-mode: true
  api:
    read-timeout: 2s
```

Commit and tag the release:

```bash
git add application.yml application-prod.yml orders.yml orders-prod.yml payments.yml payments-prod.yml
git commit -m "Release config r17"
git tag -a config-r17 -m "Configuration release r17"
git push origin main --tags
```

The commands above assume the `main` branch and `origin` remote are configured. Use a dedicated lab repository; never push to a production repository without going through the approval process.

Tag `config-r17` is a stable configuration milestone. When releasing new content, create a new commit and a new tag `config-r18`; never move old tags so rollbacks remain reproducible.

## 5. Configure Config Server

Config Server must point to the right repository and be able to read tags. Example configuration:

```yaml
server:
  port: 8888

spring:
  application:
    name: configserver
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

This is an illustrative configuration; in a lab environment you can point `uri` to a local/bare repository. Git credentials must be injected via a secret manager or secure injection mechanism, never written into files or embedded in URLs.

The Config Server API follows:

```text
GET /{application}/{profile}/{label}
```

Example fetching configuration for `orders`, profile `prod`, label `config-r17`:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/orders/prod/config-r17
```

The Environment response contains application, profiles, label, version, and property sources. `version` can indicate the Git backend revision. Never print the entire response to logs in production because property sources may contain decrypted secrets.

Query only safe metadata when inspecting:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/orders/prod/config-r17 \
  | jq '{name, profiles, label, version}'
```

If you need to inspect `config.release-id`, extract only that specific key from the property sources after confirming it is non-sensitive metadata. Never dump `.propertySources[].source` in full.

## 6. Configure Config Clients with a Stable Label

A client using the Config Data API:

```yaml
spring:
  application:
    name: orders
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
```

The stable deployment group provides the label:

```text
SPRING_CLOUD_CONFIG_LABEL=config-r17
```

The canary deployment group provides:

```text
SPRING_CLOUD_CONFIG_LABEL=config-r18
```

With compatible Spring Boot/Spring Cloud Config versions, relaxed binding maps this environment variable to `spring.cloud.config.label`. The label value must be available on the client side before Config Data import runs. Do not place the sole label inside the remote Config repository because the client needs the label to request that repository.

In multi-application systems, each client declares its own `spring.application.name`. They may share the Config Server URL, while labels and profiles should be managed per deployment group.

## 7. Add a New Release `config-r18`

Suppose the team wants to test changing `orders`'s cart limit and API read timeout. Create the change in a release candidate branch:

`application.yml`:

```yaml
config:
  release-id: config-r18
  published-at: "2026-11-27T10:00:00Z"

platform:
  connect-timeout: 500ms
  logging:
    level: INFO
```

`orders-prod.yml`:

```yaml
orders:
  checkout:
    max-items: 25
  api:
    read-timeout: 4s
```

`payments-prod.yml` retains the previous release's content if it is out of scope for the change. This allows the same release snapshot to carry a new marker while changing only the approved configuration group.

Before tagging:

- Parse all YAML files and check for duplicate keys.
- Run schema/binding/validation checks for `orders/prod` and consumers inheriting `application.yml`.
- Review changed keys, defaults, and business limits.
- Secret-scan the diff and verify no real credentials exist.
- Obtain review from the `orders` and config platform owners.
- Confirm the rollback release `config-r17` remains available.

After all gates pass, commit and create the tag:

```bash
git add application.yml orders-prod.yml
git commit -m "Prepare orders canary config r18"
git tag -a config-r18 -m "Configuration release r18"
git push origin main --tags
```

If the release candidate branch differs from `main`, merge per repository workflow before creating the tag. Record the actual commit SHA and link it with `config-r18` in the release record.

## 8. Verify the Release Candidate Before Deployment

Query Config Server directly with the exact parameters:

```bash
curl --fail --silent --show-error \
  http://localhost:8888/orders/prod/config-r18 \
  | jq '{name, profiles, label, version}'
```

Verify:

| Check | Expected Result |
| --- | --- |
| `name` | `orders` |
| `profiles` | Contains `prod` |
| `label` | `config-r18` |
| `version` | Git revision matching the released commit |
| Release marker | `config-r18` in non-sensitive metadata |
| Property sources | Required shared and application-specific sources present |

HTTP 200 is not enough. You must verify the right label and changed key values. To avoid exposing secrets, query only an allowlist of non-sensitive keys or test binding through a properly scoped test client.

## 9. Record State on Each Config Client

Each client instance should expose at minimum:

- Application name.
- Instance ID or pod name.
- Active profile.
- Config label assigned by deployment.
- Currently applied `config.release-id`.
- Git revision if a trusted metadata channel exists.
- Initial load timestamp.
- Last successful refresh timestamp.
- Latest refresh outcome.

A status table might look like:

| Application | Instance | Profile | Requested Label | Applied Release ID | Last Refresh | Result |
| --- | --- | --- | --- | --- | --- | --- |
| orders | orders-1 | prod | config-r17 | config-r17 | 09:10Z | success |
| orders | orders-2 | prod | config-r17 | config-r17 | 09:11Z | success |
| orders | orders-canary-1 | prod | config-r18 | config-r18 | 10:05Z | success |
| payments | payments-1 | prod | config-r17 | config-r17 | 09:12Z | success |

Requested label and applied release ID are two different pieces of information. The label tells you which source the client requested; the release marker tells you which configuration set the client actually loaded. Both fields should be cross-checked to detect clients pulling the wrong source or inconsistent metadata.

### Sample Metadata Record

```java
public record ConfigReleaseStatus(
        String application,
        String instanceId,
        String profile,
        String requestedLabel,
        String appliedReleaseId,
        Instant initialLoadedAt,
        Instant lastRefreshAt,
        String lastRefreshResult) {
}
```

The application can use an `InfoContributor` to publish allowlisted metadata via `/actuator/info`. When refresh finishes, the tracker updates the snapshot; never include passwords, tokens, or property sources in the response.

Example response:

```json
{
  "configuration": {
    "application": "orders",
    "instanceId": "orders-canary-1",
    "profile": "prod",
    "requestedLabel": "config-r18",
    "appliedReleaseId": "config-r18",
    "initialLoadedAt": "2026-11-27T10:01:00Z",
    "lastRefreshAt": "2026-11-27T10:05:12Z",
    "lastRefreshResult": "success"
  }
}
```

These fields are an illustrative contract that must be implemented in the client. Do not assume all fields exist out of the box in Actuator or Config Client. The `info` endpoint must be secured per operational policy.

## 10. Prepare Canary Rollout

Before deploying, list the instances and target releases:

| Group | Instance | Target Label | Target Release ID |
| --- | --- | --- | --- |
| Canary | orders-canary-1 | config-r18 | config-r18 |
| Stable | orders-1, orders-2 | config-r17 | config-r17 |
| Stable | payments-1, payments-2 | config-r17 | config-r17 |

Only the canary instance gets its deployment environment updated to `SPRING_CLOUD_CONFIG_LABEL=config-r18`. Stable clients remain on `config-r17`.

If using Kubernetes, deploy the canary as a separate Deployment or a group of Pods with distinct labels/selectors. Never change the environment variable on the entire stable Deployment when the goal is only to test one instance.

When changing labels, create new Pods or restart clients per the deployment workflow so Config Data import reads the new label at startup. Avoid modifying a variable directly in the deployment system without rolling out the corresponding Pods.

## 11. Start Canary and Perform Initial Verification

Once the canary starts:

1. Check readiness and health.
2. Check the application name/profile/label used by the client.
3. Read `/actuator/info` using an operator identity.
4. Confirm `requestedLabel=config-r18` and `appliedReleaseId=config-r18`.
5. Verify the corresponding Git revision or release record.
6. Run business smoke tests covering the updated configuration.
7. Compare logs, error rate, and latency against baseline.

Do not expose `/actuator/env` publicly to inspect values. If you must check values, use a secured internal endpoint or a dedicated diagnostic check returning only non-sensitive results.

Example metadata check:

```bash
curl --fail --silent --show-error \
  -H "Authorization: Bearer ${OPS_TOKEN}" \
  https://orders-canary.internal.example/actuator/info \
  | jq '.configuration | {application, instanceId, profile, requestedLabel, appliedReleaseId, lastRefreshAt, lastRefreshResult}'
```

Do not enable shell tracing (`set -x`) when using tokens. Tokens are issued only to operators and must never be saved in log files or CI artifacts.

## 12. Refresh the Canary

Once the canary starts with label `config-r18`, its initial configuration is loaded from that release. When a subsequent change occurs in the same mutable source or you need to test the refresh flow, you can call the canary instance's refresh endpoint:

```bash
curl --fail --request POST \
  -H "Authorization: Bearer ${OPS_TOKEN}" \
  https://orders-canary.internal.example/actuator/refresh
```

The refresh endpoint must be exposed and protected with appropriate security. It reloads configuration using current lookup parameters; it does not switch the client's label to another tag on its own.

If the system uses Spring Cloud Bus, you can emit a refresh event via the broker. For a single canary, calling refresh directly keeps the blast radius clear. If using Bus destination targeting, verify the destination pattern and running service identity to avoid broadcasting to all clients accidentally.

After refresh, verify:

- Request/refresh result succeeded.
- `lastRefreshAt` is newer than the previous timestamp.
- `appliedReleaseId` equals the target release.
- Refresh-scoped beans or supported components use the new values.
- Smoke tests and business metrics continue to pass.

An updated `Environment` does not mean every singleton bean automatically changed. Beans capturing constructor values may need `@RefreshScope`, rebinding, or a dedicated update mechanism. Connection pools, client SDKs, and open resources may require controlled replacement.

## 13. Expand the Rollout in Waves

Expand only after the canary meets criteria over the agreed observation window. For example:

| Phase | Percentage/Group | Promotion Criteria |
| --- | --- | --- |
| Canary | 1 instance | Startup, binding, smoke tests, and telemetry pass |
| Wave 1 | 10% of instances | No critical errors; correct revision; latency/error rate within bounds |
| Wave 2 | 50% of instances | Every client in wave converged; no drift or refresh failures |
| Wave 3 | 100% of instances | All target clients report new release and business metrics stay stable |
| Soak | All over observation window | No delayed errors, background job issues, or untested consumer failures |

Percentages are illustrative. For services with few instances, roll out replica by replica or zone by zone. For multiple applications, roll out by application group and dependency order.

In each wave:

1. Update the label in that group's deployment configuration.
2. Roll out/restart the exact number of selected instances.
3. Wait for readiness.
4. Reconcile label and release marker on every instance.
5. Run smoke tests and monitor metrics.
6. Record timestamp, commit, approver, and outcome.
7. Proceed only when no unexpected instances remain.

## 14. Reconcile Every Client's State

Build an inventory of clients in the release scope. For each instance, compare observed state against desired state.

| Observed State | Interpretation | Action |
| --- | --- | --- |
| Correct label and release ID, refresh succeeded | Converged | Continue monitoring |
| Correct label but old release ID | Client failed to load expected snapshot or marker out of sync | Check Config Server response, cache, and refresh result |
| Old label but new release ID | Deployment metadata and remote content mismatched | Check overrides, branch/tag mapping, and markers |
| New label but instance not ready | Rollout incomplete | Wait within deadline or investigate startup |
| `lastRefreshAt` too old | Client may have missed event or not refreshed | Check Bus/HTTP notifier and client logs |
| Instance missing from inventory | Pod/job unregistered or telemetry missing | Check discovery, scrape targets, and deployment inventory |
| Refresh failed | Client could not confirm new state | Hold wave, investigate failure, and prepare rollback |

Do not compare only the overall release ID. Reconcile by application, profile, instance, and label. Two applications may share a release tag yet have different property sources based on application name.

### Wave Completion Criteria

- Every expected instance appears in the inventory.
- `requestedLabel` matches the target label.
- `appliedReleaseId` matches the target release ID.
- `lastRefreshResult` is `success`, or the instance booted cleanly with that release.
- No old instances remain serving traffic unexpectedly.
- Smoke tests and metrics meet thresholds.
- No secrets, tokens, or Environment contents were written to logs.

If the inventory is missing an instance, never treat the wave as "converged" just because visible instances look right. Distinguish among `missing`, `unknown`, `stale`, and `converged`.

## 15. Use Spring Cloud Bus for Broad Refreshes

Spring Cloud Bus can broadcast refresh events via RabbitMQ or Kafka so many instances receive the same event. Typical Actuator endpoint:

```text
POST /actuator/busrefresh
```

The endpoint ID and path mapping depend on Actuator version and configuration. Expose it only when Bus and a broker are configured.

During a canary release:

- You can call `/actuator/refresh` directly on the canary.
- You can use Bus with destination targeting if supported by your version and the destination config has been verified.
- If broadcasting to all clients, each client refreshes using its own current label; ensure stable clients remain pinned to the old release.
- Never assume a successful Bus publish means every consumer processed it successfully.

After publishing a Bus event, reconcile each client via the inventory. Check broker consumer lag, event IDs, client refresh results, and revisions. Never infer that all instances updated from a single aggregate metric.

## 16. Criteria for Continuing or Halting a Rollout

Before releasing, the team must agree on halt thresholds. For example:

| Metric / Condition | Example Halt Threshold |
| --- | --- |
| Config Client startup failure | Any new configuration-related error in the canary |
| Refresh failure | A canary instance fails to refresh within deadline |
| Release mismatch | `appliedReleaseId` does not equal target release |
| Service HTTP 5xx | Rises above baseline or defined SLO threshold |
| Latency | p95/p99 exceeds approved threshold |
| Business errors | Abnormal spike in checkout/payment failures |
| Missing instance | Unexplained absence of an instance from inventory |
| Secret/security | Any sign of secret exposure or unintended policy relaxation |

Actual thresholds must be grounded in SLOs and application characteristics. Never treat example numbers as universal production standards.

When a halt condition triggers:

1. Stop the next rollout wave.
2. Preserve the release tag and observation evidence.
3. Determine whether the fault lies in config content, code, backend, or refresh mechanics.
4. Decide whether to fix forward on a new release or roll back to a known-good release.
5. Record the decision and approver.

## 17. Roll Back to the Previous Release

Suppose `config-r18` increases checkout errors. The prior release `config-r17` still exists in Git and stable clients are still using it.

### Case A: Clients Pinned with an Immutable Tag

To roll back the canary:

1. Update the canary's deployment config to `SPRING_CLOUD_CONFIG_LABEL=config-r17`.
2. Roll out/restart the canary so Config Data import reads the new label.
3. Wait for readiness and verify `requestedLabel=config-r17`.
4. Confirm `appliedReleaseId=config-r17`.
5. Run smoke tests and watch metrics.
6. Once the canary stabilizes, decide whether to roll back already-deployed waves or hold at the current scope.

Do not expect calling `/actuator/refresh` alone to change the label from `config-r18` back to `config-r17`; the label is a client lookup parameter that normally must be changed in local/deployment configuration followed by a restart.

### Case B: Clients Tracking a Mutable Branch

If clients track a branch like `main`, reverting the commit on the branch can cause the next fetch to receive the restored older content. However:

- Understand the Git backend's caching/`refresh-rate`.
- Config Server replicas may fetch at different times.
- Never rewrite shared branch history if repository policy forbids it.
- Verify the actual revision on every replica and every client.

For more reproducible rollbacks, prefer releasing via immutable tags/commits and switching clients to the older label.

## 18. Verify After Rollback

A rollback is complete only when clients have applied the older release and business behavior recovers.

Checklist:

| Check | Expected Result |
| --- | --- |
| Deployment label | `config-r17` |
| Config Server Environment | Correct label and revision for release r17 |
| Client release marker | `config-r17` |
| Last refresh/startup | Timestamp after rollback began |
| Readiness | Healthy/ready |
| Business smoke test | Pass |
| Error rate/latency | Back within acceptable bounds |
| Inventory | No target instances unexpectedly still running r18 |

If a client reports the old label while its marker remains `config-r18`, inspect remote property sources, local overrides, and how the application reads the marker. If the marker is old yet beans still exhibit new behavior, inspect bean lifecycles, singleton state, and unrefreshed/unrecreated resources.

## 19. Manage the Rollback Window and Old Releases

Preserve required releases during the rollback window:

- Git tags and commits remain intact.
- Config Server can still fetch older labels.
- Secret versions and encryption materials needed by older releases remain valid.
- Application artifacts compatible with older releases remain stored.
- Deployment manifests/Helm values for each wave can be restored.
- Dashboards and release records retain state history.

Never retain revoked secrets or certificates just to support rollback. If an older release depends on a compromised credential, produce a safe rollback release with updated secrets/certificates.

Close the rollback window only when application and platform owners confirm the older release is no longer a supported recovery target.

## 20. Secure the Release Workflow

Release metadata should be non-sensitive. Never place passwords, tokens, private keys, or sensitive secret paths in `config.release-id`, labels, logs, or dashboards.

Endpoints to protect:

- Config Server's Environment API if responses contain sensitive configuration.
- `/actuator/info` if it publishes revision and instance metadata.
- `/actuator/refresh` and `/actuator/busrefresh` because they can alter runtime configuration.
- Config Server `/monitor` if receiving webhooks from Git providers.

Controls:

- TLS/mTLS or OAuth2 service identities for connections.
- Role-based and application-scoped authentication/authorization.
- Network policies permitting only operators/pipelines to call administrative endpoints.
- Verified and periodically rotated webhook signatures/tokens.
- Audit logs tracking who released, refreshed, or rolled back, and when.
- Secret redaction across logs, traces, error responses, and CI outputs.
- Never expose `/actuator/env` or the full Environment to general dashboards.

## 21. Automate State Reconciliation

A pipeline or deployment controller can produce a target manifest:

```yaml
release:
  id: config-r18
  label: config-r18
  applications:
    - name: orders
      profile: prod
      instances:
        - orders-canary-1
```

This is an illustrative rollout management manifest, not a built-in Spring Cloud Config schema. The controller reads instance inventory from the orchestrator/service registry and collects allowlisted metadata from each client.

Reconciliation logic can be expressed as:

```text
for each expected instance:
    if instance is missing:
        state = UNKNOWN
    else if requestedLabel != targetLabel:
        state = WRONG_LABEL
    else if appliedReleaseId != targetReleaseId:
        state = RELEASE_MISMATCH
    else if lastRefreshResult != SUCCESS:
        state = REFRESH_NOT_CONFIRMED
    else:
        state = CONVERGED

release is complete only when every required instance is CONVERGED
```

In real deployments, account for newly starting instances, terminating instances, scheduled jobs, and clients that do not expose metadata. Classify instances by rollout status rather than treating silent instances as successful.

## 22. Troubleshooting Project Failures

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Config Server cannot find label | Tag/branch not pushed or wrong label name | Check `git show-ref` and the Environment API |
| Canary still uses old release | Environment variable not updated or Pod not restarted | Check deployment spec and runtime label |
| Canary has new label but old marker | Config Server serves old source, cache, or marker file unchanged | Compare Git revision, Config Server replicas, and property sources |
| Stable client unexpectedly uses new release | Label overridden via environment/deployment or tracking mutable branch | Check effective client properties and label pinning |
| `/actuator/refresh` returns 404 | Endpoint not exposed or missing Spring Cloud Context | Check dependencies, enabled flags, and management base path |
| Refresh returns 403 | Security/CSRF policy blocks operator | Check authentication, roles, and request method |
| Bus event published successfully but client unchanged | Consumer offline, broker lag, or refresh failed | Cross-check broker, client logs, and status inventory |
| Some instances missing | Incomplete discovery/scraping/inventory | Cross-check orchestrator and monitoring targets |
| Rollback label changed yet beans still use new values | Singleton bean holds state or resources were not replaced | Check `@RefreshScope`, rebinding, and lifecycle |
| Config Server replicas return different revisions | Inconsistent local clone/cache fetch | Check each replica, Git fetch, and backend state |
| Rollback fails due to secrets | Old release uses rotated credentials/certificates | Prepare rollback-compatible secrets or a safe forward fix |

## 23. Complete Drill Scenario

Run in an isolated staging or lab environment:

1. Create release `config-r17`, push the tag, and confirm Config Server returns the expected revision.
2. Start two stable clients `orders-1` and `orders-2` with label `config-r17`.
3. Record the initial state of all clients.
4. Commit a change to `orders-prod.yml`, update the marker to `config-r18`, and create an immutable tag.
5. Query the Config Server API for `orders/prod/config-r18`, verifying the revision and non-sensitive keys.
6. Deploy one canary client with label `config-r18`.
7. Verify the canary marker and initial load timestamp.
8. Test refreshing the canary, verifying the timestamp and bean behavior.
9. Observe the canary over the observation window; decide whether to proceed or halt.
10. If passing, transition stable waves to label `config-r18`, restart, and reconcile the inventory.
11. If failing, switch the canary or deployed waves back to `config-r17`, restart, and verify rollback.
12. Confirm all target instances have converged and no clients run unintended releases.
13. Archive the release record, canary outcome, rollout/rollback decision, and status evidence.

## 24. Acceptance Criteria

The project meets requirements when:

- Config Server returns the expected Environment for at least two applications and target profiles.
- Git releases have immutable labels/tags and recorded commit SHAs.
- The canary uses the new label while the stable group remains on the old label.
- Non-sensitive release markers can be reconciled on every client.
- Status inventory distinguishes converged, stale, failed, and missing states.
- Canary refresh is verified via timestamp, revision, and smoke tests.
- Rollout has explicit gates and can halt before subsequent waves.
- Rolling back to the old label works via the restart/rollout workflow.
- Every target instance is reconciled after rollback or completed rollout.
- Administrative endpoints are secured and no secrets are exposed.
- The old release is retained throughout the rollback window.

## 25. Operations Checklist

- [ ] Commit SHA and immutable label/tag exist for the release.
- [ ] `config.release-id` matches the release record.
- [ ] Config Server API returns the right application/profile/label.
- [ ] Canary label is set in deployment/local configuration before Config Data import.
- [ ] Stable clients continue running the stable release.
- [ ] Canary readiness, smoke tests, error rate, and latency meet criteria.
- [ ] Every client has an observable instance ID and revision/refresh status.
- [ ] Inventory tracks states for missing or stale instances as well.
- [ ] Bus destination/broadcast is scoped and consumers are verified.
- [ ] Each wave has approval, observation window, and halt conditions.
- [ ] Old-label rollback and restart path have been rehearsed.
- [ ] Beans/resources actually apply the new configuration after refresh.
- [ ] Config Server replicas do not serve divergent revisions unexpectedly.
- [ ] Config Server, Actuator, and webhook endpoints are secured.
- [ ] No secrets appear in metadata, logs, traces, or CI artifacts.
- [ ] Prior release and compatible artifacts are preserved during the rollback window.
- [ ] Release/rollback outcomes are recorded with operator identity and timestamp.

## 26. References

- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Commons — Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Bus — Configuration and Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)
- [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
