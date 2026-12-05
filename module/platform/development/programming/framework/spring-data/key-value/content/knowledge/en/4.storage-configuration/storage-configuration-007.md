# Configuring Multiple Templates and Scoping Repositories

In the **SPRING_DATA_KEY_VALUE** module, `KeyValueTemplate` is the template-level operations class over a `KeyValueAdapter`, while repositories provide the API to save and query entities according to the Spring Data model. When an application has multiple data groups, you may need to configure multiple templates or isolate each repository group into its own package.

This design ensures that each repository group uses its intended data store and configuration. For example, an application can separate catalog data from audit data, or let a business module's repositories use a dedicated adapter. Understand the three configuration layers clearly: the **template** defines how operations are performed, the **adapter** determines where data is stored, and the **repository scan scope** determines which repository interfaces are registered.

## 1. Relationship Between Template, Adapter, Keyspace, and Repository

A `KeyValueTemplate` operates through a `KeyValueAdapter`. The adapter executes storage operations; the template provides the operations API and converts objects using the mapping context. Configured repositories use the template referenced in the repository configuration.

```mermaid
flowchart TB
    PR[ProductRepository] --> PT[productKeyValueTemplate]
    AR[AuditRepository] --> AT[auditKeyValueTemplate]
    PT --> PA[Product MapKeyValueAdapter]
    AT --> AA[Audit MapKeyValueAdapter]
    PA --> PM[(Product Map store)]
    AA --> AM[(Audit Map store)]
```

In the diagram, the two adapters are independent instances. If each adapter is created with `new MapKeyValueAdapter()`, data is kept in two separate Map regions. This configuration is useful for illustrating two independent data stores within the same process.

The concepts have different scopes:

- **Template:** provides the operations API and uses the configured adapter.
- **Adapter:** connects operations to a specific storage structure, such as an in-memory Map.
- **Keyspace:** groups data by keyspace name within an adapter. An entity can declare its keyspace with `@KeySpace`.
- **Repository scan scope:** the package or group of packages scanned to discover repository interfaces and register beans.

Creating multiple templates does not automatically create multiple data stores. If two templates reference the same adapter instance, they still operate on the same backend. Conversely, two independent Map adapters keep data separate even when entities share the same type and ID values.

## 2. Configuring Two Templates with Two Separate Map Adapters

Suppose an application has two business groups:

- `catalog`: manages products.
- `audit`: stores audit event records.

We organize separate repository packages so each configuration scans only its own group:

```text
com.example.app
├── catalog
│   ├── domain
│   │   └── Product.java
│   └── repository
│       └── ProductRepository.java
├── audit
│   ├── domain
│   │   └── AuditRecord.java
│   └── repository
│       └── AuditRecordRepository.java
└── config
    ├── CatalogKeyValueConfiguration.java
    └── AuditKeyValueConfiguration.java
```

### Template and Repositories for Catalog

```java
package com.example.app.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.catalog.repository",
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
public class CatalogKeyValueConfiguration {

    @Bean
    KeyValueTemplate catalogKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

`catalogKeyValueTemplate` is the bean name referenced by the `keyValueTemplateRef` attribute. Repositories in the `com.example.app.catalog.repository` package will be configured to use this template.

### Template and Repositories for Audit

```java
package com.example.app.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.audit.repository",
    keyValueTemplateRef = "auditKeyValueTemplate"
)
public class AuditKeyValueConfiguration {

    @Bean
    KeyValueTemplate auditKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

The two configurations above use two different bean names and two separate Map adapters. When the application starts, Spring registers the repositories found in each package with their respective template.

These examples use `@EnableMapRepositories` from Spring Data Map. Package names, annotation attributes, and adapter configuration details should be verified against the Spring Data version your project uses. If using a different adapter, replace the adapter instantiation while keeping the same principle of referencing the right template.

## 3. Declaring Entities and Repositories per Scope

Entities in the catalog group can use their own keyspace:

```java
package com.example.app.catalog.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
public class Product {

    @Id
    private String id;

    private String name;
    private long priceInCents;

    // Constructors, getters, and setters
}
```

Repository for the catalog group:

```java
package com.example.app.catalog.repository;

import com.example.app.catalog.domain.Product;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

The audit group has its own entity and repository:

```java
package com.example.app.audit.domain;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("audit-records")
public class AuditRecord {

