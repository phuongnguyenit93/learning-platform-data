# TLS, Certificate Verification, and Insecure Registry Risks

## 1. A Registry You Can "Log Into" May Still Be Untrustworthy

Imagine a DevOps team builds an internal container registry to store images for a payment service. A developer workstation runs `pull` successfully, but Kubernetes reports `x509: certificate signed by unknown authority`. To meet a deployment deadline, an administrator adds the registry address to the **insecure registries** list on the nodes. Pulls start working; the team thinks the problem is solved.

In reality, that step may have turned a **certificate trust configuration error** into a **vulnerability in the image distribution channel**. When a client accepts a certificate without proper verification, a compromised network point or spoofed endpoint can cause the client to send credentials to an untrusted destination or receive data from a different registry than intended. If plain HTTP is used, registry data and authentication credentials can traverse the wire without TLS protection.

For the container supply chain, the registry is the artifact distribution link between:

~~~text
Developer / CI build
       |
       v
Registry API + authentication service
       |
       v
Manifest, config, layer blobs, SBOM, signatures, attestations
       |
       v
Kubernetes nodes / container runtime
       |
       v
Workload containers
~~~

To protect this chain, you must distinguish **protecting the connection with TLS**, **verifying the exact identity of the server**, **registry authentication/authorization**, and **verifying image provenance/signatures/content**. They are related, but do not replace one another.

This lesson belongs to the **Protecting the Registry** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Its content connects directly with image building, secrets management, vulnerability scanning, SBOMs, artifact signing, Pod/Kubernetes policies, runtime monitoring, and incident response.

> **Core principle:** An "encrypted connection" is not enough if the client does not verify the **right server**, and "valid TLS" is not enough to prove the **image is safe and created by the right publisher**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Describe how TLS provides confidentiality, integrity, and server authentication in OCI image pull/push flows.
2. Explain CAs, root/intermediate certificates, certificate chains, SANs, hostname validation, validity periods, and SNI.
3. Distinguish valid HTTPS, TLS with untrusted certificates, plain HTTP, and configurations that disable TLS verification.
4. Diagnose common errors: unknown authority, hostname mismatch, expired/not yet valid, incomplete chain, proxy, and authentication 401.
5. Configure trust in a private CA for the **right component**: Docker Engine, rootless/Desktop, containerd/CRI, BuildKit, CI jobs, and registry auth endpoints.
6. Explain why Kubernetes `imagePullSecrets` cannot fix TLS trust errors on a node.
7. Design secure-by-default behavior without using insecure registries in production.
8. Practice creating a lab CA, checking SANs/certificate chains, standing up an HTTPS registry on localhost, and safely testing verification failures.
9. Build checklists for certificate rotation, monitoring, admission/security policies, and runbooks when MITM or credential exposure is suspected.

## 2. Identifying Assets, Adversaries, and Trust Boundaries

### 2.1. Data Traversing the Registry

During image push/pull, parties may exchange:

- **Manifests/index:** Describe images/platforms and reference content digests.
- **Layer blobs:** Filesystem changes, packages, binaries, and occasionally sensitive data packaged by mistake.
- **Image config:** Environment defaults, labels, commands, and history.
- **Authentication material:** Registry credentials, bearer tokens, or client certificates depending on the mechanism used.
- **SBOM/provenance/signatures:** Supply-chain evidence accompanying or referencing the image.
- **Request metadata:** Repository names, tags/digests, client IP, timestamps, and identifiers.

A private registry can contain internal information even when layers hold no passwords. Repository names, dependency versions, and release timings can also be sensitive.

### 2.2. Potential Threat Actors and Failures

| Adversary / Incident | Position | Risk |
|---|---|---|
| Network attacker between client and registry | Wi-Fi, router, proxy, DNS/network path | Eavesdropping/redirection or altering traffic if the connection lacks protection |
| Spoofed registry | Endpoint with the same name or returned by manipulated DNS | Capturing credentials and serving unwanted artifacts |
| Proxy/interceptor with wrongly trusted CA | Reverse proxy or outbound TLS inspection | Can terminate TLS and inspect traffic; requires clear governance |
| Attacker compromising a registry account | Registry control plane | Push/retag/delete per granted permissions, even when TLS works |
| Compromised CI builder | Pipeline/build runner | Accessing push tokens, replacing images or attestations |
| Untrusted registry mirror | Cache/pull-through mirror | Returning unexpected content or tag resolution decisions |
| Exposed cert/key | Registry load balancer, secret file, backups | Server impersonation under suitable conditions |
| Weak human configuration | `insecure-registries`/`skip_verify` | Client skips server verification, lowering overall system trust |

**Threat model:** TLS protects the communication channel and verifies the server under the PKI trust model. TLS **does not remediate** compromised registry accounts, maintainers publishing malicious images, libraries with CVEs, or secrets already baked into an image.

### 2.3. Boundaries to Identify

~~~mermaid
flowchart TD
  DEV["Developer / docker CLI"] --> ENG["Docker Engine or builder"]
  CI["CI runner"] --> BK["BuildKit / buildx builder"]
  ENG --> LB["Registry HTTPS endpoint / load balancer"]
  BK --> LB
  K["Kubelet on node"] --> CRI["CRI runtime: containerd / other"]
  CRI --> LB
  LB --> AUTH["Token service / identity provider"]
  LB --> REG["Registry backend"]
  REG --> OBJ["Object storage / blob store"]
  LB -.-> CDN["Redirect / mirror / CDN (if any)"]
~~~

Each arrow can be an **independent TLS connection**, with its own DNS name, CA, and certificate policy. You cannot assume that just because a developer laptop trusts a private CA, a BuildKit container or Kubernetes node already trusts it too.

## 3. What Does TLS Actually Protect?

### 3.1. Three Fundamental Properties

| Property | Meaning for the Registry | Limitations |
|---|---|---|
| Confidentiality | Protects request/response contents in transit over the TLS path | Valid servers/proxies can still read data after decryption |
| Integrity | Detects data tampering over an authenticated connection | Does not prevent an authorized registry operator from serving a malicious image |
| Server authentication | Client verifies certificate chain and server identity against DNS/IP | Only as trustworthy as the managed CA trust store/hostname policy |

Under normal configuration, TLS also uses key exchange to establish session keys. Modern suites/versions protect against eavesdropping and tampering on the network.

### 3.2. Difference Between Encryption and Authentication

Two scenarios:

~~~text
A. HTTPS + certificate verified with proper CA/SAN/time
   → encrypted + authenticated endpoint under PKI

B. HTTPS + "skip certificate verification"
   → may still be encrypted to whoever answers,
     BUT no sufficient assurance it is the intended registry.
~~~

In B, an adversary controlling the network path can act as the server and establish a TLS session with the client; traffic is encrypted **to the adversary**, not necessarily to the real registry.

### 3.3. Plain HTTP Is Particularly Dangerous

With `http://registry.example...`, there is no TLS layer protecting that traffic. If authentication credentials are sent over HTTP, network observers can capture them. HTTP also enables modifying responses/redirects and serving data unauthenticated by TLS.

Some registry challenge mechanisms use a separate token service; examine the **entire authentication flow**, not just one request. Do not assume that because a token endpoint uses HTTPS, plain HTTP registry transport is safe enough.

## 4. PKI and the Certificate Trust Chain

### 4.1. Root CA, Intermediate CA, and Leaf Certificate

~~~mermaid
flowchart TD
  ROOT["Trusted root CA in client trust store"] --> INTER["Intermediate CA"]
  INTER --> LEAF["Registry server certificate"]
  LEAF --> DNS["SAN: DNS:registry.example.org (no port)"]
  CLIENT["Docker / containerd / BuildKit client"] -.-> ROOT
~~~

The diagram shows **signing relationships**, not that a certificate must include a port in its SAN by default. **SANs use DNS names or IP addresses, without `:port`.**

To verify a server, a client typically needs:

1. The leaf certificate presented by the server.
2. A certificate chain linking to a trusted trust anchor.
3. Valid signatures/algorithms and constraints.
4. A certificate valid at the time of verification.
5. **Hostname/IP in the URL** matching the leaf's Subject Alternative Name (SAN).
6. Certificate authorization for TLS server authentication per policy.

Servers typically send the leaf and intermediate chain; the **root CA is usually already in the client's trust store**, so sending the root in the chain is unnecessary.

### 4.2. A Private CA Is Different from "Disabling Verification"

If an internal registry uses an enterprise-managed CA, the proper remediation is:

- Verify the registry is genuinely owned by the organization.
- Issue a leaf certificate with a SAN matching the DNS name/IP in use.
- Configure the full chain properly at the reverse proxy/registry.
- **Distribute the required root/intermediate CAs via approved trust management** to the clients actually performing pulls/pushes.
- Verify TLS on each client/tool and rotate certificates periodically.

Do not add a registry to the insecure list simply because the CA isn't installed yet. **Trusting the right CA** and **skipping verification** are two fundamentally different security choices.

### 4.3. Never Distribute the Private CA Key to Clients

To verify a registry, clients normally only need the **public CA certificate** (e.g., `ca.crt`). The CA **private key** must be strictly protected on the signing/CA system, never placed on Docker nodes, in public Kubernetes ConfigMaps, or in CI logs.

The server **private key** is used on the registry/LB to complete the TLS handshake; never send it to clients. With mTLS, clients have their own keys and certificates, which is a separate mechanism and privilege requiring separate governance.

## 5. Certificate Verification: SAN, Validity, Chain, and Purpose

### 5.1. SAN Matters More Than CN

For example, a registry is accessed via `registry.corp.example:5443`. The leaf certificate needs a SAN containing:

~~~text
DNS:registry.corp.example
~~~

If clients access it by IP `10.10.0.5` instead of DNS name, the SAN must include **IP:10.10.0.5** for hostname/IP verification to normally succeed. Do not assume a DNS certificate automatically validates an IP address.

CN-only certificates are not a reliable modern option; many client libraries require SANs. Wildcards have matching limitations and **should not be used arbitrarily in place of narrow host identities**.

### 5.2. Validity Period

Certificates have `Not Before` and `Not After`. Clock skew on a node can make a valid certificate appear not yet valid or expired.

When encountering time-related errors:

- Check UTC/NTP time on the client node and server.
- Inspect the validity periods of **both the leaf and intermediates**, not just the leaf.
- Check whether a rotation pushed a new certificate before `Not Before` or missed updating an instance.
- Never "fix" this by rolling back the clock or skipping verification.

### 5.3. Chain Missing Intermediate

A server presenting only the leaf certificate when clients lack the required intermediate CA can fail chain verification, even though the root CA is trusted. The fix is usually **configuring the server to send the proper intermediate chain** (per the registry/reverse proxy standard), not scattering arbitrary certificates everywhere or disabling checks.

### 5.4. Key Usage and Extended Key Usage

A server certificate needs appropriate extensions, such as Extended Key Usage `serverAuth` when required by policy/implementation. CA certificates need suitable Basic Constraints/Key Usage to sign. Having the right SAN alone can still fail verification if the certificate is used for the wrong purpose.

### 5.5. Revocation

CRL/OCSP mechanisms and revocation-checking behavior vary across runtimes/toolchains and configurations; **do not assume all Docker/containerd clients automatically check revocation online**. When a key is compromised, execute a plan to **rotate/reissue certificates, update trust anchors if needed, revoke related credentials/permissions, and investigate**. Never just wait for `Not After`.

## 6. TLS Handshake and the Role of SNI

### 6.1. Abbreviated Exchange

~~~text
Client → DNS resolves registry.corp.example
Client → TCP connect to registry endpoint
Client → TLS ClientHello (+ SNI registry.corp.example)
Server → TLS ServerHello + certificate chain + handshake data
Client → verify CA chain, SAN, validity, serverAuth, signatures
Client ↔ establish authenticated encrypted session
Client → HTTPS GET /v2/ (registry API)
Registry → 200 OK or 401 authentication challenge (depending on policy)
~~~

