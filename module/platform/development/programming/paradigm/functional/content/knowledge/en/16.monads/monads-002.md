# Monad and the `flatMap` or `bind` Chaining Operation

In **Functional Programming**, a function can return an ordinary value like `Int`, but it can also return a **value in a context**: `Maybe Int` when the result may be absent, `Either Error Int` when it may fail, `[Int]` when there are multiple possibilities, or `IO Int` when the result is tied to an input/output action. A problem arises when **the next step needs the value from the previous step while itself also returning a context**.

For example, parsing the string `"24"` into an integer may fail; if parsing succeeds, we continue by checking for positivity, then checking for evenness and halving. These three consecutive dependent steps can all fail. If we only use `map`, layers of `Maybe` can nest; if we manually write `case` branches, error-handling logic gets repeated. **`bind` (Haskell: `>>=`) or `flatMap`** directly expresses **taking the value from a contextual computation and chaining it with a function that also returns a context**.

~~~haskell
import Text.Read (readMaybe)

halfIfEven :: Int -> Maybe Int
halfIfEven n =
  if even n then Just (n `div` 2) else Nothing

readThenHalf :: String -> Maybe Int
readThenHalf text =
  (readMaybe text :: Maybe Int) >>= halfIfEven

readThenHalf "24"     -- Just 12
readThenHalf "25"     -- Nothing
readThenHalf "hello"  -- Nothing
~~~

This is the starting point of the lesson **"Monad and the `flatMap` or `bind` Chaining Operation"**, belonging to the **Monad** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will build intuition from function types, trace data step by step, verify the laws, and distinguish side effects from compositional structure.

After this lesson, you will be able to:

- Read the type of `>>=`/`flatMap` accurately and understand why it differs from `map`.
- Chain dependent computations in `Maybe`, `Either`, lists, and `IO`; interpret `do` notation.
- Understand how `join`/`flatten` and Kleisli composition (`>=>`) relate to `bind`.
- Recognize the three **Monad laws** and apply them when reasoning, designing APIs, or testing.
- Analyze purity, effect ordering, lazy evaluation, immutable data, and trade-offs when applying Monad ideas in multi-paradigm languages.

## 1. The Real Problem: Functions Returning a Context

Consider three functions with different inputs and outputs:

~~~haskell
increment :: Int -> Int
increment x = x + 1

safeReciprocal :: Double -> Maybe Double
safeReciprocal 0 = Nothing
safeReciprocal x = Just (1 / x)

parseInteger :: String -> Maybe Int
parseInteger = readMaybe
~~~

`increment` returns an `Int` value directly. The other two functions return `Maybe ...`, representing **either having a result** or **having no result**. These computations can still be **pure functions**: `Nothing` is not a side effect, but **a value branch** represented in the type.

Suppose we need to check for a positive integer and then apply another computation that can also fail:

~~~haskell
positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing
~~~

If we use `map` (`fmap`) to apply `positive` to a `Maybe Int`:

~~~haskell
fmap positive (Just 4)
-- Just (Just 4)

fmap positive (Just (-4))
-- Just Nothing

fmap positive Nothing
-- Nothing
~~~

The result has type **`Maybe (Maybe Int)`** because `fmap` **preserves the outer context layer**, while the `positive` function itself returns a new `Maybe`. That is not a bug in `fmap`: it is fulfilling its exact contract.

With `bind`:

~~~haskell
Just 4    >>= positive  -- Just 4
Just (-4) >>= positive  -- Nothing
Nothing   >>= positive  -- Nothing
~~~

The result simply has type **`Maybe Int`**. `bind` performs two related tasks: **chaining the dependent step** and **resolving the nesting of two context layers of the same kind**, according to the rules of the Monad being used.

## 2. The Signature of `bind`: Reading Left to Right

In Haskell:

~~~haskell
(>>=) :: Monad m => m a -> (a -> m b) -> m b
~~~

Interpretation:

| Component | Meaning |
| --- | --- |
| `m` | The context/data type that has a Monad implementation |
| `a` | Type of value the first step can provide |
| `b` | Type of value of the next step |
| `m a` | Computation already in the context, providing a value of type `a` per `m`'s rules |
| `a -> m b` | Function taking an **ordinary value** and returning a **contextual computation** |
| `m b` | Result of chaining the two steps, keeping **one layer of context `m`** |

Here, the symbol `m` is a **type constructor** such as `Maybe`, `Either String`, `[]`, or `IO`, not an input-processing function. The second step **does not have type `a -> b`**: it is `a -> m b`, because this step itself may lack a value, fail, or produce a new action.

