# Protecting Passwords and Certificates with a Secret Manager in Spring Data LDAP

A **Spring Data LDAP** application typically connects to a directory using `LdapTemplate` or `LdapRepository`. To read or update entries, the application may need a **service account password**; to secure LDAPS/StartTLS connections, it needs to **trust the right LDAP server certificate**. Some systems also have a **private key** when using mutual TLS authentication. These assets serve different roles, yet all require a clear lifecycle management process.

If a bind password is placed in `application.yml` and committed, anyone with access to source code, build artifacts, or configuration logs can obtain the credential and access the directory. If TLS certificate verification is skipped, the password can still be sent to a **spoofed server** over what looks like an encrypted connection. A **secret manager** limits storage locations, read permissions, auditability, and secret rotation; however, it **does not replace** TLS, LDAP authorization, or runtime leak prevention.

This lesson builds a practical design for Spring Boot + Spring Data LDAP: consuming passwords from a secret source at deployment time, distinguishing CA/truststores from keystores containing private keys, establishing secure LDAPS connections, operating rotation lifecycles, and testing failure scenarios.

## 1. Learning Objectives

After this lesson, you will be able to:

- Classify **LDAP service-account passwords**, end-user passwords, TLS server certificates, CA certificates, truststores, and private keys by sensitivity.
- Explain why a **secret manager** is useful yet cannot protect a simple bind sent over plaintext LDAP.
- Separate non-sensitive configuration from secrets; use `spring.ldap.*` with environment variables, **Spring Boot config trees**, or a solution like Vault.
- Configure secret access permissions based on **workload identity** instead of embedding a secret-store access token in code.
- Manage truststores/keystores and TLS hostname verification without using "trust-all" mechanisms.
- Establish a **password and certificate rotation** process that accounts for impacts on `ContextSource`, connection pools, and running app instances.
- Test both successful connections and wrong passwords, wrong certificates, and unavailable secrets; handle errors following **fail closed** principles.

## 2. Assets That Need Protection

Before choosing Vault or another secret store, identify **what is a secret** and **who owns it**.

| Asset | Example | Sensitivity level and storage |
| --- | --- | --- |
| **LDAP service account password** | Password of `cn=svc-directory-reader,ou=services,...` | **Secret**. Store in a secret manager, provision to the right workload; never commit to Git. |
| **End-user password** | Password Alice enters on login | **Short-lived session secret**. Process only for authentication; never store plaintext in Vault/logs/caches. |
| **TLS server certificate** | X.509 certificate of `ldap.example.org` | Public certificate portion **is not a private key**; distribute reliably and verify validity. |
| **Trusted CA certificate** | Internal CA signing the LDAP certificate | Normally **public material**, though the integrity of the trusted CA list must be protected. |
| **Truststore** | PKCS#12/JKS file containing CA certificates | May contain no private keys; contents require **integrity and provenance** control. Truststore passwords, if used, still need proper management. |
| **Client private key** (if mTLS) | Private key paired with the client certificate | **Highly sensitive secret**; restrict read access, storage, and rotation. |
| **LDAP server private key** | Directory server's TLS private key | Responsibility of the **directory/server operator**; the LDAP client app never needs it. |
| **Secret-store credential** | Vault token, cloud access key | **High-tier secret**; prefer short-lived workload identity over another static token. |

**Three key distinctions:**

1. **A public certificate is not a private key.** The CA certificate used to verify the server can be distributed to clients; the server's private key **must never** be sent to a Spring LDAP client just so it trusts the certificate.
2. **A truststore is not the same as a keystore holding private keys.** A truststore holds trust anchors; a keystore for mTLS may hold a private key and certificate chain. PKCS#12 files can serve either role, so inspect **contents and permissions**, not just the file extension.
3. **An end-user password is not a service-account password.** An application can keep service account credentials in a secret manager, whereas a user's password passed to `LdapTemplate.authenticate(...)` must traverse TLS and be treated as transient sensitive data; never "save it for convenient re-authentication later."

## 3. Risk Model in LDAP Applications

```mermaid
flowchart TD
    CI["Source code and CI/CD"] --> APP["Spring Boot Application"]
    IAM["Workload identity and access policies"] --> VAULT["Secret Manager"]
    VAULT -->|"Bind password / required key material"| APP
    CA["Controlled CA certificate / truststore"] --> APP
    APP -->|"Verified LDAPS or StartTLS"| LDAP["LDAP directory"]
    LDAP -->|"Entries / query results per ACL"| APP
```

