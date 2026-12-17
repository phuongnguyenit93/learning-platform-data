# `LANG`, `LC_*`, and Locale Precedence

A script runs cleanly on a developer laptop yet fails in CI because filenames sort differently, decimal commas turn into periods, error messages switch from Vietnamese to English, or accented characters render garbled. The same `date` command can print month names in two languages, while `sort` on the exact same list produces different results. These are often effects of **locale** rather than corrupted data or a specific programming language bug.

This lesson belongs to the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We focus on how shells and programs consume environment variables `LANG`, `LC_ALL`, `LC_CTYPE`, `LC_COLLATE`, `LC_TIME`, `LC_NUMERIC`, `LC_MESSAGES`, and other `LC_*` categories; determine precedence order; select locale for an interactive session or single command; and diagnose differences across Bash, POSIX `sh`, PowerShell, containers, and CI. The material is not tied to any single language runtime.

> **Core rule:** When a program uses the POSIX locale mechanism and honors the environment, the effective value of **each locale category** is typically resolved in the order **non-empty `LC_ALL` → non-empty `LC_<category>` → non-empty `LANG` → default `C`/`POSIX` locale**. This is a rule for **locale categories**, not a guarantee that every application uses the same language or encoding for every data stream.

## 1. What Is Locale and Why Should Shells Care?

A **locale** is a set of cultural/linguistic conventions a program can use when formatting and processing data. A locale can affect:

- The language of diagnostic messages emitted by programs that support translation.
- How dates, weekday names, month names, and times are formatted.
- Decimal separators and number formatting in software honoring `LC_NUMERIC`.
- Sort ordering and string comparison based on collation rules.
- Character classification as letters, digits, or accented characters.
- Currency formatting and certain regional details.
- Character encoding/charmap selection in programs relying on locale mechanisms.

Locale is not an automatic translation engine: if an application lacks Vietnamese translations, `LANG=vi_VN.UTF-8` cannot invent them. Likewise, locale is not a file transcoder: setting an environment variable does not convert content already stored in another encoding into UTF-8.

### 1.1. Three concepts to distinguish

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Language/region** | Which conventions govern messages, dates, numbers, and sorting? | `vi_VN`, `en_US` |
| **Character encoding** | How are characters mapped to bytes? | UTF-8, UTF-16, Windows-1258 |
| **Terminal rendering** | How does the terminal decode bytes and render glyphs? | Terminal font/encoding choice, console code page |

These three layers are related yet **not identical**. A program in a UTF-8 locale can still intentionally read an ISO-8859-1 file; a terminal with a Vietnamese-capable font does not prove a script emits UTF-8; a JSON protocol follows its own encoding rules regardless of `LC_TIME`.

### 1.2. What does a locale name tell you?

Common names on libc/POSIX systems:

```text
C
POSIX
C.UTF-8
en_US.UTF-8
vi_VN.UTF-8
de_DE.UTF-8
```

A name like `vi_VN.UTF-8` typically specifies language `vi`, region `VN`, and codeset `UTF-8`. Some systems append modifiers after `@`. Names, aliases, and **pre-installed** locales vary across GNU/Linux, BSD, macOS, and containers. Nor is `C.UTF-8` a POSIX-mandated name guaranteed on every system.

Thus, a valid-looking locale name does not guarantee system support. Do not assign `vi_VN.UTF-8` server-wide assuming every process will adopt it successfully.

## 2. `LANG`, `LC_ALL`, and `LC_*` Variables Have Different Roles

`LANG` supplies the **default value** for locale categories not individually specified. `LC_<category>` variables tune **a single behavior group**. `LC_ALL` holds the highest precedence in selecting locales across **all categories** per POSIX rules.

| Variable | Affected category | Example usage |
| --- | --- | --- |
| `LANG` | Fallback for locale categories | Regional/linguistic default |
| `LC_ALL` | Overrides all locale categories | Running a tool in the `C` environment |
| `LC_CTYPE` | Character classification and locale charmap | Regex character classes, multibyte handling |
| `LC_COLLATE` | Collation and string sorting rules | `sort`, range expressions in some utilities |
| `LC_TIME` | Locale date and time formatting | `date`, month/weekday names |
| `LC_NUMERIC` | Decimal separator / number formatting | Certain formatters and numeric utilities |
| `LC_MONETARY` | Currency value formatting | Currency-formatting software |
| `LC_MESSAGES` | Message language in supporting programs | Error messages, system translations |

Some systems, notably GNU implementations, also support `LC_PAPER`, `LC_NAME`, `LC_ADDRESS`, `LC_TELEPHONE`, `LC_MEASUREMENT`, `LC_IDENTIFICATION`, etc. This is **not a uniform mandatory list across every POSIX implementation**; use only categories genuinely supported by your platform/program.

### 2.1. `LANG` does not merely mean “display language”

`LANG=vi_VN.UTF-8` can influence **multiple categories** if no overrides exist. For example, if you only want Vietnamese month names while keeping byte-order sorting, do not assume `LANG` is a harmless “UI language toggle”.

### 2.2. `LC_ALL` is not another category

`LC_ALL` is a control variable with **blanket override precedence**. It is not a separate formatting category equivalent to `LC_TIME` or `LC_COLLATE`. Setting `LC_ALL=C` causes standard categories to resolve to `C` within scope, even if `LANG` or `LC_TIME` point elsewhere.

### 2.3. `LC_*` variables are interpreted by programs, not identically by every shell/runtime

POSIX utilities typically read locale data via C library/OS APIs, yet an application may:

- Never invoke environment-based locale initialization.
- Use its own internationalization library (ICU, Java/.NET, or a framework).
- Hardcode output protocols to another encoding/locale.
- Support only selected categories and translations.
- Allow CLI flags/config settings to override environment variables.

**Do not treat environment variables as an absolute override over every application.** The precedence order below governs **locale category resolution**, after which actual program behavior still applies.

## 3. Exact Precedence Order for a Locale Category

For a category X, such as `LC_TIME`:

**Lookup rules:**

1. If `LC_ALL` is set to a **non-empty** value, use `LC_ALL`.
2. Otherwise, if `LC_TIME` is **non-empty**, use `LC_TIME`.
3. Otherwise, if `LANG` is **non-empty**, use `LANG`.
4. If none of the three provides a value, fall back to the default `C`/`POSIX` locale.

Apply the same rule to `LC_CTYPE`, `LC_COLLATE`, `LC_NUMERIC`, `LC_MESSAGES`, and other supported categories. `LC_TIME` never overrides `LC_NUMERIC`: each individual variable targets only its own category, except `LC_ALL`.

### 3.1. Decision diagram

```text
               Resolve locale for category X
                             |
                   Is LC_ALL non-empty?
                      /           \
                    Yes            No
                     |              |
                use LC_ALL    Is LC_X non-empty?
                                 /        \
                               Yes         No
                                |           |
                            use LC_X   Is LANG non-empty?
                                         /        \
                                       Yes         No
                                        |           |
                                    use LANG   use C/POSIX
```

### 3.2. Scenario table

Assume the locales in the table are installed on the host:

| `LC_ALL` | `LC_TIME` | `LANG` | Resolved locale for time category |
| --- | --- | --- | --- |
| Unset | Unset | `en_US.UTF-8` | `en_US.UTF-8` |
| Unset | `vi_VN.UTF-8` | `en_US.UTF-8` | `vi_VN.UTF-8` |
| `C` | `vi_VN.UTF-8` | `en_US.UTF-8` | **`C`** |
| Unset | Empty string | `en_US.UTF-8` | `en_US.UTF-8` |
| Unset | Empty string | Empty string | `C`/`POSIX` |
| `de_DE.UTF-8` | `vi_VN.UTF-8` | `en_US.UTF-8` | **`de_DE.UTF-8`** |

