# Lifting Pure Values into a Context with `pure`

In **Functional Programming**, we often have an ordinary value, such as the number `5`, the string `"An"`, or an addition function. However, many computations do not operate solely on plain single values: a result may be **absent** (`Maybe`), **fail** (`Either`), contain **multiple possibilities** (a list), or be the outcome of an **I/O action**. How do we place a plain value into the same kind of context so it can be combined with those computations?

**`pure` is the operation that places a value into an Applicative context without adding any context effect of its own.** For example, in Haskell:

~~~haskell
pure 5 :: Maybe Int
-- Just 5

pure 5 :: [Int]
-- [5]

pure 5 :: Either String Int
-- Right 5
~~~

With the exact same call `pure 5`, the **result type** determines its interpretation: a present value, a single possibility in a list, or a successful computation. This is not just an object-creation utility. `pure` plays a foundational role in **Applicative**, allowing pure functions to be applied to values already inside a context while obeying consistent algebraic laws.

This lesson belongs to the **Applicative** chapter of the **FUNCTIONAL_PROGRAMMING** module. You will learn how to read the type signature of `pure`, understand practical examples, avoid confusing `pure` with function purity, and evaluate the limits of composition when side effects are involved.

## 1. The problem: pure values and values in context

Consider a pure function that calculates a price after tax:

~~~haskell
addTax :: Int -> Int -> Int
addTax percent amount =
  amount + (amount * percent) `div` 100

addTax 10 200
-- 220
~~~

The function takes two `Int`s and returns an `Int`. It does not read files, query databases, or mutate external state. Now suppose the price comes from input data and **may be invalid**:

~~~haskell
price :: Maybe Int
price = Just 200
~~~

We cannot pass `price` directly where an `Int` is expected because `Maybe Int` and `Int` are different types. One approach is to apply a function to the value *inside* the context:

~~~haskell
fmap (addTax 10) price
-- Just 220
~~~

But if we want to **put the function `addTax 10` itself into the `Maybe` context** first, we use `pure`:

~~~haskell
pure (addTax 10) :: Maybe (Int -> Int)
-- Just <function>  (conceptual representation; functions cannot be printed directly)

(pure (addTax 10) <*> price) :: Maybe Int
-- Just 220
~~~

`pure` creates a **function inside the context**; the `<*>` operator applies that function to a value inside the same kind of context. From these two basic operations, we can combine entire chains of computations while explicitly representing failure, I/O, or other contexts.

## 2. Reading the type signature of `pure`

In Haskell:

~~~haskell
pure :: Applicative f => a -> f a
~~~

This can be read piece by piece:

| Component | Meaning |
| --- | --- |
| `a` | An ordinary value type, such as `Int`, `String`, or a function type |
| `f` | A type constructor / context such as `Maybe`, `[]`, `Either String`, `IO` |
| `f a` | A value of type `a` placed inside context `f` |
| `Applicative f =>` | `f` must provide an Applicative implementation obeying the laws of this structure |

Key point: **`f` here is not a data-processing function**. It is a **type constructor** that takes a value type and produces a new type. For example:

~~~text
f = Maybe            then f a = Maybe a
f = []               then f a = [a]
f = Either String    then f a = Either String a
f = IO               then f a = IO a
~~~

For `Either`, the error branch type must be fixed first: `Either String` takes the success type `a` to produce `Either String a`. Haskell infers `f` from the surrounding context or type annotations.

~~~haskell
integerMaybe :: Maybe Int
integerMaybe = pure 42

integerEither :: Either String Int
integerEither = pure 42

integerList :: [Int]
integerList = pure 42
~~~

In a standalone call `pure 42`, without sufficient type constraints, the compiler **cannot uniquely guess the intended context**. Therefore, when learning or experimenting in GHCi, specify concrete type annotations.

## 3. Where does `pure` sit in Applicative?

In modern Haskell, the `Applicative` typeclass has two core operations:

~~~haskell
class Functor f => Applicative f where
  pure  :: a -> f a
  (<*>) :: f (a -> b) -> f a -> f b