Diagram:

~~~text
        First step                  Function choosing next step
            m a                 a --------------------> m b
             |                     ^                       ^
             +---------- >>= ------+-----------------------+
                                      result: m b
~~~

Haskell writes `ma >>= f`. Some object-oriented languages/libraries write `ma.flatMap(f)`. Both names express the same **composition pattern** if the data type has corresponding Monad semantics, even though API details differ.

### 2.1. Why Is the Result Not `m (m b)`?

If using `fmap`, the type is:

~~~haskell
fmap :: (a -> b) -> m a -> m b
~~~

When the output of `f` is also a context `m b`, substituting `b` with `m b` gives:

~~~text
fmap f :: m a -> m (m b)      when f :: a -> m b
~~~

`bind` instead yields **`m b`**, often understood as the result of **map then flatten**.

## 3. How Do `map`, `flatMap`, and `join` Differ?

Three related operations:

~~~haskell
fmap  :: Functor m => (a -> b) -> m a -> m b
(>>=) :: Monad m   => m a -> (a -> m b) -> m b
join  :: Monad m   => m (m a) -> m a
~~~

| Operation | Typical input | Result type |
| --- | --- | --- |
| `fmap f ma` | `f :: a -> b`, `ma :: m a` | `m b` |
| `fmap g ma` with `g :: a -> m b` | Function `g` creates a context itself | `m (m b)` |
| `ma >>= g` | `g :: a -> m b` | `m b` |
| `join nested` | `nested :: m (m b)` | `m b` |

For a valid Monad:

~~~haskell
ma >>= g = join (fmap g ma)

join nested = nested >>= id
~~~

The two formulas above are ways of expressing the idea; the `=` sign denotes equivalence under the Monad's semantics and laws. `join` **only flattens one layer of the same kind of context**; it does not arbitrarily merge two different types such as `Maybe (Either e a)` into `Either e a`.

Examples:

~~~haskell
join (Just (Just 5))
-- Just 5

join (Just Nothing :: Maybe (Maybe Int))
-- Nothing

join [[1,2],[3],[4,5]]
-- [1,2,3,4,5]
~~~

For lists, `join` concatenates a list of lists into a single list. For `Maybe`, `join` resolves having **two levels of possible absence**. For `IO`, `join :: IO (IO a) -> IO a` sequences two layers of actions under `IO` semantics.

## 4. `Maybe` and Chains of Checks That Can Fail

A practical problem: receive an input score string, convert it to an integer, require a positive number, then accept only even numbers and halve it. Each step can return `Nothing`.

~~~haskell
import Text.Read (readMaybe)

parseInt :: String -> Maybe Int
parseInt = readMaybe

requirePositive :: Int -> Maybe Int
requirePositive n =
  if n > 0 then Just n else Nothing

halfEven :: Int -> Maybe Int
halfEven n =
  if even n then Just (n `div` 2) else Nothing

process :: String -> Maybe Int
process text =
  parseInt text
    >>= requirePositive
    >>= halfEven
~~~

Results:

~~~haskell
process "24"    -- Just 12
process "25"    -- Nothing (odd)
process "-8"    -- Nothing (not positive)
process "abc"   -- Nothing (cannot parse)
~~~

Step by step with `"24"`:

~~~text
"24"
  |
  v
parseInt            --> Just 24
  |
  v
>>= requirePositive --> Just 24
  |
  v
>>= halfEven        --> Just 12
~~~

If a step evaluates to `Nothing`, subsequent steps **are not called with an `Int` value**. This is the logic of `Maybe`, not an exception-throwing mechanism.

### 4.1. Writing Manually to See the Value of `bind`

~~~haskell
processWithoutBind :: String -> Maybe Int
processWithoutBind text =
  case parseInt text of
    Nothing -> Nothing
    Just n ->
      case requirePositive n of
        Nothing -> Nothing
        Just positiveN -> halfEven positiveN
~~~

As the workflow grows longer, `Nothing` branches repeat many times. `bind` **encapsulates the rule for passing results forward or stopping on missing data** into the `Maybe` type itself, making business logic linear and readable.

### 4.2. Intuitive Definition of `bind` for `Maybe`

~~~haskell
bindMaybe :: Maybe a -> (a -> Maybe b) -> Maybe b
bindMaybe Nothing  _ = Nothing
bindMaybe (Just x) f = f x
~~~

The `bindMaybe` function shows:

1. `Nothing` has no value `a` to pass along, so it returns `Nothing`.
2. `Just x` provides `x` to the function `f`.
3. `f` already returns `Maybe b`, so there is no need to wrap with another `Just`.

