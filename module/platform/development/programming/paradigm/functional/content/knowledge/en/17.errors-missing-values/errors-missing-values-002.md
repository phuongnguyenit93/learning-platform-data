# Distinguishing No Result, Invalid Input, and Execution Failure

A function that looks up a customer by ID may return **no customer**. A user may enter an **invalid customer ID**. Or the system may **fail to reach the database** even though the entered ID is completely valid. If all three cases are represented by `null`, `Nothing`, or a generic `"An error occurred"` message, the program loses critical information: should it allow retrying the search, ask the user to fix the input, or alert on an infrastructure outage?

In **Functional Programming**, a strong design choice is to **represent each possibility with an explicit data type**. Purity, immutable data, and *sum types* help separate business logic from side effects, forcing calling code to consider the expected cases. Yet not every error should be turned into a value: unexpected programming bugs, unrecoverable environment failures, and task cancellation need to be handled appropriately for the execution boundary.

This lesson belongs to the **Errors and Missing Values** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to properly distinguish these three concepts, choose `Maybe`/`Option`, `Either`/`Result`, or exception mechanisms with sound justification, and combine them with `map`, `flatMap`/`bind`, and the I/O boundary layer.

After this lesson, you will be able to:

- Classify **no result**, **invalid input**, and **execution failure** according to the business contract.
- Choose data structures that accurately represent each state, even when they can occur together.
- Write general functions, preferring **pure functions** for data validation/transformation and isolating **side effects** at the boundary layer.
- Distinguish expected error handling via `Either`/`Result` from catching exceptions, retries, timeouts, and task cancellation.
- Avoid common pitfalls when using `null`, `undefined`, `Nothing`, HTTP status codes, or overly broad `catch` blocks.

## 1. Three distinct states in the same situation

Suppose a user submits the ID string `"42"` to look up a profile. Before responding, the system must evaluate:

1. **Is the input valid?** For example, the ID must be a positive integer within an allowed range.
2. **If valid, is there a matching profile?** An ID that has never existed may be a normal lookup result.
3. **During the lookup, did the system actually operate properly?** The database may time out, lose connection, or return a protocol error.

~~~text
ID string from user
         |
         v
  [Validate input]
     |          |
  Invalid     Valid
     |          |
     v          v
InputError   [Lookup]
               |      \
               |       \-- Connection lost/timeout --> ExecutionError
               |
          Profile exists?
            /    \
          Yes     No
           |       |
           v       v
       Found(User)  NotFound
~~~

| State | What it asserts | Usually appropriate response |
| --- | --- | --- |
| **No result** (*absence/not found*) | The lookup **actually executed**, but no matching value exists in the search scope | Display an empty list, create new, report not found, or apply business handling |
| **Invalid input** (*invalid input*) | The request **does not satisfy input rules**; business operations should not run on that data | Show field-level error; ask to fix input or reject request |
| **Execution failure** (*execution failure*) | Something went wrong while **executing** an operation: I/O, connectivity, permissions, environment, or software bug | Log error, handle infrastructure, retry under control, or report outage |

**No result is not automatically an error.** In a search feature, returning an empty list is a valid state. However, in a money transfer feature requiring an existing destination account, "destination account not found" can be a **business error**. Therefore, naming and return types must be based on **each feature's contract**, not merely on data structure.

**Invalid input is also not synonymous with a system outage.** A user typing letters instead of digits is an expected scenario; a database losing connection is a different class of failure. Mixing them can cause the application to retry requests that can never succeed, or ask users to fix data when the fault lies with the server.

## 2. Designing by output states instead of a sentinel value

The following code is ambiguous:

~~~typescript
function findUser(rawId: string): User | null {
  // Does null mean invalid ID, not found, or access failure?
  throw new Error("This is only an under-specified interface example");
}
~~~

Calls to `findUser("abc")`, `findUser("999")`, and `findUser("1")` when the database is disconnected cannot be distinguished if all receive `null`.

A clearer contract is:

~~~text
parseId : String -> Result<Id, InputError>
lookup  : Id     -> Effect<Result<Option<User>, InfrastructureError>>
~~~

Here:

- `Result<Id, InputError>` states that **input validation can fail**.
- `Option<User>` states that **the lookup may find nothing** even when it runs successfully.
- `Result<Option<User>, InfrastructureError>` states that **running the lookup can suffer infrastructure errors**, in addition to the possibility of not finding anything.
- `Effect<...>` is a conceptual notation for an I/O action, such as `IO` in Haskell or a function returning `Promise` in TypeScript.