**SNI (Server Name Indication)** allows an LB/proxy to serve different certificates per hostname. If you test a connection by IP without sending SNI, the server may return a **default certificate** that mismatches. This does not necessarily mean the registry is serving the wrong certificate; test using the exact server name clients use.

### 6.2. Broken TLS vs. Lack of Registry Permissions

| Symptom | Likely Failing Layer |
|---|---|
| `x509: certificate signed by unknown authority` | PKI trust chain |
| `certificate is valid for X, not Y` | SAN/hostname mismatch |
| `certificate has expired or is not yet valid` | Certificate validity/node clock |
| `tls: handshake failure` | TLS version/ciphers/mTLS/proxy or server config |
| HTTP `401 Unauthorized` with `WWW-Authenticate` | HTTPS works; currently at the authentication step |
| HTTP `403 Forbidden` | Authentication/authorization/policy; inspect API behavior |
| HTTP `429 Too Many Requests` | Rate limiting, not a certificate error |
| TCP timeout/connection refused | DNS/network/firewall/listener; may not have reached TLS |
| HTTP `404` on wrong path | Endpoint/route/API config; do not assume TLS failed |

Note: APIs/implementations may return different errors in special cases. This table is an **investigation guide**, not an absolute mapping.

## 7. OCI Distribution API and Checking `/v2/`

### 7.1. Why Use the `/v2/` Endpoint?

Registries supporting the OCI/Docker Distribution API typically expose the `/v2/` entry point. When a client calls this endpoint over **certificate-verified HTTPS**:

- `200 OK` may indicate the API is ready without requiring authentication on this endpoint.
- `401 Unauthorized` with a challenge header can be **expected behavior**, signaling the registry requires authentication.
- Other statuses must be interpreted in the context of the specific reverse proxy, registry, and policy.

Therefore, a `curl --fail` check can exit non-zero simply due to 401, even though the **TLS handshake succeeded completely**. Separate HTTP responses from TLS verification results.

### 7.2. Probing Without Sending Secrets

~~~bash
# Only against organization-owned registries or authorized test endpoints.
# Do not attach Authorization headers, cookies, or real tokens.
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code} TLS-verify=%{ssl_verify_result}\n' \
  --connect-timeout 5 \
  https://registry.corp.example/v2/
~~~

`%{ssl_verify_result}` and placeholders depend on the curl version; verify against `curl --version` on the machine. `HTTP 401` with successful TLS verification is **different** from a certificate error. Do not assume all 401 errors are CA issues.

### 7.3. Probing a Local Private CA

~~~bash
curl --cacert /path/to/APPROVED-CA.crt \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.corp.example/v2/
~~~

`--cacert` tells **only that curl invocation** to use the verified CA file. It **does not install the CA** for Docker Engine/containerd/BuildKit or Kubernetes nodes.

### 7.4. HTTP Authentication Challenge

An illustrative response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.corp.example/token",service="registry.corp.example"
~~~

This is not a live capture; it illustrates that the client may need to contact a **different token service host**. Ensure **TLS and certificate verification on both the registry and the token endpoint**. Do not send tokens in URI query strings or print Bearer tokens in unprotected debug logs.

## 8. Authentication, Authorization, and TLS Are Separate Problems

### 8.1. Layers of Defense

| Layer | Question | Common Mechanisms |
|---|---|---|
| TLS transport | Talking to the right verified HTTPS endpoint? | CA, SAN, chain, TLS policy |
| Authentication | Who is the identified principal? | Tokens, robot accounts, OIDC, client certs, credential helpers |
| Authorization | Which repos can the principal pull/push/delete? | Registry repository/project RBAC |
| Artifact integrity/identity | Which image digest, and who signed/built it? | OCI digest, signature/provenance/SBOM verification |
| Runtime policy | Is the image allowed to run in this Pod/namespace? | Admission, Kubernetes RBAC, Pod security, network policy |

**A successful `docker login` does not by itself prove** an image was signed by the right publisher, that packages are safe, or that the user has push permission on every repository.

### 8.2. Basic Authentication Over HTTP Is Dangerous

HTTP Basic Auth typically transmits credentials as a Base64 encoding of `username:password`; **Base64 is not encryption**. If sent over plain HTTP, network observers can capture credentials. For authenticated registries, always use verified HTTPS and least privilege.

### 8.3. Token Scope and Expiry

A token with only `repository:team/app:pull` differs from one with `push` or registry admin rights. You need:

- Separate identities for CI push, node pull, and human admin.
- Short-lived tokens scoped to specific repositories/actions.
- Secret managers/credential helpers; avoid passing passwords on the command line.
- Auditing of pushes/pulls and tag/digest changes.
- Rotation/revocation when credential exposure is suspected.

### 8.4. `docker login --password-stdin`

When login is required in an approved environment, `--password-stdin` helps avoid literal passwords in process arguments/shell history. Still, **never print tokens to the terminal or logs**. CI should fetch tokens via an integrated secret manager with shell tracing disabled.

~~~bash
# PSEUDOCODE: token/identity values come from a secret manager.
# Never substitute real passwords in public examples.
approved_secret_provider_read | docker login \
  --username "$REGISTRY_USER" \
  --password-stdin registry.corp.example
~~~

`approved_secret_provider_read` is a placeholder, not a built-in system command. Using `--password-stdin` **does not replace TLS verification**.

## 9. What Can "Insecure" Registry Mean?

### 9.1. Four Commonly Conflated States

| State | Transport | Is Server Identity Verified? | Assessment |
|---|---|---|---|
| HTTPS, valid chain/SAN | TLS | Yes, per trust store | Desired default |
| HTTPS with private CA not yet trusted by client | TLS, but verification fails | Incomplete | Install proper CA/trust; do not bypass |
| HTTPS, but client skips certificate verification | TLS | **Incomplete** | Dangerous, especially with credentials |
| Plain HTTP | No TLS | No | Do not use for production registries |

"Insecure registry" can refer either to a server speaking HTTP or to a **client configuration intentionally accepting unverified TLS**. The two differ on the wire, but both weaken the guarantees a team requires.

### 9.2. Insecure Flags Are Not Certificate Fixes

Some clients/daemons support configurations like:

~~~json
{
  "insecure-registries": [
    "registry.corp.example:5000"
  ]
}
~~~

This is an **anti-pattern configuration for analysis**, not an installation guide. Depending on daemon/version, marking a registry insecure can permit HTTP and/or accept untrusted TLS certificates. Do not infer from this field alone that every request went over HTTP; however, it **weakens trust policy** and is unsuitable for production without special approval.

### 9.3. `skip_verify` Does Not Mean "Ignore Expiry Only"

In containerd registry host configuration, `skip_verify = true` bypasses the corresponding certificate chain/hostname checks. This is not a way to "fix only an expired certificate"—it disables critical server verification. For production testing, use valid CAs/SANs/chains rather than disabling security properties.

### 9.4. Loopback Lab vs. Private Production Network

A registry bound strictly to `127.0.0.1` for temporary testing has a narrower threat model than an enterprise registry serving many nodes. Still, **"VPN-only" or "internal" does not automatically guarantee** every network hop, VM, and client is trustworthy. Learners will stand up **HTTPS even in the lab** to practice proper configuration from the start.

## 10. Specific Risks of Skipping TLS or Certificate Verification

### 10.1. Credential Interception and Spoofed Registries

When a client cannot identify the server, an intermediary controlling DNS/routers/proxies under suitable conditions can impersonate the endpoint the client trusts, capture authentication credentials, or steer the client toward unwanted artifacts.

Scoped tokens limit impact but do not eliminate risk. Rotate credentials after any incident showing evidence of contact with a spoofed endpoint or untrusted HTTP.

### 10.2. Hijacked Tag Resolution

The registry resolves tags to manifests/indexes. Tags **can change**, and tag resolution requires a trusted source. Using an untrusted mirror with `resolve` capability allows an untrusted source to decide which content a tag points to. Grant resolve/push only to trusted endpoints, and combine with digest pinning and signature policies.

### 10.3. Layer/Data Exposure

A layer may contain package sources, source code/private binaries, or secrets mistakenly copied and deleted in a later layer. Without TLS on the distribution channel, network observers gain additional opportunity to inspect data. **Not baking secrets into images** remains essential even when TLS is configured properly.

### 10.4. Supply-Chain Substitution

Even though digests protect the integrity of a selected artifact, the client must initially know **which digest is valid and trusted**. An attacker may try to manipulate the `tag → digest` mapping in an untrusted environment. Combine:

1. Trustworthy registry TLS and authentication.
2. Image digest pinning from approved sources.
3. Signature/provenance verification against publisher/build identity.
4. SBOM/vulnerability policies and admission checks.

### 10.5. Compliance and Incident Response

Sending registry credentials over HTTP or skipping verification can violate security policies, technical baselines, and specific contractual obligations. Do not claim every environment faces identical legal penalties; cross-check the regulations/standards applicable to your organization, industry, and jurisdiction.

## 11. Where Does Docker Engine Trust a Private Registry CA?

### 11.1. Identify Who Performs the Pull/Push

In Docker workflows, the `docker` CLI, Docker Engine daemon, and Buildx/BuildKit builder can run in **different processes or hosts**. A passing `curl --cacert` on a laptop only proves **curl on that machine** verified the endpoint.

Before modifying trust stores:

1. Identify which client failed: `docker login`, `docker pull`, `docker push`, `buildx --push`, or Kubernetes node pull.
2. Identify Docker context/daemon host, rootless vs. rootful, Docker Desktop vs. native Engine.
3. Identify the registry hostname **including port** used by the image reference.
4. Verify the CA and SAN before importing the CA into a trust store.
5. Use the proper configuration path for the **failing component**, rather than installing CAs indiscriminately everywhere.

### 11.2. Native Docker Engine on Linux

In the standard Linux Docker Engine model, the CA for `registry.corp.example:5443` is placed under a host/port namespace directory:

~~~text
/etc/docker/certs.d/
└── registry.corp.example:5443/
    └── ca.crt
~~~

**`ca.crt` contains the public CA certificate**, not the private key. The directory name must match the registry endpoint used in `docker login`/image references. For standard HTTPS on port 443 where references omit the port, the directory is usually just the hostname:

~~~text
/etc/docker/certs.d/registry.corp.example/ca.crt
~~~

This is an **example layout**, not an instruction to edit shared host trust stores directly. Creating directories/copying certs and reloading/restarting daemons (if needed) must follow your organization's operational procedures and version docs.

### 11.3. Rootless Docker on Linux

Rootless Docker Engine uses its own configuration location, typically:

~~~text
$XDG_CONFIG_HOME/docker/certs.d/
~~~

with the corresponding default:

~~~text
~/.config/docker/certs.d/
~~~

Do not assume `/etc/docker/certs.d` applies to a rootless daemon. Check the daemon mode, environment, and documentation for the installed version.

### 11.4. Docker Desktop and Windows

Docker Desktop with Linux containers includes a VM layer and separate trust integration; Docker documentation describes configuring client certificates on the **host** (e.g., `~/.docker/certs.d`) and supports CA trust through the host certificate store in corresponding environments. Do not manually edit `/etc/docker/certs.d` **inside the Desktop-managed VM**, as that is not a stable operational path.

For native Windows Docker Engine running Windows containers, the default root certificate path may be:

~~~text
C:\ProgramData\docker\certs.d
~~~

For registries with ports, Windows forbids `:` in directory names; Docker uses different directory naming rules than Linux. Always check the documentation for your specific OS/mode instead of copying Linux commands verbatim onto Windows.

### 11.5. Distinguishing `ca.crt` and `client.cert`

Docker Engine distinguishes:

| File | Role |
|---|---|
| `*.crt` | CA certificate used to verify the registry server |
| `*.cert` + `*.key` | Client certificate/private key pair for mTLS if configured |
| Registry leaf `server.crt` + `server.key` | Certificate/key on the registry or LB, **not** a pair to distribute to all Docker clients |

