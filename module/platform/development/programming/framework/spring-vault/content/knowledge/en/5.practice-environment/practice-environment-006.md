# Preparing Certificates and Truststores for TLS Exercises

## 1. Objectives and Scope

In **Spring Vault**, Java applications call HashiCorp Vault through APIs such as **VaultTemplate** to read KV secrets, encrypt with Transit, request PKI certificates, and use tokens or leases. Before Vault receives a request and evaluates policies, the application must establish a connection to the **right Vault server**. When using HTTPS, this step depends on certificates, hostnames, and the TLS trust chain.

This lesson belongs to the **Practice Environment** chapter and guides you through preparing a **local CA**, a TLS certificate for the Vault server, and a **PKCS#12 truststore** for the JVM. We will run a **single-node non-dev** Vault with TLS to observe realistic failures such as untrusted CAs, hostname mismatches, expired certificates, and a sealed server. The exercise focuses on **server authentication via TLS**, which is distinct from the application logging into Vault with a token or AppRole.

After this lesson, you will be able to:

1. Distinguish between a **CA certificate**, **server certificate**, **private key**, **truststore**, and **keystore**.
2. Create a test CA and sign a server certificate with a **Subject Alternative Name (SAN)** matching the access address.
3. Configure Vault's HTTPS listener and verify it using **OpenSSL**, **curl**, and the Vault CLI.
4. Import the CA certificate into a **PKCS#12** truststore using **keytool**.
5. Configure the JVM so **VaultTemplate** trusts the Vault server while still using a least-privilege token.
6. Identify whether an error belongs to TLS, authentication, authorization, or Vault state; plan certificate rotation and integration testing.

**Limitations:** All commands are for a local lab using mock data. Self-signed CA keys, short-lived certificates, single-node storage, and manual entry of administrative credentials are strictly for learning environments. Real operations require CA management, private key protection, HA, backups, seal/unseal, auditing, certificate re-issuance workflows, and workload-scoped access control.

## 2. TLS Model and File Types

~~~mermaid
flowchart LR
    CA["Lab CA<br/>ca.crt / ca.key"] -->|"signs"| Cert["Vault server<br/>vault.crt / vault.key"]
    CA -->|"import CA cert"| Store["JVM truststore<br/>vault-truststore.p12"]
    Client["Java / VaultTemplate"] -->|"HTTPS, verify SAN<br/>and chain to CA"| Cert
    Client -->|"loads trust anchors"| Store
    Cert --> Vault["Vault listener :8200"]
    Client -. "after TLS: client token" .-> Vault
~~~

| Component | Used by | Sensitive secret? | Role |
| --- | --- | --- | --- |
| **ca.key** | CA administrator | **Yes, highly sensitive** | Signs test certificates |
| **ca.crt** | Clients and chain verifiers | No | Trusted root certificate (trust anchor) |
| **vault.key** | Vault server | **Yes** | Proves the server owns the private key matching its certificate |
| **vault.crt** | Vault server presented to clients | No | Server identity, SANs, validity period, and issuer info |
| **vault.csr** | Certificate signing step | Not a private key | Certificate Signing Request; only needed during issuance |
| **vault-truststore.p12** | JVM running Spring Vault | Integrity must be protected | Contains client-trusted CAs; does not need **ca.key** |
| **VAULT_TOKEN** | Vault client | **Yes** | Authenticates API requests after TLS is established |

A **truststore** answers "Which CA's signed certificates does the client trust?". A **keystore containing a private key** typically serves a TLS server or an mTLS client. A PKCS#12 file can hold both certificates and private keys, but the truststore in this lesson imports only **ca.crt**, never **ca.key** or **vault.key**.

Three essential checks in a Java TLS connection:

1. **Chain of trust:** the server certificate can be verified up to a CA in the truststore.
2. **Hostname/IP:** the host in the URL matches a **DNS** or **IP** entry in the certificate's SAN field.
3. **Validity:** the certificate is currently valid, allowed for **TLS server authentication**, and uses algorithms supported by the platform.

