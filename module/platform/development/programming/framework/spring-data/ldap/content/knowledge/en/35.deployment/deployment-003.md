# Service Account Password Rotation and Pool Verification

> **Chapter:** Deployment  
> **Module:** `SPRING_DATA_LDAP` — accessing an LDAP directory from Spring Data LDAP via repositories, `LdapTemplate`, and mapping hierarchical entries to Java entities.

A Spring Data LDAP application typically uses a **service account** (or *bind account*) to connect to the directory, search entries, read attributes, and perform authorized operations. This account's password needs to be **rotated periodically or upon a security incident**. However, updating the secret in a secret management system is not enough to guarantee that every application instance is using the new credentials.

The reason is that an application may have initialized `ContextSource` with the old password, while the **connection pool** still holds `DirContext` instances that bound successfully before the password change. A search running on an old connection can give the false impression that rotation succeeded, while a new connection hits `invalidCredentials`. The reverse also happens: new credentials work, but old pooled contexts are rejected or disconnected by the server, causing intermittent errors.

This lesson guides you through planning password rotation, verifying the service account with a **fresh bind**, handling the pool during configuration switches, safely deploying/rolling back, and monitoring LDAP activity. Examples use Spring Boot, Spring Data LDAP, and Spring LDAP; exact behavior may vary across OpenLDAP, Active Directory, or other directory servers.

## 1. Distinguishing Service Accounts from User Accounts

Suppose an HR application has the following directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=binh
├── ou=groups
│   └── cn=developers
└── ou=services
    ├── uid=app-reader-a
    └── uid=app-reader-b
~~~

The two accounts `app-reader-a` and `app-reader-b` can be prepared to alternate during rotation. This example assumes the organization allows creating two service identities with equivalent permission scopes.

| Identity Type | Purpose | When Are Credentials Used? |
|---|---|---|
| **Service/bind account** | Search or CRUD entries according to application permissions | When `ContextSource` acquires a context for `LdapTemplate`/repositories |
| **End user** | Log into the application via Spring Security LDAP | When authenticating a user via bind or another authentication mechanism |
| **Directory admin account** | Administer schema, ACLs, accounts, or passwords | In controlled operational workflows; never used as the default for applications |

**Rotating a service account password is not the same as changing end-user passwords.** If the application uses Spring Security LDAP bind to authenticate users, checking the service account mainly ensures **the ability to look up DNs and groups**, not that all users can log in. The user LDAP bind flow must be tested separately.

Do not use a directory admin account as the shared credential for all repositories. A service that only looks up users can use a read-only account restricted to the necessary OUs and attributes.

## 2. Why Updating a Secret Does Not Automatically Refresh Connections

In a Spring Boot application, configuration is typically supplied at startup:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Values may come from environment variables, a secret manager, or the deployment platform. `spring.ldap.username` and `spring.ldap.password` are the credentials for the `ContextSource` used by Spring LDAP under that configuration.

Typical path:

~~~mermaid
flowchart TD
    A["Secret manager / deployment config"] --> B["Process environment or config source"]
    B --> C["LdapContextSource holds bind DN and credentials"]
    C --> D["Pool (if configured)"]
    D --> E["Bound DirContext / new connection"]
    E --> F["LdapTemplate and LdapRepository"]
    F --> G["Directory server checks permissions and processes queries"]
~~~

States to distinguish:

- **Secret changed in the secret manager:** the external source outside the application has the new value.
- **Process received the new secret:** the application was restarted, updated via a supported refresh mechanism, or received new config through an appropriate method.
- **ContextSource uses the new secret:** the bean was created/updated per the library's lifecycle; changing an environment variable after the JVM starts does not automatically update existing beans.
- **New connection binds successfully:** the server accepts **the DN + new password** on a new LDAP session.
- **Pool uses valid connections:** old contexts have been retired, and the pool no longer depends on the pre-rotation credential state.
- **Business logic works:** `LdapTemplate` and repositories still find the right entries under production ACLs, schema, and base DN.

**You cannot conclude “the new password works” just because a pooled query returns data.** A previously bound context may still hold a valid authenticated session until the server disconnects it, expires it, or the application closes it. How a server treats already-bound sessions after a password change is an implementation detail that must be tested in practice.

