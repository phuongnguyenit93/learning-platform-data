# Impersonation, `UserSelectionProvider`, and Environment Limits

In a multi-tenant application, each tenant may have its own Neo4j account with different read/write privileges. If you create a physical `Driver` per account, the application has to manage multiple connection pools and multiple connection configurations. Neo4j supports **user impersonation**: the application authenticates with one technical account and then asks Neo4j to execute a session under the privileges of another user. Spring Data Neo4j (SDN) integrates this mechanism through `UserSelection`, `UserSelectionProvider`, and the corresponding transaction managers and clients.

`UserSelectionProvider` decides which Neo4j user will be impersonated for a transaction. The provider can derive the identity from Spring Security, map a tenant, or return a fixed user. To work correctly, the provider must be configured consistently across `Neo4jClient` and `Neo4jTransactionManager`; for reactive applications, use `ReactiveUserSelectionProvider`, `ReactiveNeo4jClient`, and `ReactiveNeo4jTransactionManager`.

## 1. What Problem Does Impersonation Solve?

Suppose an application manages data for three tenants: `tenant_alice`, `tenant_bob`, and `tenant_carol`. A technical account `app_service` opens the connection to Neo4j. When Alice's request arrives, the application asks Neo4j to run the query with the privileges of `tenant_alice`; Bob's request uses `tenant_bob`.

```mermaid
flowchart TD
    A[Spring application] --> B[Driver using app_service]
    B --> C{UserSelectionProvider}
    C -->|Alice's request| D[Impersonate tenant_alice]
    C -->|Bob's request| E[Impersonate tenant_bob]
    C -->|Carol's request| F[Impersonate tenant_carol]
    D --> G[Neo4j authorization for tenant_alice]
    E --> H[Neo4j authorization for tenant_bob]
    F --> I[Neo4j authorization for tenant_carol]
```

Queries still travel over the same `Driver` and physical connection pool. Neo4j applies the impersonated user's privileges to that session/query. The technical account does not need to know each tenant's password, though it must hold permission to impersonate the target users.

Impersonation is not logging in with the target user's password. The technical account remains the authenticated principal; Neo4j applies the selected user's roles and privileges to the execution context. This reduces the number of Drivers that need to be managed in certain multi-tenant architectures.

## 2. Distinguishing `UserSelectionProvider` and `DatabaseSelectionProvider`

The two providers answer two different questions:

| Provider | Question | Selection Type |
| --- | --- | --- |
| `DatabaseSelectionProvider` | Which database does the query run against? | `DatabaseSelection` |
| `UserSelectionProvider` | Which Neo4j user's privileges does the query run under? | `UserSelection` |
| `ReactiveDatabaseSelectionProvider` | Which database in a reactive flow? | `Mono<DatabaseSelection>` |
| `ReactiveUserSelectionProvider` | Which user in a reactive flow? | `Mono<UserSelection>` |

For example, selecting the `tenant_graph` database and impersonating user `tenant_alice` are two independent decisions. A user may have privileges on one database and none on another. `UserSelectionProvider` does not auto-create databases, auto-grant permissions, or replace database selection.

If a session does not explicitly specify a database, the Neo4j Driver may resolve the impersonated user's home database when the session is first used. When the application knows the target database, configure database selection explicitly to avoid depending on each user's home database.

## 3. SDN APIs

Impersonation APIs were introduced in SDN 6.2:

- `UserSelection` is a value object describing the user to be used.
- `UserSelection.connectedUser()` requests using the user that owns the physical connection.
- `UserSelection.impersonate("username")` requests impersonating the user with that name.
- `UserSelectionProvider` is an imperative functional interface; `getUserSelection()` returns `UserSelection`.
- `ReactiveUserSelectionProvider` is the reactive counterpart; `getUserSelection()` returns `Mono<UserSelection>`.

Example static provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.UserSelection;
import org.springframework.data.neo4j.core.UserSelectionProvider;

@Configuration(proxyBeanMethods = false)
public class Neo4jUserSelectionConfiguration {