Reading from inside out: **if the action executes and there is no infrastructure error, the result may still be not found**. Each type layer carries a different meaning; there is no need to collapse them into one generic `null`.

## 3. `Option` / `Maybe`: modeling presence or absence of a value

Conceptually:

\[
\operatorname{Option}(A)=\operatorname{None}\mid\operatorname{Some}(A).
\]

In Haskell:

~~~haskell
data Maybe a = Nothing | Just a
~~~

`Maybe a` has **two possibilities**:

- `Just x`: a value `x` of type `a` is present;
- `Nothing`: **there is no value of type `a`**.

~~~haskell
Just 0       :: Maybe Int
Just ""      :: Maybe String
Nothing      :: Maybe Int
Just Nothing :: Maybe (Maybe Int)
~~~

`Just 0` differs from `Nothing`: zero is a **valid value**, not absence. `Just ""` also holds a value, the empty string; whether an empty string counts as **invalid input** depends on application rules.

### 3.1. When is `Maybe` a good choice?

A pure lookup:

~~~haskell
import qualified Data.Map.Strict as Map
import Data.Map.Strict (Map)

findLabel :: Map Int String -> Int -> Maybe String
findLabel labels identifier =
  Map.lookup identifier labels

exampleLabels :: Map Int String
exampleLabels = Map.fromList [(1, "Book"), (2, "Pen")]

findLabel exampleLabels 1
-- Just "Book"

findLabel exampleLabels 9
-- Nothing
~~~

This is a **lookup in already-available data**, with no I/O. Not finding a key is an expected result of `Map.lookup`, so `Maybe` is natural.

If **not found** must carry specific reasons such as `"deleted"`, `"hidden due to permissions"`, or `"out of scope"`, `Maybe` may carry **too little information**. In that case, use a multi-branch state type or `Either/Result` with an appropriate business error.

### 3.2. `map` and `bind` preserve absence semantics

~~~haskell
fmap length (Just "Lan")
-- Just 3

fmap length (Nothing :: Maybe String)
-- Nothing

positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing

Just 8 >>= positive
-- Just 8

Just (-8) >>= positive
-- Nothing
~~~

`fmap` transforms only when a value is present. `>>=` passes an existing value into a function that **also returns `Maybe`**, while keeping the result at **a single `Maybe` layer**. These composition operations are convenient, but they **cannot tell why `Nothing` appeared**. If that information matters to users or operations, a richer error type is needed.

## 4. `Either` / `Result`: representing expected causes of failure

Conceptually:

\[
\operatorname{Result}(A,E)=\operatorname{Ok}(A)\mid\operatorname{Err}(E).
\]

In Haskell, `Either e a` is commonly interpreted as:

~~~haskell
Right value :: Either Error Value
Left  error :: Either Error Value
~~~

Example:

~~~haskell
data InputError
  = MissingId
  | NotAnInteger String
  | NonPositiveId Integer
  deriving (Eq, Show)

parseId :: String -> Either InputError Integer
parseId text =
  case reads text :: [(Integer, String)] of
    [(n, rest)] | all (== ' ') rest && n > 0 -> Right n
    [(n, rest)] | all (== ' ') rest && n <= 0 ->
      Left (NonPositiveId n)
    _ -> if null text then Left MissingId
         else Left (NotAnInteger text)
~~~

This illustrates encoding error causes via constructors. A production implementation should specify clear policies on whitespace, plus/minus signs, string length limits, and permitted ID bounds.

**Key benefit:** errors are **typed data**, rather than relying on matching message strings. Callers can handle `MissingId` differently from `NotAnInteger` or `NonPositiveId`, and the compiler assists with *pattern matching* across branches.

### 4.1. Do not use `Either` as a catch-all bag

Not every `Left` is alike:

~~~text
Either InputError UserId
Either BusinessError Receipt
Either InfrastructureError (Maybe User)
~~~

The three types represent **three different failure layers**. If you want to combine them into one type for the API layer, use a **sum type with clearly named branches**, such as `RequestFailure = InvalidInput InputError | StorageFailure InfrastructureError`, instead of losing information with a string `"error"`.

## 5. Complete Haskell example: valid, not found, found

We can separate **parsing the ID** and **pure lookup**. When looking up in an in-memory map, the three states are represented by `Either InputError (Maybe User)`:

~~~haskell
import Data.Char (isSpace)
import Data.Map.Strict (Map)
import qualified Data.Map.Strict as Map
import Text.Read (readMaybe)

data InputError
  = MissingId
  | NotAnInteger String
  | NonPositiveId Integer
  deriving (Eq, Show)

