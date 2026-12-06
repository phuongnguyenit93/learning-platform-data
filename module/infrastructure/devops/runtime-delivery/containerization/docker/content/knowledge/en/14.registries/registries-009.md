# TLS connections, certificate chains, and registry authentication errors

When running `docker pull`, `docker push`, or `docker login` against a private registry, you may encounter errors that look similar at first glance yet actually occur at different stages: `x509: certificate signed by unknown authority`, `certificate is valid for ..., not ...`, `unauthorized: authentication required`, or `denied: requested access to the resource is denied`. Confusing a **TLS certificate trust** error with an **image login or authorization** error means changing passwords, adding certificates, or disabling TLS verification may fail to fix the actual root cause.

This lesson belongs to the **Registry** chapter in the Docker module. It connects Docker Engine, images and layers, networking, Dockerfiles, BuildKit/Buildx, Compose, and supply chain security into one operational workflow: **verifying server identity, securing transport, authenticating user identity, and checking repository access permissions**.

After this lesson, you will be able to:

- Describe the order of DNS/TCP, TLS handshake, certificate chain verification, and then HTTP registry API and authentication challenges.
- Distinguish **server**, **intermediate CA**, **root CA**, and **client certificates** when a registry uses mutual TLS.
- Inspect SANs, validity dates, hostnames, certificate chains, SNI, and CA trust stores.
- Understand why `HTTP 401` at `/v2/` can be a **normal step** of Bearer token authentication rather than a TLS failure.
- Identify where CAs must be configured for Docker Engine, Docker Desktop, BuildKit builders, and applications inside containers.
- Classify `x509`, HTTP `401/403/404`, timeout, DNS, and proxy errors without resorting to `insecure-registries` or `curl -k` as default fixes.
- Build a checklist for configuring and rotating certificates, troubleshooting safely, and protecting credentials in CI/CD.

## 1. Which stages does a docker pull go through?

Suppose an application needs the image:

~~~text
registry.example.com:5000/team/api:1.4
~~~

This is an **illustrative name**: `registry.example.com` is the registry host, `5000` is the port, `team/api` is the repository name, and `1.4` is the tag. During pull, Docker Engine or a builder component performs network and security steps before fetching manifests and layers.

~~~mermaid
sequenceDiagram
    participant C as Docker Engine / BuildKit
    participant R as HTTPS Registry
    participant A as Auth service (if any)
    C->>R: TCP + TLS ClientHello (SNI)
    R-->>C: Server certificate + intermediate chain
    Note over C: Verify CA, hostname/SAN, validity, key usage
    alt Invalid TLS
        C--xR: X509/TLS error, no valid HTTP response yet
    else Valid TLS
        C->>R: GET /v2/
        R-->>C: 200 or 401 + WWW-Authenticate
        opt Bearer token required
            C->>A: Request token per realm/service/scope
            A-->>C: Token for identity and permissions
            C->>R: GET manifest/layer with Bearer token
        end
        R-->>C: Manifest, blobs, or 401/403/404
    end
~~~

In practice there may be load balancers, reverse proxies, corporate proxies, multi-IP DNS, a token service on another domain, and parallel blob downloads. Each HTTPS endpoint requires a valid certificate matching the **hostname the client actually connects to**.

| Stage | Question to answer | Error symptoms |
| --- | --- | --- |
| DNS | Does the registry name resolve to the right address? | `no such host`, DNS errors |
| TCP/network | Can the client reach host:port through firewalls/proxies? | `connection refused`, timeout, reset |
| TLS handshake | Does the server present a valid cert, and does the client trust the CA and hostname? | `x509`, handshake failure |
| Registry API | Does HTTP `/v2/` respond per protocol? | 200, 401 challenge, 404, or HTML from misconfigured proxy |
| Authentication | Does the client have valid credentials/token? | 401, token service error |
| Authorization | Does the identity have `pull` or `push` on the repository? | `denied`, 403, or token scope error |
| Artifact | Do manifest/tag/platform and layers exist and validate? | `manifest unknown`, digest error, platform error |

**Diagnostic rule:** if the TLS handshake fails, changing the registry password **will not help**. If you already received HTTP `401` or `403` from the registry over verified HTTPS, you have passed most of the TLS layer and should inspect authentication/authorization.

## 2. What does TLS provide for registry connections?

TLS (Transport Layer Security) creates an encrypted channel and lets the client **verify server identity** via a certificate signed by a trusted CA chain. For registries, TLS matters because manifests, image blobs, tokens/credentials, and repository names traverse the network. TLS stops many forms of eavesdropping/tampering in transit, yet **does not replace** image provenance checks, artifact signatures, vulnerability scanning, and access control.

An HTTPS connection generally requires:

1. The client connects to hostname/port and sends TLS ClientHello, normally including **SNI** for the target hostname.
2. The server returns the certificate for that hostname along with necessary intermediate certificates.
3. The client checks whether the certificate matches the hostname, validity period, intended usage, and a CA chain it trusts.
4. On success, client and server complete the TLS handshake to exchange encrypted HTTP.
5. At the **HTTP layer** above, the registry then checks credentials, tokens, and permissions.

