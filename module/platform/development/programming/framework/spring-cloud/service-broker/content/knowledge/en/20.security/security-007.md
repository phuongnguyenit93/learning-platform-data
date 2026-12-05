# Validating Originating Identity and Context Across the Trust Boundary

In the **SPRING_CLOUD_SERVICE_BROKER** module, the broker receives requests from the platform to provision service instances, update, create bindings, and deprovision resources. These requests can carry information about the user who initiated the operation and the platform environment where the resource is created. Two critical data sources are the **X-Broker-API-Originating-Identity** header and the **context** field in the request body.

These two pieces of data serve different purposes. Originating identity describes the user or actor who initiated the request as supplied by the platform. Context describes the deployment scope, such as organization, space, cluster, namespace, or tenant metadata. Both cross the boundary between the platform and the broker, so the broker must determine who sent them, how trustworthy the source is, how to validate their contents, and the scope in which they may be used.

The key principle is never to equate platform-forwarded identification details with HTTP connection authentication. The broker must still authenticate the platform client, verify resource permissions, and cross-check context against persisted ownership data. A header or JSON object does not by itself prove that the caller is authorized to access a service instance.

## 1. Two Types of Data and Two Different Questions

When receiving an OSB API request, the broker may receive:

- **Originating identity:** Who is the user or actor that initiated the action on the platform side?
- **Context:** Which organization, space, cluster, namespace, or platform scope is the request taking place in?

For example, a user in the `payments` organization requests provisioning a PostgreSQL instance for the `billing` application. Originating identity may indicate the user GUID or username forwarded by Cloud Foundry. Context may indicate the organization GUID and space GUID. The broker uses identity for actor auditing and user policies; it uses context for tenant scoping and resource routing.

| Criterion | Originating identity | Context |
|---|---|---|
| Location | HTTP header | Field in JSON request |
| Purpose | Identify the actor initiating the operation | Describe the platform environment/scope |
| Origin | Platform identity subsystem | Platform orchestration/context |
| Scope | User or actor | Organization, space, cluster, namespace, tenant metadata |
| Usage | Auditing, policy, actor mapping | Tenant scoping, routing, quota, ownership checks |
| Replaces authentication? | No | No |
| May be absent? | Yes, depending on platform and request | May be omitted or structured differently by platform |

Never derive the tenant ID from originating identity if it is a mutable user claim. Also never use context as sole proof that the caller owns the instance. The broker must link these values to the authenticated platform client and its internal resource registry.

## 2. Trust Boundary from Platform to Broker

A typical architecture:

~~~mermaid
flowchart LR
    U["User / Workload"] --> P["Platform"]
    P -->|"TLS + platform credentials"| B["Spring Cloud Service Broker"]
    B --> A["Authentication / Authorization"]
    A --> I["Identity parser"]
    A --> C["Context resolver"]
    I --> D["Actor policy + audit"]
    C --> E["Tenant / ownership policy"]
    D --> F["Lifecycle application service"]
    E --> F
    F --> R["Provider adapter"]
~~~

The broker must distinguish at least the following layers:

1. **Transport trust:** The TLS connection and the proxies/gateways permitted to sit in front of the broker.
2. **Platform authentication:** Verifying the platform client calling the broker.
3. **Originating identity:** Actor data forwarded by the platform in the header.
4. **Context validation:** Validating the structure and semantics of context.
5. **Resource authorization:** Verifying that the actor/platform is permitted to act on the right instance or binding.
6. **Provider credentials:** The technical identity the broker uses to call the cloud provider or Kubernetes API.

These layers must not be collapsed into one. For example, a platform client authenticating successfully does not mean the user in originating identity is allowed to delete every instance. Conversely, a valid originating identity does not replace platform client authentication.

## 3. Authenticating the Platform Client Before Trusting Forwarded Data

The OSB API is typically deployed behind a broker-client authentication mechanism, such as HTTP Basic Authentication over TLS or another authentication mechanism agreed between the platform and the broker. Spring Security can protect broker endpoints, validate platform credentials, and enforce request policies.

A safe processing flow:

