# Unicode and Character Encoding

A Domain-Specific Language (DSL) frequently processes concept names, keywords, text strings, comments, and user-supplied data. In multilingual environments, such content can include Vietnamese diacritics, characters from various scripts, mathematical symbols, or emoji. To read and process them accurately, a DSL needs clear rules for **Unicode** and **character encoding**.

Unicode defines how codes and properties are assigned to characters. UTF-8, UTF-16, and UTF-32 are ways of representing Unicode values as storage units. These two concepts are related but distinct: Unicode defines characters and their code points; UTF defines how those code points are encoded into bytes or code units.

In DSL design, encoding choices affect how source files are read, lexical analysis, name comparison, string handling, error locations, interoperability, and security. If these rules are not defined upfront, the same text can be interpreted differently across editors, parsers, and runtimes.

## 1. What Is Unicode?

Unicode is a standard designed to assign a unique code to characters used across writing systems and many symbol sets. Each code is written as `U+` followed by hexadecimal digits; for example, `U+0041` is Latin capital letter A, `U+1EBF` is precomposed Vietnamese letter `ế`, and `U+1F600` is a smiling face emoji.

Unicode also defines character properties such as script category, letter casing, combining marks, display direction, identifier eligibility, and many other attributes. These properties allow software to process text by formal rules rather than visual appearance.

### 1.1. Code point and Unicode scalar value

A **code point** is a position in the Unicode codespace, ranging from `U+0000` to `U+10FFFF`. Not every code point is a valid Unicode character for representing ordinary text. The range `U+D800` through `U+DFFF` is reserved for surrogates in UTF-16 and does not consist of Unicode scalar values.

A **Unicode scalar value** is any code point excluding the surrogate range. This is the useful conceptual unit when discussing a valid Unicode character value.

For example, the letter `ế` can be represented by one scalar value `U+1EBF`. Yet the same visual text can also be constructed from multiple scalar values: `e` (`U+0065`) followed by combining circumflex (`U+0302`) and combining acute (`U+0301`). Two strings can look identical while having different underlying code sequences.

### 1.2. Code point is not synonymous with user-perceived character

A common pitfall is assuming the number of code points equals the number of characters perceived by the user. One visible character can consist of one code point or several combining code points.

Concepts to distinguish:

- **Byte:** 8-bit data unit commonly used in files and memory.
- **Code unit:** fundamental unit of an encoding form, such as 8 bits in UTF-8 or 16 bits in UTF-16.
- **Code point:** code position in the Unicode codespace.
- **Grapheme cluster:** a sequence of code points rendered as a single user-perceived character unit.

For example, `ế` can be one code point in precomposed form or three code points in decomposed form. Emoji can consist of multiple code points joined by ZWJ characters to form one visual image. Therefore, string `length()` may count bytes, code units, or code points depending on the language; it does not necessarily count visible characters.

## 2. What Is Character Encoding?

Character encoding is the mapping from character values into sequences of storage units for writing to files, transmitting over networks, or storing in memory. Computers store bytes; to understand content, programs must know how to interpret those bytes.

For example, the letter `A` has code point `U+0041`. In UTF-8, it encodes as a single hex byte `41`. The letter `ế` (`U+1EBF`) encodes into multiple bytes in UTF-8. The same character can have different byte sequences in UTF-8, UTF-16, or UTF-32.

Do not confuse character encoding with fonts. Encoding determines how bytes represent text; fonts determine glyph shapes when rendering. Text can be decoded accurately yet fail to display properly if the font lacks glyphs, resulting in boxes or replacement symbols on screen.

## 3. Common Unicode Encoding Forms

### 3.1. UTF-8

UTF-8 encodes a Unicode scalar value into 1 to 4 bytes. ASCII characters share the exact same byte values as ASCII, making UTF-8 highly compatible with legacy protocols and tools. Non-ASCII characters use more bytes.

Key characteristics:

- Uses 8-bit byte units.
- ASCII characters from `U+0000` to `U+007F` encode as exactly one byte.
- Other scalar values use 2 to 4 bytes.
- Needs no byte order mark to determine byte order because each unit is one byte.
- Widely used for source code, configuration files, and web protocols.

