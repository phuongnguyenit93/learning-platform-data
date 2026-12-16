# Access Control for Sources, Outputs, and Checkpoint Storage

A dataflow graph typically reads from multiple sources, transforms data across processors, writes results to sinks, and persists checkpoints to resume after failures. Every touchpoint is a security boundary. Checking permissions only at an entry API allows a node to accidentally read an out-of-scope source, a sink to write into another tenant, or a checkpoint to expose data that a user is not authorized to view.

Graph security must span the entire data lifecycle: **authenticating identities, authorizing each resource, propagating security context safely across stages, isolating tenants, protecting secrets, encrypting data and checkpoints, auditing access, and revoking permissions when runs finish**. Every source, sink, and checkpoint store needs least-privilege permissions tailored to its exact role.

This lesson presents a dataflow threat model, distinguishes authentication from authorization, designs permissions across sources/processors/sinks/checkpoints, protects tenants and sensitive data, manages secrets, covers encryption and integrity, secures checkpoint storage, addresses auditing/retention, and demonstrates enforcement in Java 17.

## 1. Identifying Graph Security Boundaries

A simple pipeline may involve the following boundaries:

```mermaid
flowchart LR
    U["Caller / Scheduler"] -->|Identity + request| S["Source"]
    S -->|Authorized records| P["Processors"]
    P -->|Authorized result| K["Sink"]
    P -->|State / offset| C["Checkpoint store"]
    C -->|Restore after restart| P
    K -->|Audit event| A["Audit system"]
    S -->|Audit event| A
    C -->|Audit event| A
```

Critical boundaries:

- **Caller → graph:** who may create, run, stop, or inspect graph status?
- **Graph → source:** which topics, tables, objects, or APIs may the graph read?
- **Processor → dependency:** which services or secrets may a node access?
- **Graph → sink:** where and under what scope may the graph write results?
- **Graph → checkpoint store:** which state, offsets, and metadata may the graph read/write?
- **Operator → observability:** who may view payloads, traces, logs, and checkpoints?

Never assume a single broad permission such as `dataflow:run` implicitly authorizes every operation inside the graph. Graph control permissions and data access permissions are separate concerns.

## 2. Threat Model: What Can Go Wrong?

| Threat | Example | Consequence |
| --- | --- | --- |
| Unauthorized source read | Graph reads another tenant's topic | Data exposure |
| Unauthorized sink write | Processor writes reports to an unauthorized bucket | Data leakage or tampering |
| Checkpoint disclosure | User downloads checkpoints holding sensitive payloads | Data exposure despite protected sources |
| Checkpoint tampering | Attacker modifies offsets or state | Skipped records, replays, or corrupted outputs |
| Confused deputy | Over-privileged service account reads on a caller's behalf | Indirect privilege escalation |
| Tenant spoofing | Event declares a different tenant | Cross-tenant access |
| Secret exposure | Tokens appear in configs, logs, or checkpoints | Dependency compromise |
| Replay | Replaying old checkpoints or commands | Repeated side effects or state rollback |
| Privilege escalation | Processor receives unnecessary admin permissions | Expanded attack surface |
| Resource exhaustion | Spawning unbounded graphs/runs or checkpoints | CPU, storage, or connection starvation |

A threat model should identify assets, actors, trust boundaries, sensitive actions, impacts, and mitigations. In multi-tenant graphs, tenant isolation must hold as an invariant across sources, processors, sinks, and checkpoints.

## 3. Authentication and Authorization

These two concepts answer distinct questions:

- **Authentication:** who is the caller or workload?
- **Authorization:** what is that identity allowed to do on which resource?

A request carrying a valid token may still lack permission to read a specific source.

### 3.1. Caller and Workload Identities

A graph may be launched by a user via UI/API, a scheduler, another service, a workflow engine, or an operator. The initiator's identity is not necessarily the runtime identity used to read sources. Track:

1. **Initiator identity:** who requested the graph run?
2. **Workload identity:** which process or service account executes the graph?
3. **Delegated scope:** within what scope may the workload act on the initiator's behalf?

Never extract a username or tenant from a payload and treat it as an authenticated identity.

### 3.2. Workload Identity

Each graph or workload group should have a dedicated service identity, such as:

```text
service:orders-enrichment
service:billing-export
service:customer-profile-refresh
```

Do not share one administrative credential across all graphs. If one graph is compromised, blast radius remains confined to the resources granted to that identity.

### 3.3. Tokens and Credentials

Prefer short-lived credentials issued by an identity provider or secret manager. Tokens require proper target-service audience, minimal scopes, appropriate expiration, rotation, and revocation. Never write tokens into logs, metric labels, or checkpoints.

Do not pass raw bearer tokens across every node when downstream nodes do not require those privileges. Whenever possible, use workload identities or scoped per-dependency tokens.

## 4. Resource- and Action-Based Authorization

Permissions should be defined by three elements:

\[
Permission = Principal + Action + Resource
\]

Example:

- Principal: `service:orders-enrichment`.
- Action: `read`.
- Resource: `topic:orders.tenant-a`.

Another permission might be `write` on `bucket:reports.tenant-a`. Permission to read a topic does not imply permission to write a bucket; permission to run a graph does not imply permission to read all checkpoints.

### 4.1. Reference Permission Matrix

| Component | Typical required actions | Resource |
| --- | --- | --- |
| Source reader | Read/list/subscribe | Topic, table, object, API |
| Processor | Invoke/read dependency | API, model, reference data |
| Sink writer | Write/append/commit | Topic, table, bucket |
| Checkpoint store | Read/write/list/delete per policy | Checkpoint prefix or object |
| Graph operator | Start/stop/inspect | Graph/run metadata |
| Auditor | Read audit metadata | Audit log/store |

Grant only actions genuinely required. An append-only sink likely does not need delete or overwrite permissions.

### 4.2. Enforce Permissions at Execution Points

A UI may hide buttons or an API gateway may check access, yet source adapters, sink adapters, and checkpoint stores must still enforce permissions. This is defense in depth.

Never rely on a client-supplied `authorized=true` flag. Policy decisions must rely on verified identity and server-determined resources.

### 4.3. Resource-Specific Policies

Practical policies can evaluate principal/workload identity, action, resource name/namespace, tenant, environment, data classification, run state/approvals, time, and network conditions. Centralize policy management with versioning and auditing so allow/deny decisions are explainable.

## 5. Least Privilege per Node

Least privilege means each component holds only the permissions needed to perform its task.

| Node | Required permissions | Unnecessary permissions |
| --- | --- | --- |
| Order source | Read allowed tenant's orders topic | Delete topics, read billing |
| Normalize | Process provided payloads | Direct database access |
| Customer lookup | Read profile API with narrow scope | Write profiles or read all tenants |
| Risk calculation | Read designated model/rule version | Manage secrets or edit policies |
| Report sink | Append reports to assigned prefix | Delete bucket or edit IAM |
| Checkpoint writer | Write checkpoint prefix of own graph/run | Read checkpoints of other graphs |

### 5.1. Separating Service Accounts by Role

For sensitive graphs, assign distinct identities to source connectors, external API connectors, sink connectors, and checkpoint services. If the runtime cannot assign per-node identities, introduce narrow-privilege adapters/service boundaries and avoid putting broad credentials into the object graph.

### 5.2. No Implicit Privilege Inheritance

A processor receiving an object containing credentials must not automatically inherit authority to use them. Pass the data to process and minimal capabilities rather than handing over full clients or secret manager handles.

### 5.3. Revoking Permissions

When a graph finishes or stops, revoke short-lived tokens if supported, close connections/sessions, stop refresh loops, revoke leases, delete temporary credentials, and retain audit records per retention policy.

## 6. Propagating Security Context Through the Graph

