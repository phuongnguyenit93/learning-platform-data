# `--key=value` and `--key value` Forms Depending on the Active Parser

When invoking a Spring Shell command, named options are commonly written as `--key=value` or `--key value`. Both forms can pass the same value, yet they produce different token sequences and depend on the parsing rules of the parser receiving the command line.

To choose the right syntax, you need to understand how the parser separates option names and values, how quotes protect whitespace, what happens when values start with a hyphen, and how the framework converts tokens into Java parameters. Do not treat the two forms as universally interchangeable across every CLI or every version.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the token structure of `--key=value` and `--key value`.
- Choose the appropriate syntax for your option types and application parser.
- Pass values containing spaces, `=` signs, hyphens, or empty strings unambiguously.
- Distinguish an omitted option, a missing value, and an empty value.
- Identify syntax errors, conversion errors, and validation errors.
- Test syntax against the actual parser of the Spring Shell version in use.

## 1. Named options consist of a key and a value

A command can accept data through positional arguments and named options. Positional arguments are identified by their order of appearance; named options are identified by a key, usually prefixed with `--`.

Example of a report export command:

```text
report export --format csv --output report.csv
```

In this example, `report export` is the command name, `--format` and `--output` are the keys, and `csv` and `report.csv` are the corresponding values.

Some parsers also accept attaching the value directly after the key:

```text
report export --format=csv --output=report.csv
```

In this form, `=` separates the key and value within the same token. The space-separated form places the key and value in two adjacent tokens. Both aim to pass a value to a declared option, but how the parser recognizes them must be confirmed for the specific version and configuration.

## 2. The `--key=value` form

With the attached syntax, the option name and value reside in the same text token:

```text
--format=csv
--limit=100
--output=build/reports/monthly.csv
```

Conceptually, the parser receives the token `--format=csv`, recognizes the key `format`, and takes `csv` as the value. This form makes the boundary between key and value explicit, especially when a value might be mistaken for another option.

Full example:

```text
report export --format=csv --limit=100 --output=build/reports/monthly.csv
```

Common advantages:

- Each option and value are bound together in one token.
- Easy to read when multiple options appear consecutively.
- Less ambiguous when a value begins with `-`.
- Convenient when generating command lines from configurations or templates, if the parser supports this form.

Note that the first `=` after the key is typically the separator; subsequent `=` characters can belong to the value. For example, a URL with a query string:

```text
--url=https://example.test/search?q=spring&sort=name
```

The parser must split at the separator between key and value and preserve the rest of the URL as the value. Test your actual parser if the application receives strings containing multiple `=` characters.

## 3. The `--key value` form

With the separated syntax, the key and value are two adjacent tokens:

```text
--format csv
--limit 100
--output build/reports/monthly.csv
```

The parser reads `--format`, then takes the next token `csv` as the value if that option is declared to require a value.

Full example:

```text
report export --format csv --limit 100 --output build/reports/monthly.csv
```

Common advantages:

- Readable for users already familiar with OS CLIs.
- Visually separates the key and value.
- Integrates easily with some command-line generation tools that emit individual arguments.

The main risk is that the parser must determine whether the next token is a value or a new option. For an option requiring a value, if a user forgets the value and writes another key next, the parser may report a missing value or misinterpret it depending on its rules.

Potentially confusing example:

```text
report export --format --output report.csv
```

If `--format` requires a value, the token `--output` is not a valid format value. The parser may report that `--format` is missing a value, or report a conversion error depending on the implementation. Do not rely on guesswork; write the full value or use `--format=csv`.

## 4. Comparing the two syntax forms

| Criterion | `--key=value` | `--key value` |
|---|---|---|
| Token structure | Key and value attached in one token | Key and value as two tokens |
| Boundary | `=` character | Whitespace / next token |
| Value starting with `-` | Less ambiguous | May be mistaken for a new option |
| Value containing spaces | Requires appropriate quoting rules | Requires quoting the value into one token |
| Missing value | Usually sees the key with `=` and an empty value part | Parser must decide whether the next token is a value |
| Compatibility | Depends on whether the parser supports attached form | Depends on whether the parser supports separated form |

