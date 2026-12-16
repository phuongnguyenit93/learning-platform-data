# Trust Boundaries of Data Sources, Configuration, and Extension Nodes

A dataflow network connects multiple sources, processors, plugins, and sinks. Each component may be developed by a different team, run with different permissions, and receive data from different trust domains. An external source may send invalid payloads; a configuration file may point to a dangerous endpoint; an extension node may read secrets or exhaust resources if the runtime grants excessive privileges.

Graph security does not lie solely in authenticating connections. You must identify the **trust boundary** wherever data, configuration, identity, or execution privileges cross from one domain to another. Every boundary needs rules for authentication, validation, privilege limits, and activity logging. Unverified data must be treated as untrusted, even after it has passed through an internal component.

This lesson belongs to the **Security and Resources** chapter of the **DATAFLOW_PROGRAMMING** module. It builds a threat model for dataflow; distinguishes the control plane from the data plane; protects sources, packets, and schemas; manages configuration, secrets, endpoints, and file paths; controls extension nodes and the plugin supply chain; isolates tenants; bounds resources; and enforces egress control, auditing, and recovery. Java 17 examples illustrate packet validation at ingress and extension registration via an allowlist with explicit contracts.

## 1. Trust Boundaries in a Dataflow Network

A trust boundary is a point where data or privileges cross into a domain with a different level of trust. Boundaries may exist:
- Between the organization's system and external sources.
- Between two tenants within the same runtime.
- Between the control plane that manages the graph and the data plane that processes packets.
- Between the runtime and third-party extension nodes.
- Between the application and a secret/configuration provider.
- Between processes in a cluster and services on another network.
- Between validated data and data that has only been parsed.

~~~mermaid
flowchart LR
    subgraph External["External domain"]
      S["External source"]
      C["Config / plugin package"]
    end
    subgraph Control["Control plane"]
      V["Identity + policy validation"]
      G["Approved graph configuration"]
      R["Extension registry"]
    end
    subgraph Data["Data plane"]
      I["Ingress boundary"]
      P["Processors"]
      Q[["Bounded connections"]]
      O["Output boundary"]
    end
    S --> I
    C --> V
    V --> G
    V --> R
    G --> P
    R --> P
    I --> Q --> P --> Q --> O
~~~

A packet passing through multiple components does not automatically become trustworthy. If a source sends a string containing an expression, file path, or SQL fragment, downstream components must still treat it as untrusted data until it is validated against a specific contract.

### 1.1. Assets to Protect

| Asset | Risk when exposed, modified, or exhausted |
| --- | --- |
| Packet/payload | Corrupt business data, injection, PII or secret exposure |
| Tenant identity | Cross-tenant data read/write |
| Graph topology | Node injection, route tampering, or connecting to unauthorized sinks |
| Configuration | Redirecting endpoints, enabling features, or granting unintended permissions |
| Credentials/secrets | Unauthorized access to brokers, databases, APIs, or cloud accounts |
| Extension package | Execution of unapproved code |
| Runtime resources | Exhaustion of CPU, heap, threads, sockets, disk, and queues |
| Audit/provenance | Inability to trace who changed the graph or processed packets |

### 1.2. Principals and Permissions

Identify the principals that can affect the graph:
- Runtime administrator operator.
- Graph author/editor.
- Source connector service account.
- Per-sink service account.
- Tenant or application owner.
- Extension publisher and extension runtime identity.
- Secret/configuration provider.
- Viewers of logs, traces, and provenance.

Each principal should only have the permissions needed for its role. Graph authors should not implicitly be allowed to read every secret; an extension processing orders should not implicitly be allowed to access the filesystem or call arbitrary endpoints.

### 1.3. Dataflow-Oriented Threat Model

At each boundary, ask:
1. Who controls the data or configuration crossing it?
2. Can identity be spoofed or metadata be tampered with?
3. Can it cause a parser, processor, or dependency to consume excessive resources?
4. Can it cause the runtime to call an unauthorized endpoint, file, or plugin?
5. If a component fails or is compromised, what is the blast radius?
6. Are logs/audit trails sufficient for detection and investigation?

The threat model should be updated whenever a new source, sink, connector, or extension is added.

## 2. Separating the Control Plane and Data Plane