UTF-8 is usually the right choice for DSL source files because it supports multilingual text, remains ASCII-compatible, and avoids endianness issues. However, the parser must decode UTF-8 strictly and handle invalid byte sequences explicitly.

### 3.2. UTF-16

UTF-16 represents text using 16-bit code units. A scalar value in the Basic Multilingual Plane (BMP), excluding surrogates, takes one code unit. Scalar values outside the BMP use a surrogate pair of two code units.

For example, an emoji outside the BMP occupies two UTF-16 code units. Consequently, string length in some UTF-16-based APIs can exceed the number of code points.

UTF-16 has two common byte orders: big-endian and little-endian. A BOM may appear in some formats to indicate byte order, though BOM recognition depends on protocol and file format.

### 3.3. UTF-32

UTF-32 uses a 32-bit code unit for every Unicode scalar value. Mapping between code units and scalar values is simpler than in UTF-8 or UTF-16, though data consumes more space. UTF-32 can also be big-endian or little-endian.

UTF-32 is less common than UTF-8 for file exchange and source code. Some runtimes use a different internal representation from the file encoding, so do not infer input encoding from how strings live in memory.

### 3.4. Comparing UTF-8, UTF-16, and UTF-32

| Criterion | UTF-8 | UTF-16 | UTF-32 |
|---|---|---|---|
| Code unit | 8-bit | 16-bit | 32-bit |
| Length per scalar value | 1–4 bytes | 1 or 2 code units | 1 code unit |
| ASCII compatible | Yes | Not at byte level | Not at byte level |
| Byte order | No endian choice needed | Big-endian or little-endian | Big-endian or little-endian |
| Size | Efficient for ASCII and common text | Generally balanced across scripts | Generally larger |
| Common usage | Source files, web, protocols | Certain APIs/runtimes and OSes | Specialized internal processing |

All three UTF forms can represent the exact same Unicode string. Choosing UTF-8 for source files does not force the runtime to store strings in UTF-8; the parser can decode into another internal representation.

## 4. Text Processing Pipeline in a DSL

A DSL compiler or interpreter typically receives file contents as bytes. Before lexical analysis, it must decode those bytes according to the specified encoding.

```text
Source file (bytes)
      |
      v
Decode using selected encoding
      |
      v
Unicode string
      |
      v
Lexer: recognize tokens and identifiers
      |
      v
Parser: build syntactic structure
      |
      v
Semantic and type checking
      |
      v
Execute or compile DSL
```

If decoding is wrong, every downstream stage receives corrupted input. For example, reading a UTF-8 file as a single-byte encoding turns Vietnamese text into garbled characters. The lexer can then fail to recognize the identifiers or strings the author intended.

Therefore, encoding must be determined before the lexer runs. Do not try to patch malformed text by replacing invalid bytes with replacement characters and continuing to parse source code, because that can turn an encoding error into a different program.

## 5. Choosing an Encoding for DSL Source Files

A DSL should explicitly declare its default encoding and how files with other encodings are handled. For most modern DSLs, mandating UTF-8 source files is simple and broadly compatible.

The encoding policy must specify:

- Are source files required to be UTF-8?
- Is a UTF-8 BOM accepted at the start of a file?
- Is the BOM stripped before parsing or treated as an invalid character?
- How are malformed UTF-8 byte sequences reported?
- Are UTF-16/UTF-32 supported, and if so, how is encoding detected?
- Do formatters, IDEs, compilers, and runtimes share the same policy?

### 5.1. BOM (Byte Order Mark)

A BOM is an encoding signature that can appear at the start of a file. In UTF-16 and UTF-32, it helps identify byte order. UTF-8 needs no BOM for byte order, though some tools still write a three-byte BOM at the start of files.

For UTF-8 DSLs, state clearly whether a BOM is accepted. If accepted, the parser should usually detect and strip the BOM at the start of the file before scanning the first token. If rejected, report a clear error instead of letting the BOM show up as a stray character before the first keyword.

Do not blindly strip `U+FEFF` everywhere in the text. BOM policies normally apply only at file start; occurrences inside content must follow Unicode and DSL rules.

### 5.2. Line endings