Common risks:

- **Repository leaks:** `application.yml`, test fixtures, or `.env` files containing real passwords get committed.
- **Pipeline leaks:** secrets printed in build/deploy output, test reports, or command-line arguments.
- **Runtime exposure:** configuration endpoints, actuators, heap dumps, process diagnostics, or exception logs leak credentials.
- **Over-privileged reads:** one service can read another app's secrets; an LDAP account has unnecessary write rights over admin branches.
- **LDAP endpoint spoofing:** disabling certificate/hostname checks causes passwords to be sent to untrusted servers.
- **Expired secrets or broken rotation:** an instance keeps using an old password, a connection pool retains old contexts, or a truststore is not reloaded.
- **Insecure transport:** a password fetched from Vault is still sent over `ldap://` without StartTLS.

A secret store handles **secret storage, distribution, and auditing**; TLS protects **transport and peer verification**; directory ACLs protect **LDAP data and operations**. All three layers are needed.

## 4. Secret Manager Design Principles

### 4.1. One Workload Identity per Privilege Scope

Instead of setting a static `VAULT_TOKEN=...` in source code, the workload should prove its identity to the secret manager through a platform-supported mechanism, for example:

- A Kubernetes ServiceAccount bound to a secret manager role.
- A cloud runtime's IAM role/managed identity.
- A workload identity mechanism or separately issued and controlled client certificate.

The application's role only needs permission to **read the exact secret** holding its LDAP bind password—not permission to list the entire store, read other production credentials, edit policies, or administer the system.

Example permission split:

| Workload | Secret manager permission | Corresponding LDAP permission |
| --- | --- | --- |
| `directory-reader` | Read `ldap/reader` password | Only search entries and selected attributes under `ou=people`. |
| `directory-writer` | Read `ldap/writer` password | Only update permitted branches/attributes. |
| `directory-admin-job` | Read admin credential in a controlled job | Run only approved administrative tasks. |
| `directory-test` | Read **separate test secret** | Connect to and modify only the test directory. |

Never reuse a single LDAP administrator account across all applications out of operational convenience. If a credential leaks, a **narrow privilege scope** limits the blast radius.

### 4.2. Separating Environments and Paths

Example logical convention (**not a mandatory product-specific path**):

```text
directory/dev/reader/password
directory/test/reader/password
directory/prod/reader/password

directory/prod/tls/trusted-ca-bundle
directory/prod/mtls/client-key-and-cert  (only if using mTLS)
```

A production deployment must not have default permission to read test secrets unless needed, and vice versa. CI running unit tests normally **does not need** production secrets. Integration tests can receive credentials for a dedicated test directory that are short-lived with explicit lifecycle/cleanup.

### 4.3. Encryption, Auditing, and Change Permissions

A secret manager should provide or be deployed with:

- Encryption at rest and in transit, with encryption keys managed under organizational policy.
- Separate **read**, **create**, **update**, and **delete** permissions where possible.
- Access logs recording **who/which workload** fetched a secret and when, without **logging the secret value itself**.
- Versioning/rotation/rollback policies and revocation mechanisms when credential compromise is suspected.
- High availability and a recovery plan: the application must know how to behave if the secret store is unreachable.

**Avoid secret bootstrapping loops:** never "protect an LDAP password with Vault" while embedding a **non-expiring Vault admin token** inside `application.yml`. Whenever possible, use workload identities with TTLs and least privilege.

## 5. Secure LDAP Connections: A Secret Manager Solves Only Half the Problem

Example LDAP simple bind using a DN and password:

```text
DN: cn=svc-directory-reader,ou=services,dc=example,dc=org
Password: <securely supplied from secret manager>
Endpoint: ldaps://ldap.example.org:636
```

Proper request flow:

1. The application fetches the credential from the secret manager via an authorized workload identity.
2. The JVM establishes a TLS connection to `ldap.example.org`.
3. The client verifies the trust chain, validity period, and hostname of the TLS server certificate.
4. **Only after TLS succeeds**, the LDAP simple bind transmits the DN/password.
5. The directory authenticates the service account and executes search/modify per **LDAP ACLs**, not per Vault read permissions.

With **StartTLS**, the order must be LDAP connect → StartTLS request → TLS verification → **only then** simple bind. If StartTLS fails, never proceed to send the password over plaintext.

Never use a `TrustManager` that accepts all certificates, never disable hostname verification, and never fall back to `ldap://` just to work around environment errors. A secret manager cannot protect a password once the application willingly sends it to a spoofed server.

