# Two-Way TLS Authentication Between Nginx and Upstream

## 1. The Problem: Nginx and Backend Must Authenticate Each Other

In the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, Nginx commonly terminates HTTPS from a browser or client application and forwards requests to a backend using `proxy_pass`. When Nginx calls a backend over HTTPS, a **second TLS connection** exists, independent from the connection between the client and Nginx.

With **mutual TLS (mTLS)** on the **Nginx → upstream** leg, not only does Nginx verify the backend server's certificate, **the backend also requests and verifies a client certificate presented by Nginx**.

```text
    Client / browser
             |
             | HTTPS (may authenticate Nginx only)
             v
    +------------------+
    |      NGINX       |
    | TLS server       | <-- ssl_certificate / ssl_certificate_key
    | HTTP reverse     |
    | proxy + TLS      |
    | client           | --> proxy_ssl_certificate / proxy_ssl_certificate_key
    +------------------+
             |
             | HTTPS + mutual TLS
             |  1. Backend sends server certificate
             |  2. Nginx verifies server certificate
             |  3. Nginx sends client certificate
             |  4. Backend verifies client certificate
             v
    +------------------+
    | HTTPS upstream   |
    | TLS server       |
    | requestCert=true |
    +------------------+
```

The immediate goal is to answer: **how do you configure the system so the backend accepts TLS connections only from an Nginx holding a matching certificate, while Nginx never connects to an impostor backend?**

After this lesson, learners can:

1. Distinguish one-way HTTPS, mTLS, and TLS client/server roles across two hops.
2. Correctly configure `proxy_pass https://...`, `proxy_ssl_certificate`, `proxy_ssl_certificate_key`, `proxy_ssl_trusted_certificate`, and `proxy_ssl_verify on`.
3. Understand **backend identity** verification via CA/SAN and `proxy_ssl_name`, along with the role of `proxy_ssl_server_name on`.
4. Configure a backend to **request a client certificate**, verify the client-issuing CA, and enforce identity policies.
5. Build a lab with two separate CAs, Nginx acting as TLS client, and Node.js serving as the HTTPS backend.
6. Test valid certificates, missing client certificates, wrong CAs, mismatched hostnames, and rejected connections.
7. Establish a checklist for private key protection, certificate issuance/renewal/revocation, and observing upstream TLS errors.

This topic fits within the module's hands-on practice with web servers, virtual hosts, `location`, upstream/load balancing, and TLS/HTTPS. mTLS can work alongside caching, WebSocket, gRPC, access control, rate limiting, and logging, though **mTLS does not replace business authorization or system monitoring**.

## 2. Where Do Both Authentication Directions Occur?

### 2.1. One-Way HTTPS vs. mTLS

A typical TLS connection follows these steps:

```text
Nginx (TLS client)                         Backend (TLS server)
      |                                             |
      | ---------- ClientHello, SNI -------------> |
      | <--------- ServerHello, certificate ------- |
      | -- Check CA, SAN, expiry, chain ----------- |
      | ---- Complete handshake and HTTP request -> |
```

Nginx checks the **server certificate** once `proxy_ssl_verify on;` is configured with a trusted CA. Skipping verification still leaves the channel encrypted, yet backend identity is not properly authenticated.

With **mTLS**, the backend also requests a client certificate, and Nginx must prove possession of the corresponding private key:

```text
Nginx (TLS client)                           Backend (TLS server)
      |                                               |
      |  ClientHello + SNI --------------------------> |
      | <------ ServerHello + server certificate ----- |
      | <------ CertificateRequest (requests client) - |
      |  Client certificate + proof of private key -->|
      | <-------- Check client CA and identity ------- |
      |  Complete TLS, then exchange HTTP              |
```

This is a conceptual diagram: actual TLS message ordering and details depend on TLS 1.2 vs. TLS 1.3. Do not use this diagram to infer exact wire frames.

| Property | HTTPS without client cert auth | HTTPS mTLS |
| --- | --- | --- |
| Backend sends server certificate | Yes | Yes |
| Nginx verifies server certificate | Only when proper verification is enabled | Mandatory in a secure mTLS setup |
| Nginx sends client certificate | Not required | Yes, when requested by backend |
| Backend verifies client CA/identity | Usually no | Yes |
| Does backend know who the "end user" is? | Not automatically inferred | **Still no**; client cert usually identifies Nginx/service |
| Does it replace HTTP authorization? | No | No |

**Both sides must be configured together.** Setting `proxy_ssl_certificate` on Nginx alone does not make the backend request or verify that certificate. Conversely, if the backend requires a client certificate and Nginx fails to send a matching one, the TLS handshake fails.

### 2.2. Inbound TLS and Outbound TLS Are Two Distinct Sessions

Nginx can simultaneously play two roles:

- **TLS server** accepting HTTPS from clients: uses `listen ... ssl`, `ssl_certificate`, and `ssl_certificate_key`.
- **TLS client** calling backends with `proxy_pass https://...`: uses directives prefixed with **`proxy_ssl_*`**.

The two certificates and private keys belong to **two different identities**. Do not reuse the same private key for both roles merely because both run inside Nginx processes.

If you want **external clients to also present a certificate** when connecting to Nginx, that is **inbound mTLS**, using `ssl_client_certificate` and `ssl_verify_client`. That is **distinct** from upstream mTLS covered in this lesson.

## 3. Required Nginx Directives

### 3.1. Proxying to the Backend Over HTTPS

```nginx
location /api/ {
    proxy_pass https://127.0.0.1:3443;
}
```

The `https://` prefix enables TLS on the connection from Nginx to the upstream. If the backend only speaks plain HTTP, Nginx cannot turn the backend into an HTTPS server by changing the scheme; TLS must be configured **on the backend** first.

Similarly, an upstream group name can be used with HTTPS:

```nginx
upstream secure_api_pool {
    server 10.0.0.11:3443;
    server 10.0.0.12:3443;
}

server {
    listen 127.0.0.1:18096;
    server_name gateway.lab.test;

    location / {
        proxy_pass https://secure_api_pool;
    }
}
```