This is a **pure** transformation. No network access, file operation, or global state is required in the `Maybe` Monad.

## 5. `Either`: Chaining Steps and Preserving Error Information

While `Maybe` only indicates whether a result exists or not, `Either e a` can hold **error information** in the `Left e` branch and **success** in the `Right a` branch.

~~~haskell
import Text.Read (readMaybe)

readAge :: String -> Either String Int
readAge text =
  case readMaybe text of
    Nothing -> Left "Tuoi phai la so nguyen"
    Just n  -> Right n

checkAge :: Int -> Either String Int
checkAge n
  | n < 0     = Left "Tuoi khong duoc am"
  | n < 18    = Left "Chua du tuoi"
  | otherwise = Right n

classifyAdult :: Int -> Either String String
classifyAdult n =
  Right (if n >= 65 then "senior" else "adult")

validateCustomer :: String -> Either String String
validateCustomer input =
  readAge input
    >>= checkAge
    >>= classifyAdult
~~~

Results:

~~~haskell
validateCustomer "30"
-- Right "adult"

validateCustomer "70"
-- Right "senior"

validateCustomer "17"
-- Left "Chua du tuoi"

validateCustomer "invalid"
-- Left "Tuoi phai la so nguyen"
~~~

For `Either e`, `bind` behaves as follows:

~~~haskell
bindEither :: Either e a -> (a -> Either e b) -> Either e b
bindEither (Left err) _ = Left err
bindEither (Right x)  f = f x
~~~

Once there is a `Left`, the error information is preserved and the next step's function **does not receive a success value to process**.

**Note:** The standard Monad for `Either` expresses **first-error handling along a dependent flow**. If you want to **collect all errors across independent fields**, a `Validation` type with an error-accumulating Applicative is usually more suitable. Do not expect `Either`'s `>>=` to automatically aggregate all errors from steps that have not been run.

## 6. Lists: `bind` Combines Multiple Possibilities

For `[]`, a value `[a]` represents **multiple possibilities**. If each possibility in turn produces **a list of results**, `bind` applies the function to each element and then **concatenates the resulting lists**.

~~~haskell
choices :: Int -> [Int]
choices x = [x, x + 10]

[1,2] >>= choices
-- [1,11,2,12]
~~~

Steps:

~~~text
[1,2]
   |\
   | \--> choices 1 = [1,11]
   +----> choices 2 = [2,12]
             |
             v
         [1,11,2,12]
~~~

Unlike `Maybe`/`Either`, here the result can contain **multiple elements**, and the same value can even appear multiple times. The order of the resulting list is also significant.

Example generating coordinate pairs from two sets of values:

~~~haskell
coordinates :: [(Int, Char)]
coordinates =
  [1,2] >>= \x ->
  ['A','B'] >>= \y ->
  pure (x,y)

-- [(1,'A'),(1,'B'),(2,'A'),(2,'B')]
~~~

The function `pure (x,y)` for lists corresponds to a list with **exactly one possibility** `[(x,y)]`. `>>=` chains the branches together in order.

Therefore, `bind` **does not mean "stop on error"**. It is a chaining operation with **the specific semantics of the context**: `Maybe` handles missing data, `Either` propagates errors, and lists expand possibilities.

## 7. `IO`: Sequencing Ordered Actions

`IO a` is not an ordinary value `a`. It represents **an action** that can interact with the outside world and yield a value of type `a` when executed by the runtime.

~~~haskell
main :: IO ()
main =
  getLine >>= \name ->
  putStrLn ("Xin chao, " ++ name)
~~~

Signatures:

~~~haskell
getLine  :: IO String
putStrLn :: String -> IO ()
~~~

From `getLine :: IO String`, `bind` passes the read string to the function `\name -> putStrLn ...`, which returns an **`IO ()` action**. The overall result is also `IO ()`.

`bind` in `IO` preserves the **order of observable effects**: the read step must supply the string before the content to print can be determined. It does not eliminate effects; it **represents and composes** them through types.

### 7.1. Separating Pure Computation from the I/O Boundary

~~~haskell
greeting :: String -> String
greeting name = "Xin chao, " ++ name

main :: IO ()
main =
  getLine >>= \name ->
  putStrLn (greeting name)
~~~

`greeting` is a pure function; only its input is needed to reason about and test it. `getLine` and `putStrLn` are external-interaction actions. This separation is often called **functional core, imperative shell**: the business core uses value transformations, while the boundary is responsible for receiving and emitting effects.

