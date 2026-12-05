# Controlling Referrals to Prevent Sending Credentials Out of Scope

A Spring Boot application connects to an internal directory using a technical account `cn=app-reader,ou=services,...`. When searching from the root DN, the LDAP server returns a **referral** pointing to `ldap://partner-directory.example.net:389`. If the client follows the referral automatically, it can open a connection to a different server than the original one. Crucially, JNDI can reuse the **original context's environment**, including authentication credentials, when creating a referral context by default.

This is a critical security boundary. A referral is routing data returned by the directory; it does not prove that the target server belongs to the same organization, is trusted, uses TLS, or is authorized to receive the application's bind credentials. An uncontrolled referral can redirect the client to an out-of-scope server, exposing bind identities, passwords, and query data.

In the **Data Security** chapter of the **SPRING_DATA_LDAP** module, this lesson covers how to control referrals when using Spring LDAP, `LdapTemplate`, `ContextSource`, and JNDI. We will select an explicit referral policy, validate target URLs and naming contexts, isolate credentials per target, restrict network/TLS settings, handle partial results, and test against a test directory. The core principle is **never sending authentication credentials to a target merely because a referral asked the client to redirect**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain referrals and continuation references in LDAP searches.
2. Describe the risk of sending bind credentials to a server specified by a referral.
3. Distinguish the three JNDI policies: `follow`, `ignore`, and `throw`.
4. Configure Spring LDAP to handle referrals explicitly.
5. Validate the scheme, hostname, port, DN, and naming context scope of referral URLs.
6. Use `ReferralException.getReferralContext(env)` with a separate authentication environment for approved targets.
7. Distinguish service account credentials, end-user credentials, and target-specific referral credentials.
8. Handle disallowed referrals, referral loops, non-TLS referrals, and incomplete search results.
9. Write integration tests proving credentials are never sent to hosts outside an allowlist.

## 2. What Is a Referral?

A directory can partition data across multiple naming contexts or servers. The server receiving a request may not hold the target entry, yet know another server that serves that branch. In that case, it sends a **referral** to the client.

Example directory tree:

~~~text
dc=corp,dc=example
├── ou=employees
│   └── ldap01.corp.example
├── ou=partners
│   └── partner-directory.corp.example
└── ou=services
    └── cn=app-reader
~~~

The application searches a subtree from `dc=corp,dc=example`. Server `ldap01` may return a referral for `ou=partners`, pointing to an LDAP URL on the partner server.

~~~text
Application
   |
   | Search: dc=corp,dc=example
   v
ldap01.corp.example
   |
   | Referral: ldap(s)://partner-directory.../ou=partners,...
   v
Referral target server
~~~

Referrals can appear in several forms:

- **Referral result:** the server returns an LDAP result directing the client elsewhere.
- **Search result reference / continuation reference:** during a search, the server returns references to other naming contexts that may hold matching entries.
- **Referral entry:** a special entry containing reference information, depending on the server and controls used.

The client must decide whether to follow that pointer. A referral URL can carry hostname, port, DN, and query components such as attributes, scope, filter, or extensions. Therefore, checking only the hostname is insufficient if the application must protect data scope.

### 2.1. A Referral Is Not Failover

| Referral | Failover |
| --- | --- |
| Redirects to another naming context or partition. | Switches to an alternate endpoint when the current one fails. |
| Target may serve a different branch of data. | Target is typically a replica/endpoint of the same logical service. |
| May require different credentials and ACLs. | May use the same service identity if replica policy permits. |
| Referral URL must be validated as untrusted input. | Backup endpoints must belong to a trusted configuration list. |

Never enable `follow` just so the app automatically switches to a backup server. Failover should rely on an application-managed endpoint list; referrals require a dedicated verification flow.

## 3. Threat: Original Context Credentials May Be Reused for Referrals

Suppose the application creates a JNDI context with:

~~~text
Context.SECURITY_AUTHENTICATION = simple
Context.SECURITY_PRINCIPAL      = cn=app-reader,ou=services,dc=corp,dc=example
Context.SECURITY_CREDENTIALS    = <app-reader secret>
Context.REFERRAL                = follow
~~~

The server returns a referral to `ldap://untrusted.example.net:389`. If the provider follows the referral automatically using the initial authentication environment, the client may send the bind identity/credentials to that target. Consequences can include:

1. Service account credentials leave the intended trust boundary.
2. Simple bind passwords can travel over an unencrypted connection if the target uses `ldap://` and the client does not upgrade to TLS.
3. The target can log bind DNs, passwords, or query metadata.
4. The target can return forged or altered data, or chain another referral to redirect further.
5. The service account might hold broader read rights than intended on an unexpected target.

