# Locale Effects on Sorting and Matching

A script runs cleanly on a developer laptop yet fails tests in CI because the file list prints in a different order. A `grep '[a-z]'` command unexpectedly matches characters outside the ASCII alphabet. A script counting unique values produces different totals when switching the system language. Or in PowerShell, strings with different diacritics and letter cases sort according to cultural rules instead of character code order.

These behaviors typically involve **locale**—the set of language/regional rules used by processes and libraries when handling text. Locale can affect **collation order**, **character classification**, **case conversion**, **number/date formatting**, and diagnostic messages. Therefore, the exact same set of bytes or Unicode strings can yield different outcomes depending on environment, software, libraries, and installed Unicode data.

This lesson, **“Locale Effects on Sorting and Matching”**, belongs to the **Localization and Encoding** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module aims to master shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes across Bash, PowerShell, and Windows for **safe, verifiable** automation. Here we focus on identifying **which comparison rules are being applied**, rather than guessing string order by natural-language intuition.

> **Core principle:** When writing scripts for machine-consumed output, choose the comparison contract explicitly: **byte order**, **Unicode code unit/point order**, or **specific language/cultural rules**. `LC_ALL=C` is useful for text pipelines needing stable POSIX behavior; it does **not** mean “proper Vietnamese sorting”. If natural-language comparison is required, use an appropriate locale/collator, verify Unicode data, and accept that library versions can alter results.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **byte sequence**, **Unicode code point**, **grapheme**, **letter case**, and **collation order**.
- Explain how `LC_COLLATE` affects sorting, string comparison, and range expressions in locale-aware tools.
- Explain how `LC_CTYPE` affects character classification, multibyte encoding, and case conversion.
- Distinguish `LANG`, `LC_ALL`, and `LC_*` variables, and understand precedence rules.
- Inspect available locales using `locale`, `locale -a`, and check encoding capabilities on the system.
- Construct tests that **change locale only for a child process**, without altering machine-wide language settings.
- Use `LC_ALL=C sort` when reproducible byte ordering under an ASCII/UTF-8 contract is needed.
- Recognize differences among plain `sort`, `sort -n`, `sort -V`, `sort -f`, `sort -u`, and `sort -s`.
- Understand why `[a-z]` and `[[:lower:]]` are not strictly equivalent across every locale.
- Identify locale effects on `grep -i`, `awk`, `sed`, `tr`, Bash `[[ ... =~ ... ]]`, and glob patterns.
- Recognize Unicode **normalization**: two visually identical strings do not necessarily share the same code points or bytes.
- Distinguish requirements for **case-insensitive search**, **accent-insensitive search**, **exact Unicode comparison**, and **cultural dictionary order**.
- Perform culture-aware and ordinal comparisons in PowerShell/.NET when needed.
- Understand differences introduced by Windows, WSL, macOS, GNU/Linux, and ICU/libc versions.
- Design CI/automation pipelines that do not depend accidentally on the host runner's locale.
- Troubleshoot sorting, grouping, deduplication, or filename filtering bugs through controlled tests.
- Complete practical exercises with answers and a verification checklist.

## 2. Locale Is Not a Single “Alphabet”

A locale encompasses multiple rule categories. The two most directly relevant here are:

| Category | Primary role | Example questions |
| --- | --- | --- |
| `LC_COLLATE` | String comparison/sorting order and collating sequence rules | Where do `a` and `A` sort? Does `á` sort near `a`? |
| `LC_CTYPE` | Character classification, character encoding, and library case rules | Is `é` in `[:alpha:]`? How does case matching work? |
| `LC_NUMERIC` | Decimal separator and digit grouping per environment | Does `1,5` mean numeric 1.5 or text? |
| `LC_TIME` | Dates/times/months per locale | Which language are month names printed in? |
| `LC_MESSAGES` | Messages from translation-capable tools | Which language are `sort`/`grep` errors printed in? |
| `LC_MONETARY` | Currency formatting | Currency symbol/layout |
| `LC_ALL` | Blanket override across `LC_*` categories when set | Running a single command under the `C` locale |
| `LANG` | Fallback value for categories not explicitly set | What default locale should the process use? |

Other categories may exist depending on POSIX/libc/OS. Not every program honors every category, and some runtimes use separate globalization systems such as .NET/ICU.

## 3. Unicode, Encoding, and Collation Are Three Distinct Layers

~~~mermaid
flowchart LR
    A["Byte stream in file"] --> B["Decode via character encoding"]
    B --> C["Unicode characters / code points"]
    C --> D["Intentional normalization"]
    D --> E{"Comparison strategy"}
    E --> F["Ordinal / binary"]
    E --> G["Culture-aware collation"]
    F --> H["Sort / Match / Group"]
    G --> H
~~~

Consider two names a user sees:

~~~text
café
café
~~~

They can be represented in two ways:

- `café` with `é` as one precomposed code point (e.g., U+00E9).
- `cafe` plus combining acute accent U+0301 right after `e`.

Two strings can **look identical** yet have different code point sequences and UTF-8 bytes. A **byte comparison** treats them as different; a cultural collation may treat them as equivalent at some level; explicit normalization can unify their representation when appropriate.

### Do not conflate these

- **UTF-8 encoding** defines how Unicode is encoded into bytes; it does not define Vietnamese dictionary order.
- **NFC/NFD normalization** defines canonical Unicode representation; it does not mean “strip accents”.
- **Collation** defines ordering/equivalence under chosen comparison rules.
- **Case folding** defines letter-case handling; it does not strip accents or equate unrelated forms.

These layers can be combined, yet **none replaces another**.

## 4. Precedence Order of `LC_ALL`, `LC_*`, and `LANG`

For many POSIX applications honoring locale environment variables, category resolution is modeled as:

1. If `LC_ALL` is set to a non-empty value, it **overrides all categories**.
2. Without an active `LC_ALL`, specific categories like `LC_COLLATE` or `LC_CTYPE` apply if non-empty.
3. If the specific category is unset/empty, `LANG` serves as fallback.
4. If none are specified, system defaults generally relate to the `C`/`POSIX` locale.

Example:

~~~bash
LANG=en_US.UTF-8 LC_COLLATE=C sort
~~~

Here `LC_COLLATE=C` instructs `sort` to use C collation rules even though other categories may inherit from `LANG`.

However:

~~~bash
LC_ALL=vi_VN.UTF-8 LC_COLLATE=C sort
~~~

if `vi_VN.UTF-8` exists and is valid, **`LC_ALL` outranks `LC_COLLATE`**, so `LC_COLLATE=C` does not take effect as intended.

### Special note: `LANGUAGE`

In some GNU gettext environments, `LANGUAGE` influences **message translation** selection with its own logic; it is **not a variable for setting collation**. Never set `LANGUAGE=vi` expecting `sort` to sort Vietnamese names.

## 5. Inspecting Actual Locale

On Linux/macOS/Unix-like systems, start with:

~~~bash
locale
~~~

Output typically lists categories and resolved values, for example:

~~~text
LANG=en_US.UTF-8
LC_CTYPE="en_US.UTF-8"
LC_COLLATE="en_US.UTF-8"
LC_NUMERIC="en_US.UTF-8"
LC_ALL=
~~~

This is **illustrative only**, not guaranteed output on your machine.

### Listing installed locales

~~~bash
locale -a
~~~

You may see names such as:

~~~text
C
POSIX
C.utf8
en_US.utf8
vi_VN.utf8
~~~

**Not every host has these locales.** Names may vary in capitalization, hyphens, or `UTF-8`/`utf8` spelling; minimal containers may have only `C`/`POSIX`.

### Inspecting raw environment variables separately

~~~bash
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_COLLATE=%s\n' "${LC_COLLATE-<unset>}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-<unset>}"
~~~

Note that `locale` displays **effective** locales per that utility, whereas `printf` above prints **shell variable values**. Having both views helps reveal what `LC_ALL` overrides.

## 6. Active Character Encoding

On systems with a compatible `locale` utility:

~~~bash
locale charmap
~~~

This prints the active character encoding name, such as `UTF-8` or `ANSI_X3.4-1968`.

### Why does this matter?

A process using the `C` locale may operate on bytes/ASCII, while a process under a suitable UTF-8 locale recognizes multibyte sequences as single characters.

For example, in Bash, string length expansion on an accented string can be affected by `LC_CTYPE`:

~~~bash
value='é'
printf 'length in current shell=%s\n' "${#value}"
~~~

Changing the locale of a **child process** does not alter `LC_CTYPE` of the parent shell expanding `${#value}`. To compare, run the same check inside two Bash processes started with different environments.

**Do not use `LC_ALL=C` for every Unicode scenario** if you need natural character classification. Choose an installed UTF-8 locale, or use Unicode-aware APIs with properly encoded data.

## 7. Temporarily Scoping Locale to One Command

The clearest way to run a scoped experiment:

~~~bash
printf '%s\n' 'a' 'A' 'b' 'B' | LC_ALL=C sort
~~~

`LC_ALL=C` precedes the **`sort` command** and affects only that command's environment under normal shell rules. It writes no User/Machine config files and changes no host-wide locale.

Compare with exporting into the shell environment:

~~~bash
export LC_ALL=C
sort
~~~

This affects **many subsequent commands** in the same shell and child processes. In an interactive terminal, avoid persistent changes when you only need one test.

### Do not put the variable on the wrong side of a pipe

This fails to set locale for `sort`:

~~~bash
LC_ALL=C printf '%s\n' 'a' 'A' | sort
~~~

The assignment applies to `printf`, while `sort` may run under another locale.

Right:

~~~bash
printf '%s\n' 'a' 'A' | LC_ALL=C sort
~~~

**Rule:** Identify **which process** performs the comparison. Set the locale on that process, or deliberately across the entire pipeline.

## 8. `C` and `POSIX` Locales: A Reproducible Baseline

`C` and `POSIX` are baseline locales defined by POSIX. In Unix-like tools such as `sort`, `LC_ALL=C` typically yields byte-based comparison under C locale rules, useful for ASCII or UTF-8 text files when **byte order** is required.

Example:

~~~bash
printf '%s\n' 'b' 'A' 'a' 'B' | LC_ALL=C sort
~~~

On systems using standard ASCII/UTF-8 bytes, expected output is typically:

