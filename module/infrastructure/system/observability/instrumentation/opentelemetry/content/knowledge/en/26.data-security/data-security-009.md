# Isolating Data Across Environments, Teams, and Tenants

An OpenTelemetry system often collects telemetry from multiple environments, development teams, and tenants simultaneously. If this data shares a Collector or backend, you must ensure one tenant cannot view another tenant's traces, metrics, or logs; staging environments do not pollute production data; and each team's access permissions cover only its assigned scope.

Data isolation is not merely adding `tenant.id` or `deployment.environment.name` to Resource. These attributes help classify, query, and route data, yet by themselves they do not authenticate the sender and do not prevent backend users from querying out-of-scope data. A secure design must combine trusted identity, OTLP authentication, controlled routing, backend authorization, storage/retention policies, and cross-access testing.

## 1. Distinguish Environment, Team, and Tenant

These three organizational dimensions may intersect, but they are not synonymous:

- **Environment:** where workloads run, such as development, staging, or production.
- **Team:** the group responsible for operating one or more services, such as commerce-platform or payments.
- **Tenant:** an independent customer/organization sharing a SaaS platform or multi-tenant system.

A production service can serve multiple tenants; one tenant can send requests to multiple services; one team can own services across multiple environments.

| Dimension | Examples | Used For |
| --- | --- | --- |
| Environment | production, staging | Separating data by deployment lifecycle |
| Team | commerce, payments | Access permissions and operational ownership |
| Tenant | tenant-42, acme-org | Isolating customer/organization data |
| Service | order-service | Identifying the component emitting telemetry |
| Instance | pod-7f8c | Distinguishing replicas or runtime instances |

Do not merge all three dimensions into one combined label such as `scope=prod-commerce-acme`. Keeping each attribute separate keeps policies clear and avoids confusion when ownership or deployments change.

## 2. Metadata Helps Classify, Not Serve as a Security Boundary

Resource attributes like `service.name`, `deployment.environment.name`, `service.namespace`, and a tenant identifier help group telemetry. However, if a client can send any Resource value it chooses, it can spoof tenant or environment.

Example self-declared OTLP request:

~~~yaml
resource:
  attributes:
    - key: tenant.id
      value: tenant-a
    - key: deployment.environment.name
      value: production
~~~

These values are merely data asserted by the sender. If an untrusted client can send `tenant.id=tenant-a`, the Collector cannot treat that as proof the client belongs to `tenant-a`.

Rules:

- Authenticate clients using credentials/certificates or workload identity.
- Derive tenant/team/environment from a trusted identity source.
- Use only verified Resource attributes for routing or authorization.
- Never allow clients to select destination tenants solely via attributes.
- Validate and overwrite/delete untrusted metadata before sending to backends.

## 3. Define Isolation Boundaries Before Choosing a Topology

Before configuring the Collector, decide which data may be shared and which must be separated.

Several models:

| Model | Isolation Mechanism | When Appropriate |
| --- | --- | --- |
| Shared backend, tenant-aware authorization | Shared storage infrastructure, queries filtered by tenant | Backend supports strong tenant isolation and is testable |
| Separate project/namespace | Separate project, workspace, or namespace in the backend | Teams/environments need separate permissions and retention |
| Separate credentials/exporters | Each tenant or data group has its own destination and credential | Need separated write permissions or storage |
| Separate Collector gateway | Separate receivers, pipelines, and credentials per trust boundary | Tenants have distinct security or residency requirements |
| Dedicated stack | Dedicated Collector and backend | Tenants have strict isolation or special compliance needs |

No single topology fits every organization. Isolation level must be based on threat model, backend capabilities, tenant count, residency requirements, cost, and operational overhead.

## 4. Configuring Resource Identity for Java/Spring Boot

On the application side, set stable service identity and environment metadata. With the Java Agent, you can configure:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
~~~

These attributes describe the service and deployment. Tenant identity is generally not a service Resource attribute if a single service instance serves multiple different tenants. If tenant varies per request, place it into controlled span/log attributes or pipeline metadata as required by the backend; do not pin a single fixed tenant onto a Resource shared across all requests.

In Spring Boot, SDK configuration can use Resource builders and environment variables. Whether using the Java Agent or manual SDK, service name and environment must be managed by deployment configuration, not read from arbitrary request headers.

## 5. Tenant Identity Must Come from a Trusted Source

In a multi-tenant system, the tenant is typically determined after authenticating the user or service account. Never directly trust a header like `X-Tenant-ID` from the internet unless a gateway authenticates and binds it to the principal.

