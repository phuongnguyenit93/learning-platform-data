# ACLs, Authentication, and Boundaries with Zookeeper Service Discovery

Spring Cloud Zookeeper can use the same ZooKeeper cluster for configuration storage and service registration. These two functions serve different purposes: Config reads znodes containing application properties, whereas Service Discovery reads and registers instance information such as service name, address, port, and status.

Sharing a cluster does not mean the two data regions are automatically isolated. ZooKeeper enforces per-znode permissions through an **Access Control List (ACL)**. Applications must authenticate so ZooKeeper attaches an identity to the connection, and ACLs then determine whether that identity can read, write, create, delete, or change permissions on each node.

This lesson covers ZooKeeper's ACL model, authentication mechanisms, how Spring Cloud Zookeeper configures the Curator client, and how to separate permissions between the **/config** and **/services** trees. The focus is on scoping permissions per workload, protecting secrets, and preventing Service Discovery permissions from opening access to another application's configuration.

After this lesson, you can:

- Distinguish authentication, authorization, and TLS in ZooKeeper connections.
- Explain the five ACL permissions and why ACLs are not inherited by child znodes.
- Choose digest, SASL/Kerberos, x509, or IP ACLs based on deployment requirements.
- Configure an identity for the Curator client in Spring Cloud Zookeeper.
- Separate configuration read permissions from service registration and discovery permissions.
- Design dedicated ACLs per application, profile, and Service Discovery region.
- Migrate ACLs on existing znodes without accidentally locking out admin access.
- Test allowed and denied operations in a staging environment.

## 1. Two Functions, Two Data Regions

Spring Cloud Zookeeper provides two independent integrations:

- **Distributed Configuration:** reads properties from the configuration tree in ZooKeeper and adds them to the Spring Environment.
- **Service Discovery:** registers instance information and discovers instances of other services.

With default settings, Spring Cloud Zookeeper Config stores data under the **/config** root. Service Discovery uses the **/services** root. These roots are namespace conventions; they do not create security boundaries on their own. Boundaries only take effect when ACLs on znodes are configured properly.

~~~mermaid
flowchart TD
    ZK[("ZooKeeper ensemble")]
    ZK --> C["/config"]
    ZK --> S["/services"]

    C --> A["application"]
    C --> B["order-service"]
    C --> D["payment-service"]

    S --> E["order-service"]
    S --> F["payment-service"]

    A --> G["Shared configuration"]
    B --> H["order-service specific configuration"]
    D --> I["payment-service specific configuration"]

    E --> J["Instance ID / host / port"]
    F --> K["Instance ID / host / port"]
~~~

The configuration tree typically contains contexts by application and profile. For example, `order-service` running with the `prod` profile can read property sources from most specific to most general:

1. config/order-service,prod
2. config/order-service
3. config/application,prod
4. config/application

More specific property sources come first. `config/application` can be read by multiple applications, so do not place service-specific passwords or tokens in the shared context.

Service Discovery stores metadata so clients can locate services. Metadata can include hostname, port, instance ID, and additional details. Never put passwords, API keys, private keys, or confidential data in metadata because clients with permission to read the service registry can see them.

Two separate roots help organize data and design ACLs by function. However, if all workloads share the same ZooKeeper identity with read permission on both roots, separating paths will not stop a workload from reading data across regions.

## 2. Authentication, ACLs, and TLS

Three mechanisms answer three different questions:

| Mechanism | Question Answered | Examples |
|---|---|---|
| **Authentication** | Who is the client? | Digest user, Kerberos principal, X.509 certificate |
| **ACL / Authorization** | What can that identity do on which znode? | Allowed to read `config/order-service`, denied writing `config/payment-service` |
| **TLS** | Is network traffic encrypted and the peer verified? | Client-server TLS, mTLS |

When a client authenticates successfully, ZooKeeper associates the corresponding identities with the connection. When the client operates on a znode, the server compares those identities against the znode's ACLs.