TLS does **not** automatically grant permission to read KV or decrypt with Transit. After the handshake, Vault still requires a token or auth method, then enforces policies on the target endpoint.

## 3. Preparing Directory Structure and Tools

Required tools:

- **OpenSSL** to generate keys, CSRs, sign, and inspect certificates; on Windows, you can run it in WSL/Git Bash with a suitable OpenSSL build.
- **JDK** providing **keytool** and a Java runtime for the application.
- **Docker Engine/Docker Desktop** and **Docker Compose v2** to run Vault.
- An available port **8200** on the host and a lab directory separate from your application source repository.

Expected layout to build:

~~~text
spring-vault-tls-lab/
├── compose.yaml
├── vault.hcl
├── tls/
│   ├── ca.cnf
│   ├── ca.key                 # private, DO NOT commit
│   ├── ca.crt
│   ├── vault.key              # private, DO NOT commit
│   ├── vault.csr
│   ├── server.ext
│   ├── vault.crt
│   └── vault-truststore.p12   # created in step 7
└── policies/
    └── lab-reader.hcl
~~~

The files will be generated in order throughout the lesson; they do not need to exist upfront. Create the **tls/** and **policies/** directories before running commands. **Do not commit** private keys, truststores, tokens, or Vault data directories; configure appropriate repository ignore rules. On Linux/macOS, restrict private key read permissions to the required account, e.g., **chmod 600 tls/ca.key**. For **vault.key**, ensure the user running the Vault process inside the container retains read access via proper owner/group/ACL—do not make it world-readable just to bypass permission errors. On Windows, check the equivalent ACLs. The Vault container only needs to **read** the server key, never the CA key.

In the commands below, all relative paths are from **spring-vault-tls-lab/**. For simplicity, the certificate includes **localhost** (access from the host) and **vault** (access between containers on the same Compose network); the local IP **127.0.0.1** is also included in the SAN.

## 4. Creating a Local CA for Learning

### 4.1. CA Private Key and Extension Configuration

Generate an RSA key for the CA:

~~~bash
openssl genrsa -out tls/ca.key 3072
~~~

Create **tls/ca.cnf**:

~~~ini
[req]
prompt = no
distinguished_name = dn
x509_extensions = v3_ca

[dn]
CN = Spring Vault Learning Lab CA

[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
~~~

Sign a self-signed root certificate for the CA, valid for 30 days:

~~~bash
openssl req -new -x509 -sha256 -days 30 -key tls/ca.key -out tls/ca.crt -config tls/ca.cnf
openssl x509 -in tls/ca.crt -noout -subject -issuer -dates
~~~

**ca.crt** is the public certificate Java will trust. **ca.key** is the CA's private key and must be kept isolated; if compromised, anyone holding it can sign forged certificates accepted by clients trusting this CA. Never mount **ca.key** into the Vault container or copy it into application JARs or images.

To identify the CA before importing, inspect its fingerprint:

~~~bash
openssl x509 -in tls/ca.crt -noout -fingerprint -sha256
openssl x509 -in tls/ca.crt -noout -text
~~~

In the lab, you verify the fingerprint of the CA file you just created. In real environments, verify CA fingerprints/chains through an out-of-band trusted channel rather than trusting a CA merely because it appeared on the network.

## 5. Creating a Server Certificate with Proper SANs

### 5.1. Server Key and CSR

Generate the Vault server's private key and signing request:

~~~bash
openssl genrsa -out tls/vault.key 3072
openssl req -new -sha256 -key tls/vault.key -out tls/vault.csr -subj "/CN=localhost"
~~~

**CN=localhost** in the CSR does not replace the SAN requirement. Modern clients inspect the certificate's SAN extension, especially when connecting by IP address.

Create **tls/server.ext**:

~~~ini
[server_cert]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @names

[names]
DNS.1 = localhost
DNS.2 = vault
IP.1 = 127.0.0.1
~~~

Meaning of the SAN entries:

| Called URL | Matching SAN value | Scenario |
| --- | --- | --- |
| **https://localhost:8200** | **DNS:localhost** | Java, curl, CLI on the host machine |
| **https://127.0.0.1:8200** | **IP:127.0.0.1** | Connecting via IPv4 loopback |
| **https://vault:8200** | **DNS:vault** | Java running in a container on the same Compose network |

If you later use **https://vault.example.internal:8200**, you must issue a certificate containing **DNS:vault.example.internal** in its SAN and ensure DNS resolves to the right server. Changing only the URL in Java does not make an old certificate valid for a new name.

### 5.2. Signing and Verifying the Server Certificate

~~~bash
openssl x509 -req -in tls/vault.csr -CA tls/ca.crt -CAkey tls/ca.key -CAcreateserial -out tls/vault.crt -days 7 -sha256 -extfile tls/server.ext -extensions server_cert
openssl verify -CAfile tls/ca.crt tls/vault.crt
openssl x509 -in tls/vault.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Expected **openssl verify** output is **tls/vault.crt: OK**. Verify the issuer is the lab CA, the SAN contains the three chosen entries, and the expiration dates are valid. If OpenSSL reports an error, do not start Vault until resolved; errors may stem from the wrong CA, mismatched key pairs, missing extensions, or corrupted files.

In operational environments, CAs are provisioned and governed through organizational or platform PKI workflows. Signing directly with **ca.key** in a lab directory is solely to let learners clearly see the chain of trust.

## 6. Starting Non-Dev Vault with HTTPS

To use the prepared certificate, configure Vault's TLS listener. This example uses **single-node file storage** to clearly observe init/unseal and persist state across restarts. This is a test environment, **not an HA/production configuration**.

### 6.1. Configuring `vault.hcl`

Create **vault.hcl**:

~~~hcl
ui = true
api_addr = "https://localhost:8200"

# Only to relax mlock privilege requirements in a lab container.
disable_mlock = true

storage "file" {
  path = "/vault/file"
}

listener "tcp" {
  address = "0.0.0.0:8200"
  tls_cert_file = "/vault/tls/vault.crt"
  tls_key_file = "/vault/tls/vault.key"
  tls_min_version = "tls12"
}
~~~

In the listener block, **0.0.0.0:8200** is the listen address *inside the container*. We will publish the port only to **127.0.0.1** on the host. **api_addr** here suits a single-node learning host; for multi-node clusters or reverse proxies, the advertised address and TLS/DNS setup must match the real topology.

### 6.2. Configuring Docker Compose

Create **compose.yaml**:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    cap_add:
      - IPC_LOCK
    command: server -config=/vault/config/vault.hcl
    environment:
      VAULT_ADDR: https://127.0.0.1:8200
      VAULT_CACERT: /vault/tls/ca.crt
    volumes:
      - ./vault.hcl:/vault/config/vault.hcl:ro
      - ./tls/ca.crt:/vault/tls/ca.crt:ro
      - ./tls/vault.crt:/vault/tls/vault.crt:ro
      - ./tls/vault.key:/vault/tls/vault.key:ro
      - vault-storage:/vault/file
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"

volumes:
  vault-storage:
~~~

**VAULT_CACERT** lets the **Vault CLI inside the container** trust the newly created CA; this variable does not add the CA to the JVM truststore. Compose mounts only **ca.crt**, **vault.crt**, and **vault.key** read-only, keeping **ca.key** out of the container. The server needs **vault.key** to serve TLS, not the CA private key. In real environments, the server key should also be protected by a secret/certificate management system with minimal read access.

Start the container:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 vault
~~~

If the container fails to start, check read permissions on **vault.key** and **vault.crt**, storage write permissions, HCL syntax, and Vault logs. When mounting shared directories from Windows or macOS, file/volume permissions can behave differently from Linux; verify in your active environment.

### 6.3. Non-Dev Init/Unseal

Check from the CLI inside the container:

~~~bash
docker compose exec -T vault vault status
~~~

An **uninitialized** non-dev Vault will not be ready. **vault status** may return a non-zero exit code when sealed or uninitialized; that is the expected initial state, not a TLS error.

Initialize **once** for a fresh lab; example using a Shamir seal with one share and a threshold of one (suitable only for a lab):

~~~bash
docker compose exec -T vault vault operator init -key-shares=1 -key-threshold=1
~~~

Vault prints **Unseal Key 1** and **Initial Root Token**. Keep them out of code, Git, and shared logs. Do not re-run **operator init** on an already initialized Vault; a Vault using a persistent volume retains state across **docker compose down** and **up**.

Unseal interactively in a terminal session:

~~~bash
docker compose exec vault vault operator unseal
docker compose exec vault vault status
~~~

Enter the unseal key when prompted by the CLI. Once unsealed, **Sealed: false**. In real non-dev Vault deployments, auto-unseal via a supported seal mechanism may be used; in that case, operations and recovery key management differ from this Shamir example.

To create lab data in later steps, log in interactively with the root token inside the container:

~~~bash
docker compose exec vault vault login
~~~

Enter the initial root token at the prompt. The Vault CLI may cache the token using the session/container token helper; never pass the token on the command line or save token helper files to Git. Subsequent admin commands assume the CLI inside the container can access the logged-in token; if the container is recreated and the token helper state is lost, log in again.

**Distinguishing three outcomes:** A successful HTTPS handshake only proves the TLS channel is established; **HTTP 501** may mean Vault is uninitialized, **503** means Vault is sealed; **403** from an API request typically relates to authentication/authorization. These are distinct failure layers.

## 7. Verifying TLS Before Running Java

### 7.1. Checking the Certificate with OpenSSL

From the lab directory on the host:

~~~bash
openssl s_client -connect localhost:8200 -servername localhost -CAfile tls/ca.crt -verify_return_error -verify_hostname localhost
~~~

Look for **Verify return code: 0 (ok)** and inspect subject, issuer, and validity dates in the output. Depending on your OpenSSL version, the command may stay open waiting for input; exit with Ctrl+C once inspected. **-servername** sends SNI; **-verify_hostname** validates the hostname, and **-CAfile** supplies the trusted CA. Running **openssl s_client** without explicit verify flags can mislead learners into thinking every certificate is valid.

For IP connections, verify the IP SAN:

~~~bash
openssl s_client -connect 127.0.0.1:8200 -CAfile tls/ca.crt -verify_return_error -verify_ip 127.0.0.1
~~~

Verification should succeed because the server certificate contains **IP:127.0.0.1** in its SAN. A URL using another hostname, such as **vault.example.internal**, will be rejected if that hostname is absent from the SAN.

### 7.2. Checking with `curl`

~~~bash
curl -i --cacert tls/ca.crt https://localhost:8200/v1/sys/health
curl -i --cacert tls/ca.crt https://127.0.0.1:8200/v1/sys/health
~~~

On Windows PowerShell 5.1, use **curl.exe** if **curl** is aliased to **Invoke-WebRequest**.

Read the result across two layers:

| Verification layer | What indicates success? | Failure examples |
| --- | --- | --- |
| TLS | curl accepts the CA chain, SAN name, and completes the HTTPS handshake | **SSL certificate problem**, name mismatch, expired certificate |
| Vault health | Vault returns an HTTP code reflecting its state | **501** uninitialized, **503** sealed, **200** active and unsealed |

For example: if Vault is uninitialized yet **curl --cacert** receives **HTTP 501**, that still proves *the HTTPS connection succeeded*. HTTP 501 is Vault's uninitialized status, not a CA error.

Do not use **curl -k** or **--insecure** to mark a TLS test as passing. Those flags skip server certificate verification, defeating the purpose of practicing truststores and SANs.

### 7.3. Checking with the Vault CLI on the Host

If the Vault CLI is installed on the host, configure **VAULT_ADDR** and **VAULT_CACERT**:

~~~bash
# Bash / zsh
export VAULT_ADDR="https://localhost:8200"
export VAULT_CACERT="$PWD/tls/ca.crt"
vault status
~~~

~~~powershell
# PowerShell
$env:VAULT_ADDR = "https://localhost:8200"
$env:VAULT_CACERT = (Resolve-Path "./tls/ca.crt").Path
vault status
~~~

If the CLI connects successfully and Vault is unsealed, **vault status** displays server details. **VAULT_CACERT** configures the **Vault CLI**; it does not automatically adjust CAs trusted by the JVM unless the application explicitly loads that variable.

## 8. Creating a PKCS#12 Truststore for the JVM

### 8.1. Importing the CA Certificate with `keytool`

The JVM needs to trust the CA used to sign **vault.crt**. Create **tls/vault-truststore.p12**:

~~~bash
keytool -importcert -trustcacerts -alias vault-lab-ca -file tls/ca.crt -keystore tls/vault-truststore.p12 -storetype PKCS12
~~~

**keytool** will prompt for a password for the new truststore and may ask you to confirm trusting the certificate; pick a lab password and confirm after checking the fingerprint. Avoid placing the password directly in **-storepass** inside command history.

Inspect the truststore contents:

~~~bash
keytool -list -v -keystore tls/vault-truststore.p12 -storetype PKCS12 -alias vault-lab-ca
~~~

Expected output includes alias **vault-lab-ca** and entry type **trustedCertEntry**, with subject/issuer/fingerprint matching **ca.crt**.

**Why import the CA instead of the server certificate?** Importing the CA lets the client trust valid server certificates issued by the same CA, including replacement certificates generated when server keys rotate. If you pin only the leaf certificate **vault.crt**, rotating the leaf certificate usually requires updating the truststore even though the CA did not change. In production, trust should be scoped to appropriate CAs—never blindly add a CA with overly broad issuance scope.

### 8.2. Reading a Truststore Does Not Mean Owning a Private Key

This lesson's truststore contains only **ca.crt**. The JVM **does not need** **vault.key** or **ca.key** to establish standard HTTPS. The Vault server sends its certificate chain and proves ownership of the leaf certificate's private key during the handshake; the JVM checks the chain and hostname against trusted CAs.

If a system requires **mutual TLS (mTLS)**, the client may need its own *client certificate + private key*, and Vault must be configured to accept/verify client certificates. That is a separate flow; **this lesson does not enable mTLS**. Trusting the server certificate does not replace Vault API credentials like AppRole or client tokens.

### 8.3. Configuring the Truststore for a Java Process

Example with a built application JAR and the JVM using the newly created truststore:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/absolute/path/to/tls/vault-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -Djavax.net.ssl.trustStorePassword=<lab-truststore-password> \
  -jar app.jar
~~~

On PowerShell, enter the command on one line or use the appropriate line continuation character. Replace the absolute path and password placeholder with your lab values; do not write commands containing real passwords into shared documentation. Some tools expose JVM arguments in process lists, logs, or monitoring systems. In real deployments, manage SSL configuration and credentials using platform mechanisms rather than embedding passwords in saved commands.

**Key points to understand about the JVM:**

- **javax.net.ssl.trustStore** is a file path *inside the JVM's execution environment*. If Java runs in a container, host paths do not automatically exist inside the container.
- **javax.net.ssl.trustStoreType=PKCS12** selects the truststore format matching the created file.
- These settings typically affect the **default SSLContext/JSSE trust managers** used by the application's HTTP client. If the application configures an HTTP client with a **custom SSLContext**, load the CA into that client's trust configuration.
- Selecting a custom truststore can change the set of CAs trusted across the JVM; other HTTPS endpoints called by the application must also be considered.
- Java 11+ generally supports PKCS#12; exact syntax and configuration in Spring Boot/Gradle/Maven depend on how you launch the app, because JVM options must reach the **actual Java process**, not just an outer shell wrapper.

If configuring via **JAVA_TOOL_OPTIONS** or platform runtime settings, check whether tooling logs parameter values. Never print truststore passwords or client tokens to the console when debugging.

## 9. Verifying with VaultTemplate and a Restricted Token

Only verify the Java layer after **curl** and the CLI confirm HTTPS works. This keeps certificate issues separate from code or policy issues.

### 9.1. Creating Test Data and Policy

Inside the initialized, unsealed non-dev Vault, logged in as the lab admin:

~~~bash
docker compose exec -T vault vault secrets enable -path=lab-kv kv-v2
docker compose exec -T vault vault kv put -mount=lab-kv apps/orders/config app_name=orders-api tls=enabled
docker compose exec -T vault vault kv get -mount=lab-kv apps/orders/config
~~~

Only enable **lab-kv/** if it does not already exist; re-running **kv put** adds another KV v2 version. Here **tls=enabled** is purely mock data to verify a successful read.

Create **policies/lab-reader.hcl**:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy and issue a short-lived token for Java:

~~~bash
docker compose cp policies/lab-reader.hcl vault:/tmp/lab-reader.hcl
docker compose exec -T vault vault policy write lab-reader /tmp/lab-reader.hcl
docker compose exec -T vault vault token create -policy=lab-reader -ttl=15m -field=token
~~~

The last command returns the application token. Store it temporarily in an environment variable on the machine running Java:

~~~bash
# Bash / zsh
export VAULT_ADDR="https://localhost:8200"
export VAULT_TOKEN="<newly-created-lab-reader-token>"
~~~

~~~powershell
# PowerShell
$env:VAULT_ADDR = "https://localhost:8200"
$env:VAULT_TOKEN = "<newly-created-lab-reader-token>"
~~~

Do not pass the **Initial Root Token** into the Java application. Even though TLS is working, Vault still enforces the **lab-reader** policy: this token can only read the sample secret and does not automatically gain KV write, Transit decrypt, or PKI issue permissions.

### 9.2. Java Smoke Test

The required library is **org.springframework.vault:spring-vault-core** with a version compatible with your project's Spring Framework/Spring Boot version. This example uses a static token to isolate HTTPS verification:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class TlsVaultSmokeTest {
    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");
        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "VAULT_ADDR and VAULT_TOKEN are required");
        }

        VaultTemplate template = new VaultTemplate(
                VaultEndpoint.from(URI.create(address)),
                new TokenAuthentication(token));

        Versioned<Map<String, Object>> version = template
                .opsForVersionedKeyValue("lab-kv")
                .get("apps/orders/config");

        if (version == null || version.getData() == null) {
            throw new IllegalStateException("No KV data returned");
        }
        // Only print field names, do not output secrets.
        System.out.println("Read fields: " + version.getData().keySet());
    }
}
~~~

Run the program with the truststore configured in step 8. Expected output is the field names **app_name** and **tls**, with no **SSLHandshakeException**. Spring Vault uses the HTTPS endpoint from **VAULT_ADDR** and the policy matching API path **lab-kv/data/apps/orders/config**.

Try changing the scheme to HTTP to verify this listener requires TLS, then restore HTTPS. Try using a token lacking the KV read policy: **the TLS connection still succeeds**, while Vault returns a permission error. These two tests separate **transport-channel** errors from **authorization** errors.

For long-term deployments, configure **ClientAuthentication** per workload (AppRole, Kubernetes, JWT/cloud auth depending on environment) and an appropriate **SessionManager** for token TTLs, renewal, and re-login. A truststore does not replace token or lease management; static KV v2 secrets do not generate dynamic leases when read either.

### 9.3. Java Running in a Container

If the Java application runs in Compose on the same network as Vault, do not use **https://localhost:8200** to reach Vault: **localhost** inside the Java container refers to the Java container itself. In this setup:

~~~text
On host machine:         VAULT_ADDR=https://localhost:8200
Inside Java container:   VAULT_ADDR=https://vault:8200
~~~

The certificate already includes **DNS:vault**, so the internal URL matches the SAN. Ensure the Java container can see **vault-truststore.p12** (via a volume or properly built image) and the JVM references the **path inside the container**. Host paths like **/absolute/path/to/tls/...** cannot be used verbatim for files not mounted into the container.

