# Separating Persistence Models from External DTOs

MyBatis maps SQL to Java objects, but an object that is convenient for reading a table is not necessarily suitable for sending over HTTP, messages, or integrations with other systems. If you use the same class for both purposes, a database change can inadvertently become an external interface change; a new internal field can also be exposed by a serializer without an explicit design decision.

Separating persistence models from DTOs gives each side its own contract: the mapper understands how to store and read data, while DTOs represent what external callers are allowed to send or receive. This separation does not require adding multiple layers for every operation. What matters is keeping field ownership, conversion direction, and the place where business rules are applied clear.

## 1. Four kinds of objects that are easily mixed up

| Kind | Question answered | Example |
|---|---|---|
| Persistence model | How is the query or storage data represented in Java? | `UserProfileRow`, `UserCredentialsRow` |
| Domain model | What state and business rules does the object hold? | `UserAccount` with account-locking rules |
| Input DTO | What is the outside allowed to request or supply? | `UpdateUserProfileRequest` |
| Output DTO | What is the outside allowed to see? | `UserProfileResponse` |

A simple CRUD application may not need a separate domain model for every screen. Even so, input and output DTOs should not default to mirroring the entire persistence structure.

In MyBatis, a result object does not have to correspond one-to-one with a table either. A join or aggregation query can return an internal projection containing only the required columns. The `Row` name in this guide denotes a role at the persistence boundary, not a claim that the object always represents an entire row of a single table.

## 2. Problems when one class does everything

Suppose a class initially has three fields:

```java
public class User {
    private Long id;
    private String displayName;
    private String email;

    // Getters and setters.
}
```

The mapper returns `User`, the controller also returns `User`, and the update endpoint accepts `User`. Later, the system adds:

```text
passwordHash
internalNote
statusCode
version
```

Risks emerge in both directions:

- **Output**: a serializer may emit new fields when getters exist, even if the API never intended to expose them.
- **Input**: data binding may accept internal fields sent by a client if the class permits them, and update code may mistakenly use those values.
- **Compatibility**: renaming a column or property to suit the mapper can rename JSON fields.
- **Semantics**: a database status code `A` becomes an obscure contract for external systems.
- **Maintenance**: annotations for SQL, validation, and serialization accumulate on a single class with conflicting goals.

The fact that a binder accepts a property does not guarantee the database will be modified; that still depends on the SQL statement and mapper-calling code. However, using DTOs with explicit field lists alongside explicit update SQL makes the boundary much easier to verify.

## 3. Clearly separated data flow

```text
External caller
   |
   | UpdateUserProfileRequest
   v
Controller or consumer
   |
   v
Service: authorization checks, validation, business rules
   |
   | Explicitly selected update parameters
   v
MyBatis mapper
   |
   v
SQL and database
   |
   | Selected columns
   v
UserProfileRow
   |
   | Intentional conversion
   v
UserProfileResponse
   |
   v
External caller
```

Input DTOs do not need the same fields as output DTOs. Persistence models do not need to include every column in a table. Separating data types accurately expresses this asymmetry.

## 4. Example: user profile information

Suppose a table has these columns:

```text
app_user
    id
    display_name
    email
    password_hash
    internal_note
    status_code
    created_at
    version
```

The profile API needs to return:

```json
{
  "id": 42,
  "displayName": "Minh",
  "email": "minh@example.test",
  "state": "ACTIVE",
  "registeredAt": "2026-11-28T02:00:00Z",
  "revision": 7
}
```

This is an illustrative contract; actual timestamp and enum formats must be configured and tested according to the application's serializer.

Two decisions are made explicit:

- `password_hash` and `internal_note` are not part of the queried or exposed profile data.
- `status_code`, `created_at`, and `version` are translated into the external concepts `state`, `registeredAt`, and `revision` by an explicit decision.

Returning `revision` is intentional to support optimistic concurrency control. Separating DTOs does not mean every storage-derived detail is forbidden from being exposed; each field needs a clear reason and contract.

## 5. Persistence model serves only the needed query

Example using a standard JavaBean for MyBatis mapping:

```java
package com.example.user.persistence;

import java.time.Instant;

public class UserProfileRow {
    private long id;
    private String displayName;
    private String email;
    private String statusCode;
    private Instant createdAt;
    private int version;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getStatusCode() {
        return statusCode;
    }

    public void setStatusCode(String statusCode) {
        this.statusCode = statusCode;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public int getVersion() {
        return version;
    }

    public void setVersion(int version) {
        this.version = version;
    }
}
```

The example assumes the project's schema, driver, and `TypeHandler` setup already define how the timestamp column maps to `Instant`. If the column is a timestamp without a time zone, a clear conversion convention is needed; renaming the field to `registeredAt` in the DTO does not solve time semantics by itself.

