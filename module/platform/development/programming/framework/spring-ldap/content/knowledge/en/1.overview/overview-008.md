# Learning Roadmap from DNs and Filters to Operating a Directory System

## Roadmap Objectives

To work effectively with **SPRING_LDAP**, learners need to understand both sides of a request: **how directory data is organized and queried** and **how a Spring application connects, authenticates, updates, handles errors, tests, and operates that connection**.

This roadmap moves from **DN, schema, and LDAP filter** fundamentals to entry operations using **`LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM)**, before expanding into **`ContextSource`, authentication, TLS, pooling, error handling, and safe operations**.

After completing it, you will be able to:

1. Read a **Directory Information Tree (DIT)** and accurately identify an entry's DN, RDN, base DN, and search scope.
2. Write and verify LDAP filters, using appropriate schemas and attributes for queries.
3. Configure Spring LDAP, read entries, and manage entries in a controlled manner.
4. Distinguish bind authentication, directory access permissions, and application authorization.
5. Connect over TLS, evaluate pooling, handle timeouts and connection errors, and apply query limits.
6. Set up sufficient tests to verify business operations and risks when accessing a directory server.

This is a **hands-on roadmap with verification checkpoints**, not a list of APIs to memorize. Each stage builds on the previous stage's outcomes. If you cannot yet explain why a query returns one entry and not another, do not jump ahead to connection tuning or production-scale error handling.

## 1. Learning Map

```mermaid
flowchart TD
    A["Stage 1: DIT, entry, DN/RDN, schema"] --> B["Stage 2: Base DN, scope, filter, search"]
    B --> C["Stage 3: ContextSource and querying with Spring LDAP"]
    C --> D["Stage 4: Add, modify, move, and delete entries"]
    D --> E["Stage 5: Authentication, authorization, and TLS"]
    E --> F["Stage 6: Pooling, limits, and error handling"]
    F --> G["Stage 7: Testing and operations"]
```

| Stage | Core Question | Hands-On Artifact | Criteria to Proceed |
| --- | --- | --- | --- |
| **1. Data Model** | Where does an entry live and which attributes may it carry? | DIT diagram, sample LDIF file | Accurately read DNs, RDNs, schemas, and entry relationships |
| **2. Searching** | How do you find the right entry without unnecessary scanning? | Set of base/scope/filter queries | Explain results and handle not-found cases cleanly |
| **3. Spring Connection** | How does Spring obtain an LDAP context and map results? | Application with user lookup capability | Query via `LdapTemplate`; understand where `LdapClient` and ODM fit |
| **4. Entry Operations** | What effects do creating, updating, renaming DNs, and deleting have? | CRUD operations in a test environment | Re-read state, handle schema errors and conflicts |
| **5. Identity and Security** | Who can bind, read, or modify? Is the transport channel secure? | TLS config, least-privilege account, auth checks | No leaked credentials; clear separation of authentication/authorization |
| **6. Resilience and Performance** | How does the system react when the server is slow or fails? | Timeout config, limits, and error-handling policy | Classify errors and avoid unconditional retries on risky writes |
| **7. Testing and Operations** | How do you know the system is correct and stays safe in deployment? | Test suite, operational checklist, runbook | Verify success paths, failure cases, and incident scenarios |

There is no mandatory week count per stage. You can move quickly through Stages 1–3 if you already know LDAP, but do not skip the exit criteria: knowing syntax is different from being able to analyze data and investigate failures against a real directory server.

## 2. Thread-Through Exercise: An Organization's Directory

Use a **dedicated learning directory server**, such as a test environment running OpenLDAP or a sandbox directory service where you are authorized to make changes. Never practice adding, renaming, or deleting entries on a directory server serving real users.

Assume the organization has this naming tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   └── uid=minh
├── ou=Groups
│   └── cn=Developers
└── ou=Services
    └── cn=svc-reader
```