Graphs span multiple threads and async boundaries. Security context must travel explicitly with execution and never be overwritten by event data.

### 6.1. Immutable Context

A context may contain:

```java
record ExecutionContext(
        String principalId,
        String tenantId,
        String graphId,
        String runId,
        String policyVersion) {}
```

Context is constructed after authentication/authorization at the trust boundary. Nodes may read it but must never alter `tenantId` or `principalId`.

### 6.2. Do Not Trust Tenant Fields in Payloads

Events may include a `tenantId` field for consistency checks, yet it must never escalate privileges. Tenant scope must originate from the authenticated execution context or verified claims.

When an event's tenant differs from the execution tenant, the graph must reject or quarantine it per policy rather than switching to the event-declared tenant.

### 6.3. Async Context Propagation

`ThreadLocal` does not propagate safely across `CompletableFuture`, separate executors, or reactive schedulers. When authorization, tracing, or auditing depends on context:

- Pass context as an explicit parameter.
- Use tested framework context propagation mechanisms.
- Capture context at the authenticated boundary.
- Avoid capturing mutable request objects or long-lived tokens in callbacks.

Never read principals from the current thread after switching schedulers unless the framework guarantees propagation.

### 6.4. Delegation and Confused Deputy

A confused deputy happens when an over-privileged service performs an action on a caller's behalf without restricting to the caller's authorized scope.

Mitigate this by separating initiator identity and workload identity, validating delegated scopes before launching a graph, constraining resources/actions inside the execution context, scoping credentials by audience/scope, and auditing both initiator and workload.

## 7. Tenant Isolation

In multi-tenant graphs, every accessible resource must bind to the tenant: source topics/tables/prefixes, cache keys, partition keys, intermediate state, sink destinations, checkpoint namespaces, and trace/log access.

### 7.1. Row-Level and Object-Level Authorization

In databases, row-level security forces queries to see only records owned by the current tenant. In object storage, prefixes or bucket policies constrain object keys by tenant.

Do not rely solely on application-code filtering when databases or storage engines offer stronger policy enforcement. Use both where appropriate.

### 7.2. Tenant-Aware Cache Keys

Cache keys must include the tenant whenever the same entity ID can exist across tenants. A key holding only `customerId` risks returning another tenant's profile.

### 7.3. Partitioning and Shuffling

When repartitioning/shuffling data, partition keys must preserve tenant boundaries. Avoid merging records from multiple tenants into shared state if aggregates could leak cross-tenant information.

### 7.4. Checkpoint Isolation

Checkpoint paths should be built from verified tenant and graph/run identities:

```text
checkpoints/
  tenant-a/
    orders-enrichment/
      run-2026-12-06/
        partition-03/
          state.bin
```

This illustrates a logical layout. Storage permissions must restrict prefixes; never allow callers to pass arbitrary absolute paths.

## 8. Protecting Sources

Sources are where data enters the graph and may contain sensitive information.

### 8.1. Read Scope

Connectors should only be permitted to read exact topics/tables/objects, subscribe to designated consumer groups, read assigned partitions or tenant scopes, and lack delete/alter privileges unless needed.

### 8.2. Schema Validation and Trust Boundaries

Treat source data as untrusted input:

- Validate schemas and sizes.
- Verify tenant/resource ownership.
- Handle malformed payloads safely.
- Limit nesting depth, record size, and decompression ratios.
- Never execute arbitrary code or expressions from payloads.

### 8.3. Data Minimization

Ingest only fields required by the graph. If downstream nodes do not need emails, tokens, or direct identifiers, strip those fields early in the pipeline.

### 8.4. Source Credentials

Fetch source credentials from a secret manager or workload identity with proper scopes and lifetimes. Never hardcode them in source configs or bake them into images.

## 9. Protecting Processors and Dependencies

Processors may call APIs, model services, databases, or script runtimes.

### 9.1. Dependency Allowlists

Allow nodes to call only declared endpoints/services. Restrict dynamic URLs derived from inputs, which can lead to SSRF or access to internal metadata endpoints.

