# Certificate Rotation and Changing Bind Passwords in Spring LDAP

## 1. Operational Context and Objectives

A **Spring LDAP** application connects to a directory server to resolve DNs, search with filters, bind for authentication, read groups, or modify entries via `ContextSource`, `LdapTemplate`, `LdapClient`, and ODM. Two types of secrets and trust material regularly require scheduled rotation:

1. **LDAP server TLS certificates and the client's trusted CA set:** protect server authenticity and encrypt LDAPS/StartTLS connections.
2. **Service account bind passwords:** allow the application to open LDAP contexts with read/write permissions scoped by ACLs.

Both can break directory access if rotated out of sync. For instance, an LDAP server might start presenting a certificate signed by a new CA before JVMs trust that CA; or a bind password changes on the directory while some Spring instances still hold the old credential and repeatedly fail context creation.

This lesson in the **Operations** chapter of the **SPRING_LDAP** module helps learners:

- Distinguish the lifecycles of **server certificates**, **CAs/truststores**, **client certificates for mTLS**, and **bind passwords**.
- Plan rotations with overlap, update ordering, before/after checks, and recovery paths.
- Understand the effects of **JNDI contexts**, TLS handshakes, pooling, JVM truststores, and secret loading mechanisms.
- Verify LDAPS/StartTLS and binds with supporting tools without leaking credentials.
- Design health checks, alerts, lab tests, and incident playbooks when rotation fails.

Simulated examples use **Spring Boot 3.x, Java 17+, Spring LDAP**, URL `ldaps://ldap.example.org:636`, base DN `dc=example,dc=org`, and dummy data. Parameters, endpoints, and identities are illustrative. Real procedures must match your CA policy, directory server, secret manager, and deployment environment.

## 2. Two Changes, Two Distinct Trust Points

### 2.1. A TLS Certificate Is Not a Bind Password

| Component | Who Owns/Issues It? | What Does the Application Use It For? | Symptom When Wrong |
| --- | --- | --- | --- |
| **LDAP server leaf certificate** | Directory operator or certificate authority | Presented by server so client verifies identity and encrypts channel | TLS handshake/certificate validation fails |
| **Intermediate CA and trust anchor** | PKI/CA, distributed per policy | Client validates the certificate path up to a trusted CA | `PKIX path building failed` or chain validation error |
| **Server private key** | LDAP server/managed secret store | Proves server owns the key matching its certificate | Server cannot serve TLS properly; **never copy to clients** |
| **Client certificate/key (if mTLS)** | Client application/PKI | Authenticates client at TLS layer, if required by directory | TLS client-auth failure; distinct from simple bind password |
| **Bind DN** | Directory admin/schema | Identity used in an LDAP bind operation | DN not found, wrong account, or insufficient permissions |
| **Bind password** | Directory/secret manager | Authenticates LDAP simple bind as the service identity | LDAP result code 49 or authentication exception |
| **Bind account ACLs** | Directory operator | Restricts permitted search/lookup/modify operations | LDAP result code 50 or access rights failure |

**Key takeaway:** a valid TLS certificate does not guarantee bind succeeds; a successful bind does not prove the channel is securely TLS-configured if the application allows sending credentials over plain LDAP.

Use **LDAPS** (typically port 636) or **mandatory StartTLS** over LDAP (typically port 389) with hostname verification and proper CA trust. With StartTLS, upgrade the connection to TLS **before sending credentials**, and never permit silent fallback to unencrypted simple binds.

### 2.2. Components in the Connection Flow

~~~mermaid
flowchart LR
    A["Spring service"] --> B["LdapTemplate / LdapClient"]
    B --> C["ContextSource / JNDI context"]
    C --> D["TCP connection and TLS"]
    D --> E["LDAP directory server"]
    F["JVM truststore / CA bundle"] -.-> D
    G["Secret manager / env / volume"] -.-> C
    H["ACLs and bind account on directory"] -.-> E
~~~

The client checks TLS when **establishing a new secure channel**. Previously opened connections may keep using the old TLS session until closed or recreated. Replacing a CA file on disk does not guarantee running contexts or JVM trust managers reload it; verify actual runtime behavior and bean/pool lifecycles.

## 3. Pre-Flight Checks: What to Inventory Before Rotation?

First map all applications and real LDAP access paths.

