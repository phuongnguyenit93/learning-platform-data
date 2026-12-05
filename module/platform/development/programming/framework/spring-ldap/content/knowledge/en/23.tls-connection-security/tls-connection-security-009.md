# Testing TLS Connections in a Production-Like Environment with Spring LDAP

An application can query LDAP successfully on a developer machine yet fail immediately upon deployment because Java does not trust the certificate, the hostname mismatches the Subject Alternative Name (SAN), a load balancer routes to a node serving a different certificate chain, or the client sends a password before enabling StartTLS. Therefore, merely seeing an “LDAP connected” message is not enough to conclude the connection channel is secure.

This lesson walks through **testing TLS connections to LDAP in a production-like environment** (staging or pre-production) using OpenSSL, OpenLDAP tools, and a **Spring LDAP** application. The goal is to prove the backend establishes an encrypted channel **that authenticates the right server**, performs bind/search over that channel, and **fails safely** when TLS is misconfigured.

The scope covers both **LDAPS** (TLS established immediately on connect) and **StartTLS** (upgrading an LDAP connection to TLS *before binding*), `ContextSource`/`LdapTemplate` configuration, certificates/`truststore`, verification failures, pooling, certificate rotation, and acceptance procedures. Examples use **hypothetical** domains, DNs, accounts, and certificates; execute only in authorized environments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify which aspects of a production-like environment must match production so TLS testing is meaningful.
2. Distinguish between TLS handshake, certificate chain verification, hostname/SAN checking, and LDAP bind/search success.
3. Run smoke tests for **LDAPS port 636** and **StartTLS over LDAP port 389** using commands that verify certificates.
4. Configure Spring Boot/Spring LDAP to use an LDAPS connection together with the JVM truststore.
5. Structure positive and negative tests: untrusted CA, wrong hostname, expired certificate, StartTLS rejection, and faulty nodes.
6. Analyze real errors without confusing TLS errors, network errors, search permission errors, and `invalidCredentials`.
7. Build an acceptance checklist before enabling TLS for a user-facing LDAP system.

## 2. What Does “Production-Like Environment” Mean?

Staging does not need the same personal data or secrets as production. However, **the connection path, server identity verification, and operational mechanisms** must be similar enough for tests to catch failures that would occur in real deployment.

| Component | Must Resemble Production | Data/Values That Should Stay Separate |
|---|---|---|
| Java and Spring LDAP | JDK version, Spring Boot, Spring LDAP, JNDI, and TLS policy | Staging-specific URL settings |
| DNS and network | DNS resolution style, firewalls, proxies, load balancers, cross-subnet paths | Dedicated staging hostnames |
| LDAP endpoints | LDAPS/StartTLS, server type, backup nodes, certificate chains | Dedicated test servers and directory |
| PKI/trust | CA/intermediate model, SANs, chain depth, and truststore provisioning | Managed staging CAs and certificates |
| Connection identity | How service bind, search base, ACLs, and timeouts behave | Dedicated technical accounts and test passwords |
| Connection handling | Pooling, reconnect, idle timeout, health checks, and failover | Staging-appropriate load sizing |
| Observability | Logs, metrics, alerts, correlation IDs, and rollback process | Never emit real credentials or real user data |

To prevent data leaks, **never copy passwords or user data from production** into staging. Create test entries like `uid=ldap-tls-test,ou=people,dc=example,dc=org` and a service account with search permissions limited to necessary OUs. The transport should use a PKI representative of production but with staging-specific certificates and secrets.

### 2.1. Connection Diagram to Test

~~~mermaid
flowchart LR
    A["Spring Application<br/>JDK + truststore"] -->|"LDAPS 636 or<br/>StartTLS 389"| LB["DNS / LB / Proxy"]
    LB --> N1["LDAP node A<br/>server certificate"]
    LB --> N2["LDAP node B<br/>server certificate"]
    A -.->|"Verify CA, hostname, validity"| LB
    N1 --> D["Test directory<br/>DNs, schema, ACLs"]
    N2 --> D
~~~

**Key check:** an endpoint behind a load balancer can trigger handshakes with **multiple nodes** or different TLS termination layers. Succeeding against one node does not prove every connection path works. If TLS terminates at a proxy/LB, explicitly identify and secure **the hop from proxy/LB to the LDAP server** per security policy; never assume automatic end-to-end encryption.

