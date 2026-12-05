# RepositoryMethodContext and RepositoryMetadataAccess in Supported Versions

A shared repository fragment may need to know which repository is calling it. For example, the same search fragment is composed into both `ProductRepository` and `ArticleRepository`, yet each repository must query a different index. Looking only at the fragment's implementation object, the application might not know the domain type of the current call.

In Spring Data Commons versions that support them, `RepositoryMethodContext` provides the context of the repository call, while the `RepositoryMetadataAccess` marker interface indicates that a fragment needs access to that metadata. Together, these two APIs let a fragment reuse repository information without forcing every repository to duplicate the implementation.

This lesson belongs to the **Repository fragments** chapter of **Spring Data Commons**, focusing on metadata and fragment composition. Querying, persistence, auditing, or search capabilities of individual data stores remain governed by their corresponding modules and technologies.

## 1. Prerequisite: actual dependencies must support the feature

Do not apply this example merely because a project has a dependency named Spring Data. Distinguish the library name from the set of APIs actually provided by the version in use.

The types used in this lesson are:

```java
org.springframework.data.repository.core.RepositoryMethodContext
org.springframework.data.repository.core.support.RepositoryMetadataAccess
org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport
```

The explicit configuration path in this lesson also requires the `setExposeMetadata(true)` API on the corresponding version's repository factory bean.

If your IDE or compiler cannot find these types or methods, first check the actual Spring Data Commons version managed in the project. In Spring Boot applications, check the Spring Data version selected by Boot's dependency management; do not assume the library version equals the Boot version.

Do not create an interface of the same name yourself to silence import errors. An application-defined marker will not cause Spring Data infrastructure to recognize the metadata requirement. Nor should you swap out a single Spring Data artifact to another version while ignoring compatibility across the entire library suite.

This lesson does not bind the feature to a fixed list of version numbers. The prerequisite is that your running dependency set provides these APIs and activation mechanism. If a project lacks the feature yet, pass the domain type or index configuration explicitly to collaborators instead of assuming context always exists.

## 2. Two APIs serving two distinct roles

| Component | Role | What NOT to mistake it for |
| --- | --- | --- |
| `RepositoryMethodContext` | Allows reading metadata of the current repository call | An object holding all business data or entire persistence state |
| `RepositoryMetadataAccess` | Marker for a fragment implementation needing metadata | An annotation, context class, or direct metadata reader API |
| `RepositoryMetadata` | Describes the repository, such as repository interface, domain type, and ID type | Complete mapping of table, collection, index, or tenant names |
| `RepositoryFactoryBeanSupport#setExposeMetadata` | Configures the factory to expose metadata for the created repository | A setting automatically applied to every application-created object |

Example accessing basic metadata during a valid call:

```java
import java.lang.reflect.Method;

import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.RepositoryMethodContext;

RepositoryMethodContext context = RepositoryMethodContext.getContext();
RepositoryMetadata repository = context.getRepository();

Class<?> repositoryInterface = repository.getRepositoryInterface();
Class<?> domainType = repository.getDomainType();
Class<?> idType = repository.getIdType();
Method method = context.getMethod();
```

Each variable has a distinct meaning:

- `repositoryInterface` indicates the repository type described by the metadata.
- `domainType` is the repository's domain type, such as `Product`.
- `idType` is the identifier type declared by the repository, such as `Long`.
- `method` describes the method of the current call as resolved by the infrastructure.

If `ProductRepository` returns a projection or DTO from a method, the repository's domain type may still be `Product`. Do not use `getDomainType()` to replace per-method return type analysis.

Similarly, `method.getDeclaringClass()` may be a superinterface or fragment interface. Do not assume it always equals the final repository interface; to get the repository interface, use repository metadata.

## 3. Why is metadata not exposed by default?

To supply the context of the current call, the infrastructure must attach and manage invocation state around repository calls. This work adds overhead. Therefore, metadata exposure is disabled by default and must be enabled when needed.

The typical execution flow is:

```text
Caller
   |
   v
Repository proxy with metadata exposure enabled
   |
   +-- Set up context for the current call
   |
   v
Fragment implementation
   |
   +-- RepositoryMethodContext.getContext()
   +-- Read domain type / repository interface / method
   +-- Execute fragment logic
   |
   v
Call finishes; call context is cleared or restored
```

Metadata here is scoped to an in-progress call. It is not a global registry where any bean can ask "what was the most recent repository."

Merely adding a dependency containing `RepositoryMethodContext` does not enable exposure. Calling `getContext()` alone does not instruct the infrastructure to populate context for that call either.

## 4. Fragment-friendly activation: implementing the marker

In versions supporting the marker mechanism, the fragment implementation can implement `RepositoryMetadataAccess`:

```java
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class SearchFragmentImpl
        implements SearchFragment, RepositoryMetadataAccess {

    // Constructor and fragment methods.
}
```

`RepositoryMetadataAccess` is a marker interface: there is no business method to implement to "return metadata." The infrastructure detects the marker on the fragment implementation and enables exposure for repositories whose composition requires metadata.

Place the marker on the implementation actually used by Spring Data. Another class implementing the marker that is not composed into the repository will not provide context to calls entering the active fragment.

Nor should you force the business interface `SearchFragment` to expose this infrastructure detail to every consumer. Placing the marker on the implementation expresses that reading metadata belongs to how the fragment is implemented.

The marker mechanism keeps metadata requirements attached to the fragment. However, once a repository enables exposure due to containing this fragment, do not assume infrastructure overhead occurs strictly at the single `getContext()` line in the fragment.

## 5. Complete conceptual example: search fragment using domain type to pick an index

Suppose the application has two domain types, `Product` and `Article`, along with repositories managed by the appropriate storage module. The external search service uses two indexes:

| Domain type | Search index |
| --- | --- |
| `Product` | `catalog-products` |
| `Article` | `editorial-articles` |

The snippets below illustrate the types needed for the fragment. Each public type lives in its own Java file. Entities, data store connections, search backend, and repository scan configuration must be provided by the application.

### 5.1. Fragment contract and search hit result

```java
import java.util.List;

public interface SearchFragment {
    List<SearchHit> searchIndex(String text);
}
```

```java
public record SearchHit(String id, String title) {
}
```

The example returns a dedicated search result type so the fragment does not need to cast metadata from `Class<?>` to `Class<T>`. The domain type is used to choose the index, not to claim search results are entities managed by a persistence context.

### 5.2. Separating the search client and index selection rules

```java
import java.util.List;

public interface SearchClient {
    List<SearchHit> search(String indexName, String text);
}
```

```java
public interface IndexNameResolver {
    String indexNameFor(Class<?> domainType);
}
```

These are two application-defined abstractions, not built-in Spring Data Commons APIs. `SearchClient` is implemented using the search technology chosen by the application. `IndexNameResolver` manages the mapping from domain type to index.

Do not default to `domainType.getSimpleName().toLowerCase()` as the real index name. Two classes in different packages can share the same simple name, and index names may need to follow a system-specific convention.

Example explicit mapping configuration:

```java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class SearchIndexConfiguration {

    @Bean
    IndexNameResolver indexNameResolver() {
        Map<Class<?>, String> indexes = Map.of(
                Product.class, "catalog-products",
                Article.class, "editorial-articles"
        );

        return domainType -> {
            String indexName = indexes.get(domainType);
            if (indexName == null) {
                throw new IllegalArgumentException(
                        "No search index configured for " + domainType.getName()
                );
            }
            return indexName;
        };
    }
}
```

### 5.3. Implementation reading context inside the fragment call

