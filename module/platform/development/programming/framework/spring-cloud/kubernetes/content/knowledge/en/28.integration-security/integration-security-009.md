# Auditing Access and Changes to Configuration Resources

## Objectives and Scope

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson builds an approach to answer two sets of questions: who read or modified ConfigMaps/Secrets on Kubernetes, and which Spring applications actually used the configuration after the change. These two sets of evidence must be correlated, yet neither replaces the other.

After this lesson, you will be able to:

- Distinguish Kubernetes audit logs, Kubernetes Events, application logs, and GitOps history.
- Read identity, resource, verb, stage, and outcome in an audit record.
- Design a policy recording access/changes while limiting exposure of sensitive configuration data.
- Correlate a configuration rollout with Configuration Watcher activity and each Pod's state.
- Practice permitted reads, denied access, ConfigMap updates, and observing watches.
- Detect log collection gaps before concluding no unusual activity occurred.

Prerequisites: ConfigMap, Secret, ServiceAccount/RBAC, and how Spring applications receive configuration. Audit examples use the `audit.k8s.io/v1` schema; the Configuration Watcher section references Spring Cloud Kubernetes **3.3.x**, and the application audit section references Spring Boot **3.5.x**. When applying these, verify against your actual cluster version, release train, and platform audit export mechanism.

Records, identities, and change IDs in this lesson are illustrative data. The exercise uses only non-secret ConfigMaps; there is no need to create real Secrets to test a denied request.

## 1. Start with Questions That Require Evidence

Suppose `orders` reads configuration in the `shop` namespace. After a configuration change, some Pods behave differently than expected. A useful report must separate the questions:

1. Who or which controller sent the request to the API?
2. Which cluster, namespace, resource, and name did the request target?
3. Was it a read, a watch stream, a real write, a dry-run, or a denied operation?
4. Was the proposed configuration accepted and persisted by the API as expected?
5. Did Watcher detect the change and send notifications to the right application?
6. Which Pods applied the expected revision, and which Pods have not converged yet?

Reasoning example: a successful `patch configmaps` record explains that the API processed a write request, yet does not prove beans across all three replicas were refreshed. Conversely, `orders` logging that it received a refresh notification does not identify who modified the ConfigMap.

Therefore, the goal of auditing is building an evidence chain sufficient to evaluate events, not merely turning up DEBUG logging across every library.

## 2. What Does Each Information Source Prove?

| Source | Primary Evidence | Limitations to Remember |
| --- | --- | --- |
| Kubernetes audit log | API requests, identity, target, verb, and outcome per policy | Does not automatically record old/new values or whether the app applied the config |
| Kubernetes Event | Operational signals emitted by components/controllers | Not a complete history of all GET/PATCH calls and does not replace API audit |
| Spring application logs/traces | In-process config loading, refresh, checks, and application | Reflects only the points the application explicitly logs |
| Configuration Watcher logs | Change reception and notification handling per design | Sending successfully does not prove every bean uses the new value |
| Git, pipeline, GitOps controller | Proposals, approvers, commits, and reconciliation runs | Desired state in Git does not prove the cluster received it cleanly |
| Collection pipeline telemetry | Latency, dropped events, parser errors, and storage health | Required to evaluate completeness of the sources above |

Kubernetes distinguishes audit events from Event resources. Event resources serve operational event info and have separate generation/retention rules; see [Kubernetes Event API](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/). `kubectl get events` is not a command for querying full Secret access history.