~~~text
A
B
a
b
~~~

### Why isn't this Vietnamese dictionary order?

The C locale does not group `A` and `a` together as human languages do. Ordering relies on byte representation, and UTF-8 encodes accented letters as multi-byte sequences.

**Use `LC_ALL=C` when the contract calls for byte order**, such as generating reproducible manifests of ASCII/UTF-8 filenames. Do not use it as Vietnamese UI sorting.

### `C.UTF-8` is not identical to `C`

Some systems provide `C.UTF-8` or `C.utf8`. It generally enables UTF-8 in `LC_CTYPE`, while specific collation depends on implementation. Do not assume POSIX guarantees `C.UTF-8` on every host, or that it is **identical to `LC_ALL=C`** across all character operations.

## 9. Vietnamese, English, and Cultural Ordering

A locale like `vi_VN.UTF-8`, when supported, can apply Vietnamese sorting rules; `en_US.UTF-8` can apply English rules. Actual output still depends on:

- libc/ICU collation data.
- OS/runtime version.
- Handling of case, accents, digraphs, and punctuation.
- Unicode normalization form of the input data.
- Whether the tool actually invokes locale-aware comparisons.
- Values of `LC_ALL`/`LC_COLLATE` at runtime.

### Testing with an installed locale

~~~bash
printf '%s\n' 'Anh' 'anh' 'Ánh' 'ánh' 'an' |
  LC_ALL=vi_VN.UTF-8 sort
~~~

This illustrative command **works only if that locale is installed**. If warnings report a missing locale or the tool falls back, that output does not prove “Vietnamese sorts like C”.

### Key takeaway

Never write unit tests asserting a detailed cross-character ordering under `vi_VN.UTF-8` without **pinning platform and collation libraries**. For business logic requiring deterministic order across machines, define the comparator strategy alongside the Unicode data version.

## 10. Comparing Identical Input Across Multiple Locales

A valid experiment should:

1. Use the exact same input.
2. Change only the **`sort` command's** locale.
3. Record whether the locale is actually supported.
4. Observe the output.
5. Avoid editing system-wide locale settings just to “make tests pass”.

Example:

~~~bash
printf '%s\n' 'z' 'Z' 'a' 'A' 'á' 'à' |
    LC_ALL=C sort
~~~

On a machine **that has** the desired UTF-8 locale installed:

~~~bash
printf '%s\n' 'z' 'Z' 'a' 'A' 'á' 'à' |
    LC_ALL=en_US.UTF-8 sort
~~~

There is no guarantee the two outputs differ on every dataset or implementation; the objective is measuring the **environment-produced order** rather than guessing output.

### Suggested observation log

| Property | What to record |
| --- | --- |
| Input | Exact bytes / Unicode strings |
| Process | Which `sort`/`grep` implementation |
| Locale | `LC_ALL`, `LC_COLLATE`, `LC_CTYPE` |
| Encoding | UTF-8 or other |
| Version | Tool, libc/ICU/OS when reproducibility matters |
| Output | Actual order / equivalence |
| Exit status | Succeeded or locale/permission error |

## 11. Does `sort` Use Collation or Byte Sort?

Unix-like `sort` typically uses `LC_COLLATE` when comparing text lines. To request byte-based comparison under the C locale:

~~~bash
printf '%s\n' 'B' 'a' 'A' 'b' | LC_ALL=C sort
~~~

To test another installed locale, swap `LC_ALL` for the `sort` process.

### Distinction table

| Need | Approach |
| --- | --- |
| Deterministic byte order on UTF-8 files | `LC_ALL=C sort` with controlled input/encoding |
| Natural language dictionary order | Appropriate locale/collator, pinned version if needed |
| Numeric value sort | `sort -n` or typed numeric parser |
| Version sort | `sort -V` on supporting implementations |
| Sorting true CSV fields | CSV parser, not arbitrary whitespace splitting |
| Preserving relative order of equal keys | `sort -s` where supported, with a defined comparator |

**`sort` alone does not imply byte order.** Default `sort` makes no cross-machine guarantees across hosts with different installed locales.

## 12. Ordering and Equivalence in String Comparisons

A comparator can indicate:

- String A comes before B.
- String A comes after B.
- String A and B are considered equivalent **at the comparison level used**.

In some collations, two byte-distinct strings can compare equal at a primary comparison level; a tool may apply a **tie-breaker** to produce a final order.

### Why can `sort -u` be surprising?

`sort -u` eliminates records deemed duplicates under **implementation rules, key options, and collation**. Therefore, it should not serve as a “precise enterprise Unicode deduplicator” until you explicitly decide:

- Compare raw bytes or normalized strings?
- Case-sensitive or case-insensitive?
- Accent-sensitive or accent-insensitive?
- Compare the whole line or only one key?
- When records are equivalent, which one is kept?

~~~bash
printf '%s\n' 'a' 'A' 'á' 'a' |
    LC_ALL=C sort -u
~~~

In `C`, `a` and `A` are distinct; the two byte-identical `a` lines deduplicate under the default full-line key.

### Do not assume `uniq` shares every rule with `sort -u`

`uniq` primarily inspects **adjacent identical lines** under its own logic; many implementations differ from `sort` in comparison rules and flags. For strictly specified deduplication, define the comparator and key explicitly and test on your target implementation rather than assuming `sort -u` and `sort | uniq` are universally identical.

## 13. `sort -s` (Stable) Is Not Locale-Independent

Example:

~~~bash
printf '%s\n' 'teamA 2' 'teamB 2' 'teamC 1' |
    LC_ALL=C sort -s -k2,2
~~~

`-s` (stable) in common implementations preserves relative input order **when sort keys compare equal**, instead of falling back to full-line comparison as a final tie-breaker.

However:

- If you **change locale**, key equality relationships may change.
- If input arrives in nondeterministic order, stable sort **preserves that nondeterminism** across tied keys.
- If `-k` selects the wrong field (due to spaces/quotes/CSV), stable sort does not fix data semantics.
- If byte-identical output across runs is required, use a deterministic tie-breaker and strict input schema.

### An example with collation keys

~~~bash
printf '%s\n' 'A 1' 'a 2' |
    LC_ALL=C sort -s -k1,1
~~~

Results in `C` differ from cultural locales where case-insensitive comparison rules equate keys at primary level. Do not hardcode Unicode expectations without pinning the implementation.

## 14. `sort -f` and Case-Insensitive Collation

Many `sort` versions support `-f` or `--ignore-case` to **fold upper and lower case** during comparison:

~~~bash
printf '%s\n' 'alpha' 'ALPHA' 'Beta' 'beta' |
    LC_ALL=C sort -f
~~~

When combined with a UTF-8 locale, the case-folded character set and comparison rules may differ.

### Do not confuse ignore-case with ignore-accent

- `A` and `a` differ in **case**.
- `a` and `á` differ in **diacritic/accent**.
- Precomposed `á` and `a` + combining mark differ in **Unicode representation**.

Enabling case-insensitive sorting does not strip accents, and stripping accents does not mean Unicode normalization.

### Account for tie-breaking

Under a case-insensitive comparator, two byte-distinct strings can compare equal. `sort` may still apply an implementation-defined tie-breaker; if order among tied lines matters, define a secondary sort key or use stable sort with controlled input order.

## 15. `sort -d`, `sort -b`, and Which Characters Are Examined

Some sort flags alter **which characters participate in comparison**, beyond locale alone:

~~~bash
printf '%s\n' 'a-1' 'a 2' 'a_3' |
    LC_ALL=C sort -d
~~~

`-d` enables dictionary order in supporting implementations, generally considering only letters, digits, and blanks per locale rules.

~~~bash
printf '%s\n' ' a' 'a' '  a' |
    LC_ALL=C sort -b
~~~

`-b` ignores leading blanks when extracting keys or comparing under the active `sort` semantics.

### Why must locale and options be read together?

Two commands:

~~~bash
sort
sort -d
~~~

can sort differently **even under the identical locale** because different characters participate in comparison. Similarly, `-f` changes how case is evaluated.

If a report requires verifiable ordering, document **locale + flags + keys + input encoding**, not merely “sorted”.

## 16. `LC_CTYPE` and Regex Character Classes

`LC_CTYPE` relates to:

- Which characters count as letters, lowercase/uppercase, digits, or whitespace.
- Multibyte character boundaries under the locale.
- Certain case conversion and case-insensitive matching behaviors.

In POSIX regexes, classes like `[[:alpha:]]` or `[[:lower:]]` depend on the engine's active locale rules.

### Read-only example

~~~bash
printf '%s\n' 'abc' 'ABC' 'ábc' '123' |
    LC_ALL=C grep -E '^[[:alpha:]]+$'
~~~

In the `C` locale on typical ASCII/UTF-8 systems, `[:alpha:]` normally matches ASCII letters and does not classify `á` as alphabetic.

With a UTF-8 locale supporting Unicode classification:

~~~bash
printf '%s\n' 'abc' 'ABC' 'ábc' '123' |
    LC_ALL=vi_VN.UTF-8 grep -E '^[[:alpha:]]+$'
~~~

This second command is a test **only when that locale is installed**. Do not assume all `grep` implementations share identical Unicode classification across versions.

## 17. `[a-z]` Is Not a Portable Synonym for “All Lowercase Letters”

A regex:

~~~bash
grep -E '^[a-z]+$'
~~~

looks like “only letters a..z”. However, the **range expression** `[a-z]` can be influenced by collation, regex engines, and locale in some environments. It is not a universal specification for “all lowercase Unicode letters”.

### Three distinct requirements

| Requirement | Accurate specification |
| --- | --- |
| Only ASCII letters `a` through `z` | Explicit ASCII check or `LC_ALL=C` in a compatible tool |
| All lowercase letters in a locale | `[[:lower:]]` with chosen locale and pinned implementation |
| All Unicode lowercase letters per standard | Unicode-aware regex/library with pinned Unicode version |

Example checking ASCII with a controlled POSIX tool:

~~~bash
printf '%s\n' 'abc' 'ábc' 'ABC' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

If data includes Unicode, `LC_ALL=C` establishes **ASCII/byte** meaning for the check—it does not mean the program supports international Unicode letters in names.

## 18. POSIX Character Classes Are Clearer, Yet Still Depend on Locale

