# Network, DNS, Proxy, and Certificate Requirements for Reaching Target Systems

An Infrastructure as Code (IaC) workflow can only create, read, or update resources when the execution environment can connect to the required systems. Terraform code may be valid and credentials may be correct, yet commands still fail if the runner cannot resolve domain names, lacks a network route, is blocked by a firewall, has an unconfigured proxy, or does not trust the TLS certificate.

Therefore, when preparing an IaC execution environment, verify the entire connectivity path from the machine running the tool to every endpoint: cloud platforms, state backends, module/provider registries, source code repositories, and target servers. These requirements must be designed alongside access permissions and secret protection so deployments work consistently across personal workstations, CI/CD runners, containers, and remote execution environments.

## 1. Identify Who Connects to Where

Before opening firewalls or configuring proxies, list every system an IaC run needs to reach. Not every endpoint is a provisioned resource; many endpoints are control-plane and supporting services required for the tool to operate.

| Component | Connection purpose | Examples |
|---|---|---|
| Cloud platform / provider API | Read, create, and update resources | AWS, Azure, Google Cloud APIs |
| State backend | Read, write, and lock state | Object storage, remote state services |
| Module/provider registry | Download required modules and providers | Terraform Registry or private registry |
| Source code repository | Fetch IaC code and internal modules | Git server, artifact repository |
| Private target systems | Configure or deploy to servers/clusters | SSH, WinRM, Kubernetes API |
| Secrets manager | Retrieve required credentials or certificates | Vault or cloud secrets services |
| Identity service | Obtain tokens and authenticate workloads | OIDC identity provider, STS, OAuth endpoints |
| DNS resolver | Resolve domain names to IP addresses | Internal DNS or VPC resolver |
| Proxy or gateway | Forward outbound or cross-network traffic | HTTP CONNECT proxy, egress gateway |

An important distinction is between **the IaC execution runner** and **the managed target system**. For example, Terraform runs on a CI runner to call AWS APIs over HTTPS. If Terraform provisions a private virtual machine, the runner does not necessarily need to SSH into that VM. However, if the pipeline subsequently runs Ansible to configure the machine, the runner or an execution node needs network connectivity to the server over SSH.

With agent-based or pull-based models, target systems may initiate connections back to a control plane or management service. In that case, connection direction and required ports differ. Identify the exact model before designing firewall rules.

## 2. Network Path from Runner to Target Systems

A connection typically traverses multiple layers: the runner's network interface, route tables, gateways, firewalls, proxies (if any), DNS, and the target endpoint. A block or misconfiguration at any layer can cause the entire request to fail.

### Basic Connection Flow

~~~mermaid
flowchart LR
    A["IaC runner"] --> B["DNS resolver"]
    B --> C["Endpoint IP address"]
    A --> D["Routes and firewall"]
    D --> E{"Use proxy?"}
    E -->|Yes| F["HTTP/HTTPS proxy"]
    E -->|No| G["Target endpoint"]
    F --> G
    G --> H["TLS handshake"]
    H --> I["Authentication and authorization"]
    I --> J["Cloud API, backend, or target host"]
~~~

The diagram outlines the steps that must succeed. DNS resolves the name before connecting; routes and firewalls determine whether packets can reach the destination; proxies may act as intermediaries; TLS verifies the secure channel; and only then does the target system evaluate identity and permissions.

### Network Conditions to Verify

**Routing.** The runner needs a route to the target subnet or endpoint. If the runner sits inside a private network, verify default routes, NAT gateways, VPNs, peering, private links, or dedicated interconnects. Two networks can exist without being able to communicate if route tables lack the required bidirectional routes.

**Firewalls and security groups.** Identify actual sources, destinations, protocols, and ports. For instance, calling cloud APIs typically uses HTTPS over TCP 443; SSH commonly uses TCP 22; WinRM over HTTPS typically uses TCP 5986. The Kubernetes API is commonly configured on TCP 6443, though endpoints and ports vary by platform. Open only necessary flows and restrict source ranges.

**Network ACLs and OS firewalls.** Security groups may permit traffic while a network ACL or host-level firewall on the target still blocks it. With stateful firewalls, return traffic is typically tracked by session; with stateless ACLs, ephemeral ports for return traffic must also be checked.