Oracle JNDI clearly documents that the zero-argument `ReferralException.getReferralContext()` reuses the original context's environment, including security properties. The `getReferralContext(env)` API is provided to create a referral context with a different environment when different credentials are needed. Therefore, **never call the zero-argument overload before the target is verified and authorized to receive credentials**.

RFC 4511 also warns that a malicious party can inject referrals to redirect clients to spoofed servers. Clients should exercise caution or reject referrals lacking proper security safeguards; referrals from a StartTLS operation require special care and should not be accepted as arbitrary redirect paths.

## 4. Three Referral Policies in JNDI

The JNDI LDAP provider uses the environment property `java.naming.referral` (constant `Context.REFERRAL`) to decide how referrals are handled:

| Value | Behavior | Security implication |
| --- | --- | --- |
| `follow` | Provider follows referrals automatically. | Can reuse the initial context's security environment; consider only when topology and credential forwarding are strictly controlled. |
| `ignore` | Provider does not follow referrals. | Does not forward bind credentials on referrals, though results may be incomplete; never treat every search as complete. |
| `throw` | Provider throws `ReferralException` for the application to decide. | Suitable when target verification, allowlists, and separate credentials are required before following. |

If unconfigured, the default depends on the provider. With Oracle's JNDI LDAP provider and Spring LDAP `AbstractContextSource`, the default is typically `ignore`. Do not rely on this default as a verified security policy; configure it explicitly.

### 4.1. `follow`: Convenient but Expands the Trust Boundary

`follow` lets the provider handle referrals automatically. This can suit a tightly governed directory topology where all targets share a trust domain, TLS/hostnames are valid, and the service account is authorized to bind to every target. Without referral URL controls, however, the app can be steered to unintended hosts.

Before using `follow`, ensure:

- A curated, verified target list.
- Mandatory TLS, valid certificate chains, and valid hostnames on every target.
- Credentials authorized on all targets, with clear least privilege and data scope.
- Network egress rules permitting connections only to required hosts/ports.
- Referral depth/count limits, timeouts, and loop detection.
- Integration tests proving the provider never sends credentials out of scope.

If you cannot prove these conditions, do not enable automatic `follow`.

### 4.2. `ignore`: Does Not Follow Referrals, but May Return Partial Results

With the Oracle JNDI LDAP provider, setting `ignore` on LDAPv3 causes the provider to automatically send the **ManageDsaIT control**, asking the server to return referral entries as normal entries instead of redirecting. If the server does not support that control and still returns a referral, the provider may throw `PartialResultException` to signal that more results may remain unretrieved.

Therefore:

- `ignore` does not mean "searches always succeed completely."
- `ignore` does not mean "the server sends no referrals."
- If the app needs data in a referred partition, ignoring referrals produces incomplete results.
- Never use a partial list to delete users in sync jobs or conclude a user does not exist.

This can be an appropriate choice when business logic intentionally searches only the local naming context and does not need out-of-scope branches. The API should clearly reflect the search scope.

### 4.3. `throw`: Reject Automatically and Verify Before Following

`throw` instructs JNDI to throw `ReferralException` upon encountering a referral. The application can inspect `getReferralInfo()`, verify the target, and decide to:

- Follow the referral with a dedicated authentication environment if the target is permitted.
- Skip the referral via `skipReferral()` if not permitted.
- Abort the operation and report a partial/failed result if the referral is required for the query.

For searches returning a `NamingEnumeration`, a referral can appear after several normal entries have already been returned. Once `ReferralException` is thrown, the old enumeration is no longer valid; the program must re-invoke the original search on the referral context per JNDI guidance. Manual handling therefore requires managing the enumeration, referral state, and partial results.

**Recommendation for apps with broad-privilege service accounts:** set `throw` as the baseline policy, then follow only verified targets with separate credentials. If the application does not need referred partitions, reject the referral and report incomplete data scope per the API contract.

## 5. Explicit Spring LDAP Configuration

Spring LDAP `AbstractContextSource` provides `setReferral(String)` to configure the JNDI policy. Example configuring `LdapContextSource` in Java configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    LdapContextSource ldapContextSource(
            DirectoryProperties properties) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url());
        source.setBase(properties.baseDn());
        source.setUserDn(properties.bindDn());
        source.setPassword(properties.bindPassword());

        // Do not follow referrals automatically before the app verifies the target.
        source.setReferral("throw");

        return source;
    }
}
~~~

`DirectoryProperties` is application-defined configuration drawing secrets from a secret manager or platform secret mechanism. Spring invokes bean lifecycle initialization after creation; if instantiating `LdapContextSource` outside a Spring container, call `afterPropertiesSet()` after setting all properties.

When using Spring Boot auto-configuration, configure referrals via the corresponding LDAP environment property or an explicit `ContextSource` bean. Verify the actual value applied in the context; never assume every Boot version binds the same property name without verification.