Common character classes:

| POSIX class | Idea |
| --- | --- |
| `[[:alpha:]]` | Alphabetic characters per classification |
| `[[:lower:]]` | Lowercase letters |
| `[[:upper:]]` | Uppercase letters |
| `[[:digit:]]` | Digit characters per implementation |
| `[[:alnum:]]` | Alphanumeric |
| `[[:space:]]` | Whitespace |
| `[[:blank:]]` | Horizontal blanks per rules |
| `[[:punct:]]` | Punctuation |
| `[[:print:]]` | Printable |
| `[[:cntrl:]]` | Control characters |

Example:

~~~bash
printf '%s\n' 'hello' 'HELLO' 'xin chào' '123' |
    LC_ALL=C grep -E '^[[:lower:]]+$'
~~~

In a typical C locale, `hello` matches, while strings with spaces and non-ASCII UTF-8 bytes do not fully match.

### Watch the double brackets

`[[:lower:]]` has **two pairs of square brackets** because it is a POSIX character class inside a bracket expression.

~~~text
Right:  [[:lower:]]
Wrong:  [:lower:]
~~~

Without outer brackets, `[:lower:]` may simply match the literal characters `:`, `l`, `o`, ... depending on the regex engine, rather than a character class.

## 19. `grep -i` and Locale Effects on Case-Insensitive Matching

~~~bash
printf '%s\n' 'alpha' 'ALPHA' 'AlPhA' |
    LC_ALL=C grep -i '^alpha$'
~~~

In standard ASCII contexts, `-i` matches upper/lowercase variants.

For non-ASCII scripts, especially characters with complex case mappings, `grep -i` behavior depends on:

- `LC_CTYPE`/locale effects.
- Regex engine and case-conversion library.
- Input data encoding.
- Unicode data version.
- Language-specific rules (e.g., Turkish dotted/dotless I).

### Do not assume ignore-case equals ignore-accent

~~~bash
printf '%s\n' 'cafe' 'café' 'CAFE' |
    LC_ALL=C grep -i '^cafe$'
~~~

When matching only ASCII `cafe` case-insensitively, this test works. However, `café` usually **does not** match `cafe` because of the acute accent.

If accent-insensitive search is required, define an explicit **accent-insensitive comparison/search** using an appropriate library rather than merely adding `-i`.

## 20. Regex Anchors and Unicode Do Not Solve Every Identifier Problem

A rule like:

~~~bash
grep -E '^[[:alpha:]][[:alnum:]_]*$'
~~~

can help filter variable/identifier names **under a specific locale/tool**. However, it does not guarantee a string is valid as a:

- Linux pathname.
- Windows filename.
- Bash variable name.
- PowerShell parameter.
- URL slug.
- Application username.
- Programming-language Unicode identifier.

**Validation must match the target domain.** A name containing Unicode letters accepted by `LC_CTYPE` is not automatically valid as a shell variable; POSIX shell variable names follow strict syntax rules.

### When an ASCII-only slug is needed

Use an explicitly defined character set with `LC_ALL=C` for the POSIX checking utility:

~~~bash
printf '%s\n' 'user_01' 'người_dùng' 'TEAM_02' |
    LC_ALL=C grep -E '^[A-Za-z_][A-Za-z_0-9]*$'
~~~

This illustrates an **ASCII identifier policy**, not a comprehensive security validator for every resource type.

## 21. Bash `[[ ... =~ ... ]]` and Locale

Bash has its own regex matching operator:

~~~bash
name='alpha_01'

if [[ $name =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf 'matches\n'
fi
~~~

Bash and its regex engine apply locale/character classification per implementation. Thus expressions containing POSIX classes can vary with `LC_CTYPE`.

### Observing inside an isolated Bash process

~~~bash
LC_ALL=C bash -c '
  value="alpha_01"
  if [[ $value =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf "match\n"
  else
    printf "no match\n"
  fi
'
~~~

Shell quoting rules also matter: quoting the entire regex on the right-hand side of `=~` changes the special meaning of regex metacharacters in modern Bash versions. Do not copy `grep -E` syntax into Bash `[[ ... =~ ... ]]` assuming identical quoting and capture group behavior.

### `BASH_REMATCH`

When using regex capture groups in Bash:

~~~bash
value='user_42'
if [[ $value =~ ^([A-Za-z_]+)_([0-9]+)$ ]]; then
    printf 'prefix=%s number=%s\n' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}"
fi
~~~

`BASH_REMATCH` holds matched capture groups per Bash rules. With untrusted input, never treat a regex match alone as proof that a path or command is safe.

## 22. Bash Glob Patterns and `LC_COLLATE`

Bash uses **pathname expansion (glob)** for patterns like:

~~~bash
printf '%s\n' [a-z]*
~~~

In certain Bash versions and configurations, **range expressions** like `[a-z]` can be influenced by collation. Moreover, the order of expanded filenames is also affected by locale/implementation; **never assume glob output order is deterministic byte order across hosts**.

### A tricky scenario

A CI job intends to process only files starting with lowercase ASCII letters:

~~~bash
for path in [a-z]*; do
    printf '%s\n' "$path"
done
~~~

Under another locale, the matched set of filenames can differ due to range semantics. Furthermore, if **no filename matches**, Bash by default keeps the literal pattern; the loop receives the string `[a-z]*` rather than a real path.

### Cleaner design

If this is an ASCII-only policy in a specific Bash environment:

~~~bash
LC_ALL=C bash -c '
  shopt -s nullglob
  for path in [a-z]*; do
    printf "%s\n" "$path"
  done
'
~~~

`nullglob` prevents iterating over the literal pattern when nothing matches. This pattern still needs checks for **working directory, symlinks, file types, and glob ordering** depending on business logic.

### Another pitfall: child locale does not change parent globbing

This fails if pathname globbing is expanded by the current shell:

~~~bash
LC_ALL=C printf '%s\n' [a-z]*
~~~

Bash **can expand `[a-z]*` before `printf` runs**. Setting `LC_ALL=C` on `printf` does not change glob expansion performed by the parsing shell. To control expansion via locale, launch a **separate Bash process** under the target locale, or set a valid locale on that shell and restore it afterward.

## 23. `globasciiranges`: A Version-Dependent Bash Option

In modern Bash versions, `globasciiranges` causes range patterns in pathname globbing/pattern matching to use traditional ASCII ordering for endpoints rather than locale collation.

Check first:

~~~bash
shopt globasciiranges
~~~

When supported:

~~~bash
shopt -s globasciiranges
~~~

### Do not overgeneralize

- This is a **Bash shell option**, not the `LC_COLLATE` environment variable.
- It does not force `grep`, `sort`, or other libraries to use ASCII ranges.
- It may not exist on older Bash versions; e.g., legacy macOS system Bash differs from newly installed Bash.
- You still must consider `nocaseglob`/`nocasematch`, `LC_CTYPE`, unmatched globs, and working directory.
- If a tool needs an exact filename set, validate each string with an explicit predicate or filesystem API.

Do not edit global user startup profiles merely to enable this option for one experiment.

## 24. Bash `case` and `nocasematch`

Bash provides pattern matching syntax:

~~~bash
value='File.TXT'

case $value in
  *.txt) printf 'lowercase extension\n' ;;
  *.TXT) printf 'uppercase extension\n' ;;
  *)     printf 'other\n' ;;
esac
~~~

Shell pattern matching differs from `grep` regexes and `sort` string comparisons, though all can be influenced by locale in their own ways.

### Enabling case-insensitive matching intentionally

Bash offers `nocasematch` for `case` and certain conditional string-pattern matches:

~~~bash
shopt -s nocasematch

value='File.TXT'
case $value in
  *.txt) printf 'match\n' ;;
esac

shopt -u nocasematch
~~~

If a script contains other case-sensitive logic, **narrow the scope where `nocasematch` is enabled** so unrelated matches are unaffected.

### Ignore-case is not normalization

Do not assume `*.txt` under `nocasematch` handles all Unicode case transformations or strips accents like a natural-language search engine. For international filenames, design and test rules per OS/filesystem.

## 25. `tr`, `awk`, and `sed` Lack Uniform Unicode Behavior

Common CLI text-transformation tools:

~~~bash
printf '%s\n' 'abc ABC' | LC_ALL=C tr '[:lower:]' '[:upper:]'
~~~

~~~bash
printf '%s\n' 'Alpha' 'beta' |
    LC_ALL=C awk '/^[[:upper:]]/ { print }'
~~~

~~~bash
printf '%s\n' 'Alpha' 'beta' |
    LC_ALL=C sed -n '/^[[:upper:]]/p'
~~~

In ASCII examples, they illustrate character classification and case conversion under the C locale.

### Why not treat them as a universal Unicode library?

- Different `tr` implementations vary in multibyte/Unicode conversion support.
- `awk` has multiple implementations (`mawk`, `gawk`, BSD `awk`, etc.) with differing regex and case-conversion details.
- `sed` varies in regex engines, encoding/locale handling, and flags across platforms.
- `grep` and Bash `[[ =~ ]]` do not necessarily handle every Unicode edge case identically.
- Changing `LC_CTYPE` alters how many bytes/characters participate in matching.

**When exact Unicode case folding and normalization are required**, use a library with explicit Unicode version/data (such as a Unicode-capable language runtime), rather than building a universal `tr` command for all languages.

## 26. Collation Is Not Unicode Normalization

Two strings can represent the exact same **grapheme** with different bytes:

~~~text
NFC:   café         (precomposed é)
NFD:   cafe◌́       (e + combining acute)
~~~

On one filesystem, strings can coexist as distinct byte sequences; on another, normalization or case-insensitivity rules may apply. A runtime's collator may define canonical equivalence rules, yet tools and versions cannot be assumed to behave identically.

### Read-only observation test

Create both strings directly in a Unicode-capable application, print their **character codes** or hex bytes, and compare against how identically they render in the font.

On some shells, use `od` to inspect the byte stream:

~~~bash
printf 'café\n' | od -An -tx1
~~~

Output depends on the encoding of the command/script/terminal itself. Do not assume `od` parses Unicode; it only displays **bytes**.

### When to normalize?

- Before exact identifier comparison if the system defines canonical equivalence.
- When validating Unicode input against a chosen standard.
- When storing/searching data where the contract specifies a normalization form.

