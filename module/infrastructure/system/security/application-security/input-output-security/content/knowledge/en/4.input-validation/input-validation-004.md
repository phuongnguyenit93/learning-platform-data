# Cross-Field Validation

A request may contain multiple fields whose individual values are valid in isolation, yet their combination is invalid or violates security rules. For example, `startDate` and `endDate` are both valid dates, but the end date precedes the start date; `contactMethod` selects SMS, yet the request omits a phone number; `countryCode` is a valid country code, yet `postalCode` does not match that country; or a user submits `role=admin` alongside a valid profile field in an attempt to escalate privileges.

**Cross-field validation** is the step of verifying invariants that apply across a group of fields, across an entire object, or to relationships between request data and existing state. This step complements single-field checks, helping the application reject contradictory combinations before executing business logic, writing data, or calling downstream systems.

In application security, validation must run on the server against data parsed and normalized according to policy. Passing validation only proves the data satisfies a contract; it does not prove the sender is authorized to perform the action described by that data.

## 1. Why single-field checks are not enough

Single-field checks usually verify type, format, length, value domain, and permitted value sets. Those checks cannot express every rule involving multiple fields.

| Fields | Individual checks may pass | Cross-field rule to verify |
|---|---|---|
| `startDate`, `endDate` | Both are validly formatted dates | `endDate` must be after `startDate`; duration must not exceed business limits |
| `contactMethod`, `email`, `phone` | Method belongs to enum; email and phone have valid formats | The chosen method must have its corresponding contact detail; contradictory combinations disallowed |
| `countryCode`, `postalCode` | Both country code and postal code are valid strings | Postal code must conform to the rules of the selected country |
| `paymentMethod`, `cardToken`, `bankAccount` | Each field may be validly formatted | Only payment details matching the chosen payment method are accepted |
| `accountType`, `organizationName` | Account type is a supported value; organization name is non-empty | Business accounts require an organization; personal accounts cannot self-declare certain administrative fields |
| `fileName`, `declaredContentType`, file content | Name, MIME type, and data may each appear valid | Extension, actual content type, and business-permitted file type must be consistent |

If an application validates only single fields, inconsistent combinations can reach the business layer and cause bugs such as skipped verification steps, wrong limit application, erroneous payment processing, forged metadata storage, or access control bypasses.

## 2. Classifying cross-field rules

Before writing validators, state each rule in business terms and identify the participating fields. Common categories include:

### 2.1. Ordering and range relationships

One field must be greater than, less than, or within bounds defined by another field. Examples:

- The end date must be after the start date.
- The purchased quantity must not exceed the requested quantity or applicable limit.
- `minimumAge` must not be greater than `maximumAge`.
- `minPrice` must not be greater than `maxPrice`.

Do not check only the two endpoints. If the business imposes limits on duration, quantity, or total value, verify that limit on the combination after parsing into appropriate data types.

### 2.2. Conditionally required fields

The presence of one field depends on the value of another field. Examples:

- Selecting `deliveryMethod=home` requires a delivery address.
- Selecting `contactMethod=sms` requires a phone number.
- Enabling `companyAccount=true` requires organization details.
- Selecting `paymentMethod=card` requires a valid provider-issued payment token.

Distinguish missing fields, `null`, empty strings, and populated fields. These states can carry different meanings, particularly in partial-update APIs.

### 2.3. Mutual exclusion or exactly-one selection

Certain fields must not appear together or require exactly one choice. For instance, a request may specify only one of `personalTaxId` and `businessTaxId`; a configuration may select only one primary authentication method; or either email or phone must be chosen as the primary contact channel.

Do not use an "at least one field present" check when the actual rule requires "exactly one field present." With multiple choices, clearly specify which combinations allow multiple selections, which combinations are forbidden, and which require exactly one choice.

### 2.4. Dependency and aggregation relationships

A value is derived from multiple fields or depends on the state of the entire group. Examples:

- The sum of line items must equal the order total according to published rounding rules.
- `currency` must be compatible with the account type or supported market.
- If TLS is enabled, both certificate and key configurations must be present and match each other.
- If data export is enabled, an export format from the allowlist must be specified.

For currency, never add or directly compare monetary amounts in different currencies. Use decimal types or minor-unit integers, attach explicit currency codes, and apply consistent rounding rules.

