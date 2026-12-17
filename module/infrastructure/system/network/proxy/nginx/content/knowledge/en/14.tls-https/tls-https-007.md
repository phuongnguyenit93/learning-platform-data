# Certificate Renewal, Private Key Protection, and Reloading TLS/HTTPS Configuration in Nginx

## 1. From Working HTTPS Config to Safe HTTPS Operations

In the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy in front of backends, combining virtual hosts, locations, upstreams, load balancing, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting. Bringing a virtual host onto HTTPS by configuring **ssl_certificate** and **ssl_certificate_key** is only the first step. Long-term operations also require **renewing certificates before expiration**, **protecting private keys**, **loading new certificates into Nginx processes**, and **verifying clients actually see the new certificate**.

A website may work today yet be rejected by browsers next month because its certificate expired. It can also fail to start after renewal if the new certificate mismatches the private key, the CA chain omits an intermediate, or the Nginx user loses read permission on the key.

This lesson focuses on three closely linked tasks:

1. **Certificate renewal:** obtaining a new certificate with valid dates and accurate domain names.
2. **Private-key protection:** allowing only authorized processes to use the key; controlling generation, storage, backup, and key rotation.
3. **Configuration reload:** validating the cert/key pair before applying it, signaling Nginx to spawn new workers, and verifying live TLS handshakes.

### Introductory Scenario

Suppose Nginx serves:

~~~text
https://shop.example.test
    |
    v
Nginx :443 (TLS termination)
    |
    +---- HTTP to app-1:3000
    +---- HTTP to app-2:3000
~~~

The **example.test** names are purely illustrative, not public domains a CA issues real certs for. When deploying with a public CA, use domain names you own and that the CA accepts.

If the certificate on Nginx expires, client HTTPS connections fail TLS validation even though both backends remain healthy and Nginx load balancing is configured properly.

~~~mermaid
flowchart LR
    C["Browser / client"]
    N["Nginx :443<br/>certificate + private key"]
    A["Backend A"]
    B["Backend B"]
    C -->|"TLS handshake + HTTPS"| N
    N -->|"HTTP or upstream HTTPS"| A
    N -->|"HTTP or upstream HTTPS"| B
~~~

**Distinction:** the certificate Nginx presents to **clients** differs from the **HTTPS backend's** certificate if Nginx connects upstream over TLS. Renewing the client-facing certificate does not automatically update backend certificates, and vice versa.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **leaf certificate**, **intermediate chain**, **root CA**, and **private key**.
- Design an automated renewal workflow using ACME/Certbot or equivalent certificate tooling.
- Configure **fullchain.pem** and **privkey.pem** paths properly while preventing key exposure.
- Understand file permissions, symlinks, container environments, secret mounts, and key rotation triggers.
- Run **nginx -t** before **nginx -s reload** or reloading via a service manager.
- Understand graceful reloads, fallback when new configs fail, and how existing open connections behave.
- Verify **notBefore/notAfter**, SANs, fingerprints, chains, and the certificate **actively served via SNI**.
- Diagnose expired certs, mismatched keys, missing chains, permission denied errors, and cases where renewal succeeded yet Nginx still serves the old cert.

## 2. Components of a TLS Certificate Bundle

A typical TLS server certificate bundle consists of:

| Component | Example | Purpose |
| --- | --- | --- |
| **Leaf/server certificate** | cert.pem | Certificate binding a public key to domain names and validity dates. |
| **Intermediate certificate(s)** | chain.pem | Links the leaf to a CA trusted by the client. |
| **Full chain** | fullchain.pem | Usually leaf first followed by intermediate(s); used with `ssl_certificate`. |
| **Private key** | privkey.pem | Secret key matching the leaf's public key; proves key possession during TLS. |
| **Root CA** | CA in OS/browser trust store | Initial trust anchor; normally omitted from the chain sent by the server. |

Conceptual model:

~~~text
Root CA (already trusted by client)
   |
   v
Intermediate CA
   |
   v
Leaf certificate: DNS:shop.example.com
   |
   +---- public key (inside certificate)
   |
Matching private key (only on key-holding server/device)
~~~

**Certificates are not secrets:** leaf and intermediate certificates are sent to clients during the TLS handshake. **Private keys are secrets:** never send them to clients or place them in Git repositories, logs, emails, or HTTP responses.

### 2.1. Checking Domain Names and Validity Dates

Fields commonly verified inside a certificate:

- **Subject Alternative Name (SAN):** DNS/IP names protected by the certificate; modern browsers should not rely solely on Common Name.
- **notBefore / notAfter:** validity start and end timestamps.
- **Issuer:** issuing or intermediate CA.
- **Key algorithm/public key:** RSA/ECDSA or system-accepted algorithm.
- **Extended Key Usage / Key Usage:** appropriate for TLS server purpose.
- **Certificate chain:** builds a valid path to a client-trusted CA.

OpenSSL example:

~~~bash
# Reads only public certificate metadata.
openssl x509 -in fullchain.pem \
  -noout -subject -issuer -serial -dates \
  -ext subjectAltName
~~~

This command inspects **the first certificate** in the PEM file (usually the leaf); it does not check every intermediate or prove the live network endpoint serves that exact file.

### 2.2. A New Certificate Does Not Always Reuse the Old Key

A renewal may reuse the existing key or generate a **new key pair** depending on CA/ACME client settings and admin choices. Either yields a valid certificate if the key pair matches.

Never assume **certificate renewal = swap cert file only, keep old private key**. When an ACME client rotates keys, Nginx must reference **the matching new leaf/key pair**. That is why verifying key alignment before reloading is vital.

### 2.3. Expired Certificate vs. Compromised Private Key

- **Expiration:** requires issuing a currently valid certificate and loading it.
- **Compromised/suspected leaked private key:** requires **key rotation**, certificate reissuance, evaluating **revocation of the old certificate** per CA policy, investigation, updating all key consumers, and tightening access controls.

**Never handle a leaked key by merely renewing the certificate with the exact same compromised secret key.** Likewise, rolling back to a compromised cert/key pair is unsafe.

## 3. Referencing Certificates and Keys Properly in Nginx

A basic HTTPS virtual host:

~~~nginx
http {
    upstream shop_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name shop.example.com;

        ssl_certificate     /etc/letsencrypt/live/shop.example.com/fullchain.pem;
        ssl_certificate_key /etc/letsencrypt/live/shop.example.com/privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://shop_api;
        }
    }
}
~~~

Assume **shop.example.com** is a real managed domain and the files exist with proper read permissions. This illustrates TLS/reverse-proxy configuration without full production settings such as logging, auth, ACLs, or backend protection.

- **listen 443 ssl:** Nginx accepts TLS connections on port 443.
- **server_name:** selects the virtual host per Nginx rules, paired with TLS SNI when sent by clients.
- **ssl_certificate:** PEM file containing **leaf first, then intermediate chain**.
- **ssl_certificate_key:** PEM private key matching the leaf.
- **ssl_protocols:** restricts accepted TLS versions per clients and security policy; here TLS 1.2/1.3.

**Never embed private keys inside Markdown, `nginx.conf`, logged environment variables, or shared snippets**. Always reference a controlled key store.

### 3.1. `fullchain` Must Be Ordered Properly

For self-managed bundles:

~~~text
-----BEGIN CERTIFICATE-----
(leaf certificate for shop.example.com)
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
(intermediate CA 1)
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
(intermediate CA 2, if any)
-----END CERTIFICATE-----
~~~

The leaf must come first. Putting an intermediate first causes Nginx to report **key values mismatch**, as it tries matching the private key against the wrong certificate.

In standard Certbot/Let's Encrypt setups, reference **fullchain.pem** directly. Avoid concatenating CAs arbitrarily, duplicating chains, or adding unnecessary roots.

### 3.2. SNI and Multiple Virtual Hosts

Nginx can serve multiple domains on a single **:443** listener using TLS **Server Name Indication (SNI)**. If a client's requested name matches no config or the client omits SNI, Nginx falls back to the default server's certificate during the handshake.

Therefore, **a passing `nginx -t` does not guarantee every hostname gets the right certificate**. Verify each hostname and node individually, especially after adding SANs or splitting a shared certificate into independent ones.

### 3.3. TLS to the Backend Is a Separate Layer