A safe flow is typically:

1. Gateway authenticates the token/client certificate.
2. Identity layer determines permitted tenants.
3. Gateway or application verifies the request's tenant scope.
4. Telemetry instrumentation records the verified tenant identifier if truly needed.
5. Collector receives telemetry over an authenticated connection.
6. Routing/backend authorization uses the trusted tenant context.

The tenant ID in telemetry should be a normalized internal identifier, not an email, username, or direct identifying data. Record tenant ID only if there is a clear operational need and the backend has an appropriate policy.

## 6. Never Let Clients Decide Tenant Routing

If the Collector routes telemetry by `tenant.id` while clients are free to declare that attribute, a client can send data into another tenant or spoof the source. This is a confused-deputy vulnerability: a component privileged to write to multiple destinations trusts metadata supplied by an untrusted caller.

To prevent this:

- Authenticate senders before accepting telemetry.
- Derive tenant identity from certificates, verified token claims, or gateway identity.
- Delete client-supplied tenant attributes if untrusted.
- Re-attach tenant identity from the authentication context.
- Route only after authentication and policy checks.
- Never use a bare attribute as an authorization mechanism.

If the Collector distribution cannot reliably attach authenticated identity into the pipeline, place a gateway/authentication layer in front of the Collector or deploy separate Collectors/backends per trust domain.

## 7. Separating Pipelines by Environment

Production and non-production environments typically require different retention, access controls, and destinations. You can deploy separate Collectors per environment:

~~~mermaid
flowchart TD
    A[Development workloads] --> B[Dev Collector]
    C[Staging workloads] --> D[Staging Collector]
    E[Production workloads] --> F[Production Collector]
    B --> G[Dev backend]
    D --> H[Staging backend]
    F --> I[Production backend]
~~~

This separation reduces the risk of staging accidentally sending into production and allows separate credentials/retention. The trade-off is operating more Collectors and backends.

If sharing a gateway, authenticate environment from deployment identity and route to the corresponding pipeline/exporter. Never let clients choose destinations by self-declaring `deployment.environment.name=production`.

## 8. Separating Data by Team

Team ownership can govern permissions for dashboards, alerts, logs, and traces. Metadata such as `team.name` or `service.namespace` aids searching and catalog management.

Example:

~~~bash
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.name=order-service,deployment.environment.name=production
~~~

A service may be owned by one primary team while having multiple contributors. Use a stable ownership identifier managed by the platform/deployment catalog; do not derive team from branch names or request parameters.

Team labels are also not a security boundary unless the backend enforces authorization. If team A can remove a filter or directly query the entire index, attaching `team.name=commerce` does not isolate data.

## 9. Backend Authorization Is a Mandatory Layer

After the Collector exports, the backend must enforce read and query permissions. Required capabilities include:

- Tenant/project/workspace isolation.
- RBAC by team and environment.
- Attribute-based access control if supported by the backend.
- Server-side query scoping, not just dashboard variables.
- Separate read and write credentials.
- Audit logs for queries and policy changes.
- Per-tenant retention and deletion.
- Restrictions on cross-tenant exports or shared links.

Dashboard filters are not security controls. Users can edit queries, call APIs directly, or switch datasources if the backend does not enforce permissions.

## 10. Collector Configuration: Delete Untrusted Metadata and Enrich After Authentication

The Collector can normalize metadata using processors. For example, the `resource` processor deletes client-asserted tenant attributes; then a trusted gateway or authentication-aware layer supplies verified values.

~~~yaml
processors:
  resource/remove-untrusted-tenant:
    attributes:
      - key: tenant.id
        action: delete
      - key: team.name
        action: delete
      - key: deployment.environment.name
        action: delete
~~~

This snippet illustrates only key deletion; it does not authenticate tenants or attach new trusted values. Never replace deleted keys with a hardcoded constant on a gateway shared by multiple tenants.

To enrich safely, you need a trusted identity source and a mechanism to inject authentication results into the right pipeline. Implementation depends on authentication extensions, gateways, service meshes, or cloud infrastructure. If identity binding cannot be guaranteed, separating endpoints/Collectors by tenant or trust domain is easier to verify.

## 11. Authentication and TLS at OTLP Ingress

The OTLP receiver must be protected when receiving data from multiple workloads or tenants. Common measures:

- TLS to protect data in transit.
- Mutual TLS to authenticate workloads via client certificates.
- Authentication extensions or reverse proxies verifying bearer tokens/service identities.
- Network policies restricting which workloads can connect.
- Separate endpoints per trust domain.
- Secret rotation and certificate rotation.
- Per-sender/tenant rate limits or quotas if supported by infrastructure.

