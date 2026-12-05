# Configuring the Client from Environment, Config Files, and Pod Information

## 1. What Information Does the Client Need?

A Kubernetes client cannot call the API server using just a namespace name. It needs to assemble several pieces of configuration:

- API server address and connection port.
- Authentication mechanism, typically a token or credentials from kubeconfig.
- CA or trust configuration to verify the TLS server.
- Default namespace when the library needs a namespaced scope.
- Timeout, proxy, retry, and watch policies.
- How to reload tokens or certificates when they are rotated.

In a Spring Cloud Kubernetes application, these pieces are typically collected by the Java client and auto-configuration layer from one of three sources:

1. **Kubeconfig or external configuration files**, usually used when running locally or outside the cluster.
2. **Environment variables and application properties**, used to pass endpoints, namespaces, or client options.
3. **Information provisioned inside the Pod**, including API server address, CA, ServiceAccount token, and current namespace.

High-level flow:

```text
Spring Cloud Kubernetes
        |
        v
Kubernetes client configuration
        |
        +-- properties/environment
        +-- kubeconfig
        '-- in-cluster service account
        |
        v
API server over TLS
```

The goal is not to force every environment to use the exact same file. The goal is to define allowed configuration sources, understand the precedence order of the library in use, and protect authentication data.

## 2. Running Outside the Cluster: Kubeconfig and Properties

When running the application on a developer machine, a local container, or a CI runner, the process typically lacks a Pod ServiceAccount volume. The client can use a user-specified kubeconfig or the kubeconfig in the default location used by Kubernetes tooling.

A kubeconfig typically describes:

- One or more clusters with a server URL and CA.
- Users or credentials for authentication.
- Contexts binding cluster, user, and namespace.
- The current context.

High-level structure:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: dev-cluster
    cluster:
      server: https://api.dev.example
      certificate-authority-data: <base64-ca>
contexts:
  - name: dev-context
    context:
      cluster: dev-cluster
      user: dev-user
      namespace: shop
current-context: dev-context
users:
  - name: dev-user
    user:
      token: <credential>
```

Never commit a kubeconfig containing sensitive tokens or certificates to a repository. Never bake an administrative kubeconfig into a container image. In CI, use short-lived, least-privilege credentials and clean up temporary files after the job according to system policy.

Common environment variables in the client ecosystem can point to a kubeconfig path or select a context, though exact names and precedence depend on the library. Some clients also support Spring properties or system properties. Do not assume every client reads the same variables.

Example of profile-based configuration principles:

```yaml
spring:
  config:
    activate:
      on-profile: local
  cloud:
    kubernetes:
      discovery:
        enabled: false
```

This example only illustrates disabling discovery locally; exact property keys and profile names must match the project's release train. If local testing requires discovery, use a kubeconfig with permissions equivalent to production rather than a personal admin account.

## 3. Running Inside the Cluster: In-Cluster Configuration

When a Pod runs in Kubernetes, the client can typically use the ServiceAccount information attached to the Pod. The platform provides:

- The API server address or information enabling the client to derive it.
- The cluster CA via a mounted volume.
- The ServiceAccount token.
- The current namespace via a mounted namespace file or corresponding configuration.

Some environments also inject variables such as `KUBERNETES_SERVICE_HOST` and `KUBERNETES_SERVICE_PORT` into the Pod. These are environment signals commonly used by Kubernetes clients to discover the internal API server, though application logic should not hardcode variable names when the library already provides an in-cluster mechanism.

High-level Pod configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-service
  namespace: shop
spec:
  serviceAccountName: order-runtime
  containers:
    - name: app
      image: example/order-service:1.0
```

Setting `serviceAccountName` only establishes the identity attached to the Pod. It does not automatically grant permission to read Services, EndpointSlices, ConfigMaps, or Secrets. RBAC determines which requests are permitted.

The client must trust the CA when establishing TLS to the API server. Never disable TLS verification to bypass certificate errors. If the application does not need the Kubernetes API, consider disabling automatic token mounting on the Pod after confirming nothing in the Pod needs a token.

## 4. Three Layers: Endpoint, Authentication, and Scope

When a client fails, separate three layers before changing configuration:

| Layer | Question | Common Error Symptoms |
|---|---|---|
| Endpoint/network | Can it reach the API server? | DNS, timeout, connection refused |
| TLS/authentication | Does the client verify the server and present valid credentials? | Certificate errors, `401 Unauthorized` |
| Scope/RBAC | Is the identity allowed to perform the operation? | `403 Forbidden` |

Examples:

- A wrong API URL is rarely fixed by adding a Role.
- A valid token without a RoleBinding still receives `403`.
- A wrong CA can cause TLS to fail before RBAC is ever evaluated.
- A successful connection does not prove the requested resource exists in the right namespace.

Diagnostic diagram:

```text
Cannot call Kubernetes API
    |
    +-- Cannot open connection? -> URL, DNS, network, proxy, timeout
    +-- TLS failure?           -> server URL, CA, hostname verification
    +-- 401?                   -> token/credentials and expiration
    +-- 403?                   -> ServiceAccount, Role, RoleBinding, namespace
    '-- Call succeeds, wrong data? -> resource, selector, cache, filter
```

Separating these layers is especially important when Spring Cloud Kubernetes boots in a Pod. Successful bean creation only proves the application configuration was sufficient to construct the bean; the first actual request reveals whether the endpoint, TLS, and permissions work.

## 5. How Is the Namespace Determined?

Many Kubernetes resources are namespace-scoped. A client can obtain the namespace from:

- Application properties or environment variables.
- The kubeconfig context when running outside the cluster.
- The namespace file mounted into the Pod.
- A library default or a namespace configured in the integration.

Do not assume a Windows/Linux process name or working directory is a Kubernetes namespace. Neither should you rely on a default namespace when the application needs data from a specific namespace.

A clear design declares the namespace per profile or manifest:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        namespace: shop
```

Property names are illustrative of each release line's configuration style. Check property metadata and documentation for your exact version. If the integration supports multiple namespaces, re-evaluate RBAC: a Role in one namespace does not grant access to another namespace.

Scenario table:

| Environment | Namespace Source to Check | Risk |
|---|---|---|
| Local | kubeconfig context or profile property | Personal context may point to the wrong cluster |
| CI | job properties/secrets and temporary kubeconfig | Credentials may be overly broad |
| Pod in `shop` | namespace file, manifest, and properties | Client reads the wrong default namespace |
| Multiple namespaces | integration configuration and corresponding bindings | Accidentally granting ClusterRoleBinding |

When discovery returns no data, the wrong namespace is a common culprit alongside selectors, endpoints, and RBAC.

## 6. Environment Variables and Spring Properties

Environment variables are suitable for passing non-sensitive deployment values or platform-managed credentials. Spring Boot can map many variables to properties via relaxed binding rules, though exact Spring Cloud Kubernetes property names still depend on the version.

High-level example:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
    value: "true"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACE
    value: "shop"
```

Principles:

- Document which variables belong to Spring Boot and which belong to the Kubernetes client.
- Do not assume `KUBERNETES_...` and `SPRING_CLOUD_...` variables share the same meaning.
- Verify bound values without logging Secrets.
- Use profiles for local/cluster differences instead of modifying container images.
- Never place tokens directly in a `Deployment` as plaintext when Secrets or ServiceAccounts are available.

Properties can override config files, environment variables, or command-line arguments depending on Spring Boot's PropertySource precedence order. For sensitive or critical properties, know which source has highest precedence in your specific application. Do not define the same endpoint in multiple sources without documenting precedence rules.

Safe inspection example:

```text
Log:
  kubernetes.client.endpoint.configured=true
  kubernetes.namespace=shop
  kubernetes.token.present=true

Do not log:
  full token
  certificate key
  Secret contents
  entire Environment
```

## 7. Tokens, CAs, and Credential Lifecycle in a Pod

A ServiceAccount token is a credential. The client must handle it without leaking data and adapt to the token lifecycle.

Key concerns:

- Where is the token mounted and where does the client read it from?
- Is the token rotated while the Pod is running?
- Does the client read the file once or re-read it on new requests?
- Can the CA change when the cluster rotates certificates?
- Do exception logs print the Authorization header or sensitive paths?
- When a token expires, does the application retry, refresh, or require a restart?