## 3. Know Both TLS Connection Modes Before Testing

| Criterion | LDAPS | LDAP + StartTLS |
|---|---|---|
| Typical URL | `ldaps://ldap.stage.example.org:636` | `ldap://ldap.stage.example.org:389` |
| When does TLS begin? | Immediately when the client opens the connection | After the client sends a StartTLS request and the server accepts the upgrade |
| When may passwords be sent? | After TLS handshake and server verification succeed | **Only after StartTLS completes and server verification succeeds** |
| CLI testing | `openssl s_client -connect ...`, `ldapwhoami -H ldaps://...` | `openssl s_client -starttls ldap ...`, `ldapwhoami -ZZ -H ldap://...` |
| Typical misconfigurations | Trust chain, SAN, or wrong port | Server lacks StartTLS support, client does not require upgrade, bad pooling |

**Both LDAPS and StartTLS can satisfy connection encryption requirements** when properly configured and verified. The difference lies in where the TLS upgrade occurs in the protocol. There is no basis to consider `ldap://...:389` a secure connection if the client has not requested and completed StartTLS.

Within this lesson, pick **one primary approach** matching production and test it thoroughly; if the application supports both, run the corresponding test suite for each.

## 4. Preparation Before Running Commands

### 4.1. Test Parameters

Suppose the staging environment uses:

~~~text
LDAP_HOST:      ldap.stage.example.org
LDAP_LDAPS:     ldaps://ldap.stage.example.org:636
LDAP_STARTTLS:  ldap://ldap.stage.example.org:389
BASE_DN:        dc=example,dc=org
SEARCH_BASE:    ou=people,dc=example,dc=org
SERVICE_DN:     cn=svc-ldap-test,ou=system,dc=example,dc=org
TEST_USER:      uid=ldap-tls-test,ou=people,dc=example,dc=org
TRUSTED_CA:     ./certs/staging-ca.pem
~~~

The file `staging-ca.pem` should contain the trusted CA used to verify the staging LDAP certificate chain. This CA must be approved by PKI administrators and distributed through a trusted channel—**never grab an arbitrary certificate from an unverified connection and immediately trust it**.

Additional prerequisites: OpenSSL, OpenLDAP tools (e.g., `ldapwhoami`, `ldapsearch`), JDK `keytool`, and permission to view staging server/proxy logs. Commands below use POSIX shell syntax; on Windows, run inside a Linux container/WSL or adapt terminal syntax, tools, and paths accordingly.

### 4.2. Mandatory Conditions for Meaningful Tests

- Use **the hostname the application will connect to**, never substitute an IP unless the certificate has an IP SAN and the application actually uses the IP.
- The client has real network reachability to the LDAP endpoints and firewall/proxy layers mirroring production.
- Client and server clocks are synchronized; clock skew can make certificates appear “not yet valid” or “expired.”
- The test account has its own secret managed in a vault/secret manager; never put passwords on command lines, in repositories, logs, or URLs.
- Expected outcomes are defined for every case, with server observability available to distinguish TLS errors from LDAP bind/ACL errors.

## 5. Testing Handshake and Certificates with OpenSSL

### 5.1. LDAPS: Verifying CA and Hostname

On a test machine with OpenSSL, run:

~~~bash
openssl s_client \
  -connect ldap.stage.example.org:636 \
  -servername ldap.stage.example.org \
  -CAfile ./certs/staging-ca.pem \
  -verify_hostname ldap.stage.example.org \
  -verify_return_error \
  -showcerts < /dev/null
~~~

Option meanings:

| Option | What It Checks |
|---|---|
| `-connect` | Opens connection to the staging LDAP hostname/port |
| `-servername` | Sends SNI (if supported or required by endpoint) |
| `-CAfile` | Uses the trusted CA supplied by the PKI team |
| `-verify_hostname` | Checks hostname identity inside the certificate |
| `-verify_return_error` | Fails with an error if certificate verification fails |
| `-showcerts` | Prints the certificate chain for diagnostics |

**Expected outcome:** handshake succeeds with a policy-approved cipher and TLS version; certificate is within validity dates; signature chain verifies against the specified CA; `ldap.stage.example.org` matches the SAN; output includes a verification success indicator (such as `Verify return code: 0 (ok)`). Never rely merely on a TCP socket opening or OpenSSL printing a certificate.

