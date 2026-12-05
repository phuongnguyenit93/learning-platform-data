# Building Customer CRUD Using Repository and Template in Spring Data Couchbase

> **Chapter:** Hands-on Exercises  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with Spring Data using document mapping, Repository, `CouchbaseTemplate`, and SQL++; organizing buckets/scopes/collections, using CAS, write durability, TTL, and reactive APIs to ensure correctness and operability.

## 1. Objectives and Deliverables

This hands-on exercise guides you through building **a customer management REST API** with **two swappable storage layer implementations**:

- **Repository**: uses `CouchbaseRepository` for ID-based CRUD and a derived query by `status`.
- **Template**: uses `CouchbaseTemplate` fluent operations `insertById`, `findById`, `replaceById`, `removeById`, and `findByQuery`.

After completing this exercise, you will be able to:

1. Connect Spring Boot to Couchbase using minimal configuration and least-privilege permissions.
2. Design the `customer::<customerCode>` key and JSON document.
3. Map a Java entity using `@Document`, `@Id`, `@Version`, `@Scope`, and `@Collection`.
4. Implement **Create / Read / Update / Delete** operations using both Repository and Template.
5. Query customers by status via SQL++/GSI instead of scanning the entire bucket arbitrarily.
6. Prevent concurrent overwrites using **CAS/optimistic locking** on updates.
7. Distinguish the semantics of `insert`, `upsert`, `replace`, `save`, and `delete`.
8. Verify CRUD operations using HTTP, JUnit/Spring Boot Test, and failure cases.
9. Explain the differences between **KV read by ID**, **SQL++ query by attribute**, durability, and query scan consistency.
10. Know what needs to be hardened before production: authentication, tenant isolation, idempotency, indexes, observability, and recovery.

### 1.1. HTTP Contract of the Lab

| Feature | HTTP | Execution Path |
|---|---|---|
| Create customer | `POST /customers` | Create-only; duplicate code returns conflict |
| Read by code | `GET /customers/{code}` | KV by document ID |
| Update | `PUT /customers/{code}` | Read–validate–replace with CAS |
| Delete | `DELETE /customers/{code}` | KV delete by ID |
| Filter by status | `GET /customers?status=ACTIVE` | SQL++ / GSI |

**Key learning point:** with the same API and the same entity, switch `app.customer.backend=repository` to `template` to compare the two implementation paths. The two backends are selected **at startup**; individual requests cannot arbitrarily switch the backend.

## 2. Business Context and Design Boundaries

A customer consists of:

~~~json
{
  "customerCode": "CUS-001",
  "fullName": "Nguyen Thi Lan",
  "email": "lan@example.test",
  "status": "ACTIVE",
  "createdAt": "2026-11-25T02:00:00Z",
  "updatedAt": "2026-11-25T02:00:00Z"
}
~~~

In Couchbase, the chosen document ID is:

~~~text
customer::CUS-001
~~~

`customerCode` is a **caller-supplied business code** with character constraints and is used to construct a deterministic ID. As a result:

- Creating two customers with the same code collides on **the same document ID**.
- Email, phone number, or PII is not placed in the document key.
- Reads, updates, and deletes can execute via KV without requiring a secondary index.
- Querying by `status` still requires an appropriate SQL++ index.

**Limitation:** The ID only guarantees that two documents cannot share the **same ID** in the collection; it does **not** automatically guarantee that emails are unique or that a single customer cannot be registered under two different codes. If email uniqueness is required, you must design a dedicated business constraint/deduplication mechanism; a regular GSI is not a unique constraint like in an RDBMS.

### 2.1. Lab Boundaries

- Run in a **test bucket**, using fake data and a dedicated RBAC account.
- The main backend uses synchronous MVC. The reactive section is an advanced exercise—do not accidentally mix both execution models.
- `createdAt`/`updatedAt` are ISO-8601 UTC strings to keep examples readable and avoid advanced time converter dependencies.
- Do not introduce multi-tenancy, payments, external side effects, or real email sending in the initial version.
- Do not assume a single Data node environment protects data if that node is completely lost.
- Do not run against production or auto-create buckets/indexes on every application startup.

## 3. Data Flow and Separation of Responsibilities

~~~mermaid
flowchart LR
    HTTP["HTTP Client"]
    Controller["CustomerController"]
    Service["CustomerService<br/>validation / CAS"]
    Port["CustomerStore interface"]
    Repo["RepositoryCustomerStore<br/>CouchbaseRepository"]
    Template["TemplateCustomerStore<br/>CouchbaseTemplate"]
    KV["Couchbase Data Service<br/>KV by ID"]
    Query["Query + Index Service<br/>SQL++ / GSI"]
    HTTP --> Controller --> Service --> Port
    Port --> Repo
    Port --> Template
    Repo -->|"CRUD ID"| KV
    Template -->|"CRUD ID"| KV
    Repo -->|"findByStatus"| Query
    Template -->|"findByQuery"| Query
~~~

| Layer | Responsibility | What Not to Do |
|---|---|---|
| Controller | HTTP path, status codes, input validation | Build queries directly from arbitrary request bodies |
| Service | Business key, normalization, update rules, domain errors | Assume `existsById` before `insert` prevents race conditions |
| `CustomerStore` | Shared storage contract | Expose Couchbase SDK types to the controller |
| Repository adapter | Spring Data CRUD, query derivation | Use `findAll` on a large bucket without an index/pagination |
| Template adapter | Fluent operations, customized query/durability | Use `upsert` instead of `insert` just to "avoid duplicate errors" |
| Couchbase | KV by ID, SQL++/GSI, CAS, replication | Enforce email uniqueness or HTTP idempotency automatically |

## 4. Environment Preparation

### 4.1. Tools

- JDK compatible with your chosen Spring Boot version (e.g., Java 21).
- Maven or Gradle; a Java IDE.
- Couchbase Server 7.x/current version or a Capella deployment with scope/collection support.
- HTTP testing tool: `curl`, IDE HTTP client, or Postman.
- Permissions to create the **lab bucket/scope/collection/index**, granted by DBA/SRE to the person performing setup.
- A runtime account with only the permissions needed to access the keyspace and execute queries.