**Note:** if the servers hold certificates containing a shared DNS name, specify that name for SNI and hostname verification with `proxy_ssl_name` instead of defaulting verification to the logical name `secure_api_pool`. Every peer in the group must satisfy the matching TLS/certificate policy.

### 3.2. Nginx Presents a Client Certificate With proxy_ssl_certificate

```nginx
proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;
```

- `proxy_ssl_certificate`: certificate presented by Nginx as **client to the upstream** when requested by the backend. If the client chain includes intermediates, the PEM file must contain the appropriate chain per configuration.
- `proxy_ssl_certificate_key`: private key paired with the client certificate.
- Both files must form a matching pair. The key must be strictly protected and readable only by authorized Nginx processes.

**Do not confuse** with:

```nginx
ssl_certificate     /etc/nginx/certs/gateway-server.crt;
ssl_certificate_key /etc/nginx/private/gateway-server.key;
```

Those two `ssl_certificate` lines define the certificate **external clients on the Internet receive from Nginx**, not the certificate Nginx sends to the backend.

### 3.3. Nginx Trusts the Backend's CA

```nginx
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
proxy_ssl_verify on;
proxy_ssl_verify_depth 2;
```

Where:

- `proxy_ssl_trusted_certificate`: file of CA certificate(s) used by Nginx to verify the **upstream server's** certificate.
- `proxy_ssl_verify on;`: enables upstream server certificate verification. **Its default is `off`**, so simply using `https://` upstream is **not enough** to claim Nginx authenticates the backend.
- `proxy_ssl_verify_depth 2;`: sets maximum verified certificate chain depth; choose based on real PKI hierarchy rather than increasing unboundedly.

**Do not** put Nginx's client certificate into `proxy_ssl_trusted_certificate` thinking it lists clients trusted by the backend. The backend must hold its **own trust store** containing the CA that issued client certificates.

### 3.4. TLS Naming: proxy_ssl_name and proxy_ssl_server_name

```nginx
proxy_ssl_server_name on;
proxy_ssl_name backend.lab.test;
```

- `proxy_ssl_server_name on;`: lets Nginx send **SNI** to the upstream in TLS ClientHello. Its common default is **off**.
- `proxy_ssl_name backend.lab.test;`: specifies the name used to **verify the server certificate** and sent as SNI when SNI is enabled.
- By default, the SSL name derives from `$proxy_host`, the host in `proxy_pass`. When proxying to an IP literal or group name whose certificate is valid only for a DNS name, specify the canonical DNS name explicitly.

Example where the backend listens on `127.0.0.1:3443` while its certificate has SAN `DNS:backend.lab.test`:

```nginx
location / {
    proxy_pass https://127.0.0.1:3443;
    proxy_ssl_server_name on;
    proxy_ssl_name backend.lab.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
}
```

Omitting `proxy_ssl_name` in this example causes default verification against `127.0.0.1` to fail against a SAN containing only `backend.lab.test`, breaking TLS. **HTTP `Host` does not substitute for TLS name checking.**

```nginx
proxy_set_header Host backend.lab.test;
```

This line only sets the **HTTP Host header sent to the backend after the TLS handshake succeeds**. It does not alter SNI or the name verified against the server certificate.

### 3.5. Timeouts, TLS Versions, and Session Reuse

Related directives:

```nginx
proxy_connect_timeout 3s;
proxy_read_timeout 30s;
proxy_ssl_protocols TLSv1.2 TLSv1.3;
proxy_ssl_session_reuse on;
```

- `proxy_connect_timeout`: timeout for establishing the upstream connection.
- `proxy_read_timeout`: wait interval between successive reads of the response; not total response lifetime.
- `proxy_ssl_protocols`: allowed TLS protocol versions for Nginx → backend connections; must match Nginx/OpenSSL and backend support.
- `proxy_ssl_session_reuse`: allows TLS session reuse where appropriate to reduce handshake overhead; never a substitute for identity verification.

Do not configure arbitrary cipher lists without understanding your TLS library build. Applications needing WebSocket or gRPC also carry separate Upgrade/HTTP/2 and module requirements; mTLS is one channel-authentication layer.

## 4. Four Certificate/Key Types in a Standard mTLS Model

The lab uses **two distinct CAs** to emphasize the two trust directions:

```text
                  BACKEND AUTHENTICATION DIRECTION
        Server CA (server-ca.crt)
                  |
                  v signs
           upstream.crt
                  |
                  +-- upstream.key on backend
                  |
        Nginx trusts Server CA via:
        proxy_ssl_trusted_certificate server-ca.crt
        proxy_ssl_verify on


                  NGINX AUTHENTICATION DIRECTION
        Client CA (client-ca.crt)
                  |
                  v signs
        gateway-client.crt
                  |
                  +-- gateway-client.key on Nginx
                  |
        Backend trusts Client CA via:
        ca: client-ca.crt
        requestCert: true
        rejectUnauthorized: true
```

| Artifact | Who holds it? | Purpose |
| --- | --- | --- |
| `server-ca.crt` | Nginx | Trusts the CA that signed the backend certificate |
| `server-ca.key` | Lab CA issuer/tool only | Signs server cert; **never** deploy to production Nginx or backends |
| `upstream.crt` | Backend | Presents server certificate to Nginx |
| `upstream.key` | Backend | Proves ownership of the server cert |
| `client-ca.crt` | Backend | Trusts the CA that signed Nginx's client certificate |
| `client-ca.key` | Lab CA issuer/tool only | Signs client cert; **never** co-locate with production services |
| `gateway-client.crt` | Nginx | Presents client identity to the backend |
| `gateway-client.key` | Nginx | Proves ownership of the client cert |

Two separate CAs are not mandatory for mTLS: an organization may share one PKI with proper certificate role constraints. However, **separating the CAs** makes both authentication directions clearer and supports finer trust separation.

### 4.1. Certificate Chain and Extended Key Usage

A backend certificate serving as a TLS server should typically include:

```text
subjectAltName = DNS:backend.lab.test
extendedKeyUsage = serverAuth
```

An Nginx certificate serving as a TLS client should typically include:

```text
extendedKeyUsage = clientAuth
```

Each private key must match the certificate's public key. In real PKI, certificates also carry basic constraints, key usage, validity dates, issuer, serial number, and issuance/revocation policies.

Being signed by a trusted CA **does not automatically** prove the caller has the right business identity. If the Client CA issues multiple certificates, the backend needs authorization rules: for instance allowing only specific service IDs, URI SAN/SPIFFE IDs, or vetted subjects.

### 4.2. Two Certificates in One Handshake Do Not Create End-to-End TLS

When an external client connects over HTTPS to Nginx and Nginx connects over mTLS to a backend, there are **two independent TLS sessions**. Nginx can still inspect and modify HTTP requests/responses in the middle. This is not direct browser-to-backend end-to-end encryption.

Hence headers like `X-Forwarded-For` and `X-Forwarded-Proto` still require a trusted-proxy policy; backend-hop mTLS authenticates **Nginx/the service**, not the end user automatically.

## 5. Self-Contained Lab: Environment and Files to Create

The illustrative lab uses:

- Nginx listening on **loopback HTTP** at `127.0.0.1:18096` to isolate upstream TLS verification from inbound TLS.
- Nginx calling the HTTPS backend at `127.0.0.1:3443` with mTLS.
- An HTTPS backend written in Node.js requesting and verifying client certificates.
- The backend proving identity `backend.lab.test`.
- Nginx proving client identity `nginx-gateway`.
- Two **self-signed, test-only** root CAs; never used as production CAs.

```text
curl
  |
  | HTTP 127.0.0.1:18096 (lab only)
  v
Nginx
  |
  | HTTPS mTLS 127.0.0.1:3443
  | SNI + verify name: backend.lab.test
  | Nginx client cert: nginx-gateway
  v
Node.js HTTPS backend
  |
  +-- accepts only client certs signed by Client CA
  +-- checks allowed Nginx identity
```

The lab's goal is to demonstrate **outbound mTLS**; inbound loopback HTTP is **not** a production configuration. Production setups typically add client-facing HTTPS, firewalling, and user authentication.

Requirements: Linux with Node.js, OpenSSL supporting `-addext`, Nginx with HTTP SSL/proxy modules, and curl. Use an isolated lab directory so existing system files stay untouched.

## 6. Create Two CAs for the Two Trust Directions

In a terminal **on the lab machine**:

```bash
mkdir -p "$HOME/nginx-mtls-lab"
chmod 700 "$HOME/nginx-mtls-lab"
cd "$HOME/nginx-mtls-lab"

openssl version
node --version
nginx -v
```

### 6.1. Server CA: Nginx Will Trust This CA

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -days 30 \
  -keyout server-ca.key \
  -out server-ca.crt \
  -subj "/CN=Lab Upstream Server CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

### 6.2. Client CA: Backend Will Trust This CA

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -days 30 \
  -keyout client-ca.key \
  -out client-ca.crt \
  -subj "/CN=Lab Nginx Client CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

These are two self-signed root CAs valid for 30 days using unencrypted private keys **strictly on the lab machine**. Keep both CA private keys tightly restricted; in real systems, certificate issuance uses managed PKI and CA private keys never sit next to application runtimes.

Protect keys:

```bash
chmod 600 server-ca.key client-ca.key
```

Note: `-nodes` is used for convenient unattended lab commands, **not** as a recommendation to store unencrypted CA private keys in production.

## 7. Create the Server Certificate for the HTTPS Backend

### 7.1. Private Key and CSR for backend.lab.test

```bash
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout upstream.key \
  -out upstream.csr \
  -subj "/CN=backend.lab.test"
```

Create the extension file for the server certificate:

```bash
cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:backend.lab.test
EOF
```

Sign with Server CA:

```bash
openssl x509 -req -in upstream.csr \
  -CA server-ca.crt -CAkey server-ca.key -CAcreateserial \
  -out upstream.crt -days 7 -sha256 -extfile server.ext
```

**Intentional lab design:** the backend cert only has SAN `DNS:backend.lab.test`, **without IP SAN `127.0.0.1`**. This highlights why Nginx must set the proper TLS name when connecting over a loopback IP.

Inspect:

```bash
openssl x509 -in upstream.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl verify -CAfile server-ca.crt \
  -purpose sslserver upstream.crt
```

Valid output typically includes:

```text
upstream.crt: OK
```

This `openssl verify` checks the chain and certificate purpose against the supplied CA; it **does not replace** real Nginx/curl tests covering hostname, SNI, and actual TLS handshakes.

## 8. Create the Client Certificate Nginx Presents to the Backend

Create key/CSR:

```bash
openssl req -new -newkey rsa:2048 -sha256 -nodes \
  -keyout gateway-client.key \
  -out gateway-client.csr \
  -subj "/CN=nginx-gateway"
```

Create extensions:

```bash
cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
EOF
```

Sign with **Client CA**, not Server CA:

```bash
openssl x509 -req -in gateway-client.csr \
  -CA client-ca.crt -CAkey client-ca.key -CAcreateserial \
  -out gateway-client.crt -days 7 -sha256 -extfile client.ext
```

Inspect:

```bash
openssl x509 -in gateway-client.crt \
  -noout -subject -issuer -dates -text

openssl verify -CAfile client-ca.crt \
  -purpose sslclient gateway-client.crt
```

Expect `gateway-client.crt: OK`.

Verify that the private key pairs with the cert via public key digest, **without printing the private key**:

```bash
openssl x509 -in gateway-client.crt -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

openssl pkey -in gateway-client.key -pubout -outform DER |
  openssl dgst -sha256
```

Both public key hashes must match. This check does not replace checking expiry, issuer, CA chain, and `clientAuth` purpose.

Protect all private keys:

```bash
chmod 600 upstream.key gateway-client.key
chmod 600 server-ca.key client-ca.key
```

**Never** expose `server-ca.key` or `client-ca.key`. Only the CA certificate files (`.crt` extension) are public trust artifacts suitable for distribution in this setup.

## 9. Run an HTTPS Backend Requiring a Client Certificate