If TLS goes through a load balancer, also test direct paths to individual nodes per design as well as the hostname the client actually uses. Never skip hostname verification just to get a “pass.”

### 5.2. StartTLS: Testing the Protocol Upgrade

For an endpoint allowing StartTLS:

~~~bash
openssl s_client \
  -starttls ldap \
  -connect ldap.stage.example.org:389 \
  -servername ldap.stage.example.org \
  -CAfile ./certs/staging-ca.pem \
  -verify_hostname ldap.stage.example.org \
  -verify_return_error \
  -showcerts < /dev/null
~~~

`-starttls ldap` instructs OpenSSL to perform the LDAP StartTLS exchange before the TLS handshake. Success demonstrates that the endpoint **supports the upgrade** and the certificate passed verification under the options above.

However, a passing OpenSSL check **does not verify that Spring LDAP actually requires StartTLS**. Test inside the Java application itself with the configured `ContextSource`/JNDI and StartTLS strategy; never infer from an `ldap://` URL that application binds use TLS.

### 5.3. Checking Certificate and TLS Version

When encountering errors, verify:

1. **SAN/hostname:** whether the actual DNS name or IP used by the client appears in a valid SAN.
2. **Certificate chain:** whether the server/proxy sends all required intermediate certificates and the root CA is in the client’s truststore.
3. **Validity:** whether `Not Before` and `Not After` match the test timestamp.
4. **Key usage/EKU:** whether the certificate was issued with proper TLS server purpose.
5. **TLS protocol/cipher:** whether the negotiated version is in the policy-approved list (typically preferring TLS 1.2/1.3 per organizational policy and server/client support).
6. **TLS across all nodes:** whether nodes behind the same DNS/LB share the same verification policy and valid certificate chains.

Never fix a handshake error by disabling CA verification, disabling hostname verification, or enabling prohibited ciphers/protocols. When testing failover, only use nodes/addresses authorized for testing by operations.

## 6. Testing Bind and Search **After** TLS Succeeds

OpenSSL verifies the TLS connection, but the application also needs proof that **LDAP bind and search** function properly over the protected channel.

### 6.1. LDAPS with `ldapwhoami`

~~~bash
LDAPTLS_CACERT=./certs/staging-ca.pem \
ldapwhoami -x \
  -H ldaps://ldap.stage.example.org:636 \
  -D "cn=svc-ldap-test,ou=system,dc=example,dc=org" \
  -W
~~~

Meaning: `-x` uses simple bind, `-H` targets the LDAPS endpoint, `-D` is the service account DN, and `-W` **prompts interactively for the password** instead of exposing it on the command line. With a valid CA config, success typically returns the bound identity:

~~~text
dn:cn=svc-ldap-test,ou=system,dc=example,dc=org
~~~

`LDAPTLS_CACERT` is a setting for **OpenLDAP command-line clients**; it does not automatically become Java’s truststore. Other LDAP clients may use their own trust configurations.

### 6.2. Mandatory StartTLS with `-ZZ`

~~~bash
LDAPTLS_CACERT=./certs/staging-ca.pem \
ldapwhoami -x -ZZ \
  -H ldap://ldap.stage.example.org:389 \
  -D "cn=svc-ldap-test,ou=system,dc=example,dc=org" \
  -W
~~~

`-ZZ` in OpenLDAP tools **requires StartTLS to succeed** before subsequent operations; if the server lacks support or TLS negotiation fails, the command must fail. Avoid optional StartTLS flags that permit continuing with an unencrypted login.

**Pass criterion:** LDAP never receives credentials from the application over a plaintext channel. If StartTLS cannot be activated, the flow must **fail closed** and never continue with simple bind over an unprotected connection.

### 6.3. Checking Search Permissions

~~~bash
LDAPTLS_CACERT=./certs/staging-ca.pem \
ldapsearch -x \
  -H ldaps://ldap.stage.example.org:636 \
  -D "cn=svc-ldap-test,ou=system,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=ldap-tls-test))" \
  uid cn
~~~

In the hypothetical staging directory, expected output:

~~~ldif
dn: uid=ldap-tls-test,ou=people,dc=example,dc=org
uid: ldap-tls-test
cn: LDAP TLS Test
~~~

This result shows **the service account** can find/read the test entry after LDAPS succeeds. It does not prove an end user’s password is valid; testing user authentication requires an additional **user bind** using a test account, over TLS, with a separately provisioned password.