Do not attempt to mix incompatible major versions of Spring Boot, Spring Data, and the Java SDK. Choose **one compatible Spring Boot BOM from Spring Initializr**, and let Spring Boot manage dependency versions.

### 4.2. Initializing the Project with Spring Initializr

Suggested name: `customer-couchbase-lab`; Java package `com.example.customer`. Select dependencies:

- **Spring Web**
- **Spring Data Couchbase**
- **Validation**
- **Spring Boot Test**

The `pom.xml` snippet below shows the **dependencies section** for reference inside the project generated by Initializr; the parent/BOM and project metadata are provided by Initializr:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-couchbase</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

To keep the example independent of specific patch releases, this guide does not hardcode a Spring Boot version into this fragment. In practice, lock the version and record compatibility test results in your actual build.

### 4.3. Source Code Structure

~~~text
src/main/java/com/example/customer/
  CustomerCrudApplication.java
  CustomerDocument.java
  CustomerStatus.java
  CustomerRepository.java
  CustomerStore.java
  RepositoryCustomerStore.java
  TemplateCustomerStore.java
  CustomerRequests.java (or separate files per record)
  CustomerService.java
  CustomerController.java
  CustomerExceptionHandler.java
src/main/resources/
  application.yml
src/test/java/com/example/customer/
  CustomerCrudIntegrationTest.java
~~~

**Code convention:** all Java snippets below belong to package `com.example.customer`. When creating actual files, include `package com.example.customer;` and the shown imports; public records must be placed in separate files according to Java rules if they are not nested types.

## 5. Creating the Bucket, Scope, and Collection in the Lab

Keyspace example:

~~~text
Bucket: customer_lab
Scope:  crm
Collection: customers

customer_lab.crm.customers
~~~

Perform these steps via the Couchbase Web Console or an organization-approved administration tool:

1. Create bucket `customer_lab` of type Couchbase, configuring memory/disk according to lab quotas.
2. Choose a replica count suitable for the **number of Data nodes**: one Data node for learning KV can use 0 replicas; two Data nodes can use 1 replica.
3. Create scope `crm` and collection `customers`.
4. Grant permissions to the application account on the exact bucket/keyspace, plus the SQL++/Index permissions needed for attribute-based reads.
5. Verify the status of the Data/Query/Index Services.
6. Ensure the application can connect over TLS with a valid certificate trust chain if using Capella.

### 5.1. Avoid Mixing Setup Permissions and Runtime Permissions

The account used to create buckets/indexes is a **lab admin** account; the `customer-api` runtime account should only have the necessary permissions. Never store admin usernames/passwords in `application.yml` in source control or in logs.

### 5.2. Index for Status-Based Search

Repository `findById` and Template `findById` use **KV**, requiring no GSI. However, `findByStatus`/`findByQuery` use SQL++ and require an appropriate secondary index:

~~~sql
CREATE INDEX ix_customers_status
ON `customer_lab`.`crm`.`customers`(status, customerCode);
~~~

Because this lab uses a single entity, you can start with an index like the one above. Spring Data Couchbase typically adds a `_class` discriminator to documents and queries; if the query planner does not pick the index, inspect `EXPLAIN` and the actual predicate before adjusting the DDL.

SQL++ example for reference:

~~~sql
SELECT META(c).id AS id, c.customerCode, c.fullName,
       c.email, c.status
FROM `customer_lab`.`crm`.`customers` AS c
WHERE c.status = "ACTIVE"
LIMIT 20;
~~~

Do not create a **primary index in production** just to cover every query missing an index. A primary index in a lab can help debug `findAll`, but it is no substitute for designing indexes around predicates.

## 6. Spring Boot Configuration

Example `src/main/resources/application.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: customer_lab

app:
  customer:
    backend: repository   # Change to template to run the same HTTP API
server:
  port: 8080
~~~

Required environment variables:

~~~text
CB_CONNECTION_STRING=couchbase://127.0.0.1
CB_USERNAME=customer-api
CB_PASSWORD=<set via secret manager or environment variable>
~~~

In container/Capella setups, `CB_CONNECTION_STRING` may be `couchbases://...` with TLS; do not disable certificate verification to work around connection errors. In the lab, you can apply least-privilege permissions per bucket/scope/collection.

### 6.1. Application Class

~~~java
package com.example.customer;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CustomerCrudApplication {
    public static void main(String[] args) {
        SpringApplication.run(CustomerCrudApplication.class, args);
    }
}
~~~

You **do not need** to manually call `Cluster.connect(...)` on each incoming HTTP request. Spring Boot auto-configures the Spring Data/Template beans when dependencies, connection details, and the bucket name are valid.

## 7. Entity: Document ID, CAS, and Status

### 7.1. Status Enum

~~~java
package com.example.customer;

public enum CustomerStatus {
    ACTIVE,
    INACTIVE
}
~~~

### 7.2. Entity Mapping

~~~java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String customerCode;
    private String fullName;
    private String email;
    private CustomerStatus status;
    private String createdAt;
    private String updatedAt;

    public CustomerDocument() {}

    public CustomerDocument(
            String id, String customerCode, String fullName,
            String email, CustomerStatus status,
            String createdAt, String updatedAt) {
        this.id = id;
        this.customerCode = customerCode;
        this.fullName = fullName;
        this.email = email;
        this.status = status;
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public CustomerStatus getStatus() { return status; }
    public void setStatus(CustomerStatus status) { this.status = status; }

    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }

    public String getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(String updatedAt) {
        this.updatedAt = updatedAt;
    }
}
~~~

### 7.3. Why Use `Long version`?

`@Version` stores Couchbase's **CAS token** under Spring Data mapping. It is an **opaque value**, not an update counter that increments by one. When another writer modifies the document, the CAS changes; a replace using the stale CAS will be rejected.

