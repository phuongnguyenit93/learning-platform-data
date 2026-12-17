# Configuring TLS and Verifying Upstream gRPC Identity

## 1. Why Protect the Hop from Nginx to the gRPC Backend?

In a reverse proxy architecture, clients typically call a single endpoint while Nginx forwards RPC calls to internal services:

```text
gRPC client
    │
    │ HTTP/2 + TLS (hop 1)
    ▼
Nginx reverse proxy
    │
    │ HTTP/2 + TLS (hop 2: grpcs://)
    ▼
gRPC backend
    │
    ▼
Database / other services
```

A common setup has clients using TLS to Nginx, while Nginx forwards requests as plaintext gRPC to the backend. That is the **TLS termination at Nginx** model. If the backend runs on a different machine, across cloud networks, Kubernetes nodes, or shared networks, data on the Nginx–backend hop may need independent encryption and authentication.

Nginx supports proxying gRPC over TLS using the **`grpcs://`** scheme in the **`grpc_pass`** directive. However, two goals must be distinguished:

1. **Transport encryption:** gRPC traffic between Nginx and the backend travels over TLS.
2. **Backend identity verification:** Nginx checks the backend certificate, CA chain, and the service name Nginx intends to connect to.

Simply configuring `grpc_pass grpcs://...;` does not guarantee the backend is authenticated. By default in the gRPC module, upstream certificate verification is off; SNI is also not sent unless enabled. This lesson guides you through explicitly enabling and configuring those mechanisms.

This lesson belongs to the **gRPC** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; the content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish client–Nginx TLS from Nginx–gRPC backend TLS.
2. Explain why gRPC requires HTTP/2 and why `grpc_pass` is used instead of `proxy_pass`.
3. Configure `grpc_pass grpcs://...` for a single backend or an `upstream` group.
4. Enable certificate verification using `grpc_ssl_verify` and `grpc_ssl_trusted_certificate`.
5. Set the verification name and SNI using `grpc_ssl_name` and `grpc_ssl_server_name`.
6. Distinguish socket addresses, TLS/SNI names, and HTTP authority/Host of a service.
7. Configure mTLS so the backend verifies the client certificate presented by Nginx.
8. Design timeouts, retries, and logging appropriate for unary or streaming RPCs.
9. Practice creating an internal CA, a TLS gRPC backend, and testing through Nginx with `grpcurl`.

## 2. gRPC, HTTP/2, and the Role of Nginx

gRPC is a Remote Procedure Call (RPC) framework. A gRPC call is typically represented as an HTTP/2 request with a path formatted as:

```text
/package.Service/Method
```

Payloads are commonly encoded with Protocol Buffers; responses can carry messages and metadata in HTTP/2 headers/trailers. Application gRPC status is transmitted via the `grpc-status` trailer, so you cannot look solely at the HTTP status to conclude whether an RPC succeeded or failed.

Nginx provides the `ngx_http_grpc_module` module to proxy gRPC to a gRPC service. This module requires HTTP/2 support in the Nginx build. When Nginx receives gRPC over TLS from clients, the frontend must serve HTTP/2; when Nginx calls a gRPC backend over TLS, the module uses `grpcs://`.

### 2.1. Plaintext gRPC vs. TLS gRPC Upstream

Two common schemes of `grpc_pass`:

```nginx
# Unencrypted gRPC on the upstream hop:
grpc_pass grpc://127.0.0.1:9000;

# gRPC over TLS on the upstream hop:
grpc_pass grpcs://127.0.0.1:9443;
```

`grpc://` does not enable TLS. `grpcs://` initiates a TLS connection to the gRPC server. The backend must actually listen for gRPC over TLS and support HTTP/2; changing the scheme in Nginx cannot turn a plaintext port into TLS.

gRPC over TLS typically uses ALPN to negotiate the `h2` protocol. A successful TLS handshake without negotiating HTTP/2 can still prevent gRPC from working. Check both certificates and the application protocol on the upstream hop.

### 2.2. Frontend HTTP/2

Example Nginx server receiving gRPC clients over TLS:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-private.key;

    location / {
        grpc_pass grpcs://grpc_backend.internal.test:9443;
    }
}
```

The `http2 on;` directive is the configuration method in newer Nginx versions. In older versions, the common syntax is `listen 443 ssl http2;`; use the syntax supported by your installed version. The HTTP/2 module must be built/enabled in Nginx.

When gRPC clients connect to the frontend over TLS, the frontend certificate must be valid for the name used by the client. Configuring a frontend certificate does not replace verifying the backend certificate on the second hop.

### 2.3. Why Use grpc_pass Instead of proxy_pass?

`proxy_pass` is intended for regular HTTP reverse proxying. gRPC uses HTTP/2 framing and trailers per the gRPC protocol; Nginx needs the gRPC module to forward those semantics properly.

```nginx
# Use for gRPC:
location / {
    grpc_pass grpcs://grpc_backend.internal.test:9443;
}

