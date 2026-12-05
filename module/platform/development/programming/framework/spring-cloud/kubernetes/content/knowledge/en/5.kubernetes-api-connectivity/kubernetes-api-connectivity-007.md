# Connecting Through Proxies and Network-Restricted Environments

## 1. Why Do Kubernetes Clients Struggle in Enterprise Networks?

A Spring Cloud Kubernetes application may need to call the Kubernetes API for discovery, reading ConfigMaps or Secrets, watching for changes, and retrieving Pod metadata. In enterprise networks, the network path can be governed by:

- Mandatory HTTP/HTTPS proxies for egress traffic.
- An API server located on a private network or behind an internal load balancer.
- Split-horizon DNS and zones that only resolve inside specific networks.
- NetworkPolicies restricting egress from a namespace.
- Firewalls or security groups blocking ports.
- TLS-intercepting proxies replacing the server certificate.
- Service meshes or sidecars altering routing and certificates.
- Local kubeconfigs pointing to endpoints unreachable from inside a Pod.

A request to the API server must pass through multiple layers:

~~~text
Spring Cloud Kubernetes
    |
    v
Kubernetes client configuration
    |
    +-- URL/port
    +-- proxy and NO_PROXY
    +-- DNS and routing
    +-- TLS/CA
    +-- token/authentication
    '-- timeout/retry
    |
    v
Kubernetes API server
~~~

Failures at each layer produce distinct symptoms. Never try to fix a timeout with RBAC, never fix a 403 with a proxy, and never disable TLS verification to bypass a certificate mismatch.

This lesson belongs to the **Kubernetes API Connectivity** section of the **Spring Cloud Kubernetes** module. The goal is to design reliable connection paths for DiscoveryClient, ConfigMap, Secret, and Configuration Watcher in proxied or network-restricted environments.

## 2. What Does a Proxy Do to API Requests?

A proxy sits as an intermediary between client and destination. A client can send requests under several models:

1. An HTTP proxy receives requests targeting an HTTP URL.
2. An HTTPS proxy uses `CONNECT` to build a tunnel to a TLS destination.
3. A proxy terminates TLS, inspects traffic, and opens another TLS connection to the API server.
4. A proxy forwards traffic according to policy and enforces its own authentication.

The Kubernetes API server is typically accessed over HTTPS. With a proxy tunnel, the client still verifies the API server's certificate after the tunnel is established. With TLS interception, the client may see a certificate issued by the proxy rather than the API server's original certificate. In that case, the truststore must trust the proxy's CA according to enterprise security policy.

Diagram of the two styles:

~~~text
HTTPS proxy tunnel:
Client -- CONNECT --> Proxy ===== TLS to API server =====> API server

TLS interception:
Client ===== TLS to Proxy =====> Proxy ===== separate TLS =====> API server
       trusts proxy CA                        proxy trusts server CA
~~~

Never enable trust-all to handle interception. Identify the exact CA, truststore scope, and certificate governance ownership. If a proxy is not supposed to intercept control-plane traffic, use tunneling or bypass the exact hostname via policy instead of weakening the client.

## 3. Proxy Configuration in the Kubernetes Client

Property names and how a client reads proxy settings depend on the client family, version, and HTTP transport. Sources may include:

- Kubernetes client-specific properties.
- JVM system properties.
- Standard proxy environment variables.
- Kubeconfig configuration.
- HTTP transport configuration.
- Platform-injected or sidecar-injected settings.

Therefore, never treat an illustrative property as a universal rule across every release. Before deploying, determine:

- Whether the Java client in use is Fabric8 or the Kubernetes Java Client.
- Which HTTP transport is used.
- Which properties are bound into the client.
- Whether the proxy applies to HTTP, HTTPS, or both.
- Whether the proxy requires a username/password, certificate, or token.
- Whether proxy bypass by hostname or CIDR is supported.

Example environment variables commonly used by many tools:

~~~text
HTTPS_PROXY=http://proxy.example:8080
HTTP_PROXY=http://proxy.example:8080
NO_PROXY=localhost,127.0.0.1,.svc,.cluster.local
~~~

Case sensitivity and whether a library honors these variables can vary. In particular, `NO_PROXY` is not always interpreted identically by every Java HTTP client. Test using your application's actual transport.

Proxy credentials are not Kubernetes credentials. Proxy authentication answers "is the client allowed through the proxy?"; the ServiceAccount token answers "who is the client to the Kubernetes API?". Never send Kubernetes tokens to a proxy unless explicitly architected to do so.

