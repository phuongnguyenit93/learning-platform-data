# Verifying Connectivity and Server State Before Running the Application

## 1. Why Check Vault Before Starting Java?

An application using **Spring Vault** can call HashiCorp Vault through **VaultTemplate** to read KV v2, perform Transit encryption, request PKI certificates, or work with tokens and leases. A failed call is not necessarily a Java code bug: Vault might not be running, DNS might not resolve, the certificate might be untrusted, the server might still be **sealed**, the token might be expired, or a policy might deny the exact endpoint.

In the **Practice Environment** chapter, we establish a **preflight** procedure: checking minimum prerequisites in order before starting or testing the application. This procedure must answer three questions:

1. **Are we connecting to the right Vault?** Verify endpoint, network, TLS, and server identity.
2. **Is Vault ready to serve?** Distinguish initialized, sealed/unsealed, active/standby, and the health endpoint.
3. **Can the application identity perform its required work?** Test using the workload's token/role against a business endpoint such as reading KV v2, instead of relying only on the root token.

After this lesson, you will be able to:

- Run checks across layers: **DNS/port → TLS → Vault health → authentication → authorization → business API**.
- Interpret HTTP statuses from **/v1/sys/health**, including standby and unsealed/sealed states.
- Use the Vault CLI, curl, and OpenSSL to separate server, TLS, and policy failures.
- Configure a **VaultTemplate** smoke test using a least-privilege token.
- Design liveness/readiness probes and decide between fail-fast or controlled degradation when Vault is unavailable.
- Write tests and alerts for connection loss, sealed state, expired tokens, wrong policies, and wrong certificates.

**Safety principle:** Use only mock data and mock credentials in the lab. Vault dev mode, fixed root tokens, and loopback HTTP are unsuitable for production. Never print tokens, secret IDs, unseal keys, passwords, or secret contents into application or CI logs.

## 2. Checking from the Outside In

Do not start by retrying **VaultTemplate** indefinitely. Isolate errors at the lowest layer first:

~~~mermaid
flowchart TB
    A["1. Right environment, URL, DNS, and port?"] --> B{"Does TCP/HTTP reach Vault?"}
    B -- "No" --> B1["Check container, DNS,<br/>firewall, port, proxy"]
    B -- "Yes" --> C{"2. If HTTPS:<br/>Valid CA, SAN, certificate?"}
    C -- "No" --> C1["Fix truststore / hostname / TLS"]
    C -- "Yes" --> D{"3. Vault initialized, unsealed,<br/>expected node role?"}
    D -- "No" --> D1["Operator init/unseal/HA<br/>procedure"]
    D -- "Yes" --> E{"4. Valid token/login?"}
    E -- "No" --> E1["Check auth method,<br/>TTL, identity, role binding"]
    E -- "Yes" --> F{"5. Policy allows<br/>business API?"}
    F -- "No" --> F1["Check API path,<br/>capabilities, mount, namespace"]
    F -- "Yes" --> G["6. Run Java smoke test<br/>and monitor readiness"]
~~~

| Layer | Inspection tools | Example failure outputs | Do not "fix" by |
| --- | --- | --- | --- |
| Address, network | Docker, DNS, TCP, curl | Connection refused, DNS not found, timeout | Editing Vault policy |
| TLS | curl with CA, OpenSSL, JVM truststore | PKIX, hostname mismatch, certificate expired | Disabling certificate verification |
| Vault status | **vault status**, **/v1/sys/health** | Uninitialized, sealed, lost quorum, standby | Immediately swapping client token |
| Authentication | Vault auth method, suitable token lookup | Token expired, AppRole secret ID exhausted | Using root token in the app |
| Authorization | Policies and business requests | 403 on KV data/Transit/PKI | Granting **\*** across whole mount |
| Data/API | CLI with right mount, version, role | 404, uncreated key/role | Infinite retries |

**Reaching port 8200 does not mean Vault is ready.** Conversely, a non-200 HTTP code is not necessarily a network error: Vault can return codes representing a healthy standby node.

## 3. Setting Up Local Vault to Observe States

### 3.1. Initializing a Reproducible Dev Server

The example requires Docker Engine or Docker Desktop, Docker Compose v2, and an unused host port **8200**. In a dedicated lab directory, create **compose.yaml**:

~~~yaml
services:
  vault:
    image: hashicorp/vault:1.19.0
    cap_add:
      - IPC_LOCK
    command: server -dev -dev-listen-address=0.0.0.0:8200
    environment:
      VAULT_ADDR: http://127.0.0.1:8200
      VAULT_DEV_ROOT_TOKEN_ID: dev-root-only
      VAULT_TOKEN: dev-root-only
    ports:
      - "127.0.0.1:8200:8200"
    restart: "no"
~~~

Run from the directory containing the Compose file:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 vault
docker compose exec -T vault vault status
~~~

Expected: dev server reports **Initialized: true**, **Sealed: false**. Vault dev mode automatically initializes and unseals; **never** extrapolate from that state that a non-dev Vault has persistent storage, HA, or TLS configured.