## 6. Approach 1 — Spring Boot Receiving Secrets from Environment Variables

A straightforward setup for small services:

```yaml
# application.yml: contains only non-secret settings and placeholders.
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

`LDAP_BIND_DN` and `LDAP_BIND_PASSWORD` are supplied at **deployment time** from the secret manager. Secrets stay out of committed files, yet **environment variables do not automatically become a secret store**:

- Environment values can appear in diagnostics, process inspection, crash dumps, or configuration pages if permissions are overly broad.
- Environment variables are typically captured at process start; updating a secret in the manager **does not automatically update** running processes.
- During deployment, avoid shell commands that echo secrets, `.env` files with real secrets, or `--debug`/`set -x` in scripts.
- Never place placeholders **with default values** containing real passwords, such as `${LDAP_BIND_PASSWORD:actual-password}`.

This remains a valid option when the platform has a **secure secret-injection mechanism** and deployment tooling restricts env access. In environments supporting file-mounted secrets, the `configtree` approach in Section 7 often avoids passing secrets via environment variables, though the application must still protect files and runtime state.

### 6.1. Service Accounts Are Not End-User Logins

`spring.ldap.username` and `spring.ldap.password` authenticate the **LDAP connection context** for application operations. They do not prove that the current REST API caller is Alice.

If business logic needs to authenticate Alice's password, the application must use a dedicated user authentication flow over TLS such as `LdapTemplate.authenticate(...)` or Spring Security LDAP integration. Never use service-account passwords as user passwords, and never store end-user passwords in a secret store to replay logins later.

## 7. Approach 2 — Spring Boot Config Tree Reading Secret Files

Spring Boot supports importing key–value entries from **files in a directory** via `configtree:`. The deployment platform is responsible for mounting secret files at the target path and restricting read permissions.

Example `application.yml`:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/directory/"
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
```

Suppose the platform mounts **two files** under this directory:

```text
/run/secrets/directory/
├── spring.ldap.username
└── spring.ldap.password
```

The `spring.ldap.username` file contains the **bind DN**; `spring.ldap.password` contains the **actual bind password**. Filenames become configuration keys, allowing Spring Boot to use `spring.ldap.username` and `spring.ldap.password` when initializing the LDAP context.

**This is a config-file reading mechanism, not a secret manager by itself.** Security depends on:

- Which source and identity the secret agent uses to provision the files.
- Mount/volume permissions; files should be readable only by the required process or identity.
- Never publishing the secret directory under a static web root or baking it into build artifacts.
- Cleaning up files/volumes with the workload lifecycle and avoiding unprotected backups.
- Handling refresh/rotation: **updating the file on the volume does not mean the `ContextSource` bean automatically picks up the new password**.

If a mandatory path is missing, importing without `optional:` helps fail startup early instead of silently falling back to an old password from another source. In production, verify separately that the secret source is present, valid, and supplied from the right environment.

### 7.1. Watch Access Permissions and Precedence

Spring Boot has multiple configuration sources with property source precedence. A `spring.ldap.password` set in environment variables, command-line arguments, or another property source can override the value from `configtree` according to Boot's version rules.

Therefore, in testing and deployment:

1. Identify **which source actually supplies** `spring.ldap.password`.
2. Never print secret values when debugging precedence.
3. Never leave hardcoded passwords in another profile that might accidentally be activated.
4. If multiple `ContextSource` beans exist, verify repositories/`LdapTemplate` use the right secured context.

## 8. Approach 3 — Integrating a Secret Manager Such as Vault

Platforms often use Vault, cloud-provider secret management services, or CSI/sidecar/operator integrations. Choose tools based on **organizational infrastructure and identity providers**, not product names.

One pattern with **Spring Cloud Vault** supplies properties to Spring Boot via Config Data. Illustrative example for a Kubernetes workload using Vault KV (exact details depend on Spring Boot/Spring Cloud Vault versions and deployed backends):

```yaml
spring:
  application:
    name: directory-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.example.org:8200
      authentication: KUBERNETES
      kubernetes:
        role: directory-reader
      kv:
        enabled: true
        backend: secret
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
```

**Conditions for this example to work:**

