# Managing Passwords, Connection Strings, and Certificates via Secret Configuration

## Lesson Objectives

In a **Spring Data Couchbase** application, database connection details typically include the **connection string**, **username**, **password**, and sometimes a **CA certificate**, **client certificate**, **private key**, or keystore password. Misconfiguring just one element can cause `CouchbaseRepository` to hit authentication/TLS errors before reaching any document; worse, storing secrets in Git or container images means a single leak can expose data across multiple buckets.

This lesson in the **Security** chapter of the `SPRING_DATA_COUCHBASE` module shows how to **classify, store, supply, test, and rotate** these values. The goal is to use the same Spring Boot codebase across local Docker, integration tests, staging, and Couchbase Capella without hardcoding secrets. Only after connecting securely does the application execute document mapping, `CouchbaseTemplate`, repositories, SQL++, indexes, TTL, CAS, transactions, and reactive APIs within its granted permissions.

By the end of this lesson, you will be able to:

- Accurately classify **secrets**, **configuration values**, **trust certificates**, and **private keys**.
- Use **Spring Boot Externalized Configuration**, environment variables, mounted files/`configtree:`, and a secret manager without baking passwords into artifacts.
- Choose `couchbase://` for non-TLS labs on isolated networks and `couchbases://` for Capella/TLS; understand bootstrap, DNS SRV, and hostname verification.
- Configure a **trusted CA**, **PEM/JKS SSL bundles** when needed, and identify scenarios requiring **client certificate authentication (mTLS)**.
- Separate credentials between application runtime, admin, and migrator; keep separate secrets for local/test/staging/prod.
- Design rotation for **database passwords**, **CA/trust**, and **client certificates/private keys** without assuming the SDK reloads automatically.
- Verify KV/SQL++ connectivity without logging passwords, sensitive config strings, or private keys.
- Write a GO/NO-GO checklist and incident response plan when credentials or keys are leaked.

> **Prerequisites:** Examples use compatible Spring Boot and Couchbase Java SDK 3.x versions. The cluster already has bucket `training`, scope `commerce`, and collection `orders`; the runtime user has appropriate permissions. All password values in examples are **variable names/placeholders**, not real credentials. TLS on self-managed Couchbase Server requires a supporting edition, certificates, and configuration; **do not** conclude that a Community Docker Server without TLS configured can be secured merely by changing the URI.

## 1. Classifying Values That Must Be Managed

| Value | Is It a Secret? | Where Is It Allowed? | Common Mistakes |
| --- | --- | --- | --- |
| **Application password** (`CB_APP_PASSWORD`) | **Yes** | Vault/secret manager or mounted secret with restricted access | Hardcoding in `application-prod.yml`, passing via URI, or committing `.env` |
| **Admin/provisioning password** | **Yes, especially sensitive** | Separate secret manager, granted only to authorized jobs/operators | Putting it in API containers to auto-create indexes/users at startup |
| **Connection string** | Usually config; may still reveal infra details | Non-secret config or secret store per org policy | Embedding `user:pass@host`, logging full URIs containing tokens/parameters |
| **Bucket/scope/collection name** | Usually not a secret | Per-environment config | Targeting the production bucket during tests |
| **CA/root certificate (public)** | **No private key**, yet authenticity/integrity must be verified | Config volume, truststore, managed artifact, verified source | Treating it as a password or downloading from untrusted sources |
| **Client certificate (public)** | Cert itself is not secret, though it identifies the client | TLS config/cert manager | Confusing the client certificate with the server CA |
| **Client private key** | **Yes, extremely sensitive** | Secret manager/HSM or tightly protected volume mount | Committing `client.key`, baking into images, sharing alongside certificate |
| **Keystore/truststore password** | **Yes** (if protecting keys/keystores) | Secret manager / configtree | Hardcoding in YAML or command-line `-D...password=...` |
| **Secret provider JWT/API key** | **Yes** | Workload identity/short-lived token/secret manager | Putting long-lived cloud credentials in pods to fetch other secrets |
| **Public server certificate** | Not a secret | TLS chain sent by Server, verified against CA | "Fixing" hostname mismatch by disabling verification |

**Principle:** *Secrets require confidentiality; CA/trust certificates require authenticity and integrity.* A public `ca.pem` file is not as dangerous to expose as a leaked `client.key`, yet trusting the wrong CA can trick an app into connecting to a rogue server.

### 1.1. Secret Flow Must Be Controlled

```mermaid
flowchart LR
    OPS["Security / Platform Team"]
    VAULT["Secret Manager / KMS / Vault"]
    CFG["Non-secret deploy config"]
    APP["Spring Boot Runtime"]
    SDK["Couchbase Java SDK"]
    DB["Couchbase Server / Capella"]
    OPS -->|"Create, authorize, rotate"| VAULT
    VAULT -->|"Inject passwords/keys via approved mechanism"| APP
    CFG -->|"Endpoint, bucket, profile, trust path"| APP
    APP -->|"Spring Environment / SSL bundle"| SDK
    SDK -->|"TLS + auth + RBAC"| DB
```

Never route secrets through repos, CI logs, or image registries just to shorten deployment steps. Once a secret is read into process memory, anyone with host/container privileges can still access it; **Externalized Configuration reduces where secrets are distributed, not their presence in runtime memory**.

## 2. Distinguishing Connection Strings from Credentials

### 2.1. Choosing the Scheme by Environment

| Environment | Example Connection String | Accompanying Requirements |
| --- | --- | --- |
| Local Docker Couchbase Server, app on host | `couchbase://127.0.0.1` | Isolated/loopback lab only; 8091/11210/8093 and cluster initialized |
| Spring Boot in a container on the same Docker network | `couchbase://couchbase` | `couchbase` is the DNS service name; node advertises reachable addresses |
| Self-managed Enterprise with TLS | `couchbases://cb.internal.example` | TLS enabled on cluster, valid hostname in cert, trusted CA |
| Capella public | **`couchbases://...` string from Connect → SDK** | DNS SRV, TLS, public egress IP allowlist, cluster access credential |
| Capella private | **Private string provided by Capella** | Private DNS/routing/endpoint properly configured, TLS |

`couchbase://` typically uses the non-TLS protocol in labs. `couchbases://` enforces TLS on the client side; **never** switch it to `couchbase://` to bypass certificate errors. For Capella, endpoints can be discovered via **DNS SRV**; given a hostname without ports, the Java SDK locates the appropriate service nodes and ports. **Never guess a hostname from a bucket or username.**

### 2.2. Never Put Username/Password in the URI

**Do not do this:**

```text
couchbases://orders-api:<password>@cb.example.invalid
```

The example above is an anti-pattern; do not use `user:password@...` as a Couchbase SDK connection string. Pass a **connection string containing only valid addresses and SDK parameters**, keeping username/password in separate config sources. URIs containing secrets easily leak through exceptions, startup logs, tracing, command history, or monitoring.

**Even without passwords in the URI**, cluster hostnames, query options, and private endpoint paths can still be internal infrastructure details. Log at the level of approved **environment aliases** and fingerprints rather than printing full endpoints into public logs.