**docker compose exec -T vault vault ...** executes the Vault CLI inside the container, so installing the Vault CLI on the host is optional. The host port is published only on loopback **127.0.0.1**, while Vault listens on all interfaces **inside the container** so Docker can forward traffic.

**Warning:** **dev-root-only** is a predictable mock root token. It is strictly for creating lab fixtures and must never serve as Java's credential in staging/production. Permission tests must override it with a restricted token.

### 3.2. Creating a Business Endpoint for Smoke Testing

Before enabling a mount, list existing secrets engines:

~~~bash
docker compose exec -T vault vault secrets list -detailed
~~~

If **preflight-kv/** does not exist yet, create the KV v2 mount and mock data:

~~~bash
docker compose exec -T vault vault secrets enable -path=preflight-kv kv-v2
docker compose exec -T vault vault kv put -mount=preflight-kv apps/orders/config app_name=orders-training health_probe=ready
docker compose exec -T vault vault kv get -mount=preflight-kv apps/orders/config
~~~

Do not repeat **secrets enable** on an existing mount. Re-running **kv put** on a KV v2 key creates a **new version**, so know whether you are bootstrapping a clean lab or checking an already seeded lab. **preflight-kv/** is dedicated to this lesson; never use real secrets or another application's mount.

Checking mounts and keys verifies two independent layers: whether the server is ready, and whether required data has been seeded.

## 4. Checking Connectivity, DNS, and Network Scope

### 4.1. Determining `VAULT_ADDR` by Where the Client Runs

| Client location | Example address | Reason |
| --- | --- | --- |
| Vault CLI or Java **on host** | **http://127.0.0.1:8200** | Docker publishes the port to host loopback |
| CLI **inside the Vault container** | **http://127.0.0.1:8200** | The Vault container's own loopback |
| Java **in another container on the same Compose network** | **http://vault:8200** | Uses service DNS name **vault**, not the Java container's localhost |
| Java on a VM or Kubernetes | Platform-provisioned HTTPS hostname | Uses environment DNS/service discovery and networking |

Never use **localhost** inside a Java container to reach a separate Vault container. **127.0.0.1** always refers to the loopback interface of the **current network namespace**, not "the Docker host" in every context.

On the host machine, test:

~~~bash
curl -i http://127.0.0.1:8200/v1/sys/health
~~~

If Vault returns an HTTP response, connectivity across Docker port mapping works. On **connection refused**, check whether the container is running, port mappings match, and nothing else occupies port 8200:

~~~bash
docker compose ps
docker compose logs --tail=80 vault
~~~

**Connection timeout** and **connection refused** are distinct symptoms: a timeout can indicate network routing/firewall drops or an unresponsive service; refused usually means no listener exists at the target address and port. Neither proves a wrong token or policy.

### 4.2. Avoiding Connecting to the Wrong Environment

Before running the CLI or app, cross-check **scheme**, **host**, **port**, **Vault namespace if any**, **mount**, and **auth method** against the environment's config matrix. A syntactically valid URI pointing to the wrong Vault is still a serious error.

On Bash/zsh:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
printf 'Vault endpoint for this lab: %s\n' "$VAULT_ADDR"
~~~

On PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
Write-Output ("Vault endpoint for this lab: " + $env:VAULT_ADDR)
~~~

This prints only the **lab** endpoint, never tokens. When running integration tests with Testcontainers, the app must receive the dynamic host/port allocated by the test container, with zero automatic fallback to a learner's local Vault or production Vault.

## 5. Analyzing Server State with Vault CLI and Health API

### 5.1. Initialized, Sealed, and HA Roles

These concepts are not synonymous:

- **Initialized:** The Vault cluster has initialized its root key structure and required storage. Fresh non-dev Vaults start uninitialized; dev mode auto-initializes.
- **Sealed:** Vault lacks access to the key material needed to serve business APIs. Non-dev requires unseal or auto-unseal depending on configuration.
- **Unsealed:** Vault has unlocked its keys, though you must still verify node role, storage, quorum, and request readiness.
- **Active / standby:** In HA models, the active node serves primary operations; standby nodes take other roles per config and may forward or handle select requests depending on node type/features.
- **Healthy/ready:** An assessment *from the client's perspective* that a specific request can be served—not merely that the process is alive.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized: new non-dev cluster
    Uninitialized --> Sealed: operator init
    Sealed --> Unsealed: unseal / auto-unseal succeeds
    Unsealed --> Active: elected active
    Unsealed --> Standby: standby node
    Active --> Sealed: seal / lost unseal condition
    Standby --> Active: failover when HA conditions met
~~~

This state diagram illustrates a typical lifecycle; not every setup uses manual Shamir unsealing. A Raft cluster also requires quorum, storage, and healthy networking. An unsealed node that cannot serve APIs should not be marked ready solely from its unsealed state.

### 5.2. The `vault status` Command

Inside the lab container:

~~~bash
docker compose exec -T vault vault status
~~~

Or on a host with Vault CLI installed:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
vault status
~~~

**vault status** reports key fields including **Initialized**, **Sealed**, version, seal type, and HA info when applicable. It does not strictly need a client token for basic status, yet requires connectivity and valid TLS trust when the server uses HTTPS.

**Do not confuse a non-zero exit code from `vault status` with a connection error.** The Vault CLI uses exit codes to indicate sealed status or other conditions; read both the output and cause rather than blindly re-initializing a cluster just because the command exited non-zero.

### 5.3. `/v1/sys/health` Endpoint and HTTP Status Codes

~~~bash
curl -i http://127.0.0.1:8200/v1/sys/health
~~~

Common **default** status codes:

| HTTP status | Default meaning | How to interpret |
| --- | --- | --- |
| **200** | Active node and ready per health API | Safe to proceed to credential/business API checks |
| **429** | Standby node | Does not mean the service is dead; review traffic/failover policy |
| **472** | Disaster recovery secondary | DR role; does not serve business requests like active by default |
| **473** | Performance standby when supported by config/features | Status depends on deployment and request type |
| **501** | Vault uninitialized | Fresh cluster requires operator init procedure |
| **503** | Vault sealed | Needs unseal/auto-unseal or fixing seal backend |

Codes can be customized via health endpoint query parameters and vary by Vault version/features. Treat this table as a reference for **default codes**, not an immutable contract for every deployment. When configuring a load balancer, clarify whether the health check measures an **active node**, a **request-accepting node**, or **cluster-wide availability**.

Health API parameters such as **standbyok=true** may be used in some setups to treat standby nodes as acceptable. Do not add this flag indiscriminately: a standby node's ability to forward requests does not mean every app connection through a load balancer behaves as expected. Performance standby behavior also varies by configuration.

**Be careful with `curl --fail`:** This option makes curl exit with an error code on HTTP statuses such as 429, 501, or 503. When diagnosing server state, use **curl -i** to see the **actual HTTP status code** rather than assuming every non-200 result is a TCP/TLS failure.

### 5.4. Health Checks Do Not Replace Business Requests

An **HTTP 200** response from **/sys/health** does **not** prove:

- The client is using the workload's right token or AppRole.
- Policies permit **preflight-kv/data/apps/orders/config**.
- The KV v2 mount, key, and version exist.
- The needed Transit key and PKI role exist.
- The token has enough remaining TTL to serve the workload over its required window.

Pair the health endpoint with a **least-privilege smoke test**. Avoid sending the root token just to observe an HTTP 200.

## 6. Checking TLS on Non-Dev Vault

Local dev Vault defaults to HTTP, whereas operational Vault requires HTTPS with a trusted certificate and a hostname matching SANs. Preflight checks against staging or production endpoints must verify TLS **before** checking tokens or policies.

### 6.1. Checking CA and SANs with `curl`

With an illustrative server **https://vault.lab.internal:8200** and a CA supplied by the administrator via a trusted channel:

~~~bash
curl -i --cacert /path/to/vault-ca.pem \
  https://vault.lab.internal:8200/v1/sys/health
~~~

The address, CA, and file paths are placeholders; you cannot run this without a real TLS Vault server. **curl --cacert** verifies the certificate chain and hostname against the URL; for lab self-signed certificates, explicitly select the right CA rather than trusting system defaults.

On **certificate verify failed**, check whether the CA or chain is right, whether the server certificate is still valid, and whether SANs include **vault.lab.internal**. Never use **curl -k** or **--insecure** to force this check to pass; those flags disable server verification.

### 6.2. Independent Verification with OpenSSL

~~~bash
openssl s_client \
  -connect vault.lab.internal:8200 \
  -servername vault.lab.internal \
  -CAfile /path/to/vault-ca.pem \
  -verify_return_error \
  -verify_hostname vault.lab.internal
~~~

Look for **Verify return code: 0 (ok)** and inspect certificate SANs, issuer, and validity. **-servername** sends SNI; **-verify_hostname** validates the hostname. Never assume verification succeeded merely because OpenSSL printed a certificate.

If the URL uses an **IP address** instead of DNS, the server certificate requires an **IP** SAN entry, not merely a DNS SAN or Common Name. In Java, CA issues usually show up as **PKIX path building failed**, whereas wrong hostnames manifest as certificate/SAN mismatch errors.

### 6.3. Separating Vault CLI CA Settings from the JVM

The Vault CLI on the host may use:

~~~bash
export VAULT_ADDR="https://vault.lab.internal:8200"
export VAULT_CACERT="/path/to/vault-ca.pem"
vault status
~~~

**VAULT_CACERT** affects the Vault CLI and does not automatically configure the JSSE truststore for the JVM running Spring Vault. Java needs an appropriate truststore or HTTP client SSL configuration, such as a PKCS#12 file holding the trusted CA. The truststore path must exist **inside the JVM's runtime environment**; a path valid on the host may not exist inside a Java container.

Truststore passwords (when required), client tokens, and private keys must be distributed securely. Never put truststore passwords directly on command lines that may appear in shell history or process listings in real deployments.

## 7. Checking Tokens, Policies, and Business APIs

### 7.1. Using a Read-Only Policy Instead of the Root Token

