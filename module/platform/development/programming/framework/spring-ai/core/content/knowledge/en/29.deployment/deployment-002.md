# Verifying Service Reachability and Network Requirements

A Spring Boot application integrated with Spring AI needs to connect to several components: clients or internal systems calling the application, databases and message brokers, secret management services, and AI provider endpoints. An application can start up successfully yet still fail to call a model due to DNS, routing, firewall, proxy, TLS, or egress policies in the deployment environment. Therefore, reachability checks must verify each hop from the actual environment where the application runs, not only from a developer workstation.

With Spring AI, requests to providers are typically outbound connections from the Spring Boot workload. Valid credentials do not help if a container cannot resolve the hostname, cannot open a TCP connection, cannot complete TLS, or is blocked by a proxy or network policy. Conversely, a successful TCP/TLS connection does not prove the API request is valid or that the model is authorized. Network, authentication, endpoint, and model-serving checks must be separated into distinct steps.

## 1. Mapping Application Network Flows

Before testing, diagram the components that need to communicate:

```mermaid
flowchart LR
    U[Client / API Gateway] -->|HTTPS inbound| A[Spring Boot application]
    A -->|SQL / TLS| D[(Database)]
    A -->|AMQP / HTTPS| Q[Queue or broker]
    A -->|HTTPS outbound| P[AI provider endpoint]
    A -->|HTTPS| S[Secret manager]
    A -->|DNS query| N[DNS resolver]
```

Common flows:

| Flow | Connection direction | What to verify |
|---|---|---|
| Client → Spring Boot | Inbound | DNS/service discovery, ingress, port, TLS, authentication |
| Spring Boot → AI provider | Outbound | DNS, route, egress policy, proxy, TCP, TLS, endpoint |
| Spring Boot → Database | Internal outbound | DNS/service name, port, TLS, credentials, network policy |
| Spring Boot → Queue | Internal outbound | Broker address, port, protocol, TLS, and authentication |
| Spring Boot → Secret manager | Outbound | Workload identity, DNS, TLS, and secret read permissions |
| Spring Boot → Observability | Outbound | Collector endpoint, protocol, firewall, and proxy |

Do not open all network flows with allow-all rules to troubleshoot an issue. Identify the specific hostname, port, protocol, source, and destination, then permit only the required flows.

## 2. Distinguishing DNS, TCP, TLS, and HTTP

An HTTPS request depends on multiple layers:

1. **DNS:** the hostname resolves to an appropriate IP address.
2. **Routing:** the workload has a route to the destination IP via a network interface/gateway.
3. **Firewall/egress policy:** the connection is permitted across network control layers.
4. **TCP:** a connection to the target port is established.
5. **TLS:** the handshake completes, and the certificate chain and hostname are verified.
6. **HTTP:** the request reaches the right host/path and receives a response.
7. **Application/provider:** credentials, model, quota, payload, and access permissions are valid.

A failure at one layer cannot be inferred from the result of another layer. For example:

- Successful DNS resolution does not prove port 443 is reachable.
- A successful TCP connect does not prove the certificate is valid.
- A successful TLS handshake does not prove the API key is correct.
- HTTP 401/403 indicates the request reached an HTTP endpoint, but authentication/authorization has an issue.
- HTTP 404 may indicate a wrong path or unsupported route, not necessarily a network failure.
- HTTP 429 is typically related to rate limits/quotas, not DNS or firewalls.

Classifying errors by layer helps route the right information to the application, platform, network, or provider team.

## 3. Testing from the Actual Runtime Environment

Test results on a laptop do not represent a production container or pod. Environments can differ in:

- DNS resolvers and search domains.
- Route tables, NAT gateways, and public/private subnets.
- Firewalls, security groups, and network policies.
- Proxies, service mesh sidecars, and egress gateways.
- Trust stores, CA certificates, and TLS inspection.
- Runtime images, JDK versions, and supported ciphers/protocols.
- Secrets, workload identities, and regional endpoints.

Run diagnostics from the workload's actual container, pod, VM, or network namespace. If no shell is available in production, use an approved diagnostic job/pod with the same network policies and DNS settings; never create a workload with broader permissions than the application solely for testing.

Record the environment, timestamp, hostname, port, per-layer results, and correlation ID. Never include real API keys, tokens, or prompts in diagnostic commands.

