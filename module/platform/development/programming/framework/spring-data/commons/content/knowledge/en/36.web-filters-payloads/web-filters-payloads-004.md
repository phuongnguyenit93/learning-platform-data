# Restricting Filterable Properties and Excluding Sensitive Fields

A search endpoint should not implicitly allow clients to filter on every property of an entity. A domain may contain tenant IDs, permissions, authentication secrets, internal risk scores, or metadata that callers must not use as query conditions.

This lesson belongs to the **Web Filters and Payloads** chapter of the **SPRING_DATA_COMMONS** module. The objective is to build a bounded filter contract, illustrated with Querydsl Web Support, while distinguishing filtering permissions from reading, sorting, and writing permissions. Commons provides the abstractions; Querydsl, Query by Example, and projection execution capabilities must be verified against the store in use.

## 1. One Property Has Multiple Distinct Usage Permissions

Consider an account domain with these properties:

```text
id
displayName
status
tenantId
passwordHash
recoveryToken
mfaSecret
roles
internalRiskScore
deleted
createdBy
lastModifiedBy
```

The fact that a property exists in Java does not mean it is permitted to appear in every HTTP contract.

Four separate questions must be answered:

| Permission type | Question |
| --- | --- |
| Filter | Can the client use this property to select records? |
| Sort | Can the client use this property to determine ordering? |
| Read | Is this property allowed to appear in the response? |
| Write | Can the client supply a value to modify this property? |

Example policy for an authorized internal account directory API:

| Property | Filter | Sort | Directory response | Update displayName payload |
| --- | --- | --- | --- | --- |
| `id` | No in this general filter | Yes | Yes | No |
| `displayName` | Yes | Yes | Yes | Yes |
| `status` | Yes, within allowed value set | No | Yes | No |
| `tenantId` | Server-determined | No | No | No |
| `passwordHash`, `recoveryToken`, `mfaSecret` | No | No | No | No |
| `roles`, `internalRiskScore` | No | No | No | No |
| `deleted`, `createdBy`, `lastModifiedBy` | Not accepted arbitrarily from client | No | No | No |

This is an illustrative contract, not a rule that status or display name is always public in every system. An admin API may have different permissions and should express them through a separate contract.

## 2. Hiding a Field in JSON Does Not Prevent Filtering on It

Suppose the response only contains:

```json
{
  "id": 42,
  "displayName": "Lan",
  "status": "ACTIVE"
}
```

If the endpoint still accepts a condition on an internal field, results can vary based on that field's value. Clients can observe empty vs. non-empty lists or total item counts even when the field is not serialized.

Therefore:

- Output DTOs or projections control the exposed representation.
- Filter allowlists control properties used for querying.
- Data scope policies control which records the caller can access.
- Write policies control which mutations are permitted.

A JSON-hiding annotation does not replace the other three policies. Likewise, disallowing filtering by `roles` does not mean clients are prevented from sending `roles` in another update payload.

## 3. Prefer an Allowlist Over Simply Listing Forbidden Fields

### 3.1. A Denylist Easily Misses Changes as the Domain Evolves

One configuration approach might exclude:

```text
passwordHash, recoveryToken, mfaSecret
```

This expresses some current prohibitions. But if the domain later adds `internalRiskScore`, the new property may inadvertently enter a broad binding mechanism.

For an endpoint with a small filter surface, a more controllable approach is publishing the exact permitted fields:

```text
Filter fields:
- displayName
- status

Other fields:
- Not used as filters on this endpoint.
```

Adding a property to the entity then does not automatically expand the search contract.

### 3.2. The Contract Also Includes Operators and Value Counts

"Allow filtering displayName" is still not specific enough. You must specify:

| Aspect | Illustrative policy |
| --- | --- |
| Parameter name | `displayName` |
| Operator | Substring contains, case-insensitive |
| Value count | Exactly one if supplied |
| Empty string | Rejected |
| Length | 2 to 80 characters |
| Status | One value in `ACTIVE`, `SUSPENDED` |
| No filters supplied | Returns data within permitted scope per endpoint policy |

Do not implicitly allow arbitrary operator expressions, regex, or nested paths simply because the root field is listed.

A "contains" search can be more expensive than equality matching. Property policies must go hand-in-hand with value limits and an assessment of the store's query capabilities; do not assume all filter operations can use the same index type.

