# Coordinating Application Rollout with Secret Rotation

Secret rotation does not end with updating a Kubernetes object. The new credential must be accepted by the target system, distributed to the right workloads, actively used by clients, and only then should the old credential be revoked according to plan.

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson teaches how to coordinate those steps with a Spring application rollout. The scope includes Secrets, related ConfigMaps, Configuration Watcher, discovery/load balancing, and Pod health while multiple application generations run concurrently.

After this lesson, you will be able to:

- Distinguish between credentials at the target system and the Secret used to distribute them.
- Choose a transition strategy based on whether the target supports concurrent old and new credentials.
- Pin versioned Secrets to the Pod template and execute controlled rollouts.
- Prove new authentication succeeded rather than merely checking Ready status.
- Establish revocation criteria, rollback paths, and handling for consumers outside the primary Deployment.
- Avoid confusing configuration refresh with safely updating every client or connection pool.

The main example uses an API key for a hypothetical catalog service. Credentials and resource names in this lesson are all illustrative data. Spring Boot configuration references the 3.5 branch; refresh sections reference Spring Cloud Commons 4.3 and Spring Cloud Kubernetes 3.3.

## 1. Distinguishing Three Commonly Conflated States

Conventions in this lesson:

| Symbol | Meaning |
|---|---|
| K1 | Old credential currently accepted by the catalog system |
| K2 | New credential to rotate to |
| S1 | Kubernetes Secret holding K1 |
| S2 | Kubernetes Secret holding K2 |
| R1 | Application release referencing S1 |
| R2 | Application release referencing S2 |

There are three independent questions:

1. Does the target system accept K2?
2. Has the Pod received data from S2?
3. Has the client inside the Pod used K2 for an actual authentication attempt?

The existence of S2 does not prove K2 is valid. A changed file inside the Pod does not prove the client re-read it. A successful request may be reusing a connection, session, or access token created prior to the credential switch.

Two other critical distinctions:

- Deleting S1 from Kubernetes does not automatically revoke K1 at the target system.
- Revoking K1 at the target system does not automatically delete copies of K1 already distributed or stored.

The plan must manage both the credential lifecycle and the distribution artifact lifecycle.

## 2. Determining the Target System's Rotation Capability

### 2.1. Target Supports Dual Valid Credentials

This is the favorable condition for a rolling update:

```text
Initial:     target accepts K1
Transition:  target accepts K1 and K2
Final:       target accepts only K2
```

During the overlap window, R1 Pods still use K1 while R2 Pods begin using K2. Only after confirming all required consumers have switched should K1 be revoked.

Verify that K2 has the exact business permissions, tenant, audience, or resource scope; merely "logging in" is insufficient. Never grant broader permissions to K2 just to get past a failing permission check.

### 2.2. Target Allows Only One Valid Credential

If changing the password of a single account immediately invalidates the old password, a rolling update will not create an atomic switch across all Pods.

Options to evaluate:

| Option | Condition |
|---|---|
| Two accounts or two equivalent principals | System permits creating an additional identity with matching least privilege |
| Product's built-in dual old/new credential support | Actually supported with a defined overlap window |
| Short-lived identity or credential broker | Application and infrastructure support the appropriate lifecycle |
| Maintenance window or planned traffic pause | No compatible zero-downtime transition exists |

Do not promise "zero downtime" solely because `maxUnavailable: 0` is set. Deployment mechanics do not orchestrate credential transactions inside an external system.

If a client automatically falls back to K1 when K2 is rejected, that fallback can mask failures and prevent K1 from ever draining out of use. Use a dual-credential fallback mechanism only with an explicit design, telemetry on the actual credential used, and criteria to remove the fallback.

## 3. Inventorying All Consumers Before Switching

Do not limit the scope to Pods currently receiving traffic through a Service.

| Consumer | What must be checked |
|---|---|
| Primary Deployment | Running replicas and template used for new Pods |
| Canaries or standby environments | Do they share the old credential? |
| Running Jobs | Do they hold old credentials or long-lived connections? |
| CronJobs | Has the next-run template been updated? |
| Queue workers | Do they run long-lived jobs or persistent sessions? |
| External out-of-cluster systems | Do they share the same account/API key? |
| Operations pipelines | Do they retain old credentials in variables or separate stores? |