## 4. Verifying Hostname and DNS

Ensure the hostname configured in the provider base URL resolves from the workload. Example on Linux:

```bash
getent hosts api.example-provider.com
nslookup api.example-provider.com
```

On Windows/PowerShell:

```powershell
Resolve-DnsName api.example-provider.com
```

The hostnames above are examples only. Replace them with the actual configured and approved endpoint hostname. Do not test by guessing a hostname from the provider name; endpoints can vary by region, deployment, private link, or internal gateway.

When DNS fails, check:

- The resolver configured inside the container/VM.
- Whether the DNS server is reachable over the current network.
- Whether search domains or hostnames are concatenated incorrectly.
- Whether the private DNS zone is linked to the right VPC/VNet/cluster.
- Whether the record matches the right region/deployment and is still valid.
- Whether DNS caches are holding stale records after an endpoint change.

If a hostname returns multiple IPs, check routes and firewalls for the addresses the runtime actually uses. Do not hardcode provider IPs in code if the provider uses DNS/load balancing; doing so can break failover or point to changed addresses.

## 5. Verifying Routes and TCP Ports

After DNS resolves, verify whether the workload can open a TCP connection to the required port. HTTPS commonly uses port 443, though internal endpoints or proxies may use another port.

On PowerShell:

```powershell
Test-NetConnection api.example-provider.com -Port 443
```

On Linux, you can use available tools such as nc:

```bash
nc -vz -w 5 api.example-provider.com 443
```

The TCP result only tells you whether a connection to the port can be established. It does not verify TLS, the HTTP path, the API key, or model availability.

If TCP fails, examine:

- Egress firewalls or security groups.
- Kubernetes NetworkPolicy.
- NAT gateways or routes to the internet/private endpoint.
- Mandatory proxies that the application has not configured.
- Destination ports blocked at the network perimeter.
- Endpoints that allow only private networks or IP allowlists.
- Service mesh egress rules or gateway policies.

Do not request opening all outbound traffic if only a single hostname/port is needed. Work with the network/platform team to create a tightly scoped allowlist.

## 6. Verifying TLS and Certificates

HTTPS requires a successful TLS handshake. Check the certificate chain, hostname/SAN, validity period, CA trust, and system clock. On Linux you can use:

```bash
openssl s_client -connect api.example-provider.com:443 \
  -servername api.example-provider.com -verify_return_error
```

The servername parameter sends SNI so the server selects the appropriate certificate. If the endpoint uses a private CA or TLS inspection, the workload must trust the appropriate CA per organizational policy. Never disable certificate validation to fix TLS errors.

Common causes include:

- Expired or not-yet-valid certificates.
- Hostname mismatch with the certificate.
- Missing intermediate CA.
- The JDK trust store does not contain the required CA.
- The runtime image has an outdated CA bundle.
- A proxy/TLS inspection replaces the certificate, but the workload does not trust the internal CA.
- Incorrect system clock causing validity checks to fail.

Never use configurations that skip hostname verification or trust all certificates in production. That turns a connectivity error into a man-in-the-middle vulnerability.

## 7. Verifying HTTP Endpoints Safely

Once DNS, TCP, and TLS work, check HTTP against the base URL or health endpoint published by the provider. Not every provider supports HEAD or a common /health path. A 404/405 response can still prove the request reached the HTTP server, though it does not prove the inference API works.

Example checking only HTTP response headers:

```bash
curl -I --connect-timeout 5 --max-time 10 \
  https://api.example-provider.com/
```

For API endpoints, use the official health/status endpoint if the provider offers one. Do not pass API keys into commands saved in shell history or shared in tickets. If real authentication needs verification, use secure secret injection and avoid enabling verbose logging that exposes Authorization headers.

Interpret status codes in context:

| Result | What it may indicate | Where to check |
|---|---|---|
| DNS resolution error | Hostname cannot be resolved | DNS resolver, private zone, records |
| Connection refused | Host responds, but the port refuses connections | Port, endpoint, proxy, firewall |
| Connection timeout | TCP did not complete within the deadline | Route, egress, allowlist, network path |
| TLS/certificate error | Handshake or certificate verification failed | CA, SAN, SNI, clock, TLS policy |
| HTTP 401 | Endpoint received request, but credentials are invalid/missing | Secret, auth scheme, key scope |
| HTTP 403 | Request rejected by permissions/policy | Project, deployment, region, IP policy |
| HTTP 404/405 | Path/method may be wrong or unsupported | Base URL, API path, provider docs |
| HTTP 429 | Rate limit/quota | Usage, quota, retry policy |
| HTTP 5xx | Provider/gateway error | Provider status, retry/backoff |