If your application's parser supports both forms for a single-valued option, they are usually equivalent in meaning:

```text
customer find --status=active
customer find --status active
```

In both cases, the goal is to pass `active` to the `status` option. However, verify the parser and command metadata rather than assuming every option or every data type behaves identically.

## 5. Quotes and values containing spaces

Whitespace typically marks token boundaries. If a value contains spaces, enclose it in quotes according to the environment's tokenizer rules.

Two common forms:

```text
report export --file-name="monthly sales report.csv"
report export --file-name "monthly sales report.csv"
```

In both examples, the goal is to pass a single value:

```text
monthly sales report.csv
```

If quotes are omitted:

```text
report export --file-name monthly sales report.csv
```

the parser may take only `monthly` as the value and treat `sales` and `report.csv` as extra tokens or other arguments. The outcome depends on the command's grammar.

### 5.1. Single quotes and double quotes

Some tokenizers support both single and double quotes:

```text
--message="hello from Spring Shell"
--message='hello from Spring Shell'
```

However, handling of escapes, nested quotes, and special characters can differ. Follow the rules supported by your current parser and test strings with inner quotes.

### 5.2. At which layer are quotes processed?

When entering a command at the Spring Shell prompt, the text line goes through the application's line reader and tokenizer/parser. When running the application from PowerShell or Bash, the OS shell has its own quoting rules for the launch command and arguments passed to the Java process.

These two layers can both appear in one workflow, yet they are not the same parser. For example, quotes around a JAR path in a PowerShell command only serve PowerShell; quotes around a value entered at the Spring Shell prompt are processed by the application's parser.

## 6. Values starting with a hyphen

A value may start with `-`, such as a Git branch name, a negative number string, or a search pattern:

```text
--pattern -draft
--offset -10
--name --legacy
```

With the separated syntax, the parser might mistake a token starting with `-` for the next option. If the parser supports the attached form, you can write it unambiguously:

```text
--pattern=-draft
--offset=-10
--name=--legacy
```

This is a practical reason to prefer `--key=value` when a value has an option-like prefix. If the parser does not support the attached form, consult the parser's syntax documentation for escaping or passing special tokens.

Do not blindly add quotes expecting them to always solve the issue. Some tokenizers strip quotes before the parser evaluates options; in that case the token may still start with `-`. Check the actual tokenization result.

## 7. Values containing `=` or special characters

A value can contain `=` characters that are not option separators:

```text
--expression=a=b=c
--url=https://example.test/path?mode=fast&sort=name
```

With `--key=value`, a compliant parser usually splits on the first separator `=` and keeps the remainder as the value. If a parser or preprocessing layer behaves differently, verify with sample-value tests.

Characters such as `&`, `;`, `$`, `*`, and `|` also have special meaning in some OS shells. When typed at the Spring Shell prompt, their meaning is decided by the application's tokenizer/parser. When passing the whole line through an external shell or an OS script file, the external shell may interpret them first. Therefore, quote or escape according to the layer receiving the command line.

Example in Bash where a URL is quoted so the external shell does not interpret `&` as a background operator:

```bash
java -jar support-cli.jar "report fetch --url=https://example.test/path?mode=fast&sort=name"
```

This example only illustrates argument quoting in Bash. How an application accepts a complete command line via startup arguments must be designed explicitly; do not assume every Spring Shell application supports this one-shot invocation pattern.

## 8. Boolean options and flag-style options

Boolean options need to be distinguished from string or numeric options. A command may define a flag-style option where the presence of the key means `true`:

```text
report export --verbose
```

Another parser or command metadata setup may allow passing an explicit value:

```text
report export --verbose=true
report export --verbose false
```

Not every boolean declaration supports all three forms. If `--verbose` is defined as a valueless flag, the `false` token in the separated form may be treated as an extra argument. If the option is defined as a boolean taking a value, the parser may require a value or apply a default when the key is absent.

When designing a CLI, specify clearly:

- Does an absent key mean `false`, `true`, or another default?
- Is `--verbose=true` accepted?
- Is `--verbose false` accepted?
- Is there a negated form such as `--no-verbose`?