~~~nginx
location /secure-api/ {
    proxy_pass https://internal-api.example.com:8443;
    proxy_ssl_server_name on;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
~~~

Client-facing HTTPS on Nginx **does not encrypt** the Nginx → backend hop automatically. When backends use HTTPS, upstream certificate verification relies on dedicated **`proxy_ssl_...`** directives. When a backend rotates its cert or CA, update/verify TLS naming/SNI and the trust store on this hop.

## 4. Certificate Lifecycle: Issuance, Renewal, Deployment, Observation

A healthy operational loop looks like:

~~~mermaid
flowchart TD
    A["Register domain / ownership"] --> B["Prove domain control"]
    B --> C["CA issues new cert"]
    C --> D["Store cert + key securely"]
    D --> E["Verify chain, SAN, key"]
    E --> F{"nginx -t passes?"}
    F -->|No| G["Keep serving existing config<br/>fix and retry"]
    G --> E
    F -->|Yes| H["Controlled Nginx reload"]
    H --> I["Verify TLS on live endpoint"]
    I --> J["Monitor expiry & alert"]
    J --> B
~~~

A **renewal** is simply another pass through this cycle—never manually editing an expiration date inside a PEM file. Validity is CA-signed and enforced by clients via cryptographic signatures and clocks.

### 4.1. What Must Be Monitored?

- Which certificate is active for **each hostname/SNI**?
- Which tool manages each cert/key pair?
- How many days of validity remain per CA policy?
- Is the renewal scheduler running, and has it failed recently?
- Do network/DNS rules permit ACME challenges?
- Was the new certificate merely issued at the CA, or written to disk?
- Did Nginx reload the exact running configuration?
- Does the external endpoint actually return the new serial/fingerprint/expiry?
- Across multiple proxies/pods, did every instance update?

Never hardcode an assumption that **all public certificates last 90 days**. Lifetimes vary across CAs and eras; base monitoring on actual **notAfter** and ACME client renewal thresholds.

### 4.2. Clear Ownership of Responsibilities

| Activity | Typical Owner |
| --- | --- |
| Requesting certificate | ACME client, Certbot, cert-manager, internal CA system |
| Proving domain ownership | ACME HTTP-01/DNS-01/TLS-ALPN-01 or CA-provided method |
| Securing secret keys | Permissioned filesystem, secrets manager, KMS/HSM, or equivalent |
| Detecting new certificates | ACME client, deploy hook, event watcher, or pipeline |
| Config validation | **`nginx -t`** and related checks |
| Applying new cert/key | **`reload`** or platform rollout mechanism |
| External network check | **`openssl s_client`**, curl, synthetic monitoring |
| Failure/expiry alerts | Monitoring/alerting independent of renewal runs |

**Never dump every step into an unchecked script**, especially one holding private-key read access and production service control.

## 5. Automated Renewal via ACME: Understanding Domain Validation

ACME lets clients prove domain control to a supporting CA and obtain certificates. Certbot is one popular ACME client; others include lego, acme.sh, cert-manager, or managed cloud services.

### 5.1. HTTP-01

With HTTP-01, the CA fetches a challenge token at:

~~~text
http://shop.example.com/.well-known/acme-challenge/<token>
~~~

The real domain must resolve to the right endpoint, and the CA must reach **HTTP port 80** per challenge rules. Port 80 cannot be swapped arbitrarily just because Nginx serves HTTPS on 443.

Illustrative webroot config:

~~~nginx
server {
    listen 80;
    server_name shop.example.com;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}
~~~

If the ACME client writes tokens to:

~~~text
/var/www/acme/.well-known/acme-challenge/<token>
~~~

then with **`root /var/www/acme`**, Nginx serves the token at the expected HTTP path. Read permissions and mounts must allow Nginx access while the ACME client has write access.

**Disabling HTTPS redirects is unnecessary** once the challenge location is properly isolated. Still verify redirect policies and live routing, since external proxies/CDNs can alter how the CA reaches the token.

### 5.2. DNS-01

With DNS-01, the client publishes a TXT record at:

~~~text
_acme-challenge.shop.example.com
~~~

The CA queries TXT to validate domain management. This fits **wildcard** certificates or hosts unable to serve HTTP-01 on port 80.

Notes:

- Wildcards like **`*.example.com`** typically require DNS-01.
- Requires DNS API write access or reliable TXT automation.
- DNS incurs propagation delays and may involve multiple authoritative nameservers.
- DNS API tokens/credentials are **high-impact secrets if leaked**.
- Scope tokens to minimal zones and permissions; never store tokens in repos/logs.

**A wildcard certificate does not automatically cover the apex domain in every SAN configuration.** If both **`example.com`** and **`*.example.com`** are required, request both explicitly per CA support.

### 5.3. HTTP-01 and DNS-01 Do Not Replace TLS Verification

An ACME challenge proves domain control only at issuance time. Afterward, Nginx must still present the right certificate chain, use the matching private key, and answer handshakes with SANs matching client-requested hostnames.

### 5.4. Must Nginx Be Stopped for Renewal?

Not necessarily. With **webroot**, the ACME client writes challenge files served by the running Nginx, avoiding downtime. Some **standalone** plugins bind ports 80/443 themselves and require coordination with running services.

**Stopping Nginx for renewals is a poor default for high-availability systems.** Pick a challenge method suited to your architecture and test it beforehand.

## 6. Certbot: Certificate Inventory, Renewal Testing, and Deploy Hooks

This lesson uses Certbot as a concrete example; not every environment installs Certbot or uses its exact directory layout.

### 6.1. Inspecting Certbot-Managed Certificates

~~~bash
# List certificate lineages and expirations per Certbot.
sudo certbot certificates

# Inspect details of the cert at the path Nginx references.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -subject -issuer -serial -dates \
  -ext subjectAltName
~~~

**`/etc/letsencrypt/live/shop.example.com/`** is only a typical path; lineage names can differ from the primary domain (e.g., numeric suffixes). Check **`certbot certificates`** output for the exact path rather than guessing.

A certificate lineage is Certbot's tracking unit for a certificate across renewals, typically containing cert, chain, fullchain, private key, and renewal config.

### 6.2. Testing Renewal Without Issuing Production Certs

~~~bash
sudo certbot renew --dry-run
~~~

Normally **`--dry-run`** uses a staging/test CA to simulate renewal and validate challenges; it **does not overwrite production certificates with staging certs**. This makes it useful after DNS/webroot/network changes.

Important caveats:

- Dry run **does not prove an automated scheduler is enabled**.
- A passing dry run does not guarantee the production CA will issue under all future conditions.
- Certbot plugins may temporarily alter/reload config while executing challenges.
- Per Certbot docs, **`deploy-hook` does not run during `--dry-run` by default**; it executes only if explicitly enabled in test mode with suitable certs.
- Staging certificates are untrusted by public browsers; never deploy them to production.

### 6.3. Renewing Only When Due

~~~bash
sudo certbot renew
~~~

Normally, **`renew`** renews only lineages nearing expiration per Certbot policy. Thus it can run safely on a periodic schedule without issuing fresh certificates on every invocation.

**Never abuse force-renewal flags** for manual checks: CAs enforce rate limits and repeated reissuance creates operational risk. Before altering production renewal settings, use the reconfigure/dry-run procedures documented for your Certbot version.

### 6.4. When to Use a Deploy Hook?

A **deploy hook** runs a command/script **only after a certificate actually renews successfully**. This is the proper place to validate and reload Nginx.

Illustrative example:

~~~bash
sudo certbot renew \
  --deploy-hook '/usr/sbin/nginx -t && /usr/sbin/nginx -s reload'
~~~

Verify the **`/usr/sbin/nginx`** path on your host. The command ensures **`nginx -s reload`** runs only if **`nginx -t`** passes. On **systemd** hosts, you may use **`systemctl reload nginx`** after confirming the exact service/binary.

**Warning:** do not add this hook if your Certbot plugin or orchestrator **already reloads Nginx**; avoid multiple tools editing/reloading configs concurrently. Define one reload owner per host/pod.

### 6.5. Clear Deploy Hook Script

An illustrative script stored outside repositories in an admin-controlled directory:

~~~bash
#!/bin/sh
set -eu

# Use the binary/config matching production Nginx.
NGINX_BIN=/usr/sbin/nginx

"$NGINX_BIN" -t
"$NGINX_BIN" -s reload
~~~

Mark it executable and protect it against unauthorized edits. Since Certbot often runs as root, hooks run with high privilege; keep the script strictly scoped without exposing private keys or trusting external input.

To alert on reload failures, add safe logging/alerting in your scheduler. **Do not assume a zero exit code from the renewal run means every hook succeeded:** check hook logs separately, as Certbot hook failures do not always fail the entire renewal command in every scenario.

### 6.6. Schedulers: systemd Timers, Cron, or Platform Solutions

~~~bash
# On packaged installs using systemd timers:
systemctl list-timers --all | grep -i certbot

# Check timer config and status if present:
systemctl status certbot.timer
~~~

Absence of **`certbot.timer`** does not mean auto-renewal is disabled: the host might use snap, cron, another timer, a container job, a Kubernetes CronJob, or a managed cert service.

Conversely, an active timer **does not prove certificates actually renewed and Nginx loaded them**. Maintain external certificate-expiry monitoring and alert on renew/deploy failures.

## 7. Protecting Private Keys: File Permissions, Users, and Trust Zones

A TLS private key is a **security-critical secret**. Anyone possessing the matching key can impersonate the server under certain conditions regardless of how cleanly Nginx runs.

### 7.1. Principle of Least Privilege

- Only accounts or processes explicitly tasked with using it should read the private key.
- Typically the **Nginx master process** opens/reads keys when loading configuration; unprivileged workers do not normally need direct file read permission in standard setups.
- Never grant read access to **everyone** or place keys inside web roots.
- Never bake keys into public images, Git, unencrypted backups, or uncontrolled shared folders.
- Verify permissions on **parent directories**, symlink targets, container volumes, and MAC policies (SELinux/AppArmor).
- Rotate and revoke access immediately once staff or workloads no longer need the key.

Linux inspection examples:

~~~bash
# Lists metadata only; never prints key contents.
sudo ls -l /etc/letsencrypt/live/shop.example.com/

# Inspect parent directories and symlink targets along the path.
sudo namei -l /etc/letsencrypt/live/shop.example.com/privkey.pem

# Inspect permissions and ownership without reading the secret.
sudo stat /etc/letsencrypt/live/shop.example.com/privkey.pem
~~~

**Never blindly run `chmod`/`chown` on `/etc/letsencrypt/live`.** Files inside `live` are normally **symlinks** into `archive` managed by Certbot. Altering permissions without understanding that layout can break renewal or Nginx read access.

### 7.2. Typical Permissions for Self-Managed Keys

When managing a PEM key in a custom path on Linux:

~~~bash
# Example applies only to a key you own in a test directory.
sudo chown root:root /etc/nginx/private/shop.key
sudo chmod 600 /etc/nginx/private/shop.key

# Inspect the file and parent directories.
sudo ls -l /etc/nginx/private/shop.key
sudo namei -l /etc/nginx/private/shop.key
~~~

**`600`** gives owner read/write, with zero access for group or others. This works only if the Nginx master runs with sufficient privilege to read the file. For fully **non-root** Nginx containers, configure mounts/ownership/groups/ACLs appropriately rather than forcing `root:root` and breaking startup.

Never fix **permission denied** with **`chmod 777`** or by moving the key into a public folder. Grant minimal access to the right process via secrets management, ACLs, or dedicated groups.

### 7.3. Key Storage Locations and Lifecycle

| Environment | Measures to Consider |
| --- | --- |
| VM / bare metal | Dedicated directory, strict ownership, encrypted backups, permission audits, restricted SSH. |
| Container image | Never bake private keys into images; mount secrets or inject securely at runtime. |
| Kubernetes | Secret volumes/CSI/secrets manager, RBAC, cluster encryption at rest, namespace isolation; restrict exec/debug access to pods holding keys. |
| HSM/KMS | Verify access policies and Nginx/OpenSSL integration; do not assume all builds support direct integration. |
| CI/CD | Never print keys in public logs/artifacts or sensitive env vars; use secret stores and restrict deployment rights. |

**Kubernetes Secrets are not automatically encrypted securely at every layer.** Base64 encoding in manifests is not encryption; enforce RBAC, encryption at rest, secure backups, log hygiene, and pod secret-mount restrictions.

### 7.4. Passphrase-Protected Keys and Automated Loading

PEM keys can be encrypted with a passphrase. Nginx supports supplying passphrases, such as via **`ssl_password_file`**. However, that passphrase file itself becomes **a secret requiring protection**.

For automated restarts/reloads, avoid designs requiring manual interactive passphrase entry when unattended. Pick protection matching your threat model and operational model instead of stripping passphrases while neglecting host/file security.

### 7.5. When Should Keys Be Rotated?

Cases to consider:

- Key compromised or unexplained access detected.
- Suspected compromise of backups holding the key.
- Security policy requires periodic rotation or vendor change.
- Migrating to new algorithms or key sizes.
- Changing storage environment or key ownership identity.

Track **which key corresponds to which certificate** so you never deploy a new cert alongside an old lineage's key.

## 8. Verifying Certificate and Key Match Before Reload

Two PEM files can both be valid PEM syntax yet **fail to match**. When Nginx loads a leaf certificate mismatched with its private key, validation or startup fails.

### 8.1. Comparing Public Keys From Both Sources

Without printing the private key, extract the **public key** from the leaf and from the private key, convert to DER, and compute SHA-256 digests:

~~~bash
# Public key digest extracted from certificate:
openssl x509 -in /etc/nginx/tls/shop-fullchain.pem \
  -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256

# Public key digest derived from private key:
sudo openssl pkey -in /etc/nginx/private/shop.key \
  -pubout -outform DER |
  openssl dgst -sha256
~~~

If the algorithm/key pair matches, both public key digests will be identical. Print only **public key digests**, never raw private key contents.

This approach works across modern key types via **`openssl pkey`** and is cleaner than RSA-only modulus checks. Still pair it with **`nginx -t`**, since key matching does not verify chain/SAN/permissions.

### 8.2. Checking Dates, SANs, and Key Integrity

~~~bash
openssl x509 -in /etc/nginx/tls/shop-fullchain.pem \
  -noout -dates -subject -issuer -serial -ext subjectAltName

sudo openssl pkey -in /etc/nginx/private/shop.key -check -noout
~~~

**`openssl pkey -check`** checks internal key consistency per OpenSSL; it does not prove the key was never copied. Run only on trusted hosts and keep command history/output free of secrets.

### 8.3. Checking Remaining Validity Against a Threshold

~~~bash
# Exit code 0 if leaf remains valid after 7 days (604800 seconds).
openssl x509 \
  -in /etc/nginx/tls/shop-fullchain.pem \
  -checkend 604800 -noout
~~~

**7 days** is illustrative. Production alerts typically need earlier thresholds matched to certificate lifetimes, renewal cycles, change windows, and incident response time.

### 8.4. Checking the Chain

Merely seeing multiple **`BEGIN CERTIFICATE`** blocks does not ensure a valid chain. Verify:

- Leaf appears first, intermediates in proper order.
- Leaf carries SANs matching the hostname.
- Intermediate CA certs have not expired or switched to an untrusted chain.
- The live endpoint actually serves the complete chain to clients.
- Clients have the trusted root CA; for private CAs, distribute trust stores over secure channels.

**Never use `--insecure`/`-k` as proof TLS is configured properly.** It skips critical checks and masks broken chains or hostnames.

## 9. Reloading Nginx: `nginx -t` First, Reload Second

After certificates and keys change on disk, running Nginx processes **do not always auto-detect and adopt new files**. With typical static certificate paths, a **reload** is needed so new workers load the updated cert/key.

Standard sequence:

~~~bash
# 1. Check syntax, cert/key paths, and file readability.
sudo nginx -t

# 2. Reload only if validation succeeds.
sudo nginx -s reload
~~~

Or via your system service manager:

~~~bash
sudo nginx -t && sudo systemctl reload nginx
~~~

**Use one consistent control path** matching the running service. If Nginx launched with custom **`-c`** or **`-p`**, run checks against the exact config/prefix of the live master. Hosts with multiple Nginx binaries can pass `nginx -t` on config A while production runs config B.

### 9.1. What Does `nginx -t` Actually Check?

**`nginx -t`** validates syntax and attempts to open referenced files. It catches:

- Missing **`ssl_certificate`** or **`ssl_certificate_key`** files.
- Insufficient key read permissions for the testing process.
- Corrupted PEMs or mismatched key/certificate pairs.
- Wrong directive contexts or TLS settings unsupported by the Nginx build.

However, **`nginx -t` does not prove Internet clients receive the new certificate**. Nor does it validate DNS/CDNs/load balancers, SNI names, or diverse client trust stores.

### 9.2. Reload vs. Restart

~~~mermaid
sequenceDiagram
    participant O as Operator / deploy hook
    participant M as Nginx master
    participant W1 as Old-generation worker
    participant W2 as New-generation worker
    participant C as Client
    O->>M: nginx -s reload (HUP)
    M->>M: Read and try applying new config
    alt Config valid
        M->>W2: Spawn new workers + new TLS config
        M->>W1: Request graceful shutdown
        C->>W2: New connection, new TLS handshake
        W1-->>C: Finish existing connections if possible
    else New config fails to apply
        M-->>O: Log errors
        Note over M,W1: Keep existing config/workers
    end
~~~

Under standard Nginx reload behavior, master parses and attempts to apply the new config. If invalid, master keeps the existing config instead of replacing live workers with broken ones. If valid, new workers adopt the new config while old workers stop accepting new connections and finish active ones gracefully.

**Do not treat reloads as zero-risk:** runtime application bugs can still happen, load balancers may hit another node, and long-lived connections linger on old workers.

### 9.3. Reload Is Not the Log-Rotation Signal

Key signals serve distinct roles:

| Action | Role |
| --- | --- |
| **`nginx -t`** | Validates config without telling master to reload. |
| **`nginx -s reload`** | Instructs master to reload config, spawn new workers, and gracefully shut down old workers. |
| **`nginx -s quit`** | Graceful Nginx shutdown; not a reload. |
| **`nginx -s stop`** | Fast shutdown; never use to "apply a new certificate." |
| **`nginx -s reopen`** | Reopens log files; does not reload certificates. |

In high-availability setups, never stop Nginx completely just to load a new certificate when **reload** suffices.

### 9.4. Existing Connections and TLS Sessions

After a reload, **already-established TLS connections** can remain served by old workers until finished. Long-lived WebSocket/SSE streams or requests do not vanish instantly, nor do they "re-handshake with the new certificate" mid-connection.

To verify the new certificate, open **a fresh TLS connection** with your test tool rather than inspecting an existing persistent connection. TLS session resumption and intermediate proxies can also confuse tests unless forcing a fresh handshake as needed.

## 10. Verifying the Actively Served Certificate, Not Just Disk Files

Maintain three independent verification layers:

1. **On disk:** new certificate file shows expected serial, SANs, and `notAfter`.
2. **In loaded config:** Nginx points to the right paths and reload succeeded.
3. **On the network endpoint:** a fresh handshake to the live hostname/IP/port returns the right certificate.

### 10.1. Direct Check With OpenSSL and SNI

~~~bash
# Inspect leaf certificate actively served by the endpoint.
# Replace domain with a real hostname you own.
printf '' |
  openssl s_client \
    -connect shop.example.com:443 \
    -servername shop.example.com 2>/dev/null |
  openssl x509 -noout -subject -issuer -serial -dates \
    -ext subjectAltName
~~~

**`-servername`** sets SNI. Omitting it on a multi-vhost listener can return the **default server's** certificate, misleading you into thinking your hostname config failed.

To view the full chain:

~~~bash
# View chain sent by server and OpenSSL verification details.
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -showcerts
~~~

The second command may wait for stdin depending on your shell/tool; exit as required by the tool. Check **verify return code** and the CA chain, keeping in mind the test host's trust store may differ from browsers or client environments.

### 10.2. Checking From an HTTP Client's Perspective

~~~bash
curl -Iv https://shop.example.com/
~~~

Never use **`-k`** to hide hostname/CA errors in real TLS verification checks. If clients rely on an internal CA, pass a trusted anchor explicitly or configure the trust store appropriately.

If public DNS still points to an old proxy while you want to test a new IP directly, tell curl to map hostname to IP for that command:

~~~bash
# 203.0.113.10 is an example IP.
curl -Iv \
  --resolve shop.example.com:443:203.0.113.10 \
  https://shop.example.com/
~~~

This keeps **`shop.example.com`** for certificate/SNI verification while connecting to the specified IP. Test only against endpoints you administer and reachable IPs.

### 10.3. Comparing Serial/Fingerprint Between Disk and Endpoint

~~~bash
# Serial and validity of leaf stored on disk.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -serial -dates

# SHA-256 fingerprint of leaf on disk.
sudo openssl x509 \
  -in /etc/letsencrypt/live/shop.example.com/fullchain.pem \
  -noout -fingerprint -sha256
~~~

Then fetch serial/fingerprint from the live endpoint via **`openssl s_client`** with SNI. If the file changed yet the endpoint still presents the old leaf, check reload status, exact process/container, certificate path, default server, CDN/load balancers, and un-updated replicas.

## 11. Safe Certificate Rollout: Staging, Validation, Rollback

A manual or pipeline replacement flow:

1. **Receive new certificate bundle** from CA/ACME client and verify exact SANs, chain, and private key.
2. **Store key securely** on the target host, restrict permissions, and check ownership/symlinks.
3. **Verify cert/key** share the same public key, are valid in time, and match SANs.
4. **Update Nginx paths/files** atomically to avoid half-deployed cert/key pairs.
5. **Run `nginx -t`** against the exact binary/config; abort deployment on failure.
6. **Reload safely**; inspect master error logs and new workers.
7. **Test fresh TLS handshakes** per SNI/instance and verify serial/expiry.
8. **Monitor TLS/5xx errors** post-update, including long-lived connections and legacy clients if applicable.
9. **Keep valid fallback backups** per backup/rotation policy; never keep old keys indefinitely or outside trusted boundaries.
10. If failures occur, **roll back** within security policy and certificate validity constraints, then re-verify.

### 11.1. Why Swapping Two Separate Files Is Risky

If a deploy overwrites **cert.pem** before updating **key.pem**, a reload happening between writes loads a mismatched pair and fails. Swapping files in place while a process reads them can also yield inconsistent reads.

Common pattern:

~~~text
versions/
  v1/cert.pem
  v1/key.pem
  v2/cert.pem
  v2/key.pem

current -> versions/v2
~~~

The cert/key pair is staged and verified **inside a versioned directory** before activating the new version. Use deployment-platform atomic switches or carefully managed symlinks/renames, then run **`nginx -t`** and reload. Verify paths, symlink targets, permissions, and filesystem semantics; never write multi-process file-swapping scripts without guarding against race conditions.

**Certbot already manages versions and `live`/`archive` symlinks**. When using Certbot, let the tool manage those symlinks rather than manually overwriting or deleting files inside the lineage.

### 11.2. Limits of Rollback

Rolling back to an older certificate **is appropriate only when**:

- The old certificate remains unexpired with accurate SANs.
- The old private key was not compromised/revoked per policy.
- Deployment state permits reverting without dropping unrelated critical fixes.
- You do not accidentally revert to weak TLS settings or an untrusted CA chain.

If the replacement was triggered by **private key compromise**, rolling back to that key **is never a safe recovery**. Fix the replacement certificate's deployment issue or reissue with a fresh safe key.

### 11.3. Renewal Across Multi-Instance Nginx Clusters

~~~text
           Client
              |
           Load balancer
             /      \
        Nginx A      Nginx B
       cert serial1  cert serial2
~~~

A deploy hook running on Nginx A **does not automatically update** secrets or workers on Nginx B. If only A reloads, clients receive two different certificates depending on routing.

For Kubernetes/containers:

- Distribute certificate secrets to **the exact path Nginx reads**.
- Understand volume/secret propagation mechanics; **updated files do not auto-reload Nginx**.
- Trigger rollouts/reloads/reconciliation via the proper controller.
- Check every pod/instance, not just one request through the load balancer.
- Use rolling updates and graceful draining to avoid breaking long-lived connections.

## 12. Hands-On Lab: Creating and Rotating Self-Signed Certificates in a Lab

This lab uses **self-signed** certificates to observe Nginx loading new cert/key pairs. It **does not replace ACME or publicly trusted CAs**. Perform only on a test machine and local listeners.

### 12.1. Prerequisites

Assumptions:

- Nginx and OpenSSL are installed on a Linux lab system.
- The learner is authorized to edit lab Nginx and create files in **`/etc/nginx/tls-lab/`**.
- Port **8443** is free.
- OpenSSL supports **`-addext`** in **`openssl req`**.
- No production application uses the lab paths or listener.

Do not run these commands inside the documentation workspace; they are solely for learners setting up their own isolated lab.

### 12.2. Create Cert/Key Pair #1

~~~bash
# Create lab directory with restricted permissions.
sudo install -d -m 0700 /etc/nginx/tls-lab

# Self-signed certificate for localhost only, 7-day validity.
sudo openssl req -x509 -newkey rsa:2048 -nodes \
  -days 7 \
  -keyout /etc/nginx/tls-lab/lab-v1.key \
  -out /etc/nginx/tls-lab/lab-v1.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost'

sudo chmod 600 /etc/nginx/tls-lab/lab-v1.key
~~~

In the lab, **`-nodes`** generates a private key without a passphrase so Nginx starts unattended. That is acceptable only when file permissions are strictly locked down in a test environment; it is not advice to drop key protections in production.

### 12.3. Lab Nginx Config

~~~nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8443 ssl;
        server_name localhost;

        ssl_certificate     /etc/nginx/tls-lab/lab-v1.crt;
        ssl_certificate_key /etc/nginx/tls-lab/lab-v1.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location = /health {
            default_type text/plain;
            return 200 "tls-lab-ok\n";
        }
    }
}
~~~