## 3. Pre-Rotation Inventory

Before changing credentials, determine the blast radius:

| Question | Why You Need to Know |
|---|---|
| How many services or instances use this bind DN? | Avoid changing the password while un-updated apps still rely on it |
| What permissions does the account have and which OUs does it query? | The new credentials must preserve the exact business scope |
| Is the secret loaded at startup or via a refresh mechanism? | Determines whether a restart/rollout or dynamic context swap is needed |
| Is `LdapContextSource` used directly or via a pool? | Determines how existing connections are handled |
| Is the pool Spring LDAP's or JNDI native? | Inspection, configuration, and connection draining differ |
| Are there multiple LDAP URLs/replicas? | Verify credential consistency across directory replicas |
| Can **two service accounts with equal permissions** be created? | Enables alternating rollouts without password contention on the same DN |
| Is there a password/identity rollback procedure? | Needed for a realistic fallback if the switchover fails |
| Does the application write, rename DNs, or delete entries? | Smoke tests should use safe reads, while write checks require dedicated fixtures |

Record the **secret path/name**, bind DN, endpoints, and the owning person/team. Never put password values in tickets, logs, chats, or Git. List all consumers of the service account so you do not miss batch jobs, scheduled jobs, API services, or admin tools sharing the credential.

For replicated directories, determine where password changes occur, propagation latency, and whether each node accepts the new credentials. Do not assume a single successful bind against one endpoint proves every replica is synchronized.

## 4. Understanding Connection Pools in Spring LDAP

Spring LDAP can run **without a pool**, using **JNDI/JDK pooling**, or using Spring LDAP's **`PoolingContextSource`**. You must know exactly which mechanism the application uses.

| Mechanism | Characteristics | What to Check During Rotation |
|---|---|---|
| **No pooling** | Creates/closes a context per use | Each new connection reflects the credentials `ContextSource` currently holds |
| **JNDI native pooling** | Enabled via the `pooled` flag and JNDI/JVM properties; limited maintenance options | Check identity-based connection caching, TLS behavior, and credential refresh |
| **Spring LDAP `PoolingContextSource`** | Wraps `ContextSource`, reuses `DirContext`, supports validation/eviction | Check stale contexts, borrowed/idle counts, validation, and pool lifecycle |
| **Pool managed by another library/framework** | May be a custom bean or proxy layer | Follow actual docs and APIs to close/drain the pool |

According to Spring LDAP documentation, the native `setPooled(boolean)` flag on `AbstractContextSource` defaults to `false` in standard setups. JNDI native pooling has many limitations and **is unsuitable when using TLS in ways that the native pooling flag does not support**. If you need connection pooling with context validation, evaluate Spring LDAP's pooling mechanism and test it on your target version.

**Do not invent `spring.ldap.pool.*` keys in YAML assuming Spring Boot will configure a pool.** `spring.ldap.urls`, `base`, `username`, and `password` are supported by Spring Boot; pool configuration must rely on actual beans/APIs or integration mechanisms provided by your project.

A particularly dangerous misconfiguration is sharing one `PoolingContextSource` pool across varying per-request user identities. This mechanism assumes contexts come from the same read-only/read-write branch with a consistent authentication environment; wrapping a per-user dynamic `AuthenticationSource` improperly can cause the pool to reuse the previous identity's context. In apps with Spring Security LDAP end-user binds, do not arbitrarily mix the service pool with per-user binds.

## 5. What Does Pool Validation Check?

`PoolingContextSource` supports concepts such as:

| Setting | Meaning | Note During Rotation |
|---|---|---|
| `testOnBorrow` | Validates a context before handing it to a caller | Helps detect broken contexts; adds check overhead |
| `testOnReturn` | Validates a context when returned to the pool | Adds overhead on every return |
| `testWhileIdle` | Validates idle contexts during pool eviction sweeps | Requires an active eviction/validation task |
| **Validation query** | Small LDAP search used to verify a context is still usable | Base/filter must exist and the account must have read access |
| **Idle eviction** | Removes idle contexts based on age and policy | Does not replace full credential refresh |
| **Pool size/wait** | Limits borrowed contexts and wait duration | Setting values too low can bottleneck requests during rollout |