You do not need to memorize specific locale names in examples. What matters is **which variable wins at each step**. A host may lack `vi_VN.UTF-8`, in which case programs may warn, error, or fall back depending on implementation; the table addresses **variable precedence**, not guaranteed usability of every locale name.

### 3.3. Unset differs from empty string, yet neither selects a locale at that tier

In a POSIX shell:

```sh
unset LC_ALL

# Variable exists with an empty string:
LC_TIME=''
export LC_TIME
```

For standard POSIX locale category resolution, an empty `LC_TIME` **does not block** falling back to `LANG`. Still, the distinction between “unset” and “set to empty string” can matter for programs reading raw environment variables outside standard POSIX locale rules.

## 4. Inspecting Actual Locale with Available Tools

On many POSIX/GNU systems, the `locale` utility is available:

```sh
locale
```

Output typically lists `LANG`, `LC_CTYPE`, `LC_TIME`, `LC_NUMERIC`, `LC_ALL`, and additional system-dependent categories.

### 4.1. Distinguish raw environment variables from resolved locale

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
```

This prints **shell/environment variables in the current session**; without `export`, an unexported shell variable may not reach **child process environments**. `locale` is a separate program when invoked from the shell, so it sees only exported variables; its output may wrap fallback-derived values in quotes. Do not mistake quoted values in `locale` output for literal quotes stored inside environment variables.

### 4.2. Listing system-supported locales

```sh
locale -a
```

`locale -a` typically lists locales installed/known on the system. Minimal images may list only `C`, `POSIX`, and one platform-specific UTF-8 locale. Seeing different `locale -a` output than a colleague's machine **is not automatically a bug**; images/containers and OSes install different locale sets.

### 4.3. Checking the locale's charmap/encoding

```sh
locale charmap
```

Output might be `UTF-8` or another codeset name. This reports the **charmap for the `locale` utility's effective locale**; it does not inspect file encodings on disk and does not prove the terminal decodes using the same charset.

### 4.4. When the `locale` utility does not exist

Minimal container images or Windows CMD may lack the POSIX `locale` utility. Do not conclude `LANG` does not exist just because the tool is missing. Use tools suited to the actual runtime (environment APIs, OS/app docs, target programs) and distinguish **utility availability** from **OS locale mechanisms**.

## 5. Safest Demo: Scoping the `C` Locale to One Command

On many Unix/POSIX shells:

```sh
LC_ALL=C date
```

A variable assignment immediately before a command normally sets `LC_ALL=C` **only in that command invocation's environment**, without permanently changing User/Machine locale or other terminals.

Another example:

```sh
LC_ALL=C sort input.txt
```

**Note:** This runs a utility that reads input and produces output; `input.txt` must exist if practicing. Do not treat `LC_ALL=C` as a universal fix for Unicode data: in several tools, regexes, classification, and multibyte handling switch to C-locale behavior instead of UTF-8 behavior.

### 5.1. Setting locale for a specific category

To change only the time category:

```sh
LC_TIME=C date '+%A %B %d'
```

However, if a **non-empty `LC_ALL` is exported** in the environment, `LC_TIME=C` will not override it. When per-category overrides are required, handle `LC_ALL` intentionally rather than adding `LC_TIME` and expecting changes automatically.

### 5.2. Demonstrating how `LC_ALL` overrides

```sh
LC_ALL=C LC_TIME=vi_VN.UTF-8 date '+%A'
```

Assuming the program follows POSIX locale rules, `LC_ALL=C` still takes precedence, so the time category resolves to `C`. This snippet does not require Vietnamese locale installation when `C` wins, though programs inspecting variables non-standardly still require verification.

### 5.3. Do not arbitrarily set variables system-wide

A demo using `LC_ALL=C command` is not equivalent to adding `export LC_ALL=C` to startup files or editing `/etc/default/locale`. Scope of impact and required privileges are completely different; this lesson focuses on **per-process observation and control**, not host administration.

## 6. `LC_CTYPE`: Character Classification and How Programs Parse Strings

`LC_CTYPE` governs determining which character a byte sequence represents in the **active locale**, and classifying characters into letters, digits, whitespace, etc. via system APIs.

For example, programs using character classes in regular expressions:

```sh
printf 'A\n9\né\n' | grep '[[:alpha:]]'
```

If `grep` honors locale and runs under a UTF-8 locale covering those characters, non-ASCII letters can belong to `[:alpha:]`. Under the `C` locale, many ASCII/byte-oriented tools treat them differently.

### 6.1. Character classes do not map to fixed byte sets

Notations such as:

```text
[[:alpha:]]
[[:digit:]]
[[:space:]]
```

are **character class syntax** in supported regular expressions, not fixed sets of identical bytes across all locales. What counts as `alpha` can change when `LC_CTYPE` and the regex engine change.

### 6.2. `LC_CTYPE=C` does not convert Unicode files

```sh
LC_CTYPE=C grep '[[:alpha:]]' data.txt
```

If `data.txt` contains UTF-8, setting `LC_CTYPE=C` restricts classification to ASCII/bytes per the C locale. **File contents keep their exact bytes.** Locale is not `iconv`, nor does it alter terminal encoding.

### 6.3. Consequences when scripts handle Unicode filenames

Pathname utilities on Unix typically receive **byte sequences** from the filesystem. When filenames contain Vietnamese letters, applications may print them as UTF-8, escape invalid bytes, or raise errors depending on locale/terminal/tool. Toggling `LANG` alone will not fix things if:

- Source data uses an encoding other than UTF-8.
- The terminal decodes output with a mismatched encoding.
- The font lacks glyphs.
- Transport/logs carry corrupted bytes or split mid-multibyte sequence.
- The application chooses its encoding independently of locale.

Verify step by step: **source bytes → program decoding → emitted bytes → terminal decoding/rendering**.

## 7. `LC_COLLATE`: Sort Order Is Not Always Byte Order

`LC_COLLATE` defines locale-based string collation rules in supporting tools/APIs, notably affecting `sort` and some range/regex handling.

### 7.1. A baseline independent of locales beyond `C`

```sh
printf 'b\nA\na\nB\n' | LC_ALL=C sort
```

With `C` on systems using ASCII-compatible encodings for these example characters, byte sorting typically outputs:

```text
A
B
a
b
```

In other language/region locales, uppercase and lowercase letters may group and sort differently. Never assume one sort table is guaranteed across all libc implementations or platforms.

### 7.2. Setting only the collation category

```sh
printf 'b\nA\na\nB\n' | LC_COLLATE=C sort
```

Provided no non-empty `LC_ALL` is set, `sort` can receive `LC_COLLATE=C` for **sorting** while `LC_CTYPE` continues to follow `LANG` or its own override. This has a narrower blast radius than `LC_ALL=C`.

### 7.3. Machine-oriented sorting vs. human-oriented sorting have different goals

| Goal | Typical sensible choice | Things to remember |
| --- | --- | --- |
| Byte-stable pipeline with POSIX tools | `LC_ALL=C sort` or `LC_COLLATE=C` when sufficient | Byte order is not natural language order |
| User-facing display lists | Locale matching users and data | Results may shift across library/OS versions |
| Deterministic cross-platform app sorting | Version-pinned collation algorithm/library | Do not rely solely on `LANG` |
| Binary file comparison | Binary/byte comparison tools | Locale does not change byte equality |

### 7.4. `sort -u` and “uniqueness”

In some implementations, collation rules affect how `sort` compares and equates strings under `-u`. Never treat `sort -u` as a universal enterprise Unicode deduplicator with NFC/NFD normalization rules. If an application needs exact byte-level deduplication or ID uniqueness, define **normalization and comparison** explicitly.

## 8. `LC_TIME`: Weekday/Month Names and Time Formatting

`LC_TIME` can affect weekday names, month names, and date/time patterns in locale-aware utilities. For example:

```sh
LC_TIME=C date '+%A %B %d'
```

`%A` is full weekday name, `%B` is full month name, and `%d` is day of month in common `date` conventions. Under the `C` locale, weekday/month names appear in English per C locale rules.

### 8.1. Changing language without altering the machine clock

Assuming `vi_VN.UTF-8` is installed and no `LC_ALL` overrides it:

```sh
LC_TIME=vi_VN.UTF-8 date '+%A %B'
```

The utility may print weekday/month names per that locale definition. If the locale is not installed, the utility may warn or fail to change output as expected.

**Important:** `LC_TIME` does not change the timezone, system clock, or Unix epoch timestamp. Those belong to **`TZ`, the time zone database, and the application**, separate from how weekday/month names are rendered.

### 8.2. For machine-consumed output, prefer explicit formats

A log or protocol should never rely on locale-dependent month names:

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

On `date` implementations supporting `-u` and these format directives, output uses UTC and a deterministic timestamp shape. `-u` governs timezone, `LC_ALL=C` governs locale: **two distinct responsibilities**.

For critical applications, use well-defined time standards, timezones, and parsers; do not treat short shell patterns as complete timezone engines for all edge cases.

## 9. `LC_NUMERIC`: Decimal Points and Commas in Numbers

Some locale-aware programs/formatting layers print decimals with `.` or `,`, and may use differing digit-grouping conventions. `LC_NUMERIC` controls this convention **if the program consults it**.

### 9.1. When does this cause bugs?

Consider a user-facing report:

```text
English-style:  1234.50
Some locales:   1234,50
```

If a downstream pipeline expects a fixed decimal point, receiving a comma causes misparsing. Conversely, using commas as CSV field delimiters is a **file format rule**, not defined by `LC_NUMERIC` alone.

### 9.2. Inspecting a locale's numeric definition

On systems where `locale` supports `-k`:

```sh
locale -k LC_NUMERIC
```

Depending on implementation, output may list keys like `decimal_point` and `thousands_sep`. `-k` availability and output formatting vary by system; if absent, consult system locale API docs or other tools rather than assuming uniform portability.

### 9.3. Do not assume every `printf` honors the same locale

`printf` may be a shell builtin or an external utility; some implementations format floats via locale, while others follow fixed rules. Runtimes like Python/Java/.NET have their own locale-formatting APIs.

Do not infer from one `printf '%.2f'` test that **every** program on the machine shares identical decimal-point rules. Test the exact utility/runtime your pipeline invokes.

### 9.4. Separate machine parsing from human display

- **Machine protocols:** Pick locale-independent formats, e.g., JSON numbers per JSON grammar with proper parsers.
- **UI:** Format numbers according to user locale after numeric values are validated.
- **Data import:** Determine source format beforehand rather than guessing from the reader host's `LANG`.
- **Testing:** Run tests under differing locales to catch unintended decimal-separator dependencies.

## 10. `LC_MONETARY` and Other Formatting Categories

`LC_MONETARY` supplies currency formatting conventions (currency symbol, separators, symbol placement, negative sign) for supporting libraries/programs. It does not define **exchange rates**, business transaction currency, or accounting rounding rules.

The same monetary value may render differently per user, yet applications must manage **currency codes and arithmetic** independently of locale. Never use a formatted currency string as a data key or calculation operand.

Extended categories such as `LC_PAPER` or `LC_MEASUREMENT` may describe paper sizes or measurement conventions on supporting systems. On minimal images or non-GNU platforms, these categories may not exist. Never treat one Linux distro's `locale` list as a universal standard across all OSes.

## 11. `LC_MESSAGES`, `LANGUAGE`, and Message Languages

`LC_MESSAGES` is the locale category governing selection and formatting of messages in programs using corresponding translation mechanisms.

```sh
LC_MESSAGES=C some-command
```

This is a **syntax pattern**, where `some-command` is a placeholder for an authorized, known utility. With `C`, messages usually revert to the program's source strings (many system tools use English), though not every application emits identical text.

### 11.1. `LANGUAGE` is not a POSIX `LC_*` category

Some software, notably applications using **GNU gettext**, consults `LANGUAGE` for a **priority list of fallback translations**, such as:

```sh
LANGUAGE='vi:en'
export LANGUAGE
```

`vi:en` prioritizes Vietnamese translations before falling back to English under applicable gettext rules. However:

- `LANGUAGE` is an **extension**, not a standard POSIX `LC_*` category.
- Only programs integrating a compatible mechanism consult it.
- The `C`/`POSIX` locale has special exceptions regarding gettext translations.
- Catalog selection via `LANGUAGE` can behave differently from `LC_MESSAGES` locale resolution; do not apply `LC_ALL → LC_MESSAGES → LANG` mechanically to **every translation system**.

### 11.2. Distinguish “which locale?” from “which translation?”

The `LC_ALL`, `LC_MESSAGES`, `LANG` rules resolve the **POSIX program's locale category**. Thereafter, a translation framework (gettext or another library) applies its own catalog lookup rules, potentially including `LANGUAGE`. The two processes are **related yet not identical**.

When diagnosing English output despite `LANG=vi_VN.UTF-8`, ask:

1. Are `LC_ALL` or `LC_MESSAGES` overriding it?
2. Is the Vietnamese locale actually installed/available on the host?
3. Does the app support translations and ship a `vi` catalog?
4. Does the app support `LANGUAGE`, and what is its value?
5. Does the app set language via its own config/flag?
6. Is the message intentionally **untranslated** to keep logs/APIs stable?

Never assume locale is broken simply because a program lacks translations.

## 12. Scoping Locale to a Command, Session, or Child Process

In practical shell usage, knowing the difference between **variable assignment**, **export**, and **per-command assignment** matters just as much as locale precedence rules.

### 12.1. One command: narrowest blast radius

```sh
LC_ALL=C sort input.txt
```

When `sort` executes as an external program, a prefix assignment passes a custom environment **for that invocation alone**, without editing user config files or altering system-wide environment state.

### 12.2. Subshell block: isolate changes without polluting the parent session

```sh
(
  unset LC_ALL
  LANG=C
  LC_TIME=C
  export LANG LC_TIME

  locale
  date '+%A %B'
)
```

Changes inside parentheses `( ... )` occur in a **subshell environment** per POSIX shell semantics. Once the block exits, the parent shell does not retain variable changes made inside.

If an exercise needs a UTF-8 locale, check `locale -a` and substitute an installed name for `LANG=C`. Do not use an assumed name like `vi_VN.UTF-8` if the image lacks it.

### 12.3. Entire interactive session: `export` affects subsequent commands

```sh
# Run only in a demo shell if you intend to change locale for later commands:
LANG=C
export LANG
```

Subsequent child processes typically inherit `LANG=C`. Yet if a non-empty `LC_ALL` remains in the environment, `LANG=C` is still overridden during locale category resolution.

One technical subtlety: some shells update locale rules for **internal builtins/globbing** dynamically when variables change, whereas other behaviors are fixed at process/shell startup. When testing internal shell behavior, launch a **fresh shell** with the target environment to avoid false conclusions.

### 12.4. Child process environment differs from parent shell environment

```sh
LANG=C LC_ALL=C sh -c 'locale'
```

This call affects only the child `sh` process and the `locale` command it spawns. The parent shell **does not change its own variables** just because a child ran with different ones. When a shell rc/profile modifies `LANG`, that is **startup logic inside the child**, not reverse-synchronization of the User/Machine environment.

### 12.5. Clearing an override inside a subshell

When testing `LC_TIME` while the parent shell has `LC_ALL=C`:

```sh
(
  unset LC_ALL
  LC_TIME=C
  export LC_TIME
  date '+%A %B'
)
```

`unset LC_ALL` is not cosmetic: leaving `LC_ALL` non-empty keeps it winning over `LC_TIME` in precedence. To verify a non-`C` locale, confirm that locale is actually installed first.

## 13. Why Did Setting `LANG` Leave `date`/`sort` Unchanged?

Suppose you run:

```sh
LANG=vi_VN.UTF-8
export LANG
date '+%A'
```

yet output still prints English weekday names. Possible hypotheses:

1. `LC_ALL=C` is exported and outranks `LANG`.
2. `LC_TIME=C` is exported and non-empty.
3. Locale `vi_VN.UTF-8` is not installed on the system or uses a different spelling.
4. `date` is an implementation that does not use locale as expected.
5. The command ran on a different process, container, or remote host.
6. The shell/app started before the environment change, or its startup config overwrote it.
7. `LANG` was assigned as a local shell variable without `export` to child processes.
8. Weekday names are intentionally formatted via a fixed format or flag in the application.

### 13.1. Inspect systematically instead of changing everything at once

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
locale -a
locale
```