The listener binds solely to loopback, minimizing accidental exposure. A **`0700` root-owned directory** is readable by Nginx master when master runs with matching privilege. On non-root Nginx, adjust permissions rather than opening directory access indiscriminately.

### 12.4. Initial Validation and Load

~~~bash
sudo nginx -t
sudo nginx -s reload

# Inspect certificate currently served via SNI.
printf '' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername localhost 2>/dev/null |
  openssl x509 -noout -serial -dates -subject
~~~

Save the **serial** of v1 and verify Nginx returns **`tls-lab-ok`** when the client explicitly trusts it:

~~~bash
curl --cacert /etc/nginx/tls-lab/lab-v1.crt \
  -i https://localhost:8443/health
~~~

Trusting a self-signed cert via **`--cacert`** is suitable only in a controlled lab. Never push lab certificates as general trust anchors onto real user machines.

### 12.5. Create Certificate v2

~~~bash
sudo openssl req -x509 -newkey rsa:2048 -nodes \
  -days 7 \
  -keyout /etc/nginx/tls-lab/lab-v2.key \
  -out /etc/nginx/tls-lab/lab-v2.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost'

sudo chmod 600 /etc/nginx/tls-lab/lab-v2.key

# Compare serials of v1 and v2.
sudo openssl x509 -in /etc/nginx/tls-lab/lab-v1.crt -noout -serial
sudo openssl x509 -in /etc/nginx/tls-lab/lab-v2.crt -noout -serial
~~~

