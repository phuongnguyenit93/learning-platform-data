# Avoiding Silent Type Coercion That Alters Meaning

Data entering an application is typically represented as strings, JSON, form fields, or values produced by external libraries. When converting data into internal types, a seemingly convenient type coercion can alter the meaning supplied by the sender. An empty string can turn into 0, the string “false” can be evaluated as true, a decimal can be rounded, or an identifier with leading zeros can be turned into a different number.

In application security, these silent alterations can affect access control, transaction limits, prices, account states, expiration times, and resource selection. The core principle is to parse data according to an explicit contract, reject ambiguous representations, and convert only when the field's rules permit it.

This lesson falls within designing controls for untrusted input and output data. Its focus is data types, domain constraints, and explicit conversion steps that preserve the meaning of data.

## Learning Outcomes

After this lesson, developers will be able to:

- Explain the difference between implicit type coercion, parsing, validation, and explicit conversion.
- Identify cases where empty strings, null, booleans, numbers, dates/times, enums, and identifiers are misinterpreted.
- Design schemas with explicit data types and domain constraints.
- Convert data using strict parsers, inspect the entire input, and reject ambiguous values.
- Protect security and business decisions from distortion caused by coercion.
- Test boundary values, Unicode inputs, numeric precision, and cross-layer discrepancies.

## 1. Coercion is not validation

Three operations are commonly confused:

- **Type coercion:** the runtime or a library automatically converts a value to another type according to language rules. Conversion can occur implicitly in comparisons, additions, conditionals, or function calls.
- **Parsing:** reading a representation in a specific format to produce a structured value—for example, parsing a JSON string or reading a numeric string according to a defined syntax.
- **Validation:** confirming that the parsed value satisfies the permitted type, domain, constraints, and business meaning.

Successful parsing does not prove data is valid. A string may parse into a number yet fall outside allowed bounds; a date may be syntactically valid yet disallowed in the workflow; a boolean may parse cleanly yet the sender lacks permission to enable that feature.

For example, an application receives a quantity field as a string:

~~~ts
const quantity = Number(input.quantity);
~~~

That conversion fails to answer these questions:

- Was the field absent?
- Is an empty string allowed?
- Is leading or trailing whitespace accepted?
- Are decimals or scientific notation accepted?
- Are negative numbers, Infinity, or numbers beyond safe precision accepted?
- Is the value within business bounds?

Coercion can yield a runtime-valid value that is wrong in business terms. Every field therefore needs its own conversion and validation contract.

## 2. Why silent coercion introduces risk

Common consequences include:

| Data field | Dangerous conversion | Risk |
|---|---|---|
| Quantity | Empty string becomes 0 | Bypassing limits or miscalculating quantities |
| Permission flag | String “false” becomes true | Mistakenly enabling features or privileged branches |
| Monetary amount | Rounding decimal numbers | Payment, refund, or reconciliation discrepancies |
| ID | “00125” becomes 125 | Pointing to the wrong record or losing identifier formatting |
| Date/time | Interpreting under default time zone | Premature/late expiration or bypassed time windows |
| Enum | Unknown value replaced with default | Wrong action or hiding anomalous state |
| List | Single value auto-wrapped into array or vice versa | Skipping items, incomplete checks, or wrong authorization |
| Optional field | Absent, null, and empty string merged | Unintentional data deletion or overwriting |

### 2.1 Impact on security decisions

Suppose a system uses a role field to determine access permissions. If the parser accepts an invalid value and substitutes a default role, or if an unexpected type gets converted into a privileged value, authorization logic can misfire.

Similarly, an isAdmin or bypassLimit field must never be taken from a public payload and converted to boolean using permissive language rules. Privileges must derive from authenticated identity and server-side policy; input data must never grant privileges to its sender.

### 2.2 Impact on business logic and integrity

Wrongful coercion can misprice an order, round a monetary amount, shift a deadline, or resolve an identifier to a different resource. This is not merely a display glitch. Once stored or used in decisions, corruption can propagate across systems.