Create **policies/** next to the Compose file and create **policies/preflight-reader.hcl**:

~~~hcl
path "preflight-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

Load the policy and create a short-lived token using the dev Vault admin CLI:

~~~bash
docker compose cp policies/preflight-reader.hcl vault:/tmp/preflight-reader.hcl
docker compose exec -T vault vault policy write preflight-reader /tmp/preflight-reader.hcl
docker compose exec -T vault vault policy read preflight-reader
docker compose exec -T vault vault token create -policy=preflight-reader -ttl=15m -field=token
~~~

The final command prints a **lab-only client token**. Do not place this token into Compose files, Java sources, or Git. In Bash/zsh, store the token in a terminal session variable:

~~~bash
export APP_VAULT_TOKEN="<newly-created-preflight-reader-token>"
~~~

PowerShell:

~~~powershell
$env:APP_VAULT_TOKEN = "<newly-created-preflight-reader-token>"
~~~

A token may also carry the **default policy** or other policies; when testing authorization, know the **exact effective policy set** on the token. Creating a token with root in the lab is a bootstrap step, not a sign that Java needs the root token.

### 7.2. Proving the Token Can Read the Required Secret

Compose sets the root token in the container environment. Therefore, **override `VAULT_TOKEN`** on every test command:

~~~bash
# Bash / zsh
docker compose exec -T -e "VAULT_TOKEN=$APP_VAULT_TOKEN" vault vault kv get -mount=preflight-kv apps/orders/config
docker compose exec -T -e "VAULT_TOKEN=$APP_VAULT_TOKEN" vault vault kv put -mount=preflight-kv apps/orders/config app_name=should-not-write
~~~

PowerShell equivalent:

~~~powershell
docker compose exec -T -e "VAULT_TOKEN=$env:APP_VAULT_TOKEN" vault vault kv get -mount=preflight-kv apps/orders/config
docker compose exec -T -e "VAULT_TOKEN=$env:APP_VAULT_TOKEN" vault vault kv put -mount=preflight-kv apps/orders/config app_name=should-not-write
~~~

Expected: **kv get** returns the seeded mock secret; **kv put** fails with **403 permission denied** because the token only has **read**. If the write succeeds, stop and check the token/policy: the request likely still used the root token or an overly broad token.

Path cross-reference:

| Call form | Exact value |
| --- | --- |
| KV v2 mount | **preflight-kv/** |
| Logical key | **apps/orders/config** |
| CLI read | **vault kv get -mount=preflight-kv apps/orders/config** |
| HTTP GET | **/v1/preflight-kv/data/apps/orders/config** |
| Vault policy | **path "preflight-kv/data/apps/orders/config"** |
| Spring Vault | **opsForVersionedKeyValue("preflight-kv").get("apps/orders/config")** |