The control plane manages topology and permissions:
- Creating, editing, publishing, and versioning graphs.
- Configuring connectors and extensions.
- Managing identities, policies, and secret references.
- Approving packages and deployments.
- Recording audit logs for changes.

The data plane processes packets:
- Receiving packets from configured sources.
- Checking envelopes and schemas.
- Running deployed components.
- Routing packets across connections.
- Emitting results to authorized sinks.

Do not allow packets in the data plane to modify the graph or permissions. For example, payload fields such as **nodeType**, **pluginClass**, or **targetUrl** must never be used directly to load classes, alter topology, or select arbitrary endpoints.

### 2.1. Graph Configuration Is Control-Plane Input

Graph configuration must be:
- Authenticated for the author and authorized on the project/tenant.
- Validated against its schema/version.
- Checked to ensure referenced edges, ports, and components exist.
- Checked against the capabilities of each connector/extension.
- Approved when changes affect egress or secrets.
- Versioned and audited.

An approved graph still needs runtime policy enforcement. Never assume that a configuration valid at publish time remains safe if secrets, DNS, endpoints, or runtime permissions change later.

### 2.2. Do Not Use Packet Data as Execution Configuration

Avoid patterns such as:
- Taking a class name from a packet and invoking reflection/classloaders.
- Using a packet field as an arbitrary URL for an HTTP connector.
- Interpolating packet data into shell commands.
- Evaluating arbitrary expressions or scripts from payloads.
- Allowing a packet to select a secret reference accessible to the runtime.
- Allowing a packet to modify retry counts, queue capacity, or worker counts.

If business logic requires data-driven routing, use a router with configured rules and an allowlist of destinations. Data may only select from a controlled set of choices.

## 3. Protecting Data Source Boundaries

A source may be an API, message broker, file, database, device, webhook, or stream from another system. Each source needs its own identity and contract.

### 3.1. Source Authentication and Transport Protection

Depending on the environment, use:
- TLS for transport.
- Mutual TLS when bidirectional authentication between services is required.
- OAuth2/client credentials or workload identity for APIs.
- Broker ACLs and topic/queue permissions.
- Dedicated database accounts, with read-only permissions if the source is read-only.
- Credential rotation and expiration.
- Network policies restricting which sources can connect.

Do not treat an IP address or topic name as sufficient proof of identity. Transport authentication must bind to a specific principal and resource permissions.

### 3.2. Verifying Tenant from Authenticated Identity

Tenant IDs in payloads or headers can be spoofed. The runtime should obtain the tenant identity from the verified authentication context, then verify that it matches the authorized route/connector.

Do not use a self-declared `tenantId` from a packet directly to select a database schema, credential, or output destination. If a payload carries a tenant field, treat it as data to cross-check, not as an authentication source.

### 3.3. Validate the Envelope Before Deep Parsing

An ingress boundary should check:
- Maximum packet and header size.
- Content type and encoding.
- Whether the schema ID/version is in the supported list.
- Format of event ID, correlation ID, and partition key.
- Whether the tenant/principal is permitted to send to the connector.
- Whether timestamps fall within a reasonable range.
- Compression ratio and decompressed size.
- Number of elements in a batch.
- Duplicate/replay policy.

Size limits must be enforced before or during decompression to prevent decompression bombs. Do not check size only after materializing the entire payload onto the heap.

### 3.4. Schema Validation and Safe Parsing

Prefer schema-based formats such as JSON with schema validation, Avro, or Protocol Buffers backed by versioned contracts. Parsers still need limits on:
- Nesting depth.
- Field/element count.
- String length.
- Numeric ranges.
- Unknown field policy.
- Total bytes and allocations.

Avoid Java native object deserialization for untrusted data. If complex formats must be supported, use parsers with type allowlists and resource limits; do not enable arbitrary polymorphic type resolution from payloads.

### 3.5. Data Validation Differs from Authentication

A payload matching a schema does not prove the source is authorized to send it. Conversely, an authenticated source can still send invalid business data.

Both layers are needed:
- Authentication/authorization determines who is allowed to send what.
- Validation determines whether a packet satisfies the contract and business rules.

### 3.6. Provenance and Replay Protection

Retain the metadata necessary for traceability:
- Source connector ID.
- Authenticated principal.
- Tenant/project ID.
- Event ID and correlation ID.
- Schema version.
- Receive timestamp.
- Source offset/partition or file reference.
- Graph version and component version.