    @Id
    private String id;

    private String action;
    private Instant occurredAt;

    // Constructors, getters, and setters
}
```

```java
package com.example.app.audit.repository;

import com.example.app.audit.domain.AuditRecord;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface AuditRecordRepository
        extends KeyValueRepository<AuditRecord, String> {
}
```

`@KeySpace` names the data group inside the adapter. The repository scan scope determines which repository interfaces are registered. These two mechanisms complement each other: separate packages help organize repository configuration, while separate keyspaces distinguish entity types in the backend.

## 4. Separating Repository Scope via Package Scanning

The `basePackages` attribute restricts where Spring looks for repository interfaces. Each `@EnableMapRepositories` configuration should declare an explicit scope:

```java
@EnableMapRepositories(
    basePackages = "com.example.app.catalog.repository",
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
```

```java
@EnableMapRepositories(
    basePackages = "com.example.app.audit.repository",
    keyValueTemplateRef = "auditKeyValueTemplate"
)
```

Do not let two configurations scan the same repository package unintentionally. When the same interface is registered by multiple configurations, the application may encounter duplicate bean name errors or bind a repository to an unintended template.

For projects that want to avoid text package strings, `basePackageClasses` can be used with a marker class placed inside the repository package:

```java
@EnableMapRepositories(
    basePackageClasses = CatalogRepositoryMarker.class,
    keyValueTemplateRef = "catalogKeyValueTemplate"
)
```

`CatalogRepositoryMarker` only needs to be a type located in the target package. This approach gives the IDE safer support when refactoring packages. Use `basePackages` or `basePackageClasses` according to your codebase conventions, but ensure scan scopes do not accidentally overlap.

If an application has multiple repository groups sharing a single data store, their configurations can reference the same template bean. In that case, package scans remain separate while data is still stored in the same backend. This is a reasonable organization when you want modular code boundaries without physical data isolation.

## 5. Choosing Between Multiple Templates and One Template with Multiple Keyspaces

Having multiple entity groups does not always require multiple templates. Choose the configuration based on actual storage requirements:

| Requirement | Appropriate Configuration | Meaning |
|---|---|---|
| Multiple entity types on the same backend with the same policy | One template, multiple keyspaces | Easy to manage, shares one adapter |
| Multiple repository packages on the same backend | One template referenced by multiple repository scopes | Separates source code modules while sharing data |
| Each group needs a different backend or adapter | Multiple templates, each referencing its corresponding adapter | Separates access configuration and storage location |
| Two independent Map stores for two temporary data groups | Two templates and two `MapKeyValueAdapter` instances | Data resides in two separate Maps in the same process |
| Multiple templates need access to the same backend | Templates reference the same adapter/backend instance | Shares data; mapping and access policies must be aligned |

For example, `Product`, `Category`, and `Brand` can reside in the same adapter under different keyspaces. If catalog and audit have different storage requirements—such as catalog using a durable backend while audit uses a dedicated event-logging system—each group can use a template and adapter tailored to its backend.

A keyspace is a logical partitioning mechanism, not a security boundary. Separating repository packages also does not prevent code in another package from calling a repository bean once injected. If authorization or tenant isolation is needed, enforce controls at the service, security, and backend layers; do not rely solely on package names or keyspaces.

## 6. Injecting the Right Template for Direct Operations

When a service needs to use `KeyValueOperations` directly instead of a repository, specify the bean with `@Qualifier` if the application defines multiple templates:

```java
package com.example.app.catalog.service;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CatalogLookupService {

    private final KeyValueOperations catalogOperations;

    public CatalogLookupService(
            @Qualifier("catalogKeyValueTemplate")
            KeyValueOperations catalogOperations) {
        this.catalogOperations = catalogOperations;
    }

    // Use catalogOperations for catalog KeyValue operations
}
```

If injecting by type when multiple beans implement `KeyValueOperations` without `@Qualifier` or a `@Primary` bean, Spring may fail because it cannot determine which bean to inject. Providing an explicit qualifier makes the dependency intent clear and prevents a service from accidentally using another group's template.

You can mark one template as `@Primary` to serve as the default choice for type-based injection. However, for a service that needs to access a specific scope, still use `@Qualifier` to pinpoint the exact template required.

## 7. Managing Lifecycle and Data Consistency

With the Map adapter, each instance typically holds data in process memory. Two independent adapters have two independent data regions; when the application restarts, data in both regions may be lost. Splitting into multiple templates does not add persistence, backups, or synchronization across application instances.

When designing multiple templates, verify the following points:

1. **Adapter identity:** identify which template uses which adapter; document explicitly whether an adapter is shared across templates.
2. **Bean naming:** use stable, scope-meaningful names such as `catalogKeyValueTemplate` and `auditKeyValueTemplate`.
3. **Repository scan:** ensure each configuration scans only the packages it manages; avoid duplicate registration of repository interfaces.
4. **Keyspace and ID:** choose clear keyspaces and ensure identifiers fit each data scope.
5. **Lifecycle:** decide when data is created, cleaned up, or reloaded; control leftover data in tests.
6. **Durability:** if data must survive restarts or be shared across multiple instances, choose a backend that satisfies those requirements.

In tests, you can verify that each repository operates on its intended template by saving one record into the catalog group and one into the audit group, then reading them back through their respective repositories. If the two adapters were created independently, looking up the catalog group's ID in the audit repository should not return the catalog record. This test helps catch configurations that reference the wrong template or accidentally share an adapter.

## 8. Common Errors When Configuring Multiple Templates

| Symptom | Common Cause | How to Check |
|---|---|---|
| Template bean not found at startup | `keyValueTemplateRef` points to a non-existent or misspelled bean name | Compare the reference name with the `@Bean` name |
| Repository uses the wrong data store | Multiple configurations use the same template ref or scan scopes overlap | Inspect each `@EnableMapRepositories` and its corresponding adapter |
| Duplicate repository bean name error | Two configurations scan the same repository interface | Separate packages or adjust `basePackages`/`basePackageClasses` |
| Ambiguous `KeyValueOperations` injection | Multiple templates of the same type exist without a matching qualifier | Use `@Qualifier` or designate a default bean with `@Primary` |
| Data does not appear in another repository | The two templates use two independent adapters | Verify whether this is intentional or whether the adapter should be shared |
| Data disappears after restart | Data is stored in an in-process Map | Use a durable backend if long-term persistence is needed |
| Tests interfere with each other | The adapter or Spring context is shared across tests | Create fresh data or clean up data according to the test lifecycle |

When troubleshooting, check in order: the referenced bean name, the scanned repository packages, the template's actual adapter, and the entity's keyspace. These four checks usually pinpoint configuration bugs without arbitrary changes to repository structure.

## 9. Configuration Implementation Workflow

When you need to separate multiple storage scopes in Spring Data KeyValue, follow this sequence:

1. List entity and repository groups by business module.
2. Decide which groups share a backend and which groups require separate adapters.
3. Choose keyspaces for each entity type; avoid sharing a keyspace across incompatible data models.
4. Declare template beans with clear names and attach the appropriate adapters.
5. Create separate repository configurations, explicitly specifying `basePackages` or `basePackageClasses` and `keyValueTemplateRef`.
6. Use `@Qualifier` when services inject a template or `KeyValueOperations` directly.
7. Test saving, finding, and deleting within each scope; confirm data is shared or isolated as designed.
8. Evaluate lifecycle, memory limits, durability, and cross-instance data sharing needs.

With Spring Data KeyValue, multiple templates and repository scopes are tools for organizing data access. The quality of isolation and durability still depends on the actual adapter/backend, package scan configuration, and the rules the application applies to entities, keyspaces, and identifiers.