Pods spawned by HPA an hour later must also receive S2. A rotation that looks successful on current Pods while the template still points to S1 will recreate old consumers later.

If multiple teams share K1, identify owners and convergence evidence for each team. One Deployment cannot decide on behalf of external consumers beyond its scope.

Image pull credentials also have their own lifecycle. Rotating an application's API key does not replace managing `imagePullSecrets` or deployment system credentials.

## 4. Choosing How to Distribute and Apply Secrets

| Consumption path | When Secret changes | Application requirement |
|---|---|---|
| Environment variables | Values in running processes do not change | Create new processes/Pods to receive new values |
| Standard Secret volume | Contents may update via sync mechanics | Re-read and reconfigure clients per design |
| Mount via `subPath` | Does not receive automatic Secret updates | Do not rely on it for hot rotation |
| Reading via Kubernetes API | Client can read source state | Manage permissions, events, retries, and apply |
| CSI/operator or external Secret store | Depends on implementation | Verify distribution latency and application consumption |

Kubernetes describes volume update mechanics and `subPath` limitations in [Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/). Never treat a fixed wait duration as proof every Pod has received and applied the data.

For a client that reads credentials only at startup, rolling out new Pods is usually easier to control than in-place replacement. If hot rotation is desired, explicitly define creating the new client, validating the credential, swapping references, and draining the old client.

If choosing to read from mounted files, do not add Kubernetes Secret API read permissions to the application merely to open those files. Other features like DiscoveryClient still require permissions matching their own needs.

## 5. Transition Workflow with Stop Gates

```mermaid
flowchart TD
    A[K1 valid and R1 uses S1] --> B[Create K2 with right permissions]
    B --> C[Target accepts K1 and K2]
    C --> D[Create S2 and verify distribution]
    D --> E[Canary R2 using S2]
    E --> F{New auth and business permissions pass?}
    F -->|No| G[Halt expansion, keep or restore valid path]
    F -->|Yes| H[Roll out consumers to S2]
    H --> I[Drain old consumers and confirm convergence]
    I --> J{Conditions met to revoke K1?}
    J -->|Not yet| K[Handle remaining consumers within window]
    J -->|Met| L[Revoke K1 at target system]
    L --> M[Verify K1 is rejected and K2 still works]
    M --> N[Clean up old artifacts per policy]
```

### 5.1. Prepare K2 Where Authentication Is Enforced

Create K2 in the catalog system or its identity management system. Confirm the credential is active, has matching permissions, and receiving replicas have converged if propagation lag exists.

Only afterward place K2 into S2 for rollout. Updating the Secret before the target accepts K2 can cause new Pods to fail while old Pods remain healthy.

For routine rotation, try to keep image and business configuration unchanged in this step. If code upgrades are needed to understand a new credential format, deploy compatible readers first and separate the credential switch step.

### 5.2. Prepare S2 and Canary

Create S2 with a versioned name, verify the namespace, key names, and file read permissions. Never verify by printing Secret values to a terminal or log.

The canary must use the exact same client path business logic will use. An external tool succeeding with K2 does not prove the client inside the application has stopped using K1.

Keep K1 valid during this phase if policy and the target system allow. If K2 has wrong permissions or structure, stop expansion before impacting more consumers.

### 5.3. Roll Out, Drain, and Confirm Convergence

Once the canary passes, replace S1 references with S2 in the Pod template and roll out at the chosen pace. During the overlap window, the target continues accepting both K1 and K2.

Wait for old Pods to stop work and finish draining per policy. A Pod no longer Ready may still have in-flight requests, background tasks, or open connections.

Verify both live workloads and templates for future Pod creation. Never revoke K1 solely based on a single successful request through a Service.

## 6. Versioned Secret and Spring Config Tree Example

### 6.1. Secret with Dummy Data for Practice

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-credentials-v2
  namespace: rotation-lab