For events with side effects, use an event ID/idempotency key and an offset/commit policy to handle replays. Do not trust self-declared timestamps or source identities in the payload unless signed/verified.

## 4. Injection and Untrusted Data in Processors

Packets are often used in queries, templates, paths, expressions, or commands. These are prime locations for injection vulnerabilities.

### 4.1. SQL and Query Injection

Use parameterized queries/prepared statements. Do not concatenate SQL strings from packet data:

~~~java
// Unsafe: packet data becomes part of the SQL syntax.
String sql = "SELECT * FROM orders WHERE id = '" + orderId + "'";
~~~

Use parameter binding:

~~~java
PreparedStatement statement = connection.prepareStatement(
    "SELECT * FROM orders WHERE id = ?"
);
statement.setString(1, orderId);
~~~

Parameter binding protects values. If table names, column names, or sort directions must be chosen dynamically, select those identifiers from an allowlist because most drivers cannot bind identifiers as parameter values.

### 4.2. Command and Expression Injection

Do not pass packet data into shell commands or expression evaluators. If invoking a process is necessary:
- Use non-shell process APIs whenever possible.
- Pass arguments as separate array/list elements.
- Allowlist executables and options.
- Never allow packets to control the executable path.
- Set timeouts, output limits, and process resource limits.

Expression engines must restrict allowed functions, namespaces, execution time, and object access. Never expose the runtime context or secret provider to untrusted expressions.

### 4.3. Path Traversal

If a packet contains a filename:
- Accept only identifiers or relative paths defined by contract.
- Normalize the path.
- Resolve it under a configured root directory.
- Verify that the resolved path still resides within the root.
- Do not follow symlinks outside the root unless explicitly allowed by policy.
- Never use a filename from a packet as an absolute path.

Simple string prefix checks are insufficient against path traversal or symlinks. You must check the normalized/resolved path according to filesystem semantics.

### 4.4. Template and Log Injection

Escape data according to the output context when rendering HTML, SQL, shell commands, or templates. For logs:
- Strip or encode unwanted newlines and control characters.
- Limit field lengths.
- Never log tokens, passwords, private keys, or sensitive payloads.
- Use structured logging to separate fields from message text.

## 5. Configuration as a Trust Boundary

Configuration controls endpoints, credential references, file paths, retries, queue sizes, worker counts, and extension permissions. A config file can be syntactically valid yet still dangerous with respect to privileges or resources.

### 5.1. Provenance and Permissions to Modify Config

Know the answers to:
- Who creates and who approves config?
- Which tenant/project does the config belong to?
- Where is it stored and who has read/write access?
- Is there versioning and audit history?
- Does the runtime load config from files, databases, environment variables, or a remote provider?
- How do you roll back when a new configuration causes an incident?

Production configuration should pass through a controlled review/publish workflow. Never let a packet or a user who only has permission to submit data alter worker counts, endpoints, or secret references.

### 5.2. Strict Parsing and Schema Validation

A config loader should:
- Identify the schema/version.
- Reject unknown fields when they could alter security behavior.
- Validate required fields and types.
- Validate numeric ranges.
- Limit list/map sizes and nesting depth.
- Reject duplicate keys if the parser would otherwise allow ambiguity.
- Avoid automatically casting strings into expressions/code.
- Use safe defaults and deny-by-default semantics.

If two configuration layers have precedence, document the merge order explicitly. A field silently overridden by an environment or tenant config can change an endpoint or permission from the reviewed version.

### 5.3. URL Validation and SSRF

HTTP connectors often read URLs from configuration. If a graph author can specify an arbitrary URL, the runtime could be abused to access:
- Loopback or private networks.
- Cloud metadata endpoints.
- Control-plane/admin endpoints.
- Internal services not intended for the tenant.
- External endpoints not authorized to receive data.

Countermeasures:
- Allow only required schemes, typically HTTPS.
- Allowlist hostnames/domains per connector or tenant.
- Reject user-info, fragments, and non-policy ports.
- Inspect DNS resolution and target IPs, including private, loopback, link-local, and metadata ranges.
- Re-validate after redirects or disable automatic redirects.
- Enforce outbound firewall/proxy policies at the network layer.
- Limit response size and timeouts.
- Do not rely solely on a hostname allowlist, because DNS rebinding and redirects can alter the actual destination.