The `People` branch stores user entries, `Groups` contains groups, and `Services` contains service identities. This is **an illustrative design convention**: LDAP does not require every directory to have these three branches; actual structure, schemas, and administrative permissions depend on each product/environment.

Sample entries can be expressed in LDIF as follows (assuming parent entries already exist and the server schema supports them):

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
mail: minh@example.org

dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=minh,ou=People,dc=example,dc=org
```

Throughout the roadmap, the sample application has three tasks: **look up users by `uid`**, **read groups containing that member**, and **manage selected attributes of a test user**. Authentication and authorization are layered on after read/write operations are clear.

To evaluate yourself, record the queries you ran, sample data, actual outputs, errors encountered, and fixes; reproducible notes are far more valuable than memorizing scattered commands.

## 3. Stage 1 — Reading the LDAP Tree, DNs, and Schemas

### Concepts to Master

LDAP (*Lightweight Directory Access Protocol*) provides a standard way for clients to access a directory service. A directory server manages **entries**, each with **attributes** and a **DN** (*Distinguished Name*). Entries are placed in the **DIT**, the Directory Information Tree.

Consider the DN:

```text
uid=lan,ou=People,dc=example,dc=org
```

- `uid=lan` is the **RDN** (*Relative Distinguished Name*) of entry `lan`.
- `ou=People` is the RDN of the parent entry.
- `dc=example,dc=org` is the namespace suffix in this example.
- The entire string is the DN. Components are written from the specific entry toward its ancestor entries.

**A DN identifies an entry's location, not just a user ID.** If `uid=lan` is moved to another branch, its DN changes. Systems linking accounts should rely on a suitable stable identifier rather than treating a DN as an immutable business key.

A **schema** defines attribute types, object classes, syntax, and constraints. For example, an `inetOrgPerson` entry describes a person, carrying attribute requirements such as `cn` and `sn` from inherited object classes. `groupOfNames` is one way to represent groups with a `member` attribute referencing DNs. Not every product uses the same group model; for instance, Active Directory has its own schema and conventions.

**Exercise 1 — Analyzing the DIT**

1. Write out the full DNs of both people, the Developers group, and the service account in the example tree.
2. For `uid=lan,ou=People,dc=example,dc=org`, identify the RDN, the parent's DN, and the root branch's DN.
3. Determine whether the Developers group lies on Lan's parent path. Explain why `member` can still reference Lan.
4. Describe the consequences of moving `uid=lan` to `ou=Alumni`: which DN changes, and which references must be checked?

**Checkpoint:** You can redraw the DIT, identify DNs/RDNs, and explain why renaming or relocating an entry must be evaluated alongside references. You also know to inspect the schema before adding a new attribute.

## 4. Stage 2 — From Base DN to Filters and Searching

Effective LDAP queries begin by **choosing the right place to search**:

| Component | Meaning | Example |
| --- | --- | --- |
| **Base DN** | Starting point of the search | `ou=People,dc=example,dc=org` |
| **Search scope** | Tree levels examined | `BASE`, `ONELEVEL`, `SUBTREE` |
| **Filter** | Condition for entries to return | `(&(objectClass=inetOrgPerson)(uid=lan))` |
| **Attributes** | Attributes to retrieve | `cn`, `mail` |
| **Limits** | Size/time limits, client- or server-side | Prevent overly broad queries |

With base DN `ou=People,dc=example,dc=org`:

- `BASE`: examines only the `ou=People` entry itself.
- `ONELEVEL`: examines immediate child entries, such as `uid=lan` and `uid=minh`.
- `SUBTREE`: examines the base entry and all descendants.

Filters you should be able to read immediately:

```text
(uid=lan)
(mail=*)
(&(objectClass=inetOrgPerson)(uid=lan))
(|(uid=lan)(uid=minh))
(!(uid=lan))
```

Here `&` is AND, `|` is OR, and `!` is NOT; `(mail=*)` checks attribute presence. Filters are constructed using LDAP syntax, **not SQL expressions**.

**Exercise 2 — Finding the Same Entry Multiple Ways**

If the server supports LDAPS and has a trusted certificate configured, you can try the command (replacing hostname and service DN with your learning environment's values):

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" \
  -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  cn mail
```