**Private connectivity.** When APIs or servers only have private addresses, the runner must run inside a network with a route to the endpoint or traverse an approved VPN/private connectivity path. A public Internet-hosted runner generally cannot directly reach private VPC addresses without private connectivity in place.

**Egress.** Many runners require outbound connectivity to download providers, modules, images, and artifacts, and to call APIs. If the environment restricts outbound traffic, define the required list of services and how they are accessed via a proxy or internal mirror. Some systems also require inbound access from the runner to servers for SSH/WinRM management; do not open inbound access more broadly than required.

### Example Connectivity Matrix

| Source | Destination | Common protocol/port | Purpose |
|---|---|---|---|
| IaC runner | Cloud provider API | HTTPS/TCP 443 | Resource management |
| IaC runner | State backend | HTTPS/TCP 443 | Read/write state, service-based locking |
| IaC runner | Module/provider registry | HTTPS/TCP 443 | Download dependencies |
| IaC runner | Git or artifact server | HTTPS/TCP 443 or SSH/TCP 22 | Fetch code and artifacts |
| IaC runner | Linux target | SSH/TCP 22 | Configuration management |
| IaC runner | Windows target | WinRM HTTPS/TCP 5986 | Configuration management |
| IaC runner | Kubernetes API | HTTPS, typically TCP 6443 | Cluster resource management |
| Runner or workload | DNS resolver | UDP/TCP 53 | Domain name resolution |

These are common baseline values to guide verification, not a port-opening checklist for every system. Endpoints, ports, IP ranges, and protocols must be verified against the specific platform, network architecture, and organizational policy.

## 3. DNS: Resolving Target Hostnames Correctly

IaC usually configures endpoints using hostnames rather than fixed IPs. For example, providers call cloud provider domain names, state backends use object storage hostnames, and internal servers may be addressed via names in a private DNS zone.

If DNS fails, connections fail before reaching TLS or authentication.

### Common DNS Issues

- **Unreachable resolver:** the runner cannot send queries to the configured DNS server.
- **Missing records:** the hostname lacks an A or AAAA record, or an internal name has not been registered.
- **Split-horizon DNS:** the same hostname returns different addresses depending on the network or resolver. A runner outside the VPC might receive a public IP when a private IP is needed.
- **Unassociated private hosted zone:** the internal zone exists but is not linked to the appropriate VPC or resolver.
- **Incorrect DNS forwarding:** queries for internal domains are not forwarded to the authoritative DNS server.
- **Wrong search suffix or hostname:** short names get appended with an unexpected suffix, resolving to the wrong endpoint.
- **IPv4/IPv6 mismatch:** DNS returns both A and AAAA records, but the runner only has a working path for one address family.
- **TTL and caching:** a record recently changed, but the resolver or process still holds stale results.

### Checking DNS

On Windows, you can use:

~~~powershell
Resolve-DnsName api.example.internal
nslookup api.example.internal
~~~

On Linux:

~~~bash
getent hosts api.example.internal
dig api.example.internal A
dig api.example.internal AAAA
~~~

Test from the exact environment running IaC. If the runner runs inside a container, run the query from inside that container; host DNS may differ from what the container sees. For per-job CI runners, test within the actual job or corresponding execution image.

DNS results should be compared against the design: private endpoints must return addresses routable from the runner; public endpoints must resolve properly and have an egress path. Do not replace hostnames with hardcoded IPs just to bypass DNS errors if the service relies on multiple IPs, load balancers, CDNs, or TLS SNI.

## 4. Proxy: Accessing the Internet Through an Intermediary

In corporate networks, runners may not be permitted to connect directly to the Internet. HTTP/HTTPS proxies are used to forward requests to external endpoints.

Many tools and libraries accept proxy configuration via environment variables. Common names include:

- HTTP_PROXY and http_proxy for HTTP requests.
- HTTPS_PROXY and https_proxy for HTTPS connections.
- NO_PROXY and no_proxy to specify hostnames or addresses that bypass the proxy.

Example on Linux:

~~~bash
export HTTPS_PROXY="http://proxy.example.internal:8080"
export HTTP_PROXY="http://proxy.example.internal:8080"
export NO_PROXY="localhost,127.0.0.1,.internal.example"
~~~

Supported variable names and case precedence depend on the specific tool or library. Some programs parse NO_PROXY differently, especially regarding CIDRs, wildcards, and leading-dot domains. Check the documentation for the specific runtime and tool.

