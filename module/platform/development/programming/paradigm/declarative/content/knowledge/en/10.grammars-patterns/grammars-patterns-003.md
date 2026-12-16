# Alternation Order, Greediness, and Their Effect on Matching Results

A regular expression (regex) describes a pattern that an input string must satisfy. A pattern may contain multiple alternation branches, repeated groups, optional groups, and sequential conditions. When a string matches multiple interpretations, the engine must decide which one takes precedence and when to backtrack to try another choice.

Therefore, two expressions that appear equivalent in the set of accepted strings can still return **different matched substrings**, **different capturing groups**, or **different execution times**. Branch order, quantifier greediness, and backtracking strategy are an important part of the observable semantics of a regex.

This lesson uses Java `Pattern` syntax for concrete examples. Many Perl-style engines also use a leftmost-first branch priority strategy, though not all regex engines are identical. Some POSIX-compliant engines pick the longest match at the earliest starting position (*leftmost-longest*). When porting expressions across languages or tools, check the contract of the target engine.

## 1. A Pattern Can Match in Multiple Ways

Consider the string `catalog` and the pattern:

```regex
cat|catalog
```

The `|` symbol denotes alternation: match `cat` or `catalog`. In Java, when using `find()`, the engine locates the earliest starting position; at the same position, it tries the left branch first. Because `cat` already matches, the found result is `cat`, even though the `catalog` branch could match longer.

```java
Pattern pattern = Pattern.compile("cat|catalog");
Matcher matcher = pattern.matcher("catalog");

if (matcher.find()) {
    System.out.println(matcher.group()); // cat
}
```

If we swap the branch order:

```regex
catalog|cat
```

then `find()` returns `catalog`. The set of strings recognizable by the two expressions may be the same in many contexts, yet the matched substring received by the application has changed.

This is why alternation order matters in tokenizers, log parsers, syntax routers, and matching patterns with shared prefixes.

## 2. Leftmost-First and Alternation Branch Order

In the Java engine, the alternation operator `|` prioritizes trying branches from left to right at the current position. The engine selects the first branch that allows the rest of the pattern to complete according to the requirements of the match operation.

The last point is crucial: the engine can backtrack out of a branch if the remainder of the pattern fails to match. For example:

```java
Pattern pattern = Pattern.compile("cat|catalog");
Matcher matcher = pattern.matcher("catalog");

System.out.println(matcher.find());   // true
System.out.println(matcher.group());  // cat

System.out.println(pattern.matcher("catalog").matches()); // true
```

`find()` accepts a substring, so the `cat` branch is already enough to produce a result. `matches()` requires the entire input region to match. The `cat` branch leaves `alog`, failing the requirement; the engine tries the next branch `catalog` and succeeds.

This branch-priority strategy can be visualized as follows:

```mermaid
flowchart TD
    A[Reach start position] --> B[Try left branch]
    B --> C{Rest of pattern matches?}
    C -->|Yes| D[Accept result via this branch]
    C -->|No| E[Backtrack and try next branch]
    E --> F{More branches left?}
    F -->|Yes| B
    F -->|No| G[Try next start position or fail]
```

The diagram illustrates the high-level backtracking behavior of a Java-style engine; internal optimization details may differ, but results must adhere to the matching contract.

### 2.1. Placing Specific Branches Before General Branches

When one branch is a prefix of another, it is usually best to place the more specific or longer branch first if the application wants the longest token:

```regex
==|=|!=|<=|<|>=|>
```

For example, if `=` is placed before `==`, `find()` on the string `==` may only match the first `=` token. Putting `==` before `=` explicitly expresses priority for the two-character operator.

However, "longer branch first" is a common design heuristic, not a mandatory rule for every regex. If business semantics require prioritizing a shorter branch, write that exact order and test the result.

### 2.2. Branch Priority Differs from Longest-Match Selection

In Java, branch order is part of matching priority. The engine does not by default compare every branch and pick the one yielding the longest string. With `find()`, the first branch that succeeds at the earliest starting position can determine the result.

Some POSIX engines apply the leftmost-longest rule: pick the earliest starting position, then pick the longest match at that position under standard rules. Consequently, the same regex can yield different matches between Java/Perl-like engines and POSIX engines.

## 3. matches(), lookingAt(), and find() Change the Matching Scope

Alternation order also depends on the operation the application calls on `Matcher`.