```java
import java.util.List;
import java.util.Objects;

import org.springframework.data.repository.core.RepositoryMethodContext;
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class SearchFragmentImpl
        implements SearchFragment, RepositoryMetadataAccess {

    private final SearchClient client;
    private final IndexNameResolver indexNameResolver;

    public SearchFragmentImpl(
            SearchClient client,
            IndexNameResolver indexNameResolver) {
        this.client = client;
        this.indexNameResolver = indexNameResolver;
    }

    @Override
    public List<SearchHit> searchIndex(String text) {
        Objects.requireNonNull(text, "text must not be null");

        RepositoryMethodContext context = RepositoryMethodContext.getContext();
        Class<?> domainType = context.getRepository().getDomainType();
        String indexName = indexNameResolver.indexNameFor(domainType);

        return client.search(indexName, text);
    }
}
```

There are three key points in this implementation:

1. Context is retrieved inside the method invoked by the repository proxy, not during bean initialization.
2. The domain type is read per invocation, not stored in a field representing every repository.
3. After resolving the index, the fragment passes concrete values to the client. The client does not need to know `RepositoryMethodContext` exists.

The `Impl` postfix in `SearchFragmentImpl` follows the default convention for discovering fragment implementations. The project's package layout and discovery configuration must allow Spring Data to recognize the right implementation; if changing the postfix or registering fragments differently, follow that configuration.

