# Impact of TLS, Truststores, and Hostnames on Referred Servers

## 1. Scenario: Initial LDAP Connection Is Secure, Yet the Referral Fails

An application uses **Spring Data LDAP** to read entries via a repository or `LdapTemplate`. Connecting to LDAP server A over `ldaps://ldap-a.example.org:636` works normally. However, when searching under another branch, A returns a **referral** pointing to LDAP server B:

```text
Spring Boot Application
        |
        | (1) LDAPS: ldap-a.example.org:636
        |     TLS OK, bind OK, search ou=external
        v
  LDAP server A
        |
        | (2) LDAP referral:
        |     ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example
        v
  Application/JNDI receives referral
        |
        | (3) NEW connection to ldap-b.partner.example
        |     DNS -> TCP -> TLS -> cert verification -> bind -> Search
        v
  LDAP server B
```

At step (3), the application may encounter:

- `SSLHandshakeException` because **the CA that signed B's certificate** is not in the truststore used by the JVM.
- **Hostname verification** errors because `ldap-b.partner.example` does not match any DNS identity in B's certificate.
- Timeout/DNS errors because the application host cannot resolve or reach B's hostname.
- Bind/ACL errors because credentials used on A are invalid or lack permissions on B.
- **Security downgrade** risk if the referral points to `ldap://...` and the client follows it automatically without enforcing StartTLS.

**Key point:** successful TLS to A **does not guarantee** the security or availability of the connection to B. The *referred server* has its own endpoint, certificate, CA chain, hostname, and authentication policy.

This lesson belongs to the **Referrals and Topology** chapter of the `SPRING_DATA_LDAP` module. Learners should connect referrals to LDAP DNs, data partition boundaries, repository/`LdapTemplate` queries, connection security, and testing against real directories.

### After This Lesson, You Will Be Able To

1. Distinguish **referrals**, **continuation references**, **failover URLs**, and directory replicas.
2. Explain why TLS/CA/hostname checks must be performed **anew** when connecting to a referred server.
3. Identify risks of sending credentials over untrusted referrals or plaintext connections.
4. Configure JNDI `Context.REFERRAL` and Spring LDAP `ContextSource.setReferral(...)`.
5. Design an endpoint **allowlist** and a fail-closed referral-handling mechanism until verified.
6. Diagnose PKIX, SAN/hostname, truststore, DNS, referral loop, bind, and ACL errors.
7. Build an integration test matrix with two LDAP servers, including cases that must be rejected.

## 2. What Is a Referral in an LDAP Topology?

A directory can distribute data across multiple servers, naming contexts, domains, or organizations. For example:

```text
ldap-a.example.org
  dc=example,dc=org
    ou=people
    ou=external     ----referral---->
                                      ldap-b.partner.example
                                        dc=partner,dc=example
                                          ou=people
```

If A does not hold the requested entry but knows where it may be served, it can return one or more **LDAP URLs** so the client can continue the operation. Per RFC 4511:

- **Referral result**: an LDAP operation receives result code `referral` (**10**) with one or more URIs referencing other servers.
- **SearchResultReference** (*continuation reference*): during a Search, the server can return references telling the client to continue searching in data partitions not hosted on the current server.
- The client can choose **not to follow**, **follow automatically**, or **handle under explicit control** per API and policy.
- If following, the client must avoid **referral loops** and cap redirect count/depth.

A referral is not:

| Concept | What does it mean? | How does it differ from a referral? |
| --- | --- | --- |
| Referral | Server returns a URI pointing the client to where data lives or the request can be handled. | Client must decide whether to connect to the new endpoint. |
| Continuation reference | Reference appearing **within** the results of a Search spanning partitions. | Can appear alongside valid entries from the initial server. |
| Failover URLs | Application configures multiple initial endpoints, e.g., A1/A2. | List is preconfigured by the application, not necessarily returned via referral. |
| Replica / load balancing | Multiple nodes serving the same naming context. | Endpoints and certificates must be properly managed; does not inherently involve LDAP referrals. |
| LDAP Alias | Entry representing another name via alias/dereferencing rules. | Not a URL redirecting to another LDAP server. |
| DN | Hierarchical name of an entry, e.g., `uid=linh,ou=people,dc=example,dc=org`. | A DN is a data location/identifier, not a TLS hostname. |

A referral URL can carry **server, port, and target DN**, and sometimes attributes, search scope, and filter per RFC 4516 syntax. Example:

```text
ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example
```

Never blindly apply A's relative DN as if server B also uses `dc=example,dc=org`. B may serve a different naming context; a client following referrals must handle DNs/URLs per the LDAP contract.

## 3. What Changes When Moving from Server A to Server B?

Each TCP/TLS connection is a separate relationship between client and server:

```text
                   CONNECTION A                    CONNECTION B
  URL              ldaps://ldap-a.example.org      ldaps://ldap-b.partner.example
  DNS              A records of ldap-a             A records of ldap-b
  TCP              to port 636 of A                to port 636 of B
  TLS cert         certificate A                   certificate B
  Certificate SAN  ldap-a.example.org              ldap-b.partner.example
  Chain/CA         CA of A                         CA of B (may differ)
  Bind/ACL         principal with permissions on A may require a different principal
  Search base      OU/DN of A                      DN from referral URL
```

