# Specifying LDAP Server Capabilities in the Spring LDAP Integration Contract

An application using Spring LDAP may work smoothly against one LDAP server, yet fail when changing environments, switching directory providers, or running behind a load balancer: pagination is unsupported, the `entryUUID` attribute does not exist, searches lack read permissions, or StartTLS fails. These failures often surface late because the application **implicitly assumes** every LDAP server supports the same feature set.

In application design, **LDAP server capabilities** (features offered by the server) must be captured in the **integration contract**: a versioned specification defining what the application requires, which server provides it, where verification evidence lives, and how the application behaves when conditions change. This contract complements `ContextSource` configuration, `LdapTemplate`/`LdapClient` queries, and ODM mapping rules.

This lesson focuses on contract design, how to discover and verify capabilities, and practical deployment scenarios. No single LDAP command is guaranteed to auto-discover every server limit or permission.

## 1. Why Must Capabilities Be Written Into a Contract?

Suppose an HR application needs to look up users by `uid`, read `cn`/`mail`, and export a list of thousands of entries using pagination. In a test environment, the directory supports Simple Paged Results Control, so the app works normally. On a new cluster, one endpoint does not advertise this control; the application still tries to paginate, then returns incomplete results or fails.

Instead of encoding the assumption "every LDAP server supports pagination" into code, the contract must answer:

- **Which features does the application require?** LDAPv3, authenticated TLS transport, naming contexts, schema, subtree search, pagination, data limits...
- **Are those features advertised by the server?** Root DSE contains `supportedControl`, `supportedExtension`, and related attributes.
- **Have those features been verified using the application's service account?** Attribute read permissions, paging cookie handling, matching rule behavior, size limits...
- **What happens if a feature is missing?** Fail startup, reject the endpoint, fall back to a verified alternative, or disable an optional feature.
- **Until when is this record valid?** Include endpoint, environment, bind role, verification timestamp, and re-evaluation policy.

A capability can be "technically supported" yet "disallowed for the current account." For example, a server advertising a control does not mean ACLs permit reading the needed data, or that a proxy forwards the entire control.

## 2. Classifying Capabilities Before Testing

| Category | Contract Questions | Primary Evidence Source |
|---|---|---|
| **Connection & authentication** | LDAPv3 used? LDAPS or StartTLS? Which SASL mechanism? Which bind identity? | Root DSE, TLS handshake, bind test with real permissions. |
| **Directory tree** | Which naming contexts? Where is the user search base DN? Are there referrals? | `namingContexts`, base search operations, branch-level data/tests. |
| **Schema** | Do `objectClass`, attributes, and matching rules match expectations? | `subschemaSubentry`, server schema, test entries. |
| **Search** | How do scope, filters, aliases/referrals, and entry visibility behave? | Integration tests with `LdapTemplate` and the same bind role. |
| **LDAP controls** | Are Paged Results, server-side sorting, or specialized controls available? | `supportedControl` plus behavioral tests. |
| **Extended operations** | Are StartTLS or Password Modify supported? | `supportedExtension` plus valid tests with appropriate permissions and transport. |
| **Limits & operations** | Page size limits, entry limits, timeouts, rate limits, concurrent connections? | Server config/policy docs, controlled load testing, production observability. |
| **Vendor-specific features** | Do specific attributes and sync mechanisms exist? | Vendor docs, Root DSE if available, tests on the exact version/endpoint. |

Distinguish **LDAP protocol features** from **deployment characteristics of a specific directory**. For example, `uid`, `inetOrgPerson`, or group membership styles can be modeled differently across OpenLDAP, Active Directory, and other servers. Base the contract on the active schema, rather than inferring it solely from a vendor's brand name.

## 3. Root DSE: Starting Point for Discovering Capabilities

**Root DSE** (Root Directory Server-Specific Entry) is the special entry at the empty DN (`""`). An LDAP client can search with an **empty base DN** and **base/object scope** to read attributes published by the server. Useful attributes typically include:

| Root DSE Attribute | Meaning | Inference Limits |
|---|---|---|
| `supportedLDAPVersion` | LDAP protocol versions advertised by the server, e.g., `3`. | Does not prove the application configured the protocol or auth properly. |
| `supportedControl` | Control OIDs advertised by the server. | Presence of a control does not guarantee every request/role can use it successfully. |
| `supportedExtension` | Extended operation OIDs advertised by the server. | Advertising StartTLS does not prove TLS handshakes/certificates are valid. |
| `supportedFeatures` | Feature OIDs supported per server specifications. | Some servers publish sparse or empty information. |
| `supportedSASLMechanisms` | SASL mechanisms advertised by the server. | Does not prove the client is configured and able to use that mechanism. |
| `namingContexts` | Naming contexts published by the server. | Not every branch is necessarily accessible by the bind account. |
| `subschemaSubentry` | DN of the subentry holding the schema for further inspection. | May be absent, read-restricted, or vary across deployments. |