Do not infer `--no-key` rules or default values from the option name alone. Inspect command metadata and test the parser against every documented form.

## 9. Distinguishing absent option, missing value, and empty value

These three cases carry different meanings:

| Input | Intended meaning |
|---|---|
| No `--label` | Option is not passed; the framework may use a default or report a missing required option |
| `--label` | Key appears without a value token; validity depends on the option type |
| `--label=` | Key has a separator with an empty value; parser may accept an empty string or reject it |
| `--label ""` | Value token is an empty string if the tokenizer preserves empty quoted values |
| `--label value` | Key has value `value` |

Do not treat `--label` and `--label=` as equivalent. A flag option may be valid with just the key, whereas a string option requires a value. An empty string might be accepted during parsing and rejected later by validation.

If business logic distinguishes "not provided" from "intentionally blank", preserve that distinction in your data types or binding logic. Do not silently replace an empty string with `null` unless the command contract specifies it.

## 10. Option ordering and repeated options

Some parsers allow options to appear before or after positional arguments:

```text
customer find --status active 42
customer find 42 --status active
```

This capability depends on the parser and command grammar. If the parser stops parsing options after a positional argument, the two lines above may not be equivalent. Follow the documented syntax for your application and keep invocations consistent in scripts.

Repeated options also depend on the parameter type:

```text
report export --column name --column email
report export --column=name --column=email
```

If the option is declared to accept a single value, repeating the key may cause an error or apply a precedence rule. If the parameter is a list, the parser may collect multiple values in a supported way. Do not assume repeated options automatically form a `List`; check parameter types, conversion, and the parser.

## 11. Parsing, binding, conversion, and validation are distinct steps

When an option does not behave as expected, identify which step produced the failure.

```mermaid
flowchart TD
    A[User enters command line] --> B[Tokenizer splits tokens and handles quotes]
    B --> C[Parser identifies command, key, and value]
    C --> D[Binder matches value to parameter]
    D --> E[Converter converts to Java type]
    E --> F[Validation checks rules]
    F --> G[Command method is invoked]
```

Example:

```text
customer find --id=abc
```

If `id` is declared as an integer, the parser may successfully recognize key `id` and value `abc`, but the converter cannot convert `"abc"` to a numeric type. That is a conversion error, not necessarily a `--key=value` syntax error.

In the example:

```text
customer find --id
```

If `id` requires a value, an error may occur right at the parser or binding step due to the missing value.

And with:

```text
customer find --id=-1
```

The parser can read `-1` successfully, but business validation may reject it because IDs must be greater than `0`. That is a validation error.

Categorizing the failure correctly helps fix the right place: syntax in how it's entered, conversion in the data type, and validation in business rules.

## 12. Which syntax should you choose in a project?

If the parser supports both forms, choose one consistent convention for documentation, examples, and scripts. You can use the separated form for simple values and the attached form when values might begin with a hyphen or when explicit token boundaries are needed.

A practical convention:

| Scenario | Form to consider |
|---|---|
| Simple value without spaces | `--format csv` or `--format=csv` per project style |
| Value starting with `-` | `--pattern=-draft` if supported by the parser |
| Value containing spaces | Quote into a single token; verify tokenizer rules |
| Value containing multiple `=` signs | Use attached form and verify the parser splits at the first one |
| Boolean flag | Use the exact form declared in command metadata |
| Required option with no value | Provide a value; do not rely on parser guessing |
| List or repeated option | Verify repetition rules and parameter type |

For user documentation, always show the official syntax supported by the application. If both forms are supported, you can note the equivalence and call out special cases.

## 13. Testing the active parser

Because syntax depends on the parser and version, testing against the actual runtime is the reliable way to verify behavior. Create a test command with string, numeric, and boolean options; then submit each variant and inspect the received values.

