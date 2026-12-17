# Validating Unknown Fields Against the API Contract

JSON objects often have many properties, yet an API should accept only the properties permitted by the endpoint's contract. When a client sends an undefined field, the server needs an explicit policy: reject, ignore in a controlled manner, or accept within a dedicated extension area. Letting a parser or ORM decide on its own can lead to compatibility errors, mass assignment, overwriting of sensitive attributes, or interpretation discrepancies across layers.

Unknown field checking is part of input validation. It verifies the allowed object shape before the application maps data into models, executes business logic, or persists records. The policy must align with the API version and message kind. State-changing requests typically require a strict contract; consumers reading events or responses may need forward compatibility if the contract permits ignoring extension fields.

This lesson sits within protecting untrusted data in the JSON context. The objective is to validate properties against a schema, keep out-of-contract data away from sensitive logic, and handle API changes without introducing ambiguous behavior.

## Target Outcomes

After this lesson, developers will be able to:

- Explain what an unknown field is and why runtime validation is necessary.
- Choose a reject, ignore, or extension-namespace policy based on API type and version.
- Validate fields across all nested objects, not just the root object.
- Prevent mass assignment and issues arising from unsafe object merging.
- Design JSON schemas with explicit rules for additional properties.
- Handle new fields during client, server, and message consumer upgrades.
- Avoid parser differentials such as duplicate keys, typed keys, or unusual Unicode representations.
- Return errors and write logs safely without reflecting untrusted values.
- Test unknown fields in requests, responses, events, and nested objects.

## 1. What Is an Unknown Field?

A field is considered unknown when its property name does not appear in the data contract of the schema or API version being processed.

For example, a profile update endpoint publishes only the displayName and locale fields:

~~~json
{
  "displayName": "An",
  "locale": "vi-VN",
  "isAdmin": true
}
~~~

In this example, isAdmin is an unknown field if the contract does not define it. The server must not automatically treat that field as a valid property merely because the JSON parser can read it.

Distinguish among:

- **Known field:** a property defined in the schema and permitted at the current location.
- **Unknown field:** a property not published by the schema for that object.
- **Known but forbidden field:** a property that exists in an internal model yet may not be submitted by the current caller or endpoint, such as role, tenantId, or createdAt.
- **Extension field:** a property residing inside an extension area explicitly permitted by the contract, with its own namespace and rules.

A field existing in the database or an internal class does not mean it is permitted in an API request. An API contract is a per-operation allowlist, not a mirror of the entire persistence model.

### 1.1 Unknown Fields Differ from Invalid Field Values

If the schema defines quantity as an integer yet the client sends quantity as a string, that is a known field with the wrong data type. If the client sends qtyTotal when the schema only defines quantity, that is an unknown field.

These two cases can return different error codes and help the client fix the exact issue:

| Case | Example | Check |
|---|---|---|
| Unknown field | isAdmin is not in the schema | Check property name set |
| Wrong type | quantity is a string instead of a number | Runtime type check |
| Out-of-range value | quantity = -5 | Constraint check |
| Field forbidden in operation | role exists in model but cannot be updated | Per-endpoint/permission allowlist |
| Missing field | Required displayName is absent | Required check |

Do not collapse all errors into a single casting step or silently drop fields. Identify the cause according to the contract.

## 2. Why Unknown Fields Must Be Checked

### 2.1 Preventing Mass Assignment

Mass assignment occurs when an application passes a request object directly into a model or ORM. If the model has sensitive attributes, a client can send extra fields that the endpoint never intended to allow modifying.

Unsafe example:

~~~ts
// Unsafe: body may contain unintended properties.
await userRepository.update(userId, request.body);
~~~

If the model includes role, isActive, tenantId, passwordHash, or approvalState, an operation intended only to update a profile could inadvertently alter those properties.

The safe approach is validating against a schema and mapping each permitted field explicitly:

~~~ts
const input = parseUpdateProfile(request.body);

await userRepository.update(userId, {
  displayName: input.displayName,
  locale: input.locale
});
~~~

Do not pass the entire request object into an ORM, entity, configuration, or permission object. Stripping unknown fields is one layer of defense; explicit field-by-field mapping remains essential.

### 2.2 Avoiding Overwrites of Security-Controlling Properties