Calling `addAuthInfo` or `authorization` only attaches authentication credentials to the connection. That call does not automatically change ACLs on existing nodes, nor does it automatically set restrictive ACLs on newly created nodes. If a znode still has an open ACL, unauthenticated clients can still access it according to what that open ACL grants.

A fresh ZooKeeper installation may start without TLS, authentication, or restrictive ACLs enabled. Apache ZooKeeper requires operators to actively enable these controls and recommends placing the ensemble on a trusted network behind a firewall. Never expose ZooKeeper's client port to the public Internet. See [Apache ZooKeeper Security](https://zookeeper.apache.org/security/).

## 3. ZooKeeper's Five ACL Permissions

An ACL attached to a znode consists of a scheme-based identity and the set of permissions granted to that identity.

| Permission | Effect |
|---|---|
| **READ** | Read the znode's data and list its child znodes |
| **WRITE** | Modify the data of the znode itself |
| **CREATE** | Create a child znode beneath the current znode |
| **DELETE** | Delete a child znode beneath the current znode |
| **ADMIN** | Read or modify the znode's ACL |

`CREATE` and `DELETE` are separated from `WRITE` to enable finer-grained access control. For example, a client can be allowed to update an existing znode's value without being allowed to create or delete child nodes.

Pay attention to the scope of `CREATE` and `DELETE`:

- To create `config/order-service`, the client needs `CREATE` on the parent node `config`.
- To delete `config/order-service`, the client needs `DELETE` on the parent node `config`.
- To modify data inside `config/order-service`, the client needs `WRITE` on that node itself.
- To list child applications under `config`, the client needs `READ` on the `config` node.
- To change the ACL of `config/order-service`, the client needs `ADMIN` on that node itself.

An application reading configuration typically only needs `READ` on configuration nodes and any parent nodes required to traverse the tree. Do not grant `CREATE`, `DELETE`, or `ADMIN` to a Config Client just so the application can load properties.

## 4. ACLs Are Not Inherited by Child Znodes

This is the most important rule when designing ZooKeeper permissions: **an ACL applies only to the exact znode it is attached to**. An ACL on `config` does not automatically protect `config/order-service`, `config/payment-service`, or deeper nodes.

Example:

~~~text
/config                       ACL: only config-admin has CREATE
/config/application           ACL: READ for authorized applications
/config/order-service         ACL: READ for order-service, WRITE for config-admin
/config/payment-service       ACL: READ for payment-service, WRITE for config-admin
~~~

If `config` has a restrictive ACL but `config/order-service` still uses `world:anyone`, any client able to connect to ZooKeeper can read that child node. Permissions on a parent do not automatically shield children.

Conversely, if the ACL on `config` denies `READ`, a client may not be able to list children even if it knows the exact path. Therefore, assign appropriate permissions on both parent nodes and data-bearing nodes.

ACLs must also be placed on intermediate and leaf nodes. When applications have configuration across multiple profiles, each generated znode must receive an appropriate policy. Never inspect only the root ACL and assume the entire tree is secure.

## 5. Available Authentication Schemes

ZooKeeper supports multiple identity schemes. A scheme determines how identities are represented and matched in ACLs.

| Scheme | Identity | When Appropriate |
|---|---|---|
| **world** | `world:anyone` | Truly public data; avoid for internal configuration |
| **auth** | Authenticated identities on the connection | Attaching ACL permissions to the authenticated identity, typically the creator |
| **digest** | Username/password | Internal environments needing simple setup; must be protected by TLS |
| **sasl** | Principal authenticated via SASL, typically Kerberos | Systems with Kerberos infrastructure and workload identities |
| **x509** | X.500 principal from client certificate | TLS/mTLS connections with per-client certificates |
| **ip** | Source IP address | Additional network restriction layer; should not be the sole identity |

### Digest

Digest uses a `username:password` string to authenticate the client. When creating an ACL, the identity is represented by the corresponding digest rather than storing the password directly in the ACL.

However, digest authentication transmits username/password information in the authentication payload. Digest does not replace transport encryption. When using digest, enable TLS for client-server connections and manage passwords as secrets: provision per workload, store in a secret manager, scope permissions, and rotate periodically.