- A new entity has `version == null`. In Spring Data Couchbase, `save` can choose **insert** when the entity version has no value; an entity that already has a version uses **replace**.
- Never manually increment or generate `version` in the service layer.
- Expose `version` in the REST API as a **string** so JavaScript clients—which only support 53-bit integers accurately—do not lose precision.
- `@Version` does not replace write durability. CAS and durability are two distinct concerns.

### 7.4. Actual JSON and Metadata

The Couchbase KV key `customer::CUS-001` does not necessarily exist as a JSON `id` field; Spring Data mapping uses `@Id` to bind the key. `@Version` reads CAS from metadata; do not treat it as a sequentially incrementing version field in the JSON body. Spring Data may also store the `_class` type discriminator.

## 8. DTOs and Validation: Preventing Clients from Directly Modifying CAS and ID

A public API should not accept `CustomerDocument` directly as the request body. Separate request and response records to prevent clients from setting `id`, `version`, timestamps, and internal fields.

### 8.1. Create Request

~~~java
package com.example.customer;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9_-]{3,40}")
    String customerCode,

    @NotBlank
    @Size(max = 120)
    String fullName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email
) {}
~~~

### 8.2. Update Request

~~~java
package com.example.customer;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record UpdateCustomerRequest(
    @NotBlank String expectedVersion,

    @NotBlank @Size(max = 120) String fullName,

    @NotBlank @Email @Size(max = 254) String email,

    @NotNull CustomerStatus status
) {}
~~~

### 8.3. Response

~~~java
package com.example.customer;

public record CustomerResponse(
    String customerCode,
    String fullName,
    String email,
    CustomerStatus status,
    String version,
    String createdAt,
    String updatedAt
) {}
~~~

`expectedVersion` is retained by the client from a previous response. Compare it against the **newly read document's version** before updating; then the **CAS of that freshly read version** protects the race window between read and replace. Do not let clients directly modify the version field on the entity.

## 9. Repository: Starting from the Simplest API

~~~java
package com.example.customer;

import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {

    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<CustomerDocument> findByStatus(CustomerStatus status);
}
~~~

Built-in methods:

~~~text
save(customer)
findById(id)
existsById(id)
deleteById(id)
delete(customer)
findAll()
count()
~~~

**Heterogeneous execution paths:**

- `findById(id)`, `deleteById(id)`, and `save(entity)` (single-document) use the corresponding KV path.
- `findByStatus(status)` is a derived SQL++ query and depends on the Index Service/GSI.
- `findAll()` or `count()` typically require SQL++/an index; never use them unconditionally on large collections.
- `REQUEST_PLUS` on the search method instructs the Index Service to wait until the index catches up to the query timestamp; this can increase latency.

### 9.1. Why Not Use `existsById` Then `save` to Guarantee Uniqueness?

~~~java
// Anti-pattern: two concurrent requests can both observe false.
if (!repository.existsById(id)) {
    repository.save(customer);
}
~~~

Check-then-write is **not atomic**. Use **create-only insert**: Repository `save` on an entity with `@Version == null` selects insert under current semantics; Template `insertById` always expresses create-only explicitly.

**Important:** The behavior of `save` relies on state detection; duplicate ID test cases must be part of your acceptance suite whenever you upgrade versions or dependencies.

## 10. Creating a Shared Contract for Both Backends

~~~java
package com.example.customer;

import java.util.List;
import java.util.Optional;

public interface CustomerStore {
    CustomerDocument insert(CustomerDocument customer);
    Optional<CustomerDocument> findById(String id);
    CustomerDocument replace(CustomerDocument customer);
    void removeById(String id);
    List<CustomerDocument> findByStatus(CustomerStatus status);
}
~~~

With this interface, the Controller and Service do not need to know whether a request uses Repository or Template. Avoid duplicating business validation across backends.

## 11. Repository Adapter

~~~java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.customer.backend",
    havingValue = "repository",
    matchIfMissing = true
)
public class RepositoryCustomerStore implements CustomerStore {

    private final CustomerRepository repository;

    public RepositoryCustomerStore(CustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public CustomerDocument insert(CustomerDocument customer) {
        // @Version null => new entity => insert, not upsert.
        return repository.save(customer);
    }

    @Override
    public Optional<CustomerDocument> findById(String id) {
        return repository.findById(id);
    }

    @Override
    public CustomerDocument replace(CustomerDocument customer) {
        // Entity loaded from DB has @Version => replace using CAS.
        return repository.save(customer);
    }

    @Override
    public void removeById(String id) {
        repository.deleteById(id);
    }

    @Override
    public List<CustomerDocument> findByStatus(CustomerStatus status) {
        return repository.findByStatus(status);
    }
}
~~~

### 11.1. Trade-offs of the Repository Adapter

Pros: minimal boilerplate, easy to read, convenient for common CRUD and derived queries. Cons: does not cleanly express per-operation options such as durability, expiry, or custom query policies directly at each method call without extra annotations or falling back to template.

### 11.2. Note on Deletion

`deleteById` deletes by key; **the demo version does not require CAS on delete**. If your API needs to guard against a customer being modified between a read and a DELETE request, require the version from the caller and perform a CAS-checked delete via Template/SDK or a specialized adapter; never treat a pre-read `existsById` as an atomic guard.

## 12. CouchbaseTemplate Adapter

~~~java
package com.example.customer;

import java.util.List;
import java.util.Optional;

import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.customer.backend",
    havingValue = "template"
)
public class TemplateCustomerStore implements CustomerStore {

    private final CouchbaseTemplate template;

    public TemplateCustomerStore(CouchbaseTemplate template) {
        this.template = template;
    }

    @Override
    public CustomerDocument insert(CustomerDocument customer) {
        return template
                .insertById(CustomerDocument.class)
                .one(customer);
    }

    @Override
    public Optional<CustomerDocument> findById(String id) {
        return Optional.ofNullable(
                template.findById(CustomerDocument.class).one(id)
        );
    }

    @Override
    public CustomerDocument replace(CustomerDocument customer) {
        return template
                .replaceById(CustomerDocument.class)
                .one(customer);
    }

    @Override
    public void removeById(String id) {
        template.removeById(CustomerDocument.class).one(id);
    }

