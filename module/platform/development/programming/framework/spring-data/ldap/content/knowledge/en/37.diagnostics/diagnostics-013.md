# Checklist for DNs, Filters, Schemas, Permissions, and Connection Configuration

> **Chapter:** Diagnostics  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directories via Spring Data LDAP using the repository model and mapping hierarchical entries to Java objects. Learners understand DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

When a Spring Data LDAP operation fails, the root cause may lie in the DN, search base, filter, schema, ACLs, bind identity, DNS, TCP, TLS, timeouts, referrals, or connection pool. These errors often surface under the same generic exception such as `CommunicationException` or `DataAccessException`, making it easy to fix the wrong layer.

An effective diagnostic approach inspects one layer at a time while preserving failure evidence: endpoint, timestamp, operation, DN/base, scope, redacted filter, principal, result code, and root cause. Start with a small, standalone LDAP operation; only then examine mapping/repository configuration and business logic.

This lesson provides an ordered checklist moving from connection configuration to data: verifying DN/base, filters, `objectClass`/schema, permissions, bind, DNS/TCP/TLS, timeouts/pools, and referrals. Each section highlights symptoms, verification steps, and fixes so learners can troubleshoot systematically.

## 1. Learning Objectives

After this lesson, learners can:

1. Collect necessary diagnostic information before changing LDAP configuration.
2. Distinguish DN, search base, and filter errors from empty search results.
3. Verify `objectClass`, attribute types, MUST/MAY rules, and schema syntax.
4. Distinguish bind failures from insufficient read/write permissions.
5. Check DNS, ports, firewalls, TLS certificates, and hostname verification.
6. Distinguish LDAPS from StartTLS and verify the right endpoint.
7. Configure connect timeouts, read timeouts, and search time limits at the right layer.
8. Recognize connection pool exhaustion, stale contexts, and referrals/partial results.
9. Interpret LDAP result codes and Spring LDAP exception chains.
10. Use `ldapsearch`, `ldapwhoami`, `openssl`, `keytool`, and OS utilities to isolate errors.
11. Design logs, health checks, and integration tests supporting investigations.
12. Apply a runbook without exposing credentials or sensitive data.

## 2. Overall Diagnostic Workflow

Do not begin by changing multiple configuration properties at once. Follow the sequence below to find the first failing layer:

~~~mermaid
flowchart TD
    A["Record error, operation, and timestamp"]
    B["Check URL, base DN, bind principal"]
    C["DNS and TCP to exact host/port"]
    D["TLS handshake, trust chain, hostname"]
    E["Bind succeeds with right identity"]
    F["Read Root DSE / naming contexts"]
    G["Check DN and search base"]
    H["Check filter, scope, and attributes"]
    I["Check schema and objectClass"]
    J["Check read/write ACLs"]
    K["Check timeouts, pool, referrals"]
    L["Verify via Spring LdapTemplate/repository"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K --> L
~~~

If the failure occurs before Bind, there is no reason to modify repository mappings yet. If CLI bind/search succeeds while Spring fails, focus on differences between CLI and the application: URL, base, principal, JVM truststore, environment properties, pooling, and bean wiring.

### Quick Pre-Investigation Checklist

- [ ] Record the exact LDAP/LDAPS URL, hostname, port, and target server/DC.
- [ ] Identify running Spring LDAP, Spring Data LDAP, and JDK versions.
- [ ] Record the base DN configured on `ContextSource`.
- [ ] Record the target DN or search base appropriately redacted.
- [ ] Record search scope, filter template, and attribute projection.
- [ ] Confirm the active bind principal without recording passwords.
- [ ] Record the operation: bind, search, lookup, add, modify, delete, or rename.
- [ ] Capture the result code, exception class, and entire cause chain.
- [ ] Record timeouts, pool wait, retry count, and correlation ID.
- [ ] Determine whether the error affects all instances or a single host/replica.

## 3. Gathering Evidence Before Making Changes

A diagnostic ticket should contain a minimal summary:

| Field | Example |
|---|---|
| Timestamp | `2026-11-26T14:30:00Z` |
| Operation | Search |
| Endpoint alias | `ldap-primary` |
| Transport | LDAPS |
| Base alias | `people-base` |
| Scope | `ONELEVEL` |
| Filter template | `(&(objectClass=inetOrgPerson)(uid={uid}))` |
| Attribute list | `uid`, `cn`, `mail` |
| Principal | `svc-ldap-reader` (no secret recorded) |
| Result code | `32 / noSuchObject` |
| Root cause | `javax.naming.NameNotFoundException` |
| Latency | `2.4 s` |
| App instance | `ldap-service-2` |
| Correlation ID | `request-...` |

Never put passwords, tokens, `userPassword`, private keys, full attribute values, or raw filters containing user data into logs. When sharing DNs, emails, or UIDs in tickets, follow organizational redaction policies.

### Capturing the Exception Chain

Spring LDAP translates many `NamingException`/JNDI exceptions into Spring's `DataAccessException` hierarchy. When logging, preserve the root exception and cause chain rather than logging only the outermost message.

~~~java
try {
    ldapTemplate.lookup(personDn);
} catch (DataAccessException ex) {
    log.error(
            "LDAP lookup failed: operation={}, correlationId={}",
            "lookup",
            correlationId,
            ex);
    throw ex;
}
~~~

This example intentionally preserves the stack trace for investigation. In production, loggers and appenders must enforce redaction policies; never serialize full requests or attributes into logs.

Never parse `diagnosticMessage` text in application logic. RFC 4511 defines it as an optional, unstandardized string; servers may alter result codes or text to prevent information disclosure. Rely on result codes, exception types, matched DNs where permitted, and server-side logs as evidence.

## 4. Classifying Common LDAP Result Codes

| Code | Name | First Check |
|---:|---|---|
| 3 | `timeLimitExceeded` | Slow search, filter/scope/indexes, or server load |
| 4 | `sizeLimitExceeded` | Entry count exceeded limit |
| 8 | `strongerAuthRequired` | Server requires stronger authentication/protection |
| 10 | `referral` | Operation needs referral handling or a different endpoint |
| 11 | `adminLimitExceeded` | Server administrative policy limit exceeded |
| 13 | `confidentialityRequired` | Server requires TLS or confidentiality protection |
| 16 | `noSuchAttribute` | Attribute targeted for removal/edit does not exist |
| 17 | `undefinedAttributeType` | Attribute unrecognized by schema |
| 18 | `inappropriateMatching` | Matching rule incompatible with attribute syntax |
| 19 | `constraintViolation` | Constraint or schema policy violated |
| 20 | `attributeOrValueExists` | Value already present on ADD |
| 21 | `invalidAttributeSyntax` | Value violates attribute syntax |
| 32 | `noSuchObject` | DN/base/entry does not exist or is hidden |
| 34 | `invalidDNSyntax` | Invalid DN/RDN syntax |
| 48 | `inappropriateAuthentication` | Authentication mechanism not accepted |
| 49 | `invalidCredentials` | Invalid principal/password or rejected by policy |
| 50 | `insufficientAccessRights` | Bind succeeded, yet ACL forbids operation |
| 51 | `busy` | Server temporarily busy |
| 52 | `unavailable` | Server or subsystem unavailable |
| 53 | `unwillingToPerform` | Server refuses per policy or state |
| 64 | `namingViolation` | Naming/RDN rule violation |
| 65 | `objectClassViolation` | Entry missing/unexpected attributes or invalid `objectClass` |
| 66 | `notAllowedOnNonLeaf` | Cannot delete/rename parent that still has children |
| 67 | `notAllowedOnRDN` | Attempting to remove a value used in the RDN |
| 68 | `entryAlreadyExists` | Target DN already exists |
| 69 | `objectClassModsProhibited` | Server forbids requested `objectClass` modification |

Result codes are a starting point and do not always uniquely identify one cause. The RFC permits servers to substitute codes to avoid leaking information, such as masking insufficient permissions as `noSuchObject`. Check directory server logs and retry with the exact bind identity.

## 5. Checking URL and Base DN in `ContextSource`

Spring LDAP `ContextSource` defines the endpoint, bind identity, and base path. These directly govern how Spring interprets DNs across all operations.

Example configuration:

~~~java
@Bean
LdapContextSource ldapContextSource(
        LdapConnectionProperties properties) {

    LdapContextSource source = new LdapContextSource();
    source.setUrl(properties.url());
    source.setBase(properties.baseDn());
    source.setUserDn(properties.bindDn());
    source.setPassword(properties.bindPassword());
    return source;
}
~~~

This is an example configuration; load passwords from a protected secret manager/environment rather than hardcoding in source control. When Spring manages the bean, the container invokes `InitializingBean` lifecycle callbacks automatically; do not call `afterPropertiesSet` manually in `@Bean` factory methods.

### Distinguishing Base DN from Bind DN

Suppose:

- `ContextSource` base: `dc=example,dc=org`
- Search base passed to `LdapTemplate`: `ou=people`
- Bind DN: `cn=svc-reader,ou=services,dc=example,dc=org`

Once a base is configured, DNs passed to Spring LDAP operations are typically relative to that base. Do not pass the full DN into APIs expecting a relative DN, or paths get duplicated.

Conversely, the bind principal in `ContextSource`, when expressed as a DN, must be the full DN from the DIT root even when `base` is configured. Confusing the two often happens when an application uses the same DN string format for both bind users and target entries.

### Base/DN Checklist

- [ ] URL uses the right scheme, host, and port.
- [ ] Base DN belongs to a naming context served by the server.
- [ ] Bind DN is full from the DIT root.
- [ ] DNs passed to `LdapTemplate` match relative vs. full expectations of `ContextSource`.
- [ ] Base DN is never appended twice.
- [ ] RDN attribute/value actually exists on the entry.
- [ ] DNs with commas, pluses, spaces, `#`, or special characters are properly encoded.
- [ ] Referrals/failovers do not switch to a server with a different naming context.

## 6. Diagnosing DNs and RDNs

A DN is a structured string of one or more RDNs. Never construct DNs via string concatenation from user input:

~~~java
// Unsafe when uid contains characters with syntactic meaning in a DN.
String dn = "uid=" + uid + ",ou=people,dc=example,dc=org";
~~~

Use `LdapNameBuilder` to construct names component by component:

~~~java
Name personDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", validatedUid)
        .build();
~~~

If `ContextSource` configures base `dc=example,dc=org`, this example builds a DN relative to that base. If no base is set, construct the full DN matching the DIT.

### Common Symptoms

| Symptom | Possible Cause | Check |
|---|---|---|
| `invalidDNSyntax` (34) | Comma, escaping, or malformed RDN syntax | Parse DN with `LdapName`; inspect encoded value |
| `noSuchObject` (32) | Entry or DN component does not exist | Search each OU level; check base |
| `entryAlreadyExists` (68) | Target DN already exists | Look up target DN and verify identity |
| `notAllowedOnRDN` (67) | Deleting attribute value forming the RDN | Keep RDN value or rename the entry |
| `namingViolation` (64) | Server naming rule violation | Check schema, RDN attribute, and naming policy |
| `notAllowedOnNonLeaf` (66) | Deleting/renaming a parent with children | Process subtree in proper order |

Never treat every `noSuchObject` error as "user does not exist". The base DN may be wrong, a different replica may be queried, or ACLs may hide the entry.

## 7. Checking Search Base, Scope, and Filter

Searches have three independent parts:

1. Base DN: where to start searching.
2. Scope: entry itself, direct children, or full subtree.
3. Filter: which entries match.

If any part is wrong, the search returns empty even though data exists.

Example bounded query with safe filters:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(validatedUid);

List<PersonSummary> results =
        ldapTemplate.search(ldapQuery, personSummaryMapper);
~~~

### Filter Checklist

- [ ] Attribute names match the schema.
- [ ] `objectClass` is actually present on target entries.
- [ ] Matching rules match attribute syntax.
- [ ] Equality, substring, presence, and ordering filters are not confused.
- [ ] Input values are encoded under filter syntax.
- [ ] Filter strings are never concatenated directly from input.
- [ ] Search base/scope are sufficiently narrow and target the right OU.
- [ ] Queries define sensible count/time limits.
- [ ] Only required attributes are requested.

If building filter strings manually, use `EqualsFilter`/`AndFilter` or `LdapEncoder.filterEncode(value)`. Never use a DN encoder to escape filter values; the two contexts have distinct grammars.

### Distinguishing Empty Results from Non-Existent Base

- Valid search base with non-matching filter: typically returns an empty result set.
- Non-existent search base: typically throws `noSuchObject`/`NameNotFoundException`.
- Server hides info due to ACLs: may return `noSuchObject` instead of `insufficientAccessRights`.

Try an `OBJECT`-scope lookup on the base DN with the same bind identity first, then expand to `ONELEVEL`/`SUBTREE` and add filter clauses step by step. Never change everything at once.

## 8. Checking Schema and `objectClass`

When Add/Modify is rejected, inspect the schema before changing mapping code.

| Result Code | Question |
|---|---|
| `undefinedAttributeType` (17) | Is the attribute declared in the loaded schema? |
| `inappropriateMatching` (18) | Does the filter/matching rule match the syntax? |
| `constraintViolation` (19) | Is a constraint or server policy violated? |
| `invalidAttributeSyntax` (21) | Does the value match syntax/format? |
| `namingViolation` (64) | Does the RDN follow naming rules? |
| `objectClassViolation` (65) | Missing MUST, invalid MAY, or wrong structural class? |
| `objectClassModsProhibited` (69) | Does the server forbid altering structural `objectClass`? |

### Checking `objectClass`

For new entries:

1. Identify the structural `objectClass`.
2. Confirm every MUST attribute has a value.
3. Confirm additional attributes are permitted by the objectClasses.
4. Confirm any auxiliary `objectClass` is declared in schema and allowed by the server.
5. Check syntax and matching rules for each attribute.
6. Confirm the RDN attribute/value is present in the entry.
7. Verify the schema is loaded on the exact server/replica the app connects to.

Never assume `inetOrgPerson` allows arbitrary custom attributes. If the app needs `employeeCode`, `employeeStatus`, or `appRevision`, the schema must declare those attributes and a compatible `objectClass`. The `@Attribute` annotation only maps a Java field; it does not install schema on the directory.

### Inspecting Schema Metadata

Read Root DSE to locate naming contexts and the subschema entry:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  namingContexts subschemaSubentry supportedControl supportedExtension
~~~

`subschemaSubentry` indicates where to read the schema when advertised via standard LDAPv3 conventions. Paths and read permissions vary across OpenLDAP, Active Directory, and other directory products. Never assume one schema DN works across every server.

## 9. Checking Permissions and Bind Identity

A successful Bind proves only that the server accepted the authentication session. It does not prove the account has rights to search, read attributes, Add, Modify, Delete, or rename DNs.

Distinguish:

- Authentication: are principal and password accepted?
- Authorization: which operations on which entries/attributes may that identity perform?

### Related Result Codes

- `invalidCredentials` (49): wrong principal/password, locked/disabled account, expired credential, or bind policy rejection.
- `inappropriateAuthentication` (48): unsuitable authentication mechanism.
- `insufficientAccessRights` (50): bind succeeded, yet ACLs deny the operation.
- `confidentialityRequired` (13): server requires confidentiality protection, typically TLS.
- `strongerAuthRequired` (8): server requires stronger authentication or integrity protection.

### ACL Checklist

- [ ] Search account has traverse/search rights on the base OU.
- [ ] Account has read rights on projected attributes.
- [ ] Account has read rights on `objectClass` and mapped attributes.
- [ ] Writer has Add rights under the parent OU.
- [ ] Writer has Modify rights on the exact attributes.
- [ ] Writer has Delete/ModifyDN rights if required by the use case.
- [ ] ACLs on group/`member` and user entries are checked separately.
- [ ] Testing uses the exact bind identity configured for the application.
- [ ] Never use Directory Manager/domain admin to mask service-account permission gaps.

If search returns entries yet mappers miss attributes, ACLs may allow reading only a subset of attributes. Compare results between a fully authorized account and the runtime account in a lab, without elevating production permissions to bypass ACLs.

## 10. Checking DNS and TCP Connectivity

Before debugging Spring, confirm the application host can resolve and connect to the exact endpoint.

In Windows PowerShell:

~~~powershell
Resolve-DnsName ldap.example.org
Test-NetConnection ldap.example.org -Port 636
Test-NetConnection ldap.example.org -Port 389
~~~

In Linux/macOS:

~~~bash
getent hosts ldap.example.org
nc -vz ldap.example.org 636
nc -vz ldap.example.org 389
~~~

Interpretation:

| Result | Investigation Path |
|---|---|
| DNS fails to resolve | DNS zone, search suffix, VPN, split DNS, SRV records |
| Connection refused | Host reachable, yet port not listening or firewall rejects |
| Timeout | Firewall drop, routing, VPN, unresponsive server, or wrong port |
| TCP succeeds yet LDAP fails | TLS, Bind, protocol, server policy, or request |
| Fails on only one instance | DNS cache, routing, firewall, truststore/JDK, or instance config |

If `ContextSource` lists multiple failover URLs, check each host individually. One working host does not guarantee every endpoint shares the same certificate, naming context, ACLs, and schema.

## 11. Checking Scheme, Port, and Transport

Distinguish connection security modes:

| Connection Mode | Typical URL | Flow |
|---|---|---|
| Plain LDAP | `ldap://host:389` | Direct LDAP connection |
| LDAPS | `ldaps://host:636` | TLS immediately upon connection establishment |
| StartTLS | `ldap://host:389` | LDAP connection upgraded via StartTLS extended operation |

Never configure `ldap://host:636` solely because the server listens on port 636. Likewise, never use `ldaps://host:389` if that endpoint is not configured for implicit TLS.

With simple bind, never transmit passwords over connections lacking TLS protection. If the server requires LDAP signing/SASL integrity or channel binding, verify server policy and supported client mechanisms.

## 12. Diagnosing TLS Certificates and Hostnames

TLS errors typically occur prior to LDAP Bind:

- `PKIX path building failed`.
- `unable to find valid certification path`.
- `certificate expired` / `not yet valid`.
- `No subject alternative DNS name matching`.
- `handshake_failure` or `protocol_version`.
- `peer closed connection during handshake`.

Check step by step:

1. Certificate is valid against system clock.
2. Server certificate is signed by a CA present in the JVM truststore.
3. Intermediate CAs are sent completely by the server or present in the trust chain.
4. SAN matches the exact hostname used in the application URL.
5. EKU/key usage permits server authentication.
6. The JDK supports the protocol/cipher suite required by the server.
7. Every failover endpoint presents a valid certificate.
8. Clocks on the application host and directory server are synchronized.

Prefer connecting via an FQDN listed in the certificate's SAN. If the app connects by IP while the certificate contains only a DNS SAN, hostname verification fails. Never fix this by disabling hostname verification or using a trust-all `TrustManager`.

### Checking Certificates from the Terminal

LDAPS:

~~~bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -showcerts \
  -verify_return_error
~~~

StartTLS:

~~~bash
openssl s_client \
  -starttls ldap \
  -connect ldap.example.org:389 \
  -servername ldap.example.org \
  -showcerts \
  -verify_return_error
~~~

These commands inspect the handshake and certificate chain. OpenSSL results on a developer workstation do not replace checking the JVM truststore inside the application's actual container/host.

Inspecting the truststore:

~~~bash
keytool -list -keystore /secure/path/ldap-truststore.p12 -storetype PKCS12
~~~

Never put truststore passwords in shell history, shared scripts, or tickets. Use prompts or a secret manager.

## 13. Enabling Controlled JSSE Debug Logging

When errors occur only inside the JVM, enable JSSE debug logging on a single test instance or controlled run:

~~~bash
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

The output helps identify:

- Which trust anchor the trust manager selected.
- The certificate chain sent by the server.
- TLS protocol/cipher negotiation.
- Where the handshake aborted.
- Whether hostname verification passed.

JSSE debug produces large logs and may expose sensitive infrastructure details. Enable it temporarily, limit instances and duration, protect log files, and turn it off once evidence is gathered. Never leave `all` enabled permanently in production.

### StartTLS

In JNDI, StartTLS uses extended operation OID `1.3.6.1.4.1.1466.20037` over an existing LDAP association, followed by `StartTlsResponse.negotiate()`. Complete the TLS handshake and hostname verification before sending simple bind credentials. Never return an improperly TLS-upgraded context into a connection pool that does not track that state.

## 14. Diagnosing LDAP Signing and Channel Binding in Active Directory

If only specific clients or JDK/driver versions are rejected after enabling AD security policies, check LDAP signing and channel binding.

LDAP signing provides integrity/authenticity for non-TLS SASL sessions; it does not provide confidentiality. TLS protects confidentiality, integrity, and server identity. Channel binding ties authentication to the TLS session in supported SASL flows.

Helpful Event IDs in the Directory Service log:

| Event ID | General Meaning |
|---:|---|
| 2886 | Warning about LDAP signing configuration on domain controller |
| 2887 | Summary of binds failing acceptable signing/TLS over an interval |
| 2888 | Summary of binds rejected for failing policy |
| 2889 | Client/identity details of binds failing signing requirements |
| 3039 | LDAP over TLS bind failed channel binding validation |
| 3074/3075 | Channel binding audit events, depending on version/configuration |

Event IDs, diagnostic granularity, and policy behavior depend on Windows Server version and settings. Look up domain controller events matching the client failure timestamp. Never weaken signing/channel-binding policies to hide errors; upgrade clients and configure TLS/SASL properly.

## 15. Checking Bind and Credentials

Use an independent LDAP tool to test the exact endpoint, principal, and authentication mechanism.

Example simple bind over LDAPS:

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" \
  -W
~~~

Depending on OS, OpenLDAP client packages provide `ldapwhoami`/`ldapsearch`. The `-W` flag prompts interactively for the password; avoid putting passwords directly on the command line.

If Bind fails:

- Check full DN, spelling, OU, and naming context.
- Check whether credentials rotated while the application still uses the old secret.
- Check if the account is locked, disabled, expired, or requires a password change.
- Check whether the server allows simple bind on that endpoint.
- Check TLS and LDAP signing/channel binding policies.
- Check principal format: full DN, UPN, or another server-specific format.
- Check whether a service account was confused with end-user credentials.

If CLI bind succeeds while Spring bind fails, compare truststore/JDK, URL, principal, authentication mechanism, and environment properties. The CLI may use the OS truststore while the JVM uses a separate truststore.

## 16. Checking Independent Search After Bind Succeeds

Once Bind succeeds, read Root DSE to verify server and naming contexts:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  namingContexts defaultNamingContext subschemaSubentry
~~~

Not every server returns all listed attributes; Active Directory may expose `defaultNamingContext`, while `namingContexts` is commonly used to discover naming contexts.

Next, test the specific base DN:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass
~~~

If the `OBJECT` search on the base succeeds, try `ONELEVEL` and a narrow filter. This isolates connection/Bind errors from base/filter/mapping bugs.

## 17. Checking Timeouts at the Right Layer

An operation can wait across multiple stages:

| Layer | Example Timeout | Meaning |
|---|---|---|
| DNS | Resolver timeout | Could not resolve IP |
| TCP connect | Connection timeout | Could not establish socket |
| TLS handshake | Handshake/network timeout | Could not complete TLS |
| LDAP Bind/read | JNDI read timeout | No response received from server |
| Search | `SearchControls` time limit | Server aborts search past limit |
| Pool | Max wait | Waiting for a context/connection to return |
| HTTP request | Application deadline | Total time allowed by API |

For the JDK LDAP provider, two common environment properties are:

- `com.sun.jndi.ldap.connect.timeout`: connection establishment timeout, in milliseconds.
- `com.sun.jndi.ldap.read.timeout`: wait timeout for LDAP responses, in milliseconds.

These properties are specific to the JDK LDAP provider and are not guaranteed across every JNDI provider. Values should be positive millisecond integers formatted as strings. Do not confuse read timeout with search time limit.

### Configuring in `LdapContextSource`

Spring LDAP lets you pass custom environment properties via `setBaseEnvironmentProperties`:

~~~java
@Bean
LdapContextSource ldapContextSource(
        LdapConnectionProperties properties) {

    LdapContextSource source = new LdapContextSource();
    source.setUrl(properties.url());
    source.setBase(properties.baseDn());
    source.setUserDn(properties.bindDn());
    source.setPassword(properties.bindPassword());

    Map<String, Object> environment = new HashMap<>();
    environment.put(
            "com.sun.jndi.ldap.connect.timeout",
            "3000");
    environment.put(
            "com.sun.jndi.ldap.read.timeout",
            "5000");

    source.setBaseEnvironmentProperties(environment);
    return source;
}
~~~

The 3-second/5-second values are illustrative. Choose timeouts based on baseline latency, failover URL count, pool wait, and request deadlines. With multiple failover URLs, total connect time can multiply by the number of endpoints attempted.

Search time limit is set separately via `SearchControls.setTimeLimit(...)` or the query builder. Connect/read timeouts do not replace search limits and vice versa.

## 18. Diagnosing the Connection Pool

When the application slows down or occasionally times out even though the LDAP server is healthy, inspect the pool:

- Active contexts count.
- Idle contexts count.
- Context borrow wait time.
- Invalid/closed contexts.
- Validation on borrow/return/idle.
- Number of distinct bind principals.
- Connection age and server idle timeout.
- Rate of `CommunicationException`/`AuthenticationException`.

Spring LDAP `PoolingContextSource` can validate `DirContext` instances on borrow, return, or while idle. Properties such as `max-active`, `max-total`, `max-wait`, `test-on-borrow`, and `test-while-idle` govern pool behavior.

Important defaults noted in current Spring LDAP documentation: `max-active` defaults to 8 per context type; `max-total` and `max-wait` default to -1, meaning unbounded per the pool's interpretation. Leaving wait unbounded can hang requests indefinitely when the pool runs dry. Set explicit bounds and monitor pool exhaustion.

### Native JNDI Pooling vs. Spring LDAP Pooling

Native JNDI pooling offers fewer validation and maintenance options. Spring LDAP pooling provides finer configuration and context validation. Do not stack multiple pooling mechanisms on top of each other without understanding how they interact.

If the application uses StartTLS or mutates security state on a context, be extra careful with pooling: JNDI pooling does not track arbitrary connection state changes. Never return a context whose security state was altered back to a pool as if it were a standard context.

When using per-user credentials, verify how the pool segregates principals. Never share a connection bound as User A for User B's operations.

## 19. Diagnosing Referrals and `PartialResultException`

An LDAP server may return referrals when entries/naming contexts reside on another server or operations must be handled at another endpoint.

Spring LDAP `ContextSource` supports referral strategies:

- `ignore`: ignore referrals.
- `follow`: client/provider chases referrals.
- `throw`: throws an exception for application handling.

With Active Directory, searches encountering referrals can raise `PartialResultException` if the provider does not handle them as expected. Spring LDAP exposes `ignorePartialResultException`, though enabling it can cause the application to silently omit part of the results.

Before changing referral policy:

1. Determine whether the search base lies outside the server's naming context.
2. Inspect which host/port the returned referral URL points to.
3. Check DNS, firewall, and TLS certificate of the target server.
4. Check whether the bind identity has permissions on the target server.
5. Determine whether the use case needs full multi-partition results or only the current subtree.
6. Only ignore partial results if business requirements tolerate incomplete data and appropriate metrics/auditing exist.

Never set `ignorePartialResultException=true` as a blanket fix for all search errors.

## 20. Distinguishing Configuration Errors from Repository/ODM Errors

If CLI tools and a basic `LdapTemplate` operation succeed while repositories fail, inspect mapping next:

- Does the entity use `@Entry`, `@Id`, and `@Attribute` from Spring LDAP ODM?
- Is the ID field of type `javax.naming.Name` as required by Spring Data LDAP?
- Do declared `objectClass` values match the entry and schema?
- Are multi-valued attributes mapped to appropriate collections?
- Are binary attributes annotated with `BINARY` properly?
- Are read/write converters registered on the right mapping layer?
- Does the repository target the right `LdapTemplate`/`ContextSource`?
- Are entity DNs full or relative to base?

A mapper can fail due to field types or converters even when Bind/Search at the LDAP layer works normally. Never tweak ACLs or truststores when the bug lies in ODM.

## 21. Checking Spring Configuration and Dependencies

Values to compare across local, test, staging, and production profiles:

| Component | What to Verify |
|---|---|
| `ContextSource` URL | Scheme, host, port, failover URL list |
| Base DN | Exact naming context, no duplicated base |
| Bind DN | Full principal and right authentication mechanism |
| Secret | Current secret version, no unintended whitespace/encoding |
| Environment properties | Connect/read timeouts, referral, TLS strategy |
| Truststore | Exact file/type/CA used by the running JVM process |
| `LdapTemplate` | Right `ContextSource`, scope/count/time defaults |
| Pool | Max active, max wait, validation, credential strategy |
| Repository | Uses the right `LdapTemplate` bean |
| Runtime | JDK version, Spring LDAP/Spring Data LDAP versions |
| DNS/failover | Each URL resolves and connects from the actual host/container |

Never compare configurations using only `application.yml`. Environment variables, secret injections, JVM system properties, and profiles can override values. Log redacted resolved settings at startup.

## 22. Quick Symptom and Investigation Table

| Symptom | Check First | Resolution Path |
|---|---|---|
| Connection refused | Host/port, listener, firewall | Fix endpoint/network |
| Connect timeout | DNS, routing, firewall, connect timeout | Fix network or timeout policy |
| `SSLHandshakeException` | Certificate chain, SAN, truststore, protocol | Install right CA, match hostname, align TLS |
| `PKIX path building failed` | JVM trust anchors/intermediate CA | Add trusted CA to JVM truststore |
| Hostname mismatch | URL host and certificate SAN | Use matching FQDN or issue proper certificate |
| `invalidCredentials` (49) | Bind DN, secret, account state | Fix principal/secret/account policy |
| `confidentialityRequired` (13) | Scheme/transport | Use LDAPS or StartTLS per policy |
| `strongerAuthRequired` (8) | Bind mechanism/signing | Use server-required SASL/TLS |
| `noSuchObject` (32) | Base DN, full/relative DN, replica | Fix base or naming context |
| `invalidDNSyntax` (34) | DN escaping/RDN grammar | Use `LdapNameBuilder` |
| Search returns empty | Scope, filter, `objectClass`, matching rules | Verify each component |
| `undefinedAttributeType` (17) | Schema attributes | Install schema or fix attribute name |
| `objectClassViolation` (65) | MUST/MAY, structural/auxiliary classes | Fix entry mapping/schema |
| `invalidAttributeSyntax` (21) | Format/Java type/encoding | Fix value and converter |
| `insufficientAccessRights` (50) | Entry/attribute/operation ACLs | Grant minimum required permissions |
| `entryAlreadyExists` (68) | Target DN | Check identity/idempotency |
| `notAllowedOnRDN` (67) | Attribute forming RDN | Preserve RDN value or rename |
| `PartialResultException` | Referrals/naming contexts | Handle referrals per policy |
| `CommunicationException` after idle | Stale pooled context/network idle timeout | Validate/evict connections |
| Hanging requests | Pool wait, connect/read/search timeout | Set per-layer deadlines |
| Repository fails, CLI works | ODM mapping/bean wiring | Check entity, converter, template |

## 23. Step-by-Step Diagnostic Runbook

During a production incident, follow this checklist:

### Step 1 — Isolate Scope

- Identify one specific endpoint/operation.
- Identify one app instance and one LDAP endpoint.
- Record timestamp, correlation ID, and exception chain.
- Determine whether the error affects all users or a single identity.

### Step 2 — Check Endpoint

- Resolve DNS from the actual application host/container.
- Test TCP to the exact port.
- Test failover URLs one host at a time.
- Never substitute a different hostname when testing TLS.

### Step 3 — Check TLS

- Inspect certificate chain, expiry, and SAN.
- Confirm the JVM truststore.
- Enable JSSE debug temporarily if needed.
- Never disable hostname verification or trust validation.

### Step 4 — Check Bind

- Run `ldapwhoami` or `ldapsearch` with the same endpoint and principal.
- Enter the password interactively.
- Inspect account state and bind policy.
- Check LDAP signing/channel binding if using AD.

### Step 5 — Check Base/DN/Filter

- Read Root DSE / `namingContexts`.
- Run `OBJECT` search on the base.
- Run `ONELEVEL` search with a narrow filter.
- Verify relative/full DN and filter escaping.

### Step 6 — Check Schema/ACLs

- Verify `objectClass`, MUST/MAY, and attribute syntax.
- Test reads and writes using the exact service account.
- Verify permissions per entry and per attribute.

### Step 7 — Check Runtime

- Compare `ContextSource`, truststore, timeouts, and referrals.
- Check pool waits/validation.
- Compare `LdapTemplate` against repository/ODM.
- Confirm dependency versions and runtime JDK.

### Step 8 — Verify and Close Incident

- Re-run the smallest reproducible operation.
- Confirm no partial results or hidden failures remain.
- Document root cause and applied changes.
- Add tests/metrics to catch regressions.
- Revoke temporary debug logging and temporary privileges after investigation.

## 24. Diagnostic Logging and Metrics

Suggested metrics:

- `ldap_connection_attempts_total{endpoint,result}`
- `ldap_bind_failures_total{reason}`
- `ldap_operation_duration_seconds{operation}`
- `ldap_operation_errors_total{result_code}`
- `ldap_pool_active`
- `ldap_pool_idle`
- `ldap_pool_wait_seconds`
- `ldap_tls_handshake_failures_total{reason}`
- `ldap_referrals_total`
- `ldap_partial_results_total`

These names are suggestions, not built-in Spring LDAP metrics. Never put DNs, UIDs, emails, raw filters, or passwords into metric labels; those carry PII and cause high cardinality.

Safe fields to log:

- Correlation ID.
- Endpoint alias, transport, and app instance.
- Operation type.
- Base alias, scope, and redacted filter template.
- Bind principal alias.
- Result code, exception class, and cause chain.
- Latency, pool wait, timeout, and retry count.

Never log credentials, `userPassword`, private keys, certificate bytes, or full attribute dumps.

## 25. Diagnostic Testing in Test Environments

An integration test suite should cover:

| Scenario | Expected Outcome |
|---|---|
| Wrong `ContextSource` URL | Clear connection error |
| Wrong base DN | Distinguish `noSuchObject` from empty search |
| Wrong bind DN/password | Authentication failure |
| Valid bind, insufficient ACL | Search/read/write rejected appropriately |
| Filter with special characters | Encoded properly |
| Attribute absent from schema | Schema error identified |
| Missing MUST attribute | `objectClass` violation |
| Invalid attribute syntax value | Invalid attribute syntax error |
| Untrusted certificate CA | TLS handshake fails |
| Hostname mismatches SAN | Hostname verification fails |
| Referral returned | Follows selected `follow`/`throw`/`ignore` policy |
| Closed pooled connection | Validation/eviction works |
| Slow server | Connect/read/search timeouts distinguishable |
| Partial result | Not treated as full success |
| Bad repository mapping | Distinguished from connection/Bind errors |

TLS tests must use test certificates with realistic CAs and SANs. Never write tests that pass via a trust-all `TrustManager`.

## 26. Practice Lab

**Context:** A Spring Data LDAP application searches employees under `ou=people,dc=example,dc=org`, yet occasionally encounters `CommunicationException`, `NameNotFoundException`, and `SchemaViolationException`. Recent deployments have also hit TLS handshake failures.

Execute on a test LDAP directory:

1. Record resolved `ContextSource` URL, base DN, bind DN, and timeouts.
2. Run `Resolve-DnsName`/`Test-NetConnection` or `getent`/`nc` to check DNS/TCP.
3. Run `openssl s_client` to test LDAPS and StartTLS on their respective ports.
4. Run `keytool` to inspect the JVM truststore and certificate chain.
5. Enable JSSE debug temporarily to identify which TLS handshake phase fails.
6. Run `ldapwhoami` to verify bind with the same principal.
7. Read Root DSE to confirm `namingContexts`/`subschemaSubentry`.
8. Run an `OBJECT` search on the base, then a `ONELEVEL` search with a specific filter.
9. Create a UID containing valid special characters and verify filter/DN builders encode properly.
10. Intentionally use a non-existent attribute and an `objectClass` missing a MUST attribute; classify result codes.
11. Test ACLs using separate read-only and write accounts.
12. Simulate referrals/`PartialResultException` and record behavior across referral policies.
13. Lower timeouts in tests to confirm connect/read/search timeouts are distinct.
14. Simulate a stale pooled connection; verify validation and eviction.
15. Run the same query via `LdapTemplate` and then `LdapRepository` to isolate ODM errors.
16. Build a table mapping symptom → evidence → root cause → remediation.
17. Add redacted metrics/logs and write a runbook so another engineer can reproduce the diagnosis.

**Completion criteria:** learners pinpoint the failing layer with evidence, distinguish connectivity/TLS/Bind/DN/filter/schema/ACL/runtime errors, fix the exact config or data issue, and re-verify using both LDAP CLI tools and Spring LDAP.

## 27. Summary and References

Spring Data LDAP diagnostics must proceed layer by layer. Verify endpoint and TLS first, followed by Bind, Root DSE, base/DN, filters, schema, ACLs, and finally pooling/referrals/ODM. Preserve result codes and cause chains to avoid fixing the wrong layer.

Key principles to remember:

- `ContextSource` base makes operational DNs relative; bind DNs must still be full DNs.
- Use `LdapNameBuilder` for DNs and Filter APIs/`LdapEncoder` for filters.
- Empty search results differ from a non-existent base DN.
- Successful Bind does not imply read/write permissions.
- ODM annotations do not install schema on the directory.
- LDAPS and StartTLS follow different setup paths; verify trust chains and hostnames.
- Connect/read timeouts differ from search time limits.
- Pool exhaustion and stale contexts can look like network errors.
- Referrals/`PartialResultException` can leave results incomplete.
- Never disable certificate validation, hostname verification, or ignore partial results to hide errors.
- Log sufficient evidence without exposing credentials or PII.
- Verify fixes using both independent LDAP CLI tools and Spring integration tests.

References:

- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511): DNs, Search, Bind, referrals, and result codes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): simple bind, SASL, and credential protection requirements.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` URL/base/bind DN, referrals, and `LdapTemplate` defaults.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): building dynamic DNs with `LdapNameBuilder` and core operations.
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): base path, bind DN, environment properties, and pooling.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): validation, pool sizing, max wait, and context lifecycle.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search, lookup, exception translation, and referral behavior.
- [Spring LDAP — LdapEncoder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html): `filterEncode` and `nameEncode`.
- [Oracle JNDI LDAP Provider](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/module-summary.html): connect/read timeouts and provider-specific properties.
- [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): TLS handshake diagnostics and `javax.net.debug`.
- [Java StartTlsResponse API](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/javax/naming/ldap/StartTlsResponse.html): StartTLS negotiation and hostname verification.
- [Microsoft Learn — LDAP Signing Overview](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/ldap-signing): LDAP signing, TLS, and event diagnostics in Active Directory.
- [Microsoft Learn — LDAP Channel Binding](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/ldap-channel-binding): channel binding and event IDs.
