# Naming, Tagging, and Tracing Broker-Created Resources

A service broker does not merely create service instances in its own database. When provisioning PostgreSQL, Redis, object storage, or message queues, the broker also creates one or more resources in external infrastructure systems. Those resources need systematic names, ownership metadata, and clear links back to service instances, bindings, and operations in the Open Service Broker API (OSB API).

With `SPRING_CLOUD_SERVICE_BROKER`, proper naming and tagging help the broker locate resources after timeouts, avoid duplicates on retries, reclaim only resources it owns, and investigate incidents end-to-end from platform request to provider. Resource names help humans and infrastructure tools identify resources; tags/labels enable filtering and categorization; external resource IDs serve as provider-issued identifiers; and operation/correlation IDs tie events together across the entire lifecycle.

## 1. Why Does a Broker Need Naming Conventions and Ownership Metadata?

Suppose the platform requests provisioning service instance `instance-123`. The broker might create a database, an admin database user, a network endpoint, a backup policy, and a monitoring rule. If every provider call used random or unpatterned names, the broker would struggle to relocate those resources when:

- The provider created the resource, but the response timed out.
- A worker restarted before persisting the external resource ID.
- The platform retried the same provision request.
- The broker needs to update or deprovision the instance months later.
- Operators need to investigate orphaned resources or unexpected costs.
- A provider account is shared across multiple brokers, environments, or tenants.

A stable naming convention and ownership metadata allow the broker to query resources using persisted trails. However, names or tags neither replace database state nor serve as the sole authorization mechanism. The broker must still store external IDs, verify ownership, and check scope before updating or deleting.

## 2. Distinguishing Identifier Types

Within an OSB workflow, multiple identifiers appear together and are not interchangeable:

| Identifier | Created By | Role |
|---|---|---|
| `service_instance_id` | Platform | Identifies the service instance in the OSB API contract. |
| `binding_id` | Platform | Identifies a binding between an instance and a consumer. |
| `operation_id` | Broker | Tracks a single provision, update, bind, unbind, or deprovision operation. |
| `external_resource_id` | Provider | Key identifying the actual resource in the infrastructure system. |
| `resource_name` | Broker or provider | Human-readable name for operators and infrastructure tools. |
| `correlation_id` | Gateway, platform, or broker | Links logs/traces across a single exchange or workflow. |
| `provider_request_id` | Provider | Request ID returned by the provider to aid incident lookup. |

`service_instance_id` is a platform identifier; it is not necessarily a valid provider name. `external_resource_id` is a provider identifier; it may be a UUID or opaque string and should not be derived from a name. `resource_name` is merely a display or API-level name at the provider. The broker must store mappings among these values.

Example mapping record:

```json
{
  "service_instance_id": "instance-123",
  "service_id": "postgres-service-id",
  "plan_id": "postgres-standard-plan",
  "operation_id": "op-provision-456",
  "provider": "example-cloud",
  "provider_account_ref": "account-prod-a",
  "resource_type": "managed-database",
  "resource_name": "sb-prod-ap1-pg-a1b2c3d4",
  "external_resource_id": "db-8f7a21",
  "lifecycle_state": "AVAILABLE"
}
```

The account information in this example is an internal reference. Never store provider credentials or access tokens in mapping records.

## 3. Designing a Naming Convention

Resource names should be concise, stable, readable, and compliant with provider limits. A reference pattern:

```text
sb-{environment}-{region}-{service-code}-{instance-key}-{resource-kind}
```

Examples:

```text
sb-prod-ap1-pg-a1b2c3d4-database
sb-prod-ap1-pg-a1b2c3d4-network
sb-prod-ap1-pg-a1b2c3d4-backup
sb-dev-ap1-redis-71c93a20-cache
```

Meaning of components:

- `sb`: prefix identifying resources managed by the service broker.
- `environment`: environment such as `dev`, `staging`, `prod`.
- `region`: short region code per internal convention, e.g., `ap1`.
- `service-code`: stable service code such as `pg`, `redis`, `mq`.
- `instance-key`: shortened token or stable hash derived from the service instance ID.
- `resource-kind`: child resource kind, e.g., `database`, `network`, `backup`.

Not every component must fit into the name. If a provider restricts length, characters, or uniqueness scope, prioritize the management prefix, instance key, and resource kind; store the rest in tags/labels and the database. Never embed usernames, emails, internal application names, or sensitive tenant data in resource names.

### Recommended Naming Rules

1. **Deterministic:** the same instance and resource kind yield the same name across retries.
2. **Unique within provider scope:** prevent collisions across tenants, environments, or shared accounts.
3. **Stable:** does not change when a plan is renamed or its description is edited.
4. **Provider-compatible:** uses only characters, lengths, and patterns accepted by the provider.
5. **Free of secrets/PII:** names may appear in consoles, audits, and logs.
6. **Versioned when needed:** naming rule changes can be tracked via `naming_version` in metadata.

Never use `plan.name` as a required identifier component because plan names can change. Use a stably managed service code or controlled short ID instead.

## 4. Normalizing and Generating a Stable Instance Key

Platforms may issue `instance_id` values with characters or lengths unsuitable for providers. The broker should normalize inputs before constructing names. Do not arbitrarily truncate strings because two different IDs could collapse into the same name.

A common approach combines a readable prefix with a stable hash:

```text
{sanitized-prefix}-{short-hash(instance-id)}
```

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;

public final class ResourceNameFactory {

    public String instanceKey(String instanceId) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(instanceId.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest).substring(0, 12);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    public String normalizeToken(String value) {
        String normalized = value.toLowerCase(Locale.ROOT)
                .replaceAll("[^a-z0-9-]", "-")
                .replaceAll("-+", "-")
                .replaceAll("^-|-$", "");
        return normalized.isBlank() ? "x" : normalized;
    }

    public String databaseName(String environment, String region,
                               String serviceCode, String instanceId) {
        return "sb-" + normalizeToken(environment)
                + "-" + normalizeToken(region)
                + "-" + normalizeToken(serviceCode)
                + "-" + instanceKey(instanceId)
                + "-database";
    }
}
```

This is an illustrative example. In production implementations, bound the final concatenated length, validate provider character rules, handle existing name collisions, and size the hash length appropriately for the expected resource volume. Shortened hashes have non-zero collision probability; the database must still store mappings and provider uniqueness constraints must still be handled. Never hash secrets or sensitive data to build names.

If provider names must be globally unique across an account, you may need a region/account alias or another suffix. Never embed sensitive credentials or account numbers in names; use secret-free internal aliases.

## 5. Tags and Labels for Identifying Ownership

Tags/labels are metadata attached to provider resources. They help brokers or operators filter resources, group costs, look up resources by instance, and identify broker-managed resources.

A recommended tag set:

| Key | Example Value | Purpose |
|---|---|---|
| `managed-by` | `spring-cloud-service-broker` | Identifies the managing system. |
| `broker-instance-id` | `instance-123` | Links to the service instance. |
| `broker-operation-id` | `op-provision-456` | Traces the creating or modifying operation. |
| `broker-service-id` | `postgres-service-id` | Links to the catalog service. |
| `broker-plan-id` | `postgres-standard-plan` | Links to the selected plan. |
| `broker-environment` | `prod` | Distinguishes environments. |
| `broker-resource-kind` | `database` | Categorizes child resources. |
| `broker-schema-version` | `1` | Versions the metadata convention. |

Example provider API payload:

```json
{
  "name": "sb-prod-ap1-pg-a1b2c3d4-database",
  "engine": "postgresql",
  "tags": {
    "managed-by": "spring-cloud-service-broker",
    "broker-instance-id": "instance-123",
    "broker-operation-id": "op-provision-456",
    "broker-service-id": "postgres-service-id",
    "broker-plan-id": "postgres-standard-plan",
    "broker-environment": "prod",
    "broker-resource-kind": "database",
    "broker-schema-version": "1"
  }
}
```

Actual field names may be `tags`, `labels`, `metadata`, or a provider-specific structure. The broker adapter must translate the internal metadata model to the specific API. Never assume all providers support the same key set, data types, or tag count limits.

## 6. Labels, Annotations, and Tags Are Not Identical

Platforms have different metadata models:

| Platform | Common Mechanism | Notes |
|---|---|---|
| Cloud providers | Tags or resource labels | Have key/value, count, character, and scope limits; not all resources support tags identically. |
| Kubernetes | `metadata.labels` and `metadata.annotations` | Labels are for selectors/filters; annotations hold non-selector metadata. |
| Cloud Foundry | Context, service instance metadata, and broker-stored info | Not every provider resource is auto-tagged by Cloud Foundry; the broker must pass context into adapters when appropriate. |
| Self-managed systems | Metadata fields or ownership tables | Require clear schemas and update permissions. |

In Kubernetes, label values have stricter character and length rules than annotations. A long ID or one with special characters may fit in an annotation while being invalid in a label. Use short labels to select resources by `managed-by` or resource kind, and annotations to store full instance IDs, operation IDs, or longer tracing data.

Example Kubernetes metadata:

```yaml
metadata:
  name: sb-prod-pg-a1b2c3d4
  labels:
    app.kubernetes.io/managed-by: spring-cloud-service-broker
    broker.example.com/resource-kind: database
    broker.example.com/environment: prod
  annotations:
    broker.example.com/instance-id: instance-123
    broker.example.com/operation-id: op-provision-456
    broker.example.com/service-id: postgres-service-id
    broker.example.com/plan-id: postgres-standard-plan