| Method | Requirement | Example Meaning |
|---|---|---|
| `matches()` | The entire input region must match | Validating an entire postal code string |
| `lookingAt()` | Match starts from the beginning of the region, need not consume the whole string | Reading a token at the start of a string |
| `find()` | Finds the next match at any position | Finding an email or code inside text |

Example:

```java
Pattern pattern = Pattern.compile("cat|catalog");

Matcher a = pattern.matcher("catalog");
System.out.println(a.matches());   // true: whole string matches via catalog branch

Matcher b = pattern.matcher("catalog");
System.out.println(b.lookingAt()); // true: cat branch matches from start
System.out.println(b.group());     // cat

Matcher c = pattern.matcher("my catalog");
System.out.println(c.find());      // true
System.out.println(c.group());     // cat
```

If you need to validate the entire input, use `matches()` or anchor the pattern with `^` and `$` as appropriate for the context. If using `find()` to extract tokens or substrings, design branch order and token boundaries deliberately.

## 4. Greedy Quantifiers: Preferring to Consume as Much as Possible

Common quantifiers in Java regex are greedy by default:

| Quantifier | Meaning |
|---|---|
| `X?` | Zero or one X |
| `X*` | Zero or more X |
| `X+` | One or more X |
| `X{m,n}` | From m to n times X |

A greedy quantifier tries the maximum possible number of repetitions first, then the engine can backtrack if the rest of the pattern does not match.

Example with the string:

```text
BEGIN one END two END
```

Pattern:

```regex
BEGIN.*END
```

`.*` is greedy. It can swallow up to the final `END`, so the match is:

```text
BEGIN one END two END
```

This is useful if you want the span from the first `BEGIN` to the last `END`, but usually wrong if each `BEGIN ... END` pair is an independent record.

### 4.1. Greedy Can Still Backtrack

"Greedy" does not mean the quantifier grabs elements and never gives them back. For example:

```java
Matcher matcher = Pattern.compile("a*a").matcher("aaa");
System.out.println(matcher.find());  // true
System.out.println(matcher.group()); // aaa
```

`a*` can initially consume all three `a` characters. However, the pattern still has a trailing `a`, so the engine backs up to yield one character to the remainder. The final result is still the entire `aaa`.

Greediness describes the order in which choices are tried, not a commitment that consumed elements cannot be returned.

## 5. Lazy Quantifiers: Preferring to Consume as Little as Possible

Appending `?` after a greedy quantifier creates a lazy (*reluctant* or *lazy*) quantifier:

| Greedy | Reluctant |
|---|---|
| `X?` | `X??` |
| `X*` | `X*?` |
| `X+` | `X+?` |
| `X{m,n}` | `X{m,n}?` |

A lazy quantifier tries the smallest repetition count first, then increments gradually if the remainder of the pattern has not yet matched.

With the string:

```text
BEGIN one END two END
```

the pattern:

```regex
BEGIN.*?END
```

will stop at the first `END` that can complete the pattern. Result:

```text
BEGIN one END
```

Lazy is useful when you need the shortest segment satisfying an ending condition. However, it does not automatically understand nested structures. For instance, HTML/XML with nested tags cannot be parsed properly merely by changing `.*` to `.*?`; you need a structure-aware parser or a pattern restricted to a very specific format.

### 5.1. Lazy Does Not Mean Faster

Lazy quantifiers only change the order in which repetition counts are tried. The engine may still have to try many choices and backtrack. In some patterns, lazy finds a result sooner; in others, it has to expand step by step and incurs similar or higher cost.

Choose greedy or lazy based on the semantics of the segment to extract, then measure performance on real data.

## 6. Possessive Quantifiers and Atomic Groups

Java regex supports *possessive quantifiers*:

| Greedy | Possessive |
|---|---|
| `X?` | `X?+` |
| `X*` | `X*+` |
| `X+` | `X++` |
| `X{m,n}` | `X{m,n}+` |

A possessive quantifier consumes as much as possible without allowing the engine to backtrack and give back consumed parts. For example:

```java
System.out.println(Pattern.matches("a*a", "aaa"));  // true
System.out.println(Pattern.matches("a*+a", "aaa")); // false
```

With `a*a`, the engine can give back one `a` so the trailing `a` matches. With `a*+a`, `a*+` consumes all three characters and refuses to yield, leaving no characters for the trailing `a` to match.

Java also supports *atomic groups* `(?>X)`. Once the engine exits an atomic group with a match, it will not backtrack into that group:

```regex
(?>a*)a
```

This pattern behaves similarly to the possessive example: the atomic group consumes the `a` characters and does not give any back to the trailing `a`.