### 3.1. Three Independent Checks

To connect securely to **B**, all three must be verified together:

1. **Permitted endpoint identity:** is B on the list of servers the organization **allows** the application to contact? A referral from one server should never grant network access to an arbitrary new endpoint.
2. **Certificate trust:** is B's certificate chain signed/anchored to a valid CA in **the truststore the JVM actually uses**, is the certificate unexpired, and does it meet TLS requirements?
3. **Hostname matches certificate:** does the hostname the client uses to reach B match a valid DNS/IP identity in B's certificate?

These conditions are distinct:

| Case | Valid trust chain? | Hostname matches? | Allowed to proceed automatically? |
| --- | --- | --- | --- |
| B allowed, trusted CA, correct SAN. | Yes. | Yes. | Possible, **if** referral policy and credentials are also valid. |
| B uses an unimported internal CA. | No. | Possibly yes. | **No**; trust error. |
| B has a valid cert for `ldap-a`, but URL uses `ldap-b`. | Yes. | **No**. | **No**; hostname mismatch. |
| B has a valid cert, but is not on the allowlist. | Yes. | Yes. | **No**; good TLS does not replace endpoint authorization. |
| Referral only specifies `ldap://B:389`. | TLS not established. | Not checked yet. | Must not send simple bind unless client **enforces** successful StartTLS. |
| B passes TLS, but principal lacks permissions. | Yes. | Yes. | TLS may succeed, yet Bind/Search must still fail per policy. |

Never fix a hostname mismatch by disabling hostname verification, and never fix an untrusted CA with an "accept-all" custom trust manager. Those workarounds strip protection against spoofed servers.

## 4. TLS on Referred Servers: LDAPS vs. StartTLS

### 4.1. LDAPS

`ldaps://ldap-b.partner.example:636` specifies LDAP over TLS immediately when opening the connection. The JVM verifies the certificate chain and server identity before sending sensitive LDAP Bind/Search payloads.

With JNDI/Spring LDAP, an `ldaps://...` endpoint signals TLS channel configuration; you do **not** put certificates into an LDAP DN. Java JSSE uses the JVM/SSL context's truststore and TLS settings.

### 4.2. StartTLS

`ldap://ldap-b.partner.example:389` does not by itself denote an encrypted connection. To use StartTLS, the client must:

1. Open an LDAP connection without binding with sensitive passwords.
2. Request **StartTLS** on **that same connection**.
3. Complete the TLS handshake and verify server B's identity.
4. **Only after TLS is established and verified**, perform a simple Bind or exchange sensitive data.

Per RFC 4513, if using both StartTLS and Bind, execute StartTLS before Bind to protect credentials. Do **not** equate "the server supports StartTLS" with "the client actually upgraded successfully".

### 4.3. Referrals Can Strip Initial TLS Protection

```text
Application -- LDAPS 636 --> A              [TLS protected]
                               |
                               +-- referral: ldap://B:389
                                                    |
                                           [NO TLS YET]
                                                    |
                                   BIND credentials? <- must reject
```

JNDI's `Context.REFERRAL="follow"` requests **automatic following**; it does not mean a dedicated policy that **enforces StartTLS before binding** on every `ldap://` referral. Never assume A's TLS is "inherited" by B.

**Safe policy:** if the application does not reliably control StartTLS on endpoint B, allow referrals only to approved **`ldaps://`** endpoints. If the organization requires StartTLS, implement and test a dedicated path that fails closed when TLS negotiation fails—never fall back to plaintext.

## 5. Truststores: Why Is A Trusted While B Is Not?

A truststore is the set of certificates/CAs used by the **Java client** to build and validate a server's certificate chain. It is a truststore, not a keystore holding the **client's private key**.

### 5.1. Two Certificate Chains Model

```text
LDAP server A                             LDAP server B
  cert: ldap-a.example.org                 cert: ldap-b.partner.example
            |                                          |
       Intermediate A                             Intermediate B
            |                                          |
         Root CA A                                  Root CA B
            |                                          |
            +-------------------+----------------------+
                                |
                         JVM truststore
                     must trust the CA of the
                     actually contacted endpoint
```

If the JVM only trusts Root CA A, the initial connection to A works completely fine, but following a referral to B raises errors such as:

```text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed
sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
```

This signals that you need to check B's **chain/CA/truststore**, not that the LDAP account password is wrong. However, `PKIX` errors can also stem from a missing intermediate certificate, certificate validity issues, or other TLS/PKI settings—not solely an "unimported root CA".

### 5.2. Which Truststore Does Java Use?

With default JNDI LDAPS, TLS typically goes through **JSSE**. The trust source can be:

- The default JVM truststore, depending on the JDK/runtime and system configuration.
- A truststore specified via `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType`, and `javax.net.ssl.trustStorePassword`.
- A custom configured SSL socket factory/trust manager, if the application implements and integrates the proper APIs.

When specifying a custom truststore, **never assume it automatically merges with the JVM's default CAs**. A file containing only CA B can break previously working connections to A if CA A is no longer in the active trust set.

