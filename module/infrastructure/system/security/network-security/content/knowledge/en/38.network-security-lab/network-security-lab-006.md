# Lab: Enabling TLS and Verifying the Certificate Chain

**TLS (Transport Layer Security)** protects data in transit between two connection endpoints through key negotiation, encryption, integrity checks, and certificate-based identity authentication. In HTTPS, TLS typically authenticates the **server** before the client sends application data. However, configuring “HTTPS enabled” does not automatically mean the client **trusts the right server**, **receives the complete certificate chain**, or **has the connection protected across every hop**.

This lab belongs to the **Network Security Lab Project** chapter of the `SECURITY_NETWORK_SECURITY` module, where knowledge of firewalls, segmentation, DNS, VPNs, network monitoring, and infrastructure management is applied to deploy a TLS service and verify technical evidence. The focus is **enabling TLS for a lab endpoint, building and verifying a certificate chain consisting of Root CA → Intermediate CA → Server certificate**, testing misconfiguration scenarios, and establishing clear acceptance criteria.

> **Safety boundary:** All examples run on a machine/lab you are authorized to administer. Self-generated certificates and CAs are strictly for learning environments and must never be used as public production certificates. Never disable certificate verification with `curl -k`, `--insecure`, or “trust all” to mark the lab successful.

## 1. Objectives, Deliverables, and Prerequisites

By the end of the lesson, learners must be able to:

1. Explain the difference between **TLS handshake**, **certificate chain**, **trust anchor**, and **hostname verification**.
2. Create a Root CA and Intermediate CA in the lab, then issue a server certificate with `subjectAltName` (SAN), `serverAuth`, and an appropriate private key.
3. Configure an HTTPS server allowing only TLS 1.2/1.3 in the lab and serving `leaf + intermediate`.
4. Verify the chain with `openssl verify`, and test live connections with `openssl s_client` and `curl` using SNI/hostname and the proper trust store.
5. Recognize untrusted CA errors, missing intermediates, hostname mismatches, expired certificates, and mismatched private keys.
6. Document evidence, test results, and renewal/rollback plans suited to network security operations.

### 1.1. Recommended Environment

| Component | Lab Value | Notes |
| --- | --- | --- |
| TLS server | Nginx on Linux | Can substitute Apache, HAProxy, Envoy, or an ingress controller; syntax will differ. |
| Test client | Same lab host | Connects via `127.0.0.1:8443` to avoid generating out-of-scope traffic. |
| Service name | `app.lab.test` | `.test` is reserved for testing; no public DNS registration required. |
| Lab HTTPS port | TCP/8443 | Avoids occupying port 443 of any running service. |
| Toolset | OpenSSL, curl, Nginx | Commands assume an OpenSSL version supporting `-addext` and `-verify_hostname` (e.g., OpenSSL 1.1.1/3.x). |
| Test PKI | `root.crt`, `intermediate.crt`, `app.crt`, and private keys | Root is trusted only locally via `-CAfile` or `--cacert` in this lab. |
| Network boundary | Local loopback | Moving to another VM requires access permissions, firewall rules, DNS, and corresponding logs. |

**Before starting:** ensure administrative access to the Nginx host, readiness to restore configs on error, no production accounts or domains used, and no CA/server private keys committed to Git. In container environments, you may run Nginx in a lab container and bind TCP/8443 to loopback instead of installing directly.

### 1.2. Lab Diagram

```mermaid
flowchart LR
    C["Client curl / openssl"] -->|"TLS on 127.0.0.1:8443\nSNI=app.lab.test"| S["Nginx HTTPS"]
    S -->|"Sends leaf + intermediate"| C
    C -->|"Verifies chain to trust anchor"| R["Locally specified Root CA"]
    I["Intermediate CA"] -->|"Signs"| L["Server certificate\nSAN=app.lab.test"]
    R -->|"Signs"| I
    L -->|"Configured on server"| S
```

**Distinguish the two directions in the diagram:** the arrows `Root → Intermediate → Leaf` represent the **certificate signing relationship**, whereas the server sends **Leaf → Intermediate** to the client. The Root CA normally already resides in the client's trust store and **does not need to be sent in the TLS handshake**. In this lab, the client is given the Root CA via an explicit verification argument.

## 2. Background: TLS and Certificate Chains

### 2.1. What Guarantees Does TLS Provide?

- **Confidentiality in transit:** application data after TLS session setup is encrypted; a passive network observer normally cannot read the content.
- **Integrity:** unauthorized tampering in transit fails the session's integrity/authentication checks.
- **Server authentication:** with proper PKI, the client verifies signatures and certificate constraints, and confirms the certificate is valid for the target service name.
- **Forward secrecy:** modern TLS uses appropriate ephemeral key exchange, reducing the risk of past session decryption if a long-term key is compromised.