# Do not use proxy_pass as a substitute for grpc_pass for standard gRPC:
# location / {
#     proxy_pass https://grpc_backend.internal.test:9443;
# }
```

Do not mechanically apply `proxy_ssl_*` to `grpc_pass`. The gRPC module has its own directive group `grpc_ssl_*`, as well as `grpc_connect_timeout`, `grpc_read_timeout`, and `grpc_send_timeout`.

## 3. Two Independent TLS Sessions in the Re-Encryption Model

When the client uses TLS to Nginx and Nginx uses TLS to the backend, there are two separate TLS sessions:

```text
Client                    Nginx                         gRPC backend
  │                         │                                  │
  │ ClientHello             │                                  │
  ├────────────────────────>│                                  │
  │<──── Server cert A ─────┤                                  │
  │                         │                                  │
  │     TLS session A       │ ClientHello + SNI                │
  │                         ├─────────────────────────────────>│
  │                         │<──── Server cert B ──────────────┤
  │                         │                                  │
  │                         │ Verify CA + certificate name     │
  │                         │                                  │
  │                         │     TLS session B                │
  │                         │                                  │
  │<══════ gRPC response ═══╪════ gRPC over HTTP/2 ═══════════>│
```

Nginx decrypts the request from session A, processes routing, and creates a new gRPC request over session B. Therefore:

- The frontend certificate is verified by the **client**.
- The upstream certificate is verified by **Nginx**.
- The trusted CA on the client and the trusted CA in Nginx may be different.
- SNI on the client–Nginx hop and SNI on the Nginx–backend hop are two values that may differ.
- Upstream TLS does not automatically encrypt other hops, such as backend to database.

This is the **TLS termination + TLS re-encryption** model. It is not TLS passthrough; Nginx is a TLS endpoint on both sides.

## 4. Essential grpc_ssl_* Directives

Nginx has a dedicated group of TLS directives for the gRPC module:

| Directive | Function |
|---|---|
| `grpc_ssl_verify on;` | Enables verification of the upstream gRPC server certificate |
| `grpc_ssl_trusted_certificate file;` | Specifies the PEM file containing trusted CAs used to verify the server |
| `grpc_ssl_verify_depth N;` | Limits certificate chain depth |
| `grpc_ssl_server_name on;` | Enables sending the server name via TLS SNI |
| `grpc_ssl_name name;` | Selects the name used to verify the certificate and as SNI when SNI is enabled |
| `grpc_ssl_protocols ...;` | Restricts TLS versions allowed to the upstream |
| `grpc_ssl_ciphers ...;` | Configures cipher suites using OpenSSL syntax |
| `grpc_ssl_session_reuse on;` | Allows TLS session reuse |
| `grpc_ssl_certificate file;` | Client certificate presented by Nginx to the backend when using mTLS |
| `grpc_ssl_certificate_key file;` | Private key corresponding to the client certificate |
| `grpc_ssl_crl file;` | CRL file if certificate revocation checking is required by policy |

These directives can be placed in `http`, `server`, or `location` context per module documentation. Place them in an appropriately narrow scope and inspect the merged configuration to avoid having a location override verification settings.

### 4.1. Defaults with Security Implications

According to Nginx gRPC module documentation:

| Directive | Default | Consequence |
|---|---|---|
| `grpc_ssl_verify` | `off` | Backend certificate is not verified by default |
| `grpc_ssl_server_name` | `off` | SNI is not sent by default |
| `grpc_ssl_name` | Host extracted from the host part of `grpc_pass` | If using an upstream group name, the default may be the group name |
| `grpc_ssl_verify_depth` | `1` | Default verification chain depth is 1 |
| `grpc_ssl_protocols` | `TLSv1.2 TLSv1.3` | Only permits these versions per current documentation |
| `grpc_ssl_session_reuse` | `on` | Enables TLS session reuse |

**Key point:** `grpcs://` enables TLS but does not enable certificate verification automatically. To authenticate the backend, enable `grpc_ssl_verify on;`, specify a trusted CA, and ensure the certificate name matches.

Do not use `grpc_ssl_verify off;` as a permanent fix for broken certificates, untrusted self-signed certificates, or hostname mismatches.

### 4.2. grpc_ssl_trusted_certificate Is Not a Private Key

`grpc_ssl_trusted_certificate` points to a PEM file containing the CAs that Nginx trusts to verify the **upstream server certificate**.

This file is not:

- The backend's private key.
- The frontend certificate used in `ssl_certificate`.
- The client certificate Nginx uses for mTLS.
- An allowlist of permitted IPs.

If the backend uses an internal CA, put the appropriate root/intermediate CAs into the trust file. Do not add an arbitrary certificate just to bypass verify errors.

## 5. SNI, Verification Name, and Connection Address

A common mistake occurs when the backend has an internal IP while its certificate is issued for a service DNS name.

Suppose:

- Nginx connects to socket `10.0.0.21:9443`.
- The backend certificate has SAN `DNS:orders.grpc.internal`.
- The backend uses SNI to select a virtual host/certificate.
- Nginx must verify the certificate against the name `orders.grpc.internal`.

Configuration:

```nginx
location / {
    grpc_pass grpcs://10.0.0.21:9443;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
    grpc_ssl_verify_depth 2;
}
```