### 5.3. Creating a Controlled Test Truststore

Suppose administrators provided B's **public CA certificate** `partner-ca.pem` and verified its fingerprint via a trusted channel. You can create a PKCS#12 truststore with:

```bash
keytool -importcert -trustcacerts \
  -alias partner-ldap-ca \
  -file partner-ca.pem \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
```

`keytool` will prompt to create/enter a password. **Import only CAs/certificates whose provenance has been verified**; never download a certificate from an arbitrary endpoint and trust it just because a connection failed.

Inspect truststore contents:

```bash
keytool -list -v \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
```

To make the JVM use the truststore for a run, configure the relevant Java system properties, e.g.:

```text
-Djavax.net.ssl.trustStore=/etc/app/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

How the truststore password is supplied depends on the runtime environment and secret policy. Avoid placing `trustStorePassword` as a literal string in deployment docs, Git, or command lines visible in process listings. Manage secrets and file permissions via the environment's trusted injection mechanism.

**In particular:** the JVM truststore is shared infrastructure across Java applications. Never modify a shared JDK's `cacerts` without change control; use a dedicated managed truststore or explicit SSL context and test both A and B after changes.

### 5.4. When Is Trusting the CA Not Enough?

If B is signed by the same Root CA as A **but its hostname does not match**, the connection must still fail. TLS authentication encompasses both chain validation **and** endpoint identity verification.

A truststore does not solve:

- Referrals pointing to a hostname that DNS cannot resolve.
- Closed ports on B or a listener without TLS enabled.
- A certificate issued for a different host.
- A Bind principal lacking permissions on B.
- Policies prohibiting connections to endpoint B even with a completely valid certificate.

## 6. Hostname Verification: How Much Does the Name in a Referral Matter?

Consider a referral URL:

```text
ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example
```

The **reference hostname** (*reference identity*) is `ldap-b.partner.example`—the exact name the client uses in the URL for connection B. In a standards-compliant TLS setup, the server certificate must prove authorization for that name, usually via **Subject Alternative Name (SAN) DNS**.

### 6.1. Common Cases

| Referral URL | Issued SAN | Expected outcome |
| --- | --- | --- |
| `ldaps://ldap-b.partner.example:636` | DNS:`ldap-b.partner.example` | Hostname matches, if chain is also trusted. |
| `ldaps://ldap-b.partner.example:636` | DNS:`ldap-a.example.org` | **Mismatch**, even if CA is trusted. |
| `ldaps://directory.partner.example:636` | DNS:`ldap-b.partner.example` | Usually **does not match alias**, unless SAN also lists `directory.partner.example`. |
| `ldaps://192.0.2.20:636` | Only DNS:`ldap-b.partner.example` | IP in URL requires a matching IP identity; DNS SAN alone is insufficient. |
| `ldaps://directory.partner.example:636` | DNS:`directory.partner.example` | Can match when TLS termination/LB uses a cert for the alias. |

Domain names, IP `192.0.2.20`, and hostnames in the table are illustrative only.

### 6.2. DNS, CNAME, and Load Balancers

When DNS `ldap-b.partner.example` points via CNAME or A record to another physical host, certificate verification must still validate **the reference name used by the client**, never arbitrarily substituting the backend machine's reverse DNS name.

If a referral returns an internal node name `ldap-b-01.internal` while the certificate only has SAN `directory.partner.example`, the connection may fail. Valid fixes are:

1. Configure the referral URL to use the **certified hostname** reachable by clients.
2. Issue a new certificate with an appropriate SAN for the actual endpoint, per PKI policy.
3. Align routing/load balancers so the DNS name in the referral matches where TLS terminates.

**Never** disable hostname verification, add `trust-all`, or hardcode a custom verifier to accept every endpoint.

### 6.3. Referral Hostname Differs from LDAP DN

```text
ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example
        ^^^^^^^^^^^^^^^^^^^^^^    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        hostname to verify against     target DN of LDAP Search
        certificate SAN                (schema/ACL/data path)
```

Adding `dc=partner,dc=example` to `ContextSource.base` cannot fix a mismatch between `ldap-b.partner.example` and the certificate SAN. They operate at two different layers: **TLS server identity** and **LDAP namespace**.

## 7. Referrals and Credentials: A Risk Bigger Than Connection Errors

For JNDI, a referral does not merely change the endpoint. When following, the provider can reuse **environment information** from the initial context, including authentication settings and credentials. Oracle's documentation on `ReferralException.getReferralContext()` notes that if no other environment is supplied, the referred context may be created using the old environment, including authentication-related properties.

This creates a risk:

```text
Context A:
  principal = uid=svc-reader,ou=service-accounts,dc=example,dc=org
  secret    = ********
        |
        | referral to server operated by another party
        v
Server B may receive authentication requests or info
that the application did not intend to share with B.
```

A valid TLS certificate for B **only verifies endpoint B's identity**; it does not prove that **B is authorized to receive A's credentials**. Conversely, B may have a different service account, a different trust domain, or only permit anonymous reads.

### 7.1. Rules for Protecting Credentials