### 3.1. Querying Root DSE with `ldapsearch`

Example against a **test** directory using LDAPS:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.test:636 \
  -D "uid=reader,ou=service,dc=example,dc=test" -W \
  -b "" -s base "(objectClass=*)" \
  supportedLDAPVersion namingContexts \
  supportedControl supportedExtension supportedFeatures \
  supportedSASLMechanisms subschemaSubentry
```

- `-b ""` specifies the **empty DN** of Root DSE; `-s base` reads only that entry itself.
- `-W` prompts interactively for the password; never put secrets on the command line or in logs.
- Validate the CA certificate and hostname when using LDAPS. Never disable TLS checks to inspect capabilities.
- Run the query using the identity and endpoint closest to the application's real configuration; testing with an admin account can yield misleading ACL conclusions.
- Root DSE may allow anonymous reads or restrict attributes depending on the server. **Not seeing an attribute does not automatically mean a capability is missing**; the outcome may be *unverified*.

**Spring LDAP-specific warning:** if `LdapContextSource` is configured with `base=dc=example,dc=test`, a regular `LdapTemplate.search("", ...)` call starts from the **configured base**, not Root DSE. To probe Root DSE, use a dedicated context with an empty base (or a properly configured JNDI client) while matching the application's exact endpoint, TLS, and bind role. Never confuse Root DSE's empty DN with an empty relative base string on an already-scoped template.

### 3.2. Common OIDs

An OID is a protocol identifier, not a Spring LDAP method name. When documenting the contract, record the **OID and purpose**, then link it to the consuming code.

| Capability | Common OID | Where to Verify |
|---|---|---|
| Simple Paged Results Control (RFC 2696) | `1.2.840.113556.1.4.319` | `supportedControl` plus multi-page pagination test. |
| Server-side Sort Request Control (RFC 2891) | `1.2.840.113556.1.4.473` | `supportedControl` plus sorting test on multi-entry sets. |
| StartTLS extended operation | `1.3.6.1.4.1.1466.20037` | `supportedExtension` plus real TLS handshake. |
| Password Modify extended operation (RFC 3062) | `1.3.6.1.4.1.4203.1.11.1` | `supportedExtension` plus permission test under dedicated role. |

Do not conclude "LDAPS cannot be used" simply because `supportedExtension` lacks StartTLS. LDAPS and StartTLS are two distinct ways of establishing a TLS channel. Either choice must satisfy encryption, certificate, and hostname verification policies.

Server-side sort controls have their own **response control** and failure-handling rules; seeing the request OID alone is not enough to know the final results were sorted properly. Capabilities like VLV, persistent search, change sync, or ranged retrieval can be vendor-specific: add them to the contract only when the app truly uses them and they are verified on the target server.

## 4. Probing Root DSE in Java Independent of Spring LDAP's Base

A small JNDI probe reads Root DSE without accidentally applying the base configured in `LdapTemplate`. The example below assumes the **LDAPS** URL, TLS policy, and truststore are properly configured outside the snippet, and credentials come from a secret store. The code returns only capability check results and never logs credentials or raw responses.

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

public final class RootDseProbe {
    public record AdvertisedCapabilities(
            boolean ldapV3,
            boolean pagedResults,
            boolean startTls,
            boolean hasNamingContexts) {}

    public AdvertisedCapabilities inspect(
            String ldapsUrl, String bindDn, Object secret)
            throws NamingException {

        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, ldapsUrl);
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL, bindDn);
        env.put(Context.SECURITY_CREDENTIALS, secret);

        DirContext ctx = new InitialDirContext(env);
        try {
            // Empty DN at Root DSE, DO NOT use the relative base
            // already configured on LdapTemplate.
            Attributes root = ctx.getAttributes("", new String[] {
                    "supportedLDAPVersion",
                    "supportedControl",
                    "supportedExtension",
                    "namingContexts"
            });

            return new AdvertisedCapabilities(
                    contains(root, "supportedLDAPVersion", "3"),
                    contains(root, "supportedControl",
                            "1.2.840.113556.1.4.319"),
                    contains(root, "supportedExtension",
                            "1.3.6.1.4.1.1466.20037"),
                    root.get("namingContexts") != null);
        } finally {
            ctx.close();
        }
    }

    private static boolean contains(
            Attributes attrs, String name, String value)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr != null && attr.contains(value);
    }
}
```

