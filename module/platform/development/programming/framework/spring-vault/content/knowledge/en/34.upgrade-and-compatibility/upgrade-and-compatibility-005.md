# Mapping Deprecated Constructors and Methods

## 1. Why Upgrading Spring Vault Is More Than Bumping a Dependency Version

A Java service using **Spring Vault** may initialize `VaultTemplate`, configure `ClientAuthentication`, `SessionManager`, and the HTTP client using examples written years ago. After changing the `spring-vault-core` version, the code might emit `[deprecation]` warnings, fail to compile, or still compile while sending Vault requests with different headers, namespaces, TLS settings, or tokens.

In the **SPRING_VAULT** module, these changes directly affect workload authentication, authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, and error handling. Therefore, you must analyze **each exact deprecated constructor/method signature** and test runtime behavior rather than doing mass find-and-replace across API names.

This lesson uses Spring Vault **3.2.x and 4.1.x** documentation for comparison. As of the 4.1.2 documentation, many APIs accepting `RestOperations` or `RestTemplateBuilder` are marked deprecated starting in **4.1**, while `VaultClient` is the new abstraction introduced in 4.1. For projects running another version, the Javadoc of the **exact compile/runtime JAR** is the source of truth on whether an API exists.

After this lesson, you will be able to:

- Distinguish `@Deprecated`, removed APIs, newly introduced APIs, and non-deprecated behavioral changes.
- Build a comparison table of old vs. new constructors and check the minimum version of each replacement API.
- Migrate `VaultTemplate`, auth methods, token sessions, and namespace/HTTP client configuration safely.
- Identify methods that are *not* deprecated to avoid unnecessary code changes.
- Compile with deprecation warnings enabled and run integration tests with a real workload identity before rollout.

**Principle:** Only mark a migration as “done” when **source code uses supported APIs, connection/auth configs preserve policy, and business flows pass tests**. A “green build” is necessary, not sufficient.

## 2. Concepts to Distinguish Before Editing Code

| Concept | Practical Meaning | Action |
| --- | --- | --- |
| `@Deprecated` on a constructor/method | The API still compiles, yet is no longer recommended and may be removed later. | Read Javadoc `since`, `forRemoval`, and replacement notes; schedule migration. |
| Removed API | The Java compiler no longer finds the class, method, or constructor. | Compare old and new versions plus migration guides; use a replacement that actually exists. |
| New API missing from your current JAR | You copied a 4.1 example into an app running 3.x/4.0. | Do not adopt it until dependencies and the compatible platform are upgraded. |
| Non-deprecated API | Still a valid supported option in that version. | Do not rewrite it solely because a newer overload exists. |
| Unmarked behavioral change | Different JSON mapping, exception types, token sessions, namespaces, or transports. | Write contract/integration tests; do not rely on compiler warnings alone. |
| Deprecation in Spring Framework/Boot | Not necessarily a Spring Vault deprecation. | Check the exact package and version, and consult the BOM/release train. |

**Do not guess removal dates** from a warning alone. Check annotations and Javadocs for your active release; some APIs stay deprecated across several releases while others disappear after one major/minor bump. Never scatter `@SuppressWarnings("deprecation")` broadly just to pass a build without tracking technical debt.

### 2.1. Version Scope in These Examples

The “Spring Vault 3.2.x” and “4.1.x” columns compare **Java APIs**, not HashiCorp Vault server versions. The Spring Vault client, Spring Framework/Boot, Spring Cloud Vault, JDK, Jackson, and the Vault server are **distinct components**.

- A Java class gaining a new constructor does not magically add a new engine/mount to the Vault server.
- A new server does not add Java methods to an already packaged client JAR.
- A Spring Cloud Vault starter may manage `spring-vault-core` via its BOM; do not arbitrarily mismatch their versions.
- Deprecated APIs surface only when code actually invokes an old signature. An app using Spring Cloud Vault auto-configuration may write no constructors directly; check starter release notes instead of adding redundant config code.

## 3. First Step: Identify Which Dependencies Actually Build and Run

In Maven:

~~~bash
# Check the actual resolved spring-vault-core in the dependency graph.
mvn dependency:tree \
  -Dincludes=org.springframework.vault:spring-vault-core

# When checking Spring Cloud Vault or related Spring Framework artifacts:
mvn dependency:tree -Dincludes=org.springframework.cloud:spring-cloud-vault-core
~~~

In Gradle:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-cloud-vault-core \
  --configuration runtimeClasspath
~~~

These commands are for the learner's project; they are **not executed while writing this guide**. Record both `compileClasspath` and `runtimeClasspath` versions if they differ. Inspect BOMs, dependency constraints, and the actual JARs packaged into your image/artifact, not just declared version numbers.

Example migration intake report:

~~~text
build_system             = Maven / Gradle
jdk_version              = <runtime JDK>
spring_framework_version = <resolved version>
spring_boot_version      = <if used>
spring_cloud_vault       = <if used>
spring_vault_core        = <resolved version>
vault_server_version     = <from staging cluster>
vault_edition_namespace  = <if applicable>
client_authentication    = <Kubernetes / AppRole / JWT / token>
http_transport           = <JDK / Apache / Jetty / Reactor Netty>
critical_features        = <KV v2, lease renewal, Transit, PKI, ...>
~~~

Only after building this inventory should you inspect the source and target Javadocs to see which signatures changed.