- Never auto-follow referrals to servers not approved by the data/PKI owner and security team.
- Never transmit simple bind credentials over unprotected `ldap://`.
- If B belongs to another trust domain, provision a **separate bind account for B** with least privilege; never blindly reuse A's credentials.
- Enforce an allowlist on **hostname/port/scheme**, DN scope, operation type, and network policy.
- Cap redirect depth/hops and prevent referral loops.
- When encountering an unexpected referral, **fail closed** or handle manually under strict control—never "try every URL until one succeeds".
- Protect and monitor secrets at runtime; do not print `ReferralException.getReferralInfo()` verbatim to public logs if URLs contain sensitive data.

### 7.2. LDAP Referrals Are Also Network Redirection Vectors

A malicious or misconfigured referral URL can cause an application to attempt connections to unexpected hosts, creating a risk similar to **server-side request forgery (SSRF)**. Even with a PKI-valid hostname, unapproved endpoints must still be rejected.

Do not use **DNS resolution** as the sole authorization criterion: an allowed name must be bound to domain, port, identity, and egress policy; DNS can change or resolve to unexpected addresses.

## 8. JNDI: ignore, follow, and throw

JNDI configures referrals via `Context.REFERRAL`, i.e., property `java.naming.referral`:

| Mode | Meaning | Security notes |
| --- | --- | --- |
| `ignore` | Do not auto-follow; follow JNDI/provider semantics. | With LDAPv3, provider may send ManageDsaIT control; does not guarantee silent ignoring. |
| `follow` | Automatically follow referrals. | **Dangerous if URL/credentials/TLS are unvetted**; client may connect to B unintentionally. |
| `throw` | Throw `ReferralException` when encountering a referral. | Gives the application a chance to inspect/apply policy before connecting; code must handle exceptions during search iteration too. |

Per Oracle's JNDI docs, `ignore` is the default and interacts with the Manage Referral Control (RFC 3296). Some servers, especially in certain Active Directory topologies, can still raise `PartialResultException` when continuation references are not followed.

**Never** treat `PartialResultException` as "query complete" when business logic requires full results across branches. Configuring Spring LDAP to ignore `PartialResultException` can lead to **silent data loss**.

### 8.1. Illustrative JNDI Configuration

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.InitialDirContext;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL,
        "ldaps://ldap-a.example.org:636");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL,
        System.getenv("LDAP_BIND_DN"));
env.put(Context.SECURITY_CREDENTIALS,
        System.getenv("LDAP_BIND_PASSWORD"));
env.put(Context.REFERRAL, "throw");
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "5000");

InitialDirContext ctx = new InitialDirContext(env);
// Searching and closing the context are shown in the next section.
```

Note: this snippet intentionally uses `"throw"` rather than auto-following. Both the initial connection and any approved follow-up connection require independent TLS/credential policies.

### 8.2. Catching Referrals During Search and Result Iteration

A referral can be signaled at the `search` call **or while iterating `NamingEnumeration`**. Java 17 example:

```java
package com.example.directory;

