# Configuring Client-Side HTTPS and Upstream TLS Verification

## 1. Lab Objectives and Architecture

In a reverse proxy setup, Nginx can terminate a TLS connection from a browser and then initiate a new TLS connection to a backend. These two connections are independent and must be verified separately:

1. **Client → Nginx:** the client verifies the certificate of the public hostname; Nginx decrypts HTTPS and processes the HTTP request.
2. **Nginx → upstream:** Nginx opens an HTTPS connection to the backend; Nginx must send the right SNI, verify the certificate hostname, and trust the CA that issued the backend certificate.

A configuration might handle the first step well while failing to verify the backend's certificate. The `proxy_ssl_verify` directive is off by default; therefore setting `proxy_pass https://...` alone does not ensure Nginx validates upstream identity. This lab explicitly enables verification and intentionally introduces CA/hostname mismatches to observe Nginx rejecting untrusted connections.

This lesson belongs to the **Hands-on Lab** chapter of the `NETWORK_PROXY_NGINX` module, focusing on Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The lab produces an Nginx edge serving HTTPS to clients and proxying verified HTTPS to a backend.

### Hands-on Objectives

Upon finishing the lab, you will be able to:

- Create an internal CA for test-environment use only.
- Issue two server certificates with distinct SANs for edge and backend.
- Configure Nginx to terminate TLS on the client side.
- Configure Nginx to connect over TLS to an upstream using a separate SNI and hostname.
- Enable upstream certificate verification with a trusted CA.
- Inspect both TLS handshakes using `openssl s_client`.
- Send requests through Nginx with `curl` and confirm the backend receives them.
- Intentionally misconfigure the CA or hostname, observe verification errors, and restore config.
- Collect logs and safely clean up the test environment.

### Connection Diagram

```text
curl / browser
    |
    | HTTPS :18444
    | SNI = app.lab.test
    | verify app.lab.test certificate with lab CA
    v
Nginx edge (container)
    |
    | HTTPS :8443 on private Compose network
    | SNI = api.internal.test
    | verify api.internal.test certificate with lab CA
    v
Nginx backend (container)
```

Host port 18444 maps to edge's TLS listener 443. The backend listens on 8443 inside the Compose network; host port 18443 binds solely to loopback so you can inspect the backend certificate directly from the lab machine. Edge's HTTP listener 18080 is used solely to test redirecting to HTTPS.

## 2. Requirements and Safety Scope

Prerequisites:

- Running Docker Engine or Docker Desktop.
- Docker Compose plugin, verified with `docker compose version`.
- OpenSSL CLI version 1.1.1 or newer on the lab machine.
- curl with HTTPS support.
- Permissions to create directories/files and run containers in the lab workspace.

Perform this on a personal machine, staging, or an environment you are authorized to administer. The `.test` hostnames and ports in this lesson are lab values; never use production private keys or certificates.

Private keys generated in the lab directory are strictly for learning. Never commit private keys, share them in chat/tickets, or mount the CA private key into containers. Containers need only their respective server private keys and the public CA certificate to verify the chain. After the lab, delete test private keys and certificates according to your retention policy.

On Windows, Bash commands can be run in WSL or Git Bash. PowerShell commands may require adjusting file-creation syntax for extensions; Nginx and Docker Compose configs remain identical.

## 3. Preparing the Directory Structure

Create the following structure in your working directory:

```text
lab/
  compose.yaml
  .gitignore
  certs/
    lab-ca.crt
    lab-ca.key
    app.lab.test.crt
    app.lab.test.key
    app.lab.test.csr
    app.lab.test.ext
    api.internal.test.crt
    api.internal.test.key
    api.internal.test.csr
    api.internal.test.ext
    wrong-ca.crt
    wrong-ca.key
    lab-ca.srl
  edge/
    nginx.conf
    certs/
      server.crt
      server.key
      lab-ca.crt
      wrong-ca.crt
  backend/
    nginx.conf
    certs/
      server.crt
      server.key
```