Now update **both matching directives simultaneously in the lab config file**:

~~~nginx
ssl_certificate     /etc/nginx/tls-lab/lab-v2.crt;
ssl_certificate_key /etc/nginx/tls-lab/lab-v2.key;
~~~

Then:

~~~bash
sudo nginx -t
sudo nginx -s reload

printf '' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername localhost 2>/dev/null |
  openssl x509 -noout -serial -dates -subject

curl --cacert /etc/nginx/tls-lab/lab-v2.crt \
  -i https://localhost:8443/health
~~~

**Expected outcome:** a new handshake receives v2's serial; Nginx still returns **`tls-lab-ok`**. Do not infer "real CA renewal" occurred here: we simply practiced **swapping cert/key and reloading**.

### 12.6. Simulating a Cert/Key Mismatch Error

In your **isolated lab**, configure:

~~~nginx
# Intentionally mismatched for testing:
ssl_certificate     /etc/nginx/tls-lab/lab-v2.crt;
ssl_certificate_key /etc/nginx/tls-lab/lab-v1.key;
~~~

Run:

~~~bash
sudo nginx -t
~~~

Expect **`nginx -t` to fail** because v2's public key mismatches v1's private key. **Never reload if validation fails**. Restore both directives to the valid v2 pair, re-run **`nginx -t`**, and only then reload if needed.