    @Bean
    UserSelectionProvider userSelectionProvider() {
        return () -> UserSelection.impersonate("tenant_alice");
    }
}
```

This provider always chooses `tenant_alice`, which fits a fixed service-to-service application. For multi-tenant applications, choose dynamically based on the authenticated identity.

If impersonation is not needed, you can return `UserSelection.connectedUser()` or use `UserSelectionProvider.getDefaultSelectionProvider()` to keep the Driver's authenticated user.

## 4. Dynamically Selecting a User from Spring Security in Imperative Applications

In MVC/imperative applications, Spring Security typically stores `Authentication` in `SecurityContextHolder`. The provider can read the current principal and map it to a Neo4j username:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.data.neo4j.core.UserSelection;
import org.springframework.data.neo4j.core.UserSelectionProvider;

@Configuration(proxyBeanMethods = false)
public class Neo4jImpersonationConfiguration {

    @Bean
    UserSelectionProvider userSelectionProvider() {
        return () -> {
            Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

            if (authentication == null
                    || !authentication.isAuthenticated()
                    || authentication instanceof AnonymousAuthenticationToken) {
                throw new AccessDeniedException("An authenticated user is required");
            }

            String neo4jUsername = resolveNeo4jUsername(authentication);
            return UserSelection.impersonate(neo4jUsername);
        };
    }

    private static String resolveNeo4jUsername(Authentication authentication) {
        // Map authenticated application identity to an allowlisted Neo4j user.
        // Do not accept an arbitrary username from a request parameter or header.
        return "tenant_" + authentication.getName();
    }
}
```

`resolveNeo4jUsername(...)` is only a mapping illustration. A real system should look up a controlled mapping between the application principal and the Neo4j user. If no valid mapping exists, reject the request instead of falling back to a broad-privilege user.

Never take the impersonated username directly from a query parameter, arbitrary cookie, or client-supplied header. If a client can send `X-Tenant-User: admin`, it could attempt to impersonate an account outside its tenant. Identity must come from an authenticated token/session and a server-side policy determining which tenants the principal is allowed to access.

## 5. Configuring SDN Without Spring Boot

With plain Spring configuration, register a `UserSelectionProvider` bean in the same application context as the imperative SDN infrastructure:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.UserSelection;
import org.springframework.data.neo4j.core.UserSelectionProvider;

@Configuration(proxyBeanMethods = false)
public class Neo4jUserSelectionConfig {

    @Bean
    UserSelectionProvider userSelectionProvider() {
        return () -> UserSelection.impersonate("tenant_alice");
    }
}
```

The `Driver`, `Neo4jClient`, and transaction manager beans are configured in the standard plain SDN way; the provider adds user selection to the context. In real applications, fetch the technical account credentials from a secret manager or protected environment variables; never commit passwords to source code.

With reactive config without Boot, provide `ReactiveUserSelectionProvider` in the context alongside `AbstractReactiveNeo4jConfig` and `@EnableReactiveNeo4jRepositories`. Example static provider:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveUserSelectionProvider;
import org.springframework.data.neo4j.core.UserSelection;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jUserSelectionConfig {

    @Bean
    ReactiveUserSelectionProvider reactiveUserSelectionProvider() {
        return () -> Mono.just(UserSelection.impersonate("tenant_alice"));
    }
}
```

Do not use an imperative provider for reactive repositories.

## 6. Imperative Spring Boot Configuration