If bind succeeds yet search returns empty or errors, distinguish among search base/scope/filter, schema, ACLs, and actual data. Never treat every failure as a “TLS error.” For request-supplied usernames, use `LdapQueryBuilder` or a safe filter builder in Spring LDAP; literal filters in CLI examples are only for fixed test data.

## 7. Configuring Spring Boot/Spring LDAP for LDAPS Testing

### 7.1. Using `spring.ldap`

For a Spring Boot application with Spring LDAP installed, an example `application-staging.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.stage.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Values are pulled from **environment variables or a secret manager**. For example, `LDAP_URL=ldaps://ldap.stage.example.org:636` and bind DN `cn=svc-ldap-test,ou=system,dc=example,dc=org`. Spring LDAP uses `ContextSource` to create connections; `LdapTemplate` uses that context for searches/lookups.

With **LDAPS**, the JVM uses JSSE TLS trust settings, such as a truststore specified via system property when launching the app:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/secure/config/ldap-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar app.jar
~~~

The truststore password (if needed) must be supplied via a secure secret/runtime mechanism and never hardcoded in docs or shared scripts. Truststores should be prepared and managed through PKI processes. Never point `javax.net.ssl.trustStore` directly at a certificate chain downloaded from an unverified host just to get past the handshake.

### 7.2. Importing the CA into a Controlled Truststore

Within a PKI-approved setup procedure, create or update a test truststore using JDK `keytool`:

~~~bash
keytool -importcert \
  -alias ldap-staging-ca \
  -file ./certs/staging-ca.pem \
  -keystore ./certs/ldap-truststore.p12 \
  -storetype PKCS12
~~~

The command may prompt for the truststore password. After importing, verify alias, subject, issuer, and fingerprint against the trusted CA info received **through the PKI administrative channel**:

~~~bash
keytool -list -v \
  -keystore ./certs/ldap-truststore.p12 \
  -storetype PKCS12 \
  -alias ldap-staging-ca
~~~

Trust the appropriate CA rather than arbitrarily adding individual server certificates and neglecting certificate rotation procedures. Depending on policy, organizations may manage trust anchors via JVM truststores, container images, runtime secrets, SSL bundles, or dedicated deployment mechanisms.

**Important:** success in `ldapwhoami` does not guarantee success in Java, because OpenLDAP tools and the JVM can use **two different CA stores**. Conversely, Java trusting the CA does not prove the application calls the right hostname. Run tests at both the CLI layer and inside the application itself.

### 7.3. Testing Queries via `LdapTemplate`

The service snippet below runs a smoke test searching for the expected entry; it does not handle login or HTTP authorization:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class LdapTlsProbe {
    private final LdapTemplate ldapTemplate;

    public LdapTlsProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findTestUser() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("ldap-tls-test");

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        attrs.get("uid").get().toString()
        );
    }
}
~~~

When `spring.ldap.base=dc=example,dc=org`, `base("ou=people")` searches under `ou=people,dc=example,dc=org`. Expected result is **exactly one** `uid=ldap-tls-test` in staging data. The query must fail with a connection error or throw the corresponding exception if TLS is rejected; never use a “catch all errors and return an empty list” handler that hides `SSLHandshakeException`.

### 7.4. Integration Testing with JUnit

A JUnit 5 integration test can run when the pipeline provides the approved staging endpoint and certificate:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("staging")
@EnabledIfEnvironmentVariable(
        named = "RUN_LDAP_TLS_IT", matches = "true"
)
class LdapTlsIntegrationTest {

    @Autowired
    private LdapTlsProbe probe;

    @Test
    void canSearchTestEntryThroughConfiguredTlsConnection() {
        assertThat(probe.findTestUser())
                .containsExactly("ldap-tls-test");
    }
}
~~~

**Scope of assertion:** this test verifies Spring LDAP can use the configured connection to search and retrieve expected data. It **does not automatically verify** complete security if the environment accidentally disabled certificate/hostname checks; therefore, add **negative tests** and configuration inspections. If using StartTLS, configure `ContextSource`/JNDI with the corresponding StartTLS strategy and run the same style of test over that connection path.

Never point tests at production LDAP, and never commit secrets or CA private keys. Run network tests on authorized staging environments; unit tests without real LDAP remain useful for verifying filter construction and result-handling logic.