Certain fields must be determined by the server:

- role and permissions.
- active tenantId or organizationId.
- ownerId and accountId.
- approval state.
- verified, locked, or suspended flags.
- createdAt, updatedAt, and audit metadata.
- internal fields used for routing or policy enforcement.

If an endpoint does not allow callers to update a field, exclude it from the request schema. Do not rely solely on client UI to hide fields. Clients can craft JSON requests with any property.

### 2.3 Reducing Discrepancies Across Layers

An API gateway, validator, service, and ORM may handle unfamiliar fields differently. For example:

- The gateway preserves all properties.
- The validator ignores unknown properties.
- The service merges the object into a model.
- The ORM persists certain fields or processes nested relations.

When layers lack the same contract, data may be ignored in one place yet take effect in another. Explicit validation at the boundary and mapping into internal DTOs reduces this risk.

### 2.4 Preventing Parser Abuse and Excess Data

A client can send thousands of fields, huge field names, or deeply nested structures. If the server processes, logs, or echoes back all content, the request can exhaust resources and create log noise.

Bound field counts, field name lengths, request sizes, object depth, and array element counts. Unknown fields should not be copied verbatim into responses or logs.

## 3. Choosing a Policy: Reject, Ignore, or Extension

No single policy fits every JSON message. The contract must state clearly how the server handles unfamiliar fields.

| Policy | Behavior | Suitable when | Risks to manage |
|---|---|---|---|
| Reject | Reject objects containing unknown fields | Commands, data-writing requests, security configurations | Older clients may break if the server adds fields to a request contract without coordination |
| Ignore | Ignore unknown fields | Consumers reading responses/events requiring forward compatibility | Clients may ignore critical fields if the contract evolves improperly |
| Extension namespace | Allow extension fields only inside a defined area | Plugins, vendor metadata, or extensibility features | Must bound namespaces, sizes, types, and usage permissions |

### 3.1 Reject Unknown Fields

Rejection suits cases where a client sends a command or state-changing request. It helps detect:

- Typos in field names.
- Clients using the wrong API version.
- Forbidden fields being submitted.
- Out-of-contract payload modifications.
- Mapping bugs between client and server.

For example, a money-transfer API only accepts sourceAccountId, destinationAccountId, amountMinor, and currency. If a request also includes approvedBy or bypassLimit, the server should reject it rather than silently ignoring it.

Rejection also surfaces integration bugs early. The client receives an unknown_field code and can fix the request instead of assuming the operation succeeded while the server ignored part of the data.

### 3.2 Ignore Unknown Fields

Ignoring may be appropriate for consumers reading responses or events when the contract explicitly declares new fields as optional and older consumers are permitted to skip them.

For example, a profile response might add avatarColor. Older clients do not need the new field to display the remaining fields. In that case, ignoring unfamiliar fields lets older clients continue working.

However, ignoring is unsafe if a new field carries mandatory meaning for deciding an action. For example, if the server adds requireStepUpAuth and an older client ignores it, the client might proceed without performing the new verification step. For security-impacting changes, use versioning, capability negotiation, or fail-closed contracts.

Do not use ignore as an excuse to skip schema design. Ignore only when consumers can continue accurately and safely without knowing the new field.

### 3.3 Extension Namespace

If an API needs to permit extensible metadata, reserve a dedicated field to hold extensions:

~~~json
{
  "displayName": "An",
  "extensions": {
    "vendor.example/color": "blue",
    "vendor.example/source": "import"
  }
}
~~~

The contract may allow keys inside extensions to vary, yet it must still specify:

- Accepted namespaces.
- Permitted data types and maximum sizes.
- Maximum number of extensions.
- Whether nested objects are allowed.
- Which extensions may influence business logic.
- Whether extensions are persisted, returned, or forwarded.
- Duplicate-key handling and versioning.

Do not let extensions arbitrarily control permissions, tenants, transaction values, or security states. If extensions are merely metadata, keep them separate from business models and never merge them into application-control objects.

## 4. Policies Depend on Message Type

Distinguish producers sending requests from consumers reading responses or events.