### 5.1. Limits When Handling Referrals Through `LdapTemplate`

`LdapTemplate` manages contexts, enumerations, and translation of `NamingException` into Spring LDAP exceptions. With `throw`, the application may encounter `org.springframework.ldap.LdapReferralException` or a related exception depending on the provider. Against certain Active Directory servers, referrals during search may surface as `PartialResultException`; Spring LDAP documentation notes there is no way to manually follow such referrals through `LdapTemplate` in that case.

If a use case truly requires walking each referral, verifying targets, and supplying separate credentials, test against the exact server/provider/version. You may need a low-level JNDI adapter managing `LdapContext` and enumerations directly. Never assume `LdapTemplate.search(...)` always delivers a raw JNDI `ReferralException` to the caller. In particular, never set `ignorePartialResultException=true` to mask errors when business logic requires data from all partitions; that option can make searches return without signaling that a referred branch was skipped.

### 5.2. Related Configuration

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap01.corp.example:636
    base: dc=corp,dc=example
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      com.sun.jndi.ldap.connect.timeout: "3000"
      com.sun.jndi.ldap.read.timeout: "5000"
~~~

The example above illustrates a TLS endpoint and JNDI LDAP provider timeouts. The referral policy should be set explicitly via `LdapContextSource.setReferral("throw")` or the verified corresponding property. Never put credentials in URLs, query strings, Git-committed config files, or logs.

### 5.3. Do Not Confuse `ContextSource` with User Authorization

An application usually uses a service account to bind to LDAP. The service account is the application's technical identity, not the currently logged-in HTTP user. Just because LDAP ACLs let the service account read an entry does not mean the HTTP caller is authorized to see it.

Therefore:

- LDAP ACLs limit what the bind identity can read/write.
- Spring Security / service authorization limits what the caller may view.
- A referral allowlist limits which servers the application may connect to.
- Credential policy limits which identity may bind to each target.

These four layers answer four distinct questions and must be tested separately.

## 6. Verifying Referral URLs Before Connecting

A referral URL is data received from the directory. Treat it as untrusted input, even when the source server is internal.

### 6.1. Validating the Scheme

If the application requires TLS, accept only:

- `ldaps://` with verified certificate chain and hostname.
- Or an explicitly app-controlled StartTLS flow guaranteeing StartTLS succeeds before bind.

Reject plaintext `ldap://` when policy requires encryption. Never downgrade automatically from LDAPS to LDAP. RFC 4511 recommends clients reject referrals returned by a StartTLS operation; never use StartTLS as a stepping stone for referrals to unverified hosts.

### 6.2. Validating Hostname and Port

Do not accept any hostname merely because it ends with `corp.example`. Match against **exact configured hostnames**, for example:

~~~text
Allowed:
  ldap01.corp.example
  ldap-partners.corp.example

Rejected:
  ldap01.corp.example.attacker.net
  ldap-evil.corp.example
  127.0.0.1
  169.254.169.254
~~~

Rules should include:

1. Accept only the defined scheme, typically `ldaps`.
2. Accept only the defined port, typically 636 for LDAPS.
3. Canonicalize hostnames with IDNA and lowercase before comparing.
4. Use exact allowlist matching, never `endsWith("corp.example")`.
5. Reject URLs with user-info, fragments, or malformed authority components.
6. Enforce DNS/network egress controls so targets cannot resolve to out-of-scope IPs.
7. Keep the hostname in the URL so TLS hostname verification can verify the SAN accurately.

A hostname allowlist does not replace network egress policies. If DNS is altered or hijacked, an allowlisted hostname can still resolve to an unwanted IP address. Network policies/firewalls must constrain actual destinations.

### 6.3. Validating DN and Naming Context

A referral to a valid host can still point to an **out-of-scope data branch**. For instance, the app may only read `ou=employees,dc=corp,dc=example`, yet the referral points to `ou=finance,dc=corp,dc=example`.

Verify:

- Does the DN in the referral URL fall within the allowed naming context?
- Do the URL's scope/filter/attributes fit the original use case?
- Is the referral asking to expand the query into a branch the caller/service account may not access?
- Does the target match the managed partition in the topology?

When comparing DNs, use `LdapName`/`Rdn` for structural parsing, never `String.endsWith(...)`. DNs are hierarchical strings with escaping and RDN ordering; raw string matching can yield wrong results.

### 6.4. Never Let Referrals Dictate Arbitrary Queries

A referral URL can carry DN, attributes, scope, filter, and extensions. The application should enforce policy:

- Keep the safely built business filter; do not swap in an arbitrary filter supplied by the target without a valid use case.
- Request only required attributes.
- Never allow referrals to widen scope beyond the original boundary.
- Reject extensions not supported by the application.
- Never use raw referral URLs as user-passable API parameters.

