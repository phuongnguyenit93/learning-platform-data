# Managing Certificates, Private Keys, and Secrets Outside the Image

In the **NETWORK_PROXY_NGINX** module, Nginx often terminates TLS at the edge layer or initiates TLS connections to backends. To keep those connections secure, Nginx needs digital certificates, appropriate certificate chains, and corresponding private keys. A container image can be reused across multiple environments, whereas certificates, private keys, API credentials, and other secrets vary by environment and operational lifecycle.

The core principle is **package software and non-secret configuration inside the image; provision secrets through a controlled runtime channel**. Do not put private keys, passwords, tokens, sensitive `.env` files, or credentials into Dockerfiles, build arguments, source repositories, or image layers. If a secret was ever copied into a layer, deleting the file in a later layer does not remove the old data from image history.

Nginx must be able to read certificates and private keys when loading configuration. Therefore, deployments must clearly specify who provisions secrets, where secrets appear in the container/host, which processes have read permissions, how files are updated, how Nginx is reloaded, and how to roll back if a new certificate is invalid. Read-only mounts reduce accidental overwrite risks, but do not replace access control, encryption at rest, auditing, and rotation.

This lesson focuses on **managing certificates, private keys, and secrets outside the image**, covering TLS certificate chains, file permissions, runtime mounts, Docker secrets, Kubernetes Secrets, secret managers, automated renewal, graceful reloads, pre/post-deployment checks, and troubleshooting. The content ties directly to Nginx web server/reverse proxy operations, TLS/HTTPS, upstream TLS, container images, and deployment pipelines.

After this lesson, you will be able to:

- Distinguish between a certificate, certificate chain, public key, and private key.
- Identify which certificates belong on Nginx and which must be trusted when connecting upstream.
- Explain why secrets must not be placed in images, build args, or source control.
- Provision certificates/keys via bind mounts, Docker secrets, Kubernetes Secrets, or external secret managers.
- Configure owner, group, mode, and read-only mounts appropriate for the Nginx process user.
- Handle symlinks, file rotation, and volume updates while Nginx is running.
- Verify certificate chains, SANs, expiry, and certificate-to-private-key matching.
- Rotate certificates and private keys without disrupting active connections.
- Use graceful reloads and configuration checks before switching to a new certificate.
- Automate certificate renewal with ACME/deploy hooks in an observable and rollback-capable way.
- Protect upstream secrets, API credentials, and other runtime secrets.
- Build a container-oriented lab with secret mounts, Nginx TLS, and a rotate/reload workflow.

## 1. Certificates, Certificate Chains, and Private Keys

### 1.1. Certificate

A TLS certificate is an X.509 digital certificate containing a public key, subject/SAN identity, issuer, validity period, and CA signature. For public HTTPS, certificates are typically signed by a CA and clients verify the chain back to a trust anchor they trust.

A certificate is not a secret. It contains a public key and is sent to clients during the TLS handshake. However, certificates must be protected against unauthorized replacement because an attacker could cause connection errors or inject an untrusted certificate into the service.

### 1.2. Private Key

A private key is confidential data used in TLS cryptographic operations. Depending on the algorithm and TLS version, it signs handshake messages or performs corresponding cryptographic operations. Private keys are never sent to clients.

If a private key is exposed, an attacker may impersonate the service under certain conditions until the certificate/key is revoked or expires. Treat private key exposure as a security incident: isolate, rotate/reissue the certificate, revoke as needed, and investigate blast radius.

### 1.3. Certificate Chain

A full chain file typically contains the leaf/server certificate first, followed by intermediate certificates needed for clients to build a trust path to a root CA. The root CA is normally already in the client's trust store and generally does not need to be sent in the chain.