### SASL/Kerberos

SASL enables ZooKeeper to authenticate principals via a SASL mechanism, typically Kerberos/GSSAPI. This suits environments with a Kerberos KDC, keytabs, and principal management processes. Server and client must configure compatible JAAS/SASL settings; ACLs use the `sasl` scheme with the authenticated principal.

Do not merely enable SASL on the client and assume the server is authenticating. Configure the server-side authentication provider and policies, then verify the actual principal attached to the session identity.

### X.509

When using a secure client port with TLS client authentication, ZooKeeper can verify client certificates and derive an identity from the X.500 principal. The `x509` ACL scheme can restrict permissions to the exact certificate principal.

Certificates must be issued by a trusted CA, have finite lifetimes, and follow rotation and revocation workflows. Truststore/keystore settings and hostname verification must be tested; TLS encryption without verifying server identity can still connect to the wrong endpoint.

### IP ACL

IP ACL matches the client's source IP against configured addresses or ranges. It is useful as an extra restriction layer inside controlled networks. Apache ZooKeeper warns that IP ACLs can be spoofed if the network does not prevent source IP spoofing. Do not use IP ACLs as a substitute for strong authentication.

## 6. The `auth` Scheme and Creator Permissions

The `auth` scheme is a convenient way to bind an ACL to the identities already authenticated on the current connection. For example, a client authenticates via digest and creates a node with the `auth` ACL. ZooKeeper attaches the ACL to the authenticated identity without storing plaintext passwords.

This pattern works well when each workload creates its own znodes. However, if a client holds multiple identities on the same session, understand which identities get bound to the ACL and test against your exact ZooKeeper version.

ZooKeeper also provides `CREATOR_ALL_ACL`, which typically grants all permissions to the creator's authenticated identity. This is convenient for a workload's private node, but can be overly broad if the creator should not change ACLs or delete data. In configuration systems, it is usually better to grant explicit writer permissions and reserve `ADMIN` for an ACL management identity.

Never use `OPEN_ACL_UNSAFE` in production for configuration or registry nodes. This ACL grants `world:anyone` full permissions on the node and can allow unauthenticated clients to read, modify, create, or delete data.

## 7. Permission Layout for Config and Service Discovery

The two functions require different permissions.

| Role | `/config` | `/services` |
|---|---|---|
| `order-service` Config Client | `READ` on shared context and permitted `order-service` contexts | No service registration permissions needed if not using Discovery |
| `payment-service` Config Client | `READ` on shared context and permitted `payment-service` contexts | No service registration permissions needed if not using Discovery |
| Config publisher | `CREATE`/`WRITE`/`DELETE` per release workflow; `ADMIN` if managing ACLs | No registry write permissions needed |
| Service Discovery reader | No config read permissions needed | `READ` to list services and instances |
| Service registrar | No config write permissions needed | `CREATE`/`DELETE` on assigned registration region; `WRITE` on owned instance nodes |
| ZooKeeper ACL administrator | `ADMIN` on znodes within admin scope | `ADMIN` on znodes within admin scope |

A Config Client should not be granted write access to `/services` merely because the application depends on Config. A service registrar does not need read access to `/config/payment-service` just because it registers hostnames and ports.

Service Discovery typically registers instance information using ephemeral znodes. When the client session ends, ZooKeeper automatically removes ephemeral nodes. Registering clients need permission to create child nodes under the service path and update/delete them as Curator manages instances; discovery-only clients only need read access. Do not allow one service registrar to modify or delete another service's nodes unless explicitly required by operations.

## 8. Configuring Spring Cloud Zookeeper Config and Discovery

Two starters correspond to the two features:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-zookeeper-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-zookeeper-discovery</artifactId>
</dependency>
~~~

Use the Spring Cloud BOM compatible with Spring Boot to manage versions. If an application only needs centralized configuration, add only the Config starter; if it needs service registration and discovery, add the Discovery starter.