### 5.4. Validating File Paths and Storage Destinations

For file-reading/writing connectors:
- Configure a root directory per tenant/service.
- Reject absolute paths unless explicitly required.
- Normalize and resolve paths.
- Verify the final path remains inside the root.
- Define symlink, overwrite, and atomic write behavior.
- Limit file size, file count, and total disk usage.
- Run with a service identity that holds least-privilege permissions on only the required directories.

### 5.5. Resource Configuration Limits

Never accept unbounded values for:
- Queue capacity.
- Batch size.
- Worker/thread count.
- Max in-flight requests.
- Retry count and retry delay.
- Timeouts.
- Buffer bytes.
- Window/state retention.
- Fan-out destinations.
- File size and spool quota.

Validate against global, tenant, and component limits. A type-valid configuration could still request 1 million workers or a multi-terabyte queue.

## 6. Secret and Credential Management

Secrets include passwords, API keys, tokens, private keys, database URLs containing credentials, and certificate private material.

### 6.1. Do Not Store Secrets Directly in Graph Definitions

A graph should hold scoped references, such as:
- A platform-issued secret ID.
- Namespace/tenant.
- Version or rotation alias.
- Permission scope required by the connector.

The runtime resolves references via a secret manager or workload identity. Viewers of the graph see only the reference, never the secret value.

### 6.2. Least Privilege for Connectors

Each source/sink should use a distinct identity:
- A source only has permission to consume its required topic or read its required table.
- A sink only has permission to write to its approved destination.
- An extension receives only specific capabilities/credentials.
- Never share a single admin credential across all nodes.

Credentials must not be passed in packets or written to exceptions/logs.

### 6.3. Rotation and Revocation

Design so that:
- Credentials have expiration times.
- Secret versions are updated in a controlled manner.
- Connectors reload credentials without exposing values.
- Revoked tokens stop being used promptly.
- Audit logs record who changed a secret reference and when.
- Old credentials are revoked after a reasonable overlap period.

Do not record secret values in audit logs. Log the secret ID/version and the principal performing the operation.

## 7. Trust Boundaries of Extension Nodes

An extension node, plugin, or custom processor may run code supplied by another team or vendor. It can read packets, produce outputs, make network calls, hold state, or consume resources. Therefore, an extension must be treated as a separate principal.

### 7.1. Extension Supply Chain

Before deploying an extension:
- Pull packages only from approved registries/repositories.
- Pin versions and checksums/digests.
- Verify publisher signatures where available.
- Scan dependencies and vulnerabilities.
- Generate an SBOM.
- Review permissions and network behavior.
- Scan artifacts in the build pipeline.
- Retain artifact and build process provenance.
- Maintain a package revocation/rollback procedure.

Never download JARs/packages from arbitrary URLs supplied by packets or runtime graphs. Never use `latest` in production without pinning the artifact digest.

### 7.2. Extension Type Allowlist

Graphs may only reference registered extension IDs. The runtime maps each ID to an approved factory. Do not take a class name from configuration or packets and call `Class.forName()` arbitrarily.

The registry should validate:
- Extension ID and version.
- Config schema.
- Input/output port contracts.
- Required capabilities.
- Resource profile.
- Tenant eligibility.
- Runtime compatibility.

### 7.3. Capability-Based Permissions

Instead of passing a full-privilege runtime context, grant narrow capabilities:
- Read a specific secret reference.
- Send to an allowlisted endpoint.
- Read a specific storage prefix.
- Emit to a declared output port.
- Write metrics/logs under a scoped namespace.
- Consume a specific resource budget.

If an extension does not need a capability, do not grant it. A pure transform node likely needs no network, filesystem, or secret access.

### 7.4. Process Isolation

If an extension is not fully trusted, run it in a separate process/container with:
- A non-root user.
- A read-only filesystem where possible.
- No mounted host credentials/sockets.
- CPU, memory, PID, and file descriptor limits.
- Network egress allowlist.
- Timeouts and cancellation.
- An IPC contract with schemas and size limits.
- Bounded in-flight requests.
- Restart policies and health checks.

Namespace-isolating classloaders help manage dependencies, but they are not a complete security sandbox. The Java Security Manager has been deprecated for removal since JDK 17; do not rely on it as an isolation boundary for untrusted plugin code. Use process/container/OS isolation and network policies.