| Component | Value | Role |
|---|---|---|
| Connection address | `10.0.0.21:9443` | TCP socket Nginx connects to |
| `grpc_ssl_name` | `orders.grpc.internal` | Name used for certificate verification and SNI when enabled |
| `grpc_ssl_server_name` | `on` | Allows sending SNI in the TLS ClientHello |
| `grpc_ssl_verify` | `on` | Requires verification of the backend certificate |
| Trusted CA | `internal-grpc-ca.pem` | CA that signed the backend certificate |

**SNI and hostname verification are related but not synonymous.** SNI helps the backend select the right certificate during the TLS handshake. Hostname verification checks whether the certificate matches the identity Nginx expects. `grpc_ssl_name` specifies the name; `grpc_ssl_server_name on;` enables sending that name over SNI.

### 5.1. When Using an Upstream Group Name

Example:

```nginx
upstream grpc_pool {
    server 10.0.0.21:9443;
    server 10.0.0.22:9443;
}

location / {
    grpc_pass grpcs://grpc_pool;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
}
```

The group name `grpc_pool` is a routing name in the Nginx configuration. It is not necessarily a DNS name present in the certificate SAN. If left at default, the name taken from the host in `grpc_pass` may not match the certificate. Explicitly set `grpc_ssl_name` to the issued service identity.

Backends in the group must present valid certificates for the shared service name `orders.grpc.internal` according to system policy. Each node can hold its own key; sharing a single private key is not required. What matters is that the identity verifies properly and the CA is trusted.

### 5.2. gRPC Host/Authority Is a Separate Layer

HTTP/2 uses the `:authority` pseudo-header instead of HTTP/1.1's Host representation. `grpc_set_header` can set headers sent to the gRPC upstream, for example:

```nginx
grpc_set_header Host orders.grpc.internal;
```

The Host/authority header serves HTTP/gRPC routing at the backend. It does not replace `grpc_ssl_name` or SNI; the TLS handshake occurs before the HTTP/2 request is sent. When backends route by authority, configure both layers correctly.

## 6. Complete Configuration: Nginx Receiving TLS gRPC and Calling TLS Upstream

The example below uses a group of gRPC backends:

```nginx
# In the http context:
upstream orders_grpc_pool {
    server 10.0.0.21:9443;
    server 10.0.0.22:9443;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    # Certificate for client -> Nginx.
    ssl_certificate     /etc/nginx/tls/grpc-public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-public.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        # HTTP/2 gRPC over TLS to the upstream group.
        grpc_pass grpcs://orders_grpc_pool;

        # TLS identity of the backend service.
        grpc_ssl_server_name on;
        grpc_ssl_name orders.grpc.internal;

        # Verify backend certificate.
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
        grpc_ssl_verify_depth 2;
        grpc_ssl_protocols TLSv1.2 TLSv1.3;

        # Authority/Host received by the gRPC backend.
        grpc_set_header Host orders.grpc.internal;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;
    }
}
```

Conditions that must hold:

1. The Nginx build has the HTTP/2 module and gRPC module.
2. The frontend certificate is valid for `grpc.example.test`.
3. Backends `10.0.0.21:9443` and `10.0.0.22:9443` genuinely speak gRPC over TLS/HTTP/2.
4. Both backend certificates contain a SAN matching `orders.grpc.internal`.
5. The trusted CA file matches the signing chain of the backend certificates.
6. The backend accepts the authority/Host sent by Nginx.
7. Firewalls, DNS, and routing allow Nginx to connect to both nodes.

If the backend only runs plaintext gRPC, use `grpc://` instead of `grpcs://`; if the backend uses TLS while Nginx uses `grpc://`, the protocols mismatch and requests will fail.

### HTTP/2 Syntax by Nginx Version

The example uses:

```nginx
listen 443 ssl;
http2 on;
```

For older Nginx versions without the `http2 on;` directive, the common syntax is:

```nginx
listen 443 ssl http2;
```

Choose the syntax matching your installed version; do not declare both styles mechanically. You can check the version and build modules with `nginx -V`.

## 7. Mutual TLS: Backend Requires a Client Certificate from Nginx

TLS server authentication lets Nginx verify the backend. In some environments, the backend also requires **mutual TLS (mTLS)**: Nginx must present a client certificate so the backend verifies the proxy's identity.

```text
Nginx (gRPC TLS client)                  gRPC backend (TLS server)
          │                                         │
          ├──── ClientHello + SNI ─────────────────>│
          │<─── Server certificate ─────────────────┤
          ├─ Verify backend CA + hostname           │
          │<─── CertificateRequest (mTLS) ──────────┤
          ├──── Client certificate + proof of key ─>│
          │                      Backend verify CA/client identity
          └──────── TLS session established ─────────┘
```

The diagram depicts logical flow, not the exact byte order of every TLS version.

### 7.1. Nginx-Side Configuration

```nginx
location / {
    grpc_pass grpcs://orders.grpc.internal:9443;

    # Verify backend server:
    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/backend-server-ca.pem;
    grpc_ssl_verify_depth 2;

    # Client certificate Nginx presents to the backend:
    grpc_ssl_certificate     /etc/nginx/mtls/nginx-grpc-client.crt;
    grpc_ssl_certificate_key /etc/nginx/mtls/nginx-grpc-client.key;
}
```

The two certificate groups serve different roles:

- `grpc_ssl_trusted_certificate`: the CA Nginx trusts to verify the **backend certificate**.
- `grpc_ssl_certificate`: the **client** certificate Nginx presents to the backend.
- `grpc_ssl_certificate_key`: the private key corresponding to the client certificate.

The backend must be configured to trust the CA that issued Nginx's client certificate and require client certificates during the TLS handshake. Setting `grpc_ssl_certificate` in Nginx does not by itself make the backend accept it.

### 7.2. The Backend Must Trust the Client CA

The gRPC backend must:

1. Enable client certificate requirement in its TLS configuration.
2. Trust the CA that issued Nginx's client certificate.
3. Inspect the client certificate identity and enforce service policy.
4. Reject invalid certificates or those not belonging to an authorized group.

If the backend is a TLS gateway sitting in front of a plaintext gRPC application, the gateway verifies mTLS and forwards internally. In that case, design controlled identity metadata across the gateway; the downstream application does not automatically know which certificate was verified.

mTLS authenticates the **service/proxy at the connection layer**. It does not replace end-user authentication, tokens, authorization, or per-RPC call permissions.

## 8. CA, Certificate Chain, and SAN

For Nginx to verify the upstream, the backend certificate must have a valid trust chain and identity:

```text
Root CA
  └── Intermediate CA (if any)
        └── gRPC backend server certificate
              SAN: DNS:orders.grpc.internal
              EKU: serverAuth
```

Items to verify:

- **SAN (Subject Alternative Name):** contains the DNS name or IP that Nginx verifies.
- **Issuer/chain:** the certificate is signed by a CA in the trusted certificate file, or a chain leading to a trusted CA.
- **Validity period:** the certificate is neither expired nor not-yet-valid.
- **Key usage/EKU:** appropriate for server authentication.
- **Private key:** the backend possesses the matching private key and does not expose it to Nginx.
- **Intermediate:** the backend sends the required chain; Nginx's CA bundle includes trusted root/intermediates by design.

You can test the backend certificate with OpenSSL:

```bash
openssl s_client \
  -connect 10.0.0.21:9443 \
  -servername orders.grpc.internal \
  -alpn h2 \
  -CAfile /etc/nginx/ca/internal-grpc-ca.pem \
  -verify_hostname orders.grpc.internal \
  -verify_return_error < /dev/null
```

Important parameters:

| Option | Role |
|---|---|
| `-connect` | TCP socket address |
| `-servername` | Sends SNI name in TLS ClientHello |
| `-alpn h2` | Proposes HTTP/2 negotiation |
| `-CAfile` | Specifies trusted CA |
| `-verify_hostname` | Verifies hostname in certificate |
| `-verify_return_error` | Fails on verification failure |

Successful certificate verification does not prove business RPCs work. You still need a real gRPC client to test HTTP/2, service/method, and messages.

## 9. Timeouts, Deadlines, and Retries in gRPC

gRPC can handle short RPCs, long RPCs, and streaming. Nginx timeouts and application deadlines are two different concepts.

### 9.1. The grpc_* Timeouts

| Directive | Commonly Documented Default | Meaning |
|---|---:|---|
| `grpc_connect_timeout` | `60s` | Time to establish a connection to the gRPC upstream |
| `grpc_send_timeout` | `60s` | Interval between successive writes of requests to the upstream |
| `grpc_read_timeout` | `60s` | Interval between successive reads of responses from the upstream |

`grpc_connect_timeout` typically cannot exceed a limit of roughly 75 seconds due to system constraints. `grpc_send_timeout` and `grpc_read_timeout` are not the total transfer time for the entire request/response; they track the gap between two consecutive I/O operations.

For example, a streaming RPC can live longer than 60 seconds if data continues arriving within the allowed interval:

```text
Server sends message/heartbeat
  0s ─── 20s ─── 40s ─── 60s ─── 80s

grpc_read_timeout = 30s
Each silent gap is 20s, so the connection can continue.
```

If the server stays silent for more than 30 seconds, Nginx may close the connection even if the RPC has not reached its business deadline.

### 9.2. Overall Deadlines Must Be Managed by the Client/Application

An RPC that must finish within 2 seconds should have an overall deadline on the client or at the application layer. `grpc_read_timeout` does not replace a deadline because the server could send partial responses before each timeout interval and extend indefinitely if no other limit exists.

When the client cancels an RPC or the deadline expires, the backend application must handle cancellation and release associated work. An Nginx timeout only closes the connection stream at the proxy; it does not guarantee background work inside the backend automatically stops.

### 9.3. Retries Can Repeat Operations

Nginx supports `grpc_next_upstream` to pass a request to another server under certain conditions:

```nginx
location / {
    grpc_pass grpcs://orders_grpc_pool;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 5s;
}
```

Exercise caution with side-effecting RPCs. A gRPC call is typically represented as HTTP POST. If the backend already executed the transaction but the connection failed before Nginx received the response, retrying can execute the operation a second time if non-idempotent retries are allowed.

`grpc_next_upstream non_idempotent` can allow retrying non-idempotent requests under corresponding conditions. Do not enable that option just to reduce error rates unless you have idempotency keys, deduplication, or transaction safeguards.

