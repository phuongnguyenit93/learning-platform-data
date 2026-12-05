# Rotating Credentials Without Service Disruption

## 1. Context and Objectives

A single password or API token change can cause a Spring application to lose connectivity even when the Secret in Kubernetes updated successfully. The cause usually lies in the gap between stored data, data loaded by the process, and the credentials the client is actually sending.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Integration Security** chapter. The exercise focuses on coordinating Secrets, configuration updates, client lifecycles, Pod health, and deployments to maintain service availability during credential rotation.

After this lesson, you will be able to:

- Design an overlap window accepting both old and new credentials.
- Distinguish updating a Secret from updating configuration and replacing clients.
- Choose rollouts or in-place refreshes based on the application's actual capabilities.
- Verify every replica uses the new version before revoking the old version.
- Prepare recovery paths suited to the post-revocation state.

"Zero disruption" is a goal that must be verified against live traffic and deployment conditions. It depends on the receiving authentication system, serving capacity, readiness, cutover timing, and in-flight requests.

## 2. What States Does a Rotation Pass Through?

Suppose orders calls the payments service using an API token. Label the two credential generations G1 and G2; these are version names for observation, not token contents.

~~~text
1. Receiver accepts G1
        |
2. Issue G2; receiver accepts both G1 and G2
        |
3. Distribute G2 via Secret
        |
4. Each replica creates or updates client using G2
        |
5. Verify new request or connection with G2
        |
6. Stop using G1 and drain in-flight work
        |
7. Revoke G1 at the receiver
        |
8. Monitor post-revocation and clean up old data per policy
~~~

These milestones are not synonymous:

| Milestone | What It Proves | What It Does Not Yet Prove |
| --- | --- | --- |
| New Secret saved | Kubernetes received the data | Pods have seen the new data |
| Files in Pod changed | Data reached the filesystem | Spring reloaded properties |
| Properties changed | Environment or bound config updated | HTTP client, SDK, or pool was replaced |
| Client reports generation G2 | Client was tagged with new version | Receiver authenticated a new request |
| New request with G2 succeeds | One call path works | Every replica and every thread switched over |
| G1 no longer used in observed scope | Evidence of convergence | G1 was invalidated at the receiver |

A classic mistake is executing step 7 right after step 3. Pods or connection pools still holding G1 will then fail.

## 3. The Most Critical Precondition: An Overlap Window Where Both Generations Are Valid

### 3.1. Change the Receiver Before Changing the Caller

For API tokens, the receiving system should be able to accept both G1 and G2 during a transition window. For databases, use two accounts or a multi-credential mechanism genuinely supported by the database engine.

An unsuitable sequence is:

~~~text
Change the sole password at the receiver
    -> all existing clients use old password
    -> update Secret
    -> wait for Pods to switch over
~~~

The gap between the first and last steps can cause an outage. Kubernetes does not invent dual-password support for external databases or services.

If the receiver supports only one valid credential at a time, redesign the integration, use a provider-supported transition mechanism, or accept a maintenance window. You cannot guarantee the goal solely through YAML update ordering.

### 3.2. Budgeting the Transition Window

You can break it down as:

~~~text
T_overlap >= T_distribute
           + T_apply
           + T_verify
           + T_drain
           + T_margin
~~~

Where:

- T_distribute: time for new data to reach target workloads.
- T_apply: time to refresh or roll out replicas.
- T_verify: time to establish and verify new authentication operations.
- T_drain: time to safely finish work still using old clients.
- T_margin: buffer for latency, retries, and variance.

This is a planning model, not a fixed timing formula in Spring or Kubernetes. Some phases can overlap; use measured timelines to avoid bad assumptions.

A hypothetical example with 90 seconds to distribute, 180 seconds to apply, 60 seconds to verify, 30 seconds to drain, and 60 seconds buffer requires roughly 420 seconds, or 7 minutes. Those numbers merely illustrate summing a budget, not a universal configuration.

### 3.3. Distinguishing Scheduled Rotation from Leak Response

In scheduled rotation, the overlap window preserves service continuity. If G1 is suspected of compromise, continuing to accept G1 extends the window of potential unauthorized use.