### 7.5. Extension Lifecycle and Cleanup

An extension must:
- Initialize resources within its granted scope.
- Stop accepting packets on shutdown.
- Drain or cancel within a deadline.
- Close resources owned by the extension.
- Never close shared resources lent by the runtime.
- Leave no background threads/tasks running after the graph stops.
- Not retain references to packets/tenant data longer than necessary.

The runtime should detect extensions that fail to stop on time and enforce a termination policy.

## 8. Multi-Tenancy and Data Isolation

When multiple tenants share a runtime, tenant boundaries must be preserved across the entire graph.

### 8.1. Tenant Context Must Not Be Arbitrarily Mutable

Tenant identity should be derived from the authenticated principal and bound to the execution context. Components must never switch tenants merely by modifying a packet field.

Every output must inherit the verified tenant context or be created through an explicitly policy-approved cross-tenant operation.

### 8.2. Partition and Storage Isolation

Enforce controls on:
- Per-tenant topic/queue ACLs.
- Database row-level/schema isolation.
- Object storage prefix/bucket policies.
- Cache keys that include the tenant scope.
- State stores partitioned by tenant.
- DLQ and replay authorization.
- Per-tenant metrics/log access.

Do not rely on key naming conventions like `tenantA:order1` as a substitute for authorization.

### 8.3. Cross-Tenant Flows

If a graph must transfer data between tenants:
- Declare the source tenant and destination tenant.
- Require a dedicated policy.
- Verify data classification and purpose.
- Audit every route.
- Maintain traceability and lineage.
- Restrict which fields may be shared.

Cross-tenant transfer must be an explicitly granted capability, not an accidental side effect of a join or router.

## 9. Protecting Resources Against Malicious Packets and Extensions

Dataflow security includes availability. A source or node can exhaust heap, CPU, threads, sockets, disk, or connection pools even without reading confidential data.

### 9.1. Layered Resource Budgets

| Resource | Recommended limits |
| --- | --- |
| Payload | Max bytes, nesting depth, batch count |
| Queue | Capacity by item count and bytes |
| CPU | Processing deadline, worker quota |
| Thread | Bounded executor, thread quota |
| Memory | Heap/container limit, state budget |
| Network | Egress allowlist, bandwidth/in-flight limit |
| Connection | Pool size, acquisition timeout |
| Disk | Spool quota, file size, retention |
| Retry | Max attempts, backoff, retry budget |
| Fan-out | Max destinations/output count |
| State/window | Max keys, TTL, retention, and snapshot size |

### 9.2. Queues and Backpressure

Use bounded queues. When full, define an explicit policy:
- Block/suspend the source if possible.
- Reject early and return an overload status.
- Spill to durable storage with a quota.
- Drop only when the contract permits data loss.

Never use unbounded queues to absorb overload. Bound queues by bytes when packet sizes vary.

### 9.3. CPU and Execution Deadlines

An extension may enter an infinite loop or spend excessive time on pathological regex/inputs. Enforce:
- Operation deadlines.
- Cancellation tokens.
- Process/container CPU quotas.
- Max input complexity.
- Bounded concurrency.
- Circuit breakers for dependencies.
- Retry attempt limits.

A caller-side timeout does not automatically stop executing code. For untrusted plugins, process isolation lets you terminate the worker process when the deadline is exceeded.

### 9.4. Retry Storms

Retries can amplify load when a dependency is failing. Use:
- Retries only for transient errors.
- Exponential backoff with jitter.
- Max attempts/deadlines.
- Per-tenant/per-dependency retry budgets.
- Circuit breakers.
- DLQ/quarantine for permanent errors.

Do not retry schema-invalid packets or authorization failures as if they were transient errors.

### 9.5. Cardinality and State Growth

Packets can introduce unbounded new keys. Aggregations, joins, and windows must limit:
- Distinct key count.
- State bytes.
- Window retention.
- Idle state TTL.
- Pending join count.
- Checkpoint size.
- Per-tenant state quota.

Do not use untrusted packet fields as high-cardinality metric labels.

## 10. Egress and Destination Control

Every connector can open outbound connections. Egress is a critical boundary because a graph can become a pivot into internal infrastructure if nodes are allowed to call arbitrary URLs.