Operating systems and tools may use `LF` (`U+000A`), `CRLF` (`U+000D U+000A`), or occasionally `CR` (`U+000D`) for line endings. The lexer should define accepted forms and normalize line-position calculation.

Typically, a DSL accepts both LF and CRLF to support multiple environments, while its formatter emits a single canonical form. Keep this rule consistent so error messages, diffs, and editing tools behave predictably.

## 6. Unicode Normalization

One visible character can be represented by multiple canonically equivalent code point sequences. **Unicode normalization** converts strings into a canonical form following Unicode rules.

Vietnamese example: the letter `ế` can be represented as:

- Precomposed form: `U+1EBF`.
- Decomposed form: `U+0065 U+0302 U+0301` (base `e`, combining circumflex, combining acute).

These two strings look identical and are canonically equivalent under Unicode, yet their raw bytes and code point sequences differ.

### 6.1. NFC and NFD

Unicode defines several normalization forms. Two common forms are:

- **NFC (Normalization Form C):** canonical decomposition followed by canonical composition where possible, typically yielding precomposed forms.
- **NFD (Normalization Form D):** canonical decomposition of characters into component sequences.

Illustrative Python example:

```python
import unicodedata

composed = "\u1EBF"
decomposed = "\u0065\u0302\u0301"

print(unicodedata.normalize("NFC", composed) ==
      unicodedata.normalize("NFC", decomposed))  # True
```

The result shows both strings normalize to the same NFC form for comparison. This matters whenever identifiers can come from different editors or data sources.

### 6.2. NFKC and NFKD

NFKC and NFKD perform compatibility normalization, which beyond canonical decomposition can collapse compatibility-related characters into a shared form. This can erase certain presentation differences or formatting distinctions.

Do not apply NFKC automatically to all content. It can be useful for certain identifier-matching or search scenarios, yet can alter text that users expect to remain intact. Choose normalization forms based on data purpose.

### 6.3. Normalizing identifiers vs. string data

Identifiers used to reference structures in a DSL generally need stable comparison rules. A common policy normalizes identifiers to NFC before inserting into the symbol table or comparing names. The parser must also catch two names with different code point sequences that become identical after normalization.

For business string data such as personal names, addresses, or notes, avoid silently normalizing or transforming values if preserving exact input matters. You can retain the original form and create a separate normalized form for search or comparison if business requirements permit.

Unicode normalization does not solve every case where two strings look alike. Characters from different scripts can look nearly identical without being canonically equivalent.

## 7. Unicode in DSL Identifiers

Identifiers name entities, properties, variables, rules, functions, or data types. A DSL must decide whether identifiers permit Unicode characters or only ASCII.

### 7.1. ASCII-only vs. Unicode support

Two common design directions:

| Policy | Advantages | Limitations |
|---|---|---|
| ASCII-only identifiers | Simple for lexer, search, diffs, and security checks | Cannot directly use accented terms or native scripts in names |
| Unicode-capable identifiers | Natural for multilingual users; domain names keep native spelling | Requires normalization, character classification, confusable handling, and strong tooling support |

Example when supporting Unicode:

```text
entity KháchHàng {
    mãKháchHàng: CustomerId
    họTên: String
}
```

This example reads naturally for Vietnamese users, provided the lexer and all tools support Unicode identifiers under the same policy. If allowing only ASCII, you can use `KhachHang`, `maKhachHang`, and `hoTen`, while providing Vietnamese labels in metadata or documentation.

No single choice fits every DSL. Base the decision on audience, tool ecosystem, multilingual requirements, and security policy.

### 7.2. Identifier start and continuation rules

If a DSL supports Unicode identifiers, do not define them naively as "any non-space code point". Unicode contains combining marks, format characters, control symbols, and invisible characters.