A fundamental rule: data must preserve its meaning across ingestion, validation, storage, computation, and output. If each layer reinterprets it, the same payload can yield multiple conflicting outcomes.

## 3. Designing a data-type contract per field

Before writing parsing code, define the field's contract:

1. Is the field required or optional?
2. Is the value transmitted as a JSON number, JSON string, boolean, array, or object?
3. Which exact representations are accepted?
4. What are the length limits, numeric bounds, item counts, and depth limits?
5. Is normalization needed? If so, according to which exact rule?
6. Does the value participate in decisions about privileges, money, state, or identity?
7. When data is invalid or ambiguous, does the system reject it, request correction, or apply a published default?

Never let library or language quirks become the contract by default. Document the contract in API schemas, integration specs, and runtime checks.

### 3.1 Distinguishing absent, null, empty, and default values

These states do not necessarily carry the same meaning:

- **Absent field:** the sender omitted the property.
- **null:** the sender explicitly indicated there is no value.
- **Empty string:** the field is present with a zero-length string.
- **Whitespace-only string:** data is present but may lack meaningful content.
- **Default value:** a value deliberately chosen by the application when permitted by contract.

Example with a profile update API:

- Omitting displayName may mean keeping the existing name.
- Sending displayName as null may mean clearing the name if the API permits it.
- Sending an empty string may be rejected or treated as clearing, depending on contract.
- Automatically converting every absent or null field into an empty string can accidentally delete data.

For PATCH, explicitly define the semantics of omitting a field, setting null, and sending a new value. Never use a blanket fallback operator across fields when it merges distinct states.

Example:

~~~ts
type UpdateProfile = {
  // Omitted property: keep unchanged.
  // null: clear if contract allows.
  // non-empty string: update name.
  displayName?: string | null;
};

function applyDisplayName(
  current: string,
  patch: UpdateProfile
): string {
  if (!Object.hasOwn(patch, "displayName")) {
    return current;
  }

  if (patch.displayName === null) {
    return "";
  }

  if (typeof patch.displayName !== "string") {
    throw new Error("Invalid displayName");
  }

  const value = patch.displayName.trim();
  if (value.length === 0 || value.length > 80) {
    throw new Error("Invalid displayName");
  }

  return value;
}
~~~

This snippet illustrates distinguishing field states. A production application must explicitly decide whether clearing the name is allowed and enforce authorization before updating.

### 3.2 Never use defaults to mask errors

Idioms such as “value || defaultValue” or “Number(value) || 0” conflate distinct cases: a valid 0, empty string, NaN, null, and undefined. Defaults should be applied only when explicitly defined by contract.

If a required field is missing, return a validation error. If an optional field has a default, documentation must specify that the server applies it and under what conditions. Never use a default to ignore malformed data.

## 4. Strict numeric conversion

Numbers are especially prone to semantic drift from coercion, rounding, precision limits, or locale differences.

### 4.1 Validate the entire representation

Some parsing functions read only the leading prefix of a string. For instance, an integer parser might read “12abc” as 12. If the application checks only the parsed result, invalid trailing characters slip through.

For fields accepting integers as strings:

1. Confirm the input type matches the contract.
2. Validate that the entire string matches the allowed format.
3. Parse using an appropriate API.
4. Check finiteness and value bounds.
5. Check safe precision if the runtime has limits.
6. Only then use the value in business logic.

Example:

~~~ts
function parseQuantity(raw: unknown): number {
  if (typeof raw !== "string") {
    throw new Error("Quantity must be a string");
  }

  // Accept unsigned decimal integers with no whitespace,
  // no scientific notation, and no trailing characters.
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new Error("Invalid quantity format");
  }

  const value = Number(raw);

  if (!Number.isSafeInteger(value) || value < 1 || value > 500) {
    throw new Error("Quantity out of range");
  }

  return value;
}
~~~

The accepted format must match the real contract. If the API accepts a JSON number instead of a string, check typeof and Number.isSafeInteger directly rather than coercing types first.

### 4.2 Never use binary floating point for money

Many runtimes represent real numbers using binary floating point. Familiar decimal fractions cannot be represented exactly; addition and comparison can accumulate rounding error.

