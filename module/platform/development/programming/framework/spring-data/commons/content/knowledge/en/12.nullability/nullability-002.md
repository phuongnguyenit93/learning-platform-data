# Optional for Single Results and API Design Using Optional

## Lesson Objectives

`Optional<T>` makes it explicit that a method may find a value or find no value. In Spring Data, it is a useful return type for single-result query methods. Its value lies in the API contract: callers see and handle the missing-data case instead of accidentally using a null reference.

After this lesson, you will be able to:

- Correctly read the contract of a repository method returning `Optional<T>`.
- Distinguish no results, invalid input, and failed queries.
- Choose `map`, `flatMap`, `filter`, `ifPresent`, `orElseGet`, or `orElseThrow` according to your needs.
- Decide when a service should keep returning `Optional` and when it should require data to exist.
- Design the boundaries between repositories, domains, DTOs, and external APIs without overusing `Optional`.

The examples use `java.util.Optional` in synchronous repositories. Spring Data Commons provides the shared abstractions; the store module determines query method support, mapping, and execution behavior. Do not automatically generalize these examples into a contract for every store type or reactive repository.

## 1. What Does `Optional` Express in a Query Result?

Assume an account domain with the following properties:

```text
Account
├── id: Long
├── tenantId: String
├── loginName: String
├── displayName: String
├── recoveryEmail: String, may be missing
└── enabled: boolean
```

Business rules require `loginName` to be unique within a tenant. The lookup predicate must include this exact scope, and uniqueness must be enforced by an appropriate mechanism in the store.

Illustrative repository:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

interface AccountRepository extends CrudRepository<Account, Long> {

    Optional<Account> findByTenantIdAndLoginName(
            String tenantId, String loginName);

    List<Account> findByTenantIdAndEnabledTrue(String tenantId);
}
```

The `Account` domain type must be mapped and the repository must be enabled by a store module that supports these methods.

For a query method returning a single result:

| Query result | Expected behavior |
| --- | --- |
| No matching account | `Optional.empty()` |
| Exactly one matching account | `Optional` containing that account |
| Multiple matching accounts | Result size error; does not automatically pick one account |

`Optional` does not add a single-record limit to the query. If multiple results are returned, Spring Data may throw `IncorrectResultSizeDataAccessException` through the corresponding module's exception translation mechanism. Underlying details depend on the store and provider.

There is also no rule that all errors are converted into `Optional.empty()`. Connection failures, query syntax errors, or data mapping errors remain errors. Empty values are strictly for the no-result case defined by the contract.

## 2. Nullability Has Multiple Independent Axes

A signature returning `Optional<Account>` does not decide everything related to null:

| Aspect | Question |
| --- | --- |
| Input nullability | Are `tenantId` or `loginName` allowed to be null? |
| Container nullability | Does the method really always return a non-null `Optional`? |
| Account presence | Is the `Optional` empty or present? |
| Property nullability | Can an account have `recoveryEmail = null`? |

These four concerns must be specified separately.

For example, `CrudRepository.findById(...)` returns `Optional`, but that does not allow calling `findById(null)`. The identifier parameter of that API must be non-null; null is an input error, not a request to look up a nonexistent identifier.

Likewise, a present `Optional<Account>` does not mean all properties of `Account` are non-null. It only confirms that the container holds an object.

Project nullability annotations and conventions can help analysis tools or infrastructure check the contract. Use the mechanism supported by your current Spring and module versions, and do not confuse them with business value validation such as empty strings or invalid login names.

## 3. The `Optional` Container Must Have a Valid Value

Three basic ways to construct one:

```java
Optional<Account> missing = Optional.empty();

Optional<Account> present = Optional.of(account);

Optional<Account> fromNullable = Optional.ofNullable(possiblyNullAccount);
```

| Construction | Meaning |
| --- | --- |
| `Optional.empty()` | No value |
| `Optional.of(value)` | Must have a non-null value; null throws `NullPointerException` |
| `Optional.ofNullable(value)` | Null becomes empty; non-null becomes present |

A method declared to return `Optional<Account>` must return `Optional.empty()` when there is no data, instead of returning null:

```java
// Violates the intended contract of an Optional-returning API.
return null;
```

If the container itself can be null, callers have to check both null and emptiness. The contract becomes awkward to use and defeats its original purpose.

This also applies to fake repositories or mocks in tests: the not-found case must be represented with `Optional.empty()`, not an arbitrary null value.

### Do Not Re-Wrap an Existing Optional

When the repository already returns `Optional<Account>`, use that result directly:

```java
Optional<Account> account =
        repository.findByTenantIdAndLoginName(tenantId, loginName);