### How Does HTTPS Over an HTTP Proxy Work?

For HTTPS, the client typically asks the proxy to establish a TCP tunnel using the CONNECT method to the destination hostname and port. A TLS handshake is then performed through that tunnel. The proxy may simply forward encrypted traffic, or in some enterprise environments perform policy-driven TLS inspection.

If the proxy requires authentication, proxy credentials must be supplied via a secret store or secure runner mechanism. Do not write usernames/passwords into repositories, log files, or command lines that might be persisted.

### Common Proxy Issues

- Proxy hostname cannot be resolved or proxy port is unreachable.
- Runner does not inherit proxy environment variables inside the job or container.
- NO_PROXY contains hostnames that do not match the actual endpoints.
- Proxy denies CONNECT to the destination domain or port.
- Proxy requires authentication, but credentials are expired or missing.
- The tool downloading providers/modules uses a different proxy configuration than the tool calling cloud APIs.
- TLS inspection replaces the server certificate with one signed by an internal CA, which the runner does not yet trust.

Do not add entire domains to NO_PROXY merely to make a command succeed. Identify which endpoints require direct access, why bypass is needed, and restrict exceptions according to network policy.

## 5. TLS Certificates and Trust Chains

HTTPS protects data in transit between the runner and the endpoint while verifying server identity via digital certificates. A TLS connection succeeds only if the client can verify the certificate and match the hostname.

A server certificate typically includes:

- A Subject Alternative Name (SAN) containing the hostname the client is connecting to.
- An unexpired validity period.
- A signature verifiable through a trusted CA chain.
- Algorithms and key sizes compliant with security policy.
- A complete intermediate certificate chain so the client can build a trust path to a root CA.

### Common Certificate Errors

**Unknown CA or self-signed certificate.** The endpoint uses an internal CA or self-signed certificate not yet trusted by the runner's trust store. Obtain the CA certificate from a trusted source and install it into the appropriate trust store.

**Hostname mismatch.** The client connects to a hostname absent from the certificate's SAN. This may result from a misconfigured endpoint, a proxy altering the target, or a certificate issued for a different name.

**Certificate expired or not yet valid.** The certificate has expired or the system clock is inaccurate. Check both the runner's date/time and the certificate issuance lifecycle.

**Missing intermediate certificate.** The server does not send the full certificate chain needed for client verification. Configure the server/proxy to serve the complete chain.

**TLS inspection.** Enterprise proxies decrypt and re-encrypt HTTPS sessions using an internal CA. The runner must trust the enterprise CA under an approved policy; never disable certificate verification to bypass errors.

**Incompatible TLS version or cipher.** Client and server share no common TLS version or cipher suite allowed by policy. Upgrade runtimes, libraries, or endpoints to supported configurations rather than arbitrarily lowering security settings.

### Installing an Internal CA for Runners

If an organization uses an internal CA, the standard process typically involves:

1. Obtaining the CA certificate from the official distribution channel of the security or PKI team.
2. Verifying the fingerprint or signature per organizational procedure.
3. Installing the CA into the OS trust store or the container image used by the runner.
4. Restarting necessary processes if the runtime caches the trust store.
5. Re-testing the TLS connection to the endpoint.
6. Managing the CA lifecycle: renewal, rotation, revocation, and runner image updates.

Some runtimes or SDKs use separate trust stores. For example, Java applications may use a Java truststore; containers may require installing the CA into the image; some Python libraries may use a separate CA bundle. Variables like SSL_CERT_FILE or REQUESTS_CA_BUNDLE only affect libraries that support them, not every tool globally. Verify the actual runtime used by Terraform/providers or scripts.

## 6. Mutual TLS and Client Certificates

In some environments, the server requires the client to present a certificate for authentication. This mechanism is called mutual TLS (mTLS). In that case, the runner needs:

- A client certificate issued for the appropriate workload or identity.
- The corresponding private key.
- A CA chain to verify the server and/or client as configured.
- Configuration instructing the application to present the certificate/key when connecting.
- Processes for protecting, rotating, and revoking keys.

Private keys must not be committed to Git or baked into shared images. Retrieve keys from a secrets manager, secure file store, or organization-approved workload identity mechanism. Restrict key read permissions per job and securely delete temporary files after use.

mTLS does not replace authorization. A certificate can authenticate the client's identity, but the API must still verify which resources that identity is permitted to act upon.