### 2.1. Certificate chain: leaf, intermediate, root

~~~mermaid
flowchart TB
    R["Root CA (trust anchor, in client trust store)"] --> I["Intermediate CA (signs subordinate certs)"]
    I --> L["Leaf / server certificate (registry.example.com)"]
    L --> H["TLS connection to registry.example.com"]
    T["Client trust store"] -.->|"Trusts root CA"| R
~~~

The **leaf/server certificate** is the certificate presented by the registry or reverse proxy during the TLS handshake. The **Intermediate CA** signs the leaf or subordinate intermediates. The **Root CA** typically sits in the client's trust store; the server normally does not need to send the root because the client must already know it beforehand.

To verify the chain, the client must build a signature path from leaf to a trusted anchor. If the server **forgets to send the intermediate**, clients can report chain errors even when the root CA is trusted. Some clients can fetch/cache intermediates automatically, creating "works on machine A, fails on machine B" behavior; never treat that as a valid server setup.

To fix a missing intermediate, configure the registry/reverse proxy to serve the **full chain** in the order required by the server software (usually leaf then intermediate), never sending private keys or mixing certificates from another domain. Naming a file `fullchain.pem` is only a convention; verify its actual contents.

### 2.2. SAN and hostname must match

When calling:

~~~text
https://registry.example.com:5000/v2/
~~~

The TLS client compares **`registry.example.com`** against the **Subject Alternative Name (SAN)** on the server certificate. Port `5000` is not part of the SAN. For example, a certificate containing:

~~~text
X509v3 Subject Alternative Name:
    DNS:registry.example.com
~~~

If you access the registry via `registry-internal.example.com` or directly by IP `10.0.0.20` while the certificate only lists `DNS:registry.example.com`, hostname verification will fail. For IP connections, certificates generally need an `IP Address` SAN matching the address; placing `CN=10.0.0.20` does not substitute for a valid IP SAN.

**Never fix hostname errors by disabling verification.** Pick an official hostname for the registry, align DNS/reverse proxies, and issue certificates with SANs for the names actually used. Avoid proliferating unnecessary aliases.

### 2.3. Validity period, key usage, and system clock

Certificates carry `Not Before` and `Not After` timestamps. Clients reject certificates not yet valid or expired; an inaccurate system clock produces similar symptoms.

Other details to check include signatures, chains, **Extended Key Usage (`serverAuth`)** where applicable, CA basic constraints, cryptographic policies, and revocation status per system config. Do not conclude a certificate is secure solely because its SAN and expiration look valid.

## 3. Distinguishing TLS server authentication from docker login

"Authentication" here carries different meanings across layers:

| Mechanism | Who verifies whom? | Data used | Typical error |
| --- | --- | --- | --- |
| **Server authentication via TLS** | Client verifies registry/reverse proxy is the genuine server | Certificate, SAN, CA chain | `x509: certificate signed by unknown authority` |
| **Registry HTTP authentication** | Registry/token service verifies user/robot/CI | Basic auth, Bearer token, credential helper | `unauthorized: authentication required` |
| **Repository authorization** | Does identity have permission for repository/tag? | Token scope, role, ACL, policy | `denied`, `403 Forbidden` |
| **Mutual TLS (mTLS), if deployed** | Server also verifies **client certificate** | Client cert + private key, server's trusted CA | TLS `bad certificate` or missing client cert |

A system can combine TLS server authentication **and** Bearer tokens, add mTLS, or allow public pulls without login. These mechanisms are independent by layer and do not replace one another.

### 3.1. Why can GET /v2/ returning 401 still be normal?

Docker Registry HTTP API V2 allows servers to return an **authentication challenge**. Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.com/token",service="registry.example.com"
Docker-Distribution-Api-Version: registry/2.0
~~~

This is an **example response format**, not a guarantee every registry emits identical headers verbatim. A public/unauthenticated registry may return `200 OK` at `/v2/`. When challenged, the Docker client fetches matching credentials and requests a token before proceeding.

For `team/api:1.4`, the token may need scope `repository:team/api:pull` when pulling, plus `push` when pushing artifacts. Seeing `401` in an HTTP probe is not enough to conclude the user typed the wrong password; check the `WWW-Authenticate` header and the subsequent token exchange.

### 3.2. What do 401 and 403 tell you?

- **401 Unauthorized:** missing or invalid credentials/token at some point in the flow, or the registry is issuing a valid challenge. Verify user/token, expiration, auth realm, service URL, and redirects/proxies.
- **403 Forbidden:** the request reached HTTP yet policy disallows it—for example, the account lacks repository/namespace rights, token scope is insufficient, or a proxy/WAF blocked it. Do not assume every 403 originates from Docker Engine.
- **404 / manifest unknown:** wrong repository path, tag, or digest, or the registry intentionally hides the existence of unauthorized resources.

