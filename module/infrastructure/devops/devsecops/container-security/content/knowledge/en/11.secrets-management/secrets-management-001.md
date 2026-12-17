# Classifying Passwords, Tokens, Keys, and Certificates

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Secrets Management  
> **Lesson:** Identifying and classifying authentication and cryptographic material across image builds, image publishing, and running containers/Kubernetes to grant least-privilege permissions, keep secrets confidential, rotate credentials, and respond to exposure.

## 1. Why Classify Before Managing?

In a DevSecOps pipeline, `DB_PASSWORD`, registry tokens, `id_ed25519`, `server.crt`, `server.key`, CI JWTs, CA certificates, and `.docker/config.json` all appear together. If everything is treated merely as a "configuration string," development teams can easily bake a private key into an image, grant a push token to an untrusted pull request, or treat a public certificate as if it were a password. Conversely, if every string named `key` is treated as a secret, authorization, storage, and incident management become inefficient.

In the **DEVSECOPS_CONTAINER_SECURITY** module, image design, vulnerability scanning, SBOMs, registry protection, Linux privilege restriction, Kubernetes policies, and runtime monitoring all rest on one foundational question: **which material grants access to whom, on which resources, and for how long?**

After this lesson, learners will be able to:

1. Identify **passwords**, **tokens**, **symmetric keys**, **private/public keys**, and **digital certificates**.
2. Distinguish **secrets** from public data that still requires integrity protection.
3. Assess impact by permissions, scope, lifetime, environment, and revocability.
4. Apply classification to CI/CD, Docker/BuildKit, container registries, and Kubernetes.
5. Generate a keypair/certificate in a lab, verify them safely, and build a credential inventory table.

### 1.1. Foundational Terminology

| Term | Meaning | Examples |
|---|---|---|
| **Secret** | Material that must be kept confidential because anyone possessing it can authenticate, sign, decrypt, or perform authorized actions | Password, bearer access token, private key, AES key |
| **Credential** | Evidence/material used to prove identity or authorization | Password, access token, private key paired with a certificate |
| **Identifier** | An identifier, usually insufficient to authenticate on its own | Username, client ID, key ID, ServiceAccount name |
| **Verifier** | Data used to verify authentication material or signatures | Salted password hash, public key, certificate chain |
| **Trust anchor** | A trusted anchor point when verifying signatures or certificate chains | Root CA certificate or pinned public key |

**Note:** "Not a secret" does not mean "can be modified arbitrarily" or "contains no sensitive information." For example, a root CA certificate is typically public, yet an attacker replacing a trust anchor can make the system trust a forged identity. A password hash is not a plaintext password, but stolen hash data can be subjected to offline brute-force attacks.

### 1.2. Initial Classification Decision Tree

```mermaid
flowchart TD
    A["Material identified in CI, image, or Pod"] --> B{"Can someone holding it log in, sign, decrypt, or gain privileges?"}
    B -- "Yes" --> C["Secret or sensitive credential"]
    B -- "No" --> D{"Used to verify identity/signatures or build a trust chain?"}
    D -- "Yes" --> E["Public material / verifier\nprioritize integrity protection"]
    D -- "No" --> F["Identifier or configuration\nfurther evaluate privacy and internal exposure"]
    C --> G["Assess permissions, scope, TTL, storage, and revocation method"]
    E --> H["Assess issuer source, signatures, trust store, and changes"]
```

## 2. Quick Comparison Table of the Four Main Groups

| Type | Nature | Where Is the Secret? | Usage in Containers/CI | Typical Risks |
|---|---|---|---|---|
| **Password** | Secret string used for account authentication | Password value, passphrase | DB connections, legacy registry accounts, keystores | Shared/long-lived use, hardcoding, log leakage |
| **Token** | Bearer of authority / identity assertion issued by an issuer | Bearer token, refresh token, PAT, API key depending on mechanism | CI identity, API calls, pulling/pushing images, Kubernetes API | Exposure of still-valid tokens, overly broad scope, missing audience |
| **Cryptographic key** | Material used for encryption, MACs, signing, decryption, or proof of possession | Symmetric key, asymmetric **private key** | TLS, SSH, image signing, KMS, encryption at rest | Copying private keys, cross-purpose reuse, CA key exposure |
| **Digital certificate** | Binds an identity to a **public key** via an issuer's signature | Standard certificates **do not contain the private key** | Ingress TLS, mTLS, CA trust, signer verification | Expiration, wrong SAN/issuer, tampered trust store; confusing cert with key |