## 4. Restricting Properties with QuerydslBindings

The Querydsl examples below assume:

- Example code uses Java 17 or higher.
- The application uses Spring MVC with appropriate Querydsl Web Support registered.
- Compatible Querydsl dependencies are present and Q-types have been generated.
- Domain `Account` has Q-type `QAccount`, with string `displayName` and enum `status`.
- The store and repository actually support Querydsl execution; Spring Data JPA is one illustrative context that can be used.
- Code snippets show individual integration pieces, not a standalone application already including mappings and data configuration.

### 4.1. Customizer Opening Only Two Properties

```java
import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;

public class PublicAccountBindings
        implements QuerydslBinderCustomizer<QAccount> {

    @Override
    public void customize(
            QuerydslBindings bindings,
            QAccount root) {

        bindings.excludeUnlistedProperties(true);
        bindings.including(root.displayName, root.status);

        bindings.bind(root.displayName)
                .first((path, value) ->
                        path.containsIgnoreCase(value));

        bindings.bind(root.status)
                .first((path, value) ->
                        path.eq(value));
    }
}
```

`excludeUnlistedProperties(true)` restricts properties that are not explicitly listed or bound. `including(...)` specifies the permitted property set. Per-path bindings define how values are interpreted.

These APIs are documented in [QuerydslBindings](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/binding/QuerydslBindings.html). The `customize(bindings, root)` extension point belongs to [QuerydslBinderCustomizer](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/binding/QuerydslBinderCustomizer.html).

Do not treat the current list as immune to future configuration changes: if an explicit binding for another property is added later, evaluate it as a change to the HTTP contract.

### 4.2. Attaching the Customizer to the Exact Endpoint Parameter

The handler signature can use:

```java
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Pageable;
import org.springframework.data.querydsl.binding.QuerydslPredicate;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedModel;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/api/accounts")
PagedModel<AccountSummary> search(
        @QuerydslPredicate(
                root = Account.class,
                bindings = PublicAccountBindings.class)
        Predicate clientPredicate,
        @RequestParam
        MultiValueMap<String, String> parameters,
        @PageableDefault(size = 20, sort = "id")
        Pageable pageable) {

    requireAllowedParameters(parameters);

    return new PagedModel<>(
            queries.search(
                    clientPredicate,
                    checkedPageable(pageable)));
}
```

The handler snippet sits inside a controller where `queries` is an application service. The two helpers are explained in later sections. The example uses `org.springframework.data.web.PagedModel`, which requires Spring Data Commons 3.3 or later.

`root = Account.class` explicitly names the domain for predicate construction; the response DTO does not necessarily provide enough information to infer that domain. The `bindings` attribute selects the customizer for this parameter; see the [QuerydslPredicate API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/binding/QuerydslPredicate.html).

Declaring a customizer class without wiring it into the active configuration mechanism does not guarantee the endpoint enforces the intended policy.

### 4.3. .first Is Not Single-Value Input Validation

The `.first(...)` binding uses the first value when multiple values are present. If the contract requires only a single status, you must validate requests such as:

```http
GET /api/accounts?status=ACTIVE&status=SUSPENDED
```

Do not let the frontend assume both values are applied when the binder only uses one. Validating the cardinality of raw parameters is a separate part of the contract.

## 5. Unbound Properties Can Be Ignored Rather Than Returning 400

An important point: blocking a property from binding does not mean every request containing that property is automatically rejected at the HTTP layer.

For example:

```http
GET /api/accounts?internalRiskScore=10
```

If the binder ignores this property, the client predicate can become empty. The endpoint may return all results **within the server-permitted scope**, rather than returning an error.

The [QuerydslPredicateBuilder source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/querydsl/binding/QuerydslPredicateBuilder.java) demonstrates skipping unavailable paths. Therefore, distinguish:

| Goal | Mechanism |
| --- | --- |
| Do not use forbidden fields to construct a predicate | `QuerydslBindings` policy |
| Return an error when the request contains disallowed names | Raw parameter validation per the API contract |

For APIs choosing a rejection policy, you can use the following helper in the controller:

```java
import java.util.List;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.server.ResponseStatusException;

static void requireAllowedParameters(
        MultiValueMap<String, String> parameters) {

    Set<String> allowed = Set.of(
            "displayName", "status", "page", "size", "sort");

    for (String name : parameters.keySet()) {
        if (!allowed.contains(name)) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Unsupported query parameter");
        }
    }

    for (String name : List.of(
            "displayName", "status", "page", "size")) {

        List<String> values = parameters.get(name);

        if (values != null && values.size() != 1) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Expected a single parameter value");
        }
    }

    String displayName = parameters.getFirst("displayName");

    if (displayName != null
            && (displayName.isBlank()
                || displayName.length() < 2
                || displayName.length() > 80)) {

        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Invalid displayName filter");
    }

    String status = parameters.getFirst("status");

    if (status != null
            && !Set.of("ACTIVE", "SUSPENDED").contains(status)) {

        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Invalid status filter");
    }
}
```

This helper only performs the checks shown in the code. Page/size parsing rules, size limits, and type conversion error reporting must be configured consistently in the application.

Argument resolvers may perform conversion before entering the handler body. Therefore, conversion errors still need to be mapped to an appropriate response by the application's error-handling configuration; do not assume all errors pass through the helper.

If the API renames pagination parameters, uses qualifiers, or aliases filters, the raw parameter allowlist must change accordingly. Do not omit `sort` altogether just to make the name check list shorter.

## 6. Data Scope Conditions Must Be Enforced by the Server

Excluding `tenantId` from the filter list does not automatically add a tenant condition to the query.

Ensure:

```text
Final condition
    = server-permitted data scope
      AND client-permitted conditions
```

Example repository with Querydsl support:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

interface AccountRepository
        extends CrudRepository<Account, Long>,
                QuerydslPredicateExecutor<Account> {
}
```

Service-layer logic can include:

```java
import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<AccountSummary> search(
        Predicate clientPredicate,
        Pageable pageable) {

    String tenantId = tenantContext.requireTenantId();
    QAccount account = QAccount.account;

    BooleanBuilder effective = new BooleanBuilder();
    effective.and(account.tenantId.eq(tenantId));
    effective.and(account.deleted.isFalse());
    effective.and(clientPredicate);

    return repository.findAll(effective, pageable)
            .map(value -> new AccountSummary(
                    value.getId(),
                    value.getDisplayName(),
                    value.getStatus()));
}
```

Assume `tenantContext` retrieves the valid tenant from an authenticated and authorized context, not arbitrarily from a query parameter; in the example domain, tenant ID is a string. The illustrative policy permits reading the directory within the current tenant and excludes soft-deleted records.

`AccountSummary` can be defined as:

```java
record AccountSummary(
        Long id,
        String displayName,
        AccountStatus status) {
}
```

`AccountStatus` is the domain enum. Getters and Q-paths in the example must match actual mappings.

When the client predicate is empty, tenant and soft-delete conditions still remain. Never place these mandatory conditions inside a binding that only triggers when the client sends a parameter.

Do not combine scope with OR:

```text
current tenant OR client condition
```

That combination can allow a client condition to expand results outside the tenant. Both the content and total element count in the response must be based on the same query scope.

## 7. Sort Requires Its Own Allowlist

`QuerydslBindings` configuration does not replace validating properties in `Sort`.

Clients can still send:

```http
GET /api/accounts?sort=internalRiskScore,desc
```

Even when this field does not appear in JSON, the ordering can leak relationships between values or trigger undesirable queries.

Illustrative helper allowing sorting only by id and name:

```java
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

static Pageable checkedPageable(Pageable input) {
    Set<String> allowed = Set.of("id", "displayName");

    for (Sort.Order order : input.getSort()) {
        if (!allowed.contains(order.getProperty())
                || order.isIgnoreCase()) {

            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Unsupported sort");
        }
    }

    Sort sort = input.getSort();

    if (sort.getOrderFor("id") == null) {
        sort = sort.and(Sort.by("id").ascending());
    }

    return PageRequest.of(
            input.getPageNumber(),
            input.getPageSize(),
            sort);
}
```

This example assumes receiving a paged `Pageable` from handler configuration. It intentionally rejects the ignore-case option in sort; if the application wants to support it, a policy matching the data type and store is required.

The list of filterable fields and sortable fields may differ. In this contract, id is sortable but not in the general filter; status is filterable but not sortable.

Do not assume nested paths like `profile.privateEmail` or `credentials.recoveryToken` are allowed simply because they can be expressed as strings. Publish only the exact accepted paths.

## 8. Write Payloads Require Their Own Contract

### 8.1. Do Not Bind a Rename Payload Directly to the Entire Entity

An endpoint to update display name should only accept the data needed for that use case:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

record UpdateDisplayNameRequest(
        @NotBlank
        @Size(max = 80)
        String displayName) {
}
```