One should not assume `IO` guarantees an action will always succeed. File read errors, network errors, or exceptions can still occur; `bind` specifies how actions are chained under `IO` semantics, while error handling requires appropriate mechanisms.

## 8. `do` Notation: A Readable Syntax for `bind` Chains

When there are multiple dependent steps, writing nested `>>=` makes code harder to follow:

~~~haskell
program :: IO ()
program =
  getLine >>= \first ->
  getLine >>= \second ->
  putStrLn (first ++ " " ++ second)
~~~

Haskell lets us express this using `do`:

~~~haskell
program :: IO ()
program = do
  first  <- getLine
  second <- getLine
  putStrLn (first ++ " " ++ second)
~~~

Here:

- `first <- getLine` extracts the `String` result from the `IO String` action and binds the name `first` for the remaining scope.
- `second <- getLine` performs the second action, which could use the earlier value in subsequent steps.
- `putStrLn ...` is the final action, producing a result of type `IO ()`.

**The `<-` arrow in `do` is not mutable variable assignment** in the imperative sense. It is syntax for **binding the result of a Monadic action/value** to a scoped name, corresponding to a `>>=` call in this simple form.

### 8.1. `do` Works with `Maybe`, Not Just `IO`

~~~haskell
import Text.Read (readMaybe)

sumInputs :: String -> String -> Maybe Int
sumInputs first second = do
  x <- readMaybe first
  y <- readMaybe second
  pure (x + y)
~~~

Results:

~~~haskell
sumInputs "12" "30" -- Just 42
sumInputs "12" "abc" -- Nothing
~~~

Equivalent expression without `do`:

~~~haskell
sumInputs first second =
  readMaybe first >>= \x ->
  readMaybe second >>= \y ->
  pure (x + y)
~~~

`pure` places the **ordinary sum value** into the same `Maybe` context; it reads no external data and causes no effects. `do` notation appears across many libraries and Monad types because it expresses **data flow across steps**.

### 8.2. `do` Does Not Mean Every Step Needs a Monad

If the results are independent, we can use Applicative:

~~~haskell
import Text.Read (readMaybe)

sumInputsApplicative :: String -> String -> Maybe Int
sumInputsApplicative first second =
  (+) <$> readMaybe first <*> readMaybe second
~~~

Both inputs are parsed independently. Only when **the previous step's result is needed to determine the next computation** does `bind` show the extra power of Monad. Even though a Monad can express both styles, using the appropriate abstraction reveals dependency structure and sometimes enables better optimization or error accumulation.

## 9. Kleisli Composition: Chaining Functions `a -> m b`

In ordinary functional programming, we can compose:

~~~haskell
f :: a -> b
g :: b -> c
g . f :: a -> c
~~~

But two functions with context:

~~~text
f : a -> m b
g : b -> m c
~~~

cannot be composed directly with `(.)`, because the result of `f` is `m b`, whereas `g` expects a value `b`. **Kleisli composition** resolves this exact type mismatch.

In Haskell:

~~~haskell
import Control.Monad ((>=>))

(>=>) :: Monad m => (a -> m b) -> (b -> m c) -> a -> m c
~~~

Given two functions `f`, `g`:

~~~haskell
(f >=> g) x = f x >>= g
~~~

Example:

~~~haskell
import Control.Monad ((>=>))
import Text.Read (readMaybe)

parseInt :: String -> Maybe Int
parseInt = readMaybe

positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing

halfEven :: Int -> Maybe Int
halfEven n = if even n then Just (n `div` 2) else Nothing

pipeline :: String -> Maybe Int
pipeline = parseInt >=> positive >=> halfEven

pipeline "12"  -- Just 6
pipeline "-2"  -- Nothing
~~~

This expression shows that `bind` can be seen as **chaining a Monadic value with the next step**, while `>=>` is **chaining two Monad-returning functions** into a new function of the same shape. It helps build pipelines from pure transformations and separate responsibilities.

## 10. The Three Monad Laws: Conditions for Consistent Chaining

A type with `pure`/`return` and `>>=` is considered a proper Monad when it obeys the **algebraic laws**. The laws allow reasoning that certain syntactic transformations do not alter observable meaning.

Suppose `m` is a value in the Monad, `f`, `g` are Monad-returning functions, and `x` is an ordinary value:

| Law | Expression | Meaning |
| --- | --- | --- |
| **Left identity** | `pure x >>= f = f x` | Putting `x` into context then chaining `f` adds no behavior |
| **Right identity** | `m >>= pure = m` | Chaining with an operation that just puts the value back into context does not change the computation |
| **Associativity** | `(m >>= f) >>= g = m >>= (\x -> f x >>= g)` | Regrouping chained steps does not change semantics |