### 2.5. Relationships with identity and existing state

Some rules require comparing the request against stored data or the authenticated identity. Examples:

- A user may only update an address belonging to their own account.
- `tenantId` in the payload must correspond to the tenant from the verified session or token.
- Only the owner or an authorized delegate may change the recipient of an order.
- Order status transitions are only permitted from the current state to a valid next state.

This is where **validation** must be separated from **authorization**. Confirming that `tenantId` is validly formatted does not prove the sender belongs to that tenant. For identity or privilege fields, the application should obtain authoritative values from the verified authentication context, check resource-level permissions, and never trust client-declared values.

## 3. Safe validation workflow

A clear workflow ensures all layers of the application apply the same data interpretation:

```mermaid
flowchart TD
    A[Untrusted request] --> B[Size limits and structural parsing]
    B --> C[Validate types and individual fields]
    C --> D[Canonicalize per policy]
    D --> E[Validate cross-field relationships]
    E --> F[Check resource state and authorization]
    F --> G[Enforce invariants in transaction]
    G --> H[Encode data at output sinks]
```

The exact ordering among parsing, normalization, and single-field checks depends on the data type. The general rule is that cross-field checks must operate on values that already share a single unambiguous interpretation. If a comparison depends on canonical form, canonicalize first and then compare. Never validate one representation and allow a downstream layer to decode, normalize, or reinterpret it differently.

Implementation steps can follow this sequence:

1. **Limit and parse:** cap request size, field count, object depth, and array element count. Parse with safe parsers, reject malformed structures, and handle duplicate keys explicitly.
2. **Validate individual fields:** check types, formats, lengths, value domains, and enums. Reject undeclared fields if the API contract requires a strict schema.
3. **Canonicalize:** normalize values that need a uniform representation, such as country codes, date formats, or paths. Do not arbitrarily alter data the business must preserve verbatim, such as passwords.
4. **Validate cross-field rules:** enforce invariants between fields and across field groups. Centralize rules in a domain/validation layer so endpoints do not implement diverging versions.
5. **Check authorization and state:** verify the resource against authenticated identity, tenant, current state, and access policies.
6. **Protect write consistency:** use transactions, constraints, or appropriate synchronization for rules depending on concurrently mutable state.
7. **Protect output data:** if validated data is passed into HTML, JavaScript, URLs, JSON, SQL, shells, or logs, still apply context-specific encoding, serialization, or parameterization at the point of use.

## 4. Implementation examples

### 4.1. Validating start date and end date

Suppose an API accepts a booking date range. Both dates must be valid in `YYYY-MM-DD` format, the end date must be after the start date, and the range must not exceed the defined limit.

```ts
type DateRangeInput = {
  startDate: string;
  endDate: string;
};

type ValidationIssue = {
  path: string;
  code: string;
};

function parseDateOnly(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;

  const parsed = new Date(`${value}T00:00:00.000Z`);
  if (Number.isNaN(parsed.valueOf())) return null;
  if (parsed.toISOString().slice(0, 10) !== value) return null;
  return parsed;
}

function validateDateRange(input: DateRangeInput): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const start = parseDateOnly(input.startDate);
  const end = parseDateOnly(input.endDate);

  if (!start) issues.push({ path: 'startDate', code: 'invalid_date' });
  if (!end) issues.push({ path: 'endDate', code: 'invalid_date' });

  if (start && end) {
    if (end.getTime() <= start.getTime()) {
      issues.push({ path: 'endDate', code: 'must_be_after_start_date' });
    }

    const days = (end.getTime() - start.getTime()) / 86_400_000;
    if (days > 90) {
      issues.push({ path: 'endDate', code: 'range_exceeds_limit' });
    }
  }

  return issues;
}
```

In this example, the relational function compares the two values only after each date has been parsed and verified. Because the input represents calendar dates, the example uses UTC midnight to avoid comparing two date strings in the server's local time zone. For appointments representing real instants, parse timestamps with offsets or convert using a validated IANA time zone; never assume the server's time zone matches the user's time zone. In production systems, use a `PlainDate` type or a calendar-aware date-time library to avoid handling edge cases manually.

### 4.2. Conditionally required fields by contact method

Suppose a user chooses email or SMS as their primary contact channel. The rule requires exactly the contact detail matching the chosen method.

