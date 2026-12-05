# Kubeconfig and Context When Running Applications Outside the Cluster

When a Spring application runs inside Kubernetes, the Java client can usually use in-cluster configuration and the Pod's ServiceAccount. When running on a developer workstation, in CI, or in a job outside the cluster, the application no longer receives those defaults automatically. It needs to know which API server to call, which credentials to use, which CA to trust, and which namespace to target.

**Kubeconfig** is a configuration document defining clusters, users/credentials, and contexts. A **context** is a selection pairing a cluster, a user, and a default namespace. Understanding both concepts helps a Spring Cloud Kubernetes application call the right API server and avoid accidentally using production credentials.

This lesson belongs to the **Kubernetes API Connectivity** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module covers integrating Spring applications with Kubernetes via `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; this lesson focuses on scenarios where the Java client runs outside the cluster and needs to read Kubernetes configuration safely and verifiably.

## 1. What Does a Kubeconfig Contain?

A kubeconfig typically contains three groups of data:

| Group | Role | Example |
|---|---|---|
| `clusters` | API server address and CA/TLS details | `https://api.dev.example` |
| `users` | Credentials or credential retrieval mechanism | token, client certificate, exec plugin |
| `contexts` | Pairs a cluster, user, and namespace | `dev-catalog` |

Condensed example:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: shop-dev
    cluster:
      server: https://api.dev.example.invalid:6443
      certificate-authority-data: BASE64_CA_DATA
users:
  - name: catalog-reader
    user:
      token: REDACTED
contexts:
  - name: shop-dev-catalog
    context:
      cluster: shop-dev
      user: catalog-reader
      namespace: shop
current-context: shop-dev-catalog
```

A kubeconfig does not always contain a static token. Users may rely on client certificates, data encrypted by a credential manager, or an `exec` plugin returning short-lived credentials. The authentication method depends on the cluster and organization.

Do not commit real kubeconfigs to a repository, bake production tokens into images, or print the entire kubeconfig to logs. Even though `certificate-authority-data` is not a secret in the same sense as a token, the file as a whole often contains sensitive information about endpoints and identities.

## 2. Context Is a Deployment Selection, Not a New Cluster

A single file can contain multiple clusters and users:

```text
context shop-dev-catalog
  → cluster shop-dev
  → user catalog-reader
  → namespace shop

context shop-prod-readonly
  → cluster shop-prod
  → user audit-reader
  → namespace shop
```

A context allows tools and clients to select a configuration set. Switching contexts can change both the API server and the credentials. This is a major risk when operating from a machine connected to multiple environments.

Java applications should not silently depend on a developer machine's "current context" across every environment. Locally, a context can be used for convenience; in CI, specify the file or context explicitly via pipeline configuration. When building an administrative tool, log the selected cluster/namespace safely so operators recognize the target.

## 3. How Does Namespace in Context Work?

The namespace in a context generally acts as the default namespace for requests when the client does not specify one explicitly. It does not grant permissions and does not strictly restrict all client requests.

```text
context.namespace = shop
  → client calls a namespaced resource without passing a namespace
  → uses shop per client configuration
```

A user may still have permission to read another namespace if RBAC allows it. Conversely, setting `shop` in the context does not allow the client to read resources if the user lacks permissions.

To avoid confusion:

- treat the context namespace as a request default, not a security boundary;
- business adapters should explicitly specify the namespace from controlled configuration;
- never take a namespace from user input and pass it directly into administrative requests;
- verify the effective namespace during local, CI, and production tests.

If Spring Cloud Kubernetes is configured to read ConfigMaps in `shop`, a kubeconfig whose current context defaults to `default` may cause the client to read from the wrong place or receive `NotFound`. If the context points to production while resource names match development, the application may read valid data from the wrong cluster — an error far more dangerous than an obvious connection failure.

## 4. Out-of-Cluster Connection Flow

A Java client outside the cluster typically follows this flow:

```mermaid
flowchart LR
    A[Spring App Outside Cluster] --> K[Kubeconfig or Equivalent Config]
    K --> CT[Selected Context]
    CT --> EP[API Server Endpoint]
    CT --> CR[Credentials + CA/TLS]
    EP --> API[Kubernetes API Server]
    CR --> API
    API --> AUTH[Authentication]
    AUTH --> RBAC[RBAC]
    RBAC --> R[Resource or Error]