TLS **does not** decide who is authorized to call an API, does not replace firewalls/VPNs/IDS/IPS, and does not protect content **after decryption** at the server or reverse proxy. TLS authenticates the client only when **mTLS** or an additional authentication mechanism is designed.

### 2.2. Leaf, Intermediate, and Root

| Component | Role | Practical Deployment |
| --- | --- | --- |
| **Root CA / Trust anchor** | Initial anchor of trust; usually self-signed, distributed independently via a trust system | Private key must be strictly protected; root public certificate sits in the trust store. |
| **Intermediate CA** | Signed by root (or higher CA), used to sign server certificates | Server normally must send the intermediate certificate so clients can build the chain. |
| **Leaf / End-entity / Server certificate** | Binds server public key to an identity like `app.lab.test` | Server sends leaf in the TLS handshake and keeps the matching private key secret. |

Sample chain:

```text
Client trust store:
  Lab Root CA                 [self-signed; CA:TRUE]
       |
       | signs Intermediate CA
       v
  Lab Intermediate CA         [CA:TRUE; pathLen:0]
       |
       | signs server certificate
       v
  app.lab.test                [CA:FALSE; SAN=DNS:app.lab.test; EKU=serverAuth]
       ^
       |
  Nginx sends: app.crt + intermediate.crt
  Nginx keeps: app.key (PRIVATE; never sent to client)
```

A typical validation path checks:

1. **Signatures and path building:** leaf is signed by intermediate; intermediate is signed by a client-trusted CA.
2. **Validity period:** `notBefore ≤ current time ≤ notAfter` across required certificates.
3. **CA constraints and key usages:** intermediate must be permitted to sign certs; leaf must not act as a CA and must fit TLS server usage.
4. **Target identity:** SAN must include the exact hostname; `CN` should not substitute for SAN in hostname validation.
5. **Algorithms/policy:** keys, signatures, policies, and cryptographic strength meet client and organizational standards.
6. **Revocation status:** where needed, OCSP/CRL or lifecycle controls apply; a basic verify command **does not guarantee revocation was checked**.

**Important:** `verify return code: 0 (ok)` is insufficient to conclude a connection is “completely secure” if the command skipped hostname verification, used an inappropriate CA, or ignored revocation/environment context. Always verify the exact service identity and protection scope.

### 2.3. SNI and SAN Are Not the Same Thing

- **SNI (Server Name Indication):** the client declares the target hostname when starting the handshake (in standard TLS), helping the server select the right certificate/virtual host.
- **SAN (Subject Alternative Name):** the list of identities attested by the CA inside the certificate; the client checks whether the requested hostname matches the SAN.

SNI helps **select** a certificate; SAN helps **verify** a certificate. A server can return the right certificate via SNI while that certificate is still expired, missing an intermediate, or untrusted by the client.

## 3. Preparing Keys and Certificates Within Lab Scope

All commands in this section run in a **dedicated test directory** on Linux with OpenSSL and file creation permissions. The example uses RSA for broad compatibility; real deployments should choose algorithms, key sizes, and lifetimes per current policy.

**Never commit `root.key`, `intermediate.key`, `app.key`, `*.srl` files, or CSRs with sensitive details to public repositories.** Public certificates may be stored for testing, while private keys must remain protected.

### Step 1 — Create a Directory with Tight File Permissions

```bash
umask 077
mkdir -p "$HOME/tls-lab"
cd "$HOME/tls-lab"
```

`umask 077` prevents other users from reading newly created files by default. Production Root CAs need dedicated key management (HSM/offline root, audited issuance procedures); here we simulate inside the lab.

### Step 2 — Create the Lab Root CA

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 \
  -out root.key

openssl req -new -x509 -sha256 -days 365 \
  -key root.key -out root.crt \
  -subj "/CN=TLS Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:1" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Explanation:

- `root.key` is the Root CA's private key; **never install this key on the web server**.
- `root.crt` is the self-signed public certificate, acting as trust anchor only when the client **is explicitly configured to trust it**.
- `CA:TRUE` and `keyCertSign` allow the CA to sign certificates.
- `pathlen:1` on the root allows at most one subordinate CA layer beneath it under this constraint; the intermediate will use `pathlen:0`.

A self-signed CA is not automatically trusted by browsers or curl. **Do not** import a test Root CA into the system-wide trust store just to make curl pass; passing it via an explicit verification parameter in the lab avoids polluting the host system.

### Step 3 — Create the Intermediate CA and Have Root Sign It

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 \
  -out intermediate.key

openssl req -new -sha256 \
  -key intermediate.key -out intermediate.csr \
  -subj "/CN=TLS Lab Intermediate CA"

cat > intermediate.ext <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -sha256 -days 120 \
  -in intermediate.csr \
  -CA root.crt -CAkey root.key -CAcreateserial \
  -out intermediate.crt -extfile intermediate.ext