Confusing `ca.cert` with `ca.crt` can cause Docker to interpret it as a client certificate missing its key. Conversely, **never put the registry server private key into `certs.d` on all clients**.

### 11.6. `DOCKER_TLS_VERIFY` Is a Different Thing

Docker daemon remote API TLS variables/options, such as `DOCKER_TLS_VERIFY` for Docker CLI ↔ Docker Engine connections, are **not** the general mechanism for configuring container registry certificate verification. A Docker client authenticating its connection to the daemon does not prove the daemon trusts an HTTPS registry.

## 12. Containerd and CRI on Kubernetes Nodes

### 12.1. Why Is Node Configuration Needed?

In many Kubernetes clusters, kubelet instructs the **container runtime on the node** to download images via CRI. CAs installed on a developer laptop or CI runner do not automatically appear on worker nodes.

Logical flow:

~~~text
kubectl apply Deployment
        ↓
Kubernetes API stores PodSpec
        ↓
Scheduler selects node
        ↓
Kubelet on node calls CRI
        ↓
containerd/CRI client connects to HTTPS registry
        ↓
Verify CA/SAN/time + authentication + pull manifest/layers
~~~

Therefore, `ImagePullBackOff`/`ErrImagePull` logs can originate from **TLS trust on the node**, not the developer's kubeconfig.

### 12.2. containerd Registry Hosts Configuration

Modern containerd setups typically use `certs.d` per registry host namespace and a `hosts.toml` file. **Conceptual example**:

~~~text
/etc/containerd/certs.d/
└── registry.corp.example:5443/
    ├── hosts.toml
    └── ca.crt
~~~

~~~toml
# /etc/containerd/certs.d/registry.corp.example:5443/hosts.toml
# SAMPLE: apply only after verifying host/port, paths, and permissions.
server = "https://registry.corp.example:5443"

[host."https://registry.corp.example:5443"]
  capabilities = ["pull", "resolve"]
  ca = "ca.crt"
  skip_verify = false
~~~

`ca = "ca.crt"` references the CA in that directory. `capabilities` describes what actions the client trusts that host to perform:

- `pull`: Fetch content by digest.
- `resolve`: Resolve tags/names to digests; requires high trust because it influences artifact selection.
- `push`: Needed only at endpoints authorized for push, not on pull-only Kubernetes nodes.

Never assign `push` to a pull-only mirror. For mirrors that are not fully trusted, granting `resolve` can introduce risk; consult policy and containerd docs.

### 12.3. `config_path` Differs Between containerd 1.x and 2.x

Depending on version/CRI plugin, the setting pointing to the registry configs directory differs. Reference examples:

~~~toml
# containerd 1.x: example in config.toml version 2
version = 2

[plugins."io.containerd.grpc.v1.cri".registry]
  config_path = "/etc/containerd/certs.d"
~~~

~~~toml
# containerd 2.x: example in config.toml version 3
version = 3

[plugins."io.containerd.cri.v1.images".registry]
  config_path = "/etc/containerd/certs.d"
~~~

**Do not merge both examples into one `config.toml`.** These are version-specific snippets; determine the actual runtime version, configurations managed by your distro/Kubernetes distribution, and supported reload/restart procedures. Some changes inside the registry hosts directory can be picked up by containerd without restarting, but do not assume that holds for every daemon `config.toml` change or every system.

### 12.4. One Node Works, Another Fails

If a Pod pulls on node A but fails x509 on node B, possible reasons include:

- Node B lacks the CA or `hosts.toml` configuration.
- Different trust directory or `config_path` due to runtime version.
- Node B uses a different DNS/proxy or has clock skew.
- Certificate chain differs across one LB endpoint.
- Different architecture/platform selects a different manifest or route.

Perform controlled **node fleet rollout and verification**. Never manually patch one node and assume the entire cluster is secure.

### 12.5. `ctr`, `crictl`, and Kubelet Do Not Always Share the Same Configuration

`ctr images pull` may need `--hosts-dir` to locate `hosts.toml` depending on command mode; the CRI client uses the registry config configured for the containerd plugin. If `ctr` succeeds with `--tlscacert`, that **does not prove kubelet/CRI** trusts the CA automatically.

Similarly, `crictl` is a tool for inspecting CRI, but requires checking the exact runtime endpoint, permissions, and usage policies. Do not rely on a single command run from a laptop to conclude node runtimes are properly configured.

## 13. BuildKit/Buildx Can Have Its Own Trust Store

### 13.1. Why Does `docker pull` Pass While `buildx --push` Fails?

Docker Buildx supports multiple drivers, where `docker-container` and `kubernetes` can run a **separate BuildKit daemon** isolated from the host Docker Engine. Certificates trusted by the Docker daemon are not necessarily trusted automatically by the BuildKit builder container.

Investigate:

1. Run `docker buildx ls` and `docker buildx inspect` to identify the builder/driver.
2. Identify the exact registry address/mirror BuildKit connects to.
3. Check BuildKit `buildkitd.toml` and CA files for the registry.
4. Check the auth token endpoint CA if the builder/client calls the token service directly.
5. Verify builder identity, Docker context, and registry push permissions.

### 13.2. BuildKit Registry CA Example

Depending on BuildKit version capabilities, the registry configuration file can declare:

~~~toml
# buildkitd.toml — SAMPLE, do not run directly.
[registry."registry.corp.example:5443"]
  ca = ["/path/in/build-configuration/ca.crt"]
~~~

With Buildx `docker-container` or `kubernetes` drivers, Docker docs describe passing the builder config file via `--buildkitd-config` when creating the builder; the builder provisions those certificate files into its daemon environment.

~~~bash
# PSEUDO-COMMAND; use only on authorized lab builders.
docker buildx create \
  --name trusted-registry-lab \
  --driver docker-container \
  --buildkitd-config /path/to/approved/buildkitd.toml \
  --use --bootstrap
~~~

Do not use nonexistent paths or spin up new production builders for a "quick test". If `keypair` private keys are configured for mTLS, protect them like secrets; a **public CA certificate does not imply a client key is needed**.

### 13.3. Registry Mirrors and Token Endpoints

BuildKit can select a mirror for an upstream registry. The mirror hostname needs proper TLS/SAN/CA; trusting upstream does not automatically extend trust to the mirror. With bearer token authentication, the build/client component fetching tokens may need separate trust for the auth server's `realm`.

**Do not fix errors using `insecure = true` or `http = true` in production builders.** Fix the CA/hostname/chain and verify the actual call path. Options permitting insecure access should only be studied as anti-patterns during policy reviews, never enabled when testing real images.

### 13.4. CI Runners Differ from Local Laptops

A CI runner with a container executor or ephemeral VM has its own trust store. A developer running `curl` and passing while a clean CI job fails CA checks is completely expected.

Instead of copying private keys or disabling verification:

- Distribute approved public CA certificates via runner images/secretless config management.
- Pin CA trust bundle versions and record rotations.
- Verify publisher/registry endpoints after runner initialization.
- Never log Bearer tokens or credentials during TLS debugging.
- With `--push`, verify the builder outputs artifacts to the right registry and verify digests/attestations after pushing.

## 14. Kubernetes `imagePullSecrets` Does Not Fix Certificate Errors

### 14.1. Proper Role

Kubernetes `imagePullSecrets` supplies **authentication credentials** to kubelet/runtime when pulling private images. It is **not** a mechanism to inject root CA trust into the runtime. If a node does not trust the registry's certificate, creating another `dockerconfigjson` Secret will usually not resolve `x509: unknown authority`.

Pod reference example (containing no real credentials):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: registry-pull-demo
  namespace: training
spec:
  restartPolicy: Never
  imagePullSecrets:
    - name: approved-registry-credentials
  containers:
    - name: app
      image: registry.corp.example:5443/training/demo@sha256:REPLACE_WITH_VERIFIED_DIGEST
      command: ["/app"]
~~~

This is a **template** without a valid namespace, Secret, or image digest, so do not apply it verbatim. The `imagePullSecret` must exist in the right namespace, have an appropriate scope, and be protected by Kubernetes RBAC/encryption policies.

### 14.2. How to Distinguish Pull Errors

| Event or Message | Priority Troubleshooting Area |
|---|---|
| `x509: certificate signed by unknown authority` | CA trust chain on node runtime |
| `x509: certificate is valid for ..., not ...` | Image registry hostname, SAN, LB certificate |
| `server gave HTTP response to HTTPS client` | Wrong HTTP/HTTPS listener, LB/proxy config, or endpoint |
| `401 Unauthorized` | Registry authentication/token, secret scope |
| `403 Forbidden` | Registry repo RBAC, project policy, token scopes |
| `manifest unknown` / `not found` | Repository, tag/digest, platform/manifest |
| `ImagePullBackOff` | Aggregate backoff; inspect events for root cause |

A registry can return application-layer errors after TLS succeeds. Never turn an authorization error into a configuration that skips certificate verification.

### 14.3. A Read-Only Diagnostic Step

~~~bash
# Only on namespaces/Pods with read permission.
kubectl -n training get pods
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`POD_NAME` is a placeholder. `describe`/events may expose internal URLs/repositories and operational details; do not paste raw output onto public forums. You do not need to inspect `imagePullSecrets` contents to begin diagnosing an x509 error.

### 14.4. Trust Belongs to Node Images, Not Application YAML

On managed Kubernetes services, node images, OS trust bundles, or runtime registry configurations may be managed via node bootstrap, machine configs, operators, or the cluster vendor. Do not manually copy files into node daemon directories if doing so breaks lifecycle management and upgrades.

Always ask the platform owner: **what is the supported way to distribute CAs across all node pools, rotate them safely, and verify every cluster?**

## 15. Public CA Certificates, Private CAs, and Trust Store Governance

### 15.1. Publicly Trusted Certificates

For registries with valid hostnames issued certificates by a public CA, clients can usually verify them via an appropriate OS/tool trust bundle. Even so, verify:

- DNS name matches SAN.
- Server supplies a valid chain.
- Certificates are unexpired and keys remain secure.
- Registry endpoint responds with proper HTTPS.
- No unmanaged proxy is swapping certificates.

Never assume `https://` is enough; actually verify that the client **succeeded verification**.

### 15.2. Enterprise Private CAs

A private CA works well for internal names/trust domains when governed properly. However, overly broad trust anchor distribution introduces risk: a CA added to the **global root trust store** may be trusted for unintended hostnames depending on the tool.

Prefer:

- Using governed and audited enterprise PKI.
- Limiting trust scope where tools support registry-specific CAs.
- Using environment-tiered intermediates if policy requires.
- Protecting CA signing keys with proper key management/HSMs.
- Monitoring issued certificates, owners, and revocation.
- Never distributing root CA keys or server private keys to clients.

### 15.3. Self-Signed Leaf Certificate vs. Self-Managed CA

A **self-signed leaf** can be trusted directly by clients in a lab, whereas production is usually easier to govern with a **controlled private CA** signing leaf certificates under DNS/SAN, rotation, and issuance policies.

What matters is not the label "self-signed", but the **trust anchor and issuance process**. Never ask users to "just accept this certificate" because it arrived in an unverified zip file.

### 15.4. Verify CA Fingerprints Over a Trusted Channel

An attacker can supply a malicious `ca.crt`. If an operator trusts that CA without checking its origin, TLS can succeed against an attacker-controlled endpoint. Before installing a CA:

- Obtain the CA from an approved PKI/config management system.
- Compare fingerprints or trust metadata via an independent channel if required by procedure.
- Record issuer, owner, expiry, version, and deployment locations.
- Remove old CAs after transition periods once verified that no clients still depend on them.

## 16. Certificate Lifecycle Management and Rotation

### 16.1. From Issuance to Retirement

~~~text
Design trust domain/hostname
    ↓