Possessive quantifiers and atomic groups can shrink the backtracking space, but they can also cause a pattern to stop matching inputs that previously matched. Use them only when refusing to backtrack reflects the intended semantics.

## 7. Branch Order and Capturing Groups Affect Extracted Data

Not only does the overall match change; *capturing groups* can also receive different values depending on the chosen branch.

Example:

```java
Matcher first = Pattern.compile("(a|ab)(b?)").matcher("ab");
if (first.matches()) {
    System.out.println(first.group(1)); // a
    System.out.println(first.group(2)); // b
}

Matcher second = Pattern.compile("(ab|a)(b?)").matcher("ab");
if (second.matches()) {
    System.out.println(second.group(1)); // ab
    System.out.println(second.group(2)); // empty string
}
```

In the first expression, the `a` branch is tried first; `(b?)` receives `b`. In the second expression, the `ab` branch is tried first, so the first group receives all of `ab`, and the second group matches the empty string. Both expressions match the entire string, yet the data in the groups differs.

If the application uses `group(1)` and `group(2)` to build objects or store data, branch order is part of the output contract. When modifying a regex, test both `group()` and the sub-groups, not just whether `matches()` returns true.

## 8. Alternation Order in Tokenizers

A lexer or tokenizer often needs to select a valid token at the current position. If operators share a prefix, branch order can determine which token is recognized.

Suppose a language has operators `=`, `==`, `<`, `<=`:

```regex
==|=|<=|<
```

Place two-character operators before single-character operators to prioritize longer tokens at the same position. If you write:

```regex
=|==|<|<=
```

then when scanning `==`, the `=` branch can be accepted first, causing the tokenizer to emit two `=` tokens instead of one `==` token.

However, a complete lexer also requires:

- Anchoring matches at the current input position to avoid skipping invalid characters.
- Precedence rules between token types when multiple match.
- Rules for skipping whitespace and comments.
- Error handling when no branch matches.
- Advancing the input position after each token to guarantee progress.

Do not use `find()` haphazardly for a lexer if every character must belong to a token; `find()` can silently skip unmatched segments between two matches.

## 9. Backtracking and Risk of Exponential Time Blowup

A backtracking engine can try many ways of partitioning a string for groups and quantifiers. If a pattern has many overlapping choices, the number of trial paths can grow very fast when an input is long and nearly matches but fails at the end.

Example pattern:

```regex
(a+)+$
```

With a string consisting of many `a` characters followed by another character, a backtracking engine may try numerous ways of splitting the `a` sequence into subgroups before concluding a non-match. This is a form of **catastrophic backtracking** and can lead to ReDoS (*Regular Expression Denial of Service*) on untrusted input.

### 9.1. Reducing Ambiguity in Patterns

Some principles to reduce risk:

- Avoid repeating groups that have overlapping ways to match, such as `(a+)+`, when a simpler equivalent can be written.
- Use character classes that clearly bound data, such as `[^,]*` to read up to a comma instead of `.*`.
- Anchor patterns when validating the entire string so the engine does not have to try every starting position.
- Cap input length and trial counts on untrusted data.
- Use possessive quantifiers or atomic groups only when you can prove backtracking inside that part is unnecessary.
- Test with long near-match strings and strings that fail at the end of the pattern.

### 9.2. Example of Bounding the Match Region

If a record format is `key=value` and values must not contain `;`, the pattern:

```regex
([^=;]+)=([^;]*)
```

expresses boundaries more clearly:

- The first group takes the key, containing neither `=` nor `;`.
- The `=` character separates key and value.
- The second group consumes up to `;` or the end of the input region.

This pattern is less ambiguous than using `.*=.*` for every case. If data has escapes, nested delimiters, or more complex syntax, define an appropriate grammar and parser instead of continuing to expand one large regex.

## 10. Alternation Order Does Not Replace Defining Boundaries

A common mistake is trying to fix every problem by reordering branches or switching greedy to lazy. Yet if the pattern does not clearly describe token boundaries, the engine still has multiple ways to match.

For example, to extract simple CSV fields, `.*?` does not properly handle commas inside quotes or escaped quotes. CSV has quoting and escaping rules; use a battle-tested CSV parser. Similarly, simple regexes are not suitable for parsing arbitrary nested syntax like balanced parentheses or general XML/HTML structures.

Branch order and quantifiers only decide how the engine prioritizes within the grammar you wrote. They do not add structural rules that the grammar fails to describe.

## 11. Testing Matching Choice Behavior