Do not bake truststores bundled with secret tokens into shared images. Public CA certificates can be distributed through trusted configuration mechanisms, whereas tokens/secret IDs require a dedicated secret-delivery channel.

## 10. Difference Between Vault Listener TLS and the PKI Secrets Engine

Vault can operate the **PKI secrets engine** to issue certificates to other applications. However, the HTTPS certificate serving **Vault's own listener** must already exist when Vault starts. This lesson uses an external CA to avoid a circular dependency: clients need HTTPS to call Vault, whereas requesting a certificate from Vault's PKI requires connecting to Vault first.

| Need | Related component | Notes |
| --- | --- | --- |
| Protecting Vault's HTTP API | **listener "tcp"** and server certificate | Clients need a CA truststore and matching SAN |
| Java verifying the Vault server | **JSSE truststore / SSLContext** | Configurable at JVM or HTTP client level |
| App logging into Vault | **AppRole/token/Kubernetes/JWT/...** | Happens after TLS is established |
| App calling Transit | **lab-transit/encrypt/...** and policy | TLS protects transport; Transit encrypts payloads using Vault-held keys |
| Vault issuing app certificates | **PKI secrets engine** and role/policy | A Vault workload API; does not automatically replace the listener certificate |
| mTLS client certificate (if enabled) | **client keypair + server trust config** | Distinct from a CA-only truststore used to verify the server |