Example Config Data import alongside two separate roots:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "zookeeper:"
  cloud:
    zookeeper:
      connect-string: "zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181"
      config:
        enabled: true
        root: config
        default-context: application
      discovery:
        enabled: true
        root: /services
~~~

Omitting the `optional:` prefix means the application requires Zookeeper Config during import; if it cannot connect, configuration loading can fail. If using `optional:zookeeper:`, the application allows skipping this source when unavailable. Choose the mode based on safety requirements: applications that cannot operate safely without mandatory configuration should fail fast.

Spring Boot Config Data uses `spring.config.import`; `bootstrap.yml` is not needed for this import method. If a project still enables legacy bootstrap (`spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`), configuration and customizers must be registered during the bootstrap phase per the documentation of your release train.

`spring.cloud.zookeeper.config.root` defines the configuration root; `spring.cloud.zookeeper.config.default-context` is the shared context. `spring.cloud.zookeeper.discovery.root` defines the service registration root. Changing roots organizes namespaces but does not automatically create ACLs or enforce authorization.

## 9. Adding Authentication to the Curator Client

Spring Cloud Zookeeper uses Apache Curator to connect to ZooKeeper. In versions providing **CuratorFrameworkCustomizer**, customize the builder before the Curator client is constructed. Do not replace the auto-configured `CuratorFramework` bean just to add credentials; doing so can back off auto-configuration and lose default retry, connection, or namespace settings.

Digest authentication example:

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.cloud.zookeeper.CuratorFrameworkCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ZookeeperAuthenticationConfiguration {

    @Bean
    CuratorFrameworkCustomizer digestAuthentication(Environment environment) {
        String username = environment.getRequiredProperty(
            "zookeeper.auth.username"
        );
        String password = environment.getRequiredProperty(
            "zookeeper.auth.password"
        );
        byte[] credentials = (username + ":" + password)
            .getBytes(StandardCharsets.UTF_8);

        return builder -> builder.authorization("digest", credentials);
    }
}
~~~

Username and password must come from a secret manager or secret mount. Never commit passwords to a shared configuration repository, never write credentials to logs, and do not share one user across all workloads when per-application authorization is needed.

`authorization("digest", ...)` only attaches auth info to the Curator client. ACLs on znodes must still be created or updated separately. For SASL/Kerberos or X.509, configure JAAS, certificates, and the secure client port according to Apache ZooKeeper documentation; do not replace those mechanisms with a digest string.

### Differences Across Spring Cloud Zookeeper Versions

The 5.1 preview/snapshot branch documentation guides using **CuratorFrameworkCustomizer** to call `CuratorFrameworkFactory.Builder.authorization(...)`. The stable 5.0.2 documentation still shows the older example using `addAuthInfo` in the bootstrap phase. APIs and bootstrap mechanisms vary across versions; consult your project's exact release train and prefer the customizer if your version provides that API.

If using legacy bootstrap, register the customizer in `@BootstrapConfiguration` listed in `META-INF/spring.factories` so the customizer exists before the Curator client is built. With modern Config Data import, do not add bootstrap solely to follow an old example if your current release does not require it.

## 10. Authentication Does Not Automatically Set ACLs on New Znodes

When creating znodes, Curator requires an `ACLProvider` to decide which ACLs to attach to new nodes. `ACLProvider` has two main methods:

- `getDefaultAcl()`: default ACL for paths without a specific rule.
- `getAclForPath(path)`: ACL applied to a specific path.

Without an appropriate ACL provider configured, Curator may use `OPEN_ACL_UNSAFE` as the default ACL. Therefore, adding digest credentials to the Curator client is not enough to protect nodes created by the application.

In Spring Cloud Zookeeper versions supporting `CuratorFrameworkCustomizer`, you can configure the ACL provider on the builder:

~~~java
@Bean
CuratorFrameworkCustomizer aclProviderCustomizer(ACLProvider pathAwareAclProvider) {
    return builder -> builder.aclProvider(pathAwareAclProvider);
}
~~~

`pathAwareAclProvider` is a bean implemented by the application according to its policy. It should return different ACLs for `/config/**`, `/services/**`, and admin paths; never return a single `ALL` list for every znode.