Issue CA/intermediate/leaf with valid SAN, EKU, policy
    ↓
Distribute public trust anchors, protect private keys
    ↓
Deploy full chain on LB/registry
    ↓
Validate each Docker/BuildKit/containerd/CI client
    ↓
Monitor NotAfter, handshake errors, access anomalies
    ↓
Renew/rotate with controlled overlap
    ↓
Retire old certificate/trust anchor, audit
~~~

### 16.2. Leaf Certificate Rotation

When a leaf nears expiration:

1. Generate a new key and CSR with the right hostname/SAN.
2. Have the trusted CA issue the new certificate/chain.
3. Deploy to a small subset of registry/LB endpoints first.
4. Probe HTTPS and verify from all client types.
5. Roll out cleanly to avoid downtime.
6. Revoke/retire the old key per policy.
7. Watch for handshake failures and verify every endpoint serves the new cert.

If an LB has multiple replicas, never check a single IP and assume the whole fleet updated.

### 16.3. CA Rotation Is a Broader Event

Changing a CA/trust anchor can affect every Docker, containerd, BuildKit, CI, and registry auth client. Plan an **overlap period trusting both old and new CAs** under governance when policy permits, then remove the old CA after endpoints and clients finish migrating.

Pushing a **new leaf** before clients trust the new CA causes outages. Swapping the **CA on only one node pool** causes intermittent pull successes/failures per node.

### 16.4. Monitoring Signals

| Signal | Operational Meaning |
|---|---|
| Days to `NotAfter` | Alert before expiry, adjusting cadence by risk |
| Certificate chain validation failures | Trust/chain/hostname errors exist |
| Registry 401/403 rate | May indicate auth/permission drift, not necessarily TLS error |
| TLS handshake error rate by node/builder | Detects cluster/trust drift |
| Registry redirect/auth realm HTTPS status | Checks auxiliary endpoints |
| CA bundle version by node pool | Detects nodes missing rollout |
| Insecure registry config inventory | Surfaces dangerous exceptions |
| Image pull error rate, P95 latency | Monitors performance/availability, aiding related incident triage |

Set alert thresholds (e.g., 30/14/7 days prior) per operational context; this is an **example monitoring cadence**, not a mandatory standard for all certificate types.

## 17. Reverse Proxies, Load Balancers, Object Storage, and Mirrors

### 17.1. TLS May Terminate at the LB

A registry does not always present its certificate directly to clients. TLS may terminate at an LB/reverse proxy, with backend traffic continuing to the registry. Inspect **both connections**:

~~~text
Docker/containerd/BuildKit
     -- HTTPS client→LB (cert for registry hostname) -->
Load balancer / ingress proxy
     -- HTTPS or backend transport protected per risk model -->
Registry service
~~~

Do not assume "internal backend network" unconditionally allows cleartext. Zero-trust or compliance models may demand end-to-end TLS/mTLS; policies must document boundaries and data in transit.

### 17.2. Wrong Host/SNI Rewrites Can Cause Errors

A proxy may:

- Return a default virtual host certificate because SNI did not match.
- Redirect to HTTP instead of HTTPS due to wrong `X-Forwarded-Proto` or ingress settings.
- Send an authentication challenge with the wrong scheme/hostname in `realm`.
- Enforce body size limits or timeouts that break pushing layer blobs.
- Route to caches/mirrors under improperly trusted host namespaces.

Diagnosing configurations requires checking URLs, SANs, redirects, auth realms, proxy trust, and logs—not blindly adding more CAs.

### 17.3. External Object Storage and Redirects

A registry may return a redirect to object storage/CDN to download blobs. Following the redirect opens a **new HTTPS connection to a different hostname**. Verify TLS/trust on the new hostname, scope signed URL permissions tightly, and ensure registry credentials are never forwarded to out-of-scope hosts.

Do not configure clients to disable certificate validation for all redirects just to pull layers.

### 17.4. Mirrors and Resolve Permissions

A pull-through cache/mirror reduces latency and external network dependence, yet introduces a new trust boundary. In containerd, `capabilities` carries security implications: granting a mirror **pull** by digest is typically less privileged than granting **resolve tag→digest**.

For registry mirrors:

- Use HTTPS and verify certs against the mirror hostname/CA.
- Grant only necessary capabilities.
- Maintain upstream allowlists, image signing, and immutable digest policies.
- Audit cache poisoning/retention and handling of previously pulled images.

## 18. TLS, mTLS, and Image Signatures Do Not Replace One Another

### 18.1. What Is mTLS?

**Mutual TLS (mTLS)** adds client certificate authentication at the TLS layer when required by the registry/LB. It can form part of registry access control, but does not replace application-level authorization:

- The server still needs a certificate with proper SAN/chain.
- Client certificates/keys are issued and managed per principal/device/workload.
- The server verifies client chains/identities per trust policy.
- Registry RBAC is still required to restrict pull/push/delete.
- Client keys are secrets that must be protected and rotated.

Do not force all nodes to share one client private key when per-trust-boundary identities are feasible.

### 18.2. Digests Protect Content, Not Origin

An OCI digest identifies the bytes of an object with matching content. A mutable tag can point to a different digest. If a digest comes from an **untrusted source**, bytes matching that digest only prove consistency with **the digest supplied by that source**, not that an approved publisher released it.

### 18.3. Signatures and Provenance

Image signatures/attestations and provenance confirm build identity/evidence under a trust policy when verified. TLS server authentication cannot replace publisher verification; conversely, signatures do not remove the need to protect authentication credentials and prevent transport MITM.

| Evidence / Control | Question It Answers |
|---|---|
| Validated registry HTTPS | Talking to the right server hostname per CA trust? |
| Registry RBAC/auth | Which repositories can this client pull/push? |
| OCI digest | Which exact artifact bytes are referenced? |
| Image signature | Which identity signed the image/digest, and does it match trust policy? |
| Provenance | Which source/builder/inputs produced the artifact? |
| SBOM | Which identified components make up the image? |
| CVE/secret scan | What findings exist at the checked time/scope? |
| Kubernetes admission/runtime policy | Is this digest permitted to run in the target namespace/node? |

### 18.4. A Strong Release Policy

~~~text
1. Registry connection: HTTPS verified CA/SAN/time
2. Registry auth: scoped short-lived credentials / workload identity
3. Resolve artifact: approved repo and immutable digest
4. Verify signature/provenance: trusted identity and subject digest
5. Validate SBOM + scan OS/app packages and secret leakage
6. Gate promotion/deployment according to policy
7. Runtime monitor actual imageIDs and update/incident response
~~~

TLS is a mandatory foundation, not the sole content check.

## 19. Secure HTTPS Registry Configuration Baseline

### 19.1. Recommended Baseline

| Item | Baseline |
|---|---|
| Transport | HTTPS using policy-supported TLS versions/cipher suites |
| Server identity | SAN matching actual DNS/IP in use; valid chain and EKU |
| Trust anchors | Public CA or private CA distributed via trusted management |
| Secret handling | Never store server/CA private keys in images, logs, or unnecessary clients |
| Authorization | Registry project/repository RBAC, least privilege |
| CI push | Short-lived identity, separated from node pull and human admin |
| Registry mirror | Verified TLS, minimal required capabilities |
| Logs | Audit pulls/pushes/auth without logging raw tokens/cookies/private keys |
| Image policy | Digest pinning, signatures/provenance, SBOM/vulnerability gates |
| Availability | Cert expiry/rotation monitoring, tested rollbacks, multi-endpoint probes |
| Kubernetes | CA trust in node runtime, never using `imagePullSecrets` as a substitute |
| Unsafe configs | No `insecure-registries`, `skip_verify=true`, or HTTP in production baseline |

Some legacy environments may not support the ideal policy immediately. Manage them via **time-bound risk exceptions with owner, compensating controls, migration plan, and approval**, rather than silently accepting insecure configurations indefinitely.

### 19.2. Prefer TLS 1.2+ per Policy and Compatibility

Modern deployments should select TLS versions and cipher suites meeting current organizational standards—typically **TLS 1.2 or higher**, preferring TLS 1.3 where supported by clients and servers. Do not re-enable TLS 1.0/1.1 or weak ciphers to accommodate an unmaintained client without a risk review and migration plan.

When changing policies, check all active Docker Engines, Kubernetes runtime versions, build runners, and proxy clients. A `handshake failure` can occur if an older client lacks support.

### 19.3. Standardize DNS/Ports

A team should not simultaneously use:

~~~text
registry.corp.example
registry.corp.example:5000
10.10.0.5:5000
registry-alias.internal
~~~

without a clear certificate/redirect/trust strategy. Every hostname/IP actually used must match SANs and node/daemon namespace configs; inconsistent aliases cause inconsistent failures.

## 20. Policy as Code: Controlling Both Connections and Artifacts

### 20.1. Release Chain

~~~mermaid
flowchart TD
  BUILD["CI BuildKit build"] --> TLS["Registry HTTPS verified CA/SAN"]
  TLS --> PUSH["Scoped push + capture digest"]
  PUSH --> E["SBOM/provenance/signature + CVE/secret scan"]
  E --> Q{"Release gates pass?"}
  Q -->|"No"| HOLD["Quarantine image / remediation"]
  Q -->|"Yes"| PROM["Promote approved digest"]
  PROM --> AD["Kubernetes admission policy"]
  AD --> CRI["Node CRI HTTPS trust + pull digest"]
  CRI --> RUN["Runtime workloads + monitoring"]
  RUN --> ROT["CA/cert/token rotation + re-evaluate"]
~~~

### 20.2. Illustrative Pseudo-Policy

~~~yaml
# GOVERNANCE MODEL, NOT a schema for a specific CI/OPA/Kyverno engine.
registry_security_policy:
  transport:
    require_https: true
    require_certificate_chain_validation: true
    require_hostname_verification: true
    disallow_insecure_registry_configuration: true
    disallow_skip_verify: true
    disallow_http_mirrors: true
    enforce_approved_tls_versions: true
  identity:
    require_approved_ca_source: true
    protect_registry_private_keys: true
    use_scoped_ci_push_identity: true
    use_read_only_node_pull_identity: true
    require_authenticated_audit: true
  supply_chain:
    pin_image_digest: true
    verify_publisher_signature_or_provenance: true
    require_sbom_and_vulnerability_gate: true
    scan_secret_leakage: true
  runtime:
    verify_node_runtime_trust: true
    verify_all_node_pools: true
    require_approved_digest_for_deploy: true
    monitor_image_pull_tls_errors: true
    monitor_certificate_expiration: true
  exceptions:
    owner_and_approver_required: true
    require_scope_and_expiration: true
    require_migration_plan: true
~~~

This **cannot be applied directly** to a cluster. Translate it into your organization's config management/CI/policy engine and test both pass and fail cases.

### 20.3. Required Policy Tests

- HTTPS registry with valid CA/SAN → transport portion can pass.
- Registry with untrusted CA → fail; never auto-add insecure registry.
- Hostname missing from SAN → fail.
- HTTP registry URI in production → fail per baseline.
- Containerd `skip_verify = true` → fail.
- Docker daemon insecure registry entry in production → fail.
- Image digest lacking verified signature/provenance per policy → fail at supply-chain gate even if TLS passes.
- Kubelet node pool B missing CA → do not treat the whole cluster as passing just because node pool A passes.
- Expired certificate or auth token service using untrusted cert → fail at the exact connection layer.
- Private CA rotated, but one builder lacks updated trust → fail readiness before cutover.

### 20.4. Never Turn a Policy Failure into "Temporary Skip Verify"

When a release test fails due to x509, inspect the certificate/CA/hostname/trust path rather than switching policy to `skip_verify=true` or adding the registry to an insecure allowlist. If an emergency exception is required in a legacy system, go through governance with scope/expiry and real compensating controls; never claim that configuration provides equivalent security.