| Data type | Typically suitable policy | Rationale |
|---|---|---|
| Write command | Reject unknown fields | Prevents out-of-contract operations and mass assignment |
| Privilege/state-changing request | Strict reject and field allowlist | Unfamiliar fields may target sensitive attributes |
| Deployment configuration | Reject or explicit schema versioning | Prevents typos from creating configs presumed applied |
| API response to client | May ignore optional unknown fields | Allows server to add fields unused by older clients |
| Event queue | Ignore optional fields per schema version; isolate unknown event types | Supports skewed producer/consumer deployments |
| Plugin extension | Accept only defined extension area | Enables controlled extensibility |

Policies must be documented in the API contract. Do not assume every request must reject or every response must ignore.

### 4.1 Producers and Consumers Can Have Different Policies

A server producing responses can add a new field without breaking older clients if clients are designed to ignore unknown fields. Yet if a client sends a new field to an older server, a strict server may reject the request.

That is not necessarily a bug. Design deployment ordering and compatibility:

1. Release a server that accepts the new field as optional without requiring clients to send it.
2. Deploy the server across supported nodes.
3. Wait for rollout completion or confirm all nodes accept the field.
4. Deploy clients sending the new field.
5. Require the new field only after supported clients have upgraded or the endpoint has been versioned.

If ordered rollouts are not possible, use a new API version or capability negotiation.

Do not assume "adding a field is always backward-compatible". Compatibility depends on data direction, unknown-field policy, and the new field's semantics.

## 5. Checking Unknown Fields at Every JSON Level

A root object may be valid while a nested object inside it still contains out-of-contract fields.

Example:

~~~json
{
  "profile": {
    "displayName": "An",
    "locale": "vi-VN",
    "permissions": {
      "admin": true
    }
  }
}
~~~

If the schema defines only profile.displayName and profile.locale, both permissions on profile and admin in the child object must be examined. Do not check keys only at the root.

Rules:

- Each object in the schema has its own unknown-field policy.
- Recursively validate nested objects against the schema.
- For arrays containing objects, validate every element against the item schema.
- For maps/dictionaries with dynamic keys, define key patterns, value types, key limits, and size bounds.
- Never allow an unknown object to pass through a deep merge into an internal model.
- Bound depth and element counts to prevent resource-exhausting payloads.

A field might be allowed inside extensions yet forbidden at the root. Field placement is part of the contract.

## 6. Using JSON Schema to Specify Properties

JSON Schema can describe objects and additional-property policies. In common dialects, additionalProperties defaults to allowing undeclared properties. If you want to reject unknown fields, configure an explicit policy.

Strict schema example:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "locale": {
      "type": "string",
      "enum": ["vi-VN", "en-US"]
    },
    "preferences": {
      "type": "object",
      "properties": {
        "emailUpdates": {
          "type": "boolean"
        }
      },
      "required": ["emailUpdates"],
      "additionalProperties": false
    }
  },
  "required": ["displayName"],
  "additionalProperties": false
}
~~~

In this example:

- Root accepts only displayName, locale, and preferences.
- preferences accepts only emailUpdates.
- Unknown fields at the root or inside nested preferences are rejected.
- Data types and constraints are verified alongside field names.

Without declaring additionalProperties: false, the validator may accept unlisted properties depending on schema and configuration. Never assume listing properties automatically makes an object strict.

### 6.1 Be Careful with Schema Composition

When using allOf, oneOf, anyOf, or reusable sub-schemas, additionalProperties may see only properties declared in the same local schema scope. This can cause fields declared in another branch to be flagged as unknown unintentionally.

In JSON Schema 2020-12, unevaluatedProperties can be useful to constrain properties not evaluated by any applicable sub-schemas. However, you must understand the dialect, validator, and how composition behaves. Do not copy a strict configuration from a simple example into a complex schema without testing.

With OpenAPI, verify which JSON Schema version is supported and how generators/validators interpret additionalProperties. Test the actual schema in the runtime your API uses.

### 6.2 Explicitly Allowing Dictionaries with Dynamic Keys

Some objects are genuinely maps with dynamic key names, such as translations by locale or metadata by product code. A fixed properties list cannot enumerate every key, yet boundaries must still be defined.

Example:

~~~json
{
  "labels": {
    "vi-VN": "Hồ sơ",
    "en-US": "Profile"
  }
}
~~~