In Nginx:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /run/secrets/tls_fullchain.pem;
    ssl_certificate_key /run/secrets/tls_privkey.pem;
}
```

Filenames are examples. Ensure the configured certificate file contains the right host leaf certificate and required intermediate chain. Missing intermediates can cause some clients to fail chain validation even though browsers or other devices still connect via caching/AIA behavior.

### 1.4. Certificate and Private Key Must Form a Pair

The public key inside the certificate must match the private key loaded by Nginx. Mismatched keys cause Nginx to fail during config validation or startup/reload.

Do not rely solely on filenames. Check public key fingerprints or modulus by key type and use appropriate tools to verify the certificate/key pair.

### 1.5. SAN and Hostname

Modern clients inspect Subject Alternative Names (SANs) to match hostnames. Ensure the certificate contains DNS SANs matching the virtual host. A standalone Common Name should not be relied upon as a guaranteed substitute for SAN.

When serving multiple domains, use a certificate with matching SANs or split server blocks/certificates as required. Do not use wildcards broader than necessary.

### 1.6. TLS for Clients vs. TLS to Upstreams

There are two separate trust boundaries:

1. **Client → Nginx:** Nginx presents the server certificate/key to clients.
2. **Nginx → HTTPS upstream:** Nginx verifies the backend's certificate against an appropriate CA trust store and sends SNI if needed.

Nginx's server certificate does not automatically secure upstream connections. When proxying to HTTPS backends, enable upstream certificate verification and configure a trusted CA:

```nginx
location /api/ {
    proxy_pass https://api_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
    proxy_ssl_verify_depth 3;
}
```

A public CA file is not a private key, yet it must still be controlled to prevent unauthorized trust anchor substitution. If an upstream requires mutual TLS, Nginx may need its own client certificate and private key via `proxy_ssl_certificate`/`proxy_ssl_certificate_key`; provision those files outside the image just like server keys.

## 2. Why Must Secrets Stay Outside the Image?

### 2.1. Images Are Reused Across Environments

A single Nginx image may run in development, staging, and production. If a private key is copied into the image, the same secret spreads across every environment, registry, build cache, and developer workstation.

Separating secrets from images allows you to:

- Use the same image digest across multiple environments.
- Provision separate certificates per hostname/environment.
- Rotate keys without rebuilding images.
- Revoke secret access per workload.
- Audit which identities or workloads read secrets.
- Limit the blast radius when a key is compromised.

### 2.2. A Dockerfile Is Not a Secret Manager

Do not do this:

```dockerfile
FROM nginx:stable
COPY tls/private.key /etc/nginx/tls/private.key
COPY tls/fullchain.pem /etc/nginx/tls/fullchain.pem
```

The file persists in an image layer and can be downloaded from the registry by any principal with image pull permissions. Deleting the file in a subsequent layer does not purge the data from the earlier layer.

Also avoid:

```dockerfile
FROM nginx:stable
ARG TLS_PRIVATE_KEY
ENV API_TOKEN=secret-value
RUN printf '%s' "$TLS_PRIVATE_KEY" > /etc/nginx/tls/private.key
```

Build args, environment variables, build logs, caches, and metadata can leak secrets. Do not use them as a channel for transferring private keys.

### 2.3. Secrets Are Not Regular Configuration

Nginx settings such as `server_name`, `proxy_pass`, or timeouts can live in images or deployment configs if they contain no secrets. Private keys, passwords, tokens, database credentials, and API secrets must be managed with dedicated permissions.

A public CA certificate file may reside in an image if aligned with your trust management process; private keys never should. Even for non-secret files, changing a CA trust bundle is a security-sensitive change requiring review.

### 2.4. Do Not Commit Secrets to Repositories

Never commit PEM/DER private keys, keystores containing private keys and passwords, API tokens, bearer tokens, upstream passwords, database credentials, ACME account private keys, or `.env` files with sensitive values.

Use secret scanning, pre-commit checks, and CI policies to block secrets from entering repositories. If a secret was committed, removing it from the working tree is insufficient; you must rotate/revoke it because it may persist in Git history, forks, caches, or artifacts.

## 3. Runtime Secret Provisioning Models

There are multiple ways to deliver certificates and keys into containers/processes. Choose based on your platform, threat model, and operational workflow.

### 3.1. Bind Mount from Host

The host stores certificates/keys in a protected directory; the container mounts them at runtime paths:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - /srv/nginx-secrets/site/fullchain.pem:/run/secrets/tls_fullchain.pem:ro
      - /srv/nginx-secrets/site/privkey.pem:/run/secrets/tls_privkey.pem:ro
```

Benefits include simplicity and clarity. Risks include improper host permissions, unencrypted backups, files readable by other users, and mounting secrets into the wrong container.

Host paths must be pre-created with proper ownership/mode. Never store keys inside project directories that could be committed or cloud-synced.

### 3.2. Read-Only Mounts

Read-only mounts reduce the chance that a container process overwrites keys:

```yaml
volumes:
  - /srv/nginx-secrets/site:/run/secrets:ro
```

Read-only does not stop a process from reading the secret. Restrict who can access the Docker daemon, host filesystem, and `container exec`. Anyone with administrative control over the host or Docker daemon can generally read mounted secrets.

### 3.3. Docker Secrets

Docker Swarm supports Docker secrets for sensitive data. Secrets are granted to a service and appear inside containers typically under `/run/secrets/<secret_name>`. Swarm handles distribution and management.

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "443:443"
    secrets:
      - tls_fullchain
      - tls_privkey
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro

secrets:
  tls_fullchain:
    external: true
  tls_privkey:
    external: true
```

Nginx can reference:

```nginx
ssl_certificate /run/secrets/tls_fullchain;
ssl_certificate_key /run/secrets/tls_privkey;
```

Docker secrets are built to deliver sensitive data to services, yet you must still govern who can create, attach, read, and rotate secrets. Do not confuse Docker Swarm secrets with arbitrary file mounts named `secret`.

### 3.4. Docker Compose Secrets

Compose can declare secrets from files or supported sources:

```yaml
services:
  nginx:
    image: nginx:stable
    secrets:
      - tls_fullchain
      - tls_privkey

secrets:
  tls_fullchain:
    file: ./runtime-secrets/fullchain.pem
  tls_privkey:
    file: ./runtime-secrets/privkey.pem
```

In standard Compose environments, file secrets may simply be bind-mounted from the host into the container. This does not automatically provide the same encryption/distribution semantics as Docker Swarm secrets. Protect the source files on the host, Docker daemon access, and backups.

Never commit the `runtime-secrets` directory to repositories. Use files outside the workspace, strict permissions, and ignore rules as defense in depth; ignore rules do not replace a secret manager.

### 3.5. Kubernetes Secret

A Kubernetes Secret can be mounted into a Pod as a volume:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-edge
spec:
  containers:
    - name: nginx
      image: nginx:stable
      ports:
        - containerPort: 443
      volumeMounts:
        - name: tls
          mountPath: /run/secrets/tls
          readOnly: true
  volumes:
    - name: tls
      secret:
        secretName: nginx-tls
        defaultMode: 0400
```

Secret objects store Base64-encoded values in manifests/API representations; Base64 **is not encryption**. Protect the Kubernetes API with RBAC, enable encryption at rest for Secrets in the cluster datastore, restrict node access, and avoid printing manifests containing secrets in CI logs.

Nginx can point to:

```nginx
ssl_certificate /run/secrets/tls/tls.crt;
ssl_certificate_key /run/secrets/tls/tls.key;
```

### 3.6. Kubernetes Volume Updates and subPath

Kubernetes can update Secret volume contents using projected volumes, though updates are not necessarily instantaneous. If a single file is mounted using `subPath`, the container typically does not receive subsequent Secret updates the way directory volume mounts do.

Nor does Nginx reload automatically simply because mounted file contents change. You need a controller/reloader or deploy hook watching changes and running validation + graceful reload. Verify behavior on your actual Kubernetes version and volume type.

### 3.7. External Secret Managers