## 21. Lab A — Creating a Private CA and SAN-Compliant Certificate in a Lab

### 21.1. Goal, Constraints, and Preparation

Learners will create a **temporary study-only CA** and a **server certificate** for hostname `localhost`, IP `127.0.0.1`, and dummy name `registry.lab.example`. This lab:

- Creates files only inside an isolated temporary directory.
- **Does not add the CA to the system-wide trust store**.
- Uses no real private keys, customer data, or production hostnames.
- Never configures disabling TLS verification.
- Requires no Internet connection to generate certificates.
- Uses Bash/POSIX utilities and OpenSSL supporting `-addext` (typically OpenSSL 1.1.1+). Windows/PowerShell users should adapt valid syntax or use a Linux lab environment.

**This is a quick study CA, not for signing production certificates.** Protect the CA private key and remove it safely per lab policy upon completion.

### 21.2. Create Directory and Private CA

~~~bash
# Run in an authorized lab shell without sudo.
umask 077
REG_LAB="$(mktemp -d)"
chmod 700 "$REG_LAB"
mkdir "$REG_LAB/certs"
chmod 700 "$REG_LAB/certs"

# CA lives for 2 days for lab use only.
openssl req -x509 -newkey rsa:3072 -sha256 -days 2 \
  -nodes \
  -keyout "$REG_LAB/certs/ca.key" \
  -out "$REG_LAB/certs/ca.crt" \
  -subj "/CN=Training Registry CA LAB ONLY" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

chmod 600 "$REG_LAB/certs/ca.key"
~~~

`ca.key` is the **private signing key**. `ca.crt` holds the public CA certificate. **Never print `ca.key` to the console**, commit it to Git, or share it.

### 21.3. Create Registry Server Key and CSR

~~~bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout "$REG_LAB/certs/server.key" \
  -out "$REG_LAB/certs/server.csr" \
  -subj "/CN=localhost"

chmod 600 "$REG_LAB/certs/server.key"

cat > "$REG_LAB/certs/server.ext" <<'EXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1,DNS:registry.lab.example
EXT
~~~

Notice `subjectAltName` lists only DNS names and IPs, **without port `5443`**. The registry will listen on port 5443, while the certificate still validates against hostname/IP.

### 21.4. Sign the Server Certificate

~~~bash
openssl x509 -req \
  -in "$REG_LAB/certs/server.csr" \
  -CA "$REG_LAB/certs/ca.crt" \
  -CAkey "$REG_LAB/certs/ca.key" \
  -CAcreateserial \
  -out "$REG_LAB/certs/server.crt" \
  -days 2 -sha256 \
  -extfile "$REG_LAB/certs/server.ext"

chmod 600 "$REG_LAB/certs/server.crt"
~~~

The CA issues the server certificate. In real systems, never use this manual process in place of enterprise PKI, auto-renewal, auditing, and key protection.

### 21.5. Offline Verification

~~~bash
openssl verify \
  -CAfile "$REG_LAB/certs/ca.crt" \
  "$REG_LAB/certs/server.crt"

openssl x509 -in "$REG_LAB/certs/server.crt" \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

**Expected result:** `openssl verify` reports `OK` if the chain/path matches the lab CA; the `x509` command prints issuer, validity, and SANs. **This is not yet a registry connection test**; it does not prove a real server is serving that certificate, that URL hostnames/ports are configured properly, or anything about auth/push/pull.

### 21.6. Analysis Questions

1. Why do clients need `ca.crt` but not `ca.key`?
2. Why does a SAN containing `DNS:localhost` **not validate** `DNS:wrong.lab.example`?
3. Does `openssl verify` against the lab CA prove this CA is trustworthy for production?
4. If an attacker-supplied CA is used, can chain verification still succeed?
5. Why is a 2-day certificate validity appropriate for a lab but not a production rotation strategy?

## 22. Lab B — Standing Up a Loopback HTTPS Registry and Checking `/v2/`

### 22.1. Objective

Use the certificates from Lab A to run an **HTTPS registry bound solely to `127.0.0.1`**, then verify the server actually serves the signed certificate. This lab requires no registry authentication and **does not push/pull real artifact data**.

Prerequisites:

- Docker Engine and the `registry:2` image are permitted in the lab environment.
- `REG_LAB` still points to the directory holding `server.crt`/`server.key`/`ca.crt`.
- Loopback port `5443` is free.
- Learners understand the `registry:2` tag is illustrative; managed environments must pin image digests and evaluate support/security.
- On some rootless/Desktop environments, bind-mount file permissions differ; if the container cannot read certificates, **do not `chmod 777` private keys**—adjust per your environment's permission model or use an appropriate lab setup.

### 22.2. Launch the Test Registry

~~~bash
docker run --detach \
  --name registry-tls-lab-002 \
  --publish 127.0.0.1:5443:5000 \
  --mount "type=bind,source=$REG_LAB/certs,target=/certs,readonly" \
  --env REGISTRY_HTTP_ADDR=0.0.0.0:5000 \
  --env REGISTRY_HTTP_TLS_CERTIFICATE=/certs/server.crt \
  --env REGISTRY_HTTP_TLS_KEY=/certs/server.key \
  registry:2

# View only the lab container logs, not production registry logs:
docker logs registry-tls-lab-002
~~~

Port `5000` is **inside the container**; `5443` is on host loopback. Never publish `0.0.0.0:5443` to external networks when a lab registry lacks authentication/authorization.

### 22.3. Check Using `curl` with the Verified CA

~~~bash
curl --noproxy '*' \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}, TLS verify %{ssl_verify_result}\n' \
  https://localhost:5443/v2/
~~~

**Expected result:** When the lab registry runs properly, `/v2/` normally returns HTTP 200 and TLS verification succeeds. If the registry has not finished starting, the test may fail with TCP/timeout errors. If your image/registry version behaves differently, report the actual codes/headers rather than fabricating output.

### 22.4. Inspect the Certificate Actually Being Served

~~~bash
openssl s_client \
  -connect localhost:5443 \
  -servername localhost \
  -verify_hostname localhost \
  -verify_return_error \
  -CAfile "$REG_LAB/certs/ca.crt" \
  -brief < /dev/null
~~~

`-servername localhost` sends SNI; `-verify_hostname localhost` enforces hostname validation. Depending on OpenSSL version, `-brief` may vary; check `openssl s_client -help` if unsupported.

### 22.5. Access by Dummy DNS Name Without Modifying System DNS

The lab cert also contains SAN `DNS:registry.lab.example`. Use `curl --resolve` to test **only a single request** to localhost while keeping the hostname in the URL for TLS verification:

~~~bash
curl --noproxy '*' \
  --resolve registry.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.lab.example:5443/v2/
~~~

No need to touch `/etc/hosts`, corporate DNS, or certificates. `--resolve` overrides the IP when curl connects to that hostname/port; TLS still validates `registry.lab.example` against the SAN.

### 22.6. What Has Not Been Proven Yet

Lab B has **not** proven:

- Docker daemon or containerd trusts the CA.
- The registry enforces authentication/RBAC.
- CI BuildKit can push over HTTPS.
- Kubernetes nodes share the same CA.
- Images are signed/SBOM-generated/vulnerability-scanned.

These are **independent controls** and must not be marked PASS merely because curl returned 200.

## 23. Lab C — Reproducing Three Certificate Failure Modes Without Disabling Verification

### 23.1. Objective

Use the loopback HTTPS registry from Lab B and Lab A's private CA to observe the difference between:

- **Unknown CA**.
- **Hostname mismatch**.
- **Valid certificate**.

Do not set up a real MITM, exploit registries, or send credentials.

### 23.2. Test 1 — Without Supplying the Private CA

~~~bash
curl --noproxy '*' \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://localhost:5443/v2/
~~~

Unless the lab CA was added to the trust store (which **is not done in this lesson**), the test should fail as unknown CA. Note the exit code and message (`SSL certificate problem` / `self signed certificate in certificate chain` depending on curl/OpenSSL backend).

**Never use `curl -k`/`--insecure` to "make it pass".** The goal is verifying proper policy enforcement.

### 23.3. Test 2 — Right CA, Wrong Hostname

~~~bash
curl --noproxy '*' \
  --resolve wrong.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://wrong.lab.example:5443/v2/
~~~

The actual server has SANs for `localhost`/`registry.lab.example`, not `wrong.lab.example`. TLS verification must reject the hostname mismatch; if not, inspect test/curl/CA/redirect settings. **Do not disable hostname validation** to validate an alias omitted from the SAN.

### 23.4. Test 3 — Right CA, Right Hostname

~~~bash
curl --noproxy '*' \
  --resolve registry.lab.example:5443:127.0.0.1 \
  --cacert "$REG_LAB/certs/ca.crt" \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  https://registry.lab.example:5443/v2/
~~~

If the registry is running and the cert was properly issued, the test should return 200.

### 23.5. Summary of the Three Tests

| Test | Is CA Trusted? | SAN Matches URL? | Expected Outcome |
|---|---|---|---|
| 1. No CA | No | Yes | **TLS FAIL** |
| 2. With CA, wrong hostname | Yes | No | **TLS FAIL** |
| 3. With CA, right hostname | Yes | Yes | **TLS PASS**, then HTTP status |

Educational takeaway: **chain verification and hostname verification are two distinct requirements**. A certificate "signed by the right CA" does not authorize impersonating arbitrary hostnames.

### 23.6. Handling Time and Chain Errors in Production

Do not change system clocks to reproduce "expired", and never install fake CAs into global trust. You can inspect dates read-only:

~~~bash
openssl x509 -in "$REG_LAB/certs/server.crt" \
  -noout -dates
~~~

In production, compare against actual clocks and the server chain via SNI rather than simulating results. If an intermediate is missing, fix the full chain on the LB/registry.

## 24. Lab D — Checking Docker, containerd, and BuildKit Using a Decision Flow

### 24.1. Objective

Work through a scenario where **curl succeeds while Docker/BuildKit/Kubernetes pulls fail** using a component checklist, without enabling insecure flags. This lab is an analytical/simulation exercise; paths are examples—do not modify production daemons.

### 24.2. Simulated Input Data

~~~text
registry endpoint: registry.corp.example:5443
registry leaf SAN: DNS:registry.corp.example
CA issuer: Corp Registry Issuing CA
Developer curl with --cacert: PASS
Developer docker pull: PASS
CI buildx --push: x509 unknown authority
Kubernetes node pool west: ErrImagePull x509 unknown authority
Kubernetes node pool east: PASS
~~~

### 24.3. Investigation Table

| Component | Evidence to Gather | Likely Remediation |
|---|---|---|
| Local curl | URL/SNI/CA file and HTTP status | Proves only that curl passed |
| Docker Engine | Engine context/rootless/Desktop, `certs.d` | Verify trust of the active daemon |
| Buildx | Driver, builder instance, `buildkitd` config, realm CA | Supply approved CA to the right builder and token client |
| Kubernetes west | Node runtime version, `config_path`, `hosts.toml`, CA bundle, clock | Fix node pool config via platform control plane |
| Kubernetes east | Trust bundle version and runtime image | Compare with west to spot drift |
| Registry LB | Leaf/chain/SAN across all endpoints, SNI route | Fix inconsistent replicas/chains |

Do not jump to concluding the CA is wrong from `west=FAIL`, since DNS/proxy/clock/endpoint differences can also cause failures. Gather evidence before changing anything.

### 24.4. Read-Only Inspection Commands

~~~bash
# On an authorized machine with Buildx:
docker buildx ls
docker buildx inspect BUILDER_NAME

# On a Kubernetes cluster with read permissions:
kubectl get nodes -o wide
kubectl -n training get pods -o wide
kubectl -n training describe pod POD_NAME
kubectl -n training get events --sort-by=.lastTimestamp
~~~

`BUILDER_NAME` and `POD_NAME` are placeholders. Do not include kubeconfigs, tokens, or private registry credentials in reports. On managed Kubernetes, node runtime configs may only be accessible to platform administrators; students are not expected to SSH onto production nodes.