Two materials sharing the `.pem` extension can have completely different sensitivity levels. A `.p12`/`.pfx` file can bundle both a certificate and a private key, so **the entire file's contents** must be examined.

## 3. Passwords: Credentials Based on a Shared Secret

### 3.1. Common Forms

- **User passwords:** logging into CI systems, registry administration, management consoles.
- **Service passwords:** applications accessing PostgreSQL, Redis, message brokers, or legacy APIs.
- **Passphrases for private keys/keystores:** passwords protecting encrypted private keys or `.p12` bundles.
- **Passwords in container configuration:** values often placed in `.env` files, manifests, Helm values, or configuration files.

Passwords can often live for a long time, be reused repeatedly, and lack a self-contained audience or scope. Effective permissions depend on the account and the authenticating system. For systems supporting workload identity or short-lived tokens, reliance on shared passwords should be minimized.

### 3.2. Plaintext Passwords vs. Password Hashes

| Data | Classification | Handling Rule |
|---|---|---|
| `DB_PASSWORD=demo-not-real` | Plaintext password; **secret** if a real value | Inject from a secret manager at runtime; do not commit/bake into image/log |
| `$argon2id$...` with salt | Password verifier, **sensitive data** | Restrict DB access; use a dedicated password-hashing algorithm |
| Random salt of a password hash | Does not need to be kept secret | May be stored alongside the hash; must be unique/appropriately random |
| Unsalted SHA-256 of a password | A hash, but not secure password storage | Use Argon2id/bcrypt/scrypt with appropriate parameters |
| Password protecting a PKCS#12 file | **Secret** | Protect separately from the keystore file; maintain a rotation procedure |

Do not store user passwords using decryptable encryption when only login verification is needed; use secure password hashing. Conversely, a DB password that an application must send to a server cannot arbitrarily be replaced by a hash of that password: you must use a secret management mechanism or change the authentication method.

### 3.3. Common Mistake When Packaging Images

```dockerfile
# WRONG: the secret can be exposed via metadata, history, artifacts, or the build process.
FROM alpine:3.24
ENV DB_PASSWORD=production-password-placeholder
CMD ["sh", "-c", "echo 'app starts'"]
```

In practice, real values should not be passed via `ENV` in a Dockerfile, `ARG`, or `COPY`ing a secret file into a layer. An image should contain only code, libraries, and non-sensitive configuration; a password used to access a DB must be provided when the workload runs with least privilege.

## 4. Tokens: Bearer, Access, Refresh, ID, and API Keys

### 4.1. Not All Tokens Are the Same

| Type | Purpose | Common Scenarios | Controls |
|---|---|---|---|
| **Access token** | Authorizes access to a resource/API within granted scope | CI calling a registry, app calling an API | Appropriate scope/audience, short TTL, revocation, avoid logging |
| **Refresh token** | Used to request a new access token | User sessions or OAuth-capable clients | Stronger protection, rotation, reuse detection if supported |
| **OIDC ID token** | Identity information/assertion for a client | OIDC login; job federation | Verify `iss`, `aud`, and nonce per flow; do not treat directly as an API access token |
| **Personal access token (PAT)** | Accesses Git/APIs on behalf of a user account | Legacy automation | Fine-grained scope, TTL, dedicated service identity |
| **API key** | Identifies/authorizes an application to access a service | SaaS services, registry APIs | Often behaves like a static secret; rotate, restrict permissions and quotas |
| **CI OIDC token** | Proves workload/job identity to an identity broker | Issuing short-lived cloud/registry credentials | Trust policy scoped by repo/branch/environment/job/audience |
| **Kubernetes ServiceAccount token** | Authenticates to the Kubernetes API | Pod controllers, operators | Minimal RBAC, projected tokens with bounded TTL/audience |
| **Registry pull/push token** | Pulls/pushes images | CI/CD, Kubernetes image pulls | Separate read/pull from write/push; PR jobs must not have push access |

**Bearer token:** anyone possessing a valid token can generally exercise the permissions attached to it. Some tokens are sender-constrained (bound to a client key), in which case proof of key possession is also required. When uncertain of the mechanism, **treat the token as a secret**.

### 4.2. JWT Does Not Mean the Secret Is Encrypted

A JWT can have the form `header.payload.signature`. For a signed JWT (JWS), the first two parts are **Base64URL-encoded, not encrypted**. Anyone holding the token can typically read its claims. Never put passwords, private keys, or confidential data inside a JWT payload.

Example of **simulated claim data**, not an active token:

```json
{
  "iss": "https://issuer.example.invalid",
  "aud": "container-registry",
  "sub": "ci-release-job",
  "scope": "registry:pull",
  "exp": 1893456000
}
```