## 4. NO_PROXY Must Be Designed Carefully

`NO_PROXY` controls which destinations bypass the proxy. Making it too broad can route traffic outside governance controls; making it too narrow can force internal requests through an inappropriate proxy.

Hostname groups to evaluate:

- Internal API server hostname.
- Kubernetes Service names such as `kubernetes.default.svc`.
- `.svc` and `.cluster.local` suffixes if policy permits bypassing.
- `localhost` and `127.0.0.1` for health checks or sidecars.
- Private control-plane addresses or internal endpoints.
- Service mesh or metadata endpoint hostnames if genuinely needed.

Illustrative example:

~~~text
NO_PROXY=localhost,127.0.0.1,kubernetes.default.svc,.svc,.cluster.local
~~~

This is not a universal value for every cluster. Some systems require API server traffic to traverse a proxy for egress inspection; others only permit direct private routes. Decisions must follow network policy and enterprise architecture.

Verify:

- Does `NO_PROXY` include the exact hostname the client uses?
- Does the client use the DNS name or the resolved IP?
- Does the parser support wildcards, leading dots, and ports?
- Do both hostname and IP need to be listed?
- Do sidecars read the same environment variables?
- Does bypassing the proxy remove mandatory monitoring controls?

Do not assume adding `.cluster.local` is always safe. A broad suffix can bypass the proxy for more services than intended.

## 5. API Server on a Private Network

A Pod may be unable to reach a public API server yet still reach a private endpoint. Kubeconfig or in-cluster detection must point to a URL reachable from the proper network namespace.

Distinguish clearly:

| Component | Question |
|---|---|
| DNS | Which address does the API server hostname resolve to inside the Pod? |
| Route | Do the Node and Pod have a route to that address? |
| Firewall | Is the API server port permitted? |
| NetworkPolicy | Is the namespace allowed egress to the control plane? |
| Proxy | Does the request require a proxy or bypass? |
| TLS | Is the certificate valid for the hostname being used? |

If you swap the hostname for an IP to work around DNS, the certificate may no longer match. If you use a public hostname inside a Pod while policy only allows a private route, timeouts can occur. If you use a private hostname while the CA/certificate was issued for another name, TLS can fail.

A reachable endpoint must satisfy both network and TLS requirements:

~~~text
Valid DNS
    -> valid route
    -> open port
    -> valid proxy path
    -> valid TLS hostname/CA
    -> valid credentials
    -> valid RBAC
~~~

Do not stop at `ping`. ICMP may be blocked even when HTTPS works, or `ping` may succeed while a firewall blocks the API port. Test using the actual protocol and port the client uses.

## 6. NetworkPolicy and Egress

A NetworkPolicy can block a Pod from opening connections to the API server. When that happens, the client may report timeouts or connection refused depending on the infrastructure. A valid Role cannot open a network path blocked by policy.

Egress design must define:

- Which namespaces are allowed to call the API server?
- Are calls made via Service DNS or private IP?
- Is the target port 443 or a cluster-specific port?
- Is DNS resolver traffic also permitted?
- Which namespace/address hosts the proxy?
- Does a sidecar need its own path to the proxy?
- Does the policy allow long-lived watch reconnects?

Reasoning diagram:

~~~text
Spring Pod
  |
  +-- Is DNS resolver allowed?
  |
  +-- Is direct API server access allowed?
  |       or
  +-- Is the proxy allowed?
  |
  '-- Do reconnects/timeouts align with policy?
~~~

A policy might allow the initial connection yet block reconnects to a different IP after DNS changes. Long-lived watches can also hit firewall or proxy idle timeouts.

When updating NetworkPolicies, open only the required hosts and ports. Never allow unrestricted egress to mask a configuration mistake. Test startup, discovery refresh, and watch reconnects.

## 7. TLS Interception and Truststores

In environments with TLS-inspecting proxies, the client may need to trust the proxy's CA. Before adding a CA:

1. Confirm whether the proxy actually terminates TLS.
2. Obtain the CA through a trusted administrative channel.
3. Identify which truststore the JVM or HTTP client uses.
4. Determine the blast radius: this process only or the entire JVM.
5. Document certificate lifecycle and rotation procedures.
6. Verify hostname verification remains enabled.