`UserProfileRow` has no `passwordHash` because the profile query does not need that value. If an authentication flow needs to read credentials, use a query and result type scoped specifically for that purpose rather than expanding every user-reading object.

## 6. Mapper maps to the persistence type

Interface:

```java
package com.example.user.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {

    UserProfileRow findProfileById(@Param("id") long id);

    int updateProfile(
        @Param("id") long id,
        @Param("displayName") String displayName,
        @Param("email") String email,
        @Param("expectedVersion") int expectedVersion
    );
}
```

XML:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">

    <resultMap id="userProfileRowMap"
               type="com.example.user.persistence.UserProfileRow">
        <id column="id" property="id"/>
        <result column="display_name" property="displayName"/>
        <result column="email" property="email"/>
        <result column="status_code" property="statusCode"/>
        <result column="created_at" property="createdAt"/>
        <result column="version" property="version"/>
    </resultMap>

    <select id="findProfileById" resultMap="userProfileRowMap">
        SELECT id,
               display_name,
               email,
               status_code,
               created_at,
               version
        FROM app_user
        WHERE id = #{id}
    </select>

    <update id="updateProfile">
        UPDATE app_user
        SET display_name = #{displayName},
            email = #{email},
            version = version + 1
        WHERE id = #{id}
          AND version = #{expectedVersion}
    </update>

</mapper>
```

Avoiding `SELECT *` prevents reading extra columns merely because the schema changes. The `UPDATE` statement also lists the allowed columns explicitly. Even if a DTO or another Java class gains `statusCode`, this mapper will not automatically update status.

`resultMap` handles mapping columns to Java properties. It is not the place to decide which JSON fields are published or whether a client is allowed to change account status.

## 7. Output DTO describes the communication contract

The example below uses Java 17:

```java
package com.example.user.api;

public enum UserState {
    ACTIVE,
    DISABLED
}
```

```java
package com.example.user.api;

import java.time.Instant;

public record UserProfileResponse(
    long id,
    String displayName,
    String email,
    UserState state,
    Instant registeredAt,
    int revision
) {
}
```

This DTO has no setters and accepts only data passed into its constructor. A `record` is convenient for data objects that are immutable across their components; if a component is a collection or mutable object, you must still consider copying and mutating its contents.

If the application uses an older Java version, you can use a regular class with `final` fields, a constructor, and getters. The goal of separating contracts does not depend on `record` syntax specifically.

## 8. Explicit conversion between the two models

```java
package com.example.user.application;

import com.example.user.api.UserProfileResponse;
import com.example.user.api.UserState;
import com.example.user.persistence.UserProfileRow;

public final class UserProfileAssembler {

    private UserProfileAssembler() {
    }

    public static UserProfileResponse toResponse(UserProfileRow row) {
        return new UserProfileResponse(
            row.getId(),
            row.getDisplayName(),
            row.getEmail(),
            toPublicState(row.getStatusCode()),
            row.getCreatedAt(),
            row.getVersion()
        );
    }

    private static UserState toPublicState(String statusCode) {
        if ("A".equals(statusCode)) {
            return UserState.ACTIVE;
        }
        if ("D".equals(statusCode)) {
            return UserState.DISABLED;
        }
        throw new IllegalStateException("Unsupported user state");
    }
}
```

The conversion step captures decisions that name-based property copying cannot figure out on its own:

- `statusCode` must be interpreted into a public state.
- `createdAt` is exposed under the name `registeredAt`.
- `version` is exposed as `revision` according to the concurrency control contract.
- Fields absent from the constructor have no automatic path into the DTO.

The example rejects an unknown status code. Another system might define a public `UNKNOWN` state, but it must be defined explicitly rather than silently turning anomalous data into `ACTIVE`.

Mapping-generation tools can be used when the number of types is large. Even then, configuration must still specify renamed fields, derived values, and how unmapped fields are handled. Tools do not replace decisions about what data may be exposed.

## 9. Input DTO is the allowlist of permitted changes

```java
package com.example.user.api;