The laws speak of **equivalence under the Monad's semantics**; for `IO` actions, observable behavior and effect order must also be considered. One cannot replace the laws with merely comparing printed strings from a few examples.

### 10.1. Left Identity

~~~haskell
pure 4 >>= (\n -> Just (n * 2)) :: Maybe Int
-- Just 8

(\n -> Just (n * 2)) 4
-- Just 8
~~~

`pure` for `Maybe` is `Just`. Hence `Just 4 >>= f` is equivalent to `f 4`.

### 10.2. Right Identity

~~~haskell
Just 9 >>= pure
-- Just 9

Nothing >>= pure
-- Nothing
~~~

`pure` must not introduce an error branch, lose a value, or execute a new side effect.

### 10.3. Associativity

~~~haskell
positive n = if n > 0 then Just n else Nothing
halfEven n = if even n then Just (n `div` 2) else Nothing

left  = (Just 12 >>= positive) >>= halfEven
right = Just 12 >>= (\n -> positive n >>= halfEven)

-- Both give Just 6.
~~~

Note that this is **associativity of Monadic chaining**, not a claim that floating-point addition inside every callback is always associative. If `f` and `g` compute on `Double`, concrete numeric expressions are still subject to rounding error; the Monad law concerns **how `bind` is grouped while preserving step order and semantics**.

### 10.4. Using the Laws to Design and Test APIs

If you build your own type with `flatMap`, these three laws are necessary conditions to verify. For example, if `flatMap` silently duplicates an effect when chaining `pure`, right identity can be violated.

Do not test only three sample values; for a custom API, you need a representative test suite or property-based tests, especially when the context involves errors, ordering, the ability to produce multiple results, or external resources.

## 11. `Functor`, `Applicative`, `Monad`: Differing in the Type of the Next Step

The three structures are commonly learned in order of increasing expressive power:

| Structure | Core operations | When appropriate |
| --- | --- | --- |
| **Functor** | `fmap :: (a -> b) -> m a -> m b` | Transform a value inside a context with an **ordinary function** |
| **Applicative** | `pure :: a -> m a`, `<*> :: m (a -> b) -> m a -> m b` | Combine computations with a **predetermined structure** |
| **Monad** | `(>>=) :: m a -> (a -> m b) -> m b` | The result of the first step can **decide the next step** |

In modern Haskell, there is a type class hierarchy:

~~~haskell
class Functor f => Applicative f where ...
class Applicative m => Monad m where ...
~~~

Monad is a class with additional expressive power beyond Applicative. However, **not every pipeline should use `bind`**: if computations are independent and do not require dependent effect structure, an Applicative expression can be clearer while also allowing types like `Validation` to accumulate errors.

### 11.1. When Applicative Is Enough

~~~haskell
import Text.Read (readMaybe)

addParsed :: String -> String -> Maybe Int
addParsed a b =
  (+) <$> readMaybe a <*> readMaybe b
~~~

Parsing `a` does not decide under what rules `b` should be parsed. The two results are combined using a pure function.

### 11.2. When Monad Is Needed

~~~haskell
import Text.Read (readMaybe)

readVector :: String -> Maybe [Int]
readVector countText = do
  count <- readMaybe countText
  if count >= 0 && count <= 1000
    then pure [1 .. count]
    else Nothing
~~~

We must **know `count`** to decide which list to construct. The next computation depends on the resolved value. `Monad` expresses this dependency directly.

## 12. Writing `flatMap` in TypeScript: Minimal `Option`

TypeScript does not have a built-in `Monad` type class like Haskell, but the corresponding operation can be implemented on an `Option` type. Below is a **self-contained** example using a discriminated union to represent presence/absence of a value:

~~~typescript
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const some = <T>(value: T): Option<T> => ({
  kind: "some",
  value
});

const none = <T>(): Option<T> => ({ kind: "none" });

function map<A, B>(
  source: Option<A>,
  f: (value: A) => B
): Option<B> {
  return source.kind === "some"
    ? some(f(source.value))
    : none<B>();
}

function flatMap<A, B>(
  source: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return source.kind === "some"
    ? f(source.value)
    : none<B>();
}

function parseIntStrict(text: string): Option<number> {
  const trimmed = text.trim();
  if (!/^[+-]?\d+$/.test(trimmed)) return none<number>();
  const value = Number(trimmed);
  return Number.isSafeInteger(value)
    ? some(value)
    : none<number>();
}