1. Terminate TLS at the broker or a trusted ingress.
2. If behind a reverse proxy, accept forwarded headers only from explicitly configured trusted proxies.
3. Authenticate the platform client using the agreed credentials or mechanism.
4. Validate the OSB API version header.
5. Parse originating identity and context after establishing the request source.
6. Resolve tenant and resource ownership.
7. Check permissions for the specific operation.
8. Only then invoke the application service and provider adapter.

Never allow external clients to call the broker directly with an arbitrary originating identity header and treat it as an authenticated identity. If the architecture routes requests through multiple gateways, define which gateway is authorized to add or replace this header, and which ingress strips forged headers sent by clients.

Never write Basic Auth credentials, access tokens, or client secrets to logs. TLS protects data in transit; it does not replace application-layer authorization.

## 4. Format and Handling of X-Broker-API-Originating-Identity

The **X-Broker-API-Originating-Identity** header is used by the platform to forward information about the actor initiating the request. The OSB API format uses the platform name and a Base64-encoded JSON payload, typically shaped like:

~~~http
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoi...
~~~

The part before the separator indicates the platform; the part after is the Base64 representation of the JSON identity payload. The exact payload structure depends on the platform. For example, Cloud Foundry may forward a user GUID or identity claims supported by the platform.

Base64 is only an encoding—not encryption, a digital signature, or tamper-evident proof. If any client can send this header directly to the broker, it can fabricate the payload. The broker should treat the header as a platform assertion only when the request comes from an authenticated platform and network architecture ensures clients cannot spoof platform-trusted headers.

### 4.1. Controlled Decoding

When parsing the header, the broker should:

- Limit the total header length and decoded payload size.
- Verify the platform name is in the allowlist of supported adapters.
- Decode Base64 strictly per format; reject malformed payloads.
- Parse JSON with depth and size limits.
- Accept only required claims per platform adapter.
- Validate data types, formats, and length limits for each claim.
- Never execute contents or use claims directly as file paths, URLs, or commands.
- Never log the full payload if it contains PII or sensitive data.

If the header is absent, the broker needs an explicit policy: use the platform service identity for auditing, require the header for certain operations, or reject when the product requires a specific actor. Never guess the user from `parameters` or `context`.

### 4.2. Example Identity Payload

Illustrative decoded JSON payload:

~~~json
{
  "user_id": "user-8f2a",
  "username": "phuong",
  "email": "user@example.invalid"
}
~~~

These fields are examples, not a mandatory universal schema across all platforms. The broker must not assume every platform sends `username` or `email`. Use a platform adapter to map the payload into an internal model with optional fields and an explicit origin.

Example internal model:

~~~java
public record OriginatingActor(
    String platform,
    String subjectId,
    String username,
    String email,
    String identitySource
) {}
~~~

If email or username is absent, `subjectId` may still suffice for auditing. Avoid using email as a stable key when the platform provides an immutable subject identifier.

## 5. Context in OSB API Requests

Context is an object sent by the platform in a request to describe the environment to which a service instance or binding belongs. Depending on the platform, context may contain:

- Platform name or platform instance.
- Organization, space, or project identifiers.
- Cluster and namespace.
- Tenant or account reference.
- Application/workload metadata.
- Attributes used for routing or integration policies.

Example context from a Cloud Foundry integration:

~~~json
{
  "platform": "cloudfoundry",
  "organization_guid": "org-42",
  "space_guid": "space-payments"
}
~~~

Example context from a Kubernetes integration:

~~~json
{
  "platform": "kubernetes",
  "cluster": "prod-cluster-a",
  "namespace": "payments",
  "tenant_ref": "tenant-42"
}
~~~

These are example platform contexts; not every platform sends the same keys or structure. The broker should have dedicated adapters to parse context per platform, then map it to internal tenant and deployment models.

Context is not a place for passwords, access tokens, private keys, or provider credentials. If context contains unexpected sensitive data, the broker must reject or strip it per policy while avoiding logging raw bodies.

## 6. Context Is Not an Authorization Claim

A request may contain:

~~~json
{
  "context": {
    "platform": "kubernetes",
    "namespace": "payments",
    "tenant_ref": "tenant-42"
  }
}
~~~

