# Distinguishing Connection Failures from Insufficient Data Read Permissions

> **Chapter:** Connections  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java; understanding DNs, `objectClass`, schema, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and testing against a directory.

## Learning Objectives

After this lesson, you can:

1. Break LDAP access down into layers: DNS/TCP, TLS, bind, entry search/read permissions, attribute read permissions, and mapping.
2. Distinguish connection errors, authentication errors, and authorization errors using appropriate evidence.
3. Explain why a successful bind does not mean the service account is allowed to read every OU or every attribute.
4. Recognize common LDAP result codes such as `invalidCredentials (49)`, `insufficientAccessRights (50)`, and `noSuchObject (32)`.
5. Use `ldapwhoami` and `ldapsearch` to test the exact same endpoint, bind identity, base DN, and filter as the application.
6. Test bind separately with `ContextSource` and test read permissions with an actual search via `LdapTemplate`.
7. Distinguish a search returning an empty list from an ACL error; understand that some directories hide entries/attributes by policy.
8. Design logs, exception mapping, health checks, and integration tests without leaking credentials or personal data.

## 1. Why Separate the Two Error Groups?

A Spring Boot application can report "cannot read LDAP" in many different situations:

- The LDAP host fails DNS resolution.
- The TCP port is blocked by a firewall or the server is not listening.
- The TLS handshake fails due to certificate, hostname, or truststore issues.
- The server accepts the connection, yet bind credentials are invalid.
- Bind succeeds, yet the service account lacks permission to search the OU.
- Search is permitted, yet certain attributes cannot be read.
- The entry is readable, yet the mapper expects an attribute that does not exist or was not returned.

These situations require different fixes. Rotating a password will not fix a firewall; increasing timeouts will not grant read permissions; using an administrator account "just to make it work" hides service account permission misconfigurations.

**Principle:** diagnose layer by layer and capture evidence at the first layer that fails.

## 2. Layered LDAP Access Flow

```mermaid
flowchart TD
    A["Spring Application"] --> B["1. Resolve hostname"]
    B --> C["2. TCP connect"]
    C --> D["3. TLS handshake if using LDAPS / StartTLS"]
    D --> E["4. LDAP bind: authenticate identity"]
    E --> F["5. Search: permissions on base DN and scope"]
    F --> G["6. Read attributes: per-attribute permissions"]
    G --> H["7. Map entry to Java object"]
    B --> X["DNS / route failure"]
    C --> Y["Connection refused / timeout"]
    D --> Z["Certificate / TLS failure"]
    E --> P["Authentication failure"]
    F --> Q["Search ACL / base / filter issue"]
    G --> R["Attribute ACL / attribute absent"]
    H --> S["Mapping / schema mismatch"]
```

A request can pass the initial steps and fail later. For example:

1. TCP connects to `ldap.example.org:636` successfully.
2. TLS handshake verifies the certificate successfully.
3. Bind with `cn=app-reader,ou=services,dc=example,dc=org` succeeds.
4. Search under `ou=people,dc=example,dc=org` returns `insufficientAccessRights`.
5. The application fails to receive the employee list.

In this case, connectivity and authentication already work; the problem lies in permissions to execute the search or the directory's policy for that base/scope/filter.

### Concepts to Keep Separate

| Concept | Question to Answer | Example Errors |
| --- | --- | --- |
| **Connectivity** | Can the application reach the endpoint? | DNS failure, connection refused, timeout |
| **TLS** | Was the secure channel established and verified? | Certificate expired, hostname mismatch |
| **Authentication / bind** | Did the server accept the bind identity? | LDAP result code 49 |
| **Authorization** | Does the bind identity have permission to perform the operation on the data? | LDAP result code 50 |
| **Search semantics** | Do the base, scope, and filter point to the intended data? | Base does not exist, filter matches nothing |
| **Attribute access** | Were the requested attributes returned? | Attribute hidden or denied |
| **Mapping** | Does the Java mapper understand the actual data? | Null, conversion error, schema mismatch |

## 3. Identifying Errors at Each Layer

### 3.1. DNS and TCP: No LDAP Response Yet

Example symptoms:

- `UnknownHostException`: hostname could not be resolved.
- `ConnectException: Connection refused`: host is reachable, but the port is not accepting connections.
- `SocketTimeoutException`: connection or network operation exceeded wait time.
- `No route to host`: no valid network route exists.

These are network/client-layer errors. Normally the server never received an LDAP operation, so there is no LDAP result code from which to infer ACLs.

Check:

- Does the URL have the right host/port?
- Does DNS from the exact host/container/pod resolve to the right IP?
- Is a firewall, security group, Kubernetes NetworkPolicy, or proxy blocking traffic?
- Is the LDAP listener actually running?
- Is the endpoint using LDAP `389`, LDAPS `636`, or a custom port?

Never conclude "wrong LDAP permissions" solely from `Connection refused` or `UnknownHostException`.

### 3.2. TLS: TCP Opens, Yet the Secure Channel Fails

With LDAPS, TCP may connect successfully while the TLS handshake fails due to:

- CA missing from the JVM truststore;
- expired or not-yet-valid certificate;
- certificate hostname mismatch against the URL;
- server missing an intermediate certificate;
- incompatible protocol/cipher suite;
- application connecting to the wrong endpoint.

With StartTLS, the client starts over LDAP and then upgrades the connection to TLS before sending bind credentials per security policy. Verify the exact configuration on both the provider and the directory server.

Example checking LDAPS with OpenSSL:

```bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -showcerts
```

This command lets you inspect the certificate chain and handshake. It does not replace verifying the truststore configuration of the exact JVM running the application. Never use trust-all or disable hostname verification to bypass certificate errors.

### 3.3. Bind: Server Rejects Identity or Authentication Method

LDAP bind checks identity and authentication mechanism. With simple bind, common causes include:

- Wrong Bind DN;
- Wrong or expired password;
- Locked/disabled account;
- Password recently rotated while the app still uses the old secret;
- Server requires a stronger authentication mechanism;
- Simple bind forbidden over unencrypted connections.

Common LDAP result codes:

| Result code | Name | Common Meaning |
| ---: | --- | --- |
| **49** | `invalidCredentials` | Identity/password or credentials rejected |
| **7** | `authMethodNotSupported` | Server does not support the requested authentication method |
| **8** | `strongerAuthRequired` | Server requires a stronger authentication mechanism / secure channel |
| **13** | `confidentialityRequired` | Server requires confidentiality protection for the operation |

Some servers intentionally avoid revealing differences between a locked account, a non-existent DN, and a wrong password. Therefore, never design security logic around detailed diagnostic message text.

**A successful bind only proves the server accepted the identity under the bind mechanism used.** It does not prove the account has permission to read all entries.

### 3.4. Search and Read: Bind Succeeds, Yet Permissions Are Insufficient

Even after bind succeeds, the LDAP server still checks permissions for each operation:

- Which base DNs are allowed for search?
- Is traversing child entries in the subtree allowed?
- Are matched entries readable?
- Are specific attributes readable?
- Are attributes allowed in search filters?
- Are operational attributes readable?

Important LDAP result codes:

| Result code | Name | Common Meaning |
| ---: | --- | --- |
| **50** | `insufficientAccessRights` | Bind identity lacks sufficient rights for the operation |
| **32** | `noSuchObject` | Base DN or referenced entry does not exist in the server's view |
| **3** | `timeLimitExceeded` | Search exceeded time limit |
| **4** | `sizeLimitExceeded` | Search exceeded result count limit |
| **10** | `referral` | Server directs client to another naming context/server |
| **52** | `unavailable` | Directory service unavailable for the operation |

Result code 50 is clear evidence that an operation was denied due to permissions. However, **not every permission error necessarily surfaces as code 50**. Some directories use ACLs to hide entries, return empty results, omit attributes, or exhibit other policy-driven behaviors.

### 3.5. Attribute-Level ACLs: Entry Is Visible, Yet Some Fields Are Missing

A directory can grant different permissions per attribute. For instance, a service account may be allowed to read `uid` and `cn`, but not `telephoneNumber` or another sensitive attribute.

When search succeeds, results may omit restricted attributes. The mapper may then see `null` or throw an error if code assumes the attribute is always present.

Distinguish:

- The attribute does not exist on the entry;
- The client did not request that attribute;
- The attribute is hidden by an ACL;
- The server/provider does not return operational attributes by default;
- The mapper uses the wrong attribute name or wrong data type.