Create `backend.js` inside `$HOME/nginx-mtls-lab`:

```javascript
const https = require("node:https");
const fs = require("node:fs");

const server = https.createServer({
  // Backend's TLS server identity:
  key: fs.readFileSync("./upstream.key"),
  cert: fs.readFileSync("./upstream.crt"),

  // Permitted client certificates originate from this CA:
  ca: fs.readFileSync("./client-ca.crt"),

  // Request a client certificate and reject when verification fails.
  requestCert: true,
  rejectUnauthorized: true,

  minVersion: "TLSv1.2"
}, (req, res) => {
  const tls = req.socket;
  const peer = tls.getPeerCertificate();

  // Additional authorization layer: allow only the authorized gateway identity.
  // In production enforce strong IDs such as URI SAN/service identity,
  // never assuming every cert signed by Client CA shares identical permissions.
  const authorizedClient =
    tls.authorized &&
    peer.subject &&
    peer.subject.CN === "nginx-gateway";

  if (!authorizedClient) {
    res.writeHead(403, { "Content-Type": "text/plain" });
    res.end("client identity not allowed\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "application/json; charset=utf-8"
  });
  res.end(JSON.stringify({
    status: "ok",
    backend: "mtls-upstream",
    path: req.url,
    clientIdentity: peer.subject.CN,
    tlsAuthorized: tls.authorized
  }) + "\n");
});

server.on("tlsClientError", (err) => {
  console.error("TLS client error:", err.code || err.message);
});

server.listen(3443, "127.0.0.1", () => {
  console.log("mTLS upstream at 127.0.0.1:3443");
});
```

Start it in a terminal inside the lab directory:

```bash
node backend.js
```

This backend applies two verification layers:

1. During the TLS handshake, `requestCert: true` requests a client cert and `rejectUnauthorized: true` rejects certs untrusted under the loaded CA.
2. After the handshake, the app verifies the subject CN equals `nginx-gateway`. This demonstrates supplemental **identity authorization**; production should use strict identity conventions and controlled issuance.

Note: checking CN in the lab suffices purely for illustration. When a CA signs multiple certificates, authenticating a specific service requires identity governance, structured SAN/service IDs, and matching authorization rules. mTLS authenticates certificates, not external user accounts automatically.

### 9.1. Direct Backend Test WITHOUT a Client Certificate

```bash
curl --noproxy '*' -v \
  --cacert server-ca.crt \
  --resolve 'backend.lab.test:3443:127.0.0.1' \
  'https://backend.lab.test:3443/health'
```

Curl uses `server-ca.crt` to verify the backend and sends SNI `backend.lab.test`, but **sends no client certificate**. Because the backend mandates mTLS, the connection must be rejected at TLS or fail to complete a valid HTTP response.

Depending on TLS 1.2/1.3 and curl/OpenSSL versions, this may appear as a TLS alert, closed socket, or TLS error code. **Do not insist on receiving HTTP 401/403**: client certificates are normally checked **before** any HTTP request runs.

### 9.2. Direct Backend Test WITH a Valid Client Certificate

```bash
curl --noproxy '*' -i \
  --cacert server-ca.crt \
  --cert gateway-client.crt \
  --key gateway-client.key \
  --resolve 'backend.lab.test:3443:127.0.0.1' \
  'https://backend.lab.test:3443/health'
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","backend":"mtls-upstream","path":"/health","clientIdentity":"nginx-gateway","tlsAuthorized":true}
```

Thus the same endpoint responds only when the client holds a valid certificate signed by Client CA and the application accepts its identity.

**Never** use `curl -k` to prove backend authentication. `-k` skips server certificate verification and throws away half the security requirement. The lab uses `--cacert` specifically to validate the server side.

## 10. Copy Only the Needed Artifacts Into Nginx's Area

So far certificates and keys reside in `$HOME/nginx-mtls-lab` under the backend user. In Nginx's configuration, we only need:

- The Server CA **public certificate** to verify the backend.
- Nginx's **client certificate** and matching private key.

**Never** copy `server-ca.key`, `client-ca.key`, or `upstream.key` into Nginx's configuration directory. In production, CA signing private keys must not live on runtime proxy hosts.

On the lab machine:

```bash
sudo install -d -m 700 /etc/nginx/mtls-lab

sudo install -m 644 server-ca.crt \
  /etc/nginx/mtls-lab/server-ca.crt

sudo install -m 644 gateway-client.crt \
  /etc/nginx/mtls-lab/gateway-client.crt

sudo install -m 600 gateway-client.key \
  /etc/nginx/mtls-lab/gateway-client.key
```

These commands assume you are inside `$HOME/nginx-mtls-lab` and the Nginx master starts with privileges able to read root-owned files. For rootless/container Nginx, use secret mounts or permissions matching the Nginx user; **never run `chmod 777`** to bypass permission errors.

Inspect the public certificates:

```bash
openssl x509 -in /etc/nginx/mtls-lab/server-ca.crt \
  -noout -subject -issuer -dates

openssl x509 -in /etc/nginx/mtls-lab/gateway-client.crt \
  -noout -subject -issuer -dates
```

Never print private key contents to terminals or logs.

## 11. Configure Nginx as an Upstream TLS Client

Assume `/etc/nginx/conf.d/mtls-upstream-lab.conf` is included **inside the `http { ... }` context**. Confirm with `sudo nginx -T`, as include paths depend on installation packaging.

Complete configuration:

```nginx
server {
    # Loopback HTTP only to focus on outbound TLS.
    listen 127.0.0.1:18096;
    server_name gateway.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        # 1. Backend genuinely listens on HTTPS.
        proxy_pass https://127.0.0.1:3443;
        proxy_http_version 1.1;

        # 2. Backend name to match SAN and send as SNI.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.lab.test;

        # 3. MANDATORY: verify the upstream server certificate.
        proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 2;

        # 4. Authenticate Nginx as a client to the backend.
        proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
        proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;

        # 5. Lab-appropriate timeouts.
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;

        # HTTP Host is not SNI; set explicitly when needed.
        proxy_set_header Host backend.lab.test;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**Layer-by-layer explanation:**

- `proxy_pass https://127.0.0.1:3443;` connects to the TLS backend on loopback.
- The backend certificate has only SAN `backend.lab.test`, so `proxy_ssl_name backend.lab.test;` sets the identity Nginx verifies and sends as SNI when `proxy_ssl_server_name on;` is enabled.
- `proxy_ssl_trusted_certificate` holds the **Server CA**, not the Client CA.
- `proxy_ssl_verify on;` enables server certificate verification; omitting it leaves the default **off**, stripping one half of mutual authentication from the test.
- `proxy_ssl_certificate` and `proxy_ssl_certificate_key` carry **Nginx's** TLS client identity requested by the backend.
- `proxy_set_header Host backend.lab.test;` is an HTTP header sent **after the TLS handshake**, matching the backend lab; it does not replace SNI configuration.
- `X-Forwarded-Proto $scheme` evaluates to **http** here because curl connects to the loopback HTTP listener. Never fake that the inbound client used HTTPS.

For production mTLS deployments, the client-facing listener should normally also use HTTPS with its own server certificate. **This lab snippet proves only that Nginx → backend is protected by mTLS.**

### 11.1. Reload Configuration Safely

```bash
sudo nginx -t
sudo systemctl reload nginx
```

If systemd is unavailable, use the appropriate service manager, such as `sudo nginx -s reload` when Nginx runs under the right config/PID.

If `nginx -t` fails to read `gateway-client.key`, detects a certificate/key mismatch, or reports a missing CA file, **never reload a broken config**. Fix paths, permissions, and file validity first.

## 12. Test Through Nginx: Proving mTLS Works End-to-End

### 12.1. Health Check on Nginx Itself

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/nginx-health'
```

Expect HTTP 200, `nginx ok`. This request does not hit the backend, so it only confirms the Nginx listener is active.

### 12.2. Call the Backend Through Nginx

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/health'
```

Expect JSON from the backend:

```json
{
  "status": "ok",
  "backend": "mtls-upstream",
  "path": "/health",
  "clientIdentity": "nginx-gateway",
  "tlsAuthorized": true
}
```

Key point: **curl does not need to present a client certificate**, because curl calls Nginx over loopback HTTP. It is **Nginx** that presents the client certificate to the backend. The backend reports that the certificate it received and authorized belongs to Nginx, not curl.

Running both the direct backend curl test with `--cert` and the proxy test through Nginx gives two independent proofs:

1. The backend genuinely demands a certificate on TLS connections.
2. Nginx holds valid credentials accepted by the backend.

### 12.3. Do Not Confuse Handshake Success With HTTP 200

Nginx can verify TLS properly and the backend can verify Nginx properly, yet the backend may return HTTP 404 because a route does not exist. Conversely, an mTLS failure can make Nginx emit **502 Bad Gateway** before any backend HTTP handler runs.

Inspect HTTP status, TLS logs, and certificate names together during diagnosis. Never assume every 502 came from "the backend app returning 502".

## 13. Fault Experiment 1: Nginx Does Not Send a Client Certificate

**Run on the lab only.** In the active location, temporarily remove or comment out **both** directives:

```nginx
# proxy_ssl_certificate     /etc/nginx/mtls-lab/gateway-client.crt;
# proxy_ssl_certificate_key /etc/nginx/mtls-lab/gateway-client.key;
```

Keep `proxy_ssl_verify on;`, `proxy_ssl_name`, and Server CA intact.

After `sudo nginx -t` and reload, re-test:

```bash
curl --noproxy '*' -i \
  -H 'Host: gateway.lab.test' \
  'http://127.0.0.1:18096/health'
```

The backend demands a client certificate. With none sent by Nginx, the backend rejects the TLS handshake. Curl normally receives 502 from the gateway while the Nginx error log records the corresponding handshake failure.

Exact messages vary across TLS versions/OpenSSL/Node, such as alerts about a required client certificate missing. It does **not have to return HTTP 401/403**, because the failure occurs **before the HTTP handler executes**.

Restore both client certificate lines, run `nginx -t`, and reload; the test must pass again. Never leave production running with mTLS disabled.

## 14. Fault Experiment 2: Nginx Does Not Trust the Backend's Signing CA

**Lab only**: mistakenly swap the CA on Nginx's side:

```nginx
# WRONG: backend cert is signed by Server CA, not Client CA.
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/client-ca.crt;
proxy_ssl_verify on;
```

To run this experiment, copy the **public** `client-ca.crt` into Nginx's lab folder if needed using an install command like in section 10. Do not copy the CA private key.

After reloading with the wrong CA and calling `/health`, Nginx fails to verify the backend TLS connection: the backend certificate cannot chain to the configured CA. Nginx may return 502 while the error log reports an upstream certificate verification error.