For KV v2, the API path must include **data/**, whereas the logical key passed to **vault kv** or **opsForVersionedKeyValue** omits **data/**. Getting this segment wrong can cause **403/404** even when Vault health returns 200.

### 7.3. A Valid Token Does Not Imply Access to Every Endpoint

You can inspect the token with:

~~~bash
docker compose exec -T -e "VAULT_TOKEN=$APP_VAULT_TOKEN" vault vault token lookup
~~~

This usually shows **policies**, **ttl**, **renewable**, and metadata when the token is allowed to call **lookup-self**. If an organization strips the default policy or restricts lookup permissions, this check may be blocked; in that case, do not conclude the token is completely invalid solely from a lookup error. **The actual KV read request** is the decisive test for business functionality.

Distinguish:

- **Authentication:** the token is accepted by Vault, or the workload successfully logs in via AppRole/Kubernetes/JWT/cloud auth.
- **Authorization:** the token holds **read**, **update**, **create**, or other required capabilities on the exact API path.
- **Data availability:** the engine, logical key, and requested version actually exist.

For example, a valid token lacking permission on **preflight-kv/data/apps/orders/config** cannot read KV. A token authorized to read KV does not automatically gain access to **lab-transit/encrypt/...** or **lab-pki/issue/...** either.

### 7.4. Workload Auth Methods

Locally, manually issued tokens are quick diagnostic tools. In deployments, workload identity may authenticate via **AppRole**, **Kubernetes**, **JWT/OIDC**, or an appropriate cloud auth method:

~~~text
Workload identity
   -> auth/<mount>/login
   -> Vault client token with policies
   -> KV / Transit / PKI request
   -> Vault checks capabilities on specific path
~~~

With AppRole, **role_id + secret_id** are exchanged for a token; the secret ID has its own TTL and use limit. The resulting token has its own TTL/renewal policy and can expire or be revoked after login. Never embed an AppRole secret ID, root token, or unseal key in source code just to "check connectivity" at startup.

## 8. Minimal Smoke Test with Spring Vault

### 8.1. Connecting Java to the Right Endpoint

Once CLI checks pass, use **Spring Vault Core** (dependency **org.springframework.vault:spring-vault-core** at a version compatible with your project) to read the same KV v2 key.

Standalone Java example:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class VaultPreflightCheck {

    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("APP_VAULT_TOKEN");

        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "VAULT_ADDR and APP_VAULT_TOKEN are required");
        }
        URI uri = URI.create(address);
        if (uri.getHost() == null
                || (!"http".equalsIgnoreCase(uri.getScheme())
                    && !"https".equalsIgnoreCase(uri.getScheme()))) {
            throw new IllegalArgumentException("Invalid Vault URI");
        }

        VaultTemplate template = new VaultTemplate(
                VaultEndpoint.from(uri),
                new TokenAuthentication(token));

        Versioned<Map<String, Object>> result = template
                .opsForVersionedKeyValue("preflight-kv")
                .get("apps/orders/config");

        if (result == null || result.getData() == null) {
            throw new IllegalStateException(
                    "Preflight KV config is missing");
        }
        if (!"orders-training".equals(result.getData().get("app_name"))) {
            throw new IllegalStateException(
                    "Unexpected preflight dataset");
        }

        // Do not print secret values, raw Vault responses, or tokens.
        System.out.println("Vault preflight KV read: OK");
    }
}
~~~

This example uses **TokenAuthentication** to isolate connectivity/KV reading; it does **not** automatically renew tokens or re-authenticate. Long-running applications need **ClientAuthentication** and a **SessionManager** tailored to their auth method, TTL, and credential lifecycle.

On Bash/zsh, set the local Vault URI:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
# APP_VAULT_TOKEN was issued with the preflight-reader policy.
~~~

On PowerShell:

~~~powershell
$env:VAULT_ADDR = "http://127.0.0.1:8200"
# APP_VAULT_TOKEN was issued with the preflight-reader policy.
~~~

When networking, TLS (if HTTPS), Vault state, auth token, policy, and secret all align, the program prints **Vault preflight KV read: OK**. Remember that a root token or another endpoint can produce a "false pass"; use the exact restricted token tested in section 7.

### 8.2. With HTTPS, the JVM Needs a Matching Truststore

When a non-dev Vault uses a custom CA, the JVM must trust the CA that signed the server certificate and validate SANs against the hostname. Example configuration for a Java process via JVM properties (illustrative only):

~~~text
-Djavax.net.ssl.trustStore=/path/inside/runtime/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

When a password is required to load the truststore, supply it securely via runtime mechanisms; never commit passwords in scripts or config files. If Spring Vault uses an HTTP client with a **custom SSLContext**, configure the truststore on that client directly; JVM system properties do not automatically apply to every custom SSLContext.

A successful **Vault CLI** request with **VAULT_CACERT** does not mean Java trusts the CA. Before editing KV code, verify that `VaultTemplate` construction and the underlying HTTP client use the intended TLS configuration.

### 8.3. Smoke Tests Must Not Cause Unintended Side Effects

Startup preflight checks should **only read mock data or genuinely needed keys**. Never execute commands that create KV versions, issue PKI certificates, rotate Transit keys, or generate dynamic credentials just to test whether Vault is alive. Those operations allocate resources/leases and repeat on every pod restart or health check.

If an application does not need a specific secret for its core function, failing the entire startup when that secret is absent may be unnecessary. Conversely, if a secret is mandatory to protect data or authenticate to a database, "succeeding" startup and continuing without it causes runtime errors or security risks. Decide readiness strategy from business requirements.

## 9. Designing Fail-Fast, Readiness, and Liveness

### 9.1. Do Not Conflate the Three Check Goals

| Check | Question answered | How heavily should it depend on Vault? |
| --- | --- | --- |
| **Pre-deploy/start preflight** | Are environment, endpoint, TLS, Vault state, and credentials right? | Can probe deeply, including an authorized business read |
| **Readiness** | Can this instance accept Vault-dependent requests right now? | Based on core features, cache state, and recovery mechanisms |
| **Liveness** | Is the process stuck and in need of restart? | Should not directly depend on transient Vault availability |

If every instance's liveness probe calls Vault continuously and treats one timeout as a "dead process," a brief Vault hiccup can trigger a **restart storm** across all apps. Readiness should reflect ability to serve traffic, while liveness mainly confirms the process is healthy enough to recover.

### 9.2. Choosing Fail-Fast vs. Controlled Degradation

**Fail-fast fits when**:

- A secret mandatory for safe operation is missing.
- The server certificate cannot be verified or the app points to the wrong environment.
- The workload cannot obtain a token due to identity misconfiguration.
- A required policy is denied and the app has no valid fallback.

**Controlled degradation can fit when**:

- A secondary feature needs Vault while the rest of the service does not.
- The app already holds valid cached data within policy-allowed lifetimes.
- Credential refresh can retry within bounds without exposing or using expired credentials.

Never dump secrets from cache into logs to "work around" Vault errors. With dynamic credentials, track both external credential lifetimes and Vault leases rather than assuming cached values remain valid indefinitely.

### 9.3. Startup Preflight Pattern in Spring Boot

If business logic needs to verify a secret at startup, an **ApplicationRunner** can perform a known read. Example:

~~~java
import java.util.Map;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Component
@Profile("local")
public class LocalVaultStartupGate implements ApplicationRunner {

    private final VaultTemplate template;

    public LocalVaultStartupGate(VaultTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        Versioned<Map<String, Object>> result = template
                .opsForVersionedKeyValue("preflight-kv")
                .get("apps/orders/config");

        if (result == null || result.getData() == null) {
            throw new IllegalStateException(
                    "Required local Vault fixture is unavailable");
        }
    }
}
~~~

This is a **local-only example**, assuming the app already provides an environment-configured **VaultTemplate** bean. Throwing an exception from the runner fails Spring Boot startup, fitting a mandatory preflight gate. Never promote lab mounts/keys to production by removing **@Profile("local")** without designing dedicated configuration and readiness checks.

If the app reads multiple secrets, avoid running side-effect-heavy operations at startup. Define a minimal check set with sensible timeouts, measure latency, and bound retries so simultaneous rollouts do not spike load on Vault.

### 9.4. Health Probes Must Not Carry Broad Credentials

In deployment, load balancers or orchestrators may call Vault's **/sys/health** or the application's health endpoint. Never use a root token to poll health; the Health API is designed to report status without reading secrets.