To classify accurately, gather registry/auth service logs, request IDs, and permission state **without exposing tokens**.

## 4. Common x509/TLS errors

| Message / symptom | Common cause | How to verify |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | Internal CA untrusted; missing intermediate; TLS inspection proxy re-signing | Inspect server chain, CA trust on the right client/daemon |
| `x509: certificate is valid for X, not Y` | SAN does not match connection hostname | Inspect SAN; align DNS and image reference name |
| `certificate has expired or is not yet valid` | Expired/not-yet-valid cert or wrong clock | Check UTC date, client/server clocks, renewal automation |
| `tls: failed to verify certificate` | General certificate verification failures | Check specific x509 error details and chain |
| `remote error: tls: bad certificate` | Server rejected client certificate or TLS policy | Check mTLS, client cert/key, and server's CA trust |
| `tls: handshake failure` | No common TLS protocol/cipher, mTLS, or proxy mismatch | Check logs on both sides, TLS versions, client-auth policy |
| `http: server gave HTTP response to HTTPS client` | Port serves HTTP while client expects HTTPS | Verify reverse proxy, port, and HTTP/TLS listeners |
| `connection reset by peer` | Proxy/LB/firewall/server closed connection | Check network path, logs, request timing |
| `i/o timeout` | DNS/TCP/proxy/TLS blocked or slow | Check connectivity, routing, proxy, and timeouts |
| `no such host` | DNS failed to resolve hostname | Check resolver on Engine/BuildKit host |

These are **starting hypotheses**, not absolute formulas. For example, an "unknown authority" error can also occur when a **corporate proxy** swaps the server certificate with its own CA not yet trusted by the client; the failure happens before any registry token is exchanged.

### 4.1. TLS-inspecting proxies and SNI

In corporate networks, an HTTPS proxy may terminate TLS and initiate a new TLS connection to the registry. The client sees the **proxy's certificate**, not necessarily the registry's original certificate. If authorized TLS inspection is in place, operations must distribute the proxy CA in a controlled manner to **every component making HTTPS requests**, rather than installing CAs from unverified chats or emails.

SNI lets a server or reverse proxy choose a certificate by hostname when multiple sites share an IP. When testing with OpenSSL, pass `-servername registry.example.com` to reproduce SNI; omitting it may return the reverse proxy's default certificate and mislead your diagnosis.

## 5. Inspecting TLS with curl and OpenSSL

Only inspect registries you are permitted to access. The commands below use the **illustrative** hostname `registry.example.com`; replace it with your real registry and port. On Windows PowerShell 5.1, use `curl.exe` instead of `curl` for standard curl syntax.

### 5.1. Checking connectivity and HTTP challenges

~~~bash
curl -v -i https://registry.example.com/v2/
~~~

This prints DNS, connected IP, TLS certificate verification, HTTP status, and `WWW-Authenticate` headers. Never put usernames/passwords on the command line just to inspect the initial response.

If you receive `401` with a Bearer challenge header, that signals the registry **responded to HTTP over TLS**. If you hit an x509 error, diagnose chain/trust before troubleshooting credentials. If the response is reverse-proxy HTML or an unexpected `404`, inspect the `/v2/` route and published port.

Some `curl` builds use a different CA trust store or TLS backend than Docker Engine; **curl succeeding does not guarantee `docker pull` will succeed**, and vice versa. Identify the exact process/client verifying TLS.

### 5.2. Inspecting the server certificate and chain

In Bash/zsh or Unix environments with OpenSSL:

~~~bash
openssl s_client -connect registry.example.com:443 \
  -servername registry.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname registry.example.com </dev/null
~~~

In PowerShell, combine flags onto one line and omit POSIX input redirection if unneeded. If the registry uses port `5000`, change `:443` to `:5000` while keeping the hostname matching the URL.

What to observe:

- Which certificate did the server return for that SNI?
- Does SAN contain the registry hostname?
- Who is the `Issuer` of the leaf; are intermediate CAs included?
- What are the verify return code and specific error?
- Was an unexpected certificate substituted by a reverse proxy or TLS inspection?

If you have a PEM certificate file permitted for inspection (e.g., `server.crt`):

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Certificates are public by design, yet never share **private keys** or bundles containing keys. Never put `server.key` into Docker images, Git repositories, or logs, and never leak tokens in error messages sent publicly.

### 5.3. Verifying against a specific CA

For a registry using an internal organization-issued CA, test with:

~~~bash
curl --cacert corp-registry-ca.crt -v -i https://registry.example.com/v2/
~~~

`corp-registry-ca.crt` is an example filename for a **CA certificate obtained from a trusted source**. Depending on the setup, CA/intermediate chains may be needed per TLS backend rules. If it succeeds with `--cacert` yet fails with `unknown authority` without it, the issue likely lies in the **invoked tool's trust store**.

Never treat `curl -k` or `--insecure` as a solution. Those flags strip server identity verification for that session and can hide man-in-the-middle attacks or proxy misconfigurations. Only use them under explicit guidance for unusual testing; for production registries, fix the CA and chain properly.