Spring LDAP's `DefaultDirContextValidator` runs a small search to check whether a connection is still alive; if the query fails to return expected results or throws an exception, validation fails. Configure the validation base to match the context base and ACLs. If the service account lacks permission to read the test entry, the validator may mark healthy connections invalid even with the right password.

**Crucially:** `testOnBorrow=true` does not verify that the server will accept **the new password on a new bind session**. It may only verify that an old context can still perform searches. Therefore, a rotation workflow always needs a **fresh bind probe** independent of the pool.

### Three Checks That Must Not Be Merged into One

~~~text
A. Fresh bind  -> LDAP server accepts the new credentials when opening a new connection
B. Pool borrow -> Context borrowed from the pool is still functional
C. Business    -> Repository/LdapTemplate accesses the right OU, ACLs, and schema
~~~

All three—A, B, and C—must pass before concluding the switchover succeeded. A health endpoint that only checks whether the `LdapTemplate` bean exists proves none of these connectivity checks.

## 6. Safest Approach for Zero-Disruption Switching: Two Service Identities

If your directory and organizational policy allow it, alternate between **two independent service accounts** with equivalent verified permissions, for example:

~~~text
uid=app-reader-a,ou=services,dc=example,dc=org
uid=app-reader-b,ou=services,dc=example,dc=org
~~~

The goal is to keep account A serving traffic while preparing and testing account B. Each account has its own DN and secret; disabling A happens only once you are certain no valid consumer still needs A.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Operator / CI-CD
    participant S as Secret manager
    participant D as LDAP directory
    participant P as Application pods

    O->>D: Create/prepare account B with required ACLs
    O->>S: Store credential B under a new secret version
    O->>D: Fresh bind B + read-only probe
    D-->>O: Bind and read succeed
    O->>P: Roll out new instances with DN/secret B
    P->>D: Open new connections using B
    D-->>P: Queries succeed
    O->>P: Verify every instance and all consumers
    O->>D: Disable A after the observation window
    O->>S: Revoke secret A per policy
~~~

Operational steps:

1. **Prepare B:** create the account with the exact ACLs, object classes, and policies needed; do not blindly copy administrative privileges from A.
2. **Store secret B:** save it in the secret manager under a new identity/version; log an audit event without exposing the value.
3. **Independent check:** from the same network/JVM or a production-like environment, open a **new LDAP connection** with B's DN and password, and read a dedicated health/probe entry.
4. **Phased rollout:** initialize new contexts and pools for instances using B. Verify readiness and real read queries after each batch.
5. **Monitor:** track bind errors, timeouts, connection counts, query latency, and `LdapTemplate`/repository errors; do not mask failures with the old credentials.
6. **Reconcile consumers:** verify all instances/jobs needing LDAP have moved to B, including background workers.
7. **Revoke A:** only after cutover completes, disable A/secret A per policy and monitor for any unexpected remaining dependencies.

**Rollback:** before revoking A, you can roll back to configuration A if B causes errors and A is still valid. Once A is disabled, rollback is no longer as simple as flipping an env var back to A; you need an approved identity/credential recovery procedure.

The two-account approach does not automatically guarantee zero downtime. Outcomes still depend on application rollout behavior, sessions, in-flight requests, pooling, replication, and ACLs. However, it provides a controlled **identity overlap** window to verify B before turning off A.

## 7. When You Must Change the Password on a Single Bind DN

Some systems only allow one service account, such as `uid=app-reader,ou=services,dc=example,dc=org`. In that case, you cannot assume the server accepts both old and new passwords simultaneously.

A coordinated sequence:

1. **Stage the new secret in an unused state**; never write passwords into files, tickets, or logs.
2. **Schedule a deployment window** and clearly notify all consumers of the account; prepare for traffic reduction or restarts as required by the service.
3. **Change the password in the directory** via a controlled administrative workflow.
4. **Deliver the new secret to instances** and reinitialize `ContextSource`/pools per design, typically via a rolling restart or fresh rollout.
5. **Run fresh bind and read probes** from each required environment tier or replica.
6. **Monitor error rates** during the transition window; old contexts may remain alive or fail depending on the server.
7. **Confirm every consumer received the new secret**; complete pool and business functionality checks.