```ts
type ContactInput = {
  contactMethod: 'email' | 'sms';
  email?: string;
  phone?: string;
};

function validateContact(input: ContactInput): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const hasEmail = Boolean(input.email);
  const hasPhone = Boolean(input.phone);

  if (input.contactMethod === 'email') {
    if (!hasEmail) {
      issues.push({ path: 'email', code: 'required_for_contact_method' });
    }
    if (hasPhone) {
      issues.push({ path: 'phone', code: 'not_allowed_for_contact_method' });
    }
  }

  if (input.contactMethod === 'sms') {
    if (!hasPhone) {
      issues.push({ path: 'phone', code: 'required_for_contact_method' });
    }
    if (hasEmail) {
      issues.push({ path: 'email', code: 'not_allowed_for_contact_method' });
    }
  }

  return issues;
}
```

This snippet assumes the fields have already passed type, length, and format checks. If the product allows storing both email and phone while choosing only one delivery channel, specify a different rule: the secondary contact field is allowed to be stored, and `contactMethod` only determines which channel is used. Validators must reflect the actual API contract rather than assuming secondary fields are always forbidden.

### 4.3. Relationship between payment method and payment data

If `paymentMethod` is `card`, the request requires a valid payment token; if `bank_transfer`, the request may require a reference code per the provider's workflow. Do not accept all fields simultaneously and let the payment layer guess which field is active.

A good design models choices using an explicit discriminated structure:

```ts
type PaymentDetails =
  | { method: 'card'; paymentToken: string }
  | { method: 'bank_transfer'; transferReference: string };
```

The schema parser must reject fields incompatible with the selected branch and validate token/reference formats. The server must still verify the token, amount, currency, and transaction status with the payment provider. A well-formed token does not prove a transaction has been paid.

## 5. Canonicalization before comparison

Two fields can represent the same value in multiple ways. If cross-field checks operate on different representations, the application can make wrong decisions or leave layers interpreting data inconsistently.

Examples:

- Normalize country codes and currency codes to canonical form against supported lists before looking up corresponding rules.
- Parse dates and timestamps into semantically explicit date/time types before comparing.
- Canonicalize paths per OS rules before verifying whether two paths match or reside within the same allowed directory.
- Normalize Unicode per the field's policy before checking duplicates or comparing identifiers.

Canonicalization does not mean stripping suspicious characters until a string looks valid. Never apply one uniform transformation to every field: display names, emails, passwords, identifiers, and file paths have distinct requirements. For passwords, typically compare the exact value entered by the user after protocol decoding; arbitrarily trimming, changing case, or normalizing can alter the secret the user intended to set.

After normalization, use the exact same canonical value for validation, lookup, and storage. If the validation layer checks one value while the data access layer uses the unnormalized value, bypass vulnerabilities can arise due to two divergent interpretations.

## 6. Cross-field checks against existing state and access control

Checking multiple fields within a request is often insufficient when rules depend on stored data. For example, a request includes `orderId`, `tenantId`, and `newOwnerId`; all three are validly formatted, yet the sender may not own the order or may lack permission to transfer ownership.

Apply these principles:

- Obtain user identity and tenant from the verified session or token; never use payload values as an authentication source.
- Load resources scoped to what the user is permitted to access, such as querying orders within the current tenant rather than loading globally and trusting a client-supplied `tenantId`.
- Check permissions for the specific action and current resource state.
- Accept only mutable fields per the endpoint contract. Never bind the entire request into an entity containing `ownerId`, `role`, `isAdmin`, `tenantId`, or internal state.
- When a rule spans multiple records, use transactions or appropriate consistency mechanisms to check and update the same logical state together.

For instance, checking `availableSeats >= requestedSeats` and updating seat count afterward can suffer from a race condition if two requests run concurrently. Both requests may see enough seats and both get accepted. Perform conditional updates inside a transaction, using appropriate locks or database constraints to ensure seat counts never become negative or exceed limits.

Simple invariants across columns can be additionally protected with database constraints, such as `end_date > start_date`. For rules spanning multiple records or continuously changing state, design transactions/isolation levels or atomic operations; a single pre-write validation pass cannot guarantee state remains unchanged.

## 7. Partial-update APIs and missing data