Never copy a token from a Pod into an image or ConfigMap. Never store tokens in a repository. Never place tokens in query strings.

When the client supports token rotation, preserve appropriate defaults and test token replacement in a safe environment. If an older library reads the token only once, recognize that operational constraint before long-running deployments. Do not conclude a client supports rotation solely because the token is mounted as a file.

The CA and token serve two different purposes:

```text
CA
  -> verifies the API server is a trusted server

Token/credential
  -> identifies who the client is
  -> RBAC decides what it may do
```

A valid CA with an invalid token still results in authentication failure. A valid token with the wrong CA fails to establish TLS.

## 8. Kubeconfig Is Not In-Cluster Configuration

Kubeconfig and in-cluster configuration serve two different contexts:

| Characteristic | Kubeconfig | In-Cluster |
|---|---|---|
| Primary environment | Local, CI, outside cluster | Pod running inside cluster |
| Endpoint | `server` field in cluster entry | Cluster-provided Service/API endpoint |
| Credentials | User, exec plugin, certificate, or token | ServiceAccount token |
| Namespace | Context or property | Mounted namespace file/property/integration value |
| Risk | Using the wrong context or overly broad permissions | Misconfigured binding or leaked token |
| Verification | Current context and credential file | serviceAccountName, volumes, RBAC |

Never inject a local kubeconfig into a Pod as a "quick fix" for an in-cluster failure. Doing so can bypass the ServiceAccount, introduce overly broad credentials, and make Pod behavior diverge from production. Fix the in-cluster mechanism or supply required properties via properly managed secrets/configuration.

Conversely, when running locally with an admin kubeconfig, successful discovery does not prove production Pods have matching permissions. Always test with the real ServiceAccount and Role or an identity with equivalent scope.

## 9. Client Configuration in Spring Cloud Kubernetes

Spring Cloud Kubernetes integrations typically receive configuration via the Spring Environment. Related property groups may look like:

```yaml
spring:
  cloud:
    kubernetes:
      client:
        namespace: shop
      discovery:
        enabled: true
      config:
        enabled: true
```

Group names, property keys, and in-cluster detection mechanisms can vary between releases. Check the selected dependency's property metadata, the Condition Evaluation Report, and startup logs to confirm which properties actually bound.

When configuring discovery and config together, do not assume they share the exact same namespace or the same client bean. Verify:

- Which Services/EndpointSlices is discovery reading?
- Which ConfigMaps/Secrets is config reading?
- Do both capabilities use the same ServiceAccount?
- Are required permissions bundled more broadly than necessary?
- Are any cluster-profile properties overridden by environment variables?

An application might use DNS for service-to-service discovery while still reading ConfigMaps via the API. In that case, do not grant discovery permissions simply because config integration is enabled.

## 10. Proxies, Timeouts, and Retries

The API server may sit behind a proxy or private network. Clients need environment-appropriate proxy settings, connect timeouts, read timeouts, and backoff. Do not configure excessively long timeouts on startup requests if that leaves readiness hanging indefinitely.

Principles:

- Connect timeout bounds how long connection establishment waits.
- Read timeout bounds how long waiting for a response takes.
- Backoff dampens retry storms when the API server or network struggles.
- Jitter prevents all Pods from retrying at the exact same instant.
- Retrying read requests is generally safer than retrying writes, though still needs bounds.
- Watches need reconnect logic and cache resyncing when resource versions become invalid.

Never use retries to mask a wrong URL, wrong CA, or `403`. Continuous retries on permanent configuration errors only inflate logs and load.

When Spring Cloud Kubernetes uses a client for discovery or watches, evaluate total load:

```text
Pod count
  x watches/lists per Pod
  x reconnect frequency
  x retries on error
  -> load on API server and network
```

Caching and watches can reduce polling, but they do not eliminate the need for timeouts, backoff, and observability.

## 11. Environment-Based Configuration Flow

A clean organization looks like:

```text
Local profile
  -> designated kubeconfig/context
  -> dev namespace
  -> scoped permissions for developer/testing

Cluster profile
  -> in-cluster ServiceAccount
  -> namespace from controlled manifest or property
  -> production Role/RoleBinding
```