Restore:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/mtls-lab/server-ca.crt;
```

**Never "fix" this in production by leaving `proxy_ssl_verify off;`.** That disables server identity checks and breaks half of the mTLS design.

### 14.1. Why Are the Two CAs Easily Confused?

Although both Server CA and Client CA are "CA certificates", they have two distinct roles:

- Nginx verifies the upstream **server certificate** against **Server CA**.
- The backend verifies Nginx's **client certificate** against **Client CA**.

Filename labels cannot alter signatures inside certificates. Always track which trust anchor signed which certificate.

## 15. Fault Experiment 3: SNI and Verification Name Mismatch

In the lab, the backend proves identity `backend.lab.test`. Temporarily change:

```nginx
proxy_ssl_server_name on;
proxy_ssl_name wrong.lab.test;
proxy_ssl_verify on;
```

Because the backend certificate SAN omits `wrong.lab.test`, hostname verification must fail even though:

- IP `127.0.0.1:3443` is right;
- The backend is running;
- The backend certificate is still signed by the Server CA trusted by Nginx.

This is a **name mismatch**, distinct from an **unknown CA**.

Restore:

```nginx
proxy_ssl_name backend.lab.test;
```

Run `nginx -t`/reload and re-verify HTTP 200.

### 15.1. What If You Only Disable proxy_ssl_server_name?

```nginx
proxy_ssl_server_name off;
proxy_ssl_name backend.lab.test;
```

Nginx can still verify the certificate against `proxy_ssl_name`, yet sends no SNI. With a backend serving **a single certificate**, TLS **may still succeed**. With a multi-vhost HTTPS backend, omitting SNI may cause the server to serve **another default certificate**, triggering mismatch or misrouting.

Therefore, do not assume turning SNI off always errors immediately. Test against a real SNI-capable backend and inspect which certificate is returned.

### 15.2. Host Header Cannot Fix a SAN Failure

The line:

```nginx
proxy_set_header Host backend.lab.test;
```

operates at the HTTP layer. It **cannot cure** a TLS hostname mismatch occurring before the HTTP request is sent. Use `proxy_ssl_name` for TLS naming and `proxy_set_header Host` for HTTP routing deliberately.

## 16. Inspecting Certificates With OpenSSL

### 16.1. Inspect the Backend Chain and Hostname

Connect directly to inspect the server certificate:

```bash
openssl s_client \
  -connect 127.0.0.1:3443 \
  -servername backend.lab.test \
  -verify_hostname backend.lab.test \
  -CAfile server-ca.crt \
  -cert gateway-client.crt \
  -key gateway-client.key \
  -verify_return_error < /dev/null
```

Expect the TLS handshake to succeed and OpenSSL to verify the server name/chain. Output normally includes `Verify return code: 0 (ok)`.

Flags and error output vary slightly across OpenSSL versions; consult `--help` for your build. Providing `-cert/-key` supplies valid client credentials while `-CAfile/-verify_hostname` verifies the server.

### 16.2. Inspect the SAN Actually Presented by the Server Certificate

```bash
openssl s_client \
  -connect 127.0.0.1:3443 \
  -servername backend.lab.test \
  -cert gateway-client.crt \
  -key gateway-client.key \
  < /dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -ext subjectAltName
```

Expect SAN to show `DNS:backend.lab.test`. This reflects the **certificate served by the live listener on port 3443**, not just a PEM file on disk.

This pipeline **displays the certificate** without automatically asserting trust verification succeeded. To verify chain and hostname, use the prior command with `-verify_return_error` and `-CAfile`.

### 16.3. Verify Certificate EKU / Purpose

```bash
openssl verify -CAfile server-ca.crt \
  -purpose sslserver upstream.crt

openssl verify -CAfile client-ca.crt \
  -purpose sslclient gateway-client.crt
```

This catches certificates issued for the wrong role or invalid CA chains. In production PKI with intermediate CAs, provide the full intermediate chain per OpenSSL docs instead of assuming a single direct root signature.

## 17. What If the Client Side Also Uses HTTPS?

In practice, Nginx commonly operates two TLS layers:

```text
Browser
  |
  | TLS #1: Nginx is server, certificate for api.example.com
  v
NGINX
  |
  | TLS #2: Nginx is client, certificate for nginx-gateway
  | Backend is server, certificate for backend.internal.example
  v
Backend
```

An illustrative configuration **without real certificate files**:

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # INBOUND TLS certificate served to external clients.
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/api-server.key;

    location / {
        proxy_pass https://backend.internal.example:8443;

        # OUTBOUND TLS server verification.
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify on;

        # Nginx presents its OUTBOUND client cert to the backend.
        proxy_ssl_certificate     /etc/nginx/identity/gateway-client.pem;
        proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;

        proxy_set_header Host backend.internal.example;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Never casually reuse `api-server.key` as the client key toward the backend. Inbound and outbound certificates typically differ in SAN, Extended Key Usage, and lifecycle.

**If Nginx must also authenticate browser client certificates**, add explicitly:

```nginx
# This is client -> Nginx authentication, NOT upstream mTLS.
ssl_client_certificate /etc/nginx/trust/browser-client-ca.pem;
ssl_verify_client on;
```

This inbound directive belongs to the HTTP SSL module on Nginx's client-facing listener. It does not make Nginx send a certificate upstream. Supporting both sides requires configuring both hops independently.

### 17.1. Upstream Hostnames and DNS

With `proxy_pass https://backend.internal.example:8443;`, hostname resolution depends on upstream syntax: literal hostnames may resolve at Nginx config load time, variables in `proxy_pass` can require a runtime `resolver`, and `upstream` blocks have DNS re-resolution behaviors depending on Nginx edition/modules.

A backend IP change **must never implicitly weaken TLS identity checks**. Nginx must keep verifying a valid certificate for `backend.internal.example`, rather than turning off `proxy_ssl_verify` to accept new IPs.

### 17.2. Load Balancing Multiple Backends With a Shared Server Identity

```nginx
upstream secure_service {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}

server {
    listen 127.0.0.1:18097;

    location / {
        proxy_pass https://secure_service;

        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;

        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify on;

        proxy_ssl_certificate /etc/nginx/identity/gateway-client.pem;
        proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;
    }
}
```

This configuration works only when **both backends** are authorized to represent service name `backend.internal.example` (holding matching certificates) and both trust Nginx's client identity. If each backend uses a distinct hostname/certificate, design matching per-group/per-route TLS identity policies instead of forcing one wrong `proxy_ssl_name` over all peers.

Furthermore, `upstream`, weights, `least_conn`, `max_conns`, and retries still govern backend selection/availability; mTLS simply adds channel authentication on chosen connections. A backend with a valid certificate can still return 500, stall, or fail business logic.

## 18. Distinguishing mTLS From Forwarding Certificates via HTTP Headers

Gateways sometimes add headers such as `X-Client-Cert` or `X-Forwarded-Client-Cert` to inform backends of external client identity. **This is not equivalent to the backend verifying a TLS client certificate from Nginx.**

- In upstream mTLS, the backend receives the certificate directly inside the **TLS handshake**, checking the CA and key possession.
- HTTP headers are application payload and can be spoofed unless strictly controlled at gateways.
- When forwarding external client identity to a backend, verify the client at the outer edge first, strip forged headers from inbound requests, sign or isolate metadata if needed, and restrict trusted proxy lists.