### 3.1. Enabling Deprecation Warnings During Compilation

Javac supports `-Xlint:deprecation` to emit warnings whenever code calls deprecated APIs.

Maven Compiler Plugin (in an appropriate Maven project):

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <compilerArgs>
      <arg>-Xlint:deprecation</arg>
    </compilerArgs>
  </configuration>
</plugin>
~~~

Gradle Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-Xlint:deprecation']
}
~~~

`-Werror` turns warnings into errors, yet enabling it immediately on a legacy codebase with many warnings can unexpectedly halt builds. Initially, **collect a warning inventory**, classify them, replace required APIs, and only then enforce fail-on-warning policies for new deprecations.

Warnings can originate in application code or third-party libraries. Never modify dependency sources directly; resolve them via upgrades or upstream issues. `javac` may also report removed APIs, binary linkage errors, or framework behavior differences that never appear in deprecation lists.

## 4. Accurate Source of Truth: Javadoc for Your Exact Version

Procedure for each constructor/method:

1. Record the **fully qualified class name** and **full signature** (parameter count and types), not just the method name.
2. Check `deprecated-list.html` for the target version. Read `@Deprecated(since=...)` and replacement guidance.
3. Open the Javadoc of the **class in the target version**; verify that the replacement constructor/method exists and check its `Since` tag.
4. Compare **semantics**: who creates the token, who injects `X-Vault-Token`, default namespaces, TLS, timeouts, exceptions, and lifecycle.
5. Locate dependent callers, beans, and tests; migrate along a single consistent path so legacy and new auth flows do not mix.
6. Compile and test against a **test/staging Vault with realistic mounts and policies**.
7. Record results, risks, and rollback steps; never declare victory solely because IDE strikethroughs disappeared.

For example, `VaultTemplate` has multiple constructors. In Spring Vault 4.1, `VaultTemplate(VaultEndpoint, ClientAuthentication)` is still listed in the Javadoc as **not deprecated**, whereas `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` is **deprecated since 4.1**. They differ in parameter types; do not label the entire `VaultTemplate` class deprecated.

### 4.1. Distinguishing an “API Replacement” Table from Mechanical Scripting

A migration table gives a **starting point**, not something to run a blind rename script against. For instance, moving from `RestOperations` to `VaultClient` can change how tokens/namespaces are injected and how errors are translated; if old code customized `RestTemplate` with interceptors, port that behavior to the right layer rather than pasting the interceptor into a different callback.

## 5. Key Deprecation Table in Spring Vault 4.1

Per the Spring Vault **4.1.x** Javadoc, notable signatures include:

| Legacy API | Status from 4.1 | Replacement / Checkpoints |
| --- | --- | --- |
| `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory)` | Deprecated | Build a `VaultClient` with endpoint/request factory, then construct `VaultTemplate`. |
| `VaultTemplate(VaultEndpoint, ClientHttpRequestFactory, SessionManager)` | Deprecated | `VaultTemplate(VaultClient, SessionManager)`. |
| `VaultTemplate(VaultEndpointProvider, ClientHttpRequestFactory[, SessionManager])` | Deprecated | `VaultClient.Builder.endpoint(...)`, `requestFactory(...)`, and corresponding `VaultTemplate` constructor. |
| `VaultTemplate(RestTemplateBuilder[, SessionManager])` | Deprecated | Prefer `VaultClient`; `RestClientBuilder` remains an interim option for `VaultTemplate`. |
| `AppRoleAuthentication(AppRoleAuthenticationOptions, RestOperations)` | Deprecated | `AppRoleAuthentication(options, VaultClient)`. |
| `KubernetesAuthentication(KubernetesAuthenticationOptions, RestOperations)` | Deprecated | `KubernetesAuthentication(options, VaultClient)`. |
| `JwtAuthentication(JwtAuthenticationOptions, RestOperations)` | Deprecated | `JwtAuthentication(options, VaultClient)`. |
| `AwsIamAuthentication(AwsIamAuthenticationOptions, RestOperations)` | Deprecated | `AwsIamAuthentication(options, VaultClient)`. |
| `ClientCertificateAuthentication(ClientCertificateAuthenticationOptions, RestOperations)` | Deprecated | `ClientCertificateAuthentication(options, VaultClient)`. |
| `CubbyholeAuthentication(CubbyholeAuthenticationOptions, RestOperations)` | Deprecated | `CubbyholeAuthentication(options, VaultClient)`. |
| `LifecycleAwareSessionManager(ClientAuthentication, TaskScheduler, RestOperations)` | Deprecated | `LifecycleAwareSessionManager(auth, scheduler, VaultClient)`. |
| `LifecycleAwareSessionManager(..., RestOperations, RefreshTrigger)` | Deprecated | `LifecycleAwareSessionManager(..., VaultClient, RefreshTrigger)`. |
| `VaultClients.createRestTemplate()` | Deprecated | Create `VaultClient` for the endpoint and use its fluent API or `VaultTemplate` as appropriate. |
| `VaultClients.createNamespaceInterceptor(String)` | Deprecated | `VaultClient.Builder.defaultNamespace(String)` or per-request `namespace(String)`. |
| `RestTemplateBuilder`, `RestTemplateCustomizer` in `org.springframework.vault.client` | Deprecated | `VaultClientCustomizer` or `RestClientCustomizer` depending on the config layer targeted. |
| `AbstractVaultConfiguration.restOperations()` and `getRestTemplateFactory()` | Deprecated | Migrate to `VaultClient` and the new customization mechanism. |
| `VaultTemplate.doCreateRestTemplate(...)`, `doCreateSessionTemplate(...)` | Deprecated | Move subclass customizations to explicit `VaultClient`/HTTP client configuration. |

