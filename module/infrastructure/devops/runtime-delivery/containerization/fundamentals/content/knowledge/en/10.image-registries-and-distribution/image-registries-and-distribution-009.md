# TLS Verification, Proxies, and Connecting to Registries in Internal Networks

> **Chapter:** Controlled Image Registries and Distribution

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. In enterprise environments, images are typically stored in an internal registry to control publishing sources, access permissions, and distribution flows. Connections to the registry must be properly configured across DNS, networking, TLS, proxies, and authentication.

TLS protects HTTPS connections and verifies the identity of the registry server. Proxies help nodes or builders reach registries over permitted network paths. Registry login mechanisms determine which users or workloads may pull and push images. These are distinct layers that must be configured and tested separately to avoid confusing certificate errors, network path issues, and access permission failures.

## 1. Architecture for Connecting to an Internal Registry

An internal registry may be deployed directly on a corporate network or placed behind a reverse proxy, load balancer, or gateway. Docker Engine, containerd, or BuildKit needs access to the registry endpoint to fetch base images, pull deployment images, and push new images.

Typical connection flow:

```mermaid
flowchart LR
    A["Developer / CI"] --> B["Docker CLI / BuildKit"]
    B --> C["Docker Engine or node runtime"]
    C --> D["Internal DNS and routing"]
    D --> E["Proxy if configured"]
    E --> F["TLS endpoint / reverse proxy"]
    F --> G["Private image registry"]
    G --> H["Image manifests and blobs"]
```

In some setups, proxies are bypassed for internal registries and nodes connect directly. In others, the proxy performs an HTTP CONNECT tunnel to forward TLS to the registry. When TLS terminates at a reverse proxy, the proxy must forward requests to the registry backend using a supported configuration.

Components to identify before configuring:

- **Registry hostname and port:** e.g., `registry.corp.example` or `registry.corp.example:5000`.
- **DNS:** hostname must resolve to the correct endpoint address from the node running the runtime or builder.
- **TLS certificate:** certificate must be valid, have a SAN matching the hostname, and chain to a CA trusted by the client.
- **Proxy:** identify the proxy endpoint, proxy authentication method, and hostnames to place in `NO_PROXY`.
- **Registry authentication:** identify the account, token, robot account, or identity mechanism granted permissions.
- **Network policy:** permit connections to the proxy or registry on the right port, and allow the registry backend to reach its storage and authentication services.

When Docker Engine runs on a remote host, pull/push operations execute via the remote daemon. CA and proxy settings must take effect in the environment actually making the connection. Installing a certificate on a laptop controlling Docker does not automatically make a server-side daemon trust the registry.

## 2. Distinguishing TLS, Registry Auth, and Proxy Auth

These three mechanisms often appear together yet serve different purposes.

| Mechanism | Question answered | Example |
|---|---|---|
| TLS server authentication | Is the client connecting to the genuine registry server? | Verify server cert signed by a trusted CA and SAN matches hostname |
| Registry authentication | Is the user or workload allowed to pull/push? | Docker login, bearer token, robot account |
| Proxy authentication | Is the client permitted to use the proxy? | Proxy requires separate credentials or auth info |

An HTTPS connection can pass TLS verification yet still receive `401 Unauthorized` or `403 Forbidden` from the registry due to missing login credentials or permissions. Conversely, valid login credentials cannot fix an untrusted certificate error.

TLS provides encryption, data integrity, and endpoint identity verification per certificate policy. When mutual TLS (mTLS) is used, the registry or reverse proxy may also require the client to present a client certificate to verify client identity. mTLS does not replace repository authorization policies; the system still needs to determine which images the client may pull or push.

Never transmit passwords, tokens, or private keys over unencrypted HTTP connections. Never place credentials inside registry URLs, Dockerfiles, or command logs.

## 3. What Must a Registry TLS Certificate Satisfy?

### 3.1. Server Certificate and Hostname

When a client connects to `registry.corp.example`, it checks whether the server certificate represents that hostname. DNS names must be declared in the certificate's Subject Alternative Name (SAN). Placing the hostname only in the Common Name may fail modern client hostname verification rules.

If the registry is accessed on a custom port, the port is not placed in the SAN; the SAN verifies the hostname or IP, while the port is part of the connection endpoint.

Example endpoints:

```text
https://registry.corp.example
https://registry.corp.example:5000
```