For money:

- Use minor-unit integers when currency rules permit, such as cents or dong.
- Or use an exact decimal type from an appropriate library.
- Explicitly define decimal places per currency; never assume every currency has two decimal places.
- Validate maximum, minimum, and rounding rules.
- Never round silently before validation. When rounding is needed, specify the method and timing.
- Across JSON, standardize on integer or decimal-string representations per contract so other clients do not lose precision.

For example, a system may receive amountMinor as an integer and currency as a supported enum. The server checks both before computing; never accept a string “1,000” and guess whether the comma is a thousands separator or a decimal mark.

### 4.3 Checking limits and special values

Depending on the language, reject values such as NaN, Infinity, -Infinity, out-of-range numbers, disallowed negative numbers, and fractional numbers in integer fields.

Do not check merely “is a number”. Check:

- Finiteness.
- Integer constraint if required by the field.
- Min/max range.
- Precision and digit counts.
- Rules for negative signs, zero, and negative zero.
- Overflow in arithmetic after parsing.

When multiplying quantity and unit price, verify intermediate results too to prevent overflow. A valid input type does not guarantee subsequent arithmetic will not overflow.

## 5. Allowlist-based conversion for booleans and enums

### 5.1 Booleans must have published representations

Never use language truthiness to interpret a string from a request. In JavaScript, the string “false” is truthy, so Boolean("false") evaluates to true. The string “0” is also truthy.

If an API expects a JSON boolean, accept only true or false of boolean type. If an HTML form sends strings, define the exact accepted values and reject everything else.

~~~ts
function parseBoolean(raw: unknown): boolean {
  if (typeof raw === "boolean") {
    return raw;
  }

  if (raw === "true") return true;
  if (raw === "false") return false;

  throw new Error("Invalid boolean representation");
}
~~~

Never additionally accept "yes", "on", "1", or "enabled" unless the contract specifies them. More representations create more divergence across clients, servers, logs, and integrated systems.

For flags governing permissions or security, preferably never accept privilege flags from users. For example, isAdmin must be determined from server-verified authorization data, not parsed from the request body.

### 5.2 Enums must not fall back to a default state

If a status field allows only pending, approved, or rejected, enforce an exact allowlist. Unknown values must be rejected or handled via an explicitly designed compatibility branch.

Never automatically turn unknown states into pending if that could alter approval workflows or enable unintended actions. When extending an enum, consider older consumers: consumers may reject new values, quarantine messages, or handle unknown cases safely. Never silently map an unknown value to another valid state.

~~~ts
const allowedStatuses = ["pending", "approved", "rejected"] as const;
type Status = (typeof allowedStatuses)[number];

function parseStatus(raw: unknown): Status {
  if (
    typeof raw !== "string" ||
    !allowedStatuses.includes(raw as Status)
  ) {
    throw new Error("Unsupported status");
  }

  return raw as Status;
}
~~~

## 6. Identifiers are not always numbers

Customer codes, order codes, phone numbers, postal codes, display account numbers, and integration codes may consist solely of digits yet remain identifier strings.

Converting “000731” into the number 731 destroys information. Other systems may treat those two values as distinct codes. Coercion can also break signatures, cache keys, paths, or data reconciliation.

Rules:

- Keep IDs as strings when the contract defines them as identifiers.
- Validate length and permitted character sets.
- Do not trim, change case, or Unicode-normalize unless identifier rules specify it.
- Never convert IDs to numbers for convenient comparison.
- Use distinct types or wrapper types in code to separate identifiers from quantities.
- Enforce resource authorization after parsing the ID; a valid ID does not prove the caller has permission.

Example:

~~~ts
type CustomerId = string & { readonly __brand: "CustomerId" };

function parseCustomerId(raw: unknown): CustomerId {
  if (
    typeof raw !== "string" ||
    !/^[0-9]{6,12}$/.test(raw)
  ) {
    throw new Error("Invalid customer identifier");
  }

  return raw as CustomerId;
}
~~~

Branded types in TypeScript assist compile-time distinction; they do not validate runtime data. The parse function is where input validation actually occurs.