| Question | Why It Matters |
| --- | --- |
| Does the app use LDAPS or StartTLS? | Determines how to verify handshakes and TLS configuration |
| What DNS hostname is used to connect? | The certificate must match the hostname the client connects to, not just physical hostnames |
| Does trust come from JVM truststore, container, or custom SSL socket factory? | Determines where to distribute CAs and whether JVM restarts are needed |
| Is the server cert rotating under the **same CA** or a **new CA**? | Under the same CA without leaf pinning, client trust anchors usually stay unchanged |
| Is certificate/public-key pinning enabled? | Leaf/key rotation may require updating pins beforehand |
| Does the app use JNDI pooling or `PoolingContextSource`? | Old connections and authenticated contexts can outlive config updates |
| Are secrets loaded from env vars, mounted files, or a secret manager? | Determines whether real hot reload exists or rolling restarts are required |
| How many instances, background jobs, crons, and services share the same bind DN? | Prevents leaving one consumer behind on the old password |
| Does the directory support two simultaneous valid credentials or two service accounts? | Determines whether zero-downtime password rotation is feasible |
| Are there read replicas, failover nodes, or referrals? | Must verify every reachable endpoint and every TLS path |
| Which ACLs does the bind account hold? | Post-rotation probes must verify **the exact least-privilege permissions needed** |

**Security note:** the inventory should list logical backend names, owners, certificate versions, and secret versions; never copy private keys, bind passwords, or full directory entries into tickets or operational logs.

### 3.1. Identifying the Current and New Certificates

Record auditable non-secret metadata: `notBefore/notAfter` validity dates, CA issuer, subject/SANs, **public certificate** fingerprint, key usage/extended key usage, change ticket ID, and host list. A public certificate fingerprint helps identify which version is being presented, but **never use a fingerprint as an excuse to blindly trust a certificate not approved by PKI**.

For LDAP endpoints behind a load balancer, different nodes may present different certificates during a rolling update. Verify both the logical DNS endpoint and individual nodes per operational policy; if SNI or TLS termination is used, make sure checks follow the exact path clients take.

### 3.2. Classifying Changes and Risk Levels

| Scenario | Change Client Truststore? | Change App Credentials? | Primary Risk |
| --- | --- | --- | --- |
| Renew leaf certificate, **same trusted CA**, same hostname | Usually **No** | No | Wrong chain/SAN deployed, pinning, unupdated nodes |
| Change CA/intermediate root trust anchor | **Yes**, if the new path is not yet trusted | No | Removing trust too early, handshake failures |
| Change hostname or connection endpoint | Maybe | Possibly no | SAN mismatch, differing DNS/LB and referrals |
| Rotate bind password of active account | No | **Yes** | Instances still using old secret, account lockout |
| Switch service bind DN/account | No | **Yes**, both DN and password | Non-equivalent ACLs, unapproved owner/scope |
| Rotate client certificate for mTLS | May need new client keystore | Not necessarily | Server client-auth trust and key/cert out of sync |

Rotate certificates or passwords only with designated owners verifying the change. Combining both in a single rollout complicates root-cause isolation and rollback; split into phases unless forced to execute simultaneously.

## 4. Certificate Rotation: Ordered Rollout to Avoid Outages

### 4.1. When Keeping the Same Trust Anchor

If only renewing a server leaf certificate signed by **the existing CA already trusted by JVMs**, the client truststore typically needs no change. Procedure:

1. PKI issues the new certificate with SANs matching the exact LDAP hostname; validate dates, issuer, chain, and format.
2. Directory operators verify the private key matches the leaf certificate and install the full chain per the LDAP server's procedure.
3. Rolling-update each LDAP node, watching new handshakes and per-node rollback readiness.
4. From a **fresh connection** on a client/test runner, verify TLS validation and a small LDAP bind/search.
5. Monitor TLS errors, authentication failures, latency, and instances that might still hold old connections.

Never export private keys from the server onto client machines for testing. If certificate/public-key pinning is used, coordinate pin updates with an overlap strategy even when the CA does not change.

### 4.2. When Changing CAs: Trust-Before-Switch, Remove-After-Verify

Changing CAs causes every JVM to reject the new certificate if the server is updated first. A multi-phase plan:

~~~mermaid
flowchart TD
    A["Current trust: old CA"] --> B["Prepare approved new CA"]
    B --> C["Distribute trust bundle with old CA + new CA"]
    C --> D["Roll out clients / open fresh TLS connections to verify"]
    D --> E["Update server certificate + chain via rolling update"]
    E --> F["Verify handshake/bind/search on all paths"]
    F --> G{"All dependencies on old CA gone?"}
    G -->|No| H["Keep overlap and resolve dependencies"]
    H --> F
    G -->|Yes| I["Remove old CA from truststore per policy"]
    I --> J["Roll out and perform final verification"]
~~~

