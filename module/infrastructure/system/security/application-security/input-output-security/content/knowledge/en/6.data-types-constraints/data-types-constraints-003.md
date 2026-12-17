# Nullable, Default, and Required Fields

A data field can be absent, have the value `null`, contain an empty string, or take a default value. These states are often lumped together as “no data”, yet they carry different meanings in APIs, application logic, and databases. If the system interprets them inconsistently, users can unintentionally delete data, bypass required-field checks, overwrite configurations, or trigger an unsafe default.

In application security, you must explicitly determine **whether a field is required to be present**, **whether `null` is allowed**, and **at which layer defaults are applied**. These three questions are independent. A field may be required to appear while still allowing `null`; a field may be optional yet reject `null` if sent; and an optional field may receive a server-controlled default.

This lesson explains how to design these rules across the API contract, storage, partial updates, and output responses. The goal is to keep data consistent, prevent validation bypasses, and stop default values from weakening security policies.

## 1. Distinguishing field states

Start by distinguishing four common states:

| State | Example in JSON | Common meaning |
|---|---|---|
| Absent | `{}` | Client did not send the property. The server may keep the existing value, apply a default, or return an error depending on the contract. |
| Present as `null` | `{"nickname": null}` | Client explicitly indicates no value or requests clearing the value, if the API defines it that way. |
| Empty value | `{"nickname": ""}` or `{"tags": []}` | Property is present with empty content. May be valid or invalid depending on type and business rules. |
| Present with value | `{"nickname": "Lan"}` | Property is present with concrete data that must be validated against the schema. |

In JavaScript, `undefined` usually represents an unset property or missing result, whereas `null` is an explicitly represented value. JSON has no `undefined` literal; properties with value `undefined` are typically omitted when serializing an object. Consequently, you cannot rely on a truthy/falsy check to distinguish these states.

For example, the expression `if (!input.limit)` treats `0`, `null`, `undefined`, and an empty string as the same case. If `0` is a valid value, or if `null` means clear, that check causes bugs. Check property presence separately from type-specific value validation.

## 2. Required, nullable, and optional are three independent concepts

These terms answer distinct questions:

- **Required:** must the property appear in the payload or record?
- **Nullable:** if the property appears, is `null` accepted?
- **Optional:** may the property be omitted in the current context?

| Contract | Absent | `null` | Valid value |
|---|---|---|---|
| Required, non-nullable | Reject | Reject | Accept after validation |
| Required, nullable | Reject | Accept | Accept after validation |
| Optional, non-nullable | Accept per API rules | Reject if sent | Accept after validation |
| Optional, nullable | Accept | Accept | Accept after validation |

For example, `middleName` may be optional and nullable because a user may omit it or deliberately leave it blank per policy. `createdAt` is typically required and non-nullable in stored records, yet clients must not send it during account creation because the server generates it. `marketingConsent` may be required in a request to record an explicit choice, and consent must never be inferred from omitting the field.

Therefore, “required” in the UI, “required” in a request schema, “NOT NULL” in the database, and “server-generated” are rules at different layers. They should not be treated as synonyms.

## 3. Where are default values applied?

A default is a value chosen by the system when data is not provided under a defined condition. Defaults may be applied at:

1. **User interface:** pre-filling values to assist users. Clients can still alter or remove fields, so this is not a security control.
2. **Application/API:** the server applies a default when a property is absent, per the endpoint contract.
3. **Database:** a column with `DEFAULT` receives a value when an insert omits the column or specifies `DEFAULT`.
4. **Deployment configuration:** the application chooses operational defaults when optional environment variables or config files omit a value.

Clearly designate which layer owns applying the default. If the client, API, and database each have different defaults, the result may depend on which path a request takes. For example, if the UI displays `timezone=Asia/Ho_Chi_Minh`, the API defaults to UTC, and the database has another default, records created via the UI and via an integration can carry different meanings.

### 3.1. Defaults do not replace validation

A default value must also satisfy the schema, business rules, and security policy. Do not use defaults to mask missing required data. If a field requires user confirmation, pre-filling a default can manufacture false consent. If a field governs privileges, tenant, owner, or identity, letting the client pick it or accidentally receive a default can lead to broken authorization.

Fields such as `role`, `isAdmin`, `tenantId`, `ownerId`, `approved`, `mfaEnabled`, or encryption policies require an authoritative server-side source. Having a safe default does not mean the client is allowed to send that field. For instance, an application may assign an initial role per signup policy, but it must derive the role from the account-creation flow and never bind `role` directly from the request.