    @Override
    public List<CustomerDocument> findByStatus(CustomerStatus status) {
        Query query = Query.query(
            QueryCriteria.where("status").is(status.name())
        );
        return template
                .findByQuery(CustomerDocument.class)
                .matching(query)
                .withConsistency(QueryScanConsistency.REQUEST_PLUS)
                .all();
    }
}
~~~

### 12.1. Intentional Template Choices

- `insertById`: prevents duplicate ID creation.
- `findById`: KV by ID; does not require GSI.
- `replaceById`: replaces an existing document; with a CAS-annotated entity, enables optimistic locking.
- `removeById`: deletes a single key; can add `withCas(...)` when the delete contract requires it.
- `findByQuery`: uses SQL++, Index Service, and an explicit predicate.

### 12.2. Why Not Use `upsertById` for Create?

`upsertById` can **overwrite** a document with the same ID. Using it for a "create new customer, do not overwrite" operation breaks semantics if the code already exists. `upsert` fits use cases where create-or-replace is an intentional choice.

### 12.3. Why Specify the Entity Type Explicitly?

Template needs `CustomerDocument.class` to resolve mapping, scope/collection, and converters. Unlike a repository that already knows the type from generic parameters, the fluent Template API generally requires the domain class on each operation.

## 13. Selecting the Backend via a Property

Both `CustomerStore` implementations use `@ConditionalOnProperty`. Only one bean is instantiated based on `app.customer.backend`:

~~~yaml
# Repository (default when property is omitted)
app:
  customer:
    backend: repository
~~~

~~~yaml
# Template
app:
  customer:
    backend: template
~~~

Do not let the Controller select the backend from an HTTP parameter; doing so allows access policies, latency, and write policies to change arbitrarily per caller. In the lab, every time you switch backends, **restart** the application and run the same suite of contract tests.

| Aspect | Repository | Template |
|---|---|---|
| Create | `save` with `@Version == null` → insert | `insertById` expresses create-only explicitly |
| Read ID | `findById` | `findById` |
| Update | `save` with existing CAS entity | `replaceById` with CAS entity |
| Delete | `deleteById` | `removeById` |
| Query | Derived `findByStatus` | `findByQuery` and `QueryCriteria` |
| Operation options | Metadata/annotations | Fluent `withDurability`, `withConsistency`, etc. |

## 14. CustomerService: Centralizing Business Rules

The Service layer receives `CustomerStore` and does not need to know which adapter is selected.

~~~java
package com.example.customer;

import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private static final Pattern CODE =
        Pattern.compile("[A-Z0-9_-]{3,40}");

    private final CustomerStore store;

    public CustomerService(CustomerStore store) {
        this.store = store;
    }

    public CustomerResponse create(CreateCustomerRequest request) {
        String code = normalizeCode(request.customerCode());
        String now = Instant.now().toString();

        CustomerDocument customer = new CustomerDocument(
            keyFor(code), code, request.fullName().trim(),
            normalizeEmail(request.email()), CustomerStatus.ACTIVE,
            now, now
        );

        // No check-then-insert: the create-only operation in
        // repository/template decides duplicate ID atomically.
        return toResponse(store.insert(customer));
    }

    public CustomerResponse get(String customerCode) {
        return toResponse(loadByCode(customerCode));
    }

    public CustomerResponse update(
            String customerCode, UpdateCustomerRequest request) {
        CustomerDocument current = loadByCode(customerCode);

        String actualVersion = String.valueOf(current.getVersion());
        if (!actualVersion.equals(request.expectedVersion())) {
            throw new Stale("Customer has already been updated.");
        }

        current.setFullName(request.fullName().trim());
        current.setEmail(normalizeEmail(request.email()));
        current.setStatus(request.status());
        current.setUpdatedAt(Instant.now().toString());

        // CAS still guards against races between read and replace.
        return toResponse(store.replace(current));
    }

    public void delete(String customerCode) {
        CustomerDocument current = loadByCode(customerCode);
        store.removeById(current.getId());
    }

    public List<CustomerResponse> list(CustomerStatus status) {
        return store.findByStatus(status).stream()
                .map(CustomerService::toResponse)
                .toList();
    }

    private CustomerDocument loadByCode(String rawCode) {
        String id = keyFor(normalizeCode(rawCode));
        return store.findById(id)
                .orElseThrow(() -> new NotFound(
                    "Customer not found"
                ));
    }

    private static String keyFor(String code) {
        return "customer::" + code;
    }

    private static String normalizeCode(String raw) {
        if (raw == null) {
            throw new InvalidCode("Invalid customer code.");
        }
        String code = raw.trim().toUpperCase(Locale.ROOT);
        if (!CODE.matcher(code).matches()) {
            throw new InvalidCode("Invalid customer code.");
        }
        return code;
    }

    private static String normalizeEmail(String raw) {
        return raw.trim().toLowerCase(Locale.ROOT);
    }

    private static CustomerResponse toResponse(CustomerDocument doc) {
        return new CustomerResponse(
            doc.getCustomerCode(), doc.getFullName(),
            doc.getEmail(), doc.getStatus(),
            String.valueOf(doc.getVersion()),
            doc.getCreatedAt(), doc.getUpdatedAt()
        );
    }

    public static class NotFound extends RuntimeException {
        public NotFound(String message) { super(message); }
    }

    public static class Stale extends RuntimeException {
        public Stale(String message) { super(message); }
    }

    public static class InvalidCode extends RuntimeException {
        public InvalidCode(String message) { super(message); }
    }
}
~~~

### 14.1. Why Does Create Not Call `existsById` First?

Two concurrent requests can both see `existsById=false` and both attempt to create. Check-then-write is not atomic. `insert` is a server-side create-only operation; on a duplicate ID, one attempt must be rejected. Test the contract on both backends to confirm the behavior of your Spring Data version.

### 14.2. Why Does Update Check the Version Twice via Two Mechanisms?

- `expectedVersion` is the version the caller observed before sending PUT. Comparing it with the freshly loaded document detects a **stale client**.
- `@Version`/CAS on the actual mutation detects **another writer modifying the document between read and replace**.