When requesting PKI certificates via VaultTemplate or the Vault API, pay attention to **TTL**, role limits, private key protection, and issuing/deploying replacement certificates before expiration. **A certificate's TTL does not mean it can be arbitrarily extended with `vault lease renew`**.

## 11. Diagnosing Errors by Layer

| Symptom | Likely failing layer | How to verify |
| --- | --- | --- |
| **PKIX path building failed** / unable to find valid certification path | JVM does not trust the CA signing the server cert | Check truststore path, alias, fingerprint, and certificate chain |
| **No subject alternative DNS name matching...** | Hostname validation | Compare Java URL against SAN in **vault.crt** |
| **No subject alternative names matching IP address...** | IP SAN mismatch | Check **IP:127.0.0.1** or re-issue cert for the required IP |
| **CertificateExpiredException** | Expired certificate | **openssl x509 -noout -dates**, system clock |
| **Keystore was tampered with / password incorrect** or PKCS#12 load error | Truststore password/format | **keytool -list**, store type, file, and password |
| **Wrong version number**, handshake failure | HTTP/HTTPS mismatch or incompatible TLS protocol/cipher | Check URL scheme, listener, TLS settings, and client runtime |
| **Connection refused** / timeout | Network/process issue, before TLS starts | **docker compose ps**, port, Vault logs |
| **HTTP 501** | Vault uninitialized | **vault status**, initial **operator init** |
| **HTTP 503** | Vault sealed | **vault status**, unseal/auto-unseal |
| **HTTP 403** after successful TLS | Invalid token or missing policy permission | **vault token lookup**, KV v2 API path, policy |
| **HTTP 404** on a secret | Missing mount/key/version or wrong path | **vault secrets list**, **vault kv get -mount=...** |