**Risk:** in the window after the directory changes the password and before all instances pick up the new secret, new connections opened by old instances may be rejected. Restarting the pool with the **old password** will not fix this either.

Rollback with a single bind DN **does not mean simply restoring the old secret version in the app**. If the directory has already invalidated the old password, you must revert the password in the directory or restore another valid credential plan and verify with a fresh bind. Define the rollback plan before making the change.

If your directory offers a feature allowing multiple credentials or a grace window for the same DN, verify it in official docs and real tests; never assume every LDAP server supports it.

## 8. Secrets and Profiles for Spring Boot Applications

A minimal production configuration:

~~~yaml
# application-prod.yml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}

app:
  directory:
    probe-dn: ${LDAP_PROBE_DN:ou=people}
~~~

`app.directory.probe-dn` is a **custom application key** specifying the entry used for read verification. It is not an auto-configured Spring Boot property. The probe path is expressed **relative to** `spring.ldap.base` in this example.

With `spring.ldap.base=dc=example,dc=org` and `probe-dn=ou=people`, the lookup targets:

~~~text
ou=people,dc=example,dc=org
~~~

Requirements for production configuration:

- The URL must point to the environment's right LDAP server and use properly configured, verified LDAPS or StartTLS.
- Bind DN is explicit; never mix `dev`/`test` accounts with `prod`.
- The password is injected from a secret manager; no plaintext defaults in Git.
- Endpoints, base DN, CA/truststore certificates, and ACLs are verified before rollout.
- If secrets are injected as **process environment variables**, updating the external Secret generally **does not update the environment of a running process**. A restart/rollout or a genuinely implemented reload mechanism is required.
- If using dynamically updated file-mounted secrets, the application must still have logic to re-read the file and replace the context/pool. Updating a mounted file alone does not change an existing `ContextSource` bean holding the old password.

### Kubernetes Container Configuration Excerpt

~~~yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
  - name: LDAP_URL
    value: ldaps://directory.example.org:636
  - name: LDAP_BASE_DN
    value: dc=example,dc=org
  - name: LDAP_BIND_DN
    valueFrom:
      secretKeyRef:
        name: ldap-service-identity
        key: bind-dn
  - name: LDAP_BIND_PASSWORD
    valueFrom:
      secretKeyRef:
        name: ldap-service-identity
        key: password
~~~

This is only the `env` block of a container spec, not a complete Deployment manifest. When migrating from A to B, one approach is to update the secret content or reference, **roll out new instances**, and ensure every process/pool initializes with B's DN and password. Secret read access and rollout permissions must be controlled; never print secret values during configuration checks.

## 9. Fresh Bind Probe: Testing New Credentials Independently of the Pool

The best test for new credentials is to instantiate a **separate `ContextSource` with pooling disabled**, perform a fresh LDAP bind, and read a safe entry that the service account must be authorized to view.

Java example:

~~~java
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class FreshServiceBindProbe {

    private FreshServiceBindProbe() {
    }

    public static void verify(
            String url,
            String baseDn,
            String serviceBindDn,
            String newPassword,
            String probeDnRelativeToBase) {

        LdapContextSource freshSource = new LdapContextSource();
        freshSource.setUrl(url);
        freshSource.setBase(baseDn);
        freshSource.setUserDn(serviceBindDn);
        freshSource.setPassword(newPassword);

        // Do not reuse a context from the JNDI native pool.
        freshSource.setPooled(false);
        freshSource.afterPropertiesSet();

        LdapTemplate freshTemplate = new LdapTemplate(freshSource);

        Boolean canReadEntry = freshTemplate.lookup(
                probeDnRelativeToBase,
                (AttributesMapper<Boolean>) attributes ->
                        attributes.get("objectClass") != null);

        if (!Boolean.TRUE.equals(canReadEntry)) {
            throw new IllegalStateException(
                    "Service account bind probe did not return the expected entry");
        }
    }
}
~~~

Given a directory with `dc=example,dc=org` and `ou=people`, pass `probeDnRelativeToBase="ou=people"`. The probe branch must exist, the service account must have permission to read `objectClass`, and the new connection uses TLS with certificate verification. If the service lacks read access to that OU, pick **another probe entry explicitly authorized**.

Meaning and limitations:

- Creating a new `LdapContextSource` with `setPooled(false)` avoids reusing the native JNDI pool in this check.
- `lookup(...)` executes a real LDAP operation, verifying not only bean initialization but also the bind and required read permissions.
- Because this is a separate context, it **does not** prove the application's primary pool has been replaced or refreshed.
- Never log `newPassword`, expose secrets in exceptions/metrics, or print values on public endpoints.
- The probe reads a known entry; do not perform Add/Modify/Delete or repeatedly test wrong credentials that could trigger account lockout.

For directories or authentication handlers with multiple LDAP addresses, run the probe against each endpoint/replica per policy. Success on one server does not guarantee credentials have replicated to every server.

### Manual LDAP-Layer Check Commands

You can use `ldapwhoami` when supported by the server:

~~~bash
ldapwhoami -x \
  -H ldaps://directory.example.org:636 \
  -D "uid=app-reader-b,ou=services,dc=example,dc=org" \
  -W
~~~

`-W` prompts interactively for the password, keeping it out of the command line. This verifies the bind identity; it **does not** prove the account has read access to business branches.

To verify read permissions with a non-mutating operation:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -D "uid=app-reader-b,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass
~~~

Use the same CA/truststore and network policy as the application whenever possible. `ldapsearch` takes an absolute DN in `-b`, unlike `LdapTemplate`, which can use a DN relative to `spring.ldap.base`.

## 10. How to Apply New Configuration to the Pool

Once the fresh bind with B or the new password succeeds, ensure the application's live connections switch to those credentials as well.

### Restart/Rollout Approach (Usually Easiest to Verify)

1. Update the workload's secret version or secret reference.
2. Roll out new instances and reinitialize `ContextSource` with the new values.
3. Create a fresh pool with the current configuration; do not reuse a pool from the previous process.
4. Run readiness checks using an appropriate read query (borrowing a context from the **new pool**).
5. Accept traffic only after the instance passes checks; gradually drain traffic from instances on the old configuration.
6. Wait for in-flight operations to finish within timeouts and close old instances' resources/pools per application lifecycle.
7. Verify no processes/jobs still depend on the old DN/credentials before revoking them.

Spring LDAP's `PoolingContextSource` has lifecycle hooks to release resources when the bean is destroyed. However, exact shutdown behavior depends on version, configuration, and how the application manages beans. **Do not simply mutate the password field on a pooled ContextSource and assume every pooled context will rebind automatically.** For apps requiring hot reload, design an atomic swap of **the entire ContextSource + pool pair**, blocking new requests from borrowing the old pool while draining active requests.

### When Not Using a Pool

Even without pooling, an `LdapContextSource` bean built from the old secret can continue using the old password for subsequent connections. You still need to recreate the `ContextSource` or restart according to your configuration strategy. Running without a pool reduces open contexts, but does not solve stale configuration.

### When Using Spring LDAP Pooling

Depending on the version, you can configure `PoolingContextSource` to:

- Validate contexts on borrow and while idle.
- Configure `DefaultDirContextValidator` with a small validation query permitted by ACLs.
- Cap active contexts, idle contexts, and wait time when the pool is exhausted.
- Maintain/evict broken contexts via eviction and proper lifecycle management.

The Java code below only illustrates **pool configuration**, assuming the application already has an `LdapContextSource` bean properly configured with secrets and TLS; in real integration, pay attention to which bean is wired as the `ContextSource` for `LdapTemplate` and avoid circular dependencies:

~~~java
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;

// Illustrative snippet inside a bean configuration method:
PoolingContextSource pool = new PoolingContextSource();
pool.setContextSource(rawLdapContextSource);
pool.setDirContextValidator(new DefaultDirContextValidator());
pool.setTestOnBorrow(true);
pool.setTestWhileIdle(true);
pool.setTimeBetweenEvictionRunsMillis(30_000L);
pool.setMaxActive(8);
pool.setMaxIdle(4);
~~~

`rawLdapContextSource` is a variable already defined by your application configuration (not a Spring built-in). Using these classes requires the Spring LDAP pooling support module and dependencies matching your Spring LDAP version. Values like `8`, `4`, and `30_000L` are **illustrative numbers only** and must be tuned to traffic, directory connection limits, and workload traits.