**A missing attribute does not automatically prove ACL denial.** Check fixture/schema, requested attributes, account permissions, and directory server behavior.

## 4. Quick Diagnostic Table

| Symptom | First Layer to Suspect | Evidence to Collect |
| --- | --- | --- |
| `UnknownHostException` | DNS | Resolution result from the exact runtime |
| `Connection refused` | TCP / listener / firewall | Host, port, listener, and network path |
| Connect timeout | TCP / network | Route, firewall, endpoint health |
| `SSLHandshakeException` | TLS | Certificate chain, hostname, truststore |
| LDAP code 49 | Bind / authentication | Bind DN, secret version, account state |
| Bind succeeds, search returns code 50 | Search authorization | Bind identity, base DN, operation, and ACLs |
| Search returns 0 entries | Base / filter / ACL visibility | Base, scope, filter, permissions, and test data |
| Search succeeds, `mail` missing | Attribute / schema / request | Requested attributes, schema, attribute ACL |
| `NameNotFoundException` / code 32 | DN / base or directory view | Relative DN, `ContextSource` base, endpoint |
| `TimeLimitExceededException` | Query / server capacity | Search scope, filter/indexes, time limit |
| `SizeLimitExceededException` | Search result limit | Dataset size, count limit, paging |
| Mapper throws NPE | Mapping or missing attribute | Attribute presence, mapper contract |

This table helps choose an investigation direction, not a strict one-to-one mapping rule. Spring LDAP translates JNDI exceptions into Spring exceptions; providers, servers, and versions can alter surface exception types. Inspect the root cause, LDAP result code, and server logs rather than relying solely on message string matching.

## 5. Step-by-Step Verification Using Command-Line Tools

When testing, hold four variables constant:

1. Same LDAP endpoint and scheme;
2. Same bind DN and credentials;
3. Same base DN;
4. Same search scope/filter and attributes.

If you change multiple variables at once, it is hard to tell what caused the outcome to change.

### 5.1. Verifying Bind

With OpenLDAP client tools, `ldapwhoami` can verify bind:

```bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W
```

- `-x`: use simple authentication;
- `-H`: LDAP URI;
- `-D`: bind DN;
- `-W`: prompt interactively for password.

Never pass passwords via `-w password` on the command line, in script logs, or in tickets. If the command succeeds, you have evidence that endpoint/TLS/bind work from that execution environment. It does not yet prove search permissions.

With StartTLS on the LDAP port:

```bash
ldapwhoami -x -ZZ \
  -H ldap://ldap.example.org:389 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W
```

`-ZZ` requires StartTLS to succeed; if TLS cannot be established, the client stops. Never omit `-ZZ` and send simple-bind credentials over a plaintext connection.

### 5.2. Verifying Whether Base DN Is Readable / Visible

Use `base` search scope to check the exact root entry:

```bash
ldapsearch -x -LLL \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s base \
  "(objectClass=*)" \
  dn objectClass
```

If the command returns an entry, the bind identity can search/read the base entry within this operation's scope. If it returns code 50, check base search/read permissions. If it returns code 32, verify the DN and naming context; some ACLs hide the existence of entries, so cross-check with a suitably privileged operator.

### 5.3. Verifying Search in Subtree

```bash
ldapsearch -x -LLL \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" \
  uid cn mail
```

If the base search succeeds yet the subtree search hits code 50, permissions may differ between the base entry and child entries, or policy may forbid subtree searches. Check ACLs on the OU and child entries.

If the result is 0 entries with LDAP success, do not jump to concluding insufficient permissions. The filter may not match, the entry may live in another OU, the scope may be wrong, or the server may hide entries per policy. Cross-check against a known fixture in a test environment.

### 5.4. Verifying a Specific Attribute

If the entry appears yet `mail` is missing, try reading a known entry directly and requesting the attribute:

```bash
ldapsearch -x -LLL \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=linh,ou=people,dc=example,dc=org" \
  -s base \
  "(objectClass=*)" \
  uid cn mail
```

Compare the output against fixture/schema and ACL policies. If using an operator account to inspect, use it only to confirm the attribute exists in the data; afterward, re-verify with the application's exact bind identity. An administrator's results do not prove the service account holds the same permissions.