This snippet is **read-only**. If your terminal accesses sensitive systems, never dump the entire environment; printing only these specific locale variables is usually enough.

### 13.2. Verify baseline behavior with a guaranteed-available locale

```sh
LC_ALL=C date '+%A %B'
```

If `C` behaves as expected while another locale name errors or changes nothing, investigate **locale installation and program behavior** first instead of repeatedly editing global `LANG`.

### 13.3. Precedence depends on category hierarchy, not assignment order

If you run:

```sh
LANG=C
LC_TIME=vi_VN.UTF-8
LC_ALL=C
export LANG LC_TIME LC_ALL
```

`LC_ALL` **still** beats `LC_TIME`, whether `LC_TIME` appeared before or after `LC_ALL` in the script. Never confuse shell statement order with locale-variable precedence rules.

## 14. Missing or Invalid Locales: How to Respond

In small containers or hosts lacking Vietnamese locales, you may see warnings like:

```text
warning: cannot change locale
locale: Cannot set LC_* to default locale
unsupported locale setting
```

Exact messages depend on shell, libc, and application; these are **illustrative symptom patterns**, not exact guaranteed strings.

### 14.1. Non-privileged diagnostics

```sh
locale -a
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
locale charmap
```

If the desired locale is absent from the list, the host does not provide that locale via the active utility. An image may support only `C`/`POSIX`, or also `C.UTF-8`/`C.utf8` depending on implementation.