Do not log the entire response body if it may contain sensitive information. Normalize error codes and capture provider-returned request IDs when investigation is needed.

## 8. Verifying Endpoints and Spring AI Configuration

Spring AI provider starters typically configure the model, API key, and possibly the base URL/endpoint via externalized configuration. Property names depend on the integration and Spring AI version.

Illustrative example for a provider:

```yaml
spring:
  ai:
    openai:
      base-url: ${AI_PROVIDER_BASE_URL}
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
```

This is a structural example; verify the actual properties in your project's starter version. Do not assume all providers use the same properties or assemble base URLs and API paths the same way.

Check these items:

- The base URL uses the https scheme in production when the provider requires TLS.
- The hostname and path match the endpoint/model deployment.
- No duplicate or missing slashes/paths occur during URL concatenation.
- The model ID belongs to the active project/region/deployment.
- Credentials correspond to the exact endpoint and project.
- Staging endpoints are not accidentally used in production or vice versa.
- Client requests cannot arbitrarily override the base URL.

With multiple ChatModels, document a clear mapping between bean, provider, endpoint, and model ID. Do not assume one ChatModel bean works simply because another bean in the same application can connect.

## 9. Proxies and Egress Gateways

Some enterprise environments require outbound HTTPS through a proxy. In that case, verify:

- The proxy hostname/port resolves and is reachable.
- The runtime/JDK or HTTP client used by Spring AI has the proxy configured properly.
- The proxy allows CONNECT to the provider hostname/port.
- Proxy authentication is supplied securely.
- TLS inspection/CA policies are compatible with the runtime trust store.
- The proxy does not strip or alter required headers.
- Authorization headers are not forwarded to another host via redirects.

Do not assume setting HTTPS_PROXY is always sufficient for every Java HTTP client. How proxy configuration works depends on the HTTP client and provider integration the application uses. Check the runtime/client documentation; if Spring AI uses a custom HTTP client, configure the corresponding builder/client properly.

If the organization uses an egress gateway or service mesh, also check routing policies, SNI/host allowlists, timeouts, and observability at the gateway. A request can pass through a proxy yet still be rejected by the gateway per policy.

## 10. Firewalls, Security Groups, and Network Policies

Compile a minimal connectivity list for the workload:

| Source | Destination | Protocol/port | Purpose |
|---|---|---|---|
| Application pod | DNS resolver | UDP/TCP 53 or configured resolver endpoint | DNS |
| Application pod | AI provider/gateway | TCP 443 | HTTPS inference |
| Application pod | Database | Configured database port | Persistence |
| Application pod | Secret manager | TCP 443 | Load credentials |
| Application pod | Telemetry collector | Collector port/protocol | Logs, metrics, traces |

The ports in the table are common examples; use the actual ports of your platform. In Kubernetes, NetworkPolicy can restrict ingress and egress by namespace, pod selector, IP block, or port. Verify whether the CNI enforces NetworkPolicy; creating YAML alone does not guarantee the policy is enforced if the CNI does not support it.

Cloud security groups/firewalls may be stateful or stateless and follow different rules. Ensure return traffic and ephemeral ports are handled per design. Do not open inbound ports for the provider if the application only needs to make outbound API calls.

## 11. Verifying Private Endpoints and IP Allowlists

Some AI deployments use private endpoints or permit only registered source IPs. In those cases:

- The workload must reside in the properly peered VPC/VNet or network.
- Private DNS must point the hostname to the appropriate private IP.
- Route tables must direct traffic over the approved network path.
- Security groups/network ACLs must allow the required port.
- The provider/gateway has allowlisted the exact egress IP or NAT address.
- Region and resource endpoints match the configuration.

A pod/container's public IP address may not be the IP the provider sees; traffic often traverses a NAT gateway, firewall, or proxy. Verify the actual egress IP from the platform and register the exact address according to policy.

Do not replace a hostname with a static IP from a single DNS lookup if the provider requires a hostname/SNI. Private endpoints need the correct hostname so TLS certificates and routing work properly.