Try replacing the filter with `(uid=minh)` and `(uid=unknown)`. Then change the scope or base DN and compare. Change only one factor at a time so you understand the cause of each result.

For each attempt, record:

| Case | Expected Result | What to Explain |
| --- | --- | --- |
| Base at People, scope SUBTREE, `uid=lan` | Returns Lan's entry if it exists and account has read permission | Why it was found |
| Base at Groups, scope SUBTREE, `uid=lan` | Does not return Lan's entry | Base DN excludes the People branch |
| Base at People, scope BASE, `uid=lan` | Does not return Lan's entry | Scope examines only the People entry |
| Base at People, scope SUBTREE, `uid=unknown` | Empty list | No matching entry differs from a connection error |
| Base at People, filter `(mail=*)` | Readable entries having `mail` and matching the condition | Presence filter does not check specific values |

**Note on injection:** DNs and filters are two different escaping contexts. DN string representation rules live in RFC 4514; filters live in RFC 4515. Never concatenate raw user input directly into `(uid=...)` or DNs. When moving to the Spring stage, use query builders and DN builders.

**Checkpoint:** You can predict a filter's output, explain the differences between the three scopes, and write queries scoped to the right branch instead of always searching from the root.

## 5. Stage 3 — Connecting Spring LDAP and Reading Data

Once searches work with an LDAP CLI tool, translate the same query into a Java application. **Spring LDAP** handles LDAP context lifecycle, common operations, and result mapping; it does not replace the LDAP server.

Query flow diagram:

```mermaid
flowchart LR
    A["Application Service"] --> B["LdapTemplate / LdapClient / ODM"]
    B --> C["ContextSource"]
    C -->|"LDAP over TLS"| D["Directory server"]
    D --> E["DIT: People, Groups"]
```

### Components to Learn in Order

1. **`ContextSource`**: configures server URLs, base DN, service identity, and connection options; supplies contexts for LDAP operations.
2. **`LdapTemplate`**: template-style API for search, lookup, entry bind, modify, unbind, and rename.
3. **`LdapClient`**: fluent API for queries/operations in Spring LDAP versions that support it; verify documentation for your exact library version.
4. **LDAP ODM**: maps entries and attributes to Java objects when mapping improves code structure. Understand schemas, DNs, and mapping definitions before applying it.

With Spring Boot having the Spring LDAP dependency and corresponding auto-configuration, example declaration (values are illustrative):

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

Depending on the Spring Boot/Spring LDAP version, a project may use the starter or declare `LdapContextSource` and `LdapTemplate` beans explicitly. The configuration above does not automatically handle truststores, timeouts, or access policies; those must be configured and tested for the target environment.

Example looking up display names, assuming the service has `LdapTemplate` injected:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;