The `.key`, `.csr`, `.srl` files and the extra CA certificate used for negative testing belong strictly to the lab. Add these patterns to `lab/.gitignore`:

```gitignore
*.key
*.csr
*.srl
```

You may keep public `lab-ca.crt` and leaf certificates in a test directory if your team needs to reproduce the lab, but never put private keys into a repository. If policy forbids storing test certificates as well, regenerate them following the steps below.

## 4. Creating a CA and Two Server Certificates With SANs

TLS verifies hostnames against Subject Alternative Names (SANs). A Common Name alone does not replace SANs in modern hostname verification. The lab uses a test CA to sign two certificates:

- `app.lab.test`: certificate seen by clients at the Nginx edge.
- `api.internal.test`: certificate seen by the Nginx edge at the upstream.

Both certificates include `serverAuth` because they serve the TLS server role.

### 4.1. Create the Test CA

From the project directory, run:

```bash
mkdir -p lab/certs lab/edge lab/backend
umask 077

openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout lab/certs/lab-ca.key \
  -out lab/certs/lab-ca.crt \
  -days 365 \
  -subj "/CN=Nginx Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"
```

`lab-ca.key` is the CA's private key. Keep this file outside containers and use it only to sign test certificates. `lab-ca.crt` is the public certificate that curl/OpenSSL and Nginx use as the trust anchor.

`umask 077` ensures newly created files get restricted permissions on Unix systems. On Windows, inspect directory ACLs and ensure only the lab account can read private keys.

### 4.2. Create the Certificate for the Nginx Edge

Generate the private key and CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout lab/certs/app.lab.test.key \
  -out lab/certs/app.lab.test.csr \
  -subj "/CN=app.lab.test"
```

Create the extension file:

```text
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
```

Save the content above to `lab/certs/app.lab.test.ext`, then sign the CSR with the lab CA:

```bash
openssl x509 -req \
  -in lab/certs/app.lab.test.csr \
  -CA lab/certs/lab-ca.crt \
  -CAkey lab/certs/lab-ca.key \
  -CAcreateserial \
  -out lab/certs/app.lab.test.crt \
  -days 30 \
  -sha256 \
  -extfile lab/certs/app.lab.test.ext
```

This certificate is valid only for hostname `app.lab.test`. If a client uses another hostname, hostname verification must fail.

### 4.3. Create the Certificate for the Backend

Generate a key and CSR for the internal name:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout lab/certs/api.internal.test.key \
  -out lab/certs/api.internal.test.csr \
  -subj "/CN=api.internal.test"
```

Create `lab/certs/api.internal.test.ext` with:

```text
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:api.internal.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
```

Sign the certificate:

```bash
openssl x509 -req \
  -in lab/certs/api.internal.test.csr \
  -CA lab/certs/lab-ca.crt \
  -CAkey lab/certs/lab-ca.key \
  -CAcreateserial \
  -out lab/certs/api.internal.test.crt \
  -days 30 \
  -sha256 \
  -extfile lab/certs/api.internal.test.ext
```

Do not use the `app.lab.test` certificate for the backend or vice versa. Using two distinct SANs lets the lab prove Nginx sends the right SNI and verifies the right hostname on each leg.

### 4.4. Create a Wrong CA for Negative Testing

Create an independent CA that did not sign the backend certificate:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout lab/certs/wrong-ca.key \
  -out lab/certs/wrong-ca.crt \
  -days 30 \
  -subj "/CN=Untrusted Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"
```

This CA is solely to demonstrate Nginx rejecting the upstream when its trust store lacks the CA that issued the backend certificate. Do not install `wrong-ca.crt` into the OS trust store or use it for normal connections.

### 4.5. Verify Certificates Before Running Nginx

Inspect subject, issuer, validity dates, and SAN:

```bash
openssl x509 -in lab/certs/app.lab.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in lab/certs/api.internal.test.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Verify both certificates against the lab CA:

```bash
openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname app.lab.test \
  lab/certs/app.lab.test.crt

openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname api.internal.test \
  lab/certs/api.internal.test.crt
```

Expected: both lines return `OK`. Cross-check hostnames to see that a certificate is rejected for the other name:

```bash
openssl verify -CAfile lab/certs/lab-ca.crt \
  -purpose sslserver -verify_hostname api.internal.test \
  lab/certs/app.lab.test.crt
```

Expected: the command fails because the edge certificate's SAN does not contain `api.internal.test`. This is an intentional negative test; a non-zero exit code here is the expected result.

### 4.6. Prepare Separate Certificate Mounts per Container

Create two directories holding only the files each Nginx instance needs to read. This avoids mounting the CA private key into containers:

```bash
mkdir -p lab/edge/certs lab/backend/certs

cp lab/certs/app.lab.test.crt lab/edge/certs/server.crt
cp lab/certs/app.lab.test.key lab/edge/certs/server.key
cp lab/certs/lab-ca.crt lab/edge/certs/lab-ca.crt
cp lab/certs/wrong-ca.crt lab/edge/certs/wrong-ca.crt

cp lab/certs/api.internal.test.crt lab/backend/certs/server.crt
cp lab/certs/api.internal.test.key lab/backend/certs/server.key
```

Edge receives the public-facing certificate/key, the CA certificate to verify the upstream, and the wrong CA for negative testing. Backend receives only its own certificate/key. If you regenerate certificates, copy the corresponding files over again before starting Compose.
## 5. Configuring the HTTPS Backend

The backend is a standalone Nginx instance listening for HTTPS on port 8443 inside the Compose network. It uses the `api.internal.test` certificate signed by the lab CA. The backend exposes two routes:

- /healthz: returns plain text for direct TLS checks.
- /api/: returns JSON with the hostname and URI actually received by the backend to verify proxy paths and headers.

Create `lab/backend/nginx.conf`:

```nginx
events {}

http {
    access_log /dev/stdout;
    error_log /dev/stderr info;

    server {
        listen 8443 ssl;
        server_name api.internal.test;

        ssl_certificate /etc/nginx/certs/server.crt;
        ssl_certificate_key /etc/nginx/certs/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location = /healthz {
            default_type text/plain;
            return 200 "backend TLS OK";
        }

        location /api/ {
            default_type application/json;
            return 200 '{"backend":"https","host":"$host","uri":"$request_uri","forwarded_proto":"$http_x_forwarded_proto"}';
        }

        location / {
            return 404;
        }
    }
}
```

Notes:

- The backend opens TLS port 8443 only inside the Compose network; host port 18443 is published in the Compose step and binds only to loopback for direct inspection.
- server_name describes the internal hostname that the Nginx edge will send in SNI and the Host header.
- The backend uses a certificate with SAN `api.internal.test`; if edge sends a different SNI or verification name, proxied requests will fail verification.
- Route `/api/` echoes `$request_uri` so we can see the exact prefix and query string received by the backend.

## 6. Configuring Nginx Edge to Terminate TLS and Verify Upstream

Edge has two listeners:

- HTTP port 80: redirects clients to the lab's HTTPS host port 18444.
- HTTPS port 443: uses the `app.lab.test` certificate, then proxies `/api/` to the backend over HTTPS.

Create `lab/edge/nginx.conf`:

```nginx
events {}

http {
    log_format tls_lab
        '$time_iso8601 client=$remote_addr host=$host '
        'server=$server_name request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /dev/stdout tls_lab;
    error_log /dev/stderr info;

    upstream backend_tls {
        server backend:8443;
        keepalive 8;
    }

    server {
        listen 80;
        server_name app.lab.test;

        return 301 https://$host:18444$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.lab.test;

        ssl_certificate /etc/nginx/certs/server.crt;
        ssl_certificate_key /etc/nginx/certs/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_session_cache shared:TLS:10m;
        ssl_session_timeout 10m;

        location = /healthz {
            default_type text/plain;
            return 200 "edge TLS OK";
        }

        location /api/ {
            proxy_pass https://backend_tls;
            proxy_http_version 1.1;
            proxy_set_header Host api.internal.test;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto https;
            proxy_set_header Connection "";

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;
            proxy_ssl_verify on;
            proxy_ssl_verify_depth 2;
            proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
            proxy_ssl_protocols TLSv1.2 TLSv1.3;
        }

        location / {
            return 404;
        }
    }
}
```