- The project includes Spring Cloud Vault dependencies **compatible** with its Spring Boot version and enables config import.
- The Vault server has **verified TLS**, the KV backend, and corresponding policies; the app does not embed a static Vault token.
- The Kubernetes authentication role is bound to the exact permitted workload/ServiceAccount and namespace.
- The secret at the context/path Spring Cloud Vault actually reads contains **`spring.ldap.username`** and **`spring.ldap.password`**; verify context path rules, KV v1/v2, and profiles per version.
- Manage caching/refreshing. Updating a secret in Vault **does not by default switch active `LdapContextSource` beans to the new credentials**.

For **Vault KV v2**, an example read-only policy scoped to the application's data path might be:

```hcl
path "secret/data/directory-service" {
  capabilities = ["read"]
}
```

This is an **illustrative KV v2 path policy**, not a drop-in configuration for every namespace/context. Never grant `list` across the entire secret store or `sudo`/admin to a directory-reading workload. Writing/rotating credentials and provisioning roles belong to a separate administrative actor.

### 8.1. Static Secrets vs. Dynamic Credentials

- **Static secrets:** Vault stores an existing LDAP password; rotation must coordinate updates on both the directory and the secret manager.
- **Dynamic credentials:** some secret managers/backends can issue short-lived credentials with TTLs or leases. This capability **depends on the engine/provider and directory privileges**, and is not automatically available just by using Vault.
- If using dynamic credentials or leases, the application must handle **expiration times, renewal/revocation, and recreating LDAP connections**. A connection pool holding expired credentials will fail when opening new connections.

Never build custom code that changes user passwords in the directory just to "simulate dynamic secrets." Identity issuance, password change rights, and auditing must follow real security policies.

## 9. Java Code with Spring Data LDAP: No Need to Fetch Passwords Manually in Services

Once `spring.ldap.*` receives values from the secret store, Spring Boot (with appropriate LDAP dependencies and auto-configuration) configures `ContextSource`/`LdapTemplate`. Business services **do not need** to call Vault per LDAP query or handle passwords directly:

```java
package com.example.directory;

import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> readUserIds() {
        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                q,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get()));
    }
}
```

Here:

- `ContextSource` authenticates to the directory using the configured credentials; `LdapTemplate` uses that connection.
- The query builder constructs the LDAP filter, mitigating LDAP injection; this is **independent** of password protection.
- The reader account should only have the `search/read` rights needed on `ou=people`. If the app writes entries, use an appropriate account/permissions and enforce business-layer authorization.
- Spring LDAP **does not need to know** whether secrets come from Vault, a config tree, or environment variables, as long as configuration is supplied securely on time.

**Never write code like this:**

```java
// Anti-pattern: never log resolved passwords/secrets.
// log.info("LDAP config user={} password={}", userDn, password);
// System.out.println(environment.getProperty("spring.ldap.password"));
```

Diagnostic logs may record **config source, refresh timestamps, non-sensitive secret version metadata, and TLS status** if permitted by organizational policy, but **never log secret values** or include credentials in exception messages or HTTP responses.

## 10. TLS Certificates and Secret Stores: Distinct Cases

### 10.1. Client Only Needs to Trust the LDAP Server Certificate

For standard **simple bind over LDAPS**, Spring LDAP acts as a **TLS client**. It needs an appropriate set of **trust anchors** to verify the LDAP server certificate; it **does not need the server's private key**.

Suppose an internal CA signs the certificate for `ldap.example.org`. Operations distributes the **public CA certificate** via a controlled configuration channel, then builds a PKCS#12 truststore (on a secured admin/build/test host):

```bash
keytool -importcert \
  -alias corporate-ldap-ca \
  -file ./corporate-ldap-ca.pem \
  -keystore ./ldap-truststore.p12 \
  -storetype PKCS12
```

This file only serves to **trust the right CA**, not to "unlock" an LDAP account. Verify that the server certificate has a matching hostname SAN, a valid certificate chain, and properly configured TLS.

**Protect truststore integrity:** an attacker replacing a valid CA with their own CA could trick the client into trusting a spoofed LDAP server. Thus, even though a truststore holds only public CAs, the delivery/mount path requires write controls and provenance checks. Never blindly import certificates received from a failing TLS handshake just to silence errors.

### 10.2. If the Application Uses Client Certificates / mTLS

Some systems require the client to present a **client certificate and private key** so the TLS server can authenticate the application's identity as well. This differs from ordinary simple bind:

- The **client private key** must be kept secret, accessible only to authorized apps/infrastructure.
- The **certificate chain** accompanying the public certificate can be distributed publicly, but must match the private key and trust policy.
- The key pair can be stored in a secret store using CSI/sidecar or an appropriate key service; prefer **non-exportable keys** where supported by the platform.
- Keystore file permissions, keystore passwords, and SSL context reload lifecycles must be controlled.
- When combining mTLS with LDAP simple bind, **still understand** which credentials the app needs for LDAP Bind: a client certificate does not automatically replace a password on every directory; some servers use `SASL EXTERNAL` per policy.

**Never copy the LDAP server's private key** to client applications. Server certificates/keys belong to the directory side; clients typically only need the CA/truststore to verify the server.

### 10.3. Does a Truststore Password Protect Certificates?

If a truststore holds only public CA certificates, its password does not turn those CA contents into a "private-key-like secret." It can participate in store format integrity checks, so manage it per policy, but **file write permissions and CA provenance** are what prevent installing rogue trust anchors.

Never place real keystore/truststore passwords in:

```text
application.yml
Dockerfile
GitHub Actions logs
Publicly visible JVM command lines
READMEs containing real credentials
```

In particular, JVM arguments such as `-Djavax.net.ssl.trustStorePassword=...` can be observed via process lists or diagnostic tools depending on OS and permissions. Use environment-controlled secret injection, or initialize the SSL context using secure framework/platform mechanisms.

### 10.4. TLS Verification Must Not Be Skipped Just Because Vault Is Used

| Case | Expected outcome |
| --- | --- |
| Certificate signed by trusted CA with matching SAN hostname | TLS handshake succeeds if all other requirements pass. |
| CA not trusted by truststore | **Reject connection**, never send password. |
| Certificate has wrong hostname or is expired | Reject connection; fix server certificate/endpoint. |
| StartTLS unsupported by server or handshake fails | Never send password over plaintext LDAP connection. |
| Secret store returns valid password but LDAP ACL denies entry read | Keep ACL intact; never elevate account permissions. |
| Secret manager accessed without authorization | Treat as incident: revoke/rotate credentials, inspect audits, contain blast radius. |

## 11. Rotating LDAP Service Account Passwords

**Rotation** means replacing an old credential with a new one and revoking the old credential without dropping service or leaving protection gaps. Careful planning is essential because **the directory and secret manager are two separate systems**.

### 11.1. Recommended Process for Static Passwords

1. **Inventory** all workloads using the account, secret locations, `ContextSource` beans, and related connection pools.
2. **Assess transition support:** does the directory support two concurrent credentials/accounts? If not, plan a maintenance window or coordinated cutover instead of assuming old and new passwords both work simultaneously.
3. **Prepare the new credential** through controlled admin tooling; never send plaintext over email/chat/logs.
4. **Update the secret manager** at the right path/version with workload read permissions. Order directory vs. secret-store updates according to whether dual credentials are supported.
5. **Refresh the application:** rolling restart/deployment or a verified refresh mechanism so `LdapContextSource` and all new connections pick up the new credential; never assume editing a file/env/Vault automatically updates running beans.
6. **Verify bind/search/modify** over TLS with the new credential; monitor `invalidCredentials` error rates, timeouts, and success counts.
7. **Revoke the old credential/account** once all instances have switched cleanly; ensure rollbacks do not depend on a revoked password.
8. **Record audit logs** noting the rotation date, responsible actor/automation, and success status—never plaintext passwords.

When dual credentials are not supported, a brief planned interruption may be unavoidable. **Never** claim "zero downtime" solely because the secret manager supports versioning.

### 11.2. Open Connections and Connection Pools

LDAP Bind authenticates **per connection**. Once a password changes:

- A previously bound connection may continue working briefly depending on server policy.
- New connections using the **old password** will fail, causing intermittent errors across requests.
- A pool may keep stale contexts/connections; secret-refresh configs might not close them automatically.
- Across multiple replicas, instances that have not yet refreshed the secret will cause sporadic failures.

Therefore, after rotation, use a **pool refresh/drain or rolling restart** strategy so all new connections use consistent credentials. Never create an infinite login-retry loop, which can trigger account lockouts.

### 11.3. Dynamic Credentials / Leases

For platform-supported dynamic credentials, handle the full lifecycle:

```text
Issue credential → bind → renew or rotate before expiration
      ↓                     ↓
  monitor lease      recreate/swap connections
      ↓                     ↓
Revocation when workload terminates or access is revoked
```

A secret's TTL does not automatically equal an LDAP session's lifetime, and an expired credential may not instantly kill already-authenticated connections. Test actual behavior of your directory/secret engine and set alerts before credentials expire.