class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    java.util.List<String> findDisplayNames(String uid) {
        return ldapTemplate.search(
            query().base("ou=People")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (Attributes attrs) -> (String) attrs.get("cn").get()
        );
    }
}
```

`base("ou=People")` is a DN **relative** to `spring.ldap.base` in the example. The returned data is profile information, **not proof that the user is authenticated**. In production code, handle missing attributes, empty/multi-entry results, query limits, and exceptions rather than assuming `cn` is always present and readable.

**Exercise 3 — Replacing the CLI Tool with the Application**

- Run the same `uid=lan` query via `ldapsearch` and Spring LDAP, and compare the returned DNs/attributes.
- Write a lookup function for a nonexistent `uid`; return an empty result or appropriate business status rather than reporting a wrong-password error.
- Build a query requesting only the attributes needed for display and test inputs with special characters to verify how the builder escapes filters.
- Configure the base DN in one consistent place; document clearly in the service which DNs are relative and which are absolute.

**Checkpoint:** The application queries entries via `ContextSource` and `LdapTemplate`, and you know when to use the fluent API or ODM without obscuring how LDAP actually works.

## 6. Stage 4 — Creating, Modifying, Renaming, and Deleting Entries

LDAP supports update operations, but they must obey the schema, tree structure, access permissions, and server constraints. **Do not lump every change into a generic "save object" operation** without understanding the consequences.

| Need | LDAP Operation | What to Verify |
| --- | --- | --- |
| Create a new user | Add entry / bind entry in template API | DN does not exist yet, parent entry exists, required attributes present |
| Change email | Modify attributes | Permission to edit `mail`, valid syntax and cardinality |
| Move entry to another branch | Modify DN / rename | Target parent entry, new name, references, and permissions |
| Delete a test user | Delete / unbind entry in template API | Exact target DN, delete permission, related references |
| Read back after write | Search/lookup | Final stored state matches expectations |

In Spring LDAP, the **`bind` method for adding an entry** shares its name with the **LDAP Bind operation used to authenticate a connection**. Read the API context carefully: "bind entry" does not mean "verify user password".

**Exercise 4 — Lifecycle of a Test Entry**

1. Create `uid=trainee01,ou=People,dc=example,dc=org` with the required schema and attributes.
2. Search for the entry again and verify its DN, `cn`, `sn`, and `mail`.
3. Update only `mail`; verify that the other attributes remain intact.
4. Try creating the same DN a second time and observe the duplicate-entry error.
5. If the environment allows, rename the RDN from `uid=trainee01` to `uid=trainee02`, then search using both the old and new DNs.
6. Finally, delete the test entry and confirm that searching returns no results.

When changing a DN, inspect group entries that reference the old DN. Directory servers vary in how they handle reference updates; **do not assume `member` values always update automatically**.

Run create/modify/delete exercises only with test data, test accounts, and administrative rights dedicated to the learning environment. Every error case should surface enough detail for diagnosis without logging passwords or secret data.

**Checkpoint:** You can create and modify a valid entry, anticipate errors from DN/schema/permission violations, and understand how renames affect references.

## 7. Stage 5 — Authentication, Authorization, and TLS Connections

An application using LDAP must separate three concerns:

| Concern | Question | Example |
| --- | --- | --- |
| **Authentication** | Has the login identity been verified? | Binding with DN and valid credentials |
| **LDAP access control** | Which entries may that LDAP identity read/modify? | Service account with read-only access to `ou=People` |
| **Application authorization** | Which features may the logged-in user access? | Only administrators may update profile attributes |

Finding `uid=lan` does not confirm that the person entering `lan` knows the password. Similarly, an LDAP server allowing reads of group attributes does not mean every group member is automatically authorized for application admin features.

### Authentication Flow to Understand

1. The application receives the user's identity.
2. If the design needs to look up the DN from username, use a service identity with appropriate search permissions.
3. Verify credentials using a mechanism supported by the directory server (such as LDAP Bind), or integrate with the organization's SSO if that is the chosen architecture.
4. Determine application permissions according to the application's own policy; if using LDAP groups, verify the schema and membership lookup mechanism.

Handle nonexistent usernames, multiple matching entries, disabled accounts per system rules, bind failures, and network errors. Responses to end users must not leak details that enable account enumeration.

### Securing the LDAP Channel

Two common TLS approaches:

- **LDAPS**: establishes TLS immediately from the start, typically on port `636`.
- **StartTLS**: begins as a plain LDAP connection and upgrades to TLS before transmitting sensitive credentials; typically on port `389`.

Always verify the trust chain and hostname per TLS configuration. Never disable certificate verification just to "fix a connection error". When using StartTLS, ensure TLS negotiation succeeds **before** any password bind operation; verify library/client StartTLS support and context handling for your exact version.

**Exercise 5 — Permission and Authentication Matrix**

Set up at least two learning identities: one read-only account and one account allowed to update within the test branch. Record expected outcomes:

| Scenario | Expectation |
| --- | --- |
| Bind with valid credentials, valid TLS connection | Authenticates according to server policy |
| Invalid credentials | Authentication fails; do not report as "entry does not exist" |
| Read-only account executes allowed search | Returns results |
| Read-only account attempts to modify entry | Rejected per configured ACLs |
| TLS does not trust server certificate | Connection is rejected |
| Account has LDAP rights but lacks application role | Application feature still denies access |

**Checkpoint:** You can explain every row of the matrix above and verify a secure transport channel, rather than merely seeing a single login succeed.

## 8. Stage 6 — Pooling, Timeouts, Efficient Search, and Error Handling

An LDAP feature that works on a developer workstation may not remain stable under higher load or when the directory server experiences issues.

### 8.1. Query Performance

Prioritize narrowing the **base DN**, choosing an appropriate **scope**, fetching only needed attributes, and applying size/time limits. Check server-managed *indexes* for frequently queried attributes like `uid` or `mail`; index configuration varies by directory server product.

When result sets are large, look into **paged results** if supported by server and client. Paging does not replace setting permission boundaries and search scope limits. Never assume every `SUBTREE` query from the root has the same cost.

### 8.2. Connections and Pooling

`ContextSource` supplies contexts for operations. **Connection/context pooling** can reduce connection-creation overhead in high-query environments, but you must verify:

- How contexts are borrowed and returned to the pool; cleanup/eviction behavior when the server drops a connection.
- Bind identity of pooled contexts: never mistakenly reuse a context holding one user's privileges for a different user.
- Interaction with TLS, especially StartTLS; do not turn on generic pooling blindly.
- Pool limits, wait timeouts, dead-connection detection, and behavior when an LDAP node is unavailable.

Enable only pooling mechanisms explicitly supported by your library and connection type, backed by load-test measurements. An oversized pool can increase open connections and overload the directory server.

### 8.3. Classifying Errors to Choose the Right Response

| Error Category | Example | Response to Consider |
| --- | --- | --- |
| No search results | Search returns an empty list | Return business "not found"; do not assume a network error |
| Entry/DN does not exist | LDAP `noSuchObject` (code 32) | Inspect DN/base and the operation being performed |
| Invalid credentials | `invalidCredentials` (code 49) | Reject authentication; do not automatically retry with the same credentials |
| Insufficient permissions | `insufficientAccessRights` (code 50) | Check ACLs and bind identity; never self-escalate privileges |
| Schema/constraint violation | `constraintViolation` (code 19) or related codes | Fix input/schema; avoid infinite retries |
| Entry already exists | `entryAlreadyExists` (code 68) | Check duplicate-creation conditions and handle conflicts |
| Size/time limit reached | `sizeLimitExceeded`, `timeLimitExceeded` | Narrow query or apply appropriate paging |
| Network, TLS, or timeout error | No reliable LDAP outcome received | Record root cause and uncertain state of the operation |

Spring LDAP provides Spring exception hierarchies wrapping LDAP access failures, though exact mapping depends on result codes, JNDI exception types, and library version. In the application, translate errors into sensible business semantics and log safe diagnostic context (operation name, error type, timestamp, correlation ID).

**Be careful with write retries:** If the connection drops after sending a write request but before receiving the response, you cannot assume the server did not apply the change. Before retrying create, modify, or delete operations, define rules to inspect current state or implement idempotency guards; never retry unconditionally.

**Exercise 6 — Deliberate Fault Injection**

1. Disconnect the test server and run a search with a reasonable timeout.
2. Run a search broader than the test dataset with a result limit enabled and record its behavior.
3. Use a read-only account to attempt a modification and compare it with an invalid-credentials failure.
4. Inspect log entries: confirm there is enough context to troubleshoot without containing passwords, tokens, or sensitive data.
5. If pooling is enabled, measure at least connection counts, query latency, and behavior when connections drop; compare before/after under the same workload.

**Checkpoint:** You can explain the difference between empty results, authentication errors, permission errors, schema errors, and operational failures, and you know how to avoid dangerous retries.

## 9. Stage 7 — Testing and Safely Operating a Directory System

Turn the exercises into a small, verifiable service. At a minimum, test **success**, **invalid input**, **insufficient permissions**, **connection loss**, **mutated data**, and **TLS**.

### 9.1. Recommended Test Layers

| Test Layer | Scope | Why It Is Needed |
| --- | --- | --- |
| **Unit tests** | Result-handling logic, branch selection, error translation, input validation | Fast, no server dependency |
| **Integration tests** | `ContextSource`, search/filter, add/modify/delete, ODM mapping if used | Proves APIs interact properly with a test directory server |
| **Security tests** | Read/write permissions, failed binds, special-character filters, certificate validation | Catches security flaws that happy paths miss |
| **Resilience tests** | Server disconnects, timeouts, oversized results, stale/broken pooled connections | Verifies behavior when operating conditions degrade |

You can seed an LDAP server with LDIF fixtures in test environments. Mocks or embedded servers are useful for baseline cases, yet they do not fully replace testing against the target server: AD DS, OpenLDAP, and other servers can differ in schemas, ACLs, extension support, and connection policies.

Example minimal test cases for `findUserByUid`:

```text
Given: uid=lan exists under ou=People
When : searching uid=lan
Then : returns the exact entry and permitted readable attributes