## 6. Where must Docker Engine trust a CA?

`docker pull registry.example.com/team/api:1.4` is executed by the **Docker Engine/daemon** and its internal components, not simply by your terminal's `curl` binary. Thus your shell trusting a CA does not guarantee the daemon trusts it.

### 6.1. Linux Docker Engine: per-registry directories

On standard Linux Docker Engine installations, a custom CA for a registry can be placed at:

~~~text
/etc/docker/certs.d/<hostname>[:port]/ca.crt
~~~

Example for `registry.example.com:5000`:

~~~text
/etc/docker/certs.d/
└── registry.example.com:5000/
    └── ca.crt
~~~

If the endpoint uses default port `443` with image reference `registry.example.com` (no `:443` in the image name), the directory name is normally `registry.example.com`. **The directory name must exactly match the registry endpoint Docker uses**, including non-default ports.

On a Linux host you administer, sample commands look like:

~~~bash
sudo mkdir -p /etc/docker/certs.d/registry.example.com:5000
sudo install -m 0644 corp-registry-ca.crt /etc/docker/certs.d/registry.example.com:5000/ca.crt
~~~

Run this only after verifying the CA fingerprint/source and with administrative authority; **never** download an arbitrary certificate from an untrusted endpoint and insert it into the trust store unverified. Whether the Engine requires a restart afterward depends on version and setup; consult your version's docs and verify with an actual pull.

**Never substitute** CA trust by placing the registry in `insecure-registries` inside daemon config. Depending on version/config, that mode can allow plain HTTP or skip TLS checks, weakening server identity guarantees and fitting only isolated risk-assessed labs—never production defaults.

### 6.2. `.crt`, `.cert`, and `.key` are not the same

Inside Docker Engine's `certs.d` directory:

| Common name/extension | Purpose | Needs protection? |
| --- | --- | --- |
| `ca.crt` or `.crt` files | CA certificate used by Docker to trust the server | Verify source and content; contains no private key |
| `client.cert` | Client public certificate for mTLS | Cryptographically public, still subject to system policy |
| `client.key` | Private key matching the client certificate | **Secret**, strictly restrict read permissions |

Docker follows a convention separating `.crt` for CA certificates from `.cert` paired with `.key` for client authentication. Mixing up extensions can prevent Docker from recognizing the role or report missing private keys. Never copy `client.key` into an application image just for daemon registry access.

### 6.3. Docker Desktop on Windows/macOS

Docker Desktop runs a Linux backend and integrates with OS/application trust stores. Adding a CA to Docker Desktop's trust may differ from standalone Linux Engine depending on version, device policies, and corporate certificate management.

Points to verify:

- Has the CA been installed from a trusted source into the **appropriate OS trust store** or Docker Desktop-supported location?
- Has the Docker Desktop/backend picked up trust store updates per official instructions?
- Does your Docker context point to the **local** daemon or a **remote Linux host**? If remote, trust must be configured on the remote daemon/builder, not only on your laptop.
- Do proxies or custom registry domains change which certificate Docker Desktop sees?

Do not copy a Linux `/etc/docker/certs.d` path to an arbitrary directory on Windows/macOS assuming Docker Desktop reads it. Follow Docker Desktop documentation for your version and organizational certificate policies.

## 7. Trust stores for BuildKit, Buildx, and containerized applications

A frequent cause of "`docker pull` works yet `docker buildx build` fails" is that **the two operations use different components to make HTTPS connections**.

~~~mermaid
flowchart TD
    A["Docker CLI / Compose"] --> B["Docker Engine daemon"]
    B --> C["HTTPS Registry"]
    D["docker buildx build"] --> E["BuildKit builder / buildkitd"]
    E --> C
    F["HTTP app inside container"] --> G["Runtime image trust store"]
    G --> C
    H["Host curl / OpenSSL"] --> I["Host tool CA store / TLS backend"]
    I --> C
~~~

Layers to consider:

| Activity | Component verifying TLS | Implication |
| --- | --- | --- |
| Standard `docker pull`, `docker push` | Docker Engine/registry client | Needs CA on the daemon for the right host/context |
| `docker buildx build` with custom builder | BuildKit builder and/or daemon per driver and action | Remote or `docker-container` builders may need separate CA config |
| `RUN curl https://...` in Dockerfile | `curl` running **inside the build container** | Trust store of the build stage's filesystem |
| Production app calling HTTPS registry/API | Program running inside the **runtime image** | CA bundle of the runtime image |
| `curl https://...` on laptop | curl/TLS backend on laptop | Succeeding on host does not prove other layers succeed |

### 7.1. Buildx drivers and builder CAs

With the `docker-container` driver, BuildKit runs inside a separate container/service. CA certificates trusted by the Docker daemon for `docker pull` are not automatically applied to **every HTTPS call** initiated by `buildkitd`, especially when contacting registries or token services with custom CAs.

BuildKit supports registry config in `buildkitd.toml`. Illustrative example:

~~~toml
[registry."registry.example.com:5000"]
  ca = ["/etc/buildkit/certs/corp-registry-ca.crt"]
~~~

In real setups, `/etc/buildkit/certs/corp-registry-ca.crt` must be a **valid path per the builder's certificate distribution mechanism**. With `docker buildx create --buildkitd-config ...` or `--config ...`, Buildx can process/copy declared certificate files into the builder container, though exact mount/mapping behavior must be checked against your driver, version, and official docs. This is a configuration template, **not runnable verbatim** without supplying the CA file.

Inspect the active builder:

~~~bash
docker context ls
docker buildx ls
docker buildx inspect --bootstrap
~~~

After reconfiguring, run an appropriate build/pull to verify. Do not assume creating `buildkitd.toml` on your laptop suffices if builds run on a remote node with a different network/trust store.

### 7.2. CAs for applications in runtime images

If an application inside a container calls an HTTPS API using a private CA, that is an **application outbound connection**, not `docker pull`. For instance, a `scratch` image has no default trust store; you may need to copy an appropriate CA bundle or configure language-specific runtime trust.

Multi-stage Go example:

~~~dockerfile
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

FROM scratch AS runtime
COPY --from=certs /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

This is an **illustrative Dockerfile snippet** requiring a `build` stage producing `/out/server` and other matching stages; it is not standalone. For a private CA, include trusted CAs in the bundle/runtime via an approved mechanism. Never embed **client private keys** or registry credentials into a runtime image just to fix TLS errors.

### 7.3. Token service with a different hostname from the registry

A registry can issue a challenge pointing to a token realm like:

~~~text
https://auth.example.com/token
~~~

The client now needs an HTTPS connection to **auth.example.com**. The token service's CA chain or DNS may differ from the registry's. Thus `docker login`/pull can fail during token retrieval even though `curl https://registry.example.com/v2/` passed TLS verification. Read the full error to pinpoint which endpoint was actually rejected.

## 8. Mutual TLS (mTLS): when the registry demands a client certificate

In **standard TLS**, the client verifies the server certificate. With **mTLS**, the server also requires the client to present a certificate and prove possession of its private key. This mechanism is sometimes used at reverse proxies, internal registries, or environments with strict machine/CI identity requirements.

~~~mermaid
sequenceDiagram
    participant D as Docker Engine / client
    participant R as Registry TLS endpoint
    R-->>D: Server cert + chain
    Note over D: Verify SAN and server CA
    R->>D: Request client certificate
    D-->>R: Client cert + proof of private key possession
    Note over R: Verify CA, client identity policy
    D->>R: HTTP /v2/ over TLS
    R-->>D: 200 or 401 authentication challenge
~~~

**mTLS does not grant push access to every repository.** Even after mTLS succeeds, the system can still require `docker login`/Bearer tokens and enforce ACLs. Conversely, entering the right username/password cannot resolve a TLS failure when the server mandates a client certificate.

Managing mTLS requires:

- Issuing certificates from a CA trusted by the server, with `clientAuth` usage and appropriate lifetime.
- Storing **private keys** securely with strict read permissions for the consuming process; never commit to Git or bake into images.
- Managing lifecycle, revocation, rotation, and inventory of CI runners/daemons holding keys.
- Distinguishing certificates **signed for servers** from certificates **used for client authentication**.

For errors like `tls: bad certificate` or `certificate required`, inspect mTLS policies at the registry/reverse proxy before swapping HTTP tokens.

## 9. Authenticating to a registry securely with Docker CLI

Once TLS is verified, check identity and repository permissions. The command:

~~~bash
docker login registry.example.com
~~~

typically prompts for a username and password/token per registry support. Some registries integrate SSO, robot accounts, or access tokens instead of account passwords. Login flows and permissions vary by provider.

For CI, prefer **short-lived, narrowly scoped tokens**, supplied via a secret manager and piped to Docker CLI via standard input instead of command-line arguments:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" --password-stdin
~~~

This block targets Bash/zsh/runners with securely injected environment variables. In PowerShell, use an appropriate pipeline syntax; never treat `REGISTRY_TOKEN` as automatically safe if printed to logs or stored in unprotected CI configs. Never use a registry-admin account for a job that only needs `pull`.

Docker can use a **credential helper** or store settings in `~/.docker/config.json`. Without a suitable helper, credentials may be saved without strong encryption (e.g., Base64 in auth config), so protect the file and OS user account. Never include a `config.json` containing credentials in a Docker image, build context, or CI artifact.

### 9.1. Checking the right repository and permissions

Illustrative example:

~~~bash
docker pull registry.example.com/team/api:1.4
docker tag team-api:local registry.example.com/team/api:1.4
docker push registry.example.com/team/api:1.4
~~~

These commands **will not work** if `team-api:local` does not exist or the registry/repository is unauthorized. Push only to namespaces you control; never probe privilege escalation or overwrite another project's tags for testing.

Things to verify when pull works yet push fails:

- Does the token hold `push` permission on the **exact** `team/api` repository?
- Has the repository/namespace been created or is auto-creation enabled?
- Does an immutable or protected tag policy forbid overwriting `1.4`?
- Are registry quotas, size limits, or scan/signature policies blocking the push?
- Are CLI/CI using the right credential helper, Docker context, and user?

`docker logout registry.example.com` clears client-side stored credentials for that endpoint, yet does not automatically invalidate server-issued tokens; token revocation must happen in the identity/registry management system.

## 10. Local TLS registry hands-on lab (optional)

This exercise creates a **self-signed CA and server certificate strictly for learning**, starts a registry without HTTP authentication, and tests TLS verification. It is **not a production configuration**. Run only in a test environment you manage; never reuse lab CAs/private keys in real systems and never alter a corporate machine's trust store without authorization.

### 10.1. Create a CA and server certificate for localhost

Example for Bash/zsh/WSL with OpenSSL:

~~~bash
mkdir -p certs
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -keyout certs/lab-ca.key -out certs/lab-ca.crt -days 2 \
  -subj "/CN=Local Registry Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout certs/registry.key -out certs/registry.csr \
  -subj "/CN=localhost"

printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n' > certs/server.ext
openssl x509 -req -in certs/registry.csr \
  -CA certs/lab-ca.crt -CAkey certs/lab-ca.key -CAcreateserial \
  -out certs/registry.crt -days 2 -sha256 -extfile certs/server.ext
~~~

Both private keys `lab-ca.key` and `registry.key` are generated **unencrypted** for an isolated lab. Only do this with dummy lab keys, restrict directory permissions, and never commit/push/upload them. Production requires PKI workflows, key protection, and rotation; **never use `-nodes` for production keys without equivalent protection**.

Inspect the certificate:

~~~bash
openssl x509 -in certs/registry.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -CAfile certs/lab-ca.crt certs/registry.crt
~~~

Chain verification should succeed if all files were generated properly. Both `localhost` and `127.0.0.1` have matching SANs; the certificate has a short two-day lifetime to prevent accidental long-term reuse.

### 10.2. Run an HTTPS-enabled registry

The registry only needs the server certificate and **server private key**, not the signing CA's private key. Separate the two runtime files from the directory holding `lab-ca.key` so you never mount the CA key into the registry container by mistake:

~~~bash
mkdir -p certs/registry-endpoint
cp certs/registry.crt certs/registry.key certs/registry-endpoint/
~~~

With Bash/zsh inside the lab directory:

~~~bash
docker run -d --name tls-registry-lab \
  -p 127.0.0.1:5005:5000 \
  -v "$PWD/certs/registry-endpoint:/certs:ro" \
  -e REGISTRY_HTTP_TLS_CERTIFICATE=/certs/registry.crt \
  -e REGISTRY_HTTP_TLS_KEY=/certs/registry.key \
  registry:2
~~~

This is the Docker Distribution registry image used for lab practice **without authentication**, so the host port is bound strictly to loopback. On Docker Desktop for Windows, bind mount/host path syntax differs from Linux Bash; use paths shared with Docker Desktop and a single-line PowerShell command. Never expose the lab registry to the Internet.

Test:

~~~bash
curl --cacert certs/lab-ca.crt -i https://localhost:5005/v2/
~~~

Because the lab registry has HTTP auth disabled, the expected response is `200 OK`. Without `--cacert`, curl on a host that does not trust the lab CA typically fails with a certificate authority error—which is the **expected** behavior since it is a self-created CA.

### 10.3. Testing with Docker Engine

Docker Engine must specifically trust the CA of registry endpoint `localhost:5005`. On a Linux host you administer and are permitted to configure trust on:

~~~bash
sudo mkdir -p /etc/docker/certs.d/localhost:5005
sudo install -m 0644 certs/lab-ca.crt /etc/docker/certs.d/localhost:5005/ca.crt
~~~

After verifying the Engine picked up the CA per your version's instructions, test only with a non-sensitive image:

~~~bash
docker pull alpine:3.21
docker tag alpine:3.21 localhost:5005/lab/alpine:demo
docker push localhost:5005/lab/alpine:demo
docker pull localhost:5005/lab/alpine:demo
~~~

**Note on Docker Desktop and remote daemons:** CA installation differs, and `localhost` seen from the backend/daemon may behave differently than on a Linux host. If `docker push` cannot reach the lab registry, check the actual endpoint accessed by the daemon, port forwarding, trust store, and Docker context; never use `--insecure-registry` just to finish the exercise.

After the lab, stop and remove only the test container:

~~~bash
docker stop tls-registry-lab
docker rm tls-registry-lab
~~~

For the lab CA added to the Docker daemon trust store, **remove only the lab CA entry** per your host's administration procedure when finished. Files containing private keys under `certs` should also be cleaned up securely per your permissions and never reused outside the lab. Never delete the entire `/etc/docker/certs.d` directory, as it may hold certificates for real registries.

## 11. Practical incident investigation workflow

Suppose CI reports:

~~~text
failed to do request: Head "https://registry.example.com/v2/...":
x509: certificate signed by unknown authority
~~~

Follow this question chain to isolate the layer:

~~~mermaid
flowchart TD
    A["docker login/pull/push/build error"] --> B{"Valid HTTP response received?"}
    B -->|No| C["DNS + TCP + proxy + TLS"]
    C --> D{"x509/certificate error?"}
    D -->|Yes| E["SAN, chain, time, CA trust, SNI"]
    D -->|No| F["Network/firewall/port/proxy"]
    B -->|Yes| G{"Status is 401/403?"}
    G -->|401| H["WWW-Authenticate + credential/token realm"]
    G -->|403| I["Repository scope/role/policy"]
    G -->|Other| J["/v2/ route, tag/manifest, and registry logs"]
    E --> K["Fix the exact Engine/BuildKit trust store"]
    F --> L["Inspect network infrastructure"]
    H --> M["Fix auth flow and tokens"]
    I --> N["Fix valid permissions"]
    J --> O["Verify artifact/endpoint"]
~~~

### 11.1. Ordered checklist

1. **Capture verbatim error and actual endpoint**: registry host, port, API path, and invoking command; redact credentials/tokens before sharing in tickets.
2. **Identify the actual client**: local Docker Engine, remote daemon, Buildx builder, a `RUN curl` step, or an application inside a container.
3. **Check DNS/TCP/proxy** from the failing environment itself, not just the investigator's laptop.
4. **Check TLS server** with SNI, SAN, time, chain, and organization-issued CAs; if proxy inspection applies, verify the certificate the client actually sees.
5. **Only after TLS passes**, inspect HTTP `/v2/` and `WWW-Authenticate`, token realm, user, token expiry, and repository scope.
6. **Check artifact permissions**: whether repository/tag exists, pull/push policies, tag immutability, and tenant/namespace.
7. **Remediate cleanly**: fix server chain or client CA trust, fix auth/ACL; avoid bypassing TLS verification.
8. **Test end-to-end** with real pull/push/build on the target builder/runner and record non-secret results.

### 11.2. Scenario table: symptoms, data to gather, and actions

| Scenario | Data to gather | Appropriate action |
| --- | --- | --- |
| Laptop pulls fine, CI runner reports unknown authority | Docker context, builder, CA chain, proxy CA on runner | Distribute CA properly per policy |
| `curl` passes, `docker pull` fails x509 | `curl`'s TLS backend and daemon trust store | Configure CA for daemon matching exact host/port |
| `docker pull` passes, `buildx build` fails x509 | Buildx driver, `buildkitd` config, token service URL | Configure trust for the builder or auth endpoint |
| `x509` right after registry ingress change | New cert's SAN/chain, SNI, and hostname routing | Fix ingress/full chain, roll back broken cert |
| HTTP 401 even though `docker login` previously worked | Expired token, auth realm, credential helper, CI identity | Refresh credentials, verify service/scope |
| HTTP 403 only on push | `push` role, namespace, immutable tag policy | Request valid permissions or use permitted tag/repository |
| Pulling nonexistent tag | Repository/path/tag/digest, manifest API | Fix image reference or publish the right tag |
| TLS reports expired certificate | `notAfter`, issuing system, system clocks | Renew/rotate and deploy full chain |
| Using IP reports hostname mismatch | IP SAN and image reference name | Use hostname in SAN or issue cert with matching IP SAN |
| Proxy returns HTML/404 at `/v2/` | Host header, route, HTTPS listener, reverse proxy logs | Fix routing/port and proxy configuration |
| mTLS reports certificate required | Client cert/key, server CA trust, EKU, and policy | Provision proper identity cert; do not substitute passwords |
| Still fails after adding CA | Wrong CA, wrong `host:port` path, daemon not reloaded, different endpoint | Check fingerprint/chain, context, and restart per docs |

### 11.3. "Quick fixes" to avoid

- Putting production registries in `insecure-registries` without risk assessment.
- Adding `curl -k`, `wget --no-check-certificate`, or disabling TLS verification inside apps to hide CA errors.
- Downloading a CA from an unverified source and adding it to the system trust store.
- Copying registry private keys/server certificates into client images unnecessarily.
- Printing full passwords/tokens via `docker login -p ...`, verbose logging, or committing `~/.docker/config.json`.
- Granting broad `push` permissions across all CI when a job only needs `pull`.

These practices weaken identity verification or expand credential blast radius; they are not sustainable solutions for operating registries.

## 12. Registry operations: rotation, monitoring, and supply chain

A reliably operated registry needs a lifecycle plan for TLS certificates and identities, not reactive fixes when things expire.

### 12.1. Certificate rotation workflow

1. Maintain an inventory of hostnames/ports, reverse proxies, auth endpoints, and matching certificate SANs.
2. Monitor `notAfter`, configure early expiration alerts, and set renewal cycles.
3. If changing CAs/intermediates, roll out the **new trust chain** to relevant clients/daemons/builders before swapping server certificates according to a compatibility plan.
4. Swap certificates on TLS endpoints carefully, verify SNI/full chain, and reload/restart services per guidance.
5. Re-test `curl`, `docker login`, `docker pull`, `docker push`, and builds from representative CI runners.
6. Revoke old certificates/keys when needed, protect new private keys, and enforce access control.