Skeleton example for a path-aware provider:

~~~java
public final class PathAwareAclProvider implements ACLProvider {

    @Override
    public List<ACL> getDefaultAcl() {
        return restrictedDefaultAcl();
    }

    @Override
    public List<ACL> getAclForPath(String path) {
        if (path == null) {
            return restrictedDefaultAcl();
        }

        if (path.equals("/config") || path.startsWith("/config/")) {
            return configAclFor(path);
        }

        if (path.equals("/services") || path.startsWith("/services/")) {
            return discoveryAclFor(path);
        }

        return restrictedDefaultAcl();
    }

    // The methods below construct ACLs based on the principal and policy
    // provisioned for each environment.
}
~~~

This skeleton illustrates path branching; implement the ACL methods using actual identities, including properly formatted digest IDs or SASL/X.509 principals. Never return `OPEN_ACL_UNSAFE` as the default value.

An `ACLProvider` only affects znode creation operations performed through the Curator client configured with that provider. It does not automatically modify ACLs on existing znodes. Nodes created via CLI, admin tools, or other clients must also be managed under the corresponding policy.

## 11. Designing ACLs by Path and Principal

An example model might use the following principals:

- `config-admin`: manages ACLs and modifies configuration.
- `config-reader-order`: reads only the shared context and `order-service` contexts.
- `config-reader-payment`: reads only the shared context and `payment-service` contexts.
- `discovery-reader`: reads the service list.
- `discovery-order`: registers and updates `order-service` instances.
- `discovery-payment`: registers and updates `payment-service` instances.

Illustrative permission table:

| Path | Principal | Permissions |
|---|---|---|
| `/config` | `config-admin` | `ALL` |
| `/config` | Authorized config readers | `READ` |
| `/config/application` | Authorized config readers | `READ` |
| `/config/order-service` | `config-reader-order` | `READ` |
| `/config/order-service` | `config-admin` | `WRITE`, `CREATE`, `DELETE`, `ADMIN` |
| `/config/payment-service` | `config-reader-payment` | `READ` |
| `/config/payment-service` | `config-admin` | `WRITE`, `CREATE`, `DELETE`, `ADMIN` |
| `/services` | `discovery-reader` | `READ` |
| `/services/order-service` | `discovery-order` | `CREATE`, `DELETE`, `READ` |
| `/services/payment-service` | `discovery-payment` | `CREATE`, `DELETE`, `READ` |
| Instance nodes owned by `order-service` | `discovery-order` | `READ`, `WRITE` |
| Instance nodes owned by `payment-service` | `discovery-payment` | `READ`, `WRITE` |
| Nodes within admin scope | `config-admin` or dedicated ACL admin | `ADMIN` |

This table is only an example. When creating child znodes, `CREATE` is required on the parent; when deleting a child, `DELETE` is required on the parent. To update data, `WRITE` is required on the znode itself. Apply appropriate ACLs on both parents and children.

A client may need to read `config/application` and `config/order-service` while being denied `config/payment-service`. ACLs must reflect that exact set of paths. If the application enables multiple profiles, also check profile-specific znodes and the profile separator used by your Spring Cloud Zookeeper version.

## 12. Sharing the Curator Client Between Config and Discovery

When an application includes both the Config and Discovery starters, both integrations may share the auto-configured Curator client. If the same connection holds multiple identities, effective permissions are the union of authenticated identities and the corresponding ACLs on each path.

This has two consequences:

1. A workload that reads configuration and registers a service must hold both `READ` permissions on its granted config contexts and registration permissions on its service path.
2. A Config-only workload should not receive a Discovery registrar identity; likewise, a service registrar should not receive an identity that can read other services' configurations.

If strong boundaries are required between the two functions, consider separating Curator clients, identities, or ZooKeeper clusters based on integration capabilities and deployment architecture. Do not assume the two starters create two independent security principals simply because they use two different root paths.