## 7. Dates, time zones, and deadlines

Dates and times are easily interpreted differently across browsers, servers, databases, and integrated services.

A string like 04/05/2026 can mean May 4 or April 5 depending on locale. A timestamp without an offset may be interpreted in the environment's default time zone. Such discrepancies affect payment deadlines, login sessions, token expiration, appointments, and replay windows.

### 7.1 Specify explicit formats

- Use structured, published formats—typically ISO 8601/RFC 3339 with offset for timestamps.
- If a field represents a calendar date only, use a date-only type and do not convert it implicitly to a UTC timestamp unless business rules require it.
- If a field represents an absolute instant, require an offset or define time zone interpretation explicitly.
- Parse using a library supporting strict formats; never rely on locale-dependent parsers.
- Verify that the date exists, falls within the valid time range, has required precision, and meets business bounds.
- Define how nonexistent or repeated times during Daylight Saving Time (DST) transitions are handled in DST-observing zones.

### 7.2 Never rely on the server's default time zone

The same time string can mean different instants if one server runs UTC while another runs local time. Store absolute instants under a unified convention and preserve time zone metadata separately when business logic must reconstruct local wall-clock time.

For token expirations or webhook timestamps, compare parsed instants on the same time scale. Never compare unvalidated date strings directly.

## 8. Unicode, whitespace, and string normalization

Strings are not limited to ASCII characters. Unicode allows multiple equivalent representations for certain characters; visually similar characters can have distinct code points. Whitespace also comes in multiple forms, and not every field may be trimmed identically.

- Decide whether Unicode normalization is needed, and use the same form across comparisons, searches, and uniqueness checks.
- Never blindly strip all non-ASCII characters; that breaks personal names, addresses, and multilingual text.
- For usernames or identifiers, specify case sensitivity, normalization form, and allowed character sets explicitly.
- For passwords, never trim or change case automatically; altering them changes the secret the user entered.
- For text fields, trim leading/trailing whitespace if the contract allows; do not collapse internal whitespace if that alters content.
- Limit length using a defined unit: bytes, code points, and grapheme clusters are not the same.

Canonicalization must stay consistent between validation and usage. If a validator normalizes one way while database collation or a downstream system normalizes another way, duplicate identifiers or validation bypasses can emerge.

## 9. Arrays, objects, and nested structures

An API may receive arrays, objects, or repeated fields. Never coerce a single scalar into an array or vice versa unless the contract allows it.

For example, an endpoint expects a list of recipients but receives a string. If middleware silently wraps the string into an array, a client can accidentally send bad input and the server still executes the action. Conversely, taking only the first element of an array can silently drop the remaining items without warning.

For objects:

- Verify the actual object type, rejecting null and arrays when the schema requires an object.
- Check required fields, per-field types, nesting depth, and element counts.
- Define a policy for unknown properties: reject, ignore under control, or retain in a designated extension map. Never use arbitrary objects to update models directly.
- Avoid merging untrusted objects into configuration or permission objects. Special keys can cause prototype pollution or unexpected property mutation in certain runtimes.
- Map only permitted fields into internal models; prevent mass assignment of the raw request body.
- For lists with set semantics, specify whether duplicates are permitted. Never deduplicate silently if order or multiplicity carries meaning.

For example, instead of assigning the entire payload onto a user object, construct a new object containing only allowed updatable fields after validating each one.

## 10. Schema validation and database constraints

Schemas turn data-type contracts into automatically enforceable rules. A well-designed schema can specify:

- Data types and required fields.
- Whether `null` is permitted.
- minLength, maxLength, minimum, maximum, and pattern.
- Enums and element counts.
- Depth or size limits via parser configuration or wrapper layers.
- Unknown-property policy, such as additionalProperties false when the API must reject out-of-contract fields.
- Schema versions and compatibility rules.

Note that some validators treat format keywords like email or date-time as annotations unless format validation is enabled. Configure and test your library; never assume declaring format automatically validates all cases.