Certificates must be issued for the exact hostname. If clients connect via another DNS alias, that alias must also appear in the SAN, or clients must use the certified hostname.

### 3.2. Certificate Chain and CA

Typically, the registry sends its server certificate along with any required intermediate certificates. The client builds a chain from the server certificate to a root CA trusted in the client's trust store.

A chain may look like:

```text
Root CA (trusted by client)
  └── Intermediate CA
        └── Registry server certificate
```

If a reverse proxy sends only the leaf certificate without intermediate certificates, some clients fail to construct the trust chain. Configure the endpoint to serve the complete intermediate chain. Clients usually only need to trust the appropriate root CA; do not turn leaf certificates into trusted CAs arbitrarily.

In internal environments, organizations may use a private CA to sign registry certificates. That internal CA must be distributed securely to the exact nodes or builders accessing the registry. Never download an unverified CA file and install it into a trust store.

### 3.3. Validity Period and System Time

Certificates have start and expiration timestamps. If a node's clock is skewed, clients may reject a certificate as not yet valid or expired. Servers and nodes should synchronize time via NTP or the organization's time management service.

Before replacing a certificate, verify:

- `notBefore` and `notAfter`.
- Whether SAN contains the hostname clients use.
- Issuer and intermediate chain.
- Extended Key Usage appropriate for server authentication.
- Whether the new certificate has been deployed consistently across all endpoints behind a load balancer.

## 4. Testing TLS from a Linux Node

Before configuring Docker or containerd, test the registry endpoint directly from the runtime node. The following commands assume `curl` and OpenSSL are available.

### 4.1. Testing the v2 API over HTTPS

```bash
curl -i https://registry.corp.example/v2/
```

The Registry Distribution v2 API normally returns `200 OK` if unauthenticated access is permitted on this path, or `401 Unauthorized` with a challenge if login is required. Both responses show that DNS, TCP, and TLS are working; inspect headers and body to determine the next authentication step.

If a certificate verification error occurs, do not troubleshoot registry login credentials yet. Resolve the trust chain, SAN, validity, and hostname first.

If the registry uses a custom port:

```bash
curl -i https://registry.corp.example:5000/v2/
```

### 4.2. Testing a Private CA with `curl`

If the internal CA is not yet in the OS trust store, specify the CA for the test:

```bash
curl --cacert /etc/registry-ca/corp-root-ca.crt \
  -i https://registry.corp.example/v2/
```

If it succeeds with `--cacert` but fails without it, the default environment trust store likely lacks the required CA. This is a diagnostic test; Docker Engine or containerd still needs trust configured individually per the runtime in use.

Never use `curl -k` or `--insecure` to turn an unverified connection into a production setup. That option skips certificate verification and masks the underlying issue needing remediation.

### 4.3. Inspecting Certificates and SNI with OpenSSL

```bash
openssl s_client \
  -connect registry.corp.example:443 \
  -servername registry.corp.example \
  -showcerts \
  -verify_return_error </dev/null
```

`-servername` sends SNI so a reverse proxy or load balancer selects the right virtual host and certificate. Omitting SNI on a multi-hostname endpoint may return a mismatched default certificate.

To inspect validity dates and SANs of a saved certificate:

```bash
openssl x509 -in registry.crt -noout -subject -issuer -dates -ext subjectAltName
```

Cross-check the output against the hostname used by Docker or containerd.

## 5. Installing an Internal CA for Docker Engine on Linux

Docker Engine must trust the CA that issued the registry certificate. On Linux, Docker supports a per-registry certificate directory:

```text
/etc/docker/certs.d/
└── registry.corp.example/
    └── ca.crt
```

If the registry uses a non-default port, the directory name must include both hostname and port:

```text
/etc/docker/certs.d/
└── registry.corp.example:5000/
    └── ca.crt
```

Place the appropriate CA certificate in `ca.crt`. Example:

```bash
sudo install -d -m 0755 /etc/docker/certs.d/registry.corp.example
sudo install -m 0644 corp-root-ca.crt \
  /etc/docker/certs.d/registry.corp.example/ca.crt
```

Ensure the CA certificate file uses PEM format and verify its fingerprint from a trusted administrative source. Docker Engine must be restarted if trust or configuration changes require a restart in your environment; follow node operating procedures.

Verify:

```bash
sudo systemctl restart docker
docker pull registry.corp.example/team/base-image:1.0
```