Within a single ZooKeeper session, authenticated identities can accumulate on the connection. When using multiple credentials, verify exactly which identities ACLs evaluate against; a registrar identity with broad write rights could undermine a restricted `config-reader` identity.

## 13. Protecting Digest Credentials and TLS

Digest authentication does not encrypt traffic. Apache ZooKeeper explicitly documents that digest credentials are sent in the clear during authentication, and ACL identities use unsalted password digests. Therefore:

- Enable client-server TLS when using digest.
- Verify the ZooKeeper server's certificate and hostname.
- Store passwords in a secret manager or secret mount.
- Use per-workload credentials and rotate them.
- Never put passwords into command history or logs.
- Do not use digest as the sole mechanism when high-assurance identity protection is required.

If the infrastructure has Kerberos, SASL/GSSAPI is generally better suited for principal authentication. If the organization manages PKI well, mTLS with X.509 can authenticate clients via certificates. Regardless of scheme, still design ACLs on every znode.

Client-server TLS and quorum TLS are two separate scopes. Protecting traffic between ensemble nodes does not automatically protect traffic between applications and the client port. Configure the secure client port, truststore/keystore, and hostname verification per your running ZooKeeper version's guide.

## 14. Protecting the Service Discovery Tree

Service Discovery stores data that multiple applications read to find one another's addresses and ports. Those values are not secrets, yet they remain internal metadata.

A common policy:

- Discovery clients have `READ` on `/services` and permitted service paths.
- Registrars have `CREATE` on the parent path of the service they register.
- Registrars have `WRITE` on instance nodes they manage if status updates are needed.
- Registrars have `DELETE` on the parent to remove child nodes per registration lifecycle.
- `order-service` registrars have no write/delete rights on `payment-service` nodes.
- Only ACL administrators have `ADMIN` if workloads do not need to manage ACLs themselves.

Do not grant `WRITE`/`CREATE`/`DELETE` to all clients merely because they invoke `DiscoveryClient`. A client that only looks up services needs `READ`.

If using a dependency watcher or presence checker, that is a feature for observing dependency states; it does not replace ACLs and does not grant service registry permissions. A listener receiving `UP`/`DOWN` states does not imply the application is permitted to write to every service path.

## 15. Protecting the Configuration Tree and Secrets

Configuration often contains sensitive details such as internal endpoints, usernames, passwords, or API tokens. ZooKeeper Config loads properties into the Spring Environment, but ACLs only protect znode access. They do not automatically encrypt values once the application has read them.

Recommended principles:

- Place non-sensitive shared configuration in the `application` context.
- Place service-specific properties in the application's own context.
- Never store shared secrets in a context where every Config Client has `READ`.
- Create dedicated principals per application or workload group.
- Grant `READ` only on required contexts.
- Restrict who gets `WRITE`, `CREATE`, `DELETE`, and `ADMIN`.
- Enable TLS for traffic and restrict network access to the client port.
- Use a secret manager for passwords/keys when possible; avoid storing long-lived secrets directly in ZooKeeper.

For instance, `config/application` can hold shared timeouts or feature flags. `order-service`'s database password should live in a dedicated secret store or a path readable only by `config-reader-order`. Never rely on security through obscurity—clients not knowing a path—to protect a node.

## 16. Safe ACL Provisioning and Migration

ACLs do not apply retroactively across the tree. When migrating a cluster from open ACLs to restrictive ACLs, follow a migration workflow:

1. **Inventory the znode tree:** list `/config`, `/services`, and existing child paths.
2. **Identify owners:** record which applications or workflows create, read, and update each branch.
3. **Create identities:** provision digest/SASL/X.509 principals for Config Clients, config publishers, discovery readers, and registrars.
4. **Design ACLs:** determine required permissions on parents and children; keep a separate emergency admin principal.
5. **Test in staging:** create new nodes and verify ACLs on each path.
6. **Apply to existing nodes:** use an admin account to invoke `setACL` on each znode; cover both parent and child nodes.
7. **Configure Curator:** add authentication and `ACLProvider` before applications start creating nodes.
8. **Roll over workloads:** issue new credentials, restart/roll out in order, and verify valid requests.
9. **Revoke old credentials:** only after all workloads use the new identities and tests succeed.