### 24.5. Quick Decision Tree

~~~text
CURL TLS PASS but DOCKER PULL FAIL x509?
  → Check daemon context/rootless/Desktop and registry CA namespace.

DOCKER PULL PASS but BUILDX PUSH FAIL x509?
  → Check BuildKit driver/trust and token realm CA.

ONE NODE PASSES but ANOTHER NODE FAILS x509?
  → Compare config_path/hosts.toml/CA/time/LB resolution across node pools.

TLS PASS but HTTP 401?
  → Check registry authentication, imagePullSecrets, token scope.

TLS PASS + 401 resolved but MANIFEST UNKNOWN?
  → Check repository/tag/digest/platform instead of editing CAs.
~~~

### 24.6. Rubric

Learners pass when they identify the **failing client component**, the **trust mechanism to fix**, **how to verify afterward**, and **why insecure flags must not be used**. Installing a CA on a real node is not required to complete this analytical lab.

## 25. Lab E — Reviewing Insecure Configurations Using Local Fixtures

### 25.1. Objective

Identify common anti-patterns in **mock configuration data** without reading/writing production `daemon.json` or out-of-scope filesystems.

### 25.2. Python Fixture Check

~~~python
import json

# Fixture only: Do not read /etc/docker/daemon.json or real files.
docker_daemon_config = {
    "insecure-registries": ["registry.lab.example:5000"]
}

containerd_host_config = {
    "server": "https://registry.lab.example:5443",
    "skip_verify": True,
    "capabilities": ["pull", "resolve", "push"],
}

buildkit_registry_config = {
    "http": False,
    "insecure": True,
    "ca": [],
}

def inspect_docker(cfg):
    bad = cfg.get("insecure-registries", [])
    return [
        f"REVIEW: Docker insecure registry configured: {host}"
        for host in bad
    ]

def inspect_containerd(cfg):
    findings = []
    if cfg.get("skip_verify", False):
        findings.append("BLOCK: containerd skip_verify=true")
    if cfg.get("server", "").startswith("http://"):
        findings.append("BLOCK: containerd HTTP registry server")
    return findings

def inspect_buildkit(cfg):
    findings = []
    if cfg.get("insecure", False):
        findings.append("BLOCK: BuildKit insecure=true")
    if cfg.get("http", False):
        findings.append("BLOCK: BuildKit http=true")
    return findings

findings = (
    inspect_docker(docker_daemon_config)
    + inspect_containerd(containerd_host_config)
    + inspect_buildkit(buildkit_registry_config)
)

print(json.dumps(findings, indent=2))
assert len(findings) == 3
~~~

**This is an exercise recognizing a small set of mock configs**, not a real policy scanner:

- containerd `hosts.toml` uses nested tables and multiple endpoints; a mock dict **does not parse TOML**.
- Docker has multiple config sources and rootless/Desktop modes; one file does not represent the entire runtime.
- BuildKit can have multiple builder instances with distinct configs.
- String grepping alone does not prove a flag is enforced at runtime.
- Effective configurations and behavior must be verified across real nodes/builders.

In real CI, use official parsers/valid TOML/JSON libraries, validate owners/scopes, write tests, and enforce separate policy gates. Never auto-modify production files just to pass checks.

### 25.3. Extension Exercises

1. Change `skip_verify=True` to `False` and explain which CA/SAN conditions remain necessary.
2. Change `server` to `http://...` and record the additional risk.
3. Remove `insecure-registries` while giving the registry an expired cert: can a config scan conclude TLS will pass?
4. Another BuildKit driver has `insecure=true` while the active builder uses a different driver: how do you determine effective config?
5. If a tool reads a user-editable file containing `approved=true`, why is a trusted policy engine necessary?

## 26. Lab F — Tabletop Exercise: Certificate Rotation and Investigating Suspected MITM

### 26.1. Objective

Practice role coordination during a CA/certificate rotation exhibiting anomalous symptoms. Use only the **mock scenario table**—do not create an actual MITM or expose real credentials.

### 26.2. Scenario

Registry `registry.corp.example` is served behind a reverse proxy using a private CA. After rotation:

- Developers on Linux Docker Engine pull normally.
- A Buildx runner in one subnet fails with `x509 unknown authority`.
- One Kubernetes node still uses an old trust bundle.
- Auth endpoint `auth.corp.example` on one LB replica serves a certificate from a different issuer.
- Audit logs show several login failures and pull requests to an unfamiliar hostname.

### 26.3. Division of Responsibilities

| Role | Actions | Evidence |
|---|---|---|
| PKI owner | Verify CA/leaf issuance, validity, SAN, rotation timeline | Issued cert inventory, signed change record |
| Registry owner | Check LB replicas, redirects, auth realm, and logs | Endpoint/chain per instance, registry audit |
| CI/Build owner | Identify Buildx drivers, builder trust, and client token endpoint | Builder config, sanitized error logs |
| Kubernetes Platform | Inspect node pool/runtime CA deployments | Node configuration versions, image pull events |
| SecOps/IR | Assess MITM/token exposure vs. simple rollout drift | Network/DNS/proxy/audit evidence |
| Service owner | Assess deployment impact and continuity/rollback | Affected images/digests, workload status |

### 26.4. Tabletop Questions

1. Does `curl --cacert` passing on a laptop suffice to rule out issues on the BuildKit runner?
2. Upon seeing an unfamiliar hostname in a token challenge, how do you verify whether it is an expected auth realm?
3. If the server private key is suspected compromised, is restarting the container enough to remediate?
4. If an insecure registry config is hastily added, what happens to endpoint verification?
5. After changing a CA, what must be proven across all Docker, BuildKit, and Kubernetes clients?
6. If a bearer token with image push permission was sent over an untrusted endpoint, how should credential lifecycle respond?

### 26.5. Deliverable

A timeline and matrix with columns: **event, trust boundary, affected client, root cause hypothesis, required verification, owner, containment/recovery action, concluding evidence**. Distinguish:

- **Certificate deployment drift** (not automatically a compromise).
- **MITM/impersonation evidence** (requires security/credential impact response).
- **Auth/RBAC denial** (TLS passed, but permissions were insufficient).

Never declare an investigation finished without timestamped logs/evidence.

## 27. Safely Cleaning Up the TLS/Registry Lab

### 27.1. Stop Only the Container Created by This Lesson

~~~bash
# Only when registry-tls-lab-002 is the lab container you created.
docker rm -f registry-tls-lab-002
~~~

Never run `docker system prune`, `docker volume prune`, or commands wiping all images on a shared host. The command above targets only the named lab container.

### 27.2. Verify the Temporary Directory Before Deleting

~~~bash
printf 'REG_LAB=%s\n' "$REG_LAB"
ls -la "$REG_LAB/certs"

# ONLY run when REG_LAB points to the directory created by mktemp
# and contains solely Lab A files.
rm -f -- "$REG_LAB/certs/ca.key"
rm -f -- "$REG_LAB/certs/ca.crt"
rm -f -- "$REG_LAB/certs/ca.srl"
rm -f -- "$REG_LAB/certs/server.key"
rm -f -- "$REG_LAB/certs/server.csr"
rm -f -- "$REG_LAB/certs/server.crt"
rm -f -- "$REG_LAB/certs/server.ext"
rmdir -- "$REG_LAB/certs"
rmdir -- "$REG_LAB"
~~~

If `REG_LAB` is empty, unusual, points outside a private temporary directory, or contains non-lab data, **do not run cleanup commands**. Deleting files with `rm` does not guarantee unrecoverable physical erasure on SSDs/snapshots; therefore lab private keys must never carry real privileges or be stored on sensitive synced/backed-up locations.

### 27.3. If You Configured Trust on an Isolated Lab Host

By default, the lab **does not require modifying system trust stores, daemon configs, or containerd hosts directories**. If your team used an isolated lab machine and configured Docker trust to test `docker push`, remove only the **lab registry** trust entries per your runbook, verify no other system CAs are affected, and never delete the entire `certs.d` directory.

### 27.4. Do Not Forget Images and Registry Data

Lab B does not intentionally push data, but if extra tests were run, registry container storage/layers may remain in Docker storage or bind mounts used by your environment. Identify exact container names, images, volumes, and ownership before cleaning up. Never delete volumes without confirming scope.

## 28. Layer-by-Layer TLS/Registry Error Diagnostic Runbook

### 28.1. Step 0 — Identify One Real Request

Before changing configurations, record:

~~~text
Timestamp (UTC + timezone): <ISO 8601>
Client action: docker login / docker pull / buildx push / kubelet pull
Client location: developer / CI builder / Kubernetes node pool
Registry reference: hostname[:port]/repo@digest OR tag
Host name in TLS URL: <exact-host>
Observed error: <redacted error>
HTTP status (if TLS completed): <status>
Client/tool version: <version>
Registry/LB/proxy endpoints: <approved inventory>
Correlation ID and logs: <restricted access>
~~~

Do not log usernames/passwords, tokens, private keys, or `Authorization` headers. If live traffic analysis is required, use approved tools and treat traces as sensitive data.

### 28.2. Step 1 — DNS and TCP

If the hostname fails to resolve or the connection is refused:

- Check DNS records per environment, split-horizon DNS, and proxy configuration.
- Check ports, firewall rules, LB listeners, and registry health.
- Never use `--insecure` to work around TCP connection errors.
- If multiple endpoints exist, identify the specific IP/LB replica during investigation.

Errors before the TLS handshake cannot usually be fixed by adding a CA. When DNS is tampered with, proper SAN/CA enforcement helps reject fake servers lacking a valid matching certificate.

### 28.3. Step 2 — Certificate Chain and Hostname

Example server inspection in an authorized environment:

~~~bash
# If the registry uses port 5443 and hostname matching the cert:
openssl s_client \
  -connect registry.corp.example:5443 \
  -servername registry.corp.example \
  -verify_hostname registry.corp.example \
  -verify_return_error \
  -showcerts < /dev/null
~~~

**Note:** This command uses OpenSSL's default trust store/CA loading in the execution environment; if using a private CA, pass an approved `-CAfile`. Do not assume OpenSSL trust matches Docker, containerd, or BuildKit.

Check:

1. Does the leaf SAN contain the URL hostname?
2. Validity of leaf and intermediates?
3. Does the issuer chain terminate at a CA actually trusted by the client?
4. Is the wrong cert being served due to SNI/LB?
5. Do EKU/key usage and cryptographic policies align?
6. Are certs on auth/redirect endpoints verified separately?

### 28.4. Step 3 — Verify Trust in the Exact Client

If OpenSSL/curl passes on an admin workstation while containerd fails, inspect CA distribution and effective runtime configuration on the node. If `docker pull` passes while `buildx push` fails, inspect the builder driver/CA and auth token realm. If one node pool fails, inspect trust bundle/clock/endpoint drift.

**Do not transfer blame across layers by guessing.** A passing `curl --cacert` is not proof that CRI image pulls will pass.

### 28.5. Step 4 — When TLS Passes: Authentication/Authorization

HTTP `401` may be a valid challenge, or indicate wrong/missing credentials. Investigate:

- Are the `WWW-Authenticate` challenge and HTTPS realm correct?
- Is the token service certificate valid?
- Is the robot account/service identity still active?
- Do registry pull/push scopes match the repository/action?
- Are `imagePullSecrets` attached in the namespace with proper permissions?
- Is there rate limiting/lockout/expired tokens?

Never pass tokens in URLs or debug logs; do not alter CA configurations when the true error is token scope.

### 28.6. Step 5 — When Auth Passes: Manifest and Platform

If the registry returns `manifest unknown` or platform incompatibility:

- Verify reference, repository spelling/case per registry rules, tag/digest.
- Inspect the OCI index and platform child manifests.
- Verify blob pull permissions across repository mounts/redirects.
- Check image retention, GC, and tag mutation.
- Check signature/provenance/SBOM gates if blocked by policy.