This snippet reports what Root DSE **advertises**, not execution permissions or operational limits. A `false` value can also mean the attribute was hidden/omitted; in production contracts, model a separate `UNKNOWN` state instead of automatically treating `false` as "unsupported." If the probe fails to bind or read Root DSE, report a clear error and do not guess capabilities from the vendor name.

In a Spring LDAP application, run this probe in a configuration-verification task or integration test, then perform behavioral checks using `LdapTemplate`/`LdapClient`. Never run an expensive probe on every business request; cache results per endpoint/role and re-verify when changes occur.

## 5. Root DSE Is Not Enough: Verifying Schema and Actual Behavior

### 5.1. Inspecting Schema from `subschemaSubentry`

An application mapping users to `inetOrgPerson` usually needs to verify:

- `objectClasses` includes the classes used in entry search/create operations, along with matching superclasses and MUST/MAY attributes.
- `attributeTypes` includes `uid`, `cn`, `sn`, `mail`, `member`, or app-specific attributes with expected syntax and single-value/multi-value rules.
- `matchingRules` supports the equality, substring, or ordering rules relied upon by filters.
- Operational attributes such as `entryUUID` or `modifyTimestamp` exist and are **readable**; not all directories use the same name or format.
- RDN/DN naming rules and group-membership structures match the real design.

Obtain the `subschemaSubentry` DN from Root DSE or a relevant entry and query that DN, for example:

```bash
# Replace <SUBSCHEMA_DN> with the actual DN returned by the server.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.test:636 \
  -D "uid=reader,ou=service,dc=example,dc=test" -W \
  -b "<SUBSCHEMA_DN>" -s base "(objectClass=*)" \
  objectClasses attributeTypes matchingRules
```

If the schema exposes only partial attributes or access is restricted, record **insufficient evidence** and obtain specifications through authorized administrative channels. Never treat one server's schema as standard across every endpoint.

### 5.2. Proving "Permitted to Use" via Behavioral Tests

Reading OIDs and schemas alone does not answer "can the service account read `mail`?" or "do all pages arrive through the proxy?". Use test entries and the exact application role to test:

| Application Capability Needed | Integration Test | Meaningful PASS Condition |
|---|---|---|
| User lookup | `LdapTemplate.search(...)` with fixed base/filter/scope | Finds the exact entry, nothing outside branch; enough attributes for mapping. |
| Attribute reading | Explicitly request `uid`, `cn`, `mail` | Test entry returns authorized attributes with expected types. |
| Pagination | Create more than one page of entries; traverse all cookies | Zero unexpected skips/duplicates; handles final page and termination cookie. |
| Server-side sorting | Query a multi-entry set and compare against expected order | Results and response control confirm sorting succeeded. |
| TLS | Connect via chosen mode with real CA/hostname | Handshake succeeds; zero plaintext fallback. |
| Referrals | Controlled scenarios with and without referrals | Follow/ignore/throw policy and final result match the contract. |
| Write / password change rights | Test using dedicated roles in a test directory | Only authorized targets succeed; no unintended privilege escalation. |

Note that Simple Paged Results is a **multi-page retrieval** mechanism, not a consistent snapshot of a changing directory. If entries are added, deleted, or modified during a scan, fetching all pages does not guarantee snapshot consistency; if strong consistency is required, design synchronization/versioning and verify specific server support.

Operational limits such as size limits, max page sizes, timeouts, throttling, connection pooling policies, or referral failure behavior are usually **incomplete or absent in Root DSE**. Document real sources from admin configs/docs or controlled tests, and avoid turning a dev measurement into a hardcoded production assumption.

## 6. Designing an Auditable Integration Contract

The contract should be co-owned by the application engineering team and directory administration team. Each capability should specify:

1. **Name and semantics**: what the app uses it for, referencing protocol/OID/schema.
2. **Requirement level**: `required` or `optional`, rationale, and missing behavior.
3. **Evidence status**: server **advertised**, test **verified**, or `UNKNOWN`.
4. **Verification scope**: endpoint/cluster, environment, version, naming context, bind role, and TLS mode.
5. **Limits**: page size, timeouts, size limits, data/scope subsets, ACL conditions.
6. **Owner and timestamp**: who verified, when, which test, and when re-verification is required.