This lab proves pre-reload validation serves as an effective guardrail against broken deployments.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| **`Certificate expired`** in browser | Served certificate passed `notAfter` | Compare disk file vs. live **`openssl s_client`**; check scheduler/renew |
| Disk file valid, website sends old cert | Reload missed/failed, wrong Nginx instance, container, or SNI | Check master error log, paths, hostname, cert serial via SNI |
| **`key values mismatch`** on `nginx -t` | Leaf mismatches private key, or chain ordered backwards | Compare public key digests, leaf-first fullchain, redeploy matched pair |
| **`Permission denied`** opening key | Nginx master lacks permission or MAC/volume blocks access | Check master user, symlink target, parent dirs, SELinux/AppArmor |
| **`No such file or directory`** | Wrong path, broken symlink, mount not ready | Check path Nginx uses, symlink target, pod/container, and rotation steps |
| Client reports **`unable to get local issuer certificate`** | Missing intermediate or client distrusts private CA | Check fullchain and client trust store |
| **`Hostname mismatch`** | SAN does not cover requested hostname | Check SAN, SNI, `server_name`, and domain list requested from CA |
| SSL handshake returns another site's cert | Nginx hit default server or client omitted/sent wrong SNI | Run **`openssl s_client -servername`**; inspect default server |
| HTTP-01 challenge returns 404 | Wrong webroot/alias/`try_files`, or CA hit another proxy | Check port-80 URL, document root, firewall/CDN |
| HTTP-01 challenge times out | DNS A/AAAA wrong, port 80 blocked | Check DNS, network ingress, vhost, and load balancer |
| DNS-01 validation fails | Wrong TXT, slow propagation, expired DNS API token | Query authoritative DNS, inspect ACME logs and token permissions |
| Certbot reports renew OK, new cert unused | Deploy hook skipped/failed, or another replica didn't reload | Check hook, scheduler logs, `nginx -t`, serial on each endpoint |
| Dry-run passed yet deploy hook never ran | Deploy hooks do not run by default during dry-run | Review Certbot docs and run dedicated hook check |
| Reload succeeded yet some clients see old cert | Multi-node/CDN, persistent connections, other SNI, or DNS split | Check serial per IP/SNI/pod and observe fresh handshakes |
| HTTPS client connects, backend returns 502 | Client TLS good, upstream HTTP/HTTPS broken | Check **`proxy_pass`**, **`proxy_ssl_...`**, DNS, and upstream error log |
| New CA cert fails only on older browsers | Differing client chain/root trust stores | Review CA policy and actual target clients |