Do not blindly normalize every filename before opening a path: **filesystem path strings and actual file identity** should be handled through proper APIs/path policies rather than mutating characters and opening the wrong file.

## 27. Accent-Insensitive Matching Is a Separate Requirement

Users may want searching `cafe` to match `café`. That is **accent-insensitive matching** under linguistic rules, distinct from ignore-case.

Distinguish four contracts:

| Contract | Intended equivalence example |
| --- | --- |
| Exact byte equality | Only identical byte sequences |
| Unicode canonical equality | NFC and NFD forms equivalent after normalization |
| Case-insensitive equality | `ABC` and `abc` under chosen case mapping |
| Accent-insensitive search | `cafe` and `café` under appropriate diacritic rules |

### Why not strip all combining marks indiscriminately?

In many languages, diacritics distinguish words and meanings. Stripping accents from all strings:

- Can introduce collisions between distinct names.
- Can alter word meaning.
- Can corrupt literal filenames and identifiers.
- Fails to handle precomposed/non-Latin letters cleanly if only certain code points are stripped.
- Can break authorization or data lookups if converted keys replace original keys.

**Good design:** preserve original source data; generate a clearly defined secondary search key if accent-insensitive search is genuinely needed.

## 28. Case Folding and Language-Specific Edge Cases

Not every uppercase–lowercase pair follows ASCII's one-to-one mapping rule.

Frequently discussed examples:

- Dotted/dotless `I` and `i` in Turkish.
- German `ß` and its uppercase/casefold mappings.
- Context-dependent Sigma in Greek.
- Characters with combining marks and context-sensitive case mappings.

### Consequences for automation

Never treat:

~~~text
lowercase(value1) == lowercase(value2)
~~~

as a complete definition for **all** Unicode case-insensitive equality. Lowercasing/case folding varies by API and Unicode version, including one-to-many mappings and cultural rules.

### Pick strategies by purpose

- For **opaque identifiers**, consider ordinal/exact comparison on a specified representation.
- For **usernames/emails/domains**, follow domain-specific standards rather than inventing mappings.
- For **user search**, culture-aware search with accent/case options may fit.
- For **display sorting**, use a collator matching the chosen language.
- For **hashing/dedup**, define canonical keys and collision policies upfront.

## 29. Numeric Comparison Is a Different Problem from String Comparison

Consider a list:

~~~text
2
10
100
3
~~~

When sorted as strings:

~~~bash
printf '%s\n' 2 10 100 3 | LC_ALL=C sort
~~~

you get lexical order:

~~~text
10
100
2
3
~~~

To sort by numeric value:

~~~bash
printf '%s\n' 2 10 100 3 | LC_ALL=C sort -n
~~~

standard numeric order yields:

~~~text
2
3
10
100
~~~

### How does `LC_NUMERIC` relate?

On `sort` implementations supporting locale number syntax, `LC_NUMERIC` can affect decimal separators and grouping when parsing numeric keys. Still, flags and implementations have their own quirks.

If input follows a fixed business format—such as dot-decimal JSON numbers—**parse using a schema-aware numeric parser** or tightly control locale, instead of letting `sort -n` depend on user locale.

### Do not treat `sort -n` as a universal parser for every number format

Scientific notation, negatives, NaN, thousands separators, or huge integers may need dedicated handling. GNU `sort` has flags like `-g` (general numeric), though details and portability vary. In typed applications, parse into numbers and compare numerically.

## 30. `sort -V` for Versions Differs from Standard Collation

In GNU Coreutils, `sort -V`/`--version-sort` sorts strings using **version-like rules**:

~~~bash
printf '%s\n' 'v1' 'v10' 'v2' |
    LC_ALL=C sort -V
~~~

On supporting implementations, the result usually matches expectations:

~~~text
v1
v2
v10
~~~

### Why not use `sort -V` for every versioning scheme?

- Not every Unix-like system ships GNU `sort -V`.
- Version strings include pre-releases, build metadata, epochs, and ecosystem-specific rules.
- SemVer does not match every tool's version sort.
- Locale may still affect certain comparison aspects of the utility.
- Tags like `1.0.0-rc.1` require a semantic comparator when release ordering matters.

**When deployment or package-dependency logic relies on version order**, use a comparator built for that package/version standard rather than natural-language collation.

## 31. Grouping, Counting, and Deduplicating Must Share the Same “Equality”

Suppose the input is:

~~~text
Mai
mai
Mãi
Mãi
Mãi
~~~

The last line may differ in Unicode normalization from the line above despite looking nearly identical.

If you run:

~~~bash
printf '%s\n' 'Mai' 'mai' 'Mãi' 'Mãi' |
    LC_ALL=C sort | uniq -c
~~~

you are counting under **one specific string/line equality mechanism**. Do not infer “case-insensitive accent-insensitive Vietnamese group counts” from it.

### Four decisions before deduplicating

1. **Valid encoding:** is input confirmed valid UTF-8?
2. **Normalization:** NFC, NFD, or unnormalized?
3. **Equality:** raw bytes, code points, invariant casefold, or culture-aware?
4. **Retained representation:** if two keys equate, which record and ordering survive?

If two applications apply different comparators, one may consider two keys “duplicates” while the other treats them as “distinct”, causing database import or lookup bugs. This is a **data contract** issue, not just screen ordering.

## 32. Locale Cannot Fix Wrong Input Encoding

A file mis-decoded from UTF-8 (mojibake) can look like:

~~~text
Nguyá»…n
~~~

Switching `LC_COLLATE` from `C` to `vi_VN` will not turn mis-decoded bytes back into accurate text. Inspect:

1. Actual bytes on disk or in the stream.
2. Encoding used by the producer.
3. Encoding chosen by the consumer to decode.
4. Presence of a BOM and how the program handles it.
5. Any encoding conversions across terminal/native bridges.
6. Only after proper decoding, evaluate collation and matching.

### Byte inspection example

~~~bash
printf '%s\n' 'Việt' | od -An -tx1
~~~

`od` only shows input bytes; if the source was already corrupted by mojibake beforehand, you see bytes of the **corrupted string**. Separate **decoding** bugs from **collation** bugs.

### Locale is a runtime input, not a data repair tool

A program may use a locale-independent UTF-8 decoder; a POSIX tool may consult `LC_CTYPE`. No `export LANG=vi_VN.UTF-8` command guarantees every program will heal corrupted text or match Vietnamese accurately.

## 33. PowerShell `Sort-Object` Also Has Collation Choices

In PowerShell:

~~~powershell
$names = @('anh', 'Anh', 'ánh', 'Ánh', 'an')

$names | Sort-Object
~~~

PowerShell generally applies **culture/.NET** string comparison rules rather than POSIX C locale byte ordering.

Compare with:

~~~bash
printf '%s\n' 'anh' 'Anh' 'ánh' 'Ánh' 'an' |
    LC_ALL=C sort
~~~

There is no guarantee both commands return the same order, because they run through **different comparators and sometimes different runtimes**.

### `sort` is an alias in PowerShell

In standard PowerShell sessions:

~~~powershell
Get-Alias sort
~~~

`sort` aliases `Sort-Object`; it is **not necessarily `sort.exe`** and is not GNU `sort`.

To verify which tool runs:

~~~powershell
Get-Command sort -All
Get-Command Sort-Object
~~~

On Windows, if you intend to invoke native `sort.exe`, target that executable explicitly; never assume an alias and native executable share options or locale semantics.

## 34. PowerShell `Get-Culture` and `Get-UICulture`

PowerShell exposes:

~~~powershell
Get-Culture
Get-UICulture
~~~

In .NET:

~~~powershell
[System.Globalization.CultureInfo]::CurrentCulture
[System.Globalization.CultureInfo]::CurrentUICulture
~~~

- **CurrentCulture** typically governs number/date formatting, parsing, and culture-sensitive comparisons.
- **CurrentUICulture** typically governs resource localization and UI/diagnostic language.
- The two values can differ within the same process.

### Not the same variable set as POSIX

`LANG`/`LC_COLLATE` belong to POSIX libc utilities. PowerShell/.NET has its own globalization engine; how environment variables and OS locales affect .NET depends on platform, runtime, and version.

On Windows, setting:

~~~powershell
$env:LC_COLLATE = 'C'
~~~

**does not mean** `Sort-Object` uses POSIX byte collation like `LC_ALL=C sort` on Linux. Choose comparators/cultures through PowerShell/.NET APIs.

## 35. `Sort-Object -Culture` and `-CaseSensitive`

In PowerShell versions supporting those parameters, you can specify culture explicitly when sorting:

~~~powershell
$names = @('anh', 'Anh', 'ánh', 'Ánh', 'an')

$names | Sort-Object -Culture 'vi-VN'
$names | Sort-Object -Culture 'en-US'
~~~

The language tags `vi-VN` and `en-US` must be supported by the runtime's globalization layer. **Do not hardcode a specific detailed Unicode order** without checking runtime/data versions.

### Case-sensitive is a separate option

~~~powershell
$names | Sort-Object -Culture 'vi-VN' -CaseSensitive
~~~

Requests case sensitivity within the cmdlet's capabilities. Yet `-CaseSensitive` does not mean `Ordinal` or ASCII byte order.

### Inspecting available parameters in your PowerShell version

~~~powershell
$cmd = Get-Command Sort-Object
$cmd.Parameters.Keys | Sort-Object
~~~

If a parameter does not exist in older environments, avoid using it in portable scripts without compatibility branching. Specifying culture explicitly still does not pin **collation data versions** across OS/.NET releases.

## 36. `Sort-Object -Stable` and `-Unique`

Example:

~~~powershell
$records = @(
    [pscustomobject]@{ Name = 'A'; Group = 2 }
    [pscustomobject]@{ Name = 'B'; Group = 2 }
    [pscustomobject]@{ Name = 'C'; Group = 1 }
)

$records | Sort-Object -Property Group -Stable
~~~

`-Stable` preserves relative order of records with equal sort keys under the active comparator, making output cleaner when input order matters.

### Stability does not fix locale mismatches

If comparators order `a` and `á` differently across two runtimes, `-Stable` will not force them equal. And if input order is nondeterministic (e.g., objects collected from concurrent tasks), output remains nondeterministic.