### 5.4. Composing the same contract into two repositories

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>, SearchFragment {
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface ArticleRepository
        extends CrudRepository<Article, String>, SearchFragment {
}
```

When called through properly configured repository proxies:

```java
productRepository.searchIndex("spring");
// SearchClient receives indexName = "catalog-products".

articleRepository.searchIndex("spring");
// SearchClient receives indexName = "editorial-articles".
```

The fragment reads metadata of the repository currently calling it. It does not need a branch checking repository bean names and should not store the domain type from the first call for subsequent calls.

### 5.5. Context does not alter data store capabilities

The call to `SearchClient` in the example is application logic. It does not mean every CRUD repository automatically gains a search engine, or that Spring Data Commons executes full-text queries itself for every store.

If using JPA, MongoDB, or another store, entity mappings, transactions, and persistence APIs still follow their corresponding modules. If auditing or projections are needed, check the capabilities and configuration of the module in use as well.

## 6. Explicit activation via the repository factory bean

In some cases, an application wants to configure exposure at the factory level instead of relying on marker detection. In versions providing the supporting API, you can use a `BeanPostProcessor` to call `setExposeMetadata(true)`.

The example below targets only the repository with bean name `productRepository`:

```java
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport;

@Configuration(proxyBeanMethods = false)
class RepositoryMetadataConfiguration {

    @Bean
    static BeanPostProcessor exposeProductRepositoryMetadata() {
        return new BeanPostProcessor() {

            @Override
            public Object postProcessBeforeInitialization(
                    Object bean, String beanName) {
                if ("productRepository".equals(beanName)
                        && bean instanceof RepositoryFactoryBeanSupport<?, ?, ?> factory) {
                    factory.setExposeMetadata(true);
                }
                return bean;
            }
        };
    }
}
```

The bean name in the example is an application configuration condition. If the project customizes repository bean naming, use the actual name; do not assume every repository for a domain type shares this name.

The `@Bean` method is declared `static` to register the post-processor without prematurely instantiating the enclosing configuration class. The processor sets the property before the factory bean finishes initializing the repository.

This is an alternative configuration approach or one tailored to specific application needs. For the example fragment that already implements the marker and runs on infrastructure supporting it, you do not need to add a post-processor just to re-enable the same capability.

If enabled solely via the processor above, `ArticleRepository` is not automatically enabled just for using the same fragment type. Without the marker, the exposure scope must cover every repository that genuinely needs context. You can broaden the repository selection condition intentionally.

Avoid removing the name condition and applying it to all factory beans just because one fragment needs metadata. Expanding exposure scope should accompany a concrete need, as it affects every repository call within that scope.

## 7. When there is no valid context

`RepositoryMethodContext.getContext()` requires active invocation metadata to be exposed. When no current context exists, the API throws `IllegalStateException`; it does not return a default repository for the application to continue with.

| Where context is read | What to watch out for |
| --- | --- |
| Inside a fragment invoked through a repository proxy with exposure enabled | This is the primary usage path in the example |
| Fragment constructor | No repository call is being processed yet |
| `@PostConstruct` method | Bean initialization is not a business repository invocation |
| Unit test calling `new SearchFragmentImpl(...)` directly | Does not pass through the repository proxy, so the marker does not create context |
| Arbitrary service calling `getContext()` before calling the repository | Context for the upcoming repository call does not exist yet |
| Task running on another thread | Does not automatically inherit the context of the thread calling the repository |

Do not handle missing-context errors by silently falling back to a default index. With a fragment shared across multiple domain types, that fallback can send queries to the wrong place. If the design must also work without going through a repository, pass an explicit dependency or parameter to the shared logic.

### 7.1. Do not read context once and cache it in a field

The following design gets data scoping wrong:

```java
// Wrong: bean initialization does not supply a repository call context.
private final Class<?> domainType = RepositoryMethodContext.getContext()
        .getRepository()
        .getDomainType();
```

Deferring the assignment to "the first call" does not fix the full problem either. If the same implementation serves multiple repositories, that field can retain the domain type from a previous call.

If you need to cache domain-type-to-index resolution, cache keyed by an appropriate key such as `Class<?>`, ensuring the cache structure is concurrency-safe. Do not cache a call context and reuse it for another call.

### 7.2. Context describes the current call, not every outer call

If a fragment calls another repository, code inside the second repository call must be understood according to the context active at that location. Do not read context deep in the stack to infer the entire chain of prior repository calls.

If you need to trace a business chain or correlation ID, use a mechanism designed for that purpose. Metadata of one repository invocation is not a record of the entire call chain.

## 8. Thread boundaries and asynchronous processing

Repository context is bound to the call execution scope and the infrastructure's context management mechanism. Do not assume it automatically propagates to an executor, `CompletableFuture`, `@Async` method, or deferred reactive stage executed later.

An error-prone idea:

```java
// Do not rely on repository context automatically appearing inside this task.
executor.execute(() -> {
    Class<?> domainType = RepositoryMethodContext.getContext()
            .getRepository()
            .getDomainType();
    // ...
});
```

A cleaner organization reads the needed information while still inside the valid call, then passes the resolved value into subsequent work:

```java
// Run inside a fragment call that has a valid context.
Class<?> domainType = RepositoryMethodContext.getContext()
        .getRepository()
        .getDomainType();
String indexName = indexNameResolver.indexNameFor(domainType);

// Task uses only explicitly resolved data.
executor.execute(() -> client.search(indexName, text));
```

The snippet only illustrates passing data across a thread boundary; it does not replace the synchronous return contract of `SearchFragment.searchIndex` in the earlier example. If a real API needs to return asynchronous results, design the return type, executor, and error handling separately.

Nor should you take the existence of `RepositoryMethodContext` to mean an arbitrary reactive pipeline will retain this context across every operator. Exposing invocation metadata is not synonymous with Reactor Context propagation or extending metadata lifetime across deferred execution.

## 9. Which metadata should drive which decisions?

### 9.1. Domain type serves per-entity configuration selection

The domain type fits selecting a pre-declared configuration, such as a search index or per-domain processing strategy. As in the example, mapping `Product.class` to `catalog-products` is an application decision.

Do not equate the domain type with a table, collection, or index name. Those names may live in storage module mapping metadata or separate configuration rather than being guaranteed by `RepositoryMetadata.getDomainType()`.

### 9.2. Repository interface serves repository contract identification

Repository interface metadata can help diagnose where a fragment is being used or select a per-repository configuration. However, if configuration depends only on the domain type, using the domain type directly is usually more maintainable than comparing repository name strings.

### 9.3. Method provides call information

`context.getMethod()` supplies the reflective `Method` object, which can be useful for diagnostic logging or analyzing method contracts. When inspecting annotations, generics, inherited methods, or bridge methods, account for corresponding reflection and method-resolution rules; do not assume every annotation is directly present on an arbitrary `Method`.

This API does not automatically supply generated SQL statements, execution plans, persistence contexts, user identities, or the current tenant. Business parameters such as the `text` string are still received through fragment method parameters.

In particular, repository metadata is not authorization proof. Choosing an index by domain type does not replace checking data access permissions or application tenant conditions.

## 10. Verifying the example at two layers

### 10.1. Testing pure logic without context

`IndexNameResolver` and `SearchClient` are explicit collaborators, so they can be tested independently without creating a repository proxy. For example, verify `Product.class` maps to the right index, unconfigured domains fail clearly, and the client receives the expected index name when called.

This separation keeps most logic free from direct coupling to a context that exists only during an active repository call.

### 10.2. Integration tests must go through the repository proxy

To prove the marker and exposure actually work, invoke repositories created by Spring Data inside a test context matching the store. Directly creating the implementation with `new` cannot verify that the infrastructure recognizes the marker.

You can use a fake `SearchClient` in test configuration:

```java
SearchClient fakeClient = (indexName, text) ->
        java.util.List.of(new SearchHit("demo", indexName));
```

After registering the fake client in place of the real client per your project's test configuration style, the assertions to verify are:

```java
assertEquals(
        "catalog-products",
        productRepository.searchIndex("spring").get(0).title()
);

assertEquals(
        "editorial-articles",
        articleRepository.searchIndex("spring").get(0).title()
);
```

`assertEquals` in the example is an assertion from a testing framework such as JUnit. Repositories still require entity mappings and storage module configuration; the fake search client only removes the dependency on an external search backend.

Also verify:

- Alternating calls to both repositories does not leak the domain type from the previous call.
- A repository with an unmapped domain is rejected clearly.
- The chosen configuration path actually enables exposure: marker or factory configuration.
- Calling logic requiring context outside a repository invocation is not mistaken for a valid usage path.

If you want to verify that exposure is off by default, use a separate test repository without the marker and not enabled via factory configuration. Simply removing the marker from one class while a global configuration still enables exposure does not test the default state.

## 11. Diagnosing common errors

| Symptom | Cause to inspect | How to address |
| --- | --- | --- |
| Cannot import APIs | Actual version lacks the types being used | Inspect dependency set; use explicit design if unsupported |
| `getContext()` throws `IllegalStateException` | Exposure not enabled or called outside a valid invocation | Check marker, factory configuration, and proxy call path |
| Marker added, yet context is still missing | Marker sits on an uncomposed class, or fragment called directly | Confirm which implementation the repository uses |
| Processor fails to enable the intended repository | Bean name condition mismatch or processor not registered | Inspect configuration scope and actual factory bean |
| Both repositories query the same index | Domain type or index name cached into a shared field | Read metadata per invocation, map by explicit domain key |
| Domain type present, yet wrong table or collection selected | Equating Commons metadata with store mapping | Use the storage module's actual mapping API or configuration |
| Asynchronous task loses context | Assuming context propagates automatically across threads | Read needed value inside invocation and pass it explicitly |

When diagnosing, separate three questions: does the version include the API, does the repository enable exposure, and does the code run inside the right repository call. Fixing one question does not automatically resolve the other two.

## 12. Practice exercise

In a project with a version supporting the feature and a configured store:

1. Create `SearchFragment` and an implementation implementing `RepositoryMetadataAccess`.
2. Compose the fragment into two repositories with different domain types.
3. Use an explicit resolver and fake search client to confirm each repository selects the right index.
4. Alternate calls between both repositories several times to detect accidental metadata caching in shared state.
5. Isolate a test configuration without the marker, then enable exposure for only one repository via a factory post-processor; explain why the other repository is not enabled by that configuration.
6. Try calling the implementation directly outside the repository proxy and explain the missing-context error.
7. If offloading work to an executor, pass the resolved index into the task instead of calling `getContext()` inside the task.

The goal is using metadata within its proper scope: the fragment declares the need, the repository factory provides context when enabled, and the implementation reads only the in-progress invocation's information. Decisions regarding querying, persistence, and mapping continue to belong to application abstractions and the corresponding data modules.