Even if two service requests both pass the precheck, CAS allows only one replace using the old CAS to succeed (assuming no other updates occur). Never discard the version upon encountering a conflict; reload the state and perform a business merge.

### 14.3. Simplification Limitations to Know

Lowercasing the entire email is a **lab convention**, not a universal canonical email policy for all systems. Deletion currently does not send CAS; another writer could update the record between read and delete. For conditional delete in production, require an expected version and perform a CAS-checked delete.

## 15. Controller: HTTP Contract Independent of Repository/Template

~~~java
package com.example.customer;

import java.net.URI;
import java.util.List;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    public CustomerController(CustomerService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<CustomerResponse> create(
            @Valid @RequestBody CreateCustomerRequest request) {
        CustomerResponse created = service.create(request);
        return ResponseEntity
                .created(URI.create(
                    "/customers/" + created.customerCode()
                ))
                .body(created);
    }

    @GetMapping("/{code}")
    public CustomerResponse get(@PathVariable String code) {
        return service.get(code);
    }

    @PutMapping("/{code}")
    public CustomerResponse update(
            @PathVariable String code,
            @Valid @RequestBody UpdateCustomerRequest request) {
        return service.update(code, request);
    }

    @DeleteMapping("/{code}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String code) {
        service.delete(code);
    }

    @GetMapping
    public List<CustomerResponse> list(
            @RequestParam(defaultValue = "ACTIVE")
            CustomerStatus status) {
        return service.list(status);
    }
}
~~~

### 15.1. Distinguishing Read Paths

- `GET /customers/{code}` uses KV by ID (Repository/Template `findById`).
- `GET /customers?status=ACTIVE` uses SQL++/Index Service; requires an appropriate GSI and scan consistency.

Do not run a query by email or status merely to check whether a document with a known ID exists; doing so increases latency and introduces index lag risk.

### 15.2. Expected HTTP Statuses

| Scenario | HTTP | Notes |
|---|---:|---|
| Create succeeds | 201 | Includes `Location` |
| Read/List succeeds | 200 | Entity DTO/list body |
| Update succeeds | 200 | Includes new version |
| Delete succeeds | 204 | Empty body |
| Invalid input | 400 | Jakarta Validation + domain validation |
| ID does not exist | 404 | KV not found |
| Create duplicate ID | 409 | Does not overwrite |
| Update with stale CAS | 409 | Client must reload |
| Index/cluster error | Appropriate 5xx | Do not turn into an empty list |

## 16. ExceptionHandler: Conflict, Validation, and 404 Errors

Spring Data performs exception translation; the Java SDK also has its own exceptions. The example below maps common types—**do not catch every `RuntimeException` and return 409**.

~~~java
package com.example.customer;

import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class CustomerExceptionHandler {
    private ResponseEntity<ProblemDetail> fail(
            HttpStatus status, String message) {
        return ResponseEntity.status(status).body(
            ProblemDetail.forStatusAndDetail(status, message)
        );
    }

    @ExceptionHandler({
        CustomerService.NotFound.class,
        DocumentNotFoundException.class
    })
    public ResponseEntity<ProblemDetail> notFound(Exception ex) {
        return fail(HttpStatus.NOT_FOUND, "Customer not found.");
    }

    @ExceptionHandler(CustomerService.InvalidCode.class)
    public ResponseEntity<ProblemDetail> badCode(Exception ex) {
        return fail(HttpStatus.BAD_REQUEST, "Invalid customer code.");
    }

    @ExceptionHandler({
        DocumentExistsException.class,
        DuplicateKeyException.class
    })
    public ResponseEntity<ProblemDetail> duplicate(Exception ex) {
        return fail(HttpStatus.CONFLICT, "Customer code already exists.");
    }

    @ExceptionHandler({
        CustomerService.Stale.class,
        OptimisticLockingFailureException.class
    })
    public ResponseEntity<ProblemDetail> stale(Exception ex) {
        return fail(HttpStatus.CONFLICT, "Version is stale, please reload.");
    }
}
~~~

### 16.1. Verify Actual Exception Translation

In your integration tests, verify:

1. Which exception type the Repository backend throws on duplicate ID creation.
2. Which exception type the Template backend throws on duplicate ID creation.
3. How CAS mismatch is wrapped in each backend.
4. How delete-missing or query-missing-index errors are classified differently from duplicates.

If an actual error is wrapped in a different `DataAccessException`, update the handler **for the observed type**—never use a catch-all returning 200 or 409. An ambiguous timeout error must not be treated as definitely not inserted.

### 16.2. Do Not Return Stack Traces Containing Sensitive Data

HTTP error responses should include an error code, a safe message, and a correlation ID; credentials, customer emails, raw query parameters, or stack traces with PII must not be exposed to callers.

## 17. Testing Step-by-Step with an HTTP Client

Start the app with `app.customer.backend=repository` and the lab keyspace created. Execute the sequence below; then switch to `template`, restart, and use another code such as `TPL-001`.

### 17.1. POST to Create a Customer

~~~http
POST /customers HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{
  "customerCode": "CUS-001",
  "fullName": "Nguyen Thi Lan",
  "email": "lan@example.test"
}
~~~

Expected status 201:

~~~http
HTTP/1.1 201 Created
Location: /customers/CUS-001
Content-Type: application/json
~~~

Illustrative body:

~~~json
{
  "customerCode": "CUS-001",
  "fullName": "Nguyen Thi Lan",
  "email": "lan@example.test",
  "status": "ACTIVE",
  "version": "<CAS_TOKEN_FROM_SERVER>",
  "createdAt": "2026-11-25T02:00:00Z",
  "updatedAt": "2026-11-25T02:00:00Z"
}
~~~

`version` is an **opaque CAS token**. Do not type the literal `<CAS_TOKEN_FROM_SERVER>` into the PUT request; use the exact real version string returned in the response.

### 17.2. GET by Code

~~~http
GET /customers/CUS-001 HTTP/1.1
Host: localhost:8080
~~~

Expect 200. This is a KV read by key `customer::CUS-001` and requires no GSI.