## 12. Verifying Service Discovery and Inbound Access

In addition to outbound access to AI providers, verify that clients can call Spring Boot:

1. The application binds to the right interface and port.
2. The container port is published or the service targetPort is correct.
3. The readiness probe marks ready only when the application is fit to serve traffic.
4. The ingress/API gateway points to the right service and path.
5. Internal/public DNS points to the appropriate ingress.
6. TLS certificates, hostnames, and routes are configured properly.
7. Authentication/authorization is enforced at the gateway or application.

Example server configuration:

```yaml
server:
  port: ${SERVER_PORT:8080}
  address: 0.0.0.0
```

In containers, binding to 0.0.0.0 is usually required to accept connections from other network namespaces. Do not expose ports directly to the internet if the application must go through a controlled ingress/gateway.

Verify the service name/namespace in Kubernetes or your platform's service discovery. Internal DNS may resolve service names differently from hostnames outside the cluster.

## 13. Health Checks Do Not Equal Full Provider Verification

Health endpoints must reflect application state in a way that matches their purpose:

- **Liveness:** the process is alive and not wedged to the point of needing a restart.
- **Readiness:** the instance can serve business traffic.
- **Startup:** the application has completed required initialization.
- **Dependency check:** a specific dependency is reachable when needed.

Do not invoke a generative model on every health probe. Doing so incurs cost, consumes quota, triggers rate limits, and ties liveness to provider incidents. A temporarily unavailable provider does not necessarily mean the JVM needs to restart.

If you include a dependency health check, consider checking configuration, DNS/TCP/TLS, or a lightweight status endpoint supported by the provider. Use short timeouts, cache results for an appropriate duration, and decouple dependency status from liveness. Specific health indicators may need to be implemented by the application; do not assume every Spring AI starter ships a built-in provider health check.

## 14. Provider Connectivity Smoke Tests

A smoke test is a small check executed after deployment or on a schedule to verify the live path. It can include:

1. Reading the bound provider/model configuration.
2. Verifying the hostname/endpoint is valid and on the allowlist.
3. Checking DNS/TLS without sending sensitive data.
4. Sending a lightweight request to a status endpoint or model if policy permits.
5. Verifying HTTP status, provider request ID, and response structure.
6. Not logging prompts, credentials, or sensitive responses.
7. Reporting results by provider/model/region and timestamp.

If a smoke test uses a real model call, choose a benign prompt, cap output tokens, and limit frequency. Do not run smoke tests too often or from every pod during autoscaling if that could trigger cost/quota spikes.

A connectivity smoke test does not prove model quality. Output quality belongs to a separate evaluation pipeline.

## 15. Example: Checking DNS and TLS in Java

You can create an internal diagnostic utility to test DNS and the TLS handshake without calling inference:

```java
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import java.net.InetAddress;

public class EndpointNetworkCheck {

    public void check(String hostname, int port) throws Exception {
        InetAddress[] addresses = InetAddress.getAllByName(hostname);
        if (addresses.length == 0) {
            throw new IllegalStateException("No DNS address");
        }

        SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

        try (SSLSocket socket = (SSLSocket) factory.createSocket(
                hostname, port)) {
            socket.setSoTimeout(5_000);
            socket.startHandshake();
            System.out.println("TLS handshake succeeded");
        }
    }
}
```

This example illustrates only a DNS lookup and TLS handshake using the default JSSE trust configuration. Production diagnostics must restrict hostnames with an allowlist, enforce timeouts on both DNS and connect, avoid printing addresses or sensitive information if policy forbids it, and never expose arbitrary endpoints via a public API. createSocket(hostname, port) uses the hostname to verify the certificate; if connecting by IP directly, configure SNI/hostname verification explicitly.

Do not use this utility as a substitute for HTTP/API smoke tests. Successful TLS verifies only part of the connection path.

## 16. Verifying Live HTTP Requests from Spring AI

When DNS/TCP/TLS pass yet ChatClient still fails, inspect the actual request across layers:

- Provider base URL and API path.
- The HTTP client used by the starter.
- Credential source and auth header.
- Model/deployment ID.
- Request payload, media type, and options.
- Timeout, retry, and proxy configuration.
- Provider status code, request ID, and response mapping.