The schema can use additionalProperties with a value schema, patternProperties, or a dedicated map definition to restrict:

- Keys matching a published pattern.
- Values restricted to strings.
- Key and value lengths.
- Maximum entry count.
- Preventing keys from controlling privileges or accessing internal objects.

Allowing dynamic keys does not mean allowing arbitrary structures.

## 7. Runtime Validation in Code

TypeScript interfaces do not validate JSON data at runtime. Network data must be validated at runtime before use.

Example function checking fields at the root:

~~~ts
type UpdateProfileInput = {
  displayName: string;
  locale?: "vi-VN" | "en-US";
};

const allowedKeys = new Set(["displayName", "locale"]);

function assertNoUnknownFields(
  value: Record<string, unknown>
): void {
  const unknown = Object.keys(value).filter(
    (key) => !allowedKeys.has(key)
  );

  if (unknown.length > 0) {
    throw new UnknownFieldError(unknown);
  }
}

function parseUpdateProfile(raw: unknown): UpdateProfileInput {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new Error("Expected an object");
  }

  const value = raw as Record<string, unknown>;
  assertNoUnknownFields(value);

  if (
    typeof value.displayName !== "string" ||
    value.displayName.trim().length === 0 ||
    value.displayName.length > 80
  ) {
    throw new Error("Invalid displayName");
  }

  if (
    value.locale !== undefined &&
    value.locale !== "vi-VN" &&
    value.locale !== "en-US"
  ) {
    throw new Error("Invalid locale");
  }

  return {
    displayName: value.displayName,
    ...(value.locale === undefined ? {} : { locale: value.locale })
  };
}
~~~

This example illustrates a simple object. In production applications:

- Use a maintained schema validator when schemas are complex.
- Check unknown fields in nested objects and array items.
- Bound request size before parsing and field count after parsing.
- Do not use the `in` operator to check allowed fields when only own properties should be examined; inherited properties are not JSON-sent fields.
- Do not use type assertions in place of validation.
- After parsing, create a new DTO containing only permitted fields.

### 7.1 Checking Own Properties

JSON objects hold own properties. When processing objects that might originate from sources other than JSON.parse, avoid checks that traverse the prototype chain to decide whether a field was sent.

Use Object.hasOwn(object, key) when confirming a property is an own property. When handling objects from unfamiliar parsers or libraries, verify the prototype and how objects are constructed before checking.

Do not use prototype-chain checks such as the `in` operator to determine whether a client sent a field, because it can also return true for inherited properties.

## 8. Avoiding Prototype Pollution and Unsafe Object Merging

Certain keys such as __proto__, constructor, and prototype must be handled carefully when objects are merged or deeply assigned into JavaScript objects. Impact depends on the parser, object structure, and merge library; JSON.parse alone does not mean every payload causes prototype pollution. Risk typically arises when an application passes untrusted keys through assignment or merge operations capable of altering prototypes or shared properties.

Controls:

- Reject unknown fields before merging.
- Do not merge request objects into configuration, permission, or model objects.
- Use newly constructed allowlist DTOs.
- For dictionaries needing arbitrary keys, consider Map or null-prototype objects such as Object.create(null).
- Use up-to-date merge libraries and test how they handle special keys.
- Explicitly reject dangerous keys if they are not part of the contract.
- Test nested objects, arrays, and deep key paths.
- Never let client-supplied keys decide method, property, or function names to invoke.

Unsafe example:

~~~ts
// Unsafe: deep-merging an untrusted payload into configuration.
deepMerge(applicationConfig, request.body);
~~~

A safer approach is parsing against a schema and assigning each permitted value into a new structure:

~~~ts
const input = parseThemePreferences(request.body);

const preferences = {
  theme: input.theme,
  compactMode: input.compactMode
};
~~~

If the application needs an open dictionary, keep it in a separate data area and never use it directly as a configuration or permission object.

## 9. Sensitive Fields Must Be Forbidden per Endpoint

Unknown-field checks only detect names absent from the schema. A field may be known system-wide yet forbidden on a specific endpoint.

For instance, a User model might have:

- displayName.
- locale.
- role.
- tenantId.
- isVerified.
- passwordHash.