public record UpdateUserProfileRequest(
    String displayName,
    String email,
    int expectedRevision
) {
}
```

The following fields are absent:

```text
id
passwordHash
internalNote
statusCode
createdAt
```

The target ID can come from the path or authenticated user context, depending on API design. Omitting `id` from the body does not automatically enforce access control; the service must still verify which profile the caller is allowed to edit.

`expectedRevision` is a concurrency-control condition actively supported by the API. It does not grant the client authority to write an arbitrary version number into the database. The mapper compares it with the existing version and increments the version itself when the update succeeds.

If users need to change account status, design a separate command with its own permissions and rules. Do not add `statusCode` to the profile-update DTO just to reuse a Java class.

## 10. Service owns validation, authorization, and transaction boundaries

An update flow might look like:

```java
public UserProfileResponse updateProfile(
        long targetUserId,
        UpdateUserProfileRequest request) {

    accessPolicy.requireCanEditProfile(targetUserId);
    validateProfileChange(request);

    int changed = userMapper.updateProfile(
        targetUserId,
        request.displayName(),
        request.email(),
        request.expectedRevision()
    );

    if (changed != 1) {
        throw new ProfileUpdateConflictException();
    }

    UserProfileRow row = userMapper.findProfileById(targetUserId);
    if (row == null) {
        throw new ProfileNotFoundException();
    }

    return UserProfileAssembler.toResponse(row);
}
```

This is the body of the application flow; `accessPolicy`, validation, and the exceptions are project-defined components. In Spring Boot, this flow can be placed in a service with an appropriate transaction and a mapper wired to the same transaction management mechanism.

Responsibilities to keep clear:

- **Input validation**: name length, email format and length, valid range for revision, and other API constraints.
- **Authorization**: whether the caller is allowed to edit the target profile.
- **Business rules**: which states permit changing email, whether re-verification is needed.
- **Persistence**: the update SQL statement and version condition.
- **Error translation**: turning conflicts, missing records, and database constraints into appropriate application errors.

`changed == 0` can occur either because the record does not exist or because the version did not match. The example uses a single conflict exception; an application may choose to distinguish them depending on requirements, information-disclosure policies, and additional queries.

Having a DTO does not mean validation or authorization is complete. A DTO only makes the data scope clearer.

## 11. Why avoid copying all properties?

Name-based copy utilities often make code shorter:

```java
copyProperties(request, persistenceObject);
```

At an external boundary, however, this easily introduces implicit coupling:

- Adding a property with the same name to both classes can cause it to be written without an explicit decision.
- It fails to distinguish client-owned fields from server-owned fields.
- It makes status-code translation, data normalization, or missing-value handling harder to express.
- It can overwrite fields with `null` unintentionally.

Explicit conversion or strictly configured mapping turns a field change into a reviewable code change. On the update path, SQL with an explicit column list remains an essential layer of control.

Avoid accepting a DTO, converting it into a "full object" with many unset fields, and then calling an update statement that writes every column. Missing fields can wipe out existing data in the database.

## 12. Separating types does not automatically solve partial updates

Suppose a PATCH endpoint receives:

```json
{
  "displayName": "Minh mới"
}
```

You need to distinguish three states for a clearable field:

1. Field omitted: keep existing value.
2. Field present with a value: update.
3. Field present with `null`: clear or reject according to the contract.

A Java DTO using only `String email` may not preserve the difference between "omitted" and "sent null," depending on how binding works. Do not automatically treat `null` as "ignore" for every endpoint.

You can design DTOs with presence tracking, use a suitable patch format, or split commands by action. Only then should the mapper generate the corresponding SQL. Dynamic SQL must ensure only valid columns can be updated and never allow clients to choose arbitrary column names.

This problem belongs to the update contract, not an automatic side effect of renaming a class to `Request`.

## 13. Can SQL map directly to a read DTO?

Yes, as long as you understand the degree of coupling you are accepting.

For instance, a read-only reporting screen might have a projection:

```text
CustomerSalesView
    customerId
    customerName
    completedOrderCount
    totalAmount
```

MyBatis can map an aggregation query directly into a type dedicated to that use case. You do not have to create an intermediate object with identical fields just to copy them over.

What must be distinguished is:

- **Internal read projection**: a type designed around a specific query or use case.
- **Public DTO**: a type carrying a contract with clients, message consumers, or partners.

Letting two roles share a single type is an architectural decision, not an absolute prohibition. It is easier to accept for small internal screens with a shared change cadence and no sensitive data. With public APIs, multiple consumers, or differing change schedules, separating them usually gives better control.

If mapping into a constructor or record, configure constructor mapping or the appropriate support mechanism in your project's MyBatis setup. Switching `resultType` to an immutable DTO does not guarantee every constructor will be resolved properly on its own.

## 14. Package dependency rules

One feature-based organization:

```text
com.example.user
    api
        UpdateUserProfileRequest
        UserProfileResponse
        UserState
        UserController
    application
        UserProfileService
        UserProfileAssembler
    persistence
        UserMapper
        UserProfileRow
