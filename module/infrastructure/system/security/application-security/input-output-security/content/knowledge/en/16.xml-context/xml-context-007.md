# Separating Schema Validation from Business Authorization

XML Schema can confirm whether an XML document matches its declared structure, data types, and constraints. However, a schema-valid document does not prove who the sender is, whether the sender is permitted to perform the operation, or whether they have access rights to the resources named in the document. If an application treats schema validation results as proof of authorization, a user can submit a completely valid document requesting actions on accounts, tenants, or records that do not belong to them.

**Schema validation and business authorization are two steps with distinct goals.** Schema validation checks the shape and types of data against an XML contract. Business authorization checks the authenticated identity, requested action, target resource, and current business policy. Both are necessary, and both must be executed server-side before taking any impactful action.

This lesson places both steps within a secure XML processing flow: parsing with an XXE-hardened parser, validating against a trusted schema, mapping to a typed internal command, and then checking permissions against a server-determined principal and resource. The goal is to avoid confusing valid data with authorized actions.

## 1. What Does Schema Validation Prove?

An XML document can be checked across multiple layers:

| Layer | Question Answered | Example |
|---|---|---|
| Well-formedness | Does the document obey XML syntax? | Balanced opening/closing tags, quoted attributes, single root element |
| Schema validation | Does the document match the structure, namespace, types, and constraints in the XSD? | `amount` is decimal, `orderId` is required, `status` belongs to enum |
| Business validation | Is the data combination valid under current business rules? | Order has not been canceled, inventory is sufficient, state allows transition |
| Authentication | Which principal sent the request? | Verified session or token identifies the user/service |
| Authorization | Is that principal permitted to perform this action on this resource? | User has `approve` permission for orders within their tenant |

Well-formed XML is not necessarily valid under an XSD. XSD-valid XML can still violate business rules. And even when data is valid under business rules, the requesting principal may still lack permission to perform the operation.

For instance, a schema might allow an `ownerId` element containing a valid UUID. That only confirms UUID formatting. It does not prove the sender owns the resource with that ID, or has authority to transfer ownership to someone else. Similarly, a `role` field might match an enum of `reader`, `editor`, `admin`, yet a client must not be able to supply `admin` to elevate privileges.

## 2. Never Turn XML Data into Proof of Authority

XML is a data representation format. Element names, attributes, namespaces, and values in a document are all supplied by the sender unless an independent authentication mechanism proves their origin and integrity.

Never infer identity or privileges solely from:

- Elements like `<User role="admin">` or `<isAdmin>true</isAdmin>`.
- Values of `tenantId`, `ownerId`, `accountId`, `subject`, or `requestedBy` inside the XML.
- A namespace bearing the name of an internal system or trusted organization.
- A filename, hostname, internal IP, or storage location of the XML.
- The fact that the document passed XSD validation.

These fields may be data to process, but they are not authoritative sources for determining the principal. The principal must come from the request's authentication mechanism—such as a verified session, access token, mTLS identity, or service credential. The server must check permissions on the actual resource using authoritative data and active policy.

If XML carries creator or approver details for audit purposes, record them as declared data and cross-check against the authenticated identity. Never record a client-sent `approvedBy` field as proof that the approval action was executed by that person.

## 3. Secure XML Processing Flow

A well-defined pipeline prevents different layers from interpreting data inconsistently:

```mermaid
flowchart TD
    A[Untrusted XML request] --> B[Enforce request limits and authenticate principal]
    B --> C[Parse securely and check well-formedness]
    C --> D[Validate against trusted XSD]
    D --> E[Map to internal command]
    E --> F[Business validation]
    F --> G[Authorization on principal and resource]
    G --> H[Transaction and action execution]
    H --> I[Audit and safe XML/JSON response]
```

Steps should remain clearly separated:

1. **Input limits:** limit bytes, parse time, depth, node/attribute counts, and text size. Never read an unbounded XML stream into memory.
2. **Authentication:** authenticate the request at the protocol or gateway layer before expensive processing; establish a trusted principal in server-side context.
3. **Secure parsing:** disable DTDs and external entities if unneeded; disable XInclude; forbid the parser from fetching external URLs.
4. **Well-formedness:** reject syntactically invalid documents. Never auto-repair malformed XML and proceed with command execution.
5. **Schema validation:** use server-managed, version-controlled schemas. Never let request documents choose arbitrary XSDs.
6. **Mapping:** convert validated data into a DTO/command containing only the business fields permitted by the endpoint.
7. **Business validation:** check dynamic relationships and state such as quotas, deadlines, order status, or approval preconditions.
8. **Authorization:** use the authenticated principal to verify the action on the resource within the right tenant/scope.
9. **Atomic execution and audit:** when permissions or rules depend on mutable state, check and update inside a transaction or appropriate atomic operation; record principal, action, resource, and outcome from authoritative sources.
10. **Output:** serialize responses with an XML/JSON library, never manual string concatenation.

Do not skip business validation simply because the XSD defines `minInclusive`, `maxLength`, or enums. Schemas typically express static format constraints; many business rules depend on database state, timing, workflow status, or principal permissions.

## 4. Use Trusted Schemas and XXE-Hardened Parsers

### 4.1. Do Not Let the XML Request Choose Which Schema to Load

XML can contain `xsi:schemaLocation` or `xsi:noNamespaceSchemaLocation`. These attributes are merely schema location hints in the XML document; the application must not fetch a sender-specified URL and treat that schema as authoritative.

Select XSDs from server-side configuration or a controlled schema registry. Schema versions must be explicitly managed, compatible with the endpoint, and follow an upgrade process. If an XSD uses `include` or `import`, use a catalog or resolver restricted to approved schemas. Never allow arbitrary schema imports from request file paths or URLs.

Schema validation only validates data against the schema selected by the application. If the application loads an attacker-controlled schema, passing validation no longer guarantees the intended contract.

### 4.2. Disable Unnecessary External Entities and DTDs

XML External Entity (XXE) occurs when a parser processes document-controlled DTDs or external entities. Depending on configuration, the parser can read local files, call internal URLs, trigger SSRF, or consume excessive resources through entity expansion.

For APIs that do not require DTDs, reject `DOCTYPE`, disable external general entities, external parameter entities, and external DTD loading. Disable XInclude when unused. Limit entity expansion and document size according to parser capabilities. Disabling a single flag is insufficient if the parser retains other resource-loading mechanisms.

Java example with JAXP illustrating how to build a namespace-aware parser bound to a server-supplied schema while forbidding external DTD/schema access:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.validation.Schema;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

DocumentBuilder createSecureBuilder(Schema trustedSchema) throws Exception {
    DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setSchema(trustedSchema);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
    factory.setFeature("http://apache.org/xml/features/nonvalidating/load-external-dtd", false);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    DocumentBuilder builder = factory.newDocumentBuilder();
    builder.setEntityResolver((publicId, systemId) -> {
        throw new SAXException("External XML resources are not allowed");
    });
    return builder;
}