data User = User
  { userId :: Integer
  , userName :: String
  } deriving (Eq, Show)

parseId :: String -> Either InputError Integer
parseId raw
  | all isSpace raw = Left MissingId
  | otherwise =
      case readMaybe raw :: Maybe Integer of
        Nothing -> Left (NotAnInteger raw)
        Just n | n <= 0 -> Left (NonPositiveId n)
               | otherwise -> Right n

findUser :: Map Integer User -> Integer -> Maybe User
findUser users identifier = Map.lookup identifier users

queryUser :: Map Integer User -> String
          -> Either InputError (Maybe User)
queryUser users raw = do
  identifier <- parseId raw
  pure (findUser users identifier)

users :: Map Integer User
users = Map.fromList
  [(1, User 1 "Lan"), (3, User 3 "Minh")]
~~~

Checks:

~~~haskell
queryUser users "1"
-- Right (Just (User {userId = 1, userName = "Lan"}))

queryUser users "2"
-- Right Nothing

queryUser users "-2"
-- Left (NonPositiveId (-2))

queryUser users "abc"
-- Left (NotAnInteger "abc")

queryUser users "   "
-- Left MissingId
~~~

The states differ **in type structure**, independent of whether a reader interprets a text message correctly:

| Result | Interpretation |
| --- | --- |
| `Right (Just user)` | Valid input, profile found |
| `Right Nothing` | Valid input, lookup succeeded but **no profile found** |
| `Left inputError` | Invalid input; **lookup step was not run** |

`queryUser` here is completely **pure** because it takes the provided `Map` as a parameter; it does not access a database itself. This separation makes the code easy to test, easy to reason about, and less prone to confusing **input rules** with **infrastructure outages**.

### 5.1. Why not force `Nothing` into `Left` immediately?

We **can** convert `Nothing` into a business error if the contract requires a profile to exist:

~~~haskell
data DomainError = UserNotFound Integer
  deriving (Eq, Show)

requireUser :: Map Integer User -> Integer
            -> Either DomainError User
requireUser users identifier =
  case Map.lookup identifier users of
    Just user -> Right user
    Nothing   -> Left (UserNotFound identifier)
~~~

This conversion is a **business-layer decision**, not a rule that every `Nothing` is a `Left`. The same `Map.lookup` can serve a search UI (where absence is normal) or a command requiring an existing profile (where absence is a business error).

## 6. Execution failures: boundary between error values and exceptions

Activities such as **reading files, making HTTP calls, querying databases, and sending messages** can fail even when input data is completely valid.

For example:

- Reading a file may hit permission errors or storage device failures.
- Calling an API may time out, be rate-limited, or lose connection.
- A database may be unavailable, return a protocol error, or hit a transaction conflict.
- Code may also contain **bugs** such as out-of-bounds indexing, violated invariants, or non-terminating recursion.

You should not automatically classify **every exception** into a business "not found" branch. Execution failures take many forms:

| Failure kind | Usually expected? | Handling approach |
| --- | --- | --- |
| **Recoverable infrastructure error** | Yes: transient disconnect, contracted timeout | Convert to typed error at boundary; retry/cancel/log per policy |
| **Business error** | Yes: insufficient quota, order already closed | Return explicit domain error; do not mechanically retry |
| **Programming bug / violated invariant** | Should not be a normal outcome | Preserve error signal, observe, fix code; do not mask with `None` |
| **Task cancellation** | Yes in many async systems | Propagate or represent cancellation state separately; do not fake not-found |

**Principle:** only convert failures that the current layer *understands and knows how to handle* into specific error branches; let unexpected failures propagate to an appropriate monitoring boundary. Avoid catching all errors and returning `Nothing` or `"No data"`.

### 6.1. Haskell: catching the right I/O error class

The following example reads **all bytes of a file** and lifts `IOException` into an `Either` value:

~~~haskell
import Control.Exception (IOException, try)
import qualified Data.ByteString as BS

loadFile :: FilePath -> IO (Either IOException BS.ByteString)
loadFile path =
  try (BS.readFile path)
~~~

This is an **`IO` action**. When executed, it may return `Right bytes` or `Left ioException`. Note:

- `IO (Either IOException ByteString)` is **not the same** as `Either IOException ByteString`: the I/O action must be executed to know the result.
- `try` here catches **`IOException`**, rather than assuming every error is a file-read error.
- At the API layer, infrastructure exceptions should be **mapped to an appropriate error type** so internal paths, configuration details, or stack traces are not leaked to users.
- Failures outside the expected scope still need monitoring, safe handling, and potentially aborting the operation.