You can build on standard Unicode properties such as `XID_Start` and `XID_Continue` (described in Unicode Standard Annex #31) to determine valid identifier start and continuation characters. The concrete policy still needs to specify:

- Is an underscore allowed at the start of a name?
- Where are digits permitted?
- Are combining marks permitted at the start of an identifier?
- Are mixed scripts restricted within a single identifier?
- Are formatting or default-ignorable characters permitted?

For example, a policy might allow Unicode letters and underscores at the start, followed by letters, combining marks, digits, and underscores. The lexer must enforce the same rule across all declarations and references.

### 7.3. Case sensitivity

A DSL must determine whether identifiers are case-sensitive. If so, `Order`, `order`, and `ORDER` are three distinct names. If case-insensitive, comparisons need an appropriate Unicode case folding rule.

Do not assume converting everything to lowercase works for every language. Some characters have complex or locale-dependent casing rules. Unicode case folding is designed specifically for case-insensitive matching; it differs from lowercasing text for display.

For DSL keywords, using a fixed ASCII case-sensitive keyword set is typically simple and predictable. Business identifiers can have their own policy, as long as it is documented clearly.

### 7.4. Digits and lookalike numerals

Unicode contains many digit systems. For instance, ASCII digit `0` and Arabic-Indic digit `٠` represent zero in certain contexts, yet are distinct characters.

For numeric literals in a DSL, it is usually best to accept only ASCII digits `0`–`9`, along with defined decimal and grouping separators. This reduces reading confusion and keeps the parser consistent. If the DSL needs locale-formatted number input, handle that specifically in data fields or UI layers instead of altering source numeric syntax.

## 8. String Literals and Escape Sequences

String literals are where DSLs most often need full Unicode support. Examples:

```text
message = "Xin chào, thế giới!"
city = "Thành phố Hồ Chí Minh"
emoji = "😀"
```

If source files use UTF-8, these characters can appear directly inside literals. The parser decodes the file and stores string contents in Unicode according to the runtime's model.

### 8.1. Escape sequences

A DSL can support escapes for hard-to-type or syntactically special characters. For example, a language might define:

```text
newline = "First line\nSecond line"
tab = "Column A\tColumn B"
quote = "Keyword \"rule\" placed inside string"
symbol = "\u{1F600}"
```

This is illustrative syntax; `\u{...}` is not universal across all languages. The DSL specification must define valid escapes, code point notation, surrogate handling if syntax is UTF-16-based, and invalid-escape behavior.

### 8.2. Single characters and grapheme clusters

If a DSL has a character literal, define whether it represents one byte, one code unit, one Unicode scalar value, or one grapheme cluster. These interpretations differ.

In a modern DSL, a character literal can be defined as a single Unicode scalar value; if storing a user-perceived character composed of multiple scalar values, use a string literal. This keeps the type model clear.

### 8.3. Preserving string content

Do not silently apply normalization, case folding, or space trimming to every string literal. For data like passwords, digital signatures, external IDs, or verbatim text, mutating strings can alter meaning.

If a DSL needs a data type supporting normalization-insensitive matching, define that behavior on the specialized type or function instead of mutating all strings implicitly.

## 9. Unicode in the Lexer and Parser

The lexer converts a character stream into tokens. When supporting Unicode, the lexer must operate on decoded characters while obeying the DSL's character rules.

### 9.1. Recognizing whitespace

Not every space-looking character is an ASCII space. Unicode has many whitespace characters such as tabs, non-breaking spaces, and other space variants. The DSL must specify which ones separate tokens.

You can pick a narrow policy—such as allowing only ASCII space, tab, LF, and CRLF outside strings—or accept Unicode's defined `White_Space` set. A narrow policy reduces hard-to-spot invisible characters in code; a broad policy is more forgiving for multilingual text. Either way, the lexer must be consistent and report clear errors for unsupported characters.

### 9.2. Keywords and identifiers

To minimize ambiguity, many DSLs use fixed ASCII keywords like `entity`, `rule`, `when`, `then`, while permitting Unicode in identifiers. Keywords must be matched strictly so lookalike characters never fool the parser.

For instance, the keyword `rule` in ASCII Latin differs from a string using lookalike Cyrillic or Greek characters. The lexer must never rely on visual appearance to recognize keywords.

### 9.3. Error locations and character indices

When the parser reports errors, positions can be measured in byte offsets, code units, code points, or display columns. These systems diverge when text contains Unicode.

For example, a non-BMP character occupies four bytes in UTF-8 and two code units in UTF-16, yet only one code point. A grapheme cluster can contain multiple code points. Therefore, the lexer should maintain consistent source spans, and display layers must convert locations to the index unit used by the editor.

Do not increment by one unit per visible character to compute byte offsets. When integrating with Language Server Protocol or IDEs, adhere to the position units specified by the protocol and client, and test with non-BMP characters and combining marks.

## 10. Security Issues and Confusable Characters

While Unicode enables multilingual DSLs, it introduces risks when different characters look nearly identical or when text contains invisible control characters.

### 10.1. Homoglyphs and confusables

A **homoglyph** is a character whose visual shape matches or closely resembles another character. For example, Latin `a` and Cyrillic `а` can appear virtually identical in some fonts while having different code points.

Attackers can craft identifiers resembling trusted variables, functions, or keywords that are actually distinct strings. This can mislead code reviewers, bypass naive authorization checks, or break searches.

Mitigations:

- Restrict identifiers to ASCII if the DSL does not need multilingual names.
- If permitting Unicode, consider flagging identifiers that unexpectedly mix scripts.
- Warn on or reject dangerous confusables under a chosen profile.
- Display code points or character inspections in auditing tools when suspicious.
- Never rely solely on visual rendering to compare identifiers.

Unicode Technical Standard #39 provides guidance and data for Unicode security mechanisms, including confusable detection. It is a helpful reference whenever a DSL permits Unicode identifiers.

### 10.2. Bidirectional text-control characters

Unicode includes display-direction control characters such as bidi controls. They can make rendered text appear in a different order than stored characters, hindering source code review.

In identifiers and keywords, forbid unnecessary directional control characters. Inside string literals or comments, if permitted, require clear display and escape rules. Review tools should make control characters visible so readers are not misled.

### 10.3. Default-ignorable characters

Certain Unicode characters produce no visible glyph or act purely as formatting controls. Inside identifiers, they can make two names look identical yet compare unequally.

A DSL should state whether default-ignorable characters are forbidden or permitted in identifiers. If disallowed, the lexer must report an error rather than silently stripping them, because stripping could merge two distinct names into one.

### 10.4. Do not silently patch dangerous input

Upon encountering malformed byte encodings, forbidden control characters, or invalid identifiers, the parser should report a clear error. Automatic replacement, deletion, or aggressive normalization can cause executed code to differ from what reviewers see.

## 11. Unicode Normalization, Case Folding, and Comparison

These three operations serve different purposes and must not be merged into a single "text cleanup" step.

| Operation | Purpose | Example usage |
|---|---|---|
| Normalization | Convert strings to a canonical Unicode form | Comparing canonically equivalent identifiers |
| Case folding | Case-insensitive matching per Unicode | Case-insensitive symbol lookup if supported by DSL |
| Trimming | Strip leading/trailing whitespace per specific rules | Cleaning input fields when business rules permit |

For identifiers, the DSL must define the processing pipeline: decode, validate allowed characters, normalize, apply casing rules if any, and look up in the symbol table. Perform the exact same steps for declarations and references.

For string literals, comparison should generally preserve raw string type semantics; if natural-language matching is needed, provide specialized types or functions. Never let the same `==` operator sometimes compare raw bytes/code points and other times normalize or case-fold without the user knowing.

## 12. Practical Profile for a Multilingual DSL

A DSL specification can publish a sample policy such as:

| Component | Illustrative policy |
|---|---|
| Source file encoding | Strict UTF-8 |
| BOM | Accept UTF-8 BOM at file start and strip before lexing; disallow mid-file as source formatting |
| Identifiers | Support Unicode per `XID_Start` and `XID_Continue`, plus underscores per custom rule |
| Identifier normalization | NFC before insertion into symbol table |
| Case sensitivity | Yes; identifiers compare in normalized form while remaining case-sensitive |
| Keywords | ASCII keywords, case-sensitive |
| Numeric literals | ASCII digits `0`–`9` and defined separators only |
| String literals | Allow direct Unicode plus defined escape set |
| Whitespace | Accept space, tab, LF, and CRLF outside literals; other characters require explicit rules |
| Control chars in identifiers | Forbid bidi and default-ignorable characters per DSL profile |
| Invalid byte sequences | Report encoding error; do not auto-replace |

This is only an illustrative profile. A DSL for scientific data, natural language, or international config may need different policies. What matters is stating it clearly in the specification and enforcing compliance across the parser and tools.

## 13. Testing Unicode Support

Unicode testing needs broader coverage than a single Vietnamese string. Tests can be grouped into:

### 13.1. Encoding tests

- Valid ASCII-only UTF-8 files.
- UTF-8 files with Vietnamese, other scripts, and non-BMP symbols.
- Files with a UTF-8 BOM if accepted by the DSL.
- Invalid UTF-8 byte sequences or bytes truncated mid-character.
- UTF-16/UTF-32 files when the DSL accepts only UTF-8.

### 13.2. Normalization tests

- Identifiers containing precomposed characters.
- Identifiers containing canonically equivalent combining mark sequences.
- Two identifiers colliding after NFC must follow the defined policy.
- String literals remain verbatim or normalize strictly per specification.
- NFKC is never applied outside explicitly specified cases.

### 13.3. Identifier and security tests

- Valid Unicode letters at the start and middle of identifiers.
- Combining marks in valid and invalid positions.
- Digits from other scripts inside identifiers or numeric literals.
- Identifiers mixing multiple scripts.
- Bidi, default-ignorable, and control characters.
- Two visually identical names with different code points.

### 13.4. Error-location and tooling tests

- Errors appearing after multibyte UTF-8 characters.
- Errors appearing after non-BMP characters in UTF-16-based runtimes.
- Errors appearing after strings containing combining marks.
- Formatter preserving string literal contents.
- IDE highlighting exact error locations and selection ranges.
- Diffs and diagnostics exposing invisible characters when needed.

Testing should rely on canonical examples and appropriate Unicode test datasets, executed against the Unicode versions the DSL claims to support.

## 14. Unicode Versions and Compatibility

Unicode continues adding characters, properties, and data. If a DSL relies on Unicode properties for identifiers, case folding, or character classification, behavior can depend on the Unicode version used by the parser.

The DSL specification should state which Unicode version or profile it relies on. When upgrading Unicode libraries, check whether newly added characters become valid identifiers, classification data shifts, or security checks are affected.

If multiple tools process the same DSL—such as compiler, formatter, linter, and IDE—they should share the same Unicode version or controlled compatibility rules. If tools apply mismatched Unicode rules, an identifier might pass in the editor yet fail in the compiler.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing encoding with font | Text decodes properly yet misses glyphs, or text decodes wrong | Inspect byte encoding and font separately |
| Assuming one character always equals one byte | Broken slicing or wrong offset math | Distinguish byte, code unit, code point, and grapheme cluster |
| Comparing strings without normalization | Visually identical names fail to match | Define a normalization policy for identifiers |
| Using lowercase instead of Unicode case folding | Multilingual names match inaccurately | Use proper case-folding rules if case-insensitive |
| Accepting any code point in identifiers | Allows control chars or invisible characters | Use a controlled identifier profile |
| Replacing invalid bytes with replacement chars | Source code can be interpreted differently from original | Report encoding errors and halt file parsing |
| Leaving Unicode whitespace unspecified | Space-like characters split tokens inconsistently | Publish exact valid whitespace set |
| Mismatched Unicode versions across tools | Tools recognize different identifiers | Pin Unicode version or profile |

## 16. Conclusion

Unicode provides the code system and properties for representing multilingual text; UTF-8, UTF-16, and UTF-32 specify how Unicode values encode into storage units. When building a DSL, distinguish bytes, code units, code points, and grapheme clusters to handle strings, lengths, and error positions accurately.

A DSL with solid Unicode support explicitly specifies source file encoding, normalization, identifiers, keywords, whitespace, string literals, escape sequences, control characters, and Unicode versioning. These rules must be applied uniformly across the lexer, parser, runtime, formatter, and IDE.

Strict UTF-8, controlled identifier policies, and clear normalization rules form a practical foundation for modern DSLs. The goal is for the exact same text to be decoded, parsed, and interpreted identically across every tool, while protecting users from encoding failures and deceptive Unicode characters.