**Logical sequence:**

- **Phase A – Preparation:** verify the new CA through trusted channels (PKI, out-of-band fingerprint, approval workflow). Never download a CA from an unknown endpoint and import it just to "make errors go away."
- **Phase B – Trust distribution:** configure clients to trust **both the old CA and the new CA** during a bounded transition window. Roll out or recreate JVMs/SSL contexts as needed so trust takes effect.
- **Phase C – Server certificate swap:** update LDAP nodes one by one, ensuring the complete certificate chain is served and SANs match client DNS names.
- **Phase D – Verification:** test **fresh connections** across every selectable path, including load balancers and read replicas, along with required binds/searches; watch for handshake errors across all instances.
- **Phase E – Narrow trust:** remove the old CA only after no server or application depends on it and the transition window closes.

**Overlap temporarily expands the trusted CA set**, so define a deadline, owner, and task to remove the old CA. Never let truststores grow indefinitely. If the old CA was **compromised**, do not mechanically extend overlap: emergency revocation and risk assessment may require cutting trust early while coordinating controlled mitigation.

### 4.3. JVM Truststores and Reload Caveats

A Java application may use the JDK's default truststore or a custom truststore (often PKCS#12). Example configuration at **JVM startup**:

~~~text
-Djavax.net.ssl.trustStore=/run/ldap-certs/truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

These are Java system properties, not YAML lines. Truststore passwords, if needed, must be managed by appropriate deployment and secret-manager mechanisms; avoid putting passwords directly on command lines, in build logs, crash dumps, or tickets. Restrict filesystem permissions strictly to the process that needs read access.

Notes:

- Replacing a mounted truststore file **does not guarantee** running TLS contexts or JNDI pools reload it.
- For safe rollouts, many environments prefer **versioning the truststore, restarting instances in batches, verifying, and continuing**, rather than assuming hot reload.
- During CA rotation, also check non-Java apps or workloads running different JVMs; `cacerts` can vary across base images and JDK versions.
- Updating a truststore does not replace hostname verification. Always verify hostname/SAN, certificate chain, validity dates, and approved trust anchors.
- With **StartTLS**, clients must fail closed when TLS upgrade or validation fails; never fall back to binding over unencrypted LDAP.

Never use `trustAll`, disable hostname verification, or blindly import a server's public certificate just to get past handshake errors. Such "fixes" defeat the security purpose of certificate rotation.

## 5. Verifying TLS with Tools in Test or Authorized Environments

The commands below are samples; run them against endpoints and CA files approved by administrators.

### 5.1. Inspecting the Server Certificate Over LDAPS

~~~bash
# Test a new TLS connection. The CA file is the approved trust bundle.
# -verify_return_error makes the command fail if validation errors occur.
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -verify_hostname ldap.example.org \
  -verify_return_error \
  -CAfile approved-ldap-ca.pem \
  -showcerts </dev/null
~~~

Inspect SAN hostnames, issuer/chain, expiration dates, and the `Verify return code` line. behind a load balancer, running once against the VIP does not prove every backend node matches: test individual nodes via authorized paths as well as the exact path the JVM connects through.

For StartTLS, OpenSSL supports `-starttls ldap` on builds compiled with that option; also test the **actual LDAP client's** behavior. Do not infer from an OpenSSL success that Spring LDAP requests StartTLS in the right order.

### 5.2. Verifying Bind Over TLS

~~~bash
# LDAPS: prompt for password interactively instead of passing it on the command line.
LDAPTLS_CACERT=approved-ldap-ca.pem ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=org" -W

# Mandatory StartTLS (-ZZ), only for environments using port 389.
LDAPTLS_CACERT=approved-ldap-ca.pem ldapwhoami -x -ZZ \
  -H ldap://ldap.example.org:389 \
  -D "uid=svc-reader,ou=service,dc=example,dc=org" -W
~~~

`-W` reads the password interactively instead of exposing it in shell history or process arguments. Use **test credentials or authorized credentials** per policy; never put real secrets in CI logs. Depending on the LDAP toolkit, CA setup and hostname verification can differ from the JVM; **testing with `ldapwhoami` does not replace testing from the live Spring LDAP/JNDI application**.

### 5.3. Verifying a Lightweight Search After Rotation

~~~bash
# The probe's base and attribute must be readable per approved ACLs.
LDAPTLS_CACERT=approved-ldap-ca.pem ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=health,dc=example,dc=org" -s base \
  "(objectClass=*)" objectClass
~~~