## 6. Configuring Spring LDAP with Explicit Timeouts and TLS

Example configuring an `LdapContextSource`:

```java
package com.example.directory.config;

import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryConfiguration {

    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(System.getenv("LDAP_URL"));
        source.setBase(System.getenv("LDAP_BASE_DN"));
        source.setUserDn(System.getenv("LDAP_READ_BIND_DN"));
        source.setPassword(System.getenv("LDAP_READ_BIND_PASSWORD"));

        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }

    @Bean
    LdapOperations ldapTemplate(ContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

This is an illustrative configuration for the JDK LDAP provider. In real applications:

- Use `@ConfigurationProperties` or a secret manager to manage settings;
- Use LDAPS or StartTLS per policy;
- Configure truststore/CA and verify hostnames;
- Never log bind passwords;
- Use a least-privilege bind account;
- Verify URL, base DN, and secret version inside the actual runtime/container;
- If Spring Boot LDAP auto-configuration is already active, avoid creating duplicate beans or letting repositories use the wrong `ContextSource`.

`connect.timeout` bounds connection establishment per JNDI provider; `read.timeout` bounds waiting for response data. Neither grants read permissions nor replaces pool-borrow timeouts or overall request deadlines.

## 7. Testing Bind Separately from Search Permissions

A helpful diagnostic technique is separating context acquisition from searching.

### 7.1. Testing Context Creation with Configured Bind Identity

`ContextSource.getReadOnlyContext()` asks Spring LDAP for a read-only context. For a source configured with a bind DN/password, successfully acquiring the context proves connectivity and bind succeeded under the current configuration.

```java
package com.example.directory.diagnostics;

import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.stereotype.Component;

@Component
public class LdapBindProbe {

    private final LdapContextSource contextSource;

    public LdapBindProbe(LdapContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void verifyConnectionAndBind() throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            // Context acquired successfully: connection and bind succeeded.
            // Has not yet verified OU search or attribute read permissions.
        } finally {
            context.close();
        }
    }
}
```

If this method fails, check URL, DNS/TCP, TLS, bind DN/password, authentication mechanism, and account status. Exceptions may be translated by Spring LDAP into runtime data-access exceptions; the `throws NamingException` signature here simply reflects JNDI's `DirContext.close()`.

If this method succeeds, proceed to test a search using the same context source. Do not conclude the service account can read the entire directory.

### 7.2. Testing Actual Search and Attributes with LdapTemplate

```java
package com.example.directory.diagnostics;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

@Component
public class LdapReadProbe {

    private final LdapOperations ldap;

    public LdapReadProbe(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<PersonProbeResult> findPerson(String uid) {
        return ldap.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (ContextMapper<PersonProbeResult>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                String foundUid = entry.getStringAttribute("uid");
                if (foundUid == null) {
                    throw new IllegalStateException(
                        "Required attribute uid was not returned");
                }

                return new PersonProbeResult(
                    foundUid,
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("mail")
                );
            }
        );
    }