### 9.2. Egress Control

Network policies should restrict destinations and ports a graph may connect to. Separate egress policies per workload or connector.

### 9.3. Validate Outputs Between Stages

Never assume processor outputs are automatically safe. Check schemas, sizes, tenants, and classifications before forwarding to sinks or checkpoints.

### 9.4. Do Not Log Payloads Arbitrarily

Processors may handle PII, payment data, or secrets. Log essential metadata such as event type, run ID, and error category; mask or omit sensitive payloads.

## 10. Protecting Sinks and Outputs

Sinks are where data leaves the graph. An authorization flaw here can leak data to unauthorized buckets, topics, or external systems.

### 10.1. Destination Allowlists

Destinations should be configured and validated by policy. Never let payloads determine target buckets, tables, schemas, or URLs.

### 10.2. Write Scope

Sinks need only specific actions: append instead of admin, write to a granted prefix instead of an entire bucket, insert into allowed tables/schemas instead of DDL, publish only to the right tenant's topic.

### 10.3. Output Classification

Before writing, determine whether outputs contain public data, internal data, confidential business data, personal data, or credentials/secrets. Destinations must match classification and retention requirements. Never write sensitive data to debug topics or shared unpolicied buckets.

### 10.4. Exports and Downloads

Permission to view graph status does not grant permission to download outputs. Downloads require separate authorization on the object/report and must be audited.

## 11. Protecting Checkpoints and Intermediate State

Checkpoints may contain source offsets/partition positions, window/aggregate state, pending outputs, deduplication keys, event payloads, graph/schema/transform version metadata, timers, watermarks, and retry state.

Therefore, checkpoints are often as sensitive as—or more sensitive than—source data. Protecting sources while leaving checkpoints open is insufficient.

### 11.1. Separate Read/Write Permissions

Separate `checkpoint:read`, `checkpoint:write`, `checkpoint:list`, `checkpoint:delete`, and `checkpoint:restore`.

A runtime writing checkpoints may not need list/delete permissions across all checkpoints. Operators performing restores need different permissions than writer services.

### 11.2. Namespaces by Tenant, Graph, and Run

Construct checkpoint keys from server-validated components:

```text
<tenant>/<graph>/<run>/<partition>/<checkpoint-version>
```

Never concatenate paths from arbitrary strings in payloads. Reject `..`, unexpected separators, control characters, and overly long names. When storage supports prefix IAM policies, restrict access to the exact namespace.

### 11.3. Atomic Checkpoints

A checkpoint must never appear complete while partially written. A common pattern:

1. Write payload to a temporary object or new object version.
2. Compute checksum and verify size.
3. Write metadata including graph/run/partition/schema/source offsets.
4. Atomically commit the manifest/pointer.
5. Treat the checkpoint as valid only after commit.

If a crash occurs before commit, incomplete checkpoints must never be restored as complete snapshots.

### 11.4. Integrity and Authenticity

Checksums detect accidental corruption. If an attacker can alter both payload and checksum, plain checksums do not prevent tampering.

For sensitive checkpoints, use authenticated encryption or MACs/signatures with separately protected keys. Restore must verify that the checkpoint belongs to an authorized graph/run, matches tenant and partition, has compatible schema/transform versions, does not roll back source offsets against policy, and passes integrity/authentication checks.

### 11.5. Replay and Rollback

An old checkpoint can cause a graph to reprocess data or repeat side effects. Enforce monotonic versions/sequences, commit markers, and anti-rollback policies. Sinks must still be idempotent or participate in appropriate transaction protocols.

### 11.6. Retention and Deletion

Checkpoints need explicit retention policies:

- Keep the latest checkpoints needed for recovery.
- Retain history per audit/compliance timelines.
- Delete expired checkpoints using a service identity with dedicated delete permissions.
- When deleting a tenant/run, delete objects, manifests, indices, and replicas per policy.
- Never delete checkpoints currently being restored or serving as active recovery points.