Example of two separate data planes:

```nginx
# Outbound TLS: Nginx's identity toward the backend.
proxy_ssl_certificate /etc/nginx/identity/gateway-client.pem;
proxy_ssl_certificate_key /etc/nginx/identity/gateway-client.key;

# HTTP headers: metadata Nginx intentionally sends upstream.
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
```

Both layers serve distinct functions. Never rely on a self-supplied client header to bypass TLS certificate verification.

## 19. Logging and Pinpointing Which Hop Failed

An HTTP request to Nginx can fail before reaching any backend handler. To isolate the fault, determine:

1. Did Nginx receive the request?
2. Which upstream did it choose?
3. Did the TLS handshake to the upstream succeed?
4. Did the backend receive an HTTP request after the handshake?
5. If so, which status code did the backend return?

Define `log_format` in the `http` context:

```nginx
log_format upstream_mtls_lab
    'request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

Inside the lab `server`:

```nginx
access_log /var/log/nginx/mtls-lab-access.log upstream_mtls_lab;
```

These variables reveal how far the request progressed, yet **do not by themselves prove which certificates were verified**. When investigating TLS failures, consult **error logs** on both Nginx and the backend.

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/mtls-lab-access.log
```

Log paths vary across packages, containers, and log pipelines. Never log private keys, session secrets, Authorization headers, or unnecessary raw certificate blobs. `nginx -T` may contain internal addresses and config secrets; redact before sharing.

### 19.1. Diagnostic Table

| Symptom | Likely cause | Verification |
| --- | --- | --- |
| `nginx -t` fails loading key | Wrong path, unreadable file, mismatched key/cert | File/dir permissions, cert/key public key digest |
| HTTP 502 + SSL handshake error | Backend requires cert, Nginx sends none or untrusted cert | `proxy_ssl_certificate/key`, client CA on backend, backend TLS log |
| HTTP 502 + verify failed | Nginx does not trust CA signing server cert | `proxy_ssl_trusted_certificate`, chain, `proxy_ssl_verify` |
| HTTP 502 + certificate does not match | `proxy_ssl_name` mismatches backend SAN | `openssl x509 -ext subjectAltName`, SNI, and verify name |
| Fails only with multiple backend vhosts | SNI omitted or wrong SNI name | `proxy_ssl_server_name on`, `proxy_ssl_name`, test `s_client -servername` |
| HTTP 403 from backend after TLS handshake | Backend verified cert yet rejected identity | Authorization rules against subject/SAN/service ID |
| HTTP 502 + connection refused | Backend not listening on expected IP/port | `ss -lntp`, backend process, network policy |
| HTTP 504 | Backend slow or timed out | Timeouts, backend logs, retry accounting |
| Direct backend access works, Nginx returns 502 | Nginx client cert/CA/SNI/trust differs from curl | Compare curl flags against `proxy_ssl_*` |
| Frontend HTTPS works yet upstream fails | Two independent TLS sessions | Distinguish `ssl_*` from `proxy_ssl_*` |
| Backend receives request with `tlsAuthorized=false` | Backend failed to reject or misconfigured cert checks | `requestCert`, `rejectUnauthorized`, and middleware |
| Cert expires after working period | Missing renewal/reload/secret refresh | `openssl x509 -dates`, expiry monitoring, and rollout |
| Old connections persist after cert swap | Reused TLS sessions/connections | Test fresh connections, reload, keepalive/session reuse |

### 19.2. Do Not Equate Handshake Errors With HTTP Errors

When the backend **rejects the certificate during the TLS handshake**, Nginx has no HTTP response from the backend. Client-visible 502/504 statuses may be **generated by Nginx** to represent the upstream failure.

When the backend **accepts mTLS** and its handler/middleware returns 403, that is an application HTTP response. The two situations have different causes and fixes.

Enabling retries via `proxy_next_upstream` will not fix a certificate failure affecting all peers; it simply multiplies failed TLS handshakes.

## 20. Operating and Protecting mTLS Identities

### 20.1. Certificate Lifecycle Management

Every service identity needs:

- Clear ownership/automation for issuance, renewal, and revocation.
- Tracked expiration dates, alert thresholds, and automated checks.
- Scheduled key rotation with overlapping old/new certificates during transition windows where needed.
- Trusted CA bundles with defined update procedures for CA rotation.
- Secure secret delivery for client private keys, such as secret managers or least-privilege volumes.
- Incident runbooks for key compromise and post-rotation verification.

Merely overwriting cert/key files on disk does not make **all new connections** use them immediately: account for when Nginx loads files, reload behavior, and TLS connection/session reuse.

### 20.2. Mutual Trust Does Not Mean Every Certificate Is Authorized

Suppose the backend trusts a `Client CA` that issued certs to Nginx A, Nginx B, and another service. CA validation proves only that a certificate originates from that CA; the backend still needs policy governing **which service may call which endpoints**.

Common identity models rely on URI SANs, DNS SANs, SPIFFE IDs, or controlled subjects. Authorization rules belong to each application and must never rely on unnormalized string matching granting blanket permissions.

### 20.3. Never Disable Server Verification as a Quick Fix

Dangerous configuration:

```nginx
# NOT RECOMMENDED FOR PRODUCTION:
proxy_pass https://backend.internal.example:8443;
proxy_ssl_verify off;
```

Traffic remains encrypted at TLS, yet Nginx fails to validate backend identity against trust policy. A spoofed endpoint could read or alter sensitive requests.

The proper fix adjusts `proxy_ssl_trusted_certificate`, server certificates, `proxy_ssl_name`, SNI, DNS, or trust chain infrastructure.

### 20.4. IP Address Changes Should Not Break TLS Identity

When upstream DNS returns a new IP, Nginx must authenticate the new backend via its **certified DNS/service identity**, rather than trusting IP reachability alone. IPs get recycled; SNI and certificate SANs should follow service identity policy.

### 20.5. mTLS With WebSocket and gRPC