Enforce:
- Deny-by-default for outbound destinations.
- Per-connector host/service/port allowlists.
- Network segmentation.
- Egress proxies/firewalls.
- DNS/IP validation.
- Blocking metadata endpoints and loopback/private ranges unless explicitly exempted.
- Redirect and response size limits.
- TLS certificate validation.
- Never disabling hostname verification.
- Auditing destinations and bytes sent/received.

In multi-tenant graphs, allowlists should bind to tenant/project and node capabilities. One tenant must not be able to use another tenant's connector to exfiltrate data.

## 11. Logging, Auditing, and Incident Response

### 11.1. Security Events to Audit

Record:
- Who created, edited, published, or rolled back a graph.
- Who changed connector/secret references.
- Which extensions were installed, upgraded, or revoked.
- Which source principal sent packets.
- Authorization failures and schema violations.
- Denied egress destinations.
- Quota exceeded, reject/drop, and circuit breaker events.
- Tenant boundary violations.
- Admin access and policy changes.

Audit logs should include timestamp, principal, tenant/project, action, resource ID, result, and correlation ID. Never log secret values or full sensitive payloads.

### 11.2. Safe Packet Traceability

Use trace/event IDs and graph versions to correlate steps. Redact or tokenize PII before logging. Restrict trace/log read permissions by tenant and sensitivity classification.

If packets are routed to a DLQ, the DLQ needs:
- Dedicated ACLs.
- Retention limits.
- Encryption at rest.
- Auditing on read/replay.
- Redaction/deletion workflows.
- Payload and storage quotas.

### 11.3. Responding to a Compromised Extension or Credential

Prepare the capability to:
1. Disable an extension ID/version.
2. Revoke a credential or secret version.
3. Stop a graph or isolate a tenant.
4. Block an egress destination.
5. Preserve audit/trace records needed for investigation.
6. Replay data after remediation if durability permits.
7. Rotate potentially affected credentials.
8. Publish a reviewed graph version.

Incident response requires clear owners and execution permissions before an incident occurs.

## 12. Java 17: Ingress Packet Validation and Extension Registry

The following example illustrates two principles:
- Tenant identity comes from the authenticated context, never trusting the tenant field inside the packet.
- The runtime instantiates only extensions whose factories are in an allowlist; config keys are checked before the factory receives them.