Pool validation generally checks **context usability**, not whether the password works on a new bind for every borrow. Run a dedicated fresh bind probe in your rotation workflow.

## 11. Monitoring the Pool After Credential Changes

One successful bind does not guarantee the application handles load smoothly. Monitor changes over time:

| Signal | What It May Indicate | How to Interpret |
|---|---|---|
| **Bind errors / invalid credentials** | Process still holds old secret; replication lag; wrong secret | Inspect new/individual instances; never print passwords |
| **Active/in-use contexts** | Pool borrow pressure | Sustained spikes may indicate bottlenecks or leaked resources |
| **Idle contexts** | Connection reserve level | Dropping to 0 under load can be normal; view alongside active/wait |
| **Wait time / pool exhaustion** | Requests waiting for contexts | Pool too small, slow server, or hung connections |
| **Validation failures** | Stale/broken context or validation query lacks permissions | Distinguish network errors from ACL/probe errors |
| **LDAP operation latency** | Service quality after rollover | Compare against pre-rollout baseline |
| **CommunicationException / timeout** | Dropped connections, DNS, TLS, overloaded server | Check endpoints, certificates, timeouts |
| **`noSuchObject` or ACL errors** | Base DN, permissions, or schema changed | New credentials may differ in permissions even when bind succeeds |
| **Skew across instances** | Only some pods/jobs still run old config | Inspect rollout revision and secret version |

Not every library exposes all of these metrics out of the box. If `PoolingContextSource` exposes active/idle counts, integrate metrics at the pool layer per the actual API; do not assume fixed Spring Boot Actuator metric names exist automatically.

### Distinguishing Three Post-Rollout States

| State | Conclusion |
|---|---|
| Fresh bind succeeds, old pool still alive | New credentials are valid, but pool rollout **is not yet proven** |
| Pool borrow succeeds, fresh bind fails | Old contexts may still be valid; **rotation requirements not met** |
| Fresh bind, pool, and business reads all succeed | Basic technical checks pass; continue monitoring consumers and replicas |

The final read check must use the exact account and data region the application needs. If the new account can bind yet fails to find `ou=people` due to ACLs, the change is not ready.

## 12. Security When Handling Passwords and Pools

Password rotation involves protecting both secrets and operational processes:

- **Never log credentials.** Do not log `LDAP_BIND_PASSWORD`, secret values, sensitive headers, or context environments containing passwords.
- **Avoid passing passwords on the command line.** Use `-W` prompts or secret injection; keep password arguments out of shell history and process lists.
- **Restrict secret manager permissions.** CI/CD, operators, and applications should only read secrets for their assigned environments.
- **Use verified TLS.** Bind over LDAPS or StartTLS with CA/truststore and hostname checks; never disable TLS verification during account rotation.
- **Limit new account ACLs.** Grant permissions per OU/attribute and strictly needed operations; never widen privileges during rotation.
- **Never share a general pool for arbitrary user identities.** Separate service binds from end-user binds via Spring Security LDAP.
- **Do not run write/delete tests in production** to verify rotation without a dedicated authorized fixture; fresh binds and read-only lookups are usually enough for smoke tests.
- **Maintain sensible audit logs.** Track rotation timestamps, actor, identity alias/secret version, rollout status, and error codes—never secrets.
- **Revoke old accounts at the right time.** Do not disable before verifying all consumers; do not keep unused credentials indefinitely.

Valid credentials do not prove valid access for every business operation. For example, an account allowed to read `uid` but blocked from reading group `member` attributes can let Spring Security LDAP locate a user yet fail to resolve application roles.