    public record PersonProbeResult(
        String uid,
        String commonName,
        String mail
    ) {}
}
```

How to interpret results:

- Exception during search: check base DN, scope, filter, search ACL, referrals, and timeouts.
- Empty list: no matches visible to the client; check data, filter, base, and ACL visibility.
- Entry found yet `mail == null`: check whether the attribute exists, was requested, and whether the bind identity can read it.
- Mapper reports missing `uid`: verify schema, requested attributes, and ACLs; never substitute email as identity.

In this example, `uid` is required for the probe while `mail` is optional. Never fail merely because an optional attribute is absent.

## 8. Reading Exceptions and LDAP Result Codes Properly

Spring LDAP translates JNDI errors into Spring exceptions. Common classes include:

| Category | Common Exception | Interpretation |
| --- | --- | --- |
| Connection | `org.springframework.ldap.CommunicationException` | Network, endpoint, or provider communication |
| Authentication | `org.springframework.ldap.AuthenticationException` | Bind credentials / authentication |
| Authorization | `org.springframework.ldap.NoPermissionException` | Operation denied due to permissions |
| Entry / DN | `org.springframework.ldap.NameNotFoundException` | DN/base not found in current view |
| Partial search | `org.springframework.ldap.PartialResultException` | Search may not have covered the full naming context |
| Search limits | `org.springframework.ldap.SizeLimitExceededException`, `TimeLimitExceededException` | Search exceeded limits |

Surface exception classes and root causes may vary by version/provider. Inspect the class, cause chain, and server-returned LDAP diagnostic/result code. Avoid classifying errors by string-matching messages, since messages can change across locales, servers, and versions.

### Do Not Turn Every Error into "Not Found"

Anti-pattern:

```java
try {
    return ldap.search(query, mapper);
} catch (RuntimeException ex) {
    return List.of();
}
```

This snippet turns network, TLS, bind, ACL, referral, and mapping errors into an empty list. Upstream systems will mistakenly assume no matching user exists.

Instead, keep error categories separate:

- `DirectoryUnavailableException`: cannot connect / no response received;
- `DirectoryAuthenticationException`: bind failed;
- `DirectoryAccessDeniedException`: operation denied;
- `DirectoryQueryException`: issue with query/base/filter/limit/referral;
- `DirectoryMappingException`: data could not be mapped.

These are application-defined business exceptions; map to them only with clear evidence. Never map a `NameNotFoundException` to access denied unless the server provides evidence of that.

### Service-Layer Handling Pattern

```java
import org.springframework.dao.DataAccessException;
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NoPermissionException;