// trustedSchema is compiled from a server-managed XSD.
// InputStream must enforce size and read-time limits at the request layer.
Document parseRequest(InputStream boundedInput, Schema trustedSchema) throws Exception {
    DocumentBuilder builder = createSecureBuilder(trustedSchema);
    return builder.parse(boundedInput);
}
```

This example targets JAXP and parsers supporting those features/attributes. Some implementations may not support a given setting; the application must handle configuration errors and never silently continue with a parser failing to enforce policy. Verify behavior on the exact JDK and parser version deployed. Compile schemas separately from trusted sources; if schemas contain `import`/`include`, configure `SchemaFactory` and resolvers with an allowlist or local catalog rather than opening external access just because the main parser is locked down.

### 4.3. Namespaces Are Part of Element Names

In namespace-aware XML, an element name is determined by the pair of namespace URI and local name, not solely by the displayed prefix. Prefixes can change while still pointing to the same namespace URI. Conversely, the same local name with a different namespace URI denotes a different element.

When reading the DOM, use namespace URI and local name to identify elements. Never check by comparing raw tag names or prefixes when schemas and business logic depend on namespaces. Reject or explicitly handle unsupported namespaces; never strip namespaces automatically to coerce unexpected documents into valid structures.

## 5. Schema Validation Is Not Business Validation

XSD can describe many static constraints such as:

- Required elements, ordering, and occurrence counts (`minOccurs`, `maxOccurs`).
- Data types, lengths, patterns, enumerations, and numeric bounds (`minInclusive`, `maxInclusive`).
- Namespaces, complex types, simple types, and nested structures.
- Certain document-scoped identity relationships such as `key`, `unique`, and `keyref`.

These constraints are helpful for rejecting non-contract data early. However, a schema cannot prove the current database state of an order, whether account balance is sufficient, whether a user holds an approver role, or which tenant owns the resource relative to the calling principal.

For example, XSD can confirm `quantity` is a positive integer. Business validation must still check that this quantity does not exceed available inventory and the customer's purchase limit. XSD can confirm `action` belongs to the enum `read`, `update`, `approve`; authorization must still verify that the principal is permitted to execute that action on the specific resource.

## 6. Separate Data DTOs from Privileged Execution Commands

A common mistake is deserializing the entire XML into an internal entity or object and persisting it directly. If the XML contains fields like `role`, `ownerId`, `tenantId`, `approved`, `status`, or `isAdmin`, a client may attempt to set those values via mass assignment.

Define a request DTO containing strictly the fields the endpoint permits receiving. After schema validation, map to an internal command. Authoritative fields such as principal ID, tenant ID, approver, or role must come from the authenticated context and server policy.

For example, an XML request may describe an address update:

```xml
<UpdateAddress xmlns="urn:example:account:v1">
  <AddressId>addr-123</AddressId>
  <Street>12 Nguyen Trai</Street>
  <City>Ho Chi Minh City</City>
</UpdateAddress>
```

The schema can confirm `AddressId`, `Street`, and `City` match expected formats. The application then constructs a command containing those fields along with the principal obtained from the verified session/token. Never add `ownerId` from XML into the command merely because another schema version includes that element.

```ts
type UpdateAddressRequest = {
  addressId: string;
  street: string;
  city: string;
};

type AuthenticatedPrincipal = {
  subjectId: string;
  tenantId: string;
};

async function updateAddress(
  request: UpdateAddressRequest,
  principal: AuthenticatedPrincipal
): Promise<void> {
  const address = await addressRepository.findByIdAndTenant(
    request.addressId,
    principal.tenantId
  );

  if (!address) {
    throw new NotFoundError();
  }

  await authorization.requirePermission({
    principal,
    action: 'address:update',
    resource: address
  });

  validateAddressChange(address, request);
  await addressRepository.update(address.id, {
    street: request.street,
    city: request.city
  });
}
```

This example illustrates the boundary of responsibilities: the request DTO holds only updatable fields; the principal comes from authentication context; the resource query is scoped by tenant; authorization verifies the action on the retrieved resource. In production systems, checks and updates require transactions or optimistic locking if state or permissions can change concurrently.

## 7. Business Authorization Must Check Principal, Action, and Resource

Authorization should answer at least three questions:

1. **Principal:** which user or service is calling? How was this identity authenticated?
2. **Action:** what operation does the principal want to perform—read, create, update, delete, approve, export, or transition state?
3. **Resource:** which record, object, or scope does the action target? Does the resource belong to the principal's tenant and management boundary?

Do not check only coarse roles. A user with the `editor` role may be allowed to edit certain documents but not all documents. Always verify ownership, tenant, sharing relationships, workflow state, and business conditions.

### 7.1. Do Not Trust Tenant and Owner in XML

If a request includes `tenantId`, compare it against the tenant from the authenticated principal or ignore client-supplied fields when not permitted by the endpoint. Never query a resource globally by ID and then merely check a tenant field supplied in the request.

Scoping resource queries to the principal reduces IDOR/BOLA risks:

```sql
SELECT id, tenant_id, status
FROM documents
WHERE id = :document_id
  AND tenant_id = :authenticated_tenant_id;