## 12. Secret Management

Secrets include database passwords, API keys, signing keys, encryption keys, and connector credentials.

### 12.1. Do Not Store Secrets in Graph Definitions

Graph definitions should reference secrets by name/identifier. The runtime fetches secrets from a secret manager or workload identity. Never commit secrets to Git, YAML, environment dumps, logs, or checkpoints.

### 12.2. Rotation

Design for zero-code-change credential rotation: versioned secrets, policy-driven runtime refreshes, safe connection pool recreation, revoking old credentials after overlap windows, and auditing secret reads.

### 12.3. Separate Secrets by Dependency

Nodes need only credentials for the dependencies they call. Never pass the entire secret bundle to every processor.

### 12.4. Redaction

Exception logs can inadvertently include URLs with passwords, authorization headers, or SQL parameters. Configure redaction in loggers and telemetry exporters, and verify error paths.

## 13. Encryption in Transit and at Rest

### 13.1. In Transit

Use TLS for connections to sources, sinks, checkpoint stores, and dependencies. For high-assurance internal workloads, consider mutual TLS to authenticate both client and server.

Verify hostnames and certificates; never disable certificate verification to work around connection errors.

### 13.2. At Rest

Encrypt source storage holding sensitive data, sink/output storage, checkpoints and intermediate materializations, backups/replicas, and secret/config stores.

### 13.3. Key Management

Store encryption keys in a KMS/HSM or suitable key management system, separate key-usage permissions from storage-admin permissions, enforce rotation/versioning, audit encrypt/decrypt operations, and define backup/recovery policies.

Envelope encryption typically encrypts objects with a data encryption key (DEK), then protects that DEK using a key-encryption key (KEK) in KMS. Never store plaintext keys alongside ciphertext.

### 13.4. Partitioning Keys by Tenant

For strict isolation, use per-tenant keys or encryption contexts. Ensure restore can decrypt only when the identity is authorized for the exact tenant/key context.

## 14. Security Auditing and Observability

Audit logs must answer who did what, to which resource, when, and with what outcome.

Record initiator identity, workload identity, tenant, graph ID/run ID, resource/action, policy decision (`allow`/`deny`), policy version/reason code, timestamp/correlation ID, and checkpoint version or sink destination where appropriate.

Never log bearer tokens, secrets, raw sensitive payloads, or encryption keys in audit logs.

### 14.1. Critical Actions to Audit

- Creating, starting, stopping, and resuming graphs.
- Reading sources or opening subscriptions.
- Writing sinks/exports.
- Reading, writing, restoring, and deleting checkpoints.
- Reading secrets or decrypting objects.
- Modifying policies/roles.
- Access denials and abnormal retries.

### 14.2. Audits Must Be Tamper-Resistant

For investigative reliability, ship audits to a store with separated access, explicit retention, and tamper detection. Graph workloads must never have permissions to delete their own audit records.

### 14.3. Do Not Use High-Cardinality Identity Labels in Metrics

Metric labels should stay low-cardinality such as `graph`, `node`, `action`, and `outcome`. Detailed principal IDs, event IDs, and resource IDs belong in access-controlled audits and traces.

## 15. Java 17: Checking Permissions at Source, Sink, and Checkpoint

The following example illustrates:

- Principals carrying tenants and grants bound to specific actions/resources.
- Sources requiring `READ` on the requested tenant.
- Processors verifying event tenant matches execution context.
- Sinks requiring `WRITE` and deriving destinations from the principal's tenant.
- Checkpoint stores separating `READ`/`WRITE` actions and constructing storage keys from validated tenant and IDs.
- Checkpoints including checksums to detect accidental corruption.