Defaults should be chosen deliberately, documented, tested, and observable in operations. For critical security decisions, prefer failing closed when configuration data is missing rather than falling back to a value that lowers protection.

### 3.2. Distinguishing absent fields from `null` when applying defaults

The API contract must specify when a default applies. A common rule is:

- Absent property: apply the default if the field is allowed to be optional.
- Property set to `null`: accept, reject, or interpret as clear per field definition.
- Property set to empty string or empty array: validate per content rules; do not automatically treat as absent.

In JavaScript, the `??` operator replaces both `null` and `undefined`; it fits when both states are designed to share the same meaning. The `||` operator also replaces `0`, `false`, and `''`, making it usually inappropriate for defaults on fields where those values are valid.

```ts
// If limit = 0 is valid, do not use: const limit = input.limit || 20;
const limit = input.limit ?? 20;
```

When you must distinguish `null` from an absent property, check property presence before applying a default:

```ts
type PreferencesInput = {
  pageSize?: number | null;
};

function resolvePageSize(input: PreferencesInput): number {
  if (!Object.hasOwn(input, 'pageSize')) {
    return 20; // Absent: use server-defined default.
  }

  if (input.pageSize === null) {
    throw new Error('pageSize cannot be null');
  }

  const value = input.pageSize;
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 1 || value > 100) {
    throw new Error('pageSize is outside the allowed range');
  }
  return value;
}
```

The example assumes the schema has already ensured the supplied value is a number or `null`. In production code, parse untrusted input before calling this function and avoid echoing raw payloads into error messages or logs.

## 4. Required and nullable in API contracts

In JSON Schema, the `required` list specifies which properties must appear. The property's type specifies whether `null` is allowed. These two rules are declared separately.

The example below requires both `email` and `displayName` to appear, but only `displayName` permits `null`:

```json
{
  "type": "object",
  "required": ["email", "displayName"],
  "properties": {
    "email": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    },
    "displayName": {
      "type": ["string", "null"],
      "maxLength": 80
    }
  },
  "additionalProperties": false
}
```

In this example, omitting `displayName` is an error because it is in `required`; sending `displayName: null` is valid because its type permits `null`. `email` must both appear and be a valid email string. Ensure the validator is configured to enforce `format: email`, as some implementations treat `format` purely as an annotation. Schemas must be enforced by a real server-side validator; documenting them in API specs or checking them in the UI will not stop forged requests.

With OpenAPI, use the exact schema version and syntax corresponding to how nullability is described. Never copy `nullable` declarations across versions without verifying how client generators, validators, and gateways interpret them. Inspect the generated schema and write contract tests for absent, `null`, empty, and populated cases.

### 4.1. Do not treat schema `default` as a write operation

In JSON Schema, the `default` keyword is often merely an annotation suggesting a value. Not every validator inserts that value into the input object. The application must explicitly decide whether to apply defaults, when to apply them, and on which copy of the data. If a library mutates objects automatically, understand that behavior and test it to avoid cross-environment differences.

Do not let a default in API docs imply the server has definitely assigned that value. If the application does apply defaults, reflect that consistently in server logic, responses, and contract documentation.

## 5. Null in the database

In SQL, `NULL` denotes an unknown or missing value according to column semantics; it is not the same as `0`, an empty string, or `false`. Ordinary comparisons with `NULL` do not return true/false intuitively—they evaluate to unknown. Therefore, use `IS NULL` or `IS NOT NULL` to test for it.

```sql
-- Incorrect for finding NULL values:
SELECT id FROM users WHERE phone = NULL;

-- Use the NULL check:
SELECT id FROM users WHERE phone IS NULL;
```

SQL uses three-valued logic (true, false, unknown). This affects `WHERE`, `JOIN`, `CASE` expressions, and constraints. For instance, a `CHECK` constraint usually rejects a row only when the expression evaluates to false; an expression evaluating to unknown due to `NULL` may still pass. If a column must always hold a value, declare `NOT NULL` explicitly rather than expecting `CHECK` to block nulls.

### 5.1. DEFAULT does not mean automatically replacing NULL

Example:

```sql
CREATE TABLE user_preferences (
  user_id BIGINT PRIMARY KEY,
  page_size INTEGER NOT NULL DEFAULT 20,
  marketing_consent BOOLEAN NOT NULL
);

-- Omit page_size: the database applies DEFAULT 20.
INSERT INTO user_preferences (user_id, marketing_consent)
VALUES (101, FALSE);

-- Explicitly pass NULL: violates NOT NULL, not replaced with 20.
INSERT INTO user_preferences (user_id, page_size, marketing_consent)
VALUES (102, NULL, FALSE);
```

In standard SQL, defaults are applied when a column is omitted from the insert column list or when the `DEFAULT` keyword is given. If `NULL` is passed explicitly, the column receives `NULL` and the `NOT NULL` constraint determines whether to reject it. Syntax details may vary across DBMSs, so verify against the database in use.

### 5.2. Protecting invariants at the storage layer

API validation returns friendly errors, yet data can be written via batch jobs, migrations, integrations, or another service. Critical invariants should also be enforced in the database using `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and proper transactions.

For example, if both dates are required and the end date must follow the start date:

```sql
CREATE TABLE reservations (
  id BIGINT PRIMARY KEY,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  CONSTRAINT reservations_valid_range
    CHECK (end_date > start_date)
);
```

`NOT NULL` ensures both fields have values; `CHECK` enforces the relationship between them. Both safeguards serve distinct purposes. If fields are permitted to be nullable, explicitly document what null combinations mean and write matching constraints rather than accidentally relying on SQL's unknown behavior.

## 6. Handling creation, replacement, and partial updates

The meaning of absent, `null`, and default also depends on the API operation. A sound contract defines behavior per request type.

| Operation | Absent field | Field set to `null` |
|---|---|---|
| Create (POST) | Reject if required; apply default if optional and default rules exist | Accept or reject according to nullability |
| Full replacement (PUT) | Usually interpreted as omitting the property from the new representation; handle per replacement contract | May set value to null if nullable |
| Partial update (PATCH) | Usually means keeping the existing value | May mean clearing the value or setting null; must be explicitly defined |

For PATCH, a common convention is: absent = unchanged; `null` = clear the value if nullable; concrete value = update after validation. However, some patch formats or APIs have their own rules. Do not infer behavior from the HTTP method name alone; follow the published media type and API contract.

### 6.1. Building PATCH objects without losing meaning

```ts
type Profile = {
  displayName: string | null;
  phone: string | null;
};

type ProfilePatch = {
  displayName?: string | null;
  phone?: string | null;
};

function applyProfilePatch(current: Profile, patch: ProfilePatch): Profile {
  const next = { ...current };

  if (Object.hasOwn(patch, 'displayName')) {
    next.displayName = patch.displayName ?? null;
  }

  if (Object.hasOwn(patch, 'phone')) {
    next.phone = patch.phone ?? null;
  }

  return next;
}
```

The snippet defines both `null` and `undefined` (when the property exists) as setting the value to `null`; a real API may reject `undefined` or accept only JSON where `undefined` cannot arrive over the wire. After applying the patch, validate the entire resulting object, verify permission to modify each field, and persist within a transaction or with optimistic locking to avoid overwriting concurrent updates.

Never merge a request payload directly into a storage entity. Doing so can let clients submit internal fields such as `role`, `tenantId`, `ownerId`, `createdAt`, or `isVerified`. Use separate DTOs/schemas per operation and allowlist updatable fields.

## 7. Common security pitfalls

### 7.1. Absent fields treated as consent

If `marketingConsent` or a privacy-related preference is omitted, the system should not default it to `true`. Store explicit states per policy: undecided, declined, or consented. Never use defaults to infer user consent.

### 7.2. Unsafe privilege or tenant defaults

If an API accepts optional `role` or `tenantId` and applies a default based on payload or record order, callers may create data in unauthorized scopes. The server must determine tenant from the authenticated identity and assign roles through an authoritative provisioning flow. Defaults are not an authorization mechanism.

### 7.3. Null bypassing checks

Logic like `if (user.mfaEnabled !== false)` can treat `null` or an absent value as MFA enabled. Conversely, `if (!user.mfaEnabled)` conflates false, null, and absent. For security flags, define explicit types and states, migrate legacy data cleanly, and fail closed when state is unknown.

### 7.4. Defaults masking configuration errors

If `ENCRYPTION_KEY` is missing and the application falls back to a hardcoded key or weak value to keep running, data can be encrypted with a shared or known secret. For required security configuration, the application should refuse to start or disable the feature safely and emit operational alerts; never hardcode secret defaults in source code.

### 7.5. NULL vs. empty causing business drift

If the database uses `NULL` to represent “unverified”, while the application turns `NULL` into an empty string or false on read, the business layer may make different decisions from the storage layer. Maintain a consistent state model and explicit boundary conversions.

## 8. Defaults in configuration and environment variables

Environment variables are always strings and may be absent. Distinguish unset variables, variables set to an empty string, and variables set to a value string. For optional settings like `LOG_LEVEL`, the application may apply an allowlisted default such as `info`. For required settings like token signing keys, database credentials, or encryption secrets, a missing value must be treated as a configuration error.

Example:

```ts
function readLogLevel(raw: string | undefined): 'error' | 'warn' | 'info' {
  if (raw === undefined) return 'info';

  const allowed = new Set(['error', 'warn', 'info']);
  if (!allowed.has(raw)) {
    throw new Error('LOG_LEVEL is invalid');
  }
  return raw as 'error' | 'warn' | 'info';
}