With TLS, troubleshoot from the outside in: **DNS/port → handshake → CA chain → SAN → HTTP health → Vault token → policy/API path**. Never "fix" a **PKIX** error by disabling TLS verification; never "fix" a **403** by escalating to a root token in source code.

To inspect Java TLS behavior only when truly needed, enable **-Djavax.net.debug=ssl,handshake** during a single lab run and retain only the relevant snippet. TLS debug output can include extensive environment and certificate details; control log retention and avoid keeping it permanently enabled in operational environments.

## 12. Rotating Certificates and Cleaning Up the Lab

### 12.1. Renewing the Certificate Under the Same CA

The lab server certificate expires in 7 days and the CA in 30 days. Before expiration, you can generate a new server key/certificate, sign it with the still-valid CA, replace **vault.key/vault.crt** under a controlled process, and restart Vault in the **lab** so the listener loads the new certificate. Java's truststore usually **needs no changes** if the new certificate is signed by the same CA and retains matching SANs.

**Do not confuse replacing a leaf certificate with changing the CA.** When a CA is replaced, the new trust anchor must be distributed to every JVM/client with a proper transition window to avoid outages; to support both CAs during migration, import both trusted certificates into the truststore before retiring the old CA.

In real operations, certificate rotation planning must account for certificate reload support in your Vault version, reverse proxies/load balancers, rollout timing, HA, and rollback. Use a hard restart as in this lab only when you understand its availability impact.