Secret management systems can provision secrets to workloads via agents, CSI drivers, operators, or APIs authenticated with workload identity. Example architecture:

```mermaid
flowchart LR
    SM[Secret manager / PKI] -->|Issue or rotate certificate and key| A[Runtime agent or CSI]
    A -->|Read-only files| V[Secret volume]
    I[Immutable Nginx image] --> P[Nginx Pod or container]
    V --> P
    P -->|TLS certificate| C[Client]
```

Advantages:

- Centralized access control and auditing.
- Policy-driven rotation.
- Workload identity instead of static credentials.
- Ability to issue short-lived certificates.
- Less manual file distribution.

You must handle availability, caching, renewal failures, permissions, API rate limits, and behavior when the secret manager is unavailable. Do not make Nginx depend on calling the secret manager during every TLS handshake; normally an agent/controller delivers files ahead of time and Nginx reads them at startup/reload.

## 4. File Permissions and the Nginx Process User

### 4.1. Who Reads the Private Key?

Nginx typically runs a master process and worker processes. When loading configuration, the master process opens certificates/keys and prepares resources for workers. In containers running non-root, processes may lack read permissions if ownership/group/mode are misconfigured.

Never assume the Nginx user is identical across all images/packages. Inspect the Docker image, entrypoint, `user` directive, process UID/GID, and container launch settings.

### 4.2. Least-Privilege Permissions

Example on a Linux host:

```bash
chown root:nginx /srv/nginx-secrets/site/privkey.pem
chmod 0640 /srv/nginx-secrets/site/privkey.pem

chown root:nginx /srv/nginx-secrets/site/fullchain.pem
chmod 0644 /srv/nginx-secrets/site/fullchain.pem
```

The group name `nginx` is an example; substitute the group actually used by the config-loading process. If master runs as `root` and only workers run as `nginx`, evaluate host/container-specific policies. Never loosen a private key to `0644` just to fix permission errors.

If Nginx runs entirely non-root, the key's owner/group must grant that UID/GID read access. Parent directories also require execute/traverse permissions.

### 4.3. Read-Only Filesystem

Containers can run with a read-only root filesystem, mounting only required writable directories:

- `/var/cache/nginx` if caching is enabled.
- `/var/run` or PID paths if needed.
- `/var/log/nginx` if logging to files.
- Explicitly configured temporary directories.

Secret mounts should be read-only. Never give Nginx processes permission to modify certificates/keys or write into secret volumes.

### 4.4. Umask and Newly Created Files

When an agent or renewal hook writes new files, control `umask`, owner, group, and mode. A newly created key file might get overly broad permissions or a different owner than the old file. Verify permissions after every rotation, not just at initial setup.

### 4.5. SELinux and AppArmor

On hosts with SELinux/AppArmor, valid Unix modes do not guarantee a process can read a file. Mount paths need appropriate policies/labels. Never disable mandatory access control globally just to fix key-read errors; identify denials in audit logs and adjust minimal policies.

## 5. Verifying Certificates and Private Keys

Validate new files before reloading Nginx. Do not wait until clients report TLS handshake failures.

### 5.1. Inspect Certificate Details

```bash
openssl x509 -in fullchain.pem -noout \
  -subject -issuer -serial -dates -ext subjectAltName
```

Check subject/SAN, issuer, `notBefore`/`notAfter`, serial number, and algorithm/key size against policy.

### 5.2. Verify the Certificate Chain

```bash
openssl verify -CAfile trusted-ca.pem \
  -untrusted intermediates.pem server.crt
```

How CA/intermediates are provided depends on file layout. Supply a properly formatted fullchain to Nginx and verify with real clients or SSL checks in staging.

### 5.3. Match Certificate Against Private Key

For RSA, compare modulus hashes:

```bash
openssl x509 -in server.crt -noout -modulus | openssl sha256
openssl rsa -in privkey.pem -noout -modulus | openssl sha256
```

The two hashes must match. For EC or other key types, compare extracted public keys:

```bash
openssl x509 -in server.crt -pubkey -noout > cert-pubkey.pem
openssl pkey -in privkey.pem -pubout > key-pubkey.pem
diff cert-pubkey.pem key-pubkey.pem
```

Never print private keys to terminals, tickets, or logs. These commands output only public keys or hashes.

### 5.4. Check Private Key Readability

```bash
openssl pkey -in privkey.pem -noout -check
```

If a key is encrypted with a passphrase, Nginx needs a passphrase-supply mechanism supported by its version/build and operational process. Do not put passphrases in images or exposed command lines. For automated deployments, consider unencrypted private key files strictly protected by a secret manager, host security, and permissions; this choice requires a clear threat model.

### 5.5. Validate Nginx Configuration

```bash
nginx -t
```

This verifies syntax and attempts to open referenced files. Run with the exact binary, config, and prefix of the target instance. If `nginx -t` fails, do not reload.

### 5.6. Verify TLS After Reload

```bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null
```

Verify the leaf certificate, chain, SAN, expiry, and verification result. In production, also use real clients/browsers or synthetic monitoring across the actual network path.

## 6. Rotating Certificates and Private Keys

Certificates expire. Maintain a renewal/rotation workflow well before expiration rather than waiting for an outage.

### 6.1. Rotation Is More Than Overwriting Files

A single rotation involves:

1. Issuing a new certificate/key from the CA or PKI.
2. Verifying hostname, chain, expiry, and key pair.
3. Placing files into the secret store or runtime volume.
4. Ensuring proper owner/mode and mount paths.
5. Validating Nginx configuration with the new files.
6. Graceful reload.
7. Verifying the live served certificate.
8. Monitoring TLS errors and keeping a rollback path.

### 6.2. Atomic File Replacement

Do not overwrite active key files in a way that lets a reading process see a half-written file. Write new files on the same filesystem, set permissions, `fsync` if required by procedure, and perform an atomic rename/symlink switch following a tested workflow.