function requireSigningKey(raw: string | undefined): string {
  if (raw === undefined || raw.length === 0) {
    throw new Error('SIGNING_KEY is required');
  }
  return raw;
}
```

Never write secret values into errors, logs, or diagnostics pages. Never use an empty string as a stand-in for a missing secret. When configuration is merged from multiple sources, define precedence explicitly and prevent lower-trust sources from overriding security-critical fields.

## 9. Serialization and output: omit fields or return null?

On the output side, omitting a field and returning a field as `null` also carry different meanings. Clients may read absent as not provided or outside the representation, whereas `null` explicitly signals no value. Some APIs omit fields to hide information the caller lacks permission to view.

Define response schemas and apply allowlists per access level. Never serialize an entire internal entity hoping sensitive fields will somehow disappear. Fields such as password hashes, reset tokens, access tokens, internal notes, configuration secrets, and sensitive metadata must be stripped at the response-building layer. When a nullable field is returned, ensure a `null` value does not leak internal state the caller should not know.

When producing JSON, use a standard serializer. When rendering values in HTML, JavaScript, or URLs, still encode for the target context. `null`, empty strings, and defaults are all data that can reach output; validation does not replace output encoding.

## 10. Testing and operations

For every field, test at least these cases:

1. Completely absent.
2. Value is `null`.
3. Empty string, empty array, or empty object if allowed by type.
4. Default applied, and client sending a value matching the default.
5. Wrong type, out-of-bounds, oversized, or containing unusual characters.
6. Client attempting to send server-managed fields.
7. PATCH omitting the field, sending null, and sending a new value.
8. Database insert omitting the column, specifying `DEFAULT`, passing `NULL`, and violating constraints.
9. Serialization returning absent/null per contract without leaking sensitive fields.

Integration tests should verify that API validators and database constraints agree. Migration tests should check legacy rows containing `NULL`, empty strings, or newly introduced defaults; never convert historical data automatically without confirming business meaning. When changing a column's nullability or default, roll out migrations in an order compatible with running application versions.

Monitor validation and constraint failures by error code, categorized field name, and endpoint. Avoid logging full raw payloads, passwords, tokens, or personal data. When default changes can alter behavior or access control, record configuration versions and the actor/process performing the change for auditing.

## 11. Design checklist

- [ ] Every field has explicit rules for required, nullable, optional, and empty.
- [ ] Absent, `null`, empty string, false, zero, and empty array are distinguished.
- [ ] Defaults have a clear owning layer and are applied under documented conditions.
- [ ] Defaults never substitute for validation or manufacture consent, identity, tenant, or privileges.
- [ ] API schemas separate the `required` list from whether the type allows `null`.
- [ ] Server-side validators enforce the schema; do not rely on the UI or API documentation.
- [ ] JavaScript logic never uses truthy/falsy checks to merge distinct states.
- [ ] SQL `DEFAULT`, `NOT NULL`, and `CHECK` are understood and used for their intended purpose.
- [ ] PATCH distinguishes omitting a field, setting null, and updating a value; validate the resulting object.
- [ ] DTOs and response schemas prevent clients from modifying or reading internal fields.
- [ ] Required security configuration fails closed when missing; secrets never have weak or hardcoded defaults.
- [ ] Tests cover absent, null, empty, default, invalid values, database constraints, and serialization.

Nullable, default, and required describe three separate facets of a data contract. Defining each clearly across the API, application logic, and database enables consistent handling of missing data, protects authoritative fields, and prevents defaults or `null` from inadvertently altering security decisions.
