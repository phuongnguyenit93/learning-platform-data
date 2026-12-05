# Risks of exposing sensitive data in public metadata

In the **ServiceInstance and Ports** chapter of the **SPRING_CLOUD_KUBERNETES** module, metadata helps describe an instance for discovery and service-calling components. When placing labels, annotations, or custom attributes into metadata, you simultaneously decide what data gets forwarded to consumers of discovery information.

If metadata contains tokens, connection strings with passwords, customer data, or unnecessary infrastructure details, an observability utility can become a data leak vector. The risk grows when an application returns raw `ServiceInstance` objects over an API, logs the entire object, or ships metadata to monitoring systems with broad read access.

This lesson guides you in setting data boundaries, limiting what is exposed, using Secrets for their intended purpose, and verifying metadata filtering. Examples use dummy data; never use real secrets to test a leak path.

After this lesson, you will be able to:

- Distinguish discovery metadata from private application configuration data.
- Explain why Secret read permissions do not protect a value once it has been copied to a Service or logs.
- Identify metadata exposure paths outside the intended scope.
- Design allowlists covering both keys and values.
- Disable unnecessary metadata enrichment while preserving fields required for discovery.
- Plan checks and remediation steps when data has been exposed.

## 1. "Public" must be understood relative to who holds read access

In this lesson, metadata is **exposed** whenever a component makes it readable by another consumer. That does not automatically mean the data is on the public Internet.

A Service may only be readable inside the cluster, yet its data still reaches far more people and systems than the original application secret.

| Scope | Example Reader | Question to Answer |
| --- | --- | --- |
| Kubernetes API | ServiceAccount with Service read permission | Does reading the Service also reveal sensitive labels and annotations? |
| Internal discovery | Caller applications, DiscoveryServer | Do callers actually need those attributes? |
| Operations tools | Dashboards, diagnostic APIs, technical support | Who can view or export the data? |
| Observability storage | Centralized logs, tracing, error reports | Where is the data replicated and retained? |
| External APIs | Public API clients | Does the API contract genuinely need to expose instance structure? |

The fact that an endpoint is only open on an internal network does not automatically make everything inside it safe to expose. Compare who can read the data against who is authorized to use the original secret.

Conversely, not all metadata is sensitive. A value like `release-channel=stable` can be useful and safe to share within the system. Decisions should be based on purpose, audience, and level of detail rather than banning all metadata or assuming everything is harmless.

## 2. What does ServiceInstance contain and where can the data come from?

At the Spring Cloud interface level, `ServiceInstance` describes an instance with information such as:

```java
instance.getServiceId();
instance.getHost();
instance.getPort();
instance.isSecure();
instance.getMetadata();
```

`getMetadata()` returns a map of key–value pairs. Depending on the Spring Cloud Kubernetes implementation and configuration, this map may hold data derived or enriched from the Service, labels, annotations, ports, and related data.

Never treat that map as a process's private configuration store. Data added there can be observed by every consumer sharing the discovery stream.

Data categories must be distinguished:

| Category | Example | Appropriate Usage |
| --- | --- | --- |
| Instance location data | Host, port, service ID | Used within controlled service-calling flows. |
| Target-selection metadata | Release channel, standardized API version | Expose only if callers need it under a clear contract. |
| Internal configuration | Partner URLs, data cluster names | Classify before sharing; do not automatically treat as discovery metadata. |
| Secrets | Passwords, API tokens, private keys | Keep in a secret store and grant only to workloads that need them. |

Host and port outside the metadata map can still reveal infrastructure layout. Filtering `getMetadata()` cleanly does not mean returning the raw `ServiceInstance` object from a public API is safe.

Spring Cloud Kubernetes does not automatically turn every value inside a Secret into metadata. A leak path arises when people, deployment templates, application code, or an integration copies sensitive values into places with broader visibility.

## 3. Labels and annotations are not places to store secrets

Labels are used to organize, select, and link resources. Annotations hold supplementary metadata, usually with looser content rules. That difference in syntax and purpose does not create a security boundary for annotations.

The following example illustrates a flawed design. Values starting with `DEMO_ONLY` are dummy data:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: commerce
  labels:
    app: catalog
  annotations:
    integration.example.com/access-token: "DEMO_ONLY_NOT_A_REAL_TOKEN"
    integration.example.com/connection: "https://demo-user:DEMO_ONLY_PASSWORD@partner.example.invalid/api"
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Those two annotations travel with the Service object. Anyone granted full read access to that Service via the Kubernetes API can see them, even if they lack permission to read the application's Secrets.

If annotations are further copied into `ServiceInstance.getMetadata()`, exposure widens to applications or tools that are only meant to receive discovery data.

### 3.1. Standard RBAC does not hide an individual annotation

`get`, `list`, or `watch` permissions on Services apply at the resource level in RBAC. Do not assume someone can read `spec.ports` while being blocked from an annotation whose name contains `secret`.

An application-side discovery filter also does not alter granted Kubernetes API permissions. If a ServiceAccount still has permission to read a Service containing sensitive annotations, disabling annotation export into metadata only blocks one downstream channel; it does not remove the data from the Service.