```

Wrapping it with `Optional.ofNullable(...)` produces `Optional<Optional<Account>>`. The outer container adds no useful information if the repository contract already guarantees returning a non-null `Optional`.

If you are integrating a legacy API that returns null, `ofNullable` can be appropriate at that boundary. It is not a way to hide a new API violating its own `Optional`-returning contract.

## 4. Choosing an Operation Based on What You Want to Do

### 4.1. `map`: Transform the Value When Present

Assuming `Account` has the corresponding getters:

```java
Optional<Long> accountId = repository
        .findByTenantIdAndLoginName(tenantId, loginName)
        .map(Account::getId);
```

If the account is absent, the mapper does not run. If the account is present, the mapper produces the next value.

An important property of `map` is that if the mapper returns null, the result becomes `Optional.empty()`. This can be useful, but it can also erase the distinction between no account and an account whose property is null.

```java
Optional<String> recoveryEmail = repository
        .findByTenantIdAndLoginName(tenantId, loginName)
        .map(Account::getRecoveryEmail);
```

An empty result can come from two situations:

1. No account was found.
2. An account was found, but it has no recovery email.

Use this contract only when callers do not need to distinguish the two situations. If they must distinguish them, keep the account object or return a more explicitly structured view/status.

### 4.2. `flatMap`: Chain a Lookup That Also Returns Optional

If the transformation function already returns an `Optional`, use `flatMap` to avoid nested containers:

```java
Optional<String> recoveryEmail = repository
        .findByTenantIdAndLoginName(tenantId, loginName)
        .flatMap(account ->
                Optional.ofNullable(account.getRecoveryEmail()));
```

This example still collapses the two missing-data reasons mentioned above; `flatMap` only handles container shape and does not add a reason code on its own.

Easy rule to remember:

```text
T -> U              use map
T -> Optional<U>    use flatMap
```

The function passed to `flatMap` must return a valid `Optional`, never null.

### 4.3. `filter`: Keep Only Values Matching a Condition

```java
Optional<Account> enabledAccount = repository
        .findByTenantIdAndLoginName(tenantId, loginName)
        .filter(Account::isEnabled);
```

If the account exists but is disabled, the result also becomes empty. That is a decision about what information the API exposes.

If the domain needs to distinguish “does not exist” from “is disabled”, fetch the account first and check its status in a separate step. Do not use `filter` and expect `Optional` to retain the reason it was excluded.

Filtering on `Optional` executes in Java after the repository call. It does not automatically add an `enabled = true` condition to the datastore query.

### 4.4. `ifPresent`: Perform an Action When Present

```java
repository.findByTenantIdAndLoginName(tenantId, loginName)
        .ifPresent(this::recordAccountVisit);
```

This example fits when no action is needed if the account is absent. If both the present and absent branches require substantial logic, an explicit control structure in the service can be easier to read than a long lambda chain.

`ifPresent` does not open a transaction or save changes automatically. Any side effects of `recordAccountVisit` must follow the application's own contract.

## 5. Choosing Behavior When Data Is Absent

### 5.1. `orElse`: Use an Existing or Cheap Fallback Value

```java
String label = displayName.orElse("Unnamed account");
```

Here `displayName` is an `Optional<String>`. A string constant is a simple fallback with no significant work to defer.

### 5.2. `orElseGet`: Compute the Fallback Only When Optional Is Empty

Compare two independent calls:

```java
AccountView first = result.orElse(buildFallbackView());

AccountView second = result.orElseGet(this::buildFallbackView);
```

`result` is `Optional<AccountView>`; `buildFallbackView()` is an application method that builds a fallback view.

- With `orElse`, the argument expression `buildFallbackView()` is evaluated before the method call, even when `result` is already present.
- With `orElseGet`, the supplier is invoked only when `result` is empty.

If the fallback is expensive or has side effects, this difference affects actual runtime behavior. Creating a new entity and writing it to the database belongs in an explicit business flow, not hidden inside an inconspicuous fallback expression.

Both fallback values and suppliers must still satisfy the output contract. Returning null at the end of the chain brings ambiguity back into the API if the caller expects a non-null view.

### 5.3. `orElseThrow`: The Operation Requires Data

```java
Account account = repository
        .findByTenantIdAndLoginName(tenantId, loginName)
        .orElseThrow(AccountNotFoundException::new);