```

All five stages can fail:

1. The client cannot find the kubeconfig file.
2. The context does not exist or the wrong one is selected.
3. DNS, proxy, firewall, or route does not reach the API server.
4. TLS/CA or credentials are invalid.
5. The user is authenticated but lacks RBAC permissions.

A `Forbidden` error proves the request reached the API server and the identity was recognized well enough to evaluate permissions. It differs from DNS, TLS, or `Unauthorized` errors.

## 5. How Do Java Clients Locate Kubeconfig?

Fabric8 and the Kubernetes Java Client have different builders, configuration precedence orders, and API naming across versions. Therefore, do not assume two clients will select the same file or context simply because they run on the same machine.

A builder can typically support sources such as:

```text
1. Configuration passed explicitly in code or a bean
2. Flag/property specifying kubeconfig
3. Process environment variables
4. User's default kubeconfig
5. In-cluster config if running inside a Pod
```

The exact order must be verified for your client version. When integrating into Spring, make the configuration source explicit via application properties:

```yaml
kubernetes:
  client:
    kubeconfig: ${KUBECONFIG:}
    context: ${KUBE_CONTEXT:}
    namespace: ${KUBE_NAMESPACE:shop}
```

This is an illustrative application configuration, not mandatory property names for every starter. An adapter or auto-configuration must map these properties onto the right builder for the version in use. Do not invent a property and assume the library understands it automatically.

## 6. Separating Local, CI, and Production

A secure design does not reuse the same static credentials across all environments:

| Environment | Configuration Source | Identity to Use |
|---|---|---|
| Developer machine | Local kubeconfig or dedicated profile | Namespace-scoped dev user |
| CI | Pipeline secret store/identity | Service identity with only necessary test/deploy permissions |
| Out-of-cluster job | Temporary file or workload identity | Dedicated job identity |
| Pod inside cluster | In-cluster ServiceAccount | Workload's ServiceAccount |

CI should not read a developer's production kubeconfig stored in an artifact. If a pipeline interacts with multiple clusters, each job should receive only the credentials and context it needs, avoiding one large file filled with excess permissions.

A workflow could look like:

```text
pipeline secret store
  → generate temporary kubeconfig with least privilege
  → set designated context
  → run integration task
  → delete file and revoke/expire credentials
```

Do not print the contents of the temporary file to logs. If a pipeline fails, verify whether the logging system captures environment variables or command lines containing tokens.

## 7. Authentication and TLS

Out-of-cluster clients typically need TLS verification to the API server. Kubeconfig can provide the CA as a file path or `certificate-authority-data`. If the cluster uses client certificates, the user entry may contain `client-certificate` and `client-key`. If using tokens, the token may be static or issued temporarily via a plugin.

Common errors:

| Error | Cause to Investigate |
|---|---|
| Certificate signed by unknown authority | Client is not using the cluster's CA |
| Hostname verification failed | Endpoint in kubeconfig does not match the certificate |
| Unauthorized | Token/certificate expired or wrong user |
| Connection refused | API server is not listening on the endpoint/port or route is wrong |
| Timeout | Firewall, proxy, DNS, or overloaded API server |

Do not disable TLS checks "just to make it work." Skipping certificate verification allows credentials to be sent to a spoofed endpoint. If local testing requires a different CA, configure trust properly or use a valid test cluster.

HTTP/HTTPS proxies must also be checked. Some environments configure a proxy for the internet but not for internal API servers, or the proxy requires its own authentication. Determine whether the Java client uses proxy properties, JVM proxy settings, or custom transport configuration.

## 8. Out-of-Cluster RBAC Is Fundamentally No Different

Running outside the cluster does not grant a user more permissions. The API server still authenticates the identity and enforces RBAC.

Example Role to read ConfigMaps in the `shop` namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

For an out-of-cluster user/ServiceAccount, the RoleBinding points to the subject matching the cluster identity. Do not grant `cluster-admin` just because a local tool needs to read one ConfigMap.

A discovery client may need to read Services, Endpoints, or EndpointSlices. A configuration client may need to read ConfigMaps/Secrets. Permissions must mirror the actual features:

```text
Internal Service DNS       → does not necessarily need API RBAC
DiscoveryClient            → permission to read discovery resources
ConfigMap via API          → permission to read ConfigMaps
Secret via API             → permission to read specific Secrets
Watch                      → typically needs watch, sometimes list for resync
```

`list` and `watch` can expose more resources than `get` on a specific name. Grant them only when the client actually requires them.

## 9. Controlled Context Selection in Spring

If an application initializes its client from the current context without recording the choice, the same binary might read dev today and production tomorrow on a machine with a different kubeconfig. Make context selection an explicit input:

```java
@ConfigurationProperties(prefix = "kubernetes.client")
public class KubernetesClientProperties {
    private String kubeconfig;
    private String context;
    private String namespace;