`BS.readFile` here performs strict ByteString reading; error catching for lazy I/O or streams can depend on **when data is actually read**. Hence, one must care not only *whether `try` is used*, but also **within which execution scope exceptions are raised**.

## 7. TypeScript: modeling all three cases with explicit types

In TypeScript, minimal `Result` and `Option` types can be built using **discriminated unions**:

~~~typescript
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const none = <T>(): Option<T> => ({ kind: "none" });
const some = <T>(value: T): Option<T> => ({ kind: "some", value });

const ok = <T, E = never>(value: T): Result<T, E> =>
  ({ ok: true, value });

const err = <E, T = never>(error: E): Result<T, E> =>
  ({ ok: false, error });

type User = Readonly<{ id: number; name: string }>;

type InputIssue =
  | Readonly<{ kind: "missing-id" }>
  | Readonly<{ kind: "invalid-id"; raw: string }>;

type StorageIssue =
  | Readonly<{ kind: "storage-unavailable" }>;

type QueryIssue = InputIssue | StorageIssue;
~~~

Now we can define a **pure** input validation function:

~~~typescript
function parseUserId(raw: string): Result<number, InputIssue> {
  const text = raw.trim();
  if (text === "") {
    return err({ kind: "missing-id" });
  }

  // Business rule: accept only positive decimal digits,
  // disallowing 0 or numbers with leading zeros.
  if (!/^[1-9][0-9]*$/.test(text)) {
    return err({ kind: "invalid-id", raw });
  }

  const value = Number(text);
  if (!Number.isSafeInteger(value)) {
    return err({ kind: "invalid-id", raw });
  }

  return ok(value);
}
~~~

Rules on **whether to allow `001`, `+` signs, whitespace, or very large integers** must be decided by the business contract. This is a sample policy, not a universal law for every identifier.

### 7.1. Repository boundary: success yet potentially missing data

~~~typescript
interface UserRepository {
  findById(id: number): Promise<Option<User>>;
}

class StorageUnavailable extends Error {
  constructor() {
    super("Storage unavailable");
    this.name = "StorageUnavailable";
  }
}

async function queryUser(
  rawId: string,
  repository: UserRepository
): Promise<Result<Option<User>, QueryIssue>> {
  const parsed = parseUserId(rawId);

  if (!parsed.ok) {
    return err(parsed.error);
  }

  try {
    const found = await repository.findById(parsed.value);
    return ok(found);
  } catch (error: unknown) {
    if (error instanceof StorageUnavailable) {
      return err({ kind: "storage-unavailable" });
    }

    // Do not mask programming bugs / unrecognized exceptions.
    throw error;
  }
}
~~~

Under this contract, the repository should return **`none` only when the query actually completes and finds no record**, not when the database times out. For recognized connection errors, `queryUser` converts them to the `storage-unavailable` branch. Other errors can still cause the Promise to **reject** so the boundary layer handles and records them; this is **intentional** behavior rather than disguising every error as a normal result.

An illustrative repository:

~~~typescript
const fakeRepository: UserRepository = {
  async findById(id: number): Promise<Option<User>> {
    return id === 1
      ? some({ id: 1, name: "Lan" })
      : none<User>();
  }
};

async function demo(): Promise<void> {
  console.log(await queryUser("1", fakeRepository));
  // { ok: true, value: { kind: "some", value: { id: 1, name: "Lan" } } }

  console.log(await queryUser("2", fakeRepository));
  // { ok: true, value: { kind: "none" } }

  console.log(await queryUser("abc", fakeRepository));
  // { ok: false, error: { kind: "invalid-id", raw: "abc" } }
}

void demo();
~~~

This is a **teaching model**. Real-world applications also need to map driver errors, connectivity, timeouts, observability, and retry policies. The key part is keeping the **origin** of each state clear.

## 8. Not all of `null`, `undefined`, `false`, `0`, or `""` mean "absent"

Multi-paradigm languages often use sentinel values to represent absence. Yet a **falsy value** does not mean missing data.

~~~typescript
const quantity = 0;
const enabled = false;
const note = "";

console.log(quantity ?? 10); // 0
console.log(enabled ?? true); // false
console.log(note ?? "N/A"); // ""

console.log(quantity || 10); // 10 -- wrong if 0 is a valid value
console.log(enabled || true); // true -- wrong if false is a valid value
~~~

`??` only uses the fallback when the left operand is **`null` or `undefined`**. `||` triggers whenever the left operand is **falsy**, which can lose `0`, `false`, or `""`.

### 8.1. Absence differs from an explicitly provided `null`

In a JSON API, the following two payloads can carry different meanings:

~~~json
{}
~~~

~~~json
{"middleName": null}
~~~

The first payload **omits the field** `middleName`; the second includes the field with value `null`. In partial updates (*PATCH*), an application might specify "missing field = unchanged" and `"middleName": null` = "clear value"; this is an **API convention**, not automatically true for every interface.

JavaScript also differs in serialization:

~~~typescript
JSON.stringify({ name: undefined }); // "{}"
JSON.stringify({ name: null });      // '{"name":null}'
~~~

With `Map<K,V>`, `.get(key)` returns `undefined` when the key is missing, yet if the type **allows storing `undefined`**, an `undefined` value could actually have been stored. When you need to distinguish, use `.has(key)` or an explicit `Option` type.

## 9. Treating "not found" as data or as a domain error?

There is no single rule for every feature. Compare:

| Feature | What "not found" usually means | Possible representation |
| --- | --- | --- |
| Searching products by keyword | Search succeeded, no matching results | `[]` or `Option` depending on output |
| Looking up a key in optional config | Key not declared | `Maybe Value`, with default if contract allows |
| Fetching a profile by ID in an API | Profile does not exist in accessible scope | Internal `Option<User>`; may map to HTTP 404 |
| Creating a transaction for a required target account | Business precondition not met | `Either DomainError Receipt` with `AccountNotFound` |
| Waiting for a future event | Event not seen within observation window | Waiting/timeout state; does not assert permanent absence |

**The same reality can be mapped differently across layers.** A repository may return `Option<User>`, the business layer may convert `None` into `DomainError`, and the HTTP layer may convert that into a status code and message. Make the conversion boundary explicit so **each layer does not guess the cause on its own**.

Do not confuse `NotFound` with `Forbidden`. Some APIs **deliberately hide the existence** of a resource when the caller lacks permission, to avoid information leakage. Thus, public responses and internal error classifications can differ per security policy; you cannot deduce from a 404 alone that the database definitely lacks the record.

## 10. Input validation: syntax errors, domain errors, and data errors

**Invalid input** has multiple levels:

1. **Malformed shape/syntax**: `"abc"` in a field expecting an integer, malformed JSON.
2. **Syntactically valid but out of value domain**: age `-1`, quantity `0` when at least one item is required.
3. **Violates business rules**: expired promo code, closed order, total exceeding credit limit.
4. **Fails current system conditions**: update version conflict, duplicate transaction key, insufficient access rights.

These categories **do not necessarily share the same error layer**. For instance, syntax errors can be caught by pure functions at the boundary; account limits depend on current state and are usually verified in the business/transaction layer.

### 10.1. Designing actionable error types

~~~typescript
type ValidationIssue =
  | Readonly<{ kind: "required"; field: "email" | "age" }>
  | Readonly<{ kind: "format"; field: "email" }>
  | Readonly<{ kind: "range"; field: "age"; min: number; max: number }>;
~~~

The branches carry **stable error codes** and structured data. User-facing wording can be translated/localized later; error text should not be used as keys driving control logic.

A data validator should determine **validity criteria** prior to execution. If an error can only be known after calling an external service, evaluate whether it is a business error, an authorization error, or an infrastructure error rather than labeling it a formatting error.

## 11. Fail-fast vs. error accumulation: where does `Monad` differ from `Applicative`?

Suppose a form has email and age, **two fields that can be checked independently**. To show all issues at once, we must distinguish two goals:

- **Fail-fast**: when one step fails, stop and return that error.
- **Error accumulation**: run independent checks and **combine the errors** so the user can fix them in one pass.

With `Either e` and `>>=` in Haskell:

~~~haskell
checkA :: String -> Either String Int
checkA text =
  if null text then Left "A empty" else Right (length text)

checkB :: String -> Either String Int
checkB text =
  if null text then Left "B empty" else Right (length text)

checkTogether :: String -> String -> Either String (Int, Int)
checkTogether a b = do
  x <- checkA a
  y <- checkB b
  pure (x, y)
~~~

If `checkA` returns `Left`, the `do` block does not proceed to combine the value from `checkB`. This makes sense when **the next step depends on the previous one** or the caller only needs the first failure cause.

To accumulate **multiple independent errors**, a `Validation` type with Applicative can be used, where errors have an explicit combination operation such as a non-empty list:

~~~text
validateEmail : Input -> Validation<[Issue], Email>
validateAge   : Input -> Validation<[Issue], Age>

createProfile <$> validateEmail input <*> validateAge input

If both fail:
Failure([emailIssue, ageIssue])
~~~