The PATCH /profile endpoint should allow only displayName and locale. If a client sends role, that field is not unknown to the overall model, yet it must be rejected or treated as a forbidden field under the endpoint contract.

Create dedicated DTOs for each operation:

| Endpoint | Fields that may be allowed | Fields that must not be accepted from clients |
|---|---|---|
| Update profile | displayName, locale | role, tenantId, isVerified |
| Create order | productId, quantity, shippingAddress | totalPrice, approved, ownerId |
| Update address | street, city, postalCode | userId, verified, riskScore |
| Transfer request | destination, amount, currency | approvedBy, feeOverride, sourceOwner |
| Submit feedback | message, category | moderationStatus, internalNote |

The server obtains userId, tenantId, role, and control fields from the authenticated session or context. Never use client-supplied values as a source of authority.

## 10. Duplicate JSON Keys and Parser Differentials

A JSON object can contain the same field name multiple times:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Many JSON parsers accept this syntax and select one value, usually the last occurrence. Behavior can differ across gateways, validators, logging pipelines, and services. One layer may see the first value while another sees the last.

This is a parser differential issue. If a sensitive field is repeated, layers can reach conflicting decisions.

Controls:

- Use a parser or parser mode capable of detecting duplicate object member names if required by the contract.
- Ensure gateways, validators, and services behave consistently.
- Do not validate one parsed representation and then pass the raw body to a different parser with differing behavior.
- Test duplicate keys at root and nested objects.
- Log and reject ambiguous payloads if layers cannot guarantee identical interpretation.

Per the JSON specification, object member names should be unique to avoid undefined behavior across implementations. Do not rely on key order or a parser picking the first/last value as business logic.

### 10.1 Field Names and Unicode

API field names should typically use a restricted character set and clear convention, such as ASCII camelCase. If Unicode is allowed in keys, specify normalization, case sensitivity, and comparison rules. Do not let one layer normalize field names while another leaves them raw, as they may recognize different keys.

Do not automatically lowercase keys if the contract is case-sensitive. An unfamiliar key can look visually identical to a valid key while having different code points. For machine-to-machine APIs, ASCII conventions for property names are usually simpler and less ambiguous.

## 11. API Versioning and Compatibility

Rejecting unknown fields increases strictness but can affect deployments as APIs evolve. A versioning strategy is needed.

### 11.1 Adding a New Field to Requests

If an older server rejects unknown fields, new clients sending a new field to an older server will encounter errors. To roll out safely:

1. Add the field to the server schema while keeping it optional.
2. Deploy the server to supported nodes.
3. Wait for rollout completion or confirm all nodes accept the field.
4. Deploy clients sending the new field.
5. Make the new field required only after supported clients have upgraded or the endpoint is versioned.

If ordered rollouts are not feasible, use a new API version or capability negotiation.

### 11.2 Adding a New Field to Responses

Clients should be designed to ignore optional unknown fields if permitted by the contract. However, a new field must not carry mandatory security semantics that older clients are required to enforce.

If clients must alter behavior based on the new field, use versioning or capability negotiation. Never assume older clients will understand a new field.

### 11.3 Events and Message Queues

For versioned event schemas:

- Consumers may ignore new optional fields if explicitly stated in the contract.
- New required fields need a new schema version or published compatibility mechanism.
- Unknown event types should be isolated, dead-lettered, or handled per policy; never treat them as a default event.
- Unknown enums in fields affecting state or privileges must fail closed.
- Preserve event ID, schema version, and producer identity for investigation.
- Replaying messages after consumer upgrades must preserve idempotency.

Unknown fields and unknown event types are distinct concerns. A consumer may accept extra fields within a known event while still rejecting unsupported event types.

## 12. Handling Unknown-Field Errors Safely

A good error response helps the client fix the payload without reflecting arbitrary data.

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/unknown-field",
  "title": "Request contains unsupported properties",
  "status": 400,
  "code": "unknown_field",
  "detail": "Remove properties not present in the API contract and try again.",
  "requestId": "req_82b1d4"
}
~~~

Depending on the API, a bounded and sanitized list of unknown field names may also be returned. Never return field values, the raw body, or the full object.

Rules:

- Use stable error codes for client handling.
- Do not insert huge field names or control characters directly into HTML responses.
- Bound the number of reported unknown fields; if exceeded, return a summary message.
- Never return unknown field values.
- Do not disclose internal property names or lists of sensitive fields if doing so aids model probing.
- Use a standard JSON serializer.
- Attach a request ID to look up internal logs.
- For sensitive public APIs, consider a more generic message per policy.

### 12.1 Logs Must Not Become a Payload Dump

Internal logs may record:

- Endpoint and API version.
- Request ID or correlation ID.
- Error code unknown_field.
- Count of unknown fields.
- Bounded and escaped field names if needed for investigation.
- Authenticated client/integration ID, if permitted.

Do not log full request bodies, tokens, passwords, or unknown field values by default. If payloads must be retained for investigation, enforce a clear purpose, short retention, encryption, and restricted access.

## 13. JSON Request Processing Order

A practical pipeline may execute as follows:

~~~mermaid
flowchart TD
    A["Raw HTTP body"] --> B["Byte limits and Content-Type"]
    B --> C["Parse JSON per duplicate-key policy"]
    C --> D["Check root type"]
    D --> E["Validate schema and unknown fields"]
    E --> F["Check types and value ranges"]
    F --> G["Map to allowlist DTO"]
    G --> H["Check business rules and authorization"]
    H --> I["Execute transaction"]
    I --> J["Serialize response per contract"]
~~~

Some checks may run in the same stage, yet the ordering must guarantee:

- Never parse bodies exceeding limits.
- Never use data before schema validation.
- Never merge raw objects into models.
- Never perform side effects before authorization checks.
- Never return raw parser exceptions or raw field values.
- All responses are serialized according to the published format.

Unknown field validation is one step in the pipeline, not the entirety of API security.

## 14. Complete Example: Profile Update Endpoint

Suppose PATCH /profile permits only displayName and locale, with a policy to reject unknown fields.

~~~ts
type ProfilePatch = {
  displayName?: string;
  locale?: "vi-VN" | "en-US";
};

const allowedProfileFields = new Set([
  "displayName",
  "locale"
]);

function parseProfilePatch(raw: unknown): ProfilePatch {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new ValidationError("Expected an object");
  }

  const value = raw as Record<string, unknown>;
  const keys = Object.keys(value);

  if (keys.length === 0) {
    throw new ValidationError("At least one field is required");
  }

  const unknown = keys.filter(
    (key) => !allowedProfileFields.has(key)
  );

  if (unknown.length > 0) {
    throw new UnknownFieldError(unknown.slice(0, 10));
  }

  const result: ProfilePatch = {};

  if (Object.hasOwn(value, "displayName")) {
    if (
      typeof value.displayName !== "string" ||
      value.displayName.trim().length === 0 ||
      value.displayName.length > 80
    ) {
      throw new ValidationError("Invalid displayName");
    }

    result.displayName = value.displayName.trim();
  }

  if (Object.hasOwn(value, "locale")) {
    if (
      value.locale !== "vi-VN" &&
      value.locale !== "en-US"
    ) {
      throw new ValidationError("Invalid locale");
    }

    result.locale = value.locale;
  }

  return result;
}

async function updateProfile(
  authenticatedUserId: string,
  rawBody: unknown
): Promise<void> {
  const patch = parseProfilePatch(rawBody);

  // Use only the authenticated identity from the server context.
  await profileService.update(authenticatedUserId, patch);
}
~~~

This example demonstrates:

- Unknown fields are rejected before updating.
- Only the two published fields are mapped into the DTO.
- The user ID comes from the authenticated identity, not from the body.
- Values are validated at runtime.
- The update function receives a bounded DTO instead of the raw request object.

In production implementations, separately define how null, omitted fields, optimistic concurrency, and business errors are handled. UnknownFieldError must also be mapped to a safe public response.

## 15. Common Implementation Mistakes