### 12.2. Stopping the Lab

~~~bash
docker compose down
~~~

This stops and removes the Compose container and network, while by default **preserving the named volume `vault-storage`**. When recreating the container under the same Compose project and volume, non-dev Vault retains its initialized data; sealed/unsealed status depends on the seal mechanism and restart behavior. Do not assume you must run **operator init** again.

If you want a completely fresh lab, deliberately handle the old volume only after verifying the Compose project name and scope; deleting a volume can permanently destroy Vault data. Avoid running volume-deletion commands unless you are certain this is a mock-data lab.

Files such as **ca.key**, **vault.key**, the truststore, and tokens remain on the host even after containers stop. Protect or remove them according to your learning environment's data-handling practices; never push them to a repository to "save your lab work."

## 13. Exercises and Completion Criteria

**Exercise 1 — Chain of Trust.** Prove that **curl --cacert tls/ca.crt** and **openssl s_client -CAfile tls/ca.crt** verify Vault. Run curl without specifying a custom CA on a machine where the lab CA is not in the system trust store and compare the error. Explain why the OS might trust a CA while a separate application's JVM still does not.

**Exercise 2 — SAN and Hostname.** Test both **https://localhost:8200** and **https://127.0.0.1:8200**. Test another mock hostname not present in the SAN and verify that clients reject the name mismatch. Bash hint: try **curl --resolve wrong-vault.local:8200:127.0.0.1** over HTTPS; do not use **--insecure**.