This table selects APIs with high impact on Spring Vault projects; consult the official list for all providers such as Azure MSI, AWS EC2, GCP, GitHub, Username/Password, `LoginTokenAdapter`, and `AuthenticationStepsExecutor`. Not every overload of a given name is deprecated; always open the exact target-version Javadoc.

**Note:** Spring Vault's `RestClientBuilder` (introduced in 4.0) differs from Spring Vault's older `RestTemplateBuilder`. A `RestTemplateBuilder` from Spring Boot or another package does not automatically inherit the same deprecation status just because of the matching name.

## 6. Example 1: Migrating `VaultTemplate` Constructors to `VaultClient`

Suppose before upgrading, the team managed an HTTP request factory for TLS/timeouts and created a `SessionManager` directly.

**Before (marked deprecated in 4.1):**

~~~java
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

// endpoint, requestFactory, and sessionManager come from configuration.
VaultTemplate template = new VaultTemplate(
        endpoint, requestFactory, sessionManager);
~~~

**After (Spring Vault 4.1+):**

~~~java
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory)
        .build();

VaultTemplate template = new VaultTemplate(client, sessionManager);
~~~

`VaultClient.Builder` provides `endpoint(VaultEndpoint)`, `endpoint(VaultEndpointProvider)`, `requestFactory(ClientHttpRequestFactory)`, and `build()`. The `VaultTemplate(VaultClient, SessionManager)` constructor was introduced in 4.1.

**Do not overlook security while migrating:**

- Preserve verified **TLS truststore/keystore**, timeout, proxy, connection pool, and `ClientHttpRequestFactory` settings; default clients may choose a different HTTP transport depending on classpath.
- Keep `SessionManager` managing tokens/renewals and workload identity per existing architecture; never swap in a root/static token just to test a migration.
- Keep endpoint scheme/host/port/namespace accurate; verify token and namespace headers on real requests without logging credentials.
- Confirm `VaultTemplate` is instantiated once under the expected bean lifecycle so two session managers do not renew tokens concurrently by accident.
- When changing initialization, test `403`, `404`, timeouts, and failover; another API may translate underlying HTTP exceptions differently.

### 6.1. `VaultTemplate` Constructors That Remain Valid

The 4.1 Javadoc also retains:

~~~java
// Still NOT marked deprecated in 4.1.x:
VaultTemplate withAuthentication =
        new VaultTemplate(endpoint, clientAuthentication);

// Used when routing through a Vault Agent that already handles authentication;
// does not attach X-Vault-Token via this constructor:
VaultTemplate agentStyle = new VaultTemplate(endpoint);
~~~

Pick the constructor matching your **actual authentication architecture**. The single-argument `VaultEndpoint` constructor is documented for setups without client-side `ClientAuthentication`, typically a Vault Agent; never assume it is equivalent to constructors accepting `SessionManager`. When custom TLS/mTLS is needed, prefer `VaultClient.builder()` to ensure the right request factory is wired.

**Do not migrate a non-deprecated API merely because the class name appears in the deprecation list under another overload.**

## 7. Example 2: Migrating `AppRoleAuthentication` and `KubernetesAuthentication`

Some projects instantiate auth methods with `RestOperations`/`RestTemplate`. Spring Vault 4.1 deprecates those constructors in favor of `VaultClient`.

**Before (legacy signature pattern):**

~~~java
import org.springframework.web.client.RestOperations;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;

// authOptions and restOperations are preconfigured.
AppRoleAuthentication authentication =
        new AppRoleAuthentication(authOptions, restOperations);
~~~

**After (4.1+):**

~~~java
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.client.VaultClient;

VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .requestFactory(requestFactory)
        .build();

AppRoleAuthentication authentication =
        new AppRoleAuthentication(authOptions, client);
~~~

The replacement signature exists in the Javadoc starting in 4.1. `authOptions` must still specify the right AppRole mount/role and how RoleID/SecretID are obtained; changing the constructor alone does not alter SecretID TTL, num-uses, bound CIDRs, or ACLs. Never hardcode `secret_id` in source code or logs.

For Kubernetes auth, the migration is analogous:

~~~java
import org.springframework.vault.authentication.KubernetesAuthentication;
import org.springframework.vault.authentication.KubernetesAuthenticationOptions;
import org.springframework.vault.client.VaultClient;

// k8sOptions supplies the Vault auth role and ServiceAccount JWT supplier.
KubernetesAuthentication authentication =
        new KubernetesAuthentication(k8sOptions, client);
~~~

**The post-migration goal** is that the auth method still calls `auth/kubernetes/login` on the right mount/namespace and the resulting token carries the same policies and TTL as before. A new constructor compiling cleanly does not prove the service account JWT/audience and Vault role remain valid.

### 7.1. Pairing Migrated Auth with `SessionManager`

Spring Vault 4.1+ example with a managed scheduler bean:

~~~java
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.LifecycleAwareSessionManager;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