    // getters/setters
}
```

The adapter building the client can:

1. accept the kubeconfig path from a controlled property;
2. select the context if the property has a value;
3. determine the default namespace;
4. log the selected context/cluster name safely;
5. avoid logging tokens, certificate keys, or the full configuration.

Pseudo-code example:

```java
Client build(KubernetesClientProperties properties) {
    ClientBuilder builder = new ClientBuilder()
            .fromKubeconfigFile(properties.getKubeconfig());

    if (properties.getContext() != null) {
        builder.withContext(properties.getContext());
    }

    return builder.build();
}
```

Exact class and method names depend on Fabric8 or the Kubernetes Java Client. The key idea is never letting an implicit current context decide the environment of a critical application.

## 10. Kubeconfig Merging and Multiple Files

Some environments merge multiple kubeconfigs via environment variables or tooling mechanisms. When merging, identical cluster/user/context names can overwrite one another or produce unpredictable results depending on file order.

Common risks:

- identically named contexts pointing to different clusters;
- identically named users carrying credentials for different environments;
- `current-context` from the last file altering the active selection;
- relative certificate paths resolved against a different kubeconfig file;
- files generated from secrets lacking read permissions or having incompatible line endings.

For CI, a dedicated kubeconfig file per job is usually easier to review than a multi-source merged configuration. If merging is unavoidable, verify the context name, endpoint, and namespace before launching the task.

## 11. Certificate Paths and Portability

Kubeconfig can reference certificate files by path instead of embedding base64 data:

```yaml
cluster:
  server: https://api.dev.example.invalid:6443
  certificate-authority: C:\secure\kubernetes\dev-ca.crt
```

An absolute path may work on the machine where the file was created but fail inside a container or CI agent. Relative paths also depend on the kubeconfig location and working directory. When packaging configuration for CI/jobs, prefer secret mounts or explicitly managed inline data, and verify file existence at runtime.

Do not copy private keys into container images. If a client certificate is required, mount it from a secret store or use temporary identities according to organizational policy.

## 12. Differences Between Out-of-Cluster and In-Cluster Execution

A Spring Cloud Kubernetes application can run in two modes:

```mermaid
flowchart TD
    A[Java application] --> B{Running inside cluster?}
    B -->|Yes| C[In-cluster config]
    C --> D[ServiceAccount + cluster CA]
    B -->|No| E[Kubeconfig/context]
    E --> F[Local/CI credentials + endpoint]
    D --> G[Kubernetes API]
    F --> G
```

Key differences:

| Aspect | In-Cluster | Out-of-Cluster |
|---|---|---|
| Endpoint | Usually provided from Pod environment | Kubeconfig or property |
| Identity | Pod's ServiceAccount | Kubeconfig user/certificate/plugin |
| Network | Pod network to API server | VPN, proxy, firewall, external route |
| Namespace | Can be inferred from mounted file/service account | Context or property |
| Failure modes | RBAC, cluster DNS, token mount | File, context, TLS, VPN, credentials |

Do not assume local configuration proves production will run. Test both modes if the same application supports both.

## 13. Connecting from a Spring Cloud Kubernetes Application

When using `DiscoveryClient` or configuration integration, identify whether the abstraction builds the client itself or consumes a pre-configured client bean. There are three patterns:

1. The starter automatically creates a client from in-cluster/kubeconfig.
2. The application provides a client bean and the starter uses it.
3. The application holds a client directly inside a custom adapter.

Do not configure the same property across multiple layers and guess which layer wins. When connecting from outside the cluster, map out:

```text
Spring property
  → auto-configuration/builder
  → kubeconfig path/context
  → API endpoint and identity
  → RBAC request