- **WebSocket:** when Nginx establishes a WebSocket tunnel via HTTP Upgrade over an HTTPS upstream, mTLS secures the connection establishment; configure Upgrade and timeouts per WebSocket needs. Once a tunnel is open, mid-stream drops cannot be safely retried like an idempotent pre-response HTTP request.
- **gRPC:** typically uses HTTP/2 via `ngx_http_grpc_module`; upstream TLS directives carry the **`grpc_ssl_*`** prefix (such as `grpc_ssl_certificate`, `grpc_ssl_certificate_key`, `grpc_ssl_trusted_certificate`, `grpc_ssl_verify`, `grpc_ssl_name`, and `grpc_ssl_server_name`). Never copy `proxy_ssl_*` into a `grpc_pass` block expecting it to apply.
- **FastCGI/uWSGI/SCGI:** these are separate backend protocols; you cannot enable mTLS HTTP proxying merely by swapping `fastcgi_pass`/`uwsgi_pass` for `proxy_pass https://...` if the backend has no HTTPS listener.

## 21. Practice Exercises

### Exercise 1 — Match Both Certificate Directions

In the Nginx → HTTPS backend model, match correctly:

- Certificate Nginx **presents** to the backend.
- Certificate the backend **presents** to Nginx.
- CA Nginx uses to verify the server.
- CA the backend uses to verify the client.
- Which private keys each process needs, and which private keys must **not** be deployed.

Explain why `ssl_certificate` differs from `proxy_ssl_certificate`.

### Exercise 2 — Run the Lab End-to-End

Create both CAs, the server certificate, and the client certificate per sections 6–8. Start the Node.js backend and verify:

1. Direct curl to the backend **without a client cert** is rejected.
2. Curl with valid `--cert` and `--key` returns HTTP 200.
3. Curl to Nginx loopback HTTP returns JSON with `clientIdentity: nginx-gateway`.
4. Nginx error log contains zero TLS verification errors for successful requests.

Report which certificates/CAs were used while keeping private keys secret.

### Exercise 3 — Reproduce Three mTLS Failure Modes

On the lab machine:

1. Temporarily remove `proxy_ssl_certificate/key` and retry.
2. Point `proxy_ssl_trusted_certificate` to Client CA instead of Server CA and retry.
3. Set `proxy_ssl_name wrong.lab.test;` and retry.

Each time, run `nginx -t`, reload, curl, and read the error log; then **immediately restore** the valid configuration before testing the next fault. Distinguish client auth failure, CA trust failure, and hostname mismatch.

### Exercise 4 — Why Does HTTP Host Not Help TLS Verification?

Keep `proxy_pass https://127.0.0.1:3443;` and `proxy_set_header Host backend.lab.test;`. Remove `proxy_ssl_name backend.lab.test;` from the lab config while keeping `proxy_ssl_verify on;`. Predict what happens when the backend cert contains only a DNS SAN and no IP SAN.

Explain why the TLS handshake runs before HTTP headers; restore `proxy_ssl_name`.

### Exercise 5 — Designing mTLS Across an Upstream Pool

A pool has three backends, each with its own IP, all serving `api.internal.example`. State the certificate SAN and CA trust requirements to share:

```nginx
proxy_ssl_server_name on;
proxy_ssl_name api.internal.example;
```

Then propose how to distribute client certs, rotate CAs, and handle one backend holding an expired certificate without disabling verification across the pool.

### Exercise 6 — Relationship Between mTLS and Authorization

Suppose Client CA signs certs for two gateways. The backend wants only gateway A to call `/admin`. Explain why `requestCert: true` and `rejectUnauthorized: true` are insufficient, and propose verifying service identity via certificate SAN paired with per-endpoint authorization.

### Exercise 7 — Production Checklist

Design a deployment from browser to Nginx, and onward to backends in a private network. List certificates/keys per hop, CA trust bundles, hostname/SNI settings, renewal workflow, logs, health checks, secret directory permissions, and rollback steps for faulty cert updates.

**Acceptance criteria:**

- Understands Nginx → upstream mTLS as an **independent TLS hop** from inbound HTTPS.
- Enables `proxy_ssl_certificate/key`, `proxy_ssl_trusted_certificate`, `proxy_ssl_verify on`, and matching name/SNI.
- Backend actually requires/verifies the client certificate rather than trusting a plain HTTP header.
- Builds the lab with proper `serverAuth` and `clientAuth` certificate roles.
- Proves requests without a client cert are rejected while requests from Nginx carrying a valid cert succeed.
- Distinguishes unknown CA, hostname mismatch, missing client cert, and application HTTP 403.
- Knows why private keys must be protected, certificates renewed, and trust/identity governed.
- Never proposes disabling `proxy_ssl_verify` to resolve production mTLS failures.

## 22. Official References

- [NGINX HTTP Proxy Module — proxy_ssl_certificate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_certificate): client certificate presented to HTTPS upstreams.
- [NGINX HTTP Proxy Module — proxy_ssl_certificate_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_certificate_key): private key for the client certificate.
- [NGINX HTTP Proxy Module — proxy_ssl_trusted_certificate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_trusted_certificate): trusted CA for upstream server certificates.
- [NGINX HTTP Proxy Module — proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify): enabling upstream certificate verification.
- [NGINX HTTP Proxy Module — proxy_ssl_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_name): name used for verification/SNI.
- [NGINX HTTP Proxy Module — proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name): enabling upstream SNI sending.
- [NGINX HTTP SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listeners and inbound client certificate verification.
- [Node.js HTTPS](https://nodejs.org/api/https.html): `https.createServer` and TLS server options.
- [Node.js TLS](https://nodejs.org/api/tls.html): `requestCert`, `rejectUnauthorized`, and certificate authorization.
- [OpenSSL req](https://docs.openssl.org/master/man1/openssl-req/): generating test CAs and CSRs.
- [OpenSSL x509](https://docs.openssl.org/master/man1/openssl-x509/): signing/inspecting certificates.
- [OpenSSL s_client](https://docs.openssl.org/master/man1/openssl-s_client/): testing mTLS handshakes.
- [curl manual](https://curl.se/docs/manpage.html): `--cacert`, `--cert`, `--key`, and `--resolve`.