### `-Unique` uses the cmdlet's comparator

~~~powershell
@('Alpha', 'alpha', 'ALPHA') | Sort-Object -Unique
~~~

Without `-CaseSensitive`, PowerShell often defaults to case-insensitive comparisons in these operations. Hence you **should not expect three distinct values by default**.

To deduplicate under an exact/ordinal definition, use an explicit comparer or data structure with a clear contract rather than relying on `Sort-Object -Unique` under incidental culture rules.

## 37. String Comparison in PowerShell: Ordinal vs. Culture-Aware

.NET provides explicit comparison modes:

| Comparator | Purpose |
| --- | --- |
| `StringComparison.Ordinal` | Compares UTF-16 code unit numeric values; no linguistic rules |
| `StringComparison.OrdinalIgnoreCase` | Case-insensitive ordinal comparison per .NET/Unicode rules |
| `StringComparison.CurrentCulture` | Compares using current culture |
| `StringComparison.CurrentCultureIgnoreCase` | Current culture, case-insensitive |
| `StringComparison.InvariantCulture` | .NET invariant cultural comparison |
| `StringComparison.InvariantCultureIgnoreCase` | Invariant culture, case-insensitive |

Example:

~~~powershell
$a = 'File'
$b = 'file'

[string]::Equals($a, $b, [StringComparison]::Ordinal)
[string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
~~~

For ASCII `File` and `file`, the first returns `False`; the second returns `True`.

### Distinguish ordinal from UTF-8 byte ordering

.NET strings use **UTF-16**. Ordinal comparison over UTF-16 code units is **not strictly identical** to comparing UTF-8 bytes for all Unicode strings, particularly characters outside the Basic Multilingual Plane.

Therefore:

- `[StringComparer]::Ordinal` is a culture-independent choice for many .NET keys.
- `LC_ALL=C sort` is a byte-oriented choice in POSIX tools.
- The two must not be treated as one identical comparator across arbitrary Unicode strings unless converted to the same representation/algorithm.

## 38. Explicit Ordinal Sorting with .NET in PowerShell

To obtain a culture-independent order when processing .NET strings:

~~~powershell
[string[]]$values = @('b', 'A', 'a', 'B')

[Array]::Sort($values, [StringComparer]::Ordinal)

$values
~~~

With these ASCII characters, output is typically:

~~~text
A
B
a
b
~~~

### OrdinalIgnoreCase

~~~powershell
[string[]]$values = @('B', 'a', 'A', 'b')

[Array]::Sort($values, [StringComparer]::OrdinalIgnoreCase)

$values
~~~

Two values differing only by case may be considered equal by this comparator. If their relative order must **also be deterministic**, add an **ordinal case-sensitive tie-breaker** or maintain controlled input order.

### Do not accidentally mutate source data

`[Array]::Sort` sorts the **array in place**. If the original array is referenced elsewhere, copy it before sorting:

~~~powershell
[string[]]$copy = @($values)
[Array]::Sort($copy, [StringComparer]::Ordinal)
~~~

Decide intentionally whether to mutate or return a new collection. For complex objects, use a custom comparer or explicit sort keys rather than coercing entire objects to strings.

## 39. Explicit Culture Comparison with .NET `CompareInfo`

When sorting/matching linguistically, pick a specific culture:

~~~powershell
$culture = [System.Globalization.CultureInfo]::GetCultureInfo('vi-VN')
$compareInfo = $culture.CompareInfo

$result = $compareInfo.Compare('anh', 'ánh')
$result
~~~

The result is an integer:

- Less than 0: first string sorts before second under that comparator.
- Greater than 0: first string sorts after second.
- Equal to 0: considered equivalent under the chosen comparison.

**Do not extrapolate from the sign of one result to every Vietnamese ordering detail across all machines.** ICU/NLS and globalization data versions can alter edge cases.

### Selecting search options

Example ignoring **case and nonspacing marks** under a cultural comparator:

~~~powershell
$culture = [Globalization.CultureInfo]::GetCultureInfo('fr-FR')
$info = $culture.CompareInfo
$options = [Globalization.CompareOptions]::IgnoreCase -bor
           [Globalization.CompareOptions]::IgnoreNonSpace

$info.Compare('cafe', 'café', $options)
~~~

Returning `0` in that environment means the two strings match **under those exact options**. However, ignoring nonspacing marks is not synonymous with “stripping all diacritics/language variants” and still depends on ICU/NLS data. For Vietnamese business rules, define exact requirements (e.g., whether `a/ă/â` must stay distinct) and test with a representative vocabulary.

## 40. Unicode Normalization in .NET/PowerShell

In .NET:

~~~powershell
$precomposed = [string]([char]0x00E9)
$decomposed = 'e' + [string]([char]0x0301)

$precomposed.Length
$decomposed.Length

$precomposed.Normalize([Text.NormalizationForm]::FormC)
$decomposed.Normalize([Text.NormalizationForm]::FormC)
~~~

This demonstrates:

- Precomposed `é` has 1 UTF-16 code unit.
- `e` + combining acute mark has 2 UTF-16 code units.
- Normalizing to `FormC` brings both to the same canonical representation.

Verify:

~~~powershell
$a = $precomposed.Normalize([Text.NormalizationForm]::FormC)
$b = $decomposed.Normalize([Text.NormalizationForm]::FormC)

[string]::Equals($a, $b, [StringComparison]::Ordinal)
~~~

For valid Unicode data as shown, ordinal comparison after NFC returns `True`.

### Notes

- `String.Length` counts **UTF-16 code units**, not grapheme clusters.
- Normalization alters in-memory string representation, not filenames on disk.
- NFKC/NFKD apply compatibility mappings and must not replace NFC without explicit requirement.
- For identifier security, normalization alone is insufficient: visually identical characters with distinct code points (*confusables*) still exist.
- Never normalize an identifier issued by another system if doing so alters identity/collision semantics.

## 41. PowerShell Operators `-eq`, `-ceq`, `-match`, and Culture

PowerShell offers convenient operators:

~~~powershell
'Alpha' -eq 'alpha'
'Alpha' -ceq 'alpha'

'Alpha' -match '^alpha$'
'Alpha' -cmatch '^alpha$'
~~~

In standard usage:

- `-eq` and `-match` are **case-insensitive** per PowerShell contract.
- `-ceq` and `-cmatch` enforce **case-sensitive** matching.
- `-like` and `-clike` evaluate wildcard patterns, not regexes.
- `-match`/`-cmatch` evaluate regexes per PowerShell/.NET rules.

### Do not equate case-sensitive with byte-equal

`-ceq` and `-cmatch` do not promise **UTF-8 byte-sequence** equality, and Unicode/culture nuances can depend on runtime/version. When the contract requires exact .NET string equality, use:

~~~powershell
[string]::Equals($a, $b, [StringComparison]::Ordinal)
~~~

When the contract requires case-insensitive ordinal equality:

~~~powershell
[string]::Equals($a, $b, [StringComparison]::OrdinalIgnoreCase)
~~~

To avoid ambiguity on critical data, name the exact `StringComparison` API instead of merely saying “case-insensitive”.

## 42. Windows CMD, Code Pages, and PowerShell Follow Different Rules

In Command Prompt, inspect the active console code page:

~~~bat
chcp
~~~

Changing the code page (where permitted) affects how certain console programs exchange text bytes. However, **a code page is not a complete collation engine**.

### Distinguish three Windows layers

| Layer | Can affect |
| --- | --- |
| Console code page / encoding | Byte representation during console communication |
| Windows NLS/culture settings | Formatting and sorting/comparison in relevant APIs/apps |
| PowerShell/.NET globalization | `Sort-Object`, string comparers, regexes, object conversions |

Setting:

~~~bat
set LANG=C
~~~

in CMD **does not force Windows applications to adopt POSIX C locale**. Applications may ignore `LANG` altogether.

### PowerShell `sort` differs from Windows `sort.exe`

~~~powershell
Get-Alias sort
Get-Command sort.exe -ErrorAction SilentlyContinue
~~~

`sort` in PowerShell normally aliases `Sort-Object`. `sort.exe` (when present) is a separate native executable with its own flags and collation behavior. Do not copy `LC_ALL=C sort` from Bash into PowerShell expecting byte sorting.

## 43. Linux, macOS, WSL, and Git Bash Do Not Share One Collation Implementation

Environments that may coexist on a developer's Windows workstation:

~~~text
Windows Terminal
 ├── PowerShell (Windows .NET/globalization)
 ├── CMD (Windows APIs/console)
 ├── WSL Bash (Linux libc/coreutils)
 └── Git Bash (MSYS2/Git-for-Windows tools)
~~~

### What can differ

- Installed locales: `locale -a` in WSL may differ from a production Linux server.
- POSIX libc: glibc and other Unix libcs do not necessarily share identical collation tables.
- Tools: GNU `sort`, BSD `sort`, Windows `sort.exe`, PowerShell `Sort-Object`.
- Unicode/ICU versions and OS NLS tables.
- Terminal encoding, pathnames, newlines, and shell command parsing.
- Environment variables passed across Windows ↔ WSL; processes are not guaranteed synchronized locales.

### A common mistake

A Bash script running in WSL:

~~~bash
LC_ALL=C sort names.txt
~~~

is not equivalent to a PowerShell script:

~~~powershell
Get-Content names.txt | Sort-Object
~~~

The two pipelines can differ in **encoding decoders, comparators, newline handling, Unicode normalization, and representation**.

When comparing byte-identical files across platforms, design unified conversion boundaries and comparators rather than visually comparing tables.

## 44. CI and Automation: Locale Must Be Part of the Contract

A pipeline may generate manifests, artifact lists, checksums, snapshot comparisons, or unit tests. If sort order comes from the runner's locale, outputs can diverge **even when code and data are unchanged**.

### Divergent environments

~~~text
Developer laptop: en_US.UTF-8
Container image:  C / C.UTF-8
Build server:    vi_VN.UTF-8
WSL distro:      image-dependent locale
PowerShell:      context-dependent .NET CurrentCulture
~~~

If tests check exact output without pinning the comparator, “flakiness” may simply be environmental drift.

### Sound contract for an ASCII/UTF-8 filename manifest

In a Bash/POSIX-like runner:

~~~bash
printf '%s\n' 'beta.txt' 'Alpha.txt' 'alpha.txt' |
    LC_ALL=C sort
~~~

This requests byte-oriented sorting in the `sort` process. Yet for a truly reproducible **file manifest**, also control:

- Input content, including how filenames are normalized/encoded.
- Input order prior to sorting when tie keys exist.
- LF vs. CRLF newlines.
- BOM, UTF-8 encoding, and control characters.
- Filenames containing newlines, delimiters, or unexpected bytes.
- Sort options/keys and tool implementation.
- Output destination, timeouts/IO errors, and exit status.

### Separate operational data from display ordering

If a list is **for Vietnamese human readers**, apply cultural collation in the UI. If it is for **hashing/diffing/identity**, use a UI-independent comparator stable across releases.

Do not force a single “one-size-fits-all sort” when business workflows include both machine keys and human names.

## 45. Scoping Locale for a Group of Commands

When multiple commands in a script need the `C` locale, scope the environment to a **bounded process/subshell**.

In Bash:

~~~bash
(
    export LC_ALL=C

    printf '%s\n' 'b' 'A' 'a' | sort
    printf '%s\n' 'abc' 'ABC' | grep -E '^[a-z]+$'
)
~~~

Parentheses `(...)` spawn a subshell in Bash, confining `export LC_ALL=C` to that block without mutating the outer shell afterward.

### Beware sourced scripts

A script invoked via:

~~~bash
source ./helpers.sh
~~~

runs inside the current shell's environment. If a helper file runs `export LC_ALL=C` without scoping/cleanup, it alters interactive commands that follow.

**Safe practice:** scope locale per command or inside subshells. Do not edit `~/.profile` or `/etc/default/locale` to fix a local test pipeline without an administrative decision.

### Do not ignore stderr and exit codes

If a locale is missing or input encoding is invalid, commands may emit warnings or errors to stderr. Multi-stage scripts must check **actual exit codes**. With `grep`, exit status `1` normally means “no match”, not an execution error like status `2`; handle statuses per your contract.

## 46. When Using `sort` for Hashing: Bytes Matter More Than Appearance

A build script wants to checksum a list of filenames. Someone might assume:

~~~bash
find . -type f | sort
~~~

suffices. Risks include:

- `find` traversal order is not standardized uniformly across filesystems.
- Filenames may contain **newlines**, making line-oriented output ambiguous.
- `sort` does not pin `LC_COLLATE` if the environment varies.
- Output can differ when path bytes or Unicode normalization differ.
- Symlinks/reparse points or permission differences may intervene.
- Each stage in the pipeline can exit with its own failure status.

### With GNU tools supporting NUL delimiters

~~~bash
find . -type f -print0 |
    LC_ALL=C sort -z
~~~

Output here is **NUL-delimited byte data**, not text to print raw to a terminal. `sort -z` is a GNU `sort` (and selected tools) option, not universally portable to every `sort`.

This illustrates filename stream representation, not a complete secure artifact builder: you still must inspect each command's exit status, fix the repository root, filter files, and decide symlink/normalization rules.

### Why not store arbitrary filenames line-by-line?

On POSIX, filenames can contain newlines; splitting by newline breaks a single filename into multiple records. That is not a locale bug, yet it **still corrupts sort/dedup output**. Define the **record delimiter** before defining the comparator.

## 47. Choosing a Comparison Strategy by Data Type

| Data type | Common goal | Recommended comparator / validation |
| --- | --- | --- |
| Hash key, opaque ID | Exact, language-independent | Byte/ordinal comparison on defined representation |
| People's names in UI lists | Readable in user's language | Culture-aware collation with explicit locale |
| Case-insensitive name search | Lookup convenience | Explicit case-insensitive comparison policy |
| Accent-insensitive search | Broad matching | Dedicated collator/search key with collision controls |
| Username | Identity and security | Explicit identity policy, never UI sort order |
| Filesystem filename | Opening exact resource | OS/filesystem APIs; never blindly normalize paths |
| SemVer/package release | Accurate version order | Dedicated SemVer/package comparator |
| Numbers in CSV/JSON | Numeric value comparison | Schema-based numeric parse, never lexical sort |
| Log lines | Chronological order | Typed/UTC timestamps with tie-breakers |
| Test snapshots | Reproducible output | Pin locale, encoding, comparator, newline, tool versions |

### A question to answer before writing `sort`

**“When two strings compare equal, who decides which record survives?”**

For example, `Mai` and `mai` share a case-insensitive sort/group key yet remain two distinct identities. Blindly running `sort -u` or `Sort-Object -Unique` to “clean data” can silently discard a valid record.

### Separate display from identity

An application can store `Id` as an exact opaque key while sorting `DisplayName` under `vi-VN`. Users see natural ordering while the database preserves strict identity uniqueness.

## 48. Case Study 1: Snapshot Changes Between Laptop and CI

### Context

A test produces:

~~~text
Alpha
Beta
alpha
beta
~~~

On a laptop, uppercase and lowercase sort near each other; CI outputs a different order. Current script:

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' | sort
~~~

**Hypothesis:** The `sort` locales differ.

### Step 1 — Observe (without modifying the machine)

~~~bash
locale
locale -a
~~~

Record which locale the process uses and which locales are installed—never assume `en_US.UTF-8` or `vi_VN.UTF-8` is available.

### Step 2 — Test the same input under `C`

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=C sort
~~~

Output in standard ASCII environments:

~~~text
Alpha
Beta
alpha
beta
~~~

### Step 3 — Test under another installed locale if available

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=en_US.UTF-8 sort
~~~

Do not assume an absolute outcome; verify the locale is installed and inspect actual output.

### Step 4 — Fix according to the contract

If the snapshot is defined by **byte order**, scope the locale to **`sort`**:

~~~bash
printf '%s\n' 'alpha' 'Alpha' 'beta' 'Beta' |
    LC_ALL=C sort
~~~

If the snapshot is defined by **Vietnamese reader order**, tests must rely on pinned collation data/versions; switching to `C` just to turn a test green can ship broken product behavior.

### Step 5 — Check for regressions

- Identical input and encoding.
- No unexpected embedded newlines in records.
- Identical sort flags and keys.
- `sort` exit code checked in CI.
- Output snapshot evaluated against contract, not merely “looks plausible”.

## 49. Case Study 2: Regex Behaves Differently Across Two Hosts

### Context

A script validates slugs:

~~~bash
grep -E '^[a-z]+$'
~~~

On one host, Unicode text behaves differently than on another. The author assumed `[a-z]` always meant “the 26 ASCII letters”.

### Step 1 — Confirm the policy

What does the policy actually want?

1. ASCII `a`..`z`?
2. User-locale lowercase letters?
3. Unicode lowercase letters per a specific standard?
4. A valid application identifier?

If it is an **ASCII-only slug**, codify that into the contract:

~~~bash
printf '%s\n' 'alpha' 'áo' 'Beta' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

### Step 2 — Do not confuse with POSIX classes

~~~bash
printf '%s\n' 'alpha' 'áo' 'Beta' |
    LC_ALL=C grep -E '^[[:lower:]]+$'
~~~

Under `C` with these ASCII examples, both yield similar results. Yet `[:lower:]` is locale-defined; switching to a Unicode locale **can widen the matched character set**.

### Step 3 — If Unicode is needed

Use a Unicode-aware regex/parser with an explicit version or a library exposing character category APIs. Do not assume `grep -P`, `grep -E`, `awk`, and Bash `[[ =~ ]]` interpret Unicode identically.

### Step 4 — Never use regex alone to prove a file path is safe

A string can satisfy a slug regex yet still be invalid or dangerous as a filesystem path. Filename validation must integrate path APIs, permissions, and protocol rules—not just a character range.

## 50. Systematic Diagnosis Before Blaming “Locale”

A Unicode/string-sorting issue should be triaged in order:

~~~mermaid
flowchart TD
    A["Unexpected match or sort order"] --> B{"Bytes/encoding valid?"}
    B -->|No| C["Fix producer, decoder, encoding contract"]
    B -->|Yes| D{"Unicode normalization consistent?"}
    D -->|No| E["Choose NFC/NFD policy, preserve identity"]
    D -->|Yes| F{"Comparator explicitly defined?"}
    F -->|No| G["Choose byte/ordinal/culture-aware"]
    F -->|Yes| H{"Locale + implementation controlled?"}
    H -->|No| I["Pin locale/runtime/tool/data versions"]
    H -->|Yes| J["Inspect case, accent, numeric, key, ties"]
    C --> K["Reproduce same input and parse/verify"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

### Short diagnostic record

When filing a sorting or matching bug, capture:

- **Actual input:** a small shareable sample containing no PII/secrets.
- **Encoding:** UTF-8 or other; whether BOM is present.
- **Runtime:** Bash/PowerShell/`sort`/`grep` implementation.
- **Locale:** `LANG`, `LC_ALL`, `LC_COLLATE`, `LC_CTYPE` where relevant.
- **Comparator and flags:** `sort -f`, `-u`, PowerShell `-Culture`, ordinal vs. culture-aware.
- **Normalization:** NFC/NFD/unnormalized.
- **Expected rule:** byte-order, cultural lexical, case/accent-insensitive, numeric, SemVer.
- **Observed output + exit status:** where it diverged and whether the command failed.
- **Impact scope:** UI sorting vs. machine keys/dedup, to avoid fixing the wrong layer.

Never dump the full environment or real user names into public logs just to debug locale.

## 51. Common Error Reference Table

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| `sort` order differs in CI | `LC_COLLATE`/`LC_ALL` differs | Check `locale`; test `LC_ALL=C sort` on same input |
| Set `LC_COLLATE=C`, nothing changed | `LC_ALL` overrides it | Inspect `LC_ALL` first |
| `LC_ALL=vi_VN.UTF-8` emits warning | Locale not installed/invalid | Check `locale -a`; do not trust fallback output |
| `LANGUAGE=vi` did not sort Vietnamese | `LANGUAGE` primarily affects message translations | Use proper collator / `LC_COLLATE` |
| `LC_ALL=C printf ... \| sort` didn't change `sort` | Locale set on wrong process | Place `LC_ALL=C` before `sort` |
| Shell glob still follows old locale | Glob expands before external command runs | Launch child Bash under target locale |
| `[a-z]` matches unexpected characters | Range/collation/regex engine | Test under `LC_ALL=C`; define ASCII policy |
| `[[:lower:]]` matches accented letters on one host | `LC_CTYPE`/Unicode classification | Compare category, library/version |
| `grep -i` does not ignore accents | Ignore-case differs from ignore-accent | Implement dedicated search policy |
| `sort -f` still shows differing tie order | Comparator equivalence and tie-breaking | Define secondary sort key or stability |
| `sort -u` drops/keeps unexpected records | Equality/key/collation unspecified | Define comparator and dedup policy |
| `sort -s` output not reproducible | Input order or comparator unpinned | Pin input + locale + sort keys |
| `sort -n` misorders decimal-comma numbers | `LC_NUMERIC` or schema mismatch | Parse numbers; specify format |
| `sort -V` disagrees with SemVer | Version sort differs from semantic versioning | Use a SemVer parser |
| `uniq` leaves duplicate lines | Lines not adjacent or bytes differ | Verify `sort` and hex/normalization |
| Visually identical names have different bytes | NFC/NFD or hidden characters | Inspect code points/hex; normalize if permitted |
| Text turns into mojibake | Producer/consumer encoding mismatch | Inspect bytes/decoder; do not touch collator first |
| PowerShell `sort` differs from Bash `sort` | Alias `Sort-Object` uses .NET culture | `Get-Alias sort`; choose explicit comparator |
| PowerShell `Sort-Object -Culture` differs across OSes | ICU/NLS/runtime versions | Pin platform/collation data if exact order needed |
| `-CaseSensitive` still differs from ordinal | Cultural order vs. code-unit order | Use `StringComparer.Ordinal` when appropriate |
| `-Unique` drops `Alpha/alpha` | Default comparer may be case-insensitive | Specify explicit equality policy |
| PowerShell `-eq` unsuitable for IDs | Operator does not guarantee byte identity | `[string]::Equals(..., Ordinal)` |
| `String.Length` differs from visible characters | UTF-16 code units vs. grapheme clusters | Use Unicode text-element APIs when needed |
| `chcp 65001` does not fix `sort` | Code page does not govern all collation | Separate encoding from comparer |
| Windows GUI differs from WSL | Different runtimes/filesystems/globalization | Compare executable, env, input bytes |
| Manifest hash changes | Locale, newlines, BOM, or file order | Control the entire byte pipeline |
| Filename containing newline splits records | Line splitting insufficient for filenames | Use NUL delimiters or proper path APIs |
| Unicode sort is non-portable | Collation tables evolve across versions | Pin Unicode/ICU data or use ordinal contract |
| Debug logs leak sensitive names | Over-broad logging | Use anonymized samples and minimal logs |

## 52. Practice Exercises with Answers

Bash examples assume a POSIX-like environment and compatible utilities; UTF-8 locales such as `vi_VN.UTF-8` are used only after verifying availability via `locale -a`. PowerShell examples target versions supporting the cited APIs. Never alter system-wide locales to complete exercises.

### Exercise 1 — Encoding, normalization, and collation

**Question:** Are UTF-8, Unicode NFC, and locale collation the same mechanism?

**Answer:** No. UTF-8 encodes characters into bytes; NFC defines canonical representation; collation defines ordering and equivalence during comparison. None replaces the others.

### Exercise 2 — Role of `LC_COLLATE`

**Question:** Which category governs POSIX `sort` ordering?

**Answer:** `LC_COLLATE`, though an active `LC_ALL` overrides it. Flags and tool implementation also affect output.

### Exercise 3 — Role of `LC_CTYPE`

**Question:** Which category affects POSIX regex character classes?

**Answer:** `LC_CTYPE`, governing character classification, multibyte handling, and case mapping in locale-aware runtimes.

### Exercise 4 — Precedence order

**Scenario:** `LANG=en_US.UTF-8`, `LC_COLLATE=C`, `LC_ALL=vi_VN.UTF-8`. Which collation locale takes effect?

**Answer:** `vi_VN.UTF-8` if supported, because `LC_ALL` outranks `LC_COLLATE` and `LANG`.

### Exercise 5 — Inspecting locales

**Task:** View effective locale and installed locales.

**Answer:**

~~~bash
locale
locale -a
~~~

Never assume `vi_VN.UTF-8` exists on every host.

### Exercise 6 — Scoped locale for `sort`

**Task:** Sort ASCII under the C locale without modifying the parent environment.

**Answer:**

~~~bash
printf '%s\n' 'b' 'A' 'a' | LC_ALL=C sort
~~~

`LC_ALL=C` is scoped to the `sort` command.

### Exercise 7 — Wrong side of the pipeline

**Question:** Why doesn't `LC_ALL=C printf ... | sort` guarantee `sort` runs in `C`?

**Answer:** The assignment applies to `printf`, not `sort`. Place the variable immediately before the command performing collation.

### Exercise 8 — Predicting C byte order

~~~bash
printf '%s\n' 'a' 'B' 'A' 'b' | LC_ALL=C sort
~~~

**Answer:** For standard ASCII/UTF-8, the order is `A`, `B`, `a`, `b`.

### Exercise 9 — `C.UTF-8` vs. `C`

**Question:** Are these two locales always identical?

**Answer:** No portable guarantee. `C.UTF-8` is not mandatory across all POSIX systems, and character classification/collation behavior can differ by implementation.

### Exercise 10 — Numeric sorting

~~~bash
printf '%s\n' 2 10 3 | LC_ALL=C sort -n
~~~

**Answer:** Output `2`, `3`, `10`. If numbers use culture-specific decimal separators, account for `LC_NUMERIC` and input schema.

### Exercise 11 — Version sorting

**Task:** On GNU `sort` supporting `-V`, sort `v1`, `v10`, `v2` in version-like order.

**Answer:**

~~~bash
printf '%s\n' v1 v10 v2 | LC_ALL=C sort -V
~~~

Typical output is `v1`, `v2`, `v10`; this does not replace a full SemVer comparator.

### Exercise 12 — Stable sort

**Question:** Does `sort -s` guarantee identical output across two machines with different locales?

**Answer:** No. Stability preserves relative order of records with equal keys; both comparator and input order still matter.

### Exercise 13 — Deduplicating by comparator

**Question:** Should you use `sort -u` to detect duplicate usernames before defining case/normalization rules?

**Answer:** No. Identity equality, collision policy, and key representation must be defined by the application; `sort -u` follows tool-specific semantics.

### Exercise 14 — ASCII regex

**Task:** Filter lines consisting solely of ASCII `a-z` letters using POSIX-like `grep`.

**Answer:**

~~~bash
printf '%s\n' 'abc' 'ábc' 'ABC' |
    LC_ALL=C grep -E '^[a-z]+$'
~~~

In this test, only `abc` matches.

### Exercise 15 — POSIX character class

**Task:** Replace the literal range with a lowercase class.

**Answer:**

~~~bash
grep -E '^[[:lower:]]+$'
~~~

`[:lower:]` may recognize different characters depending on `LC_CTYPE`/implementation.

### Exercise 16 — Character classes need double brackets

**Question:** Why does `[[:lower:]]` differ from `[:lower:]`?

**Answer:** A POSIX character class must sit inside a bracket expression. `[[:lower:]]` is the valid class syntax.

### Exercise 17 — `grep -i` and diacritics

**Question:** Does `grep -i '^cafe$'` match `café` by default?

**Answer:** No. `-i` is case-insensitive matching, not accent removal. Define an explicit search policy for accent-insensitive matching.

### Exercise 18 — Bash regex

**Task:** Illustrate checking an identifier with POSIX classes.

**Answer:**

~~~bash
name='alpha_01'
if [[ $name =~ ^[[:alpha:]_][[:alnum:]_]*$ ]]; then
    printf 'match\n'
fi
~~~

Do not treat this regex as a universal validator for all identifiers or filesystems.

### Exercise 19 — Globs and shell locale

**Scenario:** `LC_ALL=C printf '%s\n' [a-z]*` still expands under the current shell's locale.

**Answer:** Globs expand **before `printf` executes**. Set the locale when launching a child Bash process:

~~~bash
LC_ALL=C bash -c 'shopt -s nullglob; printf "%s\n" [a-z]*'
~~~

### Exercise 20 — `globasciiranges`

**Question:** Does `shopt -s globasciiranges` force `grep`/`sort` to use ASCII collation?

**Answer:** No. It is a Bash option in supporting versions, not a global setting for external utilities.

### Exercise 21 — `nocasematch`

**Question:** Does enabling `shopt -s nocasematch` make Bash patterns ignore Vietnamese diacritics?

**Answer:** No. It affects case matching in relevant Bash constructs without turning into accent-insensitive search.

### Exercise 22 — `tr` and Unicode

**Question:** Can `tr '[:lower:]' '[:upper:]'` be treated as full cross-platform Unicode uppercasing?

**Answer:** No. Multibyte and case-conversion support vary by implementation and locale. For complex Unicode case mapping, use a versioned Unicode library.

### Exercise 23 — NFC/NFD

**Scenario:** Two strings `é` and `e` + U+0301 look identical yet have different UTF-8 bytes.

**Answer:** They are Unicode canonical equivalents with different representations. Define an explicit normalization policy before exact comparison when canonical equality is required; do not blindly rename filesystem paths.

### Exercise 24 — Special case folding

**Question:** Does per-character `tolower` cover all Unicode case-insensitive equality?

**Answer:** No. Some languages have context-sensitive or multi-character mappings and Unicode data varies by version; use an appropriate comparer/casefold API.

### Exercise 25 — `LC_NUMERIC`

**Scenario:** String `1,5` is parsed or sorted as text or a different number on another host.

**Answer:** Determine the decimal separator and numeric schema; this is not solely a collation bug. Parse using an explicit numeric format rather than guessing via `sort -n`.

### Exercise 26 — `uniq` after `sort`

**Task:** Count non-adjacent duplicate ASCII lines.

**Answer:**

~~~bash
printf '%s\n' 'b' 'a' 'b' |
    LC_ALL=C sort |
    uniq -c
~~~

This illustrates ASCII input; for Unicode identity/case, define equality explicitly.

### Exercise 27 — Mojibake

**Scenario:** Text displays `Nguyá»…n` instead of expected Vietnamese.

**Answer:** Inspect raw bytes and the decode/encode pipeline. Changing `LC_COLLATE` will not repair already mis-decoded data.

### Exercise 28 — `sort` in PowerShell

**Task:** Identify what `sort` resolves to in the shell.

**Answer:**

~~~powershell
Get-Alias sort
Get-Command sort -All
~~~

Normally `sort` aliases `Sort-Object`, not GNU `sort`.

### Exercise 29 — Culture and UI culture

**Question:** Are `Get-Culture` and `Get-UICulture` always identical?

**Answer:** No. Culture governs formatting/comparison, whereas UI culture governs localized resources and messages. They can differ.

### Exercise 30 — Sorting in Vietnamese

**Task:** In a supporting PowerShell version, specify Vietnamese culture when sorting strings.

**Answer:**

~~~powershell
@('anh', 'Anh', 'ánh') | Sort-Object -Culture 'vi-VN'
~~~

Do not hardcode detailed Unicode ordering without pinning runtime/ICU/NLS data.

### Exercise 31 — Is `-CaseSensitive` the same as ordinal?

**Question:** Does `Sort-Object -CaseSensitive` guarantee UTF-16 ordinal order?

**Answer:** No. Case sensitivity and culture-aware collation are separate dimensions. When the contract requires ordinal order, use `StringComparer.Ordinal`.

### Exercise 32 — Ordinal equality

**Task:** Compare two strings independently of `CurrentCulture`.

**Answer:**

~~~powershell
[string]::Equals('File', 'file', [StringComparison]::Ordinal)
~~~

With ASCII input, this returns `False`.

### Exercise 33 — OrdinalIgnoreCase

**Task:** Compare two strings case-insensitively using ordinal rules.

**Answer:**

~~~powershell
[string]::Equals('File', 'file', [StringComparison]::OrdinalIgnoreCase)
~~~

Here the result is `True`; it does not strip diacritics.

### Exercise 34 — Ordinal array sort

**Task:** Use .NET to sort a string array ordinally.

**Answer:**

~~~powershell
[string[]]$values = @('b', 'A', 'a', 'B')
[Array]::Sort($values, [StringComparer]::Ordinal)
$values
~~~

`Array.Sort` mutates in place; copy first if the previous order must be kept.

### Exercise 35 — Normalizing in PowerShell

**Task:** Compare precomposed `é` and `e` + combining acute after NFC.

**Answer:**

~~~powershell
$a = [string]([char]0x00E9)
$b = 'e' + [string]([char]0x0301)

[string]::Equals(
    $a.Normalize([Text.NormalizationForm]::FormC),
    $b.Normalize([Text.NormalizationForm]::FormC),
    [StringComparison]::Ordinal
)
~~~

With these Unicode inputs, the result is `True`.

### Exercise 36 — .NET ordinal vs. UTF-8 bytes

**Question:** Does .NET ordinal always match UTF-8 byte order for every Unicode string?

**Answer:** No. .NET ordinal compares UTF-16 code units; POSIX `LC_ALL=C sort` compares byte representations. Strings containing supplementary Unicode characters can order differently.

### Exercise 37 — Windows code pages

**Question:** Does `chcp 65001` force `Sort-Object` to sort in Vietnamese?

**Answer:** No. Code pages govern console encoding, not .NET's culture-specific collator selection.

### Exercise 38 — WSL vs. PowerShell

**Scenario:** `sort names.txt` in WSL differs from `Get-Content names.txt | Sort-Object` on Windows.

**Answer:** Comparators, locales, runtimes, decoders, newlines, or representations may differ. Inspect exact input bytes and tool versions before concluding.

### Exercise 39 — Filenames containing newlines

**Question:** Why is `find . -type f | sort` unsafe for arbitrary POSIX filenames?

**Answer:** Filenames can contain newlines. GNU tools offer `find -print0 | sort -z`; you still must check exit codes, file scope, and output record contracts.

### Exercise 40 — UI vs. identity

**Scenario:** An app must display names sorted in Vietnamese while hashing records by a stable key.

**Answer:** Use culture-aware collation in the UI branch and an exact/ordinal comparator on a defined representation in the identity branch. Accent-insensitive search is a separate policy needing a dedicated search key and collision protection.

## 53. Checklist Before Sorting and Matching Data

- [ ] I distinguish encoding, Unicode normalization, and collation.
- [ ] I know which encoding the producer uses and whether input bytes are valid.
- [ ] I know whether the contract needs byte order, ordinal order, or cultural order.
- [ ] I know `LC_COLLATE` governs collation in many POSIX utilities.
- [ ] I know `LC_CTYPE` governs character classes, multibyte handling, and case mapping.
- [ ] I understand `LC_ALL` overrides individual categories when active.
- [ ] I do not use `LANGUAGE` to specify collation.
- [ ] I run `locale` and `locale -a` before choosing a specific locale.
- [ ] I do not assume hosts have `vi_VN.UTF-8` or `C.UTF-8`.
- [ ] I place locale variables on the **process performing comparison**, not only on the upstream pipe producer.
- [ ] I do not treat `LC_ALL=C sort` as Vietnamese dictionary order.
- [ ] I distinguish `C` from `C.UTF-8` across categories and implementations.
- [ ] I check `sort` flags, especially `-f`, `-d`, `-n`, `-V`, `-s`, `-u`.
- [ ] I define sort keys and tie-breaking policies.
- [ ] I do not treat stable sort as deterministic when input order is unstable.
- [ ] I define identity/equality before calling `sort -u` or `uniq`.
- [ ] I parse numbers before numeric comparisons instead of relying on lexical order.
- [ ] I do not use version-like sorting in place of a SemVer comparator when precision matters.
- [ ] I distinguish `[a-z]` from `[[:lower:]]` by goal and locale.
- [ ] I do not treat `[a-z]` as portable all-Unicode lowercase.
- [ ] I understand `grep -i` does not strip accents/diacritics.
- [ ] I distinguish ignore-case, ignore-accent, and normalization.
- [ ] I check regex engine, runtime, and Unicode data when exact behavior matters.
- [ ] I remember Bash globs expand inside the shell before external commands run.
- [ ] I do not rely on `LC_ALL=C printf ... [a-z]*` to control parent-shell globbing.
- [ ] I check Bash version before using `globasciiranges` or `nocasematch`.
- [ ] I know `tr`/`awk`/`sed` differ across implementations and Unicode support.
- [ ] I do not treat per-character `tolower` as full Unicode case folding.
- [ ] I understand NFC/NFD can give two visually identical strings different bytes.
- [ ] I do not blindly normalize filenames before opening real paths unless the OS specifies it.
- [ ] I account for special cases like Turkish I, Greek Sigma, and German ß.
- [ ] I preserve source data and separate search keys when accent-insensitive search is needed.
- [ ] I remember PowerShell `sort` typically aliases `Sort-Object`, not GNU `sort`.
- [ ] I check `Get-Culture`/`Get-UICulture` to inspect PowerShell runtime cultures.
- [ ] I verify `Sort-Object -Culture` and `-CaseSensitive` per PowerShell version.
- [ ] I do not treat `-CaseSensitive` as an ordinal comparator.
- [ ] I use `StringComparer.Ordinal`/`OrdinalIgnoreCase` when explicitly required.
- [ ] I know .NET UTF-16 ordinal order differs from raw UTF-8 byte order on certain strings.
- [ ] I know `String.Length` counts UTF-16 code units, not grapheme clusters.
- [ ] I distinguish Windows console code pages from globalization/collation.
- [ ] I do not assume `LANG=C` forces Windows programs into POSIX locale.
- [ ] I understand WSL Bash, Git Bash, macOS, and PowerShell use different toolchains.
- [ ] I pin comparators and runtime/Unicode versions when exact output must be stable.
- [ ] I test ASCII, uppercase/lowercase, diacritics, normalization variants, and empty strings.
- [ ] I control newlines, BOM, and record delimiters when producing manifests/hashes.
- [ ] I log only safe anonymized samples rather than dumping PII/secrets while debugging locale.
- [ ] I verify stdout/stderr and exit statuses rather than relying solely on screen output.
- [ ] I keep source data intact and separate display sorting from identity comparison.
- [ ] I can explain why two hosts with different locales produce different output.
- [ ] I fix the right layer: encoding, normalization, comparator, or file record protocol.

## 54. Takeaways
**Locale can cause the exact same command to produce different results on identical data.** Across many POSIX tools, `LC_COLLATE` governs sorting order while `LC_CTYPE` governs character classes, multibyte handling, and case mapping. When active, `LC_ALL` overrides individual categories; `LANG` provides the fallback. Check `locale`/`locale -a` and scope temporary locales to the **process performing the sort/match**. `LC_ALL=C sort` is useful for deterministic byte-order automation, yet it is **not Vietnamese dictionary order**.

**Ranges, classes, ignore-case, and Unicode normalization are not the same operation.** Regex `[a-z]` is not a portable definition for all Unicode lowercase letters; `[[:lower:]]` depends on classification/locale; `grep -i` and `sort -f` handle letter case without stripping accents. Two strings can look alike yet differ in UTF-8 bytes due to NFC/NFD, or be entirely different characters. When natural-language searching is required, define an explicit **collation/search policy**, control Unicode data, and preserve original source values.

**Display sorting and identity comparison require separate contracts.** PowerShell `Sort-Object` follows .NET/culture semantics rather than WSL GNU `sort`. `StringComparer.Ordinal` works well for exact .NET string comparisons; UTF-16 ordinal is not raw UTF-8 byte order for every Unicode string. Collation data can evolve across ICU/NLS/libc/OS releases. When producing CI snapshots, manifests, hashes, or deduplication, pin encoding, comparator, tool/runtime versions, newlines/record boundaries, and tie handling instead of merely setting a `LANG` variable.

**Diagnosis must start from real data:** are bytes decoded accurately? Do both strings share the same normalization? Is the goal numeric, version, cultural, or byte-order sorting? Which process and version runs the comparator? When unsure, build a small test set containing ASCII, upper/lowercase, accented letters, and combining marks, changing **one variable at a time**. When matching contracts are explicit, scripts across Bash, PowerShell, Windows, WSL, macOS, and CI become reproducible and data-safe.