import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.ReferralException;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class ReferralDiagnostics {
    private ReferralDiagnostics() {}

    public static void inspect() throws NamingException {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
            "ldaps://ldap-a.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
            System.getenv("LDAP_BIND_DN"));
        env.put(Context.SECURITY_CREDENTIALS,
            System.getenv("LDAP_BIND_PASSWORD"));
        env.put(Context.REFERRAL, "throw");
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        InitialDirContext ctx = new InitialDirContext(env);
        NamingEnumeration<SearchResult> results = null;
        try {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
            controls.setReturningAttributes(new String[] {"uid"});
            results = ctx.search(
                "ou=external,dc=example,dc=org",
                "(objectClass=inetOrgPerson)",
                controls
            );
            while (results.hasMore()) {
                SearchResult item = results.next();
                // Only process attributes that are genuinely needed.
            }
        } catch (ReferralException referral) {
            Object info = referral.getReferralInfo();
            // DO NOT call getReferralContext() yet: must validate URL,
            // scheme, host, port, DN, and credential policy.
            throw referral;
        } finally {
            try {
                if (results != null) results.close();
            } finally {
                ctx.close();
            }
        }
    }
}
```

The example intentionally **stops on encountering a referral** instead of forwarding credentials to an unchecked host. The `info` variable is untrusted input requiring policy evaluation. Never call `getReferralContext()` before having an allowlist/TLS configuration and appropriate authentication; that API can pull authentication properties from the original context.

A full manual follow flow requires managing multiple referral URLs, exceptions/continuation references, re-issued requests, context resources, hop counts, and credential separation. This lesson only illustrates **the safety stop point**, not encouraging rolling a naive production LDAP referral engine from scratch.

## 9. Spring LDAP: Referral Policy on ContextSource

Spring LDAP provides `AbstractContextSource.setReferral(String)`, typically configured via `LdapContextSource`. Valid values are `ignore`, `follow`, or `throw`; the JNDI provider executes the corresponding behavior.

### 9.1. Fixed and Fail-Closed Configuration

```java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfig {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setReferral("throw");
        // Spring invokes the bean's init lifecycle and creates contexts on demand.
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        LdapTemplate template = new LdapTemplate(source);
        // Do not treat PartialResultException as a successful Search.
        template.setIgnorePartialResultException(false);
        return template;
    }
}
```

And `application.yml`:

```yaml
directory:
  ldap:
    url: ${LDAP_INITIAL_URL:ldaps://ldap-a.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Notes:

- `setReferral("throw")` tells the provider to flag referrals, which does not mean every `LdapTemplate` method throws a **raw** checked `javax.naming.ReferralException`. Spring may **translate or wrap the exception**; if you must orchestrate referrals by URL, build a dedicated JNDI layer or inspect the exact framework contract/version.
- `setIgnorePartialResultException(false)` avoids **hiding** unprocessed partial results; it does not turn a referral into an empty list.
- ODM's `@Entry(base=...)` and `spring.ldap.base` govern LDAP DNs, **not** certificate trust or TLS hostnames.
- In applications with multiple `ContextSource` beans, explicitly specify which bean repositories and `LdapTemplate` use; do not assume repositories automatically pick the right credentials for B.
- Use `setReferral("follow")` only if **every target that could appear in a referral** is controlled, tested, and compliant with network/TLS/credential policies. The `follow` API offers no built-in per-URL hostname allowlist.

### 9.2. What If Two Valid Servers Are Already Known?

For small topologies with clear contracts, a less surprising option is configuring **two separate `ContextSource` beans**:

```text
LdapContextSource A
  url=ldaps://ldap-a.example.org:636
  bind=svc-a (least privilege A)
  trust policy=CA/SAN A

LdapContextSource B
  url=ldaps://ldap-b.partner.example:636
  bind=svc-b (least privilege B)
  trust policy=CA/SAN B
```

The application service chooses **configured and approved** endpoints instead of accepting arbitrary URLs from LDAP responses. This cannot replace referrals in all dynamic topologies, but it makes ownership and credential boundaries far easier to enforce when data distribution is fixed.

## 10. Validating Referral URLs Before Connecting

A referral URL is **input from another server** and should never be used directly to open a connection without validating scheme/host/port, query conditions, and policy.

### 10.1. Minimal Endpoint Allowlist Example

This code checks **one mandatory condition**; it is not a complete referral-handling system:

```java
package com.example.directory.security;

import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class ReferralEndpointPolicy {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("ldap-b.partner.example");

    private ReferralEndpointPolicy() {}

    public static boolean allow(String rawUrl) {
        final URI uri;
        try {
            uri = URI.create(rawUrl);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (!"ldaps".equalsIgnoreCase(uri.getScheme())) {
            return false; // Do not follow plaintext LDAP.
        }

        String host = uri.getHost();
        if (host == null ||
                !ALLOWED_HOSTS.contains(host.toLowerCase(Locale.ROOT))) {
            return false;
        }

        if (uri.getRawUserInfo() != null || uri.getFragment() != null) {
            return false;
        }

        int port = uri.getPort();
        return port == -1 || port == 636;
    }
}
```

**Limitations:** the policy above does not yet validate that the LDAP URL contains an allowed DN/filter/scope, prevent referral loops, check DNS/IP egress, construct an `SSLContext`, or select credentials for B. Never treat a `true` return value as proof that a referral is "completely safe". In production, follow only after verifying:

1. Full URI and **LDAP URL** syntax conforms to RFC 4516.
2. Scheme, hostname, port, and **target network** are approved.
3. DN/search scope/filter in the URL stay within permitted business bounds.
4. TLS handshake with B succeeds, chain is trusted, and SAN matches hostname.
5. Bind identity is chosen separately or authorized for B without exposing A's credentials.
6. Redirect count, loop detection, timeouts, and result count limits are enforced.

If a referral contains multiple URIs, do not blindly fall back to the next URI after the first fails TLS; fallback must follow the same policy. **Never switch to a less secure endpoint just to finish a query.**

## 11. Diagnosing by Error Type

| Error / symptom | Layer | Possible cause | Safe investigation |
| --- | --- | --- | --- |
| `PKIX path building failed` | TLS chain trust | CA B untrusted, missing intermediate, invalid chain. | Compare B's chain against the actual JVM truststore; verify CA provenance before importing. |
| `No subject alternative DNS name matching ...` | TLS hostname | Referral URL uses an alias/node absent from SAN. | Inspect URL and SAN; fix referral URL or issue a valid certificate. |
| Unclear `SSLHandshakeException` | TLS | Protocol/cipher mismatch, expired cert, mTLS, chain/hostname. | Inspect cause chain, server logs, and JSSE debug in lab. |
| `UnknownHostException` | DNS | Name B cannot resolve from the application host. | Test DNS from inside the exact pod/container/VM, not just a dev laptop. |
| `ConnectException: Connection refused` | TCP | Wrong port, firewall, or B listener down. | Check scheme/port, firewall rules, and service config. |
| `SocketTimeoutException` | TCP/network/LDAP | Routing, firewall, slow or hung server. | Enforce bounded timeouts; inspect DNS, network, and request path. |
| `AuthenticationException` / LDAP 49 | LDAP Bind | A's credentials invalid on B or account locked. | Verify identity/secret **authorized on B**; never use admin as a workaround. |
| `NoPermissionException` / LDAP 50 | LDAP ACL | Bind succeeded but lacks rights on DN/attribute on B. | Review B's ACL policy and business requirements. |
| `NameNotFoundException` / LDAP 32 | LDAP namespace | DN in referral does not exist or wrong base/scope. | Verify actual DN on B with a test account. |
| `ReferralException` | LDAP client policy | `throw` mode active and referral encountered. | Inspect referral URL and policy; do not auto-follow blindly. |
| `PartialResultException` | Search references | Unprocessed continuation reference encountered. | Check referral policy; do not swallow error if full data is required. |
| Loop A → B → A | Topology/client follow | Referral cycle/misconfiguration. | Cap hops, log endpoint/request pairs, and fix topology. |
| Query returns few results | Search/ACL/referral | Only some branches searched or references ignored. | Compare per-server test queries against business scope. |

Many underlying TLS exceptions are wrapped by JNDI in `javax.naming.CommunicationException` and then translated by Spring LDAP into runtime exceptions. When diagnosing, inspect the **cause chain** rather than only the outer service-layer exception class name.

### 11.1. Distinguishing PKIX from Hostname Mismatch

```text
Untrusted CA:
  B sends cert -> JVM cannot build chain to trust anchor -> PKIX error

Hostname mismatch:
  B sends cert, valid chain -> SAN lacks hostname from referral URL
  -> endpoint identification error

Both cases must fail, but their remediations are DIFFERENT.
```

Importing a new CA can only resolve trust; it **cannot fix a wrong SAN**. Changing a referral hostname is valid only when the new hostname is permitted, DNS points to the right endpoint, and the certificate validly asserts that identity.

## 12. Practical Troubleshooting Workflow from A to B

Use only test endpoints or authorized environments. Never swap production truststores/certificates, disable hostname verification, or test binding with real secrets against unapproved hosts.

### Step 1 — Identify the Actual Referral URL

Record at minimum:

```text
Initial URL  : ldaps://ldap-a.example.org:636
Referral URL : ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example
Operation    : Search
Filter       : (uid=linh)
Bind alias   : svc-directory-reader
```

Never output raw secrets, tokens, or full sensitive LDAP entries. Never assume B shares the same `base DN` as A.

### Step 2 — Check DNS/TCP/TLS for B Independently

On the actual machine running the application:

```bash
nslookup ldap-b.partner.example
```

If OpenSSL is available and you have a trusted test CA:

```bash
openssl s_client \
  -connect ldap-b.partner.example:636 \
  -servername ldap-b.partner.example \
  -verify_hostname ldap-b.partner.example \
  -CAfile partner-ca.pem \
  -verify_return_error
```

Check certificate subject/SAN, chain, and verification output. This command tests **TLS**; it does not prove LDAP bind, ACLs, or that the JVM uses the right truststore. A successful OpenSSL session does not guarantee Java succeeds if Java uses a different CA set.

### Step 3 — Inspect the JVM Truststore

```bash
keytool -list -v \
  -keystore ldap-truststore.p12 \
  -storetype PKCS12
```

Confirm CA B was imported properly; confirm CA A remains if the custom truststore replaces the default; ensure no unapproved certificates are present. Check actual startup flags and JDK/container images, not just local dev settings.

### Step 4 — Test Direct LDAP Bind/Search to B

**Only after endpoint, TLS, and credentials are approved**, use a test bind account with permissions on B:

```bash
ldapsearch -x \
  -H "ldaps://ldap-b.partner.example:636" \
  -D "uid=svc-partner-reader,ou=services,dc=partner,dc=example" -W \
  -b "ou=people,dc=partner,dc=example" \
  "(uid=linh)" dn uid cn
```

With `ldapsearch -b`, the DN is passed **in full**. In `LdapTemplate` configured with `ContextSource.base`, DNs in typical operations are relative to that base. Testing B directly isolates TLS/ACL/B issues from client-side referral issues.

### Step 5 — Compare Against the Running Application

When direct queries to B work but application referral following fails:

1. Check `Context.REFERRAL` / `ContextSource.setReferral`.
2. Check the JVM truststore, certificate identity, and exact hostname used by JNDI.
3. Check the actual credentials used during `getReferralContext()` / auto-follow.
4. Check DNS/routing **inside the pod/container** and connection pooling.
5. Check whether the referral URL specifies a different DN/filter/scope than the initial query.
6. Check whether errors/partial results are being hidden by the Spring service.

In an isolated test environment, Java JSSE diagnostics can be enabled:

```text
-Djavax.net.debug=ssl,handshake
-Djava.security.debug=certpath
```

SSL debug flags generate verbose logs containing sensitive infrastructure metadata; restrict duration and access permissions. Never leave these debug flags enabled continuously in production or publish full logs.

## 13. Impact on Spring Data LDAP Repositories/ODM

Repositories help query and persist entries:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findBySurname(String surname);
}
```

`DirectoryPerson` is an ODM entity mapped with `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute`; the example omits the full entity definition to stay focused on referrals.

**Repositories do not automatically provide the following guarantees:**

- Adding Server B's CA to the truststore.
- Adjusting DNS/SAN hostnames for referral URLs.
- Initiating StartTLS when a referral URL is `ldap://`.
- Selecting appropriate least-privilege credentials for each domain/trust boundary.
- Preventing SSRF from referrals pointing to unauthorized endpoints.
- Ensuring Search returns complete data when a continuation reference is skipped.