Meaning of upstream TLS directives:

| Directive | Role |
|---|---|
| proxy_ssl_server_name on | Sends SNI in the TLS handshake to upstream |
| proxy_ssl_name api.internal.test | Sets the hostname used for SNI and certificate verification |
| proxy_ssl_verify on | Enforces upstream certificate verification |
| proxy_ssl_verify_depth 2 | Limits the verified certificate chain depth |
| proxy_ssl_trusted_certificate | CA bundle trusted by Nginx when verifying upstream |
| proxy_ssl_protocols | Restricts allowed TLS versions when connecting upstream |

Both `proxy_ssl_server_name` and `proxy_ssl_verify` are off by default in Nginx. Enable them explicitly whenever the backend uses certificates requiring verification. `proxy_pass https://backend_tls` only selects TLS as the transport; it does not automatically verify the upstream's hostname and CA.

In the example, `proxy_pass` has no URI after the hostname, so the `/api/...` URI is preserved when forwarded to the backend. `proxy_set_header Host api.internal.test` sets the HTTP Host to match the internal virtual host. SNI and HTTP Host are separate values: `proxy_ssl_name` controls the TLS name, while `proxy_set_header Host` controls the HTTP request.

## 7. Declaring Docker Compose

Create `lab/compose.yaml`:

```yaml
services:
  backend:
    image: nginx:1.28.0-alpine
    volumes:
      - ./backend/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./backend/certs:/etc/nginx/certs:ro
    ports:
      - "127.0.0.1:18443:8443"
    networks:
      - tls-lab

  edge:
    image: nginx:1.28.0-alpine
    depends_on:
      - backend
    volumes:
      - ./edge/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./edge/certs:/etc/nginx/certs:ro
    ports:
      - "127.0.0.1:18080:80"
      - "127.0.0.1:18444:443"
    networks:
      - tls-lab

networks:
  tls-lab:
    driver: bridge
```

Explanation:

- Both containers use the same image tag for a consistent Nginx version in the lab. When applying to a project, replace with an organization-supported version and pin the image digest if strict reproducibility is needed.
- Compose provides internal DNS; service `backend` resolves to the container address in network `tls-lab`.
- Edge connects to `backend:8443`, not host port `18443`.
- Host ports bind only to `127.0.0.1`, exposing no lab listeners to external network interfaces.
- All configuration, certificate, and key mounts are read-only.
- Only the CA certificate is mounted into edge to verify the backend. The CA private key stays on the lab host.

If ports 18080, 18443, or 18444 are already in use, choose other loopback ports and update Compose, the redirect URL, and test commands consistently. Do not remove `127.0.0.1` from port mappings in a shared-network lab.
## 8. Starting the Lab and Validating Configuration

Run commands from the root directory containing the `lab` folder. Compose resolves relative volume paths from the location of `compose.yaml`.

### 8.1. Validate Compose File and Start

```bash
docker compose -f lab/compose.yaml config
docker compose -f lab/compose.yaml up -d
docker compose -f lab/compose.yaml ps
```

Expected: both `backend` and `edge` services in the running state. If images are not cached locally, Docker pulls them from the registry. Verify ports 18080, 18443, and 18444 are not used by other processes.

Check startup logs:

```bash
docker compose -f lab/compose.yaml logs --tail=50 backend edge
```

If a container restarts or exits, check configuration errors, certificate paths, and file read permissions before sending requests.

### 8.2. Run nginx -t Inside Both Containers