```

Property names, starters, and override capabilities depend on the Spring Boot / Spring Cloud / Spring Cloud Kubernetes release set. Check the dependencies and documentation for the exact versions in your project before deploying; do not copy property names across major versions.

## 14. Diagnosing in Order

When an out-of-cluster application cannot call the Kubernetes API, inspect from lowest layer to highest:

### Step 1: File and Context

Confirm the process sees the right kubeconfig path, the context exists, and the context points to the expected endpoint. Do not print tokens to check.

### Step 2: Endpoint and DNS

Check whether the API server hostname resolves from the machine or agent. The address might only be reachable over a VPN or private network.

### Step 3: TCP/TLS

Distinguish connection refused, timeout, and certificate errors. A TLS error cannot be fixed by increasing the request timeout.

### Step 4: Authentication

Have credentials expired? Can the exec plugin run on the agent? Does the certificate key exist with read permissions?

### Step 5: Authorization

If you receive `Forbidden`, inspect the resource, verb, namespace, and subject in the RoleBinding. Do not grant broad permissions just to test a hypothesis.

### Step 6: Application Mapping

Is the client reading the right ConfigMap/Service name, namespace, and API group? Are API results properly mapped into the Spring `Environment` or `DiscoveryClient`?

## 15. Error Matrix

| Symptom | Layer to Check | Resolution |
|---|---|---|
| Kubeconfig not found | File/path/process environment | Specify source explicitly, check file permissions |
| Context does not exist | Context name or merged files | Use a valid context, avoid implicit current-context |
| `no such host` | DNS/VPN/endpoint | Verify routes and API server hostname |
| `connection timed out` | Firewall/proxy/API server | Verify network path, do not raise timeouts indefinitely |
| `certificate verify failed` | CA/hostname/TLS | Use the right CA, keep TLS verification enabled |
| `Unauthorized` | Token/certificate/plugin | Refresh identity or fix exec environment |
| `Forbidden` | RBAC | Grant the right Role/RoleBinding/resource/verb |
| `NotFound` | Cluster/context/namespace/name | Confirm you are targeting the right environment |
| App reads successfully but gets wrong data | Wrong context or namespace | Safely log cluster/context/namespace names |
| CI behaves differently from local | Different credentials/network/plugin | Create a job-specific kubeconfig and test the runtime |

## 16. Security When Using Kubeconfig

A kubeconfig can carry very broad permissions. Apply these principles:

- use separate identities for each person, job, and environment;
- grant least-privilege namespace/resource permissions;
- prefer short-lived credentials or workload identity;
- protect files with OS permissions and secret stores;
- never commit, upload as artifacts, or paste kubeconfigs into issues/logs;
- rotate/revoke credentials when a device is lost or team membership changes;
- audit exec plugins before running them in untrusted CI;
- keep hostname verification and CA validation enabled;
- verify the context before operations that can modify resources.

In particular, a context named `prod` does not guarantee it actually points to production, and a context named `dev` does not guarantee read-only permissions. The endpoint, user, and RBAC are what must be verified.

## 17. Deployment Pattern for Out-of-Cluster Integration Tests

An integration test pipeline can use a temporary namespace:

```text
CI job
  → scoped test-reader/test-writer identity
  → temporary kubeconfig, test-namespace context
  → Java client
  → create/read resources in test namespace
  → cleanup or TTL
```

If tests only read ConfigMaps and Services, do not grant cluster-admin permissions. If tests must create resources, separate test identities from production deployment identities. When tests fail, artifacts should retain sanitized logs and safe context metadata, never tokens or private keys.

## 18. Checklist Before Running an Application Outside the Cluster

- [ ] Target API server, cluster, and namespace are clearly identified.
- [ ] Kubeconfig is retrieved from a secure source and not committed to the repository.
- [ ] Context is explicitly specified rather than relying on an arbitrary `current-context`.
- [ ] Credentials are valid in the actual local/CI runtime.
- [ ] CA and hostname verification are properly enabled.
- [ ] Proxy, VPN, firewall, and DNS have been verified.
- [ ] ServiceAccount/user has a minimal Role for ConfigMap, Secret, or discovery.
- [ ] Client reuses connections and has proper shutdown lifecycle handling.
- [ ] Timeouts and retries do not mask TLS, authentication, or RBAC errors.
- [ ] Logs include filtered cluster/context/namespace info without secrets.
- [ ] Tests cover wrong context, wrong namespace, Unauthorized, and Forbidden cases.
- [ ] Out-of-cluster and in-cluster modes are cleanly separated in configuration.

## 19. Conclusion

Kubeconfig supplies connection details, while a context selects a combination of cluster, user, and namespace. When a Spring application runs outside the cluster, failures anywhere from files, context, DNS, TLS, credentials, to RBAC can appear before business code executes.

Make context and namespace selection explicit, isolate credentials per environment, keep TLS validation intact, enforce least-privilege RBAC, and verify the network path of the actual runtime. With Spring Cloud Kubernetes, know which starter or adapter owns Java client creation so you do not create overlapping configuration or accidentally rely on a developer machine's current context.

A reliable out-of-cluster connection is one that can accurately answer three questions: which API server the application is calling, which identity it is using, and which resources that identity is allowed to read or modify. Once these three questions are under control, `DiscoveryClient`, ConfigMap, Secret, and Configuration Watcher have a safe foundation to operate on.