In a `findBySurname` call, the initial Search may fetch results from A and then encounter a continuation reference to B. If the application sets `ignorePartialResultException=true` to silence the issue, results may omit people on B. **"No results" is different from "could not retrieve results"**.

If data spans multiple domains/trust boundaries and high accuracy is required, design an explicit query-orchestrating service:

```text
HTTP request -> DirectorySearchService
                       |
                       +-> Repository/Template A
                       |
                       +-> Repository/Template B
                       |
                       +-> Merge results by business key
                           + report per-branch source/error
```

This approach applies when sources are preconfigured, validly queryable, and approved; it is not a universal solution for arbitrary dynamic LDAP topologies. When merging, control duplicate DNs/UIDs, authorization, and result completeness.

## 14. Integration Testing: Must Include Rejection Cases

Unit tests can confirm code returns `false` for referral URLs outside an allowlist. They **do not prove** TLS handshakes, CA chains, hostname verification, or credential isolation actually work. Integration tests require **two separate LDAP servers** and test PKI infrastructure.

### 14.1. Suggested Lab Topology

```text
ldap-a.lab.example  -- LDAPS (CA-A) ->  initial directory
   |
   +-- referral to:
           ldaps://ldap-b.lab.example:636/ou=people,dc=partner,dc=lab
           |
           +-- LDAP B, cert SAN=ldap-b.lab.example (CA-B)

Application:
  LAB truststore contains valid CA-A + CA-B
  policy only allows ldap-b.lab.example:636
  principals A and B are provisioned with least privilege
```