```bash
docker compose -f lab/compose.yaml exec backend nginx -t
docker compose -f lab/compose.yaml exec edge nginx -t
```

Expected: both commands report `syntax is ok` and `test is successful`. If certificate errors appear, confirm certificates/keys were created, mount paths match, and read permissions are valid. If edge reports `host not found in upstream`, confirm the backend service is on the same Compose network and the upstream name is `backend`.

You can view the loaded configuration inside the container:

```bash
docker compose -f lab/compose.yaml exec edge nginx -T
```

Use this output only in an isolated lab. Never post raw production `nginx -T` output to public logs as the config may expose internal details or secrets.

## 9. Verifying Client-Side HTTPS

On the client → edge leg, the client connects to host port 18444 yet must still use hostname `app.lab.test` in the URL to send the right SNI and verify the SAN. The `--resolve` flag maps the hostname/port to loopback without altering the URL hostname.

### 9.1. Inspect the TLS Handshake with OpenSSL

```bash
openssl s_client \
  -connect 127.0.0.1:18444 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -verify 5 \
  -verify_return_error \
  -CAfile lab/certs/lab-ca.crt \
  -alpn http/1.1 \
  </dev/null
```

Check these items:

- Handshake completes with no certificate verification errors.
- Certificate subject/SAN includes `app.lab.test`.
- Verify return code is `0 (ok)`.
- TLS version and cipher match lab policy.
- ALPN negotiates `http/1.1` if negotiated by client and server.

If the command fails, check the edge listener, SNI, certificate chain, and CA file. Do not remove `--verify_return_error` or substitute insecure skip-verification flags to hide failures.

### 9.2. Send an HTTPS Request to Edge's Health Endpoint

```bash
curl -i --verbose \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/healthz
```

Expected:

- TLS certificate verifies successfully.
- HTTP status 200.
- Body is `edge TLS OK`.

This endpoint is handled directly at the Nginx edge; it verifies client-side TLS and a local route, not the upstream connection.

### 9.3. Test HTTP-to-HTTPS Redirect

```bash
curl -i \
  --resolve app.lab.test:18080:127.0.0.1 \
  http://app.lab.test:18080/api/healthz
```

Expected: status 301 and Location pointing to `https://app.lab.test:18444/api/healthz`.

Test the full redirect chain:

```bash
curl -i -L \
  --resolve app.lab.test:18080:127.0.0.1 \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  http://app.lab.test:18080/api/healthz
```

Expected: curl follows the redirect to edge HTTPS, verifies the certificate, and receives the API response from the backend. Limit redirects in real environments to catch redirect loops.

## 10. Verifying Upstream TLS

On the Nginx edge → backend leg, Nginx connects to `backend:8443` on the Compose network. The verified hostname is `api.internal.test`, different from the public hostname used by clients.

### 10.1. Test the Backend Directly from the Lab Host

Backend port 18443 is published only on loopback. Use the internal hostname in the URL and map it to loopback:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.internal.test \
  -verify_hostname api.internal.test \
  -verify 5 \
  -verify_return_error \
  -CAfile lab/certs/lab-ca.crt \
  </dev/null
```

Expected: the backend certificate has SAN `api.internal.test` and Verify return code is `0 (ok)`.

You can send an HTTP request directly to the backend over TLS:

```bash
curl -i \
  --resolve api.internal.test:18443:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://api.internal.test:18443/api/healthz