In that situation, early revocation must reflect incident severity. You may need to shrink the transition window, rotate to G3, or accept temporary impact. Do not use availability targets as a reason to keep a compromised credential alive automatically.

## 4. An Updated Secret Does Not Mean the Process Has Updated

### 4.1. Comparing Data Delivery Methods

| How Credentials Enter the Application | When Secret Changes | What the Application Still Must Do |
| --- | --- | --- |
| Environment variable from Secret | Running process's environment variables do not change automatically | Recreate Pod or process per design |
| Standard Secret volume | Files update via eventual consistency | Re-read and apply to consuming objects |
| Secret mounted via subPath | That file receives no automatic updates | Change mount style or recreate Pod |
| Direct Secret load via API | Depends on fetch/watch cycle and implementation | Update configuration, clients, and pools |
| Versioned Secret with new name | Pods referencing old name keep using old version | Update Pod template and roll out |

Kubernetes describes Secret volume updates as eventually consistent; subPath mounts receive no automatic updates. [Secret volumes and updates](https://kubernetes.io/docs/concepts/configuration/secret/).

If Secrets supply environment variables, containers must restart to pick up new values. [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

### 4.2. Layers Inside the Spring Process

~~~text
Secret / file / API response
    -> property source
    -> Environment and bound configuration
    -> HTTP client / SDK / DataSource / SSL context
    -> in-flight connections, sessions, or requests
~~~

Every arrow is a point that must be verified. A `@Value` field in a singleton or a token copied into an SDK configuration can persist after the source changes.

Spring Boot supports importing files and configuration trees. Importing config from the filesystem does not prove a running client can swap credentials in place. [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

When using multiple keys like username, password, and generation, read them as one consistent configuration snapshot. Never swap individual fields on a shared client while concurrent requests could observe a mixed state.

## 5. Choosing One of the Application Strategies

| Strategy | Suitable When | What Must Be Proven |
| --- | --- | --- |
| Versioned Secret and rolling update | Clients/pools initialize with the process; clear cutover unit desired | New Pods use G2, old Pods drain cleanly, capacity remains sufficient |
| Mutable Secret and in-place refresh | Loading path and refresh-capable client have been tested | Data arrives in time, new client builds safely, in-flight requests are unbroken |
| Client-managed rotation | SDK or app code has an explicit credential lifecycle | Consistency, candidate validation, swap, and closing old clients |

Rollouts can achieve zero-downtime at the service level even though individual Pods are replaced. In-place refresh is not inherently superior if it requires wrestling with complex clients that do not support refreshing.

Spring Cloud Refresh Scope manages the lifecycle of suitable beans. Documentation notes HikariDataSource belongs to the non-refreshable group; do not treat adding `@RefreshScope` as a universal fix for connection pools. [Refresh Scope and HikariDataSource](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

For each dependency, check its version and whether the client itself supports swapping credentials. Without verified proof, choosing a controlled process-replacement boundary is a sound option to evaluate.

## 6. Primary Example: Versioned Secret and Rolling Update

### 6.1. Test Environment Preconditions

Suppose namespace rotation-lab has:

- Deployment orders currently serving with Secret orders-payments-auth-v1.
- Three replicas, with a Service routing requests to ready Pods.
- A payments-simulator accepting dummy token G1 and able to add G2.
- The application reads the token at startup and does not refresh clients in-process.
- Health/probe endpoints are configured; a dedicated check exists for new authentication against the simulator.

In this exercise, use only dummy credentials. The HTTP URL below targets the simulator inside an isolated environment; real credentials must travel over verified TLS channels.

### 6.2. Receiver Accepts Both G1 and G2

Before replacing orders' Secret, configure the simulator to accept G2 while keeping G1 active. Execute a harmless authenticated operation to confirm G2 is valid.

This step happens on the receiving system. Do not infer "G2 is issued" merely from creating a new string in a Secret.

### 6.3. Creating the New Secret

The illustrative manifest contains dummy data, not an actual usable token:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-payments-auth-v2
  namespace: rotation-lab
  labels:
    app: orders
    credential-generation: g2
immutable: true
type: Opaque
stringData:
  payments.api-token: "TRAINING_ONLY_G2_DO_NOT_USE"
  rotation.generation: "g2"
~~~

The new Secret has a distinct name and is immutable to freeze this rollout's data. Future rotations create new names; never mutate immutable versions. [Immutable Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

generation is a non-sensitive identifier for coordination. Generation labels or properties are not proof a token is valid and must never be formed by exposing tokens.

### 6.4. Switching the Pod Template to the G2 Secret

This illustrative Deployment must be integrated with your existing image and Service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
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
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders-app
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/training/orders:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/run/credentials/"
            - name: PAYMENTS_BASE_URL
              value: "http://payments-simulator.rotation-lab.svc:8080"
          volumeMounts:
            - name: payments-auth
              mountPath: /run/credentials
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
      volumes:
        - name: payments-auth
          secret:
            secretName: orders-payments-auth-v2
~~~

Replace the example image with your actual test image. ServiceAccount orders-app must exist. Setting false matches the assumption that the app only reads files and uses no direct Kubernetes client; if using discovery or API property sources, evaluate that need separately.

Changing secretName in the Pod template from v1 to v2 triggers a rollout. Old Pods keep reading G1; new Pods read G2. The receiver must continue accepting both during this phase.

maxUnavailable and maxSurge control how the Deployment replaces replicas; minReadySeconds requires a new Pod to stay ready for a period before counting as available. [Deployment Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Numbers are illustrative and must be tuned to startup times and load. progressDeadlineSeconds helps detect stalled rollouts; do not treat it as an automatic full recovery mechanism for applications and credentials.

### 6.5. Readiness Must Reflect Ability to Use G2

Default liveness and readiness probes do not test a new token against payments. Before a G2 Pod receives traffic, the application must complete controlled verification using the actual client entering service.

You can design a startup verification state:

~~~text
Read G2 credential
    -> build client
    -> authenticate via a safe operation over a new connection
    -> record G2 client as verified
    -> allow readiness to transition to ready
~~~

This behavior must be added in the application or deployment control system, not automatically provided solely by the probe manifest above. Without this gate, perform canary verification before expanding rollout; do not treat health UP as sufficient.

Avoid making readiness invoke an external service call on every probe cycle without assessing impact. Bounded checks and appropriate state caching prevent transient dependency hiccups from pulling all replicas out of service. [Spring Boot Liveness and Readiness](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 6.6. Draining Old Requests

Configure graceful shutdown matching your Spring Boot version:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Graceful shutdown gives in-flight requests time to finish during termination. [Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

terminationGracePeriodSeconds must be long enough for the entire shutdown sequence, including hooks or other phases if present. Do not assume 60 seconds is always enough just because one phase is configured for 30 seconds.

Also budget time for endpoints and routing caches to update. If Spring Cloud LoadBalancer or a proxy still holds stale instance lists, requests can still arrive at terminating Pods. Test drain behavior along the real call path.

## 7. In-Place Refresh Option with Configuration Watcher

### 7.1. Choose Only When the Entire Application Path Is Tested

In this option, the application continues mounting a mutable Secret, such as orders-payments-auth. Watcher observes the Secret and sends refresh notifications.

This is an alternative to the immutable versioned Secret example, not a mandatory step added to the Section 6 rollout.

Dummy data example inside a single YAML document:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-payments-auth
  namespace: rotation-lab
  labels:
    spring.cloud.kubernetes.secret: "true"
  annotations:
    spring.cloud.kubernetes.secret.apps: "orders"
type: Opaque
stringData:
  application.yaml: |
    payments:
      api-token: "TRAINING_ONLY_G2_DO_NOT_USE"
    rotation:
      generation: "g2"
~~~

The application mounts the whole directory without subPath. The configuration import path for this example is a YAML file, differing from the previous section's configtree:

~~~yaml
spring:
  config:
    import: "file:/run/credentials/application.yaml"
~~~

Keeping related fields in one document helps design consistent snapshot reads. Even so, verify how your config source and client reload data in the version in use.

### 7.2. Configuring Watcher's Own Deployment

Illustrative environment variable snippet:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
    value: "true"
  - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
    value: "rotation-lab"
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
~~~

Watcher does not watch Secrets by default; enable the feature and select matching sources. The annotation in the example identifies the target application when the Secret name differs from the application name. [Watching Secrets and Identifying Refresh Targets](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

10000 is an illustrative delay before notification. It is not a guarantee every volume has new data after 10 seconds. Measure distribution latency and verify actual generation; if refresh arrives before the file updates, use controlled retries or wait for the right state.

The HTTP refresh target must be exposed, secured, and reachable on the right port. If using Bus, control broker access and event recipient scope. A successful notification is only a signal to start applying, not a receipt that every client switched to G2.

### 7.3. Do Not Equate Bean Refresh with Safe Client Replacement

A self-managed client design can be structured like the following pseudocode:

~~~text
candidate = read a complete credential snapshot
newClient = construct isolated client from candidate
verify newClient using a fresh authenticated operation

if verification fails:
    close unused candidate
    keep currently serving client
    log error without secret contents
if verification succeeds:
    atomically swap active reference to newClient
    allow in-flight requests holding oldClient to finish
    close oldClient safely once no longer in use
~~~

This is a design algorithm, not runnable Java or behavior automatically guaranteed by `@RefreshScope`.

Additional concerns to solve:

- Handle multiple events for the same generation idempotently.
- Prevent slow processing from reverting back to an older generation.
- Never hold a global lock across network requests.
- Enforce clear timeouts and ownership when closing old clients.
- Preserve thread-safety contracts of the SDK or connection pool.
- Never destroy resources still used by active in-flight requests.

Refresh Scope creates proxies and has its own re-initialization lifecycle; an accepted refresh call does not mean every lazy bean initialized successfully. [Refresh Scope Lifecycle](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

If these aspects are not yet controlled, process rollouts remain a sound choice for rotation.

## 8. Different Credential Types Require Different Verification

### 8.1. Databases and Connection Pools

A successful query on an already-open connection does not prove the new password is valid. The old connection may have authenticated earlier and remained alive after server-side policy changes.

Before revoking G1, you must:

1. Build a candidate pool or client using G2 via a supported mechanism.
2. Force a test opening a brand-new physical connection rather than borrowing an existing one.
3. Run a safe test query confirming the expected account/privileges.
4. Shift traffic to the new pool while handling active transactions.
5. Verify how the server treats existing G1 sessions upon revocation.

Do not assume changing a password disconnects all existing sessions, or conversely keeps all existing sessions alive. Behavior depends on the database engine and revocation method.

During a rollout, each new Pod creates a G2 pool while old Pods still hold G1 pools during transition. Budget total connections so surging an extra replica does not overload the database.

### 8.2. API Keys, Tokens, and OAuth

For API keys or bearer tokens, verify with a new request where the receiver can record which credential ID was accepted. Do not print tokens to cross-check.

If using OAuth or self-refreshing SDK tokens, distinguish short-lived access tokens from rotating client secrets or refresh tokens. Lifetimes and concurrent validity for each type are governed by the authentication system.

Do not fall back to G1 on every 401 unconditionally. Such logic can mask an incomplete G2 cutover and complicate revocation decisions. For operations with side effects, retries must also respect idempotency to avoid duplicate transactions.

### 8.3. TLS Certificates and Trust Material

Certificate rotation requires checking both the presenter and the trusting side. When changing CAs, a sequence may involve expanding trust to the new CA, rotating certificates, verifying new handshakes, and only then removing the old CA.

Changed certificate files do not prove SSL contexts or existing connections updated. Test with fresh handshakes.

Spring Boot provides SSL bundles and reloading for supported integrations. Do not infer every HTTP client or keystore format picks up updates automatically. [SSL bundles and reload](https://docs.spring.io/spring-boot/reference/features/ssl.html).

### 8.4. ServiceAccount Tokens for Calling the Kubernetes API

Volume-projected ServiceAccount tokens use expiration and rotation managed by kubelet with the API server. Clients must read refreshed tokens instead of caching old contents permanently. [ServiceAccount token lifecycle](https://kubernetes.io/docs/concepts/security/service-accounts/).

For DiscoveryClient or Watcher, test new requests and WATCH reconnection across a token rotation cycle. An open WATCH stream does not prove the next authentication check will use the refreshed token.

Do not copy a projected token into a static Secret token to avoid refreshing. If the application needs no API access, consider disabling token mounting altogether.

## 9. Verifying Convergence Across All Consumers

### 9.1. Building a Complete Consumer Inventory

Do not count only Pods backing a Service. The same credential may be used by:

- Serving replicas, canaries, or workloads in other namespaces.
- Running Jobs, background consumers, or scheduled tasks.
- Old Pods draining and in-flight requests.
- Operational tools or external integrations outside the cluster.

A CronJob still referencing G1 can spawn failing Pods after the web rollout finishes. Inspect both templates for future executions and currently running jobs.

DiscoveryClient helps locate instances within configured scope; an instance list does not replace a full consumer inventory for a credential.

### 9.2. Observing Versions Instead of Exposing Contents

Useful signals:

| Signal | Meaning |
| --- | --- |
| activeGeneration per Pod | Client generation currently serving traffic |
| verifiedGeneration per Pod | Generation that passed a fresh authentication check |
| Receiver auth outcomes by credential ID | Proof the new credential is accepted |
| In-flight requests or tasks using old client | Drain readiness condition |
| Auth errors and new-connection failures | Detects failed cutovers |
| Latency, timeouts, and business errors | Measures disruption impact |
| Ready/available Pod count | Monitors serving capacity during rollout |

Names like G1/G2 are non-sensitive metadata. Never use tokens or passwords as metric labels, never dump full configuration, and never log Authorization headers.

A custom internal endpoint might return status like:

~~~json
{
  "pod": "orders-example",
  "activeGeneration": "g2",
  "verifiedGeneration": "g2",
  "lastFreshAuthentication": "SUCCESS"
}
~~~

This is an illustrative interface to be implemented and protected by the application, not a built-in Spring endpoint. verifiedGeneration is meaningful only when updated from an actual check of the corresponding client.

### 9.3. Checking Rollout Without Reading Secret Data

The commands below are hands-on instructions; they do not perform rotation on the receiving side:

~~~bash
kubectl rollout status deployment/orders -n rotation-lab --timeout=300s
kubectl get pods -n rotation-lab -l app=orders -o 'custom-columns=POD:.metadata.name,READY:.status.containerStatuses[*].ready,SECRET:.spec.volumes[*].secret.secretName'
kubectl get secret orders-payments-auth-v2 -n rotation-lab -o 'custom-columns=NAME:.metadata.name,IMMUTABLE:.immutable'
kubectl get endpointslices -n rotation-lab -l kubernetes.io/service-name=orders -o yaml
~~~

Combine this status with per-replica credential checks and payments-side evidence. Do not hit the Service just once: LoadBalancer may keep routing to one Pod already on G2 while another Pod remains on G1.

Never run kubectl get secret -o yaml or data-decoding commands to prove convergence. Doing so can leave credentials in terminal buffers, job logs, or processing histories.

### 9.4. Preconditions Permitted Before Revoking G1

Before revoking, confirm:

- Every active consumer is using G2 and verified it.
- Templates for re-runnable workloads have been updated accordingly.
- No remaining in-flight work requires G1 per design.
- No new authentication requests using G1 appear during the chosen observation window.
- Auth errors, latency, and serving capacity are within acceptable bounds.
- A contingency plan exists if G2 fails after G1 has been revoked.

Do not pick an observation window shorter than infrequent scheduled jobs and conclude G1 is gone. Audit configurations and run active checks rather than relying on absence of evidence.

## 10. Revocation, Recovery, and Cleaning Up Old Data

### 10.1. Revoking at the Exact Authoritative Place

G1 must be invalidated in the receiving authentication system. Deleting a Secret from Kubernetes does not automatically revoke API tokens, database accounts, or certificates elsewhere.

After revocation:

1. Confirm G2 continues working via new requests/connections.
2. Verify G1 is rejected using a controlled check.
3. Monitor for errors from overlooked consumers.
4. Clean up old Secrets and old deployments per retention policy.
5. Record issuance, application, verification, and revocation timestamps using safe metadata.

Post-revocation G1 checks must never expose tokens in command lines or logs. Use authorized test tooling and proper secret management.

### 10.2. Rollback Depends on Whether G1 Remains Valid

| Incident Timing | Recovery Options |
| --- | --- |
| G2 not yet applied, G1 still valid | Halt cutover and retain G1 |
| Some replicas on G2, G1 still valid | Stop expanding; fix G2 or revert workloads to matching version |
| G1 already revoked | Rolling back to G1 template may break the application |
| G1 suspected compromised | Do not recover by re-enabling G1 |
| Old Secret already deleted | Old revision may fail to create Pods even though deployment history remains |

Deployment revision and credential validity are two separate state machines. Rolling back a Deployment does not make payments accept G1 again.

When G1 cannot be reused, the plan may involve issuing G3, fixing the client, or cutting over to another valid configuration. Runbooks must specify execution conditions and owners rather than merely stating "rollback on error."

### 10.3. Distinguishing Broken Config Sources from Broken Credentials

If G2 is rejected, the cause could be an unprovisioned token, wrong Secret data, a property overridden by another source, or the client still sending G1.

Before bulk re-issuing, inspect each layer without exposing contents:

~~~text
Issued version
    -> referenced Secret version
    -> effective configuration version
    -> version active in client
    -> credential ID authenticated by receiver
~~~

An old environment variable can override file-imported configuration. Inspect configuration source precedence and deployment manifests, not just new file contents.

## 11. RBAC, Networking, and Rotation Management Permissions

Separate responsibilities by need:

| Component | Permissions and Access Paths to Review |
| --- | --- |
| Credential provisioning team or system | Create/revoke at receiver per policy |
| Secret writer component | Write exact Secret within assigned scope |
| Volume-reading application | Read mounted files; needs no Secret list permission |
| API-reading application | Token/CA, minimal RBAC, and API network path |
| Configuration Watcher | Watch exact sources, discover exact targets, and send notifications |
| Verification tooling | Observe status and run permitted checks |

Do not grant Secret write permissions to an application just because it consumes credentials. Do not grant read access to all Secrets to tooling that only needs generation status.

NetworkPolicy must cover paths actually used: application to payments/database, Watcher to API and management endpoints, or components to broker. Network failures during a G2 cutover can resemble credential errors if reading only high-level error messages.

Protect actuator refresh and observation endpoints separately. ServiceAccount permission to call the Kubernetes API does not grant permission to call Spring endpoints, and network allow rules do not substitute for application authentication.

## 12. Exercise and Completion Criteria

Execute in a test environment with the simulator and dummy credentials from Section 6.

### 12.1. Normal Scenario

1. Maintain test traffic through Service orders using G1.
2. Add G2 on the simulator and confirm G2 works.
3. Create Secret version v2 and update the Pod template via deployment management.
4. Observe each new replica, fresh authentication checks, and draining.
5. Verify no consumer still requires G1.
6. Revoke G1 on the simulator.
7. Verify G2 keeps working and G1 is rejected.

Record error counts, latency, and transition timestamps. Illustrative commands or manifests do not replace testing on a live system.

### 12.2. Scenarios to Proactively Test

| Scenario | Expected Behavior |
| --- | --- |
| G2 not yet accepted by simulator | Candidate does not enter service; rollout stops short of terminating healthy Pods |
| One Pod fails to load Secret | Unconverged Pod is detected; G1 is not revoked yet |
| Refresh arrives before updated file | Does not falsely report G2; waits or retries cleanly |
| Property changes yet SDK retains old token | Fresh authentication check catches the discrepancy |
| Pool retains only old connections | New physical connection test is still executed |
| Watcher loses permissions or network | Error signal emitted; notification is not assumed delivered |
| Infrequent job still references G1 | Consumer inventory catches it before revocation |
| G2 fails after G1 already revoked | Executes post-revocation plan rather than reverting to invalidated credential |

### 12.3. Completion Evidence

A rotation meets its goal when:

- G2 is accepted by the receiver before entering active use.
- Every required consumer has fresh-authentication proof of using G2.
- In-flight requests and tasks are handled as designed.
- Service quality is measured throughout the process.
- G1 is revoked at the authoritative system and can no longer authenticate.
- Old Secrets, access rights, and stale data are cleaned up per policy.
- A tested response plan exists for post-revocation states.

The target outcome is a workflow with explicit transition gates. Every gate relies on evidence from clients and receiving systems rather than merely a Secret update notice or a successful refresh signal.