The snippet above is **type-level pseudocode**, not a built-in API in every language. You cannot expect the standard `Either` Monad to turn into an error-accumulating mechanism simply by replacing `>>=` with `<*>`. You need a **type or instance with a defined error-combining law**.

## 12. When states sit inside multiple context layers

To fully express a real lookup problem, a type signature might look like:

~~~haskell
queryRemote :: String
            -> IO (Either QueryError (Maybe User))
~~~

Reading from inside out:

1. **`Maybe User`**: the query succeeded but there may be no profile.
2. **`Either QueryError ...`**: the request may be rejected due to invalid input or an outage mapped to a typed error.
3. **`IO ...`**: to obtain a result, a system-interacting action must be executed.

This is a **conceptual signature**; `QueryError` and `User` must be defined in the concrete project. If an out-of-contract exception occurs at runtime, `IO` execution can still fail via exceptions; the presence of `Either` **does not automatically guarantee all runtime errors have been caught**.

### 12.1. Why does layer ordering matter?

~~~text
IO (Either Error (Maybe A))
  -- An action; upon completion it may error or succeed with/without A.

Maybe (Either Error A)
  -- The entire computation itself may be absent; if present, examine error/success.

Either Error (Maybe A)
  -- Pure result of checking: error or present/absent A.
~~~

These types **are not arbitrarily interchangeable**. Each layering expresses specific design decisions: which layer controls producing the result, which layer represents failure, and at what level missing data appears.

Tools like **`ExceptT`** and **`MaybeT`** in Haskell can reduce unwrapping/wrapping multiple context layers, but you must understand the underlying types first. Even when using transformers, you still need to distinguish **not found**, **typed errors**, and **runtime exceptions** per contract.

### 12.2. Which context layers do `map` and `bind` traverse?

~~~haskell
uppercaseMaybe :: Maybe String -> Maybe String
uppercaseMaybe = fmap (map toUpper)
  where
    toUpper c =
      if c >= 'a' && c <= 'z'
      then toEnum (fromEnum c - 32)
      else c
~~~

The example above only illustrates `fmap` transforming **a value already inside `Maybe`**. Uppercasing here is limited to ASCII characters; real applications need an appropriate Unicode-handling library.

When a transformation returns `Maybe` or `Either`, use `>>=`/`flatMap` at the **corresponding layer** so unintended nested layers are not created. If you want to change absence into an error, that must be an **intentional conversion**, not a side effect of `map`.

## 13. HTTP: do not equate status codes with internal error types

An API can map results to HTTP, but specific rules depend on the **resource and method contract**:

| Internal state | Commonly considered HTTP code | Notes |
| --- | --- | --- |
| Request data has invalid syntax or format | `400 Bad Request` | Other codes may be used in a specific contract |
| Syntactically valid data violating domain rules | `400` or `422 Unprocessable Content` | Depends on API definitions and standards |
| Requested resource not found in public scope | `404 Not Found` | Do not apply mechanically to every empty search |
| Current state conflict | `409 Conflict` | Useful for version updates or incompatible state |
| Unexpected server error | `500 Internal Server Error` | Do not expose stack traces or sensitive data |
| Service temporarily unavailable | `503 Service Unavailable` | May include valid retry guidance |

An **empty list search** usually still returns `200` with `[]`; it does not have to become `404`. Conversely, fetching a **specifically identified resource** with no object typically considers `404`.

**Privacy and authorization note:** sometimes a system intentionally avoids revealing whether a resource exists. Public response codes must follow security policy and need not mirror every internal classification verbatim.

## 14. Retry, timeout, and cancellation: only for the right kind of failure

If `parseUserId("abc")` returns an input error, calling it again with the **same string** will not help. By contrast, a transient network error **may** recover after a retry.

| State kind | Is automatic retry reasonable? | Considerations |
| --- | --- | --- |
| No lookup result | Usually no, if data is stable | Sometimes data is created asynchronously and bounded polling is needed |
| Malformed input | No | Sender must fix the data |
| Business rule violation | Not by default | Domain state may change; requires explicit policy |
| Transient connectivity error | Possibly | Limit attempts, backoff, timeout, observe errors |
| Auth/permission error | Usually should not retry indefinitely | May require refreshing or re-issuing credentials |
| Programming bug | No | Code must be fixed or rolled back |
| Cancelled task | Should not re-create unintentionally | Must respect the cancellation signal |

**Idempotency** is critical when retrying write operations. If a payment request times out after the server already succeeded, retrying without duplicate protection can create a **second transaction**. Thus, retry decisions cannot be based solely on the presence of an exception.