```

`intermediate.crt` is the CA certificate signed by root. `pathlen:0` prevents the intermediate **from issuing another subordinate CA**, while still allowing it to sign leaf certificates. Serial files created by OpenSSL must be managed if issuing multiple certificates; this small lab issues one certificate per tier.

### Step 4 — Create the Key and CSR for the HTTPS Server

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 \
  -out app.key

openssl req -new -sha256 \
  -key app.key -out app.csr \
  -subj "/CN=app.lab.test"

cat > app.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -sha256 -days 30 \
  -in app.csr \
  -CA intermediate.crt -CAkey intermediate.key -CAcreateserial \
  -out app.crt -extfile app.ext
```

`CN=app.lab.test` in the CSR makes the name human-readable, yet **hostname verification relies on SAN** `DNS:app.lab.test`. If adding an alias like `api.lab.test`, include it in SAN and reissue the certificate properly rather than merely adding `server_name` in Nginx.

`extendedKeyUsage=serverAuth` specifies the certificate's purpose. `CA:FALSE` prevents the leaf from acting as a subordinate CA. `keyEncipherment` in the RSA example supports compatibility with some older TLS setups; in modern TLS, `digitalSignature` is essential for signature-based authentication. Exact requirements depend on key algorithm and authentication mode.

### Step 5 — Concatenate fullchain in the Right Order

```bash
cat app.crt intermediate.crt > fullchain.pem
```

In this example:

- `app.crt`: leaf.
- `intermediate.crt`: intermediate.
- `fullchain.pem`: **leaf first, intermediate second**.
- `root.crt`: **need not** be appended to the chain sent by the server; clients receive the trust anchor independently.
- `app.key`: private key must **never** be appended to the chain file served to clients.

A common mistake is configuring Nginx with only `app.crt`, causing the server to **omit the intermediate**. A clean-cache client will fail to build a trust path even if local offline checks supplying the intermediate separately still pass.

## 4. Verifying Certificates Before Enabling Nginx

Performing “offline” checks eliminates wrong SAN, EKU, CA constraints, or key mismatches before modifying the service.

### 4.1. Inspect Fields on Leaf and CAs

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates
openssl x509 -in app.crt -noout -text
openssl x509 -in intermediate.crt -noout -text
openssl x509 -in root.crt -noout -text
```

In the output, verify these fields:

| Field | On Leaf | On Intermediate / Root |
| --- | --- | --- |
| `Issuer` and `Subject` | Issuer is `TLS Lab Intermediate CA` | Intermediate issuer is Root; root is self-signed. |
| `Basic Constraints` | `CA:FALSE` | `CA:TRUE`, path length as configured. |
| `Subject Alternative Name` | `DNS:app.lab.test` | Not required for lab purpose. |
| `Extended Key Usage` | `TLS Web Server Authentication` or `serverAuth` | Do not assume identical to leaf. |
| `Key Usage` | `Digital Signature`, optionally `Key Encipherment` | `Certificate Sign`, `CRL Sign`. |
| `Not Before/Not After` | Currently valid time window | CAs must have appropriate valid lifetimes. |

### 4.2. Verify the Certificate Path with OpenSSL

```bash
openssl verify \
  -purpose sslserver \
  -CAfile root.crt \
  -untrusted intermediate.crt \
  app.crt
```

Expected output:

```text
app.crt: OK
```

This proves OpenSSL can construct and verify a path from `app.crt` to `root.crt` when **the intermediate is explicitly supplied**. It **does not prove Nginx will send the intermediate during a handshake**, nor does it verify a live network connection or target hostname at call time. Those are tested next.

### 4.3. Verify the Private Key Matches the Leaf

You can compare the SHA-256 hash of the public key extracted from the private key against that in the certificate. This works for RSA and other key types supported by the tool:

```bash
openssl pkey -in app.key -pubout -outform DER \
  | openssl dgst -sha256

openssl x509 -in app.crt -pubkey -noout \
  | openssl pkey -pubin -pubout -outform DER \
  | openssl dgst -sha256
```

Both hashes must **match**. If they differ, `app.key` does not match `app.crt` and Nginx may fail to load. Never paste real private keys onto websites or tickets for checking; compare only on a host authorized to hold the key.

### 4.4. Check Upcoming Expiration

```bash
# Exit code = 0 if app.crt remains valid for more than 7 days from now.
openssl x509 -in app.crt -noout -checkend 604800