~~~

This is the core interface simplified for learning; the library also provides several related methods and defaults.

- **`pure`** takes a plain value/function and places it into context `f`.
- **`<*>`** takes **a function in context `f`** and **an argument in the same context `f`**, producing a result in that context.
- **`fmap`** from `Functor` takes a plain function `a -> b` and transforms a value `f a` into `f b`.

Type diagram:

~~~text
                        pure
              a -----------------> f a

                       pure
         (a -> b) ----------------> f (a -> b)
                                     |
                                     |  <*>  f a
                                     v
                                    f b
~~~

Example:

~~~haskell
pure (+1) :: Maybe (Int -> Int)
-- Just <function>

pure (+1) <*> Just 2
-- Just 3

pure (+1) <*> Nothing
-- Nothing
~~~

Since `(+1)` is a pure function, `pure (+1)` creates a function placed inside `Maybe`. When applied using `<*>`, the result is present if the argument is present; if the argument is `Nothing`, the result is also `Nothing`.

**`pure` does not check for success or failure itself**. It provides a **starting point that adds no errors or effects** for applying functions in a context.

## 4. In `Maybe`, `pure` represents a guaranteed present value

`Maybe a` models a computation that can yield `Just value` or no result (`Nothing`). Rule:

~~~haskell
pure x = Just x       -- specific to Applicative Maybe
~~~

Examples:

~~~haskell
pure "An" :: Maybe String
-- Just "An"

pure 0 :: Maybe Int
-- Just 0

pure True :: Maybe Bool
-- Just True
~~~

Important distinction:

~~~haskell
Nothing :: Maybe Int
-- No Int value

pure 0 :: Maybe Int
-- Just 0: has an Int value equal to 0

pure Nothing :: Maybe (Maybe Int)
-- Just Nothing: has a Maybe Int value, and the inner value is Nothing
~~~

`pure Nothing` is **not identical to** `Nothing`. The first expression has **two layers of context**, where the outer layer indicates that a `Maybe Int` value was lifted successfully.

### 4.1. Applying a two-parameter function

~~~haskell
total :: Int -> Int -> Int
total price shipping = price + shipping

result :: Maybe Int
result = pure total <*> Just 200 <*> Just 30
-- Just 230
~~~

Step-by-step types:

~~~text
pure total
  :: Maybe (Int -> Int -> Int)

pure total <*> Just 200
  :: Maybe (Int -> Int)

pure total <*> Just 200 <*> Just 30
  :: Maybe Int
~~~

Thanks to **currying**, after the first `<*>`, we have a function waiting for the next parameter. If an argument is `Nothing`:

~~~haskell
pure total <*> Just 200 <*> Nothing
-- Nothing
~~~

This is a way to **combine optional inputs** without manually writing nested `case` branches.

## 5. Practical example: creating data when all fields are valid

Suppose a system receives a guest name and number of nights from a form. The data may be missing or malformed. We want to **separate pure validation logic** from record construction.

~~~haskell
import Text.Read (readMaybe)

data Booking = Booking
  { guestName :: String
  , nights    :: Int
  } deriving (Eq, Show)

nonEmpty :: String -> Maybe String
nonEmpty input =
  if null input then Nothing else Just input

positiveInt :: String -> Maybe Int
positiveInt input =
  case readMaybe input of
    Just n | n > 0 -> Just n
    _              -> Nothing

makeBooking :: String -> String -> Maybe Booking
makeBooking guestInput nightsInput =
  pure Booking
    <*> nonEmpty guestInput
    <*> positiveInt nightsInput
~~~

Usage:

~~~haskell
makeBooking "Lan" "3"
-- Just (Booking {guestName = "Lan", nights = 3})

makeBooking "" "3"
-- Nothing

makeBooking "Lan" "-2"
-- Nothing
~~~

`Booking` is a **data constructor** with a type equivalent to `String -> Int -> Booking`. `pure Booking` puts that constructor into `Maybe`, and `<*>` feeds the validated fields in one by one.

We can also write this concisely using `fmap`:

~~~haskell
makeBooking guestInput nightsInput =
  Booking <$> nonEmpty guestInput <*> positiveInt nightsInput
~~~

Both forms give the same result in `Maybe`, because of the law:

~~~haskell
pure f <*> value == fmap f value
~~~

The takeaway is that **`pure` provides the initial builder function**, while `<*>` expresses how values that may fail are composed. `Maybe` only tells you whether a result exists or not; if you need **detailed error messages** or **simultaneous accumulation of multiple errors**, you should choose a more suitable type and composition mechanism.

## 6. In `Either`, `pure` creates the success branch

`Either e a` is commonly used to preserve either an **error `e`** or a **success value `a`**. When `f = Either String`:

~~~haskell
pure 42 :: Either String Int
-- Right 42

pure "OK" :: Either String String
-- Right "OK"
~~~

**`pure` for `Either e` uses `Right`**, because that is the value present in the success context; it never creates an error on its own.

~~~haskell
sumEither :: Either String Int
sumEither = pure (+) <*> Right 10 <*> Right 20
-- Right 30

failed :: Either String Int
failed = pure (+) <*> Left "invalid price" <*> Right 20
-- Left "invalid price"
~~~

If there is an error, the standard Applicative for `Either` **stops at the appropriate error according to the application structure**, rather than collecting all errors into a list. To **accumulate errors**, some libraries provide a dedicated validation type (often called `Validation`) whose Applicative combines errors via a combining structure.

A trap with **nested contexts**:

~~~haskell
pure (Left "bad" :: Either String Int)
  :: Either String (Either String Int)
-- Right (Left "bad")
~~~

`pure` **does not inspect the `Left` inside to turn it into an outer error**. It simply places **the entire `Left "bad"` value** into the `Right` success branch of the outer `Either`.

## 7. In lists, `pure` creates a single possibility

The Applicative for lists `[]` models combining **multiple possible outcomes**:

~~~haskell
pure 5 :: [Int]
-- [5]

pure "hi" :: [String]
-- ["hi"]
~~~

This is a **single-element list**, not an infinite list. For example:

~~~haskell
[(+1), (*2)] <*> [10,20]
-- [11,21,20,40]
~~~

The standard list Applicative applies **every function to every value** (in function-then-value order), producing all possible combinations:

~~~text
(+1) with 10, 20  -> 11, 21
(*2) with 10, 20  -> 20, 40
Result            -> [11,21,20,40]
~~~

When lifting a pure function into a list with `pure`, we only have **one function**, so:

~~~haskell
pure (+1) <*> [10,20]
-- [11,21]
~~~

If you lift **a list as a value**, the context adds another layer:

~~~haskell
pure [1,2] :: [[Int]]
-- [[1,2]]
~~~

Do not confuse `pure [1,2]` with `[1,2]`: one is **a list containing one list**, while the other is a list containing two numbers.

## 8. In `ZipList`, `pure` can represent an infinite repeating sequence

Interestingly, for nearly the same list-like data structure, **the Applicative rules can differ**. `ZipList` in `Control.Applicative` combines elements **position-by-position**, unlike the all-pairs combination of standard lists.

~~~haskell
import Control.Applicative (ZipList(..))

getZipList (ZipList [(+1), (*2)] <*> ZipList [10,20])
-- [11,40]
~~~

So how must `pure` behave for the law **`pure id <*> v = v`** to hold for a list of any length?

If `pure id` held only **one** `id` function, zipping would produce at most **one** value, dropping the remaining elements. Therefore, `pure x` for `ZipList` uses an **infinite repeating sequence of value `x`**:

~~~haskell
take 4 (getZipList (pure 7 :: ZipList Int))
-- [7,7,7,7]

getZipList (pure (+1) <*> ZipList [10,20,30])
-- [11,21,31]
~~~

This repeating sequence **can be infinite under Haskell's lazy semantics**. There is no need to construct the entire sequence just to get three results. This clearly shows that **`pure` is not simply calling a fixed constructor**; its implementation meaning depends on the Applicative structure and the laws it must satisfy.

