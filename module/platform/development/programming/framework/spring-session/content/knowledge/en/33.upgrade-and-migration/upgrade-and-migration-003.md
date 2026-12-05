# Servlet `javax`, `jakarta`, and Container Compatibility Requirements

When upgrading Spring Session across Spring Framework and Spring Boot generations, a critical change is moving from the Servlet API using the `javax.servlet.*` package to `jakarta.servlet.*`. This is a namespace change at the bytecode and Java type level, not a simple rename in configuration. A filter compiled against `javax.servlet.Filter` cannot substitute for a filter expecting `jakarta.servlet.Filter`, even though the two interfaces share nearly identical names and roles.

Spring Session sits directly on top of the Servlet API in traditional web applications. `SessionRepositoryFilter`, request/response wrappers, cookie resolvers, and other integrations must be compiled for the exact namespace provided by the container. Therefore, you must upgrade Spring Boot, Spring Framework, Spring Session, Spring Security, the Servlet API, test libraries, and the Servlet container in sync. Changing only the Spring Session dependency or updating imports in a few classes is usually not enough.

## 1. Why `javax.servlet` and `jakarta.servlet` Are Not Binary Compatible

Before Jakarta EE 9, the Servlet API used the `javax.servlet` package. Starting with Jakarta EE 9, Jakarta EE APIs moved to the `jakarta.*` package, including Servlet. The following two types are two completely different Java types:

```java
// Legacy Servlet ecosystem
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
```

```java
// Jakarta Servlet ecosystem
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
```

A class declaring `implements javax.servlet.Filter` does not implement `jakarta.servlet.Filter`. The JVM distinguishes the two types by their full binary name, including the package. Therefore, the old class cannot be registered as a Jakarta filter just because the interface name looks the same.

Common errors when mixing namespaces:

- `ClassNotFoundException` or `NoClassDefFoundError` for `javax/servlet/...` or `jakarta/servlet/...`.
- `ClassCastException` when the classloader sees two APIs or two incompatible types.
- Filter/listener initialization failures because the container does not recognize the interface the class implements.
- Compile errors due to method signatures using request/response types from the wrong namespace.
- Deployment errors when a WAR carries a Servlet API incompatible with the container.

There is no automatic mechanism that turns a `javax.servlet.Filter` into a `jakarta.servlet.Filter` at runtime. This is a compatibility boundary that must be resolved at the dependency and artifact level.

## 2. Spring Ecosystem Transition Milestones

The namespace transition is tied to framework generations:

| Component | `javax.servlet` Generation | `jakarta.servlet` Generation |
|---|---|---|
| Spring Framework | 5.x | 6.x and later |
| Spring Boot | 2.x | 3.x and later |
| Spring Session | 2.x | 3.x and later |
| Spring Security | 5.x | 6.x and later |
| Servlet API | `javax.servlet.*` | `jakarta.servlet.*` |

This table illustrates the primary namespace boundary and does not replace the official compatibility matrix of each release. You must verify the Java baseline, Spring Boot BOM version, Spring Session, Spring Security, and container for your specific release. Spring Boot 3 requires Java 17 or higher; newer Spring Framework/Spring Session versions also have their own runtime requirements.

A Spring Boot 2/Spring Framework 5 application typically belongs to the `javax` Servlet ecosystem. A Spring Boot 3/Spring Framework 6 application belongs to the Jakarta Servlet ecosystem. Do not pick a Spring Session version independently from the Spring Boot BOM; use supported dependency management to avoid pulling in mismatched modules.

## 3. Servlet Container Compatibility

The container must implement the same Servlet API generation that the application was compiled to use. Examples of common container lines:

| Container Line | Servlet Namespace/API | Notes |
|---|---|---|
| Tomcat 9 | `javax.servlet`, Servlet 4.0 | Suitable for Java EE 8/Servlet 4 applications |
| Tomcat 10.0 | `jakarta.servlet`, Servlet 5.0 | Beginning of the Jakarta EE 9 line |
| Tomcat 10.1 | `jakarta.servlet`, Servlet 6.0 | Jakarta EE 10 line |
| Jetty 10 | `javax.servlet`, Servlet 4.0 | Generation prior to Jakarta namespace |
| Jetty 11 | `jakarta.servlet`, Servlet 5.0 | Jakarta EE 9 era |
| Jetty 12 | Has separate EE environments | Select the matching EE8/EE9/EE10/EE11 environment per application and Jetty version |
| Undertow 2.2 line | Primarily `javax.servlet` / EE8 | Verify specific distribution and dependencies |
| Undertow 2.3 line | Jakarta namespace | Verify the Servlet/Jakarta EE level supported by the specific release |

Do not rely solely on container version numbers. Verify the Servlet specification the container actually provides and Spring Boot's support matrix. For embedded servers, the Spring Boot BOM usually manages the appropriate container version. For external containers, the deployment team must ensure the installed server is compatible with the WAR.

### Note on the Tomcat Migration Tool

Tomcat provides a tool to help convert legacy applications to the Jakarta namespace in certain migration scenarios. Bytecode/configuration conversion tools can be useful as a transitional step, but they do not replace upgrading source code, dependencies, tests, and the build pipeline. Do not treat a WAR transformed at deployment time as a long-term solution if internal libraries still belong to the legacy or unsupported ecosystem.

## 4. Spring Session Filters Must Match the Servlet API

In a Servlet application, Spring Session registers `SessionRepositoryFilter` to wrap requests/responses and replace the container's `HttpSession` with sessions stored in Redis/JDBC or another repository.

This filter must implement the `Filter` interface from the corresponding namespace. If a Jakarta application pulls in a Spring Session module compiled against `javax.servlet`, the filter cannot be properly registered by the Jakarta container.

Related components must also be aligned:

- `SessionRepositoryFilter` and request/response wrappers.
- `HttpSessionIdResolver` or `CookieSerializer`.
- Custom Servlet filters, listeners, and `ServletContainerInitializer`.
- Spring Security filter chain and `SecurityContextRepository`.
- MVC infrastructure, multipart support, and error/async dispatch.
- Test utilities creating mock requests, responses, sessions, and filter chains.

Spring Boot normally auto-configures Spring Session when the dependency and store are detected. When an application has custom filter registrations or deploys a WAR externally, verify that the filter is actually registered and check its ordering. The Spring Session filter must wrap the request before components that need to access `HttpSession`, typically before the Spring Security filter chain.

## 5. Choosing the Right Dependencies and Avoiding Mixed APIs

For applications using Spring Boot, prefer the appropriate starter and BOM instead of manually specifying individual library versions. General Maven example:

```xml
<!-- Application on Spring Boot 3 / Jakarta Servlet -->
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
```

Or using the JDBC repository:

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-jdbc</artifactId>
</dependency>
```

The examples omit the version because Spring Boot dependency management should manage compatible versions. For projects not using Boot, choose Spring Session/Spring Framework/Spring Security/Servlet API versions according to the official matrix.

Do not add both `javax.servlet-api` and `jakarta.servlet-api` to the same application expecting them to be interchangeable. Do not package a Servlet API implementation inside a WAR when the container must provide that API. In Maven, the API dependency is typically declared `provided` if needed at compile time while provided by the container at runtime; the exact setup depends on the packaging type and build plugins.

## 6. Inspecting the Dependency Tree

When encountering namespace errors, first identify which artifacts pull the Servlet API and Spring Session onto the classpath.

With Maven:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=javax.servlet:javax.servlet-api
mvn dependency:tree -Dincludes=jakarta.servlet:jakarta.servlet-api
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency servlet-api --configuration runtimeClasspath
```

Check:

- Are both `javax.servlet-api` and `jakarta.servlet-api` unexpectedly present?
- Which generation does the Spring Session module belong to?
- Do Spring Framework and Spring Security share the same namespace generation?
- Which Servlet API does the embedded/external container provide?
- Does an older dependency bring along filters/listeners based on `javax.servlet`?
- Is the Servlet API improperly packaged inside the WAR or fat JAR?