public List<PersonProbeResult> searchPeople(String uid) {
    try {
        return readProbe.findPerson(uid);
    } catch (AuthenticationException ex) {
        throw new DirectoryAuthenticationException(
            "LDAP bind was rejected", ex);
    } catch (NoPermissionException ex) {
        throw new DirectoryAccessDeniedException(
            "LDAP operation is not permitted", ex);
    } catch (CommunicationException ex) {
        throw new DirectoryUnavailableException(
            "LDAP endpoint could not complete the operation", ex);
    } catch (DataAccessException ex) {
        throw new DirectoryQueryException(
            "LDAP query failed", ex);
    }
}
```

The `Directory...Exception` types are application-defined classes. Depending on your Spring LDAP version, certain errors may be wrapped in different exceptions or a generic `DataAccessException`; inspect the root cause and avoid letting specific catches miss underlying causes.

## 9. An Empty Search Does Not Equal Insufficient Permissions

This is the most common source of misdiagnosis.

A search returning LDAP success with 0 entries can have several causes:

1. The filter matched no entries;
2. The base DN or scope is wrong;
3. The entry resides in a different naming context;
4. Data has not replicated to the queried endpoint yet;
5. ACLs hide the entry or attribute;
6. The directory enforces a policy of not disclosing object existence;
7. The application bound with a different identity than the one used during manual verification.

Example filter:

```text
(&(objectClass=inetOrgPerson)(uid=linh))
```

If the real entry has `uid=linh.nguyen`, an empty result is expected, not an ACL failure.

### Workflow When Results Are Empty

- Verify exact endpoint and bind identity.
- Verify base DN and scope.
- Verify the entry exists in the fixture/test directory using a suitably privileged operator account.
- Run the exact same filter with the application bind identity.
- Check whether ACLs could hide the entry.
- Check replica lag and referrals.
- Conclude "does not exist" only if directory policy guarantees the caller can see the entire relevant scope.

Never use an administrator account as proof that the service account has permission. An administrator can see entries that the application account is forbidden from seeing.

## 10. Search ACLs and Attribute ACLs Are Two Different Permissions

Some directories distinguish permissions such as:

- Search/list rights on a container or OU;
- Entry read rights;
- Specific attribute read rights;
- Rights to use an attribute in a search filter;
- Rights to read operational attributes;
- Rights to follow referrals or access another naming context.

ACL terminology and configuration differ across OpenLDAP, Active Directory, and other directory servers. Never apply one product's ACL syntax to another product.

### Example Permission Matrix

| Operation | Service Account Permitted? | Expected Outcome |
| --- | --- | --- |
| Bind as service account | Yes | Bind succeeds |
| Search `ou=people` | Yes | Finds entries within allowed scope |
| Read `uid`, `cn` | Yes | Attributes appear |
| Read `mail` | No | May be denied or hidden depending on server |
| Read `userPassword` | No | Sensitive attribute not returned |
| Search OU `ou=payroll` | No | May get code 50 or restricted/hidden results |
| Modify entry | No | Write rejected |

Permissions follow least privilege: the service account gets only the permissions needed for its use case. If the application only displays a directory listing, grant no modify/delete rights or password/hash read rights.

### When Are Filter/Search Permissions Needed on an Attribute?

Some directories control permission to use an attribute in a search filter separately from permission to read its value. Consequently:
- An account may read `uid` when given the DN;
- Yet be unable to search the entire OU by `uid`;
- Or be able to search by `uid` yet be denied reading a sensitive attribute.

Test ACLs against the application's exact operations, rather than looking up a single DN and assuming subtree searches are also permitted.

## 11. Configuring the Service Account with Least Privilege

Do not solve `insufficientAccessRights` by switching the application to an administrator account. Identify the required operations and grant the exact permissions needed.

A directory-reading service account may need only:

- Bind to authenticate;
- Search inside `ou=people,dc=example,dc=org`;
- Read `uid`, `cn`, `sn`, `mail`, `employeeNumber` if required by business logic;
- No write/delete permissions;
- No read permissions on `userPassword`, tokens, or sensitive attributes;
- No access to out-of-scope tenants/OUs.

### Do Not Grant Broad Permissions to Dodge Errors

If the application additionally needs `mail`, request read access for `mail` on the exact OU. Do not grant read access to every attribute across the whole directory unnecessarily. If the application needs to search users in another OU, clearly establish the business requirement, tenant boundary, and authorization before widening the base.

## 12. Health Checks: Verify Exactly What Needs to Be Guaranteed

An LDAP health check should state clearly which layer it verifies.

| Health Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| DNS/TCP probe | Host/port is reachable | Bind or read permissions |
| TLS probe | Handshake/certificate valid per probe config | Bind credentials are valid |
| Bind probe | Server accepts bind identity | Search/read ACL on OUs |
| Search probe | One specific query works | All OUs/attributes are readable |
| Business query probe | Critical use case can read required data | Every other query will succeed |

### Practical Readiness Checks

If the service cannot serve requests when an essential OU is unreadable, a readiness check can run a lightweight search using the exact service account and minimal base/filter. If you only need to know the directory is alive, a bind probe may suffice; just do not label it "LDAP read-ready".

Health checks should not:
- Search large subtrees every few seconds;
- Use administrator credentials;
- Expose sensitive passwords/DNs in responses;
- Ignore partial results and report healthy;
- Use a health check timeout longer than the orchestration platform's timeout.

You can separate `ldap-connectivity`, `ldap-bind`, and `ldap-read` statuses in internal diagnostics so operations knows which layer is failing.

## 13. Security During Troubleshooting

- Never log passwords, bind secrets, or tokens.
- Never pass passwords directly on the command line; use interactive prompts or a secret manager.
- Mask bind DNs, base DNs, and user DNs if considered sensitive in your environment.
- Never leave verbose JNDI/TLS debug logging enabled in production where logs might capture sensitive data.
- Never send LDAP filters containing PII to public telemetry.
- Never use administrator accounts in health checks or routine tests.
- Use test endpoints and least-privilege accounts to reproduce ACL issues.
- Rotate secrets if credentials are ever exposed in logs, tickets, or terminal history.
- Never disable TLS validation to distinguish certificate issues from ACL issues; test those two independently.

When filing a ticket with the directory team, provide:
- Timestamp and timezone of the failure;
- Endpoint/port and environment;
- Masked bind identity or service account ID;
- Masked base DN/scope/filter;
- Failing operation (bind/search/attribute read);
- LDAP result code and correlation ID;
- Root cause exception stripped of secrets/PII.

## 14. Hands-on Diagnostic Scenarios

Use a test directory with:
- Base: `dc=example,dc=org`;
- OU: `ou=people`;
- Entry: `uid=linh,ou=people,dc=example,dc=org`;
- Service account: `cn=app-reader,ou=services,dc=example,dc=org`.

### Scenario A — Wrong Endpoint or Port

1. Change the test URL to a non-existent hostname.
2. Run the bind probe.
3. Observe the DNS/connect error before any LDAP bind occurs.
4. Restore the valid endpoint.

**Expected outcome:** connection error; no LDAP result code about ACLs.

### Scenario B — Incorrect TLS Truststore

1. Point to a test LDAPS endpoint whose CA certificate is not yet trusted.
2. Run the bind probe.
3. Observe the TLS handshake failure.
4. Add the test CA to the proper truststore and retry.

**Expected outcome:** TLS fails before bind; only after trust is fixed is bind evaluated.

### Scenario C — Wrong Bind Credentials

1. Use the right host/certificate but a wrong password in the test profile.
2. Run `ldapwhoami` or the bind probe.
3. Observe invalid credentials (typically result code 49).
4. Restore the valid secret.

**Expected outcome:** connection/TLS succeed, yet bind is rejected.

### Scenario D — Bind Succeeds, Yet Search Is Denied

1. Configure the service account to permit bind only, without permission to search the OU.
2. Run the bind probe: it must succeed.
3. Run `ldapsearch` with base `ou=people` and the application's filter.
4. Observe code 50 if the server surfaces permission denial.
5. Grant minimal search/read rights in the test directory.
6. Re-run the same command and compare.

**Expected outcome:** bind success stays unchanged; search succeeds only after operation permissions are granted.

### Scenario E — Search Succeeds, Yet Attribute Is Hidden

1. Grant search and read permissions on `uid` and `cn`.
2. Do not grant read permission on `mail`.
3. Search the entry requesting `uid`, `cn`, and `mail`.
4. Observe server behavior: the attribute may be hidden or the operation rejected.
5. Inspect the fixture to verify `mail` actually exists.
6. Grant read on `mail` in the test directory and re-run.

**Expected outcome:** distinguishes an absent attribute from an attribute withheld by ACLs.

### Scenario F — Wrong Filter or Base

1. Use the valid bind identity.
2. Change the filter to `uid=missing-user` or base to an empty OU.
3. Search returns empty or `noSuchObject` depending on the case.
4. Restore the valid base/filter.

**Expected outcome:** avoids misclassifying empty results as authentication or access-denied errors.

## 15. Integration Test Matrix

| Test | Setup | Expectation |
| --- | --- | --- |
| **T1 — DNS failure** | Unresolvable hostname | Connectivity failure, not classified as ACL |
| **T2 — TCP refused** | Port not listening | Connect failure |
| **T3 — Connect timeout** | Firewall drops packets | Timeout at connection layer |
| **T4 — TLS failure** | Wrong CA/hostname | TLS handshake failure before bind |
| **T5 — Bind invalid** | Wrong password | Authentication failure / code 49 |
| **T6 — Bind valid** | Valid secret | Context created |
| **T7 — Search denied** | Bind works, search ACL denied | Access denied / code 50 if returned by server |
| **T8 — Attribute hidden** | Search works, one attribute unreadable | Attribute omitted or error per server |
| **T9 — Base missing** | Wrong base DN | `NoSuchObject` / code 32 or ACL hiding behavior |
| **T10 — Filter no match** | Non-existent UID | Search succeeds, empty list |
| **T11 — Scope denied** | Base permitted, subtree denied | Error/partial/empty depending on ACL and server |
| **T12 — Size/time limit** | Large dataset or slow search | Limit exception/result code; do not treat as full snapshot |
| **T13 — Referral** | Base leads to another naming context | Follows referral policy; does not silently widen scope |
| **T14 — Mapper mismatch** | Required attribute missing | Mapping validation failure, not mapped as user absent |
| **T15 — Wrong identity** | CLI uses admin, app uses reader | Outcomes differ; tests must use the app's exact bind identity |
| **T16 — Secret rotation** | Secret store updated while pod hasn't reloaded | Detects version/refresh mismatch and rolls out properly |

Integration tests must run against the exact JDK, Spring LDAP version, provider, directory server, and ACL policies of the target environment. Mocking `LdapOperations` cannot test TLS, real binds, ACLs, referrals, or attribute visibility.

## 16. Common Diagnostic Mistakes

| Wrong Action | Why It Is Wrong | Correct Action |
| --- | --- | --- |
| Raising connect timeout on code 50 | Code 50 means operation denied, not connect timeout | Check ACLs for the operation |
| Changing password when search is denied | Bind already succeeded; search rights are separate | Keep valid credentials; inspect permissions on base/scope |
| Switching the app to an admin account | Masks missing permissions and widens blast radius | Grant least-privilege rights to the service account |
| Treating an empty list as an ACL error | Filters/base/replicas can also yield empty results | Check query and ACL visibility |
| Treating a missing attribute as definitely ACL | Attribute may not exist or wasn't requested | Check schema, fixture, requested attrs, and ACLs |
| Catching all exceptions and returning empty list | Turns outages/security failures into "no data" | Classify exceptions and preserve root cause |
| Enabling anonymous bind to test | Does not reflect app identity and may expose access | Test with the application's exact bind DN |
| Disabling TLS verification | Hides trust issues and risks leaking credentials | Fix truststore/hostname/certificate |
| Using admin search as proof of reader rights | ACLs vary by identity | Re-test with the actual service account |
| Checking only bind in readiness | Bind does not prove business queries are allowed | Add a lightweight search probe if read access is required to serve |

## 17. Operational Checklist

- [ ] Confirm URL, hostname, port, DNS, and network path from the exact runtime.
- [ ] Confirm the TCP listener is active.
- [ ] Verify TLS certificate chain, hostname, and truststore.
- [ ] Verify bind with the exact application service account.
- [ ] Capture the authentication result code if bind fails.
- [ ] Check base DN, scope, filter, and attributes matching real requests.
- [ ] Check search/list permissions on the OU and entry read permissions.
- [ ] Check read permissions for each required attribute.
- [ ] Distinguish code 49, code 50, code 32, search limits, and transport failures.
- [ ] Never treat empty searches or null attributes as sole proof of ACL denial.
- [ ] Never use an administrator account to mask service account errors.
- [ ] Never arbitrarily convert LDAP errors into empty lists or HTTP 404.
- [ ] Connect/read/search timeouts are bounded; health checks have deadlines.
- [ ] Credentials live in a secure secret manager/environment, never in logs or command history.
- [ ] Expose distinct health statuses for connectivity, bind, and read operations.
- [ ] Maintain integration tests with real ACLs and the target directory provider.

## 18. Self-Assessment Questions

**Question 1.** Do a successful TCP connect and TLS handshake prove bind credentials are valid?  
**Answer:** No. They only prove the network path and TLS channel work; bind is a separate authentication step.

**Question 2.** Bind succeeds, yet search returns LDAP code 50. Which layer should be checked?  
**Answer:** Operation permissions on the base DN, scope, or searched data. No need to change the password once bind has been confirmed working.

**Question 3.** What does LDAP code 49 usually indicate?  
**Answer:** `invalidCredentials`, meaning the server rejected the credentials/authentication for bind.

**Question 4.** What does LDAP code 50 usually indicate?  
**Answer:** `insufficientAccessRights`, meaning the identity authenticated successfully yet lacks sufficient permissions to perform the operation.

**Question 5.** Does a search returning 0 entries prove the service account lacks permissions?  
**Answer:** No. Filter/base/scope might not match, or ACLs might hide entries. Cross-check with test data and server policy.

**Question 6.** An entry is returned, yet `mail` is null. Can you conclude ACLs block `mail`?  
**Answer:** Not yet. The attribute may not exist, may not have been requested, or may be hidden by ACLs. Check each possibility.

**Question 7.** Why should you avoid using an administrator account in health checks?  
**Answer:** It does not reflect the application's actual permissions and can mask ACL misconfigurations, while increasing risk if the secret leaks.

**Question 8.** Why should you never catch every `RuntimeException` and return an empty list?  
**Answer:** Because network outages, bind failures, ACL denials, and mapping errors would be turned into "no data", causing upstream logic to make wrong decisions.

## References

- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — LdapContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/LdapContextSource.html)
- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — Exception Translation](https://docs.spring.io/spring-ldap/reference/overview.html)
- [RFC 4511 — LDAPv3 Protocol and Result Codes](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [Oracle JNDI — LDAP Connection Creation and Timeouts](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html)
- [Oracle JNDI — LDAP Authentication](https://docs.oracle.com/javase/jndi/tutorial/ldap/security/auth.html)
- [OpenLDAP — ldapsearch manual](https://www.openldap.org/software/man.cgi?query=ldapsearch)