### 14.2. Does not always mean installing every locale in CI

If an app only needs **byte-stable sorting** or fixed-format logs, scoping `LC_ALL=C` to that step may suffice. If an app requires **locale-based Unicode processing**, it needs a supported runtime/codeset—which may require selecting an image with an appropriate UTF-8 locale or using dedicated APIs.

### 14.3. Locale generation varies across distributions

Tools like `locale-gen`, `localedef`, or locale packages exist on some Linux distros, yet command names, paths, and permissions are not portable. Generating/installing locales is an **OS/image administration operation**, not something a learning script should run on user machines.

For production deployments, put locale requirements into the **Dockerfile, image definition, or managed provisioning**, pin the runtime, and verify inside the actual image.

## 15. How Do `C`, `POSIX`, and `C.UTF-8` Differ?

| Name | Practical meaning | Notes |
| --- | --- | --- |
| `C` | Minimal, usually available locale with traditional POSIX rules | Multibyte handling may differ from UTF-8 locales |
| `POSIX` | Standard-related equivalent to `C` locale under POSIX | Largely aliases `C` behavior |
| `C.UTF-8` or `C.utf8` | C-style locale paired with UTF-8 charmap on supporting systems | Not a mandatory POSIX locale across all hosts |
| `en_US.UTF-8` | US English UTF-8 locale if installed | May have different collation/formatting than `C` |
| `vi_VN.UTF-8` | Vietnamese (Vietnam) UTF-8 locale if installed | Does not guarantee translations in every program |

### 15.1. Why is `LC_ALL=C` common in scripts?

- Prevents collation surprises with `sort`/`comm` across POSIX utilities.
- Keeps diagnostic text from certain tools predictable for log reading.
- Reduces variance in ASCII/byte-oriented matching.
- Available across almost all Unix environments, including minimal images.

**Trade-off:** If a program needs Unicode letter classification, case folding, or localized numeric formats, forcing `C` globally can break intended behavior.

### 15.2. `C.UTF-8` does not guarantee identical collation to `C` everywhere

An environment with `LANG=C.UTF-8` may use UTF-8 as its charmap while retaining many simple `C` conventions. However, **do not assume every category matches `C` byte-order behavior**, or that every host defines `C.UTF-8` identically.

When exact byte order is required for machine data, use `LC_COLLATE=C`/`LC_ALL=C` on the relevant step or a pinned comparator algorithm. When Unicode is required, pick a supported runtime and test against real data.

### 15.3. Unicode normalization is a separate topic

Two visually identical strings—such as an accented letter as a **precomposed code point** vs. **base letter + combining mark**—can have different byte sequences. Choosing `LANG` or `LC_COLLATE` does not automatically normalize data to NFC or NFD.

If an application uses Unicode strings as keys, filenames, or identifiers, define normalization and comparison rules in the **application/data model**, rather than leaving it to locale.

## 16. Where Locales Come From in Logins, Shells, and Programs

A process typically inherits its environment at launch; shell startup files may further adjust it. Sources include:

- System/user session environment initialized at login.
- Terminal emulator, IDE, or launcher configuration.
- Shell profiles such as `~/.profile`, `~/.bash_profile`, `~/.bashrc` depending on shell mode.
- Variable assignments inside scripts or commands themselves.
- Runtime/service managers such as systemd, cron, SSH, CI/CD, containers.
- Application-specific config files or CLI flags.

### 16.1. Interactive shells differ from non-interactive scripts

A developer may have `export LANG=vi_VN.UTF-8` in `~/.bashrc`, yet CI running `bash ./job.sh` non-interactively typically **does not source that rc file**. Thus `LANG` can differ even on the same machine and user account.

A core lesson of the runtime/shell module is: **never let scripts depend implicitly on interactive user profiles**. Declare any locale variables affecting output in the job definition or on the commands needing them.

### 16.2. Only exported variables enter a child's environment

```sh
LANG=C
sh -c 'printf "LANG=%s\n" "${LANG-unset}"'
```

If `LANG` is not exported from the current shell (or was previously exported), the result can vary. To **guarantee** the child sees `LANG=C` from the command itself:

```sh
LANG=C sh -c 'printf "LANG=%s\n" "${LANG-unset}"'
```

Prefix assignment on the command is clearer and independent of prior shell state.

### 16.3. Editing a profile file does not update already-running processes