You can use HTTP client instrumentation or the provider request ID to diagnose. Do not enable full wire logging in production if it could record Authorization headers, prompts, file URLs, or user data. If temporary debugging is required, verify redaction beforehand and restrict log access.

If only one provider bean fails while another provider works, compare each bean's endpoint, region, credential scope, and network allowlist. Never conclude that all egress is blocked from a single integration alone.

## 17. Timeouts and Per-Hop Time Limits

An AI request spends time in DNS, connect, TLS, waiting for a response, and reading the body/stream. Distinguish:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/read timeout.
- Total business deadline.
- Gateway, ingress, or load balancer timeout.

If the gateway timeout is shorter than the provider timeout, the client may receive an error even though the provider is still processing. If a retry begins before the previous request stops, multiple requests and extra costs can result. Set timeouts per task/model and ensure the overall deadline, retry budget, and per-layer timeouts are coordinated.

Streaming needs appropriate read/idle timeouts because connections stay open longer. Do not use the same short timeout for a quick classification task and a long content-generation task if requirements differ.

## 18. Connection Pooling, Keep-Alive, and Concurrency

HTTP clients can use connection pools and keep-alive to reduce connection-setup overhead. As load increases, monitor:

- Active and waiting connections.
- Pool acquisition timeout.
- Connection reuse and stale connections.
- DNS refresh/TTL behavior.
- Socket timeouts and connection eviction.
- Concurrent requests per provider/model.

Do not create a new HTTP client per request if the integration supports a shared client. Conversely, do not share an unbounded pool across providers with different quotas/latencies without measuring. Concurrency limits and bulkheads prevent a slow provider from exhausting resources for other tasks.

## 19. Checking from Containers and Kubernetes Pods

In containers, check:

- Whether the image contains the necessary diagnostic tools; minimal production images may lack curl, nslookup, or openssl.
- DNS /etc/resolv.conf, routes, and network namespace.
- The CA bundle and JDK trust store.
- Environment/proxy variables supplied by the runtime.
- NetworkPolicy and egress gateways applied to the pod.
- Whether secret mounts/injections have the right permissions and values.

Do not install arbitrary tools or modify production containers for diagnostics if policy prohibits it. Use an approved ephemeral debug container/job with an equivalent network identity when needed.

In Kubernetes, inspect readiness/liveness probes, Services, EndpointSlices, ingresses, NetworkPolicies, and the DNS service. A pod may resolve internal services yet fail to resolve public/private provider endpoints due to differing DNS forwarding.

## 20. Checking Proxies and Trust Stores in the Java Runtime

A Java application may use an HTTP client with its own proxy and trust store configuration. Items to verify:

- JDK/JRE version and enabled TLS protocols.
- javax.net.ssl.trustStore if the application uses a custom trust store.
- CA certificates inside the container image.
- Proxy configuration of the actual HTTP client.
- Hostname verification and SNI.
- Clock synchronization.

Do not print full system properties or environment variables to logs because they may contain credentials/proxy passwords. When inspection is required, log only configuration names and redacted statuses.

If using a private CA, distribute the CA certificate via a controlled image/configuration and manage the certificate lifecycle. Never download a CA from an arbitrary URL at runtime and blindly trust it.

## 21. Distinguishing Network Errors from Provider/Application Errors

Standardize errors so dashboards and alerts distinguish root causes:

| Error group | Symptoms | Handling team |
|---|---|---|
| DNS | Unknown host, resolver timeout | DNS/platform |
| Network route | Connect timeout, no route | Network/platform |
| Firewall/egress | Connection blocked/reset | Network/security |
| TLS | PKIX path, hostname mismatch, handshake | Platform/security |
| Proxy/gateway | Proxy auth, CONNECT denied, gateway 502/504 | Network/platform |
| Authentication | 401/invalid API key | Application/credential owner |
| Authorization | 403/project/region denied | Provider/IAM owner |
| Quota | 429/rate limit | Provider/application capacity |
| Provider service | 5xx/request ID | Provider status/retry policy |
| Application request | 400/schema/model unsupported | Application integration |

Some exceptions wrap multiple causes. Record the sanitized root cause, HTTP status, provider request ID, hostname alias, and correlation ID; never record secrets or sensitive payloads.

## 22. Security During Reachability Checks