API validation does not replace database constraints. Databases should enforce appropriate constraints such as NOT NULL, CHECK, UNIQUE, foreign keys, and exact column types to guard integrity when multiple write paths exist.

However, do not rely solely on the database to generate user-facing errors. Validate early in the application layer to return meaningful errors, and keep database constraints as the final safeguard against race conditions or missed write paths.

## 11. Data conversion across systems

Data can traverse API gateways, applications, message brokers, ETL pipelines, databases, and partner services. Each tier may enforce different type rules.

- Keep schema versions and content types explicit.
- Avoid serializing large integers as JSON numbers if JavaScript clients can lose precision; use strings per contract when necessary.
- Never let a system turn null into the string "null" or an empty string without an explicit rule.
- Specify character encoding, time zones, and decimal scale at integration boundaries.
- When evolving schemas, plan for older consumers and delayed messages.
- Reject or quarantine messages with incompatible types; never coerce to the closest type.
- When importing CSVs or spreadsheets, do not infer column types from just the first few rows. Identifier, phone number, and postal code columns usually must stay strings.
- When exporting CSVs, explicitly mitigate formula injection if output may be opened in spreadsheet applications.

Never let downstream systems guess types from display appearance. A value defined as an identifier must remain an identifier across every layer.

## 12. Never confuse data types with authorization

A valid data type only answers whether a value has the right shape. It does not answer whether the sender is permitted to set that value.

Examples:

- userId is a well-formed string but may belong to another user.
- tenantId is a valid UUID but must not be taken from the payload as the active tenant.
- role is a valid enum value but the caller cannot change their own role.
- amount is a valid integer but must still pass transaction limits, account ownership, and approval rules.
- isVerified is a valid boolean but only the server or verification workflow may set it.

Separate client-supplied request data from server-determined security context. Derive identity from authenticated sessions/tokens and verify authorization on specific resources before executing side effects.

## 13. An explicit processing pipeline

An input processing pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A["Raw request"] --> B["Size and content-type limits"]
    B --> C["Parse per published format"]
    C --> D["Runtime type checks"]
    D --> E["Per-field canonicalization"]
    E --> F["Validate value ranges and schema"]
    F --> G["Business rules and authorization checks"]
    G --> H["Construct strongly typed internal model"]
    H --> I["Execute transaction and persist"]
    I --> J["Serialize output per contract"]
~~~

Example:

~~~ts
type CreateTransfer = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountMinor: number;
  currency: "VND" | "USD";
};

function parseTransfer(input: unknown): CreateTransfer {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new Error("Invalid request object");
  }

  const value = input as Record<string, unknown>;

  const allowedKeys = new Set([
    "sourceAccountId",
    "destinationAccountId",
    "amountMinor",
    "currency"
  ]);

  for (const key of Object.keys(value)) {
    if (!allowedKeys.has(key)) {
      throw new Error("Unknown field");
    }
  }

  if (
    typeof value.sourceAccountId !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(value.sourceAccountId)
  ) {
    throw new Error("Invalid source account identifier");
  }

  if (
    typeof value.destinationAccountId !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(value.destinationAccountId)
  ) {
    throw new Error("Invalid destination account identifier");
  }

  if (
    typeof value.amountMinor !== "number" ||
    !Number.isSafeInteger(value.amountMinor) ||
    value.amountMinor <= 0
  ) {
    throw new Error("Invalid amount");
  }

  if (value.currency !== "VND" && value.currency !== "USD") {
    throw new Error("Unsupported currency");
  }

  return {
    sourceAccountId: value.sourceAccountId,
    destinationAccountId: value.destinationAccountId,
    amountMinor: value.amountMinor,
    currency: value.currency
  };
}
~~~

This example demonstrates avoiding implicit coercion. In a production system, you must also verify source account ownership, permission to transfer to the destination account, transaction limits, account balance, idempotency/replay protection, and transactions before executing the transfer. Successful parsing grants no authority to execute the transaction.

## 14. Testing to catch unintended type coercion

Do not test only normal valid inputs. Build per-field test suites covering these groups:

| Input group | Cases to test | Expected outcome |
|---|---|---|
| Absent and null | Missing field, null | Handled strictly per field contract |
| Empty and whitespace | "", " ", tab, newline | Rejected or normalized per published rule |
| Numbers | 0, -1, 1.5, 1e3, NaN, Infinity, very large numbers | Only permitted representations and ranges accepted |
| Booleans | true, false, "true", "false", "0", "yes" | Only declared types or representations accepted |
| Enums | Valid values, wrong case, future values | Never falls back to another enum value |
| Identifiers | "000123", unusual characters, oversized | Preserved as string and format-validated |
| Date/time | Missing offset, nonexistent date, DST, stale timestamps | Parsed per standard and range-checked |
| Unicode | Combining characters, homoglyphs, special whitespace | Field-appropriate canonicalization applied |
| Object/array | Array instead of object, unknown fields, deep nesting, duplicate items | Rejected or handled per schema |
| Monetary amounts | Long decimals, out-of-range numbers, unsupported currency | Zero precision loss or silent rounding |

Beyond parser unit tests, run integration tests across the entire path from HTTP/message ingestion to database and response. The same value must be interpreted consistently across every tier. Also test cross-service cases involving different languages to expose differences in numbers, booleans, time zones, and Unicode.

Consider property-based testing or fuzzing for critical parsers: generate unusual representations and verify parsers consistently reject out-of-contract inputs without crashing or exhausting unbounded resources.

## 15. Common implementation mistakes

- **Using Number or parseInt without full-string validation:** accepts a leading prefix and ignores trailing garbage.
- **Using truthiness to parse booleans:** the string “false” evaluates to true.
- **Using a generic fallback for all values:** conflates 0, empty string, null, and absent fields.
- **Coercing IDs to numbers:** strips leading zeros or loses precision.
- **Using floats for money:** introduces errors in calculations and reconciliation.
- **Using locale-dependent date parsers:** the same string yields different dates across environments.
- **Falling back unknown enums to a default:** hides schema mismatches and alters business flows.
- **Merging raw request objects directly:** enables mass assignment or unintended property mutation.
- **Relying solely on TypeScript static types:** static types are erased at runtime and do not validate network data.
- **Validating only in the database:** produces poor error messages and risks bypassing application-level authorization and business checks.
- **Equating successful parsing with authorization:** correct syntax/type proves neither permissions nor business validity.

## 16. Pre-release checklist

- [ ] Every field has an explicit contract for data type, format, and value domain.
- [ ] Absent, null, empty string, and default values are distinguished.
- [ ] Implicit coercion is never used to process untrusted data.
- [ ] Parsers validate the full representation and reject trailing characters.
- [ ] Numbers are checked for finiteness, integer status, safe range, precision, and overflow.
- [ ] Money uses minor-unit integers or exact decimals per currency rules.
- [ ] Booleans and enums accept only allowlisted representations.
- [ ] Identifiers remain strings when defined as strings in the contract.
- [ ] Dates and times have explicit formats, offsets, time zones, and DST rules.
- [ ] Unicode and whitespace normalization are applied per field, not blanket-wide.
- [ ] Objects/arrays have schemas, size limits, and unknown-field policies.
- [ ] Payloads are never mass-assigned onto models or privilege objects.
- [ ] Runtime validation is present; static types are not relied upon.
- [ ] Databases enforce appropriate constraints such as NOT NULL, CHECK, UNIQUE, and foreign keys.
- [ ] Business and authorization checks run after parsing and before side effects.
- [ ] Serializers and downstream consumers preserve types, precision, and meaning.
- [ ] Tests cover boundary values, ambiguous inputs, Unicode, large numbers, and cross-runtime differences.

## Conclusion

Silent type coercion can turn invalid input into a runtime-valid value carrying a different meaning than the sender provided. Define a type contract per field, distinguish absent/null/empty, parse strictly, validate value bounds, and reject ambiguous representations. Keep identifiers as identifiers, handle money and time with exact rules, use allowlists for booleans and enums, and enforce authorization independently of data types. As data flows across APIs, databases, and integrations, every tier must preserve the meaning of validated values.