function positive(n: number): Option<number> {
  return n > 0 ? some(n) : none<number>();
}

function halfIfEven(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none<number>();
}

function process(text: string): Option<number> {
  return flatMap(
    flatMap(parseIntStrict(text), positive),
    halfIfEven
  );
}

console.log(process("24"));   // { kind: "some", value: 12 }
console.log(process("-8"));   // { kind: "none" }
console.log(process("25"));   // { kind: "none" }
console.log(process("abc"));  // { kind: "none" }
~~~

**`map`** places the return value of `f` into `some(...)` itself; **`flatMap`** returns **directly** the `Option<B>` result already produced by `f`, so it does not generate `Option<Option<B>>`.

These functions neither read global variables nor invoke I/O. `Option` returns new values instead of mutating input objects, making reasoning with **pure functions** and **immutable data** easier. However, TypeScript's `readonly` is a compile-time type-checking guarantee and does not make objects deeply immutable at runtime.

### 12.1. Implementing `join` from `flatMap`

~~~typescript
function join<T>(nested: Option<Option<T>>): Option<T> {
  return flatMap(nested, (inner) => inner);
}

console.log(join(some(some(3))));
// { kind: "some", value: 3 }

console.log(join(some(none<number>())));
// { kind: "none" }
~~~

Similar to Haskell's `join = (>>= id)`: the identity function makes the inner `Option<T>` the direct result.

### 12.2. Monad Laws in `flatMap` Form

With `of = some`, `flatMap`, and pure functions `f`, `g`:

~~~typescript
// Left identity
flatMap(some(x), f)  // equivalent to f(x)

// Right identity
flatMap(ma, some)    // equivalent to ma

// Associativity
flatMap(flatMap(ma, f), g)
// equivalent to
flatMap(ma, (x) => flatMap(f(x), g))
~~~

In this snippet, `x`, `ma`, `f`, `g` are illustrative notation, not declared variables meant to be run standalone. When writing real tests, you must supply values and compare by **result semantics**, such as both being `none` or both being `some(value)`, rather than comparing object addresses.

## 13. `Promise.then` Also Chains, but Its Semantics Must Be Understood

JavaScript Promises support a form of chaining:

~~~typescript
function fetchId(): Promise<number> {
  return Promise.resolve(7);
}

function fetchLabel(id: number): Promise<string> {
  return Promise.resolve(`ID-${id}`);
}

const label: Promise<string> =
  fetchId().then((id) => fetchLabel(id));

label.then(console.log); // "ID-7"
~~~

The `.then` callback returns `Promise<string>`, yet the final result remains **`Promise<string>`**, not `Promise<Promise<string>>` as observed by the API. This **resembles the `flatMap` chaining pattern**.

Even so, **Promise is a concrete runtime mechanism**:

- A Promise **can start work as soon as it is created**, without guaranteeing that the entire task is deferred until a consumer requests it.
- `.then` schedules callbacks and has **Promise/thenable assimilation** rules; these details go beyond flattening a simple pure data structure.
- Promise failure is represented via a **rejected** state, unlike `Either`, where `Left` is a pure value.
- Promises can wrap I/O or shared-state operations, so calling `.then` does not turn a computation into a pure function.

If you need to **describe deferred tasks**, you can use a `Task<A> = () => Promise<A>` type in application design or a dedicated effect library. However, the laws and resource behavior of each library must be evaluated individually; merely having a method named `flatMap` is not enough to prove the type obeys all Monad laws.

## 14. Effect Ordering and Conditions for Program Transformation

Transformations based on Monad laws generally **preserve the logical order of dependent steps**. They **do not** allow arbitrarily swapping the order of two effectful actions.

~~~haskell
main :: IO ()
main = do
  putStrLn "A"
  putStrLn "B"
~~~

Swapping the two lines prints `"B"` before `"A"`, which **changes observable behavior**. The associativity law of `bind` concerns changing **parentheses** in chaining, not **commuting** two actions.

Compare:

~~~text
(ma >>= f) >>= g           -- left-associated

ma >>= (\x -> f x >>= g)   -- right-associated
~~~

Both expressions preserve the same **dependency chain**. However:

~~~text
do { a <- first; b <- second; pure (a,b) }

do { b <- second; a <- first; pure (a,b) }
~~~

these two forms can differ if `first` and `second` are non-commuting effectful actions.

Similarly, `bind` does not automatically allow **parallelizing every step**. The next step may need the previous step's value to decide **whether to do anything, which API to call, or which parameters to use**. When tasks are independent, `Applicative` or parallel APIs with explicit contracts may be more appropriate.