Diagnostic endpoints and network check scripts can become internal network scanning tools if they accept arbitrary hostnames. Be sure to:

- Allow checking hostnames/ports only from a server-configured allowlist.
- Never provide a public endpoint that proxies arbitrary requests.
- Never return internal DNS/IPs to unauthorized users.
- Disallow redirects to untrusted hosts.
- Never disable TLS validation.
- Never log credentials or Authorization headers.
- Rate-limit, timeout, and restrict permissions for running diagnostics.
- Keep audit records for production diagnostic operations.

Network testing must follow organizational operating procedures. Do not scan ports or probe IP ranges outside the authorized scope.

## 23. Observability for Provider Connectivity

Track metrics by provider/model/region at reasonable cardinality:

- DNS/connect/TLS failure counts.
- HTTP status and normalized error codes.
- Connect latency, TLS handshake time, time to first token, and total latency.
- Request timeouts, retries, and circuit breaker state.
- Provider request IDs in controlled traces/logs.
- Pool exhaustion and proxy/gateway errors.
- Success rate by deployment/region.

Never use API keys, raw URLs containing tokens, prompts, or user IDs as metric labels. You may use provider aliases, normalized model IDs, and operation types. Set alerts for elevated error rates, p95/p99 latency, unreachable providers, and pool saturation.

## 24. Ordered Diagnostic Runbook

When the application cannot call a model, follow this sequence:

1. Confirm which environment and which workload experienced the error.
2. Verify the provider base URL, hostname, port, and model deployment.
3. Check DNS from the actual container/pod.
4. Check routing, TCP port, and egress/firewall.
5. Check proxy/egress gateway.
6. Check TLS certificates, trust store, SNI, and clock.
7. Check HTTP endpoint/path and status.
8. Check credentials, project, region, quota, and model permissions.
9. Check request payload, timeout, retry, and response mapping.
10. Record the provider request ID/correlation ID and escalate to the right team.

Record pass/fail results and timestamps at each step. If DNS fails, there is no need to investigate structured output yet. If HTTP returns 401, stop changing firewall rules since the connection already reached the endpoint.

## 25. Hands-on Exercise: Verifying Connectivity from the Deployment Environment

Deploy a Spring Boot service using Spring AI to an approved provider:

1. Record the base URL, model ID, port, and region in non-secret configuration.
2. Document inbound/outbound flows and request the necessary allowlists.
3. Run a DNS lookup from the actual container/pod.
4. Test TCP connectivity to the endpoint port.
5. Verify the TLS certificate/SNI using the runtime's trust store.
6. Check the HTTP status or provider-published health endpoint.
7. Run a token-limited inference smoke test without sensitive data.
8. Simulate DNS failure, egress block, TLS trust failure, 401, 403, 429, and timeout; verify error classification.
9. Verify readiness/liveness probes do not call the model continuously.
10. Document metrics and a runbook so operations can pinpoint the failing layer.

The exercise is complete when the workload can reach the right provider endpoint per policy, distinguish network failures from credential/quota/API errors, and has a diagnostic procedure from the real deployment environment.

## 26. Self-Assessment Checklist

- [ ] I can list the application's inbound, outbound, and internal network flows.
- [ ] I distinguish DNS, routing, TCP, TLS, HTTP, and provider/application errors.
- [ ] I test from the actual container, pod, or VM running the application.
- [ ] I verify hostnames, private DNS, routes, NAT, and egress allowlists.
- [ ] I test TCP ports without treating that as proof the API works.
- [ ] I verify certificates, CA trust, hostnames, and SNI; I never disable TLS validation.
- [ ] I verify the base URL, API path, model ID, region, and credential scope.
- [ ] I configure proxies/egress gateways for the actual HTTP client.
- [ ] I control firewalls, security groups, and Kubernetes NetworkPolicies.
- [ ] I distinguish liveness, readiness, dependency health, and smoke tests.
- [ ] I set timeouts/deadlines appropriate for the provider and streaming.
- [ ] I monitor connection pools, retries, latency, and provider request IDs.
- [ ] I protect diagnostic endpoints, logs, and secrets during testing.
- [ ] I have a runbook to classify and escalate errors to the right team.

Once you complete the checklist, you can verify a Spring AI application's connectivity path from the deployment environment to the provider, pinpoint failures at the exact network or application layer, and establish safe health checks and operational procedures.