Conceptual example:

```bash
install -o root -g nginx -m 0640 new-privkey.pem \
  /srv/nginx-secrets/site/privkey.pem.next

install -o root -g root -m 0644 new-fullchain.pem \
  /srv/nginx-secrets/site/fullchain.pem.next

mv /srv/nginx-secrets/site/privkey.pem.next \
   /srv/nginx-secrets/site/privkey.pem
mv /srv/nginx-secrets/site/fullchain.pem.next \
   /srv/nginx-secrets/site/fullchain.pem
```

This is a simplified example. If the certificate and key are replaced separately, there is a brief window where the two files do not match. Placing each generation in its own directory and atomically switching a single symlink/directory pointer before reloading is safer. Verify Nginx opens the right target after switching.

### 6.3. Symlinks in ACME Clients

Some ACME clients store real files in an `archive` directory and maintain stable symlinks in a `live` directory. If a container mounts only the symlink file without mounting the symlink's target, Nginx may encounter a broken link.

Mount the full required directory tree or copy verified artifacts to a runtime secret volume. Never mount just the symlink while omitting the target.

### 6.4. Graceful Reload

After updating secret files:

```bash
nginx -t && nginx -s reload
```

Reload instructs the master process to read the new config and certificate/key files, spawn new workers, and allow old workers to finish in-flight requests. If the new configuration is invalid, Nginx typically keeps the old configuration and continues serving; still check exit codes and error logs to confirm.

In containers, you can send `HUP` to PID 1 if the Nginx master is PID 1:

```bash
docker kill --signal=HUP nginx-edge
```

Use the correct container/service and signal for your runtime. Never send signals to the wrong process or instance.

### 6.5. Reload Does Not Prove Clients Receive the New Certificate

After reloading, test the endpoint externally. Inspecting files inside the container only verifies the filesystem; it does not prove Nginx loaded the new files or that upstream load balancers/CDNs updated.

Use `openssl s_client`, `curl`, or synthetic checks to verify the live serial, SAN, issuer, and `notAfter`.

### 6.6. Rollback

Retain the previous generation in the secret manager or a restricted-access directory. If the new certificate has the wrong SAN/chain or reload fails:

1. Switch pointers/files back to the known-good generation.
2. Run `nginx -t`.
3. Gracefully reload.
4. Verify the old certificate is being served.
5. Record the root cause and fix the faulty generation outside production.

Do not delete the old private key until the new rollout stabilizes and retention/incident-response policies permit.

## 7. Automated Renewal with ACME

ACME automates issuing and renewing certificates, such as with Let's Encrypt. Automation must cover delivering new certificates to Nginx and reloading, not just running the renew command.

### 7.1. HTTP-01 and DNS-01

- **HTTP-01:** The CA validates a challenge over HTTP on the domain. Nginx needs the appropriate challenge route and public reachability.
- **DNS-01:** The CA checks a DNS TXT record. Useful for wildcard certificates or environments without public port 80, though DNS API credentials must be tightly protected.

Do not place DNS provider API tokens in images or source repositories. Use least-privilege credentials and a secret manager/agent.

### 7.2. Renewal Timers

ACME clients usually run a timer/cron job checking and renewing certificates once they hit an appropriate threshold. Verify the timer actually runs, renewal logs, expiry alerts, and CA reachability.

### 7.3. Deploy Hooks

After successful renewal, a deploy hook can:

- Validate the new certificate/key.
- Place artifacts into the secret volume.
- Set owner/mode.
- Run `nginx -t`.
- Gracefully reload.
- Verify the endpoint serves the new certificate.
- Send an alert if any step fails.

Do not reload if renewal fails or new files are incomplete. Hooks must run with minimal required privileges and never print private keys to stdout/stderr.

### 7.4. Containers Do Not Include Certbot Automatically

The Nginx official image does not issue or renew certificates on its own. You can run a separate ACME client/agent on the host or in a separate workload, then mount the secret volume into Nginx. Separating renewal responsibility from TLS serving keeps the Nginx image simpler.

### 7.5. Expiry Alerts

Monitor the expiration date of certificates actually served at endpoints, not just files inside secret stores. Alert early enough before expiry to handle CA outages, DNS failures, challenge errors, or deploy hook failures.

## 8. Managing Secrets Beyond TLS Keys

### 8.1. Upstream Basic Authentication

If an upstream requires credentials, avoid hardcoding them in images or public config repositories. Some directives like `proxy_set_header` can read variables; inject secrets via files/env/agents suited to your deployment mechanism.

Do not log upstream `Authorization` headers in access logs or debug outputs. Prefer per-service credentials with least privilege.

### 8.2. API Tokens and mTLS Client Keys

If Nginx calls a service requiring an API token or mTLS, provision dedicated tokens/keys for the Nginx workload. Do not reuse the public-facing server certificate's private key for client authentication when policies require distinct identities.

### 8.3. Environment Variables

Environment variables are convenient, yet can appear in process metadata, crash dumps, diagnostics, or tooling. Do not treat `ENV` as a secret manager. If an image entrypoint needs variables to generate config, avoid rendering secrets into world-readable files and avoid dumping environment variables during debugging.

### 8.4. Secret File Permissions

A secret file should only be readable by the process/UID/GID that requires it. Avoid mounting an entire secret store into every container. Separate secrets by workload and environment; revoke access when a workload no longer needs it.

### 8.5. Never Log Secrets

Never record private keys, passphrases, bearer tokens, passwords, or entire environments in access logs, error logs, shell history, CI outputs, or monitoring events. Log safe metadata such as secret version, certificate serial, expiry, and rotation outcome.

## 9. TLS Termination and Upstream Trust

### 9.1. TLS Termination at Nginx

In a common architecture, clients establish HTTPS to Nginx; Nginx decrypts requests and proxies internal HTTP to backends. This is TLS termination. Evaluate whether the internal network is trustworthy; if not, use TLS/mTLS to upstreams.

