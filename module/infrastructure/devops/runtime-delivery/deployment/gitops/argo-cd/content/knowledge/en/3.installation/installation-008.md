# Configuring Ingress, TLS, and gRPC or gRPC-Web Connectivity

An Argo CD endpoint must serve both the web UI and API calls from the CLI. Opening the login page does not prove the gRPC path works; connecting the CLI with `--grpc-web` also does not prove native gRPC traverses the proxy successfully.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. The goal is to clearly choose where TLS terminates, configure the ingress path to Argo CD, and validate each traffic type before using that endpoint to manage Applications, ApplicationSets, and GitOps deployments.

## 1. Understanding Connection Layers

```text
Browser or CLI
      |
      | DNS + TCP + TLS + application protocol
      v
Load balancer / ingress controller / gateway
      |
      | HTTP, HTTPS, or h2c per backend design
      v
Service argocd-server
      |
      v
Pod argocd-server
```

Every arrow must be configured accurately. For example, a client may complete a TLS handshake with the ingress, yet the ingress sends HTTP/1.1 to a route requiring gRPC over HTTP/2, causing the CLI to fail.

Decide first:

| Fact | Question |
|---|---|
| Hostname | Which name do clients use, and where does DNS point? |
| Client-facing TLS | Which component presents the certificate to browser/CLI? |
| Backend protocol | Is proxy-to-Argo CD traffic HTTP, h2c, or HTTPS/HTTP2? |
| CLI protocol | Using native gRPC, gRPC-Web, or supporting both? |
| Path | Is Argo CD at `/` or a subpath? |
| Config ownership | Does Helm, Kustomize, or a Git repo manage the resources? |

## 2. How HTTP, Native gRPC, and gRPC-Web Differ

| Traffic Type | Requirement to Understand | Evidence to Check |
|---|---|---|
| Web UI/HTTP API | Valid HTTP routes and public URL | Page loads, login succeeds, API requests succeed |
| Native gRPC | Path supports gRPC over HTTP/2, including backend forwarding | CLI executes RPCs over the native route |
| gRPC-Web | Encapsulates protocol for HTTP/proxy paths not serving native gRPC as expected | CLI runs with `--grpc-web` and operations succeed |

gRPC defines distinct RPC types and statuses; a seemingly normal HTTP response alone does not confirm an RPC succeeded. [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)