| Context | What does `pure 7` mean? |
| --- | --- |
| `Maybe Int` | `Just 7`: a present value |
| `Either String Int` | `Right 7`: success |
| `[Int]` | `[7]`: a single possibility |
| `ZipList Int` | A sequence of 7s repeated for positional application |

## 9. In `IO`, `pure` creates an action returning a value without performing I/O itself

`IO a` is the type of an **I/O action** that can produce a value of type `a` when executed. For `IO`:

~~~haskell
pure "hello" :: IO String
~~~

This expression is an **action returning a string**; by itself it **does not read files, print to the screen, or call an API**.

~~~haskell
main :: IO ()
main = do
  message <- pure "Hello"
  putStrLn message
~~~

Here, **`putStrLn` is the action that produces the screen-printing effect**. `pure` merely places the string value into the `IO` program structure.

### 9.1. `pure` does not execute an I/O action placed inside it

This is a very easy example to get wrong:

~~~haskell
outer :: IO (IO ())
outer = pure (putStrLn "Hello")
~~~

`outer` is an `IO` action that, when run, **returns another `IO ()` action**. Running only the outer layer does not execute the inner print action.

~~~haskell
main :: IO ()
main = do
  inner <- outer
  inner
~~~

This `main` prints `"Hello"` because **`inner` is executed**. `pure` has no magic ability to "wash away" an action's side effects, nor does it run the wrapped action on its own.

In multi-paradigm languages, wrapping a value into `Promise`, `Task`, `Result`, or `Option` may be named `of`, `unit`, `succeed`, `resolve`, or `pure` depending on the library. **Do not equate them based on name alone**: JavaScript's `Promise.resolve` has specific promise/thenable-unwrapping behavior, and Promises schedule execution according to their own rules. To claim an API is a valid `pure` implementation, you must inspect its specific semantics and Applicative laws.

## 10. Function context: `pure` does not have to create a displayable container

Beyond `Maybe`, lists, and `IO`, **functions taking the same input type** can also form an Applicative. For the function context `(->) r`, the value:

~~~haskell
pure 42 :: Int -> Int
~~~

is **a constant function** that always returns `42` and ignores its argument:

~~~haskell
answer :: Int -> Int
answer = pure 42

answer 99
-- 42

answer (-7)
-- 42
~~~

The idea is: when a context represents **computations depending on an environment `r`**, putting a pure value into the context means **creating a computation that does not depend on the environment**.

This model is close to how **Reader** is read in FP: other functions can use the environment, while `pure x` always returns `x`. Once again, `pure` cannot be explained merely as "wrapping in `Just`"; it depends on how the context is defined.

## 11. Applicative laws clarify the role of `pure`

`pure` and `<*>` cannot be implemented arbitrarily. A proper Applicative must obey **algebraic laws**. The laws below apply in the appropriate semantic model for a lawful Applicative:

| Law | Expression | Meaning |
| --- | --- | --- |
| **Identity** | `pure id <*> v = v` | Lifting the identity function into context and applying it leaves the result unchanged |
| **Homomorphism** | `pure f <*> pure x = pure (f x)` | Computing on pure values and lifting into context equals lifting both and applying |
| **Interchange** | `u <*> pure y = pure ($ y) <*> u` | Applying a pure value can be expressed from the other side |
| **Composition** | `pure (.) <*> u <*> v <*> w = u <*> (v <*> w)` | Function composition inside the context must be consistent |

In the table, `v`, `u`, and `w` are values already in the appropriate context; `f`, `x`, and `y` are ordinary functions or values. The notation `($ y)` in Haskell is a function that takes a function `g` and returns `g y`.

### 11.1. The Homomorphism law directly relates to `pure`

~~~haskell
pure (+3) <*> pure 5 :: Maybe Int
-- Just 8

pure ((+3) 5) :: Maybe Int
-- Just 8
~~~

The law states: **if both the function and the argument originate from pure values**, applying them inside the context is equivalent to computing first and then lifting the result into the context.

~~~text
Path 1: pure f   <*>   pure x
                    |
                    v
                   f a