## 7. Connecting to Different Endpoint Types in IaC Workflows

### Cloud Provider APIs

Terraform providers typically call vendor APIs over HTTPS. The runner needs to resolve the API hostname, have an appropriate egress route or proxy, trust the certificate, and hold valid credentials. For private API endpoints, the runner must run inside a network or private connection that can route to that endpoint.

### State Backends and Locking

Remote backends must be reachable right during Terraform initialization or execution. For example, an object storage backend may need bucket read/write permissions, while locking may rely on a companion service or built-in backend locking. A runner might be able to call cloud APIs yet still fail initialization because the state backend is unreachable.

State contains critical information and sometimes sensitive values. Connections to the backend must use TLS, least privilege, encryption at rest, and proper locking. Never route state over an insecure channel to work around connectivity failures.

### Registries and Module/Provider Sources

The terraform init command can download providers and modules from registries or Git sources. The runner needs access to the required hostnames, a valid trust chain, and read access to private repositories if applicable. Egress-restricted environments can use an organization-configured provider mirror or private registry.

If providers are cached on a personal machine while a clean CI runner lacks a cache, the pipeline can fail when downloading dependencies. Test registry reachability in the actual CI environment.

### Linux and Windows Servers

Ansible or configuration management tools need connectivity to target machines. Linux typically uses SSH; Windows may use WinRM. Verify DNS, routes, firewalls, ports, SSH host keys or WinRM certificates, and account permissions. If the runner sits outside the private network, a self-hosted runner in the appropriate subnet, a VPN, or a bastion may be required by the security design.

### Kubernetes API

The runner needs to resolve the cluster endpoint, have a network route to the control plane, and trust the API server's certificate. Once TLS connects, the tool also needs an appropriate kubeconfig or workload identity and RBAC permissions for the requested operations. If the cluster is private, the runner must be placed in a network able to reach the endpoint or use an approved private connection.

## 8. Layer-by-Layer Connectivity Troubleshooting

When an IaC command fails, test from lower layers up to higher layers to isolate the root cause. Run checks from the exact runner, container, or execution agent performing the work.

### Step 1: Check DNS

~~~powershell
Resolve-DnsName api.example.internal
~~~

Or on Linux:

~~~bash
dig api.example.internal
~~~

If DNS fails, check the resolver, zones, forwarding, suffixes, and A/AAAA results.

### Step 2: Check TCP to the Endpoint

On Windows:

~~~powershell
Test-NetConnection api.example.internal -Port 443
~~~

On Linux you can use:

~~~bash
nc -vz api.example.internal 443
~~~

TCP success only confirms a connection can be established to the port; it does not prove TLS, authentication, or API permissions work.

### Step 3: Check HTTPS and Proxy

~~~bash
curl -v --connect-timeout 10 https://api.example.internal/
~~~

Observe the resolved hostname, target IP, proxy used, CONNECT result, and any TLS errors. An API endpoint may return HTTP 401 or 403 if the request lacks credentials; that still proves DNS, TCP, and TLS succeeded far enough to receive an HTTP response.

Do not pass tokens, passwords, or Authorization headers in commands that might be recorded in shell history or CI logs. When authentication is needed, use the runner's secret injection mechanism.

### Step 4: Check the Certificate Chain

~~~bash
openssl s_client \
  -connect api.example.internal:443 \
  -servername api.example.internal \
  -showcerts
~~~

Check the subject/SAN, issuer, validity period, and intermediate chain. The servername option ensures SNI sends the right hostname when an endpoint serves multiple certificates on the same IP address.

### Step 5: Test the Tool in the Exact Execution Context

Run init or the corresponding check command inside the actual job:

~~~bash
terraform init
terraform plan
~~~

If DNS, TCP, and TLS all succeed yet Terraform returns errors, check credentials, IAM/RBAC permissions, custom endpoints, backend configuration, provider versions, and platform policies next. Do not assume every connection error is an auth error or vice versa.

## 9. Organizing Consistent Execution Environments

The same IaC code can run on personal laptops, hosted runners, self-hosted runners, containers, or remote execution agents. Each environment has different DNS, routes, proxies, trust stores, and access permissions. Therefore, do not test solely on a laptop and conclude a production pipeline will connect successfully.

A standardized execution environment should define:

- **Execution location:** where the runner runs, in which subnet, container image, or remote agent.
- **Network path:** target endpoints, routes, firewalls, VPNs, private endpoints, and proxies.
- **DNS behavior:** resolvers, private zones, forwarding, search domains, and IPv4/IPv6 handling.
- **Trust configuration:** CA bundles, trust stores, client certificates, and rotation schedules.
- **Identity:** workload identity, temporary credentials, and permissions for providers, backends, and targets.
- **Dependency access:** registries, Git, artifact stores, provider mirrors, and caches.
- **Observability:** connection logs, DNS/TCP/TLS timings, HTTP errors, and audit trails without exposing secrets.

With containerized runners, CA, proxy, and DNS configurations must be injected into the container or image itself. Host machine configurations are not automatically inherited in full. If a container uses a separate network namespace, routes and DNS may differ from the host.

In CI/CD, a read-only preflight step can verify DNS, TCP, TLS, and reachability of mandatory endpoints before running plan/apply. This step should use the same image and network context as the IaC job. Results can explicitly log which endpoints passed, which failed, and which layer requires further inspection.

## 10. Security When Opening Connectivity

Being able to connect does not mean access should be opened without restriction. Every network path needs a clear purpose and scope.

- Allow the runner to reach only the required hostnames, subnets, and ports.
- Prefer private endpoints or private links for sensitive APIs and servers when supported by the architecture.
- Use controlled proxies or egress gateways when the organization requires centralized outbound traffic.
- Enforce TLS with hostname verification and complete CA chains.
- Never disable certificate validation or bypass TLS errors in real environments.
- Never store proxy passwords, client private keys, or API tokens in repositories, images, or logs.
- Use short-lived credentials or workload identity when supported by the platform.
- Assign separate permissions for plan/read and apply/write where appropriate.
- Record audit logs for firewall, route, DNS, CA, and proxy changes.
- Monitor certificate expiration dates and test renewal procedures before certificates expire.

If a proxy performs TLS inspection, trusting the proxy's CA must be a controlled organizational decision. Do not install an unknown CA into a trust store just to silence connection errors.

## 11. Common Mistakes

**Testing connectivity on a personal machine without testing the CI runner.** Personal machines have VPNs, internal DNS, and pre-installed CAs that hosted runners lack. Always test from the actual execution environment.

**Opening ports while forgetting routes or DNS.** A firewall rule does not create a network route and does not make hostnames resolve automatically. Check DNS, routing, firewalls, and TCP in order.

**Configuring proxy on the host while the job misses it.** Containers or runner processes have isolated environments. Verify proxy variables in the exact execution context without printing credential-bearing values to logs.

**Omitting NO_PROXY for internal endpoints.** Requests to private APIs or metadata services may be routed through a proxy unable to reach those addresses. Add only necessary exceptions and verify how the tool parses domain suffixes/CIDRs.

**Using IPs instead of hostnames to bypass DNS.** TLS may require SNI and SAN matching the hostname; services may also use load balancers or multiple IPs. Fix DNS or routing properly rather than hardcoding unsupported IPs.

**Disabling certificate checks.** Skipping TLS verification hides CA, hostname, or proxy inspection errors and weakens security. Install the proper CA, fix the hostname, or configure the chain.

**Confusing TLS errors with credential errors.** Certificate errors happen before the API checks permissions. Conversely, HTTP 401/403 responses indicate traffic reached the service, meaning identity or permissions need attention.

**Checking only cloud APIs while forgetting backends and registries.** Terraform may reach provider APIs yet still fail at terraform init because it cannot reach the state backend, Git, or provider registry. List endpoints per stage.

**Putting private keys or proxy passwords into logs.** Diagnostic logs may be retained long-term and read by many people. Mask sensitive data, use secret injection, and restrict log access.

## 12. Takeaways

For IaC to reach target systems, the runner needs proper network routing, accurate DNS resolution, correctly configured proxies, and complete TLS trust. Only after these layers work can the target system authenticate identity and evaluate operation permissions.

Maintain an endpoint inventory covering provider APIs, state backends, registries, Git, secrets managers, and target servers/clusters. Troubleshoot from the exact runner or container in order: DNS, TCP, proxy, TLS, and then authentication and authorization. Keep connectivity scoped to the minimum required, protect CAs and private keys, and embed preflight checks into CI/CD to catch discrepancies between development and real execution environments early.