### 9.2. TLS to Upstreams

When an upstream uses HTTPS, enable verification:

```nginx
location /internal-api/ {
    proxy_pass https://internal_api;

    proxy_ssl_server_name on;
    proxy_ssl_name internal-api.service.local;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify_depth 3;
}
```

Do not disable `proxy_ssl_verify` in production just to bypass certificate errors. Check SAN, issuer, CA trust, SNI, and upstream hostnames.

### 9.3. mTLS to Upstreams

If a backend requires client certificates:

```nginx
location /secure-api/ {
    proxy_pass https://secure_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name secure-backend.service.local;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

    proxy_ssl_certificate /run/secrets/backend-client.crt;
    proxy_ssl_certificate_key /run/secrets/backend-client.key;
}
```

Mount client certificates and private keys from a secret store. This key needs its own permissions and lifecycle. The backend must verify the client certificate chain/identity and enforce authorization accordingly.

### 9.4. Trust Bundles Are Security-Sensitive Configuration

A CA bundle contains public certificates, not private keys. Nevertheless, adding a trusted CA expands the set of servers Nginx accepts. Manage CA bundles through reviews, versioning, and controlled rollouts.

## 10. Sample Docker Deployment

The following example assumes certificates and private keys are provisioned on the host outside the build context/image. The Nginx image contains only the binary and non-secret configuration.

### 10.1. Runtime Directory Structure on Host

```text
/srv/nginx-edge/
  compose.yaml
  nginx/
    nginx.conf
  runtime-secrets/
    fullchain.pem
    privkey.pem
```

Place `runtime-secrets` outside the repository and restrict host permissions.

### 10.2. Compose File

```yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-edge
    ports:
      - "443:443"
    restart: unless-stopped
    read_only: true
    tmpfs:
      - /var/cache/nginx
      - /var/run
      - /tmp
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - /srv/nginx-edge/runtime-secrets/fullchain.pem:/run/secrets/tls_fullchain.pem:ro
      - /srv/nginx-edge/runtime-secrets/privkey.pem:/run/secrets/tls_privkey.pem:ro
```

In this example, the Nginx image and config contain no private keys. Check which paths the entrypoint/image needs to write when `read_only` is enabled; some image entrypoint scripts require writable temp paths. Adjust `tmpfs` and PID/cache paths per image/version.

### 10.3. Nginx Config

```nginx
events {}

http {
    upstream app_backend {
        server app:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /run/secrets/tls_fullchain.pem;
        ssl_certificate_key /run/secrets/tls_privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }
}
```

This example illustrates only secret paths and TLS termination. Production requires HTTP-to-HTTPS redirects, release-appropriate cipher/session policies, health/observability, security headers, and network policies matching your architecture.

### 10.4. Verify Secrets Inside the Container

```bash
docker compose exec nginx \
  sh -c 'test -r /run/secrets/tls_fullchain.pem && test -r /run/secrets/tls_privkey.pem'
```

Never `cat` private keys to the terminal. Inspect owner/mode inside the container with `stat` and confirm the Nginx master has read permissions.

### 10.5. Do Not Rebuild When Rotating Certificates

When certificates change, update the runtime secret volume using a verified process, run config validation inside the exact container, and send a reload to Nginx. You do not need to build a new image just for certificate renewal.

## 11. Sample Kubernetes Deployment

### 11.1. Creating a Secret from Certificate/Key

A `kubernetes.io/tls` Secret normally has keys `tls.crt` and `tls.key`. In production, manage Secrets via a certificate controller, external secrets operator, or protected process. Never commit literal private keys into Git-stored manifests.

### 11.2. Mounting into a Pod

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: https
              containerPort: 443
          volumeMounts:
            - name: tls
              mountPath: /run/secrets/tls
              readOnly: true
      volumes:
        - name: tls
          secret:
            secretName: nginx-edge-tls
            defaultMode: 0400