```

This is how a potentially absent repository result is turned into a mandatory requirement at the business layer. Choose an exception type that describes the situation rather than relying on a generic container-unwrapping error.

`orElseThrow` runs only when `Optional.empty()` is received. If the repository already threw a multiple-result error or an infrastructure error, execution never reaches this Optional handling step.

### 5.4. `get()` Requires an Established Guarantee

```java
Account account = result.get();
```

When empty, `get()` throws `NoSuchElementException`. Looking at that line alone, a reader cannot tell what condition guarantees a value is present.

A preceding `isPresent()` check can establish the necessary condition. However, in many application APIs, `map`, `ifPresent`, or `orElseThrow` states the intent right at the call site and reduces manual container unwrapping.

## 6. Designing Service APIs: Lookup and Mandatory Requirement

A single repository method can be reused for two service operations:

```text
findAccount(...)     → may not exist, returns Optional<AccountView>
requireAccount(...)  → must exist for this operation, returns AccountView or throws
```

Example view using a Java record in a project with a compatible language level:

```java
record AccountView(Long id, String loginName, String displayName) {

    static AccountView from(Account account) {
        return new AccountView(
                account.getId(),
                account.getLoginName(),
                account.getDisplayName()
        );
    }
}
```

Service:

```java
import java.util.Optional;

public class AccountService {

    private final AccountRepository repository;

    public AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    public Optional<AccountView> findAccount(
            String tenantId, String loginName) {

        requireText(tenantId, "tenantId");
        requireText(loginName, "loginName");

        return repository
                .findByTenantIdAndLoginName(tenantId, loginName)
                .map(AccountView::from);
    }

    public AccountView requireAccount(
            String tenantId, String loginName) {

        return findAccount(tenantId, loginName)
                .orElseThrow(AccountNotFoundException::new);
    }

    private static void requireText(String value, String parameter) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    parameter + " must have a value");
        }
    }
}

class AccountNotFoundException extends RuntimeException {

    AccountNotFoundException() {
        super("No matching account found.");
    }
}
```

Contracts made explicit in this example:

- Null or blank inputs are request errors, not not-found results.
- `findAccount` preserves absence as a valid result.
- `requireAccount` requires data for the current operation.
- The repository returns the entity; the service maps it to a view.
- `AccountView.from` always creates a non-null view when given a valid account.

Checking for non-blank text is not equivalent to normalizing login names, checking permissions, or determining a trusted tenant. Those rules must be enforced by the application at the appropriate place.

### Why Should the Repository Not Decide All Business Errors?

The same nonexistent account can carry different meanings:

| Operation | How absence is interpreted |
| --- | --- |
| Check whether a login name is already taken | May be a normal status |
| View the profile page of a specific account | May be resource not found |
| Execute an operation requiring an account | A business error to report clearly |

The repository expresses data retrieval. The service or calling layer decides what missing data means for a specific operation.

## 7. Internal Contracts and External APIs Must Be Connected Explicitly

A Java method returning `Optional<AccountView>` does not automatically determine the HTTP status code or JSON shape.

Examples of API design choices:

| Situation | Possible response shape |
| --- | --- |
| Requested resource exists | Return success representation of the resource |
| No resource at a detail endpoint | Not-found response per API conventions |
| List query has no elements | Empty list per endpoint contract |
| Optional feature not yet configured | A success status explicitly representing unconfigured state |
| Invalid input | Bad-request error response per validation rules |

These choices must be decided in the API contract. Do not rely on a serializer accidentally turning `Optional.empty()` into some JSON shape.

If `Optional` is exposed directly in a payload, the resulting shape also depends on the serialization tool and project configuration. A DTO with a well-defined schema keeps API consumers from having to understand internal Java types.

Likewise, do not turn every repository exception into a not-found response. A multiple-results error on a key meant to be unique or a connection failure requires a different handling path than a missing resource.

## 8. Should Optional Be Used for Parameters and Fields?

`Optional` being useful in return types does not mean every nullable reference should be replaced with `Optional`.

| Location | Consideration |
| --- | --- |
| Lookup result with at most one element | Usually a clear place to use `Optional<T>` |
| Service that may not find a view | Can continue returning `Optional<View>` |
| Repository parameter | Requires a contract supported by the store; do not assume empty skips the filter |
| Persisted entity field | Check store mapping; do not assume `Optional` is an appropriate persistent type |
| Outgoing DTO field | Define schema and serialization clearly before picking Java types |
| Multi-element result set | Typically uses an empty collection to express zero elements |

### 8.1. Optional as a Parameter Does Not Automatically Create Dynamic Queries

Suppose a UI allows filtering by recovery email. Three possible intents are:

1. Do not filter by email.
2. Return only accounts without an email.
3. Return accounts whose email equals a specific value.

A single `Optional<String>` only has two states: empty/present. Using empty without clearly defining its semantics cannot express all three intents.

Adding an `Optional<String>` parameter to a query method also does not automatically force Spring Data to drop the predicate when empty. A module may have its own parameter unwrapping behavior; you must still verify against the store and query type.

A cleaner design is to use a query criteria model with explicit states, pick distinct methods, or use a dynamic query API supported by the store. PATCH-style updates also need to distinguish omitting a field from requesting value removal; a standalone `Optional.empty()` does not solve that distinction by itself.

### 8.2. Optional Fields Are Not Automatically Persisted Properly

An `Optional<String> recoveryEmail` field in an entity is not automatically equivalent to a properly mapped nullable column or optional document field. You must verify what types the store mapper supports and may need an appropriate conversion mechanism.

In many models, the entity holds a nullable value according to the mapping contract and the service exposes an explicit lookup API externally. You can add a computed accessor returning Optional if useful, while ensuring that accessor is not mistaken for an unintended persistent property under the store's mapping rules.

### 8.3. An Empty Collection Already Expresses Zero Elements

```java
List<Account> accounts =
        repository.findByTenantIdAndEnabledTrue(tenantId);