### 13.1. Step-by-Step Fault Isolation

1. **Which hostname and IP is the client hitting?** Record SNI, port, CDN/load balancer.
2. **Which leaf does the endpoint send?** Run **`openssl s_client`** with SNI; record serial/`notAfter`/SAN.
3. **Which leaf/key sit on the Nginx host?** Verify active **`ssl_certificate`** and **`ssl_certificate_key`** paths.
4. **Do the new cert and key match?** Compare public key digests; check leaf-first chain order.
5. **Does `nginx -t` pass on the exact running binary/config?** If not, fix errors before reloading.
6. **Did the master actually process the reload?** Read the error log and check workers/configs.
7. **Across multiple instances, did every node update and reload?** Probe endpoints by individual IP/pod.
8. **If renewal failed, which challenge failed?** Inspect webroot/DNS/API tokens, firewalls, and TTLs.
9. **After fixing, do fresh connections get the right cert?** Re-verify hostname, chain, and expiry.
10. **Is this a security incident or purely operational?** If a key leaked, run the dedicated revoke/rotate procedure.

## 14. Monitoring, Alerting, and Renewal Drills

Checking expiry only when users complain is far too late. Monitor continuously:

### 14.1. External Endpoint Monitoring

Verify **the live certificate clients actually see**, not just files inside `live`:

- Remaining `notAfter` per hostname and per edge/region.
- Certificate serial/fingerprint immediately after deployment.
- Hostname/SAN matching and chain verification.
- TLS handshake error rate.
- 5xx rate, connection resets, and latency after reloads.
- Reachability of ACME HTTP/DNS challenges before renewal windows.

Configure multi-tier expiry alerts (e.g., weeks ahead plus an urgent threshold) tailored to actual certificate lifetimes, SLAs, and change lead times.

### 14.2. Renewal Process Monitoring

Beyond endpoint probes, track:

- Did the scheduler run recently?
- How many lineages are due for renewal and how many failed?
- Did deploy hooks log errors or non-zero exit codes?
- Did Nginx reload cleanly after the hook?
- Does the filesystem certificate serial differ from the live network serial?
- Were any pods/VMs skipped during rollout?

Monitor **both the process** and **the final network result**, because a healthy scheduler alone never guarantees clients receive a valid certificate.

### 14.3. Controlled Incident Drills

In lab/staging, rehearse failures:

1. Mock a nearly expired certificate to verify alerting triggers.
2. Restrict private key permissions improperly to confirm `nginx -t` catches it.
3. Mismatch leaf and key to verify deployment scripts refuse to reload.
4. Misroute the ACME challenge directory to confirm `renew --dry-run` catches it.
5. Leave one Nginx replica un-reloaded to verify distributed monitoring spots serial drift.
6. Keep a long-lived WebSocket open during reload to observe graceful worker draining.

**Never intentionally break production certificates or stop live Nginx** to prove failure modes. The goal is validating preventive guardrails and recovery.

## 15. Pre- and Post-Renewal Checklists

### Before Renewal

- Identify CA, ACME client, and owner of the certificate lineage.
- Confirm SANs/hostnames to protect and who controls DNS updates.
- Check scheduler/renewal logs and HTTP-01/DNS-01 challenge permissions.
- Verify private key location and Nginx permissions/mounts.
- Ensure you can run **`nginx -t`**, reload, and observe the live endpoint.
- Identify all instances/pods requiring coordinated updates and a safe rollback plan.