Do not run a migration that changes ACLs only on `/config` and assume child nodes are protected. ZooKeeper ACLs are not recursive. Also do not revoke legacy admin access before verifying the new admin principal can read, update, and modify ACLs.

If a migration goes wrong, applications may lose permission to read config or fail to delete ephemeral service nodes when sessions change. Keep a rollback plan, back up original ACLs, and execute branch by branch.

## 17. Configuration Refresh Does Not Replace Authorization

Spring Cloud Zookeeper Config loads properties into the Spring Environment at startup. You can send an HTTP POST to the `/refresh` endpoint to request reloading configuration. Namespace watch support details depend on the Spring Cloud Zookeeper version; check the documentation for your release train.

Whether refresh is triggered via HTTP endpoint or watch mechanism, the Curator client still needs `READ` permission on the configuration znodes to be loaded. If ACLs change while the application is running, the next refresh can fail even though initial startup succeeded.

Distinguish:

- `/refresh` reloads the application's property sources.
- Service Discovery tracks instance registration and state.
- Dependency Watcher observes dependency `UP`/`DOWN` status.
- ACLs decide whether ZooKeeper operations are permitted.

Do not treat a service appearing in the registry as proof that it has permission to read config. Do not treat a successful refresh as proof that ACLs for other paths are also correct.

## 18. Testing Read and Write Permissions

Testing must use each workload's exact principal. A test running with an admin account can read and write everything, so it does not prove application permissions are restricted.

| Principal / Operation | Expected Result |
|---|---|
| `order-service` reads `/config/application` | Succeeds if granted shared config |
| `order-service` reads `/config/order-service` | Succeeds |
| `order-service` reads `/config/payment-service` | Denied |
| `payment-service` reads `/config/payment-service` | Succeeds |
| Config Client writes `/config/order-service` | Denied |
| Config publisher updates `/config/order-service` | Succeeds per policy |
| `discovery-reader` lists `/services` | Succeeds |
| `discovery-reader` creates child node in `/services/order-service` | Denied |
| `discovery-order` registers instance under `/services/order-service` | Succeeds |
| `discovery-order` deletes `payment-service` node | Denied |
| Regular workload calls `setACL` | Denied without `ADMIN` |
| Unauthenticated client reads private config node | Denied |

You can use the ZooKeeper CLI or Curator integration tests to verify:

~~~text
getAcl /config
getAcl /config/order-service
getAcl /services
getAcl /services/order-service
~~~

Only accounts with appropriate permissions can view or modify ACLs. Run checks with an admin account to inspect configuration, then re-run read/write operations using each workload principal to confirm actual behavior.

With the digest CLI, `addauth` requires test environment credentials. Never write real passwords into docs, shared scripts, or shell history. When testing via Java, create a Curator client with the proper authorization and exercise `getData`, `getChildren`, `setData`, `create`, and `delete` on the corresponding paths.

## 19. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Curator connects but reading config fails with `NOAUTH` | Client did not send auth info or auth scheme mismatches ACL | Check customizer, server auth provider, and principal |
| Called `authorization` yet node remains publicly readable | Node ACL is still `OPEN_ACL_UNSAFE` | Check `getAcl` and set ACLs on existing nodes |
| Locked down `/config` yet child remains readable | ACLs do not inherit to children | Update ACLs on every child znode |
| Config Client can read another service's config | Shared principal or overly broad `READ` ACL | Separate principals and scope ACLs by application/profile |
| Service registrar cannot create ephemeral node | Missing `CREATE` on parent or proper permission on node | Check ACLs on service root and child paths |
| Service Discovery cannot list instances | Missing `READ` on parent or children | Grant `READ` for the proper registry scope |
| Adding Discovery starter breaks Config permissions | Curator identity/ACL policy covers only one branch | Grant both required permissions or separate clients/identities |
| `setACL` fails with `NOAUTH` | Principal lacks `ADMIN` | Use a dedicated ACL administrator |
| Digest client auth fails when TLS is enabled | Wrong truststore, certificate, or secure port | Check certificate chain, hostname, and port |
| Old apps still read node after migration | New ACLs not applied to all paths or sessions hold old identity | Check entire tree, reconnect clients, and revoke old credentials |
| New nodes get open ACLs | `ACLProvider` not applied to the Curator client creating nodes | Verify customizer runs before client build and check `getAclForPath` |