### 17.3. PUT to Update Using the Version from GET

~~~http
PUT /customers/CUS-001 HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{
  "expectedVersion": "<ACTUAL_VERSION_FROM_GET>",
  "fullName": "Nguyen Thi Lan Anh",
  "email": "lan.anh@example.test",
  "status": "INACTIVE"
}
~~~

Expect 200 and a version different from the old one. Try resending **the same old expectedVersion** after the update has committed: expect 409, and verify the previous update is not overwritten.

### 17.4. GET List by Status

~~~http
GET /customers?status=ACTIVE HTTP/1.1
Host: localhost:8080
~~~

Expect 200 with a list of ACTIVE customers. If the customer was just switched to INACTIVE, it will not appear in this list; the query depends on GSI and configured consistency.

### 17.5. DELETE and Post-Delete Check

~~~http
DELETE /customers/CUS-001 HTTP/1.1
Host: localhost:8080
~~~

Expect 204. Afterward, a GET for the same code must return 404.

### 17.6. Negative Cases to Run

- POST twice with the same code → conflict, without altering the existing body.
- POST with an invalid code → 400.
- POST with an empty or malformed email → 400.
- GET for a nonexistent code → 404.
- PUT with a stale version → 409.
- List when Query/Index service fails → do not fake a 200 with an empty array.
- DELETE for a nonexistent code → classify according to the 404 contract chosen in the lab.

## 18. Comparing the Same Flow Across Both Backends

| Step | Repository | Template |
|---|---|---|
| Create | `repository.save(newEntity)` | `template.insertById(...).one` |
| Read | `repository.findById` | `template.findById(...).one` |
| Update | `repository.save(existing)` | `template.replaceById(...).one` |
| Delete | `repository.deleteById` | `template.removeById(...).one` |
| Search | `findByStatus` | `findByQuery` |
| Query consistency | `@ScanConsistency(REQUEST_PLUS)` | `withConsistency(REQUEST_PLUS)` |

**Do not edit Service or Controller when switching backends.** Both backends share the same domain key/value layout and collection; therefore, data written by the Repository backend is visible through Template and vice versa. Use distinct codes per test run or clean up data before re-running.

In large systems, callers should not be allowed to choose the backend via a query parameter because that could inadvertently bypass operational policies. Here, switching backends is solely a learning technique to compare the two Spring Data Couchbase APIs.

## 19. Integration Testing Repository Against the Couchbase Lab

Unit tests mocking `CustomerStore` can verify validation, but they do not prove that Repository/Template mapping uses the right scope/collection, CAS, SQL++ index, or exception translation. Critical cases should be tested against a **real lab cluster**.

### 19.1. Pre-Test Conditions

- `customer_lab.crm.customers` exists.
- The application account has the required KV and SQL++ permissions.
- Index `ix_customers_status` is online.
- Environment variables `CB_CONNECTION_STRING`, `CB_USERNAME`, and `CB_PASSWORD` point strictly to **lab**, not production.
- Tests run only when `RUN_CB_IT=true` is enabled.

Spring Boot test example:

~~~java
package com.example.customer;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = "app.customer.backend=repository")
@EnabledIfEnvironmentVariable(named = "RUN_CB_IT", matches = "true")
class CustomerRepositoryIT {
    @Autowired
    CustomerService service;

    @Test
    void crudAndVersionGuard() {
        String code = "IT-" + UUID.randomUUID()
                .toString().substring(0, 8).toUpperCase();

        var created = service.create(new CreateCustomerRequest(
                code, "Nguyen Van A", "a@example.test"));
        assertEquals(code, created.customerCode());
        assertNotNull(created.version());

        var loaded = service.get(code);
        assertEquals(created.version(), loaded.version());

        var updated = service.update(code, new UpdateCustomerRequest(
                loaded.version(),
                "Nguyen Van B", "b@example.test",
                CustomerStatus.INACTIVE));

        assertEquals(CustomerStatus.INACTIVE, updated.status());
        assertNotEquals(loaded.version(), updated.version());

        assertThrows(CustomerService.Stale.class, () ->
            service.update(code, new UpdateCustomerRequest(
                loaded.version(),
                "Stale", "a@example.test",
                CustomerStatus.ACTIVE)));

        service.delete(code);
        assertThrows(CustomerService.NotFound.class,
                () -> service.get(code));
    }
}
~~~

`@EnabledIfEnvironmentVariable` prevents accidental test execution when the flag is missing, but it **does not create a cluster** or grant permissions. This guide does not execute the tests; this code is a reference for learners to put into their created project and run against the lab.

### 19.2. Equivalent Contract Test for Template

Use the same assertions in another test class declared as:

~~~java
@SpringBootTest(properties = "app.customer.backend=template")
@EnabledIfEnvironmentVariable(named = "RUN_CB_IT", matches = "true")
class CustomerTemplateIT {
    // Inject CustomerService and re-run the contract test suite.
    // Each test uses a fresh customerCode to avoid key collisions.
}
~~~

In a real project, extract a reusable contract test suite and run it once per backend. The class skeleton above is **not yet** a complete test; do not copy it expecting it to verify correctness on its own.

### 19.3. Duplicate ID Test

Create code `DUP-001` the first time. Create it a second time with the same code but a different `email`: expect HTTP 409 or the designated duplicate exception. Afterward, a KV `GET` must still return **the first record's data**, not overwritten by an upsert. This is a critical assertion because `repository.save` depends on `@Version` new-entity detection.

### 19.4. Query and GSI Test

After creating an ACTIVE customer, call `service.list(CustomerStatus.ACTIVE)` and assert that the list contains that code. If the query lacks an index or the Query Service is offline, fix the DDL/permissions/index state; do not turn errors into an empty list.

## 20. Two Concurrent Clients Updating: CAS Prevents Lost Updates

Suppose A and B both read `CUS-001` and both receive `version=V1`.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Customer REST
    participant KV as Couchbase KV
    A->>API: GET CUS-001
    B->>API: GET CUS-001
    API-->>A: version V1
    API-->>B: version V1
    A->>API: PUT expectedVersion V1
    API->>KV: replace with CAS V1
    KV-->>API: success CAS V2
    API-->>A: 200 V2
    B->>API: PUT expectedVersion V1
    API-->>B: 409 conflict