If application readiness must confirm the workload can read a secret, perform a check scoped to the **workload's existing permissions**, with reasonable intervals, timeouts, and caching. Never grant **list**, **update**, **delete**, or admin Vault privileges solely to satisfy a health probe.

With HA Vault, deciding whether standby responses are acceptable depends on traffic architecture and proxy/load-balancer routing; never treat a 429 from a single standby node as proof that the whole cluster is down.

## 10. Interpreting Errors by Root Cause, Not Guesswork

| Symptom | Primary root-cause group | Verification direction |
| --- | --- | --- |
| **Connection refused** | Container/listener not running or wrong host/port | **docker compose ps**, Vault logs, `VAULT_ADDR` |
| **Timeout** | DNS, firewall, network policy, overloaded Vault, or network drop | Test host/port, logs, network metrics |
| **SSLHandshakeException / PKIX** | JVM untrusted CA or invalid chain | Truststore, certificate issuer/chain |
| **Hostname mismatch** | URL does not match SAN | DNS/IP in URL vs. certificate SAN |
| **HTTP 501** from health | Vault uninitialized | Operator `init` procedure by admin |
| **HTTP 503** from health | Vault sealed | Operator unseal/auto-unseal, seal backend |
| **HTTP 429** from health | Standby node per default code | HA topology, health policy, redirect/forwarding |
| **HTTP 403** on login | Wrong role binding, secret ID/JWT/token, or auth policy | Auth mount, TTL, workload identity |
| **HTTP 403** on KV read | Missing **read** on KV v2 **data/** or invalid token | Policy, mount, path, token TTL |
| **HTTP 404** or null | Non-existent KV key/version or wrong endpoint | CLI with right mount, metadata/version |
| **Transit encrypt/decrypt error** | Wrong key/role/capability | Path **transit/encrypt/** or **transit/decrypt/** |
| **PKI issue error** | Role restricts common name/TTL or missing permission | PKI role, **issue/** API, policy |
| Token worked then expired | TTL elapsed, revoked, or session failed to renew/re-login | `SessionManager`, auth method, token lifecycle |

A **403** error does not confirm whether a secret exists; Vault may reject access before disclosing key existence. When an authorized token reads a non-existent key, Spring Vault may return **null**, an exception, or another result depending on endpoint/client. Never use 404/403 responses as triggers to widen permissions or auto-create secrets in production.

**Retries:** For transient network issues or select 5xx errors, bounded retries with backoff and jitter can help. For wrong CAs, missing policies, wrong roles, or unseeded keys, repeated retries cannot fix the root cause. For **KV writes**, **Transit**, **PKI issue**, or dynamic credential generation, consider idempotency and whether an earlier timed-out request might have already succeeded.

## 11. Preflight Runbook Before Running the Application

### 11.1. Checks from the Host

On a personal machine running this lesson's dev Vault:

~~~bash
# 1. Process and port mapping
docker compose ps

# 2. What health status does Vault return?
curl -i http://127.0.0.1:8200/v1/sys/health

# 3. CLI reads Vault status inside the container
docker compose exec -T vault vault status

# 4. Is the KV v2 mount enabled?
docker compose exec -T vault vault secrets list -detailed

# 5. Does the data fixture exist?
docker compose exec -T vault vault kv get -mount=preflight-kv apps/orders/config
~~~

Steps 4–5 use the **dev root token to verify bootstrap state**; they do not replace testing with the application token. After confirming fixtures, test with **APP_VAULT_TOKEN** per section 7 before running the Java smoke test.

### 11.2. Go / No-Go Decision Table

| Check result | Decision for the exercise | Action |
| --- | --- | --- |
| Container not running | **Do not run Java yet** | Fix Compose, logs, port |
| HTTP/TLS connection fails | **Do not run Java yet** | Fix endpoint, network, DNS, CA/SAN |
| **501** uninitialized | **Do not run workload yet** | Admin initializes new cluster per runbook |
| **503** sealed | **Do not run Vault-dependent workload** | Operator unseals/fixes seal backend |
| **429** from standby | **Do not assume whole cluster failed** | Check HA topology, active endpoint, routing |
| Health **200**, missing mount | **Do not run business smoke test yet** | Bootstrap right mount in the lab |
| Health **200**, token read returns 403 | **Do not run key-dependent app yet** | Check auth/policy; do not use root |
| Health **200**, token reads key properly | **Ready for Java smoke test** | Cross-check Java URI, mount, TLS, policy |
| Java reads cleanly, readiness matches | **Preflight passed for lesson scope** | Begin KV/Transit/PKI exercises |

In production, "do not run" may mean **keep the instance out of readiness** rather than halting an entire deployment. Operations teams must define acceptance thresholds and recovery steps per business function; this lesson does not imply every Vault incident requires restarting applications.

### 11.3. When Vault Uses HTTPS in Staging/Production

Replace the HTTP check with:

~~~bash
# All paths and hostnames below are examples; real CA/endpoint required.
curl -i --cacert /path/to/vault-ca.pem \
  https://vault.lab.internal:8200/v1/sys/health
~~~

Next, verify the **workload's actual credentials** can read an authorized endpoint. If the workload uses AppRole, Kubernetes, or JWT auth, log in using that mechanism before reading KV; a manually entered admin token does not prove workload configuration is correct.

To avoid misdiagnosis: checking the **Vault server endpoint** from an admin laptop does not replace verifying **certificates and connectivity from where the app actually runs**. `curl` may succeed from an admin host while a Java pod still lacks DNS/network routes or the container truststore.

## 12. Monitoring and Alerting Vault / Spring Vault State

Preflight checks only a single point in time. Over long runtimes, Vault can change active/standby roles, tokens can expire, networks can drop, or certificates can approach expiration. Continuous observability is essential without abusing health polling.

| Signal | Reference source | What to monitor |
| --- | --- | --- |
| Init/seal/HA state | Vault health, logs, and relevant metrics | Sealed state, loss of active/quorum, role changes |
| HTTPS connectivity | HTTP client/JVM, TLS monitoring | TLS handshake errors, expiring certificates |
| Requests to Vault | Spring Vault HTTP client metrics | Latency, timeout rates, 403/404/5xx errors |
| Token/session | `SessionManager`/auth integration | Login failures, renew failures, near-expiry TTL if safely observable |
| KV/Transit/PKI | Controlled tracing and auditing | Frequent operation failures, denied roles/policies |
| App availability | Spring Boot health/readiness and business endpoints | Ability to serve Vault-dependent traffic |

Vault provides audit and telemetry mechanisms, though they are **not all enabled automatically** just by running non-dev. When using audit logs, configure devices, sink reliability, retention, and access control. Never write tokens, raw secrets, passwords, private keys, or Transit plaintext into application logs.

A useful monitoring setup distinguishes:

- **One standby node returning 429** vs. **the entire cluster having no active node**.
- **A policy-denied 403 request** vs. **an unreachable network service**.
- **A missing KV key** vs. **a workload lacking permission to know the key exists**.
- **A token needing renewal/re-login** vs. **Vault needing unseal or a certificate needing re-issuance**.

For shared failures such as Vault unavailability, bound retries with backoff/jitter and alert at cluster level so dozens of instances do not storm Vault with simultaneous re-logins or health polls.

## 13. Designing State and Failure Tests

### 13.1. Never Use Production Vault for Destructive Tests

Use **Testcontainers VaultContainer** to run an isolated dev Vault per test suite and seed mock data/policies before initializing the application. Inject endpoints via dynamic host/port rather than hardcoding **127.0.0.1:8200**. The test runner must ensure:

1. An independent Vault exists with the suite's own data fixtures.
2. Policies and client tokens are created strictly for tests, never borrowed from production.
3. The Spring Vault client connects to the intended test container.
4. Containers and credentials are cleaned up within scope after tests finish.

Tests for **sealed**, **uninitialized**, and **HA standby** should use an environment suitable for simulating those states. Dev mode auto-initializes/unseals, so it cannot verify every non-dev lifecycle branch or HA failover. Never intentionally **seal** a shared Vault just to force a test error.

### 13.2. Recommended Test Matrix

| Scenario | How to set up in an owned environment | Expected outcome |
| --- | --- | --- |
| Vault running, fixture ready | Seed KV v2 + reader policy | Healthy status; Java read succeeds |
| Vault not running | Stop dedicated test container | Connection error or timeout, properly categorized |
| Token expired/revoked | Use short TTL or revoke test token | Request rejected or session handles per design |
| Token lacks permission | Token carries only another policy | KV read returns permission error; no root fallback |
| Key does not exist | Use unseeded logical key | Null/404 handled clearly |
| Mount does not exist | Change only mount in test config | Not misclassified as TLS error |
| Wrong TLS CA | Use truststore without test server CA | Handshake rejected |
| Wrong SAN hostname | Connect to TLS test server via unlisted hostname | Handshake rejected |
| Vault sealed | Dedicated non-dev lab and safe seal procedure | Health reflects sealed; app stops serving Vault requests |
| HA standby | Real HA test cluster | Distinguishes standby/active and routing |
| Transit/PKI policy | Call with token lacking endpoint permission | 403 on exact path; no unintended secrets/certs created |
| Lease/token renewal failure | Fixture with short-lived credentials | Bounded renewal/re-login; no credential leaks |

For timeout tests, avoid infinite retries and tight retry loops. When a mutating request times out, account for idempotency or reconcile results so you do not generate unintended extra versions, certificates, or credentials.

## 14. Lab Cleanup and Recovery

At the end of the lesson, when no app still needs dev Vault:

~~~bash
docker compose down
~~~

With this lesson's **dev mode**, the Vault process keeps state in memory, so mounts, mock secrets, and tokens created in the session disappear on restart. Re-run enable/seed steps to repeat the lesson.

Do not mistake **docker compose down** for wiping data across every Vault deployment type. With non-dev Vault using persistent storage, data can survive container stops; deleting volumes or disabling mounts carries far heavier consequences. Never repeatedly run **vault secrets disable**, delete mounts/volumes, or run **vault operator init** on a cluster of unknown state just to troubleshoot preflight failures.

For the application token, after confirming the variable holds **this lab's non-root test token**, revoke it as practiced or let its short TTL expire. Revoking a token does not delete KV secrets; deleting a KV version does not revoke all tokens either. If you copied a token into files or logs, cleaning up containers does not erase those copies.

**Final check:** confirm no Java/test processes still depend on the lab, no test credentials remain active unnecessarily, and no local config files contain real secrets. Never clean up a Vault server or mount used by other learners or teams.

## 15. Applied Exercises

**Exercise 1 — Diagnosing the First Three Layers.** Stop your dedicated dev Vault container, run curl against **/v1/sys/health**, and record the network error. Start it again and compare outcomes. Explain why neither result tells you anything yet about the Java token's policies.