Probes should read only low-sensitivity entries/attributes at a sensible cadence. Never dump whole subtrees, list users/groups, or test production modifies just to verify a certificate. If the account lacks ACLs for the probe entry, that failure is not automatically a TLS error: separate handshake, bind, and search checks in your runbook.

## 6. Bind Password Rotation: Why Is It Harder Than Swapping Certificates?

Service accounts may be used to bind when creating contexts, searching DNs, or performing authorized modifies. Once a password changes on the server, **new contexts** using the old password fail immediately. Already-bound open contexts may continue running operations until closed, causing **uneven** rollout failures that can mask whether all instances actually updated.

Common symptoms:

- `javax.naming.AuthenticationException` or its Spring LDAP equivalent, LDAP result code **49**;
- Errors appearing only on newly restarted instances or when a pool opens a fresh connection;
- Rising bind failure rates after idle periods while queries on older connections still succeed;
- Account lockouts caused by applications repeatedly retrying invalid credentials;
- Infrequent background jobs or sync processes missed during the rotation.

### 6.1. Never Assume Two Simultaneous Passwords per Bind DN

Many directories allow only **one active valid password** per account unless the product explicitly provides grace passwords, dual credentials, or a dedicated mechanism. Thus "change password on server then rolling-update clients" creates a failure window; the reverse order also fails if the new password is not active yet.

Verify directory capabilities and organizational policies before promising **zero downtime**.

| Directory Capability | Rollout Approach | Conditions |
| --- | --- | --- |
| Supports **two active credentials** or grace period | Activate new password while keeping old password valid briefly; roll out clients; disable old | Verify real feature behavior; enforce deadline to retire old password |
| Allows **two service accounts** with equal least-privilege ACLs | Create account B with new secret; test ACLs; switch clients one by one; lock account A once unused | Audits and permissions stay tightly scoped; all consumers migrated |
| Single password per account, no overlap | Coordinated cutover with short error/downtime window or maintenance | Do not promise zero disruption; stop invalid-credential retries |
| Secret broker/provider supports transitional credentials | Follow provider runbook; verify all fresh connections | Never assume updating a secret file triggers automatic reload |

**Operational recommendation:** when strict zero downtime is required, the **two independent least-privilege service accounts** pattern is usually easier to control than rotating a single password in place, provided the directory and security policy permit it.

### 6.2. The Account A → B Pattern

~~~mermaid
sequenceDiagram
    participant Ops as Directory/Secret Operator
    participant Dir as LDAP Server
    participant App as Spring LDAP Instances
    Ops->>Dir: Create svc-reader-b with approved least-privilege ACLs
    Ops->>App: Distribute credential B via secret manager
    App->>Dir: Bind B on fresh connection + search probe
    Dir-->>App: Success and expected ACLs
    Ops->>App: Rolling switch instances from A to B
    App->>Dir: New connections use B
    Ops->>Dir: Audit whether A still binds
    Ops->>Dir: Lock/revoke account A after verification window
    Note over Ops,App: Never log, copy, or print passwords A/B
~~~

**Step-by-step:**

1. Directory operators approve account B with strictly the **same needed permissions**, appropriate base DN, TLS policy, and expiration.
2. Secret manager stores password B and grants read access to target workloads. Never put passwords in Git, plaintext CI variables, chat, or command lines.
3. On a **fresh connection** using B, test bind, probe search, and required operations safely (modifies only against test fixtures).
4. Update `bind DN + password` config per instance/consumer batch; restart or recreate `ContextSource`/pools via supported lifecycles.
5. Watch server bind audits to see if account A still appears; check background jobs, maintenance tools, post-idle reconnects, and failover paths.
6. Once certain every consumer uses B, revoke secret A and lock/disable account A per procedure; verify A can no longer authenticate.
7. Complete change records with owner, timestamps, test evidence, and next rotation date.

While both A and B are active, avoid widening ACLs or letting both accounts linger permanently. Temporary overlap privileges must have an explicit revocation deadline.

### 6.3. When Rotating the Same Account's Password Is Mandatory

For directories allowing only one password, schedule a coordinated **cutover window**:

- Stage and distribute the new secret version without activating client usage before the server accepts it.
- Pause non-essential LDAP batch jobs; announce maintenance if SLAs cannot absorb a brief error window.
- Change the password on the directory through approved admin channels.
- Immediately activate/roll out workloads with the new password, ensuring old contexts/pools are replaced safely.
- Verify **fresh connections** bind cleanly, probes confirm expected ACLs, and auth failures do not spike.
- Stop any instances still using the old password; prevent them from retrying continuously and locking the account.