Never import an arbitrary CA from an unverified endpoint. Never use a "trust every CA" truststore for an application. An overly broad truststore degrades the ability to detect spoofed servers.

Distinguish clearly:

~~~text
Cluster/API server CA
    -> trusts the API server certificate

Proxy CA
    -> trusts certificates issued by the proxy during interception

Business service CA
    -> trusts other services if the application calls them over TLS
~~~

Multiple CAs may be needed, but do not merge them into a shared truststore without reason. Identify which transport uses which truststore, and log truststore names or aliases without exposing private keys.

## 8. Proxy Authentication and Secrets

A proxy may require authentication. Proxy credentials must be managed as Secrets, never hardcoded in plaintext inside images or logs.

A deployment pattern:

~~~yaml
env:
  - name: HTTPS_PROXY
    value: http://proxy.example:8080
  - name: PROXY_USERNAME
    valueFrom:
      secretKeyRef:
        name: egress-proxy
        key: username
  - name: PROXY_PASSWORD
    valueFrom:
      secretKeyRef:
        name: egress-proxy
        key: password
~~~

How credentials are passed depends on the client. A proxy URL embedding `username:password` can leak in process arguments, exceptions, dumps, or logs. Use the credential mechanism supported by the library without printing the full URL.

Do not mix proxy credentials, Kubernetes ServiceAccount tokens, TLS private keys, and business application Secrets. Each has a different purpose, lifecycle, and access control boundary. If Configuration Watcher reads Secrets via the API, the watcher needs RBAC; if proxy credentials are injected directly, the application may not need Kubernetes API permission to read that Secret.

## 9. Timeouts, Idle Connections, and Watches

Proxies and firewalls commonly enforce idle timeouts. Kubernetes clients using watches hold long-lived connections, so you must handle:

- Normal watch closure or closure initiated by a proxy.
- Client reconnection with backoff.
- Stale `resourceVersion` requiring a fresh re-list.
- Many Pods reconnecting simultaneously after a proxy hiccup.
- Connection pools retaining connections to stale endpoints.
- Startup requests avoiding indefinite blocking.

Timeout breakdown table:

| Type | Role |
|---|---|
| Connect timeout | Bounds socket/proxy tunnel setup time |
| TLS handshake timeout | Bounds TLS negotiation |
| Read timeout | Bounds waiting for a response |
| Idle timeout | Handles connections silent for too long |
| Watch reconnect backoff | Prevents reconnect storms |
| Overall startup timeout | Bounds how long startup waits on remote dependencies |

A watch is not a permanent pipe. The integration must be able to reconnect and resynchronize its cache. When a proxy closes a connection, the client should not immediately fail liveness if the application can keep running using cached data and an acceptable stale-data policy.

Never configure infinite retries. For every retry, identify whether the request is read-only or write, the impact of repeating it, and the load imposed on the API server or proxy.

## 10. Layered Diagnostics

When the API server is unreachable, use this table:

| Symptom | First Layer to Check | Remediation Direction |
|---|---|---|
| DNS failure | Resolver, search domain, private zone | Verify the exact hostname the client uses |
| Connection refused | Route, port, firewall | Check endpoint and egress |
| Timeout | NetworkPolicy, proxy, idle timeout | Compare direct path and proxy path |
| Proxy 407 | Proxy authentication | Check proxy credentials and client binding |
| TLS handshake fail | CA, hostname, interception | Inspect truststore and certificate chain |
| 401 Unauthorized | Kubernetes credentials | Check token/kubeconfig; do not touch RBAC yet |
| 403 Forbidden | RBAC | Check ServiceAccount, Role, namespace, verbs |
| 404 Not Found | URL/path/resource version | Check client version and API path |
| Watch closes repeatedly | Proxy/firewall/timeout/resource version | Check reconnect and resync behavior |
| Empty discovery | Namespace, Service, endpoints, filters | Separate networking from discovery data |

Investigate using read-only requests and the real hostname rather than testing a different URL and extrapolating. Record timestamps, credential-redacted endpoints, error codes, and response latencies.

A single successful connection to the API server only proves that networking, TLS, and authentication work for that request. It does not prove permission to list EndpointSlices or read ConfigMaps.

## 11. Local, CI, and Pod Have Different Paths

The same application may operate across three topologies:

~~~text
Local
  -> kubeconfig -> corporate proxy or VPN -> API server

CI
  -> runner network -> egress proxy/private route -> API server