TLS only encrypts and authenticates the endpoint per configuration; it does not authorize tenants by itself. mTLS identifies the client certificate, yet policy must still map certificate identity to a valid tenant/team/environment.

Never place API keys or bearer tokens in URL queries, Resource attributes, or span/log attributes.

## 12. Tenant-Based Routing After Authentication

Once tenant identity is authenticated, the Collector/gateway can route data to the appropriate exporter or backend. Conceptual example:

~~~mermaid
flowchart TD
    A[OTLP sender] --> B[Authenticated ingress]
    B --> C{Verified tenant identity}
    C -->|Tenant A| D[Pipeline A]
    C -->|Tenant B| E[Pipeline B]
    C -->|Unknown / denied| F[Reject or quarantine]
    D --> G[Backend A]
    E --> H[Backend B]
~~~

Routing can rely on authentication context, separate endpoints, or an attribute stamped by the gateway after authentication. Never rely on raw `tenant.id` from unverified payloads.

Some Collector components can route by Resource/record attributes, but access to authentication context and enforcement policies varies by distribution. Verify which data the actual component supports. If a routing policy sees only OTLP attributes, guarantee that callers cannot spoof those attributes.

## 13. Separating Exporter Credentials and Destinations

If tenants have separate backends/projects, each pipeline should use credentials authorized only to write to that specific tenant's destination.

Conceptual configuration structure:

~~~yaml
exporters:
  otlp/tenant_a:
    endpoint: tenant-a-backend:4317
    headers:
      authorization: ${env:TENANT_A_OTLP_TOKEN}
  otlp/tenant_b:
    endpoint: tenant-b-backend:4317
    headers:
      authorization: ${env:TENANT_B_OTLP_TOKEN}
~~~

This example illustrates two separate exporters. Environment substitution syntax and headers depend on Collector version/distribution; verify the schema. Credentials must come from a secret store, never committed to files. Each token should have write permission only for its matching project/tenant.

Separating credentials limits blast radius if one pipeline is misconfigured. However, if a single exporter can write to all tenants and routing is wrong, data can still be sent to the wrong place. Least privilege must apply at the destination as well.

## 14. Keeping Tenant Metadata Across Traces, Metrics, and Logs

If tenant context is needed for investigation, align representation across signals and control cardinality.

- Traces: verified tenant identifier can be recorded in span attributes if needed for request analysis.
- Logs: verified tenant identifier can be recorded in structured fields.
- Metrics: use tenant dimensions only when tenant count is bounded and backend capacity supports it; if tenant count is large, prefer aggregation or project separation.
- Resource: use tenant in Resource only if a process/instance truly belongs to a single dedicated tenant; never use Resource tenant for a multi-tenant process.

Do not use unverified tenant IDs to label telemetry. Do not put emails or personal names into tenant attributes. Use opaque identifiers and appropriate retention policies.

## 15. Cardinality and Multi-Tenant Metrics Cost

Every tenant dimension multiplies time series. With tens of thousands of tenants and many metrics, a tenant dimension can sharply inflate cardinality.

For example, a metric with dimensions `service.name`, `http.route`, `status_code`, and `tenant.id` scales potential series by the product of value counts across dimensions.

Options:

- Add tenant dimensions to metrics only for a small tenant set or well-defined use cases.
- Use aggregated metrics at service/team/environment level for overviews.
- Offload tenant-specific details to traces/logs or separate projects.
- Enforce cardinality limits at SDK/backend if supported.
- Monitor new time series count, active series, and dropped measurements in the backend.

Never sacrifice isolation to reduce cardinality; choose suitable storage and query architectures rather than merging tenant data that is not permitted to be shared.

## 16. Separating Retention and Data Residency

Environments and tenants may have differing storage requirements. Production traces may require longer retention than staging; a tenant may require data to stay in a specific geographic region.

Design must answer:

- Which region is data exported to?
- How can tenants choose or be bound to regions?
- Does retention differ across traces, metrics, and logs?
- When a tenant is deleted, under which policy is telemetry deleted?
- Do backups, snapshots, and archives share the same residency requirements?
- Who has permission to export data outside the workspace/project?

The Collector can route to different backends/regions, but cannot guarantee data residency if backends, backups, or vendor pipelines replicate data elsewhere. Verify the entire path and storage agreements.

## 17. Protecting Metadata Against Tampering or Spoofing

Attributes from applications can be altered by code, agent config, or caller input. Before using metadata to decide access rights:

- Identify which fields are platform-managed.
- Delete or overwrite untrusted fields from requests.
- Allow only workload identities to attach environment/team/service.
- Audit changes to identity mappings or routing policies.
- Test scenarios where clients send another tenant.
- Prevent free-form dashboard queries from bypassing server-side authorization.

Resource attributes such as `service.name` are usually set by deployment, yet if senders can push OTLP directly to a shared gateway, senders must still be authenticated. Never assume Resource is an authenticated identity source.

## 18. Testing Cross-Tenant Access Prevention

Tests must prove tenant A cannot read from or send telemetry into tenant B's scope.

A test suite should include:

1. Tenant A sends a trace with valid identity; confirm it appears only in project A.
2. Tenant A spoofs `tenant.id=B`; confirm the request is rejected or untrusted metadata is stripped.
3. Tenant A tries using tenant B's credentials; confirm authentication fails.
4. A team A user queries team B's traces/logs; confirm the backend denies access.
5. A staging workload tries sending to the production endpoint; confirm network/auth policies block it.
6. Confirm metrics, traces, and logs enforce the same isolation policy.
7. Test edited dashboard filters or direct API queries to verify authorization cannot be bypassed.
8. Verify exporter credentials can write only to their designated destination.
9. Verify audit logs record denied access attempts.
10. Test retention/deletion and confirm tenant data is handled properly.

Use fake tenant IDs and tokens in tests. Never use production secrets or real personal data to test leaks.

## 19. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Tenant A sees tenant B's traces | Backend query does not enforce tenant authorization | Enable server-side tenant isolation and test API directly |
| Tenant sends data into wrong project | Routing trusts raw tenant attribute | Attach identity after authentication or use separate endpoints |
| Staging appears in production | Client self-declares environment or shared endpoint lacks policy | Separate endpoints/credentials or authenticate workload environment |
| Team filter can be bypassed | Using only dashboard variables | Enforce RBAC/ABAC at the backend |
| Resource `service.name` spoofed | OTLP sender unauthenticated | Authenticate workloads and normalize Resource from trusted source |
| Metrics cardinality spikes sharply | Tenant dimension has too many values | Reduce dimensions, aggregate, or separate projects |
| Wrong tenant identity in logs | Application reads tenant from unverified header | Use identity context after authentication |
| Data stored in wrong region | Routing/backups/backends violate residency | Audit entire pipeline and storage locations |
| Single tenant credential writes everywhere | Overly broad token permissions | Enforce least privilege and separate exporter credentials |
| Collector deletes `tenant.id` yet still misroutes | Routing policy relies on another unauthenticated field | Review all fields participating in routing decisions |

## 20. Isolation Design Checklist

- [ ] Clearly distinguish environment, team, tenant, service, and instance.
- [ ] Define trust boundaries and required isolation level.
- [ ] Authenticate OTLP-sending workloads with appropriate TLS/mTLS/tokens.
- [ ] Do not trust tenant/team/environment merely because they appear in Resource.
- [ ] Derive tenant identity from an authenticated principal or gateway.
- [ ] Delete/overwrite untrusted client-supplied metadata before routing.
- [ ] Separate endpoints, Collector pipelines, or backends by trust domain when needed.
- [ ] Use least-privilege exporter credentials per destination.
- [ ] Enforce RBAC/ABAC and tenant authorization at the backend.
- [ ] Never rely on dashboard filters as a security boundary.
- [ ] Keep Resource service identity stable and consistent.
- [ ] Control tenant dimensions in metrics to prevent cardinality explosions.
- [ ] Define retention, deletion, and data residency per tenant/environment.
- [ ] Protect credentials, certificates, and secret rotation.
- [ ] Test spoofed tenants, cross-tenant queries, and environment boundaries.
- [ ] Verify traces, metrics, and logs all comply with the same policy.
- [ ] Audit changes to routing, access policies, and data queries.

Isolating telemetry across environments, teams, and tenants must be designed as an end-to-end security boundary from the JVM to the backend. Resource attributes assist classification and querying, yet identity must be authenticated before being used for routing or authorization. Combining appropriate endpoints/pipelines, least-privilege credentials, backend access control, retention/residency policies, and cross-access testing allows Java/Spring Boot systems to share observability infrastructure while keeping data strictly within scope.

## References

- [OpenTelemetry Resource specification](https://opentelemetry.io/docs/specs/otel/resource/)
- [OpenTelemetry Collector authentication and extensions](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector processors](https://opentelemetry.io/docs/collector/components/processor/)
- [OpenTelemetry Java Agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)