**Rollback is not simply redeploying the old application image:** the old password may already be disabled on the directory. If cutover fails, follow a runbook to issue a valid replacement secret or switch to an approved backup account. Never arbitrarily "reset back to the old password" if that violates rotation policy.

## 7. Spring Boot and ContextSource: Where Passwords Come From and Whether They Reload

Example property configuration keeping secrets out of source code:

~~~yaml
# application.yml — Spring Boot application example only
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
    connect-timeout-ms: 1000
    read-timeout-ms: 2500

# Environment variables must be injected via secret deployment/secret manager.
# Never commit real passwords or print environment variable lists to logs.
~~~

Registering `LdapContextSource` and `LdapTemplate`:

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource directoryContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String bindPassword,
            @Value("${app.ldap.connect-timeout-ms}") int connectMs,
            @Value("${app.ldap.read-timeout-ms}") int readMs) {

        if (connectMs <= 0 || readMs <= 0) {
            throw new IllegalArgumentException("LDAP timeout must be positive");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);

        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout",
                Integer.toString(connectMs),
                "com.sun.jndi.ldap.read.timeout",
                Integer.toString(readMs)));

        // Simple illustration, not reusing contexts across calls.
        // Production may need a pool with validation, max size, and borrow timeout.
        source.setPooled(false);
        return source;
    }

    @Bean
    public LdapTemplate directoryLdapTemplate(
            LdapContextSource directoryContextSource) {
        return new LdapTemplate(directoryContextSource);
    }
}
~~~

Spring manages the lifecycle of the `LdapContextSource` bean above. Positive timeouts prevent indefinite hangs, yet **connect/read timeouts are not a full API deadline**; searches, binds, and retries can span multiple steps.

### 7.1. Why Updating a Secret in Kubernetes or a Secret Manager May Not Suffice

Two common scenarios:

- **Secret injected via environment variables:** running processes keep the environment snapshot received at startup. Updating the deployment secret **does not mutate values inside running processes**; a rolling restart/redeploy is normally required.
- **Secret mounted as a file or fetched directly from a secret manager:** files/values may update, yet the `ContextSource` bean and already-bound connections can retain old credentials. You need an explicitly designed, thread-safe reload mechanism that refreshes contexts/pools; never assume Spring LDAP hot-reloads passwords automatically.

Consequently, the **default safe strategy** without a proven reload mechanism is a rolling restart with the new config/secret version, verifying fresh connection creation after each batch.

Never call `setPassword(...)` on a shared `LdapContextSource` bean under multi-threaded traffic assuming all requests and pools switch cleanly to the new credential. Runtime rotation must respect library APIs and lifecycles, including creating fresh contexts, retiring old connections, and draining in-flight requests.

### 7.2. Testing New Certificates Also Requires Fresh Connections

TLS errors may stay hidden while an instance reuses an older LDAPS connection from a pool. A health check reusing a pooled context can report "UP" while **every brand-new connection fails** against the rotated certificate. To verify rotation, run a controlled probe forcing a fresh TLS handshake + bind rather than relying solely on pooled connections.

When using `LdapContextSource.setPooled(true)`, distinguish JNDI native pooling from wrappers such as `PoolingContextSource`. Each pooling mode has distinct limits, validation hooks, and context retirement semantics. With StartTLS, inspect pooling compatibility carefully; never reuse connections across incompatible TLS/bind states.

## 8. Layered Verification: TLS, Bind, Search, and Least Privilege

Never lump every failure into "LDAP down." After rotation, verify each layer independently:

| Layer | What to Verify | If It Fails, Inspect |
| --- | --- | --- |
| DNS/TCP | Host/port reachable without timeout | DNS, firewall, service endpoint, load balancer |
| TLS | Chain, CA trust, hostname/SAN, cert validity | Stale truststore, missing server chain, invalid/expired cert |
| Bind | Open fresh context with expected bind account | Old password, wrong bind DN, locked/expired account |
| Read probe | Small lookup/search in health/test OU | ACLs, schema, wrong DN, out-of-sync replica |
| Real business flows | Search users, groups, required attributes | New bind account missing permissions held by old account |
| Write test (lab) | Modify an allowed dummy entry | Modify ACLs, commit status, unintended privilege growth |
| Pool/idle | Borrow context after idle or reload | Stale connections, pool still holding old credentials |
| Failover/replicas | Fresh connections to every traffic-serving endpoint | Unupdated cert/account/ACLs on one node |

### 8.1. Health Checks Do Not Replace Dedicated Verification

Application health checks should be bounded, cheap, and side-effect-free. For example, given an `ou=health` entry readable by the service account:

~~~java
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryProbe {
    private final LdapTemplate ldap;

    public DirectoryProbe(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public boolean canReadProbeEntry() {
        return ldap.lookup(
                "ou=health",
                (AttributesMapper<Boolean>) attrs ->
                        attrs.get("objectClass") != null);
    }
}
~~~

This lookup only confirms the account can read the probe entry at check time. **It does not prove a fresh TLS handshake occurred** if a pool served an existing context, nor does it prove permissions for every business operation. Zero results, ACL denials, and missing DNs must be classified properly—never report "healthy" by swallowing exceptions.

For readiness, decide whether LDAP is mandatory to serve requests. Liveness should generally not fail solely because the directory is briefly unavailable, avoiding restart loops. For dedicated rotation checks, use an intentional low-frequency probe with least-privilege credentials.

### 8.2. Key Metrics to Watch

Monitor before, during, and after rotation:

- `ldap_tls_handshake_failures` or categorized client/server TLS error counts;
- `ldap_bind_attempts` split by success, auth failure, network, and server unavailable;
- `ldap_search_latency` and lookup/search error rates;
- `ldap_pool_active`, `ldap_pool_idle`, `ldap_pool_borrow_timeout` if exposed by the real pool API;
- Count of instances running the new secret/config version (non-sensitive version ID);
- `LDAP result code 49` and account lockout rates if directory metrics provide them;
- Error rate, p95/p99 latency, and retry amplification of LDAP-dependent APIs;
- Exporters/logs free of passwords, real DNs, filters, and certificate private keys.

Spring LDAP does not emit all of these out of the box; instrument at the right boundaries or collect from the LDAP server and secret manager as available. Never fabricate synthetic TLS handshake or pool metrics when unmeasurable.

## 9. Rollback Plans and Stop Thresholds

A solid rotation plan defines upfront **when to halt the rollout** and **what can actually be rolled back**.

| Situation | Detection Signal | Appropriate Action |
| --- | --- | --- |
| Clients do not trust new CA yet | TLS handshake fails on fresh connections | Pause server cert rollout; verify/distribute approved trust bundle |
| Server serves wrong SAN or chain | Hostname/PKIX validation fails on one or more nodes | Install valid cert/chain; never disable TLS validation |
| Only one LDAP replica fails | Errors isolated to one endpoint/node | Drain faulty node from LB per runbook and fix config |
| New secret B fails to bind | Invalid credentials for B | Halt client switch; inspect secret version/account B on directory |
| Secret B binds but search gets ACL denied | Result code 50 on business operations | Fix approved permissions or keep valid overlap account active |
| Multiple apps still use A past deadline | Bind audits still show A; background jobs fail | Locate remaining consumers and roll out before disabling A |
| Single-account password rotated, clients hold old | Widespread auth failures | Roll out valid new credential or approved maintenance plan |
| Pool retains old connections after update | Post-idle/restart error differences across instances | Close/recreate pools per lifecycle; force fresh-connection probe |
| LDAP server unresponsive, retries spike | p95 latency/throughput degrades | Halt rollout, cap retries/backoff; never retry bad passwords |

**Stop thresholds** should tie to pre-change SLOs and baselines: e.g., sustained rise in bind `auth error` rates, fresh TLS probe failures, or multiple instances unable to search. Exact thresholds depend on traffic volume; never treat a single isolated failed request as a universal abort condition.

### 9.1. Differences Between Certificate Rollback and Password Rollback

- For an **incomplete server certificate rollout**, you can revert to the old certificate **if it remains valid and unrevoked** and client trust bundles still include the old CA. Never roll back to a compromised key/certificate.
- For **CA trust rotation**, redistributing the approved trust bundle can restore clients, provided JVM reloads and server cert state are accounted for.
- For **single-account password rotation**, rolling back apps to credential A works only if A is still valid. Once A is changed/disabled, merely rolling back app images or old configs fixes nothing; issue a valid replacement credential or fail over to active account B.
- For **account A → B**, rolling back during the overlap window is straightforward while A remains valid; once A is disabled, follow proper account re-issuance and audit procedures.

## 10. Secret Security and Logging Throughout Rotation

Especially sensitive artifacts during rotation include bind passwords, keystore passwords, client private keys, server private keys, secret manager tokens, and identifying info in LDAP filters/DNs.

**Never place in logs or observability systems:**

- Raw passwords, `Authorization` strings, private key files, or `Secret` payloads;
- Bind DNs, entry DNs, or LDAP filters that can contain user data;
- Uncontrolled dumps of `ContextSource`, environment maps, request DTOs, or raw exception messages;
- Output from JNDI BER tracing (`com.sun.jndi.ldap.trace.ber`) in production;
- `javax.net.debug` output outside time-bound, security-approved diagnostic procedures.

**Permitted under policy:** change ticket ID, logical cluster name, verified public certificate version, **non-sensitive credential version ID**, operation kind, outcome, error category, elapsed time, rollout timestamp, and migrated instance count.

Example safe event:

~~~json
{
  "event": "ldap.rotation.verify",
  "backend": "primary",
  "rotation_kind": "bind_credential",
  "credential_version": "release_2026_11_b",
  "probe": "fresh_bind_and_lookup",
  "outcome": "success",
  "elapsed_ms": 83
}
~~~

Never log password fingerprints or password HMACs to "prove" two secrets match. Public **TLS certificate** fingerprints may be recorded in controlled audit systems, though a fingerprint alone does not replace CA trust or hostname verification.

### 10.1. Passwords and CLI Leakage Risks

Avoid dangerous examples like `ldapwhoami -w MySecret`, `curl -u user:password`, or echoing secrets in shells. In automation, prefer secret managers and secure input channels supported by your runner/tooling, disable shell `xtrace` when handling secrets, restrict temp-file permissions, and wipe temp files promptly.

A safer manual invocation is `ldapwhoami -W` to prompt interactively. If automated tests require supplying secrets, pass them via stdin/file descriptors or secure tool APIs rather than process arguments or logged pipelines.

## 11. Hands-On Scenario in a Test LDAP Environment

**Model:** two test LDAP nodes behind logical endpoint `ldap.example.org`, a Spring Boot service running two replicas, service account `svc-reader-a`, and replacement account `svc-reader-b` with ACLs reading dummy entries. Everything uses LDAPS with a managed truststore. Never practice with production accounts or certificates.

### 11.1. Lab Setup

1. Issue valid server certificates for the test hostname under verified old and new CAs with appropriate validity windows.
2. Create `ou=health` or a non-sensitive probe DN for test accounts.
3. Create bind accounts A and B with identical **least-privilege read permissions** and distinct secrets.
4. Enable categorized logging excluding DNs, filters, and passwords; track TLS and LDAP bind failure counts.
5. Run at least two application replicas to observe rolling updates.
6. Prepare rollback paths for each change: keep the old certificate valid and account A usable in the lab until B is verified.

### 11.2. Test Matrix

| Case | Scenario | Expected Behavior and What to Observe |
| --- | --- | --- |
| C1 | Connect over LDAPS with current CA | TLS handshake, bind, and lookup probe succeed |
| C2 | Server switches to new-CA cert before client trusts new CA | Fresh connections fail validation; no TLS fallback |
| C3 | Client trusts both old and new CAs | During overlap, both old and new nodes accept connections |
| C4 | New server cert has mismatched SAN | Hostname verification fails; do not disable verification |
| C5 | Server omits intermediate certificate | Validation may fail; install complete valid chain |
| C6 | Client retains pre-rotation context/pool | Old health check may stay green; fresh-TLS probe catches mismatch |
| C7 | Secret updated in secret manager without restarting env-var instances | Processes still use old version, confirming rollout is required |
| C8 | Account B binds successfully but cannot read probe | Classified as ACL issue, not TLS error |
| C9 | Roll replica 1 to B while replica 2 still uses A | Both operate during overlap; audits show both identities |
| C10 | Disable account A after verifying B | Only B works; zero clients continue binding as A |
| C11 | Rotate single account password with no grace window | Observe auth failure window and why zero downtime cannot be promised |
| C12 | Wrong secret or locked account | LDAP `invalidCredentials`; stop unconditional retries |
| C13 | One LDAP replica fails during rotation | Failover goes only to trusted endpoints; verify cert and ACLs |
| C14 | Inspect logs/traces throughout cutover | Zero passwords, raw DNs/filters, or private keys present |
| C15 | Rotate mTLS client cert (if test server enforces mTLS) | Server validates new client key/cert before simple bind |

Execute TLS/password-failure and account-lockout tests strictly in a **controlled lab directory**; never break production connectivity or alter real accounts to simulate failures.

### 11.3. Incident Analysis Exercises

Scenario A: 20 minutes after certificate rotation, 95% of HTTP API requests succeed while 5% fail with PKIX errors. Investigate whether instances differ in truststores/JVM versions, one LDAP node serves a broken chain, or stale connections remain open. Check **fresh handshakes per node** instead of running one search from a single instance.

Scenario B: After rotating `svc-reader-a`'s password, only newly restarted pods fail with code 49 while older pods keep searching cleanly. Explain why already-bound connections survive, why pooled readiness probes miss the failure initially, and why restarting every pod with the stale secret would worsen the outage.

Scenario C: Account B authenticates cleanly, yet modifying a fixture returns `insufficientAccessRights`. This proves TLS and credential B work while **ACLs are not equivalent**; never fix it by retrying or granting broad admin rights. Compare attribute scope, object classes, subtrees, and the ACL configuration admin account.

### 11.4. Completion Criteria

A lab run passes when it demonstrates:

- Clients verify certificate chains and hostnames on **fresh connections**;
- Trust overlap enables moving to a new CA without disabling TLS validation;
- New secret versions are genuinely used by new contexts rather than just updated on disk/config;
- The A → B workflow includes ACL verification and an explicit revocation point for A;
- Passwords never enter logs/command lines/traces and BER tracing stays off in operations;
- Health, metrics, and audits distinguish TLS, bind, ACL, pool, and business errors;
- The runbook defines stop conditions, owners, realistic rollbacks, and post-change verification evidence.

## 12. Proposed Production Runbook

### Phase 0 — Planning

- [ ] Inventory LDAP endpoints, applications, replica counts, service accounts, background jobs, and other consumers.
- [ ] Classify the change: same-CA leaf renewal, CA change, mTLS client cert, or bind password/account.
- [ ] Obtain new certificates/CAs or secret versions through approved systems; keep private keys and passwords out of tickets.
- [ ] Define SLOs, error baselines, stop thresholds, owners, and coordination channels across directory/PKI/app teams.
- [ ] Check overlap support; if the directory allows only one password, announce an appropriate maintenance/cutover window.

### Phase 1 — Preparation and Canary

- [ ] For CA changes: distribute the trust bundle with old+new CAs **before** swapping server certs; refresh JVM/SSL contexts via supported methods.
- [ ] For bind accounts: create/test account B or verify grace-period support really works.
- [ ] Deploy a canary on one instance or small group; test fresh TLS, bind, search, and least privilege.
- [ ] Verify error rates, latency, retries, and stale-pool metrics; confirm logs leak no credentials.

### Phase 2 — Observed Cutover

- [ ] Swap server certs across node batches or migrate clients to the new bind credential in sequence.
- [ ] Monitor health/readiness, fresh connections, auth errors, TLS handshakes, search/ACLs, and background jobs.
- [ ] Halt rollout if stop thresholds trip; never disable validation or retry bad passwords to mask errors.
- [ ] If pooling is enabled, drain/replace old connections per lifecycle procedures so new config takes effect.

### Phase 3 — Completion and Revocation

- [ ] Verify the entire fleet, all failover paths, and infrequently scheduled consumers.
- [ ] For CA changes: remove the old CA once dependencies are gone and the transition window closes.
- [ ] For account A → B: revoke secret A and disable A after confirming zero remaining binds as A.
- [ ] Archive test evidence, timestamps, non-sensitive public certificate fingerprints/secret version IDs, owners, and audit records.
- [ ] Schedule the next rotation and fold any incident lessons back into the runbook.

## 13. Mistakes to Avoid

1. **Swapping server certificates before updating CA trust** when clients do not yet trust the new CA.
2. **Disabling hostname verification or enabling trust-all** to silence PKIX errors.
3. **Assuming a new truststore file on a mounted volume is automatically reloaded by JVMs and pools.**
4. **Assuming an LDAP bind account supports two active passwords** without verifying the feature.
5. **Assuming updating a Secret object updates running Spring beans with the new password.**
6. **Testing only through an existing connection pool** without verifying a fresh TLS + bind connection.
7. **Continuously retrying `invalidCredentials`**, risking account lockout and higher directory load.
8. **Overlooking cron/background jobs**, infrequent consumers, or secondary LDAP replicas.
9. **Rolling back to an old app image after the old password was disabled**, breaking every request.
10. **Logging raw passwords, DNs, LDAP filters, or exceptions** in tickets, traces, metrics, or logs as rotation proof.
11. **Assuming bind success is enough** when the new account might lack required read/write ACLs.
12. **Leaving overlap open indefinitely**: old CAs and old service accounts must be revoked on schedule.

**Closing principle:** certificate rotation and bind password rotation in **Spring LDAP** are distinct workflows, yet both demand **ordered cutover, fresh-connection verification, layered observability, and realistic recovery plans**. Managing the lifecycles of `ContextSource`/pools, truststores, secret versions, and ACLs minimizes downtime without sacrificing connection or directory security.