```

Expected: HTTP 200 and JSON indicating backend is `https`. This is an independent test of the backend; it does not prove edge connected to the backend.

### 10.2. Send a Request Through Edge to Test Both Legs

```bash
curl -i --verbose \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  'https://app.lab.test:18444/api/healthz?source=client'
```

Expected: HTTP 200 and JSON similar to:

```json
{
  "backend": "https",
  "host": "api.internal.test",
  "uri": "/api/healthz?source=client",
  "forwarded_proto": "https"
}
```

The response proves the request traversed edge and returned from the backend. Fields `host`, `uri`, and `forwarded_proto` confirm the Host header, path/query, and scheme forwarded to the backend. Combine this result with the `proxy_ssl_*` config having verification enabled and Nginx logs to verify upstream TLS policy.

### 10.3. Read Logs from Both Nginx Instances

```bash
docker compose -f lab/compose.yaml logs --tail=100 edge
docker compose -f lab/compose.yaml logs --tail=100 backend
```

On edge, the access log contains upstream address, upstream status, and response time. On backend, the access log shows the request URI and Host received by the backend. If the client receives 502, inspect edge's error log to distinguish DNS/connect timeouts from TLS certificate verification errors.
## 11. Negative Tests: Proving Nginx Rejects Untrusted Upstreams

A successful request shows the path works, but to prove Nginx genuinely verifies the upstream, swap the trusted CA or hostname in a controlled test. Change only one value at a time, then restore it immediately.

### 11.1. Test With an Untrusted CA

Open `lab/edge/nginx.conf` and change:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
```

to:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/wrong-ca.crt;
```

The wrong CA is already mounted into edge in Compose. Validate config and restart edge so all workers load the new trust store:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml restart edge
```

Resend the API request:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz
```

Expected: the client still verifies edge's certificate successfully, yet Nginx edge does not trust the backend certificate and returns HTTP 502 Bad Gateway. Inspect logs:

```bash
docker compose -f lab/compose.yaml logs --tail=80 edge
```

The error log should include a message related to upstream SSL certificate verification, such as `unable to get local issuer certificate`. Exact wording and verify codes may vary across OpenSSL/Nginx versions.

Restore the correct CA in `lab/edge/nginx.conf`:

```nginx
proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
```

Run `nginx -t`, restart edge, and resend the request. Restarting clears old upstream keepalive connections, ensuring the negative test deterministically exercises the updated trust config. Expected status returns to HTTP 200. Never leave `wrong-ca.crt` as the trust store in the final config.

### 11.2. Test With a Mismatched Upstream Hostname

Keep the right CA and change:

```nginx
proxy_ssl_name api.internal.test;
```

to:

```nginx
proxy_ssl_name wrong.internal.test;
```

Validate config, restart edge, and call the API again:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml restart edge

curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz

docker compose -f lab/compose.yaml logs --tail=80 edge
```

Expected: HTTP 502 and the error log indicates the backend certificate does not match hostname `wrong.internal.test`. Because the backend certificate has SAN `api.internal.test`, hostname verification must fail.

Restore the correct value:

```nginx
proxy_ssl_name api.internal.test;
```

Run `nginx -t`, restart edge, and confirm the API request returns 200. These two negative tests prove Nginx verifies both chain trust and the upstream certificate's hostname.

### 11.3. Verify the Client Rejects an Edge Certificate From the Wrong CA

The client side must also verify the edge certificate. Send a request using an untrusted CA:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/wrong-ca.crt \
  https://app.lab.test:18444/healthz