A verifying application must check the signature and allowed algorithms, issuer, audience, `exp`/`nbf` timestamps, and usage policy; **decoding the payload does not substitute for signature verification**. An encrypted JWT (JWE) is a separate mechanism. Do not assume a token is confidential simply because it contains dots or a long random-looking string.

### 4.3. Classifying by Permissions Matters More Than Format

- Token A: pulls only a single image, valid for 10 minutes, used in CI tests.
- Token B: has push/delete permissions across all production registry images, valid for 90 days.

Both might be named `REGISTRY_TOKEN`, yet Token B carries far greater impact. Every token should document its issuer, principal, audience, resource, scope/role, TTL, environment, storage location, and revocation procedure. **A short-lived token is still dangerous if its permissions are overly broad.**

### 4.4. Rules for Issuing Tokens in Pipelines

1. Pull requests from forks or untrusted code: run tests without production secrets, using read-only tokens only if strictly necessary.
2. Release jobs: run only after review from protected branches/tags; use a dedicated identity and short-lived credentials.
3. Registry: pull tokens for image retrieval, push tokens for publishing—never grant both by default.
4. CI federation/OIDC: restrict trust policies by job source, environment, and audience; do not let PR code assert that it is a production job.
5. Job completion: temporary credentials must expire or be revoked by design; avoid retaining them in runner caches or logs.

## 5. Cryptographic Keys: Symmetric, Private Keys, and Public Keys

### 5.1. Symmetric Keys

A symmetric key is used by authorized parties for encryption/decryption or MAC generation/verification, depending on the algorithm. Examples include AES keys for data encryption, HMAC keys for integrity verification, and secrets used to sign JWTs with `HS256`. **This is secret material.**

If the same key is shared across multiple services, exposure in one place can compromise the others. Keys should be separated by purpose, application, environment, key version, and access policy. KMS/HSMs can reduce raw key exports into processes, especially for high-impact keys.

### 5.2. Asymmetric Keypairs

- **Private key:** must be kept confidential; used for signing, decryption, or proving possession per protocol.
- **Public key:** distributed to verify signatures, encrypt data, or perform the corresponding protocol.
- **Fingerprint:** a compact digest representing a key/certificate; usually public, but must be verified over a trusted channel.

| Scenario | Secret | Typically Public Data | Impact if Secret Is Exposed |
|---|---|---|---|
| SSH into runners/system administration | SSH private key | SSH public key | Can impersonate the SSH principal unless blocked by other controls |
| TLS ingress/mTLS | Endpoint TLS private key | Leaf certificate, public key, CA chain | Can impersonate identity under specific protocol/trust conditions |
| Image/attestation signing | Signing private key or KMS signing permission | Verification public key/cert | Sign malicious artifacts under a trusted identity |
| Internal certificate issuance | CA private signing key | CA certificate | Issue forged certificates trusted by the system |
| Data decryption | Private decryption key | Public encryption key | Decrypt data protected by the keypair, depending on design |

CA private keys, issuance system keys, and broad data-decryption keys must generally be treated as **crown-jewel material**. Do not reuse one keypair across SSH, TLS, and image signing merely to reduce the number of secrets.

### 5.3. PEM Files: Inspect the Header, Not the Filename

| Header / Format | Content | Classification |
|---|---|---|
| `-----BEGIN PRIVATE KEY-----` | PKCS#8 private key | **Secret** |
| `-----BEGIN ENCRYPTED PRIVATE KEY-----` | Encrypted private key | **Secret**; also depends on passphrase |
| `-----BEGIN RSA PRIVATE KEY-----` | Traditional RSA private key | **Secret** |
| `-----BEGIN OPENSSH PRIVATE KEY-----` | SSH private key | **Secret** |
| `-----BEGIN PUBLIC KEY-----` | Public key | Public, protect integrity |
| `-----BEGIN CERTIFICATE-----` | X.509 certificate | Typically public, protect integrity and metadata |
| `-----BEGIN CERTIFICATE REQUEST-----` | CSR containing public key and issuance info | Usually not a secret; review metadata |
| `.p12` / `.pfx` | Can contain certs, private key, and chain | Treat as **secret if it contains a private key** |

A `.pem` file can contain **multiple blocks**, so inspect the entire file. A passphrase-encrypted key is still a secret; it cannot safely be committed to Git simply because the header reads `ENCRYPTED PRIVATE KEY`.

## 6. Digital Certificates: Proof of Identity Bound to a Public Key

### 6.1. What Does an X.509 Certificate Contain?