**Avoid "swapping CAs all at once and hoping every client works."** Remote daemons/builders and minimal runtime images may update trust stores on different schedules. Plan for compatibility and test critical traffic paths.

### 12.2. Artifact security beyond TLS

TLS secures the **transport channel** to the registry and verifies the TLS server; it does not prove an image is safe or built by the right pipeline. For supply chain security, combine:

- Managing images by **digest** to prevent unexpected tag repointing.
- Controlling `push` to repositories/namespaces and enabling immutable tags where appropriate.
- Verifying signatures, provenance/SBOMs, and scan results per organizational tooling/policies.
- Never putting secrets into Dockerfile `ARG`/`ENV` or image layers; use BuildKit secret/SSH mounts.
- Protecting credential helpers, CI tokens, build caches, and users with Docker Engine access.
- Restricting network/egress, CPU/RAM, and policies in registry/builder environments; ensure logs exclude secrets.

An HTTPS connection verifying registry identity is vital, yet artifacts still require verification before launching containers.

## 13. Hands-on exercises and completion criteria

### Exercise A — Distinguishing TLS and HTTP authentication

1. Sketch the sequence DNS/TCP → TLS → `GET /v2/` → `401 WWW-Authenticate` → token → manifest/layer.
2. Explain why `x509: unknown authority` occurs before any password can be checked.
3. If `GET /v2/` returns `401` with a Bearer header, explain why this can be normal behavior.
4. When pull works yet push gets `403`, list which repository permissions to inspect.
5. Explain why mTLS does not automatically replace Bearer token authorization.

### Exercise B — Reading certificates and identifying trust chains

1. On an authorized registry, run `openssl s_client` with the right `-servername` and port.
2. Read SAN, Issuer, Not Before/Not After; identify which root CA and intermediate CAs are required.
3. Suppose the certificate only lists `DNS:registry.example.com` yet CLI connects via `10.0.0.20`: propose two **safe** fixes.
4. Suppose one host fails with `unknown authority` due to a missing intermediate; explain why importing only the root on the client may not suffice.
5. Describe differences among the trust stores of `curl`, Docker daemon, BuildKit builder, and containerized applications.

### Exercise C — Local TLS registry

1. If permitted, stand up an HTTPS registry at `localhost:5005` with short-lived lab certs as in section 10.
2. Test with `curl --cacert` and verify `/v2/` returns 200 when authentication is off.
3. Configure per-registry CA on the Docker daemon appropriately, then test pulling/pushing a lab image.
4. Remove the lab CA and key material **strictly within scope** after learning, without touching trust stores of other systems.
5. Explain why the lab should not use `insecure-registries` as a shortcut.

### Exercise D — Diagnosing CI failure while laptop works

Suppose a developer can `docker pull` from an internal registry, yet a CI job using Buildx fails with `x509` when contacting the token service:

1. Record the **exact failing hostname**, Docker context, Buildx driver, and builder node.
2. Distinguish where CAs must be installed: laptop daemon, BuildKit builder, and `auth.example.com` endpoint.
3. Describe how to verify the certificate chain without disabling TLS verification.
4. Once TLS succeeds, propose how to verify token scope, `pull`/`push` rights, and credential helpers.
5. State measures to protect tokens passed via `docker login --password-stdin` and stored in CI.

### Completion criteria

You have met the objectives when you can separate **TLS server trust**, **mTLS client authentication**, **registry user/token authentication**, and **repository authorization**; inspect certificates with accurate hostname/SNI/chain; identify the right trust store for Docker Engine or BuildKit; troubleshoot x509/401/403 with evidence; and design registry/CI workflows without disabling TLS checks to function.

This is the foundation for secure registry operations across the Docker image lifecycle: building with Dockerfile/BuildKit, verifying artifacts, pushing to registries, pulling by digest, and deploying containers with Docker Engine or Compose.

### References

- [Docker Engine: Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/)
- [Docker Engine: Configure daemon with proxy](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Desktop: Networking and proxy configuration](https://docs.docker.com/desktop/features/networking/)
- [Docker: BuildKit registry configuration](https://docs.docker.com/build/buildkit/configure/)
- [Docker: Buildx create](https://docs.docker.com/reference/cli/docker/buildx/create/)
- [Docker CLI: docker login](https://docs.docker.com/reference/cli/docker/login/)
- [Docker CLI: docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/)
- [Docker CLI: docker image push](https://docs.docker.com/reference/cli/docker/image/push/)
- [Docker Distribution: Registry authentication](https://distribution.github.io/distribution/spec/auth/token/)
- [Docker Distribution: HTTP API V2](https://distribution.github.io/distribution/spec/api/)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate Profile](https://www.rfc-editor.org/rfc/rfc5280)