If you edit a profile file while a **process is already running**, existing scripts/programs do not reload it automatically. Identify the startup mode and whether that profile is actually sourced when spawning new processes.

Even if sourced, subsequent `LC_ALL`/`LC_*` overrides or launcher configs can alter the final value, so verify inside the executing process.

## 17. Locales in CI, Cron, Services, and Containers

| Environment | Why locale differs from a personal terminal | Reliable design |
| --- | --- | --- |
| CI runner | Image/agent and job env, not necessarily a login shell | Declare required locale/encoding in job config |
| Cron | Often minimal environment; non-interactive shell | Do not rely on `~/.bashrc`; set per command |
| systemd service | Environment supplied by service manager/unit | Define service locale explicitly rather than inferring from terminal |
| Container | Base image may lack multi-language locales | Inspect `locale -a` in image and pin setup |
| SSH command | Client/server may or may not forward `LANG`/`LC_*` | Verify inside actual remote process |
| IDE task | Task runner may skip interactive shell/profile | Inspect task config and effective environment |

### 17.1. Example setting locale for a CI step

```sh
# Command to run in a job when input data exists:
LC_ALL=C sort input.txt > sorted.txt
```

This example **writes** `sorted.txt`; run only in authorized test environments with clear overwrite rules. If the job has other Unicode-processing steps, do not apply `LC_ALL=C` across the entire pipeline solely to stabilize one sort.

### 17.2. Minimal containers and charmap

A container may run with `LANG=C` due to image defaults or missing UTF-8 locales. An application expecting UTF-8 may see altered decoding or regex behavior. Sometimes the fix is **explicit application encoding configuration**; other times it is selecting an image with a UTF-8 locale—verify against the real runtime.

### 17.3. systemd and cron use their own config formats

Lines like:

```text
LANG=C.UTF-8
LC_TIME=C
```

may appear in certain config files, yet **systemd `Environment=`/`EnvironmentFile=`, crontabs, and shell scripts parse differently**. Never blindly `source` a service's `EnvironmentFile` or copy identical syntax across formats without checking parser rules.

## 18. SSH and `sudo`: Locales Can Be Filtered Across Process Boundaries

A command executed over SSH or under another user privilege **does not automatically inherit the originating terminal's locale**.

### 18.1. SSH forwards variables per client/server policy

Some OpenSSH configurations use `SendEnv` (client) and `AcceptEnv` (server) to pass `LANG` or `LC_*`. However, the server may reject them, remote login profiles may overwrite them, and the forwarded locale name **may not exist on the remote host**.

```sh
# Illustrative only; use with authorized hosts:
# ssh trusted-host 'printf "LANG=%s LC_ALL=%s\n" "$LANG" "$LC_ALL"'
```

When invoking over SSH, command strings pass through both local and remote shell quoting layers. Never interpolate untrusted user input into remote shell strings.

### 18.2. `sudo` may sanitize the environment

`sudo` policies commonly restrict which environment variables survive identity switches. A command run directly with `LANG=vi_VN.UTF-8` can differ from the same command under `sudo`. Never treat `sudo -E` as a casual “locale fix”, as it carries security implications and depends on policy.

**Rule:** For privileged jobs, configure locale via the **authorized** service/runner mechanism and verify inside the target process—not merely in the user's terminal.

## 19. Encoding, Locale, and Terminal Are Separate Layers

`LANG=vi_VN.UTF-8` **is not a command to convert all files into UTF-8**.

```text
File/socket/pipe: source byte sequence
          |
          v
Reader program: selects encoding to decode
          |
          v
Processing program: locale / data / business logic
          |
          v
Writer program: selects encoding for output bytes
          |
          v
Terminal / file consumer: decodes bytes and renders/parses
```

If one layer uses a mismatched encoding, the result can be the replacement character `�` or a garbled string. `LC_CTYPE` can affect character-handling APIs, but it does not force every application to **guess a file's encoding correctly**.

### 19.1. Distinguishing charset and font

- **Encoding/charmap:** mapping between characters and bytes.
- **Unicode:** system of code points and related rules.
- **Font:** glyphs displayed by the terminal.
- **Locale:** language/region conventions, collation, and how characters are interpreted in supported APIs.

A terminal that renders Vietnamese cleanly does not guarantee that output redirected to a file is UTF-8; a UTF-8 file does not guarantee that a program reads it as UTF-8.

### 19.2. When actual encoding conversion is needed

Use a supported transcoder such as `iconv` or the application's encoding library **with verified source/target encodings**. Setting `LC_ALL=C` does not convert data from Windows-1258 to UTF-8. Test on a copy and verify the output before processing important files.

### 19.3. Unicode normalization does not happen automatically

Two visually identical strings can still consist of different code points (precomposed vs. combining marks). Locale does not automatically guarantee NFC/NFD for every file or filename; if an application needs stable Unicode string keys, it must define a normalization/comparison policy **in the data model**.

## 20. CMD/PowerShell on Windows Differ from POSIX Locales

On Windows, CMD and PowerShell use Windows, .NET, and application formatting/encoding mechanisms. Do not assume that `LANG` or `LC_ALL` controls every cmdlet the way POSIX utilities work on Linux.

### 20.1. PowerShell can read the variables, but that does not mean it uses them

```powershell
$env:LANG
$env:LC_ALL
$env:LC_TIME
```

These are **environment variables**, not proof that PowerShell/.NET is using POSIX categories to format data.

### 20.2. PowerShell/.NET culture

```powershell
Get-Culture
Get-UICulture
$PSCulture
$PSUICulture
```

These values relate to PowerShell/.NET culture/UI culture and may be determined by the OS/runtime/host. They are **not required to be copies of `LANG` or `LC_ALL`**. A .NET application may format numbers by culture, while a POSIX utility inside WSL relies on its own POSIX locale.

### 20.3. Console code page in CMD

```bat
chcp
```

`chcp` normally prints the active console code page. `chcp 65001` can change the code page per Windows mechanisms on a suitable console, but it **does not automatically convert file encodings**, does not guarantee every child executable uses UTF-8, and is not equivalent to setting `LC_CTYPE=UTF-8`.

PowerShell 5.1, PowerShell 7+, Windows Terminal, and native applications may choose different input/output encodings. When mojibake appears, inspect **writer, output bytes, reader, and console** rather than tweaking only `LANG` or `chcp`.

### 20.4. WSL and Git Bash have their own runtimes

WSL Bash runs a Linux environment where `LANG`/`LC_*` are generally respected by POSIX tools. Git Bash/MSYS uses a runtime layer on Windows and has its own environment/encoding rules. A Windows Terminal tab running WSL does not automatically share a full locale with the PowerShell tab next to it.

## 21. Designing Stable Scripts While Handling Unicode Correctly

| Task | Primary need | How to choose |
| --- | --- | --- |
| Byte-order `sort`/`comm` | Deterministic result | `LC_COLLATE=C` or `LC_ALL=C` only at the needed step |
| User-facing day/month names | Localized interface | Appropriate `LC_TIME` if the program supports it |
| Log timestamps | Deterministic format/timezone | Standard formatter and explicit UTC/offset |
| Regex on Unicode letters | Meaningful character classes | UTF-8 runtime/locale and Unicode APIs |
| JSON or machine-readable protocols | Fixed syntax/encoding | Standard encoder/parser, never parse UI text |
| Currency formatting | Display convention and currency | Formatting API with explicit currency code |
| Choosing UI language | Actual message catalog | `LC_MESSAGES`, `LANGUAGE`, or the corresponding framework |