A typical TLS certificate contains the public key, subject, SAN (Subject Alternative Name), issuer, serial number, validity period, key usage/extended key usage, and the issuer's signature. **It does not contain the corresponding private key** in a standard certificate structure.

When verifying HTTPS/TLS, clients must check the DNS/IP identity in the SAN, validity dates, certificate chain leading to a trusted CA, intended key usage, and signature/revocation policies where applicable. Seeing a certificate header alone is not enough to trust an endpoint.

### 6.2. Components in PKI

| Component | Is It a Secret? | Operational Requirements |
|---|---|---|
| Leaf/server certificate | Usually no | Verify SAN, issuer, expiration, chain; renew |
| Intermediate CA certificate | Usually no | Distribute the proper chain and control its source |
| Root CA certificate | Usually no | Protect trust store against tampering; govern trust anchor distribution |
| Root/intermediate CA **private key** | **Yes, critical** | HSM/KMS per policy, separation of duties, and auditing |
| TLS server private key | **Yes** | Restrict read permissions; never place in image/repository |
| CSR | Usually no | Protect metadata if sensitive; never send the private key |
| PKCS#12 bundle containing private key | **Yes** | Protect both the file and its unlocking passphrase |

A certificate can reveal metadata such as internal DNS names or hostnames. An expired certificate **does not mean** the private key was compromised; these are two distinct incidents requiring different responses.

### 6.3. Kubernetes TLS Secrets Contain Both Public and Private Material

```yaml
# Structural illustration only; do not apply as values are redacted.
apiVersion: v1
kind: Secret
metadata:
  name: web-tls
type: kubernetes.io/tls
data:
  tls.crt: "<base64-certificate-redacted>"
  tls.key: "<base64-private-key-redacted>"
```

- `tls.crt` contains the certificate/chain and can usually be shared publicly.
- `tls.key` contains the **private key** and must never be treated as public.
- In a Kubernetes Secret, the `data` field is **Base64-encoded, not encrypted for confidentiality**. Anyone with read access to the object can decode it.
- Required controls: tight RBAC, Secret encryption at rest if configured, etcd protection, limiting which Pods/ServiceAccounts can read it, auditing, and rotation.
- Client workloads usually need only the **trusted CA certificate** to verify the server, not the server's private key.

## 7. Classifying by Risk Level and Usage Context

### 7.1. Two Mandatory Axes

**Axis A: Nature of the material.** Password, password verifier, bearer token, refresh token, symmetric key, private key, public key, certificate, identifier.

**Axis B: Impact.** Executable permissions, resource scope, production/test environment, lifetime, issuance path, revocability, number of systems affected if exposed.