All hostnames above are illustrative, not public endpoints. Never test TLS downgrades by sending production credentials to `ldap://`.

### 14.2. Test Matrix

| Scenario | Lab variation | Expected outcome |
| --- | --- | --- |
| Happy path | B has trusted cert/correct SAN, `ldaps` URL, allowed host. | TLS to B succeeds; query obeys B's permissions. |
| CA-B untrusted | Truststore only holds CA-A. | **TLS fails**; no fallback to plaintext. |
| B cert wrong SAN | Valid cert, but SAN only lists another host. | **Hostname verification fails**. |
| B cert expired | Use an expired cert in test environment. | **TLS fails**; verification not disabled. |
| `ldap://` referral | A refers to plaintext B:389. | Policy rejects when mandatory StartTLS flow is absent. |
| Referral host not in allowlist | A returns unexpected URL. | Does not connect; does not send credentials. |
| Referral to disallowed port | URL points to port other than 636. | Rejected by endpoint policy. |
| B uses different principal | A's credentials invalid on B. | Auth error reported clearly; does not escalate or try admin. |
| B binds but lacks read ACL | Reader lacks Search/Read rights. | Records partial/unavailable per business rules; does not assert user does not exist. |
| DNS B fails from container | Hostname in referral does not resolve. | Reports DNS/connection error; does not misdiagnose as schema error. |
| Loop A → B → A | Two servers refer back to each other. | Stops at hop limit; no infinite loop. |
| B unavailable after A returns entries | Shut down B mid-Search. | Returns error/marks partial; never silently treats data as complete. |
| Replacement truststore missing CA-A | Import only CA-B into new truststore. | Observe A start failing; fix CA set instead of disabling TLS. |
| Referral with strange DN | B URL points outside approved subtree. | Rejected by DN/scope policy despite valid TLS. |

### 14.3. Safe Testing with JUnit 5