The controller can use `@Valid @RequestBody UpdateDisplayNameRequest`, and the service loads the record within the permitted scope and invokes only the rename operation.

Do not map the entire JSON payload onto the entity by copying every matching property name. `roles`, `tenantId`, or auditing metadata must not change simply because the client sent extra keys.

A DTO containing only displayName constrains the accepted input structure. Whether unknown JSON properties cause an error or are ignored depends on deserialization configuration and the API contract. If you want to reject extra fields, configure and verify that policy; do not infer it solely from the record definition.

### 8.2. WebDataBinder Is Not a Global Querydsl or Jackson Configuration

For property binding on model attributes, you can configure:

```java
import org.springframework.web.bind.WebDataBinder;
import org.springframework.web.bind.annotation.InitBinder;

@InitBinder("profileForm")
void initProfileForm(WebDataBinder binder) {
    binder.setAllowedFields("displayName");
}
```

This configures Spring MVC's corresponding data binding mechanism. It is not a global allowlist automatically applied to Querydsl filters.

For JSON `@RequestBody`, content is read via HTTP message converters. Do not use `setAllowedFields` as proof that Jackson deserialization has been restricted to specific properties. The binder's role is described in [InitBinder](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-initbinder.html), while body handling is in [RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html).

Designing use-case-specific DTOs remains necessary; constructor binding and property binding should also not be treated as the same processing path.

### 8.3. Projection Payloads Do Not Complete a Write Policy on Their Own

Spring Data has a mechanism for binding payloads via projections in supported configurations. An interface exposing only displayName helps describe the data the application wants to read, but it does not automatically decide account update permissions, handling of extra fields, or server-owned fields.

The service must still identify the record being modified and explicitly map permitted changes.

## 9. Applying the Same Principles Without Querydsl

If the store does not support the Querydsl execution path under consideration, accept a dedicated filter DTO and translate it into derived queries, Query by Example, or appropriate queries. Do not add a Querydsl dependency and assume every store gains the same capability.

With Query by Example:

- Construct the probe from selected fields; do not bind the entire request onto an entity and immediately use it as a probe.
- Watch primitive properties because their default values can participate in conditions.
- Use appropriate matchers to ignore unwanted paths.
- Ensure mandatory scope conditions do not become optional OR branches when switching to matching-any mode.

Null, primitive, and matcher behavior is described in [Spring Data Commons Query by Example](https://docs.spring.io/spring-data/commons/reference/query-by-example.html).

If mandatory scope and desired filters cannot be expressed together with the active mechanism, choose another query approach supported by the store. Never weaken data-scoping requirements just to keep a single abstraction.

Metadata such as createdBy, lastModifiedBy, or deleted are also domain properties requiring explicit policies. Auditing support does not automatically prevent them from being accepted from an overly permissive DTO or filter configuration.

## 10. Verifying Policy Through Endpoint Behavior

A bounded contract should be observed through both data and HTTP errors:

| Scenario | Expected outcome under illustrative contract |
| --- | --- |
| `displayName=Lan` | Filters using case-insensitive contains |
| `status=ACTIVE` | Applies allowed status value |
| `status=ACTIVE&status=SUSPENDED` | Rejected because this filter is single-valued |
| Sensitive field sent as query | Does not join predicate; strict API returns an error |
| Non-existent parameter name | Does not accidentally become a broad query unknown to the client |
| `sort=internalRiskScore,desc` | Rejected by sort policy |
| Sensitive nested path | Not permitted for filtering or sorting |
| No filters supplied | Preserves tenant scope and mandatory conditions |
| Client sends another tenant | Cannot override the server-determined scope |
| Domain adds a new internal field | Does not automatically open that field as a filter |
| Rename payload includes roles | Does not alter roles |
| Response uses secret-free DTO | Secrets do not appear in body or error metadata |

A sensitive field must be considered across every path where it could be used. An explicit contract combining property allowlists, value validation, server-managed scope conditions, separate sort validation, and use-case DTOs keeps Spring Data abstractions within the exact boundaries your application intends.