## 13. Common Operational Failures and Remedies

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `invalidCredentials (49)` after rotation | Instance still has old password; new secret not delivered; replica lagging | Fresh bind on target endpoint, check rollout and secret version |
| Running queries succeed but new connections fail | Pool still holds contexts bound before the password change | Test new credentials separately; create fresh context/pool |
| Fresh bind succeeds but repository fails with ACL error | New account lacks OU/attribute read or write permissions | Compare ACLs, run read-only lookup on the target business branch |
| One pod fails, another succeeds | Incomplete rollout; pod retains old config/pool | Inspect each instance and revision |
| Connection errors appear only under traffic spikes | Pool size, timeouts, or server connection limits | Monitor active/idle/wait; balance pool and server limits |
| Mass `testOnBorrow` failures | Validation entry unreadable, network/TLS failure, or broken contexts | Check validation base/filter and account permissions |
| TLS handshake error after credential change | URL/CA/truststore misconfigured in the same rollout | Separate TLS diagnostics from password checks; inspect certificates |
| LDAP reads wrong branch after switch | `spring.ldap.base`/DN changed unintentionally | Compare base DN config and relative probe |
| Rollback to old secret fails to log in | Old password already invalidated by the directory | Restore credentials in the directory or use a prepared backup account |
| User groups/roles fail to load | New service account cannot read the group OU | Check `member`/ACL and Spring Security search base |
| Repeated restarts do not fix the error | Both new secret and/or directory state are wrong | Stop mass retries; check LDAP server diagnostics |
| JNDI pooling error with TLS | Native pooling selected incompatibly with config | Evaluate Spring LDAP pooling or disable native pooling; test TLS |

Errors may surface as JNDI/Spring LDAP exceptions and server result codes; do not assume one Java exception always maps to a single cause. Use server diagnostic logs, metrics, and fresh bind probes to isolate the issue.

**Do not repeatedly try old and new passwords on a single account** when the directory enforces failed-login lockout policies. Verify the secret version and update timing before retrying; cap retry attempts.

## 14. Testing Rotation with a Test Directory

An isolated test directory should minimally simulate:

- An `ou=people` entry and several `inetOrgPerson` entries with full `cn` and `sn`.
- Service accounts A and B (if realistic for your setup) with production-like ACLs.
- TLS connections and test CA certificates.
- A Spring Boot test profile using secrets and endpoints isolated from production.
- If testing pooling, a `PoolingContextSource` configured and observable for active/idle context counts per library capabilities.

### Test Matrix

| Scenario | How to Execute | Expected Result |
|---|---|---|
| **Fresh bind A** | Create fresh context with DN/secret A | Bind and lookup succeed |
| **Prepare B** | Create account B with required ACLs; fresh bind B | B can read the probe entry and authorized business data |
| **Rollout A → B** | Launch new instances using B; fresh pool | Instance readiness passes; LDAP queries remain stable |
| **Disable A after cutover** | Disable A in the test directory | B keeps working; any consumer still on A is detected |
| **Change password on same DN** | Change A's password while keeping an old context if server permits | Old fresh bind fails; new fresh bind succeeds; old context behavior recorded |
| **Stale pool** | Change secret without recreating pool | Demonstrates that a pooled query does not guarantee a new fresh bind succeeds |
| **Validation failure** | Block probe entry or sever test network | Validator/borrow reports errors as configured |
| **Wrong ACL** | Remove B's read permission on an OU | Bind may succeed while business operations fail |
| **Multiple replicas** | Probe each applicable LDAP URL | Confirms when credentials synchronize |
| **Rollback** | Switch back to A while A is valid, or restore credentials per procedure | Service returns to a verified state |
| **Invalid old credentials** | Attempt fresh bind with old version within safe retry limits | Confirm rejection without relying on the pool |
| **No secret leaks** | Inspect logs, exceptions, build artifacts, and health output | No plaintext passwords anywhere |

Tests that intentionally trigger bind failures or password changes must run against dedicated test accounts/directories with bounded attempts to avoid unintended lockouts.

### An Integration Test for New Credentials

Example test using `FreshServiceBindProbe.verify(...)` from Section 9, supplied via **test configuration/secrets**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class ServiceAccountRotationIntegrationTest {

    @Value("${spring.ldap.urls}")
    private String url;

    @Value("${spring.ldap.base}")
    private String baseDn;

    @Value("${spring.ldap.username}")
    private String bindDn;

    @Value("${spring.ldap.password}")
    private String password;

    @Test
    void newCredentialCanBindAndReadDirectory() {
        FreshServiceBindProbe.verify(
                url, baseDn, bindDn, password, "ou=people");
    }
}
~~~

This test forces creating a separate context and executing a real LDAP lookup. It does not replace testing the active pool serving `LdapTemplate`/repositories, or verifying production TLS transport and ACLs. If `spring.ldap.urls` lists multiple LDAP URLs, adapt the probe and test each endpoint as required.