These are artifact/policy issues, not TLS issues by default.

### 28.7. Summary Diagnostic Decision Tree

~~~mermaid
flowchart TD
 START["Image push/pull failed"] --> NET{"DNS/TCP endpoint reachable?"}
 NET -->|"No"| N["DNS/route/firewall/LB"]
 NET -->|"Yes"| TLS{"TLS CA/SAN/chain/time verifies?"}
 TLS -->|"No"| T["Fix certificate/CA trust on exact client"]
 TLS -->|"Yes"| AUTH{"HTTP 401/403?"}
 AUTH -->|"Yes"| A["Registry identity/token/RBAC"]
 AUTH -->|"No"| ART{"Manifest/layer/platform valid?"}
 ART -->|"No"| M["Repository/tag/digest/OCI index/storage"]
 ART -->|"Yes"| POLICY{"Admission/signature/scan policy passes?"}
 POLICY -->|"No"| P["Artifact governance, owner & evidence"]
 POLICY -->|"Yes"| OK["Verify pull/push and runtime result"]
~~~

Not every error surfaces cleanly at a single node, but the flow prevents the **knee-jerk reflex of enabling insecure configurations whenever a pull fails**.

## 29. Incident Response for Suspected MITM, Compromised Certificates, or HTTP Credentials

### 29.1. Distinguishing Operational Incidents from Suspected Compromise

**Operational incidents** include expired certificates, chains missing intermediates, or node pools not yet receiving a new CA. **Suspected compromise** may be raised when:

- An unexpected certificate issuer/fingerprint is absent from the issuance inventory.
- DNS/proxy routes divert traffic to an unapproved endpoint.
- Evidence shows a client sent credentials to a suspicious endpoint or over unencrypted HTTP.
- Registry access logs show anomalous pushes/retags.
- A server certificate private key or signing CA key shows signs of exposure.

Do not conclude an attacker stole tokens from an x509 error alone. Equally, never downplay signs of server impersonation.

### 29.2. Ordered Runbook

| Step | Actions | Evidence |
|---|---|---|
| 1. Confirm | Identify endpoint/client, timestamp, cert type, auth path | Sanitized errors, cert fingerprint, SNI/DNS |
| 2. Preserve | Save logs from registry, LB, proxy, CI, nodes, and DNS per policy | Timeline, tamper-evident storage |
| 3. Contain | Block untrusted route/endpoint; halt push/promote if needed | Control changes and approvals |
| 4. Protect credentials | Revoke/rotate potentially exposed tokens/certs/keys; narrow scopes | IAM/registry audit |
| 5. Audit artifacts | Find pushes, tag mutations, affected digests, and signatures | Registry audit, manifests, image signatures |
| 6. Restore TLS | Issue new certs/keys, fix CA distribution, LB/BuildKit/node pools | Chain/hostname probes |
| 7. Verify workloads | Check Kubernetes `imageID`s, policies, and anomalous runtime behavior | Pod/node inventory, telemetry |
| 8. Clear persistence | Handle affected caches/mirrors/artifacts and retention | Inventory/cleanup record |
| 9. Post-incident | Update controls/monitoring/ownership/rotation drills | Root cause, gaps, regression tests |

Exact ordering depends on urgency; when facing an active attacker, coordinate with SecOps/SRE and service owners before making sweeping system changes.

### 29.3. Why Rotating Registry Tokens Is Crucial

If a Bearer token or robot credential was exposed over an HTTP or trust-bypassed connection, **clearing logs or replacing certificates does not invalidate that token**. Identify the token's scope/expiration and revoke/rotate whenever unauthorized use is possible, then audit all actions taken during the exposure window.

If the account held `push` permissions, prioritize auditing digests/push events and build provenance. Do not assume newly enabled HTTPS removed previously altered images.

### 29.4. Images Pulled Before the Incident

When a client pulled from an unverified registry, identify **which digests were pulled** and verify whether they match signatures/provenance and independent trusted sources. If an artifact cannot be validated, quarantine/redeploy images rebuilt from trusted sources.

Fixing TLS **does not retroactively validate previously pulled images**.

### 29.5. Compromised CA Private Key Is More Dangerous Than a Leaf Key

If a root/intermediate CA key is compromised, the blast radius can extend beyond a single registry hostname depending on the CA's scope. Remediation generally requires the PKI owner, rotating trust anchors, revoking/reissuing multiple leaf certificates, migrating clients, and reviewing other trusting systems. Never use a "swap `server.crt` only" playbook for a higher-level CA compromise.

## 30. Capstone Exercise: Designing a Secure Enterprise Registry Architecture

### 30.1. Mock Scenario

An organization operates:

- Two CI builder pools: one using Docker Engine, one using Buildx `docker-container`.
- A primary HTTPS registry at `registry.corp.example` behind a load balancer.
- An auth service at `auth.corp.example`.
- Two Kubernetes clusters with `linux/amd64` and `linux/arm64` node pools.
- A cache/mirror at `mirror.corp.example`.
- Image signing, SBOM scanning, and registry access auditing.

The team wants to migrate away from legacy `insecure-registries` configurations to verified TLS without application downtime.

### 30.2. Required Decisions

1. Issue leaf certificates with SANs for registry/auth/mirror and select PKI trust anchors.
2. Define registry/LB backend TLS and object storage redirect trust.
3. Distribute CAs properly to Docker rootful/rootless/Desktop, BuildKit runners, and node CRI.
4. Schedule pool-by-pool rollouts, TLS tests, and prepare rollbacks.
5. Restrict CI `push` credentials, node `pull` credentials, and mirror capabilities.
6. Pin image digests, verify signatures/provenance, and enforce SBOM/vulnerability gates.
7. Test failure cases: wrong SAN, missing CA, auth service 401, mirror fail, expired cert.
8. Verify workload `imageID`s do not drift post-rollout.
9. Monitor expiry, trust bundle drift, unauthorized tag changes, and pull failures.
10. Define approvers/risk exceptions/migration deadlines for legacy clients not yet upgradable.

### 30.3. Reference Architecture Diagram

~~~mermaid
flowchart TD
  PKI["Managed PKI + issuance/rotation"] --> REGCA["Trusted CA bundle vN"]
  REGCA --> D["Developer Docker Engine"]
  REGCA --> B["CI BuildKit Builders"]
  REGCA --> K["Kubernetes Node CRI"]
  D --> L["HTTPS Registry LB: registry.corp.example"]
  B --> L
  K --> L
  L --> AUTH["HTTPS Token Service"]
  L --> BACK["Registry Backend"]
  BACK --> STORE["Blob Storage"]
  K -.-> MIR["Trusted HTTPS Mirror"]
  B --> G["SBOM/CVE/secrets/signature release gate"]
  G --> DEP["Approved digest to deployment"]
  DEP --> MON["Runtime inventory + TLS/expiry monitoring"]
~~~

**Verification points:** CA trust on every client; TLS/SAN at LB, auth, and mirror; no `push` over-privileging; digest/platform-matched evidence; and response mechanisms when certificates expire or change unexpectedly.

### 30.4. Residual Risks

Even with proper TLS architecture, a compromised build runner, leaked registry admin credential, or application CVE still creates risk. Submissions must list controls **beyond TLS**: least privilege, secret managers, CI provenance, signature/SBOM/CVE/secret scanning, runtime seccomp/LSM, and incident response.

## 31. FAQ and Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "HTTPS shows a padlock so the server is definitely genuine." | Must verify chain/SAN/validity against a trust store, without bypassing |
| "Skipping TLS verification is still encrypted so it's safe." | May encrypt to a spoofed endpoint with no server identity assurance |
| "A private registry on a VPN doesn't need HTTPS." | Internal networks do not eliminate MITM, misconfigurations, or credential exposure |
| "HTTP Basic Auth uses Base64 so HTTP is fine." | Base64 is not encryption |
| "One `curl --cacert` pass means all of Kubernetes passes." | Docker/containerd/BuildKit/CI have separate trust stores and runtime contexts |
| "`imagePullSecrets` makes nodes trust a private CA." | It supplies authentication credentials, not runtime TLS trust |
| "Docker Engine and Buildx definitely share the same CA." | BuildKit `docker-container`/`kubernetes` drivers have isolated trust environments |
| "Rootless Docker uses `/etc/docker/certs.d` identically." | Rootless uses a different config path depending on environment |
| "On Docker Desktop, edit `/etc/docker/certs.d` inside the VM." | Desktop manages the VM; use host-side integration per docs |
| "Just adding the registry to `insecure-registries` is fine." | Weakens trust policy; fix CA/SAN/chain and govern exceptions |
| "`skip_verify` only skips expiration dates." | It can bypass chain/hostname verification too, weakening server auth |
| "Receiving 401 means TLS failed." | 401 is an HTTP/authentication-layer response after TLS, not a TLS error itself |
| "Having the right CN on the server cert is enough." | Modern clients require SANs for hostname verification |
| "The certificate DNS name must include the port." | SAN specifies DNS/IP; port belongs to the connection endpoint, not the SAN name |
| "If the registry uses TLS, the image is definitely from the right publisher." | Separate digest, signing/provenance, and policies are required |
| "Digest pinning eliminates the need for TLS." | TLS still protects credentials, metadata, and server communication |
| "Image signatures replace registry RBAC." | Signatures verify publisher/artifact; RBAC governs registry access |
| "Installing the CA on my laptop is enough." | Every builder, node, CI runner, and auth endpoint has its own trust path |
| "No need to check storage redirects." | Redirects create separate HTTPS/hostname connections needing verification |
| "Copy the CA key to nodes so they can verify." | Clients need only the public CA certificate; protect private signing keys |
| "Replacing the cert on one LB replica is sufficient." | All serving endpoints and SNI routes must be verified |
| "Rotating a CA just means swapping one file on the server." | Requires client trust migration, overlap/retirement, and fleet-wide validation |
| "`ImagePullBackOff` always means a wrong password." | Can be DNS/TLS, auth, manifest, platform, or policy |
| "Admission deny automatically audits all running Pods." | Admission mainly gates new requests; runtime reconciliation is separate |

## 32. Operational Checklist for Registry/SRE/DevSecOps Teams

### A. PKI and Certificates

- [ ] Registry endpoints and auth realms use HTTPS and approved TLS policies.
- [ ] Leaf SANs match actual hostnames/IPs in use, without port confusion.
- [ ] Servers send proper certificate chains with appropriate EKU/key usage.
- [ ] CAs come from trusted sources with verified fingerprints/ownership.
- [ ] Public CA certificates are distributed securely; private keys never enter images or client trust bundles.
- [ ] Server/LB/CI/node clocks are synchronized; expirations have risk-aligned alerts.
- [ ] Inventory tracks issuing CAs, leaf endpoints, hostname aliases, and rotation owners.
- [ ] Procedures exist for cert renewal/revocation/reissuance and trust anchor migration.

### B. Docker/BuildKit/containerd Clients

- [ ] Docker Engine rootful/rootless/Desktop mode and exact trust path are identified.
- [ ] Docker registry CA filenames/directories match `host[:port]` and `.crt` extensions.
- [ ] Docker daemon `insecure-registries` is disabled in production per baseline.
- [ ] Buildx builder drivers/configs are audited; CAs are provisioned properly to BuildKit daemons.
- [ ] CI runners and auth/token services have separately verified trust.
- [ ] Containerd versions and `config_path`/`hosts.toml` are verified across all node pools.
- [ ] Effective configs contain no `skip_verify=true` or unapproved HTTP mirrors.
- [ ] Mirrors hold only necessary capabilities, especially regarding `resolve` and `push`.

### C. Registry Access and Supply Chain