~~~

**Two layers of protection** are both required:

1. The service compares the caller's `expectedVersion` against the version the request just read.
2. `@Version`/CAS is passed to the mutation to also handle cases where two service instances read V1 concurrently and both proceed to write.

Never compute `V2=V1+1` because CAS is an opaque token. Never use `upsert` with a stale body just to avoid a 409; doing so can overwrite valid changes.

### 20.1. Conditional Delete Using CAS

The lab version deletes by ID with a pre-read but without requiring CAS. When business requirements dictate deleting only if the record has not changed, extend the HTTP contract with an expected version and perform a conditional remove. Template provides the API:

~~~java
template.removeById(CustomerDocument.class)
        .withCas(currentCas)
        .one("customer::CUS-001");
~~~

`currentCas` is the `Long` CAS obtained from reading the exact document and verified against the caller's version. Repository delete by entity may have different semantics depending on version; test it before promising the same level of protection.

## 21. Searching by `status`: KV vs. SQL++ Differences

The ID-based CRUD path routes directly to the Data Service. The `status`-based search path goes through SQL++/Global Secondary Index (GSI):

~~~mermaid
flowchart LR
    HTTP["GET /customers?status=ACTIVE"]
    Repo["Repository findByStatus<br/>or Template findByQuery"]
    Query["SQL++ Query Service"]
    GSI["Index Service"]
    Data["Data Service"]
    HTTP --> Repo --> Query --> GSI
    Query -.->|"Fetch if needed"| Data
~~~

**Key takeaway:** Spring Data Couchbase does not create a relational table with automatic indexes just because you write `findByStatus`. You need an appropriate index, a sound `EXPLAIN` plan, and SQL++/Index Service permissions.

### 21.1. Index Freshness and `REQUEST_PLUS`

GSI updates asynchronously over DCP. Immediately after a create/update, a KV `GET /customers/{id}` may already see the new body while a `NOT_BOUNDED` SQL++ query does not yet see it. This guide chose:

- Repository `@ScanConsistency(query = REQUEST_PLUS)`.
- Template `withConsistency(REQUEST_PLUS)`.

Both options instruct the Query Service to wait for the index up to the query timestamp and can increase p95/p99 latency or cause timeouts when the Index Service is slow. Never change write durability to fix a stale query.

### 21.2. Do Not Use `findAll` on Large Collections

The lab only retrieves a small list by status. In production, add result limits, pagination, and indexes supporting sorting; do not load all customers into memory. Pay attention to data isolation if a collection holds multiple tenants: `findByStatus` without a tenant predicate can leak data.

## 22. Durability, CAS, TTL, and Idempotency Solve Different Problems

| Mechanism | Primary Purpose | Does Not Solve |
|---|---|---|
| `@Version`/CAS | Prevent lost updates on the same document | Replication/persistence |
| `DurabilityLevel.MAJORITY` | Wait for majority acknowledgment before success when topology supports it | GSI freshness, email uniqueness |
| TTL/expiry | Govern document lifecycle | Exactly-once API |
| `REQUEST_PLUS` | Wait for an up-to-date index at query time | Mutation durability |
| Stable document ID | Prevent creating two documents with the same ID | Side effects outside the database |
| Idempotency key/fingerprint | Recognize retries of the same business command | Cluster recovery if all copies are lost |

### 22.1. Using Template to Vary Level per Operation

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