### 14.1. Distinguishing Errors, Effects, and State

| Context | What does `bind` express? | What should not be inferred |
| --- | --- | --- |
| `Maybe` | Forward value if present | Every `Nothing` is a runtime exception |
| `Either e` | Forward success; preserve error branch | All errors are accumulated |
| `[]` | Expand and concatenate possibilities | Only at most one result exists |
| `IO` | Sequence actions under I/O semantics | Actions always succeed or cause no effects |
| Custom `Option` | Chain pure steps with/without a value | The type automatically satisfies all laws before verification |

**Monad is an interface for composing contextual computations**, not synonymous with "something that causes side effects". `Maybe`, `Either`, and lists can be used completely purely, while `IO` explicitly models side effects.

## 15. Trade-offs in Performance, Recursion, and Lazy Evaluation

`bind` offers a clear way to describe sequences of steps, but it does not automatically guarantee optimal memory usage, latency, or termination.

**With lists**, each `>>=` step can multiply the number of results. For instance, if a function returns two choices per input, several consecutive steps can create an **exponentially growing number of branches**. When only part of the result is needed, consider how branches are generated and pruned, as well as traversal order.

~~~haskell
choices :: Int -> [Int]
choices n = [n, n + 1]

take 8 ([0] >>= choices >>= choices >>= choices)
-- [0,1,1,2,1,2,2,3]
~~~

Laziness of Haskell lists allows **consuming a finite prefix** in many pipelines; however, an infinite or non-terminating branch can prevent subsequent branches from **ever being visited**, depending on traversal strategy. `bind` does not automatically provide *fair search*.

**With `Maybe`/`Either`**, step-chaining overhead is typically small, yet the algorithm inside a callback can still be expensive or non-terminating. Pure functions can still have infinite recursion; `flatMap` does not solve that on its own.

**With `IO`/asynchronous tasks**, latency depends on actual operations, scheduling policies, cancellation, timeouts, retries, and resource control. Explicit chaining reveals dependencies, while performance design requires tools suited to the runtime.

**With immutable state**, each step can return a new state; large copying costs can be reduced through controlled structural sharing. One should not conclude that "every Monad is slow" or "every `bind` step allocates nothing": that depends on the implementation, compiler, and data model.

## 16. Misconceptions to Avoid

| Claim | Accurate understanding |
| --- | --- |
| "Monads are only for I/O." | `Maybe`, `Either`, lists, and many pure structures also have Monads. |
| "`bind` always unwraps and returns a plain value." | The result has type **`m b`**, still inside the context. |
| "`map` and `flatMap` only differ in name." | `map` takes `a -> b`; `flatMap` takes `a -> m b`, then chains/flattens according to the context. |
| "`flatMap` is always like concatenating lists." | Concatenating lists is `[]`'s semantics; `Maybe` and `Either` have different rules. |
| "`join` flattens any two contexts." | The general Monad `join` has type `m (m a) -> m a`, for the same `m`. |
| "Writing `do` means creating reassignable variables." | `<-` in `do` binds a result to a name, not a mutable update assignment. |
| "Associativity lets you reorder two I/O operations." | Associativity only changes `bind` grouping, not effect ordering. |
| "Any Monad can run in parallel." | Later steps may depend on earlier data; check semantics and specific APIs. |
| "Using a Monad automatically collects all validation errors." | Standard `Either` Monad propagates a single error along the flow; accumulating independent errors typically uses Validation Applicative. |
| "A `Promise.then` is pure because it resembles `flatMap`." | Promises have scheduling and can wrap I/O; consider execution timing and effects. |
| "Merely naming a method `flatMap` makes a type a Monad." | An implementation must have an appropriate `pure` and obey the three Monad laws. |

## 17. Guided Practice with Solutions

### Exercise 1 — Distinguishing `map` and `bind`

Given:

~~~haskell
f :: Int -> Maybe Int
f n = if n > 0 then Just (n * 2) else Nothing
~~~

Give the type and result of:

~~~haskell
A. fmap f (Just 3)
B. Just 3 >>= f
C. Just (-3) >>= f
~~~

**Solution:** A has type `Maybe (Maybe Int)` and result `Just (Just 6)`. B has type `Maybe Int`, result `Just 6`. C has type `Maybe Int`, result `Nothing`. `fmap` preserves the outer `Maybe` layer; `bind` chains with the new `Maybe` layer.

### Exercise 2 — Identifying Which Step Fails

Given:

~~~haskell
checkEven :: Int -> Maybe Int
checkEven n = if even n then Just n else Nothing