The directory name must match the exact endpoint Docker uses, including port if applicable. With Docker Desktop, the daemon runs inside a Desktop-managed backend environment; do not assume Linux paths on a Windows/macOS host are used directly by the daemon. Configure CAs via the documentation and settings UI of your Docker Desktop version.

### 5.1. Client Certificates for mTLS

If the registry requires a client certificate, Docker can use a certificate and private key placed inside the registry's certificate directory. Example structure:

```text
/etc/docker/certs.d/registry.corp.example/
├── ca.crt
├── client.cert
└── client.key
```

- `ca.crt` is the CA used to verify the server certificate.
- `client.cert` is the client certificate.
- `client.key` is the corresponding private key.

Filenames and extensions matter: CA certificate uses `.crt`; client certificate uses `.cert`; private key uses `.key`. Protect the private key with least-privilege permissions accessible only to the required account or process. Never commit private keys to source repositories, build contexts, or images.

mTLS and registry login can be used simultaneously. The client certificate authenticates the connection at the TLS layer; the registry can still require a bearer token or check repository permissions at the application layer.

## 6. Configuring Trust for containerd

Kubernetes nodes or container platforms may use containerd instead of Docker Engine. In that case, placing a CA in `/etc/docker/certs.d` does not automatically configure trust for containerd.

containerd supports per-registry configuration via a `certs.d` directory and `hosts.toml` file. Example structure:

```text
/etc/containerd/certs.d/
└── registry.corp.example:5000/
    ├── hosts.toml
    └── corp-root-ca.crt
```

Example `hosts.toml`:

```toml
server = "https://registry.corp.example:5000"

[host."https://registry.corp.example:5000"]
  capabilities = ["pull", "resolve", "push"]
  ca = ["/etc/containerd/certs.d/registry.corp.example:5000/corp-root-ca.crt"]
```

`server` defines the primary registry endpoint. The `host` block describes the endpoint used and the capabilities permitted to the client. Enable `push` only on nodes or environments that genuinely need to push. The CA file path must exist and be readable by the containerd process.

Configure containerd so `config_path` points to the `certs.d` directory. Plugin configuration locations and syntax may differ across containerd 1.x, 2.x, and Kubernetes distributions; inspect the running version's configuration before editing. After updating, restart containerd per node maintenance procedures and verify pulling with the runtime or corresponding CRI tool.

Example check from a CRI node:

```bash
sudo crictl pull registry.corp.example:5000/team/base-image:1.0
```

If the cluster uses separate credentials, configure image pull secrets or a credential provider per Kubernetes mechanics. CA trust and registry credentials are two separate configurations.

## 7. Configuring a Proxy for the Docker Daemon

In corporate networks, the Docker daemon may need an HTTP proxy to reach registries or external services. Proxy settings in a user's interactive terminal are not automatically inherited by the `dockerd` system service.

On Linux using systemd, create a drop-in file for the Docker service:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.corp.example:3128"
Environment="HTTPS_PROXY=http://proxy.corp.example:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.corp.example,registry.corp.example"
```

Common file location:

```text
/etc/systemd/system/docker.service.d/http-proxy.conf
```

After saving the config, reload systemd and restart Docker:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
systemctl show --property=Environment docker
```

`HTTPS_PROXY` can commonly point to an HTTP proxy URL used to establish a CONNECT tunnel to HTTPS targets. Use the exact endpoint and scheme provided by the corporate proxy. Never assume every proxy uses the same port or authentication method.

If the proxy requires authentication, avoid putting plaintext passwords in world-readable files. Use OS secret mechanisms and strict file permissions. Never bake proxy credentials into Dockerfiles or images.

### 7.1. Distinguishing Daemon Proxy from Build Process Proxy

There are at least two distinct traffic paths:

- **Daemon/runtime pulling or pushing images:** Docker Engine needs a proxy to reach registries during pull/push.
- **Commands running during a build stage:** processes like `apt`, `npm`, `pip`, or `curl` inside `RUN` may need a proxy to fetch dependencies.

Daemon proxy settings do not guarantee every `RUN` process inside a build container automatically receives proxy configuration. Conversely, passing proxy variables to build steps does not configure the daemon's own registry connection path.

BuildKit supports predefined build arguments for proxies where appropriate. Proxy configuration for a builder depends on whether the builder is local or remote and on the worker environment. When using a remote BuildKit, verify proxy and CA settings on the worker machine executing builds.