### After Obtaining the New Certificate

- Verify leaf, SANs, `notBefore`/`notAfter`, chain, and key match.
- Verify private key owner/mode, symlinks, and mounts.
- Run **`nginx -t`** using the exact config of the live serving process.
- Perform a controlled reload and inspect error logs.
- Open a fresh TLS connection with **SNI** to the real hostname/IP and compare serial/fingerprint/expiry.
- Confirm all instances/regions and critical endpoints serve the new certificate.
- Watch handshake errors, HTTP 5xx, and persistent connections post-change.
- Ensure monitoring reflects the new cert so a manual deploy doesn't hide broken automation.

This is a process checklist, not a substitute for your organization's dedicated security runbooks.

## 16. Practice Exercises

### Exercise 1. Draw the Renewal Flow

Sketch the chain **ACME client → CA → save certificate → verify key/chain → `nginx -t` → reload → check endpoint**. Note which steps can be automated, where alerts are needed, and why you must never reload before verifying the certificate.

### Exercise 2. Distinguish Fullchain and Private Key

Given three files—**`leaf.pem`**, **`intermediate.pem`**, and **`private.key`**—explain which may be public and which must be protected. Write **`ssl_certificate`** and **`ssl_certificate_key`** using a properly ordered fullchain. What happens if the intermediate is placed first?

### Exercise 3. Expiration Checks

A certificate has `notAfter` on **Dec 20**, and today's system clock is **Dec 10**. Choose a reasonable warning threshold and describe how to use **`openssl x509 -checkend`**. Explain why checking the file on disk is insufficient behind multiple proxies.

### Exercise 4. Private Key Permission Error

Non-root Nginx inside a container mounts a secret key readable only by root. **`nginx -t`** fails with permission denied. Propose ownership, group/ACL, or secret-mount settings adhering to least privilege instead of **`chmod 777`**.

### Exercise 5. Dry-Run and Deploy Hooks

A system runs Certbot auto-renewal. An operator runs **`certbot renew --dry-run`** successfully yet observes no Nginx reload. Is that necessarily a bug? Distinguish live-renewal deploy hooks from dry-run mode, and propose a separate test for **`nginx -t` → reload → serial check** without issuing production certificates repeatedly.

### Exercise 6. Multiple Nginx Instances

A cluster runs Nginx A and B behind a load balancer. A serves the new certificate serial while B still serves the old serial. Propose how to verify each IP via SNI, possible causes, and a rollout strategy preventing inconsistent states.

### Exercise 7. Key Compromise Incident

A service's private key appeared inside an unintentionally accessible CI artifact. Why is simply renewing the certificate with the same private key insufficient? Describe the incident lifecycle: scoping exposure, restricting access, generating a new key, reissuing the certificate, evaluating revocation, deploying, monitoring, and purging leaked key copies.

### Exercise 8. `nginx -t` Passes Yet Users Still See the Old Cert

List at least six possibilities: master didn't process reload, Nginx uses a different config, testing wrong hostname/SNI, sitting behind a CDN, un-updated pod, IPv6 endpoint differing from IPv4, long-lived connection, or default virtual host certificate. Explain an efficient diagnostic order.

### Self-Check Questions

1. Why may public certificates be sent to clients while private keys must never be?
2. In what order must leaf and intermediate certificates appear inside `fullchain`?
3. How does SAN differ from Common Name in verifying hostnames?
4. Must certificate renewal always reuse the old private key?
5. Which port does HTTP-01 typically require? Is DNS-01 suitable for wildcards?
6. What does **`certbot renew --dry-run`** verify, and what does it not guarantee?
7. Should a deploy hook run only on successful renewal or on every scheduler tick?
8. Why must you never grant `777` permissions to a private key?
9. Does **`nginx -t`** guarantee all Internet clients receive the new certificate?
10. How does reload differ from restart and reopen logs?
11. How are old workers and long-lived connections handled during a graceful reload?
12. Why must you pass **`-servername`** when testing an Nginx host with multiple TLS virtual hosts?
13. How can you compare public keys of leaf and private key without printing the secret key?
14. After a private key leak, is rolling back to the old key safe?
15. How can multiple pods serve two different serials despite a new certificate existing on disk?
16. Which metrics should trigger alerts besides certificate expiration dates?

## 17. Key Takeaways

- **Certificate renewal** is a complete operational cycle: request new cert, verify SAN/chain/key, deploy safely, reload, and verify live over the network.
- **`ssl_certificate`** must point to the leaf plus proper intermediate chain; **`ssl_certificate_key`** points to the matching private key protected with least privilege.
- **`certbot renew`** automates renewal; a **deploy hook** fits testing/reloading after successful renewal. Dry-run skips deploy hooks by default.
- **Nginx does not automatically adopt new certificates merely because disk files changed.** With static cert files, reload and verify a fresh TLS handshake.
- **`nginx -t` first, reload second** is fundamental; normal reloads spawn new workers and gracefully drain old ones, avoiding uncontrolled stops/restarts.
- **Passing `nginx -t` never replaces external TLS endpoint checks**: verify SNI, SAN, serial, `notAfter`, CA chain, and every Nginx instance/edge.
- **Private key compromise** requires key rotation, revocation evaluation, and security investigation—never simply renewing with the same key.
- **Monitoring must cover both the scheduler and the live certificate clients observe**, alerting on upcoming expiry, renew/deploy failures, and cross-node drift.

### Official References

- Nginx — *Configuring HTTPS servers*: https://nginx.org/en/docs/http/configuring_https_servers.html
- Nginx — *ngx_http_ssl_module*: https://nginx.org/en/docs/http/ngx_http_ssl_module.html
- Nginx — *Controlling nginx (reload/HUP)*: https://nginx.org/en/docs/control.html
- Certbot — *User Guide, renew, hooks, dry-run*: https://eff-certbot.readthedocs.io/en/stable/using.html
- Let's Encrypt — *Challenge types*: https://letsencrypt.org/docs/challenge-types/

Certificate and CA documentation evolves over time. When deploying for real, verify behavior against your active tools/binaries and CA policies rather than copying sample domains, paths, or permissions verbatim into production.