Given: uid=unknown does not exist
When : searching uid=unknown
Then : returns empty / appropriate not-found result

Given: uid contains LDAP filter special characters
When : searching via query builder
Then : input is not turned into an unintended expanded filter

Given: service account lacks permission to modify entries
When : requesting an email update
Then : rejected with permission error; data remains unchanged

Given: untrusted LDAP server certificate
When : establishing a secure connection
Then : TLS handshake fails and credentials are never sent over an insecure channel
```

### 9.2. Essential Operational Documentation

A minimal operations runbook should document:

- Directory server addresses and TLS mode, certificate trust mechanism, expiration dates, and renewal procedures.
- Base DN, user/group branches, schema, and mapping rules from LDAP to application data.
- Service identities, permission scopes, secret storage location, and credential rotation procedures (never record secret values in docs).
- Timeouts, query limits, pooling policy, retry conditions, and failure-detection criteria.
- Observability metrics: success/failure rates, search latency, TLS errors, timeouts, permission denials, and connection usage.
- Incident response procedures when the server is unreachable, overloaded, or recent updates are not yet visible as expected.

In multi-server directory deployments, verify replication consistency and lag based on the product in use; do not assume every node reflects writes instantaneously.

**Exercise 7 — Final End-to-End Acceptance Run**

Execute the full journey: TLS connection → bind with an authorized account → search `uid=lan` → read the Developers group → add a test entry → modify an attribute → read to verify → delete the test entry → confirm removal → test permission-denied and timeout failures.

Save redacted logs, test results, and reproduction steps. For write operations, always verify on the test directory server that the data reached the expected final state.

**Checkpoint:** Someone else can follow your guide to run tests, diagnose failures, and know when to escalate to the directory server administrator.

## 10. Common Pitfalls When Learning Spring LDAP

1. **Confusing `uid` with DN.** `uid` is only a chosen attribute/RDN; the DN also encodes position in the DIT.
2. **Thinking finding an account means authenticated.** Search is lookup only; authentication requires a separate credential-verification step.
3. **Treating filters as arbitrary concatenatable strings.** Filters and DNs have distinct escaping rules; use context-appropriate builders/escaping.
4. **Assuming every LDAP server uses the same group schema.** Object classes, membership representation, and ACLs differ across products.
5. **Using one high-privilege account for all tasks.** Read, update, and administrative privileges should be separated by need.
6. **Enabling TLS while skipping certificate checks.** TLS only protects traffic when certificates, trust chains, and hostnames are verified properly.
7. **Treating pooling as a default optimization.** Pooling must match contexts, bind identities, TLS mode, and workload characteristics.
8. **Retrying on every exception.** Constraint errors, permission denials, or ambiguous write outcomes require distinct handling.
9. **Testing only the happy path.** Test missing data, empty results, wrong credentials, permission errors, timeouts, and TLS failures.

## 11. Self-Assessment Checklist Before Moving to Production Systems

Check each item off only when you can **perform it yourself and explain the outcome**, not merely re-run a sample command.

| Capability | Self-Check Evidence |
| --- | --- |
| Reading directory data | Correctly identify DN/RDN, parent entry, and user/group branches |
| Controlled searching | Write base/scope/filter queries and explain the returned set |
| Input safety | Never concatenate unvalidated input into filter/DN strings |
| Spring LDAP connection | Retrieve entries via `ContextSource` and `LdapTemplate` |
| API selection | Explain when to use `LdapClient` or ODM |
| Entry manipulation | Create, modify, rename DN, and delete on test data, then re-verify |
| Identity and authorization | Distinguish bind, LDAP ACLs, and application permissions |
| Transport security | Verify LDAPS or StartTLS with certificate validation |
| Performance and stability | Configure timeouts, result limits, and a pooling strategy |
| Error handling | Distinguish not found, invalid credentials, insufficient permissions, schema, and network errors |
| Testing | Include integration, security, and failure-mode tests |
| Operations | Maintain a runbook, appropriate logs/metrics, and incident procedures |

If any row is missing, revisit the corresponding stage. In particular, if you cannot yet distinguish authentication failures from access-permission failures, adding more frameworks or abstraction layers will not make the system more reliable.

## 12. Capstone Exercise

**Assignment:** Build an internal directory service using Spring LDAP against test data. The service must look up users by `uid`, list their corresponding group information, and allow updating `mail` only for authorized accounts.

**Completion requirements:**

1. Describe the DIT, schema, and DNs used in the exercise.
2. Write the user search filter and group search filter; explain the chosen base DN and scope.
3. Configure `ContextSource` with connection settings loaded securely, using TLS.
4. Implement queries via `LdapTemplate`; optionally experiment with `LdapClient` or ODM if supported by your library/mapping.
5. Verify read operations, updates, and both not-found and insufficient-permission scenarios.
6. Configure timeouts, query limits, and consider pooling only with empirical justification.
7. Write integration tests and a short troubleshooting guide.

**Acceptance criteria:** A polished UI or large set of HTTP endpoints is not required. Work is evaluated on DN/filter correctness, actual impact on entries, authorization separation, TLS enforcement, error handling, and reproducibility. All directory-modifying operations must run inside an authorized test environment.

## Primary References

- **RFC 4510** — LDAP Technical Specification Road Map.
- **RFC 4511** — LDAP protocol, operations, and result codes.
- **RFC 4512** — Directory Information Models.
- **RFC 4514** — String Representation of Distinguished Names.
- **RFC 4515** — String Representation of LDAP Search Filters.
- **RFC 2849** — The LDIF format.
- **Spring LDAP Reference Documentation** — Context configuration, `LdapTemplate`, `LdapClient`, ODM, transactions, and testing per version.
- **Spring Boot Reference Documentation** — LDAP configuration properties and auto-configuration features for the Spring Boot version in use.

The roadmap is complete when you can not only invoke LDAP APIs, but also explain **which branch data is retrieved from, under which permissions, over what protected connection, and how the system responds when queries or updates fail**.