A timeout also does not prove that the operation on the other side **did not occur**. It only indicates that the caller **did not receive confirmation within the time limit**. Transactional systems need status checks and request identifiers to handle this safely.

### 14.1. Do not catch too broadly

~~~typescript
// Dangerous design:
async function unsafeFind(id: number): Promise<User | null> {
  try {
    return await remoteLookup(id);
  } catch {
    return null; // Loses distinction: not found or system error?
  }
}
~~~

`remoteLookup` here is just a hypothetical function to illustrate the mistake. An infrastructure failure or bug gets turned into **not found**, easily causing the application to make wrong decisions. Catch **identifiable error classes**, map them to specific error types, and let unexpected errors be recorded at the appropriate layer.

## 15. Reporting errors without leaking data

A good error can carry **three layers of information**:

1. **Stable error code for software:** e.g., `INVALID_ID`, `USER_NOT_FOUND`, `STORAGE_UNAVAILABLE`.
2. **Safe user-facing message:** "ID must be a positive integer", "Profile not found", "Service temporarily unavailable".
3. **Internal diagnostic information:** request ID, timestamp, operation name, recognized exception type, latency metrics, trace according to policy.

User-facing messages **should not** contain stack traces, database connection strings, internal file paths, or personal data. Internal logs must also limit sensitive data, using appropriate trace IDs and retention policies.

A not-found case usually does not warrant an **ERROR** log level like an infrastructure outage; if every empty lookup triggers severe error alerts, monitoring is easily flooded. Similarly, expected input errors should be analyzed by frequency and cause, rather than automatically treated as application bugs.

## 16. Testing by branch, not just the "happy path"

For a function returning `Result<Option<User>, QueryIssue>`, tests should cover at least:

| Scenario | Expected output | Additional assertions |
| --- | --- | --- |
| Valid ID, profile exists | `Ok(Some(user))` | Correct ID and data |
| Valid ID, no profile | `Ok(None)` | Repository actually returned not found |
| Empty or whitespace-only ID | `Err(MissingId)` | Repository not called |
| Malformed/out-of-range ID | `Err(InvalidId)` | Repository not called |
| Data store temporarily unavailable | `Err(StorageUnavailable)` | Not mistakenly turned into `None` |
| Repo throws out-of-scope exception | Rejection/propagation per contract | Does not mask programming bugs |

With a fake repo having a call counter:

~~~typescript
let calls = 0;

const countingRepository: UserRepository = {
  async findById(id: number): Promise<Option<User>> {
    calls++;
    return none<User>();
  }
};

async function checkInvalidInput(): Promise<void> {
  const result = await queryUser("not-a-number", countingRepository);
  console.assert(!result.ok);
  console.assert(calls === 0);
}

void checkInvalidInput();
~~~

This test proves an important invariant: **invalid data is blocked before causing storage-access side effects**. In real environments, also test timeouts, cancellation, infrastructure error mapping, message security, and concurrent data changes.

### 16.1. Testing composition laws

If `Option`/`Result` with `map` and `flatMap` is built, verify all three Monad laws in the corresponding context:

~~~text
flatMap(pure(x), f) = f(x)
flatMap(value, pure) = value
flatMap(flatMap(value, f), g)
  = flatMap(value, x => flatMap(f(x), g))
~~~

These equalities refer to **semantically equivalent results**, not identical object references. Pure functions and immutable data make verification easier. However, obeying Monad laws **does not automatically determine** when absence is normal business behavior versus an error; that still belongs to the application contract.

## 17. Misconceptions to avoid

| Misconception | More accurate statement |
| --- | --- |
| "`Nothing` means an error occurred." | `Nothing` only represents **no value**; business meaning depends on the contract. |
| "All invalid input should throw an exception." | Expected input errors often fit typed `Result/Either` for callers to handle. |
| "All exceptions are input errors." | Exceptions can stem from I/O, bugs, or operational conditions; classify properly. |
| "If no data is found, the database has a problem." | A completed query with no matching record is a normal outcome for many searches. |
| "If there is no profile, always return HTTP 404." | Empty search results can be HTTP 200; status codes depend on the API contract. |
| "Using `null` for all failures is enough." | Loses the cause and leads to wrong retries, display, and monitoring. |
| "`0`, `false`, `\"\"` all mean no data." | They can be valid values and should not be tested with `||` as absence. |
| "A catch-all `catch` makes the program safe." | It can hide bugs, distort semantics, or swallow cancellation signals. |
| "Timeout means the task definitely has not run." | Timeout only states no confirmation arrived within the deadline; the operation may have completed elsewhere. |
| "`Either` automatically collects errors from all fields." | Standard `Either` Monad fails fast; accumulating independent errors needs a dedicated structure. |
| "`IO (Either E A)` guarantees there are never exceptions." | `Either` only represents contracted handled errors; runtime can still have other failures. |