// client and authentication are created with the same Vault endpoint/namespace.
SessionManager sessions =
        new LifecycleAwareSessionManager(
                authentication, taskScheduler, client);

VaultOperations vaultOperations =
        new VaultTemplate(client, sessions);
~~~

`LifecycleAwareSessionManager(ClientAuthentication, TaskScheduler, VaultClient)` replaces the `RestOperations` overload starting in 4.1. The session manager must still manage renewals and re-logins properly; never cache `login()` into an immutable token and drop renewal.

When using Spring Cloud Vault auto-configuration, prefer the sessions/clients already configured by the framework instead of creating a redundant session manager. These manual examples target projects with custom JavaConfig.

### 7.2. Reviewing Other Auth Providers

| Auth Class with `RestOperations` Constructor Deprecated in 4.1 | What to Preserve When Moving to `VaultClient` |
| --- | --- |
| `JwtAuthentication` | Issuer/audience, auth role, JWT supplier, and expiration. |
| `AwsIamAuthentication` | IAM role/signing region, STS request, and clock skew. |
| `AwsEc2Authentication` | Identity document, PKCS7/signature, metadata transport. |
| `AzureMsiAuthentication` | MSI token retrieval and instance metadata. |
| `GcpComputeAuthentication` / `GcpIamCredentialsAuthentication` | Credential source and Google token/signature. |
| `ClientCertificateAuthentication` | Client private key, TLS truststore, mTLS identity. |
| `CubbyholeAuthentication` | Single-use wrapping token, `creation_path`, and bootstrap flow. |
| `UsernamePasswordAuthentication` | Role/userpass mount and credential provider. |

Several providers require **both `VaultClient` and `RestClient`** in their new constructors to talk to a cloud metadata service or non-Vault API. For example, per the Javadoc: `AwsEc2Authentication(options, VaultClient, RestClient)` and `AzureMsiAuthentication(options, VaultClient, RestClient)`. Never replace a single `RestOperations` with the same `VaultClient` for both Vault and cloud metadata endpoints; they are separate channels and trust boundaries.

## 8. Example 3: Migrating Namespace Configuration

A Vault Enterprise project may previously have attached an interceptor:

~~~java
// Legacy approach, deprecated as of 4.1.
// Shown only to identify migration targets; do not use in new code:
var namespaceInterceptor =
        VaultClients.createNamespaceInterceptor("team-a");
~~~

Replace it at the client level:

~~~java
import org.springframework.vault.client.VaultClient;

// Default namespace applies when a request does not specify one explicitly.
VaultClient client = VaultClient.builder()
        .endpoint(endpoint)
        .defaultNamespace("team-a")
        .build();
~~~

Or specify the namespace per request with the fluent API:

~~~java
VaultResponse response = client.get()
        .path("secret/data/orders/config")
        .namespace("team-a")
        .token(vaultToken)
        .retrieve()
        .requiredBody();
~~~

The `VaultClient.RequestHeadersSpec.namespace(String)` snippet illustrates a single request; obtain `VaultToken` from authorized workload authentication and never log it. On Community Vault without Enterprise namespaces, do not inject nonexistent `X-Vault-Namespace` headers that could cause errors.

**Never prepend the namespace directly into the path** like `team-a/secret/data/orders/config` if your Vault setup expects namespace headers; keep server namespace boundaries intact. Test at least two permitted environments/namespaces and one negative case with a wrong identity to verify secrets do not cross boundaries.

An old interceptor might also handle extra concerns (tracing, token headers, retries). Move only the **namespace logic** to `defaultNamespace`; audit the remaining concerns separately so timeouts, TLS, or redirect controls are not lost.

## 9. Example 4: `RestTemplateBuilder` and `RestTemplateCustomizer`

Spring Vault 4.1 deprecates these types **in package `org.springframework.vault.client`**:

- `RestTemplateBuilder`,
- `RestTemplateCustomizer`,
- `RestTemplateRequestCustomizer`,
- `RestTemplateFactory`.

Choose replacements by configuration goal:

| What Needs Customizing? | Recommended API in 4.1 |
| --- | --- |
| Endpoint, namespace, default headers, request factory | `VaultClient.Builder`. |
| Shared configuration for Spring Vault's `VaultClient` | `VaultClientCustomizer`. |
| Low-level `RestClient.Builder` tweaks (interceptors, converters where allowed) | `RestClientCustomizer` or `VaultClient.Builder.configureRestClient(...)`. |
| Request initializers for `RestClientBuilder` | `RestClientBuilder.requestInitializers(ClientHttpRequestInitializer...)`. |
| Standalone non-Vault HTTP `RestClient` | Configure using Spring Framework `RestClient` APIs; no need for `VaultClient`. |

Example `VaultClientCustomizer` inside a Spring context with Spring Vault configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.client.VaultClientCustomizer;

@Configuration(proxyBeanMethods = false)
class VaultClientCustomizations {

    @Bean
    VaultClientCustomizer vaultNamespaceCustomizer() {
        return builder -> builder.defaultNamespace("team-a");
    }
}
~~~

The Javadoc notes that `VaultClientCustomizer` beans are applied to the `VaultClient` builder created by `AbstractVaultConfiguration`. **If the app calls `VaultClient.builder()` directly to construct a standalone client, those beans will not apply automatically**; invoke customizers explicitly or build through a shared factory.