### 21.1. Change locale only for the step that needs it

```sh
# Run only when input/output are authorized test files:
LC_ALL=C sort input.txt > output-sorted.txt

# Human-facing display in current environment:
date '+%A'

# Deterministic UTC timestamp:
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

The `sort` example **overwrites** `output-sorted.txt` if it already exists. Never export `LC_ALL=C` for an entire session just because one sort step needs byte order.

### 21.2. Do not parse human-readable messages as an API

```sh
# NOT recommended:
# mytool status | grep 'Success'
```

Message text can vary by locale, translation, and tool version. Prefer exit statuses, JSON/structured output, or machine-readable interfaces. If forced to parse text, pin locale/version **for that command**, document the fragility, and handle errors.

### 21.3. `LC_ALL=C` does not prevent command injection

The C locale does not mitigate path traversal, Unicode confusables, command injection, or filenames containing newlines. Scripts must still quote arguments like `"$file"`, separate data from code, validate inputs, and run with least privilege.

## 22. Locale Troubleshooting Table

| Symptom | Causes to check | How to differentiate |
| --- | --- | --- |
| `LANG` is Vietnamese, `date` still English | `LC_ALL`/`LC_TIME` override; locale not installed | Read all three variables and `locale -a` |
| `sort` differs between CI and dev laptop | `LC_COLLATE` differs | Compare locale in the exact executing process |
| `grep` misses accented letters | `LC_CTYPE`, regex engine, input encoding | Inspect bytes and charmap |
| Decimal separator changes | `LC_NUMERIC` or custom formatter | Check category and tool behavior |
| Messages stay English | No translation, `LC_MESSAGES`, or `LANGUAGE` | Check framework/catalog availability |
| Container warns unsupported locale | Locale name not installed | Check `locale -a` in image |
| Terminal shows `�` | Byte decoding/font/encoding mismatch | Compare raw bytes against reader |
| SSH command differs from local | Environment filtering, remote profile | Check locale inside remote process |
| `sudo` differs from regular user | Env filtering policy and user account | Check authorized policy |
| PowerShell differs from Bash in WSL | .NET culture vs. POSIX locale | `Get-Culture` vs. `locale` |
| Forcing `LC_ALL=C` fixes sort yet breaks regex | `LC_CTYPE` overridden too broadly | Narrow to `LC_COLLATE=C` when sufficient |
| Cron/CI differs from terminal | Startup profiles skipped, different env | Measure directly inside runner/job |

### 22.1. Investigate at the right layer

1. Record process, host, shell, and **the exact tool producing output**.
2. Distinguish **language**, **formatting**, **collation**, and **byte encoding** failures.
3. Read `LANG`, `LC_ALL`, and relevant `LC_<category>` inside that process.
4. Verify locale names with `locale -a` on the actual OS/container.
5. Check `locale charmap` if character/encoding bugs appear.
6. Reproduce with `C` scoped to the command if appropriate as a baseline test.
7. Resolve `LC_ALL` overrides before testing an individual category.
8. Check whether the program honors POSIX locale or uses its own API.
9. For Unicode data, verify input/output bytes and parser encoding.
10. Fix at the right layer and re-verify inside the real runtime.

### 22.2. Separate observations from hypotheses

```text
Observed:
  CI: LC_ALL=C
  Developer: LANG=vi_VN.UTF-8
  sort results differ

Hypothesis:
  Collation locale differs.

Candidate:
  Use LC_COLLATE=C only for this deterministic sort.

Validation:
  Compare exact output bytes in both environments.