These values help the broker determine the request scope, but they do not prove the caller has rights on `tenant-42`. A client could try altering `namespace` or `tenant_ref` to access another tenant's resources if the broker trusts the JSON directly.

The broker should perform these steps:

1. Authenticate the platform client.
2. Resolve the platform/cluster from known trust configuration, not solely from caller-supplied strings.
3. Map context into the tenant registry.
4. Load the instance or binding by ID.
5. Compare the persisted owner tenant with the tenant resolved from context.
6. Verify the actor/platform is authorized to perform the operation.
7. Reject if there is a mismatch or if context does not belong to the authenticated platform.

One critical rule: **resource ownership persisted inside the broker is the canonical source of truth for ownership**. Request context is corroborating evidence to verify current scope. Never change ownership merely because a new context contains a different tenant ID.

## 7. Persisting Context and Protecting Ownership Consistency

When provisioning succeeds, the broker should persist the necessary context snapshot alongside the service instance. When creating a binding, the broker may persist context or consumer identity associated with the binding. This data helps the broker verify subsequent requests, perform audits, and reconcile tenants.

An instance record may contain:

| Field | Purpose |
|---|---|
| **instance_id** | Service instance identifier from the platform |
| **tenant_id** | Resolved and verified internal tenant |
| **platform_type** | Platform adapter type |
| **platform_instance_id** | Trusted platform/cluster identifier |
| **organization_id / space_id** | Platform scope if applicable |
| **cluster_id / namespace** | Kubernetes scope if applicable |
| **context_snapshot** | Normalized context fields permitted for storage |
| **created_by_subject** | Actor subject ID if supplied by the platform |
| **created_at** | Creation timestamp |

There is no need to store the entire raw context if only a subset of fields is meaningful. Store the minimum necessary data under retention and access policies. If raw payloads must be kept for auditing or investigation, encrypt them, restrict access, and scrub unnecessary secrets/PII.

Tenant ownership must not change by overwriting context. If the product supports transferring instances between tenants, design a dedicated workflow with authorization, quota checks on both sides, auditing, and data migration.

## 8. Context Updates and allow_context_updates

Some OSB API versions support the **allow_context_updates** capability in the service definition so the broker can declare whether it accepts context updates during service instance update requests.

Advertise this capability only when the broker has clear semantics and the implementation genuinely handles context updates. When the capability is unsupported or `false`, the broker must not silently accept a new context and alter ownership or routing metadata.

When supported, distinguish carefully:

- Context omitted: retain the stored snapshot per policy.
- Context resent with equivalent values: produce no ownership change.
- Context with additional updatable metadata: merge per allowlist and audit.
- Context changing cluster/namespace or tenant scope: requires a dedicated policy; never allow by default.
- Context conflicting with stored owner or authenticated platform: reject.

Example update request:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "context": {
    "platform": "kubernetes",
    "cluster": "prod-cluster-a",
    "namespace": "payments"
  },
  "parameters": {
    "backup_enabled": true
  }
}
~~~

Context in an update must be compared against the stored snapshot. If only the namespace changes, the broker must determine whether that represents a metadata refresh, a workload placement change, or an ownership transfer request. Never apply a blanket JSON merge across all fields.

## 9. Distinguishing Context from bind_resource and parameters

An OSB request can contain several objects holding platform or caller data. The broker must understand each one's purpose:

| Field | Role | Example |
|---|---|---|
| **context** | Environment and scope supplied by the platform | organization, space, cluster, namespace |
| **bind_resource** | Consumer resource details needed for binding | app GUID, route, or workload reference |
| **parameters** | Service/binding configuration sent by the caller per schema | role, storage, backup |
| **X-Broker-API-Originating-Identity** | Actor forwarded by the platform in header | user subject, username |
| **service_id / plan_id** | Selected service offering and plan | PostgreSQL, standard |

Never take the app GUID in `bind_resource` as sole proof of user identity. Never treat `parameters.role` as an already-authorized permission. The broker must resolve the consumer and permission profile by policy, cross-checking context and the authenticated platform.