Never hardcode proxy URLs containing credentials into `ARG` or persistent `ENV` instructions inside Dockerfiles or layers. Use build secrets or securely managed builder proxy configurations.

## 8. `NO_PROXY` and Accessing Internal Registries

`NO_PROXY` lists hosts or domains that clients connect to without going through the proxy. If an internal registry requires direct access yet its hostname is missing from this list, requests may be routed to the proxy and fail because the proxy cannot resolve internal DNS or lacks routes to private addresses.

Example:

```ini
NO_PROXY=localhost,127.0.0.1,registry.corp.example,.corp.example
```

Support for domain suffixes, IPs, CIDRs, or ports can vary across HTTP libraries, runtimes, and operating systems. Verify how the specific client interprets `NO_PROXY`. Do not rely on a sample string without testing actual requests.

If the registry uses a custom port, verify whether the client requires hostname plus port in `NO_PROXY`. When a registry has multiple hostname aliases, include the exact names used in image references.

Common issues:

- Proxy variables set in the terminal but missing from `dockerd`'s environment.
- `NO_PROXY` omits the internal registry hostname.
- `NO_PROXY` uses a domain suffix incompatible with the client's matching rules.
- Node DNS resolves the hostname differently from the developer workstation's DNS.
- The proxy resolves the hostname on the client's behalf, leaving the proxy unable to reach the internal network zone.
- The registry uses an IP address in image references while the certificate contains only DNS SANs.

To trace the path, inspect service environment variables, proxy logs, DNS resolution, and direct connectivity from the runtime node itself.

## 9. Reverse Proxies and Registries in Internal Networks

Registries often sit behind Nginx, HAProxy, an ingress controller, or a load balancer to terminate TLS, enforce policies, and forward requests. Both the client-to-proxy and proxy-to-registry paths must be verified.

A reverse proxy configuration must ensure:

- The internal endpoint's TLS certificate has a SAN matching the registry hostname.
- The complete intermediate certificate chain is served.
- The `Host` header and required forwarding headers are preserved accurately.
- The `Authorization` header or authentication challenge flow is forwarded as designed.
- Large request bodies and chunked uploads are supported.
- Timeouts are long enough for transferring large blobs.
- The reverse proxy does not alter or mis-cache manifests and blob contents.
- The `/v2/` API path is routed cleanly to the registry.

Illustrative general configuration for Nginx:

```nginx
server {
    listen 443 ssl;
    server_name registry.corp.example;

    ssl_certificate     /etc/nginx/tls/registry-fullchain.crt;
    ssl_certificate_key /etc/nginx/tls/registry.key;

    client_max_body_size 0;

    location /v2/ {
        proxy_pass http://registry-backend:5000;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 900s;
        proxy_send_timeout 900s;
        proxy_request_buffering off;
    }
}
```

This is an illustrative snippet, not a complete production configuration. Adjust TLS policies, authentication, logging, rate limits, timeouts, and backend protection according to real architecture. If the reverse proxy enforces its own authentication, ensure it remains compatible with the Registry API and token challenge flow.

When TLS terminates at the reverse proxy, evaluate whether traffic from the proxy to the registry backend needs encryption and verification. In sensitive networks, use internal TLS or mTLS on both hops. Never assume the backend network is automatically secure merely because client-to-proxy uses HTTPS.

## 10. Logging In and Pulling/Pushing Images via the Registry

Once DNS, networking, and TLS work, users or CI must authenticate with the registry using the assigned mechanism.

Log in:

```bash
docker login registry.corp.example
```

With a custom port:

```bash
docker login registry.corp.example:5000
```

Do not pass passwords via command-line flags because they can end up in shell history or process listings. When entered interactively, Docker can save credentials in a credential store or client config depending on environment. For CI, use a secret store and least-privilege tokens.

Tag the local image with the registry address:

```bash
docker tag web-service:1.0 \
  registry.corp.example/team/web-service:1.0
```

Push:

```bash
docker push registry.corp.example/team/web-service:1.0
```

Pull:

```bash
docker pull registry.corp.example/team/web-service:1.0
```

An image reference includes registry hostname, namespace or project, repository, and tag. If the registry hostname is omitted, Docker may default to a public registry. For internal images, always use full references to avoid pushing or pulling from the wrong source.