When customizing HTTP clients, **never put plaintext `X-Vault-Token` into default header config or request logs**, as runtime tokens must come from auth/session management. Vault connections must verify CA/hostname; never enable `trustAll` to work around migration issues.

### 9.1. Do Not Assume All of `RestTemplate` Was Removed

Deprecating `VaultClients.createRestTemplate()` or `RestTemplateBuilder` inside Spring Vault **does not mean Spring Framework's `RestTemplate` APIs disappeared overnight**. Likewise, `RestClientBuilder` in the Spring Vault package still exists. The 4.1 documentation recommends `VaultClient` for synchronous Vault access, while low-level `RestClient` remains appropriate for libraries needing manual HTTP control.

Verify exact packages, imports, and signatures before opening a migration pull request.

## 10. Example 5: HTTP Client Creation Methods and Error Mapping

**Before (deprecated in 4.1):**

~~~java
// This static helper is deprecated; it does not create a session manager.
RestTemplate oldHttp = VaultClients.createRestTemplate();
~~~

**After (4.1+):**

~~~java
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.support.VaultResponse;

VaultClient client = VaultClient.create(endpoint);

VaultResponse raw = client.get()
        .path("secret/data/orders/config")
        .token(vaultToken)
        .retrieve()
        .requiredBody();
~~~

`VaultClient` is a fluent HTTP client, **not** `VaultTemplate`. Direct `VaultClient` calls must supply an appropriate token/context, whereas `VaultTemplate` with `SessionManager` provides higher-level operations and session integration. For routine KV, Transit, PKI, or lease CRUD, keeping `VaultOperations` is often better than rewriting every HTTP path.

When migrating, watch out for these differences:

- `RestClient`/`RestOperations` throw Spring Web exceptions, whereas `VaultClient` can translate `4xx/5xx` into `VaultClientResponseException`; `VaultTemplate` continues offering exception translation at the abstraction layer.
- KV v2 JSON responses typically nest data under `data.data`, so raw `VaultClient` callers must unwrap it properly or use `opsForKeyValue("secret", KV_2)`.
- `GET database/creds/role` **creates a dynamic credential**; never use it as a health probe just because the new client is convenient.
- Never allow user-supplied paths to construct URIs targeting arbitrary hosts; `VaultTemplate`/`VaultClient` must preserve endpoint scoping and sanitize inputs against path traversal or SSRF.
- Retry policies must respect resource-creating requests (certificate issuance, token wrapping, dynamic secrets): a timeout does not prove the server never processed the request.

If legacy code overrode `VaultTemplate.doCreateRestTemplate(...)`, `doCreateRestClient(...)`, or `doCreateSessionTemplate(...)` to inject interceptors or session tokens, do not preserve those subclass hooks as-is: the 4.1 Javadoc marks them deprecated because session authentication now flows through `VaultClient` rather than those request interceptors. Move that logic to `VaultClient` builder/HTTP client customization and write tests verifying tokens are sent correctly after renewal/re-login.

## 11. Deprecations from Earlier Versions: Transit Sign/Verify Example

Not all deprecations started in 4.1. In Spring Vault **3.2.x**, the Javadoc already marked several methods deprecated since **2.4**:

| Legacy API in 3.2.x | Replacement Noted in Javadoc | Semantics to Verify |
| --- | --- | --- |
| `VaultSignRequest.getAlgorithm()` | `getSignatureAlgorithm()` | RSA signature algorithm, not necessarily the hash algorithm. |
| `VaultSignRequestBuilder.algorithm(String)` | `signatureAlgorithm(String)` | Separate RSA signature choice from hash choice. |
| `VaultSignatureVerificationRequest.getAlgorithm()` | `getSignatureAlgorithm()` | Avoid confusing signature verification mode with digest algorithm. |
| `VaultSignatureVerificationRequestBuilder.algorithm(String)` | `signatureAlgorithm(String)` | Check exact meaning of parameter values. |
| `Policy.BuiltinCapabilities.WRITE` | Use current Vault capabilities such as `create`/`update` per endpoint. | Not a 1-to-1 equivalent; ACLs depend on HTTP method and path. |

**Critical pitfall:** Legacy Javadoc for `algorithm(String)` described values like `sha2-256`, whereas `signatureAlgorithm(String)` for RSA expects `pss` or `pkcs1v15`; `hashAlgorithm(String)` is now where `sha2-256` belongs. Never rename the method while keeping the old argument unchanged without checking the contract.

Example **target code** using the modern builder in Spring Vault:

~~~java
import org.springframework.vault.support.Plaintext;
import org.springframework.vault.support.VaultSignRequest;

// inputBytes is an application-controlled payload, not a loggable secret.
VaultSignRequest request = VaultSignRequest.builder()
        .plaintext(Plaintext.of(inputBytes))
        .hashAlgorithm("sha2-256")
        .signatureAlgorithm("pss")
        .build();
~~~

The value `pss` applies only to compatible RSA keys; if your key type or backend verification requires something else, pick parameters matching your Vault Transit key and policy. Do not test compilation alone: run sign and verify round-trips with the **same key, algorithm, and context** and confirm valid signatures.

Similarly, Spring Vault 3.2 marks `AppIdAuthentication`/`AppIdAuthenticationOptions` deprecated in favor of `AppRoleAuthentication`; that is an **auth method change**, not a 1-to-1 class rename. You must provision an AppRole role, RoleID/SecretID, policies, and TTLs, and re-test bootstrap before changing code.