Pod
  -> ServiceAccount + in-cluster endpoint
  -> NetworkPolicy/service mesh -> API server or proxy
~~~

Do not use local results to conclude a production Pod will work. Local setups may have a VPN, different DNS, a broad kubeconfig user, and pre-installed proxy CAs. Pods may sit in an egress-restricted namespace with a narrowly scoped ServiceAccount.

Test per environment:

- Local: confirm properties and kubeconfig path.
- CI: confirm proxy, truststore, and job credentials.
- Pod: confirm in-cluster endpoint, ServiceAccount, egress, and RBAC.
- Post-deploy: confirm discovery/config/watch reconnects.

When the same property is set in files, environment variables, and command-line arguments, document the primary source and precedence. Prevent CI from accidentally injecting a production endpoint into an image built for a dev cluster.

## 12. Spring Cloud Kubernetes Configuration

Spring Cloud Kubernetes integrations may use properties for client, discovery, config, or watcher features. Exact property names depend on the release train, so cross-check dependency metadata and startup logs.

An illustrative structure:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
      config:
        enabled: true
      client:
        # endpoint/proxy/TLS depending on integration and client
~~~

When enabling a proxy, verify whether the actual client reads that property or requires JVM system properties or environment variables. A property that is accepted without error yet ignored by the transport can still let the application start while routing requests down the wrong path.

Separate capabilities:

- Discovery needs a path to the API server and permission to read discovery resources.
- Config needs a path to the API server if reading ConfigMaps/Secrets via the API.
- Watchers need persistent/reconnecting watches and corresponding permissions.
- Service calls over DNS may not need the API server at all.
- Actuator probes do not need the API server simply for kubelet to invoke endpoints.

Do not apply a proxy globally to every HTTP client in the application if only the Kubernetes API requires it. Business traffic proxies and control-plane proxies often follow different policies.

## 13. Common Misconceptions

### "If a proxy exists, every request must go through the proxy"

A private API server may require bypassing the proxy; internal services may require a different bypass rule. Decide based on routes and policy, not an environment variable copied from a developer's laptop.

### "The longer `NO_PROXY` is, the better"

An overly broad list can bypass egress controls for too many hostnames. Include only the necessary scope and understand how your transport parses entries.

### "Disable TLS verification to fix interception errors"

TLS interception requires the proxy's CA or a policy-compliant tunnel. Trust-all hides certificate mismatches and weakens security.

### "Timeouts mean missing RBAC"

RBAC produces `403` after a request reaches the API server. For timeouts, inspect DNS, routing, proxies, firewalls, and idle timeouts first.

### "Proxy credentials and the Kubernetes token are the same thing"

Proxy credentials authenticate passage through the proxy; the Kubernetes token identifies the ServiceAccount to the API server. Neither substitutes for the other.

### "Watches must keep a single connection open forever"

Proxies or firewalls can terminate long connections. Clients must reconnect, resync, and apply backoff.

### "If it works locally, it will work in a Pod"

Local machines have different VPNs, contexts, and permissions. Pods have their own network topology, NetworkPolicies, proxies, and ServiceAccounts.

## 14. Checklist for Deployment in Restricted Networks

- Have the API server hostname and port been verified for the Pod's exact network?
- Does the Pod connect directly or through a proxy?
- Does the proxy require authentication?
- Does `NO_PROXY` have the right hostnames, suffixes, and format for the client's parser?
- Do private DNS zones resolve inside the Pod?
- Do NetworkPolicies permit egress to the API server, proxy, and DNS?
- Does TLS use the cluster CA or the intercepting proxy CA?
- Is hostname verification still enabled?
- Are proxy credentials and Kubernetes tokens kept separate?
- Are connect/read/idle timeouts and watch reconnects configured?
- Have Local, CI, and Pod been tested against their own topologies?
- Are DNS, timeout, 407, TLS, 401, and 403 errors classified distinctly?
- Do discovery, config, and watchers genuinely require a path to the API server?
- Do logs and metrics avoid exposing credentialed URLs, tokens, Secrets, and kubeconfigs?

Kubernetes API connectivity in network-restricted environments is a coordination problem across the client, proxy, DNS, TLS, egress, and RBAC. By verifying layer by layer and keeping each Spring Cloud Kubernetes capability's path clear, an application can use DiscoveryClient, ConfigMap, Secret, or Configuration Watcher without turning network issues into overly broad permissions or weakened security.