## 15. Release and Rollback Procedure for Operators

Use a concise runbook with explicit checkpoints:

| Phase | Actions | Gate to Proceed |
|---|---|---|
| **Prepare** | Inventory consumers, ContextSource/pool, ACLs, secrets, backups, and rollback plan | Consumer list and owners confirmed |
| **Create new credential** | Provision B or a new password on the same DN per chosen strategy | Credentials stored securely |
| **Pre-rollout verification** | Fresh bind and read-only probe, TLS, and LDAP permissions | Probe passes on required endpoints |
| **Deploy** | Update secrets, restart/roll out instances, initialize fresh ContextSource/pool | New instances ready |
| **Observe** | Compare bind errors, LDAP latency, active/idle/wait, business queries | No critical errors above agreed thresholds |
| **Reconcile** | Verify all pods, batch jobs, and scheduled jobs use the new credentials | Zero valid consumers left on A |
| **Revoke** | Disable old credentials and remove access to the old secret | New credentials continue serving cleanly |
| **Record** | Log timestamps, secret version, identity, outcome, and any rollback actions | Complete audit trail without exposing secrets |

**Rollback decision points:** if fresh bind fails, do not proceed with rollout. If rollout fails before disabling A, route traffic back to verified version A. If you changed the password on the **same DN**, rollback must coordinate changing it **in the directory** and in the application; restoring the old Secret alone is insufficient.

Define decision thresholds beforehand based on actual SLOs—such as LDAP error rate, authentication latency, and pool wait time—rather than relying on generic numbers for all systems.

## 16. Hands-On Exercise

**Scenario:** A Spring Boot service `employee-directory` uses `LdapRepository` to search employees under `ou=people`, using `LdapContextSource` with a dedicated bind account. The application runs two instances and pools contexts. The team wants to rotate from account A to B without losing directory read capability.

Perform the following on an **isolated test LDAP**:

1. Set up `dc=example,dc=org`, `ou=people`, and two service accounts A/B with equivalent read-only ACLs.
2. Configure the `test` profile so the app uses A; invoke the repository and record results, latency, and pool context counts.
3. Write a fresh bind check for B using an unpooled context; verify reading the probe entry.
4. Launch an instance configured with B and a fresh pool; run repeated queries and verify DN/base and results remain accurate.
5. Put instance A into drain mode, wait for in-flight operations to finish, and stop instance A.
6. Disable A in the test directory; confirm B keeps working and fresh bind for A fails within safe retry limits.
7. Repeat using the **single-DN** approach: change the password without updating the process, and observe the difference between an old pooled context and a fresh bind.
8. Test the effect of `testOnBorrow`/`testWhileIdle` on broken contexts; explain why they do not verify a new password.
9. Design rollback steps for both the A/B case and single-DN case, specifying at which steps old credentials can still be reused.
10. Write a release checklist covering secret version, TLS, ACLs, readiness, pool metrics, LDAP search, and revoking the old account.

**Completion criteria:** learners distinguish secret updates, fresh binds, ContextSource/pool replacement, and business checks; accurately explain why single-DN rollback is more complex; and never use production credentials in tests.

## 17. Key Takeaways and References

**LDAP password rotation is only complete when the server accepts the new credentials on a fresh connection, the application actually loads the new configuration, the pool no longer relies on stale contexts, and business operations continue succeeding under proper ACLs.**

Using two independent service accounts generally reduces disruption risk when A and B can coexist during cutover. When forced to change the password on a single DN, coordinate directory updates with application rollout and prepare a realistic rollback plan. `PoolingContextSource` provides useful validation and eviction, but **does not replace a fresh bind probe**.

Official references for your specific version:

- [Spring Boot — LDAP connection configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.ldap.urls`, `username`, `password`, and application configuration.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, validation/eviction, and limitations with dynamic `AuthenticationSource`.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` configuration and native Java LDAP pooling.
- [Spring LDAP — PoolingContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html): pool properties and context lifecycle.
- [Spring LDAP — LdapTemplate](https://docs.spring.io/spring-ldap/reference/): reading, searching, and context management in Spring LDAP.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Search, and LDAP result codes.
- [RFC 4513 — Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): authentication security, bind, and credential protection requirements.