## 8. Positive and Negative Test Matrix

The test suite should clearly state **conditions**, **expected behavior**, **layer to observe**, and **actual result**. Cases generating TLS errors should run against controlled endpoints/simulators; never intentionally break production certificates or ports.

| Scenario | Expected Outcome | Notes |
|---|---|---|
| Valid CA, hostname matches SAN, valid cert | Handshake passes; service bind/search pass | Positive baseline |
| Client does not trust server CA | Handshake fails; no bind password sent | Test JVM and CLI separately |
| Hostname used is absent from SAN | Hostname verification fails | Never disable verify to “pass” |
| Server omits required intermediate | Chain validation fails if client cannot build trust path | Evaluate server/LB chain |
| Certificate expired or not yet valid | TLS rejected per validation policy | Use test cert issued for negative case |
| Server/proxy lacks StartTLS support | `-ZZ` command and Java StartTLS path fail | No fallback to plaintext simple bind |
| LDAPS port closed | TCP connection fails/times out; must not report wrong password | Check DNS/firewall/LB |
| No protocol/cipher overlap | Handshake fails with negotiation error | Never weaken security below policy |
| User bind with wrong password after valid TLS | TLS passes; LDAP reports authentication error | Do not confuse with SSL error |
| Service account lacks search permission | TLS and service bind may pass; search errors/sees no entry | Distinguish ACL/schema/base |
| One node in cluster has bad cert | Path via that node must fail; detects inconsistent node | Test each failover path |
| Controlled cert replacement / CA rotation | Nodes/clients trust new chain per plan; no unintended outage | Monitor existing connections/pools |
| Server requires client certificate (if mTLS) | Only clients with valid identity connect | Requires client keystore separate from truststore |

### 8.1. Running Negative Tests Properly

For cases like untrusted CA, wrong SAN, or expired cert, use a dedicated **LDAP test endpoint or TLS proxy** stood up in staging to simulate them. Steps:

1. Run the positive test against a valid endpoint to establish a baseline.
2. Change **one factor** of the endpoint/CA in an isolated environment: an intentionally invalid certificate or hostname.
3. Launch a **fresh JVM** with the corresponding truststore and configuration to avoid cached `SSLContext`/connection pool effects from previous runs.
4. Confirm the handshake fails before LDAP bind, logs state the TLS error type, and **no authenticated LDAP session is created**.
5. Restore the positive configuration and re-run the smoke test.

If the server sends an invalid cert yet the application still connects/binds, that signals **certificate or hostname checks are disabled**; block deployment and investigate.

### 8.2. Testing No Downgrade to Plaintext

With StartTLS, the design must explicitly require TLS. When the endpoint rejects StartTLS:

- Never switch to `ldap://` and continue simple bind with a password.
- Never ignore StartTLS errors to attempt LDAP bind on the plain connection.
- Never use `LDAPTLS_REQCERT=never` in OpenLDAP or an “accept all” trust manager in Java to force tests to pass.
- Verify the application logs the secure connection error (with enough detail for operations) and returns an external response without exposing credentials.

With LDAPS, when port 636 fails, never silently retry unencrypted port 389. If failover configuration exists, every valid endpoint must satisfy the same TLS requirements.

## 9. Pooling, Failover, and Certificate Rotation

### 9.1. Pooling Can Mask Errors

When an application uses JNDI/Spring LDAP pooling, some requests may reuse connections that completed their TLS handshake earlier; rotating a server certificate does not immediately trigger a handshake on existing connections. Therefore:

- Test **fresh connections** after rotating certificates or CAs.
- Test **reused** connections, reconnects after idle timeout, and behavior when pools close.
- Configure pools to respect service account / user bind identity; never mix user-bound contexts into a service account pool.
- When using StartTLS, confirm the pooling mechanism properly supports the upgrade strategy; never assume all JNDI pooling modes are compatible.

### 9.2. Multi-Node Failover

In a multi-node setup, each node must:

1. Present a valid certificate chain for its actual hostname or the hostname clients connect to through the LB.
2. Support all required TLS versions/ciphers.
3. Have consistent LDAP bind/search/ACL configurations so requests do not fail unexpectedly upon node failover.
4. Be monitored for handshake failures after certificate rollouts.

A test pass should include **initiating fresh connections sequentially to each approved endpoint**, simulating loss of one node, and observing failover per configuration. If the LB prevents forcing traffic to individual nodes, coordinate with operations or inspect node logs/telemetry to verify rather than inferring from a single successful request.