`PATCH` APIs present a distinct challenge: requests typically send only the fields intended to be changed. You cannot assume a missing field means `null`, an empty string, or the previous value.

For example, a resource currently has `startDate` and `endDate`. The client sends only a new `endDate`. The validator must check the new `endDate` against the existing `startDate` in the resource after applying the update, while also verifying the user has permission to modify that field.

A safe workflow for `PATCH`:

1. Parse the payload against the updatable schema; clearly distinguish missing fields, `null`, and explicit values.
2. Load current state within the scope the user is permitted to access.
3. Construct the resulting object by applying only permitted updatable fields; never blindly merge the payload onto the entire entity.
4. Validate individual fields and all cross-field relationships on the complete resulting object.
5. Re-check authorization, state, and dynamic invariants.
6. Persist changes inside a transaction or with version preconditions to prevent concurrent overwrites.

Never allow clients to omit a critical field to bypass cross-field checks. For rules depending on existing data, always use the current state read and verified by the server.

## 8. Error handling and output protection

When a cross-field relationship is invalid, the response should identify the relevant field or group of fields with a stable error code, such as `endDate: must_be_after_start_date`. This enables clients to render errors in the right place and simplifies testing.

There is no need to echo back raw user-supplied values, secrets, tokens, internal paths, or the entire parsed object. Do not log raw payloads containing passwords, payment information, or personal data. You may log error codes, endpoints, correlation IDs, and categorized field names; if storing data for investigation is necessary, enforce dedicated access and retention policies.

Error messages are also output data. If rendering field names, values, or error messages in a web UI, use templates with HTML auto-escaping. When returning JSON, use a standard serializer. When logging, use structured logging and handle control characters. Passing cross-field validation does not make data safe in HTML, JavaScript, URLs, JSON, SQL, shells, or logs.

## 9. Testing field combinations

Relational testing must cover combinations, not just lists of valid values for individual fields.

| Test category | Examples |
|---|---|
| Valid cases | End date after start date; contact method has matching contact detail |
| Boundaries | Equal dates; duration exactly at limit; quantity equal to cap |
| Contradictions | SMS selected with only email sent; card selected with bank transfer details sent |
| Conditional omissions | Home delivery enabled without address; TLS enabled without certificate |
| Mutual exclusion | Sending two identifiers simultaneously when the contract requires exactly one |
| Normalization | Country codes in different cases; equivalent Unicode forms; timestamps with different offsets |
| Privilege spoofing | Modifying `tenantId`, `ownerId`, `role`, or status in the payload |
| Partial updates | Changing only `endDate`; sending `null`; omitting required fields from a PATCH payload |
| Concurrency | Two requests simultaneously booking the last seat or modifying the same state |
| Output and logs | Errors do not reflect secrets; control characters do not forge logs; response remains valid JSON |

With many fields and conditional branches, write decision tables or per-rule tests so combinations are not missed. Property-based testing can generate diverse inputs and verify that invariants always hold—for example, every accepted date range satisfies `endDate > startDate`. Integration tests must confirm that constraints and transactions protect data under concurrent requests.

## 10. Implementation checklist

- [ ] Every cross-field rule is clearly stated as a testable condition.
- [ ] Schema limits types, size, nesting depth, permitted fields, and duplicate-key handling.
- [ ] Fields are parsed and canonicalized per policy before comparison.
- [ ] Cross-field checks cover ordering, ranges, dependencies, mutual exclusion, and aggregation where applicable.
- [ ] Missing fields, `null`, empty values, and disallowed fields are distinguished.
- [ ] Validation executes on the server; client-side UI checks only support user experience.
- [ ] Authoritative identities, tenants, roles, and states are obtained from verified server sources.
- [ ] Rules involving existing state are checked within transactions or appropriate atomic mechanisms.
- [ ] `PATCH` APIs validate the resulting object after applying updates to current state.
- [ ] Errors do not leak sensitive data; all output is still contextually encoded or serialized.
- [ ] Tests cover valid, invalid, boundary, spoofing, partial-update, and concurrent-race combinations.

Cross-field validation turns business contracts into server-enforced invariants. Explicitly identify interdependent fields, compare consistently parsed and normalized values, and enforce authorization and state checks before writing or taking action. In doing so, a set of fields that appear valid individually cannot form a contradictory request or cross a security boundary.