**Exercise 2 — Health vs. KV Read Permission.** Create a token with only the **preflight-reader** policy, call **/v1/sys/health**, read **apps/orders/config**, then try writing the same key. Prove that health works and reading succeeds while writing returns 403.

**Exercise 3 — KV v2 Paths.** Write out all four representations of the same secret: CLI command, HTTP path, policy path, and `VaultTemplate` call. Intentionally remove **data/** from the policy and explain why the request gets rejected.

**Exercise 4 — Trusted TLS.** Against a dedicated HTTPS lab Vault with a valid certificate, use curl and OpenSSL to verify CA/SAN. Test a wrong CA or hostname and verify the failure occurs **before** policy evaluation; do not use flags that bypass TLS verification.

**Exercise 5 — Standby and Sealed Nodes.** Build a table explaining the default **200, 429, 472, 473, 501, 503** codes. For a dedicated non-dev lab Vault, describe the steps required to initialize/unseal. Verify hands-on only in an environment you own; never touch shared clusters.

**Exercise 6 — Readiness and Liveness.** Design two health endpoints for the Orders API: liveness does not depend directly on transient Vault outages; readiness reflects ability to serve mandatory features. Explain timeout thresholds, check intervals, and how to prevent a restart storm.

**Exercise 7 — Credential Lifecycles.** Create a short-lived lab token and observe when it becomes invalid. Compare this with an exhausted AppRole secret ID, a leased dynamic credential, and an expired PKI certificate; propose renewal/re-login or re-issuance handling appropriate to each resource type.

**Exercise 8 — Integration Testing.** Design a suite using Vault Testcontainers with at least four cases: successful KV read, 403 permission error, missing secret, and stopped Vault container. Show how to inject dynamic URI/port and test tokens into Spring Vault without using a root token as a runtime credential.

## 16. Pre-Run Checklist

- [ ] Identified the exact **environment**, **VAULT_ADDR**, port, namespace (if any), and mount.
- [ ] Checked DNS/TCP/HTTP or HTTPS from **where Java will actually run**.
- [ ] For HTTPS, CA chain and SAN hostnames are valid; JVM uses the proper truststore.
- [ ] Read **vault status** and **/v1/sys/health**; know how to interpret active, standby, uninitialized, and sealed.
- [ ] Do not confuse Vault health status with workload secret permissions.
- [ ] Seeded mock data in **preflight-kv/** and understand that KV v2 API paths contain **data/**.
- [ ] Application token/role holds only required permissions; unauthorized write checks are denied.
- [ ] Ran read smoke tests via CLI and **VaultTemplate** with the **exact restricted token**.
- [ ] No root tokens, unseal keys, AppRole secret IDs, or private keys in code or logs.
- [ ] Can distinguish connection, TLS, sealed, auth, policy, missing secret, and TTL/lease errors.
- [ ] Clearly decided when to fail-fast, when to degrade, and how readiness differs from liveness.
- [ ] Timeout/retry bounds and test scenarios exist for critical failure modes.
- [ ] Scoped cleanup properly without deleting out-of-scope Vault resources.

**Conclusion:** Effective preflight for Spring Vault checks layers in order: **right target → connectivity/TLS → Vault state → workload identity → policy/API path → `VaultTemplate`**. When each layer is verified independently, you know precisely whether to fix infrastructure, certificates, tokens, policies, or KV data—rather than editing Java code or widening permissions blindly.