Spring Boot can manage different SDN versions. Per the SDN guide, in Boot configuration you should explicitly configure `Neo4jClient` and `Neo4jTransactionManager` so both receive `UserSelectionProvider`. Declaring only the provider bean without wiring it into the client and transaction manager can leave part of your queries running under the physical connection user.

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.UserSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class Neo4jImpersonationBootConfiguration {

    @Bean
    Neo4jClient neo4jClient(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider,
        UserSelectionProvider userSelectionProvider
    ) {
        return Neo4jClient.with(driver)
            .withDatabaseSelectionProvider(databaseSelectionProvider)
            .withUserSelectionProvider(userSelectionProvider)
            .build();
    }

    @Bean
    PlatformTransactionManager transactionManager(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider,
        UserSelectionProvider userSelectionProvider
    ) {
        return Neo4jTransactionManager.with(driver)
            .withDatabaseSelectionProvider(databaseSelectionProvider)
            .withUserSelectionProvider(userSelectionProvider)
            .build();
    }
}
```

Both beans use the same `Driver`, the same `DatabaseSelectionProvider`, and the same `UserSelectionProvider` instance. If the application has no dynamic database selection, you can use the default provider or fixed database configuration appropriate for your architecture. When replacing Boot's default beans, verify that `Neo4jTemplate`, repositories, and transaction annotations actually wire to this custom client and manager.

## 7. Reactive Impersonation

In a WebFlux application, do not read `SecurityContextHolder` imperatively because a reactive request can switch threads. Retrieve the security context via `ReactiveSecurityContextHolder` and return `Mono<UserSelection>`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.data.neo4j.core.UserSelection;
import org.springframework.data.neo4j.core.ReactiveUserSelectionProvider;
import reactor.core.publisher.Mono;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jUserSelectionConfiguration {

    @Bean
    ReactiveUserSelectionProvider reactiveUserSelectionProvider() {
        return () -> ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .filter(authentication -> authentication.isAuthenticated())
            .filter(authentication -> !(authentication instanceof AnonymousAuthenticationToken))
            .map(authentication -> UserSelection.impersonate(
                resolveNeo4jUsername(authentication.getName())
            ))
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("An authenticated user is required")
            ));
    }

    private static String resolveNeo4jUsername(String applicationUsername) {
        return "tenant_" + applicationUsername;
    }
}
```

A reactive provider must not block waiting for the security context. If you need to call an asynchronous tenant-mapping service, compose it into `Mono<UserSelection>` inside the provider rather than calling `.block()`.

### Reactive Spring Boot Configuration

Just as in the imperative setup, pass the same provider to both `ReactiveNeo4jClient` and `ReactiveNeo4jTransactionManager`:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.data.neo4j.core.ReactiveUserSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.ReactiveTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jImpersonationBootConfiguration {

    @Bean
    ReactiveNeo4jClient reactiveNeo4jClient(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider,
        ReactiveUserSelectionProvider userSelectionProvider
    ) {
        return ReactiveNeo4jClient.with(driver)
            .withDatabaseSelectionProvider(databaseSelectionProvider)
            .withUserSelectionProvider(userSelectionProvider)
            .build();
    }

    @Bean
    ReactiveTransactionManager reactiveTransactionManager(
        Driver driver,
        ReactiveDatabaseSelectionProvider databaseSelectionProvider,
        ReactiveUserSelectionProvider userSelectionProvider
    ) {
        return ReactiveNeo4jTransactionManager.with(driver)
            .withDatabaseSelectionProvider(databaseSelectionProvider)
            .withUserSelectionProvider(userSelectionProvider)
            .build();
    }
}
```

This is the configuration for reactive applications. Never pair the imperative `UserSelectionProvider` with `ReactiveNeo4jClient` or `ReactiveNeo4jTransactionManager`.

## 8. Keeping User Selection Consistent Within a Transaction

SDN requires the same `UserSelectionProvider` instance to be shared by `Neo4jClient` and `Neo4jTransactionManager`. During a managed transaction, SDN checks whether the client call's user selection matches the user active for the transaction.

For example, a transaction starts when the security context selects `tenant_alice`. If code inside that same transaction switches the security context to `tenant_bob` and calls `Neo4jClient`, the user selection no longer matches. The call may be rejected because a Neo4j transaction cannot switch the impersonated user mid-flight.

Therefore:

- Select the user once from the request/use-case identity before starting the transaction.
- Keep the security context and tenant context stable throughout the entire transaction.
- Never change the tenant in the middle of a `@Transactional` service method.
- If you need to act on behalf of two tenants, run two independent transactions with two clear contexts.
- In reactive flows, keep the tenant/user context in the Reactor Context and do not spawn an independent subscription outside the pipeline.

## 9. Granting the `IMPERSONATE` Privilege in Neo4j

Impersonation requires the `IMPERSONATE` DBMS privilege on the technical account. Administrators can grant permission for a specific list of users instead of allowing impersonation of every user:

```cypher
CREATE ROLE appImpersonator;

GRANT IMPERSONATE (tenant_alice, tenant_bob)
ON DBMS TO appImpersonator;