```

The domain prefix in the example is an organizational placeholder. In shared clusters, choose a prefix controlled by your organization and avoid keys belonging to Kubernetes or other controllers.

## 7. Tags Are Not a Security Boundary

Ownership tags aid lookup and reconciliation, but they do not by themselves prove the broker is allowed to delete a resource. Anyone with tag-editing permissions could attach `managed-by=spring-cloud-service-broker` to a resource the broker does not own. Therefore, before updating or deleting, the broker must verify multiple factors:

- The external resource ID matches the persisted mapping record.
- The provider account/project/region matches the instance's scope.
- Ownership tags or labels match `broker-instance-id` and resource kind.
- Tenant context and service instance are verified.
- The resource has not had ownership transferred or been altered out-of-band.
- The provider API caller holds only necessary permissions in the corresponding account/project.

If an external ID does not exist in the database yet the provider finds a resource carrying the broker's tag, do not delete it automatically. Inspect owner, instance identity, operation state, and recovery rules first. A properly tagged resource might belong to another creation attempt or have been adopted by an operator.

## 8. Persisting External Resource Mappings in the Broker Database

The broker should maintain a dedicated table linking service instances to provider resources. One instance may create multiple resources, so do not store only a single external ID if the workload involves multiple components.

Conceptual schema example:

```sql
CREATE TABLE broker_external_resource (
    id BIGINT PRIMARY KEY,
    instance_id VARCHAR(255) NOT NULL,
    operation_id VARCHAR(255),
    provider_name VARCHAR(100) NOT NULL,
    provider_account_ref VARCHAR(255) NOT NULL,
    region VARCHAR(100),
    resource_type VARCHAR(100) NOT NULL,
    resource_name VARCHAR(255) NOT NULL,
    external_resource_id VARCHAR(512),
    ownership_tag_value VARCHAR(255) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_external_resource_instance
    ON broker_external_resource(instance_id);

CREATE UNIQUE INDEX uq_provider_external_resource
    ON broker_external_resource(
        provider_name, provider_account_ref, external_resource_id
    );
```

A production schema must account for `external_resource_id` possibly being unknown before the provider responds, and scope uniqueness by provider, account, and resource type if the provider defines narrower scopes. You can use an internal `resource_key` as the primary key and update the external ID once creation succeeds.

Mappings should store at minimum:

- Instance ID and service/plan IDs used.
- Provider name and account/project reference.
- Required region or scope.
- Resource type, resource name, and external resource ID.
- Applied ownership metadata.
- Operation ID that created or updated the resource.
- Lifecycle state and update timestamp.

Never store access keys, secret tokens, passwords, or private keys in mapping tables. Provider authentication data belongs in a secret manager or the platform's credential injection mechanism.

## 9. End-to-End Tracing from OSB Request to Provider

To investigate an operation, operators need to link events across:

```text
OSB request
  -> service_instance_id / binding_id
  -> broker operation_id
  -> outbox event_id
  -> provider request_id
  -> external_resource_id
  -> resource tags/labels
```

Each log event should contain the necessary safe identifiers, such as `operation_id`, `instance_id`, `resource_type`, and provider request ID. If the platform sends a correlation ID, the broker can propagate it through internal layers and pass it to the provider if the provider supports corresponding metadata.

Structured log example:

```json
{
  "event": "provider.resource.created",
  "operation_id": "op-provision-456",
  "instance_id": "instance-123",
  "service_id": "postgres-service-id",
  "plan_id": "postgres-standard-plan",
  "provider": "example-cloud",
  "resource_type": "managed-database",
  "external_resource_id": "db-8f7a21",
  "provider_request_id": "req-91b2",
  "result": "success"
}
```

Never log raw request bodies, `Authorization` headers, provider credentials, connection strings, or secrets. Correlation IDs aid log lookup, but should not serve as access tokens or idempotency keys if their semantics are unstable across retries.

## 10. Propagating Correlation Metadata in Spring

The application can normalize IDs into an internal context for consistent use by adapters and provider clients:

```java
public record ResourceOperationContext(
        String instanceId,
        String operationId,
        String serviceId,
        String planId,
        String correlationId,
        String environment
) {}
```

This context is constructed after the request has been authenticated and validated. Do not blindly forward every arbitrary client header to providers. Propagate only allowlisted correlation headers such as `X-Correlation-ID`, generating a new value if input is missing or invalid.

Example WebClient filter for a provider:

```java
ExchangeFilterFunction correlationFilter() {
    return (request, next) -> Mono.deferContextual(contextView -> {
        String correlationId = contextView.getOrDefault(
                "correlationId", "unavailable");

        ClientRequest enriched = ClientRequest.from(request)
                .header("X-Correlation-ID", correlationId)
                .build();

        return next.exchange(enriched);
    });
}
```

This illustrates Reactor Context propagation; ensure the correlation ID is placed into context at the proper request/worker boundary. For workers driven by message queues, serialize the correlation ID safely in job metadata because Reactor Context does not automatically cross process or queue boundaries.

## 11. Applying Tags in Provider Adapters

Business services should not know each cloud provider's proprietary tag format. Create a common metadata model and let each adapter convert it to its specific API.

```java
public record ResourceOwnershipMetadata(
        String managedBy,
        String instanceId,
        String operationId,
        String serviceId,
        String planId,
        String environment,
        String resourceKind,
        String schemaVersion
) {}
```

A factory can build metadata from the operation context:

```java
public final class OwnershipMetadataFactory {
    public ResourceOwnershipMetadata create(
            ResourceOperationContext context,
            String resourceKind
    ) {
        return new ResourceOwnershipMetadata(
                "spring-cloud-service-broker",
                context.instanceId(),
                context.operationId(),
                context.serviceId(),
                context.planId(),
                context.environment(),
                resourceKind,
                "1"
        );
    }
}
```

The adapter converts this record into `Map<String,String>` for tag-capable providers, or into Kubernetes labels/annotations. If a provider caps tag counts or value lengths, the adapter must check and select the priority field set; never silently drop `instance_id` or critical ownership markers.

## 12. Using Metadata During Retries and Reconciliation

If the broker times out after the provider creates a resource but before the external ID is saved, the broker can locate the resource using:

1. The provider idempotency key or submitted request ID.
2. Ownership tags `broker-instance-id` and `broker-operation-id`.
3. The deterministic resource name from the naming convention.
4. Provider account/project, region, and resource type.

Query results must be verified. If exactly one matching resource is found with matching tags/owner, the broker can adopt the external ID and continue the operation. If no resource is found, it can retry per idempotency policy. If multiple resources share the tag, never pick one randomly; move to a reconciliation or manual intervention state to prevent deleting the wrong resource.

A reconciliation job can compare:

- Desired state in the broker database.
- Stored external resource mappings and lifecycle state.
- Actual state returned by the provider.
- The resource's ownership metadata.

If an instance is `AVAILABLE` yet the provider resource no longer exists, the broker must apply recovery policy or mark an error. If an instance is `DEPROVISIONING` yet the provider resource still exists, the worker continues cleanup. Never delete a resource solely because its mapping is missing from the database; verify ownership and follow a dedicated orphan cleanup workflow.

## 13. Handling Name Changes and Naming Convention Versions

Resource names can outlive the code version that created them. If the broker changes its convention from `sb-prod-pg-{hash}` to `broker-prod-postgres-{hash}`, older instances retain their old names. Therefore:

- Store the actual resource name in the mapping record; never recompute old names from new code for updates or deletes.
- Store `naming_version` or `broker-schema-version` in metadata.
- Use the current convention when creating new resources.
- Use persisted external IDs and metadata when handling existing resources; do not force renames just because conventions changed.
- If a provider supports renaming, perform it via controlled migration and update mappings after confirmation.
- Never reuse an old name for a different instance if the provider retains old resources or tombstones.

Example record:

```json
{
  "resource_name": "sb-prod-ap1-pg-a1b2c3d4-database",
  "naming_version": 1,
  "external_resource_id": "db-8f7a21"
}
```

Changing a plan's display name or description should not alter resource names. If a new plan creates a different resource type, use an appropriate resource kind or naming version while maintaining the mapping to the same business instance/operation.

## 14. Safely Deleting Resources Based on Ownership

Deprovisioning is destructive. The broker must only delete a resource when certain it belongs to the instance being reclaimed.

Recommended procedure:

1. Read mappings by `instance_id` from the broker database.
2. Verify provider/account/region and external resource ID.
3. Query the provider to confirm the resource exists and inspect current ownership metadata.
4. Compare `managed-by`, instance ID, resource kind, and persisted owner fields.
5. Verify the resource is not shared or transferred to another owner.
6. Issue delete using the external resource ID, not just the name.
7. If the provider returns not found, verify the exact resource identity and mark the deletion goal achieved.
8. Persist operation results, tombstones, and audit events.

If tags were altered or mismatch, do not delete automatically. Move the resource to `OWNERSHIP_MISMATCH`/`RECONCILIATION_REQUIRED` and require appropriate handling. Never use broad admin privileges to delete every resource whose name starts with `sb-`.

## 15. Provider Limitations and Fallback Strategies

Not every provider supports tags on every resource type. Some resources only accept a few tags at creation, some prohibit metadata updates, some restrict keys/values, and some cannot be queried by tag.

| Limitation | Handling Strategy |
|---|---|
| No tag support | Rely on external ID and DB mapping; use deterministic names if provider permits. |
| Tags settable only at create | Include ownership metadata on the very first request. |
| Tag count limits | Prioritize `managed-by`, instance ID, operation ID, resource kind, and schema version. |
| Tag values too short | Store full IDs in DB; use short keys/hashes with explicit mappings. |
| Cannot query by tags | Look up by external ID/name or provider operation ID. |
| Resource names not unique per account | Add scope aliases or hash suffixes; handle collisions with unique constraints. |
| Metadata edited by operators | Detect mismatches without auto-deleting; require controlled reconciliation. |

If a provider lacks tag support, never pretend ownership was verified via metadata. Rely on durable mappings, external IDs, account scopes, and audits. If external IDs cannot be recovered after timeouts and the provider also lacks lookup by name/correlation, evaluate that risk before enabling automated provisioning.

## 16. Cloud Foundry and Kubernetes Integration

### Cloud Foundry

Cloud Foundry sends context such as organization and space in OSB requests depending on platform/version. The broker can use verified context to select provider accounts/projects or attach corresponding metadata to resources. Avoid putting raw organization/space names or user info directly into resource names if they may contain private data; use normalized identifiers or internal aliases.

The service instance display name in Cloud Foundry and the actual provider resource name are distinct concepts. The broker should preserve mappings across instance ID, context, resource name, and external ID. When users rename a service instance's display name, the broker should not automatically rename provider resources without an explicit requirement and dedicated migration flow.

### Kubernetes

When the broker creates resources in Kubernetes, use labels for selectors and managing resource sets, and annotations for storing full IDs and tracing details. Example:

```yaml
metadata:
  labels:
    app.kubernetes.io/managed-by: spring-cloud-service-broker
    broker.example.com/instance-key: a1b2c3d4
  annotations:
    broker.example.com/instance-id: instance-123
    broker.example.com/operation-id: op-provision-456
```

RBAC must restrict the broker to creating, reading, updating, and deleting only required resource types and namespaces. Labels do not replace Kubernetes authorization. Before deleting, the broker must verify namespace, resource kind, owner references, and metadata per policy. Never delete an object merely because its `managed-by` label matches without verifying the instance mapping.

## 17. Observability and Cost Reporting

Ownership metadata also aids resource tracking and cost attribution:

- Group costs by service, plan, environment, or broker instance if the provider supports cost allocation tags.
- Detect unmapped resources or deprovisioned resources that still exist.
- Track duration from operation start to provider creation/deletion completion.
- Correlate provider alerts with operation IDs and instance IDs.
- Count resources by type and lifecycle state.

Do not use instance IDs, binding IDs, or tenant IDs as unbounded metric labels because cardinality can explode. Use structured logs or traces for granular IDs; metrics should use bounded dimensions such as provider, resource type, operation type, environment, and result.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `broker_provider_operation_duration` | Provider call duration by operation/resource type. |
| `broker_external_resource_count` | Resource count by provider, resource type, and lifecycle state. |
| `broker_orphan_resource_detected_total` | Count of detected potentially orphaned resources. |
| `broker_ownership_mismatch_total` | Count of ownership metadata mismatches. |
| `broker_reconciliation_attempt_total` | Reconciliation attempt count by outcome. |

## 18. Implementation Checklist

- Naming conventions are deterministic, stable, and within provider limits.
- Resource names contain no secrets or PII.
- Plan display names are never used as long-term resource identifiers.
- Tags/labels include ownership markers, instance ID, resource kind, and schema version.
- Cloud provider tags are distinguished from Kubernetes labels/annotations.
- External resource IDs and actual resource names are stored in the mapping database.
- Correlation IDs, operation IDs, and provider request IDs are linked end-to-end.
- Provider adapters enforce tag limits and normalize metadata.
- Ownership tags are never treated as the sole authorization mechanism.
- Before update/delete, verify external ID, account scope, and ownership.
- Retries after timeouts use lookup/idempotency before creating new resources.
- Naming conventions are versioned and do not force unscheduled renames of existing resources.
- Safe reconciliation and orphan cleanup procedures exist.
- Logs/traces contain no credentials; metrics avoid high-cardinality IDs.
- Tests cover collisions, tag limits, metadata mismatches, retries, and deprovisioning.

Naming, tagging, and tracing are part of resource lifecycle design, not mere string formatting conventions. When a broker uses deterministic names, attaches provider-appropriate ownership metadata, persists external resource IDs, and connects OSB IDs with operation/correlation IDs, it can recover from timeouts, reconcile resources, reclaim within strict scope, and help operators investigate incidents without guessing from names or tags alone.