```

Nginx config points to `/run/secrets/tls/tls.crt` and `/run/secrets/tls/tls.key`. Check actual UID/GID; `defaultMode: 0400` can prevent non-root processes from reading if owner UID does not match.

### 11.3. Secret Encryption and RBAC

Base64 encoding does not protect confidentiality. Enable encryption at rest for Kubernetes Secrets in the datastore, restrict RBAC so only required service accounts/operators can read Secrets, limit list/watch permissions, restrict node access and Pod exec permissions, avoid printing Secret YAML or decoded values in CI logs, and audit read/create/update/delete operations.

### 11.4. Rotation and Rollout

When a Secret object changes, volume projections update after a delay. Nginx does not reload on its own. Use a reloader controller or automation that signals a reload once volume updates are confirmed.

If using `subPath`, Secret updates may not propagate into the mount. Use directory-based projected volume mounts when live updates are needed, then validate and reload.

With multiple replicas, roll out Pod by Pod or perform controlled reloads, verifying the certificate on each endpoint/pod before concluding rotation.

## 12. Deployment and Rollback Workflow

Safe deployment requires a repeatable sequence.

### 12.1. Pre-Deployment

- Identify which hostnames the new certificate covers.
- Verify issuer, SAN, expiry, chain, and key pair.
- Confirm the secret manager/volume supplies the right generation.
- Confirm Nginx processes have read permission.
- Verify mount paths, symlink targets, and SELinux/AppArmor.
- Run `nginx -t` with the exact config path.
- Record the currently served serial/expiry.
- Prepare the previous generation for rollback.

### 12.2. Deployment

1. Provision the new certificate/key outside the image.
2. Place files into the secret volume via atomic update.
3. Verify owner/mode and certificate metadata.
4. Run `nginx -t`.
5. If PASS, gracefully reload.
6. Check error logs and process state.
7. Query the endpoint using the proper SNI.
8. Verify the new serial, SAN, chain, and expiry.
9. Monitor TLS handshake errors and upstream availability.

### 12.3. Rollback

If Nginx fails to load the new files or clients receive a broken chain:

1. Switch back to the previous generation.
2. Verify permissions and symlinks.
3. Run `nginx -t`.
4. Gracefully reload.
5. Verify the old certificate is being served.
6. Document the failure and fix the faulty generation outside production.

Do not delete the old private key until the new rollout is stable and retention allows.

### 12.4. Graceful Reload and Availability

Graceful reload spawns new workers with the new config/certificates while allowing old workers to finish in-flight requests. It normally avoids dropping all connections at once, yet does not eliminate every risk: listener/resource conflicts, broken config, invalid certificates, or missing permissions can still cause outages. Always verify after reloading.

## 13. Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Nginx reports cannot load certificate | Wrong path, missing mount, file permissions | `ls`/`stat`, mount, UID/GID, parent directory |
| Permission denied on private key | Owner/group/mode or SELinux/AppArmor | Process user, file mode, audit denial |
| Key values mismatch | Certificate and private key do not form a pair | Compare public key fingerprints |
| Certificate expired | Renewal timer/hook failed to run | `notAfter`, ACME logs, alerts |
| Client reports incomplete chain | Missing intermediate certificate | Check fullchain order, verify chain |
| Hostname mismatch | SAN missing hostname | `openssl x509 -ext subjectAltName` |
| Nginx still serves old cert | Not reloaded or wrong instance reloaded | Master PID, config path, endpoint serial |
| Reload failed | Invalid config/key or unreadable file | `nginx -t`, error log |
| Container does not see new secret | Bind mount/`subPath`/symlink update issue | Inspect mount type and target |
| Certbot renew succeeded but endpoint stale | Deploy hook failed to copy/reload | Hook logs, secret volume, reload |
| Broken symlink inside container | Only symlink mounted without archive target | Mount full tree or copy artifacts |
| Kubernetes Secret updated but Nginx stale | Volume update delay or not reloaded | Projected volume, reloader, nginx reload |
| Non-root container cannot read key | UID/GID mismatch with file mode | `securityContext`, `fsGroup`, file ownership |
| Upstream TLS verify failed | Wrong CA/SAN/SNI | `proxy_ssl_name`, trusted CA, backend cert |
| API token leaked in image | Secret copied or passed as build arg | Image history/registry scan; rotate secret |
| Secret leaked in CI output | Printed env/file or shell tracing | CI logs, disable tracing, rotate |
| Disk full from logs/renewals | Unmanaged logs/cache/artifacts | Disk metrics, retention, cleanup |
| New certificate breaks clients | SAN/chain/algorithm compatibility | Test across client matrix and roll back |

### 13.1. Verify the Live Served Certificate

```bash
openssl s_client -connect 127.0.0.1:443 \
  -servername app.example.test -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -subject -issuer -serial -dates
```

Run from an environment that can reach the endpoint and supply the proper SNI. Behind multi-node load balancers, check every node or endpoint.

### 13.2. Verify Nginx Runtime

```bash
nginx -t
nginx -T
nginx -s reload
```

Do not run `nginx -T` in public log streams because output may reveal internal configuration. Configuration should not contain literal secrets, yet may still expose topology, hostnames, or paths.

### 13.3. Never Fix by Opening Key Permissions

On permission denied errors, inspect process UID/GID, mount owner, group, mode, and mandatory access controls. Never `chmod 0644` a private key or disable SELinux just to make a reload succeed.

## 14. Lab: Nginx TLS with Certificate Mounted Outside the Image

This lab generates a self-signed certificate for a test hostname, mounts the certificate/key from host to container, and tests TLS. Then it rotates to a new certificate generation, reloads Nginx, and confirms the serial changes.

**Requirements:** Linux host with Docker Engine/Compose plugin, OpenSSL, and curl. The lab uses self-signed certificates, so clients must specify CA/certificate trust or skip verification for lab testing. Uses port 18443 on loopback. All files live under `/tmp/nginx-secret-lab`; never use production secrets.

### 14.1. Create Directories

```bash
mkdir -p /tmp/nginx-secret-lab/secrets
mkdir -p /tmp/nginx-secret-lab/nginx
```

### 14.2. Generate the First Self-Signed Certificate

```bash
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout /tmp/nginx-secret-lab/secrets/privkey.pem \
  -out /tmp/nginx-secret-lab/secrets/fullchain.pem \
  -days 2 \
  -subj "/CN=nginx-secret-lab.local" \
  -addext "subjectAltName=DNS:nginx-secret-lab.local"
```

This unencrypted key is strictly for the local lab. In production, private keys must be issued by PKI/ACME and stored in a secret manager/runtime volume.

### 14.3. Set Permissions

```bash
chmod 0700 /tmp/nginx-secret-lab/secrets
chmod 0600 /tmp/nginx-secret-lab/secrets/privkey.pem
chmod 0644 /tmp/nginx-secret-lab/secrets/fullchain.pem
```

If the Docker daemon must read files from the host, ensure the daemon/runtime has read access per host policy. Do not expose private keys to all users.

### 14.4. Create Nginx Config

Save `/tmp/nginx-secret-lab/nginx/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log /dev/stderr notice;

events {
    worker_connections 256;
}

http {
    access_log /dev/stdout;

    server {
        listen 8443 ssl;
        server_name nginx-secret-lab.local;

        ssl_certificate /run/secrets/fullchain.pem;
        ssl_certificate_key /run/secrets/privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location / {
            default_type text/plain;
            return 200 "TLS secret mount is working\n";
        }
    }
}
```

### 14.5. Create Compose File

Save `/tmp/nginx-secret-lab/compose.yaml`:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "127.0.0.1:18443:8443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./secrets/fullchain.pem:/run/secrets/fullchain.pem:ro
      - ./secrets/privkey.pem:/run/secrets/privkey.pem:ro
```