A reference label set (teams should tailor to their organization's policy):

| Level | Examples | Action |
|---|---|---|
| **P0 — Public** | Public key, public certificate, public documentation | Verify source and integrity; control changes |
| **P1 — Internal** | Client ID, internal hostname, certificate revealing topology | Share with control; avoid unnecessary metadata exposure |
| **P2 — Narrow-scope secret** | Short-TTL read-only dev token, test service password | Secret manager, no Git/image/logs, rotation |
| **P3 — High-impact secret** | Production push token, production DB password, admin SSH key, image signing/CA key | KMS/HSM where appropriate, short-lived grants, separation of duties, audit and incident response |

**P0–P3 is only a teaching model in this lesson**, not a universal classification standard. A `cluster-admin` token living only 2 minutes is still dangerous material. Unauthorized modification of a CA certificate is a severe integrity incident even if no secret was leaked.

### 7.2. Required Fields in a Secret Inventory

| Field | Illustrative Value |
|---|---|
| Logical name | `registry-release-push-token` |
| Type and level | Bearer access token, P3 |
| Owner | CI/CD administration team |
| Using identity | Release job on protected branch |
| Resources and actions | Push to a single production repository |
| Issuer/audience/scope | Internal IdP -> registry, write to exact repository |
| TTL and rotation | Per-job issuance, automatic expiration |
| Storage and transport | No persistent disk storage, issued via runner identity |
| Revocation | Block trust policy, invalidate session/principal |
| Potential leak surfaces | Docker login, CI logs, artifacts, env dumps |
| Audit | Responsible owner, review date, unauthorized use indicators |

**Never record actual secret values in the inventory.** Store only the reference/path/ID in the secret management system, metadata, and owner.

## 8. Where Do Secrets Appear in the Container Supply Chain?

### 8.1. Appearance Points and Risks

| Component | Data You May Encounter | Risks to Assess |
|---|---|---|
| Git source | `.env`, `id_rsa`, `.npmrc`, `settings.xml` | Secrets remain in commit history even after adding `.gitignore` |
| Dockerfile/image | `ENV DB_PASSWORD`, `ARG TOKEN`, `COPY server.key` | Layers, config, history, caches, and logs may retain traces |
| BuildKit secret mount | Token to download dependencies in `RUN` | Not intentionally saved into layers, but malicious `RUN` commands can read/exfiltrate it |
| CI runner | PAT, job token, OIDC token, cloud creds | PR and release jobs sharing permissions/runners can expose credentials |
| Registry | `~/.docker/config.json`, pull/push credentials | May contain Base64 auth or credential helper config |
| Kubernetes Secret | `Opaque`, `kubernetes.io/tls`, `dockerconfigjson` | RBAC, etcd, Pod secret mounts, distribution method |
| ServiceAccount token | API token projected into a Pod | Pods that do not need the API still receive a token if automount is not disabled |
| Runtime secret store | DB credentials, TLS key, signing key | Authorizing identity, mount permissions, updates, and revocation |
| Logs/debug/traces | HTTP Authorization, env dumps, connection errors | Token leaks into observability systems and incident reports |

### 8.2. Kubernetes Secret Types

| `type` | Common Fields | Classification |
|---|---|---|
| `Opaque` | Application-defined keys | Inspect each field's meaning; the type alone is insufficient |
| `kubernetes.io/basic-auth` | `username`, `password` | Username is typically an identifier; password is a secret |
| `kubernetes.io/ssh-auth` | `ssh-privatekey` | Private key is a secret |
| `kubernetes.io/tls` | `tls.crt`, `tls.key` | Public certificate + private key |
| `kubernetes.io/dockerconfigjson` | `.dockerconfigjson` | Usually contains registry auth/tokens; must be protected |
| `kubernetes.io/service-account-token` | Legacy-style token | Prefer projected bound tokens with expiration and audience for new workloads |

A Kubernetes Secret is a storage object type; **it does not guarantee every value inside is secret** or encrypted at rest by default. Anyone with broad `get/list/watch` permissions on Secrets can retrieve numerous credentials.

If a Pod does not need the Kubernetes API, set `automountServiceAccountToken: false`; if it does, bind it to a ServiceAccount with minimal RBAC and an appropriate projected token.

### 8.3. Build Time vs. Runtime

Example in a **trusted build** using a BuildKit secret mount to download private packages:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts
COPY . .
CMD ["node", "server.js"]
```

Illustrative command, using only a mock `.npmrc` in a lab or a securely provisioned file:

```bash
docker buildx build \
  --secret id=npmrc,src=./.npmrc \
  -t local/example-app:dev .
```

- Secret mounts avoid baking secrets directly into layers like `COPY`/`ENV`. However, **any script/`RUN` command granted access to the secret can read it**. Do not supply credentials to untrusted Dockerfiles or dependencies.
- PR jobs and release jobs must maintain strict boundaries; production signing/push secrets must only be provided in protected release steps.
- An application's DB connection password is a **runtime secret**; it is not needed to finish building the image.
- Production should track base image updates, pin digests where appropriate, and control package sources.

### 8.4. Ways to Deliver Secrets to Workloads

| Method | Benefits | Limitations |
|---|---|---|
| Runtime environment variable | Easy for applications to read | Can leak via debug, traces, or process dumps; processes do not auto-refresh variables when credentials change |
| Secret volume/file | Clear file permissions, easy TLS key integration | Application must reload; Kubernetes `subPath` mounts do not receive updates like standard projected Secret volumes |
| External Secrets/CSI | Syncs from a secret store using workload permissions | Must evaluate identity, CSI driver, and availability when the backend fails |
| App fetches directly from Vault/KMS | Auditing, leases/TTL, can avoid exporting raw keys | Must handle bootstrap identity, caching, retries, and revocation |

Do not use a single delivery method for every type of material: public CA certificates, signing private keys, and access tokens carry different risks and operational mechanics.

## 9. Lifecycle, Rotation, and Response to Secret Exposure

```mermaid
flowchart LR
  A["Inventory and classify"] --> B["Issue"]
  B --> C["Grant least privilege"]
  C --> D["Use"]
  D --> E["Monitor expiry, behavior, permissions"]
  E --> F["Rotate / renew"]
  F --> C
  E --> G["Revoke / invalidate"]
  G --> H["Verify access termination, handle remnants"]
```

| Material | On Expiration or Planned Change | When Exposure Is Suspected |
|---|---|---|
| Service password | Change at the admin system, update the application | Reset, invalidate sessions, scan logs/backups for leaks |
| Access token | Issue a new token with tight TTL/scope | Revoke if supported by issuer, block principal, audit actions |
| Refresh token/PAT | Rotate per policy; detect reuse if supported | Revoke related sessions/tokens, audit issued access tokens |
| TLS private key | Generate new keypair, issue new certificate | Assume old keypair is untrusted; revoke per PKI procedures |
| Expired certificate | Renew, verify SAN/chain, and reload | Expiration does not imply private key compromise |
| CA private signing key | Follow planned CA/trust transition | Broad trust incident; halt issuance, replace CA, evaluate all issued certificates |
| Image signing key | Rotate key/KMS and update verifiers | Distrust affected signatures, assess artifacts, re-release |
| Root CA certificate secretly replaced | Restore trust store from authoritative source | Investigate as an integrity incident, not merely a confidentiality breach |

### 9.1. Procedure When a Secret Is Found in Git or Logs

1. **Classify:** is it a real secret or a public certificate? Is it still valid, what permissions does it carry, and which environments are affected?
2. **Revoke access:** revoke/rotate at the issuer, registry, DB, or KMS—do not merely delete the file from the repository.
3. **Fix the leak path:** fix the Dockerfile, workflow, logging, cache, or runner permissions; check commit history, images, and related artifacts.
4. **Assess traces:** audit unauthorized activity by timestamp, identity, and permission scope.
5. **Re-issue:** use a secret manager or workload identity, test rotation, and add preventive controls.

Avoid sending real secrets over chat, tickets, lab exercises, or unapproved scanning tools. Use synthetic values and non-secret metadata for illustration.

## 10. Practice A — Classification Using 12 Scenario Cards

**Objective:** from simulated inputs, record **type -> whether it is a secret -> permissions/impact -> controls**. No active credentials are provided.

| Code | Scenario |
|---|---|
| A1 | `DB_PASSWORD` for a production application |
| A2 | Registry token restricted to pulling one repo, 10 minutes remaining |
| A3 | Registry token with push/delete permissions across all repos, 90 days remaining |
| A4 | `-----BEGIN CERTIFICATE-----` block for a public DNS name |
| A5 | `-----BEGIN ENCRYPTED PRIVATE KEY-----` block |
| A6 | Line `ssh-ed25519 AAAA... demo@host` in `authorized_keys` |
| A7 | File `identity.p12` containing both cert and private key |
| A8 | Bearer JWT with 2 minutes remaining, carrying `scope=admin` for a deployment API |
| A9 | Argon2id hash and salt in a user table |
| A10 | Root CA certificate in a trust store |
| A11 | Cloud access key ID without its accompanying secret access key |
| A12 | ServiceAccount token auto-mounted into a Pod running only an offline batch job |

### Sample Answer Key

| Code | Classification and Rationale | Priority Controls |
|---|---|---|
| A1 | Plaintext password; high-impact secret | Inject at runtime from vault, minimal DB permissions, rotate |
| A2 | Bearer access token; still a secret despite short TTL | Pull scope, audience, TTL, avoid logging |
| A3 | High-impact bearer token | Exclude from PRs, narrow permissions, prefer ephemeral tokens, audit |
| A4 | Public certificate, no private key | Verify CA/SAN/expiration/source |
| A5 | Encrypted private key; still a secret | Do not commit; protect passphrase and file |
| A6 | SSH public key; normally not a secret | Control who can modify `authorized_keys` |
| A7 | Keystore containing a private key; secret | Protect file and passphrase, track owner and rotation |
| A8 | Highly privileged access token despite short lifetime | Minimal scope/audience, restrict issuance permissions |
| A9 | Sensitive verifier, susceptible to offline cracking | Protect DB and use secure password hashing |
| A10 | Public trust anchor; integrity is critical | Prevent trust store tampering, verify source |
| A11 | Identifier; usually cannot authenticate alone | Do not treat as private credential, still review metadata |
| A12 | Unnecessary credential for an offline workload | `automountServiceAccountToken: false`, minimal RBAC |

**Passing criteria:** at least 10/12 cases correct; for A2, A3, and A8, learners must explain permissions and TTL rather than stopping at "a token is a secret."

## 11. Practice B — Generating a Certificate and Identifying the Private Key

**Objective:** generate a self-signed X.509 keypair and certificate in a Linux/macOS lab with OpenSSL; observe public/private material, compare public keys, and inspect `kubernetes.io/tls`. **Lab material only; never use in production.**

### 11.1. Generate the Key and Certificate

```bash
umask 077
lab_dir="$(mktemp -d /tmp/secret-types.XXXXXX)"
printf 'Lab directory: %s\n' "$lab_dir"

openssl version
openssl genpkey -algorithm EC \
  -pkeyopt ec_paramgen_curve:P-256 \
  -out "$lab_dir/server.key"

openssl req -new -x509 -sha256 \
  -key "$lab_dir/server.key" \
  -out "$lab_dir/server.crt" \
  -days 2 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost"

chmod 600 "$lab_dir/server.key"
chmod 644 "$lab_dir/server.crt"
```

Requires an OpenSSL version supporting `-addext` (modern releases). If the environment does not support it, use a CSR/certificate configuration file to add the SAN; production TLS still requires SAN verification.

**Do not print `server.key` with `cat` or upload it online.** Although this is a test key, avoiding private key exposure is a mandatory operational habit.

### 11.2. Verify Metadata and Keypair Match

```bash
openssl x509 -in "$lab_dir/server.crt" \
  -noout -subject -issuer -dates -ext subjectAltName

openssl pkey -in "$lab_dir/server.key" \
  -pubout -out "$lab_dir/key-public.pem"

openssl x509 -in "$lab_dir/server.crt" \
  -pubkey -noout > "$lab_dir/cert-public.pem"

if cmp -s "$lab_dir/key-public.pem" "$lab_dir/cert-public.pem"; then
  echo "PASS: public keys match"
else
  echo "FAIL: key and certificate do not match"
fi

ls -l "$lab_dir"
```

Expected: `server.key` is readable/writable only by the owner (mode `600`), `server.crt` exposes readable metadata and SAN `localhost`, and the two public keys match. This certificate is **self-signed**, so a key match does not imply a browser/client will trust it by default.

### 11.3. Inspect the Kubernetes Secret Type Without Submitting the Private Key

If `kubectl` is available:

```bash
kubectl create secret tls demo-tls \
  --cert="$lab_dir/server.crt" \
  --key="$lab_dir/server.key" \
  --dry-run=client \
  -o jsonpath='{.type}'
echo
```

Expected: `kubernetes.io/tls`. A client dry-run does not send the Secret to the cluster and prints only the type; avoid `-o yaml` in CI because it can accidentally print the Base64-encoded private key.

Clean up **only** the lab directory after reviewing results:

```bash
test -n "$lab_dir" && test -d "$lab_dir" && rm -r -- "$lab_dir"
```

If you switch shells and the `lab_dir` variable disappears, re-identify the exact directory from the path printed in step 1 rather than substituting a broad system path.

### 11.4. Lab Evaluation Table

| Check | PASS Result | Explanation |
|---|---|---|
| Private key and certificate separated | Both `server.key` and `server.crt` exist | A certificate does not replace the private key |
| File permissions | Private key readable/writable only by owner | Reduces unintended access |
| Metadata | Issuer, subject, dates, and SAN are readable | Attributes used in TLS verification |
| Keypair | Public key comparison succeeds | Confirms the certificate uses the corresponding public key |
| Trust | Self-signed cert identified as lab-only | Do not confuse a self-signed signature with a trusted CA |
| Kubernetes | Client dry-run prints `kubernetes.io/tls` | Classifies structure without printing secret values |

## 12. Practice C — Granting Credentials to the Right CI/Kubernetes Steps

Scenario: A PR from a fork runs unit tests; the protected `main` branch builds the image; a release job signs and pushes the image to a registry; production workloads run on Kubernetes.

Six materials: **(1)** production DB password, **(2)** registry pull token, **(3)** registry push token, **(4)** signing private key / KMS signing permission, **(5)** CA certificate for server verification, **(6)** Kubernetes ServiceAccount token.

### 12.1. Flow Diagram

```mermaid
flowchart TD
  PR["Untrusted PR"] --> T["Test without production secrets"]
  MAIN["Protected branch"] --> BUILD["Build image"]
  BUILD --> SIGN["Sign image with release identity"]
  SIGN --> PUSH["Push to narrowly scoped registry"]
  PUSH --> RUNTIME["Kubernetes runtime"]
```

### 12.2. Permission Allocation Table

| Stage | Should Be Granted | Should Not Be Granted |
|---|---|---|
| PR/unit tests | No production secrets; if private dependencies exist, design a secure mirror | Production DB password, signing key, push token |
| Build from protected branch | Narrowly scoped pull token or workload identity when needed | Runtime DB password, signing permissions unrelated to build |
| Image signing | Temporary signing permission or policy-enforced signing service/KMS | Unrelated credentials, registry admin permissions |
| Image push | Repo-scoped push token, short TTL | DB password and CA private key |
| Kubernetes workload | Runtime DB credential when needed, CA certificate to verify peers | Push token, release signing key |
| Pod not calling Kubernetes API | No need to mount ServiceAccount token | Excess API/Secret permissions |

**Note:** kubelet may need image-pull credentials via an `imagePullSecret` or appropriate authorization mechanism; the application inside the Pod does not inherently need to read the registry pull token.

### 12.3. Case Scenarios with Solutions

**Scenario A:** a team treats both `server.crt` and `server.key` as public because both are used for HTTPS.  
**Conclusion:** normally only the certificate is public; the private key must remain confidential. If the key is exposed, plan to generate a new keypair/certificate rather than merely renewing the certificate.

**Scenario B:** a two-minute JWT with `cluster-admin` permissions is passed to a PR job.  
**Conclusion:** still a high-impact secret. Remove privileged tokens from PR jobs; short lifetime does not neutralize impact when malicious code uses it immediately.

**Scenario C:** a team discovers a CA certificate was modified without authorization, though no password was leaked.  
**Conclusion:** this may be a **trust-anchor integrity incident**. Restore the trust store from the authoritative source and audit any endpoints or certificates previously accepted.

**Scenario D:** a team deletes a password value from Git after committing it, without resetting the password.  
**Conclusion:** the password may still exist in commit history, caches, clones, and logs. Revoke/rotate at the target system, audit traces, and fix the delivery path.

**Scenario E:** an admin claims `tls.key` inside a Kubernetes Secret is "encrypted" thanks to Base64.  
**Conclusion:** Base64 is only encoding. Tight RBAC, encryption at rest checks, monitoring where the Secret is mounted, and access logs are required.

## 13. Checklist for Auditing a Pipeline

- [ ] Credentials for build, registry, deploy, and runtime are inventoried with assigned owners.
- [ ] Passwords, password hashes, bearer tokens, private keys, public keys, certificates, and IDs are clearly distinguished.
- [ ] Sensitivity is not guessed from the `.pem` file extension, variable name `key`, or Kubernetes Secret type.
- [ ] Credentials have explicit scope, environment, lifetime, and revocation procedures.
- [ ] No real secrets exist in repositories, Dockerfiles, image layers, build arguments, logs, dashboards, or crash dumps.
- [ ] Untrusted PRs do not receive push tokens, signing keys, or production DB passwords.
- [ ] Push, image signing, and deployment use separate principals/credentials with least privilege.
- [ ] TLS/SSH/signing private keys have restricted read permissions, controlled backups, and proper rotation.
- [ ] Public certificates and root CAs have source, expiration, change, and trust-chain controls.
- [ ] Kubernetes Secrets have RBAC controls, encryption at rest reviewed, and ServiceAccount token automounting disabled where unused.
- [ ] Plans exist for issuing replacement credentials, revocation, auditing, and testing application reload after rotation.
- [ ] Examples in documentation/issues are synthetic or redacted; real tokens are never fed to external tools.

### Self-Check Questions

1. Why can a `.pem` file be either public or secret?
2. Does a signed JWT encrypt its payload for confidentiality?
3. Can a password hash be made public just because it is not a plaintext password?
4. Do `tls.crt` and `tls.key` in a Kubernetes Secret share the same sensitivity level?
5. How should an access token with a short TTL but administrator permissions be classified?
6. Is replacing an expired certificate the same task as handling a compromised private key?
7. When a CA certificate in a trust store is altered without authorization, what type of risk is that?
8. Why should a signing key not be granted to a PR job even when using a BuildKit secret mount?

**Suggested answers:** (1) PEM supports multiple formats; (2) no, a JWS payload is only encoded; (3) no, hashes remain vulnerable to offline cracking if the DB leaks; (4) no, `tls.key` is a secret; (5) by its high-impact permissions; (6) no; (7) a trust-chain integrity incident; (8) a malicious `RUN` step can still read the mounted secret.

## 14. Technical References

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret types and Pod usage patterns.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, access restriction, encryption, and leak reduction.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity and ServiceAccount tokens.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret/SSH mounts.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, rotation, revocation, auditing.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, salts, and appropriate algorithms.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 5280 — X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): certificates, CAs, and certificate attributes.
- [GitHub Actions — Secure use](https://docs.github.com/en/actions/reference/security/secure-use): token permissions and workflow security.

**Key takeaway:** Security classification starts from **what someone holding the material can do**, followed by **permissions, lifetime, environment, storage, revocability, and trust chain**. When passwords, tokens, private keys, public keys, and certificates are clearly distinguished, each CI job, registry, and Kubernetes Pod receives only the exact material required to operate.