An example binding request:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-payments"
  },
  "bind_resource": {
    "app_guid": "app-billing"
  },
  "parameters": {
    "role": "read_write"
  }
}
~~~

The broker checks that the app belongs to a valid scope, the caller is allowed to bind, the role falls within the policy's allowed set, and the instance belongs to the right tenant. Never grant `read_write` solely because the request passed `role: read_write`.

## 10. Trust Boundaries Through Reverse Proxies and Gateways

Many brokers run behind an ingress, API gateway, or load balancer. Proxies can add headers like `X-Forwarded-For`, `X-Forwarded-Proto`, or forward originating identity. If the broker trusts every header from every source, an attacker can spoof IP addresses, schemes, or actors.

Key principles:

- Trust forwarded headers only from configured proxy IPs/networks or identities.
- The ingress must strip any client-supplied originating identity header before adding platform assertions.
- Never expose the broker directly to the Internet if it is intended only for platform traffic.
- Use network policies/firewalls or mTLS between the platform/ingress and broker where appropriate.
- Never use `X-Forwarded-For` as an actor identity.
- Define which proxy is responsible for overwriting headers and validate the proxy chain.
- Limit request sizes and header sizes.
- Record the connection source using ingress-verified metadata rather than trusting client-declared values.

If the broker uses Spring Boot forwarded-header support, configuration must match the proxy topology. Never enable trusting all forwarded headers in environments where clients can call the application directly.

## 11. Identity Propagation Downstream to Providers

The broker usually uses its own service account or cloud credentials to call providers. User identity from originating identity should not be passed straight through as a provider credential without a well-designed delegation mechanism.

Three common models:

| Model | How It Works | What Must Be Controlled |
|---|---|---|
| Broker service identity | The broker calls the provider using its own service account | The broker enforces authorization and actor auditing at the application layer |
| Delegated identity | The platform issues tokens exchangeable or delegatable per user | Audience, scope, expiration, and token exchange |
| Per-tenant provider identity | Each tenant has separate credentials/roles | Tenant mapping, secret rotation, and least privilege |

Never send the raw originating identity header to a provider as an access token. That header is identification metadata, not necessarily a token valid for authenticating to a provider. When delegated access is needed, use a provider-supported token exchange or federation mechanism and restrict audience/scope.

With Kubernetes, the broker can use a dedicated service account and namespace-scoped RBAC. With cloud providers, use workload identity or per-account/project roles. Never use an organization-wide admin credential if the broker only needs to create databases in one project.

## 12. Attack Types and Defenses

| Risk | How It Happens | Mitigation |
|---|---|---|
| Identity spoofing | Client sends a forged originating identity header | Authenticate the platform; ingress strips/overwrites headers |
| Tenant spoofing | Client modifies tenant or namespace in context | Resolve context via trusted platform registry and verify owner |
| Confused deputy | Broker uses broad provider permissions to execute a cross-tenant request | Authorize before calling provider, tenant-scoped adapters |
| Context injection | Context values are interpolated into SQL, commands, or paths | Validate, contextually encode, use typed APIs |
| SSRF/routing abuse | Context contains caller-controlled URLs/hosts | Never accept arbitrary URLs; allowlist endpoints/clusters |
| PII leakage | Logging full identity payloads/contexts | Data minimization, redaction, and access control |
| Header smuggling | Proxy and broker interpret headers differently | Normalize headers at ingress, reject duplicates/malformed |
| Replay | Valid request replayed in another scope | Idempotency, resource ownership, and authorization |
| Cross-tenant access | Guessable instance ID without tenant check | Verify ownership on every endpoint |
| Privilege escalation | Parameters or `bind_resource` request a high role | Server-side permission policies and least privilege |

Base64 does not protect integrity. TLS protects the transport channel, but if a proxy is misconfigured or clients can bypass the platform, headers can still be spoofed. Trust must rest on the entire request path, not just a payload format.

## 13. Designing Platform Adapters

To support Cloud Foundry, Kubernetes, and other platforms, avoid letting domain services depend directly on each platform's field names.

An adapter can provide capabilities such as:

- Parsing the originating identity header per platform.
- Parsing context according to the platform schema or contract.
- Identifying the trusted platform instance.
- Resolving the internal tenant.
- Normalizing the actor subject.
- Verifying ownership and scope.
- Producing sanitized audit metadata.

Illustrative internal interface:

~~~java
public interface PlatformTrustAdapter {
    boolean supports(String platformType);

    OriginatingActor resolveActor(String encodedIdentity);

    ResolvedPlatformContext resolveContext(
        Map<String, Object> context
    );

    AuthorizationScope resolveScope(
        OriginatingActor actor,
        ResolvedPlatformContext context
    );
}
~~~

A Cloud Foundry adapter can map organization GUID and space GUID. A Kubernetes adapter can map cluster and namespace per the broker's trust configuration. Both return a common internal model, keeping lifecycle services free of platform-specific branches.

Do not let adapters decide all business permissions on their own. Adapters verify and normalize the source; the authorization policy decides whether that actor may provision, update, bind, or deprovision the specific resource.

## 14. Mapping to Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides request models for OSB operations and can expose originating identity and context in ways that vary slightly by library version. At the integration layer, the broker should extract data from the parsed request model and translate it into a trusted internal request context.

Suggested architecture:

| Component | Responsibility |
|---|---|
| Spring Security filter chain | Authenticates the platform client |
| Trusted proxy configuration | Controls forwarded headers and connection origins |
| OSB request adapter | Receives request models and protocol headers |
| Originating identity parser | Decodes and validates actor assertions |
| Platform context adapter | Normalizes context per platform |
| Tenant resolver | Maps platform scope to an internal tenant |
| Authorization service | Verifies permissions on instances/bindings |
| Audit service | Logs actor, tenant, resource, and decision |
| Provider adapter | Calls infrastructure with scoped technical credentials |

Illustrative pseudocode:

~~~java
public ProvisionCommand toCommand(
        CreateServiceInstanceRequest request,
        AuthenticatedPlatform platform) {

    OriginatingActor actor =
        originatingIdentityResolver.resolve(
            request.getOriginatingIdentity(),
            platform
        );

    ResolvedPlatformContext context =
        platformContextResolver.resolve(
            request.getContext(),
            platform
        );

    TenantId tenantId = tenantResolver.requireTenant(context);

    authorization.requireCanProvision(
        platform,
        actor,
        tenantId,
        request.getServiceDefinitionId(),
        request.getPlanId()
    );

    return new ProvisionCommand(
        request.getServiceInstanceId(),
        tenantId,
        actor,
        context,
        request.getServiceDefinitionId(),
        request.getPlanId(),
        request.getParameters()
    );
}
~~~

This is pseudocode illustrating responsibilities, not asserting identical getters or request types across every Spring Cloud Open Service Broker version. Check the API models of the dependency in use. If originating identity is absent from the request model or exposed via another abstraction, retrieve it from the library's official extension point while keeping the same trust rules.

### 14.1. Do Not Place Authorization Only in Controllers

Any use case can be invoked from another handler, a worker, or an internal job. Therefore, authorization must be enforced inside the application service/domain policy using a trusted actor and normalized tenant scope.

Asynchronous workers must persist minimal actor/tenant context alongside the operation for auditing and required policy checks. Never serialize raw HTTP requests or access tokens onto queues. Workers should receive normalized commands and look up needed data from a secure store.

### 14.2. Recording Provenance in Audits

An audit event can include:

~~~json
{
  "event_type": "service_instance.provision",
  "actor_platform": "cloudfoundry",
  "actor_subject": "user-8f2a",
  "tenant_id": "tenant-42",
  "instance_id": "instance-7f3a",
  "decision": "ALLOW",
  "correlation_id": "req-991a",
  "timestamp": "2026-11-27T10:30:00Z"
}
~~~

Avoid putting email addresses, raw identity payloads, access tokens, or full contexts into audits unnecessarily. Audits should state who performed the action, on which resource, for which tenant, and with what decision. Audit read access must be restricted and governed by an appropriate retention policy.

## 15. Policies When Identity or Context Is Missing or Invalid