## 12. Certificate and CA Trust Rotation

This is a **different** workflow from LDAP password rotation. When a server TLS certificate approaches expiration:

1. Inventory `ldaps://...` endpoints, SANs, issuers, expiration dates, and current client truststores.
2. If **only renewing the certificate** under the same trusted CA, clients may not need new trust anchors; still verify hostnames and chains.
3. If **changing CAs**, distribute the **new CA** to clients during a transition phase **before** the server switches certificates; keep the old CA only as long as needed and remove it once cutover finishes.
4. If using mTLS, manage the **client certificate/private key** lifecycle separately with proper access permissions and reload timing.
5. Test the **TLS handshake from the application's actual JVM**, not only a CLI tool with a different truststore.
6. Trigger refreshes or restarts if SSL contexts/keystores do not reload automatically. Check open connection pools and failover servers.
7. Revoke old trust anchors and monitor impact so expired CAs do not stay trusted indefinitely.

### 12.1. Common Failure Modes

- A server presents a new certificate while clients **lack the new CA** → Java throws `PKIX path building failed`.
- The app connects by IP while the certificate only lists DNS SAN `ldap.example.org` → hostname verification rejects it.
- Adding a "trust-all" SSL context to bypass errors → opens endpoint spoofing and LDAP password exposure risks.
- The truststore file was updated on disk but the JVM SSL context never reloaded → new connections still use old trust anchors.
- Secret store holds private keys and policy grants read access to all apps in a namespace → vastly increases impact if one workload is breached.

## 13. Deploying on Kubernetes and Containers

Many Java apps run in containers. Distinguish Kubernetes' native **storage** object from an audited secret manager with lifecycle policies:

| Approach | How secrets reach the app | Notes |
| --- | --- | --- |
| Kubernetes Secret via `env` | Pod environment variables. | Does not auto-reload when Secret changes; restrict access to Pod specs/process diagnostics. |
| Kubernetes Secret volume | Mounted file in Pod. | Watch file/volume permissions and mount lifecycle; app/beans may not auto-reload. |
| CSI driver / external secrets operator | Synced/mounted from an external secret manager. | Depends on operator, sync config, and workload identity; verify real refreshes. |
| Vault / Spring Cloud Vault | Config Data from Vault or SDK. | Requires workload authentication, policy paths, TLS, lease/rotation, and refresh setup. |

**A Kubernetes Secret is not encrypted merely because `data` is base64-encoded**: base64 is data encoding, not encryption. Configure RBAC, datastore encryption at rest, namespace boundaries, auditing, and restrict who can create Pods that mount secrets.

For container images:

- Never `COPY application-prod.yml` containing real passwords into an image.
- Never use `ARG LDAP_PASSWORD` or put credentials in Dockerfiles or build history.
- Never bake truststores containing private keys or test/production secrets into shared images.
- Never print the full `env` on startup or expose actuator/config endpoints to unauthorized callers.
- Mount secret files only at paths needed by the app; restrict read permissions and clean up when Pods exit.

### 13.1. When Secrets Are Missing or Invalid

For an application that requires directory access to function, **fail startup in a controlled way** if credentials, truststores, or endpoints are missing or invalid. Never keep a hardcoded "fallback" password just to let the app start.

In APIs supporting graceful degradation, disable LDAP-dependent features and return appropriate service errors. Never downgrade to anonymous bind or plaintext transport if that bypasses required security protections.

## 14. Observability and Error Handling Without Leaking Secrets

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `invalidCredentials (49)` after rotation | Old/new instances using different passwords, locked account, or unsynced secret. | Check rollout/version and bind state; never print passwords, avoid infinite retries. |
| `SSLHandshakeException` / `PKIX path building failed` | Truststore missing CA, expired certificate, or broken chain. | Inspect certificate chain/JVM truststore; never use trust-all. |
| Hostname mismatch | URL uses name/IP not matching SAN. | Fix endpoint or certificate; keep hostname verification enabled. |
| `AccessDenied` fetching secret | Workload identity/policy points to wrong path/namespace. | Fix path permissions; never grant admin as a shortcut. |
| `Secret not found` | Wrong mount, backend/path, or missing provisioning. | Fail fast; verify deployment and target environment. |
| TLS succeeds but `insufficientAccessRights (50)` | LDAP account lacks DN/attribute permissions. | Distinguish LDAP ACLs from secret-read permissions. |
| Some requests succeed, others fail | Connection pool or replica hasn't refreshed credential/truststore. | Check rollout, drain/refresh pool, inspect non-sensitive version metadata. |
| Vault returns network/timeout errors | Secret store unavailable. | Apply bounded retries/backoff, alerting, and appropriate startup policy. |
| Secret appears in logs | Printed property values, exceptions, or config dumps. | Block logging, revoke/rotate the leaked secret, and investigate access scope. |