increase :: Int -> Maybe Int
increase n = Just (n + 1)

pipeline :: Int -> Maybe Int
pipeline n = Just n >>= checkEven >>= increase
~~~

**Question:** What are `pipeline 4` and `pipeline 5`?

**Answer:** `pipeline 4` is `Just 5`; `pipeline 5` is `Nothing`, because `checkEven 5` returns `Nothing`, so the `increase` step is not called with a success value.

### Exercise 3 — Chaining Two Functions with Kleisli Composition

Suppose:

~~~haskell
import Text.Read (readMaybe)
import Control.Monad ((>=>))

parseInt :: String -> Maybe Int
parseInt = readMaybe

halfEven :: Int -> Maybe Int
halfEven n = if even n then Just (n `div` 2) else Nothing
~~~

Write a function `String -> Maybe Int` using `>=>`.

**Solution:**

~~~haskell
parseThenHalf :: String -> Maybe Int
parseThenHalf = parseInt >=> halfEven

parseThenHalf "8"   -- Just 4
parseThenHalf "7"   -- Nothing
~~~

### Exercise 4 — Lists Expanding Possibilities

Evaluate by hand:

~~~haskell
[1,2] >>= (\x -> [x, x * 10])
~~~

**Answer:** `[1,10,2,20]`. The function is applied to `1` then `2`, each result is a list, and the resulting lists are concatenated in order.

### Exercise 5 — Rewriting `do` as `bind`

~~~haskell
sumMaybe :: Maybe Int -> Maybe Int -> Maybe Int
sumMaybe left right = do
  a <- left
  b <- right
  pure (a + b)
~~~

**Solution:**

~~~haskell
sumMaybe left right =
  left >>= \a ->
  right >>= \b ->
  pure (a + b)
~~~

This is a chain of two bindings; if either argument is `Nothing`, the result is `Nothing`.

### Exercise 6 — Checking the Three Monad Laws

Given `m = Just 4`, `f x = Just (x+1)`, and `g x = if even x then Just (x*2) else Nothing`. Evaluate both sides of:

~~~haskell
(m >>= f) >>= g
m >>= (\x -> f x >>= g)
~~~

**Solution:** `m >>= f` is `Just 5`; applying `g 5` yields `Nothing`. On the right side, `f 4` gives `Just 5` and `>>= g` also gives `Nothing`. Both sides yield `Nothing`, illustrating the associativity law. A single concrete case **is not a general proof** for any Monad.

### Exercise 7 — Choosing Applicative or Monad

One system receives a **name** and a **phone number**, two fields that can be validated independently; another system takes a **country code** and then chooses the phone-number validation rule set based on that code. Which model should be preferred?

**Hint:** Independent fields fit **Applicative** (especially if you want to accumulate multiple errors using `Validation`). When you need the country code **to decide the validation function in the next step**, **Monad/`flatMap`** clearly expresses the dependency; the specific return type and error-handling policy must be designed accordingly.

## 18. Checklist When Using `flatMap` or `bind`

Before chaining processing steps, ask:

1. **What is the context?** Might values be missing (`Maybe`), report errors (`Either`), produce multiple results (`[]`), or perform effects (`IO`/Task)?
2. **Does the next step's function return a plain value or a contextual value?** Use `map` for `a -> b`; use `bind` for `a -> m b`.
3. **Are the steps genuinely dependent on each other?** If independent, `Applicative` may express the structure better.
4. **Are you accidentally creating nested contexts?** Do you need `join`/`flatMap`, or should you keep the nested layer because it has business meaning?
5. **Are the Monad laws preserved?** Especially when implementing your own `Option`, `Result`, `Task`, or state type.
6. **Does effect order matter?** Changing `bind` grouping differs from swapping two actions.
7. **How are errors handled?** Returning `Nothing`, preserving `Left`, throwing exceptions, retrying, or accumulating errors are different contracts.
8. **Are there time and memory bounds?** Lists can explode in branch count; I/O can time out; recursion/laziness might not terminate.
9. **Is the computational core pure and easy to test?** Keeping data immutable and separating effect boundaries makes reasoning clearer.

**Monad provides a uniform way to chain functions of the form `a -> m b`.** `bind`/`flatMap` takes the previous step's result in context, feeds the value into the next step, and keeps the result in **one context of the same kind** according to the Monad's rules. Thus, we can express validation chains that can fail, choices producing multiple results, dependent I/O actions, and business pipelines under a single model. The value of this approach lies in **explicit data types, clear composition laws, and controlled dependencies and side effects**.