## 18. Worked exercises

### Exercise 1 — Classify three situations

A ticket-ID checking feature:

1. The user enters `"hello"` in an integer field.
2. The ID `"123"` is valid, the query succeeds, but there is no matching ticket.
3. The ID `"123"` is valid, and the connection to the ticket store times out.

**Solution:** (1) **invalid input**; (2) **no result**; (3) **execution/infrastructure failure**. The three situations require different results or error codes to trigger the right next action.

### Exercise 2 — Reading nested types

Explain:

~~~haskell
Either InputError (Maybe User)
~~~

**Solution:** `Left err` means input validation failed; `Right Nothing` means the input was valid and the lookup found no profile; `Right (Just user)` means found. **There is no `IO` layer** in this signature, so the type itself does not require I/O execution to obtain a value; if a real database is used, an additional effect representation is needed.

### Exercise 3 — When must `None` become an error?

A function `findCoupon(code)` returns `Option<Coupon>`. Should an optional coupon suggestions list and a feature applying a required coupon interpret `None` the same way?

**Solution hint:** no. For an optional list, `None` can be interpreted as no suggestion. For applying a required code, the business layer can convert `None` into `CouponNotFound`, a typed domain error, to display a message and withhold the discount.

### Exercise 4 — Fixing a `||` bug

~~~typescript
function defaultQuantity(value: number | null): number {
  return value || 1;
}
~~~

**Solution:** if `0` is valid, `||` turns it into `1`. To default only when missing:

~~~typescript
function defaultQuantity(value: number | null): number {
  return value ?? 1;
}
~~~

If business rules **forbid quantity 0**, you must **validate and return an input error**, not silently replace `0` with a default.

### Exercise 5 — Not swallowing database errors

A repository returns `null` when **not found**, but also returns `null` inside every `catch` on connection loss. Propose a better return type.

**Solution:** `Promise<Result<Option<User>, RepositoryError>>` can be chosen. `Ok(None)` for a successful query with no record; `Err(RepositoryError)` for recognized errors. Out-of-scope bugs should be reported or propagated to the monitoring layer, not disguised as `None`.

### Exercise 6 — Independent and dependent checks

A form has email and age fields. The two fields are independent, and the system wants to show all errors at once. The subsequent step must call the data store to check whether the email is already taken.

**Solution hint:** check email format and age range with **Applicative Validation** to accumulate errors. Only when both are valid, run the I/O operation to check duplicate email. Connection errors must be separated from formatting errors; an already-taken email can be a **business conflict**. If the email already exists, choose how to display it according to security and anti-enumeration policies.

### Exercise 7 — Timeout on a payment operation

A customer submits a payment request, and the connection times out before a response arrives. Should we return `"payment failed, not charged"` and immediately auto-retry?

**Solution:** there is insufficient evidence to assert **not charged**. You need status verification, an idempotency key, and a bounded retry policy appropriate for payment systems. A timeout is **lack of confirmation within the deadline**, not proof that the transaction did not run.

## 19. Checklist for designing error-handling functions

Before choosing `Maybe`, `Either`, `Result`, or exceptions, ask yourself:

1. **Is this non-existent data, malformed input, or a failed execution?**
2. **If not found, is that a normal outcome or a violation of a business condition?**
3. **Do we need to preserve the error reason for the user to fix or the system to retry?**
4. **What can pure functions validate before performing I/O?**
5. **Does the error type have clear branches and compiler support for exhaustive handling?**
6. **Should independent validation fields accumulate errors or fail fast?**
7. **If there are multiple context layers, does the ordering of `IO`/`Result`/`Option` reflect the intended meaning?**
8. **Which exceptions are converted into typed errors, and which should propagate or alert monitoring?**
9. **Is there any risk of masking bugs, swallowing cancellation, or retrying a write into duplicates?**
10. **Have public messages and internal logs avoided leaking sensitive data?**
11. **Have success, absence, invalid input, and execution failure all been thoroughly tested?**

The core mindset of **Functional Programming** is not "never having errors", but **describing expected possibilities with types and value transformations**, using `map`/`bind` to compose steps consistently, and **isolating effects** at clear boundaries. When **no result**, **invalid input**, and **execution failure** are properly distinguished, programs become easier to reason about, tests become more accurate, and appropriate recovery actions can be taken rather than losing information inside a single `null` value.