### 3.2. Moving or renaming does not make data less sensitive

The following actions are not secret-protection measures:

- Moving a token from a label to an annotation.
- Renaming the key to `internal-token`, `private-value`, or an obscure name.
- Adding a prefix to the metadata key.
- Base64-encoding the value and continuing to publish it.
- Hiding the value only in the UI while the API response still includes it in full.

Base64 is a data encoding format, not encryption for keeping secrets. An encoded string remains usable credentials once decoded.

## 4. Types of data to exclude from shared metadata

A practical policy must cover both direct secrets and non-public operational details.

| Data Type | Example | Risk or Reason to Restrict |
| --- | --- | --- |
| Credentials | API tokens, bearer tokens, passwords, private keys | Readers can use them to access other systems. |
| Connection strings with credentials | JDBC URLs or URLs containing user/password | Looks like configuration yet embeds a secret. |
| Capability-bearing URLs | Signed URLs, queries containing tokens | Anyone holding the URL has access until expiry or revocation. |
| User data | Emails, phone numbers, customer identifiers | Spreads to parties that do not need that data. |
| Operational details | Internal cluster names, admin paths, detailed topology | Increases information exposure if unneeded by consumers. |
| Entire configuration blobs | JSON or YAML embedded in annotations | Easily accumulates secrets as configuration grows later. |

Do not scan only for key names containing `password` or `secret`. Generic keys like `url`, `config`, `context`, or `note` can still contain tokens. Conversely, a key name containing a sensitive word is not proof that the actual value is a secret. Combine design rules with appropriate content checks.

Even partially masked values require care. The last four characters of a token or a truncated identifier can still correlate data across systems. If that information is unneeded, omitting it altogether is simpler than inventing an unclear masking scheme.

## 5. Leak paths often begin with a convenience shortcut

### 5.1. Returning raw ServiceInstance through a diagnostic API

The snippet below is an example to avoid when the endpoint is broadly accessible without proper data design:

```java
@GetMapping("/debug/discovery/{serviceId}")
public List<ServiceInstance> instances(@PathVariable String serviceId) {
    return discoveryClient.getInstances(serviceId);
}
```

This endpoint is application-defined, not a default endpoint guaranteed to exist in every Spring Cloud Kubernetes app.

When the serializer converts the object to JSON, the response can include metadata and instance location properties. Having `debug` in the route path does not restrict who can read it. Authentication controls who can access it, yet the response content must still be minimized to what that caller's role requires.

### 5.2. Logging all metadata or traces

```java
// Do not use with unclassified metadata.
log.info("discovery metadata={}", instance.getMetadata());
```

Logs are routinely centralized, indexed, and shared across teams. A token written to logs can outlive the Pod that emitted it. Likewise, attaching all metadata to span attributes, metric labels, or error reports sends that data into additional systems.

High-cardinality values such as tokens, emails, or full URLs can also cause metric label cardinality explosions. Do not turn the entire metadata map into observability labels merely for convenient searching.

### 5.3. Deployment templates copying configuration in bulk

A template may accept a config map and dump all of it into annotations or metadata. Initially the map holds only `release-channel`; later someone adds credentials to the same data source and the template continues copying everything indiscriminately.

Avoid a "copy everything then mask a few keys" pattern. Maintain a separate data source or explicit mapping for the subset permitted to be shared.

### 5.4. Multiple intermediate layers holding copies

```text
Configuration source or deployment step
    -> label / annotation on Service
    -> metadata added by discovery
    -> DiscoveryServer or consuming application
    -> diagnostic API / logs / traces / dashboards
    -> caches, data exports, and storage systems
```

The actual number of layers depends on the architecture. Once data reaches the downstream layers, deleting an annotation at the start of the chain does not automatically purge existing copies or revoke credentials.

## 6. Limiting metadata right at the discovery source

With implementations supporting the corresponding metadata enrichment options, you can explicitly disable unneeded groups:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        metadata:
          add-labels: false
          add-annotations: false
          add-ports: false
```

This is an example for the `spring.cloud.kubernetes.discovery.metadata` property group. Check your project's implementation and dependency version before applying; do not assume every HTTP client model or version handles these options in the same component.

Understand the exact meaning:

| Option | Goal | What Must Not Be Assumed |
| --- | --- | --- |
| Disable adding labels | Reduce label data copied into the metadata map | Labels disappear from the Kubernetes resource. |
| Disable adding annotations | Reduce annotation data copied into the metadata map | Annotations containing secrets are now protected from anyone reading the Service. |
| Disable adding ports | Reduce the port info list added to metadata | The `ServiceInstance` primary port disappears or network ports are closed. |

These options do not automatically remove metadata added by custom code, do not guarantee the resulting map is free of all implementation-generated fields, and do not remove host/port from the instance's getters.

When using DiscoveryServer, identify which component actually constructs and returns metadata. Setting a property on the HTTP client application does not automatically filter data on the server.

Some metadata attributes may be used by callers or by the implementation itself for target, protocol, and port selection. Before changing settings, identify what must stay for internal routing and what only needs to be excluded from observation outputs. Do not clear or replace the shared instance map just to tidy up an API response.