type: Opaque
immutable: true
stringData:
  api-key: DEMO_V2_NOT_A_REAL_CREDENTIAL
  credential-version: v2
```

This is dummy data for a simulated backend. In real environments, credentials are provisioned and distributed via Secret management workflows; never commit real values simply because they sit inside a `Secret` manifest. `stringData` and Base64 are not secret encryption mechanisms.

If using server-side apply/GitOps tooling, choose a Secret data management approach suited to the tool; do not treat the `stringData` example as a complete design for every pipeline.

With `immutable: true`, create a newly named object whenever new content is needed. Immutability prevents editing data on an existing object; it does not prevent authorized users from deleting and recreating that name. Workflows should preserve the meaning of one versioned name per snapshot.

### 6.2. Pinning the Secret in the Pod Template

**Illustrative Deployment requiring an image implementing the client and startup checks described in this lesson:**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: rotation-lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        example.com/rotation-id: rotation-v2
        example.com/credential-version: v2
    spec:
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: order-service
          image: registry.example.com/order-service:2.4.1
          env:
            - name: SPRING_CONFIG_IMPORT
              value: configtree:/run/catalog-secrets/
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: catalog-credentials
              mountPath: /run/catalog-secrets
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
      volumes:
        - name: catalog-credentials
          secret:
            secretName: catalog-credentials-v2
            defaultMode: 0440
            items:
              - key: api-key
                path: catalog.api-key
              - key: credential-version
                path: catalog.credential-version
```

The registry/image are placeholders; a real image must run under the selected UID/GID, include Actuator, and provide the appropriate catalog client. Pin image digests or enforce an immutable tag policy for reproducible releases.

Files under the mount directory become properties `catalog.api-key` and `catalog.credential-version` via `configtree:`. This mechanism is described in [Spring Boot 3.5 Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

The import omits `optional:` because this is a required source in the example. Validation is still needed to catch missing, blank, or malformed keys; the directory existing does not prove all required values are present.

Choose one intentional credential-loading path. Verify that environment variables, profiles, or API sources do not unexpectedly override mounted values.

Changing `secretName` in the Pod template triggers a rollout. Editing data inside a Secret while keeping its name unchanged does not automatically create a new Deployment revision. See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

In this example, image `2.4.1` can remain unchanged between R1 and R2, changing only the credential reference. If changing the image at the same time, verify both code version and Secret format compatibility.

### 6.3. Binding Credentials Without Printing Them via `toString`

Abbreviated example for startup configuration:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "catalog")
@Validated
public class CatalogCredentials {
    @NotBlank
    private String apiKey;

    @NotBlank
    @Pattern(regexp = "v[0-9]+")
    private String credentialVersion;

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public String getCredentialVersion() {
        return credentialVersion;
    }

    public void setCredentialVersion(String credentialVersion) {
        this.credentialVersion = credentialVersion;
    }

    @Override
    public String toString() {
        return "CatalogCredentials[redacted]";
    }
}
```

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties` and provide an appropriate Bean Validation implementation.

Overriding `toString()` only closes one accidental logging path. It does not conceal values when code invokes getters, serializes the object, logs exceptions containing the value, or dumps the full Environment.

The `credential-version` field is metadata for observability. It does not prove `apiKey` is K2; authentication evidence must come from the real credential usage path and, where available, receiver-side audit logs.

## 7. Proving Fresh Authentication Rather Than Relying on Old State

### 7.1. Designing Checks at the Right Boundary

**Pseudocode for this example's mandatory startup check:**

```text
read and validate bound credentials
initialize new client along the business usage path
set bounded timeout and retries for the check step
call a read-only operation requiring authentication and needed permissions
confirm no K1 fallback or cached authentication result was used
emit safe event with outcome and expected credential version
complete startup only when mandatory conditions pass
if failed:
    do not report ready with an unusable credential
```

A public catalog endpoint that always returns 200 is not a credential check. The probe operation must require the exact permission type the application needs while causing no business side effects.

In Spring Boot, a bounded synchronous startup task can perform this check. However, the image must actually implement and link it to readiness; adding a YAML probe does not automatically create an authentication check.