```

`authenticated_tenant_id` must come from a verified, server-controlled context. `document_id` may come from XML after schema validation, yet access permissions must still be checked on the retrieved record.

### 7.2. Check Permissions on the Specific Action

An XML document might declare `action=approve`. An XSD enum only confirms the value is in the permitted set. The server must check that the principal holds `approve` permission on that exact order, that the order is in an approvable state, that the approver is not self-approving if policy forbids it, and that all separation-of-duties conditions hold.

Never use an `approved=true` or `approvedBy` field inside XML as the approval result. The outcome must be produced by an authorized operation and recorded server-side.

### 7.3. Permissions Can Change Over Time

If permissions or resource state can change between check time and write time, the application can suffer a TOCTOU/race condition. For example, one request passes checks while an order is pending approval, while another request cancels the order before the first operation commits its result.

Use transactions, row-level locks, version checks, or conditional updates to guarantee that state and permissions are evaluated against the same logical data version. Do not rely on long-lived cached authorization decisions when membership, ownership, or policies can be revoked.

## 8. XML Signatures Do Not Replace Authorization

Some systems use XML Digital Signature to verify the integrity and signing origin of part of an XML document. A valid signature can prove that the signed data came from an accepted key, provided the trust chain, certificate, algorithm, validity period, and signed node scope are all verified correctly.

However, a valid signature does not automatically authorize an action. A partner may sign a properly formatted command even though their contract only allows submitting read requests, not approvals or account changes. The application must still map the certificate/key identity to a principal, check audience and intended usage, and run authorization against the resource and action.

When handling XML Signatures:

- Use a maintained XML Signature library and configure an allowlist of permitted algorithms.
- Verify certificates/keys against a trust store and issuer policy; never trust a certificate merely because it is embedded in the XML.
- Identify the exact signed node and pass that exact node to business processing to prevent XML Signature Wrapping.
- Check expiration, replay protection, audience, recipient, and message ID per protocol.
- Never treat `KeyInfo`, `Subject`, or a sender-name field inside XML as a trusted identity without verifying the trust chain.
- After signature verification, still execute schema validation and business authorization per system contract.

Schema validation, digital signatures, and authorization are three separate controls: structural validity, integrity/signing origin, and execution permission. One control does not substitute for the other two.

## 9. Error Handling, Auditing, and Responses

Categorizing errors by layer aids operations without exposing sensitive details:

| Error Type | Example | Appropriate Response |
|---|---|---|
| XML syntax | Missing closing tag, multiple root elements | Invalid request error |
| Schema | Missing required element, wrong namespace, invalid type | Validation error with stable code and field path if safe |
| Business rule | Quantity exceeds limit, disallowed state | Business error matching API contract |
| Authentication | Missing or invalid session/token | Authentication challenge per protocol |
| Authorization | Principal lacks permission on resource/action | Access denied without leaking cross-tenant resource existence |
| Parser/security limit | Prohibited DTD, oversized payload, external entity | Reject and record internal security event |

Never return stack traces, schema file paths, internal hostnames, entity contents, or parser configuration details to the client. Logs should record the error code, endpoint, authenticated principal (using an appropriate internal ID), resource ID within permitted scope, action, and correlation ID. Never log full XML if the document may contain passwords, tokens, personal data, or business secrets.

When auditing authorized actions, clearly distinguish:

- Who submitted the request (authenticated principal).
- Who or what is mentioned inside the XML (declared data).
- What action the server authorized and executed.
- Which resource was affected and its before/after state per audit policy.

When returning XML, use a serializer to escape text and attributes per XML rules. Never assemble XML responses with string concatenation. If responses contain data that may later be reused as XML input, consumers must still enforce schema, parser, and permission controls.

## 10. Testing the Separation of Schema Validation and Authorization

Tests should prove that schema-valid documents cannot bypass access controls and that invalid documents are rejected before executing side effects.

| Test Category | Input / Condition | Expected Result |
|---|---|---|
| Well-formedness | XML missing a closing tag or having multiple roots | Rejected before business processing |
| Schema positive | XML with valid namespace, types, and required fields | Passes schema validation |
| Schema negative | Missing field, wrong type, out-of-enum value, wrong namespace | Rejected; business service is not invoked |
| Schema source | `xsi:schemaLocation` pointing to external URL | Schema is not fetched from request; server-configured schema is used |
| XXE | DOCTYPE, external entity, external DTD, or XInclude | Rejected or disabled; no file read or network request |
| Valid but unauthorized | Schema-valid XML referencing another user's/tenant's resource ID | Authorization rejects; out-of-scope data is neither read nor modified |
| Mass assignment | XML containing `role`, `ownerId`, `tenantId`, `approved` disallowed by endpoint | Fields rejected or excluded from DTO per contract; permissions/state unchanged |
| Business rule | Schema-valid XML exceeding quota or in invalid state | Business validation rejects |
| Signed XML | Valid signature but principal lacks action permission | Signature verifies, yet authorization still rejects |
| Signature wrapping | Valid signed node alongside an unsigned node with the same name | Business processing uses only the verified node; test detects mismatch |
| Tenant boundary | Changing `tenantId` in XML while keeping the same principal | Cannot access another tenant |
| Concurrency | Resource changes state between check and update | Transaction/version condition prevents acting on stale state |
| Output | Response containing XML special characters or sensitive fields | Serializer produces valid XML; response/logs do not leak secrets |

An integration test suite can submit the exact same XSD-valid XML document under two different principals: principal A is permitted to update the resource, while principal B is not. Schema validation outcomes must be identical, while authorization outcomes differ. This provides direct evidence that the two stages are properly separated.

## 11. Implementation Checklist

- [ ] XML is bounded in size, parse time, depth, and node count.
- [ ] Parser is namespace-aware and hardened against XXE; DTDs/external entities/XInclude are disabled when unused.
- [ ] Schemas are selected from trusted server sources; requests cannot force loading arbitrary XSDs.
- [ ] Well-formedness and schema validation are handled separately from business validation.
- [ ] XML is mapped into a DTO/command containing only fields permitted by the endpoint.
- [ ] Principal is obtained from a verified session/token/mTLS identity, not from `role`, `ownerId`, or `tenantId` in XML.
- [ ] Authorization checks the action on the specific resource within the principal's tenant scope.
- [ ] State-dependent rules are checked inside a transaction or appropriate atomic mechanism.
- [ ] XML Signature, if present, is verified independently; a valid signature does not grant permissions.
- [ ] Schema, business, authentication, and authorization errors have distinct codes without internal leaks.
- [ ] Audit logs distinguish the actual principal, declared XML data, and server-executed action.
- [ ] XML responses are serialized via library; no string concatenation and no secret logging.
- [ ] Tests cover valid-but-unauthorized, XXE, mass assignment, tenant boundaries, signature wrapping, and race conditions.

Schema validation answers whether XML conforms to the data contract accepted by the server. Business authorization answers whether the authenticated principal is allowed to perform an action on a specific resource. Separating both stages, keeping parsers secure, and mapping only permitted fields into internal commands lets applications process structured XML reliably while protecting identity, tenant, and business permission boundaries.