```

Expected: curl reports a certificate verification error, typically exit code 60. This failure occurs on the client → edge leg; the request never reaches an HTTP handler. With the right CA, the same request returns 200.

## 12. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| curl reports certificate verify failed | Client doesn't trust CA, SAN mismatch, or expired certificate | Check --cacert, SAN, dates, and openssl s_client |
| Client gets 502 calling API | Edge cannot connect to backend or upstream TLS failed | Check edge error log and upstream status |
| unable to get local issuer certificate | Nginx CA bundle lacks backend's issuing CA | Check proxy_ssl_trusted_certificate and certificate chain |
| Certificate mismatches upstream hostname | Wrong proxy_ssl_name or backend SAN lacks hostname | Check SNI, SAN, and proxy_ssl_name |
| host not found in upstream | Service DNS missing in Compose network or backend container not created | Check service name, network, and Compose status |
| connect() failed (111: Connection refused) | Backend not listening on right port or service not ready | Check backend logs and `listen 8443 ssl` |
| Nginx fails to start due to cert/key | Wrong mount path, missing file, or mismatched key/cert pair | Check Compose volumes, nginx -t, certificate/key pair |
| Request /api/... returns 404 | Backend-received URI differs from expected app route | Inspect backend JSON URI and proxy_pass |
| HTTP redirects to wrong port | Redirect URL doesn't reflect lab host port | Check `return 301` and port mapping |
| Edge runs with no upstream log | Request hit local route or didn't match `/api/` | Check path and access log |

### 12.1. How to Read Logs by Leg

- If curl fails to complete TCP connect to `127.0.0.1:18444`, check port mapping and the edge listener.
- If TCP connects yet certificate verification fails, check the edge certificate, CA, and public hostname.
- If client TLS succeeds yet the API returns 502, check edge → backend connectivity, SNI, hostname verification, and the upstream CA.
- If the API returns 404 from the backend, inspect the URI/Host echoed in the backend JSON and backend logs.
- If a request returns 200 with no upstream address, you may be hitting edge's `/healthz` instead of `/api/...`.

`nginx -t` validates syntax and ability to open config/certificate files, but does not perform handshakes to upstreams. Only runtime requests test upstream TLS connectivity and certificate verification at communication time.

## 13. Finishing and Cleaning Up the Lab

Before concluding, restore the correct values in the edge config:

- proxy_ssl_server_name on;
- proxy_ssl_name api.internal.test;
- proxy_ssl_verify on;
- proxy_ssl_trusted_certificate /etc/nginx/certs/lab-ca.crt;
- proxy_pass https://backend_tls;

Validate and reload one final time:

```bash
docker compose -f lab/compose.yaml exec edge nginx -t
docker compose -f lab/compose.yaml exec backend nginx -t
docker compose -f lab/compose.yaml exec edge nginx -s reload
```

Send a final request:

```bash
curl -i \
  --resolve app.lab.test:18444:127.0.0.1 \
  --cacert lab/certs/lab-ca.crt \
  https://app.lab.test:18444/api/healthz