If catalog is merely an optional feature, it might not block whole-application readiness. In that case, the release control gate must still verify the catalog path separately before confirming rotation success.

### 7.2. False Success Signals

| Observation | Why is it insufficient? |
|---|---|
| Secret file has label `v2` | Metadata may mismatch the value the client uses |
| Pod Ready | Probe may only check process liveness |
| Call through Service succeeds | Request may land on an old Pod using K1 |
| Database query succeeds | Pool may return a connection already authenticated with K1 |
| OAuth API succeeds | Client may be using a previously issued access token |
| Refresh endpoint returns 200 | Does not prove every client/pool swapped credentials |

For databases, test creating a fresh connection per appropriate policy rather than borrowing an existing connection from the pool. For per-request API keys, confirm requests actually carry K2 and the receiver logs the right key ID if supported.

For OAuth2, test minting a new access token using the new client secret, then verify permissions when calling the API. Revoking an old client secret may not immediately invalidate previously issued access tokens; token lifetime and revocation mechanics belong in the plan.

Never log full headers or keys as proof. Use non-sensitive credential identifiers from issuer/receiver, authentication outcomes, and correlation IDs.

## 8. Readiness, Draining, and Capacity During Rollout

`maxUnavailable: 0` preserves old Pods while new Pods have not yet satisfied Deployment availability conditions. It does not guarantee downstream dependencies can handle load while new Pods open connections and old Pods are still draining.

Account for:

- Primary replicas plus extra surge/HPA replicas.
- Connections held by terminating Pods.
- Authentication checks, cache warmups, and pool initialization.
- Jobs/workers still using old credentials.
- Retries if a cohort of credentials is rejected.

Use appropriate timeouts, attempt limits, and backoff. Never aggressively retry 401/403 errors caused by invalid credentials; it can amplify load, lock accounts, or mask root causes.

Example graceful shutdown configuration in the application:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

Spring Boot describes waits per shutdown phase in [Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html). Kubernetes's termination grace period for the container must cover the full real process, including hooks and resource cleanup phases; never assume 40 seconds is always enough simply because one phase is set to 20 seconds.

HTTP graceful shutdown does not automatically drain every external worker or session. You need logic to stop accepting work, finish, or hand off background tasks per your application model.

DiscoveryClient, LoadBalancer caches, and long-lived connections can keep routing calls toward transitioning instances. Verify readiness, target-list update latency, and in-flight request handling; never treat a single label change as having ended all old work.

## 9. When to Choose Refresh vs. Pod Replacement