## 7. Allowlisting Referral Targets in Java

The example below checks the authority portion of a referral URL. This is an **initial check layer**, not a full RFC 4516 parser. In production, a parser must handle referral info in the exact representation returned by the JNDI provider, decode DNs/URLs per standard, and verify the naming context before creating a context.

~~~java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class ReferralTargetPolicy {

    private final Set<String> allowedHosts;

    public ReferralTargetPolicy(Set<String> allowedHosts) {
        this.allowedHosts = allowedHosts.stream()
                .map(host -> IDN.toASCII(host).toLowerCase(Locale.ROOT))
                .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }

    public boolean allowsAuthority(URI referralUri) {
        if (referralUri == null) {
            return false;
        }

        if (!"ldaps".equalsIgnoreCase(referralUri.getScheme())) {
            return false;
        }
        if (referralUri.getRawUserInfo() != null
                || referralUri.getFragment() != null) {
            return false;
        }

        String host = referralUri.getHost();
        if (host == null || host.indexOf(':') >= 0 || host.matches("[0-9.]+")) {
            // This example allows only DNS hostnames, rejecting IPv4/IPv6 literals.
            return false;
        }

        final String canonicalHost;
        try {
            canonicalHost = IDN.toASCII(host).toLowerCase(Locale.ROOT);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        int port = referralUri.getPort() == -1
                ? 636
                : referralUri.getPort();

        return port == 636 && allowedHosts.contains(canonicalHost);
    }
}
~~~

Example initialization:

~~~java
ReferralTargetPolicy policy = new ReferralTargetPolicy(Set.of(
        "ldap01.corp.example",
        "ldap-partners.corp.example"
));
~~~

**Do not stop at `allowsAuthority`.** Before following a referral, use a verified LDAP URL parser to inspect DN/scope/filter/extensions; verify the DN belongs to an allowed naming context; check TLS certificates/hostnames; and enforce network egress policies. Never substitute a simple hostname match for those steps.

### 7.1. Never Assume `getReferralInfo` Is Always a Single `String`

`ReferralException.getReferralInfo()` returns `Object`. With the LDAP provider, the info may hold one URL or multiple URLs in a provider-dependent representation. Never call `toString().split(" ")` and treat each piece as a valid URL.

Create a dedicated adapter:

~~~java
public interface ReferralInfoParser {
    java.util.List<java.net.URI> parse(Object referralInfo);
}
~~~

The adapter must be tested against the provider/server in use, handle RFC 4516 URL encoding, limit URL length/count, and reject unparseable data. If it cannot be parsed cleanly, reject the referral.

## 8. Isolating Credentials per Referral Target

This is the most critical part of the lesson.

### 8.1. Avoid the Zero-Argument Overload

~~~java
// DANGEROUS if the target is unverified:
Context referred = referralException.getReferralContext();
~~~

Per JNDI, the zero-argument overload builds a referral context using the environment of the context that threw `ReferralException`. That environment may contain:

- `Context.SECURITY_PRINCIPAL`
- `Context.SECURITY_CREDENTIALS`
- `Context.SECURITY_AUTHENTICATION`
- Related TLS/provider properties.

If the original context uses a broad-privilege service account, calling this overload before checking the referral can transmit credentials to an out-of-scope target.

### 8.2. Use `getReferralContext(env)` with a Dedicated Environment

JNDI provides `ReferralException.getReferralContext(Hashtable<?, ?> env)` to create a referral context using an explicit environment. When different credentials are needed, construct a separate environment for the verified target:

~~~java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.ReferralException;
import javax.naming.directory.DirContext;

public final class ApprovedReferralConnector {

    public DirContext connect(
            ReferralException referral,
            ReferralTarget target,
            ReferralCredential credential) throws NamingException {

        if (!target.approved()) {
            throw new SecurityException("Referral target is not approved");
        }

        Hashtable<String, Object> targetEnvironment = new Hashtable<>();
        targetEnvironment.put(
                Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        targetEnvironment.put(Context.SECURITY_AUTHENTICATION, "simple");
        targetEnvironment.put(
                Context.SECURITY_PRINCIPAL,
                credential.bindDn());
        targetEnvironment.put(
                Context.SECURITY_CREDENTIALS,
                credential.secret());
        targetEnvironment.put(
                "com.sun.jndi.ldap.connect.timeout", "3000");
        targetEnvironment.put(
                "com.sun.jndi.ldap.read.timeout", "5000");

        // Do not copy the original environment that may hold broad credentials.
        return (DirContext) referral.getReferralContext(targetEnvironment);
    }
}
~~~

`ReferralTarget` and `ReferralCredential` are application-defined types. `ReferralCredential` must come solely from a credential provider for approved targets; never extract passwords from URLs, referral payloads, or HTTP inputs.

**Important note:** `getReferralContext(env)` uses the supplied environment to create the referral context. The snippet above illustrates the standard JNDI LDAP provider as a configuration skeleton; verify exact provider/runtime behavior. Approved referral URLs must use `ldaps://`; truststores and hostname verification must still be configured in the JVM. Never copy the original environment and swap only the hostname; the separate environment must explicitly provide the context factory, timeouts, and authentication needed for the target without carrying out-of-scope credentials.

If the target supports anonymous reads and business policy permits it, you may create the referral context without credentials. If binding is required, use a service account **dedicated to that target or trust domain**, with least privilege.

### 8.3. Per-Target Credential Provider

Never hard-code passwords or reuse one full-privilege service account across all referrals. Separate responsibility with an interface:

~~~java
public interface ReferralCredentialProvider {
    ReferralCredential credentialFor(ReferralTarget target);
}
~~~

An implementation might map:

| Referral target | Credential | Permissions |
| --- | --- | --- |
| `ldap01.corp.example` | `corp-directory-reader` | Read in employees OU. |
| `ldap-partners.corp.example` | `partner-directory-reader` | Read in granted partners OU. |
| Host outside allowlist | No credential issued. | Reject referral. |

The credential provider should:

- Return credentials only after the target is verified.
- Fetch secrets from a secret manager/vault, never committed config.
- Never log or serialize secrets.
- Never return credentials belonging to a different trust domain.
- Support rotation/revocation and audit credential issuance.
- Be able to reject a target outright even if its hostname is allowlisted when the target is no longer authorized.

### 8.4. Never Use HTTP User Credentials as Referral Credentials

Users sign in to the application with an HTTP identity, while the app binds to LDAP with a service account. The two credentials serve different purposes.

Never forward an HTTP caller's access token, session, or password into an LDAP referral unless the authentication architecture is specifically designed for it, uses an approved delegation mechanism, and the target supports it. Normally, the application uses a least-privilege technical credential and enforces caller authorization at the service layer.

## 9. Safe Referral Processing Flow

A controlled workflow can be expressed as follows:

~~~mermaid
flowchart TD
    A["LDAP search on original context"] --> B{"ReferralException thrown?"}
    B -- "No" --> C["Process results normally"]
    B -- "Yes" --> D["Read referralInfo"]
    D --> E["Parse URL per provider/RFC 4516"]
    E --> F{"Valid scheme, host, port?"}
    F -- "No" --> X["Reject referral"]
    F -- "Yes" --> G{"DN/scope/filter in scope?"}
    G -- "No" --> X
    G -- "Yes" --> H["Verify TLS + egress policy"]
    H --> I{"Target trusted?"}
    I -- "No" --> X
    I -- "Yes" --> J["Fetch target-specific credential"]
    J --> K["getReferralContext(targetEnv)"]
    K --> L["Re-execute original operation"]
    L --> M{"Another referral?"}
    M -- "Yes" --> D
    M -- "No" --> N["Assess completeness"]
    X --> O["PARTIAL or FAILED"]
~~~

Step by step:

1. Configure `Context.REFERRAL` to `throw`.
2. Execute the LDAP operation with application-controlled base/scope/filter.
3. Upon `ReferralException`, stop the current enumeration and record state.
4. Read `getReferralInfo()` through a tested parser.
5. Verify scheme, host, port, URL components, and naming context.
6. Confirm the target is allowlisted, TLS/hostname checks pass, and network egress permits it.
7. Obtain a target-specific credential or choose anonymous read per policy.
8. Call `getReferralContext(targetEnvironment)`; never use the zero-argument overload.
9. Re-run the original operation on the referral context with the same controlled parameters.
10. Close contexts/enumerations properly along the lifecycle and handle any subsequent referrals.
11. Mark the search complete only if every required branch was processed without partial errors.

### 9.1. Pseudocode for Manual Following

Because `ReferralException` can occur while iterating the enumeration, the `try/catch` loop must wrap both the search call and result iteration. Each referral must be verified individually:

~~~java
while (true) {
    try {
        NamingEnumeration<SearchResult> results =
                currentContext.search(base, filter, controls);

        try {
            while (results.hasMore()) {
                process(results.next());
            }
        } finally {
            results.close();
        }

        break; // Search and all required referrals finished.

    } catch (ReferralException referral) {
        Object info = referral.getReferralInfo();

        List<URI> urls = referralInfoParser.parse(info);
        ReferralTarget target = policy.approve(urls);

        if (target == null) {
            // Fail closed: do not create context or proceed with source credentials.
            throw new ReferralRejectedException("Referral target is not approved");
        }

        ReferralCredential credential =
                credentialProvider.credentialFor(target);

        DirContext referredContext =
                approvedConnector.connect(referral, target, credential);

        currentContext = referredContext;
        // Loop repeats the search with the same base/filter/controls.
    }
}
~~~

This is **flow-illustrative pseudocode**, not a copy-pasteable production implementation. `ReferralRejectedException`, the parser, policy, and `currentContext` lifecycle management must be defined by your application. When a referral is rejected, the example aborts the operation; previously collected results must be marked PARTIAL/FAILED if the rejected branch was needed for completeness. Never accidentally close the original context or leak unclosed referral contexts.

### 9.2. Skipping Referrals and Partial Results

`ReferralException.skipReferral()` skips the current referral and returns `true` if another referral remains to process. Under the JNDI workflow, calling `getReferralContext()` afterward may be needed to proceed to the next referral. If a skipped referral was needed for full results, the outcome must be marked PARTIAL.

In applications holding sensitive credentials, never call zero-argument `getReferralContext()` just to continue after `skipReferral()`: that overload uses the source context's environment. To process remaining referrals, use a flow with a controlled per-target environment; if that cannot be guaranteed, stop the search and return PARTIAL/FAILED.

Never:

- Catch `ReferralException` and return the current list as a complete result.
- Catch `PartialResultException` and return an empty list.
- Report a scan as complete when a mandatory partition was unreachable.
- Use partial data to delete or disable entries in internal systems.

## 10. Trust Boundaries and Access Rights

Being allowed to connect to a referral target does not mean the application may read every entry there. Evaluate three identities/scopes:

| Component | Question | Control mechanism |
| --- | --- | --- |
| HTTP caller | Which tenant/OU may the user view? | Spring Security, tenant/ownership authorization. |
| Bind identity on source LDAP | What may the service account search/read? | LDAP ACLs, least privilege. |
| Bind identity on referral target | Which credential may bind and read which branch? | Per-target credential provider, separate ACLs. |

### 10.1. Verifying Naming Contexts by DN Structure

Suppose the app only permits:

~~~text
ou=employees,dc=corp,dc=example
ou=partners,dc=corp,dc=example
~~~

A referral to:

~~~text
ou=finance,dc=corp,dc=example
~~~

must be rejected if `ou=finance` is outside the configured scope. Never compare DNs via suffix strings, as RDNs may include escapes, commas, and Unicode. Use `LdapName` to compare RDNs structurally, and enforce permitted base DNs per target.

### 10.2. Least-Privilege Credentials

A referral reader account should:

- Hold only bind and search/read rights on the assigned naming context.
- Read only required attributes.
- Hold no add/delete/modify rights if the app only searches.
- Hold no permission to read password hashes or unnecessary sensitive data.
- Have its own secret per trust domain and rotation schedule.
- Be revocable independently of the source service account.

Never use Domain Admin or Directory Manager as a universal credential "just to make referrals work."

### 10.3. TLS and Network Egress

For every allowlisted target:

- Mandate LDAPS or StartTLS per policy.
- Verify certificate chains and hostnames/SANs.
- Never disable hostname verification.
- Never allow redirects/downgrades to plaintext.
- Restrict outbound traffic via firewall/network policy.
- Block connections to loopback, link-local, metadata endpoints, or IP ranges outside the directory trust domain.
- Monitor certificate expirations and DNS changes.

RFC 4511 warns that referrals can be abused to redirect clients. TLS protects the connection to the target and authenticates its identity; allowlists and egress policies govern **which targets are permitted to connect**. All three must work together.

## 11. Common Mistakes in Controlling Referrals

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Relying on default referral behavior unchecked. | Defaults depend on provider; Spring LDAP/JNDI often ignore, which can cause partial results. | Explicitly configure `throw` or the chosen policy. |
| Enabling `follow` to "automatically search everything." | Can forward the original security environment to targets. | Enforce allowlists, TLS, credential scoping, and integration tests first. |
| Calling zero-argument `getReferralContext()`. | Reuses the original context's environment, potentially including bind credentials. | Use only after policy checks; prefer the overload taking a target-specific environment. |
| Checking hostnames only with `endsWith`. | Accepts spoofed hosts like `corp.example.attacker.net`. | Exact allowlist matching after canonicalization. |
| Checking only host, ignoring DN. | Can query out-of-scope naming contexts. | Structural DN comparison against allowed bases. |
| Accepting `ldap://` when TLS is required. | Bind credentials/data may travel in plaintext. | Require `ldaps` or controlled StartTLS. |
| Using one full-privilege bind account for all targets. | Credential compromise affects a wide scope. | Per-target credential provider and least privilege. |
| Logging full referral URLs and environments. | Can leak DNs, filters, queries, or credentials. | Log sanitized target alias, scheme, outcome, and correlation ID. |
| Ignoring `PartialResultException`. | App claims complete results when partitions are missing. | Mark PARTIAL/FAILED and handle per contract. |
| Not bounding referral loops. | Can trigger connection loops/resource exhaustion. | Cap depth/count, set timeouts, track visited targets. |
| Following referrals from StartTLS arbitrarily. | Can break TLS-upgrade security boundaries. | Reject per policy/RFC and accept only verified targets. |

## 12. Testing Referral Security

Prepare a test environment containing:

- A source LDAP server with a reader service account.
- A valid referral target using LDAPS and separate credentials.
- A referral target outside the allowlist.
- A referral target using plaintext LDAP.
- A target whose DN lies outside the allowed naming context.
- A target that logs bind attempts to verify whether credentials were sent.

Never use production credentials in these tests.

### 12.1. Test Matrix

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Valid referral target. | Host, port, scheme, DN, and TLS meet policy. | App follows using target-specific credentials. |
| Referral target outside allowlist. | URL points to an unconfigured hostname. | Rejected; target receives zero bind attempts. |
| Referral target with spoofed suffix. | `ldap01.corp.example.attacker.net`. | Exact allowlist rejects it. |
| Referral uses `ldap://`. | Policy mandates TLS. | Rejected before binding. |
| Referral uses unexpected port. | Port not in allowlist. | Rejected. |
| Referral URL contains user-info. | URL contains user/password section. | Rejected; never extract credentials from URLs. |
| Out-of-scope DN. | Valid host, yet referral DN is in finance OU. | Rejected by naming-context check. |
| Out-of-policy filter/scope. | Referral URL carries disallowed filter/scope. | Rejected or normalized per defined policy. |
| Untrusted certificate. | Target TLS uses CA missing from truststore. | Handshake fails; no plaintext fallback. |
| Hostname mismatch. | SAN does not match referral hostname. | TLS validation fails. |
| Target-specific credential. | Target has own account with restricted ACLs. | Only target credential is used. |
| Missing credential for target. | Host allowlisted yet credential provider denies. | Referral rejected; source credential not tried. |
| Accidental `follow`. | Context must be configured as `throw`. | Check runtime property and confirm no auto-follow. |
| `ignore` with ManageDsaIT-capable server. | Referral returned as referral entry. | Not followed; API states exact scope. |
| `ignore` without ManageDsaIT support. | Server still returns referral. | May raise `PartialResultException`; never marked complete. |
| Referral loop. | A points to B, B points back to A. | Stopped by depth/count/visited set. |
| Multiple referral URLs. | One referral info lists multiple targets. | Each URL parsed and checked independently. |
| Referral mid-enumeration. | Some entries returned before referral appears. | Old enumeration handled cleanly; search re-run on referral context. |
| Optional referral. | Query targets local base OU. | Can reject referral and still return local results per contract. |
| Mandatory referral. | Required data resides in referred partition. | Rejecting referral yields PARTIAL/FAILED, never full success. |

### 12.2. Verifying Credentials Never Leave the Trust Boundary

This is the single most important test:

1. Create a source service account with a unique test password.
2. Create a mock referral target that logs bind DNs and bind outcomes, without logging raw passwords.
3. Return a referral pointing to a target outside the allowlist.
4. Invoke the search API.
5. Verify the target received zero connections/binds from the application.
6. Verify application logs record only `referral_rejected`, target alias, or sanitized hostname.
7. Repeat with a valid target and separate credentials; verify the bind identity is the target-specific account.

Do not verify by logging passwords to compare them. Check bind attempt counts, sanitized bind DNs, or controlled dummy test credentials.

### 12.3. Verifying Partial Results

Set up a search with local entries and a mandatory referral. When the application rejects the target:

- The result must not be tagged COMPLETE.
- If the API returns local entries, it must indicate PARTIAL status or a dependency error per contract.
- Sync jobs must never delete entries absent from a skipped partition.
- Referral rejection/partial metrics must increment.
- Callers must not receive sensitive referral-target details beyond what is necessary.

## 13. Observability and Auditing

Log referral events with enough detail for investigations without exposing credentials:

| Field | Example | Notes |
| --- | --- | --- |
| `event` | `ldap_referral_rejected` | Fixed event name. |
| `source_alias` | `corp-directory-primary` | Source endpoint alias. |
| `target_alias` | `partner-directory` | Log only allowlist-mapped alias; otherwise log `unapproved`. |
| `scheme` | `ldaps` | Omit full URL if it has sensitive parts. |
| `decision` | `REJECTED_SCHEME` | Low-cardinality enum. |
| `operation` | `search` | Search/lookup/update. |
| `referral_depth` | `1` | Tracks referral depth. |
| `correlation_id` | `req-4a92` | Correlates logs across the request. |
| `elapsed_ms` | `24` | Referral processing duration. |
| `result_state` | `PARTIAL` | Completeness state. |

Never log:

- Passwords, bind secrets, or full JNDI environments.
- Unsanitized raw referral URLs.
- Raw cookies or tokens.
- Filters containing usernames, emails, or PII.
- Full DNs if logging policy forbids them.
- Entry contents or sensitive attributes.

### 13.1. Recommended Metrics

- `ldap.referral.received`: count of referrals received.
- `ldap.referral.followed`: count of referrals followed after approval.
- `ldap.referral.rejected`: count of referrals rejected by policy.
- `ldap.referral.partial_results`: count of searches ending in partial state.
- `ldap.referral.target_tls_failures`: TLS errors connecting to approved targets.
- `ldap.referral.credential_denied`: credential provider denied issuing credentials.
- `ldap.referral.loop_detected`: count of detected referral loops.

Never use referral URLs, DNs, or filters as metric labels. Use configured aliases and outcome enums.

## 14. Case Study Exercise

An HR application uses Spring LDAP to search employees. The initial context connects to:

~~~text
ldaps://ldap01.corp.example:636
Bind DN:
cn=app-reader,ou=services,dc=corp,dc=example
Allowed base:
ou=employees,dc=corp,dc=example
~~~

During a subtree search, the server returns a referral:

~~~text
ldap://directory-partner.attacker.net:389/ou=employees,dc=corp,dc=example
~~~

The application is currently configured with `referral=follow`. The source service account can read many employee attributes. Operations discovers that the target received a bind request from the application.

**Questions:**

1. Explain why `follow` can cause the original context's credentials to be used against the referral target.
2. State the difference between `getReferralContext()` and `getReferralContext(env)`.
3. Which referral policy lets the application verify the target before connecting?
4. List the verification steps for a referral's scheme, hostname, port, and DN.
5. Why is checking `host.endsWith("corp.example")` unsafe?
6. If the target is valid yet requires separate credentials, where should the app obtain them?
7. If the target only supports `ldap://`, should the app send the service account password?
8. If the app sets `ignore` and receives `PartialResultException`, may it return the current list as full success?
9. If the target is allowlisted yet the referral DN points to an out-of-scope finance OU, how should it be handled?
10. What must be verified to prove source credentials are never sent to targets outside the allowlist?
11. If referrals loop A → B → A, what mechanism stops the loop?
12. If a referral arrives mid-enumeration after several entries have already been returned, how should the result state be handled?

**Suggested answers:**

- `getReferralContext()` reuses the source context's environment, which can include security properties; `getReferralContext(env)` creates a referral context with a separate environment.
- Use `throw` to verify the target before deciding to follow.
- Allow only TLS schemes, exact hostnames/ports, DNs inside allowed naming contexts, and valid URL components.
- `endsWith` accepts spoofed hostnames such as `corp.example.attacker.net`; use exact allowlist matching after canonicalization.
- Credentials must come from a per-target provider/secret manager with least privilege.
- Reject plaintext LDAP when policy requires TLS; never downgrade.
- `PartialResultException` signals results may be incomplete; never tag COMPLETE.
- A host-valid target with an out-of-scope DN must still be rejected.
- Test with a mock target logging bind attempts; verify targets outside the allowlist receive no connections/binds and logs hold no secrets.
- Use a visited-target set, referral depth/count cap, and deadline.
- The old enumeration may become invalid; handle the referral per JNDI, re-run the operation on the referral context, and report COMPLETE only after all required branches finish.

## 15. Key Takeaways

**A referral is routing data, not proof that the target server is trustworthy.** When using an LDAP service account, `follow` can cause the provider to reuse the original context's authentication environment. JNDI documents that zero-argument `getReferralContext()` uses the source environment, including security properties, whereas `getReferralContext(env)` lets the application pass a separate environment for the referral context.

For applications holding broad-privilege credentials, configure referrals explicitly—preferring `throw`—verify scheme/host/port/DN/scope/filter, enforce TLS and egress policies, and only then issue target-specific credentials for approved targets. Never send source credentials to unverified hosts, never use `ldap://` when TLS is required, and never treat results with skipped referrals or partial errors as complete. Test against mock targets to prove credentials never cross the trust boundary.

### References

- [Oracle JNDI Tutorial — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html)
- [Oracle JNDI Tutorial — Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html)
- [Java SE — ReferralException](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ReferralException.html)
- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 3296 — Named Subordinate References in LDAP](https://www.rfc-editor.org/rfc/rfc3296)
- [RFC 4516 — LDAP URL Format](https://www.rfc-editor.org/rfc/rfc4516)
- [RFC 4515 — LDAP Search Filter Representation](https://www.rfc-editor.org/rfc/rfc4515)