## 20. Production Checklist

- Configure separate Config and Discovery roots; defaults are `/config` and `/services`.
- Use dedicated principals for config reader, config publisher, discovery reader, and registrar.
- Never let all applications share one broadly privileged credential.
- Enable authentication and TLS for client-server connections.
- Protect quorum traffic and admin interfaces per ZooKeeper guidelines.
- Never use `OPEN_ACL_UNSAFE` for internal configuration or registry nodes.
- Grant exact `READ`/`WRITE`/`CREATE`/`DELETE`/`ADMIN` per znode.
- Remember ACLs do not inherit; set ACLs on every parent, child, and leaf needing protection.
- Use `CuratorFrameworkCustomizer` per your running version's API.
- Configure `ACLProvider` so new znodes receive path-based ACLs.
- Migrate existing ACLs with an admin account and inspect every branch.
- Do not store secrets in shared contexts or service metadata.
- Test denial of reading other services' config and denial of writing other services' registry entries.
- Monitor `NOAUTH`, session reconnects, and ACL errors.
- Maintain credential rotation and ACL rollback procedures.

## 21. Self-Check

1. How does authentication differ from ACLs?
2. Why does calling `addAuthInfo` not automatically protect a znode?
3. Which operations do `READ`, `WRITE`, `CREATE`, `DELETE`, and `ADMIN` control?
4. Why does an ACL on `/config` not automatically protect `/config/order-service`?
5. Which permissions does a Config Client need to read shared and dedicated contexts?
6. Which permissions does a service registrar need on the parent path and ephemeral instance nodes?
7. Why must a workload using both Config and Discovery be reviewed for shared Curator identity?
8. What transport security limitation does digest authentication have?
9. When are SASL/Kerberos or X.509 more suitable than digest?
10. Why should IP ACLs not be the sole authentication mechanism?
11. What is required for existing znodes to receive new ACLs?
12. How can you prove `order-service` cannot read `payment-service`'s configuration?

Set up a staging ZooKeeper ensemble with two Spring Boot applications: `order-service` and `payment-service`. Enable Spring Cloud Zookeeper Config for both; enable Service Discovery for at least one application. Create dedicated identities and set ACLs for `/config/application`, `/config/order-service`, `/config/payment-service`, and `/services`. Test that `order-service` reads its own configuration while being denied reading `payment-service`; test that `discovery-reader` reads the registry but cannot create or delete service nodes. Next, create a new znode to confirm `ACLProvider` applies the expected policy, restart a client to verify authentication, and finally re-inspect ACLs on both parent and child nodes.

## References

- [Spring Cloud Zookeeper — Distributed Configuration and ACLs](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html)
- [Spring Cloud Zookeeper — Service Discovery](https://docs.spring.io/spring-cloud-zookeeper/reference/discovery.html)
- [Spring Cloud Zookeeper — Common Application Properties](https://docs.spring.io/spring-cloud-zookeeper/reference/appendix.html)
- [Apache ZooKeeper — Security](https://zookeeper.apache.org/security/)
- [Apache ZooKeeper — Programmer's Guide and ACLs](https://zookeeper.apache.org/doc/r3.10.0/developer/programmers-guide/access-control-using-acls/)
- [Apache Curator — ACLProvider API](https://curator.apache.org/apidocs/org/apache/curator/framework/api/ACLProvider.html)
- [Spring Cloud Zookeeper 5.1 preview/snapshot — CuratorFrameworkCustomizer](https://docs.spring.io/spring-cloud-zookeeper/reference/5.1-SNAPSHOT/config.html)