Certificate/key files are mounted from the host directory into the container. Neither the Compose file nor the image contains private key bytes.

### 14.6. Validate and Start

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml config
docker compose -f /tmp/nginx-secret-lab/compose.yaml up -d
```

If the Nginx container fails to start, inspect logs:

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml logs nginx
```

Permission errors may depend on the container's UID/GID and Docker Desktop/host filesystem behavior. Adjust permissions per lab environment without loosening keys wider than needed.

### 14.7. Test HTTPS

```bash
curl -k --resolve nginx-secret-lab.local:18443:127.0.0.1 \
  https://nginx-secret-lab.local:18443/
```

The `-k` flag skips certificate verification solely for this self-signed lab. In production, never use `-k`; supply the proper CA trust and verify hostnames.

### 14.8. Record Current Serial

```bash
openssl x509 \
  -in /tmp/nginx-secret-lab/secrets/fullchain.pem \
  -noout -serial -dates -subject
```

Compare the file's serial against the certificate served by the endpoint using `openssl s_client`.

### 14.9. Generate New Certificate Generation

Generate a new pair in a temporary directory:

```bash
mkdir -p /tmp/nginx-secret-lab/next

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout /tmp/nginx-secret-lab/next/privkey.pem \
  -out /tmp/nginx-secret-lab/next/fullchain.pem \
  -days 2 \
  -subj "/CN=nginx-secret-lab.local" \
  -addext "subjectAltName=DNS:nginx-secret-lab.local"
```

Verify the certificate/key pair before swapping:

```bash
openssl x509 -in /tmp/nginx-secret-lab/next/fullchain.pem \
  -pubkey -noout > /tmp/nginx-secret-lab/next/cert.pub

openssl pkey -in /tmp/nginx-secret-lab/next/privkey.pem \
  -pubout > /tmp/nginx-secret-lab/next/key.pub

diff /tmp/nginx-secret-lab/next/cert.pub \
  /tmp/nginx-secret-lab/next/key.pub
```

No output and exit code 0 from `diff` confirms the public keys match.

### 14.10. Replace Secrets and Reload

The lab uses single-file bind mounts. Some runtimes track mounts by inode/file object when host files are renamed, so replacing files on the host may not appear inside the container. To keep the lab simple and explicit, stop the container, replace the files, and start it again:

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml down

install -m 0600 /tmp/nginx-secret-lab/next/privkey.pem \
  /tmp/nginx-secret-lab/secrets/privkey.pem

install -m 0644 /tmp/nginx-secret-lab/next/fullchain.pem \
  /tmp/nginx-secret-lab/secrets/fullchain.pem

docker compose -f /tmp/nginx-secret-lab/compose.yaml up -d
```

In production, use secret volumes/secret managers with clear update semantics, then run `nginx -t` and graceful reload. The lab restarts the container to avoid false assumptions about bind-mount inode updates.

### 14.11. Verify the New Certificate

```bash
openssl s_client -connect 127.0.0.1:18443 \
  -servername nginx-secret-lab.local -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -serial -dates -subject
```

The endpoint serial must match the new generation. If not, inspect mounts, Nginx container logs, and endpoint mapping.

### 14.12. Stop Lab and Clean Up Secrets

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml down
```

Stop the container first. Only delete lab files after confirming no processes or containers use them. Deleting files does not guarantee data disappears from snapshots/backups/filesystem journals; never use real secrets in labs.

## 15. Practice Exercises with Answers

### Exercise 1. Certificate or Private Key?

Clients receive the server certificate during the TLS handshake. Can the private key be sent at the same time?

**Answer:** No. The certificate holds the public key and identity information; the private key must remain server-side and protected.

### Exercise 2. Full Chain

Why does Nginx typically need a fullchain instead of only the leaf certificate?

**Answer:** Clients need intermediate certificates to build a chain to a trusted CA. Missing intermediates can prevent some clients from verifying trust.

### Exercise 3. SAN

A certificate has the correct CN but lacks a matching DNS SAN. Should it be considered valid for modern clients?

**Answer:** Do not rely on CN alone. Verify SANs match the hostname.

### Exercise 4. Secrets in Dockerfiles

Why is `COPY private.key` followed by deleting the file in a later layer still dangerous?

**Answer:** The file remains in the earlier layer and image history; anyone authorized to pull the image can extract it.

### Exercise 5. Build ARG

Can `ARG TLS_PRIVATE_KEY` be used to pass keys during a Docker build?

**Answer:** No. Build args/caches/logs/metadata are not secure secret channels. Provision secrets at runtime outside the image.

### Exercise 6. Read-Only Mounts

Does mounting a private key read-only mean nobody can read the key?

**Answer:** No. Read-only blocks writes through the mount, not reads by authorized processes or host/Docker daemon admins.

### Exercise 7. Docker Compose Secrets

Do Compose file secrets sourced from host files automatically match Docker Swarm secrets' encrypted distribution?

**Answer:** No. Compose typically mounts source files from the host; you must protect host files and Docker daemon access.

### Exercise 8. Kubernetes Base64

Kubernetes Secrets use Base64. Is the data encrypted?

**Answer:** Base64 is merely encoding. Enable encryption at rest, RBAC, and API/datastore protections.

### Exercise 9. Kubernetes subPath

A Secret is mounted via `subPath`. Can you expect the file to auto-update when the Secret object changes?

**Answer:** No. `subPath` mounts generally do not receive projected Secret updates like directory volume mounts. Design mounts/reloaders accordingly.

### Exercise 10. Permissions

Nginx reports `permission denied` opening a private key. Should you run `chmod 0644`?

**Answer:** No. Inspect process UID/GID, owner/group, mode, parent directories, and SELinux/AppArmor; grant minimal read permissions.

### Exercise 11. Certificate/Key Mismatch