Never embed credentials in images. Never reuse a single config file containing tokens across local, CI, and production. Place environment-specific values in the deployment layer, a Secret manager, or an appropriate credential provider.

Example manifest passing a non-sensitive property:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```

Using the Downward API lets a Pod read its own namespace without hardcoding it. However, the property mapping must match the integration in use. Do not assume every client reads this variable automatically without verifying binding.

## 12. Troubleshooting When the Client Fails to Start

When an application fails startup, gather facts layer by layer:

1. Do dependencies and auto-configurations match the chosen client family?
2. Did properties bind under the right names and active profiles?
3. Is the application picking up an unintended kubeconfig or context?
4. Inside the Pod, what is `serviceAccountName`?
5. Does the API endpoint resolve and accept connections?
6. Is the CA loaded properly and does the TLS hostname match?
7. Is the token present, valid, and unexpired?
8. Do the Role/RoleBinding allow the initial request?
9. Are the namespace and resource name accurate?
10. Are timeouts or retries dragging out startup?

Diagnostic table:

| Symptom | What to Check |
|---|---|
| Kubeconfig not found locally | File path, context, active profile, and file permissions |
| Inside Pod but client uses local config | Override config, environment variables, classpath resources |
| Connection refused/timeout | Endpoint, DNS, network policies, proxy, API server |
| TLS handshake failure | CA, server URL, hostname verification |
| `401 Unauthorized` | Token, credential source, expiration |
| `403 Forbidden` | ServiceAccount, RoleBinding, resource, verb, namespace |
| Empty discovery | Service, EndpointSlice, filters, namespace, cache |
| Config not found | ConfigMap/Secret name, labels, namespace, RBAC |
| Startup hangs | Timeouts, retries, remote dependencies during startup |

Never remove TLS verification or grant `cluster-admin` to make errors vanish. Fix the exact failing layer while keeping security boundaries intact.

## 13. Preventing Unintended Configuration Overrides

Spring has many property sources: files, profiles, environment variables, command-line arguments, and dynamic sources. When a Kubernetes client cannot connect, the root cause is sometimes an overridden property rather than the API server.

A quick checklist:

- Log the active profile names.
- Verify the selected endpoint while masking credentials.
- Check the resolved namespace after binding.
- Check whether discovery/config flags are enabled.
- Record property sources if the framework supports it without printing Secret values.
- Avoid setting the same property in a ConfigMap, environment variable, and command-line without reason.
- Read the Condition Evaluation Report to see what auto-configuration observed.

If using a ConfigMap to configure the Kubernetes client itself, think through the lifecycle: the client must connect to read the ConfigMap, yet initial connection configuration depends on that ConfigMap. Bootstrap settings like API server address, CA, or credentials must not create a circular dependency that prevents startup.

## 14. Deployment Checklist

Before deploying Spring Cloud Kubernetes to a cluster:

- Is it clear whether local runs use kubeconfig and Pods use in-cluster config?
- Does local/CI kubeconfig use scoped context and least-privilege permissions?
- Does the Pod have a dedicated `serviceAccountName`?
- Are CA and tokens provided through secure mechanisms?
- Does the client support how tokens/CAs are rotated in the environment?
- Do endpoints, namespaces, and properties come from a single clear source?
- Are `401`, `403`, TLS, and timeout errors clearly distinguished?
- Does the Role match the exact resources/verbs used by discovery or config integration?
- Are Secrets prevented from leaking into logs or accidental plaintext variables?
- Are timeouts, backoff, and watch reconnects bounded?
- Do liveness/readiness probes avoid overly tight coupling to the API server?
- Do local tests avoid running with broader permissions than production?
- Do logs and metrics reveal configuration sources without exposing credentials?

Configuring a Kubernetes client is a data-source and lifecycle problem, not just filling in a URL. By cleanly separating kubeconfig, properties, in-cluster metadata, TLS, tokens, and RBAC, Spring Cloud Kubernetes applications boot reliably across environments, diagnose failures quickly, and avoid carrying local credentials or excessive privileges into production.