```

With this structure:

- `persistence` does not need to import HTTP DTOs just for the mapper to function.
- `api` does not directly return `UserProfileRow`.
- `application` orchestrates and performs conversion between the two sides.

Projects using another architecture may place a repository interface in the application or domain layer and have a MyBatis adapter implement it. That is a deeper dependency-separation step, not a prerequisite for separating DTOs from persistence types.

Package layout only reveals intent. If the controller still returns a persistence object located in another package, the boundary is not being upheld.

## 15. Watch out for collections, lazy loading, and caching

Do not let a serializer traverse an unbounded persistence object graph on its own. Accessing associations or collections can:

- Trigger additional queries if lazy loading is configured.
- Cause N+1 queries that are not obvious in the service flow.
- Hit circular references between objects.
- Depend on session state or data-loading state.
- Expose more data than the endpoint needs.

DTOs should explicitly define the depth of returned data. The service actively loads the necessary data and constructs the DTO within the appropriate boundary.

Also avoid mutating a mapper result object directly to "temporarily clear" fields before returning it. In certain caching paths or within the same session, the result object might be reused. Converting to a dedicated DTO is clearer than setting `passwordHash = null` on a persistence object and hoping there are no side effects.

If a DTO contains a list, consider copying it to prevent unintended mutation. An externally unmodifiable list does not automatically make mutable elements inside it immutable.

## 16. Testing meaningful boundaries

### 16.1. Testing MyBatis mapping

Use a test database to verify:

- Aliases and `resultMap` populate properties accurately.
- Timestamp types and status codes are read according to conventions.
- The profile query does not read unnecessary secret columns.
- Updates modify only name, email, and version.
- Mismatched versions do not overwrite data.

Checking how updates behave matters more than asserting which setters a Java object has. Sending an unexpected extra field must not lead to changing internal columns.

### 16.2. Testing conversion

Cases worth testing:

| Persistence input | Expected DTO |
|---|---|
| `statusCode = "A"` | `state = ACTIVE` |
| `statusCode = "D"` | `state = DISABLED` |
| Unsupported status code | Error behavior or fallback per contract |
| Valid `createdAt` | `registeredAt` preserves exact instant |
| `version = 7` | `revision = 7` |

You do not need to test every simple getter and setter. Focus on renames, semantic translations, omitted fields, and data errors.

### 16.3. Testing the output contract

If the application uses Jackson, you can serialize using the application's configured `ObjectMapper` and verify the exact field set. Illustrative test snippet:

```java
String json = objectMapper.writeValueAsString(response);
JsonNode node = objectMapper.readTree(json);

Set<String> actualFields = new HashSet<>();
node.fieldNames().forEachRemaining(actualFields::add);

assertEquals(
    Set.of(
        "id",
        "displayName",
        "email",
        "state",
        "registeredAt",
        "revision"
    ),
    actualFields
);
```

The types in this snippet are Jackson's `JsonNode` and `java.util`'s `Set` and `HashSet`; `assertEquals` comes from the testing framework in use. Using the application's serializer also tests actual naming, timestamp, and enum rules.

Checking the exact field set catches accidental additions of new fields. For requests, establish the policy for unknown fields (reject or ignore) and verify they cannot alter columns outside the allowed list.

## 17. Migrating a system currently sharing classes

This can be done endpoint by endpoint:

1. Document the current request and response contracts.
2. Create an output DTO containing only the fields intentionally published.
3. Add explicit mapping and serialization tests.
4. Switch the controller or consumer to return the new DTO.
5. Create an input DTO matching only the permitted operations.
6. Narrow the update SQL and test that disallowed columns remain untouched.
7. Keep the persistence type on the mapper side, then move on to the next endpoint.

Do not rename API fields at the same time solely because you are splitting classes. Code-structure refactoring and external-contract changes can be managed independently. If the contract must change, provide an appropriate transition plan for existing consumers.

A subsequent schema migration can rename columns or change status encodings without forcing clients to change, as long as the mapper and conversion layer continue producing the committed DTOs.

## 18. Practical guidelines

| Situation | Appropriate organization |
|---|---|
| Endpoint reads only a few profile columns | Small persistence projection and explicit output DTO |
| Authentication flow needs password hash | Separate query and result type; do not reuse profile response |
| Client updates a few fields | Dedicated request and update SQL with explicit column allowlist |
| Rich status-transition rules | Dedicated commands and domain model, not just field copying |
| Simple internal report | Direct projection acceptable after weighing coupling |
| Public API with multiple consumers | Prefer dedicated DTO contracts and serialization tests |
| Need to hide fields before returning | Create a separate DTO instead of mutating existing persistence objects |

The persistence model serves querying and writing data; the DTO serves a communication contract. Keeping these two roles distinct lets MyBatis continue mapping SQL directly while giving the application precise control over data crossing external boundaries.