A unit test for the allowlist requires no network connections:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ReferralEndpointPolicyTest {

    @Test
    void acceptsApprovedLdapsHost() {
        assertThat(ReferralEndpointPolicy.allow(
            "ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example"
        )).isTrue();
    }

    @Test
    void rejectsPlaintextAndUnapprovedHosts() {
        assertThat(ReferralEndpointPolicy.allow(
            "ldap://ldap-b.partner.example:389/ou=people"
        )).isFalse();

        assertThat(ReferralEndpointPolicy.allow(
            "ldaps://unapproved.example:636/ou=people"
        )).isFalse();

        assertThat(ReferralEndpointPolicy.allow(
            "ldaps://ldap-b.partner.example:1389/ou=people"
        )).isFalse();
    }
}
```

In your own project, import `ReferralEndpointPolicy` from the package chosen in section 10. This unit test only checks the allowlist; **mandatory integration tests** must exercise a real TLS server B with real (test-CA) certificates, wired to the proper Java truststore and expected auth/ACLs.

**Never** create a "passing" integration test by installing a custom TrustManager that always returns true: that only tests code that bypasses verification, not TLS security.

## 15. Common Pitfalls and How to Fix Them

| Misconception / bad practice | Accurate understanding |
| --- | --- |
| "LDAPS to A succeeded, so referrals to B are safe too." | B is a new TLS connection; re-verify chain, SAN, and endpoint policy. |
| "Importing B's CA also fixes hostname errors." | Trust chains and hostname verification are independent. |
| "B has a valid cert, so sending A's password is fine." | TLS identity does not replace permission to share credentials across trust domains. |
| "B returned `ldap://`, but A is `ldaps://`, so traffic stays encrypted." | B does not inherit A's TLS; establish dedicated TLS before binding. |
| "`setReferral("follow")` is always best." | Auto-follow can connect to unvetted URLs and reuse credentials. |
| "`ignorePartialResultException(true)` fixes referral errors." | It may merely **hide missing data**. |
| "Change `@Entry.base` to fix PKIX." | Base DN has no effect on certificate trust. |
| "Dev laptop resolves B, so the container will too." | Pod/VM DNS and egress may differ. |
| "If B bind fails, try an admin account." | Provision a properly scoped B account; never widen privileges to mask errors. |
| "A new truststore automatically inherits default CAs." | Check the effective CA set; a custom truststore can replace the defaults. |
| "Following referrals guarantees finding every entry." | Loops, partial results, ACLs, server failures, or duplicates can still occur. |
| "Disable hostname verification to work behind a load balancer." | Fix the SAN/URL/routing properly; never disable TLS protection. |

## 16. Exercises and Acceptance Checklist

### Exercises

1. A returns the referral `ldaps://ldap-b.partner.example:636/ou=people,dc=partner,dc=example`. Describe the exact DNS/TCP/TLS/certificate/Bind/Search steps the application must perform toward B.
2. CA-A is in the truststore, while CA-B is absent. Explain why A works while B fails with PKIX and how to fix it **without** accidentally dropping CA-A.
3. B has a certificate with SAN `ldap-b.partner.example`, but the referral uses `ldap-partner.example`. Should you modify the truststore? Propose a valid hostname fix.
4. An unexpected referral uses `ldap://internal-host:389`. Explain the risks of auto-following with simple bind credentials and design a safe rejection mechanism.
5. Compare `Context.REFERRAL` = `ignore`, `follow`, and `throw`. Why can `ignorePartialResultException(true)` produce wrong business query results?
6. Extend the policy to validate DN, scope, hop count, and port; prove via unit tests that out-of-scope URLs are not contacted.
7. Design a two-server integration test with distinct CAs: happy path, missing CA-B, SAN mismatch, plaintext referral, and A's credentials rejected on B.
8. Calling `findBySurname` returns 30 people from A but skips a continuation reference to B. Explain why results may be incomplete and how to signal completeness.
9. Propose how to manage separate service accounts for A/B across a trust boundary; tie this to DNs, ACLs, and Spring `LdapTemplate`.
10. Explain the differences among a referral URL hostname, the DN inside a referral URL, `spring.ldap.base`, and the Subject Alternative Name in a TLS certificate.

### Checklist

- [ ] Can distinguish referrals and continuation references from failover URLs.
- [ ] Can identify referral target **hostname, port, scheme, and DN**.
- [ ] Does not assume server A's TLS protects connections to B.
- [ ] Understands truststores and CA chains for both A and B.
- [ ] Verifies SAN/hostname on referred servers.
- [ ] Rejects plaintext referrals when a mandatory StartTLS flow is absent.
- [ ] Enforces host/port/scheme allowlist, hop/loop limits, and credential policies.
- [ ] Distinguishes TLS failures from Bind/ACL, DNS, base DN, and referral policy errors.
- [ ] Never disables certificate or hostname verification as a "quick fix".
- [ ] Never suppresses `PartialResultException` when business logic requires complete data.
- [ ] Has directory-lab integration tests covering both passing and failing cases.
- [ ] Manages secrets/truststores securely without exposing them in logs.

## 17. References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Referral results, SearchResultReference, loop-avoidance requirements, and malicious referral warnings.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): StartTLS, server identity checks, and credential protection.
- [RFC 4516 — LDAP URLs](https://www.rfc-editor.org/rfc/rfc4516): LDAP/LDAPS URL structure, DN, scope, filter, and extensions.
- [RFC 3296 — Named Subordinate References in LDAP](https://www.rfc-editor.org/rfc/rfc3296): referral objects and the Manage Referral control.
- [Oracle — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): `Context.REFERRAL`, `ignore/follow/throw`, and `PartialResultException`.
- [Oracle — Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html): `ReferralException`, `getReferralInfo()`, and risks of reusing the authentication environment.
- [Oracle — SSL and Custom Sockets](https://docs.oracle.com/javase/jndi/tutorial/ldap/security/ssl.html): JNDI LDAPS, JSSE, truststores, and TLS sockets.
- [Oracle — The Start TLS Extension](https://docs.oracle.com/javase/jndi/tutorial/ldap/ext/starttls.html): `StartTlsResponse` and hostname verification.
- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, `referral`, LDAP URLs, and handling `PartialResultException`.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): `setReferral`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repository/ODM scope and `LdapTemplate`.
- [Java SE 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): truststores, PKIX, and Java TLS connections.