```

Never infer from a single environment variable that all tools behave identically; the postcondition is **the actual verified output of the target step**.

## 23. Testing Precedence Without Installing New Locales

The `C` locale is almost universally present, making it ideal for testing **precedence mechanics**. To compare two real human languages, select locales listed by `locale -a`.

### 23.1. `LANG` alone

```sh
(
  unset LC_ALL LC_TIME
  LANG=C
  export LANG
  locale
)
```

The time category has neither `LC_ALL` nor `LC_TIME`, so it takes `LANG=C`. Other categories may still be influenced by their own `LC_*` variables.

### 23.2. Specific `LC_TIME` wins over `LANG`

```sh
(
  unset LC_ALL
  LANG=C
  LC_TIME=C
  export LANG LC_TIME
  locale
)
```

In this demo both are `C`, so weekday names look identical. Still, **category resolution logic** prefers `LC_TIME`. On a host with other locales installed, substitute an `LC_TIME` name verified by `locale -a` and compare.

### 23.3. `LC_ALL` holds highest precedence

```sh
(
  LC_ALL=C
  LC_TIME=C
  LANG=C
  export LC_ALL LC_TIME LANG
  locale
)
```

`LC_ALL=C` sets the locale for every category under POSIX rules. Substituting another supported value for `LC_TIME` below it will not beat `LC_ALL`.

### 23.4. Empty string does not block fallback

```sh
(
  unset LC_ALL
  LC_TIME=''
  LANG=C
  export LC_TIME LANG
  locale
)
```

Because `LC_TIME` is empty, fallback `LANG=C` applies. Unset and empty values may behave differently in custom env-reading APIs, yet in POSIX locale resolution neither provides a value at that tier.

### 23.5. None of the three variables set

```sh
(
  unset LC_ALL LC_TIME LANG
  locale
)
```

For the time category, precedence resolves to `C`/`POSIX`. For other categories, inspect their corresponding `LC_<category>` variables instead of assuming every category shares the exact same fallback state.

**Why use `( ... )`?** To confine assignments and `unset` to a subshell without altering the main session. Subshells **do not isolate filesystem or network access**; these examples run only read-only informational commands.

## 24. Cause-Based Remediation Playbook

1. Identify whether the bug is **messages**, **sorting**, **dates**, **number formatting**, or **encoding**.
2. Identify which command, shell, and process/container generates the output.
3. Read `LANG`, `LC_ALL`, and the relevant `LC_<category>` directly in that process.
4. Check `locale -a` when the platform provides it; never assume locale names exist.
5. Apply **`LC_ALL` → category → `LANG` → `C`** precedence.
6. If characters break, inspect charmap and **data byte encodings**.
7. Distinguish POSIX-locale programs from .NET cultures, Windows code pages, or app libraries.
8. Test overrides **for a single command** or in a subshell, never machine-wide.
9. Test missing locales, missing translations, non-ASCII inputs, and non-TTY execution.
10. Verify postconditions on the **real runner/host**, not solely on a developer terminal.

| Need | Usually appropriate fix scope |
| --- | --- |
| Byte-stable sort | `LC_COLLATE=C` scoped to the sort step |
| Utility needing stable human text output | Scoped locale for that utility; prefer structured APIs |
| Container missing a required UTF-8 locale | Versioned image/runtime provisioning |
| User terminal needing localized UI | Session/app config; do not enforce onto CI |
| Language-independent log timestamps | Standard format, explicit timezone, proper parser |
| PowerShell vs. WSL formatting discrepancies | Specify .NET culture vs. POSIX locale per runtime |

Avoid editing `/etc/locale.conf`, `/etc/default/locale`, Registry, other users' profiles, or installing locale packages on production hosts just to observe precedence.

## 25. Practice Exercises with Answers

**Principle:** Examples are read-only or alter environment only inside a child process/subshell. Do not alter machine-wide locales or other users' profiles. Non-`C` locale names represent hypothetical installed locales on a host.

### Exercise A — All three variables set

```text
LANG=en_US.UTF-8
LC_TIME=vi_VN.UTF-8
LC_ALL=C
```

**Answer:** The time category resolves to `C` because `LC_ALL` has the highest precedence.

### Exercise B — No `LC_ALL`

```text
LANG=en_US.UTF-8
LC_TIME=vi_VN.UTF-8
LC_ALL=(unset)
```

**Answer:** The time category selects `vi_VN.UTF-8` if installed; other categories can still fall back to `LANG`.

### Exercise C — Empty `LC_TIME`

```text
LANG=en_US.UTF-8
LC_TIME=""
LC_ALL=(unset)
```

**Answer:** The time category uses `LANG=en_US.UTF-8` because an empty string does not block fallback.

### Exercise D — None of the three set

```text
LANG=(unset)
LC_TIME=(unset)
LC_ALL=(unset)
```

**Answer:** The time category falls back to `C`/`POSIX`; there is not enough information to determine all other categories if their `LC_*` variables could still be set.

### Exercise E — Byte-stable sort

```sh
LC_COLLATE=C sort input.txt
```

**Answer:** Provided `LC_ALL` does not override it, only the collation category is fixed to `C` for `sort`. Other categories can still follow `LANG` or individual `LC_*` variables.

### Exercise F — Why did changing `LC_TIME` have no effect?

```sh
LC_TIME=vi_VN.UTF-8 date '+%A'
```

**Given:** The parent shell already exported `LC_ALL=C`.

**Answer:** `LC_ALL` beats `LC_TIME`. Remove the `LC_ALL` override within the test scope before testing the time category.

### Exercise G — Can messages and numeric differ?

```text
LANG=vi_VN.UTF-8
LC_MESSAGES=en_US.UTF-8
LC_NUMERIC=C
LC_ALL=(unset)
```

**Answer:** Messages resolves to `en_US.UTF-8`, numeric resolves to `C`, and remaining categories can fall back to `LANG`. Programs must still support the respective locales.

### Exercise H — What does `locale -a` check?

```sh
locale -a
```

**Answer:** Currently available locales per system/utility. Never assume arbitrary `xx_YY.UTF-8` names are pre-installed.

### Exercise I — Does `locale charmap` prove a file is UTF-8?

```sh
locale charmap
```

**Answer:** No. It reflects the charmap of the utility's effective locale, not the byte encoding of files on disk.

### Exercise J — Does changing `LANG` automatically translate programs?

**Answer:** No. A tool must ship translation catalogs and integrate localization support; many programs hardcode messages or use app-specific language settings.

### Exercise K — `LC_ALL=C` on the wrong side of a pipeline

```sh
LC_ALL=C printf 'b\nA\n' | sort
```

**Answer:** The assignment applies only to `printf` on the **left**, not to `sort` on the right. To sort under `C`, write:

```sh
printf 'b\nA\n' | LC_ALL=C sort
```

### Exercise L — Is `LANGUAGE=vi:en` a POSIX category?

**Answer:** No. It is a translation-priority mechanism supported by applications such as GNU gettext; it does not apply to all software or affect `LC_NUMERIC`/`LC_TIME` resolution.

### Exercise M — Does `LC_COLLATE=C` change the timezone?

**Answer:** No. It governs collation; timezones are handled separately via `TZ`/OS/app. `LC_TIME` likewise controls date/time presentation rather than changing the system clock.

### Exercise N — Does `LC_NUMERIC` change JSON grammar?

**Answer:** No. JSON defines locale-independent numeric grammar. A compliant encoder should never emit JSON with decimal commas just because a user's locale changed.

### Exercise O — Is `C.UTF-8` present on every Unix?

**Answer:** No. `C`/`POSIX` are the portable baseline; `C.UTF-8` is implementation-specific—check `locale -a`.

### Exercise P — Does `C.UTF-8` always sort identically to `C`?

**Answer:** Cannot be assumed across all implementations. When byte-ordered sorting is required, pick `LC_COLLATE=C` or define an explicit comparator.

### Exercise Q — Why can changing `LC_CTYPE` change regex matching?

```sh
grep '[[:alpha:]]' input.txt
```

**Answer:** `[:alpha:]` can depend on locale character classification and the regex engine. Applications handling accented letters need compatible encoding and locale settings.

### Exercise R — If `LANG=C` is exported, will a child definitely inherit it?

**Answer:** Usually yes if spawned with inherited environment and no launcher overrides. However, `LC_ALL` or specific category variables may also be exported and outrank `LANG` during locale resolution.

### Exercise S — Does `LC_TIME=C` modify a UTF-8 file?

**Answer:** No. It alters the time-formatting locale rules used by programs, without transcoding file bytes.

### Exercise T — Do interactive Bash and cron share the same `LANG`?

**Answer:** Do not assume so. Cron runs with a different environment and startup sequence; inspect values inside the actual job and declare requirements explicitly.

### Exercise U — SSH sends locale, yet remote doesn't use it

**Answer:** Check client (`SendEnv`), server (`AcceptEnv`), remote startup configs, and installed locales on the remote host. Never infer remote locale from the local terminal.

### Exercise V — `sudo` drops `LC_TIME`

**Answer:** Environment-filtering policies may strip variables. Configure locale at the authorized job/service layer rather than bypassing policy to preserve the entire environment.

### Exercise W — Container only has `C` and `POSIX`

**Answer:** `vi_VN.UTF-8` is unavailable. Check the image; if the app truly needs a specific UTF-8 locale, select or configure an image providing it through deployment provisioning.

### Exercise X — Vietnamese prints `�` even though `LANG` looks right

**Answer:** Source bytes, decoder, output encoding, or terminal may still disagree. A valid `LANG` does not prove the entire byte path is UTF-8.

### Exercise Y — PowerShell on Windows with `LANG` set

```powershell
$env:LANG = 'vi_VN.UTF-8'
Get-Culture
```

**Answer:** Does not guarantee `Get-Culture` changes accordingly. .NET/PowerShell cultures and POSIX environment locales are distinct mechanisms.

### Exercise Z — Does `chcp 65001` convert a Windows-1258 file to UTF-8?

**Answer:** No. Console code pages do not transcode existing files; determine the source encoding and use an appropriate converter/reader.

### Exercise AA — Same locale, yet app formats dates differently

**Answer:** The app may use custom options, framework date formatting, or a fixed protocol. Inspect the implementation, not just `LANG`.

### Exercise AB — `LC_ALL=C` stabilizes sort yet alters Unicode handling

**Answer:** `C` affects `LC_CTYPE` too. Scope `LC_COLLATE=C` to sorting alone when sufficient, keeping Unicode-processing steps in their proper environment.

### Exercise AC — Can status be determined from message text?

```sh
# Not recommended:
# mytool status | grep 'Success'
```

**Answer:** Text may be translated by locale. Use exit status or structured program output. If unavoidable, pin format/locale and test failure modes thoroughly.

### Exercise AD — Most reliable way to resolve locale discrepancies?

**Answer:** Capture evidence in the executing process → read `LC_ALL`, category, `LANG` → verify installed locales → separate encoding from formatting → apply the **narrowest-scope** fix → verify output and exit codes in the real runner.

## 26. Self-Check Questions

1. **What is a locale?** A set of linguistic/regional conventions a program can use for processing and display.
2. **Does locale automatically convert a file's encoding?** No.
3. **What is `LANG`'s role?** Fallback value for categories not individually overridden.
4. **What precedence does `LC_ALL` hold?** Highest in POSIX locale category resolution.
5. **Which area does `LC_TIME` affect?** Date/time formatting and weekday/month names.
6. **What does `LC_NUMERIC` relate to?** Decimal separators and number representation in supporting tools.
7. **What is `LC_COLLATE` for?** String collation/sorting rules.
8. **What does `LC_CTYPE` affect?** Charmap and character classification in supporting APIs.
9. **What does `LC_MESSAGES` relate to?** Message locale in programs supporting translations.
10. **Is `LC_MONETARY` an exchange rate?** No, it governs currency formatting.
11. **If `LC_ALL=C` and `LC_TIME=vi_VN.UTF-8` are both set, which wins?** `LC_ALL`.
12. **If `LC_ALL` is unset, `LC_TIME` is set, and `LANG` is set, which wins for time?** `LC_TIME`.
13. **What happens if `LC_TIME` is empty?** Falls back to `LANG`, though a non-empty `LC_ALL` still wins.
14. **If no relevant locale variables are set, what is the fallback?** `C`/`POSIX`.
15. **Is `LC_ALL` an independent category with its own formatting data?** No; it overrides categories.
16. **Is `vi_VN.UTF-8` guaranteed to be installed everywhere?** No; verify with `locale -a`.
17. **Is `C.UTF-8` a mandatory POSIX locale name?** No.
18. **Do `C` and `C.UTF-8` match across every category?** Never assume so.
19. **What does `locale` report?** Active locale settings/categories per utility/platform.
20. **What does `locale -a` report?** Locales known/installed on the system/utility.
21. **Does `locale charmap` prove a file's encoding?** No.
22. **Is `locale -k LC_NUMERIC` uniformly portable?** No; check the implementation.
23. **How do you set locale for a single command?** E.g., `LC_ALL=C sort file`.
24. **Does setting `LC_ALL=C` before the first command in a pipeline affect downstream commands?** Not automatically.
25. **What does `export LANG` do?** Exports the value into child process environments per shell rules.
26. **Does changing a variable inside a subshell affect the parent shell?** Normally no.
27. **Is `LC_ALL=C` safe for all Unicode processing?** No; it can change `LC_CTYPE`.
28. **Can regex `[[:alpha:]]` depend on locale?** Yes, depending on utility and regex engine.
29. **Does `LC_TIME` automatically change the timezone?** No; `TZ`/OS/app is a separate layer.
30. **Is `LANGUAGE` a POSIX `LC_*` category?** No; it is an extension used by translation frameworks such as GNU gettext.
31. **Does `LANG=vi_VN.UTF-8` guarantee Vietnamese translations?** No; tools need catalogs and localization support.
32. **Does `sort -u` automatically perform Unicode NFC/NFD normalization?** It cannot be treated as a general normalization tool.
33. **Does SSH guarantee forwarding `LANG`/`LC_*` to the server?** No; depends on configuration.
34. **Can `sudo` strip `LC_ALL`?** Yes, depending on environment policy.
35. **Must CI source a developer's `~/.bashrc`?** Never assume so.
36. **Must PowerShell's `Get-Culture` match `$env:LANG`?** No.
37. **Does `chcp` in CMD share the same mechanism as `LC_CTYPE`?** No.
38. **Why avoid parsing `Success` output as a protocol?** Text can change by locale or version.
39. **Does using `LC_ALL=C` replace quoting filenames?** No.
40. **What is the reliable principle for fixing locale issues?** Measure in the actual runtime, separate category/encoding, fix at minimal scope, and verify postconditions.

## 27. Checklist for Safe, Verifiable Locale Configuration

### 27.1. Inspecting the right configuration layer

- [ ] Identified the **shell/interpreter, process, host/container, and OS** running the command?
- [ ] Distinguished locale from file encoding and terminal rendering?
- [ ] Recognized `LANG` as fallback, not the highest override?
- [ ] Recognized that non-empty `LC_ALL` beats individual categories and `LANG`?
- [ ] Checked the exact `LC_<category>` for the task rather than treating all variables identically?
- [ ] Understood that an empty category does not block POSIX fallback?
- [ ] Verified whether shell variables are **exported** to child processes?
- [ ] Used `locale -a` to confirm locale availability when the utility exists?
- [ ] Used `locale charmap` appropriately without confusing it with file encoding?
- [ ] Distinguished standard POSIX categories from platform-specific `LC_*` extensions?
- [ ] Checked that `LANGUAGE` applies only where the application/framework supports it?
- [ ] Avoided claiming every program automatically follows environment locales?

### 27.2. Stabilizing output without breaking Unicode

- [ ] Decided which output is **human-facing** and which is a **machine-readable protocol**?
- [ ] Scoped locale settings only to **necessary steps**, avoiding global `LC_ALL=C`?
- [ ] For sorting, distinguished `LC_COLLATE=C` from overriding all categories?
- [ ] For regex/Unicode, verified both `LC_CTYPE` and input encoding?
- [ ] For dates/times, separated `LC_TIME` from `TZ` and data timezones?
- [ ] For numbers, verified whether the formatter actually honors `LC_NUMERIC`?
- [ ] For currency, kept currency codes and arithmetic independent of locale?
- [ ] For JSON/CSV/logs, specified format, encoding, and parser per protocol?
- [ ] Avoided parsing potentially translated message text when structured APIs exist?
- [ ] Identified Unicode strings needing normalization when used as keys or comparisons?
- [ ] Avoided treating the `C` locale as a substitute for quoting/validating/sanitizing inputs?

### 27.3. Deploying across shells, CI, and OSes

- [ ] Tested commands in both interactive and non-interactive environments where relevant?
- [ ] Avoided relying on personal profiles/aliases to supply locales in CI?
- [ ] Verified `LC_ALL`/categories inside the **actual CI/container runtime**?
- [ ] Confirmed whether the base image includes the desired UTF-8 locale?
- [ ] Checked cron/systemd configurations per their own parser rules?
- [ ] Verified locale on the remote host rather than checking only the local SSH client?
- [ ] Accounted for environment filtering policies in `sudo` or service managers?
- [ ] Recognized that PowerShell/.NET cultures are not identical to POSIX locales?
- [ ] Recognized that CMD `chcp` is not `LC_CTYPE` and does not transcode existing files?
- [ ] Distinguished WSL/Git Bash/Windows PowerShell runtimes when comparing behavior?
- [ ] Avoided modifying system-wide locale files or Registry for single-command tests?

### 27.4. Verifying results

- [ ] Tested with **sample inputs** covering both ASCII and non-ASCII characters?
- [ ] Tested with `C` locale as a deterministic control baseline when needed?
- [ ] Tested scenarios where category overrides are blocked by `LC_ALL`?
- [ ] Tested missing-locale behavior and handled errors cleanly?
- [ ] Checked output bytes when investigating encoding, not just screen visuals?
- [ ] Checked exit status, stderr, and stdout format after changes?
- [ ] Recorded exact tools/versions/runtimes for cross-machine reproduction?
- [ ] Separated **observations** from causal hypotheses?
- [ ] Kept a way to restore environment state if testing in a live shell?
- [ ] Maintained least privilege and avoided exposing secrets in diagnostic logs?

**Key takeaway:** `LANG` supplies the default locale, `LC_<category>` overrides individual categories, and a non-empty `LC_ALL` overrides **every category** under POSIX rules: **`LC_ALL → LC_<category> → LANG → C/POSIX`**. These variables can alter collation, character classification, dates, numbers, or messages, yet **do not alter file bytes, guarantee translations, or apply uniformly across every runtime**. Scope locales as narrowly as possible, verify installed locale names, distinguish POSIX locales from Windows cultures/code pages, and always verify results inside the actual executing process/CI/container.