~~~java
import java.net.URI;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SecureDataflowBoundary {
    private SecureDataflowBoundary() {}

    public record SourcePacket(
        String claimedTenant,
        String eventId,
        String schemaVersion,
        byte[] payload
    ) {
        public SourcePacket {
            Objects.requireNonNull(eventId, "eventId is required");
            Objects.requireNonNull(schemaVersion, "schemaVersion is required");
            Objects.requireNonNull(payload, "payload is required");
            if (eventId.isBlank() || schemaVersion.isBlank()) {
                throw new IllegalArgumentException(
                    "eventId and schemaVersion must not be blank"
                );
            }
            payload = payload.clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }

        public int payloadSize() {
            return payload.length;
        }
    }

    public record AuthenticatedIdentity(
        String principal,
        String tenantId
    ) {
        public AuthenticatedIdentity {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(tenantId);
            if (principal.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                    "principal and tenantId must not be blank"
                );
            }
        }
    }

    public static final class IngressPolicy {
        private final int maxPayloadBytes;
        private final Set<String> allowedSchemas;

        public IngressPolicy(int maxPayloadBytes, Set<String> allowedSchemas) {
            if (maxPayloadBytes < 1) {
                throw new IllegalArgumentException("maxPayloadBytes must be positive");
            }
            this.maxPayloadBytes = maxPayloadBytes;
            this.allowedSchemas = Set.copyOf(allowedSchemas);
        }

        public SourcePacket accept(
                SourcePacket packet,
                AuthenticatedIdentity identity) {
            Objects.requireNonNull(packet);
            Objects.requireNonNull(identity);

            if (packet.payloadSize() > maxPayloadBytes) {
                throw new SecurityException("payload exceeds ingress limit");
            }
            if (!allowedSchemas.contains(packet.schemaVersion())) {
                throw new SecurityException("schema version is not allowed");
            }
            if (!identity.tenantId().equals(packet.claimedTenant())) {
                throw new SecurityException("tenant claim does not match identity");
            }

            // Downstream execution context must use identity.tenantId(),
            // never the packet's claimedTenant field.
            return packet;
        }
    }

    public interface DataflowNode {
        Object process(Object input);
    }

    public interface NodeFactory {
        Set<String> allowedConfigKeys();

        DataflowNode create(Map<String, String> config);
    }

    public record NodeSpec(String extensionId, Map<String, String> config) {
        public NodeSpec {
            Objects.requireNonNull(extensionId);
            if (extensionId.isBlank()) {
                throw new IllegalArgumentException("extensionId must not be blank");
            }
            config = Map.copyOf(config);
        }
    }

    public static final class NodeRegistry {
        private final Map<String, NodeFactory> approvedFactories;

        public NodeRegistry(Map<String, NodeFactory> approvedFactories) {
            this.approvedFactories = Map.copyOf(approvedFactories);
        }

        public DataflowNode create(NodeSpec spec) {
            NodeFactory factory = approvedFactories.get(spec.extensionId());
            if (factory == null) {
                throw new SecurityException("extension is not approved");
            }

            Set<String> allowed = factory.allowedConfigKeys();
            if (!allowed.containsAll(spec.config().keySet())) {
                throw new SecurityException("unknown extension config key");
            }

            return factory.create(spec.config());
        }
    }

    public static URI validateHttpsEndpoint(
            String configuredUrl,
            Set<String> allowedHosts) {
        URI uri = URI.create(configuredUrl);
        String host = uri.getHost();
        boolean hostAllowed = host != null && allowedHosts.stream()
            .anyMatch(candidate -> candidate.equalsIgnoreCase(host));

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || host == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null
                || !hostAllowed
                || (uri.getPort() != -1 && uri.getPort() != 443)) {
            throw new SecurityException("endpoint is not allowed");
        }

        // DNS/IP resolution and redirect checks must also be enforced
        // by the egress layer; hostname validation alone is insufficient.
        return uri;
    }
}
~~~

### 12.1. Reading the Ingress Example

`SourcePacket` clones the byte array in both constructor and accessor so callers cannot mutate the payload after packet construction. `IngressPolicy` checks size and schema version. The tenant claim inside the packet is verified against the authenticated identity.

In a real runtime, downstream contexts must receive the tenant ID from `AuthenticatedIdentity`. Never use `claimedTenant` as the source of authorization. This example checks size after the packet object already holds the payload byte array; production connectors must enforce byte limits while reading the stream before allocating the full payload.

### 12.2. Reading the Extension Registry

`NodeRegistry` accepts only factories provided from an approved catalog. `NodeSpec` holds a logical extension ID, not a class name or JAR URL. The registry rejects unregistered IDs and config keys outside the allowlist.

This example is not a sandbox. Factories and extensions still run inside the current process and share its privileges. Untrusted extensions require process/container isolation, narrow capabilities, and the resource/network policies described earlier.

### 12.3. Endpoint Validation Alone Is Not Enough Against SSRF

`validateHttpsEndpoint` in the example allows only HTTPS, allowlisted hostnames, and the default port or 443; it rejects user-info and fragments. It does not perform DNS resolution, inspect destination IPs, or control redirects. Production systems must enforce egress policies at the network/proxy layer, apply appropriate host/service/port policies, and validate the actual destination after DNS resolution and redirects.

## 13. Trust Boundary Review Checklist

**Sources and packets**
1. Does each source have its own authentication and authorization?
2. Is tenant identity taken from the authenticated context?
3. Are payload size, batch size, nesting, and decompressed size bounded?
4. Are schemas/versions allowlisted and validated?
5. Do parsers avoid untrusted native deserialization?
6. Are event identity, provenance, and replay policies explicit?

**Configuration and secrets**
7. Does configuration have owners, versions, approvals, and audit trails?
8. Are unknown fields and numeric ranges validated?
9. Do URLs have egress allowlists and SSRF protection?
10. Do file paths enforce root restrictions and symlink policies?
11. Are secrets referenced only through a secret provider?
12. Do credentials have scopes, expiry, rotation, and revocation?

**Extensions and runtime**
13. Do extension packages have pinned digests, provenance, and review?
14. Does the runtime load only approved extension IDs?
15. Do capabilities follow least privilege?
16. Do untrusted extensions have process/container isolation?
17. Do CPU, memory, threads, network, disk, and timeouts have quotas?
18. Do extensions implement cleanup, cancellation, and shutdown deadlines?