gRPC-Web is a different protocol from native gRPC and does not rely on HTTP/2 framing in the same way. Content-Types and how status/trailers are carried differ. Therefore, do not route everything mentioning `grpc` to the same backend protocol without understanding the matcher. [gRPC-Web Protocol](https://raw.githubusercontent.com/grpc/grpc/master/doc/PROTOCOL-WEB.md)

The Argo CD CLI provides `--grpc-web` to use gRPC-Web, useful when a proxy does not support HTTP/2 on the CLI path. This flag does not alter user permissions, skip TLS checks, or modify app manifests. [argocd login Options](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/)

## 3. Choosing a TLS Model Before Writing Routes

### 3.1. Terminate TLS at Ingress, Plaintext Backend

```text
Client -- HTTPS/TLS --> Edge -- HTTP or h2c --> argocd-server
```

The edge holds the external certificate. The Argo CD API server is configured not to serve TLS on the backend. For native gRPC, an `h2c` backend means cleartext HTTP/2 without TLS, not another name for HTTPS.

This model is straightforward for practice, though the edge–backend hop is not encrypted by Argo CD's TLS. It must match your environment's network policy and restrict direct backend access.

### 3.2. Terminate TLS at Edge and Re-Encrypt to Backend

```text
Client -- TLS A --> Edge -- TLS B --> argocd-server
```

Two independent TLS sessions exist. The proxy must use the right backend protocol and verify the Argo CD-side certificate per configured hostname/SNI/CA. A valid edge certificate does not automatically validate the backend certificate.

### 3.3. TLS Passthrough

```text
Client -- TLS passed through forwarder --> argocd-server
```

The Argo CD API server terminates TLS. The forwarding layer must support appropriate passthrough; it cannot simultaneously apply decrypted HTTP header/path rules on the same connection. Argo CD's certificate must match the hostname clients use.

Argo CD has its own TLS config and certificate Secret for the API server; `argocd-server-tls` serves TLS for `argocd-server` itself. It does not configure certificates for an external ingress controller. [Argo CD TLS Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/)

## 4. Distinguishing Three Easily Confused Settings

| Setting | Scope of Effect | Meaning |
|---|---|---|
| `server.insecure: "true"` or `argocd-server --insecure` | API server process | Disables TLS on that server's listener |
| `argocd ... --insecure` | Argo CD CLI | Skips verifying server certificate/hostname |
| `argocd ... --plaintext` | Argo CD CLI | Uses non-TLS connection |

They are not interchangeable. If clients still reach an HTTPS endpoint at the edge, disabling TLS on the backend server does not mean the CLI must pass `--plaintext`. If the client does not trust the edge certificate, adding `--grpc-web` will not fix trust either.

Client and server options have distinct scopes; read the command reference for each component before toggling flags. [Argo CD CLI](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/), [Argo CD Server TLS](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/#inbound-tls-options-for-argocd-server)

## 5. Preparing the Environment for the Traefik v3 Example

The hands-on example assumes **Traefik v3 is already installed**, with the Kubernetes CRD provider enabled and a `websecure` entryPoint. Multi-tenant Argo CD runs in namespace `argocd`, with Service `argocd-server` exposing port `80` targeting the API server Pods.

Examples use hostname `argocd.example.com`. Replace it with a name you control, with lab DNS or resolution configured and a matching certificate. Do not use the literal example name expecting public DNS/certificates to exist.

Also prepare:

- Traefik `IngressRoute` CRD compatible with the running controller version.
- Certificate/private key from a CA trusted by the lab browser/CLI.
- Permissions to create routes and TLS Secrets in namespace `argocd`.
- Identified management source for Argo CD ConfigMaps so changes are not overwritten.
- No stale routes sharing the same hostname causing conflicts or unexplained redirects.

Standard Kubernetes Ingress requires an implementing controller; annotations and protocol support depend on the implementation. `IngressRoute` below is a Traefik CRD, not `networking.k8s.io/v1 Ingress`. [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/), [Traefik IngressRoute](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/crd/http/ingressroute/)

Regarding controller selection, the community `kubernetes/ingress-nginx` project entered retirement as of March 2026; distinguish it from other NGINX products/controllers. This example uses Traefik already available in the lab. [Kubernetes: Ingress NGINX Retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)

## 6. Configuring Argo CD for Edge TLS Termination

### 6.1. Setting Plaintext Backend

Merge the following field into the managed source for `argocd-cmd-params-cm`, preserving existing settings:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  server.insecure: "true"
```

This is a choice for this lesson's edge-termination model. Do not apply this value to a design expecting Argo CD to terminate TLS or a proxy sending HTTPS to the backend.

Command parameters are passed to components per the installation method; after updating, ensure server Pods pick up the new configuration. If your install method does not trigger a rollout automatically, perform a controlled rollout of the server workload. With the standard Deployment name:

```bash
kubectl -n argocd rollout restart deployment/argocd-server
kubectl -n argocd rollout status deployment/argocd-server --timeout=180s
```

If Helm/GitOps manages the server, update the corresponding values/source and monitor the rollout, avoiding conflicting manual edits. [Argo CD Command Parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/)

### 6.2. Declaring the Public URL

Merge the URL into `argocd-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
```

This URL is Argo CD's external address, especially relevant when configuring SSO. It does not create DNS, routes, or certificates. [Argo CD Configuration: url](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

### 6.3. Checking Service and Backend

```bash
kubectl -n argocd get service argocd-server -o yaml
kubectl -n argocd get endpointslices -l kubernetes.io/service-name=argocd-server
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

Verify the route you are about to create targets the right Service port and the backend has ready endpoints. Port numbers `80`/`443` on a Service are routing configs and do not prove which protocol the process serves; check both server mode and target port.

## 7. Creating the Edge Certificate and Routes for Both Traffic Types

### 7.1. TLS Secret for Traefik

With a certificate/private key pair issued for your lab hostname, create a new Secret:

```bash
kubectl -n argocd create secret tls argocd-edge-tls --cert=cert.pem --key=key.pem
```

Adjust file paths to their secure storage location. Never put private keys into plaintext Git. If using cert-manager or another certificate issuer, let that tool manage the Secret; do not have multiple processes updating the same Secret simultaneously.

`argocd-edge-tls` is read by the ingress controller. Its role differs from `argocd-server-tls`, which the Argo CD process itself can read in server-TLS mode.

### 7.2. IngressRoute

Save the lab configuration:

```yaml
apiVersion: traefik.io/v1alpha1
kind: IngressRoute
metadata:
  name: argocd-edge
  namespace: argocd
spec:
  entryPoints:
    - websecure
  routes:
    - kind: Rule
      match: Host(`argocd.example.com`) && Header(`Content-Type`, `application/grpc`)
      priority: 20
      services:
        - name: argocd-server
          port: 80
          scheme: h2c
    - kind: Rule
      match: Host(`argocd.example.com`)
      priority: 10
      services:
        - name: argocd-server
          port: 80
  tls:
    secretName: argocd-edge-tls
```

Apply per your lab's config workflow, e.g., when the file is named `argocd-edge.yaml`:

```bash
kubectl apply -f argocd-edge.yaml
kubectl -n argocd get ingressroute argocd-edge
```

The higher-priority route catches native gRPC with the specified `Content-Type` and uses `h2c` to the plaintext backend. The fallback route serves HTTP traffic including UI and matching gRPC-Web paths. This gRPC/h2c splitting pattern for Traefik is documented by Argo CD; for clients sending other Content-Types, verify actual matchers rather than broadening them arbitrarily. [Argo CD: Traefik](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/#traefik-v30)

Traefik specifies that `tls.secretName` references a certificate Secret in the same namespace as the IngressRoute. Route priority and entryPoint must match the active controller config. [Traefik IngressRoute Configuration](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/crd/http/ingressroute/)

Resulting flows:

```text
UI/HTTP/gRPC-Web -- TLS --> Traefik -- HTTP --> Argo CD server
Native gRPC      -- TLS --> Traefik -- h2c  --> Argo CD server
```

There is no TLS on the two backend hops in this example. If encrypting this segment is required, switch to a backend-TLS design and configure Traefik's CA/SNI/protocol settings accordingly; do not simply enable server TLS while keeping `scheme: h2c`.

## 8. Verifying From DNS to RPC

### 8.1. Checking Name Resolution and Certificate

Confirm the hostname resolves to the ingress endpoint. Open `https://argocd.example.com/` in a browser and inspect the certificate: hostname/SAN, issuer/chain, and validity dates. Do not treat clicking past a certificate warning as a passing TLS verification.

If OpenSSL is available in your environment:

```bash
openssl s_client -connect argocd.example.com:443 -servername argocd.example.com -alpn h2 -verify_return_error
```

This lets you observe the TLS session and ALPN negotiated by the tool. OpenSSL's trust store may differ from your browser's; pass the appropriate lab CA when needed. Seeing ALPN `h2` on client–edge still does not prove edge–backend used HTTP/2 properly.

With an HTTP client, inspect response headers/redirects:

```bash
curl -I https://argocd.example.com/
```

In Windows PowerShell, `curl` is an alias; run `curl.exe` to invoke the curl binary. Inspect hostname, status code, and `Location`; an endless redirect loop must be analyzed before retrying login repeatedly.

### 8.2. Checking UI and Login

Verify the page loads, assets have no errors, and login succeeds with an assigned account/SSO. For SSO, check that identity provider URLs/callbacks match the public endpoint.

A passing UI is a separate check. Continue testing the CLI because routes and protocols can differ.

### 8.3. Checking Native gRPC

Ensure terminal flags or env vars do not force gRPC-Web during the native test:

```bash
argocd login argocd.example.com --name edge-native
argocd --argocd-context edge-native account get-user-info
argocd --argocd-context edge-native app list
```

Enter credentials at the prompt. An empty application list can be valid; what matters is that RPCs succeed with the expected identity/scope.

### 8.4. Checking gRPC-Web Separately

```bash
argocd login argocd.example.com --grpc-web --name edge-web
argocd --argocd-context edge-web account get-user-info --grpc-web
argocd --argocd-context edge-web app list --grpc-web
```

Using distinct context names keeps results separated. Never include passwords/tokens directly in commands or reports.

When gRPC-Web works while native gRPC fails, focus on Content-Type matching, HTTP/2/h2c, and the proxy path for native gRPC. Do not conclude all of Argo CD is broken or credentials are wrong from one failing protocol path.

## 9. If Your System Uses Standard Ingress or Gateway API

For `networking.k8s.io/v1 Ingress`, read the controller's docs on backend protocols, TLS termination/passthrough, and native gRPC support. Annotations on one controller are not portable to another. Some designs split UI and gRPC onto separate hostnames; some support a single hostname; gRPC-Web fits when existing HTTP paths cannot serve native gRPC.

Gateway API provides HTTP/gRPC route types and backend TLS policies depending on implementation capabilities. When choosing that path, check controller support for required resources/features and verify route acceptance status. Argo CD ingress docs include Gateway API examples by topology. [Argo CD Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/)

What must stay consistent when changing tools is the architecture: where TLS terminates, which protocol clients use, how the proxy speaks to the backend, and whether hostnames/paths are preserved cleanly.

## 10. When Running Under a Subpath

The main example mounts Argo CD at `/`. If serving at `https://platform.example.com/argo-cd`, align:

- How proxy routes match and forward the prefix.
- Which root path the API server uses.
- Which base href the UI uses to build asset URLs.
- Which root path the gRPC-Web CLI uses.
- Whether the external URL and SSO callbacks follow the same convention.

Argo CD provides command parameters such as `server.rootpath` and `server.basehref`; the CLI provides `--grpc-web-root-path`. They do not automatically fix broken rewrite rules in the proxy. [Argo CD Command Parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/)

Example invocation when the system is configured for a matching subpath:

```bash
argocd login platform.example.com --grpc-web --grpc-web-root-path /argo-cd
```

Do not just append a subpath in the browser URL and expect the API and CLI to infer the whole configuration. In a new lab, getting the endpoint working at root first narrows down root causes if you test subpaths later.

## 11. Diagnosing Errors Hop by Hop

| Symptom | Check First |
|---|---|
| DNS cannot resolve hostname | DNS records, resolver location, load balancer endpoint |
| Certificate name mismatch / untrusted | SANs, edge Secret, CA chain, hostname/SNI |
| HTTP↔HTTPS redirect loop | Termination location, server mode, forwarded scheme, and public URL |
| `502`/`503` | Backend Service/port, Ready endpoints, backend protocol, and proxy logs |
| UI works, native CLI fails | HTTP/2 on all required hops, Content-Type matcher, h2c/HTTPS backend |
| Native fails, gRPC-Web passes | Distinguish the two routes and proxy protocol handling |
| CLI receives HTML or Content-Type error | Request hit UI/default route, redirect, or proxy auth page |
| Login succeeds, operations denied | Identity and RBAC, not just ingress |
| UI missing assets/API under subpath | Consistency across root path, base href, and rewrites |
| Long sessions/log streams cut off | Load balancer and proxy timeouts/buffering/streaming settings |

Collect timestamps, host, path, status codes, and matched router/backend from controller logs. Cross-reference with `argocd-server` logs to see whether requests reached the server or stopped at the edge. Never put tokens/cookies into shared logs.

Kubernetes inspection commands:

```bash
kubectl -n argocd describe ingressroute argocd-edge
kubectl -n argocd get service argocd-server
kubectl -n argocd get endpointslices -l kubernetes.io/service-name=argocd-server
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

To compare the direct path against the edge within this lesson's exact HTTP backend model:

```bash
kubectl -n argocd port-forward svc/argocd-server 8080:80
```

This loopback path reaches a plaintext backend, so direct CLI checks must use the matching mode, e.g., `--plaintext` when connecting to `localhost:8080`. It is only a lab isolation technique; the external endpoint remains HTTPS. Do not apply that test verbatim if the backend still has TLS enabled.

## 12. Keeping Configuration and Acceptance Criteria Clear

Store routes, public URLs, and command parameters in a managed configuration source. For TLS Secrets, use an appropriate certificate issuance/rotation mechanism instead of committing private keys to Git. After certificate renewal, verify real clients receive the new certificate from the right termination layer.

An acceptance record should contain:

| Item | Value/Evidence |
|---|---|
| Hostname and DNS | Actual endpoint reached by clients |
| Termination | Edge, backend re-encryption, or passthrough |
| Certificate | Where managed, SAN/issuer/expiry, and renewal verification |
| Backend | Service/port, HTTP/h2c/HTTPS, and server mode |
| UI | Page load and login results |
| Native gRPC | RPC results and dedicated test context |
| gRPC-Web | RPC results and flags/root path if used |
| Limitations | Untested protocols, SSO, streams, or topologies |

You should be able to explain why UI and CLI can behave differently, where TLS terminates, and which side each flag affects. Once those three points are clear, fixing routes, certificates, or backend protocols rests on evidence rather than guessing connection flags.