### 9.3. Certificate Rotation

A certificate rotation process should include a phase for preparing the new trust anchor, deploying server certificates, testing every node, refreshing/restarting connections as needed, and removing the old CA only after all clients have migrated. Test both **fresh post-rotation connections** and **existing connections** against downtime tolerances.

Remaining time until expiration, upcoming expiration alerts, and rollback procedures should be agreed upon before rollout. Never treat “the TLS handshake passed last month” as evidence after a CA or server certificate has changed.

## 10. Layer-by-Layer Troubleshooting

| Symptom | Likely Failing Layer | What to Check |
|---|---|---|
| `UnknownHostException` or DNS resolution failure | DNS | Domain name, records, DNS environment |
| `Connection refused`, `Connect timed out` | Network / port / LB | Firewall, routes, port, backend nodes |
| `PKIX path building failed` | Java trust/certificate chain | JVM truststore, CA, intermediate certs |
| `No subject alternative DNS name matching ...` | Hostname verification | SAN and hostname in URL |
| `certificate expired` / `not yet valid` | Certificate validity or clock | NotBefore/NotAfter, NTP |
| `SSLHandshakeException` due to protocol/cipher | TLS negotiation | TLS version, ciphers, JDK/server policy |
| StartTLS extension rejected | LDAP protocol / StartTLS | Server support, ACLs, proxies, and client config |
| `invalidCredentials (49)` after handshake passes | LDAP authentication | Service DN/password or user credentials per context |
| `insufficientAccessRights (50)` | LDAP ACLs | Search/read rights for bind DN |
| `noSuchObject (32)` | LDAP directory/search | Base DN and entry location |

**Do not equate “TLS OK” with “LDAP login OK.”** A connection can complete the TLS handshake and still fail due to a wrong password or missing permissions. Conversely, if a certificate error occurs, never expose that technical cause on a login UI in a way that leaks infrastructure details.

### 10.1. Controlled TLS Debugging in the JVM

In an isolated test environment, JSSE debug can be enabled for a single run:

~~~bash
java \
  -Djavax.net.ssl.debug=ssl,handshake \
  -Djavax.net.ssl.trustStore=/secure/config/ldap-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar app.jar
~~~

Logs can reveal protocol/cipher selection, the certificate chain, and verification errors. **Enable only during necessary diagnostics**, restrict log viewing permissions, and turn off after testing. Never dump LDAP passwords, service account secrets, tokens, or sensitive entry contents.

Spring LDAP/JNDI may wrap TLS handshake errors inside connection exceptions/`NamingException` or Spring LDAP exceptions; when analyzing logs, inspect the **root cause** rather than relying solely on a generic “LDAP operation failed” message.

### 10.2. Common Mistakes

1. Testing only `openssl s_client` and concluding Java trusts the CA: **CLI and JVM have different truststores**.
2. Seeing TCP connect to port 636 succeed and assuming TLS passed: **neither certificate nor LDAP bind has been verified**.
3. Using an IP instead of a hostname to “make it connect” when the certificate only has a DNS SAN.
4. Trusting an arbitrary certificate downloaded from an unverified server.
5. Disabling hostname verification or installing a trust manager that treats all certificates as valid.
6. Using `ldap://` and believing that because the server also listens on 636, the app’s port 389 connection is automatically protected.
7. Testing only one node behind an LB, missing another node serving an old certificate chain.
8. Testing only an existing pooled connection instead of forcing a fresh connection after rotation.
9. Testing simple bind with a password on the shell command line, accidentally exposing it in shell history and process lists.
10. Catching all exceptions and returning `false`, causing TLS errors to be mistaken for wrong passwords.

## 11. Acceptance Checklist and Test Report

Here is a checklist applicable to a staging/pre-production test run:

| Item | Evidence to Record | PASS Criterion |
|---|---|---|
| Endpoint and network | Hostname, port, DNS/LB routes tested | All in-scope connection paths work |
| Certificate and chain | Subject/SAN, issuer, fingerprint, validity, chain | Matches hostname, not expired, trusted CA |
| Protocol/cipher | Negotiated TLS version/cipher | Complies with approved policy |
| OpenSSL LDAPS/StartTLS | Command output with certificate verification | Valid handshake for the connection mode used |
| LDAP bind | `ldapwhoami` with test account | Bind passes after TLS; wrong password rejected |
| LDAP search | `ldapsearch` or `LdapTemplate` | Returns test entry in expected scope and ACLs |
| Java truststore | JVM config and integration test | Spring LDAP genuinely connects and searches |
| Negative tests | CA/SAN/expiry/StartTLS fail cases | No plaintext bind, no disabled verification |
| Failover/pooling | Node logs, reconnect/fresh handshake | No bypassing faulty nodes; aligns with policy |
| Secrets/logs | Reviewed logs, secret config | No credentials/hashes logged; appropriate error codes |
| Rollback/rotation | Runbook scenario and drill results | Can safely rotate/restore certificates |

Operations teams can store a short report using the template below. Record only enough info for traceability; never put passwords or real entry contents into the document:

~~~text
Environment:         staging
App/JDK:             <version>
Spring Boot/LDAP:    <version>
Endpoint/TLS mode:   <hostname:port> / LDAPS or StartTLS
Truststore alias:    <approved alias>
Certificate issuer:  <approved CA>
Certificate SAN:     <verified hostname>
TLS version:         <negotiated version>
Service bind:        PASS/FAIL
Search test entry:   PASS/FAIL
Negative tests:      PASS/FAIL per case
Failover/rotation:   PASS/FAIL or NOT_APPLICABLE with reason
Timestamp & log ID:  <timestamp, correlation ID>
Approver:            <responsible team>
~~~

There is no “overall PASS” if a critical negative test shows the application still accepts an invalid certificate or falls back to plaintext. Any accepted test limitations must be explicitly documented for security sign-off before deployment.

## 12. Exercises and Self-Check Questions

### Hands-on Exercise

In staging with two LDAP nodes and DNS `ldap.stage.example.org`:

1. Use OpenSSL to verify the certificate chain/SAN for LDAPS and check both nodes via an authorized method.
2. Bind the service account using `ldapwhoami`, then search `uid=ldap-tls-test` with `ldapsearch`.
3. Run the Spring Boot integration test using the application’s own JVM truststore.
4. Stand up a test endpoint intentionally using an untrusted CA, verify the JVM **rejects** it and sends no bind password.
5. If StartTLS is present, test `ldapwhoami -ZZ` and block any plaintext fallback paths.
6. Simulate rotation in staging and test both fresh connections and pooled connections.

### Questions

1. Why can `openssl s_client` report a valid certificate while Spring LDAP still fails with `PKIX path building failed`?
2. In StartTLS, which step **must complete before** a simple bind containing a password?
3. An LDAPS connection completes its handshake yet `ldapsearch` finds no entry. What are possible causes?
4. Why is one successful request through a load balancer insufficient to validate the entire LDAP cluster?
5. After a server certificate change, why must you force creating fresh connections rather than just issuing requests over the existing pool?
6. When a user enters a wrong password over valid TLS, how should logs and responses classify the event?
7. If a server certificate has the wrong SAN yet the application still binds successfully, what should be investigated?

**Suggested Answers:** (1) CLI and JVM use different truststores/policies. (2) StartTLS upgrade along with certificate/hostname verification. (3) Base, scope, filter, ACLs, schema, or missing entry. (4) One node may serve the wrong cert/CA. (5) Old connections may have handshaken prior to rotation. (6) LDAP authentication error, not a TLS error; externally avoid disclosing account existence. (7) Hostname verification or certificate validation may have been disabled/bypassed.

## References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, connections, and LDAP operations.
- [Spring Boot LDAP Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): `spring.ldap` properties and configuring connections in Spring Boot.
- [OpenLDAP Admin Guide — TLS](https://openldap.org/doc/admin24/tls.html): CAs, certificates, and TLS requirements for OpenLDAP.
- [Java JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): truststores, TLS handshakes, and JSSE configuration.

## Conclusion

Testing TLS for Spring LDAP in a production-like environment must validate **the entire chain**: network path and endpoint → TLS handshake → CA/certificate chain → hostname/SAN → service bind → LDAP search or user bind → error handling and proper authorization. Combine OpenSSL, OpenLDAP tools, and integration tests using **the real Java truststore**, adding negative cases to prove the application rejects untrusted certificates and never sends passwords over plaintext connections. Finally, verify failover, connection pooling, and certificate rotation before approving production deployment.