**Tenants, operations, and audit**
19. Is tenant context preserved across every edge?
20. Do cross-tenant flows have dedicated policies and auditing?
21. Do queues, retries, fan-out, and state have resource budgets?
22. Do logs/traces/DLQs have redaction, ACLs, and retention?
23. Can extensions be disabled, secrets revoked, and egress blocked during an incident?

## 14. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Trusting tenant ID from payload | Cross-tenant access | Use authenticated identity |
| Treating schema-valid payloads as trusted | Sources can send unauthorized data | Separate authentication and validation |
| Letting packets select classes/plugins | Arbitrary code loading | Control-plane registry allowlist |
| Granting extensions full runtime context | Secret exposure and out-of-scope system access | Capability-based APIs |
| Relying solely on classloaders for sandboxing | Plugins retain process privileges | Process/container/OS isolation |
| Storing passwords in graph config | Secrets exposed via UI, exports, or audits | Secret references and secret manager |
| Graph-selected URLs without egress policy | SSRF against internal services | Allowlist + DNS/IP/redirect checks + firewall |
| Checking paths with simple string prefixes | Path traversal or symlink escape | Normalize/resolve and check root containment |
| Unbounded queues/retries | DoS and resource exhaustion | Quotas, bounded queues, retry budgets |
| Logging full packets | PII/token exposure and storage cost | Redaction, sampling, and ACLs |
| Not pinning extension versions | Supply-chain drift | Digests, signatures, and SBOMs |
| Sharing one credential across all nodes | Large blast radius on compromise | Separate identities, least privilege |

## 15. Practice Exercises

**Exercise 1 — Tenant identity.**

A packet contains `tenantId=tenant-A`, while the authentication token belongs to `tenant-B`. How should the runtime handle it?

*Hint:* Reject or quarantine according to policy; never use the packet's tenant claim to grant permissions.

**Exercise 2 — Control plane and data plane.**

A packet contains the field `pluginClass=com.example.CustomNode`. Should this field be used to instantiate a node?

*Hint:* No. Graph deployments may only reference extension IDs approved by the control plane.

**Exercise 3 — Payload limits.**

A connector receives a 2 MB gzip payload that decompresses to 5 GB. Is checking only the compressed size sufficient?

*Hint:* No. You must limit decompressed bytes, compression ratio, and streaming parser allocations.

**Exercise 4 — SSRF.**

An HTTP node allows HTTPS URLs to any hostname. Why is this still risky?

*Hint:* A hostname can resolve to private/metadata IPs or redirect to internal endpoints; DNS/IP validation and egress enforcement are required.

**Exercise 5 — Secret scope.**

Two sinks use two different databases. Should both receive the same admin credential?

*Hint:* No. Use separate identities with least privilege on each respective database.

**Exercise 6 — Extension isolation.**

A plugin is loaded only via a dedicated classloader. Does that prevent it from reading files or opening sockets accessible to the process?

*Hint:* No. Classloaders are not security sandboxes; use process/container and OS/network controls for untrusted code.

**Exercise 7 — Resource exhaustion.**

A packet requests fan-out to 100,000 destinations. Which limits need to be enforced?

*Hint:* Max fan-out, output count, queue bytes, in-flight work, deadlines, and per-destination authorization.

**Exercise 8 — Incident response.**

A new extension version starts sending data to an endpoint outside the allowlist. What are the first containment actions?

*Hint:* Block egress, disable the extension/version, stop or isolate the graph, preserve audit evidence, and rotate potentially exposed credentials.

## Conclusion

Dataflow trust boundaries arise at sources, packets, configuration, secrets, extensions, and links across tenants or systems. Separating the control plane from the data plane, authenticating principals, validating payloads and configurations against contracts, and restricting privileges at each boundary prevent untrusted data from becoming execution instructions.

Extensions must be vetted through a supply chain, granted least-privilege capabilities, and isolated in processes/containers when not fully trusted. Queues, CPU, memory, network, disk, retries, and state all require quotas. Combining egress policies, secret rotation, auditing, provenance, and incident response procedures allows a graph to both protect data and maintain availability when a source or node misbehaves.