### 2.3. Successful Bootstrap Is Not Enough

The Java SDK uses a seed address to fetch cluster topology and then connects to **Data/Query/Index service nodes**. If an app runs outside the Docker network while Couchbase advertises internal bridge IPs, the SDK can still time out even when Web Console port 8091 opens. That is a **DNS/NAT/alternate addresses** issue, not a password error.

Similarly, Capella returns network failures when the public egress IP is not yet in Allowed IP Addresses. Keep diagnostics strictly ordered: network/DNS → TLS → authentication → authorization/RBAC → bucket/collection/index → business logic.

Source: [Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html), [Capella — Connect](https://docs.couchbase.com/cloud/get-started/connect.html), [Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).

## 3. Shared Spring Boot Configuration Using Placeholders

With `spring-boot-starter-data-couchbase` and a compatible BOM, a safe `application.yml` looks like:

```yaml
# src/main/resources/application.yml
spring:
  application:
    name: orders-service
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

`${CB_...}` placeholders are resolved by Spring Boot from the configured environment/property sources. **Never set default passwords** like `${CB_APP_PASSWORD:admin123}`. When a required value is missing, startup or initialization of the bean needing it must **FAIL**; never fall back to Administrator.

### 3.1. Separating Common and Profile Configuration

```text
src/main/resources/
  application.yml          # Shared placeholders; no secrets
  application-local.yml    # Lab endpoints/buckets; no passwords
  application-staging.yml  # Non-secret staging overrides
  application-prod.yml     # Non-secret prod policies/timeouts
src/test/resources/
  application-test.yml     # Uses dedicated test credentials / cluster
```

Example **host-only lab** profile:

```yaml
# application-local.yml
spring:
  config:
    activate:
      on-profile: local
  couchbase:
    connection-string: ${CB_CONNECTION_STRING:couchbase://127.0.0.1}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME:training}
```

Only `connection-string` and the lab bucket have **non-secret defaults**. Username/password always come from separate secret/config sources. Never set `spring.profiles.active: local` in the shared base file to avoid activating it in production; choose profiles via deployment `SPRING_PROFILES_ACTIVE`.

Example `test` profile requiring dedicated variables:

```yaml
# src/test/resources/application-test.yml
spring:
  config:
    activate:
      on-profile: test
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET_NAME}
```

**Note:** a test profile does not automatically block access to prod. The CI runner must be granted network/credentials **only for the test environment**; mutating tests must have isolated fixtures and guards. Merely renaming variables to `CB_IT_*` while passing production secrets is unsafe.

### 3.2. Configuration Sources and Precedence

Spring Boot applies an ordered `PropertySource` hierarchy. Simplified view:

```text
application.yml inside JAR
   ↓
application-{profile}.yml inside JAR
   ↓
application.yml and profile files in external config location
   ↓
OS environment variables
   ↓
Java system properties / command-line arguments
   ↓
Test properties / DynamicPropertySource (in test contexts, per test rules)
```

**This is a simplified model**, not a replacement for Spring Boot's complete precedence list; `spring.config.import`, `configtree:`, `SPRING_APPLICATION_JSON`, and profile groups follow additional rules. For example, command-line `--spring.couchbase.password=...` normally overrides config files, yet **secrets should never be passed on the command line** because they leak through process listings, shell history, and audit/CI logs.

When using `spring.config.import`, imported configs can take precedence over the file declaring them; review **effective config** without printing secrets. For OS variables and placeholders, use consistent property names/relaxed binding and avoid conflicting dual declarations.

### 3.3. Fail-Closed and Early Checks

The application should treat missing or blatantly unsafe configuration as a deployment error, such as:

- Production using `couchbase://` when policy requires TLS.
- `CB_APP_USERNAME` set to `Administrator` or matching a migration/admin identity.
- A test job holding production credentials or endpoints.
- Missing password in the secret store or an empty certificate path.
- SSL trust config working only when hostname validation is disabled.

**Never log values to verify they were loaded.** You may log `hasCredential = true`, active profile, approved bucket name, and TLS status—never `CB_APP_PASSWORD`, the full `Environment`, private keys, or PEM contents.

Source: [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html), [Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html).

## 4. Environment Variables: Practical, Not a Secret Manager

Environment variables are convenient with IntelliJ, Gradle, Docker, and cloud runtimes. They are **not encrypted at rest or in process** and can be read via OS/container privileges, process inspection, diagnostic dumps, or orchestration tools.

### 4.1. Local Example via IDE or Terminal

On a developer machine, configure **variable names** in the Run Configuration:

```text
SPRING_PROFILES_ACTIVE=local
CB_CONNECTION_STRING=couchbase://127.0.0.1
CB_BUCKET_NAME=training
CB_APP_USERNAME=orders-api
CB_APP_PASSWORD=<value from password manager, never commit to Git>
```

This is an **illustrative table**, not a `.env` file to commit or a complete shell command. If the IDE stores values in shared project config files, move secrets into private user config or a secret provider. When running from a terminal, avoid putting real passwords directly in commands saved to history; in CI, use the platform's secret store with narrow job permissions.

### 4.2. Common Environment Exposure Surfaces

| Surface | Risk | Control |
| --- | --- | --- |
| `Dockerfile ENV`, `ARG` at build | Exposed via image layers/history/registries | Inject only at runtime; if build really needs a temporary secret, use the build system's secret mount |
| `docker compose config` | Can print interpolated values | Never paste output into CI logs or tickets |
| `ps`/command-line `-Dpassword=...` | Readable by OS users/agents | Never place secrets in process arguments |
| IDE/terminal history | Secrets accidentally persisted | Use secret prompts/providers and clear/rotate if exposed |
| Spring Actuator `/env`, `/configprops` | Can reveal config sources or sensitive data | Restrict endpoint access; verify sanitization for your version |
| Exception/diagnostic logs | URIs, headers, or contents printed on error | Redact and limit log levels/retention |
| Heap dump/core dump | Secrets reside in memory | Protect dumps, restrict download rights, short retention |

**Never run `printenv` or paste full configs into tickets** to prove environment variables exist: print only the **list of set variable names**, never their values.

## 5. Mounted Secrets and Spring Boot `configtree:`

When the platform provides secrets as **files in a volume**, Spring Boot can read them via `configtree:`. Each file's contents become a property value. This avoids attaching every secret to environment variables, though **volume read permissions, encryption at rest, and host access still require controls**.

### 5.1. An Alternative to `CB_APP_PASSWORD`

On the runtime, a directory can be mounted as:

```text
/run/secrets/couchbase/
  spring.couchbase.username
  spring.couchbase.password
```

Each file holds the bound value; filenames with dots are valid with `configtree:`. When using this pattern, create a **dedicated config branch for mounted-secret deployments** instead of also requiring `CB_APP_USERNAME` and `CB_APP_PASSWORD`:

```yaml
# Example application-secrets.yml for the same application,
# activated only via an explicitly defined deployment profile.
spring:
  config:
    import: "configtree:/run/secrets/couchbase/"
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

**Requirement:** Do not simultaneously import the directory above while leaving a mandatory `spring.couchbase.password: ${CB_APP_PASSWORD}` in the base file without testing precedence. Which source wins depends on property precedence; intentionally design **one active credential source** and check presence in a redacted way. For production, do not add `optional:` to `configtree:` if a missing volume must fail startup.

Mounted secrets do not have to be named `spring.couchbase.password`; they could be named `CB_APP_PASSWORD` and referenced via placeholder, provided you verify Spring Environment resolves filenames and placeholders cleanly. Direct property-name files typically involve fewer indirection layers.

### 5.2. Docker Compose: Local Secret Files Are Still Plaintext

Compose can mount a local file under `/run/secrets/...`. Example **config snippet** (not a full Compose file):

```yaml
services:
  app:
    image: orders-service:dev
    environment:
      SPRING_PROFILES_ACTIVE: compose-secrets
      CB_CONNECTION_STRING: couchbase://couchbase
      CB_BUCKET_NAME: training
    secrets:
      - source: couchbase_username
        target: spring.couchbase.username
      - source: couchbase_password
        target: spring.couchbase.password

secrets:
  couchbase_username:
    file: ./local-private/couchbase-username.txt
  couchbase_password:
    file: ./local-private/couchbase-password.txt
```

In this snippet, secret targets default to `/run/secrets/`. Therefore the Compose example uses a **separate `compose-secrets` profile** with `application-compose-secrets.yml`:

```yaml
# src/main/resources/application-compose-secrets.yml
spring:
  config:
    import: "configtree:/run/secrets/"
```

The `secrets` profile in Sections 5.1/5.3 targets Kubernetes's `/run/secrets/couchbase/` mount. **The two mount paths differ; do not share one configtree path if the files do not reside there.** In both cases, test effective config without revealing secrets and avoid conflicting password placeholders in base config.

**Security warning:** Docker Compose `secrets: file:` on a dev host **does not encrypt the source file at rest**. `./local-private/*.txt` is plaintext on the host; put it in `.gitignore`, restrict ACLs, never share it, and exclude it from public backups/sync. Production should use a secret manager or controlled platform secret injection.

### 5.3. Kubernetes: Mounting a Secret as a Volume

Example **Pod/Deployment spec snippet**:

```yaml
spec:
  containers:
    - name: orders-service
      image: registry.example.invalid/orders-service:<immutable-image-tag>
      volumeMounts:
        - name: couchbase-credentials
          mountPath: /run/secrets/couchbase
          readOnly: true
      env:
        - name: SPRING_PROFILES_ACTIVE
          value: secrets
  volumes:
    - name: couchbase-credentials
      secret:
        secretName: orders-couchbase-credentials
```

The Kubernetes Secret `orders-couchbase-credentials` must be created **beforehand** via a secure workflow with keys `spring.couchbase.username` and `spring.couchbase.password`. **Never commit a Kubernetes Secret YAML containing base64 `data:` values**: base64 is encoding, **not encryption**. Secure etcd encryption at rest, namespace RBAC, service accounts, `get/list/watch secrets` permissions, admission policies, and volume mounts. Consider CSI Secret Store or External Secrets Operator when integrating with a vault or cloud secret provider.

In Kubernetes, updates to a volume-mounted Secret eventually propagate to the mounted files (unless mounted via `subPath`, etc.), yet **the Java SDK application does not automatically reload passwords or TLS trust** merely because file bytes changed. Plan rollouts/connection recreation and test in practice.

Source: [Spring Boot — Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree), [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 6. TLS and Certificates: Who Authenticates Whom?

**TLS** protects data in transit and lets the client verify the genuine Couchbase Server via certificate chain and hostname checks. **Username/password** or **client certificate authentication** proves the application's identity to the Server. The two mechanisms have distinct responsibilities:

```mermaid
sequenceDiagram
    participant App as Spring Boot / Java SDK
    participant Server as Couchbase Server / Capella
    App->>Server: Connect couchbases:// (TLS ClientHello)
    Server-->>App: Server certificate chain
    Note over App: Verify CA/trust, expiry, hostname/SAN
    opt Server configured for client certificate auth
      Server->>App: Request client certificate
      App-->>Server: Client certificate + proof of private key
      Note over Server: Verify cert, extract identity, enforce RBAC
    end
    opt Authenticating via username/password instead of client certificate
      App->>Server: Authenticate account over TLS
      Note over Server: Verify credential and RBAC
    end
    App->>Server: KV GET / SQL++ SELECT
    Server-->>App: Result or error
```

| TLS Material | Contains | Used By | Store as Secret? |
| --- | --- | --- | --- |
| **Server certificate** | Public key, hostname/SAN, validity, issuer | Sent by Server; verified by client | **No**, but CA/hostname must be verified |
| **Root/intermediate CA certificate** | Public key + CA details | Client truststore to verify server; Server truststore to verify client cert | Not a secret; must come from a verified source |
| **Server private key** | Private key signing Server handshake | Managed by cluster/operator or Capella service | **Yes**; never given to Spring Boot clients |
| **Client certificate** | CA-signed client identity | Sent by app when Server requests client-cert auth | Public cert; limit identity exposure |
| **Client private key** | Private key matching client certificate | App proves possession during mTLS | **Yes**; protect strictly |
| **Keystore/truststore password** | Password protecting store if applicable | App when loading store | **Yes** |

### 6.1. Capella: Use Built-in CA When Appropriate

Modern Java SDKs **bundle Capella's standard root certificates**; in standard setups, it is enough to configure:

```text
CB_CONNECTION_STRING=couchbases://<endpoint-provided-by-Capella-Connect>
CB_APP_USERNAME=<cluster-access-credential>
CB_APP_PASSWORD=<secret-from-vault>
```

**No extra root certificate import is required if the SDK supports it and the cluster uses the standard CA.** The Capella Console also provides the root certificate under security certificates for special trust cases, non-SDK clients, or custom environments. When downloading, verify the exact **cluster and trusted source**; Capella provides an X.509 `.txt` file that can be saved as `.pem`/`.crt` if needed.

If you configure custom trust material that **replaces** the default store, you might accidentally drop the Capella CA already trusted by the SDK. **Do not add a custom SSL bundle unnecessarily**; test `couchbases://` with a compatible SDK version first, and only configure a custom CA based on observed errors.

Source: [Java SDK — Managing Connections / Secure Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html), [Capella — Root Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html).

### 6.2. Self-Managed Enterprise: Custom CA or JVM Truststore

When the Server uses a certificate signed by a **CA trusted by the JVM**, Couchbase Java SDK **3.4+** can verify it via the JVM truststore without custom `securityConfig`. For internal/self-signed CAs not trusted by the JVM, you must **verify the CA certificate source** and supply trust properly. Options include:

1. Adding the CA to the JVM truststore via platform procedures, or
2. Configuring a dedicated SSL bundle/trust for Couchbase connections, or
3. Using a Java SDK customizer to specify trust certificates/managers per version.

**Never copy the Server's private key to the client.** The application only needs the public **CA trust anchor** and its own credentials (password or client certificate + private key, if required by Server).

When connecting via hostname `cb.internal.example`, the certificate must match the hostname/SAN checked by the SDK. Trusting a CA does not fix a **hostname mismatch**. Under Docker/NAT, the SDK may discover additional node names; all client-facing addresses must align with both networking and certificates so no single node fails TLS.

## 7. Configuring SSL Bundles in Spring Boot

Spring Boot supports **SSL bundles** for multiple client connections, including Couchbase in versions supporting `spring.couchbase.env.ssl.bundle`. Use only when your project's Spring Boot and Couchbase Java SDK versions support these properties.

### 7.1. Using a PEM CA Certificate for Self-Managed Couchbase Server

Suppose the platform mounted a **public, source-verified CA file** at `/etc/certs/couchbase/ca.pem`, separate from username/password files:

```yaml
# TLS configuration for Couchbase Server Enterprise with a custom CA.
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
    env:
      ssl:
        enabled: true
        bundle: couchbase-trust
  ssl:
    bundle:
      pem:
        couchbase-trust:
          truststore:
            certificate: "file:/etc/certs/couchbase/ca.pem"
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

In this environment, `CB_CONNECTION_STRING` must point to a cluster **actually configured for TLS**, such as `couchbases://cb.internal.example`. A PEM truststore only specifies which server is trusted; it is **not** a client certificate and does **not** replace `CB_APP_USERNAME`/`CB_APP_PASSWORD`. If using Capella with the standard CA, **do not add** this bundle block yourself.

**If another profile sets `spring.couchbase.env.ssl.enabled: false`**, remove the conflicting override. Prefer the `couchbases://` scheme as the explicit TLS indicator per the Java SDK. Never use `http://`/`https://` as a Couchbase connection string.

### 7.2. Using a PKCS12/JKS Truststore When Required by Organization Policy

Suppose the platform created a truststore containing the valid CA on a mounted volume:

```yaml
spring:
  ssl:
    bundle:
      jks:
        couchbase-trust:
          truststore:
            location: "file:/etc/certs/couchbase/truststore.p12"
            password: ${CB_TRUSTSTORE_PASSWORD}
            type: PKCS12
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
    env:
      ssl:
        enabled: true
        bundle: couchbase-trust
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

`CB_TRUSTSTORE_PASSWORD` is the **password to open the truststore**, distinct from `CB_APP_PASSWORD` used to authenticate to Couchbase. Never reuse passwords across secret types. If the truststore does not require a password in your actual format/setup, do not invent a dummy password in source; consult the SSL bundle documentation.

**Config note:** The PEM and JKS examples above are **two mutually exclusive alternatives**; do not declare two bundles with the same name in one app and leave precedence to chance. When using SSL bundles, verify certificate chains, hostnames, file read permissions, and Boot version. During **multi-CA rotation overlaps**, build the truststore/bundle with the approved set of CAs rather than pinning a single soon-to-expire leaf certificate.

Source: [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html), [Spring Boot — Couchbase SSL Bundles](https://docs.spring.io/spring-boot/reference/data/nosql.html).

## 8. Use Client Certificate/Private Key Only When Required by Server

Couchbase Server supports **X.509 client-certificate authentication** when properly configured. In this mode, the **client proves its identity using a certificate + private key**, in addition to verifying the server. This differs from standard TLS with username/password:

| Mode | App Verifies Server With | Server Authenticates App With |
| --- | --- | --- |
| Standard TLS + password | Server certificate/CA trust | Username/password |
| TLS + client certificate authentication | Server certificate/CA trust | Certificate whose identity Server maps to user/RBAC + proof of private key |

Do not try to "enable mTLS" just by sending an arbitrary certificate; the Server must trust the CA signing the client certificate, map an identity from the certificate, and assign matching RBAC. Couchbase passwords and client private keys are **two distinct authentication methods**, not normally configured simultaneously.

### 8.1. PEM Certificate Authentication (An Alternative Configuration)

Spring Boot supports PEM authentication properties when both Server and app actively adopt this mechanism:

```yaml
# Use only if the server is configured for client-certificate authentication.
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    env:
      ssl:
        enabled: true
        bundle: couchbase-trust
    authentication:
      pem:
        certificates: "file:/run/secrets/couchbase-client/client.crt"
        private-key: "file:/run/secrets/couchbase-client/client.key"
  ssl:
    bundle:
      pem:
        couchbase-trust:
          truststore:
            certificate: "file:/etc/certs/couchbase/ca.pem"
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

**Do not add `spring.couchbase.username/password` to the same example** when authenticating via PEM client certificates. `client.key` is a secret and must be mounted with minimal permissions; `client.crt` is a public certificate yet still an identity to govern. This example applies to **self-managed Couchbase Server with client-certificate auth enabled**, not by default to Capella cluster access credentials.

### 8.2. JKS/PKCS12 Containing Client Identity

If the platform team supplies a **keystore holding the client certificate and private key**, Spring Boot provides:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    env:
      ssl:
        enabled: true
    authentication:
      jks:
        location: "file:/run/secrets/couchbase-client/client-identity.p12"
        password: ${CB_CLIENT_KEYSTORE_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

If the Server CA is not in the JVM truststore, also add a **truststore/SSL bundle** as in Section 7.2; a **client identity** keystore does not imply a **trusted CA**. Keystore passwords are separate secrets. Verify PKCS12/JKS format and alias compatibility with your Boot/SDK version before deploying.

### 8.3. Forbidden Unsafe TLS "Fixes"

- Never disable certificate validation, hostname verification, or install a `trust-all TrustManager`.
- Never switch from `couchbases://` to `couchbase://` just because `SSLHandshakeException` occurred.
- Never place the Server private key or CA private signing key inside an application image or secret volume.
- Never hardcode `-----BEGIN PRIVATE KEY-----` contents in source code, tickets, or logs.
- Never work around a DNS-mismatched certificate by calling another IP absent from SANs.
- Never confuse an expired TLS certificate with a rejected password/user; inspect exception chains, cert validity, and networking.

Source: [Couchbase Java SDK — Authentication](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html), [Couchbase Server — Configure Client Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-client-certificates.html), [Spring Boot — Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).

## 9. Separating Secrets by Role and Environment

Least-privilege design for each identity:

| Account/Secret | Where It May Exist | Permissions in Couchbase | Should Not Have |
| --- | --- | --- | --- |
| `orders-api-local` | Dev machine/lab secret store | Only KV/SQL++ operations needed for `training.commerce.orders` | Full Admin in app |
| `orders-api-staging` | Staging secret namespace | App data permissions on staging bucket | Prod bucket or credentials |
| `orders-api-prod` | Production vault and authorized runtime pods | KV Data Reader/Writer, Query Select when needed, exact collection | User Admin, Manage Index, Bucket Admin |
| `orders-migrator-prod` | Approved migration job | Schema/index DDL on approved resources | Persistent mount in API pods |
| `security-operator` | Audited identity management system | Manage users/roles per assigned duties | Used as API fallback password |
| `client-key-orders-prod` | Secret store/HSM, matching TLS-auth workload | Only this service's X.509 identity | Sharing private key across services/clusters |

**Granting DB permissions is distinct from storing secrets.** A secret manager can issue a valid password, yet the user still needs RBAC for the exact operations and collections. On Enterprise/Capella, separate `data_reader`/`data_writer` (KV) from `query_select` (SQL++); index provisioning requires separate roles. Community Edition has a restricted role set; never use admin as a production workaround.

### 9.1. Why Aren't `_class` and Metadata Secrets?

Spring Data Couchbase may write entity type metadata (`_class`), document IDs, CAS/`@Version`, and expiry. These are **not passwords or TLS certificates**; however, document bodies and metadata can contain PII, session tokens, or sensitive business fields. Never dump raw JSON just to debug secret config. In a sessions collection, stored tokens/refresh tokens are **sensitive data requiring protection**; TTL does not replace encryption/authorization and does not prevent reads before expiration.

### 9.2. Connecting Does Not Grant Elevated Privileges

Connecting successfully over `couchbases://` does not prove a user can run `findByStatus`, `@Query`, CAS mutations, transactions, or SQL++ queries via the Index Service. TLS verifies the Server and protects transport; RBAC governs allowed operations; indexes, consistency, and topology determine correctness and performance.

## 10. Rotating Passwords Without Sharing the Administrator Account

Changing a password on a cluster is a **secret distribution change**. Operators must know **who is using the old secret** and whether clients must recreate connections. Merely editing an environment variable in a deployment does not guarantee every live Java SDK `Cluster` automatically re-authenticates with the new value.

### 10.1. Two-Credential A → B Model

When the environment allows creating two application accounts/credentials with equivalent roles:

```mermaid
flowchart LR
    A["A: existing credential"]
    B["Provision B: new secret and narrow RBAC"]
    V["Canary verifies KV/SQL++ and DENY admin"]
    D["Roll out workloads to B"]
    I["Inventory consumers still on A"]
    R["Revoke A + audit"]
    A --> B --> V --> D --> I --> R
```

**Controlled procedure:**

1. **Inventory consumers of A:** API pods, batch jobs, cronjobs, CI jobs, automations, and any environment that might use the same credential. Record owners, TTL, and contacts.
2. **Create B:** strong random secret, never reusing passwords; grant narrow roles on the exact bucket/scope/collection currently required. If A had overly broad roles, design B with **only what is genuinely needed**, never blindly copying admin privileges.
3. **Provision secret B** in vault/secret manager for authorized workloads. Never send values over chat or shell history. Secret versions/aliases can help coordinate rollouts.
4. **Canary:** start one instance with B; verify `get(id)`, SQL++ `SELECT` if needed, and negative tests on another collection. Never write production documents merely to test a secret.
5. **Rollout:** update secret references or deployment revisions, restart connections/processes via the tested mechanism; monitor authentication failures, latency, error rates, and readiness.
6. **Verify all consumers:** never revoke A just because 12 API pods migrated while a weekly job still relies on A.
7. **Revoke/Delete A:** once no legitimate consumer remains or per incident response; verify A fails authentication while B keeps working, and record audit evidence.

**When two concurrent credentials are not possible:** plan a direct password change, coordinate rollout, and anticipate brief disruption. For **Capella**, changing Cluster Access Credential passwords requires **updating applications** to the new secret; deleting a credential can stop running apps. Never promise zero downtime without canary testing, rollback, and client-side coordination.

### 10.2. Does Rotating in a Secret Manager Auto-Update Connections?

No. Rotating a secret in Vault, Cloud Secret Manager, or a Kubernetes Secret **does not automatically force** an already-connected Couchbase Java SDK to re-read the password. Likewise, Spring Boot `@ConfigurationProperties` bound at startup may retain initial values. Verify in practice how:

- Secret volumes/env vars update or trigger a new deployment revision.
- The application re-reads values and when.
- `Cluster`/SDK connection pools re-authenticate, recreate, or restart across their lifecycle.
- Transitions affect background workers and in-flight requests/transactions.

Never call `Cluster.connect(...)` per **request** just to "always grab the latest password": that destroys connection pooling and causes load/timeouts. A **controlled rollout** is the standard safe approach.

### 10.3. Dynamic Short-Lived Credentials

Some organizations use **Vault** or secret providers supporting dynamic TTL-bound credentials. Couchbase Capella documents **HashiCorp Vault** integration for managing credentials and generating short-lived credentials. If used:

- Distinguish **database credential TTL** from **Couchbase document TTL**; they are completely different.
- Design secret lease renew/revoke and client refresh timing.
- Never allow a long-running transaction to outlive credential expiration without recovery handling.
- Scope Vault policies strictly to the exact service identity and cluster; never put a Vault root token in a container.

Source: [Capella — Manage Cluster Access Credentials](https://docs.couchbase.com/cloud/clusters/manage-database-users.html), [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 11. Rotating Certificates and Trust Chains

Certificates carry **notBefore/notAfter**, issuer, chain, key usage, SAN/hostname, and fingerprint. When a CA or Server certificate changes, clients can fail to connect if truststores are stale, even with valid usernames/passwords. Plan rotation before expiration or whenever private key compromise is suspected.

### 11.1. Order of Operations When Changing a CA

If an organization **proactively rotates a CA** for self-managed Couchbase Server, a standard sequence is:

1. **Inventory** nodes, hostnames/SANs, certificate chains, client apps, truststores, and JVM versions; verify the new CA is approved.
2. **Prepare client trust** containing **old CA + new CA** during the overlap window, if policy and tooling allow. Roll out clients pointing to the updated truststore before the Server switches to certificates signed solely by the new CA.
3. **Update Server/node certificates** following Couchbase's supported sequence; verify node-to-node trust, DNS/SANs, TLS ports, and cluster health.
4. **Canary test apps:** TLS handshake, KV read, SQL++ SELECT, and actual nodes/ports reached by the SDK—not just Web Console HTTPS.
5. **Monitor and roll out** all workloads, including batch/cron jobs and environments running custom Java JDKs/truststores.
6. **Remove the old CA** from truststores once no valid cert relies on it and the rollback window closes. Record expiry dates, fingerprints, owners, and change tickets.

**If a private key or CA is compromised:** the workflow differs from routine rotation; you may have to **revoke trust immediately**, issue new keypairs/certificates, and accept downtime to contain risk. Never prolong an overlap with a compromised CA just to avoid downtime.

### 11.2. Rotating Client Certificates / Private Keys

For X.509 client authentication:

- Generate a **new keypair** in the secret manager/HSM; never reuse the old private key.
- Issue a new client certificate with the identity/issuer/extensions configured as trusted on Couchbase Server and mapped to a user with matching RBAC.
- Deploy new `client.crt` and `client.key` to canary; verify the server trusts the client identity before full rollout.
- Once all workloads use the new key, disable/revoke the old key and certificate per certificate management policy.
- Ensure private key files have minimal read permissions and never appear in Docker images, configmaps, logs, or public snapshots.

**Do not mix them up:** `client.key` is not `ca.pem` and must never go into `truststore.certificate`. If you only need TLS + password, **do not** generate client certs/keys for every service unnecessarily.

### 11.3. Inspecting Public CA Info Without Printing Private Keys

With `openssl` and a public CA certificate delivered via a trusted channel:

```bash
openssl x509 \
  -in /etc/certs/couchbase/ca.pem \
  -noout -subject -issuer -dates -fingerprint -sha256
```

This command prints only **public certificate metadata**. Compare the SHA-256 fingerprint against the approved value via an **independent channel** (platform/security team). Computing a fingerprint from a downloaded file alone **does not prove** the file is the genuine CA without a trusted reference to compare against.

**Never run `openssl rsa -text` or print private keys** to debug in logs/tickets; doing so exposes the private key. Certificate chains must be verified in real TLS handshakes against the hostname, truststore, and SDK in use. Set expiration alerts well ahead of `notAfter`.

Source: [Couchbase Server — Configure Server Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-server-certificates.html), [Certificate Management API](https://docs.couchbase.com/server/current/rest-api/rest-certificate-management.html), [Couchbase Server — Certificates](https://docs.couchbase.com/server/current/learn/security/certificates.html).

## 12. Testing Connectivity with Real Credentials Without Printing Secrets

A secret-configuration test must confirm that **Spring Boot actually reads the secrets and the Java SDK uses them**, not merely that environment variables exist. At the same time, the probe should be **read-only** and avoid exposing names, data, or passwords.

### 12.1. Pre-Connection Environment Checks

Verify:

- The active Spring profile is `local`, `test`, `staging`, or `prod` matching the deployment contract.
- Variables/secret volumes exist with read permissions and are not mounted from the wrong namespace/cluster.
- `CB_APP_USERNAME` is **not Administrator**; provisioning/admin secrets are absent from runtime.
- Capella uses `couchbases://` and the exact hostname from Console; private/public endpoints and egress IP policies match.
- If using a custom CA, file paths/bundle names match, certificates are unexpired, and trust works.
- Bucket/scope/collection are provisioned with matching data/query RBAC; indexes are online when using derived queries.

**Never log** `spring.couchbase.password`, `CB_APP_PASSWORD`, `CB_CLIENT_KEYSTORE_PASSWORD`, or raw secret file contents. Log only boolean **present/missing** checks, approved environment labels, and redacted error codes.

### 12.2. Java SDK via Spring Boot: Read-Only KV

Example test using `@SpringBootTest` in an app with the Couchbase starter; `Cluster` is auto-configured by Spring Boot. Fixture `order::demo-1001` must exist in `training.commerce.orders` **in a dedicated lab/test environment**.

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class CouchbaseSecretConfigIT {

    @Autowired
    Cluster cluster;

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void canReadSeedWithoutLoggingCredentials() {
        // Run only against a test bucket provisioned per policy.
        assertEquals("it_orders", bucketName);
        var bucket = cluster.bucket(bucketName);
        bucket.waitUntilReady(Duration.ofSeconds(30));

        var orders = bucket.scope("commerce").collection("orders");
        var result = orders.get("order::it-1001");
        assertEquals("NEW", result.contentAsObject().getString("status"));
    }
}
```

**Important:** The test above activates `@ActiveProfiles("test")` and expects bucket `it_orders` with fixture `order::it-1001`. Provision fixtures beforehand; if the test fails due to a missing key, that alone does not prove the password is wrong. Check the true cause (network, TLS, authentication, RBAC, seed). Never point tests at production just to "have data available".

### 12.3. Read-Only SQL++ to Distinguish Roles

If the test account has **Query Select** on `it_orders.commerce.orders`, you can add a test method to the same class:

```java
@Test
void canQueryByIdWithoutRequiringAnIndex() {
    var result = cluster.query(
        "SELECT META(o).id AS docId, o.status " +
        "FROM `it_orders`.`commerce`.`orders` AS o " +
        "USE KEYS $id",
        com.couchbase.client.java.query.QueryOptions.queryOptions()
            .parameters(
                com.couchbase.client.java.json.JsonObject.create()
                    .put("id", "order::it-1001")
            )
    );
    assertEquals(1, result.rowsAsObject().size());
}
```

This is a **method snippet** to add inside `CouchbaseSecretConfigIT` (which already imports `@Test` and `assertEquals`), not a standalone class. `USE KEYS` needs no secondary index, making it ideal for separating **Query connectivity + authentication/authorization** from index state. If repositories use `findByStatus`, also verify indexes/`EXPLAIN` and real queries against Spring Data metadata.

**A PASS proves only the tested operations:** it does not prove write permissions, transaction metadata collections, client-certificate auth, or fault tolerance. For least privilege, add negative tests confirming the account **cannot** access other collections or manage indexes/users. Denial assertions must distinguish 403 authorization from `DocumentNotFound`/timeouts.

### 12.4. Testing Certificate Rotation on Canary

After rotating a CA or client certificate:

1. Canary loads the new secret bundle version and initializes connections.
2. Verify TLS handshake succeeds and certificate/SAN matches the target domain.
3. KV `get/exists` succeeds on valid fixtures.
4. SQL++ `SELECT ... USE KEYS` succeeds if the app has Query Select.
5. Verify the client does not accidentally trust an unapproved CA.
6. Roll out the same mechanism to app pods and batch jobs; remove the old CA/key only when policy allows.

**Never use `curl -k`, `openssl s_client -verify 0`, or trust-all code as PASS criteria.** They make connections "succeed" by skipping the very check you need to prove.

## 13. Troubleshooting Secret, Connection, and Certificate Issues

| Symptom | Possible Cause | Proper Fix |
| --- | --- | --- |
| App fails to start because `CB_APP_PASSWORD` is missing | Secret not injected, wrong profile, missing configtree path | Inspect secret provider/mount and effective properties **without printing values**; FAIL fast rather than adding a default password |
| Secret file exists yet Spring reports missing password | Filename is not `spring.couchbase.password`, wrong import path, precedence conflict | Check `spring.config.import`, filename, mountPath, profile, and read permissions |
| `AuthenticationFailureException` right after rotation | App instance/batch job still on A, B not provisioned/wrong roles | Inventory consumers, secret versions, and rollout; verify canary with new credential |
| Capella connection using `couchbase://` fails | Non-TLS scheme or invalid endpoint | Use `couchbases://` provided by Capella Connect |
| `SSLHandshakeException` due to unknown certificate | CA missing from truststore, bundle not loaded, incomplete certificate chain | Verify CA source, mount/truststore/SSL bundle, server certificate chain |
| TLS hostname mismatch | Connecting via IP/alias missing from SAN, Docker advertising different hostname | Use DNS hostname matching certificate and fix topology/alternate addresses properly |
| Certificate expired | Server/client certificate past `notAfter` | Issue new certificate/keypair and roll out; never disable validation |
| Client fails to connect after Server CA switch | Client does not trust new CA yet or old CA removed too early | Prepare trust overlap per policy, canary, and roll out in order |
| Java SDK has TLS yet `findByStatus` returns 403 | User lacks Query Select, or query touches another collection | Check RBAC and actual statement; TLS does not grant Query roles |
| KV works yet SQL++ times out | Query Service/port 8093 or 18093/network unreachable, or Query Service overloaded | Check service endpoints, firewall, topology; do not assume wrong password |
| `DocumentNotFoundException` during smoke test | Wrong fixture ID, wrong collection, TTL expired | Check seed via provisioner; do not treat as a certificate error |
| Secret visible in `docker compose config` | Compose interpolated env vars, CI logs overly broad | Stop logging resolved configs, tighten log access, rotate if exposed |
| Key leaked via image or Git | Secret in image layers/history/revision | Revoke/rotate immediately, audit access; clean sources/history per procedure |
| Conflicting basic password auth and client certificate config | Mixed two auth models without selecting one mode | Choose a Server-supported method, configure Boot cleanly, test identity/RBAC |
| CA truststore works on bootstrap yet second Query node fails | Inconsistent node cert/SAN/chain, SDK discovered different node address | Check every service node, SAN/CA, and advertised endpoints—not just bootstrap |
| Store password is correct yet app cannot read `.p12` | Wrong file permissions, path, format/alias | Check mount, process UID, format, truststore vs keystore, and Boot version |
| Transaction fails despite KV GET PASS | Missing Query/ATR metadata permissions, unsuitable topology/durability | Separate permission vs feature errors; never escalate to Admin or disable TLS |

### 13.1. Six-Step Investigation Workflow

1. **Right runtime?** Confirm active Spring profile, namespace, cluster alias, and bucket without logging secrets or sensitive URIs.
2. **Right network path?** DNS, advertised node addresses, Docker NAT, TCP/TLS ports, Capella Allowed IP for real public egress.
3. **Right TLS?** `couchbases://` where required, CA chain, hostname/SAN, certificate expiry, truststore/bundle, and SDK version.
4. **Right authentication?** App user or client-certificate identity, new vs old secret version; never test with admin instead.
5. **Right authorization/resource?** KV Data Reader/Writer, SQL++ Query Select, exact bucket/scope/collection, Index Service/online index for attribute queries.
6. **Right fixture/semantics?** Document ID, expiry, CAS, `_class` metadata, scan consistency, and transaction metadata collection.

**Discipline:** Retain error codes, timestamps, SDK/Server versions, and **redacted** context. A connection succeeding as Administrator does not prove app secrets work; a `SELECT` succeeding as admin does not prove runtime Query Select.

## 14. When a Secret or Private Key May Have Been Leaked

Scheduled rotation can include overlap windows. **A leaked secret/private key incident** requires containment-first response:

1. **Trigger incident response:** Identify which material leaked (app/admin password, Vault token, truststore password, client private key, or Server private key), environment, and effective privileges. Never copy secrets into tickets.
2. **Revoke or replace credentials rapidly** per security/on-call authority, coordinating potential disruption. Admin credentials or CA private keys take higher priority due to high blast radius.
3. **Shrink access surface:** Restrict networking, remove unnecessary broad roles, invalidate leaked credentials, and deploy new secrets/keypairs.
4. **Audit:** Review authentication attempts, role/user changes, bucket/index management, and potentially accessed sensitive data within available logs; never assume every KV GET is logged unless auditing is configured.
5. **Remediate leak sources:** Scrub secrets from CI configs, logs, container layers, Git history, snapshots, and dev laptops per policy. **Deleting plaintext in a later commit does not make an already-exposed secret safe.**
6. **Verify recovery:** Canary on B/new CA/new mTLS key succeeds, old secrets fail, no unintended roles remain, and monitoring shows no anomalous logins.
7. **Post-incident improvements:** Add secret scanning, pre-commit/CI checks, ownership tracking, and expiration/rotation schedules.

### 14.1. Different Exposures Require Different Responses

| Exposed Material | Impact Level | Primary Response |
| --- | --- | --- |
| Application password | Access within user's RBAC scope | Revoke/rotate user secret, review operations and data access |
| Admin/provisioner credential | Can alter roles/schemas/clusters, wide blast radius | High-priority incident, rotate secrets/roles, audit admin actions |
| Client private key | Can impersonate client certificate identity where Server trusts CA/maps user | Revoke cert/identity, generate new keypair, review server trust/roles |
| Server private key | Can impersonate Server if network/trust conditions are exploited | Issue new cert/key, coordinate Trust/CA and TLS migration |
| CA private signing key | Can sign forged certificates for any system trusting that CA | Replace trust anchor, revoke CA per policy, execute emergency rotation |
| Public CA certificate | Normally grants no impersonation power **without the private key** | Check integrity/source if tampered with; do not treat public CA exposure alone as a secret leak |

## 15. Practice Exercises and Scenario Questions

### Exercise 1 — Classifying Secrets

You have four files: `ca.pem`, `orders-client.key`, `orders-client.crt`, and `application-prod.yml` containing `CB_APP_PASSWORD` in plaintext. Which items are secrets and what must you do?

**Suggested answer:** `orders-client.key` is a private key and must live in a secret store/HSM or protected mount; the password in YAML is a secret and must be rotated if committed/exposed. `ca.pem` and `orders-client.crt` are public certificates, yet require source/integrity verification. Move the password to a secret manager and leave only a placeholder in `application-prod.yml`.

### Exercise 2 — Why Is TLS Not Enough?

An app connects to Capella via `couchbases://`, the TLS handshake succeeds, yet `findByStatus("NEW")` is denied permissions. Should a new CA trust be installed?

**Suggested answer:** There is no evidence of a certificate error. TLS already succeeded; check Query Select on the target collection, Query Service, the Spring Data-generated query, and indexes. A CA does not grant SQL++ permissions.

### Exercise 3 — Secrets in Docker Compose

A developer creates `./local-private/couchbase-password.txt` and declares `secrets: file:` in Compose. They claim that because it is called a "Docker Secret", the source file is completely encrypted and safe to commit to Git.

**Suggested answer:** False. With Compose file-backed secrets on a dev host, the source file remains plaintext. Put it in `.gitignore`, restrict ACLs, and do not log `docker compose config`. Production must use a secret manager or controlled platform secret system.

### Exercise 4 — Kubernetes Secrets Are Base64

A CI job stores a full `kind: Secret` manifest in the repo with base64 `data` fields. The team considers the encryption secure. Is that accurate?

**Suggested answer:** Base64 is **encoding**, not encryption. Protect the Secret source, etcd encryption at rest, RBAC/namespaces, CI IAM, secret manager/CSI, and mount permissions; never commit manifests containing real values to shared repos.

### Exercise 5 — Does Capella Require Manually Downloading Root Certs Everywhere?

An app team on a supported Java SDK 3.x using standard Capella `couchbases://` plans to manually download the public certificate and configure a custom truststore for every pod.

**Suggested answer:** Modern Java SDKs already trust standard Capella root certs; normally no custom truststore is required. Only use the certificate from Capella UI for special cases/non-SDK clients or real trust failures, and take care not to override the bundled CAs.

### Exercise 6 — Rotating a Password in the Secret Manager

The secret manager updated `CB_APP_PASSWORD` to a new version, yet Spring Boot pods still authenticate with the old password. Is the secret manager broken?

**Suggested answer:** Not necessarily. The secret store updated, yet running processes/JVMs/Spring Environments/SDKs may retain startup values; env vars also typically do not live-update in running containers. Execute a rollout/new connection lifecycle per runbook and monitor authentication failures.

### Exercise 7 — In What Order Should a CA Be Rotated?

A self-managed cluster is about to switch root CAs. Operations replaces Server certificates signed only by the new CA today and plans to update client truststores tomorrow. What is the risk?

**Suggested answer:** Applications can fail TLS handshakes during the gap. For normal rotation, deploy client trust for the new CA (plus old CA if policy allows) first, then switch Server certificates, canary, and finally remove the old CA when safe. If the old CA's private key was leaked, change the workflow to revoke rapidly while coordinating controlled downtime.

### Exercise 8 — mTLS vs. Truststore

You put `ca.pem` into `spring.couchbase.authentication.pem.private-key` and `client.key` into `truststore.certificate`, and the handshake fails. What is wrong?

**Suggested answer:** `ca.pem` is public CA trust, not a client private key; `client.key` is an identity-proving secret, not a public CA. If Server requires client-certificate auth, provide matching `client.crt` + `client.key`, while the truststore must hold the trusted Server public CA. Standard TLS + password does not require client certs.

### Exercise 9 — Valid CA Certificate, Wrong Hostname

The app connects to `couchbases://10.10.20.5`; Server returns a certificate with SAN `cb.internal.example` signed by a trusted internal CA. Can we disable hostname verification to get it working immediately?

**Suggested answer:** No. Use the DNS hostname matching the SAN or issue a certificate/advertised address suited to the topology; trusting the CA only verifies the signing chain, it does not make an IP match a hostname. Never disable verification.

### Exercise 10 — Startup Falling Back to Administrator

A service is missing `CB_APP_PASSWORD`, so someone adds fallback logic to an admin credential from `CB_ADMIN_PASSWORD`. What is the consequence?

**Suggested answer:** That creates a dangerous default privilege-escalation path. Missing config must fail startup, report credential status (without printing secrets), and let operators fix secret distribution. Admin/provisioner accounts must never be mounted into API runtimes.

### Exercise 11 — Good Secrets, Dangerous Pipeline

CI keeps production `CB_APP_PASSWORD` in a secret store, yet integration tests can run `UPSERT` against `orders_prod` and jobs print full `env` on failure. What needs fixing?

**Suggested answer:** Isolate test credentials and networking so tests **cannot** touch production; use `CB_IT_*` against an isolated bucket/cluster; prohibit printing full `env`, redact outputs, and use read-only smoke checks if production verification is needed. A secret manager **does not replace** RBAC and environment isolation.

## 16. Pre-Release GO / NO-GO Checklist

### Secret Configuration and Distribution

- [ ] No passwords, API tokens, client private keys, or keystore passwords in Git/JARs/images/CI logs/tickets.
- [ ] Application, migrator, and admin use distinct credentials; local/test/staging/prod are isolated.
- [ ] Spring Boot uses explicitly chosen placeholders or configtree/secret providers, with **no** default admin password.
- [ ] Secret volumes have verified mount paths, filenames, permissions, owners, and lifecycles.
- [ ] Secret providers grant read access only to workload identities that genuinely need them.
- [ ] `.env`, local password files, and debug dumps are excluded from Git and public backups/sync.
- [ ] Pre-commit/CI secret scanning and processes for false positives/historical leaks are in place.

### TLS and Certificates

- [ ] Capella uses `couchbases://` from Connect → SDK, with valid DNS SRV, TLS, and Allowed IP/public egress.
- [ ] Self-managed clusters enable TLS where required; certificate chains are trusted and hostnames/SANs match.
- [ ] For standard Capella Java SDK setups, no unnecessary custom truststore overrides are added.
- [ ] If using a custom CA, SSL bundle/truststore and paths are verified and certificates are unexpired.
- [ ] Client certificates/private keys exist only when Server configures X.509 auth; private key files never reside in images.
- [ ] No trust-all, disabled hostname verification, or `curl -k` in production connection paths.
- [ ] Certificate expiration monitoring and properly ordered CA/keypair rotation runbooks exist.

### Testing and Operations

- [ ] **KV** smoke test succeeds using the runtime user in an authorized environment.
- [ ] Separate **SQL++** smoke test succeeds if the app uses repository queries; Index Service/indexes verified as needed.
- [ ] Negative tests confirm the runtime user lacks admin, index DDL, and out-of-scope collection access.
- [ ] Application logs, Actuator, and error diagnostics never leak secrets or sensitive data.
- [ ] Consumer inventories, secret versions, owners, and A → B rotation runbooks exist; old credential revocation is verified.
- [ ] Tested `Cluster` restart/rollout on password/trust rotation; never assume file edits auto-reload the SDK.
- [ ] Tests/CI cannot mutate production via production credentials or network paths.
- [ ] Incident response plans cover leaked passwords, client private keys, and CA/server signing keys.

**GO** when credentials and trust material are delivered securely from protected sources, TLS/RBAC/KV/query tests meet requirements, and operations can rotate/revoke secrets without relying on administrative accounts inside apps. **NO-GO** when production has hardcoded passwords, uses `Administrator`, disables TLS validation, or a secret manager holds values while nobody knows which processes still hold stale secret versions.

## 17. Official References

1. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
2. [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html).
3. [Spring Boot — SSL Bundles (PEM/JKS)](https://docs.spring.io/spring-boot/reference/features/ssl.html).
4. [Spring Boot — Working with Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
5. [Couchbase Java SDK — Managing Connections / TLS](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
6. [Couchbase Java SDK — Authentication / Certificates](https://docs.couchbase.com/java-sdk/current/howtos/sdk-authentication.html).
7. [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html).
8. [Couchbase Server — Certificates](https://docs.couchbase.com/server/current/learn/security/certificates.html).
9. [Couchbase Server — Configure Server Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-server-certificates.html).
10. [Couchbase Server — Configure Client Certificates](https://docs.couchbase.com/server/current/manage/manage-security/configure-client-certificates.html).
11. [Couchbase Server — Certificate Management REST API](https://docs.couchbase.com/server/current/rest-api/rest-certificate-management.html).
12. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
13. [Couchbase Capella — Root Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html).
14. [Couchbase Capella — Cluster Access Credentials / Rotation](https://docs.couchbase.com/cloud/clusters/manage-database-users.html).
15. [Couchbase Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
16. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).
17. [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
18. [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).

## Summary

**Managing passwords, connection strings, and certificates via secret configuration** is not just replacing a hardcoded YAML password with an environment variable. Proper design classifies secrets and trust material, places secrets in an appropriate provider, separates application and admin privileges, ensures TLS/hostname/CA verification, and provides mechanisms to update SDK connections on rotation.

When done properly, Spring Data Couchbase can run identical code across local Docker, tests, and Capella; `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, CAS/TTL, transactions, and reactive APIs all obey RBAC data boundaries **without exposing passwords or private keys** in repositories, build artifacts, or logs.