```

Under the common Spring Data collection contract, having no results is represented by an empty collection. `Optional<List<Account>>` should appear only when the application genuinely has an additional state distinct from an empty list and has clearly defined that state.

Do not use nested containers just to avoid deciding what “no data” means. A good contract has fewer ambiguous states, not just more wrapper layers.

## 9. Do Not Let Optional Lose Necessary Information

All of the following operations can turn a result into empty:

```text
Repository does not find the account
map returns null
flatMap returns Optional.empty()
filter rejects the account by condition
```

If callers need to distinguish each cause, `Optional` is not a complete model for that business result. You may need a named status, a dedicated result type, or separate checking steps.

For example, for an operation that must distinguish a missing account from a disabled account, you can:

1. Look up and require that the account exists.
2. Check the enabled status.
3. Proceed or report a status error per the contract.

Using `filter(Account::isEnabled)` and treating every empty result as “not found” is only appropriate when you deliberately want to collapse those situations.

Conversely, there is no need to create a complex result type if callers only need to know whether a value exists or not. `Optional` fits those exact two states.

## 10. Presence Does Not Imply Uniqueness or Recency

### 10.1. Duplicate Data Is a Different Contract Failure

`Optional<Account>` does not create a unique constraint. If login names must be unique within a tenant, a store constraint matching the condition and normalization rules is required.

An empty lookup followed by `save` does not by itself prevent two concurrent requests from creating duplicate data. Appropriate write protection and conflict handling are needed.

Do not catch a multiple-results error and turn it into `Optional.empty()`: callers could mistakenly conclude the login name is unused and create more invalid data.

### 10.2. Picking One Among Multiple Candidates Requires Explicit Rules

If the business wants “the newest account”, you need a limit and ordering supported by the store. Returning `Optional` alone does not automatically select the first or newest record.

Conversely, adding `First`/`Top` just to make a multiple-results error disappear can hide duplicate data on a key that should be unique. Clearly distinguish selecting one valid candidate from enforcing that all data be unique.

### 10.3. Optional Does Not Hold Query Resources Open for You

A present `Optional<Account>` does not guarantee that every lazy relationship on the entity can be read at any arbitrary time. Transaction and persistence context lifecycles are still governed by the data access technology.

If the service needs to map to a view, read the required data within the appropriate resource scope. `Optional.map` is a Java operation; it does not automatically open an extra transaction.

## 11. Common Design Mistakes

| Usage | Consequence | Direction to fix |
| --- | --- | --- |
| Returning null from a method declared as Optional | Callers must also check for a null container | Return `Optional.empty()` or a present Optional |
| Calling `get()` without a guarantee | Empty Optional unwrapping errors are hard to tie to business logic | Use absence-handling operations that express intent |
| Using `orElse` with a fallback function that has side effects | Function may execute even when a value is present | Consider `orElseGet` and keep write flows explicit |
| Using `map` on a nullable property and always treating empty as missing entity | Loses distinction between two situations | Keep the entity/view or an appropriate status model |
| Using `filter` while still wanting to know why an item was excluded | Cause information is lost in Optional | Check separately or return a structured business result |
| Using an Optional parameter to implicitly skip filters | Query semantics become unclear or wrong | Define explicit criteria and verify store support |
| Catching all errors and returning empty | Infrastructure and data failures are hidden | Distinguish missing data from failed queries |
| Returning Optional directly in a payload without defining a schema | API depends on serialization configuration | Map responses according to the external contract |
| Using Optional expecting data to be automatically unique | Duplicates or multiple-result errors can still occur | Enforce keys in the data store |

## 12. Scenarios Worth Verifying

An Optional contract can be verified with cases that distinguish behavior:

- No account: repository returns empty; service preserves empty or throws a business error depending on the operation.
- One account: mapper is invoked and builds the correct view.
- Account with nullable property: verify whether the API intentionally collapses or distinguishes this state from a missing account.
- Disabled account: verify the meaning of `filter` or a separate check step.
- Null and blank inputs: handled per the validation contract, not treated as not found.
- Multiple results: not silently converted to empty.
- Fallback: executed only at the time the API promises to execute it.
- Result set with no elements: returns an empty collection when using multi-result query methods.

When using mocks or custom implementations, preserve the non-null contract of the container. When testing against a real store, also verify mapping, unique constraints, tenant conditions, and appropriate normalization rules.

## 13. Self-Check Exercises

### Exercise 1: Null Container

A method declares `Optional<Account>` but returns null when no account exists. Can that be treated as an equivalent way of representing empty?

**Answer hint:** No. Callers expect a valid Optional so they can continue using `map` or `orElseThrow`. You must return `Optional.empty()` for the no-result state.

### Exercise 2: Does the Fallback Run?

```java
AccountView view = result.orElse(buildFallbackView());
```

If `result` has a value, is `buildFallbackView()` called?

**Answer hint:** Yes. The argument expression is evaluated before `orElse` is called. Use `orElseGet` when you want to defer building the fallback until the Optional is empty.

### Exercise 3: Two Causes of Empty

After `repository.findBy...().map(Account::getRecoveryEmail)`, does an empty result always prove that the account does not exist?

**Answer hint:** No. The account may exist while the getter returns null. If callers need to distinguish the two, preserve the information in a more appropriate result shape.

### Exercise 4: Optional on Input

A filter needs to distinguish not filtering email, finding null emails, and finding emails equal to a specific value. Can a single `Optional<String>` with empty/present express all three states by itself?

**Answer hint:** No. You need a criteria model with explicit states or a corresponding query selection approach. Optional does not automatically govern dropping predicates in the repository.

### Exercise 5: Service and API

A repository returns empty for a nonexistent login name. Must every caller throw the exact same error?

**Answer hint:** No. A check operation may treat it as normal; an operation requiring the account can turn it into a business error. The external API maps the result according to the endpoint's contract.

### Exercise 6: Failed Query

A connection error occurs in a repository method returning Optional. Should it be converted to empty to simplify callers?

**Answer hint:** No. Empty means no results after a valid query, whereas a connection error is a query execution failure. Collapsing them causes callers to make wrong business decisions.

## Key Takeaways

- `Optional<T>` is a contract for single-result presence; the returned container must be non-null.
- Handle missing data with operations that clearly express intent, while understanding how `map`, `flatMap`, and `filter` can collapse states.
- `orElse` takes an already-evaluated value; `orElseGet` defers the supplier; `orElseThrow` turns empty into a mandatory requirement.
- Repositories, services, and external APIs each have distinct responsibilities regarding missing data.
- Optional does not validate input, generate dynamic queries, enforce uniqueness, or replace the store's mapping contract.