Additionally, gRPC status resides in trailers; final HTTP status and gRPC application status are not synonymous. An RPC can have HTTP 200 while the `grpc-status` trailer indicates an application error. Do not assume every failed gRPC status will automatically be treated like `http_503` in retry policies.

## 10. Lab: Creating a CA and Certificates for a gRPC Backend

This lab uses a Go gRPC health server with TLS, Nginx as a gRPC reverse proxy, and `grpcurl` as the client. Nginx receives TLS/HTTP2 from the client and creates a new TLS/HTTP2 connection to the backend. This is a practical guide; commands were not executed against a live environment while authoring the lesson.

Prerequisites:

- Nginx with the HTTP/2 and gRPC modules.
- OpenSSL, Go, and `grpcurl`.
- Loopback ports 18443 and 19443 unused.
- Environment able to download Go dependencies if not cached.

### 10.1. Create the Lab CA

```bash
mkdir -p /tmp/nginx-grpc-tls
cd /tmp/nginx-grpc-tls
umask 077

openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 7 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=Nginx gRPC Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

`ca.key` is the lab CA's private key and must be protected; `ca.crt` is the CA certificate used to verify servers in this lab. Do not use this CA as a production CA, do not commit private keys to Git, and do not add it to system-wide trust stores.

### 10.2. Create the Backend Certificate

The backend will listen on `127.0.0.1:19443`, while Nginx verifies it under the name `backend.grpc.test`. The certificate includes the matching DNS SAN and loopback IP for convenient direct client testing.

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.grpc.test"

cat > backend.ext <<'EOF'
subjectAltName=DNS:backend.grpc.test,IP:127.0.0.1
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in backend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out backend.crt -days 7 -sha256 -extfile backend.ext
```

### 10.3. Create the Nginx Frontend Certificate

The lab client connects to `127.0.0.1:18443`. Create a frontend certificate with the matching IP SAN:

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout frontend.key -out frontend.csr \
  -subj "/CN=127.0.0.1"

cat > frontend.ext <<'EOF'
subjectAltName=IP:127.0.0.1
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in frontend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out frontend.crt -days 7 -sha256 -extfile frontend.ext
```

Both certificates are signed by the lab CA. The frontend certificate is for client → Nginx; the backend certificate is for Nginx → gRPC server. They are two distinct identities.

### 10.4. Verify Certificates

```bash
openssl verify -CAfile ca.crt backend.crt
openssl verify -CAfile ca.crt frontend.crt

openssl x509 -in backend.crt -noout -subject -issuer -dates -ext subjectAltName
openssl x509 -in frontend.crt -noout -subject -issuer -dates -ext subjectAltName
```

Both `verify` commands are expected to return `OK`. This checks the basic CA chain; subsequent gRPC/TLS tests will also verify hostname, SNI, and HTTP/2.

## 11. Lab: Running a TLS gRPC Backend in Go

### 11.1. Initialize the Program

In the lab directory:

```bash
go mod init grpc-tls-lab
go get google.golang.org/grpc
```

Create `main.go`:

```go
package main

import (
    "log"
    "net"

    "google.golang.org/grpc"
    "google.golang.org/grpc/credentials"
    "google.golang.org/grpc/health"
    healthpb "google.golang.org/grpc/health/grpc_health_v1"
)

func main() {
    creds, err := credentials.NewServerTLSFromFile("backend.crt", "backend.key")
    if err != nil {
        log.Fatalf("load TLS credentials: %v", err)
    }

    listener, err := net.Listen("tcp", "127.0.0.1:19443")
    if err != nil {
        log.Fatalf("listen: %v", err)
    }

    server := grpc.NewServer(grpc.Creds(creds))
    healthServer := health.NewServer()
    healthServer.SetServingStatus("", healthpb.HealthCheckResponse_SERVING)
    healthpb.RegisterHealthServer(server, healthServer)

    log.Println("gRPC TLS backend listening on 127.0.0.1:19443")
    if err := server.Serve(listener); err != nil {
        log.Fatalf("serve: %v", err)
    }
}
```

Run the backend:

```bash
go run main.go
```

The server binds only to loopback in the lab and provides the gRPC health service. It uses the created backend certificate. This is not a production application; it has no authentication, authorization, rate limiting, or business methods.

### 11.2. Create a Proto Descriptor for grpcurl

Create `health.proto`:

```protobuf
syntax = "proto3";

package grpc.health.v1;

service Health {
  rpc Check(HealthCheckRequest) returns (HealthCheckResponse);
}

message HealthCheckRequest {
  string service = 1;
}

message HealthCheckResponse {
  enum ServingStatus {
    UNKNOWN = 0;
    SERVING = 1;
    NOT_SERVING = 2;
    SERVICE_UNKNOWN = 3;
  }
  ServingStatus status = 1;
}
```

This proto file describes the `Check` method of the gRPC health service so `grpcurl` knows the request/response structure; the Go server already registered the standard service from the gRPC library.

### 11.3. Test the Backend Directly Before Routing Through Nginx

```bash
grpcurl \
  -import-path . \
  -proto health.proto \
  -cacert ca.crt \
  127.0.0.1:19443 \
  grpc.health.v1.Health/Check