The policy here is an in-memory allowlist for learning where to place enforcement points. Production requires real policy engines/identity providers, storage IAM, authenticated encryption, and audit stores.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public class SecureDataflowAccessDemo {
    enum Action {
        READ,
        WRITE,
        CHECKPOINT_READ,
        CHECKPOINT_WRITE
    }

    record Principal(
            String id,
            String tenantId,
            Set<Grant> grants) {
        Principal {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            grants = Set.copyOf(grants);
        }
    }

    record Grant(Action action, String resourceType, String resourceName) {}

    record Resource(
            String type,
            String tenantId,
            String name) {}

    record OrderEvent(
            String tenantId,
            String orderId,
            long amountCents) {}

    record Report(
            String tenantId,
            String reportId,
            long totalCents) {}

    record CheckpointId(
            String graphId,
            String runId,
            String partitionId) {
        private static final Pattern SAFE_SEGMENT =
                Pattern.compile("[A-Za-z0-9._-]{1,80}");

        CheckpointId {
            validateSegment(graphId);
            validateSegment(runId);
            validateSegment(partitionId);
        }

        private static void validateSegment(String value) {
            if (value == null
                    || !SAFE_SEGMENT.matcher(value).matches()
                    || value.equals(".")
                    || value.equals("..")) {
                throw new IllegalArgumentException(
                        "Invalid checkpoint path segment");
            }
        }
    }

    static final class Authorizer {
        void require(
                Principal principal,
                Action action,
                Resource resource) {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(action);
            Objects.requireNonNull(resource);

            boolean sameTenant =
                    principal.tenantId().equals(resource.tenantId());
            boolean hasGrant = principal.grants().contains(
                    new Grant(action, resource.type(), resource.name()));

            if (!sameTenant || !hasGrant) {
                throw new SecurityException(
                        "Access denied: action=" + action
                                + ", resource=" + resource.type()
                                + "/" + resource.name());
            }
        }
    }

    static final class OrderSource {
        private final Authorizer authorizer;

        OrderSource(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        List<OrderEvent> read(
                Principal principal,
                String requestedTenant) {
            Resource resource =
                    new Resource("topic", requestedTenant, "orders");
            authorizer.require(principal, Action.READ, resource);

            // A real connector reads only after authorization succeeds.
            return List.of(
                    new OrderEvent(requestedTenant, "order-101", 12_500),
                    new OrderEvent(requestedTenant, "order-102", 7_500));
        }
    }

    static final class ReportSink {
        private final Authorizer authorizer;

        ReportSink(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        void write(Principal principal, Report report) {
            Resource resource =
                    new Resource("bucket-prefix", report.tenantId(), "reports");
            authorizer.require(principal, Action.WRITE, resource);

            if (!principal.tenantId().equals(report.tenantId())) {
                throw new SecurityException("Cross-tenant output rejected");
            }

            // A real sink writes to a server-configured destination.
            System.out.println(
                    "WRITE report tenant=" + principal.tenantId()
                            + " id=" + report.reportId()
                            + " totalCents=" + report.totalCents());
        }
    }

    static final class CheckpointStore {
        private final Authorizer authorizer;

        CheckpointStore(Authorizer authorizer) {
            this.authorizer = authorizer;
        }

        String save(
                Principal principal,
                CheckpointId id,
                byte[] payload) {
            Resource resource = checkpointResource(principal, id);
            authorizer.require(
                    principal, Action.CHECKPOINT_WRITE, resource);

            String storageKey = storageKey(principal, id);
            String checksum = sha256(payload);

            // Replace this with authenticated encryption and atomic object commit.
            System.out.println(
                    "CHECKPOINT_WRITE key=" + storageKey
                            + " bytes=" + payload.length
                            + " sha256=" + checksum);
            return checksum;
        }

        void restore(
                Principal principal,
                CheckpointId id,
                byte[] payload,
                String expectedChecksum) {
            Resource resource = checkpointResource(principal, id);
            authorizer.require(
                    principal, Action.CHECKPOINT_READ, resource);

            String actualChecksum = sha256(payload);
            if (!MessageDigest.isEqual(
                    actualChecksum.getBytes(StandardCharsets.US_ASCII),
                    expectedChecksum.getBytes(StandardCharsets.US_ASCII))) {
                throw new SecurityException("Checkpoint integrity check failed");
            }

            System.out.println(
                    "CHECKPOINT_RESTORE key=" + storageKey(principal, id));
        }

        private Resource checkpointResource(
                Principal principal,
                CheckpointId id) {
            return new Resource(
                    "checkpoint",
                    principal.tenantId(),
                    id.graphId() + "/" + id.runId()
                            + "/" + id.partitionId());
        }

        private String storageKey(Principal principal, CheckpointId id) {
            // Tenant comes from authenticated principal, never from payload.
            return "checkpoints/" + principal.tenantId()
                    + "/" + id.graphId()
                    + "/" + id.runId()
                    + "/" + id.partitionId();
        }
    }

    static void validateEventTenant(
            Principal principal,
            OrderEvent event) {
        if (!principal.tenantId().equals(event.tenantId())) {
            throw new SecurityException(
                    "Event tenant does not match execution tenant");
        }
    }

    static String sha256(byte[] payload) {
        try {
            byte[] digest =
                    MessageDigest.getInstance("SHA-256").digest(payload);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public static void main(String[] args) {
        Authorizer authorizer = new Authorizer();
        OrderSource source = new OrderSource(authorizer);
        ReportSink sink = new ReportSink(authorizer);
        CheckpointStore checkpoints = new CheckpointStore(authorizer);

        Principal worker = new Principal(
                "service:orders-enrichment",
                "tenant-a",
                Set.of(
                        new Grant(Action.READ, "topic", "orders"),
                        new Grant(Action.WRITE, "bucket-prefix", "reports"),
                        new Grant(
                                Action.CHECKPOINT_READ,
                                "checkpoint",
                                "orders/run-42/partition-0"),
                        new Grant(
                                Action.CHECKPOINT_WRITE,
                                "checkpoint",
                                "orders/run-42/partition-0")));

        List<OrderEvent> events = source.read(worker, "tenant-a");
        long total = 0;
        for (OrderEvent event : events) {
            validateEventTenant(worker, event);
            total = Math.addExact(total, event.amountCents());
        }

        Report report =
                new Report(worker.tenantId(), "daily-orders", total);
        sink.write(worker, report);

        CheckpointId checkpointId =
                new CheckpointId("orders", "run-42", "partition-0");
        byte[] state = "offset=2;total=20000"
                .getBytes(StandardCharsets.UTF_8);
        String checksum = checkpoints.save(
                worker, checkpointId, state);
        checkpoints.restore(
                worker, checkpointId, state, checksum);

        Principal otherTenant = new Principal(
                "service:other-tenant",
                "tenant-b",
                Set.of(new Grant(Action.READ, "topic", "orders")));
        try {
            source.read(otherTenant, "tenant-a");
            throw new AssertionError("Cross-tenant read should be denied");
        } catch (SecurityException expected) {
            System.out.println("CROSS_TENANT_READ_DENIED");
        }
    }
}
```

Save as `SecureDataflowAccessDemo.java`, compile and run on JDK 17+:

```text
javac SecureDataflowAccessDemo.java
java SecureDataflowAccessDemo
```

Sample output:

```text
WRITE report tenant=tenant-a id=daily-orders totalCents=20000
CHECKPOINT_WRITE key=checkpoints/tenant-a/orders/run-42/partition-0 bytes=20 sha256=...
CHECKPOINT_RESTORE key=checkpoints/tenant-a/orders/run-42/partition-0
CROSS_TENANT_READ_DENIED
```

The exact checksum is computed from the payload at runtime. This example does not connect to real storage; it illustrates enforcement placement and key namespacing. A SHA-256 checksum only detects accidental corruption when the checksum itself is protected. Production requires authenticated encryption/MACs or signatures, storage IAM, atomic commits, and auditing.

## 16. Security Testing for Graphs

Security tests must verify both allow paths and deny paths.

### 16.1. Source Authorization

- Principals authorized for the right tenant/topic can read.
- Principals lacking `READ` are denied.
- A `tenant A` principal requesting a `tenant B` source is denied.
- No source reads occur prior to authorization.

### 16.2. Processor and Context Propagation

- Events whose tenant differs from the execution context are rejected.
- Async callbacks still receive the proper principal/tenant context.
- Payloads cannot alter principals or scopes.
- Nodes without credentials cannot call protected dependencies.

### 16.3. Sink Authorization

- Writes to the authorized tenant/destination succeed.
- Cross-tenant outputs are denied.
- Append-only sinks lack delete permissions.
- Callers cannot pick arbitrary destinations via payloads.

### 16.4. Checkpoint Authorization and Integrity

- Runtime reads/writes only its granted graph/run namespace.
- Accessing another tenant's checkpoints is denied.
- Tampered payloads or checksums are detected.
- Uncommitted checkpoints cannot be restored.
- Stale checkpoints are rejected when rollback is prohibited.
- Delete/list/restore are checked as distinct actions.

### 16.5. Secrets and Auditing

- Tokens never appear in logs or checkpoints.
- Rotation prevents graphs from using old credentials indefinitely.
- Every access denial emits an audit event.
- Workloads cannot delete audit records.
- Principals without decrypt permission cannot read ciphertext.

## 17. Secure Operations and Incident Response

When unauthorized access is detected:

1. Block the workload or revoke affected credentials.
2. Stop the run if continuing risks exposing or corrupting data.
3. Preserve audits, traces, and checkpoints required for investigation.
4. Identify affected sources, sinks, tenants, and checkpoints.
5. Rotate secrets/keys if exposure is suspected.
6. Inspect committed side effects and replay implications.
7. Restore from a verified checkpoint or source of truth.
8. Resume only after policies and identities are fixed.

Never delete logs or checkpoints immediately on incident discovery; preserve them under evidence retention policies with restricted access.

## 18. Dataflow Security Checklist

Before promoting a graph to production:

1. Are initiator and workload identities authenticated separately?
2. Do sources enforce least-privilege read access per resource/tenant?
3. Do processors call only allowlisted dependencies?
4. Do sinks enforce destination allowlists and narrow write scopes?
5. Are checkpoint read/write/list/delete/restore permissions separated?
6. Is security context propagated safely across async boundaries?
7. Is tenant enforced across sources, processors, caches, sinks, and checkpoints?
8. Are payloads treated as untrusted inputs?
9. Are secrets kept out of graph definitions, logs, and checkpoints?
10. Do credentials enforce rotation, expiry, and revocation?
11. Are sources, sinks, and checkpoints encrypted in transit and at rest?
12. Do checkpoints enforce integrity/authenticity, versioning, and atomic commits?
13. Do restores guard against replay/rollback?
14. Do audits record initiator, workload, resource, action, and decision?
15. Do retention and deletion cover checkpoints, replicas, and manifests?
16. Are deny paths and cross-tenant access tested?
17. Are workloads bounded on CPU, memory, connections, and storage to mitigate DoS?

## 19. Summary

Dataflow authorization must cover the entire path of data. Sources need permission to read only the proper resources; processors may call only in-scope dependencies; sinks may write only to permitted destinations; checkpoint stores require separate permissions for read, write, restore, and delete. Workload identities, tenant scopes, and policies must stay consistent across every async boundary.

Checkpoints are sensitive data: they may hold payloads, state, offsets, and enough information to replay execution. Protect checkpoints with tenant/graph/run namespacing, storage IAM, authenticated encryption, integrity checks, atomic commits, anti-rollback controls, and retention policies. Manage secrets outside graph definitions and scope them per dependency.

A secure graph proves that **every source, processor, sink, and checkpoint accesses only the exact data, tenant, and actions granted to the workload**. Test both allow and deny paths, and maintain audit logs sufficient for incident investigation.