GRANT ROLE appImpersonator TO app_service;
```

In this example, `app_service` is only permitted to impersonate `tenant_alice` and `tenant_bob`. Do not grant `IMPERSONATE (*)` if the application only needs a restricted set of users.

Once impersonation succeeds, data operations are checked against the target user's roles and privileges. Grant database/graph privileges to tenant users according to the principle of least privilege. The impersonate privilege itself does not grant graph read or write permissions to the target user.

Some DBMS administration commands have restrictions when executed as an impersonated user. Impersonation is not a way to turn an application account into an administrator; administrative operations require an appropriate principal and administrative privileges.

## 10. Using the Neo4j Java Driver Directly

Without SDN providers, the Neo4j Java Driver lets you configure impersonation on `SessionConfig`:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public String findDocumentTitle(Driver driver, String documentId) {
    SessionConfig config = SessionConfig.builder()
        .withDatabase("tenant_graph")
        .withImpersonatedUser("tenant_alice")
        .build();

    try (Session session = driver.session(config)) {
        return session.executeRead(tx -> tx.run("""
                MATCH (d:Document {documentId: $documentId})
                RETURN d.title AS title
                """, java.util.Map.of("documentId", documentId))
            .single()
            .get("title")
            .asString());
    }
}
```

The Driver uses the technical account's credentials when creating the session and then impersonates the specified user. The technical account must have permission to impersonate that user. This approach works for raw Driver code; in SDN applications, prefer providers so repositories, clients, and transaction managers all follow one unified user selection policy.

## 11. Version and Environment Limits

Impersonation depends on server version, driver version, and edition/deployment:

| Component | Requirement |
| --- | --- |
| Spring Data Neo4j | `UserSelection` and providers available since SDN 6.2 |
| Self-managed Neo4j server | Neo4j Enterprise 4.4 or later |
| Neo4j Java Driver | 4.4.0 or later; choose a version compatible with the SDN/Spring Boot BOM rather than mechanically downgrading a newer driver to 4.4 |
| Cluster | All servers must support Neo4j 4.4+ and communicate over Bolt 4.4+ |
| Aura | Current documentation lists AuraDB Business Critical and Virtual Dedicated Cloud |
| Neo4j Community / Aura Free / Aura Professional | Lacks the impersonation/RBAC DBMS privileges required for this feature |

If your environment is Neo4j Community, a local developer instance, or an unsupported Aura tier, `UserSelection.impersonate(...)` will not work as expected. Check your edition/tier before designing an architecture that relies on impersonation.

If impersonation cannot be used:

- Use a separate Driver with each user/tenant's credentials if the count is small and connection lifecycles are well-managed.
- Use Neo4j Driver session-level auth tokens when managing sessions directly; SDN's `UserSelectionProvider` does not replace auth token issuance.
- Use a shared database with application-layer tenant isolation if that is an approved choice, while carefully enforcing every query and access control.
- Consider upgrading to an edition/tier that supports RBAC when database-level data isolation is needed.

## 12. Constraints When Combining Database Selection and Impersonation

In a multi-database system, a transaction needs both selections to be consistent:

```mermaid
flowchart TD
    A[Authenticated request] --> B[Resolve tenant identity]
    B --> C[DatabaseSelectionProvider]
    B --> D[UserSelectionProvider]
    C --> E[Neo4jTransactionManager]
    D --> E
    E --> F[Neo4jClient / Repository]
    F --> G[Query on database as selected user]
```

For example:

- `DatabaseSelectionProvider` returns `DatabaseSelection.byName("tenant_a_db")`.
- `UserSelectionProvider` returns `UserSelection.impersonate("tenant_a_user")`.

Both providers should derive from the same authenticated tenant context. If the selected database belongs to tenant A while the user is tenant B, Neo4j applies B's privileges to database A; this can cause access-denied errors or create cross-tenant access risks if privileges are overly broad.

Never derive database names by concatenating strings from an unauthenticated request. Map the tenant ID to both the database and the Neo4j username using controlled server-side data. SDN does not auto-create a database per tenant; databases and users must be provisioned beforehand.

## 13. Testing Impersonation

Integration tests should verify the target user's actual privileges, not only that the provider returns the expected string:

1. Create two Neo4j users with different roles, such as `tenant_reader` with read-only access and `tenant_writer` with write access.
2. Grant `app_service` the privilege `IMPERSONATE (tenant_reader, tenant_writer)`.
3. Call a repository or client with a provider returning `UserSelection.impersonate("tenant_reader")`; verify read queries succeed and write queries are rejected.
4. Switch context to `tenant_writer` in a new transaction; verify write operations are permitted.
5. Verify an open transaction cannot change user selection mid-flight.
6. Verify database selection and user selection always belong to the same tenant.
7. Verify anonymous/unauthenticated requests are rejected.

Tests on Neo4j Community cannot validate impersonation because that server edition does not support the feature. Use a Neo4j Enterprise test environment or an appropriate Aura tier for integration tests.

## 14. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Impersonation privilege error | Technical account lacks `IMPERSONATE` on DBMS | Grant privilege for the required user or user list |
| Feature unsupported | Server is Community or older than 4.4 | Use Enterprise 4.4+ or an alternative auth strategy |
| Provider exists, yet queries still run as technical user | Provider not wired into both client and transaction manager | Configure the same provider instance in both places |
| Transaction reports user selection mismatch | Provider returns a different user within the same transaction | Keep tenant/security context stable throughout the transaction |
| Repository and `Neo4jClient` have different privileges | Two components use different providers or managers | Share the same provider and Driver |
| Reactive request impersonates the wrong user | Reading `SecurityContextHolder` inside a reactive flow | Use `ReactiveSecurityContextHolder` and `ReactiveUserSelectionProvider` |
| Impersonated user cannot access database | Target user lacks privileges on the selected database | Grant appropriate database privileges or choose the right database |
| Health check fails even though business queries work | Health indicator uses the technical account and default database | Configure health check for appropriate permissions/database or write a custom health contributor |
| User has overly broad access | Granted `IMPERSONATE (*)` or arbitrary principal mapping | Allowlist users, apply least privilege, and use server-side mapping |

## 15. Implementation Checklist

1. Confirm the server edition/tier supports impersonation.
2. Use SDN 6.2+ and Neo4j Java Driver 4.4+ compatible with the server.
3. Create a technical account with authentication rights and only the required `IMPERSONATE` privileges.
4. Grant separate database/graph privileges to each target user.
5. Create `UserSelectionProvider` or `ReactiveUserSelectionProvider` according to your application model.
6. Obtain identity from the authenticated security context, never from arbitrary request input.
7. Use the same provider instance in `Neo4jClient` and the transaction manager.
8. Combine with `DatabaseSelectionProvider` if dynamic database selection is needed.
9. Keep user/database selection stable throughout the entire transaction.
10. Integration-test read/write privileges and user/database mismatch scenarios.

## Conclusion

`UserSelectionProvider` allows SDN to select the Neo4j user to impersonate per transaction; the imperative `UserSelectionProvider` returns `UserSelection`, while `ReactiveUserSelectionProvider` returns `Mono<UserSelection>`. The provider must be configured consistently across `Neo4jClient` and the transaction manager so that all operations within a transaction execute under a single security context. `DatabaseSelectionProvider` remains a separate mechanism for selecting the database. Impersonation requires Neo4j Enterprise 4.4+ and Driver 4.4+, along with the `IMPERSONATE` DBMS privilege on the technical account; on Aura, a supported tier is required. Map users from authenticated identities, restrict privileges via an allowlist, and test real permissions before deploying multi-tenant workloads.

## References

- [Spring Data Neo4j 8.1.2 FAQ — User impersonation](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.1.2 API — `UserSelectionProvider`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/UserSelectionProvider.html)
- [Spring Data Neo4j 8.1.2 API — `ReactiveUserSelectionProvider`](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/ReactiveUserSelectionProvider.html)
- [Spring Data Neo4j 8.1.2 API — `UserSelection`](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/UserSelection.html)
- [Spring Data Neo4j 8.1.2 API — `Neo4jTransactionManager.Builder`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.Builder.html)
- [Spring Data Neo4j 8.2.0 API — `ReactiveNeo4jClient.Builder`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.Builder.html)
- [Neo4j Java Driver 6.x API — `SessionConfig.Builder.withImpersonatedUser`](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/SessionConfig.Builder.html)
- [Neo4j Operations Manual — DBMS `IMPERSONATE` privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-impersonate-privileges/)