- **Believing TypeScript interfaces validate JSON:** types are erased at runtime; requests can still contain unfamiliar fields.
- **Using database models as request DTOs:** inadvertently exposes internal fields.
- **Directly merging request bodies into entities:** creates mass assignment.
- **Checking only the root object:** nested objects or array items can still contain unfamiliar fields.
- **Omitting additionalProperties:** validators may accept undefined fields.
- **Rejecting unknown fields everywhere:** can break compatibility for response/event consumers where the contract permits extensions.
- **Ignoring all unfamiliar fields:** can silently skip new fields carrying mandatory security or business semantics.
- **Using an unbounded extension bag:** creates an arbitrary data container prone to abuse or accidental merging.
- **Using prototype-chain checks like the `in` operator:** can confuse inherited properties with own fields of the JSON object.
- **Not handling duplicate keys:** gateways and services may interpret payloads differently.
- **Echoing raw unknown field names and values:** reflects untrusted data and can leak information.
- **Relying on the UI to hide sensitive fields:** clients can craft arbitrary requests.
- **Not versioning schemas:** client/server rollouts can trigger unexpected failures.
- **Treating unknown-field checks as authorization:** schema-valid fields still require permission checks.

## 16. Testing Unknown Fields Against the Contract

The test suite should include:

| Category | Payload to test | Expected outcome |
|---|---|---|
| Valid fields | Contains only declared fields | Accepted if types and constraints are valid |
| Unknown field at root | Adds isAdmin | Rejected or ignored per exact policy |
| Nested unknown field | Adds permissions.admin | Policy applied at nested schema |
| Unknown field in array | One item contains an unknown key | Every item validated |
| Wrong field type | quantity is a string | Type error, not unknown field |
| Forbidden field | role exists in model but not in DTO | Rejected or forbidden per contract |
| Valid extension | Key inside extensions namespace | Accepted if extension schema is valid |
| Invalid extension | Namespace outside allowlist or oversized value | Rejected |
| Duplicate key | Repeated role or amount | Rejected per parser policy |
| Special keys | __proto__, constructor, prototype | Does not alter prototypes or configuration |
| Unusual key names | Very long, Unicode, or control characters | Bounded and handled safely |
| Too many fields | Object with thousands of keys | Rejected per resource limits |
| Old/new versions | Old client with new server | Behavior per compatibility contract |
| New event type | Consumer receives unsupported event type | Isolated or dead-lettered per policy |

Beyond unit tests for validators, integration tests across API gateway, parser, service, and database are required. Verify no side effects occur when a request is rejected. Test concurrent requests, nested objects, schema composition, and client/server rollouts.

Property-based testing can be used to generate random keys, nested objects, and special field names. The goal is to ensure the parser always enforces the configured policy without crashing or leaking payloads.

## 17. Pre-Release Checklist

- [ ] Every endpoint has its own request schema instead of directly using database entities.
- [ ] The contract specifies reject, ignore, or extension namespace.
- [ ] Sensitive fields do not appear in the DTO if callers are not allowed to modify them.
- [ ] Unknown fields are checked at the root, nested objects, and array items.
- [ ] JSON Schema declares additionalProperties or an explicit map policy.
- [ ] Schema composition is tested with the exact runtime dialect and validator.
- [ ] Dynamic dictionaries define patterns, value types, and size limits.
- [ ] Raw request objects are never merged into models, configs, or permission objects.
- [ ] Mapping to DTOs selects only permitted fields.
- [ ] Own properties are checked properly; prototype properties are not confused with submitted fields.
- [ ] Duplicate JSON keys are handled consistently across gateway and service.
- [ ] Unknown field names, counts, and request sizes are bounded.
- [ ] Error responses never contain raw values or full payloads.
- [ ] Logs are structured and do not record secrets or sensitive data.
- [ ] API versioning and client/server rollouts have compatibility plans.
- [ ] Event types and unknown enums fail closed or are isolated when required.
- [ ] Tests cover mass assignment, nested unknown fields, prototype pollution, duplicate keys, and version compatibility.
- [ ] Rejected requests produce no side effects.

## Conclusion

Validating unknown fields helps APIs enforce their data contracts and keep unexpected properties out of sensitive logic. Explicitly choose reject, ignore, or extension namespace by message type; validate at every object level; use allowlist DTOs; and avoid merging raw JSON into models. For state-changing requests, a strict contract catches typos and forbidden fields early. For responses or events, ignore new fields only when forward compatibility is clearly specified without dropping security requirements. Combine schema validation, versioning, consistent parsers, safe errors, and end-to-end testing to keep API behavior predictable across changes.