When a potential secret leak is discovered, **do not merely delete the log or commit** and consider it resolved. **Revoke/rotate the secret**, inspect audits, locate where copies exist, and reduce account privileges if needed. Git history and old artifacts may still retain the data.

### 14.1. What Should Logs Contain?

Log **non-sensitive, approved operational information**, such as:

```text
LDAP connection established to configured endpoint
Credential source: mounted config tree
Secret rotation event applied at deployment revision 42
TLS peer verification: success
LDAP bind failed (sanitized code/category; no password)
```

Never log raw secret URIs with embedded tokens, unnecessary sensitive usernames, complete `ContextSource` configs, or exception details containing credentials.

## 15. Integration Testing Secret Stores and LDAP

Unit tests cannot prove the secret store enforces policies, TLS verifies certificates, or the directory accepts the password. Include an **integration test layer with a dedicated test secret store and directory**, such as an LDAP container using a certificate signed by a test CA and a test service account permitted to read the `ou=people` fixture.

### 15.1. Minimum Test Matrix

| Scenario | What to verify |
| --- | --- |
| Valid secret, valid TLS endpoint | App starts and queries fixtures properly via `LdapTemplate`/repository. |
| Missing bind password secret | Startup or LDAP-dependent workflow **fails clearly**, no hardcoded password fallback. |
| Secret store denies read access | Workload reports a secret-store permission error without switching to an admin account. |
| Wrong LDAP password | Directory rejects bind; password is not leaked in logs or HTTP responses. |
| LDAP certificate signed by untrusted CA | JVM rejects TLS handshake; **no** password sent over plaintext LDAP. |
| Certificate wrong hostname / expired | TLS fails even when the password secret is valid. |
| Password rotation | After rollout/refresh, new connections use the new credential; account is not locked by retries. |
| CA or client private key rotation | Transition/reload workflow follows policy without trust-all. |
| Secret accidentally logged | Tests/log scanners catch sentinel test patterns; build fails per policy. |
| Restricted LDAP ACLs | Reader account cannot modify/delete entries outside its permissions. |

### 15.2. JUnit 5 Example for the LDAP Read Path

Suppose the **`integration-test` profile** receives test credentials from a config tree or test secret store, `spring.ldap.urls` points to a verified **test LDAPS** endpoint, and the directory contains `uid=fixture-alice`:

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("integration-test")
class DirectorySecretsIT {
    @Autowired DirectoryReader reader;

    @Test
    void readsFixtureWithInjectedCredentialOverTls() {
        List<String> ids = reader.readUserIds();
        assertTrue(ids.contains("fixture-alice"));
    }
}
```

**Limits of the test above:** it proves the path from secret-injected configuration to a successful bind/search **in the prepared test environment**, yet **by itself does not prove** CA/hostname verification is active. Add separate **negative tests** with an untrusted certificate or mismatched hostname. Also, tests must never embed real passwords in source or assert passwords by printing them to logs.

### 15.3. Testing Rotation Without Real Secrets

Run this scenario using dedicated test credentials:

1. Initialize the test directory with password version A; supply A via the test secret store.
2. Confirm the app binds/searches successfully over LDAPS.
3. Change the password in the test directory to B and update secret B following the planned deployment workflow.
4. Restart/refresh the app and connection pool using the designed mechanism.
5. Verify **new** connections succeed with B; verify the path using A is no longer active.
6. Verify logs contain neither A nor B, errors are classified properly, and no plaintext fallback occurs.

For multi-instance deployments, also test staggered rollouts to catch transition-window errors. Never test rotation using production credentials or real directory administrator accounts.

## 16. Practice Exercises

**Exercise 1.** An LDAP bind password is fetched from Vault, yet the app uses `ldap://server:389` and runs simple bind before StartTLS. Is this safe?

**Answer:** No. A secret manager protects password storage and delivery, not LDAP connection encryption. You must use LDAPS or complete StartTLS **before binding**, while verifying certificates and hostnames.

**Exercise 2.** An application only performs simple bind over LDAPS to read users. Does it need to receive the **LDAP server's TLS private key**?