The following YAML is an **illustrative contract for a hypothetical test-environment LDAP server**, not measurements from a real system:

```yaml
contractVersion: 1
integrationId: people-directory
environment: test
endpointId: ldap-test-a
endpoint: ldaps://ldap.example.test:636
bindRole: app-directory-reader           # Does not contain bind DN or secret
namingContext: dc=example,dc=test
checkedAtUtc: "2026-11-27T00:00:00Z"

requirements:
  ldapVersion: "3"
  tls:
    mode: LDAPS
    certificateAndHostnameValidated: true
    required: true
  search:
    baseDn: ou=people,dc=example,dc=test
    scope: SUBTREE
    objectClass: inetOrgPerson
    readableAttributes: [uid, cn, mail]
    verified: true
  paging:
    required: true
    oid: "1.2.840.113556.1.4.319"
    advertised: true
    verified: true
    testedPageSize: 200
    verificationCase: search-paging-multi-page-01
  serverSideSort:
    required: false
    oid: "1.2.840.113556.1.4.473"
    advertised: false
    verified: false
    fallback: bounded-client-sort-only
    fallbackMaximumEntries: 500
  passwordModify:
    required: false
    allowedForThisRole: false

failurePolicy:
  requiredCapabilityMissing: reject-endpoint
  unknownRequiredCapability: reject-endpoint
  optionalCapabilityMissing: use-verified-fallback-only

verification:
  owner: directory-integration-team
  evidence: integration-tests-on-test-directory
  recheckOn:
    - endpoint-change
    - directory-upgrade
    - bind-role-or-acl-change
    - tls-certificate-or-security-policy-change
```

Flags such as `verified: true`, `advertised: true`, and `testedPageSize` are **illustrative values only**. In real projects, values must be derived from traceable verification tests. When uncertain, record `UNKNOWN` and fail appropriately—never fill in `true` just to pass deployment checks.

**Important note:** a client-side sorting fallback is valid only when the full result set fits within the verified bound and the app has retrieved **all** entries before sorting. Never sort individual pages and concatenate them if the API requires stable global ordering. If results exceed the limit, reject the operation or revise the requirement rather than silently returning wrong ordering.

## 7. Using the Contract to Drive Spring LDAP Design

Checks can be divided across three stages:

- **Build/integration tests**: verify filters, schemas, attribute mapping, paging, sorting, and specialized operations against a compatible test directory.
- **Startup or admission checks**: confirm the target server satisfies **required** capabilities and TLS policies; reject endpoints lacking sufficient evidence.
- **Runtime operations**: monitor control failures, timeouts, limits, and schema/ACL drift; trigger contract re-evaluation on drift, server changes, or certificate rotations.

Behavior selection flow:

```mermaid
flowchart TD
    A[App loads integration contract] --> B[Probe Root DSE/schema and safety checks]
    B --> C{All required capabilities verified?}
    C -->|No or UNKNOWN| D[Reject endpoint and report configuration error]
    C -->|Yes| E{Optional capability verified?}
    E -->|Yes| F[Use capability-enabled path]
    E -->|No| G{Tested fallback available?}
    G -->|Yes| H[Use fallback within limits]
    G -->|No| I[Disable optional feature or return clear error]
```

The application can define a capability model independent of specific LDAP APIs:

```java
public record DirectoryCapabilities(
        boolean pagedResultsVerified,
        boolean serverSortVerified,
        boolean ldapsVerified) {}

public final class DirectoryPolicy {
    public static void validateRequired(DirectoryCapabilities caps) {
        if (!caps.ldapsVerified()) {
            throw new IllegalStateException(
                    "Directory endpoint lacks verified TLS transport");
        }
        if (!caps.pagedResultsVerified()) {
            throw new IllegalStateException(
                    "Required LDAP paging is unavailable");
        }
    }
}
```

This is **illustrative admission logic** for an app requiring LDAPS and paging. In production, also model `UNKNOWN`, endpoint, role, limit details, and evidence provenance; booleans suffice only for small examples. The policy layer must never silently elevate privileges, disable TLS verification, or downgrade to plain LDAP to satisfy a request.