# View exact validity dates for replacement planning.
openssl x509 -in app.crt -noout -startdate -enddate
```

`-checkend` relies on the local system clock; time synchronization (NTP or a trusted time source) is essential. The lab creates a 30-day leaf and longer-lived CAs; real operations require **pre-expiry alert thresholds** per policy rather than renewing on expiration day.

## 5. Enabling TLS for Nginx in the Lab

The steps below assume Nginx is installed and `/etc/nginx/conf.d/*.conf` is included in the `http` block. In other layouts, place the `server` block in the corresponding location. **Never overwrite production configs**; use a lab host or a separate virtual host.

### Step 1 — Place Certificate and Key Where Nginx Can Read Them

```bash
sudo mkdir -p /etc/nginx/tls-lab

# Public chain: clients may receive this during TLS handshake.
sudo install -m 0644 fullchain.pem /etc/nginx/tls-lab/fullchain.pem

# Private key: readable only by authorized account/process.
sudo install -m 0600 app.key /etc/nginx/tls-lab/app.key
```

Never copy `root.key` or `intermediate.key` into Nginx's directory. In production, enforce proper ownership, Nginx worker privileges, secret managers, encrypted backups, and key rotation.

### Step 2 — Configure the HTTPS Virtual Host

Add to a file included by Nginx inside `http` (e.g., `/etc/nginx/conf.d/tls-lab.conf`):

```nginx
server {
    listen 127.0.0.1:8443 ssl;
    server_name app.lab.test;

    ssl_certificate     /etc/nginx/tls-lab/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls-lab/app.key;

    # Enable only modern TLS versions supported by the environment.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Lab-specific restriction; actual cipher/group settings
    # must match policy and the running OpenSSL/Nginx versions.
    ssl_session_tickets off;

    location / {
        default_type text/plain;
        return 200 "TLS lab OK\n";
    }
}
```

In Nginx, `ssl_certificate` must point to the concatenated fullchain in the proper order. `ssl_certificate_key` points to the leaf private key. `ssl_protocols` does not by itself guarantee which cipher suites or key-exchange groups are accepted on every software version; verify empirically.

**Port note:** `listen 127.0.0.1:8443` accepts loopback connections only. If using two VMs on a lab network, choose an owner-approved IP/port, configure explicit firewall/ACLs, and use a certificate whose SAN matches the tested hostname. Never open `0.0.0.0:8443` on a production machine just for a lab.

### Step 3 — Validate Syntax and Reload Configuration

```bash
sudo nginx -t
sudo nginx -s reload
```

If `nginx -t` fails, **do not reload**; inspect file paths, private key permissions, cert/key pairing, and port conflicts. `reload` should only be run while the service is running and config is valid. On systemd distros, service management commands may vary; follow standard operational procedures.

## 6. Testing TLS Handshake, SNI, and Certificate Chain Over the Wire

This is the most important step: verify **what the server sent**, **whether the client actually built the chain**, and **whether the hostname matched**.

### 6.1. OpenSSL s_client: Testing from the Client Perspective

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -CAfile root.crt \
  -verify_return_error \
  -showcerts < /dev/null
```

Parameter breakdown:

| Parameter | Meaning |
| --- | --- |
| `-connect 127.0.0.1:8443` | Actual network target; loopback in the lab. |
| `-servername app.lab.test` | Sends SNI so the server picks the right virtual host/certificate. |
| `-verify_hostname app.lab.test` | Forces verification of the hostname inside the certificate. |
| `-CAfile root.crt` | Uses the lab trust anchor without modifying the system trust store. |
| `-verify_return_error` | Does not silently continue when certificate validation fails. |
| `-showcerts` | Prints the certificates **actually sent by the server** during the handshake. |

Key lines to look for:

- `Certificate chain` contains **leaf** and **intermediate** properly (typically indices `0` and `1`).
- Leaf shows `subject`, `issuer`, SAN, and validity matching `app.lab.test`.
- Verification result is `Verify return code: 0 (ok)` with `-verify_hostname` enabled and the proper trust anchor.
- `Protocol` or similar line shows the negotiated TLS version; `Cipher` shows the actual session cipher suite.

**Note:** `-showcerts` reveals what the server sent, distinct from certificates OpenSSL might fetch from a trust store. If only the leaf appears, do not assume the intermediate was sent simply because offline `openssl verify` succeeded.

### 6.2. curl: Verify HTTPS and Response Body

```bash
curl --noproxy '*' \
  --resolve app.lab.test:8443:127.0.0.1 \
  --cacert ./root.crt \
  --verbose \
  https://app.lab.test:8443/
```

Expected:

- Client verifies certificate with no CA/hostname errors.
- TLS negotiates an allowed protocol version.
- HTTP returns status 200 and body `TLS lab OK`.
- The URL keeps the hostname to test SAN verification, while `--resolve` maps that name to loopback **only for this curl command**.

`--resolve` does not prove network-wide DNS works. Moving to a real service requires testing DNS resolvers/views, load balancers, NAT, firewalls, VPNs, and how clients resolve target hostnames/IPs. `--noproxy '*'` prevents environment proxies from altering the path in this example.

### 6.3. Testing TLS 1.2 and 1.3 Individually

```bash
# Test a TLS 1.2 session (if supported by OpenSSL/Nginx builds).
openssl s_client -connect 127.0.0.1:8443 \
  -servername app.lab.test -tls1_2 \
  -CAfile root.crt -verify_hostname app.lab.test \
  -verify_return_error < /dev/null

# Test a TLS 1.3 session.
openssl s_client -connect 127.0.0.1:8443 \
  -servername app.lab.test -tls1_3 \
  -CAfile root.crt -verify_hostname app.lab.test \
  -verify_return_error < /dev/null
```

If software supports both versions, both are expected to succeed. For TLS 1.0/1.1, the lab policy is **disallowed**; if a tool can attempt legacy protocols, the handshake is expected to fail. Newer OpenSSL builds may disallow legacy protocols on the client side, so distinguish **unsupported by client** from **rejected by server**.

## 7. Failure Tests to Execute

Do not test only happy paths. TLS configuration quality also shows in whether clients **properly reject invalid certificates**.

| Test ID | Lab Setup | Expected | What It Proves |
| --- | --- | --- | --- |
| `TLS-01` | Valid hostname, trusted CA, fullchain, TLS 1.2/1.3 | **PASS**, returns HTTP 200 | Trust path and hostname match the tested connection. |
| `TLS-02` | Omit `--cacert`, assuming lab Root CA is absent from default trust store | **unknown/untrusted CA** error | Client does not accept arbitrary CAs. |
| `TLS-03` | Request `other.lab.test` while leaf SAN has only `app.lab.test` | **Hostname mismatch** | SAN is enforced; SNI does not replace SAN. |
| `TLS-04` | Server sends only leaf, omitting intermediate | Fails when client lacks intermediate in cache/trust | Server must provide complete chain for target clients. |
| `TLS-05` | Expired or not-yet-valid certificate | Client rejects if validity checking works | Time and validity are part of chain verification. |
| `TLS-06` | Server private key does not match leaf | `nginx -t` or config reload fails | Cert/key pair must match and be properly managed. |
| `TLS-07` | Attempt disallowed TLS version | Handshake rejected, provided client can initiate probe | Weak protocols are not supported outside policy. |
| `TLS-08` | Same hostname on endpoint behind reverse proxy/LB | Record cert/chain at exact TLS termination point | Avoid confusing outer hop protection with internal hops. |

### 7.1. Intentionally Testing Wrong Hostname

```bash
curl --noproxy '*' \
  --resolve other.lab.test:8443:127.0.0.1 \
  --cacert ./root.crt \
  https://other.lab.test:8443/
```

In the current lab, the certificate only has SAN `app.lab.test`. `other.lab.test` is absent from SAN, so curl must **reject due to hostname mismatch**. Never “fix” the result with `--insecure`. If the server picks another certificate matching `other.lab.test` due to SNI config, inspect the real virtual host and adjust the test so it still measures the right hypothesis.

### 7.2. Intentionally Testing Missing Intermediate

In a lab environment **with no production traffic**, back up the Nginx config, temporarily switch `ssl_certificate` from `fullchain.pem` to `app.crt`, run `nginx -t`, and reload. Re-run `s_client` with `-CAfile root.crt` and `-verify_return_error`.

A clean client lacking the intermediate is expected to fail chain building, typically with `unable to get local issuer certificate`. Afterward, **immediately restore** `fullchain.pem`, run `nginx -t`, and re-run `TLS-01`.

**Never run this test on a production service.** Some clients may fetch intermediates via AIA or already cache them and still succeed; clearly document client type and trust store. `openssl s_client` serves as a clean reference in this test because it does not fetch intermediates over the network by default like some applications.

### 7.3. Checking Certificate Validity and Clock Errors

Instead of issuing an intentionally expired cert in the same lab, first inspect:

```bash
openssl x509 -in app.crt -noout -dates
openssl x509 -in app.crt -noout -checkend 604800
```

If a dedicated lab tests expiration errors, it can supply a **pre-generated expired certificate** from an authorized test fixture. Clients checking validity are expected to reject it. Never change the clock on a production host or disable certificate verification to simulate time errors; doing so disrupts authentication, logs, and many services.

### 7.4. Recognizing Certificates Outside the Trust Chain

If you swap `-CAfile root.crt` for a CA certificate that is not the issuer/trust anchor of the chain, verification will fail unless another **valid trust path** is supplied. A self-signed CA existing on disk **does not make it trusted** by clients; trust must be established through the trust store and policy.

## 8. Reading Error Results and Finding Root Causes

| Symptom | Causes to Check | How to Distinguish |
| --- | --- | --- |
| `unable to get local issuer certificate` | Missing intermediate, wrong CA chain, or missing trust anchor | Compare `-showcerts` against `app.crt`/`intermediate.crt`; recheck `-CAfile`. |
| `self-signed certificate in certificate chain` | Client lacks matching trust anchor or hit untrusted cert | Inspect actual root, CAfile/trust store, and server-sent chain. |
| `certificate verify failed: hostname mismatch` | SAN missing target name, client used IP instead of hostname, SNI picked wrong vhost | Use `-verify_hostname`, inspect SAN and exact URL host. |
| `certificate has expired` / `not yet valid` | Leaf/CA validity window or wrong clock | Check `-dates` across entire chain; verify time sync. |
| Nginx reports key mismatch | `app.key` does not match public key in `app.crt` | Compare public key hashes; verify loaded file paths. |
| TLS handshake failure | No overlapping protocol/cipher/group, SNI error, or TLS policy | Cross-check TLS versions, server logs, and certs; never downgrade crypto unilaterally. |
| curl succeeds with `-k` yet fails normally | TLS verification failed; `-k` bypassed the error | Remove `-k`, verify CA/SAN/chain/time, do not mark accepted. |
| HTTPS at load balancer works yet backend uses HTTP | TLS terminates at LB; downstream leg unencrypted | Inspect TLS termination diagram and backend protection policy. |
| Valid cert yet request returns 403/500 | TLS succeeded while HTTP/authz/backend failed | Separate TLS logs, HTTP status, IAM, and app logs. |
| `s_client` verifies OK yet curl fails | Different SNI/hostname, proxy, CA store, or network path | Compare exact commands, trust stores, and endpoints of both clients. |

**Do not confuse layers:** bad DNS resolution leads to wrong hostnames/endpoints; a firewall blocking TCP keeps the TLS handshake **from starting**; TLS verification failure occurs after TCP connects; HTTP 401/403 occurs inside a valid TLS session. A single failed `curl` command is not enough to blame the certificate chain.

## 9. TLS Termination, mTLS, and Protection Scope

### 9.1. HTTPS Can Terminate Before the Application

```mermaid
flowchart LR
    U["Client"] -->|"TLS #1"| L["Load balancer / reverse proxy"]
    L -->|"HTTP or TLS #2"| B["Backend app"]
    L -.-> F["Access/TLS logs"]
    B -.-> A["App logs"]
```

When TLS terminates at the load balancer:

- The certificate the client sees is presented by the **load balancer**, not necessarily the backend's certificate.
- If proxy → backend uses HTTP, data **is not protected by TLS on that hop**; another network control or backend TLS is required.
- If proxy → backend also uses TLS, inspect **CA, SAN, hostname, expiration, and security** independently on that second hop.
- Some proxies may not validate backend certificates by default or depending on config; verify empirically rather than merely toggling “https upstream”.

For services traversing VPN/cloud, diagrams must explicitly show TLS start/termination points, routes/zones, firewalls/ACLs, and log collection points to avoid claiming “end-to-end encryption” when only one segment uses TLS.

### 9.2. One-Way TLS vs. mTLS

- **TLS server authentication:** client verifies the server's certificate. Standard web browsers visiting HTTPS use this model.
- **Mutual TLS (mTLS):** server also requests and verifies a client certificate, suitable for service-to-service or policy-mandated APIs. mTLS **is not enabled by default** just by setting `ssl_certificate` in Nginx.
- **Application authorization:** after verifying a certificate, the system still must decide which APIs/resources that identity may call via roles or policies.

When using mTLS, add trusted client CAs, client certificate lifecycle management, identity mapping, permissions, and revocation separately. Never grant a server certificate `clientAuth` just to bypass proper identity design.

## 10. Safe Operations When Using Real Certificates

### 10.1. Key Management and Issuance Permissions

- Leaf private keys must be readable only by authorized processes/groups; keep them out of CI logs, tickets, and unencrypted backups.
- Root private keys require stricter controls than intermediates; many PKIs use offline roots/HSMs and audited signing ceremonies.
- Never use a lab test CA as a general trusted CA in enterprise systems.
- In production, certificates may come from public CAs, internal CAs, or ACME depending on service; verify domain ownership requirements and client trust stores.
- Backups and recovery require access control, encryption, and revocation/replacement procedures if keys leak.

### 10.2. Automated Renewal Without Downtime

Lifecycle to track:

```mermaid
flowchart TD
    A["Certificate inventory + owner"] --> B["Pre-expiry alert"]
    B --> C["Reissue / rotate key as appropriate"]
    C --> D["Install leaf + intermediate cleanly"]
    D --> E["Verify Nginx -t / health"]
    E --> F["Reload within change window"]
    F --> G["Verify chain, SAN, TLS, application"]
    G --> H{"Passed?"}
    H -- "Yes" --> I["Update SoT, logs, and next expiry"]
    H -- "No" --> J["Roll back per runbook, investigate"]
```

Fields to keep in a **certificate inventory**: FQDN/SAN, asset ID/owner, TLS termination point, CA/issuer, serial/fingerprint, `notAfter`, secret path (never the key content), issuance method, renewal system, alert thresholds, dependencies, and incident responder.

Renewal is more than swapping files: verify the **running process actually serves the new certificate** after reload, not just that the file sits on disk. Keep previous config for rollback within policy and avoid revoking the old cert prematurely while nodes are still draining.

### 10.3. Issues Basic Chain Testing Does Not Cover

| Objective | Additional Verification |
| --- | --- |
| **Certificate revocation** | OCSP/CRL and how clients handle failures/status; basic chain checks cannot prove revocation handling. |
| **Cryptography and protocols** | Product-appropriate ciphers/groups/signature algorithms; live TLS 1.2/1.3 tests. |
| **Certificate Transparency** | Applies to public certificates per browser/ecosystem rules; do not conflate with internal CAs. |
| **HTTP security headers** | HSTS/cookie flags/CSP per application needs; enable HSTS only after HTTPS works reliably. |
| **Internal hop encryption** | TLS between proxy and backend or equivalent protection matching threat model. |
| **Monitoring** | Alerts for expiry, handshake error spikes, request failures, unexpected issuer/cert changes. |
| **Network security** | Firewalls, segmentation, IDS/IPS, DNS, access management, and logging; TLS does not replace these layers. |

### 10.4. Never Use Self-Signed Certificates to Mask Production PKI Errors

In the lab, the self-signed Root CA is intentional and explicitly trusted via `--cacert`. In real systems, if an endpoint presents an untrusted certificate, telling users to click “Continue anyway” or disabling verification is a bug to fix. Inspect CA/chain, SAN, service name, DNS, and clock, then deploy the proper certificate type; never train users to accept arbitrary certificates.

## 11. Lab Results Recording Template

A concise evidence package should contain **secret-free configs**, client check outputs, UTC timestamps, OpenSSL/Nginx versions, and test condition notes. Never paste private keys or full certificate bodies into general reports; record fingerprints and public certificate file paths.

| Test ID | Expected | Observed Result (Example) | Status |
| --- | --- | --- | --- |
| `TLS-01` | Valid CA, SAN, fullchain; HTTPS 200 | `Verify return code: 0 (ok)`, `TLS lab OK` | `PASS` |
| `TLS-02` | Untrusted when missing lab root | curl reports CA trust failure | `PASS` |
| `TLS-03` | Wrong hostname rejected | curl hostname mismatch | `PASS` |
| `TLS-04` | Missing intermediate fails clean client | s_client cannot build chain to root | `PASS` |
| `TLS-05` | Cert valid with upcoming expiry check | `-checkend 604800` exits 0 | `PASS` at test time |
| `TLS-06` | Cert/key match | Public key hashes match | `PASS` |
| `TLS-07` | TLS 1.2 & 1.3 per policy; old versions denied | 1.2/1.3 handshake OK | `PASS` if old version test has sufficient data; else `INCONCLUSIVE` |
| `TLS-08` | Identify exact TLS termination point | Network diagram and logs at exact point | `PASS` once verified |

**Status rules:** `PASS` only with sufficient cross-checked evidence; `FAIL` when differing from expectation; `INCONCLUSIVE` when conditions or logs are missing; `NOT RUN` when not executed; `N/A` when inapplicable with justification. Never turn bypassed validation into `PASS`.

### 11.1. Sample Evidence Record (Synthetic Data)

```yaml
lab_id: "NET-TLS-CHAIN-006"
environment: "isolated-local-lab"
service: "app.lab.test:8443"
tls_termination: "nginx-on-127.0.0.1"
trust_anchor: "root.crt (lab-only, supplied via --cacert/-CAfile)"
certificate:
  san: ["DNS:app.lab.test"]
  chain_sent: ["app.crt", "intermediate.crt"]
  root_sent_by_server: false
  private_key_location: "restricted; not attached"
tested_at_utc: "2026-11-28T04:00:00Z"
tests:
  - id: "TLS-01"
    expected: "valid chain and hostname; HTTPS 200"
    result: "pass"
    evidence: ["s_client_output_redacted", "curl_output_redacted"]
  - id: "TLS-03"
    expected: "wrong hostname rejected"
    result: "pass"
    evidence: ["curl_hostname_failure_redacted"]
limitations:
  - "Loopback only; no real DNS, VPN, firewall or reverse-proxy path tested"
  - "Revocation status and external CA trust are not established"
```

This illustrative template is not logs from a real run. When submitting, fill in **observed** results and attach corresponding files/evidence; redact private data and store paths in an access-restricted location.

## 12. Scenario Analysis Questions

**Scenario A — Client reports “unknown CA” even though Nginx has TLS enabled.**

What to check: root trust anchor on client, certificate actually sent by server, intermediate chain, fingerprint/issuer, and CAfile path. Never enable `--insecure`; in the lab, specify `root.crt` accurately with `--cacert`/`-CAfile`.

**Scenario B — Offline `openssl verify` passes yet Chrome or curl errors out.**

The server may not send the intermediate, SAN may not match the requested name, SNI may select the wrong virtual host, root may be missing from the app's trust store, or the certificate expired. Run `s_client -showcerts -verify_hostname` against the exact endpoint to see the live chain.

**Scenario C — Edge proxy has a valid certificate, yet auditors ask whether the backend API is encrypted.**

Answer: insufficient data. Inspect whether proxy → backend uses HTTP or TLS, if TLS whether hostname/chain are verified, who manages private keys, and logs at termination points.

**Scenario D — After renewal, some nodes still serve the old certificate.**

Check upstream load balancers, per-node deployment/reloads, SNI, caches/rollout state, inventory, and live cert fingerprints from each node. Complete the rollout before marking business tasks done; watch expiry alerts for unrotated nodes.

**Scenario E — Connecting by IP rejects the certificate even though the hostname works.**

The certificate currently has DNS SAN `app.lab.test`, not IP SAN `127.0.0.1`. Visiting `https://127.0.0.1:8443` makes the client validate IP identity instead of DNS. In the lab, use the hostname URL with `--resolve`; in real deployments, add an IP SAN only when IP access is an intended served identity, following issuance policy.

## 13. Final Acceptance Checklist

- [ ] Lab admin privileges confirmed and no out-of-scope endpoints touched.
- [ ] TLS server uses a protected private key; Root/Intermediate CA private keys are absent from the web server.
- [ ] Leaf has `CA:FALSE`, exact hostname SAN, `serverAuth`, valid dates, and proper algorithms.
- [ ] Intermediate has `CA:TRUE`, cert-signing rights, and valid signing path to a trusted Root CA.
- [ ] `fullchain.pem` follows leaf → intermediate order; private key never exposed and server does not rely on sending root.
- [ ] `openssl verify -purpose sslserver` succeeds with the issued CA/intermediate.
- [ ] Public key hashes of leaf cert and server private key match.
- [ ] `nginx -t` succeeds and Nginx actively serves the configured cert/key.
- [ ] `s_client` uses SNI, `-verify_hostname`, `-CAfile`, `-verify_return_error`, and `-showcerts`; recorded server-sent chain.
- [ ] `curl` verifies HTTPS without `-k` or `--insecure`; URL uses exact hostname and app returns expected response.
- [ ] Verified TLS 1.2/1.3 per config, without allowing legacy versions by default.
- [ ] Wrong-CA, wrong-hostname, and missing-intermediate tests executed in lab or explicitly explained if skipped.
- [ ] Clear assessment covers validity, hostname, trust anchor, revocation, and verification limits.
- [ ] If behind reverse proxy/LB, TLS termination diagram and backend hop verified.
- [ ] Expiry alert, renewal, inventory, rollback, and certificate owner plan documented.
- [ ] Report records logs/test statuses without leaking private keys or polluting global trust stores with lab CAs.

**Core principle:** enabling TLS is configuration; **verifying the certificate chain is identity and trust verification**. A lab meets requirements when clients validate exact hostname and certification path, the server provides proper leaf/intermediate certs, HTTPS flows succeed, and invalid certificates are rejected without bypassing security checks.

## References

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://datatracker.ietf.org/doc/html/rfc8446): TLS 1.3 and security goals.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://datatracker.ietf.org/doc/html/rfc9325): guidance on version selection, configuration, and secure TLS operation.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://datatracker.ietf.org/doc/html/rfc5280): certificate path validation, CA constraints, key usage, and CRLs.
- [RFC 9525 — Service Identity in TLS](https://datatracker.ietf.org/doc/html/rfc9525): validating service/hostname identity in TLS.
- [RFC 6066 — Transport Layer Security (TLS) Extensions](https://datatracker.ietf.org/doc/html/rfc6066): TLS extensions including SNI.
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://datatracker.ietf.org/doc/html/rfc8555): automated issuance and renewal in suitable environments.
- [OpenSSL — s_client manual](https://docs.openssl.org/3.0/man1/openssl-s_client/): inspecting handshakes, SNI, certificate chains, and trust.
- [OpenSSL — verify manual](https://docs.openssl.org/3.0/man1/openssl-verify/): verifying certificate paths and validation flags.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): configuring `ssl_certificate`, `ssl_certificate_key`, and HTTPS virtual hosts.