Path 2:      f x  -- computed on pure values
                |
               pure
                |
                v
               f a
~~~

Note that `f a` in the diagram denotes **the result type already in context**, while `f` is used as a plain function in `pure f`; when reading Haskell code, rely on type signatures to distinguish these two roles of the letter `f`.

### 11.2. Identity explains why implementations differ across contexts

With `Maybe`:

~~~haskell
pure id <*> Just 10
-- Just 10
~~~

With `ZipList`, `pure id` must provide `id` at **every position** so that zipping does not truncate the result. It is the **laws** that help us understand why `pure` implementations differ across contexts.

**No law requires every Applicative to run effects in parallel or reorder effects.** The composition law only speaks to the consistency of application structure. Reordering effects requires additional assumptions about independence and observability of the context.

## 12. Distinguishing `pure`, `fmap`, `<*>`, `liftA2`, and `>>=`

These operations are closely related but solve different problems:

| Operation | Conceptual type | Use when |
| --- | --- | --- |
| **`pure`** | `a -> f a` | You have a plain value and want to lift it into Applicative |
| **`fmap`** | `(a -> b) -> f a -> f b` | You have a plain function and want to transform a value already in context |
| **`<*>`** | `f (a -> b) -> f a -> f b` | Both the function and argument are in the same context |
| **`liftA2`** | `(a -> b -> c) -> f a -> f b -> f c` | Applying a two-argument function to two values in context |
| **`>>=`** | `m a -> (a -> m b) -> m b` | The next step depends on the **value received** from the previous computation, in a Monad context |

Equivalent examples in `Maybe`:

~~~haskell
fmap (+1) (Just 2)
-- Just 3

pure (+1) <*> Just 2
-- Just 3

pure (+) <*> Just 2 <*> Just 5
-- Just 7

liftA2 (+) (Just 2) (Just 5)
-- Just 7
~~~

To use `liftA2`, you can import:

~~~haskell
import Control.Applicative (liftA2)
~~~

The two expressions `fmap f x` and `pure f <*> x` are equivalent for a lawful Applicative. Therefore, at the **first function** position of a pipeline, many developers prefer writing **`Constructor <$> x <*> y`** over **`pure Constructor <*> x <*> y`** because it is more concise. The second form often helps learners see the role of `pure` clearly.

### 12.1. Why is Applicative different from Monad?

With Applicative, **the structure of computations to combine is already determined**, even though each computation may still produce side effects according to the context's semantics. The value from a previous step is passed to a **pure function** inside the context, rather than directly selecting **a new effect structure**.

With Monad, the function on the right-hand side of `>>=` can inspect the received value to **decide the next computation**:

~~~haskell
import Text.Read (readMaybe)

chooseShipping :: Int -> Maybe String
chooseShipping weight
  | weight <= 0 = Nothing
  | weight > 20 = Just "freight"
  | otherwise   = Just "standard"

shippingFor :: String -> Maybe String
shippingFor input =
  (readMaybe input :: Maybe Int) >>= chooseShipping
~~~

Here, after reading the weight, `chooseShipping` decides the next contextual value. For `Maybe`, this same outcome could also be expressed with `fmap` followed by flattening one nested context layer; the **general** distinction is that Monad provides `>>=` to compose steps that **return a context** based on a value.

An example clearly showing selection of an **I/O action** based on a value:

~~~haskell
loadConfig :: IO String
loadConfig = do
  mode <- getLine
  if mode == "prod"
    then readFile "production.conf"
    else readFile "development.conf"
~~~

The file-reading action is chosen **after knowing** `mode`. `pure` only places a value into `IO`; it does not replace coordinating dependent steps like this. In a real pipeline, both Applicative and Monad can be used in their appropriate places.

## 13. `pure` in multi-paradigm languages

Haskell has the `Applicative` typeclass at the language level. TypeScript or JavaScript typically implement similar patterns via **each data type's API**. To see the idea, look at a minimal `Option`:

~~~typescript
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });

function ap<A, B>(
  wrappedFn: Option<(value: A) => B>,
  wrappedValue: Option<A>
): Option<B> {
  if (wrappedFn.tag === "none" ||
      wrappedValue.tag === "none") {
    return none<B>();
  }
  return some(wrappedFn.value(wrappedValue.value));
}

const result = ap(
  some((x: number) => x + 1),
  some(4)
);

console.log(result); // { tag: "some", value: 5 }
~~~

Here, **`some(value)` plays a role similar to `pure` of `Maybe`**; `ap` is similar to `<*>`. Both functions perform no I/O and return new data, matching design with **pure functions** and **immutable data**.

However, this **does not automatically create a generic Applicative typeclass in TypeScript**. Each context needs its own API design, combination rules, and corresponding law checks; TypeScript's `readonly` is a type-level check and does not freeze objects at runtime.

A transferable lesson: when you see `of`, `unit`, `success`, `some`, or `pure` in a library, **inspect the output type and combination contract** instead of inferring solely from the function name.

## 14. Purity, side effects, and execution cost

The name **`pure`** can mislead beginners into thinking it is a tool that checks or forces every computation to be a **pure function**. In reality:

- `pure` is an **operation name in Applicative**; it does not inspect a function to see whether it has side effects.
- `pure` creates a computation that **adds no context effects of its own**. However, *the value placed inside* may be a description of an effectful action, such as `IO ()`.
- Calling a pure function may **not terminate** or may be expensive. `pure` does not guarantee termination, time complexity, or data safety.
- When using `pure` with a lazy structure like `ZipList`, data may be **generated on demand**; `pure` does not necessarily materialize all values.
- `pure` does not by itself guarantee that Applicative computations can **run in parallel**. Structural independence, effect ordering, and parallelizability are separate questions.

Example of laziness:

~~~haskell
take 3 (getZipList (pure 9 :: ZipList Int))
-- [9,9,9]
~~~

There is no need to store an infinite list of `9`s in RAM before `take` returns the result. However, if a user tries to demand the **entire** infinite sequence, the computation cannot materialize the whole list in finite time.

Example of termination:

~~~haskell
neverFinishes :: Maybe Integer
neverFinishes = pure (sum [1..])
~~~

The expression can construct the outer `Just` wrapper lazily, but if the **inner sum value is needed**, computing `sum [1..]` over an infinite sequence will not terminate. `pure` does not turn a non-terminating computation into a completed result.

## 15. Common errors

| Claim | Correction |
| --- | --- |
| "`pure` means the supplied function has been verified as pure." | `pure` is an Applicative operation, not a side-effect verifier. |
| "`pure x` is always equivalent to `Just x`." | Only true in `Maybe`; `Either`, `[]`, `ZipList`, and `IO` have their own rules. |
| "`pure Nothing` is just `Nothing`." | For an outer `Maybe` context, `pure Nothing` is `Just Nothing`, i.e., two layers of context. |
| "`pure [1,2] :: [[Int]]` yields `[1,2]`." | The result is `[[1,2]]`: the single element is a list. |
| "`pure (putStrLn \"X\")` immediately prints `X`." | `pure` places the action inside another `IO` layer; it only prints when the inner action is executed. |
| "`pure` for lists and `ZipList` are the same." | Standard lists use a singleton; `ZipList` uses a repeating sequence to satisfy the laws. |
| "Having an Applicative means everything can run in parallel." | You must inspect the ordering and effect semantics of the specific context. |
| "If `pure x` has type `f a`, any `f` is valid." | `f` must have a corresponding and lawful Applicative implementation. |
| "Applicative and Monad differ only in syntax." | Monad allows choosing the next computation based on the value just received. |
| "`pure` solves all error and state problems." | The context type and composition rules determine how errors, I/O, and state are handled. |

## 16. Practice exercises with solutions

### Exercise 1. Predict the result by context

Evaluate:

~~~haskell
A. pure 8 :: Maybe Int
B. pure 8 :: [Int]
C. pure 8 :: Either String Int
D. pure Nothing :: Maybe (Maybe Int)
E. pure [2,4] :: [[Int]]
~~~