APIs already removed from a newer Javadoc no longer appear in that version's Deprecated List. So when a method disappears, consult **the older version's Javadoc** for history instead of searching only the latest deprecated list.

## 12. Scanning Source Code by Risk Area

Prioritize scanning by the groups below rather than changing everything at once.

| Area | Signals to Search For | Post-Migration Risk |
| --- | --- | --- |
| `VaultTemplate` initialization | `new VaultTemplate(...)`, `doCreateRestTemplate`, `RestTemplateBuilder` | Loss of TLS, namespace, or token/session customization. |
| Client authentication | `new AppRoleAuthentication(...)`, Kubernetes/JWT/AWS auth, `RestOperations` | Auth login failure, wrong role, different headers/signing. |
| Session/lease lifecycle | `LifecycleAwareSessionManager(...)`, `SecretLeaseContainer` | Missed token/lease renewals, stale credentials. |
| Tenant/namespace | `createNamespaceInterceptor`, `X-Vault-Namespace` | Reading/writing the wrong namespace or 403 errors. |
| KV/Transit/PKI | `opsForKeyValue`, `opsForTransit`, `opsForPki` | Path, key version, TTL, or encryption/certificate behavior changes. |
| Error translation | `VaultException`, `RestClientResponseException`, retry handlers | Treating 403 as network error, retrying side-effecting calls. |
| HTTP configuration | `ClientHttpRequestFactory`, SSL, timeouts, proxies | TLS failures, altered timeouts, or token leaks via redirects/logs. |
| Reactive vs. imperative | `ReactiveVaultTemplate`, `VaultTemplate`, WebClient/RestClient | Blocking the event loop, thread context shifts, wrong client type. |
| Repositories/mapping | `VaultMappingContext`, repository DSL | Keyspace/mapping/version mismatch reading wrong secrets. |

Use your IDE's Find Usages or scoped source analysis across project namespaces. For tricky cases, search fully qualified class names to distinguish Spring Vault APIs from similarly named Spring Boot classes.

**Do not slap `@SuppressWarnings("deprecation")` across an entire package.** If immediate migration is blocked by an external SDK using an old API, document the exact scope, reason, deadline, and regression test, then remove the suppression once that dependency upgrades.

## 13. Behavior-Driven Regression Testing, Not Just Compilation

Minimum test matrix when moving APIs from 3.x/4.0 → 4.1.x:

| Flow | Positive Test | Negative / Failure Test |
| --- | --- | --- |
| Workload auth | AppRole/Kubernetes/JWT login obtains a token with expected policies. | Bad RoleID/SecretID/JWT or insufficient role returns properly classified error. |
| Token lifecycle | `SessionManager` renews/re-logins per TTL without using expired tokens. | Vault outage, revoked token, 403, and bounded retries behave safely. |
| KV v2 | Read `secret/data/orders/config` via `opsForKeyValue(... KV_2)`. | Wrong mount, wrong KV version, or token missing `read` fails cleanly. |
| Transit | Encrypt/decrypt with right key/context and verify signatures if used. | Encrypt-only token cannot decrypt/sign; wrong signature algorithm rejected. |
| PKI | Issue/sign certificate with valid role and expected SAN/TTL/chain. | Wrong role, disallowed SAN, or token missing `update` rejected. |
| Namespace | Default namespace and per-request namespace apply correctly. | Tenant A identity cannot see tenant B or fall back to root unexpectedly. |
| TLS/HTTP | CA/hostname verification, request factory, and timeouts behave as before. | Untrusted server cert, connection reset, and timeouts fail closed. |
| Error mapping | 400/403/404/429/5xx are classified and reported accurately. | Never infinitely retry ACL errors or non-idempotent requests. |
| Dynamic leases | Credentials issued/renewed/rotated and pool picks up new generation. | Expired lease during outage is not cached indefinitely. |
| Response wrapping | Lookup and single-use unwrap with expected `creation_path`. | Already-used or expired wrapping token never yields plaintext. |

Example test using a workload token **rather than a root token**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import static org.junit.jupiter.api.Assertions.*;

class VaultMigrationContractIT {

    private final VaultOperations vault;

    // vault is injected/configured by a test context using a workload identity.
    VaultMigrationContractIT(VaultOperations vault) {
        this.vault = vault;
    }

    @Test
    void kvV2StillReadsExpectedData() {
        VaultResponse response = vault.opsForKeyValue(
                "secret", KeyValueBackend.KV_2)
                .get("orders/config");

        assertNotNull(response);
        assertNotNull(response.getData());
        assertEquals("orders", response.getData().get("service"));
    }
}
~~~

This is a **contract test template**; having JUnit inject `VaultOperations` into the constructor requires appropriate Spring/JUnit wiring (such as `@SpringBootTest` or `@ExtendWith(SpringExtension.class)`, depending on the project) and an existing fixture. Do not treat this snippet as an unwired standalone test.

**Core ACL testing rule:** always run tests with a token holding realistic workload policies; tests running under a root token will miss lost permissions or unintended over-privileging after migration. Test data must be synthetic fixtures, never production secrets.

### 13.1. Comparing Before and After on the Same Contract

For each feature, record these fields (with no secrets):