Not every platform sends the same data. The broker must classify each situation:

| Situation | Recommended Behavior |
|---|---|
| Valid originating identity | Normalize actor and use for auditing/policy |
| Missing originating identity | Use platform service identity or reject per product requirements |
| Malformed originating identity | Reject request per contract; never fall back to a guessed actor |
| Unsupported platform type | Reject or route via explicitly configured adapter |
| Valid context matching owner | Proceed with authorization |
| Context missing optional fields | Apply defined default policy |
| Context missing required tenant scope | Reject because ownership cannot be determined |
| Context mismatches owner tenant | Reject and log security audit event |
| Context has unknown fields | Ignore or reject per schema/compatibility policy; never use unknown fields for security decisions |
| Context changes during update | Process only per `allow_context_updates` and published policy |

Never fall back from an invalid context to a default tenant. Doing so could execute one tenant's request under another tenant's authority.

## 16. Testing the Trust Boundary

Tests must cover headers, context, proxies, and multi-layer authorization.

| Group | Case | Expected Result |
|---|---|---|
| Platform authentication | Wrong platform credentials | Request rejected before business side effects |
| Originating identity | Valid header from trusted platform | Actor normalized accurately |
| Spoofing | Client sends forged header through ingress | Ingress strips it or broker rejects |
| Base64 | Malformed payload | Not parsed or used for authorization |
| JSON payload | Oversized or abnormally deep payload | Safely bounded |
| Unknown platform | Platform type outside allowlist | Rejected per policy |
| Missing identity | Platform omits header | Applies defined policy, never guesses actor |
| Context ownership | Tenant context matches instance owner | Authorization proceeds |
| Tenant mismatch | Context points to a different owner tenant | Rejected, provider not called |
| Context injection | Namespace or URL contains malicious value | Produces no arbitrary paths/URLs/commands |
| Context update | Capability disallows changes | Rejects context changes |
| Cross-tenant ID | Caller guesses another tenant's instance ID | No resource access |
| Provider identity | Broker uses an under-privileged role | Provider call properly scoped |
| Audit | Request contains PII/secrets | Audit excludes sensitive data |
| Async worker | Worker runs after HTTP request ends | Uses safe actor/tenant snapshot, never expired tokens |

One vital integration test is sending a request with valid platform credentials but the wrong tenant context. The result must be rejected before the provider adapter is called. Another test sends a forged originating identity over a path bypassing the platform; the broker must not trust that payload.

## 17. Implementation Checklist

Before releasing identity and context integration, confirm:

- [ ] Platform clients are authenticated over TLS via the agreed credential mechanism.
- [ ] Originating identity is treated as a platform assertion, not a self-authenticating credential.
- [ ] Ingress strips or overwrites client-supplied originating identity headers.
- [ ] Headers are parsed strictly per format and platform adapter.
- [ ] Base64/JSON parsing enforces size, depth, and data-type limits.
- [ ] Context is validated against a platform-specific schema/allowlist.
- [ ] Tenants are resolved via registry and bound to the authenticated platform scope.
- [ ] The resource owner stored in the broker is the canonical source for authorization.
- [ ] Every instance and binding endpoint checks tenant ownership.
- [ ] Context is never used as a secret store or provider command.
- [ ] Context updates are accepted only when capability and policy permit.
- [ ] `bind_resource`, `parameters`, and originating identity are handled distinctly.
- [ ] Provider adapters use least-privilege service identities/delegation.
- [ ] Async workers receive only trusted commands and safe references.
- [ ] Audits record actor, tenant, resource, and decision without excess secrets/PII.
- [ ] Tests cover spoofing, malformed headers, tenant mismatches, cross-tenant access, and proxy trust.

Originating identity and context help the broker understand who initiated a request and which environment it belongs to. They become trustworthy only when received through an authenticated platform, parsed by controlled adapters, and cross-checked against persisted resource ownership. When Spring Cloud Service Broker separates authentication, identity resolution, context resolution, authorization, and provider identity into clear layers, the broker prevents identity spoofing, tenant confusion, and confused-deputy vulnerabilities in multi-platform environments.