**Answer:** No. An LDAP client normally only needs the CA/truststore and server certificate verification. The server's private key belongs to the directory side; only when deploying **client certificates/mTLS** must the client manage **its own** private key.

**Exercise 3.** A password is mounted at `/run/secrets/directory/spring.ldap.password`. Why might updating the file not make the app use the new password?

**Answer:** Spring Boot typically binds configuration and initializes `ContextSource` according to the application lifecycle. Updating the file does not automatically refresh beans or pooled connections; a verified refresh/restart mechanism and testing are required.

**Exercise 4.** A Kubernetes Secret declares `data: ...` with base64 content. Can you treat that as secret encryption and skip RBAC?

**Answer:** No. Base64 is encoding, not encryption. Proper RBAC, encryption at rest, Pod/volume access controls, and auditing are still required.

**Exercise 5.** A reader service only needs to read `ou=people`. Should its Vault role read all secrets and its LDAP account hold admin rights to reduce setup effort?

**Answer:** No. Scope secret read access by path and LDAP rights by required OU/attributes. Overly broad privileges amplify damage if a service is compromised.

**Exercise 6.** The LDAP certificate is about to expire. When renewing the certificate under the same trusted CA, do you also have to rotate the LDAP bind password?

**Answer:** The two lifecycles are independent. Renewing the server certificate does not by itself require changing the bind password. Verify the certificate chain/SAN/expiry and reload the TLS context if needed; password rotation has its own schedule and process.

**Exercise 7.** When Vault is temporarily unreachable, the code falls back to a hardcoded password in `application.yml`. What is the harm?

**Answer:** That creates a fallback path prone to leaks/misauthorized access and defeats the purpose of a secret manager. Fail fast or degrade cleanly instead of keeping hardcoded passwords.

**Exercise 8.** The secret manager issued a new password, yet some LDAP requests still receive `invalidCredentials`. What should you check?

**Answer:** Check synchronization between the directory and secret store, unrefreshed replicas/instances, `ContextSource`/pools still holding the old password, when the old password was revoked, and retry counts. Never print passwords to logs while debugging.

## 17. Pre-Production Checklist

- [ ] No real LDAP bind passwords, Vault tokens, private keys, or keystore passwords exist in repositories, images, or logs.
- [ ] The application uses a **workload identity** authorized only for its exact secrets with auditing; no long-lived admin tokens.
- [ ] Dev/test/prod environments have **separate** secret paths, accounts, and permissions.
- [ ] LDAP simple bind runs strictly over **verified LDAPS or StartTLS**, with no plaintext fallback.
- [ ] Truststores/CAs come from trusted sources, with hostname verification enabled; no trust-all.
- [ ] Client private keys are provisioned only when mTLS is genuinely needed, with restricted read permissions.
- [ ] `LdapContextSource`/repositories use credentials of least-privilege service accounts.
- [ ] Missing/expired/unauthorized secrets produce controlled errors rather than hardcoded password fallbacks.
- [ ] **Rotation** schedules and runbooks exist for passwords, truststores/CAs, and client keys, including pool refresh/rollout.
- [ ] Tests cover **valid and invalid passwords**, **invalid CA/hostname**, secret-store outages, ACLs, and rotation rollouts.
- [ ] Logs/metrics support diagnostics without leaking secrets; credential-leak incidents have revocation and investigation procedures.

## 18. Key Takeaways

- **Secret managers protect credential storage, distribution, and lifecycles**, but do not replace TLS or LDAP ACLs.
- **Service account passwords** and **client private keys** are secrets; **CA certificates/public certificates** are not private keys, yet require integrity controls.
- Spring Boot can receive secrets via **environment variables**, **`configtree:`**, or **Spring Cloud Vault**, but secret delivery must rely on workload identity and least privilege.
- **Never send passwords over plaintext LDAP** and never skip certificate/hostname verification just because secrets live in Vault.
- **Rotation does not mean automatic runtime updates**: check `ContextSource`, connection pools, TLS contexts, and rolled-out instances.
- Security tests must cover **failure paths**: invalid certificates, missing secrets, wrong passwords, denied ACLs, and unsynchronized rollouts.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, environment variables, and `configtree:` configuration.
- [Spring Cloud Vault — Reference](https://docs.spring.io/spring-cloud-vault/reference/): Vault connectivity, workload authentication, and Config Data.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `LdapContextSource`, `LdapTemplate`, authentication, and TLS.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html): simple bind and TLS protection requirements.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret behavior and recommendations for managing sensitive data.