~~~text
feature         : kv-orders-config
library_before  : <prior spring-vault version>
library_after   : <new spring-vault version>
auth_role       : <workload role>
vault_namespace : <if applicable>
vault_mount     : secret/
http_contract   : KV v2 read orders/config
expected        : data.service=orders, missing key => controlled error
old_test        : PASS / FAIL
new_test        : PASS / FAIL
status          : VERIFIED / BLOCKED / UNKNOWN
~~~

Changing the Vault server version, roles/policies, and Spring Vault client all at once makes root-cause analysis very hard. Keep server/engines/policies fixed while validating the Java client migration first, then test newer server combinations separately with the compatibility suite.

## 14. Resolving Common Migration Errors

| Symptom | Likely Cause | How to Investigate |
| --- | --- | --- |
| `cannot find symbol: VaultClient` | App is not yet on Spring Vault 4.1+, or dependency resolved lower. | Check compile/runtime dependency graphs and version-matched Javadoc. |
| `no suitable constructor for VaultTemplate` | Wrong overload arguments or 4.1 example used on older JAR. | Compare full parameter signatures and imports. |
| `@Deprecated` warnings remain after migration | Remaining legacy callers/helpers, or another constructor is still deprecated. | Compile with `-Xlint:deprecation` and check Find Usages. |
| AppRole/Kubernetes login gets 403 | Changed auth role/path, namespace, or token provider after migration. | Inspect actual login path, identity, and Vault policies. |
| Token renewal fails | `SessionManager` dropped/misconfigured or Vault transport broken. | Check token TTL, scheduler, exceptions, and network path. |
| KV v2 returns 404 | Wrong mount/version, bad `data/` segment, or wrong namespace. | Inventory KV mount, actual API path, and test fixtures. |
| HTTP 403 against root namespace | Namespace interceptor replaced incorrectly; missing/wrong default header. | Check `VaultClient` `defaultNamespace`/per-request namespace and token. |
| `PKIX path building failed` | New request factory/TLS truststore differs from old config. | Check TLS CA/hostname/mTLS and client factory wiring. |
| Transit sign/verify fails | Confused `hashAlgorithm` with `signatureAlgorithm`, or wrong key type. | Check algorithm contract and round-trip sign/verify tests. |
| Error handler misses exceptions | `VaultClient` exception types differ from `RestOperations`. | Check exception hierarchy, status codes, and retry classification. |
| Code builds but service fails to read KV | Wrong server mount, ACL, namespace, or auth role. | Run integration test with workload token, not an admin token. |

Collapsing every exception into a single “Vault unavailable” error is unsafe: `403` indicates policy failure, `400` indicates validation, `404` indicates mount/path issues, and `429/5xx` indicate load or availability issues. Retries must never turn permission errors into an infinite login/renewal loop.

## 15. Safe Rollout and Rollback Workflow

~~~mermaid
flowchart TD
 A["Capture dependency/constructor baseline"] --> B["List deprecations and version-matched replacements"]
 B --> C["Migrate one API group"]
 C --> D["Compile and address warnings"]
 D --> E["Run test-Vault integration tests with workload identity"]
 E --> F{"Both security and lifecycle PASS?"}
 F -->|No| G["Fix or roll back code/config"]
 F -->|Yes| H["Staging with identical server/mounts/policies"]
 H --> I{"Canary and observability PASS?"}
 I -->|No| G
 I -->|Yes| J["Roll out by group and record compatibility manifest"]
~~~

A sound workflow:

1. **Lock the baseline:** runtime dependencies, server/mounts, policies, deprecated API list, and currently passing tests.
2. **Migrate in small batches:** start with client construction and auth/session, then namespace/HTTP customizations, and finally feature-specific logic.
3. **Compile on the exact target JDK/Boot/Cloud release train**, never relying on a local IDE classpath that differs from CI.
4. **Run integration tests covering positive/negative ACLs**, lease/token rotation, KV/Transit/PKI, and failure injection.
5. **Canary:** watch login failures, Vault `403/5xx`, renewal errors, latency, TLS errors, secret read failures, and cache expiration.
6. **Rollback:** keep the previous artifact version, endpoint/namespace/token provider config, and proven fallback path; never roll back by loosening ACLs or disabling TLS.
7. **Record the compatibility map:** source/target APIs, annotations, replacements, test IDs, and verification timestamp.

Avoid combining constructor migrations, PKI issuer changes, KV v2 upgrades, and production server upgrades in a single deployment. Stacking those changes creates too many variables when diagnosing failures.

## 16. Pull Request Review Checklist

- [ ] Verified actual `spring-vault-core` version at both compile and runtime.
- [ ] Deprecation list checked against **exact-version** Javadoc; overloads not conflated.
- [ ] Each legacy constructor has its full signature, replacement, and `Since` version verified.
- [ ] Non-deprecated APIs were not altered unnecessarily just because class names matched.
- [ ] Did not swap `RestOperations` for `VaultClient` while dropping `SessionManager` or workload authentication.
- [ ] TLS CA, hostname verification, timeouts, proxies, namespaces, and request factories remain accurate.
- [ ] No hardcoded `X-Vault-Token`, root tokens, AppRole SecretIDs, or private keys.
- [ ] When replacing `VaultClients.createNamespaceInterceptor`, tested exact tenant/namespace isolation.
- [ ] When updating Transit sign/verify, distinguished signature algorithm from hash algorithm.
- [ ] Spring Cloud Vault/Boot/JDK/Jackson dependencies align with the compatibility matrix.
- [ ] Compiler warnings resolved or responsibly documented; no project-wide suppressions.
- [ ] KV v2, Transit, PKI, token/lease, and negative ACL tests pass against a test Vault.
- [ ] Classified `400/403/404/429/5xx` properly without infinite retries on side-effecting requests.
- [ ] Canary plan, metrics, rollback plan, and approving owner are documented.
- [ ] Reports contain no tokens, passwords, lease credentials, plaintext, or private keys.