Do not inspect only directly declared dependencies. An older logging library, security adapter, or legacy framework can pull in the old API transitively at runtime.

## 7. Do Not Replace Every `javax` with `jakarta`

A common migration mistake is running a search-and-replace for every `javax.` string in the source code. Not every package starting with `javax` belongs to Jakarta EE.

Several Java SE APIs retain the `javax` namespace, such as:

- `javax.crypto.*`
- `javax.net.*`
- `javax.sql.*`
- `javax.naming.*`
- `javax.management.*`
- `javax.xml.*`

Only migrate APIs whose namespaces were moved by Jakarta EE, such as Servlet, Persistence, Validation, JAX-RS, CDI, JMS, and related Jakarta EE APIs. Verify each import and dependency. Do not change `javax.sql.DataSource` to `jakarta.sql.DataSource`; Java SE continues to provide `javax.sql.DataSource`.

### Example Filter Migration

Before:

```java
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletException;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
```

After:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
```

However, if the class also uses `javax.sql.DataSource`, that import remains unchanged. Update imports according to the packages/APIs that actually moved, rather than performing an indiscriminate global replace.

## 8. Custom Filters, Listeners, and Servlet Configuration

Application classes may directly depend on the Servlet API:

- `Filter`, `FilterChain`, `FilterConfig`.
- `HttpServletRequest`, `HttpServletResponse`, `HttpSession`.
- `HttpSessionListener`, `HttpSessionAttributeListener`.
- `ServletContextListener` and `ServletContext`.
- `AsyncContext`, `AsyncListener`, and dispatcher types.
- `ServletContainerInitializer` and registration APIs.

All referenced imports, method signatures, annotations, and classes must use the same namespace. For instance, a listener using `javax.servlet.http.HttpSessionListener` cannot be registered by a Jakarta container as `jakarta.servlet.http.HttpSessionListener`.

Also check declarative configurations:

- `web.xml` namespace/schema and version.
- `@WebFilter`, `@WebListener`, `@WebServlet`.
- `FilterRegistrationBean` and servlet initializers.
- `ServletContextInitializer` in Spring Boot.
- Older web libraries bundling filters or listeners.

The absence of `web.xml` does not mean there are no Servlet API dependencies; annotations and auto-configuration still rely on the corresponding API.

## 9. Embedded Container vs. External Container Compatibility

### Embedded Container

With executable JARs, Spring Boot typically packages embedded Tomcat/Jetty/Undertow according to its managed dependencies. When upgrading Boot, upgrade alongside the BOM and do not override the container independently without a verified compatibility reason.

Check startup logs, the dependency tree, and integration tests that actually start the server. A test that only creates an `ApplicationContext` may miss filter registration issues in the Servlet container.

### External Container and WAR

For WARs deployed into external Tomcat/Jetty:

- The container must support the Servlet namespace/version required by the WAR.
- The container's Servlet API must not be shadowed by a different API version in `WEB-INF/lib`.
- Web dependencies must be packaged with the proper scope.
- `SpringBootServletInitializer` and servlet initializers must be compatible with the Boot version.
- Verify context path, filter mappings, listeners, and error/async dispatch after deployment.

A WAR that runs on Tomcat 9 will not run on Tomcat 10.1 simply by swapping the server. The old WAR still references `javax.servlet` in bytecode and must be rebuilt/migrated for Jakarta.

## 10. Spring Session and Persisted Session Data Across Migration

Moving from `javax.servlet` to `jakarta.servlet` is an API change at the web layer. Session data in Redis/JDBC is a separate compatibility concern. Having two applications read the same cookie or point to the same Redis does not guarantee they can read the same serialized attributes.

Points to evaluate:

- Do Spring Session 2.x and 3.x share the same internal format/configured serializer?
- Do the principal or `SecurityContext` contain classes whose package or version changed?
- Do session attributes store application classes or Servlet API classes?
- Can old and new nodes run simultaneously during a rolling deployment?
- Can old sessions be kept until TTL expiration, or must they be invalidated/migrated?
- Do the cookie name, domain, path, and resolver remain the same?

### Do Not Store Servlet Objects in the Session

Do not store `HttpServletRequest`, `HttpServletResponse`, `ServletContext`, `FilterConfig`, or container-dependent objects in the session. These objects are not durable user data and should not be serialized. If old sessions previously contained application classes depending on `javax.servlet`, switching namespaces can cause deserialization to fail.

### Session ID Cookies May Match While Payloads Remain Incompatible

Cookies are HTTP headers, so the cookie name and ID string can remain unchanged across an upgrade. However, the new application will only find the session if the repository namespace/schema and ID resolver are compatible; next, it must also deserialize the attributes. An old session may exist in Redis yet be unreadable by the new code.

Do not treat a cookie still being sent as proof that session migration succeeded. Test post-deployment requests with real cookies and session payloads created by the old version.

## 11. Phased Upgrade Strategy

A safe migration generally separates API/container upgrades from session schema changes when possible.

1. **Inventory:** Identify Boot, Framework, Security, Session, Java, Servlet API, container, and direct dependencies.
2. **Build migration:** Convert Jakarta-related source imports, update dependencies and plugins per the BOM.
3. **Compile/test:** Fix filters/listeners/initializers and test utilities; avoid global replace on all `javax`.
4. **Container validation:** Start with a compatible Jakarta container and verify filter registration.
5. **Session compatibility:** Test serializers, principals, `SecurityContext`, and attributes written by the previous version.
6. **Rollout plan:** Decide between rolling deployment, blue/green, drain, or a maintenance window.
7. **Data strategy:** Keep compatible readers, migrate sessions, or perform controlled invalidation.
8. **Production verification:** Monitor deserialization errors, session-not-found rates, login rates, and repository failures.

If old and new versions cannot run on the same container or have incompatible session data, blue/green or a maintenance window may be safer than a rolling deployment. Never let `javax` nodes and `jakarta` nodes serve traffic together without proving repository, cookie, and payload compatibility.

## 12. Blue/Green and Rolling Deployments

With blue/green, two clusters run independently during the transition period. You can:

- Point the new cluster to a separate Redis namespace/schema and require re-login when switching traffic.
- Share a single store only after proving format, classpath, and session semantics compatibility.
- Drain requests on the old cluster, wait for sessions to expire, or proactively invalidate them per policy.
- Retain the ability to roll traffic back without forcing the old version to read incompatible new payloads.

With rolling deployments, old and new nodes run concurrently. This is only safe if neither API namespace conflicts in its own infrastructure and session data is read/written compatibly. Because `javax.servlet` and `jakarta.servlet` cannot share a single Servlet container instance as the same API, deployment may require two separate pools/containers during transition.

## 13. Testing Container Compatibility

Do not verify compilation alone. Run the application on the exact target container.

A testing checklist:

1. Start the embedded/external container at the planned version.
2. Confirm the application context initializes with no `NoClassDefFoundError` for the Servlet API.
3. Confirm `SessionRepositoryFilter` is registered exactly once.
4. Confirm the filter sits before the Spring Security filter chain.
5. Create a session and verify the cookie is issued as configured.
6. Send a subsequent request and reload attributes from Redis/JDBC.
7. Test login, `SecurityContext`, logout, and session ID rotation.
8. Test redirects, error dispatch, and async dispatch if used by the application.
9. Test custom listeners/initializers.
10. Deploy an actual WAR if production uses an external container.

MockMvc is useful for MVC and security flows, but it does not replace tests that boot the Servlet container. Tests must exercise real filter registration and real repositories to catch namespace/runtime errors.

## 14. Testing Session Compatibility Across Upgrades

Create session fixtures with the old build and read them with the new build:

- Sessions containing standard strings/numbers/collections.
- Sessions containing custom DTO principals.
- Sessions containing `SecurityContext` and `GrantedAuthority`.
- Sessions with attributes added/renamed/retyped.
- Sessions written using the actual production serializer.
- Old sessions nearing TTL expiration and newly created sessions.

Confirm the new application can read the data or execute the defined fallback. If deserialization fails, log and handle the specific session without granting requests access based on unreadable data.

### Testing Rollback

If the new build writes payloads the old build cannot read, rolling back the binary may cause new sessions to fail. Rollback tests must check data written during the upgrade window and whether the old reader can handle it. If not, the rollback plan must include invalidating/migrating sessions or reverting to the old store namespace, rather than merely swapping the application image.

## 15. Common Errors When Mixing Namespaces

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| `NoClassDefFoundError: javax/servlet/Filter` | Old artifact running on a Jakarta container | Upgrade dependencies/build to Jakarta or use a compatible javax container |
| `NoClassDefFoundError: jakarta/servlet/...` | Jakarta artifact running on a javax container | Choose a Jakarta container or build for the older generation |
| Filter not registered | Filter implements wrong-namespace interface or registration error | Check type signatures, filter registration, and ordering |
| `ClassCastException` between Servlet API types | Mixed-namespace APIs or duplicate classloaders | Remove conflicting API dependencies and check classloader/container |
| Compile fails on `HttpServletRequest` | Inconsistent `javax`/`jakarta` imports | Fix imports for the target API and check related libraries |
| WAR runs embedded but fails externally | Container provides different Servlet API or WAR packaged wrongly | Test on the actual external container and check dependency scopes |
| Old sessions fail to deserialize | Attribute/principal classes or serializer changed | Compatibility fixtures, converters, drain/invalidate |
| Requests succeed but no shared session | Filter/repository not configured or different cookie/store | Check filter, resolver, namespace, and store |

## 16. Diagnostic Runbook When Deployment Fails

When the application fails to start or sessions fail after migration:

1. Record Boot/Framework/Session/Security/JDK/container versions of both the artifact and the environment.
2. Find the first root cause in startup/deploy logs, not just wrapper exception lines.
3. Inspect the dependency tree and artifact contents for `javax.servlet`/`jakarta.servlet` references.
4. Identify the Servlet API provided by the container versus the API packaged inside the WAR/JAR.
5. Check `SessionRepositoryFilter` and filter ordering.
6. Send a test request and verify cookies and repository load/save.
7. If failures occur only with old sessions, check the serializer and attribute classpath.
8. If rollback is required, determine whether the old build can read newly written data.
9. Choose controlled invalidation/drain/migration if session formats are incompatible.
10. Monitor classloading errors, deserialization errors, session-not-found, and re-login rates after recovery.

Do not fix errors by adding both Servlet APIs to runtime. That usually hides the root cause and can create unpredictable classloading conflicts.

## 17. Pre-Release Checklist

- Lock in the Java baseline and Spring Boot BOM.
- Select Spring Framework, Spring Session, and Spring Security from the same namespace generation.
- Confirm the Servlet API of the embedded/external container.
- Verify the container version and corresponding Jakarta EE environment.
- Remove legacy `javax.servlet` dependencies from Jakarta runtimes.
- Avoid mistakenly replacing Java SE `javax.*` packages.
- Migrate filter, listener, initializer, and test imports belonging to Jakarta EE.
- Check Servlet API dependency scopes and WAR contents.
- Confirm `SessionRepositoryFilter` is registered exactly once in the right order.
- Test cookies, Redis/JDBC session round-trips, login, logout, and async/error dispatch.
- Test old session fixtures, principals, and `SecurityContext` through the real serializer.
- Have a plan for draining, invalidating, migrating, and rolling back session data.
- Monitor classloading errors, deserialization errors, and re-login rates after rollout.

Moving from `javax.servlet` to `jakarta.servlet` is a binary compatibility change across the entire Servlet stack. Spring Session, Spring Security, custom filters, test libraries, and the container must share the same namespace; an older API cannot substitute for the Jakarta API through configuration changes alone. Upgrade via the BOM, inspect the dependency tree, deploy on the right container, and test the real filter/session lifecycle. At the same time, treat serialized session data as a separate contract: the cookie ID may remain identical while old principals or attributes still fail to deserialize. The rollout plan must address both API compatibility and existing session data.