- [ ] Registry accounts/tokens have least-privilege scopes, rotation, and auditing.
- [ ] HTTPS is verified across registry, auth, mirrors, and redirects per actual flow.
- [ ] Basic Auth/Bearer tokens are never sent over cleartext HTTP or logged.
- [ ] CI push and node pull identities are separated by privilege.
- [ ] Image references are digest-pinned at promotion/deployment.
- [ ] Signature/provenance verification and SBOM/CVE/secret scans bind to exact digests/platforms.
- [ ] Registry tag/digest mutations, deletes/GC, and access events are audited.

### D. Kubernetes and Runtime

- [ ] `imagePullSecrets` is used properly for authentication, never in place of CA trust.
- [ ] All node pools share consistent runtime trust configs verified post-upgrade.
- [ ] `ImagePullBackOff` is diagnosed via events, distinguishing x509 from 401/403.
- [ ] Namespace/admission allows only policy-approved artifacts, covering init/sidecar containers.
- [ ] Running Pod `imageID`s are reconciled against approved manifests/platforms.
- [ ] Non-root, seccomp/LSM, capabilities, secrets, and network policies remain enforced.

### E. Incident Readiness and Governance

- [ ] On-call owners exist for PKI, registry, CI builders, and Kubernetes node images.
- [ ] Playbooks exist for suspected MITM, credential exposure, and cert key compromise.
- [ ] Insecure configs are never enabled automatically during outages.
- [ ] Time-bound exceptions and migration plans exist for legacy clients.
- [ ] TLS/pull/push errors, cert expiry, and trust drift are monitored.
- [ ] Scanners/reports/packet traces have restricted access, redaction, and retention.
- [ ] Tabletop drills practice rotation and platform-specific client failures.

## 33. Scenario Exercises and Review Questions

### Scenario 1 — Docker Pull Works, Kubernetes Pull Fails x509

**Explanation:** The developer Docker daemon may trust the CA, while node containerd lacks trust or has the wrong `config_path`/hostname/time. Inspect node runtimes and trust distribution; never add credentials to `imagePullSecrets` to fix x509.

### Scenario 2 — Registry Certificate Valid, Wrong Hostname

**Explanation:** A valid CA signature is insufficient. URLs must use a hostname present in the SAN, or a new cert must be issued for the approved hostname. Never disable verification.

### Scenario 3 — Buildx Push Fails While Docker Push Passes

**Explanation:** The BuildKit builder driver has its own trust store/registry config, or the token realm CA is untrusted. Check builder configuration, supply the valid CA, and verify.

### Scenario 4 — `/v2/` Returns 401

**Explanation:** 401 may be a normal registry authentication challenge; the TLS handshake may have succeeded completely. Inspect `WWW-Authenticate`, token realm HTTPS, and scopes instead of touching CAs.

### Scenario 5 — New Leaf Certificate Issued, Old CA Removed Immediately

**Explanation:** Clients not yet trusting the new CA will fail. Plan an overlap window, phased rollout, test every client/node pool, then retire the old CA per policy.

### Scenario 6 — HTTP-Only Inside a VPC

**Explanation:** A VPC does not automatically provide per-hop server identity or TLS confidentiality. Production needs verified HTTPS; if legacy constraints prevent it temporarily, obtain time-bound risk acceptance and a migration plan.

### Scenario 7 — Signed Image Pulled Over an Insecure Registry

**Explanation:** Signatures help verify artifact identity, but do not protect tokens/metadata over HTTP or authenticate the server. Fix transport security while keeping signature verification.

### Scenario 8 — CA File Received via Chat from Unverified Source

**Explanation:** Never install that root CA blindly. Confirm issuer/owner and fingerprint via trusted PKI/config management; trusting a fake CA lets TLS verification pass against spoofed endpoints.

### Scenario 9 — HTTPS Registry Redirects Blobs to HTTP

**Explanation:** Initial TLS does not protect a cleartext redirect hop. Review registry/storage proxy configs, HTTPS, and credential forwarding. Never weaken verification or log signed URLs.

### Scenario 10 — LB Serves Different Certificates by SNI

**Explanation:** Test using the exact URL hostname and SNI; inspect virtual hosts and LB replicas. Connecting by IP without SNI may return a default cert and does not automatically prove all endpoints are misconfigured.

### Scenario 11 — Valid Certificate Issuer, Chain Missing Intermediate

**Explanation:** The server may not be serving the full chain. Fix leaf+intermediate configuration on the LB/registry and re-test from a clean client; do not install arbitrary CAs to work around it.

### Scenario 12 — Node Pool Fails Only After Upgrade

**Explanation:** Node images/runtime configs/CA deployments may have changed. Check containerd version, `config_path`, `certs.d`, and machine config rollouts instead of patching managed nodes manually.

### Scenario 13 — Client mTLS Uses One Key for All Nodes

**Explanation:** Large blast radius if compromised. Review per-principal/node-pool identities, scopes, issuance, rotation, and registry authorization.

### Scenario 14 — Image Tag Mutated After Scanner Ran

**Explanation:** Strong TLS does not prevent mutable tags from changing. Record output digests, signature/provenance, and release policies; deploy approved digests.

### Scenario 15 — Suspected Registry Key Compromise

**Explanation:** Activate the incident runbook, rotate/reissue keys/certs, check endpoint/credential exposure, and audit logs/pushes/digest integrity and affected clients. Never just restart the container.

### Quick-Fire Questions

1. Does TLS automatically scan images for CVEs? **No.**
2. Does a SAN DNS name include `:5443`? **No.**
3. Do clients need the CA private key to verify the server? **No.**
4. Does `curl --cacert` passing guarantee BuildKit trusts the CA? **No.**
5. Does HTTP 401 mean the server certificate is invalid? **No.**
6. What does Kubernetes `imagePullSecrets` solve? **Registry authentication credentials**, not CA trust.
7. Should `skip_verify` be enabled when a certificate expires? **No; renew/rotate and distribute trust properly.**
8. Should a pull-only registry mirror receive `push` permissions? **No.**
9. Does an image digest by itself prove a trusted publisher? **No; use signature/provenance trust policies.**
10. Does HTTPS with verification disabled provide sufficient server authentication? **No.**
11. Does rootless Docker definitely read `/etc/docker/certs.d`? **No; check the trust path for that mode.**
12. Are running Pods automatically deleted when an admission policy changes? **Not by default.**

## 34. Competency Assessment Rubric

| Criterion | Meets Standard When | Below Standard When |
|---|---|---|
| Threat model | Identifies endpoints/trust boundaries and MITM risks accurately | Only says "there's a padlock" |
| CA/chain | Distinguishes root, intermediate, leaf, and private keys | Shares CA private keys with clients |
| SAN/hostname | Verifies DNS/IP and SNI; omits ports from SANs | Checks CN only or skips hostname checks |
| HTTPS probe | Separates TLS verify pass from HTTP 401 | Treats 401 as a cert error |
| Docker trust | Selects exact rootful/rootless/Desktop/client mode path | Installs CA where the daemon doesn't read it |
| BuildKit trust | Inspects builder driver and token realm | Assumes Docker daemon trust suffices |
| Kubernetes trust | Separates node CRI CA from `imagePullSecrets` | Misuses Secrets for x509 errors |
| Unsafe config | Identifies HTTP/insecure/`skip_verify` and their risks | Enables flags to bypass production errors |
| Artifact trust | Combines digests/signatures/SBOM/CVE gates | Assumes TLS proves images are benign |
| Cert lifecycle | Plans rotation, overlap, expiry, and fleet checks | Swaps one leaf while forgetting clients |
| Incident readiness | Covers credential rotation, artifact verification, and auditing | Only restarts the registry |
| Lab safety | Uses localhost/private lab CAs without production secrets | Pushes to unauthenticated public registries or leaks keys |

Learners do not need to actually install CAs onto production Kubernetes clusters to satisfy the rubric. Submissions must demonstrate **clear understanding of which client validates certificates, which trust store takes effect, and which conditions establish trustworthy communication**.

## 35. References

Registry/TLS configuration varies across Docker Engine, BuildKit, containerd, and Kubernetes distributions. When implementing, **check the exact versions in use** rather than blindly applying a snippet:

1. [Docker — Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/) — CA trust paths and distinguishing `.crt` from client certificates.
2. [Docker — Docker daemon insecure registries](https://docs.docker.com/reference/cli/dockerd/#insecure-registries) — behavior and risks when marking registries insecure.
3. [Docker — Configure BuildKit](https://docs.docker.com/build/buildkit/configure/) — registry mirrors, CA certificates, and Buildx builder configuration.
4. [Docker — buildkitd.toml configuration](https://docs.docker.com/build/buildkit/toml-configuration/) — registry CAs and config options; avoiding `http/insecure` in production.
5. [containerd — Registry hosts configuration](https://github.com/containerd/containerd/blob/main/docs/hosts.md) — `hosts.toml`, `config_path`, `ca`, `skip_verify`, and capabilities.
6. [containerd — CRI configuration](https://containerd.io/docs/main/cri/config/) — versioned CRI plugin registry configuration.
7. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry API and `/v2/`.
8. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers, and digests.
9. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references/digests and image pulls.
10. [Kubernetes — Pull image from private registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets` and authentication.
11. [Kubernetes — Certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/) — cluster PKI operations within supported scope.
12. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — enforcing admission policies in the API flow.
13. [Kubernetes — NetworkPolicies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — complementary network controls, not a substitute for TLS authentication.
14. [RFC 5280 — X.509 PKI certificate profile](https://www.rfc-editor.org/rfc/rfc5280) — certificate paths and constraints.
15. [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — verifying DNS/IP service identity via SAN; obsoletes RFC 6125.
16. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake and transport protection.
17. [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — TLS version/cipher/PKI practices.
18. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — image and runtime security.
19. [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/) — artifact signature verification and identity trust.
20. [OpenSSF SLSA](https://slsa.dev/) — build provenance and software supply-chain integrity.
21. [Anchore Syft](https://github.com/anchore/syft) and [Grype](https://github.com/anchore/grype) — complementary SBOM and vulnerability scanning.
22. [OpenSSL s_client](https://docs.openssl.org/master/man1/openssl-s_client/) — inspecting TLS handshakes/certificates by version.
23. [curl certificate verification](https://curl.se/docs/sslcerts.html) — CA bundles, hostname verification, and `--cacert`.

## 36. Summary: Proper HTTPS Is Necessary, Not the Whole Solution

A secure registry needs more than an arbitrary certificate on its endpoint. Systems must **issue proper certificates, build valid chains, verify SANs and validity periods, distribute CAs to the exact clients, protect credentials, enforce permissions, and verify received artifacts are approved artifacts**.

Six principles to remember:

1. **Do not equate encryption with identity.** HTTPS with verification disabled can establish an encrypted channel to an impostor server without providing needed server authentication.
2. **Fix root causes instead of enabling insecure modes.** Unknown CA/SAN mismatch/incomplete chains must be resolved through standard PKI and trust configuration, never `skip_verify`, `http`, or `insecure-registries`.
3. **Configure every client properly.** Rootful/rootless/Desktop Docker Engine, BuildKit builders, containerd/CRI nodes, CI runners, and auth token endpoints can all use distinct trust paths.
4. **Govern every network hop.** LBs/reverse proxies, registry backends, object storage redirects, and mirrors must all be evaluated against trust boundaries and TLS policies.
5. **Combine supply-chain controls.** TLS protects the channel; digests, signatures/provenance, SBOMs, CVE/secret scanning, and admission protect other properties of the artifact.
6. **Practice rotation and incident response.** Monitor cert expiry/trust drift, maintain playbooks for compromised keys/credentials, and reconcile digests and workload `imageID`s before declaring recovery complete.

In **DEVSECOPS_CONTAINER_SECURITY**, the true takeaway of this lesson is the ability to answer with evidence: **"Which client is talking to which registry, via which CA/SAN was the server verified, how are credentials protected, why is the image digest trusted, and what happens if a certificate expires or the distribution path is tampered with?"**