When writing or changing a regex, verify the following test categories:

| Test Group | Example | What to Verify |
|---|---|---|
| Branches with shared prefix | `cat`, `catalog` | Which branch is prioritized and which match is returned |
| First branch fails later | `matches()` with `cat|catalog` on `catalog` | Whether the engine tries the next branch when required |
| Greedy | `BEGIN.*END` | Whether it consumes up to the final terminator |
| Lazy | `BEGIN.*?END` | Whether it stops at the earliest possible terminator |
| Possessive | `a*+a` on `aaa` | Whether the engine refuses to backtrack as expected |
| Capturing groups | `(a|ab)(b?)` | Whether groups hold the exact expected business components |
| Non-match | String missing terminator | Pattern fails cleanly without returning unintended partial results |
| Long input | Long near-match string | Whether execution time spikes abnormally |
| Unicode and special characters | Multilingual data, punctuation | Whether character classes and flags meet requirements |

Direct JUnit test example:

```java
@Test
void alternativesPreferTheLeftBranchForFind() {
    Matcher matcher = Pattern.compile("cat|catalog")
        .matcher("catalog");

    assertTrue(matcher.find());
    assertEquals("cat", matcher.group());
}

@Test
void greedyAndReluctantQuantifiersSelectDifferentRanges() {
    String input = "BEGIN one END two END";

    Matcher greedy = Pattern.compile("BEGIN.*END").matcher(input);
    Matcher reluctant = Pattern.compile("BEGIN.*?END").matcher(input);

    assertTrue(greedy.find());
    assertTrue(reluctant.find());
    assertEquals("BEGIN one END two END", greedy.group());
    assertEquals("BEGIN one END", reluctant.group());
}
```

Tests should focus on observable outcomes: whether it matches, which segment is selected, what values the groups contain, and runtime on boundary inputs. Do not test only one happy-path example string.

## 12. Safely Embedding User Data in Regex

If you need to search for a literal string entered by a user, do not concatenate that string directly into a regex as a syntax fragment. For instance, `.` in regex means match any character; if a user enters `a.b`, the concatenated pattern could unintentionally match `axb`.

In Java, use `Pattern.quote` to turn data into a literal segment:

```java
String userText = "price (net) + tax";
Pattern pattern = Pattern.compile(Pattern.quote(userText));

boolean found = pattern.matcher(document).find();
```

`Pattern.quote` ensures special characters in the input are treated as ordinary characters. If you need to allow a subset of regex syntax chosen by the user, design a grammar or allowlist of permitted features rather than concatenating arbitrary fragments.

## 13. Choosing a Strategy by Requirement

| Requirement | Approach |
|---|---|
| Prioritize a specific token among branches | Place the prioritized branch first and test with `find()`/`lookingAt()` |
| Want the longest token at the same position in Java | Place longer/specific branches first or build an explicit longest-match strategy |
| Want to consume up to the first delimiter | Use a lazy quantifier or, better, a character class excluding the delimiter |
| Want to consume up to the last delimiter | Greedy may work, but clearly bound the input region |
| Want to forbid the engine from giving back matched text | Use a possessive quantifier or atomic group if semantically right |
| Want to validate the entire input | Use `matches()` or anchor the whole pattern appropriately |
| Want to find substrings in text | Use `find()` and clearly define boundaries |
| Want to extract nested structures or complex formats | Use a dedicated parser instead of expanding regex uncontrollably |
| Want to use input as literal text | Use `Pattern.quote` |

## 14. Pattern Design Checklist

1. Does the application need to validate the whole string, match from the start, or find a substring?
2. Can the data source match multiple branches at the same position?
3. Does the engine use leftmost-first or leftmost-longest?
4. Does the order of branches reflect the intended token priority?
5. Should quantifiers be greedy, reluctant, or possessive given the meaning of the segment to extract?
6. Does the pattern need backtracking to complete the remainder?
7. Do capturing groups return the exact data fields the application requires?
8. Can character classes and boundaries restrict the match instead of `.*`?
9. Do long or near-match inputs cause excessive backtracking?
10. Is user data quoted when literal matching is required?
11. Have shared-prefix branches, non-matching strings, groups, Unicode, and performance been tested?

Alternation order and greediness are not mere syntactic details. They dictate which match the engine prioritizes, whether it backtracks, and what data is returned to the application. By understanding the engine's contract, ordering branches deliberately, choosing the right quantifiers, and testing ambiguous cases, we can build matching patterns that are predictable, safe, and aligned with declarative goals.