```

Because the backend certificate contains SAN `IP:127.0.0.1`, grpcurl can verify the name when connecting directly to loopback. Expected output includes status `SERVING`. If the command fails, troubleshoot backend TLS/gRPC before adding Nginx to the path.

You can check TLS/ALPN independently:

```bash
openssl s_client \
  -connect 127.0.0.1:19443 \
  -servername backend.grpc.test \
  -alpn h2 \
  -CAfile ca.crt \
  -verify_hostname backend.grpc.test \
  -verify_return_error < /dev/null
```

Expect certificate verification to succeed and ALPN to negotiate `h2` if server/client support it. A successful TLS handshake without matching HTTP/2 is still insufficient to prove RPC functionality.

## 12. Lab: Configuring Nginx to Verify the gRPC Upstream

Place the following block inside Nginx's `http` context. If the file lives in `/etc/nginx/conf.d/*.conf` already included from `http`, do not nest another `http` block.

```nginx
upstream grpc_tls_backend {
    server 127.0.0.1:19443;
}

server {
    listen 127.0.0.1:18443 ssl;
    http2 on;
    server_name grpc-front.test;

    # TLS certificate for client -> Nginx.
    ssl_certificate     /tmp/nginx-grpc-tls/frontend.crt;
    ssl_certificate_key /tmp/nginx-grpc-tls/frontend.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        grpc_pass grpcs://grpc_tls_backend;

        # Verify backend identity by DNS SAN.
        grpc_ssl_server_name on;
        grpc_ssl_name backend.grpc.test;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /tmp/nginx-grpc-tls/ca.crt;
        grpc_ssl_verify_depth 2;
        grpc_ssl_protocols TLSv1.2 TLSv1.3;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 30s;
    }
}
```

In this example:

- Nginx accepts TLS/HTTP2 on `127.0.0.1:18443`.
- Nginx connects to upstream socket `127.0.0.1:19443`.
- The backend certificate is checked against `backend.grpc.test`.
- SNI is sent via `grpc_ssl_server_name on;`.
- The trusted CA is `ca.crt`.
- The frontend certificate and backend certificate are two separate files.

The upstream name `grpc_tls_backend` is only for routing; it is not the SAN name. `grpc_ssl_name backend.grpc.test;` specifies the identity to verify.

### Validate and Reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18443|:19443'
```

Only reload when `nginx -t` succeeds. If Nginx cannot read the certificate/key or the HTTP/2 directive is unsupported, fix according to your actual version/modules and file permissions.

## 13. Testing Through Nginx and Controlled Fault Injection

### 13.1. Calling gRPC Through Nginx

```bash
grpcurl \
  -import-path . \
  -proto health.proto \
  -cacert ca.crt \
  127.0.0.1:18443 \
  grpc.health.v1.Health/Check
```

The expected output remains `SERVING`. The call travels through the Nginx frontend to the TLS backend. The client verifies the frontend certificate; Nginx verifies the backend certificate.

If calling the backend directly succeeds while calling through Nginx fails, check the Nginx error log and `grpc_ssl_*` directives.

### 13.2. Testing Hostname Mismatch

In the lab, temporarily change:

```nginx
grpc_ssl_name wrong.grpc.test;
```

Keep `grpc_ssl_verify on;` and `grpc_ssl_server_name on;`. After `nginx -t` and reload, invoke again with grpcurl. The backend certificate lacks SAN `wrong.grpc.test`, so identity verification is expected to fail; the client may receive a gRPC transport/Unavailable error or a gateway error.

Restore `grpc_ssl_name backend.grpc.test;`, then test and reload again. Do not disable verification to "fix" a hostname mismatch.

### 13.3. Testing an Untrusted CA

You can temporarily point `grpc_ssl_trusted_certificate` to a different CA that did not sign the backend certificate. The connection must fail at the chain verification step. Restore the correct `ca.crt` after testing.

This test helps separate:

- TCP connectivity works.
- The TLS handshake can start.
- Whether the certificate chain is trusted.
- Whether the server name matches.
- Whether HTTP/2/gRPC operates properly.

These are distinct conditions.

### 13.4. Wrong Scheme or Plaintext Backend

If the backend only supports plaintext gRPC while Nginx uses `grpcs://`, the TLS handshake will fail. If the backend requires TLS while Nginx uses `grpc://`, the two sides will likewise fail to agree on the protocol.

Verify the actual scheme, listener, and port. Do not assume TLS just because a port is 443 or 9443; confirm the service genuinely speaks TLS and HTTP/2.

### 13.5. Cleaning Up the Lab

Stop the Go server with `Ctrl+C`. Remove only the lab server block, run `nginx -t`, and reload a valid configuration. Once no configuration references the certificates, delete the test files you created under `/tmp/nginx-grpc-tls`. Do not delete configuration files or keys outside the lab scope.

## 14. Logging and Distinguishing TLS Errors from gRPC Errors

A gRPC request can fail at multiple layers:

1. DNS/TCP cannot connect.
2. TLS handshake fails.
3. Certificate chain or hostname is invalid.
4. TLS succeeds, but HTTP/2/ALPN is incompatible.
5. gRPC method/path does not exist.
6. Application returns a failed gRPC status in trailers.
7. Timeout or backend cuts the stream.

Example access log in the `http` context:

```nginx
log_format grpc_upstream_diag
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
```

In the frontend server:

```nginx
access_log /var/log/nginx/grpc_upstream.log grpc_upstream_diag;
error_log  /var/log/nginx/error.log warn;
```

Variables:

| Variable | Meaning |
|---|---|
| `$upstream_addr` | Address of the peer Nginx contacted |
| `$upstream_status` | Upstream HTTP status if available |
| `$upstream_connect_time` | Time to connect to upstream, which may include TLS setup |
| `$upstream_header_time` | Time to receive response headers |
| `$upstream_response_time` | Time to receive upstream response |
| `$request_time` | Total request processing time at Nginx |
| `$status` | HTTP status Nginx sent to the client |

**Do not equate `$status` with gRPC status.** A response with HTTP 200 can still carry an error `grpc-status` in HTTP/2 trailers. Basic HTTP access logs do not necessarily capture full gRPC business status; use application metrics/logs or client tracing.

If the TLS handshake fails before an HTTP response exists, `$upstream_status` may lack a useful application code. Read the error log and test with `openssl s_client` from Nginx's exact network namespace.

### Error Messages to Recognize

| Symptom | Root Causes to Check |
|---|---|
| `certificate verify failed` | Untrusted CA, missing chain, expired certificate, or verification failure |
| `hostname mismatch` | `grpc_ssl_name` does not match SAN |
| Backend returns unexpected certificate | SNI off/wrong or backend virtual host picks default certificate |
| `wrong version number` | Using `grpcs` against a plaintext listener or wrong scheme/port |
| TLS succeeds, gRPC fails | ALPN/HTTP2, service path, protobuf, method, or backend protocol |
| HTTP 502 | Upstream connection/handshake/protocol failure or gateway error |
| HTTP 504 | Connect/send/read timeout per configuration |
| HTTP 200 with error grpc-status | gRPC application-layer error; inspect trailers and service logs |

## 15. Common Configuration Mistakes

| Configuration or Symptom | Issue | Fix |
|---|---|---|
| Using `proxy_pass https://...` for gRPC | Uses HTTP proxy module instead of gRPC module | Use `grpc_pass grpcs://...` |
| Only changing `grpc://` to `grpcs://` | TLS is active, yet verify remains off by default | Enable `grpc_ssl_verify on;` and configure CA/name |
| Verify on without specifying proper CA | Nginx lacks a proper trust source for the backend | Use `grpc_ssl_trusted_certificate` with a valid CA |
| CA present but wrong name | Certificate does not match expected identity | Issue proper SAN or set `grpc_ssl_name` properly |
| Using upstream group name as TLS name | Group name may not be in SAN | Set `grpc_ssl_name` to the service name |
| Not enabling SNI | Backend selects default certificate/virtual host | `grpc_ssl_server_name on;` |
| Confusing `ssl_certificate` with `grpc_ssl_certificate` | Certificate configured on the wrong direction | Separate frontend server cert and mTLS client cert |
| Enabling client cert only on Nginx | Backend neither trusts nor requires mTLS | Configure CA/client-auth on the backend |
| Client to Nginx not using HTTP/2 | gRPC frontend does not receive the right protocol | Enable HTTP/2 and check ALPN h2 |
| Backend has TLS without HTTP/2 support | TLS handshake may succeed yet RPC fails to run | Ensure backend serves gRPC/HTTP2 |
| Using `grpc_read_timeout` as total deadline | It is the gap between two reads | Set deadlines at client/application |
| Retrying side-effecting RPCs | Operation may execute twice | Idempotency keys, deduplication, and careful retry policy |

## 16. Checklist for Deploying HTTPS gRPC Upstreams

Before deploying to production, verify:

- [ ] Nginx build includes HTTP/2 and gRPC modules.
- [ ] gRPC frontend accepts HTTP/2; frontend TLS uses a certificate with the right name.
- [ ] `grpc_pass grpcs://...` points to the right gRPC TLS listener.
- [ ] Backend supports HTTP/2/ALPN compatible with gRPC.
- [ ] `grpc_ssl_verify on;` is enabled in every scope requiring protection.
- [ ] `grpc_ssl_trusted_certificate` contains approved CAs.
- [ ] `grpc_ssl_name` matches the backend SAN or service identity.
- [ ] `grpc_ssl_server_name on;` when the backend requires SNI.
- [ ] All backends in an upstream group hold certificates valid for the shared service name.
- [ ] If using mTLS, Nginx has a client cert/key and the backend trusts the right client CA.
- [ ] Connect/send/read timeouts are suitable; RPC deadlines are managed in the application.
- [ ] Retries do not repeat side-effecting operations.
- [ ] Logging includes upstream/time/status without exposing tokens or sensitive payloads.
- [ ] Each backend has been tested directly, then through Nginx.
- [ ] Wrong CA, wrong hostname, and unavailable backend scenarios have been tested in test environments.
- [ ] Renewal, rotation, and revocation processes exist for certificates.

## 17. Self-Check Exercises

### Exercise 1 — Choosing Directives

You need to proxy a TLS-enabled gRPC service at `10.0.0.21:9443`. Which directive is appropriate?

**Answer:** `grpc_pass grpcs://10.0.0.21:9443;`. `grpcs://` uses TLS for the gRPC upstream.

### Exercise 2 — Verification Default

If you only configure `grpc_pass grpcs://backend:9443;`, does Nginx verify the backend certificate by default?

**Answer:** No. `grpc_ssl_verify` defaults to `off`; it must be enabled explicitly along with a trusted CA.

### Exercise 3 — SNI

Why is `grpc_ssl_server_name on;` needed when the backend serves multiple gRPC names on the same IP?

**Answer:** So Nginx sends the service name via TLS SNI, allowing the backend to pick the right certificate/virtual host. SNI does not by itself replace hostname verification.

### Exercise 4 — Upstream Group Name

You configure `grpc_pass grpcs://grpc_pool;` while the certificate has SAN `DNS:orders.grpc.internal`. What should you do?

**Answer:** Set `grpc_ssl_name orders.grpc.internal;` and enable `grpc_ssl_server_name on;`; enable verify and supply a trusted CA. A group name is not necessarily a certificate identity.

### Exercise 5 — Distinguishing Two CAs

Nginx trusts CA A to verify the backend; the backend trusts CA B to verify the client certificate. Which Nginx directives are involved?

**Answer:** `grpc_ssl_trusted_certificate` points to CA A; `grpc_ssl_certificate` and `grpc_ssl_certificate_key` provide the client cert/key issued by CA B. The backend must be configured to trust CA B.

### Exercise 6 — TLS Succeeds, gRPC Fails

OpenSSL verifies the certificate successfully, yet `grpcurl` fails to invoke the method. What else should you check?

**Answer:** ALPN/HTTP2, gRPC service/method path, protobuf descriptor, listener, and backend logs. TLS only verifies the channel and identity; it does not confirm an RPC method exists.

### Exercise 7 — Timeout

Does `grpc_read_timeout 30s` mean an RPC cannot last longer than 30 seconds?

**Answer:** No. It is the interval between response reads from the upstream. An RPC can last longer if data keeps arriving; overall deadlines must be set in the client/application.

### Exercise 8 — HTTP 200 Yet RPC Fails

Nginx logs `status=200`, while the client reports a gRPC error status. Is there a contradiction?

**Answer:** No. HTTP status and gRPC status are two separate layers; gRPC status is carried in trailers. Inspect client results and application logs/metrics.

### Exercise 9 — Retrying POST

A transaction-creating RPC was executed by the backend, yet the connection broke before the response arrived. What can happen if Nginx retries the request to another backend?

**Answer:** The transaction may be executed a second time if the application lacks idempotency/deduplication. Retries need policies matched to RPC semantics; do not enable `non_idempotent` arbitrarily.

### Exercise 10 — Backend Group

A group has three backends, each with its own certificate, all containing SAN `DNS:orders.grpc.internal`. Is a single `grpc_ssl_name orders.grpc.internal;` configuration suitable?

**Answer:** Yes, provided every certificate has a valid CA chain, is not expired, and contains that SAN. Each node can keep its own private key; sharing a private key is unnecessary.

## 18. Summary and References

- gRPC uses HTTP/2; Nginx requires the gRPC and HTTP/2 modules. Use `grpc_pass` to proxy gRPC; use `grpcs://` when the upstream requires TLS.
- Client → Nginx TLS and Nginx → backend TLS are two independent sessions. The frontend certificate does not verify the backend.
- `grpc_ssl_verify` defaults to `off`; `grpc_ssl_server_name` defaults to `off`. Enable them explicitly to verify backends.
- `grpc_ssl_trusted_certificate` provides trusted CAs; `grpc_ssl_name` selects the identity to verify and SNI when SNI is enabled.
- An upstream group name is not necessarily the certificate name. Across multiple nodes, a shared service DNS identity in each certificate's SAN can be used.
- mTLS requires a client certificate/key in Nginx and the backend trusting the CA that issued the client certificate.
- `grpc_read_timeout` and `grpc_send_timeout` are intervals between I/O operations, not total deadlines. Retries of side-effecting RPCs must be designed to be idempotent.
- HTTP status logs do not substitute for gRPC status in trailers; combine application logs/metrics with TLS/HTTP2 diagnostics.

Official documentation:

- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass`, `grpcs://`, `grpc_ssl_*`, timeouts, retries, and headers.
- [Nginx — HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): enabling HTTP/2 on the frontend.
- [Nginx — HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificates and TLS for client → Nginx.
- [gRPC — Authentication](https://grpc.io/docs/guides/auth/): TLS, mutual TLS, and authentication in gRPC.
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/): deadlines and RPC lifetimes.
- [gRPC — Health Checking](https://grpc.io/docs/guides/health-checking/): health service and gRPC status checks.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): testing TLS, SNI, ALPN, and certificates.

When configuring TLS for gRPC upstreams, clearly determine **which address Nginx connects to, which identity the backend must prove, which CA is trusted, and whether HTTP/2 is properly negotiated**. Only when all four conditions are verified is the Nginx–gRPC backend hop both encrypted and authenticated to the intended receiving service.