Two files share matching names, yet Nginx reports `key values mismatch`. Why?

**Answer:** The certificate and private key are not a matching pair. Compare public keys and provision the matching generation.

### Exercise 12. Graceful Reload

Why run `nginx -t` before `nginx -s reload`?

**Answer:** To catch configuration, certificate, or key errors before instructing the master process to load a new generation.

### Exercise 13. Reload and Endpoints

Does a successful `nginx -s reload` prove clients are receiving the new certificate?

**Answer:** Not yet. Verify the live endpoint over TLS/SNI for serial, SAN, chain, and expiry.

### Exercise 14. ACME Renewal

An ACME client renewed a certificate successfully. Is that enough for Nginx to serve the new certificate?

**Answer:** No. Deliver the new files to the runtime mount, verify permissions/key pair, run config test, and reload.

### Exercise 15. Upstream TLS

Nginx uses `proxy_pass` to an HTTPS backend with `proxy_ssl_verify off`. What is the risk?

**Answer:** Nginx does not verify backend identity and may accept spoofed servers or intercepted connections. Configure trusted CA, SNI, and verification.

### Exercise 16. mTLS Client Keys

Nginx uses a client certificate to connect upstream. Should it reuse the public-facing server private key?

**Answer:** Not by default. Separate identities/keys per trust boundary and workload policy.

### Exercise 17. Atomic Rotation

Why avoid overwriting an active private key file in place?

**Answer:** Processes may read a half-written file or mismatched certificate/key generations. Provision the new generation, verify it, then perform an atomic switch and reload.

### Exercise 18. Committed Secrets

A private key was deleted from the Git working tree. Is the secret safe again?

**Answer:** No. Git history, clones, forks, and artifacts may still retain the data. Rotate/reissue/revoke and handle history per incident procedures.

## 16. Certificate and Secret Management Checklist

### Classification and Provisioning

- [ ] Public certificates and private keys are managed separately.
- [ ] Private keys are absent from source, build contexts, and image layers.
- [ ] Secrets are never passed via Docker `ARG`/`ENV` or CI command output.
- [ ] Each environment/workload has distinct secrets per policy.
- [ ] Secrets come from protected host paths, Docker/Kubernetes secrets, or external managers.
- [ ] Workloads can read only the exact secrets they require.
- [ ] Secret managers enforce access control and auditing.

### Certificate Correctness

- [ ] SANs match hostnames.
- [ ] Issuer/chain is valid and intermediates are complete.
- [ ] `notBefore`/`notAfter` are valid.
- [ ] Certificate and private key form a matching pair.
- [ ] Key algorithm/size meets policy.
- [ ] Upstream CA trust and SNI are configured when using HTTPS upstreams.
- [ ] mTLS client keys are separated by workload identity.

### Runtime Access

- [ ] Owner/group/mode match the actual runtime process.
- [ ] Private keys lack unnecessary broad read permissions.
- [ ] Secret mounts are read-only.
- [ ] Parent directories have proper traversal permissions.
- [ ] SELinux/AppArmor policies allow the specific paths.
- [ ] Symlink targets reside inside the mount.
- [ ] Kubernetes `subPath`/projected volume behavior is understood.
- [ ] Read-only root filesystems have explicitly declared writable paths.

### Rotation and Reload

- [ ] Renewal schedules/automation run well before expiry.
- [ ] Alerts exist for expiry and renewal failures.
- [ ] New generations are validated before switching.
- [ ] File replacement uses an atomic strategy.
- [ ] Owner/mode are verified after every rotation.
- [ ] `nginx -t` runs before reloading.
- [ ] Graceful reload targets the right instance/container.
- [ ] Live endpoints are verified using SNI.
- [ ] Previous generation rollback and compromised-key revocation procedures exist.
- [ ] Old keys are retained until rollout stabilizes and retention allows.

### Observability and Incident Response

- [ ] Logs contain no private keys, tokens, passwords, or passphrases.
- [ ] Serials, expiry, secret versions, and rotation outcomes are recorded.
- [ ] Secret reads/updates are audited.
- [ ] Backups and secret stores are protected.
- [ ] Procedures exist to rotate/revoke exposed secrets.
- [ ] Restore/rollback and renewal hooks are tested in staging.

## 17. Summary

Certificates, private keys, and runtime credentials must be managed as security assets with independent lifecycles. Nginx images should hold only binaries and non-secret configuration; certificates/keys should be provisioned via host mounts, Docker/Kubernetes secrets, or external secret managers. Never place private keys in Dockerfiles, build args, environment variables treated as secret vaults, or source repositories.

A sound deployment requires valid certificate chains and SANs, private keys matching certificates, least-privilege read access, read-only mounts, and clear trust boundaries. During rotation, create a new generation, verify chain/key/permissions, update volumes safely, run `nginx -t`, and gracefully reload. Finally, verify the live served certificate over TLS/SNI; a successful reload does not replace endpoint verification.

Automated ACME renewal must include deploy hooks, reloads, alerts, and rollbacks. Kubernetes Secret Base64 is not encryption; Compose file secrets do not inherently match Swarm secrets; and volume updates alone do not reload Nginx. For upstream HTTPS/mTLS, manage CA trust and client keys separately for that trust boundary.

If a private key is exposed, deleting files from images or repositories is not enough. Rotate/reissue/revoke per incident procedures and inspect all copies, layers, history, backups, and logs that might have captured the secret.

## References

- [NGINX — Configuring HTTPS Servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX — ngx_http_proxy_module: proxy SSL directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker — Swarm secrets](https://docs.docker.com/engine/swarm/secrets/)
- [Docker Compose — Secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Distribute credentials securely using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)
- [Let's Encrypt — Challenge Types](https://letsencrypt.org/docs/challenge-types/)
- [Let's Encrypt — Renewing certificates](https://letsencrypt.org/docs/renewal/)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