## 17. Hands-On Exercise

Suppose a Spring Boot project runs Spring Vault 3.2.x and the team plans to upgrade to an organization-approved 4.1.x release. The codebase contains three snippets:

~~~java
// A. Old VaultTemplate custom transport
VaultTemplate a =
        new VaultTemplate(endpoint, requestFactory, sessions);

// B. Old AppRole authentication
AppRoleAuthentication b =
        new AppRoleAuthentication(options, restOperations);

// C. Transit sign builder from older code
VaultSignRequest c = VaultSignRequest.builder()
        .plaintext(input)
        .algorithm("sha2-256")
        .build();
~~~

Complete these tasks:

1. Cross-check constructors A/B and method C against the 3.2.x and 4.1.x Javadocs; record full `since` tags and replacements.
2. Use `VaultClient.builder().endpoint(endpoint).requestFactory(requestFactory).build()` followed by `VaultTemplate(client, sessions)` for A, preserving all TLS/timeout/namespace settings.
3. Use `new AppRoleAuthentication(options, client)` for B, confirming role/path and credential delivery remain unchanged.
4. For C, **do not** merely rename `algorithm` to `signatureAlgorithm` while keeping `"sha2-256"`. Use `hashAlgorithm("sha2-256")` plus an appropriate signature algorithm (such as `pss` for RSA) matching your Vault Transit key/contract, and test sign/verify.
5. Enable compiler deprecation warnings, run tests with a workload token, and exercise `403` (missing ACL), wrong namespace, token renewal, and TLS failures.
6. Record a `VERIFIED/BLOCKED/UNKNOWN` results table with dependency versions and test evidence, excluding all secret values.

**Key insight:** A/B are **constructor/transport** migrations, while C is a **method migration with parameter-semantics risk**. Automated find-and-replace tools cannot verify that these two migration types preserve security equivalence.

## 18. Self-Assessment Questions

1. How does a deprecated API differ from a removed API, and why do you need Javadocs for both old and new versions?
2. Is `VaultTemplate(VaultEndpoint, ClientAuthentication)` deprecated in Spring Vault 4.1.x? Why must you never infer its status from other overloads?
3. Why must moving from `VaultTemplate(endpoint, requestFactory, sessions)` to `VaultTemplate(client, sessions)` verify TLS, timeouts, and namespaces?
4. Which constructor replaces `AppRoleAuthentication(options, RestOperations)` in 4.1?
5. What lifecycle does `LifecycleAwareSessionManager` manage, and what breaks if it is omitted during migration?
6. Which two APIs replace `VaultClients.createNamespaceInterceptor`?
7. At what customization level do `VaultClientCustomizer` and `RestClientCustomizer` differ?
8. Why does deprecating `RestTemplateBuilder` in Spring Vault not mean Spring Framework's `RestTemplate` disappears everywhere?
9. When migrating `.algorithm("sha2-256")` on Transit sign requests, why is `signatureAlgorithm("sha2-256")` suspect?
10. Why does compiling cleanly against `VaultClient` not prove Vault server roles/ACLs and KV mounts are correct?
11. Which failure tests should accompany a migration from `RestOperations` to `VaultClient`?
12. If Spring Cloud Vault already auto-configures `VaultTemplate`, should you create a second client/session manager just to “use the new API”?
13. Why can't you deduce the Vault server version from the application's `spring-vault-core` version?
14. What evidence should a solid migration review record to guarantee safe rollback?

## References

- [Spring Vault 4.1.x — Official Deprecated API List](https://docs.spring.io/spring-vault/reference/api/java/deprecated-list.html)
- [Spring Vault 4.1.x — VaultTemplate Constructors and Methods](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html)
- [Spring Vault 4.1.x — VaultClient](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html)
- [Spring Vault 4.1.x — VaultClient.Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.Builder.html)
- [Spring Vault — Vault Client Access, Comparing RestClient/VaultClient/VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault 4.1.x — AppRoleAuthentication Constructors](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [Spring Vault 4.1.x — KubernetesAuthentication Constructors](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesAuthentication.html)
- [Spring Vault 4.1.x — LifecycleAwareSessionManager Constructors](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Spring Vault 4.1.x — AbstractVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractVaultConfiguration.html)
- [Spring Vault 4.1.x — VaultClientCustomizer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientCustomizer.html)
- [Spring Vault 3.2.x — Deprecated APIs (Comparing Older APIs)](https://docs.spring.io/spring-vault/docs/current/api/deprecated-list.html)
- [Spring Vault 4.1.x — VaultSignRequestBuilder Signature/Hash Algorithms](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultSignRequest.VaultSignRequestBuilder.html)
- [Spring Vault — Dependencies and Version Compatibility](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
- [Spring Vault — Release Notes and Artifacts](https://github.com/spring-projects/spring-vault/releases)