A successful login does not mean the account has permissions on every repository. Registries can separate pull and push permissions per project, namespace, repository, or tag policy. Use dedicated robot accounts or CI tokens with tailored permissions and expirations.

## 11. Proxy and TLS with Docker Desktop or Remote Builders

Docker Desktop runs Docker Engine inside a managed backend environment. Proxy, CA, and network configurations in that backend can differ from the host OS's trust store and proxy settings. Use the proxy and certificate settings supported by your Docker Desktop version, then restart the backend if needed.

With a remote Docker context:

```bash
docker context show
docker info
```

The context reveals which daemon the CLI controls. If the daemon resides on a remote Linux server, configure CAs and proxies on that server. Do not install a CA only on the client workstation assuming pulls will use the client's trust store.

With remote BuildKit, base images and build sources may be fetched from the worker rather than the client machine. CA, DNS, proxy, and routing must work on the worker. Identify which component actually performs the network request before adjusting configurations.

## 12. Deploying an Internal Registry with TLS

A deployment procedure can follow this sequence:

### Step 1: Identify Endpoints

Document hostname, port, DNS records, network addresses, the `/v2/` endpoint, and all nodes needing access. Use a consistent hostname across image references and certificates.

### Step 2: Issue and Deploy Certificates

Issue a valid server certificate with matching SANs and complete chain. Install the private key on the reverse proxy or registry endpoint with minimal permissions. Distribute the trusted root CA to all Docker Engine, containerd, or BuildKit worker nodes needing connectivity.

### Step 3: Verify Networking and TLS

From runtime nodes, verify DNS, TCP ports, `curl https://registry.../v2/`, and `openssl s_client` with SNI. If using a proxy, test along the intended path and verify `NO_PROXY`.

### Step 4: Configure Runtime Trust

For Docker Engine, place the CA in `/etc/docker/certs.d/<registry-host[:port]>/ca.crt`. For containerd, configure `certs.d` and `hosts.toml` for the running version. Restart or reload the service as required and confirm settings took effect.

### Step 5: Configure Proxies

Set `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` for the daemon or builder performing requests. Confirm proxies do not block TLS CONNECT, do not perform unauthorized certificate interception, and allow large blob transfers.

### Step 6: Configure Identities

Create dedicated robot accounts or tokens for CI/runtimes. Grant pull or push permissions as needed. Use a credential helper or secret store to safeguard authentication data.

### Step 7: Test Pull and Push

Log in, pull a test image, tag it, and push to an authorized repository. Then pull it from another node to validate the distribution path and caching.

### Step 8: Manage Certificate and Secret Lifecycles

Track expiration dates, schedule renewals, and update CAs and client certificates through controlled rollouts. Plan certificate rotation without disrupting running nodes.

## 13. Troubleshooting by Symptom

| Symptom | Possible cause | Where to check |
|---|---|---|
| `x509: certificate signed by unknown authority` | Node does not trust the CA or intermediate is missing | Check CA trust store and server chain |
| `certificate is valid for ..., not ...` | Hostname does not match SAN | Check image reference, DNS alias, and SAN |
| `certificate has expired` | Certificate expired or clock is skewed | Check `notAfter` and clock synchronization |
| `no such host` | DNS resolution failed | Check resolver on the node performing the pull |
| `connection refused` | Wrong port or service not listening | Check listener, firewall, and endpoint |
| `i/o timeout` | Route, firewall, proxy, or endpoint unresponsive | Check network path from the runtime node |
| `407 Proxy Authentication Required` | Proxy requires authentication | Check proxy credentials and daemon proxy config |
| `401 Unauthorized` | Not logged in or invalid token | Check login, token, and expiration |
| `403 Forbidden` | Identity lacks repository permissions | Check roles and pull/push policies |
| Pull works but push fails | Missing push permission or proxy upload limit | Check repository permissions and reverse proxy limits |
| `http: server gave HTTP response to HTTPS client` | Endpoint or proxy serves HTTP to an HTTPS client | Check scheme, port, and TLS termination config |
| Large blob upload fails | Proxy timeout, body size limit, or buffering | Check request body limits and timeouts |
| Docker works while containerd fails | CA/proxy configured for the wrong runtime | Check `certs.d`, `hosts.toml`, and containerd service |

### 13.1. Diagnostic Order

When pulling an image fails, inspect from the lowest layer upward:

1. **Endpoint naming:** are the hostname and port in the image reference right?
2. **DNS:** what address does the requesting node resolve the hostname to?
3. **TCP:** can the node open a connection to the proxy or registry?
4. **TLS:** are the chain, SAN, SNI, validity, and CA valid?
5. **Proxy:** does traffic go through the proxy as expected and is `NO_PROXY` right?
6. **Registry API:** what status and challenge does `/v2/` return?
7. **Authentication:** are credentials/tokens valid and unexpired?
8. **Authorization:** does the identity have permissions on the repository and action?
9. **Transfer:** do the proxy, load balancer, and storage handle large blobs or chunked uploads?

Never fix an unknown error by disabling TLS verification. A certificate error must be fixed at the CA, hostname, or chain; a `401` must be fixed at identity; a timeout requires investigating networking and proxies.

## 14. Insecure Shortcuts to Avoid

Some configurations make tests pass temporarily yet are unsuitable for operational environments:

- Adding registries to `insecure-registries` solely to bypass CA errors.
- Using `curl -k`, `--insecure`, or `skip_verify = true` in production.
- Using unencrypted HTTP for registries over untrusted networks.
- Sharing an admin account across developers, CI, and runtime nodes.
- Embedding passwords, tokens, or private keys in Dockerfiles, image layers, Git repositories, or logs.
- Granting push rights to workloads that only need pull.
- Deploying an overly broad root CA or installing CAs from unverified sources.
- Skipping hostname/SAN verification under the belief that connecting to an internal IP is enough.
- Letting proxies log URLs containing tokens or sensitive authentication data.

If you must test an HTTP endpoint or untrusted certificate inside an isolated lab, bound its scope, duration, and access; afterward, restore strict TLS verification. Production should always use HTTPS with trusted CAs and verified registry identities.

## 15. Managing Certificate and Credential Rotation

Certificates and credentials expire or can be revoked. Design update workflows to avoid interrupting pulls/pushes:

- Monitor expiration dates for server certificates, intermediate CAs, and client certificates.
- Distribute a new CA to nodes before endpoints begin serving certificates signed by it.
- During transitions, retain trust for both old and new CAs if policy permits.
- Update server certificates across every endpoint behind load balancers and test each hostname.
- Rotate client certificates or tokens before expiration, verifying permissions afterward.
- Revoke old credentials once workloads confirm using the new ones.
- Restrict read permissions on private keys and credential files; keep them out of logs or unprotected backups.

Never replace a CA or server certificate simultaneously everywhere without verifying all nodes, builders, and runtimes received the updated trust. An un-updated node can keep failing pulls even after developer workstations work.

## 16. Internal Registry Connectivity Verification Checklist

Before onboarding a registry into build and deployment workflows, verify:

- [ ] Registry hostname and port match across DNS, certificates, and image references.
- [ ] DNS and routing work from the exact nodes or builders performing pulls/pushes.
- [ ] Firewalls permit required registry or proxy ports.
- [ ] Server certificate is valid, SAN matches hostname, and chain is complete.
- [ ] Internal CA is installed for the right runtime: Docker Engine, containerd, or BuildKit.
- [ ] mTLS client certificates are configured if required by the registry.
- [ ] Daemon/builder proxy settings are configured separately from terminal proxy settings.
- [ ] `NO_PROXY` contains the right internal hostnames for direct connections.
- [ ] Registry API `/v2/` responds over HTTPS.
- [ ] Logins and tokens are stored in a secret store or credential helper.
- [ ] Pull/push permissions are scoped per repository and workload.
- [ ] Pulling, pushing, and uploading large blobs have been tested.
- [ ] Renewal workflows for CAs, server certificates, and credentials are defined.

## 17. Conclusion

Connecting to a registry on an internal network requires coordinating DNS, routing, TLS, proxies, and application authentication. TLS verifies endpoints and protects data in transit; internal CAs must be installed in the right runtime or builder; daemon proxies and `NO_PROXY` must reflect the real network path; and registry credentials must obey least privilege.

When troubleshooting failures, verify endpoints and DNS first, then TCP, TLS chain/SAN, proxy, Registry API, authentication, and authorization. Never disable certificate verification to paper over connection issues. Clear trust, credential, and certificate rotation practices help developers, CI, and deployment nodes pull and push images reliably and securely across enterprise networks.