Configuration Watcher can emit refresh notifications when sources change, but it does not execute the full rotation protocol at the target system. See [Configuration Watcher 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

A custom hot-rotation design requires all of these steps:

1. Read a consistent credential bundle.
2. Validate and construct a replacement client/pool as supported by libraries.
3. Verify a fresh authentication attempt.
4. Publish the new client via a safe swap mechanism.
5. Prevent new work from using the old client.
6. Drain and close old resources.
7. Record the applied version and handle errors.

Never assume refreshing `@ConfigurationProperties` means every object holding those values has changed.

In particular, Spring Cloud Commons 4.3 documentation lists `HikariDataSource` among beans not refreshed by that mechanism. See [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html). Never promise datasource password rotation via `/actuator/refresh` without a specific verified integration.

For many client types, rolling out with versioned Secrets has fewer intermediate states. If choosing rollout, do not leave an unintended Watcher path refreshing credentials during the same transition, as it can unexpectedly mutate old Pods.

If using a shared mutable Secret with Watcher, prove every consumer understands the new format and can recreate resources safely. Pre-notification delay does not substitute for confirming the client has used K2.

## 10. Setting Revocation Gates for K1

A revocation gate should require evidence such as:

| Condition | Evidence |
|---|---|
| All target workloads switched | Templates, live replicas, and consumer inventory |
| Every new generation can use K2 | Fresh authentication check via real client |
| No mandatory work still requires K1 | Drain state, Jobs/workers, and relevant sessions |
| Future templates will not recreate S1 | Deployments, CronJobs, autoscaling, and standby environments |
| Post-revocation recovery target chosen | Remaining valid image–Secret pair |
| Receiver ready for consistent revocation | Backend/issuer state and cache/session rules |

Seeing zero K1 traffic for five minutes is insufficient if a CronJob runs nightly. Update templates and verify execution paths of infrequent consumers instead of merely waiting through a short observation window.

After revoking:

1. Use an authorized test tool to confirm a fresh authentication attempt with K1 is rejected.
2. Confirm K2 still authenticates with the right permissions.
3. Watch for errors from missed consumers.
4. Handle old sessions or access tokens per target system semantics.

If the backend validates credentials only at session start, changing a password or revoking a key may not immediately close existing sessions. Deciding whether to terminate active sessions must match security requirements and the product's actual behavior.

## 11. Sizing a Bounded Overlap Window

An overly short overlap easily causes outages. Keeping two credentials indefinitely defeats rotation's goal of reducing old credential exposure.

Plan along the critical path:

```text
Dual-valid K1/K2 window must cover:
    distributing and activating K2
    + canary
    + consumer rollout
    + draining old work
    + verifying convergence
    + agreed contingency buffer
```

Parallel tasks do not necessarily add linearly; analyze real dependencies.

Illustrative sequential estimate:

| Step | Illustrative duration |
|---|---:|
| Confirm K2 activation and distribution | 5 minutes |
| Canary | 10 minutes |
| Roll out consumers | 15 minutes |
| Drain old work | 10 minutes |
| Verify convergence | 10 minutes |
| Contingency buffer | 10 minutes |
| **Total** | **60 minutes** |

These are hypothetical planning numbers, not mandatory Kubernetes timings. If any consumer cannot finish within the window, adjust the plan, coordinate work, or pick another approach before revoking.

Assign an owner/role responsible for closing the rotation, a deadline, and timeout actions. Never extend K1 indefinitely merely because a rollout failed without assessing risk.

## 12. Rollback Before vs. After Revocation Are Different Problems

### 12.1. Before K1 Is Revoked

If this is a routine rotation and K1 remains permitted, you can revert to the verified release referencing S1. Whether to keep or revoke K2 when halting the attempt must follow the plan and credential state.

`kubectl rollout undo` restores the Pod template by revision; it does not restore credential state in external systems. If S1 was deleted or K1 is no longer valid, the old template will not magically bring them back.

Versioned sources identify the exact image–Secret pair. With shared mutable Secrets, Deployment history does not store old payloads to reproduce them.

### 12.2. After K1 Is Revoked

Do not default to rolling back to S1. Possible options include:

| Situation | Direction |
|---|---|
| Old image understands S2 format | Roll back code while continuing to use S2 after verification |
| Old image does not understand S2 | Use a compatible hotfix or create a new recovery plan |
| K2 has wrong permissions or was compromised | Provision the next credential via workflow; never reuse compromised secrets |
| Old credential must be restored | Only if policy and target system explicitly allow it |

If K1 was compromised, "convenient rollback" is not a reason to automatically reactivate it. Emergency rotations may accept brief disruption or degraded mode to revoke quickly; criteria must differ from routine rotations.

If GitOps, an operator, or an external Secret store acts as the control source, update desired state in the proper place. Direct cluster edits can be reconciled back to an unwanted Secret or reference.

## 13. Distinguishing Credential Types and Specific Mechanics

| Type | Coordination points |
|---|---|
| API key | New key enabled, right permissions, old key disabled after convergence |
| Database password | Dual password/principal support, fresh connections, old pools/sessions |
| OAuth2 client secret | Issuing new tokens, remaining lifetime of issued tokens, revocation rules |
| mTLS certificates | Mutual trust distribution, certificate chains, identities, and TLS sessions |
| Image pull credentials | Ability for new Pods to pull images, not just running apps |
| Projected ServiceAccount token | Auto-refresh mechanics and client ability to re-read tokens |

For CA rotation in mTLS, a planned transition typically requires distributing updated trust bundles before switching leaf certificates, and removing old trust only after convergence. Exact sequencing depends on whether CA, leaf certificate, or identity changes; never disable TLS verification to bridge a transition.

Projected ServiceAccount tokens have Kubernetes-managed lifecycles, unlike the static API key Secret in our example. Kubelet refreshes the token, and clients must consume the updated token; see [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/). Never copy a short-lived token into an environment variable or static Secret and expect automatic renewal to continue.

## 14. Practice: Rotation and Testing Failure Modes

### 14.1. Prepare a Simulated Backend

Use an isolated namespace, dummy credentials, and a backend capable of:

- Accepting only K1, both K1/K2, or only K2.
- Logging a non-sensitive key ID of accepted requests.
- Simulating permission errors, authentication rejections, and latency.
- Providing a read-only operation requiring genuine authentication.

Prepare a Spring application whose client sends credentials from configuration, performs a bounded startup check, and emits safe audit events. These capabilities must be built for the exercise; they do not come out of the box merely by creating a Secret.

### 14.2. Walk Through the Happy Path

1. Run R1 with S1 while backend accepts only K1.
2. Enable K2 in backend while keeping K1.
3. Create S2, run canary R2, and confirm the new key ID is used.
4. Roll out the entire target workload to S2.
5. Recreate one Pod to prove future templates still pick up S2.
6. Complete draining and check other consumers.
7. Revoke K1.
8. Confirm K1 cannot authenticate new requests while K2 continues working.

Keep the image unchanged on the first pass to isolate rotation issues from code upgrade issues. Only afterward test scenarios changing both image and credential format.

### 14.3. Inject Failure Modes

| Injected fault | Result to observe |
|---|---|
| Create S2 before backend enables K2 | Canary fails and does not expand to all Pods |
| K2 valid format but lacks business permissions | Business permission gate catches it, not just login check |
| Annotation reports v2 while client still uses K1 | Receiver audit / fresh-auth check catches it |
| K1 revoked while old Pods remain | Authentication errors appear; missed consumer identified |
| Old pool/session keeps working | Distinguish old connections from fresh authentication capability |
| CronJob still references S1 | Inventory/template audit catches it before next run |
| Roll back to S1 after revocation | Recovery plan must reject it or select a still-valid pair |

Never use real data to stage fault tests. All revocation actions in the lab apply strictly to the simulated backend or controlled test accounts.

### 14.4. Collect Evidence Without Printing Credentials

Bash example for practitioners:

```bash
kubectl -n rotation-lab get pods -l app=order-service -o wide
kubectl -n rotation-lab describe deployment order-service
kubectl -n rotation-lab rollout status deployment/order-service --timeout=300s
kubectl -n rotation-lab rollout history deployment/order-service
kubectl -n rotation-lab get secret catalog-credentials-v2 -o name
kubectl -n rotation-lab logs <pod-name> -c order-service --since=10m --timestamps
```

Secret names and deployment status prove only part of the workflow. Pair them with application events and backend audit logs; never use `get secret -o yaml` or print credential files as shared evidence.

Example safe event instrumented by the application:

```text
rotation_id=rotation-v2
app_release=2.4.1
credential_version=v2
fresh_auth_check=SUCCESS
dependency=catalog
duration_ms=184
```

The fields above are not default Spring Cloud Kubernetes metrics. Never log API keys, passwords, client secrets, tokens, or authorization headers into logs/traces. Version labels are chosen observability metadata, not hashes of secrets.

## 15. Rotation Completion Criteria

A rotation may be closed when evidence exists for all of the following:

- K2 has been granted proper permissions and is actively used by target consumers.
- Future consumers will not revert to S1.
- Old work/sessions have been handled per policy.
- K1 has been revoked where authentication is enforced, with appropriate verification.
- Remaining rollback targets do not depend on credentials revoked against policy.
- Old artifacts, copies, and retention durations are handled per procedure.
- Audit records retain sufficient traceability without containing secret values.

The decisive milestone is successfully transitioning credential usage, not merely renaming a Secret. Rollouts, refreshes, readiness, and Deployment history are supporting tools; fresh authentication evidence and revocation gates connect them into a complete rotation workflow.