**Solution:**

~~~text
A. Just 8
B. [8]
C. Right 8
D. Just Nothing
E. [[2,4]]
~~~

Questions D and E test the ability to distinguish **the lifted value** from **the outer context**.

### Exercise 2. Build computations with `pure` and `<*>`

Given:

~~~haskell
makePair :: Int -> String -> (Int, String)
makePair x label = (x, label)
~~~

Evaluate:

~~~haskell
pure makePair <*> Just 3 <*> Just "red"
pure makePair <*> Just 3 <*> Nothing
~~~

**Solution:** the first expression yields `Just (3,"red")`, and the second yields `Nothing` (can be annotated with type `Maybe (Int, String)`). `pure makePair` creates a two-parameter function inside `Maybe`, and each `<*>` supplies one more argument.

### Exercise 3. Compare list and ZipList

~~~haskell
[(+1), (*2)] <*> [3,4]
getZipList (ZipList [(+1), (*2)] <*> ZipList [3,4])
take 3 (getZipList (pure 0 :: ZipList Int))
~~~

**Answers:** `[4,5,6,8]`, `[4,8]`, and `[0,0,0]`, respectively. Standard list application produces combinations; `ZipList` applies positionally, and `pure` repeats the value enough times not to truncate the zip.

### Exercise 4. Spot the two-effect-layers mistake

Someone writes:

~~~haskell
action :: IO (IO ())
action = pure (putStrLn "Saved")
~~~

They expect executing `action` will print `"Saved"`. Is this expectation right?

**Solution:** not right. Running `action` returns **another I/O action**. To print, the inner action must be executed:

~~~haskell
main :: IO ()
main = do
  inner <- action
  inner
~~~

### Exercise 5. Check the Homomorphism law

With `f = (*3)`, `x = 4`, and context `Maybe`, compare:

~~~haskell
pure (*3) <*> pure 4 :: Maybe Int
pure ((*3) 4) :: Maybe Int
~~~

**Solution:** both yield `Just 12`. This is **one illustrative case** of the Homomorphism law; a few passing examples are not enough to prove an arbitrary Applicative implementation is always lawful.

### Exercise 6. Choose the right operation

Choose `pure`, `fmap`, `<*>`, or `>>=` for each need:

1. You have the number `12` and want to create `Maybe Int`.
2. You have `Maybe Int` and want to increment the number inside by 1.
3. You have `Maybe (Int -> Int)` and `Maybe Int` and want to apply the function.
4. You have a value from the previous step and must use it to **decide the next I/O action**.

**Answers:** (1) `pure`; (2) `fmap`; (3) `<*>`; (4) typically `>>=` or Monad `do` syntax.

## 17. Self-check when using `pure` in design

When encountering `pure` in FP code, ask yourself:

1. **What is the context?** `Maybe`, `Either`, list, `ZipList`, `IO`, environment function, or a custom type?
2. **What type is the lifted value?** A number, a record, a constructor, a function, or an action inside another context?
3. **What structure does `pure` create?** `Just`, `Right`, singleton, repeating sequence, value-returning action, or constant function?
4. **Is the value already in the context?** If so, calling `pure` again may **add an unwanted extra layer**.
5. **Which operation comes next?** `fmap` for a plain function, `<*>` for a function in context, `liftA2` for a two-parameter function, `>>=` when dependent steps must be composed.
6. **Are the Applicative laws preserved?** Especially Identity and Homomorphism when designing a new instance.
7. **Are any effects or errors misunderstood?** `pure` does not execute I/O, does not accumulate errors on its own, and does not turn a non-terminating task into a terminating one.

**`pure` is the bridge from ordinary values to contextual computation.** In `Maybe` it represents a present value; in `Either` it is success; in a list it is a single possibility; in `ZipList` it is a repeated value; in `IO` it is an action returning a result without creating effects itself. By combining `pure` with `<*>` and obeying the Applicative laws, we can bring pure functions into pipelines that handle failure, multiple results, or I/O while keeping each context's boundaries and meaning clear.