**Exercise 3 — Truststore.** Import the CA into a PKCS#12 file using **keytool** and inspect its fingerprint. Run a Java smoke test with the valid truststore, then test a truststore that does not contain the lab CA to observe the verification failure. Never alter or delete a truststore used by real applications.

**Exercise 4 — Separating TLS from Vault Permissions.** With the valid truststore, run **VaultTemplate** using a token restricted to reading **lab-kv/data/apps/orders/config**. Confirm reading succeeds while writing the same key returns **403**. Swap in a token with no policies and explain why TLS still succeeds while the KV operation fails.

**Exercise 5 — Java Container.** Place a Java client on the same Compose network and connect to **https://vault:8200**. Explain why **localhost** inside the Java container does not reach Vault, how the **DNS:vault** SAN is matched, and where the truststore must be mounted for the JVM to find it.

**Exercise 6 — Lifecycle.** Explain what must change when replacing the server certificate with a new leaf issued by the **same CA**; what must change when replacing the **CA**; and why PKI issuance, token TTLs, and dynamic leases are separate mechanisms from the TLS handshake.

End-of-lesson checklist:

- [ ] Created a self-signed CA with **CA:TRUE** and kept **ca.key** outside the Vault container.
- [ ] Server certificate includes accurate **SAN** entries for **localhost**, **127.0.0.1**, and **vault**.
- [ ] Vault listens on HTTPS and **curl/openssl** verify the certificate without disabling TLS checks.
- [ ] Can distinguish health codes **501/503/200** from certificate errors and **403** policy errors.
- [ ] Created **vault-truststore.p12** containing **ca.crt**, and inspected its alias and fingerprint with **keytool**.
- [ ] Java/VaultTemplate reads KV v2 over HTTPS with a restricted token.
- [ ] Know how to configure endpoints and truststores accurately for apps running on the host and inside containers.
- [ ] Have a plan for handling expired certificates, CA rotation, token rotation, and private key protection.

**Expected takeaway:** You understand that Vault's HTTPS setup spans both server identity and client-side trust chains. When Spring Vault runs into trouble, you can independently isolate **TLS**, **Vault state**, **workload authentication**, **policies**, and **API paths**, instead of loosening secret permissions or disabling certificate verification to force requests to pass.