Similarly, `metadata.managedFields` indicates field ownership metadata for an object, not an immutable history of every value. Field manager names also do not substitute for authenticated identities. Cross-reference [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 3. Understanding How a Request Is Audited

### 3.1. Auditing Happens at the Control Plane

`kube-apiserver` generates records according to policy and forwards them to a log file backend or webhook. Enabling logging inside a Spring application does not enable Kubernetes auditing. On managed clusters, the platform may offer separately managed export mechanisms and policies; confirm actual capabilities rather than editing control-plane manifests from a generic guide.

Foundational documentation for this mechanism is [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/). During investigations, always record the cluster ID, UTC time window, and log export source to avoid mixing up clusters with identical namespaces/resource names.

### 3.2. Stage Differs from Operation Outcome

| Stage | Meaning When Reading Evidence |
| --- | --- |
| `RequestReceived` | API received the request into the audit handler; insufficient to conclude success |
| `ResponseStarted` | Response started for a long-running request, typically watch |
| `ResponseComplete` | Response completed; also read the status code |
| `Panic` | Records a panic during request handling |

A single request can generate multiple records sharing the same `auditID`. Counting each line as an independent operation inflates access counts inaccurately. For open watches, searching only for `ResponseComplete` can miss ongoing activity.

Stages and record fields are defined in the [audit API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/). Do not conflate `RequestReceived` or an `allow` authorization decision with a conclusion that the object was actually modified.

### 3.3. Watches and Caches Create Observation Limits

A single watch request can deliver many changes over the same stream. Do not expect a new audit request for each notification an informer receives. Reconnects can create another request with a different `auditID`.

An application reading ConfigMaps/Secrets from a local cache also does not generate an API request on each value read. When configuration is mounted into a Pod, reading files inside the container is not a GET from the application's ServiceAccount to the API. Resource delivery operations may carry the identity of another cluster component.

Thus, audit logs show **observed API access**, not a ledger of every time business logic reads a configuration variable or every byte of a Secret used.

## 4. Choosing Logging Levels Without Creating Another Secret Store

### 4.1. Four Audit Levels

| Level | Primary Contents | Consequence When Used with Config |
| --- | --- | --- |
| `None` | Do not log events matching rule | Intentional, accepted observation gap |
| `Metadata` | Identity, timestamp, target, verb, and audit metadata; no request/response bodies | Starting point to track access and operations |
| `Request` | Adds request body for resource requests | May contain submitted configuration values |
| `RequestResponse` | Adds both request and response bodies | May copy entire sensitive payloads into logs |

Do not choose `RequestResponse` broadly for Secrets. Base64-encoded `data` can still be decoded; `stringData` in requests can contain plaintext. ConfigMaps can also be misused to hold passwords, so never assume every ConfigMap body is safe. Principles for limiting data exposure are covered in [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

`Metadata` lowers the risk of logging bodies, yet does not make remaining fields harmless: object names, URIs, annotations, or error messages can still be sensitive. Never put tokens/passwords in resource names, query strings, change IDs, or error messages.

### 4.2. Starter Policy Prioritizing Metadata

The example below is an **API server policy file**, not a manifest to run `kubectl apply` on like a Role or ConfigMap:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
  - RequestReceived
omitManagedFields: true
rules:
  # Keep Secrets and token subresources at metadata-only (no bodies).
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets", "serviceaccounts/token"]

  # Track both reads and writes of ConfigMaps.
  - level: Metadata
    resources:
      - group: ""
        resources: ["configmaps"]

  # Access to config can change through RBAC.
  - level: Metadata
    resources:
      - group: rbac.authorization.k8s.io
        resources:
          - roles
          - rolebindings
          - clusterroles
          - clusterrolebindings

  - level: Metadata
    resources:
      - group: ""
        resources: ["serviceaccounts"]

  # Example uses a broad fallback; assess load before deploying.
  - level: Metadata
```

The first matching rule sets the audit level. The fallback above continues logging Metadata for other requests so the illustration does not silently drop them; it can generate high volume. When building a production policy, explicitly decide which groups to exclude or retain and measure load accordingly.

`omitManagedFields: true` omits only managed fields from audited bodies; it does not redact `data`, tokens, or private keys. Omitting `RequestReceived` reduces record volume but loses evidence at that stage; understand the trade-off before using it in synchronous audit requirements.

If you need to inspect bodies of **non-secret test ConfigMaps**, insert the following rule **before the general ConfigMap rule**:

```yaml
- level: Request
  namespaces: ["audit-lab"]
  verbs: ["create", "update", "patch"]
  resources:
    - group: ""
      resources: ["configmaps"]
```

This is an optional addition, unnecessary for the Metadata exercise. A namespace does not guarantee non-sensitive content; enable it only in a test environment with controlled data. Audit policy is not an automatic filter redacting all secret fields inside JSON/YAML.

### 4.3. Policy Requires a Collection and Retention Backend

On a self-managed control plane, API server startup flags might include:

```text
--audit-policy-file=/etc/kubernetes/audit-policy.yaml
--audit-log-path=/var/log/kubernetes/audit.log
--audit-log-maxage=7
--audit-log-maxbackup=10
--audit-log-maxsize=100
```

Paths must exist/be mounted with permissions matching how the API server runs. The values above only illustrate rotation; they do not guarantee keeping seven full days if file count/size limits rotate old logs earlier. Flag docs are in [kube-apiserver reference](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-apiserver/).

Changing policies or control-plane flags is the cluster administration team's job. On managed clusters, use the provider-supported audit export mechanism; a Spring application cannot conjure past logs via a new property.

## 5. Reading a Concrete Record

The condensed example below represents a completed ConfigMap modification request. All values are synthetic:

```json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "9f31d472-24ab-4ebf-a398-7ac482f622a0",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/shop/configmaps/orders",
  "verb": "patch",
  "user": {
    "username": "system:serviceaccount:gitops:config-reconciler",
    "groups": ["system:serviceaccounts", "system:authenticated"]
  },
  "sourceIPs": ["10.20.1.18"],
  "userAgent": "config-reconciler/example",
  "objectRef": {
    "resource": "configmaps",
    "namespace": "shop",
    "name": "orders",
    "apiVersion": "v1"
  },
  "responseStatus": {"code": 200},
  "requestReceivedTimestamp": "2026-11-25T03:15:00.120000Z",
  "stageTimestamp": "2026-11-25T03:15:00.155000Z",
  "annotations": {"authorization.k8s.io/decision": "allow"}
}
```

Proper interpretation: the API recorded a PATCH request to `shop/orders`, sent under the controller's ServiceAccount identity, completing with HTTP 200. A Metadata record does not provide old/new bodies, Git commits, or the application's refresh outcome.

### 5.1. Distinguishing Verified Identity from Client-Supplied Info

- `user.username` and groups identify the principal authenticated by the API.
- If `impersonatedUser` is present, preserve both the original caller and the impersonated identity during analysis.
- `userAgent` is client-supplied data and can be spoofed.
- Parts of `sourceIPs` may originate from client/proxy headers; understand the trusted proxy chain.

These limitations are noted in [Kubernetes audit Event definitions](https://github.com/kubernetes/apiserver/blob/master/pkg/apis/audit/types.go). Do not suppress alerts merely because the user agent contains the name of a familiar tool.

**Audit event** annotations do not automatically include ConfigMap `metadata.annotations`. For instance, attaching `audit.example.com/change-id` to a ConfigMap does not make that field appear in Metadata audit records; linking them requires controlled deployment/read metadata sources or an explicitly designed supplemental mechanism.

### 5.2. Reading Response Codes in Context

| Outcome | What Can Be Concluded | What Still Must Be Verified |
| --- | --- | --- |
| GET succeeded | API returned results to that identity per request | Whether app used the data or only checked/diagnosed |
| PATCH succeeded | API accepted and processed the request | Was it dry-run, substantive, and what is the final stored state |
| `403` | Request denied per actual message | Denied by RBAC or which policy/stage; who was denied |
| `409` | Conflict needing handling | Did a subsequent retry succeed |
| Watch started | Stream opened | Which changes the client received and processed |

Authorization allowing a request does not mean admission will accept it. Admission can validate or mutate requests before persistence; see [Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/).

Dry-run passes through many validation steps without persisting changes. Therefore, check `dryRun=All` in request context before counting a change as deployed; refer to [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run). Never treat HTTP 2xx as the sole indicator.

## 6. Linking Changes from Git to Each Spring Pod

### 6.1. Evidence Chain

```mermaid
flowchart LR
    G[Commit and approval] --> P[Pipeline or GitOps reconcile]
    P --> K[Request to update ConfigMap or Secret]
    K --> A[Kubernetes API audit]
    K --> W[Watcher receives change]
    W --> N[Refresh notification or rollout]
    N --> R[Pod reads and applies config]
    R --> E[Evidence of effective revision]
    A -. Correlate by resource and time .-> E
```

In GitOps, audit logs may record the controller identity instead of the person who edited Git. To find who authored a change, correlate with the commit/PR and reconciliation run. Do not rename a controller identity to a developer's name by guesswork.

A correlation field set defined by your system might include:

| Field | Appropriate Source | Notes |
| --- | --- | --- |
| Cluster ID, namespace, kind/name | Platform and object | Names can repeat across clusters |
| Object UID | Metadata on object read/write | Distinguishes objects deleted and recreated with the same name |
| `resourceVersion` | API-provided metadata | Opaque value; do not use as timestamp or business revision |
| Change ID, commit, reconcile ID | Pipeline/controller | Meaningful only when generation and correlation are controlled |
| `auditID` | An API request and its stages | Does not default to matching change ID or trace ID |
| Revision applied by app | Config validation component inside app | Must reflect active usage, not merely reception |
| Pod UID, application version | Deployment environment | Identifies replica and startup instance |

Not every audit event includes UID/resourceVersion/object name, especially collection requests. If the pipeline wants to store these fields, extract them from appropriate API responses and log them selectively via an allowlist. Do not raise auditing to body-logging levels just to fetch one field and accidentally log entire Secrets.

### 6.2. Configuration Watcher Is Not a Complete Audit System

In Spring Cloud Kubernetes 3.3.x, Configuration Watcher can watch ConfigMaps/Secrets and notify via HTTP refresh or Spring Cloud Bus per configuration. It requires proper namespaces/RBAC and source selection criteria. Refer to [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

A refresh notification does not necessarily carry the original author, auditID, and source revision. If those fields are needed, design a dedicated correlation channel; do not assume the library propagates them end-to-end.

With mounted files, the time files update and the time notifications arrive can diverge. With environment variables, updating a ConfigMap does not automatically update the running process's environment. Update mechanism limits are explained in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Accordingly, record separate states such as `CHANGE_OBSERVED`, `REFRESH_REQUESTED`, `CONFIGURATION_APPLIED`, and `CONFIGURATION_REJECTED`. These are **application/system-defined** event names, not default events guaranteed to be emitted by Spring Cloud Kubernetes.

### 6.3. Emitting Deliberate Application Events

The example below illustrates a recording point after the application applies and validates a revision. It does not listen to all ConfigMap changes on its own:

```java
package example.orders;

import java.util.Map;
import org.springframework.boot.actuate.audit.AuditEvent;
import org.springframework.boot.actuate.audit.listener.AuditApplicationEvent;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
public class ConfigurationAudit {

    private final ApplicationEventPublisher publisher;

    public ConfigurationAudit(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void applied(String namespace, String sourceName,
                        String revision, String podUid) {
        Map<String, Object> data = Map.of(
                "namespace", namespace,
                "sourceKind", "ConfigMap",
                "sourceName", sourceName,
                "revision", revision,
                "podUid", podUid);

        AuditEvent event = new AuditEvent(
                "orders", "CONFIGURATION_APPLIED", data);
        publisher.publishEvent(new AuditApplicationEvent(event));
    }
}
```

`orders` here is the application agent emitting the event, not a claim about who modified the ConfigMap. Parameters must come from trusted internal context and contain only non-sensitive metadata/revisions; never take raw config bodies or caller-supplied headers and log them directly.

The example APIs are documented in [AuditEvent](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/audit/AuditEvent.html) and [AuditApplicationEvent](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/audit/listener/AuditApplicationEvent.html). The application needs the appropriate Actuator dependency and a configured event receiver/sink.

Spring Boot provides `AuditEventRepository`; the in-memory implementation suits development only and does not provide durable history across restarts. Spring Security's authentication/authorization audit mechanism also does not automatically observe the Kubernetes API or confirm applied configuration; see [Spring Boot Auditing](https://docs.spring.io/spring-boot/3.5/reference/actuator/auditing.html).

If the application has multiple configuration sources, a revision representing just one ConfigMap may be insufficient. Define clearly which sources compose an aggregate revision, and do not mark "applied successfully" solely because a callback ran. Avoid logging direct hashes of Secrets with small candidate spaces because log readers might guess values.

## 7. Hands-On Practice in a Test Namespace

### 7.1. Prerequisites

Use a test cluster with auditing enabled and an authorized log export path. Administrators confirm namespace `audit-lab` is reserved for this exercise, the policy logs Metadata for ConfigMaps/Secrets, and practitioners have permission to create exercise resources.

To test `--as`, the current account also needs permission to impersonate the test ServiceAccount. If unavailable, use a login context already issued to the matching identity; do not misinterpret a missing impersonation permission error as the ServiceAccount lacking ConfigMap read permission.

Set the confirmed lab cluster context:

```powershell
$labContext = 'training-cluster'
kubectl --context $labContext config current-context
```

`--context` selects the target for each command; viewing config does not prove permissions or audit pipelines are working. Verify endpoints/contexts against environment info before creating resources.

### 7.2. Creating an Identity Allowed Only to GET One ConfigMap

The manifest below contains no credentials. Run in PowerShell using the confirmed lab context:

```powershell
@'
apiVersion: v1
kind: Namespace
metadata:
  name: audit-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: audit-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-config
  namespace: audit-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-orders-config
  namespace: audit-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: audit-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-orders-config
'@ | kubectl --context $labContext apply -f -
```

This Role supports the GET-by-name test; it is not a complete Role for informers or watchers. Name-restricted LIST/WATCH also requires a matching selector from the client. See [RBAC resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Do not create tokens to paste into a terminal: the impersonation test uses admin-granted permissions and produces evidence of both the original identity and the impersonated identity.

### 7.3. Writing Dummy Config and Revisioned Changes

Define a test function using server-side apply. The change ID is stored in both an annotation and non-sensitive revision data:

```powershell
function Set-LabConfiguration {
    param(
        [string]$Revision,
        [bool]$FeatureEnabled
    )

    $enabledText = $FeatureEnabled.ToString().ToLowerInvariant()
    $manifest = @"
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders
  namespace: audit-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    audit.example.com/change-id: "$Revision"
data:
  demo.revision: "$Revision"
  demo.feature-enabled: "$enabledText"
"@

    $manifest | kubectl --context $labContext apply --server-side --field-manager=lesson-audit -f -
    if ($LASTEXITCODE -ne 0) { throw 'Failed to write lab configuration.' }
}

Set-LabConfiguration -Revision 'CHG-LAB-001' -FeatureEnabled $false
Set-LabConfiguration -Revision 'CHG-LAB-002' -FeatureEnabled $true
```

Verify the final stored state by displaying only metadata and the public revision of the lab ConfigMap:

```powershell
$configJson = kubectl --context $labContext -n audit-lab get configmap orders -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read lab ConfigMap.' }
$config = $configJson | ConvertFrom-Json

[pscustomobject]@{
    Uid = $config.metadata.uid
    ResourceVersion = $config.metadata.resourceVersion
    Revision = $config.data.'demo.revision'
    ChangeId = $config.metadata.annotations.'audit.example.com/change-id'
}
```

This snippet reads the entire **known non-secret dummy ConfigMap** in memory to extract needed fields. Never use this same pattern to dump Secrets or production objects with unverified contents.

Expect revision `CHG-LAB-002`. When inspecting audit logs, do not expect every apply command to be logged with a verb literally named `apply`: check actual PATCH/create requests and status codes. If a conflict occurs due to another field manager, record the error and verify you targeted the right exercise resource; do not force-overwrite out-of-scope resources.

### 7.4. Permitted Reads and Denied Access

```powershell
$labReader = 'system:serviceaccount:audit-lab:config-reader'

kubectl --context $labContext --as $labReader -n audit-lab get configmap orders -o name
kubectl --context $labContext --as $labReader -n audit-lab get secret audit-lab-not-a-real-secret -o name
```

Expect the first command to succeed and the second to be denied if the ServiceAccount holds no extra permissions. The Secret does not need to exist: the goal is testing an unauthorized resource read request.

Find both requests in the audit logs by namespace, object name, timestamp, user, and `impersonatedUser`. If the second command succeeds or reaches `NotFound` instead of being blocked as expected, inspect other bindings and effective permissions; do not ignore it just because the newly created Role looks narrow.

`kubectl auth can-i` is useful for checking permissions, yet it is a different kind of check request; it does not replace evidence from an actual GET command executed.

### 7.5. Observing a Long-Running Watch

In another terminal, using a lab identity with watch permission:

```powershell
$labContext = 'training-cluster'
kubectl --context $labContext -n audit-lab get configmaps --field-selector=metadata.name=orders --watch-only -o name
```

Make another ConfigMap change in the first terminal, then terminate the watch with Ctrl+C after observing. Inspect `ResponseStarted` and, when present, `ResponseComplete` for the watch request. Do not expect each notification line on the terminal to produce a separate auditID.

For a lab environment with the `orders` app and Configuration Watcher deployed, you can further check source labels, watcher namespaces, refresh notifications, and per-Pod revisions. That is an extension requiring a configured app/watcher; the baseline audit exercise does not deploy them automatically.

## 8. Extracting Records Using a Field Allowlist

The PowerShell example below assumes admins provide an NDJSON file **from a single cluster**, each line being an audit `Event` exported in the proper schema. It does not assume every cloud service exports logs in identical structure:

```powershell
$auditPath = 'C:/audit-lab/audit.ndjson'
$parseErrors = 0

$summary = foreach ($line in Get-Content -LiteralPath $auditPath) {
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    try {
        $event = ConvertFrom-Json -InputObject $line -ErrorAction Stop
    } catch {
        $parseErrors++
        continue
    }

    if ($event.apiVersion -ne 'audit.k8s.io/v1' -or $event.kind -ne 'Event') {
        throw 'Must normalize wrapper or EventList before filtering.'
    }

    if ($event.objectRef.namespace -ne 'audit-lab') { continue }
    if ($event.objectRef.resource -notin @('configmaps', 'secrets')) { continue }
    if ($event.stage -notin @('ResponseStarted', 'ResponseComplete', 'Panic')) { continue }

    [pscustomobject]@{
        At = $event.stageTimestamp
        AuditId = $event.auditID
        Stage = $event.stage
        Actor = $event.user.username
        Impersonated = $event.impersonatedUser.username
        Verb = $event.verb
        Resource = $event.objectRef.resource
        Name = $event.objectRef.name
        Code = $event.responseStatus.code
    }
}

if ($parseErrors -gt 0) {
    throw "Encountered $parseErrors malformed lines; cannot conclude data completeness."
}

$summary | Sort-Object At | Format-Table -AutoSize
```

This filter serves the exercise with populated object references. Collection requests or records missing references may require checking normalized URIs in your pipeline; do not conclude they do not exist merely because they do not appear in the table.

The snippet never prints `requestObject`, `responseObject`, or full annotations. When implementing similar queries on centralized log systems, add cluster ID and time bounds, retain raw records under appropriate access controls, and never silently ignore parse errors.

To count requests, group by cluster and `auditID` and read stages together; to deduplicate records re-sent by collectors, key on both stage and source. Do not collapse distinct stages just because their auditID matches.

## 9. Designing Context-Aware Alerts

| Signal | Why Investigate | How to Reduce Unhelpful Noise |
| --- | --- | --- |
| New ServiceAccount reading/listing/watching out-of-scope Secrets | Possible permission change or abnormal access path | Compare against baseline by workload, namespace, and deployment time |
| Many denied configuration read requests | Possible misconfiguration or permission probing | Distinguish a single broken rollout from multi-target probing |
| ConfigMap/Secret written by out-of-process identity | Possible direct manual edit or misused credential | Cross-check change windows, break-glass, and approved pipelines |
| RoleBinding/ClusterRoleBinding altered before an access burst | Possible privilege escalation prior to reading data | Correlate actor, granted subject, and time window |
| API config write succeeded yet Pods did not apply it | Possible lost notification, stale source read, or refresh failure | Check per-Pod revisions, not only watcher logs |
| Audit events suddenly drop or stop reaching collector | Possible evidence loss | Check pipeline health before concluding workloads stopped |

Do not alert only on writes. `list` or `watch` on Secrets can deliver data from many Secrets to a client; an allowed request that exceeds workload needs still warrants review.

Conversely, a legitimate watcher normally generates baseline LIST/WATCH and reconnects. Build baselines per identity and client mechanism in use rather than expecting every Pod to have the same GET count. If an application only uses Service DNS yet exhibits bulk Secret reading, inspect enabled features/dependencies and granted permissions.

Alert thresholds must reflect actual scope and frequency. Self-constructed example: a namespace normally sees 10 config reads/minute and jumps to 300 requests/minute after a rollout; before concluding unauthorized access, check new replica counts, reconnects, and config loading behavior. Actor/resource breakdown helps separate causes.

## 10. Protecting and Verifying the Audit Pipeline Itself

Audit logs are also sensitive data. Separate rights to read evidence, edit policies, and operate applications; ordinary workloads need no rights to delete/modify audit stores. Use verified transport, access-controlled storage, and tamper/deletion detection matching system needs.

Do not call a log file "immutable" just because the application lacks write access: administrators or collector processes can still affect it. If tamper resistance is required, design and verify it at the storage/process layer, and record who reads or exports evidence.

Operational metrics to monitor include latency from API to query store, export errors, queues, capacity, rotation, access controls, schema mismatches, and clock sync across components. Retention must match defined investigation needs; do not treat the example's rotation flags as a complete retention policy.

Batching and synchronous write modes trade off latency, load, and failure behavior. Do not assume enabling a mode guarantees zero record loss. If considering `blocking-strict`, understand it acts on audit failures at `RequestReceived`; the example policy omits that stage and therefore does not imply equivalent request blocking.

Kubernetes exposes metrics such as `apiserver_audit_event_total` and `apiserver_audit_error_total` to monitor audit export; verify versions and metric access in your actual environment. Reference the operations section in [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/#parameter-tuning).

Verify end-to-end with a lab change carrying a non-sensitive identifier: from API operation, raw record, collector record, to query results. A parser running cleanly on a sample file does not prove every API server in the cluster is being collected.

If a request is missing, check policy, omitted stages, which API server handled the request, export path, latency, rotation, query filters, and schema in order. Conclude strictly within available evidence: "not found in source X during window Y," never claiming "nobody accessed it."

## 11. Investigation Scenario: API Updated, One Pod Still Runs Old Config

Hypothetical scenario: at 03:15 UTC, the controller writes revision `CHG-042` to ConfigMap `shop/orders`. Two Pods report the new revision; the third Pod remains on `CHG-041`. Some requests still exhibit old behavior.

Reconstructing the timeline:

1. From the pipeline, identify the commit/change ID and expected reconciliation run.
2. From audit logs, confirm the request hit the exact cluster/object, controller identity, completion stage, and response code; rule out dry-run or failed retries.
3. From controlled metadata/read output, confirm the source's current UID and revision.
4. From watcher, inspect source observation and notification handling, avoiding treating a single "sent" log as proof for all three Pods.
5. From the application, correlate Pod UID, applied revision, and post-refresh check results.
6. From operational data, verify whether the remaining Pod received the notification, reloaded the exact source, and updated the right beans.

A verifiable conclusion is: "the change to the API was observed and two replicas confirmed application; the third replica lacks evidence of applying the new revision." The root cause could lie in the notification path, mounted file sync timing, bean binding, or Pod lifecycle; do not blame RBAC without corresponding denial evidence.

If rollback is required, create a new change with its own change ID and record the target revision. Never delete/alter old logs to make history appear aligned with desired state. After rollback, still reconcile every replica just like a normal change.

## 12. Self-Check Questions

- Does `kubectl get events` tell you who ran GET on a Secret? **No; you need the appropriate API audit source.**
- Are two audit records with the same `auditID` always two distinct accesses? **No; they can be stages of a single request.**
- Does Metadata audit automatically include a change ID from a ConfigMap's annotation? **No; audit annotations and object annotations are different sources.**
- Does Watcher successfully opening a watch prove it processed every change? **No; you need reception/processing evidence and application state.**
- Is HTTP 200 on a PATCH enough to prove every Pod uses the new value? **No; consider dry-run, persisted state, and per-Pod application lifecycle.**
- Should you log entire Secrets for more thorough auditing? **No; select targeted evidence and minimize sensitive data exposure.**
- Does finding no audit records prove no access occurred? **No; you must evaluate policy scope and collection pipeline completeness.**

For Spring Cloud Kubernetes, an effective audit design clearly separates **API access**, **source changes**, and **effective configuration inside the application**. Every conclusion must remain tied to its own evidence source, identity, target, and observation limits.