CustomerDocument saved = template
    .insertById(CustomerDocument.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .one(customer);
~~~

This option requires a bucket/topology that actually satisfies majority; it does not turn a single-node lab into HA. You can set a default via `@Document(durabilityLevel = MAJORITY)` on the entity when the environment is designed accordingly.

### 22.2. Do Not Set Short TTLs for Durable Customer Profiles

A customer document is generally not a cache entry. TTL is appropriate for sessions, verification tokens, or short-lived test data—turning on TTL does not make something production-ready. When using TTL for idempotency records, ensure they do not expire before potential late retries.

### 22.3. Ambiguous HTTP Timeouts

If a POST committed but the response was lost, a subsequent POST with the same code will encounter a duplicate. The initial lab returns 409; to support **idempotent create**, add a request fingerprint and reconcile against the record with the same ID before deciding to return the prior result. Never generate a different code or use `upsert` to "fix" timeouts.

## 23. Four Real-World Scenarios and How to Fix Them

### 23.1. Case A — Repository Recreates the Same Code and Overwrites the Customer

**Symptom:** re-running `POST` with `CUS-001` and a different email replaces the old data. **Possible root cause:** using `upsertById` or an entity without proper new-state detection rather than insert-only.

**Resolution:** use `@Version Long` on new entities and test that `repository.save` selects insert, or create explicitly via Template `insertById`. Assert that duplicates return conflict and the existing record remains unchanged.

### 23.2. Case B — `findById` Works, `findByStatus` Fails

**Symptom:** GET by code returns 200, while listing by status throws a Query Service error. **Common causes:** missing GSI, offline index, wrong collection, missing query permissions, or a query plan not using the index.

**Resolution:** verify `customer_lab.crm.customers`, DDL, `EXPLAIN`, and RBAC; do not blindly add a primary index in production.

### 23.3. Case C — Two Staff Members Edit the Same Customer

**Symptom:** person B saves from a stale screen and overwrites person A's changes. **Fix:** return version as a string, require `expectedVersion` in PUT; have the service load latest, compare version, and update with CAS. On conflict, return 409 and prompt to refresh/merge.

### 23.4. Case D — API Reports Timeout, Yet the Record Was Created

**Symptom:** user resubmits POST and receives a duplicate error. **Reason:** the response may have been lost after Couchbase committed. **Resolution:** keep the same business key and fixed ID, then read/reconcile the fingerprint; never assume a timeout means nothing was written or auto-generate a new code.

## 24. Lab Troubleshooting Table

| Symptom | Check First | What Not to Do |
|---|---|---|
| Connection fails | Connection string, TLS, credentials, network | Disable TLS to test production |
| Bucket/scope/collection not found | Keyspace names and permissions | Arbitrarily change the keyspace by mistake |
| Duplicate-code POST succeeds | ID and insert method; entity version | Switch to upsert to hide errors |
| PUT returns 409 | Expected version, CAS, and concurrent writers | Remove CAS to force the write |
| GET ID returns 404 | Key normalization, collection, document lifecycle | Use SQL++ query and assume data was lost |
| List query fails | Index state, `EXPLAIN`, Query/Index permissions | Catch exceptions and return `[]` |
| List misses a just-written record | Query consistency and GSI lag | Increase durability unconditionally |
| Mutation timeout | Data node health, requested level, retry reasons | Retry with a different `customerCode` |
| Delete fails | Document existence, CAS if used, RBAC | Treat every error as 404 |
| App starts without `CustomerStore` | `app.customer.backend` | Add a third adapter accidentally left active |

## 25. Extension Exercises

1. **Unique email:** design an email → customer ID lookup record, explain race conditions, and use transactions/CAS where needed; never treat a regular GSI as a unique constraint.
2. **Pagination:** add `GET /customers?status=ACTIVE&page=0&size=20` with a max page size limit, sorting, and an appropriate index.
3. **Conditional DELETE:** require `If-Match` and pass CAS on delete; test that deleting with a stale version returns conflict.
4. **Auditing:** add `createdBy`/`updatedBy` or Spring Data Couchbase auditing according to your dependency version; test records from two users.
5. **Search by email:** normalize business emails, add an appropriate index, filter by tenant, and test permissions.
6. **Expiry:** add a `customer-verification-codes` collection with an appropriate TTL; never let the main customer document expire.
7. **Durability:** test `MAJORITY` with a lab topology that has enough Data nodes, and compare p99 latency against the default.
8. **Reactive:** replace adapters with `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`; return `Mono`/`Flux` through WebFlux without calling `block()` on the event loop.
9. **Idempotency:** add `Idempotency-Key`/fingerprinting and reconciliation for ambiguous POST timeouts.
10. **Multi-tenant:** include tenant in the key and enforce a tenant predicate on all SQL++ queries.
11. **Error contract:** standardize error codes like `CUSTOMER_EXISTS`, `CUSTOMER_STALE`, and correlation IDs without leaking PII.
12. **Performance:** compare throughput, allocations, and p99 latency per operation between Repository and Template on the same lab, load, and consistency level.

## 26. Acceptance Checklist

- [ ] A Spring Boot project compatible with the JDK, Spring Data Couchbase, and Java SDK exists.
- [ ] Bucket `customer_lab`, scope `crm`, and collection `customers` exist in the lab.
- [ ] Connection settings/credentials are not committed to source control.
- [ ] Runtime account has least-privilege RBAC and appropriate TLS connectivity.
- [ ] `CustomerDocument` has `@Id`, `@Version`, `@Scope`, and `@Collection`.
- [ ] ID uses the `customer::` prefix, and customer codes are validated/normalized.
- [ ] Clients cannot overwrite ID/CAS directly through the JSON body.
- [ ] POST is create-only; duplicates do not alter the existing record.
- [ ] GET by ID runs over KV; does not depend on secondary indexes.
- [ ] PUT uses `expectedVersion` and CAS; stale updates are rejected.
- [ ] DELETE by ID has tested behavior; limitations of omitting CAS are understood.
- [ ] Derived query `findByStatus` has an online GSI.
- [ ] Template query uses appropriate scan consistency.
- [ ] The same API runs with either the `repository` or `template` backend.
- [ ] HTTP statuses 201/200/204/400/404/409 are properly classified.
- [ ] Not all Couchbase errors are caught as conflict or empty lists.
- [ ] Integration tests are isolated and cannot accidentally run against production.
- [ ] Differences between CAS, durability, TTL, SQL++ freshness, and idempotency are understood.
- [ ] Ambiguous mutation timeouts are never retried using a new ID.
- [ ] A roadmap exists for pagination, auth, tenant isolation, metrics, and backup/DR.

## 27. Summary

Through a single customer CRUD exercise, **Repository** and **CouchbaseTemplate** both provide Couchbase data access while emphasizing different approaches. Repository minimizes CRUD boilerplate and supports derived queries; Template lets you explicitly choose `insertById`, `replaceById`, `findById`, `removeById`, and per-operation query/durability options.

A solid foundation is more than just "having four endpoints": **stable document IDs, create-only semantics, optimistic locking via CAS, validation separated from the entity, SQL++ indexes for attribute queries, exception mapping, and lab integration tests** are what make an API verifiable.

This exercise intentionally uses a small project so learners can see the boundaries clearly: ID-based CRUD runs over KV; attribute searches depend on the Query/Index Service; `@Version` does not replace durability; `REQUEST_PLUS` does not fix broken retries; and a mutation timeout does not prove the write failed to commit.

## Official References

1. [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV when ID is known, SQL++/indexes for other queries, repository customization.
2. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent insert/upsert/find/replace/remove and durability overrides.
3. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, precedence when overriding keyspace.
4. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, CAS, and mapping fields.
5. [Spring Boot — Couchbase Auto-Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): starters, `spring.couchbase.*`, and bucket name.
6. [Spring Data Couchbase — CouchbaseTemplate API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseTemplate.html): available operations.
7. [Spring Data Couchbase — QueryCriteria API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/query/QueryCriteria.html): fluent predicates with `QueryCriteria.where`.
8. [Spring Data Couchbase — @ScanConsistency](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/ScanConsistency.html): `REQUEST_PLUS` for SQL++ methods.
9. [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): create-only insert, CAS, durability, and KV APIs.
10. [Couchbase Server — SQL++ Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): index design and attribute-based queries.

**Completion scope:** this guide provides the skeleton code and criteria for learners to build a working application in a test environment. Building, running Java integration tests, checking versions, and specialized Content QA are separate activities; do not infer from code examples that the project has been built or deployed.