```

Expected: HTTP 200 from the backend over HTTPS. Then stop the containers:

```bash
docker compose -f lab/compose.yaml down --remove-orphans
```

If you do not need to keep the lab, delete the `lab` directory after confirming no needed files remain. If you want to reuse it, keep configs and public certificates, while deleting private keys/CSRs per your policy. Never delete files outside the lab directory.
## 14. Completion Criteria and Self-Check Questions

### 14.1. Expected Outcomes

| Item | Expected Result |
|---|---|
| CA and certificates | Lab CA signs two certificates with distinct SANs |
| Edge certificate | SAN includes app.lab.test and verifies successfully |
| Backend certificate | SAN includes api.internal.test and verifies successfully |
| Edge listener | HTTPS works on host port 18444 |
| Backend listener | HTTPS works on container port 8443 |
| Client → edge | curl verifies CA, hostname, and receives HTTP 200 |
| Edge → backend | Nginx sends SNI api.internal.test and verifies with lab CA |
| Proxy route | Backend receives expected Host, URI/query, and X-Forwarded-Proto |
| Wrong CA | Upstream request returns 502 and error log shows verify error |
| Wrong hostname | Upstream request returns 502 due to certificate name mismatch |
| Recovery | Restoring proper CA/name returns HTTP 200 |
| Cleanup | Containers stopped; private keys protected or deleted per policy |

### 14.2. Self-Check Questions

1. **Two TLS sessions:** Why does the client verifying the edge certificate not prove Nginx verifies the backend certificate?  
   **Answer:** These are two independent TLS handshakes. The client verifies only the edge certificate; Nginx must separately configure CA trust, SNI, hostname, and verification for the upstream.

2. **SAN:** Why does the backend certificate need SAN `api.internal.test`?  
   **Answer:** Nginx uses this hostname as `proxy_ssl_name` to verify the certificate. Common Name alone does not substitute for SAN in modern hostname verification.

3. **SNI:** Which directive enables SNI when Nginx connects to an upstream?  
   **Answer:** `proxy_ssl_server_name on;`, and `proxy_ssl_name` specifies the name sent in SNI.

4. **Trust store:** What does `proxy_ssl_trusted_certificate` do?  
   **Answer:** Specifies the CA bundle Nginx uses to verify upstream certificates.

5. **Verify:** Why must `proxy_ssl_verify on;` be set?  
   **Answer:** Because by default Nginx does not verify HTTPS upstream peer certificates. Without enabling it, the TLS connection may be encrypted yet fails to authenticate backend identity.

6. **HTTP Host:** How do `proxy_ssl_name` and `proxy_set_header Host` differ?  
   **Answer:** `proxy_ssl_name` controls the TLS/SNI hostname and certificate check; `proxy_set_header Host` controls the HTTP Host header sent to the application.

7. **502:** When `wrong-ca.crt` is used as the trust store, why can the client still verify the edge certificate while the API returns 502?  
   **Answer:** Client → edge TLS still uses the valid `lab-ca.crt`. The failure occurs on edge → backend TLS because edge does not trust the CA that issued the backend certificate.

8. **nginx -t:** Why doesn't a passing `nginx -t` prove upstream TLS works?  
   **Answer:** The command only checks config syntax and referenced files; it performs no TLS handshakes to backends. Runtime requests are required.

9. **Hostname:** If the CA is right but `proxy_ssl_name` is wrong, what happens?  
   **Answer:** The chain may be trusted, yet hostname verification fails; Nginx rejects the upstream and returns 502 for proxied requests.

10. **Security:** Why isn't the CA private key mounted into containers?  
    **Answer:** Nginx needs only the public CA certificate to verify. The CA private key is needed only when signing certificates; putting it into containers expands exposure risk.

### 14.3. Pre-Completion Checklist

- [ ] Two leaf certificates have separate SANs for public hostname and upstream hostname.
- [ ] Edge and backend certificates are signed by the lab CA and verify successfully.
- [ ] Client uses matching SNI, hostname, and CA when connecting to edge.
- [ ] Edge sets `proxy_ssl_server_name on` and the right `proxy_ssl_name`.
- [ ] Edge enables `proxy_ssl_verify on` and loads the right CA bundle.
- [ ] Backend is called only via service name/port inside the Compose network.
- [ ] HTTP redirect points to the lab's HTTPS host port.
- [ ] Requests through edge to backend retain expected URI/query and Host per design.
- [ ] Wrong CA induces an upstream verification error and is restored after the negative test.
- [ ] Wrong hostname induces a hostname verification error and is restored.
- [ ] Client also rejects the edge certificate when using the wrong CA.
- [ ] Nginx config test passes prior to reload.
- [ ] Access/error logs are used to distinguish client TLS from upstream TLS.
- [ ] Port mappings bind only to loopback in the lab.
- [ ] CA private key and server private keys are not committed or shared.
- [ ] Containers are stopped and lab files handled per retention policy.

Official References:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_ssl_server_name, proxy_ssl_name, proxy_ssl_verify, and proxy_ssl_trusted_certificate.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS listeners, certificates, and private keys.
- [OpenSSL — req](https://docs.openssl.org/3.0/man1/openssl-req/): generating private keys, CSRs, and self-signed certificates.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): signing CSRs and inspecting certificates.
- [OpenSSL — verify](https://docs.openssl.org/3.0/man1/openssl-verification-options/): chain validation, purpose, and hostname verification.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): testing TLS handshakes, SNI, and certificates.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): DNS service names and inter-container networks.

**Key Takeaway:** Client-side HTTPS and upstream TLS are two independent sessions. A secure reverse proxy configuration requires clients to verify the edge certificate while Nginx enables SNI, hostname verification, and CA trust when connecting to backends. Test both valid cases and wrong-CA/wrong-hostname cases to prove verification policies are genuinely enforced.