When invoking `LdapTemplate` or `LdapClient`, business code may use a chosen control only if policy permits it. For instance, pagination in Spring LDAP can use `PagedResultsDirContextProcessor` with proper configuration; handle cookies across iterations, stop when the server signals completion, and reconcile counts against a fixed data set. That is **behavioral verification**—never treat `supportedControl` alone as sufficient proof.

ODM and mappers must also obey the schema contract. If a server replaces `entryUUID` with a different identifier attribute, intentionally update the mapping/identity strategy; never quietly fall back to `cn` as an ID, as it is usually neither stable nor unique.

## 8. When Multiple LDAP Servers or Load Balancers Are Involved

One logical address may front multiple nodes that differ in version, configuration, or ACLs. Seeing one node advertise paging is not enough to assume every node supports it.

| Scenario | Risk | Contract Requirement |
|---|---|---|
| Multiple nodes behind a load balancer | Node A supports control, node B lacks it | Verify every node serving requests, or ensure routing pins to compatible nodes. |
| Dev differs from production | Different schema, size limits, or read ACLs | Maintain **per-environment** contracts and test results with diff checks. |
| Directory upgrade | Attributes, matching rules, or controls change | Re-run compatibility suite and version the contract. |
| Bind account permissions change | Root DSE still advertises capability, yet search fails | Re-test under the actual role after ACL updates. |
| TLS or CA rotation | LDAP runs, yet client validation fails | Probe handshakes against trust policy; never skip certificate validation. |
| Failover URLs in `ContextSource` | App switches endpoints on subsequent calls | Identify and monitor the actual endpoint, not just the configured hostname. |

For paginated flows, a page cookie may carry server-local state. Switching servers between requests can invalidate the cookie depending on the server implementation. Verify this behavior on your real topology and apply session affinity/routing or controlled restarts; **never assume a cookie works across all nodes**.

## 9. Sign-Off Checklist and Practice Exercise

Before declaring an integration complete, engineering and directory ops should verify:

- [ ] Contract explicitly records endpoint, environment, bind role, and verification timestamp.
- [ ] Distinguishes `advertised`, `verified`, and `UNKNOWN`; never uses Root DSE as sole proof.
- [ ] Naming context/base DN, schema, attributes, and matching rules match the use case.
- [ ] TLS/LDAPS/StartTLS is fully validated; zero plaintext fallback paths exist.
- [ ] Required controls/extended operations have documented OIDs and live tests under the app role.
- [ ] Multi-page pagination, sorting, and result limits are tested with sufficiently large test data.
- [ ] ACLs, referrals, size/time limits, timeouts, and vendor quirks are documented where relevant.
- [ ] Fallbacks apply only to optional capabilities, with bounded limits and matching tests.
- [ ] Re-evaluation processes cover node, environment, version, and config changes.
- [ ] Logs/probes never expose bind secrets, user DNs, raw filters with PII, or sensitive attributes.

**Practice exercise:** there are two test LDAP endpoints—A advertises and passes Simple Paged Results tests, while B does not advertise that OID. The application must export 10,000 users per run and must return the **complete dataset**.

1. Determine whether paging is `required` or `optional`. Given the requirement to export a large complete dataset, the simplest and safest choice is **required**, unless another verified mechanism satisfies completeness and limits.
2. Run a Root DSE probe on A and B; record `advertised`, `verified`, endpoint, role, and timestamp.
3. On A, run multi-page integration tests proving retrieval and cookie handling work. On B, do not automatically assume non-support solely because Root DSE omits the attribute; a specialized probe or server config check may be needed. Until evidence is gathered, record `UNKNOWN` or `UNAVAILABLE` per the observed outcome.
4. Configure the admission check to reject unverified nodes when paging is required. If a load balancer fronts both A and B, fix routing/topology or require upgrading capabilities before rollout.
5. Describe two events requiring rechecks: **service account/ACL change** and **server upgrade**. Explain why Root DSE may remain unchanged even while query behavior changes.

**Self-check question:** why is a server advertising `supportedControl=1.2.840.113556.1.4.319` insufficient for the app to guarantee a complete export? Because an advertised control is only partial evidence; you must also verify bind role permissions, page/size/time limits, multi-call cookie handling, multi-node routing, and how directory mutations during reads are handled.

A solid Spring LDAP integration contract turns implicit assumptions into requirements **with tests, owners, and defined failure behavior**. Start with Root DSE/schema to learn what the server claims to support, verify real behavior under the exact role and topology, and use that evidence to govern `ContextSource` configuration, `LdapTemplate`/`LdapClient` queries, and ODM mappings safely.