| Test input | What to verify |
|---|---|
| `--name=Lan` | Key and value are split properly |
| `--name Lan` | Separated form is supported if documented |
| `--name="Lan Nguyen"` | Quotes protect spaces in attached form |
| `--name "Lan Nguyen"` | Quotes protect spaces in separated form |
| `--pattern=-draft` | Value starting with a hyphen is preserved |
| `--url=https://host/path?a=b` | Value retains inner `=` signs |
| `--limit=abc` | Conversion error is clearly reported |
| `--limit` | Missing value is detected |
| `--label=` | Empty value behavior is determined |
| `--verbose` and `--verbose=false` | Boolean rules are confirmed |

In unit tests, you can test command methods and converters directly. To verify command-line syntax, test through Spring Shell's parser or command execution layer rather than merely calling Java methods. Include both acceptance and rejection tests to avoid accidentally changing grammar during dependency upgrades.

When upgrading Spring Shell, re-run the syntax test suite. A parser or tokenizer change can affect quotes, repeated options, hyphen-prefixed values, or empty token handling even when command methods have not changed.

## 14. Common errors

### Using `--key value` causes the parser to treat the value as another argument

Check whether the option actually accepts a value, whether the next token is properly quoted, and whether the current parser supports the separated form.

### Using `--key=value` yields an empty value

Check the string after `=` and the rules for handling empty values. If the value contains spaces or special characters, verify quoting and escaping.

### A value starting with `-` is treated as a new option

Try the attached form `--key=-value` if the parser supports it. Otherwise, use the escaping or special syntax documented by the parser.

### A value containing spaces is split into multiple parts

Enclose the value in quotes per the tokenizer. Verify whether quotes are being processed at the Spring Shell prompt or by an external OS shell.

### `--key=` and `--key` produce different results

This may be an intentional grammar distinction: one passes an empty value while the other provides no value. Inspect the option type, default value, required flag, and validation.

### Valid syntax still causes the command to report an error

The parser may have split key/value properly, while conversion or validation failed. Read the error message and inspect the Java types and business constraints.

## 15. Checklist before publishing command syntax

- [ ] Identified the actual parser and Spring Shell version.
- [ ] Confirmed whether the parser supports `--key=value`, `--key value`, or both.
- [ ] Tested single-valued options and repeated options.
- [ ] Determined how to quote values containing spaces.
- [ ] Checked values starting with `-` and containing `=`.
- [ ] Distinguished omitted option, missing value, and empty value.
- [ ] Documented rules for boolean flags.
- [ ] Distinguished parser, conversion, and validation errors.
- [ ] Examples in help and documentation match runtime syntax.
- [ ] Re-ran syntax tests after upgrading the parser or dependencies.

## 16. Self-check

**Question 1.** What is the fundamental difference between `--format=csv` and `--format csv`?

**Answer hint:** The first attaches key and value in the same token via `=`; the second places key and value in two adjacent tokens. They are only equivalent if the parser supports both and the option binds the same way.

**Question 2.** Why can `--pattern=-draft` be clearer than `--pattern -draft`?

**Answer hint:** The value token `-draft` could be seen by the parser as a new option in the separated form. The attached form clarifies that `-draft` is the value of `pattern`, if the parser supports that syntax.

**Question 3.** How do you pass a value containing spaces?

**Answer hint:** Enclose the value in quotes according to tokenizer rules, e.g., `--name "Lan Nguyen"` or `--name="Lan Nguyen"`, and verify that the parser keeps the entire string as a single value.

**Question 4.** Is `--label=` the same as omitting `--label` altogether?

**Answer hint:** Not necessarily. One form passes an empty value; the other passes no option. Defaults, required options, and validation may handle them differently.

**Question 5.** If `--id=abc` is accepted by the parser but the command reports it cannot convert to a number, which step failed?

**Answer hint:** The parser already extracted the key and value; the error occurred during conversion to the Java type declared for the parameter.

## Conclusion

`--key=value` attaches the key and value in the same token, while `--key value` places them in two adjacent tokens. Both forms can pass the same data if the active parser supports both and the option is declared appropriately. The difference becomes critical for values containing spaces, starting with a hyphen, containing `=`, or left empty.

Identify the tokenizer and parser of your running Spring Shell version, separate syntax from binding, conversion, and validation, and test edge cases. Command documentation should accurately reflect the real grammar so users can enter commands reliably in both interactive sessions and automation pipelines.
